# SPDX-License-Identifier: GPL-3.0-or-later
"""0.14.0: the console look's drawing kit. Cut-corner panels, glowing edges, the fixed colours that mean something
(Listen blue, Broadcast orange, muted red, live green, the amber marks) and the six accent colours, plus the buttons the console
draws itself. Everything here is painted with QPainter: style sheets cannot cut corners or make light glow."""

from __future__ import annotations

import math
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QPushButton, QSizePolicy, QWidget

from .model import MAX_DB, MIN_DB

# The colours that carry a meaning stay the same whatever accent is chosen.
BG = "#07090c"
PANEL = "#0b0e13"
DEEP = "#080a0e"
EDGE = "#26303d"
EDGE_HI = "#3a4a5e"
TEXT = "#eef2f7"
TEXT2 = "#c9d2dd"
DIM = "#8b97a6"  # 0.14.0: 4.5:1 or better on the panels, even at 10 px
FAINT = "#5d6878"  # only for decoration (scale labels, corner readouts beside a brighter value)
SEG_OFF = "#1a2029"
LISTEN = "#5aa2f5"
LISTEN_TEXT = "#8cbcf7"
CAST = "#ff9f43"
CAST_TEXT = "#ffb877"
MUTE = "#ff5d5d"
MUTE_TEXT = "#ff8a8a"
LIVE = "#3ddc84"
LIVE_TEXT = "#7ef0ad"
WARN = "#f2b84b"

# The six accents (Settings > Appearance). None is near Listen blue, Broadcast orange, muted red or live green.
ACCENTS = {
    "plasma": ("Plasma", "#9d7bff"),
    "arc": ("Arc", "#1ee3ff"),
    "nebula": ("Nebula", "#ff4fa3"),
    "toxic": ("Toxic", "#b6f22e"),
    "solar": ("Solar", "#ffe14a"),
    "chrome": ("Chrome", "#e6eaf0"),
}
DEFAULT_ACCENT = "plasma"
_accent = ACCENTS[DEFAULT_ACCENT][1]
_reduce = False

# 0.14.0-beta.3: Smoothness (Settings › Appearance): how often the moving parts redraw. "max" follows the audio: at the usual
# 1024-frame buffer a new level arrives about 47 times a second, so drawing faster would show nothing new.
SMOOTHNESS = {  # key: (name, dial frames a second, readout steps a second, meter timer in ms)
    "light": ("Light", 15, 9, 33),
    "smooth": ("Smooth", 30, 15, 33),
    "max": ("Max", 48, 24, 22),
}
SMOOTHNESS_KEYS = tuple(SMOOTHNESS)
DEFAULT_SMOOTHNESS = "smooth"
_smoothness = DEFAULT_SMOOTHNESS


def set_smoothness(key: str) -> str:
    global _smoothness
    _smoothness = key if key in SMOOTHNESS else DEFAULT_SMOOTHNESS
    return _smoothness


def smoothness() -> str:
    """The Smoothness in use; Reduce effects always means Light."""
    return "light" if _reduce else _smoothness


def frame_seconds() -> float:
    return 1.0 / SMOOTHNESS[smoothness()][1]


def readout_seconds() -> float:
    return 1.0 / SMOOTHNESS[smoothness()][2]


def meter_ms() -> int:
    return SMOOTHNESS[smoothness()][3]


def set_accent(key: str) -> str:
    """Use one of the six accents (an unknown key is the default). Returns its colour."""
    global _accent
    _accent = ACCENTS.get(key, ACCENTS[DEFAULT_ACCENT])[1]
    return _accent


def accent() -> str:
    return _accent


def set_reduce(on: bool) -> None:
    """Reduce effects: no glow and nothing turning (the readouts hold still)."""
    global _reduce
    _reduce = bool(on)


def reduce() -> bool:
    return _reduce


RECORD = "#5eead4"  # 0.14.0-beta.2: the Recording mix in mint (it was violet, next to the Plasma accent)
RECORD_TEXT = "#99f6e4"


def mix_color(mix_id: str) -> str:
    return {"monitor": LISTEN, "stream": CAST}.get(mix_id, RECORD)


def mix_text(mix_id: str) -> str:
    return {"monitor": LISTEN_TEXT, "stream": CAST_TEXT}.get(mix_id, RECORD_TEXT)


def mix_tone(mix_id: str) -> str:
    """The HudButton tone for a mix's buttons."""
    return {"monitor": "listen", "stream": "cast"}.get(mix_id, "record")


def mix_icon(mix_id: str) -> str:
    return {"monitor": "headphones", "stream": "broadcast"}.get(mix_id, "record")


def qcolor(value: str, alpha: Optional[float] = None) -> QColor:
    color = QColor(value)
    if alpha is not None:
        color.setAlphaF(max(0.0, min(1.0, alpha)))
    return color


TEXT_SCALE = 1.0  # 0.15.0-beta.6: Settings › Appearance › Text size (1.0, 1.15 or 1.3): every console font is this much bigger
TEXT_SIZES = {"normal": 1.0, "large": 1.15, "larger": 1.3}


def set_text_size(key: str) -> None:
    global TEXT_SCALE
    TEXT_SCALE = TEXT_SIZES.get(key, 1.0)


class unscaled:  # noqa: N801 - used as ``with hud.unscaled():``
    """0.15.0-beta.7: text drawn inside a fixed space (a dial's ring) at its normal size, whatever Text size says."""

    def __enter__(self):
        global TEXT_SCALE
        self._was, TEXT_SCALE = TEXT_SCALE, 1.0
        return self

    def __exit__(self, *_exc) -> bool:
        global TEXT_SCALE
        TEXT_SCALE = self._was
        return False


def _px(pixels: float) -> int:
    return max(1, round(pixels * TEXT_SCALE))


def hud_font(pixels: float, weight: int = 600, spacing: float = 14.0) -> QFont:
    """Chakra Petch, in capitals' spacing (``spacing`` is the letter spacing in percent)."""
    font = QFont("Chakra Petch")
    font.setPixelSize(_px(pixels))
    font.setWeight(QFont.Weight(weight))
    font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 100 + spacing)
    font.setStyleHint(QFont.StyleHint.SansSerif)
    return font


def mono_font(pixels: float, weight: int = 600) -> QFont:
    font = QFont("JetBrains Mono")
    font.setPixelSize(_px(pixels))
    font.setWeight(QFont.Weight(weight))
    font.setStyleHint(QFont.StyleHint.Monospace)
    return font


def text_font(pixels: float, weight: int = 500) -> QFont:
    """0.15.0's one text rule: capitals (Chakra Petch, ``hud_font``) for headings and numbers, and sentence case in Inter,
    this font, for everything else."""
    font = QFont("Inter")
    font.setPixelSize(_px(pixels))
    font.setWeight(QFont.Weight(weight))
    font.setStyleHint(QFont.StyleHint.SansSerif)
    return font


def chamfer(rect: QRectF, cut: float) -> QPainterPath:
    """The console's shape: a rectangle with its top-left and bottom-right corners cut off."""
    path = QPainterPath()
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    cut = min(cut, w / 3, h / 3)
    path.moveTo(x + cut, y)
    path.lineTo(x + w, y)
    path.lineTo(x + w, y + h - cut)
    path.lineTo(x + w - cut, y + h)
    path.lineTo(x, y + h)
    path.lineTo(x, y + cut)
    path.closeSubpath()
    return path


def glow_line(p: QPainter, a: QPointF, b: QPointF, color: str, width: float = 2.0, glow: float = 6.0) -> None:
    """A line with a soft halo (no halo with Reduce effects)."""
    if not _reduce and glow > 0:
        for scale, alpha in ((3.0, 0.08), (2.0, 0.16)):
            p.setPen(QPen(qcolor(color, alpha), width + glow * scale / 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(a, b)
    p.setPen(QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(a, b)


def paint_panel(
    p: QPainter,
    rect: QRectF,
    *,
    cut: float = 14.0,
    edge: str = EDGE,
    bar: Optional[str] = None,
    bar_width: float = 48.0,
    fill: str = PANEL,
) -> None:
    """A console panel: the cut-corner shape, a 1 px edge and (``bar``) a short glowing bar on top. (0.14.0-beta.4: the faint
    grid inside panels is gone; it made the console look busy.)"""
    path = chamfer(rect.adjusted(0.5, 0.5, -0.5, -0.5), cut)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.fillPath(path, QColor(fill))
    p.setPen(QPen(QColor(edge), 1))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)
    if bar:
        y = rect.top() + 1
        glow_line(p, QPointF(rect.left() + cut + 2, y), QPointF(rect.left() + cut + 2 + bar_width, y), bar, 2.0, 6.0)
    p.restore()


class Panel(QFrame):
    """A widget drawn as a console panel; put a layout on it as usual."""

    def __init__(self, bar: Optional[str] = None, *, cut: float = 14.0, edge: str = EDGE, fill: str = PANEL):
        super().__init__()
        self.bar = bar
        self.cut = cut
        self.edge = edge
        self.fill = fill
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def set_bar(self, color: Optional[str]) -> None:
        self.bar = color
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        """0.14.0-beta.2: the panel is drawn once into a picture and copied after that, so a dial or meter repainting on top of it
        no longer redraws the panel behind it each time."""
        ratio = self.devicePixelRatioF()
        key = (self.width(), self.height(), ratio, self.bar, self.edge, self.fill, self.cut, _accent, _reduce)
        if getattr(self, "_cache_key", None) != key:
            pixmap = QPixmap(max(1, round(self.width() * ratio)), max(1, round(self.height() * ratio)))
            pixmap.setDevicePixelRatio(ratio)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            paint_panel(painter, QRectF(self.rect()), cut=self.cut, edge=self.edge, bar=self.bar, fill=self.fill)
            painter.end()
            self._cache, self._cache_key = pixmap, key
        p = QPainter(self)
        rect = event.rect()
        p.drawPixmap(
            QRectF(rect), self._cache, QRectF(rect.x() * ratio, rect.y() * ratio, rect.width() * ratio, rect.height() * ratio)
        )
        p.end()


class HudButton(QPushButton):
    """A cut-corner console button with its text in capitals. ``tone``: "plain", "accent", "listen", "cast", "live" or "danger";
    when checked it lights up in its tone (and glows). ``fill`` makes the checked state solid."""

    def __init__(self, text: str = "", tone: str = "plain", *, checkable: bool = False, cut: float = 7.0, height: int = 32):
        super().__init__(text)
        self.tone = tone
        self.cut = cut
        self.solid = True
        self.icon_painter = None  # optional callable(p, rect, color)
        self.setCheckable(checkable)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.setFont(hud_font(10.5, 600, 18))

    def tone_color(self) -> str:
        return {
            "accent": _accent,
            "listen": LISTEN,
            "cast": CAST,
            "live": LIVE,
            "danger": MUTE,
            "record": RECORD,
            "warn": WARN,
        }.get(self.tone, TEXT2)

    def sizeHint(self) -> QSize:  # noqa: N802
        metrics = self.fontMetrics()
        text = self.text().upper()
        extra = 22 if self.icon_painter else 0
        return QSize(metrics.horizontalAdvance(text) + 28 + extra, max(self.minimumHeight(), 30))

    elides = True  # 0.14.0-beta.2: a button squeezed by its layout ends its text in "…" (the whole text is in the tooltip)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        extra = 22 if self.icon_painter else 0
        return QSize(min(self.sizeHint().width(), 44 + extra), max(self.minimumHeight(), 30))

    def _shown_text(self, room: float) -> str:
        text = self.text().upper()
        metrics = self.fontMetrics()
        if metrics.horizontalAdvance(text) <= room:
            return text
        return metrics.elidedText(text, Qt.TextElideMode.ElideRight, max(0, int(room)))

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = chamfer(r, self.cut)
        tone = self.tone_color()
        on = self.isChecked()
        hover = self.underMouse() and self.isEnabled()
        if on and not self.solid:
            p.fillPath(path, QColor("#1d2836"))
            p.setPen(QPen(QColor(tone), 2))
            p.drawLine(QPointF(r.left() + self.cut, r.bottom() - 1), QPointF(r.right(), r.bottom() - 1))
            ink = QColor(TEXT)
            edge = QColor(EDGE_HI)
        elif on and self.solid:
            p.fillPath(path, QColor(tone))
            if not _reduce:
                p.setPen(QPen(qcolor(tone, 0.35), 4))
                p.drawPath(path)
            ink = QColor(BG)
            edge = QColor(tone)
        else:
            p.fillPath(path, qcolor(PANEL if not hover else "#111722"))
            edge = qcolor(tone if (self.tone != "plain" or hover) else EDGE_HI, 0.55 if self.tone != "plain" else 1.0)
            ink = QColor(TEXT if self.tone == "plain" else tone if self.tone in ("accent", "live") else TEXT)
            if self.tone in ("listen", "cast", "record"):
                ink = QColor({"listen": LISTEN_TEXT, "cast": CAST_TEXT}.get(self.tone, RECORD_TEXT))
        if not self.isEnabled():
            ink = QColor(FAINT)
        p.setPen(QPen(edge, 1))
        p.drawPath(path)
        if self.hasFocus():
            p.setPen(QPen(QColor(TEXT), 1, Qt.PenStyle.DotLine))
            p.drawPath(chamfer(r.adjusted(3, 3, -3, -3), max(2.0, self.cut - 2)))
        p.setFont(self.font())
        p.setPen(ink)
        if self.icon_painter is not None:
            text = self._shown_text(r.width() - 28 - 22 + 2)
            metrics = self.fontMetrics()
            total = 16 + (8 + metrics.horizontalAdvance(text) if text else 0)
            x = r.center().x() - total / 2
            self.icon_painter(p, QRectF(x, r.center().y() - 8, 16, 16), ink)
            if text:
                p.drawText(QRectF(x + 24, r.top(), r.width(), r.height()), int(Qt.AlignmentFlag.AlignVCenter), text)
        else:
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), self._shown_text(r.width() - 12))
        p.end()


class Segmented(QWidget):
    """A row of HUD buttons where one is chosen (Listen / Broadcast / Both, Apply to...). Emits ``chosen(key)``."""

    chosen = Signal(str)

    def __init__(self, items: list, current: str, *, height: int = 30) -> None:
        super().__init__()
        from PySide6.QtWidgets import QHBoxLayout

        row = QHBoxLayout(self)
        row.setContentsMargins(1, 1, 1, 1)
        row.setSpacing(1)
        self.buttons: dict = {}
        for item in items:
            key, text = item[0], item[1]
            dot = item[2] if len(item) > 2 else None
            tone = item[3] if len(item) > 3 else "accent"  # 0.14.0-beta.5: Listen blue and Broadcast orange, not the accent
            button = HudButton(text, tone, checkable=True, height=height)
            button.solid = False
            button.setAccessibleName(text.title())
            if dot:
                button.icon_painter = _dot_painter(dot)
            button.setMinimumWidth(button.sizeHint().width())  # (a choice is never cut short)
            button.clicked.connect(lambda _c=False, key=key: self.set_current(key, emit=True))
            row.addWidget(button)
            self.buttons[key] = button
        self.set_current(current)

    def set_current(self, key: str, emit: bool = False) -> None:
        for k, button in self.buttons.items():
            button.setChecked(k == key)
            button.update()
        if emit:
            self.chosen.emit(key)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillPath(chamfer(QRectF(self.rect()), 7), QColor(EDGE_HI))
        p.end()


def _dot_painter(color: str):
    def paint(p: QPainter, rect: QRectF, _ink) -> None:
        c = rect.center()
        square = QRectF(c.x() - 3, c.y() - 3, 6, 6)
        if not _reduce:
            p.fillRect(square.adjusted(-2, -2, 2, 2), qcolor(color, 0.25))
        p.fillRect(square, QColor(color))

    return paint


def square_light(p: QPainter, center: QPointF, size: float, color: str, glow: bool = True) -> None:
    """A small square indicator light."""
    r = QRectF(center.x() - size / 2, center.y() - size / 2, size, size)
    if glow and not _reduce:
        p.fillRect(r.adjusted(-2, -2, 2, 2), qcolor(color, 0.22))
    p.fillRect(r, QColor(color))


def paint_icon(name: str):
    """Small line icons the console draws itself (16 x 16): headphones, broadcast, link, mic, dots, plus."""

    def paint(p: QPainter, rect: QRectF, ink) -> None:
        p.save()
        p.translate(rect.topLeft())
        p.scale(rect.width() / 24.0, rect.height() / 24.0)
        pen = QPen(ink if isinstance(ink, QColor) else QColor(ink), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if name == "headphones":
            path = QPainterPath(QPointF(4, 15))
            path.lineTo(4, 12)
            path.arcTo(QRectF(4, 4, 16, 16), 180, -180)
            path.lineTo(20, 15)
            p.drawPath(path)
            p.drawRoundedRect(QRectF(3, 14, 5, 7), 2, 2)
            p.drawRoundedRect(QRectF(16, 14, 5, 7), 2, 2)
        elif name == "broadcast":
            p.drawEllipse(QPointF(12, 12), 2, 2)
            for r in (5.0, 9.0):
                p.drawArc(QRectF(12 - r, 12 - r, 2 * r, 2 * r), 135 * 16, 90 * 16)
                p.drawArc(QRectF(12 - r, 12 - r, 2 * r, 2 * r), -45 * 16, 90 * 16)
        elif name == "link":
            p.drawLine(QPointF(9, 15), QPointF(15, 9))
            p.drawArc(QRectF(12, 3, 9, 9), 225 * 16, -180 * 16)
            p.drawArc(QRectF(3, 12, 9, 9), 45 * 16, -180 * 16)
        elif name == "mic":
            p.drawRoundedRect(QRectF(9, 3, 6, 11), 3, 3)
            path = QPainterPath(QPointF(5, 11))
            path.arcTo(QRectF(5, 4, 14, 14), 180, 180)
            p.drawPath(path)
            p.drawLine(QPointF(12, 18), QPointF(12, 21))
        elif name == "dots":
            p.setBrush(ink if isinstance(ink, QColor) else QColor(ink))
            for x in (6, 12, 18):
                p.drawEllipse(QPointF(x, 12), 1.6, 1.6)
        elif name == "plus":
            p.drawLine(QPointF(12, 5), QPointF(12, 19))
            p.drawLine(QPointF(5, 12), QPointF(19, 12))
        elif name == "record":  # a dot in a ring: the Recording mix
            p.drawEllipse(QPointF(12, 12), 8, 8)
            p.setBrush(ink if isinstance(ink, QColor) else QColor(ink))
            p.drawEllipse(QPointF(12, 12), 3.5, 3.5)
        p.restore()

    return paint


NORMAL_AT = 0.8  # 0.15.0-beta.6: 100% (0 dB) sits at 80% of a dial's travel; the boost up to +12 dB (about 158%) fills the rest
_TOP_PCT = 100.0 * 10.0 ** (MAX_DB / 60.0)
_BOTTOM_PCT = 100.0 * 10.0 ** (MIN_DB / 60.0)


def db_to_pct(db: float) -> float:
    """A level as the percent KDE's volume slider shows (0 dB is 100%; off is 0%)."""
    if db <= MIN_DB:
        return 0.0
    return 100.0 * 10.0 ** (min(db, MAX_DB) / 60.0)


def pct_to_db(pct: float) -> float:
    if pct <= _BOTTOM_PCT:
        return MIN_DB
    return max(MIN_DB, min(MAX_DB, 60.0 * math.log10(pct / 100.0)))


def db_to_pos(db: float) -> float:
    """A level as 0..1 of a dial's travel. 0.15.0-beta.6: on the percent scale people know (KDE's), so a ring that looks half
    full is 50%: 0-100% fills the dial up to the 100% mark (at ``NORMAL_AT``) and 100-158% (up to +12 dB) the boost zone past
    it. (Until beta.5 it was straight in dB from -60 to +12, so 50% (-18 dB) drew at 58% of the ring.) This runs thousands of
    times a second: no imports in here."""
    pct = db_to_pct(db)
    if pct <= 100.0:
        return NORMAL_AT * pct / 100.0
    return min(1.0, NORMAL_AT + (1.0 - NORMAL_AT) * (pct - 100.0) / (_TOP_PCT - 100.0))


def pos_to_db(pos: float) -> float:
    pos = max(0.0, min(1.0, pos))
    if pos <= NORMAL_AT:
        return pct_to_db(100.0 * pos / NORMAL_AT)
    return pct_to_db(100.0 + (pos - NORMAL_AT) / (1.0 - NORMAL_AT) * (_TOP_PCT - 100.0))


def step_db(db: float, steps: float, fine: bool = False) -> float:
    """0.15.0-beta.6: a wheel notch or an arrow key. In dB when levels show in dB (1 dB, Shift 0.1 dB); otherwise in percent
    (1%, Shift 0.5%), so the big number moves by whole steps."""
    from . import ui_base

    if ui_base.UNITS == "db":
        return max(MIN_DB, min(MAX_DB, db + steps * (0.1 if fine else 1.0)))
    pct = db_to_pct(db)
    if pct <= 0.0 and steps > 0:
        pct = _BOTTOM_PCT
    new = pct_to_db(round(pct + steps * (0.5 if fine else 1.0), 1))
    if round(new, 1) == round(db, 1) and new not in (MIN_DB, MAX_DB):  # levels are kept to 0.1 dB: always move at least that
        new = max(MIN_DB, min(MAX_DB, db + (0.1 if steps > 0 else -0.1)))
    return new


def peak_to_pos(peak: float) -> float:
    """A meter reading (linear, 1.0 = 0 dBFS) on the same scale."""
    if peak <= 1e-6:
        return 0.0
    return db_to_pos(20.0 * math.log10(peak))


def level_parts(db: float) -> tuple:
    """0.14.0-beta.2: the number and the unit line in a dial, in the units chosen in Settings (Show levels as): dB, percent or both."""
    from . import ui_base

    if db <= MIN_DB + 0.05:
        return "OFF", ""
    percent = f"{ui_base.db_to_percent(db):.0f}%"
    if ui_base.UNITS == "percent":
        return percent, ""
    if ui_base.UNITS == "both":  # 0.15.0-beta.6: the percent big and the dB small (it was the other way round)
        return percent, f"{db_text(db)} DB"
    return db_text(db), "DB"


def level_line(db: float) -> str:
    """The same as one short line, for a label: "79% · −6.0 dB", "79%" or "−6.0 dB"."""
    big, unit = level_parts(db)
    if not unit:
        return big
    if big.endswith("%"):
        return f"{big} · {unit.replace(' DB', ' dB')}"
    return f"{big} {unit.replace('DB', 'dB')}"


def db_text(db: float) -> str:
    """The number in a dial: "off", "0.0" or a signed value with a real minus sign."""
    if db <= MIN_DB + 0.05:
        return "OFF"
    if abs(db) < 0.05:
        return "0.0"
    return ("+" if db > 0 else "−") + f"{abs(db):.1f}"
