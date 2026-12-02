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

from PySide6.QtCore import QEvent, QPoint, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import ui_dialog
from . import (
    __version__,
    efficiency,
    logs,
    doubled,
    report,
    update_install,
    themes,
    ui_icons as icons,
    update_check,
    whatsnew,
)
from .engine import Engine

UPDATE_LOOK_SECONDS = 6 * 3600  # 0.15.0: how often Sluice looks for a new version (and at every start)
from .model import list_backups, Mixer
from .ui_base import (
    MIN_SIZE,
    _label,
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


class FirstRun(QFrame):
    """Shown until the first app is on a channel: three steps and a note about the demo. Nothing is routed until you add something."""

    def __init__(self, window: "MainWindow") -> None:
        super().__init__()
        self.setObjectName("firstrun")
        self.window = window
        self.setFixedWidth(FIRST_RUN_WIDTH)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(24)
        head = QVBoxLayout()
        head.setSpacing(8)
        title = QLabel("Let's set up your mixer")
        title.setObjectName("title")
        head.addWidget(title)
        intro = QLabel("Three steps. You can change everything later, and nothing is routed until you add something.")
        intro.setWordWrap(True)
        intro.setObjectName("intro")
        head.addWidget(intro)
        layout.addLayout(head)
        self.buttons = []
        steps = (
            (
                "1",
                "Choose your microphone",
                "Pick the one you speak into and it goes on the Mic channel.",
                "Choose microphone",
                True,
                window.first_run_microphone,
            ),
            (
                "2",
                "Add your apps",
                "Games, Discord, your browser and music players each get a channel, so you can balance them separately.",
                "Add apps",
                False,
                window.first_run_apps,
            ),
            (
                "3",
                "Pick Sluice in your streaming app",
                "In OBS, add “Sluice: Broadcast” as an audio input: that is your stream mix. Discord uses Sluice: Mic.",
                "Show me how",
                False,
                window.first_run_streaming,
            ),
            (
                "4",
                "Make it look like yours",
                "Six accent colours and sixteen live readouts for the dials. Try them in Settings, now or later.",
                "Choose the look",
                False,
                lambda: window.open_settings("Appearance"),
            ),
        )
        for number, name, text, button_text, primary, slot in steps:
            row = QHBoxLayout()
            row.setSpacing(16)
            badge = QLabel(number)
            badge.setObjectName("step" if primary else "stepoff")
            badge.setFixedSize(32, 32)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            row.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
            body = QVBoxLayout()
            body.setSpacing(8)
            heading = QLabel(name)
            heading.setStyleSheet("font-weight: 600;")
            body.addWidget(heading)
            detail = _label(text, "hint", center=False)
            detail.setWordWrap(True)
            body.addWidget(detail)
            button = QPushButton(button_text)
            if primary:
                button.setObjectName("primary")
            button.setFixedHeight(40)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(slot)
            body.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)
            row.addLayout(body, 1)
            layout.addLayout(row)
            self.buttons.append(button)
        layout.addStretch(1)
        self.demo_link = QLabel(
            'Prefer to look around first? <a href="demo">Try the demo</a>. It changes nothing on your computer.'
        )
        self.demo_link.setObjectName("hint")
        self.demo_link.setWordWrap(True)
        self.demo_link.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        self.demo_link.linkActivated.connect(lambda _href: window.first_run_demo())
        layout.addWidget(self.demo_link)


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
        self._stage_update = update_install.stage  # replaced in tests
        self._update_progress_dialog = None
        self._auto_update_started = False
        QTimer.singleShot(AUTO_UPDATE_DELAY_MS, self._auto_update_check)
        QTimer.singleShot(AUTO_UPDATE_DELAY_MS + 2000, self.offer_move_once)  # 0.12.0: once, for a copy in its download folder
        self._daily_timer = QTimer(self)  # 0.13.1 (House Standard): a look for a new version once a day (on by default)
        self._daily_timer.timeout.connect(self._daily_check)
        self._daily_timer.start(60 * 60 * 1000)
        QTimer.singleShot(AUTO_UPDATE_DELAY_MS + 4000, lambda: self._daily_check(at_start=True))

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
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
        # 0.15.0-beta.3: Undo beside a change Sluice made in another app (OBS's Desktop Audio, a voice app's microphone)
        self.undo_button = QPushButton("Undo")
        self.undo_button.setObjectName("undo")
        self.undo_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.undo_button.setAccessibleName("Undo what Sluice changed in the app")
        self.undo_button.clicked.connect(self.undo_auto)
        self.undo_button.hide()
        self._undo_token = ""
        self._undo_timer = QTimer(self)
        self._undo_timer.setSingleShot(True)
        self._undo_timer.timeout.connect(self.undo_button.hide)
        self.statusBar().addPermanentWidget(self.undo_button)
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
        name.setStyleSheet("font-family: 'Chakra Petch'; font-size: 17px; font-weight: 700; letter-spacing: 4px;")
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
        row.addStretch(1)

        from . import ui_hud

        self.console_focus = self.engine.mixer.console_focus  # 0.14.0-beta.2: remembered (beta.1 always started on Both)
        self.layout_frame = ui_hud.Segmented(
            [
                ("monitor", "Listen", ui_hud.LISTEN, "listen"),
                ("stream", "Broadcast", ui_hud.CAST, "cast"),
                ("both", "Both", ui_hud.TEXT2, "plain"),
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
        row.addWidget(self.layout_frame)

        # 0.15.0: the doubled-audio warning sits in the top bar (it was a line in the status bar)
        self.raw_mic_button = QPushButton("")
        self.raw_mic_button.setObjectName("warnpill")
        self.raw_mic_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.raw_mic_button.clicked.connect(self.show_raw_mic)
        self.raw_mic_button.hide()
        row.addWidget(self.raw_mic_button)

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
        # 0.13.1 (House Standard): top right, in this order: the update pill (only when there is an update), Help, Settings
        self.update_pill = QPushButton("")
        self.update_pill.setObjectName("updatepill")
        self.update_pill.setAccessibleName("An update is available")
        self.update_pill.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update_pill.clicked.connect(
            lambda _c=False: self._pill_result is not None and self._show_update_result(self._pill_result)
        )
        self.update_pill.hide()
        self._pill_result = None
        row.addWidget(self.update_pill)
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
        self.status_chip.show()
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
        self.rate_label.setVisible(not compact)
        self.status_divider.setVisible(not compact)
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
        }

    def _channels_summary(self) -> str:
        """0.15.0-beta.3: each channel's apps and devices, its mutes and levels, and its meter now, for the bug report (it is
        there even when the settings file is left out: a beta report could not say whether Discord was on Chat)."""
        from .model import linear_to_db

        engine = self.engine
        peaks = getattr(engine, "last_levels", {}) or {}
        lines = []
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
            lines.append(
                f"{channel.label:<10} apps: {apps}"
                + (f"; devices: {devices}" if devices else "")
                + f"; {', '.join(dials)}; meter now {meter}"
                + (f"; playing now: {', '.join(playing)}" if playing else "")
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
            f"accent {mixer.accent}, readouts {mixer.readout_mode}"
            f"{' (' + mixer.readout_all + ')' if mixer.readout_mode == 'all' else ''}"
            f"{', effects reduced' if mixer.reduce_effects else ''}"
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
        return "firstrun" not in mixer.hints_seen and not any(c.apps for c in mixer.channels) and self.config_file is not None

    def _update_first_run(self) -> None:
        wanted = self._needs_first_run()
        if not wanted and self.first_run is not None:
            if any(c.apps for c in self.engine.mixer.channels) and "firstrun" not in self.engine.mixer.hints_seen:
                self.engine.mixer.hints_seen.append("firstrun")  # an app is on a channel: this screen has done its job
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
            "To check it yourself, press \u201cHear Broadcast\u201d on the Listen card.",
        )

    def first_run_demo(self) -> None:
        ui_dialog.information(
            self,
            "Try the demo",
            "The demo shows a full mixer with made-up sound and changes nothing on your computer.\n\n"
            "Close Sluice, then start it again with:  sluice --demo",
        )

    # ------------------------------------------------------------------- menus
    # ------------------------------------------------------------------- settings files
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
        """0.15.0: the doubled-audio warning, in the top bar, while a recording app gets some audio twice."""
        warnings = self.engine.raw_mic
        self.raw_mic_button.setVisible(bool(warnings))
        if warnings:
            app, text = next(iter(warnings.items()))
            more = f" (+{len(warnings) - 1} more)" if len(warnings) > 1 else ""
            self.raw_mic_button.setText(doubled.short_for(app) + more)
            self.raw_mic_button.setToolTip(text + "\nClick for details.")
        console = getattr(self, "console", None)
        if console is not None:
            console.you.update_warning()
            recorded = tuple(sorted((k, tuple(v)) for k, v in (getattr(self.engine, "recorded", {}) or {}).items()))
            if recorded != getattr(self, "_recorded_shown", None):
                self._recorded_shown = recorded
                console.you.update_recorders()
                for card in console.cards:
                    card.refresh_badge()

    def show_raw_mic(self) -> None:
        warnings = dict(self.engine.raw_mic)
        if not warnings:
            return
        box = ui_dialog.Message(self)
        box.setIcon(QMessageBox.Icon.Warning)
        kinds = {doubled.short_for(k).lstrip("⚠ ") for k in warnings}
        box.setWindowTitle(next(iter(kinds)) if len(kinds) == 1 else "Check your recording")
        box.setText("\n\n".join(warnings.values()))
        box.setInformativeText("Nothing is wrong with Sluice. If that is what you want, you can stop the reminder.")
        only = doubled.friendly(doubled.app_of(next(iter(warnings))))
        dismiss = box.addButton(
            "Don't remind me about " + ("these" if len(warnings) > 1 else only), QMessageBox.ButtonRole.DestructiveRole
        )
        fix = box.addButton("How to fix", QMessageBox.ButtonRole.HelpRole)  # 0.15.0-beta.3: Settings › Set up your apps
        box.addButton("OK", QMessageBox.ButtonRole.AcceptRole)
        box.exec()
        if box.clickedButton() is fix:
            self.open_app_setup()
            return
        if box.clickedButton() is dismiss:
            for app in warnings:
                self.engine.dismiss_raw_mic(app)
            self._update_raw_mic()

    def _update_buffer_offer(self) -> None:
        bigger = self.engine.larger_buffer_offer()
        self.buffer_offer.setVisible(bigger is not None)
        if bigger is not None:
            self.buffer_offer.setText(f"Try a larger buffer ({bigger})")
            self.buffer_offer.setToolTip(
                f"Dropouts keep coming. This saves {bigger} frames as the audio buffer (now "
                f"{self.engine.io.blocksize}); it is used the next time Sluice starts. "
                "More room for slow moments, a little more delay."
            )

    UNDO_SECONDS = 30

    def offer_undo(self, text: str, token: str) -> None:
        """Say what Sluice set up in another app, with an Undo button for a while."""
        self.status_label.setText(text)
        self._undo_token = token
        self.undo_button.setToolTip(
            "Turn this off (Settings › Set up your apps)" if token.startswith("obs:") else "Give the app its own microphone back"
        )
        self.undo_button.show()
        self._undo_timer.start(self.UNDO_SECONDS * 1000)

    def undo_auto(self) -> None:
        token, self._undo_token = self._undo_token, ""
        self.undo_button.hide()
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

    def _daily_check(self, at_start: bool = False) -> None:
        """0.15.0: at start and every 6 hours (0.13.1 looked once a day), quietly, unless turned off; it never downloads: it
        shows the update pill, and a desktop notification once per version."""
        mixer = self.engine.mixer
        if (
            self._closed
            or self.config_file is None
            or not mixer.check_daily
            or mixer.auto_update
            or (not at_start and time.time() - mixer.last_update_check < UPDATE_LOOK_SECONDS)
        ):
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
        pill = getattr(self, "update_pill", None)
        if pill is None:
            return
        self._pill_result = result
        pill.setVisible(result is not None)
        if result is not None:
            pill.setText(f"Update to {result.latest}")
            pill.setToolTip(f"Sluice {result.latest} is available (you have {result.current}). Click to see what is new.")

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
            if self.tray_active:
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
        if getattr(self, "allow_tour", False) and not getattr(self, "_tour_checked", False):  # 0.13.1: new installs only
            self._tour_checked = True
            from . import ui_tour

            if ui_tour.should_start(self):
                ui_tour.remember(self)  # (shown once, whether finished or closed; Help > Show the tour brings it back)
                QTimer.singleShot(900, self.show_tour)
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
