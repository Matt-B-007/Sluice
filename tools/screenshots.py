#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Make the README screenshots from the demo mixer, with the meters showing some sound (0.14.0: the console look).

QT_QPA_PLATFORM=offscreen python3 tools/screenshots.py   # docs/screenshot.png, clean.png, effects.png, popover.png, appearance.png
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

SOUND = {"game": 0.7, "chat": 0.45, "music": 0.55, "browser": 0.3, "mic": 0.6, "system": 0.1}


def _window(app):
    from sluice.audio_io import NullIO
    from sluice.backend import MockSystem
    from sluice.engine import Engine
    from sluice.linker import NullLinker
    from sluice.model import Mixer
    from sluice.ui import MainWindow

    mixer = Mixer.demo()
    mixer.hints_seen.append("firstrun")
    engine = Engine(mixer, MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    window = MainWindow(engine, None)
    window.meter_timer.stop()
    window.resize(1440, 900)
    window.show()
    return window, engine


def _sound(app, window, engine, frames: int = 40) -> None:
    from sluice.ui_dial import Dial

    for i in range(frames):
        levels = {}
        for channel in engine.mixer.channels:
            base = SOUND.get(channel.id, 0.4)
            wobble = 0.55 + 0.45 * abs(math.sin(i * 0.7 + len(channel.id)))
            for mix in engine.mixer.mixes:
                levels[f"ch:{channel.id}:{mix.id}"] = base * wobble
        for mix in engine.mixer.mixes:
            levels[f"mix:{mix.id}"] = 0.7 * (0.6 + 0.4 * abs(math.sin(i)))
        for channel in engine.mixer.channels:  # 0.15.0-beta.12: the voice chain's band and its IN and OUT meters
            if channel.devices:
                levels[f"in:{channel.id}"] = 0.45 + 0.1 * abs(math.sin(i * 0.5))
                levels[f"fx:{channel.id}"] = 0.22 + 0.04 * abs(math.sin(i * 0.5))
        window.console.push(levels)
        window.console.you._chain_at = 0.0
        for dial in window.findChildren(Dial):
            dial._last_step = dial._last_frame = 0.0
        app.processEvents()


def main() -> None:
    from sluice import fonts

    app = QApplication.instance() or QApplication(sys.argv)
    fonts.install(app)
    out = ROOT / "docs"
    window, engine = _window(app)
    _sound(app, window, engine)
    window.say("Ready")
    window.grab().save(str(out / "screenshot.png"))
    window.set_look("clean")  # 0.15.0-beta.12: the Clean look as well
    _sound(app, window, engine)
    window.say("Ready")
    window.grab().save(str(out / "clean.png"))
    window.set_look("console")
    _sound(app, window, engine, 5)
    from sluice.ui_effects import EffectsDialog

    mic = next(c for c in engine.mixer.channels if c.devices)
    dialog = EffectsDialog(engine, mic, window)
    dialog.resize(1200, 900)
    dialog.show()
    for row in range(dialog.list.count()):
        if "Gate" in dialog.list.item(row).text():
            dialog.list.setCurrentRow(row)
    for _ in range(5):
        app.processEvents()
    dialog.grab().save(str(out / "effects.png"))
    dialog.close()
    from sluice.ui_popover import TrayPopover

    popover = TrayPopover(window)
    popover.show_near()
    for i in range(20):
        for slider in popover.sliders.values():
            slider.push(0.3 + 0.3 * abs(math.sin(i)))
        popover.ring._last = 0
        popover.ring.push(0.6)
        app.processEvents()
    popover.grab().save(str(out / "popover.png"))
    popover.hide()
    window.open_settings("Appearance")
    settings = window.settings_window
    settings.resize(1280, 860)
    for _ in range(15):
        settings.appearance._tick()
        app.processEvents()
    settings.grab().save(str(out / "appearance.png"))
    window.shutdown()
    print("docs: screenshot.png, clean.png, effects.png, popover.png, appearance.png")


if __name__ == "__main__":
    main()
