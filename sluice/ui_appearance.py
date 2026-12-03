# SPDX-License-Identifier: GPL-3.0-or-later
"""0.14.0: Settings > Appearance's two choices for the console look: the accent colour (one of six) and the dial readout (sixteen
live styles: one on every dial, each channel its own, or chosen by channel type). The previews move with a made-up voice while the
page is open, so each style can be judged before it is chosen."""

from __future__ import annotations

import random

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from . import ui_hud as hud
from . import ui_readouts as readouts
from .flow import FlowLayout
from .ui_dial import Dial


def _arrow_keys(button, event) -> bool:
    """The arrow keys move between the accents (and around the readout grid); Space or Enter picks, as on any button."""
    if button.nav is None:
        return False
    target = button.nav(button, event.key())
    if target is None:
        return False
    target.setFocus(Qt.FocusReason.TabFocusReason)
    return True


# 0.14.0-beta.5: smaller, so the page fits the Settings window at Sluice's smallest size (1000 × 680) without scrolling sideways
TILE_MIN_W = 104
PREVIEW_SIZE = 170


class AccentButton(QPushButton):
    """One accent: a lit square in its colour and its name."""

    def __init__(self, key: str) -> None:
        super().__init__()
        self.key = key
        self.name, self.color = hud.ACCENTS[key]
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(40)
        self.setMinimumWidth(96)
        self.setAccessibleName(f"{self.name} accent")
        self.setToolTip(f"Use {self.name} as the accent colour")
        self.nav = None  # (button, key) -> the button the arrow key moves to, set by the picker
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if not _arrow_keys(self, event):
            super().keyPressEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = hud.chamfer(r, 7)
        on = self.isChecked()
        fill = hud.qcolor(self.color, 0.12) if on else QColor(hud.PANEL)
        p.fillPath(path, fill)
        if on and not hud.reduce():
            p.setPen(QPen(hud.qcolor(self.color, 0.3), 4))
            p.drawPath(path)
        p.setPen(QPen(QColor(self.color if on else hud.EDGE), 1))
        p.drawPath(path)
        hud.square_light(p, QPointF(r.left() + 18, r.center().y()), 12, self.color)
        p.setFont(hud.hud_font(10.5, 700, 18))
        p.setPen(QColor(hud.TEXT if on else hud.TEXT2))
        p.drawText(r.adjusted(32, 0, 0, 0), int(Qt.AlignmentFlag.AlignVCenter), self.name.upper())
        if self.hasFocus():
            p.setPen(QPen(QColor(hud.TEXT), 1, Qt.PenStyle.DotLine))
            p.drawPath(hud.chamfer(r.adjusted(3, 3, -3, -3), 5))
        p.end()


class ReadoutTile(QPushButton):
    """One readout style, live, with its letter and name."""

    def __init__(self, letter: str, state: readouts.ReadoutState) -> None:
        super().__init__()
        self.letter = letter
        self.state = state
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(92)
        self.setMinimumWidth(TILE_MIN_W)
        self.setAccessibleName(f"{readouts.NAMES[letter]} readout")
        self.nav = None
        self.setToolTip(readouts.BLURBS[letter])
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(170, 92)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if not _arrow_keys(self, event):
            super().keyPressEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = hud.chamfer(r, 7)
        on = self.isChecked()
        accent = hud.accent()
        p.fillPath(path, hud.qcolor(accent, 0.1) if on else QColor(hud.PANEL))
        p.setPen(QPen(QColor(accent if on else hud.EDGE), 1))
        p.drawPath(path)
        p.setFont(hud.mono_font(10, 500))
        p.setPen(QColor(accent))
        p.drawText(QRectF(r.left() + 10, r.top() + 6, 14, 16), int(Qt.AlignmentFlag.AlignVCenter), self.letter)
        p.setPen(QColor(hud.TEXT))
        room = QRectF(r.left() + 26, r.top() + 6, r.width() - 50, 16)
        text = readouts.NAMES[self.letter].upper()
        for size, spacing in ((10.5, 16), (9.5, 8), (8.5, 4)):  # 0.14.0-beta.5: smaller, then cut short, never clipped
            p.setFont(hud.hud_font(size, 700, spacing))
            if p.fontMetrics().horizontalAdvance(text) <= room.width():
                break
        text = p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(room.width()))
        p.drawText(room, int(Qt.AlignmentFlag.AlignVCenter), text)
        box = QRectF(r.right() - 18, r.top() + 10, 8, 8)
        p.setPen(QPen(QColor(accent), 1))
        p.setBrush(QColor(accent) if on else Qt.BrushStyle.NoBrush)
        p.drawRect(box)
        well = QRectF(r.left() + 8, r.top() + 28, r.width() - 16, r.height() - 36)
        p.fillRect(well, hud.qcolor("#07090c", 0.6))
        readouts.draw(p, well.adjusted(6, 4, -6, -4), self.letter, self.state, hud.LISTEN)
        if self.hasFocus():
            p.setPen(QPen(QColor(hud.TEXT), 1, Qt.PenStyle.DotLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(hud.chamfer(r.adjusted(3, 3, -3, -3), 5))
        p.end()


class AppearancePicker(QWidget):
    """The accent row and the dial readout chooser, with a live preview dial."""

    def __init__(self, window) -> None:
        super().__init__()
        self.window_ = window
        self.state = readouts.ReadoutState(7)
        self._voice = 0.5
        self.target = None  # the channel being set ("each its own")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.accent_buttons: dict = {}
        for key in hud.ACCENTS:
            button = AccentButton(key)
            button.clicked.connect(lambda _c=False, key=key: self._pick_accent(key))
            row.addWidget(button)
            self.accent_buttons[key] = button
            button.nav = self._accent_neighbour
        self.accent_row = QWidget()
        self.accent_row.setLayout(row)
        self.readout_area = QWidget()
        body = QHBoxLayout(self.readout_area)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(18)
        left = QVBoxLayout()
        left.setSpacing(10)
        self.mode = hud.Segmented(
            [("all", "Every channel"), ("each", "Each its own"), ("auto", "Auto by type")], "auto", height=34
        )
        for key, tip in (
            ("all", "One readout style on every dial"),
            ("each", "A readout style for each channel: pick a channel, then a style"),
            ("auto", "Sluice picks by channel: a heartbeat for voices, warp rings for games, a spectrum for music"),
        ):
            self.mode.buttons[key].setToolTip(tip)
        self.mode.chosen.connect(self._pick_mode)
        left.addWidget(self.mode)
        # 0.14.0-beta.5: the channel buttons wrap onto a second line (in one row, with the tiles and the preview, the page needed
        # scrolling sideways at the smallest window size)
        self.channels_row = FlowLayout(None, 6)
        left.addLayout(self.channels_row)
        self.help = QLabel("")
        self.help.setWordWrap(True)
        self.help.setObjectName("hint")
        left.addWidget(self.help)
        grid = QGridLayout()
        grid.setSpacing(8)
        self.tiles: dict = {}
        for i, letter in enumerate(readouts.LETTERS):
            tile = ReadoutTile(letter, self.state)
            tile.clicked.connect(lambda _c=False, letter=letter: self._pick_style(letter))
            grid.addWidget(tile, i // 4, i % 4)
            self.tiles[letter] = tile
            tile.nav = self._tile_neighbour
        left.addLayout(grid)
        body.addLayout(left, 1)
        side = QVBoxLayout()
        side.setSpacing(8)
        self.preview_for = QLabel("")
        self.preview_for.setObjectName("hint")
        side.addWidget(self.preview_for)
        self.preview = Dial("Listen", hud.LISTEN, size=PREVIEW_SIZE)
        self.preview.set_db(-9.8)
        self.preview.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        side.addWidget(self.preview, 0, Qt.AlignmentFlag.AlignHCenter)
        self.preview_name = QLabel("")
        self.preview_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_name.setStyleSheet(f"font-family: 'Chakra Petch'; font-size: 17px; font-weight: 700; color: {hud.TEXT};")
        side.addWidget(self.preview_name)
        self.preview_blurb = QLabel("")
        self.preview_blurb.setWordWrap(True)
        self.preview_blurb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_blurb.setObjectName("hint")
        self.preview_blurb.setMaximumWidth(PREVIEW_SIZE + 20)
        side.addWidget(self.preview_blurb)
        surprise = hud.HudButton("Surprise me", "accent", height=34)
        surprise.setToolTip("Pick a readout style at random")
        surprise.clicked.connect(self._surprise)
        side.addWidget(surprise)
        side.addStretch(1)
        body.addLayout(side)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(110)
        self.refresh()

    # ---------------------------------------------------------------- the preview's voice
    def _tick(self) -> None:
        if not self.isVisible():
            return
        level = 0.35 + 0.6 * random.random()
        if random.random() < 0.22:
            level = 0.04
        self._voice = self._voice * 0.45 + level * 0.55
        if not hud.reduce():
            self.state.step(self._voice)
            self.preview.state = self.state
            self.preview._last_frame = 0
            self.preview.push(10 ** ((-60 + 72 * self._voice * 0.75 - 0) / 20))
        for tile in self.tiles.values():
            tile.update()

    # ---------------------------------------------------------------- choosing
    def _mixer(self):
        return self.window_.engine.mixer

    def _pick_accent(self, key: str) -> None:
        self.window_.set_accent(key)
        self.refresh()

    def _pick_mode(self, mode: str) -> None:
        self.window_.set_readouts(mode=mode)
        self.refresh()

    def _pick_style(self, letter: str) -> None:
        mixer = self._mixer()
        if mixer.readout_mode == "all":
            self.window_.set_readouts(all_style=letter)
        else:
            target = self._target()
            if target is not None:
                if mixer.readout_mode == "auto":  # choosing for one channel makes the choice per channel
                    each = {c.id: readouts.auto_style(c) for c in mixer.channels}
                    mixer.readout_each = {**each, **mixer.readout_each}
                self.window_.set_readouts(mode="each", channel_id=target.id, style=letter)
        self.refresh()

    def _surprise(self) -> None:
        self._pick_style(random.choice(readouts.LETTERS))

    def _target(self):
        channels = self._mixer().channels
        if self.target is not None:
            found = next((c for c in channels if c.id == self.target), None)
            if found is not None:
                return found
        return channels[0] if channels else None

    def _pick_target(self, channel_id: str) -> None:
        self.target = channel_id
        self.refresh()

    # ---------------------------------------------------------------- showing
    def _accent_neighbour(self, button, key):
        keys = list(self.accent_buttons)
        step = {Qt.Key.Key_Right: 1, Qt.Key.Key_Left: -1}.get(key)
        if step is None:
            return None
        return self.accent_buttons[keys[(keys.index(button.key) + step) % len(keys)]]

    def _tile_neighbour(self, tile, key):
        letters = list(self.tiles)
        step = {Qt.Key.Key_Right: 1, Qt.Key.Key_Left: -1, Qt.Key.Key_Down: 4, Qt.Key.Key_Up: -4}.get(key)
        if step is None:
            return None
        return self.tiles[letters[(letters.index(tile.letter) + step) % len(letters)]]

    def refresh(self) -> None:
        mixer = self._mixer()
        for key, button in self.accent_buttons.items():
            button.setChecked(key == mixer.accent)
            button.update()
        self.mode.set_current(mixer.readout_mode)
        while self.channels_row.count():
            item = self.channels_row.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        target = self._target()
        if mixer.readout_mode != "all":
            for channel in mixer.channels:
                style = readouts.style_for(mixer, channel)
                button = hud.HudButton(f"{channel.label} · {style}", "accent", checkable=True, height=30)
                button.solid = False
                button.setChecked(target is not None and channel.id == target.id)
                button.setToolTip(f"{channel.label}: {readouts.NAMES[style]}. Click, then pick a style for it.")
                button.clicked.connect(lambda _c=False, cid=channel.id: self._pick_target(cid))
                self.channels_row.addWidget(button)
            self.channels_row.addStretch(1)
        self.help.setText(
            {
                "all": "One readout on every dial. Pick a style.",
                "each": "Choose a channel, then pick its style.",
                "auto": "Sluice picks by channel: a heartbeat for voices, warp rings for games, a spectrum for music, pulse "
                "bars for the rest. Picking a style for a channel switches to Each its own.",
            }[mixer.readout_mode]
        )
        if mixer.readout_mode == "all":
            current = mixer.readout_all if mixer.readout_all in readouts.LETTERS else readouts.DEFAULT
            self.preview_for.setText("PREVIEW · EVERY CHANNEL")
        else:
            current = readouts.style_for(mixer, target) if target is not None else readouts.DEFAULT
            self.preview_for.setText(f"PREVIEW · {(target.label if target else '').upper()}")
        for letter, tile in self.tiles.items():
            tile.setChecked(letter == current)
            tile.update()
        self.preview.set_style(current)
        self.preview_name.setText(f"{current} · {readouts.NAMES[current].upper()}")
        self.preview_blurb.setText(readouts.BLURBS[current])
