# Help test Sluice

Sluice is close to 1.0, but it has mostly been used on one computer. Half an hour on yours, and one report file, is the
most useful help there is right now, especially on CachyOS with **another desktop than KDE, a plain
USB microphone or headset, a Stream Deck, or a capture card.** (Sluice is for CachyOS only for now.)

Nothing here changes your computer for good: when Sluice quits, your own speakers and microphone are the defaults again,
and uninstalling removes everything.

## 1. Install

You need CachyOS. Paste this in a terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/Matt-B-007/Sluice/main/get.sh | bash -s -- --beta
```

It shows the package command and asks before running it.

Then start Sluice from your applications menu, or type `sluice`.

## 2. Try these (about 20 minutes)

Tick what worked and note what did not. Exact words on the screen help a lot.

1. **First start.** Does the window open? Does it pick your microphone and your headphones?
2. **Your voice.** Talk: do the microphone's meters move, and the In and Out bars in its panel? Try **Tune my mic**, then **Play back 5 s**:
   do you hear your last five seconds back?
3. **Apps.** Play something in a browser, a game or a music player. Does it appear on the right channel by itself? Does its
   white slider change how loud it is?
4. **You and Stream.** Mute a channel on your stream (the coral button under it): is it still in your headphones? Do the same to
   your microphone while you record in OBS: is your voice gone from the recording, and still there in a Discord call? Now mute only *Voice
   chat* in the microphone's panel: does Discord stop hearing you while the recording still does? Turn on *Hear my stream* in
   Output's panel: do you hear what an audience would?
5. **A recorder.** In OBS (or any recorder, or a Discord call), choose **Sluice: Stream** or **Sluice: Mic** as the
   microphone. Is your voice there, cleaned up?
6. **OBS** (if you use it). Turn on *Tools › WebSocket Server Settings › Enable* in OBS. Does Sluice connect by itself
   (*Get ready*, top right, has a tick beside OBS)? Does *Play what my viewers would hear* play your voice and your game? While you record,
   do the sliders in the same panel move OBS's own sounds?
7. **Sizes.** Make the window small and large: the side panel goes, then the channels become rows. Is
   anything cut off or overlapping? As rows, does the cog at the top right take you to Settings, and the arrow back?
   Make it as small as it goes (300 × 440).
8. **Typing and keys.** Double-click a level's number, type 50 and press Enter: is it 50%, and is the box gone? Do M,
   B and L still work after that? Press Ctrl+K and type *mute music*: does Enter do it? Open *Fine-tune my voice* and press
   Escape: does it close? Can Tab reach every slider and button?
9. **The tray.** Close the window: does Sluice stay in the tray? Does clicking the tray icon bring it back? Does the
   On air panel open? Does the tray icon look as big as the others, can you see it well on your panel, and does it turn green
   while you talk?
10. **How the sound is.** Does the bottom line say *Everything's working*? In *Settings › Sound*, try the 21 ms delay: does the delay at the bottom change at
   once? If you hear crackles, does it say so, and does a button offer a larger delay?
11. **A Stream Deck** (if you have one): give a button the command `~/.local/bin/sluice ctl mic-mute toggle`. Does it
    mute and unmute your microphone?
12. **Quit.** Quit Sluice from the tray. Do your own speakers and microphone work normally again?

## 3. Send a report

In Sluice: **Settings › Help › Report a problem** (or `sluice --report` in a terminal). It makes one text file.

- It leaves out your user name, computer name, home folder and serial numbers, and it **never** contains OBS's password.
  It still has device names, app names and the names of OBS's sources: look it over before you send it.
- Send it as a [GitHub issue](https://github.com/Matt-B-007/Sluice/issues) with your notes from step 2, or in a
  **private** ticket on the [Discord server](https://discord.gg/awDvJ5Vj2S) (please not in the public channels).

Say which desktop you use, and whether it was Wayland or X11 (the report says too, but it helps).

## 4. Removing it

- In Sluice, *Settings › Backup and reset › Uninstall*, or run the same command with `--uninstall`.

Thank you.
