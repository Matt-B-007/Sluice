# SPDX-License-Identifier: GPL-3.0-or-later
"""The doubled-audio check (0.15.0): one check in place of 0.14's five warnings.

A recording app (OBS, mostly) that records Sluice: Broadcast already has everything Broadcast carries. If it also records a
part of that again (a channel's own device such as Sluice: Game, your microphone, Sluice: Desktop, or the headphones you
listen on) that part is in the recording twice, a few milliseconds apart: it sounds hollow or echoes. This finds those apps
from what each one records, and says what to turn off.

``recordings`` is [(app name, node it records from)], as ``PipeWireSystem.recordings()`` gives it; a node that is a sink means
its monitor ("what plays on it")."""

from __future__ import annotations

from typing import Callable, Iterable, Optional

BROADCAST = "sluice_stream_mic"
DESKTOP = "sluice_desktop"
CHECK_SECONDS = 5.0  # how often it is looked at (Sluice's own graph: no process is started)
SECONDS = 4.0  # a doubled recording must last this long before it is shown (OBS reconnects its sources one at a time)
FORGET_SECONDS = 60.0  # one that stops is remembered this long, so a quick reconnect does not show it again
KEY = " · doubled"  # warning keys are "OBS · doubled"
LOOP_KEY = " · loop"  # 0.15.0-beta.3: "OBS · loop": OBS records its own sound back
MISSING_KEY = " · missing"  # 0.15.0-beta.3: "OBS · missing": OBS records Desktop only, and misses the channels
UNRECORDED_SECONDS = 30.0  # 0.15.0-beta.5: OBS takes a while to find its sources again after Sluice restarts (an update):
# a report had "OBS doesn't record Browser" 21 s after Chrome started, while OBS was still putting its Browser source back
UNRECORDED_KEY = " · unrecorded"  # 0.15.0-beta.4: OBS records channels one by one, and not one that plays now
KEYS = (KEY, LOOP_KEY, MISSING_KEY, UNRECORDED_KEY)

FRIENDLY = {"webrtc voiceengine": "Discord", "obs": "OBS", "obs-studio": "OBS", "com.obsproject.studio": "OBS"}


def friendly(app: str) -> str:
    return FRIENDLY.get(app.lower().strip(), app)


def by_app(recordings: Iterable) -> dict:
    """{app: {nodes it records}}."""
    found: dict = {}
    for app, node in recordings:
        if app and node:
            found.setdefault(app, set()).add(node)
    return found


def find(
    recordings: Iterable,
    channels: Iterable,
    in_broadcast: Callable,
    mic_device: Optional[Callable] = None,
    listen_sink: str = "",
) -> dict:
    """{app: [what it gets twice, as names a person knows]} for each app that records Broadcast and part of it again.
    ``in_broadcast(channel)`` says whether a channel is heard in Broadcast; ``mic_device(channel)`` is the real device a
    microphone channel takes its sound from (or "")."""
    channels = list(channels)
    found: dict = {}
    for app, nodes in by_app(recordings).items():
        if BROADCAST not in nodes:
            continue
        twice = []
        for channel in channels:
            if not in_broadcast(channel):
                continue
            solo = f"{channel.solo_sink_name}_mic"
            if solo in nodes or channel.solo_sink_name in nodes:
                twice.append(channel.solo_description)
            elif getattr(channel, "is_desktop", False) and DESKTOP in nodes:
                twice.append("Sluice: Desktop")
            elif mic_device is not None and (device := mic_device(channel)) and device in nodes:
                twice.append(f"your microphone ({channel.label})")
        if listen_sink and listen_sink in nodes:
            twice.append("your headphones")
        if twice:
            found[app] = sorted(set(twice))
    return found


def message(app: str, twice: list) -> str:
    name = friendly(app)
    parts = " and ".join(twice)
    return (
        f"{name} records Sluice: Broadcast and also {parts}, which Broadcast already carries, so that is in the recording "
        f"twice (it sounds hollow or echoes). In {name}, turn off the source for {parts}, or record only the channels' own "
        "devices and not Broadcast."
    )


def short(app: str) -> str:
    return f"⚠ Audio doubled in {friendly(app)}"


def app_of(key: str) -> str:
    """The app a warning key is about ("OBS · loop" -> "OBS")."""
    for suffix in KEYS:
        if key.endswith(suffix):
            return key[: -len(suffix)]
    return key


def short_for(key: str) -> str:
    """The top-bar words for a warning key."""
    name = friendly(app_of(key))
    if key.endswith(LOOP_KEY):
        return f"⚠ {name} hears itself"
    if key.endswith(MISSING_KEY):
        return f"⚠ {name} is missing your channels"
    if key.endswith(UNRECORDED_KEY):
        return f"⚠ {name} doesn't record a channel"
    return short(app_of(key))


def _plays(app: str, channel, playing: dict) -> bool:
    """Whether ``app`` plays into ``channel`` (from what plays now, or the apps the channel has)."""
    names = {app.lower(), friendly(app).lower()}
    if names & {n.lower() for n in playing.get(channel.id, ())}:
        return True
    return bool(names & {a.lower() for a in channel.apps})


def loops(recordings: Iterable, channels: Iterable, playing: dict, in_broadcast: Callable) -> dict:
    """0.15.0-beta.3: {app: [what it records that carries its own sound]}: OBS recording "Sluice: OBS", the channel its audio
    monitoring plays into, hears itself (an echo that can build into feedback); so does recording Broadcast while that channel
    is in Broadcast. ``playing`` is {channel id: names of the apps playing into it now}."""
    channels = list(channels)
    found: dict = {}
    for app, nodes in by_app(recordings).items():
        back = []
        for channel in channels:
            if not _plays(app, channel, playing):
                continue
            if f"{channel.solo_sink_name}_mic" in nodes or channel.solo_sink_name in nodes:
                back.append(channel.solo_description)
            elif BROADCAST in nodes and in_broadcast(channel):
                back.append(f"Sluice: Broadcast (it carries {channel.label})")
        if back:
            found[app] = sorted(set(back))
    return found


def loop_message(app: str, back: list) -> str:
    name = friendly(app)
    parts = " and ".join(back)
    return (
        f"{name} records {parts}, which carries {name}'s own sound (its audio monitoring), so {name} hears itself: an echo "
        f"that can build into loud feedback. In {name}, remove the source for {parts}. Sluice's channel for {name} is only for "
        f"hearing {name}'s monitoring in your headphones."
    )


def missing(recordings: Iterable, part_nodes: set, desktop: str = DESKTOP, recorder: Callable = None) -> list:
    """0.15.0-beta.3: the recording apps that record Sluice: Desktop and nothing else of Broadcast (no Broadcast, no channel's
    own device): Desktop only has the apps on no channel, so their stream misses the browser, games, chat and music."""
    found = []
    for app, nodes in by_app(recordings).items():
        if recorder is not None and not recorder(app):
            continue
        if desktop in nodes and not (nodes & part_nodes):
            found.append(app)
    return found


def missing_message(app: str, channels: list) -> str:
    name = friendly(app)
    what = ", ".join(channels) if channels else "your channels"
    return (
        f"{name} records Sluice: Desktop, which only has the apps that are on no channel, so the stream is missing {what}. "
        f"Turn on “{name} gets all your channels” in Settings › Set up your apps, or in {name} record Sluice: "
        "Broadcast instead of Desktop Audio."
    )


def recorded_by(recordings: Iterable) -> dict:
    """{node: [apps recording it]} — for the OBS badges and the Output panel's "OBS records" line."""
    found: dict = {}
    for app, node in recordings:
        if app and node:
            found.setdefault(node, [])
            if friendly(app) not in found[node]:
                found[node].append(friendly(app))
    return found


def unrecorded_message(app: str, missing: list) -> str:
    """0.15.0-beta.4: ``missing`` is [(device name, channel label)]: channels something plays on that OBS, recording a source
    per channel, has no source for (a channel added after OBS was set up, say)."""
    name = friendly(app)
    labels = " and ".join(label for _device, label in missing)
    devices = ", ".join(device for device, _label in missing)
    return (
        f"Something plays on {labels}, but {name} doesn't record it, so your stream won't have it. In {name}, add an Audio "
        f"Input Capture with {devices} (Settings › Set up your apps has the steps and a Copy name button)."
    )


def _part_name(part: str) -> str:
    """ "Sluice: Game for OBS" -> "Game"; "your microphone (Mic)" -> "your mic"."""
    if part.startswith("your microphone"):
        return "your mic"
    name = part.replace("Sluice: ", "")
    if name.endswith(" for OBS"):
        name = name[: -len(" for OBS")]
    if name.startswith("Broadcast (it carries "):
        name = "Broadcast"
    return name


def brief(key: str, info: tuple = None) -> tuple:
    """0.15.0-beta.6: a warning in short: (title, one line about what it means for your stream). ``info`` is what the engine
    found, (kind, app, details); without it the title is the generic one. The same words are used in the top bar, the "needs a
    look" panel, the tray, the On Air panel and Set up your apps; the full sentence (``message`` and the rest) is under More."""
    app = app_of(key)
    name = friendly(app)
    details = list(info[2]) if info and len(info) > 2 and info[2] else []
    if key.endswith(LOOP_KEY):
        return f"{name} hears itself", "This echo can build into loud feedback."
    if key.endswith(MISSING_KEY):
        return f"{name} is missing your channels", f"{name} only records apps that aren't on a channel."
    if key.endswith(UNRECORDED_KEY):
        labels = [label for _device, label in details] if details and isinstance(details[0], tuple) else []
        what = " and ".join(labels) if labels else "a channel"
        return (
            f"{name} doesn't record {what}",
            f"Something plays on {what}, but it won't be on your stream."
            if labels
            else "Something will be missing from your stream.",
        )
    parts = [_part_name(p) for p in details]
    if len(parts) == 1:
        thing = parts[0]
        return f"{thing[0].upper() + thing[1:]} is doubled in {name}", f"Your stream gets {thing} twice, so it sounds hollow."
    return f"Audio is doubled in {name}", "Your stream gets some sound twice, so it sounds hollow."
