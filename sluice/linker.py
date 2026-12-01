# SPDX-License-Identifier: GPL-3.0-or-later
"""What the engine needs to link ports: a picture of the ports (``PortSnapshot``) and a ``Linker``.

sluice decides *which* ports should be linked; a linker makes it so, and only ever removes links that sluice itself created.
0.15.0: the real one is ``pipewire.NativeLinker`` (Sluice's own PipeWire connection; no pw-link); ``NullLinker`` records
what would be linked, for the demo mode and the tests.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Iterable


log = logging.getLogger("sluice.linker")


def _rank(port: str) -> int:
    name = port.rsplit(":", 1)[-1].lower()
    if name.endswith(("_fl", "_l", "_1")):
        return 0
    if name.endswith(("_fr", "_r", "_2")):
        return 1
    return 2


def stereo_pair(ports: Iterable) -> list:
    """Up to two ports ordered left, right."""
    return sorted(ports, key=_rank)[:2]


class PortSnapshot:
    """What ports exist right now. ``fabricate=True`` invents stereo ports for any node (demo/tests)."""

    def __init__(self, outputs: Iterable = (), inputs: Iterable = (), fabricate: bool = False) -> None:
        self._outputs = list(outputs)
        self._inputs = list(inputs)
        self._fabricate = fabricate

    @staticmethod
    def _of_node(ports: list, node: str) -> list:
        return stereo_pair(p for p in ports if p.rsplit(":", 1)[0] == node)

    def outputs(self, node: str) -> list:
        if self._fabricate:
            return [f"{node}:out_L", f"{node}:out_R"]
        return self._of_node(self._outputs, node)

    def inputs(self, node: str) -> list:
        if self._fabricate:
            return [f"{node}:in_L", f"{node}:in_R"]
        return self._of_node(self._inputs, node)


class Linker(ABC):
    @abstractmethod
    def snapshot(self) -> PortSnapshot: ...

    @abstractmethod
    def sync(self, desired: set) -> set:
        """Make the graph contain ``desired`` links. Returns the ones that could not be made yet."""

    @abstractmethod
    def shutdown(self) -> None: ...


class NullLinker(Linker):
    """Records what would be linked. Used by demo mode and tests."""

    def __init__(self) -> None:
        self.links: set = set()
        self.others: set = set()  # tests: links made by other programs

    def snapshot(self) -> PortSnapshot:
        return PortSnapshot(fabricate=True)

    def current_links(self) -> set:
        return self.links | self.others

    def sync(self, desired: set) -> set:
        self.links = set(desired)
        return set()

    def shutdown(self) -> None:
        self.links = set()
