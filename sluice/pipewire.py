# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0: Sluice talks to PipeWire directly, through its Rust engine (``sluice_dsp.PwControl``).

This module is the Python side of that connection: the devices Sluice creates, the apps that are playing and where, the
links between ports, the default output and microphone, PipeWire's buffer, and WirePlumber's memory of where apps played.
It replaces the PulseAudio modules, pactl, pw-link and pw-metadata of 0.14 (``backend.PulseSystem`` and ``linker.PwLinker``).

Every device Sluice creates belongs to its connection: if Sluice stops for any reason, crash included, PipeWire removes them
and WirePlumber goes back to your real speakers and microphone by itself.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable, Optional

from . import efficiency
from .apps import steam_id_of_process
from .backend import HIDDEN_CLASS, AudioSystem, Device, Recording, Stream
from .linker import Linker, PortSnapshot
from .model import LEGACY_PREFIX, PREFIX

log = logging.getLogger("sluice.pipewire")

NULL_SINK = "support.null-audio-sink"
SINK_CLASS = "Audio/Sink"
SOURCE_CLASS = "Audio/Source/Virtual"
APP_STREAM = "Stream/Output/Audio"
RECORDING_STREAM = "Stream/Input/Audio"
SINK_KEY = "default.configured.audio.sink"
SOURCE_KEY = "default.configured.audio.source"
JSON_TYPE = "Spa:String:JSON"
RESTORE_TARGET = "node.stream.restore-target"


def state_file() -> Path:
    """Where Sluice remembers what it changed, so it can put it back even after a crash (``~/.local/state/sluice``)."""
    base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
    return base / "sluice" / "pipewire-defaults.json"


def read_state(path: Optional[Path] = None) -> dict:
    try:
        data = json.loads((path or state_file()).read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_state(data: dict, path: Optional[Path] = None) -> None:
    target = path or state_file()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1))
        tmp.replace(target)
    except OSError as exc:
        log.warning("could not write %s: %s", target, exc)


def ours(name: str) -> bool:
    return bool(name) and name.startswith((PREFIX, LEGACY_PREFIX))


def _json_name(value: str) -> str:
    """The node name in a metadata value such as {"name":"alsa_output..."}."""
    try:
        data = json.loads(value)
    except (TypeError, ValueError):
        return value or ""
    return str(data.get("name", "")) if isinstance(data, dict) else ""


class Graph:
    """One snapshot of PipeWire's graph, with the lookups the rest of Sluice needs."""

    def __init__(self, snap: dict) -> None:
        self.nodes = {n["id"]: n for n in snap.get("nodes", [])}
        self.ports = {p["id"]: p for p in snap.get("ports", [])}
        self.links = list(snap.get("links", []))
        self.generation = snap.get("generation", 0)
        self.by_name: dict = {}
        for node in self.nodes.values():
            name = node.get("node.name")
            if name:
                self.by_name.setdefault(name, node)

    def name_of(self, node_id) -> str:
        node = self.nodes.get(node_id)
        return node.get("node.name", "") if node else ""

    def port_label(self, port_id) -> Optional[str]:
        """ "node:port", the way pw-link writes a port."""
        port = self.ports.get(port_id)
        if port is None:
            return None
        node = self.name_of(port.get("node"))
        name = port.get("port.name")
        return f"{node}:{name}" if node and name else None


DEFAULTS_WAIT = 2.0  # seconds a new connection waits, at most, for WirePlumber's "default" metadata (0.15.0)


class PipeWireSystem(AudioSystem):
    """Sluice's audio system on PipeWire 0.15 (see the module comment)."""

    label = "PipeWire"

    def __init__(self, control=None, run: Optional[Callable] = None, state_path: Optional[Path] = None) -> None:
        made_here = control is None
        if control is None:
            import sluice_dsp

            control = sluice_dsp.PwControl("Sluice")
        self.control = control
        self._run = run or self._subprocess_run
        self._state_path = state_path
        self._lock = threading.Lock()
        self._graph: Optional[Graph] = None
        self._made: dict = {}  # node name -> (props) of the devices Sluice created
        self._aliases: dict = {}  # a name the engine links to -> the node that has the ports (a source behind a "sink" name)
        self._routes: dict = {}  # stream id -> the sink Sluice sent it to
        self._rec_routes: dict = {}  # 0.15.0-beta.3: recording stream id -> the device Sluice pointed it at
        self._steam_cache: dict = {}
        self._wp_epoch: Optional[int] = None
        self._took_defaults = False
        self._changed_buffer = False
        self._closed = False
        if made_here:
            self.wait_for_defaults()

    def wait_for_defaults(self, seconds: float = DEFAULTS_WAIT) -> bool:
        """Wait until WirePlumber has told this new connection what is in the "default" metadata (which devices you chose).
        Its entries come from WirePlumber, not from PipeWire, so they can arrive after the connection's own round trip;
        reading them before that would take "nothing chosen" for your choice, and the device you had picked would not come
        back when Sluice quits. Usually a few milliseconds; never longer than ``seconds`` (a system with no WirePlumber)."""
        end = time.monotonic() + seconds
        while True:
            try:
                if self.control.metadata("default"):
                    return True
            except Exception:  # the connection went: the start-up check says so
                return False
            if time.monotonic() >= end:
                log.info("WirePlumber's default devices had not arrived after %.1f s; going on without them", seconds)
                return False
            time.sleep(0.01)

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _subprocess_run(args: list) -> tuple:
        started = time.perf_counter()
        try:
            done = subprocess.run(args, capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError) as exc:
            efficiency.helper_launched(time.perf_counter() - started)
            return 127, str(exc)
        efficiency.helper_launched(time.perf_counter() - started)
        return done.returncode, (done.stdout or "") + (done.stderr or "")

    def graph(self, fresh: bool = False) -> Graph:
        """The graph as PipeWire last reported it (looked at again only when something changed)."""
        generation = self.control.generation
        with self._lock:
            if fresh or self._graph is None or self._graph.generation != generation:
                self._graph = Graph(self.control.snapshot())
            return self._graph

    @property
    def generation(self) -> int:
        return self.control.generation

    @property
    def connected(self) -> bool:
        return bool(self.control.connected)

    def wireplumber_restarted(self) -> bool:
        """True once after WirePlumber started again (it makes the "default" metadata anew, without Sluice's defaults and
        with its memory switched back on): the engine then takes the defaults again. 0.15.0."""
        epoch = getattr(self.control, "metadata_epoch", None)
        if epoch is None:
            return False
        now = int(epoch("default"))
        if self._wp_epoch is None or now == 0:
            self._wp_epoch = now or self._wp_epoch
            return False
        if now != self._wp_epoch:
            self._wp_epoch = now
            return True
        return False

    def settle(self) -> None:
        """Wait until PipeWire has handled everything sent so far (devices created, links made)."""
        try:
            self.control.sync()
        except Exception as exc:
            log.debug("sync: %s", exc)

    # ------------------------------------------------------------------ devices
    def _real(self, node: dict, media_class: str) -> bool:
        name = node.get("node.name", "")
        return node.get("media.class") == media_class and not ours(name) and name != "sluice"

    def list_sinks(self) -> list:
        graph = self.graph()
        out = []
        for node in graph.nodes.values():
            if self._real(node, SINK_CLASS):
                out.append(
                    Device(
                        node["node.name"],
                        node.get("node.description") or node["node.name"],
                        channels=_channels(node),
                        virtual=not node.get("device.api") and not node.get("device.id"),  # (a sound card has these)
                        rate=_rate(node),
                    )
                )
        return sorted(out, key=lambda d: d.description.lower())

    def list_sources(self) -> list:
        graph = self.graph()
        out = []
        for node in graph.nodes.values():
            name = node.get("node.name", "")
            if self._real(node, "Audio/Source") or self._real(node, SOURCE_CLASS):
                out.append(Device(name, node.get("node.description") or name, channels=_channels(node), rate=_rate(node)))
            elif self._real(node, SINK_CLASS):  # what an output is playing (its monitor), as in 0.14
                out.append(
                    Device(f"{name}.monitor", f"Monitor of {node.get('node.description') or name}", monitor=True, channels=2)
                )
        return sorted(out, key=lambda d: (d.monitor, d.description.lower()))

    def _configured(self, key: str) -> str:
        for subject, k, _type, value in self.control.metadata("default"):
            if subject == 0 and k == key:
                return _json_name(value)
        return ""

    def _current(self, key: str) -> str:
        return self._configured(key.replace(".configured", ""))

    def _real_default(self, kind: str) -> Optional[str]:
        """The real device in use as the default: the one you chose before Sluice became the default (remembered across
        restarts and crashes), else the one PipeWire uses now if it is not Sluice's, else the real device PipeWire ranks best."""
        key = SINK_KEY if kind == "sink" else SOURCE_KEY
        medias = (SINK_CLASS,) if kind == "sink" else ("Audio/Source", SOURCE_CLASS)
        graph = self.graph()
        real = [n for n in graph.nodes.values() if any(self._real(n, m) for m in medias)]
        names = {n.get("node.name") for n in real}
        for candidate in (read_state(self._state_path).get(kind), self._configured(key), self._current(key)):
            if candidate and not ours(candidate) and candidate in names:
                return candidate
        best = sorted(real, key=lambda n: -_int(n.get("priority.session", n.get("priority.driver", 0))))
        return best[0]["node.name"] if best else None

    def default_sink(self) -> Optional[str]:
        return self._real_default("sink")

    def default_source(self) -> Optional[str]:
        return self._real_default("source")

    def ensure_null_sink(
        self,
        name: str,
        description: str,
        as_source: bool = False,
        source_description: Optional[str] = None,
        hidden: bool = False,
    ) -> None:
        """Create one of Sluice's devices. ``as_source``: an input device OBS and apps record from (named ``<name>_mic``,
        the name 0.14 used, so OBS scenes keep finding it); ``hidden``: an output no app or desktop lists (a channel's input)."""
        if as_source:
            node = f"{name}_mic"
            props = {
                "factory.name": NULL_SINK,
                "media.class": SOURCE_CLASS,
                "node.description": source_description or description,
                "audio.position": "FL,FR",
                "node.virtual": "true",
            }
            self._aliases[name] = node
        else:
            node = name
            props = {
                "factory.name": NULL_SINK,
                "media.class": HIDDEN_CLASS if hidden else SINK_CLASS,
                "node.description": description,
                "audio.position": "FL,FR",
                "monitor.channel-volumes": "true",
                "node.virtual": "true",
            }
        if self._made.get(node) == props:
            return
        self.control.create_node(node, sorted(props.items()))
        self._made[node] = props
        log.info("device ready: %s (%s)", props["node.description"], node)

    def remove_null_sink(self, name: str) -> None:
        for node in (name, self._aliases.pop(name, None)):
            if node and node in self._made:
                try:
                    self.control.destroy_node(node)
                except Exception as exc:
                    log.debug("could not remove %s: %s", node, exc)
                self._made.pop(node, None)

    def take_defaults(self, sink: Optional[str], source: Optional[str]) -> None:
        """Make Sluice's devices the system's default output and microphone, remembering yours first (so they come back when
        Sluice quits, and Sluice keeps using them for Listen and the microphone)."""
        state = read_state(self._state_path)
        for kind, key in (("sink", SINK_KEY), ("source", SOURCE_KEY)):
            chosen = self._configured(key)
            if chosen and not ours(chosen):
                state[kind] = chosen  # yours, as you last chose it
            elif "configured_" + kind not in state:
                state.setdefault(kind, self._real_default(kind) or "")
            state["configured_" + kind] = chosen if chosen and not ours(chosen) else state.get("configured_" + kind, "")
        write_state(state, self._state_path)
        for key, name in ((SINK_KEY, sink), (SOURCE_KEY, source)):
            if name:
                self.control.set_metadata("default", 0, key, JSON_TYPE, json.dumps({"name": name}))
        self._took_defaults = True
        log.info("Sluice's devices are the default output (%s) and microphone (%s)", sink, source)

    def restore_defaults(self) -> None:
        """Give the default output and microphone back to the devices you had chosen."""
        state = read_state(self._state_path)
        for kind, key in (("sink", SINK_KEY), ("source", SOURCE_KEY)):
            if not self._took_defaults and not ours(self._configured(key)):
                continue
            configured = state.get("configured_" + kind, "")
            try:
                if configured:
                    self.control.set_metadata("default", 0, key, JSON_TYPE, json.dumps({"name": configured}))
                else:
                    self.control.set_metadata("default", 0, key)  # none chosen before: PipeWire picks again
            except Exception as exc:
                log.warning("could not give the default %s back: %s", kind, exc)
        self._took_defaults = False

    # ------------------------------------------------------------------ buffer
    def set_buffer(self, frames: int) -> None:
        """PipeWire's buffer (its quantum) while Sluice runs: the size you chose in Settings › Audio."""
        state = read_state(self._state_path)
        if "force_quantum" not in state:
            current = next((v for s, k, _t, v in self.control.metadata("settings") if s == 0 and k == "clock.force-quantum"), "0")
            state["force_quantum"] = current if not self._changed_buffer else "0"
            write_state(state, self._state_path)
        if self.control.set_metadata("settings", 0, "clock.force-quantum", None, str(int(frames))):
            self._changed_buffer = True
            log.info("PipeWire's buffer set to %d frames", frames)

    def restore_buffer(self) -> None:
        state = read_state(self._state_path)
        if not self._changed_buffer and "force_quantum" not in state:
            return
        try:
            self.control.set_metadata("settings", 0, "clock.force-quantum", None, str(state.get("force_quantum", "0") or "0"))
        except Exception as exc:
            log.warning("could not give PipeWire's buffer back: %s", exc)
        state.pop("force_quantum", None)
        write_state(state, self._state_path)
        self._changed_buffer = False

    def buffer_settings(self) -> dict:
        """PipeWire's clock settings (clock.rate, clock.quantum, clock.force-quantum...)."""
        return {k: v for s, k, _t, v in self.control.metadata("settings") if s == 0}

    # -------------------------------------------- WirePlumber's memory of devices
    def forget_device_memory(self) -> bool:
        """Switch off WirePlumber's memory of where each app played, for as long as Sluice runs (0.15.0: with it on, an app
        Sluice had moved started straight on that device next time, where nothing linked it, and Chrome and Discord went
        silent). Only WirePlumber 0.5 has this setting; it is changed for this session only and set back when Sluice quits."""
        code, text = self._run(["wpctl", "settings", RESTORE_TARGET])
        if code != 0 or "Value:" not in text:
            log.info("WirePlumber has no %s setting here (WirePlumber 0.4?): its memory is left as it is", RESTORE_TARGET)
            return False
        value = text.split("Value:", 1)[1].strip().split()[0].strip().lower()
        state = read_state(self._state_path)
        if value != "false" or "restore_target" not in state:
            state["restore_target"] = value if value in ("true", "false") else "true"
            write_state(state, self._state_path)
        code, text = self._run(["wpctl", "settings", RESTORE_TARGET, "false"])
        if code == 0:
            log.info("WirePlumber's memory of app devices is off while Sluice runs (it was %s)", state["restore_target"])
            return True
        log.warning("could not switch off WirePlumber's memory of app devices: %s", text.strip()[:200])
        return False

    def restore_device_memory(self) -> None:
        state = read_state(self._state_path)
        if "restore_target" not in state:
            return
        code, text = self._run(["wpctl", "settings", RESTORE_TARGET, state["restore_target"]])
        if code == 0:
            state.pop("restore_target", None)
            write_state(state, self._state_path)
        else:
            log.warning("could not switch WirePlumber's memory back on: %s", text.strip()[:200])

    # -------------------------------------------------------------------- apps
    def list_streams(self) -> list:
        graph = self.graph()
        sinks = {}
        for link in graph.links:  # where each app's sound goes: the node its output ports are linked into
            sinks.setdefault(link["out_node"], graph.name_of(link["in_node"]))
        live = set()
        streams = []
        for node in graph.nodes.values():
            if node.get("media.class") != APP_STREAM:
                continue
            name = node.get("node.name", "")
            if ours(name) or node.get("application.name") == "Sluice" or part_of_a_filter(node):
                continue
            index = node["id"]
            live.add(index)
            binary = program_name(node.get("application.process.binary"))
            app_name = (node.get("application.name") or "").strip()
            key = (binary or app_name or name).lower()
            if not key:
                continue
            aliases = {
                (node.get(prop) or "").strip().lower()
                for prop in (
                    "application.name",
                    "application.id",
                    "pipewire.access.portal.app_id",
                    "application.icon_name",
                )
            }
            aliases.add(binary.lower())
            steam = self._steam_id(node.get("application.process.id"))
            if steam:
                aliases.add(steam)
            aliases.update(a[:-4] for a in {key, *aliases} if a.endswith(".exe") and len(a) > 4)
            aliases.discard("")
            aliases.discard(key)
            streams.append(
                Stream(
                    index,
                    key,
                    app_name or binary or name,
                    sinks.get(index, ""),
                    frozenset(aliases),
                    (node.get("application.icon_name") or "").strip(),
                )
            )
        for index in [i for i in self._routes if i not in live]:
            del self._routes[index]
        return streams

    def recordings(self) -> list:
        """Who records what: [(app name, the node it records from)] (OBS, Discord, ...). For the doubled-audio check."""
        return [(r.app, r.source) for r in self.list_recordings() if r.source]

    def list_recordings(self) -> list:
        """0.15.0-beta.3: every app's recording stream, with what it records now (one Recording per source it is linked to;
        source "" while it is not linked yet)."""
        graph = self.graph()
        out = []
        for node in graph.nodes.values():
            if node.get("media.class") != RECORDING_STREAM or node.get("application.name") == "Sluice" or part_of_a_filter(node):
                continue
            if ours(node.get("node.name", "")):
                continue
            app = (node.get("application.name") or node.get("node.name") or "").strip()
            key = (program_name(node.get("application.process.binary")) or app).lower()
            aliases = {
                (node.get(prop) or "").strip().lower()
                for prop in ("application.name", "application.id", "pipewire.access.portal.app_id")
            }
            aliases.add(key)
            aliases.discard("")
            sources = sorted({graph.name_of(l["out_node"]) for l in graph.links if l["in_node"] == node["id"]}) or [""]
            for source in sources:
                out.append(Recording(node["id"], app, key, source, frozenset(aliases)))
        live = {r.index for r in out}
        for index in [i for i in self._rec_routes if i not in live]:
            del self._rec_routes[index]
        return out

    def move_recording(self, index: int, node_name: Optional[str]) -> None:
        """0.15.0-beta.3: point an app's recording at another device (Sluice: Mic, or OBS's Desktop Audio at the feed of every
        channel but the microphone), the same way apps' sound is moved: its target in the "default" metadata. None takes
        Sluice's target away again (the app records what it chose itself)."""
        if index not in self.graph().nodes:
            raise LookupError(f"recording {index} is gone")
        if not self.control.set_metadata("default", index, "target.object", None, node_name):
            raise RuntimeError("PipeWire's default metadata is not there (is WirePlumber running?)")
        if node_name is None:
            self._rec_routes.pop(index, None)
        else:
            self._rec_routes[index] = node_name

    def _steam_id(self, pid) -> Optional[str]:
        if not pid or not str(pid).isdigit():
            return None
        if pid not in self._steam_cache:
            if len(self._steam_cache) > 256:
                self._steam_cache.clear()
            self._steam_cache[pid] = steam_id_of_process(int(pid))
        return self._steam_cache[pid]

    def move_stream(self, index: int, sink_name: str) -> None:
        """Send an app to a device, hidden or not, by setting its target in PipeWire's "default" metadata; WirePlumber
        follows it at once. (With its memory off, it does not remember this for the next time the app starts.)"""
        if index not in self.graph().nodes:
            raise LookupError(f"stream {index} is gone")
        if not self.control.set_metadata("default", index, "target.object", None, sink_name):
            raise RuntimeError("PipeWire's default metadata is not there (is WirePlumber running?)")
        self._routes[index] = sink_name

    def free_filters(self) -> int:
        """Clear a target that points a loopback or filter stream at a Sluice device (0.15.0-beta.1 set those: see
        ``part_of_a_filter``), so it plays where it was set up to again. Run as Sluice takes over. Returns how many."""
        graph = self.graph(fresh=True)
        freed = 0
        for subject, key, _type, value in self.control.metadata("default"):
            node = graph.nodes.get(subject)
            if key == "target.object" and ours(str(value)) and node is not None and part_of_a_filter(node):
                if self.control.set_metadata("default", subject, "target.object"):
                    freed += 1
                    log.info("gave %s back its own output (it is a loopback or filter, not an app)", node.get("node.name"))
        return freed

    def forget_routes(self) -> None:
        """Take back every target Sluice set, so the apps follow the default output again (when Sluice quits)."""
        for index in list(self._routes) + list(self._rec_routes):
            try:
                self.control.set_metadata("default", index, "target.object")
            except Exception as exc:
                log.debug("could not clear the target of %s: %s", index, exc)
        self._routes.clear()
        self._rec_routes.clear()

    # ----------------------------------------------------------------- cleanup
    def begin_shutdown(self) -> None:
        """Give your real devices back first, so apps never sit on a device that is about to go."""
        self.restore_defaults()

    def cleanup(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            if self.connected:
                self.restore_defaults()
                self.forget_routes()
                self.restore_buffer()
                self.settle()  # PipeWire has handled all of that before the connection closes
            self.restore_device_memory()
        finally:
            try:
                self.control.close()  # Sluice's devices and links go with the connection
            except Exception as exc:
                log.debug("closing the PipeWire connection: %s", exc)


def program_name(binary) -> str:
    """The program's file name as PipeWire gives it, without the " (deleted)" Linux adds once the program was updated while it
    runs (0.15.0-beta.3: a beta report had Chrome as "chrome (deleted)" after a Chrome update, so it no longer matched the
    Browser channel's "chrome" and stayed on Desktop)."""
    text = (binary or "").strip()
    if text.endswith(" (deleted)"):
        text = text[: -len(" (deleted)")].strip()
    return text


def part_of_a_filter(node: dict) -> bool:
    """A stream that belongs to a loopback, a filter chain, echo cancelling or a virtual device someone set up (the Elgato
    "Stereo" output, EasyEffects, pw-loopback...), not to an app: Sluice never moves it or counts it as a recorder.
    0.15.0-beta.1 moved every stream onto Sluice: Desktop, these too, and a loopback that carried the sound to the real
    device then played into Sluice instead: nothing was heard (0.14 left module streams alone)."""
    if node.get("node.link-group") or node.get("pulse.module.id"):
        return True
    return str(node.get("node.virtual", "")).lower() in ("true", "1")


def _int(value) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _rate(node: dict) -> int:
    """0.15.0-beta.6: a device's sample rate when its properties say (audio.rate, or node.rate as "1/48000"); else 0."""
    for key in ("audio.rate", "api.alsa.rate"):
        try:
            value = int(str(node.get(key, "")).strip())
        except ValueError:
            continue
        if value > 0:
            return value
    rate = str(node.get("node.rate", ""))
    if "/" in rate:
        try:
            value = int(rate.split("/")[1])
        except ValueError:
            return 0
        return value if value > 0 else 0
    return 0


def _channels(node: dict) -> int:
    try:
        count = int(node.get("audio.channels", 2))
    except (TypeError, ValueError):
        return 2
    return count if count > 0 else 2


def restore_after_crash(run: Optional[Callable] = None, state_path: Optional[Path] = None, control=None) -> list:
    """Put back what a Sluice that stopped without quitting left changed: the default devices, PipeWire's buffer and
    WirePlumber's memory (used by the uninstaller and at start). Returns what was put back."""
    state = read_state(state_path)
    if not state:
        return []
    done = []
    try:
        system = PipeWireSystem(control=control, run=run, state_path=state_path)
    except Exception as exc:
        log.info("could not reach PipeWire to put things back: %s", exc)
        return []
    try:
        for kind, key in (("sink", SINK_KEY), ("source", SOURCE_KEY)):
            if ours(system._configured(key)):
                system._took_defaults = True
        system.restore_defaults()
        done.append("default devices")
        if "force_quantum" in state:
            system.restore_buffer()
            done.append("buffer")
        if "restore_target" in state:
            system.restore_device_memory()
            done.append("device memory")
    finally:
        system.cleanup()
    return done


# ---------------------------------------------------------------- WirePlumber's old memories (0.15.0, asked once)
WP_STATE_FILES = ("stream-properties", "restore-stream")  # WirePlumber 0.5, 0.4


def wireplumber_state_dir() -> Path:
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "wireplumber"


def _memory_line(line: str) -> bool:
    """A remembered app or recorder whose remembered device is one of Sluice's (from 0.14 and older, which moved apps
    with WirePlumber's memory on)."""
    key = line.split("=", 1)[0]
    return key.startswith(("Output/Audio:", "Input/Audio:")) and "sluice_" in line.split("=", 1)[-1]


def old_memories(folder: Optional[Path] = None) -> list:
    """The lines in WirePlumber's state files that send an app to a Sluice device."""
    folder = folder or wireplumber_state_dir()
    found = []
    for name in WP_STATE_FILES:
        try:
            lines = (folder / name).read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        found.extend(line for line in lines if _memory_line(line))
    return found


def clear_old_memories(folder: Optional[Path] = None, run: Optional[Callable] = None) -> str:
    """Take those lines out. WirePlumber is stopped first (it writes the files from memory) and started again after; each
    file is kept as ``<name>.before-sluice-0.15`` first. Returns "" when it worked, else what went wrong."""
    folder = folder or wireplumber_state_dir()
    run = run or PipeWireSystem._subprocess_run
    code, text = run(["systemctl", "--user", "stop", "wireplumber"])
    if code != 0:
        return f"WirePlumber could not be stopped ({text.strip()[:120] or code})"
    problem = ""
    try:
        for name in WP_STATE_FILES:
            path = folder / name
            try:
                original = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            kept = [line for line in original.splitlines() if not _memory_line(line)]
            if len(kept) == len(original.splitlines()):
                continue
            backup = path.with_name(name + ".before-sluice-0.15")
            if not backup.exists():
                backup.write_text(original, encoding="utf-8")
            path.write_text("\n".join(kept) + "\n", encoding="utf-8")
    except OSError as exc:
        problem = f"a file could not be changed ({exc})"
    finally:
        code, text = run(["systemctl", "--user", "start", "wireplumber"])
        if code != 0:
            problem = (
                problem
                or f"WirePlumber did not start again ({text.strip()[:120] or code}); run: systemctl --user start wireplumber"
            )
    return problem


def legacy_modules(run: Optional[Callable] = None) -> list:
    """0.14's PulseAudio modules (its devices) still loaded, for instance after it crashed: [(module index, device name)]."""
    run = run or PipeWireSystem._subprocess_run
    code, text = run(["pactl", "list", "short", "modules"])
    if code != 0:
        return []
    found = []
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) < 3 or parts[1] not in ("module-null-sink", "module-remap-source"):
            continue
        for word in parts[2].split():
            if word.startswith(("sink_name=", "source_name=")) and ours(word.split("=", 1)[1]):
                found.append((parts[0], word.split("=", 1)[1]))
                break
    return found


def unload_legacy_modules(run: Optional[Callable] = None) -> int:
    run = run or PipeWireSystem._subprocess_run
    count = 0
    for index, name in legacy_modules(run):
        if run(["pactl", "unload-module", index])[0] == 0:
            log.info("removed a device 0.14 left behind: %s", name)
            count += 1
    return count


class NativeWatcher:
    """Tells the engine when PipeWire's graph changed (what the pw-link watcher did in 0.14, without a helper program)."""

    def __init__(self, system: PipeWireSystem) -> None:
        self._system = system
        self._seen = system.generation

    def running(self) -> bool:
        return self._system.connected

    def watch(self, names) -> None:  # every change is looked at: knowing which nodes matter is no longer needed
        pass

    def expect(self, _ports) -> None:  # (Sluice's own changes are looked at too: one more look costs nothing now)
        pass

    def take_changed(self) -> bool:
        now = self._system.generation
        changed = now != self._seen
        self._seen = now
        return changed

    def stop(self) -> None:
        pass


class NativeLinker(Linker):
    """Links ports through Sluice's own PipeWire connection, and only ever removes links Sluice made."""

    def __init__(self, system: PipeWireSystem) -> None:
        self.system = system
        self._owned: set = set()
        self._links_after_sync: Optional[set] = None
        self._links_at = 0.0
        self.watcher = NativeWatcher(system)

    def _labels(self, graph: Graph) -> tuple:
        outputs, inputs, ids = [], [], {}
        for pid, port in graph.ports.items():
            label = graph.port_label(pid)
            if label is None:
                continue
            ids[label] = pid
            (outputs if port.get("port.direction") == "out" else inputs).append(label)
        # a name the engine links to that is really a source node (Broadcast and the channels' own devices)
        for alias, node in self.system._aliases.items():
            for label in [lab for lab in inputs if lab.split(":", 1)[0] == node]:
                aliased = f"{alias}:{label.split(':', 1)[1]}"
                inputs.append(aliased)
                ids[aliased] = ids[label]
        return outputs, inputs, ids

    def snapshot(self) -> PortSnapshot:
        outputs, inputs, _ids = self._labels(self.system.graph())
        return PortSnapshot(outputs, inputs)

    def current_links(self) -> set:
        graph = self.system.graph()
        out = set()
        for link in graph.links:
            a, b = graph.port_label(link["out_port"]), graph.port_label(link["in_port"])
            if a and b:
                out.add((a, b))
        reverse = {v: k for k, v in self.system._aliases.items()}
        for a, b in list(out):  # also under the engine's names for sources
            node, port = b.split(":", 1)
            if node in reverse:
                out.add((a, f"{reverse[node]}:{port}"))
        return out

    def fresh_links(self, max_age: float = 0.5) -> Optional[set]:
        if self._links_after_sync is None or time.monotonic() - self._links_at > max_age:
            return None
        return set(self._links_after_sync)

    def sync(self, desired: set) -> set:
        graph = self.system.graph(fresh=True)
        _outputs, _inputs, ids = self._labels(graph)
        existing = self.current_links()
        failed = set()
        made = False
        for out_port, in_port in sorted(desired - existing):
            a, b = ids.get(out_port), ids.get(in_port)
            if a is None or b is None:
                failed.add((out_port, in_port))
                continue
            try:
                self.system.control.link(a, b)
                self._owned.add((out_port, in_port))
                made = True
            except Exception as exc:
                log.debug("link %s -> %s failed: %s", out_port, in_port, exc)
                failed.add((out_port, in_port))
        self._owned |= desired & existing
        removed = set()
        for pair in sorted(self._owned - desired):
            a, b = ids.get(pair[0]), ids.get(pair[1])
            if pair in existing and a is not None and b is not None:
                try:
                    if self.system.control.unlink(a, b):
                        removed.add(pair)
                except Exception as exc:
                    log.debug("unlink %s failed: %s", pair, exc)
        self._owned &= desired
        if made or removed:
            self.system.settle()
        self._links_after_sync = (existing | ((desired - existing) - failed)) - removed
        self._links_at = time.monotonic()
        self.watcher.expect(())
        return failed

    def shutdown(self) -> None:
        graph = self.system.graph(fresh=True)
        _outputs, _inputs, ids = self._labels(graph)
        for pair in sorted(self._owned):
            a, b = ids.get(pair[0]), ids.get(pair[1])
            if a is not None and b is not None:
                try:
                    self.system.control.unlink(a, b)
                except Exception as exc:  # quitting goes on: the links go with Sluice's connection anyway
                    log.debug("could not remove the link %s -> %s: %s", pair[0], pair[1], exc)
        self._owned.clear()
