# The Sluice guide

The [README](../README.md) has what Sluice is, how to install it and the first run. This is the rest.

- [Microphones](#microphones)
- [What the devices are called](#what-the-devices-are-called)
- [Setting up your apps](#setting-up-your-apps)
- [Starting Sluice from the desktop](#starting-sluice-from-the-desktop)
- [Saving](#saving)
- [Running in the background](#running-in-the-background)
- [Testing it safely](#testing-it-safely)
- [Undoing everything](#undoing-everything)
- [Settings](#settings)
- [How it looks](#how-it-looks)
- [Crackles](#crackles)
- [OBS levels](#obs-levels)
- [Tune my mic](#tune-my-mic)
- [Version and updates](#version-and-updates)
- [Logs and bug reports](#logs-and-bug-reports)
- [Privacy](#privacy)
- [Controllers (Stream Deck)](#controllers-stream-deck)
- [Effects](#effects)
- [Recording one channel on its own](#recording-one-channel-on-its-own)
- [Sliders and meters](#sliders-and-meters)
- [VST3 plugins](#vst3-plugins)
- [How it works](#how-it-works)
- [Known limitations](#known-limitations)
- [Troubleshooting](#troubleshooting)
- [Resource use](#resource-use)

## Microphones

The Mic channel starts on **System default**, so it follows whichever microphone your system uses: plug in a headset
that becomes the default and Sluice switches to it within a couple of seconds. Your headphones do the same on *Your default
output* (0.16.0-beta.12: both really do; Sluice looked once, as it started). Choose another one in the desktop's sound menu and
Sluice uses it, and stays the default itself; unplug the one you use and Sluice goes on with the next, until yours is back.
Every connected microphone is also
listed under its ⋯ menu's *Microphones and inputs*, and a microphone plugged in while Sluice runs appears there within a couple
of seconds. A microphone is only listed if the sound system exposes it as an input: if a USB device shows up as speakers
only, `sluice --diagnose` says which sound-card profile to switch (`pactl set-card-profile ...`).

## What the devices are called

Everything Sluice makes for you to pick starts with **"Sluice:"**, so you can tell what you are picking in OBS, Discord or a
game's settings.

| Where you see it | Name | What it is |
|---|---|---|
| Your desktop's sound settings, every app | **Sluice: Desktop** | the default output while Sluice runs: every app on no other channel plays here |
| Every *microphone* list (Discord, games, browsers) | **Sluice: Mic** | the default microphone while Sluice runs: your microphone after its effects |
| The same lists, for OBS | **Sluice: Mic for OBS** | your microphone as your stream gets it, with its Stream level and mute. **The one to choose in OBS**; with *Default* chosen there, OBS is given it by itself |
| OBS *Audio Input Capture* | **Sluice: Stream** | the stream mix: what your audience hears (called Sluice: Broadcast until 0.16) |
| OBS *Audio Input Capture* | **Sluice: Game for OBS**, **Sluice: Music for OBS**, ... | just that one channel, after its effects, following its Stream level and mute |
| Nowhere (hidden) | Play to Sluice (Game), ... | where a channel's apps play in; Sluice puts each app there itself |
| Nowhere (hidden) | Sluice: everything but your mic | what OBS's Desktop Audio records when it records nothing else from Sluice (see below) |

Every app lists every recording device (Linux cannot show one to OBS and hide it from Discord), so the channels' own devices
end in "for OBS": in Discord, pick Default or **Sluice: Mic**. A channel with a microphone keeps the plain name.

*Set up your apps* (Settings › Streaming and calls) lists them, with a **Copy name** button each and who records them right now. Record **either**
Sluice: Stream **or** the channels' own devices in OBS, not both: what Stream carries would be in the recording
twice.

**Your own devices come back when Sluice quits**: the default output and microphone, PipeWire's buffer and WirePlumber's
memory are put back as they were (also after a crash, the next time Sluice starts or quits, and when you uninstall).
Renaming a channel renames its device at once, and OBS keeps it (the device underneath is the same). The node names OBS
remembers are the same as in 0.14 (`sluice_stream_mic`, `sluice_solo_game_mic`), so OBS scenes set up with 0.14 keep working.

## Setting up your apps

**Leave every app's speaker and microphone on *Default*.** Sluice is the default output and microphone while it runs, so
that is all most apps need. *Set up your apps* (Settings › Streaming and calls) starts with what needs a look, each with a button that fixes it or shows how, then has a
card per app with numbered steps in that app's own words and a checklist that ticks itself. Two things Sluice sets up by itself (both can be switched off on that page):

**A new app** that starts playing on Desktop gets a question at the top of the mixer: which channel, with Sluice's best
guess lit. Pick one and it moves there, from now on; *Leave it* (or ✕) leaves it on Desktop and it is not asked about again; *Ask later*,
or no answer within 30 seconds, asks again in ten minutes (0.16.0-beta.2: it was marked as asked when the question showed,
so one you were away for was never asked again). OBS, Sluice and the voice apps are not asked about; they are matched by
whole words, so an app such as Obsidian is asked about like any other. Nor is your desktop's own sound (0.16.0-beta.3: KDE's
kded6 and plasmashell, KWin, the desktop portals, the GNOME shell and its helpers, the notification daemons, System
Settings): it goes to a channel called System, once, if you have one, and otherwise stays on Desktop. A terminal such as
Konsole is still asked about. (0.16.0-beta.4: also a desktop service you were asked about before, while it is still on
Desktop; one you put on a channel yourself stays where you put it.) **A Steam game** (Proton's too) goes to a channel called
Game without a question (0.16.0-beta.4); a game you were asked about before keeps your answer. (0.16.0-beta.5) A game
held twice on one channel, by its Steam number and by an older name its sound also gives (*cs2* beside *Counter-Strike 2*),
keeps only the Steam one, once the game plays; Wine's and Proton's own names (*wine*, *svchost.exe*) are never taken off.
An app that played on Desktop for only a moment, or while another message showed, is still asked about for five minutes
after (0.16.0-beta.5: DaVinci Resolve played five times in four seconds and never was). (0.16.0-beta.7) While the window is
in the tray the question waits until you open it, and Wine's own programs (*svchost.exe* and the like) are never asked
about: they play for whichever Windows program started them.


- **OBS gets all your channels.** A fresh OBS records *Desktop Audio* and *Mic/Aux*. Desktop is Sluice: Desktop, which only
  has the apps on no channel, so on its own the stream would miss your browser, games, chat and music. When OBS records
  Sluice: Desktop and nothing else of Sluice's, Sluice points that recording at a hidden device with every channel except
  your microphone (a second microphone or a capture card on a channel of its own is in it, since 0.16.0-beta.12), at your Stream levels; with Mic/Aux on Sluice: Mic the stream has everything, once. If you add a
  channel's own device or Sluice: Stream in OBS, Desktop Audio goes back to Sluice: Desktop (you are setting up your
  own sources).
- **Voice chats use my Sluice mic.** Discord, Zoom, Teams, Slack, Mumble, TeamSpeak, Steam and browser calls set to your
  microphone *by name* would skip your effects and Sluice's mute; Sluice switches them to Sluice: Mic and says so, with
  **Undo** (Sluice then gives the app back its own choice and leaves it alone). OBS and recording software are never
  switched.

Both work like moving an app's sound: a target in PipeWire's metadata, taken back when Sluice quits.

**OBS with a source per channel** (to set each level in OBS, or record separate tracks): set Desktop Audio and Mic/Auxiliary
Audio to *Disabled*, then add an *Audio Input Capture* per channel (Sluice: Mic for OBS, Sluice: Game for OBS, ...). Don't add
Sluice: Stream as well (that would be twice) or *Sluice: OBS*, the channel OBS's own monitoring plays into: OBS would hear
itself, and Sluice warns about both (at the bottom of the window and in *Set up your apps*).

**Connecting Sluice to OBS.** OBS has a remote control built in (OBS 28 and newer). In OBS, open *Tools › WebSocket Server
Settings* and turn on **Enable WebSocket server**; leave authentication on. Sluice reads the port and the password from
OBS's own settings and connects by itself whenever OBS is open (it never saves the password). Connected, the panel at the
top right (**Get ready**, or how long you have been live) lists every sound source inside OBS with its fader (the level on your stream), Mute, its level right now and "I
hear it" (OBS's Monitor and Output), and says whether OBS is streaming or recording. A media or browser source you add in
OBS is set to Monitor and Output by itself, once. **Set up your apps › OBS** shows the state of the connection
and which Sluice devices OBS records.

**Hearing OBS's music and sounds.** Music or sounds you add as a source in OBS (a start page, alerts, a video) go to your
stream inside OBS; you hear them only if OBS also plays them. In OBS: *Edit › Advanced Audio Properties*, set the source's
Audio Monitoring to **Monitor and Output**, and leave *File › Settings › Audio › Advanced › Monitoring Device* on Default.
On the OBS card in *Set up your apps*, **Give OBS a channel** puts that sound on a channel named OBS, off your Stream (OBS
has it already; on the Stream your stream could get it twice). Its You slider sets how loud you hear it. If the channel
OBS plays into is on the Stream, the card says so, with a button that takes it off.

## Starting Sluice from the desktop

`install.sh` adds Sluice to the applications menu (since 0.12.0; `--no-desktop` skips it). To add it later, or repair
it, run `sluice --install-desktop`. It writes a launcher and an icon into your own folders
(`~/.local/share/applications` and `~/.local/share/icons`), and nothing needs root. Then search for **Sluice** in your
launcher. Uninstalling Sluice takes both away again.

**If clicking it does nothing:** the menu entry has no terminal, so any error would vanish. Sluice's launcher keeps
them in `~/.local/state/sluice/launcher.log`; read the last lines (`tail -20 ~/.local/state/sluice/launcher.log`). The most
common causes are a Sluice already running (look for the window on another workspace, or run `sluice --cleanup`) and a
launcher left from an older version or a deleted folder: run `sluice --diagnose`, which checks the launcher, then
`sluice --install-desktop` again.

## Saving

Your layout (channels, levels, effects, devices) saves itself a few seconds after every change, and again when you
quit, so a crash or a power cut loses almost nothing. *Settings › Backup and reset* has **Settings file**: *Save a copy*
(to keep, or to move to another computer) and *Open* one you kept; and, **Earlier settings** and **Start over**.

**Earlier versions.** Before a save replaces the settings file, Sluice keeps the old one in
`~/.config/sluice/backups/`, at most one new version every 15 minutes and only if something actually changed. It keeps
the **last 5** and deletes older ones by itself; the copy made just before 0.15 first saved your settings is kept as well,
marked *before 0.15*. *Settings › Backup and reset › Earlier settings* lists them by time; **Restore** uses
the one you chose (your current ones are kept as a copy). Exporting never makes backups.

## Running in the background

*Settings › Startup and display* holds these choices in one place.

**Start Sluice when I log in:** No, With its window, or In the tray (`sluice --autostart window|minimized|off` does
the same).

**When I close the window:** **Keep it in the tray** (the mixer keeps working and the tray icon brings the window back) or
**Quit** (how a new Sluice starts: the virtual devices are removed and your own devices
are the defaults again). Starting Sluice a second time also brings the window back, and Ctrl+Q always quits. If your
desktop has no system tray (some GNOME setups need an extension for it), closing quits, so the window can never get lost.

Minimizing the window keeps it in the taskbar, as in any app (0.15.0-beta.29: the choice to hide it in the tray went;
closing the window does that).

**The tray icon** is Sluice's logo, the S of meter blocks (white on a dark panel, dark on a light one). A click shows or hides
the window, a middle-click mutes or unmutes your microphone, and a right-click has *Show Sluice*, *Mute me everywhere*, *Get
ready* (*On air* while you are live) and *Quit Sluice*. While you talk its upper half is green (your microphone after its voice settings, held for a moment
after each sound so it does not flicker). While you are muted everywhere the whole S is coral with a line through it. It is
faded while no sound goes through Sluice, and a dot shows crackles (yellow) or a problem (red). An update shows at the top of
the window, not on the icon. While the window is hidden, the tray also says when you talk with your microphone muted
(for everyone, or while you stream or record, for your viewers only).

**A microphone that sends nothing at all** (0.16.0-beta.4): when your mic is on but sends pure silence for 10 seconds
(below -120 dB; a real microphone always hisses a little, even in a quiet room), Sluice says so in the
window, or from the tray while it is hidden: it is unplugged, muted on the device itself (the Elgato Wave's own mute
does this), or the wrong input is chosen. It says it once, and again only after sound came back; the line at the
bottom says it for as long as it is so.

**Get ready** (0.16.0-beta.18) opens from the top right of the window and with Ctrl+Shift+O. Before you go live it goes through your
microphone (whether Sluice has heard you, and how loud), OBS (whether it gets your microphone once, and your channels) and your
headphones, with what is wrong first and a button for each. **Play what my viewers would hear** records five seconds of your stream
and plays them in your headphones only; the recording never leaves your computer and is deleted after it. What OBS itself adds or mutes
is not in it. *Sound in OBS, and my mutes* opens every sound source in OBS. Once you stream or record, the same panel is **On air**: your
mutes and OBS's sources first, and above them only what is wrong. From anywhere, even inside a game, give a key to the commands `sluice --on-air` and `sluice --mute-mic`
(on KDE they are Meta+Shift+O and Meta+Shift+M; change them in *System Settings › Keyboard › Shortcuts*).

**When I log in:** do not start automatically, start with the window open, or start **minimized**, to the tray if *Keep running
in the tray* is chosen and to the taskbar otherwise (the menu label says which). The same from a terminal:
`sluice --autostart off|window|minimized`, and `sluice --minimized` starts minimized once. At login Sluice waits up to
30 seconds for PipeWire, so it does not stop at *Before Sluice can start* because the sound system was a moment late. Starting
Sluice again while it is already running (from the menu, or at login) simply brings the open window to the front.
The choice is a file in `~/.config/autostart/`, which any desktop's start-up settings can also show and remove.

## Testing it safely

Sluice does not edit your PipeWire or WirePlumber configuration files. While it runs it makes **Sluice: Desktop** and
**Sluice: Mic** the default output and microphone, sets PipeWire's buffer to your choice and switches off WirePlumber's memory
of where each app played; all three are put back when it quits (and after a crash, the next time it starts or quits).
Its only files are its settings (`~/.config/sluice/config.json` and the backups beside it, plus `presets.json` and a
small `last_version` note there), its logs, `~/.local/state/sluice/pipewire-defaults.json` (what to
put back), a lock file, and, only if you ask for them, the applications-menu launcher and the start-at-login entry. Its
devices belong to its connection to PipeWire, so they go when Sluice stops, even if it crashes.

A careful first run:

1. `sluice --demo` first: it touches no audio at all, and changes nothing of your real Sluice: it cannot uninstall it, go
   back to an older version, download an update, change *Start Sluice when I log in* or save a preset of your own
   (0.16.0-beta.2: some of those did). A bug report made from the demo says so at the top of its window section.
2. Turn your system volume down (about 30%) and use headphones, not speakers, so a mistake cannot become
   loud feedback. Note your defaults if you like: `pactl get-default-sink` and `pactl get-default-source`.
3. Start `sluice` and change nothing. Your audio should sound as before, now through Sluice: Desktop.
4. Put **one** app on a channel. Confirm it moves, then remove it (*Add an app* in its panel, *Remove*) and confirm it goes back to
   Desktop.
5. Only then try the microphone and OBS.

To watch what it is doing while you test: `tail -f ~/.local/state/sluice/sluice.log`.

## Undoing everything

- **Close Sluice** (the window, or Ctrl+C in its terminal). Its devices go with it, and your default devices, PipeWire's
  buffer and WirePlumber's memory are put back.
- **After a crash**, `sluice --cleanup` puts those back at once (the next start or quit does it too), and removes devices
  left behind by 0.14 and by the old name (pwmix).
- **Audio still odd?** `systemctl --user restart pipewire pipewire-pulse wireplumber` resets PipeWire's running
  state (all audio is interrupted for a moment; none of your files are touched).
- **Uninstall:** **Settings › Backup and reset › Uninstall** or `./uninstall.sh` (see [Uninstalling](../README.md#uninstalling)). It removes everything Sluice put on your computer and tells you when nothing is left.

## Settings

The top of the window has the search, **Mixer** and **Settings** (Ctrl+,), and at the right **Get ready** (yellow when something
needs fixing), or how long you have been live or recording; an update button appears beside it when there is one. Everything works from the keyboard (Tab to move,
Enter or Space to use, Escape to close).

**Search (Ctrl+K)** finds three things as you type: something to do (*mute music on stream*, *hear my stream*, *play back*), a
channel, or a setting. Up and Down choose, Enter does it. A setting that is a switch is switched right there.

| Section | What is in it |
|---|---|
| **Sound** | How the sound is (the delay, the quality, crackles) with **Check my setup**, your microphone and headphones, the **Delay** and *Lower music while I talk* |
| **Streaming and calls** | OBS, whether it gets all your channels, whether voice chats use your Sluice mic, *Show a small bar over my game*, *Tell me if I talk while muted*, and **Set up your apps** |
| **Startup and display** | Starting at log-in, what closing the window does, text size, reduce motion |
| **Updates** | Check now (or *Download*, when there is one), when to look for updates, Stable or Beta, and going back a version |
| **Backup and reset** | Saving a copy of your settings and opening one, earlier settings, the folders, *Start over*, *Remove Sluice* |
| **Help** | Report a problem, *Heard a glitch?*, the Discord, the keyboard shortcuts, what's new, setting Sluice up again, about |

**Lower music while I talk** (off unless you turn it on) turns the Music channel, and any channel with "music" in
its name, down by 12 dB (0.16.0-beta.18: any other channel has *Lower while I talk* in its own panel, off until you turn it on) while your microphone hears you, and back up 0.8 seconds after the last word. It goes by your voice
after its effects, louder than -40 dB, so a closed gate lowers nothing. It lowers music in You, in Stream, in *Sluice: Music*
and in OBS's Desktop Audio (the last two since 0.16.0-beta.7), so your viewers hear it whichever of them OBS records.

**Show a small bar over my game** (0.16.0-beta.18: Never, While live or Always; Never unless you choose) puts a small bar at the top of
your screen, above everything, a full-screen game too: how long you have been live, your microphone (green while you are heard, coral
while you are muted), and Game and Music as your viewers get them. When something is wrong it grows, with the one button that puts it right:
you talk while they can't hear you, no sound goes through, or one of the things to fix. Drag it where you like; click it to open Sluice. Your
viewers see it only when OBS captures your whole screen, not when it captures the game. On Wayland it needs KDE Plasma. If a game
runs less smoothly with it, switch it off: a game that has the screen to itself can be a little faster.

**Start over** also forgets which apps were asked about or placed (0.16.0-beta.7), so they are asked about, or go to
Game and System by themselves, again.

Settings save as you change them. Coral is used only for what cannot be undone (Reset, Uninstall).

**Keys**, anywhere in the window: search (Ctrl+K), mute me everywhere (Ctrl+M), hear my stream (Ctrl+H), Get ready or On air
(Ctrl+Shift+O), I heard a glitch (Ctrl+Shift+G), Settings (Ctrl+,), full screen (F11), the shortcuts (F1), quit (Ctrl+Q). On
the mixer, for the chosen channel: **M** mutes it for you, **B** (or Shift+M) mutes it on your stream, **L** moves the two
together or apart. They do nothing while you type or while a dialog is open.

## How it looks

One dark look (0.16.0-beta.10). Colour means one thing each: white is **You** (what you hear) and whatever is chosen, coral is
**Stream** (what OBS gets), solid coral that your viewers do not hear you or anything at all, green is all well, yellow is something to look at. Only the meters
move.

- **Text size** (*Settings › Startup and display*): Normal, Large or Larger.
- **Reduce motion** (the same place): the meters move 15 times a second instead of 30 (the least processor time).

**The window adapts to its size.** From 1000 pixels wide: the channels as strips, the microphone first and **Output** last,
and beside them the panel of the one you chose. From 700: the strips alone; Enter, or *Open* at the bottom, opens the panel
over them, and Escape closes it. Narrower: a row for each channel with its two sliders lying down; click its name for the
panel, and the cog at the top right for Settings. The window can be as small as 300 × 440. When there are more channels than
fit, those in the middle scroll sideways, and your microphone and Output stay where they are.

**The line at the bottom** (0.16.0-beta.18) says what your viewers hear right now: *you, Game and Music*. It counts only what OBS really
gets, in the scene that is live, and is muted nowhere, here or in OBS; a channel is named while something plays on it, and for a few seconds
more. When something is wrong, that takes its place, with *Fix it*. Without OBS it says how the sound is. **Mute me** at its right is Mute me
everywhere (Ctrl+M).

**A channel's panel** has its levels in dB, its apps, and its effects in plain words, each with a switch: *Even out*, *Cut low rumble*, any
other effect it has, and *Lower while I talk*. **More effects** opens Fine-tune, with all of them and their settings.

The strips share the whole width (0.16.0-beta.17). The bigger the window, the thicker the sliders and the wider the mutes, and from about
1720 × 860 (with eight strips) the names are bigger and each channel lists its apps, up to three lines. In a window of 2200 × 1200 or more
Sluice asks once whether you would like larger text.

Earlier looks: the skins and layouts of 0.13, Console, Clean and Glass of 0.14 and 0.15, and the circles of 0.16.0-beta.1 to
beta.9.

## The line at the bottom

It says **Everything's working** only when it is (0.16.0-beta.16). Otherwise it says what is wrong, or *2 things to fix*, until that is
right again. Click it for the list, with a button for each: no microphone chosen, a microphone that sends nothing, OBS with the wrong
copy of your microphone or without its password, something recorded twice, a voice chat that hears your microphone directly, or a
game that OBS does not record (*Leave it* if you mean it so).

What your viewers would notice is also said by the desktop when Sluice's window is hidden or behind another one: OBS with
the wrong copy of your microphone, something recorded twice, a game OBS does not record, and talking while muted.

## Crackles

The line at the bottom of the window also says **A few crackles**, **Many crackles** or that no sound is
running; a click on it opens *Settings › Sound*, which has the rest: how many crackles in the last minute, the **delay**, the
**quality** (the sample rate) and, when there were any, a strip of the last ten minutes. A crackle (a dropout, an "xrun") is a
moment the audio was late once, which sounds like a click or a gap; any program can cause one, not only Sluice.

**Delay** sets PipeWire's buffer while Sluice runs, for every program: **Auto** (PipeWire decides, the
starting choice), or 5, 11, 21 or 43 ms (256 to 2048 frames; 11 ms is the usual). A larger one is lighter on the computer and
stops crackles, with a little more delay; it changes at once, and yours goes back when Sluice quits. After crackles, a button
offers the next size up (**Use 21 ms**). To see who is responsible, run `pw-top` in a terminal while it happens. *I heard a
glitch* (Ctrl+Shift+G) puts a mark in the log, and the bug report includes the crackles, the buffer and a `pw-top` snapshot.

## OBS levels

Leave the OBS faders for Sluice's devices at 0 dB and do the mixing in Sluice. Changing a fader in OBS lowers what is recorded without
lowering what you hear, and it is easy to forget it is there.

## Tune my mic

**Tune my mic**, in your microphone's panel (and in first run's second step), listens in up to three steps, one after
another: your room's noise (stay quiet: it sets the gate, and noise removal starts from that noise), your room's echo (clap
once: it sets *Room echo*) and your voice (talk normally for a few seconds: it tells you whether to raise or lower the
microphone, keeping peaks under -3 dB, and can make the change with *Input level*). A step whose part is not on is left
out; each can be used or skipped. Afterwards a line says what it changed, with **Undo** (0.16.0-beta.1), which puts every
value back as it was.

## Version and updates

The version is in **Settings › Updates** and **Settings › Help › About**. Please include it
in bug reports. **Settings › Updates › Check now** runs when you click it: it asks GitHub for the newest release
on your channel and tells you whether yours is current. If a newer one exists it shows **what that version
changes** (its release notes) with an **Update now** button and a button to open the download page. Nothing is sent
except that request. For a different release feed, set `SLUICE_UPDATE_URL`.

**Update now** downloads the release zip, its checksums and their signature from github.com over https, and stops unless
the signature is good (minisign, against both of Sluice's public keys) and the zip matches its checksum. It
unpacks it into a `.update` folder inside the Sluice folder, starts the new code once to see that it loads, and then
asks you to restart. *Later* installs it the next time you close Sluice; Sluice never swaps its own files while it runs.
The old files are kept in `.previous`, and **Settings › Updates › Go back to …** (or `sluice --rollback`) restores
them. Your settings are not touched. The checksum catches a damaged or cut-off download, and the signature a release
that was changed after it was signed. A copy that is a git checkout (update it with `git pull`) or sits in a folder Sluice
cannot write to is never changed by the updater, and versions before 0.9.1 cannot update themselves: install 0.9.1 from the
zip once.

**Stable or Beta** (since 0.12.2): *Settings › Updates › Channel* chooses what Sluice looks for. **Stable** (the
default) gets only tested releases. **Beta** also gets test versions (pre-releases such as `0.13.0-beta.1`) before they are
released. Switching from Beta back to Stable while running a test version asks whether to **go to the latest stable now**
(an older version number, but tested) or **stay until stable is newer**, when the normal update simply carries on.

**Settings › Updates › Updates** is one choice: **When I check**, **Tell me** (Sluice asks GitHub a moment after it starts, and once a day while it runs, and an update button appears in the top
bar) or **By themselves** (also downloads and checks it in the background; it is installed when you close
Sluice, never while you are in a call or a game).

**After an update**, Sluice shows what is new in the version you now have, once (a brand-new install is not shown it, and
a start minimized at login waits until you open the window). **Settings › Help › What's new** shows it again, with *All changes* for the full list. The
notes come from `CHANGELOG.md`, which is also what the GitHub release page shows.

When you remove an app from a channel it plays on **Desktop** again, with every app on no other channel, so you will still
hear it. To silence an app in the mix instead, keep it on its channel and mute the channel.

## Logs and bug reports

| File | Contents |
|---|---|
| `~/.local/state/sluice/sluice.log` | startup, devices found, connections made, apps moved, warnings and errors. Rotates at 512 KB and keeps 3 old copies. |

Normal runs log the important events. `sluice --debug` also logs every connection and command, and prints them in
the terminal: use it when something does not connect. Nothing is ever logged from the audio thread.

**To report a bug:** use **Settings › Help › Report a problem** in the window, or run `sluice --report`. The report has:
Sluice's version, how much memory (now and at most) and processor time the window uses and how long it has run; whether
the session before ended cleanly; your system, your processor and memory, how Sluice was installed, and any setting that
changes how Qt draws; PipeWire and WirePlumber; your sound devices and their formats; Sluice's
audio (running, dropouts, its load); the warnings showing now; your settings, with each channel's levels and mutes (and the
difference *Move together* keeps), your microphone's mute for voice chats, its devices and apps by name (a Steam game's number with its name), each effect's values and, for a
channel with effects, its voice in the panel's words: the style (or your own) it is on, or the one it started from
and what moved since, in Fine-tune's words ("Natural, changed: even out, limit"; a voice exactly on a style or preset
says only its name); your own presets by name; the window's
settings (text size, reduce motion, first run, the talking-while-muted warning, the new apps asked about, and apart from
them those Sluice placed by itself, with why: a desktop service, a Steam game; 0.16.0-beta.5); the mixes, You and
Stream, and where they go; every app playing, where Sluice asked it to go and where it really plays; how soon after appearing
the last apps were moved to their channels (0.16.0-beta.5: the last 30, one line for each app with how many times and how
soon, and how a Steam game was known: by its own program or the one that started it; 0.16.0-beta.7: for another Windows
program, the Wine folder it runs in and what started it); OBS, in words; Sluice's devices and links; **the window** (0.16.0-beta.2): its
size and layout, what it showed and which channel was chosen, how many channels show without scrolling, your microphone's
four mutes, whether the icons loaded (0.16.0-beta.10), whether the silent-microphone warning was said, the setup check, the new apps
being asked about or put off this session, the tray icon, Hear my stream, how the last *Play back 5 s* went, each channel's level as the report was made (0.16.0-beta.6:
You and Stream in dB, and whether its meter is empty; and, 0.16.0-beta.7, what comes in from the microphone before its
effects), and whether
this is the demo; **the window's problems**, the last 20 errors and warnings its QML wrote (*none* when there were none);
how the window draws (the graphics system, which graphics card draws and its driver, the screen's scale, the window's size,
your graphics cards and their drivers); and the end of the log. A part with nothing in it says *none*. Your home folder,
user name and computer name are taken out, but it contains device names and app names, so look it over before sharing.
Please also say what you did, what you expected, and what happened (silence, crackling, the wrong output...).
**Settings › Backup and reset › Folders › Logs** opens the folder.

Reports are named with the Sluice version, date and time (for example `sluice-report-0.9.7-2026-11-14-1002.txt`), so
several of them are easy to tell apart. Each save writes one file, and the newest ten are kept in the folder.

## Privacy

Sluice runs on your computer and sends nothing anywhere by itself.

**Never collected or sent:** your audio, your settings, your logs, your bug reports, the names of your devices, apps,
channels or games, usage statistics, crash reports, or any identifier for you or your computer. There is no telemetry and
no account.

**The only time Sluice uses the internet** is for updates: when you press *Check for updates*, or if you turn on automatic
updates (off by default), it reads the list of releases from GitHub and, if you choose to update, downloads the new version
from GitHub and checks its checksum. GitHub sees the request, as it does for any page you open.

**Bug reports stay on your computer** until you send one yourself. Before saving, Sluice replaces your home folder with `~`,
and your user name, computer name, network addresses, Bluetooth and network hardware addresses, USB serial numbers, Steam
account number and any token or password with `<user>`, `<host>`, `<ip>`, `<mac>`, `<serial>`, `<steamid>` and `<secret>`.
Device names, app names and plugin paths stay in, so look a report over before sharing it.

**Where Sluice keeps things:** settings in `~/.config/sluice/` (`config.json`; its `"version"` number is the settings
format version, upgraded on load, with rolling backups and every write made to a temporary file first), logs and crash notes
in `~/.local/state/sluice/`, and the installed program in `~/.local/share/sluice/program/` (the House Standard allows
`~/.local/share/<app>`). Outside those, Sluice writes only the applications-menu entry and the `sluice` command in
`~/.local/bin/`, the start-at-login entry if you ask for it, and bug reports where you save them.

## Controllers (Stream Deck)

Everything on the mixer can be driven from outside while Sluice is running.

**Any button or script: `sluice ctl`.** Give each Stream Deck button a command to run. Use the full path to the
program (`~/.local/share/sluice/program/bin/sluice`, or `~/.local/bin/sluice`), because a Stream Deck app may not
search your `PATH`:

```bash
~/.local/bin/sluice ctl mute mic                                  # mute Mic for you and your stream; again: unmute both
~/.local/bin/sluice ctl mute music --mix you                      # toggle Music in what you hear only
~/.local/bin/sluice ctl level music --mix you --step=-2           # 2 dB quieter (use --step=2 for louder)
~/.local/bin/sluice ctl level game --set -10                      # set to exactly -10 dB
~/.local/bin/sluice ctl master broadcast --step=-3                # the Stream master (the command still says broadcast)
~/.local/bin/sluice ctl master-mute broadcast on                  # on, off or toggle
~/.local/bin/sluice ctl assign firefox music                      # send an app to a channel ('none' releases it)
~/.local/bin/sluice ctl mic-mute toggle                           # mute every microphone, Sluice: Mic included (on, off, toggle)
~/.local/bin/sluice ctl chat-mute toggle                          # mute yourself in voice chats only (0.16.0-beta.10; your stream still hears you)
~/.local/bin/sluice ctl meters                                     # the live levels, 0 to 1, once
~/.local/bin/sluice ctl watch                                      # the live levels 10 times a second until Ctrl+C
~/.local/bin/sluice ctl hear-broadcast                            # check the audience mix in your own output (on, off, toggle)
~/.local/bin/sluice ctl status                                    # print every level and mute
```

Channels are named by their id or label (`mic`, `Music`), mixes by `you` (or `listen`) and `stream` (or `broadcast`). Most Linux Stream Deck
programs (for example *streamdeck-ui*) can run a shell command per button: check how yours does it. Whether a
dial or touch strip on newer models can repeat a command depends on that program, not on sluice. The command exits
with 0 on success, 1 if Sluice refused it (the reason is printed), and 2 if Sluice is not running. It talks to a private
socket in `$XDG_RUNTIME_DIR` that only your user can open, and it needs no extra packages.

**MIDI controllers** were supported until 0.15.0-beta.28. They went in 0.15.0-beta.29, to keep Sluice simple; they may
come back later in a better way. A `controls.json` an older Sluice saved is left alone. To drive Sluice from a MIDI
device now, map its controls to `sluice ctl` commands in a MIDI-to-command program.

## Effects

**Where my voice goes**, in your microphone's panel (0.16.0-beta.10; *Who hears me* until beta.12), has three mutes, each on its own:

- **My headphones**: your own voice in your headphones, live. Muted unless you turn it on (a new install starts so), and it stays as you
  leave it. You hear yourself a little late, as the sound goes through Sluice first; the first time, Sluice says so.
- **My stream**: what your viewers hear of you, in OBS too. Its level is the coral slider.
- **Voice chat**: what Discord, Zoom and games hear (*Sluice: Mic*). Muted, your stream still hears you.

**Mute me everywhere** (Ctrl+M) is all three at once; until you press it again the three cannot be changed, and unmuting puts
them back as they were.

**My voice**, under it: **In** (your microphone as it arrives, with the gate's threshold marked) and **Out** (after the voice
settings), a **style**, **Noise removal** (Off, Low or High: the room choices Quiet, Normal and Noisy, the two reducers),
**Tone** (warmer or brighter: the EQ's low and high bands tilt against each other from where the style left them;
double-click puts it back) and **Steady level** (the Compressor on or off). Under each, in coral, what it is doing right now.
**Play back 5 s** records five seconds of your microphone after its effects, then plays them on your headphones; with the
microphone muted, or if it fails, it says why.

The style list says where your voice is: a style or your own, or *Natural, changed* once a value has moved since it was
chosen.

**Fine-tune my voice** (from the panel; called Voice › Advanced until 0.16.0-beta.9) has every value, in the mixer's place with
the panel still beside it. Each part has a switch and a slider (double-click its number to type it); the tone is a curve of
three points you drag. A coral dot marks every part that moved since the style and room were chosen; each group's **Reset**
puts its parts back, and **Back to Natural** (or your own style's name) puts all of it back. The mouse wheel moves a slider
once you have clicked it or reached it with Tab; otherwise it scrolls. The **ear** lets you hear one part alone; the line at
the bottom says so while it is on, and a click there stops it. **Hold to compare** turns the whole chain off while you hold
it. The limit (*Never louder than*) can be moved but not switched off. **My own styles** (your voice only) keeps everything under a name, in the
style list; a name already used asks before it replaces that one. Escape goes back to the mixer. Another channel's effects
open from its panel or its ⋯ menu, in the same place. The parts, in the order they run:

1. **Gain**: trim the level going in.
2. **High-pass** (80 Hz): removes rumble, desk thumps and breath noise below the voice, 12 dB per octave, because a gentler
   filter falls too slowly to touch the 50-100 Hz hum of an air conditioner, a fan or traffic. With the Rust engine (0.11.0 or
   later) it is a Butterworth filter, 3 dB down at the cutoff and flat above it; without, two simpler filters in a row (6 dB down
   at the cutoff).
3. **Echo Reducer** (off in a new install; with the Normal room, room echo time 0.6 s, reduction up to 9 dB): lowers the tail of the room's echo, the part that
   keeps going after a word ends, while you talk. It judges how fast your room's echo fades from the setting *Room echo
   time* (about 0.3 s for a carpeted room, 0.6 to 1 s for bare walls); set it to your room. It cannot remove the echo
   that arrives in the first moments of a word. *Tune my mic*'s echo step: clap once, sharply, close
   to the microphone, and stay quiet for 4 seconds; Sluice reads how fast the clap's echo dies away and offers a value.
   On simulated rooms it was within about 15% of the true value in a quiet room (usually within 5%); in a loud room it
   says the clap was not clear instead of guessing (the clap has to stand at least 35 dB above the room's noise).
4. **Noise Reducer** (off in a new install; with the Normal room, up to 12 dB): follows the steady part of the room's noise (fan, air conditioner, road hiss) and turns
   it down, also while you talk. It learns the noise from the quietest moments of the last second or two, so it
   needs a few seconds after it starts. It cannot tell a TV or other people talking from you. Its **Kind** can be set to
   **AI** (new in 0.15.0-beta.13): a small neural network (RNNoise) that also follows noise that changes, such as a
   keyboard, a dog or a fan speeding up. AI adds 10 ms of delay and works at 48 kHz; at another rate Sluice uses Standard
   and says so. On pure hiss with nothing else, Standard can do better: try both.
5. **Noise Gate** (threshold -40 dB, depth 24 dB, attack 2 ms, hold 120 ms, release 150 ms): quiets the room between
   words. It listens to both channels together, opens at the threshold and closes only 4 dB below it (so a voice hovering
   near the threshold does not make it flutter), stays open for the hold time after you stop (so word endings are not
   cut), then turns the room down by the depth.
6. **3-Band EQ** (Natural's: -1 dB at 120 Hz, -2 dB at 250 Hz, +2 dB at 4 kHz): a small cut around 250 Hz (the "boom"
   an echoing room adds), a slight cut low down and a little clarity from 4 kHz up.
7. **De-esser** (*Soften S sounds*; new in 0.15.0-beta.13; up to 6 dB; not in the starting chain, switch it on in Fine-tune): tames harsh "s" and
   "sh" sounds. When the top of your voice (above 5 kHz) jumps out over the rest, only that top is turned down, for as long
   as the sound lasts; vowels pass untouched.
8. **Compressor** (Natural's: 2.5:1 from -28 dB, attack 15 ms, release 120 ms): takes a few dB off the loud
   parts so you stay even; 3 dB of makeup gain brings the level back up. Left and right are turned down together, so a
   sound stays where it was between them.
9. **Limiter** (ceiling -2 dB): catches the occasional shout. Nothing gets past the ceiling, and it adds no gain of its
   own. Each mix's own limiter sits at -1 dB, so a voice that was limited here is not limited a second time.

The gate, the compressor and the limiter run in Sluice's audio engine (Rust), as every effect does.

**A new install starts on Natural and the Quiet room** (0.16.0-beta.3): noise removal and room echo are off, so nothing
is taken from your voice until your room needs it. Your microphone's panel says so until
you choose Noise removal or run *Tune my mic*, which turns both on when it hears a noisy room or an echo, and says so (with Undo).
The values for a noisy, echoing room (an air conditioner or fan, a TV, road noise, bare walls) were compared against the older defaults on a simulated room (with a tuning tool of the Python versions): the
old gate, at -45 dB, never closed in a room that noisy, while the new one quiets the noise between words
by about 15 dB in a typical room and more with a quiet mic (but hardly at all in a very noisy room or with a hot mic: see *Tune my mic* below). Two honest limits:

- **Software cannot fully remove noise or echo that happens while you are talking.** The gate quiets the room
  *between* words. The Echo Reducer and Noise Reducer work while you talk, but only modestly: on simulated noisy,
  echoing rooms the pair made the voice cleaner by about 0.5 to 3.5 dB (measured with computer-made speech by a tool of the
  Python versions, so judge by ear as well), most for a fan, air conditioner or road noise and least for a TV, which
  is speech like you. Together they add 16 ms of delay and use about 3% of one CPU core while sound is going
  through. If your voice sounds thin or watery, lower their *Reduction*. Moving the mic closer to your mouth is still
  the best fix there is, and it works better than any setting.
- **The gate threshold is the one setting that depends on your microphone.** How loud your room looks to the gate
  depends on your mic's gain, so no fixed number suits everybody. That is what **Tune my mic** is for (below). By hand:
  if the room still comes through between words, raise the threshold (for example -26 dB); if the start or end of your
  words is cut off, lower it (for example -36 dB).

Everything else came from common voice-chain and OBS microphone guides; where they differ (for example whether the
gate comes before or after the compressor), Sluice gates first so the compressor does not lift the room noise before
the gate sees it. In the simulated rooms a gentle compressor (2:1, no makeup) left the voice about 2 dB closer to the
noise than one with makeup, and a harder one (4:1) made no difference; the EQ was set by ear for how a
voice sounds in an echoing room, not measured. Every value can be changed, and every effect can be bypassed or removed.
A new install puts this chain on the Mic channel (Natural's values above, the reducers off). Settings
you already have are kept when you update.

**The styles and rooms.** A *style* is about how you want to sound and sets the High-pass, EQ, Compressor and Limiter:
**Natural** (the starting choice: sounds like you, only tidier), **Broadcast** (warm, full and even), **Game chat** (clear and
punchy, so teammates hear every word over the game) and **Recording** (close to the raw microphone, with room left to edit
later). A *room* (Noise removal) is about the space around you and sets only the two reducers: **Quiet** (Off: both off, no
extra delay), **Normal** (Low: the values in 3 and 4 above), **Noisy** (High: echo time 0.8 s, 12 dB and 18 dB); **Very noisy** (1.0 s,
15 dB and 22 dB, with some risk of a thin voice) shows as High too. Neither sets the gate threshold or the input level,
because those depend on your microphone. Once you move a value the style reads *changed*. Choosing a style adds any of
its parts the channel does not have yet, in the usual order. The styles were tuned by ear and by listening tests on real
speech, not measured, so judge them by ear. Your own styles are kept in `presets.json` beside your settings file and also
keep the gate threshold and input level. The two reducers are processed together in one pass when they are next to each other (they are), which gives the
16 ms of delay.

**Tune my mic: the room.** (When you accept the result, the Noise Reducer on the same channel also starts from the noise it heard.) Press **Tune my mic** in your microphone's panel. Leave your usual
background noise on (the fan, the air conditioner, the TV), stay quiet for 5 seconds, and Sluice listens to the
microphone, looks at how loud the room's noise gets, and offers a threshold just above it (4 dB over the loud end of the
noise). In the six simulated rooms (measured with a tool of the Python versions) the threshold it set cut steady noise by
17 to 18 dB in five of them, 12 dB in the one so loud that a gate can only do part of the job, and never touched quiet
speech. You choose whether to use it, and Undo afterwards puts the old value back. It tells you plainly when:

- **you talked, coughed or a door banged** during the measurement (the result would be too high and could cut your
  voice, so it asks you to try again);
- **it heard nothing at all** (the microphone is muted, or not the one selected), or the recording was too short to judge;
- **the room is loud**, with noise close to the level of your speech: it sets the highest safe threshold, says that a
  gate can only quiet part of that noise, and suggests moving the microphone closer to your mouth or turning its gain down;
- **the room is very quiet**: it sets a low threshold and says the gate will hardly need to work.

When the room has noise and noise removal is off, using the result also turns on noise removal and room echo (the Normal
room, Noise removal: Low) and says so; in a very quiet room it says noise removal stays off. The echo step does the same for room
echo when it measures an echo time of 0.4 s or more (0.16.0-beta.3). What it measured and set is the new starting point,
so it is not marked *changed*; Undo puts everything back, the room included, and where your voice started from
(0.16.0-beta.4).

It only listens to this channel's microphone, only while it measures, and keeps nothing: the recording is thrown
away as soon as the number is worked out. It measures the signal as it reaches the gate: it passes the recording through the built-in effects ahead of the gate
that are switched on (normally Gain and High-pass), and it listens before the Echo Reducer and Noise Reducer, because they adapt during the first seconds, so the threshold is set above the raw noise and stays on the safe side.
Repeat it whenever the room or your microphone gain changes.

**Typing values and resetting.** In Fine-tune, double-click a value, type a number and press Enter; **Reset** and **Back to**
the style put the values back as they were when it was chosen. On the mixer, double-click a number to type a level and press
Enter (Escape leaves it as it was), and double-click a slider to put it back to 100%.

## Recording one channel on its own

Every channel has its own device for recorders: **Sluice: Mic**, **Sluice: Game for OBS** and so on (**Set up your apps**
lists them). In OBS, set Desktop Audio and Mic/Auxiliary Audio to *Disabled* first. In OBS add one *Audio Input Capture* per channel and pick the matching device, then record them as separate tracks.
Don't also record Sluice: Stream, or those channels are in the recording twice (Sluice warns).

Each one carries only that channel, after its effects, and follows the channel's Stream level and mute (and the whole
Stream's), so muting Stream mutes it in OBS too. That goes for your microphone as well (0.16.0-beta.8): *Sluice: Mic* itself stays
at full level, because voice chats hear it, so Sluice gives OBS its own copy, **Sluice: Mic for OBS**, which follows the
microphone's Stream. With *Default* chosen in OBS, Sluice switches it over within half a second. With *Sluice: Mic* chosen
there by name, OBS does not let it be moved: Sluice says so, and **Switch it** changes the source in OBS (0.16.0-beta.15).
OBS loses Sluice's devices when Sluice closes; Sluice opens those sources again once it is back and connected to OBS. *Mute me everywhere* (Ctrl+M) mutes you for everyone, and *Voice chat* in your microphone's
panel mutes *Sluice: Mic* only. The devices exist only while Sluice is
running.

## Sliders and meters

Each channel is a strip with two sliders (0.16.0-beta.10; circles until beta.9): **You**, white, is what you hear, and
**Stream**, coral, what OBS gets. The sound moves in each as blocks: up at once and down over about 0.6 s, so it never
jitters. The handle is where the level is set, and its number is under it (*Off* while it is muted). Under that is how loud the sound
is right now, in dB, five times a second (0.16.0-beta.17; – is silence, and a small window leaves it out). 100% (0 dB) sits at four
fifths, and the top goes to +12 dB (158%). Sound under -50 dB leaves a meter empty, and it fades in up to -40 dB, so a
microphone's hiss or a hum does not keep it lit.

**Changing a level:** drag anywhere on a slider. The handle moves by as much as your hand does; it never jumps to where you
pressed, so a stray click cannot blast your stream. The mouse wheel moves 1% a notch (Shift: 5%), as do the arrow keys on the
slider you reached with Tab. A slider lying down (in Output's panel, and in a narrow window) takes the wheel once you have clicked it;
until then the wheel scrolls (0.16.0-beta.12). Double-click the number and type a level (`80`, `80%` or `-6 dB`), then Enter; double-click the
slider to put it back to 100%. The sound follows at once and the change is saved when you let go.

**Move together** (L, or the switch in the panel; a small chain shows between the numbers) moves the two by the same amount,
so a difference you set between them is kept, also through silence and back.

**The two mutes** are under each strip: headphones for you, the broadcast mark for your stream. Muted, they are quiet, since most are
meant so: an outline for you, dark coral for your stream (0.16.0-beta.17). Solid is what you would want to know at once: your microphone
or Output off your stream (coral), and Output off in your headphones (white).

**A small mark of sliders beside a name** says that the channel has effects; rest the mouse on it for which.

**The panel** on the right is the channel you chose: how loud it is **Now** and what its two levels are **Set to**, in dB
(double-click *Set to* and type; there `-6` or `3` is dB, and more than 12 is a percentage); its apps, those playing first (point at one and ✕ takes it off); its effects; for
music *Lower while I talk*; and *Move You and Stream together*. **Remove channel** is in its ⋯ menu, and the message after it has **Undo**. **Output** is everything mixed: your headphones (and which ones),
what OBS gets, and **Hear my stream**.

## VST3 plugins

Sluice does not load VST3 plugins (since 0.15.0-beta.13); a plugin's saved settings stay in your settings file. To use
plugins, run them in a plugin host such as Carla and put that program on a channel.

## How it works

```
 capture devices ----------------\
                                  >-- sluice:in_<channel> -- effects --+-- You mix       --> headphones
 apps -> Sluice: Desktop, or a  /    (Sluice's own PipeWire node)        +-- Stream mix    --> Sluice: Stream (OBS)
         channel's hidden input                                          +-- each channel  --> Sluice: Game for OBS, Sluice: Mic, ...
                                                                         +-- all but mics  --> OBS's Desktop Audio (hidden)
```

| Piece | Done with |
|---|---|
| Mixing and effects | Sluice's audio engine (Rust, `rust/sluice_dsp`): one PipeWire node, `sluice`, with a port pair per channel and mix |
| Its devices (Sluice: Desktop, Sluice: Mic, Sluice: Stream, one per channel) | PipeWire null sinks that belong to Sluice's connection, so they go when it stops |
| Which app goes to which channel | Sluice sets the app's target in PipeWire's `default` metadata; WirePlumber moves it |
| Default devices, buffer | PipeWire's `default` and `settings` metadata, put back when Sluice quits |
| Connections | made by Sluice's connection itself; Sluice only ever removes links it made |

Everything Sluice creates is named `sluice_*` or `sluice`. `sluice --cleanup` puts back what a crash left changed.

## Known limitations

- **The buffer is PipeWire's.** *Delay* (Settings › Sound) sets PipeWire's buffer (512 frames, about 11 ms, by default) for the
  whole graph while Sluice runs, and puts it back when it quits. If you hear crackles, Sluice offers a larger one.
- Added latency is about two blocks, fine for streaming, noticeable if you monitor your own mic through it.
- The mix limiter is a simple peak limiter; there is no lookahead, so very large overloads sound harsh.
- Renaming a channel briefly re-creates its own device (OBS keeps it: the node name stays the same).
- The installed-programs list reads the desktop-entry files, Steam's game manifests, and the game lists of Lutris,
  Heroic/Epic (legendary) and Bottles. **The Lutris, Epic and Bottles readers were written from the launchers'
  file formats and tested only on files made in those formats, not with the real launchers** (0.16.0-beta.10; the Rust window had left them
  out since 0.15.0-beta.17, though this page said otherwise); a game is listed when its launcher names its program file; Heroic's GOG games and
  other launchers are not listed: type the program's name in the search when you add an app.
  A program is recognised by its binary, its app name or (Steam) its game id; Windows programs run through Wine or
  Proton (named like `cs2.exe`) match with or without the `.exe`. The game id is read from the program's environment
  (`SteamGameId`, `SteamAppId` or Proton's `STEAM_COMPAT_APP_ID`), and, when the program itself has none, from the
  programs that started it (0.16.0-beta.5: a Proton game's first sound can come from Wine's *svchost.exe*, which played on
  Desktop for up to five seconds before the stream took the game's name). If one does not move, check the names in the log
  (`moved ...` lines) and add it by name.
- Meters show peaks per channel (after effects and fader), not per source.
- Two mixes, You and Stream (called Listen and Broadcast until 0.16; 0.15.0: the optional Recording mix is gone).
- **Chat is off the Stream by default.** If a voice-chat app (Discord, etc.) plays into *Chat* and records from
  *Sluice: Stream*, putting Chat on the Stream would send people their own voice back to them.
- **Mute and push-to-talk.** *Mute me everywhere* (button, Ctrl+M) works inside the Sluice window. A key
  that works while a game has focus must come from your desktop: bind `sluice ctl mic-mute toggle` (see *Controllers*). Real
  push-to-talk (open only while a key is held) needs a desktop that can run a command on key press *and* on release:
  sway (`bindsym` and `bindsym --release`) and Hyprland (`bind` and `bindr`) can; KDE and GNOME shortcuts cannot. Bind
  the press to `sluice ctl mic-mute off` and the release to `sluice ctl mic-mute on`, and start Sluice muted with
  `sluice ctl mic-mute on` in your login script. This has not been tried on a real desktop.
- **Bluetooth headsets:** if the headset switches profile (music vs. call quality) the device is re-created and
  Sluice re-links it within a couple of seconds; expect a short gap.
- If PipeWire is **restarted** while Sluice runs, Sluice notices, waits up to 3 minutes for it to come back, saves your
  settings and starts itself again (the window closes and reopens). If only **WirePlumber** restarts, Sluice takes the
  default devices again and moves the apps back by itself (tested against a real WirePlumber 0.4).
- If something keeps moving an app away from its channel, Sluice notices, leaves that app alone for a minute and says so in
  the window and the log.

## Troubleshooting

```bash
sluice --diagnose                    # checks the engine, PipeWire, WirePlumber, sound card inputs and the launcher
sluice --debug                       # log every connection and command
sluice --report                      # save a bug report file (also Settings › Help › Report a problem)
sluice --cleanup                     # put back what a crash left changed (default devices, buffer, WirePlumber's memory)
sluice --reset                       # ignore the saved layout
wpctl status | grep -i sluice        # are Sluice's devices there?
pw-metadata -n default 0             # which devices are the defaults, and where Sluice sent each app
```

### My USB interface or mic does not show up as an input

If a USB audio interface plays sound but its microphone is missing from the input lists, its sound card is probably
on an *output-only* profile. `sluice --diagnose` checks for this (*Sound card inputs*) and prints the command to fix
it, which looks like this (use the names it prints; this changes your system setting, and the undo command is shown):

```bash
pactl list cards short                                   # find the card, e.g. alsa_card.usb-...
pactl set-card-profile CARD output:multichannel-output+input:multichannel-input
```

A multichannel input has many channels; Sluice uses the first two. If your voice is on others, say so in a bug report.

## Resource use

Sluice is built to sit quietly behind a game. Measured with the demo mixer (`tools/benchmark.py`): the audio
callback uses about 7% of its time budget with every channel playing (the Mic channel's full voice chain, with the two
reducers, is most of that) and about 1.5% when everything is silent, the
window uses roughly 1% of one core while visible and about 0.1% hidden, and the whole program takes about 110 MB of
memory, most of it Qt and the effects engine (measured with the Python window). Meters stop redrawing when the window is minimised or hidden, a
channel with no sound for 6 seconds stops running its effects, and the controller reader sleeps unless a controller is
plugged in.
What you can tune: the *Delay* in Settings › Sound (larger = lighter on the CPU, a little more delay; 512 is the default, 1024
is fine for listening only) and fewer effects on channels you do not use.
Background work is a 2-second device check and a 0.5-second rules check; the connections are checked when PipeWire reports a
change, which Sluice hears on its own connection (0.15.0: no helper programs run in the background).

