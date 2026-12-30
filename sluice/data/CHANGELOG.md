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

Earlier versions: CHANGELOG.md in Sluice's source, https://github.com/Matt-B-007/Sluice/blob/main/CHANGELOG.md
