# SPDX-License-Identifier: GPL-3.0-or-later
"""The Settings window (0.11.5; 0.11.7 redrawn in the ☰ panel's design: grouped rows, switches, an icon per section).

0.15.0: seven sections, opened by the Settings button at the top left (Ctrl+,):

- General: starting at login, what closing the window does, what a click on the tray icon opens, the applications menu
- Audio: the audio buffer (used at once), which devices are the defaults, and what Sluice needs from your system
- Set up your apps (0.15.0-beta.3, was Streaming): how each app playing or recording is set up right now, what Sluice sets up
  by itself (OBS's Desktop Audio, voice apps' microphone), how to set up OBS, and what OBS can record from Sluice
- Appearance: the accent colour, the dial readout, Smoothness, Reduce effects and how levels are shown
- Controllers: MIDI controllers and Stream Deck, and a mute key that works anywhere
- Updates: new versions, going back a version, the audio engine
- Help & about: reports, privacy, about, what's new and uninstalling

Saving, importing, exporting and resetting your settings are in the File menu.

Every control here is bound to one of the window's actions (``window.autostart_actions``, ``window.buffer_actions`` and the rest). The
action keeps the state and does the work; this window only shows it and changes it, so nothing is done in two places."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from . import themes, ui_icons as icons
from .ui_base import plain
from .ui_panel import Switch

SECTIONS = ("General", "Audio", "Set up your apps", "Appearance", "Controllers", "Updates", "Help & about")
SECTION_ICONS = ("power", "wave", "checklist", "palette", "sliders", "refresh", "info")
APPS = "Set up your apps"  # 0.15.0-beta.3: was "Streaming"
APPS_REFRESH_MS = 2000  # how often "Your apps now" is looked at while that page is open (rebuilt only when it changed)
OLD_SECTION_NAMES = {
    "Themes and skins": "Appearance",
    "Startup and background": "General",
    "Backup and reset": "General",
    "Advanced": "General",
    "Privacy": "Help & about",
    "About & uninstall": "Help & about",
    "Setup check": "Audio",
    "Streaming": APPS,
}
SETUP = "Audio"
GUIDE = (
    (
        "OBS: one source (simple)",
        "In OBS › Settings › Audio, leave Desktop Audio and Mic/Auxiliary Audio on Default. Desktop Audio then gets all your "
        "channels except your mic, Mic/Aux is Sluice: Mic, and the Broadcast dials in Sluice set the levels.",
    ),
    (
        "OBS: a source per channel",
        "Set Desktop Audio and Mic/Auxiliary Audio to Disabled, then add an Audio Input Capture for each channel: Sluice: Mic, "
        "Sluice: Game for OBS, Sluice: Chat for OBS... Each follows its Broadcast dial and mute. Do not add Sluice: Broadcast "
        "as well (that would be twice) or Sluice: OBS (OBS would hear itself). Separate recording tracks: Edit › Advanced "
        "Audio Properties › Tracks.",
    ),
    (
        "Discord, Zoom, Teams and other calls",
        "Input and Output on Default. Their sound goes to the Chat channel (add the app to Chat once if it lands on Desktop) "
        "and they hear Sluice: Mic, your microphone with its effects.",
    ),
    (
        "Games, browsers and music",
        "Nothing to set. Put an app on a channel once with + Add app or device on the channel's card; Sluice remembers it.",
    ),
)  # the setup check is at the foot of Audio (it is looked at when Audio is first opened)


def _heading(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("settingsheading")
    return label


class WrapLabel(QLabel):
    """0.13.1-beta.3: wrapped text that always gets the height its lines need at the width it has (a plain label in a scrolling
    column could keep the height of a wider layout, and lose its last line: the note over "Recording devices for OBS")."""

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        need = self.heightForWidth(self.width())
        if need > 0 and need != self.minimumHeight():
            self.setMinimumHeight(need)


def _note(text: str) -> QLabel:
    label = WrapLabel(text)
    label.setObjectName("hint")
    label.setWordWrap(True)
    return label


class _Bound:
    """A check box or radio button that shows an action's state and triggers the action when clicked."""

    def __init__(self, button: QAbstractButton, action: QAction, row=None, name=None) -> None:
        self.button, self.action, self.row, self.name = button, action, row, name
        button.clicked.connect(self._clicked)

    def _clicked(self) -> None:
        if self.button.isChecked() != self.action.isChecked() or not self.action.isCheckable():
            self.action.trigger()
        self.refresh()

    def refresh(self) -> None:
        self.button.blockSignals(True)
        if not isinstance(self.button, Switch):  # a switch's name is the label beside it
            self.button.setText(plain(self.action.text(), keep_dots=True))
        self.button.setChecked(self.action.isChecked())
        self.button.setEnabled(self.action.isEnabled())
        self.button.setVisible(self.action.isVisible())
        self.button.setToolTip(
            self.action.toolTip() if self.action.toolTip() != plain(self.action.text(), keep_dots=True) else ""
        )
        self.button.setAccessibleName(plain(self.action.text(), keep_dots=True))
        self.button.blockSignals(False)
        if self.name is not None:  # a switch row: the name is a label beside it
            self.name.setText(plain(self.action.text(), keep_dots=True))
        if self.row is not None:
            self.row.setVisible(self.action.isVisible())


class SettingsWindow(QDialog):
    def __init__(self, window) -> None:
        super().__init__(window)
        self.window_ = window
        self.setObjectName("settings")
        self.setWindowTitle("Sluice settings")
        self.bound: list = []
        self.sections = QListWidget()
        self.sections.setObjectName("settingssections")
        self.sections.setAccessibleName("Settings sections")
        self.sections.setIconSize(QSize(18, 18))
        for name, icon in zip(SECTIONS, SECTION_ICONS):
            self.sections.addItem(name)
            self.sections.item(self.sections.count() - 1).setData(Qt.ItemDataRole.UserRole, icon)
        self.sections.setFixedWidth(240)
        self.pages = QStackedWidget()
        self.setup_results: list = []
        for name, build in zip(
            SECTIONS,
            (
                self._startup,
                self._audio,
                self._streaming,
                self._appearance,
                self._controllers,
                self._updates,
                self._help_about,
            ),
        ):
            page = QWidget()
            column = QVBoxLayout(page)
            column.setContentsMargins(28, 20, 28, 20)
            column.setSpacing(10)
            title = QLabel(name)
            title.setObjectName("settingstitle")
            column.addWidget(title)
            column.addSpacing(4)
            build(column)
            column.addStretch(1)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setWidget(page)
            self.pages.addWidget(scroll)
        self.sections.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.sections.currentRowChanged.connect(lambda _row: self.isVisible() and self.refresh())
        self.sections.currentRowChanged.connect(
            lambda row: row == SECTIONS.index(SETUP) and not self.setup_results and self.check_setup()
        )
        self.sections.setCurrentRow(0)
        close = QPushButton("Close")
        close.clicked.connect(self.close)
        close.setDefault(True)
        body = QHBoxLayout()
        body.setSpacing(0)
        body.addWidget(self.sections)
        body.addWidget(self.pages, 1)
        foot = QHBoxLayout()
        self.version_note = QLabel()
        self.version_note.setObjectName("hint")
        foot.addWidget(self.version_note)
        foot.addStretch(1)
        foot.addWidget(close)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.addLayout(body, 1)
        outer.addLayout(foot)
        self.resize(1000, 680)
        # 0.15.0-beta.3: "Your apps now" follows what plays and records while Set up your apps is open
        from PySide6.QtCore import QTimer

        self.apps_timer = QTimer(self)
        self.apps_timer.setInterval(APPS_REFRESH_MS)
        self.apps_timer.timeout.connect(self._refresh_apps_if_shown)
        self.apps_timer.start()

    # ------------------------------------------------------------------ building the pages
    def _group(self, column: QVBoxLayout, heading: str = "", note: str = "") -> QVBoxLayout:
        """A rounded group of rows under a small heading (0.11.7), as in the ☰ panel."""
        if heading:
            column.addSpacing(6)
            column.addWidget(_heading(heading))
        if note:
            column.addWidget(_note(note))
        frame = QFrame()
        frame.setObjectName("settingsgroup")
        box = QVBoxLayout(frame)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        column.addWidget(frame)
        return box

    def _row(self, group: QVBoxLayout, name: str, control: QWidget = None, hint: str = "") -> tuple:
        """One row: a name (and a hint under it) on the left, a control on the right. Returns (row, name label)."""
        if isinstance(control, QAbstractButton) and not control.toolTip():  # 0.14.0-beta.2: every button says what it does
            control.setToolTip(name + (f": {hint}" if hint else ""))
        row = QFrame()
        row.setObjectName("settingsrow")
        row.setProperty("first", group.count() == 0)
        box = QHBoxLayout(row)
        box.setContentsMargins(16, 10, 16, 10)
        box.setSpacing(14)
        text = QVBoxLayout()
        text.setSpacing(2)
        label = QLabel(name)
        label.setObjectName("rowname")
        label.setWordWrap(True)
        text.addWidget(label)
        if hint:
            under = QLabel(hint)
            under.setObjectName("rowhint")
            under.setWordWrap(True)
            text.addWidget(under)
        box.addLayout(text, 1)
        if control is not None:
            box.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
            label.setBuddy(control)
        row.setMinimumHeight(48)
        group.addWidget(row)
        return row, label

    def _bind(self, column, action: QAction, radio: QButtonGroup = None, hint: str = "") -> QAbstractButton:
        """A setting bound to its action: a switch in a row for an on/off one, a radio button in a row for a choice."""
        if radio is not None:
            button = QRadioButton()
            radio.addButton(button)
            if (
                isinstance(column, QVBoxLayout)
                and column.parentWidget() is not None
                and column.parentWidget().objectName() == "settingsgroup"
            ):
                row = QFrame()
                row.setObjectName("settingsrow")
                row.setProperty("first", column.count() == 0)
                box = QHBoxLayout(row)
                box.setContentsMargins(16, 8, 16, 8)
                box.addWidget(button)
                row.setMinimumHeight(44)
                column.addWidget(row)
                self.bound.append(_Bound(button, action, row))
            else:
                column.addWidget(button)
                self.bound.append(_Bound(button, action))
            return button
        button = Switch()
        row, name = self._row(
            column,
            plain(action.text(), keep_dots=True),
            button,
            hint or (action.toolTip() if action.toolTip() != plain(action.text(), keep_dots=True) else ""),
        )
        self.bound.append(_Bound(button, action, row, name))
        return button

    def _action_button(self, column, text: str, action_or_slot, tip: str = "", name: str = "", hint: str = "") -> QPushButton:
        """A button that does something: alone on a line, or (in a group) at the right of a row named ``name``."""
        button = QPushButton(text)
        button.setToolTip(tip)
        if isinstance(action_or_slot, QAction):
            button.clicked.connect(lambda _c=False, a=action_or_slot: a.trigger())
        else:
            button.clicked.connect(lambda _c=False, s=action_or_slot: s())
        if name:
            self._row(column, name, button, hint)
            return button
        row = QHBoxLayout()
        row.addWidget(button)
        row.addStretch(1)
        column.addLayout(row)
        return button

    def _appearance(self, column: QVBoxLayout) -> None:
        """0.14.0: the console is the only look; its choices are the accent colour and the readout under each dial."""
        from .ui_appearance import AppearancePicker

        w = self.window_
        self.appearance = AppearancePicker(w)
        column.addWidget(_heading("Accent"))
        column.addWidget(_note("Highlights, selections and the panel edges. Listen stays blue, Broadcast orange and mute red."))
        column.addWidget(self.appearance.accent_row)
        column.addWidget(_heading("Dial readout"))
        column.addWidget(_note("The small live display under the number in every dial in the main window."))
        column.addWidget(self.appearance.readout_area)
        smooth = self._group(  # 0.14.0-beta.3
            column,
            "Smoothness",
            "How often the dials, the mic ring, the tray popover and the Effects graph redraw. Smoother uses a little more CPU "
            "while sound plays (none while it is quiet). Reduce effects keeps it at Light.",
        )
        choice = QButtonGroup(self)
        for action in w.smoothness_actions.values():
            self._bind(smooth, action, choice)
        window = self._group(column, "Motion")
        self._bind(window, w.reduce_action)
        self._levels(column)

    def _levels(self, column: QVBoxLayout) -> None:
        """0.12.3: dB, percent or both."""
        group = self._group(
            column,
            "Show levels as",
            "Percent is the scale your desktop's volume slider uses: 100% is 0 dB "
            "and 50% is about -18 dB. You can type either into a level's number box (for example -12 or 50%).",
        )
        choice = QButtonGroup(self)
        for action in self.window_.units_actions.values():
            self._bind(group, action, choice)

    def _audio(self, column: QVBoxLayout) -> None:
        w = self.window_
        group = self._group(
            column,
            "Audio buffer",
            "How much sound PipeWire handles at a time. A smaller buffer means less delay; a larger one uses less CPU and is "
            "less likely to drop out. It changes at once, is kept for the next start, and is put back as it was when Sluice quits.",
        )
        choice = QButtonGroup(self)
        for action in w.buffer_actions.values():
            self._bind(group, action, choice)
        devices = self._group(
            column,
            "Your default devices",
            "While Sluice runs, Sluice: Desktop is the default output and Sluice: Mic the default microphone, so every app goes "
            "through Sluice. Your own devices are set back as the defaults when Sluice quits.",
        )
        self.default_out = QLabel()
        self.default_out.setObjectName("rowhint")
        self._row(devices, "Default output: Sluice: Desktop", self.default_out)
        self.default_in = QLabel()
        self.default_in.setObjectName("rowhint")
        self._row(devices, "Default microphone: Sluice: Mic", self.default_in)
        self._setup(column)

    def _startup(self, column: QVBoxLayout) -> None:
        w = self.window_
        login = self._group(column, "When I log in")
        group = QButtonGroup(self)
        for action in w.autostart_actions.values():
            self._bind(login, action, group)
        closing = self._group(column, "When I close the window")
        group = QButtonGroup(self)
        for action in w.close_actions.values():
            self._bind(closing, action, group)
        minimizing = self._group(
            column, "When I minimize the window", "Hiding in the tray needs the tray icon (closing: Keep running in the tray)."
        )
        group = QButtonGroup(self)
        for action in w.minimize_actions.values():
            self._bind(minimizing, action, group)
        self.no_tray = _note(w.no_tray_note.text())
        column.addWidget(self.no_tray)
        tray = self._group(
            column, "Tray icon", "The On Air panel has your mic, what OBS hears, and Mute Broadcast. Drag it to move it."
        )
        group = QButtonGroup(self)
        for action in w.tray_click_actions.values():
            self._bind(tray, action, group)
        self._bind(tray, w.pin_action)
        menu = self._group(column, "Applications menu")
        self._bind(menu, w.launcher_action)

    def _controllers(self, column: QVBoxLayout) -> None:
        # 0.12.2: the controllers page itself, here, instead of a button that opened another window
        self.controllers_box = QVBoxLayout()
        self.controllers_box.setSpacing(8)
        self.controllers_box.addWidget(_heading("MIDI controllers and Stream Deck"))  # 0.13.1-beta.3: as every other heading
        self.controllers_box.addWidget(_note("Turn a knob or press a key to move a fader, mute a channel or your mic."))
        column.addLayout(self.controllers_box)
        self.controllers_panel = None
        self.controllers_missing = _note("Controllers are not available in this copy of Sluice.")
        column.addWidget(self.controllers_missing)
        anywhere = self._group(
            column,
            "Mute key that works anywhere",
            "Ctrl+M mutes your microphone while Sluice's window or the On Air panel has the focus. For a key that works in "
            "every app, add a shortcut in your desktop's settings (KDE: System Settings › Shortcuts › Add New › Command) that "
            "runs this command:",
        )
        command = "sluice ctl mic-mute"
        copy = QPushButton("Copy")
        copy.setAccessibleName("Copy the mute command")
        copy.clicked.connect(lambda _c=False, b=copy: self._copy_command(command, b))
        self._row(anywhere, command, copy, "Mutes or unmutes your microphone; sluice ctl --help lists the other commands.")

    def _updates(self, column: QVBoxLayout) -> None:
        w = self.window_
        from . import __version__

        # 0.15.0-beta.3: which version this is, first (a beta report: "the updates section does not tell you which version")
        mine = self._group(column, "This version")
        self.version_row, self.version_name = self._row(mine, f"You have Sluice {__version__}", None, " ")
        self.version_hint = self.version_row.findChildren(QLabel)[-1]
        self._action_button(mine, "Open", w.show_whats_new, name="What's new in this version")
        # 0.13.1-beta.2: one box: how Sluice looks for new versions, which ones it takes, and the buttons
        group = self._group(
            column,
            "New versions",
            "Stable gets tested releases. Beta also gets test versions before they are released, to try new features first.",
        )
        self._bind(group, w.check_daily_action)
        self._bind(group, w.notify_action)
        self._bind(group, w.auto_update_action)
        choice = QButtonGroup(self)
        for action in w.channel_actions.values():
            self._bind(group, action, choice)
        self._action_button(group, "Check now", w.check_for_updates, name="Check for updates")
        self.rollback_button = self._action_button(group, "Go back", w.rollback_action, name="Go back to the previous version")
        if w.runs_from_download():  # 0.12.0: installed the old way, in the folder it was downloaded to
            where = self._group(column, "Where Sluice is installed")
            self.move_button = self._action_button(
                where,
                "Move",
                w.move_install,
                name="Move Sluice to its own folder",
                hint="Sluice runs from the folder you downloaded. Moving it puts it in ~/.local/share/sluice and deletes that "
                "folder; your settings stay.",
            )
        engine = self._group(column, "Audio engine")
        self.rebuild_button = self._action_button(
            engine,
            "Put in again",
            w.rebuild_engine,
            name="The audio engine",
            hint="Sluice's connection to PipeWire. It is put in again from this copy of Sluice.",
        )
        self.rebuild_hint = self.rebuild_button.parentWidget().findChildren(QLabel)[-1]

    # ------------------------------------------------------------------ the setup check (0.12.0)
    def _setup(self, column: QVBoxLayout) -> None:
        column.addWidget(_heading("What Sluice needs"))
        column.addWidget(
            _note(
                "What Sluice uses from your system: what each part is for, whether it is here, and the command that "
                "installs it. Sluice never installs anything itself: copy a command and run it in a terminal, then "
                "press Check again."
            )
        )
        self.setup_summary = QLabel()
        self.setup_summary.setObjectName("settingsheading")
        self.setup_summary.setWordWrap(True)
        column.addWidget(self.setup_summary)
        holder = QWidget()
        self.setup_column = QVBoxLayout(holder)
        self.setup_column.setContentsMargins(0, 0, 0, 0)
        self.setup_column.setSpacing(10)
        column.addWidget(holder)
        again = QHBoxLayout()
        self.setup_again = QPushButton("Check again")
        self.setup_again.setAccessibleName("Check the setup again")
        self.setup_again.clicked.connect(self.check_setup)
        again.addWidget(self.setup_again)
        again.addStretch(1)
        column.addLayout(again)

    def check_setup(self) -> list:
        """Look at every part again (the PipeWire check connects, so this takes a moment) and show the result."""
        from PySide6.QtWidgets import QApplication

        from . import setup_check

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.setup_results = setup_check.check_all()
        finally:
            QApplication.restoreOverrideCursor()
        self._show_setup(self.setup_results)
        return self.setup_results

    def _show_setup(self, results: list) -> None:
        from . import setup_check

        while self.setup_column.count():
            item = self.setup_column.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.setup_commands: dict = {}
        needed, optional = setup_check.summary(results)
        if needed:
            self.setup_summary.setText(f"Sluice needs {len(needed)} more part{'s' if len(needed) > 1 else ''} to play sound.")
        elif optional:
            self.setup_summary.setText(
                f"Everything Sluice needs is here. {len(optional)} optional part"
                f"{'s are' if len(optional) > 1 else ' is'} missing."
            )
        else:
            self.setup_summary.setText("Everything is here.")
        for heading, required in (("Needed", True), ("Optional", False)):
            frame = QFrame()
            frame.setObjectName("settingsgroup")
            box = QVBoxLayout(frame)
            box.setContentsMargins(0, 0, 0, 0)
            box.setSpacing(0)
            head = _heading(heading)
            self.setup_column.addWidget(head)
            self.setup_column.addWidget(frame)
            for result in results:
                if result.part.required == required:
                    self._setup_row(box, result)
        # lay the new rows out now, not a frame later: a row with a command is taller, and a wrapped label needs two passes (one to
        # learn its width, one to take the height that width gives it)
        from PySide6.QtCore import QCoreApplication, QEvent

        for _ in range(2):
            QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)

    def _setup_row(self, group: QVBoxLayout, result) -> None:
        if result.ok:
            text, name = "Installed", "setupok"
        elif not result.applies:
            text, name = "Not used here", "setupidle"
        elif result.ok is None:
            text, name = "–", "setupidle"
        else:
            text, name = "Missing", "setupneeded" if result.part.required else "setupmissing"
        status = QLabel(text)
        status.setObjectName(name)
        status.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        reason = result.reason[:1].upper() + result.reason[1:].rstrip(".") + "." if result.reason and result.applies else ""
        hint = result.part.purpose + (f"\n{reason}" if reason else "")
        shown = status
        if result.ok:  # 0.12.2: a drawn tick beside "Installed", not a typed ✓
            shown = QWidget()
            pair = QHBoxLayout(shown)
            pair.setContentsMargins(0, 0, 0, 0)
            pair.setSpacing(6)
            tick = QLabel()
            tick.setPixmap(icons.icon("check", themes.color("live_fg"), 16).pixmap(QSize(16, 16), self.devicePixelRatioF()))
            pair.addStretch(1)
            pair.addWidget(tick)
            pair.addWidget(status)
        row, _label = self._row(group, result.part.name, shown, hint)
        status.setAccessibleName(f"{result.part.name}: {text}")
        if result.missing and result.command:
            # the command on its own line under the row's text (a wrapping label straight in the column, so the row grows with it
            # at any width), and Copy under it
            text_box = row.layout().itemAt(0).layout()
            command = QLabel(result.command)
            command.setObjectName("setupcommand")
            command.setWordWrap(True)
            command.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            copy = QPushButton("Copy")
            copy.setAccessibleName(f"Copy the command for {result.part.name}")
            copy.setToolTip(f"Copy the command that installs {result.part.name}, to paste into a terminal")
            copy.clicked.connect(lambda _checked=False, c=result.command, b=copy: self._copy_command(c, b))
            text_box.addSpacing(4)
            text_box.addWidget(command)
            text_box.addWidget(copy, 0, Qt.AlignmentFlag.AlignLeft)
            self.setup_commands[result.part.key] = (command, copy)

    def _copy_command(self, command: str, button: QPushButton) -> None:
        from PySide6.QtCore import QTimer
        from PySide6.QtGui import QGuiApplication

        QGuiApplication.clipboard().setText(command)
        words = button.property("words") or button.text()
        button.setProperty("words", words)
        button.setText("Copied")
        # 0.15.0: tied to the button, so a page rebuilt meanwhile (Streaming is, when Settings refreshes) cannot crash it; and
        # it says its own words again ("Copy name" came back as "Copy")
        QTimer.singleShot(1500, button, lambda: button.setText(words))

    def _streaming(self, column: QVBoxLayout) -> None:
        """0.15.0-beta.3: Set up your apps. What each app does now (a tick or a warning), what Sluice sets up by itself, short
        steps for what it cannot (OBS with separate tracks), and the devices OBS can record. A beta tester: "this is supposed
        to be simple, people don't need to click button after button"."""
        w = self.window_
        column.addWidget(
            _note(
                "Most apps need nothing: leave their speaker and microphone on Default. Sluice is the default, puts every "
                "app on its channel, and sets up the rest below by itself."
            )
        )
        column.addWidget(_heading("Your apps now"))
        holder = QWidget()
        self.apps_box = QVBoxLayout(holder)
        self.apps_box.setContentsMargins(0, 0, 0, 0)
        self.apps_box.setSpacing(0)
        column.addWidget(holder)
        auto = self._group(column, "Sluice sets these up for you")
        self._bind(auto, w.obs_auto_action)
        self._bind(auto, w.voice_mic_action)
        guide = self._group(column, "How to set up each app")
        for name, hint in GUIDE:
            self._row(guide, name, None, hint)
        holder = QWidget()
        self.streaming_box = QVBoxLayout(holder)
        self.streaming_box.setContentsMargins(0, 0, 0, 0)
        self.streaming_box.setSpacing(10)
        column.addWidget(holder)

    def _refresh_apps_if_shown(self) -> None:
        if not self.isVisible() or self.sections.currentRow() != SECTIONS.index(APPS):
            return
        from . import app_status

        if app_status.describe(self.window_.engine) != getattr(self, "app_lines", None):
            self._fill_apps()
            self._fill_streaming()

    def _fill_apps(self) -> None:
        """The "Your apps now" rows, from what plays and records now."""
        from . import app_status

        box = self.apps_box
        while box.count():
            item = box.takeAt(0)
            if item.widget() is not None:
                item.widget().hide()
                item.widget().deleteLater()
        frame = QFrame()
        frame.setObjectName("settingsgroup")
        group = QVBoxLayout(frame)
        group.setContentsMargins(0, 0, 0, 0)
        group.setSpacing(0)
        lines = app_status.describe(self.window_.engine)
        self.app_lines = lines
        for line in lines:
            row, label = self._row(group, ("\u2713  " if line.ok else "\u26a0  ") + line.title, None, line.detail)
            row.setProperty("warn", not line.ok)
            row.setAccessibleName(line.title)
        box.addWidget(frame)

    def _fill_streaming(self) -> None:
        box = self.streaming_box
        while box.count():
            item = box.takeAt(0)
            if item.widget() is not None:
                item.widget().hide()
                item.widget().deleteLater()
        engine = self.window_.engine
        recorded = getattr(engine, "recorded", {}) or {}
        frame = QFrame()
        frame.setObjectName("settingsgroup")
        group = QVBoxLayout(frame)
        group.setContentsMargins(0, 0, 0, 0)
        group.setSpacing(0)
        rows = [("sluice_stream_mic", "Sluice: Broadcast", "Everything in the Broadcast mix: what your audience hears.")]
        for channel in engine.mixer.channels:
            if channel.separate:
                rows.append((f"{channel.solo_sink_name}_mic", channel.solo_description, f"Only {channel.label}."))
        self.streaming_rows = {}
        for node, name, hint in rows:
            apps = recorded.get(node, [])
            if apps:
                hint += f" Recorded now by {' and '.join(apps)}."
            copy = QPushButton("Copy name")
            copy.setAccessibleName(f"Copy {name}")
            copy.clicked.connect(lambda _c=False, n=name, b=copy: self._copy_command(n, b))
            row, _label = self._row(group, name, copy, hint)
            self.streaming_rows[node] = row
        box.addWidget(_heading("Devices OBS can record"))
        box.addWidget(frame)

    def _help_about(self, column: QVBoxLayout) -> None:
        """0.15.0: reports, privacy, about and uninstalling, in one section (the red Uninstall box is always last)."""
        from . import __version__

        w = self.window_
        reports = self._group(
            column,
            "When something is wrong",
            "A report stays on this computer until you send it yourself. Before saving, Sluice replaces your home folder, "
            "user name, computer name, network and hardware addresses, serial numbers and any token with placeholders.",
        )
        self._action_button(reports, "Report\u2026", w.report_action, name="Report a problem")
        self._action_button(reports, "Open\u2026", w.open_log_folder, name="Open the log folder")
        privacy = self._group(
            column,
            "Privacy",
            "There is no telemetry and no account. Sluice uses the internet only for updates: it asks GitHub which version is "
            "the newest (at start and every 6 hours, unless you turn that off under Updates), when you press Check now, and "
            "to download an update. That request carries nothing about you or your setup.",
        )
        self._row(
            privacy,
            "Never collected",
            None,
            "Your audio, settings, logs or reports, the names of your devices, apps or channels, usage statistics, crash "
            "reports, or anything that identifies you or your computer.",
        )
        about = self._group(
            column,
            f"Sluice {__version__}",
            "A virtual audio mixer for PipeWire, for streaming and gaming. Free software under the GNU GPL, version 3 or later.",
        )
        self._action_button(about, "Open", w.show_about, name="About Sluice")
        self._action_button(about, "Open", w.show_whats_new, name="What's new in this version")
        self._action_button(about, "Open", w.shortcuts_action, name="Keyboard shortcuts", hint="F1")
        remove = self._group(column, "Uninstall")
        remove.parentWidget().setProperty("danger", True)  # the red box (House Standard: always last)
        button = self._action_button(
            remove,
            "Uninstall\u2026",
            w.uninstall_action,
            name="Uninstall Sluice",
            hint="Removes Sluice and its launcher, and gives your default devices back. Your settings stay unless you "
            "choose otherwise. You are asked first.",
        )
        button.setObjectName("danger")

    # ------------------------------------------------------------------ keeping it up to date
    def refresh(self) -> None:
        """Show the real state of every setting (the window's own refreshers bring the actions up to date first)."""
        w = self.window_
        w._refresh_settings_menu()
        w._refresh_mixer_menu()
        w._refresh_buffer_menu()
        w._refresh_view_menu()
        w._show_layout_choice()
        self.appearance.refresh()
        for item in self.bound:
            item.refresh()
        for button in self.findChildren(
            QAbstractButton
        ):  # 0.14.0-beta.2: a tooltip on every control (the choices say it in full)
            if not button.toolTip():
                button.setToolTip(plain(button.accessibleName() or button.text()))
        self.no_tray.setVisible(w.no_tray_note.isVisible())
        rollback = w.rollback_action
        self.rollback_button.setEnabled(rollback.isEnabled())
        self.rollback_button.setToolTip(plain(rollback.text()))
        controls = getattr(w, "controls", None)
        has_controls = controls is not None and hasattr(controls, "hub")
        if has_controls and self.controllers_panel is None:
            from .ui_controllers import ControllersPanel

            self.controllers_panel = ControllersPanel(controls, self)
            self.controllers_box.addWidget(self.controllers_panel)
        self.controllers_missing.setVisible(not has_controls)
        for index in range(self.sections.count()):
            item = self.sections.item(index)
            selected = index == self.sections.currentRow()
            item.setIcon(
                icons.icon(item.data(Qt.ItemDataRole.UserRole), themes.color("accent_text" if selected else "text2"), 18)
            )
        from . import __version__

        self.version_note.setText(f"Sluice {__version__}")
        self.version_hint.setText(self.version_details())
        offer = w.engine_rebuild_state()
        self.rebuild_button.setEnabled(offer[0])
        self.rebuild_hint.setText(offer[1])
        self._fill_streaming()
        self._fill_apps()
        system = w.engine.system
        out = system.default_sink() if hasattr(system, "default_sink") else None
        mic = system.default_source() if hasattr(system, "default_source") else None
        self.default_out.setText(f"plays to {self._device_name(out, w.engine.sinks)}")
        self.default_in.setText(f"from {self._device_name(mic, w.engine.sources)}")

    @staticmethod
    def _device_name(name, devices) -> str:
        if not name:
            return "no device"
        return next((d.description for d in devices if d.name == name), name)

    def open_at(self, section: str = "") -> None:
        section = OLD_SECTION_NAMES.get(section, section)
        if section in SECTIONS:
            self.sections.setCurrentRow(SECTIONS.index(section))
        self.refresh()
        self.show()
        self.raise_()
        self.activateWindow()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.refresh()
        self._mark_button(True)

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self._mark_button(False)

    def _mark_button(self, on: bool) -> None:
        """0.15.0-beta.3: the Settings button keeps its accent outline while this window is open."""
        button = getattr(self.window_, "settings_button", None)
        mark = getattr(self.window_, "_mark_open", None)
        if button is not None and mark is not None:
            mark(button, on)

    def version_details(self, now=None) -> str:
        """ "Beta updates · last looked for a new version at 9:30 PM" (or "today at", "on Nov 28")."""
        import time

        mixer = self.window_.engine.mixer
        channel = "Beta updates (test versions too)" if mixer.update_channel == "beta" else "Stable updates"
        when = float(mixer.last_update_check or 0)
        if when <= 0:
            return f"{channel} · not looked for a new version yet"
        now = time.time() if now is None else now
        stamp = time.localtime(when)
        clock = time.strftime("%I:%M %p", stamp).lstrip("0")
        if time.strftime("%Y%m%d", stamp) == time.strftime("%Y%m%d", time.localtime(now)):
            return f"{channel} · last looked for a new version at {clock}"
        return f"{channel} · last looked for a new version on {time.strftime('%b %d', stamp)} at {clock}"
