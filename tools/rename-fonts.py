#!/usr/bin/env python3
"""Give the fonts Sluice carries names of their own (0.16.0-beta.1).

Space Grotesk and IBM Plex Mono are loaded from sluice/data/fonts. If the same family is installed on the computer
under its usual name, Qt can mix the two (a weight from one, a letter from the other), so each file Sluice carries is
renamed "Sluice ..." (tests/test-checks.sh checks that). Only the names change, never a glyph.

IBM Plex's licence reserves the name "Plex": a changed copy may not use it, so it becomes "Sluice Mono". Space Grotesk
reserves no name.

    python3 tools/rename-fonts.py SOURCE_FOLDER

SOURCE_FOLDER holds the makers' files (SpaceGrotesk-Light.woff and the rest, as published); the renamed copies are
written to sluice/data/fonts. Needs fontTools (pip install fonttools).
"""

import os
import sys

from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "sluice", "data", "fonts")

# file: the family it is called by Sluice (one family per file, so each FontLoader's name is that file)
FAMILIES = {
    "SpaceGrotesk-Light.woff": "Sluice Grotesk Light",
    "SpaceGrotesk-Regular.woff": "Sluice Grotesk",
    "SpaceGrotesk-Medium.woff": "Sluice Grotesk Medium",
    "IBMPlexMono-Regular.woff": "Sluice Mono",
    "IBMPlexMono-Medium.woff": "Sluice Mono Medium",
}


def rename(source, target, family):
    font = TTFont(source)
    names = font["name"]
    postscript = family.replace(" ", "") + "-Regular"
    # 1 family, 2 style, 3 unique id, 4 full name, 6 PostScript name, 16/17 typographic family and style
    # (dropped, so the one family above is the only one), 21/22 the same for WWS
    for record in list(names.names):
        if record.nameID in (16, 17, 21, 22):
            names.removeNames(nameID=record.nameID)
    for name_id, text in ((1, family), (2, "Regular"), (3, postscript), (4, family), (6, postscript)):
        names.setName(text, name_id, 3, 1, 0x409)
        names.setName(text, name_id, 1, 0, 0)
    font.flavor = "woff"
    font.save(target)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    for file, family in FAMILIES.items():
        rename(os.path.join(sys.argv[1], file), os.path.join(OUT, file), family)
        print(f"{file}: {family}")


if __name__ == "__main__":
    main()
