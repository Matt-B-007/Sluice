# SPDX-License-Identifier: GPL-3.0-or-later
"""The main window: the top bar, the layouts, the meters' timer, saving, and everything that ties the cards together."""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import threading
import time
from functools import partial
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QEvent, QObject, QPoint, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QColor, QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from . import ui_dialog
from . import (
    __version__,
    efficiency,
    logs,
    looks,
    doubled,
    report,
    update_install,
    themes,
    ui_icons as icons,
    update_check,
    whatsnew,
)
from .engine import Engine

UPDATE_LOOK_SECONDS = 55 * 60  # how often Sluice looks for a new version (and at every start): 0.15.0 six hours, beta.10 hourly
FRONT_LOOK_SECONDS = 15 * 60  # 0.15.0-beta.10: opening the window from the tray looks again once this long has passed
from .model import STREAM, list_backups, Mixer
from .ui_base import (
    MIN_SIZE,
    _label,
    short_device_name,
    AUTO_UPDATE_DELAY_MS,
    AUTOSAVE_MS,
    CLOSE_HINT,
    DEFAULT_SIZE,
    default_size,
    DISCORD_URL,
    ElidedLabel,
    FIRST_RUN_WIDTH,
    PROJECT_URL,
    TOP_BAR_GAP,
    TOP_BAR_HEIGHT,
)
from .ui_channel import AppsBar, ChannelStrip
from .ui_widgets import DesktopWidgetManager
from .ui_menus import MenusMixin
from .ui_mix import MixStrip
from .ui_themes import ThemesMixin
from .ui_tray import TrayMixin
from .ui_updating import _UpdateBridge, UpdatingMixin

log = logging.getLogger("sluice.ui")


class _LevelBar(QFrame):
    """The welcome screen's microphone level: a bar that moves as you talk."""

    def __init__(self) -> None:
        super().__init__()
        self.level = 0.0
        self.setFixedHeight(10)
        self.setMinimumWidth(160)

    def push(self, peak: float) -> None:
        import math

        target = 0.0 if peak <= 1e-5 else max(0.0, min(1.0, (20 * math.log10(peak) + 60) / 60))
        self.level = max(target, self.level * 0.85)
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        from PySide6.QtGui import QPainter

        p = QPainter(self)
        p.fillRect(self.rect(), QColor(themes.color("well")))
        p.fillRect(0, 0, int(self.width() * self.level), self.height(), QColor(themes.color("live_fg")))
        p.end()


class FirstRun(QFrame):
    """0.15.0-beta.6: the welcome screen, shown once on a new install: four answers (your microphone, how Sluice should run,
    what you use and, since beta.9, how it should look) and Start mixing. It takes the place of the four-step card (whose "Three steps" had four, whose OBS step
    was out of date, and whose demo needed a terminal) and of the tour starting by itself."""

    def __init__(self, window: "MainWindow") -> None:
        super().__init__()
        from . import run_modes

        self.setObjectName("firstrun")
        self.window = window
        self.setFixedWidth(FIRST_RUN_WIDTH)
        engine = window.engine
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(18)
        title = QLabel("Welcome to Sluice")
        title.setObjectName("title")
        layout.addWidget(title)
        intro = QLabel("Four quick answers and you're set. You can change all of them later in Settings.")
        intro.setWordWrap(True)
        intro.setObjectName("intro")
        layout.addWidget(intro)
        self.buttons = []

        def step(number: str, name: str) -> QVBoxLayout:
            row = QHBoxLayout()
            row.setSpacing(16)
            badge = QLabel(number)
            badge.setObjectName("step")
            badge.setFixedSize(32, 32)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            row.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
            body = QVBoxLayout()
            body.setSpacing(8)
            heading = QLabel(name)
            heading.setStyleSheet("font-weight: 600;")
            body.addWidget(heading)
            row.addLayout(body, 1)
            layout.addLayout(row)
            return body

        # 1. the microphone
        body = step("1", "Your microphone")
        self.mic_box = QComboBox()
        self.mic_box.setAccessibleName("Your microphone")
        self.mic_box.setToolTip("The microphone you speak into: it goes on the Mic channel")
        self.mic_box.addItem("System default microphone", "")
        for device in [d for d in engine.sources if not d.monitor]:
            self.mic_box.addItem(short_device_name(device.description), device.name)
        mic = next((c for c in engine.mixer.channels if c.id == "mic"), None)
        current = mic.devices[0] if mic is not None and mic.devices else ""
        found = self.mic_box.findData(current)
        self.mic_box.setCurrentIndex(found if found >= 0 else 0)
        self.mic_box.currentIndexChanged.connect(self._pick_mic)
        body.addWidget(self.mic_box)
        self.level = _LevelBar()
        self.level.setToolTip("Your microphone's level")
        body.addWidget(self.level)
        body.addWidget(_label("Say something. The bar should move.", "hint", center=False))

        # 2. how it runs
        body = step("2", "How should Sluice run?")
        self.run_group = QButtonGroup(self)
        self.run_buttons = {}
        chosen = run_modes.suggested(window._tray_possible())
        for key in (run_modes.ALWAYS, run_modes.TASKBAR, run_modes.OPEN):
            button = QRadioButton(run_modes.NAMES[key])
            button.setToolTip(run_modes.HINTS[key])
            button.setChecked(key == chosen)
            if key == run_modes.ALWAYS and not window._tray_possible():
                button.setEnabled(False)
                button.setToolTip("This desktop has no system tray")
            self.run_group.addButton(button)
            self.run_buttons[key] = button
            body.addWidget(button)
            body.addWidget(_indent(_WrapHint(run_modes.HINTS[key])))

        # 3. what you use
        body = step("3", "What do you use?")
        self.obs_check = QCheckBox("OBS")
        self.obs_check.setChecked(bool(engine.mixer.obs_desktop_auto))
        self.obs_check.setToolTip("OBS gets all your channels. Leave its Desktop Audio on Default.")
        body.addWidget(self.obs_check)
        body.addWidget(_indent(_WrapHint("OBS gets all your channels. Leave its Desktop Audio on Default.")))
        self.voice_check = QCheckBox("Discord or other voice apps")
        self.voice_check.setChecked(bool(engine.mixer.voice_mic_auto))
        self.voice_check.setToolTip("They use Sluice: Mic, with your effects.")
        body.addWidget(self.voice_check)
        body.addWidget(_indent(_WrapHint("They use Sluice: Mic, with your effects.")))

        # 4. how it looks (0.15.0-beta.9): shown at once when chosen
        body = step("4", "How should Sluice look?")
        self.look_group = QButtonGroup(self)
        self.look_buttons = {}
        mixer = engine.mixer
        current = "console" if mixer.look != looks.CLEAN else ("glass" if mixer.glass > 0 else "clean")
        for key, name, hint in (
            ("console", "Console", "Cut corners, capitals and glowing dials."),
            ("clean", "Clean", "Rounded panels, plain type and round mute buttons."),
            ("glass", "Clean with glass", "Clean, with frosted panels over a quiet background."),
        ):
            button = QRadioButton(name)
            button.setToolTip(hint)
            button.setChecked(key == current)
            button.clicked.connect(lambda _c=False, key=key: self._pick_look(key))
            self.look_group.addButton(button)
            self.look_buttons[key] = button
            body.addWidget(button)
            body.addWidget(_indent(_WrapHint(hint)))

        start = QPushButton("Start mixing")
        start.setObjectName("primary")
        start.setFixedHeight(44)
        start.setCursor(Qt.CursorShape.PointingHandCursor)
        start.setToolTip("Use these answers and close this screen")
        start.clicked.connect(self.start)
        layout.addWidget(start, 0, Qt.AlignmentFlag.AlignLeft)
        self.buttons.append(start)
        self.demo_link = QLabel('<a href="demo">Try the demo</a> · <a href="tour">Take the 1-minute tour</a>')
        self.demo_link.setObjectName("hint")
        self.demo_link.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        self.demo_link.linkActivated.connect(self._link)
        layout.addWidget(self.demo_link)

    def _pick_mic(self, _index: int) -> None:
        engine = self.window.engine
        mic = next((c for c in engine.mixer.channels if c.id == "mic"), None)
        if mic is None:
            return
        device = self.mic_box.currentData() or ""
        for old in list(mic.devices):
            engine.remove_device(mic.id, old)
        engine.add_device(mic.id, device)
        self.window.refresh_sources()

    def _pick_look(self, key: str) -> None:
        """Show the chosen look now. "Clean with glass" is Clean at the welcome screen's strength (or the one already set)."""
        window = self.window
        mixer = window.engine.mixer
        if key == "glass":
            window.set_glass(mixer.glass if mixer.glass > 0 else looks.WELCOME_GLASS)
        elif key == "clean":
            window.set_glass(0.0)
        window.set_look(looks.CONSOLE if key == "console" else looks.CLEAN)

    def push(self, levels: dict) -> None:
        self.level.push(max([v for k, v in levels.items() if k.startswith("in:mic")] + [0.0]))

    def _link(self, href: str) -> None:
        if href == "demo":
            self.window.first_run_demo()
        else:
            self.window.show_tour()

    def start(self) -> None:
        from . import run_modes

        window = self.window
        engine = window.engine
        key = next((k for k, b in self.run_buttons.items() if b.isChecked()), run_modes.suggested(window._tray_possible()))
        window.set_run_mode(key, quiet=True)
        if bool(engine.mixer.obs_desktop_auto) != self.obs_check.isChecked():
            engine.set_obs_desktop_auto(self.obs_check.isChecked())
        if bool(engine.mixer.voice_mic_auto) != self.voice_check.isChecked():
            engine.set_voice_mic_auto(self.voice_check.isChecked())
        if "firstrun" not in engine.mixer.hints_seen:
            engine.mixer.hints_seen.append("firstrun")
        from . import ui_tour

        if ui_tour.SEEN not in engine.mixer.hints_seen:
            engine.mixer.hints_seen.append(ui_tour.SEEN)  # (offered by the link, in Help and in What's new; it no longer pops up)
        mic = self.mic_box.currentText()
        parts = [f"Mic: {mic}", run_modes.NAMES[key].split(" (")[0]]
        if self.obs_check.isChecked():
            parts.append("OBS gets all your channels")
        window.save_settings() if hasattr(window, "save_settings") else None
        window._update_first_run()
        window.say(" · ".join(parts) + ". Change any of it in Settings.")


class _WrapHint(QLabel):
    """0.15.0-beta.9: a wrapped hint on the welcome screen that always has the height its lines need. (A plain wrapped label
    gives up its second line when the card is taller than the window: with a fourth question, the hints under "How should
    Sluice run?" were cut through the middle.)"""

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.setObjectName("hint")
        self.setWordWrap(True)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        need = self.heightForWidth(self.width())
        if need > 0 and need != self.minimumHeight():
            self.setMinimumHeight(need)


def _indent(widget):
    widget.setContentsMargins(26, 0, 0, 0)
    widget.setWordWrap(True)
    return widget


class TopBarPlan:
    """How much of the top bar is shown: "roomy", "standard" or "compact" (0.14.0-beta.2)."""

    def __init__(self, step: str) -> None:
        self.step = step


class MainWindow(MenusMixin, ThemesMixin, TrayMixin, UpdatingMixin, QMainWindow):
    def __init__(self, engine: Engine, config_file: Optional[Path] = None, notice: str = "") -> None:
        super().__init__()
        self.engine = engine
        from . import ui_base

        ui_base.UNITS = engine.mixer.level_units  # 0.12.3: levels in dB, percent or both
        from . import ui_hud as _hud
        from .ui_menus import system_text_size

        _hud.set_text_size(engine.mixer.text_size or system_text_size())  # 0.15.0-beta.6
        self.config_file = config_file
        self._closed = False
        self.on_shut_down = None  # set by the program (__main__): called once the window has shut down
        self._quitting = False
        # What's new: a start with no settings and no record is a new install (nothing has changed for them), so that
        # is written down now; an older record, or settings without one, means an update, shown once the window is open.
        self._config_existed = config_file is not None and config_file.exists()
        self._reconnecting = False
        self._tray = None
        self._tray_state = "idle"
        self._voice_until = 0.0
        self._whats_new_done = config_file is None  # demo mode: nothing to remember
        self._notes_dialog = None
        if config_file is not None and not self._config_existed and not whatsnew.read_marker(config_file):
            whatsnew.write_marker(config_file, __version__)
        self.controls = None  # set by attach_controls()
        self.setWindowTitle("Sluice")  # 0.12.0: the version is shown in About and at the foot of Settings only
        from . import fonts

        fonts.load()  # Inter and JetBrains Mono, for the Tile look (added for Sluice alone; nothing is installed)
        themes.set_reduce_effects(self.engine.mixer.reduce_effects)
        self.apply_theme()  # before anything is built, so every widget (and the meters) starts in the chosen colours
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "colorSchemeChanged"):  # "Match my system" follows the desktop while Sluice is running
            hints.colorSchemeChanged.connect(self._on_system_scheme_changed)
        self._keep_settings_file = False  # set after "Import settings": quitting must not overwrite what was imported
        self._build_menus()
        self._update_check = update_check.check  # replaced in tests
        self._update_bridge = _UpdateBridge()
        self._update_bridge.done.connect(self._show_update_result)
        self._update_bridge.progress.connect(self._update_progress)
        self._update_bridge.staged.connect(self._update_staged)
        self._update_bridge.quiet.connect(self._auto_update_staged)
        self._update_bridge.engine_rebuilt.connect(self._engine_rebuilt)
        self._update_bridge.daily.connect(self._daily_result)
        self._update_bridge.pill_progress.connect(self._pill_progress)
        self._update_bridge.pill_staged.connect(self._pill_staged)
        self._stage_update = update_install.stage  # replaced in tests
        self._update_progress_dialog = None
        self._auto_update_started = False
        self._auto_update_busy = False
        self._staged_version = ""
        QTimer.singleShot(AUTO_UPDATE_DELAY_MS, self._auto_update_check)
        QTimer.singleShot(AUTO_UPDATE_DELAY_MS, self.show_waiting_update)  # 0.15.0-beta.10
        QTimer.singleShot(AUTO_UPDATE_DELAY_MS + 2000, self.offer_move_once)  # 0.12.0: once, for a copy in its download folder
        self._daily_timer = QTimer(self)  # 0.13.1 (House Standard): a look for a new version once a day (on by default)
        self._daily_timer.timeout.connect(self._daily_check)
        self._daily_timer.start(60 * 60 * 1000)
        QTimer.singleShot(AUTO_UPDATE_DELAY_MS + 4000, lambda: self._daily_check(at_start=True))

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        # 0.15.0-beta.9: in the Clean look the window draws its own floor and, with glass, the background under the panels
        self._floor = _FloorPainter(root)
        root.installEventFilter(self._floor)
        self.dress_skin()  # the theme was chosen before the content existed: the skin's sheet goes on it now
        root.setFocusPolicy(
            Qt.FocusPolicy.ClickFocus
        )  # the window starts with nothing highlighted; Tab moves to the first control
        outer = QVBoxLayout(root)
        outer.setContentsMargins(24, 24, 24, 8)
        outer.setSpacing(24)
        self._outer = outer
        self.top_bar = self._build_top_bar()
        outer.addWidget(self.top_bar)

        self.content = QWidget()
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(0)
        outer.addWidget(self.content, 1)
        self.apps_bar = AppsBar(engine, self)  # 0.15.0: not in the top bar ("Playing now" is gone); the Add channel card uses it
        self.apps_bar.hide()
        self.strips: list = []
        self.mix_strips: list = []
        self.add_mix_button: Optional[QPushButton] = None
        self.first_run: Optional[FirstRun] = None
        self._plan = None
        self._plan_size = QSize(*DEFAULT_SIZE)
        self._relayouts = 0
        self._plan_ready = False
        self._told = set()  # one-time notes already shown this session
        self._refresh_plan()
        self._build_content()

        self.status_label = ElidedLabel(notice or "Ready", tip_when_cut=True)
        self.status_label.setObjectName("status")
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().addWidget(self.status_label, 1)
        self.buffer_offer = QPushButton("")
        self.buffer_offer.setFlat(True)
        self.buffer_offer.setCursor(Qt.CursorShape.PointingHandCursor)
        self.buffer_offer.clicked.connect(self.accept_buffer_offer)
        self.buffer_offer.hide()
        self.statusBar().addPermanentWidget(self.buffer_offer)
        self._apply_chrome()
        self.repopulate_devices()
        self._show_layout_choice()
        self.refresh_theme_widgets()
        root.setFocus(Qt.FocusReason.OtherFocusReason)

        self.desktop = DesktopWidgetManager(self)
        self.tracker = efficiency.Tracker()  # how much CPU and memory Sluice itself uses, for the bug report
        self.tracker.engine = engine
        efficiency.activate(self.tracker)
        self.tray_timer = QTimer(self)  # watches the microphone for the tray icon, only while the window is hidden in the tray
        self.tray_timer.timeout.connect(self._tray_tick)
        from .ui_tray import SuspendWatcher, is_wayland

        self.suspend_watcher = SuspendWatcher(self) if is_wayland() else None  # 0.11.7: minimize into the tray on Wayland too
        self._update_tray()  # the tray icon is there from the start if Sluice is set to run in the tray
        self.setMinimumSize(
            *MIN_SIZE
        )  # 0.14.0-beta.2: the console's you band, two channel cards and Master out (no compact list now)
        self._relayout_timer = QTimer(self)
        self._relayout_timer.setSingleShot(True)
        self._relayout_timer.setInterval(0)
        self._relayout_timer.timeout.connect(self._relayout)
        self.resize(*default_size(self._screen_area()))
        self._apply_step()
        self._plan_ready = True
        report.set_window_source(self._report_info)
        self.meter_timer = QTimer(self)
        self.meter_timer.timeout.connect(self._update_meters)
        self.meter_timer.start(33)  # 0.14.0-beta.2: 30 a second (see _meter_interval)
        self._meter_slow = 1.0
        self.engine_timer = QTimer(self)
        self.engine_timer.timeout.connect(self._tick_engine)
        self.engine_timer.start(500)
        # Settings save themselves: every few seconds, if (and only if) something changed since the last save.
        self._saved_snapshot: Optional[str] = self._snapshot() if config_file is not None and config_file.exists() else None
        self.autosave_timer = QTimer(self)
        self.autosave_timer.timeout.connect(self._autosave)
        self.autosave_timer.start(AUTOSAVE_MS)
        self.desktop.restore()  # the widgets left on the desktop last time

    # ------------------------------------------------------------------ the top bar and the content
    def dress_top_bar(self) -> None:
        """0.15.0-beta.9: the name and the word before the Show choice as the look writes them: capitals in Chakra Petch
        (Console), plain Inter (Clean)."""
        from . import ui_hud

        if ui_hud.CLEAN:
            self.app_name.setText("Sluice")
            self.app_name.setStyleSheet("font-family: 'Inter'; font-size: 22px; font-weight: 700; letter-spacing: 0px;")
            self.show_label.setText("Show")
        else:
            self.app_name.setText("SLUICE")
            self.app_name.setStyleSheet("font-family: 'Chakra Petch'; font-size: 17px; font-weight: 700; letter-spacing: 4px;")
            self.show_label.setText("SHOW")

    def _build_top_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("topbar")
        bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        bar.setFixedHeight(TOP_BAR_HEIGHT)
        row = QHBoxLayout(bar)
        row.setContentsMargins(0, 0, 0, TOP_BAR_GAP)  # room between the buttons and the line under the bar (0.11.5)
        row.setSpacing(16)
        # 0.15.0: File, Settings and Help together at the top left (the ☰ panel and the ⚙ at the top right are gone)
        menus = QHBoxLayout()
        menus.setSpacing(4)
        self.file_button = self._top_menu_button(
            "File", "Save, import and export settings, desktop widgets, full screen, quit", "folder"
        )
        self.file_button.clicked.connect(lambda _c=False: self._pop_menu(self.file_menu, self.file_button))
        self.settings_button = self._top_menu_button("Settings", "Settings (Ctrl+,)", "gear")
        self.settings_button.clicked.connect(lambda _c=False: self.open_settings())
        self.help_button = self._top_menu_button("?", "Help: report a problem, what's new, keyboard shortcuts (F1), about")
        self.help_button.setAccessibleName("Help")
        self.help_button.setFixedWidth(40)
        self.help_button.clicked.connect(lambda _c=False: self._pop_menu(self.help_menu, self.help_button))
        self.menu_button = self.file_button  # (the Ctrl+K search and the tour point at the first button)
        for button in (self.file_button, self.settings_button, self.help_button):
            menus.addWidget(button)
        row.addLayout(menus)
        row.addSpacing(8)
        name = QLabel("SLUICE")
        name.setObjectName("appname")
        name.setAccessibleName("Sluice")
        self.app_name = name
        row.addWidget(name)
        # 0.15.0-beta.3: the version, beside the name (a beta report: "on the main window it does not say which version")
        self.version_chip = QPushButton(__version__)
        self.version_chip.setObjectName("versionchip")
        self.version_chip.setFlat(True)
        self.version_chip.setCursor(Qt.CursorShape.PointingHandCursor)
        self.version_chip.setAccessibleName(f"Sluice {__version__}: what's new")
        self.version_chip.setToolTip(f"Sluice {__version__} ({self.engine.mixer.update_channel} updates). Click for what's new.")
        self.version_chip.clicked.connect(lambda _c=False: self.show_whats_new())
        row.addWidget(self.version_chip)
        demo = "Demo" in self.engine.io.label
        self.live_chip = QLabel("Demo mode" if demo else "\u25cf  Live")
        self.live_chip.setObjectName("demo" if demo else "livechip")
        self.live_chip.setToolTip(self.engine.io.label)
        row.addWidget(self.live_chip)
        # The update pill: 0.13.1 put it at the top right; 0.15.0-beta.10 puts it beside the version it replaces, before the
        # stretch, so nothing in the bar moves when it appears (at the right, everything after the stretch slid left).
        # Click: download (progress on the pill), then "Restart to update". Right-click: What's new, Skip this version.
        self.update_pill = QPushButton("")
        self.update_pill.setObjectName("updatepill")
        self.update_pill.setAccessibleName("An update is available")
        self.update_pill.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update_pill.clicked.connect(lambda _c=False: self._pill_clicked())
        self.update_pill.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.update_pill.customContextMenuRequested.connect(lambda _p: self._pill_menu())
        self.update_pill.hide()
        self._pill_result = None
        self._pill_state = ""  # "", "available", "downloading" or "ready"
        self._pill_percent = 0
        row.addWidget(self.update_pill)
        row.addStretch(1)

        from . import ui_hud

        self.console_focus = self.engine.mixer.console_focus  # 0.14.0-beta.2: remembered (beta.1 always started on Both)
        self.layout_frame = ui_hud.Segmented(
            [
                ("monitor", "Listen", lambda: ui_hud.LISTEN, "listen"),  # (asked for when drawn: a look has its own blue)
                ("stream", "Broadcast", lambda: ui_hud.CAST, "cast"),
                ("both", "Both", lambda: ui_hud.TEXT2, "plain"),
            ],
            self.console_focus,
        )
        self.layout_frame.setToolTip("Show the dials for Listen, Broadcast or both (Ctrl+1, Ctrl+2, Ctrl+3)")
        for key, tip in (
            ("monitor", "Show only the Listen dials (Ctrl+1)"),
            ("stream", "Show only the Broadcast dials (Ctrl+2)"),
            ("both", "Show the dials for every mix (Ctrl+3)"),
        ):
            self.layout_frame.buttons[key].setToolTip(tip)
        self.layout_frame.chosen.connect(self.set_focus_mix)
        self.layout_buttons = {}
        # 0.15.0-beta.6: a word in front, so the three read as a choice of which dials show (they looked like three mutes)
        self.show_label = QLabel("SHOW")
        self.show_label.setObjectName("showlabel")
        self.show_label.setToolTip(self.layout_frame.toolTip())
        row.addWidget(self.show_label)
        row.addWidget(self.layout_frame)
        self.dress_top_bar()

        # 0.15.0-beta.6: one button for everything that needs a look ("▲ 2 need a look", or "● All good"), with the changes
        # Sluice made and their Undo; it takes the place of the warning pill (and its dialog) and of the 30-second Undo
        from .ui_needs import Changes

        self.changes = Changes()
        self.needs_panel = None
        self.needs_button = QPushButton("\u25cf  All good")
        self.needs_button.setObjectName("needspill")
        self.needs_button.setProperty("warn", False)
        self.needs_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.needs_button.clicked.connect(self.show_needs)
        self.needs_button.setToolTip("Nothing needs a look.\nClick to open.")
        self._needs_width_set = False  # 0.15.0-beta.8: one width for both texts (set once it is styled; see update_needs)
        self.raw_mic_button = self.needs_button  # (the name 0.15.0 used)
        # 0.15.0-beta.8: the On Air panel from the window (it opened only from the tray icon, and on KDE not even there)
        self.on_air_button = QPushButton("\u25cf  Recording")  # (the widest it gets: its width is kept)
        self.on_air_button.setMinimumWidth(self.on_air_button.sizeHint().width())
        self.on_air_button.setText("On Air")
        self.on_air_button.setObjectName("onairbtn")
        self.on_air_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.on_air_button.setToolTip(
            "Open the On Air panel: your mic, what OBS hears and Mute stream, in a small window (Ctrl+Shift+O)"
        )
        self.on_air_button.setAccessibleName("On Air panel")
        self.on_air_button.clicked.connect(self._on_air_from_button)
        row.addWidget(self.on_air_button)
        row.addWidget(self.needs_button)

        self.status_chip = QFrame()
        self.status_chip.setObjectName("statuschip")
        self.status_chip.setFixedHeight(40)
        chip = QHBoxLayout(self.status_chip)
        chip.setContentsMargins(16, 0, 16, 0)
        chip.setSpacing(12)
        self.perf_dot = QLabel()
        self.perf_dot.setFixedSize(8, 8)
        self.perf_label = QLabel("")
        self.perf_label.setObjectName("dropouts")
        divider = QFrame()
        divider.setObjectName("divider")
        divider.setFixedHeight(16)
        self.rate_label = QLabel("")
        self.rate_label.setObjectName("ratetext")
        dropouts = QHBoxLayout()
        dropouts.setSpacing(8)
        dropouts.addWidget(self.perf_dot)
        dropouts.addWidget(self.perf_label)
        chip.addLayout(dropouts)
        chip.addWidget(divider)
        chip.addWidget(self.rate_label)
        self.status_divider = divider
        self._show_perf()
        row.addWidget(self.status_chip)
        self.status_chip.hide()  # 0.15.0-beta.6: its numbers are in the Audio health panel (kept, hidden, for the tooltip words)
        return bar

    def _top_menu_button(self, text: str, tip: str, icon: str = "") -> QPushButton:
        button = QPushButton(text)
        button.setObjectName("topmenu")
        button.setFixedHeight(36)
        if icon:  # 0.15.0-beta.3: an icon beside the word, in a box (see the style sheet)
            button.setIcon(icons.themed_icon(icon, "text2"))
            button.setIconSize(QSize(16, 16))
        button.setToolTip(tip)
        button.setAccessibleName(text)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button

    def _pop_menu(self, menu, button) -> None:
        button.setDown(True)
        self._mark_open(button, True)
        try:
            menu.exec(button.mapToGlobal(button.rect().bottomLeft() + QPoint(0, 4)))
        finally:
            button.setDown(False)
            self._mark_open(button, False)

    @staticmethod
    def _mark_open(button, on: bool) -> None:
        """The accent outline while the button's menu (or Settings) is open."""
        button.setProperty("open", "true" if on else "false")
        button.style().unpolish(button)
        button.style().polish(button)

    # ------------------------------------------------------------------ 0.15.0: "Before Sluice can start"
    def show_before_start(self, results: list) -> None:
        """What keeps Sluice from starting, in place of the mixer (Sluice runs as the demo behind it, touching nothing)."""
        from .ui_before import BeforeStart

        self.leave_before_start()
        self.before_start = BeforeStart(self, results)
        self.content.hide()
        self.layout_frame.hide()
        self.status_chip.hide()
        self._outer.insertWidget(self._outer.indexOf(self.content), self.before_start, 1)
        self.live_chip.setText("Not started")
        self.live_chip.setObjectName("demo")
        self.live_chip.setToolTip("Sluice needs a few parts first: see the list")
        self.live_chip.style().unpolish(self.live_chip)
        self.live_chip.style().polish(self.live_chip)
        if not self.isVisible():
            self.show()

    def leave_before_start(self) -> None:
        """ "Try the demo": the mixer, as the demo (nothing is routed and nothing is saved)."""
        screen = getattr(self, "before_start", None)
        if screen is None:
            return
        self.before_start = None
        screen.hide()
        self._outer.removeWidget(screen)
        screen.deleteLater()
        self.content.show()
        self.layout_frame.show()
        self.live_chip.setText("Demo mode")
        self.live_chip.setToolTip(self.engine.io.label)

    def check_again_before_start(self) -> None:
        """Check again: Sluice starts again, and looks for the parts as it starts."""
        from . import reconnect

        self.shutdown()
        reconnect.restart_self(show_window=True)

    def _show_perf(self) -> None:
        """The health chip: dropouts first, the sample rate and the buffer small beside it, the explanation on hover."""
        text = self.engine.dropout_text()
        self.perf_label.setText(text)
        self.rate_label.setText(self.engine.rate_text())
        tip = (
            self.engine.dropout_tooltip() + "\n\n" + "Sample rate and buffer size: a smaller buffer means less delay, a "
            "larger one means fewer dropouts. Change it in Settings > Audio."
        )
        for widget in (self.status_chip, self.perf_label, self.rate_label):
            widget.setToolTip(tip)
        total, _ours = self.engine.dropout_counts()
        color = themes.color("live_fg") if total == 0 else themes.color("warn")
        self.perf_dot.setStyleSheet(f"background: {color}; border-radius: 4px;")

    def _apply_chrome(self) -> None:
        """The window's frame, the same in every skin (0.12.0: the Original skin and its menu bar are gone): the top bar, with the
        menus behind its ☰ and ⚙ buttons."""
        self.top_bar.setVisible(True)
        self._outer.setContentsMargins(24, 24, 24, 8)
        self._outer.setSpacing(24)

    def _restructure_for_skin(self) -> None:
        """A different look has different parts, not only different colours: rebuild the cards in it."""
        self._apply_chrome()
        self._tune_meter_rate()
        self._refresh_plan()
        self._apply_step()
        self._build_content()
        self._show_layout_choice()
        self._refresh_apps()
        self._show_perf()

    def _refresh_apps(self) -> None:
        self.apps_bar.refresh()

    def _refresh_plan(self) -> bool:
        """0.14.0-beta.2: how much of the top bar fits at this width (the console arranges its own cards; the old layout planner,
        which chose between Columns, Rows and the compact list, is gone)."""
        width = self._plan_size.width()
        step = "roomy" if width >= 1800 else "standard" if width >= 1400 else "compact"
        self._plan = TopBarPlan(step)
        return False

    def _apply_step(self) -> None:
        """Show as much of the top bar as the width allows (the same few controls, in the same places, only fewer of them)."""
        if not hasattr(self, "live_chip") or self._plan is None:
            return
        compact = self._plan.step == "compact"
        self.live_chip.setVisible(not compact)
        self.show_label.setVisible(not compact)
        self.on_air_button.setVisible(not compact)  # (still in View › On Air panel and Ctrl+Shift+O)
        self.rate_label.setVisible(not compact)
        self.status_divider.setVisible(not compact)
        self._compact_bar = compact
        self._show_pill_state()  # 0.15.0-beta.10: shorter words on the pill, so the bar fits a 1000 px window
        self._outer.setContentsMargins(*self._margins_for(self._plan.step))

    def _margins_for(self, step: str) -> tuple:
        return {"roomy": (24, 24, 24, 8), "standard": (24, 24, 24, 8), "compact": (16, 16, 16, 6), "mini": (10, 10, 10, 6)}[step]

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._plan_size = event.size()
        if getattr(self, "_plan_ready", False):
            self._relayout_timer.start()

    def _report_info(self) -> dict:
        """What the bug report says about the window: its size, the screen, the arrangement and where the main parts are."""
        screen = self.screen()
        geometry = screen.geometry() if screen is not None else None
        plan = self._plan
        parts = [f"window            {self.width()}x{self.height()}"]

        def where(name: str, widget, note: str = "") -> None:
            if widget is None or not widget.isVisible():
                return
            top = widget.mapTo(self, widget.rect().topLeft())
            parts.append(f"{name:<18}x={top.x()} y={top.y()} {widget.width()}x{widget.height()}{note}")

        where("top bar", getattr(self, "top_bar", None))
        console = getattr(self, "console", None)
        if console is not None:  # 0.14.0: the console is the channel area
            where("you band", console.you)
            where("channel area", console.scroll)
            bar = console.scroll.verticalScrollBar()
            parts.append(  # 0.14.0-beta.3: the cards below scroll; their positions are where they are, seen or not
                f"{'':<18}scrolled {bar.value()} of {bar.maximum()} px down"
            )
            view = console.scroll.viewport()
            for card in console.cards[:12]:
                corner = card.mapTo(view, card.rect().topLeft())
                seen = corner.y() < view.height() and corner.y() + card.height() > 0
                where(f"card {card.strip.channel.id}", card, "" if seen else "  (scrolled out of view)")
            where("master", console.master)
            where("add channel", console.add_card)
        scroll = getattr(self, "channel_scroll", None)
        where("channel area", scroll)
        if scroll is not None and scroll.isVisible():
            vertical, sideways = scroll.verticalScrollBar(), scroll.horizontalScrollBar()
            parts.append(
                f"{'':<18}content {scroll.widget().width()}x{scroll.widget().height()}; scrolls "
                f"{vertical.maximum()} px down, {sideways.maximum()} px across"
            )
        for strip in self.strips[:12]:
            where(f"card {strip.channel.id}", strip)
        for strip in self.mix_strips:
            where(f"mix {strip.mix.id}", strip)
        return {
            "width": self.width(),
            "height": self.height(),
            "fullscreen": self.isFullScreen(),
            "screen": f"{geometry.width()}x{geometry.height()}" if geometry is not None else "unknown",
            "scale": f"{screen.devicePixelRatio():g}" if screen is not None else "?",
            "step": plan.step if plan else "?",
            "relayouts": self._relayouts,
            "console": self._console_summary(),
            "widgets": self._widgets_summary(),
            "minimize": self.minimize_detection(),
            "layout": "\n".join(parts),
            "channels": self._channels_summary(),
            "mic_inputs": self._mic_inputs(),
            "mic_meters": self._mic_meters(),
            "health": self._health_summary(),
            "needs": self._needs_summary(),
            "obs": self._obs_summary(),
            "on_air": self._on_air_summary(),
            "shortcuts": self._shortcuts_summary(),
            "steam": self._steam_summary(),
            "drawing": ui_hud_paint_summary(),
        }

    def _obs_summary(self) -> str:
        """0.15.0-beta.10: the connection to OBS and OBS's own sound sources, for the report. Never the password."""
        from . import obs_ws

        state = self.engine.obs
        lines = [obs_ws.status_line(state)]
        if state.place:
            lines.append(f"OBS's settings: {state.place}")
        if state.connected:
            lines.append(f"obs-websocket {state.protocol}; scene shown: {'one is' if state.scene else 'not known'}")
            own = state.own_sources()
            lines.append(f"Sound sources in OBS itself: {len(own)}")
            for source in own:
                lines.append(
                    f"  {source.name}: {source.kind}, fader {source.db:+.1f} dB{', muted' if source.muted else ''}, "
                    f"{obs_ws.MONITOR_NAMES.get(source.monitor, source.monitor)}"
                )
            devices = sorted(d for d in state.recorded_devices() if d.startswith("sluice_"))
            lines.append("Sources in OBS that record Sluice's devices: " + (", ".join(devices) or "none"))
        mode, recorded = self.engine.obs_records()
        lines.append(
            {
                "one": "OBS records Sluice: Broadcast (one source)",
                "per": "OBS records channels one by one",
                "": "OBS records nothing of Sluice's now",
            }[mode]
        )
        missing = self.engine.obs_missing_channels()
        if missing:
            lines.append("In Broadcast but not recorded by OBS: " + ", ".join(c.label for c in missing))
        lines.append(
            "Hear my stream: "
            + (
                "on" + (" (only the channels OBS records)" if self.engine.hear_only() is not None else "")
                if self.engine.hear_broadcast
                else "off"
            )
        )
        for when, what in list(self.obs.history)[-8:]:
            lines.append(f"  {_clock_time(when)}  {what}")
        return "\n".join(lines)

    def _on_air_summary(self) -> str:
        history = list(getattr(self, "on_air_history", []) or [])
        if not history:
            return "Not opened or closed this session."
        return "\n".join(f"{_clock_time(when)}  {what}" for when, what in history)

    def _shortcuts_summary(self) -> str:
        from . import launcher

        has = launcher.has_actions()
        entry = (
            "no applications-menu entry (the system-wide shortcuts need one)"
            if has is None
            else "the applications-menu entry has the actions"
            if has
            else "the applications-menu entry is from before 0.15.0-beta.10 (no actions)"
        )
        keys = ", ".join(f"{name}: {key}" for name, key in launcher.GLOBAL_KEYS.items())
        listed = "not looked up"
        try:
            text = (launcher.config_home() / "kglobalshortcutsrc").read_text(encoding="utf-8", errors="replace")
            listed = (
                "KDE's shortcut file mentions Sluice"
                if f"{launcher.APP_ID}.desktop" in text
                else "KDE's shortcut file does not mention Sluice (yet)"
            )
        except OSError:
            listed = "no KDE shortcut file here"
        return f"System-wide: {entry}. Keys to start with: {keys}. {listed}.\nIn Sluice's own windows: Ctrl+Shift+O (On Air panel), Ctrl+M (mute my microphone)."

    def _steam_summary(self) -> str:
        catalog = self.engine.catalog
        games = sum(1 for e in catalog.entries if e.kind == "game")
        when = _clock_time(catalog.scanned_at) if getattr(catalog, "scanned_at", 0) else "not read"
        unnamed = [a for c in self.engine.mixer.channels for a in c.apps if a.startswith("steam:") and not catalog.label(a)]
        return (
            f"Installed programs last read at {when} ({getattr(catalog, 'scans', 0)} time(s) this session): {len(catalog)} "
            f"programs, {games} games. Steam games on a channel with no name in that list: {len(unnamed)}"
            + (f" ({len(self.engine.mixer.app_names)} names remembered from when they played)" if unnamed else "")
            + "."
        )

    def _mic_meters(self) -> dict:
        """0.15.0-beta.7: each microphone device's card meter when the report was made (the report checks its own reading
        against it)."""
        peaks = getattr(self.engine, "last_levels", {}) or {}
        out = {}
        for channel in self.engine.mixer.channels:
            for device in channel.devices:
                name = self.engine.resolve_source(device)
                if name and isinstance(peaks, dict):
                    out[name] = float(peaks.get(f"in:{channel.id}", 0.0) or 0.0)
        return out

    def _health_summary(self) -> str:
        """0.15.0-beta.7: the Audio health panel's words, for the report."""
        try:
            from .ui_health import health_report

            return health_report(self.engine)
        except Exception as exc:  # noqa: BLE001 - the report must still be written
            return f"(could not read: {exc})"

    def _needs_summary(self) -> str:
        """0.15.0-beta.7: what "needs a look" lists, and the session's changes, for the report."""
        import time as _time

        from .ui_needs import ago

        lines = [f"Needs a look: {i.title}: {i.line}" for i in self.needs_items()] or ["Needs a look: nothing"]
        now = _time.monotonic()
        lines += [f"Changed {ago(now - c.at)}: {c.text}" for c in self.changes.items] or ["No changes this session"]
        ignored = self.engine.ignored_warnings()
        if ignored:
            lines.append(f"Ignored warnings: {len(ignored)}")
        return "\n".join(lines)

    def _channels_summary(self) -> str:
        """0.15.0-beta.3: each channel's apps and devices, its mutes and levels, and its meter now, for the bug report (it is
        there even when the settings file is left out: a beta report could not say whether Discord was on Chat)."""
        from .model import linear_to_db

        engine = self.engine
        peaks = getattr(engine, "last_levels", {}) or {}
        lines = []
        obs_mode, obs_recorded = engine.obs_records()
        obs_own = {c.id for c in engine.obs_own_channels()}
        for channel in engine.mixer.channels:
            apps = ", ".join(engine.app_label(a) for a in channel.apps) or "none"
            devices = ", ".join(self._device_label(d) for d in channel.devices)
            dials = []
            for mix in engine.mixer.mixes:
                state = "muted" if channel.mutes.get(mix.id) else f"{channel.levels.get(mix.id, 0.0):+.1f} dB"
                dials.append(f"{mix.label} {state}")
            peak = peaks.get(f"in:{channel.id}") if isinstance(peaks, dict) else None  # coming in, before effects and faders
            meter = f"{linear_to_db(peak):.0f} dB" if isinstance(peak, (int, float)) and peak > 1e-5 else "silent"
            playing = sorted(  # (by the name people know: "Discord", not its microphone's "WEBRTC VoiceEngine")
                {
                    doubled.friendly(s.name)
                    for s in engine.streams
                    if (c := engine.channel_for_stream(s)) is not None and c.id == channel.id
                }
            )
            in_obs = ""
            if obs_mode == "per":  # 0.15.0-beta.10
                in_obs = (
                    "; carries OBS's own sound"
                    if channel.id in obs_own
                    else "; OBS records it"
                    if channel.id in obs_recorded
                    else "; not in OBS"
                )
            lines.append(
                f"{channel.label:<10} apps: {apps}"
                + (f"; devices: {devices}" if devices else "")
                + f"; {', '.join(dials)}; meter now {meter}"
                + (f"; playing now: {', '.join(playing)}" if playing else "")
                + in_obs
            )
        mutes = [f"{m.label} muted" for m in engine.mixer.mixes if m.mute]
        if engine.mic_muted:
            mutes.append("microphones muted")
        if mutes:
            lines.append("Also: " + ", ".join(mutes))
        return "\n".join(lines)

    def _device_label(self, device: str) -> str:
        if not device:
            return "the default microphone"
        found = next((d.description for d in self.engine.sources if d.name == device), "")
        return found or device

    def _mic_inputs(self) -> list:
        """[(device node name, its channel count)] of the real devices the microphone channels use (the report listens to
        each for a moment, to show which of a multi-input interface's pairs has sound)."""
        out = []
        for channel in self.engine.mixer.channels:
            for device in channel.devices:
                name = self.engine.resolve_source(device)
                if name and not name.endswith(".monitor"):
                    count = next((d.channels for d in self.engine.sources if d.name == name), 2) or 2
                    if (name, count) not in out:
                        out.append((name, count))
        return out[:4]

    def _console_summary(self) -> str:
        """0.14.0: how the console is arranged and dressed, for the bug report."""
        console = getattr(self, "console", None)
        mixer = self.engine.mixer
        if console is None:
            return "not built"
        shown = console.shown_mixes()
        return (
            f"{getattr(console, '_columns', '?')} columns of {len(console.cards)} channel cards, "
            f"{console.dial_size(len(shown))} px dials for {', '.join(m.label for m in shown) or 'no mix'}; "
            f"{mixer.look} look"
            f"{f' (glass {round(mixer.glass * 100)}%, {mixer.wallpaper})' if mixer.look == looks.CLEAN else ''}, "
            f"accent {mixer.accent}, "
            + (
                "no dial readouts"
                if mixer.look == looks.CLEAN
                else f"readouts {mixer.readout_mode}{' (' + mixer.readout_all + ')' if mixer.readout_mode == 'all' else ''}"
            )
            + f"{', effects reduced' if mixer.reduce_effects else ''}"
        )

    def _relayout(self) -> None:
        """After the window changed size: show as much of the top bar as fits (the console arranges its own cards)."""
        before = self._plan.step if self._plan else None
        self._refresh_plan()
        self._apply_step()
        if self._plan.step != before:
            self._relayouts += 1

    def _build_content(self) -> None:
        """0.14.0: the console (ui_console), the only layout. The channel and mix cards of before stay alive, hidden, so the menus,
        the controllers, the desktop widgets and the bug report keep working as they did; the console drives the same engine calls."""
        for strip in list(getattr(self, "strips", [])) + list(getattr(self, "mix_strips", [])):
            strip.hide()
            strip.deleteLater()
        self.strips, self.mix_strips = [], []
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        engine = self.engine
        self.mix_strips = [
            MixStrip(
                m,
                engine,
                None,
                None,
                rows=False,
            )
            for m in engine.mixer.mixes
        ]
        for strip in self.mix_strips:
            strip.setParent(self)  # hidden, but its window() is this window, so what it says reaches the status line
            strip.hide()
        self.add_mix_button = next((s.add_button for s in self.mix_strips if s.add_button is not None), None)
        self.channels_row = None
        self.channels_widget = None
        self.channel_scroll = None
        from .ui_console import ConsoleView

        # 0.15.0-beta.10: the connection to OBS (started by whoever runs the window: never in the demo or in tests by itself)
        from .ui_obs import ObsLink

        self.obs = ObsLink(self.engine, self)
        self.obs.changed.connect(self._obs_changed)
        self.obs.monitored.connect(self._obs_monitored)
        self.obs_sources_dialog = None
        self.console = ConsoleView(self)
        self.content_layout.addWidget(self.console)
        self._recorded_shown = None  # (the new console's "OBS records" line and badges are filled at the next tick)
        self.rebuild_channels()
        self.repopulate_devices()
        self.refresh_theme_widgets()

    def _screen_area(self):
        """The free area of the screen the window is on (or the main one), as (width, height), or None."""
        if QApplication.platformName() in ("offscreen", "minimal"):  # a virtual 800x600 screen (tests): not a real one to fit
            return None
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return None
        area = screen.availableGeometry()
        return area.width(), area.height()

    def _widgets_summary(self) -> str:
        """For the bug report: how many desktop widgets are open and how they are shown (KDE layer-shell, or why not)."""
        from . import desktop_place

        desktop = getattr(self, "desktop", None)
        count = len(desktop.open_widgets) if desktop is not None else 0
        if not count:
            return f"none open (they would be {desktop_place.status()})"
        skin, _colors = desktop.dressing()
        each = []
        for (kind, mix, channel), widget in desktop.open_widgets.items():
            name = "/".join(filter(None, [kind, mix, channel]))
            each.append(
                f"{name} ({'layer-shell' if widget.layered else 'window'}"
                f"{', blur on' if getattr(widget, '_blurred', False) else ''})"
            )
        own = f"; their own skin: {skin}" if skin else ""
        return f"{count} open, shown as {desktop_place.status()}{own}. Each: {', '.join(each)}"

    def refresh_theme_widgets(self) -> None:
        """Tell every widget that paints itself or sets icons that the colours changed."""
        for widget in self.findChildren(QWidget):
            refresh = getattr(widget, "refresh_theme", None)
            if refresh is not None:
                refresh()
        if hasattr(self, "perf_label"):
            self._show_perf()

    def set_focus_mix(self, key: str) -> None:
        """0.14.0: the dials shown on every channel card: Listen, Broadcast or both (all mixes)."""
        if key not in ("monitor", "stream", "both"):
            return
        self.console_focus = key
        self.engine.mixer.console_focus = key
        self.layout_frame.set_current(key)
        console = getattr(self, "console", None)
        if console is not None:
            console.rebuild()

    def _show_layout_choice(self) -> None:
        for key, action in getattr(self, "layout_actions", {}).items():
            action.setChecked(key == self.console_focus)

    # ------------------------------------------------------------------ first run
    def _needs_first_run(self) -> bool:
        mixer = self.engine.mixer
        # 0.15.0-beta.6: until Start mixing is pressed (an app put on a channel no longer closes it: it asks questions now)
        new = not getattr(self, "_config_existed", True) or getattr(self, "_welcome_again", False)
        return "firstrun" not in mixer.hints_seen and self.config_file is not None and new

    def _update_first_run(self) -> None:
        wanted = self._needs_first_run()
        if not wanted and self.first_run is not None:
            self.first_run.hide()
            self.first_run.deleteLater()
            self.first_run = None
        for strip in self.strips:
            strip.set_empty(wanted and not strip.channel.apps and strip.channel.id != "mic" and not strip.rows)
        console = getattr(self, "console", None)
        if wanted and self.first_run is None and console is not None:
            self.first_run = FirstRun(self)
            console.set_intro(self.first_run)

    def first_run_microphone(self) -> None:
        strip = next((s for s in self.strips if s.channel.id == "mic"), None) or (self.strips[0] if self.strips else None)
        if strip is not None:
            strip.add_menu.popup(strip.menu_button.mapToGlobal(strip.menu_button.rect().bottomLeft()))

    def first_run_apps(self) -> None:
        strip = next((s for s in self.strips if s.channel.id != "mic"), None)
        if strip is not None:
            strip._add_installed()

    def first_run_streaming(self) -> None:
        ui_dialog.information(
            self,
            "Pick Sluice in your streaming app",
            "In OBS, add an Audio Input Capture and choose \u201cSluice: Broadcast\u201d: your mic and your apps together, "
            "after the effects you set up. Discord and games use Sluice: Mic, your default microphone, by themselves.\n\n"
            "To check it yourself, press \u201cHear my stream\u201d under Headphones.",
        )

    def first_run_demo(self) -> None:
        """0.15.0-beta.6: Sluice starts again as the demo, at once (it said to type ``sluice --demo`` in a terminal)."""
        answer = QMessageBox.question(
            self,
            "Try the demo",
            "Sluice starts again as the demo: a full mixer with made-up sound that changes nothing on your computer and saves "
            "nothing.\n\nTo come back, close the demo and start Sluice again.",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        from . import reconnect

        self.shutdown()
        reconnect.restart_self(show_window=True, extra=("--demo",))

    def _snapshot(self) -> str:
        return json.dumps(self.engine.mixer.to_dict(), sort_keys=True)

    def _autosave(self) -> None:
        if self._closed or self.config_file is None or self._keep_settings_file:
            return
        snapshot = self._snapshot()
        if snapshot == self._saved_snapshot:
            return
        try:
            self.engine.save_config(self.config_file, backups=True)
            self._saved_snapshot = self._snapshot()
            log.debug("settings saved automatically")
        except OSError as exc:  # try again next time; do not interrupt someone who is mixing
            log.warning("automatic save failed: %s", exc)

    def save_settings(self) -> None:
        if self.config_file is None:
            self.say("Demo mode: settings are not saved.")
            return
        try:
            self.engine.save_config(self.config_file, backups=True)
        except OSError as exc:
            ui_dialog.warning(self, "Could not save settings", str(exc))
            return
        self._keep_settings_file = False
        self._saved_snapshot = self._snapshot()
        self.say(f"Settings saved to {self.config_file}.")

    def export_settings_to(self, path) -> None:
        self.engine.save_config(Path(path))
        self.say(f"Settings exported to {logs.short_path(path)}.")

    def export_settings(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export settings", str(Path.home() / "sluice-settings.json"), "Settings (*.json)"
        )
        if path:
            try:
                self.export_settings_to(path)
            except OSError as exc:
                ui_dialog.warning(self, "Could not export the settings", str(exc))

    def import_settings_from(self, path) -> None:
        """Check a settings file and make it the saved settings. It takes effect the next time Sluice starts."""
        import json
        import shutil

        if self.config_file is None:
            raise ValueError("Demo mode does not use saved settings.")
        try:
            data = json.loads(Path(path).read_text())
        except (OSError, ValueError) as exc:
            raise ValueError(f"That file could not be read as settings: {exc}") from exc
        if (
            not isinstance(data, dict)
            or not isinstance(data.get("channels"), list)
            or not data["channels"]
            or data.get("version") != Mixer.default().to_dict()["version"]
        ):
            raise ValueError("That file does not look like Sluice settings.")
        if self.config_file.exists():
            shutil.copy2(self.config_file, self.config_file.with_name("config.before-import.json"))
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, self.config_file)
        self._keep_settings_file = True
        self.say("Settings imported. Close Sluice and start it again to use them.")

    def import_settings(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import settings", str(Path.home()), "Settings (*.json)")
        if not path:
            return
        try:
            self.import_settings_from(path)
        except (ValueError, OSError) as exc:
            ui_dialog.warning(self, "Could not import the settings", str(exc))
            return
        ui_dialog.information(
            self,
            "Settings imported",
            "The settings are saved. Close Sluice and start it again to use them.\n\n"
            "Until then Sluice keeps what you have now, and it will not overwrite the imported file when you quit. "
            "Your previous settings were kept as config.before-import.json.",
        )

    def _fill_restore_menu(self) -> None:
        self.restore_menu.clear()
        backups = list_backups(self.config_file) if self.config_file is not None else []
        if not backups:
            self.restore_menu.addAction("No earlier versions yet").setEnabled(False)
            return
        for path in backups:
            try:
                when = time.strftime("%b %d, %I:%M %p", time.strptime(path.stem[len("config-") :][:15], "%Y%m%d-%H%M%S"))
                count = len(json.loads(path.read_text()).get("channels", []))
                label = f"{when}  ({count} channels)"
                if "-before-" in path.stem:  # 0.15.0: the copy made before a big update changed them
                    label += f"  \u00b7 before {path.stem.rsplit('-before-', 1)[1]}"
            except (OSError, ValueError):
                label = path.stem
            self.restore_menu.addAction(label, partial(self.restore_backup, path))

    def restore_backup(self, path, confirm: bool = True) -> None:
        if (
            confirm
            and ui_dialog.question(
                self,
                "Restore earlier settings",
                "Go back to these settings? Your current ones are kept as config.before-import.json.\n\n"
                "The change takes effect the next time Sluice starts.",
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        self._autosave()  # make sure what you have now is on disk first
        try:
            self.import_settings_from(path)
        except ValueError as exc:
            ui_dialog.warning(self, "Could not restore", str(exc))
            return
        self.say("Earlier settings restored. Close Sluice and start it again to use them.")

    def reset_settings(self) -> None:
        """Put the settings back to how a fresh Sluice starts. The current ones are kept; it takes effect at the next start."""
        import shutil

        if self.config_file is None:
            self.say("Demo mode: there are no saved settings to reset.")
            return
        ask = ui_dialog.question(
            self,
            "Reset all settings",
            "Put every setting back to how a fresh Sluice starts?\n\nThat means the default channels, levels, effects, look "
            "and options. Your effect presets and controller assignments are kept.\n\nYour current settings are kept as "
            "config.before-reset.json, and the change takes effect the next time Sluice starts.",
        )
        if ask != QMessageBox.StandardButton.Yes:
            return
        self._autosave()  # what you have now is on disk first, so the copy below is the latest
        try:
            if self.config_file.exists():
                shutil.copy2(self.config_file, self.config_file.with_name("config.before-reset.json"))
            Mixer.default().save(self.config_file)
        except OSError as exc:
            ui_dialog.warning(self, "Could not reset the settings", str(exc))
            return
        self._keep_settings_file = True  # quitting must not write the old settings back over the fresh ones
        self.say(
            "Settings reset. Close Sluice and start it again to use them. Your old settings are in config.before-reset.json."
        )

    def open_from_tray(self) -> None:
        """0.15.0-beta.10: the window opened from the tray (its menu, a click, or the On Air panel): also looks for a new version
        when the last look was 15 minutes or more ago."""
        self._daily_check(gap=FRONT_LOOK_SECONDS)
        self.bring_to_front()

    def bring_to_front(self) -> None:
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()

    def _refresh_file_menu(self) -> None:
        from . import launcher

        self.launcher_action.setChecked(launcher.is_installed())
        self._refresh_background_menu()

    def set_close_action(self, mode: str) -> None:
        self.engine.mixer.close_action = mode
        if CLOSE_HINT not in self.engine.mixer.hints_seen:
            self.engine.mixer.hints_seen.append(CLOSE_HINT)  # they know the choice exists: no need for the first-close question
        self._update_tray()
        if mode == "quit":
            self.say("Closing the window will quit Sluice.")
        elif mode == "tray" and not self.tray_active:
            self.say(
                "No system tray was found on this desktop, so closing the window will minimize it to the taskbar instead. "
                "Use ☰ > Quit (Ctrl+Q) to exit."
            )
        elif mode == "tray":
            self.say(
                "Closing or minimizing the window will keep Sluice running in the system tray. Click its icon to bring "
                "the window back; right-click it for Quit."
            )
        else:
            self.say("Closing the window will keep Sluice running, minimized to the taskbar. Use ☰ > Quit (Ctrl+Q) to exit.")

    # ---------------------------------------------------------------- outside control
    def attach_controls(self, controls) -> None:
        self.controls = controls
        action = QAction("&MIDI controllers and Stream Deck\u2026", self.settings_menu)
        action.triggered.connect(lambda _checked=False: controls.show_dialog())
        self.settings_menu.insertAction(self.controllers_separator, action)
        self.controllers_heading.setVisible(True)

    def sync_from_model(self) -> None:
        """Show the model's current values (after something other than the mouse changed them)."""
        for strip in self.strips:
            strip.sync_from_model()
        for strip in self.mix_strips:
            strip.sync_from_model()
        for mix_id, action in getattr(self, "limiter_actions", {}).items():  # 0.15.0-beta.6: the switches in Settings › Audio
            mix = self.engine.mixer.mix(mix_id)
            if mix is not None:
                action.setChecked(bool(mix.limiter))
        console = getattr(self, "console", None)
        if console is not None:
            console.sync()
        self._show_mic_state()  # a controller or `sluice ctl mic-mute` may have changed it
        self._refresh_tray_icon()
        self._sync_tray_timer()

    # ---------------------------------------------------------------- channels
    def rebuild_channels(self) -> None:
        # 0.14.0-beta.2: only the hidden channel cards are replaced here. (beta.1 also deleted the hidden Listen and Broadcast cards,
        # which were still used: after adding or removing a channel every dial froze and Hear Broadcast failed.)
        for strip in getattr(self, "strips", []):
            strip.hide()
            strip.deleteLater()
        self.first_run = None
        self.strips = [ChannelStrip(c, self.engine, self, rows=False) for c in self.engine.mixer.channels]
        for strip in self.strips:
            if strip.parent() is None:
                strip.setParent(self)
            strip.hide()
            strip.refresh_sources()
        console = getattr(self, "console", None)
        if console is not None:
            console.rebuild()
        self._update_first_run()

    def commit_tile_order(self, order: list) -> None:
        """Keep the channel order a dragged tile left (it is saved with the settings)."""
        rank = {channel_id: i for i, channel_id in enumerate(order)}
        mixer = self.engine.mixer
        if [c.id for c in mixer.channels] == order:
            return
        mixer.channels.sort(key=lambda c: rank.get(c.id, len(rank)))
        self.strips.sort(key=lambda s: rank.get(s.channel.id, len(rank)))
        self.say("Channel order changed.")

    def move_tile(self, channel_id: str, delta: int) -> None:
        """Move a channel one place earlier or later (the tile's menu: the keyboard way to do what dragging does)."""
        ids = [c.id for c in self.engine.mixer.channels]
        if channel_id not in ids:
            return
        index = ids.index(channel_id)
        target = max(0, min(len(ids) - 1, index + delta))
        if target == index:
            return
        ids.insert(target, ids.pop(index))
        self.commit_tile_order(ids)
        self.rebuild_channels()
        strip = next((s for s in self.strips if s.channel.id == channel_id), None)
        if strip is not None:
            strip.setFocus(Qt.FocusReason.OtherFocusReason)

    def add_channel(self) -> None:
        text, ok = QInputDialog.getText(self, "New channel", "Name (for example Game, Music, Browser):")
        if not ok:
            return
        name, problem = self.channel_name(text)
        if problem:
            self.say(problem)
            return
        channel = self.engine.add_channel(name)
        self.rebuild_channels()
        cut = " (the name was shortened to 24 characters)" if len(text.strip()) > len(name) else ""
        self.say(f"Channel \u201c{channel.label}\u201d added{cut}. Use + Add app or device on its card to put apps on it.")

    def move_app(self, key: str, channel_id: Optional[str], new_channel: bool = False) -> None:
        """0.15.0-beta.6: put an app on a channel (dragged onto a card, or Move to in a chip's menu): ``channel_id`` None (or
        the Desktop channel) takes it off its channel; ``new_channel`` makes a channel named after the app first. Says so, and
        the change can be undone from the list of changes."""
        engine = self.engine
        mixer = engine.mixer
        label = engine.app_label(key)
        old = next((c.id for c in mixer.channels if key in c.apps), None)
        if new_channel:
            name = label.strip()[:24].strip() or "App"
            base, n = name, 2
            while self.channel_name(name)[1]:
                name = f"{base[:21]} {n}"
                n += 1
            channel = engine.add_channel(name)
            if self._is_obs_app(key):
                # 0.15.0-beta.9: OBS's own sound (its audio monitoring) starts muted in Broadcast: OBS has it already, so a
                # stream that records Broadcast would get it twice. You still hear it (Listen).
                engine.set_mute(channel.id, STREAM, True)
            self.rebuild_channels()
            channel_id = channel.id
        target = next((c for c in mixer.channels if c.id == channel_id), None) if channel_id else None
        if target is not None and getattr(target, "is_desktop", False):
            channel_id, target = None, None
        if channel_id == old:
            return
        engine.assign_app(key, channel_id)
        self.refresh_sources()
        where = target.label if target is not None else "Desktop"
        text = f"{label} moved to {where}"
        if new_channel and target is not None and self._is_obs_app(key):
            text += " (muted in Broadcast: OBS has its own sound already)"

        def undo(key=key, old=old) -> None:
            if old is None or any(c.id == old for c in self.engine.mixer.channels):
                self.engine.assign_app(key, old)
                self.refresh_sources()

        self.changes.add(text, undo, "move")
        self.say(text + ". Undo is in the top bar's list of changes.")
        self.update_needs()

    # ------------------------------------------------------------------------------------------------ 0.15.0-beta.10: OBS
    def _obs_changed(self) -> None:
        """The connection to OBS or something it knows changed: the cards, the On Air button, Needs a look and the set-up
        page follow."""
        state = self.engine.obs
        text = "\u25cf  Live" if state.streaming else "\u25cf  Recording" if state.recording else "On Air"
        if self.on_air_button.text() != text:
            self.on_air_button.setText(text)
            self.on_air_button.setProperty("live", "stream" if state.streaming else "record" if state.recording else "")
            self.on_air_button.style().unpolish(self.on_air_button)
            self.on_air_button.style().polish(self.on_air_button)
            self.on_air_button.setToolTip(
                ("OBS is streaming. " if state.streaming else "OBS is recording. " if state.recording else "")
                + "Open the On Air panel: your mic, what OBS hears and Mute stream, in a small window (Ctrl+Shift+O)"
            )
        console = getattr(self, "console", None)
        if console is not None:
            console.sync()
        self.update_needs()
        settings = getattr(self, "settings_window", None)
        page = getattr(settings, "apps_page", None) if settings is not None and settings.isVisible() else None
        if page is not None and page.isVisible():
            page.refresh()

    def _obs_monitored(self, name: str) -> None:
        """Sluice set a source in OBS to Monitor and Output by itself: say so, with Undo."""
        text = f"\u201c{name}\u201d in OBS set to Monitor and Output, so that you hear it"
        self.changes.add(text, lambda n=name: self.obs.set_monitor(n, False), "obs")
        self.say(text + ". Undo is in the top bar's list of changes.")
        self.update_needs()

    def open_obs_sources(self) -> None:
        from .ui_obs import ObsSourcesDialog

        if self.obs_sources_dialog is None:
            self.obs_sources_dialog = ObsSourcesDialog(self.obs, self)
        self.obs_sources_dialog.show()
        self.obs_sources_dialog.raise_()
        self.obs_sources_dialog.activateWindow()

    def set_obs_connect(self, on: bool) -> None:
        self.engine.mixer.obs_connect = bool(on)
        self.save_settings()
        self.obs.poke()
        self.say("Sluice connects to OBS when OBS is open." if on else "Sluice no longer connects to OBS.")

    def obs_missing_channels(self) -> list:
        """The channels OBS could record and does not, while it records the others one by one: each has its own device
        ("Sluice: Music for OBS") and is in Broadcast. Not the channels that carry OBS's own sound."""
        return self.engine.obs_missing_channels()

    def add_missing_to_obs(self) -> None:
        """Set up your apps › OBS › Add them to OBS: after asking, a source in OBS's current scene for each channel OBS does
        not record."""
        channels = self.obs_missing_channels()
        if not channels or not self.engine.obs.connected:
            return
        names = ", ".join(c.label for c in channels)
        scene = self.engine.obs.scene
        answer = ui_dialog.question(
            self,
            "Add channels to OBS?",
            f"OBS will get a new audio source for each of: {names}. They go into the scene OBS is showing now"
            + (f" (\u201c{scene}\u201d)" if scene else "")
            + ", named \u201cSluice: \u2026\u201d. You can remove or move them in OBS at any time.",
        )
        if answer != ui_dialog.Button.Yes:
            return

        def done(added: list, failed: list) -> None:
            if added:
                self.say(f"Added to OBS: {', '.join(added)}." + (f" OBS refused: {', '.join(failed)}." if failed else ""))
            else:
                self.say("OBS did not add them. Add an Audio Input Capture in OBS for each and choose its Sluice device.")
            self._obs_changed()

        self.obs.add_channels(channels, done)

    def _is_obs_app(self, key: str) -> bool:
        from . import autoroute

        names = {str(key).lower(), self.engine.app_label(key).lower()}
        return not names.isdisjoint(autoroute.RECORDERS) or doubled.friendly(str(key)) == "OBS"

    def make_obs_channel(self) -> None:
        """0.15.0-beta.9 (Set up your apps › OBS › Give OBS a channel): what OBS itself plays (a source set to Monitor and
        Output) goes on a channel of its own, muted in Broadcast (OBS has that sound already), so its Listen dial sets how
        loud you hear it."""
        streams = self.engine.obs_streams()
        if not streams:
            self.say("OBS is not playing anything now. Set a source to Monitor and Output in OBS, then try again.")
            return
        self.move_app(streams[0].key, None, new_channel=True)

    def mute_obs_in_broadcast(self, channel_id: str) -> None:
        """Mute one of OBS's own channels in Broadcast (the fix in Needs a look and on the OBS card), with Undo."""
        engine = self.engine
        channel = next((c for c in engine.mixer.channels if c.id == channel_id), None)
        if channel is None or channel.mutes.get(STREAM):
            return
        engine.set_mute(channel_id, STREAM, True)
        self.refresh_sources()
        text = f"{channel.label} muted in Broadcast"

        def undo(channel_id=channel_id) -> None:
            if any(c.id == channel_id for c in self.engine.mixer.channels):
                self.engine.set_mute(channel_id, STREAM, False)
                self.refresh_sources()
                self.update_needs()

        self.changes.add(text, undo, "obs")
        self.say(text + ": your stream gets that sound from OBS itself. Undo is in the top bar's list of changes.")
        self.update_needs()

    def _ignore_need(self, key: str) -> None:
        if key not in self.engine.mixer.hints_seen:
            self.engine.mixer.hints_seen.append(key)

    def channel_name(self, text: str, renaming: Optional[str] = None) -> tuple:
        """0.13.1-beta.3: (the name as it will be kept, what is wrong with it or ""). A name is cut to 24 characters, and two
        channels (or a channel and a mix) cannot share one: their devices would have the same name in OBS."""
        name = (text or "").strip()[:24].strip()
        if not name:
            return "", "A channel needs a name."
        mixer = self.engine.mixer
        taken = {c.label.casefold() for c in mixer.channels if c.id != renaming} | {m.label.casefold() for m in mixer.mixes}
        if name.casefold() in taken:
            return name, (
                f"There is already a \u201c{name}\u201d. Choose another name: two with the same name would look the same in OBS."
            )
        return name, ""

    def remove_channel(self, channel_id: str) -> None:
        self.engine.remove_channel(channel_id)
        self.rebuild_channels()
        self._refresh_apps()

    def even_sources(self) -> None:
        """0.12.0: the lists of sources are as tall as the longest one needs (one chip at least, two before they scroll), the same
        on every card, so the cards in a row stay the same height and short lists leave no empty band."""
        cards = [s for s in self.strips if not s.rows and hasattr(s, "sources_needed")]
        if cards:
            height = max(s.sources_needed() for s in cards)
            for strip in cards:
                strip.set_sources_height(height)

    def refresh_sources(self) -> None:
        for strip in self.strips:
            strip.refresh_sources()
        self._refresh_apps()
        console = getattr(self, "console", None)
        if console is not None:
            console.refresh_sources()
        self._update_first_run()

    # ----------------------------------------------------------------- devices
    def repopulate_devices(self) -> None:
        for strip in self.mix_strips:
            strip.populate_devices()

    def _on_popup(self) -> None:
        self.engine.refresh_devices()
        self.repopulate_devices()

    # ------------------------------------------------------------------ timers
    def _update_meters(self) -> None:
        if "first meter" not in efficiency.STARTUP and efficiency.STARTUP and "started in the tray" not in efficiency.STARTUP:
            efficiency.startup_mark("first meter")
            log.info("start-up (seconds after the process started): %s", efficiency.startup_line(efficiency.STARTUP))
        levels = self.engine.sample_levels(reader="window")
        # 0.14.0-beta.2: the old channel and mix cards are hidden, so their meters are no longer fed (60 times a second, for nothing)
        console = getattr(self, "console", None)
        if console is not None and console.isVisible():
            console.push(levels)
            if self.first_run is not None and self.first_run.isVisible():  # 0.15.0-beta.6: the welcome screen's mic bar
                self.first_run.push(levels)
        self.tracker.meter_tick()
        now = time.monotonic()
        if now - getattr(self, "_tray_looked", 0.0) >= 0.2:  # 0.12.4: the tray needs a look 5 times a second, not 60
            self._tray_looked = now
            self._refresh_tray_icon()

    def _begin_reconnect(self) -> None:
        from . import reconnect

        self._reconnecting = True
        self._reconnect_waited = 0.0
        self.say("The audio server (PipeWire) stopped. Waiting for it to come back: Sluice will then restart itself.")
        self._reconnect_timer = QTimer(self)
        self._reconnect_timer.setInterval(int(reconnect.POLL_SECONDS * 1000))
        self._reconnect_timer.timeout.connect(self._try_reconnect)
        self._reconnect_timer.start()

    def _try_reconnect(self) -> None:
        from . import reconnect

        self._reconnect_waited += reconnect.POLL_SECONDS
        if reconnect.server_is_back():
            self._reconnect_timer.stop()
            self.shutdown()  # saves the settings first
            reconnect.restart_self()
        elif self._reconnect_waited > reconnect.GIVE_UP_SECONDS:
            self._reconnect_timer.stop()
            self.say("The audio server did not come back. Start the audio server, then restart Sluice.")

    def _tick_engine(self) -> None:
        if self.engine.server_lost and not self._reconnecting and not self._closed:
            self._begin_reconnect()
        logs.heartbeat()
        self.tracker.sample()
        self.tracker.maybe_write()
        changed = self.engine.tick()
        if "devices" in changed:
            self.repopulate_devices()
            console = getattr(self, "console", None)
            if console is not None:
                console.you.sync()  # 0.15.0: "Mic unplugged" shows (and goes) as the microphone comes and goes
        if changed:
            self.refresh_sources()
        errors = self.engine.take_errors()
        if errors:
            self.status_label.setText(errors[-1])
        for notice in self.engine.take_notices():
            self.status_label.setText(notice)
        for text, token in self.engine.take_auto_notices():
            self.offer_undo(text, token)
        text = self.engine.dropout_text()
        if text != self.perf_label.text():  # the tooltip explains the number, so it only changes when the number does
            self._show_perf()
        self._update_buffer_offer()
        self._update_raw_mic()
        if getattr(self, "_notify_pending", None) is not None:
            self._maybe_notify_update()

    def _update_raw_mic(self) -> None:
        """0.15.0: the warnings, in the top bar. 0.15.0-beta.6: as the "needs a look" button."""
        self.update_needs()
        console = getattr(self, "console", None)
        if console is not None:
            console.you.update_warning()
            recorded = tuple(sorted((k, tuple(v)) for k, v in (getattr(self.engine, "recorded", {}) or {}).items()))
            if recorded != getattr(self, "_recorded_shown", None):
                self._recorded_shown = recorded
                console.you.update_recorders()
                for card in console.cards:
                    card.refresh_badge()

    # ------------------------------------------------------------------- 0.15.0-beta.6: needs a look
    def retired_plugins(self) -> list:
        """0.15.0-beta.13: [(channel label, plugin name)] of the VST3 plugins taken off channels (kept in the settings file)."""
        mixer = self.engine.mixer
        labels = {c.id: c.label for c in mixer.channels}
        found = []
        for cid, entry in mixer.retired_effects:
            name = entry.get("name") if isinstance(entry.get("name"), str) else ""
            path = entry.get("path") if isinstance(entry.get("path"), str) else ""
            found.append((labels.get(cid, cid), (name or path.rsplit("/", 1)[-1] or "a VST3 plugin")[:80]))
        return found

    def _ignore_hint(self, key: str) -> None:
        if key not in self.engine.mixer.hints_seen:
            self.engine.mixer.hints_seen.append(key)

    def open_effects_for_mic(self) -> None:
        strip = self.console.you._mic_strip()
        if strip is not None:
            self.console.open_effects(strip)

    def needs_items(self) -> list:
        """Everything that needs a look now, each in the short form (ui_needs.Item)."""
        from . import health
        from .ui_needs import Item

        engine = self.engine
        items = []
        for key, text in list(engine.raw_mic.items()):
            title, line = engine.warning_brief(key)
            app = doubled.app_of(key)
            if key.endswith(doubled.MISSING_KEY):
                name = doubled.friendly(app)
                actions = [(f"Send all channels to {name}", lambda: self._send_all_to_obs())]
            elif key.endswith(doubled.UNRECORDED_KEY):
                info = engine.raw_info.get(key)
                first = info[2][0][0] if info and info[2] and isinstance(info[2][0], tuple) else ""
                actions = [("Copy name", lambda n=first: self._copy_text(n))] if first else []
                actions.append(("How to fix", lambda: self.open_app_setup()))
            else:
                actions = [("How to fix", lambda: self.open_app_setup())]
            items.append(
                Item(
                    key,
                    title,
                    line,
                    text,
                    actions,
                    ignore=lambda k=key: self.engine.dismiss_raw_mic(k),
                    tone="danger" if key.endswith(doubled.LOOP_KEY) else "warn",
                )
            )
        state = engine.health_state()
        if state != "ok" and "crackles" not in engine.mixer.hints_seen:
            rate = int(engine.io.sample_rate or 48000)
            offer = engine.delay_offer()
            actions = []
            if offer is not None and offer > int(engine.io.blocksize):
                actions.append((f"Fix: {health.delay_text(offer, rate)}", lambda f=offer: self.apply_delay(f)))
            actions.append(("Details", lambda: self.open_health()))
            items.append(
                Item(
                    "crackles",
                    "Audio is crackling" if state == "crackle" else "Audio keeps breaking up",
                    "Sound is breaking up. A little more delay fixes it."
                    if actions[0][0].startswith("Fix")
                    else "Sound is breaking up, and the delay is already at its largest.",
                    "Crackles are moments the audio system could not keep up. They can come from Sluice or from any other "
                    "program or device. More delay gives the audio system more room; under 20 ms nobody notices the delay. "
                    "If they keep coming at the largest delay, the bug report shows what was going on.",
                    actions,
                    ignore=lambda: self._ignore_crackles(),
                    tone="danger" if state == "bad" else "warn",
                )
            )
        retired = self.retired_plugins()
        if retired and "vst3-retired" not in engine.mixer.hints_seen:  # 0.15.0-beta.13
            names = ", ".join(f"\u201c{name}\u201d on {label}" for label, name in retired[:6])
            if len(retired) > 6:
                names += f" and {len(retired) - 6} more"
            items.append(
                Item(
                    "vst3-retired",
                    "A plugin was taken off" if len(retired) == 1 else f"{len(retired)} plugins were taken off",
                    f"Sluice no longer loads VST3 plugins: {names}.",
                    "Since this version Sluice runs only its own built-in effects (they run in its audio engine, and a "
                    "plugin that crashed took your sound with it). Your other effects and settings are as they were, and "
                    "the plugin's saved settings are still in Sluice's settings file, so going back a version brings it "
                    "back. The De-esser and the Noise Reducer's AI kind are new built-in effects in this version.",
                    [("Open Effects", lambda: self.open_effects_for_mic())],
                    ignore=lambda: self._ignore_hint("vst3-retired"),
                    tone="warn",
                )
            )
        for channel in engine.obs_in_broadcast():  # 0.15.0-beta.9
            key = f"obsloop:{channel.id}"
            if key in engine.mixer.hints_seen:
                continue
            items.append(
                Item(
                    key,
                    f"{channel.label} is in Broadcast",
                    "Your stream would get OBS's sound twice. Mute it in Broadcast: you still hear it.",
                    f"{channel.label} carries what OBS itself plays (a source set to Monitor and Output, so that you can "
                    "hear it). OBS already sends that sound to your stream. In Broadcast it reaches the stream a second "
                    "time when OBS records Sluice: Broadcast, and Hear my stream plays it to you twice. Muted in "
                    "Broadcast, you still hear it through Listen.",
                    [("Mute in Broadcast", lambda c=channel.id: self.mute_obs_in_broadcast(c))],
                    ignore=lambda k=key: self._ignore_need(k),
                    tone="warn",
                )
            )
        items.extend(self._reconnect_items())
        return items

    def _reconnect_items(self) -> list:
        """0.15.0-beta.6: an OBS capture still on the wrong device after Sluice started again (item filled in by the engine)."""
        from .ui_needs import Item

        out = []
        for index, (app, wanted, now_on) in list(getattr(self.engine, "lost_captures", {}).items()):
            name = doubled.friendly(app)
            what = wanted.replace("Sluice: ", "")
            out.append(
                Item(
                    f"lost:{index}",
                    f"{name} lost {what}",
                    f"{name} records {now_on or 'nothing'} instead, so your stream is missing {what}.",
                    f"After Sluice started again, {name}'s source for {wanted} did not come back by itself. Reconnect puts it "
                    f"back on {wanted}; picking the device again in {name} does the same.",
                    [("Reconnect", lambda i=index: self._reconnect(i))],
                )
            )
        return out

    def _reconnect(self, index: int) -> None:
        done = self.engine.reconnect_capture(index)
        self.say(done)

    def update_needs(self) -> None:
        items = self.needs_items()
        count = len(items)
        warn = count > 0
        shown = str(count) if count <= 9 else "9+"  # (the button keeps one width: beta.8)
        text = f"\u25b2  {shown} need{'s' if count == 1 else ''} a look" if warn else "\u25cf  All good"
        if not self._needs_width_set:
            self.needs_button.ensurePolished()
            metrics = self.needs_button.fontMetrics()
            longest = max(metrics.horizontalAdvance(t) for t in ("\u25b2  9+ need a look", "\u25cf  All good"))
            self.needs_button.setFixedWidth(longest + 30)
            self._needs_width_set = True
        if text != self.needs_button.text() or self.needs_button.property("warn") != warn:
            self.needs_button.setText(text)
            self.needs_button.setProperty("warn", warn)
            self.needs_button.style().unpolish(self.needs_button)
            self.needs_button.style().polish(self.needs_button)
        tip = "\n".join(f"{i.title}: {i.line}" for i in items) if items else "Nothing needs a look."
        changes = len(self.changes.items)
        if changes:
            tip += f"\n{changes} recent change{'s' if changes != 1 else ''} you can undo."
        tip += "\nClick to open."
        if tip != self.needs_button.toolTip():  # (0.15.0-beta.8: only when it changed; this runs twice a second)
            self.needs_button.setToolTip(tip)
            self.needs_button.setAccessibleName(text.replace("\u25b2", "").replace("\u25cf", "").strip())
        if self.needs_panel is not None and self.needs_panel.isVisible():
            self.needs_panel.refresh()

    def _on_air_from_button(self) -> None:
        button = self.on_air_button
        self.toggle_on_air_panel(button.mapToGlobal(button.rect().center()), source="top bar")

    def show_needs(self) -> None:
        from .ui_needs import NeedsPanel

        if self.needs_panel is None:
            self.needs_panel = NeedsPanel(self)
        self.needs_panel.refresh(force=True)
        self.needs_panel.show()
        self.needs_panel.raise_()
        self.needs_panel.activateWindow()

    def open_health(self) -> None:
        console = getattr(self, "console", None)
        if console is not None:
            console.you.health.open_details()

    def _ignore_crackles(self) -> None:
        if "crackles" not in self.engine.mixer.hints_seen:
            self.engine.mixer.hints_seen.append("crackles")

    def _copy_text(self, text: str) -> None:
        QApplication.clipboard().setText(text)
        self.say(f"Copied “{text}”.")

    def _send_all_to_obs(self) -> None:
        self.engine.set_obs_desktop_auto(True)
        self.say("OBS gets all your channels now. Turn it off in Settings › Set up your apps.")

    def apply_delay(self, frames: int) -> None:
        """A fix from Audio health or needs a look: set the delay, with Undo in the list of changes."""
        from . import health

        old = int(self.engine.mixer.buffer_frames)
        if frames == old:
            return
        rate = int(self.engine.io.sample_rate or 48000)
        self.set_buffer(frames)
        text = f"Delay {health.delay_text(old, rate)} → {health.delay_text(frames, rate)}"
        self.changes.add(text, lambda: self.set_buffer(old), "delay")
        self.say(text + ". Undo it in the top bar's list of changes.")
        self.update_needs()

    def show_raw_mic(self) -> None:
        """0.15.0-beta.6: the warnings are in the "needs a look" panel (this opened a dialog)."""
        self.show_needs()

    def _update_buffer_offer(self) -> None:
        """0.15.0-beta.6: the Audio health panel's Fix button does this now (the status bar's "Try a larger buffer" is gone)."""
        self.buffer_offer.hide()
        console = getattr(self, "console", None)
        if console is not None:
            console.you.health.refresh()

    def offer_undo(self, text: str, token: str) -> None:
        """Say what Sluice set up in another app; 0.15.0-beta.6: its Undo is in the list of changes for the whole session (it
        was a status-bar button for 30 seconds)."""
        self.status_label.setText(text + " Undo is in the top bar's list of changes.")
        self.changes.add(text, lambda t=token: self._undo_token_now(t), "auto")
        self.update_needs()

    def undo_auto(self) -> None:
        """Undo the newest change Sluice made in another app."""
        for change in list(self.changes.items):
            if change.kind == "auto":
                self.changes.undo(change)
                self.update_needs()
                return

    def _undo_token_now(self, token: str) -> None:
        if token:
            self.engine.undo_auto(token)
            app = token.partition(":")[2]
            self.say(
                f"Done: {app}'s Desktop Audio is Sluice: Desktop again. Turn it back on in Settings › Set up your apps."
                if token.startswith("obs:")
                else f"Done: {app} records the microphone it chose again, and Sluice leaves it alone."
            )
            refresh = getattr(getattr(self, "settings_window", None), "refresh", None)
            if refresh is not None and self.settings_window.isVisible():
                refresh()

    def accept_buffer_offer(self) -> None:
        bigger = self.engine.larger_buffer_offer()
        if bigger is not None:
            self.set_buffer(bigger)
            self._refresh_buffer_menu()
        self._update_buffer_offer()

    # ------------------------------------------------------------------- help
    def say(self, text: str) -> None:
        self.status_label.setText(text)

    def hint_missing_part(self, key: str) -> bool:
        """0.12.0: the moment an optional part would be used (KDE widgets, VST3) and it is missing, say so once, with
        where to find the command that installs it. Returns whether the hint was shown."""
        from . import setup_check

        seen = self.engine.mixer.hints_seen
        tag = f"setup-{key}"
        if tag in seen or key not in setup_check.BY_KEY:
            return False
        result = setup_check.check(setup_check.BY_KEY[key])
        if not result.missing:
            return False
        seen.append(tag)
        self.say(f"{result.part.name} is missing: {result.reason}. Settings > Setup check has the command that installs it.")
        return True

    def show_about(self) -> None:
        import platform

        from PySide6 import __version__ as pyside_version

        QMessageBox.about(
            self,
            "About Sluice",
            f"<b>Sluice {__version__}</b><br>An open-source virtual audio mixer for PipeWire.<br><br>"
            f"License: GPL-3.0-or-later<br>Python {platform.python_version()}, PySide6 {pyside_version}<br>"
            f"Log: {logs.short_path(logs.log_path())}<br><br>"
            f'<a href="{PROJECT_URL}">Project page</a> &nbsp;·&nbsp; <a href="{DISCORD_URL}">Join the Discord</a>'
            "<br><br>To report a problem, use Help (?) › Report a problem: it shows what the report holds first.",
        )

    def check_for_updates(self) -> None:
        self.say("Checking for updates\u2026")
        check = self._update_check

        def work() -> None:
            self._update_bridge.done.emit(check(__version__, channel=self.engine.mixer.update_channel))

        threading.Thread(target=work, name="sluice-update-check", daemon=True).start()

    # -------------------------------------------------------------- what's new
    def show_notes(
        self,
        title: str,
        heading: str,
        markdown: str,
        main_label: str = "",
        main_url: str = "",
        action=None,
        action_label: str = "",
        extra=None,
        close_label: str = "Close",
    ) -> None:
        from .ui_whatsnew import NotesDialog

        old = getattr(self, "_notes_dialog", None)
        if old is not None and not old.isVisible():  # 0.15.0-beta.3: the last one is let go (each kept ~1 MB for the session)
            old.deleteLater()
        self._notes_dialog = NotesDialog(
            title,
            heading,
            markdown,
            main_label,
            main_url,
            self,
            action=action,
            action_label=action_label,
            extra=extra,
            close_label=close_label,
        )
        self._notes_dialog.open()  # does not block: a start-up notice must never hold up the window

    def show_whats_new(self) -> None:
        notes = (
            whatsnew.notes_for(__version__)
            or "No release notes are included with this build. See the releases page for the list of changes."
        )
        self.show_notes(f"What's new in Sluice {__version__}", f"What's new in Sluice {__version__}", notes)

    def _maybe_show_whats_new(self) -> None:
        """Once after an update, when the window is really on screen (a start minimized at login waits until it is opened)."""
        if self._whats_new_done or self._closed or self.config_file is None:
            return
        if not self.isVisible() or self.isMinimized():
            return
        self._whats_new_done = True
        marker = whatsnew.read_marker(self.config_file)
        text = whatsnew.what_to_show(self._config_existed, marker, __version__)
        whatsnew.write_marker(self.config_file, __version__)
        memories = self._old_memories_to_offer()
        if text:  # 0.15.0: a new engine goes in by itself at start (engine_install.ensure), so nothing is offered here
            if text == whatsnew.HIGHLIGHTS_015:
                title = heading = "What's new in Sluice 0.15"
            else:
                title, heading = f"What's new in Sluice {__version__}", f"Sluice was updated to {__version__}. What's new:"
            if memories:
                self.engine.mixer.hints_seen.append("wpmemory")  # (offered here: not asked again)
                text += "\n\n---\n\n" + self._memories_words(memories)
                self.show_notes(title, heading, text, action=self.clean_old_memories, action_label="Clean up now")
            else:
                self.show_notes(title, heading, text)
        elif memories:
            QTimer.singleShot(1500, self.ask_about_old_memories)

    # ------------------------------------------------------------------ 0.15.0: WirePlumber's old memories, asked once
    def _old_memories_to_offer(self) -> list:
        if self.config_file is None or getattr(self.engine.io, "demo", False) or "wpmemory" in self.engine.mixer.hints_seen:
            return []
        from . import pipewire

        try:
            return pipewire.old_memories()
        except Exception as exc:  # never hold up the window over this
            log.info("could not read WirePlumber's memory: %s", exc)
            return []

    def _memories_words(self, memories: list) -> str:
        count = len(memories)
        return (
            f"WirePlumber still remembers {count} app{'s' if count != 1 else ''} on Sluice devices from before 0.15. "
            "Cleaning that up stops those apps from starting on a hidden device after Sluice quits. WirePlumber restarts "
            "for it: the sound pauses for a second. Asked once; nothing else is changed."
        )

    def ask_about_old_memories(self) -> None:
        memories = self._old_memories_to_offer()
        if not memories:
            return
        self.engine.mixer.hints_seen.append("wpmemory")
        box = ui_dialog.Message(self)
        box.setWindowTitle("Clean up old app routes")
        box.setText(self._memories_words(memories))
        clean = box.addButton("Clean up now", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Leave them", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is clean:
            self.clean_old_memories()

    def clean_old_memories(self) -> None:
        from . import pipewire

        if "wpmemory" not in self.engine.mixer.hints_seen:
            self.engine.mixer.hints_seen.append("wpmemory")
        count = len(pipewire.old_memories())
        problem = pipewire.clear_old_memories()
        if problem:
            self.say(f"The old app routes could not be cleaned up: {problem}.")
            log.warning("cleaning up WirePlumber's old memories: %s", problem)
        else:
            self.say(f"Cleaned up {count} old app route{'s' if count != 1 else ''}. WirePlumber started again.")
            log.info("removed %d old Sluice routes from WirePlumber's memory", count)

    def engine_rebuild_state(self) -> tuple:
        """(whether Settings > Updates can offer "Rebuild the audio engine", the line under it)."""
        from . import spectral

        root = update_install.install_root()
        last = update_install.last_rebuild()
        tail = ""
        if last is not None:
            tail = " Last try: " + ("it worked." if last["result"] == "ok" else f"{last['result']}.")
        from . import engine_install

        ready = engine_install.bundled_wheel() is not None
        buildable = root is not None and (root / "rust" / "sluice_dsp").is_dir() and bool(shutil.which("cargo"))
        if not ready and not buildable:
            return False, f"Engine {spectral.RUST_VERSION or 'missing'}. This copy has no engine to put in again.{tail}"
        return True, f"Engine {spectral.RUST_VERSION or 'missing'}. Put it in again if Sluice misbehaves.{tail}"

    def rebuild_engine(self) -> None:
        """Rebuild the Rust engine in the background (offered after an update that ships a newer one); say how it went."""
        root = update_install.install_root()
        if root is None:
            return
        self.say("Putting the audio engine in again\u2026 (Sluice keeps working)")
        bridge = self._update_bridge

        def work() -> None:
            from . import engine_install

            problem = engine_install.install(folder=root)
            update_install.remember_rebuild(problem)
            bridge.engine_rebuilt.emit(problem)

        threading.Thread(target=work, name="sluice-engine-rebuild", daemon=True).start()

    def _engine_rebuilt(self, problem: str) -> None:
        if problem:
            self.say(f"The audio engine could not be put in: {problem}.")
            return
        self.say("The audio engine was put in again. It is used once Sluice restarts.")
        # 0.13.1-beta.2: the status line alone was easy to miss (a beta report showed the old engine still running)
        box = ui_dialog.Message(self)
        box.setWindowTitle("Audio engine ready")
        box.setText("The audio engine was put in again. Sluice uses it once it restarts.")
        box.setInformativeText("Restart now? The sound stops for a moment, then everything comes back as it was.")
        self._rebuilt_restart = box.addButton("Restart now", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Later", QMessageBox.ButtonRole.RejectRole)
        self._rebuilt_box = box
        box.exec()
        if box.clickedButton() is self._rebuilt_restart:
            self.restart_for_buffer()  # (the same restart: settings saved, the window comes back)

    def _daily_check(self, at_start: bool = False, gap: Optional[float] = None) -> None:
        """At start and every hour (0.13.1 looked once a day, 0.15.0 every 6 hours), quietly, unless turned off; it never
        downloads: it shows the update pill, and a desktop notification once per version. 0.15.0-beta.10: with "Update
        automatically" on, the hourly look is the automatic update's (which downloads); ``gap`` is how long since the last
        look counts as long enough (opening the window from the tray uses 15 minutes)."""
        mixer = self.engine.mixer
        wait = UPDATE_LOOK_SECONDS if gap is None else gap
        if self._closed or self.config_file is None or (not at_start and time.time() - mixer.last_update_check < wait):
            return
        if mixer.auto_update:
            if not at_start:  # (at start, the automatic update has its own look)
                self._auto_update_again()
            return
        if not mixer.check_daily or self._pill_state in ("downloading", "ready"):
            return
        mixer.last_update_check = time.time()
        check, bridge = self._update_check, self._update_bridge

        def work() -> None:
            try:
                bridge.daily.emit(check(__version__, channel=mixer.update_channel))
            except Exception as exc:  # noqa: BLE001 - a daily look that fails says nothing; Check now says why
                log.info("the daily look for a new version failed: %s", exc)

        threading.Thread(target=work, name="sluice-daily-check", daemon=True).start()

    def _daily_result(self, result) -> None:
        if self._pill_state in ("downloading", "ready"):
            return  # (one is already coming or waiting)
        wanted = result.status == "available" and result.latest != self.engine.mixer.skipped_version
        self._show_update_pill(result if wanted else None)
        mixer = self.engine.mixer
        if wanted and mixer.update_notify and mixer.notified_version != result.latest:
            self._notify_pending = result
            self._maybe_notify_update()

    def obs_records(self) -> bool:
        """Whether OBS records something from Sluice now (a desktop notification would pop up on the stream)."""
        recorded = getattr(self.engine, "recorded", {}) or {}
        return any("OBS" in apps for apps in recorded.values())

    def _maybe_notify_update(self) -> None:
        """0.15.0: one desktop notification per new version; held back while OBS records, and shown once it stops."""
        result = getattr(self, "_notify_pending", None)
        if result is None or self._closed:
            return
        if self.obs_records():
            return  # (looked at again every engine tick)
        self._notify_pending = None
        self.engine.mixer.notified_version = result.latest
        text = (
            f"Sluice {result.latest} is available (you have {result.current}). Open Sluice and click Update to see what is new."
        )
        if self._tray is not None and self._tray.isVisible():
            self._tray.showMessage("Sluice update", text, icons.tray_icon("idle"), 8000)
        elif shutil.which("notify-send"):
            try:
                subprocess.Popen(
                    ["notify-send", "--app-name=Sluice", "--icon=sluice", "Sluice update", text],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except OSError as exc:
                log.info("could not show the update notification: %s", exc)

    def _show_update_pill(self, result) -> None:
        """An update is available (``result``), or none is (None)."""
        self._set_pill("available" if result is not None else "", result)

    def _set_pill(self, state: str, result=None, percent: int = 0) -> None:
        """0.15.0-beta.10: the pill's states: available ("Update to 1.2.3"), downloading ("Downloading 45%"), ready ("Restart
        to update"). The tray's dot and the On Air panel show the same."""
        if getattr(self, "update_pill", None) is None:
            return
        self._pill_state, self._pill_percent = state, percent
        if result is not None or not state:
            self._pill_result = result
        self._show_pill_state()
        self._refresh_tray_icon(force=True)
        panel = getattr(self, "_popover", None)
        if panel is not None and hasattr(panel, "sync_update"):
            panel.sync_update()

    def pill_words(self, short: bool = False) -> tuple:
        """(the pill's words, its tooltip) for its state; ``short`` for the compact bar and the On Air panel's line."""
        state, result = self._pill_state, self._pill_result
        latest = getattr(result, "latest", "") or getattr(self, "_staged_version", "")
        if state == "available":
            current = getattr(result, "current", __version__)
            return (
                "Update" if short else f"Update to {latest}",
                f"Sluice {latest} is available (you have {current}). Click to download it; right-click for what's new or to "
                "skip this version.",
            )
        if state == "downloading":
            return (f"{self._pill_percent}%" if short else f"Downloading {self._pill_percent}%", f"Downloading Sluice {latest}…")
        if state == "ready":
            return (
                "Restart" if short else "Restart to update",
                f"Sluice {latest} is downloaded and checked. Click to restart into it (your settings are saved first), or it "
                "is installed when you close Sluice.",
            )
        return "", ""

    def _show_pill_state(self) -> None:
        """The pill's words: in full when the bar has room for them, else short ("Update", "45%", "Restart"). In the compact
        bar the pill also stands in for the version beside it. (0.15.0-beta.10: in full, the bar needed 1109 px at 1000.)"""
        pill = getattr(self, "update_pill", None)
        if pill is None:
            return
        state, compact = self._pill_state, getattr(self, "_compact_bar", False)
        if hasattr(self, "version_chip"):
            self.version_chip.setVisible(not (state and compact))
        pill.setVisible(bool(state))
        text, tip = self.pill_words(short=compact)
        pill.setText(text)
        bar = getattr(self, "top_bar", None)
        if state and not compact and bar is not None:
            row = bar.layout()
            row.invalidate()
            if row.minimumSize().width() > bar.width():
                pill.setText(self.pill_words(short=True)[0])
        pill.setToolTip(tip)
        pill.setEnabled(state != "downloading")
        pill.setAccessibleName({"ready": "An update is ready: restart to update"}.get(state, "An update is available"))

    def _pill_clicked(self) -> None:
        if self._pill_state == "available" and self._pill_result is not None:
            self.update_from_pill(self._pill_result)
        elif self._pill_state == "ready":
            self.restart_into_update()

    def _pill_menu(self) -> None:
        """Right-click on the pill: What's new and Skip this version (not once it is downloaded), Restart now when ready."""
        from PySide6.QtWidgets import QMenu

        if not self._pill_state:
            return
        menu = QMenu(self)
        result = self._pill_result
        if result is not None:
            menu.addAction("What's new", lambda: self._show_update_result(result))
        if self._pill_state == "available" and result is not None:
            menu.addAction("Skip this version", lambda: self.skip_version(result.latest))
        if self._pill_state == "ready":
            menu.addAction("Restart now", self.restart_into_update)
        self._pill_menu_shown = menu  # (kept, and read by the tests)
        menu.popup(self.update_pill.mapToGlobal(self.update_pill.rect().bottomLeft()))

    def skip_version(self, version: str) -> None:
        """Update dialog > Skip this version: not offered again (the daily look and the pill); Check now still finds it."""
        self.engine.mixer.skipped_version = version
        self.save_settings()
        self._show_update_pill(None)
        self.say(f"Sluice {version} will not be offered again. A newer version will be.")

    def _show_update_result(self, result) -> None:
        if result.status == "available":
            self.say(f"Version {result.latest} is available (you have {result.current}).")
            problem = update_install.offer_problem(update_install.install_root(), result)
            notes = result.notes or "No release notes were published for this version."
            if problem:
                notes += f"\n\n---\n\n*Sluice cannot install this by itself: {problem}*"
            beta = update_check.is_prerelease(result.latest)
            heading = f"You have {result.current}."
            if update_check.is_prerelease(result.current) and self.engine.mixer.update_channel == "stable":
                heading = f"You're on beta {result.current}. This installs the newest normal version."
            self.show_notes(  # 0.13.1: the House Standard's update dialog
                f"Sluice {result.latest} is available" + (" (Beta)" if beta else ""),
                f"Sluice {result.latest} is available" + ("  \u00b7  Beta" if beta else "") + f"\n{heading}",
                notes,
                "Open download page" if result.page else "",
                result.page,
                action=None if problem else partial(self.start_update, result),
                action_label="Update now",
                extra=("Skip this version", partial(self.skip_version, result.latest)),
                close_label="Later",
            )
        elif result.status == "up_to_date":
            self.say(f"Sluice {result.current} is the latest version.")  # 0.12.2: said in the status line, no window to close
        elif result.status == "not_configured":
            self.say(f"Sluice {result.current}. Update checking is not set up yet.")
            ui_dialog.information(
                self,
                "Check for updates",
                f"You are running Sluice {result.current}.\n\nThis build has no download address to check yet. "
                "Until there is one, new versions arrive as a new zip file.",
            )
        else:
            self.say(f"Could not check for updates: {result.message}")
            ui_dialog.warning(self, "Could not check for updates", result.message or "Unknown error.")

    def save_report_to(self, path) -> None:
        written = report.write_report(Path(path))
        self.status_label.setText(
            f"Bug report saved to {logs.short_path(written)}. Your user name and computer name are replaced; look it over before sharing it."
        )

    def save_report(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Save bug report", str(Path.home() / report.default_name()), "Text files (*.txt)"
        )
        if path:
            try:
                self.save_report_to(path)
            except Exception as exc:  # a file problem, or something unexpected while building the report
                log.warning("could not save the bug report: %s", exc, exc_info=True)
                ui_dialog.warning(
                    self,
                    "Could not save the report",
                    f"The report could not be saved to:\n{path}\n\n{type(exc).__name__}: {exc}\n\n"
                    "Try another folder, or run  sluice --report  in a terminal. Details are in the log "
                    "(Settings > Advanced > Open folder).",
                )

    def mark_glitch(self) -> None:
        self.say(self.engine.mark_glitch())

    def open_log_folder(self) -> None:
        folder = logs.state_dir()
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    # ---------------------------------------------------------------- shutdown
    def shutdown(self) -> None:
        if self._closed:
            return
        self._closed = True
        from . import ui_meters

        ui_meters.FRAME_S = 1.0 / ui_meters.METER_FPS  # 0.12.4: the rate is shared; the next window starts from the usual one
        if report._window_source == self._report_info:
            report.set_window_source(None)
        self.obs.stop()
        from . import ui_hud

        ui_hud.release_backdrop(self.centralWidget())  # (the Clean look's background was made for this window)
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "colorSchemeChanged"):
            try:
                hints.colorSchemeChanged.disconnect(self._on_system_scheme_changed)
            except (RuntimeError, TypeError):
                pass
        if self._tray is not None:
            self._tray.hide()  # no ghost icon after Sluice is gone
        self.meter_timer.stop()
        self.tray_timer.stop()
        self.engine_timer.stop()
        self.autosave_timer.stop()
        self.desktop.close_all()  # they stay in the saved list and come back next time
        self.tracker.write()  # so `sluice --report` can show how this session went
        if efficiency.ACTIVE is self.tracker:
            efficiency.activate(None)
        if self.controls is not None:
            self.controls.close()
        self.engine.shutdown(save_to=None if self._keep_settings_file else self.config_file)
        if self.on_shut_down is not None:  # (the program's safety net: the process ends even if something holds it)
            self.on_shut_down()

    def _should_ask_close_choice(self, saving: bool) -> bool:
        """The first time the window is closed with the default setting (Quit), on a desktop with a system tray, ask once whether to
        quit or keep running in the tray, so nobody loses the mixer by accident or never learns the tray exists."""
        mixer = self.engine.mixer
        return (
            mixer.close_action == "quit"
            and CLOSE_HINT not in mixer.hints_seen
            and not self._quitting
            and not self._closed
            and not saving
            and self.config_file is not None
            and self.isVisible()
            and self._tray_possible()
        )

    def _ask_close_choice(self) -> bool:
        """Ask what closing should do. True: carry on closing (the setting is now what they chose, or a quit this once); False: stay."""
        box = ui_dialog.Message(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Close Sluice?")
        box.setText("Quit Sluice, or keep it running in the system tray?")
        box.setInformativeText(
            "In the tray the mixer keeps working while the window is out of the way, and you can mute your microphone "
            "from the tray icon. You can change this any time in Settings > General."
        )
        tray = box.addButton("Keep running in the tray", QMessageBox.ButtonRole.AcceptRole)
        quit_button = box.addButton("Quit Sluice", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        remember = QCheckBox("Do not ask again when I choose Quit")
        box.setCheckBox(remember)
        box.setDefaultButton(tray)
        box.exec()
        clicked = box.clickedButton()
        if clicked is tray:
            self.set_close_action("tray")  # remembered: closing now keeps it running in the tray from here on
            return True
        if clicked is quit_button:
            if remember.isChecked():
                self.set_close_action("quit")  # remembered: the question never comes again
            return True
        return False

    def closeEvent(self, event) -> None:
        from PySide6.QtGui import QGuiApplication

        app = QGuiApplication.instance()
        saving = bool(app is not None and app.isSavingSession())  # True during a logout or shutdown: always let it close
        if self._should_ask_close_choice(saving) and not self._ask_close_choice():
            event.ignore()  # they cancelled: the window stays
            return
        if self.engine.mixer.close_action in ("minimize", "tray") and not self._quitting and not self._closed and not saving:
            event.ignore()
            if self.tray_active and self.engine.mixer.close_action == "tray":  # (beta.8: the icon is there in both cases)
                self.hide()
                self.say("Sluice is still running in the system tray.")
            else:
                self.showMinimized()
                self.say("Sluice is still running. Click it in the taskbar to bring it back, or use ☰ > Quit (Ctrl+Q).")
            return
        self.shutdown()
        event.accept()
        # 0.12.1: end the program now. Qt ends it by itself only when the last *visible* window closes, and a window hidden in
        # the tray is not visible: quitting from the tray left a process with no window and no audio, holding Sluice's lock.
        app = QGuiApplication.instance()
        from PySide6.QtCore import QThread

        if app is not None and not saving and QThread.currentThread().loopLevel() > 0:  # (only inside the program's event loop)
            for other in QApplication.topLevelWidgets():
                if other is not self and other.isVisible():
                    other.close()
            app.quit()

    # Nobody can see the meters while the window is hidden or minimised, so they stop (and cost nothing).
    def _set_meters_running(self, on: bool) -> None:
        if self._closed:
            return
        if on and not self.meter_timer.isActive():
            self.meter_timer.start(self._meter_interval())
        elif not on and self.meter_timer.isActive():
            self.meter_timer.stop()
        self._window_state_changed()

    def _meter_interval(self) -> int:
        """0.14.0-beta.2: 33 ms (30 a second) while this window is the one in use, 66 ms while another window is. The console's dials
        draw at most 15 times a second and the mic ring 20, so the 60 a second of before woke the app twice as often for nothing."""
        slow = self.isVisible() and not self.isActiveWindow()
        self._meter_slow = 2.0 if slow else 1.0
        from . import ui_meters

        ui_meters.FRAME_S = (2.0 if slow else 1.0) / ui_meters.METER_FPS
        from . import ui_hud

        base = ui_hud.meter_ms()  # 0.14.0-beta.3: the Smoothness (33 ms for Light and Smooth, 22 for Max)
        return base * 2 if slow else base

    def _tune_meter_rate(self) -> None:
        if self.meter_timer.isActive():
            wanted = self._meter_interval()
            if self.meter_timer.interval() != wanted:
                self.meter_timer.setInterval(wanted)

    def showEvent(self, event) -> None:
        efficiency.startup_mark("window shown")  # 0.12.6 (only the first time counts)
        if not getattr(self, "_needs_width_set", True):  # 0.15.0-beta.8: the needs button's one width, once it is styled
            self.update_needs()
        # 0.15.0-beta.6: the tour no longer starts by itself: the welcome screen offers it, as do Help and What's new
        if self.suspend_watcher is not None and not getattr(self, "_suspend_watched", False) and self.windowHandle() is not None:
            self.suspend_watcher.watch(self.windowHandle())
            self._suspend_watched = True
        self._set_meters_running(not self.isMinimized())
        if not self._whats_new_done:
            QTimer.singleShot(700, self._maybe_show_whats_new)
        super().showEvent(event)

    def _minimize_to_tray(self) -> None:
        if self.tray_active and self.isMinimized() and not self._closed and self.engine.mixer.minimize_to_tray:
            self.hide()
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)  # so showing it again is not minimized

    def hideEvent(self, event) -> None:
        self._set_meters_running(False)
        super().hideEvent(event)

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.Type.ActivationChange and not self._closed:
            self._tune_meter_rate()
            if self.suspend_watcher is not None:
                self.suspend_watcher.note_active()  # in use until now (a minimize takes the activation away as it happens)
        if event.type() == QEvent.Type.WindowStateChange:
            self._set_meters_running(self.isVisible() and not self.isMinimized())
            if self.tray_active and self.isMinimized() and not self._closed and self.engine.mixer.minimize_to_tray:
                QTimer.singleShot(0, self._minimize_to_tray)
        super().changeEvent(event)


class _FloorPainter(QObject):
    """0.15.0-beta.9: paints the window's floor in the Clean look (a solid colour and, with glass, the background) before the
    content paints itself over it. In the Console look it does nothing."""

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.Paint:
            from . import ui_hud

            if ui_hud.CLEAN:
                ui_hud.paint_wallpaper(watched)
        return False


def _clock_time(stamp: float) -> str:
    import time

    return time.strftime("%H:%M:%S", time.localtime(stamp))


def ui_hud_paint_summary() -> str:
    from . import ui_hud

    return ui_hud.paint_summary()
