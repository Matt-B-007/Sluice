# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.10: talking to OBS through its own remote control, the WebSocket server built into OBS since version 28
(Tools › WebSocket Server Settings; obs-websocket 5, protocol version 1). Nothing here needs Qt: where OBS keeps the server's
settings, the sign-in answer, the WebSocket frames (RFC 6455) and the messages. The connection itself is in ui_obs.

The password is read from OBS's own settings each time Sluice connects. Sluice never saves it, logs it or puts it in a report.
"""

from __future__ import annotations

import base64
import configparser
import hashlib
import json
import os
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

DEFAULT_PORT = 4455
RPC_VERSION = 1

# message kinds ("op")
HELLO, IDENTIFY, IDENTIFIED, REIDENTIFY, EVENT, REQUEST, RESPONSE = 0, 1, 2, 3, 5, 6, 7

# what Sluice asks to be told about: general, inputs (sources) and outputs (streaming, recording); the level meters, 20 times
# a second for every source, only while the sources window is open
EVENTS_GENERAL, EVENTS_INPUTS, EVENTS_OUTPUTS, EVENTS_METERS = 1 << 0, 1 << 3, 1 << 6, 1 << 16
EVENTS_USUAL = EVENTS_GENERAL | EVENTS_INPUTS | EVENTS_OUTPUTS

MONITOR_NONE = "OBS_MONITORING_TYPE_NONE"
MONITOR_ONLY = "OBS_MONITORING_TYPE_MONITOR_ONLY"
MONITOR_AND_OUTPUT = "OBS_MONITORING_TYPE_MONITOR_AND_OUTPUT"
MONITOR_NAMES = {MONITOR_NONE: "Monitor off", MONITOR_ONLY: "Monitor only", MONITOR_AND_OUTPUT: "Monitor and Output"}

# Sources that play something of their own (a media file, a playlist, a web page: music on a start page, alerts). Sluice
# sets these to Monitor and Output the first time it sees them, so that you hear them. A capture (a microphone, a camera's
# sound, the desktop) is never set by itself: hearing your own microphone back is rarely wanted.
PLAYING_KINDS = frozenset({"ffmpeg_source", "vlc_source", "browser_source"})
# How OBS records a PulseAudio or PipeWire device (what Sluice's devices are to it), and the setting that names the device
CAPTURE_KIND = "pulse_input_capture"
CAPTURE_KINDS = frozenset({"pulse_input_capture", "pulse_output_capture"})
DEVICE_SETTING = "device_id"

# Where OBS keeps its settings: installed normally, as a Flatpak, as a Snap
CONFIG_PLACES = (
    ("installed normally", ".config/obs-studio"),
    ("Flatpak", ".var/app/com.obsproject.Studio/config/obs-studio"),
    ("Snap", "snap/obs-studio/current/.config/obs-studio"),
)


@dataclass
class ServerSettings:
    """OBS's WebSocket server as OBS's own settings describe it."""

    found: bool = False  # OBS's settings were found at all
    place: str = ""  # "installed normally", "Flatpak" or "Snap"
    known: bool = False  # the WebSocket server's settings were in them (OBS writes them when it first runs)
    enabled: bool = False
    port: int = DEFAULT_PORT
    auth: bool = True
    password: str = field(default="", repr=False)  # (never shown: not in a log, not in a report)


def _from_json(path: Path) -> Optional[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    return {
        "enabled": data.get("server_enabled") is True,
        "port": data.get("server_port"),
        "auth": data.get("auth_required") is not False,
        "password": data.get("server_password"),
    }


def _from_ini(path: Path) -> Optional[dict]:
    parser = configparser.RawConfigParser(strict=False, interpolation=None)
    try:
        parser.read_string(path.read_text(encoding="utf-8-sig", errors="replace"))
    except (OSError, configparser.Error):
        return None
    section = next((s for s in parser.sections() if s.lower() == "obswebsocket"), None)
    if section is None:
        return None
    values = {k.lower(): v for k, v in parser.items(section)}
    if "serverenabled" not in values and "serverport" not in values:
        return None
    return {
        "enabled": values.get("serverenabled", "false").strip().lower() == "true",
        "port": values.get("serverport"),
        "auth": values.get("authrequired", "true").strip().lower() != "false",
        "password": values.get("serverpassword"),
    }


def read_settings(home: Optional[Path] = None) -> ServerSettings:
    """OBS's WebSocket server settings, from OBS's own files: plugin_config/obs-websocket/config.json (where OBS keeps
    them now), else the [OBSWebSocket] part of user.ini or global.ini (older versions). Of several installs (normal, Flatpak,
    Snap), the one whose settings were written last."""
    home = Path(home) if home is not None else Path.home()
    best: Optional[tuple] = None
    found_place = ""
    for place, relative in CONFIG_PLACES:
        root = home / relative
        if not root.is_dir():
            continue
        found_place = found_place or place
        for path, reader in (
            (root / "plugin_config" / "obs-websocket" / "config.json", _from_json),
            (root / "user.ini", _from_ini),
            (root / "global.ini", _from_ini),
        ):
            values = reader(path) if path.is_file() else None
            if values is None:
                continue
            try:
                stamp = path.stat().st_mtime
            except OSError:
                stamp = 0.0
            if best is None or stamp > best[0]:
                best = (stamp, place, values)
            break  # (the first of the three that has them is this install's)
    if best is None:
        return ServerSettings(found=bool(found_place), place=found_place)
    _stamp, place, values = best
    try:
        port = int(values.get("port") or DEFAULT_PORT)
    except (TypeError, ValueError):
        port = DEFAULT_PORT
    if not 1 <= port <= 65535:
        port = DEFAULT_PORT
    password = values.get("password")
    return ServerSettings(
        found=True,
        place=place,
        known=True,
        enabled=bool(values.get("enabled")),
        port=port,
        auth=bool(values.get("auth")),
        password=password if isinstance(password, str) else "",
    )


def auth_string(password: str, salt: str, challenge: str) -> str:
    """The answer OBS asks for: base64(sha256(base64(sha256(password + salt)) + challenge)). (0.15.0-beta.15: in the service;
    the password is passed through and kept nowhere.)"""
    from . import service

    if service.rust() is not None:
        return service.rust().obs_auth_string(password, salt, challenge)
    secret = base64.b64encode(hashlib.sha256((password + salt).encode("utf-8")).digest()).decode("ascii")
    return base64.b64encode(hashlib.sha256((secret + challenge).encode("utf-8")).digest()).decode("ascii")


# ----------------------------------------------------------------------------------------------- WebSocket (RFC 6455)
WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
OP_CONTINUE, OP_TEXT, OP_BINARY, OP_CLOSE, OP_PING, OP_PONG = 0x0, 0x1, 0x2, 0x8, 0x9, 0xA
MAX_MESSAGE = 8 * 1024 * 1024  # (a list of every source and its settings is a few kilobytes; more than this is not OBS)


def new_key() -> str:
    return base64.b64encode(os.urandom(16)).decode("ascii")


def accept_key(key: str) -> str:
    """What the server must answer to this key in Sec-WebSocket-Accept."""
    from . import service

    if service.rust() is not None and key.isascii():
        return service.rust().obs_accept_key(key)
    return base64.b64encode(hashlib.sha1((key + WS_GUID).encode("ascii")).digest()).decode("ascii")


def handshake(host: str, port: int, key: str) -> bytes:
    return (
        f"GET / HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Protocol: obswebsocket.json\r\n\r\n"
    ).encode("ascii")


def check_handshake(reply: bytes, key: str) -> Optional[str]:
    """None when the server's answer upgrades the connection for this key, else what is wrong with it."""
    from . import service

    if service.rust() is not None and key.isascii():
        return service.rust().obs_check_handshake(bytes(reply), key)
    text = reply.decode("latin-1")
    lines = text.split("\r\n")
    parts = lines[0].split(" ", 2)
    if len(parts) < 2 or parts[1] != "101":
        return f"not a WebSocket server ({lines[0][:60]})"
    headers = {}
    for line in lines[1:]:
        if ":" in line:
            name, value = line.split(":", 1)
            headers[name.strip().lower()] = value.strip()
    if headers.get("sec-websocket-accept") != accept_key(key):
        return "the server's answer does not match"
    return None


def encode_frame(opcode: int, payload: bytes, mask: Optional[bytes] = None) -> bytes:
    """One whole frame. A client's frames are masked (``mask``: four bytes; made here when not given); a server's are not
    (``mask=b""``)."""
    if mask is None:
        mask = os.urandom(4)
    from . import service

    if service.rust() is not None and len(mask) in (0, 4):  # 0.15.0-beta.15: in the service
        return service.rust().obs_encode_frame(opcode & 0xFF, bytes(payload), bytes(mask))
    head = bytearray([0x80 | (opcode & 0x0F)])
    masked = 0x80 if mask else 0
    size = len(payload)
    if size < 126:
        head.append(masked | size)
    elif size < 65536:
        head.append(masked | 126)
        head += struct.pack("!H", size)
    else:
        head.append(masked | 127)
        head += struct.pack("!Q", size)
    if mask:
        head += mask
        payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    return bytes(head) + payload


class FrameReader:
    """Takes bytes as they arrive and gives whole messages: (opcode, payload). Pieces of one message (continuation frames)
    are put together; control frames (ping, pong, close) come out as they are."""

    def __init__(self) -> None:
        from . import service

        self._buffer = bytearray()
        self._parts: list = []
        self._kind = 0
        self.error = ""
        self._rust = service.rust().ObsFrameReader() if service.rust() is not None else None  # 0.15.0-beta.15

    def feed(self, data: bytes) -> list:
        if self._rust is not None:
            out = self._rust.feed(bytes(data))
            self.error = self._rust.error
            return out
        self._buffer += data
        out = []
        while not self.error:
            frame = self._take()
            if frame is None:
                break
            fin, opcode, payload = frame
            if opcode >= 0x8:  # a control frame
                out.append((opcode, payload))
                continue
            if opcode != OP_CONTINUE:
                self._parts, self._kind = [], opcode
            self._parts.append(payload)
            if sum(len(p) for p in self._parts) > MAX_MESSAGE:
                self.error = "a message that is too large"
                break
            if fin:
                out.append((self._kind, b"".join(self._parts)))
                self._parts = []
        return out

    def _take(self) -> Optional[tuple]:
        data = self._buffer
        if len(data) < 2:
            return None
        fin, opcode = bool(data[0] & 0x80), data[0] & 0x0F
        masked, size = bool(data[1] & 0x80), data[1] & 0x7F
        at = 2
        if size == 126:
            if len(data) < 4:
                return None
            size = struct.unpack("!H", data[2:4])[0]
            at = 4
        elif size == 127:
            if len(data) < 10:
                return None
            size = struct.unpack("!Q", data[2:10])[0]
            at = 10
        if size > MAX_MESSAGE:
            self.error = "a message that is too large"
            return None
        mask = b""
        if masked:
            if len(data) < at + 4:
                return None
            mask = bytes(data[at : at + 4])
            at += 4
        if len(data) < at + size:
            return None
        payload = bytes(data[at : at + size])
        del data[: at + size]
        if mask:
            payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        return fin, opcode, payload


# ------------------------------------------------------------------------------------------------------- the messages
def message(op: int, data: dict) -> bytes:
    return json.dumps({"op": op, "d": data}, separators=(",", ":")).encode("utf-8")


def identify(hello: dict, password: str, events: int = EVENTS_USUAL) -> dict:
    """The answer to OBS's Hello: signed in with the password when OBS asks for one."""
    data = {"rpcVersion": RPC_VERSION, "eventSubscriptions": events}
    asked = hello.get("authentication")
    if isinstance(asked, dict):
        data["authentication"] = auth_string(password, str(asked.get("salt", "")), str(asked.get("challenge", "")))
    return data


def request(kind: str, request_id: str, data: Optional[dict] = None) -> dict:
    out = {"requestType": kind, "requestId": request_id}
    if data:
        out["requestData"] = data
    return out


def parse(payload: bytes) -> Optional[tuple]:
    """(op, data) of a message from OBS, or None when it is not one."""
    try:
        value = json.loads(payload.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(value, dict) or not isinstance(value.get("op"), int):
        return None
    data = value.get("d")
    return value["op"], data if isinstance(data, dict) else {}


def peak_of(levels) -> float:
    """The loudest peak (0 to 1) in one source's entry of OBS's meters: a list, for each of its channels, of
    [magnitude, peak, input peak]."""
    best = 0.0
    if isinstance(levels, list):
        for channel in levels:
            if isinstance(channel, list) and len(channel) >= 2 and isinstance(channel[1], (int, float)):
                best = max(best, float(channel[1]))
            elif isinstance(channel, (int, float)):
                best = max(best, float(channel))
    return max(0.0, min(1.0, best)) if best == best else 0.0


# --------------------------------------------------------------------------------------------------------- what is known
@dataclass
class Source:
    """One of OBS's sound sources."""

    name: str
    kind: str = ""
    db: float = 0.0  # its fader in OBS (0 dB is full; -100 is off)
    muted: bool = False
    monitor: str = MONITOR_NONE
    device: str = ""  # the device it records, for a capture ("sluice_solo_game_mic"); "" for anything else
    peak: float = 0.0  # its level now (0 to 1), while the meters are asked for

    @property
    def sluice(self) -> bool:
        """It records one of Sluice's devices: that is a Sluice channel, set on its card, not one of OBS's own sources."""
        return self.device.startswith("sluice_")

    @property
    def heard(self) -> bool:
        return self.monitor in (MONITOR_ONLY, MONITOR_AND_OUTPUT)

    @property
    def plays(self) -> bool:
        """It plays something of its own (a media file, a playlist, a web page)."""
        return self.kind in PLAYING_KINDS


# states of the connection
OFF, NO_OBS, NOT_SET, DISABLED, WAITING, CONNECTING, CONNECTED, WRONG_PASSWORD, FAILED = (
    "off",
    "no-obs",
    "not-set",
    "disabled",
    "waiting",
    "connecting",
    "connected",
    "wrong-password",
    "failed",
)


@dataclass
class State:
    """What Sluice knows of OBS through the connection (kept on the engine as ``engine.obs``, for the pages and the report)."""

    status: str = OFF
    detail: str = ""  # why, in a sentence, when it is not connected
    place: str = ""  # where OBS's settings were found
    version: str = ""  # OBS's version
    protocol: str = ""  # obs-websocket's version
    sources: dict = field(default_factory=dict)  # name -> Source (the ones that have sound)
    streaming: bool = False
    recording: bool = False
    scene: str = ""

    @property
    def connected(self) -> bool:
        return self.status == CONNECTED

    def own_sources(self) -> list:
        """OBS's own sound sources (not the ones that record Sluice's devices), by name."""
        return sorted((s for s in self.sources.values() if not s.sluice), key=lambda s: s.name.casefold())

    def recorded_devices(self) -> set:
        return {s.device for s in self.sources.values() if s.device}


def status_line(state: State) -> str:
    """The connection in a sentence."""
    if state.status == CONNECTED:
        live = " · streaming" if state.streaming else ""
        live += " · recording" if state.recording else ""
        return f"Connected to OBS {state.version}".strip() + live
    return {
        OFF: "Sluice does not connect to OBS (turned off)",
        NO_OBS: "OBS's settings were not found on this computer",
        NOT_SET: "OBS has not set up its WebSocket server yet (open OBS once, then Tools › WebSocket Server Settings)",
        DISABLED: "OBS's WebSocket server is off",
        WAITING: "Waiting for OBS (it is not open, or its WebSocket server has not started)",
        CONNECTING: "Connecting to OBS…",
        WRONG_PASSWORD: "OBS refused the password in its own settings (restart OBS, or check the server's settings)",
        FAILED: "Could not talk to OBS",
    }.get(state.status, state.status) + (f": {state.detail}" if state.detail and state.status == FAILED else "")
