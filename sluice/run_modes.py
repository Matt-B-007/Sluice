# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.6: Settings › General's one question, "How should Sluice run?", in place of four separate ones (when I log in,
when I close the window, when I minimize it, what the tray icon opens). Each answer sets those four; settings that match none
of them show as Custom, with the four groups as before."""

from __future__ import annotations

from typing import Optional

ALWAYS, TASKBAR, OPEN, CUSTOM = "always", "taskbar", "open", "custom"
ORDER = (ALWAYS, TASKBAR, OPEN, CUSTOM)

# key: (start at login, closing the window, minimizing hides in the tray, a click on the tray icon opens)
PRESETS = {
    ALWAYS: ("minimized", "tray", True, "window"),
    TASKBAR: ("minimized", "minimize", False, None),
    OPEN: ("off", "quit", False, None),
}

NAMES = {
    ALWAYS: "Always ready (recommended for streaming)",
    TASKBAR: "Ready, in the taskbar",
    OPEN: "Only when I open it",
    CUSTOM: "Custom",
}

HINTS = {
    ALWAYS: "Starts when you log in, hidden in the tray. Closing or minimizing the window keeps it running in the tray.",
    TASKBAR: "Starts when you log in, minimized to the taskbar. Closing the window keeps it running there.",
    OPEN: "Doesn't start by itself. Closing the window quits Sluice, like any app.",
    CUSTOM: "Choose each part yourself.",
}

WHAT_HAPPENS = {
    ALWAYS: "Sluice starts when you log in and waits in the tray. Closing the window keeps it running. To stop it, right-click "
    "the tray icon › Quit.",
    TASKBAR: "Sluice starts when you log in and waits in the taskbar. Closing the window keeps it running. To stop it, use "
    "File › Quit (Ctrl+Q).",
    OPEN: "Sluice runs only while its window is open. Your channels and your stream mix stop when you close it.",
    CUSTOM: "",
}


def detect(autostart: str, close: str, minimize_to_tray: bool, tray_click: str) -> str:
    """Which answer the current settings are, or CUSTOM."""
    for key, (start, closing, tray_min, click) in PRESETS.items():
        if (
            autostart == start
            and close == closing
            and bool(minimize_to_tray) == tray_min
            and (click is None or click == tray_click)
        ):
            return key
    return CUSTOM


def suggested(tray_available: bool) -> str:
    """The answer to pick for someone new: Always ready, or Ready in the taskbar on a desktop with no tray."""
    return ALWAYS if tray_available else TASKBAR


def preset(key: str) -> Optional[tuple]:
    return PRESETS.get(key)
