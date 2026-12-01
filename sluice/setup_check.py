# SPDX-License-Identifier: GPL-3.0-or-later
"""What Sluice needs from the system, and what it can use if it is there (0.12.0).

One list, used by the Setup check in Settings, by ``sluice --diagnose`` (and so the bug report) and by install.sh. Each part says
what it is for, whether Sluice needs it, whether it is here (and why not), and the command that installs it on this distribution.
Nothing here installs anything: the person runs the command (Settings has a Copy button for it).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from typing import Callable, Optional

from . import distro


@dataclass(frozen=True)
class Part:
    key: str
    name: str
    purpose: str  # what it is for, in a line
    required: bool
    needs: tuple = ()  # distro.PACKAGES keys for the install command
    check: Callable = None  # () -> (ok, reason); ok is None when it cannot be told from here (the reason says when it can)
    applies: Callable = None  # () -> bool: False when this desktop has no use for it (KDE parts elsewhere)
    command: Callable = None  # (result) -> str: a fix other than installing packages


@dataclass
class Result:
    part: Part
    ok: Optional[bool]
    reason: str
    command: str = ""
    applies: bool = True
    extra: dict = field(default_factory=dict)

    @property
    def missing(self) -> bool:
        return self.applies and self.ok is False


# ----------------------------------------------------------------------------- the checks
_PROBE: dict = {}


def _probe() -> dict:
    """0.15.0: one look at PipeWire through Sluice's engine, shared by the engine, PipeWire and WirePlumber checks."""
    if _PROBE.get("at", 0.0) and time.monotonic() - _PROBE["at"] < 2.0:
        return _PROBE
    _PROBE.clear()
    _PROBE["at"] = time.monotonic()
    try:
        import sluice_dsp

        if not (hasattr(sluice_dsp, "PwEngine") and hasattr(sluice_dsp, "PwControl")):
            raise ImportError("this engine is from an older Sluice (it has no PipeWire connection)")
    except Exception as exc:
        _PROBE["engine"] = f"{type(exc).__name__}: {exc}" if not isinstance(exc, ImportError) else str(exc) or "not installed"
        return _PROBE
    _PROBE["engine"] = ""
    try:
        control = sluice_dsp.PwControl("Sluice check")
    except Exception as exc:
        _PROBE["pipewire"] = str(exc)
        return _PROBE
    try:
        _PROBE["pipewire"] = ""
        _PROBE["wireplumber"] = control.has_metadata("default")
        settings = {k: v for _s, k, _t, v in control.metadata("settings")}
        _PROBE["rate"] = settings.get("clock.rate", "")
    finally:
        control.close()
    return _PROBE


def _engine() -> tuple:
    problem = _probe().get("engine", "")
    if not problem:
        from . import spectral

        return True, f"engine {spectral.RUST_VERSION or 'installed'}"
    if "not installed" in problem or "No module" in problem:
        return False, "not installed. It comes with Sluice: the command below puts it in"
    return False, problem


def _engine_command(result: Result) -> str:
    """The ready-built engine when this Sluice carries one for this computer; else build it (Rust, clang and PipeWire's
    development files first)."""
    import sys

    from . import engine_install

    put_in = f"{sys.executable} -m sluice.engine_install --force"
    if engine_install.bundled_wheel() is not None or shutil.which("cargo"):
        return put_in
    return distro.install_hint(["rust", "clang", "pwdev"]) + " && " + put_in


def _pulseaudio_only() -> bool:
    """A computer still on plain PulseAudio (Sluice 0.15 needs PipeWire)."""
    if not shutil.which("pactl"):
        return False
    try:
        out = subprocess.run(["pactl", "info"], capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    line = next((ln.lower() for ln in out.splitlines() if ln.startswith("Server Name:")), "")
    return "pulseaudio" in line and "pipewire" not in line


def _pipewire() -> tuple:
    probe = _probe()
    if probe.get("engine"):
        return None, "checked once Sluice's engine is installed"
    problem = probe.get("pipewire", "")
    if not problem:
        return True, "running" + (f", {probe['rate']} Hz" if probe.get("rate") else "")
    if _pulseaudio_only():
        return False, "this computer uses PulseAudio. Sluice 0.15 works inside PipeWire, which replaces it"
    return False, f"not running or not installed ({problem})"


def _pipewire_command(result: Result) -> str:
    install = distro.install_hint(["pipewire", "pulse", "session"])
    start = "systemctl --user enable --now pipewire pipewire-pulse wireplumber"
    return f"{install} && {start}" if install.startswith("sudo") else start


def _wireplumber() -> tuple:
    probe = _probe()
    if probe.get("engine") or probe.get("pipewire"):
        return None, "checked once PipeWire is running"
    if probe.get("wireplumber"):
        return True, "running"
    return False, "not running: it is what connects apps to devices in PipeWire"


def _wireplumber_command(result: Result) -> str:
    install = distro.install_hint(["session"])
    start = "systemctl --user enable --now wireplumber"
    return f"{install} && {start}" if install.startswith("sudo") else start


def _kde() -> bool:
    from .desktop_place import kde

    return kde()


def _kde_wayland() -> bool:
    from .desktop_place import kde_wayland

    platform = ""
    try:
        from PySide6.QtGui import QGuiApplication

        if QGuiApplication.instance() is not None:
            platform = QGuiApplication.platformName() or ""
    except Exception:  # no Qt here (sluice --diagnose): the environment decides, as in desktop_place
        pass
    return kde_wayland(platform=platform)


def _layer_shell() -> tuple:
    from .desktop_place import layer_shell

    shell = layer_shell()
    return (True, "the desktop widgets place themselves and stay on top") if shell.available else (False, shell.reason)


def _kconfig() -> tuple:
    found = shutil.which("kwriteconfig6") or shutil.which("kwriteconfig5")
    return (True, f"{os.path.basename(found)} is installed") if found else (False, "not found")


def _cryptography() -> tuple:
    from . import signing

    if signing.available():
        return True, "installed"
    return False, "not installed: updates cannot be checked, so none is installed"


def _pip() -> str:
    return f"{sys.executable} -m pip"


def _tray() -> tuple:
    try:
        from PySide6.QtWidgets import QApplication, QSystemTrayIcon

        if QApplication.instance() is None:
            return None, "checked while Sluice is running"
        if QSystemTrayIcon.isSystemTrayAvailable():
            return True, "the desktop shows tray icons"
        return False, "this desktop shows no tray icons"
    except Exception as exc:
        return None, f"could not be checked ({type(exc).__name__})"


def _tray_command(result: Result) -> str:
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").upper()
    if "GNOME" not in desktop:
        return ""
    install = distro.install_hint(["tray"])
    return f"{install} && gnome-extensions enable appindicatorsupport@rgcjonas.gmail.com" if install.startswith("sudo") else ""


PARTS = (
    Part(
        "engine",
        "Sluice's audio engine",
        "Carries the sound through Sluice's channels and mixes, and creates Sluice's devices.",
        True,
        (),
        _engine,
        None,
        _engine_command,
    ),
    Part(
        "pipewire",
        "PipeWire",
        "The sound system Sluice works inside.",
        True,
        ("pipewire", "pulse", "session"),
        _pipewire,
        None,
        _pipewire_command,
    ),
    Part(
        "wireplumber",
        "WirePlumber",
        "PipeWire's helper that connects apps to devices.",
        True,
        ("session",),
        _wireplumber,
        None,
        _wireplumber_command,
    ),
    Part(
        "layershell",
        "KDE layer-shell (LayerShellQt)",
        "Lets the On Air panel and the desktop widgets place themselves and stay on top on Plasma (Wayland).",
        False,
        ("layershell",),
        _layer_shell,
        _kde_wayland,
    ),
    Part(
        "kconfig",
        "KDE kwriteconfig6 (KConfig)",
        "Adds the KWin rule that keeps the widgets on top when layer-shell is missing.",
        False,
        ("kconfig",),
        _kconfig,
        _kde,
    ),
    Part(
        "cryptography",
        "cryptography",
        "Checks the signature on a new version before it is installed. Without it Sluice installs no updates.",
        False,
        (),
        _cryptography,
        None,
        lambda result: f"{_pip()} install cryptography",
    ),
    Part(
        "tray",
        "System tray",
        "Keeps Sluice running in the tray when its window is closed.",
        False,
        ("tray",),
        _tray,
        None,
        _tray_command,
    ),
)

BY_KEY = {part.key: part for part in PARTS}


def check(part: Part) -> Result:
    try:
        applies = part.applies() if part.applies is not None else True
    except Exception:  # when unsure, check it anyway: the check itself then says what went wrong
        applies = True
    if not applies:
        return Result(part, None, "not used on this desktop", applies=False)
    try:
        ok, reason = part.check()
    except Exception as exc:
        ok, reason = False, f"{type(exc).__name__}: {exc}"
    result = Result(part, ok, reason)
    if ok is False:
        try:
            command = part.command(result) if part.command is not None else ""
        except Exception:  # no special command: the package command below is offered instead
            command = ""
        if not command and part.needs and distro.family() is not None:
            command = distro.install_hint(list(part.needs))
        result.command = command
    return result


def check_all(keys: Optional[list] = None) -> list:
    return [check(part) for part in PARTS if keys is None or part.key in keys]


def summary(results: list) -> tuple:
    """(required parts missing, optional parts missing)"""
    return ([r for r in results if r.missing and r.part.required], [r for r in results if r.missing and not r.part.required])


def lines(results: list) -> list:
    """One text line per part, for --diagnose and the bug report."""
    out = []
    for r in results:
        mark = "OK  " if r.ok else ("--  " if not r.applies or r.ok is None else ("FAIL" if r.part.required else "MISS"))
        kind = "needed" if r.part.required else "optional"
        text = f"{mark} {r.part.name} ({kind}): {r.reason}"
        if r.missing and r.command:
            text += f". To install: {r.command}"
        out.append(text)
    return out


def main(argv: Optional[list] = None) -> int:
    """``python3 -m sluice.setup_check [optional|all]``: print the parts missing here (install.sh prints the optional ones)."""
    args = list(sys.argv[1:] if argv is None else argv)
    results = check_all()
    if args[:1] == ["optional"]:
        for r in summary(results)[1]:
            print(f"  - {r.part.name}: {r.part.purpose}" + (f"\n      {r.command}" if r.command else ""))
        return 0
    print("\n".join(lines(results)))
    return 1 if summary(results)[0] else 0


if __name__ == "__main__":
    raise SystemExit(main())
