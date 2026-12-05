# SPDX-License-Identifier: GPL-3.0-or-later
"""The On Air panel (0.14.0's tray popover), for while you stream with the main window closed: the microphone's ring and mute,
what OBS hears (each channel's Broadcast level as a segmented slider that also shows the sound now), Hear my stream, Mute
Broadcast and Open console.

0.15.0: a click on the tray icon opens it or the main window (Settings › General; beta.8: a middle-click opens the other, and the top bar has an On Air button). It can be
dragged and opens where it was left (per screen), it can be pinned so a click elsewhere leaves it open, it has a "Back to the
tray" button, and its outline is your accent colour. It no longer closes itself the moment it opens: on KDE Wayland it lost the
focus as it appeared and hid at once, so the tray click seemed to do nothing (a 0.14.0-beta.5 report). If it still cannot stay
open, the click opens the main window instead."""

from __future__ import annotations

import time
from functools import partial

from typing import Optional

from PySide6.QtCore import QEvent, QPoint, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QFontMetrics, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from . import ui_hud as hud
from .model import MAX_DB, MIN_DB, STREAM
from .ui_console import MicRing, _label, _recolor


class HudSlider(QWidget):
    """A segmented level slider: dim segments up to where it is set, lit ones for the sound now, a white cap at the setting."""

    changed = Signal(float)

    def __init__(self, name: str, color: Optional[str] = None) -> None:
        super().__init__()
        self.name, self.color = name, color or hud.CAST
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


SELF_CLOSE_CHECK_MS = 600  # closed by itself within this long of opening: it cannot stay open on this desktop
FOCUS_GRACE = 0.5  # seconds after opening in which losing the focus does not close it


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
        self.shown_at = 0.0
        self.was_active = False  # 0.15.0: it closes on a click elsewhere only after it really had the focus
        self.failed = False  # 0.15.0: it closed by itself as it opened: the tray opens the main window instead
        self.patience = 0.0  # 0.15.0-beta.10: seconds after opening in which losing the focus does not close it (the menu)
        self._drag_from = None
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
        self.health = _label("", font=hud.mono_font(10.5, 500), color=hud.DIM)
        top.addWidget(self.health)
        self.pin = hud.HudButton("Pin", "accent", checkable=True, height=26)
        self.pin.setToolTip("Pinned: stays open when you click elsewhere. Drag the panel to move it")
        self.pin.setAccessibleName("Keep the On Air panel open")
        self.pin.setChecked(bool(getattr(self.engine.mixer, "panel_pinned", False)))
        self.pin.clicked.connect(lambda _c=False: self._set_pinned(self.pin.isChecked()))
        top.addWidget(self.pin)
        back = hud.HudButton("\u00d7", height=26)
        back.setFixedWidth(30)
        back.setToolTip("Back to the tray (Escape)")
        back.setAccessibleName("Back to the tray")
        back.clicked.connect(lambda _c=False: self.hide())
        top.addWidget(back)
        self.back = back
        outer.addLayout(top)
        mic = QHBoxLayout()
        mic.setSpacing(14)
        self.ring = MicRing(118)
        self.ring.clicked.connect(lambda _c=False: (self.window_.toggle_mic_mute(), self.sync()))
        mic.addWidget(self.ring)
        words = QVBoxLayout()
        words.addStretch(1)
        self.mic_title = _label("", font=hud.hud_font(22, 700, 10))
        self.mic_title.setMinimumWidth(QFontMetrics(hud.hud_font(22, 700, 10)).horizontalAdvance("LIVE ON STREAM") + 6)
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
        self.hear = hud.HudButton("Hear my stream", "cast", checkable=True, height=38)
        self.hear.setToolTip("Hear my stream: play the Broadcast mix in your headphones, as your audience hears it (Ctrl+H)")
        self.hear.clicked.connect(lambda _c=False: (self.window_.toggle_hear_broadcast(), self.sync()))
        self.mute = hud.HudButton("Mute stream", "cast", checkable=True, height=38)
        self.mute.setToolTip("Mute stream: nothing from Sluice goes out to OBS (Ctrl+Shift+B)")
        self.mute.clicked.connect(lambda _c=False: (self.window_.toggle_mix_mute(STREAM), self.sync()))
        buttons.addWidget(self.hear)
        buttons.addWidget(self.mute)
        outer.addLayout(buttons)
        # 0.15.0-beta.10: the update, as on the main window's pill (hidden when there is none)
        self.update_button = hud.HudButton("", height=36)
        self.update_button.clicked.connect(self._update_clicked)
        self.update_button.hide()
        outer.addWidget(self.update_button)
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
            name = _label(hud.caps(channel.label), font=hud.hud_font(11, 600, 12), shrink=True)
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

    def sync_update(self) -> None:
        window = self.window_
        state = getattr(window, "_pill_state", "")
        self.update_button.setVisible(bool(state))
        if state:
            text, tip = window.pill_words()
            self.update_button.setText(text)
            self.update_button.setToolTip(tip)
            self.update_button.setEnabled(state != "downloading")

    def _update_clicked(self) -> None:
        if getattr(self.window_, "_pill_state", "") == "ready":
            self.hide()
        self.window_._pill_clicked()

    def _open_console(self) -> None:
        self.hide()
        self.window_.open_from_tray()

    def sync(self) -> None:
        engine = self.engine
        self.sync_update()
        muted = engine.mic_muted
        self.ring.muted = muted
        self.ring.update()
        # 0.15.0-beta.8: the same words and colours as the main window's mic panel
        from types import SimpleNamespace

        from .ui_console import mic_headline

        mic_channel = next((c for c in engine.mixer.channels if c.id == "mic"), None)
        title, color = mic_headline(engine, SimpleNamespace(channel=mic_channel))
        self.mic_title.setText(title)
        _recolor(self.mic_title, color)
        self.mic_sub.setText("Nobody hears you · Ctrl+M" if muted else "Tap the ring or Ctrl+M to mute")
        cast = engine.mixer.mix(STREAM)
        off = bool(cast.mute)
        self.air.setText("■ STREAM MUTED · NOTHING GOES OUT" if off else "■ ON AIR")
        _recolor(
            self.air,
            hud.MUTE_TEXT if off else hud.CAST_TEXT,
            f" background: {'#2a1214' if off else '#1a120a'}; border: 1px solid {hud.MUTE if off else '#5a3a1a'}; padding: 2px 10px;",
        )
        self.hear.setChecked(engine.hear_broadcast)
        self.hear.setText("Hearing my stream" if engine.hear_broadcast else "Hear my stream")
        self.mute.setChecked(off)
        self.mute.setText("Unmute stream" if off else "Mute stream")
        self.mute.tone = "danger" if off else "cast"  # (red only while the stream is muted, as in the main window)
        self.mute.update()
        for channel in engine.mixer.channels:
            slider = self.sliders.get(channel.id)
            if slider is None:
                continue
            slider.muted = off or bool(channel.mutes.get(STREAM))
            slider.linked = bool(getattr(channel, "linked", False))
            slider.set_db(channel.levels.get(STREAM, 0.0))
            self.links[channel.id].setVisible(slider.linked)
            self.values[channel.id].setText("MUTED" if slider.muted else hud.level_line(slider.db))
        # 0.15.0-beta.6: the Audio health words (and the first warning's short words), as in the main window
        from . import health

        state = engine.health_state() if hasattr(engine, "health_state") else "ok"
        words = health.TITLES[state] + f" · {engine.crackles.total} CRACKLES" if hasattr(engine, "crackles") else ""
        warnings = list(getattr(engine, "raw_mic", {}) or {})
        if warnings and hasattr(engine, "warning_brief"):
            words = "▲ " + hud.caps(engine.warning_brief(warnings[0])[0])
        self.health.setText(words)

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

    def _set_pinned(self, on: bool) -> None:
        self.engine.mixer.panel_pinned = bool(on)
        self.pin.setText("Pinned" if on else "Pin")

    def _screen_key(self, screen) -> str:
        return screen.name() if screen is not None else ""

    def saved_place(self, screen) -> Optional[tuple]:
        """Where it was left on this screen, if it still fits there."""
        places = getattr(self.engine.mixer, "panel_places", {}) or {}
        spot = places.get(self._screen_key(screen))
        if not (isinstance(spot, (list, tuple)) and len(spot) == 2) or screen is None:
            return None
        area = screen.availableGeometry()
        x = max(area.left(), min(area.right() - self.width(), int(spot[0])))
        y = max(area.top(), min(area.bottom() - self.height(), int(spot[1])))
        return x, y

    def remember_place(self) -> None:
        if self._wayland and not self._layered:
            return  # an ordinary Wayland window is never told where the desktop put it: nothing true to remember
        screen = self.screen() or QGuiApplication.primaryScreen()
        places = dict(getattr(self.engine.mixer, "panel_places", {}) or {})
        places[self._screen_key(screen)] = [self.x(), self.y()]
        self.engine.mixer.panel_places = places

    def show_near(self, anchor: QPoint = None) -> None:
        if len(self.sliders) != min(8, len(self.engine.mixer.channels)):
            self.rebuild()
        self.sync()
        self._set_pinned(bool(getattr(self.engine.mixer, "panel_pinned", False)))
        self.pin.setChecked(bool(getattr(self.engine.mixer, "panel_pinned", False)))
        self.adjustSize()
        screen0 = QGuiApplication.screenAt(anchor) if anchor is not None else None
        saved = self.saved_place(screen0 or QGuiApplication.primaryScreen())
        if saved is not None:
            screen = screen0 or QGuiApplication.primaryScreen()
            x, y = saved
            self._show_at(x, y, screen)
            return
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
        self._show_at(x, y, screen)

    def _place(self, x: int, y: int, screen) -> None:
        self.move(x, y)
        if self._wayland and self._layer_shell(screen):
            from . import desktop_place

            origin = (screen.geometry().x(), screen.geometry().y()) if screen is not None else (0, 0)
            desktop_place.layer_shell().place(self.windowHandle(), x, y, origin, screen)  # (place() takes the origin off)

    def _show_at(self, x: int, y: int, screen) -> None:
        self._place(x, y, screen)
        self.was_active = False
        self.shown_at = time.monotonic()
        self.show()
        if self._wayland:
            self.raise_()
            self.activateWindow()
        self.timer.start(max(20, round(hud.frame_seconds() * 1000)))  # Smoothness (0.14.0-beta.3: it was 70 ms)
        QTimer.singleShot(SELF_CLOSE_CHECK_MS, self._check_still_open)

    def _check_still_open(self) -> None:
        """It closed by itself as it opened (the desktop took the focus away at once): open the main window instead, now and
        for the next clicks, so the tray icon always opens something."""
        if self.isVisible():
            # 0.15.0-beta.10: shown as far as Qt knows, but the desktop never put it on screen (a report: the tray's menu
            # opened nothing): open the window instead
            handle = self.windowHandle()
            real = QGuiApplication.platformName() not in ("offscreen", "minimal")  # (those never put a window on screen)
            window = self.window_
            away = not window.isVisible() or window.isMinimized()  # (with the window open there is nothing to fall back to)
            if real and away and handle is not None and not handle.isExposed():
                self.window_.note_on_air("did not appear on screen: the window opens instead")
                self._closed_on_purpose = True
                super().hide()
                self.window_.bring_to_front()
            else:
                self.window_.note_on_air("open")
            return
        if self.hidden_at < self.shown_at or self.hidden_at - self.shown_at > SELF_CLOSE_CHECK_MS / 1000:
            return
        if getattr(self, "_closed_on_purpose", False):
            return
        self.failed = True
        self.window_.note_on_air("closed by itself as it opened: the window opens instead (and for the next clicks)")
        self.window_.bring_to_front()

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
        if not self._wayland or event.type() != QEvent.Type.ActivationChange or not self.isVisible():
            return
        if self.isActiveWindow():
            self.was_active = True
            return
        # clicked elsewhere (a popup would close itself): only once it really had the focus, not in the first moment (KDE
        # takes the focus back as it shows a layer-shell window), and never while pinned
        grace = max(FOCUS_GRACE, self.patience)
        if self.was_active and not self.pin.isChecked() and time.monotonic() - self.shown_at > grace:
            self.window_.note_on_air("closed (clicked elsewhere)")
            self._closed_on_purpose = True
            self.hide()

    def hide(self) -> None:  # noqa: D401  (the tray's own closes count as on purpose)
        self._closed_on_purpose = True
        super().hide()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.window_.note_on_air("closed (Escape)")
            self.hide()
            return
        super().keyPressEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_from = event.globalPosition().toPoint() - self.pos()
            handle = self.windowHandle()
            if handle is not None and not self._layered and hasattr(handle, "startSystemMove") and handle.startSystemMove():
                self._drag_from = None  # the desktop moves it (Wayland lets only the desktop move a window)
                self._system_moving = True
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_from is not None and event.buttons() & Qt.MouseButton.LeftButton:
            point = event.globalPosition().toPoint() - self._drag_from
            self._place(point.x(), point.y(), self.screen())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._drag_from is not None or getattr(self, "_system_moving", False):
            self._drag_from = None
            self._system_moving = False
            QTimer.singleShot(200, self.remember_place)  # (a move the desktop made is reported a moment later)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def moveEvent(self, event) -> None:  # noqa: N802
        super().moveEvent(event)
        if self.isVisible() and getattr(self, "_system_moving", False):
            self.remember_place()

    def showEvent(self, event) -> None:  # noqa: N802
        self._closed_on_purpose = False
        super().showEvent(event)

    def hideEvent(self, event) -> None:  # noqa: N802
        self.hidden_at = time.monotonic()
        self.timer.stop()  # no meter updates while closed
        super().hideEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        # 0.15.0: a floating window's outline is the accent colour, all the way round (as the desktop widgets')
        hud.paint_panel(p, QRectF(self.rect()), cut=18, edge=hud.accent(), bar=hud.CAST, bar_width=56)
        p.end()
