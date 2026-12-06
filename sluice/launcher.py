# SPDX-License-Identifier: GPL-3.0-or-later
"""Put Sluice in the desktop's applications menu (and take it out again).

This writes two small files into the user's own folders (nothing needs root and nothing outside the user's home
is touched): a launcher in ``~/.local/share/applications`` and the icon in ``~/.local/share/icons``.
The launcher starts the same Python that is running now, so it keeps working from a virtual environment.
"""

from __future__ import annotations

import logging
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

log = logging.getLogger("sluice.launcher")

APP_ID = "sluice"


def data_home() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))


def launcher_path() -> Path:
    return data_home() / "applications" / f"{APP_ID}.desktop"


PNG_SIZES = (16, 24, 32, 48, 64, 128, 256, 512)


def icon_path() -> Path:
    return data_home() / "icons" / "hicolor" / "scalable" / "apps" / f"{APP_ID}.svg"


def png_icon_paths() -> list:
    """Every size of the PNG icon, as installed. Some desktops and older launchers ignore SVG icons."""
    return [data_home() / "icons" / "hicolor" / f"{s}x{s}" / "apps" / f"{APP_ID}.png" for s in PNG_SIZES]


def bundled_icon() -> Path:
    """The launcher icon: the taskbar, the window's corner and the applications menu (0.15.0-beta.4: the symbol on a transparent
    background; it was the House Standard's rounded dark square)."""
    return Path(__file__).with_name("data") / "sluice-launcher.svg"


def bundled_logo() -> Path:
    """The plain logo on a transparent background: the tray draws from it."""
    return Path(__file__).with_name("data") / "sluice.svg"


def bundled_png(size: int) -> Path:
    return Path(__file__).with_name("data") / "png" / f"sluice-{size}.png"


def _quote(arg: str) -> str:
    """One argument of a desktop-file ``Exec`` line (spaces, quotes and the characters the format reserves)."""
    if arg and all(c.isalnum() or c in "-_./+:=@%," for c in arg):
        return arg
    escaped = arg.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("`", "\\`").replace("%", "%%")
    return f'"{escaped}"'


def sluice_home() -> Path:
    """Sluice's own folder in your data folder: the program (0.12.0) and the menu's launcher script."""
    return data_home() / "sluice"


def program_dir() -> Path:
    """Where install.sh puts the program (0.12.0), so nothing is left in the folder you downloaded."""
    return sluice_home() / "program"


def bin_home() -> Path:
    return Path(os.environ.get("XDG_BIN_HOME") or (Path.home() / ".local" / "bin"))


def command_path() -> Path:
    """The ``sluice`` command install.sh writes (0.12.0)."""
    return bin_home() / "sluice"


COMMAND_MARK = "# Written by Sluice's install.sh"


def is_our_command(path: Optional[Path] = None) -> bool:
    """True when the ``sluice`` command there is the one install.sh wrote (another program's is never touched)."""
    try:
        return COMMAND_MARK in (path or command_path()).read_text(encoding="utf-8", errors="replace")[:400]
    except OSError:
        return False


def script_path() -> Path:
    return sluice_home() / "sluice-launch"


def script_text(python: Optional[str] = None) -> str:
    """A tiny shell script the menu entry runs. A launcher has no terminal, so when Sluice cannot start (a missing
    library, a second copy already running) the reason would vanish; this keeps it in launcher.log."""
    return (
        "#!/bin/sh\n"
        "# Written by 'sluice --install-desktop'. Errors from starting Sluice from the menu end up in launcher.log.\n"
        'dir="${XDG_STATE_HOME:-$HOME/.local/state}/sluice"\n'
        'mkdir -p "$dir"\n'
        'log="$dir/launcher.log"\n'
        "# Start from a neutral folder: from the home folder, a project folder named 'sluice' there would be taken for\n"
        "# the Sluice package itself and hide the installed one.\n"
        'cd "$dir" || cd /\n'
        'if [ -f "$log" ] && [ "$(wc -c < "$log")" -gt 200000 ]; then : > "$log"; fi\n'
        'echo "--- $(date) starting ($*)" >> "$log"\n'
        "# At login PipeWire may still be starting: wait for it (up to 30 s) instead of falling back to demo mode.\n"
        'if [ "$1" = "--startup" ]; then\n'
        "    shift\n"
        "    for i in $(seq 1 30); do pactl info >/dev/null 2>&1 && break; sleep 1; done\n"
        "fi\n"
        f'{shlex.quote(python or sys.executable)} -m sluice "$@" >> "$log" 2>&1\n'
        "code=$?\n"
        'if [ "$code" -ne 0 ]; then\n'
        '    echo "sluice exited with code $code" >> "$log"\n'
        '    command -v notify-send >/dev/null 2>&1 && notify-send -i sluice "Sluice could not start" "Details: $log"\n'
        "fi\n"
        "exit $code\n"
    )


def config_home() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))


def autostart_path() -> Path:
    return config_home() / "autostart" / f"{APP_ID}.desktop"


AUTOSTART_MODES = ("off", "window", "minimized")


def autostart_text(minimized: bool, python: Optional[str] = None, script: Optional[Path] = None) -> str:
    args = " --startup --minimized" if minimized else " --startup"
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Sluice\n"
        "Comment=Starts the Sluice audio mixer when you log in\n"
        f"Exec={_quote(str(script or script_path()))}{args}\n"
        f"Icon={APP_ID}\n"
        "Terminal=false\n"
        "X-GNOME-Autostart-enabled=true\n"
        "X-GNOME-Autostart-Delay=3\n"
    )


def autostart_state() -> str:
    """'off', 'window' or 'minimized': what logging in does now."""
    try:
        text = autostart_path().read_text(encoding="utf-8")
    except OSError:
        return "off"
    return "minimized" if "--minimized" in text else "window"


def set_autostart(mode: str, python: Optional[str] = None) -> None:
    """Start Sluice at login ('window' or 'minimized'), or stop doing so ('off'). Needs the launcher script, which it writes."""
    if mode not in AUTOSTART_MODES:
        raise ValueError(f"mode must be one of {AUTOSTART_MODES}")
    path = autostart_path()
    if mode == "off":
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        return
    script = script_path()
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(script_text(python), encoding="utf-8")
    script.chmod(0o755)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(autostart_text(mode == "minimized", python, script), encoding="utf-8")


def launcher_text(python: Optional[str] = None, script: Optional[Path] = None) -> str:
    exec_line = _quote(str(script)) if script else f"{_quote(python or sys.executable)} -m sluice"
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Sluice\n"
        "GenericName=Audio Mixer\n"
        "Comment=Virtual audio mixer for PipeWire: channels, a Listen mix, a Broadcast mix and voice effects\n"
        f"Exec={exec_line}\n"
        f"Icon={APP_ID}\n"
        "Terminal=false\n"
        "Categories=AudioVideo;Audio;Mixer;\n"
        "Keywords=audio;mixer;pipewire;stream;obs;microphone;effects;\n"
        f"StartupWMClass={APP_ID}\n"
        # 0.15.0-beta.10: actions the desktop can run from anywhere. KDE lists them under System Settings › Shortcuts ›
        # Sluice, with these keys to start with (Meta, not Ctrl: taken system-wide, Ctrl+M would stop working in every
        # other program). They talk to the Sluice that is running.
        "Actions=OnAir;MuteMic;\n"
        "\n"
        "[Desktop Action OnAir]\n"
        "Name=On Air panel\n"
        f"Exec={exec_line} --on-air\n"
        f"X-KDE-Shortcuts={GLOBAL_KEYS['OnAir']}\n"
        "\n"
        "[Desktop Action MuteMic]\n"
        "Name=Mute my microphone\n"
        f"Exec={exec_line} --mute-mic\n"
        f"X-KDE-Shortcuts={GLOBAL_KEYS['MuteMic']}\n"
    )


GLOBAL_KEYS = {"OnAir": "Meta+Shift+O", "MuteMic": "Meta+Shift+M"}


def has_actions() -> Optional[bool]:
    """Does the installed applications-menu entry have the actions? None when there is no entry."""
    try:
        text = launcher_path().read_text(encoding="utf-8")
    except OSError:
        return None
    return "[Desktop Action OnAir]" in text


def refresh_if_old() -> bool:
    """Write the applications-menu entry again when it is there and is from before 0.15.0-beta.10 (no actions). True when
    it was written. An entry is never made here: only one the person installed is brought up to date."""
    if has_actions() is not False:
        return False
    install()
    return True


def install(python: Optional[str] = None) -> Path:
    """Write the launcher and the icon. Returns the launcher's path. Raises OSError if it cannot."""
    icon = icon_path()
    icon.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(bundled_icon(), icon)
    for size, target in zip(PNG_SIZES, png_icon_paths()):
        if bundled_png(size).is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(bundled_png(size), target)
    script = script_path()
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(script_text(python), encoding="utf-8")
    script.chmod(0o755)
    launcher = launcher_path()
    launcher.parent.mkdir(parents=True, exist_ok=True)
    launcher.write_text(launcher_text(python, script), encoding="utf-8")
    launcher.chmod(0o755)
    _refresh_menu_cache(launcher.parent)
    _refresh_icon_caches()
    return launcher


def _icon_pairs() -> list:
    """(the icon Sluice ships, where the launcher's copy of it lives) for every size."""
    pairs = [(bundled_icon(), icon_path())]
    pairs += [(bundled_png(size), target) for size, target in zip(PNG_SIZES, png_icon_paths())]
    return pairs


def refresh_icons() -> bool:
    """0.13.1-beta.2: the taskbar and the applications menu show the icon copied into the icon folder when the launcher was
    installed; an update never copied it again, so a new logo did not show there. At start, when the launcher is installed and
    a copy differs from the icon Sluice ships, copy the new ones and tell the desktop to look again. Returns whether it did.
    (Plasma can keep showing a cached icon until the next login.)"""
    if not is_installed():
        return False
    stale = []
    for source, target in _icon_pairs():
        try:
            if source.is_file() and (not target.is_file() or source.read_bytes() != target.read_bytes()):
                stale.append((source, target))
        except OSError:
            continue
    if not stale:
        return False
    for source, target in stale:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        except OSError as exc:
            log.info("could not update the icon %s: %s", target, exc)
    _refresh_icon_caches()
    log.info("updated the launcher's icon (%d files)", len(stale))
    return True


def _refresh_icon_caches() -> None:
    for command in (
        ["gtk-update-icon-cache", "-q", "-t", str(data_home() / "icons" / "hicolor")],
        ["kbuildsycoca6", "--noincremental"],  # KDE Plasma's menu and icon cache
    ):
        tool = shutil.which(command[0])
        if tool:
            try:
                subprocess.run([tool, *command[1:]], capture_output=True, timeout=20)
            except (OSError, subprocess.SubprocessError):
                pass


def uninstall() -> bool:
    """Remove the launcher and the icon. Returns True if anything was removed."""
    removed = False
    for path in (launcher_path(), autostart_path(), script_path(), icon_path(), *png_icon_paths()):
        try:
            path.unlink()
            removed = True
        except FileNotFoundError:
            pass
    _refresh_menu_cache(launcher_path().parent)
    return removed


def is_installed() -> bool:
    return launcher_path().is_file()


def system_entry() -> Optional[Path]:
    """0.15.0-beta.12: the applications-menu entry a system package installed (the Arch package's), or None."""
    dirs = os.environ.get("XDG_DATA_DIRS", "") or "/usr/local/share:/usr/share"
    for folder in dirs.split(":"):
        if folder:
            entry = Path(folder) / "applications" / f"{APP_ID}.desktop"
            if entry.is_file():
                return entry
    return None


def launcher_problem() -> Optional[str]:
    """None if there is no launcher or it looks fine; otherwise what is wrong with it (it points at a Python that is gone)."""
    if not launcher_path().is_file():
        return None
    try:
        text = script_path().read_text(encoding="utf-8")
    except OSError:
        return "the launcher's start script is missing; run: sluice --install-desktop"
    for line in text.splitlines():
        if " -m sluice " in line and not line.startswith(("#", "echo")):
            parts = shlex.split(line)
            if parts and not os.access(parts[0], os.X_OK):
                return f"the launcher points at {parts[0]}, which no longer exists; run: sluice --install-desktop"
    return None


def _refresh_menu_cache(applications: Path) -> None:
    """Ask the desktop to notice the change right away. Optional: failing to do so is harmless."""
    tool = shutil.which("update-desktop-database")
    if tool and applications.is_dir():
        try:
            subprocess.run([tool, str(applications)], capture_output=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            pass
