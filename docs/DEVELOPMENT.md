# Developing Sluice

How Sluice is built, how the code is laid out and how it is checked. The user guide is the main [README](../README.md);
releasing is in [RELEASING.md](../RELEASING.md). (0.15.0-beta.29: what docs/RUST.md said is here now.)

## The three crates

Sluice is Rust only (0.15.0-beta.17):

- [`rust/sluice_dsp`](../rust/sluice_dsp): the audio engine, a plain Rust library: Sluice's connection to PipeWire, its
  node, the mixing graph, the effects and reducers, and the service (settings, the control socket's rules, app routing,
  updates and their signatures, the report's clean-up, OBS).
- [`rust/sluice_app`](../rust/sluice_app): the window (`bin/sluice-window`), Qt Quick through cxx-qt, which runs the engine.
- [`rust/sluice_cli`](../rust/sluice_cli): the command line (`bin/sluice-cli`), everything besides the window, with no Qt.
  It compiles some of the window's source files too (the log, the engine's names, the control socket, the report, the
  updater), so both programs always agree.

The release zip carries both programs ready-built for x86_64 (built on Ubuntu 24.04, so they need glibc 2.39 or newer, and
the window Qt 6.4 or newer). On another CPU or an older system, `install.sh` builds them, which needs Rust, clang, and
PipeWire's and Qt 6's development files (`bash bin/sluice-distro command rust clang pwdev qtdev` prints the packages).

## Running it

```bash
bash scripts/check.sh                                     # every check GitHub runs (the Rust code, the window drawn, the script tests)
cd rust/sluice_app && cargo build                         # the window (qmake6 must be on the PATH, or set QMAKE)
target/debug/sluice-window --demo                         # the demo mixer: no sound, nothing saved
SLUICE_SNAPSHOT=out.png SLUICE_SNAPSHOT_VIEW=settings1 target/debug/sluice-window --demo   # one picture (a view: settings1 to settings6, tune, channel, search, menu, add, firstrun, @760x480…), then quit
cd ../sluice_cli && cargo build && target/debug/sluice-cli --help                  # the command line
bash tests/run.sh                                         # the script tests (installer, uninstaller, menu entry, get.sh...)
bash tools/test-window.sh                                 # every part of the window, at every size, no QML error
bash tools/test-robot.sh                                  # the robot: presses every button, moves every slider
bash tools/measure-cpu.sh                                 # processor time and memory, window open and hidden (compare versions;
                                                          # SLUICE_MEASURE_SET="reduce_effects=true" to compare settings)
bash scripts/check.sh pipewire                            # both programs against a private PipeWire it starts (never your desktop's)
```

`cargo fmt` in each crate lays the Rust out the way the check expects; `ruff format tools` does the developer tools'
Python (its settings are in `ruff.toml`; versions are pinned in `scripts/tool-versions` and each crate's
`rust-toolchain.toml`).

## What runs where

| Part | Where |
|---|---|
| The connection to PipeWire: Sluice's devices, the links, the default devices, the buffer, where each app plays | `pw_control.rs` (pipewire-rs on its own thread), driven by the window's `engine.rs` |
| Sluice's node in PipeWire: its ports, the block callback, timing, dropout counting, the silent-port count | `pw_io.rs` (a `pw_filter` on a real-time thread loop) |
| Mixing: gain ramps, summing, mix fader, peak limiter, meters, NaN guard | `mix.rs`, `graph.rs` |
| Built-in effects: Gain, High-pass, EQ, Compressor, Noise gate, Limiter, De-esser, the voice chain | `native.rs`, `voice.rs` |
| Noise Reducer, Echo Reducer (STFT), and the AI kind | `stft.rs`, `reducers.rs`, `denoise.rs` (the nnnoiseless crate) |
| The window, Settings, the tray, OBS, the report, updates | `rust/sluice_app` |
| The setup check, the menu entry, the clean-up, uninstalling | `rust/sluice_cli` |

| Where | What |
|---|---|
| `rust/sluice_dsp/src` | the audio engine (above), and the service (`service/`: `settings.rs` reads, checks and saves the settings and their backups, `control.rs` the control socket's rules, `routing.rs`, `updates.rs` with the signatures, `redact.rs` the report's clean-up, `obs.rs`) |
| `rust/sluice_app/src` | the window's program: `main.rs` (start-up, one Sluice at a time, updates going in), `mixer.rs` (what QML calls; its parts by area in `mixer/`: the control socket and the pulse, OBS and apps, effects and measuring, the report, updates and files), `engine.rs` (the devices, the defaults, the gains, the meters, lowering music while you talk; its parts in `engine/`: `settings.rs`, `links.rs`, `apps.rs` for moving apps and what OBS records, `giveback.rs`), `paths.rs`, `chain.rs` (each channel's effects), `edit.rs` (every change to the settings), `control.rs` (the socket and `sluice ctl`), `obs.rs`, `report.rs`, `update.rs`, `log.rs`, `measure.rs` (Tune my mic: the room, its echo, the voice level), `appsetup.rs` (Set up your apps), `health.rs` (Audio health), `catalog.rs` (installed programs, and the games of Steam, Epic, Lutris and Bottles), `presets.rs` (the voice preset and your presets), `fresh.json` (a new Sluice's settings) and `demo.json` |
| `rust/sluice_app/qml` | the window, drawn (0.16.0-beta.10): `Main.qml` (what is shown, the levels while they are held, the search's list, the messages), `Theme.qml` (the colours and fonts), `TopBar.qml` and `StatusBar.qml`; `MixerPage.qml` with a `Strip.qml` for each channel, `RowPage.qml` (a narrow window), `Fader.qml`, `LevelNumber.qml` and `MutePair.qml`; `SidePanel.qml` with `MicPanel.qml`, `ChannelPanel.qml` or `OutputPanel.qml`; `FineTune.qml`; `SettingsPage.qml` with its `SettingRow.qml`s; `SearchBox.qml`, `OnAirPanel.qml`, `Notice.qml`, `ChannelMenu.qml`, `FirstRun.qml`; `SluiceDialog.qml` (every dialog's frame) |
| `rust/sluice_cli/src` | the command line: `main.rs` (the options), `desktop.rs` (the menu entry, the start script, login), `diagnose.rs` (the setup check), `uninstall.rs` |
| `bin/sluice` | the command: sends each command to the window or the command line |
| `bin/sluice-distro` | whether this is CachyOS, and the package names (the installer and both programs use it) |
| `sluice/` | the version (`__init__.py`, the one place it is written, which every updater and installer reads: not code), and the data the program shows (pictures, fonts, the newest sections of the changelog) |
| `tools/` | developer tools: `release.sh`, `check-version.py`, `make-logo.py` (the logo, from `logo.py`; draws with PySide6), `make-fonts.py` (the letters and the icons), `aur-update.sh`, the window's and the command line's tests against PipeWire |
| `tests/` | the script tests (`tests/run.sh` runs every `test_*` function in `tests/test-*.sh`, each with its own pretend home folder) |

## Drawing in the window

(0.15.0-beta.24, from what was measured and what broke)

- Never use a Canvas's `shadowBlur`: with it, opening a popup or a second window made Qt lay the window out forever (100%
  of a processor in `polishItems`). Shadows are drawn by hand, the shape filled a few times, larger and fainter.
- A Canvas keeps a picture as big as itself, even hidden, and `canvasSize` does not change that. Keep canvases the size
  of what they draw, and draw lines and plain fills with Rectangles.
- A meter is plain Rectangles: the sound is one whose height changes, and the gaps that make it blocks are one small picture
  repeated over it (`gaps.png`), so nothing is drawn anew as it moves (`Fader.qml`; the rings before were Canvases).
  `MeterFall.qml` is how it rises and falls.
- An icon is a letter of Sluice's own icon font (`Icon.qml`). To add one, put its Lucide name at the end of the list in
  `tools/make-fonts.py` and run it.
- The fonts in `sluice/data/fonts` have names of their own ("Sluice Sans", "Sluice Icons", "Sluice Mono"), given by
  `tools/make-fonts.py`, so Qt never mixes them up with the same fonts installed on the computer (see
  docs/THIRD-PARTY.md).

## Real-time notes

The process callback never waits on a lock for long: ports are swapped under a mutex that the callback only `try_lock`s,
and a block that fails is silence, not a stall. Sluice's devices are created by its control connection with
`object.linger=false`, so PipeWire removes them when that connection goes, also when Sluice crashes. `sluice --cleanup`
removes what an older Sluice left behind.

## How it is checked

- Each crate's own tests (`cargo test`): the engine's effects on real signals (`rust/sluice_dsp/tests/effects.rs`: a
  gain moves the level by its decibels, the high-pass takes out rumble, the compressor and the gates act on loud and quiet
  sound, the limiters hold their ceilings, nothing turns into NaN), the settings check, the window's engine, edits,
  control socket, OBS, report and updater, the command line's menu entry and setup check.
- `tools/test-window.sh` draws every part of the window (and the window at each of its sizes, down to the smallest) and
  fails on any QML error, and on "Sluice layout Error:", which the window writes when first run does not fit.
- `tools/test-robot.sh` (0.16.0-beta.2) uses the window as a person would: with `SLUICE_TEST_ROBOT=1` the window itself
  (`app.cpp`, the robot) presses every button it shows and every button that opens, drags the sliders, scrolls, types into
  and resets each level, types into each field and presses the shortcuts, on some 30 screens of the demo. It fails on any QML
  error and on its checks (`ROBOT: CHECK … FAIL`): Enter closes the typing box, a level does not jump to where it is
  pressed, Escape closes Fine-tune, the wheel leaves a slider not chosen alone, M, B and L act on the chosen channel, the
  search finds every setting and opens the right section. Each action is printed first (`ROBOT: click …`), so an
  error can be traced to it. It never presses Quit, Uninstall, an update, Go back or Restart. The screens run side by side
  (up to 4), each within 300 seconds, and the time of each is printed; `SLUICE_ROBOT_PACE=2` doubles its waits on a slow
  computer. The window's own view code
  (`applySnapView` in `Main.qml`) is what opens each screen, for the pictures and for the robot.
- `tests/run.sh`: the installer, the uninstaller, the menu entry and its start script, the `sluice` command, get.sh with
  no Python on the PATH, the package list and the release rules (one *What's new*, the version everywhere, a licence
  line in every file).
- `scripts/check.sh pipewire`: the window and the command line against a real, private PipeWire and WirePlumber (it
  never touches a desktop's sound): devices, defaults, links, an app moved, the sound measured at the pretend headphones,
  the clean-up.

`scripts/check.sh` is the only place checks live: GitHub's workflows call it and nothing else, so a run that passes here
passes there. It first lists every missing tool with the command that installs it (exit 3), then runs the checks (exit 1 if
one fails, 0 if all pass).

`get.sh` can be tried against a local feed with `SLUICE_RELEASES_URL=file:///path/releases.json bash get.sh` (a JSON list
in the shape of GitHub's releases API; `tests/test-get.sh` builds one).

## Not done

A global mute key through the desktop's global-shortcuts portal, and ready-built programs for other CPUs.
