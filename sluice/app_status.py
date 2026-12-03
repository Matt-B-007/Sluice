# SPDX-License-Identifier: GPL-3.0-or-later
"""How each app is set up right now, in words (0.15.0-beta.3): the "Your apps now" list in Settings › Set up your apps.

One line per app that plays or records: a tick when it works as it should, a warning (with what to do) when it does not.
Read only: it is made from what the engine already knows (the apps playing, the recordings, the warnings), nothing is asked of
PipeWire here."""

from __future__ import annotations

from dataclasses import dataclass

from . import autoroute, doubled


@dataclass(frozen=True)
class Line:
    ok: bool
    title: str
    detail: str = ""


def _node_names(engine) -> dict:
    names = {autoroute.FEED_SINK: "all your channels except your mic"}
    for mix in engine.mixer.mixes:
        if mix.sink_name:
            names[mix.sink_name + "_mic"] = mix.source_description or mix.description
    for channel in engine.mixer.channels:
        names[channel.sink_name] = "Sluice: Desktop" if channel.is_desktop else channel.description
        names[f"{channel.solo_sink_name}_mic"] = channel.solo_description
    for device in list(engine.sources) + list(engine.sinks):
        names.setdefault(device.name, device.description)
    return names


def describe(engine) -> list:
    lines: list = []
    names = _node_names(engine)
    warnings = getattr(engine, "raw_mic", {}) or {}

    # what plays: one line per app, where its sound goes
    seen: set = set()
    for stream in getattr(engine, "streams", []) or []:
        app = doubled.friendly(stream.name)
        if app in seen:
            continue
        seen.add(app)
        channel = engine.channel_for_stream(stream)
        if channel is not None and not channel.is_desktop:
            lines.append(Line(True, f"{app}: sound goes to {channel.label}"))
        else:
            lines.append(
                Line(
                    True,
                    f"{app}: sound goes to Desktop",
                    "It is on no channel of its own yet. To give it one, use + Add app or device on a channel's card.",
                )
            )

    # what records: one line per app
    recs: dict = {}
    for rec in getattr(engine, "recordings_now", []) or []:
        if rec.source:
            recs.setdefault(doubled.friendly(rec.app), []).append(rec)
    mic_target = engine.mic_target() if hasattr(engine, "mic_target") else None
    raw = {engine._mic_device(c) for c in engine.mixer.channels if c.devices} - {""}
    for app, items in sorted(recs.items()):
        nodes = {r.source for r in items}
        mine = [w for k, w in warnings.items() if doubled.friendly(doubled.app_of(k)) == app]
        recorder = any(autoroute.is_recorder(r) for r in items)
        voice = any(autoroute.is_voice(r) for r in items)
        if mine:
            key = next(k for k in warnings if doubled.friendly(doubled.app_of(k)) == app)
            lines.append(Line(False, doubled.brief(key, (getattr(engine, "raw_info", {}) or {}).get(key))[0], mine[0]))
            continue
        heard = ", ".join(sorted(names.get(n, n) for n in nodes))
        if recorder:
            if autoroute.FEED_SINK in nodes:
                extra = " and Sluice: Mic" if mic_target in nodes else ""
                lines.append(
                    Line(
                        True,
                        f"{app} records all your channels{extra}",
                        "Its Desktop Audio gets every channel except your mic, at your Broadcast levels (set up by Sluice).",
                    )
                )
            else:
                lines.append(Line(True, f"{app} records {heard}"))
        elif voice:
            if mic_target in nodes:
                lines.append(Line(True, f"{app} hears Sluice: Mic", "Your microphone, with its effects and Sluice's mute."))
            elif nodes & raw:
                lines.append(
                    Line(
                        False,
                        f"{app} hears your microphone directly",
                        "Your effects and Sluice's mute do not reach it. In the app, set the microphone to Default, or turn "
                        "on Voice apps use Sluice: Mic below.",
                    )
                )
            else:
                lines.append(Line(True, f"{app} hears {heard}"))
        elif any(n.startswith("sluice_") for n in nodes):
            lines.append(Line(True, f"{app} records {heard}"))
    if not lines:
        lines.append(
            Line(True, "Nothing plays or records right now", "Start a call, a game or OBS: this list shows how each is set up.")
        )
    return lines
