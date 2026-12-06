# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0's new pieces: the doubled-audio check, the OBS badges and "OBS records" line, the Desktop card, "Mic unplugged",
the "Before Sluice can start" screen, the On Air panel (it stays open, moves, pins, and falls back to the window), the tray
click choice, the audio engine that comes ready-built, and the update notification."""

import time

import pytest

from sluice import doubled, engine_install
from sluice.audio_io import NullIO
from sluice.backend import MockSystem
from sluice.engine import Engine
from sluice.linker import NullLinker
from sluice.model import Mixer, STREAM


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


# ----------------------------------------------------------------------------- the doubled-audio check
def test_recording_broadcast_and_a_channel_it_carries_is_doubled(engine):
    channels = engine.mixer.channels
    game = engine.mixer.channel("game")
    recs = [("OBS", "sluice_stream_mic"), ("OBS", "sluice_solo_game_mic"), ("Discord", "sluice_solo_mic_mic")]
    found = doubled.find(recs, channels, lambda c: True)
    assert found == {"OBS": [game.solo_description]}  # Discord records only Mic: nothing twice
    assert doubled.find(recs, channels, lambda c: c.id != "game") == {}  # Game is not in Broadcast: not doubled
    text = doubled.message("OBS", found["OBS"])
    assert "Sluice: Broadcast" in text and "Sluice: Game" in text and "twice" in text
    assert doubled.short_for("OBS" + doubled.KEY) == "⚠ Audio doubled in OBS"


def test_headphones_desktop_and_the_raw_microphone_count_too(engine):
    channels = engine.mixer.channels
    recs = [("obs", "sluice_stream_mic"), ("obs", "alsa_output.headphones"), ("obs", "sluice_desktop"), ("obs", "yeti")]
    found = doubled.find(recs, channels, lambda c: True, lambda c: "yeti" if c.devices else "", "alsa_output.headphones")
    assert set(found["obs"]) == {"your headphones", "Sluice: Desktop", "your microphone (Mic)"}
    assert doubled.friendly("obs") == "OBS" and doubled.friendly("WEBRTC VoiceEngine") == "Discord"


def test_the_engine_shows_it_after_a_moment_and_forgets_it_after_a_minute(engine):
    engine.system.recordings = lambda: [("OBS", "sluice_stream_mic"), ("OBS", "sluice_solo_game_mic")]
    engine.check_raw_mic(100.0)
    assert engine.raw_mic == {}  # not at once: OBS connects its sources one at a time
    assert engine.recorded["sluice_solo_game_mic"] == ["OBS"]
    engine.check_raw_mic(100.0 + doubled.SECONDS + 0.1)
    assert list(engine.raw_mic) == ["OBS" + doubled.KEY]
    engine.system.recordings = lambda: [("OBS", "sluice_stream_mic")]
    engine.check_raw_mic(110.0)
    assert engine.raw_mic == {}  # gone at once
    engine.dismiss_raw_mic("OBS" + doubled.KEY)
    assert "doubled:OBS" + doubled.KEY in engine.mixer.hints_seen


def test_a_muted_broadcast_doubles_nothing(engine):
    engine.set_master_mute(STREAM, True)
    engine.system.recordings = lambda: [("OBS", "sluice_stream_mic"), ("OBS", "sluice_solo_game_mic")]
    engine.check_raw_mic(100.0)
    engine.check_raw_mic(200.0)
    assert engine.raw_mic == {}


# ----------------------------------------------------------------------------- the window
def test_obs_badges_the_records_line_and_the_warning_in_the_top_bar(win, engine, qapp):
    engine.recorded = {"sluice_stream_mic": ["OBS"], "sluice_solo_game_mic": ["OBS"]}
    engine.raw_mic = {"OBS" + doubled.KEY: "OBS records Sluice: Broadcast and also Sluice: Game"}
    win._update_raw_mic()
    qapp.processEvents()
    cards = {card.channel.id: card for card in win.console.cards}
    assert cards["game"].obs_badge.isVisibleTo(win) and not cards["chat"].obs_badge.isVisibleTo(win)
    assert "OBS records Sluice: Game for OBS" in cards["game"].obs_badge.toolTip()  # (beta.3: "for OBS")
    # 0.15.0-beta.6: the line is in the Audio health panel, and the warning is the "needs a look" button's count
    assert win.console.you.health.obs_line.text() == "OBS records: Broadcast, Game"
    assert win.needs_button.isVisibleTo(win) and "1 needs a look" in win.needs_button.text()
    assert "doubled in OBS" in win.needs_button.toolTip()
    engine.recorded, engine.raw_mic = {}, {}
    win._update_raw_mic()
    assert win.console.you.health.obs_line.text() == "Nothing records Sluice right now"
    assert "All good" in win.needs_button.text() and not cards["game"].obs_badge.isVisibleTo(win)


def test_the_desktop_card_lists_the_apps_on_no_channel_and_cannot_be_deleted_or_renamed(win, engine):
    card = next(c for c in win.console.cards if c.channel.id == "desktop")
    names = card._app_names()
    assert "Firefox" in names or "firefox" in [n.lower() for n in names]  # the demo's firefox is on no channel
    strip = next(s for s in win.strips if s.channel.id == "desktop")
    texts = [a.text() for a in strip.menu.actions()]
    assert "Rename…" not in texts and "Delete channel" not in texts


def test_the_app_making_sound_comes_first_on_its_card(win, engine):
    music = engine.mixer.channel("music")
    music.apps[:] = ["vlc", "spotify"]
    engine.streams = [s for s in engine.streams if s.key == "spotify"]
    card = next(c for c in win.console.cards if c.channel.id == "music")
    assert [n.lower() for n in card._app_names()][0] == "spotify"


def test_a_card_lights_up_while_it_makes_sound_and_stays_where_it_is(win, engine):
    card = next(c for c in win.console.cards if c.channel.id == "music")
    index = win.console.cards.index(card)
    card.push({"ch:music:monitor": 0.5})
    # 0.15.0-beta.10: lit in the channel's colour at half strength (at full strength Browser's orange was Broadcast's and
    # Music's yellow close to a warning's)
    from sluice import ui_hud
    from sluice.ui_console import _dimmed

    assert card.edge == _dimmed(card._tint()) != ui_hud.EDGE
    card._sound_at = time.monotonic() - 5
    card.push({})
    assert card.edge != card._tint()
    assert win.console.cards.index(card) == index


def test_an_unplugged_microphone_is_said(win, engine):
    mic = engine.mixer.channel("mic")
    mic.devices[:] = ["alsa_input.gone"]
    engine.io.demo = False
    win.console.you.sync()
    assert win.console.you.mic_title.text() == "UNPLUGGED"  # (0.15.0-beta.4: shorter, it was cut off in a small window)
    assert "Sluice: Mic stays" in win.console.you.mic_sub.text()


def test_before_sluice_can_start_shows_what_is_missing_and_the_demo_link(win, qapp, monkeypatch):
    from sluice import setup_check

    part = next(p for p in setup_check.PARTS if p.key == "pipewire")
    result = setup_check.Result(part, False, "not running", "sudo pacman -S --needed pipewire")
    win.show_before_start([result, "something odd"])
    qapp.processEvents()
    screen = win.before_start
    assert screen.isVisibleTo(win) and not win.content.isVisibleTo(win)
    assert screen.commands == ["sudo pacman -S --needed pipewire"]
    screen.copy_buttons[0].click()
    from PySide6.QtGui import QGuiApplication

    assert QGuiApplication.clipboard().text() == "sudo pacman -S --needed pipewire"
    restarted = []
    monkeypatch.setattr(win, "check_again_before_start", lambda: restarted.append(True))
    screen.again.click()
    assert restarted == [True]
    win.leave_before_start()  # "Try the demo"
    assert win.before_start is None and win.content.isVisibleTo(win) and win.live_chip.text() == "Demo mode"


def test_the_whats_new_highlights_show_once_coming_from_014():
    from sluice import whatsnew

    assert whatsnew.what_to_show(True, "0.14.0-beta.5", "0.15.0-beta.1") == whatsnew.HIGHLIGHTS_015
    assert whatsnew.what_to_show(True, "0.15.0-beta.1", "0.15.0-beta.1") == ""
    assert whatsnew.what_to_show(False, "", "0.15.0-beta.1") == ""  # a new install


def test_the_settings_streaming_page_lists_what_obs_can_record(win, engine, qapp):
    # (0.15.0-beta.4: the devices are listed in the OBS card's "a source per channel" checklist, with a tick for each OBS
    # records and a Copy name button for the rest)
    from sluice.backend import Recording

    engine.system.recs = [Recording(11, "OBS", "obs", "sluice_solo_game_mic")]
    engine.check_raw_mic(100.0)
    win.open_settings("Streaming")
    qapp.processEvents()
    card = win.settings_window.apps_page.cards["obs"]
    assert card.mode == "per"
    lines = {c.text: c for c in card.checks}
    assert lines["Sluice: Game for OBS"].ok is True
    assert lines["Sluice: Music for OBS"].ok is None and lines["Sluice: Music for OBS"].button[0] == "Copy name"
    assert "Sluice: Desktop" not in lines
    win.settings_window.close()


# ----------------------------------------------------------------------------- the On Air panel and the tray
def test_the_panel_does_not_close_itself_as_it_opens(win, qapp, monkeypatch):
    from PySide6.QtCore import QEvent

    from sluice.ui_popover import TrayPopover

    panel = TrayPopover(win)
    panel._wayland = True
    panel.show_near(None)
    qapp.processEvents()
    panel.changeEvent(QEvent(QEvent.Type.ActivationChange))  # KDE takes the focus away as it shows it
    assert panel.isVisible()  # 0.14.0-beta.5 hid itself here, so the tray click seemed to do nothing
    panel.was_active = True
    panel.shown_at = time.monotonic() - 2
    monkeypatch.setattr(panel, "isActiveWindow", lambda: False)
    panel.changeEvent(QEvent(QEvent.Type.ActivationChange))
    assert not panel.isVisible()  # a real click elsewhere closes it
    panel.show_near(None)
    panel.pin.click()
    assert win.engine.mixer.panel_pinned
    panel.was_active, panel.shown_at = True, time.monotonic() - 2
    panel.changeEvent(QEvent(QEvent.Type.ActivationChange))
    assert panel.isVisible()  # pinned: stays
    panel.back.click()
    assert not panel.isVisible()


def test_a_panel_that_cannot_stay_open_falls_back_to_the_window(win, qapp, monkeypatch):
    from sluice.ui_popover import TrayPopover

    panel = TrayPopover(win)
    fronted = []
    monkeypatch.setattr(win, "bring_to_front", lambda: fronted.append(True))
    panel.show_near(None)
    panel._closed_on_purpose = False
    from PySide6.QtWidgets import QWidget

    QWidget.hide(panel)  # closed by the desktop, not by Sluice
    panel.hidden_at = panel.shown_at + 0.1
    panel._check_still_open()
    assert panel.failed and fronted == [True]


def test_the_panel_opens_where_it_was_left(win, qapp):
    from PySide6.QtGui import QGuiApplication

    from sluice.ui_popover import TrayPopover

    panel = TrayPopover(win)
    panel.show_near(None)
    panel.move(40, 50)
    panel.remember_place()
    panel.hide()
    screen = QGuiApplication.primaryScreen()
    assert win.engine.mixer.panel_places[screen.name()] == [40, 50]
    again = TrayPopover(win)
    assert again.saved_place(screen) == (40, 50)


def test_a_tray_click_opens_what_settings_say_and_a_double_click_the_other(win, monkeypatch):
    from PySide6.QtWidgets import QSystemTrayIcon

    opened = []
    monkeypatch.setattr(win, "toggle_on_air_panel", lambda: opened.append("panel"))
    monkeypatch.setattr(win, "bring_to_front", lambda: opened.append("window"))
    monkeypatch.setattr(win, "isActiveWindow", lambda: False)
    # 0.15.0-beta.3: the window is the default (a beta report: a click "does not open the main window at all")
    assert win.engine.mixer.tray_click == "window"
    win._on_tray_activated(QSystemTrayIcon.ActivationReason.Trigger)
    win._on_tray_activated(QSystemTrayIcon.ActivationReason.DoubleClick)
    win.tray_click_actions["panel"].trigger()
    assert win.engine.mixer.tray_click == "panel"
    win._on_tray_activated(QSystemTrayIcon.ActivationReason.Trigger)
    win._on_tray_activated(QSystemTrayIcon.ActivationReason.DoubleClick)
    assert opened == ["window", "panel", "panel", "window"]


def test_the_tray_settings_are_saved():
    mixer = Mixer.demo()
    mixer.tray_click, mixer.panel_pinned, mixer.panel_places = "panel", True, {"DP-1": [10, 20]}
    mixer.update_notify, mixer.notified_version, mixer.minimize_to_tray = False, "0.15.0", True
    again = Mixer.from_dict(mixer.to_dict())
    assert (again.tray_click, again.panel_pinned, again.panel_places) == ("panel", True, {"DP-1": [10, 20]})
    assert (again.update_notify, again.notified_version, again.minimize_to_tray) == (False, "0.15.0", True)
    junk = mixer.to_dict()
    junk.update(tray_click_v2="sideways", panel_pinned="yes", panel_places={"x": "nope"}, minimize_to_tray="yes")
    bad = Mixer.from_dict(junk)
    assert (bad.tray_click, bad.panel_pinned, bad.panel_places, bad.minimize_to_tray) == ("window", False, {}, False)


def test_the_old_tray_click_key_from_beta_1_and_2_is_not_kept():
    """beta.1 and beta.2 always wrote "tray_click": "panel" (the old default): beta.3 starts everyone on the window."""
    data = Mixer.demo().to_dict()
    data.pop("tray_click_v2")
    data["tray_click"] = "panel"
    assert Mixer.from_dict(data).tray_click == "window"


# ----------------------------------------------------------------------------- updates
def test_a_new_version_is_told_once_and_never_while_obs_records(win, engine, monkeypatch):
    from sluice import update_check

    sent = []
    monkeypatch.setattr("subprocess.Popen", lambda args, **k: sent.append(args))
    monkeypatch.setattr("shutil.which", lambda name: "/usr/bin/" + name)
    result = update_check.UpdateResult(status="available", current="0.15.0-beta.1", latest="0.15.0-beta.2", notes="", page="")
    engine.recorded = {"sluice_stream_mic": ["OBS"]}
    win._daily_result(result)
    assert sent == [] and win.update_pill.isVisibleTo(win)  # held back while OBS records
    engine.recorded = {}
    win._maybe_notify_update()
    assert len(sent) == 1 and "0.15.0-beta.2" in sent[0][-1]
    win._daily_result(result)
    assert len(sent) == 1  # once per version


# ----------------------------------------------------------------------------- the engine that comes ready-built
class Old:
    VERSION = "0.12.0"


class New:
    VERSION = engine_install.ENGINE_VERSION  # (0.15.0-beta.13: the engine is 0.16.0; the test follows the number)
    PwEngine = object


def test_the_engine_state_and_the_wheel_for_this_computer(tmp_path):
    assert engine_install.state(lambda: New) == "ok"
    assert engine_install.state(lambda: Old) == "old"
    assert engine_install.state(lambda: (_ for _ in ()).throw(ImportError("nope"))).startswith("missing")
    (tmp_path / f"sluice_dsp-{engine_install.ENGINE_VERSION}-cp310-abi3-manylinux_2_35_x86_64.whl").write_text("")
    (tmp_path / "sluice_dsp-0.14.0-cp310-abi3-manylinux_2_35_x86_64.whl").write_text("")
    assert engine_install.bundled_wheel(tmp_path, "x86_64").name.startswith(f"sluice_dsp-{engine_install.ENGINE_VERSION}")
    assert engine_install.bundled_wheel(tmp_path, "aarch64") is None


def test_installing_prefers_the_wheel_and_explains_when_nothing_fits(tmp_path):
    (tmp_path / "engine").mkdir()
    wheel = tmp_path / "engine" / f"sluice_dsp-{engine_install.ENGINE_VERSION}-cp310-abi3-linux_{engine_install.machine()}.whl"
    wheel.write_text("")
    ran = []

    class Done:
        returncode, stdout, stderr = 0, "", ""

    assert engine_install.install("python", tmp_path, run=lambda c, **k: (ran.append(c), Done())[1]) == ""
    assert ran[0][-1] == str(wheel) and "--no-index" in ran[0]
    wheel.unlink()
    problem = engine_install.install("python", tmp_path, which=lambda n: None)
    assert "no engine" in problem
    (tmp_path / "rust" / "sluice_dsp").mkdir(parents=True)
    assert "Rust (cargo)" in engine_install.install("python", tmp_path, which=lambda n: None)
    assert engine_install.install("python", tmp_path, which=lambda n: "/usr/bin/cargo", build=lambda root: "") == ""


def test_going_back_a_version_puts_its_engine_back(tmp_path, monkeypatch):
    site = tmp_path / "site-packages" / "sluice_dsp"
    site.mkdir(parents=True)
    (site / "sluice_dsp.abi3.so").write_text("the 0.14 engine")
    previous = tmp_path / ".previous"
    previous.mkdir()
    monkeypatch.setattr(engine_install, "_installed_location", lambda: site)
    assert engine_install.save_current(previous) == str(site)
    (site / "sluice_dsp.abi3.so").write_text("the 0.15 engine")  # the update puts its own in
    assert engine_install.restore_saved(previous) == str(site)
    assert (site / "sluice_dsp.abi3.so").read_text() == "the 0.14 engine"
    assert engine_install.restore_saved(tmp_path / "nothing") == ""
    assert engine_install.save_current(tmp_path / "no-previous") == ""  # not after an in-app update: nothing kept


def test_the_settings_from_before_015_are_kept_once(tmp_path):
    from sluice.model import backup_before, list_backups

    config = tmp_path / "config.json"
    config.write_text('{"version": 2, "channels": []}')
    first = backup_before(config, "0.15")
    assert first is not None and first.name.endswith("-before-0.15.json") and first.read_text() == config.read_text()
    assert backup_before(config, "0.15") is None  # once
    assert list_backups(config) == [first]
    assert backup_before(tmp_path / "missing.json", "0.15") is None


def test_with_no_desktop_to_show_the_window_on_sluice_says_so_and_stops(monkeypatch, capsys):
    from PySide6.QtWidgets import QApplication

    from sluice.__main__ import main

    if QApplication.instance() is not None:
        pytest.skip("a Qt application already exists in this test run")
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "QT_QPA_PLATFORM"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr("shutil.which", lambda name: None)
    assert main(["--demo"]) == 1
    assert "could not open its window" in capsys.readouterr().err
