# SPDX-License-Identifier: GPL-3.0-or-later
"""Audio data plane: how blocks of samples get in and out of the DSP graph.

``PipeWireIO`` (0.15.0) is Sluice's own PipeWire node, run by the Rust engine (``sluice_dsp.PwEngine``): no JACK library in
between. ``NullIO`` makes up its own input and discards the output, which powers ``--demo`` mode and the tests.

Port names are shared by both so the engine can compute the links it wants either way.
"""

from __future__ import annotations

import logging
import threading
import sys
import time
import zlib
from abc import ABC, abstractmethod
from typing import Optional

import numpy as np

log = logging.getLogger("sluice.audio")

CLIENT = "sluice"


def in_port_names(channel_id: str) -> tuple:
    return (f"{CLIENT}:in_{channel_id}_L", f"{CLIENT}:in_{channel_id}_R")


def out_port_names(mix_id: str) -> tuple:
    return (f"{CLIENT}:out_{mix_id}_L", f"{CLIENT}:out_{mix_id}_R")


def _short(name: str) -> str:
    return name.split(":", 1)[1]


class AudioIO(ABC):
    label = "abstract"
    demo = False  # True only for NullIO: nothing real is touched, settings are not saved
    sample_rate = 48000
    blocksize = 512
    xruns = 0
    xruns_ours = 0  # dropouts that came while one of Sluice's own blocks was running long (the rest came from elsewhere)
    error = ""

    def take_load(self) -> tuple:
        """(average, worst) share of a block's time Sluice's own audio work used since the last call, 0..1+.
        (0, 0) when the backend does not measure it."""
        return 0.0, 0.0

    def take_wait(self) -> Optional[tuple]:
        """0.12.6: (average, worst, in the slowest block) share of a block's time spent waiting for Python's lock before the
        block's own work could start, since the last call; None when the backend cannot measure it (only the Rust client
        can: the wait happens before any Python code runs). Call it right after take_load."""
        return None

    @abstractmethod
    def sync_ports(self, channel_ids: list, mix_ids: list) -> None:
        """Make sure there is one stereo input per channel and one stereo output per mix."""

    @abstractmethod
    def start(self, graph) -> None: ...

    @abstractmethod
    def stop(self) -> None: ...


SWITCH_INTERVAL = 0.001  # seconds; Python's default is 0.005


def _share_the_lock_sooner() -> None:
    """0.12.6: every audio block runs some Python, so it needs Python's lock, and the window's thread may be holding it. Python
    makes a thread hand the lock over after the "switch interval": 5 ms by default, a quarter of a 1024-frame block. 1 ms
    keeps a waiting audio block from losing more than that to Python code on the window's side (Qt's own drawing, outside
    Python, is not affected). The cost is a little more switching between threads, too small to measure here."""
    sys.setswitchinterval(SWITCH_INTERVAL)


# ===================================================================== synthetic
class NullIO(AudioIO):
    """Generates test signals and drops the output. ``realtime=False`` lets tests step blocks by hand."""

    label = "Demo mode (no audio is touched)"
    demo = True

    def __init__(self, sample_rate: int = 48000, blocksize: int = 512, realtime: bool = True) -> None:
        self.sample_rate = sample_rate
        self.blocksize = blocksize
        self.realtime = realtime
        self.channel_ids: list = []
        self.mix_ids: list = []
        self.fixed_inputs: dict = {}  # tests: channel id -> (2, n) array (cycled) overriding the synth
        self.streamed_inputs: dict = {}  # tests: channel id -> (2, n) recording played through block after block, then repeated
        self._stream_at: dict = {}
        self.last_outputs: dict = {}
        self.blocks = 0
        self._graph = None
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._position: dict = {}

    def sync_ports(self, channel_ids: list, mix_ids: list) -> None:
        self.channel_ids = list(channel_ids)
        self.mix_ids = list(mix_ids)

    def start(self, graph) -> None:
        self._graph = graph
        graph.live = True
        if self.realtime:
            self._stop.clear()
            self._thread = threading.Thread(target=self._run, name="nullio", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)
            self._thread = None
        if self._graph is not None:
            self._graph.live = False

    def _synth(self, channel_id: str, frames: int) -> np.ndarray:
        """Smoothly varying fake signal, different per channel."""
        start = self._position.get(channel_id, 0)
        self._position[channel_id] = start + frames
        t = (start + np.arange(frames)) / self.sample_rate
        seed = zlib.crc32(channel_id.encode())
        freq = 110.0 + (seed % 400)
        phase = (seed % 628) / 100.0
        envelope = 0.05 + 0.30 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.35 * t + phase))
        tone = np.sin(2 * np.pi * freq * t) + 0.4 * np.sin(2 * np.pi * 2 * freq * t)
        mono = (envelope * tone).astype(np.float32)
        return np.stack((mono, mono * 0.95))

    def process_once(self, frames: Optional[int] = None) -> dict:
        frames = frames or self.blocksize
        inputs = {}
        for cid in self.channel_ids:
            fixed = self.fixed_inputs.get(cid)
            streamed = self.streamed_inputs.get(cid)
            if streamed is not None:
                at = self._stream_at.get(cid, 0)
                index = (at + np.arange(frames)) % streamed.shape[1]
                inputs[cid] = streamed[:, index]
                self._stream_at[cid] = (at + frames) % streamed.shape[1]
            elif fixed is not None:
                reps = -(-frames // fixed.shape[1])
                inputs[cid] = np.tile(fixed, (1, reps))[:, :frames]
            else:
                inputs[cid] = self._synth(cid, frames)
        self.last_outputs = self._graph.process(inputs, frames)
        self.blocks += 1
        return self.last_outputs

    def _run(self) -> None:
        period = self.blocksize / self.sample_rate
        next_time = time.monotonic()
        while not self._stop.is_set():
            self.process_once()
            next_time += period
            delay = next_time - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            else:
                next_time = time.monotonic()


# ====================================================================== PipeWire
class PipeWireIO(AudioIO):
    """0.15.0: Sluice's node in PipeWire, with its ports, block timing and dropout counting done in Rust
    (``sluice_dsp.PwEngine``). While every chain is native the Rust graph mixes the blocks without Python; otherwise (the
    Effects window's live view, Measure my room) the mixing graph is called from Python."""

    label = "PipeWire"
    backend = "rust"

    def __init__(self, client_name: str = CLIENT, sample_rate: int = 48000, blocksize: int = 1024) -> None:
        import sluice_dsp

        self._engine = sluice_dsp.PwEngine(client_name, int(sample_rate), int(blocksize))
        self._graph = None
        log.info("PipeWire node '%s' ready (Rust): %d Hz, %d frames per block", client_name, self.sample_rate, self.blocksize)

    @property
    def sample_rate(self) -> int:  # type: ignore[override]
        return int(self._engine.sample_rate)

    @property
    def blocksize(self) -> int:  # type: ignore[override]
        return int(self._engine.blocksize)

    @property
    def xruns(self) -> int:  # type: ignore[override]
        return self._engine.xruns

    @property
    def xruns_ours(self) -> int:  # type: ignore[override]
        return self._engine.xruns_ours

    @property
    def error(self) -> str:  # type: ignore[override]
        return self._engine.error

    @error.setter
    def error(self, value: str) -> None:
        self._engine.error = value

    @property
    def blocks(self) -> int:
        return int(self._engine.block_count)

    @property
    def state(self) -> str:
        return str(self._engine.state)

    def take_load(self) -> tuple:
        return self._engine.take_load()

    def take_wait(self) -> Optional[tuple]:
        return self._engine.take_wait()

    def sync_ports(self, channel_ids: list, mix_ids: list) -> None:
        self._engine.sync_ports(list(channel_ids), list(mix_ids))

    def start(self, graph) -> None:
        self._graph = graph
        graph.live = True
        _share_the_lock_sooner()
        attach = getattr(graph, "attach_native", None)
        if attach is not None and attach(self._engine):
            log.info("the Rust graph is ready: it mixes whenever every chain is native")
        self._engine.start(graph.process)

    def stop(self) -> None:
        if self._graph is not None and getattr(self._graph, "native", None) is not None:
            self._graph.detach_native()
        try:
            self._engine.stop()
        except Exception as exc:
            log.warning("stopping the PipeWire node failed: %s", exc)
        if self._graph is not None:
            self._graph.live = False


def is_demo(io) -> bool:
    """Whether this backend only pretends (the demo mode), as opposed to a real audio connection."""
    return bool(getattr(io, "demo", False))


def make_io(client_name: str = CLIENT, sample_rate: int = 48000, blocksize: int = 1024) -> AudioIO:
    """Sluice's PipeWire node (0.15.0: the only real backend; the Rust engine is required)."""
    return PipeWireIO(client_name, sample_rate, blocksize)
