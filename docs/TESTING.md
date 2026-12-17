# Help test Sluice

Sluice is close to 1.0, but it has mostly been used on one computer. Half an hour on yours, and one report file, is the
most useful help there is right now, especially on **Fedora, Ubuntu or Mint, GNOME, an X11 session, a plain USB
microphone or headset, a Stream Deck, or a capture card.**

Nothing here changes your computer for good: when Sluice quits, your own speakers and microphone are the defaults again,
and uninstalling removes everything.

## 1. Install

You need a Linux desktop with PipeWire (most current distributions; `pactl info` says "PulseAudio (on PipeWire …)").

- **Arch, CachyOS, EndeavourOS, Manjaro:** `yay -S sluice` (or `paru -S sluice`)
- **Anything else:** paste this in a terminal:

  ```bash
  curl -fsSL https://raw.githubusercontent.com/Matt-B-007/Sluice/main/get.sh | bash -s -- --beta
  ```

  It shows the package command for your distribution and asks before running it.

Then start Sluice from your applications menu, or type `sluice`.

## 2. Try these (about 20 minutes)

Tick what worked and note what did not. Exact words on the screen help a lot.

1. **First start.** Does the window open? Does it pick your microphone and your headphones?
2. **Your voice.** Talk: does the Mic card's ring move? Does the voice chain at the top show your voice going through it
   (the band and the IN and OUT meters)?
3. **Apps.** Play something in a browser, a game or a music player. Does it appear on the right channel by itself? Do its
   dials change how loud it is?
4. **Listen and Broadcast.** Mute a channel's Broadcast: is it still in your headphones? Turn on *Hear my stream* under
   Headphones: do you hear what an audience would?
5. **A recorder.** In OBS (or any recorder, or a Discord call), choose **Sluice: Broadcast** or **Sluice: Mic** as the
   microphone. Is your voice there, cleaned up?
6. **OBS** (if you use it). Turn on *Tools › WebSocket Server Settings › Enable* in OBS. Does Sluice connect by itself
   (*Set up apps* in the top bar › OBS)? Does the Broadcast dial on OBS's channel move OBS's own sounds?
7. **Both looks.** *Settings › Look*: switch between Console and Clean. Is anything cut off or overlapping? Try
   making the window small and large.
8. **The tray.** Close the window: does Sluice stay in the tray? Does clicking the tray icon bring it back? Does the
   On Air panel open? Does the tray icon look as big as the others, and does it match your desktop's theme (white on a
   dark one, dark on a light one)?
9. **Audio health.** Is it *Audio healthy*? Click **Delay** and try 1024: does the number change at once? If you hear
   crackles, does the count go up, and does a **Fix** button appear?
10. **A Stream Deck** (if you have one): give a button the command `~/.local/bin/sluice ctl mic-mute toggle`. Does it
    mute and unmute your microphone?
11. **Quit.** Quit Sluice from the tray. Do your own speakers and microphone work normally again?

## 3. Send a report

In Sluice: **Help (?) › Report a problem** (or `sluice --report` in a terminal). It makes one text file.

- It leaves out your user name, computer name, home folder and serial numbers, and it **never** contains OBS's password.
  It still has device names, app names and the names of OBS's sources: look it over before you send it.
- Send it as a [GitHub issue](https://github.com/Matt-B-007/Sluice/issues) with your notes from step 2, or in a
  **private** ticket on the [Discord server](https://discord.gg/awDvJ5Vj2S) (please not in the public channels).

Say which distribution and desktop you use, and whether it was Wayland or X11 (the report says too, but it helps).

## 4. Removing it

- Installed from the AUR: `yay -R sluice` (your settings stay in `~/.config/sluice`; delete that folder too if you like).
- Installed with the command: in Sluice, *Settings › Backup and reset › Uninstall Sluice*, or run the same command with `--uninstall`.

Thank you.
