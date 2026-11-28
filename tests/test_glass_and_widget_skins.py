# SPDX-License-Identifier: GPL-3.0-or-later
"""The desktop widgets' own skin and theme (0.11.6; the Glass skin and its KDE blur were retired in 0.13.1)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

pytest.importorskip("PySide6")

from sluice import themes  # noqa: E402
from sluice.audio_io import NullIO  # noqa: E402
from sluice.backend import MockSystem  # noqa: E402
from sluice.engine import Engine  # noqa: E402
from sluice.linker import NullLinker  # noqa: E402
from sluice.model import Mixer  # noqa: E402
from sluice.ui import MainWindow  # noqa: E402


def make(qapp, tmp_path, skin="calm", theme="dark"):
    mixer = Mixer.demo()
    mixer.skin, mixer.theme = skin, theme
    mixer.hints_seen.append("firstrun")
    engine = Engine(mixer, MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    win = MainWindow(engine, config_file=tmp_path / "config.json")
    win.resize(1456, 860)
    win.show()
    for _ in range(4):
        qapp.processEvents()
    return win, engine


def test_dressed_as_swaps_the_skin_and_colours_and_puts_them_back():
    themes.set_skin("calm")
    themes.set_current(dict(themes.DARK))
    before = (themes.current_skin(), themes.color("panel"), themes.generation())
    light = themes.skin_colors(themes.BUILT_IN["light"], "tile")
    with themes.dressed_as("tile", light):
        assert themes.current_skin() == "tile" and themes.color("panel") == light["panel"]
        inside = themes.generation()
        assert inside < 0 and inside != before[2]
    assert (themes.current_skin(), themes.color("panel"), themes.generation()) == before
    with themes.dressed_as("tile", light):
        assert themes.generation() == inside  # the same skin and colours keep the same number (caches keep their entry)
    with themes.dressed_as(None, None):
        assert themes.generation() == before[2]
