# SPDX-License-Identifier: GPL-3.0-or-later
"""``sluice --diagnose``: check every moving part and say what is missing."""

from __future__ import annotations

import sys


def inputs_left_unused(cards) -> list:
    """[(card name, active profile, better profile)] for cards that only play sound although a profile that also
    records is available. Pure function over pulsectl-like objects, so it can be tested without a sound server."""
    found = []
    for card in cards:
        active = getattr(card, "profile_active", None)
        if active is None or active.name == "off" or active.n_sources > 0:
            continue
        better = [
            p
            for p in card.profile_list
            if p.n_sources > 0 and p.n_sinks >= active.n_sinks and getattr(p, "available", 1) != 0 and p.name != "off"
        ]
        if better:
            best = max(better, key=lambda p: (p.n_sinks, p.priority))
            found.append((card.name, active.name, best.name))
    return found


def cards_from_json(text: str) -> list:
    """0.15.0: the sound cards from ``pactl -f json list cards``, shaped as ``inputs_left_unused`` reads them."""
    import json
    from types import SimpleNamespace as NS

    try:
        data = json.loads(text)
    except ValueError:
        return []
    cards = []
    for card in data if isinstance(data, list) else []:
        profiles = []
        for name, p in (card.get("profiles") or {}).items():
            profiles.append(
                NS(
                    name=name,
                    n_sinks=int(p.get("sinks", 0)),
                    n_sources=int(p.get("sources", 0)),
                    priority=int(p.get("priority", 0)),
                    available=1 if p.get("available", True) else 0,
                )
            )
        active = next((p for p in profiles if p.name == card.get("active_profile")), None)
        cards.append(NS(name=card.get("name", ""), profile_active=active, profile_list=profiles))
    return cards


def _cards() -> tuple:
    import shutil
    import subprocess

    if not shutil.which("pactl"):
        return True, "not checked (pactl is not installed)"
    try:
        out = subprocess.run(["pactl", "-f", "json", "list", "cards"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        return True, f"not checked ({type(exc).__name__})"
    found = inputs_left_unused(cards_from_json(out))
    if not found:
        return True, "no sound card has an unused input"
    lines = [
        f"{name} is set to '{active}', which has no microphone input, but '{best}' is available. "
        f"To turn the input on: pactl set-card-profile {name} {best}   (undo: pactl set-card-profile {name} {active})"
        for name, active, best in found
    ]
    return True, "\n     ".join(lines)


def _engine() -> tuple:
    from . import dsp, room, spectral

    parts = {"reducers": spectral.BACKEND, "mixing": dsp.MIX_BACKEND, "room measuring": room.ROOM_BACKEND}
    try:
        from .effects import native_backend

        parts["effects"] = native_backend()
    except Exception as exc:
        parts["effects"] = f"unknown ({type(exc).__name__}: {exc})"  # say so in the check itself
    try:
        import sluice_dsp

        parts["audio client"] = "PipeWire (rust)" if hasattr(sluice_dsp, "PwEngine") else "missing (an older engine)"
    except Exception as exc:
        parts["audio client"] = f"missing ({type(exc).__name__}: {exc})"
    # 0.12.0: which parts run where, only. Whether the Rust engine is here, its version and whether it is older than this Sluice's
    # are said once: by the setup check's Rust line (and, in the bug report, its "Audio engine" line at the top).
    return True, ", ".join(f"{k}: {v}" for k, v in parts.items())


def _launcher() -> tuple:
    from . import launcher

    if not launcher.is_installed():
        if launcher.system_entry() is not None:  # 0.15.0-beta.12: the system package's own entry
            return True, f"in the applications menu (installed with Sluice's package: {launcher.system_entry()})"
        return True, "not in the applications menu (add it with: sluice --install-desktop)"
    problem = launcher.launcher_problem()
    if problem:
        return False, problem
    return True, "in the applications menu; if clicking it does nothing, read ~/.local/state/sluice/launcher.log"


def run_checks() -> list:
    """[(name, ok, detail)]: Sluice's own checks, then the parts of the setup check (setup_check.py, the same list as Settings).
    A missing optional part is not a failure: its detail starts with "optional, missing"."""
    checks = [
        ("Python", lambda: (sys.version_info >= (3, 10), sys.version.split()[0])),
        ("Audio parts", _engine),
        ("Sound card inputs", _cards),
        ("Applications-menu launcher", _launcher),
    ]
    results = []
    for name, check in checks:
        try:
            ok, detail = check()
        except Exception as exc:
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        results.append((name, ok, detail))
    from . import setup_check

    for r in setup_check.check_all():
        kind = "needed" if r.part.required else "optional"
        if not r.applies or r.ok is None:
            results.append((r.part.name, True, f"{kind}, {r.reason}"))
        elif r.ok:
            results.append((r.part.name, True, r.reason))
        else:
            detail = f"{r.reason}" + (f". To install: {r.command}" if r.command else "")
            results.append((r.part.name, not r.part.required, detail if r.part.required else f"optional, missing: {detail}"))
    return results


def report(engine_line: bool = True) -> tuple:
    """(text, all ok). The bug report says the engine once, in its own summary line, so it leaves out the setup check's Rust line
    (``engine_line=False``)."""
    results = [r for r in run_checks() if engine_line or r[0] != "Rust (the faster audio engine)"]

    def mark(ok, detail):
        if not ok:
            return "FAIL"
        if detail.startswith("optional, missing"):
            return "MISS"
        return "--  " if detail.startswith(("optional, not used", "optional, checked", "needed, checked")) else "OK  "

    lines = [f"{mark(ok, detail)} {name}: {detail}" for name, ok, detail in results]
    return "\n".join(lines), all(ok for _, ok, _ in results)
