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
2. **Your voice.** Talk: does the mic card's circle move, and its In and Out bars? Try **Tune my mic**, then **Play back 5 s**:
   do you hear your last five seconds back?
3. **Apps.** Play something in a browser, a game or a music player. Does it appear on the right channel by itself? Does its
   circle change how loud it is?
4. **You and Stream.** Take a channel off the Stream (its *Stream* button): is it still in your headphones? Turn on *Hear my
   stream* on the Output card: do you hear what an audience would?
5. **A recorder.** In OBS (or any recorder, or a Discord call), choose **Sluice: Stream** or **Sluice: Mic** as the
   microphone. Is your voice there, cleaned up?
6. **OBS** (if you use it). Turn on *Tools › WebSocket Server Settings › Enable* in OBS. Does Sluice connect by itself
   (System › Audio health › *Apps* › OBS)? Does the inner (Stream) ring on OBS's channel move OBS's own sounds?
7. **Sizes.** Make the window small and large: it goes from the full mixer to a compact one and, narrow, to a strip. Is
   anything cut off or overlapping? In the strip, does **System** at the top right take you there, and **‹ Mixer** back?
   Make it as small as it goes (300 × 480) and short (about 600 high): does the mic card still fit, buttons below the dials?
8. **Typing and keys.** Double-click a circle's number, type 50 and press Enter: is it 50%, and is the box gone? Open
   *Advanced* on the mic card and press Escape: does it close? Press Tab until a card's circle is chosen: do its buttons
   and ⋯ show, and can Tab reach them?
9. **The tray.** Close the window: does Sluice stay in the tray? Does clicking the tray icon bring it back? Does the
   On Air panel open? Does the tray icon look as big as the others, and does it match your desktop's theme (white on a
   dark one, dark on a light one)?
10. **Audio health** (the System tab). Does it say *All good*? In *Sound*, try the 21 ms delay: does the number change at
   once? If you hear crackles, does the count go up, and does a button offer a larger delay?
11. **A Stream Deck** (if you have one): give a button the command `~/.local/bin/sluice ctl mic-mute toggle`. Does it
    mute and unmute your microphone?
12. **Quit.** Quit Sluice from the tray. Do your own speakers and microphone work normally again?

## 3. Send a report

In Sluice: **System › Report a problem** (or `sluice --report` in a terminal). It makes one text file.

- It leaves out your user name, computer name, home folder and serial numbers, and it **never** contains OBS's password.
  It still has device names, app names and the names of OBS's sources: look it over before you send it.
- Send it as a [GitHub issue](https://github.com/Matt-B-007/Sluice/issues) with your notes from step 2, or in a
  **private** ticket on the [Discord server](https://discord.gg/awDvJ5Vj2S) (please not in the public channels).

Say which distribution and desktop you use, and whether it was Wayland or X11 (the report says too, but it helps).

## 4. Removing it

- Installed from the AUR: `yay -R sluice` (your settings stay in `~/.config/sluice`; delete that folder too if you like).
- Installed with the command: in Sluice, *System › Backup › Uninstall*, or run the same command with `--uninstall`.

Thank you.
