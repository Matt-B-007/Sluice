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
- [Settings and Help](#settings-and-help)
- [Desktop widgets](#desktop-widgets)
- [Appearance](#appearance)
- [Crackles (Audio health)](#crackles-audio-health)
- [OBS levels](#obs-levels)
- [Check my voice level](#check-my-voice-level)
- [Version and updates](#version-and-updates)
- [Logs and bug reports](#logs-and-bug-reports)
- [Privacy](#privacy)
- [Controllers (Stream Deck, MIDI)](#controllers-stream-deck-midi)
- [Effects](#effects)
- [Recording one channel on its own](#recording-one-channel-on-its-own)
- [Dials and meters](#dials-and-meters)
- [VST3 plugins](#vst3-plugins)
- [How it works](#how-it-works)
- [Known limitations](#known-limitations)
- [Troubleshooting](#troubleshooting)
- [Resource use](#resource-use)

## Microphones

The Mic channel starts on **System default**, so it follows whichever microphone your system uses: plug in a headset
that becomes the default and Sluice switches to it within a couple of seconds. Every connected microphone is also
listed in a channel's *Inputs…*, and a microphone plugged in while Sluice runs appears there within a couple of
seconds (*Help (?) › Look at devices and apps again* checks at once). A microphone is only listed if the sound system exposes it as an input: if a USB device shows up as speakers
only, `sluice --diagnose` says which sound-card profile to switch (`pactl set-card-profile ...`).

## What the devices are called

Everything Sluice makes for you to pick starts with **"Sluice:"**, so you can tell what you are picking in OBS, Discord or a
game's settings.

| Where you see it | Name | What it is |
|---|---|---|
| Your desktop's sound settings, every app | **Sluice: Desktop** | the default output while Sluice runs: every app on no other channel plays here |
| Every *microphone* list (Discord, games, browsers) | **Sluice: Mic** | the default microphone while Sluice runs: your microphone after its effects |
| OBS *Audio Input Capture* | **Sluice: Broadcast** | the stream mix: what your audience hears |
| OBS *Audio Input Capture* | **Sluice: Game for OBS**, **Sluice: Music for OBS**, ... | just that one channel, after its effects, following its Broadcast dial and mute |
| Nowhere (hidden) | Play to Sluice (Game), ... | where a channel's apps play in; Sluice puts each app there itself |
| Nowhere (hidden) | Sluice: everything but your mic | what OBS's Desktop Audio records when it records nothing else from Sluice (see below) |

Every app lists every recording device (Linux cannot show one to OBS and hide it from Discord), so the channels' own devices
end in "for OBS": in Discord, pick Default or **Sluice: Mic**. A channel with a microphone keeps the plain name.

the top bar's **Set up apps** button lists them, with a **Copy name** button each and who records them right now. Record **either**
Sluice: Broadcast **or** the channels' own devices in OBS, not both: what Broadcast carries would be in the recording
twice.

**Your own devices come back when Sluice quits**: the default output and microphone, PipeWire's buffer and WirePlumber's
memory are put back as they were (also after a crash, the next time Sluice starts or quits, and when you uninstall).
Renaming a channel renames its device at once, and OBS keeps it (the device underneath is the same). The node names OBS
remembers are the same as in 0.14 (`sluice_stream_mic`, `sluice_solo_game_mic`), so OBS scenes set up with 0.14 keep working.

## Setting up your apps

**Leave every app's speaker and microphone on *Default*.** Sluice is the default output and microphone while it runs, so
that is all most apps need. the top bar's **Set up apps** button starts with what needs a look, each with a button that fixes it or shows how, then has a
card per app with numbered steps in that app's own words and a checklist that ticks itself. Two things Sluice sets up by itself (both can be switched off on that page):

- **OBS gets all your channels.** A fresh OBS records *Desktop Audio* and *Mic/Aux*. Desktop is Sluice: Desktop, which only
  has the apps on no channel, so on its own the stream would miss your browser, games, chat and music. When OBS records
  Sluice: Desktop and nothing else of Sluice's, Sluice points that recording at a hidden device with every channel except
  your microphones, at your Broadcast levels; with Mic/Aux on Sluice: Mic the stream has everything, once. If you add a
  channel's own device or Sluice: Broadcast in OBS, Desktop Audio goes back to Sluice: Desktop (you are setting up your
  own sources).
- **Voice apps use Sluice: Mic.** Discord, Zoom, Teams, Slack, Mumble, TeamSpeak, Steam and browser calls set to your
  microphone *by name* would skip your effects and Sluice's mute; Sluice switches them to Sluice: Mic and says so, with
  **Undo** (Sluice then gives the app back its own choice and leaves it alone). OBS and recording software are never
  switched.

Both work like moving an app's sound: a target in PipeWire's metadata, taken back when Sluice quits.

**OBS with a source per channel** (to set each level in OBS, or record separate tracks): set Desktop Audio and Mic/Auxiliary
Audio to *Disabled*, then add an *Audio Input Capture* per channel (Sluice: Mic, Sluice: Game for OBS, ...). Don't add
Sluice: Broadcast as well (that would be twice) or *Sluice: OBS*, the channel OBS's own monitoring plays into: OBS would hear
itself, and Sluice warns about both (at the bottom of the window and in *Set up your apps*).

**Connecting Sluice to OBS.** OBS has a remote control built in (OBS 28 and newer). In OBS, open *Tools › WebSocket Server
Settings* and turn on **Enable WebSocket server**; leave authentication on. Sluice reads the port and the password from
OBS's own settings and connects by itself whenever OBS is open (it never saves the password). Connected, the **On Air**
panel lists every sound source inside OBS with its fader (the level on your stream), Mute, its level right now and "I
hear it" (OBS's Monitor and Output), and says whether OBS is streaming or recording. A media or browser source you add in
OBS is set to Monitor and Output by itself, once. **Set up apps › OBS** shows the state of the connection
and which Sluice devices OBS records.

**Hearing OBS's music and sounds.** Music or sounds you add as a source in OBS (a start page, alerts, a video) go to your
stream inside OBS; you hear them only if OBS also plays them. In OBS: *Edit › Advanced Audio Properties*, set the source's
Audio Monitoring to **Monitor and Output**, and leave *File › Settings › Audio › Advanced › Monitoring Device* on Default.
On the OBS card in *Set up your apps*, **Give OBS a channel** puts that sound on a channel named OBS, muted in Broadcast (OBS
has it already; in Broadcast your stream could get it twice). Its Listen dial sets how loud you hear it. If the channel
OBS plays into is in Broadcast, the card says so, with a button that mutes it there.

## Starting Sluice from the desktop

`install.sh` adds Sluice to the applications menu (since 0.12.0; `--no-desktop` skips it). To add it later, use
*Settings › Desktop › Applications menu* or run `sluice --install-desktop`. It writes a
launcher and an icon into your own folders (`~/.local/share/applications` and `~/.local/share/icons`), and nothing needs
root. Then search for **Sluice** in your launcher. `sluice --uninstall-desktop` removes both again.

**If clicking it does nothing:** the menu entry has no terminal, so any error would vanish. Sluice's launcher keeps
them in `~/.local/state/sluice/launcher.log`; read the last lines (`tail -20 ~/.local/state/sluice/launcher.log`). The most
common causes are a Sluice already running (look for the window on another workspace, or run `sluice --cleanup`) and a
launcher left from an older version or a deleted folder: run `sluice --diagnose`, which checks the launcher, then
`sluice --install-desktop` again.

## Saving

Your layout (channels, levels, effects, devices) saves itself a few seconds after every change, and again when you
quit, so a crash or a power cut loses almost nothing. *Settings › Backup and reset* has **Export** and **Import** (a file to
keep or to move to another computer), **Go back to earlier settings** and **Reset all settings**.

**Earlier versions.** Before a save replaces the settings file, Sluice keeps the old one in
`~/.config/sluice/backups/`, at most one new version every 15 minutes and only if something actually changed. It keeps
the **last 5** and deletes older ones by itself; the copy made just before 0.15 first saved your settings is kept as well,
marked *before 0.15*. *Settings › Backup and reset › Go back to earlier settings* lists them by time; **Restore these** uses
the one you chose (your current ones are kept as a copy). Exporting never makes backups.

## Running in the background

*Settings › Desktop* holds these choices in one place.

**Start Sluice when I log in:** No, Yes with its window, or Yes in the tray (`sluice --autostart window|minimized|off` does
the same).

**When I close the window:** **Keep Sluice running in the tray** (the default when your desktop has a tray: the mixer keeps
working and the tray icon brings the window back) or **Quit Sluice** (the virtual devices are removed and your own devices
are the defaults again). Starting Sluice a second time also brings the window back, and Ctrl+Q always quits. If your
desktop has no system tray (some GNOME setups need an extension for it), closing quits, so the window can never get lost.

**When I minimize the window:** **Keep it in the taskbar** (the default, as in any app) or **Hide it in the tray**.

**The tray icon:** a click shows or hides the window, a middle-click mutes or unmutes your microphone, and its menu has the
**On Air panel** and Quit. It closes its ring in green while you talk, turns red while your microphone is muted and grey
while the audio is not running; a dot shows crackles (amber, red while it breaks up) or an update (blue). *Settings ›
Desktop › Tray icon* draws it in colour, in white (for a dark panel) or dark (for a light panel), to match the other icons.

The **On Air panel** (your microphone, Broadcast, and what OBS records) also opens from the **On Air** button in the top bar
and Ctrl+Shift+O. From anywhere, even inside a game, give a key to the commands `sluice --on-air` and `sluice --mute-mic`
(on KDE: *System Settings › Keyboard › Shortcuts*).
If the panel cannot stay open on your desktop, the click opens the window instead, so the icon always opens something.

**The tray icon shows what is going on.** It is the Sluice logo; while you talk its ring closes in a lighter teal
(it follows your microphone after its effects, so a closed Noise Gate stays dark), and while your microphone is muted the logo fades, its ring turns red and a
red badge appears. A right-click offers *Show Sluice*, *On Air panel*, *Mute my microphone*, *Mute Listen*, *Mute Broadcast*, *Hear
Broadcast* and *Quit*; the tick marks always match the real state.

**The first time you close the window** (and only if your desktop has a system tray and you have not chosen yet) Sluice asks
whether to quit or keep running in the tray. Choosing the tray is remembered; for *Quit* you can tick *Do not ask again*; *Cancel*
keeps the window open.

**Costs next to nothing.** With the window hidden in the tray, a small watcher looks at your microphone level five times a second
so the icon can light up. It stops when the window is shown (the meters do the job then), when your microphone is muted, and
when there is no tray icon. With no tray, a hidden or minimized window runs no timers at all.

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
Its only files are its settings (`~/.config/sluice/config.json` and the backups beside it, plus `controls.json`,
`presets.json` and a small `last_version` note there), its logs, `~/.local/state/sluice/pipewire-defaults.json` (what to
put back), a lock file, and, only if you ask for them, the applications-menu launcher and the start-at-login entry. Its
devices belong to its connection to PipeWire, so they go when Sluice stops, even if it crashes.

A careful first run:

1. `sluice --demo` first: it touches no audio at all.
2. Turn your system volume down (about 30%) and use headphones, not speakers, so a mistake cannot become
   loud feedback. Note your defaults if you like: `pactl get-default-sink` and `pactl get-default-source`.
3. Start `sluice` and change nothing. Your audio should sound as before, now through Sluice: Desktop.
4. Put **one** app on a channel. Confirm it moves, then remove it (*⋯ › Apps… › Remove*) and confirm it goes back to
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
- **Uninstall:** **Settings › Backup and reset › Uninstall Sluice** or `./uninstall.sh` (see [Uninstalling](../README.md#uninstalling)). It removes everything Sluice put on your computer and tells you when nothing is left.

## Settings and Help

**Settings** and **?** (Help) sit at the top left, **Set up apps** and **On Air** at the top right; an update button appears at the top when there is one. Every popup has a ✕ at the top and **Done** at the bottom. Everything works
from the keyboard (Tab to move, Enter or Space to use, Escape to close).

| Where | What is in it |
|---|---|
| **Settings** (Ctrl+,) | A search box, then *Look* (Console, Clean or Glass with a picture of each, the frost for Glass, the background, the accent colour and dial readouts for Console, how levels are shown, smoothness, text size, reduce effects), *Sound* (the delay, voice apps and OBS, setting up your apps), *Desktop* (starting at log-in, closing and minimizing the window, the tray icon, the applications menu, the window's size), *Widgets and controllers*, *Updates* (checking, putting updates in by themselves, the channel, skipping a version, going back) and *Backup and reset* (export, import, earlier settings, the folders, resetting, uninstalling) |
| **? (Help)** | Only help: *Get going* (the tour, keyboard shortcuts, what's new), *Something wrong?* (Check my setup, I heard a glitch, look at devices and apps again, report a problem) and *Sluice* (about, the project page, the Discord) |
| **Set up apps** (top bar) | Your apps on the left, each with a tick or what needs doing, and one app's page on the right: its checks first, the steps folded away unless something is missing. The number on the button counts the apps that need a look |
| **On Air** (top bar, Ctrl+Shift+O) | What is live, Hear my stream (Ctrl+H), Mute mic, Mute broadcast, and OBS's sound sources |

The delay (PipeWire's buffer) is in **Audio health** in the main window (see *Crackles*).

Keys anywhere in the window: Mute my mic (Ctrl+M), Hear my stream (Ctrl+H), On Air panel (Ctrl+Shift+O), I heard a glitch
(Ctrl+Shift+G), Settings (Ctrl+,), full screen (F11), the keyboard shortcuts (F1), Quit (Ctrl+Q). Settings are saved
automatically a few seconds after every change and when you quit (see *Saving*).

## Desktop widgets

A channel's **⋯** menu (*Put Listen on the desktop*, *Put Broadcast on the desktop*) and the button beside the microphone put small
windows on your desktop, so the big window can stay closed: a microphone mute button, or one channel's dial for a mix.
*Settings › Widgets and controllers › Desktop widgets* hides and shows them all, or closes them.
Drag a widget by its edge to move it; drag or scroll a slider to change a level; right-click for its menu. Widgets snap to the screen's
edges and to each other, and remember where they were on each screen. They follow the window's look, with an outline in your
accent colour.

**KDE Plasma on Wayland.** Wayland does not let an ordinary window place itself, and "keep on top" is only a request there. Sluice uses
KDE's own layer-shell (the way Plasma's panels and widgets are made) when the `layer-shell-qt` package is installed, which it usually is
with Plasma 6: then widgets go where you drop them, stay on top and never take the keyboard from your game. Without it they are ordinary
windows. *Help (?) › Report a problem* says which of the two your widgets use, and why. On X11 desktops widgets place themselves and stay
on top.

**Moving widgets.** Drag a widget by any part that is not a slider or a button (the pointer shows an open hand). It snaps to the screen's
edges and to other widgets when you let go.

**Taskbar and tray.** With *Settings › Desktop › When I minimize the window: Hide it in the tray*, minimizing Sluice hides it in
the tray; closing the window keeps it running there unless you chose *Quit Sluice*. Desktop widgets stay out of the taskbar and Alt-Tab.

## Appearance

Sluice has two looks. *Settings › Look* has their choices (only those for the look in use are shown):

- **Look**: **Console** (cut corners, capitals and glowing dials: the default) or **Clean** (rounded panels, plain type and
  round mute buttons). They do exactly the same things, and the change shows at once.
- **Glass**: the Clean look over a background, frosted under every panel; a dark tint stays behind the words, so they read
  clearly.
- **Background** (Glass): Aurora, Midnight, Graphite or your own picture, which Sluice darkens and softens (the
  file is not changed).
- **Accent colour** (Console): Plasma (violet, the default), Arc (cyan), Nebula (pink), Toxic (lime), Solar (yellow) or Chrome (silver).
  The colours that mean something never change: Listen blue, Broadcast orange, muted red, live green.
- **Dial readouts** (Console): the small live display under the number in every dial, sixteen styles from pulse bars to a turning atom. One
  on every channel, each channel its own, or *By each channel's kind* (a heartbeat for voices, warp rings for games, a spectrum for music).
  A channel with no sound holds its readout still after a few seconds, until the sound comes back.
- **Reduce effects**: no glow, grid, scan lines or turning rings, and the readouts hold still.
- **Smoothness**: how often the meters move. *Light* (15 times a second) uses the least processor time, about two thirds
  of *Smooth* (30, the starting choice); *Max* (45) about a quarter more.

The dials: drag up or down (Shift: finer), or select one and use the mouse
wheel or the arrow keys; Home or a double-click puts it back to 0 dB; Enter or a right-click lets you type a level. The window is
at least 1000 × 640 pixels.

The skins (Calm, Tile), the layouts (Columns, Rows, the compact list) and the themes of 0.13 were replaced by these in 0.14.0.

## Crackles (Audio health)

**Audio health**, at the top right of the window, says whether the sound is healthy, **crackling** or **breaking up**,
with the **Delay**, the **Quality** (the sample rate) and how many **crackles** Sluice has counted, and a strip of the last
ten minutes with a mark where it crackled. A crackle (a dropout, an "xrun") is a moment the audio was late once, which
sounds like a click or a gap; any program can cause one, not only Sluice, and the line under the strip says how many came
while Sluice itself ran late.

**Delay** (click it) sets PipeWire's buffer while Sluice runs, for every program: 5, 11, 21 or 43 ms (256 to 2048 frames;
11 ms is the usual). A larger one is lighter on the computer and stops crackles, with a little more delay; it changes at
once, and yours goes back when Sluice quits. After crackles, a **Fix** button offers the next size up. To see who is
responsible, run `pw-top` in a terminal while it happens. *Help (?) › I heard a glitch* (Ctrl+Shift+G) puts a mark in the
log, and the bug report includes the crackles, the buffer and a `pw-top` snapshot.

## OBS levels

Leave the OBS faders for Sluice's devices at 0 dB and do the mixing in Sluice. Changing a fader in OBS lowers what is recorded without
lowering what you hear, and it is easy to forget it is there.

## Check my voice level

On the Noise Gate and
Compressor pages, **Check my voice level...** listens while you talk normally for a few seconds and
tells you whether to raise or lower the microphone, keeping peaks under -3 dB. It can apply the change with the channel's
Gain effect. Each effect's card shows how many dB it is taking off right now.

## Version and updates

The version is next to Sluice's name in the top bar (in a wide enough window) and in **Help (?) › About Sluice**. Please include it
in bug reports. **Settings › Updates › Check for updates** runs when you click it: it asks GitHub for the newest release
on your channel and tells you whether yours is current. If a newer one exists it shows **what that version
changes** (its release notes) with an **Update now** button and a button to open the download page. Nothing is sent
except that request. For a different release feed, set `SLUICE_UPDATE_URL`.

**Update now** downloads the release zip and its `.sha256` file from github.com over https and stops unless they match,
unpacks it into a `.update` folder inside the Sluice folder, starts the new code once to see that it loads, and then
asks you to restart. *Later* installs it the next time you close Sluice; Sluice never swaps its own files while it runs.
The old files are kept in `.previous`, and **Settings › Updates › Go back to …** (or `sluice --rollback`) restores
them. Your settings are not touched. The checksum catches a damaged or cut-off download; it cannot catch a release that was
tampered with on GitHub itself. A copy that is a git checkout (update it with `git pull`) or sits in a folder Sluice
cannot write to is never changed by the updater, and versions before 0.9.1 cannot update themselves: install 0.9.1 from the
zip once.

**Stable or Beta** (since 0.12.2): *Settings › Updates › Channel* chooses what Sluice looks for. **Stable** (the
default) gets only tested releases. **Beta** also gets test versions (pre-releases such as `0.13.0-beta.1`) before they are
released. Switching from Beta back to Stable while running a test version asks whether to **go to the latest stable now**
(an older version number, but tested) or **stay until stable is newer**, when the normal update simply carries on.

**Settings › Updates › Put updates in by themselves** is off by default. When it is on, Sluice asks GitHub
20 seconds after it starts and then every hour, and downloads and checks a newer version in the background; it is installed when you close
Sluice, never while you are in a call or a game.

**After an update**, Sluice shows what is new in the version you now have, once (a brand-new install is not shown it, and
a start minimized at login waits until you open the window). **Help (?) › What's new** shows it again. The
notes come from `CHANGELOG.md`, which is also what the GitHub release page shows.

When you remove an app from a channel it plays on **Desktop** again, with every app on no other channel, so you will still
hear it. To silence an app in the mix instead, keep it on its channel and mute the channel.

## Logs and bug reports

| File | Contents |
|---|---|
| `~/.local/state/sluice/sluice.log` | startup, devices found, connections made, apps moved, warnings and errors. Rotates at 512 KB and keeps 3 old copies. |

Normal runs log the important events. `sluice --debug` also logs every connection and command, and prints them in
the terminal: use it when something does not connect. Nothing is ever logged from the audio thread.

**To report a bug:** use **Help (?) › Report a problem** in the window, or run `sluice --report`. The report has:
Sluice's version, how much memory (now and at most) and processor time the window uses and how long it has run; whether
the session before ended cleanly; your system, your processor and memory, how Sluice was installed, and any setting that
changes how Qt draws; PipeWire and WirePlumber; your sound devices and their formats; Sluice's
audio (running, dropouts, its load); the warnings showing now; your settings, with each channel's levels and mutes, its
devices and apps by name and each effect's values; the look's settings that change how much drawing the window does; the
mixes and where they go; every app playing, where Sluice asked it to go and where it really plays; how soon after appearing the last apps were
moved to their channels; OBS; Sluice's devices and
links; how the window draws (the graphics system, which graphics card draws and its driver, the screen's scale, the window's size,
your graphics cards and their drivers); desktop widgets and controllers; and the end of the log. A part with nothing in it says *none*. Your home folder,
user name and computer name are taken out, but it contains device names and app names, so look it over before sharing.
Please also say what you did, what you expected, and what happened (silence, crackling, the wrong output...).
**Settings › Backup and reset › Logs folder** opens the folder.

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
`~/.local/bin/`, the start-at-login entry if you ask for it, a KWin window rule if desktop widgets need one to stay on top,
and bug reports where you save them.

## Controllers (Stream Deck, MIDI)

Everything on the mixer can be driven from outside while Sluice is running.

**Any button or script: `sluice ctl`.** Give each Stream Deck button a command to run. Use the full path to the
program (`~/.local/share/sluice/program/bin/sluice`, or `~/.local/bin/sluice`), because a Stream Deck app may not
search your `PATH`:

```bash
~/.local/bin/sluice ctl mute mic                                  # toggle Mic mute (both mixes)
~/.local/bin/sluice ctl mute music --mix listen                   # toggle Music in Listen only
~/.local/bin/sluice ctl level music --mix listen --step=-2        # 2 dB quieter (use --step=2 for louder)
~/.local/bin/sluice ctl level game --set -10                      # set to exactly -10 dB
~/.local/bin/sluice ctl master broadcast --step=-3                # the Broadcast master
~/.local/bin/sluice ctl master-mute broadcast on                  # on, off or toggle
~/.local/bin/sluice ctl assign firefox music                      # send an app to a channel ('none' releases it)
~/.local/bin/sluice ctl mic-mute toggle                           # mute every microphone, Sluice: Mic included (on, off, toggle)
~/.local/bin/sluice ctl meters                                     # the live levels, 0 to 1, once
~/.local/bin/sluice ctl watch                                      # the live levels 10 times a second until Ctrl+C
~/.local/bin/sluice ctl hear-broadcast                            # check the audience mix in your own output (on, off, toggle)
~/.local/bin/sluice ctl status                                    # print every level and mute
```

Channels are named by their id or label (`mic`, `Music`), mixes by `listen` or `broadcast`. Most Linux Stream Deck
programs (for example *streamdeck-ui*) can run a shell command per button: check how yours does it. Whether a
dial or touch strip on newer models can repeat a command depends on that program, not on sluice. The command exits
with 0 on success, 1 if Sluice refused it (the reason is printed), and 2 if Sluice is not running. It talks to a private
socket in `$XDG_RUNTIME_DIR` that only your user can open, and it needs no extra packages.

**MIDI faders, knobs and pads.** Open **Settings › Widgets and controllers › Controllers**, choose what the control
should do, press **Learn**, and then move the fader, turn the knob or press the button on your device. Fader/knob
bindings use an audio taper (top = 0 dB). Endless encoders send "turn" steps, with a configurable dB per click.
Buttons toggle a mute when pressed. Bindings are saved in `~/.config/sluice/controls.json`.
Sluice reads the raw MIDI device files (`/dev/snd/midi*`), so it needs no extra packages, but your user must be
allowed to read them (the `audio` group). It only listens: nothing is ever sent to the device, so lights and motor
faders are not updated yet, and a controller's own settings cannot be changed by sluice.

Not covered: the GoXLR (on Linux it is run by the separate *goxlr-utility*, not by MIDI) and Rode interfaces. Any
Rode or other device that shows up as a USB MIDI device should work through MIDI learn, but that has not been tried.
**None of the controller support has been tried with real hardware yet**, only with simulated input.

## Effects

Each channel's effects window lists its effects in the order they run: a row each with its switch and what it is set to;
click a row to open its settings, drag the ⠿ handle to reorder, and the ⋯ menu has Move up, Move down, the measuring
tools and Remove. **Add an effect** is at the bottom of the list, and a new effect goes where it usually runs, without
moving the others. The usual order for a voice, which the voice chain uses:

1. **Gain**: trim the level going in.
2. **High-pass** (100 Hz): removes rumble, desk thumps and breath noise below the voice, 12 dB per octave, because a gentler
   filter falls too slowly to touch the 50-100 Hz hum of an air conditioner, a fan or traffic. With the Rust engine (0.11.0 or
   later) it is a Butterworth filter, 3 dB down at the cutoff and flat above it; without, two simpler filters in a row (6 dB down
   at the cutoff).
3. **Echo Reducer** (room echo time 0.6 s, reduction up to 9 dB): lowers the tail of the room's echo, the part that
   keeps going after a word ends, while you talk. It judges how fast your room's echo fades from the setting *Room echo
   time* (about 0.3 s for a carpeted room, 0.6 to 1 s for bare walls); set it to your room. It cannot remove the echo
   that arrives in the first moments of a word. **Measure my room's echo...** (on this page): clap once, sharply, close
   to the microphone, and stay quiet for 4 seconds; Sluice reads how fast the clap's echo dies away and offers a value.
   On simulated rooms it was within about 15% of the true value in a quiet room (usually within 5%); in a loud room it
   says the clap was not clear instead of guessing (the clap has to stand at least 35 dB above the room's noise).
4. **Noise Reducer** (up to 12 dB): follows the steady part of the room's noise (fan, air conditioner, road hiss) and turns
   it down, also while you talk. It learns the noise from the quietest moments of the last second or two, so it
   needs a few seconds after it starts. It cannot tell a TV or other people talking from you. Its **Kind** can be set to
   **AI** (new in 0.15.0-beta.13): a small neural network (RNNoise) that also follows noise that changes, such as a
   keyboard, a dog or a fan speeding up. AI adds 10 ms of delay and works at 48 kHz; at another rate Sluice uses Standard
   and says so. On pure hiss with nothing else, Standard can do better: try both.
5. **Noise Gate** (threshold -40 dB, depth 24 dB, attack 2 ms, hold 120 ms, release 150 ms): quiets the room between
   words. It listens to both channels together, opens at the threshold and closes only 4 dB below it (so a voice hovering
   near the threshold does not make it flutter), stays open for the hold time after you stop (so word endings are not
   cut), then turns the room down by the depth.
6. **3-Band EQ**: a small cut around 250 Hz (the "boom" an echoing room adds), a slight cut below 120 Hz and a
   little air above 10 kHz.
7. **De-esser** (new in 0.15.0-beta.13; up to 6 dB; not in the starting chain, add it with *Add an effect*): tames harsh "s" and
   "sh" sounds. When the top of your voice (above 5 kHz) jumps out over the rest, only that top is turned down, for as long
   as the sound lasts; vowels pass untouched.
8. **Compressor** (3:1, threshold -18 dB, attack 10 ms, release 100 ms, a 6 dB soft knee): takes a few dB off the loud
   parts so you stay even; 2 dB of makeup gain brings the level back up. Left and right are turned down together, so a
   sound stays where it was between them.
9. **Limiter** (ceiling -2 dB): catches the occasional shout. Nothing gets past the ceiling, and it adds no gain of its
   own. Each mix's own limiter sits at -1 dB, so a voice that was limited here is not limited a second time.

The gate, the compressor and the limiter run in Sluice's audio engine (Rust), as every effect does.

**These defaults are built for a noisy, echoing room** (an air conditioner or fan, a TV, road noise, bare walls), not a
studio. They were compared against the older defaults on a simulated room (with a tuning tool of the Python versions): the
old gate, at -45 dB, never closed in a room that noisy, while the new one quiets the noise between words
by about 15 dB in a typical room and more with a quiet mic (but hardly at all in a very noisy room or with a hot mic: see *Measure my room* below). Two honest limits:

- **Software cannot fully remove noise or echo that happens while you are talking.** The gate quiets the room
  *between* words. The Echo Reducer and Noise Reducer work while you talk, but only modestly: on simulated noisy,
  echoing rooms the pair made the voice cleaner by about 0.5 to 3.5 dB (measured with computer-made speech by a tool of the
  Python versions, so judge by ear as well), most for a fan, air conditioner or road noise and least for a TV, which
  is speech like you. Together they add 16 ms of delay and use about 3% of one CPU core while sound is going
  through. If your voice sounds thin or watery, lower their *Reduction*. Moving the mic closer to your mouth is still
  the best fix there is, and it works better than any setting.
- **The gate threshold is the one setting that depends on your microphone.** How loud your room looks to the gate
  depends on your mic's gain, so no fixed number suits everybody. That is what **Measure my room** is for (below). By hand:
  if the room still comes through between words, raise the threshold (for example -26 dB); if the start or end of your
  words is cut off, lower it (for example -36 dB).

Everything else came from common voice-chain and OBS microphone guides; where they differ (for example whether the
gate comes before or after the compressor), Sluice gates first so the compressor does not lift the room noise before
the gate sees it. In the simulated rooms a gentler compressor (2:1, no makeup) left the voice about 2 dB closer to the
noise and a harder one (4:1) made no difference, so the compressor stays as it was; the EQ was set by ear for how a
voice sounds in an echoing room, not measured. Every value can be changed, and every effect can be bypassed or removed.
A new install puts this chain on the Mic channel. Settings
you already have are kept when you update.

**Room and Voice style.** The top of the Effects window has two rows of choices. *Room* is about the space around you and
only sets the two reducers: **Quiet** (both off, no extra delay), **Normal** (the values above), **Noisy** (echo time
0.8 s, 12 dB and 18 dB) and **Very noisy** (1.0 s, 15 dB and 22 dB, with some risk of a thin voice). *Voice style* is
about how you want to sound and only sets the High-pass, EQ, Compressor and Limiter: **Natural** (the starting choice:
sounds like you, only tidier), **Broadcast** (warm, full and even), **Game chat** (clear and punchy, so teammates hear
every word over the game) and **Recording** (close to the raw microphone, with room left to edit later). Each effect
belongs to one row, so the two never fight, and neither sets the gate threshold or the Gain, because those depend on your
microphone. The choice that matches is lit; once you move any value, none is ("changed"), and a choice puts them back.
Picking a choice adds any of its effects the channel does not have yet, in the usual order. The voice styles were tuned
by ear and by listening tests on real speech, not measured, so judge them by ear.

**My presets** keeps your own settings in `presets.json` beside your settings file; a personal preset also keeps the gate
threshold and Gain. **Hear my original microphone** turns the whole chain off so you can compare with and without; on the
reducers' cards, **Compare** switches both reducers off and on. Neither is saved, and both end when the Effects window
closes. The two reducers are processed together in one pass when they are next to each other (they are), which gives the
16 ms of delay.

**Measure my room.** (When you accept the result, the Noise Reducer on the same channel also starts from the noise it heard.) Select *Noise Gate* in the Effects window and press **Measure my room...**. Leave your usual
background noise on (the fan, the air conditioner, the TV), stay quiet for 5 seconds, and Sluice listens to the
microphone, looks at how loud the room's noise gets, and offers a threshold just above it (4 dB over the loud end of the
noise). In the six simulated rooms (measured with a tool of the Python versions) the threshold it set cut steady noise by
17 to 18 dB in five of them, 12 dB in the one so loud that a gate can only do part of the job, and never touched quiet
speech. You choose whether to use it, and double-clicking the slider puts the default back. It tells you plainly when:

- **you talked, coughed or a door banged** during the measurement (the result would be too high and could cut your
  voice, so it asks you to try again);
- **it heard nothing at all** (the microphone is muted, or not the one selected), or the recording was too short to judge;
- **the room is loud**, with noise close to the level of your speech: it sets the highest safe threshold, says that a
  gate can only quiet part of that noise, and suggests moving the microphone closer to your mouth or turning its gain down;
- **the room is very quiet**: it sets a low threshold and says the gate will hardly need to work.

It only listens to this channel's microphone, only while the window is open, and keeps nothing: the recording is thrown
away as soon as the number is worked out. It measures the signal as it reaches the gate: it passes the recording through the built-in effects ahead of the gate
that are switched on (normally Gain and High-pass), and not through VST3 plugins. It listens before the Echo Reducer and Noise Reducer, because they adapt during the first seconds, so the threshold is set above the raw noise and stays on the safe side.
Repeat it whenever the room or your microphone gain changes.

**Typing values and resetting.** Every slider has a box beside it: click it, type a number (units are fine, `-20`,
`-20 dB`, `3:1`, `250 ms`), and press Enter. **Double-click a slider to put it back to its default.** The same works
on the mix faders' readouts and on each channel's level readout.

## Recording one channel on its own

Every channel has its own device for recorders: **Sluice: Mic**, **Sluice: Game for OBS** and so on (**Set up apps**
lists them). In OBS, set Desktop Audio and Mic/Auxiliary Audio to *Disabled* first. In OBS add one *Audio Input Capture* per channel and pick the matching device, then record them as separate tracks.
Don't also record Sluice: Broadcast, or those channels are in the recording twice (Sluice warns).

Each one carries only that channel, after its effects, and follows the channel's Broadcast dial and mute (and the whole
Broadcast's), so muting Broadcast mutes it in OBS too. Sluice: Mic is the exception: it is the default microphone, so voice
chats keep working when Broadcast is muted; *Mute my microphone* (Ctrl+M) mutes it. The devices exist only while Sluice is
running.

## Dials and meters

A dial has more travel where you actually mix: 100% (0 dB) sits three quarters of the way round, and the top goes to +12 dB.
Drag up or down (the drag stays on the dial even in a page that scrolls); one notch of the wheel or an arrow key moves the
number you see by one, 1% or 1 dB as *Settings › Look › Show levels as* says (Shift: 0.1 dB); Home or a double-click
returns to 100%; Enter or a right-click lets you type a level. The ring around the dial shows the sound right now. While
you drag or turn a dial, the sound follows at once and the change is saved when you let go (or stop turning the wheel).

The **voice chain** at the top shows the microphone channel's effects, each with how hard it works right now (the gate
says *Open · talking* or *Closed*, the compressor and the limiter how much they take off; these come from the audio engine
itself), and under them your voice as one bar: *In*, your microphone as it arrives, fills from the left; *Out*, what people
hear after the effects, fills from the right. Between words the gate closes and Out empties; the bar says *gate closed*.

## VST3 plugins

Sluice no longer loads VST3 plugins (0.15.0-beta.13). Its own effects run in its audio engine without Python; a plugin
needed Python for every block of sound, and one that crashed took your audio with it. A plugin that was on a channel is
taken off, named once when Sluice starts, and its saved settings stay in Sluice's settings file (going back a version
brings it back). To use plugins with Sluice, run them in a plugin host such as Carla and put that program on a channel.

## How it works

```
 capture devices ----------------\
                                  >-- sluice:in_<channel> -- effects --+-- Listen mix    --> headphones
 apps -> Sluice: Desktop, or a  /    (Sluice's own PipeWire node)        +-- Broadcast mix --> Sluice: Broadcast (OBS)
         channel's hidden input                                          +-- each channel  --> Sluice: Game for OBS, Sluice: Mic, ...
                                                                         +-- all but mics  --> OBS's Desktop Audio (hidden)
```

| Piece | Done with |
|---|---|
| Mixing and effects | Sluice's audio engine (Rust, `rust/sluice_dsp`): one PipeWire node, `sluice`, with a port pair per channel and mix |
| Its devices (Sluice: Desktop, Sluice: Mic, Sluice: Broadcast, one per channel) | PipeWire null sinks that belong to Sluice's connection, so they go when it stops |
| Which app goes to which channel | Sluice sets the app's target in PipeWire's `default` metadata; WirePlumber moves it |
| Default devices, buffer | PipeWire's `default` and `settings` metadata, put back when Sluice quits |
| Connections | made by Sluice's connection itself; Sluice only ever removes links it made |

Everything Sluice creates is named `sluice_*` or `sluice`. `sluice --cleanup` puts back what a crash left changed.

## Known limitations

- **The buffer is PipeWire's.** *Delay* in Audio health sets PipeWire's buffer (512 frames, about 11 ms, by default) for the
  whole graph while Sluice runs, and puts it back when it quits. If you hear crackles, Audio health offers a larger one.
- Added latency is about two blocks, fine for streaming, noticeable if you monitor your own mic through it.
- The mix limiter is a simple peak limiter; there is no lookahead, so very large overloads sound harsh.
- Renaming a channel briefly re-creates its own device (OBS keeps it: the node name stays the same).
- The installed-programs list reads the desktop-entry files, Steam's game manifests, and the game lists of Lutris,
  Heroic/Epic (legendary) and Bottles. **The Lutris, Epic and Bottles readers were written from the launchers'
  file formats and tested only on files made in those formats, not with the real launchers**; Heroic's GOG games and
  other launchers are not listed: type the name in the *App or game* search, or use the Add channel card for those.
  A program is recognised by its binary, its app name or (Steam) its game id; Windows programs run through Wine or
  Proton (named like `cs2.exe`) match with or without the `.exe`. If one does not move, check the names in the log
  (`moved ...` lines) and add it by name.
- Meters show peaks per channel (after effects and fader), not per source.
- Two mixes, Listen and Broadcast (0.15.0: the optional Recording mix is gone).
- **Chat is muted on Broadcast by default.** If a voice-chat app (Discord, etc.) plays into *Chat* and records from
  *Sluice: Broadcast*, un-muting Chat on Broadcast would send people their own voice back to them.
- **Mute and push-to-talk.** *Mute my microphone* (button, Ctrl+M) works inside the Sluice window and the On Air panel. A key
  that works while a game has focus must come from your desktop: bind `sluice ctl mic-mute toggle` (*Settings › Widgets and controllers › Controllers*
  shows the command with a Copy button). Real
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
sluice --report                      # save a bug report file (also Help (?) › Report a problem)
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
What you can tune: the *Delay* in Audio health (larger = lighter on the CPU, a little more delay; 512 is the default, 1024
is fine for listening only) and fewer effects on channels you do not use.
Background work is a 2-second device check and a 0.5-second rules check; the connections are checked when PipeWire reports a
change, which Sluice hears on its own connection (0.15.0: no helper programs run in the background).

