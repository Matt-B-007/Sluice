# SPDX-License-Identifier: GPL-3.0-or-later
"""Engine: keeps audio, links, virtual devices and the model in sync.

Signal path
-----------
  capture devices ----------------\\
                                   >--> sluice:in_<channel>  --> effects --> mixes
  apps --> sluice_ch_<channel> sink /                                          |
        (its .monitor is linked in)                                           v
                      sluice:out_monitor --> headphones      sluice:out_stream --> sluice_stream
                                                                       (apps record "Sluice (Broadcast)")

The data plane (``audio_io`` + ``dsp``) mixes; this class only decides *what is linked
to what*, creates virtual devices, moves apps onto their channel's sink, and pushes
gains and effect chains into the DSP graph.
"""

from __future__ import annotations

import re
import time
import json
import logging
from functools import partial
from pathlib import Path
from typing import Optional

from .audio_io import AudioIO, in_port_names, out_port_names
from .apps import STEAM_PREFIX, Catalog
from .backend import AudioSystem, Stream
from .dsp import Graph
from .effects import EffectInstance, runner_for
from .linker import Linker
from . import autoroute, captures, doubled, events, health, obs_ws, reconnect, room, service
from .model import (
    BUFFER_CHOICES,
    MONITOR,
    PREFIX,
    STREAM,
    VOICE_CHAIN,
    Channel,
    Effect,
    Mix,
    Mixer,
    canonical_order,
    linear_to_db,
)

log = logging.getLogger("sluice.engine")

# 0.15.0-beta.10: what a sound library calls its stream when the game gives no name of its own
GENERIC_STREAM_NAMES = frozenset(
    {
        "fmod ex app",
        "fmod",
        "wine",
        "wine preloader",
        "audio stream",
        "playback",
        "alsa plug-in",
        "sdl application",
        "sdl2",
        "openal soft",
        "unity",
        "godot",
        "playback stream",
        "simple directmedia layer",
    }
)


def plain_stream_name(stream) -> str:
    """The name to show for a playing program: its own, or (when that is only its sound library's: "FMOD Ex App") the
    program file's name without ".exe"."""
    name = (stream.name or "").strip()
    if name and name.lower() not in GENERIC_STREAM_NAMES:
        return name
    key = stream.key or name
    return key[:-4] if key.lower().endswith(".exe") else key


REFRESH_SECONDS = 2.0
UNASSIGNED_MEMORY = 15 * 60.0  # 0.12.4: an app that played outside every channel is offered in Playing now this long
UNASSIGNED_KEEP = 12
GUARD_STREAK_LOST = 6  # this many failed audio-server calls in a row, with no success between, means the server is gone
RAW_SAFETY_SECONDS = 60.0  # with a graph watcher: the raw-microphone check runs at least this often (0.11.7)
RELINK_EVERY = (
    5  # without a graph watcher: re-check the connections every 5th device refresh (10 s) unless something changed sooner
)
RELINK_SAFETY = 30  # with one (0.11.5): only when the graph changed, and once a minute in case a change was missed
XRUN_LOG_SECONDS = 10.0  # dropouts are summed up into one log line per this many seconds
SETTLE_SECONDS = 8.0  # dropouts while starting up or loading effects are expected and are not shown in the status bar
CHANGE_SETTLE_SECONDS = 3.0  # the same quiet time after a change such as adding an effect
RULES_SECONDS = 0.5
MOVE_RETRY_SECONDS = 5.0
FIGHT_MOVES = 3  # this many moves of one app within FIGHT_WINDOW seconds means something moves it back
FIGHT_WINDOW = 10.0
FIGHT_PAUSE = 60.0
REC_PENDING_SECONDS = 3.0  # 0.15.0-beta.3: a recording just pointed somewhere is not asked again this soon


def _connect(outs: list, ins: list) -> set:
    """Link two port lists left-to-right. A mono side feeds (or is fed by) both channels. (0.15.0-beta.15: in the service.)"""
    rust = service.rust()
    if rust is not None:
        return set(rust.routing_connect(list(outs), list(ins)))
    if not outs or not ins:
        return set()
    if len(outs) == 1 and len(ins) >= 2:
        outs = [outs[0], outs[0]]
    if len(ins) == 1 and len(outs) >= 2:
        ins = [ins[0], ins[0]]
    return set(zip(outs, ins))


class Engine:
    def __init__(self, mixer: Mixer, system: AudioSystem, io: AudioIO, linker: Linker, catalog: Optional[Catalog] = None) -> None:
        self.mixer = mixer
        self.catalog = catalog if catalog is not None else Catalog()
        self.system = system
        self.io = io
        self.linker = linker
        self.graph: Optional[Graph] = None

        self.sources: list = []
        self.sinks: list = []
        self.default_source: Optional[str] = None
        self.default_sink: Optional[str] = None
        self.streams: list = []
        self.errors: list = []

        self._instances: dict = {}
        self._applied_gains: dict = {}
        self._signature: Optional[tuple] = None
        self._stream_signature: Optional[tuple] = None
        self._last_refresh = 0.0
        self._last_raw_check = 0.0
        self._raw_last_seen: dict = {}
        self._refreshes_since_link = 0
        self._last_rules = 0.0
        self._label_rescans: dict = {}
        self._last_rescan = -1e9
        self._link_retry = False
        self._move_backoff: dict = {}
        self._move_history: dict = {}
        self._sent_to: dict = {}  # stream -> the device Sluice last sent it to (a move away from it is a fight)
        self._warned_default = False
        self._loop_warned: set = set()
        self.server_lost = False  # the audio server (PipeWire) went away: the window then restarts Sluice (see reconnect.py)
        self._guard_streak = 0
        self.mic_level = 0.0  # the loudest microphone channel at the last meter update (0 to 1), for the tray icon
        self.last_levels: dict = {}  # what levels() returned last, and when: see sample_levels()
        self._readers: dict = {}
        self._levels_at = -1.0
        self.mic_muted = False  # not saved either: Sluice always starts with the microphone live
        self.hear_broadcast = False  # not saved: it always starts off, so nobody is surprised by the wrong mix
        self._started = False
        self._last_links: set = set()
        self.refresh_seconds = REFRESH_SECONDS  # the window lengthens this while it is hidden in the tray
        self._raw_first_seen: dict = {}  # app -> when it was first seen on the raw microphone
        self._raw_reported: set = set()  # apps already reported (once each, until they stop listening)
        self.recorded: dict = {}  # 0.15.0: {node: [apps recording it]}, from the doubled-audio check
        self.raw_mic: dict = {}  # app -> the sentence to show, for the ones reported now and not dismissed
        self.raw_info: dict = {}  # 0.15.0-beta.6: the same keys -> (kind, app, details), for the short words
        # 0.15.0-beta.3: apps' recordings Sluice set up itself (see autoroute): what each recording was moved from (for Undo),
        # how often (a recording that keeps being taken back is left alone for a while), and the notices with an Undo
        self._rec_moved: dict = {}  # recording index -> (kind, what it recorded before, app, key names)
        self._rec_history: dict = {}  # recording index -> [times moved]
        self._rec_backoff: dict = {}  # recording index -> left alone until
        self._rec_pending: dict = {}  # recording index -> (target asked for, when)
        self._auto_notices: list = []  # (text, undo token)
        self._auto_told: set = set()  # (kind, app) already told this session
        self.obs = obs_ws.State()  # 0.15.0-beta.10: what the connection to OBS knows (the window's ObsLink keeps it)
        self.recordings_now: list = []  # the last list of Recording, for the Set up your apps page
        self._last_failed: set = set()
        self._logged_xruns = 0
        self._xrun_base = 0
        self._ours_base = 0
        self._pending_xruns = 0  # dropouts not yet written to the log (they are summed up, not logged one by one)
        self.crackles = health.Crackles()  # 0.15.0-beta.6: when they were counted (the Audio health panel's strip)
        self.captures_path = (
            None  # 0.15.0-beta.6: where what OBS records is written down at quit (None: not written: tests, demo)
        )
        self._captures: list = []  # what was written down last time, until each is back
        self.lost_captures: dict = {}  # {recording id: (app, node it should record, what it records now)}
        self._pending_since = 0.0
        self._last_xrun_log = float("-inf")
        self._xrun_hint_given = False
        self._chain_compare: set = set()  # channels whose whole effect chain is bypassed for a before/after listen
        self._hints_given: set = set()  # which kind of dropout advice was already written to the log
        self._last_dropout_note = ""  # what the latest dropout came right after, for the tooltip
        self._prev_devices: Optional[dict] = None
        self._prev_default_source: Optional[str] = None
        self._prev_streams: Optional[dict] = None
        self._load_total, self._load_blocks, self._load_worst = 0.0, 0, 0.0  # the whole session, for the bug report
        # 0.12.6: of that, the time spent waiting for Python's lock (held by the window) before the work could start
        self._wait_total, self._wait_ticks, self._wait_worst, self._wait_in_worst = 0.0, 0, 0.0, None
        self._wait = (0.0, 0.0)
        self._load_worst_at: Optional[float] = None  # 0.11.7: when the worst block was (wall clock), and seconds after the start
        self._load_worst_after = 0.0
        self._born = time.monotonic()
        self.tap_open = False  # the Effects window is showing the live voice display
        self._load = (0.0, 0.0)  # (average, worst) share of a block that Sluice's own work uses, recently
        self._known_inputs: Optional[set] = None
        self._notices: list = []
        self.recent_unassigned: dict = {}  # 0.12.4: assign key -> (name, last seen): apps that played outside every channel
        self._quiet_until = 0.0
        self._last_io_error = ""

    # --------------------------------------------------------------- lifecycle
    def start(self) -> None:
        # 0.15.0-beta.3: one more output beside the mixes: Broadcast without the microphone, for OBS's Desktop Audio
        self.graph = Graph(self.io.sample_rate, [m.id for m in self.mixer.mixes] + [autoroute.FEED])
        log.info(
            "starting: channels %s, mixes %s, %d Hz, %d frames per block",
            [c.id for c in self.mixer.channels],
            [m.id for m in self.mixer.mixes],
            self.io.sample_rate,
            self.io.blocksize,
        )
        self._settling(SETTLE_SECONDS)
        # 0.13.1-beta.2: every device is made in alphabetical order of its name. OBS and other apps list devices in the order they
        # were made, so "Sluice (Broadcast) for OBS", "Sluice (Browser) for OBS", "Sluice (Chat) for OBS"... come in that order.
        # (A device made later, such as a recording device turned on while Sluice runs, comes last until Sluice restarts.)
        makers = []
        for mix in self.mixer.mixes:
            if mix.sink_name:
                makers.append(
                    (
                        mix.description,
                        partial(self.system.ensure_null_sink, mix.sink_name, mix.description, True, mix.source_description),
                    )
                )
        makers.append(
            (
                autoroute.FEED_DESCRIPTION,
                partial(self.system.ensure_null_sink, autoroute.FEED_SINK, autoroute.FEED_DESCRIPTION, hidden=True),
            )
        )
        for channel in self.mixer.channels:
            makers.append((channel.description, partial(self._make_channel_sink, channel)))
            if channel.separate:
                makers.append((channel.solo_sink_description, partial(self._make_solo_sink, channel)))
        for _name, make in sorted(makers, key=lambda item: item[0].casefold()):
            self._guard(make)
        for channel in self.mixer.channels:
            self._load_effects(channel)
        self._sync_graph()
        self._push_gains(force=True)
        self.io.start(self.graph)
        self._started = True
        self.refresh_devices()  # (reads your real default devices before Sluice's become the default)
        self._take_over()
        self.apply_links()
        self.apply_rules(time.monotonic())
        self._captures = captures.recall(self.captures_path)  # 0.15.0-beta.6: put OBS's sources back (see captures.py)
        if self._captures:
            log.info("recordings to put back on Sluice's devices: %d", len(self._captures))
        log.info("started")

    def _take_over(self) -> None:
        """0.15.0: switch off WirePlumber's memory of where apps played (with it, an app started straight on a device Sluice had
        moved it to, where nothing linked it: Chrome and Discord went silent), set PipeWire's buffer to your choice, and make
        "Sluice: Desktop" and "Sluice: Mic" the default output and microphone (yours come back when Sluice quits)."""
        free = getattr(self.system, "free_filters", None)
        if free is not None:
            self._guard(free)
        forget = getattr(self.system, "forget_device_memory", None)
        if forget is not None:
            self._guard(forget)
        set_buffer = getattr(self.system, "set_buffer", None)
        if set_buffer is not None:
            self._guard(set_buffer, self.mixer.buffer_frames)
        take = getattr(self.system, "take_defaults", None)
        if take is None:
            return
        desktop = self.mixer.desktop
        mic = self.mixer.default_mic()
        self._guard(
            take,
            desktop.sink_name if desktop is not None else None,
            f"{mic.solo_sink_name}_mic" if mic is not None and mic.separate else None,
        )

    def set_buffer(self, frames: int) -> None:
        """0.15.0: PipeWire's buffer, at once (Settings › Audio); saved, and set again at every start."""
        self.mixer.buffer_frames = int(frames)
        set_buffer = getattr(self.system, "set_buffer", None)
        if set_buffer is not None:
            self._guard(set_buffer, int(frames))

    def shutdown(self, save_to: Optional[Path] = None) -> None:
        """Stop audio, optionally save the settings (plugin state is read once audio has stopped), clean up."""
        log.info("shutting down")
        if self._pending_xruns:
            self._log_dropouts(time.monotonic())
        self._started = False
        self.io.stop()
        if save_to is not None:
            try:
                self.save_config(save_to, backups=True)
            except OSError as exc:
                self._error(f"Could not save settings: {exc}")
        if self.captures_path is not None:  # 0.15.0-beta.6: what OBS records, to put back after Sluice starts again
            count = captures.remember(getattr(self, "recordings_now", []) or [], self._capture_nodes(), self.captures_path)
            if count:
                log.info("wrote down %d recording(s) on Sluice's devices, to put back at the next start", count)
        begin = getattr(self.system, "begin_shutdown", None)  # 0.12.4: at logout the audio server may be going away too
        if begin is not None:
            begin()
        self._guard(self._release_apps)
        self._guard(self.linker.shutdown)
        self._guard(self.system.cleanup)
        self._instances.clear()
        log.info("shut down cleanly")

    def _release_apps(self) -> None:
        """Before our devices vanish, put every app that is on one back on the normal output."""
        forget = getattr(self.system, "forget_routes", None)
        if forget is not None:  # 0.15.0: the apps follow the default output again, which is yours once more
            forget()
            return
        default = self.default_sink
        if not default or default.startswith(PREFIX):
            return
        for stream in self.system.list_streams():
            if stream.sink.startswith(f"{PREFIX}ch_"):
                try:
                    self.system.move_stream(stream.index, default)
                    log.info("released %s back to %s", stream.name, default)
                except Exception as exc:
                    log.warning("could not release %s: %s", stream.name, exc)

    def save_config(self, path: Optional[Path] = None, backups: bool = False) -> None:
        for instance in self._instances.values():
            instance.capture_state()
        self.mixer.save(path, backups=backups)

    def take_errors(self) -> list:
        errors, self.errors = self.errors, []
        if getattr(self.system, "connected", True) is False and not self.server_lost:
            # 0.15.0: Sluice's PipeWire connection ended (PipeWire or WirePlumber restarted): start afresh once it is back
            self.io.error = f"{reconnect.LOST_PREFIX}: the PipeWire connection ended"
        if self.graph is not None:
            for message in self.graph.take_errors():
                log.warning("%s", message)
                errors.append(message)
        if self.io.error:
            message, self.io.error = self.io.error, ""
            if reconnect.is_lost_message(message):
                self.server_lost = True
            if message != self._last_io_error:  # a failing callback repeats every block: log it once
                log.error("audio: %s", message)
            self._last_io_error = message
            errors.append(message)
        return errors

    def _error(self, message: str) -> None:
        shape = re.sub(r"\d+", "#", message)  # ids inside messages change every time: compare the shape
        if not self.errors or re.sub(r"\d+", "#", self.errors[-1]) != shape:
            log.warning("%s", message)
            self.errors.append(message)

    def _guard(self, fn, *args):
        try:
            result = fn(*args)
            self._guard_streak = 0
            return result
        except Exception as exc:  # an audio-server hiccup must never kill the UI
            self._guard_streak += 1
            if self._guard_streak >= GUARD_STREAK_LOST and not getattr(self.io, "demo", False):
                self.server_lost = True  # the same call failing again and again: the server is gone
            self._error(f"{type(exc).__name__}: {exc}")
            return None

    def take_notices(self) -> list:
        """Short messages worth showing once (a new microphone appeared)."""
        notices, self._notices = self._notices, []
        return notices

    def dropout_counts(self) -> tuple:
        """(dropouts shown in the status bar, how many of them came while Sluice itself was running late)."""
        total = max(0, self.io.xruns - self._xrun_base)
        return total, min(total, max(0, self.io.xruns_ours - self._ours_base))

    def larger_buffer_offer(self) -> Optional[int]:
        """The next larger audio buffer worth offering, or None: offered once three or more dropouts have been counted and the
        running size is still the saved one (after choosing one it waits for the next start, so it is not offered again)."""
        total, _ours = self.dropout_counts()
        running = self.io.blocksize
        if total < 3 or self.mixer.buffer_frames != running:
            return None
        bigger = [f for f in BUFFER_CHOICES if f > running]
        return bigger[0] if bigger else None

    def health_state(self) -> str:
        """0.15.0-beta.6: "ok", "crackle" or "bad" (the Audio health panel's light)."""
        return health.state(self.crackles, time.monotonic())

    def delay_offer(self) -> Optional[int]:
        """0.15.0-beta.6: the delay worth suggesting (frames): larger after crackles, one step back after a long quiet spell."""
        return health.offer(self.crackles, int(self.io.blocksize), time.monotonic(), self._born)

    def dropout_text(self) -> str:
        """ "0 dropouts", or for three or more, who is probably to blame: "12 dropouts · mostly elsewhere"."""
        total, ours = self.dropout_counts()
        text = f"{total} {'dropout' if total == 1 else 'dropouts'}"
        if total >= 3:  # one or two say nothing about who is to blame
            if ours * 2 >= total:
                text += " · mostly Sluice"
            elif ours * 4 <= total:
                text += " · mostly elsewhere"
        return text

    def rate_text(self) -> str:
        """ "48 kHz · 512 frames": the sample rate and the buffer."""
        rate = self.io.sample_rate
        khz = f"{rate / 1000:g}"
        text = f"{khz} kHz · {self.io.blocksize} frames"
        if self.buffer_pending():  # 0.12.1: a new size chosen, used after a restart: say so where the size is shown
            text += f" → {self.mixer.buffer_frames} after restart"
        return text

    def buffer_pending(self) -> bool:
        """True when the saved buffer size differs from the running one (it takes effect when Sluice starts again)."""
        return False  # 0.15.0: a new size is used at once (PipeWire's clock.force-quantum), so nothing waits for a restart

    def status_text(self) -> str:
        io = self.io
        return f"{io.sample_rate} Hz · {io.blocksize} frames · {self.dropout_text()}"

    def mark_glitch(self) -> str:
        """The person heard something that was not counted as a dropout: write down the moment and what was going on."""
        now = time.monotonic()
        found = events.before(now)
        load = events.load_average()
        total, ours = self.dropout_counts()
        log.warning(
            "MARKED BY YOU: a glitch was heard now (%d dropouts counted since Sluice started, %d of them Sluice's). "
            "What changed in the last 10 s: %s%s",
            total,
            ours,
            events.describe(found) if found else "nothing",
            f" ({load})" if load else "",
        )
        events.record("you marked a glitch here")
        return "Marked. The bug report will show this moment and what happened around it."

    def dropout_tooltip(self) -> str:
        total, ours = self.dropout_counts()
        text = (
            "A dropout is a moment the audio could not keep up: you may hear a click or a gap. It can come from Sluice or "
            "from any other program or device in the audio system. Dropouts while starting or changing effects are not "
            "counted."
        )
        average, worst = self._load
        if average > 0:
            text += f"\n\nSluice's own audio work is using about {average * 100:.0f}% of each block (worst recently: {worst * 100:.0f}%)."
        if total and self._last_dropout_note:
            text += f"\n\n{self._last_dropout_note} Plugging in a device or starting a call or game briefly rearranges the audio system, which is normal."
        if total:
            text += (
                f"\n\nOf the {total}, {ours} came while Sluice was running late and {total - ours} while it was keeping up, "
                "which points at something else: another program, a busy USB device, or the system itself."
            )
            if not self._last_dropout_note:
                text += (
                    "\n\nTo find the cause, run  pw-top  in a terminal and watch the ERR column. To give everything more room, "
                    "choose a larger buffer in Settings > Audio, or remove heavy effects."
                )
        return text

    def _note(self, text: str, level: int = logging.INFO) -> None:
        """Log a change in the audio system and remember it, so a dropout just after it can say so."""
        log.log(level, "%s", text)
        events.record(text)

    # ----------------------------------------------------------------- devices
    def _describe_device_changes(self) -> None:
        """Say which device appeared or went away (a count alone does not tell you what changed)."""
        now_devices = {("input", d.name): d.description for d in self.sources if not d.monitor and not d.name.startswith(PREFIX)}
        now_devices.update({("output", d.name): d.description for d in self.sinks if not d.name.startswith(PREFIX)})
        previous = self._prev_devices
        self._prev_devices = now_devices
        if previous is not None:
            for key in sorted(now_devices.keys() - previous.keys()):
                self._note(f"{key[0]} added: {now_devices[key]}")
            for key in sorted(previous.keys() - now_devices.keys()):
                self._note(f"{key[0]} removed: {previous[key]}")
        if self._prev_default_source is not None and self.default_source != self._prev_default_source:
            names = {d.name: d.description for d in self.sources}
            self._note(
                "default input changed from %s to %s"
                % (
                    names.get(self._prev_default_source, self._prev_default_source),
                    names.get(self.default_source, self.default_source),
                )
            )
        self._prev_default_source = self.default_source

    def refresh_devices(self) -> bool:
        """Re-read devices and defaults. Returns True if anything changed."""
        # if the audio server hiccups, keep what we knew instead of treating every device as unplugged
        sources = self._guard(self.system.list_sources)
        sinks = self._guard(self.system.list_sinks)
        if sources is not None and sinks is not None:
            self.sources, self.sinks = sources, sinks
            self.default_source = self._guard(self.system.default_source)
            self.default_sink = self._guard(self.system.default_sink)
        if self.default_sink and self.default_sink.startswith(PREFIX) and not self._warned_default:
            self._warned_default = True
            log.warning(
                "the default output is a Sluice device (%s); the Listen mix cannot use 'Default'. "
                "Pick your headphones in the Listen device list.",
                self.default_sink,
            )
            self._error("The system default output is a Sluice device: pick your headphones in the Listen list.")
        signature = (
            tuple(d.name for d in self.sources),
            tuple(d.name for d in self.sinks),
            self.default_source,
            self.default_sink,
        )
        changed = signature != self._signature
        self._signature = signature
        if changed:
            self._describe_device_changes()
        elif self._prev_devices is None:
            self._describe_device_changes()  # the first look: remember what is there, say nothing
        inputs = {d.name: d.description for d in self.sources if not d.monitor}
        if self._known_inputs is not None:  # not the first look: anything new was plugged in (or switched on) just now
            for name in inputs.keys() - self._known_inputs:
                self._notices.append(f"New microphone found: {inputs[name]}. Choose it in a channel's input list to use it.")
        self._known_inputs = set(inputs)
        self._last_refresh = time.monotonic()
        if changed:
            log.info(
                "devices: %d inputs, %d outputs, default output %s, default input %s",
                sum(not d.monitor for d in self.sources),
                len(self.sinks),
                self.default_sink,
                self.default_source,
            )
            log.debug("inputs: %s", [d.name for d in self.sources if not d.monitor])
            log.debug("outputs: %s", [d.name for d in self.sinks])
        return changed

    @staticmethod
    def _resolve(device: Optional[str], available: list, default: Optional[str]) -> Optional[str]:
        if device is None:
            return None
        name = default if device == "" else device
        if not name or name.startswith(PREFIX):  # never feed sluice back into itself
            return None
        return name if any(d.name == name for d in available) else None

    def resolve_source(self, device: str) -> Optional[str]:
        return self._resolve(device, self.sources, self.default_source)

    def resolve_mix_sink(self, mix: Mix) -> Optional[str]:
        if mix.sink_name:
            return mix.sink_name
        found = self._resolve(mix.device, self.sinks, self.default_sink)
        if found is None and mix.device and self.default_sink and not self.default_sink.startswith(PREFIX):
            # The chosen output is not here (unplugged, or settings copied from another computer): play on the system
            # default instead of going silent. It is not saved, so the choice returns when the device does.
            if mix.id not in self._loop_warned:
                self._loop_warned.add(mix.id)
                log.warning(
                    "output %s for mix '%s' is not available; using the system default %s", mix.device, mix.id, self.default_sink
                )
            return self._resolve("", self.sinks, self.default_sink)
        return found

    # ------------------------------------------------------------------- links
    def desired_links(self) -> tuple:
        """(links that should exist, True if some port was not found yet). 0.15.0-beta.15: the devices are resolved here
        (with the warnings about loops); which ports to link, and whether one is missing, is the service's (as below)."""
        rust = service.rust()
        if rust is not None:
            return self._desired_links_service(rust)
        snap = self.linker.snapshot()
        links: set = set()
        missing = False

        output_nodes = {self.resolve_mix_sink(m) for m in self.mixer.mixes} - {None}
        output_nodes |= {c.solo_sink_name for c in self.mixer.channels if c.separate}
        for channel in self.mixer.channels:
            in_ports = list(in_port_names(channel.id))
            sources = [channel.sink_name]  # apps assigned to the channel play into this sink
            for device in channel.devices:
                name = self.resolve_source(device)
                if not name:
                    continue
                if name.endswith(".monitor"):  # "what this output is playing": the sink node's own output ports
                    name = name[: -len(".monitor")]
                    if name in output_nodes:
                        if name not in self._loop_warned:
                            self._loop_warned.add(name)
                            log.warning(
                                "not using the monitor of %s on channel '%s': a mix plays into it, which would loop",
                                name,
                                channel.id,
                            )
                            self._error("A channel cannot take what your own output is playing: that would be a feedback loop.")
                        continue
                sources.append(name)
            for node in sources:
                outs = snap.outputs(node)
                if outs:
                    links |= _connect(outs, in_ports)
                elif node == channel.sink_name:
                    missing = True

        for mix in self.mixer.mixes:
            node = self.resolve_mix_sink(mix)
            if node is None:
                continue
            ins = snap.inputs(node)
            if ins:
                # while "hear broadcast" is on, the Listen output plays the Broadcast mix instead of the Listen mix
                source_mix = STREAM if (mix.kind == MONITOR and self.hear_broadcast) else mix.id
                links |= _connect(list(out_port_names(source_mix)), ins)
            else:
                missing = True

        feed_ins = snap.inputs(autoroute.FEED_SINK)  # 0.15.0-beta.3: the feed for OBS's Desktop Audio
        if feed_ins:
            links |= _connect(list(out_port_names(autoroute.FEED)), feed_ins)
        for channel in self.mixer.channels:  # a channel's own recording device carries just that channel
            if channel.separate:
                ins = snap.inputs(channel.solo_sink_name)
                if ins:
                    links |= _connect(list(out_port_names(f"solo_{channel.id}")), ins)
                else:
                    missing = True
        return links, missing

    def _channel_sources(self, output_nodes: set) -> list:
        """[(channel, the nodes playing into it)]: its own sink, then its devices (a monitor of one of Sluice's own outputs is
        refused: it would loop)."""
        out = []
        for channel in self.mixer.channels:
            sources = [channel.sink_name]
            for device in channel.devices:
                name = self.resolve_source(device)
                if not name:
                    continue
                if name.endswith(".monitor"):
                    name = name[: -len(".monitor")]
                    if name in output_nodes:
                        if name not in self._loop_warned:
                            self._loop_warned.add(name)
                            log.warning(
                                "not using the monitor of %s on channel '%s': a mix plays into it, which would loop",
                                name,
                                channel.id,
                            )
                            self._error("A channel cannot take what your own output is playing: that would be a feedback loop.")
                        continue
                sources.append(name)
            out.append((channel, sources))
        return out

    def _desired_links_service(self, rust) -> tuple:
        snap = self.linker.snapshot()
        output_nodes = {self.resolve_mix_sink(m) for m in self.mixer.mixes} - {None}
        output_nodes |= {c.solo_sink_name for c in self.mixer.channels if c.separate}
        outputs, inputs = {}, {}
        channels = []
        for channel, sources in self._channel_sources(output_nodes):
            for node in sources:
                outputs.setdefault(node, list(snap.outputs(node)))
            channels.append({"sink": channel.sink_name, "sources": sources, "in_ports": list(in_port_names(channel.id))})
        mixes = []
        for mix in self.mixer.mixes:
            node = self.resolve_mix_sink(mix)
            source_mix = STREAM if (mix.kind == MONITOR and self.hear_broadcast) else mix.id
            if node is not None:
                inputs.setdefault(node, list(snap.inputs(node)))
            mixes.append({"node": node, "out_ports": list(out_port_names(source_mix))})
        feeds = [{"node": autoroute.FEED_SINK, "out_ports": list(out_port_names(autoroute.FEED)), "required": False}]
        for channel in self.mixer.channels:
            if channel.separate:
                feeds.append(
                    {"node": channel.solo_sink_name, "out_ports": list(out_port_names(f"solo_{channel.id}")), "required": True}
                )
        for feed in feeds:
            inputs.setdefault(feed["node"], list(snap.inputs(feed["node"])))
        plan = {"outputs": outputs, "inputs": inputs, "channels": channels, "mixes": mixes, "feeds": feeds}
        links, missing = rust.routing_desired_links(json.dumps(plan))
        return set(links), missing

    def apply_links(self) -> None:
        self._refreshes_since_link = 0
        desired, missing = self.desired_links()
        failed = self._guard(self.linker.sync, desired)
        self._link_retry = missing or bool(failed)
        added, removed = desired - self._last_links, self._last_links - desired
        if added or removed:
            self._note(f"links changed: {len(desired)} wanted (+{len(added)}, -{len(removed)})")
            for out_port, in_port in sorted(added):
                log.debug("link + %s -> %s", out_port, in_port)
            for out_port, in_port in sorted(removed):
                log.debug("link - %s -> %s", out_port, in_port)
        self._last_links = set(desired)
        self._share_link_sinks()
        failed = set(failed or ())
        if failed and failed != self._last_failed:
            log.warning("could not create %d link(s), will retry: %s", len(failed), sorted(failed)[:6])
        elif self._last_failed and not failed:
            log.info("all links are in place now")
        self._last_failed = failed
        if missing:
            log.debug("some ports do not exist yet; will retry")

    # ------------------------------------------------------------------- apps

    def _share_link_sinks(self) -> None:
        """Tell the graph watcher which devices matter (0.15.0: the audio system reads where apps play from its own picture of
        PipeWire, so it is no longer told which sink each app is linked into)."""
        watcher = getattr(self.linker, "watcher", None)
        if watcher is not None and hasattr(watcher, "watch"):
            names = {self.resolve_mix_sink(m) for m in self.mixer.mixes}
            names |= {self.resolve_source(d) for c in self.mixer.channels for d in c.devices}
            names |= {self.default_sink, self.default_source}
            watcher.watch({n for n in names if n})

    def _describe_stream_changes(self, streams: list) -> None:
        """Apps starting and stopping playback: a call or a game starting rearranges the audio graph for a moment."""
        current = {s.index: s.name for s in streams if not s.name.lower().startswith("sluice")}
        previous = self._prev_streams
        self._prev_streams = current
        if previous is None:
            return
        for index in sorted(current.keys() - previous.keys()):
            self._note(f"app started playing: {current[index]}")
        for index in sorted(previous.keys() - current.keys()):
            events.record(f"app stopped playing: {previous[index]}")
            log.debug("app stopped playing: %s", previous[index])

    def apply_rules(self, now: float) -> bool:
        """Move apps onto their channel's sink. True if the list of playing apps changed."""
        self._last_rules = now
        streams = self._guard(self.system.list_streams) or []
        signature = tuple((s.index, s.key, s.sink) for s in streams)
        changed = signature != self._stream_signature
        self._stream_signature = signature
        self.streams = streams
        if changed and self.graph is not None:
            self._push_feed_gains()  # OBS may have started playing into a channel: the feed leaves that one out
        self._describe_stream_changes(streams)
        rust = service.rust()
        if rust is not None:  # 0.15.0-beta.15: the service decides (the same rules as the Python below, the fallback)
            self._apply_rules_service(rust, streams, now)
            return changed
        self._remember_unassigned(streams, now)
        return self._apply_rules_python(streams, now, changed)

    def _remember_unassigned(self, streams: list, now: float) -> None:
        for (
            stream
        ) in streams:  # 0.12.4: remembered for a while, so one that only plays now and then (alerts) can be put on a channel
            if self.channel_for_stream(stream) is None and not stream.sink.startswith(PREFIX):
                self.recent_unassigned[stream.assign_key] = (stream.name, now)
        for key in [k for k, (_n, seen) in self.recent_unassigned.items() if now - seen > UNASSIGNED_MEMORY]:
            del self.recent_unassigned[key]
        for key in list(self.recent_unassigned)[:-UNASSIGNED_KEEP]:
            del self.recent_unassigned[key]

    def _apply_rules_python(self, streams: list, now: float, changed: bool) -> bool:
        """The Python version of the rules (until 0.15.0-beta.16: the fallback, and what the service is checked against)."""
        live_indexes = {s.index for s in streams}
        for index in [i for i in self._move_history if i not in live_indexes]:  # 0.12.4: forget streams that have ended
            del self._move_history[index]
        for index in [i for i in self._sent_to if i not in live_indexes]:
            del self._sent_to[index]
        live = {(s.index, s.sink) for s in streams}
        for key in [k for k in self._move_backoff if (k[0], k[2]) not in live and self._move_backoff[k] < now]:
            del self._move_backoff[key]

        for stream in streams:
            target = self._target_sink(stream)
            if target is None or stream.sink == target:
                continue
            key = (stream.index, stream.sink, target)
            if self._move_backoff.get(key, 0.0) > now:
                continue
            history = [t for t in self._move_history.get(stream.index, []) if now - t < FIGHT_WINDOW]
            # 0.15.0: only a move back counts as a fight (Sluice had put it on this target and something took it off); you
            # moving an app from channel to channel quickly is not one (with Desktop, every app is moved, so it came up)
            moved_back = self._sent_to.get(stream.index) == target
            if not moved_back:
                history = []
            if len(history) >= FIGHT_MOVES:
                self._move_backoff[key] = now + FIGHT_PAUSE
                self._move_history[stream.index] = []
                self._error(f"{stream.name} keeps being moved back by something else; Sluice will leave it alone for a minute.")
                continue
            try:
                self.system.move_stream(stream.index, target)
                history.append(now)
                self._move_history[stream.index] = history
                self._sent_to[stream.index] = target
                log.info("moved %s (stream %d) from %s to %s", stream.name, stream.index, stream.sink, target)
                if self._internal_sink(stream.sink):
                    self._notices.append(
                        f"Sluice moved {stream.name} off \u201c{self._sink_label(stream.sink)}\u201d, one of "
                        f"Sluice's own outputs: playing there, it would skip your faders and mutes."
                    )
            except Exception as exc:
                self._move_backoff[key] = now + MOVE_RETRY_SECONDS
                if not self._stream_still_there(stream.index):  # 0.12.4: it stopped while being moved (a game opening and
                    log.info("%s (stream %d) stopped before it could be moved", stream.name, stream.index)  # closing streams)
                    continue
                self._error(f"Could not move {stream.name}: {exc}")
        return changed

    def routing_world(self) -> dict:
        """0.15.0-beta.15: what the service needs to know to decide where each app goes."""
        desktop = self.mixer.desktop
        return {
            "prefix": PREFIX,
            "default_sink": self.default_sink or "",
            "desktop_sink": desktop.sink_name if desktop is not None else None,
            "virtual_sinks": [d.name for d in self.sinks if getattr(d, "virtual", False)],
            "channels": [
                {"sink": c.sink_name, "apps": [[app, sorted(self.catalog.expand(app))] for app in c.apps]}
                for c in self.mixer.channels
            ],
        }

    def routing_state(self) -> dict:
        return {
            "history": {str(i): list(times) for i, times in self._move_history.items()},
            "sent_to": {str(i): target for i, target in self._sent_to.items()},
            "backoff": [[i, sink, target, until] for (i, sink, target), until in self._move_backoff.items()],
            "recent": [[key, name, seen] for key, (name, seen) in self.recent_unassigned.items()],
        }

    def _set_routing_state(self, state: dict) -> None:
        self._move_history = {int(i): list(times) for i, times in state["history"].items()}
        self._sent_to = {int(i): target for i, target in state["sent_to"].items()}
        self._move_backoff = {(int(i), sink, target): until for i, sink, target, until in state["backoff"]}
        self.recent_unassigned = {key: (name, seen) for key, name, seen in state["recent"]}

    def _apply_rules_service(self, rust, streams: list, now: float) -> None:
        """0.15.0-beta.15: the service decides which apps to move and which to leave (something keeps moving them back);
        the moves are made here, through the audio system, and the service is told how each went."""
        listed = [
            {"index": s.index, "key": s.assign_key, "name": s.name, "sink": s.sink, "names": sorted(s.names)} for s in streams
        ]
        plan = json.loads(
            rust.routing_plan(json.dumps(self.routing_world()), json.dumps(self.routing_state()), json.dumps(listed), now)
        )
        results = []
        for action in plan["actions"]:
            if action["do"] == "fight":
                self._error(
                    f"{action['name']} keeps being moved back by something else; Sluice will leave it alone for a minute."
                )
                continue
            index, name, source, target = action["index"], action["name"], action["from"], action["target"]
            try:
                self.system.move_stream(index, target)
                ok = True
                log.info("moved %s (stream %d) from %s to %s", name, index, source, target)
                if action["internal_from"]:
                    self._notices.append(
                        f"Sluice moved {name} off \u201c{self._sink_label(source)}\u201d, one of "
                        f"Sluice's own outputs: playing there, it would skip your faders and mutes."
                    )
            except Exception as exc:
                ok = False
                if not self._stream_still_there(index):
                    log.info("%s (stream %d) stopped before it could be moved", name, index)
                else:
                    self._error(f"Could not move {name}: {exc}")
            results.append({**action, "ok": ok})
        state = {k: plan[k] for k in ("history", "sent_to", "backoff", "recent")}
        if results:
            state = json.loads(rust.routing_record(json.dumps(state), json.dumps(results), now))
        self._set_routing_state(state)

    def channel_for_stream(self, stream: Stream) -> Optional[Channel]:
        return self.mixer.channel_for_stream(stream, self.catalog.expand)

    def app_label(self, key: str) -> str:
        """A readable name for something a channel remembers (a binary, a Steam game id...)."""
        label = self.catalog.label(key)
        if label:
            return label
        if key.startswith(STEAM_PREFIX):
            # 0.15.0-beta.10: a Steam game the list does not know (installed after Sluice started): read the list again, at
            # most once a minute for each game
            # (at most once a minute in all, and once in ten minutes for a game that was not found: the list is read on
            # the window's thread)
            now = time.monotonic()
            if now - self._label_rescans.get(key, -1e9) > 600.0 and now - self._last_rescan > 60.0:
                self._label_rescans[key] = self._last_rescan = now
                if self.catalog.rescan():
                    label = self.catalog.label(key)
                    if label:
                        return label
        wanted = self.catalog.expand(key)
        for stream in self.streams:
            if key in stream.names or not stream.names.isdisjoint(wanted):
                name = plain_stream_name(stream)
                if key.startswith(STEAM_PREFIX) and self.mixer.app_names.get(key) != name:
                    self.mixer.app_names[key] = name  # (kept, so the card has a name when the game is not running)
                    for old in list(self.mixer.app_names)[:-200]:
                        del self.mixer.app_names[old]
                return name
        if key in self.mixer.app_names:
            return self.mixer.app_names[key]
        if key.startswith(STEAM_PREFIX):
            return f"Steam game {key[len(STEAM_PREFIX) :]}"
        return key

    def app_icon(self, key: str) -> str:
        """The icon name or file for something a channel remembers: from its desktop entry, else from what the playing
        program says about itself, else Steam's icon for a game id. "" when nothing is known (the interface draws a letter)."""
        icon = self.catalog.icon(key)
        if icon:
            return icon
        wanted = self.catalog.expand(key)
        for stream in self.streams:
            if (key in stream.names or not stream.names.isdisjoint(wanted)) and stream.icon:
                return stream.icon
        if key.startswith(STEAM_PREFIX):
            return f"steam_icon_{key[len(STEAM_PREFIX) :]}"
        return ""

    def _stream_still_there(self, index: int) -> bool:
        """Whether an app's stream still exists (asked again after a move failed: most failures are a stream that ended)."""
        try:
            return any(s.index == index for s in self.system.list_streams())
        except Exception:  # cannot tell: report the failure
            return True

    def _target_sink(self, stream: Stream) -> Optional[str]:
        if self._someone_elses(stream.sink):
            return None  # 0.15.0-beta.5: left where another program put it (Discord's screen share, say)
        channel = self.channel_for_stream(stream)
        if channel is not None:
            return channel.sink_name
        desktop = self.mixer.desktop
        if desktop is not None:  # 0.15.0: every app on no other channel plays into "Sluice: Desktop"
            return desktop.sink_name
        if stream.sink.startswith(f"{PREFIX}ch_") or self._internal_sink(stream.sink):  # on a channel it no longer belongs
            default = self.default_sink  # to, or on Sluice's own outputs
            if default and not default.startswith(PREFIX):
                return default
        return None

    def _someone_elses(self, sink: str) -> bool:
        """0.15.0-beta.5: an output another program made for its own use, such as the one Discord's screen share records
        ("discord_capture"): an app playing there was put there on purpose, so Sluice leaves it. A beta report had Chrome
        taken off it three times (and Discord putting it back), which would cut the sound out of a screen share. Sound cards,
        Sluice's own devices, and the output that was your default before Sluice (a loopback such as "Stereo (Elgato)") are
        not that: apps on those are still moved."""
        if not sink or sink.startswith(PREFIX) or sink == self.default_sink:
            return False
        return any(d.name == sink and d.virtual for d in self.sinks)

    def routed_elsewhere(self, key: str) -> str:
        """0.15.0-beta.6: the output another program put this app on (Sluice leaves it there), or ""."""
        for stream in self.streams:
            if key in (stream.assign_key, stream.key) and self._someone_elses(stream.sink):
                device = next((d for d in self.sinks if d.name == stream.sink), None)
                return device.description if device is not None else stream.sink
        return ""

    def _sink_label(self, sink: str) -> str:
        """What the desktop calls one of Sluice's outputs."""
        for mix in self.mixer.mixes:
            if mix.sink_name == sink:
                return mix.description
        for channel in self.mixer.channels:
            if channel.solo_sink_name == sink:
                return channel.solo_sink_description
        return sink

    def _internal_sink(self, sink: str) -> bool:
        """0.12.4: Sluice's own outputs that no app should play into: the Broadcast feed (and the Recording mix's) and the
        recording devices' feeds. They are what OBS records, so an app playing there would skip every fader and mute. (Your
        desktop lists them as ordinary outputs, so it is easy to pick one by mistake.)"""
        if not sink.startswith(PREFIX) or sink.startswith(f"{PREFIX}ch_"):
            return False
        return True

    def tick(self, now: Optional[float] = None) -> set:
        """Call a few times a second. Returns what changed: {'devices', 'streams'}."""
        now = time.monotonic() if now is None else now
        changed: set = set()
        relink = False
        if now - self._last_refresh >= self.refresh_seconds:
            if self.refresh_devices():
                changed.add("devices")
                relink = True
            self._refreshes_since_link += 1
            watcher = getattr(self.linker, "watcher", None)
            if watcher is not None and watcher.running():
                if self._refreshes_since_link >= RELINK_SAFETY:
                    relink = True
            elif self._refreshes_since_link >= RELINK_EVERY:
                relink = True  # ports can also appear or vanish without the device list changing; checking costs a few
                #                small processes (pw-link), so it is done every few seconds, not every tick
        watcher = getattr(self.linker, "watcher", None)
        graph_changed = watcher is not None and watcher.running() and watcher.take_changed()
        if graph_changed:
            relink = True  # PipeWire says a port or a link came or went
        # 0.15.0-beta.10: the apps are looked at as soon as PipeWire's graph changes, not only twice a second. A program that
        # starts playing is first put on the default device (Desktop) by the audio system; Sluice then moves it to its
        # channel, and that took up to half a second (a report showed OBS and Chrome moved again each time they started).
        if graph_changed or now - self._last_rules >= RULES_SECONDS:
            if self.apply_rules(now):
                changed.add("streams")
        restarted = getattr(self.system, "wireplumber_restarted", None)
        if restarted is not None and self._guard(restarted):
            # 0.15.0: WirePlumber started again (an update, or someone restarted it): it forgot Sluice's defaults and where
            # Sluice sent each app, and switched its memory back on. Take them again; the rules move the apps back.
            self._note("WirePlumber started again: Sluice is the default output and microphone again")
            self._take_over()
            self._stream_signature = None
            relink = True
        if relink or self._link_retry:
            self.apply_links()
        if relink or self._raw_check_due(now, watcher):
            self.check_raw_mic(now)
        xruns = self.io.xruns
        average, worst = self.io.take_load()
        wait = getattr(self.io, "take_wait", lambda: None)()
        if wait is not None and (average or worst):
            self._wait_total += wait[0]
            self._wait_ticks += 1
            self._wait_worst = max(self._wait_worst, wait[1])
            self._wait = (0.7 * self._wait[0] + 0.3 * wait[0] if self._wait[0] else wait[0], max(wait[1], self._wait[1] * 0.9))
        if average or worst:
            self._load_total += average
            self._load_blocks += 1
            if worst > self._load_worst:
                self._load_worst = worst
                if wait is not None:
                    self._wait_in_worst = wait[2]
                self._load_worst_at, self._load_worst_after = time.time(), time.monotonic() - self._born
            self._load = (0.7 * self._load[0] + 0.3 * average if self._load[0] else average, max(worst, self._load[1] * 0.9))
        if now < self._quiet_until:
            self._xrun_base = xruns
            self._ours_base = self.io.xruns_ours
        self.crackles.update(self.dropout_counts()[0], now)
        if xruns > self._logged_xruns:
            if not self._pending_xruns:
                self._pending_since = now
            self._pending_xruns += xruns - self._logged_xruns
            self._logged_xruns = xruns
        if self._pending_xruns and now - self._last_xrun_log >= XRUN_LOG_SECONDS:
            self._log_dropouts(now)
        return changed

    def worst_block(self) -> tuple:
        """(wall-clock time, seconds after Sluice started) of the session's worst audio block, or (None, 0.0)."""
        return self._load_worst_at, self._load_worst_after

    def wait_stats(self) -> Optional[tuple]:
        """0.12.6: (average, worst, in the session's worst block) share of a block's time spent waiting for Python's lock, or
        None when the audio client cannot measure it."""
        if not self._wait_ticks:
            return None
        return self._wait_total / self._wait_ticks, self._wait_worst, self._wait_in_worst

    def load_stats(self) -> tuple:
        """(average, worst, samples): the share of a block's time Sluice's own audio work used over the whole session."""
        average = self._load_total / self._load_blocks if self._load_blocks else 0.0
        return average, self._load_worst, self._load_blocks

    def _raw_check_due(self, now: float, watcher) -> bool:
        """Whether to run the doubled-audio check now: after PipeWire changed (``relink``), while a warning waits out its grace
        time, and at least every RAW_SAFETY_SECONDS (it reads Sluice's own picture of PipeWire: no process is started)."""
        since = now - self._last_raw_check
        if watcher is None or not watcher.running():
            return since >= doubled.CHECK_SECONDS
        if self._raw_first_seen and since >= doubled.CHECK_SECONDS:
            return True
        return since >= RAW_SAFETY_SECONDS

    def _mic_device(self, channel) -> str:
        if not channel.devices:
            return ""
        return self.resolve_source(channel.devices[0]) or ""

    def check_raw_mic(self, now: float) -> None:
        """0.15.0: the recording check (one check in place of 0.14's raw-microphone, monitor, loop and headphones warnings):
        an app that records Sluice: Broadcast and also a part of it again. Also keeps ``recorded`` (who records what) for the
        OBS badges and the Output panel.

        0.15.0-beta.3: first sets up the apps it can (see autoroute: OBS's Desktop Audio, voice apps' microphone), then also
        warns about an app that records its own sound back (OBS recording "Sluice: OBS") and about OBS recording Desktop only."""
        self._last_raw_check = now
        listing = getattr(self.system, "list_recordings", None)
        if listing is not None:
            recs = self._guard(listing)
            if recs is None:
                return
            if self._auto_route(recs, now):
                recs = self._guard(listing) or recs  # what they record after the moves
            self.recordings_now = list(recs)
            if self._captures and self._restore_captures(recs, now):
                recs = self._guard(listing) or recs
                self.recordings_now = list(recs)
            found_list = [(r.app, r.source) for r in recs if r.source]
        else:
            recordings = getattr(self.system, "recordings", None)
            if recordings is None:
                return
            found_list = self._guard(recordings)
            if found_list is None:
                return
        self.recorded = doubled.recorded_by(found_list)
        if self.hear_only() != getattr(self, "_heard", None):
            self._push_gains()  # (Hear my stream follows what OBS records)
        stream_mix = self.mixer.mix(STREAM)

        def in_broadcast(channel) -> bool:
            return stream_mix is not None and not stream_mix.mute and self.mixer.route_gain(channel, stream_mix) > 0.0

        listen = self.mixer.mix(MONITOR)
        listen_sink = (self.resolve_mix_sink(listen) or "") if listen is not None else ""
        found = {}
        info: dict = {}
        for app, twice in doubled.find(found_list, self.mixer.channels, in_broadcast, self._mic_device, listen_sink).items():
            found[app + doubled.KEY] = doubled.message(app, twice)
            info[app + doubled.KEY] = ("doubled", app, twice)
        playing: dict = {}
        for stream in self.streams:
            channel = self.channel_for_stream(stream)
            if channel is not None:
                playing.setdefault(channel.id, set()).update({stream.name, *stream.names})
        for app, back in doubled.loops(found_list, self.mixer.channels, playing, in_broadcast).items():
            found[app + doubled.LOOP_KEY] = doubled.loop_message(app, back)
            info[app + doubled.LOOP_KEY] = ("loop", app, back)
        recorder = lambda app: doubled.friendly(app) == "OBS" or app.lower() in autoroute.RECORDERS  # noqa: E731
        from . import app_setup

        for app, nodes in doubled.by_app(found_list).items():  # 0.15.0-beta.4: a channel OBS has no source for
            if recorder(app) and nodes & (self._part_nodes() - {m.sink_name + "_mic" for m in self.mixer.mixes if m.sink_name}):
                unrecorded = app_setup.obs_missing(self, nodes)
                if unrecorded:
                    found[app + doubled.UNRECORDED_KEY] = doubled.unrecorded_message(app, unrecorded)
                    info[app + doubled.UNRECORDED_KEY] = ("unrecorded", app, unrecorded)
        for app in doubled.missing(found_list, self._part_nodes(), self._desktop_sink(), recorder):
            heard = [c.label for c in self.mixer.channels if not c.devices and not c.is_desktop and in_broadcast(c)]
            found[app + doubled.MISSING_KEY] = doubled.missing_message(app, heard)
            info[app + doubled.MISSING_KEY] = ("missing", app, heard)
        self.raw_info.update(info)
        for key in [k for k in self._raw_first_seen if k not in found]:
            self.raw_mic.pop(key, None)  # gone from the top bar at once
            if now - self._raw_last_seen.get(key, 0.0) >= doubled.FORGET_SECONDS:  # and forgotten only after a minute, so
                del self._raw_first_seen[key]  # OBS reconnecting its sources does not log and show the warning again
                self._raw_reported.discard(key)
                self._raw_last_seen.pop(key, None)
        for key, text in found.items():
            self._raw_last_seen[key] = now
            first = self._raw_first_seen.setdefault(key, now)
            if key in self._raw_reported:
                if f"doubled:{key}" not in self.mixer.hints_seen:
                    self.raw_mic[key] = text  # back after a moment away: shown again, without a new log line
                continue
            wait = doubled.UNRECORDED_SECONDS if key.endswith(doubled.UNRECORDED_KEY) else doubled.SECONDS
            if now - first < wait:
                continue
            self._raw_reported.add(key)
            if f"doubled:{key}" in self.mixer.hints_seen:
                continue  # "don't remind me" was chosen for this one
            self.raw_mic[key] = text
            self._note(text, logging.WARNING)

    # ------------------------------------------------------- 0.15.0-beta.3: apps that set themselves up
    def _desktop_sink(self) -> str:
        desktop = self.mixer.desktop
        return desktop.sink_name if desktop is not None else f"{PREFIX}desktop"

    def _part_nodes(self) -> set:
        """The parts of Broadcast an app can record, the microphones' devices left out: Sluice: Broadcast and every other
        channel's own device."""
        nodes = {m.sink_name + "_mic" for m in self.mixer.mixes if m.kind == STREAM and m.sink_name}
        nodes |= {f"{c.solo_sink_name}_mic" for c in self.mixer.channels if c.separate and not c.devices}
        return nodes

    def mic_target(self) -> Optional[str]:
        mic = self.mixer.default_mic()
        return f"{mic.solo_sink_name}_mic" if mic is not None and mic.separate else None

    def _auto_route(self, recs: list, now: float) -> bool:
        """Make the moves autoroute plans. Returns whether any was made."""
        raw = {self._mic_device(c) for c in self.mixer.channels if c.devices} - {""}
        moves = autoroute.plan(
            recs,
            desktop_sink=self._desktop_sink(),
            part_nodes=self._part_nodes(),
            raw_mics=raw,
            mic_target=self.mic_target(),
            obs_auto=self.mixer.obs_desktop_auto,
            voice_auto=self.mixer.voice_mic_auto,
            skip=self.mixer.mic_auto_skip,
        )
        live = {r.index for r in recs}
        for table in (self._rec_moved, self._rec_history, self._rec_backoff, self._rec_pending):
            for index in [i for i in table if i not in live]:
                del table[index]
        mover = getattr(self.system, "move_recording", None)
        if mover is None or not moves:
            return False
        names = {r.index: r.names for r in recs}
        made = False
        for move in moves:
            if self._rec_backoff.get(move.index, 0.0) > now:
                continue
            pending = self._rec_pending.get(move.index)
            if pending is not None and pending[0] == move.target and now - pending[1] < REC_PENDING_SECONDS:
                continue  # just asked for: WirePlumber links it in a moment (asking again would look like a fight)
            history = [t for t in self._rec_history.get(move.index, []) if now - t < FIGHT_WINDOW]
            if move.kind != "obs-back" and len(history) >= FIGHT_MOVES:
                self._rec_backoff[move.index] = now + FIGHT_PAUSE
                self._rec_history[move.index] = []
                log.info("%s keeps changing what it records back; Sluice leaves it alone for a minute", move.app)
                continue
            try:
                mover(move.index, move.target)
            except Exception as exc:
                self._rec_backoff[move.index] = now + MOVE_RETRY_SECONDS
                log.info("could not change what %s records: %s", move.app, exc)
                continue
            made = True
            self._rec_pending[move.index] = (move.target, now)
            history.append(now)
            self._rec_history[move.index] = history
            log.info(
                "%s (recording %d) now records %s (it recorded %s)",
                move.app,
                move.index,
                move.target or "its own choice",
                move.was,
            )
            if move.kind == "obs-back":
                self._rec_moved.pop(move.index, None)
                continue
            self._rec_moved[move.index] = (move.kind, move.was, move.app, names.get(move.index, frozenset()))
            told = (move.kind, doubled.friendly(move.app))
            if told not in self._auto_told:  # once per app a session (Discord opens a new recording for every call)
                self._auto_told.add(told)
                self._auto_notices.append((autoroute.notice(move), f"{move.kind}:{told[1]}"))
        return made

    def take_auto_notices(self) -> list:
        """[(text, undo token)] since the last call: what Sluice set up in other apps (the window shows them with Undo)."""
        notices, self._auto_notices = self._auto_notices, []
        return notices

    def undo_auto(self, token: str) -> None:
        """Undo what autoroute did for one app: "mic:Discord" gives Discord its own microphone back and leaves it alone from now
        on; "obs:OBS" turns "OBS gets all your channels" off (its Desktop Audio goes back to Sluice: Desktop)."""
        kind, _, app = token.partition(":")
        if kind == "obs":
            self.set_obs_desktop_auto(False)
            return
        mover = getattr(self.system, "move_recording", None)
        skip = {app.lower()}
        for index, (moved_kind, was, moved_app, names) in list(self._rec_moved.items()):
            if moved_kind != "mic" or doubled.friendly(moved_app) != app:
                continue
            skip |= {n for n in names if n in autoroute.VOICE_APPS}
            if mover is not None:
                self._guard(mover, index, None)
            self._rec_moved.pop(index, None)
            log.info("undo: %s records its own choice again (%s), and Sluice leaves it alone", moved_app, was)
        for name in sorted(skip):
            if name not in self.mixer.mic_auto_skip:
                self.mixer.mic_auto_skip.append(name)
        del self.mixer.mic_auto_skip[:-50]

    def use_sluice_mic(self, app: str) -> None:
        """Give one voice app Sluice: Mic now (Set up your apps' "Use Sluice: Mic"), and take it off the Undo list."""
        target = self.mic_target()
        raw = {self._mic_device(c) for c in self.mixer.channels if c.devices} - {""}
        mover = getattr(self.system, "move_recording", None)
        for rec in self.recordings_now:
            if doubled.friendly(rec.app) != app or rec.source not in raw or target is None or mover is None:
                continue
            self.mixer.mic_auto_skip = [n for n in self.mixer.mic_auto_skip if n not in rec.names and n != app.lower()]
            if self._guard(mover, rec.index, target) is not False:
                self._rec_moved[rec.index] = ("mic", rec.source, rec.app, rec.names)
                log.info("%s now records %s (Set up your apps)", rec.app, target)
        self.check_raw_mic(time.monotonic())

    def set_obs_desktop_auto(self, on: bool) -> None:
        self.mixer.obs_desktop_auto = bool(on)
        self.check_raw_mic(time.monotonic())  # at once: on, or back to Sluice: Desktop

    def set_voice_mic_auto(self, on: bool) -> None:
        self.mixer.voice_mic_auto = bool(on)
        if not on:  # off: every voice app Sluice moved gets its own microphone back
            mover = getattr(self.system, "move_recording", None)
            for index, (kind, *_rest) in list(self._rec_moved.items()):
                if kind == "mic" and mover is not None:
                    self._guard(mover, index, None)
                    self._rec_moved.pop(index, None)
        else:
            self.mixer.mic_auto_skip.clear()  # on again: the apps Undo was pressed for are set up too
        self.check_raw_mic(time.monotonic())

    # ------------------------------------------------------- 0.15.0-beta.6: OBS's sources after a restart
    def _capture_nodes(self) -> set:
        """Sluice's devices a recording app can record."""
        nodes = {m.sink_name + "_mic" for m in self.mixer.mixes if m.sink_name}
        nodes |= {f"{c.solo_sink_name}_mic" for c in self.mixer.channels if c.separate}
        nodes |= {self._desktop_sink(), autoroute.FEED_SINK}
        return nodes

    def capture_name(self, node: str) -> str:
        for mix in self.mixer.mixes:
            if mix.sink_name and node == mix.sink_name + "_mic":
                return mix.source_description
        for channel in self.mixer.channels:
            if node == f"{channel.solo_sink_name}_mic":
                return channel.solo_description
        if node == autoroute.FEED_SINK:
            return autoroute.FEED_DESCRIPTION
        if node == self._desktop_sink():
            return "Sluice: Desktop"
        return node

    def _restore_captures(self, recs: list, now: float) -> bool:
        """Put each recording written down at quit back on the device it recorded. Returns whether any was moved."""
        mover = getattr(self.system, "move_recording", None)
        elapsed = now - self._born
        moved = False
        if mover is not None and elapsed <= captures.RESTORE_SECONDS:
            for index, node in captures.plan(self._captures, recs, self._capture_nodes()):
                if (
                    self._rec_pending.get(index, (None, -99.0))[0] == node
                    and now - self._rec_pending[index][1] < REC_PENDING_SECONDS
                ):
                    continue
                try:
                    mover(index, node)
                except Exception as exc:  # noqa: BLE001 - it may have closed meanwhile
                    log.debug("could not put recording %s back: %s", index, exc)
                    continue
                self._rec_pending[index] = (node, now)
                log.info("put a recording back on %s after Sluice started (recording %s)", self.capture_name(node), index)
                events.record(f"recording put back on {self.capture_name(node)}")
                moved = True
        lost = captures.lost(self._captures, recs)
        back = {e["index"] for e in self._captures} - set(lost)
        self._captures = [e for e in self._captures if e["index"] not in back and any(r.index == e["index"] for r in recs)]
        if elapsed >= captures.LOST_AFTER:
            self.lost_captures = {
                i: (app, self.capture_name(node), self.capture_name(on) if on else "") for i, (app, node, on) in lost.items()
            }
            for i in list(self.lost_captures):
                if i not in {e["index"] for e in self._captures}:
                    del self.lost_captures[i]
        if not self._captures:
            self.lost_captures = {}
        return moved

    def reconnect_capture(self, index: int) -> str:
        """The "needs a look" Reconnect button."""
        entry = next((e for e in self._captures if e["index"] == index), None)
        mover = getattr(self.system, "move_recording", None)
        if entry is None or mover is None:
            self.lost_captures.pop(index, None)
            return "That recording is gone."
        try:
            mover(index, entry["node"])
        except Exception as exc:  # noqa: BLE001
            return f"Could not reconnect it: {exc}"
        self.lost_captures.pop(index, None)
        name = self.capture_name(entry["node"])
        return f"Reconnected {doubled.friendly(entry.get('app', ''))} to {name}."

    def warning_brief(self, key: str) -> tuple:
        """0.15.0-beta.6: (title, short line) for a warning key: the same words everywhere it shows."""
        return doubled.brief(key, self.raw_info.get(key))

    def warning_short(self, key: str) -> str:
        return "⚠ " + self.warning_brief(key)[0]

    def dismiss_raw_mic(self, app: str) -> None:
        """ "Don't remind me about this app": remembered with the settings."""
        self.raw_mic.pop(app, None)
        hint = f"doubled:{app}"
        if hint not in self.mixer.hints_seen:
            self.mixer.hints_seen.append(hint)
            del self.mixer.hints_seen[:-50]  # the list keeps the newest 50

    def ignored_warnings(self) -> list:
        """0.15.0-beta.6: the warnings "Ignore this" was chosen for (Settings › General can show them again)."""
        return [h for h in self.mixer.hints_seen if h.startswith("doubled:") or h == "crackles"]

    def show_ignored_again(self) -> None:
        self.mixer.hints_seen[:] = [h for h in self.mixer.hints_seen if not (h.startswith("doubled:") or h == "crackles")]
        self._raw_reported.clear()  # reported again at the next check

    def _log_dropouts(self, now: float) -> None:
        """One line for every stretch of dropouts, not one per half second: a long burst used to fill the whole log."""
        total, ours = self.io.xruns, self.io.xruns_ours
        average, worst = self._load
        log.warning(
            "audio dropouts: %d in the last %.0f s (%d since Sluice started; %d of those while Sluice itself was running "
            "late). Sluice's own work uses about %.0f%% of a block, worst %.0f%%%s.",
            self._pending_xruns,
            max(1.0, now - self._pending_since),
            total,
            ours,
            average * 100,
            worst * 100,
            f" (of that, waiting for the window: about {self._wait[0]:.0%}, worst {self._wait[1]:.0%})"
            if self._wait_ticks
            else "",
        )
        found = events.before(self._pending_since)
        load = events.load_average()
        cause = events.likely_cause(found)
        if found:
            log.warning("what changed just before those dropouts: %s%s", events.describe(found), f" ({load})" if load else "")
        elif load:
            log.warning("nothing changed in the audio system just before those dropouts (%s)", load)
        self._last_dropout_note = f"The latest dropout came right after: {cause}." if cause else ""
        if cause:
            if "change" not in self._hints_given:
                self._hints_given.add("change")
                self._xrun_hint_given = True
                log.warning(
                    "a dropout right after a device or stream change is normal: PipeWire rearranges itself for a moment, "
                    "and a larger buffer does not prevent it"
                )
        elif not self._xrun_hint_given:
            self._xrun_hint_given = True
            self._hints_given.add("busy")
            log.warning(
                "if dropouts keep coming: run pw-top and look at the ERR column to see which program is behind them, or "
                "choose a larger buffer in Settings > Audio"
            )
        self._pending_xruns = 0
        self._last_xrun_log = now

    # ------------------------------------------------------------- graph sync
    def _settling(self, seconds: float) -> None:
        self._quiet_until = max(self._quiet_until, time.monotonic() + seconds)

    def _sync_graph(self) -> None:
        self._settling(CHANGE_SETTLE_SECONDS)
        channel_ids = [c.id for c in self.mixer.channels]
        self.io.sync_ports(channel_ids, self._output_ids())
        self.graph.set_channels(channel_ids)
        for channel in self.mixer.channels:
            self._rebuild_chain(channel.id)

    def _output_ids(self) -> list:
        """Every stereo output the audio client has: one per mix, plus one per channel with its own output."""
        return [m.id for m in self.mixer.mixes] + [autoroute.FEED] + [f"solo_{c.id}" for c in self.mixer.channels if c.separate]

    def _push_gains(self, force: bool = False) -> None:
        if force:
            self._applied_gains.clear()
        for channel in self.mixer.channels:
            muted = self.mic_muted and bool(
                channel.devices
            )  # "Mute my microphone" silences every microphone channel, own outputs too
            solo = (0.0 if muted else self.mixer.own_device_gain(channel)) if channel.separate else None  # (0.12.4)
            if self._applied_gains.get((channel.id, "solo"), "unset") != solo:
                self._applied_gains[(channel.id, "solo")] = solo
                self.graph.set_solo(channel.id, solo)
        heard = self.hear_only()
        self._heard = heard
        for channel in self.mixer.channels:
            for mix in self.mixer.mixes:
                gain = 0.0 if (self.mic_muted and channel.devices) else self.mixer.route_gain(channel, mix)
                if heard is not None and mix.id == STREAM and channel.id not in heard:
                    gain = 0.0  # (Hear my stream, with OBS recording channels one by one: only the ones it records)
                if self._applied_gains.get((channel.id, mix.id)) != gain:
                    self._applied_gains[(channel.id, mix.id)] = gain
                    self.graph.set_gain(channel.id, mix.id, gain)
        for mix in self.mixer.mixes:
            value = (self.mixer.master_gain(mix), mix.limiter)
            if self._applied_gains.get(("mix", mix.id)) != value:
                self._applied_gains[("mix", mix.id)] = value
                self.graph.set_mix(mix.id, *value)
        self._push_feed_gains()

    def feed_left_out(self) -> set:
        """0.15.0-beta.3: the channels the feed for OBS's Desktop Audio leaves out besides the microphones: the ones OBS itself
        plays into (its audio monitoring), which it would otherwise record back."""
        out = set()
        for stream in self.streams:
            if not stream.names.isdisjoint(autoroute.RECORDERS) or stream.name.lower() in autoroute.RECORDERS:
                channel = self.channel_for_stream(stream)
                if channel is not None:
                    out.add(channel.id)
        for channel in self.mixer.channels:
            if not {a.lower() for a in channel.apps}.isdisjoint(autoroute.RECORDERS):
                out.add(channel.id)
        return out

    def obs_records(self) -> tuple:
        """0.15.0-beta.10: how OBS records Sluice now: ("one", set()) when it records Sluice: Broadcast, ("per", ids) when it
        records channels' own devices (the ids of those channels), ("", set()) when it records neither."""
        obs = [r for r in getattr(self, "recordings_now", []) or [] if autoroute.is_recorder(r)]
        sources = {r.source for r in obs if r.source}
        try:
            broadcast = f"{self.mixer.mix(STREAM).sink_name}_mic"
        except KeyError:
            broadcast = ""
        if broadcast and broadcast in sources:
            return "one", set()
        ids = {c.id for c in self.mixer.channels if f"{c.solo_sink_name}_mic" in sources}
        return ("per", ids) if ids else ("", set())

    def obs_missing_channels(self) -> list:
        """0.15.0-beta.10: the channels OBS could record and does not, while it records the others one by one: each has its
        own device ("Sluice: Music for OBS") and is in Broadcast. Not the channels that carry OBS's own sound. (A report:
        OBS recorded Mic, Browser, Game and Chat; Music and System never reached the stream, and nothing said so.)"""
        mode, recorded = self.obs_records()
        if mode != "per":
            return []
        own = {c.id for c in self.obs_own_channels()}
        try:
            stream = self.mixer.mix(STREAM)
        except KeyError:
            return []
        return [
            c
            for c in self.mixer.channels
            if c.separate and c.id not in recorded and c.id not in own and self.mixer.route_gain(c, stream) > 0.0
        ]

    def hear_only(self):
        """0.15.0-beta.10, Hear my stream while OBS records channels one by one: the channels OBS records. The Broadcast mix
        then carries only those, so what you hear is what OBS gets from Sluice. (It played the whole Broadcast mix, with
        channels OBS never records.) None when Hear my stream is off, when OBS records Sluice: Broadcast, or when another
        program records Sluice: Broadcast (its sound is left alone)."""
        if not self.hear_broadcast:
            return None
        mode, ids = self.obs_records()
        if mode != "per":
            return None
        try:
            broadcast = f"{self.mixer.mix(STREAM).sink_name}_mic"
        except KeyError:
            return None
        if any(r.source == broadcast for r in getattr(self, "recordings_now", []) or []):
            return None
        return ids

    def obs_streams(self) -> list:
        """0.15.0-beta.9: what OBS itself is playing now (its audio monitoring: a source set to Monitor and Output)."""
        return [s for s in self.streams if not s.names.isdisjoint(autoroute.RECORDERS) or s.name.lower() in autoroute.RECORDERS]

    def obs_own_channels(self) -> list:
        """The channels of its own that OBS plays into (not Desktop, which holds everything with no channel)."""
        ids = self.feed_left_out()
        return [c for c in self.mixer.channels if c.id in ids and not c.is_desktop and not c.devices]

    def obs_in_broadcast(self) -> list:
        """0.15.0-beta.9: OBS's own channels that are audible in Broadcast. OBS already has that sound (it is OBS's own);
        in Broadcast, a stream that records Broadcast gets it twice.
        0.15.0-beta.10: only while OBS records Sluice: Broadcast. With OBS recording channels one by one, nothing records
        the Broadcast mix, so nothing can arrive twice (a false alarm in a beta.9 report)."""
        if self.obs_records()[0] != "one":
            return []
        try:
            stream = self.mixer.mix(STREAM)
        except KeyError:
            return []
        return [c for c in self.obs_own_channels() if self.mixer.route_gain(c, stream) > 0.0]

    def _push_feed_gains(self) -> None:
        """The feed: every channel at its Broadcast level, but not the microphones (OBS's Mic/Aux records Sluice: Mic) and not
        OBS's own sound; Broadcast's master fader, mute and limiter."""
        if self.graph is None:
            return
        try:
            stream = self.mixer.mix(STREAM)
        except KeyError:
            stream = None
        left_out = self.feed_left_out()
        for channel in self.mixer.channels:
            gain = 0.0
            if stream is not None and not channel.devices and channel.id not in left_out:
                gain = self.mixer.route_gain(channel, stream)
            if self._applied_gains.get((channel.id, autoroute.FEED)) != gain:
                self._applied_gains[(channel.id, autoroute.FEED)] = gain
                self.graph.set_gain(channel.id, autoroute.FEED, gain)
        value = (self.mixer.master_gain(stream), stream.limiter) if stream is not None else (0.0, False)
        if self._applied_gains.get(("mix", autoroute.FEED)) != value:
            self._applied_gains[("mix", autoroute.FEED)] = value
            self.graph.set_mix(autoroute.FEED, *value)

    # --------------------------------------------------------------- effects
    def _load_effects(self, channel: Channel) -> None:
        self._settling(CHANGE_SETTLE_SECONDS)
        for effect in channel.effects:
            instance = EffectInstance(effect)
            self._instances[effect.id] = instance
            if instance.error:
                log.warning("effect '%s' on channel '%s' is not active: %s", effect.name, channel.id, instance.error)

    def effect_instance(self, effect_id: str) -> Optional[EffectInstance]:
        return self._instances.get(effect_id)

    def _rebuild_chain(self, channel_id: str) -> None:
        channel = self.mixer.channel(channel_id)
        live = []
        for effect in channel.effects:
            instance = self._instances.get(effect.id)
            if instance is not None and instance.usable and not effect.bypass:
                live.append(instance)
        if channel_id in self._chain_compare:
            live = []  # before/after: the whole chain is off for the moment (nothing about it is saved)
        self.graph.set_chain(channel_id, live)

    def set_effect_tap(self, channel_id: str, effect_id: Optional[str]):
        """Start (or with None, stop) looking at the sound going into and out of one effect, for the Effects window's live
        display. Returns the Tap to read from, or None when there is nothing to look at."""
        if self.graph is None:
            return None
        instance = self._instances.get(effect_id) if effect_id else None
        if instance is not None and not instance.items:
            instance = None
        self.tap_open = instance is not None
        return self.graph.set_tap(channel_id, instance)

    def effect_tap(self, channel_id: str):
        return self.graph.taps.get(channel_id) if self.graph is not None else None

    def set_chain_compare(self, channel_id: str, original: bool) -> None:
        """Hear the microphone without any effect (True) or with them again (False). Not saved: it ends with the app."""
        if original:
            self._chain_compare.add(channel_id)
        else:
            self._chain_compare.discard(channel_id)
        self._rebuild_chain(channel_id)

    def chain_compare(self, channel_id: str) -> bool:
        return channel_id in self._chain_compare

    def add_effect(self, channel_id: str, effect: Effect) -> EffectInstance:
        channel = self.mixer.channel(channel_id)
        channel.effects.append(effect)
        channel.effects = canonical_order(channel.effects)  # built-in effects always run in the best order
        instance = EffectInstance(effect)
        self._instances[effect.id] = instance
        self._rebuild_chain(channel_id)
        if instance.error:
            log.warning("effect '%s' added to '%s' but could not load: %s", effect.name, channel_id, instance.error)
        else:
            log.info("effect '%s' (%s) added to '%s'", effect.name, effect.kind, channel_id)
        return instance

    def remove_effect(self, channel_id: str, effect_id: str) -> None:
        channel = self.mixer.channel(channel_id)
        channel.effects = [e for e in channel.effects if e.id != effect_id]
        self._instances.pop(effect_id, None)
        log.info("effect %s removed from '%s'", effect_id, channel_id)
        self._rebuild_chain(channel_id)

    def move_effect(self, channel_id: str, effect_id: str, delta: int) -> None:
        """(Before 0.15.0-beta.13: moved a VST3 plugin in the chain.) Built-in effects keep the best order themselves."""
        channel = self.mixer.channel(channel_id)
        effects = channel.effects
        for i, effect in enumerate(effects):
            if effect.id == effect_id:
                if effect.kind == "builtin":
                    self._error("Built-in effects are kept in the best order automatically.")
                    return
                j = max(0, min(len(effects) - 1, i + delta))
                effects.insert(j, effects.pop(i))
                break
        channel.effects = canonical_order(effects)
        self._rebuild_chain(channel_id)

    def apply_voice_chain(self, channel_id: str) -> None:
        """Replace the channel's built-in voice effects with the recommended chain. Gain and the De-esser stay."""
        channel = self.mixer.channel(channel_id)
        for effect in [e for e in channel.effects if e.kind == "builtin" and e.type in VOICE_CHAIN]:
            self._instances.pop(effect.id, None)
            channel.effects.remove(effect)
        from .presets import factory_effects

        for effect in factory_effects():
            channel.effects.append(effect)
            self._instances[effect.id] = EffectInstance(effect)
        channel.effects = canonical_order(channel.effects)
        log.info("recommended voice chain applied to '%s'", channel_id)
        self._rebuild_chain(channel_id)

    def set_effect_bypass(self, channel_id: str, effect_id: str, bypass: bool) -> None:
        for effect in self.mixer.channel(channel_id).effects:
            if effect.id == effect_id:
                effect.bypass = bypass
        self._rebuild_chain(channel_id)

    def set_effect_param(self, effect_id: str, key: str, value: float) -> None:
        instance = self._instances.get(effect_id)
        if instance is not None:
            spec = instance._spec(key)
            before = instance.effect.params.get(key)
            instance.record_param(key, value)  # saved settings update at once
            if spec is not None and spec.choices:
                # 0.15.0-beta.13: a choice (the Noise Reducer's Standard or AI) is another processor: the effect is made
                # again and the channel's chain rebuilt, as when an effect is switched on or off
                if instance.effect.params.get(key) != before:
                    self._remake_effect(effect_id)
                return
            self.graph.submit(partial(instance.apply_param, key, value))  # the live plugin on the audio thread

    def _remake_effect(self, effect_id: str) -> None:
        old = self._instances.get(effect_id)
        if old is None:
            return
        for channel in self.mixer.channels:
            if any(e.id == effect_id for e in channel.effects):
                fresh = EffectInstance(old.effect)
                profile = getattr(old.stage, "profile", None)
                if profile is not None and fresh.stage is not None:
                    fresh.stage.profile = profile  # (Measure my room's noise profile carries over)
                self._instances[effect_id] = fresh
                self._rebuild_chain(channel.id)
                log.info("effect '%s' on '%s' remade (%s)", old.effect.name, channel.id, old.effect.params)
                return

    # ------------------------------------------------------------ measure my room
    def measure_room_start(self, channel_id: str, seconds: float = room.LISTEN_SECONDS) -> None:
        """Start listening to a channel's input (before its effects) for ``measure_room_finish``."""
        self.mixer.channel(channel_id)  # raises for an unknown channel
        if self.graph is None:
            raise RuntimeError("audio is not running")
        self.graph.start_capture(channel_id, seconds)

    def measure_room_progress(self, channel_id: str) -> float:
        return self.graph.capture_progress(channel_id) if self.graph is not None else 0.0

    def measure_room_cancel(self, channel_id: str) -> None:
        if self.graph is not None:
            self.graph.cancel_capture(channel_id)

    def measure_room_finish(self, channel_id: str, gate_effect_id: str) -> Optional[room.RoomResult]:
        """None while still listening; then what the room sounded like and the gate threshold that suits it."""
        if self.graph is None:
            return None
        audio = self.graph.take_capture(channel_id)
        if audio is None:
            return None
        channel = self.mixer.channel(channel_id)
        ahead = []
        for effect in channel.effects:
            if effect.id == gate_effect_id:
                break
            if effect.type not in ("echo_reducer", "noise_reducer"):  # they adapt over the first seconds, which would
                ahead.append(effect)  # look like a disturbance; the gate is set above the raw noise
        return room.analyse(audio, self.io.sample_rate, runner_for(ahead, self.io.sample_rate))

    def measure_echo_finish(self, channel_id: str) -> Optional[room.EchoResult]:
        """None while still listening; then how long the room's echo lasts (from a clap)."""
        if self.graph is None:
            return None
        audio = self.graph.take_capture(channel_id)
        if audio is None:
            return None
        return room.analyse_echo(audio, self.io.sample_rate)

    def measure_voice_finish(self, channel_id: str) -> Optional[room.VoiceResult]:
        """None while still listening; then how loud the person's talking was and how far to move the microphone's level."""
        if self.graph is None:
            return None
        audio = self.graph.take_capture(channel_id)
        if audio is None:
            return None
        return room.analyse_voice(audio, self.io.sample_rate)

    def channel_recent_peak_db(self, channel_id: str) -> Optional[float]:
        """The channel's peak after its effects over the last couple of seconds, in dB (None when it is not running)."""
        channel = self.graph.channels.get(channel_id) if self.graph is not None else None
        return None if channel is None else linear_to_db(channel.recent)

    def channel_input_peak_db(self, channel_id: str) -> Optional[float]:
        """The channel's peak before its effects over the last couple of seconds, in dB (None when it is not running)."""
        channel = self.graph.channels.get(channel_id) if self.graph is not None else None
        return None if channel is None else linear_to_db(channel.input_recent)

    def apply_noise_profile(self, channel_id: str, profile) -> None:
        """Start this channel's Noise Reducers from the noise spectrum that Measure my room heard."""
        if self.graph is None or profile is None:
            return
        for effect in self.mixer.channel(channel_id).effects:
            instance = self._instances.get(effect.id)
            if effect.type == "noise_reducer" and instance is not None and instance.stage is not None:
                self.graph.submit(partial(instance.stage.set_profile, profile))

    # -------------------------------------------------------------- UI setters
    def set_level(self, channel_id: str, mix_id: str, db: float) -> None:
        self.mixer.set_level(channel_id, mix_id, db)
        self._push_gains()

    def set_mute(self, channel_id: str, mix_id: str, mute: bool) -> None:
        self.mixer.channel(channel_id).mutes[mix_id] = mute
        self._push_gains()

    def set_mic_muted(self, muted: bool) -> None:
        """Silence (or restore) every channel that has a microphone: in all mixes and in its own "Sluice: Mic" device."""
        self.mic_muted = bool(muted)
        self._push_gains()

    def set_linked(self, channel_id: str, linked: bool) -> None:
        channel = self.mixer.channel(channel_id)
        channel.linked = linked
        if linked:  # snap the other fader to the monitor level
            self.mixer.set_level(channel_id, MONITOR, channel.levels.get(MONITOR, 0.0))
            self._push_gains()

    def set_master(self, mix_id: str, db: float) -> None:
        from .model import clamp_db

        self.mixer.mix(mix_id).gain_db = clamp_db(db)
        self._push_gains()

    def set_master_mute(self, mix_id: str, mute: bool) -> None:
        self.mixer.mix(mix_id).mute = mute
        self._push_gains()

    def set_limiter(self, mix_id: str, on: bool) -> None:
        self.mixer.mix(mix_id).limiter = on
        self._push_gains()

    def set_mix_device(self, mix_id: str, device: Optional[str]) -> None:
        mix = self.mixer.mix(mix_id)
        mix.device = device
        shown = "nothing" if device is None else ("the system default" if device == "" else device)
        log.info("%s output set to %s (plays into %s)", mix.label, shown, self.resolve_mix_sink(mix) or "no device")
        picked = next((d for d in self.sinks if d.name == device), None)
        if picked is not None and picked.channels > 2:
            log.warning(
                "%s has %d channels: Sluice plays into the first two, which may not be your headphones. "
                "A stereo entry for the same hardware is usually the right choice.",
                picked.name,
                picked.channels,
            )
        self.apply_links()

    def set_hear_broadcast(self, on: bool) -> None:
        """Play the Broadcast mix in your own output, to check what the audience hears."""
        self.hear_broadcast = bool(on)
        log.info("hear broadcast: %s", "on (the Listen output plays the Broadcast mix)" if on else "off")
        self._push_gains()  # (0.15.0-beta.10: with OBS recording channels one by one, only the ones it records)
        self.apply_links()

    def add_device(self, channel_id: str, device: str) -> None:
        channel = self.mixer.channel(channel_id)
        if device not in channel.devices:
            channel.devices.append(device)
        self.apply_links()

    def remove_device(self, channel_id: str, device: str) -> None:
        channel = self.mixer.channel(channel_id)
        if device in channel.devices:
            channel.devices.remove(device)
        self.apply_links()

    def assign_app(self, app_key: str, channel_id: Optional[str]) -> None:
        self.mixer.assign_app(app_key, channel_id)
        log.info("app '%s' assigned to %s", app_key, f"channel '{channel_id}'" if channel_id else "no channel (plays directly)")
        self.apply_rules(time.monotonic())

    def add_channel(self, label: str) -> Channel:
        channel = self.mixer.add_channel(label)
        log.info("channel '%s' added", channel.id)
        self._guard(self._make_channel_sink, channel)
        if channel.separate:  # 0.12.6: new channels come with their own recording device
            self._guard(self._make_solo_sink, channel)
        self._sync_graph()
        self._push_gains()
        self.apply_links()
        return channel

    def remove_channel(self, channel_id: str) -> None:
        channel = self.mixer.channel(channel_id)
        for effect in channel.effects:
            self._instances.pop(effect.id, None)
        sink_name = channel.sink_name
        solo_sink = channel.solo_sink_name if channel.separate else None
        log.info("channel '%s' removed", channel_id)
        self.mixer.remove_channel(channel_id)
        self.apply_rules(time.monotonic())  # apps on the channel's sink go back to the default device first
        self._guard(self.system.remove_null_sink, sink_name)
        if solo_sink:
            self._guard(self.system.remove_null_sink, solo_sink)
        self._sync_graph()
        for key in [k for k in self._applied_gains if k[0] == channel_id]:
            del self._applied_gains[key]
        self.apply_links()

    def rename_channel(self, channel_id: str, label: str) -> None:
        label = label.strip()[:24]
        if not label:
            return
        channel = self.mixer.channel(channel_id)
        log.info("channel '%s' renamed to '%s'", channel_id, label)
        channel.label = label
        # 0.15.0: only the channel's own device carries its name ("Sluice: Discord"), and it is replaced in place (same node name,
        # so OBS keeps it). The hidden input the apps play into keeps going: nothing is moved.
        if channel.separate:
            self._guard(self._make_solo_sink, channel)
            settle = getattr(self.system, "settle", None)
            if settle is not None:
                settle()  # the renamed device's ports exist before it is linked (no "could not create, will retry")
        self.apply_links()

    def _make_channel_sink(self, channel) -> None:
        """The device apps assigned to the channel play into: hidden ("Play to Sluice (Game)"; Sluice sends the apps there
        itself), except the Desktop channel's, "Sluice: Desktop", the system's default output (0.15.0)."""
        self.system.ensure_null_sink(channel.sink_name, channel.description, hidden=not channel.is_desktop)

    def _make_solo_sink(self, channel) -> None:
        """The channel's own input device for OBS and apps: "Sluice: Game" (0.15.0: one device, no "for OBS" sink beside it)."""
        self.system.ensure_null_sink(channel.solo_sink_name, channel.solo_sink_description, True, channel.solo_description)

    def set_separate(self, channel_id: str, on: bool) -> None:
        """Offer (or stop offering) the channel as its own recording device, for example "Sluice: Mic"."""
        channel = self.mixer.channel(channel_id)
        if channel.separate == on:
            return
        channel.separate = on
        if on:
            self._guard(self._make_solo_sink, channel)
            log.info("channel '%s' now has its own recording device: %s", channel_id, channel.solo_description)
        else:
            self._guard(self.system.remove_null_sink, channel.solo_sink_name)
            log.info("channel '%s' no longer has its own recording device", channel_id)
        self._sync_graph()
        self._push_gains()
        self.apply_links()

    # ------------------------------------------------------------------ meters
    def sample_levels(self, max_age: float = 0.02, reader: str = "") -> dict:
        """The meters for whoever wants them. ``levels()`` takes the peaks it reports, so two callers would each see only part of the
        sound; this lets the window's meters, the desktop widgets and the control socket share one reading (re-read only when the last
        one is older than ``max_age`` seconds).

        0.14.0-beta.2: with ``reader`` (a name for the caller), the caller gets the loudest of every reading taken since it last
        asked, whoever took them, so a slow reader (the tray popover, the Effects graph) no longer misses the peaks the window's
        meters took in between. A reader that has not asked for 10 seconds is forgotten."""
        now = time.monotonic()
        if self._levels_at < 0 or now - self._levels_at >= max_age:
            self.last_levels = self.levels()
            self._levels_at = now
            readers = self._readers
            for name in [n for n, (_held, seen) in readers.items() if now - seen > 10.0]:
                del readers[name]
            for held, _seen in readers.values():
                for key, value in self.last_levels.items():
                    if value > held.get(key, 0.0):
                        held[key] = value
        if not reader:
            return self.last_levels
        held, _seen = self._readers.get(reader, (None, 0.0))
        result = dict(self.last_levels) if not held else held
        self._readers[reader] = ({}, now)
        return result

    def levels(self) -> dict:
        """Peak levels since the last call. 'ch:<id>:<mix>' is after the fader (and after the effects, except for a channel with
        a microphone, which is measured before them); 'in:<id>' is what comes into the channel, before its effects and faders;
        'fx:<id>' (a channel with a microphone) is what comes out of its effects, before the faders; 'mix:<id>' is the output."""
        peaks = self.graph.take_peaks() if self.graph else {}
        result: dict = {}
        mic_level = 0.0
        for channel in self.mixer.channels:
            raw = peaks.get(f"ch:{channel.id}", 0.0)
            if channel.devices:
                # 0.12.3: a microphone's meters show it before the effects, as you speak: the noise and echo reducers each hold
                # back about 16 ms of sound to work on, which made the meter trail the voice. (The Effects window still shows
                # what comes out of the chain.)
                mic_level = max(mic_level, raw)  # (the tray's "talking" mark keeps the cleaned sound: no room noise)
                raw = peaks.get(f"in:{channel.id}", raw)
            for mix in self.mixer.mixes:
                result[f"ch:{channel.id}:{mix.id}"] = min(1.0, raw * self.mixer.route_gain(channel, mix))
            # 0.14.0-beta.2: the sound coming into the channel, before its effects and faders (for the Effects graph, which
            # showed the level after the fader, so a muted or turned-down channel looked silent against the threshold)
            result[f"in:{channel.id}"] = min(1.0, peaks.get(f"in:{channel.id}", peaks.get(f"ch:{channel.id}", 0.0)))
            if channel.devices:  # 0.15.0-beta.11: what comes out of a microphone's effects (the voice chain's OUT meter)
                result[f"fx:{channel.id}"] = min(1.0, peaks.get(f"ch:{channel.id}", 0.0))
        for mix in self.mixer.mixes:
            result[f"mix:{mix.id}"] = min(1.0, peaks.get(f"mix:{mix.id}", 0.0))
        self.mic_level = min(1.0, mic_level)
        return result
