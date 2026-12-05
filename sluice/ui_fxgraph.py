# SPDX-License-Identifier: GPL-3.0-or-later
"""0.14.0: the Effects window's graph, in the console look. For the Noise Gate, Compressor and Limiter it shows level in against
level out (-70 to 0 dB) with the line you drag (where the gate opens, where the compressor starts, the limiter's ceiling); for the
EQ the tone curve (low to high). A green diamond with crosshairs is your sound right now, and segmented meters show it going in
and coming out. Dragging, or the arrow keys, moves the same setting as its slider below."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from . import ui_hud as hud

GRAPH_TYPES = ("noise_gate", "compressor", "limiter", "eq")
DRAG_KEY = {"noise_gate": "threshold_db", "compressor": "threshold_db", "limiter": "threshold_db"}


class FxGraph(QWidget):
    def __init__(self, engine, channel, effect, rows: dict) -> None:
        super().__init__()
        self.engine, self.channel, self.effect, self.rows = engine, channel, effect, rows
        self.in_db = -90.0
        self.setMinimumHeight(190)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus if effect.type in DRAG_KEY else Qt.FocusPolicy.NoFocus)
        if effect.type in DRAG_KEY:
            self.setCursor(Qt.CursorShape.SizeHorCursor if effect.type != "limiter" else Qt.CursorShape.SizeVerCursor)
        self.setAccessibleName(f"{effect.name} graph")
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(max(20, round(hud.frame_seconds() * 1000)))  # Smoothness (0.14.0-beta.3: it was 110 ms)
        self._describe()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(420, 190)

    # ---------------------------------------------------------------- values
    def value(self, key: str, fallback: float) -> float:
        row = self.rows.get(key)
        if row is not None:
            return float(row.value)
        return float(self.effect.params.get(key, fallback))

    def _set(self, key: str, value: float) -> None:
        row = self.rows.get(key)
        if row is not None:
            row.set_value(value)
        self._describe()
        self.update()

    def _describe(self) -> None:
        kind = self.effect.type
        if kind in DRAG_KEY:
            value = self.value("threshold_db", -20)
            what = {"noise_gate": "opens above", "compressor": "starts at", "limiter": "never louder than"}[kind]
            self.setAccessibleDescription(f"{self.effect.name} {what} {value:.0f} dB. Left and right arrows move it.")
            self.setToolTip(f"Drag the line, or use the arrow keys: {self.effect.name} {what} {value:.0f} dB")

    def _tick(self) -> None:
        if not self.isVisible():
            return
        levels = self.engine.sample_levels(reader=f"fx:{id(self)}")
        peak = levels.get(f"in:{self.channel.id}", 0.0)  # before the effects and the faders (0.14.0-beta.2)
        db = 20 * math.log10(peak) if peak > 1e-6 else -90.0
        self.in_db = db if db > self.in_db else max(db, self.in_db - 3.0)
        self.update()

    def out_db(self, in_db: float) -> float:
        kind = self.effect.type
        if self.effect.bypass:
            return in_db
        if kind == "noise_gate":
            th, depth = self.value("threshold_db", -40), self.value("depth_db", 24)
            return in_db if in_db >= th else in_db - depth
        if kind == "compressor":
            th, ratio, makeup = self.value("threshold_db", -18), max(1.0, self.value("ratio", 3)), self.value("makeup_db", 2)
            return (in_db if in_db < th else th + (in_db - th) / ratio) + makeup
        if kind == "limiter":
            return min(in_db, self.value("threshold_db", -2))
        return in_db

    # ---------------------------------------------------------------- input
    def _graph_rect(self) -> QRectF:
        return QRectF(self.rect()).adjusted(46, 34, -46, -34)

    def _drag_to(self, pos: QPointF) -> None:
        kind = self.effect.type
        if kind not in DRAG_KEY:
            return
        g = self._graph_rect()
        if kind == "limiter":
            db = -70 + (g.bottom() - pos.y()) / g.height() * 70
            self._set("threshold_db", round(max(-20.0, min(0.0, db)), 1))
        else:
            db = -70 + (pos.x() - g.left()) / g.width() * 70
            lo = -80.0 if kind == "noise_gate" else -60.0
            self._set("threshold_db", round(max(lo, min(0.0, db)), 1))

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_to(event.position())
            self.setFocus(Qt.FocusReason.MouseFocusReason)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._drag_to(event.position())

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if self.effect.type not in DRAG_KEY:
            return super().keyPressEvent(event)
        step = 0.1 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1.0
        moves = {Qt.Key.Key_Right: step, Qt.Key.Key_Up: step, Qt.Key.Key_Left: -step, Qt.Key.Key_Down: -step}
        if event.key() in moves:
            self._set("threshold_db", round(self.value("threshold_db", -20) + moves[event.key()], 1))
        else:
            super().keyPressEvent(event)

    # ---------------------------------------------------------------- painting
    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        hud.paint_panel(p, QRectF(self.rect()), cut=12, fill=hud.DEEP, edge=hud.EDGE)
        g = self._graph_rect()
        kind = self.effect.type
        reduce = hud.reduce()
        p.setPen(QPen(QColor("#121821"), 1))
        for i in range(1, 8):
            y = g.top() + g.height() * i / 8
            p.drawLine(QPointF(g.left(), y), QPointF(g.right(), y))
        for i in range(1, 8):
            x = g.left() + g.width() * i / 8
            p.drawLine(QPointF(x, g.top()), QPointF(x, g.bottom()))
        p.setPen(QPen(QColor(hud.EDGE_HI), 1.5))
        b = 12
        for x, y, dx, dy in (
            (g.left(), g.top(), 1, 1),
            (g.right(), g.top(), -1, 1),
            (g.right(), g.bottom(), -1, -1),
            (g.left(), g.bottom(), 1, -1),
        ):
            p.drawLine(QPointF(x, y), QPointF(x + dx * b, y))
            p.drawLine(QPointF(x, y), QPointF(x, y + dy * b))

        def X(db: float) -> float:  # noqa: N802
            return g.left() + (max(-70.0, min(0.0, db)) + 70) / 70 * g.width()

        def Y(db: float) -> float:  # noqa: N802
            return g.bottom() - (max(-70.0, min(0.0, db)) + 70) / 70 * g.height()

        path = QPainterPath()
        guide = None
        if kind == "eq":
            low, mid, high = self.value("low_db", -2), self.value("mid_db", -4), self.value("high_db", 1)
            for i in range(81):
                t = i / 80
                gain = (
                    low * math.exp(-((t - 0.12) ** 2) / 0.02)
                    + mid * math.exp(-((t - 0.5) ** 2) / 0.03)
                    + high * math.exp(-((t - 0.88) ** 2) / 0.02)
                )
                pt = QPointF(g.left() + t * g.width(), g.center().y() - gain * g.height() / 34)
                path.moveTo(pt) if i == 0 else path.lineTo(pt)
            guide = (QPointF(g.left(), g.center().y()), QPointF(g.right(), g.center().y()), hud.EDGE_HI)
        else:
            for i in range(71):
                db_in = -70 + i
                pt = QPointF(X(db_in), Y(self.out_db(db_in)))
                path.moveTo(pt) if i == 0 else path.lineTo(pt)
            if kind in ("noise_gate", "compressor"):
                th = self.value("threshold_db", -20)
                guide = (QPointF(X(th), g.top()), QPointF(X(th), g.bottom()), hud.WARN)
            elif kind == "limiter":
                ceiling = self.value("threshold_db", -2)
                guide = (QPointF(g.left(), Y(ceiling)), QPointF(g.right(), Y(ceiling)), hud.MUTE)
        fill = QPainterPath(path)
        fill.lineTo(g.right(), g.bottom())
        fill.lineTo(g.left(), g.bottom())
        fill.closeSubpath()
        p.fillPath(fill, hud.qcolor(hud.LISTEN, 0.08))
        if not reduce:
            p.setPen(QPen(hud.qcolor(hud.LISTEN, 0.25), 6))
            p.drawPath(path)
        p.setPen(QPen(QColor(hud.LISTEN), 2.2))
        p.drawPath(path)
        if guide is not None:
            pen = QPen(QColor(guide[2]), 1.4, Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawLine(guide[0], guide[1])
            if kind in DRAG_KEY:
                handle = guide[0] if kind != "limiter" else guide[1]
                d = 7
                diamond = QPainterPath(QPointF(handle.x(), handle.y() - d))
                diamond.lineTo(handle.x() + d, handle.y())
                diamond.lineTo(handle.x(), handle.y() + d)
                diamond.lineTo(handle.x() - d, handle.y())
                diamond.closeSubpath()
                if not reduce:
                    p.setPen(QPen(hud.qcolor(guide[2], 0.35), 5))
                    p.drawPath(diamond)
                p.fillPath(diamond, QColor(guide[2]))
        if kind != "eq" and self.in_db > -70:
            out = self.out_db(self.in_db)
            dot = QPointF(X(self.in_db), Y(out))
            p.setPen(QPen(hud.qcolor(hud.LIVE, 0.35), 1))
            p.drawLine(QPointF(g.left(), dot.y()), QPointF(g.right(), dot.y()))
            p.drawLine(QPointF(dot.x(), g.top()), QPointF(dot.x(), g.bottom()))
            d = 6
            diamond = QPainterPath(QPointF(dot.x(), dot.y() - d))
            diamond.lineTo(dot.x() + d, dot.y())
            diamond.lineTo(dot.x(), dot.y() + d)
            diamond.lineTo(dot.x() - d, dot.y())
            diamond.closeSubpath()
            p.fillPath(diamond, QColor(hud.LIVE))
        # the meters: in at the left, out at the right
        out_db = self.out_db(self.in_db) if kind != "eq" else self.in_db
        for x, db, label in ((self.rect().left() + 18, self.in_db, "IN"), (self.rect().right() - 26, out_db, "OUT")):
            self._meter(p, QRectF(x, g.top(), 8, g.height()), (db + 70) / 70, label)
        # the scale and what the dot says
        p.setFont(hud.mono_font(10, 500))  # 0.15.0-beta.6: 10 px in the readable grey (9 px in the faint one)
        p.setPen(QColor(hud.DIM))
        left, right = ("20 HZ", "20 KHZ") if kind == "eq" else ("−70 DB", "0 DB")
        p.drawText(QRectF(g.left(), g.bottom() + 6, 80, 14), int(Qt.AlignmentFlag.AlignLeft), left)
        p.drawText(QRectF(g.right() - 80, g.bottom() + 6, 80, 14), int(Qt.AlignmentFlag.AlignRight), right)
        p.setFont(hud.hud_font(11, 700, 16))
        p.setPen(QColor(hud.TEXT))
        p.drawText(QRectF(g.left(), 8, g.width() / 2, 20), int(Qt.AlignmentFlag.AlignVCenter), hud.caps(self.effect.name))
        p.setFont(hud.mono_font(10, 600))
        p.setPen(QColor(hud.LIVE_TEXT))
        if kind == "eq":
            text = "SHAPING TONE"
        elif self.in_db <= -70:
            text = "WAITING FOR SOUND"
        else:
            text = f"IN {self.in_db:.1f} → OUT {self.out_db(self.in_db):.1f}".replace("-", "−")
        p.drawText(
            QRectF(g.center().x(), 8, g.width() / 2, 20), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight), text
        )
        if self.hasFocus():
            p.setPen(QPen(QColor(hud.TEXT), 1, Qt.PenStyle.DotLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(g.adjusted(-4, -4, 4, 4))
        p.end()

    def _meter(self, p: QPainter, rect: QRectF, level: float, label: str) -> None:
        count = 16
        gap = 2
        h = (rect.height() - gap * (count - 1)) / count
        for i in range(count):
            pos = (i + 0.5) / count
            y = rect.bottom() - (i + 1) * h - i * gap
            on = pos <= level
            color = hud.MUTE if pos > 0.88 else hud.WARN if pos > 0.72 else hud.LIVE
            p.fillRect(QRectF(rect.left(), y, rect.width(), h), QColor(color) if on else QColor("#151b24"))
        p.setFont(hud.mono_font(10, 500))
        p.setPen(QColor(hud.DIM))
        p.drawText(QRectF(rect.center().x() - 16, rect.bottom() + 5, 32, 14), int(Qt.AlignmentFlag.AlignCenter), label)
