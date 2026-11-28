# SPDX-License-Identifier: GPL-3.0-or-later
"""Themes: the colour sets, reading a theme file safely, the saved choice, and switching in the window."""

import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from sluice import themes
from sluice.model import Mixer

# 0.13.1: Calm shows the House Standard's colours by default ("Skin's own colours" is off), so Dark and Light are the themes' own
CALM_DARK, CALM_LIGHT = themes.DARK, themes.LIGHT


def _sheet():
    """The shared sheet (menus, dialogs, tooltips): on the application since 0.11.7."""
    from PySide6.QtWidgets import QApplication

    return QApplication.instance().styleSheet()


# ------------------------------------------------------------------- the built-in colour sets
@pytest.mark.parametrize("theme", list(themes.BUILT_IN.values()), ids=lambda t: t.id)
def test_every_built_in_theme_is_complete_and_valid(theme):
    assert set(theme.colors) == set(themes.TOKEN_NAMES)
    for name, value in theme.colors.items():
        assert themes.normalize_hex(value) == value, name  # already lower-case #rrggbb
    sheet = themes.build_style(theme.colors)
    assert "$" not in sheet  # every placeholder was filled


@pytest.mark.parametrize("theme", list(themes.BUILT_IN.values()), ids=lambda t: t.id)
def test_every_built_in_theme_is_readable(theme):
    assert themes.contrast_problems(theme.colors, strict=True) == []


def test_each_theme_looks_different():
    sheets = {t.id: themes.build_style(t.colors) for t in themes.BUILT_IN.values()}
    assert len(set(sheets.values())) == len(sheets)


def test_the_colours_with_a_fixed_meaning_are_the_same_everywhere():
    # Red on Mute and teal on Limiter must mean the same in every theme; only their shade may be tuned.
    for theme in themes.BUILT_IN.values():
        assert theme.colors["limiter"] and theme.colors["mute"]
    assert themes.BUILT_IN["dark"].colors["mute"] == "#ef5258"


def test_the_default_theme_is_dark_and_dark_is_the_new_look():
    assert themes.DEFAULT == "dark"
    assert themes.BUILT_IN["dark"].colors["bg"] == "#0c1016"  # 0.13.1: the House navy
    assert themes.BUILT_IN["dark"].colors["panel"] == "#131922"
    assert themes.BUILT_IN["dark"].colors["accent"] == "#60a5fa"  # 0.13.1: Sluice's blue


# ------------------------------------------------------------------- reading a theme file
def test_a_theme_file_only_needs_a_name_and_the_colours_it_changes():
    theme, notes = themes.parse({"name": "Moonlight", "colors": {"accent": "#7c5cff"}})
    assert theme.name == "Moonlight" and theme.base == "dark" and notes == []
    assert theme.colors["accent"] == "#7c5cff"
    assert theme.colors["bg"] == themes.DARK["bg"]  # left out: from the base theme
    light, _ = themes.parse({"name": "Paper", "base": "light", "colors": {}})
    assert light.colors["bg"] == themes.LIGHT["bg"]


def test_short_hex_values_and_capitals_are_accepted_and_normalised():
    theme, _ = themes.parse({"name": "x", "colors": {"accent": "#ABC", "bg": "#0A0B0C"}})
    assert theme.colors["accent"] == "#aabbcc" and theme.colors["bg"] == "#0a0b0c"


@pytest.mark.parametrize(
    "bad",
    [
        "red",
        "#12345",
        "#gggggg",
        "rgb(1,2,3)",
        "",
        7,
        None,
        ["#fff"],
        "#fff; } QWidget { background: url(http://x/y) }",  # an attempt to add rules to the style sheet
        "#ffffff\n} QPushButton{",
        "url(file:///etc/passwd)",
    ],
)
def test_anything_that_is_not_a_plain_hex_colour_is_refused(bad):
    with pytest.raises(themes.ThemeError):
        themes.parse({"name": "x", "colors": {"accent": bad}})


def test_a_theme_cannot_carry_anything_but_colours():
    theme, notes = themes.parse(
        {
            "name": "x",
            "colors": {"accent": "#123456", "stylesheet": "QWidget{}", "evil": "#fff"},
            "stylesheet": "QWidget { display: none }",
        }
    )
    assert "stylesheet" not in theme.colors and "evil" not in theme.colors
    assert len(notes) == 2 and all("ignored" in n for n in notes)
    sheet = themes.build_style(theme.colors)
    assert "display: none" not in sheet and "QWidget{}" not in sheet


@pytest.mark.parametrize(
    "data",
    [
        [],
        "text",
        5,
        None,
        {"name": ""},
        {"name": 5},
        {"name": "x", "base": "blue"},
        {"name": "x", "colors": []},
        {"name": "x", "colors": "#fff"},
    ],
)
def test_a_file_that_is_not_a_theme_is_refused_with_a_message(data):
    with pytest.raises(themes.ThemeError) as raised:
        themes.parse(data)
    assert str(raised.value)


def test_names_are_tidied_and_kept_short():
    theme, _ = themes.parse({"name": "  My   very   " + "long " * 30 + "theme  "})
    assert len(theme.name) <= 40 and "  " not in theme.name


def test_a_theme_named_like_a_built_in_one_gets_its_own_id():
    theme, _ = themes.parse({"name": "Dark"})
    assert theme.id == "custom:dark-custom" and themes.slug("System") == "system-custom"
    assert themes.slug("!!!") == "theme"


def test_load_file_reads_json_and_names_unnamed_themes_after_the_file(tmp_path):
    path = tmp_path / "ocean-blue.json"
    path.write_text(json.dumps({"colors": {"accent": "#00aaff"}}))
    theme, _ = themes.load_file(path)
    assert theme.name == "Ocean Blue"


def test_load_file_refuses_damaged_huge_and_missing_files(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    with pytest.raises(themes.ThemeError):
        themes.load_file(bad)
    huge = tmp_path / "huge.json"
    huge.write_text(json.dumps({"name": "x", "pad": "a" * (themes.MAX_FILE_BYTES + 10)}))
    with pytest.raises(themes.ThemeError, match="too large"):
        themes.load_file(huge)
    with pytest.raises(themes.ThemeError):
        themes.load_file(tmp_path / "missing.json")


# ------------------------------------------------------------------- contrast
def test_contrast_ratio_matches_the_usual_definition():
    assert themes.contrast_ratio("#000000", "#ffffff") == pytest.approx(21.0)
    assert themes.contrast_ratio("#777777", "#777777") == pytest.approx(1.0)


def test_unreadable_text_is_reported_in_plain_words():
    theme, _ = themes.parse({"name": "x", "colors": {"text": "#232830", "panel": "#232830"}})
    problems = themes.contrast_problems(theme.colors)
    assert any("channel strips" in p for p in problems)
    assert all("contrast" in p for p in problems)


def test_a_theme_that_only_changes_the_accent_is_still_readable():
    theme, _ = themes.parse({"name": "x", "colors": {"accent": "#ff00ff"}})
    assert themes.contrast_problems(theme.colors) == []


# ------------------------------------------------------------------- the folder of imported themes
def test_imported_themes_are_stored_listed_and_removed(tmp_path):
    folder = tmp_path / "themes"
    theme, _ = themes.parse({"name": "Moonlight", "colors": {"accent": "#7c5cff"}})
    stored = themes.save_custom(theme, folder)
    assert stored.id == "custom:moonlight" and (folder / "moonlight.json").is_file()
    listed = themes.custom_themes(folder)
    assert [t.id for t in listed] == ["custom:moonlight"] and listed[0].colors["accent"] == "#7c5cff"
    assert themes.resolve("custom:moonlight", True, folder).name == "Moonlight"
    assert themes.remove_custom("custom:moonlight", folder) and themes.custom_themes(folder) == []


def test_importing_the_same_name_again_replaces_it(tmp_path):
    folder = tmp_path / "themes"
    for accent in ("#111111", "#222222"):
        theme, _ = themes.parse({"name": "Same", "colors": {"accent": accent}})
        themes.save_custom(theme, folder)
    listed = themes.custom_themes(folder)
    assert len(listed) == 1 and listed[0].colors["accent"] == "#222222"


def test_a_stored_theme_can_be_exported_and_imported_again_unchanged(tmp_path):
    original = themes.BUILT_IN["synthwave"]
    path = tmp_path / "out.json"
    path.write_text(json.dumps(themes.export_dict(themes.Theme("custom:x", "Mine", "dark", original.colors))))
    again, notes = themes.load_file(path)
    assert notes == [] and again.colors == original.colors and again.name == "Mine"


def test_removing_a_theme_can_never_reach_outside_the_folder(tmp_path):
    folder = tmp_path / "themes"
    folder.mkdir()
    outside = tmp_path / "precious.json"
    outside.write_text("{}")
    for sneaky in ("custom:../precious", "custom:..", "custom:", "custom:/etc/passwd", "custom:.hidden", "dark", ""):
        assert not themes.remove_custom(sneaky, folder)
    assert outside.exists()


def test_a_damaged_file_in_the_folder_is_skipped(tmp_path):
    folder = tmp_path / "themes"
    folder.mkdir()
    (folder / "broken.json").write_text("{nope")
    (folder / "fine.json").write_text(json.dumps({"name": "Fine"}))
    (folder / "notes.txt").write_text("hello")
    assert [t.name for t in themes.custom_themes(folder)] == ["Fine"]
    assert themes.custom_themes(tmp_path / "nowhere") == [] and themes.custom_themes(None) == []


def test_the_folder_is_capped_so_a_crowded_one_cannot_slow_the_menu(tmp_path):
    folder = tmp_path / "themes"
    folder.mkdir()
    for i in range(themes.MAX_CUSTOM + 15):
        (folder / f"t{i:03d}.json").write_text(json.dumps({"name": f"T{i}"}))
    assert len(themes.custom_themes(folder)) == themes.MAX_CUSTOM


# ------------------------------------------------------------------- which theme a saved choice means
def test_resolve_follows_the_system_and_falls_back_to_dark(tmp_path):
    assert themes.resolve("system", system_dark=True).id == "dark"
    assert themes.resolve("system", system_dark=False).id == "light"
    assert themes.resolve("synthwave").id == "synthwave"
    for unknown in ("nonsense", "", "custom:missing", None, 5):
        assert themes.resolve(unknown, True, tmp_path).id == "dark"


def test_the_theme_is_saved_with_the_settings_and_junk_is_ignored():
    mixer = Mixer.default()
    assert mixer.theme == "dark"
    mixer.theme = "synthwave"
    assert Mixer.from_dict(mixer.to_dict()).theme == "synthwave"
    for junk in (5, None, "", "x" * 200, ["dark"]):
        data = Mixer.default().to_dict()
        data["theme"] = junk
        assert Mixer.from_dict(data).theme == "dark"
    old = Mixer.default().to_dict()
    del old["theme"]  # settings saved by an older version
    assert Mixer.from_dict(old).theme == "dark"


# ------------------------------------------------------------------- in the window
pytest.importorskip("PySide6")


from sluice.audio_io import NullIO  # noqa: E402
from sluice.backend import MockSystem  # noqa: E402
from sluice.engine import Engine  # noqa: E402
from sluice.linker import NullLinker  # noqa: E402
from sluice.ui import MainWindow  # noqa: E402


@pytest.fixture
def win(qapp, tmp_path):
    system = MockSystem()
    system.add_demo_streams()
    engine = Engine(Mixer.demo(), system, NullIO(realtime=False), NullLinker())
    engine.start()
    window = MainWindow(engine, config_file=tmp_path / "config.json")
    yield window
    window.shutdown()
    themes.set_current(themes.DARK)


def _theme_menu(win):
    view = next(m for m in win.action_groups if m.title().replace("&", "") == "Window")
    menu = next(a.menu() for a in view.actions() if a.menu() and a.text().replace("&", "") == "Theme")
    win._fill_theme_menu()
    return menu


def _write(path, **data):
    path.write_text(json.dumps(data))
    return path


def test_the_window_tick_sends_the_heartbeat(win, monkeypatch):
    from sluice import logs

    beats = []
    monkeypatch.setattr(logs, "heartbeat", lambda: beats.append(1))
    win._tick_engine()
    assert beats == [1]


def test_a_retired_pack_theme_whose_file_is_gone_falls_back_to_the_closest_built_in(tmp_path):
    assert themes.resolve("custom:ocean", folder=tmp_path).id == "dark"  # 0.13.1: Midnight Blue retired
    assert themes.resolve("custom:cassette", folder=tmp_path).id == "paper"
    assert themes.resolve("custom:halloween", folder=tmp_path).id == "dark"  # 0.13.1: Amber Console retired
    assert themes.resolve("custom:something-else", folder=tmp_path).id == themes.DEFAULT


def test_a_retired_pack_theme_that_was_imported_keeps_working(tmp_path):
    theme = themes.Theme("x", "Ocean", "dark", dict(themes.BUILT_IN["dark"].colors, accent="#00ccdd"))
    themes.save_custom(theme, tmp_path)
    assert themes.resolve("custom:ocean", folder=tmp_path).colors["accent"] == "#00ccdd"
