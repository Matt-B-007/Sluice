# SPDX-License-Identifier: GPL-3.0-or-later
"""0.14.0: the console look: the cards, the dials, the readouts, the accents, the effects graph and the tray popover."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtTest import QTest

from sluice.audio_io import NullIO
from sluice.backend import MockSystem
from sluice.engine import Engine
from sluice.linker import NullLinker
from sluice.model import MAX_DB, MIN_DB, MONITOR, STREAM, Mixer
from sluice.ui import MainWindow


@pytest.fixture
def win(qapp, tmp_path):
    engine = Engine(Mixer.demo(), MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    window = MainWindow(engine, config_file=tmp_path / "config.json")
    window.meter_timer.stop()
    window.resize(1456, 900)
    window.show()
    for _ in range(4):
        qapp.processEvents()
    yield window
    window.shutdown()


def settle(qapp, times: int = 4) -> None:
    for _ in range(times):
        qapp.processEvents()


# ---------------------------------------------------------------- the model
def test_the_new_settings_are_saved_and_junk_is_ignored():
    mixer = Mixer.demo()
    mixer.accent, mixer.readout_mode, mixer.readout_all = "nebula", "each", "K"
    mixer.readout_each = {mixer.channels[0].id: "J"}
    again = Mixer.from_dict(mixer.to_dict())
    assert (again.accent, again.readout_mode, again.readout_all) == ("nebula", "each", "K")
    assert again.readout_each == {mixer.channels[0].id: "J"}
    junk = Mixer.from_dict(
        {"accent": "ice", "readout_mode": "sideways", "readout_all": "Z", "readout_each": {"mic": "Q", "x": 5}}
    )
    assert (junk.accent, junk.readout_mode, junk.readout_all) == ("plasma", "auto", "G")
    assert junk.readout_each == {}
    fresh = Mixer.from_dict({})
    assert (fresh.accent, fresh.readout_mode) == ("plasma", "auto")  # the defaults the console was designed with


def test_the_six_accents_stand_apart_from_each_other_and_from_the_colours_that_mean_something(
    qapp,
):  # (fonts and widgets need the application)
    from PySide6.QtGui import QColor

    from sluice import ui_hud as hud

    fixed = [hud.LISTEN, hud.CAST, hud.MUTE, hud.LIVE]  # (the amber scale marks are small marks, not a meaning: not compared)
    accents = [color for _name, color in hud.ACCENTS.values()]
    assert len(accents) == 6 and list(hud.ACCENTS)[0] == "plasma"

    def distance(a: str, b: str) -> float:
        x, y = QColor(a), QColor(b)
        return sum((p - q) ** 2 for p, q in zip(x.getRgb()[:3], y.getRgb()[:3])) ** 0.5

    for i, a in enumerate(accents):
        for b in accents[i + 1 :]:
            assert distance(a, b) > 80, (a, b)
        for b in fixed:
            assert distance(a, b) > 65, (a, b)  # (the closest pairs: Nebula and mute red, Plasma and Listen blue)


def test_every_accent_passes_the_contrast_test():
    """House Standard v1.3: every text colour on every surface it sits on, with each of the six accents."""
    from sluice import themes

    for key in themes.CONSOLE_ACCENTS:
        colors = themes.finish(themes.console_colors(key))
        assert themes.contrast_problems(colors, strict=True) == [], key
        assert themes.house_contrast_problems(colors) == [], key


# ---------------------------------------------------------------- the console
def test_the_console_has_a_card_for_each_channel_the_master_and_add_channel(win, qapp):
    console = win.console
    mixer = win.engine.mixer
    assert [card.strip.channel.id for card in console.cards] == [c.id for c in mixer.channels]
    assert console.master is not None and console.add_card is not None
    assert all(set(card.dials) == {m.id for m in mixer.mixes} for card in console.cards)
    win.set_focus_mix("monitor")
    settle(qapp)
    assert all(set(card.dials) == {MONITOR} for card in win.console.cards)
    assert not win.console.cards[0].link.isVisible()
    win.set_focus_mix("both")
    settle(qapp)
    assert all(card.link.isVisible() for card in win.console.cards)
    channels = len(mixer.channels)
    win.engine.add_channel("Podcast")
    win.rebuild_channels()
    settle(qapp)
    assert len(win.console.cards) == channels + 1


def test_a_dial_turns_a_channel_up_and_mute_and_link_reach_the_engine(win, qapp):
    engine = win.engine
    card = next(c for c in win.console.cards if c.strip.channel.id == "game")
    dial = card.dials[MONITOR]
    dial.setFocus()
    before = engine.mixer.channel("game").levels[MONITOR]
    QTest.keyClick(dial, Qt.Key.Key_Up)
    assert engine.mixer.channel("game").levels[MONITOR] == pytest.approx(before + 1.0, abs=0.05)
    QTest.keyClick(dial, Qt.Key.Key_End)
    assert engine.mixer.channel("game").levels[MONITOR] == MIN_DB and "off" in dial.toolTip()
    QTest.keyClick(dial, Qt.Key.Key_Home)
    assert engine.mixer.channel("game").levels[MONITOR] == 0.0
    card.mutes[STREAM].click()
    assert engine.mixer.channel("game").mutes[STREAM] is True and card.mutes[STREAM].text() == "Muted"
    card.mutes[STREAM].click()
    assert not engine.mixer.channel("game").mutes[STREAM]
    card.link.click()
    assert engine.mixer.channel("game").linked == card.link.isChecked()


def test_a_dial_stays_inside_the_scale_and_says_its_level(qapp):  # (fonts and widgets need the application)
    from sluice.ui_dial import Dial

    dial = Dial("Listen", "#5aa2f5", size=128)
    seen = []
    dial.changed.connect(seen.append)
    dial.set_db(99)
    assert dial.db == MAX_DB
    dial.set_db(-99)
    assert dial.db == MIN_DB and dial.accessibleDescription() == "off"
    dial._emit(-6.04)
    assert seen == [-6.0] and dial.accessibleDescription() == "−6.0 dB"
    dial.set_muted(True)
    assert dial.accessibleDescription() == "muted"
    dial.deleteLater()


def test_the_dial_does_not_repaint_while_nothing_changes(qapp):
    """The 0.14.0 drawing budget: once it has been silent for a moment a dial stops asking to be painted."""
    from sluice.ui_dial import Dial

    dial = Dial("Listen", "#5aa2f5", size=128)
    dial.show()
    calls = []
    dial.update = lambda *a: calls.append(1)
    for _ in range(40):
        dial._last_frame = dial._last_step = 0.0
        dial.push(0.0)
    calls.clear()
    for _ in range(20):
        dial._last_frame = dial._last_step = 0.0
        dial.push(0.0)
    assert calls == []
    dial._last_frame = dial._last_step = 0.0
    dial.push(0.8)
    assert calls
    dial.close()


def test_the_mic_ring_and_the_you_band_follow_the_microphone(win, qapp):
    band = win.console.you
    engine = win.engine
    band.ring.click()
    assert engine.mic_muted and band.ring.muted and band.ring.accessibleName().startswith("Unmute")
    band.ring.click()
    assert not engine.mic_muted and not band.ring.muted
    band.hear_button.click()
    assert engine.hear_broadcast and band.hear_button.isChecked() and "Broadcast mix" in win.status_label.text()
    band.hear_button.click()
    assert not engine.hear_broadcast


def test_copy_obs_name_copies_the_whole_device_name(win, qapp):
    from PySide6.QtGui import QGuiApplication

    win.console.you.copy_button.click()
    name = win.engine.mixer.mix(STREAM).source_description
    assert QGuiApplication.clipboard().text() == name and name in win.status_label.text()


def test_the_window_fits_every_card_without_sideways_scrolling(win, qapp):
    for width in (1920, 1456, 1100, 800):
        win.resize(width, 900)
        settle(qapp, 6)
        scroll = win.console.scroll
        assert scroll.horizontalScrollBar().maximum() == 0, width
        assert win.console.master.isVisible()


# ---------------------------------------------------------------- readouts and accents
def test_every_readout_draws_in_every_state_without_errors(qapp):  # (fonts and widgets need the application)
    from sluice import ui_readouts as readouts

    image = QImage(200, 80, QImage.Format.Format_ARGB32)
    for letter in readouts.LETTERS:
        state = readouts.ReadoutState(seed=3)
        for level in (0.0, 0.3, 1.0, 0.0):
            state.step(level)
            image.fill(0)
            p = QPainter(image)
            readouts.draw(p, image.rect().adjusted(4, 4, -4, -4), letter, state, "#9d7bff")
            p.end()
        p = QPainter(image)
        readouts.draw_rain_field(p, QPointF(100, 40), 36, state, "#9d7bff")
        p.end()
    assert len(readouts.LETTERS) == 16 and len(set(readouts.NAMES.values())) == 16


def test_auto_readouts_follow_the_kind_of_channel():
    from sluice import ui_readouts as readouts

    mixer = Mixer.demo()
    by_id = {c.id: readouts.style_for(mixer, c) for c in mixer.channels}
    assert by_id["mic"] == "J" and by_id["chat"] == "J" and by_id["game"] == "K" and by_id["music"] == "C"
    mixer.readout_mode, mixer.readout_all = "all", "N"
    assert {readouts.style_for(mixer, c) for c in mixer.channels} == {"N"}
    mixer.readout_mode, mixer.readout_each = "each", {"game": "B"}
    assert readouts.style_for(mixer, mixer.channel("game")) == "B"


def test_choosing_an_accent_and_a_readout_shows_at_once_and_is_saved(win, qapp, tmp_path):
    from sluice import ui_hud as hud

    win.set_accent("toxic")
    assert hud.accent() == hud.ACCENTS["toxic"][1] and win.accent_actions["toxic"].isChecked()
    win.set_accent("not-a-colour")
    assert win.engine.mixer.accent == "toxic"
    win.set_readouts("all", "H", None, None)
    settle(qapp)
    assert all(d.style_letter == "H" for card in win.console.cards for d in card.dials.values())
    win.save_settings()
    import json

    saved = json.loads((tmp_path / "config.json").read_text())
    assert saved["accent"] == "toxic" and saved["readout_mode"] == "all" and saved["readout_all"] == "H"
    win.set_accent("plasma")


def test_the_appearance_page_picks_per_channel_readouts(win, qapp):
    win.open_settings("Appearance")
    picker = win.settings_window.appearance
    picker.mode.set_current("each")
    picker.mode.chosen.emit("each")
    picker.target = "game"
    picker.tiles["F"].click()
    assert win.engine.mixer.readout_mode == "each" and win.engine.mixer.readout_each.get("game") == "F"
    picker.mode.chosen.emit("auto")
    picker.tiles["B"].click()  # picking a style while on Auto turns it into "each its own"
    assert win.engine.mixer.readout_mode == "each"


# ---------------------------------------------------------------- the effects graph
def test_dragging_the_graph_line_sets_the_threshold(win, qapp):
    from sluice.ui_effects import EffectsDialog
    from sluice.ui_fxgraph import FxGraph

    mic = next(c for c in win.engine.mixer.channels if c.devices)
    dialog = EffectsDialog(win.engine, mic, win)
    dialog.show()
    for row in range(dialog.list.count()):
        if "Gate" in dialog.list.item(row).text():
            dialog.list.setCurrentRow(row)
    settle(qapp)
    graphs = [g for g in dialog.findChildren(FxGraph) if g.isVisible()]
    assert graphs, "the Noise Gate shows its graph"
    graph = graphs[0]
    gate = graph.effect
    before = graph.value("threshold_db", -40)
    graph.setFocus()
    QTest.keyClick(graph, Qt.Key.Key_Right)
    assert graph.value("threshold_db", -40) > before
    assert gate.params["threshold_db"] == pytest.approx(graph.value("threshold_db", -40), abs=0.6)
    QTest.mouseClick(graph, Qt.MouseButton.LeftButton, pos=QPoint(graph.width() // 4, graph.height() // 2))
    assert "dB" in graph.toolTip()
    dialog.close()


# ---------------------------------------------------------------- the tray popover
def test_the_tray_popover_sets_broadcast_levels_and_follows_the_mute(win, qapp):
    from sluice.ui_popover import TrayPopover

    popover = TrayPopover(win)
    popover.show_near()
    settle(qapp)
    assert set(popover.sliders) == {c.id for c in win.engine.mixer.channels[:8]}
    slider = popover.sliders["music"]
    slider.setFocus()
    before = win.engine.mixer.channel("music").levels[STREAM]
    QTest.keyClick(slider, Qt.Key.Key_Right)
    assert win.engine.mixer.channel("music").levels[STREAM] > before
    popover.mute.click()
    assert win.engine.mixer.mix(STREAM).mute and "MUTED" in popover.air.text()
    popover.mute.click()
    assert not win.engine.mixer.mix(STREAM).mute and "ON AIR" in popover.air.text()
    win.toggle_mic_mute()
    popover.sync()
    assert popover.mic_title.text() == "MUTED"
    win.toggle_mic_mute()
    popover.hide()


# ---------------------------------------------------------------- 0.14.0-beta.2: what the audit of beta.1 found
def flush(qapp) -> None:
    """Let Qt really delete what was deleted (the beta.1 dial freeze only showed once it had)."""
    from PySide6.QtCore import QCoreApplication, QEvent

    for _ in range(6):
        qapp.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_adding_a_channel_keeps_the_dials_moving_and_hear_broadcast_working(win, qapp):
    """beta.1: rebuilding the channels deleted the hidden Listen and Broadcast cards that were still in use; every meter update
    failed from then on, so the dials froze, and Hear Broadcast raised an error."""
    win.engine.add_channel("Podcast")
    win.rebuild_channels()
    flush(qapp)
    keys = {f"ch:{c.id}:{m.id}": 0.7 for c in win.engine.mixer.channels for m in win.engine.mixer.mixes}
    win.engine.sample_levels = lambda *_a, **_k: keys
    dial = win.console.cards[-1].dials[MONITOR]
    for _ in range(3):
        dial._last_frame = dial._last_step = 0.0
        win._update_meters()  # (raised in beta.1)
    assert dial.live > 0.5
    win.toggle_hear_broadcast()
    assert win.engine.hear_broadcast
    win.toggle_hear_broadcast()
    win.sync_from_model()


def test_an_app_and_a_device_can_be_removed_from_a_channel(win, qapp):
    card = next(c for c in win.console.cards if c.channel.id == "music")
    app = card.channel.apps[0]
    menu = card.strip.menu
    card.strip._build_add_menu()
    remove = card._remove_menu(menu)
    assert remove is not None and remove.title() == "Remove from channel"
    assert win.engine.app_label(app) in [a.text() for a in remove.actions()]
    next(a for a in remove.actions() if a.text() == win.engine.app_label(app)).trigger()
    assert app not in win.engine.mixer.channel("music").apps
    mic = win.engine.mixer.channel("mic")
    device = mic.devices[0]
    win.console.you._remove_device(win.console.you._mic_strip(), device)
    assert device not in mic.devices


def test_the_first_run_card_is_shown_whole(qapp, tmp_path):
    """beta.1: it was squeezed between the you band and the cards, its steps drawn over each other."""
    from layout_checks import problems

    mixer = Mixer.demo()
    mixer.hints_seen = []
    for channel in mixer.channels:
        channel.apps = []
    engine = Engine(mixer, MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    window = MainWindow(engine, config_file=tmp_path / "config.json")
    window.resize(1456, 900)
    window.show()
    flush(qapp)
    try:
        card = window.first_run
        assert card is not None and card.height() >= card.minimumSizeHint().height()
        found = [p for p in problems(window, (1456, 900), "first run") if "overlap" in p]
        assert found == [], found[:4]
    finally:
        window.shutdown()


def test_each_mix_has_its_limiter_in_master_out(win, qapp):
    master = win.console.master
    for mix in win.engine.mixer.mixes:
        button = master.limiters[mix.id]
        before = mix.limiter
        button.click()
        assert win.engine.mixer.mix(mix.id).limiter is (not before) and button.isChecked() is (not before)
        button.click()
    assert all(master.mutes[m.id].accessibleName() == f"Mute {m.label}" for m in win.engine.mixer.mixes)


def test_master_out_stays_in_view_while_the_cards_scroll(win, qapp):
    for i in range(8):
        win.engine.add_channel(f"Extra {i}")
    win.rebuild_channels()
    flush(qapp)
    scroll = win.console.scroll
    assert scroll.verticalScrollBar().maximum() > 0
    scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum())
    flush(qapp)
    master = win.console.master
    assert not win.console.grid_host.isAncestorOf(master)
    assert master.mapTo(win, master.rect().topLeft()).y() < win.height() // 2


def test_a_long_name_or_a_recording_mix_never_makes_the_cards_scroll_sideways(qapp, tmp_path):
    mixer = Mixer.demo()
    mixer.set_recording_mix(True)
    mixer.channels[1].label = "A very long channel name that goes on and on"
    engine = Engine(mixer, MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    window = MainWindow(engine, config_file=tmp_path / "config.json")
    window.show()
    try:
        for size in ((1000, 680), (1280, 720), (1456, 900), (1920, 1080)):
            for focus in ("both", "monitor", "stream"):
                window.resize(*size)
                window.set_focus_mix(focus)
                flush(qapp)
                assert window.console.scroll.horizontalScrollBar().maximum() == 0, (size, focus)
        name = window.console.cards[1].name
        assert name.toolTip() == mixer.channels[1].label.upper() and getattr(name, "elides", False)
    finally:
        window.shutdown()


def test_listen_broadcast_or_both_is_remembered(qapp, tmp_path):
    mixer = Mixer.demo()
    mixer.set_recording_mix(False)
    engine = Engine(mixer, MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    window = MainWindow(engine, config_file=tmp_path / "config.json")
    window.set_focus_mix("stream")
    window.save_settings()
    window.shutdown()
    again = Mixer.load(tmp_path / "config.json")
    assert again.console_focus == "stream"
    engine = Engine(again, MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    window = MainWindow(engine, config_file=tmp_path / "config.json")
    try:
        assert window.console_focus == "stream" and window.layout_frame.buttons["stream"].isChecked()
        assert all(set(card.dials) == {STREAM} for card in window.console.cards)
    finally:
        window.shutdown()


def test_show_levels_as_reaches_the_dials_and_the_popover(win, qapp):
    from sluice import ui_base
    from sluice import ui_hud as hud
    from sluice.ui_popover import TrayPopover

    try:
        win.set_level_units("percent")
        assert hud.level_parts(-18.0)[0].endswith("%") and hud.level_parts(-18.0)[1] == ""
        popover = TrayPopover(win)
        popover.show_near()
        assert popover.values["mic"].text().endswith("%")
        win.set_level_units("both")
        assert hud.level_parts(0.0) == ("0.0", "DB · 100%") and "100%" in popover.values["mic"].text()
        win.set_level_units("db")
        assert hud.level_parts(-6.0) == ("−6.0", "DB")
        popover.hide()
    finally:
        win.set_level_units("both")
        assert ui_base.UNITS == "both"


def test_the_effects_graph_shows_the_sound_coming_in_even_on_a_muted_channel(win, qapp):
    """beta.1 read the level after the fader: a muted or turned-down channel looked silent against the threshold."""
    from sluice.ui_fxgraph import FxGraph

    mic = next(c for c in win.engine.mixer.channels if c.devices)
    gate = next(e for e in mic.effects if e.type == "noise_gate")
    graph = FxGraph(win.engine, mic, gate, {})
    graph.show()
    win.engine.sample_levels = lambda *_a, **_k: {f"in:{mic.id}": 0.5, f"ch:{mic.id}:monitor": 0.0, f"ch:{mic.id}:stream": 0.0}
    graph._tick()
    assert graph.in_db > -7
    graph.close()


def test_the_effect_sliders_come_before_the_graph(win, qapp):
    from sluice.ui_effects import EffectsDialog
    from sluice.ui_fxgraph import FxGraph

    mic = next(c for c in win.engine.mixer.channels if c.devices)
    dialog = EffectsDialog(win.engine, mic, win)
    dialog.resize(1200, 900)
    dialog.show()
    for row in range(dialog.list.count()):
        if "Gate" in dialog.list.item(row).text():
            dialog.list.setCurrentRow(row)
    flush(qapp)
    graph = next(g for g in dialog.findChildren(FxGraph) if g.isVisible())
    first = next(iter(dialog._rows.values()))
    assert first.mapTo(dialog, first.rect().topLeft()).y() < graph.mapTo(dialog, graph.rect().topLeft()).y()
    assert first.visibleRegion().boundingRect().height() == first.height()  # in view without scrolling
    dialog.close()


def test_a_slow_reader_gets_the_peaks_the_window_took_in_between():
    engine = Engine(Mixer.demo(), MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    readings = iter([{"mix:monitor": 0.9}, {"mix:monitor": 0.1}, {"mix:monitor": 0.2}])
    engine.levels = lambda: next(readings)
    assert engine.sample_levels(reader="popover")["mix:monitor"] == 0.9  # (the first reading)
    engine._levels_at = -1
    engine.sample_levels(reader="window")  # 0.1: the window took the next reading
    engine._levels_at = -1
    engine.sample_levels(reader="window")  # 0.2
    assert engine.sample_levels(0.5, reader="popover")["mix:monitor"] == 0.2  # the loudest since it last asked
    engine.levels = lambda: {"mix:monitor": 0.6}
    engine._levels_at = -1
    assert engine.sample_levels(reader="window")["mix:monitor"] == 0.6
    engine.shutdown()


def test_the_wheel_only_turns_a_dial_that_is_selected(win, qapp):
    from PySide6.QtGui import QWheelEvent

    card = next(c for c in win.console.cards if c.channel.id == "game")
    dial = card.dials[MONITOR]
    before = win.engine.mixer.channel("game").levels[MONITOR]

    def wheel():
        event = QWheelEvent(
            QPointF(10, 10),
            QPointF(10, 10),
            QPoint(0, 0),
            QPoint(0, 120),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        dial.wheelEvent(event)
        return event.isAccepted()

    win.setFocus()
    assert not wheel() and win.engine.mixer.channel("game").levels[MONITOR] == before  # passed on to the scroll area
    dial.setFocus()
    if dial.hasFocus():  # (a test screen may not give focus to a window that is not active)
        assert wheel() and win.engine.mixer.channel("game").levels[MONITOR] == before + 1.0


def test_a_level_can_be_typed_into_a_dial(win, qapp, monkeypatch):
    from PySide6.QtWidgets import QInputDialog

    card = next(c for c in win.console.cards if c.channel.id == "game")
    dial = card.dials[STREAM]
    monkeypatch.setattr(QInputDialog, "getDouble", staticmethod(lambda *a, **k: (-12.3, True)))
    QTest.keyClick(dial, Qt.Key.Key_Return)
    assert win.engine.mixer.channel("game").levels[STREAM] == pytest.approx(-12.3)
    monkeypatch.setattr(QInputDialog, "getDouble", staticmethod(lambda *a, **k: (0.0, False)))
    dial.ask_level()  # cancelled: nothing changes
    assert win.engine.mixer.channel("game").levels[STREAM] == pytest.approx(-12.3)


def test_the_recording_mix_has_its_own_colour_and_buttons(qapp, tmp_path):
    from PySide6.QtGui import QColor

    from sluice import ui_hud as hud
    from sluice.model import RECORDING

    def distance(a: str, b: str) -> float:
        x, y = QColor(a), QColor(b)
        return sum((p - q) ** 2 for p, q in zip(x.getRgb()[:3], y.getRgb()[:3])) ** 0.5

    record = hud.mix_color(RECORDING)
    for _name, color in hud.ACCENTS.values():
        assert distance(record, color) > 70, color
    for fixed in (hud.LISTEN, hud.CAST, hud.MUTE, hud.LIVE):
        assert distance(record, fixed) > 70, fixed
    mixer = Mixer.demo()
    mixer.set_recording_mix(True)
    engine = Engine(mixer, MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    window = MainWindow(engine, config_file=tmp_path / "config.json")
    try:
        mute = window.console.cards[0].mutes[RECORDING]
        assert mute.tone == "record" and mute.accessibleName().endswith("in Recording")
    finally:
        window.shutdown()


def test_the_popover_marks_a_linked_channel(win, qapp):
    from sluice.ui_popover import TrayPopover

    channel = win.engine.mixer.channel("browser")
    channel.linked = True
    popover = TrayPopover(win)
    popover.show_near()
    flush(qapp)
    assert popover.links["browser"].isVisible() and "Linked" in popover.sliders["browser"].toolTip()
    channel.linked = False
    popover.sync()
    assert not popover.links["browser"].isVisible()
    popover.hide()


def test_closed_windows_and_menus_do_not_pile_up(win, qapp, monkeypatch):
    """beta.1: each opening of a channel's menu, and each Listen / Both switch, left widgets behind."""
    from PySide6.QtWidgets import QApplication

    card = win.console.cards[0]
    card.strip.menu.exec = lambda *_a, **_k: None  # (the menu is not opened on the test screen)
    for _ in range(2):
        card._menu(card.fx)
        win.set_focus_mix("monitor")
        win.set_focus_mix("both")
    flush(qapp)
    before = len(QApplication.allWidgets())
    for _ in range(3):
        card = win.console.cards[0]
        card.strip.menu.exec = lambda *_a, **_k: None
        card._menu(card.fx)
        win.set_focus_mix("monitor")
        win.set_focus_mix("both")
        flush(qapp)
    assert len(QApplication.allWidgets()) == before


def test_desktop_widgets_follow_the_console_even_with_an_old_widget_look_saved(win):
    win.engine.mixer.widget_skin, win.engine.mixer.widget_theme = "tile", "light"
    assert win.desktop.dressing() == (None, None)


def test_the_report_names_the_console_look(tmp_path, monkeypatch):
    import json

    from sluice import report

    config = tmp_path / "config.json"
    config.write_text(json.dumps({"accent": "arc", "readout_mode": "all", "console_focus": "monitor", "smoothness": "max"}))
    monkeypatch.setattr(report, "config_path", lambda: config)
    line = report.look_summary()
    assert line.startswith("Look: console, accent arc, readouts all, smoothness max, dials for monitor.") and "Skin" not in line


# ---------------------------------------------------------------- 0.14.0-beta.3
def test_your_normal_output_is_the_system_default_not_silence(win, qapp):
    """beta.1 and beta.2 sent "no output" for Your normal output: Listen went silent while the menu ticked "normal output"."""
    from sluice.ui_console import listen_text

    engine = win.engine
    you = win.console.you
    you._set_listen(None)
    assert engine.resolve_mix_sink(engine.mixer.mix(MONITOR)) is None and listen_text(engine).startswith("nowhere")
    assert "plays nowhere" in win.status_label.text()
    you._set_listen("")
    assert engine.resolve_mix_sink(engine.mixer.mix(MONITOR)) == engine.default_sink
    assert listen_text(engine).startswith("Your normal output (")
    # 0.14.0-beta.5: the narrow places only name the device ("your normal output (…" was cut off); the tooltip says the rest
    name = listen_text(engine)[len("Your normal output (") : -1]
    assert win.console.master.dests[MONITOR].text() == "to " + name
    assert win.console.you.listen_device.text() == name + " ▾"
    assert "your normal output" in win.console.you.listen_device.toolTip()


def test_the_listen_menu_puts_stereo_first_marks_multichannel_and_offers_none(win, qapp):
    from sluice.backend import Device
    from sluice.ui_console import listen_sinks

    engine = win.engine
    engine.sinks = [Device("alsa_output.elgato.multichannel-output", "Elgato Wave XLR Pro", channels=17)] + list(engine.sinks)
    menu = win.console.you.build_listen_menu()
    shown = [(a.text(), a.toolTip()) for a in menu.actions() if a.text()]
    texts = [t for t, _ in shown]
    assert texts[0].startswith("Your normal output") and texts[-1].startswith("None")
    multi = next(i for i, t in enumerate(texts) if "[17 channels]" in t)
    assert multi == len(texts) - 2 and "first two channels" in shown[multi][1]  # after every stereo device, explained
    assert all(not d.name.startswith("sluice") for d in listen_sinks(engine))
    win.console.you._set_listen("alsa_output.elgato.multichannel-output")
    assert "17 channels" in win.status_label.text()
    menu.deleteLater()


def test_an_app_recording_your_headphones_is_reported_as_doubled_audio(win, qapp):
    from sluice import rawmic

    engine = win.engine
    listen = engine.resolve_mix_sink(engine.mixer.mix(MONITOR))
    links = {(f"{listen}:monitor_FL", "OBS:input_FL"), (f"{listen}:monitor_FR", "OBS:input_FR"), ("x:monitor_FL", ":input_FL")}
    assert rawmic.find_listen_capture(links, listen) == ["OBS"]
    assert rawmic.find_listen_capture({(f"{listen}:monitor_FL", "sluice:in_x_L")}, listen) == []
    assert rawmic.find_listen_capture({(f"{listen}:monitor_FL", "pavucontrol:input_FL")}, listen) == []
    engine.raw_mic["OBS" + rawmic.HEADPHONES] = rawmic.headphones_message("OBS", "“Headphones”")
    win._update_raw_mic()
    you = win.console.you
    assert not you.doubled.isHidden() and you.air.isHidden() and "OBS records your headphones" in you.doubled.text()
    assert "Desktop Audio" in you.doubled.toolTip()
    engine.raw_mic.clear()
    win._update_raw_mic()
    assert you.doubled.isHidden() and not you.air.isHidden()


def test_a_stream_with_no_name_is_never_reported():
    from sluice import rawmic

    assert rawmic.ignorable("") and rawmic.ignorable("  ")
    assert rawmic.find_listen_capture({("spk:monitor_FL", ":input_FL")}, "spk") == []


def test_smoothness_sets_how_often_things_redraw_and_is_saved(win, qapp, tmp_path):
    import json

    from sluice import ui_hud as hud

    assert win.engine.mixer.smoothness == "smooth" and abs(hud.frame_seconds() - 1 / 30) < 1e-9
    win.set_smoothness("max")
    assert abs(hud.frame_seconds() - 1 / 48) < 1e-9 and win.smoothness_actions["max"].isChecked()
    win.isActiveWindow = lambda: True
    assert win._meter_interval() == 22
    win.set_smoothness("light")
    assert abs(hud.frame_seconds() - 1 / 15) < 1e-9 and win._meter_interval() == 33
    win.set_smoothness("nonsense")
    assert win.engine.mixer.smoothness == "light"
    win.set_smoothness("max")
    win.set_reduce_effects(True)
    assert hud.smoothness() == "light"  # Reduce effects keeps it at Light
    win.set_reduce_effects(False)
    assert hud.smoothness() == "max"
    win.save_settings()
    assert json.loads((tmp_path / "config.json").read_text())["smoothness"] == "max"
    win.open_settings("Appearance")
    radios = [i for i in win.settings_window.bound if i.action in win.smoothness_actions.values()]
    assert len(radios) == 3 and next(i for i in radios if i.action is win.smoothness_actions["max"]).button.isChecked()
    win.set_smoothness("smooth")


def test_a_readout_works_out_only_what_its_style_draws():
    from sluice import ui_readouts as readouts

    state = readouts.ReadoutState(seed=1)
    rain_before = [list(c["cells"][0]) for c in state.rain]
    for _ in range(20):
        state.step(0.9, "A")
    assert [list(c["cells"][0]) for c in state.rain] == rain_before and state.particles == []  # untouched
    assert state.hist[-1] > 0.5
    state.step(0.9, "N")
    assert state.particles  # the ion thruster's particles


def test_the_report_names_hidden_devices_and_scrolled_cards(win, qapp):
    from sluice import report

    inputs = 'Sink Input #1887\n\tSink: 4294967295\n\tProperties:\n\t\tapplication.name = "VLC"\n\t\tnode.name = "VLC"\n'
    links = "VLC:output_FL\n  |-> sluice_ch_music:playback_FL\nVLC:output_FR\n  |-> sluice_ch_music:playback_FR\n"
    text = report.stream_routes(inputs, "", "Sink Input", "Sink", "playing", links_text=links)
    assert "4294967295" not in text and "sluice_ch_music (a hidden Sluice device" in text
    for i in range(8):
        win.engine.add_channel(f"Extra {i}")
    win.rebuild_channels()
    for _ in range(4):
        qapp.processEvents()
    layout = win._report_info()["layout"]
    assert "scrolled 0 of" in layout and "(scrolled out of view)" in layout


# ---------------------------------------------------------------------------------------------- 0.14.0-beta.4
def test_panels_have_no_grid_any_more():
    import inspect

    from sluice import ui_hud as hud

    assert "grid" not in inspect.signature(hud.paint_panel).parameters
    assert "grid" not in inspect.signature(hud.Panel).parameters


def test_a_dial_ring_holds_still_without_sound(qapp):
    import time

    from sluice.ui_dial import Dial

    dial = Dial("LISTEN", "#5aa2f5")
    for _ in range(30):
        dial._last_frame = dial._last_step = 0.0
        dial.push(0.0)
        time.sleep(0.001)
    assert dial.spin == 0.0
    dial._last_frame = dial._last_step = 0.0
    dial.push(0.5)
    assert dial.spin != 0.0


def test_plain_labels_on_the_console(win, qapp):
    view = win.console
    assert view.you.mic_line.text().startswith("MICROPHONE")
    texts = [w.text() for w in view.findChildren(type(view.you.mic_line)) if hasattr(w, "text")]
    assert not any("RING =" in t or t.startswith("CH ") for t in texts)


# ---------------------------------------------------------------------------------------------- 0.14.0-beta.5
def test_the_mic_panel_says_which_mixes_hear_you(win, qapp):
    from types import SimpleNamespace as NS

    from sluice.model import MONITOR, STREAM
    from sluice.ui_console import mic_where

    mixer = win.engine.mixer
    ch = NS(mutes={MONITOR: True}, levels={MONITOR: 0.0, STREAM: 0.0})
    assert mic_where(mixer, NS(channel=ch)) == "In Broadcast only"
    ch.mutes = {}
    assert mic_where(mixer, NS(channel=ch)) == "In Listen and Broadcast"
    ch.mutes = {MONITOR: True, STREAM: True}
    assert mic_where(mixer, NS(channel=ch)) == "Muted in both mixes"


def test_a_narrow_voice_chain_names_every_effect(win, qapp):
    from sluice import ui_hud as hud

    you = win.console.you
    win.resize(1000, 680)
    for _ in range(8):
        qapp.processEvents()
    from sluice.model import voice_chain_effects

    strip = you._mic_strip()
    strip.channel.effects = voice_chain_effects()
    effects = list(strip.channel.effects)
    you.chain_panel.resize(240, you.chain_panel.height())
    you.rebuild_chain()
    assert len(you._shown_effects(effects)) < 2
    for _ in range(3):
        qapp.processEvents()
    from sluice.ui_console import ChainSummary

    (summary,) = [w for w in you.chain_panel.findChildren(ChainSummary) if w.isVisibleTo(you.chain_panel)]
    assert all(e.name in summary.words for e in effects)
    texts = [b.text() for b in you.chain_panel.findChildren(hud.HudButton) if b.isVisibleTo(you.chain_panel)]
    assert not any(t.startswith("+") and t[1:].isdigit() for t in texts)  # no "+7" any more


def test_listen_and_broadcast_keep_their_colours_in_the_top_bar(win, qapp):
    buttons = win.layout_frame.buttons
    assert buttons["monitor"].tone == "listen" and buttons["stream"].tone == "cast"


def test_the_copy_button_names_what_it_copies(win, qapp):
    from sluice.model import STREAM

    source = win.engine.mixer.mix(STREAM).source_description
    win.console.you.sync() if hasattr(win.console.you, "sync") else None
    assert source in win.console.you.copy_button.text()


def test_rings_fall_as_fast_in_seconds_at_light_as_at_smooth(qapp):
    import time

    from sluice import ui_hud as hud
    from sluice.ui_dial import Dial

    times = {}
    for key in ("light", "smooth"):
        hud.set_smoothness(key)
        dial = Dial("LISTEN", "#5aa2f5")
        dial.push(1.0)
        start = time.monotonic()
        while dial.live > 0 and time.monotonic() - start < 3:
            time.sleep(hud.frame_seconds())
            dial.push(0.0)
        times[key] = time.monotonic() - start
    hud.set_smoothness("smooth")
    assert abs(times["light"] - times["smooth"]) < 0.35, times


def test_the_code_rain_is_made_only_when_needed():
    from sluice import ui_readouts as readouts

    state = readouts.ReadoutState(1)
    state.step(0.5, "A")
    assert state._rain is None
    assert len(state.rain) == 12


def test_the_tray_popover_takes_the_window_shortcuts_and_stays_shut_after_the_closing_click(win, qapp):
    import time

    from sluice.ui_popover import TrayPopover

    pop = TrayPopover(win)
    assert win.mic_action in pop.actions()
    pop.show()
    pop.hide()
    assert time.monotonic() - pop.hidden_at < 0.4
    win._popover = pop
    from PySide6.QtWidgets import QSystemTrayIcon

    win._on_tray_activated(QSystemTrayIcon.ActivationReason.Trigger)
    assert not pop.isVisible()  # the click that closed it does not open it again
    pop.hidden_at = 0.0
    win._on_tray_activated(QSystemTrayIcon.ActivationReason.Trigger)
    assert pop.isVisible()
    pop.hide()


def test_appearance_fits_the_smallest_settings_window(win, qapp):
    win.resize(1000, 680)
    win.open_settings("Appearance")
    sw = win.settings_window
    for _ in range(10):
        qapp.processEvents()
    from PySide6.QtWidgets import QScrollArea

    page = sw.appearance.readout_area
    area = next(a for a in sw.findChildren(QScrollArea) if a.widget() is not None and a.widget().isAncestorOf(page))
    assert not area.horizontalScrollBar().isVisible() or area.horizontalScrollBar().maximum() == 0
    sw.hide()
