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
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from . import launcher, looks, themes, ui_icons as icons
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
SETUP = "Audio"  # the setup check is at the foot of Audio (it is looked at when Audio is first opened)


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
        self._look(column)
        column.addWidget(_heading("Accent"))
        column.addWidget(_note("Highlights, selections and the panel edges. Listen stays blue, Broadcast orange and mute red."))
        column.addWidget(self.appearance.accent_row)
        self.readout_heading = _heading("Dial readout")
        self.readout_note = _note("The small live display under the number in every dial in the main window.")
        self.readout_clean_note = _note(
            "The Console look has a small live display inside every dial. The Clean look leaves it out."
        )
        for part in (self.readout_heading, self.readout_note, self.readout_clean_note, self.appearance.readout_area):
            column.addWidget(part)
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
        self._text_size(column)
        self._levels(column)

    def _look(self, column: QVBoxLayout) -> None:
        """0.15.0-beta.9: the look (Console or Clean) and, for Clean, how much glass and which background is under it."""
        w = self.window_
        look = self._group(
            column,
            "Look",
            "Console is the look Sluice has had since 0.14. Clean is quieter: rounded panels, plain type and round mute "
            "buttons. Both do exactly the same things.",
        )
        choice = QButtonGroup(self)
        for action in w.look_actions.values():
            self._bind(look, action, choice)
        glass = self._group(
            column,
            "Glass",
            "For the Clean look. At 0% the panels are solid. Higher shows more of the background, frosted under every panel; "
            "the words and dials keep a dark tint behind them at every strength.",
        )
        self.glass_slider = QSlider(Qt.Orientation.Horizontal)
        self.glass_slider.setRange(0, 100)
        self.glass_slider.setSingleStep(5)
        self.glass_slider.setPageStep(20)
        self.glass_slider.setFixedWidth(220)
        self.glass_slider.setAccessibleName("Glass strength")
        self.glass_value = QLabel("0%")
        self.glass_value.setObjectName("rowhint")
        self.glass_value.setFixedWidth(44)
        self.glass_value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        holder = QWidget()
        held = QHBoxLayout(holder)
        held.setContentsMargins(0, 0, 0, 0)
        held.setSpacing(10)
        held.addWidget(self.glass_slider)
        held.addWidget(self.glass_value)
        self.glass_row, _name = self._row(glass, "Glass strength", holder)
        self.glass_slider.valueChanged.connect(self._glass_moved)
        self.glass_slider.sliderReleased.connect(lambda: w.set_glass(self.glass_slider.value() / 100.0))
        back = self._group(
            column,
            "Background",
            "What shows under the glass (with Glass above 0%). Sluice's own are quiet on purpose: none uses the blue, orange, "
            "red or green that mean something on the dials. Your own picture is darkened and softened; the file is not changed.",
        )
        choice = QButtonGroup(self)
        self.wallpaper_buttons = [self._bind(back, action, choice) for action in w.wallpaper_actions.values()]
        self.picture_button = self._action_button(
            back,
            "Choose a picture\u2026",
            w.choose_picture_action,
            "Pick the picture file for My own picture",
            name="Your picture",
            hint="None chosen yet",
        )
        self.picture_hint = self.picture_button.parentWidget().findChild(QLabel, "rowhint")

    def _glass_moved(self, value: int) -> None:
        """The slider moved (dragged, or by the keyboard): show it at once; it is saved when the slider is let go (a key: now)."""
        self.glass_value.setText(f"{value}%")
        self.window_.set_glass(value / 100.0, save=not self.glass_slider.isSliderDown())

    def _refresh_look(self) -> None:
        mixer = self.window_.engine.mixer
        clean = mixer.look == looks.CLEAN
        self.glass_slider.blockSignals(True)
        self.glass_slider.setValue(round(mixer.glass * 100))
        self.glass_slider.blockSignals(False)
        self.glass_value.setText(f"{round(mixer.glass * 100)}%")
        self.glass_slider.setEnabled(clean)
        self.glass_slider.setToolTip(
            "How much of the background shows through the panels" if clean else "Choose the Clean look to use glass"
        )
        self.picture_button.setEnabled(clean)
        if self.picture_hint is not None:
            name = mixer.wallpaper_picture.rsplit("/", 1)[-1] if mixer.wallpaper_picture else ""
            self.picture_hint.setText(name or "None chosen yet")
        self.readout_heading.setVisible(True)
        self.readout_note.setVisible(not clean)
        self.readout_clean_note.setVisible(clean)
        self.appearance.readout_area.setVisible(not clean)

    def _text_size(self, column: QVBoxLayout) -> None:
        """0.15.0-beta.6: the console's text size (it starts from the system's)."""
        group = self._group(
            column,
            "Text size",
            "Makes every word and number in the main window bigger. It starts from your desktop's own text size.",
        )
        choice = QButtonGroup(self)
        for action in self.window_.text_size_actions.values():
            self._bind(group, action, choice)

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
            "Delay (audio buffer)",
            "How much sound PipeWire handles at a time. Less delay is snappier; more delay gives the audio system room, so fewer "
            "crackles. Under 20 ms nobody notices. It changes at once, is kept for the next start, and is put back as it was "
            "when Sluice quits. The Audio health panel suggests a change when it hears crackles.",
        )
        choice = QButtonGroup(self)
        for action in w.buffer_actions.values():
            self._bind(group, action, choice)
        limiters = self._group(  # 0.15.0-beta.6: from the Master column (a light under each dial says when they work)
            column,
            "Limiters",
            "A limiter stops sudden peaks from clipping. The light under each dial in the main window says when it works.",
        )
        for action in getattr(w, "limiter_actions", {}).values():
            self._bind(limiters, action)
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
        """0.15.0-beta.6: one question, "How should Sluice run?" (run_modes); Custom shows the four groups it sets."""
        from . import run_modes

        w = self.window_
        ask = self._group(column, "How should Sluice run?")
        self.run_group = QButtonGroup(self)
        self.run_buttons: dict = {}
        for key in run_modes.ORDER:
            button = QRadioButton(run_modes.NAMES[key])
            button.setToolTip(run_modes.HINTS[key])
            self.run_group.addButton(button)
            self.run_buttons[key] = button
            row = QFrame()
            row.setObjectName("settingsrow")
            row.setProperty("first", ask.count() == 0)
            box = QVBoxLayout(row)
            box.setContentsMargins(16, 8, 16, 8)
            box.setSpacing(2)
            box.addWidget(button)
            hint = QLabel(run_modes.HINTS[key])
            hint.setObjectName("rowhint")
            hint.setWordWrap(True)
            hint.setContentsMargins(26, 0, 0, 0)
            box.addWidget(hint)
            row.setMinimumHeight(52)
            ask.addWidget(row)
            button.clicked.connect(lambda _c=False, k=key: self._pick_run_mode(k))
        self.run_what = _note("")
        column.addWidget(self.run_what)
        self.run_no_tray = _note(
            "This desktop has no system tray, so Always ready can't hide Sluice there: pick Ready, in the taskbar."
        )
        column.addWidget(self.run_no_tray)
        # Custom: the four groups the answers set
        self.run_custom = QWidget()
        custom = QVBoxLayout(self.run_custom)
        custom.setContentsMargins(0, 0, 0, 0)
        custom.setSpacing(10)
        login = self._group(custom, "When I log in")
        group = QButtonGroup(self)
        for action in w.autostart_actions.values():
            self._bind(login, action, group)
        closing = self._group(custom, "When I close the window")
        group = QButtonGroup(self)
        for action in w.close_actions.values():
            self._bind(closing, action, group)
        minimizing = self._group(custom, "When I minimize the window", "Hiding in the tray needs a system tray on your desktop.")
        group = QButtonGroup(self)
        for action in w.minimize_actions.values():
            self._bind(minimizing, action, group)
        self.no_tray = _note(w.no_tray_note.text())
        custom.addWidget(self.no_tray)
        clicks = self._group(custom, "Tray icon click")
        group = QButtonGroup(self)
        for action in w.tray_click_actions.values():
            self._bind(clicks, action, group)
        column.addWidget(self.run_custom)
        tray = self._group(
            column,
            "On Air panel",
            "The On Air panel has your mic, what OBS hears, Hear my stream and Mute stream, in a small window. Open it with "
            "the On Air button in the top bar, Ctrl+Shift+O while Sluice's window is in front, or a middle-click on the tray "
            "icon. Drag it to move it.",
        )
        self._bind(tray, w.pin_action)
        # 0.15.0-beta.10: Ctrl+Shift+O and Ctrl+M only work in Sluice's own windows (the text above suggested otherwise).
        # From anywhere, the desktop runs Sluice's two actions; KDE lists them with keys to start with.
        keys = self._group(
            column,
            "Shortcuts from anywhere",
            f"On Air panel: {launcher.GLOBAL_KEYS['OnAir']}. Mute my microphone: {launcher.GLOBAL_KEYS['MuteMic']}. These work "
            "while you are in a game or another program. They are in KDE's System Settings › Keyboard › Shortcuts, under "
            "Sluice, where you can change them; if they are not there yet, log out and in once. On other desktops, give a "
            "key to the commands “sluice --on-air” and “sluice --mute-mic”. Sluice must be in the applications menu.",
        )
        self._action_button(
            keys,
            "Open the desktop's shortcuts",
            w.open_desktop_shortcuts,
            "Open KDE's shortcut settings (System Settings › Keyboard › Shortcuts)",
            name="System-wide shortcuts",
            hint="Set by your desktop, not by Sluice",
        )
        menu = self._group(column, "Applications menu")
        self._bind(menu, w.launcher_action)
        ignored = self._group(column, "Ignored warnings")
        self.ignored_button = QPushButton("Show them again")
        self.ignored_button.clicked.connect(lambda _c=False: self._show_ignored())
        self.ignored_row, self.ignored_name = self._row(ignored, "No warnings are ignored", self.ignored_button)
        self._custom_open = False

    def _pick_run_mode(self, key: str) -> None:
        if key == "custom":
            self._custom_open = True
        else:
            self._custom_open = False
            self.window_.set_run_mode(key)
        self.refresh()

    def _show_ignored(self) -> None:
        self.window_.engine.show_ignored_again()
        self.window_.say("Ignored warnings will show again.")
        self.refresh()

    def _refresh_run_mode(self) -> None:
        from . import run_modes

        w = self.window_
        mode = w.run_mode()
        shown = "custom" if (mode == "custom" or self._custom_open) else mode
        self.run_buttons[shown].setChecked(True)
        tray = w._tray_possible()
        self.run_buttons["always"].setEnabled(tray or mode == "always")
        self.run_no_tray.setVisible(not tray)
        self.run_custom.setVisible(shown == "custom")
        self.run_what.setText(run_modes.WHAT_HAPPENS.get(shown, ""))
        self.run_what.setVisible(bool(run_modes.WHAT_HAPPENS.get(shown, "")))
        count = len(w.engine.ignored_warnings())
        self.ignored_name.setText(
            "No warnings are ignored" if not count else f"{count} warning{'s are' if count != 1 else ' is'} ignored"
        )
        self.ignored_button.setEnabled(bool(count))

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
        """Set up your apps (0.15.0-beta.4): what needs a look, then a card per app with numbered steps, a live checklist and
        its switch (see ui_appsetup). A beta tester: "this is supposed to be simple"."""
        from .ui_appsetup import AppSetupPage

        column.addWidget(
            _note(
                "Most apps need nothing: leave their speaker and microphone on Default. Sluice is the default, puts every "
                "app on its channel, and does the rest below by itself."
            )
        )
        self.apps_page = AppSetupPage(self)
        column.addWidget(self.apps_page)

    def _refresh_apps_if_shown(self) -> None:
        if self.isVisible() and self.sections.currentRow() == SECTIONS.index(APPS):
            self.apps_page.refresh()

    def scroll_to_card(self, key: str) -> None:
        """Bring a card of Set up your apps into view (a problem's Show me)."""
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QScrollArea

        def go() -> None:
            for frame in self.apps_page.findChildren(QFrame, "setupcard"):
                if frame.property("card") == key:
                    area = frame.parentWidget()
                    while area is not None and not isinstance(area, QScrollArea):
                        area = area.parentWidget()
                    if area is not None:
                        area.ensureWidgetVisible(frame, 0, 40)
                    return

        QTimer.singleShot(0, self, go)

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
            "the newest (at start and every hour, unless you turn that off under Updates), when you press Check now, and "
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
        self._refresh_look()
        for button in self.findChildren(
            QAbstractButton
        ):  # 0.14.0-beta.2: a tooltip on every control (the choices say it in full)
            if not button.toolTip():
                button.setToolTip(plain(button.accessibleName() or button.text()))
        self.no_tray.setVisible(w.no_tray_note.isVisible())
        w._refresh_background_menu()
        self._refresh_run_mode()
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
        self.apps_page.refresh()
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
