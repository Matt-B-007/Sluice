# SPDX-License-Identifier: GPL-3.0-or-later
"""Effects: Sluice's built-in processors. (0.15.0-beta.13: VST3 plugins are no longer loaded, and ``pedalboard`` is not
needed to run Sluice: the Rust engine has every built-in effect. pedalboard stays a tool for the tests, which compare the
Rust effects with it, and the fallback when the Rust effects are switched off.)

``EffectInstance`` wraps the live plugin objects for one ``model.Effect``. The model
holds only the saved description; instances are created by the engine.
"""

from __future__ import annotations

import logging
import os
from collections import deque
from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np

from .model import BUILTIN_NAMES, Effect  # the effects' names are written once, in model (0.12.0)
from .voicefx import CeilingLimiter, LinkedCompressor, VoiceGate
from . import voicefx
from .spectral import EchoReducer, Joint, NoiseReducer
from . import spectral

log = logging.getLogger(__name__)


class EffectError(Exception):
    """A plugin could not be created or loaded. The message is meant for the user."""


def _pedalboard():
    """pedalboard, or None when it is not installed (0.15.0-beta.13: it is not needed with the Rust engine)."""
    try:
        import pedalboard
    except ImportError:
        return None
    return pedalboard


@dataclass(frozen=True)
class ParamSpec:
    key: str
    label: str
    lo: float
    hi: float
    default: float
    unit: str = ""
    choices: tuple = ()  # 0.15.0-beta.13: names for the whole values lo..hi (a choice, not a slider): ("Standard", "AI")


@dataclass
class ParamInfo:
    """A parameter as shown in the UI. For VST3 plugins values are normalised 0..1."""

    key: str
    label: str
    lo: float
    hi: float
    value: float
    unit: str
    normalized: bool = False
    default: Optional[float] = None  # None when there is none; the slider then cannot be reset
    choices: tuple = ()


@dataclass(frozen=True)
class BuiltinDef:
    name: str
    params: tuple
    build: Callable  # (pedalboard module, values) -> (plugins list, {param key: (plugin index, attribute)})
    stage: Optional[Callable] = None  # for effects Pedalboard cannot host: (values) -> a Stage (see below); build is unused
    hint: str = ""  # shown under the sliders


# Effects the Rust module (sluice_dsp) has: it matches pedalboard's maths (checked in tests/test_rust_effects.py).
# VST3 plugins always stay on pedalboard (it is the plugin host).
# (0.12.0: the gate, compressor and limiter are voicefx.py's, one implementation for both engines; the Rust Compressor, NoiseGate
# and Limiter stay in the engine for older Sluice versions only.)
NATIVE_NAMES = ("Gain", "HighpassFilter", "LowShelfFilter", "PeakFilter", "HighShelfFilter", "Compressor", "NoiseGate", "Limiter")


class Toolbox:
    """What the effect builders make their plugins from: the Rust version of an effect when there is one, else pedalboard's."""

    def __init__(self, pb, native=None) -> None:
        self._pb = pb
        self._native = native
        self.Pedalboard = pb.Pedalboard if pb is not None else None

    def __getattr__(self, name: str):
        if self._native is not None and name in NATIVE_NAMES:
            return self._native_factory(name)
        if self._pb is None:
            raise EffectError("This effect needs Sluice's audio engine (Settings \u203a Updates can put it in again).")
        return getattr(self._pb, name)

    def _native_factory(self, name: str):
        cls = getattr(self._native, name)
        if name in ("LowShelfFilter", "HighShelfFilter", "PeakFilter"):

            def make(cutoff_frequency_hz, gain_db, q=0.7071067690849304):  # pedalboard's default Q
                return cls(cutoff_frequency_hz, gain_db, q)

            return make

        return cls  # the Rust classes take the same keyword names as pedalboard's


def _native_module():
    """The Rust module that runs the built-in effects, or None when they run in pedalboard (Python)."""
    if spectral.BACKEND == "rust" and not os.environ.get("SLUICE_NO_RUST_EFFECTS"):
        import sluice_dsp

        if hasattr(sluice_dsp, "Run"):
            return sluice_dsp
    return None


def toolbox(pb):
    """(0.15.0-beta.13: ``pb`` may be None: the Rust effects alone.)"""
    return Toolbox(pb, _native_module())


def can_build() -> bool:
    """Is there something to make the plain effects (Gain, High-pass, EQ) from: the Rust engine, or pedalboard?"""
    return _native_module() is not None or _pedalboard() is not None


def is_native(item) -> bool:
    return bool(getattr(item, "IS_NATIVE", False))


class Stage:
    """A processor that runs next to the Pedalboard plugins in a chain (the spectral noise and echo reducers).
    The processor itself is made on first use, because it needs the sample rate."""

    NOT_SETTINGS = ("ai",)  # values that choose the processor, and are not settings of it

    def __init__(self, factory: Callable, values: dict) -> None:
        self._factory = factory
        self.values = {k: v for k, v in values.items() if k not in self.NOT_SETTINGS}
        self._sample_rate = 0
        self._processor = None
        self.profile = None

    def set(self, key: str, value: float) -> None:
        if key in self.NOT_SETTINGS:
            return
        self.values[key] = float(value)
        if self._processor is not None:
            setattr(self._processor, key, float(value))

    def ensure(self, sample_rate: int):
        if self._processor is None or sample_rate != self._sample_rate:
            self._processor = self._factory(sample_rate)
            self._sample_rate = sample_rate
            for key, value in self.values.items():
                setattr(self._processor, key, value)
            if self.profile is not None and hasattr(self._processor, "set_profile"):
                self._processor.set_profile(self.profile)
        return self._processor

    def process(self, audio: np.ndarray, sample_rate: int) -> np.ndarray:
        return self.ensure(sample_rate).process(audio)

    def wake(self) -> None:
        if self._processor is not None:
            self._processor.wake()

    def set_profile(self, profile) -> None:
        """Noise Reducer only: start from this noise spectrum."""
        self.profile = profile
        if self._processor is not None and hasattr(self._processor, "set_profile"):
            self._processor.set_profile(profile)

    @property
    def activity_db(self) -> float:
        """How much this effect is turning the voice down right now (0 or negative dB); read from the window."""
        return float(getattr(self._processor, "activity_db", 0.0)) if self._processor is not None else 0.0


class PlainStage(Stage):
    """A processor (0.12.0: the gate, compressor and limiter, see voicefx.py) that runs on its own, not joined with the
    spectral reducers into one pass."""

    spectral = False


class NativeRun:
    """Neighbouring Rust effects run in one call."""

    def __init__(self, plugins: list) -> None:
        import sluice_dsp

        self.plugins = list(plugins)
        self._run = sluice_dsp.Run(self.plugins)

    def process(self, audio: np.ndarray, sample_rate: int) -> np.ndarray:
        return self._run.process(np.ascontiguousarray(audio, dtype=np.float32), int(sample_rate))

    def wake(self) -> None:
        pass


class JointStage:
    """Two or more neighbouring spectral Stages run as one pass (see spectral.Joint)."""

    def __init__(self, stages: list) -> None:
        self.stages = list(stages)
        self._sample_rate = 0
        self._joint = None

    def ensure(self, sample_rate: int):
        """The joined processor (made on first use, for the sample rate); 0.13.1: the Rust graph takes it whole."""
        if self._joint is None or sample_rate != self._sample_rate:
            self._joint = Joint([stage.ensure(sample_rate) for stage in self.stages])
            self._sample_rate = sample_rate
        return self._joint

    def process(self, audio: np.ndarray, sample_rate: int) -> np.ndarray:
        return self.ensure(sample_rate).process(audio)

    def wake(self) -> None:
        if self._joint is not None:
            self._joint.wake()


class Tap:
    """A look at the sound going into and coming out of one effect, for the live display in the Effects window.

    It exists only while that window is open on that effect. It keeps the peak of every block (for the waveform) and the last
    few thousand samples before and after (for the spectrum), as numbers in memory: nothing is recorded, saved or sent anywhere."""

    RING = 4096

    def __init__(self, sample_rate: int) -> None:
        self.rate = int(sample_rate)
        self.pre = np.zeros(self.RING, dtype=np.float32)
        self.post = np.zeros(self.RING, dtype=np.float32)
        self.pos = 0
        self.peaks: deque = deque(maxlen=4096)  # (peak going in, peak coming out) for each block, oldest first

    def record(self, before: np.ndarray, after: np.ndarray) -> None:
        n = min(before.shape[-1], after.shape[-1])
        if n == 0:
            return
        self.peaks.append((float(np.max(np.abs(before[..., :n]))), float(np.max(np.abs(after[..., :n])))))
        mono_before = before[..., :n].mean(axis=0) if before.ndim == 2 else before[:n]
        mono_after = after[..., :n].mean(axis=0) if after.ndim == 2 else after[:n]
        if n >= self.RING:
            self.pre[:] = mono_before[-self.RING :]
            self.post[:] = mono_after[-self.RING :]
            self.pos = 0
            return
        end = self.pos + n
        if end <= self.RING:
            self.pre[self.pos : end] = mono_before
            self.post[self.pos : end] = mono_after
        else:
            first = self.RING - self.pos
            self.pre[self.pos :] = mono_before[:first]
            self.pre[: end - self.RING] = mono_before[first:]
            self.post[self.pos :] = mono_after[:first]
            self.post[: end - self.RING] = mono_after[first:]
        self.pos = end % self.RING

    def drain_peaks(self) -> list:
        """The block peaks since the last call (oldest first); each is taken out, so nothing is counted twice."""
        found = []
        while True:
            try:
                found.append(self.peaks.popleft())
            except IndexError:
                return found

    def latest(self, count: int = 2048) -> tuple:
        """The most recent ``count`` samples (before, after), oldest first."""
        order = (np.arange(self.RING - count, self.RING) + self.pos) % self.RING
        return self.pre[order].copy(), self.post[order].copy()


class Chain:
    """Runs plugins and Stages in order. Callable like a Pedalboard: ``chain(audio, sample_rate, reset=False)``.

    ``tap`` = (first item, end of items, Tap): the items in that range are kept in parts of their own, and the sound going into
    and coming out of them is handed to the Tap."""

    def __init__(self, pb, items: list, tap: Optional[tuple] = None) -> None:
        self._tap = tap[2] if tap else None
        self._tap_in = self._tap_out = -1
        self._parts: list = []
        spectral_run: list = []
        native_run: list = []
        run: list = []

        def flush() -> None:
            if len(spectral_run) > 1:
                self._parts.append(JointStage(list(spectral_run)))
            elif spectral_run:
                self._parts.append(spectral_run[0])
            if native_run:
                self._parts.append(NativeRun(list(native_run)))
            if run:
                self._parts.append(pb.Pedalboard(list(run)))
            spectral_run.clear()
            native_run.clear()
            run.clear()

        for index, item in enumerate(items):
            if tap and index == tap[0]:
                flush()
                self._tap_in = len(self._parts)
            if tap and index == tap[1]:
                flush()
                self._tap_out = len(self._parts)
            if isinstance(item, PlainStage):
                flush()
                self._parts.append(item)
            elif isinstance(item, Stage):
                if native_run or run:
                    flush()
                spectral_run.append(item)
            elif is_native(item):
                if spectral_run or run:
                    flush()
                native_run.append(item)
            else:
                if spectral_run or native_run:
                    flush()
                run.append(item)
        flush()
        if tap and tap[1] >= len(items):
            self._tap_out = len(self._parts)
        if self._tap is not None and not (0 <= self._tap_in < self._tap_out):
            self._tap = None  # the effect has nothing to run: nothing to look at

    def wake(self) -> None:
        """Sound is back after a long silence in which the chain was not run."""
        for part in self._parts:
            if isinstance(part, (Stage, JointStage)):
                part.wake()

    def __call__(self, audio: np.ndarray, sample_rate: int, reset: bool = False) -> np.ndarray:
        before = None
        for index, part in enumerate(self._parts):
            if self._tap is not None and index == self._tap_in:
                before = np.array(audio, copy=True)  # a part may work in place
            if isinstance(part, (Stage, JointStage, NativeRun)):
                audio = part.process(audio, sample_rate)
            else:
                audio = np.asarray(part(audio, sample_rate, reset=reset), dtype=np.float32)
            if self._tap is not None and index == self._tap_out - 1 and before is not None:
                self._tap.record(before, audio)
        return audio


def _direct(*plugin_factories):
    """Builder for effects where each parameter key is an attribute of one plugin."""

    def build(pb, values):
        plugin = plugin_factories[0](pb, values)
        return [plugin], {key: (0, key) for key in values}

    return build


def _build_eq(pb, v):
    plugins = [
        pb.LowShelfFilter(cutoff_frequency_hz=v["low_hz"], gain_db=v["low_db"]),
        pb.PeakFilter(cutoff_frequency_hz=v["mid_hz"], gain_db=v["mid_db"], q=v["mid_q"]),
        pb.HighShelfFilter(cutoff_frequency_hz=v["high_hz"], gain_db=v["high_db"]),
    ]
    targets = {
        "low_hz": (0, "cutoff_frequency_hz"),
        "low_db": (0, "gain_db"),
        "mid_hz": (1, "cutoff_frequency_hz"),
        "mid_db": (1, "gain_db"),
        "mid_q": (1, "q"),
        "high_hz": (2, "cutoff_frequency_hz"),
        "high_db": (2, "gain_db"),
    }
    return plugins, targets


def _build_highpass(pb, v):
    """A 12 dB/octave Butterworth high-pass, -3 dB at the cutoff (0.12.0, the Rust engine 0.11.0 and later). Without it, two
    first-order filters in a row as before: also 12 dB/octave far below the cutoff, but already 6 dB down at it."""
    native = getattr(pb, "_native", None)
    if native is not None and hasattr(native, "ButterworthHighPass"):
        return [native.ButterworthHighPass(v["cutoff_frequency_hz"])], {"cutoff_frequency_hz": (0, "cutoff_frequency_hz")}
    plugins = [pb.HighpassFilter(cutoff_frequency_hz=v["cutoff_frequency_hz"]) for _ in range(2)]
    return plugins, {"cutoff_frequency_hz": [(0, "cutoff_frequency_hz"), (1, "cutoff_frequency_hz")]}


# Listed in the order they run (see model.BUILTIN_ORDER). The defaults are chosen for a speaking voice in an ordinary,
# imperfect room (an air conditioner or fan, a TV, traffic, some echo), not a studio: a 12 dB/octave high-pass at
# 100 Hz, a gentle gate (4:1, not a hard one) that closes between words, a small cut of the 200-300 Hz "boom" an
# echoing room adds, a 3:1 compressor taking a few dB off the peaks, and a limiter a couple of dB below full scale.
# They were compared on a simulated noisy, echoing room (see tools/tune_room.py); the gate threshold is the one
# setting that depends on how loud your microphone is, so it is the one to adjust first.
BUILTINS: dict = {
    "gain": BuiltinDef(
        BUILTIN_NAMES["gain"],
        (ParamSpec("gain_db", "Gain", -24, 24, 0, "dB"),),
        _direct(lambda pb, v: pb.Gain(gain_db=v["gain_db"])),
    ),
    "highpass": BuiltinDef(
        BUILTIN_NAMES["highpass"],
        (ParamSpec("cutoff_frequency_hz", "Cutoff", 20, 500, 100, "Hz"),),
        _build_highpass,
    ),
    "echo_reducer": BuiltinDef(
        BUILTIN_NAMES["echo_reducer"],
        (
            ParamSpec("reverb_time", "Room echo time", 0.2, 2.0, 0.6, "s"),
            ParamSpec("reduction_db", "Reduction", 0, 20, 9, "dB"),
        ),
        None,
        stage=lambda v: Stage(lambda sr: EchoReducer(sr), v),
        hint="Made for a microphone. Lowers the tail of your room's echo while you talk. Set \u201cRoom echo time\u201d to how "
        "long your room rings (about 0.3 s with carpet and curtains, 0.6\u20131 s with bare walls). If your voice "
        "sounds thin or watery, turn Reduction down. Together with the Noise Reducer it adds about 16 ms of delay.",
    ),
    "noise_reducer": BuiltinDef(
        BUILTIN_NAMES["noise_reducer"],
        (
            ParamSpec("reduction_db", "Reduction", 0, 24, 12, "dB"),
            ParamSpec("ai", "Kind", 0, 1, 0, "", choices=("Standard", "AI")),  # 0.15.0-beta.13
        ),
        None,
        stage=lambda v: _noise_stage(v),
        hint="Made for a microphone. Standard lowers steady noise (fan, air conditioner, road hiss) while you talk, and needs "
        "a second or two to learn it. AI (new) is a small neural network that also follows noise that changes: a keyboard, "
        "a dog, a fan speeding up. It adds 10 ms of delay and works at 48 kHz (at another rate Sluice uses Standard). "
        "Neither can tell a TV or other people talking from you. If your voice sounds thin or watery, turn Reduction down.",
    ),
    "noise_gate": BuiltinDef(
        BUILTIN_NAMES["noise_gate"],
        (
            ParamSpec("threshold_db", "Threshold", -80, 0, -40, "dB"),
            ParamSpec("depth_db", "Depth", 0, 60, 24, "dB"),
            ParamSpec("attack_ms", "Attack", 0.5, 50, 2, "ms"),
            ParamSpec("hold_ms", "Hold", 0, 500, 120, "ms"),
            ParamSpec("release_ms", "Release", 10, 1000, 150, "ms"),
        ),
        None,
        stage=lambda v: PlainStage(lambda sr: VoiceGate(sr), v),
        hint="Turns the room down between your words. Opens above the Threshold, stays open for the Hold time after you stop, "
        "closes a little below the Threshold (so it does not flutter), and then turns the room down by the Depth.",
    ),
    "eq": BuiltinDef(
        BUILTIN_NAMES["eq"],
        (
            ParamSpec("low_hz", "Low freq", 40, 500, 120, "Hz"),
            ParamSpec("low_db", "Low gain", -15, 15, -2, "dB"),
            ParamSpec("mid_hz", "Mid freq", 200, 5000, 250, "Hz"),
            ParamSpec("mid_db", "Mid gain", -15, 15, -4, "dB"),
            ParamSpec("mid_q", "Mid Q", 0.3, 5, 1, ""),
            ParamSpec("high_hz", "High freq", 2000, 12000, 10000, "Hz"),
            ParamSpec("high_db", "High gain", -15, 15, 1, "dB"),
        ),
        _build_eq,
    ),
    "deesser": BuiltinDef(  # 0.15.0-beta.13
        BUILTIN_NAMES["deesser"],
        (ParamSpec("reduction_db", "Amount", 0, 12, 6, "dB"),),
        None,
        stage=lambda v: PlainStage(lambda sr: voicefx.DeEsser(sr), v),
        hint="Tames harsh \u201cs\u201d and \u201csh\u201d sounds. When the top of your voice (above 5 kHz) jumps out, only that "
        "top is turned down, by the Amount at most, for as long as the sound lasts. Vowels are left as they are. Start "
        "at 6 dB; if your \u201cs\u201d sounds like a lisp, turn it down.",
    ),
    "compressor": BuiltinDef(
        BUILTIN_NAMES["compressor"],
        (
            ParamSpec("threshold_db", "Threshold", -60, 0, -18, "dB"),
            ParamSpec("ratio", "Ratio", 1, 20, 3, ":1"),
            ParamSpec("attack_ms", "Attack", 1, 100, 10, "ms"),
            ParamSpec("release_ms", "Release", 10, 1000, 100, "ms"),
            ParamSpec("makeup_db", "Makeup gain", 0, 24, 2, "dB"),
        ),
        None,
        stage=lambda v: PlainStage(lambda sr: LinkedCompressor(sr), v),
        hint="Evens out your volume: what goes over the Threshold is turned down by the Ratio, gently (a soft knee), and both "
        "sides together so a stereo sound stays where it is. Makeup gain brings the whole back up.",
    ),
    "limiter": BuiltinDef(
        BUILTIN_NAMES["limiter"],
        (
            ParamSpec("threshold_db", "Ceiling", -20, 0, -2, "dB"),
            ParamSpec("release_ms", "Release", 10, 500, 60, "ms"),
        ),
        None,
        stage=lambda v: PlainStage(lambda sr: CeilingLimiter(sr), v),
        hint="Nothing gets past the Ceiling: a shout or a bang is held just under it, and everything quieter comes out as it "
        "went in.",
    ),
}


AI_RATE = 48000  # the only sample rate the AI noise reducer works at


def ai_available() -> bool:
    """Does this Sluice have the AI noise reducer (the Rust engine 0.16.0 or newer)?"""
    return voicefx.AiDenoise is not None


def ai_note(sample_rate: int) -> str:
    """Why the Noise Reducer's AI choice is not in use, or '' when it can be."""
    if not ai_available():
        return "AI needs Sluice's audio engine 0.16.0 or newer, so Standard is used (Settings \u203a Updates can put the engine in again)."
    if int(sample_rate) != AI_RATE:
        return f"AI works at 48 kHz and your audio runs at {sample_rate / 1000:g} kHz, so Standard is used."
    return ""


def _noise_stage(values: dict) -> Stage:
    """The Noise Reducer's processor: Standard (spectral, joined with the Echo Reducer into one pass) or, with ``ai`` 1,
    the neural one on its own. AI where it cannot run (no engine, not 48 kHz) is Standard."""
    if values.get("ai", 0) >= 0.5 and ai_available():

        def make(sample_rate: int):
            if int(sample_rate) == AI_RATE:
                return voicefx.AiDenoise(sample_rate)
            return NoiseReducer(sample_rate)

        return PlainStage(make, values)
    return Stage(lambda sr: NoiseReducer(sr), values)


def runner_for(effects: list, sample_rate: int) -> Optional[Callable]:
    """A function that runs a (2, n) array through fresh copies of the built-in ``effects`` given, in order, without
    touching the live ones (bypassed effects are skipped). None if there is nothing to run."""
    pb = _pedalboard()
    items: list = []
    for effect in effects:
        if effect.kind != "builtin" or effect.bypass:
            continue
        copy = EffectInstance(Effect(effect.id, effect.kind, effect.name, type=effect.type, params=dict(effect.params)))
        if copy.usable:
            items.extend(copy.items)
    if not can_build() or not items:
        return None
    chain = Chain(toolbox(pb), items)
    return lambda audio: chain(np.ascontiguousarray(audio, dtype=np.float32), sample_rate)


def builtin_names() -> list:
    """[(type key, display name)] in menu order."""
    return [(key, d.name) for key, d in BUILTINS.items()]


class EffectInstance:
    """Live plugin objects for one saved ``Effect``. Never raises: failures set ``error``."""

    def __init__(self, effect: Effect) -> None:
        self.effect = effect
        self.plugins: list = []
        self.stage: Optional[Stage] = None
        self.error = ""
        self._targets: dict = {}
        try:
            if effect.kind == "builtin":
                self._load_builtin()
            elif effect.kind == "vst3":
                raise EffectError("VST3 plugins are no longer loaded (0.15.0-beta.13)")
            else:
                raise EffectError(f"Unknown effect kind '{effect.kind}'")
        except EffectError as exc:
            self.error = str(exc)
        except Exception as exc:  # a plugin must never take the app down
            self.error = f"{type(exc).__name__}: {exc}"

    # ----------------------------------------------------------------- loading
    @property
    def usable(self) -> bool:
        return not self.error and bool(self.plugins or self.stage)

    @property
    def items(self) -> list:
        """What the chain runs for this effect: plain effect objects, or one Stage."""
        return [self.stage] if self.stage is not None else list(self.plugins)

    def _load_builtin(self) -> None:
        definition = BUILTINS.get(self.effect.type)
        if definition is None:
            raise EffectError(f"Unknown built-in effect '{self.effect.type}'")
        values = {}
        for spec in definition.params:
            stored = self.effect.params.get(spec.key, spec.default)
            values[spec.key] = min(spec.hi, max(spec.lo, float(stored)))
        if definition.stage is not None:
            self.stage = definition.stage(values)
        else:
            self.plugins, self._targets = definition.build(toolbox(_pedalboard()), values)
        self.effect.params = dict(values)

    # -------------------------------------------------------------- parameters
    def param_infos(self) -> list:
        if self.effect.kind == "builtin":
            definition = BUILTINS.get(self.effect.type)
            if definition is None:
                return []
            return [
                ParamInfo(
                    s.key,
                    s.label,
                    s.lo,
                    s.hi,
                    float(self.effect.params.get(s.key, s.default)),
                    s.unit,
                    default=float(s.default),
                    choices=s.choices,
                )
                for s in definition.params
            ]
        return []

    def _spec(self, key: str) -> Optional[ParamSpec]:
        definition = BUILTINS.get(self.effect.type) if self.effect.kind == "builtin" else None
        return next((s for s in definition.params if s.key == key), None) if definition else None

    def record_param(self, key: str, value: float) -> None:
        """Remember a built-in parameter in the saved settings. Safe to call from the UI thread."""
        spec = self._spec(key)
        if spec is not None:
            value = min(spec.hi, max(spec.lo, float(value)))
            self.effect.params[key] = float(round(value)) if spec.choices else value

    def apply_param(self, key: str, value: float) -> None:
        """Change the live plugin. While audio is running this must happen on the audio thread."""
        if self.effect.kind == "builtin":
            spec = self._spec(key)
            if spec is not None and self.stage is not None:
                self.stage.set(key, min(spec.hi, max(spec.lo, float(value))))
            elif spec is not None and self.plugins and key in self._targets:
                target = self._targets[key]
                for index, attr in target if isinstance(target, list) else [target]:  # (some controls drive two plugins)
                    setattr(self.plugins[index], attr, min(spec.hi, max(spec.lo, float(value))))

    def set_param(self, key: str, value: float) -> None:
        self.record_param(key, value)
        self.apply_param(key, value)

    def capture_state(self) -> None:
        """(Nothing to copy since 0.15.0-beta.13: a built-in effect's settings are saved as they change.)"""


def native_backend() -> str:
    """ "rust" when the built-in effects run in Rust, else "python" (pedalboard's own)."""
    return "rust" if _native_module() is not None else "python"
