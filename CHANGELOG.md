# Changelog

## 0.16.0-beta.18
**Before you go live, and while you are.**

- **The line at the bottom says what your viewers hear** right now: *you, Game and Music*. It counts only what OBS really gets, in the scene
  that is live, and is not muted, in Sluice or in OBS. A problem still takes its place, with its button.
- **Mute me is always at the bottom right**, with its key, Ctrl+M.
- **Get ready**, at the top right, checks your microphone, OBS and your headphones, with what is wrong first and a button for each. It is
  yellow while something needs fixing. While you are live it says for how long.
- **Play what my viewers would hear**: five seconds of your stream, in your headphones only, then deleted.
- **Each channel's effects in plain words, with a switch each.** They were names that opened Fine-tune.
- **Lower while I talk for any channel**, not only Music. It starts off.
- **A small live bar over your game**, off until you choose it in *Settings › Streaming and calls*: how long you have been live, your
  microphone, Game and Music. When you talk and they can't hear you, it grows, with the button that puts it right. Drag it where you like.

**Also**
- Quitting Sluice on Wayland ended in a crash, after everything was saved. Nothing was lost, but the desktop may have told you about it.
- A channel lowered while you talk shows it on its meters.
- A thin line sets your microphone apart from the other channels.
- The keys M, B and L are no longer written at the bottom. They still work, and F1 lists them.
- A game or music in a scene of OBS that is not live is not counted as heard.

**Tests changed, and why**
- The drawing test draws Get ready (all well, with things to fix, and opened out), the bottom line before you are live, and the live bar.
- The robot presses everything in Get ready and the live bar, and checks the new switches and *Mute me*.
- New ones: a channel lowered while you talk, an effect switched on and off from the panel, how long OBS has been live, and its sources that
  are not in the live scene.

## 0.16.0-beta.17
**A calmer look that uses your screen.**

- **The mixer fills the window.** In a big one the sliders are thick and each channel lists its apps by name; in a small one the channels stand
  close together. There was an empty part before the panel.
- **How loud every channel is right now, in dB**, under its sliders.
- **A channel's panel has its levels in dB, its apps and its effects**, and Music's *Lower while I talk*. It had the same two sliders again.
- **A small mark beside a channel's name** when it has effects.
- **Calmer mutes.** Solid coral is only for your microphone and Output: your viewers don't hear you, or anything.
- **Undo after removing a channel**, with its levels, apps and effects, in its old place.

**Also**
- Sluice asks once, in a very big window, whether you would like larger text.
- The panel's *Set to* takes a level in dB: double-click it and type.
- Removing your microphone's channel left its panel open, with a button that did nothing.
- *No microphone is chosen* is not said when there is no microphone channel at all.
- *Move together* and *Lower while I talk* moved from the ⋯ menu to the panel. (Your microphone's is still in the menu.)
- A media player's version is left out of its name.

**Tests changed, and why**
- The drawing test draws big windows (up to 3440 × 1440), Music's panel, a removed channel and the question about larger text.
- A new one: a removed channel comes back as it was, and an app put elsewhere meanwhile stays there.

## 0.16.0-beta.16
**Sluice tells the truth about your stream, and keeps telling it until it is right.**

- **The line at the bottom says what is wrong**, and stays until it is right. It said *Everything's working* with no microphone chosen, or
  with OBS on the wrong one. Click it for the list, each with its button.
- **Warnings reach you when Sluice is hidden or behind your game**: your desktop says them too.
- **Talking while only your viewers can't hear you** is pointed out while you stream or record.
- **OBS gets its sound back when Sluice restarts in the tray.** In beta.15 that worked only with the window open.
- **Messages have a row of their own** above the mixer. They lay over the names of the channels they asked about.
- **First run ticks only what OBS really records**, and has a button for the rest.

**Also**
- *On air* says that your mic is live only while you are live. It said so with OBS closed.
- A message goes by itself once what it says is no longer true.
- The mixer does not move for a message while you hold a level.
- A voice app you took back with *Undo* is not counted as something to fix.
- Click a message from your desktop, and Sluice's window opens.
- The bug report says what there was to fix.

**Tests changed, and why**
- The drawing test draws the list of things to fix, first run with one of them, and the new messages, also in small windows.
- New ones: what OBS really records, and an app you took back yourself.

## 0.16.0-beta.15
**OBS and your microphone, found in a bug report and tried with the real OBS.**

- **OBS no longer gets your microphone twice.** With *Sluice: Mic* chosen by name in OBS, it was about 6 dB too loud, and muting
  *My stream* did not mute you there.
- **Sluice says so when OBS has the wrong copy of your microphone**, and *Switch it* puts that right in OBS. If you are quieter
  in OBS after that, raise the source there.
- **OBS has Sluice's sound back after Sluice restarts.** Until now it stayed silent until you closed OBS and opened it.
- **Sluice always follows the output you choose in the desktop.** Now and then it missed your choice, kept playing into the old
  output, and new apps played past it.
- **Restarting for an update says so first when OBS is open.**
- **A game that OBS does not record is pointed out**, with a button that puts it on Game.
- **Games that run in Wine or Godot go by their own names**, so each new one is asked about.

**Also**
- *Set up your apps* had a tick beside the wrong microphone, and the guide said to choose it. Both name *Sluice: Mic for OBS*.
- A game's own name goes before the program that runs it: with "godot" on System, a game you put on Game goes to Game.
- An app that chose its output by name, and asked not to be moved, is left there. It could be heard from two places.
- The log says what OBS records whenever that changes, so a bug report made with OBS closed still tells.

- The missed choice of output: PipeWire tells the programs that listen nothing of a change made while another program is just
  connecting. Sluice now reads the default devices again after a program connects, and every five seconds.
- The log says when Sluice makes its own devices the default again, and what they had been.

**Tests changed, and why**
- The test with a real PipeWire waits half a second more for the default microphone. It is set just after the output, and
  the test could look between the two.
- A new one chooses outputs while programs keep connecting.
- The drawing test draws the new messages too.
- New ones: a recording that is not to be moved, OBS on the wrong microphone, a source opened again, and games by their own names.
- The test with a real PipeWire has a recorder like OBS with a device chosen by name, and counts its links.

## 0.16.0-beta.14
**A long list of possible bugs from an automatic review, each one looked up in the code. Most were not there; these were.**

- **One bad sample from a device no longer silences a channel.** It stayed silent until Sluice was closed.
- **Your own styles are kept when their file is damaged.** The next style you saved wrote over all of them.
- **A double-click on Download is one download.** Two started, and each threw away what the other had fetched.
- **Going back a version never deletes the only copy.** If a file cannot be put back, Sluice says so and keeps it.
- **Apps in a folder with a space in its name** are known by their own name, so they go to their channel.

**Also**
- A sound far too loud to be real (over +60 dB, from a broken device or program) could keep a mix silent for good.
- Without `$HOME` set, Sluice kept its settings in the folder it was started in, and a report could show your user name.
- The report's clean-up takes out short passwords too, and ones written as `server_password` or in quotes. (Sluice's own
  log never holds OBS's.)
- When the sound part of Sluice could not start at all, nothing said why.
- After WirePlumber restarted, every link was made twice. The list of what went wrong with the sound had no end.
- Sluice's sound thread no longer asks the system for memory for the noise and echo reducers, nor for a new channel.
- `uninstall.sh` removes an install from the source code that stopped half way.
- Setting a level in a mix that is not there said that it had worked. (Nothing in Sluice does this.)

**Tests changed, and why**
- New ones: a bad sample, damaged styles, a program's name in quotes, a mix that is not there, going back when a file is
  stuck, an unfinished install and, in the test that was
  there, short passwords.

## 0.16.0-beta.13
**Every screen looked at again as someone using it, most of all when something is waiting, missing or wrong. The look stays.**

- **Updates: Download, and Skip beside it.** The buttons lay in a pile when an update was waiting.
- **Mute me everywhere is a quiet button**, coral only while you are muted. It was the brightest thing in the window.
- **No sound is said across the top.** It was one small line at the bottom, under a mixer that looked fine.
- **Mic without a microphone says so**, with a button to choose one.
- **The question about a new app is at the top**, off your voice settings and Output's mutes.
- **A name that is cut short is shown whole** while the mouse rests on it.
- **What's new is short**, with all of it behind *All changes*.

**The mixer**
- *Who hears me* is *Where my voice goes*: *My headphones* (hear myself), *My stream* and *Voice chat*. *Me* did not say where.
- The number at the top of the scale is gone. It said 158, the most a slider can do; nobody needs it to read the others.
- In larger text the two numbers under a channel no longer run into each other.
- After the sound system went away, the line at the bottom could still say *Running*. It says *No sound*.
- An app that is not playing has a small window beside it, not a ring that looked like something to tick.

**Fine-tune**
- In larger text and narrow windows the slider goes under its name: *Never loude…* and *Gate opens…* are readable. *Always on* is
  beside the limit's name; it stood in two tiny lines where the other parts have a switch.
- One way back to the mixer, not two. *My own styles* and *Back to Natural* are for your voice only, not for a game's effects,
  and a game's or a call's effects no longer show marks that compare them with a voice.

**Settings**
- *Heard a glitch?* is in Help, beside the report it is for.
- *Export* and *Import* are *Save a copy* and *Open*, in that order.
- *Look again* for devices is gone from Sound: Sluice looks by itself. It is there while there is no sound.
- *Try again* when looking for an update failed. A download no longer has a greyed-out button beside it.

**On air and your apps**
- *On air* says why OBS is not connected, and has *Set up OBS* when there is something for you to do. It said *Your stream is on*
  while OBS was closed.
- *Set up your apps*: what is not known yet has a small dot. The rings looked like something to tick.
- *Tune my mic*: the button that goes on is the last one, as in every other window.

**Tests changed, and why**
- The window's drawing test draws what the demo never comes to by itself: an update waiting, downloading, ready or failed; no
  sound; no microphone; long names; OBS closed, or its password wrong. And in every picture it now fails when two buttons lie over
  each other or one is outside its setting's row. With the old Updates page it does.
- The robot presses through four of those, and checks that a name cut short is shown whole.
- One new test: What's new in short.

## 0.16.0-beta.12
**A search for bugs through every part of Sluice: all of the window's code and most of the rest read again, every button, slider
and command pressed, settings damaged on purpose, sound devices and the sound system taken away and given back, and a long run.
Nothing looks different and nothing is new; forty-odd things that were wrong are put right.**

**Your sound**
- **Sluice follows your default headphones and microphone.** It looked once, as it started. One you chose in the desktop's sound
  menu was not used, and took Sluice's place as the default; one you unplugged was still played to; and a device that came a
  moment after Sluice (at log-in, or when the sound system restarted) was never found, so there was no sound at all. Now the one
  you choose is used, the next best stands in while yours is unplugged, and yours is back when it is.
- **Play back 5 s could be heard on your stream.** Sluice took its own player for an app and put it on Desktop. While you are
  muted in voice chats it recorded silence; it now uses the microphone your stream gets, or says that both are muted.
- **A capture card or a second microphone on a channel of its own never reached a fresh OBS**, though OBS "gets all your
  channels". Only your own microphone is left out now, which OBS has as Mic/Aux.
- **Mute me everywhere** silenced a second microphone without its strip showing it, and also a channel that only carries what
  one of your outputs plays. That is not a microphone now, and never becomes yours when Mic has none.
- *Lower music while I talk* goes by your microphone only; a capture card's sound lowered the music too.
- **Wine trying your sound devices is left alone.** Sluice moved each try to Game: 146 times in 29 seconds as one game started.
- A recording that cannot be moved to Sluice: Mic was asked twice a second for as long as it lasted, with a message each time.
- Two Sluices started in the same moment both ran, with every device there twice.
- One opened again while the last was still closing could take your devices as they were being given back.

**Your settings**
- **A damaged settings file left an empty window with no sound that could not be closed.** The last good settings are used now (or
  a fresh Sluice's), the window says so, and the damaged file is kept beside them as config.unreadable.json.
- Settings that only could not be reached (not allowed, a failing disk) were taken for a first start, and saved over.
- Settings without Desktop, You or Stream made no sound and no complaint; what is missing is put back.
- When a save failed, the red line stayed after the next one had worked, and its button would have reset everything.
- Importing went on when your own settings could not be kept aside, and said they were.
- Exporting over an earlier export made a "backups" folder beside it; the file's date was tomorrow's in the evening.
- `sluice --reset` was repeated when an update restarted Sluice, and cleared your settings again.

**Updates**
- **An update that failed half way was undone by deleting what had not been moved yet**, which broke Sluice.
- After *Go back*, updates on *By themselves* fetched the same version again within seconds. The one you left is passed over.
- A download had twenty seconds for everything, so slow internet never got an update. It now stops after twenty silent seconds.
- Sluice looked for an update only as it started, not every day while it stays on.
- **The logo's old sizes are taken away.** The taskbar went on showing one from 0.15.0-beta.28.

**The window**
- The microphone's list said *Your default microphone* for one that was unplugged; it now says its name and *(not connected)*.
  Choosing a microphone there took a second one off the channel.
- *Move together* in a channel's ⋯ menu could be switched once, then not again until the menu was reopened.
- Scrolling the channels in a narrow window, or a channel's panel, changed the levels under the pointer.
- A touchpad or a fine mouse wheel moved a setting a whole step for each tiny turn.
- Escape did nothing in first run or a dialog after another had closed over it. The search and Ctrl+, no longer work behind a
  dialog.
- *On air* from a key or the menu opened out of sight while the window was in the tray. A tray click hid a minimized window.
- *Set up your apps*: it told you how to connect OBS while OBS was connected; said that games from Epic, Lutris and Bottles and
  Flatpak apps were on Desktop when they were on their channel; and described the window as it was before the new look.
- *On air*: the list of OBS's sounds was emptied and made again whenever anything changed in OBS, under your hand; the PipeWire
  audio plugin's and ALSA's sources were missing; and *OBS needs its password* came and went every ten seconds.
- *Add a channel*: a game typed by its name was added as a program of that name, which nothing is called.
- The tray's yellow dot stayed for good after one restart of the sound system, and the meters stood still while it was away.
- The search found *Go back* when there was nothing to go back to. OBS recording a channel twice is said with the names OBS shows.

**The `sluice` command and the log**
- `sluice ctl mute CHANNEL` swapped the two mutes when only one was on. It mutes both now, and unmutes when both are.
- `sluice ctl meters` printed nothing. `you` is understood beside `listen`. *Hear my stream* switched there shows in the window.
- The log is kept short while Sluice runs too, not only as it starts.
- Your voice, while it is measured or played back, is kept in a folder only you can read; it was in /tmp.

**Tests changed, and why**
- The test against a real PipeWire chooses, unplugs and plugs in an output, starts two Sluices at once, and sees that Sluice's own
  player and Wine's tries are left alone. So the output that must come back at the end is the one chosen last; it was the one from
  before Sluice started. And OBS's recording a channel twice is looked for by the name that is now shown.
- The robot scrolls over each level lying down, and checks the ⋯ menu, a second microphone, the keys after a dialog closes, and a
  game typed by its name.
- Ten new tests of the program, and one that an update takes the old logos away.

## 0.16.0-beta.11
**One fix. GitHub's checks stopped beta.10 because of it, so this is the first version to come out with the new look (see
0.16.0-beta.10 below).**

**Fixed**
- **A recording could be sent to a closed app's channel.** Two seconds after Sluice moves an app to its channel it looks whether
  the app really plays there. If the app had closed by then, PipeWire could have given its number to something new: OBS's
  recording, or a call app's. Sluice took that for the app, saw that it played into nothing (a recording never plays), and
  pointed it at the app's channel, so OBS would have recorded only that channel. It now checks that the number still belongs
  to the same app. It could happen since 0.15.0-beta.21, rarely.

**Tests changed, and why**
- New: *a_number_given_to_something_else_is_not_the_app_that_was_moved*, and the test against a real PipeWire keeps OBS's and the
  call app's recordings open until after that second look, so it meets the fault far more often than by luck.
- That test's message named what was left after both had been stopped, which is always nothing; it names what was there.
- Two places in it looked once and too soon on a busy computer, though nothing was wrong: the links (one second after the
  devices were made) and the default devices (the instant Sluice had closed, before WirePlumber had said which device is the
  default). What must be true is the same; it now has up to ten seconds to become so.

## 0.16.0-beta.10
**A whole new look on every screen, a new logo, and a mute for you and for your stream on every channel.**

**The mixer**
- **Each channel is a strip with two sliders**, white for you and coral for your stream, with the sound moving in them. They
  replace the two-ring circles. A slider moves by as much as your hand does and never jumps to where you press.
- **Two mutes under every channel**: one for you, one for your stream. Nothing has to be pointed at or chosen first.
- **A panel on the right** shows the rest of the channel you chose: its levels in dB and its sound right now, whether the two
  move together, and its apps, those playing first.
- **Output** is a channel like the others: what you hear and what OBS gets, your headphones, and *Hear my stream*.
- With more channels than fit, those in the middle scroll sideways; your microphone and Output stay in sight.

**Your microphone**
- **Three mutes of its own: you, your stream, and voice chats.** The last is new: Discord and games stop hearing you while your
  stream still does (`sluice ctl chat-mute` does it from a Stream Deck). *Mute me everywhere* (Ctrl+M) is all three.
- The voice settings are in its panel: style, noise removal, tone, steady level, Tune my mic, Play back 5 s.
- **Fine-tune my voice** (it was *Advanced*) takes the mixer's place, with an ear beside each part to hear it alone.

**New**
- **Search with Ctrl+K**: type a few letters to mute something, go to a channel or change a setting.
- **B** mutes the chosen channel on your stream, **L** moves its two levels together or apart; M and Shift+M are as before.
- **Settings**, in six sections, where the System tab was. How the sound is stands at the top of *Sound* and in the line at
  the bottom of the window.
- **On air** opens under its button, with each sound source of OBS: its level, its fader, its mute, and whether you hear it.
- **A new logo**, the S made of meter blocks, in the window, the menu and the tray (green while you talk, coral with a line
  through it while muted).

**Fixed**
- **Games from Epic (through Heroic or Legendary), Lutris and Bottles are listed again** when you add an app, each under its
  launcher. They were left out when the window was written anew in Rust (0.15.0-beta.17), though the guide still promised
  them. Such a game is known by its program file, so it goes to its channel when it plays and is not asked about.
- **Dragging the slider of a voice part that was off made copies of it.** Input level or Soften S sounds, dragged while off,
  added the effect again at every step of the drag, so its sound was changed many times over. There is one of each now, and
  copies already in your settings are taken off when Sluice starts (the log says how many).
- **The letter keys do nothing behind an open dialog**; M could mute a channel you did not see.
- First run no longer says that Sluice asks for OBS's password: it reads it from OBS's own settings.
- An update you chose to skip no longer keeps its button at the top.

**Behind it**
- The meters are plain shapes now, not drawings made anew as the sound moves.
- The letters are Inter, with numbers that are all the same width; the icons are a small font of Sluice's own, so nothing has
  to be installed for them.
- The bug report says what the window showed, which channel was chosen, how your microphone is muted, and whether the icons
  loaded.

**Tests changed, and why**
- The window's drawing test and the robot name the new screens and parts; the old ones are gone. The robot's checks of the
  circles are checks of the sliders now, with more of them: a press does not move a level, a held level is shown and not saved,
  each number can be typed, M, B and L act on the chosen channel, the search finds every setting and opens its section, the
  microphone's three mutes do not touch each other.
- New: *a_channel_has_one_of_each_effect*, *games_from_other_launchers_are_found_by_name_and_program* and
  *muting_the_microphone_in_voice_chats_leaves_the_stream_and_the_others_alone*.

## 0.16.0-beta.9
**Security: libraries with known flaws are updated.** None of the flaws could be used against Sluice, as far as the code shows;
they are updated all the same.

- **zip** 2.4.2 → 9.7.3, which unpacks Sluice's own updates (GitHub's six alerts: CVE-2026-115905 "zip cloaking", links with
  an unreasonable size, encrypted files cut short). Sluice does not use the parts these are in: it reads a zip by its list, not
  as a stream, refuses any link, never opens encrypted files, and unpacks only a release signed with Sluice's key.
- **serde_json** 1.0.155/156 → 1.0.157 (RUSTSEC-2026-0649, -0650, -0659) and serde 1.0.230 (1.0.229 was withdrawn).
- **ed25519-dalek** 2 → 3, for **curve25519-dalek** 5.1.0 (RUSTSEC-2026-0620), which checks a release's signature.
- `cargo audit` finds nothing known in any of Sluice's three parts now.

**Tests changed, and why**
- New: *a_cloaked_zip_writes_nothing_outside*, *a_zip_with_a_link_is_refused* and
  *a_real_signature_is_accepted_and_a_changed_one_is_not* (until now only refusals were tested). No existing test was changed.

## 0.16.0-beta.8
**Muting your microphone on the stream mutes it in OBS, and Sluice is for CachyOS only for now.**

**Your microphone on the stream**
- **The microphone's Stream mute and level reach OBS.** *Sluice: Mic* stays at full level because voice chats hear it, and OBS
  records that same device, so with the microphone's Stream (or the whole Stream) muted Sluice showed *Stream muted* and your
  viewers still heard you. OBS now gets its own copy, *Sluice: Mic for OBS*, with the microphone's Stream level and mute.
  Sluice switches OBS to it by itself, whatever *OBS gets all your channels* says and however OBS is set up; nothing in OBS
  has to be changed. If your microphone's Stream is not at 100%, your viewers hear it at that level from now on.
- **A second microphone or a capture card** on a channel of its own follows that channel's Stream too; its own device stayed at
  full level.
- **The mic card has a button for it**: the Stream level under the dial. Only Shift+M did it.
- **OBS recording *Sluice: Stream* and your microphone** is said now (you are in the recording twice); it was said for every
  channel but the microphone.

**On air**
- It says when your microphone is muted on the stream only; it said *Your microphone is live*.
- It no longer says that no source in OBS records the stream when OBS records your channels one by one, or is on *Default*.

**Voice**
- **Your own presets can be deleted** (Advanced › *Your own*). They could be made and replaced, never removed.

**CachyOS only, for now**
- The package lists for Debian, Ubuntu, Fedora, openSUSE and Void are gone from the installer and `sluice --diagnose`; there it
  says that Sluice is only for CachyOS. Nothing is blocked. The automatic runs on Debian, Fedora and openSUSE are gone; the
  one on Arch, which CachyOS is made from, stays. The release is built as before.
- The README no longer says to install from the AUR: the package is not there yet.
- The guide, the testing page and the road to 1.0 say what is true today, and notes about the Python version Sluice once was
  are gone from the code where they said something wrong.

**Tests changed, and why**
- New Rust tests: *muting_the_microphones_stream_mutes_it_in_obs_and_not_in_voice_chats*,
  *a_second_input_channels_own_device_follows_stream*, *obs_recording_sluice_mic_is_given_its_own_copy_whatever_else_it_records*.
- The PipeWire test plays a tone into the microphone and measures what a pretend OBS and a pretend voice chat hear with the
  microphone's Stream muted. Without the fix it fails.
- *Set up your apps*: a test expected the words "and Sluice: Mic"; the page says "and your microphone" now.
- `tests/test-distro.sh` is written again for CachyOS only: what it checked (other systems' package names) is gone.

## 0.16.0-beta.7
**Bug fixes: from the beta.6 bug report (No Asteroids stayed on Desktop) and a search through the code.**

**Apps and games**
- **A game that opens its sound again is moved again, at once.** Such a game (No Asteroids, Halo, Shred a Billion) closes its
  sound and opens a new one, and PipeWire gives the new one the same number. Sluice took it for the one it had just moved
  and left it alone; nothing made it look again, so it played on Desktop for 24 or 39 seconds, or for good. Each stream is
  now told apart from the one that had its number before. An app that is put back on Desktop itself, in the two seconds
  Sluice looks after a move, is moved again too (*…instead of…; moving it again* in the log).
- **Desktop sounds and saving.** Only the first of several marks was written down, so a desktop service (kded6) was never
  marked as placed. Without a System channel, which a new install does not have, one such sound made Sluice "place" it at
  every look for five minutes: the settings were saved some thirty times a second, and no app was asked about. All marks
  are written now, and without a System channel these services are left on Desktop, with nothing written down.
- **A question about a new app waits until you can see it.** With the window in the tray it was asked there, went after 30
  seconds and was put off for ten minutes.
- **Wine's own programs** (svchost.exe, explorer.exe and the like) are not asked about: they play for whichever Windows
  program started them. A game is also known by its Windows folder (compatdata/<number>) when nothing else gives its number.
- **Reset all settings** forgets which apps were asked about or placed: it took them off their channels, and those asked
  about before were never asked about again.

**Sound**
- **A channel removed and added again under the same name has sound.** At 100% and unmuted it was silent until its dial was
  moved: only levels that had changed were written, against a list that still held the old channel's.
- **Lower music while I talk** also lowers the channel's own source for OBS (*Sluice: Music*) and OBS's Desktop Audio. Only
  You and Stream were lowered.

**The mic card**
- **The silent-microphone warning** counted anything under -90 dB as no sound, so a very quiet microphone could set it off;
  it goes by no sound at all now (under -120 dB), as the guide says.
- *Play back 5 s* was cut off in larger windows: the four buttons go in two rows where the card has the height, and in one
  row it has more room. *Listen* no longer touches the In meter in a compact window.

**The bug report and the guide**
- The report gives what comes in from the microphone, before its effects (a "silent" mic can be the gate at work), and for a
  Windows program that is not a known Steam game, its Wine folder and what started it.
- The guide explains *Lower music while I talk*.

**Tests changed, and why**
- New Rust tests: *a_new_stream_with_an_old_number_starts_afresh*, *a_channel_added_again_under_its_old_name_has_its_levels*,
  *music_is_lowered_everywhere_while_you_talk*, *every_hint_given_is_remembered_and_once* and
  *reset_forgets_which_apps_were_asked_about*. The Steam test also checks the compatdata folder and the Wine words.
- The robot checks which new apps are placed, asked about or left alone (four checks), and that -100 dB is not silence.
- The PipeWire test puts an app back on Desktop just after it was moved, and closes and opens an app's sound five times: it
  must be on its channel again each time. The first of the two fails without its fix.
- No existing test was changed.

## 0.16.0-beta.6
**Hearing yourself, and rings that go clear.**

**The mic card**
- **Listen**: a switch under the mic's dial, beside its Stream level, for the white outer ring (what you hear of your own
  voice, live). A new install starts with it off, so you do not hear yourself; the mic card had no button to turn it on,
  as every other card's buttons do when pointed at: it was the M key on a chosen card. On, the white ring moves with your
  voice. The first time, a note says that you hear yourself a little late (the sound goes through Sluice first). While the
  microphone is muted the switch is greyed out: it said "off" whatever was set, so a click there turned listening on
  unseen, and unmuting the microphone later had you hear yourself.
- **Play back 5 s** is the new name of *Hear myself*, on the mic card, on first run, in its messages and the log: it records
  five seconds and plays them back, and never listened live, which its name said.

**The rings**
- A ring lit from -60 dB on the dial's own scale, a tenth of the ring at -59 dB, so a microphone's hiss, a hum or a game
  left on in the background kept a sliver lit, and the ring never went clear. The rings have their own scale now: nothing
  under -50 dB, fading in to -40 dB, and from there as before (what speech and music light is unchanged; the dials, their
  numbers and the mixes are not touched).

**The bug report**
- Each channel's level as the report was made, You and Stream in dB after the channel's own level, and whether its ring
  shows clear: a ring that does not go clear says which channel and how loud.
- *play back 5 s:* instead of *hear myself:* for the last try.

**The guide**
- The tray icon was still described as one colour that follows the panel's theme (0.16.0-beta.5 changed it); it says the
  logo's colours now.

**Tests changed, and why**
- No test was changed. The robot's silent-ring check still passes: its ring goes from sound to silence, which the new scale
  leaves clear as before.

## 0.16.0-beta.5
**Fixes from the beta.4 bug report.**

**The tray**
- The tray icon is Sluice's logo: its colours (cyan-white, the orange level bar) and its dark edge, which holds on a dark
  panel and a light one alike. The frame turns green while you talk and red while the mic is muted (the bar becomes a red
  minus); the logo fades when Sluice is not connected. It was one flat colour that followed the desktop's theme
  (0.15.0-beta.29), and did not look like the logo. tools/logo.py draws it; tools/make-logo.py made the 24 pictures again.

**Apps and games**
- **A Proton game goes straight to Game.** Its first sound can come from one of Wine's own programs (svchost.exe), which
  did not carry the game's Steam number, so it went to Desktop and moved to Game only when the stream took the game's name,
  4.8 seconds later in the report. The Steam number is now also read from the programs that started it (up to eight up),
  and from Proton's own variable, STEAM_COMPAT_APP_ID.
- **An app that played for only a moment is still asked about.** The question went only to apps playing at the moment
  Sluice looked, and not while another message showed: DaVinci Resolve played five times in four seconds, just after OBS
  opened, and was never asked about. Apps that played on Desktop are now remembered for five minutes.
- **A game listed twice on one channel keeps only its Steam entry**: *cs2* beside *steam:730 (Counter-Strike 2)*, and
  *shredabillion.exe* beside *SHRED A BILLION*, from before Sluice knew games by their Steam number. When the game plays
  and its sound gives both names, the older one is taken off; only on the channel that holds the Steam entry, and never
  Wine's or Proton's own names (*wine*, *proton*, *svchost.exe*), which may be there for other games too.

**The bug report**
- The window: how far the cards were shrunk to fit and whether the mic card narrowed (0.16.0-beta.4), and whether the
  silent-microphone warning was said this session.
- Apps Sluice placed by itself (a desktop service to System, a Steam game to Game) are listed apart, with why, as *new apps
  placed by themselves*; they were listed as *asked about* (plasmashell), though they never were.
- App moves: the last 30, one line for each app and channel with how many times and how soon, and how a Steam game was
  known (by its own program, or the one that started it). One game's streams filled all ten lines.
- OBS: *connected to OBS 33.0.3*; closed, *the last OBS seen was 33.0.3*. The version stood at the end of the sentence
  ("not open (Sluice connects when it opens) 33.0.3").
- Installed: the date in the note for a copy from before 0.15.0-beta.27 is when the note was written, once, and read like
  the last update's date; it says *(noted 2026-12-18)*, and the last update follows, from the log (*last updated
  0.16.0-beta.3 -> 0.16.0-beta.4, 2026-12-19 00:14 UTC*).
- The tray: *the logo's colours*, instead of *light icons*.

**Tests changed, and why**
- Two OBS tests expected the old wording: *connected 31.0* is now *connected to OBS 31.0*, and *connected 33.0.3, streaming*
  is now *connected to OBS 33.0.3, streaming*. The words changed (above); what they check is the same. The first also checks
  the new closed case (*the last OBS seen was 33.0.3*).
- New Rust tests: *a_steam_game_is_known_by_protons_variable_and_through_the_program_that_started_it*,
  *app_moves_are_grouped_and_say_how_a_game_was_known*, *the_install_line_says_when_it_was_noted_and_the_last_update* and
  *apps_placed_by_themselves_are_not_listed_as_asked_about*.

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

## 0.15.0-beta.19
**The window, gone over** (from a tester's notes on beta.18): Audio health that measures again, Settings and Help you can
find your way around, dials that turn one dB per notch, icons that fit, and everything inside its window.

**Audio health**
- It shows real numbers again. Beta.16 to 18 showed fixed text ("Audio healthy", 11 ms, 48 kHz, 0 crackles), whatever
  happened. Now: the state (healthy, crackling, breaking up, as the Python window's rules said), the delay and the sample
  rate as PipeWire runs them, the crackles counted, a strip of the last ten minutes, and when the last one came and how
  many while Sluice itself ran late (`rust/sluice_app/src/health.rs`).
- **Delay** is a button there: the four sizes (5 to 43 ms) with a word on each, changing at once. After crackles a **Fix**
  button offers the next size up. The delay is no longer in Settings.
- The top bar's light says *Crackling* or *Breaking up*, and the tray icon gets an amber or red dot (blue for an update).

**Settings**
- One design for everyone, in four sections on the left: **Look**, **Your desktop**, **Updates**, **Your settings**. Each
  choice's name and a short note are on the left, its control on the right. Only the choices for the look in use show
  (the accent colour and dial readouts for Console, the background for Glass).
- The KDE (Kirigami) Settings page is gone. It held the same choices in another order, was never drawn in the tests, and
  was what KDE users saw.
- What was in the Help menu but is a setting is here now: starting at log-in, the applications menu, desktop widgets,
  controllers, the window's size, the folders, resetting and uninstalling. New: **When I minimize the window** (saved
  since the Python window, but the Rust window ignored it until now) and **Tray icon**.
- Clearer switches and buttons (Qt's own were small grey boxes), here, in the effects and in Set up your apps.

**Help (?)**
- A panel in Sluice's look instead of a plain menu of some twenty-five items: *Get going*, *Something wrong?*, *While
  you stream* and *Sluice*, each item with a line saying what it does.

**Dials**
- The mouse wheel turns a dial by one dB per notch, on whole numbers. Smooth-scrolling wheels and touchpads send a notch
  as many small steps, and each moved a dB; quick notches could also be lost while a change was on its way.
- Home or a double-click puts a dial back to 100%, and Enter or a right-click lets you type a level ("-6", "80%"). The
  README and the shortcuts list promised these, but the Rust dial did not have them.
- No coloured glow in the middle of the dials, in either look.
- The dial readouts stop drawing while the window is hidden or minimized, and the meters update four times a second
  instead of up to sixty while only the tray shows (unless desktop widgets are out).

**Icons**
- The tray icon is drawn for the tray: no dark badge, a bolder ring and S filling its square like the other icons. It
  looked smaller because the badge vanished on a dark panel. It comes in colour, white (for a dark panel) or dark (for a
  light panel), drawn at 128 pixels so it stays sharp.
- The window gets its icon at every size, and the small sizes (16 to 32 pixels) have a bolder ring and S. Only the
  256-pixel render was given before, and the title bar shrank it until its thin, shiny ring and S turned to mush. The
  menu's scalable icon is a little bolder too.

**Fitting the window**
- Dialogs are never taller or wider than the window: what does not fit scrolls, with the title and buttons kept in view.
  Dialogs whose text was in a fixed-height box (the setup check, what's new, uninstalling) are as tall as their text.
- The top bar no longer runs into itself in a narrow window (it drops the version number and shortens a few words).
- The channel cards are tall enough for their mute buttons, which sat on the card's bottom edge.
- *Reset its size* never makes the window bigger than the screen. Ctrl+Shift+O opens On Air, as the README said.

**The log and the bug report**
- The window writes what happens to the log again: each device made or taken away, each app moved (and from where),
  link changes, start-up and shutdown, and crackles (at most every ten seconds, with the buffer and the load). Beta.16 to
  18 wrote almost nothing, so a report could not show what went wrong.
- The command line (bin/sluice-cli) no longer starts a "session" in the log when the window starts it; its lines are
  marked "(command line)".
- The report's list of links keeps the name of a port linked to Sluice above its link. Lines such as
  "|<- sluice:out_monitor_L" stood under nothing.
- The microphone panel says whether you hear yourself, and "Ctrl+M to unmute" while muted.

**The old Python environment**
- Copies installed before beta.17 still had their Python environment (`.venv`, several hundred MB). install.sh removed
  it, but updates did not. When the window starts, it is removed, after the `sluice` command an old install.sh wrote
  (which may start that Python) is pointed at the new programs. A `sluice` command that is not Sluice's is left alone.

**Tests**
- New: Audio health's rules (counting, the states, the delay offered, the strip, the words), the bug report keeping a
  port's name above its link, the old Python environment going and the old command pointed at the new programs, and the
  tray style kept in settings and refused when unknown.
- The window's drawing test draws 51 parts (it was 39): each Settings section and the Help panel are new parts. A view
  can be drawn at a given window size (`SLUICE_SNAPSHOT_VIEW=help@1000x640`), which found what did not fit. No test
  was loosened.

## 0.15.0-beta.18
Fixes for beta.17; nothing else changes.
- Measure my room could wait for ever if the recorder (pw-record) stopped answering, or filled a pipe nobody read with
  its warnings: it now gives the recorder five seconds to finish and keeps its messages in a file.
- Tests: the PipeWire tests could hang (one GitHub run waited 77 minutes). Every PipeWire command and `sluice ctl` in
  them now has a time limit, each test has five minutes in all, and they say which step they are on, so a hang fails
  in minutes and shows where. The window test tells the window to quit when it is done instead of waiting for a
  32-second clock a slow machine could beat, and reads `sluice ctl`'s whole answer before searching it (`grep -q`
  stopped reading early and cut it off). What they check is unchanged.

## 0.15.0-beta.17
**Rust only.** Sluice is now two Rust programs and nothing else: the window (bin/sluice-window, Qt Quick) and a new
command-line program (bin/sluice-cli) for everything besides the window. The Python window, its helpers, its tests and
the Python audio engine package are gone, and installing Sluice needs no Python.

**The command line, in Rust** (bin/sluice-cli; it links no Qt, so it works even where the window cannot start)
- `sluice --diagnose` (and `--self-test`): PipeWire, WirePlumber and pipewire-pulse running, whether the window can
  start (and the command that installs Qt Quick when it cannot), sound cards with an unused microphone input, the
  applications-menu entry, and KDE's optional extras. `--self-test --quick` checks that this copy is whole.
- `sluice --report [FILE]`: the bug report, cleaned of your name, your computer's name and anything like a password.
- `sluice --cleanup`: Sluice's devices left behind (by a crash, or by an older Sluice) are taken out, and your default
  devices, the buffer and WirePlumber's memory go back as Sluice found them. Only when Sluice is not running.
- `sluice --install-desktop`, `--uninstall-desktop`, `--autostart window|minimized|off`.
- `sluice --uninstall` (with `--keep-settings`, `--clear-caches`, `--remove-git-folder`, `--yes`, `--dry-run`): the same
  list first, the same rules (a git clone stays unless you say so, another program's `sluice` command is never touched),
  and the same check that nothing is left.
- `sluice --update`, `sluice --rollback`, `sluice ctl ...` (the Stream Deck buttons), `sluice --help`, `sluice --version`.
- `bin/sluice` sends each command to the window or to the command line. When the window cannot start (Qt Quick is
  missing), it says what to install for your distribution, in the terminal and as a desktop notification.

**The window**
- New in Help: *Check my setup* (the setup check), *Start Sluice when I log in* (no, with its window, minimized), *Add
  Sluice to the applications menu*, and *Uninstall Sluice* (the list first; Sluice closes, then removes itself and checks
  that nothing is left).
- `--minimized` (to the tray when you keep Sluice there, otherwise to the taskbar), `--reset` (fresh settings; the old
  ones are kept as config.json.bak), `--debug` (every detail in the log).
- A menu entry or login entry written by an older Sluice is brought up to date when Sluice starts.
- **Everything the Python window had, in the Rust window** (they were left out of beta.16's window):
  - Settings › Audio › **Buffer** (256 to 2048 frames; it changes at once, and yours goes back when Sluice quits);
    Settings › Appearance › **Smoothness**, the **accent colour** (the Console look), **Show levels as** (percent, dB or
    both), and **your own picture** behind the glass.
  - Settings › **Your settings**: **Export**, **Import** (used at once; your previous ones are kept as
    config.before-import.json) and **Restore earlier settings**. The window keeps the last five versions again (one every
    15 minutes at most) and a copy before each new version.
  - **Measure my room** (on the Noise Gate: the threshold just above your room's noise, and the Noise Reducer starts from
    that noise), **Measure my room's echo** (on the Echo Reducer: clap once), and **Check my voice level** (on the Noise
    Gate and the Compressor: how much to raise or lower the microphone, added with the Gain effect if you want). The same
    rules and words as before; the recording is made from the microphone itself, before Sluice's effects.
  - Help › **Set up your apps**: a card for Discord, OBS, games, browsers and music, and calls, with steps and checks that
    tick themselves, and what needs a look at the top (an app on Desktop with a button to give it a channel, a call app
    hearing your microphone directly with a button to give it Sluice: Mic, OBS's sources by name with Copy buttons).
  - **Apps that set themselves up**, as before: OBS recording Desktop Audio gets everything but your mic (the feed), and a
    voice app that picked your microphone by name hears Sluice: Mic. Both can be switched off on that page.
  - **Skip this version** (Settings › Updates): the daily check passes over it; Check for updates still shows it.
  - Help: **Hear my stream** (Ctrl+H), **Refresh devices and apps**, **I heard a glitch** (Ctrl+Shift+G), Desktop
    widgets › **Show or hide** and **Close all**, Window › **Full screen** (F11), **Reset window size** and **Hide to
    tray**, **Open folder** (settings, logs), **Reset all settings to the defaults** (yours kept as
    config.before-reset.json), **Keyboard shortcuts** (F1), **About Sluice**, **Join the Discord**.
  - Settings in Kirigami's style (KDE) now have the update buttons too (Check, Download, Restart, Go back), as the other
    Settings do.
  - **Dial readout** (Settings › Appearance, the Console look): the sixteen live displays under each dial's number,
    from pulse bars to code rain, on every dial, each channel its own, or chosen by the channel's kind, with the
    choices you saved before. They follow Smoothness and hold still with Reduce effects.
  - Tests: the bridge test (only the bridge is left of Python) now sorts the file names itself. It listed them in the
    order the shell gave, which follows the computer's language: with en_US, `engine.py` came before `__init__.py` and
    the test failed though the files were right. What it checks is unchanged.
  - Tests: the window's drawing test has a new part (`readouts`) that draws all sixteen styles; settings tests check the
    readout choices.

**Copies installed before 0.15.0-beta.17** update as before: a few lines of Python are left in sluice/ only so that
their Python updater can try out this version and start it; they hand straight over to the Rust program and bring the
menu entry up to date. `install.sh` removes the old Python environment (.venv). The bridge goes in a later version.

**Installing**
- `install.sh`: no Python and no virtual environment. A release carries both programs ready-made; a source checkout (a
  git clone) builds them, and says which packages that needs (Rust, clang, PipeWire's and Qt 6's development files).
- `get.sh` (the one-command installer) needs no Python either: sha256sum, and unzip (or bsdtar).
- `uninstall.sh` runs the installed copy's uninstaller, so run from a download it removes the installed Sluice, not the
  download.
- The Arch package depends on PipeWire and Qt 6 only (no Python, PySide6 or numpy) and builds the two programs.
- The distribution's package names are in bin/sluice-distro (shell), which the installer and both programs use.

**Under the window**
- The audio engine (rust/sluice_dsp) is a plain Rust library: its Python module, the wheel and maturin are gone.
- `sluice --cleanup` takes devices an older Sluice made with pactl out by unloading their module (destroying such a node
  from outside made pipewire-pulse fail, found by the new test against a real PipeWire).

**Checks**
- New tests for what came back: the measurements on made-up rooms, echoes and voices, reading pw-record's files, the
  routing rules for OBS and voice apps, reading what apps record, the app-setup page's cards, the settings files'
  checks and the backup names, the settings' allowed values. Against a real PipeWire: Measure my room records a microphone
  and finds its noise, and OBS's Desktop Audio and a call app are set up as they start recording.
- The tests are Rust and shell now: each crate's own tests (the engine's effects on real signals, the window's engine,
  edits, control socket, MIDI, OBS, report and updater, the command line's menu entry and setup check), the window drawn
  in every look, and the script tests (tests/run.sh): the installer, the uninstaller, the menu entry and start script,
  the `sluice` command, get.sh with no Python on the PATH, the bridge with the old updater's own try-out, and the release
  rules. Against a real, private PipeWire: the window (as before) and the command line (the checks and the clean-up).
- scripts/check.sh: "python" checks only the bridge and the developer tools (tools/*.py); "rust" checks the three crates;
  "tests" runs the script tests. The Python test suite went with the code it tested (about 1,300 tests); the tests that
  mattered for what is left were written again, for the Rust programs and the scripts.
- tools/make-logo.py draws the tray's pictures itself (they were drawn by the Python window's code); the files it makes
  are the same.

## 0.15.0-beta.16
**A new window, in Rust.** Sluice's window is now a Rust program drawn with Qt Quick (bin/sluice-window): no Python in
the window, the engine or the service. It has the new look in both looks, reads and writes the same settings, and runs
the audio engine itself. The Python window stays for this one beta as the fallback (`sluice --old-window`), and still
answers the helper commands the new one does not have yet (`--report`, `--diagnose`, `--cleanup`, `--install-desktop`).
The beta.15 reports are fixed too, and the Python window has the new look as well.

**The new window**
- **The engine, in the window's own program**: Sluice's devices ("Sluice: Desktop", "Sluice: Broadcast", "Sluice: Mic",
  each channel's own), the default output and microphone (yours come back when Sluice quits, or after a crash), the
  buffer, every link, every app moved to its channel with the service's rules, each channel's effects (a knob is heard at
  once; the Echo and Noise Reducers side by side are one pass, as before), the faders and mutes, and the meters. It takes
  the defaults again when WirePlumber restarts, and connects again when PipeWire comes back.
- **A silent link is mended**: against a fresh PipeWire, about one start in four left some of the links PipeWire had just
  made carrying no sound (found by a new test that plays a tone through an app and measures what reaches the
  headphones). The window notices a port that gets no sound though it is linked, and makes its links again within a
  second. (The Python window may have the same trouble: its tests never measured the sound.)
- **Everything the window does**: dials (drag, the wheel, the arrow keys), mutes, links, the voice chain with its IN/OUT
  bar, the Effects window (every setting, add, remove, move, the voice chain), channels added, renamed, given a colour,
  inputs and apps, or removed, the headphones' device, Broadcast's master, the Show switch, On Air, the first-run tour,
  What's new, Settings, Text size and Reduce effects, Ctrl+M (mute your microphone), Ctrl+, (Settings), Ctrl+Q.
- **Around the window**: the tray icon (lit while you talk, red when muted, grey without audio; a click shows or hides
  Sluice; closing the window keeps Sluice in the tray if you chose that), desktop widgets (your microphone, a channel's
  dial, a mix), `sluice ctl` and Stream Deck buttons (the control socket, still yours only), the menu's global keys
  (Meta+Shift+M, Meta+Shift+O), MIDI controllers (your controls.json as it is, with a Learn button), OBS (found from OBS's
  own settings; its password is still never kept), the bug report (shown in full before it is saved, cleaned the same
  way), and updates.
- **Updates, as before and fail-closed**: the release's checksum file must be signed by one of Sluice's two keys and the
  zip must match it, or nothing is installed; the update goes in when Sluice starts next, and "Go back" (or
  `sluice --rollback`) puts the old version back. The AUR package is updated by your package manager.
- **Settings**: Kirigami's where KDE's libraries are installed, Qt's own controls everywhere else (the same choices).
  The Kirigami version could not be tried on the machine this was built on (it has only the Qt 5 Kirigami): a tester on
  KDE, please say whether Settings opened in KDE's style.
- **What it needs**: Qt 6's Qt Quick (`qt6-declarative` on Arch; the installer says the packages on other distributions).
  Without it, `sluice` starts the Python window as before. The window in the release zip is built against Qt 6.4 and
  glibc 2.39, so it runs on Arch, Fedora 40+, Ubuntu 24.04+ and Debian 13; it was also run on Qt 6.12. The AUR package
  builds it from the source.
- **Its log** is the same file as before (~/.local/state/sluice/sluice.log).

**Under the window**
- The audio engine (sluice_dsp, still 0.17.0) builds as a plain Rust library too ("python" is now a feature, on for the
  wheel): its PipeWire node and control connection have a Rust side the window uses and a Python side that is the same as
  before. The node also counts the blocks each port got no sound in (what mends a silent link).

**The beta.15 reports**
- **The new audio engine is put in after an in-app update again.** After updating from inside Sluice, the restart is the
  same program, and it still carried the marker that said "an engine was already tried" from the update before; so the
  new engine was never put in, and Sluice ran on its Python fallback. The marker now names the engine it tried, and is
  cleared once the engine loads. (If you are on beta.15 now: really quit Sluice and start it from the applications menu,
  or just update; beta.16 puts the engine in.)
- **The bug report says which kind of widget grew** since the first minute (a beta.15 report had the widgets go from 749
  to 1,783 in 52 minutes, which could not be reproduced here). The counts are class names only ("ChannelCard +8").

**The new look**
- **Dials with depth** (rendered in Blender as light and shade, so they take every theme's colours). Console: the dial
  sits in a deeper well with a lit lip, its ring on a raised bezel, and the dial's colour glows in the well, brighter with
  the sound. Clean: the glass dips under the dial, and the arc lies in a soft channel with a faint glow.
- **Silver**, as hardware: Console's needle is polished silver with a bead at its tip, and the bezel has a brushed silver
  lip. Clean's set point is a silver bead, the arc's channel has a silver rim, and round buttons have a hairline silver
  edge. Both rims are open at the bottom, where the dial's name is. The colours keep their meanings.
- **Clean's backgrounds** (Aurora, Midnight, Graphite) are rendered: soft light on dark satin, sharper than before. Your
  own picture works as before; one that cannot be read shows Aurora.
- **The voice chain**: the teal band behind the modules and the IN and OUT meters at the sides are gone. Each module sits
  in a rendered seat (Console) or on a raised frosted tile (Clean), with silver (Console: a lip around the small arc;
  Clean: a bead where the arc has got to). Under the modules, one bar: IN fills from the left, OUT from the right, and
  they meet in the middle only at full scale, turning amber and then red as they get there; a silver mark is the middle,
  and the levels are at the ends ("IN −16", "−13 OUT"). Only the bar is drawn again as your voice moves, not the modules.
- **A new logo**: Sluice's dial ring, Listen blue turning into Broadcast orange and open at the bottom, with a slim silver
  S lying on its side. The rendered version is the app icon at large sizes (the window, the task switcher, About); a flat
  version is the tray and the small sizes, with a bolder S at 32 and 16 px. The tray's states are as before: talking
  closes the ring in bright green, muted fades it with a red ring and badge, disconnected is grey. The AUR package
  installs the PNGs as well as the SVG.

**Checks**
- New: the window's own tests (cargo test: the engine's names and gains, the effects, the edits, the control socket's
  commands, MIDI bindings, the updater's unpacking, swap and going back, OBS's settings and a sign-in to a pretend OBS, the
  report's clean-up); tools/test-window.sh draws every part of the window in every look and fails on any QML error,
  on the Qt it was built with and on the newer Qt PySide6 carries; tools/test-window-pipewire.sh runs the window against a
  real, private PipeWire (devices, defaults, buffer, links, an app moved, its sound measured at the headphones, sluice ctl,
  WirePlumber restarting, everything given back). scripts/check.sh runs all of these (the window's parts are skipped,
  and say so, where Qt 6's development files are not installed).

**Fixed before release**
- The window's drawing test looked for the window only in rust/sluice_app/target, so where Cargo builds somewhere else
  (CARGO_TARGET_DIR, or a Cargo setting) every part failed with "no picture" and no reason. The checks now ask Cargo
  where it built the window (tools/window-path.sh); a missing window program is said plainly, once; and a part with no
  picture now shows how the window ended and the last of what it printed.
- tools/make-release.sh leaves out the window's build folder (rust/sluice_app/target), as it does the engine's.
- scripts/check.sh repeats each failed test by name at the very end of a test run ("FAILED: <test> - <why>", and as a
  GitHub error), so the name is there when only the last lines of a long run are shown.

**Tests changed** (each because the design it checked was changed on purpose)
- tests/test_drawing_budget.py: the meter-drawing budget is timed in the CPU time Sluice's own thread used, not on the
  clock. With the checks' other job building the Rust window at the same time, the clock also counted the time other
  programs had the CPU, and a look using 3% of its budget failed as too slow. The budget (1.5 ms) and the work measured are
  unchanged, and 2 ms of extra drawing work is still caught.
- tests/test_launcher.py: the menu's launch script now runs bin/sluice when the Rust window is built beside it. The
  tests of the Python launcher pretend the window is not built (they were failing only because it was, in the checkout),
  the command-line test expects bin/sluice or Python to match what is there, and a new test checks the Rust case
  (runnable window: bin/sluice; missing or not runnable: Python).
- `test_crash_trail_and_menus.py`: the logo checks looked for the old colours (a blue S, green arcs, an S from Inter
  Bold); they look for the new logo's colours and silver S. The checks for no square, transparent corners, every PNG size
  and the icon's width are unchanged.
- `test_015_beta11.py`: it checked that the IN and OUT meters were shown beside the modules; it checks that they are
  hidden and that the bar has its room inside the panel.
- `test_efficiency.py`: the snapshot check took "MicRing" (a class name in the new widget counts) for the channel named
  "Mic"; the counts are checked to be class names, the rest as before.

## 0.15.0-beta.15
Sluice's inner workings move into a Rust service. The window is the same; what it asks and shows is decided underneath
it. The service lives in the audio engine's library (sluice_dsp, now 0.17.0) and runs inside Sluice's own process: there is
no second program to start, stop, update or go back from. Where it waits for something (the control socket), it has
threads of its own.

**What runs in the service**
- **Settings**: reading the settings file and checking every value in it (the same rules, the same results), writing it
  whole or not at all, and the backups (the last five versions, at most one every 15 minutes, and one before a big update).
- **The control socket** (`sluice ctl`, Stream Deck buttons): listening, reading each request and checking it, hanging up
  on anything too large or not JSON, and the programs watching the meters. **Only your own user**: the socket's file is
  yours alone (0600, in your private runtime folder), and for every connection the system is asked who is at the other end;
  anyone else is hung up on before a byte is read (and the log says so).
- **App routing**: which channel each playing app belongs to, where its sound should go, when to move it, when to leave it
  alone (another program's output such as Discord's screen share, or something that keeps moving it back), the apps heard
  outside every channel, and which ports to link.
- **Updates**: reading version names, choosing the newest release your channel takes, finding its files, the SHA-256 of
  the download and **the minisign signature**, accepted from either of Sluice's two keys and only from them. (The
  `cryptography` package is no longer needed for that.)
- **The bug report's clean-up**: your user name, computer name, home folder, serial numbers, addresses, Steam account ids
  and anything that looks like a password or token are replaced, with the same rules in the same order.
- **Controllers**: MIDI bytes read into events, and what a fader, an encoder or a button does under its binding.
- **OBS**: the WebSocket handshake, the frames and the sign-in answer. The password is passed through and kept nowhere.

**What stays in Python for now**: the window itself (it is replaced in beta.16), and the plain errands around the
service: fetching a download, reading a MIDI device's file, gathering the report's sections, the OBS connection's socket.
The Python versions of everything above stay as the fallback until beta.16: Sluice runs on them with an engine older
than 0.17.0 (the minutes after the update, until the new engine is in), without the engine, or with `SLUICE_NO_RUST=1`.

**Proven equal**
- Every test (now 1,307) runs twice in the checks: against the service, and against the Python fallback.
- New: `tests/test_015_beta15.py` compares the two directly on made-up inputs: 1,500 settings files with wrong and odd
  values (the comparison was checked to catch a changed rule), 400 steps of apps starting, stopping, being moved back and
  failing to move, 3,000 version names, 600 release lists, signatures good and bad, the bug report you sent on December 6
  (already cleaned) plus 200 mixed-up texts for five different user and computer names, 300 MIDI byte streams and 2,000
  bindings, and 200 WebSocket frames.
- Going back: beta.14's and beta.13's own code, with engine 0.17.0 still installed (going back keeps it), read what this
  version saves and run their audio; what they save, this version reads.

**Before and after** (measured here, offscreen with the demo layout, beta.14 and beta.15 taking turns; your computer will
differ, and the bug report now shows yours):
- Start-up to the window shown: 0.585 s and 0.59 s (median of ten each).
- CPU with the window open: 2.49% and 2.60% of one core (median of four 30-second runs): the same within the noise.
- Memory with the window: 142.0 MB and 142.7 MB.
- The parts themselves were already small. Through the service, a signature check takes 0.08 ms (Python: 0.19), the
  SHA-256 of 64 MB 48 ms (53), cleaning a 31 KB report 10 ms (7), one pass of the app rules 0.07 ms (0.02) and reading the
  settings 0.3 ms (0.1): asking the service costs a little for the tiny ones. None of it is noticeable: the rules run
  twice a second, the rest once in a while.

**The bug report**
- A **Service** line under the engine line: which parts run in the service, or why Python does them.
- **Before and after**: this version's CPU, memory and start-up next to the version before's, from each one's last
  session of two minutes or more. (Sessions of beta.14 and before did not note their version; the first comparison calls
  it "the version before".)

**Updating, installing, going back**
- beta.14's updater installs beta.15 as any update; beta.15 then puts in engine 0.17.0 from the release (ready-built), or
  builds it where none fits the computer. Until then the service is not there, and Sluice runs on Python as in beta.14.
- The release workflow is **not changed**: it builds the engine from the source as before, and the new libraries come
  with it (Cargo.lock pins them). The Arch package and the installer change only their version.
- New Rust libraries, all GPL-compatible: serde_json, ed25519-dalek, curve25519-dalek, blake2, sha2, sha1, base64, regex,
  fancy-regex, libc. Their licenses are in docs/THIRD-PARTY.md.

**Tests changed, and why**
- `test_015_beta13.py::test_the_engines_number_is_the_same_everywhere` named 0.16.0; the engine is 0.17.0 now. It still
  checks that every file says the same number.
- `test_015_beta13.py::test_a_connection_from_another_user_is_hung_up_on` stood in for another user by replacing a
  Python function, which the service never calls. Both versions now take the other user's id through `pretend_peer_uid`;
  the test checks the same things (hung up on, nothing kept, your own connection accepted). It also waits (up to 3 s) for
  your connection to be accepted, which the service does on its own thread, instead of assuming ten turns of the window's
  loop are enough: on a busy computer they were not (found by running these tests with the processor kept busy).
- `test_window_sizing.py::test_control_watch_streams_and_cleans_up` likewise waits (up to 3 s) for a watcher that left to
  be cleaned up, instead of assuming twenty turns of the loop. It checks the same: nothing keeps running after it leaves.

## 0.15.0-beta.14
Fixes from the beta.13 reports. **Not in this version:** the Rust service (Sluice's inner workings moved out of Python).
It was planned alongside these fixes and is not started; the fixes are released now so they can be tested, and the service
is the next beta. This version runs on the same Python core as beta.13, and the audio engine is unchanged (0.16.0).

**Fixed: the window flickered, and parts went black, when OBS closed**
- OBS has several sound streams. As each one went, every channel card threw away its app tags and made them again, and
  a name label jumped between one line's height and two. A card now makes its tags again only when what it shows has
  changed (its apps, their locks, the look or the theme); the *Add channel* card likewise.
- After a change, the whole channel area is painted again (at once, and once more a moment later).
- Measured with a stand-in for OBS with seven streams: closing it made no other card rebuild (each was rebuilt seven
  times before), and resize events fell from about 364 to 3.
- **Not reproduced:** the black patches never showed on the development computer (it has no screen), so that part is
  fixed by reasoning, not seen fixed. If parts still go black, please send a report.

**Fixed: more CPU with the window open** (a report: 4.4% became 8 to 9%)
- The voice chain's band and the modules over it were drawn 20 times a second whatever happened. They are now drawn only
  when what they show changes. Measured with a silent microphone: from about 170 repaints a second to 3.

**Fixed: a white circle around a dial**
- The dotted ring is the keyboard's focus mark. It showed after a click too, and stayed while sound moved the dial, so
  it looked like part of the meter. It now shows only when a dial is reached with Tab (or a shortcut), or once you use the
  keys on it. In both looks.

**The bug report**
- "Last rebuild" is now **Engine last put in**, with how: *installed ready-built* or *built here*. (Before, a ready-built
  engine left an old build's date there.)
- Under Memory: how many Python objects and widgets are alive now, and how many after the first minute. If memory grows
  and these do not, it is memory not yet given back, not a leak. In the tests here (the Effects window, the On Air
  panel, metering, six reports, 3,000 OBS events) none of them grew; a long session's report will say more.

**Tests**
- New: `tests/test_015_beta14.py` (8 tests) for the above.
- Found by the Python 3.10 run before release, and fixed: the new delayed repaint first used a bare timer that outlived a
  closed window and crashed. Its timers now belong to the channel area and stop with it (one of the 8 tests).
- Found by StowLock on the first beta.14 zip, and fixed: a card's light (lit while its channel makes sound) was part of
  what was compared, so a card still made its tags again each time it lit or went dark. The Mic card did that during
  `test_a_cards_tags_are_made_again_only_when_they_differ` on a real computer and the test failed; here the timing never
  fell that way. The light is no longer compared (the tags change their light where they are), and the test now lights
  every card and lets it go dark on purpose, so it no longer depends on timing. The test was not loosened: it checks more.
- The widget count in the report counts the widgets Python holds; it does not ask Qt for a list of every widget.
- Changed, and why: `test_report_files_and_lock` looked for the words "Last rebuild"; the line is now "Engine last put
  in: … (built here)". `test_update_install` compared the whole saved record, which now has a `how` field. Neither is
  looser: both check the new text and field.

## 0.15.0-beta.13
Two new built-in effects, VST3 plugins retired, and a smaller install. **Not in this version:** moving Sluice's inner
workings (settings, app routing, OBS, updates, reports, controllers) from Python into a Rust service was planned for it
and is not done: it is some ten thousand lines whose behaviour about 1,280 tests pin down, and it could not be moved and
proven equal in one build. Nothing of it is half-done in here: this version runs on the same Python core as beta.12.

**New: De-esser**
- A built-in effect that tames harsh "s" and "sh" sounds. The sound is split at 5 kHz; when the top jumps out over the
  rest (an "s"), only the top is turned down, by the *Amount* at most (6 dB to start with, up to 12), within a
  millisecond, and let go over 40 ms. A vowel passes untouched (measured: nothing changes).
- Add it from the Effects window's *Add*. It always runs after the EQ and before the Compressor. It is not put on anybody's
  chain by itself, and *Use the recommended chain* leaves one you added where it is.
- In the voice chain its arc shows what it is taking off right now, so it lights on each "s". In both looks.
- In Rust (the audio engine) with a Python twin; the two give the same samples (tested at 44.1, 48 and 96 kHz).

**New: AI noise removal**
- The Noise Reducer has a **Kind**: *Standard* (as before) or **AI**: RNNoise, a small neural network, through the
  nnnoiseless library (BSD 3-Clause; docs/THIRD-PARTY.md). It also follows noise that changes: a keyboard, a dog, a fan
  speeding up. *Reduction* is the most it takes off, as for Standard.
- Measured here: fan-like (brown) noise down by the full Reduction (12 dB at the default, 24 at the top); pink noise by
  about 11 dB; a voice-like test sound alone within about 3 dB. On pure white hiss with nothing else it does little (about 1 to 3
  dB): the network takes it for part of a voice. Standard does better on that, so try both.
- It adds 10 ms of delay (it works on 10 ms frames) and costs about 1.3% of one processor core for a stereo microphone
  (measured here; it will differ on your computer). It works at 48 kHz: at another rate Sluice uses Standard and the
  Effects window says so. Without the Rust engine (it is always there in a normal install), Standard is used.
- Choosing the Kind makes the effect again and rebuilds the channel's chain (as switching an effect on or off does); the
  chain stays in the Rust audio path, with no Python in it. Measure my room's noise profile is kept for Standard.

**Removed: VST3 plugins**
- Sluice no longer loads VST3 plugins. (They have not been offered since 0.15.0-beta.1; one already on a channel still
  loaded.) A plugin needed Python for every block of sound, and one that crashed took your audio with it.
- A plugin on a channel is taken off when the settings are read. *Needs a look* names it and its channel, once, until you
  dismiss it. Your other effects and every setting stay as they were. The plugin's saved entry is kept in the settings
  file (under `retired_effects`), not thrown away.
- **pedalboard is no longer needed to run Sluice** (it hosted the plugins and was the fallback for Gain, High-pass and
  EQ; the Rust engine has those). It is now only a tool for the tests, which compare the Rust effects with it. A new
  install is smaller, and the Arch package no longer depends on it. An install that already has it keeps it, unused.
- The Effects window's plugin-only controls are gone (the move arrows and "Open plugin window" were only for plugins).

**Changed**
- The audio engine is 0.16.0 (it was 0.15.0): the De-esser and the AI reducer are in it. An update puts it in from the
  release zip as before; Sluice asks for it if it finds the older one.
- **The control socket accepts only your own programs.** Its file already let only you open it. Sluice now also asks the
  system who is at the other end of each connection and hangs up on any other user. Without `XDG_RUNTIME_DIR` (rare), the
  folder in /tmp is used only if it is yours and nobody else can write to it; otherwise Sluice runs without the socket
  (controllers and the `sluice` commands that talk to a running Sluice then say so) instead of trusting it.

**Going back to beta.12** (tested with beta.12's own code reading a settings file this version saved): every channel,
level and older effect is there. beta.12 does not know the De-esser: it keeps it in the list, switched out, and says so
in the log. It ignores the Noise Reducer's Kind (Standard is used).

**Tests**
- New: test_015_beta13 (22 tests): the De-esser in Python and Rust; the AI reducer's reduction, delay and length; the
  whole voice chain built and run **with pedalboard made impossible to import**; real blocks through the Rust graph with
  both new effects against the Python graph; a saved plugin taken off, kept and named once; beta.12 reading this version's
  settings; the socket's checks; the Effects window and the voice chain in both looks.
- Changed on purpose, each because VST3 loading is gone or the engine's number changed:
  - test_effects: the six tests of finding, loading and saving VST3 plugins are replaced by one: an entry of that kind is
    never loaded, says why, and nothing crashes.
  - test_model's round trip no longer carries a VST3 entry (the new test covers what happens to one).
  - test_logging_report expects the new reason in the log ("no longer loaded", it was "not found").
  - test_015_features' engine tests follow the engine's number instead of writing "0.15.0" out.
  - test_015_beta12's package test: pedalboard is in neither list of dependencies.

## 0.15.0-beta.12
The first step toward 1.0: an Arch package, a shorter README with new screenshots, the list of what 1.0 still needs, and a
guide for people who want to help test. No new features in the app itself.

**New: an Arch package (for the AUR)**
- `packaging/aur/PKGBUILD` builds Sluice and its audio engine from a release's zip with Arch's own Python, Qt and Rust,
  and installs the applications-menu entry (with the On Air and Mute-my-microphone actions) and the icon. Its
  dependencies are Arch's own packages (PySide6, NumPy, cryptography, pedalboard, PipeWire, WirePlumber).
- `tools/aur-update.sh <tag>` points it at a published release: it downloads the release's checksum file and signature,
  checks the signature against Sluice's two keys, and writes the checksum, the version and `.SRCINFO`. The steps to
  publish it on the AUR (an account and a push there, which only you can do) are in docs/PUBLISHING.md.
- A copy installed this way is updated by the package manager. Sluice's updater now says so ("update it with your AUR
  helper, for example yay -Syu") instead of "this copy was not installed from the release zip", and the self-check finds
  the package's menu entry instead of saying there is none.
- The build was tried here step by step (the engine and app built, installed into a staging folder and started); `makepkg`
  itself was not, as it needs Arch. The first `makepkg -si` on your computer is the real test.

**New: documents on the way to 1.0**
- **docs/ROAD-TO-1.0.md**: what has to be true before 1.0, each item ticked or open: testing on other distributions and
  desktops, the AUR package published, the license decided, then a release candidate with no new features, which becomes
  1.0 after about two weeks without a serious bug.
- **docs/TESTING.md**: for testers: how to install (the AUR, or the one command with `--beta`), ten things to try in about
  20 minutes, and how to send a report (privately: it has device and app names, never OBS's password).
- **The README** is shorter (868 lines, from 972): what Sluice is, how to install it (the AUR first, for Arch-based systems)
  and how to use it. The notes on every beta since 0.15.0-beta.3 are in this changelog, not repeated there. Its *Status*
  section says what has and has not been confirmed, and links both documents.
- **New screenshots** of both looks (tools/screenshots.py now also makes the Clean one, and shows the voice band).

**Changed**
- The voice chain's IN and OUT meters turn amber above −3 dB (it was −6 dB, an ordinary speaking level) and red at 0 dB.

**Tests**
- New: test_015_beta12: the package is for this version and needs what pyproject needs, under their Arch names; the
  package's version for pacman (the same sed the script runs); what a package-installed copy says about updates and its
  menu entry; the README's links and pictures exist and it has one *What's new*.

## 0.15.0-beta.11
The look of the cards and the voice chain, a real Broadcast dial for OBS's own sound, and a fix for what looked like OBS
dropping its connection (from a beta.10 report). Everything works the same in the Console and Clean looks.

**New: OBS's own sound has a Broadcast dial**
- On the channel that carries what OBS itself plays (its audio monitoring), beta.10 showed a panel ("7 IN OBS" and a
  Sources button) where the Broadcast dial is, and the dial before it did nothing: OBS mixes its own sound into your
  stream itself. Now it is a real dial: it moves the faders of all of OBS's own sound sources together, in OBS, keeping
  their balance. It shows the loudest of them and goes no higher than 100% (OBS's faders stop at 0 dB). Its ring is the
  sound OBS plays, as you hear it. Its Mute mutes them all in OBS; unmuting leaves muted any you had muted yourself.
  *Sources* still opens each one's fader. Not connected, the dial says *Set in OBS* and the button is *Connect*.
- Laid out as every other column (a dial, its name, a row of buttons), so it lines up with Listen beside it at every
  dial size. (beta.10's Sources button sat 5 px above the Listen mute: its panel was sized from a button before the style
  sheet had given the button its height.) In the Clean look, Mute and Sources are round icon buttons.

**New: the voice chain**
- Each effect has an **arc** that fills with how hard it works: the gate when it opens, the dB the compressor takes off,
  the limiter catching a peak; the reducers work all the time. Its name and value are under the arc.
- **Your voice is drawn through the chain** as a band in your microphone channel's colour. It starts at a new **IN**
  meter, narrows under each effect that turns you down, and ends at a new **OUT** meter, with the level in dB under each.
  IN and OUT are measured (before and after the effects); the steps between are worked out from each effect's settings,
  as its value always was, and fitted to the measured OUT.
- A switched-off effect is dimmed, as a channel that is in no mix. With your microphone muted, the band empties and each
  arc shows the slash the mute buttons use. The modules are glass the band shows through, and the "›" between them is gone.
- In both looks. With *Reduce effects*, the band does not fall slowly and the arcs have no glow. In a window too narrow
  for two modules, the chain is the list of its effects, as before.
- The engine now gives the window the microphone's level after its effects (for the OUT meter); nothing else changes.

**New: the mix's name under each dial**
- On a channel's card, "LISTEN" and "BROADCAST" are under the dials, in the mix's colour, tucked into the open bottom of
  the ring (nothing is drawn there), so the cards are no taller: two whole rows still show at 1680×860. "BROADCAST" no
  longer runs into the percent. The room it leaves goes to a **larger percent** (as large as fits inside the ring at each
  dial size: the widest, "158%", is measured) and a **larger dB** (11 px at least, it was 10). Master's dials keep the
  name inside (there is no room under them). In the Clean look too.

**New: the app's own icon on a channel's tile**
- The tile beside a channel's name showed its first letter (Chat and Comms looked alike). Now it shows the app's own icon
  when one app owns the channel (Discord on Chat, your browser on Browser), the same icon your desktop shows, framed in the
  channel's colour. Otherwise, an icon for the channel's kind: a microphone, a screen, a globe, a game pad, a speech
  bubble, a note, a gear, OBS's broadcast mark, or a sound wave for any other. A cut-corner tile in Console, a round one
  in Clean.

**Fixed**
- **OBS seemed to drop its connection** (the report: "Connected to OBS" four times in five minutes). It did not: opening
  and closing the Sources window turns OBS's level meters on and off, OBS confirms that, and Sluice took each confirmation
  for a new connection. It read every source again (an answer could put back a fader you were moving) and logged
  "Connected" again. It now does neither. A connection that really ends now says why in the log and the report ("Lost
  the connection to OBS: ...").

**Tests**
- New: test_015_beta11, which checks each change in both looks at 1000, 1400 and 1680 px wide (nothing cut off, the
  OBS column lined up with Listen, the same controls in both looks).
- Changed on purpose: the beta.10 test of the OBS card checked its "2 IN OBS" panel; the panel is replaced by the dial
  (the user's choice), so it now checks the dial's place, the card's size, Sources and Connect. The dial's own behaviour
  has its own test.

## 0.15.0-beta.10
Sluice connects to OBS, and the fixes from a beta.9 report (KDE on Wayland, 1680×860, the Clean look, OBS recording
channels one by one).

**New: Sluice connects to OBS**
- Through OBS's own remote control, the WebSocket server built into OBS 28 and newer (*Tools › WebSocket Server Settings*).
  When that server is on, Sluice finds its port and password in OBS's own settings (installed normally, as a Flatpak or as a
  Snap) and connects by itself, each time OBS is open. Nothing to type. The password is read when connecting and is never
  saved, logged or put in a report. *Set up your apps › OBS › Connect to OBS* shows the state, says which switch to turn on
  in OBS when the server is off, and can turn the connection off.
- **OBS's own sound sources** (music on a start page, alerts, a video) are listed in Sluice (*OBS sources*, from the OBS
  channel's card), each with the fader OBS sends to your stream, Mute, a live level and "I hear it". Moving the fader in
  Sluice moves it in OBS, and moving it in OBS moves it in Sluice.
- **A new source is set up by itself**: a media source, a playlist or a browser source that is not monitored is set to
  *Monitor and Output* the first time Sluice sees it, so that you hear it (with Undo in the list of changes). Once for each
  source: what you choose afterwards stays. A capture (a microphone, a camera) is never set by itself.
- **The OBS channel's card**: where OBS's own sound plays into a channel, the card has **OBS sources** in place of the
  Broadcast dial. That dial did nothing there (OBS mixes its own sound into your stream itself); the Listen dial still
  sets how loud you hear it. Not connected, the card says "Set in OBS".
- **Channels OBS does not record** are named on the OBS card ("Music, System are not in OBS: your stream does not get
  them"). Connected, **Add to OBS** adds a source for each to the scene OBS is showing, after asking.
- **On Air** in the top bar says "● Live" while OBS streams and "● Recording" while it records.
- Cost: one small connection on this computer, quiet unless something changes; the sources' levels are only sent while the
  sources window is open. Nothing on the audio thread.

**New: updating from the main window**
- **One click on the update pill** downloads the new version in the background, with the progress on the pill
  ("Downloading 45%"; no window in the way), then the pill says **Restart to update**. Click it to restart into the new
  version (your settings are saved first), or carry on: it is installed when you close Sluice. A failed download says why
  and the pill offers it again. **Right-click** the pill for **What's new** and **Skip this version** (and **Restart now**
  once it is downloaded). *Update now* in the What's new window works as before, and leaves the pill saying Restart to
  update if you choose Later.
- **Sluice looks every hour** (it was every 6 hours), and when you open the window from the tray if the last look was 15
  minutes ago or more. With **Update automatically** on, it looks every hour too (it looked once, at start), and the pill
  says Restart to update once one is downloaded. An update downloaded before and not yet installed shows on the pill at start.
- **The pill sits beside the version**, which it replaces, and nothing else in the top bar moves when it appears (at the
  far right, everything after the gap slid left). When the bar is short of room its words are short ("Update", "45%",
  "Restart"), and in a narrow window it stands in for the version: in full, the bar needed 1109 px in a 1000 px window.
- **The tray icon has a blue dot** while an update is available or ready (a warning's amber and a problem's red win), and
  the **On Air panel** has the same button as the pill.

**Fixed**
- **"OBS is in Broadcast" was a false alarm** with OBS recording channels one by one: nothing records the Broadcast mix
  then, so nothing can reach the stream twice. It is only said while OBS records Sluice: Broadcast.
- **Hear my stream** played the whole Broadcast mix even when OBS records channels one by one, so you heard channels your
  stream never gets. It now plays only the channels OBS records (and says which). Sound sources inside OBS are not in it.
- **Two whole rows of cards at 1680×860.** The second row's mute buttons were under the bottom of the window. The cards'
  dials go down a size (and the rows a little closer) when that shows two whole rows; with room, they are the usual size.
- **The On Air panel from the tray's menu.** Every opening and closing is now written to the log with why, and shown in the
  report. Opened from the tray's menu or a shortcut, the panel no longer closes on the focus change the menu causes; if the
  desktop still does not show it while the window is hidden or minimized, the window opens instead. Only a click on the
  tray icon is taken for "the click that closed it".
- **Ctrl+Shift+O and Ctrl+M only work in Sluice's own windows**, and Settings suggested otherwise. From anywhere, the
  desktop now has two actions of Sluice's to run: **On Air panel** (Meta+Shift+O) and **Mute my microphone**
  (Meta+Shift+M), in KDE's *System Settings › Keyboard › Shortcuts › Sluice*. They are `sluice --on-air` and
  `sluice --mute-mic`, which work on any desktop. Meta, not Ctrl: taken system-wide, Ctrl+M would stop working in every
  other program. The applications-menu entry is written again on the first start so that it has them.
- **"Steam game 5152560".** The list of installed games was read once, when Sluice started. A Steam game it does not know
  makes Sluice read it again; a game still without a name gets the name it plays under (never its sound library's: "FMOD Ex
  App" becomes the program's own name), kept for when it is not running. The card and the list of changes use the same name.
- **Apps moved to their channel a moment late.** A program that starts playing is first put on Desktop by the audio system;
  Sluice looked twice a second. It now looks as soon as PipeWire's graph changes.
- **Switching the computer off.** Sluice now quits cleanly on a hang-up signal (the session ending) as well as on the
  signal the system sends every program before it shuts down; a session could end as "did not end normally" with no crash.
- **Console look: a muted Listen was hard to tell from an unmuted one** ("MUTE" and "MUTED", both dark). Muted, it is filled
  in a strong blue, with a line through its icon; a muted Broadcast has the line too. Filled with a crossed-out icon means
  muted: blue for you, red for your stream. The Clean look follows (a filled blue circle). The Headphones Mute has an icon.
- **Console look: "BROADCAST" touched the ring** inside its dial. The name sits a little lower, with its room measured
  where its corners are.
- **Console look: a playing card's outline** was the channel's colour at full strength: Browser's orange was Broadcast's,
  Music's yellow close to a warning's. It is at half strength.
- **Console look: the Headphones dial looked smaller when muted** (its ring went dark). Only a mute that leaves the stream
  darkens the ring.
- **Clean look: the coloured glow in the middle of a dial is gone.** Three small bars under the number say that sound is
  playing: green, amber when loud (over −6 dB), red where it clips; flat and dim when silent.
- **The report's reading of microphones** marked the pair the microphone is on as "data, not sound" on newer PipeWire,
  which writes an AU file (big-endian samples) to a pipe. AU files are read; and the pair in use is never condemned by
  that reading alone.

**Fixed before release (the project's own checks)**
- **The tests timed out where the system's D-Bus does not answer** (a sandbox's filtering proxy, a stuck bus). A new
  listener for the system's "shutting down" notice asked Qt for the system bus, and Qt waits for ever when the bus is there
  but does not answer. That would also have held up Sluice's window at start on such a computer. A first fix (asking the
  bus on another thread first) was not enough: a bus can answer that question and then stall Qt. The listener is taken out:
  Sluice already quits cleanly on the signal the system sends every program before shutting down, and on a hang-up. Its
  two tests went with it. The applications-menu entry is also brought up to date in the background.
- **A test that hangs now says where.** Each test has two minutes (collecting the tests and the shared set-up too); past
  that, the run stops and prints every thread's stack, instead of running until the checks' own time limit with nothing to
  show. (No test takes more than a few seconds.)
- **The rust job ran out of time** (Rust checks, then all the tests twice: with the engine and without). Nothing hung: a
  full garbage collection after every test took 99 of the run's 233 seconds, walking every object the run holds. The
  tests now collect only when memory has grown by 256 MB since the last collection, and set aside the objects every test
  shares; a run takes about half as long (126 s here) and peaks at 0.7 GB (0.54 GB before).
- **One test counted every widget in the program** (the one that checks closed menus and windows do not pile up). With
  the collection after every test gone, widgets earlier tests had left behind were collected in the middle of it, and
  the count fell (1369 against 1496 on GitHub). It now counts only the widgets it made itself, and still fails when a menu
  or a widget inside the window is left behind (checked by leaking one of each). Every test also passed with Python
  collecting very often and with it not collecting at all, so no other test depends on when it does.
- Tests changed on purpose for the update pill: the House Standard test now checks that the pill sits beside the version,
  before the gap (it checked that it was last, at the far right); two menu tests have the menu's new words ("at start and
  every hour").
- Two of the new OBS tests failed now and then on a busy computer: one checked OBS's answers before they had all arrived,
  the other set what OBS records without telling the stand-in audio system, whose own check every few seconds then put
  it back. Both wait or say so now; Sluice itself did not change for these.

**The report**
- New parts: OBS (the connection, OBS's own sources, what OBS records, Hear my stream), the On Air panel's history,
  shortcuts, program names (when the list was read), and what drawing costs (so the Clean look's glass can be compared
  with the Console look). Each channel says whether OBS records it.
- Corrected: no "readouts all" for the Clean look; WirePlumber's setting is shown with what Sluice did to it.
- The header says that the names of OBS's sound sources are in it, and that OBS's password never is.

**Not tested against a real OBS or on KDE.** The connection is tested against a stand-in server that speaks OBS's
protocol; the tray menu and the system-wide shortcuts need KDE to show whether they work.

**Tests**
- New: tests/test_015_beta10.py and tests/fake_obs.py (the stand-in OBS), with a test against a system bus that never
  answers. No test was wrong: the one that timed out had found a real hang.
- Changed because what they test changed on purpose:
  - test_015_beta9: a muted Listen is filled blue (it was dark with blue words); the OBS card has two parts ("Connect to
    OBS" first); "OBS is in Broadcast" needs OBS to record Sluice: Broadcast.
  - test_015_features: a playing card's outline is the channel's colour at half strength.
  - test_launcher: the entry's main part is read by itself (it has two actions after it, each with a Name and an Exec).

## 0.15.0-beta.9
A second look, two things for OBS, and three fixes from a look at beta.8 at the tester's window size.

**New: the Clean look**
- *Settings › Appearance › Look* (also *Window › Look*, and a fourth question on the welcome screen): **Console**, the look
  Sluice has had since 0.14, or **Clean**. It is shown at once; nothing restarts. An existing set-up keeps Console.
- Clean does exactly what Console does, drawn more quietly:
  - rounded panels with neutral outlines (an outline is coloured only by an alarm: a muted stream, a warning); each
    channel's colour is in its badge, drawn as a small app icon;
  - words as a sentence in one typeface ("Live on stream"), channel and effect names as you wrote them;
  - round icon buttons under each dial for the mutes (their names are in the tooltip and for screen readers);
  - dials with the level as a smooth arc and the sound right now as a brighter inner arc with a soft fill (red where it
    clips, amber past 100%, two arcs for stereo);
  - the voice chain as boxes with each effect's name, On or Off and a switch (the graphs stay in the Effects window);
  - capsule buttons, the Show choice as one track with a raised pill, and Headphones and Stream as two cards of their own.
- **Glass** (*Appearance › Glass*, 0 to 100%): at 0% the panels are solid. Higher shows a background behind the window's
  content, frosted under every panel. Sluice draws the background and the blur itself, so it is the same on KDE, GNOME,
  Wayland and X11. A dark tint stays behind the words at every strength (white text keeps 4.5:1 or better at 100%).
- **Background** (*Appearance › Background*): **Aurora** (the default), **Midnight**, **Graphite**, or **your own picture**,
  which Sluice darkens and softens (the file is not changed). Sluice's own are quiet on purpose: none uses the blue, orange,
  red or green that mean something on the dials, and their colour changes slowly, so every card sits on about the same shade.
- The dial readouts belong to the Console look; Appearance says so when Clean is chosen. The accent colour, text size,
  smoothness and Reduce effects work in both.

**New: OBS's own sound**
- **Set up your apps › OBS › Hear OBS's music and sounds.** Music or sounds added as a source in OBS (a start page, alerts)
  reach your stream inside OBS, but you do not hear them. The card now says how: the source's Audio Monitoring to *Monitor
  and Output*, OBS's Monitoring Device on *Default*, and the Listen dial of OBS's channel in Sluice, with live checks (OBS
  is playing; it has a channel; that channel is not in Broadcast; you can hear it) and a button for each thing that is not
  right.
- **Give OBS a channel**: OBS's own sound goes on a channel named OBS, **muted in Broadcast** from the start (OBS has that
  sound already: in Broadcast, a stream that records Sluice: Broadcast gets it twice, and Hear my stream plays it to you
  twice). The same when you drag OBS onto "new channel".
- **Needs a look** says so when a channel OBS plays into is in Broadcast, with **Mute in Broadcast** (and Undo in the list
  of changes) or Ignore.

**Fixed**
- **An empty box under Stream.** The Headphones and Stream column reached the bottom of the window whatever was in it; at
  1680×960 that left an empty box about 100 px high. The column ends just below Stream.
- **A muted Listen looked switched on**: a solid blue "MUTED" (the Mic card always has one, so that you do not hear
  yourself). It is dark with blue words now, in both looks, on the cards and on Headphones. Only a mute that takes something
  off your stream is red.
- **Chat's card looked like an alarm.** The colour the fifth channel gets (Chat, in the usual set-up) was a pink-red, close
  to the red of a muted stream. It is lime; a channel saved with the old colour gets the new one. Colours you chose are kept.
- **Welcome screen**: with a fourth question the card can be taller than the window; the two-line hints under "How should
  Sluice run?" keep both their lines (they were cut through the middle) and the card scrolls.

**Changed**
- The report says which look is in use (and how much glass over which background).
- README: Appearance (both looks, Glass, Background) and Setting up your apps (hearing OBS's music).

**Tests**
- New: tests/test_015_beta9.py (the looks' settings and their saving; capitals as a sentence; quiet backgrounds and white
  text on the clearest glass; no channel colour near the mute red, and the old one replaced; the column ends below Stream;
  a muted Listen is calm and a muted Broadcast red in both looks; the Clean look shown at once and back; it fits the smallest
  window and nothing moves on a mute; glass, strength 0 solid, dialogs solid; your own picture darkened, a bad file; Settings
  and the welcome screen; the Clean dial; the report; OBS's channel, the fix with Undo and Ignore, the card's new part).
- Changed, because the menus changed on purpose: test_ui_smoke expects *Look* and *Background (Clean look)* in the Window
  menu.
- tests/conftest.py puts the Console look back after each test (the look is kept by the program as a whole).

## 0.15.0-beta.8
From a beta tester's report on beta.7 and their questions.

**The On Air panel**
- **It could not be opened.** It opened only from the tray icon, the tray icon was there only while closing the window
  went to the tray, and its double-click is something KDE's tray never sends. Now:
  - an **On Air** button in the top bar, *Window › On Air panel* and **Ctrl+Shift+O** open it from the window;
  - the **tray icon is there whenever the desktop has a tray**, whatever closing and minimizing do (they still do what you
    chose; minimizing can hide in the tray on its own now);
  - a **middle-click** on the tray icon opens the panel (or the window, if you swapped them); a double-click still does
    where a desktop sends one.
- It **matches the main window**: the mic's headline (LIVE ON STREAM, MUTED, NOT ON STREAM, STREAM MUTED), "Hear my stream",
  and "Mute stream", red only while the stream is muted ("■ STREAM MUTED · NOTHING GOES OUT").

**Nothing jumps**
- Muting the mic slid the voice chain 57 px (the mic panel's width followed "LIVE ON STREAM" or "MUTED"); the Fix button made
  Audio health 15 px taller and pushed the cards down; "▲ 2 need a look" pushed the Show switch over. The mic panel's width
  now comes from the widest headline it can show, Audio health keeps one height, and the needs button one width (it says
  "9+" past nine).

**Fixed**
- **The report's microphone levels, a third time** ("-0 dB" on most inputs again in beta.7, though it now said the reading
  disagreed with the card): an input that carries something other than sound (an Elgato Wave XLR has some) still made Sluice
  read all of them as whole numbers. With no WAV header the samples are the floats Sluice asked for, judged input by input:
  an input that cannot be sound reads "data", and the rest read right. Whole numbers are tried only when nearly every input
  with something on it looks wrong.
- **"Rate not reported" for every device** in Audio health's details: the device properties Sluice read did not say it on
  that system. The rate is read from the device's running format (as pactl shows it), every 10 s at most.
- A voice-chain box rebuilt (the window resized) was blank until the next level reading; it shows its value at once.
- At 860 px high, Headphones' "Hear my stream" was cut to "HEAR MY ST…": it reads "Hear stream" in that layout.

**Changed**
- **"Hear my stream" everywhere**: the menu (Ctrl+H), the tray menu and the On Air panel said "Hear Broadcast", "Hear
  broadcast" or "Monitoring".
- Audio health redraws at most once a second, at once on a new crackle or a delay change; the needs button changes its
  tooltip only when it changes; the level lights check each reading in one pass. (Measured: a window tick costs about what it
  did in beta.5; beta.7's report covered only 78 s after start-up with sound playing, which raised its CPU figure.)
- Settings and the README say middle-click, and how to open the On Air panel.

**Tests**
- New: tests/test_015_beta8.py (nothing in the top row or top bar moves when you mute, it crackles, a warning comes or the
  stream is muted; the On Air button, menu item and shortcut; the tray icon with closing set to the taskbar, and a
  middle-click; one name for Hear my stream; an input that carries data; rates from pactl).
- Changed, because the names and menus changed on purpose: test_ui_smoke and test_mic_mute_and_voice expect "Hear my stream"
  (it was Hear Broadcast), the tray-click choices saying middle-click, and On Air panel under the Window menu's Desktop.

## 0.15.0-beta.7
From a beta tester's two reports on beta.6, and a second look at it at their window size, at the smallest window and at the
Larger text size.

**Fixed**
- **The Stream block was out of view.** beta.6's right-hand column was 673 px high: in a 1680×860 window the Stream block's
  dial and Mute were below the edge (the column had to be scrolled), and at 1000×680 the whole block was out of sight. The
  blocks now take the layout that fits the column's height: tall (128 px dials), medium (smaller dials, Mute and Hear side by
  side) or compact (the dial beside its controls). Both blocks fit, Mute included, down to the smallest window.
- **The report's microphone levels were wrong again** ("-0 dB" on most inputs, and "the loudest input is AUX6"): one odd
  value made Sluice read real floats as whole numbers, and read that way any input with sound looks like full scale. The
  format is judged by nearly all the samples now, and odd values are set aside (the report says how many). When the report's
  reading is near full scale while the card's meter is quiet, it says the two do not match.
- **Report a problem took seconds to open, and could open behind the window**: it gathered the whole report first (pactl,
  pw-top three times, listening to each microphone…), freezing Sluice with nothing on screen. It opens at once now and
  gathers the details in the background (the window and the self-check are read at the click); you can write the summary
  meanwhile. Save, Copy and the settings box use what was gathered (each gathered everything again); Gather again is a
  button.
- **Larger text broke the dials**: at 130%, "BROADCAST" ran into "100%". The text inside a dial or the mic's ring keeps its
  normal size; the mic's level line wraps instead of being cut off.
- **LIMITING PEAKS lit with the limiter idle**: it lit from -1.4 dB, under the limiter's -1 dB. It lights from -1.1 dB now,
  and only for more than one peak.

**Changed**
- **Only a mute that takes something off your stream is red**: Broadcast mutes, a recording's, and Stream. A Listen mute is
  the usual filled blue, with a grey ring on its dial, and muting Headphones gives its block a blue edge. (The Mic's Listen is
  muted by default, so beta.6 made every new setup look alarming.)
- **The report has two new sections**: Audio health (the delay, the crackles, the devices' rates) and Needs a look with the
  session's changes.

**Tests**
- New: tests/test_015_beta7.py (both blocks fully in view at four window sizes, dial text at Larger, the colours of the
  mutes, the limiter light, floats with odd values and whole numbers, the meter check, taking the settings out, Report a
  problem opening before the report is gathered and gathering once).
- Changed: beta.6's limiter-light test pushes two peaks where it pushed one (one stray peak is not limiting now).

## 0.15.0-beta.6
From a UX review with a beta tester: keep the look, make it easier.

**Dials**
- **The percent is the big number and the dB the small one** (under Show levels as › Percent and dB, the default; dB only
  and percent only are still there). Text levels read the same way: "50% · -18.0 dB".
- **The ring shows the volume as the percent says**: a ring that looks half full is 50%. 100% (0 dB) is a bright mark at
  four-fifths of the way round, and the boost past it, up to 158% (+12 dB), is drawn in amber. (Until now the ring was
  straight in dB, so 50% drew at 58%.) The live sound ring, the On Air panel and the desktop widgets use the same scale.
- Dragging follows the ring; a wheel notch or an arrow key is 1% (Shift: 0.5%), or 1 dB when levels show in dB only.
- No "−∞" and "+12" under the dials any more.

**Main window**
- **Mute buttons turn solid red** when muted, on the cards and in the right-hand column.
- **The mic's headline says what reaches the stream**: LIVE ON STREAM, MUTED, NOT ON STREAM (the mic is off Broadcast) or
  STREAM MUTED. The line under it speaks about you: "You don't hear yourself", "You hear yourself too", "Only in your
  headphones".
- **An empty card has a "+ Add an app" button**; the link between two dials says LINK or LINKED; "SHOW" stands in front of
  Listen / Broadcast / Both; the Demo mode badge is quieter.

**Headphones and Stream** (in place of Master out)
- One block for each mix, with where it goes at the top: the headphones picker (it was in the Output panel), and "OBS uses
  Sluice: Broadcast" with Copy.
- **A light under each dial**: LEVEL OK, LIMITING PEAKS (the limiter is catching peaks) or TOO LOUD: TURN IT DOWN (the
  limiter works most of the time, or with it off, the mix clips). The limiters stay on; their switches moved to
  Settings › Audio (and the Settings menu).
- **A muted stream cannot be missed**: the block's edge turns red, the dial reads MUTED, a line says "STREAM MUTED ·
  NOTHING GOES OUT" and the button is solid red.
- **Hear my stream** (it was Hear what OBS hears) is in the Headphones block.

**Audio health** (in place of the Output panel)
- In the top row: AUDIO HEALTHY, CRACKLING or BREAKING UP; the delay in ms, the quality in kHz and the crackles (dropouts)
  as big numbers; the last 10 minutes as a strip with a red bar for each crackle; and "OBS records: …" at the bottom.
- **A "Fix: 21 ms" button** when the sound crackles: it raises the delay one step, with Undo. After half an hour without a
  crackle, a raised delay is offered back down (never below the default).
- **Details**: the reason and the fix, a delay picker (5 / 11 / 21 / 43 ms), the crackle history, how much of each audio
  block Sluice's work takes, your devices with their sample rates (where PipeWire says them; a device at another rate is
  marked, with why that can crackle) and Copy details for a bug report.
- The status chip and the status bar's "Try a larger buffer" are gone (Audio health does both). The delay is called Delay
  (audio buffer) in Settings, in milliseconds first.

**Needs a look**
- **One button in the top bar**: "▲ 2 need a look", or "● All good". Its panel lists each problem in a short form: a title
  that names the app and the problem, one line about what it means for your stream, one main button (Send all channels to
  OBS, Copy name, How to fix, Fix: 21 ms), and More with the whole explanation and Ignore this. Ignored warnings can be shown
  again from Settings › General.
- **Recent changes, with Undo, for the whole session**: what Sluice set up in another app, a delay fix, an app you moved.
  This replaces the warning pill, the warnings dialog and the status bar's 30-second Undo.
- The same short words are used in the top bar, the tray's tooltip, the On Air panel and Set up your apps (which also has
  More).

**How Sluice runs**
- Settings › General asks one question, **How should Sluice run?**: Always ready (starts at login in the tray, and stays
  there when closed or minimized), Ready in the taskbar, Only when I open it, or Custom (the four groups as before). A line
  says what will happen and how to really quit. With no system tray, Always ready is greyed out. Your settings are read as
  one of the answers, or Custom.

**Welcome screen** (new installs)
- One screen with three answers: your microphone (with a level bar: "Say something"), how Sluice should run, and what you
  use (OBS; Discord or other voice apps). Then Start mixing. Try the demo starts the demo at once (it said to type a
  command), and Take the 1-minute tour opens the tour.
- The tour no longer starts by itself, and has three steps. Help › Run setup again opens the welcome screen.
- The old card's mistakes are gone with it: "Three steps" with four, and OBS advice from before beta.3.

**Readable text**
- Text you read is never under 10 px (the voice chain's IN and OUT, the effect modules' values, the mic's level line, the
  small dB in the dials, the dials' names, the graph labels…). Only decoration is smaller.
- The faintest grey is only for decoration now; "None right now." and other words moved to the readable grey.
- The voice chain's values have short forms that fit ("−1 / +2" for "LOW −1 · HIGH +2", "CLOSED"), and a narrow module
  shows the short name (DE-ECHO, DENOISE, COMP) instead of cutting it off.
- **Settings › Appearance › Text size**: Normal, Large (115%) or Larger (130%) for the whole main window. It starts from
  your desktop's own text size.

**Dragging apps**
- **Drag an app's chip onto another card** to move it: every card it can go to shows a dashed outline, the one under the
  pointer says "Drop to move Spotify here". Dropped on Add channel, it gets a channel of its own; on Desktop, it leaves its
  channel. Apps in Unassigned signals drag too. Each move can be undone from the list of changes.
- **A click on a chip** (or right-click, or Enter) opens Move to, New channel for this app and Remove from channel. "+2"
  opens all of a card's chips.
- Microphones don't drag. An app another program put on its own output shows a lock.

**OBS after a restart**
- **Sluice puts OBS's sources back**: as it quits it writes down which of its devices each recording app records, and after
  it starts again it moves each one back onto that device (OBS's Game and Chat sources stayed silent, or moved onto the
  microphone, until picked again). One still not back after a few seconds shows in Needs a look, with Reconnect.
- Not in this beta: keeping the devices in place during Sluice's own restarts. That needs a change to the audio engine, and
  putting the sources back already covers it.

**Tests**
- New: tests/test_015_beta6.py (the percent scale and the steps, crackles and the light, the delay offers, the level light,
  the short warnings, needs a look, Headphones and Stream, the mic's headline, the Fix button and its Undo, the run
  question, moving and dragging apps, writing down and putting back OBS's recordings, the 10 px floor, the text size, the
  welcome screen).
- Changed, because what they check changed on purpose:
  - test_console: an arrow key or a wheel notch is 1% now (it was 1 dB); under Both the big number is the percent; Hear, Copy
    and the headphones picker are in the Headphones and Stream blocks; the limiters are switches in Settings; the mic's line
    says "You don't hear yourself" (it said "In Broadcast only").
  - test_levels_in_percent: text levels put the percent first, and a small box shows the percent.
  - test_ui_smoke: the Settings menu has Delay (audio buffer) and the two limiter switches, the Window menu Text size, Help
    Run setup again.
  - test_mic_mute_and_voice: the delay offer is Audio health's Fix button; Help has Run setup again.
  - test_obs_routing: the tray's tooltip uses the short words.
  - test_settings_window: the top bar is compared with the needs-a-look button (the status chip is hidden).
  - test_015_beta3: the Undo is in the list of changes.
  - test_015_features: "OBS records" is in Audio health, and a warning shows as the needs-a-look count.
  - test_window_sizing: the first-run card is the welcome screen (Start mixing), not "Choose the look".

## 0.15.0-beta.5
Fixes from a beta tester's report.

**Fixed**
- **Sluice took apps off outputs other programs made for them.** Chrome was playing into "discord_capture" (the output
  Discord's screen share records); Sluice moved it to Desktop three times, Discord put it back each time, and the screen
  share lost Chrome's sound meanwhile. An app on an output another program made (no sound card behind it) is now left where
  it is. Apps on sound cards, on Sluice's own devices, and on the output that was your default before Sluice (a loopback
  such as Stereo (Elgato)) are still moved.
- **The report's Microphone inputs said "771 dB"** (beta.4's fix for "nan dB" was not enough): PipeWire 1.6 wrote whole
  numbers (32-bit PCM) although floats were asked for, and read as floats their bits made nonsense. The WAV header says
  what the samples are, and Sluice reads 16-, 24- and 32-bit whole numbers and 32- and 64-bit floats; with no header, floats
  are tried and then whole numbers when the floats cannot be sound. The report says how it read them.
- **"OBS doesn't record Browser" right after Sluice restarted** for an update: OBS was still putting its sources back. That
  warning waits 30 seconds now (the others still 4).

**Tests**
- New: whole-number samples in a WAV file and without a header, a float WAV file, an app on another program's output, the
  30-second wait.
- Changed: beta.3's WAV test wrote its header with Python's wave module, whose header says whole numbers although the samples
  were floats (it passed only because a float 0.5 read as a whole number is also -6 dB); it writes a float header now. The
  beta.4 tests wait the new 30 seconds.

## 0.15.0-beta.4
From a beta tester's reports and two mockups they liked.

**Set up your apps, rebuilt**
- **What needs a look comes first**, each with a button that fixes it or shows how: "OBS doesn't record Music yet" with
  Copy name, "Discord hears your microphone directly" with Use Sluice: Mic, a warning with Show me. When nothing does:
  "Everything is set up".
- **One card per app** in place of four lists: Discord; OBS; games, browsers and music; Zoom, Teams and other calls. Each
  has its live status, numbered steps with the click paths in the app's own words (Discord: the gear by your name › Voice &
  Video; OBS: File › Settings › Audio › Global Audio Devices), a checklist that ticks itself, and its switch. A card for an
  app that is not open is folded to one line.
- **OBS shows the steps for the way it is used**, read from what it records: one source (Desktop Audio and Mic/Aux on
  Default) or a source per channel. The other way is one click away. A source per channel has a live list of the channels
  in Broadcast, a tick for each OBS records and a **Copy name** button for the rest, the step people miss (a source added in
  one scene is silent in the others: add it to them with Add Existing), and the two devices not to add.
- Apps on Desktop have a **Choose a channel** button, and an app on no channel a **Put on Chat** button.

**New warning**
- **OBS doesn't record a channel**: OBS records a source per channel, and something plays on a channel in Broadcast that
  it has no source for (a channel added after OBS was set up, say). A channel nothing plays on is not missed, and OBS
  recording Broadcast or the feed has them all.

**Fixed**
- **An app updated while it runs stayed on Desktop.** Linux calls the running program "chrome (deleted)" after Chrome
  updates itself, and that no longer matched the Browser channel's "chrome": a report had Chrome on Desktop and OBS's
  Browser source silent. Sluice reads the name without " (deleted)".
- **The report's Microphone inputs said "nan dB"**: newer PipeWire (1.6) writes a WAV header before the samples, which
  shifted every channel. The header is skipped, and one odd value no longer hides a whole input.
- **The report's pw-top table read 0.0us everywhere**: it kept the first round (which has no timings) and cut it at 40
  lines, fewer than Sluice's devices now. It keeps the last round with timings, up to 80 lines, and says when there is none.
- The report's Channels section says Discord, not "WEBRTC VoiceEngine".
- With the microphone unplugged, "MIC UNPLUGGED" was cut off in a small window (found pressing through the window at
  1000×680): it reads UNPLUGGED, and the line under it says it is the microphone.
- On Set up your apps, a card's switch left a dead entry behind each time the page redrew (found pressing through
  Settings): the next refresh of Settings stopped with an error.
- **Started in the tray, the start-up time read "window shown 846 s"**: the first time you opened the window counted as
  start-up. Start-up now ends when Sluice is in the tray.

**Logo**
- **No dark square behind the logo** in the taskbar, the window's corner and the applications menu: the launcher icon is the
  symbol on a transparent background, a little larger. (Plasma may show the old one until you log in again.)

**Tests**
- New: tests/test_015_beta4.py (the cards, the problems and their buttons, the OBS ways and checklist, the new warning, the
  page's buttons), the "chrome (deleted)" stream, the WAV header and the odd value in the report, the pw-top round with
  timings, a start in the tray.
- Changed, because the page changed on purpose: the beta.3 page tests and the Streaming list test read the cards now; the
  logo test checks there is no square (it checked for the square); the pw-top test allows 80 lines (it allowed 40).

## 0.15.0-beta.3
From a beta tester's reports, and one wish: setting up should be as simple as Elgato's Wave Link, "where people don't need
to click button after button".

**Apps set themselves up**
- **OBS gets all your channels.** A fresh OBS records Desktop Audio (Sluice: Desktop) and Mic/Aux (Sluice: Mic). Sluice
  moves the browser, games, chat and music off Desktop, so that stream had your voice and almost nothing else (the second
  report showed exactly that). When OBS records Sluice: Desktop and nothing else of Sluice's, Sluice now points that recording
  at a hidden device with every channel except your microphones (and except the channel OBS's own monitoring plays into), at
  your Broadcast levels, through Broadcast's master fader, mute and limiter. With Mic/Aux on Sluice: Mic the stream has
  everything once. Add a channel's own device or Sluice: Broadcast in OBS and Desktop Audio goes back to Sluice: Desktop. The
  audio engine has one more output for it (no new engine build: the engine is still 0.15.0).
- **Voice apps use Sluice: Mic.** Discord (its microphone calls itself "WEBRTC VoiceEngine"), its other clients, Zoom, Teams,
  Skype, Slack, Mumble, TeamSpeak, Element, Signal, Telegram, Steam and browsers that record the microphone a Sluice
  microphone channel uses are switched to Sluice: Mic, so your effects and Sluice's mute reach them. The status bar says so
  once per app, with **Undo**: the app gets its own microphone back and Sluice leaves it alone from then on (remembered). OBS,
  recording software and level meters are never switched.
- Both work the way Sluice moves apps' sound (a target in PipeWire's "default" metadata, taken back when Sluice quits), wait
  for WirePlumber to link a recording before asking again, and leave alone for a minute an app that keeps taking its
  recording back. Both can be turned off in Settings › Set up your apps.
- **Settings › Set up your apps** (it was Streaming) starts with "Your apps now": each app playing or recording, with a tick
  ("Discord: sound goes to Chat", "Discord hears Sluice: Mic", "OBS records all your channels and Sluice: Mic") or a warning
  and what to do. Then the two switches, short steps for OBS (one source, or a source per channel), Discord and the rest,
  and the devices OBS can record. A warning's dialog has **How to fix**, which opens this page. The Mixer menu's item and the
  tour's third step ("Leave your apps on Default", with a Set up your apps button) lead here too.

**New warnings**
- **OBS hears itself**: OBS recording *Sluice: OBS*, the channel its own audio monitoring plays into (or Broadcast while that
  channel is in it). Anything set to "Monitor and Output" went out of OBS, through Sluice and back in: an echo that can build
  into feedback. The second report had exactly this.
- **OBS is missing your channels**: OBS recording Sluice: Desktop and nothing else, with the switch above off.

**Clearer**
- **Channel devices end in "for OBS"** ("Sluice: Game for OBS"). Every app lists every recording device (Linux cannot show
  one to OBS and hide it from Discord), and Discord's microphone list offered Game, Chat and the rest as if they were
  microphones. A channel with a microphone keeps the plain name (Sluice: Mic), and so does a channel whose name already ends
  in OBS. The node names OBS remembers are unchanged, so OBS scenes keep working.
- **A click on the tray icon opens the window** (a report: "it does not open the main window at all"). The On Air panel is a
  double-click, or the click if you choose it in Settings › General › Tray icon. Everyone starts on the window: beta.1 and
  beta.2 saved the old default for everybody, so that saved choice is not kept.
- **Minimizing keeps the window in the taskbar**, as in any app, unless *Settings › General › When I minimize the window* is
  *Hide it in the tray*. beta.2 always hid it in the tray, where a click then opened the panel: the window seemed gone.
- **The version is on screen**: beside the name in the top bar (click it for what's new), and at the top of
  Settings › Updates with the update channel and when Sluice last looked for a new version.
- **File, Settings and ? sit in boxes** with an icon, light up with an accent outline while their menu or Settings is open, and
  the menus have the Settings window's look: the same panel, corners, row highlight and headings, with an icon on each row of
  File and Help.

**Bug reports**
- A **Channels** section: each channel's apps and devices, its dials, its meter now and what plays on it, there even when the
  settings file is left out (a report could not say whether Discord was on Chat).
- A **Microphone inputs** section: the report listens to each microphone device for a moment and shows the loudest level on
  each input pair, so a microphone on another pair of a multi-input interface shows at once (Sluice uses the first pair).
- Gone: "sluice modules loaded" and the "helper programs (pw-link)" lines (0.15 uses neither). The pw-top dropout line says
  PipeWire counts from when each device started, which can be before Sluice did.

**Fixed**
- The Report and What's new windows were never freed after closing: each opening kept a few MB (the whole report text) for
  the rest of the session. Part of the growth a report showed (177 MB to 237 MB in 25 minutes); a 5-minute run against a
  real PipeWire with an app playing and OBS recording stays flat. Opening Report while it is open brings it forward.
- The start-up times read "Python and imports 5267 s" after the audio engine was put in at the first start of 0.15: that
  restart did not reset the clock.

**Tests**
- New: tests/test_015_beta3.py (the plan for OBS and voice apps, the engine making the moves, Undo, backing off, the feed's
  gains, the warnings, the names, the page, the Undo button, the tour step, the version, the boxed buttons, minimizing, the
  report's new sections and the restart clock), and a real-PipeWire test that a recording of Sluice: Desktop by "OBS" ends up
  on the hidden feed with WirePlumber linking it, a "WEBRTC VoiceEngine" recording of the microphone ends up on Sluice: Mic,
  and both targets are gone after Sluice quits.
- Changed, because the behaviour changed on purpose: the tray tests (the window is the default; the panel tests choose the
  panel), the minimize test (it chooses the tray first), the device-name tests ("for OBS"), the device and port lists (the
  feed), the Settings section list (Set up your apps) and the Mixer menu item's name.

## 0.15.0-beta.2
A fix for the first report on 0.15.

- **No sound at all on a setup with a loopback device** (the Elgato Wave XLR's "Stereo" output, EasyEffects, pw-loopback and
  the like). 0.15.0-beta.1 took the loopback's own output for an app and moved it onto Sluice: Desktop, so the sound that
  should have gone to your speakers or headphones went round into Sluice instead, and YouTube, a Discord mic test and
  everything else was silent. Streams that belong to a loopback, a filter chain, echo cancelling or a module are left
  where they were set up to play again (0.14 left them alone too), and are not counted as recorders. A loopback beta.1
  had moved is given back its own output when Sluice starts.
- Tests: a real-PipeWire test checks that a loopback is left where it plays (it fails on beta.1's code), and a pretend one
  checks the same for loopback, module and filter streams.

## 0.15.0-beta.1
The big rework, as a test version (the Beta channel only). **Sluice now talks to PipeWire itself**, through its own audio
engine: no JACK library, no PulseAudio modules and no pw-link. Your channels, effects, levels and controllers come along;
your settings as 0.14 left them are kept first (*File › Restore earlier settings*, marked "before 0.15"), and
*Settings › Updates › Go back* returns to 0.14.0-beta.5, with its engine, in one click.

**Your devices**
- **New names, all starting with "Sluice:".** Sluice: Desktop is the default output and Sluice: Mic (your microphone after its
  effects) the default microphone while Sluice runs, so every app goes through Sluice and Discord and games get your
  cleaned-up voice by themselves. Sluice: Broadcast is the stream mix, and every channel has its own device for OBS
  (Sluice: Game, Sluice: Chat). The node names OBS remembers are the same as in 0.14, so OBS scenes keep working.
- **Your own devices come back when Sluice quits**: the default output and microphone, PipeWire's buffer and WirePlumber's
  memory. After a crash the next start or quit puts them back (or `sluice --cleanup` at once), and so does uninstalling.
  Sluice's devices belong to its connection to PipeWire, so they go with it even when it crashes.
- **Renaming a channel renames its device at once** ("OBS now shows this as Sluice: Discord"); OBS keeps it.
- Every channel's device follows its Broadcast dial and mute; the switches for that are gone.

**Fixed**
- **Chrome, Discord and other apps went silent** (0.14.0-beta.3 to beta.5 reports). WirePlumber remembered the hidden device
  Sluice had moved an app to, and started the app straight on it next time, where nothing linked it; Chromium-based apps also
  fail when they start on a hidden device. WirePlumber's memory of where apps play is now switched off while Sluice runs (and
  put back when it quits), and apps start on Sluice: Desktop, which every app can see. On the first 0.15 start Sluice offers,
  once, to clean up what WirePlumber still remembers from 0.14 (WirePlumber restarts for it; the old file is kept beside it).
- **A click on the tray icon did nothing on KDE Wayland** (0.14.0-beta.5): the panel lost the focus as it appeared and closed
  itself at once. It now closes on a click elsewhere only after it really had the focus, and if it still cannot stay open the
  click opens the main window, so the icon always opens something.
- **Moving an app from channel to channel quickly** was taken for something fighting Sluice ("keeps being moved back") after
  three moves in ten seconds. Only a move away from where Sluice put it counts now.
- **A Copy button could crash Settings** when the page it was on was rebuilt within a second and a half of the click, and
  "Copy name" came back as "Copy".
- **Renaming a channel** logged "could not create 2 links, will retry": Sluice now waits for the renamed device's ports.
- **Your chosen default device could be forgotten at quit**: right after connecting, Sluice could read WirePlumber's list of
  default devices before WirePlumber had sent it (it comes from WirePlumber, not from PipeWire), take "nothing chosen" for
  your choice, and leave PipeWire to pick at quit. A new connection now waits for that list (a few milliseconds; at most 2 s).
- If **WirePlumber restarts** while Sluice runs (an update, or by hand), Sluice takes the default devices again and moves the
  apps back by itself.

**Simpler**
- **One check for doubled audio** replaces 0.14's five warnings (raw microphone, monitors, loops, headphones): if a recording
  app records Sluice: Broadcast and also a part of it again (a channel's device, your microphone, Sluice: Desktop or your
  headphones), a warning in the top bar says what to turn off.
- **File, Settings and ? (Help)** sit together at the top left, in place of the ☰ panel and the gear. The File menu holds Save
  (Ctrl+S), Import, Export, Restore earlier settings, Reset, Open folder, Refresh, Desktop widgets, Full screen, Hide to tray and
  Quit.
- **Settings has seven sections**: General, Audio, Streaming, Appearance, Controllers, Updates, Help & about. **Streaming** lists
  what OBS can record (with Copy name, and who records each now). Audio shows your default devices and what Sluice needs.
- **The audio buffer changes at once** (Settings › Audio, the same choices; your 0.14 choice carries over), is set again at
  every start, and is put back when Sluice quits. No restart.
- Retired: the Recording mix, the recording-device switches, the "Play to" switch, "Playing now" in the top bar (the Add
  channel card and the channel menus do it), and the old warnings. VST3 plugins are not offered in the Effects window in this
  beta (one already on a channel keeps working).

**New**
- **A Desktop channel**: every app on no other channel plays there, and its card lists them. It is heard in Listen and not
  sent to Broadcast until you turn it up. It cannot be renamed or deleted.
- **On channel cards**: the app making sound comes first in the list, the card lights up in its colour while it makes sound
  (cards never move), and an **OBS** badge shows while OBS records the channel's device. The Output panel says what OBS records
  ("OBS records: Broadcast, Game").
- **The On Air panel** (the tray popover) can be dragged and opens where you left it on each screen, can be pinned open, has
  a "Back to the tray" button, and has your accent colour all the way round, as the desktop widgets now do. *Settings ›
  General › Tray icon* chooses what a click opens (the panel or the window); a double-click opens the other. The tray menu has
  an *On Air panel* item too.
- **"Before Sluice can start"**: when the engine, PipeWire or WirePlumber is missing, the window says what, why, and the command
  that installs it (Copy, Check again), with a link to try the demo meanwhile. 0.14 started quietly in demo mode. A computer
  still on plain PulseAudio is told so.
- **If the window cannot open at all** (no desktop session), Sluice says so in the terminal and as a desktop notification,
  instead of a crash.
- **The bug report** shows the default devices and where Sluice sent each app (PipeWire's `default` metadata), WirePlumber's
  memory setting, and what Sluice will put back when it quits.
- **A one-time "What's new in 0.15" screen** after the update; *Help › What's new* shows this version's full notes.
- **"Mic unplugged"**: when the Mic channel's microphone is gone, the microphone panel says so; Sluice: Mic stays, quiet.
- **Updates**: Sluice looks at start and every 6 hours (it was once a day), and tells you once per new version with a desktop
  notification (Settings › Updates; never while OBS records).
- **A mute key that works anywhere**: Settings › Controllers shows the command to bind in your desktop's shortcuts
  (`sluice ctl mic-mute`), with Copy. (A key set inside Sluice, through the desktop's global-shortcuts portal, is for a later
  version.)
- **The engine comes ready-built** in the release zip (x86_64): installing needs no Rust or clang. An update from 0.14 puts it
  in by itself at the first start. Settings › Updates › The audio engine › Put in again does it by hand.

**Polish**
- One text rule: capitals for headings and numbers, sentence case in Inter for everything else (new pieces, the channel
  hints, the voice chain summary, the Effects window's headings and cards).
- The Effects window's cards are drawn as the console's modules (cut corners, the name in capitals, an ON light).
- Desktop widgets: names in capitals, numbers in the console's mono, the accent outline.

**For developers**
- New: `sluice/pipewire.py`, `engine_install.py`, `requirements.py`, `doubled.py`, `ui_before.py`; the engine's
  `pw_control.rs` and `pw_io.rs` replace `jack_io.rs` and the vendored jack-sys. Removed: `jackfix.py`, `rawmic.py`, the
  PulseAudio backend, the pw-link linker and watcher, the ☰ panel and the recording-devices dialog. Dependencies: pulsectl and
  JACK-Client are no longer needed.
- CI builds the engine against libpipewire and runs Sluice against a real PipeWire and WirePlumber it starts
  (`bash scripts/check.sh pipewire`, `tools/start-test-pipewire.sh`). The release workflow builds the x86_64 engine wheel and
  adds it to the zip under `engine/`. Both build it with `--compatibility linux`: the engine links
  PipeWire's own library, which must come from the system, so maturin's manylinux repair (which needs patchelf) is not
  wanted. `.ruff_cache` is in `.gitignore`.
- **Tests changed, and why**: the tests of what was removed went with it (the PulseAudio backend and its connection guard, the
  pw-link linker and watcher, the Python and Rust JACK clients and their timing, the Debian JACK fix, the raw-microphone
  warnings, the Recording mix and the third-mix layouts, the recording-device switches and their question, the "Play to"
  switch, the ☰ panel, the VST3 entry in the Effects window, the engine-rebuild offer, and the saving of the theme, skin and
  skin-colours keys, which no window has set since 0.14). Tests that named the old devices, the old menus and sections, the
  default output for apps on no channel (now Desktop), the channel list (now with Desktop), the buffer restart, the update
  look's interval and the what's-new text were updated to the new behaviour; none was loosened. `test_crash_trail_and_menus.py`
  no longer needs pulsectl, so it is no longer skipped without it. New tests cover the PipeWire system (against a pretend
  connection and, in CI, a real PipeWire). Two tests were fixed for timing, not loosened: the real-PipeWire test now waits for the
  defaults and buffer to come back through WirePlumber after start, as it already did after quitting, and the private
  PipeWire it uses now has its own state folder (WirePlumber had been handing it the last run's "Sluice: Desktop" as the
  default before Sluice started) and is waited for until it is ready (each step tried again for up to 30 seconds, with the daemons' logs shown if one never
  works: on GitHub, pipewire-pulse once took longer than the fixed 10 seconds and refused the connection); and the automatic-update window test writes this
  version's marker, so the "What's new" notes cannot open while it waits for a background download on a busy machine. The real-PipeWire test's pretend app (pw-play) now plays a
  WAV file of silence instead of an empty pipe: whether pw-play opens a stream for an empty pipe depends on the machine, and
  on GitHub's it did not, the doubled-audio check, the On Air panel, the tray click, the Before Sluice can start
  screen, the badges and the Output line, the Desktop card, the ready-built engine and putting the old one back.

## 0.14.0-beta.5
A fifth test version of the console, from a click-everything pass over 0.14.0-beta.4: eight fixes, some polish and a little less
work for the processor.

**Fixed**
- **The tray popover could not be closed from the tray icon.** Clicking the icon took the focus first, which closed the popover,
  and the click then opened it again. A click that comes just after the popover closed now leaves it closed (on X11 too).
- **The tray popover on KDE Wayland** is placed like the desktop widgets (with KDE's layer-shell), in the bottom-right corner
  above the panel, where the tray usually is. An ordinary window cannot place itself on Wayland, so KDE put it anywhere.
- **Ctrl+M (and the window's other shortcuts) work in the tray popover**, which said "Tap the ring or Ctrl+M to mute" while Ctrl+M
  only worked in the main window.
- **The voice chain was empty in a small window** (at 1000 wide it showed only "+7"). Too narrow for two effects, it now lists them
  all in order ("High-pass › Echo Reducer › …"); a click opens them.
- **The microphone panel says where you are heard**: "In Broadcast only" when your microphone is muted in Listen, which is how
  Sluice starts. It always said "In Listen and Broadcast".
- **Settings › Appearance fits the smallest window** without scrolling sideways: the channel buttons wrap onto a second line, the
  style tiles and the preview are a little smaller, and a long style name is drawn smaller rather than cut off.
- **An app on a hidden Sluice device made Sluice ask for the whole device list twice a second.** It no longer counts.
- The log says Sluice is "clearing" an app's remembered device rather than that it "is cleared" before it has checked, and the
  list of streams already handled forgets streams that have ended.

**Polish**
- Listen and Broadcast in the top bar are blue and orange, as everywhere else (they were in the accent colour).
- Where Listen plays shows the device's name ("Headphones (USB Audio)"; "Your normal output (Head…" was cut off); the tooltip says it
  follows the default. The Broadcast button says what it copies: "Copy · Sluice (Broadcast)".
- The −∞ and +12 under each dial and the unit under its number are larger (at least 9 and 8.5 px; they were about 6 and 7.5).
- The voice chain fits all seven effects at 1680 wide (it showed six and "+1"), sits in the middle of its panel, and a narrow
  effect draws its name smaller and leaves out its number before cutting the name short.
- The line over the mix follows its heading instead of sitting in the middle of the row.

**Lighter**
- **Light used more processor than Smooth after the sound stopped**: the rings fell one step per frame, so at Light (half the
  frames) they took twice as long to settle and the dials kept drawing for seconds longer. They now fall at the same speed in
  seconds at every Smoothness.
- The microphone ring works out its 40 segments once for its size, not every frame, and the level-to-position sum no longer
  imports a module each time it runs (thousands of times a second).
- A dial's code-rain readout is set up only when code rain is picked.
- Hidden in the tray, Sluice looks at the microphone twice a second instead of 5 times (the audio engine keeps the loudest peak in
  between, so the tray icon still lights up; it now stays lit a little longer between words).

**Tests**: one 0.14.0-beta.3 test expected "your normal output" under Master out; it now expects the device's name there and in
the Listen button, and "your normal output" in the tooltip. One test expected the hidden tray watcher every 200 ms; it now expects
500 ms. New tests cover the microphone wording, the narrow voice chain, the top bar's colours, the copy button, rings falling at
the same speed at Light and Smooth, the code rain made only when needed, the popover's shortcuts and staying shut after the closing
click, Appearance fitting the smallest window, the device list not asked for again, and ended streams forgotten.

## 0.14.0-beta.4
A fourth test version of the console, from a 0.14.0-beta.3 bug report: people in a Discord call could not be heard. Plus a
calmer console.

**Fixed**
- **Discord's call audio played into nothing.** The session manager (WirePlumber) remembered "Play to Sluice (Chat)" for
  Discord's voice ("WEBRTC VoiceEngine") and started it straight there, where nothing linked it, so Discord kept giving up (7
  times in 3 minutes in the report). Beta.3 noticed it but left it alone because Chat was already the right channel, and moving it
  is what links it. Now an app started on a hidden Sluice device by itself is moved to your normal output, and from there onto its
  channel as usual, even when it was already on the right one. An app on a hidden device that nothing links at all is now seen too
  (before, it was left out).
- **Clearing the session manager's memory did nothing** on PipeWire: its PulseAudio service accepts "delete" and changes
  nothing, so the entry stayed. Each entry is now written back without the device first, then deleted, and the list is read again;
  only entries really gone count, and any left are logged once.
- **The tray popover on Wayland**: it was a popup that grabs the pointer, which Wayland refuses with the main window hidden in the
  tray ("Failed to create grabbing popup" in the log). There it is now a small window on top that closes when you click elsewhere
  or press Escape. It also stops updating its meters while closed.
- **The raw-mic warning** names Discord ("WEBRTC VoiceEngine" told you nothing) and no longer sends voice chat to "Sluice
  (Broadcast)" without saying that it also carries the game, the music and everything else in Broadcast.

**A calmer console**
- **The grid inside the panels is gone** (the code that drew it too, and the old dot grid left over from the skins). The dials,
  their sixteen readouts, the cut corners, the glow and Smoothness stay.
- **The rings stand still without sound**: the dials' and the mic ring's turning ring only turns while there is sound.
- **Plainer labels**: "CH 01 · INPUT" is "MICROPHONE", the channel numbers ("CH 02", "CH ΣΣ") are gone, and the line over the mix
  says "Drag a dial up or down to set its level. The lit ring is the sound right now."

**Tests**: one 0.14.0-beta.3 test asserted that an app on a hidden device with no links was left out of the list; it now checks
that the app is still not listed but is reported, so it can be moved. The test of clearing the memory now makes its pretend
"delete" really remove entries (as PulseAudio does), since only entries that are really gone count. New tests cover the move off
a hidden device, writing entries back without a device, the warning's wording, panels with no grid, still rings and the labels.

## 0.14.0-beta.3
A third test version of the console, from two bug reports on 0.14.0-beta.2: YouTube in Chrome was silent, choosing "Your
normal output" for Listen silenced it, and OBS was recording everything twice. Plus a Smoothness setting.

**Fixed**
- **"Your normal output" made Listen silent.** The Listen menu sent "no device" instead of "the system default", while still
  ticking "Your normal output" and Master out saying "to your normal output". It now plays to the system default.
- **The Listen menu** lists stereo devices first and marks a device with more than two channels ("[17 channels]"), with a
  tooltip saying Sluice plays into its first two, which may not be your headphones; picking one says so in the window too. "None
  (Listen plays nowhere)" is back, as on the old picker.
- **Apps started on Sluice's hidden devices were invisible to Sluice** (YouTube in Chrome, silent). When Sluice moves an app onto
  a channel, the session manager (WirePlumber) remembers that device and next time starts the app straight on it, where Sluice
  could not see it (the device list does not show hidden devices). Sluice now finds such an app through the PipeWire links and
  routes it like any other.
- **The session manager no longer starts apps on Sluice's devices by itself.** At start, and a moment after it moves an app onto
  a channel, Sluice clears the session manager's memory of its own devices, so every app starts on your normal output and is moved
  from there (as VLC and OBS were, which worked). The same memory had a notification sound landing on "Sluice (Chat) for OBS".
  The memory of your other devices is kept. If the list cannot be changed on your system, nothing changes and the log says so.
- **A raw-mic warning had no app name** (" hears your raw mic"): a stream with no name is not reported any more.
- **The bug report** names the hidden Sluice device an app is on (it printed "4294967295"), and the window layout says how far the
  channel cards are scrolled and marks the cards out of view.

**New: a warning for doubled audio in OBS.** When an app records the device your Listen mix plays to (OBS's Desktop Audio set to
your headphones), it gets everything you hear on top of the Sluice devices added to it, so the stream hears your channels twice.
The OUTPUT panel's ON AIR strip then says "⚠ Audio doubled: OBS records your headphones"; click it for what to change (usually
OBS › Settings › Audio › Desktop Audio › Disabled). It is in the status line and the tray's tooltip too.

**New: Smoothness** (Settings › Appearance, and Window › Smoothness): how often the dials, their readouts, the mic ring, the tray
popover and the Effects graph redraw. Light (15 frames a second, as before), Smooth (30, the new default) or Max (about 48,
as often as new levels arrive). Nothing redraws while it is quiet, whichever you pick; Reduce effects keeps it at Light. In our
measurements with sound on every channel, Smooth costs about a quarter more CPU than Light and Max about three quarters more;
on a fast computer that is a few tenths of a percent of the whole processor.

**Lighter**
- A dial's readout works out only the style it shows (it worked out all sixteen every frame), so Light now costs less than
  beta.2 did.
- **Fewer pw-link processes.** Sluice looked at all its connections again after any change in PipeWire: every notification sound
  and app playing to your speakers (10 to 15 pw-link processes a minute in the report). It now looks only when a change touches
  Sluice or a device it uses (its microphones, where its mixes play, the defaults).
- **A quieter log:** "checking the connections" goes to the detailed log only (about 150 lines in one report).

**Looked into: the slow memory climb** (179 MB after a minute, 228 MB after 24). No leak was found: with sound on every channel
the window stays flat, and the growth matches caches that fill once (app icons, fonts, the first Effects window and Settings) and
then stop. The bug report's "Memory over time" line will show whether it levels off; if it does not, send another report.

**Tests**
- New: the Listen menu (system default, None, multichannel marked), apps found on a hidden device through the links, the session
  manager's memory cleared at start and after a move (and kept for other devices), a system without that list, the doubled-audio
  warning and its OUTPUT strip, nameless streams, Smoothness (rates, saving, Reduce effects, the Settings radios), a readout
  working out only its style, the report's hidden-device names and scroll position, and changes unrelated to Sluice not
  starting a look at the connections.
- Changed, and why: the menu test lists Smoothness; the graph watcher's test reads the detailed log (where "checking the
  connections" went); the report's look-line test includes the smoothness.

## 0.14.0-beta.2
A second test version of the console. Everything a click-everything pass over 0.14.0-beta.1 found is fixed, the unreachable code
of the old looks is gone, and the console costs about half the CPU it did.

**Fixed**
- **The dials froze after adding or deleting a channel** (and Hear Broadcast then failed). Rebuilding the channel cards also
  deleted the hidden Listen and Broadcast cards, which were still in use.
- **An app or a device can be removed from a channel** again: *Remove from channel* in a card's ⋯ menu, and *Remove* in the
  microphone button at the top (which now also adds). Beta.1 had no way to do either.
- **The first-run card was unreadable**, its steps drawn over each other; it now sits at full height above the channel cards.
- **The Limiter switch was missing**: each mix has one again in Master out.
- **Small windows cut things off.** The window is now at least 1000 × 680 pixels (there is no compact list to fall back to); the
  microphone and output panels keep room for their words, the voice chain shows as many effects as fit, and buttons and labels
  that are squeezed end in "…" with the whole text in their tooltip.
- **The cards could scroll sideways** (a long channel name, or the Recording mix in a narrow window). A long name now ends in
  "…" and the number of columns is worked out from the cards' real width.
- **Master out scrolled away** with the channel cards; it now stays in view at the right.
- **Listen / Broadcast / Both was not remembered**; it is now saved with your settings.
- **Show levels as did nothing in the console**: the dials and the tray popover now show dB, percent or both, as chosen.
- **The Effects graph read the sound after the fader**, so a muted or turned-down channel looked silent against the threshold.
  It now shows the sound coming into the channel, before its effects and faders.
- **The Effects sliders were pushed out of view** by the graph; they now come first, with a shorter graph under them.
- **A slow reader missed peaks**: the tray popover, the Effects graph and the desktop widgets now each see the loudest sound
  since they last looked, not only what was left after the main window's meters took their share.
- **Scrolling the window over a dial changed its level.** A dial now takes the mouse wheel only once it is selected.
- **A level can be typed**: Enter or a right-click on a dial (the old cards had a number box).
- **The Recording mix** is mint green with its own record icon (it was violet, next to the Plasma accent, with Broadcast's
  orange mute button and icon).
- **"BROADCAST" and "RECORDING" touched the ring** on the smallest dials; the name is now sized to fit.
- **Text cut off mid-letter** ("Nothing here yet…", app names, the device under Master out) now ends in "…".
- **The tray popover moved Listen too** on a linked channel without a word: a link mark and its tooltip now say so.
- **Missing names and tooltips**: the master mutes are "Mute Listen" and "Mute Broadcast" to a screen reader, each FX button
  names its channel, and the popover, the readout choices, Surprise me, the Effects window's Add, Remove and Close, the bug
  report's buttons and every control in Settings now have a tooltip. Settings › Appearance no longer says the readouts show in
  the tray.
- **Desktop widgets kept a skin or theme chosen in 0.13** (Tile, Light...); they now always follow the console's look.
- **Words from before the console**: the bug report named the skin and layout (it now names the accent, the readouts and the
  dials shown), Ctrl+K suggested "theme", the tour spoke of faders, Keyboard shortcuts explained faders, and Reset all settings
  mentioned a theme.

**Speed and memory**
- **About half the CPU with sound on every channel** (in our measurements: about 37% of one core before, 23% now).
  - A dial draws its scale, name and set level once and keeps them; the lit segments are drawn in one call per colour; its glow
    is drawn as strokes instead of a wide arc. A repaint costs about 0.6 ms instead of 1.2–2.2.
  - A panel draws its grid once and copies it, so a dial repainting on top no longer redraws the card behind it.
  - The meters are read 30 times a second instead of 60 (15 while another window is in front): the dials draw at most 15.
  - The hidden old cards' meters are no longer fed 60 times a second for nothing, and the popover's sliders repaint only when
    a segment changes.
- **Memory**: each Effects window stayed in memory after it closed (about 4 MB each time); each opening of a channel's menu
  left its submenus behind; each Listen / Both switch left the Link diamonds behind. All three are freed now.

**Removed (unreachable since 0.14.0)**
- The Tile skin's cards and dragging (`ui_tile.py`, `ui_tile_move.py`), the skin previews (`ui_skins.py`), Nexus's floor
  (`ui_nexus.py`), the layout planner for Columns, Rows and the compact list (`sizing.py`), the theme and skin menus, theme
  import and export and the desktop widgets' own look (in `ui_themes.py`), and some unused classes. About 1,900 lines.

**Tests**
- **New tests** in `test_console.py` for each fix above: the dials keep moving after a channel is added, removing an app and a
  device, the first-run card shown whole, the limiters, Master out in view while scrolling, no sideways scrolling with a long
  name or a Recording mix, Listen / Broadcast / Both remembered, Show levels as, the Effects graph's input level, the sliders
  before the graph, peaks for a slow reader, the wheel needing a selected dial, typing a level, the Recording mix's colour,
  the popover's link mark, nothing left behind by menus and Listen / Both, the desktop widgets ignoring an old look, and the
  report's look line. `test_window_sizing.py` has a test of the minimum size (nothing cut off) and of resizing without
  rebuilding the cards.
- **Tests removed, and why** (16, all for code that is gone): the layout planner's tests (three in `test_window_sizing.py` and
  one in `test_tile_keys_and_fonts.py`), the Tile's own colours and sheet (two in `test_window_sizing.py`, one in
  `test_tile_keys_and_fonts.py`), importing a theme from the window (three in `test_themes.py`), the desktop widgets' own skin and
  the skin previews (three in `test_glass_and_widget_skins.py`), and in `test_looks.py` the skin and layout choices and the old
  bug-report line (three; the new look line has its own test).
- **Tests changed, and why:** the window can no longer be made smaller than 1000 × 680 (it was 360 × 300 with the compact list),
  so the small-window test became the minimum-size test and the accessibility sweep runs at 1000 × 680 instead of 560 wide; the
  meter rate test expects 30 and 15 a second; the default-window test counts the console's cards; and three tests that switched
  skins or layouts now switch Listen / Both or nothing.

## 0.14.0-beta.1
A test version of 0.14.0, the console: Sluice has a new look and one layout. The mixer is a set of channel cards with a dial for
each mix, there is a strip across the top for you (your microphone, your voice chain and where the mixes go), and the tray has a
popover for while you stream. The two skins, the three layouts and the seven themes are gone; in their place are six accent
colours and sixteen live readouts for the dials.

**The console**
- **A card for each channel, with a dial for each mix.** The ring of segments lights with the sound now (red past 0 dB, a white
  segment holds the peak); the needle and its glowing arc show where the level is set. Drag a dial up or down (Shift: finer),
  scroll, or use the arrow keys; Home or a double-click puts it back to 0 dB. A mute under each dial, Link as a diamond between
  them (white when Broadcast follows Listen), the apps on the channel with a light while it plays, FX and a ⋯ menu (add an app or
  device, rename, offer as its own input, delete).
- **Master out** down the right: a large dial for each mix, its mute (with its shortcut in the hint) and where it goes.
- **You, across the top:** your microphone's mute inside a ring that lights as you talk, "YOU'RE LIVE" or "MUTED"; your voice
  chain as modules with small live pictures (the gate opening, the compressor working); and where the mixes go: an ON AIR
  strip (red when Broadcast is muted), the Listen output, Copy OBS name and Hear what OBS hears.
- **Listen / Broadcast / Both** in the top bar (also Ctrl+1, Ctrl+2, Ctrl+3, which chose Columns, Rows and the compact list
  before): show only the dials you need during a show.
- **A card to add a channel,** with the apps playing on no channel: click one to give it a channel.
- **The tray popover:** a click on the tray icon opens it: the microphone ring and mute, what OBS hears (each channel's Broadcast
  level as a segmented slider that shows the sound now), Hear Broadcast, Mute Broadcast and Open console. A double-click
  opens the main window, as a click did before.
- **Effects:** the Noise Gate, Compressor and Limiter have a graph you drag (where the gate opens, where the compressor starts,
  the limiter's ceiling), with your sound as a green diamond and segmented meters for in and out; the EQ shows its tone curve.

**Appearance (Settings)**
- **Accent colour:** Plasma (violet, the default), Arc (cyan), Nebula (pink), Toxic (lime), Solar (yellow) or Chrome (silver). None
  is near the colours that mean something, which stay the same: Listen blue, Broadcast orange, muted red, live green.
- **Dial readout:** the small live display under the number in every dial: pulse bars, phosphor scope, spectrum, dot matrix,
  vectorscope, waterfall, atom, radar, DNA helix, heartbeat, warp rings, code rain, holo cube, ion thruster, pulsar or neural
  net. One on every channel, each channel its own, or Auto by type (the default: a heartbeat for voices, warp rings for games, a
  spectrum for music, pulse bars for the rest). Sluice measures loudness, not pitch, so the bar-shaped styles move with the
  sound's loudness.
- **Reduce effects** now also stops the glow, the grid, the scan lines and the turning rings, and holds the readouts still.

**Gone**
- **The Calm and Tile skins, the Columns, Rows and compact list layouts, and every theme** (Dark, Light, High contrast,
  Colour-blind friendly, OLED Black, Paper, Synthwave and imported themes). Your settings move over on their own; the old
  choices are kept in the settings file, so going back to 0.13 shows them again.
- **The desktop widgets' own skin and theme** (they follow the window).

**Speed**
- A dial draws at most 15 times a second, only when something it shows has moved, and stops drawing after a moment of silence; its
  scale and unlit segments are drawn once and kept.

**Fonts**
- **Chakra Petch** (SIL Open Font License 1.1, bundled like Inter and JetBrains Mono) for the console's labels and names.

**For developers**
- New: `ui_console.py` (the console), `ui_dial.py` (the dial), `ui_readouts.py` (the sixteen readouts), `ui_hud.py` (the drawing
  kit: panels, buttons, colours), `ui_fxgraph.py` (the Effects graph), `ui_popover.py` (the tray popover) and
  `ui_appearance.py` (Settings > Appearance). The old channel and mix cards stay alive, hidden, so the menus, controllers,
  desktop widgets and the bug report keep working through them; the console drives the same engine calls.
- **Tests removed, and why** (74 test functions, all for things that are gone):
  - the Tile skin: its tiles, keys, trays, shadows and fold-outs (`test_tiles.py`, `test_tile_depth.py`, most of
    `test_tile_keys_and_fonts.py`);
  - choosing a theme, a skin or a layout: the Theme and Skin menus, importing and exporting themes, the theme collection in
    `themes/` (removed with them), the skin previews, "Skin's own colours", the Glass and desktop-widget skins (in `test_themes.py`,
    `test_looks.py`, `test_theme_depth.py`, `test_glass_and_widget_skins.py`, `test_settings_window.py`,
    `test_report_log_and_sessions.py`);
  - the layout plans: Columns, Rows and the compact list at every window size, and what they did when the window shrank
    (`test_window_sizing.py`, `test_layout_icons_and_first_run.py`, `test_beta3_audit_fixes.py`);
  - measurements of the old channel and mix cards on screen (alignment, buttons fitting, the device button, the mic mute
    button, the Broadcast device name), which are hidden now (`test_buttons_fit.py`, `test_look_and_alignment.py`,
    `test_house_ui.py`, `test_three_mixes_and_mic_mute.py`, `test_obs_routing.py`).
  The tests of the theme code that still builds the style sheet were kept.
- **Tests changed, and why:** the menu lists, Ctrl+K, the keyboard shortcuts (Ctrl+1/2/3 now choose the dials), Settings from the
  keyboard (the accents and readout tiles instead of the skin cards), the bug report's window lines, the first-run card, the tray
  click (now the popover; a double-click shows the window) and "switching looks never blanks the window" (now accents, readouts
  and dials) say what 0.14.0 does. The promise that every control has a name, a tooltip and keyboard focus now covers the console.
- **New tests** (`test_console.py`): the cards, the dials (keys, limits, what they say, no drawing while silent), mute and Link,
  the mic ring, Hear Broadcast, Copy OBS name, no sideways scrolling, every readout drawing, Auto by type, the accents standing
  apart, accent and readout saving, per-channel readouts, the effects graph, and the tray popover.
- **Found by the new tests and fixed:** a channel card's Mute did nothing (the click lost its on/off state on the way); the mic
  ring did not follow Ctrl+M from the menu or the tray; the Accent colour menu's tick did not follow a choice made in Settings;
  some console buttons had no tooltip; arrow keys now move between the accents and around the readout grid; Open folder no
  longer offers Themes.

## 0.13.1-beta.3
The third test version of 0.13.1: the fixes from a click-everything pass over beta.2, which found 47 things. Nothing new to
learn; a lot that now does what it says.

**Things that did the wrong thing**
- **Settings switches show what is really on.** "Look for a new version once a day", "Recording devices follow Broadcast" and
  "Every app channel has its own recording device" showed off while they were on, so the first click turned them off.
- **Calm, Rows view: the background is no longer black,** and the faint dot grid now really shows in Columns. The grid was a
  style-sheet rule that blackened Rows and was never drawn in Columns; the floor under the channels paints it now.
- **Uninstall:** with "Also delete my settings and logs" unticked, the logs are kept as well as the settings (they were
  removed), and the list of what goes follows both boxes as you tick them.
- **"Skip this version" also stops the automatic update** from installing that version.
- **The Effects window knows which channel it is on.** On Game it says "Game effects", "Hear the original sound" and "This
  channel, live", suggests an EQ and a Limiter, and no longer warns that an EQ, Gain or Limiter is "made for a voice".
- **Reset.** Each effect has "Reset this effect" (the Noise Gate had no reset at all), and "Reset Room" / "Reset Voice style"
  go back to the choice you were on, not to whichever choice the moved sliders are nearest.
- **Two channels cannot have the same name** (they would look the same in OBS). A name longer than 24 characters is said to
  have been shortened, and adding a channel is confirmed in the status line.
- **Ctrl+K finds themes, skins and the "Play to" switch,** matches from the start of a word ("rows" no longer finds
  "Browser"; "mute" still finds "Unmute"), says so when nothing matches, and names commands for what they do instead of the
  File, Mixer and Window menus that left the screen in 0.12.0.
- **Linking a channel says so** when it moves Broadcast to Listen's level.
- **Screen readers hear each fader's real level** from the start (every fader said "0.0 dB" until it was moved).
- **The ☰ menu** has Show the tour (it listed "Report a problem" twice); the tour's last step points at the Playing now
  button at the top; Enter in the report's summary no longer opens Save; a long report still opens on GitHub; About sends
  you to Help (?) › Report a problem; the Privacy page says the truth about the daily look.

**Look**
- **A ticked box has a tick; a chosen option is a round dot** (it was a square, and its text sat 6 px to the right). On
  OLED Black the unchosen options can be seen. On Light and Paper an "off" switch has a white knob like every other theme.
- **The Effects window fits a small screen:** everything scrolls, it has a Close button, and it opens no bigger than the
  screen (it needed 892 px of height). "Measure my room…" is right under the Noise Gate's sliders, and "Compare: switch
  both reducers" is only on the two reducers' pages.
- **The update window has three choices and one obvious one:** Skip this version, Later, **Update now** (Enter). "Open
  download page" is only there when Sluice cannot install the update itself. The update pill is as tall as the top bar's
  other buttons.
- **A long output device name ends in "…"** (the ellipsis itself was cut, leaving ".."). Tile's copy button reads
  Copy “Sluice (Broadcast)” and fits. In Rows, the Listen and Broadcast cards are as tall as they need, with no empty band.
- **Compact list:** a whole line above the Listen row (it was a single dot). The focus brackets follow a card's rounded
  corners. Settings: the Theme button's text has room on the left, the Controllers heading matches the others, and notes
  always get the height their lines need.
- **Not reproduced:** "the Mic card sits 1–2 px out of line in Calm Columns". The cards now measure identical to the pixel;
  the square focus brackets on the first card are the likely cause. Say if you still see it.

**Wording**
- Messages point at where things are now: ☰ › Quit, Settings › General, Settings › Appearance, Settings › Advanced,
  Settings › Updates, Settings › About & uninstall (they named the old File, View and Help menus).
- A level at the bottom reads **off** everywhere (it was "off" on a channel and "-inf dB" on a mix).
- Listen's mute says "Listen is muted: you hear nothing from Sluice" (it said "nobody hears what you hear"). "1 of 1 is on".
- Hover hints give the shortcut: Mute Listen (Ctrl+Shift+L), Mute Broadcast (Ctrl+Shift+B), Hear Broadcast (Ctrl+H), Add
  channel (Ctrl+N).
- The automatic-update question mentions the signature check, and **Setup check lists `cryptography`**, which checks it.

**For developers**
- **Tests changed, and why:** `format_db(-60)` is "off" (one word everywhere); keeping settings on uninstall now keeps the
  logs (the box says "settings and logs"); command labels have no menu prefix; the update window with Update now has no
  download-page button and Update now is the default. None was loosened. New: `tests/test_beta3_audit_fixes.py`.

## 0.13.1-beta.2
The second test version of 0.13.1: the "Play to" devices are hidden, the logo has its green arcs back, and fixes from
beta.1's bug reports. Updates must now be signed.

**OBS and devices**
- **The "Play to Sluice (X)" devices are hidden.** OBS, apps' own sound menus and the desktop's sound settings no longer
  list them, so OBS cannot record one by mistake: they carry the sound from before every fader, so your Broadcast faders and
  mutes did not reach it ("OBS records around your faders"). Sluice moves each app onto its channel with PipeWire's own
  routing (the old way cannot see a hidden device), and when Sluice quits it takes that routing back, so apps return to your
  normal output. Tested on PipeWire 1.6: hidden from OBS, and apps still move in. If a system ignores the hiding, the device is
  made the usual way and still works.
- **Settings › Audio › Show the "Play to" devices in apps' own sound settings** (off): for picking one by hand inside an app,
  such as Discord's output menu.
- **Devices are made in alphabetical order**, so OBS lists "Sluice (Broadcast) for OBS", "Sluice (Browser) for OBS",
  "Sluice (Chat) for OBS"... in that order. A device turned on while Sluice runs comes last until Sluice restarts.

**Look**
- **The logo's arcs are green again** (the level meters' green) around the blue S: in the window, the launcher icon and the
  tray. In the tray the arcs are a dimmer green while idle and close into a bright green ring while you talk; muted (red)
  and disconnected (grey) are as before.
- **The taskbar and the applications menu get the new icon after an update.** They show the icon copied when Sluice was
  installed, and updates never replaced it; now Sluice copies a changed icon when it starts and asks the desktop to look
  again. (Plasma may keep showing the old one until you log in again.)
- **Settings › Updates is one box:** look once a day, update automatically, Stable or Beta, Check now and Go back.

**Fixes from beta.1's bug reports**
- **After rebuilding the audio engine, Sluice offers to restart** in a window. The message in the status line was easy to
  miss, and the rebuilt engine (needed for the Rust audio path) only runs after a restart.
- **Start-up times are right after an update.** Sluice restarts itself in the same process, so the report counted from the
  old version's start ("Python and imports 5633 s").
- **Reduce effects shows in every skin.** It turns off the background grid and the glow, but the menu showed it only in the
  retired Nexus and Glass, so it could not be reached at all.
- The bug report no longer mentions the Glass skin's blur.
- **The Broadcast card's device button** ends in "…" in a narrow window instead of being cut off (already in beta.1).

**Security**
- **Updates must be signed.** beta.1 published signatures and still accepted an unsigned release; from this version a
  release must carry a good signature from Sluice's main or backup key. Without one it counts as "not available yet", and
  with a wrong one it is refused before anything is downloaded.

**For developers**
- **The code left over from Nexus and Glass is gone:** the Nexus ring meter, the Nexus fader's waveform and beam, the Glass
  knob, panes and blur (and KDE's window-system library that only the blur used), and their branches in the cards, the
  desktop widgets and the skin previews. Calm's card floor, which began in Nexus, stays.
- **Tests changed, and why:** the tray test looks for the new green talking light; the logo tests check the green arcs and
  the blue S; the install tests' releases are now signed with a key made for the test (signing is required); the Tile test
  expects Reduce effects to show. The Glass blur tests went with the blur. None was loosened.

## 0.13.1-beta.1
A test version of 0.13.1: the House Standard look and screens, the audio mixed in Rust without Python, signed updates, and
names that say which device is for OBS. There is no 0.13.0: it was skipped, and the normal release will be 0.13.1. Beta
versions are only offered on the Beta channel (*Settings › Updates › Which versions*).

**Sound**
- **The audio is mixed in Rust, without Python, whenever it can be.** While every effect on every channel is one of Sluice's
  own (the built-in effects, the noise and echo reducers, the gate, compressor and limiter), each audio block is mixed by the
  Rust engine and never waits for Python's lock while the window is busy, the cause of the slow blocks in recent bug reports.
  The meters, sleeping through silence, the guard against a broken app's NaN, the "only" outputs, the fader ramps and the mix
  limiter all run there. Python takes the blocks back, from exactly where Rust left them, while it is needed: a VST3 plugin,
  the Effects window's live view, or Measure my room. The bug report says which one mixes and why
  (`blocks mixed by: ...`). The Python graph stays as the reference: a test plays a whole session through both, with switches
  between them, and the sound matches block for block. `SLUICE_NO_NATIVE_GRAPH=1` keeps every block in Python.
- **The gate, compressor and ceiling limiter are in Rust too** (the same results as the Python ones, checked by a test), and
  every Rust effect now shares its settings with the window, so a turned knob reaches the sound whichever side is mixing.
- **The Rust engine is now 0.12.0.** Sluice offers to rebuild it after the update; until then it works as before, in Python.

**OBS and devices**
- **The names say which device is for OBS:** a channel's playback device is "Play to Sluice (Game)", its recording device
  "Sluice (Game) for OBS", and the Broadcast's "Sluice (Broadcast) for OBS". Inputs keep their names. (OBS cannot be moved
  between devices by another program, and hiding a device from OBS also hides it from apps that play to it, so the name is
  what steers you.)

**The look (House Standard)**
- **New colours:** navy greys and Sluice blue (#60A5FA on dark, #1D4ED8 on light); filled buttons are dark ink on dark, white
  on light. **The logo** is one blue "S"; the coral is retired. The launcher icon is the S on a dark rounded square.
- **Seven built-in themes:** Dark, Light, High contrast, Colour-blind friendly, OLED Black, Paper and Synthwave. Midnight Blue,
  Amber Console and Retro Purple are retired: settings that chose them show Dark. A test checks every text colour on every
  surface of every built-in theme for contrast. The themes in the `themes/` folder stay, but are no longer kept up to date.
- **Cards:** quieter borders, corner brackets on the focused card, a glow only on the main button or the focused control, and a
  faint grid behind the window that *Reduce effects* turns off. Channel colours no longer use the accent blue.
- **The tray icon** shows idle, talking (the ring lights blue), muted (the red badge) and disconnected (grey), with an amber dot
  for a warning and a red dot for a problem (top right while muted). Each state shows for at least 0.4 seconds, so it does not
  flicker. **Icons** are Lucide's (ISC licence, only the ones used are bundled).
- **Glass and Nexus are retired.** Settings that chose them show Calm and Tile. Nexus's second-screen layout lives on as
  *Compact list (for a second screen)*, Ctrl+3, in every skin.

**Screens (House Standard)**
- **Help menu:** Report a problem · What's new · Keyboard shortcuts · Show the tour · About, then Sluice's own items. A **Help
  (?) button** and the **Settings gear** sit together at the top right, after the update button (shown only when there is an
  update).
- **Report a problem** is one window: what happened, whether to include your settings (off), a preview of exactly what the
  report holds, and Save, Copy and Open log folder. Sending is your choice: a private Discord ticket (recommended), or a GitHub
  issue, which is public, and Sluice says so before opening it.
- **Updates:** the window says "Sluice X is available" (and Beta when it is one) with *Update now*, *Later* and *Skip this
  version*. Sluice looks for a new version once a day (on by default, *Settings › Updates*); it only shows the update button
  and downloads nothing until you choose to. A skipped version is not offered again; a newer one is.
- **Uninstall** is one window: settings and logs are kept unless you tick *Also delete my settings and logs*, the list shows
  exactly what goes, the red Uninstall button is never the default, and a notification says what was removed.
- **Settings** in the standard order: General · Appearance · Updates · Privacy · Audio · Controllers · Setup check · Advanced ·
  About & uninstall (the red box is last).
- **Ctrl+K searches everything Sluice can do** (every menu item, each channel's effects and mutes, every Settings page), **?**
  opens the keyboard shortcuts (not while you type), and hover hints show shortcuts.
- **A short tour** starts by itself on a new install only (it replaces the first-run hint), and *Help › Show the tour* shows it
  again.
- **Fonts:** everything from 0.12.7 (Sluice's own fonts for the whole window).

**Security**
- **Signed updates.** Every release's checksum files (`SHA256SUMS` and the zip's `.sha256`) are signed with minisign, and
  Sluice carries both of its public keys (the main one and a backup) and accepts either. A release whose signature is wrong is
  refused before anything is downloaded. One without a signature is still accepted by this version, so you can update to it
  from older ones; from the next release, an unsigned release counts as "not available yet".
- The release workflow stops before anything is made when the signing key is missing, writes the key only to a private file it
  deletes straight after, checks both signatures against both public keys, and only then publishes the draft. Build
  provenance is attested on public repositories only.

**Command line and installer**
- `sluice --self-test` (and `--quick`), `sluice --update` and `sluice --uninstall`. The installer takes `--no-launch`,
  `--from-source` and `--uninstall`, and starts Sluice at the end when a desktop is there. The install line in the README stays
  `curl ... | bash` (the House Standard's one recorded exception).
- **Updating from versions before 0.11.6 now needs a fresh install** (the old update code they ask for is gone).

**For developers**
- **The tests are sealed off from the computer** they run on: their own home and settings folders, audio tools that refuse to
  run, no audio servers, the same user name everywhere, only Sluice's bundled fonts, and a pretend Sluice running the whole
  time. A test that only passes with no Sluice open, or with someone's fonts, now fails everywhere. You can push while Sluice
  is open.
- **All Python is laid out by `ruff format`** (pinned in `scripts/tool-versions`; `scripts/check.sh` checks it). That commit
  only changes layout: `.git-blame-ignore-revs` tells `git blame` to look past it.
- **Tests changed, and why:** tests that named the old theme colours, theme ids, skins, menu order, device names, the Help menu
  items, the top bar's left-hand gear, and Settings opening on Appearance were updated to the new design. Each says what it
  checks now. None was loosened: the contrast, layout and "text cut off" checks are as strict as before or stricter. The
  Nexus card tests went with Nexus.

## 0.12.7
Text is the same width on every computer: Sluice uses its own fonts, whatever fonts are installed.
- **The Tile look's "Broadcast" was cut off on some computers.** GitHub's test machine has few fonts (mostly DejaVu), and there
  the Broadcast tile's name did not fit (87 pixels of text in 75). Two causes, both fixed: the tile names are JetBrains Mono at
  weight 600, a weight Sluice did not ship, so Qt made it from whatever the computer had; and the rest of the window used the
  computer's own font, so how much room the tiles got differed from one computer to the next.
- **Sluice's own fonts for the whole window.** Inter is now the font of every look, set when Sluice starts, before any window
  is made; JetBrains Mono SemiBold and Bold are bundled next to Regular and Medium. Nothing is installed on the system. Their
  licences (SIL Open Font License 1.1) are next to the font files in `sluice/data/fonts`.
- **The Listen and Broadcast tiles' names end in an ellipsis when they do not fit**, with the whole name in a tooltip, like the
  channel names. A renamed mix with a long name, or a computer whose fonts are wider, can no longer cut a name off.
- **Tests:** the tests get the fonts the same way Sluice does (the shared Qt application runs Sluice's start-up step), so they
  measure text the same on every computer. New tests check that the app font is Inter, that weights 500, 600 and 700 come from
  the bundled files, and that a mix tile's name elides (with its tooltip) at 200, 75 and 40 pixels. No test's expected values
  were changed, and the "text cut off" check is as strict as before.
- **Checked with GitHub's fonts:** all tests pass with fontconfig limited to the bundled fonts and DejaVu, and with DejaVu alone
  (the bundled files removed) nothing is cut off: only the two tests that check the bundled fonts are there fail, as they
  should.

## 0.12.6
Fixes from a stream's bug report, every channel ready for OBS from the start, and measurements that show where time goes.
- **No more false "can hear itself" warning.** 0.12.4 said "OBS can hear itself on Broadcast" whenever OBS recorded any
  channel's own device (Mic or Browser, say) while OBS's monitoring played into the OBS channel. Now it only warns when an app
  records the Broadcast, or the device of the very channel its own sound plays into (a new case it also catches).
- **Warnings are not repeated when OBS reconnects.** A warning that stops leaves the status bar at once, but is remembered for
  a minute: if it comes back in that time (OBS reconnects its sources often), it shows again without a new log line.
- **Every channel has its own recording device from the start** on new setups and for new channels, such as "Sluice (Game)"
  for OBS. *Settings › Audio › Every app channel has its own recording device* turns them all on or off; each channel can
  still turn its own off. Updating keeps your channels as they are; if some have no device, Sluice asks once.
- **Dropouts are blamed correctly.** Whose dropout it was is now decided by the slowest of the last few audio blocks, not only
  the last one: a dropout is reported a moment after the slow block that caused it, often when a quick block has run since,
  so your report said "0 while Sluice was running late" next to blocks of 152-292%.
- **Waiting for the window is measured.** Every audio block runs some Python and needs Python's lock, which the window's
  thread may be holding. The Rust engine (now 0.11.1; Sluice offers to rebuild it after the update) measures that wait apart
  from the work, and the bug report and the dropout lines in the log show it. This tells whether moving the whole audio path
  into Rust, the next release, will cure those slow blocks. Meanwhile Python hands its lock over every 1 ms instead of 5 ms.
- **Start-up is measured:** the bug report shows how long each step took after the process started (Python and imports, audio
  connected, settings read, installed programs found, engine started, window built, window shown, first meter), so the next
  release can make the slowest step faster.
- **Screen readers:** every control in the window (all four skins), Settings, the effect editor, the recording-devices panel
  and the app picker has a name, faders say their level in dB ("-6.0 dB") and effect sliders their value, and a test fails if
  a new control has no name. Faders already worked from the keyboard (arrows, Page Up/Down, Home, End).
- **Bug report:** streams without an app name show their other names ("Sluice's own (input.sluice_stream_mic)",
  "stereo_elgato output") instead of "(no name)", and the warning check reuses the connection list Sluice has just read
  (fewer helper programs). Placeholders follow the House Standard: `<mac>` (was `<address>`), and new `<ip>`, `<secret>`,
  `<steamid>` (Steam account numbers only; game ids stay) and Windows-style paths. Version numbers are left alone.
- **Docs:** SUPPORT.md (where to get help; reports go in a private Discord ticket), RELEASING.md, a pull request template, and
  a Privacy section in the README listing what is never collected.

## 0.12.5
One check script for every check, and the first clean-ups by the code checkers. Nothing Sluice does has changed.
- **One check script.** `scripts/check.sh` runs every check GitHub runs, in the same order with the same flags: the shell
  scripts (bash -n and shellcheck), Python (pyflakes), the version files, the Rust engine (rustfmt and clippy) and the tests
  with and without the Rust engine. GitHub's checks now call it and nothing else, so a check run on a computer (StowLock runs
  it before pushing) and one run on GitHub cannot differ.
- **It looks for its tools first.** Every missing tool is listed at once with the command that installs it on Arch or CachyOS
  (`sudo pacman -S --needed …`, and `paru` for pulsectl, which is in the AUR), before anything is checked. Exit codes:
  0 passed, 1 a check failed, 3 only tools are missing.
- **Tool versions are pinned,** so a new release of a tool cannot break the checks overnight: Rust 1.97.0 in
  `rust/sluice_dsp/rust-toolchain.toml` (rustup honours it) and shellcheck 0.11.0 in `scripts/tool-versions`. On a computer
  with a different version, a finding that version alone makes is shown and listed, but GitHub's pinned version decides.
  Installing Sluice does not download the pinned Rust: install.sh builds with the Rust you already have.
- **A failed release says what it left behind:** whether a draft release (or, when run by hand, a tag) is there to delete.
- **First clean-ups:** the Rust engine's code is formatted by rustfmt and passes clippy with warnings as errors (12 loops and
  casts written the plainer way; two kept on purpose, with the reason beside them: the limiter steps both channels frame by
  frame, and the Echo Reducer keeps max/min instead of clamp so a broken input becomes silence instead of spreading). One
  unused variable removed from get.sh. The Rust engine keeps its version number, 0.11.0: it does exactly what it did.

## 0.12.4
OBS hears what your Broadcast faders say, warnings for the routings that bypass them, and fixes from a long stream.
- **Recording devices follow Broadcast.** An app channel's own recording device (such as "Sluice (Game)", the one OBS
  records) now follows that channel's Broadcast fader and mute, and the whole Broadcast's. Muting Game on Broadcast mutes it
  in OBS too. Microphone channels are left alone, because Discord records "Sluice (Mic)". Turn it off in *Mixer > Recording
  devices follow Broadcast* or in Settings > Audio to get the full level back.
- **A warning when OBS records "Monitor of Sluice (…)".** Those are taken before every fader, so Broadcast changes nothing
  there. The status bar says so and tells you which device to pick instead.
- **A warning for a loop:** an app that records Broadcast while its own sound goes into a channel that feeds Broadcast hears
  itself.
- **No app can play into Sluice's own outputs** (the Broadcast feed and the recording devices). One that does is moved to
  your speakers and you are told.
- **Apps not on any channel** that played in the last 15 minutes are listed under *Playing now*, with a menu to put each on a
  channel. The bar counts them ("· 2 not on a channel").
- **Fixes:** no "Could not move …" error for an app that closed its sound just as Sluice moved it; quitting during logout is
  quick and quiet (no reconnecting, no warnings); a Tile card folded out and back in is as tall as the others again (it was 24
  px taller and made the window scroll).
- **Lighter on the CPU:** the tray tooltip is only updated when it changes (on KDE each update was a message to the panel,
  60 times a second), the tray is checked 5 times a second, and meters run at 30 a second while another window is in use (60
  while Sluice's is).
- **Bug reports** list every app's sound and the device it plays to, every app that records and what it records, and
  Sluice's memory over time. An empty kernel log now says "no USB events" instead of "Operation not permitted".
- **The test check for Qt's libraries asks the loader**, the way Qt opens them. It looked them up in the system's library cache,
  which does not list every library that loads, so it could fail on a computer where Sluice runs fine (and it blamed Ubuntu's
  servers even off GitHub).
- **The tests use the Sluice in their own folder** even when it is not installed, or when another copy is.

## 0.12.3
Quicker voice meters, levels in percent as well as dB, and releases that cannot go wrong.
- **Quicker voice meters.** A microphone's meter now shows your voice before the effects: the Noise Reducer and Echo Reducer
  each hold back about 16 ms of sound to work on, which made the meter trail behind you. (The Effects window still shows what
  comes out of the chain, and the tray's "talking" mark still uses the cleaned sound.) Every meter is redrawn 60 times a
  second instead of 30, and a bar falls back 25 dB a second instead of 20, like OBS's "Fast" meters.
- **Levels in percent too.** Faders show their level in dB and in percent, on the same scale as KDE's volume slider: 100% is
  0 dB, 50% about -18 dB, and above 0 dB goes past 100%. Type either into a level's number box (`-12` or `50%`). *Window >
  Show levels as* (also in *Settings > Themes and skins*) chooses dB and percent, dB only or percent only. A box too narrow
  for both takes a shorter form, and Tile's small keys show one of the two; hovering over a number or a meter always shows both.
- **A release without its zip is never offered.** The updater and the one-line installer skip a release that has no zip and
  checksum, such as one made by hand or one whose build failed, so no one is offered an update that cannot be installed.
- **The release workflow publishes a release only once its files are attached.** It makes the release as a draft, attaches the
  zip and checksum, checks they are there, then publishes it. This also works with GitHub's "immutable releases" setting,
  where files cannot be added to a published release.
- **A release must be newer than every version already out.** The release workflow and `tools/release.sh` now refuse a version
  that no one would ever be offered, and say what to use instead. The usual slip is a test version numbered after the stable one
  it leads to: `0.1.1-beta.1` once 0.1.1 is out. A beta comes before its own final version, so that is older than 0.1.1; it is
  refused with "number it after, for example 0.1.2-beta.1". Re-releasing a version that exists, or going lower than the newest
  release (beta or stable), is refused too.
- Settings files no longer carry the old `look`, `look_colors` and `widget_look` entries from before 0.12.0's rename to "skin"
  (older settings that have them still load).
- The README's "Status" section no longer names an old version.
- The version check (run on every push, by the release workflow and by `tools/release.sh`) also checks README.md's "What's new
  in" section names this version, and `tools/release.sh --set` renames that section for you.

## 0.12.2
Easier to install and keep up to date, four skins redrawn, and the interface made sharp at every size.
- **Install with one command.** `curl -fsSL https://raw.githubusercontent.com/Matt-B-007/Sluice/main/get.sh | bash` finds the
  newest release, downloads it, checks it against the release's checksum (and stops if they differ), installs it and deletes the
  download. Run the same line again to update or repair Sluice; your settings stay. `--beta` gets the newest test version and
  `--version 0.12.1` a particular one. The zip also has an **Install Sluice** file to double-click.
- **Stable or Beta.** *Settings > Updates > Which versions*: Stable (the default) gets tested releases only, Beta also gets test
  versions. Going back to Stable from a test version asks whether to go to the latest stable now or wait until stable is newer.
- **Test versions sort correctly.** Before, `0.13.0-beta.1` counted as equal to `0.13.0`, so someone on a beta was never offered
  the final release.
- **Four skins redrawn.** Calm: warm white cards (Light) or graphite ones (Dark), the channel's drawing in a tinted tile, meters
  in the channel's colour and dB marks beside the mix faders. Tile keeps its shape, with an LCD strip for each name, sideways LED
  meters, metal fader caps, keys that light up when on, and a silver Light theme. Glass: frosted panes on a mix of coloured
  light, pearl knobs and mix panes tinted in their mix's colour. Nexus: glowing level rings, faders drawn as beams of light,
  capitals and monospaced numbers on a blueprint grid. **Nexus is dark only**: with a light theme it stays dark, and the theme
  picker says so. The pictures in Settings are drawn from the new designs.
- **Sharp at every size.** Bolder icons; drawn chevrons, arrows, ticks and crosses in place of typed ▾ ◀ ▶ ✓ ×; smooth edges in
  every drawing; text at least 13 px (12 px for small capital headings), with small headings less heavy; dropdowns with a
  drawn arrow. Apps show their real icon where the desktop has one, instead of a letter.
- **Sluice's own message window** for questions and warnings: a drawn icon, the title as a heading, a comfortable width and the
  main button in the accent colour. News that needs no answer ("Sluice is the latest version", "there is no earlier version")
  is said in the status line instead of a window to close.
- **Fewer windows.** Controllers are set up in *Settings > Controllers*, and *Compare skins* opens *Settings > Themes and
  skins*. *Add an app or game* and *Recording devices for OBS* drop down from the card as panels.
- **The Effects window** shows what an empty chain does (a straight line: nothing changes) with one-click *Add Noise Gate* and
  *Add Compressor*. The live panel adds level bars going in and coming out, and what your room and your voice measure.
- The compact list and the desktop widgets share one small-mixer design (the channel's drawing in a tinted tile, then its lane).
- The scrollbar between the channels and the mixes is drawn as a track, so it no longer looks like a stray line.
- `tools/make-release.sh` builds a release's zip and checksum with the names the installer and the updater expect.
- **Releasing cannot go wrong on the version any more.** *Actions > Release > Run workflow* on GitHub (or `tools/release.sh`)
  makes the tag from the version in the code; `tools/release.sh --set 0.13.0` sets a new version everywhere. Every push checks that
  the version files and the changelogs agree, and a tag that does not match the code is refused with what to do instead.
- **Only test versions are pre-releases.** The release workflow marked every 0.x version as a pre-release, which would have hidden
  them all from the Stable channel and the one-line installer. Now only versions such as `0.13.0-beta.1` are, and Stable goes by
  the version name, so the earlier releases count as the stable versions they are.

## 0.12.1
Fixes for what testing 0.12.0 found: Quit from the tray, a Sluice that would not start again, and the audio buffer.
- **Quit from the tray really quits.** With *keep running in the tray*, Quit with the window hidden shut the audio down but left
  the program running with no window (Qt ends a program only when its last visible window closes). It kept Sluice's lock, so
  every later start said "Sluice could not start". Quit now always ends the program, and if anything still holds it 10 seconds
  after a clean shutdown, it ends itself anyway.
- **A Sluice that does not answer can be replaced.** When a start finds another Sluice holding the lock that does not answer, it
  asks *Close it and start* instead of failing. Only a process that really is a Sluice is offered; nothing is closed without asking.
- **The audio buffer takes effect.** Choosing a new size now asks *Restart now* or *At the next start*. Before, a restart from inside
  Sluice (after an update or a Move) kept the old size from the first start; Sluice now replaces its own value, and a
  `PIPEWIRE_LATENCY` you set yourself still wins. Until the restart, the top bar shows the waiting size ("512 frames → 1024 after
  restart"), and the change is in the log for bug reports.
- **The automatic tests on GitHub** try installing Qt's system libraries three times on each mirror, and if Ubuntu's servers still
  do not answer, stop with one plain message ("the test machine is missing libraries, not a Sluice bug: re-run the job") instead
  of dozens of "libEGL.so.1" errors.

## 0.12.0
A cleanup: the voice effects fixed and made the same with or without Rust, a setup check that says what to install, the Original skin
retired with everything that was there twice, and things lined up where they belong.
- **The limiter holds its ceiling.** It copied pedalboard's limiter, which adds make-up gain after limiting (about 4 dB) and then clips,
  behind a hidden 4:1 compressor. It is now a true peak limiter: nothing passes the Ceiling, and below it the sound is untouched. **Your
  voice may be a little quieter** than in 0.11 where the old limiter was lifting it; raise Gain or the Compressor's makeup if you miss it.
- **The compressor and gate hear both channels together** (pedalboard's followed each channel apart), so a sound louder on one side is
  turned down on both alike and stays where it was. The compressor has a 6 dB soft knee.
- **The gate has hold and hysteresis.** It stays open for the Hold time after you stop (120 ms), so word endings are not cut, and closes
  only 4 dB below where it opens, so a voice near the threshold does not make it flutter. "Ratio" became **Depth** (how far the room is
  turned down, 24 dB). The default threshold is -40 dB. A saved gate keeps its threshold; its old ratio is not used.
- **A proper high-pass.** With the Rust engine 0.11.0 the High-pass is a 12 dB per octave Butterworth filter: 3 dB down at the cutoff and
  flat above it (the two simpler filters before were already 6 dB down there). An older engine keeps the old filters until it is rebuilt
  (*Settings > Updates > Rebuild the audio engine*, or *Settings > Setup check*).
- **No doubled limiting.** The voice limiter's ceiling (-2 dB) sits under each mix's limiter (-1 dB), so a voice is limited once.
- **The same sound with or without Rust.** The gate, compressor and limiter are one implementation for both engines, with tests that
  compare them.
- **Nothing is left in the folder you downloaded.** `install.sh` installs Sluice in its own folder,
  `~/.local/share/sluice/program` (with its own Python environment and the Rust engine), adds it to the applications menu by
  default and writes a `sluice` command in `~/.local/bin`. At the end it offers to delete the download folder: it asks first,
  never for a git clone, and `--yes` keeps it. Updates, *Go back*, *Rebuild the audio engine* and *Uninstall* work on the new
  folder, and Uninstall also removes the command and leaves no empty Sluice folder. `--in-place` keeps the old way for
  working on the code; `--no-desktop` skips the menu entry.
- **Installed before 0.12.0?** Sluice then runs from its download folder and says so once. *Settings > Updates > Move*
  closes Sluice, runs install.sh to put it in its own folder, starts the new copy and deletes the old folder. Your settings
  stay. If the move fails, Sluice starts again from where it was, and the reason is in `~/.local/state/sluice/move.log`.
- **Setup check.** *Settings > Setup check* lists what Sluice uses from your system: what each part is for, whether Sluice needs it,
  whether it is here (and why not), and the command that installs it on your distribution, with a Copy button and *Check again*. It opens
  by itself when Sluice cannot start audio because a needed part is missing; an optional part is mentioned once, when it would first be
  used (Glass's blur, KDE widgets, VST3). `sluice --diagnose`, the bug report and `install.sh` (which now lists the optional extras at the
  end) read the same list. Sluice never installs anything itself.
- **The Original skin is retired.** Its settings show Calm. With it went the menu bar and the old File / Mixer / View / Help menus (the ☰
  panel and Settings hold everything), its style sheet, its sizes and 63 special cases in the shared code. It stays in the project's
  history at the 0.11.7 tag.
- **Everything in one place.** Columns and Rows are in the top bar and Settings only (not the ☰ panel too); the skin, theme and Reduce
  effects in Settings only; the version in About and at the foot of Settings only (not the title bar and the top bar). Faders, grooves,
  handles and shadows are drawn by one piece of code for every skin and the desktop widgets; the effects' names are written once; one
  helper turns menu labels into plain text. Inside the code, "look" is now "skin" (old settings still load, and the old keys are still
  written so *Go back* to 0.11 keeps your skin), and "glass" means only the Glass skin.
- **Lined up.** Each fader and its meter are one pair, centred under the mix's name and over its level (they sat 15 px to one side);
  Listen and Broadcast's fader and meter are 16 px apart, not 40. In Nexus the name and the small heading are centred under the ring, and
  the chain badge for linked levels moved off the ring into the card's header. The Tile tray ends with the tiles instead of filling the
  window. Calm's lists of sources are as tall as the longest one needs (one chip at least, two before they scroll), the same on every
  card.
- **The effects window** opens with the chain selected (no focus ring on *Quiet*), without the 140 px gap under the cards, says *Switch
  an effect off* rather than *Untick*, and shows ◀ ▶ only for an effect that can move (a VST3 plugin).
- **Short device names** on the cards and in the output lists ("Blue Yeti" for "Blue Yeti Analog Stereo", "HDMI 3" for a graphics card's
  "Navi 21/23 HDMI/DP Audio Controller Digital Stereo (HDMI 3)", "Built-in audio" for the computer's own sound chip); the whole name is
  in the tooltip.
- **Bug report:** the engine's version is said once, at the top.

## 0.11.7
A new ☰ panel and Settings window in one design, Glass that looks like glass, smooth widget dragging on KDE, the tray on Wayland, and the
fixes from the 0.11.6 bug report.
- **The ☰ panel.** One flat panel in place of the File / Mixer / View / Help submenus: tiles for Mute my mic, Add channel and Refresh;
  quick mutes for Listen, Broadcast and Hear Broadcast; Columns or Rows; desktop widgets, the Recording mix, devices for OBS, full screen
  and Hide to tray; Help; Settings… and Quit. It is built from the same actions as before, so every shortcut works as it did. The arrow
  keys or Tab move through it, Enter or Space uses an item, Escape closes it, and every part has a name for screen readers. The Original
  skin keeps its classic menu bar.
- **Settings redrawn** in the same design: grouped rows, switches, an icon for each section. A new *Backup and reset* section holds saving,
  importing and exporting your settings, earlier copies, Sluice's folders and Reset all. *Updates* gained *Rebuild the audio engine* (any
  time, with what happened last time) and *Uninstall*.
- **Glass that looks like glass.** On KDE Plasma (with KWin's blur) the window itself is see-through and KWin blurs your wallpaper behind
  it: *Settings > Themes and skins > See-through window*, on by default for Glass, taking effect at the next start. Elsewhere, or with it
  off, Sluice paints soft shapes in the theme's colours behind the panes, with a fine grain. The panes are more see-through (about 38% on
  Dark, 52% on Light), lit along their top edge, with a faint glow from the top and no solid borders; tracks and meter wells are see-through
  shades; faders glow. A readability guard makes a pane more solid wherever the theme's text would read below 4.5:1 over what is behind
  it. *Reduce effects* turns the blur, the see-through window and the backdrop off.
- **Glass blur actually works.** Sluice runs its own Qt (from PySide6), so KDE's window-effects library looked for its plugins in the wrong
  folder, printed "Could not find any platform plugin" and blurred nothing. Sluice now tells it where the system keeps them, and only uses
  it when the system's Qt is the same version as Sluice's (the bug report says why not otherwise).
- **Glass desktop widgets** are more see-through (guarded the same way, against any wallpaper), and the Channel levels list is see-through
  too.
- **Dragging desktop widgets on KDE.** Layer-shell widgets are moved by Sluice, and Qt's idea of the pointer's screen position is out of date
  for them, so they lagged and jumped. They now move by the pointer's distance from where they were taken, one step per frame the compositor
  shows; they snap to edges and other widgets only when let go (a pause mid-drag no longer snaps them away); and the pointer shows an open
  hand where a widget can be taken.
- **Widgets put away with Ctrl+Shift+W are saved,** so the same key brings them back after quitting or an update's restart.
- **Only the tray when minimized.** Wayland never tells an app it was minimized, so with "keep running in the tray" Sluice stayed in the
  taskbar. Sluice now watches for KWin suspending the window right after it was in use, and hides into the tray (only when a tray is there).
  *Ctrl+W* and *Hide to tray* in the ☰ panel always do it. The KWin rule Sluice offers for widgets now also keeps them out of the taskbar,
  the pager and Alt-Tab.
- **Menus everywhere look the same.** The shared menu style is on the whole application, so the tray's menu, a desktop widget's menu and a
  message box with no parent window are styled too.
- **The default window fits five channels** beside Listen and Broadcast (1680 x 860; smaller screens get a window that fits them). Since
  0.11.5 it fitted four.
- **Tile tiles are only as tall as their lanes** (a folded tile is 264 x 192): the empty band above the effects row is gone.
- **Engine rebuild fixed.** It followed the link a venv's Python is (to /usr/bin/python), told maturin the environment was /usr and failed
  with "Failed to find pip". It now uses the venv itself, puts its pip first, and says the build's last lines if it fails.
- **Fewer helper processes.** With PipeWire's change watcher running, the check for apps on the raw microphone runs only after a change
  (and once a minute to be safe), instead of every 5 seconds: about 15 pw-link processes a minute while idle became a handful.
- **No idle maths threads.** Sluice keeps numpy's maths libraries to one worker thread (they started one per processor thread: 31 idle on a
  32-thread CPU). A value you set yourself is kept.
- **Bug report.** New summary lines: the audio engine, whether this Sluice ships a newer one, and the last rebuild and how it went; the last
  update; each open widget (layer-shell or window, blur on); whether this desktop tells Sluice it was minimized. The audio section says when
  the worst block was, and whether that was during start-up.
- **Log names match the files:** `sluice.update_install`, `sluice.desktop_place`, `sluice.control_socket`.
- **Original's dropdown workaround removed** (0.11.6 made it unnecessary).
- **Checked:** an update swaps the whole program folder, so modules a new version dropped do not linger (now tested); MIDI and Stream Deck
  bindings send named commands, never key presses, so moving Hear Broadcast to Ctrl+H changed nothing for them; What's new shows the notes
  of every version you skipped.

## 0.11.6
A new Glass skin, desktop widgets with their own skin and theme, the KDE layer-shell fix from the 0.11.5 bug report, menus and shortcuts put in
order, and fixes to Tile, Nexus and Original.
- **KDE desktop widgets fixed.** Sluice asked KDE's layer-shell library for a function under a misspelt name, so on Plasma 6 widgets fell back to
  ordinary windows. The names are now built from their parts and checked in a test against the list Plasma 6 exports. Only the four functions
  widgets cannot work without are required; the others are used when they are there. Widgets now open on the screen they were left on (not
  whichever screen is active) and never take the keyboard when shown. The bug report says how widgets are shown (layer-shell or ordinary windows, and
  why), and the README explains the KDE setup.
- **Glass, a new skin.** Frosted panes over a soft wash of the theme's colours: cards, buttons and chips are see-through with a bright edge along
  the top. It works for the window and for the desktop widgets; on KDE Plasma, KWin blurs what is behind Glass widgets (through KDE's
  window-effects library); elsewhere they are see-through without the blur. *Reduce effects* turns the blur off.
- **Desktop widgets can have their own skin and theme.** *Settings > Themes and skins > Desktop widgets* has a Skin and a Theme, both "Same as the
  window" until you choose. The Channel levels widget follows too.
- **Looks are now skins.** "Look" is "Skin" everywhere you read it, and the Settings section is *Themes and skins*. The skin pictures are redrawn:
  Nexus's glass, Calm's shadows and the new Glass.
- **Original.** Its text is the same size as in the other skins (it looked shrunken beside them); its cards are wider to fit, so the window shows
  the compact list below 760 pixels, as the other skins do.
- **Menus and dialogs look the same in every skin.** The shared style reaches only dialogs, menus and tooltips, so none of it leaks into a skin.
- **Menus put in order.** *File* has Reset all settings. *Mixer* has sections: Channels, Mixes, Quick mutes. *View* says Skin. The Settings menu
  (Original) follows the Settings window's sections, with Controllers. *Help* is grouped (Learn, Something wrong, Community, About) with Uninstall
  apart at the bottom. Section headings show their words (no blank bands), every shortcut has at least 24 px of room before it, "…" marks only
  items that open a window or ask something, and greyed-out items are easier to read. The theme menu has *Your themes* and *Manage* headings.
- **Shortcuts.** New: Ctrl+Q (Quit), Ctrl+1 and Ctrl+2 (Columns, Rows), Ctrl+Shift+W (close your desktop widgets, and again to bring the same
  ones back), Ctrl+0 (reset the window size). Hear Broadcast moved to Ctrl+H, away from Mute Broadcast's Ctrl+Shift+B. A test fails if two
  actions share a shortcut or one is missing from the shortcuts list.
- **Spacing in every window.** A test opens Settings (every section), Effects, What's new and Recording devices for OBS in every skin and fails on
  anything cut off, overlapping or outside the window. Settings works from the keyboard and a screen reader: Tab between controls, the arrow keys
  between the skin pictures, Space to choose, and every control is named.
- **Tile.** Tiles take a new theme's colours at once (a channel's colour is shaded differently on light themes; switching theme left the old shade).
  Listen and Broadcast keys sit 28 px apart, as the tiles do (they were 44). The fill up to a slider's handle is now solid: yellow channels stay
  yellow instead of turning olive. The channel and mix widgets lost the empty band at their bottom.
- **Nexus.** The Rows layout has the sound ring too: 48 px at the start of each row and in the middle of the Listen and Broadcast cards.
- **After an update.** When the new version comes with a newer Rust audio engine than the one built on your computer, *What's new* offers to
  rebuild it (a minute or two, in the background; restart Sluice afterwards).
- **Fewer connection checks.** Sluice ignores the changes its own links cause, waits for half a second of quiet before checking (an app starting
  makes a burst of changes), and logs what set each check off.
- **Wording.** The dropout messages point to *Settings > Audio* for the buffer.
- **Files renamed** to say what they hold: `launcher`, `control_socket`, `update_check`, `update_install`, `ui_widgets`, `ui_controllers`,
  `ui_skins` and `skin_*`. `sluice.updates` stays as a stand-in so the updater in 0.11.5 accepts this version.
- **Tests.** Each test's closed windows are now deleted, so the whole run needs about a quarter of the memory it did.

## 0.11.5
Every look and every theme cleaned up: real depth worked out from each theme, a redesigned Nexus with sound rings and glow, Tile keys that look like
keys, a Settings window, new desktop widgets, and the Free layout gone.
- **Depth from every theme.** Raised keys, glass cards, shadows, grooves and trays are now worked out from each theme's own colours (`sluice/depth.py`):
  shading keeps the theme's colour instead of turning grey, shadows take a deep shade of the theme's background instead of plain black, very dark
  themes (OLED Black, Terminal Green, Neon Tokyo, Aurora) get lit edges instead of shadows they could not show, and High contrast stays flat with solid
  borders. A theme file can still set any of these colours by hand (see `themes/README.md`).
- **Tile.** Full depth on every key: a face lit from above with a lit top edge, an 8 px lower edge with a dark rim, a tight shadow and a wide soft one,
  and enough room round each key that no shadow is cut off. The keys sit in a sunken tray with a front lip, 28 px apart. **Listen and Broadcast** are now
  short keys with a sideways slider, a Limiter switch and a chevron that folds out the device and the rest.
- **Nexus.** Glass cards with a lit edge in each card's colour and an outline from the accent; each card **glows with its sound**. Every channel and mix
  card has the **sound ring** at the top (36 bars round the app's icon). Listen is cyan and Broadcast coral (or the theme's own second colour). Light
  themes get crisp coloured top edges and soft shadows, never glow. *Reduce effects* turns off the shimmer and the glow.
- **Calm.** A light touch of depth: soft card shadows and grooves that look sunk in.
- **The looks' own colours replace only Dark (and Light, for Tile).** Every other theme keeps its own colours in every look, so Retro Purple, Midnight
  Blue, Amber Console and Paper look like themselves again. The Nexus colours and Tile colours switches are one: *Look's own colours on Dark and Light*.
- **Easier to read.** Greyed-out text reads at 3 to 1 or better on every theme, the Live label and muted buttons at 4.5 to 1, slider handles have an edge
  you can see on light themes, and channel colours are darker shades on light themes so yellow and green stand out in their grooves. One test checks
  every look on every theme.
- **A Settings window.** The ⚙ button beside ☰ opens it: Appearance (a live picture of each look in your theme, the theme, the look's own colours,
  reduce effects, the layout), Audio, Startup and background, Controllers and Updates. ☰ keeps File, Mixer, View and Help, with Settings… (Ctrl+,)
  at the bottom. The right of the top bar shows only status, and there is room between the top bar's buttons and the line under it.
- **Desktop widgets.** Two new ones: a **channel** (a slider and mute for each mix) and a **mix** (its slider, Mute and the Limiter). Widgets snap to the
  screen's edges and to each other and remember a place on each screen. On KDE Plasma under Wayland they use KDE's layer-shell when it is installed, so
  they can place themselves and stay on top; otherwise Sluice can add a KWin rule that keeps them on top. Every widget follows the look in use.
- **The Free layout is gone.** If you used it, Sluice opens in Columns; its saved positions are dropped. Nexus and Tile no longer need it.
- **Themes.** The pack has 21 themes: the copies of built-in themes went, and so did six that looked almost the same as another (Cassette, Sepia Reader,
  Studio Slate, Vintage Hi-Fi, Halloween, Ocean). One you already imported keeps working; if its file is gone, Sluice uses the closest built-in theme.
- **Lighter.** Sluice watches PipeWire for changes (one `pw-link --monitor`) instead of starting three `pw-link` processes every few seconds to look.
  With every meter moving, a meter update costs about 0.3 ms in Calm, 1 ms in Tile and Original and 1.1 ms in Nexus; a test keeps every look under 1.5 ms.
  Meters and rings on a card paint what is behind them, so a frame redraws only them; rings out of sight are not redrawn.
- **Tidier code.** `ui.py` is split into five modules and `ui_tile.py` into three; the tests are named by what they check, not by version; unused code
  is gone.

## 0.11.4
The Tile look becomes raised keys in a tray, light and dark; lighter meters in every look; and fixes to spacing, the Free layout and the command line.
- **Tile: raised keys.** Each channel is a key: a face lit from above, a thick lower edge and a soft shadow, in a tray. Each mix has a groove
  that is both its fader and its meter (a soft fill for the fader, a bright fill for the sound, a tick for the peak) with a white handle.
  Small buttons are keys too and look pushed in while on (muted, linked). White keys on Light and Paper, graphite keys on the dark themes.
- **Tile: everything matches.** The Listen and Broadcast cards, the rows of the Rows layout, the compact list and the desktop widgets (the
  microphone button, the volume dial and the channel list) are keys too. The desktop widgets now follow the look and the colours you choose.
- **View > Tile colours.** On (the default), the built-in themes show the Tile look's own key colours; off, every theme keeps its own.
  High contrast and imported themes are never changed.
- **Tile: fold out, move, focus.** Fold a key out for a dB scale, its effects as chips you switch on and off, and its apps with a Move
  button. Drag a key by its name to move it (a dashed "Drop here" slot shows where it lands; Escape puts it back), or use Move earlier /
  Move later in its menu. A key with the keyboard focus has a ring in its channel's colour.
- **Inter and JetBrains Mono** come with Sluice (SIL Open Font License; the licences are in `sluice/data/fonts`) and are used by the Tile look,
  so it reads the same on every computer. Nothing is installed on the system.
- **Lighter meters.** The meters in every look are drawn from shapes made once instead of being cut to shape every frame: Calm uses about
  half the processor time it did for its meters, Tile less than half of what its first version did.
- **Long channel names** end in "…" instead of being cut off, in every look and layout; the tooltip has the whole name.
- **Rows with the Recording mix.** The window offers the Rows layout only when every mix has room for its slider, level and mute button (it
  shows the compact list otherwise), and three mix cards stand at the side only when the window is tall enough. Before, the levels could sit
  on the sliders and the third column ran off the edge; with two mixes this could happen in windows 980-1080 pixels wide.
- **Free layout.** A card opens where it covers the fewest nodes. In Tile, one key is folded out at a time, over the others, with a deeper
  shadow; clicking the floor or Escape folds it back. Keys no longer overlap when the Recording mix makes them taller, and the Broadcast key
  names its real device (it said "Default output").
- **Command line.** `sluice --rollback` now holds its lock until the old files are back, so a Sluice started meanwhile cannot run half-replaced
  files; `--cleanup` and `--uninstall` let go of the lock when they finish.
- **Bug report** says whether Tile colours are on.

## 0.11.3
The window fits any size, a new Tile look, desktop widgets, and a fix for the audio engine going silent when channels change.
- **Audio engine fix.** Adding, removing or reconnecting channels while Sluice runs no longer blocks the audio for a moment (the Rust engine now does its slow
  work outside its lock). This needs the new engine, **version 0.10.1**: run `./install.sh` again to rebuild it. *Help > Save bug report* warns if the one
  you have is older.
- **The window fits its size.** Cards wrap onto more rows instead of being cut; Listen and Broadcast sit on the right when the window is wide and in a bar at the
  bottom when it is narrower; text and controls scale in steps. When the window is too small for cards (short, or narrow and tall) it shows a **compact list**,
  one line per channel. Your saved layout is never changed by this: make the window bigger and it returns. Overlaps and scrollbars over readouts found at 900x600
  and 1280x800 are fixed.
- **Menus reorganised.** View: Layout, Appearance (Look, Theme), Desktop widgets, Window. Settings: Startup, Audio, Updates. Nexus-only items show only in Nexus.
- **Bug report** now lists the window size, the size step, where Listen/Broadcast are docked and how many times the window rearranged itself; paths and host
  names are hidden the same way everywhere.
- **Easier to start.** The first-run guide has a step for choosing a look (Compare looks), plain labels, and every control has a name and keyboard focus.
- **Tile look.** A dark or light look with a lit edge on each card; Columns, Rows or Free (tiles that fold out). About as light as Calm.
- **Desktop widgets** (*View > Desktop widgets*): a microphone mute button, a volume dial for Listen or Broadcast (scroll to change, click to mute) and a channel
  list, as small borderless windows that stay on the desktop with Sluice's window closed. They come back next time and cost nothing while nothing changes.
- **Live meters for other programs.** `sluice ctl meters` prints the levels once; `sluice ctl watch` prints them ten times a second.

## 0.11.2
Lighter Nexus, and a tidy-up of the layouts.
- **Nexus uses less processor time.** The rings are redrawn 15 times a second instead of 30 (the sound still updates at full rate and the bars fall
  back at the same speed), so the whole window costs about 7-8% of one core, close to Calm. While the Sluice window is not the one you are using,
  Nexus updates at half rate again; it stays live, so it still works on a second screen beside a game.
- **No clipped text.** The *BROADCAST* tag on narrow Nexus cards was two pixels too wide; fixed. Every look, layout (Columns, Rows, Free), four
  themes and three window sizes were checked for text cut off or controls outside their card.
- **Free layout holds any number of channels.** The canvas grows (and scrolls) to hold every node, so channels past the bottom edge no longer pile up there.
- **Nexus colours on every dark theme.** Dark, Retro Purple, Midnight and Amber now show Nexus's neon colours in the Nexus look. A new *Nexus colours*
  switch under View > Theme (on by default) turns that off so each theme keeps its own colours. Light, High contrast and imported themes never change.
- **Soft glow on the rings and the active fader.** Drawn once and reused, so it costs next to nothing; *Reduce effects* turns it off.
- **Neon edge lines** on the cards, top bar and nodes in Nexus.
- **Lighter while hidden.** With Sluice in the tray it checks devices and links every 4 seconds instead of 2.
- **Compare looks.** View > Look > *Compare looks...* shows a small picture of Calm, Original and Nexus in the colours of your theme, with a button to pick one.
- **Steadier tests.** The JACK test no longer crashes the whole test run on a busy computer (its helper called libjack while the test server was still starting), and it stops its clients however it ends. No change to the program itself.

## 0.11.1
A third look, **Nexus**: a neon dark look where every channel is a ring that pulses with its sound.
- **View > Look > Nexus.** Each channel and mix is a ring of bars around the app's icon, in the channel's colour. A chain badge on the ring shows
  a linked channel and a red *MUTED* tag shows a muted one. Nexus has its own deep-blue dark colours; other themes keep their colours.
- **Waveform faders.** Point at a fader (or focus it, or drag it) and the recent level of that channel draws behind the slider. It is drawn
  only while shown.
- **Free layout** (View > Layout > Free, Nexus only). Every channel and mix is a node you drag anywhere; Sluice remembers where. Click a node
  (or press Enter) to open its full card beside it, and click empty space or press Escape to close it. Each node shows the level of each mix, and
  muted mixes are struck through. *Tidy up* puts the nodes back in a grid. Other looks show Columns; your Free choice is kept.
- **View > Reduce effects.** For slow computers: the rings stop shimmering and the faders show no waveform.
- **Bug report** now starts with one line saying the look, the layout actually shown and whether effects are reduced.
- **Light on the computer.** The rings are drawn in a single stroke at 16 steps and redraw nothing while quiet; the waveform is only recorded while shown.
  Memory use is the same as Calm; processor use while moving is about 10% of one core for the whole window, 7% for Calm.

## 0.11.0
Two looks to choose from: **Calm** (the look you have now) and **Original** (Sluice as it looked in 0.9.7, with everything Sluice can do today).
- **View > Look.** Pick **Calm** or **Original**; the window changes at once and Sluice remembers your choice. Your colour theme
  (View > Theme) works in both.
- **Original is the 0.9.7 window, not just its colours.** The menu bar runs across the top, each channel is a strip with a bar in its colour,
  and the buttons say what they do (*Mic live*, *Effects (2/3 on)*, *LINK*, *M*, *LIM*). The faders and level meters are drawn as they were,
  the Listen and Broadcast cards and the *+ Add a Recording mix* strip are back, *Playing now* is a row of app chips under the cards, and the
  version, dropout count and Demo mode sit in the status bar again. Dark, Light, High contrast, Retro Purple, Midnight Blue, Amber Console
  and Paper show the colours they had in 0.9.7 in this look; themes you imported keep their own colours.
- **Nothing is lost in Original.** Effects and their live view, apps and games, the wheel over level numbers, the tray, the first-run screen,
  keyboard control and every menu work the same as in Calm. One thing differs by design: 0.9.7 had no Rows layout and no *+ Add channel*
  button, so Rows keeps today's shape (in the old colours) and a channel is added from *Mixer > Add channel*. Columns and Rows are
  switched under *View > Layout* in this look, since it has no top bar.
- A look that Sluice does not know (for example from a newer version) is ignored and Calm is shown.

## 0.10.5
A small follow-up to 0.10.4: a bigger tray icon, a logo with no empty margin around it, and the mouse wheel on the level numbers.
- **Scroll over a level number to change it.** Put the mouse on a channel's Listen, Broadcast or Record number (or the master number) and
  turn the wheel: one notch is 1 dB, and holding **Shift** makes it 0.1 dB for fine steps. The level stops at the ends (+12 and -60 dB),
  and a linked channel moves all its levels together, as the faders do. Typing a number still works. The other number boxes ignore
  the wheel, so scrolling a list past them never changes a setting by accident. The tooltips say so.
- **A larger tray icon.** The logo now fills the tray icon, so it is easier to see in a small panel.
- **The logo files are trimmed to the logo.** The picture used to carry an empty margin, which made the icon look small in the tray, in
  the applications menu and in file managers. The margin is gone from the SVG and every PNG size.

## 0.10.4
A follow-up to 0.10.3: the new logo, finished (and its tray icons to match), a button that no longer gets cut off, and a quieter, clearer bug report.
- **The logo, finished.** The ring is deep teal and the S is coral, on a **transparent background** (no tile), so it reads on light and dark
  panels, in the tray and in the applications menu. The S is still the letter from Inter Bold (SIL Open Font License).
- **The tray icons follow the logo.** While you talk the ring closes in a lighter teal; while your microphone is muted the whole logo fades,
  the ring turns red, and a bigger red badge with a bar sits in the corner.
- **The *Mute my microphone* button is no longer cut off.** Its border was 2 pixels taller than the room the layout gave it.
  A test now checks every button in both layouts and both themes.
- **Menus: every item has its own Alt-key letter**, so Alt+letter never lands on the wrong item. The menus' wording is otherwise unchanged.
- **Crash log housekeeping.** Crash traces from sessions older than the last 10 move to `crash-archive.log` (with the Sluice version that
  wrote them), so a crash that was fixed long ago stops being reported. If only old traces remain, the bug report says so in one line:
  "No native crash in the last 10 sessions. The last archived trace was written by ... (Sluice 0.9.7)". A new crash still shows in full.
- **The bug report lists the maths libraries loaded** (OpenBLAS, MKL, OpenMP, ...), which start worker threads of their own and can explain
  a crowd of threads named "python". It also says how to test them: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 sluice`.
- **The bug report's CPU numbers are fairer.** After Sluice updates itself and restarts, the CPU split counts from the restart (it used to
  mix the old run in), and the "busy while hidden" warning no longer blames the audio work, which has to run.
  The Rust engine's number is labelled as numbered apart from Sluice, so it can look older than Sluice itself without being out of date.
- **The self-check's "effects" line** now says which effects engine is used instead of an error.

## 0.10.3
A tidy-up release: a new logo, menus that are organised the way other apps' are, a clearer bug report, and a fix that keeps one rare crash from coming back.
- **A new logo.** An upright white S inside a teal ring with two gaps, on a dark rounded tile. It replaces the red-noise S in the window,
  the applications menu, the tray and the README. The S is the letter from the font Inter Bold (SIL Open Font License), converted to a shape.
- **The tray icon, redrawn for the new logo.** While you talk the ring closes and glows and the tile gets a teal edge; while your
  microphone is muted the ring turns red and a red badge with a bar appears in the corner.
- **Menus put in order.** Every item now lives in exactly one place:
  *File* holds your settings and files (Save, Import, Export, Restore earlier settings, **Open folder**, Quit);
  *Mixer* holds what you do while mixing; *View* holds how the window looks (Layout, **Theme**, Full screen, Reset window size);
  *Settings* is grouped under *Startup*, *Audio* and **Updates** (Update automatically, Check for updates and Go back to the previous version now sit together);
  *Help* holds the shortcuts, what's new, the bug report, the links, About and, last, Uninstall.
  A "..." now ends only an item that opens a window asking for something; switches and choices have none.
- **The shortcuts list is built from the menus**, so it cannot disagree with them. It was missing Ctrl+M (mute my microphone).
- **The bug report shows where the CPU goes.** A new block splits Sluice's CPU between the window (and the engine's timers), the audio
  callback, every other thread, threads that have ended and the helper programs, and a list of threads by name (with how many of each
  and what they used) explains the thread count. Numbers and thread names only.
- **A PulseAudio crash, cleaned up.** Three old crash traces ended inside the audio library when it was asked for a list on a dead
  connection. The check that prevents this (added in 0.9.7) was lost whenever Sluice reconnected after an error; the new connection now
  has it too. The bug report also lists the last few calls to the audio server, so a future crash shows what led up to it, and the
  self-check (`sluice --diagnose`) uses the same check.
- **No silent errors.** Every place that catches any error now logs it (or says in a comment why silence is right), so problems that
  were swallowed before can show up in the log and the bug report. A test fails if a new silent one is added.
- **Inside:** the 3,000-line `ui.py` is split into the window, `ui_menus.py`, `ui_themes.py`, `ui_tray.py` and `ui_updating.py`
  (no change in behaviour). `docs/PUBLISHING.md` now has the safe way to put a new version into a clone.

## 0.10.2
- **The tray, tidied up.** *Settings > Running in the background* now holds *When I log in* and *When I close the window* together
  (they used to be two separate menus that referred to each other), with plainer wording (*Keep running in the tray*) and a
  label that says where *Start minimized* goes, to the tray or the taskbar. A desktop without a tray gets a note in the menu.
- **A tray icon that shows what is happening.** It lights up (the gate handle and the edge turn teal) while you talk, and has a
  red badge while your microphone is muted. It follows your microphone after its effects, so a closed Noise Gate keeps it dark.
- **A fuller tray menu:** Show/Hide, Mute my microphone, Mute Listen, Mute Broadcast, Hear Broadcast and Quit, all ticked to match.
- **A one-time question when you first close the window.** If your desktop has a tray and you have not chosen what closing does,
  Sluice asks once: *Keep running in the tray* or *Quit Sluice* (with *Do not ask again*), or *Cancel*. Changing the choice in
  Settings also stops the question.
- **Its efficiency in the bug report.** A one-line summary at the top and a section with Sluice's own CPU (window open and hidden),
  memory, how much of each audio block its processing uses, meter updates a second, which features were on, and plain *flags* for
  anything wasteful. Numbers only: no device, app or channel names. A running Sluice saves a snapshot once a minute and when it
  quits, so `sluice --report` from a terminal shows it too.
- **Helper programs in the efficiency numbers.** The CPU figure now includes the CPU of `pw-link`, the helper program Sluice
  starts to read and make connections, and the report says how often it is started (and flags it if that is often). Starting a
  program costs more than the work itself, so this shows whether polling is a real cost.
- **The tray icon follows your voice with the window hidden.** A watcher (5 times a second) runs only while the window is hidden in
  the tray with the microphone live; it stops when the window shows, when you mute and when there is no tray. Starting in the tray
  also stops the window's meters, which used to keep running although the window was never shown.
- **Command-line text:** `--minimized` and `--autostart minimized` now say "to the tray or the taskbar".
- **A new logo.** The sluice gate is now an S: sound comes in as red noise at the top, passes the gate handle, and goes out as a
  clean teal curve at the bottom. The SVG and every PNG size (16 to 512) were redrawn.

## 0.10.1
A polish release for the 0.10.0 look: pictures for your apps, an add button that never disappears, a clearer Rows layout and crisper drawing.
- **App and game pictures.** Every app, game and device on a channel now shows its own picture next to its name: the icon
  from its desktop entry or the running program, the Steam cover for Steam games, and a coloured letter when there is none.
- **The + Add app or device button always stays in view.** It used to be pushed out of the card once a few apps were
  added. It is now pinned under the list, and the list scrolls above it.
- **Listen and Broadcast are easy to tell apart in Rows.** Listen (what you hear) is blue with a headphones icon and
  Broadcast (what your stream hears) is amber with a broadcast icon, in the headings, the cells and the tags.
- **Crisper on 1440p and other screens.** Icons are drawn at the exact pixels of your screen with straight lines snapped
  to whole pixels, so they stay sharp at 100%, 125%, 150% and 200% scaling. Fader handles and meters are aligned the same way.
- **Clicking a button no longer resizes the window.** The keyboard focus ring added a 2-pixel border when a button was clicked, which made
  the Mute, Limiter and other buttons slightly larger and nudged the layout. The border is now always there (transparent), so
  nothing moves. A test checks every control in both layouts.
- **One bug report, not two.** *Save bug report* and `sluice --report` write only the file with the version and date in its
  name. The extra `sluice-report-latest.txt` copy is gone (an old one is removed the next time you save a report).
- **A new logo** to match: the sluice gate drawn as a fader handle between two slim tracks, over teal water, on the new dark
  tile. The PNG sizes (16 to 512) and the SVG were all redrawn.
- **Test fixes for older Pythons.** PySide6 6.12.0 crashes on Python 3.10 and 3.11, so those installs now use PySide6 below 6.12. The BROADCAST label also fits when the system has to use a wider fallback font.

## 0.10.0
A new look, a Columns/Rows choice, a live view of your voice in the Effects window, and an uninstaller that tells you what it left.
- **A refreshed interface.** Calmer dark and light looks on one 8-pixel grid with three text sizes. Every channel card is
  the same height, with a dashed **+ Add app or device** chip, slim painted faders, gradient level meters, icon mute
  buttons and plain wording (*Link levels*, *Limiter on*). Listen and Broadcast are matching cards. **Playing now** is one
  button that lists the apps making sound. A visible focus ring shows where the keyboard is, and the faders work from
  the keyboard (arrows, Page Up/Down, Home, End).
- **Columns or Rows.** Switch from the top bar or *View*; Rows puts every channel on one line with a small meter and
  fader for each mix. Your choice is saved.
- **The top bar shows what matters again:** the version (small and grey), a *Live* chip, and a chip with the dropout count
  and `48 kHz · 512 frames`. Hover it for what the numbers mean.
- **A first-run screen** for an empty mixer: three steps (choose your microphone, add your apps, pick Sluice in your
  streaming app) and *Try the demo*.
- **Effects window redesigned.** Your effects are cards from left to right with numbers, short descriptions and an on/off
  switch. Room and Voice style are one-line choices, *My presets* and *Hear my original microphone* sit beside them, and
  the selected effect's sliders are in a panel of their own.
- **Your voice, live.** The Effects window now draws your voice going in (grey) and coming out (colour) of the effect you
  have selected. The Noise Gate shows its threshold, whether it is open, and where your room and your voice sit; the
  Compressor shows its curve with a dot for your voice and how much it is turning you down; the Limiter shows its
  ceiling; the EQ, High-pass, Noise Reducer and Echo Reducer show your voice by pitch. Nothing is recorded or stored:
  it only looks at the sound in memory while the window is open, and stops when you close it.
- **Uninstall reworked.** *Help > Uninstall Sluice...* and `./uninstall.sh` offer **Uninstall, keep my settings** and
  **Remove everything**, list what they will remove, optionally clear pip and cargo download caches, ask whether to
  delete the git folder when the install is a clone, and finish with a check that says either "nothing of Sluice is
  left" or lists exactly what is. They also say what stays (system packages, shared caches, files Sluice did not create).
  New options: `--keep-settings`, `--clear-caches`, `--remove-git-folder`, `--yes`, `--dry-run`.
- **All 30 themes updated** with 13 new colours (surfaces, text, meter background, mute, live chip, dashed lines, focus
  ring). Older theme files still work: Sluice works out any colour they leave out. Theme previews and the README
  screenshots were regenerated.

## 0.9.7
Bug reports that are easy to tell apart, clearer messages, a guard against a PulseAudio crash, and quieter installs.
- **Bug reports have dated names.** *Help > Save bug report* and `sluice --report` now suggest
  `sluice-report-0.9.7-2026-11-14-1002.txt` (version, date and time), so several reports sort by time and show which
  Sluice wrote them. The first lines inside say it too. A copy named `sluice-report-latest.txt` is kept beside them, and
  only the newest ten dated reports are kept. A file you name yourself is written alone and never deleted.
- **Saving a report that fails now says why** (a message box, and the log) instead of doing nothing. `sluice --report`
  prints the reason too.
- **A clearer "already running" message.** When a running Sluice cannot be reached, the message names its version and
  process number and gives the exact `kill` command to close it.
- **PulseAudio crash guard.** Twice a native crash (`Fatal Python error: Aborted` inside the sink-input and source list
  calls of libpulse) was recorded after PipeWire's connection went away. Sluice now checks the connection before each
  call and treats a dead one as an ordinary error, so it waits for the server and restarts itself instead of aborting.
  This has not been seen to fix a crash yet: if a crash.log shows it again, please send the report.
- **Quieter install.** `./install.sh` keeps pip's long output in a file and shows it only if something fails. The
  setuptools warnings about the license and about `sluice.data` are gone (`pyproject.toml` uses an SPDX license and lists
  the data packages; building needs setuptools 77 or newer, which pip fetches by itself).
- The GitHub test workflow builds the Rust engine with `maturin build` and installs the wheel (the old step needed a
  virtual environment that the runner does not have).

## 0.9.6
Clearer *Measure my room* results, a safer way to keep your presets up to date, and a warning about raw microphones.
- **Measure my room** no longer just says "try again" when it hears nothing. It says the room is either extremely quiet
  or the microphone is not reaching Sluice, and offers **Use the quiet-room setting (-60 dB)** next to *Try again*.
  If no microphone is chosen for the channel it says that instead.
- **Keeping your own presets current.** After you change an effect on a channel that matches one of *My presets*, a
  note offers **Update preset** (asks first, default No), **Save as new...** or **Undo**. The built-in Room and Voice
  style choices are never overwritten.
- **Raw microphone warning.** If an app (Discord, OBS, a browser...) is recording straight from your microphone instead
  of the processed *Sluice (Broadcast)* source, a banner says so, since your effects are not being applied for it.
  Dismiss it per app and it stays away.
- Rust engine: the noise and echo reducers now allocate nothing while audio is running (all buffers are made once), and
  the sound is unchanged.
- README screenshots refreshed.

## 0.9.5
A faster audio engine written in Rust, and a way to uninstall Sluice.
- **Rust engine (optional).** The audio work now runs in Rust when it is installed: the Noise and Echo Reducers (about 7
  times faster), the built-in effects (High-pass, EQ, Compressor, Noise gate, Limiter, Gain), the mixing step (mix
  levels, peak limiter, meters), the arithmetic of *Measure my room* / echo / voice level, and the connection to
  PipeWire itself (ports, the block callback, load and dropout counting). The sound is the same to within rounding,
  checked against the Python and pedalboard versions. Without Rust, Sluice uses the Python versions automatically.
  `./install.sh` builds it when Rust is found. `SLUICE_NO_RUST=1` forces Python everywhere. VST3 plugins (pedalboard),
  the interface, settings, presets, updates and logs stay in Python. See `docs/RUST.md`.
- `sluice --diagnose` and the bug report have an *Audio engine* line that says which parts run in Rust.
- **Uninstall.** *Help > Uninstall Sluice...* or `./uninstall.sh` removes the launcher, menu entry, autostart, settings,
  logs and the install folder after showing exactly what it will remove. `--keep-settings` keeps your settings,
  `--dry-run` only lists, `--yes` skips the question. It refuses to touch your home folder or a git checkout.
- The 1024-frame buffer is not a default.

## 0.9.4
Presets that make an audible difference, a bug report that says what happened just before each dropout, and tidier project housekeeping.
- **New presets: Room and Voice style.** The Effects window has two rows of choices instead of the old preset list.
  *Room* (Quiet, Normal, Noisy, Very noisy) sets the Echo Reducer and Noise Reducer. *Voice style* (Natural, Broadcast,
  Game chat, Recording) sets the High-pass, EQ, Compressor and Limiter. Each effect belongs to one row, so they never fight.
  The choice that matches has a check mark; nudge any value, even by 0.01, and it says "(changed)" with a **Reset** button.
  Picking a choice adds any effect the channel is missing, in the usual order, so it replaces the *Use the recommended
  voice chain* button. The ready-made choices never set the gate threshold or Gain (those depend on your microphone).
- **My presets.** *Save as my preset* works from any state and also keeps the gate threshold and Gain.
- **New installs start on Room Normal + Voice Natural.** Existing settings are not changed.
- **Hear my original microphone** switches the whole chain off for a before/after listen. It is not saved.
- **Quiet microphone prompt.** If the microphone itself stays quiet while the Effects window is open, Sluice offers
  *Check my voice level*. **Measure my room** now also picks the matching Room choice, and a one-time tip points to it.
- **Bug report: what changed just before each dropout.** A merged timeline lists devices that appeared or went away, apps
  that started playing, recent kernel USB events and the computer's load, and says whether dropouts are still happening.
  Video streams (screen capture) and Sluice's own virtual devices are listed separately, not in the headline count. The
  `Cookie:` line is masked. New: **Help > I heard a glitch (mark this moment)** (Ctrl+Shift+G), and a clearer dropout tooltip.
- **A broken connection to the audio server is replaced** while listing the playing apps, instead of failing every half
  second until Sluice is restarted. The status bar offers **Try a larger buffer** after three dropouts.
- **Help > Open folder** groups the folder shortcuts.
- **Project housekeeping.** Python 3.14 is tested, `SECURITY.md` was added, release files carry a GitHub build
  attestation (`gh attestation verify`), and the GitHub Actions were updated.

## 0.9.3
A clearer bug report, a way to tell when a session ended badly, and more themes.
- **Update and restart buttons bring the window back.** After *Update now*, *Go back to the previous version*, or a
  setting that needs a restart, Sluice reopens with its window showing, even if it was first started minimized at login.
  (When PipeWire itself restarts, Sluice still comes back the way it started.)
- **Sluice notices when the last session did not end normally** (a crash, being stopped, or a power cut) and logs a
  warning with the time it was last seen running. It keeps a small `running` file in `~/.local/state/sluice/` for this,
  touched every few seconds and removed on a normal exit. Commands such as `sluice --report` or `--diagnose` never touch
  it, and they no longer start a new part of the log or the crash file.
- **Bug report improvements.** The log section now starts at the current session and ends with the last lines of the
  session before it (a crash happens at the end of a session), with long runs of near-identical lines collapsed to the
  first, a count, and the last (slow blocks are kept). The crash log says when it was last written and which session
  each trace belongs to. New sections list the CPU, its frequency setting, USB power saving and the USB device tree
  (no device names), and the `pw-top` section starts with the programs that show dropouts, most first.
- **Three more built-in themes:** Midnight Blue, Amber Console and Paper. **Settings > Theme > Get more themes...** opens
  a collection of 30 theme files on the project page (`themes/`), each with a preview. Importing a file that is an
  exact copy of a built-in theme just shows the built-in one.
- **No personal details in the About window or the bug report.** Your home folder is shown as `~`, and the saved bug
  report replaces your user name, computer name, user id, USB serial numbers and Bluetooth addresses with placeholders
  (device names, app names and plugin paths stay, since they help find bugs). Messages that name a saved file do the same.

## 0.9.2
Themes, a tidier menu bar, and clearer answers about dropouts and voice level.
- **Themes.** *Settings > Theme*: Dark (the default, same look as before), Light, High contrast, Retro Purple, and
  *Match my system*. The active one has a check mark. *Import theme* reads a small JSON file (colours only; unknown
  entries are ignored and a low-contrast theme asks before it is added), *Export current theme* writes one you can edit,
  *Remove an imported theme* and *Open theme folder* manage them. The level meters' green-to-red colours, Mute red and
  the Limiter teal stay the same in every theme.
- **Menus reorganised** into File, Mixer, Settings, View and Help. Everything chosen once (theme, audio buffer, start
  at login, closing behaviour, applications menu, automatic updates, MIDI controllers and Stream Deck) is under
  *Settings*, which also has **Reset all settings to the defaults** (your old settings are kept as
  `config.before-reset.json`; presets and controller assignments are kept). *Help* gains *Report a problem*,
  *Join the Discord* and *Project page on GitHub*. "Start minimized" now says what it does.
- **Third mix as a "+" strip** next to Listen and Broadcast: press it to add the Recording mix, and use the strip's
  menu to remove it. Three mixes now fit without cutting anything off.
- **Mute my microphone on the Mic strip** (the status-bar button is gone). Ctrl+M and the menu still work.
- **Presets** show the active one on the button ("Presets: Podcast"), say what they changed, and jump to the reducer page.
- **Dropouts explained.** Sluice measures how long its own work takes: after three or more dropouts the status bar says
  "mostly Sluice" or "mostly elsewhere", and the tooltip explains how to look with `pw-top`. "1 dropout" is singular,
  and the log keeps one summary line per 10 seconds instead of one per dropout. Bug reports now include the PipeWire
  buffer settings and `pw-top`; crash logs carry timestamps.
- **Check my voice level** (Noise Gate and Compressor pages): talk for a few seconds and Sluice tells you how much gain
  to add or take off, and can do it with the channel's Gain effect.
- **Compressor hint** when the Compressor is not doing anything because your voice never reaches its threshold.
- README: a note on OBS faders (leave them at 0 dB, mix in Sluice).
- No measurable change in CPU or memory compared with 0.9.1.

## 0.9.1
Sluice can now update itself, and the release page is named after the version.
- **Update now.** *Help > Check for updates* shows what the new version changes and, when it can, an **Update now**
  button: Sluice downloads the release, checks it against its checksum, starts the new code once to see that it loads,
  and then asks you to restart. If you choose *Later*, it is installed the next time you close Sluice. Nothing is
  swapped while Sluice is running. Your settings, presets and the `.venv` folder are not touched, and if the new version
  needs another Python package it is installed first (and nothing changes if that fails).
- **Update automatically** (*Help*, off by default). When it is on, Sluice asks GitHub once, 20 seconds after it starts,
  and downloads and checks a newer version in the background. It is installed when you close Sluice, never in the middle
  of a call or a game.
- **Go back to the previous version** (*Help*, or `sluice --rollback` when Sluice does not start): the files from before
  the last update are kept and can be put back.
- **Safe by design.** Only https downloads from github.com; a checksum file that must match; archives with unsafe paths,
  links or odd sizes are refused. A copy that is a git checkout, or in a folder Sluice cannot write to, is never
  changed: update those with `git pull` or the way you installed them. The checksum catches a damaged or cut-off
  download; it does not protect against a release that was tampered with on GitHub itself.
- **Releases** are now titled "Sluice 0.9.1 (beta)" (tag `v0.9.1`), carry a `.sha256` file beside the zip, and the
  release workflow refuses to run if `CHANGELOG.md` has no section for the version.
- Tests no longer depend on `scipy` or on `tests` being importable as a package (the cause of the failed CI run).
- Honest limits: the updater was tested against simulated releases and a throw-away folder, not a real GitHub release
  yet. The first real use is updating from 0.9.1 to the next version; 0.9.0 cannot update itself, so install 0.9.1 from
  the zip once.

## 0.9.0
Takes noise and echo out of your voice, not only out of the gaps between words, and fills in what was missing.
- **Two new effects: Echo Reducer and Noise Reducer.** The Echo Reducer lowers the tail of your room's echo, the part
  that keeps ringing after a word ends. The Noise Reducer lowers steady noise such as a fan, an air conditioner or road
  hiss, and it works while you are talking, which a gate cannot. They run after the high-pass and before the gate, and
  both are in the recommended voice chain. Each has a *Reduction* slider (turn it down if your voice sounds thin or
  watery). **Existing Mic channels do not get them automatically:** open *Effects* and use *Use the recommended voice
  chain*, or *Add*.
- **What to expect.** On simulated noisy, echoing rooms the pair made the voice cleaner by about 0.5 to 3.5 dB
  (`tools/tune_reducers.py` repeats the test), most for a fan, an air conditioner or road noise, least for a TV: a TV
  is speech too, so nothing that works on the sound's spectrum can tell it from you. They never made the result worse in
  the test, but they do not work wonders: the best fix is still a microphone close to your mouth. The test used
  computer-made speech, so **use the new *Compare* button** (it switches both reducers off and on while you talk) to
  judge by ear. Each reducer also shows how much it is turning your voice down right now.
- **Measure my room's echo.** On the Echo Reducer page: clap once and Sluice works out how long your room's echo lasts
  and sets *Room echo time*. In a loud room it tells you the clap was not clear enough instead of guessing.
  *Measure my room* (the gate) now also gives the Noise Reducer a starting profile, so it is right from the first second.
- **Presets** in the Effects window: Noisy room (the default), Very noisy room, Light touch and Quiet room, and your own
  (*Save these settings as a preset*). They never change the gate threshold, which depends on your microphone.
- **System tray.** *File > When I close the window > Keep running in the system tray* puts an icon in the tray: closing or
  minimizing the window hides it there, a click shows or hides it, and the icon's menu has *Mute my microphone* and
  *Quit*. Without a tray on your desktop, it falls back to the taskbar, so the window is never lost. (Tested with a
  simulated tray, not a real desktop.)
- **Mute my microphone**: a button in the status bar, *Mixer > Mute my microphone* (Ctrl+M), and
  `sluice ctl mic-mute on|off|toggle` for a keyboard shortcut or Stream Deck button. It also silences the
  *Sluice (Mic)* device that Discord and OBS listen to, which an ordinary mute does not. Push-to-talk is possible with the
  same command (see the README).
- **A third mix, "Recording"** (*Mixer > Third mix: Recording*): another virtual microphone, *Sluice (Recording)*, with its
  own faders and mutes, so a recorder can get a different blend from the one your audience hears. Sluice restarts to
  add or remove it.
- **Games from Lutris, Heroic/Epic and Bottles** now appear in the *App or game* list. (Written from those launchers' file
  formats and tested on files in those formats, not with the real launchers: tell me if one is missing.)
- **Sluice comes back by itself** after the audio server (PipeWire) is restarted: it waits for the server, saves your
  settings and starts again. (Previously you had to restart it.)
- **Lighter and quicker.** The two reducers share one pass: about 3% of one CPU core while you talk and 16 ms of delay in
  all, nothing when the channel is idle. After a long silence they no longer treat old sound as an echo of the new.
- *Measure my room* (the gate) still listens before the two reducers, so the threshold stays on the safe side.

## 0.8.0
Made for noisy, echoing rooms, and easier to see what each update changes.
- **Measure my room.** On the *Noise Gate* page in Effects there is a new button, *Measure my room...*. Leave your
  usual background noise on (fan, air conditioner, TV), stay quiet for 5 seconds, and Sluice sets the gate threshold just
  above that noise for you. It tells you plainly if you talked during the measurement, if the microphone is muted, or
  if the room is too loud for a gate to help (and what does help). The threshold depends on your microphone's
  gain, so measuring beats any fixed number.
- **New default effect settings, built for a noisy, echoing room** (air conditioner, fan, TV, road noise, bare walls):
  - High-pass is now two filters in a row (12 dB per octave) at 100 Hz. The old single one fell only 6 dB per octave
    and barely touched rumble.
  - Noise gate: threshold -30 dB (was -45, which never closed in a noisy room), a gentler 4:1 ratio (was 10:1), attack
    3 ms, release 100 ms. On a simulated typical noisy room it quiets the noise between words by about 15 dB (more with a
    quiet microphone, hardly any with a hot one or in a very loud room, which is what *Measure my room* is for); the old
    gate did nothing in any of them. `tools/tune_room.py` repeats the test.
  - EQ: small cuts at 250 Hz (-4 dB) and below 120 Hz (-2 dB) against room boom, less lift above 10 kHz (+1 dB).
  - Compressor and limiter are unchanged: in the test, gentler compression left the voice about 2 dB closer to the
    noise and harder compression made no difference.
  - Settings you already have are kept. To get the new values, use *Effects > Use the recommended voice chain*, or
    press *Measure my room...* for the gate.
- **What's new.** After an update, Sluice shows what changed, once (never when it starts minimized at login: it waits
  until you open the window). *Help > What's new in this version* shows it again. *Help > Check for updates* now also
  shows the notes of the newer version before you download it.
- **Games run through Wine or Proton match by name.** Counter-Strike 2 reports itself as `cs2.exe`; a channel that
  remembers `cs2` (or `cs2.exe`) now catches it either way, so you no longer have to add the `.exe` by hand.
- **Lighter on the CPU:**
  - A channel with no sound for 6 seconds stops running its effects and mixing (a silent channel now costs about a
    quarter of what it did); it wakes the moment sound returns. Reverb and delay tails are never cut off.
  - The controller (MIDI) reader only runs while a controller is plugged in, instead of waking up 100 times a second
    for nothing.
  - Looking for apps to route asks PipeWire one question instead of two, and link repair runs every 10 seconds
    instead of every 6.
- The README is up to date with this version, and `tools/benchmark.py` measures CPU and memory for anyone who wants to check.

## 0.7.0
First public beta. Everything below, plus:
- **When I close the window** (File menu): quit Sluice, or keep it running minimized to the taskbar. The default is to
  quit. *File > Quit* (Ctrl+Q) always quits, and a logout or shutdown is never blocked.

## 0.6.10
- Rolling backups of your settings: the last 5 versions are kept in `~/.config/sluice/backups/` (at most one every
  15 minutes, only when something changed), older ones are deleted automatically.
- *File > Restore earlier settings* lists them and restores one.
- Ready for GitHub: *Check for updates* understands GitHub's list of releases (so it sees pre-releases), releases are
  published from the changelog, and `tools/set-github-repo.sh` fills in your GitHub name. See `docs/PUBLISHING.md`.

## 0.6.9
- Settings save themselves: every 5 seconds, if something changed (and when you quit). *File > Save settings* still works.
  A fresh install writes its settings file straight away. Imported settings are never overwritten by the autosave.
- The channel menu item is now "Also offer as its own input: \u201cSluice (Game)\u201d" so it says what you get.

## 0.6.8
- **Sluice (Mic)** is on from the start: your microphone after its effects, as an input for OBS, Discord and games.
- The devices apps play into are now called "Sluice (Game) output" and so on, so no output shares a name with a
  microphone-style device.

## 0.6.7
- Starting channels are Mic, Browser, Game, Chat, Music, System, in that order (this replaces the 0.6.6 list).

## 0.6.6
  Existing settings are untouched.
- A microphone plugged in while Sluice runs is announced in the status bar.

## 0.6.5
- Fixed every virtual device being called just "Sluice" in OBS, Discord and pavucontrol: PipeWire cut the name at
  the first space. Names now come out in full ("Sluice (Broadcast)", "Sluice (Game)"), and Sluice reads each device
  back to check, trying a second way of writing the name if the first is wrong.

## 0.6.4
- Fixed Sluice starting in demo mode ("name_not_unique") since 0.6.2: the custom description given to its PipeWire
  node is removed. A clash with another "sluice" connection now gives a plain explanation.

## 0.6.3
- Fixed the applications-menu launcher failing with "cannot import name '__version__'": it now starts from a neutral
  folder, so a `~/sluice` project folder in your home folder is no longer mistaken for the package.

## 0.6.2
- *File > Start when I log in*: off, window open, or minimized to the taskbar (and `--autostart`, `--minimized`).
- Starting Sluice a second time brings the running window forward instead of doing nothing.
- The launcher shows a desktop notification when Sluice fails to start, and waits for PipeWire at login.
- (Reverted in 0.6.4.) Gave the PipeWire node a custom name.

## 0.6.1
- Virtual devices are named by what they are: "Sluice (Game)", "Sluice (Browser)", "Sluice (Broadcast)".
- Pressing Enter after typing a value in the Effects window no longer opens the Add menu.
- The applications-menu launcher logs its errors to `~/.local/state/sluice/launcher.log`; `--diagnose` checks the launcher.
- Dropouts during start-up and while loading effects are not counted; the status bar explains what a dropout is.
- If the Listen output device is missing, the system default is used instead of silence.
- When the JACK library is missing, the notice shows the install command for your distribution.

## 0.6.0
- Typed values: a box beside every effect slider and fader readout; double-click a slider to return it to its default.
- Works on more distributions: `install.sh`, per-distribution package hints in `--diagnose`, and an automatic fix for
  PipeWire's JACK library on Debian and Ubuntu.
- Lighter on resources: cached meter drawing, meters pause when the window is hidden, link repair every 6 seconds,
  an *Audio buffer* menu, and PySide6-Essentials instead of the full PySide6.
- Custom VST3 folders ("Where does Sluice look?").
- GitHub files: CI, release workflow, issue templates, publishing guide.

## 0.5.0
- Recommended voice chain with the best-known defaults; built-in effects always run in a fixed order.
- Faders and meters re-tuned.
- Separate recording devices per channel for OBS.
- Applications-menu launcher and icons.

## 0.4.0
- Renamed to Sluice. Settings from pwmix are copied over. New menu bar.
