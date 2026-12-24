# Changelog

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

Earlier versions: CHANGELOG.md in Sluice's source, https://github.com/Matt-B-007/Sluice/blob/main/CHANGELOG.md
