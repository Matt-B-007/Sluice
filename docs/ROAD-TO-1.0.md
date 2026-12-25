# The road to Sluice 1.0

What has to be true before Sluice is called 1.0, and where each item stands. Tick an item off by changing `[ ]` to `[x]`
and writing the date or version beside it.

The plan: test versions (`0.16.0-beta.N`) until the items marked *before rc.1* are done, then `1.0.0-rc.1` with **no new
features**, only fixes. When a release candidate has gone about **two weeks without a serious bug**, it becomes `1.0.0`
unchanged.

**CachyOS only** (decided 2026-12-23, 0.16.0-beta.8). Sluice 1.0 is for CachyOS. Other systems can come back later: the
package lists and the automatic runs on Debian, Fedora and openSUSE are in the history, before 0.16.0-beta.8.

## Before rc.1

### Tested on CachyOS
Today Sluice is used day to day on one computer: CachyOS, KDE Plasma on Wayland, PipeWire 1.6, WirePlumber 0.5, an Elgato
Wave XLR Pro. A report (`sluice --report`) from each of these, with nothing serious wrong, ticks it off.
[TESTING.md](TESTING.md) is the page to send testers.

- [x] KDE, Wayland (the development computer)
- [ ] A computer without an Elgato interface (a plain USB microphone or headset)
- [ ] A Stream Deck
- [ ] A recording device on a channel other than Mic (a capture card, a second microphone)
- [ ] The game lists of the real Heroic (Epic), Lutris and Bottles (back since 0.16.0-beta.10; so far only tested on files
  made in their formats)

### This round
- [x] Muting the microphone on the stream mutes it in OBS (0.16.0-beta.8)
- [x] The new look, on every screen, with a mute for You and one for Stream on every channel (0.16.0-beta.10)
- [x] A search for bugs and gaps through every button, screen and setting, long runs, and things unplugged while in use
  (0.16.0-beta.12)
- [x] Every screen looked at as someone using it, also when something is waiting, missing or wrong (0.16.0-beta.13)

### Installs like any other app
- [x] The one-command install (`get.sh`) and the release zip (`install.sh`)
- [x] An Arch package in the repository (`packaging/aur`), built from source (0.15.0-beta.12)
- [ ] The Arch package published on the AUR, and installed from there on a clean system ([RELEASING.md](../RELEASING.md));
  until then the README does not name it

### The rewrite
- [x] Sluice is Rust only, with a Qt Quick window (0.15.0-beta.13 to beta.24; the steps are in the changelog)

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
- [x] Screenshots that match this version (0.16.0-beta.10: the new look)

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
