# Changelog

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

## 0.15.0-beta.21
**Apps that go silent are caught, and everything the Python window had is back** (from a tester's report: YouTube in
Chrome went silent until the page was reloaded).

**Apps that go silent**
- Two seconds after Sluice moves an app to its channel, it checks the app really plays into it. Setting the target is
  a request to WirePlumber, which does the linking, and a stream caught before it played anywhere (Chrome's new stream
  when a video starts) was sometimes never linked. Now: linked to its channel, done; linked somewhere else, that goes in
  the log; linked to nothing, Sluice asks again, and two seconds later links it to its channel itself. Each step goes in
  the log. While that check runs, the usual routing leaves the app alone (it used to move it again and again, and say
  "keeps being moved back by something else").

**Back from the Python window** (beta.20's README listed them as missing)
- *Apps…*: one list to search, with the apps playing now, every installed program (from the desktop entries every app
  menu uses) and your Steam games (all your Steam libraries), a *Games only* filter and ticks to add several at once; a
  program that is not listed is added by its name. A Steam game is recognised by the game id Steam started it with, read
  from its process (found through PipeWire's own record of the program that connected), so it works through Proton and
  before the game has started (`rust/sluice_app/src/catalog.rs`). Channel cards and the list show apps by their names.
- The Effects window's *Room* (Quiet, Normal, Noisy, Very noisy) and *Voice style* (Natural, Broadcast, Game chat,
  Recording) choices, with the Python window's values; the one that matches is lit. *My presets* (presets.json beside
  your settings), *Hear my original microphone* and, on the reducers, *Compare*: never saved, ended when the window
  closes (`presets.rs`).
- OBS sources in On Air with their fader (the level on your stream), their level right now and "I hear it" (Monitor and
  Output). A media or browser source added in OBS is set to Monitor and Output once. *Set up your apps › OBS* has **Give
  OBS a channel** (a channel named OBS with OBS on it, muted in Broadcast) and a button that mutes OBS's channel in
  Broadcast when it is not.
- When Sluice switches a voice app to Sluice: Mic, a notice at the bottom of the window says so, with **Undo**: the app
  goes on the list Sluice leaves alone and gets its own choice of microphone back.
- OBS recording Sluice: Broadcast together with a channel's own device, or recording the OBS channel's own device, is
  said at the bottom of the window, in *Set up your apps* and in the log.
- KDE Plasma under Wayland: desktop widgets use KDE's layer-shell when the library is installed (they stay where you drop
  them and on top, and never take the keyboard); elsewhere they are ordinary windows. The bug report says which.
- A VST3 plugin that was taken off a channel is named once, with what to do instead.

**The bug report and the log**
- The report lists every app's stream: its name, number and state, where Sluice asked PipeWire to send it, and where it
  really plays ("NOTHING (silent)" stands out). It has each channel's levels and mutes, the mixes, OBS (connected,
  streaming, its sources), WirePlumber's version (not only its name) and only the useful lines of pactl's. Each link is
  listed once, under the port that plays.
- The old version putting an update in place is marked "putting in an update" in the log, not a session.

**Fitting and names**
- The microphone button under *Live on stream* is never wider than its panel: a long name ends in "…" and shows whole
  when you point at it. A device shows by its name on the channel cards (not PipeWire's id).
- Buttons measure their words on their own (a long button's width and its words' width depended on each other).

**Tests**
- New: the move check (connected, elsewhere, silent, gone; pairing FL/FR and mono ports), Undo's give-back, double
  recording, the catalog (desktop entries, Flatpak commands, Steam libraries, tools left out), the presets (applied,
  recognised, changed, the gate and Gain left alone, your own file), OBS's fader, monitoring and meters, Give OBS a
  channel, the report's app streams, levels, mutes and OBS, and each link once.
- The real-PipeWire test now plays an app WirePlumber does not link (it must end up linked to its channel, with the log
  saying so), a program with a Steam game id (it must land on the channel with that game), and OBS recording a channel
  twice (it must be said).
- The test's WirePlumber restart waits for the old WirePlumber to stop and for the window to see the restart before it
  checks the defaults. It read the old WirePlumber's defaults before it had gone and passed at once, so the window could
  be told to quit before the new one was up; the failure handler shows the window's messages rather than its level
  readings. No test was loosened.
- The drawing test draws 63 parts: the notice bar is new, the demo has a pretend OBS and a list of installed programs.

## 0.15.0-beta.20
**Dials you can drag, steps you can see, and lists that fit and hold still** (from a tester's notes on beta.19).

**Dials**
- Dragging a dial works again. The window made every card again from the settings on each change, so the dial you were
  dragging was replaced after its first step and the drag stopped (since beta.16). The cards, the outputs, the effects in
  the Effects window and the desktop widgets are now made from their names, which change only when one is added, removed
  or moved; a change of level or mute updates them in place. A dial also keeps its drag when the page around it could
  scroll.
- One notch of the wheel, or an arrow key, moves the number you see by one: 1% when the dials show percent, 1 dB when
  they show dB (*Settings › Look › Show levels as*); Shift is a fine step of 0.1 dB. Beta.19 moved 1 dB, which is about 4%
  near 100%. Just above silence (0%) the next step is 11%, the quietest level the dials have.
- The effects' sliders keep showing the setting after you have dragged them (they stopped following a change made
  elsewhere, such as a controller).

**Lists that fit and hold still**
- *Inputs…* wraps long device names inside the dialog (a real Elgato's "What … plays" ran past its edge), lists your
  microphones first and what your outputs play under their own heading, with checkboxes in Sluice's look.
- *Apps…* wraps long app names, and its buttons shorten a name that is too long for the dialog with "…".
- The Headphones output list, the inputs, the apps playing now and OBS's sources in On Air were made again every time
  the engine's numbers came (many times a second, twice a second for OBS), so an open list or a checkbox could be
  replaced under the mouse. They are kept until a device, an app or a source really comes or goes. The Audio health
  numbers and its Delay menu no longer remake themselves either.

**Sluice's look everywhere**
- Dropdowns (Settings, the Headphones output, the controllers) and checkboxes in Sluice's look: Qt's own were plain grey.
  A dropdown keeps showing its setting after you choose, also when the setting changes elsewhere.

**The README**
- It says what the Rust window does today. Several passages still described the Python window: the searchable *App or
  game* list, the Effects window's Room and Voice style choices and presets, OBS sources' levels, *Undo* for voice apps,
  a warning when OBS records something twice, KDE's layer-shell for widgets, a status bar, a File menu. Those features
  are listed under *Not back in the Rust window yet* in the README and on the road to 1.0. (Beta.17 said everything the
  Python window had was back; these were missed.)

**Tests**
- New: a drag test. The window is started small, so the cards' page scrolls, and a dial is dragged with real mouse
  events; the test fails if the level does not follow, or if the dial was made again during the drag. It failed on the
  old code and passes now.
- The demo has devices and apps with names as long as real ones, and the drawing test draws the main window, *Inputs…*
  and the Effects window at their smallest (1000 × 640, and 520 × 400 for Effects): 60 parts, from 51. No test was
  loosened.

Earlier versions: CHANGELOG.md in Sluice's source, https://github.com/Matt-B-007/Sluice/blob/main/CHANGELOG.md
