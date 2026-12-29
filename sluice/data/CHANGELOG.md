# Changelog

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

Earlier versions: CHANGELOG.md in Sluice's source, https://github.com/Matt-B-007/Sluice/blob/main/CHANGELOG.md
