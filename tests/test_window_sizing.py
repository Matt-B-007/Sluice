# SPDX-License-Identifier: GPL-3.0-or-later
"""The window arranges itself at the size it has (wrapping cards, a bar for Listen and Broadcast, the compact list)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget

from sluice.audio_io import NullIO
from sluice.backend import MockSystem
from sluice.engine import Engine
from sluice.flow import FlowLayout
from sluice.linker import NullLinker
from sluice.model import Mixer
from sluice.ui import MainWindow

from layout_checks import problems


def make(qapp, tmp_path, skin="calm", layout="columns", size=(1456, 800), many_apps=False, theme="dark"):
    mixer = Mixer.demo()
    mixer.skin, mixer.layout, mixer.theme = skin, layout, theme
    if many_apps:
        mixer.channels[2].apps = ["steam:1091500", "cs2", "steam:5335510", "steam:1240440", "steam:949230"]
    engine = Engine(mixer, MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    win = MainWindow(engine, config_file=tmp_path / "config.json")
    win.resize(*size)
    win.show()
    settle(qapp)
    return win, engine


def settle(qapp):
    for _ in range(6):
        qapp.processEvents()


# ---------------------------------------------------------------- the plan (pure)
# ---------------------------------------------------------------- the flow layout
def test_resizing_rearranges_the_cards_without_rebuilding_them(qapp, tmp_path):
    """0.14.0-beta.2: the console moves its cards into more or fewer columns; it does not build them again."""
    win, _ = make(qapp, tmp_path, size=(1700, 900))
    try:
        cards = list(win.console.cards)
        columns = set()
        for width in (1600, 1400, 1200, 1000):
            win.resize(width, 900)
            settle(qapp)
            columns.add(win.console._columns)
            assert win.console.scroll.horizontalScrollBar().maximum() == 0, width
        assert win.console.cards == cards and len(columns) >= 2
    finally:
        win.shutdown()


def test_the_window_has_a_minimum_size_that_cuts_nothing_off(qapp, tmp_path):
    """0.14.0-beta.2: below 1000 x 680 the you band and the cards were cut off (there is no compact list any more)."""
    from sluice.ui_base import MIN_SIZE

    win, engine = make(qapp, tmp_path, size=(400, 300))
    try:
        assert (win.minimumWidth(), win.minimumHeight()) == MIN_SIZE == (1000, 680)
        assert win.width() >= 1000 and win.height() >= 680
        found = problems(win, (win.width(), win.height()), "minimum")
        assert found == [], found[:5]
    finally:
        win.shutdown()


# ---------------------------------------------------------------- the View menu
# ---------------------------------------------------------------- the bug report
def test_the_report_says_how_the_window_was_arranged_and_where_its_parts_are(qapp, tmp_path):
    """0.14.0: the report describes the console: its columns, the dial size, the accent and the readouts, and where each card is."""
    from sluice import report

    win, _ = make(qapp, tmp_path, size=(1100, 800))
    try:
        line = report.window_summary()
        assert line.startswith("Window: 1100x800 px on a ") and "Console: " in line
        assert "channel cards" in line and "accent plasma, readouts auto" in line
        layout = report.window_layout()
        assert "window            1100x800" in layout and "top bar" in layout and "you band" in layout
        assert "channel area" in layout and "card mic" in layout and "master" in layout and "add channel" in layout
        text = report.build_report(log_lines=5)
        assert "===== Window layout" in text and "Window: 1100x800 px" in text
    finally:
        win.shutdown()
    assert report.window_summary() == "" and report.window_layout() == ""  # nothing stale after the window is gone


def test_the_report_still_builds_when_the_window_cannot_say_anything(monkeypatch):
    from sluice import report

    def broken():
        raise RuntimeError("boom")

    report.set_window_source(broken)
    try:
        assert "could not read: RuntimeError: boom" in report.window_summary()
        assert report.window_layout() == ""
    finally:
        report.set_window_source(None)


def test_a_machine_name_in_a_kernel_log_line_is_hidden_whatever_it_was(monkeypatch):
    from sluice import report

    monkeypatch.setattr(report.platform, "node", lambda: "newname")
    text = (
        "2026-11-19T17:33:21-08:00 oldname kernel: usb 1-1.3: Manufacturer: CORSAIR\n"
        "2026-11-19T17:34:29-08:00 newname kernel: usb 1-1.4: USB disconnect, device number 4\n"
    )
    clean = report.anonymize(text)
    assert "oldname" not in clean and "newname" not in clean
    assert clean.count("<host> kernel:") == 2 and "Manufacturer: CORSAIR" in clean


# ---------------------------------------------------------------- easy for everyone
@pytest.mark.parametrize("size", [(1456, 800), (1280, 720), (1000, 680)])
@pytest.mark.parametrize("focus", ["both", "monitor"])
def test_every_control_has_a_name_a_tooltip_and_can_be_reached_with_the_keyboard(qapp, tmp_path, size, focus):
    """0.14.0: the same promise for the console: every button, dial and slider has a name, a tooltip and keyboard focus."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QAbstractButton, QAbstractSlider, QComboBox

    from sluice.ui_dial import Dial

    win, _ = make(qapp, tmp_path, size=size)
    try:
        win.set_focus_mix(focus)
        settle(qapp)
        lacking = []
        for widget in win.findChildren(QWidget):
            if not widget.isVisible() or not isinstance(widget, (QAbstractButton, QAbstractSlider, QComboBox, Dial)):
                continue
            if type(widget).__name__ == "QScrollBar":
                continue
            name = widget.accessibleName() or (widget.text() if isinstance(widget, QAbstractButton) else "")
            what = (type(widget).__name__, widget.objectName(), name[:30])
            if not name.strip():
                lacking.append((*what, "no name"))
            if widget.focusPolicy() == Qt.FocusPolicy.NoFocus:
                lacking.append((*what, "no keyboard focus"))
            if not widget.toolTip().strip():
                lacking.append((*what, "no tooltip"))
        assert lacking == [], lacking[:10]
    finally:
        win.shutdown()


def test_the_first_run_card_offers_the_look(qapp, tmp_path):
    """0.15.0-beta.6: the welcome screen asks three things and closes with Start mixing (the four-step card's last step opened
    Settings › Appearance; the look is no longer part of setting up)."""
    mixer = Mixer.demo()
    for channel in mixer.channels:
        channel.apps = []
    engine = Engine(mixer, MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    win = MainWindow(engine, config_file=tmp_path / "config.json")
    win.resize(1456, 800)
    win.show()
    settle(qapp)
    try:
        assert win.first_run is not None
        button = win.first_run.buttons[-1]
        assert button.text() == "Start mixing"
        win.first_run.obs_check.setChecked(False)
        button.click()
        settle(qapp)
        assert "firstrun" in engine.mixer.hints_seen and win.first_run is None
        assert engine.mixer.obs_desktop_auto is False and "Mic:" in win.status_label.text()
    finally:
        win.shutdown()


def test_widget_specs_are_cleaned_and_saved(qapp, tmp_path):
    from sluice.model import MAX_DESKTOP_WIDGETS, Mixer, clean_widget_spec

    assert clean_widget_spec({"kind": "nope"}) is None and clean_widget_spec("x") is None
    assert clean_widget_spec({"kind": "dial", "mix": "listen", "x": True, "y": 10**9}) == {
        "kind": "dial",
        "mix": "listen",
        "channel": None,
        "x": None,
        "y": None,
    }
    mixer = Mixer.demo()
    mixer.desktop_widgets = [{"kind": "mic", "mix": None, "channel": None, "x": 5, "y": 6}]
    again = Mixer.from_dict(mixer.to_dict())
    assert again.desktop_widgets == mixer.desktop_widgets
    data = mixer.to_dict()
    data["desktop_widgets"] = [{"kind": "mic"}] * 30 + ["junk", {"kind": "dial", "mix": "m"}]
    assert len(Mixer.from_dict(data).desktop_widgets) == 2  # the same widget 30 times is one, junk is dropped
    data["desktop_widgets"] = [{"kind": "dial", "mix": str(i)} for i in range(30)]
    assert len(Mixer.from_dict(data).desktop_widgets) == MAX_DESKTOP_WIDGETS


def test_widgets_open_close_and_come_back(qapp, tmp_path):
    win, engine = make(qapp, tmp_path)
    try:
        d = win.desktop
        assert d.open("mic") and d.open("dial", "monitor") and d.open("strip")
        assert d.open("mic") and len(d.open_widgets) == 3 and len(engine.mixer.desktop_widgets) == 3
        assert not d.open("bogus")
        assert all(w.isVisible() for w in d.open_widgets.values())
        assert d.toggle("mic") is False and not d.is_open("mic") and len(engine.mixer.desktop_widgets) == 2
        saved = [dict(s) for s in engine.mixer.desktop_widgets]
        win.shutdown()  # closing Sluice closes them but remembers them
        assert not d.open_widgets and engine.mixer.desktop_widgets == saved
    finally:
        win.shutdown()


def test_saved_widgets_reappear_with_the_window(qapp, tmp_path):
    mixer = Mixer.demo()
    mixer.desktop_widgets = [{"kind": "mic", "mix": None, "channel": None, "x": 40, "y": 50}]
    engine = Engine(mixer, MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    win = MainWindow(engine, config_file=tmp_path / "c.json")
    try:
        w = win.desktop.open_widgets[("mic", None, None)]
        assert w.isVisible() and (w.x(), w.y()) == (40, 50)
    finally:
        win.shutdown()


def test_mic_and_dial_widgets_do_their_one_thing(qapp, tmp_path):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtTest import QTest

    win, engine = make(qapp, tmp_path)
    try:
        win.desktop.open("mic")
        win.desktop.open("dial", "monitor")
        mic = win.desktop.open_widgets[("mic", None, None)]
        QTest.mouseClick(mic, Qt.MouseButton.LeftButton)
        assert engine.mic_muted
        QTest.mouseClick(mic, Qt.MouseButton.LeftButton)
        assert not engine.mic_muted
        dial = win.desktop.open_widgets[("dial", "monitor", None)]
        before = engine.mixer.mixes[0].gain_db

        def wheel(delta, mods=Qt.KeyboardModifier.NoModifier):
            dial.wheelEvent(
                QWheelEvent(
                    QPointF(5, 5),
                    QPointF(5, 5),
                    QPoint(0, 0),
                    QPoint(0, delta),
                    Qt.MouseButton.NoButton,
                    mods,
                    Qt.ScrollPhase.NoScrollPhase,
                    False,
                )
            )

        wheel(120)
        assert engine.mixer.mixes[0].gain_db == pytest.approx(before + 1.0)
        wheel(-120, Qt.KeyboardModifier.ShiftModifier)
        assert engine.mixer.mixes[0].gain_db == pytest.approx(before + 0.8)
        QTest.mouseClick(dial, Qt.MouseButton.LeftButton)
        assert engine.mixer.mixes[0].mute
        assert dial.grab().width() == dial.width()  # it paints
        mic.grab()
    finally:
        win.shutdown()


def test_widgets_only_repaint_when_something_changed(qapp, tmp_path):
    win, engine = make(qapp, tmp_path)
    try:
        win.desktop.open("dial", "monitor")
        dial = win.desktop.open_widgets[("dial", "monitor", None)]
        calls = []
        dial.update = lambda *a: calls.append(1)
        for _ in range(5):
            dial.tick()
        assert not calls
        engine.set_master("monitor", -7.0)
        dial.tick()
        assert len(calls) == 1
        win.hide()
        assert dial.timer.isActive()  # they keep running for the desktop; the window's own meters stop
        dial.hide()
        assert not dial.timer.isActive()
    finally:
        win.shutdown()


def test_widgets_do_not_keep_sluice_alive(qapp, tmp_path):
    win, _ = make(qapp, tmp_path)
    try:
        win.desktop.open("strip")
        assert not win.desktop.open_widgets[("strip", None, None)].testAttribute(Qt.WidgetAttribute.WA_QuitOnClose)
    finally:
        win.shutdown()


def test_view_menu_lists_and_toggles_widgets(qapp, tmp_path):
    win, _ = make(qapp, tmp_path)
    try:
        win._fill_widgets_menu()
        texts = [a.text() for a in win.widgets_menu.actions() if not a.isSeparator()]
        assert texts == [
            "Microphone mute button",
            "Listen volume dial",
            "Broadcast volume dial",
            "Channel list",
            "Listen mix",
            "Broadcast mix",
            "Channels",
            "Close all widgets",
        ]
        win.widgets_menu.actions()[0].trigger()
        assert win.desktop.is_open("mic")
        win._fill_widgets_menu()
        assert win.widgets_menu.actions()[0].isChecked() and win.widgets_menu.actions()[-1].isEnabled()
        win.widgets_menu.actions()[-1].trigger()
        assert not win.desktop.open_widgets and win.engine.mixer.desktop_widgets == []
    finally:
        win.shutdown()


def test_control_meters_command(qapp):
    from sluice.control_socket import ControlApi

    engine = Engine(Mixer.demo(), MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    try:
        out = ControlApi(engine).handle({"cmd": "meters"})
        assert out["ok"] and "mic_muted" in out and any(k.startswith("mix:") for k in out["meters"])
        assert all(0.0 <= v <= 1.0 for v in out["meters"].values())
    finally:
        engine.shutdown()


def test_control_watch_streams_and_cleans_up(qapp, tmp_path):
    import json as _json
    import threading

    from PySide6.QtCore import QCoreApplication

    from sluice import control_socket

    engine = Engine(Mixer.demo(), MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    path = str(tmp_path / "w.sock")
    server = control_socket.ControlServer(control_socket.ControlApi(engine), path)
    got, err = [], []

    def client():
        try:
            control_socket.watch(got.append, path=path, limit=4)
        except Exception as exc:  # pragma: no cover
            err.append(exc)

    thread = threading.Thread(target=client)
    thread.start()
    while thread.is_alive():
        QCoreApplication.processEvents()
        thread.join(0.005)
    # (0.15.0-beta.15: with the service, a watcher leaving is noticed on the service's thread; the test waits for that, up
    # to 3 s, instead of assuming that twenty turns of the window's loop are enough: on a busy computer they were not)
    import time as _time

    for _ in range(150):
        QCoreApplication.processEvents()
        if not server._watchers and server._watch_timer is None:
            break
        _time.sleep(0.02)
    try:
        assert not err and got[0].get("watching") is True
        assert sum("meters" in m for m in got) == 4
        assert not server._watchers and server._watch_timer is None  # the client left: nothing keeps running
        _json.dumps(got)
    finally:
        server.close()
        engine.shutdown()


def test_the_default_window_shows_several_channels_in_one_row(qapp, tmp_path):
    """0.11.7: the default window fits a row of channels beside the mixes' master; 0.14.0-beta.2: in the console."""
    from sluice.ui_base import DEFAULT_SIZE, default_size

    win, _ = make(qapp, tmp_path, size=DEFAULT_SIZE)
    try:
        tops = {card.mapTo(win, card.rect().topLeft()).y() for card in win.console.cards[:3]}
        assert win.console._columns >= 3 and len(tops) == 1, sorted(tops)
        assert win.console.master.isVisible()
    finally:
        win.shutdown()
    assert default_size((1366, 728)) == (1326, 688)  # a smaller screen: it fits the screen instead
    assert default_size(None) == DEFAULT_SIZE


def test_a_flow_layout_wraps_and_grows_taller_as_it_narrows(qapp):
    box = QWidget()
    flow = FlowLayout(box, 10)
    for _ in range(6):
        card = QLabel("card")
        card.setFixedSize(100, 50)
        flow.addWidget(card)
    flow.addStretch(1)
    assert flow.count() == 6
    assert flow.heightForWidth(1000) == 50  # one line
    assert flow.heightForWidth(340) == 2 * 50 + 10  # three a line
    assert flow.heightForWidth(100) == 6 * 50 + 5 * 10  # one a line
    box.resize(340, 200)
    box.show()
    settle(qapp)
    tops = sorted({flow.itemAt(i).geometry().y() for i in range(6)})
    assert tops == [0, 60]
    taken = flow.takeAt(0)
    assert taken is not None and flow.count() == 5
