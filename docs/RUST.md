# The audio engine and the two programs

Sluice is Rust only (0.15.0-beta.17). Three crates:

- [`rust/sluice_dsp`](../rust/sluice_dsp): the audio engine, a plain Rust library: Sluice's connection to PipeWire, its
  node, the mixing graph, the effects and reducers, and the service (settings, the control socket's rules, app routing,
  updates and their signatures, the report's clean-up, controllers, OBS). Until 0.15.0-beta.16 it was also a Python module.
- [`rust/sluice_app`](../rust/sluice_app): the window (`bin/sluice-window`), Qt Quick through cxx-qt, which runs the engine.
- [`rust/sluice_cli`](../rust/sluice_cli): the command line (`bin/sluice-cli`), everything besides the window, with no Qt.
  It compiles some of the window's source files too (the log, the engine's names, the control socket, the report, the
  updater), so both programs always agree.

The release zip carries both programs ready-built for x86_64 (built on Ubuntu 24.04, so they need glibc 2.39 or newer, and
the window Qt 6.4 or newer). On another CPU or an older system, `install.sh` builds them, which needs Rust, clang, and
PipeWire's and Qt 6's development files (`bash bin/sluice-distro command rust clang pwdev qtdev` prints the packages).

## What runs where

| Part | Where |
|---|---|
| The connection to PipeWire: Sluice's devices, the links, the default devices, the buffer, where each app plays | `pw_control.rs` (pipewire-rs on its own thread), driven by the window's `engine.rs` |
| Sluice's node in PipeWire: its ports, the block callback, timing, dropout counting, the silent-port count | `pw_io.rs` (a `pw_filter` on a real-time thread loop) |
| Mixing: gain ramps, summing, mix fader, peak limiter, meters, NaN guard | `mix.rs`, `graph.rs` |
| Built-in effects: Gain, High-pass, EQ, Compressor, Noise gate, Limiter, De-esser, the voice chain | `native.rs`, `voice.rs` |
| Noise Reducer, Echo Reducer (STFT), and the AI kind | `stft.rs`, `reducers.rs`, `denoise.rs` (the nnnoiseless crate) |
| Room, echo and voice measuring | `room.rs` (the window does not offer it yet: see the road plan) |
| The window, Settings, the tray, widgets, MIDI, OBS, the report, updates | `rust/sluice_app` |
| The setup check, the menu entry, the clean-up, uninstalling | `rust/sluice_cli` |

## How it is checked

`cargo test` in each crate: the engine's effects on real signals (`rust/sluice_dsp/tests/effects.rs`: a gain moves the
level by its decibels, the high-pass takes out rumble, the compressor and the gates act on loud and quiet sound, the
limiters hold their ceilings, nothing turns into NaN), the window's engine, edits, socket, MIDI, OBS, report and updater,
and the command line's parts. `bash scripts/check.sh pipewire` runs the window and the command line against a real,
private PipeWire and WirePlumber (it never touches a desktop's sound): devices, defaults, links, an app moved, the sound
measured at the pretend headphones, the clean-up. Until 0.15.0-beta.16 the Python tests compared every Rust piece with a
Python or pedalboard original; those originals are gone with the Python window.

## Building it

```bash
cd rust/sluice_app && cargo build --release     # the window (qmake6 on the PATH, or QMAKE=/path/to/qmake6)
cd rust/sluice_cli && cargo build --release     # the command line
```

`install.sh` does the same when a folder has no ready-made programs and copies them to `bin/`.

## Real-time notes

The process callback never waits on a lock for long: ports are swapped under a mutex that the callback only `try_lock`s,
and a block that fails is silence, not a stall. Sluice's devices are created by its control connection with
`object.linger=false`, so PipeWire removes them when that connection goes, also when Sluice crashes. `sluice --cleanup`
removes what an older Sluice left behind.

## Not done

A global mute key through the desktop's global-shortcuts portal, and ready-built programs for other CPUs.
