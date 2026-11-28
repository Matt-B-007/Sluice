# SPDX-License-Identifier: GPL-3.0-or-later
"""The bundled fonts, the desktop channel widget's spacing and the command line's lock (0.14.0-beta.2: the Tile tests are gone
with the Tile look)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from sluice import fonts
from sluice.audio_io import NullIO
from sluice.backend import MockSystem
from sluice.engine import Engine
from sluice.linker import NullLinker
from sluice.model import Mixer
from sluice.ui import MainWindow


def make(
    qapp, tmp_path, skin="tile", layout="columns", size=(1456, 860), theme="dark", recording=False, setup=None, skin_colors=True
):
    mixer = Mixer.demo()
    mixer.skin, mixer.layout, mixer.theme = skin, layout, theme
    mixer.skin_colors = skin_colors  # (these tests look at the Tile's own colours; 0.13.1 turned them off by default)
    mixer.hints_seen.append("firstrun")
    if recording:
        mixer.set_recording_mix(True)
    if setup is not None:
        setup(mixer)
    engine = Engine(mixer, MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    win = MainWindow(engine, config_file=tmp_path / "config.json")
    win.resize(*size)
    win.show()
    settle(qapp)
    return win, engine


def settle(qapp, n=6):
    for _ in range(n):
        qapp.processEvents()


# ---------------------------------------------------------------- the command line holds its lock
def test_rollback_holds_the_lock_until_the_files_are_back(tmp_path, monkeypatch, capsys):
    from sluice import __main__ as entry, update_install

    events = []

    class Lock:
        def close(self):
            events.append("released")

    monkeypatch.setattr(entry, "_acquire_lock", lambda: (events.append("locked"), Lock())[1])
    monkeypatch.setattr(update_install, "install_root", lambda: tmp_path)
    monkeypatch.setattr(update_install, "previous_version", lambda root: "0.11.3")
    monkeypatch.setattr(update_install, "rollback", lambda root: events.append("rolled back") or "0.11.3")
    assert entry.main(["--rollback"]) == 0
    assert events == ["locked", "rolled back", "released"]  # 0.11.3 dropped the lock before rolling back


def test_release_lock_closes_a_file_and_ignores_the_others(tmp_path):
    from sluice import __main__ as entry

    handle = open(tmp_path / "lock", "a+")
    entry._release_lock(handle)
    assert handle.closed
    entry._release_lock(True)  # no fcntl: nothing to close
    entry._release_lock(None)


# ---------------------------------------------------------------- raised keys
def test_the_bundled_fonts_load():
    families = fonts.load()
    assert all((fonts.FOLDER / name).is_file() for name in fonts.FILES)
    assert (fonts.FOLDER / "Inter-LICENSE.txt").is_file() and (fonts.FOLDER / "JetBrainsMono-LICENSE.txt").is_file()
    assert "Inter" in families and "JetBrains Mono" in families


def test_the_app_uses_the_bundled_fonts_whatever_the_computer_has(qapp):
    """0.12.7: GitHub's test machine (little more than DejaVu) cut "Broadcast" off where the developer's computer did not. The
    app's font and the Tile look's weights all come from Sluice's own files now."""
    from PySide6.QtGui import QFont, QFontInfo

    assert QFontInfo(qapp.font()).family() == "Inter"
    for weight, style in ((500, "Medium"), (600, "SemiBold"), (700, "Bold")):
        font = QFont("JetBrains Mono")
        font.setPixelSize(13)
        font.setWeight(QFont.Weight(weight))
        info = QFontInfo(font)
        assert info.family() == "JetBrains Mono" and info.styleName() == style, (weight, info.styleName())


@pytest.mark.parametrize("skin", ["calm"])  # 0.14.0-beta.2: one look
def test_a_channel_widget_has_no_empty_band_at_the_bottom(qapp, tmp_path, skin):
    """0.11.6: the lane widgets were a fixed 16 px (10 in Tile) taller than their lanes needed."""
    from sluice.ui_widgets import LANE_H

    win, engine = make(qapp, tmp_path, skin=skin)
    try:
        win.desktop.open("channel", channel="system")
        settle(qapp)
        widget = win.desktop.open_widgets[("channel", None, "system")]
        rows = widget._rows()
        last = rows[-1][1]
        top, bottom = widget.insets()
        assert widget.height() - last.bottom() == bottom  # just the card's padding and shadow under the last lane
        assert rows[0][1].top() - widget.header_height() == top
        assert last.height() == LANE_H
    finally:
        win.shutdown()
