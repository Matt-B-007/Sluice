# SPDX-License-Identifier: GPL-3.0-or-later
"""A stand-in for OBS's WebSocket server (obs-websocket 5), for the tests: it speaks the same protocol on a local port, keeps
a few sources, answers the requests Sluice makes and can send the events OBS sends. It also writes the settings file OBS
keeps, so that Sluice finds the port and the password the way it does with the real one."""

import base64
import hashlib
import json

from PySide6.QtCore import QObject
from PySide6.QtNetwork import QHostAddress, QTcpServer

from sluice import obs_ws


class FakeObs(QObject):
    def __init__(self, password: str = "s3cret-pass", parent=None) -> None:
        super().__init__(parent)
        self.password = password
        self.salt, self.challenge = "c2FsdA==", "Y2hhbGxlbmdl"
        self.server = QTcpServer(self)
        assert self.server.listen(QHostAddress.SpecialAddress.LocalHost, 0)
        self.port = self.server.serverPort()
        self.server.newConnection.connect(self._accept)
        self.clients: list = []
        self.requests: list = []  # (type, data) in the order they came
        self.identified = 0
        self.subscriptions = 0
        self.scene = "Main"
        self.streaming = self.recording = False
        self.created: list = []
        # name -> {kind, db, muted, monitor, settings}; a source with no "db" has no sound
        self.inputs = {
            "Start page music": {"kind": "ffmpeg_source", "db": -6.0, "muted": False, "monitor": obs_ws.MONITOR_NONE},
            "Alerts": {"kind": "browser_source", "db": 0.0, "muted": False, "monitor": obs_ws.MONITOR_AND_OUTPUT},
            "Mic": {
                "kind": "pulse_input_capture",
                "db": 0.0,
                "muted": False,
                "monitor": obs_ws.MONITOR_NONE,
                "settings": {"device_id": "sluice_solo_mic_mic"},
            },
            "Camera": {"kind": "v4l2_input"},
        }

    def write_settings(self, home, enabled: bool = True, place: str = ".config/obs-studio", auth: bool = True) -> None:
        folder = home / place / "plugin_config" / "obs-websocket"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "config.json").write_text(
            json.dumps(
                {
                    "server_enabled": enabled,
                    "server_port": self.port,
                    "server_password": self.password,
                    "auth_required": auth,
                    "alerts_enabled": False,
                }
            )
        )

    def close(self) -> None:
        for client in list(self.clients):
            client["socket"].abort()
        self.server.close()

    # ------------------------------------------------------------------------------------------------------ plumbing
    def _accept(self) -> None:
        while self.server.hasPendingConnections():
            socket = self.server.nextPendingConnection()
            client = {"socket": socket, "http": b"", "up": False, "reader": obs_ws.FrameReader(), "ok": False}
            self.clients.append(client)
            socket.readyRead.connect(lambda c=client: self._read(c))
            socket.disconnected.connect(lambda c=client: self.clients.remove(c) if c in self.clients else None)

    def _read(self, client) -> None:
        socket = client["socket"]
        data = bytes(socket.readAll())
        if not client["up"]:
            client["http"] += data
            end = client["http"].find(b"\r\n\r\n")
            if end < 0:
                return
            head = client["http"][:end].decode("latin-1")
            key = next(
                line.split(":", 1)[1].strip() for line in head.split("\r\n") if line.lower().startswith("sec-websocket-key")
            )
            socket.write(
                (
                    "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                    f"Sec-WebSocket-Accept: {obs_ws.accept_key(key)}\r\nSec-WebSocket-Protocol: obswebsocket.json\r\n\r\n"
                ).encode("ascii")
            )
            data, client["up"] = client["http"][end + 4 :], True
            hello = {"obsWebSocketVersion": "5.5.4", "rpcVersion": 1}
            if self.password:
                hello["authentication"] = {"challenge": self.challenge, "salt": self.salt}
            self._send(client, obs_ws.HELLO, hello)
        for opcode, payload in client["reader"].feed(data):
            if opcode == obs_ws.OP_TEXT:
                self._message(client, json.loads(payload.decode("utf-8")))

    def _send(self, client, op: int, data: dict) -> None:
        client["socket"].write(obs_ws.encode_frame(obs_ws.OP_TEXT, obs_ws.message(op, data), mask=b""))

    def expected_auth(self) -> str:
        secret = base64.b64encode(hashlib.sha256((self.password + self.salt).encode()).digest()).decode()
        return base64.b64encode(hashlib.sha256((secret + self.challenge).encode()).digest()).decode()

    def _message(self, client, value: dict) -> None:
        op, data = value["op"], value.get("d", {})
        if op == obs_ws.IDENTIFY:
            if self.password and data.get("authentication") != self.expected_auth():
                client["socket"].write(
                    obs_ws.encode_frame(obs_ws.OP_CLOSE, (4009).to_bytes(2, "big") + b"Authentication failed.", mask=b"")
                )
                client["socket"].disconnectFromHost()
                return
            client["ok"] = True
            self.identified += 1
            self.subscriptions = data.get("eventSubscriptions", 0)
            self._send(client, obs_ws.IDENTIFIED, {"negotiatedRpcVersion": 1})
        elif op == obs_ws.REIDENTIFY:
            self.subscriptions = data.get("eventSubscriptions", 0)
            self._send(client, obs_ws.IDENTIFIED, {"negotiatedRpcVersion": 1})
        elif op == obs_ws.REQUEST and client["ok"]:
            kind, request_id, asked = data["requestType"], data["requestId"], data.get("requestData", {})
            self.requests.append((kind, asked))
            ok, answer = self._answer(kind, asked)
            reply = {"requestType": kind, "requestId": request_id, "requestStatus": {"result": ok, "code": 100 if ok else 604}}
            if ok and answer:
                reply["responseData"] = answer
            self._send(client, obs_ws.RESPONSE, reply)

    def _answer(self, kind: str, asked: dict) -> tuple:
        name = asked.get("inputName")
        source = self.inputs.get(name)
        audio = source is not None and "db" in source
        if kind == "GetVersion":
            return True, {"obsVersion": "31.0.2", "obsWebSocketVersion": "5.5.4", "rpcVersion": 1}
        if kind == "GetInputList":
            return True, {
                "inputs": [
                    {"inputName": n, "inputKind": s["kind"], "unversionedInputKind": s["kind"]} for n, s in self.inputs.items()
                ]
            }
        if kind == "GetStreamStatus":
            return True, {"outputActive": self.streaming}
        if kind == "GetRecordStatus":
            return True, {"outputActive": self.recording}
        if kind == "GetCurrentProgramScene":
            return True, {"currentProgramSceneName": self.scene}
        if kind == "GetInputVolume":
            return (True, {"inputVolumeDb": source["db"], "inputVolumeMul": 10 ** (source["db"] / 20)}) if audio else (False, {})
        if kind == "GetInputMute":
            return (True, {"inputMuted": source["muted"]}) if audio else (False, {})
        if kind == "GetInputAudioMonitorType":
            return (True, {"monitorType": source["monitor"]}) if audio else (False, {})
        if kind == "GetInputSettings":
            return (True, {"inputSettings": source.get("settings", {}), "inputKind": source["kind"]}) if source else (False, {})
        if kind == "SetInputVolume" and audio:
            source["db"] = asked["inputVolumeDb"]
            self.send_event("InputVolumeChanged", {"inputName": name, "inputVolumeDb": source["db"], "inputVolumeMul": 1.0})
            return True, {}
        if kind == "SetInputMute" and audio:
            source["muted"] = asked["inputMuted"]
            self.send_event("InputMuteStateChanged", {"inputName": name, "inputMuted": source["muted"]})
            return True, {}
        if kind == "SetInputAudioMonitorType" and audio:
            source["monitor"] = asked["monitorType"]
            self.send_event("InputAudioMonitorTypeChanged", {"inputName": name, "monitorType": source["monitor"]})
            return True, {}
        if kind == "CreateInput":
            if asked.get("sceneName") != self.scene or name in self.inputs:
                return False, {}
            self.inputs[name] = {
                "kind": asked["inputKind"],
                "db": 0.0,
                "muted": False,
                "monitor": obs_ws.MONITOR_NONE,
                "settings": dict(asked.get("inputSettings", {})),
            }
            self.created.append(asked)
            self.send_event(
                "InputCreated", {"inputName": name, "inputKind": asked["inputKind"], "unversionedInputKind": asked["inputKind"]}
            )
            return True, {"sceneItemId": 7}
        return False, {}

    # ----------------------------------------------------------------------------------------------- what OBS can do
    def send_event(self, kind: str, data: dict) -> None:
        for client in self.clients:
            if client["ok"]:
                self._send(client, obs_ws.EVENT, {"eventType": kind, "eventIntent": 8, "eventData": data})

    def add_source(self, name: str, kind: str = "ffmpeg_source", monitor: str = obs_ws.MONITOR_NONE) -> None:
        self.inputs[name] = {"kind": kind, "db": 0.0, "muted": False, "monitor": monitor}
        self.send_event("InputCreated", {"inputName": name, "inputKind": kind, "unversionedInputKind": kind})

    def move_fader(self, name: str, db: float) -> None:
        self.inputs[name]["db"] = db
        self.send_event("InputVolumeChanged", {"inputName": name, "inputVolumeDb": db, "inputVolumeMul": 10 ** (db / 20)})

    def go_live(self, on: bool = True) -> None:
        self.streaming = on
        self.send_event(
            "StreamStateChanged",
            {"outputActive": on, "outputState": "OBS_WEBSOCKET_OUTPUT_STARTED" if on else "OBS_WEBSOCKET_OUTPUT_STOPPED"},
        )

    def meters(self, levels: dict) -> None:
        self.send_event(
            "InputVolumeMeters",
            {"inputs": [{"inputName": n, "inputLevelsMul": [[v * 0.7, v, v], [v * 0.7, v, v]]} for n, v in levels.items()]},
        )
