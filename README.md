# Sluice

An open-source virtual audio mixer for Linux (PipeWire). Put your mic, games, music and chat on separate
**channels**, decide what *you* hear and what your *audience* hears, and run **VST3 plugins** on any channel.


![Sluice main window, demo mode](docs/screenshot.png)

> **Beta.** Sluice works on the system it was developed on (CachyOS, PipeWire, an Elgato Wave XLR Pro) and has automated
> tests, but it has had little testing elsewhere. Please report problems: run `sluice --report` and open an
> [issue](https://github.com/Matt-B-007/Sluice/issues) with the file. The newest version is on the
> [releases page](https://github.com/Matt-B-007/Sluice/releases).
>
> **Questions, chat or a problem you are not sure is a bug?** Join the [Discord server](https://discord.gg/awDvJ5Vj2S)
> and use the Sluice support forum. Please do not post the `sluice --report` file there: it contains device and app
> names, so offer it in a private ticket instead.

## What it does

- **Channels** (a new install starts with Mic, Browser, Game, Chat, Music and System; add as many more as you like). Each channel has a list of
  **sources**: capture devices (microphones, capture cards) and **apps**. Add them with one click from
  *+ Add device or app*, or use the **Playing now** bar at the bottom to send any running app to a channel.
  *+ Add device or app* lists every microphone and input, the sound playing on any output device (for example
  to bring in a second headset), and **App or game**: one searchable list holding the apps playing right now,
  everything installed and your Steam games, with a *Games only* filter, where you can pick several at once.
  A program that is not in the list can be added by typing its name and choosing *Add "name" by name*. Steam games are found
  in all your Steam libraries and are recognised by their game id, so they work even through Proton and even when
  the game has not started yet.
- **Two mixes**: *Listen* (what you hear, to your headphones) and *Broadcast* (what your audience hears). Every
  channel has its own fader and mute for each, so you can listen to music that never reaches the stream.
  **Link** moves both together. Each channel card has a dial for each mix: Listen is always blue and Broadcast always orange,
  so you can tell them apart at a glance.
- **Broadcast as a microphone**: the Broadcast mix appears as a device called **Sluice (Broadcast)**.
  Pick it as the audio source in OBS, Discord, Zoom, a browser, anything.
- **Your microphone as its own device**: **Sluice (Mic)** carries just your microphone after its effects, for OBS,
  Discord, games and browsers. Any other channel can be offered the same way ("Sluice (Game)", "Sluice (Music)", ...),
  so a recorder can capture it on its own track. See *Recording one channel on its own*.
- **Effects on every channel**: gain, high-pass, echo reducer, noise reducer, noise gate, 3-band EQ, compressor, limiter, and **VST3 plugins**.
  The built-in ones always run in the best order, and their starting values are chosen for a voice in an ordinary,
  noisy, echoing room (fan, air conditioner, TV, traffic), not a studio. A **Measure my room** button sets the noise
  gate for your room and microphone. See *Effects*.
- **A launcher for the desktop**: *Settings > Startup and background > Add Sluice to the applications menu* (or `sluice --install-desktop`) gives
  Sluice an icon and an entry in your launcher, so you can start it like any other app.
- **Hardware control**: drive faders and mutes from a **Stream Deck** (or any button that can run a command) and from
  **MIDI** faders, knobs and pads. See *Controllers* below (*Settings > Controllers*).
- **Hear what your audience hears**: the *Hear Broadcast* button on the Listen mix plays the Broadcast mix in your
  own output so you can check it, and *Listen* returns when you turn it off. It always starts off.
- Peak meters everywhere, a limiter on each mix, and your layout is saved to `~/.config/sluice/config.json`.

![Effects window: the Noise Gate's sliders and graph, with your voice live](docs/effects.png)

The tray popover, and Settings > Appearance (the accent colour and the sixteen dial readouts):

![Tray popover](docs/popover.png)
![Appearance](docs/appearance.png)

## What's new in 0.14.0-beta.5

A fifth test version of the console (the Beta channel only):

- **The tray popover closes when you click the tray icon again**, sits by the tray on KDE Wayland, and takes Ctrl+M.
- **The voice chain shows your effects in a small window**, the microphone panel says which mixes hear you, and Settings ›
  Appearance fits without scrolling sideways.
- **Polish**: Listen blue and Broadcast orange in the top bar, labels no longer cut off, readable dial scales.
- **Lighter**: Light really is lighter than Smooth when it is quiet, and a few sums are worked out once instead of every frame.

0.14.0-beta.4:

- **Discord calls were silent**: apps the session manager started on Sluice's hidden devices could stay unlinked. Sluice now
  moves them off and back on, which links them, and clearing the session manager's memory really works.
- **The tray popover works on Wayland** with the window hidden in the tray.
- **A calmer console**: no grid in the panels, rings that hold still without sound, and plainer labels. The dial readouts and
  Smoothness stay.

0.14.0-beta.3:

- **YouTube in Chrome was silent**: apps the session manager started straight on Sluice's hidden devices were invisible to
  Sluice. Sluice now sees them, and clears the session manager's memory of its devices so it cannot happen again.
- **"Your normal output" for Listen really is your normal output** (it was silence), the Listen menu marks multichannel devices,
  and "None" is back.
- **A warning when OBS records your headphones** (its Desktop Audio): your stream would hear your channels twice.
- **Smoothness** in Settings › Appearance: Light, Smooth (the default, 30 frames a second) or Max.
- Fewer helper processes, a quieter log, and the bug report names hidden devices.

0.14.0-beta.2:

- **The dials no longer froze** after adding or deleting a channel; an app or a device can be removed from a channel again;
  a level can be typed into a dial (Enter or a right-click).
- **The Limiter is back** in Master out, which stays in view while the cards scroll; the first-run card is readable; nothing is
  cut off in a small window (at least 1000 × 680).
- **About half the CPU** of beta.1, and no memory left behind by closed windows.

0.14.0-beta.1, the console, a new look for all of Sluice:

- **A card for each channel with a dial for each mix**, Master out down the right, and a strip across the top for your microphone,
  your voice chain and where the mixes go. Listen / Broadcast / Both in the top bar.
- **A tray popover** for while you stream: the microphone, what OBS hears, Hear Broadcast and Mute Broadcast.
- **Six accent colours and sixteen live dial readouts** (Settings > Appearance) replace the skins, layouts and themes.

0.13.1-beta.3:

- **47 fixes from a click-everything pass over beta.2.** Settings switches show what is really on; the Rows view's background
  is no longer black; the Effects window fits a small screen, speaks of the channel it is on and has a Reset for each effect;
  two channels cannot share a name; Ctrl+K finds themes and skins; ticked boxes have a tick; messages point at where things
  are now.

0.13.1-beta.2:

- **The "Play to" devices are hidden** from OBS and apps' sound menus, so OBS cannot record from before your faders by
  mistake (Settings › Audio can show them again). Devices are listed in alphabetical order.
- **The logo's arcs are green** around the blue S again, and the taskbar gets the new icon after an update.
- **Updates must be signed.** Plus: a Restart button after rebuilding the audio engine, Reduce effects in every skin, and one
  Updates box in Settings.

0.13.1-beta.1:

- **The audio is mixed in Rust, without Python,** whenever every effect is one of Sluice's own: no more slow blocks waiting
  for the window. Python takes over only while a VST3 plugin, the Effects window's live view or Measure my room needs it.
- **Device names say which is for OBS:** "Play to Sluice (Game)" to play into, "Sluice (Game) for OBS" to record.
- **A new look:** Sluice blue, a blue "S" logo, seven built-in themes, quieter cards, a clearer tray icon, Lucide icons.
  Glass and Nexus are retired (Nexus's second-screen layout is *Compact list*, Ctrl+3).
- **New screens:** Report a problem (preview, save, copy, private Discord ticket), an update window with *Skip this version*,
  a one-window uninstall, Settings in a clearer order, **Ctrl+K** to search every command, **?** for shortcuts, and a short tour
  for new installs.
- **Signed updates:** releases are signed, and a release with a wrong signature is refused.
- **0.12.7's fix:** Sluice's own fonts for the whole window, so text is the same width on every computer.

The full list, and every earlier version, is in [CHANGELOG.md](CHANGELOG.md) (also under *Help (?) › What's new*).

## Status: please read

Sluice is in beta: every 0.x version is. The mixing engine, effects, routing, PulseAudio control and the interface are
covered by more than 1,100 automated tests, run on Python 3.10 to 3.14, and the interface is screenshotted
for this page. On CachyOS (PipeWire, Elgato Wave XLR Pro) these have been confirmed by hand: the microphone, **Sluice (Mic)** and
**Sluice (Broadcast)** in OBS, Hear Broadcast, the faders, Steam game detection and routing (Counter-Strike 2 through
Proton), the Rust audio engine, starting from the applications menu, installing from a release zip and updating from inside
Sluice. Not yet confirmed on real hardware: controller support, VST3 plugins, recording devices for channels other than
Mic, and every distribution other than Arch. If something does not work, use **Help (?) › Report a problem** (or
`sluice --report`) and send the file: see *Logs and bug reports* below.

## Install

Sluice needs a Linux desktop that runs **PipeWire** (with its PulseAudio and JACK parts) and Python 3.10 or newer.
Most current distributions qualify. It does **not** work on systems that still use plain PulseAudio, or on Alpine
and other musl-based systems (the Python audio packages have no wheels for them).

### The easiest way: one command

Open a terminal and paste this line:

```bash
curl -fsSL https://raw.githubusercontent.com/Matt-B-007/Sluice/main/get.sh | bash
```

(It is a bash script, so it is piped to `bash`: the one exception to the House Standard's `| sh`, written down here as the
standard asks. The line above works in fish, zsh and bash alike.) Options go after `bash -s --`: `--beta`, `--version 0.13.1`,
`--no-launch` (do not start Sluice at the end), `--from-source` (the newest code on the main branch instead of a release; it
has no checksum) and `--uninstall` (remove Sluice).

It finds the newest release on GitHub, downloads its zip, checks it against the release's `.sha256` file (and stops if
they do not match), installs it with `install.sh` (below) and deletes the download. It shows the package command for your
distribution and asks before running it. **Run the same line again at any time to update or repair Sluice**; your settings
stay. Add `-s -- --beta` after `bash` for the newest test version, or `-s -- --version 0.12.1` for a particular one.
No `curl`? Use `wget -qO- <the same address> | bash`.

### The two-step way: from the zip

Open the [latest release](https://github.com/Matt-B-007/Sluice/releases) and download the zip named **`sluice-vX.Y.Z.zip`** from the *Assets* list (not the green *Code* button, and not the *Source code* links, which unpack into a differently named folder). Or `git clone` the repository. Unpack it and double-click **Install Sluice** (your file manager may ask whether to trust or run it; it opens a terminal), or:

```bash
unzip sluice-v0.12.2.zip && cd sluice
./install.sh              # shows the package command for your distribution and asks before running it
./install.sh --dry-run    # only shows what it would do
```

`install.sh` never removes packages and never uses root except for the one package
command you approve. It installs Sluice into its own folder, `~/.local/share/sluice/program` (with its own Python
environment and, if Rust is installed, the faster engine), adds Sluice to your applications menu and writes the `sluice`
command in `~/.local/bin`. **Nothing it needs stays in the folder you downloaded**: at the end it offers to delete that
folder (it asks first, and never offers for a git clone), and the zip can go too. From then on everything is done
in the app: updates, going back a version, rebuilding the engine and uninstalling.

Options: `--yes` skips the questions (and keeps the download folder), `--no-system` if you installed the packages yourself,
`--no-desktop` leaves the applications menu alone, `--in-place` installs in the folder itself (for working on Sluice's code).

**Installed before 0.12.0?** Sluice then runs from the folder you downloaded. *Settings > Updates > Move* moves it to its
own folder and deletes that one (your settings stay), restarting by itself; Sluice mentions this once.

### Supported distributions

| Family | System packages |
|---|---|
| Arch, CachyOS, Manjaro, EndeavourOS | `sudo pacman -S --needed python pipewire pipewire-pulse wireplumber pipewire-jack libpulse xcb-util-cursor` |
| Debian, Ubuntu (22.04+), Linux Mint, Pop!_OS | `sudo apt install python3 python3-pip python3-venv pipewire pipewire-pulse wireplumber pipewire-jack pipewire-bin pulseaudio-utils libpulse0 libxcb-cursor0 libgl1 libegl1 libxkbcommon-x11-0 libfontconfig1` |
| Fedora, Nobara | `sudo dnf install python3 python3-pip pipewire pipewire-pulseaudio wireplumber pipewire-jack-audio-connection-kit pipewire-utils pulseaudio-utils pulseaudio-libs xcb-util-cursor mesa-libGL mesa-libEGL libxkbcommon-x11 fontconfig` |
| openSUSE | `sudo zypper install python3 python3-pip pipewire pipewire-pulseaudio wireplumber pipewire-libjack-0_3 pipewire-tools pulseaudio-utils libpulse0 libxcb-cursor0 libGL1 libEGL1 libxkbcommon-x11-0 fontconfig` |

Only the Arch family has been run for real. The others use each distribution's documented package names and are
covered by unit tests, but if one is wrong for your release, tell me with `sluice --report`.
`sluice --diagnose` prints the right command for *your* distribution next to anything that is missing.

#### The setup check

*Settings > Setup check* lists everything Sluice uses from your system: what each part is for, whether Sluice needs it or can do
without it, whether it is here (and why not), and the command that installs it on your distribution, with a **Copy** button.
Sluice never installs anything itself. If a part Sluice needs is missing when it starts, this page opens by itself; an optional part
(KDE's layer-shell and window-system libraries, kwriteconfig6, Rust for the faster engine, pedalboard for VST3 plugins, a system tray)
is mentioned once, the first time it would be used. `sluice --diagnose`, the bug report and `install.sh` read the same list.

| Part | Needed? | What for |
|---|---|---|
| pipewire-pulse | needed | finding apps and devices, moving apps onto channels |
| pipewire-jack | needed | carrying the sound through the channels and mixes |
| pw-link | needed | connecting Sluice to your microphones and outputs |
| KDE layer-shell (LayerShellQt) | optional, Plasma on Wayland | desktop widgets that place themselves and stay on top |
| kwriteconfig6 (KConfig) | optional, Plasma | the KWin rule that keeps widgets on top without layer-shell |
| Rust | optional | the faster audio engine and the steeper high-pass filter |
| pedalboard | optional | VST3 plugins |
| a system tray | optional | keeping Sluice in the tray when its window is closed |

#### Other distributions

You need: PipeWire with `pipewire-pulse` and WirePlumber running as your user, the PipeWire JACK library
(`libjack` from PipeWire, not from jack2), the `pw-link` tool, libpulse, `python3-venv`, and the Qt xcb helper
library (`libxcb-cursor`). Then:

```bash
python3 -m venv .venv && .venv/bin/pip install -e . && .venv/bin/sluice --diagnose
```

#### Debian and Ubuntu: the JACK library

On Debian-family systems PipeWire's JACK library lives outside the default search path, so Python cannot find it.
Sluice notices and restarts itself with the right path (you will see one line about it in the log). If you prefer,
`pw-jack sluice` does the same by hand. This fix is written from the packaging layout and unit-tested, but has not
been run on a real Debian or Ubuntu machine.

#### Arch: the manual way

```bash
pacman -Q pipewire-jack                      # is it installed? read the note below before installing it
sudo pacman -S --needed python pipewire pipewire-pulse wireplumber libpulse xcb-util-cursor
sudo pacman -S --needed pipewire-jack        # only if the line above said it is not installed
python -m venv .venv && source .venv/bin/activate && pip install -e .
sluice --diagnose && sluice --demo && sluice
```

- If `pacman` offers to **remove `jack2`** in order to install `pipewire-jack`, answer **no** and stop: it means
  you use a real JACK server, and Sluice would need a different setup.
- The Python packages (PySide6, pedalboard, numpy) have wheels for recent Python versions on x86_64;
  a brand-new Python can lag (check with `python --version` if `pip install` complains).

## Microphones

The Mic channel starts on **System default**, so it follows whichever microphone your system uses: plug in a headset
that becomes the default and Sluice switches to it within a couple of seconds. Every connected microphone is also
listed in a channel's input menu, and a microphone that appears while Sluice is running is announced in the status
bar. A microphone is only listed if the sound system exposes it as an input: if a USB device shows up as speakers
only, `sluice --diagnose` says which sound-card profile to switch (`pactl set-card-profile ...`).

## What the devices are called

Every virtual device Sluice makes has the channel's name in brackets, so you can tell what you are picking in OBS,
Discord or a game's settings. They are listed in alphabetical order.

| Where you see it | Name | What it is |
|---|---|---|
| OBS *Audio Output Capture* | **Sluice (Game) for OBS**, **Sluice (Broadcast) for OBS**, ... | one channel, or the whole stream mix, after your Broadcast faders and mutes |
| OBS *Audio Input Capture*, Discord *input*, any *microphone* list | **Sluice (Broadcast)** | the stream mix: what your audience hears |
| The same lists | **Sluice (Mic)** | your microphone after its effects: gate, EQ, compressor, limiter |
| The same lists | **Sluice (Game)**, **Sluice (Music)**, ... | just that one channel, for its own track (every channel has one from the start) |
| Nowhere (hidden) | **Play to Sluice (Game)**, ... | where a channel's apps play in; Sluice puts each app there itself |

In OBS, pick a name **with "for OBS"** (Audio Output Capture) or the plain **Sluice (Game)** (Audio Input Capture).

**The "Play to" devices are hidden** (0.13.1-beta.2): OBS, apps' own sound menus and the desktop's sound settings do not list
them, because they carry the sound from before every fader: recorded in OBS, your Broadcast faders and mutes would not
reach it. Sluice moves each app onto its channel with PipeWire's own routing, and when Sluice quits the apps go back to your
normal output. To pick one by hand inside an app (Discord's output menu, say), turn on *Settings › Audio › Show the "Play
to" devices in apps' own sound settings*. (Sluice cannot steer OBS itself: OBS keeps each source on the device it was
given, so the names do the steering, and Sluice warns if a source records from before your faders.) Until 0.13.1 the names
were *Sluice (Game) output*, *Sluice (Game) recording feed* and *Sluice (Broadcast) feed*; OBS sources set up with those
keep working, because OBS remembers the device itself, not its name. Renaming a channel renames its devices.

## Starting Sluice from the desktop

`install.sh` adds Sluice to the applications menu (since 0.12.0; `--no-desktop` skips it). To add it later, use
*Settings > Startup and background > Add Sluice to the applications menu* or run `sluice --install-desktop`. It writes a
launcher and an icon into your own folders (`~/.local/share/applications` and `~/.local/share/icons`), and nothing needs
root. Then search for **Sluice** in your launcher. `sluice --uninstall-desktop` removes both again.

**If clicking it does nothing:** the menu entry has no terminal, so any error would vanish. Sluice's launcher keeps
them in `~/.local/state/sluice/launcher.log`; read the last lines (`tail -20 ~/.local/state/sluice/launcher.log`). The most
common causes are a Sluice already running (look for the window on another workspace, or run `sluice --cleanup`) and a
launcher left from an older version or a deleted folder: run `sluice --diagnose`, which checks the launcher, then
`sluice --install-desktop` again.

## Saving

Your layout (channels, levels, effects, devices) saves itself a few seconds after every change, and again when you
quit, so a crash or a power cut loses almost nothing. *Settings › Advanced › Save* saves right now. *Settings › Advanced › Import*
is the one exception: after an import, Sluice keeps the imported file until you save or restart.

**Earlier versions.** Before a save replaces the settings file, Sluice keeps the old one in
`~/.config/sluice/backups/`, at most one new version every 15 minutes and only if something actually changed. It keeps
the **last 5** and deletes older ones by itself. *Settings › Advanced › Restore earlier settings* lists them by time and number of
channels; choosing one makes it the saved settings (your current ones go to `config.before-import.json`) and takes
effect the next time Sluice starts. *Settings › Advanced › Export* never makes backups.

## Running in the background

*Settings > Startup and background* holds both choices in one place.

**When I close the window:** **Quit Sluice** (the default; the virtual devices are removed and your apps go back to your normal
output), **Keep running in the taskbar**, so the mixer keeps working while the window is out of the way (click it in the
taskbar to bring it back), or **Keep running in the tray**. In tray mode Sluice puts an icon in the system tray; closing *or
minimizing* the window hides it there, and a click on the icon shows or hides the window. Starting Sluice a second time also
brings the window back. *☰ › Quit* (Ctrl+Q) always quits. If your desktop has no system tray (some GNOME setups need an
extension for it), the menu says so and Sluice minimizes to the taskbar instead, so the window can never get lost. The tray was tested with a simulated tray only, not on a real KDE or GNOME desktop.

**The tray icon shows what is going on.** It is the Sluice logo; while you talk its ring closes in a lighter teal
(it follows your microphone after its effects, so a closed Noise Gate stays dark), and while your microphone is muted the logo fades, its ring turns red and a
red badge appears. A right-click offers *Show/Hide Sluice*, *Mute my microphone*, *Mute Listen*, *Mute Broadcast*, *Hear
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
30 seconds for PipeWire, so it does not fall back to demo mode because the sound system was a moment late. Starting
Sluice again while it is already running (from the menu, or at login) simply brings the open window to the front.
The choice is a file in `~/.config/autostart/`, which any desktop's start-up settings can also show and remove.

## First run, step by step

1. Start `sluice`. In the **Listen** mix, pick your headphones in the device list (or leave *Default*).
2. **Mic** channel: it already uses your default microphone and already has the recommended voice chain (open
   *Effects* to see or change it). Its Listen mute is on so you do not hear yourself. Open *Effects > Noise Gate* and
   press **Measure my room...** once, with your usual background noise on and while you stay quiet: it sets the gate for
   your room and microphone (see *Effects* below).
3. Play some music. It appears in **Playing now**. Click it and choose **Music**. (Or on the Music channel:
   *+ Add device or app > App or game*.) From then on that app always goes to the Music channel,
   even after a restart.
4. Lower **Music** in the *Broadcast* column only (turn **LINK** off first) and your audience hears it quietly
   while you hear it at full volume.
5. In OBS add an *Audio Input Capture* and choose **Sluice (Broadcast)** (everything your audience should hear), or
   **Sluice (Mic)** (just your microphone, with its effects).

Apps that are not on any channel keep playing straight to your default output, as usual.

## Testing it safely

Sluice does not edit your PipeWire or WirePlumber configuration and does not change your default devices.
Its only files are its settings (`~/.config/sluice/config.json` and the backups beside it, plus `controls.json`, `presets.json` and a small `last_version` note there), its logs, a lock file, and,
only if you ask for them, the applications-menu launcher and the start-at-login entry. While it runs it
adds virtual devices called `sluice_*`, makes connections it owns, and moves **only the apps you assign** to a
channel. Everything is removed when it quits.

A careful first run:

1. `sluice --demo` first: it touches no audio at all.
2. Turn your system volume down (about 30%) and use headphones, not speakers, so a mistake cannot become
   loud feedback. Note your defaults if you like: `pactl get-default-sink` and `pactl get-default-source`.
3. Start `sluice` and change nothing. Your audio should sound exactly as before. Check the connections exist:
   `pw-link -l | grep sluice`.
4. Assign **one** app (click it in *Playing now*). Confirm it moves, then remove it with the x on its chip and
   confirm it goes back to your normal output.
5. Only then try the microphone and OBS.

To watch what it is doing while you test: `tail -f ~/.local/state/sluice/sluice.log`.

## Undoing everything

- **Close Sluice** (the window, or Ctrl+C in its terminal). It removes its devices and connections itself.
  If an app you had assigned is silent afterwards, restart that app (some apps remember their last output).
- **After a crash**, leftover virtual devices are removed on the next start, or at once with `sluice --cleanup`.
  `sluice --cleanup` also removes devices left behind by the old name (pwmix).
- **Audio still odd?** `systemctl --user restart pipewire pipewire-pulse wireplumber` resets PipeWire's running
  state (all audio is interrupted for a moment; none of your files are touched).
- **Uninstall:** *Settings › About & uninstall* or `./uninstall.sh` (see *Uninstalling* below). It removes everything Sluice put on your computer and tells you when nothing is left.

## The menus

The ☰ button at the top left opens one panel. At the top right are the update button (only when there is an update), **Help
(?)** and the **Settings** gear. Everything works from the keyboard (the arrow keys or Tab to move, Enter or Space to use,
Escape to close), and **Ctrl+K** searches every command Sluice has: type a few letters ("mute mic", "accent") and press Enter.
**?** opens the keyboard shortcuts.

| Where | What is in it |
|---|---|
| **☰ panel** | Three tiles: Mute my mic (Ctrl+M), Add channel (Ctrl+N), Refresh (F5). *Quick mutes:* Listen (Ctrl+Shift+L), Broadcast (Ctrl+Shift+B), Hear Broadcast (Ctrl+H). *Mixer and desktop:* Desktop widgets, Show or hide my widgets (Ctrl+Shift+W), Recording mix, Recording devices for OBS, Full screen (F11), Hide to tray (Ctrl+W). *Help* items. At the bottom: Settings… (Ctrl+,) and Quit (Ctrl+Q) |
| **Help (?)** | Report a problem, What's new, Keyboard shortcuts (F1 or ?), Show the tour, About Sluice; then I heard a glitch (Ctrl+Shift+G), the Discord and the GitHub page |
| **Settings** (the gear, Ctrl+,) | *General* (startup and background), *Appearance* (the accent colour, the dial readout, reduce effects, how levels are shown), *Updates* (look once a day, update automatically, check now, which versions, go back a version), *Privacy* (what Sluice keeps and sends: nothing unless you choose), *Audio* (the buffer, the devices), *Controllers* (MIDI and Stream Deck), *Setup check* (what Sluice uses from your system and the command that installs it), *Advanced* (backup and reset, the audio engine) and *About & uninstall* (the version, the links, and the red Uninstall box, last) |

Settings are saved automatically a few seconds after every change and when you quit (see *Saving*). **Import settings** checks the file, keeps your current settings as
`config.before-import.json`, and takes effect the next time Sluice starts; quitting does not overwrite the imported file.

## Uninstalling

*Settings › About & uninstall › Uninstall* (or `sluice --uninstall`, or `./uninstall.sh`) opens one window that lists exactly
what it will remove: the launcher and apps-menu entry, autostart, the `sluice` command, Sluice's virtual devices, and the
install folder (`~/.local/share/sluice`). **Your settings and logs are kept** unless you tick *Also delete my settings and
logs*. *Also clear download caches* (pip and cargo) is off by default, because other programs share them. If the install folder
is a git clone, Sluice asks whether to delete the `.git` folder too. Sluice closes, removes itself a moment later, checks that
nothing was missed and says so in a notification. What stays: system packages you installed (PipeWire, the JACK library),
shared caches, and files Sluice did not create.
From a terminal, in the install folder: `./uninstall.sh [--keep-settings] [--clear-caches] [--remove-git-folder] [--dry-run] [--yes]`
(`--dry-run` only lists, `--yes` does not ask).

## Desktop widgets

*Settings › Appearance › Desktop widgets* puts small windows on your desktop, so the big window can stay closed: a microphone mute button, a volume dial
for each mix, a list of every channel, one mix (its slider, Mute and the Limiter) or one channel (a slider and a mute for each mix).
Drag a widget by its edge to move it; drag or scroll a slider to change a level; right-click for its menu. Widgets snap to the screen's
edges and to each other, and remember where they were on each screen. They follow the window's look and accent colour.

**KDE Plasma on Wayland.** Wayland does not let an ordinary window place itself, and "keep on top" is only a request there. Sluice uses
KDE's own layer-shell (the way Plasma's panels and widgets are made) when the `layer-shell-qt` package is installed, which it usually is
with Plasma 6: then widgets go where you drop them, stay on their screen, stay on top and never take the keyboard from your game. Without
it they are ordinary windows; right-click one and choose *Keep widgets on top on KDE…* and Sluice adds a KWin window rule that keeps them
on top. *Help (?) › Report a problem* says which of the two your widgets use, and why. On X11 desktops widgets place themselves and stay on
top without either.

**Moving widgets.** Drag a widget by any part that is not a slider or a button (the pointer shows an open hand). It snaps to the screen's
edges and to other widgets when you let go. *Ctrl+Shift+W* puts all your widgets away and brings the same ones back, even after a restart.

**Taskbar and tray.** With *When I close the window: keep running in the tray*, minimizing Sluice hides it into the tray too. On Wayland
the desktop never tells an app it was minimized, so Sluice watches for KWin suspending the window instead; *Ctrl+W* (or *Hide to tray* in
the ☰ panel) always works. Desktop widgets stay out of the taskbar and Alt-Tab.

## Appearance

Sluice has one look, the console. *Settings › Appearance* has its choices:

- **Accent colour**: Plasma (violet, the default), Arc (cyan), Nebula (pink), Toxic (lime), Solar (yellow) or Chrome (silver).
  The colours that mean something never change: Listen blue, Broadcast orange, muted red, live green.
- **Dial readout**: the small live display under the number in every dial, sixteen styles from pulse bars to a turning atom. One
  on every channel, each channel its own, or *Auto by type* (a heartbeat for voices, warp rings for games, a spectrum for music).
- **Reduce effects**: no glow, grid, scan lines or turning rings, and the readouts hold still.

The Recording mix, when you add it, is mint green. The dials: drag up or down (Shift: finer), or select one and use the mouse
wheel or the arrow keys; Home or a double-click puts it back to 0 dB; Enter or a right-click lets you type a level. The window is
at least 1000 × 680 pixels.

The skins (Calm, Tile), the layouts (Columns, Rows, the compact list) and the themes of 0.13 were replaced by these in 0.14.0.

## Dropouts

The status bar counts *dropouts*: moments when the audio could not keep up, which sound like a click or a gap. A few while Sluice starts or while
you add effects are normal and are not counted. If the number keeps climbing, choose a larger buffer in *Settings > Audio*, close heavy plugins,
or check that nothing else is hogging the CPU.

A dropout (an "xrun") means the audio was late once. Any program can cause one, not only Sluice. After three or more,
the status bar says whether Sluice's own processing was close to the time it has ("mostly Sluice") or not ("mostly
elsewhere"). To see who is responsible, run `pw-top` in a terminal while it happens, or raise the buffer in *Settings > Audio*
to Large (1024 frames). *Save bug report* includes the PipeWire buffer settings and a `pw-top` snapshot that lists the
programs with dropouts first, plus the CPU and USB details that often explain a USB audio interface that drops out.

## OBS levels

Leave the OBS faders for Sluice's devices at 0 dB and do the mixing in Sluice. Changing a fader in OBS lowers what is recorded without
lowering what you hear, and it is easy to forget it is there.

## Check my voice level

On the Noise Gate and Compressor pages, **Check my voice level...** listens while you talk normally for a few seconds and
tells you whether to raise or lower the microphone, keeping peaks under -3 dB. It can apply the change with the channel's
Gain effect. A Compressor whose threshold is above your voice shows "not doing anything right now" under its controls.

## Version and updates

The version is in the window title, at the right of the status bar and in **Help (?) › About Sluice**. Please include it
in bug reports. **Settings > Updates > Check for updates now** runs when you click it: it asks GitHub for the newest release
on your channel and tells you whether yours is current. If a newer one exists it shows **what that version
changes** (its release notes) with an **Update now** button and a button to open the download page. Nothing is sent
except that request. For a different release feed, set `SLUICE_UPDATE_URL`.

**Update now** downloads the release zip and its `.sha256` file from github.com over https and stops unless they match,
unpacks it into a `.update` folder inside the Sluice folder, starts the new code once to see that it loads, and then
asks you to restart. *Later* installs it the next time you close Sluice; Sluice never swaps its own files while it runs.
The old files are kept in `.previous`, and **Settings > Updates > Go back to the previous version** (or `sluice --rollback`) restores
them. Your settings and `.venv` are not touched; if the new version needs another Python package, it is installed first,
and nothing changes if that fails. The checksum catches a damaged or cut-off download; it cannot catch a release that was
tampered with on GitHub itself. A copy that is a git checkout (update it with `git pull`) or sits in a folder Sluice
cannot write to is never changed by the updater, and versions before 0.9.1 cannot update themselves: install 0.9.1 from the
zip once.

**Stable or Beta** (since 0.12.2): *Settings > Updates > Which versions* chooses what Sluice looks for. **Stable** (the
default) gets only tested releases. **Beta** also gets test versions (pre-releases such as `0.13.0-beta.1`) before they are
released. Switching from Beta back to Stable while running a test version asks whether to **go to the latest stable now**
(an older version number, but tested) or **stay until stable is newer**, when the normal update simply carries on.

**Settings > Updates > Update automatically when a new version is found** is off by default. When it is on, Sluice asks GitHub once,
20 seconds after it starts, and downloads and checks a newer version in the background; it is installed when you close
Sluice, never while you are in a call or a game.

**After an update**, Sluice shows what is new in the version you now have, once (a brand-new install is not shown it, and
a start minimized at login waits until you open the window). **Help (?) › What's new** shows it again. The
notes come from `CHANGELOG.md`, which is also what the GitHub release page shows.

When you remove an app from a channel it goes back to playing straight to your normal output, outside the mixer, so
you will still hear it. To silence an app in the mix instead, keep it on its channel and mute the channel.

## Logs and bug reports

| File | Contents |
|---|---|
| `~/.local/state/sluice/sluice.log` | startup, devices found, connections made, apps moved, warnings and errors. Rotates at 512 KB and keeps 3 old copies. |
| `~/.local/state/sluice/crash.log` | a Python traceback if Sluice itself crashes natively, for example inside a VST3 plugin. Each run adds a dated line, so a trace belongs to the session above it. |
| `~/.local/state/sluice/running` | exists while Sluice runs; if it is still there at the next start, the last run did not end normally and Sluice logs a warning |

Normal runs log the important events. `sluice --debug` also logs every connection and command, and prints them in
the terminal: use it when something does not connect. Nothing is ever logged from the audio thread.

**To report a bug:** use **Help > Save bug report...** in the window, or run `sluice --report`. The file has the
self-check results, versions, Sluice's devices and connections, your settings, CPU and USB details, how much CPU and memory
Sluice itself uses (see below), and this session's log (with the end of the one before it). It
contains device names, app names and plugin paths, so look it over before sharing. Please also say what you did,
what you expected, and what happened (silence, crackling, the wrong output...). If a plugin crashed it, send
`crash.log` too. **File > Open folder > Logs** opens the folder.

**Sluice's own efficiency.** The first lines of the report carry a one-line summary (for example *Efficiency: CPU 1.2% of one core
on average, RAM 180 MB (peak 210), audio load 4% average, 18% worst, no flags.*) and a section further down gives the detail: CPU
(a percent of one core, the audio thread and helper programs included) with the window open and with it hidden, memory now and at its peak, how much of
each audio block Sluice's own processing uses, how many meter updates a second it makes, where the CPU went (the window, the audio callback,
other threads and helper programs) with the threads listed by name, the last few calls to the audio server, how often it starts a helper program
(`pw-link`, to read and make connections) and what those cost, and which features were on (counts only:
no device, app or channel names, and no audio). *Flags* name anything that looks wasteful, such as a hidden window using CPU,
memory that keeps growing, or the Rust engine not being in use. A running Sluice keeps this in memory and saves a small snapshot
once a minute and when it quits, so `sluice --report` from a terminal can show it too. The time each single effect takes is not
measured: that would put a clock on the audio thread.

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
program (`~/.local/share/sluice/program/.venv/bin/sluice`, or `~/.local/bin/sluice`), because a Stream Deck app may not
search your `PATH`:

```bash
~/.local/bin/sluice ctl mute mic                                  # toggle Mic mute (both mixes)
~/.local/bin/sluice ctl mute music --mix listen                   # toggle Music in Listen only
~/.local/bin/sluice ctl level music --mix listen --step=-2        # 2 dB quieter (use --step=2 for louder)
~/.local/bin/sluice ctl level game --set -10                      # set to exactly -10 dB
~/.local/bin/sluice ctl master broadcast --step=-3                # the Broadcast master
~/.local/bin/sluice ctl master-mute broadcast on                  # on, off or toggle
~/.local/bin/sluice ctl assign firefox music                      # send an app to a channel ('none' releases it)
~/.local/bin/sluice ctl mic-mute toggle                           # mute every microphone, Sluice (Mic) included (on, off, toggle)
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

**MIDI faders, knobs and pads.** Open **Settings > Controllers > Set up controllers**, choose what the control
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

Built-in effects always run in this order, which is the usual order for a voice, and you cannot put them out of it:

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
   needs a few seconds after it starts. It cannot tell a TV or other people talking from you.
5. **Noise Gate** (threshold -40 dB, depth 24 dB, attack 2 ms, hold 120 ms, release 150 ms): quiets the room between
   words. It listens to both channels together, opens at the threshold and closes only 4 dB below it (so a voice hovering
   near the threshold does not make it flutter), stays open for the hold time after you stop (so word endings are not
   cut), then turns the room down by the depth.
6. **3-Band EQ**: a small cut around 250 Hz (the "boom" an echoing room adds), a slight cut below 120 Hz and a
   little air above 10 kHz.
7. **Compressor** (3:1, threshold -18 dB, attack 10 ms, release 100 ms, a 6 dB soft knee): takes a few dB off the loud
   parts so you stay even; 2 dB of makeup gain brings the level back up. Left and right are turned down together, so a
   sound stays where it was between them.
8. **Limiter** (ceiling -2 dB): catches the occasional shout. Nothing gets past the ceiling, and it adds no gain of its
   own. Each mix's own limiter sits at -1 dB, so a voice that was limited here is not limited a second time.

The gate, the compressor and the limiter are one Python implementation used with or without the Rust engine (0.12.0), so
they sound the same either way.

**These defaults are built for a noisy, echoing room** (an air conditioner or fan, a TV, road noise, bare walls), not a
studio. They were compared against the older defaults on a simulated room (`python tools/tune_room.py` repeats the
test): the old gate, at -45 dB, never closed in a room that noisy, while the new one quiets the noise between words
by about 15 dB in a typical room and more with a quiet mic (but hardly at all in a very noisy room or with a hot mic: see *Measure my room* below). Two honest limits:

- **Software cannot fully remove noise or echo that happens while you are talking.** The gate quiets the room
  *between* words. The Echo Reducer and Noise Reducer work while you talk, but only modestly: on simulated noisy,
  echoing rooms the pair made the voice cleaner by about 0.5 to 3.5 dB (`python tools/tune_reducers.py` repeats the test, with
  computer-made speech, so judge by ear as well), most for a fan, air conditioner or road noise and least for a TV, which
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
A new install puts this chain on the Mic channel, set to *Room: Normal* and *Voice style: Natural* (below). Settings
you already have are kept when you update. VST3 plugins can be moved up and down with the arrows and are never reordered.

**Room and Voice style.** The left side of the Effects window has two rows of choices. *Room* is about the space around
you and only sets the two reducers: **Quiet** (both off, no extra delay), **Normal** (the values above), **Noisy** (echo
time 0.8 s, 12 dB and 18 dB) and **Very noisy** (1.0 s, 15 dB and 22 dB, with some risk of a thin voice). *Voice style*
is about how you want to sound and only sets the High-pass, EQ, Compressor and Limiter: **Natural** (the starting
choice: sounds like you, only tidier), **Broadcast** (warm, full and even), **Game chat** (clear and punchy, so
teammates hear every word over the game) and **Recording** (close to the raw microphone, with room left to edit later).
Each effect belongs to one row, so the two never fight, and neither sets the gate threshold or the Gain, because those
depend on your microphone. The choice that matches has a check mark; if you move any value, even by 0.01, it says
"(changed)" and shows **Reset**. Picking a choice adds any of its effects the channel does not have yet, in the usual
order. The voice styles were tuned by ear and by listening tests on real speech, not measured, so judge them by ear.

**My presets** keeps your own settings in `presets.json` beside your settings file. *Save as my preset* is always
available, and a personal preset also keeps the gate threshold and Gain. **Hear my original microphone** turns the whole
chain off so you can compare with and without; it is not saved. On the reducers' pages, *Compare* switches both reducers
off and on, and a line shows how much each is turning your voice's frequencies down right now. The two reducers are
processed together in one pass when they are next to each other (they are), which gives the 16 ms of delay.
If the microphone itself stays quiet while the window is open, Sluice offers *Check my voice level*.

**Measure my room.** (When you accept the result, the Noise Reducer on the same channel also starts from the noise it heard, and the matching *Room* choice is selected.) Select *Noise Gate* in the Effects window and press **Measure my room...**. Leave your usual
background noise on (the fan, the air conditioner, the TV), stay quiet for 5 seconds, and Sluice listens to the
microphone, looks at how loud the room's noise gets, and offers a threshold just above it (4 dB over the loud end of the
noise). In the six simulated rooms (`python tools/tune_room.py` repeats it) the threshold it set cut steady noise by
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

*Mixer > Recording devices for OBS* (or a channel's **⋮** menu > *Also offer as its own input*) offers the channel as an extra
microphone called **Sluice (Mic)**, **Sluice (Game)** and so on. In OBS add one *Audio Input
Capture* per channel and pick the matching device, then record them as separate tracks.

Each one carries only that channel, after its effects. It deliberately ignores the channel's faders and mute buttons,
so what you record does not change when you adjust the live mix. Mute it in OBS if you need to. The devices exist only
while Sluice is running and are removed when it quits.

## Faders and meters

The fader has more travel where you actually mix: 0 dB sits three quarters of the way up, -20 dB about a third of the
way up, and the top goes to +12 dB. The wheel moves 1 dB per step and double-click returns to 0 dB. Meters show the peak
level on a 60 dB scale; the bar falls back at about 20 dB a second and a thin line holds the highest recent peak for a
moment.

## VST3 plugins

*Effects > Add > VST3 plugin* lists plugins found in `~/.vst3`, `/usr/lib/vst3`, `/usr/lib64/vst3`, `/usr/local/lib/vst3`, the folders in
the `VST3_PATH` environment variable, and any folder you add yourself (the *Where does Sluice look?* button in that
list, or *Browse*). On Linux a VST3 is a folder ending in `.vst3`. Sliders for the plugin's parameters are shown, and
*Open plugin window* shows its own interface. Plugin settings are saved with your layout.
A plugin that fails to load is shown with a warning and skipped, so it cannot silence the channel; a plugin
that crashes while running is switched off automatically.

**REAPER and its plugins.** Sluice loads *Linux* VST3 plugins. Cockos's ReaPlugs (ReaEQ, ReaComp and so on) are
published for Windows (and so WINE) as VST2; I found no native Linux VST3 build of them, so they will not load
here. Plugins made for Windows can sometimes be run through *yabridge*, which creates Linux `.vst3` folders; point
Sluice at the folder yabridge writes to (usually `~/.vst3/yabridge`). That route is untested. LSP Plugins, for example, publishes Linux VST3 builds (I have not tried them with Sluice).

## How it works

```
 capture devices ---------------\
                                 >-- sluice:in_<channel> -- effects --+-- Listen mix    --> headphones
 apps -> "Play to Sluice (<channel>)" /  (pipewire-jack client)          +-- Broadcast mix --> Sluice (Broadcast) for OBS
        (its monitor is linked in)                                                          |
                                                          apps record "Sluice (Broadcast)" <-'
```

| Piece | Done with |
|---|---|
| Mixing, effects, VST3 hosting | a JACK client (`sluice`) on pipewire-jack; numpy + [pedalboard](https://github.com/spotify/pedalboard) |
| One virtual device per channel, the Broadcast mix and its microphone | `module-null-sink` / `module-remap-source` through pipewire-pulse |
| Which app goes to which channel | Sluice moves the app's playback stream onto the channel's virtual device |
| Connections | `pw-link`; Sluice only ever removes links it made itself |

Everything Sluice creates is named `sluice_*` or `sluice:*` and is removed when it quits. Virtual devices left
behind by a crash are cleaned up on the next start, or with `sluice --cleanup`.

## Known limitations

- **Python in the audio path.** It works at 512-frame blocks (about 10 ms). If you hear crackles, watch the
  *dropouts* counter in the status bar, close CPU-heavy apps, or raise the quantum
  (`PIPEWIRE_LATENCY=1024/48000 sluice`). Heavy VST3 chains cost more.
- Sluice asks PipeWire for ~10 ms blocks (`PIPEWIRE_LATENCY`), which applies to the whole graph while it runs.
- Added latency is about two blocks, fine for streaming, noticeable if you monitor your own mic through it.
- The mix limiter is a simple peak limiter; there is no lookahead, so very large overloads sound harsh.
- Renaming a channel briefly re-creates its virtual device.
- The installed-programs list reads the desktop-entry files, Steam's game manifests, and the game lists of Lutris,
  Heroic/Epic (legendary) and Bottles. **The Lutris, Epic and Bottles readers were written from the launchers'
  file formats and tested only on files made in those formats, not with the real launchers**; Heroic's GOG games and
  other launchers are not listed: type the name in the *App or game* search, or use the *Playing now* bar for those.
  A program is recognised by its binary, its app name or (Steam) its game id; Windows programs run through Wine or
  Proton (named like `cs2.exe`) match with or without the `.exe`. If one does not move, check the names in the log
  (`moved ...` lines) and add it by name.
- Meters show peaks per channel (after effects and fader), not per source.
- Two mixes (Listen and Broadcast), or three with *Add a recording mix* on the Broadcast card, which needs a restart of Sluice.
- **Chat is muted on Broadcast by default.** If a voice-chat app (Discord, etc.) plays into *Chat* and records from
  *Sluice (Broadcast)*, un-muting Chat on Broadcast would send people their own voice back to them.
- **Mute and push-to-talk.** *Mute my microphone* (button, Ctrl+M) works inside the Sluice window. A key that works
  while a game has focus must come from your desktop: bind `sluice ctl mic-mute toggle` (see *Controllers*). Real
  push-to-talk (open only while a key is held) needs a desktop that can run a command on key press *and* on release:
  sway (`bindsym` and `bindsym --release`) and Hyprland (`bind` and `bindr`) can; KDE and GNOME shortcuts cannot. Bind
  the press to `sluice ctl mic-mute off` and the release to `sluice ctl mic-mute on`, and start Sluice muted with
  `sluice ctl mic-mute on` in your login script. This has not been tried on a real desktop.
- **Bluetooth headsets:** if the headset switches profile (music vs. call quality) the device is re-created and
  Sluice re-links it within a couple of seconds; expect a short gap.
- If PipeWire is **restarted** while Sluice runs, Sluice notices, waits up to 3 minutes for it to come back, saves your
  settings and starts itself again (the window closes and reopens). This is tested with simulated failures only, not
  with a real PipeWire restart. If only pipewire-pulse is restarted, restart Sluice by hand.
- Sluice puts apps back on your normal output when it quits. If WirePlumber keeps moving an app away from its
  channel, Sluice notices, leaves that app alone for a minute and says so in the status bar and log.

## Troubleshooting

```bash
sluice --diagnose                    # checks Python deps, pipewire-pulse, pipewire-jack, pw-link, sound card inputs, VST3 folders
sluice --debug                       # log every connection and command
sluice --report                      # save a bug report file (also in the Help menu)
sluice --cleanup                     # remove virtual devices a crash left behind
sluice --reset                       # ignore the saved layout
pw-link -l | grep -A2 sluice         # are the connections there?
pactl list short sinks | grep sluice # are the virtual devices there?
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
memory, most of it Qt, numpy and the effects engine. Meters stop redrawing when the window is minimised or hidden, a
channel with no sound for 6 seconds stops running its effects, and the controller reader sleeps unless a controller is
plugged in.
What you can tune: the buffer in *Settings > Audio* (larger = lighter on the CPU, a little more delay; 512 is the default, 1024
is fine for listening only), fewer effects on channels you do not use, and VST3 plugins, which are the usual heavy part.
Background work is a 2-second device check and a 0.5-second rules check; the connections are checked when PipeWire reports a change (one `pw-link --monitor` runs alongside), and once a minute in case one was missed.

## Development

`pip install -e ".[dev]"`, then `pytest` (no audio server needed). How the code is laid out, how to run it in demo mode and how to publish a
release are in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md); the optional Rust engine is in [docs/RUST.md](docs/RUST.md).

## Roadmap

A gate and reducers that keep adjusting themselves while you play (today *Measure my room* is a one-time
measurement), a global hotkey inside Sluice itself (Wayland has no standard way yet), per-app volume inside a channel,
a de-esser, auto-assigning apps by rules, and an AUR package (so it installs like any other app).

## Name

Sluice was called pwmix while it was being built. On first start it copies your settings (channels, effects and
controller bindings) from `~/.config/pwmix` if there are no Sluice settings yet; the old folder is left alone. The
virtual devices now start with `Sluice` and `sluice_`, so choose **Sluice (Broadcast)** again in OBS or Discord.

## License and notices

GPL-3.0-or-later. See `LICENSE`. pedalboard is GPLv3 as well, which is why Sluice uses the same license.

The S in the logo is the letter from the font [Inter](https://rsms.me/inter/) Bold, converted to a shape. Inter is licensed under the SIL Open Font License 1.1, which allows this.

Sluice is an independent project. It is written from scratch, contains no code or artwork from other mixer
applications, and is not affiliated with or endorsed by any other audio-software vendor.

VST is a registered trademark of Steinberg Media Technologies GmbH. It is used here only to say which
plugin format Sluice can load. PipeWire, JACK, PulseAudio and other names belong to their respective projects.
