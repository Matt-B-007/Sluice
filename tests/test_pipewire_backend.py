# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0: Sluice's PipeWire system (``sluice.pipewire``) against a pretend PipeWire connection: devices, the defaults, the
buffer, WirePlumber's memory, apps and recorders, links, and putting everything back. (tests/test_real_pipewire.py runs the
same against a real PipeWire where that is allowed.)"""

import json

import pytest

from sluice import pipewire
from sluice.pipewire import NativeLinker, PipeWireSystem


class FakeControl:
    """What ``sluice_dsp.PwControl`` offers, kept in dictionaries."""

    def __init__(self):
        self.connected = True
        self.generation = 1
        self.nodes = {}  # id -> props
        self.ports = {}
        self.links = {}
        self.meta = {"default": {}, "settings": {(0, "clock.rate"): ("", "48000"), (0, "clock.quantum"): ("", "1024")}}
        self.epochs = {"default": 1, "settings": 1}
        self.created = []
        self.destroyed = []
        self.closed = False
        self._next = 100
        self.add_node("alsa_output.headphones", "Audio/Sink", "Headphones", priority=1000)
        self.add_node("alsa_output.hdmi", "Audio/Sink", "HDMI", priority=500)
        self.add_node("alsa_input.yeti", "Audio/Source", "Blue Yeti", priority=2000)

    def _id(self):
        self._next += 1
        return self._next

    def add_node(self, name, media, description, priority=0, **props):
        nid = self._id()
        self.nodes[nid] = {
            "id": nid,
            "node.name": name,
            "media.class": media,
            "node.description": description,
            "priority.session": str(priority),
            **props,
        }
        self.generation += 1
        return nid

    def add_port(self, node, name, direction):
        pid = self._id()
        self.ports[pid] = {"id": pid, "node": node, "port.name": name, "port.direction": direction}
        self.generation += 1
        return pid

    # -- the PwControl interface
    def snapshot(self):
        return {
            "nodes": list(self.nodes.values()),
            "ports": list(self.ports.values()),
            "links": list(self.links.values()),
            "generation": self.generation,
        }

    def metadata(self, name):
        return [(s, k, t, v) for (s, k), (t, v) in self.meta.get(name, {}).items()]

    def has_metadata(self, name):
        return name in self.meta

    def metadata_epoch(self, name):
        return self.epochs.get(name, 0)

    def set_metadata(self, name, subject, key, type_=None, value=None):
        if name not in self.meta:
            return False
        if value is None:
            self.meta[name].pop((subject, key), None)
        else:
            self.meta[name][(subject, key)] = (type_ or "", value)
        self.generation += 1
        return True

    def create_node(self, name, props):
        for nid, node in list(self.nodes.items()):
            if node.get("node.name") == name:
                del self.nodes[nid]
        props = dict(props)
        nid = self.add_node(name, props.get("media.class"), props.get("node.description"))
        self.nodes[nid].update(props)
        self.created.append(name)

    def destroy_node(self, name):
        for nid, node in list(self.nodes.items()):
            if node.get("node.name") == name:
                del self.nodes[nid]
                self.destroyed.append(name)
                self.generation += 1
                return True
        return False

    def link(self, out_port, in_port):
        lid = self._id()
        self.links[lid] = {
            "id": lid,
            "out_port": out_port,
            "in_port": in_port,
            "out_node": self.ports[out_port]["node"],
            "in_node": self.ports[in_port]["node"],
        }
        self.generation += 1

    def unlink(self, out_port, in_port):
        for lid, link in list(self.links.items()):
            if (link["out_port"], link["in_port"]) == (out_port, in_port):
                del self.links[lid]
                self.generation += 1
                return True
        return False

    def sync(self):
        pass

    def close(self):
        self.closed = True


def run_ok(log):
    def run(args):
        log.append(args)
        if args[:2] == ["wpctl", "settings"] and len(args) == 3:
            return 0, "Value: true\n"
        return 0, ""

    return run


@pytest.fixture
def system(tmp_path):
    calls = []
    s = PipeWireSystem(control=FakeControl(), run=run_ok(calls), state_path=tmp_path / "state.json")
    s.calls = calls
    return s


def configured(system, key):
    return json.loads(dict(((k), v) for _s, k, _t, v in system.control.metadata("default")).get(key, '{"name": ""}'))["name"]


def test_devices_are_made_with_the_sluice_names_and_hidden_inputs_are_internal(system):
    system.ensure_null_sink("sluice_desktop", "Sluice: Desktop")
    system.ensure_null_sink("sluice_ch_game", "Play to Sluice (Game)", hidden=True)
    system.ensure_null_sink("sluice_stream", "Sluice: Broadcast", True, "Sluice: Broadcast")
    made = {n["node.name"]: n for n in system.control.nodes.values()}
    assert made["sluice_desktop"]["media.class"] == "Audio/Sink"
    assert made["sluice_ch_game"]["media.class"] == "Audio/Sink/Internal"
    assert made["sluice_stream_mic"]["media.class"] == "Audio/Source/Virtual"  # OBS scenes keep the 0.14 node name
    assert made["sluice_stream_mic"]["node.description"] == "Sluice: Broadcast"
    created = len(system.control.created)
    system.ensure_null_sink("sluice_desktop", "Sluice: Desktop")
    assert len(system.control.created) == created  # the same device again: nothing is made twice
    system.remove_null_sink("sluice_stream")
    assert "sluice_stream_mic" in system.control.destroyed


def test_sluices_own_devices_are_not_offered_as_real_ones(system):
    system.ensure_null_sink("sluice_desktop", "Sluice: Desktop")
    assert [d.name for d in system.list_sinks()] == ["alsa_output.hdmi", "alsa_output.headphones"]
    names = [d.name for d in system.list_sources()]
    assert "alsa_input.yeti" in names and "alsa_output.headphones.monitor" in names
    assert not any(n.startswith("sluice") for n in names)


def test_the_defaults_are_taken_and_yours_come_back(system):
    system.control.set_metadata("default", 0, pipewire.SINK_KEY, "Spa:String:JSON", '{"name": "alsa_output.hdmi"}')
    assert system.default_sink() == "alsa_output.hdmi"
    system.take_defaults("sluice_desktop", "sluice_solo_mic_mic")
    assert configured(system, pipewire.SINK_KEY) == "sluice_desktop"
    assert configured(system, pipewire.SOURCE_KEY) == "sluice_solo_mic_mic"
    assert system.default_sink() == "alsa_output.hdmi"  # Sluice still knows where your sound really goes
    assert system.default_source() == "alsa_input.yeti"  # none chosen: the best by priority
    system.restore_defaults()
    assert configured(system, pipewire.SINK_KEY) == "alsa_output.hdmi"
    assert configured(system, pipewire.SOURCE_KEY) == ""  # none chosen before: PipeWire picks again


def test_after_a_crash_your_defaults_are_remembered_not_sluices(tmp_path):
    control = FakeControl()
    first = PipeWireSystem(control=control, run=run_ok([]), state_path=tmp_path / "state.json")
    control.set_metadata("default", 0, pipewire.SINK_KEY, "Spa:String:JSON", '{"name": "alsa_output.hdmi"}')
    first.take_defaults("sluice_desktop", None)
    # Sluice stops without quitting; the next start finds its own device still chosen
    second = PipeWireSystem(control=control, run=run_ok([]), state_path=tmp_path / "state.json")
    second.take_defaults("sluice_desktop", None)
    assert second.default_sink() == "alsa_output.hdmi"
    done = pipewire.restore_after_crash(run=run_ok([]), state_path=tmp_path / "state.json", control=control)
    assert "default devices" in done
    assert configured(second, pipewire.SINK_KEY) == "alsa_output.hdmi"


def test_the_buffer_is_set_and_given_back(system):
    system.control.set_metadata("settings", 0, "clock.force-quantum", None, "256")
    system.set_buffer(1024)
    assert system.buffer_settings()["clock.force-quantum"] == "1024"
    system.set_buffer(512)  # a second change keeps the first value to give back
    system.restore_buffer()
    assert system.buffer_settings()["clock.force-quantum"] == "256"


def test_wireplumbers_memory_is_switched_off_and_back_on(system):
    assert system.forget_device_memory() is True
    assert ["wpctl", "settings", pipewire.RESTORE_TARGET, "false"] in system.calls
    system.restore_device_memory()
    assert system.calls[-1] == ["wpctl", "settings", pipewire.RESTORE_TARGET, "true"]


def test_wireplumber_04_without_the_setting_is_left_alone(tmp_path):
    calls = []
    s = PipeWireSystem(control=FakeControl(), run=lambda a: (calls.append(a), (1, "not found"))[1], state_path=tmp_path / "s")
    assert s.forget_device_memory() is False
    assert len(calls) == 1  # only asked


def test_a_restarted_wireplumber_is_noticed_once(system):
    assert system.wireplumber_restarted() is False  # the first look only notes where things are
    assert system.wireplumber_restarted() is False
    system.control.epochs["default"] += 1
    assert system.wireplumber_restarted() is True
    assert system.wireplumber_restarted() is False


def test_apps_and_recorders_are_found_and_moved_by_metadata(system):
    c = system.control
    desktop = c.add_node("sluice_desktop", "Audio/Sink", "Sluice: Desktop")
    stream_mic = c.add_node("sluice_stream_mic", "Audio/Source/Virtual", "Sluice: Broadcast")
    firefox = c.add_node(
        "Firefox", "Stream/Output/Audio", "", **{"application.name": "Firefox", "application.process.binary": "firefox"}
    )
    obs = c.add_node("OBS", "Stream/Input/Audio", "", **{"application.name": "OBS"})
    c.link(c.add_port(firefox, "output_FL", "out"), c.add_port(desktop, "playback_FL", "in"))
    c.link(c.add_port(stream_mic, "capture_FL", "out"), c.add_port(obs, "input_FL", "in"))
    (stream,) = system.list_streams()
    assert (stream.key, stream.name, stream.sink) == ("firefox", "Firefox", "sluice_desktop")
    assert system.recordings() == [("OBS", "sluice_stream_mic")]
    system.move_stream(stream.index, "sluice_ch_browser")
    assert ((stream.index, "target.object"), ("", "sluice_ch_browser")) in [
        ((s, k), (t, v)) for (s, k), (t, v) in c.meta["default"].items()
    ]
    system.forget_routes()
    assert (stream.index, "target.object") not in c.meta["default"]
    with pytest.raises(LookupError):
        system.move_stream(99999, "sluice_ch_browser")


def test_a_program_updated_while_it_runs_keeps_its_name(system):
    """0.15.0-beta.3: a beta report had Chrome as "chrome (deleted)" after a Chrome update while it ran (Linux adds that to
    the file name), so it no longer matched the Browser channel's "chrome" and stayed on Desktop."""
    c = system.control
    desktop = c.add_node("sluice_desktop", "Audio/Sink", "Sluice: Desktop")
    chrome = c.add_node(
        "Google Chrome",
        "Stream/Output/Audio",
        "",
        **{"application.name": "Google Chrome", "application.process.binary": "chrome (deleted)"},
    )
    c.link(c.add_port(chrome, "output_FL", "out"), c.add_port(desktop, "playback_FL", "in"))
    (stream,) = system.list_streams()
    assert stream.key == "chrome" and "chrome (deleted)" not in stream.names


def test_the_linker_links_by_name_and_removes_only_its_own_links(system):
    c = system.control
    sluice = c.add_node("sluice", "Audio/Sink", "Sluice")
    head = [n for n, p in c.nodes.items() if p["node.name"] == "alsa_output.headphones"][0]
    c.add_port(sluice, "out_monitor_L", "out")
    c.add_port(head, "playback_FL", "in")
    linker = NativeLinker(system)
    failed = linker.sync({("sluice:out_monitor_L", "alsa_output.headphones:playback_FL"), ("sluice:out_x", "nowhere:in")})
    assert failed == {("sluice:out_x", "nowhere:in")}
    assert linker.current_links() == {("sluice:out_monitor_L", "alsa_output.headphones:playback_FL")}
    linker.sync(set())
    assert linker.current_links() == set()


def test_quitting_puts_everything_back_and_closes_the_connection(system):
    system.take_defaults("sluice_desktop", None)
    system.set_buffer(512)
    system.forget_device_memory()
    system.cleanup()
    assert system.control.closed
    assert configured(system, pipewire.SINK_KEY) == ""
    assert pipewire.read_state(system._state_path).get("force_quantum") is None
    system.cleanup()  # twice is harmless


def test_old_wireplumber_memories_of_sluice_devices_are_found_and_taken_out(tmp_path):
    folder = tmp_path / "wireplumber"
    folder.mkdir()
    (folder / "stream-properties").write_text(
        "[stream-properties]\n"
        'Output/Audio:application.name:Firefox={"volume":1.0, "target":"sluice_ch_browser"}\n'
        'Output/Audio:application.name:mpv={"volume":0.5}\n'
        'Input/Audio:application.name:OBS={"target":"sluice_stream_mic"}\n'
    )
    assert len(pipewire.old_memories(folder)) == 2
    calls = []
    assert pipewire.clear_old_memories(folder, run=lambda a: (calls.append(a), (0, ""))[1]) == ""
    assert calls == [["systemctl", "--user", "stop", "wireplumber"], ["systemctl", "--user", "start", "wireplumber"]]
    left = (folder / "stream-properties").read_text()
    assert "sluice_" not in left and "mpv" in left
    assert "sluice_ch_browser" in (folder / "stream-properties.before-sluice-0.15").read_text()
    assert pipewire.old_memories(folder) == []


def test_wireplumber_is_started_again_even_when_a_file_cannot_be_written(tmp_path, monkeypatch):
    folder = tmp_path / "wp"
    folder.mkdir()
    (folder / "stream-properties").write_text('Output/Audio:application.name:X={"target":"sluice_ch_x"}\n')
    calls = []

    def broken(self, *a, **k):
        raise OSError("read-only")

    monkeypatch.setattr(type(folder), "write_text", broken)
    problem = pipewire.clear_old_memories(folder, run=lambda a: (calls.append(a), (0, ""))[1])
    assert "could not be changed" in problem and calls[-1][-2:] == ["start", "wireplumber"]


def test_loopbacks_and_filters_are_never_moved_or_counted_as_recorders(system):
    """0.15.0-beta.1 moved the Elgato "Stereo" loopback's output onto Sluice: Desktop, so nothing reached the real device."""
    c = system.control
    stereo = c.add_node(
        "stereo_elgato_out",
        "Stream/Output/Audio",
        "Stereo (Elgato) output",
        **{"node.link-group": "loopback-1-2", "node.virtual": "true"},
    )
    c.add_node("output.loopback-3", "Stream/Output/Audio", "", **{"pulse.module.id": "536870913"})
    c.add_node("input.loopback-3", "Stream/Input/Audio", "", **{"node.link-group": "loopback-3"})
    c.add_node("Firefox", "Stream/Output/Audio", "", **{"application.name": "Firefox"})
    assert [s.name for s in system.list_streams()] == ["Firefox"]
    assert system.recordings() == []
    c.set_metadata("default", stereo, "target.object", "", "sluice_desktop")  # what beta.1 left behind
    assert system.free_filters() == 1
    assert (stereo, "target.object") not in c.meta["default"]
    assert pipewire.part_of_a_filter({"node.virtual": True}) and not pipewire.part_of_a_filter({"node.name": "mpv"})
