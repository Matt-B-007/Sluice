# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.16: Sluice's logo, drawn: the dial ring (Listen blue turning into Broadcast orange, open at the bottom as the
dials are) with a slim silver S lying on its side in the middle, on a dark round badge. tools/make-logo.py writes the files
from it (sluice.svg, the launcher icon and the small PNGs); the tray draws its states from it."""

from __future__ import annotations

from functools import lru_cache
from typing import Optional

# The S's centre line (an S standing up, -0.6 to 0.6), laid on its side and placed as in the render
SPINE = [
    (0.30, 0.40),
    (0.12, 0.55),
    (-0.15, 0.54),
    (-0.32, 0.37),
    (-0.25, 0.13),
    (0.0, 0.02),
    (0.25, -0.10),
    (0.33, -0.34),
    (0.16, -0.54),
    (-0.14, -0.56),
    (-0.33, -0.42),
]
SIZES = (16, 24, 32, 48, 64, 128, 256, 512)


def s_path(scale: float = 57.5 * 0.84, centre: float = 64.0) -> str:
    """The S as cubic Bézier curves through its centre line (Catmull-Rom made into Bézier)."""
    pts = [(centre + y * scale, centre + x * scale) for x, y in SPINE]  # (lying on its side, turned a quarter to the right)
    ext = [pts[0]] + pts + [pts[-1]]
    out = [f"M{pts[0][0]:.2f} {pts[0][1]:.2f}"]
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        out.append(f"C{c1[0]:.2f} {c1[1]:.2f} {c2[0]:.2f} {c2[1]:.2f} {p2[0]:.2f} {p2[1]:.2f}")
    return " ".join(out)


def svg(s_width: float = 5.5, ring: str = "", s_colour: str = "", closed: bool = False) -> str:
    """The logo as SVG text. ``ring`` and ``s_colour`` draw them in one colour (the tray's states); ``closed`` closes the ring
    (the tray while you talk)."""
    import math

    r = 43.75
    start, end = math.radians(135), math.radians(405)
    x1, y1 = 64 + r * math.cos(start), 64 + r * math.sin(start)
    x2, y2 = 64 + r * math.cos(end), 64 + r * math.sin(end)
    ring_stroke = ring or "url(#ring)"
    s_stroke = s_colour or "url(#silver)"
    if closed:
        ring_part = f'<circle cx="64" cy="64" r="{r}" fill="none" stroke="{ring_stroke}" stroke-width="10.5"/>'
    else:
        ring_part = (
            f'<path d="M{x1:.2f} {y1:.2f} A{r} {r} 0 1 1 {x2:.2f} {y2:.2f}" fill="none" stroke="{ring_stroke}" '
            'stroke-width="10.5" stroke-linecap="round"/>'
        )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">
<title>Sluice</title>
<!-- 0.15.0-beta.16: Sluice's dial ring, Listen blue (#1f73ff) turning into Broadcast orange (#ff6b0a), open at the bottom as the
dials are, with a slim silver S lying on its side in the middle, on a dark round badge (#181c2a). Made by tools/make-logo.py;
the large PNGs come from the Blender render (docs/logo-render.png). -->
<defs>
<linearGradient id="ring" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#1f73ff"/><stop offset="1" stop-color="#ff6b0a"/></linearGradient>
<linearGradient id="silver" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f5f7fb"/><stop offset="0.5" stop-color="#9aa1ad"/><stop offset="1" stop-color="#e6e9ef"/></linearGradient>
</defs>
<circle cx="64" cy="64" r="60" fill="#181c2a"/>
{ring_part}
<path d="{s_path()}" fill="none" stroke="{s_stroke}" stroke-width="{s_width}" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


# 0.15.0-beta.17: the tray's pictures (they were drawn by sluice/ui_icons.py in the Python window)
# ------------------------------------------------------------------------------------------ the system tray icon
TRAY_STATES = ("idle", "talking", "muted", "disconnected")
# 0.13.1: the House Standard's amber and red status colours; 0.15.0-beta.10: blue for an update
TRAY_DOTS = {"warning": "#fbbf24", "problem": "#f87171", "update": "#60a5fa"}
_TRAY_SIZES = (16, 22, 24, 32, 48, 64)


@lru_cache(maxsize=32)
def _logo_svg(px: int, ring: str = "", s_colour: str = "", closed: bool = False) -> bytes:
    """0.15.0-beta.16: the logo as SVG text for the tray, in this state's colours, with a bolder S at small sizes."""
    width = 5.5 if px >= 48 else 7.5 if px >= 24 else 9.0
    return svg(width, ring, s_colour, closed).encode("utf-8")


# 0.15.0-beta.16: the new logo (the dial ring from Listen blue to Broadcast orange, a silver S). Idle: the logo as it is.
# Talking: the ring closes and lights up in bright green (as before). Muted: faded, the ring red, with the red badge.
# Disconnected: all grey, faded. (0.13.1-beta.2 to beta.15: a blue S between green arcs.)
TALKING_DARK, TALKING_LIGHT = "#4ade80", "#15803d"
MUTED_RED = "#ef4444"
DISCONNECTED_GREY = "#8a94a3"


TRAY_CROP = (4.0, 120.0)  # the logo's round badge: from 4, 120 units wide (of its 128)


def tray_pixmap(state: str, px: int, dot: Optional[str] = None, dark_panel: bool = True):
    """The logo for the system tray, on a transparent background like the logo itself (Sluice's tray is the House Standard's
    reference):

    - idle: the logo as it is; talking: the ring closes and lights up in full bright green (the dark or light variant, to
      suit the panel) (0.15.0-beta.16: the new logo);
    - muted (on purpose): the whole logo fades, the ring turns red, and a red badge sits in the bottom-right corner;
    - disconnected (0.13.1): the whole logo in grey, faded (the microphone cannot be read, so it never shows talking);
    - ``dot`` (0.13.1): "warning" (amber) or "problem" (red), a small dot in the bottom-right corner, or the top-right while
      the mute badge has the bottom-right.

    The picture is cropped to the logo so it fills the tray slot like the other icons there, and drawn at the exact pixel
    size so it stays sharp."""
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
    from PySide6.QtSvg import QSvgRenderer

    pixmap = QPixmap(px, px)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    origin, size = TRAY_CROP
    k = px / size
    painter.scale(k, k)
    painter.translate(-origin, -origin)  # from here on everything is drawn in the logo's own 128-unit picture
    talking = TALKING_DARK if dark_panel else TALKING_LIGHT
    if state == "talking":  # the ring closes and lights up
        text = _logo_svg(px, talking, "", True)
    elif state == "muted":
        text = _logo_svg(px, MUTED_RED)
    elif state == "disconnected":  # all grey: the ring and the S
        text = _logo_svg(px, DISCONNECTED_GREY, DISCONNECTED_GREY)
    else:
        text = _logo_svg(px)
    renderer = QSvgRenderer(text)
    if state in ("muted", "disconnected"):
        painter.setOpacity(0.45)
    if renderer.isValid():
        renderer.render(painter, QRectF(origin, origin, size, size))
    painter.setOpacity(1.0)
    end = origin + size
    if state == "muted":
        radius = 0.234 * size  # the badge keeps its share of the icon
        centre = QPointF(end - radius - 1.0, end - radius - 1.0)
        painter.setPen(QPen(QColor("#10131a"), max(1.0 / k, 3.0)))  # a dark rim so the badge stands out on any tray
        painter.setBrush(QColor(MUTED_RED))
        painter.drawEllipse(centre, radius, radius)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#ffffff"))
        bar_w, bar_h = radius * 1.0, radius * 0.3
        painter.drawRoundedRect(QRectF(centre.x() - bar_w / 2, centre.y() - bar_h / 2, bar_w, bar_h), bar_h / 2, bar_h / 2)
    if dot in TRAY_DOTS:
        radius = 0.17 * size
        y = origin + radius + 1.0 if state == "muted" else end - radius - 1.0  # the badge keeps the bottom-right
        centre = QPointF(end - radius - 1.0, y)
        painter.setPen(QPen(QColor("#10131a"), max(1.0 / k, 3.0)))
        painter.setBrush(QColor(TRAY_DOTS[dot]))
        painter.drawEllipse(centre, radius, radius)
    painter.end()
    return pixmap
