# The road to Sluice 1.0

What has to be true before Sluice is called 1.0, and where each item stands. Tick an item off by changing `[ ]` to `[x]`
and writing the date or version beside it.

The plan: test versions (`0.15.0-beta.N`) until the items marked *before rc.1* are done, then `1.0.0-rc.1` with **no new
features**, only fixes. When a release candidate has gone about **two weeks without a serious bug**, it becomes `1.0.0`
unchanged.

## Before rc.1

### Tested on more than one computer
Today Sluice is used day to day on one computer: CachyOS, KDE Plasma on Wayland, PipeWire 1.6, WirePlumber 0.5, an Elgato
Wave XLR Pro. A report (`sluice --report`) from each of these, with nothing serious wrong, ticks it off.
[TESTING.md](TESTING.md) is the page to send testers.

- [x] Arch-based, KDE, Wayland (CachyOS: the development computer)
- [ ] Fedora (GNOME, Wayland)
- [ ] Ubuntu or Linux Mint (22.04 or newer)
- [ ] An X11 session (any distribution)
- [ ] A computer without an Elgato interface (a plain USB microphone or headset)
- [ ] Controllers: a Stream Deck or a MIDI controller
- [ ] A recording device on a channel other than Mic (a capture card, a second microphone)

### Installs like any other app
- [x] The one-command install (`get.sh`) and the release zip (`install.sh`)
- [x] An Arch package in the repository (`packaging/aur`), built from source (0.15.0-beta.12)
- [ ] The Arch package published on the AUR, and installed from there on a clean system ([PUBLISHING.md](PUBLISHING.md))

### The rewrite (decided 2026-12-06: before 1.0)
- [x] VST3 plugins no longer loaded; every effect runs in the Rust engine; pedalboard only for the tests (0.15.0-beta.13)
- [x] A de-esser and AI noise removal built in (0.15.0-beta.13)
- [x] The beta.13 reports fixed: flicker when OBS closes, CPU with the window open, the focus ring (0.15.0-beta.14)
- [x] Sluice's inner workings (settings, app routing, OBS, updates, reports, controllers) moved from Python into a Rust
  service, with the current window on top and the current tests run against it (0.15.0-beta.15; the Python versions stay
  as the fallback until the new window)
- [x] The new look in both looks: Blender-rendered depth for the dials, silver touches, rendered Clean backgrounds, the
  voice chain's IN/OUT bar, and a new logo (0.15.0-beta.16)
- [x] A new Qt Quick window, hosted by Rust, in both looks, with the engine,
  tray, widgets, control socket, MIDI, OBS, report and updates; Python out of the window (0.15.0-beta.16)
- [x] Rust only (0.15.0-beta.17): the helper commands in a Rust command-line program (bin/sluice-cli), the Python window
  and its fallback dropped, install.sh and the AUR package without Python, the tests written again for the Rust programs
  and the scripts (a few lines of Python stay as a bridge for copies installed before; they go in a later version)
- [x] What the Python window had, in the Rust one: the buffer, smoothness, accent colours, your own background, export,
  import and restore, Measure my room (noise and echo), Check my voice level, Set up your apps with OBS and voice apps
  setting themselves up, Skip this version, and the rest of the menus (0.15.0-beta.17)
- [x] The Console look's sixteen dial readout styles in the Rust window (beta.17)
- [ ] The bridge removed (the version after most copies have updated past 0.15.0-beta.17)
- [x] Back in the Rust window (beta.21; the Python window had them): the searchable *App or game* list with installed programs and
      Steam games; the Effects window's *Room* and *Voice style* choices, *My presets*, *Hear my original microphone* and
      *Compare*; OBS sources' levels and *Give OBS a channel*; *Undo* for a voice app switched to Sluice: Mic; the warning
      when OBS records something twice; KDE's layer-shell for desktop widgets; a notice for a plugin that was taken off
- [ ] The beta.19 Settings, Help panel, Audio health and tray icon confirmed on KDE by a tester

### Decided
- [ ] The license for 1.0 (today: GPL-3.0-or-later; versions already released stay under it)
- [ ] The name "Sluice" is free to use for this (a search for other audio software with the name)

### Settled for long use
- [x] Settings from older versions carry forward (every version since 0.10 reads the one before)
- [x] Updates are signed (minisign, two keys) and checked before they are installed
- [x] Going back a version, in one click
- [x] No native crash in 10 or more sessions in a row on the development computer (beta.10 report: 11)
- [x] The tests do not depend on timing (the Python suite was checked with garbage collection very often and switched off,
  0.15.0-beta.11; since 0.15.0-beta.17 the tests are Rust and shell, and the drawing budget is measured in CPU time)

### Readable
- [x] The README says what Sluice is, how to install it and how to use it; the history is in the changelog
  (0.15.0-beta.12)
- [x] Screenshots of both looks that match this version (0.15.0-beta.12)

## During the release candidates (no new features)
- [ ] `1.0.0-rc.1` released
- [ ] Two weeks of use without a serious bug (a crash, lost settings, broken audio, a stream that goes silent)
- [ ] Every report from testers answered: fixed, or written down under *Known limitations* in the README

## 1.0.0
- [ ] The last release candidate, released again as `1.0.0` with nothing changed but the version
- [ ] The README's *Status* section and the "Beta" note at its top say 1.0
- [ ] The update channel's *Stable* setting offers 1.0.0

## After 1.0 (not needed for it)
The roadmap in the README: a gate and reducers that keep adjusting themselves, a global mute key inside Sluice, per-app
volume inside a channel, auto-assigning apps by rules. Each is a 1.1 or 1.2, not a reason to wait.
