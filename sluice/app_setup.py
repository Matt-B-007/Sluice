# SPDX-License-Identifier: GPL-3.0-or-later
"""What Settings › Set up your apps shows (0.15.0-beta.4): one card per app, with numbered steps in the app's own words, live
checks, and the things that need a look at the top, each with a button that fixes it or shows how.

A beta tester found the beta.3 page (four lists one after the other) hard to follow, and asked for every app to be set up
like the OBS guide in a mockup: exact click paths, and a checklist that ticks itself as things come right. This module only
reads what the engine already knows (what plays, what records, the warnings); the page in ui_appsetup draws it."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from . import autoroute, doubled

OBS_ONE, OBS_PER = "one", "per"


@dataclass(frozen=True)
class Check:
    """One line of a checklist: ok True (a tick), False (needs a look) or None (not yet: the app is not open, or OBS does not
    record that one). ``button`` is (label, token) for the page to act on, or None."""

    ok: Optional[bool]
    text: str
    button: Optional[tuple] = None
    avoid: bool = False  # a line about what not to do (marked with a no-entry sign; a warning when it is done)


@dataclass(frozen=True)
class Problem:
    title: str
    detail: str
    button: tuple  # (label, token)
    more: str = ""  # 0.15.0-beta.6: the full sentence, under More


@dataclass(frozen=True)
class Section:
    """0.15.0-beta.9: a further part of a card, with its own steps and live checks (OBS: hearing its music and sounds)."""

    title: str
    intro: str
    steps: tuple = ()
    checks: tuple = ()


@dataclass
class Card:
    key: str  # "discord", "obs", "apps", "calls"
    title: str
    icon: str
    status: Check
    running: bool
    steps: list = field(default_factory=list)  # [(what to do, where: the click path)]
    checks: list = field(default_factory=list)
    switch: str = ""  # the window action for the card's switch ("voice_mic_action", "obs_auto_action")
    modes: dict = field(default_factory=dict)  # OBS: {mode: (steps, checks)}
    mode: str = ""
    sections: list = field(default_factory=list)  # 0.15.0-beta.9: further parts, shown under the steps in every mode


DISCORD = ("discord", "webrtc voiceengine", "vesktop", "webcord", "armcord", "legcord", "com.discordapp.discord")
CALLS = (
    autoroute.VOICE_APPS
    - set(DISCORD)
    - {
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
        "steam",
        "steamwebhelper",
    }
)


def _is(names, group) -> bool:
    return not {n.lower() for n in names}.isdisjoint(group)


def _stream_names(stream) -> set:
    return {stream.name.lower(), stream.key.lower(), *stream.names}


def obs_wanted(engine) -> list:
    """[(node, device name, channel label)] that OBS with a source per channel should record: every channel in Broadcast
    with its own device (the microphone's is Sluice: Mic), except OBS's own."""
    stream = engine.mixer.mix("stream")
    left_out = engine.feed_left_out() if hasattr(engine, "feed_left_out") else set()
    out = []
    for channel in engine.mixer.channels:
        if not channel.separate or channel.id in left_out:
            continue
        if stream is None or engine.mixer.route_gain(channel, stream) <= 0.0:
            continue
        out.append((f"{channel.solo_sink_name}_mic", channel.solo_description, channel.label))
    return out


def obs_missing(engine, recorded_nodes: set) -> list:
    """The channels OBS with a source per channel does not record, that have an app playing on them now:
    [(device name, channel label)]. (A channel nothing plays on is not missed: Music with VLC closed.)"""
    if recorded_nodes & {"sluice_stream_mic", autoroute.FEED_SINK}:
        return []  # (Broadcast, or the feed, has every channel already)
    playing = set()
    for stream in getattr(engine, "streams", []) or []:
        channel = engine.channel_for_stream(stream)
        if channel is not None:
            playing.add(channel.label)
    return [(name, label) for node, name, label in obs_wanted(engine) if node not in recorded_nodes and label in playing]


def _brief(engine, key: str) -> tuple:
    """A warning's short words (0.15.0-beta.6), from the engine when it has them."""
    info = getattr(engine, "raw_info", {}) or {}
    return doubled.brief(key, info.get(key))


def state(engine) -> tuple:
    """(problems, cards) for the page."""
    recs = [r for r in (getattr(engine, "recordings_now", []) or []) if r.source]
    streams = list(getattr(engine, "streams", []) or [])
    mic_target = engine.mic_target() if hasattr(engine, "mic_target") else None
    raw = {engine._mic_device(c) for c in engine.mixer.channels if c.devices} - {""}
    warnings = dict(getattr(engine, "raw_mic", {}) or {})
    problems: list = []
    for key, text in warnings.items():
        if key.endswith(doubled.UNRECORDED_KEY):
            continue  # (the OBS card lists each channel, with a Copy name button)
        app = doubled.app_of(key)
        title, line = _brief(engine, key)
        problems.append(Problem(title, line, ("Show me", f"show:{_card_for(app)}"), text))
    cards = [
        _voice_card(engine, "discord", "Discord", "chat", DISCORD, streams, recs, mic_target, raw, problems),
        _obs_card(engine, recs, mic_target, problems),
        _apps_card(engine, streams),
        _voice_card(engine, "calls", "Zoom, Teams and other calls", "camera", CALLS, streams, recs, mic_target, raw, problems),
    ]
    return problems, cards


def _card_for(app: str) -> str:
    name = doubled.friendly(app).lower()
    if name == "obs" or app.lower() in autoroute.RECORDERS:
        return "obs"
    return "discord" if name == "discord" else "calls"


def _voice_card(engine, key, title, icon, group, streams, recs, mic_target, raw, problems) -> Card:
    mine = [s for s in streams if _is(_stream_names(s), group)]
    heard = [r for r in recs if _is(r.names, group)]
    names = sorted({doubled.friendly(s.name) for s in mine} | {doubled.friendly(r.app) for r in heard})
    running = bool(mine or heard)
    chat = next((c for c in engine.mixer.channels if c.id == "chat"), None)
    checks = []
    if mine:
        for stream in mine:
            channel = engine.channel_for_stream(stream)
            name = doubled.friendly(stream.name)
            if channel is not None and not channel.is_desktop:
                checks.append(Check(True, f"{name}'s sound goes to {channel.label}"))
            else:
                target = chat or next((c for c in engine.mixer.channels if not c.is_desktop and not c.devices), None)
                button = ("Put on " + target.label, f"assign:{target.id}:{stream.key}") if target is not None else None
                checks.append(Check(False, f"{name}'s sound goes to Desktop (no channel of its own)", button))
    else:
        checks.append(Check(None, "Sound goes to a channel (checked when it plays)"))
    if heard:
        for rec in heard:
            name = doubled.friendly(rec.app)
            if rec.source == mic_target:
                checks.append(Check(True, f"{name} hears Sluice: Mic"))
            elif rec.source in raw:
                checks.append(Check(False, f"{name} hears your microphone directly", ("Use Sluice: Mic", f"mic:{name}")))
                problems.append(
                    Problem(
                        f"{name} hears your microphone directly",
                        "Your effects and Sluice's mute do not reach it.",
                        ("Use Sluice: Mic", f"mic:{name}"),
                    )
                )
            else:
                checks.append(Check(True, f"{name} hears {rec.source}"))
    else:
        checks.append(Check(None, "Hears Sluice: Mic (checked in a call)"))
    if key == "discord":
        steps = [
            ("Open Discord's settings", "The gear by your name › Voice & Video"),
            ("Set both devices to Default", "Input Device: Default · Output Device: Default"),
            ("That's all", "Sluice puts Discord's sound on Chat and gives it Sluice: Mic"),
        ]
    else:
        steps = [
            ("Open the app's audio settings", "Zoom: Settings › Audio · Teams: Settings › Devices · Slack: Preferences › Audio"),
            ("Set the speaker and microphone to Default", "Or to Sluice: Desktop and Sluice: Mic if Default is not there"),
            ("Put the app on a channel once", "On the Chat card: + Add app or device › the app"),
        ]
    status = _status(checks, running, ", ".join(names) + " is open" if names else "Not open now")
    return Card(key, title, icon, status, running, steps, checks, "voice_mic_action")


def _status(checks, running, idle) -> Check:
    if any(c.ok is False for c in checks):
        bad = next(c for c in checks if c.ok is False)
        return Check(False, bad.text)
    if not running:
        return Check(None, idle)
    good = [c.text for c in checks if c.ok]
    return Check(True, " · ".join(good[:2]) if good else idle)


def _obs_card(engine, recs, mic_target, problems) -> Card:
    obs = [r for r in recs if autoroute.is_recorder(r)]
    nodes = {r.source for r in obs}
    running = bool(obs) or any(not s.names.isdisjoint(autoroute.RECORDERS) for s in getattr(engine, "streams", []) or [])
    wanted = obs_wanted(engine)
    per_nodes = {node for node, _n, _l in wanted} | {f"{c.solo_sink_name}_mic" for c in engine.mixer.channels}
    mode = OBS_PER if nodes & per_nodes - {mic_target} else OBS_ONE
    # one source
    one_checks = [
        Check(
            True if autoroute.FEED_SINK in nodes else (False if engine.mixer.obs_desktop_auto is False else None),
            "Desktop Audio gets all your channels except your mic",
        ),
        Check(True if mic_target in nodes else None, "Mic/Aux is Sluice: Mic"),
    ]
    one_steps = [
        ("Open OBS's audio settings", "File › Settings › Audio › Global Audio Devices"),
        ("Set Desktop Audio and Mic/Auxiliary Audio to Default", "Sluice is the default, so that is all"),
        ("Set the levels in Sluice", "The Broadcast dial on each channel's card"),
    ]
    # a source per channel
    per_checks = []
    for node, name, label in wanted:
        if node in nodes:
            per_checks.append(Check(True, name))
        else:
            per_checks.append(Check(None, name, ("Copy name", f"copy:{name}")))
    own = {f"{c.solo_sink_name}_mic" for c in engine.mixer.channels if c.id in engine.feed_left_out()}
    per_checks.append(
        Check(False if nodes & ({"sluice_stream_mic"} | own) else None, "Don't add Sluice: Broadcast or Sluice: OBS", avoid=True)
    )
    per_steps = [
        (
            "Turn off OBS's own audio",
            "File › Settings › Audio › Global Audio Devices: Desktop Audio and Mic/Auxiliary Audio to Disabled",
        ),
        ("Add a source for each channel", "Sources › + › Audio Input Capture (PipeWire) › name it › pick its device below"),
        ("Using more than one scene?", "In each other scene: + › Audio Input Capture › Add Existing"),
        ("Separate recording tracks (optional)", "Edit › Advanced Audio Properties › Tracks"),
    ]
    if mode == OBS_PER and obs:
        for name, label in obs_missing(engine, nodes):
            problems.append(
                Problem(
                    f"OBS doesn't record {label} yet",
                    f"Something plays on {label}, but your stream won't have it. In OBS, add an Audio Input Capture with {name}.",
                    ("Copy name", f"copy:{name}"),
                )
            )
    modes = {OBS_ONE: (one_steps, one_checks), OBS_PER: (per_steps, per_checks)}
    steps, checks = modes[mode]
    if not obs:
        status = Check(None, "OBS is open, not recording from Sluice yet" if running else "Not open now")
    elif mode == OBS_ONE:
        status = _status(one_checks, True, "Records from Sluice")
        if autoroute.FEED_SINK in nodes:
            status = Check(True, "Records all your channels" + (" and Sluice: Mic" if mic_target in nodes else ""))
    else:
        got = [n for c, (_node, n, _l) in zip(per_checks, wanted) if c.ok]
        status = Check(True, "Records " + ", ".join(n.replace("Sluice: ", "").replace(" for OBS", "") for n in got))
    if any(doubled.app_of(k).lower() in ("obs",) or doubled.friendly(doubled.app_of(k)) == "OBS" for k in engine.raw_mic):
        status = Check(
            False,
            next(_brief(engine, k)[0] for k in engine.raw_mic if doubled.friendly(doubled.app_of(k)) == "OBS"),
        )
    hear = _obs_hear(engine, problems)
    connect = _obs_connect(engine)
    return Card("obs", "OBS", "broadcast", status, running, steps, checks, "obs_auto_action", modes, mode, [connect, hear])


def _obs_connect(engine) -> Section:
    """0.15.0-beta.10: "Connect to OBS": the state of the connection to OBS's own remote control (its WebSocket server), how
    to turn that on, and the channels OBS does not record."""
    from . import obs_ws

    state = getattr(engine, "obs", None) or obs_ws.State()
    steps = ()
    checks = []
    line = obs_ws.status_line(state)
    if state.connected:
        checks.append(Check(True, line + (f" ({state.place})" if state.place and state.place != "installed normally" else "")))
        own = state.own_sources()
        if own:
            heard = sum(1 for s in own if s.heard)
            checks.append(
                Check(
                    True,
                    f"{len(own)} sound source{'s' if len(own) != 1 else ''} in OBS itself ({heard} you hear): "
                    "their faders are in Sluice too",
                    ("OBS sources", "obssources:"),
                )
            )
        else:
            checks.append(Check(None, "No sound sources in OBS itself yet (a media or browser source appears here)"))
    elif state.status == obs_ws.OFF:
        checks.append(Check(None, line, ("Connect to OBS", "obsconnect:on")))
    else:
        bad = state.status in (obs_ws.WRONG_PASSWORD, obs_ws.FAILED)
        checks.append(Check(False if bad else None, line, ("Don't connect", "obsconnect:off")))
        if state.status in (obs_ws.DISABLED, obs_ws.NOT_SET, obs_ws.WAITING):
            steps = (
                ("In OBS, open Tools › WebSocket Server Settings", "OBS 28 or newer has it built in"),
                (
                    "Turn on Enable WebSocket server, then OK",
                    "Leave authentication on: Sluice reads the password from OBS's own settings",
                ),
                ("That's all", "Sluice connects by itself within a few seconds, each time OBS is open"),
            )
    missing = engine.obs_missing_channels() if hasattr(engine, "obs_missing_channels") else []
    if missing:
        names = ", ".join(c.label for c in missing)
        verb = "is" if len(missing) == 1 else "are"
        if state.connected:
            checks.append(
                Check(
                    None,
                    f"{names} {verb} not in OBS: your stream does not get {'it' if len(missing) == 1 else 'them'}",
                    ("Add to OBS", "obsadd:"),
                )
            )
        else:
            checks.append(
                Check(
                    None,
                    f"{names} {verb} not in OBS: your stream does not get {'it' if len(missing) == 1 else 'them'}. In OBS, add "
                    "an Audio Input Capture for each and choose its Sluice device (connected to OBS, Sluice can add them)",
                )
            )
    intro = (
        "Sluice can talk to OBS through OBS's own remote control. It then shows OBS's sound sources with their faders, sets "
        "a new one so that you hear it, and knows when you are live."
    )
    return Section("Connect to OBS", intro, steps, tuple(checks))


def percent(db: float) -> int:
    """A level as the percent the dials show (100% is 0 dB; the scale of the desktop's volume slider)."""
    return int(round(100.0 * (10.0 ** (db / 60.0)))) if db > -60.0 else 0


def _obs_hear(engine, problems) -> Section:
    """0.15.0-beta.9: "Hear OBS's music and sounds": a source in OBS (music on a start page, alerts, a media file) reaches
    the stream inside OBS; you hear it only if OBS also plays it (Monitor and Output), through Sluice, on a channel that is
    not in Broadcast (in Broadcast, the stream would get it a second time)."""
    steps = (
        ("Open the source's audio settings in OBS", "Edit › Advanced Audio Properties"),
        (
            "Set its Audio Monitoring to Monitor and Output",
            "Your stream gets it and OBS plays it for you. (Monitor Only: you hear it, your stream does not)",
        ),
        ("Leave OBS's Monitoring Device on Default", "File › Settings › Audio › Advanced › Monitoring Device"),
        ("Set how loud you hear it in Sluice", "The Listen dial on the OBS channel's card"),
    )
    if getattr(getattr(engine, "obs", None), "connected", False):
        # connected to OBS: Sluice does the first two itself for a source that plays something (a media file, a web page)
        steps = (
            ("Add the source in OBS", "A media source, a playlist or a browser source: Sluice sets it to Monitor and Output"),
            ("Leave OBS's Monitoring Device on Default", "File › Settings › Audio › Advanced › Monitoring Device"),
            ("Set how loud you hear it in Sluice", "The Listen dial on the OBS channel's card"),
            ("Set how loud your stream gets it", "OBS sources (on the OBS channel's card): each source's own fader"),
        )
    playing = engine.obs_streams() if hasattr(engine, "obs_streams") else []
    own = engine.obs_own_channels() if hasattr(engine, "obs_own_channels") else []
    checks = []
    if not playing and not own:
        checks.append(Check(None, "OBS plays its sound through Sluice (checked while a source plays)"))
        return Section("Hear OBS's music and sounds", HEAR_INTRO, steps, tuple(checks))
    if playing:
        checks.append(Check(True, "OBS plays its sound through Sluice"))
    else:
        checks.append(Check(None, "OBS is not playing anything now (checked while a source plays)"))
    if not own:
        checks.append(
            Check(
                None,
                "OBS's sound is on Desktop (no channel of its own)",
                ("Give OBS a channel", "obschannel:") if playing else None,
            )
        )
        return Section("Hear OBS's music and sounds", HEAR_INTRO, steps, tuple(checks))
    loud = {c.id for c in engine.obs_in_broadcast()}
    for channel in own:
        if channel.id in loud:
            checks.append(
                Check(
                    False,
                    f"{channel.label} is in Broadcast: your stream would get OBS's sound twice",
                    ("Mute in Broadcast", f"obsmute:{channel.id}"),
                )
            )
            problems.append(
                Problem(
                    f"{channel.label} is in Broadcast",
                    "Your stream would get OBS's sound twice. Mute it in Broadcast: you still hear it.",
                    ("Mute in Broadcast", f"obsmute:{channel.id}"),
                )
            )
        else:
            checks.append(Check(True, f"{channel.label} is not in Broadcast (your stream gets that sound from OBS itself)"))
        level = channel.levels.get("monitor", 0.0)
        if channel.mutes.get("monitor") or level <= -60.0:
            checks.append(
                Check(
                    None,
                    f"{channel.label} is muted in Listen: you won't hear OBS's sound",
                    ("Unmute", f"obslisten:{channel.id}"),
                )
            )
        else:
            checks.append(Check(True, f"You hear it: {channel.label}'s Listen dial is at {percent(level)}%"))
    return Section("Hear OBS's music and sounds", HEAR_INTRO, steps, tuple(checks))


HEAR_INTRO = (
    "Music or sounds you add as a source in OBS (a start page, alerts, a video) go to your stream inside OBS. "
    "To hear them yourself:"
)


def _apps_card(engine, streams) -> Card:
    voice = set(DISCORD) | CALLS | autoroute.RECORDERS
    checks = []
    for stream in streams:
        if _is(_stream_names(stream), voice):
            continue  # (Discord, calls and OBS have their own cards)
        name = doubled.friendly(stream.name)
        channel = engine.channel_for_stream(stream)
        if channel is not None and not channel.is_desktop:
            checks.append(Check(True, f"{name} is on {channel.label}"))
        else:
            checks.append(
                Check(None, f"{name} is on Desktop (no channel of its own)", ("Choose a channel", f"pick:{stream.key}"))
            )
    running = bool(checks)
    steps = [
        ("Leave the app's sound on Default", "Most games and browsers have no setting at all: nothing to do"),
        ("Put the app on a channel once", "On a channel's card: + Add app or device › the app"),
        ("That's all", "Sluice remembers it and moves it there every time it plays"),
    ]
    good = sum(1 for c in checks if c.ok)
    status = Check(True, f"{good} playing on their channels") if good else Check(None, "Nothing to set")
    return Card("apps", "Games, browsers and music", "gamepad", status, running, steps, checks)
