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

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QLinearGradient, QPainter, QPainterPath, QPen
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

from . import health, looks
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
        text = hud.case(text)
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


class FitLabel(QLabel):
    """0.15.0-beta.6: a one-line headline drawn smaller when its panel is narrow ("LIVE ON STREAM" in a 1000 px window), never
    cut off and never below 14 px."""

    elides = True  # (it fits itself)

    def setText(self, text: str) -> None:  # noqa: N802
        super().setText(hud.case(text))  # (0.15.0-beta.9: as a sentence in the Clean look)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(60, super().minimumSizeHint().height())

    def paintEvent(self, _event) -> None:  # noqa: N802
        from PySide6.QtGui import QFontMetrics

        p = QPainter(self)
        rect = self.contentsRect()
        font = self.font()
        size = font.pixelSize() if font.pixelSize() > 0 else 26
        while size > 14 and QFontMetrics(font).horizontalAdvance(self.text()) > rect.width():
            size -= 1
            font.setPixelSize(size)
        p.setFont(font)
        p.setPen(self.palette().color(self.foregroundRole()))
        text = QFontMetrics(font).elidedText(self.text(), Qt.TextElideMode.ElideRight, rect.width())
        p.drawText(rect, int(self.alignment() | Qt.AlignmentFlag.AlignVCenter), text)
        p.end()


def _empty(layout) -> None:
    """Take every item out of a layout (and the layouts inside it) without deleting the widgets."""
    while layout.count():
        item = layout.takeAt(0)
        inner = item.layout()
        if inner is not None:
            _empty(inner)
            inner.setParent(None)
            inner.deleteLater()


def _label(text: str, *, font=None, color: Optional[str] = None, wrap: bool = False, shrink: bool = False) -> QLabel:
    """A console label (``color``: the look's text colour when not given). In the Clean look, words given in capitals are
    shown as a sentence, now and whenever its text is set again."""
    text = hud.case(text)
    label = ElideLabel(text) if shrink else hud.Label(text)
    label.setProperty("hudfont", font)
    label.setStyleSheet(_css(font, color or hud.TEXT))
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
    if hud.CLEAN:  # 0.15.0-beta.9: a plain heading, no "//" and no line
        lay.addWidget(_label(text, font=hud.text_font(13, 600), color=hud.TEXT2))
        lay.addStretch(1)
        return row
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
        if hud.CLEAN:  # 0.15.0-beta.9: a layered tile, as an app's icon
            r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            path = QPainterPath()
            path.addRoundedRect(r, r.width() * 0.27, r.width() * 0.27)
            g = QLinearGradient(r.topLeft(), r.bottomLeft())
            g.setColorAt(0, QColor(self.color).lighter(135))
            g.setColorAt(1, QColor(self.color).darker(115))
            p.fillPath(path, g)
            gloss = QPainterPath()
            gloss.addRoundedRect(r.adjusted(2, 2, -2, -r.height() * 0.5), r.width() * 0.22, r.width() * 0.22)
            p.fillPath(gloss, QColor(255, 255, 255, 46))
            p.setPen(QPen(QColor(255, 255, 255, 90), 1))
            p.drawPath(path)
            p.setFont(hud.text_font(16, 700))
            p.setPen(QColor("#ffffff"))
            p.drawText(QRectF(self.rect()), int(Qt.AlignmentFlag.AlignCenter), self.letter)
            p.end()
            return
        p.fillPath(hud.chamfer(QRectF(self.rect()), 8), QColor(self.color))
        p.setFont(hud.hud_font(15, 700, 0))
        p.setPen(QColor(hud.BG))
        p.drawText(QRectF(self.rect()), int(Qt.AlignmentFlag.AlignCenter), self.letter)
        p.end()


APP_MIME = "application/x-sluice-app"  # 0.15.0-beta.6: an app chip being dragged (its key)


class Tag(QWidget):
    """A boxed readout tag: an indicator light and a name (an app on a channel, a destination). 0.15.0-beta.6: an app's tag can
    be dragged onto another card to move the app, and a click opens its menu (Move to, New channel, Remove). ``locked``: the
    app was put on an output by another program, which Sluice leaves alone, so its tag shows a lock and does not drag."""

    def __init__(self, text: str, light: Optional[str] = None, key: str = "", owner=None, locked: str = "") -> None:
        super().__init__()
        self.text, self.light = text, light or hud.SEG_OFF
        self.key, self.owner, self.locked = key, owner, locked
        self._press = None
        self.setFont(hud.mono_font(10, 500))
        self.setFixedHeight(18)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        if locked:
            self.setToolTip(f"{text}: {locked} put it where it plays, so Sluice leaves it there")
        elif key:
            self.setToolTip(f"{text}: drag onto another card to move it, or click for more")
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            self.setToolTip(text)

    def set_light(self, color: str) -> None:
        if color != self.light:
            self.light = color
            self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.fontMetrics().horizontalAdvance(self.text) + 24 + (12 if self.locked else 0), 18)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(40, 18)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.key:
            self._press = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        from PySide6.QtWidgets import QApplication

        if self._press is None or self.locked or not self.key:
            return
        if (event.position().toPoint() - self._press).manhattanLength() < QApplication.startDragDistance():
            return
        self._press = None
        self._drag()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._press is not None and self.owner is not None:
            self._press = None
            self.owner.chip_menu(self)
        self._press = None
        super().mouseReleaseEvent(event)

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        if self.key and self.owner is not None:
            self.owner.chip_menu(self)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if (
            self.key
            and self.owner is not None
            and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space, Qt.Key.Key_Menu)
        ):
            self.owner.chip_menu(self)
            return
        super().keyPressEvent(event)

    def _drag(self) -> None:
        from PySide6.QtCore import QMimeData
        from PySide6.QtGui import QDrag

        view = getattr(self.owner, "view", None)
        drag = QDrag(self)
        data = QMimeData()
        data.setData(APP_MIME, self.key.encode("utf-8"))
        data.setText(self.text)
        drag.setMimeData(data)
        drag.setPixmap(self.grab())
        drag.setHotSpot(self.rect().center())
        if view is not None:
            view.begin_drag(self.text, getattr(self.owner, "channel", None))
        try:
            drag.exec(Qt.DropAction.MoveAction)
        finally:
            if view is not None:
                view.end_drag()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if hud.CLEAN:  # a soft pill
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(hud.SEG_OFF))
            p.drawRoundedRect(r, 9, 9)
        else:
            p.setPen(QPen(QColor(hud.EDGE), 1))
            p.drawRect(r)
        hud.square_light(p, QPointF(9, r.center().y()), 5, self.light, glow=self.light != hud.SEG_OFF)
        p.setPen(QColor(hud.TEXT2))
        p.setFont(self.font())
        room = r.width() - 22 - (12 if self.locked else 0)
        text = self.fontMetrics().elidedText(self.text, Qt.TextElideMode.ElideRight, int(room))
        p.drawText(r.adjusted(16, 0, -4, 0), int(Qt.AlignmentFlag.AlignVCenter), text)
        if self.locked:  # a small padlock at the right
            x, y = r.right() - 11, r.center().y()
            p.setPen(QPen(QColor(hud.DIM), 1.2))
            p.drawArc(QRectF(x + 1.5, y - 6, 5, 6), 0, 180 * 16)
            p.fillRect(QRectF(x, y - 2, 8, 6), QColor(hud.DIM))
        p.end()


class TagButton(Tag):
    """0.15.0-beta.6: a tag-sized button ("+ Add an app", "+2"): the same height as the app tags beside it."""

    def __init__(self, text: str, slot, tip: str, accent: bool = False) -> None:
        super().__init__(text)
        self.slot, self.accent = slot, accent
        self.setToolTip(tip)
        self.setAccessibleName(text.lstrip("+ ").strip() or text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.fontMetrics().horizontalAdvance(self.text) + 16, 18)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.slot()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.slot()
            return
        QWidget.keyPressEvent(self, event)

    def text_value(self) -> str:
        return self.text

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        color = hud.accent() if self.accent else hud.EDGE_HI
        if hud.CLEAN:  # 0.15.0-beta.9: a pill, as the app tags beside it
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor(color), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r, 9, 9)
            p.setPen(QColor(hud.accent() if self.accent else hud.TEXT2))
            p.setFont(self.font())
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), self.text)
            if self.hasFocus():
                p.setPen(QPen(QColor(hud.TEXT), 1, Qt.PenStyle.DotLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(r.adjusted(2, 2, -2, -2), 7, 7)
            p.end()
            return
        p.setPen(QPen(QColor(color), 1))
        p.drawRect(r)
        p.setPen(QColor(hud.accent() if self.accent else hud.TEXT2))
        p.setFont(self.font())
        p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), self.text)
        if self.hasFocus():
            p.setPen(QPen(QColor(hud.TEXT), 1, Qt.PenStyle.DotLine))
            p.drawRect(r.adjusted(2, 2, -2, -2))
        p.end()


class DropOverlay(QWidget):
    """0.15.0-beta.6: drawn over a card (above its dials) while an app is dragged; clicks go through."""

    def __init__(self, card) -> None:
        super().__init__(card)
        self.card = card
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.hide()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint_drop(p, QRectF(self.rect()), self.card.drop_state, self.card.drop_color(), self.card.drop_words())
        p.end()


def show_drop(card) -> None:
    """Show or hide a card's drop overlay for its ``drop_state``."""
    overlay = getattr(card, "_drop_overlay", None)
    if overlay is None:
        overlay = card._drop_overlay = DropOverlay(card)
    if card.drop_state:
        overlay.setGeometry(card.rect())
        overlay.raise_()
        overlay.show()
        overlay.update()
    else:
        overlay.hide()


def paint_drop(p: QPainter, rect: QRectF, state: str, color: str, words: str) -> None:
    """0.15.0-beta.6: a card's look while an app is dragged: a dashed outline on every card it could go to, and the card under
    the pointer lit in its colour with what dropping does."""
    if not state:
        return
    r = rect.adjusted(3, 3, -3, -3)
    if hud.CLEAN:  # 0.15.0-beta.9: rounded, as the cards are; the words on a solid pill
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if state == "over":
            p.setPen(QPen(QColor(color), 2))
            p.setBrush(hud.qcolor(hud.BG, 0.72))
            p.drawRoundedRect(r, 21, 21)
            words = hud.case(words)
            p.setFont(hud.text_font(13.5, 600))
            width = min(r.width() - 24, p.fontMetrics().horizontalAdvance(words) + 36)
            pill = QRectF(r.center().x() - width / 2, r.center().y() - 18, width, 36)
            p.setPen(QPen(QColor(color), 1.5))
            p.setBrush(QColor(looks.CLEAN_PANEL))
            p.drawRoundedRect(pill, 18, 18)
            p.setPen(QColor(hud.TEXT))
            text = p.fontMetrics().elidedText(words, Qt.TextElideMode.ElideRight, int(pill.width() - 20))
            p.drawText(pill, int(Qt.AlignmentFlag.AlignCenter), text)
        else:
            p.setPen(QPen(QColor(hud.EDGE_HI), 1.5, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r, 21, 21)
        return
    if state == "over":
        p.fillRect(r, hud.qcolor(hud.BG, 0.72))
        p.setPen(QPen(QColor(color), 2))
        p.drawRect(r)
        p.setFont(hud.hud_font(13, 700, 6))
        width = min(r.width() - 24, p.fontMetrics().horizontalAdvance(words) + 32)
        pill = QRectF(r.center().x() - width / 2, r.center().y() - 18, width, 36)
        p.fillRect(pill, QColor(hud.PANEL))
        p.setPen(QPen(QColor(color), 1.5))
        p.drawRect(pill)
        p.setPen(QColor(hud.TEXT))
        text = p.fontMetrics().elidedText(words, Qt.TextElideMode.ElideRight, int(pill.width() - 16))
        p.drawText(pill, int(Qt.AlignmentFlag.AlignCenter), text)
    else:
        pen = QPen(QColor(hud.EDGE_HI), 1.5, Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.drawRect(r)


class LinkDiamond(QPushButton):
    """Link: a small diamond between a card's two dials; white and glowing when Broadcast follows Listen. 0.15.0-beta.6: with
    the word LINK (or LINKED) under it: the bare diamond was a mystery."""

    def __init__(self) -> None:
        super().__init__()
        self.setCheckable(True)
        self.setFixedSize(40, 42)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Link Broadcast to Listen")

    def paintEvent(self, _event) -> None:  # noqa: N802
        if hud.CLEAN:  # 0.15.0-beta.9: a round chain button with "Link" or "Linked" under it
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            c = QPointF(self.width() / 2, 13)
            on = self.isChecked()
            p.setPen(QPen(QColor(hud.EDGE_HI), 1))
            p.setBrush(QColor(hud.TEXT if on else hud.PANEL))
            p.drawEllipse(c, 11, 11)
            if self.hasFocus():
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(hud.TEXT), 1, Qt.PenStyle.DotLine))
                p.drawEllipse(c, 12.5, 12.5)
            hud.paint_icon("link")(p, QRectF(c.x() - 6, c.y() - 6, 12, 12), QColor(hud.BG if on else hud.TEXT2))
            p.setFont(hud.text_font(10.5, 500))
            p.setPen(QColor(hud.TEXT if on else hud.DIM))
            p.drawText(QRectF(0, 27, self.width(), 14), int(Qt.AlignmentFlag.AlignCenter), "Linked" if on else "Link")
            p.end()
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QPointF(self.width() / 2, 13)
        path = QPainterPath(QPointF(c.x(), 1))
        path.lineTo(c.x() + 12, c.y())
        path.lineTo(c.x(), 25)
        path.lineTo(c.x() - 12, c.y())
        path.closeSubpath()
        on = self.isChecked()
        if on and not hud.reduce():
            p.setPen(QPen(hud.qcolor(hud.TEXT, 0.3), 5))
            p.drawPath(path)
        p.fillPath(path, QColor(hud.TEXT if on else hud.EDGE_HI))
        hud.paint_icon("link")(p, QRectF(c.x() - 6, c.y() - 6, 12, 12), QColor(hud.BG if on else hud.TEXT))
        p.setFont(hud.hud_font(10, 600, 6))
        p.setPen(QColor(hud.TEXT if on else hud.DIM))
        p.drawText(QRectF(0, 28, self.width(), 14), int(Qt.AlignmentFlag.AlignCenter), "LINKED" if on else "LINK")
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

    def paintEvent(self, event) -> None:  # noqa: N802
        with hud.unscaled():  # 0.15.0-beta.7: "LIVE" fits the ring at any Text size
            self._paint(event)

    def _paint(self, _event) -> None:  # noqa: N802
        if hud.CLEAN:  # 0.15.0-beta.9: a plain circle with the level as an arc
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            c = QPointF(self.width() / 2, self.height() / 2)
            r = min(self.width(), self.height()) / 2 - 10
            box = QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)
            p.setPen(QPen(QColor(hud.SEG_OFF), 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawEllipse(box)
            color = hud.MUTE if self.muted else hud.LIVE
            if not self.muted and self.level > 0.01:
                p.setPen(QPen(QColor(color), 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawArc(box, 90 * 16, int(-360 * min(1.0, self.level) * 16))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(hud.qcolor(color, 0.14))
            p.drawEllipse(c, r - 16, r - 16)
            p.setFont(hud.text_font(14, 600))
            p.setPen(QColor(color))
            p.drawText(
                QRectF(c.x() - 50, c.y() - 12, 100, 24), int(Qt.AlignmentFlag.AlignCenter), "Muted" if self.muted else "Live"
            )
            p.end()
            return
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
        p.setFont(hud.hud_font(max(10.0, 8.5 * k), 700, 24))  # 0.15.0-beta.6: at least 10 px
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


def mic_heard(mixer, strip) -> list:
    """The mixes your microphone is in (their ids), from its channel's mutes and levels."""
    channel = getattr(strip, "channel", None)
    if channel is None:
        return [MONITOR, STREAM]
    return [mix.id for mix in mixer.mixes if not channel.mutes.get(mix.id, False) and channel.levels.get(mix.id, 0.0) > MIN_DB]


def mic_where(mixer, strip) -> str:
    """0.14.0-beta.5: which mixes your microphone is in. 0.15.0-beta.6: in words about you ("You don't hear yourself": Sluice
    starts that way), not about mixes ("In Broadcast only")."""
    heard = mic_heard(mixer, strip)
    names = {MONITOR: "Listen", STREAM: "Broadcast"}
    if not heard:
        return "Muted in both mixes"
    main = [m for m in heard if m in (MONITOR, STREAM)]
    if main == [STREAM]:
        return "You don't hear yourself"
    if main == [MONITOR]:
        return "Only in your headphones"
    if main == [MONITOR, STREAM]:
        return "You hear yourself too"
    return "In " + " and ".join(names.get(m, mixer.mix(m).label) for m in heard)


def mic_headline(engine, strip) -> tuple:
    """0.15.0-beta.6: what the big line over your microphone says, and its colour: what really reaches the stream ("YOU'RE
    LIVE" was shown even with the microphone off the Broadcast mix, or with Broadcast muted)."""
    if engine.mic_muted:
        return "MUTED", hud.MUTE_TEXT
    if STREAM not in mic_heard(engine.mixer, strip):
        return "NOT ON STREAM", hud.WARN
    if engine.mixer.mix(STREAM).mute:
        return "STREAM MUTED", hud.MUTE_TEXT
    return "LIVE ON STREAM", hud.TEXT


SHORT_NAMES = {  # 0.15.0-beta.6: for a narrow voice-chain module, in place of cutting the name off
    "ECHO REDUCER": "DE-ECHO",
    "NOISE REDUCER": "DENOISE",
    "COMPRESSOR": "COMP",
    "NOISE GATE": "GATE",
    "HIGH-PASS": "HPF",
    "3-BAND EQ": "EQ",
}


CLEAN_SHORT_NAMES = {  # 0.15.0-beta.9: the same, as the Clean look writes them
    "ECHO REDUCER": "De-echo",
    "NOISE REDUCER": "Denoise",
    "COMPRESSOR": "Comp",
    "NOISE GATE": "Gate",
    "HIGH-PASS": "HPF",
    "3-BAND EQ": "EQ",
}


CLEAN_PAIR = ("ECHO REDUCER", "NOISE REDUCER")
CLEAN_LONGEST_NAME = "Noise Reducer"


class ObsStreamPanel(QWidget):
    """0.15.0-beta.10: on a channel that carries what OBS itself plays (its audio monitoring), in place of the Broadcast dial.
    That dial did nothing: OBS mixes its own sound into your stream itself, at each source's fader in OBS. Connected to
    OBS, the button opens the list of those sources with their faders; not connected, it says where to set them."""

    def __init__(self, view, width: int, height: int) -> None:
        super().__init__()
        self.view = view
        self.setFixedSize(width, height)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 4, 0, 0)
        box.setSpacing(4)
        centre = Qt.AlignmentFlag.AlignHCenter
        self.caption = _label("BROADCAST", font=hud.hud_font(10, 600, 16), color=hud.CAST_TEXT)
        box.addWidget(self.caption, 0, centre)
        box.addStretch(1)
        self.big = _label("SET IN OBS", font=hud.hud_font(15, 700, 6))
        box.addWidget(self.big, 0, centre)
        self.small = _label("", color=hud.DIM)
        box.addWidget(self.small, 0, centre)
        box.addStretch(1)
        self.button = hud.HudButton("Sources", "cast", height=26)
        self.button.setFixedWidth(width)
        self.button.clicked.connect(self._open)
        box.addWidget(self.button, 0, centre)
        self.sync()

    def _open(self) -> None:
        window = self.view.window_
        if self.view.engine.obs.connected:
            window.open_obs_sources()
        else:
            window.open_settings("Set up your apps")

    def sync(self) -> None:
        state = self.view.engine.obs
        if state.connected:
            count = len(state.own_sources())
            self.big.setText(f"{count} IN OBS" if count else "NONE YET")
            self.small.setText("sound sources" if count != 1 else "sound source")
            self.button.setText("Sources")
            self.button.setAccessibleName("OBS sources")
            tip = (
                "OBS mixes its own sound sources into your stream itself. Sources opens them with their faders "
                "(the level on your stream). The Listen dial here is how loud you hear them."
            )
        else:
            self.big.setText("SET IN OBS")
            self.small.setText("its own faders")
            self.button.setText("Connect")
            self.button.setAccessibleName("How to connect Sluice to OBS")
            tip = (
                "OBS mixes its own sound sources into your stream itself: their level on your stream is each source's "
                "fader in OBS, not a dial in Sluice. The Listen dial here is how loud you hear them. Connected to OBS, "
                "Sluice shows those faders here (Connect says how)."
            )
        for part in (self, self.big, self.small, self.button):
            part.setToolTip(tip)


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
        """The value line, with a short form for a narrow module (0.15.0-beta.6: "LOW −1 · HIGH…" was cut off)."""
        self.level = mic_db
        kind = self.effect.type
        self.short = ""
        if self.effect.bypass:
            self.value = "OFF"
        elif kind == "noise_gate":
            talking = mic_db > self.param("threshold_db", -40)
            self.value, self.short = ("OPEN · TALKING", "OPEN") if talking else ("CLOSED · HUSHED", "CLOSED")
        elif kind == "compressor":
            th, ratio = self.param("threshold_db", -18), self.param("ratio", 3)
            gr = max(0.0, (mic_db - th) * (1 - 1 / max(1.0, ratio)))
            self.value, self.short = f"GR −{gr:.1f} DB", f"−{gr:.1f} DB"
        elif kind == "limiter":
            ceiling = f"{self.param('threshold_db', -2):.1f}".replace("-", "−")
            self.value, self.short = f"CEILING {ceiling} DB", f"{ceiling} DB"
        elif kind == "eq":
            low = f"{self.param('low_db', -2):+.0f}".replace("-", "−")
            high = f"{self.param('high_db', 1):+.0f}".replace("-", "−")
            self.value, self.short = f"LOW {low} · HIGH {high}", f"{low} / {high}"
        else:
            self.value = "ON"
        if (self.value, round(mic_db)) != getattr(self, "_shown", None):
            self._shown = (self.value, round(mic_db))
            self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        if hud.CLEAN:  # 0.15.0-beta.9: the effect's name and whether it is on; the graphs stay in the Effects window
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            on = not self.effect.bypass
            p.setPen(QPen(QColor(hud.EDGE), 1))
            p.setBrush(QColor(hud.PANEL if not self.underMouse() else hud.EDGE))
            p.drawRoundedRect(r, 10, 10)
            if self.hasFocus():
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(hud.TEXT), 1, Qt.PenStyle.DotLine))
                p.drawRoundedRect(r.adjusted(2, 2, -2, -2), 8, 8)
            p.setPen(QColor(hud.TEXT if on else hud.DIM))
            room = int(r.width() - 20)
            # The whole name where it fits, its short name where it does not. The two reducers change together (the boxes
            # of a chain are equally wide, and "Echo Reducer" beside "Denoise" looked like a mistake).
            p.setFont(hud.text_font(12.5, 500))
            name = self.effect.name
            widest = CLEAN_LONGEST_NAME if name.upper() in CLEAN_PAIR else name
            if p.fontMetrics().horizontalAdvance(widest) > room:
                name = CLEAN_SHORT_NAMES.get(name.upper(), name)
            name = p.fontMetrics().elidedText(name, Qt.TextElideMode.ElideRight, room)
            p.drawText(QRectF(r.left() + 11, r.top() + 8, r.width() - 20, 18), int(Qt.AlignmentFlag.AlignVCenter), name)
            p.setFont(hud.text_font(11, 500))
            p.setPen(QColor(hud.DIM))
            p.drawText(QRectF(r.left() + 11, r.bottom() - 26, 40, 18), int(Qt.AlignmentFlag.AlignVCenter), "On" if on else "Off")
            sw = QRectF(r.right() - 42, r.bottom() - 26, 32, 18)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(hud.LIVE if on else hud.SEG_OFF))
            p.drawRoundedRect(sw, 9, 9)
            p.setBrush(QColor("#ffffff" if on else hud.DIM))
            p.drawEllipse(QPointF(sw.right() - 9 if on else sw.left() + 9, sw.center().y()), 6.5, 6.5)
            p.end()
            return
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
        fits = False
        for size, spacing in ((10.5, 10), (10.0, 4), (10.0, 0)):  # 0.15.0-beta.6: never under 10 px (it went down to 8.5)
            font = hud.hud_font(size, 600, spacing)
            p.setFont(font)
            if p.fontMetrics().horizontalAdvance(text) <= room.width():
                fits = True
                break
        if not fits and not narrow:  # the name matters more than the module's number: it takes the number's room
            narrow = True
            room = QRectF(r.left() + 10, r.top() + 7, r.width() - 26, 16)
        if p.fontMetrics().horizontalAdvance(text) > room.width():  # the short names audio people use
            text = SHORT_NAMES.get(text, text)
        p.setPen(QColor(hud.TEXT if on else hud.DIM))
        name = p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(room.width()))
        p.drawText(room, int(Qt.AlignmentFlag.AlignVCenter), name)
        if not narrow:
            p.setFont(hud.mono_font(10, 500))
            p.setPen(QColor(hud.DIM))
            p.drawText(
                QRectF(r.right() - 38, r.top() + 7, 24, 16),
                int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight),
                f"{self.index:02d}",
            )
        hud.square_light(p, QPointF(r.right() - 9, r.top() + 15), 5, hud.LIVE if on else hud.EDGE_HI, glow=on)
        viz = QRectF(r.left() + 11, r.top() + 28, r.width() - 22, 30)
        self._viz(p, viz, on)
        p.setFont(hud.mono_font(10, 500))  # 0.15.0-beta.6: 10 px (it was 9), and the short form when the long one does not fit
        p.setPen(QColor(hud.DIM))
        text = self.value
        if p.fontMetrics().horizontalAdvance(text) > r.width() - 16 and getattr(self, "short", ""):
            text = self.short
        value = p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(r.width() - 16))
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
        self.mic_panel.setFixedWidth(380)  # 0.14.0-beta.2: at least 380; 0.15.0-beta.8: a set width (see _fit_mic_panel)
        mic = QHBoxLayout(self.mic_panel)
        mic.setContentsMargins(18, 14, 18, 14)
        mic.setSpacing(18)
        self.ring = MicRing(150)
        self.ring.clicked.connect(lambda _c=False: self.window_.toggle_mic_mute())
        mic.addWidget(self.ring)
        text = QVBoxLayout()
        text.setSpacing(6)
        text.addStretch(1)
        self.mic_line = _label(
            "MICROPHONE", font=hud.mono_font(10.5, 500), color=hud.DIM, wrap=True
        )  # (0.15.0-beta.7: wraps: at Larger text it was cut off)
        self.mic_title = FitLabel("LIVE ON STREAM")  # 0.15.0-beta.6: drawn smaller in a narrow window
        self.mic_title.setProperty("hudfont", hud.hud_font(26, 700, 8))
        self.mic_title.setStyleSheet(_css(hud.hud_font(26, 700, 8), hud.TEXT))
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
        self.preset_line = _label("", font=hud.mono_font(10.5, 500), color=hud.DIM)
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
        # 0.15.0-beta.6: Audio health, where the Output panel was (its device picker, Copy name and Hear button moved into the
        # Headphones and Stream blocks on the right)
        from .ui_health import HealthPanel

        self.health = HealthPanel(self.window_)
        row.addWidget(self.health, 0)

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
            self.modules_row.addWidget(_label("IN", font=hud.mono_font(10, 500), color=hud.DIM))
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
            module.update_live(getattr(self, "_last_db", -90.0))  # (0.15.0-beta.8: a rebuilt module shows its value at once)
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
            self.modules_row.addWidget(_label("OUT", font=hud.mono_font(10, 500), color=hud.DIM))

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

    HEADLINES = ("LIVE ON STREAM", "NOT ON STREAM", "STREAM MUTED", "UNPLUGGED", "MUTED")

    def _fit_mic_panel(self) -> None:
        """0.15.0-beta.8: the mic panel's width comes from the widest headline it can show and the window's width, never from
        the headline it shows now: muting ("LIVE ON STREAM" -> "MUTED") narrowed it by 57 px and slid the voice chain over."""
        from PySide6.QtGui import QFontMetrics

        metrics = QFontMetrics(hud.hud_font(26, 700, 8))
        widest = max(metrics.horizontalAdvance(h) for h in self.HEADLINES) + 6
        wanted = 150 + 18 + 36 + widest
        health = self.health.width() if self.health.isVisible() else 0
        room = self.width() - 240 - health - 2 * 14
        width = max(380, min(wanted, room))
        if self.mic_panel.width() != width or self.mic_panel.minimumWidth() != width:
            self.mic_panel.setFixedWidth(width)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit_mic_panel()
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
            title, color = mic_headline(engine, strip)
            self.mic_title.setText(title)
            _recolor(self.mic_title, color)
            self.mic_sub.setText(
                "Nobody hears you · Ctrl+M to unmute" if muted else mic_where(engine.mixer, strip) + " · Ctrl+M to mute"
            )
        if strip is not None:
            names = [strip._device_text(d)[0] for d in strip.channel.devices]
            self.device_button.setText((names[0] if names else "Microphone") + " ▾")
            self.device_button.updateGeometry()
        presets = self._preset_words(strip)
        self.preset_line.setText(presets)
        if strip is not None and len(self.modules) != len(self._shown_effects(list(strip.channel.effects))):
            self.rebuild_chain()
        for module in self.modules:
            module.update()

    def update_recorders(self) -> None:
        """The Audio health panel's "OBS records: …" line, from what the doubled-audio check saw."""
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
        self.health.set_recorders(text)

    def update_warning(self) -> None:
        """0.15.0-beta.6: warnings live in the top bar's "needs a look" panel now (the Output panel and its strip are gone)."""

    def _preset_words(self, strip) -> str:
        if strip is None:
            return ""
        try:
            from . import presets

            parts = []
            for axis, word in (("room", "ROOM"), ("voice", "VOICE")):
                name, changed = presets.axis_state(strip.channel.effects, axis)
                if name:
                    parts.append(f"{hud.caps(word.capitalize())} {hud.caps(name)}{' *' if changed else ''}")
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
        self._last_db = db
        for module in self.modules:
            module.update_live(db)


# ---------------------------------------------------------------------------------------------------------------- the mix
def _dimmed(color: str) -> str:
    """A channel's colour at half strength over the panel's edge: a card that is playing, without looking like a status."""
    a, b = QColor(color), QColor(hud.EDGE)
    return QColor((a.red() + b.red()) // 2, (a.green() + b.green()) // 2, (a.blue() + b.blue()) // 2).name()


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
        self.drop_state = ""  # 0.15.0-beta.6: "maybe" while an app is dragged, "over" while it is over this card
        self.setAcceptDrops(True)
        self.dials: dict = {}
        self.mutes: dict = {}
        self.setAccessibleName(self.channel.label)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 16)
        outer.setSpacing(10)
        head = QHBoxLayout()
        head.setSpacing(10)
        letter = (self.channel.label[:1] or "?").upper()
        head.addWidget(Monogram(letter, self._tint(), 38 if hud.CLEAN else 34))
        names = QVBoxLayout()
        names.setSpacing(4)
        top = QHBoxLayout()
        top.setSpacing(8)
        self.name = (
            _label(self.channel.label, font=hud.text_font(16.5, 650), shrink=True)  # 0.15.0-beta.9: as written, larger
            if hud.CLEAN
            else _label(self.channel.label.upper(), font=hud.hud_font(15, 600, 10), shrink=True)
        )  # a long name ends in "…"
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
            if mix.id == MONITOR:
                dial.mute_color = CALM_MUTE
            dial.changed.connect(partial(self._on_level, mix.id))
            column.addWidget(dial, 0, Qt.AlignmentFlag.AlignHCenter)
            mute = hud.HudButton("Mute", hud.mix_tone(mix.id), checkable=True, height=26)
            # 0.15.0-beta.10: the icon always with one or two mixes (its slash says "muted"); the button is then never
            # narrower than the icon and "MUTED" need. With three mixes the word alone fits.
            if size >= 120 or len(mixes) <= 2:
                mute.icon_painter = hud.paint_icon(hud.mix_icon(mix.id))
            mute.setFixedWidth(max(size, 116) if len(mixes) <= 2 else size)
            mute.calm = mix.id == MONITOR  # 0.15.0-beta.9: a muted Listen is calm; only a mute that leaves the stream is red
            mute.slash = True
            if hud.CLEAN:  # 0.15.0-beta.9: a small round icon toggle under the dial
                mute.round = True
                mute.icon_painter = hud.paint_icon(hud.mix_icon(mix.id))
                mute.setFixedSize(40, 40)  # (the style sheet's least height for a button)
            mute.clicked.connect(
                lambda _c=False, mix_id=mix.id, b=mute: self._on_mute(mix_id, b.isChecked())
            )  # (state read back: PySide gives a partial no argument)
            column.addWidget(mute, 0, Qt.AlignmentFlag.AlignHCenter)
            if mix.id == STREAM:
                # 0.15.0-beta.10: shown in place of the dial and its mute on a channel that carries OBS's own sound
                wide = max(size, 116) if len(mixes) <= 2 else size
                self.obs_panel = ObsStreamPanel(view, wide, size + 6 + mute.sizeHint().height())
                self.obs_panel.hide()
                column.addWidget(self.obs_panel, 0, Qt.AlignmentFlag.AlignHCenter)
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

    def _add_app(self) -> None:
        """0.15.0-beta.6: the empty card's "+ Add an app" opens the app picker."""
        self.strip._add_installed()
        self.view.after_change()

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
        entries = self._tag_entries()
        self.tags = [self._make_tag(entry) for entry in entries[:2]]
        for tag in self.tags:
            self.tags_row.addWidget(tag)
        if not entries:
            words = "Every app on no other channel" if getattr(self.channel, "is_desktop", False) else None
            if words is None:  # 0.15.0-beta.6: a button, not a hint ("Nothing here yet · ⋯ to add an app")
                add = TagButton("+ Add an app", self._add_app, f"Choose the apps that play on {self.channel.label}", True)
                self.add_app_button = add
                self.tags_row.addWidget(add, 0)
                self.tags_row.addStretch(1)
            else:
                hint = _label(words, font=hud.text_font(11.5), color=hud.DIM, shrink=True)
                self.tags_row.addWidget(hint, 1)
        else:
            if len(entries) > 2:  # 0.15.0-beta.6: a button that opens every chip (they can be dragged from there too)
                more = TagButton(f"+{len(entries) - 2}", None, "Show all: " + ", ".join(e[2] for e in entries[2:]))
                more.slot = lambda b=more: self._show_all_tags(b)
                self.tags_row.addWidget(more)
                self.more_button = more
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

    def _tag_entries(self) -> list:
        """0.15.0-beta.6: [(kind, key, name)]: the channel's devices ("device"), then its apps ("app"), playing ones first."""
        entries = [("device", d, self.strip._device_text(d)[0]) for d in self.channel.devices]
        engine = self.engine
        playing = []
        for stream in getattr(engine, "streams", []) or []:
            channel = engine.channel_for_stream(stream)
            if channel is self.channel or (channel is None and getattr(self.channel, "is_desktop", False)):
                if stream.assign_key not in playing:
                    playing.append(stream.assign_key)
        if getattr(self.channel, "is_desktop", False):
            keys = playing
        else:
            apps = list(self.channel.apps)
            keys = [a for a in apps if a in playing or engine.catalog.expand(a) & set(playing)] + apps
        seen = set()
        for key in keys:
            if key not in seen:
                seen.add(key)
                entries.append(("app", key, engine.app_label(key)))
        return entries

    def _make_tag(self, entry) -> "Tag":
        kind, key, name = entry
        if kind != "app":
            return Tag(name, self._light if hasattr(self, "_light") else hud.SEG_OFF)
        locked = self.engine.routed_elsewhere(key) if hasattr(self.engine, "routed_elsewhere") else ""
        tag = Tag(name, getattr(self, "_light", hud.SEG_OFF), key=key, owner=self, locked=locked)
        tag.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        return tag

    def _show_all_tags(self, button) -> None:
        from PySide6.QtWidgets import QFrame

        popup = QFrame(self, Qt.WindowType.Popup)
        popup.setStyleSheet(f"QFrame {{ background: {hud.PANEL}; border: 1px solid {hud.EDGE_HI}; }}")
        lay = QVBoxLayout(popup)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)
        on = f"On {self.channel.label}" if hud.CLEAN else f"ON {self.channel.label.upper()}"
        lay.addWidget(_label(on, font=hud.hud_font(10, 600, 16), color=hud.DIM))
        for entry in self._tag_entries():
            lay.addWidget(self._make_tag(entry))
        lay.addWidget(_label("Drag one onto another card to move it.", font=hud.text_font(11.5), color=hud.DIM))
        popup.adjustSize()
        popup.move(button.mapToGlobal(button.rect().bottomLeft()))
        popup.show()
        self._tags_popup = popup

    def chip_menu(self, tag) -> None:
        """0.15.0-beta.6: a click on an app's chip: Move to (each channel), New channel for this app, Remove from channel."""
        key = tag.key
        if not key:
            return
        window = self.window_
        menu = QMenu(self)
        if tag.locked:
            info = menu.addAction(f"{tag.text} is on {tag.locked}, which another program chose")
            info.setEnabled(False)
            menu.exec(tag.mapToGlobal(tag.rect().bottomLeft()))
            menu.deleteLater()
            return
        move = menu.addMenu("Move to")
        for channel in self.engine.mixer.channels:
            if channel is self.channel:
                continue
            move.addAction(channel.label, lambda cid=channel.id: window.move_app(key, cid))
        menu.addAction("New channel for this app", lambda: window.move_app(key, None, new_channel=True))
        if not getattr(self.channel, "is_desktop", False):
            menu.addSeparator()
            menu.addAction("Remove from channel", lambda: window.move_app(key, None))
        menu.exec(tag.mapToGlobal(tag.rect().bottomLeft()))
        menu.deleteLater()
        self.view.after_change()

    # ---------------------------------------------------------------- 0.15.0-beta.6: dropping an app here
    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasFormat(APP_MIME) and self.view.dragging_from is not self.channel:
            self.set_drop("over")
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, _event) -> None:  # noqa: N802
        if getattr(self, "drop_state", "") == "over":
            self.set_drop("maybe")

    def dropEvent(self, event) -> None:  # noqa: N802
        key = bytes(event.mimeData().data(APP_MIME)).decode("utf-8")
        self.set_drop("")
        event.acceptProposedAction()
        target = None if getattr(self.channel, "is_desktop", False) else self.channel.id
        window, view = self.window_, self.view
        QTimer.singleShot(
            0, lambda: (window.move_app(key, target), view.after_change())
        )  # (after the drop: cards may be rebuilt)

    def drop_words(self) -> str:
        if getattr(self.channel, "is_desktop", False):
            return f"Drop to take {self.view.dragging_name} off its channel"
        return f"Drop to move {self.view.dragging_name} here"

    def drop_color(self) -> str:
        return self._tint()

    def set_drop(self, state: str) -> None:
        self.drop_state = state
        show_drop(self)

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
        own = self.channel.id in self.view.obs_own_ids
        panel = getattr(self, "obs_panel", None)
        if panel is not None:
            if own != panel.isVisibleTo(self):
                panel.setVisible(own)
                self.dials[STREAM].setVisible(not own)
                self.mutes[STREAM].setVisible(not own)
                self.link.setVisible(not own and len(self.dials) >= 2)  # (nothing to link: the panel is not a dial)
            if own:
                panel.sync()
        for mix_id, dial in self.dials.items():
            dial.set_db(self.channel.levels.get(mix_id, 0.0))
            muted = bool(self.channel.mutes.get(mix_id)) or (bool(self.channel.devices) and self.engine.mic_muted)
            dial.set_muted(muted)
            dial.set_linked(linked)
            dial.set_style(style)
            mute = self.mutes[mix_id]
            mute.setChecked(bool(self.channel.mutes.get(mix_id)))
            mute.setText("Muted" if mute.isChecked() else "Mute")
            # 0.15.0-beta.7: red only when it takes this channel off your stream (Broadcast, a recording); a Listen mute is the
            # usual filled blue (the Mic's Listen is muted by default: beta.6 made every new setup look alarming)
            mute.tone = "danger" if (mute.isChecked() and mix_id != MONITOR) else hud.mix_tone(mix_id)
            mute.update()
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
            # 0.15.0-beta.10: at half strength (Browser's orange was Broadcast's, Music's yellow close to a warning's)
            self.edge = _dimmed(self._tint()) if sounding else hud.EDGE
            self.update()


CALM_MUTE = "#5d6878"  # 0.15.0-beta.7: a muted Listen dial's ring (grey: only a mute that leaves your stream is red)
LIT_HOLD = 0.6  # seconds a card stays lit after its sound stops (so speech does not flicker it)
MASTER_W = 300  # 0.15.0-beta.6: Headphones and Stream, each with where it goes (it was 236: one dial and two buttons a mix)


class MasterCard(hud.Panel):
    """0.15.0-beta.6: the right-hand column as one block per mix, HEADPHONES (Listen) and STREAM (Broadcast): where it goes at
    the top (the Listen device picker; the name OBS uses, with Copy), its dial, a light saying whether the level is fine, the
    limiter is catching peaks or it is too loud (the limiter's button went to Settings › Audio: it stays on), its mute (the
    whole block turns red when muted) and, for Headphones, Hear my stream."""

    def paintEvent(self, event) -> None:  # noqa: N802
        if hud.CLEAN:  # 0.15.0-beta.9: the column is not a box in the Clean look: Headphones and Stream are cards
            return
        super().paintEvent(event)

    def __init__(self, view: "ConsoleView") -> None:
        super().__init__(hud.TEXT, edge=hud.EDGE_HI)
        self.setFixedWidth(MASTER_W)
        self.view = view
        self.window_ = view.window_
        self.engine = view.window_.engine
        self.dials: dict = {}
        self.mutes: dict = {}
        self.dests: dict = {}
        self.blocks: dict = {}
        self.states: dict = {}
        self.muted_lines: dict = {}
        self.watches: dict = {}
        self.level_states: dict = {}
        self.copy_buttons: dict = {}
        self.listen_device = None
        self.copy_button = None
        self.hear_button = None
        self.parts: dict = {}
        self.mode = ""
        outer = QVBoxLayout(self)
        clean = hud.CLEAN  # no outer box: Headphones and Stream are cards of their own, as wide as the column
        outer.setContentsMargins(*((0, 0, 0, 0) if clean else (14, 14, 14, 14)))
        outer.setSpacing(14 if clean else 10)
        mixes = self.engine.mixer.mixes
        for mix in mixes:
            block = hud.Panel(hud.mix_color(mix.id), edge=hud.EDGE)
            box = QVBoxLayout(block)
            box.setContentsMargins(14, 12, 14, 12)
            box.setSpacing(7)
            title = _label(
                {MONITOR: "HEADPHONES", STREAM: "STREAM"}.get(mix.id, mix.label.upper()), font=hud.hud_font(15, 600, 8)
            )
            tag_color = {MONITOR: hud.LISTEN_TEXT, STREAM: hud.CAST_TEXT}.get(mix.id, hud.RECORD_TEXT)
            tag = _label(f"{mix.label.upper()} MIX", font=hud.mono_font(10, 600), color=tag_color)
            if mix.id == MONITOR:
                where = hud.HudButton("Default output ▾", "listen", height=28)
                where.setFont(hud.mono_font(10.5, 500))
                where.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
                where.clicked.connect(self._listen_menu)
                self.listen_device = where
                self.dests[mix.id] = where
                dest_parts = [where]
            else:
                dest = _label("", font=hud.text_font(12), color=hud.TEXT2, shrink=True)
                copy = hud.HudButton("Copy", hud.mix_tone(mix.id), height=24)
                copy.clicked.connect(lambda _c=False, mix_id=mix.id: self._copy_name(mix_id))
                self.dests[mix.id] = dest
                self.copy_buttons[mix.id] = copy
                if mix.id == STREAM:
                    self.copy_button = copy
                dest_parts = [dest, copy]
            dial = Dial(mix.label, hud.mix_color(mix.id), size=128, big=True)
            dial.caption_optional = True
            if mix.id == MONITOR:
                dial.mute_color = CALM_MUTE
            dial.changed.connect(partial(self._on_level, mix.id))
            state = _label("", font=hud.mono_font(10.5, 700), shrink=True)
            muted_line = _label("", font=hud.hud_font(10.5, 700, 10), color=hud.MUTE, shrink=True)
            muted_line.hide()
            keys = {MONITOR: "Ctrl+Shift+L", STREAM: "Ctrl+Shift+B"}.get(mix.id, "")
            mute = hud.HudButton("Mute", hud.mix_tone(mix.id), checkable=True, height=30)
            mute.calm = mix.id == MONITOR  # 0.15.0-beta.9
            mute.slash = True  # 0.15.0-beta.10: with its mix's icon, so that the line through it shows
            mute.icon_painter = hud.paint_icon(hud.mix_icon(mix.id))
            mute.setAccessibleName(f"Mute {mix.label}")
            mute.setToolTip(f"Mute {mix.label}" + (f" ({keys})" if keys else ""))
            mute.clicked.connect(lambda _c=False, mix_id=mix.id, b=mute: self._on_mute(mix_id, b.isChecked()))
            hear = None
            if mix.id == MONITOR:
                hear = hud.HudButton("Hear my stream", "cast", checkable=True, height=30)
                hear.setAccessibleName("Hear my stream")
                hear.setToolTip(
                    "Hear my stream: play the Broadcast mix in your headphones, so you hear exactly what your audience hears "
                    "(Ctrl+H)"
                )
                hear.clicked.connect(lambda _c=False: self.window_.toggle_hear_broadcast())
                self.hear_button = hear
            outer.addWidget(block)
            self.parts[mix.id] = {
                "box": box,
                "title": title,
                "tag": tag,
                "dest": dest_parts,
                "dial": dial,
                "state": state,
                "muted": muted_line,
                "mute": mute,
                "hear": hear,
            }
            self.dials[mix.id] = dial
            self.mutes[mix.id] = mute
            self.blocks[mix.id] = block
            self.states[mix.id] = state
            self.muted_lines[mix.id] = muted_line
            self.watches[mix.id] = health.LevelWatch()
            self.level_states[mix.id] = "ok"
        # 0.15.0-beta.9: no stretch under the last block. The column ends just below Stream (it reached the bottom of the
        # window, with an empty box under Stream); ConsoleView puts the space under it.
        self.arrange("tall" if len(mixes) <= 2 else "medium", 128 if len(mixes) <= 2 else 100)
        self.sync()

    # ---------------------------------------------------------------- 0.15.0-beta.7: fitting the window's height
    # (layout, dial size), roomiest first
    MODES = (("tall", 128), ("medium", 112), ("medium", 100), ("medium", 88), ("medium", 80), ("compact", 96), ("compact", 80))

    def arrange(self, mode: str, size: int = 0) -> None:
        """Lay each block out for ``mode``: "tall" (a 128 px dial, a row each), "medium" (a 100 px dial, Mute and Hear side by
        side) or "compact" (an 80 px dial beside its controls). beta.6 had only the tall one, 673 px high: in an 860 px window
        the Stream block was below the edge, and at 1000x680 out of sight."""
        size = size or {"tall": 128, "medium": 100, "compact": 80}[mode]
        if (mode, size) == (self.mode, getattr(self, "dial_size", 0)):
            return
        self.mode, self.dial_size = mode, size
        tall = mode == "tall"
        for mix_id, part in self.parts.items():
            part["dial"].set_size(size)
            part["dial"].caption_optional = size < 120  # (a small dial: the block's title names the mix)
            part["mute"].setFixedHeight(30 if tall else 26)
            if part["hear"] is not None:
                part["hear"].setFixedHeight(30 if tall else 26)
            for widget in part["dest"]:
                if isinstance(widget, QPushButton):
                    widget.setFixedHeight(
                        (28 if widget is self.listen_device else 24) if tall else 24 if widget is self.listen_device else 22
                    )
            if mode == getattr(self, "_laid_out", ""):
                continue
            box = part["box"]
            _empty(box)
            hear = part["hear"]
            buttons = QHBoxLayout()
            buttons.setSpacing(8)
            buttons.addWidget(part["mute"], 1)
            if hear is not None:
                buttons.addWidget(hear, 1)
            dest = QHBoxLayout()
            dest.setSpacing(8)
            for i, widget in enumerate(part["dest"]):
                dest.addWidget(widget, 1 if i == 0 else 0)
            if mode == "compact":
                part["tag"].hide()
                box.setSpacing(5)
                box.setContentsMargins(10, 8, 10, 8)
                row = QHBoxLayout()
                row.setSpacing(8)
                row.addWidget(part["dial"], 0, Qt.AlignmentFlag.AlignVCenter)
                side = QVBoxLayout()
                side.setSpacing(4)
                side.addWidget(part["title"])
                side.addLayout(dest)
                side.addWidget(part["state"])
                side.addWidget(part["muted"])
                side.addLayout(buttons)
                row.addLayout(side, 1)
                box.addLayout(row)
                continue
            part["tag"].show()
            box.setSpacing(7 if mode == "tall" else 3)
            if hud.CLEAN:  # (a card of its own: the padding of a channel's card)
                box.setContentsMargins(16, 14, 16, 14) if mode == "tall" else box.setContentsMargins(14, 10, 14, 10)
            else:
                box.setContentsMargins(14, 12, 14, 12) if mode == "tall" else box.setContentsMargins(12, 8, 12, 8)
            head = QHBoxLayout()
            head.addWidget(part["title"])
            head.addStretch(1)
            head.addWidget(part["tag"])
            box.addLayout(head)
            box.addLayout(dest)
            box.addWidget(part["dial"], 0, Qt.AlignmentFlag.AlignHCenter)
            box.addWidget(part["state"], 0, Qt.AlignmentFlag.AlignHCenter)
            box.addWidget(part["muted"], 0, Qt.AlignmentFlag.AlignHCenter)
            if mode == "tall":
                box.addWidget(part["mute"])
                if hear is not None:
                    box.addWidget(hear)
            else:
                box.addLayout(buttons)
        self._laid_out = mode
        self.sync_hear()
        for part in self.parts.values():
            part["box"].invalidate()
            part["box"].activate()
            part["box"].parentWidget().updateGeometry()
        self.layout().invalidate()
        self.layout().activate()
        self.updateGeometry()

    def fit(self, height: int) -> None:
        """Take the roomiest layout that fits ``height`` (the column's visible height); the smallest one otherwise (the column
        scrolls then)."""
        modes = self.MODES if len(self.parts) <= 2 else self.MODES[2:]
        for mode, size in modes:
            self.arrange(mode, size)
            if self.sizeHint().height() <= height:
                return
        self.arrange(*modes[-1])

    def sync_hear(self) -> None:
        hear = self.hear_button
        if hear is None:
            return
        on = self.engine.hear_broadcast
        hear.setChecked(on)
        hear.setFont(hud.hud_font(10.5 if self.mode == "medium" else 12, 600, 4 if self.mode == "medium" else 10))
        if self.mode == "compact":
            hear.setText("Hearing" if on else "Hear")
        elif self.mode == "medium":
            hear.setText("Hearing" if on else "Hear stream")
        else:
            hear.setText("Hearing my stream" if on else "Hear my stream")

    def _on_level(self, mix_id: str, db: float) -> None:
        self.engine.set_master(mix_id, db)
        self.view.after_change(rebuild=False)

    def _on_mute(self, mix_id: str, on: bool) -> None:
        self.engine.set_master_mute(mix_id, on)
        self.view.after_change(rebuild=False)

    def _copy_name(self, mix_id: str = STREAM) -> None:
        mix = self.engine.mixer.mix(mix_id)
        QGuiApplication.clipboard().setText(mix.source_description)
        self.window_.say(f"Copied “{mix.source_description}”. Choose it as the microphone in OBS or your recording app.")

    def _listen_menu(self) -> None:
        """Where the Listen mix plays. 0.14.0-beta.3: "Your normal output" really is the system default ("" — beta.1 and beta.2
        sent None, which is "no output", so Listen went silent while the menu ticked "normal output"); "None" is back; stereo
        devices come first, and a device with more than two channels is marked, as the old picker did."""
        menu = self.build_listen_menu()
        menu.exec(self.listen_device.mapToGlobal(self.listen_device.rect().bottomLeft()))
        menu.deleteLater()

    def build_listen_menu(self) -> QMenu:
        engine = self.engine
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
            loud = mix.id != MONITOR  # 0.15.0-beta.7: muting Headphones is not an alarm; muting the stream is
            mute.tone = "danger" if (mix.mute and loud) else hud.mix_tone(mix.id)
            mute.update()
            dest = self.dests[mix.id]
            if mix.id == MONITOR:
                dest.setText(listen_text(engine, short=True) + " ▾")
                dest.setToolTip(f"Listen plays to {listen_text(engine, lower=True)}. Click to choose another output.")
            else:
                who = "OBS uses " if mix.id == STREAM else "Apps use "
                dest.setText(who + mix.source_description)
                dest.setToolTip(f"Choose “{mix.source_description}” in OBS (or any recording app) as its microphone")
                copy = self.copy_buttons.get(mix.id)
                if copy is not None:
                    copy.setToolTip(f"Copy “{mix.source_description}”, the name to choose in OBS or your recording app")
            line = self.muted_lines[mix.id]
            block = self.blocks[mix.id]
            if mix.mute:
                line.setText(
                    "STREAM MUTED · NOTHING GOES OUT"
                    if mix.id == STREAM
                    else "HEADPHONES MUTED"
                    if mix.id == MONITOR
                    else f"{mix.label.upper()} MUTED"
                )
                line.show()
                _recolor(line, hud.MUTE if loud else hud.LISTEN_TEXT)
                self.states[mix.id].hide()
                block.edge = hud.MUTE if loud else hud.LISTEN
            else:
                line.hide()
                self.states[mix.id].show()
                block.edge = hud.EDGE
                self._show_level(mix.id, self.level_states.get(mix.id, "ok"), force=True)
            block.update()
        self.sync_hear()

    def _show_level(self, mix_id: str, state: str, force: bool = False) -> None:
        if not force and self.level_states.get(mix_id) == state:
            return
        self.level_states[mix_id] = state
        label = self.states[mix_id]
        label.setText(health.LEVEL_WORDS[state])
        _recolor(label, {"ok": hud.LIVE, "limit": hud.WARN, "loud": hud.MUTE}[state])
        mix = self.engine.mixer.mix(mix_id)
        label.setToolTip(
            {
                "ok": f"{mix.label} is at a good level.",
                "limit": f"The limiter on {mix.label} is catching peaks so they don't clip. Fine now and then.",
                "loud": f"{mix.label} is too loud: "
                + ("the limiter is working most of the time. " if mix.limiter else "it is clipping. ")
                + "Turn this dial or the loudest channel down.",
            }[state]
        )

    def push(self, levels: dict) -> None:
        now = time.monotonic()
        for mix_id, dial in self.dials.items():
            peak = levels.get(f"mix:{mix_id}", 0.0)
            dial.push(peak)
            watch = self.watches[mix_id]
            watch.push(peak, now)
            mix = self.engine.mixer.mix(mix_id)
            if mix is not None and not mix.mute:
                self._show_level(mix_id, watch.state(bool(mix.limiter), now))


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
        self.drop_state = ""
        self.setAcceptDrops(True)  # 0.15.0-beta.6: an app dropped here gets a new channel of its own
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
            self.apps_box.addWidget(_label("None right now.", font=hud.mono_font(10.5, 500), color=hud.DIM))
        for key, name, playing in found:
            button = _DragButton(name, key, self.view, height=28)
            button.setFont(hud.mono_font(10.5, 500))
            button.icon_painter = _light_painter(hud.LIVE if playing else hud.EDGE_HI)
            button.setToolTip(f"{name}: {'playing now' if playing else 'played recently'}. Click to choose its channel.")
            button.clicked.connect(lambda _c=False, key=key, b=button: self._assign_menu(key, b))
            self.apps_box.addWidget(button)

    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasFormat(APP_MIME):
            self.set_drop("over")
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, _event) -> None:  # noqa: N802
        if self.drop_state == "over":
            self.set_drop("maybe")

    def dropEvent(self, event) -> None:  # noqa: N802
        key = bytes(event.mimeData().data(APP_MIME)).decode("utf-8")
        self.set_drop("")
        event.acceptProposedAction()
        window, view = self.window_, self.view
        QTimer.singleShot(0, lambda: (window.move_app(key, None, new_channel=True), view.after_change()))

    def drop_color(self) -> str:
        return hud.accent()

    def drop_words(self) -> str:
        return f"Drop to make a new channel for {self.view.dragging_name}"

    def set_drop(self, state: str) -> None:
        self.drop_state = state
        show_drop(self)

    def _assign_menu(self, key: str, button) -> None:
        menu = QMenu(self)
        for channel in self.window_.engine.mixer.channels:
            menu.addAction(f"Put on {channel.label}", lambda channel_id=channel.id: self._assign(key, channel_id))
        menu.exec(button.mapToGlobal(button.rect().bottomLeft()))

    def _assign(self, key: str, channel_id: str) -> None:
        self.window_.apps_bar._assign(key, channel_id)
        self.view.after_change()


class _DragButton(hud.HudButton):
    """0.15.0-beta.6: an app in Unassigned signals: click for "Put on…", or drag it onto a card."""

    def __init__(self, text: str, key: str, view, height: int = 28) -> None:
        super().__init__(text, height=height)
        self.key, self.view, self._press = key, view, None

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._press = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        from PySide6.QtCore import QMimeData
        from PySide6.QtGui import QDrag
        from PySide6.QtWidgets import QApplication

        if self._press is None or (event.position().toPoint() - self._press).manhattanLength() < QApplication.startDragDistance():
            return super().mouseMoveEvent(event)
        self._press = None
        self.setDown(False)
        drag = QDrag(self)
        data = QMimeData()
        data.setData(APP_MIME, self.key.encode("utf-8"))
        drag.setMimeData(data)
        drag.setPixmap(self.grab())
        self.view.begin_drag(self.text(), None)
        try:
            drag.exec(Qt.DropAction.MoveAction)
        finally:
            self.view.end_drag()


def _light_painter(color: str):
    def paint(p: QPainter, rect: QRectF, _ink) -> None:
        hud.square_light(p, rect.center(), 6, color, glow=color != hud.EDGE_HI)

    return paint


class _Floor(QWidget):
    """The console's background: near black."""

    def paintEvent(self, _event) -> None:  # noqa: N802
        if hud.CLEAN:  # 0.15.0-beta.9: the window's own floor (and, with glass, its background) shows through
            return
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
        self.mix_head = self._mix_head()
        outer.addWidget(self.mix_head)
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
        self.master_scroll.viewport().installEventFilter(self)  # 0.15.0-beta.7: its height picks the blocks' layout
        body.addWidget(self.master_scroll)
        self._refit_timer = QTimer(self)  # (the view's own: it ends with the view)
        self._refit_timer.setSingleShot(True)
        self._refit_timer.timeout.connect(self._refit_cards)
        scroll.viewport().installEventFilter(self)  # 0.15.0-beta.10: its height picks the cards' dial size
        for area in (scroll, self.master_scroll):  # 0.15.0-beta.9: glass shows what is behind it where it is now
            area.verticalScrollBar().valueChanged.connect(self._glass_moved)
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

    obs_own_ids: frozenset = frozenset()  # 0.15.0-beta.10: the channels that carry what OBS itself plays

    @property
    def engine(self):
        return self.window_.engine

    def _note_obs_own(self) -> None:
        self.obs_own_ids = frozenset(c.id for c in self.window_.engine.obs_own_channels())

    ROW_GAP = 14  # between the rows of cards
    _dial_used = 0
    _card_extra = 128  # a card's height beyond its dials (measured when the cards are built)
    _fitting = False

    def base_dial_size(self, count: int) -> int:
        return {1: 176, 2: 128, 3: 100}.get(count, 100)

    def fitted_dial_size(self, count: int) -> int:
        """0.15.0-beta.10: the cards' dial size for this window. The usual size, or up to two steps smaller when that lets two
        whole rows of cards show (at 1680x860 the second row's mute buttons were cut off: 55 px too little). When even the
        smallest does not show two rows, or there is only one row, the usual size."""
        base = self.base_dial_size(count)
        height = self.scroll.viewport().height() if getattr(self, "scroll", None) is not None else 0
        cells = len(self.window_.strips) + 1  # (the "new channel" card too)
        # (the columns the usual size would give, whatever is shown now: smaller dials make narrower cards and so more
        # columns, and a choice that followed the columns it caused would go back and forth)
        usual_card = count * base + (count - 1) * 46 + 40
        room = self.width() - (MASTER_W + 12) - 14 - 6 - 12
        columns = max(1, min(4, (room + 14) // (usual_card + 14)))
        if height < 200 or cells <= columns:
            return base
        self._measure_card()
        current = self._dial_used or base
        for size in (base, base - 16, base - 28):
            if size < 96:
                break
            # (under the usual size the rows may also come closer together: 6 px between them; 6 px under the last)
            need = 2 * (self._card_extra + size) + (self.ROW_GAP if size == base else 6) + 6
            slack = 10 if size > current else 0  # (it grows back only with room to spare: no flicker at the edge)
            if need + slack <= height:
                return size
        return base

    def dial_size(self, count: int) -> int:
        """The cards' dial size: the one chosen when they were last built (``rebuild``)."""
        if self._dial_used and count == len(self.shown_mixes()):
            return self._dial_used
        return self.base_dial_size(count)

    def _measure_card(self) -> None:
        """A card's height beyond its dials, from a card as it is now (measured as the cards were built it came out 10 px
        short: their buttons had not taken their height from the style sheet yet)."""
        if self.cards and self._dial_used:
            try:
                self._card_extra = self.cards[0].sizeHint().height() - self._dial_used
            except RuntimeError:  # (a card that is being replaced)
                pass

    def _fit_gap(self) -> None:
        self._measure_card()
        gap = self.ROW_GAP
        if self.cards and self._dial_used and self._dial_used < self.base_dial_size(len(self.shown_mixes())):
            room = self.scroll.viewport().height() - 6 - 2 * (self._card_extra + self._dial_used)
            gap = max(6, min(self.ROW_GAP, room))
        if self.grid.verticalSpacing() != gap:
            self.grid.setVerticalSpacing(gap)

    def _refit_cards(self) -> None:
        """Build the cards again when the window's height asks for another dial size."""
        if self._fitting or not self.cards:
            return
        count = len(self.shown_mixes())
        if self.fitted_dial_size(count) == self._dial_used:
            self._fit_gap()
            return
        self._fitting = True
        try:
            self.rebuild()
        finally:
            self._fitting = False

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self.cards and self.columns_for(self.width()) != getattr(self, "_columns", 0):
            self._place()
        self.fit_master()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.Resize and watched is self.master_scroll.viewport():
            self.fit_master()
        if event.type() == QEvent.Type.Resize and watched is self.scroll.viewport():
            if event.size().height() != event.oldSize().height():  # (only its height matters; a scroll bar changes its width)
                self._refit_timer.start(0)  # (not inside the resize: the cards are built again)
        return super().eventFilter(watched, event)

    def _glass_moved(self, *_args) -> None:
        """The cards scrolled: with glass, each one's frost is the background at its new place."""
        if hud.CLEAN and looks.glass() > 0.0:
            for panel in self.findChildren(hud.Panel):
                panel.update()

    def fit_master(self) -> None:
        """0.15.0-beta.7: the Headphones and Stream blocks take the layout that fits the column's height."""
        master = getattr(self, "master", None)
        if master is not None and self.master_scroll.viewport().height() > 50:
            master.fit(self.master_scroll.viewport().height())

    # ---------------------------------------------------------------- which mixes
    def shown_mixes(self) -> list:
        mixes = list(self.window_.engine.mixer.mixes)
        focus = getattr(self.window_, "console_focus", "both")
        if focus == "both":
            return mixes
        chosen = [m for m in mixes if m.id == focus]
        return chosen or mixes

    # ---------------------------------------------------------------- building
    def _mix_head(self) -> QWidget:
        """The heading over the cards and the hint beside it (built again with the rest when the look or text size changes)."""
        row = QWidget()
        head = QHBoxLayout(row)
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(14)
        # 0.14.0-beta.5: the hint follows the heading (it sat in the middle of the row, away from what it explains)
        head.addWidget(_heading("THE MIX"), 0)
        ring = "inner ring" if hud.CLEAN else "lit ring"
        head.addWidget(
            _label(
                f"Drag a dial up or down to set its level. The {ring} is the sound right now.",
                font=None,
                color=hud.DIM,
                shrink=True,
            ),
            1,
        )
        return row

    def rebuild_all(self) -> None:
        """0.15.0-beta.6: build everything again (the text size changed): the top row too, not only the cards."""
        layout = self.layout()
        index = layout.indexOf(self.you)
        old = self.you
        self.you = YouBand(self)
        layout.insertWidget(index, self.you)
        old.hide()
        old.deleteLater()
        index = layout.indexOf(self.mix_head)  # 0.15.0-beta.9: the heading over the cards too
        old = self.mix_head
        self.mix_head = self._mix_head()
        layout.insertWidget(index, self.mix_head)
        old.hide()
        old.deleteLater()
        self.rebuild()
        self.window_._update_raw_mic()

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
        self._dial_used = self.fitted_dial_size(len(self.shown_mixes()))
        self._note_obs_own()
        self.cards = [ChannelCard(self, strip, i + 1) for i, strip in enumerate(strips)]
        if self.cards and self._dial_used:
            self._card_extra = self.cards[0].sizeHint().height() - self._dial_used
        self.master = MasterCard(self)
        holder = QWidget()  # 0.15.0-beta.9: the column is as tall as what is in it; the space is under it
        holder.setObjectName("masterholder")
        holder.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        holder.setStyleSheet("QWidget#masterholder { background: transparent; }")
        held = QVBoxLayout(holder)
        held.setContentsMargins(0, 0, 0, 0)
        held.setSpacing(0)
        held.addWidget(self.master)
        held.addStretch(1)
        self.master_scroll.setWidget(holder)
        self.fit_master()
        self.add_card = AddCard(self)
        self._place()
        self.you.rebuild_chain()
        self.sync()
        self._refit_timer.start(0)  # (once the cards have their real height: the rows' gap, or another dial size)

    def _place(self) -> None:
        """Put the channel cards in the grid: as many columns as fit."""
        for i in range(self.grid.count() - 1, -1, -1):
            self.grid.takeAt(i)
        for c in range(8):
            self.grid.setColumnStretch(c, 0)
        columns = self.columns_for(self.width())
        self._columns = columns
        self._fit_gap()
        cells = self.cards + [self.add_card]
        for i, card in enumerate(cells):
            self.grid.addWidget(card, i // columns, i % columns)
        for c in range(columns):
            self.grid.setColumnStretch(c, 1)

    dragging_from = None
    dragging_name = ""

    def begin_drag(self, name: str, from_channel) -> None:
        """0.15.0-beta.6: an app chip is being dragged: every card it could go to shows a dashed outline."""
        self.dragging_name, self.dragging_from = name, from_channel
        for card in self.cards:
            card.set_drop("" if card.channel is from_channel else "maybe")
        if self.add_card is not None:
            self.add_card.set_drop("maybe")

    def end_drag(self) -> None:
        self.dragging_name, self.dragging_from = "", None
        for card in list(self.cards) + ([self.add_card] if self.add_card is not None else []):
            try:
                card.set_drop("")
            except RuntimeError:  # (a card replaced while dropping)
                pass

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
        self._note_obs_own()
        for card in self.cards:
            card.sync()
        if self.master is not None:
            self.master.sync()
        self.you.sync()

    def refresh_sources(self) -> None:
        before = self.obs_own_ids
        self._note_obs_own()
        for card in self.cards:
            card.refresh_tags()
            if self.obs_own_ids != before:  # (OBS started or stopped playing into a channel: its card follows at once)
                card.sync()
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
