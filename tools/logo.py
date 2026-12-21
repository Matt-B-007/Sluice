# SPDX-License-Identifier: GPL-3.0-or-later
"""Sluice's logo, drawn (0.16.0-beta.1): the framed ring. A small ring of six chunky blocks inside four corner ticks, with an
orange level bar in the middle; cyan-white and orange on nothing (no badge behind it), with a thin dark edge so it holds on a
light background too. tools/make-logo.py writes the files from it (sluice.svg, the launcher icon, the PNGs and the tray's
pictures).

The tray: the logo itself, in its own colours and with its dark edge (0.16.0-beta.5: it was one colour that followed the
panel's theme, so it did not look like Sluice's logo), which holds on a dark panel and a light one alike. The frame changes
with the microphone, as the old ring did: green while you talk, red while it is muted (the level bar becomes a red minus,
so it reads without colour too), faded when Sluice is not connected; a warning or a problem takes the bottom-right corner
as a dot."""

from __future__ import annotations

import math
from typing import Optional

YOU = "#d4eef6"
STREAM = "#ff8a2a"
EDGE = "#0b1216"
SIZES = (32, 256)
TRAY_STATES = ("idle", "talking", "muted", "disconnected")
TRAY_DOTS = {"warning": "#ffc21a", "problem": "#ff4d3d"}
TRAY_PX = 128  # (drawn large and shrunk by the panel: it stays sharp on high-resolution screens and large panels)
TALKING = "#3ddc84"
MUTED = "#ff4d3d"

CORNERS = ("M8 30 V8 H30", "M70 8 H92 V30", "M8 70 V92 H30", "M92 70 V92 H70")


def _sector(cx: float, cy: float, r0: float, r1: float, a0: float, a1: float) -> str:
    """A ring block from angle a0 to a1 (degrees, 0 at the top, clockwise)."""

    def p(r: float, a: float) -> tuple[float, float]:
        t = math.radians(a)
        return cx + r * math.sin(t), cy - r * math.cos(t)

    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = p(r1, a0), p(r1, a1), p(r0, a1), p(r0, a0)
    large = 1 if a1 - a0 > 180 else 0
    return (
        f"M{x0:.2f} {y0:.2f} A{r1} {r1} 0 {large} 1 {x1:.2f} {y1:.2f} L{x2:.2f} {y2:.2f} "
        f"A{r0} {r0} 0 {large} 0 {x3:.2f} {y3:.2f} Z"
    )


def ring_blocks(r0: float, r1: float, fill: str, blocks: int = 6, gap: float = 10.0, extra: str = "") -> str:
    step = 300.0 / blocks
    return "".join(
        f'<path d="{_sector(50, 52, r0, r1, -150 + k * step + gap / 2, -150 + (k + 1) * step - gap / 2)}" fill="{fill}"{extra}/>'
        for k in range(blocks)
    )


def mark(
    main: str = YOU,
    accent: str = STREAM,
    frame: Optional[str] = None,
    edge: Optional[str] = EDGE,
    bar: str = "level",
    ring_opacity: float = 1.0,
    corners: tuple[str, ...] = CORNERS,
    stroke: float = 6.0,
) -> str:
    """The framed ring's drawing in a 100-unit square (no <svg> around it)."""
    frame = frame or main
    out = []
    if edge:
        out += [
            f'<path d="{d}" fill="none" stroke="{edge}" stroke-width="{stroke + 2.2}" stroke-linecap="square"/>' for d in corners
        ]
        out.append(ring_blocks(19, 33, edge, extra=f' stroke="{edge}" stroke-width="2.2" stroke-linejoin="round"'))
        if bar == "level":
            out.append(f'<rect x="44.5" y="42.5" width="11" height="19" fill="{edge}"/>')
        elif bar == "minus":
            out.append(f'<rect x="36.5" y="44.5" width="27" height="14" fill="{edge}"/>')
    out += [f'<path d="{d}" fill="none" stroke="{frame}" stroke-width="{stroke}" stroke-linecap="square"/>' for d in corners]
    out.append(f'<g opacity="{ring_opacity}">{ring_blocks(20, 32, main)}</g>')
    if bar == "level":
        out.append(f'<rect x="46" y="44" width="8" height="16" fill="{accent}"/>')
    elif bar == "minus":
        out.append(f'<rect x="38" y="46" width="24" height="11" fill="{accent}"/>')
    return "".join(out)


def svg(edge: bool = True) -> str:
    """The app's icon: the framed ring on nothing, with its thin dark edge."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="128" height="128">\n'
        "<title>Sluice</title>\n"
        "<!-- 0.16.0-beta.1: the framed ring (tools/logo.py). Cyan-white is what you hear, orange what your stream gets. -->\n"
        f"{mark(edge=EDGE if edge else None)}\n</svg>\n"
    )


def tray_svg(state: str, style: str = "light", dot: Optional[str] = None) -> str:
    """The tray picture for one state, as SVG text in a 100-unit square. (0.16.0-beta.5: the same on a dark panel and a
    light one; style is kept so the window's folders, tray/light/ and tray/dark/, still hold a picture each.)"""
    del style
    corners = CORNERS if dot is None else CORNERS[:3]
    body = {
        "idle": mark(YOU, STREAM, corners=corners),
        "talking": mark(YOU, STREAM, frame=TALKING, corners=corners),
        "muted": mark(YOU, MUTED, frame=MUTED, bar="minus", ring_opacity=0.55, corners=corners),
        "disconnected": f'<g opacity="0.5">{mark(YOU, STREAM, bar="none", corners=corners)}</g>',
    }[state]
    if dot is not None:
        body += f'<circle cx="82" cy="82" r="15" fill="{TRAY_DOTS[dot]}" stroke="{EDGE}" stroke-width="2.2"/>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="128" height="128">{body}</svg>\n'
