#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Make Sluice's logo files (0.16.0-beta.1: the framed ring, tools/logo.py): the SVG, the launcher's SVG, the PNGs and the
tray's pictures, every one drawn from the same SVG.

    QT_QPA_PLATFORM=offscreen python3 tools/make-logo.py     (a developer tool: it draws with PySide6, pip install PySide6)
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from logo import SIZES, TRAY_DOTS, TRAY_PX, TRAY_STATES, svg, tray_svg  # noqa: E402


def main() -> None:
    from PySide6.QtCore import QByteArray, QRectF, Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    app = QGuiApplication.instance() or QGuiApplication(sys.argv)

    def draw(text: str, size: int) -> QImage:
        renderer = QSvgRenderer(QByteArray(text.encode("utf-8")))
        image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        renderer.render(painter, QRectF(0, 0, size, size))
        painter.end()
        return image

    data = ROOT / "sluice" / "data"
    text = svg()
    (data / "sluice.svg").write_text(text, encoding="utf-8")
    (data / "sluice-launcher.svg").write_text(text, encoding="utf-8")
    for size in SIZES:
        draw(text, size).save(str(data / "png" / f"sluice-{size}.png"))
    # the tray's pictures: tray/light/ for a dark desktop theme and tray/dark/ for a light one; the window picks by the theme
    tray = data / "tray"
    for style in ("light", "dark"):
        folder = tray / style
        folder.mkdir(parents=True, exist_ok=True)
        for state in TRAY_STATES:
            for dot in (None, *TRAY_DOTS):
                name = state if dot is None else f"{state}-{dot}"
                draw(tray_svg(state, style, dot), TRAY_PX).save(str(folder / f"{name}.png"))
    del app
    print("logo files made")


if __name__ == "__main__":
    main()
