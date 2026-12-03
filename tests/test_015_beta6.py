# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.6: dials on the percent scale, the Master column as Headphones and Stream with level lights, Audio health,
"needs a look" with short warnings and an undo list, one question for how Sluice runs, the welcome screen, readable text and
a text size, dragging apps between cards, and OBS's sources put back after Sluice starts again."""

import re
import time
from pathlib import Path

import pytest

from sluice import captures, doubled, health, run_modes
from sluice import ui_hud as hud
from sluice.audio_io import NullIO
from sluice.backend import MockSystem, Recording
from sluice.engine import Engine
from sluice.linker import NullLinker
from sluice.model import MAX_DB, MIN_DB, MONITOR, STREAM, Mixer

SRC = Path(__file__).resolve().parent.parent / "sluice"


@pytest.fixture
def engine():
    system = MockSystem()
    system.add_demo_streams()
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


# ---------------------------------------------------------------- the dials
def test_a_dial_shows_the_percent_people_know():
    """Half a ring is 50%; 100% (0 dB) is the bright mark at 80%; the boost to +12 dB (about 158%) fills the rest."""
    assert hud.db_to_pos(0.0) == pytest.approx(hud.NORMAL_AT)
    assert hud.db_to_pos(hud.pct_to_db(50.0)) == pytest.approx(hud.NORMAL_AT / 2)
    assert hud.db_to_pos(MAX_DB) == pytest.approx(1.0) and hud.db_to_pos(MIN_DB) == 0.0
    for db in (-40.0, -18.0, -6.0, 0.0, 3.0, 12.0):
        assert hud.pos_to_db(hud.db_to_pos(db)) == pytest.approx(db, abs=0.01)


def test_both_shows_the_percent_big_and_the_db_small(monkeypatch):
    from sluice import ui_base

    monkeypatch.setattr(ui_base, "UNITS", "both")
    assert hud.level_parts(-6.0) == ("79%", "−6.0 DB")
    assert hud.level_line(-6.0) == "79% · −6.0 dB"


def test_a_step_is_a_percent_unless_levels_show_in_db(monkeypatch):
    from sluice import ui_base

    monkeypatch.setattr(ui_base, "UNITS", "both")
    assert hud.db_to_pct(hud.step_db(hud.pct_to_db(50.0), 1)) == pytest.approx(51.0, abs=0.3)
    assert hud.step_db(0.0, 1, fine=True) > 0.0  # a fine step always moves (levels are kept to 0.1 dB)
    monkeypatch.setattr(ui_base, "UNITS", "db")
    assert hud.step_db(-6.0, 1) == -5.0 and hud.step_db(-6.0, -1, fine=True) == pytest.approx(-6.1)


# ---------------------------------------------------------------- audio health
def test_crackles_make_the_light_amber_then_red_and_offer_more_delay():
    c = health.Crackles()
    now = 1000.0
    assert health.state(c, now) == "ok" and health.offer(c, 512, now, 0.0) is None
    c.update(3, now)
    assert health.state(c, now) == "crackle" and health.offer(c, 512, now, 0.0) == 1024
    c.update(12, now + 1)
    assert health.state(c, now + 1) == "bad" and c.total == 12
    assert health.state(c, now + 400) == "ok"  # quiet again after five minutes
    assert sum(c.bars(now + 1)) == 12 and len(c.bars(now)) == health.STRIP_BARS
    assert health.offer(c, 2048, now + 1, 0.0) is None  # already the largest


def test_a_raised_delay_is_offered_back_down_after_a_long_quiet_spell():
    c = health.Crackles()
    assert health.offer(c, 1024, 100.0, 0.0) is None
    assert health.offer(c, 1024, health.LOWER_AFTER_SECONDS + 1, 0.0) == 512
    assert health.offer(c, 512, health.LOWER_AFTER_SECONDS + 1, 0.0) is None  # never offered below the default


def test_the_level_light_says_ok_limiting_or_too_loud():
    w = health.LevelWatch()
    for i in range(30):
        w.push(0.4, i * 0.05)
    assert w.state(True, 1.5) == "ok"
    w.push(0.9, 1.55)
    assert w.state(True, 1.55) == "ok"  # (0.15.0-beta.7: one stray peak is not limiting)
    w.push(0.9, 1.57)
    assert w.state(True, 1.57) == "limit"
    for i in range(60):
        w.push(0.9, 1.6 + i * 0.05)
    assert w.state(True, 4.6) == "loud"
    w2 = health.LevelWatch()
    w2.push(1.0, 0.0)
    w2.push(1.0, 0.05)
    assert w2.state(False, 0.1) == "loud" and w2.state(True, 0.1) == "limit"


def test_the_engine_counts_crackles_for_the_panel(engine):
    engine._xrun_base = engine.io.xruns - 4
    engine.crackles.update(engine.dropout_counts()[0], time.monotonic())
    assert engine.crackles.total == 4 and engine.health_state() == "crackle"
    assert engine.delay_offer() == 1024


# ---------------------------------------------------------------- short warnings
def test_every_warning_has_a_short_title_and_one_line():
    assert doubled.brief("OBS" + doubled.KEY, ("doubled", "OBS", ["Sluice: Game for OBS"])) == (
        "Game is doubled in OBS",
        "Your stream gets Game twice, so it sounds hollow.",
    )
    assert doubled.brief("OBS" + doubled.LOOP_KEY)[0] == "OBS hears itself"
    assert doubled.brief("OBS" + doubled.MISSING_KEY)[0] == "OBS is missing your channels"
    title, line = doubled.brief("OBS" + doubled.UNRECORDED_KEY, ("unrecorded", "OBS", [("Sluice: Chat for OBS", "Chat")]))
    assert title == "OBS doesn't record Chat" and "won't be on your stream" in line
    for key in (doubled.KEY, doubled.LOOP_KEY, doubled.MISSING_KEY, doubled.UNRECORDED_KEY):
        assert len(doubled.brief("OBS" + key)[1].split()) <= 12


def test_needs_a_look_counts_problems_and_keeps_the_changes(win, engine, qapp):
    assert "All good" in win.needs_button.text()
    engine.raw_mic = {"OBS" + doubled.MISSING_KEY: "OBS records Sluice: Desktop..."}
    engine.raw_info = {"OBS" + doubled.MISSING_KEY: ("missing", "OBS", ["Game"])}
    win.update_needs()
    assert "1 needs a look" in win.needs_button.text()
    items = win.needs_items()
    assert items[0].title == "OBS is missing your channels" and items[0].actions[0][0] == "Send all channels to OBS"
    win.show_needs()
    qapp.processEvents()
    assert win.needs_panel.isVisible()
    items[0].ignore()
    engine.raw_mic = {}
    win.update_needs()
    assert "All good" in win.needs_button.text() and engine.ignored_warnings()
    engine.show_ignored_again()
    assert not engine.ignored_warnings()
    win.needs_panel.hide()


# ---------------------------------------------------------------- the Master column
def test_master_is_headphones_and_stream_with_a_light_each(win, engine, qapp):
    master = win.console.master
    assert master.listen_device is not None and master.copy_button is not None and master.hear_button is not None
    assert master.states[MONITOR].text() == health.LEVEL_WORDS["ok"]
    now = time.monotonic()
    for i in range(20):
        master.watches[STREAM].push(0.95, now - 0.5 + i * 0.02)
    master._show_level(STREAM, master.watches[STREAM].state(True, now))
    assert "LIMITING" in master.states[STREAM].text() or "TOO LOUD" in master.states[STREAM].text()
    engine.set_master_mute(STREAM, True)
    master.sync()
    assert master.muted_lines[STREAM].text() == "STREAM MUTED · NOTHING GOES OUT" and master.blocks[STREAM].edge == hud.MUTE
    assert master.mutes[STREAM].tone == "danger"  # (muting the stream is red; muting Headphones is not: beta.7)
    engine.set_master_mute(STREAM, False)


def test_the_mic_headline_says_what_reaches_the_stream(win, engine, qapp):
    from sluice.ui_console import mic_headline

    strip = win.console.you._mic_strip()
    assert mic_headline(engine, strip)[0] == "LIVE ON STREAM"
    engine.set_master_mute(STREAM, True)
    assert mic_headline(engine, strip)[0] == "STREAM MUTED"
    engine.set_master_mute(STREAM, False)
    strip.channel.mutes[STREAM] = True
    assert mic_headline(engine, strip)[0] == "NOT ON STREAM"
    strip.channel.mutes[STREAM] = False


def test_audio_health_fix_raises_the_delay_with_undo(win, engine, qapp):
    panel = win.console.you.health
    engine.crackles.update(engine.crackles._seen + 3, time.monotonic())
    panel.refresh()
    assert panel.title.text() == "CRACKLING" and panel.fix.isVisibleTo(win)
    before = engine.mixer.buffer_frames
    panel.fix.click()
    assert engine.mixer.buffer_frames > before and win.changes.items[0].text.startswith("Delay")
    win.changes.undo(win.changes.items[0])
    assert engine.mixer.buffer_frames == before
    panel.open_details()
    qapp.processEvents()
    assert panel.details.isVisible() and "quantum" in panel.details.raw.text()
    panel.details.hide()


# ---------------------------------------------------------------- how Sluice runs
def test_one_question_sets_the_four_startup_settings():
    assert run_modes.detect("minimized", "tray", True, "window") == run_modes.ALWAYS
    assert run_modes.detect("minimized", "minimize", False, "panel") == run_modes.TASKBAR
    assert run_modes.detect("off", "quit", False, "window") == run_modes.OPEN
    assert run_modes.detect("window", "quit", False, "window") == run_modes.CUSTOM
    assert run_modes.suggested(False) == run_modes.TASKBAR


def test_picking_an_answer_sets_them(win, engine, monkeypatch):
    from sluice import launcher

    seen = {}
    monkeypatch.setattr(launcher, "set_autostart", lambda mode: seen.setdefault("start", mode))
    monkeypatch.setattr(launcher, "autostart_state", lambda: seen.get("start", "off"))
    assert win.set_run_mode(run_modes.OPEN, quiet=True)
    assert engine.mixer.close_action == "quit" and not engine.mixer.minimize_to_tray and win.run_mode() == run_modes.OPEN


# ---------------------------------------------------------------- moving apps
def test_an_app_moves_between_cards_and_can_be_undone(win, engine, qapp):
    key = next(iter(engine.mixer.channel("music").apps))
    win.move_app(key, "chat")
    assert key in engine.mixer.channel("chat").apps and key not in engine.mixer.channel("music").apps
    assert win.changes.items[0].kind == "move"
    win.changes.undo(win.changes.items[0])
    assert key in engine.mixer.channel("music").apps
    before = len(engine.mixer.channels)
    win.move_app(key, None, new_channel=True)
    assert len(engine.mixer.channels) == before + 1 and key in engine.mixer.channels[-1].apps


def test_app_chips_drag_and_open_a_menu(win, engine, qapp):
    from sluice.ui_console import APP_MIME, Tag

    card = next(c for c in win.console.cards if c.channel.id == "music")
    tags = [t for t in card.tags if isinstance(t, Tag) and t.key]
    assert tags and tags[0].owner is card and card.acceptDrops()
    win.console.begin_drag(tags[0].text, card.channel)
    assert all(c.drop_state == ("" if c is card else "maybe") for c in win.console.cards)
    win.console.end_drag()
    assert all(c.drop_state == "" for c in win.console.cards) and APP_MIME.startswith("application/")


# ---------------------------------------------------------------- OBS's sources after a restart
def test_obs_recordings_are_written_down_and_put_back(tmp_path):
    path = tmp_path / "captures.json"
    ours = {"sluice_solo_game_mic", "sluice_stream_mic"}
    recs = [Recording(12, "OBS", "obs", "sluice_solo_game_mic"), Recording(30, "Discord", "discord", "alsa_input.x")]
    assert captures.remember(recs, ours, path) == 1
    back = captures.recall(path)
    assert back and back[0]["node"] == "sluice_solo_game_mic" and not path.exists()  # used once
    now = [Recording(12, "OBS", "obs", "alsa_input.x")]  # moved onto the default microphone when Game for OBS went away
    assert captures.plan(back, now, ours) == [(12, "sluice_solo_game_mic")]
    assert captures.lost(back, now) == {12: ("OBS", "sluice_solo_game_mic", "alsa_input.x")}
    assert captures.plan(back, [Recording(12, "OBS", "obs", "sluice_solo_game_mic")], ours) == []


def test_old_notes_are_not_used(tmp_path):
    path = tmp_path / "captures.json"
    captures.remember([Recording(1, "OBS", "obs", "sluice_stream_mic")], {"sluice_stream_mic"}, path)
    assert captures.recall(path, now=time.time() + captures.MAX_AGE + 5) == []


def test_the_engine_puts_obs_back_after_it_starts(tmp_path):
    path = tmp_path / "captures.json"
    captures.remember([Recording(12, "OBS", "obs", "sluice_solo_game_mic")], {"sluice_solo_game_mic"}, path)
    system = MockSystem()
    system.recs = [Recording(12, "OBS", "obs", "alsa_input.usb-Blue_Yeti.analog-stereo")]
    eng = Engine(Mixer.demo(), system, NullIO(realtime=False), NullLinker())
    eng.captures_path = path
    eng.start()
    try:
        eng.check_raw_mic(eng._born + 1.0)
        assert (12, "sluice_solo_game_mic") in system.rec_moves and system.recs[0].source == "sluice_solo_game_mic"
        assert not eng.lost_captures
    finally:
        eng.shutdown()


# ---------------------------------------------------------------- readable text
def test_readable_text_is_never_under_10_px():
    """Every font the console asks for is 10 px or more, except the digital-rain readout (decoration); the faintest grey is
    only used by ui_hud itself (decoration and disabled buttons)."""
    small = []
    for path in sorted(SRC.glob("ui_*.py")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for size in re.findall(r"_font\((\d+(?:\.\d+)?)[,)]", line):
                if float(size) < 10 and "decoration" not in line:
                    small.append(f"{path.name}:{number}: {line.strip()}")
    assert small == []
    faint = [
        f"{p.name}:{n}"
        for p in sorted(SRC.glob("ui_*.py"))
        if p.name != "ui_hud.py"
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        if "hud.FAINT" in line
    ]
    assert faint == []


def test_the_text_size_scales_every_console_font(win, engine, qapp):
    try:
        base = hud.hud_font(20).pixelSize()
        win.set_text_size("larger")
        assert hud.hud_font(20).pixelSize() == round(20 * 1.3) and engine.mixer.text_size == "larger"
        assert win.console.you.health is not None
    finally:
        win.set_text_size("normal")
    assert hud.hud_font(20).pixelSize() == base


# ---------------------------------------------------------------- the welcome screen
def test_the_welcome_screen_asks_three_things(qapp, tmp_path, monkeypatch):
    from sluice import launcher
    from sluice.ui import MainWindow

    monkeypatch.setattr(launcher, "set_autostart", lambda mode: None)
    eng = Engine(Mixer.default(), MockSystem(), NullIO(realtime=False), NullLinker())
    eng.start()
    window = MainWindow(eng, config_file=tmp_path / "config.json")
    try:
        assert window.first_run is not None
        screen = window.first_run
        assert screen.mic_box.count() >= 1 and screen.run_buttons and screen.obs_check.isChecked()
        screen.voice_check.setChecked(False)
        screen.start()
        assert eng.mixer.voice_mic_auto is False and "firstrun" in eng.mixer.hints_seen and window.first_run is None
        window.run_setup_again()
        assert window.first_run is not None
    finally:
        window.shutdown()
        eng.shutdown()
