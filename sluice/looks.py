# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.9: the looks. Console is the cut-corner look Sluice has had since 0.14.0; Clean is a quieter one (rounded panels,
sentence case, round mute toggles) that can also be glass: a strength from 0 (solid panels, no background) to 1 (the clearest
glass over a background Sluice draws itself). Nothing here needs Qt, so the model and the tests can use it."""

from __future__ import annotations

CONSOLE = "console"
CLEAN = "clean"
LOOKS = (CONSOLE, CLEAN)
LOOK_NAMES = {CONSOLE: "Console", CLEAN: "Clean"}
DEFAULT_LOOK = CONSOLE  # (an existing setup keeps the look it has)

DEFAULT_GLASS = 0.0
WELCOME_GLASS = 0.6  # the welcome screen's "Glass" choice: Clean with this much glass

# The backgrounds under the glass. Deep, quiet tones: no orange, red or green and no bright blue (those colours mean something
# in Sluice), in big slow fields, so every card sits on about the same shade.
# name: (shown name, top, middle, bottom, ((x, y, radius, colour), ...)) with x, y and radius as parts of the window.
WALLPAPERS = {
    "aurora": (
        "Aurora",
        "#0d1620",
        "#111827",
        "#0f1320",
        ((0.12, 0.20, 0.80, "#173a40"), (0.85, 0.80, 0.85, "#2a2148"), (0.60, 0.10, 0.60, "#1c2f45")),
    ),
    "midnight": (
        "Midnight",
        "#0e1424",
        "#121a30",
        "#0c1220",
        ((0.18, 0.25, 0.75, "#1f2d55"), (0.80, 0.75, 0.80, "#1a2546"), (0.55, 0.05, 0.55, "#24305a")),
    ),
    "graphite": (
        "Graphite",
        "#16151a",
        "#1b1a1f",
        "#141317",
        ((0.15, 0.20, 0.80, "#2a2830"), (0.85, 0.80, 0.85, "#26242b"), (0.55, 0.50, 0.60, "#221f26")),
    ),
}
PICTURE = "picture"  # your own picture (darkened and softened)
WALLPAPER_KEYS = tuple(WALLPAPERS) + (PICTURE,)
WALLPAPER_NAMES = {**{key: value[0] for key, value in WALLPAPERS.items()}, PICTURE: "My own picture"}
DEFAULT_WALLPAPER = "aurora"

# The drawing kit's colours in each look (ui_hud's names). Listen is blue, Broadcast orange, a mute that leaves the stream red
# and "fine" green in both.
PALETTES = {
    CONSOLE: {
        "BG": "#07090c",
        "PANEL": "#0b0e13",
        "DEEP": "#080a0e",
        "EDGE": "#26303d",
        "EDGE_HI": "#3a4a5e",
        "TEXT": "#eef2f7",
        "TEXT2": "#c9d2dd",
        "DIM": "#8b97a6",
        "FAINT": "#5d6878",
        "SEG_OFF": "#1a2029",
        "LISTEN": "#5aa2f5",
        "LISTEN_TEXT": "#8cbcf7",
        "CAST": "#ff9f43",
        "CAST_TEXT": "#ffb877",
        "MUTE": "#ff5d5d",
        "MUTE_TEXT": "#ff8a8a",
        "LIVE": "#3ddc84",
        "LIVE_TEXT": "#7ef0ad",
        "WARN": "#f2b84b",
        "RECORD": "#5eead4",
        "RECORD_TEXT": "#99f6e4",
    },
    CLEAN: {  # (#AARRGGBB where a surface is see-through: a little white over whatever is behind it)
        "BG": "#16181d",
        "PANEL": "#1affffff",
        "DEEP": "#2e000000",
        "EDGE": "#2effffff",
        "EDGE_HI": "#47ffffff",
        "TEXT": "#ffffff",
        "TEXT2": "#e2e2ea",
        "DIM": "#ababb6",
        "FAINT": "#82828e",
        "SEG_OFF": "#24ffffff",
        "LISTEN": "#0a84ff",
        "LISTEN_TEXT": "#6cb4ff",
        "CAST": "#ff9f0a",
        "CAST_TEXT": "#ffc46b",
        "MUTE": "#ff453a",
        "MUTE_TEXT": "#ff8f87",
        "LIVE": "#30d158",
        "LIVE_TEXT": "#7fe69b",
        "WARN": "#ffd60a",
        "RECORD": "#64d2ff",
        "RECORD_TEXT": "#a6e5ff",
    },
}
# Clean's solid colours (what the glass is at strength 0, and every dialog and menu)
CLEAN_FLOOR = "#16181d"
CLEAN_PANEL = "#1e2128"
CLEAN_WELL = "#191b21"
CLEAN_EDGE = "#2b2f38"
CLEAN_EDGE_HI = "#3b404b"

_state = {"look": DEFAULT_LOOK, "glass": DEFAULT_GLASS, "wallpaper": DEFAULT_WALLPAPER, "picture": "", "stamp": 0}


def valid_look(value) -> str:
    return value if value in LOOKS else DEFAULT_LOOK


def valid_glass(value) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return DEFAULT_GLASS
    if number != number:  # (not a number)
        return DEFAULT_GLASS
    return max(0.0, min(1.0, number))


def valid_wallpaper(value) -> str:
    return value if value in WALLPAPER_KEYS else DEFAULT_WALLPAPER


def set_look(look=None, glass=None, wallpaper=None, picture=None) -> None:
    """Change what is given; the rest stays. Every change moves ``stamp()`` on, so a cached drawing knows it is old."""
    before = dict(_state)
    if look is not None:
        _state["look"] = valid_look(look)
    if glass is not None:
        _state["glass"] = valid_glass(glass)
    if wallpaper is not None:
        _state["wallpaper"] = valid_wallpaper(wallpaper)
    if picture is not None:
        _state["picture"] = str(picture)
    if any(_state[key] != before[key] for key in ("look", "glass", "wallpaper", "picture")):
        _state["stamp"] += 1


def look() -> str:
    return _state["look"]


def clean() -> bool:
    return _state["look"] == CLEAN


def glass() -> float:
    """How much glass, 0 to 1 (always 0 in the Console look)."""
    return _state["glass"] if clean() else 0.0


def wallpaper() -> str:
    return _state["wallpaper"]


def picture() -> str:
    return _state["picture"]


def stamp() -> int:
    return _state["stamp"]


def palette(name=None) -> dict:
    return PALETTES[valid_look(name if name is not None else look())]


def wallpaper_opacity(strength=None) -> float:
    """How strongly the background shows: nothing at 0, all of it from about 60% up."""
    value = glass() if strength is None else valid_glass(strength)
    return min(1.0, value * 1.6)


def tint_alpha(strength=None) -> int:
    """The dark tint over the frost under a panel (0 to 255): strong at a low strength, so everything stays easy to read, and
    never under 70 (white text on the brightest background still reads at 4.5:1 or better)."""
    value = glass() if strength is None else valid_glass(strength)
    return int(round(235 - 165 * value))


_KEEP = {"OBS", "FX", "EQ", "HPF", "GR", "USB", "XLR", "AUX", "PC", "CPU", "OK", "DSP", "VLC", "HDMI", "LED", "UI", "ID"}
_UNITS = {"DB": "dB", "KHZ": "kHz", "HZ": "Hz", "MS": "ms"}


def sentence(text):
    """Words written in capitals, as a sentence ("LIVE ON STREAM" becomes "Live on stream"); short names such as OBS and FX,
    units (dB, kHz, ms) and anything not all in capitals are left as they are."""
    import re

    if not isinstance(text, str) or not any(c.isalpha() for c in text) or text != text.upper():
        return text
    out, first, after_number = [], True, False
    for word in re.split(r"([^\w'\u2019]+)", text):
        if not word:
            continue
        if not word[0].isalpha():
            out.append(word)
            after_number = after_number or any(ch.isdigit() for ch in word)
            continue
        if word in _UNITS:
            out.append(_UNITS[word])
        elif word in _KEEP or (len(word) <= 3 and any(ch.isdigit() for ch in word)) or (len(word) == 1 and word != "A"):
            out.append(word)
        else:  # (the first word has a capital, unless a number comes before it: "10 min ago")
            out.append(word.capitalize() if first and not after_number else word.lower())
        first = False
    return "".join(out).replace("// ", "")
