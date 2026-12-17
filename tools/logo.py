# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.16: Sluice's logo, drawn: the dial ring (Listen blue turning into Broadcast orange, open at the bottom as the
dials are) with a slim silver S lying on its side in the middle, on a dark round badge. tools/make-logo.py writes the files
from it (sluice.svg, the launcher icon and the small PNGs); the tray draws its states from it."""

from __future__ import annotations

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
SIZES = (32, 256)  # (0.15.0-beta.29: the SVG plus a bold small icon and a large one)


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


def svg(s_width: float = 5.5, ring: str = "", s_colour: str = "", closed: bool = False, ring_width: float = 10.5) -> str:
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
        ring_part = f'<circle cx="64" cy="64" r="{r}" fill="none" stroke="{ring_stroke}" stroke-width="{ring_width}"/>'
    else:
        ring_part = (
            f'<path d="M{x1:.2f} {y1:.2f} A{r} {r} 0 1 1 {x2:.2f} {y2:.2f}" fill="none" stroke="{ring_stroke}" '
            f'stroke-width="{ring_width}" stroke-linecap="round"/>'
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
# (0.15.0-beta.29: no update dot; an update shows in the window, as the house standard says)
TRAY_DOTS = {"warning": "#fbbf24", "problem": "#f87171"}


# 0.15.0-beta.16: the new logo (the dial ring from Listen blue to Broadcast orange, a silver S). Idle: the logo as it is.
# Talking: the ring closes and lights up in bright green (as before). Muted: faded, the ring red, with the red badge.
# Disconnected: all grey, faded. (0.13.1-beta.2 to beta.15: a blue S between green arcs.)
TALKING_DARK, TALKING_LIGHT = "#4ade80", "#15803d"
MUTED_RED = "#ef4444"
DISCONNECTED_GREY = "#8a94a3"


# 0.15.0-beta.19: the tray icon looked smaller than the others: it was the whole logo, a dark round badge with a thin ring,
# and on a dark panel the badge vanished and only the ring showed. Now a glyph made for the tray: no badge, the ring and S
# bolder and filling the square as the other tray icons do, in three styles: the logo's colours, white (for dark panels)
# and dark (for light panels), as Settings › Your desktop › Tray icon chooses.
TRAY_STYLES = {"colour": None, "light": "#f4f6fa", "dark": "#1d2230"}
TRAY_PX = 128  # (drawn large and shrunk by the panel: it stays sharp on high-resolution screens and large panels)


def tray_glyph_svg(state: str, style: str = "colour", dark_panel: bool = True) -> str:
    """The tray glyph as SVG text in a 128-unit square: the ring (radius 52, 16 wide) and the S (14 wide), with no badge."""
    import math

    mono = TRAY_STYLES.get(style)
    r, ring_w, s_w = 51.0, 17.0, 14.0
    start, end = math.radians(135), math.radians(405)
    x1, y1 = 64 + r * math.cos(start), 64 + r * math.sin(start)
    x2, y2 = 64 + r * math.cos(end), 64 + r * math.sin(end)
    talking = TALKING_DARK if (dark_panel or style == "light") else TALKING_LIGHT
    ring = {"talking": talking, "muted": MUTED_RED, "disconnected": DISCONNECTED_GREY}.get(state, mono or "url(#ring)")
    s_colour = DISCONNECTED_GREY if state == "disconnected" else (mono or "#f2f4f8")
    if state == "talking":
        ring_part = f'<circle cx="64" cy="64" r="{r}" fill="none" stroke="{ring}" stroke-width="{ring_w}"/>'
    else:
        ring_part = (
            f'<path d="M{x1:.2f} {y1:.2f} A{r} {r} 0 1 1 {x2:.2f} {y2:.2f}" fill="none" stroke="{ring}" '
            f'stroke-width="{ring_w}" stroke-linecap="round"/>'
        )
    # (a thin dark outline under the colour S, so it shows on light panels too)
    outline = (
        f'<path d="{s_path(57.5 * 0.80)}" fill="none" stroke="#10131a" stroke-opacity="0.55" stroke-width="{s_w + 5}" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
        if mono is None and state != "disconnected"
        else ""
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">
<defs><linearGradient id="ring" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#2a7dff"/><stop offset="1" stop-color="#ff7414"/></linearGradient></defs>
{ring_part}
{outline}
<path d="{s_path(57.5 * 0.80)}" fill="none" stroke="{s_colour}" stroke-width="{s_w}" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


def tray_glyph(state: str, px: int, dot: Optional[str] = None, style: str = "colour"):
    """The tray glyph as a picture: faded when muted or disconnected, a red mute badge and the status dot as before."""
    from PySide6.QtCore import QByteArray, QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
    from PySide6.QtSvg import QSvgRenderer

    pixmap = QPixmap(px, px)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    k = px / 128.0
    painter.scale(k, k)
    renderer = QSvgRenderer(QByteArray(tray_glyph_svg(state, style).encode("utf-8")))
    if state in ("muted", "disconnected"):
        painter.setOpacity(0.55)
    renderer.render(painter, QRectF(0, 0, 128, 128))
    painter.setOpacity(1.0)
    rim = QColor("#10131a") if style != "dark" else QColor("#f4f6fa")
    if state == "muted":
        radius = 30.0
        centre = QPointF(128 - radius - 1.0, 128 - radius - 1.0)
        painter.setPen(QPen(rim, 6.0))
        painter.setBrush(QColor(MUTED_RED))
        painter.drawEllipse(centre, radius, radius)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#ffffff"))
        bar_w, bar_h = radius * 1.0, radius * 0.3
        painter.drawRoundedRect(QRectF(centre.x() - bar_w / 2, centre.y() - bar_h / 2, bar_w, bar_h), bar_h / 2, bar_h / 2)
    if dot in TRAY_DOTS:
        radius = 22.0
        y = radius + 1.0 if state == "muted" else 128 - radius - 1.0
        centre = QPointF(128 - radius - 1.0, y)
        painter.setPen(QPen(rim, 6.0))
        painter.setBrush(QColor(TRAY_DOTS[dot]))
        painter.drawEllipse(centre, radius, radius)
    painter.end()
    return pixmap
