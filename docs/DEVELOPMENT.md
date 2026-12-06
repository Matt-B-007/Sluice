# Developing Sluice

How to run Sluice from a checkout, how the code is laid out and how to publish it. The user guide is the main [README](../README.md).

## Publishing

See [PUBLISHING.md](PUBLISHING.md) for the step-by-step guide. The repository includes continuous
integration, a release workflow and issue templates.

## Running it

```bash
pip install -e ".[dev]"
python -m sluice.engine_install                           # the audio engine (built from rust/ in a checkout: Rust, clang, PipeWire's headers)
pytest                                                    # more than 1,000 tests, no audio server needed
bash scripts/check.sh pipewire                            # Sluice against a private PipeWire it starts (never your desktop's)
QT_QPA_PLATFORM=offscreen sluice --demo --screenshot out.png
```

| File | Role |
|---|---|
| `sluice/model.py` | channels, mixes, gain/mute/link logic, saving (no Qt, no audio) |
| `sluice/dsp.py` | the real-time mixing graph and limiter |
| `sluice/effects.py` | built-in effects (the Rust engine has each; pedalboard is only the tests' reference) |
| `sluice/audio_io.py` | 0.15.0: Sluice's PipeWire node (`PipeWireIO`, around the engine's `PwEngine`), plus a synthetic one for demo and tests |
| `sluice/pipewire.py` | 0.15.0: Sluice's PipeWire system: its devices, the defaults, the buffer, WirePlumber's memory, apps, recorders, the links |
| `sluice/linker.py`, `sluice/backend.py` | what a linker and an audio system offer the engine, and the pretend ones for the demo and the tests |
| `sluice/engine_install.py`, `sluice/requirements.py` | 0.15.0: putting the ready-built engine in (and back on going back a version); what must be there to start |
| `sluice/doubled.py` | 0.15.0: the doubled-audio check (OBS recording Broadcast and a part of it again; 0.15.0-beta.3: OBS hearing itself, OBS recording Desktop only) |
| `sluice/autoroute.py` | 0.15.0-beta.3: what Sluice sets up in other apps' recordings (OBS's Desktop Audio to the feed, voice apps to Sluice: Mic) |
| `sluice/app_setup.py` | 0.15.0-beta.4: what Settings › Set up your apps shows: the problems at the top and a card per app (steps, live checks) |
| `sluice/ui_appsetup.py` | 0.15.0-beta.4: that page, drawn |
| `sluice/app_status.py` | 0.15.0-beta.3: "Your apps now" in Settings › Set up your apps: each app's setup in words |
| `sluice/ui_before.py` | 0.15.0: the "Before Sluice can start" screen |
| `sluice/engine.py` | keeps everything above in sync with the model |
| `sluice/__main__.py`, `sluice/__init__.py` | start-up, the command-line flags, the version |
| `sluice/ui.py` | the one place the rest of Sluice imports the window and its parts from (it re-exports the five modules below) |
| `sluice/ui_base.py` | sizes, names, small helpers and small widgets (typed-value boxes, double-click-reset sliders) shared by the cards |
| `sluice/ui_meters.py` | the level meter, the fader with its taper, the source picture and the Nexus ring |
| `sluice/ui_channel.py`, `sluice/ui_mix.py` | the old channel and mix cards (hidden; the console drives the same calls through them) |
| `sluice/ui_window.py` | the main window: the top bar, the layouts, the meter timer, saving |
| `sluice/ui_menus.py`, `ui_themes.py`, `ui_tray.py`, `ui_updating.py` | parts of the main window: the menus, the themes, the tray icon and updating in place (`MainWindow` inherits them) |
| `sluice/ui_settings.py` | the Settings window (bound to the same actions as the menus) |
| `sluice/depth.py` | depth colours worked out from any theme: keys, glass, shadows, grooves, trays, channel colours on light themes |
| `sluice/ui_console.py`, `ui_dial.py`, `ui_readouts.py`, `ui_hud.py` | 0.14.0: the console (the only layout): the channel cards, the master and the you band; the dial; the sixteen readouts; the drawing kit (panels, buttons, colours, accents) |
| `sluice/ui_fxgraph.py`, `ui_popover.py`, `ui_appearance.py` | the Effects graph, the On Air panel, and Settings › Appearance (accent and readouts) |
| `sluice/skin_tile.py`, `ui_tile_paint.py`, `skin_calm.py`, `depth.py` | colours and painting helpers from the skins of 0.13, still used by the hidden old cards and the desktop widgets (the rest of the old looks was removed in 0.14.0-beta.2) |
| `sluice/ui_dialog.py` | Sluice's message window and the panels that drop from a card (0.12.2) |
| `sluice/ui_widgets.py`, `sluice/desktop_place.py` | the desktop widgets, and where they go (snapping, a place per screen, KDE layer-shell, the KWin rule) |
| `sluice/ui_mini.py` | the compact list |
| `sluice/ui_effects.py` | the Effects window |
| `sluice/apps.py`, `sluice/ui_apps.py` | the installed apps and games list, and its picker |
| `sluice/control_socket.py` | `sluice ctl` and the control socket |
| `sluice/midi.py`, `sluice/ui_controllers.py` | MIDI input, bindings, and the controllers page (Settings › Controllers) |
| `sluice/diagnose.py` | `--diagnose` |
| `sluice/distro.py` | per-distribution package names |
| `sluice/launcher.py` | the applications-menu launcher, start-at-login entry and icons |
| `sluice/update_check.py` | the *Check for updates* request |
| `sluice/whatsnew.py`, `sluice/ui_whatsnew.py`, `sluice/data/CHANGELOG.md` | release notes: reading them, the What's new window, and the copy of `CHANGELOG.md` that ships inside the package |
| `sluice/spectral.py` | the Echo Reducer and Noise Reducer (spectral processing, numpy only) |
| `sluice/presets.py` | the built-in and your own effect presets |
| `sluice/reconnect.py` | waiting for the audio server and restarting Sluice after it was restarted |
| `sluice/room.py`, `sluice/ui_room.py` | *Measure my room* and *Check my voice level*: the analysis and its windows |
| `sluice/themes.py` | the style sheet and its colours (0.14.0: `console_colors` for each accent; the old themes are no longer offered) |
| `tools/` | `start-test-pipewire.sh` (a private PipeWire for `scripts/check.sh pipewire`), `benchmark.py` (CPU and memory), `tune_room.py` (how the effect defaults were chosen), `tune_reducers.py` (scores the two reducers; needs `pystoi` and `espeakng-loader`), `set-github-repo.sh` (fills in your GitHub name) |
| `sluice/logs.py`, `sluice/report.py` | the log files, crash hooks and `--report` |

## Tests

The tests are named by what they check (for example `test_theme_depth.py`, `test_settings_window.py`, `test_drawing_budget.py`), not by the
version that added them. A few to know about:

- `test_console.py` covers the console: the cards, the dials, the readouts, the accents, the effects graph and the tray popover.
- `test_window_sizing.py` checks the minimum window size, resizing, the bug report's window lines and the desktop widgets; `test_console.py` sweeps sizes for sideways scrolling.
- `test_drawing_budget.py` keeps a meter update under 1.5 ms in every look (scaled for slower machines).

Run them one Python version at a time on a small machine: the window tests use a fair amount of memory.


## Publishing a release

The tag is always made from the version in the code, so the two can never disagree.

1. `tools/release.sh --set 0.13.0` sets the version in `sluice/__init__.py` and `pyproject.toml` and starts a `## 0.13.0` section in
   both changelogs. Write that section in `CHANGELOG.md`, copy it to `sluice/data/CHANGELOG.md`, run the tests, commit and push.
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

`python3 tools/check-version.py` runs the checks on their own. `tools/make-release.sh` builds the same two files locally, to try
an install before releasing; `get.sh` can be tried against a local feed with `SLUICE_RELEASES_URL=file:///path/releases.json bash
get.sh` (a JSON list in the shape of GitHub's releases API; `tests/test_get_and_channels.py` builds one).
