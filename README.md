# Sluice

An open-source virtual audio mixer for Linux (PipeWire). Put your mic, games, music and chat on separate
**channels**, decide what *you* hear and what your *audience* hears, and clean up your voice with built-in effects.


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

- **Channels** (a new install starts with Mic, Desktop, Browser, Game, Chat, Music and System; add as many more as you like). Each
  channel has a list of **sources**: capture devices (microphones, capture cards) and **apps**. Every app plays on **Desktop**
  until you put it on a channel of its own (from the channel's ⋯ menu or the Add channel card).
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
- **Broadcast as a microphone**: the Broadcast mix appears as a device called **Sluice: Broadcast**.
  Pick it as the audio source in OBS, Zoom, a browser, anything.
- **Sluice is your default output and microphone while it runs**: **Sluice: Desktop** and **Sluice: Mic** (your microphone
  after its effects), so every app goes through Sluice and Discord and games get your cleaned-up voice by themselves. Your own
  devices are the defaults again when Sluice quits. Every other channel has its own device too ("Sluice: Game for OBS",
  "Sluice: Music for OBS", ...), so a recorder can capture it on its own track. See *What the devices are called*.
- **Apps set themselves up**: leave every app's speaker and microphone on *Default*. Sluice puts each app on its channel,
  switches voice apps (Discord, Zoom, Teams, browser calls) that use your microphone directly to Sluice: Mic, and gives OBS's
  Desktop Audio all your channels except your mic. *Settings › Set up your apps* shows how each app is set up right now.
- **Effects on every channel**: gain, high-pass, echo reducer, noise reducer, noise gate, 3-band EQ, compressor and limiter.
  The built-in ones always run in the best order, and their starting values are chosen for a voice in an ordinary,
  noisy, echoing room (fan, air conditioner, TV, traffic), not a studio. A **Measure my room** button sets the noise
  gate for your room and microphone. See *Effects*.
- **A launcher for the desktop**: *Settings › General › Add Sluice to the applications menu* (or `sluice --install-desktop`) gives
  Sluice an icon and an entry in your launcher, so you can start it like any other app.
- **Hardware control**: drive faders and mutes from a **Stream Deck** (or any button that can run a command) and from
  **MIDI** faders, knobs and pads. See *Controllers* below (*Settings › Controllers*).
- **Hear what your audience hears**: the *Hear my stream* button under Headphones plays the Broadcast mix in your
  own output so you can check it, and *Listen* returns when you turn it off. It always starts off.
- Peak meters everywhere, a limiter on each mix, and your layout is saved to `~/.config/sluice/config.json`.

![Effects window: the Noise Gate's sliders and graph, with your voice live](docs/effects.png)

The On Air panel (the On Air button in the top bar, Ctrl+Shift+O, or a middle-click on the tray icon), and Settings › Appearance (the accent colour and the sixteen dial readouts):

![On Air panel](docs/popover.png)
![Appearance](docs/appearance.png)

## What's new in 0.15.0-beta.11
- **OBS's own sound has a real Broadcast dial**: on the channel that carries what OBS plays, the dial moves all of OBS's
  own sound sources together in OBS, keeping their balance. Mute mutes them all; Sources still opens each one's fader.
- **A clearer voice chain**: an arc on each effect shows how hard it works, your voice flows through the chain as a band
  in your mic's colour, and IN and OUT meters show what the chain does to it.
- **The mix's name sits under each dial**, so the percent and dB are larger and "Broadcast" no longer runs into them.
- **Channel tiles show the app's own icon** (Discord on Chat) when one app owns the channel, and an icon for the
  channel's kind otherwise. All of it works the same in the Console and Clean looks.

### In beta.10

- **Sluice connects to OBS** through OBS's own WebSocket server (turn it on once in OBS: *Tools › WebSocket Server
  Settings*). OBS's sound sources appear in Sluice with their faders, a new one is set so that you hear it, the top bar
  says when you are live, and Sluice can add the channels OBS does not record.
- **Fixed** from a beta.9 report: two whole rows of cards at 1680×860; a false "OBS is in Broadcast"; Hear my stream with
  OBS recording channels one by one; the On Air panel from the tray's menu; Steam games without a name.
- **Mute buttons** are filled when muted, with a line through the icon: blue for you, red for your stream.
- **Shortcuts from anywhere**: Meta+Shift+O (On Air panel) and Meta+Shift+M (mute my microphone), set in KDE's shortcut
  settings.
- **Update in one click**: the update pill beside the version downloads the new version with its progress, then says
  Restart to update (right-click for what's new or to skip it). Sluice looks every hour, and the tray icon gets a blue dot.

### In beta.9

- **A second look, Clean** (*Settings › Appearance › Look*, or on the welcome screen): rounded panels, plain type and round
  mute buttons, shown at once. It can be **glass**: frosted panels over a quiet background (Aurora, Midnight, Graphite or
  your own picture), from 0 to 100%. The Console look is still there, and still the default.
- **Hear OBS's music and sounds**: the OBS card in *Set up your apps* says how (Monitor and Output), with live checks.
  OBS's own sound gets a channel that is muted in Broadcast, so your stream never gets it twice.
- **Fixed**: the empty box under Stream; a muted Listen that looked switched on (it is calm now; only a mute that leaves
  your stream is red); Chat's card, whose pink-red outline looked like an alarm.

![The Clean look with glass](docs/clean.png)

### In beta.8

- **The On Air panel opens from the window**: an **On Air** button in the top bar, *Window › On Air panel* and Ctrl+Shift+O.
  The tray icon is there whenever your desktop has a tray, and a middle-click on it opens the panel (KDE sends no
  double-click).
- **Nothing jumps**: muting your mic, a crackle or a warning no longer moves the top row or the top bar.
- **"Hear my stream"** is the one name for it everywhere, and the On Air panel matches the main window.
- **The report reads each microphone input on its own** (an input that carries data no longer spoils the rest), and
  Audio health reads your devices' sample rates.

### In beta.7

- **Headphones and Stream always fit**: the blocks get smaller in a short window, down to the smallest one.
- **Report a problem opens at once** and gathers the details in the background; the report has Audio health and Needs a
  look, and reads multi-input microphones right.
- **Calmer colours**: only a mute that takes something off your stream is red. Dials keep their text readable at every
  text size, and the limiter light waits for the limiter.

### In beta.6

From a UX review: the same look, easier to use.

- **Dials show the percent big and the dB small**, and a ring that looks half full is 50%. The bright mark is 100%; the
  boost past it shows in amber.
- **Headphones and Stream** replace Master out: where each goes at the top, a light under each dial (level OK, limiting
  peaks, too loud), and a muted stream you cannot miss.
- **Audio health** takes the Output panel's place: the delay, the quality and the crackles in plain words, the last 10
  minutes, and a one-tap fix when the sound crackles.
- **"Needs a look"** in the top bar: every warning, short, with its fix button, and the changes Sluice made, with Undo.
- **A welcome screen** with three questions, and **one question** in Settings › General: how should Sluice run?
- **Drag an app** onto another card to move it. Mute buttons turn red. Readable text everywhere, and a **Text size**
  setting.
- **OBS's sources come back** after Sluice restarts.

### In beta.5

- **Screen-share sound is left alone**: an app another program routed (Chrome into Discord's screen share, say) stays there.
- **The report's microphone levels are right** on PipeWire 1.6 (they read "nan dB", then "771 dB").
- **No early "OBS doesn't record" warning** while OBS reconnects after Sluice restarts.

### In beta.4

- **Set up your apps is a card per app**: what needs a look first (each with a button that fixes it or shows how), then
  Discord, OBS, games and browsers, and other calls, each with numbered steps in the app's own words, a checklist that ticks
  itself, and its switch. OBS shows the steps for the way you use it, with a live list of your channels for a source per
  channel.
- **A warning when OBS doesn't record a channel** that something plays on (a channel added after OBS was set up).
- **Fixed**: Chrome updated while running stayed on Desktop; reports showed "nan dB" for the microphone inputs and 0.0us in
  the pw-top table; the start-up time after starting in the tray.
- **The logo has no dark square** in the taskbar and the window's corner.

### In beta.3

From a beta tester's reports: setting up should be as simple as Elgato's, with no clicking from button to button.

- **Apps set themselves up.** Leave your apps on *Default*. OBS's Desktop Audio now gets all your channels except your mic
  (with Mic/Aux on Sluice: Mic, the stream has everything once), and a voice app that uses your microphone directly is
  switched to Sluice: Mic, with **Undo** beside the note. Both can be turned off.
- **Settings › Set up your apps** (it was Streaming) shows each app with a tick, or a warning and what to do, plus short steps
  for OBS with a source per channel. Warnings have a **How to fix** button that opens it.
- **New warnings**: OBS recording *Sluice: OBS* (its own monitoring: it hears itself), and OBS recording Desktop only.
- **Channel devices end in "for OBS"** (Sluice: Game for OBS), so Discord's microphone list makes clear which one is yours:
  Sluice: Mic.
- **A click on the tray icon opens the window** (the On Air panel is a double-click, or a setting), and **minimizing goes to the
  taskbar** like any app unless you choose the tray.
- **The version is on screen**: beside the name in the top bar (click it for what's new) and at the top of Settings › Updates.
- **File, Settings and ?** sit in boxes with icons, and the File and Help menus have the Settings window's look.
- **Bug reports** list each channel's apps and levels even without your settings, and how loud each input of your
  microphone's sound card is, so a mic on the wrong input pair shows at once.
- Fixed: the report and What's new windows were kept in memory after closing (a few MB each time), and the start-up times
  were wrong after the audio engine was put in.

What beta.2 fixed: on a setup with a loopback device (such as the Elgato Wave XLR's "Stereo" output), beta.1 moved on a setup with a loopback device (such as the Elgato Wave XLR's "Stereo" output), beta.1 moved
the loopback itself onto Sluice: Desktop and nothing was heard. Loopbacks and filters are now left alone.

What beta.1 brought:


The big rework, as a test version (the Beta channel only). **Sluice now talks to PipeWire itself**, with its own engine:
no JACK library, no PulseAudio modules and no pw-link any more.

- **New device names, all starting with "Sluice:".** Sluice: Desktop is your default output and Sluice: Mic your default
  microphone while Sluice runs, so every app goes through Sluice. In OBS, Sluice: Broadcast is your stream mix and every
  channel has its own device (Sluice: Game, Sluice: Chat); renaming a channel renames its device at once. OBS scenes made
  with 0.14 keep working.
- **Chrome and Discord no longer go silent.** WirePlumber's memory of where each app played is switched off while Sluice runs
  (and put back when it quits), and apps start on Sluice: Desktop, where they can always be heard.
- **One check for doubled audio** replaces the old warnings: if OBS records Sluice: Broadcast and also a part of it again, a
  warning in the top bar says what to turn off. Channel cards show an **OBS** badge while OBS records their device, and the
  Output panel says what OBS records.
- **File, Settings and Help** sit together at the top left. Settings has seven sections, with a new **Streaming** page that
  lists what OBS can record. **The audio buffer changes at once**, no restart.
- **The tray icon always opens something**: the On Air panel (or the window: Settings › General). The panel can be dragged,
  opens where you left it, can be pinned, and has your accent colour round it, as do the desktop widgets.
- **"Before Sluice can start"**: when something Sluice needs is missing, the window says what and how to install it, instead
  of quietly starting in demo mode.
- **The engine comes ready-built** in the release zip (x86_64): installing needs no Rust or clang.
- Retired: the Recording mix, the recording-device switches, the "Play to" switch, "Playing now" in the top bar, and VST3
  plugins in the Effects window for this beta (one already on a channel keeps working).

The full list, and every earlier version, is in [CHANGELOG.md](CHANGELOG.md) (also under *Help (?) › What's new*).

## Status: please read

Sluice is in beta: every 0.x version is. The mixing engine, effects, routing, the PipeWire connection and the interface are
covered by more than 1,100 automated tests, run on Python 3.10 to 3.14, and the interface is screenshotted
for this page. 0.15.0-beta.1 is the first version with Sluice's own PipeWire connection: it has been run against a real
PipeWire 1.0 and WirePlumber 0.4 in testing, and is now being tried on CachyOS (PipeWire 1.6, WirePlumber 0.5). Until it
has been confirmed there, treat it as a test version; Settings › Updates › Go back returns to 0.14.0-beta.5 in one click.
Not yet confirmed on real hardware: controller support, recording devices for channels other than Mic, and every
distribution other than Arch. If something does not work, use **Help (?) › Report a problem** (or
`sluice --report`) and send the file: see *Logs and bug reports* below.

## Install

Sluice needs a Linux desktop that runs **PipeWire** with **WirePlumber** (and pipewire-pulse, which most apps use) and
Python 3.10 or newer. Most current distributions qualify. It does **not** work on systems that still use plain PulseAudio
(Sluice says so), or on Alpine and other musl-based systems (the Python audio packages have no wheels for them). The release
zip carries Sluice's audio engine ready-built for x86_64; on another CPU, `install.sh` builds it, which needs Rust, clang and
PipeWire's development files (it says which packages).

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
environment and Sluice's audio engine), adds Sluice to your applications menu and writes the `sluice`
command in `~/.local/bin`. **Nothing it needs stays in the folder you downloaded**: at the end it offers to delete that
folder (it asks first, and never offers for a git clone), and the zip can go too. From then on everything is done
in the app: updates, going back a version, putting the engine in again and uninstalling.

Options: `--yes` skips the questions (and keeps the download folder), `--no-system` if you installed the packages yourself,
`--no-desktop` leaves the applications menu alone, `--in-place` installs in the folder itself (for working on Sluice's code).

**Installed before 0.12.0?** Sluice then runs from the folder you downloaded. *Settings › Updates › Move* moves it to its
own folder and deletes that one (your settings stay), restarting by itself; Sluice mentions this once.

### Supported distributions

| Family | System packages |
|---|---|
| Arch, CachyOS, Manjaro, EndeavourOS | `sudo pacman -S --needed python pipewire pipewire-pulse wireplumber xcb-util-cursor` |
| Debian, Ubuntu (22.04+), Linux Mint, Pop!_OS | `sudo apt install python3 python3-pip python3-venv pipewire pipewire-pulse wireplumber libxcb-cursor0 libgl1 libegl1 libxkbcommon-x11-0 libfontconfig1` |
| Fedora, Nobara | `sudo dnf install python3 python3-pip pipewire pipewire-pulseaudio wireplumber xcb-util-cursor mesa-libGL mesa-libEGL libxkbcommon-x11 fontconfig` |
| openSUSE | `sudo zypper install python3 python3-pip pipewire pipewire-pulseaudio wireplumber libxcb-cursor0 libGL1 libEGL1 libxkbcommon-x11-0 fontconfig` |

Only the Arch family has been run for real. The others use each distribution's documented package names and are
covered by unit tests, but if one is wrong for your release, tell me with `sluice --report`.
`sluice --diagnose` prints the right command for *your* distribution next to anything that is missing.

#### The setup check

*Settings › Audio › What Sluice needs* lists everything Sluice uses from your system: what each part is for, whether Sluice
needs it or can do without it, whether it is here (and why not), and the command that installs it on your distribution, with
a **Copy** button. Sluice never installs anything itself. If a part Sluice needs is missing when it starts, the window shows
**Before Sluice can start** with the same commands and a **Check again** button (and a link to try the demo meanwhile).
`sluice --diagnose`, the bug report and `install.sh` read the same list.

| Part | Needed? | What for |
|---|---|---|
| Sluice's audio engine | needed | its own connection to PipeWire: the devices, the links and the sound (it comes with Sluice) |
| PipeWire | needed | the sound system Sluice works inside |
| WirePlumber | needed | PipeWire's helper that connects apps to devices |
| KDE layer-shell (LayerShellQt) | optional, Plasma on Wayland | desktop widgets and the On Air panel that place themselves and stay on top |
| kwriteconfig6 (KConfig) | optional, Plasma | the KWin rule that keeps widgets on top without layer-shell |
| a system tray | optional | keeping Sluice in the tray when its window is closed |

#### Other distributions

You need: PipeWire with WirePlumber (and pipewire-pulse for your apps) running as your user, `python3-venv`, and the Qt
xcb helper library (`libxcb-cursor`). Then, in the unpacked folder:

```bash
python3 -m venv .venv && .venv/bin/pip install -e . && .venv/bin/python -m sluice.engine_install && .venv/bin/sluice --diagnose
```

#### Arch: the manual way

```bash
sudo pacman -S --needed python pipewire pipewire-pulse wireplumber xcb-util-cursor
python -m venv .venv && source .venv/bin/activate && pip install -e . && python -m sluice.engine_install
sluice --diagnose && sluice --demo && sluice
```

- The Python packages (PySide6, pedalboard, numpy) have wheels for recent Python versions on x86_64;
  a brand-new Python can lag (check with `python --version` if `pip install` complains).
- `pipewire-jack` and `libpulse` are no longer needed by Sluice (0.15.0); keep them if other programs use them.

## Microphones

The Mic channel starts on **System default**, so it follows whichever microphone your system uses: plug in a headset
that becomes the default and Sluice switches to it within a couple of seconds. Every connected microphone is also
listed in a channel's input menu, and a microphone that appears while Sluice is running is announced in the status
bar. A microphone is only listed if the sound system exposes it as an input: if a USB device shows up as speakers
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

*Settings › Set up your apps* lists them, with a **Copy name** button each and who records them right now. Record **either**
Sluice: Broadcast **or** the channels' own devices in OBS, not both: what Broadcast carries would be in the recording
twice (Sluice warns in the top bar if it is).

**Your own devices come back when Sluice quits**: the default output and microphone, PipeWire's buffer and WirePlumber's
memory are put back as they were (also after a crash, the next time Sluice starts or quits, and when you uninstall).
Renaming a channel renames its device at once, and OBS keeps it (the device underneath is the same). The node names OBS
remembers are the same as in 0.14 (`sluice_stream_mic`, `sluice_solo_game_mic`), so OBS scenes set up with 0.14 keep working.

## Setting up your apps

**Leave every app's speaker and microphone on *Default*.** Sluice is the default output and microphone while it runs, so
that is all most apps need. *Settings › Set up your apps* starts with what needs a look, each with a button that fixes it or shows how, then has a
card per app with numbered steps in that app's own words and a checklist that ticks itself. Two things Sluice sets up by itself (both can be switched off on that page):

- **OBS gets all your channels.** A fresh OBS records *Desktop Audio* and *Mic/Aux*. Desktop is Sluice: Desktop, which only
  has the apps on no channel, so on its own the stream would miss your browser, games, chat and music. When OBS records
  Sluice: Desktop and nothing else of Sluice's, Sluice points that recording at a hidden device with every channel except
  your microphones, at your Broadcast levels; with Mic/Aux on Sluice: Mic the stream has everything, once. If you add a
  channel's own device or Sluice: Broadcast in OBS, Desktop Audio goes back to Sluice: Desktop (you are setting up your
  own sources).
- **Voice apps use Sluice: Mic.** Discord, Zoom, Teams, Slack, Mumble, TeamSpeak, Steam and browser calls set to your
  microphone *by name* would skip your effects and Sluice's mute; Sluice switches them to Sluice: Mic and says so, with
  **Undo** (Sluice then leaves that app alone). OBS and recording software are never switched.

Both work like moving an app's sound: a target in PipeWire's metadata, taken back when Sluice quits.

**OBS with a source per channel** (to set each level in OBS, or record separate tracks): set Desktop Audio and Mic/Auxiliary
Audio to *Disabled*, then add an *Audio Input Capture* per channel (Sluice: Mic, Sluice: Game for OBS, ...). Don't add
Sluice: Broadcast as well (that would be twice) or *Sluice: OBS*, the channel OBS's own monitoring plays into: OBS would hear
itself, and Sluice warns about both.

**Connecting Sluice to OBS.** OBS has a remote control built in (OBS 28 and newer). In OBS, open *Tools › WebSocket Server
Settings* and turn on **Enable WebSocket server**; leave authentication on. Sluice reads the port and the password from
OBS's own settings and connects by itself whenever OBS is open (it never saves the password). Connected, the OBS channel's
card has **OBS sources**: every sound source inside OBS with its fader (the level on your stream), Mute, a level and "I
hear it". A media or browser source you add in OBS is set to Monitor and Output by itself, once. *Set up your apps › OBS*
shows the state of the connection, names the channels OBS does not record and can add them to OBS, and can turn the
connection off.

**Hearing OBS's music and sounds.** Music or sounds you add as a source in OBS (a start page, alerts, a video) go to your
stream inside OBS; you hear them only if OBS also plays them. In OBS: *Edit › Advanced Audio Properties*, set the source's
Audio Monitoring to **Monitor and Output**, and leave *File › Settings › Audio › Advanced › Monitoring Device* on Default.
On the OBS card in *Set up your apps*, **Give OBS a channel** puts that sound on a channel named OBS, muted in Broadcast (OBS
has it already; in Broadcast your stream could get it twice). Its Listen dial sets how loud you hear it. If a channel OBS
plays into is in Broadcast, *Needs a look* says so, with a button that mutes it there.

## Starting Sluice from the desktop

`install.sh` adds Sluice to the applications menu (since 0.12.0; `--no-desktop` skips it). To add it later, use
*Settings › General › Add Sluice to the applications menu* or run `sluice --install-desktop`. It writes a
launcher and an icon into your own folders (`~/.local/share/applications` and `~/.local/share/icons`), and nothing needs
root. Then search for **Sluice** in your launcher. `sluice --uninstall-desktop` removes both again.

**If clicking it does nothing:** the menu entry has no terminal, so any error would vanish. Sluice's launcher keeps
them in `~/.local/state/sluice/launcher.log`; read the last lines (`tail -20 ~/.local/state/sluice/launcher.log`). The most
common causes are a Sluice already running (look for the window on another workspace, or run `sluice --cleanup`) and a
launcher left from an older version or a deleted folder: run `sluice --diagnose`, which checks the launcher, then
`sluice --install-desktop` again.

## Saving

Your layout (channels, levels, effects, devices) saves itself a few seconds after every change, and again when you
quit, so a crash or a power cut loses almost nothing. *File › Save settings* (Ctrl+S) saves right now. *File › Import settings*
is the one exception: after an import, Sluice keeps the imported file until you save or restart.

**Earlier versions.** Before a save replaces the settings file, Sluice keeps the old one in
`~/.config/sluice/backups/`, at most one new version every 15 minutes and only if something actually changed. It keeps
the **last 5** and deletes older ones by itself; the copy made just before 0.15 first saved your settings is kept as well,
marked *before 0.15*. *File › Restore earlier settings* lists them by time and number of
channels; choosing one makes it the saved settings (your current ones go to `config.before-import.json`) and takes
effect the next time Sluice starts. *File › Export settings* never makes backups.

## Running in the background

*Settings › General* holds these choices in one place.

**When I close the window:** **Quit Sluice** (the default; the virtual devices are removed and your own devices are the
defaults again), **Keep running in the taskbar**, so the mixer keeps working while the window is out of the way (click it in the
taskbar to bring it back), or **Keep running in the tray**. In tray mode Sluice puts an icon in the system tray; closing *or
minimizing* (if you choose it) the window hides it there. Starting Sluice a second time also brings the window back. *File › Quit* (Ctrl+Q)
always quits. If your desktop has no system tray (some GNOME setups need an
extension for it), the menu says so and Sluice minimizes to the taskbar instead, so the window can never get lost.

**When I minimize the window:** **Keep it in the taskbar** (the default since 0.15.0-beta.3, as in any app) or **Hide it in
the tray** (with the tray icon on).

**A click on the tray icon** opens the window; a middle-click opens the **On Air panel** (your microphone, what OBS hears
with a slider per channel, Hear my stream and Mute stream). *Settings › General › Tray icon click* swaps the two. The panel
also opens from the **On Air** button in the top bar, *Window › On Air panel* and Ctrl+Shift+O (while Sluice's window is in
front), tray or not. From anywhere, even inside a game, the desktop runs it: KDE lists **On Air panel** (Meta+Shift+O) and
**Mute my microphone** (Meta+Shift+M) under *System Settings › Keyboard › Shortcuts › Sluice* (log out and in once if they
are not there; Sluice must be in the applications menu). On other desktops, give a key to the commands `sluice --on-air`
and `sluice --mute-mic`. The tray icon is
there whenever your desktop has a tray. Drag the panel anywhere: it
opens there next time (on each screen). **Pin** keeps it open when you click elsewhere; × or Escape puts it back in the tray.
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

## First run, step by step

1. Start `sluice`. In the **Listen** mix, pick your headphones in the device list (or leave *Default*).
2. **Mic** channel: it already uses your default microphone and already has the recommended voice chain (open
   *Effects* to see or change it). Its Listen mute is on so you do not hear yourself. Open *Effects > Noise Gate* and
   press **Measure my room...** once, with your usual background noise on and while you stay quiet: it sets the gate for
   your room and microphone (see *Effects* below).
3. Play some music. It plays on **Desktop** (every app on no other channel does). On the Music channel choose
   *⋯ › Add app or device › App or game* and pick the player. From then on that app always goes to the Music channel,
   even after a restart.
4. Lower **Music** in the *Broadcast* column only (turn **LINK** off first) and your audience hears it quietly
   while you hear it at full volume.
5. In OBS add an *Audio Input Capture* and choose **Sluice: Broadcast** (everything your audience should hear). Discord and
   games already use **Sluice: Mic** (your microphone with its effects), the default microphone while Sluice runs.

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
4. Put **one** app on a channel. Confirm it moves, then remove it (*⋯ › Remove from channel*) and confirm it goes back to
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
- **Uninstall:** *Settings › Help & about › Uninstall* or `./uninstall.sh` (see *Uninstalling* below). It removes everything Sluice put on your computer and tells you when nothing is left.

## The menus

**File**, **Settings** and **?** (Help) sit together at the top left; the update button is at the top right (only when there is
an update). Everything works from the keyboard (the arrow keys or Tab to move, Enter or Space to use, Escape to close), and
**Ctrl+K** searches every command Sluice has: type a few letters ("mute mic", "accent") and press Enter. **?** opens the
keyboard shortcuts.

| Where | What is in it |
|---|---|
| **File** | Save settings (Ctrl+S), Import settings, Export settings, Restore earlier settings, Reset all settings, Open folder, Refresh devices and apps (F5), Desktop widgets, Full screen (F11), Hide to tray (Ctrl+W), Quit (Ctrl+Q) |
| **Settings** (Ctrl+,) | *General* (starting at login, closing the window, the tray icon, the applications menu), *Audio* (the buffer, your default devices, what Sluice needs), *Streaming* (what OBS can record, read only), *Appearance* (the look, glass and its background, the accent colour, the dial readout, smoothness, reduce effects, how levels are shown), *Controllers* (MIDI, Stream Deck, a mute key anywhere), *Updates* (looking for new versions, the notification, updating automatically, which versions, going back, the engine) and *Help & about* (reports, privacy, about, what's new, and the red Uninstall box, last) |
| **? (Help)** | Report a problem, What's new, Keyboard shortcuts (F1 or ?), Show the tour, About Sluice; then I heard a glitch (Ctrl+Shift+G), the Discord and the GitHub page |

The quick mutes have keys everywhere in the window: Mute my mic (Ctrl+M), Listen (Ctrl+Shift+L), Broadcast (Ctrl+Shift+B),
Hear my stream (Ctrl+H), On Air panel (Ctrl+Shift+O), Add channel (Ctrl+N). Settings are saved automatically a few seconds after every change and when
you quit (see *Saving*). **Import settings** checks the file, keeps your current settings as `config.before-import.json`, and
takes effect the next time Sluice starts; quitting does not overwrite the imported file.

## Uninstalling

*Settings › Help & about › Uninstall* (or `sluice --uninstall`, or `./uninstall.sh`) opens one window that lists exactly
what it will remove: the launcher and apps-menu entry, autostart, the `sluice` command, anything Sluice still had changed
(your default devices, PipeWire's buffer, WirePlumber's memory are put back), and the
install folder (`~/.local/share/sluice`). **Your settings and logs are kept** unless you tick *Also delete my settings and
logs*. *Also clear download caches* (pip and cargo) is off by default, because other programs share them. If the install folder
is a git clone, Sluice asks whether to delete the `.git` folder too. Sluice closes, removes itself a moment later, checks that
nothing was missed and says so in a notification. What stays: system packages you installed (PipeWire, WirePlumber),
shared caches, and files Sluice did not create.
From a terminal, in the install folder: `./uninstall.sh [--keep-settings] [--clear-caches] [--remove-git-folder] [--dry-run] [--yes]`
(`--dry-run` only lists, `--yes` does not ask).

## Desktop widgets

*File › Desktop widgets* puts small windows on your desktop, so the big window can stay closed: a microphone mute button, a volume dial
for each mix, a list of every channel, one mix (its slider, Mute and the Limiter) or one channel (a slider and a mute for each mix).
Drag a widget by its edge to move it; drag or scroll a slider to change a level; right-click for its menu. Widgets snap to the screen's
edges and to each other, and remember where they were on each screen. They follow the window's look, with an outline in your
accent colour.

**KDE Plasma on Wayland.** Wayland does not let an ordinary window place itself, and "keep on top" is only a request there. Sluice uses
KDE's own layer-shell (the way Plasma's panels and widgets are made) when the `layer-shell-qt` package is installed, which it usually is
with Plasma 6: then widgets go where you drop them, stay on their screen, stay on top and never take the keyboard from your game. Without
it they are ordinary windows; right-click one and choose *Keep widgets on top on KDE…* and Sluice adds a KWin window rule that keeps them
on top. *Help (?) › Report a problem* says which of the two your widgets use, and why. On X11 desktops widgets place themselves and stay on
top without either.

**Moving widgets.** Drag a widget by any part that is not a slider or a button (the pointer shows an open hand). It snaps to the screen's
edges and to other widgets when you let go. *Ctrl+Shift+W* puts all your widgets away and brings the same ones back, even after a restart.

**Taskbar and tray.** With *When I close the window: keep running in the tray*, minimizing Sluice hides it into the tray too. On Wayland
the desktop never tells an app it was minimized, so Sluice watches for KWin suspending the window instead; *Ctrl+W* (or *File ›
Hide to tray*) always works. Desktop widgets stay out of the taskbar and Alt-Tab.

## Appearance

Sluice has two looks. *Settings › Appearance* has their choices:

- **Look**: **Console** (cut corners, capitals and glowing dials: the default) or **Clean** (rounded panels, plain type and
  round mute buttons). They do exactly the same things, and the change shows at once.
- **Glass** (the Clean look): 0% is solid panels. Higher shows a background behind the window's content, frosted under every
  panel; a dark tint stays behind the words, so they read at every strength.
- **Background** (under the glass): Aurora, Midnight, Graphite or your own picture, which Sluice darkens and softens (the
  file is not changed).
- **Accent colour**: Plasma (violet, the default), Arc (cyan), Nebula (pink), Toxic (lime), Solar (yellow) or Chrome (silver).
  The colours that mean something never change: Listen blue, Broadcast orange, muted red, live green.
- **Dial readout** (the Console look): the small live display under the number in every dial, sixteen styles from pulse bars to a turning atom. One
  on every channel, each channel its own, or *Auto by type* (a heartbeat for voices, warp rings for games, a spectrum for music).
- **Reduce effects**: no glow, grid, scan lines or turning rings, and the readouts hold still.

The dials: drag up or down (Shift: finer), or select one and use the mouse
wheel or the arrow keys; Home or a double-click puts it back to 0 dB; Enter or a right-click lets you type a level. The window is
at least 1000 × 680 pixels.

The skins (Calm, Tile), the layouts (Columns, Rows, the compact list) and the themes of 0.13 were replaced by these in 0.14.0.

## Dropouts

The status bar counts *dropouts*: moments when the audio could not keep up, which sound like a click or a gap. A few while Sluice starts or while
you add effects are normal and are not counted. If the number keeps climbing, choose a larger buffer in *Settings › Audio* (it changes at once),
or check that nothing else is hogging the CPU.

A dropout (an "xrun") means the audio was late once. Any program can cause one, not only Sluice. After three or more,
the status bar says whether Sluice's own processing was close to the time it has ("mostly Sluice") or not ("mostly
elsewhere"). To see who is responsible, run `pw-top` in a terminal while it happens, or raise the buffer in *Settings › Audio*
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
in bug reports. **Settings › Updates › Check now** runs when you click it: it asks GitHub for the newest release
on your channel and tells you whether yours is current. If a newer one exists it shows **what that version
changes** (its release notes) with an **Update now** button and a button to open the download page. Nothing is sent
except that request. For a different release feed, set `SLUICE_UPDATE_URL`.

**Update now** downloads the release zip and its `.sha256` file from github.com over https and stops unless they match,
unpacks it into a `.update` folder inside the Sluice folder, starts the new code once to see that it loads, and then
asks you to restart. *Later* installs it the next time you close Sluice; Sluice never swaps its own files while it runs.
The old files are kept in `.previous`, and **Settings › Updates › Go back to the previous version** (or `sluice --rollback`) restores
them. Your settings and `.venv` are not touched; if the new version needs another Python package, it is installed first,
and nothing changes if that fails. The checksum catches a damaged or cut-off download; it cannot catch a release that was
tampered with on GitHub itself. A copy that is a git checkout (update it with `git pull`) or sits in a folder Sluice
cannot write to is never changed by the updater, and versions before 0.9.1 cannot update themselves: install 0.9.1 from the
zip once.

**Stable or Beta** (since 0.12.2): *Settings › Updates › Which versions* chooses what Sluice looks for. **Stable** (the
default) gets only tested releases. **Beta** also gets test versions (pre-releases such as `0.13.0-beta.1`) before they are
released. Switching from Beta back to Stable while running a test version asks whether to **go to the latest stable now**
(an older version number, but tested) or **stay until stable is newer**, when the normal update simply carries on.

**Settings › Updates › Update automatically when a new version is found** is off by default. When it is on, Sluice asks GitHub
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
| `~/.local/state/sluice/crash.log` | a Python traceback if Sluice itself crashes natively, for example inside a VST3 plugin. Each run adds a dated line, so a trace belongs to the session above it. |
| `~/.local/state/sluice/running` | exists while Sluice runs; if it is still there at the next start, the last run did not end normally and Sluice logs a warning |

Normal runs log the important events. `sluice --debug` also logs every connection and command, and prints them in
the terminal: use it when something does not connect. Nothing is ever logged from the audio thread.

**To report a bug:** use **Help (?) › Report a problem** in the window, or run `sluice --report`. The file has the
self-check results, versions, Sluice's devices and connections, your settings, CPU and USB details, how much CPU and memory
Sluice itself uses (see below), and this session's log (with the end of the one before it). It
contains device names, app names and plugin paths, so look it over before sharing. Please also say what you did,
what you expected, and what happened (silence, crackling, the wrong output...). If a plugin crashed it, send
`crash.log` too. **File › Open folder › Logs** opens the folder.

**Sluice's own efficiency.** The first lines of the report carry a one-line summary (for example *Efficiency: CPU 1.2% of one core
on average, RAM 180 MB (peak 210), audio load 4% average, 18% worst, no flags.*) and a section further down gives the detail: CPU
(a percent of one core, the audio thread and helper programs included) with the window open and with it hidden, memory now and at its peak, how much of
each audio block Sluice's own processing uses, how many meter updates a second it makes, where the CPU went (the window, the audio callback,
other threads and helper programs) with the threads listed by name, how often it starts a helper program and what those cost, and
which features were on (counts only:
no device, app or channel names, and no audio). *Flags* name anything that looks wasteful, such as a hidden window using CPU,
memory that keeps growing. A running Sluice keeps this in memory and saves a small snapshot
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

**MIDI faders, knobs and pads.** Open **Settings › Controllers**, choose what the control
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

Every channel has its own device for recorders: **Sluice: Mic**, **Sluice: Game for OBS** and so on (*Settings › Set up
your apps* lists them). In OBS, set Desktop Audio and Mic/Auxiliary Audio to *Disabled* first. In OBS add one *Audio Input Capture* per channel and pick the matching device, then record them as separate tracks.
Don't also record Sluice: Broadcast, or those channels are in the recording twice (Sluice warns in the top bar).

Each one carries only that channel, after its effects, and follows the channel's Broadcast dial and mute (and the whole
Broadcast's), so muting Broadcast mutes it in OBS too. Sluice: Mic is the exception: it is the default microphone, so voice
chats keep working when Broadcast is muted; *Mute my microphone* (Ctrl+M) mutes it. A channel card shows an **OBS** badge
while OBS records its device. The devices exist only while Sluice is running.

## Faders and meters

The fader has more travel where you actually mix: 0 dB sits three quarters of the way up, -20 dB about a third of the
way up, and the top goes to +12 dB. The wheel moves 1 dB per step and double-click returns to 0 dB. Meters show the peak
level on a 60 dB scale; the bar falls back at about 20 dB a second and a thin line holds the highest recent peak for a
moment.

## VST3 plugins

VST3 plugins are not offered in 0.15.0-beta.1: the Effects window's *Add* lists the built-in effects only, while Sluice's own
engine learns to host plugins. A plugin already on a channel from 0.14 still loads and runs (with pedalboard, as before).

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

- **The buffer is PipeWire's.** *Settings › Audio* sets PipeWire's buffer (512 frames, about 10 ms, by default) for the whole
  graph while Sluice runs, and puts it back when it quits. If you hear crackles, watch the *dropouts* counter and try 1024.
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
  that works while a game has focus must come from your desktop: bind `sluice ctl mic-mute toggle` (*Settings › Controllers*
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
  the status bar and log.

## Troubleshooting

```bash
sluice --diagnose                    # checks the engine, PipeWire, WirePlumber, sound card inputs and the launcher
sluice --debug                       # log every connection and command
sluice --report                      # save a bug report file (also in the Help menu)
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
memory, most of it Qt, numpy and the effects engine. Meters stop redrawing when the window is minimised or hidden, a
channel with no sound for 6 seconds stops running its effects, and the controller reader sleeps unless a controller is
plugged in.
What you can tune: the buffer in *Settings › Audio* (larger = lighter on the CPU, a little more delay; 512 is the default, 1024
is fine for listening only) and fewer effects on channels you do not use.
Background work is a 2-second device check and a 0.5-second rules check; the connections are checked when PipeWire reports a
change, which Sluice hears on its own connection (0.15.0: no helper programs run in the background).

## Development

`pip install -e ".[dev]"`, then `pytest` (no audio server needed). How the code is laid out, how to run it in demo mode and how to publish a
release are in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md); the audio engine is in [docs/RUST.md](docs/RUST.md).
`bash scripts/check.sh pipewire` runs Sluice against a private PipeWire it starts (never your desktop's).

## Roadmap

A gate and reducers that keep adjusting themselves while you play (today *Measure my room* is a one-time
measurement), a global mute key inside Sluice itself (through the desktop's global-shortcuts portal), VST3 plugins in Sluice's
own engine, per-app volume inside a channel,
a de-esser, auto-assigning apps by rules, and an AUR package (so it installs like any other app).

## Name

Sluice was called pwmix while it was being built. On first start it copies your settings (channels, effects and
controller bindings) from `~/.config/pwmix` if there are no Sluice settings yet; the old folder is left alone. The
virtual devices now start with `Sluice` and `sluice_`, so choose **Sluice: Broadcast** again in OBS.

## License and notices

GPL-3.0-or-later. See `LICENSE`. pedalboard is GPLv3 as well, which is why Sluice uses the same license.

The S in the logo is the letter from the font [Inter](https://rsms.me/inter/) Bold, converted to a shape. Inter is licensed under the SIL Open Font License 1.1, which allows this.

Sluice is an independent project. It is written from scratch, contains no code or artwork from other mixer
applications, and is not affiliated with or endorsed by any other audio-software vendor.

VST is a registered trademark of Steinberg Media Technologies GmbH. It is used here only to say which
plugin format Sluice can load. PipeWire, JACK, PulseAudio and other names belong to their respective projects.
