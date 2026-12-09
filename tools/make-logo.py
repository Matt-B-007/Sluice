#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Make Sluice's logo files (0.15.0-beta.16): the flat SVG (tray, window, small sizes) and the PNGs.

    QT_QPA_PLATFORM=offscreen python3 tools/make-logo.py     (a developer tool: it draws with PySide6, pip install PySide6)

The logo: Sluice's dial ring, Listen blue turning into Broadcast orange, open at the bottom, with a slim silver S lying on its
side in the middle, on a dark round badge. The large PNGs (128 px and up) come from the Blender render, docs/logo-render.png
(made with tools/blender/render16.py, logo_dial_s_chrome); the small ones are drawn from the SVG, with a slightly bolder S
at 32 px and under so it does not vanish.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from logo import SIZES, TRAY_DOTS, TRAY_PX, TRAY_STATES, TRAY_STYLES, svg, tray_glyph  # noqa: E402


def main() -> None:
    from PySide6.QtCore import QByteArray, QRectF, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QApplication as QGuiApplication  # (the tray drawing needs a full application)
    from PySide6.QtSvg import QSvgRenderer

    app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    data = ROOT / "sluice" / "data"
    text = svg()
    (data / "sluice.svg").write_text(text, encoding="utf-8")
    # (0.15.0-beta.19: the menu's scalable icon is drawn a little bolder: desktops use it at in-between sizes such as 22 px)
    (data / "sluice-launcher.svg").write_text(svg(8.0, ring_width=13.0), encoding="utf-8")
    render = QImage(str(ROOT / "docs" / "logo-render.png"))
    for size in SIZES:
        if size >= 128 and not render.isNull():
            # the render's badge fills about 83% of it: cut to the badge so it is as large as the flat one
            side = round(render.width() * 0.86)
            badge = render.copy((render.width() - side) // 2, (render.height() - side) // 2, side, side)
            image = badge.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        else:
            # (0.15.0-beta.19: the small sizes the window's title bar and the taskbar use get a bolder ring and S, so they
            # read clearly at 16 to 32 pixels)
            width = 5.5 if size >= 48 else 10.0 if size >= 24 else 12.0
            ring_width = 10.5 if size >= 48 else 14.0 if size >= 24 else 16.0
            renderer = QSvgRenderer(QByteArray(svg(width, ring_width=ring_width).encode("utf-8")))
            image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
            image.fill(Qt.GlobalColor.transparent)
            painter = QPainter(image)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            renderer.render(painter, QRectF(0, 0, size, size))
            painter.end()
        image.save(str(data / "png" / f"sluice-{size}.png"))
    # 0.15.0-beta.16: the tray's pictures for the Rust window (it shows files): each state, with each status dot
    tray = data / "tray"
    tray.mkdir(exist_ok=True)
    # (0.15.0-beta.19: the tray glyph, in each style: tray/<state>.png in colour, tray/light/ and tray/dark/ in one colour)
    for style in TRAY_STYLES:
        folder = tray if style == "colour" else tray / style
        folder.mkdir(exist_ok=True)
        for state in TRAY_STATES:
            for dot in (None, *TRAY_DOTS):
                name = state if dot is None else f"{state}-{dot}"
                tray_glyph(state, TRAY_PX, dot, style).save(str(folder / f"{name}.png"))
    big = QImage(str(data / "png" / "sluice-256.png"))
    big.save(str(ROOT / "docs" / "icon.png"))
    del app
    print("logo files made")


if __name__ == "__main__":
    main()
