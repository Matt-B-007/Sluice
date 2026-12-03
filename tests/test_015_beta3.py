# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.3: apps that set themselves up (OBS's Desktop Audio, voice apps' microphone), the warnings for OBS hearing
itself and for OBS missing the channels, the "for OBS" device names, the tray click and minimizing, the version on screen,
the Set up your apps page, the restyled top bar and the start-up clock after the engine is put in."""

import os

import pytest

from sluice import app_status, autoroute, doubled, engine_install
from sluice.audio_io import NullIO
from sluice.backend import MockSystem, Recording
from sluice.engine import Engine
from sluice.linker import NullLinker
from sluice.model import Mixer, STREAM

MIC = "alsa_input.usb-Blue_Yeti.analog-stereo"  # MockSystem's default microphone (the Mic channel uses the default)
SLUICE_MIC = "sluice_solo_mic_mic"


@pytest.fixture
def engine():
    system = MockSystem()
    system.add_demo_streams()
    eng = Engine(Mixer.demo(), system, NullIO(realtime=False), NullLinker())
    eng.start()
    yield eng
    eng.shutdown()


@pytest.fixture
def win(qapp, tmp_path, engine):
    from sluice.ui import MainWindow

    window = MainWindow(engine, config_file=tmp_path / "config.json")
    window.resize(1456, 860)
    window.show()
    qapp.processEvents()
    yield window
    window.shutdown()


def rec(index, app, source, key=None):
    return Recording(index, app, (key or app).lower(), source)


def plan(recs, **kw):
    args = dict(
        desktop_sink="sluice_desktop",
        part_nodes={"sluice_stream_mic", "sluice_solo_game_mic", "sluice_solo_chat_mic"},
        raw_mics={MIC},
        mic_target=SLUICE_MIC,
        obs_auto=True,
        voice_auto=True,
    )
    args.update(kw)
    return autoroute.plan(recs, **args)


# ----------------------------------------------------------------------------- the plan
def test_obs_recording_only_desktop_gets_the_feed():
    moves = plan([rec(1, "OBS", "sluice_desktop", "obs"), rec(2, "OBS", SLUICE_MIC, "obs")])
    assert [(m.index, m.target, m.kind) for m in moves] == [(1, autoroute.FEED_SINK, "obs")]


def test_obs_with_its_own_sources_is_left_alone_and_comes_back_off_the_feed():
    separate = [rec(1, "OBS", "sluice_desktop", "obs"), rec(2, "OBS", "sluice_solo_game_mic", "obs")]
    assert plan(separate) == []  # a source per channel: Desktop stays Desktop (the feed would double them)
    back = [rec(1, "OBS", autoroute.FEED_SINK, "obs"), rec(2, "OBS", "sluice_stream_mic", "obs")]
    assert [(m.index, m.target, m.kind) for m in plan(back)] == [(1, None, "obs-back")]
    assert [(m.index, m.target) for m in plan([rec(1, "OBS", autoroute.FEED_SINK, "obs")], obs_auto=False)] == [(1, None)]
    assert plan([rec(1, "OBS", "sluice_desktop", "obs")], obs_auto=False) == []


def test_voice_apps_on_the_raw_microphone_get_sluice_mic_and_nothing_else_is_moved():
    recs = [
        rec(1, "WEBRTC VoiceEngine", MIC, "discord"),
        rec(2, "OBS", MIC, "obs"),  # OBS recording the raw mic is a choice (never moved)
        rec(3, "Audacity", MIC, "audacity"),  # not a voice app
        rec(4, "Zoom", "sluice_solo_mic_mic", "zoom"),  # already right
        rec(5, "Firefox", "alsa_input.other", "firefox"),  # another microphone, not one Sluice uses
    ]
    assert [(m.index, m.target, m.kind) for m in plan(recs)] == [(1, SLUICE_MIC, "mic")]
    assert plan(recs, voice_auto=False) == [] and plan(recs, mic_target=None) == []
    assert plan(recs, skip=["discord"]) == []  # Undo was pressed for Discord


def test_a_recording_that_is_not_linked_yet_is_not_planned():
    assert plan([rec(1, "OBS", "", "obs"), rec(2, "discord", "", "discord")]) == []


# ----------------------------------------------------------------------------- the engine
def test_the_engine_points_obs_desktop_audio_at_the_feed_and_says_so_once(engine):
    system = engine.system
    system.recs = [rec(11, "OBS", "sluice_desktop", "obs"), rec(12, "OBS", SLUICE_MIC, "obs")]
    engine.check_raw_mic(100.0)
    assert system.recs[0].source == autoroute.FEED_SINK and system.rec_moves == [(11, autoroute.FEED_SINK)]
    notices = engine.take_auto_notices()
    assert len(notices) == 1 and notices[0][1] == "obs:OBS" and "except your mic" in notices[0][0]
    assert engine.recorded[autoroute.FEED_SINK] == ["OBS"]
    engine.check_raw_mic(106.0)
    assert engine.raw_mic == {} and engine.take_auto_notices() == []  # nothing doubled, nothing missing, told once
    engine.undo_auto("obs:OBS")  # Undo: turned off, and Desktop Audio is Sluice: Desktop again
    assert engine.mixer.obs_desktop_auto is False and system.recs[0].source == "sluice_desktop"


def test_with_the_switch_off_obs_recording_desktop_only_is_warned_about(engine):
    engine.mixer.obs_desktop_auto = False
    engine.system.recs = [rec(11, "OBS", "sluice_desktop", "obs"), rec(12, "OBS", SLUICE_MIC, "obs")]
    engine.check_raw_mic(100.0)
    engine.check_raw_mic(100.0 + doubled.SECONDS + 1)
    key = "OBS" + doubled.MISSING_KEY
    assert key in engine.raw_mic and "missing" in engine.raw_mic[key] and "Game" in engine.raw_mic[key]
    assert doubled.short_for(key) == "⚠ OBS is missing your channels"


def test_obs_recording_the_channel_its_monitoring_plays_into_is_a_loop(engine):
    obs = engine.add_channel("OBS")
    engine.assign_app("obs", obs.id)
    engine.system.recs = [rec(11, "OBS", f"{obs.solo_sink_name}_mic", "obs"), rec(12, "OBS", SLUICE_MIC, "obs")]
    engine.check_raw_mic(100.0)
    engine.check_raw_mic(100.0 + doubled.SECONDS + 1)
    key = "OBS" + doubled.LOOP_KEY
    assert key in engine.raw_mic and "hears itself" in engine.raw_mic[key] and "Sluice: OBS" in engine.raw_mic[key]
    assert doubled.short_for(key) == "⚠ OBS hears itself"
    assert obs.solo_description == "Sluice: OBS"  # (not "Sluice: OBS for OBS")


def test_a_voice_app_on_the_raw_microphone_is_moved_and_undo_leaves_it_alone(engine):
    system = engine.system
    system.recs = [rec(21, "WEBRTC VoiceEngine", MIC, "discord")]
    engine.check_raw_mic(100.0)
    assert system.recs[0].source == SLUICE_MIC
    text, token = engine.take_auto_notices()[0]
    assert token == "mic:Discord" and "Sluice: Mic" in text
    engine.undo_auto(token)
    assert system.recs[0].source == MIC and "discord" in engine.mixer.mic_auto_skip
    engine.check_raw_mic(110.0)
    assert system.recs[0].source == MIC  # left alone from now on
    again = Mixer.from_dict(engine.mixer.to_dict())
    assert "discord" in again.mic_auto_skip and again.voice_mic_auto and again.obs_desktop_auto


def test_turning_voice_apps_off_gives_them_their_microphone_back(engine):
    system = engine.system
    system.recs = [rec(21, "Zoom", MIC, "zoom")]
    engine.check_raw_mic(100.0)
    assert system.recs[0].source == SLUICE_MIC
    engine.set_voice_mic_auto(False)
    assert system.recs[0].source == MIC


def test_an_app_that_keeps_taking_its_recording_back_is_left_alone_for_a_while(engine):
    system = engine.system
    system.recs = [rec(21, "Zoom", MIC, "zoom")]
    for n in range(4):
        system.recs = [rec(21, "Zoom", MIC, "zoom")]  # Zoom takes it back each time
        engine.check_raw_mic(100.0 + 3.1 * n)
    assert len(system.rec_moves) == 3


def test_a_recording_just_moved_is_not_asked_again_before_wireplumber_links_it(engine):
    system = engine.system
    system.recs = [rec(21, "Zoom", MIC, "zoom")]
    system.move_recording = lambda index, target: system.rec_moves.append((index, target))  # (not linked yet)
    engine.check_raw_mic(100.0)
    engine.check_raw_mic(100.5)
    engine.check_raw_mic(101.0)
    assert system.rec_moves == [(21, SLUICE_MIC)]


def test_the_feed_carries_broadcast_without_the_microphones_or_obs_itself(engine):
    gains = engine._applied_gains
    stream = engine.mixer.mix(STREAM)
    game = engine.mixer.channel("game")
    assert gains[("mic", autoroute.FEED)] == 0.0
    assert gains[("game", autoroute.FEED)] == pytest.approx(engine.mixer.route_gain(game, stream))
    assert gains[("mix", autoroute.FEED)] == (engine.mixer.master_gain(stream), stream.limiter)
    obs = engine.add_channel("OBS")
    engine.assign_app("obs", obs.id)
    engine._push_gains()
    assert gains[(obs.id, autoroute.FEED)] == 0.0  # OBS's own monitoring would loop back


def test_channel_devices_are_named_for_obs_and_the_microphone_keeps_its_name(engine):
    assert engine.mixer.channel("game").solo_description == "Sluice: Game for OBS"
    assert engine.mixer.channel("mic").solo_description == "Sluice: Mic"
    assert engine.system.null_sinks["sluice_solo_chat"][0] == "Sluice: Chat for OBS"


# ----------------------------------------------------------------------------- the window
def test_the_version_shows_in_the_top_bar_and_in_settings_updates(win, qapp):
    from sluice import __version__

    assert win.version_chip.text() == __version__ and win.version_chip.isVisibleTo(win)
    win.open_settings("Updates")
    qapp.processEvents()
    page = win.settings_window
    assert page.version_name.text() == f"You have Sluice {__version__}"
    win.engine.mixer.last_update_check = 0
    assert "not looked" in page.version_details()
    win.engine.mixer.update_channel = "beta"
    win.engine.mixer.last_update_check = 1_000_000.0
    assert page.version_details(now=1_000_100.0).startswith("Beta updates") and " at " in page.version_details(now=1_000_100.0)
    page.close()


def test_file_settings_and_help_sit_in_boxes_and_light_up_while_open(win, qapp):
    for button in (win.file_button, win.settings_button, win.help_button):
        assert button.objectName() == "topmenu"
    assert not win.file_button.icon().isNull() and not win.settings_button.icon().isNull()
    win.open_settings()
    qapp.processEvents()
    assert win.settings_button.property("open") == "true"
    win.settings_window.close()
    qapp.processEvents()
    assert win.settings_button.property("open") == "false"


def test_minimizing_keeps_the_taskbar_unless_the_tray_is_chosen(win):
    assert win.engine.mixer.minimize_to_tray is False
    win._refresh_settings_menu()
    assert win.minimize_actions[False].isChecked()
    win.set_minimize_to_tray(True)
    assert win.engine.mixer.minimize_to_tray and win.minimize_actions[True].isChecked()
    assert "hides it in the tray" in win.minimize_detection()


def test_the_set_up_your_apps_page_says_how_each_app_is_set_up(win, qapp, engine):
    # (0.15.0-beta.4: the page is a card per app now; this checks the same things on the cards)
    engine.system.recs = [rec(11, "OBS", "sluice_desktop", "obs"), rec(12, "OBS", SLUICE_MIC, "obs")]
    engine.check_raw_mic(100.0)
    engine.apply_rules(100.0)
    win.open_settings("Streaming")  # the old name still opens it
    qapp.processEvents()
    page = win.settings_window
    assert page.sections.currentItem().text() == "Set up your apps"
    cards = page.apps_page.cards
    assert cards["obs"].status.text == "Records all your channels and Sluice: Mic"
    assert "Discord's sound goes to Chat" in [c.text for c in cards["discord"].checks]
    assert not page.apps_page.problems
    win.obs_auto_action.trigger()  # the switch on the page is this action
    assert engine.mixer.obs_desktop_auto is False
    page.close()


def test_a_warning_shows_in_the_list_with_what_to_do(engine):
    engine.mixer.obs_desktop_auto = False
    engine.system.recs = [rec(11, "OBS", "sluice_desktop", "obs")]
    engine.check_raw_mic(100.0)
    engine.check_raw_mic(100.0 + doubled.SECONDS + 1)
    lines = app_status.describe(engine)
    bad = [line for line in lines if not line.ok]
    assert bad and bad[0].title == "OBS is missing your channels" and "Set up your apps" in bad[0].detail


def test_a_change_in_another_app_comes_with_an_undo_button(win, engine, qapp):
    engine.system.recs = [rec(21, "WEBRTC VoiceEngine", MIC, "discord")]
    engine.check_raw_mic(100.0)
    win._tick_engine()
    # 0.15.0-beta.6: the Undo is in the needs-a-look panel's list of changes for the session (it was a 30-second button)
    assert win.changes.items and "Sluice: Mic" in win.status_label.text()
    win.changes.undo(win.changes.items[0])
    assert not win.changes.items and engine.system.recs[0].source == MIC


def test_the_tour_says_leave_your_apps_on_default(win, monkeypatch):
    from sluice.ui_tour import STEPS, Tour

    titles = [title for title, _text, _action in STEPS]
    assert "Leave your apps on Default" in titles
    opened = []
    monkeypatch.setattr(win, "open_app_setup", lambda: opened.append(True))
    tour = Tour(win)
    tour.go(titles.index("Leave your apps on Default"))
    assert tour.action.text() == "Set up your apps"
    tour.action.click()
    assert opened == [True]
    tour.close()


# ----------------------------------------------------------------------------- start-up
def test_putting_the_engine_in_restarts_with_the_start_up_clock_reset(monkeypatch, tmp_path):
    from sluice.reconnect import RESTARTED_AT

    monkeypatch.delenv(RESTARTED_AT, raising=False)
    monkeypatch.delenv("SLUICE_ENGINE_TRIED", raising=False)
    monkeypatch.setattr(engine_install, "state", lambda *a: "missing")
    monkeypatch.setattr(engine_install, "bundled_wheel", lambda *a: tmp_path / "x.whl")
    monkeypatch.setattr(engine_install, "save_current", lambda *a: None)
    monkeypatch.setattr(engine_install, "install", lambda *a: "")
    restarts = []
    engine_install.ensure(restart=lambda *a: restarts.append(a), python="python")
    assert restarts and float(os.environ[RESTARTED_AT]) > 0
    monkeypatch.delenv(RESTARTED_AT)
    monkeypatch.delenv("SLUICE_ENGINE_TRIED")


# ----------------------------------------------------------------------------- the bug report
def test_the_report_listens_to_each_input_pair_and_says_when_the_voice_is_on_another():
    import numpy as np

    from sluice import report

    frames = np.zeros((4800, 18), dtype=np.float32)
    frames[:, 4] = 0.3  # the voice is on AUX4, not on AUX0/AUX1

    class Fake:
        def __init__(self, command, **kw):
            self.command = command

        def communicate(self, timeout=None):
            return frames.tobytes(), b""

    text = report.input_levels("elgato", 18, popen=Fake)
    assert "AUX0/AUX1" in text and "Sluice uses this pair" in text and "AUX4/AUX5" in text
    assert "The loudest input is AUX4" in text
    frames[:] = 0
    frames[:, 0] = 0.3
    assert "loudest" not in report.input_levels("elgato", 18, popen=Fake)


def test_the_report_has_the_channels_even_without_the_settings(win):
    from sluice import report

    channels = win._channels_summary()
    assert "Chat" in channels and "apps: Discord" in channels and "Listen" in channels and "Broadcast" in channels
    assert win._mic_inputs() == [("alsa_input.usb-Blue_Yeti.analog-stereo", 2)]
    text = report.build_report(include_settings=False)
    assert "===== Channels" in text and "apps: Discord" in text and "modules loaded" not in text
    assert "(left out: chosen when the report was made)" in text


def test_the_efficiency_section_leaves_out_helper_programs_when_none_ran():
    from sluice import efficiency

    data = {"seconds": 120.0, "cpu_seconds": 2.0, "by_state": {}, "cpu": {"all": 1.0}, "helper_launches": 0}
    assert "helper programs" not in efficiency.format_section(data)


def test_your_apps_now_follows_what_records_while_the_page_is_open(win, qapp, engine):
    win.open_settings("Set up your apps")
    qapp.processEvents()
    page = win.settings_window
    assert page.apps_page.cards["obs"].status.text == "Not open now"
    engine.system.recs = [rec(11, "OBS", "sluice_desktop", "obs")]
    engine.check_raw_mic(100.0)
    page._refresh_apps_if_shown()
    assert page.apps_page.cards["obs"].status.text.startswith("Records all your channels")
    page.close()


def test_the_report_reads_the_wav_file_newer_pipewire_writes():
    """A beta report (PipeWire 1.6) showed "nan dB": pw-record wrote a WAV header, read as samples it shifted the channels,
    and one odd value made a whole channel "nan"."""
    import io

    import numpy as np

    from sluice import report

    frames = np.zeros((4800, 18), dtype=np.float32)
    frames[:, 0] = 0.5
    import struct

    # (0.15.0-beta.5: a float WAV header, format 3; beta.3 wrote this test with Python's wave module, whose header says whole
    # numbers, and a float 0.5 read as a whole number happens to be -6 dB too)
    fmt = struct.pack("<HHIIHH", 3, 18, 48000, 48000 * 72, 72, 32)
    body = b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", 0xFFFFFFFF) + frames.tobytes()
    buffer = io.BytesIO(b"RIFF" + struct.pack("<I", 0xFFFFFFFF) + body)
    outputs = [buffer.getvalue()]

    class Fake:
        def __init__(self, command, **kw):
            pass

        def communicate(self, timeout=None):
            return outputs[0], b""

    text = report.input_levels("elgato", 18, popen=Fake)
    assert "nan" not in text and text.splitlines()[0].split()[1] == "-6"  # AUX0 at 0.5 is -6 dB: nothing shifted
    frames[0, 3] = np.nan  # raw samples with one odd value
    outputs[0] = frames.tobytes()
    assert "nan" not in report.input_levels("elgato", 18, popen=Fake)


def test_a_start_in_the_tray_ends_start_up_there(monkeypatch):
    """A report read "window shown 846 s": started in the tray, the first opening is not part of starting."""
    from sluice import efficiency

    monkeypatch.setattr(efficiency, "STARTUP", {})
    monkeypatch.setattr(efficiency, "process_age", lambda: 0.4)
    efficiency.startup_mark("window built")
    efficiency.startup_mark("started in the tray")
    monkeypatch.setattr(efficiency, "process_age", lambda: 846.0)
    efficiency.startup_mark("window shown")
    efficiency.startup_mark("first meter")
    assert list(efficiency.STARTUP) == ["window built", "started in the tray"]


def test_chrome_updated_while_it_runs_still_goes_to_browser():
    """The beta report: "chrome (deleted)" stayed on Desktop, and OBS's Browser source was silent."""
    from sluice.backend import Stream

    mixer = Mixer.demo()
    browser = mixer.channel("browser")
    browser.apps = ["chrome"]
    from sluice.pipewire import program_name

    stream = Stream(5, program_name("chrome (deleted)").lower(), "Google Chrome", "sluice_desktop")
    assert mixer.channel_for_stream(stream, lambda key: {key}) is browser
