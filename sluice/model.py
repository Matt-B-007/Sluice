# SPDX-License-Identifier: GPL-3.0-or-later
"""Mixer data model: channels and mixes.

Pure Python: no Qt, no audio server, no DSP, so everything here is unit-testable.

Concepts
--------
* A **channel** is one thing you want to control: "Mic", "Game", "Music", "Chat"...
  Audio gets into a channel from *sources*: capture **devices** you add to it, and
  **apps** you assign to it (each channel owns a virtual output device that
  assigned apps play into). A channel has an **effect chain** (built-in effects
  and VST3 plugins) and its own level + mute **per mix**.
* A **mix** is a finished output. ``monitor`` goes to your headphones/speakers;
  ``stream`` goes to a virtual microphone that OBS, Discord, etc. record from.

Device convention (the ``device`` / ``devices`` entries):
  * ``None`` - disabled (mixes only)
  * ``""``   - follow the system default device
  * ``"name"`` - a specific PulseAudio/PipeWire device name
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from . import looks

LEVEL_UNITS = ("both", "db", "percent")  # 0.12.3: how levels are shown
TEXT_SIZES = ("normal", "large", "larger")  # 0.15.0-beta.6: Settings › Appearance › Text size

# 0.14.0: the console look's choices (their colours and pictures are in ui_hud and ui_readouts)
ACCENT_KEYS = ("plasma", "arc", "nebula", "toxic", "solar", "chrome")
READOUT_LETTERS = tuple("ABCDEFGHIJKLMNOP")
READOUT_MODES = ("all", "each", "auto")
MIN_DB = -60.0
MAX_DB = 12.0
CONFIG_VERSION = 2
BUFFER_CHOICES = (256, 512, 1024, 2048)  # audio block sizes (frames) the user can pick; bigger = less CPU, more delay
DEFAULT_BUFFER = 512
CLOSE_CHOICES = ("quit", "minimize", "tray")  # what closing the window does
DEFAULT_CLOSE = "quit"

MONITOR = "monitor"
STREAM = "stream"
RECORDING = "recording"  # 0.14's optional third mix (retired in 0.15.0: settings that had it load without it)
DESKTOP = "desktop"  # 0.15.0: the channel for every app on no other channel; its input is "Sluice: Desktop", the default output

# Every object sluice creates in the audio server starts with this prefix.
PREFIX = "sluice_"
# The working name was "pwmix"; devices it left behind (after a crash) can be removed with ``sluice --cleanup``.
LEGACY_PREFIX = "pwmix_"

# 0.13.1: no blue (Sluice's accent is blue now, and a blue card would look selected); channels made before keep their colour
# 0.15.0-beta.9: no pink-red either. The fifth colour (Chat's, in the usual set-up) was #ff6b9a, so close to the red of a mute
# that leaves the stream that its card looked like an alarm. It is lime now, and a channel saved with the old colour gets
# the new one when the settings are read (RETIRED_COLORS).
CHANNEL_COLORS = ["#2dd4bf", "#3ddc84", "#ff9f43", "#b78cff", "#a3e635", "#f5c542", "#e879f9", "#8aa0b8"]
RETIRED_COLORS = {"#ff6b9a": "#a3e635"}


def db_to_linear(db: float) -> float:
    """Convert decibels to a linear gain. At or below MIN_DB the result is 0 (silence)."""
    if db <= MIN_DB:
        return 0.0
    return 10.0 ** (db / 20.0)


def linear_to_db(linear: float) -> float:
    """Convert a linear amplitude to decibels, floored at MIN_DB."""
    if linear <= 0.0:
        return MIN_DB
    return max(MIN_DB, 20.0 * math.log10(linear))


def clamp_db(db: float) -> float:
    return max(MIN_DB, min(MAX_DB, float(db)))


def config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")
    return Path(base) / "sluice" / "config.json"


def migrate_legacy_settings(target: Path) -> bool:
    """Sluice was called pwmix at first. If there are no Sluice settings yet but pwmix ones exist, copy them
    over (copies only: the old folder is left alone). Returns True when something was copied."""
    import shutil

    target = Path(target)
    old_dir = target.parent.parent / "pwmix"
    if target.exists() or not (old_dir / "config.json").is_file():
        return False
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        for name in ("config.json", "controls.json"):
            if (old_dir / name).is_file():
                shutil.copy2(old_dir / name, target.parent / name)
        return True
    except OSError:
        return False


# ---------------------------------------------------------------------- effects
@dataclass
class Effect:
    """One entry in a channel's effect chain (the saved description, not the live plugin)."""

    id: str
    kind: str  # "builtin" (0.15.0-beta.13: the only kind; VST3 plugins are no longer loaded)
    name: str
    type: str = ""  # builtin effect type, e.g. "compressor"
    path: str = ""  # (unused since 0.15.0-beta.13: a VST3 bundle's path)
    plugin_name: str = ""  # (unused since 0.15.0-beta.13)
    bypass: bool = False
    params: dict = field(default_factory=dict)  # builtin parameter values
    state: str = ""  # (unused since 0.15.0-beta.13)


def new_effect_id() -> str:
    return uuid.uuid4().hex[:8]


# Built-in effects always run in this order, which is the usual order for a voice (trim the level, remove
# rumble, gate the room noise, shape the tone, even out the level, catch the peaks). VST3 plugins are not
# part of it: they stay wherever you put them.
BUILTIN_ORDER = ("gain", "highpass", "echo_reducer", "noise_reducer", "noise_gate", "eq", "deesser", "compressor", "limiter")
BUILTIN_NAMES = {
    "gain": "Gain",
    "highpass": "High-pass",
    "echo_reducer": "Echo Reducer",
    "noise_reducer": "Noise Reducer",
    "noise_gate": "Noise Gate",
    "eq": "3-Band EQ",
    "deesser": "De-esser",  # 0.15.0-beta.13
    "compressor": "Compressor",
    "limiter": "Limiter",
}
VOICE_CHAIN = ("highpass", "echo_reducer", "noise_reducer", "noise_gate", "eq", "compressor", "limiter")


def canonical_order(effects: list) -> list:
    """The same effects with the built-in ones in the fixed order above. They keep the slots they occupied and
    VST3 plugins do not move."""
    rank = {key: i for i, key in enumerate(BUILTIN_ORDER)}
    slots = [i for i, e in enumerate(effects) if e.kind == "builtin"]
    ordered = sorted((effects[i] for i in slots), key=lambda e: rank.get(e.type, len(rank)))  # stable
    result = list(effects)
    for slot, effect in zip(slots, ordered):
        result[slot] = effect
    return result


def voice_chain_effects(stable_ids: bool = False) -> list:
    """A fresh recommended voice chain; every setting starts at the effect's default.
    ``stable_ids`` gives the same ids every time (used for the factory layout, so two defaults compare equal)."""
    return [
        Effect(f"voice-{key}" if stable_ids else new_effect_id(), "builtin", BUILTIN_NAMES[key], type=key) for key in VOICE_CHAIN
    ]


# ---------------------------------------------------------------------- channels
@dataclass
class Channel:
    id: str
    label: str
    color: str = CHANNEL_COLORS[0]
    devices: list = field(default_factory=list)  # capture devices ("" = system default mic)
    apps: list = field(default_factory=list)  # app keys (lower-case binary or app name)
    effects: list = field(default_factory=list)  # list[Effect]
    levels: dict = field(default_factory=dict)  # mix id -> dB
    mutes: dict = field(default_factory=dict)  # mix id -> bool
    linked: bool = True  # moving one fader moves the other mix's fader too
    separate: bool = False  # also offered as its own recording device ("Sluice Mic only") for OBS and other recorders

    @property
    def is_desktop(self) -> bool:
        return self.id == DESKTOP

    @property
    def sink_name(self) -> str:
        """The virtual output device apps assigned to this channel play into (hidden; 0.15.0: the Desktop channel's is
        "Sluice: Desktop", the system's default output, which every app not on another channel plays into)."""
        return f"{PREFIX}desktop" if self.is_desktop else f"{PREFIX}ch_{self.id}"

    @property
    def description(self) -> str:
        """The input device's name: "Sluice: Desktop" for the Desktop channel (listed, the default output), else "Play to
        Sluice (Game)" (hidden: apps are sent to it by Sluice, and no app or desktop lists it)."""
        return "Sluice: Desktop" if self.is_desktop else f"Play to Sluice ({self.label})"

    @property
    def solo_sink_name(self) -> str:
        """The virtual device behind this channel's own recording source (only used while ``separate`` is on)."""
        return f"{PREFIX}solo_{self.id}"

    @property
    def solo_description(self) -> str:
        """What OBS, Discord and other recorders show as an input device for this channel alone: "Sluice: Game" (0.15.0;
        "Sluice (Game)" before). The microphone channel's is "Sluice: Mic", the system's default microphone.

        0.15.0-beta.3: a channel without a microphone is "Sluice: Game for OBS": every app lists these as microphones (Linux
        cannot show a device to OBS and hide it from Discord), and a beta report asked why Discord offered Game and Chat as a
        mic. A channel with a microphone keeps the plain name ("Sluice: Mic"): that one is meant for Discord and the rest."""
        if self.devices or self.label.strip().lower().endswith("obs"):  # (not "Sluice: OBS for OBS")
            return f"Sluice: {self.label}"
        return f"Sluice: {self.label} for OBS"

    @property
    def solo_sink_description(self) -> str:
        """The name of the channel's own device as the system knows it (0.15.0: one device, "Sluice: Game", the same name as
        the input OBS records; 0.13.1 to 0.14 had a second "Sluice (Game) for OBS" beside it)."""
        return self.solo_description


WIDGET_KINDS = ("mic", "dial", "strip", "channel", "mix")  # the desktop widgets (ui_widgets); channel and mix are new in 0.11.5
MAX_DESKTOP_WIDGETS = 12


def clean_widget_spec(spec) -> dict | None:
    """A saved widget description made safe, or None if it is not one."""
    if not isinstance(spec, dict) or spec.get("kind") not in WIDGET_KINDS:
        return None

    def text(key):
        value = spec.get(key)
        return value if isinstance(value, str) and 0 < len(value) <= 60 else None

    def number(key):
        value = spec.get(key)
        return value if isinstance(value, int) and not isinstance(value, bool) and -5000 <= value <= 20000 else None

    out = {"kind": spec["kind"], "mix": text("mix"), "channel": text("channel"), "x": number("x"), "y": number("y")}
    if spec["kind"] == "channel" and out["channel"] is None:
        return None  # a channel widget is for one channel
    from .desktop_place import clean_places

    places = clean_places(spec.get("places"))
    if places:  # where it was on each screen (0.11.5)
        out["places"] = places
        if text("screen") in places:
            out["screen"] = text("screen")
    return out


@dataclass
class Mix:
    id: str
    label: str
    kind: str  # MONITOR (a real output device) or STREAM (virtual mic)
    device: Optional[str] = None
    gain_db: float = 0.0
    mute: bool = False
    limiter: bool = True

    @property
    def sink_name(self) -> Optional[str]:
        return f"{PREFIX}{self.id}" if self.kind == STREAM else None

    @property
    def description(self) -> str:
        return f"Sluice: {self.label}"

    @property
    def source_description(self) -> str:
        """The microphone-style device OBS records the mix from: "Sluice: Broadcast" (0.15.0; "Sluice (Broadcast)" before)."""
        return f"Sluice: {self.label}"


def slugify(label: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")[:16]
    return slug or "channel"


_ID_RE = re.compile(r"^[a-z0-9_]{1,24}$")
_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


class Mixer:
    def __init__(self, channels: list, mixes: list):
        self.channels = channels
        self.mixes = mixes
        self.vst3_folders: list = []  # (unused since 0.15.0-beta.13; kept in the file so going back a version loses nothing)
        # 0.15.0-beta.13: VST3 plugins found on channels when the settings were read: [(channel id, the saved entry)]. Kept
        # in the settings file (so nothing is lost), never loaded. ``dropped_plugins`` is those taken off a chain in this
        # reading, [(channel label, plugin name)], for the one-time note; it is not saved.
        self.retired_effects: list = []
        self.dropped_plugins: list = []
        self.hints_seen: list = []  # one-time tips already shown (they are only ever shown once)
        self.app_names: dict = {}  # 0.15.0-beta.10: names seen for Steam games the list of programs does not know
        self.obs_connect = True  # 0.15.0-beta.10: connect to OBS's WebSocket server when it is on (Set up your apps › OBS)
        self.obs_sources_seen: list = []  # OBS sound sources already set to Monitor and Output once (never forced again)
        self.buffer_frames = DEFAULT_BUFFER  # 0.15.0: PipeWire's buffer while Sluice runs (set at every start, and at once)
        self.update_channel = "stable"  # 0.12.2: "stable" (full releases) or "beta" (pre-releases too)
        self.level_units = "both"  # 0.12.3: levels shown in "db", "percent" or "both"
        self.text_size = ""  # 0.15.0-beta.6: "normal", "large" or "larger" ("" until chosen: it follows the system's text size)
        self.devices_follow_broadcast = True  # 0.12.4: an app channel's recording device follows its Broadcast fader and mute
        # 0.12.6: app channels get their own recording device ("Sluice (Game)" for OBS) unless this is turned off
        self.auto_update = False  # download new releases in the background and install them when Sluice closes (off by default)
        # 0.13.1 (House Standard): a daily look for a new version (on by default; it only shows the update pill), the last
        # time one was made, and a version the person chose to skip
        self.check_daily = True
        # 0.13.1-beta.2: the "Play to Sluice (X)" devices are hidden from OBS, apps' own sound menus and the desktop's sound
        # settings (Sluice moves apps onto them itself). On: listed as output devices again, to pick one by hand in an app.
        # 0.15.0: what a click on the tray icon opens ("panel": the On Air panel, "window": the main window; a double-click
        # opens the other), whether the On Air panel stays open (pinned), where it was dragged to (per screen), and the
        # version whose "What's new" screen has been seen
        # 0.15.0-beta.3: a click opens the window by default (a beta report: clicking the icon "did not open the main window")
        self.tray_click = "window"
        # 0.15.0-beta.3: what minimizing does. False: the window goes to the taskbar as in any app; True: it hides in the tray
        # (0.15.0-beta.2 always hid it, and a click on the tray icon then opened the On Air panel, not the window)
        self.minimize_to_tray = False
        # 0.15.0-beta.3: apps set up by Sluice itself, so they can be left on Default. OBS's Desktop Audio gets every channel
        # but the microphone when OBS records nothing else from Sluice; voice apps (Discord, Zoom...) that record your
        # microphone directly are moved to Sluice: Mic. ``mic_auto_skip``: the apps someone pressed Undo for (left alone).
        self.obs_desktop_auto = True
        self.voice_mic_auto = True
        self.mic_auto_skip: list = []
        self.panel_pinned = False
        self.panel_places: dict = {}
        self.update_notify = True  # 0.15.0: a desktop notification when a new version is found (held back while OBS records)
        self.notified_version = ""  # the newest version a notification was shown for (each version is told once)
        self.last_update_check = 0.0
        self.skipped_version = ""
        self.layout = "columns"  # how the channels are laid out: "columns" (a card each) or "rows" (a line each); a saved "free" (gone in 0.11.5) loads as columns
        self.widget_skin = ""  # 0.11.6: the desktop widgets' own skin; "" is the same as the window
        self.widget_theme = ""  # ...and their own theme; "" is the same as the window
        self.skin_colors = False  # 0.13.1: off by default (the House Standard's colours in every skin); on: Calm and Tile show their own colours on Dark and Light
        self.reduce_effects = False  # no glow or turning rings; the readouts hold still (slow machines, motion)
        # 0.14.0: the console look's choices (Settings > Appearance): one of six accent colours, and the readout under each dial
        self.accent = "plasma"
        self.readout_mode = "auto"  # "all": one style on every dial; "each": a style per channel; "auto": chosen by channel type
        self.readout_all = "G"
        self.readout_each: dict = {}  # channel id -> style letter
        self.smoothness = "smooth"  # 0.14.0-beta.3: "light", "smooth" or "max" (Settings › Appearance)
        # 0.15.0-beta.9: the look (Settings › Appearance): "console" or "clean"; for Clean, how much glass (0 to 1), the
        # background under the glass ("aurora", "midnight", "graphite" or "picture") and the person's own picture's file
        self.look = looks.DEFAULT_LOOK
        self.glass = looks.DEFAULT_GLASS
        self.wallpaper = looks.DEFAULT_WALLPAPER
        self.wallpaper_picture = ""
        self.console_focus = "both"  # 0.14.0-beta.2: the dials shown on the cards ("monitor", "stream" or "both"), remembered
        self.desktop_widgets: list = []  # widgets left on the desktop: [{kind, mix, channel, x, y}], see ui_widgets
        self.hidden_widgets: list = []  # 0.11.7: the ones Ctrl+Shift+W put away, kept so the same key brings them back after a restart
        self.skin = "calm"  # the skin: the shapes and sizes of the window ("calm" or "tile"; "nexus" and "glass", retired in 0.13.1, load as "tile" and "calm"), apart from the colour theme
        self.theme = "dark"  # a theme id: dark, light, contrast, purple, system, or custom:<name> (an imported file)
        self.close_action = (
            DEFAULT_CLOSE  # "quit", "minimize" (keep running in the taskbar) or "tray" (keep running in the system tray)
        )

    @property
    def desktop(self) -> Optional[Channel]:
        """0.15.0: the Desktop channel (every app on no other channel)."""
        return next((c for c in self.channels if c.is_desktop), None)

    def ensure_desktop(self) -> Channel:
        """0.15.0: the Desktop channel, added if these settings are from before it existed: heard in Listen (as those apps
        were before, played straight to your headphones), not sent to Broadcast unless you turn it up (OBS got them only
        through its own Desktop Audio before)."""
        found = self.desktop
        if found is not None:
            return found
        channel = Channel(
            id=DESKTOP,
            label="Desktop",
            color="#8aa0b8",
            levels={m.id: 0.0 for m in self.mixes},
            mutes={m.id: m.kind == STREAM for m in self.mixes},
            linked=False,
            separate=False,
        )
        at = next((i + 1 for i, c in enumerate(self.channels) if c.devices), 0)
        self.channels.insert(at, channel)
        return channel

    def default_mic(self) -> Optional[Channel]:
        """0.15.0: the channel whose own device is "Sluice: Mic", the system's default microphone: the first one with a mic."""
        return next((c for c in self.channels if c.devices), None)

    # ------------------------------------------------------------------ defaults
    @classmethod
    def default(cls) -> "Mixer":
        mixes = [
            Mix(MONITOR, "Listen", MONITOR, device=""),
            Mix(STREAM, "Broadcast", STREAM),
        ]
        mixer = cls([], mixes)
        mic = mixer.add_channel("Mic", devices=[""], linked=False)
        mic.mutes[MONITOR] = True  # you don't want to hear yourself by default
        mic.separate = True  # "Sluice: Mic": the mic after its effects, the default microphone (Discord, games, OBS)
        mixer.ensure_desktop()  # 0.15.0: every app on no other channel
        mixer.add_channel("Browser")
        mixer.add_channel("Game")
        chat = mixer.add_channel("Chat")
        chat.mutes[STREAM] = True  # voice chat is not sent to the audience, and cannot hear itself back
        mixer.add_channel("Music")
        mixer.add_channel("System")  # notification and other desktop sounds
        from .presets import factory_effects

        mic.effects = factory_effects(stable_ids=True)  # Room Normal + Voice Natural; every effect can be bypassed or removed
        return mixer

    @classmethod
    def demo(cls) -> "Mixer":
        """A filled-in example layout for --demo and screenshots."""
        mixer = cls.default()
        mic = mixer.channel("mic")
        from .presets import factory_effects

        mic.effects = factory_effects()
        mixer.channel("game").effects = [Effect(new_effect_id(), "builtin", "Compressor", type="compressor")]
        mixer.assign_app("gamelauncher", "game")
        mixer.assign_app("spotify", "music")
        mixer.assign_app("vlc", "music")
        mixer.assign_app("discord", "chat")
        mixer.channel("music").levels = {MONITOR: -8.0, STREAM: -18.0}
        mixer.channel("music").linked = False
        mixer.channel("game").levels = {MONITOR: -3.0, STREAM: -3.0}
        return mixer

    # ------------------------------------------------------------------- lookups
    def channel(self, channel_id: str) -> Channel:
        for c in self.channels:
            if c.id == channel_id:
                return c
        raise KeyError(channel_id)

    def mix(self, mix_id: str) -> Mix:
        for m in self.mixes:
            if m.id == mix_id:
                return m
        raise KeyError(mix_id)

    def channel_for_app(self, app_key: str) -> Optional[Channel]:
        for c in self.channels:
            if app_key in c.apps:
                return c
        return None

    def channel_for_stream(self, stream, expand=None) -> Optional[Channel]:
        """The channel a playing program belongs to. ``stream.names`` are all the names it is known by;
        ``expand`` (optional) turns a remembered name into every name that means the same program."""
        names = stream.names
        for c in self.channels:
            for app in c.apps:
                if app in names or (expand is not None and not names.isdisjoint(expand(app))):
                    return c
        return None

    # -------------------------------------------------------------- channel edits
    def _unique_id(self, label: str) -> str:
        base = slugify(label)
        taken = {c.id for c in self.channels}
        if base not in taken:
            return base
        n = 2
        while f"{base}_{n}" in taken:
            n += 1
        return f"{base}_{n}"

    def add_channel(self, label: str, devices: Optional[list] = None, linked: bool = True) -> Channel:
        label = (label or "").strip()[:24] or "Channel"
        channel = Channel(
            id=self._unique_id(label),
            label=label,
            color=CHANNEL_COLORS[len(self.channels) % len(CHANNEL_COLORS)],
            devices=list(devices or []),
            levels={m.id: 0.0 for m in self.mixes},
            mutes={m.id: False for m in self.mixes},
            linked=linked,
        )
        channel.separate = True  # 0.15.0: every channel has its own device for OBS ("Sluice: Game"); no switch any more
        self.channels.append(channel)
        return channel

    def remove_channel(self, channel_id: str) -> None:
        if channel_id == DESKTOP:
            raise ValueError("the Desktop channel stays: it is where every app on no other channel plays")
        self.channels.remove(self.channel(channel_id))

    def assign_app(self, app_key: str, channel_id: Optional[str]) -> None:
        """Make ``app_key`` belong to exactly one channel (or to none)."""
        for c in self.channels:
            if app_key in c.apps:
                c.apps.remove(app_key)
        if channel_id is not None:
            self.channel(channel_id).apps.append(app_key)

    # ------------------------------------------------------------------ gain math
    def set_level(self, channel_id: str, mix_id: str, db: float) -> None:
        channel = self.channel(channel_id)
        db = clamp_db(db)
        if channel.linked:
            for m in self.mixes:
                channel.levels[m.id] = db
        else:
            channel.levels[mix_id] = db

    def route_gain(self, channel: Channel, mix: Mix) -> float:
        """Linear gain from a channel into a mix (0.0 = silent). Master gain is applied separately."""
        if channel.mutes.get(mix.id):
            return 0.0
        return db_to_linear(channel.levels.get(mix.id, 0.0))

    def master_gain(self, mix: Mix) -> float:
        return 0.0 if mix.mute else db_to_linear(mix.gain_db)

    def own_device_gain(self, channel: Channel) -> float:
        """0.12.4: the gain of a channel's own recording device ("Sluice (Game)"). An app channel's follows its Broadcast fader
        and mute and the whole Broadcast fader and mute, so OBS gets what Broadcast would send (unless that was turned off).
        A microphone's stays at full level: the same device is often a voice chat's microphone (Discord), which muting
        Broadcast must not silence; "Mute my microphone" silences it."""
        if channel.devices or not self.devices_follow_broadcast:
            return 1.0
        try:
            stream = self.mix(STREAM)
        except KeyError:
            return 1.0
        return self.route_gain(channel, stream) * self.master_gain(stream)

    # ---------------------------------------------------------------- persistence
    def to_dict(self) -> dict:
        return {
            "version": CONFIG_VERSION,
            "vst3_folders": list(self.vst3_folders),
            "retired_effects": [{"channel": cid, "effect": dict(entry)} for cid, entry in self.retired_effects],
            "hints_seen": list(self.hints_seen),
            "app_names": dict(self.app_names),
            "obs_connect": bool(self.obs_connect),
            "obs_sources_seen": list(self.obs_sources_seen),
            "buffer_frames": self.buffer_frames,
            "close_action": self.close_action,
            "auto_update": self.auto_update,
            "check_daily": self.check_daily,
            "tray_click_v2": self.tray_click,  # 0.15.0-beta.3: a new key, so the old default ("panel") is not kept
            "minimize_to_tray": self.minimize_to_tray,
            "obs_desktop_auto": self.obs_desktop_auto,
            "voice_mic_auto": self.voice_mic_auto,
            "mic_auto_skip": list(self.mic_auto_skip),
            "panel_pinned": self.panel_pinned,
            "panel_places": dict(self.panel_places),
            "update_notify": self.update_notify,
            "notified_version": self.notified_version,
            "last_update_check": self.last_update_check,
            "skipped_version": self.skipped_version,
            "update_channel": self.update_channel,
            "level_units": self.level_units,
            "text_size": self.text_size,
            # (0.15.0: "theme", "skin", "layout", "skin_colors", "widget_skin", "widget_theme", the recording-device switches and
            # "recording_mix" are no longer written: nothing reads them since the console. Older settings load as before.)
            "reduce_effects": self.reduce_effects,
            "accent": self.accent,
            "readout_mode": self.readout_mode,
            "readout_all": self.readout_all,
            "readout_each": dict(self.readout_each),
            "console_focus": self.console_focus,
            "smoothness": self.smoothness,
            "look": self.look,
            "glass": round(float(self.glass), 3),
            "wallpaper": self.wallpaper,
            "wallpaper_picture": self.wallpaper_picture,
            "desktop_widgets": [dict(w) for w in self.desktop_widgets],
            "hidden_widgets": [dict(w) for w in self.hidden_widgets],
            "channels": [
                {
                    "id": c.id,
                    "label": c.label,
                    "color": c.color,
                    "devices": list(c.devices),
                    "apps": list(c.apps),
                    "levels": dict(c.levels),
                    "mutes": dict(c.mutes),
                    "linked": c.linked,
                    "separate_output": c.separate,
                    "effects": [
                        {
                            "id": e.id,
                            "kind": e.kind,
                            "name": e.name,
                            "type": e.type,
                            "path": e.path,
                            "plugin_name": e.plugin_name,
                            "bypass": e.bypass,
                            "params": dict(e.params),
                            "state": e.state,
                        }
                        for e in c.effects
                    ],
                }
                for c in self.channels
            ],
            "mixes": [
                {"id": m.id, "device": m.device, "gain_db": m.gain_db, "mute": m.mute, "limiter": m.limiter} for m in self.mixes
            ],
        }

    @classmethod
    def from_dict(cls, data: object) -> "Mixer":
        """Build a mixer from saved data. Anything malformed falls back to defaults. 0.15.0-beta.15: the service checks and
        cleans the data (``service.settings_check``, the same rules as ``_from_dict_python``, which stays as the fallback)."""
        from . import service

        rust = service.rust()
        if rust is not None and service.plain_json(data):
            try:
                checked = json.loads(rust.settings_check(service.dumps(data), settings_rules()))
            except (ValueError, TypeError):
                checked = None
            if checked is not None:
                return cls._from_checked(checked)
        return cls._from_dict_python(data)

    @classmethod
    def _from_checked(cls, checked: dict) -> "Mixer":
        """A mixer from what the service kept of saved settings."""
        mixer = cls.default()
        if not checked.get("ok"):
            return mixer
        for key, value in checked["set"].items():
            setattr(mixer, key, value)
        mixer.retired_effects = [(cid, dict(entry)) for cid, entry in checked["retired_effects"]]
        mixer.dropped_plugins = [(label, name) for label, name in checked["dropped_plugins"]]
        for patch in checked["mixes"]:
            mix = mixer.mix(patch["id"])
            for key in ("device", "gain_db", "mute", "limiter"):
                if key in patch:
                    setattr(mix, key, patch[key])
        if checked["channels"] is None:
            return mixer
        channels = []
        for item in checked["channels"]:
            channel = Channel(
                id=item["id"], label=item["label"], color=item["color"], linked=item["linked"], separate=item["separate"]
            )
            channel.devices = list(item["devices"])
            channel.apps = list(item["apps"])
            channel.levels = dict(item["levels"])
            channel.mutes = dict(item["mutes"])
            channel.effects = [
                Effect(
                    id=e["id"] or new_effect_id(),
                    kind=e["kind"],
                    name=e["name"],
                    type=e["type"],
                    path=e["path"],
                    plugin_name=e["plugin_name"],
                    bypass=e["bypass"],
                    params=dict(e["params"]),
                    state=e["state"],
                )
                for e in item["effects"]
            ]
            channels.append(channel)
        mixer.channels = channels
        mixer.ensure_desktop()
        return mixer

    @classmethod
    def _from_dict_python(cls, data: object) -> "Mixer":
        """The Python version of ``from_dict`` (until 0.15.0-beta.16: the fallback, and what the service is checked against)."""
        mixer = cls.default()
        if not isinstance(data, dict) or data.get("version") != CONFIG_VERSION:
            return mixer
        frames = data.get("buffer_frames")
        if isinstance(frames, int) and not isinstance(frames, bool) and frames in BUFFER_CHOICES:
            mixer.buffer_frames = frames
        if data.get("close_action") in CLOSE_CHOICES:
            mixer.close_action = data["close_action"]
        mixer.auto_update = data.get("auto_update") is True
        mixer.check_daily = data.get("check_daily") is not False
        if data.get("tray_click_v2") in ("panel", "window"):  # (beta.1 and beta.2 wrote "tray_click", always "panel" then)
            mixer.tray_click = data["tray_click_v2"]
        mixer.minimize_to_tray = data.get("minimize_to_tray") is True
        mixer.obs_desktop_auto = data.get("obs_desktop_auto") is not False
        mixer.voice_mic_auto = data.get("voice_mic_auto") is not False
        skip = data.get("mic_auto_skip")
        if isinstance(skip, list):
            mixer.mic_auto_skip = [str(k)[:80] for k in skip if isinstance(k, str) and k][:50]
        mixer.panel_pinned = data.get("panel_pinned") is True
        places = data.get("panel_places")
        if isinstance(places, dict):
            mixer.panel_places = {
                str(k)[:80]: [int(v[0]), int(v[1])]
                for k, v in list(places.items())[:16]
                if isinstance(v, (list, tuple)) and len(v) == 2 and all(isinstance(n, int) and abs(n) < 20000 for n in v)
            }
        mixer.update_notify = data.get("update_notify") is not False
        if isinstance(data.get("notified_version"), str) and len(data["notified_version"]) <= 40:
            mixer.notified_version = data["notified_version"]
        if isinstance(data.get("last_update_check"), (int, float)) and not isinstance(data.get("last_update_check"), bool):
            mixer.last_update_check = float(data["last_update_check"])
        if isinstance(data.get("skipped_version"), str) and len(data["skipped_version"]) <= 40:
            mixer.skipped_version = data["skipped_version"]
        if data.get("update_channel") in ("stable", "beta"):
            mixer.update_channel = data["update_channel"]
        if data.get("level_units") in LEVEL_UNITS:
            mixer.level_units = data["level_units"]
        if data.get("text_size") in TEXT_SIZES:
            mixer.text_size = data["text_size"]
        # 0.15.0: a channel's device for OBS always follows Broadcast's dial and mute, and every channel has one (the
        # "recording_devices_*" switches are gone; saved values are ignored)
        theme = data.get("theme")
        if isinstance(theme, str) and 0 < len(theme) <= 80:
            mixer.theme = theme  # an id that no longer exists simply shows the default theme
        skin = data.get("skin", data.get("look"))  # "look" before 0.12.0
        if skin == "original":  # 0.12.0: the Original skin is retired; its settings show Calm (What's new says so)
            skin = "calm"
        if isinstance(skin, str) and skin in ("calm", "nexus", "tile", "glass"):
            mixer.skin = skin
        if data.get("layout") in ("columns", "rows", "list"):
            mixer.layout = data[
                "layout"
            ]  # the Free layout (before 0.11.5) and anything unknown stay Columns; Free's positions are dropped
        widget_skin = data.get("widget_skin", data.get("widget_look"))
        if widget_skin in ("", "calm", "tile"):
            mixer.widget_skin = widget_skin
        elif widget_skin in ("nexus", "glass"):  # 0.13.1: retired
            mixer.widget_skin = {"nexus": "tile", "glass": "calm"}[widget_skin]
        elif widget_skin == "original":
            mixer.widget_skin = "calm"
        widget_theme = data.get("widget_theme")
        if isinstance(widget_theme, str) and len(widget_theme) <= 80:
            mixer.widget_theme = widget_theme  # an id that no longer exists shows the window's theme
        skin_colors = data.get("skin_colors", data.get("look_colors"))
        if isinstance(skin_colors, bool) and data.get("house_colors") is True:
            mixer.skin_colors = skin_colors
        else:  # 0.13.1: settings from before start on the House Standard's colours (the skins' own were on by default)
            mixer.skin_colors = False
        mixer.reduce_effects = data.get("reduce_effects") is True
        if data.get("accent") in ACCENT_KEYS:
            mixer.accent = data["accent"]
        mixer.look = looks.valid_look(data.get("look"))  # 0.15.0-beta.9 (settings from before: the Console look they had)
        mixer.glass = looks.valid_glass(data.get("glass"))
        mixer.wallpaper = looks.valid_wallpaper(data.get("wallpaper"))
        picture = data.get("wallpaper_picture")
        mixer.wallpaper_picture = picture if isinstance(picture, str) and len(picture) <= 4096 else ""
        if data.get("readout_mode") in READOUT_MODES:
            mixer.readout_mode = data["readout_mode"]
        if data.get("readout_all") in READOUT_LETTERS:
            mixer.readout_all = data["readout_all"]
        if data.get("smoothness") in ("light", "smooth", "max"):
            mixer.smoothness = data["smoothness"]
        if data.get("console_focus") in ("monitor", "stream", "both"):
            mixer.console_focus = data["console_focus"]
        each = data.get("readout_each")
        if isinstance(each, dict):
            mixer.readout_each = {str(k): v for k, v in list(each.items())[:64] if v in READOUT_LETTERS}
        for key_name in ("desktop_widgets", "hidden_widgets"):
            widgets = data.get(key_name)
            if not isinstance(widgets, list):
                continue
            seen, into = set(), getattr(mixer, key_name)
            for item in widgets:
                spec = clean_widget_spec(item)
                key = (spec["kind"], spec["mix"], spec["channel"]) if spec else None
                if spec is not None and key not in seen and len(into) < MAX_DESKTOP_WIDGETS:
                    seen.add(key)
                    into.append(spec)
        names = data.get("app_names")
        if isinstance(names, dict):
            mixer.app_names = {k: v for k, v in list(names.items())[:200] if isinstance(k, str) and isinstance(v, str)}
        mixer.obs_connect = data.get("obs_connect", True) is not False
        seen_sources = data.get("obs_sources_seen")
        if isinstance(seen_sources, list):
            mixer.obs_sources_seen = [s for s in seen_sources if isinstance(s, str)][:200]
        seen_hints = data.get("hints_seen")
        if isinstance(seen_hints, list):
            mixer.hints_seen = [h for h in seen_hints if isinstance(h, str)][:50]
        folders = data.get("vst3_folders")
        if isinstance(folders, list):
            mixer.vst3_folders = [f for f in folders if isinstance(f, str) and f][:50]
        retired = data.get("retired_effects")
        if isinstance(retired, list):
            mixer.retired_effects = [
                (r["channel"], dict(r["effect"]))
                for r in retired
                if isinstance(r, dict) and isinstance(r.get("channel"), str) and isinstance(r.get("effect"), dict)
            ][:200]

        # (0.15.0: a saved "recording_mix" is ignored: the Recording mix is retired)
        for item in data.get("mixes", []):
            if not isinstance(item, dict):
                continue
            try:
                mix = mixer.mix(item.get("id"))
            except KeyError:
                continue
            if mix.kind == MONITOR and "device" in item:
                device = item["device"]
                if device is None or isinstance(device, str):
                    mix.device = device
            if isinstance(item.get("gain_db"), (int, float)):
                mix.gain_db = clamp_db(item["gain_db"])
            if isinstance(item.get("mute"), bool):
                mix.mute = item["mute"]
            if isinstance(item.get("limiter"), bool):
                mix.limiter = item["limiter"]

        raw_channels = data.get("channels")
        if not isinstance(raw_channels, list):
            return mixer
        channels: list[Channel] = []
        seen: set[str] = set()
        for item in raw_channels:
            if not isinstance(item, dict):
                continue
            cid = item.get("id")
            if not isinstance(cid, str) or not _ID_RE.match(cid) or cid in seen:
                continue
            seen.add(cid)
            label = item.get("label")
            channel = Channel(
                id=cid,
                label=label.strip()[:24] if isinstance(label, str) and label.strip() else cid,
                color=RETIRED_COLORS.get(item["color"].lower(), item["color"])
                if isinstance(item.get("color"), str) and _COLOR_RE.match(item["color"])
                else CHANNEL_COLORS[len(channels) % len(CHANNEL_COLORS)],
                linked=item["linked"] if isinstance(item.get("linked"), bool) else True,
                separate=cid != DESKTOP,  # 0.15.0: every channel but Desktop has its own device for OBS
            )
            channel.devices = (
                [d for d in item.get("devices", []) if isinstance(d, str)] if isinstance(item.get("devices"), list) else []
            )
            channel.apps = [a for a in item.get("apps", []) if isinstance(a, str)] if isinstance(item.get("apps"), list) else []
            levels = item.get("levels") if isinstance(item.get("levels"), dict) else {}
            mutes = item.get("mutes") if isinstance(item.get("mutes"), dict) else {}
            for m in mixer.mixes:
                level = levels.get(m.id)
                channel.levels[m.id] = clamp_db(level) if isinstance(level, (int, float)) and not isinstance(level, bool) else 0.0
                channel.mutes[m.id] = mutes.get(m.id) if isinstance(mutes.get(m.id), bool) else False
            for e in item.get("effects", []) if isinstance(item.get("effects"), list) else []:
                dropped: list = []
                effect = _effect_from_dict(e, dropped)
                if effect is not None:
                    channel.effects.append(effect)
                for name in dropped:  # 0.15.0-beta.13: a VST3 plugin: kept in the file, off the chain, said once
                    mixer.retired_effects.append((channel.id, dict(e)))
                    mixer.dropped_plugins.append((channel.label, name))
            channel.effects = canonical_order(channel.effects)
            channels.append(channel)
        if channels or raw_channels == []:
            mixer.channels = channels
        mixer.ensure_desktop()  # 0.15.0: settings from 0.14 get the Desktop channel
        return mixer

    def save(self, path: Optional[Path] = None, backups: bool = False) -> None:
        """Write the settings. ``backups=True`` (only for the real settings file, never for an export) first keeps the
        file being replaced as one of the last few versions, so a change can be undone (see ``list_backups``)."""
        path = Path(path) if path else config_path()
        text = json.dumps(self.to_dict(), indent=2)
        from . import service

        rust = service.rust()
        if rust is not None:  # 0.15.0-beta.15: the service writes it (whole or not at all) and keeps the backups
            warning = rust.settings_save(str(path), text, backups)
            if warning:
                import logging

                logging.getLogger("sluice").warning("could not back up the old settings: %s", warning)
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        if backups:
            try:
                make_backup(path, text)
            except OSError as exc:  # never lose a save because a backup could not be made
                import logging

                logging.getLogger("sluice").warning("could not back up the old settings: %s", exc)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(text)
        tmp.replace(path)

    @classmethod
    def load(cls, path: Optional[Path] = None) -> "Mixer":
        path = Path(path) if path else config_path()
        try:
            return cls.from_dict(json.loads(path.read_text()))
        except (OSError, ValueError):
            return cls.default()


_RULES = None


def settings_rules() -> str:
    """0.15.0-beta.15: what the service needs to check settings: the allowed values, from here (one place says them)."""
    global _RULES
    if _RULES is None:
        from .desktop_place import MAX_PLACES

        _RULES = json.dumps(
            {
                "version": CONFIG_VERSION,
                "buffer_choices": list(BUFFER_CHOICES),
                "close_choices": list(CLOSE_CHOICES),
                "level_units": list(LEVEL_UNITS),
                "text_sizes": list(TEXT_SIZES),
                "accent_keys": list(ACCENT_KEYS),
                "readout_modes": list(READOUT_MODES),
                "readout_letters": list(READOUT_LETTERS),
                "looks": list(looks.LOOKS),
                "default_look": looks.DEFAULT_LOOK,
                "default_glass": float(looks.DEFAULT_GLASS),
                "wallpapers": list(looks.WALLPAPER_KEYS),
                "default_wallpaper": looks.DEFAULT_WALLPAPER,
                "min_db": MIN_DB,
                "max_db": MAX_DB,
                "channel_colors": list(CHANNEL_COLORS),
                "retired_colors": dict(RETIRED_COLORS),
                "builtin_order": list(BUILTIN_ORDER),
                "desktop": DESKTOP,
                "monitor": MONITOR,
                "mixes": [[m.id, m.kind] for m in Mixer.default().mixes],
                "widget_kinds": list(WIDGET_KINDS),
                "max_widgets": MAX_DESKTOP_WIDGETS,
                "max_places": MAX_PLACES,
            }
        )
    return _RULES


BACKUPS_KEPT = 5
BACKUP_EVERY_SECONDS = 15 * 60  # a new version at most this often, or autosaving would fill the list in a minute


def backup_dir(config: Path) -> Path:
    return Path(config).parent / "backups"


def list_backups(config: Path) -> list:
    """The saved earlier versions, newest first: [Path]. File names are timestamps, so sorting the names sorts the time."""
    from . import service

    if service.rust() is not None:
        return [Path(p) for p in service.rust().settings_list_backups(str(config))]
    try:
        return sorted(backup_dir(config).glob("config-*.json"), reverse=True)
    except OSError:
        return []


def make_backup(config: Path, new_text: str, now: Optional[float] = None, keep: int = BACKUPS_KEPT) -> Optional[Path]:
    """Before ``config`` is replaced by ``new_text``: keep the old file as a backup, unless nothing changed or a
    backup was made recently. Then delete the oldest ones beyond ``keep``. Returns the new backup, if one was made."""
    config = Path(config)
    now = time.time() if now is None else now
    from . import service

    if service.rust() is not None:  # 0.15.0-beta.15: in the service
        made = service.rust().settings_make_backup(str(config), new_text, now, keep)
        return Path(made) if made else None
    if not config.is_file():
        return None
    old = config.read_text(encoding="utf-8")
    existing = list_backups(config)
    if old == new_text or (existing and old == existing[0].read_text(encoding="utf-8")):
        return None  # nothing new to keep
    if existing and now - existing[0].stat().st_mtime < BACKUP_EVERY_SECONDS:
        return None
    folder = backup_dir(config)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(now))
    target = folder / f"config-{stamp}.json"
    counter = 1
    while target.exists():
        counter += 1
        target = folder / f"config-{stamp}-{counter}.json"
    shutil.copy2(config, target)
    for stale in list_backups(config)[keep:]:
        try:
            stale.unlink()
        except OSError:
            pass
    return target


def backup_before(config: Path, version: str, now: Optional[float] = None) -> Optional[Path]:
    """0.15.0: a copy of the settings as they were before a big update first changed them ("config-<time>-before-0.15.json"),
    made whatever the 15-minute rule says, once per version. It is listed in File › Restore earlier settings."""
    config = Path(config)
    from . import service

    if service.rust() is not None:  # 0.15.0-beta.15: in the service
        made = service.rust().settings_backup_before(str(config), version, now)
        return Path(made) if made else None
    if not config.is_file():
        return None
    folder = backup_dir(config)
    if any(p.stem.endswith(f"-before-{version}") for p in list_backups(config)):
        return None
    folder.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(time.time() if now is None else now))
    target = folder / f"config-{stamp}-before-{version}.json"
    shutil.copy2(config, target)
    return target


def _effect_from_dict(item: object, dropped: Optional[list] = None) -> Optional[Effect]:
    """A saved effect, or None for anything that is not one. 0.15.0-beta.13: a VST3 plugin (from 0.14 or before) is not
    loaded any more; its name goes into ``dropped`` so the person is told once, and it is left out of the chain."""
    if isinstance(item, dict) and item.get("kind") == "vst3":
        if dropped is not None:
            name = item.get("name") if isinstance(item.get("name"), str) else ""
            path = item.get("path") if isinstance(item.get("path"), str) else ""
            dropped.append((name or path.rsplit("/", 1)[-1] or "a VST3 plugin")[:80])
        return None
    if not isinstance(item, dict) or item.get("kind") != "builtin":
        return None

    def text(key: str) -> str:
        value = item.get(key)
        return value if isinstance(value, str) else ""

    params = item.get("params")
    clean_params = (
        {k: float(v) for k, v in params.items() if isinstance(k, str) and isinstance(v, (int, float)) and not isinstance(v, bool)}
        if isinstance(params, dict)
        else {}
    )
    effect_id = text("id")
    return Effect(
        id=effect_id if re.match(r"^[a-z0-9]{1,16}$", effect_id) else new_effect_id(),
        kind=item["kind"],
        name=text("name") or text("type") or "Effect",
        type=text("type"),
        path=text("path"),
        plugin_name=text("plugin_name"),
        bypass=item["bypass"] if isinstance(item.get("bypass"), bool) else False,
        params=clean_params,
        state=text("state"),
    )
