#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Make the fonts Sluice carries (0.16.0-beta.10), in sluice/data/fonts:

  Inter-Regular, -Medium, -SemiBold     the words: the makers' files (SIL Open Font License), cut down to the letters of
                                        European languages, with every number the same width, so a level does not
                                        wobble as it changes
  SluiceIcons                           the icons, as one letter each (Lucide's drawings, ISC licence): sharp at any
                                        size, in any colour, with no picture files and nothing to install
  IBMPlexMono-Regular                   the bug report's text (made with tools/rename-fonts.py until 0.16.0-beta.9)

If the same family is installed on the computer (an Inter often is), Qt mixes the two up and words come out in odd places or
as symbols (0.15.0-beta.28). So each file has a name of its own that no other font has, starting with "Sluice ".

    python3 tools/make-fonts.py INTER_FOLDER LUCIDE_ICONS_FOLDER

INTER_FOLDER holds Inter-Regular.woff2 and the rest (npm: inter-ui, web/), LUCIDE_ICONS_FOLDER mic.svg and the rest (npm:
lucide-static, icons/). Needs fonttools, brotli and picosvg (pip install). It also writes the icons' letters into
rust/sluice_app/qml/Icon.qml, between the two marks there.
"""

from __future__ import annotations

import os
import re
import sys

from fontTools import subset
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "sluice", "data", "fonts")
ICON_QML = os.path.join(HERE, "..", "rust", "sluice_app", "qml", "Icon.qml")

WORDS = {
    "Inter-Regular": "Sluice Sans",
    "Inter-Medium": "Sluice Sans Medium",
    "Inter-SemiBold": "Sluice Sans SemiBold",
}
LETTERS = (
    list(range(0x20, 0x250))
    + list(range(0x370, 0x530))
    + list(range(0x1E00, 0x1F00))
    + list(range(0x2000, 0x2070))
    + [
        0x20AC,
        0x2122,
        0x2190,
        0x2191,
        0x2192,
        0x2193,
        0x2197,
        0x2212,
        0x221E,
        0x2248,
        0x2264,
        0x2265,
        0x25CF,
        0x25CB,
        0x2713,
        0x2715,
    ]
)
# the icons, in the order of their letters (new ones go at the end, so the others keep theirs)
ICONS = [
    "mic",
    "mic-off",
    "monitor",
    "globe",
    "gamepad-2",
    "message-circle",
    "music",
    "bell",
    "video",
    "audio-lines",
    "headphones",
    "headphone-off",
    "radio",
    "radio-off",
    "link",
    "unlink",
    "plus",
    "search",
    "ellipsis",
    "chevron-down",
    "chevron-right",
    "chevron-up",
    "chevrons-up-down",
    "volume-2",
    "volume-x",
    "volume-1",
    "circle-check",
    "triangle-alert",
    "circle-x",
    "circle-alert",
    "circle",
    "x",
    "check",
    "settings",
    "app-window",
    "download",
    "archive",
    "circle-question-mark",
    "arrow-left",
    "ear",
    "play",
    "circle-play",
    "sliders-horizontal",
    "pencil",
    "trash-2",
    "power",
    "sparkles",
    "wand-sparkles",
    "rotate-ccw",
    "keyboard",
    "refresh-cw",
    "activity",
    "menu",
    "layers",
]


def rename(font: TTFont, family: str) -> None:
    names = font["name"]
    postscript = family.replace(" ", "") + "-Regular"
    # 1 family, 2 style, 3 unique id, 4 full name, 6 PostScript name, 16/17 typographic family and style
    # (dropped, so the one family above is the only one), 21/22 the same for WWS
    for record in list(names.names):
        if record.nameID in (16, 17, 21, 22, 25):
            names.removeNames(nameID=record.nameID)
    for name_id, text in ((1, family), (2, "Regular"), (3, postscript), (4, family), (6, postscript)):
        names.setName(text, name_id, 3, 1, 0x409)
        names.setName(text, name_id, 1, 0, 0)
    # (each file is a family of its own, so each says it is the regular one: Qt would thicken or refuse one that did not)
    font["OS/2"].usWeightClass = 400
    font["OS/2"].fsSelection = (font["OS/2"].fsSelection & ~0b100001) | 0b1000000
    font["head"].macStyle = 0


def words(folder: str) -> None:
    for file, family in WORDS.items():
        font = TTFont(os.path.join(folder, file + ".woff2"))
        # every number as wide as the others: the font's own "tnum" ones, put in place of the usual ones
        tabular: dict[str, str] = {}
        gsub = font["GSUB"].table
        for record in gsub.FeatureList.FeatureRecord:
            if record.FeatureTag != "tnum":
                continue
            for index in record.Feature.LookupListIndex:
                for table in gsub.LookupList.Lookup[index].SubTable:
                    table = getattr(table, "ExtSubTable", table)
                    tabular.update(getattr(table, "mapping", {}))
        for table in font["cmap"].tables:
            for code in list(range(0x30, 0x3A)):
                if code in table.cmap:
                    table.cmap[code] = tabular.get(table.cmap[code], table.cmap[code])
        options = subset.Options()
        options.layout_features = ["kern", "mark", "mkmk", "ccmp", "locl"]
        options.name_IDs = ["*"]
        options.notdef_outline = True
        options.hinting = False
        cut = subset.Subsetter(options)
        cut.populate(unicodes=LETTERS)
        cut.subset(font)
        rename(font, family)
        font.flavor = "woff"
        font.save(os.path.join(OUT, file + ".woff"))
        print(f"{file}: {family}")


def icons(folder: str) -> None:
    from picosvg.svg import SVG

    size, up = 1000, 850
    order, cmap, glyphs, letters = [".notdef"], {}, {}, {}
    pen = TTGlyphPen(None)
    glyphs[".notdef"] = pen.glyph()
    for k, name in enumerate(ICONS):
        with open(os.path.join(folder, name + ".svg"), encoding="utf-8") as f:
            text = f.read()
        text = re.sub(r'stroke-width="[^"]*"', 'stroke-width="1.75"', text).replace("currentColor", "black")
        drawn = SVG.fromstring(text).topicosvg()
        pen = TTGlyphPen(None)
        scale = size / 24
        # (SVG counts down from the top, a font up from the line the letters stand on)
        through = TransformPen(Cu2QuPen(pen, max_err=0.6, reverse_direction=True), (scale, 0, 0, -scale, 0, up))
        for shape in drawn.shapes():
            parse_path(shape.as_path().d, through)
        glyph = "icon" + re.sub(r"[^a-z0-9]", "", name)
        order.append(glyph)
        glyphs[glyph] = pen.glyph()
        cmap[0xE100 + k] = glyph
        letters[name] = 0xE100 + k
    build = FontBuilder(size, isTTF=True)
    build.setupGlyphOrder(order)
    build.setupCharacterMap(cmap)
    build.setupGlyf(glyphs)
    build.setupHorizontalMetrics(
        {g: (size, build.font["glyf"][g].xMin if g != ".notdef" and glyphs[g].numberOfContours else 0) for g in order}
    )
    build.setupHorizontalHeader(ascent=up, descent=up - size)
    build.setupNameTable(
        {
            "familyName": "Sluice Icons",
            "styleName": "Regular",
            "copyright": "Lucide's drawings, ISC licence (see docs/THIRD-PARTY.md)",
        }
    )
    build.setupOS2(
        sTypoAscender=up, sTypoDescender=up - size, sTypoLineGap=0, usWinAscent=up, usWinDescent=size - up, fsSelection=0b1000000
    )
    build.setupPost()
    build.font.flavor = "woff"
    build.font.save(os.path.join(OUT, "SluiceIcons.woff"))
    with open(ICON_QML, encoding="utf-8") as f:
        qml = f.read()
    table = ",\n".join(
        "        " + ", ".join(f'"{n}": "\\u{letters[n]:x}"' for n in ICONS[i : i + 6]) for i in range(0, len(ICONS), 6)
    )
    qml = re.sub(r"(// \[icons\n).*?(        // icons\])", lambda m: m[1] + table + "\n" + m[2], qml, flags=re.DOTALL)
    with open(ICON_QML, "w", encoding="utf-8") as f:
        f.write(qml)
    print(f"SluiceIcons: {len(ICONS)} icons")


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    words(sys.argv[1])
    icons(sys.argv[2])


if __name__ == "__main__":
    main()
