# Changelog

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

## 0.15.0-beta.22
**Cleaner, faster and steadier: no new features** (from a tester's report: the dials flickered while being dragged or
turned, the voice chain's bar went dark on the right, and the gate said "Open · talking" while nothing came out).

**Processor time** (`tools/measure-cpu.sh`, new: the window against a private PipeWire with sound playing, drawn without a
screen, so for comparing versions on one computer)
- Window open: 21.4% of one processor in beta.21, 6.2% now. Hidden in the tray: 1.9% in both (that is the sound itself).
- The Console look's dial readouts were most of it. Each covered its whole dial, so 15 times a second every dial cleared
  and sent a picture eleven times larger than the strip it draws in; now each is only as large as its strip (style L, the
  code rain, still fills the dial's centre). A channel with no sound holds its readout still once it has settled (about
  three seconds) until the sound comes back.
- The sound's ring on each dial, the microphone's ring and the voice chain's bar are drawn again only when what they show
  changes (a segment, half a percent, a pixel), not for every reading.
- The window used three timers to ask 20 times a second whether the control socket had a request, 5 times whether to quit
  and twice whether the updater had news. A thread of the mixer's own now waits on the socket and tells the window when
  there is something to do. (It still asks every 50 ms while a program watches the meters or a MIDI controller is plugged
  in, and once a second otherwise, to notice a controller.)
- The demo's pretend sound stops while nothing shows it. On Air, Controllers and Set up your apps keep their own timers:
  they run only while their panel is open, so sharing one would save nothing.

**Dials**
- While you drag or turn a dial it shows its own level at once and the sound follows at once, but the settings are saved,
  and given to the rest of the window, once, when you let go (or stop turning the wheel). Every step used to write the
  settings file and make the whole window read every setting again, dozens of times a second: the dials flickered. A
  linked dial follows the one you hold.
- The needle and its bead are drawn once and turned or moved; only the arc is drawn again.

**The voice chain**
- The gate, the compressor and the limiter show what the audio engine says they do now. They were worked out from the
  microphone's raw level, before Gain and the reducers, so the gate could say "Open · talking" while nothing came out. (The
  demo, which has no engine, still works them out.)
- The bar's halves say what they are ("In · your mic", "What people hear · Out") when there is room beside the numbers,
  and the empty Out half says *gate closed* when it is.
- The groove under the bar was one picture lit by one light, right for a round dial but not for something eighteen times
  as long as it is high: from about two thirds along its shading turned round, and it looked flat and dark on the right.
  It is now its evenly lit left half twice, the second mirrored.
- A long effect name gets smaller to fit its module ("ECHO REDUC…" in a narrower window), and shows whole when you point
  at it.

**The bug report**
- OBS closed reads "not-running: OBS is not open (Sluice connects when it opens)"; it was "failed", with no reason. A
  connection OBS ends (OBS quit) is the same, and Sluice connects again when OBS opens, as before.
- Mixes: Broadcast goes to Sluice: Broadcast (and to your ears only with Hear my stream). It said "the default output".
- Audio: "PipeWire 1.6.12", not pw-cli's raw lines.

**Cleaner code**
- engine.rs (2,700 lines) and mixer.rs (2,200) are split by area into `engine/` (settings, links, apps, giving back) and
  `mixer/` (the control socket and the pulse, OBS and apps, effects and measuring, the report, updates and files). The code
  is moved, not changed.
- Where Sluice keeps things (the settings file, the log's folder, the pictures, the login entry) is one file, `paths.rs`,
  for both programs; each had its own copy, written slightly differently. What's new uses the text dialog it was a copy of.
- Lints no longer switched off: `plan_moves` and the voice-app cards take one value instead of eight and ten arguments; the
  limiter walks both channels together instead of by index; the two clean-up functions only the command line uses are
  compiled only into it (a `sluice_cli` cfg its build sets). The one left, `manual_clamp` in the echo reducer, is on purpose
  (a NaN becomes silence) and says so.
- Removed what nothing used: the `update_notify` setting, two theme colours.
- KDE's layer-shell: only its Qt 6 build is loaded. The Qt 5 build (".so.5", or an unversioned name that can point to it)
  loaded into this Qt 6 program brings Qt 5 in beside it, which can crash. When a function is missing, the report names it.

**Tests**
- New: the report's PipeWire version, where Broadcast goes and why OBS is not connected; OBS closed is not-running; the
  shared folders follow XDG.
- The drag test also checks that while a dial is held it shows the new level but the settings keep the old one, and that
  it lets go when released. No test was loosened.

Earlier versions: CHANGELOG.md in Sluice's source, https://github.com/Matt-B-007/Sluice/blob/main/CHANGELOG.md
