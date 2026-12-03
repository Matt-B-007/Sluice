# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.7: the Headphones and Stream blocks fit the window, dials keep their text size, only what leaves your stream is
red, the limiter light waits for the limiter, the report reads microphones right and has Audio health and Needs a look, and
Report a problem opens at once."""

import time

import numpy as np
import pytest

from sluice import health, report
from sluice import ui_hud as hud
from sluice.audio_io import NullIO
from sluice.backend import MockSystem
from sluice.engine import Engine
from sluice.linker import NullLinker
from sluice.model import MONITOR, STREAM, Mixer


def _window(qapp, tmp_path, size):
    from sluice.ui import MainWindow

    system = MockSystem()
    system.add_demo_streams()
    engine = Engine(Mixer.demo(), system, NullIO(realtime=False), NullLinker())
    engine.start()
    engine.apply_rules(1.0)
    window = MainWindow(engine, config_file=tmp_path / "config.json")
    window.resize(*size)
    window.show()
    for _ in range(5):
        qapp.processEvents()
    return window, engine


@pytest.mark.parametrize("size", [(1680, 860), (1000, 680), (1680, 1100), (1280, 760)])
def test_both_master_blocks_fit_the_window(qapp, tmp_path, size):
    """beta.6's column was 673 px high: in an 860 px window the Stream block was below the edge, at 1000x680 out of sight."""
    window, engine = _window(qapp, tmp_path, size)
    try:
        console = window.console
        viewport = console.master_scroll.viewport()
        for mix_id in (MONITOR, STREAM):
            for widget in (console.master.mutes[mix_id], console.master.dials[mix_id]):
                top = widget.mapTo(viewport, widget.rect().topLeft())
                assert top.y() >= 0 and top.y() + widget.height() <= viewport.height(), (size, mix_id, console.master.mode)
        assert console.master_scroll.verticalScrollBar().maximum() == 0
    finally:
        window.shutdown()
        engine.shutdown()


def test_a_dial_draws_its_text_at_the_normal_size_whatever_text_size_says():
    hud.set_text_size("larger")
    try:
        assert hud.hud_font(20).pixelSize() == 26
        with hud.unscaled():
            assert hud.hud_font(20).pixelSize() == 20
        assert hud.hud_font(20).pixelSize() == 26
    finally:
        hud.set_text_size("normal")


def test_only_what_leaves_your_stream_is_red(qapp, tmp_path):
    window, engine = _window(qapp, tmp_path, (1456, 860))
    try:
        mic = next(c for c in window.console.cards if c.channel.id == "mic")
        engine.mixer.channel("mic").mutes[MONITOR] = True
        engine.mixer.channel("mic").mutes[STREAM] = True
        mic.sync()
        assert mic.mutes[MONITOR].tone != "danger" and mic.mutes[STREAM].tone == "danger"
        from sluice.ui_console import CALM_MUTE

        assert mic.dials[MONITOR].mute_color == CALM_MUTE and mic.dials[STREAM].mute_color == hud.MUTE
        engine.mixer.channel("mic").mutes[STREAM] = False
        engine.set_master_mute(MONITOR, True)
        window.console.master.sync()
        assert window.console.master.mutes[MONITOR].tone != "danger"
        assert window.console.master.blocks[MONITOR].edge == hud.LISTEN
        engine.set_master_mute(MONITOR, False)
    finally:
        window.shutdown()
        engine.shutdown()


def test_the_limiter_light_waits_for_the_limiter():
    w = health.LevelWatch()
    for i in range(20):
        w.push(0.86, i * 0.05)  # -1.3 dB: loud, but under the limiter's -1 dB
    assert w.state(True, 1.0) == "ok"
    w.push(0.9, 1.02)
    assert w.state(True, 1.02) == "ok"  # one peak
    w.push(0.9, 1.04)
    assert w.state(True, 1.04) == "limit"


# ---------------------------------------------------------------- the report's microphone levels
def test_floats_with_one_odd_value_are_still_read_as_floats():
    """A beta.6 report: one odd value made Sluice read real floats as whole numbers, and every input with sound said -0 dB."""
    frames = np.full((4800, 4), 0.0, dtype=np.float32)
    frames[:, 0] = 0.01 * np.sin(np.arange(4800))  # -40 dB
    frames[10, 2] = np.nan
    frames[11, 3] = 1e30
    samples, how = report._samples(frames.tobytes(), 4)
    assert "f32" in how and "2 odd values set aside" in how
    assert 20 * np.log10(np.abs(samples[:, 0]).max()) == pytest.approx(-40, abs=0.5)
    assert np.abs(samples[:, 2:]).max() == 0.0


def test_whole_numbers_are_still_found():
    values = (np.sin(np.arange(4800)) * 0.25 * 2**31).astype("<i4")
    samples, how = report._samples(values.tobytes(), 2)
    assert "s32" in how and np.abs(samples).max() == pytest.approx(0.25, abs=0.01)


def test_a_reading_that_disagrees_with_the_card_says_so():
    loud = np.full((4800, 2), -0.99, dtype=np.float32).tobytes()

    class Fake:
        def __init__(self, *_a, **_k):
            pass

        def communicate(self, timeout=None):
            return loud, b""

    text = report.input_levels("dev", 2, popen=Fake, meter=0.01)
    assert "do not match the card's meter" in text


def test_the_settings_section_can_be_taken_out_without_gathering_again():
    text = "a\n===== Settings (x) =====\n{secret}\n\n===== Next =====\nb\n"
    out = report.without_settings(text)
    assert "secret" not in out and "left out" in out and "===== Next =====\nb" in out


# ---------------------------------------------------------------- Report a problem
def test_report_a_problem_opens_at_once_and_gathers_once(qapp, tmp_path, monkeypatch):
    window, engine = _window(qapp, tmp_path, (1456, 860))
    calls = []
    real = report.build_report

    def slow(*args, **kwargs):
        calls.append(kwargs.get("snapshot") is not None)
        time.sleep(0.4)
        return real(*args, **kwargs)

    monkeypatch.setattr(report, "build_report", slow)
    monkeypatch.setattr(report, "input_levels", lambda *a, **k: "(skipped in the test)")
    import importlib

    for name in ("sluice.diagnose", "sluice.ui_report"):  # (imported first, so only the opening is timed)
        importlib.import_module(name)

    report.take_snapshot()
    try:
        started = time.monotonic()
        window.open_report_dialog()
        dialog = window.report_dialog
        assert time.monotonic() - started < 0.35 and dialog.isVisible()  # open before the report is gathered
        assert "Gathering" in dialog.preview.toPlainText() and not dialog.save_button.isEnabled()
        dialog.wait()
        qapp.processEvents()
        assert dialog.save_button.isEnabled() and "Audio health" in dialog.preview.toPlainText()
        assert "Needs a look" in dialog.preview.toPlainText()
        dialog.settings_box.setChecked(True)
        dialog.settings_box.setChecked(False)
        dialog.save_to(tmp_path / "r.txt")
        dialog.copy()
        assert calls == [True]  # gathered once, in the background, from the window's snapshot
        assert "left out" in (tmp_path / "r.txt").read_text(encoding="utf-8")
        dialog.close()
    finally:
        window.shutdown()
        engine.shutdown()
