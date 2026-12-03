# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.4: Set up your apps as a card per app (numbered steps, a live checklist, its switch), what needs a look at the
top with a button for each, and the warning for a channel OBS has no source for."""

import pytest

from sluice import app_setup, doubled
from sluice.audio_io import NullIO
from sluice.backend import MockSystem, Recording
from sluice.engine import Engine
from sluice.linker import NullLinker
from sluice.model import Mixer

MIC = "alsa_input.usb-Blue_Yeti.analog-stereo"
SLUICE_MIC = "sluice_solo_mic_mic"


@pytest.fixture
def engine():
    system = MockSystem()
    system.add_demo_streams()  # Firefox, Spotify and VLC (Music), Discord (Chat), a game (Game)
    eng = Engine(Mixer.demo(), system, NullIO(realtime=False), NullLinker())
    eng.start()
    eng.apply_rules(1.0)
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


PER_CHANNEL = [
    rec(11, "OBS", SLUICE_MIC, "obs"),
    rec(12, "OBS", "sluice_solo_game_mic", "obs"),
    rec(13, "OBS", "sluice_solo_chat_mic", "obs"),
]


def settle(engine, recs):
    engine.system.recs = list(recs)
    engine.check_raw_mic(100.0)
    engine.check_raw_mic(100.0 + doubled.UNRECORDED_SECONDS + 1)


def test_the_channel_warning_waits_for_obs_to_find_its_sources_again(engine):
    """0.15.0-beta.5: after Sluice restarts, OBS takes a while to put its sources back; a report warned 21 s in."""
    engine.system.recs = list(PER_CHANNEL)
    engine.check_raw_mic(100.0)
    engine.check_raw_mic(100.0 + doubled.SECONDS + 1)
    assert "OBS" + doubled.UNRECORDED_KEY not in engine.raw_mic


def test_a_channel_obs_has_no_source_for_is_warned_about_while_something_plays_on_it(engine):
    settle(engine, PER_CHANNEL)
    key = "OBS" + doubled.UNRECORDED_KEY
    assert key in engine.raw_mic and "Music" in engine.raw_mic[key] and "Sluice: Music for OBS" in engine.raw_mic[key]
    assert doubled.short_for(key) == "⚠ OBS doesn't record a channel"
    problems, cards = app_setup.state(engine)
    assert [p.title for p in problems] == ["OBS doesn't record Music yet"]
    assert problems[0].button == ("Copy name", "copy:Sluice: Music for OBS")
    assert cards[1].mode == app_setup.OBS_PER


def test_no_warning_when_obs_records_broadcast_or_nothing_plays_there(engine):
    settle(engine, PER_CHANNEL + [rec(14, "OBS", "sluice_stream_mic", "obs")])
    assert "OBS" + doubled.UNRECORDED_KEY not in engine.raw_mic
    engine.system.streams = [s for s in engine.system.streams if s.name not in ("Spotify", "VLC media player")]
    engine.apply_rules(2.0)
    settle(engine, PER_CHANNEL)
    assert "OBS" + doubled.UNRECORDED_KEY not in engine.raw_mic  # Music plays nothing: not missed


def test_a_voice_app_on_the_microphone_shows_at_the_top_and_one_click_gives_it_sluice_mic(engine):
    engine.mixer.voice_mic_auto = False
    settle(engine, [rec(21, "WEBRTC VoiceEngine", MIC, "discord")])
    problems, cards = app_setup.state(engine)
    assert problems[0].title == "Discord hears your microphone directly" and problems[0].button[1] == "mic:Discord"
    assert cards[0].status.ok is False
    engine.use_sluice_mic("Discord")
    assert engine.system.recs[0].source == SLUICE_MIC


def test_the_cards_say_what_works(engine):
    settle(engine, [rec(11, "OBS", "sluice_desktop", "obs"), rec(12, "OBS", SLUICE_MIC, "obs")])
    problems, cards = app_setup.state(engine)
    by_key = {c.key: c for c in cards}
    assert problems == []
    assert by_key["obs"].mode == app_setup.OBS_ONE and all(c.ok for c in by_key["obs"].checks)
    assert by_key["discord"].running and by_key["calls"].running is False
    assert "Spotify is on Music" in [c.text for c in by_key["apps"].checks]
    firefox = next(c for c in by_key["apps"].checks if c.text.startswith("Firefox"))
    assert firefox.ok is None and firefox.button[0] == "Choose a channel"


def test_the_page_draws_the_cards_and_its_buttons_work(win, engine, qapp):
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QFrame, QPushButton

    settle(engine, PER_CHANNEL)
    win.open_settings("Set up your apps")
    qapp.processEvents()
    page = win.settings_window.apps_page
    frames = {f.property("card"): f for f in page.findChildren(QFrame, "setupcard") if f.property("card")}
    assert set(frames) == {"discord", "obs", "apps", "calls"}
    assert frames["calls"].toggle.text() == "Show steps"  # not open: folded
    assert frames["obs"].toggle.text() == "Hide"
    copy = next(b for b in frames["obs"].findChildren(QPushButton) if b.accessibleName() == "Copy name")
    copy.click()
    assert QGuiApplication.clipboard().text().startswith("Sluice: ")
    one = next(b for b in frames["obs"].findChildren(QPushButton) if b.accessibleName() == "OBS: One source (simplest)")
    one.click()
    qapp.processEvents()
    assert page.obs_mode == app_setup.OBS_ONE
    frames = {f.property("card"): f for f in page.findChildren(QFrame, "setupcard") if f.property("card")}
    frames["calls"].toggle.click()
    qapp.processEvents()
    assert page.expanded["calls"] is True
    page.act("show:obs")
    assert page.expanded["obs"] is True
    page.act("assign:game:firefox")
    assert "firefox" in engine.mixer.channel("game").apps
    win.settings_window.close()


def test_everything_set_up_says_so(win, engine, qapp):
    settle(engine, [rec(11, "OBS", "sluice_desktop", "obs"), rec(12, "OBS", SLUICE_MIC, "obs")])
    win.open_settings("Set up your apps")
    qapp.processEvents()
    from PySide6.QtWidgets import QFrame

    top = win.settings_window.apps_page.findChildren(QFrame, "setupcard")[0]
    assert top.accessibleName() == "Everything is set up"
    win.settings_window.close()


# ----------------------------------------------------------------------------- 0.15.0-beta.5
def _wav(frames, tag, bits):
    import struct

    data = frames.tobytes()
    channels = frames.shape[1]
    fmt = struct.pack("<HHIIHH", tag, channels, 48000, 48000 * channels * bits // 8, channels * bits // 8, bits)
    body = b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", 0xFFFFFFFF) + data
    return b"RIFF" + struct.pack("<I", 0xFFFFFFFF) + body


def _fake(output):
    class Fake:
        def __init__(self, command, **kw):
            pass

        def communicate(self, timeout=None):
            return output, b""

    return Fake


def test_the_report_reads_whole_number_samples_pipewire_16_writes():
    """A beta report showed "771 dB": the WAV file held 32-bit whole numbers, read as floats."""
    import numpy as np

    from sluice import report

    frames = np.zeros((4800, 18), dtype=np.int32)
    frames[:, 0] = int(0.5 * 2**31)
    frames[:, 6] = -3  # quiet noise, negative: as float bits it was nonsense
    text = report.input_levels("elgato", 18, popen=_fake(_wav(frames, 1, 32)))
    assert "771" not in text and text.splitlines()[0].split()[1] == "-6" and "s32" in text
    raw = frames.tobytes()  # no header at all: floats can't be sound here, so whole numbers
    assert report.input_levels("elgato", 18, popen=_fake(raw)).splitlines()[0].split()[1] == "-6"
    floats = np.zeros((4800, 2), dtype=np.float32)
    floats[:, 1] = 0.25
    assert "-12" in report.input_levels("mic", 2, popen=_fake(_wav(floats, 3, 32)))


def test_an_app_another_program_routed_is_left_where_it_is(engine):
    """A beta report: Chrome was taken off "discord_capture" (Discord's screen share) three times, and put back by Discord."""
    from sluice.backend import Device, Stream

    engine.sinks = list(engine.sinks) + [Device("discord_capture", "discord_capture", virtual=True)]
    chrome = Stream(77, "chrome", "Google Chrome", "discord_capture")
    assert engine._target_sink(chrome) is None
    on_card = Stream(78, "chrome", "Google Chrome", engine.sinks[0].name)
    assert engine._target_sink(on_card) is not None  # a sound card: still moved
