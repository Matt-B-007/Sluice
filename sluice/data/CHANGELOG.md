# Changelog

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

Earlier versions: CHANGELOG.md in Sluice's source, https://github.com/Matt-B-007/Sluice/blob/main/CHANGELOG.md
