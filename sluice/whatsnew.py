# SPDX-License-Identifier: GPL-3.0-or-later
"""Release notes: what changed in each version, read from the changelog that ships inside the package.

``CHANGELOG.md`` (in the project folder) is the one place the notes are written; ``sluice/data/CHANGELOG.md`` is a
copy of it so an installed Sluice can show them (a test fails if the two differ). GitHub release pages are built
from the same file, so the window, the update check and the release page all say the same thing.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from .update_check import parse_version, version_key

BUNDLED = Path(__file__).resolve().parent / "data" / "CHANGELOG.md"
# 0.13.1: a test version's heading too ("## 0.13.1-beta.1")
SECTION = re.compile(r"^## (\d+(?:\.\d+)*(?:-[0-9A-Za-z.]+)?)\s*$", re.MULTILINE)
MAX_VERSIONS = 4  # when someone skips many versions, show at most this many of the newest
FIRST_PUBLIC = "0.7.0"  # settings from before Sluice recorded the last version it showed belong to this one


def parse(text: str) -> dict:
    """{version: notes} in the order they appear in the file (newest first). Notes keep their Markdown."""
    found = list(SECTION.finditer(text))
    notes = {}
    for index, match in enumerate(found):
        end = found[index + 1].start() if index + 1 < len(found) else len(text)
        notes[match.group(1)] = text[match.end() : end].strip()
    return notes


def load(path: Optional[Path] = None) -> dict:
    try:
        return parse((path or BUNDLED).read_text(encoding="utf-8"))
    except OSError:
        return {}


def notes_for(version: str, notes: Optional[dict] = None) -> str:
    return (load() if notes is None else notes).get(version, "")


def since(last_seen: str, current: str, notes: Optional[dict] = None) -> str:
    """Markdown with the notes of every version after ``last_seen`` up to ``current``, newest first.
    Empty if there is nothing to show (not newer, or no notes written)."""
    notes = load() if notes is None else notes
    # 0.13.1: ordered as people mean versions (0.13.1-beta.1 comes after 0.12.7 and before 0.13.1)
    wanted = [v for v in notes if version_key(v) > version_key(last_seen) and version_key(v) <= version_key(current)]
    wanted.sort(key=version_key, reverse=True)
    wanted = wanted[:MAX_VERSIONS]
    if not wanted:
        return ""
    if len(wanted) == 1:
        return notes[wanted[0]]
    return "\n\n".join(f"## {v}\n\n{notes[v]}" for v in wanted)


# --------------------------------------------------------------------- last version shown
def marker_path(config_file: Path) -> Path:
    return config_file.with_name("last_version")


def read_marker(config_file: Path) -> str:
    try:
        text = marker_path(config_file).read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    return text if parse_version(text) else ""


def write_marker(config_file: Path, version: str) -> None:
    try:
        marker_path(config_file).write_text(version + "\n", encoding="utf-8")
    except OSError:
        pass  # not being able to remember only means the notes may show once more


# 0.15.0: the one-time "What's new in 0.15" screen, for everyone coming from 0.14 or older (the changelog's full list is long; this
# is what changes for you). Help › What's new still shows the full notes of the version you have.
BIG_STEP = "0.15.0-beta.1"
HIGHLIGHTS_015 = """Sluice now talks to PipeWire itself. Your apps, devices and settings came along; a few things look different.

**Your devices have new names.** Everything Sluice makes starts with "Sluice:". Sluice: Desktop is your default output and
Sluice: Mic your default microphone, so every app goes through Sluice. In OBS, Sluice: Broadcast is your stream mix, and
each channel has its own device (Sluice: Game for OBS, Sluice: Chat for OBS). OBS scenes made with 0.14 keep working.

**Leave your apps on Default.** Sluice puts each app on its channel, gives voice apps Sluice: Mic, and gives OBS's Desktop
Audio all your channels. Settings › Set up your apps shows how each app is set up.

**Apps no longer go silent.** Chrome, Discord and others could start on a hidden device and play into nothing. Sluice now
keeps WirePlumber from remembering those devices while it runs, and puts its memory back when it quits.

**Simpler.** The Recording mix, the recording-device switches and the old warnings are gone: one check tells you if OBS
records some audio twice. The audio buffer changes at once, no restart. File, Settings and Help are at the top left.

**A click on the tray icon opens the window**, a double-click the On Air panel (your choice in Settings › General), and you
can drag the panel where you want it.

If something is wrong, File › Restore earlier settings has the copy made just before this update, and Settings › Updates
can take you back to 0.14."""


def what_to_show(config_file_existed: bool, marker: str, current: str, notes: Optional[dict] = None) -> str:
    """The Markdown to show at start-up after an update, or "" for nothing.
    A brand-new install (no settings yet) and a start on the same version show nothing."""
    if marker == current:
        return ""
    if not marker:
        if not config_file_existed:
            return ""  # first ever start: nothing has changed for this person
        marker = FIRST_PUBLIC  # settings exist but no record: they come from the first public version
    if version_key(marker) < version_key(BIG_STEP) <= version_key(current):
        return HIGHLIGHTS_015
    return since(marker, current, notes)
