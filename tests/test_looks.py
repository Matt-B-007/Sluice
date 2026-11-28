# SPDX-License-Identifier: GPL-3.0-or-later
"""The Look setting (shapes and sizes of the window, apart from the colour theme)."""

import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from sluice import themes
from sluice.model import Mixer


def test_every_theme_builds_a_complete_style_sheet_in_every_look():
    for theme in themes.BUILT_IN.values():
        for skin in themes.SKINS:
            sheet = themes.build_style(theme.colors, skin)
            assert sheet.strip() and "$" not in sheet.replace("$$", ""), (theme.id, skin)


def test_an_unknown_look_falls_back_to_the_default():
    assert themes.valid_skin("original") == themes.DEFAULT_SKIN  # 0.12.0: retired
    assert themes.valid_skin("nexus9") == themes.DEFAULT_SKIN and themes.valid_skin(None) == themes.DEFAULT_SKIN
    assert themes.build_style(themes.DARK, "nexus9") == themes.build_style(themes.DARK, "calm")


def test_the_look_is_saved_and_read_back_and_a_bad_value_is_ignored():
    mixer = Mixer.default() if hasattr(Mixer, "default") else Mixer([], [])
    assert mixer.skin == "calm"
    mixer.skin = "tile"
    data = json.loads(json.dumps(mixer.to_dict()))
    assert data["skin"] == "tile" and "look" not in data and "widget_look" not in data  # 0.12.3: the old keys are gone
    assert Mixer.from_dict(data).skin == "tile"
    old = {k: v for k, v in data.items() if k not in ("skin", "widget_skin", "skin_colors")}
    old["look"] = "tile"
    assert Mixer.from_dict(old).skin == "tile"  # settings written by 0.11 still load
    old["look"], old["widget_look"] = "original", "original"  # 0.12.0: the Original skin is retired: such settings show Calm
    assert Mixer.from_dict(old).skin == "calm" and Mixer.from_dict(old).widget_skin == "calm"
    data["skin"] = "sparkly"
    assert Mixer.from_dict(data).skin == "calm"
    del data["skin"]
    assert Mixer.from_dict(data).skin == "calm"


# ----------------------------------------------------------------------------- the window
import pytest  # noqa: E402

pytest.importorskip("PySide6")

from sluice.audio_io import NullIO  # noqa: E402
from sluice.backend import MockSystem  # noqa: E402
from sluice.engine import Engine  # noqa: E402
from sluice.linker import NullLinker  # noqa: E402
from sluice.ui import MainWindow  # noqa: E402


@pytest.fixture
def rig(qapp, tmp_path):
    engine = Engine(Mixer.demo(), MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    win = MainWindow(engine, config_file=tmp_path / "config.json")
    win.show()
    yield win, engine
    win.shutdown()


def test_the_engine_checks_devices_less_often_while_the_window_is_hidden(rig):
    win, engine = rig
    from sluice.engine import REFRESH_SECONDS

    win.show()
    win._window_state_changed()
    assert engine.refresh_seconds == REFRESH_SECONDS
    win.hide()
    win._window_state_changed()
    assert engine.refresh_seconds > REFRESH_SECONDS
    win.show()
    win._window_state_changed()
    assert engine.refresh_seconds == REFRESH_SECONDS


def test_an_older_rust_engine_is_noticed_and_a_newer_or_missing_one_is_not():
    from sluice import spectral

    assert spectral.rust_is_older("0.9.6", "0.10.1")
    assert spectral.rust_is_older("0.10.0", "0.10.1")
    assert not spectral.rust_is_older("0.10.1", "0.10.1")
    assert not spectral.rust_is_older("0.11.0", "0.10.1")
    assert not spectral.rust_is_older("", "0.10.1")  # no Rust at all is not "older"


def test_nexus_and_glass_were_retired_and_saved_choices_show_the_closest_skin(tmp_path):
    """0.13.1 (House Standard): two skins are kept, Calm and Tile; there is no blur. A saved Nexus shows Tile, Glass shows Calm,
    for the window and for the desktop widgets."""
    from sluice import themes
    from sluice.model import Mixer

    assert set(themes.SKINS) == {"calm", "tile"}
    assert themes.valid_skin("nexus") == "tile" and themes.valid_skin("glass") == "calm"
    data = Mixer.demo().to_dict()
    data["widget_skin"] = "glass"
    assert Mixer.from_dict(data).widget_skin == "calm"
    data["widget_skin"] = "nexus"
    assert Mixer.from_dict(data).widget_skin == "tile"
