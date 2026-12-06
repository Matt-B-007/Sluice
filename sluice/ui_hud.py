# SPDX-License-Identifier: GPL-3.0-or-later
"""0.14.0: the console look's drawing kit. Cut-corner panels, glowing edges, the fixed colours that mean something
(Listen blue, Broadcast orange, muted red, live green, the amber marks) and the six accent colours, plus the buttons the console
draws itself. Everything here is painted with QPainter: style sheets cannot cut corners or make light glow."""

from __future__ import annotations

import math
from time import perf_counter as _clock
from typing import Optional

from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QImageReader,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QSizePolicy, QWidget

from . import looks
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
CLEAN = False  # 0.15.0-beta.9: the Clean look is in use (``apply_look``); the colours above are then Clean's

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


# 0.15.0-beta.10: what drawing the dials and panels costs, for the report (so the Clean look's glass can be compared with the
# Console look on the same computer): how many were painted and how long that took, since the last report or look change
PAINT = {"count": 0, "seconds": 0.0, "since": 0.0}


def paint_took(seconds: float) -> None:
    PAINT["count"] += 1
    PAINT["seconds"] += seconds


def paint_summary(reset: bool = True) -> str:
    import time

    now = time.monotonic()
    span = now - PAINT["since"] if PAINT["since"] else 0.0
    look = f"{looks.look()} look" + (f", glass {round(looks.glass() * 100)}%" if looks.clean() else "")
    if span < 1.0 or not PAINT["count"]:
        line = f"Nothing was drawn since the last report ({look})."
    else:
        line = (
            f"Dials and panels, over the last {span:.0f} s ({look}): {PAINT['count'] / span:.0f} painted a second, "
            f"{1000 * PAINT['seconds'] / span:.1f} ms of drawing each second ({100 * PAINT['seconds'] / span:.2f}% of one "
            f"core), {1e6 * PAINT['seconds'] / PAINT['count']:.0f} µs each on average. (The time the window was hidden counts.)"
        )
    if reset:
        PAINT.update(count=0, seconds=0.0, since=now)
    return line


def apply_look() -> None:
    """0.15.0-beta.9: take the colours of the look in use (``looks.set_look``). Everything drawn reads them when it paints;
    what was built with a colour (a label) is built again by the window (``set_look`` there)."""
    global CLEAN
    globals().update(looks.palette())
    CLEAN = looks.clean()
    _backdrop.update(key=None)
    paint_summary()  # (the count starts again: each look is measured by itself)


def case(text):
    """Capitals as a sentence in the Clean look ("LIVE ON STREAM" becomes "Live on stream"); unchanged in the Console look."""
    return looks.sentence(text) if CLEAN else text


def heading_css(size: Optional[float] = None, weight: int = 700, spacing: float = 3.0) -> str:
    """A heading's font as a style sheet: Chakra Petch with wide letters in the Console look, plain Inter in the Clean look."""
    family = "Inter" if CLEAN else "Chakra Petch"
    css = f"font-family: '{family}'; font-weight: {weight};"
    if size is not None:
        css += f" font-size: {size:g}px;"
    return css + (" letter-spacing: 0px;" if CLEAN else f" letter-spacing: {spacing:g}px;")


def caps(text: str) -> str:
    """A name in capitals in the Console look; as it is written in the Clean look (a channel's or an effect's own name)."""
    return text if CLEAN else text.upper()


def alarm(color) -> bool:
    """Is this one of the colours that warn (a mute that leaves the stream, a warning)? In the Clean look only those colour a
    panel's outline."""
    return color in (MUTE, WARN)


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
    """Chakra Petch, in capitals' spacing (``spacing`` is the letter spacing in percent). Clean look: Inter, as written."""
    if CLEAN:
        font = QFont("Inter")
        font.setPixelSize(_px(pixels * 1.02))
        font.setWeight(QFont.Weight(min(weight, 600)))
        font.setStyleHint(QFont.StyleHint.SansSerif)
        return font
    font = QFont("Chakra Petch")
    font.setPixelSize(_px(pixels))
    font.setWeight(QFont.Weight(weight))
    font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 100 + spacing)
    font.setStyleHint(QFont.StyleHint.SansSerif)
    return font


def mono_font(pixels: float, weight: int = 600) -> QFont:
    if CLEAN:  # (one typeface in the Clean look)
        font = QFont("Inter")
        font.setPixelSize(_px(pixels * 1.05))
        font.setWeight(QFont.Weight(min(weight, 500)))
        font.setStyleHint(QFont.StyleHint.SansSerif)
        return font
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
    """The console's shape: a rectangle with its top-left and bottom-right corners cut off. Clean look: rounded corners; a
    control (48 px high or less) is a capsule."""
    path = QPainterPath()
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    if CLEAN:
        radius = min(h / 2 if h <= 48 else (24.0 if cut >= 10 else 16.0), w / 2, h / 2)
        path.addRoundedRect(rect, radius, radius)
        return path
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
    """A line with a soft halo (no halo with Reduce effects, nor in the Clean look)."""
    if not _reduce and glow > 0 and not CLEAN:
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
    edge: Optional[str] = None,
    bar: Optional[str] = None,
    bar_width: float = 48.0,
    fill: Optional[str] = None,
    glass: Optional[bool] = None,
) -> None:
    """A console panel: the cut-corner shape, a 1 px edge and (``bar``) a short glowing bar on top. (0.14.0-beta.4: the faint
    grid inside panels is gone; it made the console look busy.) ``edge`` and ``fill`` are the look's own when not given.
    Clean look: a rounded panel with no bar, its outline coloured only by an alarm colour; with glass, the blurred background
    under it (``glass``: True when the caller has drawn that itself, False for a solid panel whatever the strength)."""
    if CLEAN:
        _paint_clean_panel(p, rect, cut, edge, fill, glass)
        return
    path = chamfer(rect.adjusted(0.5, 0.5, -0.5, -0.5), cut)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.fillPath(path, QColor(fill or PANEL))
    p.setPen(QPen(QColor(edge or EDGE), 1))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)
    if bar:
        y = rect.top() + 1
        glow_line(p, QPointF(rect.left() + cut + 2, y), QPointF(rect.left() + cut + 2 + bar_width, y), bar, 2.0, 6.0)
    p.restore()


# ------------------------------------------------------------------ 0.15.0-beta.9: the Clean look's glass
_backdrop = {"owner": None, "key": None, "sharp": None, "frost": None, "source": None, "source_key": None}
_WALL_W, _WALL_H = 480, 270  # the background is drawn small (it is all soft) and stretched to the window


def _wallpaper_source() -> QPixmap:
    """The background in use, small: one of Sluice's own or the person's picture, darkened and softened (a picture that
    cannot be read: Aurora)."""
    key = (looks.wallpaper(), looks.picture())
    if _backdrop["source_key"] == key and _backdrop["source"] is not None:
        return _backdrop["source"]
    pm = QPixmap(_WALL_W, _WALL_H)
    image = QImage()
    if looks.wallpaper() == looks.PICTURE and looks.picture():
        reader = QImageReader(looks.picture())  # read small: a photograph of many megapixels would hold the window up
        reader.setAutoTransform(True)
        size = reader.size()
        if size.isValid() and size.width() > 0 and size.height() > 0:
            scale = max(2.0 * _WALL_W / size.width(), 2.0 * _WALL_H / size.height())
            if scale < 1.0:
                reader.setScaledSize(QSize(max(1, round(size.width() * scale)), max(1, round(size.height() * scale))))
        image = reader.read()
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    if not image.isNull():
        # softened: drawn small and (later) stretched; darkened and greyed, so no colour in it competes with the dials
        scaled = image.scaled(
            _WALL_W, _WALL_H, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation
        )
        p.drawImage(QPoint((_WALL_W - scaled.width()) // 2, (_WALL_H - scaled.height()) // 2), scaled)
        grey = scaled.convertToFormat(QImage.Format.Format_Grayscale8)
        p.setOpacity(0.45)
        p.drawImage(QPoint((_WALL_W - grey.width()) // 2, (_WALL_H - grey.height()) // 2), grey)
        p.setOpacity(1.0)
        p.fillRect(0, 0, _WALL_W, _WALL_H, QColor(12, 14, 22, 168))
    else:
        name = looks.wallpaper() if looks.wallpaper() in looks.WALLPAPERS else looks.DEFAULT_WALLPAPER
        _name, top, mid, bottom, fields = looks.WALLPAPERS[name]
        base = QLinearGradient(0, 0, _WALL_W * 0.4, _WALL_H)
        base.setColorAt(0, QColor(top))
        base.setColorAt(0.5, QColor(mid))
        base.setColorAt(1, QColor(bottom))
        p.fillRect(0, 0, _WALL_W, _WALL_H, base)
        p.setPen(Qt.PenStyle.NoPen)
        for fx, fy, fr, color in fields:
            centre = QPointF(fx * _WALL_W, fy * _WALL_H)
            radius = fr * _WALL_W
            field = QRadialGradient(centre, radius)
            field.setColorAt(0, qcolor(color, 0.9))
            field.setColorAt(0.5, qcolor(color, 0.45))
            field.setColorAt(1, qcolor(color, 0.0))
            p.setBrush(field)
            p.drawEllipse(centre, radius, radius)
    p.end()
    _backdrop.update(source=pm, source_key=key)
    return pm


def backdrop(owner: QWidget) -> dict:
    """The background for this window's content at its size, sharp and frosted (made again only when the size, the
    background or the picture changes)."""
    key = (owner.width(), owner.height(), looks.wallpaper(), looks.picture())
    if _backdrop["key"] != key or _backdrop["owner"] is not owner:
        w, h = max(1, owner.width()), max(1, owner.height())
        smooth = Qt.TransformationMode.SmoothTransformation
        free = Qt.AspectRatioMode.IgnoreAspectRatio
        source = _wallpaper_source()
        sharp = source.scaled(w, h, free, smooth)
        small = source.scaled(max(1, _WALL_W // 12), max(1, _WALL_H // 12), free, smooth)  # the frost: a real blur, quick
        small = small.scaled(_WALL_W // 3, _WALL_H // 3, free, smooth)
        _backdrop.update(owner=owner, key=key, sharp=sharp, frost=small.scaled(w, h, free, smooth))
    return _backdrop


def release_backdrop(owner: QWidget) -> None:
    if _backdrop["owner"] is owner:
        _backdrop.update(owner=None, key=None, sharp=None, frost=None)


def paint_wallpaper(owner: QWidget) -> None:
    """The floor of the Clean look's window: its solid colour and, with glass, the background over it."""
    p = QPainter(owner)
    p.fillRect(owner.rect(), QColor(looks.CLEAN_FLOOR))
    opacity = looks.wallpaper_opacity()
    if opacity > 0.0:
        p.setOpacity(opacity)
        p.drawPixmap(0, 0, backdrop(owner)["sharp"])
    p.end()


def frost_under(p: QPainter, widget: Optional[QWidget], path: QPainterPath) -> bool:
    """Paint the blurred background that lies behind ``widget`` inside ``path`` (the frost of real glass). False when there is
    no glass or the widget is not in the main window (a dialog's panels are solid)."""
    owner = _backdrop["owner"]
    if looks.glass() <= 0.0 or owner is None or widget is None:
        return False
    try:
        if widget is not owner and not owner.isAncestorOf(widget):
            return False
        at = widget.mapTo(owner, QPoint(0, 0))
        frost = backdrop(owner)["frost"]
    except RuntimeError:  # (the window's content has gone)
        return False
    p.save()
    p.setClipPath(path, Qt.ClipOperation.IntersectClip)
    p.setOpacity(looks.wallpaper_opacity())
    p.drawPixmap(-at.x(), -at.y(), frost)
    p.restore()
    return True


def on_glass(widget: Optional[QWidget]) -> bool:
    """Is this widget drawn over the main window's glass (and not in a dialog, where panels are solid)?"""
    owner = _backdrop["owner"]
    if looks.glass() <= 0.0 or owner is None or widget is None:
        return False
    try:
        return widget is owner or owner.isAncestorOf(widget)
    except RuntimeError:
        return False


def _paint_clean_panel(p: QPainter, rect: QRectF, cut: float, edge, fill, glass: Optional[bool]) -> None:
    r = rect.adjusted(0.5, 0.5, -0.5, -0.5)
    path = chamfer(r, cut)
    well = fill is not None and fill != PANEL
    device = p.device()
    widget = device if isinstance(device, QWidget) else None
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    glassy = frost_under(p, widget, path) if glass is None else bool(glass)
    if not glassy:  # no glass (or a dialog): Clean's solid panel
        p.fillPath(path, QColor(looks.CLEAN_WELL if well else looks.CLEAN_PANEL))
    elif well:
        p.fillPath(path, QColor(0, 0, 0, 55))
    else:
        # the tint over the frost: strong at a low strength (easy to read), lighter at the clearest
        p.fillPath(path, QColor(24, 26, 34, looks.tint_alpha()))
        sheen = QLinearGradient(r.topLeft(), r.bottomLeft())
        sheen.setColorAt(0, QColor(255, 255, 255, 34))
        sheen.setColorAt(0.5, QColor(255, 255, 255, 16))
        sheen.setColorAt(1, QColor(255, 255, 255, 10))
        p.fillPath(path, sheen)
    if edge is not None and alarm(edge):
        p.setPen(QPen(qcolor(edge, 0.8), 1.5))
    elif glassy:
        rim = QLinearGradient(r.topLeft(), r.bottomLeft())
        rim.setColorAt(0, QColor(255, 255, 255, int(40 + 70 * looks.glass())))
        rim.setColorAt(0.35, QColor(255, 255, 255, 28))
        rim.setColorAt(1, QColor(255, 255, 255, 40))
        p.setPen(QPen(rim, 1))
    else:
        p.setPen(QPen(QColor(looks.CLEAN_EDGE), 1))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)
    p.restore()


class Label(QLabel):
    """A label that follows the look's way with capitals: in the Clean look, words given in capitals are shown as a sentence."""

    def __init__(self, text: str = "") -> None:
        super().__init__(case(text))

    def setText(self, text: str) -> None:  # noqa: N802
        super().setText(case(text))


class Panel(QFrame):
    """A widget drawn as a console panel; put a layout on it as usual."""

    def __init__(self, bar: Optional[str] = None, *, cut: float = 14.0, edge: Optional[str] = None, fill: Optional[str] = None):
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
        started = _clock()
        self._paint(event)
        paint_took(_clock() - started)

    def _paint(self, event) -> None:
        """0.14.0-beta.2: the panel is drawn once into a picture and copied after that, so a dial or meter repainting on top of it
        no longer redraws the panel behind it each time."""
        ratio = self.devicePixelRatioF()
        key = (self.width(), self.height(), ratio, self.bar, self.edge, self.fill, self.cut, _accent, _reduce, looks.stamp())
        glassy = CLEAN and on_glass(self)
        key += (glassy,)
        if getattr(self, "_cache_key", None) != key:
            pixmap = QPixmap(max(1, round(self.width() * ratio)), max(1, round(self.height() * ratio)))
            pixmap.setDevicePixelRatio(ratio)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            paint_panel(painter, QRectF(self.rect()), cut=self.cut, edge=self.edge, bar=self.bar, fill=self.fill, glass=glassy)
            painter.end()
            self._cache, self._cache_key = pixmap, key
        p = QPainter(self)
        rect = event.rect()
        if glassy and not (self.fill is not None and self.fill != PANEL):
            # the frost is drawn straight from the window's blurred background (it moves when the panel does)
            frost_under(p, self, chamfer(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), self.cut))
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
        self.round = False  # 0.15.0-beta.9: a round icon toggle (a card's mutes in the Clean look)
        self.segment = False  # one choice of a Segmented row
        # 0.15.0-beta.9: a Listen mute. On, it is calm in every look (dark, its icon and words in soft blue): muted for you
        # is not an alarm, and a solid blue button read as "on". Only a mute that leaves the stream is red.
        self.calm = False
        self.slash = False  # 0.15.0-beta.10: a mute button: its icon gets a line through it while it is on
        self.setCheckable(checkable)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.setFont(text_font(12.5, 600) if CLEAN else hud_font(10.5, 600, 18))

    def restyle(self) -> None:
        """The look changed: the look's own font again."""
        self.setFont(text_font(12.5, 600) if CLEAN else hud_font(10.5, 600, 18))
        self.updateGeometry()
        self.update()

    def _words(self) -> str:
        """The button's text as the look writes it: capitals in the Console look, as a sentence in the Clean look."""
        return case(self.text()) if CLEAN else self.text().upper()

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
        text = self._words()
        extra = 22 if self.icon_painter else 0
        return QSize(metrics.horizontalAdvance(text) + 28 + extra, max(self.minimumHeight(), 30))

    elides = True  # 0.14.0-beta.2: a button squeezed by its layout ends its text in "…" (the whole text is in the tooltip)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        extra = 22 if self.icon_painter else 0
        return QSize(min(self.sizeHint().width(), 44 + extra), max(self.minimumHeight(), 30))

    def _shown_text(self, room: float) -> str:
        text = self._words()
        metrics = self.fontMetrics()
        if metrics.horizontalAdvance(text) <= room:
            return text
        return metrics.elidedText(text, Qt.TextElideMode.ElideRight, max(0, int(room)))

    def paintEvent(self, _event) -> None:  # noqa: N802
        if CLEAN:
            if self.segment:
                self._paint_segment()
            elif self.round:
                self._paint_round()
            else:
                self._paint_pill()
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = chamfer(r, self.cut)
        tone = self.tone_color()
        on = self.isChecked()
        hover = self.underMouse() and self.isEnabled()
        if on and self.calm:
            # 0.15.0-beta.10: filled in a strong blue, with a line under it (beta.9's dark button with blue words differed
            # from "MUTE" by one letter). Filled with a slashed icon means muted: blue for you, red for your stream.
            p.fillPath(path, QColor(DEEP))
            p.fillPath(path, qcolor(LISTEN, 0.65))
            p.setPen(QPen(QColor(LISTEN), 2))
            p.drawLine(QPointF(r.left() + self.cut, r.bottom() - 1), QPointF(r.right(), r.bottom() - 1))
            ink = QColor("#ffffff")
            edge = QColor(LISTEN)
        elif on and not self.solid:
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
            if on and self.slash:  # muted: a line through the icon
                p.setPen(QPen(ink, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(x - 1, r.center().y() + 9), QPointF(x + 17, r.center().y() - 9))
                p.setPen(ink)
            if text:
                p.drawText(QRectF(x + 24, r.top(), r.width(), r.height()), int(Qt.AlignmentFlag.AlignVCenter), text)
        else:
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), self._shown_text(r.width() - 12))
        p.end()


def _glass_fill(r: QRectF, top: int, bottom: int) -> QLinearGradient:
    g = QLinearGradient(r.topLeft(), r.bottomLeft())
    g.setColorAt(0, QColor(255, 255, 255, top))
    g.setColorAt(1, QColor(255, 255, 255, bottom))
    return g


def _focus_ring(p: QPainter, path: QPainterPath) -> None:
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(TEXT), 2))
    p.drawPath(path)


def _paint_pill(self) -> None:
    """Clean look: a capsule with its words as written; its tone's colour fills it only when it is on (Mute, Hear stream),
    except a muted Listen, which is calm (dark, with blue words): only a mute that leaves the stream is red."""
    p = QPainter(self)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
    path = QPainterPath()
    radius = min(r.height() / 2, 16)
    path.addRoundedRect(r, radius, radius)
    tone, on = self.tone_color(), self.isChecked()
    hover = self.underMouse() and self.isEnabled()
    if on:  # (0.15.0-beta.10: a muted Listen is filled too, in blue: filled means muted in both looks)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, QColor(tone).lighter(112))
        g.setColorAt(1, QColor(tone))
        p.fillPath(path, g)
        ink = QColor(BG if self.tone in ("cast", "warn", "live", "record", "accent") else "#ffffff")
    else:
        p.fillPath(path, _glass_fill(r, 58 if hover else 40, 30 if hover else 16))
        ink = QColor(TEXT)
    if not self.isEnabled():
        ink = QColor(FAINT)
    rim = QLinearGradient(r.topLeft(), r.bottomLeft())
    rim.setColorAt(0, QColor(255, 255, 255, 110 if self.isEnabled() else 50))
    rim.setColorAt(1, QColor(255, 255, 255, 28))
    p.setPen(QPen(rim, 1))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)
    if self.hasFocus():
        _focus_ring(p, path)
    p.setFont(self.font())
    metrics = self.fontMetrics()
    icon = self.icon_painter is not None
    text = self._shown_text(r.width() - 20 - (24 if icon else 0))
    total = metrics.horizontalAdvance(text) + ((24 if text else 16) if icon else 0)
    x = r.center().x() - total / 2
    if icon:
        self.icon_painter(p, QRectF(x, r.center().y() - 8, 16, 16), ink)
        if on and self.slash:
            p.setPen(QPen(ink, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(x - 1, r.center().y() + 9), QPointF(x + 17, r.center().y() - 9))
        x += 24 if text else 16
    p.setPen(ink)
    p.drawText(QRectF(x, r.top(), r.width(), r.height()), int(Qt.AlignmentFlag.AlignVCenter), text)
    p.end()


def _paint_round(self) -> None:
    """Clean look: a round icon toggle (a card's mutes). Off: light glass. A muted Broadcast: solid red with a slash. A muted
    Listen: a dark circle with the icon and slash in soft blue (muted for you, calm, and plainly still a button)."""
    p = QPainter(self)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    side = min(self.width(), self.height()) - 2
    r = QRectF((self.width() - side) / 2, (self.height() - side) / 2, side, side)
    tone, on = self.tone_color(), self.isChecked()
    hover = self.underMouse() and self.isEnabled()
    if on:  # (0.15.0-beta.10: a muted Listen is a filled blue circle, as a muted Broadcast is a filled red one)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, QColor(tone).lighter(125))
        g.setColorAt(1, QColor(tone))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        ink = QColor("#ffffff")
    else:
        p.setBrush(_glass_fill(r, 64 if hover else 46, 30 if hover else 18))
        rim = QLinearGradient(r.topLeft(), r.bottomLeft())
        rim.setColorAt(0, QColor(255, 255, 255, 110))
        rim.setColorAt(1, QColor(255, 255, 255, 30))
        p.setPen(QPen(rim, 1))
        ink = QColor(TEXT)
    if not self.isEnabled():
        ink = QColor(FAINT)
    p.drawEllipse(r)
    if self.icon_painter is not None:
        self.icon_painter(p, QRectF(r.center().x() - 8, r.center().y() - 8, 16, 16), ink)
    if on:  # the slash: muted
        inset = side * 0.29
        p.setPen(QPen(ink, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(r.left() + inset, r.bottom() - inset), QPointF(r.right() - inset, r.top() + inset))
    if self.hasFocus():
        ring = QPainterPath()
        ring.addEllipse(r)
        _focus_ring(p, ring)
    p.end()


def _paint_segment(self) -> None:
    """Clean look: one choice of a Segmented row; the chosen one is a raised pill."""
    p = QPainter(self)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r = QRectF(self.rect()).adjusted(3, 3, -3, -3)
    path = QPainterPath()
    path.addRoundedRect(r, r.height() / 2, r.height() / 2)
    on = self.isChecked()
    if on:
        p.fillPath(path.translated(0, 1.5), QColor(0, 0, 0, 60))
        p.fillPath(path, _glass_fill(r, 80, 40))
        p.setPen(QPen(QColor(255, 255, 255, 120), 1))
        p.drawPath(path)
    elif self.underMouse() and self.isEnabled():
        p.fillPath(path, QColor(255, 255, 255, 18))
    if self.hasFocus():
        _focus_ring(p, path)
    p.setFont(self.font())
    ink = QColor("#ffffff" if on else TEXT2)
    if not self.isEnabled():
        ink = QColor(FAINT)
    icon = self.icon_painter is not None
    text = self._shown_text(r.width() - 12 - (16 if icon else 0))
    total = p.fontMetrics().horizontalAdvance(text) + (16 if icon else 0)
    x = r.center().x() - total / 2
    if icon:
        self.icon_painter(p, QRectF(x - 4, r.center().y() - 8, 16, 16), ink)
        x += 16
    p.setPen(ink)
    p.drawText(QRectF(x, r.top(), r.width(), r.height()), int(Qt.AlignmentFlag.AlignVCenter), text)
    p.end()


HudButton._paint_pill = _paint_pill
HudButton._paint_round = _paint_round
HudButton._paint_segment = _paint_segment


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
            button.segment = True
            button.setAccessibleName(text.title())
            if dot:
                button.icon_painter = _dot_painter(dot)
            button.setMinimumWidth(button.sizeHint().width())  # (a choice is never cut short)
            button.clicked.connect(lambda _c=False, key=key: self.set_current(key, emit=True))
            row.addWidget(button)
            self.buttons[key] = button
        self.set_current(current)

    def restyle(self) -> None:
        """The look changed: each choice in the look's font, at the width its words need."""
        for button in self.buttons.values():
            button.setMinimumWidth(0)
            button.restyle()
            button.setMinimumWidth(button.sizeHint().width())
        self.update()

    def set_current(self, key: str, emit: bool = False) -> None:
        for k, button in self.buttons.items():
            button.setChecked(k == key)
            button.update()
        if emit:
            self.chosen.emit(key)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if CLEAN:  # one track, the chosen choice a raised pill in it
            r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            path = QPainterPath()
            path.addRoundedRect(r, r.height() / 2, r.height() / 2)
            p.fillPath(path, QColor(255, 255, 255, 26))
            p.setPen(QPen(QColor(255, 255, 255, 50), 1))
            p.drawPath(path)
            p.end()
            return
        p.fillPath(chamfer(QRectF(self.rect()), 7), QColor(EDGE_HI))
        p.end()


def _dot_painter(color):
    """A small light in ``color`` (a colour, or something to call for it: a look's colours change)."""

    def paint(p: QPainter, rect: QRectF, _ink, color=color) -> None:
        color = color() if callable(color) else color
        c = rect.center()
        if CLEAN:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(color))
            p.drawEllipse(c, 4, 4)
            return
        square = QRectF(c.x() - 3, c.y() - 3, 6, 6)
        if not _reduce:
            p.fillRect(square.adjusted(-2, -2, 2, 2), qcolor(color, 0.25))
        p.fillRect(square, QColor(color))

    return paint


def square_light(p: QPainter, center: QPointF, size: float, color: str, glow: bool = True) -> None:
    """A small square indicator light (round in the Clean look)."""
    if CLEAN:
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(color))
        p.drawEllipse(center, size / 2, size / 2)
        p.restore()
        return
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
        # 0.15.0-beta.11: Clean's Sources button, and a channel's kind on its tile when no single app owns it
        elif name == "sliders":
            for x, knob in ((7, 9), (12, 15), (17, 7)):
                p.drawLine(QPointF(x, 4), QPointF(x, 20))
                p.setBrush(ink if isinstance(ink, QColor) else QColor(ink))
                p.drawEllipse(QPointF(x, knob), 2.2, 2.2)
                p.setBrush(Qt.BrushStyle.NoBrush)
        elif name == "desktop":
            p.drawRoundedRect(QRectF(3, 4, 18, 12), 2, 2)
            p.drawLine(QPointF(12, 16), QPointF(12, 20))
            p.drawLine(QPointF(8, 20), QPointF(16, 20))
        elif name == "globe":
            p.drawEllipse(QPointF(12, 12), 9, 9)
            p.drawEllipse(QRectF(8, 3, 8, 18))
            p.drawLine(QPointF(3, 12), QPointF(21, 12))
        elif name == "game":
            path = QPainterPath()
            path.addRoundedRect(QRectF(2.5, 7, 19, 11), 5.5, 5.5)
            p.drawPath(path)
            p.drawLine(QPointF(7, 10.5), QPointF(7, 14.5))
            p.drawLine(QPointF(5, 12.5), QPointF(9, 12.5))
            p.setBrush(ink if isinstance(ink, QColor) else QColor(ink))
            p.drawEllipse(QPointF(15.5, 11), 1.2, 1.2)
            p.drawEllipse(QPointF(18, 13.5), 1.2, 1.2)
        elif name == "chat":
            path = QPainterPath(QPointF(7, 18))
            path.lineTo(4, 21)
            path.lineTo(4.6, 16.4)
            path.arcTo(QRectF(3, 4, 18, 14), 200, -320)
            path.closeSubpath()
            p.drawPath(path)
        elif name == "music":
            p.drawLine(QPointF(9, 17), QPointF(9, 5))
            p.drawLine(QPointF(9, 5), QPointF(19, 3))
            p.drawLine(QPointF(19, 3), QPointF(19, 15))
            p.setBrush(ink if isinstance(ink, QColor) else QColor(ink))
            p.drawEllipse(QPointF(6.5, 17.5), 2.6, 2.2)
            p.drawEllipse(QPointF(16.5, 15.5), 2.6, 2.2)
        elif name == "gear":
            p.drawEllipse(QPointF(12, 12), 3, 3)
            p.drawEllipse(QPointF(12, 12), 7, 7)
            for i in range(8):
                a = math.radians(i * 45)
                p.drawLine(
                    QPointF(12 + 7 * math.cos(a), 12 + 7 * math.sin(a)), QPointF(12 + 9.5 * math.cos(a), 12 + 9.5 * math.sin(a))
                )
        elif name == "wave":  # any other channel: a sound wave
            for x, h in ((5, 4), (9, 9), (13, 14), (17, 8), (21, 4)):
                p.drawLine(QPointF(x - 1.5, 12 - h / 2), QPointF(x - 1.5, 12 + h / 2))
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
