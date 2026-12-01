# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0: what must be there before Sluice can start (its engine, PipeWire and WirePlumber), for the "Before Sluice can
start" screen. In 0.14 a missing part sent Sluice quietly into demo mode, which looked as if Sluice simply did not work."""

from __future__ import annotations

from . import setup_check


class MissingParts(RuntimeError):
    """Raised when Sluice cannot start for want of a needed part; ``results`` are the setup check's lines for them."""

    def __init__(self, results: list) -> None:
        self.results = list(results)
        names = ", ".join(r.part.name for r in self.results)
        super().__init__(f"needed parts are missing: {names}")


def check() -> list:
    """The needed parts' results, in order (the engine first: PipeWire is checked through it)."""
    return setup_check.check_all([p.key for p in setup_check.PARTS if p.required])


def blocking(results: list | None = None) -> list:
    """The needed parts that are missing ([] when Sluice can start)."""
    return [r for r in (check() if results is None else results) if r.missing]
