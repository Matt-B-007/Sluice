# SPDX-License-Identifier: GPL-3.0-or-later
"""The switch used in the Settings window's rows (0.11.7). 0.15.0: the ☰ panel that lived here is gone; the File, Settings
and Help buttons at the top left took its place."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (
    QCheckBox,
)

from . import themes


class Switch(QCheckBox):
    """An on/off switch drawn as a pill and a knob: a check box underneath (screen readers call it one, tests find it as one)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(40, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self) -> QSize:
        return QSize(40, 22)

    def hitButton(self, pos) -> bool:  # the whole pill toggles it (a check box only counts its little square)
        return self.rect().contains(pos)

    def paintEvent(self, _event) -> None:
        from PySide6.QtGui import QColor

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on = self.isChecked()
        # 0.13.1-beta.3: on a light theme an "off" switch had a dark knob (it read as a third state): a white knob on a greyer track
        light = themes.luminance(themes.color("bg")) >= 0.4
        off_track = themes.mix(themes.color("border"), themes.color("text_dim"), 0.6) if light else themes.color("border")
        track = QColor(themes.color("accent") if on else off_track)
        if not self.isEnabled():
            track.setAlphaF(0.4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 11, 11)
        p.setBrush(QColor("#ffffff") if on or light else QColor(themes.color("text2")))
        x = self.width() - 19 if on else 3
        p.drawEllipse(x, 3, 16, 16)
        if self.hasFocus():
            from PySide6.QtGui import QPen

            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(themes.color("accent")), 2))
            p.drawRoundedRect(self.rect().adjusted(1, 1, -2, -2), 10, 10)
