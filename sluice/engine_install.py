# SPDX-License-Identifier: GPL-3.0-or-later
"""Putting Sluice's audio engine (``sluice_dsp``, built from rust/sluice_dsp) into the environment Sluice runs in (0.15.0).

From 0.15.0 the engine is not optional: it is Sluice's connection to PipeWire. The release zip carries it ready-built
(``engine/sluice_dsp-<version>-cp310-abi3-<platform>.whl``), so nobody needs Rust or clang. Building it from the source
with cargo is the fallback for a computer the ready-built one does not fit (another CPU), and for people working on Sluice.

``python -m sluice.engine_install`` installs it (install.sh runs that); ``state()`` says whether the installed one is
missing, older than this Sluice's, or fine; Sluice runs ``ensure()`` at start, so an update from 0.14 (whose engine
cannot talk to PipeWire) puts the new engine in before anything needs it."""

from __future__ import annotations

import logging
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, Optional

log = logging.getLogger("sluice.engine")

ENGINE_VERSION = "0.17.0"  # the engine in this Sluice (rust/sluice_dsp/Cargo.toml); spectral.RUST_EXPECTED says the same
NEEDS = "PwEngine"  # what an engine must have for this Sluice (0.15.0: its own PipeWire connection)


def root() -> Path:
    """The Sluice folder (the one holding ``sluice/``, ``engine/`` and ``rust/``)."""
    return Path(__file__).resolve().parent.parent


def _key(text: str) -> tuple:
    try:
        return tuple(int(part) for part in str(text).split(".")[:3])
    except ValueError:
        return (0,)


def state(importer: Optional[Callable] = None) -> str:
    """ "ok", "old" (an engine from an older Sluice: it cannot run this one) or "missing" (with why after a colon)."""
    try:
        if importer is not None:
            module = importer()
        else:
            import sluice_dsp as module
    except Exception as exc:  # not installed, or built for another Python or CPU
        return f"missing: {type(exc).__name__}: {exc}"
    if not hasattr(module, NEEDS) or _key(getattr(module, "VERSION", "0")) < _key(ENGINE_VERSION):
        return "old"
    return "ok"


def machine() -> str:
    """The CPU name as the wheels' file names use it (x86_64, aarch64)."""
    return {"amd64": "x86_64", "arm64": "aarch64"}.get(platform.machine().lower(), platform.machine().lower())


def bundled_wheel(folder: Optional[Path] = None, arch: Optional[str] = None) -> Optional[Path]:
    """The ready-built engine in the release for this CPU, or None (a source checkout, or another CPU)."""
    folder = (root() / "engine") if folder is None else folder
    arch = arch or machine()
    try:
        found = sorted(p for p in folder.glob("sluice_dsp-*.whl") if arch in p.name)
    except OSError:
        return None
    found = [p for p in found if _key(p.name.split("-")[1]) >= _key(ENGINE_VERSION)]
    return found[-1] if found else None


def _pip(python: str, wheel: Path, run: Callable) -> str:
    command = [
        python,
        "-m",
        "pip",
        "install",
        "--quiet",
        "--disable-pip-version-check",
        "--no-index",
        "--no-deps",
        "--force-reinstall",
        str(wheel),
    ]
    try:
        done = run(command, capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.SubprocessError) as exc:
        return f"pip could not run ({exc})"
    if done.returncode != 0:
        lines = [line for line in (done.stderr or done.stdout or "").strip().splitlines() if line.strip()]
        log.warning("installing the ready-built engine failed:\n%s", "\n".join(lines[-12:]))
        return "pip could not install it" + (f" ({lines[-1].strip()})" if lines else "")
    return ""


def install(
    python: str = sys.executable,
    folder: Optional[Path] = None,
    run: Callable = subprocess.run,
    which: Callable = shutil.which,
    build: Optional[Callable] = None,
) -> str:
    """Install the engine for ``python``: the ready-built one if it fits this computer, else built from the source with cargo.
    Returns "" when it worked, else what went wrong in a sentence (the details are in the log)."""
    wheel = bundled_wheel(None if folder is None else folder / "engine")
    if wheel is not None:
        problem = _pip(python, wheel, run)
        if not problem:
            log.info("installed the ready-built engine %s", wheel.name)
            try:  # 0.15.0-beta.14: remembered for the bug report (it said only when the engine was last built here)
                from . import update_install

                update_install.remember_rebuild("ok", how="installed ready-built")
            except Exception:  # (never a reason for the install to count as failed)
                log.debug("could not note the engine install", exc_info=True)
            return ""
        log.warning("the ready-built engine did not install (%s); trying to build it", problem)
    base = root() if folder is None else folder
    if not (base / "rust" / "sluice_dsp").is_dir():
        return "this Sluice has no engine for this computer and no source to build one"
    if which("cargo") is None:
        return (
            f"there is no ready-built engine for this computer ({machine()}), and building one needs Rust (cargo), clang "
            "and PipeWire's development files"
        )
    if build is None:
        from .update_install import rebuild_engine as build
    return build(base)


def ensure(restart: Callable = os.execv, python: str = sys.executable) -> str:
    """At start: put the engine in when it is missing or older and this Sluice carries one, then start Sluice again (a loaded
    engine cannot be swapped inside a running program). Returns "" when nothing was needed, else why it could not be done."""
    now = state()
    if now == "ok":
        return ""
    if bundled_wheel() is None:
        return ""  # nothing to install here: the setup check says what is missing
    if os.environ.get("SLUICE_ENGINE_TRIED"):
        return "the engine was installed but still does not load"
    log.info("the audio engine is %s: installing the one this Sluice carries", now)
    save_current(root() / ".previous")
    problem = install(python)
    if problem:
        return problem
    os.environ["SLUICE_ENGINE_TRIED"] = "1"
    import time

    from .reconnect import RESTARTED_AT

    # 0.15.0-beta.3: the same process goes on, so the start-up times must count from here (a beta report said "Python and
    # imports 5267 s": the kernel's start time was the one before the update)
    os.environ[RESTARTED_AT] = repr(time.time())
    restart(python, [python, "-m", "sluice", *sys.argv[1:]])
    return ""  # (only reached when restart is replaced in a test)


SAVED = "_engine"  # inside .previous: the engine the version before an update came with


def _installed_location() -> Optional[Path]:
    """Where the installed engine lives (its package folder, or the single file of an older build), or None."""
    import importlib.util

    try:
        spec = importlib.util.find_spec("sluice_dsp")
    except (ImportError, ValueError):
        return None
    if spec is None or not spec.origin or spec.origin in ("built-in", "frozen"):
        return None
    origin = Path(spec.origin)
    return origin.parent if origin.parent.name == "sluice_dsp" else origin


def save_current(previous: Path) -> str:
    """Before an update's engine goes in: keep the one there now beside the earlier version's files, so going back to that
    version (Settings › Updates › Go back) puts it back too. Only after an in-app update (when ``.previous`` exists)."""
    where = _installed_location()
    if where is None or not previous.is_dir():
        return ""
    target = previous / SAVED
    try:
        shutil.rmtree(target, ignore_errors=True)
        target.mkdir(parents=True)
        if where.is_dir():
            shutil.copytree(where, target / where.name)
        else:
            shutil.copy2(where, target / where.name)
        (target / "where").write_text(str(where), encoding="utf-8")
    except OSError as exc:
        log.warning("could not keep the earlier audio engine: %s", exc)
        return ""
    return str(where)


def restore_saved(previous: Path) -> str:
    """Going back a version: put the engine it came with back where it was. Returns where, or "" when there was none."""
    target = previous / SAVED
    try:
        where = Path((target / "where").read_text(encoding="utf-8").strip())
    except OSError:
        return ""
    saved = target / where.name
    if not saved.exists() or not where.parent.is_dir():
        return ""
    try:
        if where.is_dir():
            shutil.rmtree(where)
        elif where.exists():
            where.unlink()
        if saved.is_dir():
            shutil.copytree(saved, where)
        else:
            shutil.copy2(saved, where)
    except OSError as exc:
        log.warning("could not put the earlier audio engine back: %s", exc)
        return ""
    return str(where)


def main(argv: Optional[list] = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if state() == "ok" and "--force" not in (argv if argv is not None else sys.argv[1:]):
        print("The audio engine is installed.")
        return 0
    problem = install()
    if problem:
        print(f"The audio engine could not be installed: {problem}.", file=sys.stderr)
        return 1
    print("The audio engine is installed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
