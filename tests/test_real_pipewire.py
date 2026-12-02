# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0: Sluice against a real PipeWire and WirePlumber (it replaced the tests against a dummy JACK server).

These change the default devices and PipeWire's buffer while they run, so they only run where that is wanted: in CI and on a
test machine, with SLUICE_REAL_PIPEWIRE=1 (and a running PipeWire and WirePlumber). Everywhere else they are skipped, so
running the tests on your own desktop never touches its sound."""

import os
import shutil
import subprocess
import time
import wave

import pytest

if os.environ.get("SLUICE_REAL_PIPEWIRE") != "1":
    pytest.skip("SLUICE_REAL_PIPEWIRE=1 is not set (these change the default devices)", allow_module_level=True)
rust = pytest.importorskip("sluice_dsp")
if not hasattr(rust, "PwControl"):
    pytest.skip("this sluice_dsp has no PipeWire connection (an older build)", allow_module_level=True)

from sluice.audio_io import PipeWireIO  # noqa: E402
from sluice.engine import Engine  # noqa: E402
from sluice.model import Mixer  # noqa: E402
from sluice.pipewire import NativeLinker, PipeWireSystem  # noqa: E402


def wait_for(condition, seconds=8.0):
    end = time.time() + seconds
    while time.time() < end:
        if condition():
            return True
        time.sleep(0.05)
    return condition()


@pytest.fixture
def control():
    c = rust.PwControl("SluiceTest")
    if not c.connected:
        pytest.skip("no PipeWire to connect to")
    yield c
    c.close()


def names(snapshot):
    return {n.get("node.name") for n in snapshot["nodes"]}


def test_a_device_is_made_and_goes_with_its_connection(control):
    control.create_node(
        "sluice_test_sink",
        [
            ("factory.name", "support.null-audio-sink"),
            ("node.name", "sluice_test_sink"),
            ("node.description", "Sluice: Test"),
            ("media.class", "Audio/Sink"),
            ("audio.position", "FL,FR"),
            ("object.linger", "false"),
        ],
    )
    control.sync()
    assert wait_for(lambda: "sluice_test_sink" in names(control.snapshot()))
    control.destroy_node("sluice_test_sink")
    control.sync()
    assert wait_for(lambda: "sluice_test_sink" not in names(control.snapshot()))


def test_the_default_metadata_is_there_and_can_be_written(control):
    assert control.has_metadata("default")
    assert control.metadata_epoch("default") >= 1
    entries = control.metadata("default")
    assert all(len(e) == 4 for e in entries)


def test_the_engine_makes_its_devices_takes_the_defaults_and_gives_them_back(tmp_path):
    system = PipeWireSystem(state_path=tmp_path / "state.json")
    settings = system.buffer_settings()
    before_sink = system._configured("default.configured.audio.sink")
    before_quantum = settings.get("clock.force-quantum", "0")
    io = PipeWireIO("sluice", int(settings.get("clock.rate", 48000) or 48000), 1024)
    mixer = Mixer.default()
    mixer.buffer_frames = 512
    engine = Engine(mixer, system, io, NativeLinker(system))
    try:
        engine.start()
        system.settle()
        graph = system.graph(fresh=True)
        made = {n.get("node.name"): n for n in graph.nodes.values()}
        assert made["sluice_desktop"].get("node.description") == "Sluice: Desktop"
        assert made["sluice_stream_mic"].get("node.description") == "Sluice: Broadcast"
        assert made["sluice_solo_mic_mic"].get("node.description") == "Sluice: Mic"
        assert made["sluice_ch_game"].get("media.class") == "Audio/Sink/Internal"  # hidden: apps never pick it
        # These come back through WirePlumber (it owns the "default" metadata), so they can arrive a moment after Sluice's
        # own round trip with PipeWire: wait for them, as the checks after quitting do.
        assert wait_for(lambda: system._configured("default.configured.audio.sink") == "sluice_desktop", 3.0)
        assert wait_for(lambda: system._configured("default.configured.audio.source") == "sluice_solo_mic_mic", 3.0)
        assert wait_for(lambda: system.buffer_settings().get("clock.force-quantum") == "512", 3.0)
        assert wait_for(lambda: io.blocks > 10), "no audio blocks flowed"
        for _ in range(3):
            engine.tick()
            time.sleep(0.2)
        assert engine.linker.current_links(), "nothing was linked"
        # renaming a channel renames its device, in place
        engine.rename_channel("game", "Games")
        system.settle()
        assert wait_for(
            lambda: any(n.get("node.description") == "Sluice: Games for OBS" for n in system.graph(fresh=True).nodes.values())
        )
    finally:
        engine.shutdown()
    system2 = PipeWireSystem(state_path=tmp_path / "state.json")
    try:
        system2.settle()
        assert wait_for(lambda: system2._configured("default.configured.audio.sink") == before_sink, 3.0)
        assert wait_for(lambda: system2.buffer_settings().get("clock.force-quantum", "0") == before_quantum, 3.0)
        left = [n for n in names(system2.control.snapshot()) if n and n.startswith("sluice_")]
        assert left == [], f"devices left behind: {left}"
    finally:
        system2.cleanup()


@pytest.mark.skipif(shutil.which("pw-play") is None, reason="pw-play is not installed")
def test_an_app_starts_on_desktop_and_an_assigned_one_is_moved_to_its_channel(tmp_path):
    system = PipeWireSystem(state_path=tmp_path / "state.json")
    io = PipeWireIO("sluice", 48000, 1024)
    mixer = Mixer.default()
    mixer.assign_app("paplay", "music")
    engine = Engine(mixer, system, io, NativeLinker(system))
    players = []
    said = open(tmp_path / "pw-play.txt", "w")  # noqa: SIM115  (closed below, once pw-play has stopped)
    try:
        engine.start()
        # pw-play plays 30 seconds of silence from a real WAV file. It used to read an empty pipe ("-"), and whether it then
        # opens a stream at all depends on the machine: in CI it did not, so the test failed there. Its messages are kept, to
        # say why if it ever fails again.
        silence = tmp_path / "silence.wav"
        with wave.open(str(silence), "wb") as out:
            out.setnchannels(2)
            out.setsampwidth(2)
            out.setframerate(48000)
            out.writeframes(bytes(48000 * 4 * 30))
        players.append(subprocess.Popen(["pw-play", str(silence)], stdout=said, stderr=subprocess.STDOUT))
        if shutil.which("paplay"):
            players.append(subprocess.Popen(["paplay", "--raw", "--rate=48000", "/dev/zero"], stderr=subprocess.DEVNULL))

        def placed():
            engine.tick()
            streams = {s.name: s.sink for s in system.list_streams()}
            ok = streams.get("pw-play") == "sluice_desktop"
            if shutil.which("paplay"):
                ok = ok and streams.get("paplay") == "sluice_ch_music"
            return ok

        assert wait_for(placed, 10.0), (
            system.list_streams(),
            [p.poll() for p in players],
            (tmp_path / "pw-play.txt").read_text(errors="replace")[-500:],
        )
    finally:
        for p in players:
            p.kill()
            p.wait()
        said.close()
        engine.shutdown()


@pytest.mark.skipif(shutil.which("pw-loopback") is None, reason="pw-loopback is not installed")
def test_a_loopback_someone_set_up_is_left_where_it_plays(tmp_path):
    """0.15.0-beta.1 moved a loopback's output (the Elgato "Stereo" device) onto Sluice: Desktop, and nothing was heard."""
    loop = subprocess.Popen(
        [
            "pw-loopback",
            "--capture-props=media.class=Audio/Sink node.name=test_stereo",
            "--playback-props=node.name=test_stereo_out",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    system = PipeWireSystem(state_path=tmp_path / "state.json")
    engine = Engine(Mixer.default(), system, PipeWireIO("sluice", 48000, 1024), NativeLinker(system))
    try:
        assert wait_for(lambda: any(n.get("node.name") == "test_stereo_out" for n in system.graph(fresh=True).nodes.values()))
        engine.start()
        for _ in range(10):
            engine.tick()
            time.sleep(0.1)
        assert "test_stereo_out" not in {s.name for s in system.list_streams()}
        targets = [v for s, k, _t, v in system.control.metadata("default") if k == "target.object"]
        assert "sluice_desktop" not in targets
    finally:
        engine.shutdown()
        loop.kill()
        loop.wait()


def _record(target, *props):
    """pw-record into nowhere, recording ``target``, with stream properties (an app name), as OBS or Discord would."""
    extra = "{ " + " ".join(props) + " }"
    return subprocess.Popen(
        ["pw-record", "--target", target, "-P", extra, "/dev/null"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )


@pytest.mark.skipif(shutil.which("pw-record") is None, reason="pw-record is not installed")
def test_obs_desktop_audio_gets_the_feed_and_a_voice_app_gets_sluice_mic(tmp_path):
    """0.15.0-beta.3: the two things Sluice sets up in other apps, against a real WirePlumber: a recording of Sluice: Desktop
    by OBS is pointed at the feed (a hidden device: WirePlumber must still link its monitor), and a voice app recording the
    microphone the Mic channel uses is pointed at Sluice: Mic. Both come back when Sluice quits."""
    from sluice import autoroute

    system = PipeWireSystem(state_path=tmp_path / "state.json")
    engine = Engine(Mixer.default(), system, PipeWireIO("sluice", 48000, 1024), NativeLinker(system))
    recorders = []
    try:
        engine.start()
        mic = engine.resolve_source("")
        if not mic:
            pytest.skip("this PipeWire has no microphone to record")
        recorders.append(_record("sluice_desktop", "application.name=OBS", "stream.capture.sink=true"))
        recorders.append(_record(mic, 'application.name="WEBRTC VoiceEngine"'))

        def records():
            engine.tick()
            engine.check_raw_mic(time.monotonic())
            found = {r.app: r.source for r in system.list_recordings()}
            return found.get("OBS") == autoroute.FEED_SINK and found.get("WEBRTC VoiceEngine") == "sluice_solo_mic_mic"

        assert wait_for(records, 12.0), (system.list_recordings(), [p.poll() for p in recorders])
        graph = system.graph(fresh=True)
        feed = next(n["id"] for n in graph.nodes.values() if n.get("node.name") == autoroute.FEED_SINK)
        sluice = next(n["id"] for n in graph.nodes.values() if n.get("node.name") == "sluice")
        assert any(link["out_node"] == sluice and link["in_node"] == feed for link in graph.links)  # the feed is fed
    finally:
        engine.shutdown()
        for p in recorders:
            p.kill()
            p.wait()
    check = rust.PwControl("SluiceTestCheck")
    try:
        assert wait_for(
            lambda: (
                not {autoroute.FEED_SINK, "sluice_solo_mic_mic"}
                & {v for _s, k, _t, v in check.metadata("default") if k == "target.object"}
            ),
            3.0,
        )
    finally:
        check.close()
