# SPDX-License-Identifier: GPL-3.0-or-later
"""Control plane: devices, virtual devices and app streams (the interface and the in-memory fake).

Audio samples do not flow through here (that is ``audio_io`` + ``dsp``). ``AudioSystem`` is what the engine needs: list real
capture and playback devices, create Sluice's own devices, list the apps playing sound and send them to a device.
``pipewire.PipeWireSystem`` (0.15.0) is the real one; ``MockSystem`` is an in-memory fake used by tests and ``--demo`` mode.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


log = logging.getLogger("sluice.pulse")

INVALID_INDEX = 0xFFFFFFFF


@dataclass(frozen=True)
class Device:
    name: str
    description: str
    monitor: bool = False  # "what this output device is playing" rather than a microphone or line input
    channels: int = 2  # more than 2: a multichannel interface; sluice only uses its first two channels
    virtual: bool = False  # 0.15.0-beta.5: an output another program made (no sound card behind it): "discord_capture"
    rate: int = 0  # 0.15.0-beta.6: its sample rate when PipeWire says (0: not said); the Audio health details compare it


@dataclass
class Stream:
    """An app's playback stream."""

    index: int
    key: str  # lower-case binary or app name: what channels remember
    name: str  # what to show the user
    sink: str  # name of the sink it currently plays into
    aliases: frozenset = frozenset()  # other lower-case names for the same program (app id, Steam game id...)
    icon: str = ""  # the icon name the program gave its stream (application.icon_name), "" when it gave none

    @property
    def names(self) -> frozenset:
        return frozenset({self.key}) | self.aliases

    @property
    def assign_key(self) -> str:
        """What a channel should remember for this program: a Steam game id when there is one (it survives restarts)."""
        return next((a for a in sorted(self.aliases) if a.startswith("steam:")), self.key)


@dataclass(frozen=True)
class Recording:
    """0.15.0-beta.3: an app's recording stream (OBS's Desktop Audio, Discord's microphone...)."""

    index: int
    app: str  # what the app calls itself (application.name): "OBS", "WEBRTC VoiceEngine"
    key: str  # lower-case binary, else app name
    source: str  # the node it records from now ("" while it is not linked yet); a sink's name means its monitor
    aliases: frozenset = frozenset()  # other lower-case names (application.name, application.id, the portal app id)

    @property
    def names(self) -> frozenset:
        return frozenset({self.key, self.app.lower()}) | self.aliases


HIDDEN_CLASS = "Audio/Sink/Internal"  # 0.13.1: a sink that is not offered as an output device (a channel's input)


class AudioSystem(ABC):
    label = "abstract"

    @abstractmethod
    def list_sources(self) -> list:
        """Real capture devices (no monitors, nothing created by sluice)."""

    @abstractmethod
    def list_sinks(self) -> list:
        """Real playback devices (nothing created by sluice)."""

    @abstractmethod
    def default_source(self) -> Optional[str]: ...

    @abstractmethod
    def default_sink(self) -> Optional[str]: ...

    @abstractmethod
    def ensure_null_sink(
        self,
        name: str,
        description: str,
        as_source: bool = False,
        source_description: Optional[str] = None,
        hidden: bool = False,
    ) -> None:
        """Create (or adopt) a virtual sink. With ``as_source`` also expose its monitor
        as a microphone-style source named ``<name>_mic``. 0.13.1: with ``hidden`` the sink is not listed as an output device
        (OBS, apps' own sound menus and the desktop's settings do not show it); apps are still moved onto it by Sluice."""

    @abstractmethod
    def remove_null_sink(self, name: str) -> None: ...

    @abstractmethod
    def list_streams(self) -> list:
        """Apps currently playing sound, as ``Stream`` objects."""

    @abstractmethod
    def move_stream(self, index: int, sink_name: str) -> None: ...

    @abstractmethod
    def cleanup(self) -> None:
        """Remove everything this process created."""


# ============================================================================ mock
class MockSystem(AudioSystem):
    label = "Demo mode (no audio is touched)"

    def __init__(self) -> None:
        self.sources = [
            Device("alsa_input.usb-Blue_Yeti.analog-stereo", "Blue Yeti Microphone"),
            Device("alsa_input.pci-0000_00_1f.3.analog-stereo", "Built-in Audio Analog Stereo"),
            Device("alsa_input.usb-Webcam.mono-fallback", "USB Webcam Microphone"),
        ]
        self.sinks = [
            Device("alsa_output.usb-Headset.analog-stereo", "Headphones (USB Audio)"),
            Device("alsa_output.pci-0000_01_00.1.hdmi-stereo", "HDMI / DisplayPort"),
            Device("alsa_output.pci-0000_00_1f.3.analog-stereo", "Built-in Speakers"),
        ]
        self.default_src: Optional[str] = self.sources[0].name
        self.default_snk: Optional[str] = self.sinks[0].name
        self.null_sinks: dict = {}  # name -> (description, as_source)
        self.streams: list = []
        self.move_error: Optional[Exception] = None
        self.moves: list = []
        self.cleaned_up = False
        self.hidden_sinks: set = set()  # 0.13.1: the sinks made hidden (the "Play to" devices)
        self.created: list = []  # every sink made, in order (0.13.1: alphabetical at start)
        self.recs: list = []  # 0.15.0-beta.3: apps recording (Recording), for the tests
        self.rec_moves: list = []
        self._rec_chosen: dict = {}  # recording index -> what it recorded before Sluice moved it

    def add_demo_streams(self) -> None:
        sink = self.sinks[0].name
        self.streams = [
            Stream(1, "firefox", "Firefox", sink),
            Stream(2, "spotify", "Spotify", sink),
            Stream(3, "discord", "Discord", sink),
            Stream(4, "vlc", "VLC media player", sink),
            Stream(5, "gamelauncher", "Game (Proton)", sink),
        ]

    def list_sources(self) -> list:
        return list(self.sources)

    def list_sinks(self) -> list:
        return list(self.sinks)

    def default_source(self) -> Optional[str]:
        return self.default_src

    def default_sink(self) -> Optional[str]:
        return self.default_snk

    def ensure_null_sink(
        self,
        name: str,
        description: str,
        as_source: bool = False,
        source_description: Optional[str] = None,
        hidden: bool = False,
    ) -> None:
        self.null_sinks[name] = (description, as_source)
        if hidden:
            self.hidden_sinks.add(name)
        else:
            self.hidden_sinks.discard(name)
        self.created.append(name)

    def remove_null_sink(self, name: str) -> None:
        self.null_sinks.pop(name, None)
        self.hidden_sinks.discard(name)

    def list_streams(self) -> list:
        return [Stream(s.index, s.key, s.name, s.sink) for s in self.streams]

    def move_stream(self, index: int, sink_name: str) -> None:
        if self.move_error is not None:
            raise self.move_error
        for stream in self.streams:
            if stream.index == index:
                stream.sink = sink_name
                self.moves.append((index, sink_name))
                return

    def list_recordings(self) -> list:
        if self.recs:
            return list(self.recs)
        # (a test that sets ``recordings`` to a list of (app, node) pairs gets those as recordings)
        return [Recording(1000 + i, app, app.lower(), node) for i, (app, node) in enumerate(self.recordings())]

    def recordings(self) -> list:
        return [(r.app, r.source) for r in self.recs if r.source]

    def move_recording(self, index: int, node_name: Optional[str]) -> None:
        from dataclasses import replace

        if self.move_error is not None:
            raise self.move_error
        for at, rec in enumerate(self.recs):
            if rec.index == index:
                self._rec_chosen.setdefault(index, rec.source)
                target = node_name if node_name is not None else self._rec_chosen.pop(index)
                self.recs[at] = replace(rec, source=target)
                self.rec_moves.append((index, node_name))
                return
        raise LookupError(f"recording {index} is gone")

    def cleanup(self) -> None:
        self.null_sinks.clear()
        self.cleaned_up = True
