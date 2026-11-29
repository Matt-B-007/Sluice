# SPDX-License-Identifier: GPL-3.0-or-later
"""0.14.0: the tray popover, for while you stream with the main window closed. A click on the tray icon opens it: the microphone's
ring and mute, what OBS hears (each channel's Broadcast level as a segmented slider that also shows the sound now), Hear Broadcast,
Mute Broadcast and Open the console. A double-click opens the main window as before."""

from __future__ import annotations

import time
from functools import partial

from PySide6.QtCore import QEvent, QPoint, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from . import ui_hud as hud
from .model import MAX_DB, MIN_DB, STREAM
from .ui_console import MicRing, _label, _recolor


class HudSlider(QWidget):
    """A segmented level slider: dim segments up to where it is set, lit ones for the sound now, a white cap at the setting."""

    changed = Signal(float)

    def __init__(self, name: str, color: str = hud.CAST) -> None:
        super().__init__()
        self.name, self.color = name, color
        self.db = 0.0
        self.live = 0.0
        self.muted = False
        self.setFixedHeight(26)
        self.setMinimumWidth(150)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.SizeHorCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName(f"{name} in Broadcast")
        self.linked = False
        self._describe()

    def _describe(self) -> None:
        level = "off" if self.db <= MIN_DB + 0.05 else f"{self.db:+.1f} dB".replace("-", "\u2212")
        self.setAccessibleDescription(level)
        tip = f"{self.name} in Broadcast: {level}. Drag, or select it and use the arrow keys or the mouse wheel."
        if self.linked:  # 0.14.0-beta.2: say so (beta.1 moved Listen too without a word)
            tip += f" Linked: {self.name}'s Listen level moves with it."
        self.setToolTip(tip)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(200, 26)

    def set_db(self, db: float) -> None:
        db = max(MIN_DB, min(MAX_DB, db))
        if db != self.db:
            self.db = db
            self.update()
        self._describe()

    def push(self, peak: float) -> None:
        pos = 0.0 if self.muted else hud.peak_to_pos(peak)
        self.live = pos if pos > self.live else max(pos, self.live - 0.05)
        shown = int(self.live * 40)
        if shown != getattr(self, "_shown", -1):  # 0.14.0-beta.2: repaints only when a segment changes
            self._shown = shown
            self.update()

    def _emit_at(self, x: float) -> None:
        db = round(hud.pos_to_db(x / max(1, self.width())), 1)
        self.set_db(db)
        self.changed.emit(self.db)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._emit_at(event.position().x())

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._emit_at(event.position().x())

    def wheelEvent(self, event) -> None:  # noqa: N802
        if not self.hasFocus():
            event.ignore()
            return
        self.set_db(self.db + event.angleDelta().y() / 120.0)
        self.changed.emit(self.db)
        event.accept()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        step = 0.1 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1.0
        moves = {Qt.Key.Key_Right: step, Qt.Key.Key_Up: step, Qt.Key.Key_Left: -step, Qt.Key.Key_Down: -step}
        if event.key() in moves:
            self.set_db(self.db + moves[event.key()])
            self.changed.emit(self.db)
        elif event.key() == Qt.Key.Key_Home:
            self.set_db(0.0)
            self.changed.emit(self.db)
        else:
            super().keyPressEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        count, gap = 24, 2
        w = (self.width() - gap * (count - 1)) / count
        set_pos = hud.db_to_pos(self.db)
        for i in range(count):
            pos = (i + 0.5) / count
            lit = not self.muted and pos <= self.live
            color = (hud.MUTE if pos > hud.db_to_pos(0) else self.color) if lit else ("#3a2a18" if pos <= set_pos else "#151b24")
            r = QRectF(i * (w + gap), 9, w, 8)
            if lit and not hud.reduce():
                p.fillRect(r.adjusted(-1, -1, 1, 1), hud.qcolor(color, 0.3))
            p.fillRect(r, QColor(color))
        x = set_pos * self.width()
        if not hud.reduce():
            p.fillRect(QRectF(x - 4, 2, 8, 22), hud.qcolor(hud.TEXT, 0.25))
        p.fillRect(QRectF(x - 2, 3, 4, 20), QColor(hud.TEXT))
        if self.hasFocus():
            p.setPen(QPen(QColor(hud.TEXT), 1, Qt.PenStyle.DotLine))
            p.drawRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5))
        p.end()


class _LinkMark(QWidget):
    """A small link mark beside a linked channel's slider."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedSize(14, 14)
        policy = self.sizePolicy()
        policy.setRetainSizeWhenHidden(True)  # (the sliders line up whether a channel is linked or not)
        self.setSizePolicy(policy)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        hud.paint_icon("link")(p, QRectF(self.rect()), QColor(hud.TEXT2))
        p.end()


class TrayPopover(QWidget):
    """The popover itself: a frameless window that closes when you click elsewhere."""

    def __init__(self, window) -> None:
        from .ui_tray import is_wayland

        # 0.14.0-beta.4: on Wayland a popup must grab the pointer, which needs a parent window that has had input; with the main
        # window hidden in the tray there is none ("Failed to create grabbing popup", 4 times in a 0.14.0-beta.3 report, and the
        # popover did not work). There it is a frameless tool window that closes when it loses focus or on Escape.
        self._wayland = is_wayland()
        kind = Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint if self._wayland else Qt.WindowType.Popup
        super().__init__(window, kind | Qt.WindowType.FramelessWindowHint)  # (owned by the window: gone with it)
        self.window_ = window
        self.engine = window.engine
        self.hidden_at = 0.0  # 0.14.0-beta.5: when it last closed (the tray tells a click that closed it from one that opens it)
        self._layered = False  # KDE on Wayland: placed with layer-shell, as the desktop widgets are
        # 0.14.0-beta.5: the window's keyboard shortcuts work here too ("Tap the ring or Ctrl+M to mute" said so, but Ctrl+M only
        # worked in the main window); what they change shows at once
        self.addActions([a for a in window.actions() if not a.shortcut().isEmpty()])
        for name in ("mic_action", "hear_action"):
            action = getattr(window, name, None)
            if action is not None:
                action.triggered.connect(lambda _c=False: self.sync() if self.isVisible() else None)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(420)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)
        outer.setSpacing(12)
        top = QHBoxLayout()
        self.air = _label("", font=hud.hud_font(10, 700, 18))
        top.addWidget(self.air)
        top.addStretch(1)
        self.health = _label("", font=hud.mono_font(9.5, 500), color=hud.DIM)
        top.addWidget(self.health)
        outer.addLayout(top)
        mic = QHBoxLayout()
        mic.setSpacing(14)
        self.ring = MicRing(118)
        self.ring.clicked.connect(lambda _c=False: (self.window_.toggle_mic_mute(), self.sync()))
        mic.addWidget(self.ring)
        words = QVBoxLayout()
        words.addStretch(1)
        self.mic_title = _label("", font=hud.hud_font(22, 700, 10))
        self.mic_sub = _label("", color=hud.DIM)
        words.addWidget(self.mic_title)
        words.addWidget(self.mic_sub)
        words.addStretch(1)
        mic.addLayout(words, 1)
        outer.addLayout(mic)
        outer.addWidget(_label("// BROADCAST · WHAT OBS HEARS", font=hud.hud_font(10, 600, 22), color=hud.CAST_TEXT))
        self.rows_box = QVBoxLayout()
        self.rows_box.setSpacing(6)
        outer.addLayout(self.rows_box)
        self.sliders: dict = {}
        self.values: dict = {}
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.hear = hud.HudButton("Hear broadcast", "cast", checkable=True, height=38)
        self.hear.setToolTip("Play the Broadcast mix on your output (Ctrl+H)")
        self.hear.clicked.connect(lambda _c=False: (self.window_.toggle_hear_broadcast(), self.sync()))
        self.mute = hud.HudButton("Mute broadcast", "danger", checkable=True, height=38)
        self.mute.setToolTip("Mute everything OBS hears from Sluice (Ctrl+Shift+B)")
        self.mute.clicked.connect(lambda _c=False: (self.window_.toggle_mix_mute(STREAM), self.sync()))
        buttons.addWidget(self.hear)
        buttons.addWidget(self.mute)
        outer.addLayout(buttons)
        open_button = hud.HudButton("Open console", height=36)
        open_button.setToolTip("Show Sluice's main window")
        open_button.clicked.connect(self._open_console)
        outer.addWidget(open_button)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.rebuild()

    def rebuild(self) -> None:
        while self.rows_box.count():
            item = self.rows_box.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
            elif item.layout() is not None:
                while item.layout().count():
                    sub = item.layout().takeAt(0)
                    if sub.widget():
                        sub.widget().hide()
                        sub.widget().deleteLater()
        self.sliders, self.values, self.links = {}, {}, {}
        for channel in self.engine.mixer.channels[:8]:
            row = QHBoxLayout()
            row.setSpacing(10)
            name = _label(channel.label.upper(), font=hud.hud_font(11, 600, 12), shrink=True)
            name.setFixedWidth(72)
            row.addWidget(name)
            link = _LinkMark()
            link.setToolTip(f"{channel.label} is linked: its Listen level moves with this one")
            row.addWidget(link)
            self.links[channel.id] = link
            slider = HudSlider(channel.label)
            slider.changed.connect(partial(self._level, channel.id))
            row.addWidget(slider, 1)
            value = _label("", font=hud.mono_font(10, 600), color=hud.CAST_TEXT)
            value.setFixedWidth(104)
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            row.addWidget(value)
            self.rows_box.addLayout(row)
            self.sliders[channel.id] = slider
            self.values[channel.id] = value
        self.sync()

    def _level(self, channel_id: str, db: float) -> None:
        self.engine.set_level(channel_id, STREAM, db)
        self.window_.sync_from_model()
        self.values[channel_id].setText(hud.level_line(db))

    def _open_console(self) -> None:
        self.hide()
        self.window_.bring_to_front()

    def sync(self) -> None:
        engine = self.engine
        muted = engine.mic_muted
        self.ring.muted = muted
        self.ring.update()
        self.mic_title.setText("MUTED" if muted else "MIC LIVE")
        _recolor(self.mic_title, hud.MUTE_TEXT if muted else hud.TEXT)
        self.mic_sub.setText("Nobody hears you · Ctrl+M" if muted else "Tap the ring or Ctrl+M to mute")
        cast = engine.mixer.mix(STREAM)
        off = bool(cast.mute)
        self.air.setText("■ BROADCAST MUTED" if off else "■ ON AIR")
        _recolor(
            self.air,
            hud.MUTE_TEXT if off else hud.CAST_TEXT,
            f" background: {'#2a1214' if off else '#1a120a'}; border: 1px solid {hud.MUTE if off else '#5a3a1a'}; padding: 2px 10px;",
        )
        self.hear.setChecked(engine.hear_broadcast)
        self.hear.setText("Monitoring" if engine.hear_broadcast else "Hear broadcast")
        self.mute.setChecked(off)
        self.mute.setText("Unmute broadcast" if off else "Mute broadcast")
        for channel in engine.mixer.channels:
            slider = self.sliders.get(channel.id)
            if slider is None:
                continue
            slider.muted = off or bool(channel.mutes.get(STREAM))
            slider.linked = bool(getattr(channel, "linked", False))
            slider.set_db(channel.levels.get(STREAM, 0.0))
            self.links[channel.id].setVisible(slider.linked)
            self.values[channel.id].setText("MUTED" if slider.muted else hud.level_line(slider.db))
        dropouts = getattr(self.window_, "perf_label", None)
        self.health.setText((dropouts.text() if dropouts is not None else "").upper())

    def _tick(self) -> None:
        if not self.isVisible():
            self.timer.stop()
            return
        levels = self.engine.sample_levels(reader="popover")
        mic = 0.0
        for channel in self.engine.mixer.channels:
            slider = self.sliders.get(channel.id)
            if slider is not None:
                slider.push(levels.get(f"ch:{channel.id}:{STREAM}", 0.0))
            if channel.devices:
                mic = max(mic, max([levels.get(f"ch:{channel.id}:{m.id}", 0.0) for m in self.engine.mixer.mixes] + [0.0]))
        self.ring.push(0.0 if self.engine.mic_muted else hud.peak_to_pos(mic))

    def show_near(self, anchor: QPoint = None) -> None:
        if len(self.sliders) != min(8, len(self.engine.mixer.channels)):
            self.rebuild()
        self.sync()
        self.adjustSize()
        if anchor is None and self._wayland:
            # 0.14.0-beta.5: Wayland tells neither where the tray icon is nor where the pointer is outside Sluice's windows, so
            # the popover goes in the bottom-right corner, above the panel, where the tray is on most desktops
            screen = QGuiApplication.primaryScreen()
            area = screen.availableGeometry() if screen is not None else None
            point = QPoint(area.right() - self.width() // 2 - 8, area.bottom()) if area is not None else QCursor.pos()
        else:
            point = anchor or QCursor.pos()
            screen = QGuiApplication.screenAt(point) or QGuiApplication.primaryScreen()
            area = screen.availableGeometry() if screen is not None else None
        x, y = point.x() - self.width() // 2, point.y() - self.height() - 8
        if area is not None:
            x = max(area.left() + 8, min(area.right() - self.width() - 8, x))
            if y < area.top() + 8:
                y = point.y() + 16
            y = max(area.top() + 8, min(area.bottom() - self.height() - 8, y))
        self.move(x, y)
        if self._wayland and self._layer_shell(screen):
            from . import desktop_place

            origin = (screen.geometry().x(), screen.geometry().y()) if screen is not None else (0, 0)
            desktop_place.layer_shell().place(self.windowHandle(), x, y, origin, screen)
        self.show()
        if self._wayland:
            self.raise_()
            self.activateWindow()
        self.timer.start(max(20, round(hud.frame_seconds() * 1000)))  # Smoothness (0.14.0-beta.3: it was 70 ms)

    def _layer_shell(self, screen) -> bool:
        """KDE Plasma on Wayland: make the popover a layer-shell surface before it is first shown, so it can be placed (an
        ordinary window cannot place itself on Wayland, and KDE put it in the middle of the screen)."""
        if self._layered:
            return True
        from . import desktop_place

        shell = desktop_place.layer_shell()
        if not shell.available or self.isVisible():
            return False
        self.winId()
        handle = self.windowHandle()
        self._layered = handle is not None and shell.attach(
            handle, screen=screen, keyboard=desktop_place.KEYBOARD_ON_DEMAND, activate=True
        )
        return self._layered

    def changeEvent(self, event) -> None:  # noqa: N802
        super().changeEvent(event)
        if self._wayland and event.type() == QEvent.Type.ActivationChange and self.isVisible() and not self.isActiveWindow():
            self.hide()  # clicked elsewhere (a popup would close itself)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            return
        super().keyPressEvent(event)

    def hideEvent(self, event) -> None:  # noqa: N802
        self.hidden_at = time.monotonic()
        self.timer.stop()  # no meter updates while closed
        super().hideEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        hud.paint_panel(p, QRectF(self.rect()), cut=18, edge=hud.EDGE_HI, bar=hud.CAST, bar_width=56)
        p.end()
