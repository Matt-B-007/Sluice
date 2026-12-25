# Sluice

An open-source virtual audio mixer for **CachyOS** (PipeWire). Put your mic, games, music and chat on separate
**channels**, decide what *you* hear and what your *audience* hears, and clean up your voice with built-in effects.


![Sluice's mixer in demo mode: a strip for each channel with its two sliders, and the microphone's panel beside it](docs/screenshot.png)

> **Beta, on its way to 1.0, and for CachyOS only for now.** It is made and used every day on CachyOS (KDE Plasma on
> Wayland, PipeWire, an Elgato Wave XLR Pro) and has automated tests. Other systems may come after 1.0; they are not
> tested or supported today. Please report problems: run `sluice --report` and open an
> [issue](https://github.com/Matt-B-007/Sluice/issues) with the file. The newest version is on the
> [releases page](https://github.com/Matt-B-007/Sluice/releases).
>
> **Questions, chat or a problem you are not sure is a bug?** Join the [Discord server](https://discord.gg/awDvJ5Vj2S)
> and use the Sluice support forum. Please do not post the `sluice --report` file there: it contains device and app
> names, so offer it in a private ticket instead.

## What it does

- **Channels** (a new install starts with Mic, Game, Chat, Music, Browser and Desktop; add as many more as you like). Each
  channel has a list of **sources**: capture devices (microphones, capture cards) and **apps**. Every app plays on **Desktop**
  until you put it on a channel of its own, and when a new one starts there, Sluice asks once which channel it belongs on,
  with its best guess lit. The **⋯** menu of a channel renames it, adds apps, chooses its inputs, and has *Move together* and
  *Remove channel*. **Add channel** makes a new one: a name, then the apps and games (or inputs) it gets. Games are found in
  Steam (all your libraries, recognised by their game id, so they work through Proton and before the game has started) and in
  the lists of Epic (through Heroic or Legendary), Lutris and Bottles.
- **Two levels for each channel, each with its own mute**: **You** (white, what you hear) and **Stream** (coral, what your
  audience hears), side by side with the sound moving in them. Music you hear and your viewers do not, or the other way
  round, is one click. *Move together* moves both by the same amount, so a difference you set is kept. Drag a slider, scroll
  it, or double-click its number and type a level. **Output**, on the right, is everything mixed: your headphones and OBS.
- **Stream goes to OBS**: the Stream mix is a device called **Sluice: Stream** (it was *Sluice: Broadcast*; OBS finds it as
  before). Sluice connects to OBS by itself, and the top right says **On air** while OBS streams or records.
- **Sluice is your default output and microphone while it runs**: **Sluice: Desktop** and **Sluice: Mic** (your microphone
  after its voice settings), so every app goes through Sluice and Discord and games get your cleaned-up voice by themselves.
  Your own devices are the defaults again when Sluice quits. Every other channel has its own device too ("Sluice: Game for
  OBS", ...), so a recorder can capture it on its own track. See *What the devices are called*.
- **Apps set themselves up**: leave every app's speaker and microphone on *Default*. Sluice puts each app on its channel,
  switches voice apps (Discord, Zoom, Teams, browser calls) that use your microphone directly to Sluice: Mic, and gives OBS's
  Desktop Audio all your channels except your mic. *Set up your apps* (Settings › Streaming and calls) shows how each
  app is set up right now.
- **Who hears you, one by one**: your microphone's panel has a mute for **you**, for **your stream** and for **voice chats**
  (Discord, games), and one button that mutes you for all of them (Ctrl+M).
- **Your voice**, on the same panel: a style (Natural, Broadcast, Game chat, Recording), **Noise removal** (Off, Low, High),
  **Tone** (warmer or brighter) and **Steady level**, each saying what it is doing right now. **Tune my mic** listens to your
  room, its echo and your voice and sets them for you, with Undo; **Play back 5 s** plays your last five seconds back.
  **Fine-tune my voice** has every value behind them (gate, noise removal, room echo, a tone curve, soften S sounds, even
  out, the limit, input level), each part with a switch and an ear to hear it alone, and **Hold to compare**. The starting
  values suit an ordinary, noisy, echoing room, not a studio. See *Effects*.
- **Search and do anything with Ctrl+K**: mute something, go to a channel, find a setting.
- **Lower music while I talk** (*Settings › Sound*, or Music's ⋯ menu): the Music channel goes down 12 dB while your
  microphone hears you. And when you talk while your microphone is muted, Sluice says so.
- **One calm, dark look** that adapts to the window: the mixer with its side panel, the mixer alone, or a row for each
  channel when the window is narrow. Only the meters move.
- **In your applications menu**: the installer puts Sluice there (`sluice --install-desktop` repairs the entry).
- **Hardware control**: drive faders and mutes from a **Stream Deck**, or any button or script that can run a command
  (`sluice ctl`). See [Controllers](docs/GUIDE.md#controllers-stream-deck).
- **Hear what your audience hears**: **Hear my stream** on Output's panel (Ctrl+H) plays the Stream mix in your
  headphones so you can check it. It always starts off.
- Peak meters everywhere, a limiter on each mix, and your layout is saved to `~/.config/sluice/config.json`.

Fine-tune my voice, and Settings:

![Fine-tune my voice: every part with a switch, a slider and an ear, the microphone's panel beside it](docs/finetune.png)
![Settings: six sections in a list on the left, Sound open with how the sound is at the top](docs/settings.png)

A narrow window becomes rows, one for each channel:

![A narrow window: a row for each channel with its two sliders and its two mutes](docs/rows.png)

## What's new in 0.16.0-beta.11
- **Fixed: a recording could be sent to the wrong channel.** When a game or app closed within two seconds of Sluice moving it,
  and OBS or a call app started recording at that moment, that recording could be pointed at the closed app's channel.

### In beta.10
**A whole new look**, on every screen, with a new logo.
- **A mute for you and one for your stream on every channel**, and three for your microphone: you, your stream, voice chats.
- **Two sliders per channel** with the sound moving in them, in place of the circles. Everything about the chosen channel is in
  one panel on the right.
- **Ctrl+K** finds and does things: mute, go to a channel, change a setting.
- **Settings** in six plain sections, where the System tab was.
- **Games from Epic (Heroic), Lutris and Bottles** are in the list again when you add an app.

Everything before: [CHANGELOG.md](CHANGELOG.md).

## Status: please read

Sluice is in beta, on its way to 1.0 ([what is left](docs/ROAD-TO-1.0.md)). The mixing engine, effects, routing, the PipeWire
connection and the interface are covered by automated tests (Rust tests, script tests, and runs against a real PipeWire),
and every part of the window is drawn, at five sizes, on every change. Day to day it is used on CachyOS with KDE on Wayland
(PipeWire 1.6, WirePlumber 0.5). **Not yet confirmed**: CachyOS with another desktop or X11, a microphone other than the
Wave XLR Pro, Stream Deck buttons, and recording devices on channels other than Mic. If you can try one of those,
[docs/TESTING.md](docs/TESTING.md) says how. If something does not work, use **Settings › Help › Report a problem** (or
`sluice --report`) and send the file: see [Logs and bug reports](docs/GUIDE.md#logs-and-bug-reports).
Settings › Updates › Go back returns to the version before in one click.

## Install

Sluice is for **CachyOS**, which comes with what it needs: PipeWire with WirePlumber and pipewire-pulse, and Qt 6's Qt
Quick. The release zip carries Sluice's two programs ready-built for x86_64. (Another system made from Arch has the same
packages and may work, but nobody has tested it. On anything else the installer says that Sluice is only for CachyOS.)

### The easy way: one command

Open a terminal and paste this line:

```bash
curl -fsSL https://raw.githubusercontent.com/Matt-B-007/Sluice/main/get.sh | bash
```

(It is a bash script, so it is piped to `bash`: the one exception to the House Standard's `| sh`, written down here as the
standard asks. The line above works in fish, zsh and bash alike.) Options go after `bash -s --`: `--beta`, `--version 0.13.1`,
`--no-launch` (do not start Sluice at the end), `--from-source` (the newest code on the main branch instead of a release; it
has no checksum) and `--uninstall` (remove Sluice).

It finds the newest release on GitHub, downloads its zip, checks it against the release's `.sha256` file (and stops if
they do not match), installs it with `install.sh` (below) and deletes the download. It shows the package command and asks
before running it. **Run the same line again at any time to update or repair Sluice**; your settings
stay. Add `-s -- --beta` after `bash` for the newest test version, or `-s -- --version 0.12.1` for a particular one.
No `curl`? Use `wget -qO- <the same address> | bash`.

### The two-step way: from the zip

Open the [latest release](https://github.com/Matt-B-007/Sluice/releases) and download the zip named **`sluice-vX.Y.Z.zip`** from the *Assets* list (not the green *Code* button, and not the *Source code* links, which unpack into a differently named folder). Or `git clone` the repository. Unpack it and double-click **Install Sluice** (your file manager may ask whether to trust or run it; it opens a terminal), or:

```bash
unzip sluice-v0.12.2.zip && cd sluice
./install.sh              # shows the package command and asks before running it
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

### The packages

`sudo pacman -S --needed pipewire pipewire-pulse wireplumber libpulse xcb-util-cursor qt6-declarative qt6-base`

CachyOS usually has all of these. The installer shows this command and asks before running it.

#### The setup check

`sluice --diagnose` (or **Settings › Sound › Check my setup**) lists everything Sluice uses from your system: whether each part is
here, and the command that installs it. Sluice never installs anything itself. When the window
cannot start because Qt Quick is missing, `sluice` prints the command that installs it (and shows it as a notification).
The bug report and `install.sh` run the same check.

| Part | Needed? | What for |
|---|---|---|
| Qt 6's Qt Quick | needed | the window |
| PipeWire | needed | the sound system Sluice works inside (Sluice's audio engine is part of Sluice) |
| WirePlumber | needed | PipeWire's helper that connects apps to devices |
| pipewire-pulse | needed | how your apps reach PipeWire |
| a system tray | optional | keeping Sluice in the tray when its window is closed |

#### Building it yourself

You need Rust, clang, and PipeWire's and Qt 6's development files:
`sudo pacman -S --needed rust clang pipewire qt6-base qt6-declarative`. Then, in a git clone:

```bash
./install.sh --no-system     # builds bin/sluice-window and bin/sluice-cli when the folder has no ready-made ones
sluice --diagnose
```

- `packaging/aur` has a recipe for an Arch package. It is not on the AUR yet, so `yay -S sluice` does not work.

## First run, step by step

The first time, Sluice walks you through four short steps (Settings › Help › *Set up Sluice again* brings them back):

1. **Check**: Sluice looks at what is on this computer (PipeWire, WirePlumber, your microphone and headphones, OBS) and
   says what, if anything, needs doing. Nothing is changed yet.
2. **Mic and headphones**: pick them (or leave *Default*), say something to see the level, then press **Tune my mic**: it
   listens to your room (stay quiet), its echo (one clap) and your voice, and sets the noise, tone and level for you
   (see [Tune my mic](docs/GUIDE.md#tune-my-mic)). **Play back 5 s** plays your last five seconds back.
3. **Your apps**: each app plays on a channel; anything on no channel plays on Desktop, and a new app asks once where it
   belongs. *Set up your apps* checks each one.
4. **OBS**: Sluice connects by itself. Stream always goes to OBS through **Sluice: Stream**, and OBS's Desktop Audio
   becomes everything but your mic, so nothing is recorded twice.

Then, on the mixer: play some music; it plays on **Desktop** until you answer Sluice's question (or add the player from
Music's ⋯ menu). To have it quiet on the stream but loud for you, switch *Move together* off (L) and drag
its coral slider down. Discord and games already use **Sluice: Mic** (your microphone with its voice settings), the
default microphone while Sluice runs.

## Uninstalling

**Settings › Backup and reset › Uninstall** lists exactly what it will remove: the applications-menu entry and its icons, the
start-at-login entry, the `sluice` command (only the one Sluice's installer wrote), your settings and logs, the lock and
socket files, and the install folder (`~/.local/share/sluice/program`); anything Sluice still had changed (your default
devices, PipeWire's buffer, WirePlumber's memory) is put back. Tick *Keep my settings* to keep your settings and logs.
Sluice closes, removes itself a moment later and checks that nothing was missed (`~/.local/state/sluice/uninstall.log`
says what it did, when you kept your logs). If the install folder is a git clone it stays, unless you remove it from a
terminal with `--remove-git-folder`. What stays: system packages you installed (PipeWire, WirePlumber, Qt), shared
caches, and files Sluice did not create.
From a terminal: `sluice --uninstall [--keep-settings] [--clear-caches] [--remove-git-folder] [--dry-run] [--yes]`, or
`./uninstall.sh` with the same options (`--dry-run` only lists, `--yes` does not ask).

## The guide

Everything else (setting up your apps, the effects, the sliders and meters, Stream Deck buttons, updates, privacy, what to do when
something is wrong) is in [the guide](docs/GUIDE.md):

- [Microphones](docs/GUIDE.md#microphones)
- [What the devices are called](docs/GUIDE.md#what-the-devices-are-called)
- [Setting up your apps](docs/GUIDE.md#setting-up-your-apps)
- [Starting Sluice from the desktop](docs/GUIDE.md#starting-sluice-from-the-desktop)
- [Saving](docs/GUIDE.md#saving)
- [Running in the background](docs/GUIDE.md#running-in-the-background)
- [Testing it safely](docs/GUIDE.md#testing-it-safely)
- [Undoing everything](docs/GUIDE.md#undoing-everything)
- [Settings](docs/GUIDE.md#settings)
- [How it looks](docs/GUIDE.md#how-it-looks)
- [Crackles](docs/GUIDE.md#crackles)
- [OBS levels](docs/GUIDE.md#obs-levels)
- [Tune my mic](docs/GUIDE.md#tune-my-mic)
- [Version and updates](docs/GUIDE.md#version-and-updates)
- [Logs and bug reports](docs/GUIDE.md#logs-and-bug-reports)
- [Privacy](docs/GUIDE.md#privacy)
- [Controllers (Stream Deck)](docs/GUIDE.md#controllers-stream-deck)
- [Effects](docs/GUIDE.md#effects)
- [Recording one channel on its own](docs/GUIDE.md#recording-one-channel-on-its-own)
- [Sliders and meters](docs/GUIDE.md#sliders-and-meters)
- [VST3 plugins](docs/GUIDE.md#vst3-plugins)
- [How it works](docs/GUIDE.md#how-it-works)
- [Known limitations](docs/GUIDE.md#known-limitations)
- [Troubleshooting](docs/GUIDE.md#troubleshooting)
- [Resource use](docs/GUIDE.md#resource-use)

## Getting help

**Questions, chat, or a problem you are not sure is a bug:** the [Discord server](https://discord.gg/awDvJ5Vj2S)'s Sluice
support forum.

**A bug:** save a bug report first, with **Settings › Help › Report a problem** or `sluice --report`, then either open a
**private ticket** on the Discord server and attach it there (only you and the maintainer see it), or open an
[issue on GitHub](https://github.com/Matt-B-007/Sluice/issues). Issues are **public**: attach the report there only if
you are happy for anyone to read it. Sluice replaces your user name, computer name, home folder, addresses, serial numbers
and Steam account number in it, but it still lists device and app names. Say what you did, what you expected, and what
happened (silence, crackling, the wrong output...).

**A security problem:** see [SECURITY.md](SECURITY.md); please do not report it in public.

Sluice is maintained by one person in spare time. Only the newest release is supported: update with
**Settings › Updates** before reporting.

## Contributing and development

`bash scripts/check.sh` runs every check GitHub runs, in the same order: the Rust code (the engine, the window and the
command line), the window drawn in every part and at every size, and the script tests. `bash scripts/check.sh pipewire` runs Sluice against a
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
