# Sluice

An open-source virtual audio mixer for Linux (PipeWire). Put your mic, games, music and chat on separate
**channels**, decide what *you* hear and what your *audience* hears, and clean up your voice with built-in effects.


![Sluice's mixer in demo mode: the mic card with its voice dials, the channels' circles and Output](docs/screenshot.png)

> **Beta, on its way to 1.0.** Sluice works on the system it was developed on (CachyOS, PipeWire, an Elgato Wave XLR Pro)
> and has automated tests, but it has had little testing elsewhere: [help test it](docs/TESTING.md). Please report
> problems: run `sluice --report` and open an [issue](https://github.com/Matt-B-007/Sluice/issues) with the file. The newest version is on the
> [releases page](https://github.com/Matt-B-007/Sluice/releases).
>
> **Questions, chat or a problem you are not sure is a bug?** Join the [Discord server](https://discord.gg/awDvJ5Vj2S)
> and use the Sluice support forum. Please do not post the `sluice --report` file there: it contains device and app
> names, so offer it in a private ticket instead.

## What it does

- **Channels** (a new install starts with Mic, Game, Chat, Music, Browser and Desktop; add as many more as you like). Each
  channel has a list of **sources**: capture devices (microphones, capture cards) and **apps**. Every app plays on **Desktop**
  until you put it on a channel of its own, and when a new one starts there, Sluice asks once which channel it belongs on,
  with its best guess lit. A card's **⋯** menu renames it, shows its apps (✕ takes one off), adds apps or chooses its inputs,
  and has Link and *Remove channel*. **+ Channel** adds one: a name, then the apps and games (or inputs) it gets, with a
  preview of the card. Steam games are found in all your Steam libraries and recognised by their game id, so they work
  through Proton and before the game has started.
- **Two mixes on one circle**: each card's circle has **You** outside (what you hear, cyan-white) and **Stream** inside (what
  your audience hears, orange). **Link** (the chain under the circle) moves both by the same amount, so a difference you set
  is kept: listen to music that never reaches the stream, or the other way round. Drag a circle, scroll it, or double-click
  its number and type a level. **Output** shows the two mixes the same way: your headphones outside, OBS inside.
- **Stream goes to OBS**: the Stream mix is a device called **Sluice: Stream** (it was *Sluice: Broadcast*; OBS finds it as
  before). Sluice connects to OBS by itself, and the top bar shows **On air** while OBS streams or records.
- **Sluice is your default output and microphone while it runs**: **Sluice: Desktop** and **Sluice: Mic** (your microphone
  after its voice settings), so every app goes through Sluice and Discord and games get your cleaned-up voice by themselves.
  Your own devices are the defaults again when Sluice quits. Every other channel has its own device too ("Sluice: Game for
  OBS", ...), so a recorder can capture it on its own track. See *What the devices are called*.
- **Apps set themselves up**: leave every app's speaker and microphone on *Default*. Sluice puts each app on its channel,
  switches voice apps (Discord, Zoom, Teams, browser calls) that use your microphone directly to Sluice: Mic, and gives OBS's
  Desktop Audio all your channels except your mic. *Set up your apps* (System › Audio health › Apps) shows how each app is
  set up right now.
- **Your voice, on the mic card**: a style (Natural, Broadcast, Game chat, Recording) and three dials, **Noise** (Off, Low,
  High), **Tone** (warmer or brighter) and **Steady** (even out loud and quiet), each saying what it is doing right now.
  **Tune my mic** listens to your room, its echo and your voice and sets them for you, with Undo. **Hold to compare** hears it
  all off; **Hear myself** plays your last five seconds back. **Advanced** has every value behind the dials (gate, noise
  removal, room echo, a tone curve, soften S sounds, even out, the limit, input level), each part with a switch and Solo.
  The starting values suit an ordinary, noisy, echoing room, not a studio. See *Effects*.
- **Lower music while I talk** (*System › Sound*, or Music's ⋯ menu): the Music channel goes down 12 dB while your
  microphone hears you. And when you talk while your microphone is muted, Sluice says so.
- **One calm, dark look** that adapts to the window: the full mixer, a compact one, or a strip of rows when the window is
  narrow. Only the meters move.
- **In your applications menu**: the installer puts Sluice there (`sluice --install-desktop` repairs the entry).
- **Hardware control**: drive faders and mutes from a **Stream Deck**, or any button or script that can run a command
  (`sluice ctl`). See [Controllers](docs/GUIDE.md#controllers-stream-deck).
- **Hear what your audience hears**: **Hear my stream** on the Output card (Ctrl+H) plays the Stream mix in your
  headphones so you can check it. It always starts off.
- Peak meters everywhere, a limiter on each mix, and your layout is saved to `~/.config/sluice/config.json`.

Voice › Advanced, and the System tab (Audio health and every setting):

![Voice › Advanced beside the mic card: every part with a switch, a slider and Solo](docs/advanced.png)
![The System tab: Audio health on the left, six cards of settings on the right](docs/system.png)

A narrow window becomes a strip, one row for each channel, with **System** at the top right:

![The strip: a row for each channel with a small circle, its two levels, Link and M](docs/strip.png)

## What's new in 0.16.0-beta.3
Fixes from the beta.2 bug report, and a quieter start.
- **A new install starts on Natural and the Quiet room**, with noise removal and room echo off, and nothing marked
  *(changed)*. The mic card and first run say noise removal is off; **Tune my mic** turns it on when your room is noisy
  or echoes, and says so (Undo puts it back). What Tune my mic measures is not marked *(changed)* either.
- **The circles empty when the sound stops**: they stayed lit at the last level.
- **What's new** shows names in angle brackets (every line after one was an empty bullet) and no longer shows the notes
  for developers.
- **Your desktop's own sounds** (KDE's kded6, the GNOME shell, the portals and the like) go to a channel called System
  if you have one, without asking.
- Messages are shown as written (no stray Markdown), point to **System › Report a problem**, and the log and the bug
  report use Advanced's words for each part.

### In beta.2
A bug hunt on beta.1 (a robot pressed every button, slid every slider and typed into every box, on every screen) found 33
bugs; all are fixed, and the robot now runs with every check.
- **Typing a level** closes the box on Enter, **Escape** closes Voice › Advanced, and the mouse wheel scrolls Advanced
  instead of moving the slider under it. **Hold to compare** keeps a Solo, and **Tab** reaches a card's buttons and ⋯.
- **Your own presets** are recognised, marked and put back like the styles; **Back to …** and each section's **Reset** cover
  every part (the gate, Soften S sounds, the input level). Even out shows Natural's 2.5 : 1 and Broadcast's 3.5 : 1.
- **Small windows work**: the strip has a way to System and back, and at 300 × 480 or a short window everything fits.
- **A new app's question** is asked again if it went unanswered; **Hear myself** says when the mic is muted or something
  failed; the tray goes green whenever you talk; **the demo** changes nothing real (it could uninstall Sluice).
- **The bug report** says your voice in the mic card's words, the window's last errors, Solo, the new apps, the tray, and
  whether it came from the demo.

Everything before: [CHANGELOG.md](CHANGELOG.md).

## Status: please read

Sluice is in beta, on its way to 1.0 ([what is left](docs/ROAD-TO-1.0.md)). The mixing engine, effects, routing, the PipeWire
connection and the interface are covered by automated tests (Rust tests, script tests, and runs against a real PipeWire),
and every part of the window is drawn, at three sizes, on every change. Day to day it is used on CachyOS with KDE on Wayland (PipeWire 1.6, WirePlumber 0.5).
**Not yet confirmed elsewhere**: other distributions, GNOME, X11, Stream Deck buttons, and recording devices on channels
other than Mic. If you can try one of those, [docs/TESTING.md](docs/TESTING.md) says how. If something does not work, use
**System › Report a problem** (or `sluice --report`) and send the file: see [Logs and bug reports](docs/GUIDE.md#logs-and-bug-reports).
System › Updates › Go back returns to the version before in one click.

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
uninstall that copy first (**System › Backup › Uninstall**), so there is one Sluice.)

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
| openSUSE | `sudo zypper install pipewire pipewire-pulseaudio wireplumber pulseaudio-utils libxcb-cursor0 Mesa-libGL1 Mesa-libEGL1 libxkbcommon-x11-0 fontconfig qt6-declarative-imports libQt6Widgets6` |

Only the Arch family has been run for real. The others use each distribution's documented package names and are
covered by the script tests, but if one is wrong for your release, tell me with `sluice --report`.
`sluice --diagnose` prints the right command for *your* distribution next to anything that is missing.

#### The setup check

`sluice --diagnose` (or **System › Check my setup**) lists everything Sluice uses from your system: whether each part is
here, and the command that installs it on your distribution. Sluice never installs anything itself. When the window
cannot start because Qt Quick is missing, `sluice` prints the command that installs it (and shows it as a notification).
The bug report and `install.sh` run the same check.

| Part | Needed? | What for |
|---|---|---|
| Qt 6's Qt Quick | needed | the window |
| PipeWire | needed | the sound system Sluice works inside (Sluice's audio engine is part of Sluice) |
| WirePlumber | needed | PipeWire's helper that connects apps to devices |
| pipewire-pulse | needed | how your apps reach PipeWire |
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

The first time, Sluice walks you through four short steps (System › Help › *Set up Sluice again* brings them back):

1. **Check**: Sluice looks at what is on this computer (PipeWire, WirePlumber, your microphone and headphones, OBS) and
   says what, if anything, needs doing. Nothing is changed yet.
2. **Mic and headphones**: pick them (or leave *Default*), say something to see the level, then press **Tune my mic**: it
   listens to your room (stay quiet), its echo (one clap) and your voice, and sets the noise, tone and level for you
   (see [Tune my mic](docs/GUIDE.md#tune-my-mic)). **Hear myself** plays your last five seconds back.
3. **Your apps**: each app plays on a channel; anything on no channel plays on Desktop, and a new app asks once where it
   belongs. *Set up your apps* checks each one.
4. **OBS**: Sluice connects by itself. Stream always goes to OBS through **Sluice: Stream**, and OBS's Desktop Audio
   becomes everything but your mic, so nothing is recorded twice.

Then, on the mixer: play some music; it plays on **Desktop** until you answer Sluice's question (or add the player from
Music's ⋯ menu). To have it quiet on the stream but loud for you, switch Link off (the chain under its circle) and drag
the inner, orange ring down. Discord and games already use **Sluice: Mic** (your microphone with its voice settings), the
default microphone while Sluice runs.

## Uninstalling

**System › Backup › Uninstall** lists exactly what it will remove: the applications-menu entry and its icons, the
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

Everything else (setting up your apps, the effects, the circles and meters, Stream Deck buttons, updates, privacy, what to do when
something is wrong) is in [the guide](docs/GUIDE.md):

- [Microphones](docs/GUIDE.md#microphones)
- [What the devices are called](docs/GUIDE.md#what-the-devices-are-called)
- [Setting up your apps](docs/GUIDE.md#setting-up-your-apps)
- [Starting Sluice from the desktop](docs/GUIDE.md#starting-sluice-from-the-desktop)
- [Saving](docs/GUIDE.md#saving)
- [Running in the background](docs/GUIDE.md#running-in-the-background)
- [Testing it safely](docs/GUIDE.md#testing-it-safely)
- [Undoing everything](docs/GUIDE.md#undoing-everything)
- [The System tab](docs/GUIDE.md#the-system-tab)
- [How it looks](docs/GUIDE.md#how-it-looks)
- [Crackles (Audio health)](docs/GUIDE.md#crackles-audio-health)
- [OBS levels](docs/GUIDE.md#obs-levels)
- [Tune my mic](docs/GUIDE.md#tune-my-mic)
- [Version and updates](docs/GUIDE.md#version-and-updates)
- [Logs and bug reports](docs/GUIDE.md#logs-and-bug-reports)
- [Privacy](docs/GUIDE.md#privacy)
- [Controllers (Stream Deck)](docs/GUIDE.md#controllers-stream-deck)
- [Effects](docs/GUIDE.md#effects)
- [Recording one channel on its own](docs/GUIDE.md#recording-one-channel-on-its-own)
- [Circles and meters](docs/GUIDE.md#circles-and-meters)
- [VST3 plugins](docs/GUIDE.md#vst3-plugins)
- [How it works](docs/GUIDE.md#how-it-works)
- [Known limitations](docs/GUIDE.md#known-limitations)
- [Troubleshooting](docs/GUIDE.md#troubleshooting)
- [Resource use](docs/GUIDE.md#resource-use)

## Getting help

**Questions, chat, or a problem you are not sure is a bug:** the [Discord server](https://discord.gg/awDvJ5Vj2S)'s Sluice
support forum.

**A bug:** save a bug report first, with **System › Report a problem** or `sluice --report`, then either open a
**private ticket** on the Discord server and attach it there (only you and the maintainer see it), or open an
[issue on GitHub](https://github.com/Matt-B-007/Sluice/issues). Issues are **public**: attach the report there only if
you are happy for anyone to read it. Sluice replaces your user name, computer name, home folder, addresses, serial numbers
and Steam account number in it, but it still lists device and app names. Say what you did, what you expected, and what
happened (silence, crackling, the wrong output...).

**A security problem:** see [SECURITY.md](SECURITY.md); please do not report it in public.

Sluice is maintained by one person in spare time. Only the newest release is supported: update with
**System › Updates** before reporting.

## Contributing and development

`bash scripts/check.sh` runs every check GitHub runs, in the same order: the Rust code (the engine, the window and the
command line), the window drawn in every part and at three sizes, and the script tests. `bash scripts/check.sh pipewire` runs Sluice against a
private PipeWire it starts (never your desktop's). How the code is laid out and built is in
[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md); releasing is in [RELEASING.md](RELEASING.md).

Please keep new code covered by a test and keep the GPL-3.0-or-later line on new files. Anything that touches the user's
audio setup must clean up after itself and must never remove or change devices Sluice did not create.

## Roadmap

**1.0**: testing on more computers, then a release candidate with no new features; what is left is in
[docs/ROAD-TO-1.0.md](docs/ROAD-TO-1.0.md).

**After 1.0**: a gate and reducers that keep adjusting themselves while you play (today *Tune my mic* is a one-time
measurement), a global mute key inside Sluice itself (through the desktop's global-shortcuts portal), per-app volume inside a
channel, and auto-assigning apps by rules.

## Name

Sluice was called pwmix while it was being built. On first start it copies your settings (channels and
effects) from `~/.config/pwmix` if there are no Sluice settings yet; the old folder is left alone. The
virtual devices now start with `Sluice` and `sluice_`, so choose **Sluice: Stream** in OBS (called Sluice: Broadcast until 0.16).

## License and notices

GPL-3.0-or-later. See `LICENSE`. The audio engine includes nnnoiseless (the Noise Reducer's AI kind; BSD 3-Clause): see
[docs/THIRD-PARTY.md](docs/THIRD-PARTY.md).

The S in the logo is the letter from the font [Inter](https://rsms.me/inter/) Bold, converted to a shape. Inter is licensed under the SIL Open Font License 1.1, which allows this.

Sluice is an independent project. It is written from scratch, contains no code or artwork from other mixer
applications, and is not affiliated with or endorsed by any other audio-software vendor.

VST is a registered trademark of Steinberg Media Technologies GmbH. It is used here only to name the plugin format
Sluice loaded before 0.15.0-beta.13. PipeWire, JACK, PulseAudio and other names belong to their respective projects.
