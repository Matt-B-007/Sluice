# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.6: OBS's sources come back after Sluice starts again.

When Sluice quits or restarts, its devices (Sluice: Broadcast, Sluice: Game for OBS...) go away and come back as new devices.
A recording app that stays open, such as OBS, does not always reconnect to them: a beta report had OBS's Game and Chat sources
stay silent (or move onto the default microphone) until the device was picked again in OBS.

So Sluice writes down, as it quits, which of its devices each recording app was recording (``remember``), and after it starts
again puts each one back (``plan``). A recording that still is not back a little later is reported (``lost``), with a
Reconnect button in "needs a look"."""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Iterable, Optional

log = logging.getLogger(__name__)

MAX_AGE = 1800.0  # what was written down is used for 30 minutes (a restart, or quitting and starting again)
RESTORE_SECONDS = 20.0  # after starting, Sluice puts recordings back for this long
LOST_AFTER = 8.0  # a recording still not back this long after Sluice started is reported


def remember(recordings: Iterable, ours: set, path: Optional[Path]) -> int:
    """Write down which of Sluice's devices (``ours``: node names) each recording records. Returns how many."""
    if path is None:
        return 0
    entries = [
        {"index": r.index, "app": r.app, "key": r.key, "node": r.source} for r in recordings if r.source and r.source in ours
    ]
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"saved": time.time(), "captures": entries}), encoding="utf-8")
    except OSError as exc:
        log.debug("could not write down the recordings: %s", exc)
        return 0
    return len(entries)


def recall(path: Optional[Path], now: Optional[float] = None) -> list:
    """What was written down, if it is recent; [] otherwise (and the file is used only once)."""
    if path is None or not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    try:
        path.unlink()
    except OSError:
        pass
    saved = float(data.get("saved", 0) or 0)
    if (now if now is not None else time.time()) - saved > MAX_AGE:
        return []
    out = []
    for entry in data.get("captures", []) or []:
        if isinstance(entry, dict) and entry.get("node") and isinstance(entry.get("index"), int):
            out.append(entry)
    return out


def _same(rec, entry: dict) -> bool:
    return rec.index == entry["index"] and (rec.key == entry.get("key") or rec.app == entry.get("app"))


def plan(remembered: list, recordings: Iterable, existing: set) -> list:
    """[(index, node)]: the recordings to put back: the same recording (same id and app) still open, recording something else
    (or nothing) now, and the device it recorded is there again."""
    recordings = list(recordings)
    moves = []
    for entry in remembered:
        node = entry["node"]
        if node not in existing:
            continue
        mine = [r for r in recordings if _same(r, entry)]
        if not mine or any(r.source == node for r in mine):
            continue
        moves.append((entry["index"], node))
    return moves


def lost(remembered: list, recordings: Iterable) -> dict:
    """{index: (app, node it should record, what it records now)} for the ones still not back."""
    recordings = list(recordings)
    out = {}
    for entry in remembered:
        mine = [r for r in recordings if _same(r, entry)]
        if mine and not any(r.source == entry["node"] for r in mine):
            now_on = ", ".join(sorted({r.source for r in mine if r.source}))
            out[entry["index"]] = (entry.get("app", ""), entry["node"], now_on)
    return out
