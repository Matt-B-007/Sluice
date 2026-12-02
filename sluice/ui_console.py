# SPDX-License-Identifier: GPL-3.0-or-later
"""0.14.0: the console, the main window's content. At the top, "you": the microphone (a ring that lights as you talk, and the mute
button inside it), your voice chain and where the two mixes go. Below, the mix: a card for each channel with a dial for each mix,
Master out, and a card to add a channel (with the apps playing on no channel).

Like the compact list before it, the console drives the engine directly while the old channel and mix cards stay alive, hidden,
so the menus, controllers, desktop widgets and the bug report keep using them; their menus (add an app, rename, delete) are reused
here as they are."""

from __future__ import annotations

import time

from functools import partial
from typing import Optional

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import ui_hud as hud
from . import ui_readouts as readouts
from .model import MIN_DB, MONITOR, STREAM
from .ui_base import short_device_name
from .ui_dial import Dial


def _css(font, color: str) -> str:
    """A label's colour and font as a style sheet (the application's sheet would otherwise win over ``setFont``)."""
    css = f"color: {color}; background: transparent;"
    if font is not None:
        css += f" font-family: '{font.family()}'; font-size: {font.pixelSize()}px; font-weight: {int(font.weight().value) if hasattr(font.weight(), 'value') else int(font.weight())};"
        spacing = font.letterSpacing()
        if font.letterSpacingType() == font.SpacingType.PercentageSpacing and spacing and spacing != 100:
            css += f" letter-spacing: {round((spacing - 100) / 100 * font.pixelSize(), 1)}px;"
    return css


class ElideLabel(QLabel):
    """A label that ends in "…" when its row is too narrow (0.14.0-beta.2: such labels were cut off mid-letter), with the whole
    text in its tooltip."""

    elides = True

    def setText(self, text: str) -> None:  # noqa: N802
        super().setText(text)
        self.setToolTip(text)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(min(40, super().minimumSizeHint().width()), super().minimumSizeHint().height())

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        rect = self.contentsRect()
        text = self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, rect.width())
        p.setPen(self.palette().color(self.foregroundRole()))
        p.setFont(self.font())
        p.drawText(rect, int(self.alignment() | Qt.AlignmentFlag.AlignVCenter), text)
        p.end()


def _label(text: str, *, font=None, color: str = hud.TEXT, wrap: bool = False, shrink: bool = False) -> QLabel:
    label = ElideLabel(text) if shrink else QLabel(text)
    label.setProperty("hudfont", font)
    label.setStyleSheet(_css(font, color))
    label.setWordWrap(wrap)
    if shrink:  # does not make its row wider than the card: it ends in "…", with the whole text in its tooltip
        label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        label.setToolTip(text)
    return label


def _recolor(label: QLabel, color: str, extra: str = "") -> None:
    label.setStyleSheet(_css(label.property("hudfont"), color) + extra)


def _heading(text: str) -> QWidget:
    """``// TEXT`` and a line that fades out to the right."""
    row = QWidget()
    lay = QHBoxLayout(row)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(12)
    lay.addWidget(_label(f"// {text}", font=hud.hud_font(11, 600, 22), color="#a3aebb"))
    lay.addWidget(_FadeLine(), 1)
    return row


def listen_sinks(engine) -> list:
    """The outputs Listen can play to: real devices, never Sluice's own."""
    return [d for d in engine.sinks if not d.name.startswith("sluice")]


def listen_default_name(engine) -> str:
    default = getattr(engine, "default_sink", None)
    found = next((d for d in engine.sinks if d.name == default), None) if default else None
    return short_device_name(found.description) if found is not None else ""


def listen_text(engine, lower: bool = False, short: bool = False) -> str:
    """What the Listen output is, in words: the device, "your normal output (…)", "nowhere" or a missing device. ``short``
    (0.14.0-beta.5): for the narrow places, only the device's name ("Your normal output (Head…" was cut off); the tooltip
    says it follows the default."""
    mix = engine.mixer.mix(MONITOR)
    if mix.device is None:
        return "nowhere (None)"
    if mix.device == "":
        name = listen_default_name(engine)
        if short:
            return name or ("your normal output" if lower else "Your normal output")
        text = f"Your normal output ({name})" if name else "Your normal output"
        return text[0].lower() + text[1:] if lower else text
    found = next((d for d in engine.sinks if d.name == mix.device), None)
    return short_device_name(found.description) if found is not None else f"{mix.device} (not connected)"


class _FadeLine(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(9)

    def paintEvent(self, _event) -> None:  # noqa: N802
        from PySide6.QtGui import QLinearGradient

        p = QPainter(self)
        g = QLinearGradient(0, 0, self.width(), 0)
        g.setColorAt(0, QColor(hud.EDGE))
        g.setColorAt(1, QColor(0, 0, 0, 0))
        p.fillRect(QRectF(0, 4, self.width(), 1), g)
        p.end()


class Monogram(QWidget):
    """A channel's letter on a cut-corner tile in its colour."""

    def __init__(self, letter: str, color: str, size: int = 34) -> None:
        super().__init__()
        self.letter, self.color = letter, color
        self.setFixedSize(size, size)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillPath(hud.chamfer(QRectF(self.rect()), 8), QColor(self.color))
        p.setFont(hud.hud_font(15, 700, 0))
        p.setPen(QColor(hud.BG))
        p.drawText(QRectF(self.rect()), int(Qt.AlignmentFlag.AlignCenter), self.letter)
        p.end()


class Tag(QWidget):
    """A boxed readout tag: an indicator light and a name (an app on a channel, a destination)."""

    def __init__(self, text: str, light: str = hud.SEG_OFF) -> None:
        super().__init__()
        self.text, self.light = text, light
        self.setFont(hud.mono_font(10, 500))
        self.setFixedHeight(18)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.setToolTip(text)

    def set_light(self, color: str) -> None:
        if color != self.light:
            self.light = color
            self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.fontMetrics().horizontalAdvance(self.text) + 24, 18)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(40, 18)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(hud.EDGE), 1))
        p.drawRect(r)
        hud.square_light(p, QPointF(9, r.center().y()), 5, self.light, glow=self.light != hud.SEG_OFF)
        p.setPen(QColor(hud.TEXT2))
        p.setFont(self.font())
        text = self.fontMetrics().elidedText(self.text, Qt.TextElideMode.ElideRight, int(r.width() - 22))
        p.drawText(r.adjusted(16, 0, -4, 0), int(Qt.AlignmentFlag.AlignVCenter), text)
        p.end()


class LinkDiamond(QPushButton):
    """Link: a small diamond between a card's two dials; white and glowing when Broadcast follows Listen."""

    def __init__(self) -> None:
        super().__init__()
        self.setCheckable(True)
        self.setFixedSize(26, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QPointF(self.width() / 2, self.height() / 2)
        path = QPainterPath(QPointF(c.x(), 1))
        path.lineTo(self.width() - 1, c.y())
        path.lineTo(c.x(), self.height() - 1)
        path.lineTo(1, c.y())
        path.closeSubpath()
        on = self.isChecked()
        if on and not hud.reduce():
            p.setPen(QPen(hud.qcolor(hud.TEXT, 0.3), 5))
            p.drawPath(path)
        p.fillPath(path, QColor(hud.TEXT if on else hud.EDGE_HI))
        hud.paint_icon("link")(p, QRectF(c.x() - 6, c.y() - 6, 12, 12), QColor(hud.BG if on else hud.TEXT))
        if self.hasFocus():
            p.setPen(QPen(QColor(hud.TEXT), 1, Qt.PenStyle.DotLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, 13, 13)
        p.end()


# ---------------------------------------------------------------------------------------------------------------- you
class MicRing(QPushButton):
    """The microphone's mute button inside a ring of segments that light as you talk (red and dark when muted)."""

    def __init__(self, size: int = 150) -> None:
        super().__init__()
        self.level = 0.0
        self.muted = False
        self.spin = 0.0
        self.history = [0.15] * 19
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Mute microphone (Ctrl+M)")
        self.setToolTip("Mute or unmute your microphone everywhere (Ctrl+M)")

    def push(self, pos: float) -> None:
        """As often as the Smoothness allows (at least 20 times a second), and not at all once it has been silent for a moment."""
        import time

        now = time.monotonic()
        if now - getattr(self, "_last", 0.0) < min(0.05, hud.frame_seconds()) * 0.92:
            return
        dt = min(0.2, now - getattr(self, "_last", 0.0))
        self._last = now
        # 0.14.0-beta.5: falls at the same speed in seconds whatever the Smoothness (0.08 a frame at 20 frames a second)
        self.level = pos if pos > self.level else max(pos, self.level - 1.6 * dt)
        quiet = self.level <= 0 and max(self.history) <= 0.001
        self._quiet = getattr(self, "_quiet", 0) + 1 if quiet else 0
        if self._quiet > 20:
            return
        if not hud.reduce() and self.level > 0:  # 0.14.0-beta.4: the ring turns only while you make a sound
            self.spin = (self.spin + 1.0) % 360
        self.history = self.history[1:] + [0.0 if self.muted else self.level]
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        import math

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        k = self.width() / 120.0
        c = QPointF(self.width() / 2, self.height() / 2)
        color = hud.MUTE if self.muted else hud.LIVE

        # 0.14.0-beta.5: the 40 segments' ends are worked out once for the ring's size (they were worked out again every frame)
        if getattr(self, "_segs_for", None) != self.width():
            self._segs_for = self.width()
            zero = hud.db_to_pos(0)
            self._segs = []
            for i in range(40):
                pos = (i + 0.5) / 40
                a = math.radians(135 + 270 * pos)
                ends = [QPointF(c.x() + r * k * math.cos(a), c.y() + r * k * math.sin(a)) for r in (43, 51)]
                self._segs.append((pos, pos > zero, ends[0], ends[1]))
        for pos, hot, a, b in self._segs:
            on = not self.muted and pos <= self.level
            col = (hud.MUTE if hot else color) if on else ("#2a171b" if self.muted else hud.SEG_OFF)
            if on and not hud.reduce():
                p.setPen(QPen(hud.qcolor(col, 0.25), 5.4 * k))
                p.drawLine(a, b)
            p.setPen(QPen(QColor(col), 2.4 * k))
            p.drawLine(a, b)
        p.save()
        p.translate(c)
        p.rotate(self.spin)
        pen = QPen(hud.qcolor(color, 0.3), 0.8 * k, Qt.PenStyle.CustomDashLine)
        pen.setDashPattern([1.5, 4.0])
        p.setPen(pen)
        p.drawEllipse(QPointF(0, 0), 39 * k, 39 * k)
        p.restore()
        r = 30 * k
        if not hud.reduce():
            p.setBrush(hud.qcolor(color, 0.12))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(c, r + 5 * k, r + 5 * k)
        p.setBrush(QColor(hud.MUTE if self.muted else "#0d1a13"))
        p.setPen(QPen(QColor(hud.MUTE if self.muted else "#2c5a3f"), 1))
        p.drawEllipse(c, r, r)
        ink = QColor(hud.BG if self.muted else hud.LIVE_TEXT)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ink)
        for i, h in enumerate(self.history):
            hh = max(2.0, h * 18 * k)
            p.drawRect(QRectF(c.x() - 19 * k + i * 2 * k, c.y() - 4 * k - hh / 2, 1.2 * k, hh))
        p.setFont(hud.hud_font(8.5 * k, 700, 24))
        p.setPen(ink)
        p.drawText(
            QRectF(c.x() - r, c.y() + 7 * k, 2 * r, 10 * k), int(Qt.AlignmentFlag.AlignCenter), "MUTED" if self.muted else "LIVE"
        )
        if self.hasFocus():
            p.setPen(QPen(QColor(hud.TEXT), 1, Qt.PenStyle.DotLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, r + 3, r + 3)
        p.end()


MODULE_W = 84  # 0.14.0-beta.5: a voice-chain module's least width (96 before: 7 effects did not fit at 1680 wide)
ARROW_W = 20  # the "›" between two modules, with the spacing


SUMMARY_H = 136  # the summary is taller than a module: the names wrap over several lines


class ChainSummary(QPushButton):
    """0.14.0-beta.5: the voice chain when the panel is too narrow for two modules: every effect's name in order, wrapped over
    a few lines ("High-pass › Echo Reducer › …"), a click opens the effects. (At 1000 wide the panel showed only "+7".)"""

    def __init__(self, effects: list) -> None:
        super().__init__()
        self.words = " › ".join(e.name + (" (off)" if e.bypass else "") for e in effects)
        self.setAccessibleName(f"Voice chain: {self.words}. Open the effects")
        self.setToolTip("Your microphone's effects, in the order the sound passes through them. Click to open them.")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(160, SUMMARY_H)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(80, SUMMARY_H)

    def event(self, event) -> bool:
        done = super().event(event)
        if event.type() == QEvent.Type.Polish:
            self.setFixedHeight(SUMMARY_H)
        return done

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = hud.chamfer(r, 7)
        hover = self.underMouse()
        p.fillPath(path, QColor("#0f141c" if hover else hud.PANEL))
        p.setPen(QPen(QColor(hud.accent() if hover or self.hasFocus() else hud.EDGE), 1))
        p.drawPath(path)
        p.setFont(hud.text_font(11.5))  # 0.15.0: sentence case in Inter (the one text rule)
        p.setPen(QColor(hud.TEXT2))
        p.drawText(r.adjusted(10, 8, -10, -8), int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignVCenter), self.words)
        p.end()


def mic_where(mixer, strip) -> str:
    """0.14.0-beta.5: which mixes your microphone is in, from its channel's mutes and levels ("In Listen and Broadcast" was
    shown always, even with the microphone muted in Listen, which is how Sluice starts: you do not hear yourself)."""
    channel = getattr(strip, "channel", None)
    if channel is None:
        return "In Listen and Broadcast"
    names = {MONITOR: "Listen", STREAM: "Broadcast"}
    heard = [
        names.get(mix.id, mix.id)
        for mix in mixer.mixes
        if not channel.mutes.get(mix.id, False) and channel.levels.get(mix.id, 0.0) > MIN_DB
    ]
    if not heard:
        return "Muted in both mixes"
    if len(heard) == 1:
        return f"In {heard[0]} only"
    return "In " + " and ".join(heard)


class ChainModule(QPushButton):
    """One effect of the voice chain: its number, name, an on light, a small live picture and a value."""

    def __init__(self, index: int, effect) -> None:
        super().__init__()
        self.index, self.effect = index, effect
        self.value = ""
        self.level = 0.0
        self.setMinimumWidth(MODULE_W)
        self.setFixedHeight(86)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(f"{effect.name}: open the effects")
        self.setToolTip(f"{effect.name}{' (off)' if effect.bypass else ''}: click to open the effects")

    def sizeHint(self) -> QSize:  # noqa: N802  (the style sheet's button height must not win: a module is 86 px tall)
        return QSize(MODULE_W + 40, 86)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(MODULE_W, 86)

    def event(self, event) -> bool:
        done = super().event(event)
        if event.type() == QEvent.Type.Polish:
            self.setFixedHeight(86)  # (the style sheet's min-height, applied when polished, would let a layout squash it)
        return done

    def param(self, key: str, fallback: float) -> float:
        from .effects import BUILTINS

        value = self.effect.params.get(key)
        if value is not None:
            return float(value)
        spec = BUILTINS.get(self.effect.type)
        for s in getattr(spec, "params", ()):
            if s.key == key:
                return float(s.default)
        return fallback

    def update_live(self, mic_db: float) -> None:
        self.level = mic_db
        kind = self.effect.type
        if self.effect.bypass:
            self.value = "OFF"
        elif kind == "noise_gate":
            self.value = "OPEN · TALKING" if mic_db > self.param("threshold_db", -40) else "CLOSED · HUSHED"
        elif kind == "compressor":
            th, ratio = self.param("threshold_db", -18), self.param("ratio", 3)
            gr = max(0.0, (mic_db - th) * (1 - 1 / max(1.0, ratio)))
            self.value = f"GR −{gr:.1f} DB"
        elif kind == "limiter":
            self.value = f"CEILING {self.param('threshold_db', -2):.1f} DB".replace("-", "−")
        elif kind == "eq":
            self.value = f"LOW {self.param('low_db', -2):+.0f} · HIGH {self.param('high_db', 1):+.0f}".replace("-", "−")
        else:
            self.value = "ON"
        if (self.value, round(mic_db)) != getattr(self, "_shown", None):
            self._shown = (self.value, round(mic_db))
            self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = hud.chamfer(r, 7)
        hover = self.underMouse()
        p.fillPath(path, QColor("#0f141c" if hover else hud.PANEL))
        p.setPen(QPen(QColor(hud.accent() if hover or self.hasFocus() else hud.EDGE), 1))
        p.drawPath(path)
        on = not self.effect.bypass
        # 0.14.0-beta.5: a narrow module leaves out its number and draws the name a little smaller before cutting it short
        narrow = r.width() < 124
        room = QRectF(r.left() + 10, r.top() + 7, r.width() - (26 if narrow else 44), 16)
        text = self.effect.name.upper()
        for size in (10.5, 9.5, 8.5):
            font = hud.hud_font(size, 600, 6 if size < 10 else 10)
            p.setFont(font)
            if p.fontMetrics().horizontalAdvance(text) <= room.width():
                break
        p.setPen(QColor(hud.TEXT if on else hud.DIM))
        name = p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(room.width()))
        p.drawText(room, int(Qt.AlignmentFlag.AlignVCenter), name)
        if not narrow:
            p.setFont(hud.mono_font(8, 500))
            p.setPen(QColor(hud.FAINT))
            p.drawText(
                QRectF(r.right() - 34, r.top() + 7, 20, 16),
                int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight),
                f"{self.index:02d}",
            )
        hud.square_light(p, QPointF(r.right() - 9, r.top() + 15), 5, hud.LIVE if on else hud.EDGE_HI, glow=on)
        viz = QRectF(r.left() + 11, r.top() + 28, r.width() - 22, 30)
        self._viz(p, viz, on)
        p.setFont(hud.mono_font(9, 500))
        p.setPen(QColor(hud.DIM))
        value = p.fontMetrics().elidedText(self.value, Qt.TextElideMode.ElideRight, int(r.width() - 16))
        p.drawText(QRectF(r.left() + 10, r.bottom() - 22, r.width() - 16, 16), int(Qt.AlignmentFlag.AlignVCenter), value)
        p.end()

    def _viz(self, p: QPainter, rect: QRectF, on: bool) -> None:
        kind = self.effect.type
        blue = QColor(hud.LISTEN if on else hud.EDGE_HI)
        p.setPen(QPen(QColor("#141920"), 1))
        for f in (0.25, 0.5, 0.75):
            p.drawLine(
                QPointF(rect.left(), rect.top() + rect.height() * f), QPointF(rect.right(), rect.top() + rect.height() * f)
            )

        def x(db: float) -> float:
            return rect.left() + (db + 70) / 70 * rect.width()

        def y(db: float) -> float:
            return rect.bottom() - (db + 70) / 70 * rect.height()

        path = QPainterPath()
        guide = None
        if kind == "noise_gate":
            th, depth = self.param("threshold_db", -40), self.param("depth_db", 24)
            path.moveTo(rect.left(), y(-70 - depth / 3))
            path.lineTo(x(th), y(th - depth / 3))
            path.lineTo(x(th), y(th))
            path.lineTo(rect.right(), rect.top())
            guide = (QPointF(x(th), rect.top()), QPointF(x(th), rect.bottom()), hud.WARN)
        elif kind == "compressor":
            th, ratio = self.param("threshold_db", -18), max(1.0, self.param("ratio", 3))
            path.moveTo(rect.left(), rect.bottom())
            path.lineTo(x(th), y(th))
            path.lineTo(rect.right(), y(th + (0 - th) / ratio))
            gr = max(0.0, (self.level - th) * (1 - 1 / ratio))
            bar = QRectF(rect.right() - 6, rect.top(), 6, min(rect.height(), gr * 3))
            p.fillRect(bar, QColor(hud.WARN))
        elif kind == "limiter":
            ceiling = self.param("threshold_db", -2)
            path.moveTo(rect.left(), rect.bottom())
            path.lineTo(x(ceiling), y(ceiling))
            path.lineTo(rect.right(), y(ceiling))
            guide = (QPointF(rect.left(), y(ceiling)), QPointF(rect.right(), y(ceiling)), hud.MUTE)
        elif kind == "eq":
            low, mid, high = self.param("low_db", -2), self.param("mid_db", -4), self.param("high_db", 1)
            mid_y = rect.center().y()
            for i in range(41):
                t = i / 40
                g = (
                    low * pow(2.718, -((t - 0.12) ** 2) / 0.02)
                    + mid * pow(2.718, -((t - 0.5) ** 2) / 0.03)
                    + high * pow(2.718, -((t - 0.88) ** 2) / 0.02)
                )
                pt = QPointF(rect.left() + t * rect.width(), mid_y - g * rect.height() / 32)
                path.moveTo(pt) if i == 0 else path.lineTo(pt)
        else:
            path.moveTo(rect.left(), rect.bottom())
            path.lineTo(rect.right(), rect.top())
        if guide is not None:
            pen = QPen(QColor(guide[2]), 1, Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawLine(guide[0], guide[1])
        if on and not hud.reduce():
            p.setPen(QPen(hud.qcolor(hud.LISTEN, 0.25), 4))
            p.drawPath(path)
        p.setPen(QPen(blue, 1.6))
        p.drawPath(path)
        if kind == "noise_gate" and on:
            dot = QPointF(
                x(max(-70.0, min(0.0, self.level))),
                rect.top() + 3 if self.level > self.param("threshold_db", -40) else rect.bottom() - 3,
            )
            hud.square_light(p, dot, 5, hud.LIVE)


class YouBand(QWidget):
    """The top of the console: the microphone, the voice chain and where the mixes go."""

    def __init__(self, view: "ConsoleView") -> None:
        super().__init__()
        self.view = view
        self.window_ = view.window_
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(14)
        # the microphone
        self.mic_panel = hud.Panel(hud.LIVE)
        self.mic_panel.setMinimumWidth(380)  # 0.14.0-beta.2: its words no longer get cut off in a narrow window
        mic = QHBoxLayout(self.mic_panel)
        mic.setContentsMargins(18, 14, 18, 14)
        mic.setSpacing(18)
        self.ring = MicRing(150)
        self.ring.clicked.connect(lambda _c=False: self.window_.toggle_mic_mute())
        mic.addWidget(self.ring)
        text = QVBoxLayout()
        text.setSpacing(6)
        text.addStretch(1)
        self.mic_line = _label("MICROPHONE", font=hud.mono_font(9.5, 500), color=hud.DIM, shrink=True)
        self.mic_title = _label("YOU’RE LIVE", font=hud.hud_font(26, 700, 8))
        self.mic_sub = _label("", font=None, color=hud.DIM, wrap=True)
        self.device_button = hud.HudButton("Microphone ▾", height=28)
        self.device_button.setMaximumWidth(200)
        self.device_button.setToolTip("Change, add or remove the microphone on the Mic channel")
        self.device_button.clicked.connect(self._device_menu)
        for w in (self.mic_line, self.mic_title, self.mic_sub):
            text.addWidget(w)
        text.addWidget(self.device_button, 0, Qt.AlignmentFlag.AlignLeft)
        text.addStretch(1)
        mic.addLayout(text, 1)
        row.addWidget(self.mic_panel, 0)
        # the voice chain
        self.chain_panel = hud.Panel(hud.LISTEN)
        chain = QVBoxLayout(self.chain_panel)
        chain.setContentsMargins(18, 14, 18, 14)
        chain.setSpacing(10)
        top = QHBoxLayout()
        top.addWidget(_heading("VOICE CHAIN"), 1)
        self.preset_line = _label("", font=hud.mono_font(9.5, 500), color=hud.DIM)
        top.addWidget(self.preset_line)
        chain.addLayout(top)
        self.modules_row = QHBoxLayout()
        self.modules_row.setSpacing(6)
        chain.addStretch(1)  # 0.14.0-beta.5: the modules sit in the middle (an empty band above them looked unfinished)
        chain.addLayout(self.modules_row)
        chain.addStretch(1)
        self.modules: list = []
        self._fit = 5  # how many effect modules fit (worked out from the panel's width)
        self.chain_panel.setMinimumWidth(240)
        self.chain_panel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        row.addWidget(self.chain_panel, 1)
        # where the mixes go
        self.out_panel = hud.Panel(hud.CAST)
        self.out_panel.setMinimumWidth(320)
        self.out_panel.setMaximumWidth(380)
        out = QVBoxLayout(self.out_panel)
        out.setContentsMargins(18, 14, 18, 14)
        out.setSpacing(8)
        out.addWidget(_heading("OUTPUT"))
        self.air = _label("", font=hud.hud_font(10, 700, 16))
        self.air.setFixedHeight(26)
        out.addWidget(self.air)
        self.doubled = hud.HudButton("⚠ Audio doubled in OBS", "danger", height=26)  # 0.14.0-beta.3
        self.doubled.setFixedHeight(26)
        self.doubled.setToolTip(
            "An app records your headphones, so your stream gets your channels twice. Click for what to change."
        )
        self.doubled.clicked.connect(lambda _c=False: self.window_.show_raw_mic())
        self.doubled.hide()
        out.addWidget(self.doubled)
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)
        grid.addWidget(_label("LISTEN", font=hud.hud_font(10, 600, 18), color=hud.LISTEN_TEXT), 0, 0)
        self.listen_device = hud.HudButton("Default output ▾", "listen", height=28)
        self.listen_device.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.listen_device.setToolTip("Choose where the Listen mix plays: your headphones or speakers")
        self.listen_device.setFont(hud.mono_font(10, 500))
        self.listen_device.clicked.connect(self._listen_menu)
        grid.addWidget(self.listen_device, 0, 1)
        grid.addWidget(_label("BROADCAST", font=hud.hud_font(10, 600, 18), color=hud.CAST_TEXT), 1, 0)
        self.copy_button = hud.HudButton("Copy OBS name", "cast", height=28)
        self.copy_button.setToolTip("Copy the name to choose in OBS (or any recording app) as its microphone")
        self.copy_button.clicked.connect(self._copy_name)
        grid.addWidget(self.copy_button, 1, 1)
        out.addLayout(grid)
        # 0.15.0: what recording apps take from Sluice ("OBS records: Broadcast, Game")
        self.obs_line = _label("", font=hud.text_font(11.5), color=hud.DIM, shrink=True)
        out.addWidget(self.obs_line)
        self.hear_button = hud.HudButton("Hear what OBS hears", "cast", checkable=True, height=32)
        self.hear_button.setToolTip("Play the Broadcast mix on your output, so you hear what your audience hears (Ctrl+H)")
        self.hear_button.clicked.connect(lambda _c=False: self.window_.toggle_hear_broadcast())
        out.addWidget(self.hear_button)
        row.addWidget(self.out_panel, 0)

    # ---------------------------------------------------------------- doing
    def _mic_strip(self):
        return next((s for s in self.window_.strips if s.channel.devices), None)

    def _device_menu(self) -> None:
        """0.14.0-beta.2: add a device, and remove one (beta.1 could only add)."""
        strip = self._mic_strip()
        if strip is None:
            strip = next((s for s in self.window_.strips if s.channel.id == "mic"), None)
        if strip is None:
            return
        strip._build_add_menu()
        menu = QMenu(self)
        add = menu.addMenu("Add a microphone or input")
        for action in strip.add_menu.actions():
            add.addAction(action)
        devices = list(strip.channel.devices)
        if devices:
            menu.addSeparator()
            for device in devices:
                name = strip._device_text(device)[0]
                menu.addAction(f"Remove {name}", partial(self._remove_device, strip, device))
        menu.exec(self.device_button.mapToGlobal(self.device_button.rect().bottomLeft()))
        menu.deleteLater()
        self.view.after_change()

    def _remove_device(self, strip, device: str) -> None:
        strip._remove_device(device)
        self.view.after_change()

    def _listen_menu(self) -> None:
        """Where the Listen mix plays. 0.14.0-beta.3: "Your normal output" really is the system default ("" — beta.1 and beta.2
        sent None, which is "no output", so Listen went silent while the menu ticked "normal output"); "None" is back; stereo
        devices come first, and a device with more than two channels is marked, as the old picker did."""
        menu = self.build_listen_menu()
        menu.exec(self.listen_device.mapToGlobal(self.listen_device.rect().bottomLeft()))
        menu.deleteLater()

    def build_listen_menu(self) -> QMenu:
        engine = self.window_.engine
        mix = engine.mixer.mix(MONITOR)
        menu = QMenu(self)
        menu.setToolTipsVisible(True)
        default_name = listen_default_name(engine)
        default = menu.addAction(
            f"Your normal output ({default_name})" if default_name else "Your normal output (system default)"
        )
        default.setCheckable(True)
        default.setChecked(mix.device == "")
        default.setToolTip("Follow the system's default output, whatever it is set to")
        default.triggered.connect(lambda _c=False: self._set_listen(""))
        menu.addSeparator()
        for sink in sorted(listen_sinks(engine), key=lambda d: d.channels > 2):
            multi = sink.channels > 2
            text = short_device_name(sink.description) + (f"  [{sink.channels} channels]" if multi else "")
            action = menu.addAction(text)
            action.setCheckable(True)
            action.setChecked(sink.name == mix.device)
            tip = sink.description
            if multi:
                tip += (
                    f"\n{sink.channels}-channel device: Sluice plays into its first two channels, which may not be your "
                    "headphones. If a stereo entry for the same hardware exists, use that."
                )
            action.setToolTip(tip)
            action.triggered.connect(lambda _c=False, name=sink.name: self._set_listen(name))
        menu.addSeparator()
        none = menu.addAction("None (Listen plays nowhere)")
        none.setCheckable(True)
        none.setChecked(mix.device is None)
        none.triggered.connect(lambda _c=False: self._set_listen(None))
        return menu

    def _set_listen(self, device: Optional[str]) -> None:
        engine = self.window_.engine
        engine.set_mix_device(MONITOR, device)
        self.window_.repopulate_devices()
        self.view.sync()
        picked = next((d for d in engine.sinks if d.name == device), None) if device else None
        if picked is not None and picked.channels > 2:  # 0.14.0-beta.3: said in the window too (it was only in the log)
            self.window_.say(
                f"{short_device_name(picked.description)} has {picked.channels} channels: Sluice plays into the first two, which "
                "may not be your headphones. If you hear nothing, pick a stereo entry for the same hardware."
            )
        elif device is None:
            self.window_.say("Listen plays nowhere now: you hear nothing from Sluice. Pick an output to hear it again.")

    def _copy_name(self) -> None:
        mix = self.window_.engine.mixer.mix(STREAM)
        QGuiApplication.clipboard().setText(mix.source_description)
        self.window_.say(f"Copied “{mix.source_description}”. Choose it as the microphone in OBS or your recording app.")

    # ---------------------------------------------------------------- showing
    def rebuild_chain(self) -> None:
        while self.modules_row.count():
            item = self.modules_row.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        self.modules = []
        strip = self._mic_strip()
        effects = list(strip.channel.effects) if strip is not None else []
        shown = self._shown_effects(effects)
        compact = bool(effects) and len(shown) < min(2, len(effects))
        if not compact:  # (no IN and OUT around the summary: the room goes to the names)
            self.modules_row.addWidget(_label("IN", font=hud.mono_font(8, 500), color=hud.FAINT))
        if compact:
            # 0.14.0-beta.5: too narrow for even two modules (at 1000 wide the panel showed only "+7"): every effect as a small
            # labelled button in two columns instead
            self.modules_row.addWidget(self._compact_chain(effects), 1)
            shown = []
            effects_left = []
            self._compact = True
        else:
            effects_left = effects
            self._compact = False
        for i, effect in enumerate(shown, 1):
            if i > 1:
                self.modules_row.addWidget(_label("›", color=hud.EDGE_HI))
            module = ChainModule(i, effect)
            module.clicked.connect(lambda _c=False: self.view.open_effects(self._mic_strip()))
            self.modules_row.addWidget(module, 1)
            self.modules.append(module)
        if len(effects_left) > len(shown):
            more = hud.HudButton(f"+{len(effects) - len(shown)}", height=86)
            more.setFixedWidth(44)
            more.setAccessibleName(f"{len(effects) - len(shown)} more effects")
            more.setToolTip(", ".join(e.name for e in effects[len(shown) :]))
            more.clicked.connect(lambda _c=False: self.view.open_effects(self._mic_strip()))
            self.modules_row.addWidget(more)
        if not effects:
            hint = _label(
                "No effects on your microphone yet. Add a noise gate and a compressor to start.", color=hud.DIM, wrap=True
            )
            self.modules_row.addWidget(hint, 1)
        add = hud.HudButton("+", "accent", height=86)
        add.setFixedWidth(36)
        add.setAccessibleName("Add an effect")
        add.setToolTip("Open your microphone's effects")
        add.clicked.connect(lambda _c=False: self.view.open_effects(self._mic_strip()))
        self.modules_row.addWidget(add)
        if not compact:
            self.modules_row.addWidget(_label("OUT", font=hud.mono_font(8, 500), color=hud.FAINT))

    def _compact_chain(self, effects: list) -> QWidget:
        button = ChainSummary(effects)
        button.clicked.connect(lambda _c=False: self.view.open_effects(self._mic_strip()))
        return button

    def _shown_effects(self, effects: list) -> list:
        """The effects that fit in the chain panel as modules (0.14.0-beta.2: worked out from its width; the rest go in "+N")."""
        width = self.chain_panel.width() if self.chain_panel.width() > 100 else 700
        room = width - 36 - 40 - 36 - 12  # the margins, IN and OUT, the + button and the spacing
        per = MODULE_W + ARROW_W  # a module and the arrow after it
        if len(effects) * per <= room:
            return effects
        return effects[: max(0, (room - 44) // per)]

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        strip = self._mic_strip()
        effects = list(strip.channel.effects) if strip is not None else []
        shown = len(self._shown_effects(effects))
        compact = bool(effects) and shown < min(2, len(effects))
        if (0 if compact else shown) != len(self.modules) or compact != getattr(self, "_compact", False):
            self._compact = compact
            self.rebuild_chain()

    def sync(self) -> None:
        engine = self.window_.engine
        muted = engine.mic_muted
        strip = self._mic_strip()
        self.ring.muted = muted
        self.ring.setAccessibleName("Unmute microphone (Ctrl+M)" if muted else "Mute microphone (Ctrl+M)")
        self.ring.update()
        # 0.15.0: the microphone is unplugged (none of the Mic channel's devices is there): Sluice: Mic stays, quiet
        unplugged = (
            strip is not None
            and bool(strip.channel.devices)
            and not any(engine.resolve_source(d) for d in strip.channel.devices)
            and not getattr(engine.io, "demo", False)
        )
        if unplugged:
            self.mic_title.setText("UNPLUGGED")  # (0.15.0-beta.4: "MIC UNPLUGGED" was cut off in a small window)
            _recolor(self.mic_title, hud.WARN)
            self.mic_sub.setText("Your microphone is unplugged. Sluice: Mic stays, quiet: plug it back in, or pick another one")
        else:
            self.mic_title.setText("MUTED" if muted else "YOU’RE LIVE")
            _recolor(self.mic_title, hud.MUTE_TEXT if muted else hud.TEXT)
            self.mic_sub.setText(
                "Nobody hears you · Ctrl+M to unmute" if muted else mic_where(engine.mixer, strip) + " · Ctrl+M to mute"
            )
        if strip is not None:
            names = [strip._device_text(d)[0] for d in strip.channel.devices]
            self.device_button.setText((names[0] if names else "Microphone") + " ▾")
            self.device_button.updateGeometry()
        presets = self._preset_words(strip)
        self.preset_line.setText(presets)
        cast = engine.mixer.mix(STREAM)
        off = bool(cast.mute)
        self.air.setText(("■  BROADCAST MUTED · NOTHING GOES OUT" if off else "■  ON AIR · BROADCAST MIX LIVE"))
        _recolor(
            self.air,
            hud.MUTE_TEXT if off else hud.CAST_TEXT,
            f" background: {'#2a1214' if off else '#1a120a'}; border: 1px solid {hud.MUTE if off else '#5a3a1a'}; padding: 0 10px;",
        )
        self.listen_device.setText(listen_text(engine, short=True) + " ▾")
        self.listen_device.setToolTip(f"Listen plays to {listen_text(engine, lower=True)}. Click to choose another output.")
        source = engine.mixer.mix(STREAM).source_description
        self.copy_button.setText(f"Copy · {source}")  # 0.14.0-beta.5: it said "Copy OBS name" without saying which name
        self.copy_button.setToolTip(f"Copy “{source}”, the name to choose in OBS (or any recording app) as its microphone")
        self.hear_button.setChecked(engine.hear_broadcast)
        self.hear_button.setText("Hearing what OBS hears" if engine.hear_broadcast else "Hear what OBS hears")
        if strip is not None and len(self.modules) != len(self._shown_effects(list(strip.channel.effects))):
            self.rebuild_chain()
        for module in self.modules:
            module.update()

    def update_recorders(self) -> None:
        """The Output panel's "OBS records: …" line, from what the doubled-audio check saw."""
        engine = self.window_.engine
        names = {"sluice_stream_mic": "Broadcast", "sluice_desktop": "Desktop", "sluice_obs_desktop": "all but the mic"}
        for channel in engine.mixer.channels:
            names[f"{channel.solo_sink_name}_mic"] = channel.label
        by_app: dict = {}
        for node, apps in (getattr(engine, "recorded", {}) or {}).items():
            if node in names:
                for app in apps:
                    by_app.setdefault(app, []).append(names[node])
        if not by_app:
            text = "Nothing records Sluice right now"
        else:
            text = " · ".join(
                f"{app} records: {', '.join(sorted(set(parts), key=list(names.values()).index))}"
                for app, parts in sorted(by_app.items())
            )
        if text != self.obs_line.text():
            self.obs_line.setText(text)
            self.obs_line.setToolTip(text)

    def update_warning(self) -> None:
        """The OUTPUT panel's ON AIR strip becomes a warning while a recording has some audio twice (0.15.0: any doubled audio)."""
        from . import doubled as check

        warnings = getattr(self.window_.engine, "raw_mic", {})
        doubled = list(warnings)
        if doubled:
            self.doubled.setText(check.short_for(doubled[0]))
            self.doubled.setToolTip(warnings[doubled[0]])
        self.doubled.setVisible(bool(doubled))
        self.air.setVisible(not doubled)

    def _preset_words(self, strip) -> str:
        if strip is None:
            return ""
        try:
            from . import presets

            parts = []
            for axis, word in (("room", "ROOM"), ("voice", "VOICE")):
                name, changed = presets.axis_state(strip.channel.effects, axis)
                if name:
                    parts.append(f"{word} {name.upper()}{' *' if changed else ''}")
            return " · ".join(parts)
        except Exception:  # noqa: BLE001 - the words are only a summary
            return ""

    def push(self, mic_peak: float) -> None:
        import math
        import time

        pos = hud.peak_to_pos(mic_peak)
        muted = self.window_.engine.mic_muted
        self.ring.push(0.0 if muted else pos)
        self._loudest = max(getattr(self, "_loudest", 0.0), mic_peak)
        now = time.monotonic()
        if now - getattr(self, "_said", 0.0) < 0.25:  # the words change four times a second: often enough to read
            return
        self._said = now
        peak, self._loudest = self._loudest, 0.0
        db = 20 * math.log10(peak) if peak > 1e-6 else -90.0
        text = "MICROPHONE · " + ("MUTED" if muted else f"{max(-90, db):.1f} DB".replace("-", "\u2212"))
        if text != self.mic_line.text():
            self.mic_line.setText(text)
        for module in self.modules:
            module.update_live(db)


# ---------------------------------------------------------------------------------------------------------------- the mix
class ChannelCard(hud.Panel):
    """A channel: its letter, name, apps, effects and a dial for each mix shown, with a mute under each and Link between them."""

    def __init__(self, view: "ConsoleView", strip, index: int) -> None:
        self.strip = strip
        self.channel = strip.channel
        super().__init__(self._tint())
        self.view = view
        self.window_ = view.window_
        self.engine = view.window_.engine
        self.index = index
        self.dials: dict = {}
        self.mutes: dict = {}
        self.setAccessibleName(self.channel.label)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 16)
        outer.setSpacing(10)
        head = QHBoxLayout()
        head.setSpacing(10)
        letter = (self.channel.label[:1] or "?").upper()
        head.addWidget(Monogram(letter, self._tint()))
        names = QVBoxLayout()
        names.setSpacing(4)
        top = QHBoxLayout()
        top.setSpacing(8)
        self.name = _label(self.channel.label.upper(), font=hud.hud_font(15, 600, 10), shrink=True)  # a long name ends in "…"
        top.addWidget(self.name)
        # 0.15.0: OBS records this channel's own device (Sluice: Game)
        self.obs_badge = Tag("OBS", hud.CAST)
        self.obs_badge.setToolTip("")
        self.obs_badge.hide()
        top.addWidget(self.obs_badge)
        top.addStretch(1)
        names.addLayout(top)
        self.tags_row = QHBoxLayout()
        self.tags_row.setSpacing(4)
        names.addLayout(self.tags_row)
        head.addLayout(names, 1)
        self.fx = hud.HudButton("FX", height=28)
        self.fx.setAccessibleName(f"Effects on {self.channel.label}")
        self.fx.setToolTip("Open this channel's effects")
        self.fx.clicked.connect(lambda _c=False: self.view.open_effects(self.strip))
        head.addWidget(self.fx)
        more = hud.HudButton("", height=28)
        more.icon_painter = hud.paint_icon("dots")
        more.setFixedWidth(30)
        more.setAccessibleName(f"{self.channel.label}: add or remove apps, rename, delete")
        more.setToolTip("Add or remove an app or device, rename, delete")
        more.clicked.connect(lambda _c=False: self._menu(more))
        head.addWidget(more)
        outer.addLayout(head)
        self.dial_row = QHBoxLayout()
        self.dial_row.setSpacing(10)
        self.dial_row.addStretch(1)
        self.link = LinkDiamond()
        self.link.setParent(self)  # (owned by the card even when one mix is shown and it is not in the row: it leaked before)
        self.link.clicked.connect(lambda _c=False: self._on_link(self.link.isChecked()))
        mixes = view.shown_mixes()
        size = view.dial_size(len(mixes))
        for i, mix in enumerate(mixes):
            column = QVBoxLayout()
            column.setSpacing(6)
            dial = Dial(mix.label, hud.mix_color(mix.id), size=size)
            dial.changed.connect(partial(self._on_level, mix.id))
            column.addWidget(dial, 0, Qt.AlignmentFlag.AlignHCenter)
            mute = hud.HudButton("Mute", hud.mix_tone(mix.id), checkable=True, height=26)
            if size >= 120:  # (on the smallest dials the word alone fits better)
                mute.icon_painter = hud.paint_icon(hud.mix_icon(mix.id))
            mute.setFixedWidth(size)
            mute.clicked.connect(
                lambda _c=False, mix_id=mix.id, b=mute: self._on_mute(mix_id, b.isChecked())
            )  # (state read back: PySide gives a partial no argument)
            column.addWidget(mute, 0, Qt.AlignmentFlag.AlignHCenter)
            if i == 1 and len(mixes) >= 2:
                self.dial_row.addWidget(self.link, 0, Qt.AlignmentFlag.AlignVCenter)
            self.dial_row.addLayout(column)
            self.dials[mix.id] = dial
            self.mutes[mix.id] = mute
        self.link.setVisible(len(mixes) >= 2)
        self.dial_row.addStretch(1)
        outer.addLayout(self.dial_row)
        self.refresh_tags()
        self.sync()

    def _tint(self) -> str:
        return getattr(self.channel, "color", None) or hud.accent()

    def _menu(self, button) -> None:
        self.strip._build_add_menu()
        menu = self.strip.menu
        remove = self._remove_menu(menu)
        menu.exec(button.mapToGlobal(button.rect().bottomLeft()))
        if remove is not None:
            menu.removeAction(remove.menuAction())
            remove.deleteLater()
        self.view.after_change()

    def _remove_menu(self, menu):
        """0.14.0-beta.2: Remove from channel: each app and device on it (the old cards had an × on each; beta.1 had no way)."""
        devices, apps = list(self.channel.devices), list(self.channel.apps)
        if not devices and not apps:
            return None
        remove = QMenu("Remove from channel", menu)
        for device in devices:
            remove.addAction(self.strip._device_text(device)[0], partial(self._remove, "device", device))
        for app in apps:
            remove.addAction(self.engine.app_label(app), partial(self._remove, "app", app))
        first = menu.actions()[1] if len(menu.actions()) > 1 else None
        if first is not None:
            menu.insertMenu(first, remove)
        else:
            menu.addMenu(remove)
        return remove

    def _remove(self, kind: str, key: str) -> None:
        if kind == "device":
            self.strip._remove_device(key)
        else:
            self.strip._remove_app(key)
        self.view.after_change()

    def refresh_tags(self) -> None:
        while self.tags_row.count():
            item = self.tags_row.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        names = [self.strip._device_text(d)[0] for d in self.channel.devices] + self._app_names()
        self.tags = [Tag(n) for n in names[:2]] or []
        for tag in self.tags:
            self.tags_row.addWidget(tag)
        if not names:
            words = (
                "Every app on no other channel"
                if getattr(self.channel, "is_desktop", False)
                else "Nothing here yet · ⋯ to add an app"
            )
            hint = _label(words, font=hud.text_font(11.5), color=hud.DIM, shrink=True)
            self.tags_row.addWidget(hint, 1)
        else:
            if len(names) > 2:
                more = _label(f"+{len(names) - 2}", font=hud.mono_font(9.5, 500), color=hud.DIM)
                more.setToolTip(", ".join(names[2:]))
                self.tags_row.addWidget(more)
            self.tags_row.addStretch(1)
        self.refresh_badge()
        active = [e for e in self.channel.effects if not e.bypass]
        count = len(self.channel.effects)
        self.fx.setText(f"FX {len(active)}" if count else "FX")
        self.fx.setToolTip(
            "Open this channel's effects"
            if not count
            else f"Open this channel's effects: {len(active)} of {count} {'is' if count == 1 else 'are'} on"
        )

    def _app_names(self) -> list:
        """0.15.0: the channel's apps, the ones making sound now first (the card stays where it is; its list changes). The
        Desktop channel lists the apps playing on it: every app on no other channel."""
        engine = self.engine
        playing = []
        for stream in getattr(engine, "streams", []) or []:
            channel = engine.channel_for_stream(stream)
            if channel is self.channel or (channel is None and getattr(self.channel, "is_desktop", False)):
                if stream.assign_key not in playing:
                    playing.append(stream.assign_key)
        if getattr(self.channel, "is_desktop", False):
            return [engine.app_label(k) for k in playing]
        apps = list(self.channel.apps)
        ordered = [a for a in apps if a in playing or engine.catalog.expand(a) & set(playing)] + apps
        seen, names = set(), []
        for key in ordered:
            if key not in seen:
                seen.add(key)
                names.append(engine.app_label(key))
        return names

    def refresh_badge(self) -> None:
        """The OBS badge: shown while a recording app records this channel's own device."""
        channel = self.channel
        nodes = ["sluice_desktop"] if getattr(channel, "is_desktop", False) else [f"{channel.solo_sink_name}_mic"]
        recorded = getattr(self.engine, "recorded", {}) or {}
        apps = sorted({a for n in nodes for a in recorded.get(n, [])})
        self.obs_badge.setVisible(bool(apps))
        if apps:
            device = "Sluice: Desktop" if getattr(channel, "is_desktop", False) else channel.solo_description
            self.obs_badge.setToolTip(f"{' and '.join(apps)} records {device}")

    # ---------------------------------------------------------------- doing
    def _on_level(self, mix_id: str, db: float) -> None:
        self.engine.set_level(self.channel.id, mix_id, db)
        self.view.after_change(rebuild=False)

    def _on_mute(self, mix_id: str, on: bool) -> None:
        self.engine.set_mute(self.channel.id, mix_id, on)
        self.view.after_change(rebuild=False)

    def _on_link(self, on: bool) -> None:
        self.strip._on_link(on)  # (says so when Broadcast jumps to Listen's level)
        self.view.after_change(rebuild=False)

    # ---------------------------------------------------------------- showing
    def sync(self) -> None:
        style = readouts.style_for(self.engine.mixer, self.channel)
        linked = bool(getattr(self.channel, "linked", False))
        for mix_id, dial in self.dials.items():
            dial.set_db(self.channel.levels.get(mix_id, 0.0))
            muted = bool(self.channel.mutes.get(mix_id)) or (bool(self.channel.devices) and self.engine.mic_muted)
            dial.set_muted(muted)
            dial.set_linked(linked)
            dial.set_style(style)
            mute = self.mutes[mix_id]
            mute.setChecked(bool(self.channel.mutes.get(mix_id)))
            mute.setText("Muted" if mute.isChecked() else "Mute")
            label = self.engine.mixer.mix(mix_id).label
            mute.setToolTip(f"{'Unmute' if mute.isChecked() else 'Mute'} {self.channel.label} in {label}")
            mute.setAccessibleName(f"Mute {self.channel.label} in {label}")
        self.link.setChecked(linked)
        self.link.setAccessibleName(f"Link {self.channel.label}: Broadcast follows Listen")
        self.link.setToolTip("Linked: Broadcast follows Listen. Click to unlink" if linked else "Link: Broadcast follows Listen")

    def push(self, levels: dict) -> None:
        loudest = 0.0
        for mix_id, dial in self.dials.items():
            level = levels.get(f"ch:{self.channel.id}:{mix_id}", 0.0)
            loudest = max(loudest, level)
            dial.push(level)
        now = time.monotonic()
        if loudest > 0.02:
            self._sound_at = now
        sounding = now - getattr(self, "_sound_at", -10.0) < LIT_HOLD
        light = hud.LIVE if sounding else hud.SEG_OFF
        if light != getattr(self, "_light", None):
            self._light = light
            for tag in getattr(self, "tags", []):
                tag.set_light(light)
            # 0.15.0: the card lights up (its edge in the channel's colour) while it makes sound; cards never move
            self.edge = self._tint() if sounding else hud.EDGE
            self.update()


LIT_HOLD = 0.6  # seconds a card stays lit after its sound stops (so speech does not flicker it)
MASTER_W = 236  # Master out's width: a large dial and its two buttons


class MasterCard(hud.Panel):
    """Master out: a large dial for each mix, its mute (with its shortcut) and where it goes."""

    def __init__(self, view: "ConsoleView") -> None:
        super().__init__(hud.TEXT, edge=hud.EDGE_HI)
        self.setFixedWidth(MASTER_W)
        self.view = view
        self.window_ = view.window_
        self.engine = view.window_.engine
        self.dials: dict = {}
        self.mutes: dict = {}
        self.limiters: dict = {}
        self.dests: dict = {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 16)
        outer.setSpacing(10)
        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(_label("MASTER OUT", font=hud.hud_font(15, 600, 10)))
        head.addStretch(1)
        outer.addLayout(head)
        mixes = self.engine.mixer.mixes
        size = 176 if len(mixes) <= 2 else 132
        for mix in mixes:
            box = QVBoxLayout()
            box.setSpacing(6)
            dial = Dial(mix.label, hud.mix_color(mix.id), size=size, big=True)
            dial.changed.connect(partial(self._on_level, mix.id))
            box.addWidget(dial, 0, Qt.AlignmentFlag.AlignHCenter)
            line = QHBoxLayout()
            line.setSpacing(8)
            keys = {MONITOR: "Ctrl+Shift+L", STREAM: "Ctrl+Shift+B"}.get(mix.id, "")
            mute = hud.HudButton("Mute", hud.mix_tone(mix.id), checkable=True, height=26)
            mute.setAccessibleName(f"Mute {mix.label}")
            mute.setToolTip(f"Mute {mix.label}" + (f" ({keys})" if keys else ""))
            mute.clicked.connect(
                lambda _c=False, mix_id=mix.id, b=mute: self._on_mute(mix_id, b.isChecked())
            )  # (state read back: PySide gives a partial no argument)
            line.addWidget(mute)
            limiter = hud.HudButton("Limiter", hud.mix_tone(mix.id), checkable=True, height=26)
            limiter.solid = False
            limiter.setAccessibleName(f"Limiter on {mix.label}")
            limiter.setToolTip(f"Limiter on {mix.label}: stops peaks from clipping")
            limiter.clicked.connect(lambda _c=False, mix_id=mix.id, b=limiter: self._on_limiter(mix_id, b.isChecked()))
            line.addWidget(limiter)  # 0.14.0-beta.2: back (beta.1 had it only on the hidden old card)
            box.addLayout(line)
            dest = _label("", font=hud.text_font(11.5), color=hud.DIM, shrink=True)
            box.addWidget(dest)
            outer.addLayout(box)
            self.dials[mix.id] = dial
            self.mutes[mix.id] = mute
            self.limiters[mix.id] = limiter
            self.dests[mix.id] = dest
        outer.addStretch(1)
        self.sync()

    def _on_level(self, mix_id: str, db: float) -> None:
        self.engine.set_master(mix_id, db)
        self.view.after_change(rebuild=False)

    def _on_mute(self, mix_id: str, on: bool) -> None:
        self.engine.set_master_mute(mix_id, on)
        self.view.after_change(rebuild=False)

    def _on_limiter(self, mix_id: str, on: bool) -> None:
        self.engine.set_limiter(mix_id, on)
        label = self.engine.mixer.mix(mix_id).label
        self.window_.say(f"Limiter on {label}: {'on, peaks cannot clip' if on else 'off'}.")
        self.view.after_change(rebuild=False)

    def sync(self) -> None:
        engine = self.engine
        for mix in engine.mixer.mixes:
            dial = self.dials.get(mix.id)
            if dial is None:
                continue
            dial.set_db(mix.gain_db)
            dial.set_muted(bool(mix.mute))
            mute = self.mutes[mix.id]
            mute.setChecked(bool(mix.mute))
            mute.setText("Muted" if mix.mute else "Mute")
            self.limiters[mix.id].setChecked(bool(mix.limiter))
            if mix.id == MONITOR:
                where = "to " + listen_text(engine, lower=True, short=True)
            else:
                where = "OBS picks " + mix.source_description
            self.dests[mix.id].setText(where)
            self.dests[mix.id].setToolTip(where)

    def push(self, levels: dict) -> None:
        for mix_id, dial in self.dials.items():
            dial.push(levels.get(f"mix:{mix_id}", 0.0))


class AddCard(hud.Panel):
    """Add a channel, and the apps playing on no channel (click one to give it a channel)."""

    def __init__(self, view: "ConsoleView") -> None:
        super().__init__(None)
        self.view = view
        self.window_ = view.window_
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(12)
        outer.addStretch(1)
        add = hud.HudButton("+ Add channel · Ctrl N", "accent", height=44)
        add.setToolTip("Add a channel for another app or group of apps (Ctrl+N)")
        add.clicked.connect(lambda _c=False: self.window_.add_channel())
        outer.addWidget(add)
        outer.addWidget(_label("UNASSIGNED SIGNALS", font=hud.hud_font(10, 600, 20), color=hud.DIM))
        self.apps_box = QVBoxLayout()
        self.apps_box.setSpacing(6)
        outer.addLayout(self.apps_box)
        self.note = _label(
            "Apps playing on no channel go straight to your speakers. Click one to give it a channel.", color=hud.DIM, wrap=True
        )
        outer.addWidget(self.note)
        outer.addStretch(1)
        self.refresh()

    def refresh(self) -> None:
        while self.apps_box.count():
            item = self.apps_box.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        bar = getattr(self.window_, "apps_bar", None)
        found = bar._outside()[:4] if bar is not None else []
        if not found:
            self.apps_box.addWidget(_label("None right now.", font=hud.mono_font(10, 500), color=hud.FAINT))
        for key, name, playing in found:
            button = hud.HudButton(name, height=28)
            button.setFont(hud.mono_font(10.5, 500))
            button.icon_painter = _light_painter(hud.LIVE if playing else hud.EDGE_HI)
            button.setToolTip(f"{name}: {'playing now' if playing else 'played recently'}. Click to choose its channel.")
            button.clicked.connect(lambda _c=False, key=key, b=button: self._assign_menu(key, b))
            self.apps_box.addWidget(button)

    def _assign_menu(self, key: str, button) -> None:
        menu = QMenu(self)
        for channel in self.window_.engine.mixer.channels:
            menu.addAction(f"Put on {channel.label}", lambda channel_id=channel.id: self._assign(key, channel_id))
        menu.exec(button.mapToGlobal(button.rect().bottomLeft()))

    def _assign(self, key: str, channel_id: str) -> None:
        self.window_.apps_bar._assign(key, channel_id)
        self.view.after_change()


def _light_painter(color: str):
    def paint(p: QPainter, rect: QRectF, _ink) -> None:
        hud.square_light(p, rect.center(), 6, color, glow=color != hud.EDGE_HI)

    return paint


class _Floor(QWidget):
    """The console's background: near black."""

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(hud.BG))
        p.end()


class ConsoleView(_Floor):
    """The whole console. ``rebuild`` after channels change, ``sync`` after values change, ``push`` with the meter levels."""

    def __init__(self, window) -> None:
        super().__init__()
        self.window_ = window
        self.setObjectName("console")
        self.cards: list = []
        self.master: Optional[MasterCard] = None
        self.add_card: Optional[AddCard] = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)
        self.you = YouBand(self)
        outer.addWidget(self.you)
        head = QHBoxLayout()
        head.setSpacing(14)
        # 0.14.0-beta.5: the hint follows the heading (it sat in the middle of the row, away from what it explains)
        head.addWidget(_heading("THE MIX"), 0)
        head.addWidget(
            _label(
                "Drag a dial up or down to set its level. The lit ring is the sound right now.",
                font=None,
                color=hud.DIM,
                shrink=True,
            ),
            1,
        )
        outer.addLayout(head)
        # 0.14.0-beta.2: the channel cards scroll; Master out stays in view at the right (it scrolled away with the cards); the
        # first-run card sits in the scrolling part, at its full height (it was squeezed between the you band and the cards)
        body = QHBoxLayout()
        body.setSpacing(14)
        self.grid_host = _Floor()
        host = QVBoxLayout(self.grid_host)
        host.setContentsMargins(0, 0, 6, 6)
        host.setSpacing(14)
        self.intro_slot = QVBoxLayout()
        self.intro_slot.setContentsMargins(0, 0, 0, 0)
        host.addLayout(self.intro_slot)
        self.grid = QGridLayout()
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(14)
        host.addLayout(self.grid)
        host.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(self.grid_host)
        scroll.setStyleSheet("QScrollArea { background: transparent; }")
        self.scroll = scroll
        body.addWidget(scroll, 1)
        self.master_scroll = QScrollArea()
        self.master_scroll.setWidgetResizable(True)
        self.master_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.master_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.master_scroll.setStyleSheet("QScrollArea { background: transparent; }")
        self.master_scroll.setFixedWidth(MASTER_W + 12)
        body.addWidget(self.master_scroll)
        outer.addLayout(body, 1)

    def set_intro(self, widget) -> None:
        """The first-run card, above the channel cards (None takes it away)."""
        while self.intro_slot.count():
            item = self.intro_slot.takeAt(0)
            if item.widget() is not None and item.widget() is not widget:
                item.widget().hide()
        if widget is not None:
            self.intro_slot.addWidget(widget)

    def card_width(self) -> int:
        """The narrowest a channel card can be with the dials shown."""
        if self.cards:
            return max(card.minimumSizeHint().width() for card in self.cards)
        mixes = len(self.shown_mixes())
        return mixes * self.dial_size(mixes) + (mixes - 1) * 46 + 40

    def columns_for(self, width: int) -> int:
        """How many channel cards fit side by side in ``width`` (the console's width; Master out has its own column)."""
        room = width - (MASTER_W + 12) - 14 - 6 - 12  # Master out, the gap, the grid's margin and a scroll bar
        card = self.card_width()
        return max(1, min(4, (room + 14) // (card + 14)))

    def dial_size(self, count: int) -> int:
        return {1: 176, 2: 128, 3: 100}.get(count, 100)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self.cards and self.columns_for(self.width()) != getattr(self, "_columns", 0):
            self._place()

    # ---------------------------------------------------------------- which mixes
    def shown_mixes(self) -> list:
        mixes = list(self.window_.engine.mixer.mixes)
        focus = getattr(self.window_, "console_focus", "both")
        if focus == "both":
            return mixes
        chosen = [m for m in mixes if m.id == focus]
        return chosen or mixes

    # ---------------------------------------------------------------- building
    def rebuild(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        old = self.master_scroll.takeWidget()
        if old is not None:
            old.hide()
            old.deleteLater()
        strips = list(self.window_.strips)
        self.cards = [ChannelCard(self, strip, i + 1) for i, strip in enumerate(strips)]
        self.master = MasterCard(self)
        self.master_scroll.setWidget(self.master)
        self.add_card = AddCard(self)
        self._place()
        self.you.rebuild_chain()
        self.sync()

    def _place(self) -> None:
        """Put the channel cards in the grid: as many columns as fit."""
        for i in range(self.grid.count() - 1, -1, -1):
            self.grid.takeAt(i)
        for c in range(8):
            self.grid.setColumnStretch(c, 0)
        columns = self.columns_for(self.width())
        self._columns = columns
        cells = self.cards + [self.add_card]
        for i, card in enumerate(cells):
            self.grid.addWidget(card, i // columns, i % columns)
        for c in range(columns):
            self.grid.setColumnStretch(c, 1)

    def after_change(self, rebuild: bool = True) -> None:
        """After the console changed something: the rest of the window follows (and the cards, when channels changed)."""
        self.window_.sync_from_model()
        if rebuild:
            for card in self.cards:
                card.refresh_tags()
            if self.add_card is not None:
                self.add_card.refresh()
            self.you.rebuild_chain()

    def open_effects(self, strip) -> None:
        if strip is None:
            return
        strip.open_effects()
        self.after_change()

    # ---------------------------------------------------------------- showing
    def sync(self) -> None:
        for card in self.cards:
            card.sync()
        if self.master is not None:
            self.master.sync()
        self.you.sync()

    def refresh_sources(self) -> None:
        for card in self.cards:
            card.refresh_tags()
        if self.add_card is not None:
            self.add_card.refresh()

    def push(self, levels: dict) -> None:
        for card in self.cards:
            card.push(levels)
        if self.master is not None:
            self.master.push(levels)
        mic = 0.0
        for strip in self.window_.strips:
            if strip.channel.devices:
                mic = max([mic] + [levels.get(f"ch:{strip.channel.id}:{m.id}", 0.0) for m in self.window_.engine.mixer.mixes])
        self.you.push(mic)
