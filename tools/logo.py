# SPDX-License-Identifier: GPL-3.0-or-later
"""Sluice's logo, drawn (0.16.0-beta.10): an S made of a meter's blocks. The upper hook is white (You, what you hear), the
lower one coral (Stream, what OBS gets), and they lock into each other. tools/make-logo.py writes the files from it
(sluice.svg, the launcher icon, the PNGs and the tray's pictures); the window draws the same in Mark.qml.

The app's icon has the window's near-black behind it, so it holds on a light desktop too. The tray's has nothing behind it:
its white blocks are dark on a light panel (tray/dark/). It changes with the microphone: the upper hook green while you talk,
the whole S coral with a gap through it while you are muted (so it reads without colour too), faded while no sound runs. A
warning or a problem takes the bottom-right corner as a dot."""

from __future__ import annotations

YOU = "#f4f4f5"
STREAM = "#ff6b61"
INK = "#1b1c1f"  # the white blocks, on a light panel
SIZES = (16, 24, 32, 48, 64, 128, 256)
TRAY_STATES = ("idle", "talking", "muted", "disconnected")
TRAY_DOTS = {"warning": "#ffc94d", "problem": "#ff4d3d"}
TRAY_PX = 128  # (drawn large and shrunk by the panel: it stays sharp on high-resolution screens and large panels)
TALKING = {"light": "#59d499", "dark": "#1f9d62"}
MUTED = {"light": STREAM, "dark": "#e0473d"}

# the blocks in a 24-unit square: x, row (0 to 4), width, which hook (0 You, 1 Stream)
BLOCKS = ((3.2, 0, 17.6, 0), (3.2, 1, 7.2, 0), (3.2, 2, 7.2, 0), (11.6, 2, 9.2, 1), (13.6, 3, 7.2, 1), (3.2, 4, 17.6, 1))


def mark(you: str = YOU, stream: str = STREAM, skip: tuple[int, ...] = ()) -> str:
    """The S in a 24-unit square (no <svg> around it), without the blocks in `skip`."""
    return "".join(
        f'<rect x="{x}" y="{1.6 + row * 4.6:.1f}" width="{width}" height="3.5" rx="1" fill="{stream if hook else you}"/>'
        for k, (x, row, width, hook) in enumerate(BLOCKS)
        if k not in skip
    )


def svg(small: bool = False) -> str:
    """The app's icon: the S on a dark rounded square; `small` (up to 32 pixels) fills more of it."""
    inside = 0.76 if small else 0.62
    at = 50 - 50 * inside
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="128" height="128">\n'
        "<title>Sluice</title>\n"
        "<!-- 0.16.0-beta.10: the S of meter blocks (tools/logo.py). White is what you hear, coral what your stream gets. -->\n"
        '<defs><linearGradient id="b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2a2b30"/>'
        '<stop offset="1" stop-color="#141517"/></linearGradient></defs>\n'
        '<rect x="3" y="3" width="94" height="94" rx="22" fill="url(#b)" stroke="#3a3b41" stroke-width="1.2"/>\n'
        f'<g transform="translate({at:.1f} {at:.1f}) scale({inside * 100 / 24:.4f})">{mark()}</g>\n</svg>\n'
    )


def tray_svg(state: str, style: str = "light", dot: str | None = None) -> str:
    """The tray picture for one state, as SVG text. `style` is "light" (white blocks, for a dark panel) or "dark"."""
    you = YOU if style == "light" else INK
    body = {
        "idle": mark(you, STREAM),
        "talking": mark(TALKING[style], STREAM),
        "muted": mark(MUTED[style], MUTED[style], skip=(2, 3)),
        "disconnected": f'<g opacity="0.45">{mark(you, you)}</g>',
    }[state]
    if state == "muted":  # the middle row is a line through it: muted without its colour, too
        body += f'<rect x="1.2" y="11.2" width="21.6" height="2.6" rx="1.3" fill="{MUTED[style]}"/>'
    if dot is not None:
        panel = "#17181b" if style == "light" else "#eceded"
        body += f'<circle cx="19.4" cy="19.4" r="4.4" fill="{TRAY_DOTS[dot]}" stroke="{panel}" stroke-width="1"/>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="128" height="128">{body}</svg>\n'
