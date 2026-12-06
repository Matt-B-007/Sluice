# The audio engine

Sluice is Python for everything people see and change, and Rust for the audio work that has to be quick and steady, and
(0.15.0) for its connection to PipeWire. The Rust part is the `sluice_dsp` extension in [`rust/sluice_dsp`](../rust/sluice_dsp).

**From 0.15.0 the engine is needed**: it is how Sluice talks to PipeWire (no JACK library, no PulseAudio modules, no pw-link).
The release zip carries it ready-built for x86_64 (`engine/sluice_dsp-<version>-cp310-abi3-linux_x86_64.whl`, one file for
every Python from 3.10); `install.sh` and Sluice itself put it in (`python -m sluice.engine_install`). On another CPU it is built
from `rust/`, which needs Rust, clang and PipeWire's development files (`libpipewire-0.3-dev` on Debian and Ubuntu,
`pipewire` on Arch, `pipewire-devel` on Fedora and openSUSE).

## What runs where

| Part | Where |
|---|---|
| The connection to PipeWire: Sluice's devices, the links, the default devices, the buffer, where each app plays | Rust (`pw_control.rs`, pipewire-rs on its own thread) |
| Sluice's node in PipeWire: its ports, the block callback, timing, dropout counting | Rust (`pw_io.rs`, a `pw_filter` on a real-time thread loop) |
| Mixing: gain ramps, summing, mix fader, peak limiter, meters, NaN guard | Rust (`mix.rs`); numpy (`dsp.py`) as the reference |
| Built-in effects: Gain, High-pass, EQ, Compressor, Noise gate, Limiter, De-esser | Rust (`native.rs`, `voice.rs`); pedalboard and `voicefx.py` as the reference (pedalboard: tests only since 0.15.0-beta.13) |
| Noise Reducer, Echo Reducer (STFT) | Rust (`stft.rs`, `reducers.rs`); Python (`spectral.py`) as the reference |
| Room, echo and voice measuring | Rust (`room.rs`); numpy (`room.py`) as the reference |
| The Noise Reducer's AI kind (0.15.0-beta.13) | Rust (`denoise.rs`, the nnnoiseless crate); no Python twin |
| Interface, settings, presets, model, control and MIDI, self-update, logs, bug report, uninstall | Python |

While every chain on every channel is one of Sluice's own effects, the Rust graph mixes the blocks without Python. The
Effects window's live view and Measure my room make the node call the Python mixing graph for those blocks.

## Switches

- `SLUICE_NO_RUST=1`: use the Python versions of the effects, reducers, mixing and measuring (to compare, or to rule them out
  while hunting a problem). The PipeWire connection is always Rust.
- `SLUICE_NO_RUST_EFFECTS=1`, `SLUICE_NO_RUST_MIX=1`, `SLUICE_NO_RUST_ROOM=1`: one part at a time.
- `sluice --diagnose` has an *Audio parts* line that says which parts run in Rust.

## How it is checked

`tests/test_rust_*.py` compare every Rust DSP piece with the Python or pedalboard original on the same input (within float
rounding), and the whole voice chain with and without Rust. `tests/test_pipewire_backend.py` runs Sluice's PipeWire system
against a pretend connection; `tests/test_real_pipewire.py` runs it, the node and the engine against a real PipeWire and
WirePlumber (`bash scripts/check.sh pipewire` starts a private one; it never touches a desktop's sound). The full test suite
also runs with `SLUICE_NO_RUST=1`. Run `python tools/rust_check.py` for the comparison numbers.

## Building it

`python -m sluice.engine_install --force` inside Sluice's environment puts in the ready-built one when it fits, else builds it.
By hand: `pip install maturin && cd rust/sluice_dsp && maturin develop --release`. The release workflow builds the wheel with
`maturin build --release --compatibility linux` on Ubuntu 24.04 (so it needs glibc 2.39 or newer; older systems build it).

## Real-time notes

The process callback never waits on a lock for long: ports are swapped under a mutex that the callback only `try_lock`s, a
block that fails is silence, not a stall, and a Python exception in the mixing graph turns into silence plus an error message,
never a crash. Sluice's devices are created by its control connection with `object.linger=false`, so PipeWire removes them
when that connection goes, also when Sluice crashes.

## Not done

A global mute key through the desktop's global-shortcuts portal, ready-built engines for other CPUs, and moving the
rest of Sluice (settings, app routing, OBS, updates, reports, controllers) from Python into a Rust service.
