# Changelog

## 0.15.0-beta.29
**Every screen clicked through, and simpler** (a click-through of every button and screen in all three looks: the bugs it
found are fixed, and what was there twice, or rarely used, is gone).

**Fixes**
- Adding or removing an app in a channel's apps list did nothing until the dialog was opened again: the dialogs kept a
  copy of the channel from when they opened. They look it up each time now.
- A new channel got no card until Sluice restarted, and a removed one left its card behind.
- A fresh install, and *Reset all settings*, started with the demo mixer's settings. They start with real defaults now:
  Mic (with the voice chain), Game, Chat, Music, Browser and Desktop.
- The *Demo mode* button did nothing. It now says what the demo is, or, when your settings could not be read, what went
  wrong, with a button to start fresh (the damaged file is kept).
- A Steam game was listed by its number, and once more by Proton's program name; Discord by its voice library's name
  ("WEBRTC VoiceEngine"). They are listed by name, once.
- *Set up apps* said "0 apps on their channels" while apps played on Desktop, and listed an app twice when it had two
  streams.
- The microphone's Room, Voice style and "Hear my original microphone" showed on every channel with effects, and put a
  voice's EQ on a game. They are the microphone's only.
- *Update to …* in the top bar opened Settings on the wrong page, and Ctrl+, did not bring Settings to the front.
- After an update, the bug report's "running for" and processor use counted the session before the update too.
- `sluice --uninstall` run from a downloaded folder removed that folder and left the installed copy. It removes the
  installed copy now, and a download stays.
- Moving an effect up or down opened it and folded the one that was open; there was no line showing where a dragged
  effect would land.
- On Air said "OBS records Sluice: Broadcast" while OBS was not connected.
- An update error was the network library's own message, a long line with a web address that did not wrap. It is a
  sentence now (the details are in the log).
- *Check my setup* was a terminal's text in a box that ran past its edge; it is a list that wraps, with what needs doing
  first and the commands to copy.
- *What's new* showed the notes for developers too.
- *Reset all settings…* asked in the main window, behind Settings. It asks in Settings.
- *Export…* opened with no folder and no file name in some file pickers.
- The uninstall list broke words in the middle; menus were the plain Qt style, and a disabled line looked like the
  others; the delay menu was too narrow; Glass's chosen buttons and letter tiles were faint; the tray warned "No Icon set"
  at start; an empty channel name gave no reason why *Add* was greyed; *My presets* was a list of one line that did
  nothing; the Apps list jumped in height as each filter was picked; *Add* left the search in place; the first-run tour's
  boxes sat in the middle of the window instead of beside what they describe; "•••" was cut off.
- Dialogs say **Done** where you change something and **Close** where you only read; Help and On Air had neither.

**Simpler**
- A channel's ⋯ menu has three lines: *Name and colour…*, *What plays here…* (its apps and its inputs) and *Remove
  channel…*. A click on what plays, on the card, opens *What plays here*; a double-click on the name renames it.
- Settings has five pages (Look, Sound, Desktop, Updates, Backup and reset). Gone: the dial readouts, *Smoothness*, *Show
  levels as* (a dial shows percent with dB under it), *When I minimize the window* (minimizing keeps it in the taskbar),
  *Tray icon* (the icon follows your desktop's theme), *Applications menu* and *Reset its size*. Updates are one choice:
  only when I check, tell me, or put them in by themselves. *Set up your apps* is the top bar's button only; the delay is
  chosen in Settings › Sound, and it can be **Auto** (PipeWire decides) again.
- The microphone has one *Voice preset* (Style and Room), one *Compare*, and one **Tune my mic…**: the room, its echo and
  your voice, one step after another (they were three buttons on the effects' cards).
- **Desktop widgets** and **MIDI controllers** went. `sluice ctl` stays for Stream Deck buttons and scripts, and a
  `controls.json` an older Sluice saved is left alone.
- The top bar's Listen / Broadcast / Both switch went: every card shows both dials.
- Every channel but Desktop has its own device for OBS ("Sluice: Game for OBS"); it was a setting per channel. Sluice
  always connects to OBS by itself.
- The one-time notice about VST3 plugins went; Help's *Look at devices and apps again* went (Sluice sees a device within
  a couple of seconds).
- Reset and Import keep your previous settings with the other backups, where *Go back to earlier settings* lists them
  ("before reset", "before import"); `sluice --reset` does the same.
- The tray icon comes in two styles (white and dark) and has no update dot (an update shows in the top bar). Sluice's
  icon is its SVG and two PNGs.
- `sluice --self-test` is now `sluice --diagnose --quick` in the help (the old name still works).

**New**
- When an app starts to play on Desktop, Sluice asks once which channel it belongs on.
- Talking while your microphone is muted: Sluice says so (in the window, or from the tray while the window is hidden),
  with an *Unmute* button.
- **Lower music while I talk** (Settings › Sound, off unless you turn it on): the Music channel goes down 12 dB while your
  microphone hears you, and back up a moment after you stop.
- The settings are checked when they are read and imported: a value that is wrong (edited by hand, or damaged) goes back
  to its default, and the log says which. Nothing Sluice does not know is removed.

**Docs**: SUPPORT.md and CONTRIBUTING.md are part of the README now, PUBLISHING.md of RELEASING.md, and docs/RUST.md of
docs/DEVELOPMENT.md. The guide, testing notes and README describe this version.

**Tests** (none loosened)
- New: the settings check (wrong values go back to defaults, good settings are not changed, unknown keys are kept); an
  update error is a sentence without a web address; What's new leaves out the developers' parts; the session after an
  update starts at the restart; the uninstaller run from a download removes the installed copy and keeps the download;
  `--diagnose --quick`; a library's stream name is not shown as the program.
- Changed, and why: "zoom hears your microphone directly" is now "Zoom…" (a program known only by its lowercase name is
  written with a capital, on purpose); the report test checks the "Window and graphics" section instead of
  "Controllers", and the look's line by "reduce effects" instead of "smoothness" (both went); the buffer test also
  accepts 0 (Auto); the menu-entry test looks for the two PNG sizes Sluice ships now (it looked for eight), and also
  checks that uninstalling removes a size an older Sluice put there.
- Removed with what they tested: desktop widgets' edits, the MIDI tests, the dial readouts' and tray styles' allowed
  values, the old Python-era settings checker's tests (replaced by the new ones above), the plugin notice's setting.

**Under the hood**
- Gone: `pyproject.toml` (the version is written in one place, `sluice/__init__.py`; the formatter's settings are in
  `ruff.toml`), `tools/make-release.sh` (the release workflow builds the zip), `tools/set-github-repo.sh` (it edited a
  Python file that no longer exists), the engine's `pyrules` and `controllers` modules, `has_profile`, `take_wait` and the
  wait counters in the audio callback (always 0 since the window became Rust), `open_ids`, `PARTS`, and KDE's
  layer-shell code and the setup check's layer-shell and kwriteconfig6 lines (only widgets used them).
- `pretend_peer_uid` is built for the tests only.

## 0.15.0-beta.28
**Menus drew their words as symbols** (a tester's screenshot of a channel's ⋯ menu, on CachyOS with KDE).

- The fonts Sluice carries were cut down in beta.24 (to the letters Sluice shows), which renumbers the letters inside
  them, but they kept their names: Inter, Chakra Petch, JetBrains Mono. On a computer with the full Inter installed too,
  Qt took one for the other in the menus, looked letters up in one and drew them from the other, and every word came
  out as symbols. They now have names of their own ("Sluice Inter", "Sluice Chakra Petch", "Sluice JetBrains Mono"),
  as the fonts' licence asks of a changed font. Seen and fixed on a computer with Inter installed (the test machine has
  it): the menu was symbols before and words after.
- The bug report says only what it knows of a sound device that is idle ("2 channels", not "? ? Hz, 2 channels").

**Tests** (none loosened)
- The window-drawing test also opens a channel's menu (SLUICE_SNAPSHOT_VIEW=menu).
- A script test checks that every font Sluice carries has a name starting with "Sluice " (it caught a name the first
  fix missed: Inter SemiBold's "family for weights and widths" still said "Inter").
- A window test for an idle sound device's line in the report.

## 0.15.0-beta.27
**No loud start to a video, a fuller bug report, and Sluice checked on four more distributions** (from a tester's bug
report on CachyOS and a code review by their AI, Friday).

**Fixes**
- An app that starts to play is moved to its channel within 50 ms; until now it could be up to half a second. Chrome makes
  a new stream for each video, which plays into Desktop until it is moved: at Desktop's level (100%) instead of Browser's
  (60%), a short loud start. Sluice looked at PipeWire every half second; now it acts on the next frame after PipeWire
  changes, and looking is one number compared, so it costs nothing while nothing changes. Measured with the real-PipeWire
  test: 22 and 48 ms.
- (Not a bug: the log's "moved Google Chrome (stream 321)" again and again is a new stream each time, for each video,
  with a number PipeWire gave out again. Something moving it back would say "keeps being moved back".)
- A dial reached with Tab shows its focus ring. Nothing ever switched it on (`focusByKeys` stayed false); Qt 6.4 cannot
  say how an item got the focus, so the dial notes a click itself.
- The bug report says +0.0 dB for a level a hair under zero, not -0.0 dB.
- tools/blender/render16.py renders into a new folder of its own in /tmp (or SLUICE_RENDER_OUT), not always
  /tmp/sluice-render/, which anyone on the computer could have made first.

- openSUSE: the install command asked for `libGL1` and `libEGL1`, which openSUSE does not have, so zypper stopped; they
  are `Mesa-libGL1` and `Mesa-libEGL1` (bin/sluice-distro, and the README's table). Found by the new openSUSE check.
  (The openSUSE check also puts the real `gawk` in its container first: Tumbleweed's image has busybox's cut-down one,
  which clashes with what Qt's development files need. A desktop install has the real one, so this is the container's,
  not Sluice's.)
- GitHub's checks: the new distributions' Rust step handed the later steps a PATH of only Rust's folder in some
  containers (GitHub's `GITHUB_PATH` there), so the next step could not find bash; it now passes the whole PATH. And the
  Ubuntu check drops the Microsoft package source GitHub's machines come with before refreshing: it answered 403
  Forbidden, which made `apt-get update` fail though Ubuntu's own sources worked. Neither is in Sluice itself. The
  release workflow drops it too, before both of its package refreshes (nothing else in it changed: not the signing, not
  the files a release has).

**The bug report** now also has:
- which graphics card draws the window and its driver (a computer with an AMD and an NVIDIA card did not say which);
- the computer's processor and memory;
- how Sluice was installed and where (install.sh now writes `.installed-by` in Sluice's folder; Sluice's own updates
  keep it);
- the most memory the window has used this session, and how long it has run, so a slow leak shows;
- your real sound devices, each with its format, rate and channels;
- how soon after it appeared each of the last ten apps was moved to its channel;
- any setting that changes how Qt draws or which card it uses (QT_QPA_PLATFORM, QSG_RHI_BACKEND, DRI_PRIME, …);
- whether the session before ended cleanly, and if not its last line.
As before, your home folder, user name and computer name are taken out.

**Checked on more distributions**
- GitHub now builds Sluice and runs every check (the Rust tests, drawing every part of the window, the script tests, and
  Sluice against a real PipeWire) on Debian 13, Fedora 45, Arch and openSUSE Tumbleweed too, besides Ubuntu 24.04. Each
  installs the packages Sluice's own installer asks for on it (bin/sluice-distro), so a wrong package name fails there.
  It runs on GitHub, so its first results come with the first push.

**From the code review (Friday): what was not a bug**
- "A secret in tests/test-cli.sh": a made-up token the test plants to check the report takes it out; now marked
  `gitleaks:allow`, with a comment.
- "Command injection through wpctl": wpctl is run without a shell, with its arguments one by one.
- "Unsafe JSON.parse": the text is made by Sluice's own Rust, and JSON.parse makes `__proto__` a plain key.
- "Unreachable drawing in the Clean dial": on purpose; the Clean dial has no tick marks.
- "Path traversal in LookCard": it is only given Sluice's own background picture.
- "git from PATH in check-version.py": a developer's tool; whoever can change PATH already runs the shell.

**Tests** (none loosened)
- The real-PipeWire test checks the report's new parts (and keeps a copy with SLUICE_KEEP_REPORT=file).
- The real-PipeWire test's "the old WirePlumber did not stop" was wrong in GitHub's containers (Debian, Fedora, Arch),
  not Sluice: WirePlumber, started by a script that exits, is handed to process 1, which in those containers is a
  placeholder that never collects stopped processes. The stopped WirePlumber stayed a "zombie", and `kill -0` (is this
  number still taken?) said yes. The test now asks whether the process still runs (there, and not a zombie), for the
  window's quitting too; and the containers start with `--init`, a real process 1, as on a computer. No check was
  loosened: a WirePlumber or window that really keeps running still fails it.
- New window tests: the computer, the drawing settings, the sound devices, how the last session ended, -0.0 dB, the most
  memory and the running time (the memory test's expected line gained them).

## 0.15.0-beta.24
**New looks, tidier menus, and a lighter download** (from a tester's wishes: "the glass design can look more like an
actual glass design", "make sure all of the UX is looking good, all menus are organized", and "are there things that can
be removed from this app to make it lighter").

**The looks** (every feature is in all three; nothing was taken out of the window)
- Glass: the frost is a real blur of the picture, made once and kept (the Glass slider sets how strong), with a rim that
  shows the picture slightly magnified, a faint cyan and magenta edge, a bright rim and shine, and a shadow. A new
  background, **Vivid**, is the starting one (Aurora, Midnight, Graphite and your own picture are still there).
- Console: lit panels with shadows, a faint grid behind them, light from the top, glowing tabs, and lit buttons; the
  chosen one of a set glows in your accent colour.
- Clean: panels with a soft gradient and shadow, a lit background, and buttons with depth.
- Cost, measured with `tools/measure-cpu.sh` against beta.23 on the same computer, without a screen or graphics card:
  processor time the same in all three looks (Console 7.8% against 7.7% open, Clean 5.2% against 5.0%, Glass 4.7%
  against 4.9%; hidden about 2% in both); memory 3 MB more (Sluice's own part 51 MB against 48 MB), for the shadows'
  room around each panel and the lit buttons. Everything new is drawn once, and again only when the window changes size.

**Menus and popups**
- Every popup has the same frame in the chosen look: its title, a ✕ at the top, **Done** at the bottom.
- Settings: a search box, and six pages: *Look* (a picture of each look to choose from, the frost for Glass, the
  background, the accent colour), *Sound* (the delay as buttons, voice apps and OBS, setting up your apps), *Desktop*,
  *Widgets and controllers*, *Updates*, and *Backup and reset* (until now *Your settings*).
- **Set up apps** is a button in the top bar, with how many apps need a look. Its window lists your apps on the left,
  each with a tick or what needs doing, and shows one app's page: its checks first, the steps folded away unless
  something is missing.
- Help holds only help (*Get going*, *Something wrong?*, *Sluice*). **Hear my stream** moved to **On Air**, with the
  mutes and OBS's sound sources.
- Effects: a compact row per effect (its switch, name and what it is set to), opened for its settings; drag the ⠿ handle
  to reorder; Move up, Move down, the measuring tools and Remove in a ⋯ menu; a setting with a few choices (the Noise
  Reducer's Kind) is a row of buttons; **Add an effect** at the bottom.
- Adding an effect puts it where it usually runs and leaves the others where you put them. Until now it put the whole
  chain back in the usual order, undoing any effect you had moved.
- A channel's apps: a search, filters (All, Playing now, Games, Installed), sections (on this channel, playing now,
  games, everything else) with a letter picture each, and one button: **Add**, or **Move here** when the app plays on
  another channel. Steam's numbers are never shown: a game playing now shows its name, and one Sluice has no name for is
  "A Steam game".

**Lighter**
- The fonts are cut down to the characters Sluice shows, and the weights nobody used are gone (3 MB to 0.5 MB).
- The icons left from the Python window are gone; nothing used them.
- The Python bridge is gone (`sluice/__main__.py`, `engine.py`, `model.py`, `ui.py`). `sluice/__init__.py` stays, holding
  only the version: every installed Sluice's updater and the installers read it, so taking it out would have stopped
  beta.23 from updating to this one.
- The changelog inside Sluice (What's new) has the newest five versions, with a link to the whole one (244 KB to 23 KB).
- docs/icon.png is gone (nothing showed it); the README screenshots were taken again from this version.
- Still two programs, the window and the command line: the command line works without Qt, which is what lets
  `sluice --diagnose` and the installer say what is missing on a computer that has no Qt yet.

**Documents**
- The README is a start page (what Sluice is, installing, the first run, uninstalling); everything else is in the guide,
  [docs/GUIDE.md](docs/GUIDE.md). Settings paths in both follow the new pages.

**Tests** (none loosened)
- The bridge's tests (`tests/test-bridge.sh`) went with the bridge: 48 script tests now.
- `tests/test-checks.sh` checks the shipped changelog with `check-version.py` (the newest five versions and the link)
  instead of comparing it with CHANGELOG.md byte for byte; `python3 tools/check-version.py --write-changelog` writes it.
- `tools/test-window.sh` also draws Settings' *Sound* and *Widgets and controllers* pages.
- A window test adds an effect after moving another and checks the moved one stayed.
- Found while building: a Canvas's `shadowBlur` made Qt lay the window out forever as soon as a popup or a second window
  opened (100% of a processor). It is not used anywhere; docs/DEVELOPMENT.md says why.

## 0.15.0-beta.23
**Lighter, and a bug report that answers more** (from a tester's report and questions: "can we make this better on the
RAM, CPU, GPU usage?", and what the report could not say).

**Memory, processor and graphics card** (`tools/measure-cpu.sh`, which now also gives memory, takes settings
(SLUICE_MEASURE_SET="smoothness=light") and hides the window three seconds after it opens for the hidden figure, as closing
it to the tray does. Measured here without a screen or graphics card, so for comparing versions.)
- Memory: 115 MB in beta.22, 108 MB now; Sluice's own part (not the Qt libraries other programs share) 56 MB, now 48 MB.
  Settings, Effects, On Air, Help, What's new and the Report, Controllers, Set up your apps and Uninstall dialogs are made
  the first time they are opened, not when Sluice starts; most are never opened in a session.
- A hidden window lets go of its drawings on the graphics card, and makes them again when it shows. This is switched on
  only while it is hidden: left on all the time, it cost the open window about 0.6% of a processor more (measured).
  There is no graphics card here, so the saving itself could not be measured.
- The Clean look's frost (Glass) keeps no layer while it does not show (Glass at 0).
- Processor time with the window open is as in beta.22 (6% here; it varies with how busy the computer is).
- Measured and left alone:
  - Drawing the dials' faces once for all dials: leaving them out entirely saved under 1 MB and no processor time.
  - Meters 20 times a second instead of 30: Light (15) uses 3.9% here, Smooth (30) 5.8%, Max (45) 7.3%. Smooth stays
    the starting choice and Light is there for anyone who wants it (the README now says what each costs).
  - Skipping silent dials: since beta.22 they neither redraw their ring nor move their readout; nothing is left to skip.
  - Skipping silent channels in the engine: the engine uses about 1% of each block, the channels without effects almost
    none of it, and the microphone is never silent.

**The bug report**
- Sluice: the window's memory (and its own part), its processor time on average since it started, and its threads; from
  `sluice --report` too, for the window that is running.
- Warnings: what the window warns about now, or "none".
- Settings: each channel's devices and apps by name ("6 app(s)" said nothing), each effect's values and whether it is
  off (the gate's threshold could not be seen), the look's settings that change how much drawing the window does
  (smoothness, readouts, reduce effects, text size), and the plugins taken off, or "none".
- Window and graphics: the graphics system Qt Quick draws with (Vulkan, OpenGL or software), the window's size and
  scale, the screen, and the graphics cards with their drivers.
- Desktop widgets and Controllers are always there, with "none" when there are none.
- OBS closed no longer ends in a space.

**The log**
- One line when Sluice's devices are ready ("17 devices ready"), not one for each: the report's 200 lines reached back
  only four sessions. A device that could not be made is still named.
- When links change after Sluice started, the line names your devices that were linked: a report showed 32 links, then
  38 a second later, and could not say why (the microphone and output appeared a moment after Sluice).
- An app moved before it played into anything is "moved … from nowhere yet (it was not playing into anything)"; it said
  "from its device".

**Tests**
- New: the report's effect values, its memory and processor reading (from a made-up /proc), and in the demo report
  warnings, controllers, the look's settings, plugins, apps, devices and effect values.
- The real-PipeWire test has the window write its report (SLUICE_TEST_REPORT, new) and checks every new part is in it, and
  that the log has one "devices ready" line and none of the old ones. No test was loosened.

Earlier versions: CHANGELOG.md in Sluice's source, https://github.com/Matt-B-007/Sluice/blob/main/CHANGELOG.md
