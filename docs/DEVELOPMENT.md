# Developing Sluice

How to run Sluice from a checkout, how the code is laid out and how to publish it. The user guide is the main [README](../README.md).

## Publishing

See [PUBLISHING.md](PUBLISHING.md) for the step-by-step guide. The repository includes continuous
integration, a release workflow and issue templates.

## Running it

Sluice is two Rust programs (0.15.0-beta.17): the window (rust/sluice_app, Qt Quick through cxx-qt) and the command line
(rust/sluice_cli, no Qt), on top of the audio engine (rust/sluice_dsp). Building the window needs Qt 6's development files
(`qt6-base` and `qt6-declarative` on Arch; `qt6-base-dev qt6-declarative-dev` and the `qml6-module-qtquick*` packages on
Debian and Ubuntu), clang and PipeWire's development files (`bash bin/sluice-distro command rust clang pwdev qtdev` prints
the command for your distribution).

```bash
bash scripts/check.sh                                     # every check GitHub runs (the Rust code, the window drawn, the script tests)
cd rust/sluice_app && cargo build                         # the window (qmake6 must be on the PATH, or set QMAKE)
target/debug/sluice-window --demo                         # the demo mixer: no sound, nothing saved
SLUICE_SNAPSHOT=out.png target/debug/sluice-window --demo --look clean --glass 1   # one picture, then quit
cd ../sluice_cli && cargo build && target/debug/sluice-cli --help                  # the command line
bash tests/run.sh                                         # the script tests (installer, uninstaller, menu entry, get.sh...)
bash tools/test-window.sh                                 # every part of the window in every look, no QML error
bash tools/measure-cpu.sh                                 # processor time and memory, window open and hidden (compare versions;
                                                          # SLUICE_MEASURE_SET="smoothness=light" to compare settings)
bash scripts/check.sh pipewire                            # both programs against a private PipeWire it starts (never your desktop's)
```

| Where | What |
|---|---|
| `rust/sluice_dsp/src` | the audio engine: the PipeWire node (`pw_io.rs`) and control connection (`pw_control.rs`), the mixing graph, the effects (`native.rs`, `voice.rs`), the reducers, and the service (`service/`: settings, the control socket's rules, app routing, updates and signatures, the report's clean-up, controllers, OBS) |
| `rust/sluice_app/src` | the window's program: `main.rs` (start-up, one Sluice at a time, updates going in), `mixer.rs` (what QML calls; its parts by area in `mixer/`: the control socket and the pulse, OBS and apps, effects and measuring, the report, updates and files), `engine.rs` (the devices, the defaults, the gains, the meters; its parts in `engine/`: `settings.rs`, `links.rs`, `apps.rs` for moving apps and what OBS records, `giveback.rs`), `paths.rs` (where Sluice keeps things, shared with the command line), `chain.rs` (each channel's effects), `edit.rs` (every change to the settings), `control.rs` (the socket and `sluice ctl`), `midi.rs`, `obs.rs`, `report.rs`, `update.rs`, `log.rs`, `measure.rs` (Measure my room, its echo, the voice level), `appsetup.rs` (Set up your apps), `health.rs` (Audio health: crackles and the delay to suggest), `catalog.rs` (installed programs and Steam games), `presets.rs` (Room, Voice style and your presets) |
| `rust/sluice_app/qml` | the window, drawn: `Main.qml`, `Theme.qml` (the looks' colours), `Backdrop.qml` (each look's background, and Glass's picture and frost), `Panel.qml` (the cards: shadow, light, Glass's frost and rim, in one drawing), the dials, `SluiceDialog.qml` (every popup's frame), Settings (`SettingsWindow.qml`, drawn by `SettingsPlain.qml`, with `LookCard.qml` for the pictures of the looks), Help (`HelpPanel.qml`), the dial readouts (`Readout.qml`) |
| `rust/sluice_cli/src` | the command line: `main.rs` (the options), `desktop.rs` (the menu entry, the start script, login), `diagnose.rs` (the setup check), `uninstall.rs`; it compiles the window's `log`, `chain`, `edit`, `engine`, `control`, `report` and `update` files too, so both programs agree |
| `bin/sluice` | the command: sends each command to the window or the command line |
| `bin/sluice-distro` | the distribution's family and package names (the installer and both programs use it) |
| `sluice/` | the version (`__init__.py`, which every updater and installer reads: not code), and the data the program shows (pictures, fonts, the changelog: the newest five versions, written by `python3 tools/check-version.py --write-changelog`) |
| `tools/` | developer tools: the release scripts, `check-version.py`, `make-logo.py` (draws with PySide6), the window's and the command line's tests against PipeWire |
| `tests/` | the script tests (`tests/run.sh` runs every `test_*` function in `tests/test-*.sh`, each with its own pretend home folder) |

**Drawing in the window** (0.15.0-beta.24, from what was measured and what broke):
- Never use a Canvas's `shadowBlur`: with it, opening a popup or a second window made Qt lay the window out forever (100%
  of a processor in `polishItems`). Shadows are drawn by hand, the shape filled a few times, larger and fainter.
- A Canvas keeps a picture as big as itself, even hidden, and `canvasSize` does not change that. Keep canvases the size
  of what they draw (a soft gradient can be drawn small and stretched with a `Scale`), and draw lines and plain fills
  with Rectangles.
- Glass's frost is blurred once in C++ (`sluice_frost_picture` in `app.cpp`, through `mixer.frost_picture`): the picture
  at 480 pixels wide, three box blurs, kept as `~/.cache/sluice/frost-<hash>-<radius>.png`. Each panel draws its part of
  it, so nothing is blurred live.
- The fonts in `sluice/data/fonts` are cut down to the characters Sluice shows (Latin, Greek, punctuation, arrows,
  shapes) with fontTools; the four weights used are kept (see docs/THIRD-PARTY.md).

## Tests

- Each crate's own tests (`cargo test`): the engine's effects on real signals (`rust/sluice_dsp/tests/effects.rs`), the
  window's engine, edits, control socket, MIDI, OBS, report and updater, the command line's menu entry and setup check.
- `tools/test-window.sh` draws every part of the window in every look and fails on any QML error (scripts/check.sh also
  runs it on the newer Qt PySide6 carries, when PySide6 is installed).
- `tests/run.sh`: the installer, the uninstaller, the menu entry and its start script, the `sluice` command, get.sh with
  no Python on the PATH, the distribution list and the release
  rules (one *What's new*, the version everywhere, a licence line in every file).
- `scripts/check.sh pipewire`: the window and the command line against a real, private PipeWire.

## Publishing a release

The tag is always made from the version in the code, so the two can never disagree.

1. `tools/release.sh --set 0.13.0` sets the version in `sluice/__init__.py` and `pyproject.toml` and starts a `## 0.13.0` section in
   both changelogs. Write that section in `CHANGELOG.md`, run `python3 tools/check-version.py --write-changelog` (it writes `sluice/data/CHANGELOG.md`, the newest sections the app carries), run the tests, commit and push.
   (On every push GitHub checks that the version files and the changelogs agree, so a mistake shows up here, not at release.)
2. Release it, either way:
   - **On GitHub:** *Actions > Release > Run workflow*. No tag to type: it reads the version, checks everything and makes the tag.
   - **From a terminal:** `tools/release.sh`. It checks the same things, that everything is committed and pushed, and that the
     tag is new, then pushes the tag.

GitHub then builds `sluice-v<version>.zip` and `sluice-v<version>.zip.sha256` (the names `get.sh` and the in-app updater look
for) and publishes the release with its notes from the changelog. Do not make the tag by hand or in GitHub's *Draft a new
release* page: a tag that does not match the code is refused, with what to do instead.

**Stable and Beta.** A version with a test part (`0.13.0-beta.1`, `1.0.0-rc.1`) is a test version: the workflow marks it a
pre-release, and only the Beta channel and `get.sh --beta` take it. Every other version is a normal release that everyone gets.
Versions sort as people mean them: `0.13.0-beta.1` < `0.13.0-beta.2` < `0.13.0-rc.1` < `0.13.0`.

`python3 tools/check-version.py` runs the version checks on their own (a developer tool; Sluice itself has no Python). `tools/make-release.sh` builds the same two files locally, to try
an install before releasing; `get.sh` can be tried against a local feed with `SLUICE_RELEASES_URL=file:///path/releases.json bash
get.sh` (a JSON list in the shape of GitHub's releases API; `tests/test-get.sh` builds one).
