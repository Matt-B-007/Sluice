# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.8: nothing in the top row moves when you mute, when it crackles or when a warning comes; the On Air panel opens
from the window and with a middle-click on the tray icon (which is there whenever the desktop has a tray); one name, "Hear my
stream"; the report reads each microphone input on its own; device rates come from PipeWire's format."""

import time

import numpy as np
import pytest

from sluice import doubled, health, report
from sluice.audio_io import NullIO
from sluice.backend import MockSystem
from sluice.engine import Engine
from sluice.linker import NullLinker
from sluice.model import STREAM, Mixer


@pytest.fixture
def win(qapp, tmp_path):
    from sluice.ui import MainWindow

    system = MockSystem()
    system.add_demo_streams()
    engine = Engine(Mixer.demo(), system, NullIO(realtime=False), NullLinker())
    engine.start()
    engine.apply_rules(1.0)
    window = MainWindow(engine, config_file=tmp_path / "config.json")
    window.resize(1680, 860)
    window.show()
    for _ in range(5):
        qapp.processEvents()
    yield window
    window.shutdown()
    engine.shutdown()


def _places(window):
    you = window.console.you
    return {
        "mic panel": you.mic_panel.geometry().getRect(),
        "voice chain": you.chain_panel.geometry().getRect(),
        "audio health": you.health.geometry().getRect(),
        "show switch": window.layout_frame.geometry().getRect(),
        "needs button": window.needs_button.geometry().getRect(),
        "cards": window.console.scroll.geometry().getRect(),
        "master": window.console.master.geometry().getRect(),
    }


def test_nothing_moves_when_you_mute_it_crackles_or_a_warning_comes(win, qapp):
    """A beta report: muting the mic ("LIVE ON STREAM" -> "MUTED") slid the voice chain 57 px; the Fix button made Audio health
    15 px taller; "▲ 2 need a look" pushed the Show switch over."""
    engine = win.engine
    before = _places(win)
    win.toggle_mic_mute()
    engine.crackles.update(engine.crackles._seen + 3, time.monotonic())
    win.console.you.health.refresh(force=True)
    engine.raw_mic = {"OBS" + doubled.MISSING_KEY: "x", "OBS" + doubled.LOOP_KEY: "y"}
    engine.raw_info = {}
    win.update_needs()
    engine.set_master_mute(STREAM, True)
    win.console.sync()
    for _ in range(5):
        qapp.processEvents()
    assert win.console.you.mic_title.text() == "MUTED" and win.console.you.health.fix.isVisible()
    assert "need a look" in win.needs_button.text()
    assert _places(win) == before


def test_the_on_air_panel_opens_from_the_window(win, qapp):
    assert win.on_air_button.isVisible() and win.on_air_action.shortcut().toString() == "Ctrl+Shift+O"
    win.on_air_button.click()
    qapp.processEvents()
    panel = win._popover
    assert panel is not None and panel.isVisible()
    assert panel.hear.text() == "Hear my stream" and panel.mute.text() == "Mute stream" and panel.mute.tone == "cast"
    assert panel.mic_title.text() == "LIVE ON STREAM"
    win.engine.set_master_mute(STREAM, True)
    panel.sync()
    assert panel.mute.tone == "danger" and "STREAM MUTED" in panel.air.text()
    win.engine.set_master_mute(STREAM, False)
    panel.hide()


def test_the_tray_icon_is_there_whatever_closing_does_and_a_middle_click_opens_the_panel(win, qapp, monkeypatch):
    from PySide6.QtWidgets import QSystemTrayIcon

    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))
    win.engine.mixer.close_action = "minimize"
    win._update_tray()
    assert win._tray is not None
    opened = []
    monkeypatch.setattr(win, "toggle_on_air_panel", lambda anchor=None: opened.append(True))
    win.engine.mixer.tray_click = "window"
    win._on_tray_activated(QSystemTrayIcon.ActivationReason.MiddleClick)
    assert opened == [True]


def test_hear_my_stream_has_one_name():
    import pathlib

    src = pathlib.Path(report.__file__).parent
    for path in src.glob("ui_*.py"):
        text = path.read_text(encoding="utf-8")
        for old in ('"Hear Broadcast"', '"Hear broadcast"', '"Monitoring"', '"&Hear Broadcast"'):
            assert old not in text, (path.name, old)


# ---------------------------------------------------------------- the report
def test_an_input_that_carries_data_does_not_spoil_the_others():
    """A beta.7 report still read "-0 dB": an input that is not sound made Sluice read every input as whole numbers."""
    frames = np.zeros((4800, 6), dtype=np.float32)
    frames[:, 0] = 0.001 * np.sin(np.arange(4800))  # -60 dB: your voice, quietly
    frames[:, 4] = 3.0e9  # an input that is not sound at all
    frames[:, 5] = np.nan
    samples, how, data = report._samples_by_input(frames.tobytes(), 6)
    assert "f32" in how and data == [4, 5] and "2 inputs carry data" in how
    text = report.input_levels("elgato", 6, popen=_fake(frames.tobytes()))
    assert text.splitlines()[0].split()[1] == "-60" and "data / data" in text


def _fake(data):
    class Fake:
        def __init__(self, *_a, **_k):
            pass

        def communicate(self, timeout=None):
            return data, b""

    return Fake


def test_device_rates_come_from_pipewires_format():
    text = "37\tstereo_elgato\tPipeWire\tfloat32le 2ch 48000Hz\tSUSPENDED\n70\tmic\tPipeWire\ts24le 2ch 44100Hz\tIDLE\n"
    assert health.parse_pactl_rates(text) == {"stereo_elgato": 48000, "mic": 44100}
    rates = health.device_rates(1e9, run=lambda kind: text if kind == "sinks" else "")
    assert rates["mic"] == 44100
