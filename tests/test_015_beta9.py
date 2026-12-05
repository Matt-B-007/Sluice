# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.9: a second look, Clean, that can be glass (a strength, a quiet background under frosted panels), chosen in
Settings › Appearance and on the welcome screen and shown at once; a muted Listen is calm in every look (only a mute that leaves
the stream is red); no channel colour near that red; the Headphones and Stream column ends below Stream; OBS's own sound
(its audio monitoring) gets a channel that is muted in Broadcast, a fix in Needs a look when it is not, and a "Hear OBS's music
and sounds" part on its card."""

import colorsys
import json

import pytest

from sluice import app_setup, looks, report
from sluice.audio_io import NullIO
from sluice.backend import MockSystem, Recording, Stream
from sluice.engine import Engine
from sluice.linker import NullLinker
from sluice.model import CHANNEL_COLORS, MONITOR, RETIRED_COLORS, STREAM, Mixer


def _window(qapp, tmp_path, mixer=None, size=(1680, 960)):
    from sluice.ui import MainWindow

    system = MockSystem()
    system.add_demo_streams()
    engine = Engine(mixer or Mixer.demo(), system, NullIO(realtime=False), NullLinker())
    engine.start()
    engine.apply_rules(1.0)
    window = MainWindow(engine, config_file=tmp_path / "config.json")
    window.resize(*size)
    window.show()
    _settle(qapp)
    return window


def _settle(qapp, times=6):
    for _ in range(times):
        qapp.processEvents()


@pytest.fixture
def win(qapp, tmp_path):
    window = _window(qapp, tmp_path)
    yield window
    window.shutdown()
    window.engine.shutdown()


def _hsv(color: str) -> tuple:
    r, g, b = (int(color[i : i + 2], 16) / 255.0 for i in (1, 3, 5))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    return h * 360.0, s, v


def _luminance(rgb) -> float:
    def part(c: float) -> float:
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    return 0.2126 * part(r) + 0.7152 * part(g) + 0.0722 * part(b)


def _contrast(a, b) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# ------------------------------------------------------------------------------------------------------- the looks, without Qt
def test_the_looks_module_checks_what_it_is_given():
    assert looks.valid_look("clean") == "clean" and looks.valid_look("tile") == "console" and looks.valid_look(None) == "console"
    assert looks.valid_glass(0.4) == 0.4 and looks.valid_glass(7) == 1.0 and looks.valid_glass(-1) == 0.0
    assert looks.valid_glass("x") == 0.0 and looks.valid_glass(float("nan")) == 0.0 and looks.valid_glass(None) == 0.0
    assert looks.valid_wallpaper("midnight") == "midnight" and looks.valid_wallpaper("lava") == "aurora"
    assert set(looks.PALETTES["console"]) == set(looks.PALETTES["clean"])  # every colour the drawing kit has, in both
    before = looks.stamp()
    looks.set_look("clean", 0.5)
    assert looks.clean() and looks.glass() == 0.5 and looks.stamp() > before
    same = looks.stamp()
    looks.set_look("clean", 0.5)
    assert looks.stamp() == same  # (nothing changed: nothing is drawn again)
    looks.set_look("console")
    assert looks.glass() == 0.0  # glass belongs to the Clean look


def test_capitals_become_a_sentence_and_names_are_left_alone():
    cases = {
        "LIVE ON STREAM": "Live on stream",
        "// THE MIX": "The mix",
        "SLUICE'S AUDIO WORK": "Sluice's audio work",
        "10 MIN AGO": "10 min ago",
        "NEEDS A LOOK": "Needs a look",
        "0.0 DB": "0.0 dB",
        "48 KHZ": "48 kHz",
        "11 MS": "11 ms",
        "FX 7": "FX 7",
        "● LEVEL OK": "● Level OK",
        "OFF": "Off",
        "Game (Proton)": "Game (Proton)",  # not all capitals: as it is written
        "100%": "100%",
        "OBS": "OBS",
    }
    for text, wanted in cases.items():
        assert looks.sentence(text) == wanted, text
    assert looks.sentence(None) is None


def test_the_backgrounds_are_quiet_and_use_no_colour_that_means_something():
    """The first glass mock-up had orange, magenta and bright blue fields: Audio health looked like a warning and one card was
    brighter than its neighbour. Sluice's own backgrounds are dark, and teal to violet (or grey)."""
    for key, (_name, top, mid, bottom, fields) in looks.WALLPAPERS.items():
        for color in (top, mid, bottom, *[f[3] for f in fields]):
            hue, saturation, value = _hsv(color)
            assert value <= 0.42, (key, color, "dark")
            assert saturation < 0.2 or 170 <= hue <= 285, (key, color, "no red, orange, yellow or green")
        assert all(f[2] >= 0.5 for f in fields), (key, "big slow fields, so every card sits on about the same shade")
    assert looks.DEFAULT_WALLPAPER == "aurora" and looks.PICTURE in looks.WALLPAPER_KEYS


def test_white_text_reads_on_the_clearest_glass():
    """At full strength the tint behind the words is at its lightest: white still has 4.5:1 or better on every background."""
    alpha = looks.tint_alpha(1.0) / 255.0
    assert looks.tint_alpha(0.0) > looks.tint_alpha(0.5) > looks.tint_alpha(1.0) >= 70
    assert looks.wallpaper_opacity(0.0) == 0.0 and looks.wallpaper_opacity(1.0) == 1.0
    for key, (_name, top, mid, bottom, fields) in looks.WALLPAPERS.items():
        for color in (top, mid, bottom, *[f[3] for f in fields]):
            under = [int(color[i : i + 2], 16) for i in (1, 3, 5)]
            tinted = [u * (1 - alpha) + t * alpha for u, t in zip(under, (24, 26, 34))]
            sheen = [c + (255 - c) * 34 / 255.0 for c in tinted]  # (the brightest part of a panel's sheen)
            assert _contrast((255, 255, 255), sheen) >= 4.5, (key, color)


def test_the_look_is_saved_and_old_settings_keep_the_console(tmp_path):
    mixer = Mixer.demo()
    assert (mixer.look, mixer.glass, mixer.wallpaper, mixer.wallpaper_picture) == ("console", 0.0, "aurora", "")
    mixer.look, mixer.glass, mixer.wallpaper, mixer.wallpaper_picture = "clean", 0.6, "midnight", "/home/me/sea.jpg"
    path = tmp_path / "config.json"
    mixer.save(path)
    again = Mixer.load(path)
    assert (again.look, again.glass, again.wallpaper, again.wallpaper_picture) == ("clean", 0.6, "midnight", "/home/me/sea.jpg")
    data = json.loads(path.read_text())
    for key in ("look", "glass", "wallpaper", "wallpaper_picture"):
        del data[key]
    path.write_text(json.dumps(data))
    old = Mixer.load(path)
    assert (old.look, old.glass, old.wallpaper) == ("console", 0.0, "aurora")  # settings from before: the look they had
    data.update(look="tile", glass="lots", wallpaper=7, wallpaper_picture=["x"])
    path.write_text(json.dumps(data))
    odd = Mixer.load(path)
    assert (odd.look, odd.glass, odd.wallpaper, odd.wallpaper_picture) == ("console", 0.0, "aurora", "")


# --------------------------------------------------------------------------------------------------------- Chat's colour
def test_no_channel_colour_is_near_the_red_of_a_mute(tmp_path):
    """Chat's card was outlined in #ff6b9a, a pink-red: beside Desktop (also muted in Broadcast, with a plain outline) it looked
    like an alarm. No colour a new channel gets is in the reds now, and a channel saved with the old one gets the new one."""
    for color in CHANNEL_COLORS:
        hue, saturation, _value = _hsv(color)
        assert saturation < 0.3 or 25 <= hue <= 320, color
    assert "#ff6b9a" not in CHANNEL_COLORS and RETIRED_COLORS["#ff6b9a"] in CHANNEL_COLORS
    mixer = Mixer.demo()
    assert mixer.channel("chat").color == RETIRED_COLORS["#ff6b9a"]
    path = tmp_path / "config.json"
    mixer.save(path)
    data = json.loads(path.read_text())
    for channel in data["channels"]:
        if channel["id"] == "chat":
            channel["color"] = "#FF6B9A"
        if channel["id"] == "game":
            channel["color"] = "#123456"  # (a colour of the person's own is kept)
    path.write_text(json.dumps(data))
    loaded = Mixer.load(path)
    assert loaded.channel("chat").color == RETIRED_COLORS["#ff6b9a"] and loaded.channel("game").color == "#123456"


# ------------------------------------------------------------------------------------------------------ the Console look
def test_the_output_column_ends_below_stream(win, qapp):
    """At 1680x960 the column reached the bottom of the window, with an empty box about 100 px high under Stream."""
    console = win.console
    master = console.master
    viewport = console.master_scroll.viewport()
    assert master.height() == master.sizeHint().height()
    blocks = [master.blocks[m.id] for m in win.engine.mixer.mixes]
    last = blocks[-1].geometry()
    assert master.height() - last.bottom() <= 16  # (its own margin: nothing empty under the last block)
    assert master.height() < viewport.height() - 40  # there is room under it, and the column does not fill it
    win.resize(1000, 680)
    _settle(qapp, 10)
    assert console.master_scroll.verticalScrollBar().maximum() == 0  # (beta.7's fit still holds: nothing to scroll)


def test_a_muted_listen_is_calm_and_only_a_stream_mute_is_red(win, qapp):
    """The Mic card's muted Listen was a solid blue "MUTED": it looked switched on. It is dark with blue words now (in both
    looks); a muted Broadcast is still solid red."""
    from PySide6.QtGui import QColor

    from sluice import ui_hud as hud

    card = next(c for c in win.console.cards if c.channel.id == "game")
    listen, cast = card.mutes[MONITOR], card.mutes[STREAM]
    assert listen.calm and not cast.calm
    assert win.console.master.mutes[MONITOR].calm and not win.console.master.mutes[STREAM].calm
    win.engine.set_mute("game", MONITOR, True)
    win.engine.set_mute("game", STREAM, True)
    win.console.sync()
    _settle(qapp)
    assert listen.isChecked() and cast.isChecked() and cast.tone == "danger" and listen.tone == "listen"

    def share(button, color: str) -> float:
        image = button.grab().toImage()
        wanted = QColor(color)
        hits = total = 0
        for x in range(4, image.width() - 4, 3):
            for y in range(4, image.height() - 4, 3):
                pixel = image.pixelColor(x, y)
                total += 1
                hits += (
                    abs(pixel.red() - wanted.red()) + abs(pixel.green() - wanted.green()) + abs(pixel.blue() - wanted.blue()) < 40
                )
        return hits / total

    def red(button) -> float:
        """How much of the button is red (a round one is a circle in a square: about three quarters at most)."""
        image = button.grab().toImage()
        pixels = [image.pixelColor(x, y) for x in range(2, image.width() - 2, 2) for y in range(2, image.height() - 2, 2)]
        return sum(p.red() > 200 and p.green() < 150 and p.blue() < 150 for p in pixels) / len(pixels)

    # 0.15.0-beta.10: beta.9's dark button with blue words differed from "MUTE" by one letter. A muted Listen is filled in
    # blue now (with a line through its icon, as a muted Broadcast has): filled means muted, blue for you, red for the stream.
    def blue(button) -> float:
        image = button.grab().toImage()
        pixels = [image.pixelColor(x, y) for x in range(2, image.width() - 2, 2) for y in range(2, image.height() - 2, 2)]
        return sum(p.blue() > 140 and p.blue() > p.red() + 50 for p in pixels) / len(pixels)

    assert share(listen, hud.PANEL) < 0.2 and blue(listen) > 0.6 and red(listen) == 0.0  # filled, in blue: no alarm
    assert listen.slash and cast.slash
    assert red(cast) > 0.6  # filled with the red of a mute that leaves the stream
    win.set_look("clean")
    _settle(qapp)
    card = next(c for c in win.console.cards if c.channel.id == "game")
    assert blue(card.mutes[MONITOR]) > 0.5 and red(card.mutes[MONITOR]) == 0.0  # (a filled blue circle in the Clean look)
    assert red(card.mutes[STREAM]) > 0.5


# -------------------------------------------------------------------------------------------------------- the Clean look
def _places(window):
    you = window.console.you
    return {
        "mic panel": you.mic_panel.geometry().getRect(),
        "voice chain": you.chain_panel.geometry().getRect(),
        "audio health": you.health.geometry().getRect(),
        "show switch": window.layout_frame.geometry().getRect(),
        "needs button": window.needs_button.geometry().getRect(),
        "cards": window.console.scroll.geometry().getRect(),
    }


def test_the_clean_look_is_shown_at_once_and_goes_back(win, qapp):
    from sluice import ui_hud as hud

    assert not hud.CLEAN and win.app_name.text() == "SLUICE" and win.show_label.text() == "SHOW"
    console_blue = hud.LISTEN
    old_card = win.console.cards[0]
    win.set_look("clean")
    _settle(qapp)
    assert hud.CLEAN and looks.clean() and win.engine.mixer.look == "clean"
    assert hud.LISTEN == looks.PALETTES["clean"]["LISTEN"] != console_blue
    assert win.app_name.text() == "Sluice" and win.show_label.text() == "Show"
    card = win.console.cards[0]
    assert card is not old_card  # built again, in the new look's colours and type
    assert card.name.text() == card.channel.label  # as written, not in capitals
    for mute in card.mutes.values():
        assert mute.round and mute.width() == mute.height() == 40
        assert mute.accessibleName() and mute.toolTip()  # (an icon alone: its name and tip say what it is)
    assert win.console.you.mic_title.text() in ("Live on stream", "Not on stream")
    assert all(not b.text().isupper() or len(b.text()) <= 3 for b in [win.console.master.mutes[MONITOR]])
    assert json.loads(win.config_file.read_text())["look"] == "clean"  # saved
    assert win.look_actions["clean"].isEnabled()
    win._refresh_view_menu()
    assert win.look_actions["clean"].isChecked() and not win.look_actions["console"].isChecked()
    win.set_look("console")
    _settle(qapp)
    assert not hud.CLEAN and hud.LISTEN == console_blue and win.app_name.text() == "SLUICE" and win.show_label.text() == "SHOW"
    card = win.console.cards[0]
    assert not any(m.round for m in card.mutes.values()) and card.name.text() == card.channel.label.upper()
    assert win.console.you.mic_title.text() in ("LIVE ON STREAM", "NOT ON STREAM")


def test_the_clean_look_fits_the_smallest_window_and_nothing_moves_on_mute(qapp, tmp_path):
    mixer = Mixer.demo()
    mixer.look, mixer.glass = "clean", 0.6
    window = _window(qapp, tmp_path, mixer, size=(1000, 680))
    try:
        assert window.width() == 1000 and window.height() == 680
        assert window.top_bar.minimumSizeHint().width() <= window.top_bar.width()
        assert window.console.master_scroll.verticalScrollBar().maximum() == 0
        window.resize(1680, 960)
        _settle(qapp, 10)
        before = _places(window)
        window.toggle_mic_mute()
        window.engine.set_master_mute(STREAM, True)
        window.console.sync()
        window.update_needs()
        _settle(qapp, 10)
        assert _places(window) == before
        for size in ("larger", "normal"):  # (the text size builds the console again: still Clean)
            window.set_text_size(size)
            _settle(qapp)
            assert window.console.cards[0].mutes[MONITOR].round
    finally:
        window.shutdown()
        window.engine.shutdown()


def test_glass_shows_a_background_and_strength_zero_is_solid(win, qapp):
    from PySide6.QtGui import QColor

    from sluice import ui_hud as hud

    win.set_look("clean")
    _settle(qapp)
    floor = QColor(looks.CLEAN_FLOOR)
    gap = (12, win.height() // 2)  # the window's margin, left of the cards: nothing but the floor

    def pixel():
        return win.grab().toImage().pixelColor(*gap)

    def panel_pixel():
        card = win.console.cards[0]
        return card.grab().toImage().pixelColor(card.width() // 2, card.height() - 6)

    assert pixel() == floor and not hud.on_glass(win.console.cards[0])
    solid = panel_pixel()
    assert solid == QColor(looks.CLEAN_PANEL)
    win.set_glass(0.6)
    _settle(qapp)
    assert win.engine.mixer.glass == 0.6 and looks.glass() == 0.6 and hud.on_glass(win.console.cards[0])
    assert pixel() != floor and panel_pixel() != solid
    aurora = pixel()
    win.set_wallpaper("graphite")
    _settle(qapp)
    assert win.engine.mixer.wallpaper == "graphite" and pixel() != aurora
    saved = json.loads(win.config_file.read_text())
    assert (saved["glass"], saved["wallpaper"]) == (0.6, "graphite")
    win.set_glass(0.0)
    _settle(qapp)
    assert pixel() == floor and panel_pixel() == solid  # strength 0: exactly the solid Clean look
    win.set_glass(0.8)
    win.set_look("console")
    _settle(qapp)
    assert looks.glass() == 0.0 and not hud.on_glass(win.console.cards[0])  # no glass in the Console look
    assert win.engine.mixer.glass == 0.8  # (kept for when Clean is chosen again)


def test_a_dialogs_panels_are_solid_whatever_the_strength(win, qapp):
    from sluice import ui_hud as hud

    win.set_look("clean")
    win.set_glass(1.0)
    win.show_needs()
    _settle(qapp)
    panels = win.needs_panel.findChildren(hud.Panel)
    assert panels and not any(hud.on_glass(p) for p in panels)
    win.needs_panel.grab()  # (painted without the main window's background behind it)
    win.needs_panel.close()


def test_your_own_picture_is_darkened_and_a_bad_file_falls_back(win, qapp, tmp_path):
    from PySide6.QtGui import QColor, QImage

    from sluice import ui_hud as hud

    picture = tmp_path / "bright.png"
    image = QImage(640, 360, QImage.Format.Format_RGB32)
    image.fill(QColor("#ff2010"))  # (bright red: the colour of a mute)
    image.save(str(picture))
    win.set_look("clean")
    win.set_glass(1.0)
    win.set_wallpaper(looks.PICTURE, str(picture))
    _settle(qapp)
    assert win.engine.mixer.wallpaper == "picture" and win.engine.mixer.wallpaper_picture == str(picture)
    source = hud._wallpaper_source().toImage()
    color = source.pixelColor(source.width() // 2, source.height() // 2)
    hue, saturation, value = _hsv(color.name())
    assert value < 0.45 and _contrast((255, 255, 255), (color.red(), color.green(), color.blue())) >= 4.5
    assert QImage(str(picture)).pixelColor(5, 5) == QColor("#ff2010")  # the file itself is not changed
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"not a picture")
    win.set_wallpaper(looks.PICTURE, str(broken))
    _settle(qapp)
    win.grab()  # (no error: Aurora is drawn in its place)
    aurora = hud._wallpaper_source().toImage().pixelColor(10, 10)
    looks.set_look(wallpaper="aurora")
    assert hud._wallpaper_source().toImage().pixelColor(10, 10) == aurora


def test_my_own_picture_asks_for_one_only_when_there_is_none(win, qapp, tmp_path, monkeypatch):
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QFileDialog

    asked = []
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (asked.append(1), ("", ""))[1])
    win.set_look("clean")
    win.use_wallpaper_picture()
    assert asked == [1] and win.engine.mixer.wallpaper == "aurora"  # cancelled: the background there was
    picture = tmp_path / "sea.png"
    image = QImage(64, 64, QImage.Format.Format_RGB32)
    image.fill(QColor("#205080"))
    image.save(str(picture))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (asked.append(2), (str(picture), ""))[1])
    win.wallpaper_actions["picture"].trigger()
    assert asked == [1, 2] and win.engine.mixer.wallpaper == "picture"
    win.set_wallpaper("midnight")
    win.wallpaper_actions["picture"].trigger()
    assert asked == [1, 2] and win.engine.mixer.wallpaper == "picture"  # the picture chosen before: no question
    text = tmp_path / "notes.txt"
    text.write_text("hello")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(text), ""))
    win.choose_wallpaper_picture()
    assert win.engine.mixer.wallpaper_picture == str(picture)  # not a picture: nothing changes
    assert not win.choose_picture_action.isCheckable() and win.choose_picture_action.text().endswith("…")


def test_settings_has_the_look_the_glass_and_the_background(win, qapp):
    win.open_settings("Appearance")
    _settle(qapp, 10)
    settings = win.settings_window
    assert not settings.glass_slider.isEnabled()  # Console: glass is for the Clean look
    assert settings.appearance.readout_area.isVisibleTo(settings) and not settings.readout_clean_note.isVisibleTo(settings)
    win.look_actions["clean"].trigger()
    _settle(qapp, 10)
    assert win.engine.mixer.look == "clean" and settings.isVisible()  # (Settings stays open when the look changes)
    assert settings.glass_slider.isEnabled() and settings.glass_slider.value() == 0
    assert not settings.appearance.readout_area.isVisibleTo(settings) and settings.readout_clean_note.isVisibleTo(settings)
    settings.glass_slider.setValue(70)
    _settle(qapp)
    assert win.engine.mixer.glass == 0.7 and settings.glass_value.text() == "70%"
    assert json.loads(win.config_file.read_text())["glass"] == 0.7
    win.wallpaper_actions["midnight"].trigger()
    _settle(qapp)
    assert win.engine.mixer.wallpaper == "midnight"
    settings.close()


def test_the_welcome_screen_asks_how_sluice_should_look(qapp, tmp_path):
    mixer = Mixer.demo()
    mixer.hints_seen = [h for h in mixer.hints_seen if h != "firstrun"]
    window = _window(qapp, tmp_path, mixer)
    try:
        first = window.first_run
        assert first is not None and first.isVisible()
        assert set(first.look_buttons) == {"console", "clean", "glass"} and first.look_buttons["console"].isChecked()
        first.look_buttons["glass"].click()
        _settle(qapp, 10)
        assert (mixer.look, mixer.glass) == ("clean", looks.WELCOME_GLASS)
        assert window.first_run is first and first.isVisible()  # (the welcome screen stays while the look changes)
        first.look_buttons["clean"].click()
        _settle(qapp, 10)
        assert (mixer.look, mixer.glass) == ("clean", 0.0)
        first.look_buttons["console"].click()
        _settle(qapp, 10)
        assert mixer.look == "console"
        # with a fourth question the card is taller than the window: its wrapped hints keep both their lines
        from sluice.ui_window import _WrapHint

        for hint in first.findChildren(_WrapHint):
            assert hint.height() >= hint.heightForWidth(hint.width()), hint.text()
    finally:
        window.shutdown()
        window.engine.shutdown()


def test_the_clean_dial_draws_every_state(qapp):
    from sluice import ui_hud as hud
    from sluice.ui_dial import Dial

    looks.set_look("clean", 0.0)
    hud.apply_look()
    for stereo in (False, True):
        dial = Dial("Listen", hud.LISTEN, size=128, stereo=stereo)
        dial.resize(128, 128)
        for db, muted, level in ((0.0, False, 0.5), (9.0, False, 1.0), (-60.0, False, 0.0), (-6.0, True, 0.7)):
            dial.set_db(db)
            dial.set_muted(muted)
            dial.push(level, level * 0.5)
            dial.live, dial.live2, dial.peak = level, level * 0.5, level
            assert not dial.grab().isNull()
    small = Dial("Broadcast", hud.CAST, size=80)
    small.caption_optional = True
    small.resize(80, 80)
    assert not small.grab().isNull()


def test_the_report_names_the_look(tmp_path, monkeypatch):
    mixer = Mixer.demo()
    mixer.look, mixer.glass, mixer.wallpaper = "clean", 0.6, "midnight"
    path = tmp_path / "config.json"
    mixer.save(path)
    monkeypatch.setattr(report, "config_path", lambda: path)
    assert report.look_summary().startswith("Look: clean (glass 60% over midnight), accent ")
    mixer.look = "console"
    mixer.save(path)
    assert report.look_summary().startswith("Look: console, accent ")


# ------------------------------------------------------------------------------------------------------------------- OBS
def _obs_plays(window, qapp):
    """OBS plays something itself: a source set to Monitor and Output."""
    engine = window.engine
    engine.system.streams.append(Stream(9, "obs", "OBS", engine.system.sinks[0].name))
    engine.apply_rules(1.0)
    window.refresh_sources()
    _settle(qapp)


def _hear(engine):
    problems, cards = app_setup.state(engine)
    card = next(c for c in cards if c.key == "obs")
    # (0.15.0-beta.10: "Connect to OBS" comes first)
    assert [s.title for s in card.sections] == ["Connect to OBS", "Hear OBS's music and sounds"]
    return problems, card.sections[1]


def test_the_obs_card_says_how_to_hear_its_music(win, qapp):
    engine = win.engine
    _problems, hear = _hear(engine)
    words = " ".join(what + " " + where for what, where in hear.steps)
    for needed in ("Advanced Audio Properties", "Monitor and Output", "Monitoring Device", "Listen dial"):
        assert needed in words, needed
    assert [c.ok for c in hear.checks] == [None]  # OBS plays nothing yet: checked while a source plays
    _obs_plays(win, qapp)
    _problems, hear = _hear(engine)
    assert hear.checks[0].ok is True
    assert hear.checks[1].ok is None and hear.checks[1].button == ("Give OBS a channel", "obschannel:")


def test_obs_gets_a_channel_that_is_muted_in_broadcast(win, qapp):
    engine = win.engine
    _obs_plays(win, qapp)
    assert [s.key for s in engine.obs_streams()] == ["obs"] and engine.obs_own_channels() == []
    win.make_obs_channel()
    _settle(qapp)
    (channel,) = engine.obs_own_channels()
    assert channel.label == "OBS" and channel.mutes.get(STREAM) is True and not channel.mutes.get(MONITOR)
    assert engine.obs_in_broadcast() == [] and not any(i.key.startswith("obsloop") for i in win.needs_items())
    assert "muted in Broadcast" in win.changes.items[0].text
    problems, hear = _hear(engine)
    assert [c.ok for c in hear.checks] == [True, True, True] and "Listen dial is at 100%" in hear.checks[2].text
    assert not any("Broadcast" in p.title for p in problems)
    # a game given its own channel the same way is not muted
    win.move_app("gamelauncher", None, new_channel=True)
    made = next(c for c in engine.mixer.channels if "gamelauncher" in c.apps)
    assert not made.mutes.get(STREAM)


def test_obs_in_broadcast_needs_a_look_with_a_fix_that_can_be_undone(win, qapp):
    engine = win.engine
    _obs_plays(win, qapp)
    win.make_obs_channel()
    (channel,) = engine.obs_own_channels()
    engine.set_mute(channel.id, STREAM, False)  # (someone unmutes it, or OBS was put on a channel by hand)
    win.update_needs()
    # 0.15.0-beta.10: it only matters while OBS records Sluice: Broadcast. With OBS recording channels one by one (or
    # nothing), nothing can reach the stream twice: a beta.9 report had this as a false alarm.
    assert engine.obs_in_broadcast() == [] and not any(i.key.startswith("obsloop") for i in win.needs_items())
    engine.recordings_now = [Recording(3, "OBS", "obs", "sluice_solo_game_mic")]
    assert engine.obs_records() == ("per", {"game"}) and engine.obs_in_broadcast() == []
    engine.recordings_now = [Recording(3, "OBS", "obs", "sluice_stream_mic")]
    assert engine.obs_records() == ("one", set())
    win.update_needs()
    assert engine.obs_in_broadcast() == [channel]
    (item,) = [i for i in win.needs_items() if i.key == f"obsloop:{channel.id}"]
    assert item.title == "OBS is in Broadcast" and item.actions[0][0] == "Mute in Broadcast" and "twice" in item.line
    problems, hear = _hear(engine)
    assert hear.checks[1].ok is False and hear.checks[1].button == ("Mute in Broadcast", f"obsmute:{channel.id}")
    assert any(p.button == ("Mute in Broadcast", f"obsmute:{channel.id}") for p in problems)
    item.actions[0][1]()
    assert channel.mutes[STREAM] is True and engine.obs_in_broadcast() == []
    assert not any(i.key.startswith("obsloop") for i in win.needs_items())
    change = win.changes.items[0]
    assert change.text == "OBS muted in Broadcast"
    win.changes.undo(change)
    assert channel.mutes[STREAM] is False and any(i.key.startswith("obsloop") for i in win.needs_items())
    item = next(i for i in win.needs_items() if i.key.startswith("obsloop"))
    item.ignore()
    assert not any(i.key.startswith("obsloop") for i in win.needs_items())  # ignored: not shown again
    # muted in Listen: the card says you won't hear it, with Unmute
    engine.set_mute(channel.id, MONITOR, True)
    _problems, hear = _hear(engine)
    assert hear.checks[-1].button == ("Unmute", f"obslisten:{channel.id}")


def test_the_set_up_page_shows_the_hear_part_and_its_buttons_work(win, qapp):
    from PySide6.QtWidgets import QFrame, QPushButton

    _obs_plays(win, qapp)
    win.open_settings("Set up your apps")
    _settle(qapp, 12)
    page = win.settings_window.apps_page
    page.expanded["obs"] = True
    page.refresh(force=True)
    _settle(qapp)
    sections = [s for s in page.findChildren(QFrame, "setupsection") if s.isVisibleTo(page)]
    assert [s.accessibleName() for s in sections] == ["Connect to OBS", "Hear OBS's music and sounds"]
    button = next(b for b in sections[1].findChildren(QPushButton) if b.text() == "Give OBS a channel")
    button.click()
    _settle(qapp, 10)
    (channel,) = win.engine.obs_own_channels()
    assert channel.mutes.get(STREAM) is True
    win.engine.set_mute(channel.id, STREAM, False)
    page.act(f"obsmute:{channel.id}")
    assert channel.mutes[STREAM] is True
    win.engine.set_mute(channel.id, MONITOR, True)
    page.act(f"obslisten:{channel.id}")
    assert not channel.mutes[MONITOR]
    win.settings_window.close()
