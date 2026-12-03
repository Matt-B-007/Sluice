# SPDX-License-Identifier: GPL-3.0-or-later
"""0.12.4: OBS and Sluice's Broadcast. Recording devices follow the Broadcast faders, Sluice says when OBS records around them
or hears itself, no app plays into Sluice's own outputs, and apps outside every channel are easy to put on one."""

import pytest

from sluice.audio_io import NullIO
from sluice.backend import MockSystem, Stream
from sluice.engine import Engine
from sluice.linker import NullLinker
from sluice.model import Mixer, STREAM


@pytest.fixture
def engine():
    eng = Engine(Mixer.demo(), MockSystem(), NullIO(realtime=False), NullLinker())
    eng.start()
    yield eng
    eng.shutdown()


def app_channel(eng):
    return next(c for c in eng.mixer.channels if not c.devices)


def mic_channel(eng):
    return next(c for c in eng.mixer.channels if c.devices)


# ----------------------------------------------------------------------------- 1. recording devices follow Broadcast
def test_a_microphones_recording_device_is_not_muted_by_broadcast(engine):
    """Discord often uses "Sluice (Mic)" as its microphone: muting Broadcast must not silence the voice chat."""
    mic = mic_channel(engine)
    engine.set_separate(mic.id, True)
    engine.set_master_mute(STREAM, True)
    engine.set_mute(mic.id, STREAM, True)
    assert engine._applied_gains[(mic.id, "solo")] == 1.0
    engine.set_mic_muted(True)  # "Mute my microphone" still does
    assert engine._applied_gains[(mic.id, "solo")] == 0.0


# ----------------------------------------------------------------------------- 3. Sluice's own outputs
def test_an_app_playing_into_the_broadcast_feed_is_moved_off_it(engine):
    engine.system.streams = [Stream(42, "mystery", "Mystery app", "sluice_stream")]
    engine.apply_rules(1000.0)
    assert engine.system.moves[-1] == (42, "sluice_desktop")  # 0.15.0: an app on no channel goes to Desktop
    assert any("Sluice: Broadcast" in n for n in engine.take_notices())


def test_an_app_on_a_recording_feed_goes_to_its_channel(engine):
    game = app_channel(engine)
    game.apps.append("mygame")
    engine.set_separate(game.id, True)
    engine.system.streams = [Stream(43, "mygame", "My game", game.solo_sink_name)]
    engine.apply_rules(1000.0)
    assert engine.system.moves[-1] == (43, game.sink_name)


# ----------------------------------------------------------------------------- 5. apps outside every channel
def test_apps_that_played_outside_every_channel_are_remembered_for_a_while(engine):
    engine.system.streams = [Stream(50, "chromium", "Chromium", engine.default_sink)]
    engine.apply_rules(1000.0)
    assert engine.recent_unassigned["chromium"][0] == "Chromium"
    engine.system.streams = []  # it stopped (an alert is a few seconds long)
    engine.apply_rules(1010.0)
    assert "chromium" in engine.recent_unassigned
    engine.apply_rules(1000.0 + 16 * 60)
    assert "chromium" not in engine.recent_unassigned


def test_playing_now_offers_them(qapp, tmp_path):
    from sluice.ui import MainWindow

    eng = Engine(Mixer.demo(), MockSystem(), NullIO(realtime=False), NullLinker())
    eng.start()
    win = MainWindow(eng, tmp_path / "config.json")
    try:
        eng.system.streams = [Stream(50, "chromium", "Chromium", eng.default_sink)]
        eng.apply_rules(1000.0)
        eng.system.streams = []
        eng.apply_rules(1001.0)
        bar = win.apps_bar
        bar.refresh()
        assert "1 not on a channel" in bar.text()
        bar._fill()
        texts = [a.text() for a in bar.menu.actions()]
        assert any(t.startswith("Chromium") and "not on a channel" in t for t in texts)
        game = app_channel(eng)
        bar._assign("chromium", game.id)
        bar.refresh()
        assert "not on a channel" not in bar.text() and "chromium" in game.apps
    finally:
        win.shutdown()


def test_a_stream_that_ended_while_being_moved_is_not_an_error(engine):
    game = app_channel(engine)
    game.apps.append("shredabillion.exe")
    engine.system.streams = [Stream(51891, "shredabillion.exe", "ShredABillion.exe", engine.default_sink)]

    def gone(index, sink):  # what PipeWire does when the stream closed a moment before
        engine.system.streams = []
        raise RuntimeError("51891")

    engine.system.move_stream = gone
    engine.take_errors()
    engine.apply_rules(1000.0)
    assert engine.take_errors() == []  # before 0.12.4: "Could not move ShredABillion.exe: 51891"


def test_a_real_move_failure_is_still_reported(engine):
    game = app_channel(engine)
    game.apps.append("stubborn")
    engine.system.streams = [Stream(7, "stubborn", "Stubborn", engine.default_sink)]
    engine.system.move_error = RuntimeError("refused")
    engine.take_errors()
    engine.apply_rules(1000.0)
    assert any("Could not move Stubborn" in e for e in engine.take_errors())


def test_ended_streams_are_forgotten(engine):
    engine._move_history = {1: [1.0], 2: [2.0]}
    engine.system.streams = [Stream(2, "x", "X", engine.default_sink)]
    engine.apply_rules(1000.0)
    assert 1 not in engine._move_history


# ----------------------------------------------------------------------------- 7. quitting while the session logs out
def test_the_tray_tooltip_is_only_sent_when_it_changes(qapp, tmp_path):
    from sluice.ui import MainWindow

    eng = Engine(Mixer.demo(), MockSystem(), NullIO(realtime=False), NullLinker())
    eng.start()
    win = MainWindow(eng, tmp_path / "config.json")
    try:
        sent = []

        class FakeTray:  # stands in for the panel icon (there is no tray without a desktop)
            def isVisible(self):
                return True

            def setIcon(self, icon):
                pass

            def setToolTip(self, text):
                sent.append(text)

        real, win._tray = win._tray, FakeTray()
        for _ in range(20):
            win._refresh_tray_icon()
        assert len(sent) <= 1  # it sent the same tooltip on every meter update (60 a second)
        eng.set_mic_muted(True)
        win._refresh_tray_icon()
        assert len(sent) == 2 and sent[-1] != sent[0]
        win._tray = real
    finally:
        win.shutdown()


def test_meters_run_at_half_rate_while_another_window_is_in_use(qapp, tmp_path):
    from sluice import ui_meters
    from sluice.ui import MainWindow

    eng = Engine(Mixer.demo(), MockSystem(), NullIO(realtime=False), NullLinker())
    eng.start()
    win = MainWindow(eng, tmp_path / "config.json")
    try:
        win.show()
        win.isActiveWindow = lambda: False
        # 0.14.0-beta.2: 30 a second in use, 15 behind another window (the dials draw at most 15 times a second)
        assert win._meter_interval() == 66 and abs(ui_meters.FRAME_S - 2 / 60) < 1e-9
        win.isActiveWindow = lambda: True
        assert win._meter_interval() == 33 and abs(ui_meters.FRAME_S - 1 / 60) < 1e-9
    finally:
        win.shutdown()
        ui_meters.FRAME_S = 1 / 60


# ----------------------------------------------------------------------------- 0.12.6: recording devices on by default
def test_new_setups_and_new_channels_have_their_own_recording_device(engine):
    assert all(c.separate for c in Mixer.default().channels if c.id != "desktop")
    added = engine.add_channel("Podcast")
    assert added.separate and added.solo_sink_name in engine.system.null_sinks
    assert added.solo_description == "Sluice: Podcast for OBS"  # 0.15.0: always, with no switch (beta.3: "for OBS")


def test_device_names_say_which_one_is_for_obs():
    """Tested on PipeWire 1.6 with OBS: OBS cannot be moved off a device (it opens its recordings "don't reconnect") and
    shows virtual devices too, so the names do the steering. 0.15.0: everything OBS should pick is "Sluice: X"; the inputs the
    apps play into are hidden and keep their "Play to Sluice (X)" names, which sort apart."""
    mixer = Mixer.default()
    game, broadcast = mixer.channel("game"), mixer.mix(STREAM)
    assert game.description == "Play to Sluice (Game)"
    assert game.solo_sink_description == game.solo_description == "Sluice: Game for OBS"  # (beta.3: "for OBS")
    assert broadcast.source_description == broadcast.description == "Sluice: Broadcast"
    assert mixer.channel("desktop").description == "Sluice: Desktop"
    assert mixer.channel("mic").solo_description == "Sluice: Mic"


def test_the_tray_shows_warnings_problems_and_a_lost_server(qapp, tmp_path, monkeypatch):
    from sluice import ui_tray
    from sluice.ui import MainWindow

    eng = Engine(Mixer.demo(), MockSystem(), NullIO(realtime=False), NullLinker())
    eng.start()
    win = MainWindow(eng, tmp_path / "config.json")
    shown = []

    class FakeTray:
        def isVisible(self):
            return True

        def setIcon(self, icon):
            pass

        def setToolTip(self, text):
            pass

    real, win._tray = win._tray, FakeTray()
    clock = [100.0]
    monkeypatch.setattr(ui_tray.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(ui_tray.icons, "tray_icon", lambda *wanted: shown.append(wanted))
    try:
        win._refresh_tray_icon(force=True)
        assert shown[-1][:2] == ("idle", None)
        eng.raw_mic["obs · doubled"] = "OBS records Sluice: Broadcast and also Sluice: Game"
        clock[0] += 0.1
        win._refresh_tray_icon()
        assert shown[-1][:2] == ("idle", None)  # held: a state lasts at least 400 ms
        clock[0] += 0.5
        win._refresh_tray_icon()
        assert shown[-1][:2] == ("idle", "warning")
        assert "doubled in OBS" in win._tray_tooltip()  # 0.15.0-beta.6: the short words ("Audio is doubled in OBS")
        eng.io.error = "callback failed"
        clock[0] += 0.5
        win._refresh_tray_icon()
        assert shown[-1][:2] == ("idle", "problem")  # red wins over amber
        eng.io.error = ""
        eng.server_lost = True
        clock[0] += 0.5
        win._refresh_tray_icon()
        assert shown[-1][0] == "disconnected" and "not answering" in win._tray_tooltip()
    finally:
        win._tray = real
        eng.server_lost = False
        win.shutdown()
