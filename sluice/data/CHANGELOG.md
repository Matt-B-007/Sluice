# Changelog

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

Earlier versions: CHANGELOG.md in Sluice's source, https://github.com/Matt-B-007/Sluice/blob/main/CHANGELOG.md
