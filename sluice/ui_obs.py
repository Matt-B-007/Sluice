# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.10: the connection to OBS (its WebSocket server; see obs_ws) and the window that lists OBS's own sound
sources. The connection runs on Qt's event loop over a plain TCP socket: no thread, and nothing on the audio thread.

What Sluice does through it:
- sees OBS's sound sources as they are added, renamed and removed, and their fader, mute and monitoring;
- sets a source that plays something of its own (a media file, a playlist, a web page) to Monitor and Output the first time
  it sees it, so that you hear it (once for each source: what you set afterwards stays);
- moves a source's fader and mute in OBS when you move them in Sluice, and follows them when you move them in OBS;
- knows whether OBS is streaming or recording;
- adds a source to OBS for a Sluice channel OBS does not record, when you ask it to.
"""

from __future__ import annotations

import collections
import logging
import time
from typing import Callable, Optional

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtNetwork import QTcpSocket
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from . import obs_ws
from . import ui_hud as hud

log = logging.getLogger("sluice.obs")

RETRY_MS = 5000  # how often Sluice looks for OBS while it is not connected (reading a small file; a refused connection)
WRONG_PASSWORD_WAIT = 60.0  # seconds before trying again after OBS refused the password
CONNECT_TIMEOUT_MS = 3000
CLOSE_AUTH_FAILED = 4009  # obs-websocket's close code for a wrong password


class ObsLink(QObject):
    changed = Signal()  # the connection, the list of sources or one of their values changed
    levels = Signal()  # the sources' meters moved (only while they are asked for)
    monitored = Signal(str)  # Sluice set this source to Monitor and Output by itself

    def __init__(self, engine, parent=None, home=None) -> None:
        super().__init__(parent)
        self.engine = engine
        self.home = home
        self.state = obs_ws.State()
        engine.obs = self.state
        self.history: collections.deque = collections.deque(maxlen=20)  # (when, what) for the report
        self.socket: Optional[QTcpSocket] = None
        self._reader = obs_ws.FrameReader()
        self._http = b""
        self._upgraded = False
        self._key = ""
        self._password = ""
        self._pending: dict = {}
        self._next_id = 0
        self._meters = False
        self._retry_after = 0.0
        self._emit_queued = False
        self._port = obs_ws.DEFAULT_PORT
        self.timer = QTimer(self)
        self.timer.setInterval(RETRY_MS)
        self.timer.timeout.connect(self.poke)

    # ------------------------------------------------------------------------------------------------ the connection
    def start(self) -> None:
        self.timer.start()
        self.poke()

    def stop(self) -> None:
        """The window is closing: no more looking for OBS, and nothing more is said to anyone."""
        self.timer.stop()
        self.blockSignals(True)
        self._stopped = True
        self._drop(obs_ws.OFF, quiet=True)

    def _note(self, text: str) -> None:
        self.history.append((time.time(), text))
        log.info("%s", text)

    def _set_status(self, status: str, detail: str = "") -> None:
        if (status, detail) != (self.state.status, self.state.detail):
            if status != self.state.status:
                self._note(obs_ws.status_line(obs_ws.State(status=status, detail=detail, version=self.state.version)))
            self.state.status, self.state.detail = status, detail
            self._changed()

    def _changed(self) -> None:
        """Tell whoever listens, once, after everything that arrived together has been taken in."""
        if not self._emit_queued and not getattr(self, "_stopped", False):
            self._emit_queued = True
            QTimer.singleShot(0, self._emit)

    def _emit(self) -> None:
        self._emit_queued = False
        if not getattr(self, "_stopped", False):
            self.changed.emit()

    def poke(self) -> None:
        """Look for OBS: read where its server is from its own settings and connect when it is on. Called every few seconds
        while not connected; does nothing while connected."""
        if not getattr(self.engine.mixer, "obs_connect", True):
            if self.state.status != obs_ws.OFF:
                self._drop(obs_ws.OFF)
            return
        if self.socket is not None or time.monotonic() < self._retry_after:
            return
        settings = obs_ws.read_settings(self.home)
        self.state.place = settings.place
        if not settings.found:
            self._set_status(obs_ws.NO_OBS)
        elif not settings.known:
            self._set_status(obs_ws.NOT_SET)
        elif not settings.enabled:
            self._set_status(obs_ws.DISABLED)
        else:
            if self.state.status not in (obs_ws.WAITING, obs_ws.WRONG_PASSWORD, obs_ws.FAILED):
                self._set_status(obs_ws.WAITING)
            self._connect(settings)

    def _connect(self, settings: obs_ws.ServerSettings) -> None:
        self._password = settings.password if settings.auth else ""
        self._port = settings.port
        self._reader = obs_ws.FrameReader()
        self._http, self._upgraded, self._pending = b"", False, {}
        self._key = obs_ws.new_key()
        socket = self.socket = QTcpSocket(self)
        socket.connected.connect(self._on_connected)
        socket.readyRead.connect(self._on_ready)
        socket.disconnected.connect(lambda s=socket: self._on_gone(s, "OBS closed the connection"))
        socket.errorOccurred.connect(lambda _e, s=socket: self._on_gone(s, s.errorString()))
        socket.connectToHost("127.0.0.1", settings.port)
        QTimer.singleShot(CONNECT_TIMEOUT_MS, lambda s=socket: self._give_up(s))

    def _give_up(self, socket) -> None:
        if socket is self.socket and self.state.status != obs_ws.CONNECTED:
            self._drop(self.state.status if self.state.status != obs_ws.CONNECTING else obs_ws.WAITING, quiet=True)

    def _on_connected(self) -> None:
        if self.socket is not None:
            self.socket.write(obs_ws.handshake("127.0.0.1", self._port, self._key))

    def _on_gone(self, socket, why: str = "") -> None:
        if socket is not self.socket:
            return
        was = self.state.status
        if was == obs_ws.CONNECTED:  # 0.15.0-beta.11: say why a working connection ended (the report showed only "Connected")
            self._note(f"Lost the connection to OBS: {why or 'no reason given'}")
        self._drop(obs_ws.WAITING if was in (obs_ws.CONNECTED, obs_ws.CONNECTING, obs_ws.WAITING) else was)

    def _drop(self, status: str, detail: str = "", quiet: bool = False) -> None:
        socket, self.socket = self.socket, None
        if socket is not None:
            try:
                socket.blockSignals(True)
                socket.abort()
                socket.deleteLater()
            except RuntimeError:
                pass
        self._pending = {}
        had = bool(self.state.sources) or self.state.streaming or self.state.recording
        self.state.sources = {}
        self.state.streaming = self.state.recording = False
        self.state.scene = ""
        self._meters = False
        if quiet and status == self.state.status and not had:
            return
        self._set_status(status, detail)
        if had:
            self._changed()

    def _on_ready(self) -> None:
        socket = self.socket
        if socket is None:
            return
        data = bytes(socket.readAll())
        if not self._upgraded:
            self._http += data
            end = self._http.find(b"\r\n\r\n")
            if end < 0:
                if len(self._http) > 16384:
                    self._drop(obs_ws.FAILED, "not a WebSocket server")
                return
            wrong = obs_ws.check_handshake(self._http[:end], self._key)
            if wrong:
                self._drop(obs_ws.FAILED, wrong)
                return
            data, self._http, self._upgraded = self._http[end + 4 :], b"", True
        for opcode, payload in self._reader.feed(data):
            if self.socket is not socket:
                return  # (dropped while handling the one before)
            if opcode == obs_ws.OP_TEXT:
                self._message(payload)
            elif opcode == obs_ws.OP_PING:
                socket.write(obs_ws.encode_frame(obs_ws.OP_PONG, payload))
            elif opcode == obs_ws.OP_CLOSE:
                code = int.from_bytes(payload[:2], "big") if len(payload) >= 2 else 0
                if code == CLOSE_AUTH_FAILED:
                    self._retry_after = time.monotonic() + WRONG_PASSWORD_WAIT
                    self._drop(obs_ws.WRONG_PASSWORD)
                else:
                    if self.state.status == obs_ws.CONNECTED:
                        reason = payload[2:].decode("utf-8", "replace").strip()
                        self._note(f"Lost the connection to OBS: OBS closed it (code {code}{': ' + reason if reason else ''})")
                    self._drop(obs_ws.WAITING)
                return
        if self._reader.error and self.socket is socket:
            self._drop(obs_ws.FAILED, self._reader.error)

    def _send(self, op: int, data: dict) -> None:
        if self.socket is not None and self._upgraded:
            self.socket.write(obs_ws.encode_frame(obs_ws.OP_TEXT, obs_ws.message(op, data)))

    def request(self, kind: str, data: Optional[dict] = None, then: Optional[Callable] = None) -> None:
        """Ask OBS for something. ``then(ok, answer)`` is called with its answer (a dict; empty when it refused)."""
        if not self.state.connected:
            if then is not None:
                then(False, {})
            return
        self._next_id += 1
        request_id = f"sluice-{self._next_id}"
        if then is not None:
            self._pending[request_id] = then
        self._send(obs_ws.REQUEST, obs_ws.request(kind, request_id, data))

    # --------------------------------------------------------------------------------------------------- what OBS says
    def _message(self, payload: bytes) -> None:
        parsed = obs_ws.parse(payload)
        if parsed is None:
            return
        op, data = parsed
        if op == obs_ws.HELLO:
            self.state.protocol = str(data.get("obsWebSocketVersion", ""))
            self._send(obs_ws.IDENTIFY, obs_ws.identify(data, self._password))
            self._password = ""  # (not kept a moment longer than it is needed)
        elif op == obs_ws.IDENTIFIED:
            # 0.15.0-beta.11: OBS also answers a Reidentify (the meters turned on or off as the Sources window opens and
            # closes) with Identified. beta.10 took that for a new connection: it read every source again (an answer could
            # put a fader you were moving back) and logged "Connected" again, which looked like the connection dropping.
            if self.state.status == obs_ws.CONNECTED:
                return
            self._set_status(obs_ws.CONNECTED)
            self._ask_everything()
        elif op == obs_ws.EVENT:
            self._event(str(data.get("eventType", "")), data.get("eventData") if isinstance(data.get("eventData"), dict) else {})
        elif op == obs_ws.RESPONSE:
            then = self._pending.pop(str(data.get("requestId", "")), None)
            if then is not None:
                status = data.get("requestStatus") if isinstance(data.get("requestStatus"), dict) else {}
                answer = data.get("responseData") if isinstance(data.get("responseData"), dict) else {}
                then(status.get("result") is True, answer)

    def _ask_everything(self) -> None:
        def version(ok, answer) -> None:
            if ok:
                self.state.version = str(answer.get("obsVersion", ""))
                self._note(f"Connected to OBS {self.state.version} (obs-websocket {self.state.protocol})")
                self._changed()

        def inputs(ok, answer) -> None:
            for item in answer.get("inputs", []) if ok and isinstance(answer.get("inputs"), list) else []:
                if isinstance(item, dict) and isinstance(item.get("inputName"), str):
                    self._load_source(item["inputName"], str(item.get("unversionedInputKind") or item.get("inputKind") or ""))

        self.request("GetVersion", None, version)
        self.request("GetInputList", None, inputs)
        self.request("GetStreamStatus", None, lambda ok, a: self._output("streaming", ok and a.get("outputActive") is True))
        self.request("GetRecordStatus", None, lambda ok, a: self._output("recording", ok and a.get("outputActive") is True))
        self.request("GetCurrentProgramScene", None, lambda ok, a: self._scene(a) if ok else None)

    def _scene(self, answer: dict) -> None:
        self.state.scene = str(answer.get("currentProgramSceneName") or answer.get("sceneName") or "")

    def _output(self, which: str, active: bool) -> None:
        if getattr(self.state, which) != bool(active):
            setattr(self.state, which, bool(active))
            self._note(f"OBS {'started' if active else 'stopped'} {which}")
            self._changed()

    def _load_source(self, name: str, kind: str) -> None:
        """Take in one of OBS's sources, if it has sound (OBS refuses to tell the volume of one that has none)."""

        def volume(ok, answer) -> None:
            if not ok:
                return
            source = self.state.sources.get(name) or obs_ws.Source(name, kind)
            source.kind = kind or source.kind
            source.db = _number(answer.get("inputVolumeDb"), 0.0)
            self.state.sources[name] = source
            self._changed()
            self.request("GetInputMute", {"inputName": name}, muted)
            self.request("GetInputSettings", {"inputName": name}, settings)
            self.request("GetInputAudioMonitorType", {"inputName": name}, monitor)

        def muted(ok, answer) -> None:
            source = self.state.sources.get(name)
            if ok and source is not None:
                source.muted = answer.get("inputMuted") is True
                self._changed()

        def settings(ok, answer) -> None:
            source = self.state.sources.get(name)
            inner = answer.get("inputSettings") if ok and isinstance(answer.get("inputSettings"), dict) else {}
            device = inner.get(obs_ws.DEVICE_SETTING)
            if source is not None and isinstance(device, str):
                source.device = device
                self._changed()

        def monitor(ok, answer) -> None:
            source = self.state.sources.get(name)
            if ok and source is not None:
                source.monitor = str(answer.get("monitorType") or obs_ws.MONITOR_NONE)
                self._first_seen(source)
                self._changed()

        self.request("GetInputVolume", {"inputName": name}, volume)

    def _first_seen(self, source: obs_ws.Source) -> None:
        """The first time Sluice sees a source that plays something of its own and is not monitored: set it to Monitor and
        Output, so that you hear it. Only once for each source: what you choose in OBS afterwards is left alone."""
        seen = self.engine.mixer.obs_sources_seen
        if source.name in seen:
            return
        seen.append(source.name)
        del seen[:-200]
        if source.plays and source.monitor == obs_ws.MONITOR_NONE and not source.sluice:
            self._note("Set a source in OBS to Monitor and Output, so that you hear it")
            self.set_monitor(source.name, True)
            self.monitored.emit(source.name)

    def _event(self, kind: str, data: dict) -> None:
        name = data.get("inputName") if isinstance(data.get("inputName"), str) else ""
        source = self.state.sources.get(name)
        if kind == "InputVolumeMeters":
            moved = False
            for item in data.get("inputs", []) if isinstance(data.get("inputs"), list) else []:
                if isinstance(item, dict):
                    target = self.state.sources.get(item.get("inputName"))
                    if target is not None:
                        target.peak = obs_ws.peak_of(item.get("inputLevelsMul"))
                        moved = True
            if moved:
                self.levels.emit()
            return
        if kind == "InputCreated" and name:
            self._load_source(name, str(data.get("unversionedInputKind") or data.get("inputKind") or ""))
        elif kind == "InputRemoved" and name in self.state.sources:
            del self.state.sources[name]
        elif kind == "InputNameChanged" and isinstance(data.get("oldInputName"), str):
            old = self.state.sources.pop(data["oldInputName"], None)
            if old is not None and name:
                old.name = name
                self.state.sources[name] = old
                seen = self.engine.mixer.obs_sources_seen
                if data["oldInputName"] in seen and name not in seen:
                    seen.append(name)
        elif kind == "InputVolumeChanged" and source is not None:
            source.db = _number(data.get("inputVolumeDb"), source.db)
        elif kind == "InputMuteStateChanged" and source is not None:
            source.muted = data.get("inputMuted") is True
        elif kind == "InputAudioMonitorTypeChanged" and source is not None:
            source.monitor = str(data.get("monitorType") or obs_ws.MONITOR_NONE)
        elif kind == "InputSettingsChanged" and source is not None:
            inner = data.get("inputSettings") if isinstance(data.get("inputSettings"), dict) else {}
            if isinstance(inner.get(obs_ws.DEVICE_SETTING), str):
                source.device = inner[obs_ws.DEVICE_SETTING]
        elif kind == "StreamStateChanged":
            self._output("streaming", data.get("outputActive") is True)
            return
        elif kind == "RecordStateChanged":
            self._output("recording", data.get("outputActive") is True)
            return
        elif kind == "CurrentProgramSceneChanged":
            self.state.scene = str(data.get("sceneName") or "")
            return
        elif kind == "ExitStarted":
            self._drop(obs_ws.WAITING)
            return
        else:
            return
        self._changed()

    # ---------------------------------------------------------------------------------------------- what Sluice changes
    def set_volume(self, name: str, db: float) -> None:
        source = self.state.sources.get(name)
        if source is None:
            return
        source.db = max(-100.0, min(26.0, float(db)))
        self.request("SetInputVolume", {"inputName": name, "inputVolumeDb": round(source.db, 2)})

    def set_muted(self, name: str, muted: bool) -> None:
        source = self.state.sources.get(name)
        if source is None:
            return
        source.muted = bool(muted)
        self.request("SetInputMute", {"inputName": name, "inputMuted": bool(muted)})
        self._changed()

    def set_monitor(self, name: str, heard: bool) -> None:
        """Hear this source (Monitor and Output: your stream gets it and OBS plays it for you) or not (Monitor off)."""
        source = self.state.sources.get(name)
        if source is None:
            return
        source.monitor = obs_ws.MONITOR_AND_OUTPUT if heard else obs_ws.MONITOR_NONE
        self.request("SetInputAudioMonitorType", {"inputName": name, "monitorType": source.monitor})
        self._changed()

    def want_meters(self, on: bool) -> None:
        """Ask OBS for its sources' levels (20 times a second), or stop asking. Only while they are shown."""
        if on == self._meters or not self.state.connected:
            return
        self._meters = on
        self._send(obs_ws.REIDENTIFY, {"eventSubscriptions": obs_ws.EVENTS_USUAL | (obs_ws.EVENTS_METERS if on else 0)})
        if not on:
            for source in self.state.sources.values():
                source.peak = 0.0

    def add_channels(self, channels: list, then: Callable) -> None:
        """Add a source to OBS's current scene for each of these Sluice channels (``then(added, failed)``: their labels).
        The source records the channel's own device, the way OBS already records the others."""
        if not self.state.connected or not channels:
            then([], [c.label for c in channels])
            return
        kind = next((s.kind for s in self.state.sources.values() if s.sluice and s.kind), obs_ws.CAPTURE_KIND)
        added, failed, left = [], [], [len(channels)]

        def scene(ok, answer) -> None:
            name = str(answer.get("currentProgramSceneName") or answer.get("sceneName") or "") if ok else ""
            if not name:
                then([], [c.label for c in channels])
                return
            for channel in channels:
                self.request(
                    "CreateInput",
                    {
                        "sceneName": name,
                        "inputName": f"Sluice: {channel.label}",
                        "inputKind": kind,
                        "inputSettings": {obs_ws.DEVICE_SETTING: f"{channel.solo_sink_name}_mic"},
                        "sceneItemEnabled": True,
                    },
                    lambda ok, _a, c=channel: one(ok, c),
                )

        def one(ok: bool, channel) -> None:
            (added if ok else failed).append(channel.label)
            left[0] -= 1
            if left[0] == 0:
                self._note(f"Added {len(added)} source(s) to OBS for Sluice's channels ({len(failed)} refused)")
                then(added, failed)

        self.request("GetCurrentProgramScene", None, scene)


def _number(value, fallback: float) -> float:
    return float(value) if isinstance(value, (int, float)) and value == value else fallback


# ============================================================================================== the sources window
SLIDER_STEPS = 1000


def _db_text(db: float) -> str:
    """A fader's place as Sluice writes levels: the percent of its dials, then the dB OBS shows."""
    if db <= -99.0:
        return "Off"
    from . import ui_base

    return f"{ui_base.db_to_percent(max(-60.0, db)):.0f}% · {db:+.1f} dB".replace("-", "\u2212")


class _Row(QFrame):
    """One of OBS's sources: its name, the fader OBS sends to your stream, Mute, and whether you hear it."""

    def __init__(self, link: ObsLink, source: obs_ws.Source) -> None:
        super().__init__()
        self.link, self.name = link, source.name
        self.setObjectName("obsrow")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 10, 12, 10)
        outer.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(10)
        self.title = QLabel(source.name)
        self.title.setObjectName("rowname")
        top.addWidget(self.title, 1)
        self.value = QLabel("")
        self.value.setObjectName("rowhint")
        top.addWidget(self.value)
        outer.addLayout(top)
        mid = QHBoxLayout()
        mid.setSpacing(10)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, SLIDER_STEPS)
        self.slider.setPageStep(50)
        self.slider.setAccessibleName(f"{source.name}: level on your stream (OBS's fader)")
        self.slider.setToolTip("How loud this is on your stream. It moves this source's fader in OBS")
        self.slider.valueChanged.connect(self._moved)
        mid.addWidget(self.slider, 1)
        self.mute = QPushButton("Mute")
        self.mute.setCheckable(True)
        self.mute.setObjectName("obsmute")
        self.mute.setAccessibleName(f"Mute {source.name} in OBS")
        self.mute.setToolTip("Mute this source in OBS: off your stream, and you do not hear it either")
        self.mute.clicked.connect(lambda _c=False: self.link.set_muted(self.name, self.mute.isChecked()))
        mid.addWidget(self.mute)
        outer.addLayout(mid)
        low = QHBoxLayout()
        low.setSpacing(10)
        self.meter = QProgressBar()
        self.meter.setRange(0, 100)
        self.meter.setTextVisible(False)
        self.meter.setFixedHeight(6)
        self.meter.setAccessibleName(f"{source.name}: level now")
        low.addWidget(self.meter, 1)
        self.hear = QCheckBox("I hear it")
        self.hear.setToolTip(
            "On: OBS plays it for you as well (Monitor and Output); how loud is the Listen dial of the OBS channel in Sluice. "
            "Off: only your stream gets it"
        )
        self.hear.clicked.connect(lambda _c=False: self.link.set_monitor(self.name, self.hear.isChecked()))
        low.addWidget(self.hear)
        outer.addLayout(low)
        self.sync(source)

    def _moved(self, value: int) -> None:
        if self.slider.signalsBlocked():
            return
        pos = value / SLIDER_STEPS
        db = -100.0 if value <= 0 else hud.pos_to_db(pos)
        self.link.set_volume(self.name, db)
        self.value.setText(_db_text(db))

    def sync(self, source: obs_ws.Source) -> None:
        if not self.slider.isSliderDown():  # (not while you hold it: OBS's echo of your own move would fight your hand)
            self.slider.blockSignals(True)
            self.slider.setValue(
                0 if source.db <= -99.0 else round(hud.db_to_pos(max(-60.0, min(12.0, source.db))) * SLIDER_STEPS)
            )
            self.slider.blockSignals(False)
            self.value.setText(_db_text(source.db))
        self.mute.setChecked(source.muted)
        self.mute.setText("Muted" if source.muted else "Mute")
        self.hear.setChecked(source.heard)
        if source.monitor == obs_ws.MONITOR_ONLY:
            self.hear.setText("I hear it (your stream does not: Monitor only)")
        else:
            self.hear.setText("I hear it")

    def level(self, source: obs_ws.Source) -> None:
        self.meter.setValue(round(100 * hud.peak_to_pos(source.peak)) if not source.muted else 0)


class ObsSourcesDialog(QDialog):
    """OBS's own sound sources (music on a start page, alerts, a video), each with the fader OBS sends to your stream."""

    def __init__(self, link: ObsLink, parent=None) -> None:
        super().__init__(parent)
        self.link = link
        self.setWindowTitle("OBS sources")
        self.setMinimumSize(460, 320)
        self.resize(520, 460)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 16, 18, 16)
        outer.setSpacing(10)
        self.heading = QLabel("OBS sources")
        self.heading.setStyleSheet(hud.heading_css(18, 700, 2))
        outer.addWidget(self.heading)
        self.status = QLabel("")
        self.status.setObjectName("rowhint")
        self.status.setWordWrap(True)
        outer.addWidget(self.status)
        self.note = QLabel(
            "These are sound sources inside OBS itself. The slider is the source's own fader in OBS (your stream's level): "
            "move it here or in OBS. How loud you hear them is the Listen dial of the OBS channel in Sluice."
        )
        self.note.setObjectName("hint")
        self.note.setWordWrap(True)
        outer.addWidget(self.note)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.host = QWidget()
        self.rows_layout = QVBoxLayout(self.host)
        self.rows_layout.setContentsMargins(0, 0, 6, 0)
        self.rows_layout.setSpacing(8)
        self.rows_layout.addStretch(1)
        scroll.setWidget(self.host)
        outer.addWidget(scroll, 1)
        self.empty = QLabel("")
        self.empty.setObjectName("hint")
        self.empty.setWordWrap(True)
        outer.addWidget(self.empty)
        close = QPushButton("Close")
        close.clicked.connect(self.close)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        bottom.addWidget(close)
        outer.addLayout(bottom)
        self.rows: dict = {}
        link.changed.connect(self.sync)
        link.levels.connect(self._levels)
        self.sync()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.link.want_meters(True)

    def hideEvent(self, event) -> None:  # noqa: N802
        self.link.want_meters(False)
        super().hideEvent(event)

    def sync(self) -> None:
        state = self.link.state
        self.status.setText(obs_ws.status_line(state))
        sources = state.own_sources() if state.connected else []
        names = [s.name for s in sources]
        if names != list(self.rows):
            for row in self.rows.values():
                row.hide()
                row.deleteLater()
            self.rows = {}
            for source in sources:
                row = _Row(self.link, source)
                self.rows[source.name] = row
                self.rows_layout.insertWidget(self.rows_layout.count() - 1, row)
        for source in sources:
            self.rows[source.name].sync(source)
        if not state.connected:
            self.empty.setText("Not connected to OBS. Settings › Set up your apps › OBS says how to connect.")
        elif not sources:
            self.empty.setText(
                "OBS has no sound sources of its own. Add one in OBS (a media source, a browser source) and it appears here."
            )
        else:
            self.empty.setText("")
        self.empty.setVisible(bool(self.empty.text()))
        self.note.setVisible(bool(sources))
        if self.isVisible():
            self.link.want_meters(True)

    def _levels(self) -> None:
        for name, row in self.rows.items():
            source = self.link.state.sources.get(name)
            if source is not None:
                row.level(source)
