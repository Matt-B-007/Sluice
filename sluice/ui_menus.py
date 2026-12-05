# SPDX-License-Identifier: GPL-3.0-or-later
"""The menus of the main window, and the menus' refreshers.

The window's actions, grouped as File, Mixer, Window, Settings and Help. They are shown by the ☰ panel (``ui_panel``) and the Settings
window (``ui_settings``), which is bound to the same actions, so each setting is done in one place. 0.12.0: there is no menu bar
any more (it was the Original skin's); the groups are kept only to hold the actions and their shortcuts.

Part of the main window, split out of ``ui.py``: ``MainWindow`` inherits this class, so every method here is still a method of the window."""

from __future__ import annotations

import logging
from functools import partial
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QAction, QActionGroup, QDesktopServices, QKeySequence
from PySide6.QtWidgets import QDialog, QLabel, QMenu, QMessageBox, QWidgetAction

from . import looks, ui_dialog

from .model import BUFFER_CHOICES, MONITOR, STREAM
from .ui_base import DISCORD_URL, PROJECT_URL, default_size

log = logging.getLogger("sluice.ui")


MENU_HEADING = "menuheading"


def heading(menu: QMenu, text: str) -> QAction:
    """A small heading over a group of menu items (0.11.6). Qt's own section headings show only as a line with this style sheet,
    which left a blank band at the top of a menu; this one shows its words. It cannot be chosen."""
    label = QLabel(text)  # (0.15.0-beta.3: in the Settings headings' style, not capitals)
    label.setObjectName(MENU_HEADING)
    action = QWidgetAction(menu)
    action.setDefaultWidget(label)
    action.setEnabled(False)
    action.setText(text)
    action.setProperty("heading", True)
    if any(not a.property("heading") for a in menu.actions()):
        label.setProperty("first", False)
    else:
        label.setProperty("first", True)
    menu.addAction(action)
    return action


SHORTCUT_GAP = 24  # pixels at least between an item's name and its shortcut, in every menu


def keep_shortcut_gap(menu: QMenu) -> None:
    """Make ``menu`` wide enough that every shortcut sits at least SHORTCUT_GAP from the longest name (0.11.6). Qt puts the names
    on the left and the shortcuts on the right, and with a style sheet it can leave only a few pixels between them in a narrow menu
    (it did beside Settings…); a wider menu moves the shortcuts away."""
    metrics = menu.fontMetrics()
    names = [
        metrics.horizontalAdvance(plain(a.text()) + "\u2026" * a.text().endswith("\u2026"))
        for a in menu.actions()
        if a.isVisible() and not a.isSeparator() and not a.property("heading")
    ]
    keys = [
        metrics.horizontalAdvance(a.shortcut().toString(QKeySequence.SequenceFormat.NativeText))
        for a in menu.actions()
        if a.isVisible() and not a.shortcut().isEmpty()
    ]
    if not names or not keys:
        return
    # the item's padding on both sides, room for a tick or a submenu arrow, the menu's own padding and border
    menu.setMinimumWidth(max(names) + SHORTCUT_GAP + max(keys) + 2 * 24 + 2 * 22 + 2 * 9)


def watch_shortcut_gaps(menu: QMenu) -> None:
    keep_shortcut_gap(menu)  # now, and again whenever it opens (items can change)
    menu.aboutToShow.connect(lambda menu=menu: keep_shortcut_gap(menu))
    for action in menu.actions():
        if action.menu() is not None:
            watch_shortcut_gaps(action.menu())


from .ui_base import plain  # noqa: E402,F401  (here too, for the callers that import it from the menus)


class MenusMixin:
    def _action(self, menu: QMenu, text: str, slot, shortcut=None, checkable: bool = False) -> QAction:
        action = menu.addAction(text)
        action.setCheckable(checkable)
        if shortcut is not None:
            action.setShortcut(QKeySequence(shortcut))
            self.addAction(
                action
            )  # the menu bar is out of sight (the menu button holds the menus): shortcuts belong to the window
        action.triggered.connect(lambda _checked=False: slot())
        return action

    def _build_menus(self) -> None:
        """The menus (0.11.6): each split into small groups under a heading, in the order other desktop apps use. A "…" ends only
        an item that opens a window or asks something; toggles, choices, links and submenus have none. Each thing lives in exactly
        one group (tests/test_crash_trail_and_menus.py checks it). The groups are never shown as menus themselves (0.12.0)."""
        self.action_groups: list = []

        def holder(title: str) -> QMenu:
            menu = QMenu(title, self)
            self.action_groups.append(menu)
            return menu

        # File: your settings and files, and Quit.
        file_menu = holder("&File")
        self.save_settings_action = self._action(file_menu, "&Save settings", self.save_settings, "Ctrl+S")
        file_menu.addSeparator()
        self.import_action = self._action(file_menu, "&Import settings\u2026", self.import_settings)
        self.export_action = self._action(file_menu, "&Export settings\u2026", self.export_settings)
        self.restore_menu = file_menu.addMenu("&Restore earlier settings")
        self.restore_menu.aboutToShow.connect(self._fill_restore_menu)
        self.reset_action = self._action(file_menu, "Reset all se&ttings to the defaults\u2026", self.reset_settings)
        self.folders_menu = folders = file_menu.addMenu("Open &folder")
        folders.addAction("&Settings", self.open_settings_folder)
        folders.addAction("&Logs", self.open_log_folder)
        file_menu.addSeparator()
        # 0.15.0: the File menu at the top left holds the things done now and then (the plan's list); built further down
        self.file_menu = file_menu
        file_menu.aboutToShow.connect(self._refresh_file_menu)

        # Mixer: what you do while mixing, in three groups.
        mixer_menu = holder("&Mixer")
        heading(mixer_menu, "Channels")
        self.add_channel_action = self._action(mixer_menu, "&Add channel\u2026", self.add_channel, "Ctrl+N")
        self.refresh_action = self._action(mixer_menu, "Refresh &devices and apps", self.refresh_now, "F5")
        heading(mixer_menu, "Mixes")
        # 0.15.0: what OBS can record is listed in Settings (0.15.0-beta.3: Set up your apps, which also says how each app is set up)
        self.own_devices_action = self._action(mixer_menu, "Set up your &apps and OBS\u2026", self.open_app_setup)
        # 0.15.0-beta.3: what Sluice sets up in other apps by itself (Settings › Set up your apps)
        self.obs_auto_action = QAction("OBS gets all your channels", self)
        self.obs_auto_action.setCheckable(True)
        self.obs_auto_action.setToolTip(
            "When OBS records Desktop Audio and nothing else from Sluice, its Desktop Audio gets every channel except your "
            "mic, at your Broadcast levels. With Mic/Aux on Default (Sluice: Mic) the stream has everything, once."
        )
        self.obs_auto_action.triggered.connect(lambda on: self.engine.set_obs_desktop_auto(on))
        self.voice_mic_action = QAction("Voice apps use Sluice: Mic", self)
        self.voice_mic_action.setCheckable(True)
        self.voice_mic_action.setToolTip(
            "Discord, Zoom, Teams and browser calls set to your microphone by name are switched to Sluice: Mic, so your "
            "effects and Sluice's mute reach them. Undo leaves one app alone."
        )
        self.voice_mic_action.triggered.connect(lambda on: self.engine.set_voice_mic_auto(on))
        heading(mixer_menu, "Quick mutes")
        self.mic_action = self._action(mixer_menu, "Mute my &microphone", self.toggle_mic_mute, "Ctrl+M", checkable=True)
        self.mute_actions = {}
        used = {"a", "f", "o", "m", "h"}  # the Alt-key letters the other items take
        for mix in self.engine.mixer.mixes:
            shortcut = {MONITOR: "Ctrl+Shift+L", STREAM: "Ctrl+Shift+B"}.get(mix.id, "")
            letter = next(
                (c for c in mix.label if c.isalnum() and c.lower() not in used), ""
            )  # first letter of the name nobody has yet
            used.add(letter.lower())
            text = f"Mute {mix.label.replace(letter, '&' + letter, 1)}" if letter else f"Mute {mix.label}"
            self.mute_actions[mix.id] = self._action(
                mixer_menu, text, partial(self.toggle_mix_mute, mix.id), shortcut or None, checkable=True
            )
        # H for hear: kept away from Ctrl+Shift+B (Mute Broadcast), which does nearly the opposite
        self.hear_action = self._action(mixer_menu, "&Hear my stream", self.toggle_hear_broadcast, "Ctrl+H", checkable=True)
        mixer_menu.aboutToShow.connect(self._refresh_mixer_menu)

        # Window: which dials show, the desktop widgets, and the window itself. (0.14.0: the console is the only layout; Ctrl+1,
        # Ctrl+2 and Ctrl+3, which chose Columns, Rows and the compact list, now choose the dials, like the switch in the top bar.)
        view_menu = holder("&Window")
        heading(view_menu, "Dials")
        self.layout_actions = {}
        layout_group = QActionGroup(self)
        for key, text, keys in (
            ("monitor", "&Listen dials only", "Ctrl+1"),
            ("stream", "&Broadcast dials only", "Ctrl+2"),
            ("both", "B&oth (every mix)", "Ctrl+3"),
        ):
            action = self._action(view_menu, text, partial(self.set_focus_mix, key), keys, checkable=True)
            action.setActionGroup(layout_group)
            self.layout_actions[key] = action
        # 0.12.3: levels in dB, percent (as KDE's volume slider) or both
        units_menu = view_menu.addMenu("Show le&vels as")
        self.units_actions = {}
        units_group = QActionGroup(self)
        for key, text in (
            ("both", "Percent and dB (50% · -18 dB)"),
            ("db", "dB only (-18 dB)"),
            ("percent", "Percent only (50%, as your desktop's volume)"),
        ):
            action = self._action(units_menu, text, partial(self.set_level_units, key), checkable=True)
            action.setActionGroup(units_group)
            self.units_actions[key] = action
        units_menu.aboutToShow.connect(self._refresh_view_menu)
        # 0.15.0-beta.6: the console's text size
        size_menu = view_menu.addMenu("&Text size")
        self.text_size_actions = {}
        size_group = QActionGroup(self)
        for key, text in (("normal", "Normal"), ("large", "Large (115%)"), ("larger", "Larger (130%)")):
            action = self._action(size_menu, text, partial(self.set_text_size, key), checkable=True)
            action.setActionGroup(size_group)
            self.text_size_actions[key] = action
        size_menu.aboutToShow.connect(self._refresh_view_menu)
        heading(view_menu, "Appearance")
        # 0.15.0-beta.9: the look (Console or Clean) and, for Clean, the background under its glass
        look_menu = view_menu.addMenu("&Look")
        look_menu.setToolTipsVisible(True)
        look_group = QActionGroup(self)
        self.look_actions = {}
        for key, text, tip in (
            (looks.CONSOLE, "&Console", "Cut corners, capitals and glowing dials: the look Sluice has had since 0.14"),
            (looks.CLEAN, "C&lean", "Rounded panels, plain type and round mute buttons; it can be glass (Settings › Appearance)"),
        ):
            action = self._action(look_menu, text, partial(self.set_look, key), checkable=True)
            action.setToolTip(tip)
            action.setActionGroup(look_group)
            self.look_actions[key] = action
        look_menu.aboutToShow.connect(self._refresh_view_menu)
        wall_menu = view_menu.addMenu("&Background (Clean look)")
        wall_group = QActionGroup(self)
        self.wallpaper_actions = {}
        for key in looks.WALLPAPER_KEYS:
            slot = self.use_wallpaper_picture if key == looks.PICTURE else partial(self.set_wallpaper, key)
            action = self._action(wall_menu, looks.WALLPAPER_NAMES[key], slot, checkable=True)
            action.setActionGroup(wall_group)
            self.wallpaper_actions[key] = action
        self.choose_picture_action = self._action(wall_menu, "&Choose a picture\u2026", self.choose_wallpaper_picture)
        wall_menu.aboutToShow.connect(self._refresh_view_menu)
        self.accent_menu = view_menu.addMenu("&Accent colour")
        accent_group = QActionGroup(self)
        self.accent_actions = {}
        for key, text in (
            ("plasma", "&Plasma (violet)"),
            ("arc", "&Arc (cyan)"),
            ("nebula", "&Nebula (pink)"),
            ("toxic", "&Toxic (lime)"),
            ("solar", "&Solar (yellow)"),
            ("chrome", "&Chrome (silver)"),
        ):
            action = self._action(self.accent_menu, text, partial(self.set_accent, key), checkable=True)
            action.setActionGroup(accent_group)
            self.accent_actions[key] = action
        self.accent_menu.aboutToShow.connect(self._refresh_view_menu)
        self._action(view_menu, "Dial &readout\u2026", lambda: self.open_settings("Appearance"))
        self.smoothness_menu = view_menu.addMenu("&Smoothness")  # 0.14.0-beta.3
        self.smoothness_menu.setToolTipsVisible(True)
        smooth_group = QActionGroup(self)
        self.smoothness_actions = {}
        for key, text, tip in (
            ("light", "&Light (15 frames a second)", "The least CPU: the dials move 15 times a second"),
            ("smooth", "&Smooth (30 frames a second)", "The default: the dials move 30 times a second"),
            ("max", "&Max (follows the audio)", "As often as new levels arrive (about 45 times a second): a little more CPU"),
        ):
            action = self._action(self.smoothness_menu, text, partial(self.set_smoothness, key), checkable=True)
            action.setActionGroup(smooth_group)
            action.setToolTip(tip)
            self.smoothness_actions[key] = action
        self.smoothness_menu.aboutToShow.connect(self._refresh_view_menu)
        self.reduce_action = self._action(
            view_menu, "Re&duce effects", lambda: self.set_reduce_effects(self.reduce_action.isChecked()), checkable=True
        )
        self.reduce_action.setToolTip("No glow or turning rings; the dial readouts hold still")
        heading(view_menu, "Desktop")
        self.widgets_menu = view_menu.addMenu("Desktop wid&gets")
        self.widgets_menu.setToolTipsVisible(True)
        self.widgets_menu.aboutToShow.connect(self._fill_widgets_menu)
        self.widgets_toggle_action = self._action(view_menu, "Show or hide &my widgets", self.toggle_my_widgets, "Ctrl+Shift+W")
        # 0.15.0-beta.8: the On Air panel from the window too (it opened only from the tray icon)
        self.on_air_action = self._action(
            view_menu, "&On Air panel", lambda: self.toggle_on_air_panel(source="window menu"), "Ctrl+Shift+O"
        )
        self.widgets_toggle_action.setToolTip("Closes the desktop widgets that are open, or opens again the ones you had")
        heading(view_menu, "Window")
        self.fullscreen_action = self._action(view_menu, "F&ull screen", self.toggle_fullscreen, "F11", checkable=True)
        self.reset_size_action = self._action(view_menu, "Reset &window size", self.reset_window_size, "Ctrl+0")
        self.hide_action = self._action(view_menu, "&Hide to tray", self.hide_to_tray, "Ctrl+W")
        view_menu.aboutToShow.connect(self._refresh_view_menu)

        # Settings: the same groups as the Settings window, which shows them.
        self.settings_menu = settings_menu = holder("&Settings")
        heading(settings_menu, "Startup and background")
        background = settings_menu.addMenu("&Running in the background")
        heading(background, "When I log in")
        group = QActionGroup(self)
        self.autostart_actions = {}
        for key, text in (
            ("off", "Do not start automatically"),
            ("window", "Start with the window open"),
            ("minimized", "Start minimized"),
        ):  # the last label says where it goes: see _refresh_background_menu
            action = background.addAction(text)
            action.setCheckable(True)
            action.setActionGroup(group)
            action.triggered.connect(lambda _c=False, key=key: self.set_autostart(key))
            self.autostart_actions[key] = action
        heading(background, "When I close the window")
        close_group = QActionGroup(self)
        self.close_actions = {}
        for key, text in (
            ("quit", "Quit Sluice"),
            ("minimize", "Keep running in the taskbar"),
            ("tray", "Keep running in the tray"),
        ):
            action = background.addAction(text)
            action.setCheckable(True)
            action.setActionGroup(close_group)
            action.triggered.connect(lambda _c=False, key=key: self.set_close_action(key))
            self.close_actions[key] = action
        # 0.15.0-beta.3: what minimizing does (the taskbar, as in any app, unless the person picks the tray)
        heading(background, "When I minimize the window")
        minimize_group = QActionGroup(self)
        self.minimize_actions = {}
        for key, text in ((False, "Keep it in the taskbar"), (True, "Hide it in the tray")):
            action = background.addAction(text)
            action.setCheckable(True)
            action.setActionGroup(minimize_group)
            action.triggered.connect(lambda _c=False, key=key: self.set_minimize_to_tray(key))
            self.minimize_actions[key] = action
        background.addSeparator()
        self.no_tray_note = background.addAction(
            "This desktop has no system tray, so \u201ctray\u201d falls back to the taskbar."
        )
        self.no_tray_note.setEnabled(False)
        background.aboutToShow.connect(self._refresh_background_menu)
        self.background_menu = background
        self.launcher_action = self._action(
            settings_menu, "Add Sluice to the &applications menu", self.toggle_launcher, checkable=True
        )
        # 0.15.0: what a click on the tray icon opens (beta.8: a middle-click opens the other), and the On Air panel's pin
        heading(settings_menu, "Tray icon")
        tray_group = QActionGroup(self)
        self.tray_click_actions = {}
        for key, text in (
            ("panel", "A click opens the &On Air panel (middle-click: the window)"),
            ("window", "A click opens the &window (middle-click: the On Air panel)"),
        ):
            action = self._action(settings_menu, text, partial(self.set_tray_click, key), checkable=True)
            action.setActionGroup(tray_group)
            self.tray_click_actions[key] = action
        self.pin_action = self._action(
            settings_menu, "&Keep the On Air panel open when I click elsewhere", self.toggle_panel_pin, checkable=True
        )
        self.pin_action.setToolTip("The panel's Pin button does the same. Escape or \u00d7 closes it")
        heading(settings_menu, "Audio")
        buffer_menu = settings_menu.addMenu("&Delay (audio buffer)")
        self.buffer_actions = {}
        labels = {  # 0.15.0-beta.6: in milliseconds of delay first (at 48 kHz), the frames after
            256: "5 ms (256 frames): the least delay, the most work",
            512: "11 ms (512 frames): the default",
            1024: "21 ms (1024 frames): fewer crackles",
            2048: "43 ms (2048 frames): the fewest crackles, the most delay",
        }
        for frames in BUFFER_CHOICES:
            self.buffer_actions[frames] = self._action(
                buffer_menu, labels[frames], partial(self.set_buffer, frames), checkable=True
            )
        buffer_menu.aboutToShow.connect(self._refresh_buffer_menu)
        # 0.15.0-beta.6: the master limiters, here (their buttons left the Master column: they stay on, and a light under each
        # dial says when they work)
        self.limiter_actions = {}
        for mix in self.engine.mixer.mixes:
            where = {"monitor": "your headphones (Listen)", "stream": "your stream (Broadcast)"}.get(mix.id, mix.label)
            action = self._action(settings_menu, f"Limiter on {where}", partial(self._toggle_limiter, mix.id), checkable=True)
            action.setChecked(bool(mix.limiter))
            action.setToolTip("Stops sudden peaks from clipping. Leave it on unless another limiter comes after Sluice")
            self.limiter_actions[mix.id] = action
        self.controllers_heading = heading(settings_menu, "Controllers")
        self.controllers_heading.setVisible(False)  # until attach_controls() puts its item under it
        # "MIDI controllers and Stream Deck…" is put here by attach_controls(), in front of the next heading.
        self.controllers_separator = heading(settings_menu, "Updates")
        self.auto_update_action = self._action(
            settings_menu, "&Update automatically when a new version is found", self.toggle_auto_update, checkable=True
        )
        self.check_daily_action = self._action(
            settings_menu, "Look for a new version at &start and every hour", self.toggle_check_daily, checkable=True
        )
        self.check_daily_action.setToolTip(
            "Shows an Update button at the top right when there is one. Nothing is downloaded until you choose to."
        )
        self.notify_action = self._action(
            settings_menu, "Tell me with a desktop &notification", self.toggle_update_notify, checkable=True
        )
        self.notify_action.setToolTip("Once for each new version, and never while OBS records")
        self._action(settings_menu, "&Check for updates\u2026", self.check_for_updates)
        self.rollback_action = self._action(settings_menu, "&Go back to the previous version\u2026", self.rollback_update)
        # 0.12.2: which versions to look for (a list of choices, like Audio buffer)
        channel_menu = settings_menu.addMenu("Which &versions")
        self.channel_actions = {
            "stable": self._action(
                channel_menu, "Stable: tested releases (recommended)", partial(self.set_update_channel, "stable"), checkable=True
            ),
            "beta": self._action(
                channel_menu,
                "Beta: new features first, may have rough edges",
                partial(self.set_update_channel, "beta"),
                checkable=True,
            ),
        }
        channel_menu.aboutToShow.connect(self._refresh_settings_menu)
        settings_menu.aboutToShow.connect(self._refresh_settings_menu)

        # Help: learning it, when something is wrong, the community, and about.
        self.help_menu = holder("&Help")
        self.help_menu.setToolTipsVisible(True)
        # 0.13.1: the House Standard's Help menu, in its order; Sluice's own items follow
        self.report_action = report_action = self._action(self.help_menu, "&Report a problem\u2026", self.open_report_dialog)
        report_action.setToolTip(
            "Write what happened, see exactly what the report holds, and save, copy or send it. "
            "Nothing is sent until you choose to."
        )
        self.problem_action = report_action  # (the same item: 0.12 had a separate link)
        self.whats_new_action = self.help_menu.addAction("&What's new", self.show_whats_new)
        self.shortcuts_action = self._action(self.help_menu, "&Keyboard shortcuts", self.show_shortcuts, "F1")
        self.tour_action = self.help_menu.addAction("Show the &tour", self.show_tour)
        self.setup_again_action = self.help_menu.addAction("&Run setup again", self.run_setup_again)  # 0.15.0-beta.6
        self.about_action = self.help_menu.addAction("&About Sluice", self.show_about)
        heading(self.help_menu, "Sluice")
        self.glitch_action = self._action(self.help_menu, "I heard a &glitch", self.mark_glitch, "Ctrl+Shift+G")
        self.discord_action = self.help_menu.addAction("Join the &Discord", partial(self.open_link, DISCORD_URL))
        self.github_action = self.help_menu.addAction("Project page on Git&Hub", partial(self.open_link, PROJECT_URL))
        self.uninstall_action = QAction("&Uninstall Sluice\u2026", self)  # (in Settings > About & uninstall)
        self.uninstall_action.triggered.connect(self.uninstall_app)

        self.open_settings_action = QAction("Setti&ngs\u2026", self)  # the Settings button beside File; Ctrl+, opens it
        self.open_settings_action.setShortcut(QKeySequence("Ctrl+,"))
        self.open_settings_action.triggered.connect(lambda _c=False: self.open_settings())
        self.addAction(self.open_settings_action)
        # (moved here from the Mixer and Window groups, so each lives in one place)
        mixer_menu.removeAction(self.refresh_action)
        view_menu.removeAction(self.widgets_menu.menuAction())
        view_menu.removeAction(self.fullscreen_action)
        view_menu.removeAction(self.hide_action)
        file_menu.addAction(self.refresh_action)
        file_menu.addMenu(self.widgets_menu)
        file_menu.addAction(self.fullscreen_action)
        file_menu.addAction(self.hide_action)
        file_menu.addSeparator()
        self.quit_action = self._action(file_menu, "&Quit", self.quit_app, "Ctrl+Q")
        # 0.15.0-beta.3: an icon on each row of File and Help, as each section in Settings has one
        from . import ui_icons

        for action, icon in (
            (self.save_settings_action, "save"),
            (self.import_action, "folder"),
            (self.export_action, "save"),
            (self.restore_menu.menuAction(), "refresh"),
            (self.reset_action, "power"),
            (self.folders_menu.menuAction(), "folder"),
            (self.refresh_action, "refresh"),
            (self.widgets_menu.menuAction(), "widgets"),
            (self.fullscreen_action, "fullscreen"),
            (self.hide_action, "tray"),
            (self.quit_action, "quit"),
            (self.report_action, "bug"),
            (self.whats_new_action, "star"),
            (self.shortcuts_action, "keyboard"),
            (self.tour_action, "checklist"),
            (self.setup_again_action, "checklist"),
            (self.about_action, "info"),
            (self.glitch_action, "pulse"),
            (self.discord_action, "chat"),
            (self.github_action, "globe"),
        ):
            action.setIcon(ui_icons.themed_icon(icon, "text2"))
        for menu in self.action_groups:
            watch_shortcut_gaps(menu)
        from . import ui_command

        ui_command.install(self)  # 0.13.1: Ctrl+K command search and ? for the shortcuts page

    def open_report_dialog(self) -> None:
        """Help > Report a problem (0.13.1)."""
        from .ui_report import ReportDialog

        old = getattr(self, "report_dialog", None)
        if old is not None:
            if old.isVisible():  # already open: bring it forward rather than open a second one
                old.raise_()
                old.activateWindow()
                return
            old.deleteLater()  # 0.15.0-beta.3: let the last one go (each kept its whole report text, ~3 MB, for the session)
        self.report_dialog = ReportDialog(self)
        self.report_dialog.show()

    def run_setup_again(self) -> None:
        """0.15.0-beta.6: Help › Run setup again: the welcome screen, with your current answers."""
        mixer = self.engine.mixer
        if "firstrun" in mixer.hints_seen:
            mixer.hints_seen.remove("firstrun")
        self._welcome_again = True
        self._update_first_run()
        console = getattr(self, "console", None)
        if console is not None and getattr(console, "scroll", None) is not None:
            console.scroll.verticalScrollBar().setValue(0)

    def show_tour(self) -> None:
        """Help > Show the tour (0.13.1)."""
        from .ui_tour import Tour

        self.tour = Tour(self)
        self.tour.show()

    def toggle_my_widgets(self) -> None:
        """Ctrl+Shift+W: put the open desktop widgets away (remembered with the settings, so this survives a restart or an update),
        or bring the same ones back where they were."""
        desktop, mixer = self.desktop, self.engine.mixer
        if desktop.open_widgets:
            mixer.hidden_widgets = [dict(spec) for spec in mixer.desktop_widgets]
            desktop.close_all(forget=True)
            self.say("Desktop widgets put away. Ctrl+Shift+W brings them back.")
            return
        specs, mixer.hidden_widgets = list(mixer.hidden_widgets), []
        if not specs:
            self.say("No desktop widgets to bring back. Choose some in Settings > Appearance.")
            return
        for spec in specs:
            desktop.reopen(spec)

    def show_panel(self) -> None:
        """0.15.0: the File menu (the ☰ panel is gone); kept for the shortcuts and controllers that opened the panel."""
        self._pop_menu(self.file_menu, self.file_button)

    def open_app_setup(self) -> None:
        """0.15.0-beta.3: Settings › Set up your apps (the tour's step, a warning's How to fix, the Mixer menu)."""
        self.open_settings("Set up your apps")

    def open_settings(self, section: str = "") -> None:
        """The Settings window (one, kept): Appearance, Audio, Startup and background, Controllers and Updates."""
        from .ui_settings import SettingsWindow

        if getattr(self, "settings_window", None) is None:
            self.settings_window = SettingsWindow(self)
        self.settings_window.open_at(section)

    def _refresh_view_menu(self) -> None:
        self.fullscreen_action.setChecked(self.isFullScreen())
        for key, action in getattr(self, "units_actions", {}).items():
            action.setChecked(self.engine.mixer.level_units == key)
        size = self.engine.mixer.text_size or system_text_size()
        for key, action in getattr(self, "text_size_actions", {}).items():
            action.setChecked(key == size)
        self.reduce_action.setChecked(self.engine.mixer.reduce_effects)
        for key, action in getattr(self, "smoothness_actions", {}).items():
            action.setChecked(key == self.engine.mixer.smoothness)
        for key, action in getattr(self, "accent_actions", {}).items():
            action.setChecked(self.engine.mixer.accent == key)
        for key, action in getattr(self, "look_actions", {}).items():
            action.setChecked(self.engine.mixer.look == key)
        for key, action in getattr(self, "wallpaper_actions", {}).items():
            action.setChecked(self.engine.mixer.wallpaper == key)
            action.setEnabled(self.engine.mixer.look == looks.CLEAN)
        if hasattr(self, "choose_picture_action"):
            self.choose_picture_action.setEnabled(self.engine.mixer.look == looks.CLEAN)

    def _fill_widgets_menu(self) -> None:
        """Small windows to leave on the desktop: tick one to show it, untick to close it."""
        menu = self.widgets_menu
        menu.clear()
        items = [("Microphone mute button", "mic", None, None, "A round button: click it to mute or unmute your microphone")]
        for mix in self.engine.mixer.mixes:
            items.append(
                (
                    f"{mix.label} volume dial",
                    "dial",
                    mix.id,
                    None,
                    f"A dial for the {mix.label} main level: scroll to change it, click to mute",
                )
            )
        items.append(("Channel list", "strip", None, None, "Every channel on one line, in a small window"))
        self._widget_items(menu, items)
        menu.addSeparator()  # 0.11.5: one mix or one channel, with its sliders
        items = [
            (f"{mix.label} mix", "mix", mix.id, None, f"The {mix.label} mix with its slider, Mute and the Limiter")
            for mix in self.engine.mixer.mixes
        ]
        self._widget_items(menu, items)
        channels = menu.addMenu("Channels")
        channels.setToolTipsVisible(True)
        self._widget_items(
            channels,
            [
                (channel.label, "channel", None, channel.id, f"{channel.label} with a slider and a mute button for each mix")
                for channel in self.engine.mixer.channels
            ],
        )
        menu.addSeparator()
        close_all = menu.addAction("Close all widgets", lambda: self.desktop.close_all(forget=True))
        close_all.setEnabled(bool(self.desktop.open_widgets))

    def _widget_items(self, menu, items) -> None:
        for text, kind, mix, channel, tip in items:
            action = menu.addAction(text)
            action.setCheckable(True)
            action.setChecked(self.desktop.is_open(kind, mix, channel))
            action.setToolTip(tip)
            action.triggered.connect(
                lambda _c=False, kind=kind, mix=mix, channel=channel: self._toggle_desktop_widget(kind, mix, channel)
            )

    def _toggle_desktop_widget(self, kind: str, mix, channel=None) -> None:
        was_open = self.desktop.is_open(kind, mix, channel)
        self.desktop.toggle(kind, mix, channel)
        if not was_open and not self.desktop.is_open(kind, mix, channel):
            self.say("That is as many widgets as Sluice keeps. Close one first.")

    def uninstall_app(self) -> None:
        """Two ways to remove Sluice, each showing exactly what it removes; then Sluice closes and a separate process does it."""
        import subprocess

        from . import uninstall

        if "Demo" in self.engine.io.label:
            self.say("Demo mode changes nothing, so there is nothing to uninstall here.")
            return
        from .ui_uninstall import UninstallDialog

        self.uninstall_dialog = dialog = UninstallDialog(
            uninstall.plan(keep_settings=True),
            uninstall.plan(keep_settings=False, remove_git=True),
            self,
            plan=lambda everything, caches: uninstall.plan(
                keep_settings=not everything, clear_caches=caches, remove_git=everything
            ),
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        keep, caches_on = not dialog.delete_settings.isChecked(), dialog.caches.isChecked()
        remove_git = False
        if not keep and dialog.everything.git_folder:
            answer = ui_dialog.question(
                self,
                "Delete the git folder?",
                "The Sluice folder is a git clone. Deleting it also deletes any changes in it that you have not committed "
                "or pushed.\n\nDelete it too?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            remove_git = answer == QMessageBox.StandardButton.Yes
        command = uninstall.command_for_gui(keep, clear_caches=caches_on, remove_git=remove_git)
        script = (
            'sleep 4; out=$("$@" 2>&1); command -v notify-send >/dev/null 2>&1 && notify-send "Sluice uninstall" "$out"; exit 0'
        )
        try:
            # a few seconds' wait lets this process finish closing (it holds the single-copy lock until then)
            subprocess.Popen(
                ["sh", "-c", script, "sluice-uninstall", *command],
                start_new_session=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as exc:
            ui_dialog.warning(
                self,
                "Uninstall Sluice",
                f"Could not start the uninstall: {exc}\nRun this in a terminal instead: sluice --uninstall",
            )
            return
        self.quit_app()

    def open_link(self, url: str) -> None:
        if not QDesktopServices.openUrl(QUrl(url)):
            ui_dialog.information(self, "Open link", f"Sluice could not open your browser. The address is:\n\n{url}")

    def _refresh_mixer_menu(self) -> None:
        self.hear_action.setChecked(self.engine.hear_broadcast)
        self.mic_action.setChecked(self.engine.mic_muted)
        for mix_id, action in self.mute_actions.items():
            action.setChecked(self.engine.mixer.mix(mix_id).mute)
        self.check_daily_action.setChecked(self.engine.mixer.check_daily)

    def toggle_update_notify(self) -> None:
        self.engine.mixer.update_notify = not self.engine.mixer.update_notify
        self._refresh_settings_menu()

    def set_tray_click(self, key: str) -> None:
        self.engine.mixer.tray_click = key if key in ("panel", "window") else "window"
        self._refresh_settings_menu()

    def set_minimize_to_tray(self, on: bool) -> None:
        self.engine.mixer.minimize_to_tray = bool(on)
        self._refresh_settings_menu()

    def toggle_panel_pin(self) -> None:
        mixer = self.engine.mixer
        mixer.panel_pinned = not mixer.panel_pinned
        popover = getattr(self, "_popover", None)
        if popover is not None:
            popover.pin.setChecked(mixer.panel_pinned)
            popover._set_pinned(mixer.panel_pinned)
        self._refresh_settings_menu()

    def _refresh_settings_menu(self) -> None:
        for key, action in getattr(self, "tray_click_actions", {}).items():
            action.setChecked(self.engine.mixer.tray_click == key)
        for key, action in getattr(self, "minimize_actions", {}).items():
            action.setChecked(bool(self.engine.mixer.minimize_to_tray) == key)
            action.setEnabled(key is False or self.engine.mixer.close_action == "tray")
        if hasattr(self, "obs_auto_action"):
            self.obs_auto_action.setChecked(bool(self.engine.mixer.obs_desktop_auto))
            self.voice_mic_action.setChecked(bool(self.engine.mixer.voice_mic_auto))
        if hasattr(self, "pin_action"):
            self.pin_action.setChecked(bool(self.engine.mixer.panel_pinned))
        if hasattr(self, "notify_action"):
            self.notify_action.setChecked(bool(self.engine.mixer.update_notify))
        self._refresh_file_menu()
        self.auto_update_action.setChecked(self.engine.mixer.auto_update)
        self.check_daily_action.setChecked(self.engine.mixer.check_daily)
        for name, action in getattr(self, "channel_actions", {}).items():
            action.setChecked(self.engine.mixer.update_channel == name)
        self._refresh_update_menu()

    # ------------------------------------------------------------------ what the menu items do
    def use_wallpaper_picture(self) -> None:
        """0.15.0-beta.9: Background › My own picture: the picture chosen before; with none yet (or the file gone), ask for
        one."""
        from PySide6.QtGui import QImageReader

        picture = self.engine.mixer.wallpaper_picture
        if picture and Path(picture).is_file() and QImageReader(picture).canRead():
            self.set_wallpaper(looks.PICTURE)
            self._refresh_view_menu()
            self._refresh_open_settings()
        else:
            self.choose_wallpaper_picture()

    def choose_wallpaper_picture(self) -> None:
        """0.15.0-beta.9: Background › Choose a picture: pick the file. Sluice darkens and softens it, so the dials and words
        over it stay easy to read; the file itself is not changed. Cancelling keeps the background there was."""
        from PySide6.QtGui import QImageReader
        from PySide6.QtWidgets import QFileDialog

        mixer = self.engine.mixer
        start = str(Path(mixer.wallpaper_picture).parent) if mixer.wallpaper_picture else str(Path.home())
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose a background picture", start, "Pictures (*.png *.jpg *.jpeg *.webp *.bmp);;All files (*)"
        )
        if not path:
            self._refresh_view_menu()  # (the tick goes back to the background in use)
            self._refresh_open_settings()
            return
        if not QImageReader(path).canRead():
            self.say("That file is not a picture Sluice can read. The background stays as it was.")
            self._refresh_view_menu()
            self._refresh_open_settings()
            return
        self.set_wallpaper(looks.PICTURE, path)
        self._refresh_view_menu()
        self._refresh_open_settings()

    def _refresh_open_settings(self) -> None:
        settings = getattr(self, "settings_window", None)
        if settings is not None and settings.isVisible():
            settings.refresh()

    def set_text_size(self, key: str) -> None:
        """0.15.0-beta.6: Settings › Appearance › Text size: every console font 100%, 115% or 130%, at once."""
        from . import ui_hud
        from .model import TEXT_SIZES

        if key not in TEXT_SIZES:
            return
        self.engine.mixer.text_size = key
        ui_hud.set_text_size(key)
        console = getattr(self, "console", None)
        if console is not None:
            console.rebuild_all()
        self._refresh_view_menu()
        self.save_settings()
        self.say(f"Text size: {key}.")

    def set_level_units(self, units: str) -> None:
        """0.12.3: show levels in dB, percent or both, everywhere at once."""
        from . import ui_base
        from .model import LEVEL_UNITS

        if units not in LEVEL_UNITS:
            return
        self.engine.mixer.level_units = units
        ui_base.UNITS = units
        for strip in list(self.strips) + list(self.mix_strips):
            strip.sync_from_model()
        console = getattr(self, "console", None)
        if console is not None:  # 0.14.0-beta.2: the dials follow too (beta.1 always showed dB)
            from .ui_dial import Dial

            for dial in console.findChildren(Dial):
                dial.update()
        popover = getattr(self, "_popover", None)
        if popover is not None:
            popover.sync()
        for action_key, action in getattr(self, "units_actions", {}).items():
            action.setChecked(action_key == units)
        self.save_settings()
        self.say(
            {
                "both": "Levels are shown in dB and percent.",
                "db": "Levels are shown in dB.",
                "percent": "Levels are shown in percent, as your desktop's volume slider shows them.",
            }[units]
        )

    def toggle_mic_mute(self) -> None:
        self.engine.set_mic_muted(not self.engine.mic_muted)  # from the real state, like the other toggles
        self._show_mic_state()
        self._refresh_tray_icon()
        self._sync_tray_timer()
        self.say(
            "Your microphone is muted everywhere, including Sluice: Mic." if self.engine.mic_muted else "Your microphone is live."
        )

    def _show_mic_state(self) -> None:
        for strip in self.strips:
            strip.show_mic_state()
        console = getattr(self, "console", None)
        if console is not None:  # 0.14.0: the mic ring, the chain and the dials of the mic's card
            console.sync()

    def toggle_hear_broadcast(self) -> None:
        on = not self.engine.hear_broadcast  # from the real state, so a stale tick mark can never invert it
        self.engine.set_hear_broadcast(on)
        self.sync_from_model()
        heard = self.engine.hear_only() if on else None
        if heard is not None:  # 0.15.0-beta.10: OBS records channels one by one
            names = [c.label for c in self.engine.mixer.channels if c.id in heard]
            self.say(
                f"Your output now plays what OBS records from Sluice: {', '.join(names)}. "
                "Sound sources inside OBS itself are not in it."
            )
        else:
            self.say(
                "Your output now plays the Broadcast mix: this is what your audience hears."
                if on
                else "Your output is back on the Listen mix."
            )

    def toggle_mix_mute(self, mix_id: str) -> None:
        mix = self.engine.mixer.mix(mix_id)
        self.engine.set_master_mute(mix_id, not mix.mute)
        self.sync_from_model()
        self.say(f"{mix.label} is {'muted' if mix.mute else 'on'}.")

    def _toggle_limiter(self, mix_id: str) -> None:
        action = self.limiter_actions[mix_id]
        self.engine.set_limiter(mix_id, action.isChecked())
        label = self.engine.mixer.mix(mix_id).label
        self.say(f"Limiter on {label}: {'on, peaks cannot clip' if action.isChecked() else 'off'}.")
        self.sync_from_model()

    def _refresh_buffer_menu(self) -> None:
        for frames, action in self.buffer_actions.items():
            action.setChecked(frames == self.engine.mixer.buffer_frames)

    def set_buffer(self, frames: int, ask: bool = True) -> None:
        """Settings › Audio: PipeWire's buffer. 0.15.0: used at once (Sluice sets PipeWire's clock.force-quantum), saved, set
        again at every start and put back as it was when Sluice quits; no restart."""
        old = self.engine.mixer.buffer_frames
        self.engine.set_buffer(frames)
        if frames != old:
            log.info("audio buffer set to %s frames", frames)
        self._refresh_buffer_menu()
        self._show_perf()
        self.say(f"Audio buffer: {frames} frames.")

    def restart_for_buffer(self) -> None:
        from . import reconnect

        self.shutdown()  # saves the settings, stops the audio
        reconnect.restart_self(show_window=True)

    def refresh_now(self) -> None:
        self.engine.refresh_devices()
        self.repopulate_devices()
        self.refresh_sources()
        self.say("Devices and apps refreshed.")

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def reset_window_size(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        self.resize(*default_size(self._screen_area()))

    def shortcut_rows(self) -> list:
        """[(keys, what it does)] taken from the menu items themselves, so this list can never disagree with the menus."""
        rows = []
        for action in self.actions():
            keys = action.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
            if keys:
                rows.append((keys, plain(action.text())))
        return rows

    def show_shortcuts(self) -> None:
        rows = self.shortcut_rows()
        table = "".join(f"<tr><td><b>{key}</b>&nbsp;&nbsp;&nbsp;</td><td>{what}</td></tr>" for key, what in rows)
        ui_dialog.information(
            self,
            "Keyboard shortcuts",
            f"<table>{table}</table><br>"
            "Dials: drag up or down, or select one and scroll or use the arrow keys; Home: 0 dB; Enter: type a level.<br>"
            "For buttons and knobs outside the app, see <b>Settings > Controllers</b>.",
        )


def system_text_size() -> str:
    """0.15.0-beta.6: the starting text size, from the system's: Large from 12 pt, Larger from 14 pt (10 pt is usual)."""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    size = app.font().pointSizeF() if app is not None else 10.0
    return "larger" if size >= 14 else "large" if size >= 12 else "normal"
