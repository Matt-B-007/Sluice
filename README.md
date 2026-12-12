# Sluice

An open-source virtual audio mixer for Linux (PipeWire). Put your mic, games, music and chat on separate
**channels**, decide what *you* hear and what your *audience* hears, and clean up your voice with built-in effects.


![Sluice main window, demo mode, the Console look](docs/screenshot.png)

![The same in the Glass look, over the Vivid background](docs/glass.jpg)

> **Beta, on its way to 1.0.** Sluice works on the system it was developed on (CachyOS, PipeWire, an Elgato Wave XLR Pro)
> and has automated tests, but it has had little testing elsewhere: [help test it](docs/TESTING.md). Please report
> problems: run `sluice --report` and open an [issue](https://github.com/Matt-B-007/Sluice/issues) with the file. The newest version is on the
> [releases page](https://github.com/Matt-B-007/Sluice/releases).
>
> **Questions, chat or a problem you are not sure is a bug?** Join the [Discord server](https://discord.gg/awDvJ5Vj2S)
> and use the Sluice support forum. Please do not post the `sluice --report` file there: it contains device and app
> names, so offer it in a private ticket instead.

## What it does

- **Channels** (a new install starts with Mic, Desktop, Browser, Game, Chat, Music and System; add as many more as you like). Each
  channel has a list of **sources**: capture devices (microphones, capture cards) and **apps**. Every app plays on **Desktop**
  until you put it on a channel of its own. A channel's **⋯** menu has *Inputs…* (every microphone and input, and the
  sound playing on any output device, for example to bring in a second headset) and *Apps…*: a search, filters (All, Playing now,
  Games, Installed) and sections for the apps on this channel, the ones playing now, your games and everything else
  installed, each with **Add**, or **Move here** when it plays on another channel; a program that is not listed can be
  added by typing its name. Steam games are found in all your Steam libraries
  and recognised by their game id, so they work through Proton and before the game has started. *+ Add a channel* makes
  a new one.
- **Two mixes**: *Listen* (what you hear, to your headphones) and *Broadcast* (what your audience hears). Every
  channel has its own fader and mute for each, so you can listen to music that never reaches the stream.
  **Link** moves both together. Each channel card has a dial for each mix: Listen is always blue and Broadcast always orange,
  so you can tell them apart at a glance.
- **Broadcast as a microphone**: the Broadcast mix appears as a device called **Sluice: Broadcast**.
  Pick it as the audio source in OBS, Zoom, a browser, anything.
- **Sluice is your default output and microphone while it runs**: **Sluice: Desktop** and **Sluice: Mic** (your microphone
  after its effects), so every app goes through Sluice and Discord and games get your cleaned-up voice by themselves. Your own
  devices are the defaults again when Sluice quits. Every other channel has its own device too ("Sluice: Game for OBS",
  "Sluice: Music for OBS", ...), so a recorder can capture it on its own track. See *What the devices are called*.
- **Apps set themselves up**: leave every app's speaker and microphone on *Default*. Sluice puts each app on its channel,
  switches voice apps (Discord, Zoom, Teams, browser calls) that use your microphone directly to Sluice: Mic, and gives OBS's
  Desktop Audio all your channels except your mic. the top bar's **Set up apps** button shows how each app is set up right now.
- **Effects on every channel**: gain, high-pass, echo reducer, noise reducer, noise gate, 3-band EQ, compressor and limiter.
  The built-in ones always run in the best order, and their starting values are chosen for a voice in an ordinary,
  noisy, echoing room (fan, air conditioner, TV, traffic), not a studio. A **Measure my room** button sets the noise
  gate for your room and microphone. See *Effects*.
- **A launcher for the desktop**: *Settings › Desktop › Applications menu* (or `sluice --install-desktop`) gives
  Sluice an icon and an entry in your launcher, so you can start it like any other app.
- **Hardware control**: drive faders and mutes from a **Stream Deck** (or any button that can run a command) and from
  **MIDI** faders, knobs and pads. See [Controllers](docs/GUIDE.md#controllers-stream-deck-midi) (*Settings › Widgets and controllers › Controllers*).
- **Hear what your audience hears**: *On Air › Hear my stream* (Ctrl+H) plays the Broadcast mix in your own output so
  you can check it, and *Listen* returns when you turn it off. It always starts off.
- Peak meters everywhere, a limiter on each mix, and your layout is saved to `~/.config/sluice/config.json`.

![Effects window: a compact row per effect, the first one opened](docs/effects.png)

The On Air panel (the On Air button in the top bar, Ctrl+Shift+O, or the tray icon's menu), and Settings › Look (the accent colour and the sixteen dial readouts):

![On Air panel](docs/popover.png)
![Settings › Look, with a picture of each look](docs/appearance.png)

## What's new in 0.15.0-beta.24
- **New looks**: Glass with a real frost, a magnified rim and a new Vivid background; Console with lit panels, a faint
  grid and glowing tabs; Clean with soft gradients and shadows. Processor time as in beta.23 (measured).
- **Tidier menus**: one popup frame everywhere; Settings in six pages with a search; **Set up apps** in the top bar with
  how many apps need a look; Help only for help; Hear my stream in On Air; compact effect rows you drag to reorder; a
  channel's apps with filters and **Move here**.
- **Lighter**: fonts cut down (3 MB to 0.5 MB), no leftover icons, no Python bridge, a shorter changelog inside.
- The README is now a start page, with everything else in [the guide](docs/GUIDE.md).

### In beta.23
- Less memory (dialogs made when first opened), a fuller bug report and a clearer log.

Everything before: [CHANGELOG.md](CHANGELOG.md).

## Status: please read

Sluice is in beta, on its way to 1.0 ([what is left](docs/ROAD-TO-1.0.md)). The mixing engine, effects, routing, the PipeWire
connection and the interface are covered by automated tests (Rust tests, script tests, and runs against a real PipeWire),
and every part of the window is drawn in both looks on every change. Day to day it is used on CachyOS with KDE on Wayland (PipeWire 1.6, WirePlumber 0.5).
**Not yet confirmed elsewhere**: other distributions, GNOME, X11, controllers, and recording devices on channels other than
Mic. If you can try one of those, [docs/TESTING.md](docs/TESTING.md) says how. If something does not work, use
**Help (?) › Report a problem** (or `sluice --report`) and send the file: see [Logs and bug reports](docs/GUIDE.md#logs-and-bug-reports).
Settings › Updates › Go back returns to the version before in one click.

## Install

Sluice needs a Linux desktop that runs **PipeWire** with **WirePlumber** (and pipewire-pulse, which most apps use) and
**Qt 6's Qt Quick**. Most current distributions qualify. It does **not** work on systems that still use plain PulseAudio
(Sluice says so). The release zip carries Sluice's two programs ready-built for x86_64, for Arch, Fedora 40+, Ubuntu
24.04+, Debian 13 and newer (glibc 2.39 or later); on another CPU or an older system, `install.sh` builds them, which needs
Rust, clang and PipeWire's and Qt 6's development files (it says which packages).

### On Arch, CachyOS, EndeavourOS or Manjaro: from the AUR

```bash
yay -S sluice        # or: paru -S sluice
```

The package builds Sluice's two programs on your computer, puts Sluice in your applications menu and installs what it
needs from Arch's own repositories. It is updated with the rest of your system (`yay -Syu`); Sluice's own updater says so
and leaves it to your package manager. (Settings stay in `~/.config/sluice` either way. If you used `install.sh` before,
uninstall that copy first (**Settings › Backup and reset › Uninstall Sluice**), so there is one Sluice.)

### The easiest way on any distribution: one command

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
command you approve. It installs Sluice into its own folder, `~/.local/share/sluice/program` (the release's ready-made
programs, or, from a git clone, programs it builds there), adds Sluice to your applications menu and writes the `sluice`
command in `~/.local/bin`. **Nothing it needs stays in the folder you downloaded**: at the end it offers to delete that
folder (it asks first, and never offers for a git clone), and the zip can go too. From then on everything is done
in the app: updates, going back a version and uninstalling.

Options: `--yes` skips the questions (and keeps the download folder), `--no-system` if you installed the packages yourself,
`--no-desktop` leaves the applications menu alone, `--in-place` installs in the folder itself (for working on Sluice's code).

**Installed before 0.12.0?** Sluice then runs from the folder you downloaded: run `install.sh` from a new release zip,
which puts it in its own folder (your settings stay), then delete the old folder.

### Supported distributions

| Family | System packages |
|---|---|
| Arch, CachyOS, Manjaro, EndeavourOS | `sudo pacman -S --needed pipewire pipewire-pulse wireplumber libpulse xcb-util-cursor qt6-declarative qt6-base` |
| Debian, Ubuntu (24.04+), Linux Mint, Pop!_OS | `sudo apt install pipewire pipewire-pulse wireplumber pulseaudio-utils libxcb-cursor0 libgl1 libegl1 libxkbcommon-x11-0 libfontconfig1 qml6-module-qtquick qml6-module-qtquick-controls qml6-module-qtquick-layouts qml6-module-qtquick-window qml6-module-qtquick-templates qml6-module-qtqml-workerscript qml6-module-qt-labs-platform libqt6widgets6` |
| Fedora, Nobara | `sudo dnf install pipewire pipewire-pulseaudio wireplumber pulseaudio-utils xcb-util-cursor mesa-libGL mesa-libEGL libxkbcommon-x11 fontconfig qt6-qtdeclarative qt6-qtbase-gui` |
| openSUSE | `sudo zypper install pipewire pipewire-pulseaudio wireplumber pulseaudio-utils libxcb-cursor0 libGL1 libEGL1 libxkbcommon-x11-0 fontconfig qt6-declarative-imports libQt6Widgets6` |

Only the Arch family has been run for real. The others use each distribution's documented package names and are
covered by the script tests, but if one is wrong for your release, tell me with `sluice --report`.
`sluice --diagnose` prints the right command for *your* distribution next to anything that is missing.

#### The setup check

`sluice --diagnose` (or **Help (?) › Check my setup**) lists everything Sluice uses from your system: whether each part is
here, and the command that installs it on your distribution. Sluice never installs anything itself. When the window
cannot start because Qt Quick is missing, `sluice` prints the command that installs it (and shows it as a notification).
The bug report and `install.sh` run the same check.

| Part | Needed? | What for |
|---|---|---|
| Qt 6's Qt Quick | needed | the window |
| PipeWire | needed | the sound system Sluice works inside (Sluice's audio engine is part of Sluice) |
| WirePlumber | needed | PipeWire's helper that connects apps to devices |
| pipewire-pulse | needed | how your apps reach PipeWire |
| KDE layer-shell (LayerShellQt, its Qt 6 build) | optional, Plasma on Wayland | desktop widgets and the On Air panel that place themselves and stay on top |
| kwriteconfig6 (KConfig) | optional, Plasma | the KWin rule that keeps widgets on top without layer-shell |
| a system tray | optional | keeping Sluice in the tray when its window is closed |

#### Other distributions, or building it yourself

You need PipeWire with WirePlumber (and pipewire-pulse for your apps) running as your user and Qt 6's Qt Quick; to build
the programs: Rust, clang, and PipeWire's and Qt 6's development files. Then, in the unpacked folder (or a git clone):

```bash
./install.sh --no-system     # builds bin/sluice-window and bin/sluice-cli when the folder has no ready-made ones
sluice --diagnose
```

- `pipewire-jack` is not needed by Sluice (0.15.0); keep it if other programs use it.

## First run, step by step

1. Start `sluice`. In the **Listen** mix, pick your headphones in the device list (or leave *Default*).
2. **Mic** channel: it already uses your default microphone and already has the recommended voice chain (open
   *Effects* to see or change it). Its Listen mute is on so you do not hear yourself. Open *Effects > Noise Gate* and
   press **Measure my room...** once, with your usual background noise on and while you stay quiet: it sets the gate for
   your room and microphone (see [Effects](docs/GUIDE.md#effects)).
3. Play some music. It plays on **Desktop** (every app on no other channel does). On the Music channel choose
   *⋯ › Apps…*, tick the player and add it. From then on that app always goes to the Music channel,
   even after a restart.
4. Lower **Music** in the *Broadcast* column only (turn **LINK** off first) and your audience hears it quietly
   while you hear it at full volume.
5. In OBS add an *Audio Input Capture* and choose **Sluice: Broadcast** (everything your audience should hear). Discord and
   games already use **Sluice: Mic** (your microphone with its effects), the default microphone while Sluice runs.

## Uninstalling

**Settings › Backup and reset › Uninstall Sluice** lists exactly what it will remove: the applications-menu entry and its icons, the
start-at-login entry, the `sluice` command (only the one Sluice's installer wrote), your settings and logs, the lock and
socket files, and the install folder (`~/.local/share/sluice/program`); anything Sluice still had changed (your default
devices, PipeWire's buffer, WirePlumber's memory) is put back. Tick *Keep my settings...* to keep your settings and logs.
Sluice closes, removes itself a moment later and checks that nothing was missed (`~/.local/state/sluice/uninstall.log`
says what it did, when you kept your logs). If the install folder is a git clone it stays, unless you remove it from a
terminal with `--remove-git-folder`. What stays: system packages you installed (PipeWire, WirePlumber, Qt), shared
caches, and files Sluice did not create.
From a terminal: `sluice --uninstall [--keep-settings] [--clear-caches] [--remove-git-folder] [--dry-run] [--yes]`, or
`./uninstall.sh` with the same options (`--dry-run` only lists, `--yes` does not ask).

## The guide

Everything else (setting up your apps, the effects, the looks, widgets and controllers, updates, privacy, what to do when
something is wrong) is in [the guide](docs/GUIDE.md):

- [Microphones](docs/GUIDE.md#microphones)
- [What the devices are called](docs/GUIDE.md#what-the-devices-are-called)
- [Setting up your apps](docs/GUIDE.md#setting-up-your-apps)
- [Starting Sluice from the desktop](docs/GUIDE.md#starting-sluice-from-the-desktop)
- [Saving](docs/GUIDE.md#saving)
- [Running in the background](docs/GUIDE.md#running-in-the-background)
- [Testing it safely](docs/GUIDE.md#testing-it-safely)
- [Undoing everything](docs/GUIDE.md#undoing-everything)
- [Settings and Help](docs/GUIDE.md#settings-and-help)
- [Desktop widgets](docs/GUIDE.md#desktop-widgets)
- [Appearance](docs/GUIDE.md#appearance)
- [Crackles (Audio health)](docs/GUIDE.md#crackles-audio-health)
- [OBS levels](docs/GUIDE.md#obs-levels)
- [Check my voice level](docs/GUIDE.md#check-my-voice-level)
- [Version and updates](docs/GUIDE.md#version-and-updates)
- [Logs and bug reports](docs/GUIDE.md#logs-and-bug-reports)
- [Privacy](docs/GUIDE.md#privacy)
- [Controllers (Stream Deck, MIDI)](docs/GUIDE.md#controllers-stream-deck-midi)
- [Effects](docs/GUIDE.md#effects)
- [Recording one channel on its own](docs/GUIDE.md#recording-one-channel-on-its-own)
- [Dials and meters](docs/GUIDE.md#dials-and-meters)
- [VST3 plugins](docs/GUIDE.md#vst3-plugins)
- [How it works](docs/GUIDE.md#how-it-works)
- [Known limitations](docs/GUIDE.md#known-limitations)
- [Troubleshooting](docs/GUIDE.md#troubleshooting)
- [Resource use](docs/GUIDE.md#resource-use)

## Development

`bash scripts/check.sh` runs every check: the Rust code (the engine, the window and the command line), the window drawn
in every look, and the script tests. How the code is laid out, how to build it and how to publish a release are in
[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md); the audio engine is in [docs/RUST.md](docs/RUST.md).
`bash scripts/check.sh pipewire` runs Sluice against a private PipeWire it starts (never your desktop's).

## Roadmap

**1.0**: testing on more computers, then a release candidate with no new features; what is left is in
[docs/ROAD-TO-1.0.md](docs/ROAD-TO-1.0.md).

**After 1.0**: a gate and reducers that keep adjusting themselves while you play (today *Measure my room* is a one-time
measurement), a global mute key inside Sluice itself (through the desktop's global-shortcuts portal), per-app volume inside a
channel, and auto-assigning apps by rules.

## Name

Sluice was called pwmix while it was being built. On first start it copies your settings (channels, effects and
controller bindings) from `~/.config/pwmix` if there are no Sluice settings yet; the old folder is left alone. The
virtual devices now start with `Sluice` and `sluice_`, so choose **Sluice: Broadcast** again in OBS.

## License and notices

GPL-3.0-or-later. See `LICENSE`. The audio engine includes nnnoiseless (the Noise Reducer's AI kind; BSD 3-Clause): see
[docs/THIRD-PARTY.md](docs/THIRD-PARTY.md).

The S in the logo is the letter from the font [Inter](https://rsms.me/inter/) Bold, converted to a shape. Inter is licensed under the SIL Open Font License 1.1, which allows this.

Sluice is an independent project. It is written from scratch, contains no code or artwork from other mixer
applications, and is not affiliated with or endorsed by any other audio-software vendor.

VST is a registered trademark of Steinberg Media Technologies GmbH. It is used here only to name the plugin format
Sluice loaded before 0.15.0-beta.13. PipeWire, JACK, PulseAudio and other names belong to their respective projects.
