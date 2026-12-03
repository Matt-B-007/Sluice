# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.6: audio health in plain words, worked out from what the engine already counts.

- ``Crackles`` remembers when dropouts were counted, so the window can say "3 in the last minute" and draw the last 10 minutes.
- ``state()`` turns that into "ok", "crackle" or "bad", and ``offer()`` into the delay to suggest (larger after crackles, smaller
  again after a long quiet spell when the delay was raised).
- ``LevelWatch`` says, for a master mix, whether the level is fine, the limiter is catching peaks, or it is too loud.

Nothing here touches Qt or PipeWire, so it is all tested directly."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Optional

from .model import BUFFER_CHOICES

STRIP_SECONDS = 600.0  # the strip shows the last 10 minutes
STRIP_BARS = 60  # one bar per 10 seconds
BAD_PER_MINUTE = 8  # this many in a minute: "breaking up"
CRACKLE_PER_MINUTE = 2  # this many in a minute (or CRACKLE_PER_5_MIN in five): "crackling"
CRACKLE_PER_5_MIN = 4
LOWER_AFTER_SECONDS = 1800.0  # a raised delay is offered back down after 30 minutes without a crackle
DEFAULT_FRAMES = 512
LIMIT_PEAK = 0.88  # a master's peak at or above this (-1.1 dBFS; the limiter's ceiling is -1 dBFS): the limiter works.
# (0.15.0-beta.7: it was 0.85, -1.4 dB, so loud but fine sound lit LIMITING PEAKS with the limiter idle)
LIMIT_READINGS = 2  # ...in at least this many readings of the last 1.5 s (one stray peak is not limiting)
CLIP_PEAK = 0.99  # with the limiter off: clipping
WATCH_SECONDS = 3.0  # how far back the level light looks
LOUD_SHARE = 0.6  # limiting this share of the last few seconds: too loud, not just a peak


def delay_ms(frames: int, rate: int) -> float:
    return 1000.0 * frames / max(1, rate)


def delay_text(frames: int, rate: int) -> str:
    return f"{delay_ms(frames, rate):.0f} ms"


def rate_text(rate: int) -> str:
    return f"{rate / 1000:g} kHz"


class Crackles:
    """When dropouts were counted (monotonic seconds), for an hour at most."""

    def __init__(self) -> None:
        self.times: deque = deque(maxlen=5000)
        self.total = 0
        self._seen = 0

    def update(self, counted: int, now: float) -> None:
        """``counted``: the dropouts counted so far (the status bar's number; it goes back to 0 while Sluice settles)."""
        if counted < self._seen:
            self._seen = counted
            return
        new = counted - self._seen
        self._seen = counted
        for _ in range(min(new, 200)):
            self.times.append(now)
        self.total += new
        while self.times and now - self.times[0] > 3600.0:
            self.times.popleft()

    def within(self, seconds: float, now: float) -> int:
        return sum(1 for t in self.times if now - t <= seconds)

    def last_ago(self, now: float) -> Optional[float]:
        return (now - self.times[-1]) if self.times else None

    def bars(self, now: float) -> list:
        """How many crackles fell in each 10 s of the last 10 minutes, oldest first."""
        out = [0] * STRIP_BARS
        span = STRIP_SECONDS / STRIP_BARS
        for t in self.times:
            age = now - t
            if 0 <= age < STRIP_SECONDS:
                out[STRIP_BARS - 1 - int(age // span)] += 1
        return out


def state(crackles: Crackles, now: float) -> str:
    """ "ok", "crackle" or "bad"."""
    minute = crackles.within(60.0, now)
    if minute >= BAD_PER_MINUTE:
        return "bad"
    if minute >= CRACKLE_PER_MINUTE or crackles.within(300.0, now) >= CRACKLE_PER_5_MIN:
        return "crackle"
    return "ok"


TITLES = {"ok": "AUDIO HEALTHY", "crackle": "CRACKLING", "bad": "BREAKING UP"}


def larger(frames: int) -> Optional[int]:
    bigger = [f for f in BUFFER_CHOICES if f > frames]
    return bigger[0] if bigger else None


def offer(crackles: Crackles, frames: int, now: float, started: float) -> Optional[int]:
    """The delay (in frames) worth suggesting now, or None. After crackles: the next larger one. After a long quiet spell with
    the delay raised above the default: one step back down (never below the default: it is only offered back)."""
    if state(crackles, now) != "ok":
        return larger(frames)
    if frames > DEFAULT_FRAMES:
        last = crackles.last_ago(now)
        quiet = (now - started) if last is None else last
        if quiet >= LOWER_AFTER_SECONDS:
            smaller = [f for f in BUFFER_CHOICES if DEFAULT_FRAMES <= f < frames]
            return smaller[-1] if smaller else None
    return None


@dataclass
class LevelWatch:
    """A master's level light: "ok", "limit" (the limiter is catching peaks) or "loud" (it works most of the time, or with the
    limiter off the mix clips). ``push`` each meter reading."""

    samples: deque = field(default_factory=lambda: deque(maxlen=400))

    def push(self, peak: float, now: float) -> None:
        self.samples.append((now, peak))
        while self.samples and now - self.samples[0][0] > WATCH_SECONDS:
            self.samples.popleft()

    def state(self, limiter: bool, now: float) -> str:
        recent = [p for t, p in self.samples if now - t <= WATCH_SECONDS]
        if not recent:
            return "ok"
        if not limiter:
            return "loud" if any(p >= CLIP_PEAK for t, p in self.samples if now - t <= 1.5) else "ok"
        hot = sum(1 for p in recent if p >= LIMIT_PEAK)
        if len(recent) >= 10 and hot / len(recent) >= LOUD_SHARE:
            return "loud"
        if sum(1 for t, p in self.samples if now - t <= 1.5 and p >= LIMIT_PEAK) >= LIMIT_READINGS:
            return "limit"
        return "ok"


LEVEL_WORDS = {
    "ok": "●  LEVEL OK",
    "limit": "▲  LIMITING PEAKS",
    "loud": "■  TOO LOUD: TURN IT DOWN",
}
