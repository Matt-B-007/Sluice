# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.15: the bridge to Sluice's service, its inner workings in Rust (in the audio engine's library, sluice_dsp
0.17.0 or newer): settings, the control socket, app routing, updates and signatures, the bug report's clean-up,
controllers and the OBS connection. It runs inside Sluice's own process; the window asks it and shows what it says.

The Python versions stay, as the fallback, until 0.15.0-beta.16: with an older engine (the minutes between an update and
the engine being put in again), without one, or with SLUICE_NO_RUST=1 (the checks run every test both ways, so the two
must agree), Sluice runs on them as before.
"""

from __future__ import annotations

import json
import math
import os

_rust = None
ERROR = ""
if not os.environ.get("SLUICE_NO_RUST"):
    try:
        import sluice_dsp as _engine

        if hasattr(_engine, "SERVICE_PARTS"):
            _rust = _engine
    except ImportError:
        pass
    except Exception as _exc:  # a build for another Python or processor: Python it is, and the report says why
        ERROR = f"{type(_exc).__name__}: {_exc}"


def rust():
    """The service's module, or None (Python does the work)."""
    return _rust


def parts() -> list:
    """The parts running in the service now (empty when Python does them all)."""
    return list(_rust.SERVICE_PARTS) if _rust is not None else []


def summary() -> str:
    """One line for the bug report."""
    if _rust is None:
        why = ERROR or ("switched off (SLUICE_NO_RUST)" if os.environ.get("SLUICE_NO_RUST") else "the engine has no service")
        return f"Python (the fallback; {why})"
    return f"Rust (engine {_rust.VERSION}): " + ", ".join(parts())


def plain_json(value) -> bool:
    """Whether ``value`` is exactly what JSON can carry (str keys; None, bools, numbers that are finite, strings, lists
    and dicts; no tuples), so the service reads it as Python would."""
    stack = [value]
    while stack:
        item = stack.pop()
        if item is None or isinstance(item, (bool, str)):
            continue
        if isinstance(item, int):
            if abs(item) >= 2**63:  # (JSON readers disagree on numbers this big)
                return False
            continue
        if isinstance(item, float):
            if not math.isfinite(item):
                return False
            continue
        if type(item) is list:
            stack.extend(item)
            continue
        if type(item) is dict:
            if not all(isinstance(k, str) for k in item):
                return False
            stack.extend(item.values())
            continue
        return False
    return True


def dumps(value) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False)
