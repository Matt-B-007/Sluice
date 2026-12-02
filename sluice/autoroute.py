# SPDX-License-Identifier: GPL-3.0-or-later
"""Apps that set themselves up (0.15.0-beta.3): what Sluice changes in other apps' recordings so they can be left on Default.

A beta tester asked for setup "more like Elgato, where people don't need to click button after button". Most apps already need
nothing: Sluice: Desktop is the default output and Sluice: Mic the default microphone, and Sluice moves every app's sound onto
its channel. Two things were left for people to get right by hand, and this decides them:

- **OBS's Desktop Audio.** A fresh OBS records Desktop Audio (the default output: Sluice: Desktop) and Mic/Aux (Sluice: Mic).
  Sluice moves the browser, games, chat and music off Desktop, so that stream had your voice and almost nothing else. When OBS
  records Sluice: Desktop and no other part of Sluice (no Broadcast, no channel's own device), Sluice points that recording at
  the *feed*: Broadcast without the microphone, at your Broadcast levels. With Mic/Aux on Sluice: Mic, the stream is complete
  and nothing is in it twice. As soon as OBS records a channel's own device or Broadcast as well, the recording goes back to
  Sluice: Desktop (the person is setting up their own sources, and the feed would double them).

- **Voice apps' microphone.** Discord, Zoom, Teams, a browser call... set to a microphone by name (the Elgato, say) skip
  Sluice: your mic effects and Sluice's mute do not reach them. When such an app records the very microphone one of Sluice's
  microphone channels uses, Sluice points it at Sluice: Mic. Undo puts it back and Sluice leaves that app alone from then on.

OBS, recording software and level meters are never moved by the second rule: only the voice apps listed here.

Everything is done the same way Sluice moves apps' sound: a target in PipeWire's "default" metadata, taken back when Sluice
quits. Both rules can be turned off in Settings › Set up your apps."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

FEED = "obsfeed"  # the extra output of the audio graph (Broadcast without the microphone)
FEED_SINK = "sluice_obs_desktop"  # the hidden device it plays into; OBS's Desktop Audio records its monitor
FEED_DESCRIPTION = "Sluice: everything but your mic (OBS Desktop Audio)"

RECORDERS = frozenset({"obs", "obs-studio", "obs studio", "com.obsproject.studio"})
VOICE_APPS = frozenset(
    {
        # Discord and its clients (Discord's microphone stream calls itself "WEBRTC VoiceEngine")
        "discord",
        "discord-canary",
        "discord-ptb",
        "webrtc voiceengine",
        "vesktop",
        "webcord",
        "armcord",
        "legcord",
        "com.discordapp.discord",
        "dev.vencord.vesktop",
        # calls and meetings
        "zoom",
        "zoom.real",
        "us.zoom.zoom",
        "teams",
        "teams-for-linux",
        "com.github.isantop.teams-for-linux",
        "skype",
        "skypeforlinux",
        "slack",
        "com.slack.slack",
        "mumble",
        "ts3client_linux_amd64",
        "teamspeak",
        "teamspeak3",
        "teamspeak-client",
        "element",
        "element-desktop",
        "signal",
        "signal-desktop",
        "telegram-desktop",
        "telegramdesktop",
        "org.telegram.desktop",
        "whatsapp",
        "guilded",
        "jitsi-meet",
        "steam",
        "steamwebhelper",
        # browsers (Google Meet, Discord in a browser, web calls)
        "chrome",
        "google-chrome",
        "google chrome",
        "google chrome input",
        "chromium",
        "chromium input",
        "chromium-browser",
        "firefox",
        "firefox-esr",
        "brave",
        "brave-browser",
        "microsoft-edge",
        "msedge",
        "vivaldi",
        "vivaldi-bin",
        "opera",
        "librewolf",
        "zen",
    }
)


@dataclass(frozen=True)
class Move:
    index: int  # the recording stream
    target: Optional[str]  # the device to record from; None: take Sluice's target away (it records what it chose)
    kind: str  # "obs" (Desktop Audio to the feed), "obs-back" (back to Sluice: Desktop) or "mic" (to Sluice: Mic)
    app: str
    was: str  # what it recorded before


def is_recorder(rec) -> bool:
    return not rec.names.isdisjoint(RECORDERS)


def is_voice(rec) -> bool:
    return not rec.names.isdisjoint(VOICE_APPS) and not is_recorder(rec)


def plan(
    recordings: Iterable,
    *,
    desktop_sink: str,
    part_nodes: set,
    raw_mics: set,
    mic_target: Optional[str],
    obs_auto: bool,
    voice_auto: bool,
    skip: Iterable = (),
) -> list:
    """The moves to make now. ``part_nodes``: the nodes that are a part of Broadcast an app can record (Sluice: Broadcast and the
    channels' own devices, the microphone's left out); ``raw_mics``: the real microphones Sluice's microphone channels use;
    ``mic_target``: Sluice: Mic's node; ``skip``: apps someone pressed Undo for."""
    recordings = [r for r in recordings if r.source]
    moves: list = []
    by_app: dict = {}
    for rec in recordings:
        if is_recorder(rec):
            by_app.setdefault(rec.app, []).append(rec)
    for app, recs in by_app.items():
        records_parts = any(r.source in part_nodes for r in recs)
        for rec in recs:
            if obs_auto and not records_parts and rec.source == desktop_sink:
                moves.append(Move(rec.index, FEED_SINK, "obs", app, rec.source))
            elif (not obs_auto or records_parts) and rec.source == FEED_SINK:
                moves.append(Move(rec.index, None, "obs-back", app, rec.source))
    skip = {s.lower() for s in skip}
    if voice_auto and mic_target:
        for rec in recordings:
            if is_voice(rec) and rec.source in raw_mics and rec.names.isdisjoint(skip):
                moves.append(Move(rec.index, mic_target, "mic", rec.app, rec.source))
    return moves


def friendly(app: str) -> str:
    from .doubled import friendly as name

    return name(app)


def notice(move: Move, mic_name: str = "Sluice: Mic") -> str:
    """What the window says when Sluice changed an app's recording (an Undo button stands beside it)."""
    name = friendly(move.app)
    if move.kind == "obs":
        return (
            f"{name}'s Desktop Audio now gets all your channels except your mic, at your Broadcast levels, so the stream has "
            "everything once (Settings › Set up your apps)."
        )
    if move.kind == "mic":
        return f"{name} now hears {mic_name}: your microphone with its effects and Sluice's mute."
    return f"{name}'s Desktop Audio is back on Sluice: Desktop."
