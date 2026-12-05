# SPDX-License-Identifier: GPL-3.0-or-later
"""The system tray icon, its menu and the hidden-window watcher of the main window.

Part of the main window, split out of ``ui.py``: ``MainWindow`` inherits this class, so every method here is still a method of the window."""

from __future__ import annotations

import collections
import logging
import time
from functools import partial
from typing import Optional

from PySide6.QtCore import QEvent, QObject, QTimer, QUrl
from PySide6.QtGui import QDesktopServices

from . import ui_dialog
from . import doubled, ui_icons as icons
from .engine import REFRESH_SECONDS
from .model import config_path
from .ui_base import TALKING_HOLD, TALKING_LEVEL, TRAY_WATCH_MS

CLOSED_BY_THIS_CLICK = 0.4  # seconds: a tray click this soon after the popover closed is the click that closed it

HIDDEN_REFRESH_SECONDS = 4.0

log = logging.getLogger("sluice.ui")


SUSPEND_GRACE_MS = 250  # 0.11.7: the window must stay suspended this long before it counts as minimized
ACTIVE_WITHIN = 1.0  # ...and have been the active window this recently (a minimize is clicked on the window in use)


def is_wayland() -> bool:
    from PySide6.QtGui import QGuiApplication

    return (QGuiApplication.platformName() or "").startswith("wayland")


TRAY_HOLD = 0.4  # seconds: the House Standard's shortest time for a tray state


def _dark_panel() -> bool:
    """Whether the desktop is dark (so the panel the tray sits on probably is): picks the talking light's shade."""
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QGuiApplication

        return QGuiApplication.styleHints().colorScheme() != Qt.ColorScheme.Light
    except Exception:  # an older Qt: assume a dark panel, the usual one
        return True


class SuspendWatcher(QObject):
    """Wayland never tells an app it was minimized (xdg-shell has no such state), so with "keep running in the tray" Sluice stayed
    in the taskbar as a minimized window. KWin does mark a minimized window suspended, and Qt then stops calling it exposed: this
    watches the window for that and, when it lasts and the window was in use just before, hides it into the tray (0.11.7)."""

    def __init__(self, window) -> None:
        super().__init__(window)
        self.window = window
        self.seen = 0  # times a suspension counted as a minimize (for the bug report)
        self.last_active = 0.0
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(SUSPEND_GRACE_MS)
        self.timer.timeout.connect(self.check)

    def watch(self, handle) -> None:
        if handle is not None:
            handle.installEventFilter(self)

    def eventFilter(self, obj, event) -> bool:
        if event.type() == QEvent.Type.Expose and not obj.isExposed():
            self.timer.start()
        return False

    def note_active(self) -> None:
        self.last_active = time.monotonic()

    def check(self, now=None, exposed=None) -> bool:
        """Hide into the tray if the window is still unexposed, was in use a moment ago and the tray is there. Returns whether."""
        w = self.window
        handle = w.windowHandle()
        exposed = (handle.isExposed() if handle is not None else True) if exposed is None else exposed
        now = time.monotonic() if now is None else now
        if (
            exposed
            or not w.isVisible()
            or w._closed
            or not w.tray_active
            or not getattr(w.engine.mixer, "minimize_to_tray", False)  # 0.15.0-beta.3: only when the person chose the tray
            or now - self.last_active > ACTIVE_WITHIN + SUSPEND_GRACE_MS / 1000
        ):
            return False
        self.seen += 1
        log.info("the window was suspended right after being in use (minimized on Wayland): hiding it into the tray")
        w.hide()
        return True


class TrayMixin:
    # ------------------------------------------------------------------ system tray
    @property
    def tray_active(self) -> bool:
        """True while the tray icon is on screen: then closing or minimizing the window hides it into the tray."""
        return self._tray is not None and self._tray.isVisible()

    def _update_tray(self) -> None:
        """Show the tray icon whenever the desktop has a tray (0.15.0-beta.8: it was only while closing went to the tray, so with
        the window kept in the taskbar the On Air panel had no way in). Closing and minimizing still do what is chosen."""
        from PySide6.QtWidgets import QMenu, QSystemTrayIcon

        want = not self._closed and QSystemTrayIcon.isSystemTrayAvailable()
        if not want:
            if self._tray is not None:
                self._tray.hide()
            self._sync_tray_timer()
            return
        if self._tray is None:
            self._tray = QSystemTrayIcon(icons.tray_icon("idle"), self)
            self._tray_state = "idle"
            self._voice_until = 0.0
            menu = QMenu(self)
            self._tray_show = menu.addAction("Show Sluice", self.open_from_tray)
            # 0.15.0: also from the menu (where a click cannot open it)
            menu.addAction("On Air panel", lambda: self.toggle_on_air_panel(source="tray menu"))
            menu.addSeparator()
            self._tray_mic = menu.addAction("Mute my microphone", self.toggle_mic_mute)
            self._tray_mic.setCheckable(True)
            self._tray_mutes = {}
            for mix in self.engine.mixer.mixes:
                action = menu.addAction(f"Mute {mix.label}", partial(self.toggle_mix_mute, mix.id))
                action.setCheckable(True)
                self._tray_mutes[mix.id] = action
            self._tray_hear = menu.addAction("Hear my stream", self.toggle_hear_broadcast)
            self._tray_hear.setCheckable(True)
            menu.addSeparator()
            menu.addAction("Quit", self.quit_app)
            menu.aboutToShow.connect(self._refresh_tray_menu)
            self._tray.setContextMenu(menu)
            self._tray_menu = menu  # keep a reference: Qt does not own a tray icon's menu
            self._tray.activated.connect(self._on_tray_activated)
        self._refresh_tray_icon(force=True)
        self._tray.show()
        self._sync_tray_timer()

    def _window_state_changed(self) -> None:
        """The window was shown, hidden or minimized: tell the efficiency tracker, and start or stop the tray watcher."""
        showing = self.isVisible() and not self.isMinimized()
        self.tracker.set_state("open" if showing else ("tray" if self.tray_active else "background"))
        # nobody is looking: check the devices and links every 4 s instead of every 2 s (apps are still moved by their own, faster rule)
        self.engine.refresh_seconds = REFRESH_SECONDS if showing else HIDDEN_REFRESH_SECONDS
        self._sync_tray_timer()

    def _sync_tray_timer(self) -> None:
        """With the window hidden in the tray nothing reads the microphone level, so the tray icon would never light up. A light
        watcher (twice a second) does that, and only while it is needed: not with the window showing (the meter timer does it
        then), not with the microphone muted (the icon is fixed), and not with no tray icon."""
        meters = getattr(self, "meter_timer", None)
        want = (
            self.tray_active and not (meters is not None and meters.isActive()) and not self.engine.mic_muted and not self._closed
        )
        if want and not self.tray_timer.isActive():
            self.tray_timer.start(TRAY_WATCH_MS)
        elif not want and self.tray_timer.isActive():
            self.tray_timer.stop()

    def _tray_tick(self) -> None:
        self.engine.sample_levels(0.4)  # reads the microphone level (the peaks are shared with the meters and the widgets)
        self.tracker.meter_tick()
        self._refresh_tray_icon()

    def _tray_tooltip(self) -> str:
        """0.13.1: the tooltip says why the icon looks the way it does."""
        reasons = []
        if getattr(self.engine, "server_lost", False):
            reasons.append("the audio server is not answering")
        if self.engine.mic_muted:
            reasons.append("microphone muted")
        problem = self._tray_problem()
        if problem:
            reasons.append(problem)
        for key in list(getattr(self.engine, "raw_mic", {}))[:1]:
            reasons.append(doubled.brief(key, (getattr(self.engine, "raw_info", {}) or {}).get(key))[0])
        return "Sluice" + (": " + " \u00b7 ".join(reasons) if reasons else "")

    def _tray_problem(self) -> str:
        """Something broken, for the tray's red dot: the audio engine reporting a failure."""
        error = getattr(self.engine.io, "error", "") or ""
        return "the audio engine stopped" if error else ""

    def _tray_dot(self) -> Optional[str]:
        """0.13.1 (House Standard): a red dot for a problem, an amber one while a warning shows (red wins). 0.15.0-beta.10: a
        blue one while an update is available or ready (the other two win)."""
        if self._tray_problem():
            return "problem"
        if getattr(self.engine, "raw_mic", None):
            return "warning"
        if getattr(self, "_pill_state", ""):
            return "update"
        return None

    def _refresh_tray_icon(self, force: bool = False) -> None:
        """Muted: a red badge. Talking: lit up (the engine's microphone level, held for a moment so it does not flicker). Else plain."""
        if self._tray is None or not (force or self._tray.isVisible()):
            return
        now = time.monotonic()
        if getattr(self.engine, "server_lost", False):
            state = "disconnected"  # 0.13.1: the microphone cannot be read, so never "talking"
        elif self.engine.mic_muted:
            state = "muted"
        else:
            if self.engine.mic_level > TALKING_LEVEL:
                self._voice_until = now + TALKING_HOLD
            state = "talking" if now < self._voice_until else "idle"
        wanted = (state, self._tray_dot(), _dark_panel())
        shown = getattr(self, "_tray_shown", None)
        if shown is not None and wanted != shown and not force and now - getattr(self, "_tray_since", 0.0) < TRAY_HOLD:
            wanted = shown  # 0.13.1 (House Standard): every state stays at least 400 ms, so the icon never flickers
        if wanted != shown or force:
            self._tray_shown, self._tray_since = wanted, now
            self._tray_state = wanted[0]
            self._tray.setIcon(icons.tray_icon(*wanted))  # only when it changes: nothing is redrawn while the state is steady
        tip = self._tray_tooltip()
        if force or tip != getattr(self, "_tray_tip", None):  # 0.12.4: only when it changes. On KDE every call is a message to
            self._tray_tip = tip  # the panel, and this runs with the meters (60 a second)
            self._tray.setToolTip(tip)

    def _refresh_tray_menu(self) -> None:
        self._tray_show.setText("Hide Sluice" if self.isVisible() and not self.isMinimized() else "Show Sluice")
        self._tray_mic.setChecked(self.engine.mic_muted)
        for mix_id, action in self._tray_mutes.items():
            action.setChecked(self.engine.mixer.mix(mix_id).mute)
        self._tray_hear.setChecked(self.engine.hear_broadcast)

    def _on_tray_activated(self, reason) -> None:
        """0.15.0: a click opens what Settings › General says (the window by default since beta.3, or the On Air panel).
        0.15.0-beta.8: a middle-click opens the other (it was a double-click, which KDE's tray never sends); a double-click still
        does where a desktop sends one. If the panel cannot stay open on this desktop, the window opens instead."""
        from PySide6.QtWidgets import QSystemTrayIcon

        reasons = QSystemTrayIcon.ActivationReason
        if reason not in (reasons.Trigger, reasons.DoubleClick, reasons.MiddleClick):
            return
        panel_first = getattr(self.engine.mixer, "tray_click", "window") == "panel"
        want_panel = panel_first == (reason == reasons.Trigger)
        popover = getattr(self, "_popover", None)
        if want_panel and popover is not None and popover.failed:
            want_panel = False
        if want_panel:
            self.toggle_on_air_panel()
            return
        if popover is not None and popover.isVisible() and not popover.pin.isChecked():
            popover.hide()
        if self.isVisible() and not self.isMinimized() and self.isActiveWindow():
            if self.engine.mixer.close_action == "tray":
                self.hide()
            else:
                self.showMinimized()
        else:
            self.open_from_tray()

    def open_desktop_shortcuts(self) -> None:
        """0.15.0-beta.10: open the desktop's own shortcut settings (KDE: System Settings › Keyboard › Shortcuts)."""
        import shutil
        import subprocess

        for command in (["systemsettings", "kcm_keys"], ["kcmshell6", "kcm_keys"], ["gnome-control-center", "keyboard"]):
            if shutil.which(command[0]):
                try:
                    subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                    self.say("Opened your desktop's shortcut settings. Sluice's two actions are under Sluice.")
                    return
                except OSError:
                    continue
        self.say("Could not open the desktop's shortcut settings. Open them from your system settings.")

    def note_on_air(self, what: str) -> None:
        """0.15.0-beta.10: every opening and closing of the On Air panel, with why, in the log and (the last 30) in the
        report. A report said the tray's menu did not open it, and nothing had been written down."""
        if not hasattr(self, "on_air_history"):
            self.on_air_history = collections.deque(maxlen=30)
        self.on_air_history.append((time.time(), what))
        log.info("On Air panel: %s", what)

    def toggle_on_air_panel(self, anchor=None, source: str = "tray click") -> None:
        """Open or close the On Air panel: near the tray icon, or near ``anchor`` (a point on screen: the top bar's On Air
        button, 0.15.0-beta.8), or at the top right of the screen when there is neither. ``source`` says who asked (the
        tray's click or menu, the top bar's button, the window's menu, a shortcut)."""
        popover = getattr(self, "_popover", None)
        if popover is not None and popover.isVisible():
            self.note_on_air(f"closed (asked again: {source})")
            popover.hide()
            return
        if source == "tray click" and popover is not None and time.monotonic() - popover.hidden_at < CLOSED_BY_THIS_CLICK:
            # 0.14.0-beta.5: on Wayland the click on the tray icon took the focus first and that closed it: stay closed.
            # (0.15.0-beta.10: only for a click on the icon; the menu, the button and a shortcut always open it.)
            self.note_on_air("not opened (this click closed it)")
            return
        if popover is None:
            from .ui_popover import TrayPopover

            popover = self._popover = TrayPopover(self)
        where = "window hidden" if not self.isVisible() else "window minimized" if self.isMinimized() else "window open"
        self.note_on_air(f"opening ({source}; {where})")
        # asked from somewhere that takes the focus as it closes (the tray's menu) or gives none (a shortcut): losing the
        # focus does not close the panel in its first moments
        popover.patience = 1.5 if source in ("tray menu", "shortcut") else 0.0
        if anchor is None:
            geometry = self._tray.geometry() if self._tray is not None and self._tray.isVisible() else None
            anchor = geometry.center() if geometry is not None and geometry.isValid() and not geometry.isEmpty() else None
        popover.show_near(anchor)

    def hide_to_tray(self) -> None:
        """Ctrl+W, or Hide to tray in the ☰ panel: into the tray when it is there, else minimized to the taskbar."""
        self._update_tray()
        if self.tray_active:
            self.hide()
            self.say("Sluice is running in the system tray.")
        else:
            self.showMinimized()

    def minimize_detection(self) -> str:
        """For the bug report: whether this desktop tells Sluice it was minimized, and what Sluice does then."""
        where = "hides it in the tray" if self.engine.mixer.minimize_to_tray else "keeps it in the taskbar (the setting)"
        if not is_wayland():
            return f"the desktop says so (X11): minimizing {where}"
        watcher = getattr(self, "suspend_watcher", None)
        seen = watcher.seen if watcher is not None else 0
        return (
            f"minimizing {where}. Wayland says nothing; Sluice watches for KWin suspending the window ({seen} "
            f"time{'s' if seen != 1 else ''} hidden this session). Ctrl+W always hides into the tray"
        )

    def start_minimized(self) -> None:
        """Start without showing the window: into the tray if that is how Sluice is set to run, else to the taskbar."""
        self._update_tray()
        if self.tray_active:
            self.say("Sluice is running in the system tray.")
            self._set_meters_running(
                False
            )  # the window was never shown, so no hide event will stop the meters (or start the tray watcher)
        else:
            self.showMinimized()

    def quit_app(self) -> None:
        """Really quit (File > Quit, Ctrl+Q), whatever closing the window is set to do."""
        self._quitting = True
        self.close()

    def _tray_possible(self) -> bool:
        from PySide6.QtWidgets import QSystemTrayIcon

        return QSystemTrayIcon.isSystemTrayAvailable()

    def _refresh_background_menu(self) -> None:
        """Tick the current choices and say, in the labels, where Sluice will actually go."""
        from . import launcher

        state = launcher.autostart_state()
        for key, action in self.autostart_actions.items():
            action.setChecked(key == state)
        for key, action in self.close_actions.items():
            action.setChecked(key == self.engine.mixer.close_action)
        in_tray = self.engine.mixer.close_action == "tray" and self._tray_possible()
        self.autostart_actions["minimized"].setText(
            "Start minimized to the tray" if in_tray else "Start minimized to the taskbar"
        )
        self.no_tray_note.setVisible(not self._tray_possible())
        for key, action in getattr(self, "minimize_actions", {}).items():
            action.setChecked(bool(self.engine.mixer.minimize_to_tray) == key)
            action.setEnabled(key is False or self._tray_possible())  # (0.15.0-beta.8: the tray icon no longer needs closing)

    def run_mode(self) -> str:
        """0.15.0-beta.6: Settings › General's answer to "How should Sluice run?" for the current settings."""
        from . import launcher, run_modes

        mixer = self.engine.mixer
        return run_modes.detect(launcher.autostart_state(), mixer.close_action, mixer.minimize_to_tray, mixer.tray_click)

    def set_run_mode(self, key: str, quiet: bool = False) -> bool:
        """0.15.0-beta.6: set the four startup and background settings at once. Returns whether it was set."""
        from . import launcher, run_modes

        chosen = run_modes.preset(key)
        if chosen is None:
            return False
        start, closing, tray_min, click = chosen
        if closing == "tray" and not self._tray_possible():
            return False
        try:
            launcher.set_autostart(start)
        except OSError as exc:
            ui_dialog.warning(self, "Could not change start-up", str(exc))
            return False
        mixer = self.engine.mixer
        mixer.close_action = closing
        mixer.minimize_to_tray = tray_min
        if click is not None:
            mixer.tray_click = click
        from .ui_base import CLOSE_HINT

        if CLOSE_HINT not in mixer.hints_seen:
            mixer.hints_seen.append(CLOSE_HINT)
        self._update_tray()
        self._refresh_settings_menu()
        if not quiet:
            self.say(run_modes.WHAT_HAPPENS[key])
        return True

    def set_autostart(self, mode: str) -> None:
        from . import launcher

        try:
            launcher.set_autostart(mode)
        except OSError as exc:
            ui_dialog.warning(self, "Could not change start-up", str(exc))
            return
        self.say(
            {
                "off": "Sluice will not start by itself.",
                "window": "Sluice will start when you log in, with its window open.",
                "minimized": "Sluice will start when you log in, minimized to the "
                + ("tray." if self.engine.mixer.close_action == "tray" and self._tray_possible() else "taskbar."),
            }[mode]
        )

    def toggle_launcher(self) -> None:
        from . import launcher

        try:
            if launcher.is_installed():
                launcher.uninstall()
                self.say("Sluice was removed from the applications menu.")
            else:
                launcher.install()
                self.say("Sluice is now in the applications menu: search for \u201cSluice\u201d in your launcher.")
        except OSError as exc:
            ui_dialog.warning(self, "Could not change the applications menu", str(exc))

    def open_settings_folder(self) -> None:
        folder = (self.config_file or config_path()).parent
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
