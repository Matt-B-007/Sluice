# Changelog

## 0.16.0-beta.4
**Smaller things that make the mixer easier to read and to live with, from the beta.3 bug report.**

**The cards**
- The orange number under each circle is named: **Stream 89%** (it was a bare "89%", explained only by the small key in the
  corner), on the channels and Output, as the mic card already did.
- Each card says what it holds at rest, short (*Discord*, *Chrome +2*; pointed at, all of it, as before). Click it to
  change it. Not in a compact window's small cards, which show their buttons instead.
- **Every card fits at 1280 × 720.** A full window too short for every card made you scroll for the seventh. The cards and
  Output now shrink, down to a compact card's size, until another column fits. The mic card narrows to 336 pixels with
  them, so it stays a little bigger than the rest without being three times their width; its four buttons go in two rows
  there (in one row they were cut off). The tabs, System's first column and Voice › Advanced move with it. In a window
  under about 670 pixels tall the mic keeps its width (its buttons would not fit in two rows), and only the cards shrink.

**Apps**
- **Steam games go to a channel called Game** without a question (Proton's too). A game you were asked about before keeps
  your answer. Eleven games had been put on Game one by one.
- **Desktop services you were asked about before** (KDE's kded6, asked about in 0.16.0-beta.1) now also go to System
  once, while they are still on Desktop. One you put on a channel yourself stays where you put it.

**The microphone**
- **A microphone that sends nothing at all** for 10 seconds while it is on (below -120 dB: a real one always hisses a
  little) is mentioned at the bottom of the window, or from the tray: unplugged, muted on the device itself, or the wrong
  input. Once, and again only after sound came back. Not in the demo.
- **Tune my mic's Undo** put the effects back but kept the start Tune my mic had written down, so the voice showed as
  *(changed)* when it was exactly as before (0.16.0-beta.3). Undo now puts that back too.

**System**
- **Audio health** said "All good" over "not checked yet". It says *Looks good · run Check my setup* until a check has run,
  then *All good*.
- Its crackle strip had no words and looked like a dashed line left over; it is named (*Crackles, the last 10 minutes*,
  with *none*, *some* or how many in the last minute). Its buttons sit under it instead of at the foot of the card past an
  empty gap.
- System says *more below* when settings are under the bottom edge, as the mixer does (Backup and Help were cut off).
- The *Apps* line in Audio health has a little more room ("1 need a look" was cut off in the narrower column).

**Tests changed, and why**
- New Rust test: *undo_after_tune_my_mic_leaves_nothing_marked_as_moved*. It first checks the bug (put back without the
  start, the gate shows as changed), then that putting the start back leaves nothing changed.
- No test was changed. The window drawing's layout check found the mic card's buttons over its dials at 1100 × 600 with
  the narrower mic card: the code was fixed (the mic keeps its width in a short window), not the test. The robot presses
  more (about 2330 instead of 1930) because each card's apps line can now be clicked at rest.

## 0.16.0-beta.3
**Fixes from the beta.2 bug report, and a quieter start.**

**A new install**
- Starts on **Natural** and the **Quiet** room: noise removal and room echo are off, so nothing is taken from a voice until
  the room needs it. Before, a new install had only four parts (since 0.15.0-beta.29), matched no style, and so started as
  "Natural (changed)", with a "changed" note in the log at the first start.
- Says that noise removal is off: under the mic card's dials (*Noise removal is off · turn Noise up for a noisy room*, gone
  once Noise is turned or Tune my mic runs) and on first run's mic step.
- **Tune my mic** turns noise removal and room echo on (the Normal room) when it hears a noisy room, and room echo when the
  clap shows 0.4 s of echo or more, and says so; in a quiet room it says noise removal stays off. Undo puts the room back
  too. What it measured and set is the new starting point, so it is no longer marked *(changed)*.
- The guide's chain values are Natural's (high-pass 80 Hz; EQ -1 dB at 120 Hz, -2 dB at 250 Hz, +2 dB at 4 kHz;
  compressor 2.5:1 from -28 dB, 15 ms, 120 ms, 3 dB makeup); they were the old defaults.

**What did not work**
- The circles stayed lit when the sound stopped: their fall ran only when the level changed, and silence is 0 again and
  again. They now fall to empty.
- **What's new** turned a name in angle brackets into an empty bullet, and every line after it; it also showed the notes
  for developers (*Tests changed, and why*). Both are fixed.
- Messages (an error, a warning) were read as Markdown, so a `*` or `_` in a name or path changed the text. They are shown
  as written.
- Two messages still sent you to *Help › Report a problem*; it is **System › Report a problem**.
- The bug report said "started from Natural" for a voice exactly on Natural; it says only the name now. The log's note at
  the first start uses Advanced's words (*even out*, *limit*), as the report does.

**Your desktop's own sounds**
- KDE's kded6 (the notification sounds), plasmashell, KWin, ksmserver, kaccess, KDE Connect, System Settings, the desktop
  portals, the GNOME shell and its gsd- helpers, polkit agents and the notification daemons (dunst, mako, swaync) are no
  longer asked about: they go to a channel called System, once, if there is one, and otherwise stay on Desktop. A terminal
  such as Konsole is still asked about.

**Not changed**
- The report's *Not written down* for settings from before 0.16.0-beta.2 is right: those never recorded which style was
  chosen. Sluice writes it down the next time a style or room is chosen.

**Tests changed, and why**
- New Rust tests: *a_new_install_starts_on_natural_and_quiet_with_nothing_moved* (the new start matches Natural and Quiet
  exactly, and the first start's tidy finds nothing), *what_tune_my_mic_measures_is_not_marked_as_moved* and
  *whats_new_shows_angle_brackets_and_stops_before_the_notes_for_developers*.
- The tidy test now expects "changed: even out, limit" instead of "changed: compressor, limiter": the log uses Advanced's
  words now, as the report and the mic card do. What it checks is the same.
- The robot makes a ring of its own, gives it sound, then silence, and checks it lights (*a-ring-lights-with-sound*) and
  falls to empty (*a-silent-ring-empties*): the bug above. Its own ring, so the demo's sound cannot hide the result.
- The window drawing and the robot have a *whatsnew* view (40 views, 21 robot screens), so What's new is drawn and checked
  for errors.
- The check on the computer before pushing ran out of time after the robot, while on GitHub and here the same step takes
  about 11 minutes, so what stalled could not be seen. The robot and the window drawing now run each window with no way to
  a desktop (no display, no session bus; GitHub has neither), so the Logs and Settings buttons and the project's page open
  nothing on a computer that has one, and in a session of its own that is ended with everything it started, so nothing
  can outlive its screen. The window drawing let a window that drew its picture but never quit through after 30 seconds
  each (40 of them: 20 minutes, with no error); that is now a failure that names the part. This makes the test stricter,
  not looser. Each step's heading now shows the time since the check began, so a step that runs out of time shows where.
- The next run showed the stall more closely: the robot was done at 4 minutes and the next heading never came. Only two
  things run in between: the robot's clean-up of its files and the look for PySide6. Both now have a time limit and
  nothing to read. The clean-up uses the rm program itself, not a shell function or alias of that name. The newer Qt's
  heading comes before the look, so a stall there shows under it.
- It still ran out of time with the same four lines shown, although the newer Qt's heading now comes straight after the
  robot. So those lines are StowLock's excerpt, not where the step stopped. The script tests were the one part with no
  time limit at all, and they show only as dots. Each test now runs with a 5-minute limit (SLUICE_TEST_LIMIT), with no
  input and no way to a desktop, as on GitHub. It runs in a session of its own that is ended with everything it started.
  A test that runs too long fails with its name and "stopped: still running after 300 seconds" instead of holding up
  the check. All 50 take 39 seconds here.

## 0.16.0-beta.2
**A bug hunt, fixed.** A robot (it lives in the project now, `tools/test-robot.sh`) pressed every button of beta.1, opened
every screen, slid every slider, scrolled and typed into every circle and box, in the demo and against a real PipeWire, at
every size; with a reading of the new code it found 33 bugs. All are fixed here.

**What did not work**
- Typing a level into a circle and pressing Enter set it and opened the typing box again at once: the same Enter reached the
  circle, where Enter starts typing. The box takes Enter now.
- Escape never closed Voice › Advanced: its shortcut waited for the dialogs' layer to hide, which is always there.
- Letting go of **Hold to compare** switched a Solo off, while the status bar still said Solo. It goes back to the Solo.
- **Back to the preset** did nothing for a preset of your own, and your own preset showed as "<name> (changed)" at once,
  without the orange marks. Where a voice started is now kept whole when a style or preset is chosen ("voice_base"), and
  the marks, each section's **Reset** and **Back to …** all go by it: your own presets, and every part (the gate, Soften S
  sounds and the input level were never marked or reset). Settings from before get the nearest style and room once, at the
  first start (the log says so), so your mic shows "Natural (changed)", not "your own".
- Even out's list had no 2.5 : 1 or 3.5 : 1, so Natural showed as 2 : 1 and Broadcast as 3 : 1. Both are in the list.
- The settings search threw an error on every key (a QML list has no `.some()`), and *Nothing called that* never showed.
- In the apps dialog, **Add** and **Move here** did their work, then failed to clear the search ("appField is not
  defined": the list was made again under the button). The dialog does it now.
- A narrow window (the strip) had no tabs and no way to System but Ctrl+, and no way back. It has **System** and **‹ Mixer**
  at the top right, and the update button.
- The demo could change your real Sluice: Uninstall uninstalled it, and *Start Sluice when I log in*, *Save as my own
  preset*, *Go back* and updates were real. The demo now only looks.

**What did not fit**
- In a window about 600 pixels high, the mic card's buttons sat on Noise, Tone and Steady; it is drawn smaller to fit, and a
  small dial says its word under it ("Noise · Low").
- In the smallest window (300 × 480): the Delay buttons covered their name (a setting's control goes under its name when
  narrow, and the buttons share the width), first run's content was off the edge (its list of steps steps aside), and Add
  a channel ran past the edge with its words on top of each other.
- With more channel cards than fit, nothing said so: the scroll bar stays, and *more below* shows.
- "Hear my stre…" and "Never louder than · alwa…" were cut off; the typing box covered a strip row's name.

**What did the wrong thing**
- A new app's question was marked as asked when it showed, so one unanswered in 30 seconds was never asked again. Now it is
  marked when you answer (✕ leaves it on Desktop for good); *Ask later* and no answer ask again in ten minutes.
- "obs" anywhere in a name (Obsidian) kept an app from being asked about and locked it in Add a channel: names are matched
  by whole words.
- The tray went green only when the mic's Stream ring had sound (never with the mic off the stream), and flipped with every
  syllable. It follows your voice after its settings and holds 0.6 s.
- Hear myself played five seconds of silence with the mic muted, and an error from pw-record or pw-play went unsaid. It
  says both.
- **Its effects…** on another channel opened "Voice · Advanced" pointing at the mic card: it is titled with the channel.
- Steam games Sluice has no name for read "A Steam game" each: a card counts them ("3 Steam games not installed"), menus
  give the number, and first run's apps step names apps (it showed "steam:1240440").
- Add a channel kept its last search when opened again, and a program typed by name did not show in the list.
- Link lost the difference between You and Stream when one went down to silence and back: it is kept with the channel.
- "Reset all…" stayed armed: "sure?" lasts five seconds. Saving a preset under a name already used asks first.
- The Delay choices have their unit on each ("11 ms"), not only the first.
- A ring on a page that cannot be seen no longer works out its meter.
- The top bar's property `onAir` (a name QML can read as a signal handler) is `airState`.

**Keyboard:** Tab reaches a card's buttons and ⋯ (they showed only to the pointer).

**The bug report** (System › Report a problem):
- Your voice in the mic card's words: the style or your own preset, or where it started and what moved, in Advanced's
  words ("Natural, changed: even out, limit"); your own presets by name.
- The mixes as You and Stream; OBS in words ("not running", not "not-running:"); Steam games with their names; the
  difference Link keeps.
- The window's section before the log, not after it, and without the three lines it repeated: its size, layout and how many
  cards show, Advanced and Solo, the new apps (asking, put off, answered), the tray icon, Hear my stream, how the last
  Hear myself went, and whether it is the demo.
- **Window problems**: the last 20 errors and warnings the window's QML wrote. The search's error would have been there.
- How the copy was installed is written down at the next update (it said "not written down" after a dozen updates).
- "No sound passes … making its links again" in the log says the computer's load, to tell a busy computer from links gone
  wrong.

**Tests changed, and why**
- `tools/start-test-pipewire.sh` (it starts the private PipeWire the PipeWire checks use): on Arch, on GitHub, pipewire-pulse
  stopped at once with "mkdir() …/pulse failed: File exists", then "failed to create context". It looks for its folder,
  finds it missing, makes it, and takes "File exists" as fatal when something else made it in between, a race other
  projects starting a private PipeWire have met too. The folder is made before any daemon starts, so pipewire-pulse finds
  it, and pipewire-pulse is started again (up to three times) if it quits anyway. The checks themselves are unchanged.
- New: `tools/test-robot.sh`, the robot, run by `scripts/check.sh` after the window test. The window itself does it when
  `SLUICE_TEST_ROBOT=1` (`app.cpp`); it never presses Quit, Uninstall, an update, Go back or Restart. Its first version
  took about 25 minutes and ran out of time on GitHub: it now waits for each popup to open rather than a fixed 300 ms after
  every press (`SLUICE_ROBOT_PACE` stretches its waits on a slow computer), runs the screens side by side (as many as there
  are cores, up to 4), gives each screen 300 seconds and says how long each took. The same buttons are pressed and the same
  checks made; on two cores it takes under 5 minutes.
- `tools/test-window.sh` draws nine more views: the smallest window and short ones. The window writes "Sluice layout Error:"
  when the mic card's buttons overlap its dials or first run does not fit, and the test fails on it.
- `presets.rs`: the voice code takes your own presets, so the existing tests pass none (their expectations are the same);
  four new tests: settings from before start from the nearest style and say what moved; your own preset is recognised,
  marked and put back; a part added since is marked and switched off by Back to …; choosing a room keeps what else moved.
- `edit.rs`: the linked test also goes down to silence and back and expects the 2 dB between You and Stream to be kept.
- `report.rs`: the OBS test expects "not running:" (in words now); the report's window lines come from the window.
- `mixer/control.rs`: the report a test asks for (SLUICE_TEST_REPORT) says its window lines were not asked for, as its
  QML is not asked.

## 0.16.0-beta.1
**A new window** (designed from scratch: one dark look, two tabs, a circle for each channel with both mixes on it, and your
voice on the mic card).

**The window**
- One dark look. Console, Clean and Glass are gone, with their pictures, the wallpaper and the accent colour; old settings
  that name them are tidied away when Sluice starts (the validator says so). New fonts: Space Grotesk and IBM Plex Mono, renamed "Sluice Grotesk" and "Sluice Mono"
  (`tools/rename-fonts.py`) so a copy installed on the computer is never mixed in.
- Two tabs: **Mixer** and **System**. System has Audio health and every setting in six cards (Sound, App, Backup, Devices,
  Updates, Help) with a search; Settings and Help (?) are gone as separate windows.
- Each card's circle has **You** outside (your headphones) and **Stream** inside (OBS), filled by twelve blocks that rise
  and fall smoothly with the sound. Drag a ring, scroll it (1%, Shift 5%), double-click the number to type a level, or
  double-click a ring to put it back at 100%. M mutes the selected channel, Shift+M its Stream, Tab moves between cards.
- **Link** (the chain under each circle) now moves both levels by the same amount, so a difference between You and Stream
  is kept. Before, a linked channel set both to the same level.
- **Output** is one card: your headphones outside, the Stream to OBS inside, Mute for each, and *Hear my stream*.
- Listen and Broadcast are now called **You** and **Stream** everywhere, in the bug report and status too; the device is
  **Sluice: Stream** (it was Sluice: Broadcast). Its node name is unchanged, so OBS keeps finding it.
- The window adapts: the full mixer, a compact one, and a strip of rows when it is narrow (down to 300 px wide).
- A card's **⋯** menu has rename, apps, inputs, Link and remove; **+ Channel** is one sheet with a live preview.
- A new app on Desktop asks once which channel it belongs on, with Sluice's best guess lit, or *Ask later*.
- The status bar shows Audio health, the delay and the rate, and a yellow line while a part of the voice is soloed.
- The demo and a new install had an empty text size, which the settings check removed each start; it is "normal".
- A new logo (a framed ring, see-through) and a tray icon in one colour that follows the panel: green while you talk, red
  with a minus when muted, grey when the engine is not there, and a dot for a warning or a problem.

**Your voice**
- The mic card has a style (Natural, Broadcast, Game chat, Recording, or your own), three dials, **Noise** (Off, Low,
  High: it sets the room), **Tone** (warmer to brighter: it tilts the style's EQ, and says *Custom* when you moved it
  yourself) and **Steady** (the compressor), each saying what it is doing right now.
- **Tune my mic** is on the card, with **Undo** afterwards. **Hold to compare** hears the voice with everything off.
  **Hear myself** records five seconds of your voice after its settings, then plays them back to you.
- **Advanced** opens beside the mic card with every value: the gate, noise removal, room echo, a tone curve with three
  points, cut low rumble, soften S sounds, even out (ratio and where it starts), the limit (always on), the input level and
  the talking-while-muted warning. Every part has a switch and **Solo** (S); a changed value gets an orange dot; each
  section has Reset, and *Back to the preset* puts all of it back. *Save as my own* keeps it as a preset.
- The Effects window and the voice chain at the top went; the rest of what they did is in Advanced.

**First run** is four steps: what Sluice found, your mic and headphones (with Tune my mic and Hear myself), your apps,
and OBS.

**The bug report** says what the window says: You and Stream, linked or not, each channel's voice in the new words (style,
noise, tone, steady, and what moved since the style), Sluice: Stream, and the window's own settings (reduce motion, text
size, first run, the warning, apps asked about). The look, glass and accent lines went.

**Removed:** the three looks and their files (`sluice/data/look`, the frost blur in `app.cpp`, `--look` and `--glass`),
the Inter, Chakra Petch and JetBrains Mono fonts, the old Blender logo tool and the screenshots of the old window.
Sluice now finds its data folder by its `fonts` folder (it looked for `look`), and so does `sluice --diagnose --quick`.

**GitHub's checks:** openSUSE's package servers timed out on every repository at once, so the openSUSE job stopped
before it had even fetched the code. Each distribution's package installs are now tried three times, a minute apart
(reading the package lists again first). A wrong package name still fails the job, on the third try. openSUSE's main
server (download.opensuse.org) then stayed out of reach from GitHub for all three tries, so on openSUSE each new try
uses the other of its two servers: the main one, or its copy on a CDN (cdn.opensuse.org, the same signed repositories).
The openSUSE job also turns off the non-oss and H.264 codec repositories, which nothing in it uses. No test changed.

**Tests changed, and why**
- `tools/test-window.sh` draws the new window's views (selected, muted, system, advanced, solo, menu, add, new app,
  notice, tuned, inputs, apps, rename, on air, the four first-run steps and the dialogs) at the full size, compact and as
  a strip, instead of every view in three looks. The drag test drags the mic's circle (`dial-mic`).
- `edit.rs`: the linked-level test now expects both levels to move by the same amount (Link's new meaning).
- `service/settings.rs`: the old look, glass and accent settings are now removed rather than checked; the talking-while-
  muted warning is a known on/off setting.
- `report.rs` and `control.rs`: the mixes are called You and Stream, and the report says whether a channel is linked;
  the report's "reduce effects" is "reduce motion", the System tab's word for it, in the PipeWire window test too,
  which also waits for OBS's double-recording message as "records Sluice: Stream" now.
- `tests/test-command.sh`: the pass-through test used `--look clean`, which is gone; it passes `--debug` instead.
- The window test on a newer Qt (6.8 and later, the one PySide6 carries) could not take its picture: that Qt will not
  grab the window's root item. The window grabs its own content there instead (menus are then not in the picture, but
  every view is still drawn and checked). No test was changed for this; the window was.
- `tests/test-checks.sh`: the shipped fonts must have a "Sluice …" name; it looked at `.ttf` files only, and the fonts
  are `.woff` now, so it looks at both.
- New tests in `presets.rs`: Tone tilts the style's EQ and moving the middle is Custom; Noise follows the room and Steady
  is the compressor.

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

Earlier versions: CHANGELOG.md in Sluice's source, https://github.com/Matt-B-007/Sluice/blob/main/CHANGELOG.md
