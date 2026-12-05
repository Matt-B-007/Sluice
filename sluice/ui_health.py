# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.6: the Audio health panel in the console's top row (where the Output panel was) and its Details window.

The panel says in one line whether the sound is fine ("AUDIO HEALTHY", "CRACKLING", "BREAKING UP"), with the delay, the
quality and the crackles as plain numbers, the last 10 minutes as a strip, what records Sluice, and a one-tap fix when there
is trouble. Details has the delay picker, the crackle history, how hard the engine works and the devices' rates."""

from __future__ import annotations

import time

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QPainter
from PySide6.QtWidgets import QDialog, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from . import health
from . import ui_hud as hud
from .model import BUFFER_CHOICES, MONITOR
from .ui_console import _heading, _label, _recolor


def state_color(state: str) -> str:
    """Green, amber or red for "ok", "crackle" or "bad", in the look in use (0.15.0-beta.9: asked for when needed; a table
    made when the program started kept the Console look's colours)."""
    return {"ok": hud.LIVE, "crackle": hud.WARN, "bad": hud.MUTE}[state]


class CrackleStrip(QWidget):
    """The last 10 minutes, one bar per 10 s; a red bar where crackles were counted."""

    def __init__(self, height: int = 10) -> None:
        super().__init__()
        self.bars: list = [0] * health.STRIP_BARS
        self.setFixedHeight(height)
        self.setMinimumWidth(120)

    def set_bars(self, bars: list) -> None:
        if bars != self.bars:
            self.bars = list(bars)
            self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        n = max(1, len(self.bars))
        w = self.width() / n
        for i, count in enumerate(self.bars):
            hit = count > 0
            h = self.height() if hit else self.height() * 0.45
            color = hud.MUTE if hit else hud.SEG_OFF
            p.fillRect(QRectF(i * w + 0.5, self.height() - h, max(1.0, w - 1.5), h), QColor(color))
        p.end()


def _stat(name: str) -> tuple:
    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(1)
    value = _label("", font=hud.hud_font(18, 700, 4))
    lay.addWidget(value, 0, Qt.AlignmentFlag.AlignHCenter)
    lay.addWidget(_label(name, font=hud.mono_font(10, 600), color=hud.DIM), 0, Qt.AlignmentFlag.AlignHCenter)
    return box, value


class HealthPanel(hud.Panel):
    """Audio health, in the top row."""

    def __init__(self, window) -> None:
        super().__init__(hud.LIVE)
        self.window_ = window
        self.setMinimumWidth(320)
        self.setMaximumWidth(380)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("How your audio is doing. Click for details and the delay setting.")
        self.setAccessibleName("Audio health")
        self.state = "ok"
        self.offer = None
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 14, 18, 12)
        box.setSpacing(8)
        head = QHBoxLayout()
        head.addWidget(_heading("AUDIO HEALTH"), 1)
        self.details_link = hud.HudButton("Details ›", height=22)
        self.details_link.setFont(hud.mono_font(10, 600))
        self.details_link.setToolTip("Open the details: the delay, the crackles, the engine's work and your devices")
        self.details_link.clicked.connect(lambda _c=False: self.open_details())
        head.addWidget(self.details_link)
        box.addLayout(head)
        line_box = QWidget()  # 0.15.0-beta.8: one height, Fix button or not (it grew 15 px and pushed the cards down)
        line_box.setFixedHeight(32)
        line = QHBoxLayout(line_box)
        line.setContentsMargins(0, 0, 0, 0)
        self.title = _label(health.TITLES["ok"], font=hud.hud_font(19, 700, 6))
        line.addWidget(self.title, 1)
        self.fix = hud.HudButton("", "warn", checkable=True, height=26)
        self.fix.setFixedHeight(28)
        keep = self.fix.sizePolicy()
        keep.setRetainSizeWhenHidden(False)
        self.fix.setSizePolicy(keep)
        self.fix.setChecked(True)
        self.fix.clicked.connect(lambda _c=False: self._fix())
        self.fix.hide()
        line.addWidget(self.fix)
        box.addWidget(line_box)
        stats = QHBoxLayout()
        for key, name in (("delay", "DELAY"), ("quality", "QUALITY"), ("crackles", "CRACKLES")):
            widget, value = _stat(name)
            setattr(self, f"{key}_value", value)
            stats.addWidget(widget, 1)
        box.addLayout(stats)
        self.strip = CrackleStrip(10)
        self.strip.setToolTip("The last 10 minutes: a red bar where the sound crackled")
        box.addWidget(self.strip)
        obs = QHBoxLayout()
        obs.setSpacing(6)
        obs.addWidget(_label("■", font=hud.mono_font(10, 700), color=hud.CAST))
        self.obs_line = _label("Nothing records Sluice right now", font=hud.text_font(12), color=hud.TEXT2, shrink=True)
        obs.addWidget(self.obs_line, 1)
        box.addLayout(obs)
        self.details = None
        self.refresh(force=True)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.open_details()
        super().mouseReleaseEvent(event)

    def refresh(self, force: bool = False) -> None:
        """0.15.0-beta.8: at most once a second (it ran with every tick of the window's timer) unless ``force``."""
        now = time.monotonic()
        engine = self.window_.engine
        sig = (engine.crackles.total, int(engine.io.blocksize))  # (a new crackle or delay shows at once)
        if not force and sig == getattr(self, "_sig", None) and now - getattr(self, "_refreshed", -99.0) < 1.0:
            return
        self._refreshed, self._sig = now, sig
        io = engine.io
        frames, rate = int(io.blocksize), int(io.sample_rate or 48000)
        state = engine.health_state()
        offer = engine.delay_offer()
        if state != self.state:
            self.state = state
            color = state_color(state)
            self.bar = color
            self.edge = hud.EDGE if state == "ok" else color
            self.title.setText(health.TITLES[state])
            _recolor(self.title, hud.TEXT if state == "ok" else color)
            self.update()
        bigger = offer if (offer is not None and offer > frames and state != "ok") else None
        self.offer = bigger
        self.fix.setVisible(bigger is not None)
        if bigger is not None:
            self.fix.tone = "danger" if state == "bad" else "warn"
            self.fix.setText(f"Fix: {health.delay_text(bigger, rate)}")
            self.fix.setToolTip(
                f"Raise the delay from {health.delay_text(frames, rate)} to {health.delay_text(bigger, rate)}: more room for "
                "slow moments, so fewer crackles. You can undo it."
            )
        self.delay_value.setText(health.delay_text(frames, rate))
        self.quality_value.setText(health.rate_text(rate))
        total = engine.crackles.total
        self.crackles_value.setText(str(total))
        _recolor(self.crackles_value, hud.TEXT if state == "ok" else state_color(state))
        self.strip.set_bars(engine.crackles.bars(now))
        if self.details is not None and self.details.isVisible():
            self.details.refresh()

    def set_recorders(self, text: str) -> None:
        if text != self.obs_line.text():
            self.obs_line.setText(text)
            self.obs_line.setToolTip(text)

    def _fix(self) -> None:
        self.fix.setChecked(True)
        if self.offer is not None:
            self.window_.apply_delay(self.offer)
            self.refresh(force=True)

    def open_details(self) -> None:
        if self.details is None:
            self.details = HealthDetails(self.window_)
        self.details.refresh()
        self.details.show()
        self.details.raise_()
        self.details.activateWindow()


class HealthDetails(QDialog):
    """Details: the reason and the fix, the delay, the crackles, the engine's work, the devices, a copy for a bug report."""

    def __init__(self, window) -> None:
        super().__init__(window)
        self.window_ = window
        self.setWindowTitle("Audio health")
        self.setObjectName("healthdetails")
        self.setStyleSheet(f"QDialog#healthdetails {{ background: {hud.BG}; }}")
        self.setMinimumWidth(460)
        self.not_now = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setStyleSheet(f"QScrollArea {{ background: {hud.BG}; }}")
        panel = hud.Panel(hud.LIVE, edge=hud.EDGE_HI)
        self.panel = panel
        scroll.setWidget(panel)
        outer.addWidget(scroll)
        box = QVBoxLayout(panel)
        box.setContentsMargins(20, 16, 20, 18)
        box.setSpacing(10)
        box.addWidget(_heading("AUDIO HEALTH"))
        self.title = _label("", font=hud.mono_font(13, 700))
        box.addWidget(self.title)
        # the reason and the fix
        self.tip = hud.Panel(None, edge=hud.WARN, fill=hud.DEEP)
        tip = QVBoxLayout(self.tip)
        tip.setContentsMargins(12, 10, 12, 10)
        tip.setSpacing(8)
        self.why = _label("", font=hud.text_font(12.5), color=hud.TEXT, wrap=True)
        tip.addWidget(self.why)
        row = QHBoxLayout()
        self.do_offer = hud.HudButton("", "warn", height=30)
        self.do_offer.clicked.connect(lambda _c=False: self._take_offer())
        row.addWidget(self.do_offer, 1)
        later = hud.HudButton("Not now", height=30)
        later.clicked.connect(lambda _c=False: self._later())
        row.addWidget(later)
        tip.addLayout(row)
        box.addWidget(self.tip)
        # the delay
        box.addWidget(_label("DELAY", font=hud.hud_font(10.5, 600, 18), color=hud.DIM))
        rate = int(window.engine.io.sample_rate or 48000)
        self.picker = hud.Segmented([(str(f), health.delay_text(f, rate)) for f in BUFFER_CHOICES], "512", height=28)
        self.picker.chosen.connect(lambda key: self._pick(int(key)))
        box.addWidget(self.picker)
        ends = QHBoxLayout()
        ends.addWidget(_label("◂ LOWER DELAY", font=hud.mono_font(10, 600), color=hud.DIM))
        ends.addStretch(1)
        ends.addWidget(_label("FEWER CRACKLES ▸", font=hud.mono_font(10, 600), color=hud.DIM))
        box.addLayout(ends)
        box.addWidget(
            _label(
                "Under 20 ms nobody notices. Raise it if you hear crackles; it changes at once and is kept.",
                font=hud.text_font(12),
                color=hud.TEXT2,
                wrap=True,
            )
        )
        # the crackles
        line = QHBoxLayout()
        line.addWidget(_label("CRACKLES · LAST 10 MIN", font=hud.hud_font(10.5, 600, 18), color=hud.DIM), 1)
        self.last = _label("", font=hud.mono_font(10.5, 600))
        line.addWidget(self.last)
        box.addLayout(line)
        self.strip = CrackleStrip(22)
        box.addWidget(self.strip)
        scale = QHBoxLayout()
        scale.addWidget(_label("10 MIN AGO", font=hud.mono_font(10, 600), color=hud.DIM))
        scale.addStretch(1)
        scale.addWidget(_label("NOW", font=hud.mono_font(10, 600), color=hud.DIM))
        box.addLayout(scale)
        # the engine's work
        load = QHBoxLayout()
        load.addWidget(_label("SLUICE'S AUDIO WORK", font=hud.hud_font(10.5, 600, 18), color=hud.DIM), 1)
        self.load = _label("", font=hud.mono_font(10.5, 600))
        load.addWidget(self.load)
        box.addLayout(load)
        # the devices
        box.addWidget(_label("DEVICES", font=hud.hud_font(10.5, 600, 18), color=hud.DIM))
        self.devices_box = QVBoxLayout()
        self.devices_box.setSpacing(4)
        box.addLayout(self.devices_box)
        self.devices_note = _label("", font=hud.text_font(12), color=hud.TEXT2, wrap=True)
        box.addWidget(self.devices_note)
        copy = hud.HudButton("Copy details for a bug report", height=28)
        copy.clicked.connect(lambda _c=False: self._copy())
        box.addWidget(copy)
        self.raw = _label("", font=hud.mono_font(10, 500), color=hud.DIM)
        box.addWidget(self.raw, 0, Qt.AlignmentFlag.AlignHCenter)
        self._device_sig = None
        self.resize(480, 720)

    # ---------------------------------------------------------------- showing
    def refresh(self) -> None:
        engine = self.window_.engine
        io = engine.io
        now = time.monotonic()
        frames, rate = int(io.blocksize), int(io.sample_rate or 48000)
        state = engine.health_state()
        color = state_color(state)
        self.panel.bar = color
        self.panel.update()
        self.title.setText(("●  " if state == "ok" else "▲  " if state == "crackle" else "■  ") + health.TITLES[state])
        _recolor(self.title, color)
        offer = engine.delay_offer()
        self.offer = offer
        if offer is not None and not self.not_now:
            if offer > frames:
                self.why.setText(
                    "Sound is breaking up because the audio system runs out of time. A little more delay gives it room."
                )
                self.do_offer.setText(f"Raise delay to {health.delay_text(offer, rate)}")
                self.tip.edge = color
            else:
                self.why.setText(
                    "No crackles for half an hour. You can bring the delay back down; Sluice raises it again only if you ask."
                )
                self.do_offer.setText(f"Lower delay to {health.delay_text(offer, rate)}")
                self.tip.edge = hud.LIVE
            self.do_offer.tone = "warn" if offer > frames else "live"
            self.tip.update()
            self.tip.show()
        else:
            self.tip.hide()
        if str(frames) in self.picker.buttons:
            self.picker.set_current(str(frames))
        ago = engine.crackles.last_ago(now)
        if ago is None:
            self.last.setText("none this session")
            _recolor(self.last, hud.LIVE_TEXT)
        else:
            self.last.setText("last one " + _ago(ago))
            _recolor(self.last, hud.TEXT if ago > 600 else color if state != "ok" else hud.TEXT2)
        self.strip.set_bars(engine.crackles.bars(now))
        average = getattr(engine, "_load", (0.0, 0.0))[0]
        word = "light" if average < 0.3 else "busy" if average < 0.7 else "heavy"
        self.load.setText(f"{average * 100:.0f}% of each block · {word}")
        _recolor(self.load, hud.LIVE_TEXT if average < 0.3 else hud.WARN if average < 0.7 else hud.MUTE_TEXT)
        self._show_devices(engine, rate)
        total, ours = engine.dropout_counts()
        self.raw.setText(f"{rate} Hz · quantum {frames} · xruns {total} ({ours} Sluice's)")

    def _show_devices(self, engine, rate: int) -> None:
        rows = device_rates(engine)
        sig = (tuple(rows), rate)
        if sig == self._device_sig:
            return
        self._device_sig = sig
        while self.devices_box.count():
            item = self.devices_box.takeAt(0)
            if item.layout():
                while item.layout().count():
                    child = item.layout().takeAt(0)
                    if child.widget():
                        child.widget().hide()
                        child.widget().deleteLater()
            elif item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        odd = []
        if not rows:
            self.devices_box.addWidget(_label("No devices in use yet.", font=hud.text_font(12), color=hud.DIM))
        for name, role, device_rate in rows:
            row = QHBoxLayout()
            row.addWidget(_label(f"{name} ({role})", font=hud.text_font(12.5), color=hud.TEXT, shrink=True), 1)
            if device_rate:
                same = device_rate == rate
                row.addWidget(
                    _label(health.rate_text(device_rate), font=hud.mono_font(11, 600), color=hud.TEXT if same else hud.WARN)
                )
                row.addWidget(_label("✓" if same else "▲", font=hud.mono_font(11.5, 700), color=hud.LIVE if same else hud.WARN))
                if not same:
                    odd.append(name)
            else:
                row.addWidget(_label("rate not reported", font=hud.mono_font(10.5, 500), color=hud.DIM))
            self.devices_box.addLayout(row)
        if odd:
            self.devices_note.setText(
                f"{' and '.join(odd)} {'runs' if len(odd) == 1 else 'run'} at a different rate from Sluice "
                f"({health.rate_text(rate)}), so the sound is converted. That costs a little work and can add crackles."
            )
            self.devices_note.show()
        else:
            self.devices_note.hide()

    # ---------------------------------------------------------------- doing
    def _take_offer(self) -> None:
        if self.offer is not None:
            self.window_.apply_delay(self.offer)
        self.refresh()

    def _later(self) -> None:
        self.not_now = True
        self.tip.hide()

    def _pick(self, frames: int) -> None:
        if frames != int(self.window_.engine.io.blocksize):
            self.window_.apply_delay(frames)
        self.refresh()

    def _copy(self) -> None:
        text = health_report(self.window_.engine)
        QGuiApplication.clipboard().setText(text)
        self.window_.say("Copied the audio health details.")


def _ago(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.0f} s ago"
    if seconds < 3600:
        return f"{seconds / 60:.0f} min ago"
    return f"{seconds / 3600:.1f} h ago"


def device_rates(engine) -> list:
    """[(short name, role, rate)] for the devices Sluice uses: the microphones on channels and where Listen plays."""
    from .ui_base import short_device_name

    out = []
    if getattr(engine.io, "demo", False) or engine.system.__class__.__name__ == "MockSystem":
        known = {}
    else:
        known = health.device_rates(time.monotonic())

    def rate_of(device) -> int:
        return int(getattr(device, "rate", 0) or 0) or int(known.get(device.name, 0) or 0)

    sources = {d.name: d for d in getattr(engine, "sources", []) or []}
    for channel in engine.mixer.channels:
        for name in channel.devices:
            device = sources.get(engine.resolve_source(name) or name) if hasattr(engine, "resolve_source") else sources.get(name)
            if device is not None and not device.monitor:
                out.append((short_device_name(device.description), "mic", rate_of(device)))
    listen = engine.mixer.mix(MONITOR)
    if listen is not None:
        sink_name = engine.resolve_mix_sink(listen) if hasattr(engine, "resolve_mix_sink") else None
        sink = next((d for d in getattr(engine, "sinks", []) or [] if d.name == sink_name), None)
        if sink is not None:
            out.append((short_device_name(sink.description), "headphones", rate_of(sink)))
    seen, unique = set(), []
    for row in out:
        if row[:2] not in seen:
            seen.add(row[:2])
            unique.append(row)
    return unique


def health_report(engine) -> str:
    """The details as plain text, for a bug report."""
    io = engine.io
    now = time.monotonic()
    frames, rate = int(io.blocksize), int(io.sample_rate or 48000)
    total, ours = engine.dropout_counts()
    ago = engine.crackles.last_ago(now)
    lines = [
        f"Audio health: {health.TITLES[engine.health_state()].lower()}",
        f"Delay: {health.delay_text(frames, rate)} ({frames} frames at {rate} Hz)",
        f"Crackles: {total} counted ({ours} while Sluice ran late); in the last minute {engine.crackles.within(60, now)}; "
        + ("none yet" if ago is None else f"last one {_ago(ago)}"),
        f"Sluice's audio work: {getattr(engine, '_load', (0.0, 0.0))[0] * 100:.0f}% of each block",
    ]
    for name, role, device_rate in device_rates(engine):
        lines.append(f"{name} ({role}): {health.rate_text(device_rate) if device_rate else 'rate not reported'}")
    return "\n".join(lines)
