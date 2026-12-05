# SPDX-License-Identifier: GPL-3.0-or-later
"""Applying the console's look to the main window: its accent, its readouts and Reduce effects (0.14.0-beta.2: the theme and skin
choosers, theme import and export and the desktop widgets' own look, unreachable since 0.14.0, are gone).

Part of the main window, split out of ``ui.py``: ``MainWindow`` inherits this class, so every method here is still a method of the window."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QPalette
from PySide6.QtWidgets import QWidget

from . import looks, themes

log = logging.getLogger("sluice.ui")


def _palette_for(colors: dict) -> QPalette:
    """Qt's own palette in the theme's colours, for the widgets the style sheet does not reach (dialogs, tooltips)."""
    palette = QPalette()
    role = QPalette.ColorRole

    def c(name: str) -> QColor:
        return QColor(colors[name])

    for which, name in (
        (role.Window, "bg"),
        (role.WindowText, "text"),
        (role.Base, "input"),
        (role.AlternateBase, "panel"),
        (role.Text, "list_text"),
        (role.Button, "button"),
        (role.ButtonText, "button_text"),
        (role.ToolTipBase, "popup"),
        (role.ToolTipText, "text"),
        (role.Highlight, "select"),
        (role.HighlightedText, "select_text"),
        (role.Link, "link"),
        (role.PlaceholderText, "text_dim"),
        (role.BrightText, "strong"),
    ):
        palette.setColor(which, c(name))
    for which in (role.WindowText, role.Text, role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, which, c("text_off"))
    return palette


# ------------------------------------------------------------------ main window


class ThemesMixin:
    # ------------------------------------------------------------------ themes
    def _system_is_dark(self) -> bool:
        hints = QGuiApplication.styleHints()
        scheme = getattr(hints, "colorScheme", None)  # Qt 6.5 and newer; an older one has no word on it: stay dark
        return scheme is None or scheme() != Qt.ColorScheme.Light

    def _themes_folder(self) -> Optional[Path]:
        return themes.themes_dir(self.config_file)

    def current_theme(self) -> "themes.Theme":
        """0.14.0: always the console, in the accent chosen in Settings > Appearance."""
        return themes.console_theme(self.engine.mixer.accent)

    def set_accent(self, key: str) -> None:
        """Settings > Appearance > Accent: one of six, shown at once everywhere."""
        from . import ui_hud

        if key not in themes.CONSOLE_ACCENTS:
            return
        self.engine.mixer.accent = key
        ui_hud.set_accent(key)
        self.apply_theme()
        console = getattr(self, "console", None)
        if console is not None:
            console.update()
            for child in console.findChildren(QWidget):
                child.update()
        refresh = getattr(self, "_refresh_view_menu", None)
        if refresh is not None:
            refresh()
        self.say(f"Accent: {ui_hud.ACCENTS[key][0]}.")

    def set_look(self, look: str) -> None:
        """0.15.0-beta.9, Settings › Appearance › Look: Console or Clean, shown at once. Everything built with the old look's
        colours and type is built again; the small windows open in the old look are closed (they open in the new one)."""
        from PySide6.QtWidgets import QDialog

        from . import ui_hud

        look = looks.valid_look(look)
        if look == self.engine.mixer.look:
            return
        self.engine.mixer.look = look
        self.apply_theme()
        settings = getattr(self, "settings_window", None)
        for dialog in self.findChildren(QDialog):
            if dialog is not settings and dialog.isVisible():
                dialog.close()
        self.needs_panel = None
        sources = getattr(self, "obs_sources_dialog", None)
        if sources is not None:  # (0.15.0-beta.10: built again in the new look when it is next opened)
            sources.deleteLater()
            self.obs_sources_dialog = None
        popover = getattr(self, "_popover", None)
        if popover is not None:
            popover.hide()
            popover.deleteLater()
            self._popover = None
        self.dress_top_bar()
        for button in self.findChildren(ui_hud.HudButton):
            button.restyle()
        for row in self.findChildren(ui_hud.Segmented):
            row.restyle()
        console = getattr(self, "console", None)
        if console is not None:
            console.rebuild_all()
        self._needs_width_set = False
        self.update_needs()
        self._repaint_all()
        self.save_settings()
        self.say(f"Look: {looks.LOOK_NAMES[look]}.")

    def set_glass(self, strength: float, save: bool = True) -> None:
        """Settings › Appearance › Glass (the Clean look): 0 is solid panels with no background; more shows more of the
        background, frosted under every panel. ``save``: off while the slider is being dragged."""
        self.engine.mixer.glass = looks.valid_glass(strength)
        looks.set_look(glass=self.engine.mixer.glass)
        self._repaint_all()
        if save:
            self.save_settings()
            self.say(f"Glass: {round(self.engine.mixer.glass * 100)}%.")

    def set_wallpaper(self, key: str, picture: Optional[str] = None) -> None:
        """Settings › Appearance › Background (under the glass): Aurora, Midnight, Graphite or your own picture."""
        mixer = self.engine.mixer
        if picture is not None:
            mixer.wallpaper_picture = picture
        mixer.wallpaper = looks.valid_wallpaper(key)
        looks.set_look(wallpaper=mixer.wallpaper, picture=mixer.wallpaper_picture)
        self._repaint_all()
        self.save_settings()
        self.say(f"Background: {looks.WALLPAPER_NAMES[mixer.wallpaper]}.")

    def _repaint_all(self) -> None:
        root = self.centralWidget()
        if root is None:
            return
        root.update()
        for child in root.findChildren(QWidget):
            child.update()

    def set_smoothness(self, key: str) -> None:
        """0.14.0-beta.3: Settings › Appearance › Smoothness: Light (15 a second), Smooth (30) or Max (follows the audio)."""
        from . import ui_hud

        if key not in ui_hud.SMOOTHNESS:
            return
        self.engine.mixer.smoothness = key
        ui_hud.set_smoothness(key)
        if self.meter_timer.isActive():
            self.meter_timer.setInterval(self._meter_interval())
        popover = getattr(self, "_popover", None)
        if popover is not None and popover.timer.isActive():
            popover.timer.setInterval(max(20, round(ui_hud.frame_seconds() * 1000)))
        for action_key, action in getattr(self, "smoothness_actions", {}).items():
            action.setChecked(action_key == key)
        settings = getattr(self, "settings_window", None)
        if settings is not None and settings.isVisible():
            settings.appearance.refresh()
        name, fps = ui_hud.SMOOTHNESS[key][0], ui_hud.SMOOTHNESS[key][1]
        note = " (Reduce effects is on, so it stays at Light until you turn that off)" if self.engine.mixer.reduce_effects else ""
        self.say(f"Smoothness: {name}, up to {fps} frames a second{note}.")
        self.save_settings()

    def set_readouts(self, mode=None, all_style=None, channel_id=None, style=None) -> None:
        """Settings > Appearance > Dial readout: every channel, each its own, or chosen by type."""
        mixer = self.engine.mixer
        if mode in ("all", "each", "auto"):
            mixer.readout_mode = mode
        if all_style is not None:
            mixer.readout_all = all_style
        if channel_id is not None and style is not None:
            mixer.readout_each = {**mixer.readout_each, channel_id: style}
        console = getattr(self, "console", None)
        if console is not None:
            console.sync()

    def apply_theme(self, theme_id: Optional[str] = None) -> "themes.Theme":
        """Show a theme now (or the one saved in the settings): the style sheet, the palette and the meters."""
        if theme_id is not None:
            self.engine.mixer.theme = theme_id
        from . import ui_hud

        self.engine.mixer.skin = "calm"  # 0.14.0: one look; the old skins and themes are gone
        mixer = self.engine.mixer  # 0.15.0-beta.9: the look (Console or Clean), its glass and its background
        looks.set_look(mixer.look, mixer.glass, mixer.wallpaper, mixer.wallpaper_picture)
        ui_hud.apply_look()
        ui_hud.set_accent(self.engine.mixer.accent)
        ui_hud.set_reduce(self.engine.mixer.reduce_effects)
        ui_hud.set_smoothness(self.engine.mixer.smoothness)
        theme = self.current_theme()
        themes.set_skin("calm")
        themes.set_reduce_effects(self.engine.mixer.reduce_effects)
        themes.set_skin_colors(False)
        colors = themes.finish(dict(theme.colors)) if hasattr(themes, "finish") else dict(theme.colors)
        themes.set_current(colors)
        # The skin dresses the mixer (the window's content and its status bar); menus, the Settings window and the other windows
        # opened from it keep the shared style in every skin, in the theme's colours (0.11.6).
        # Calm, narrowed to dialogs, menus and tooltips, in the theme's own colours (not a skin's own), so they match in every skin.
        # 0.11.7: on the whole application, not the window: the tray's menu, a desktop widget's menu and a message box with no
        # parent are windows of their own, which a sheet on the main window never reached. Narrowed as it is, none of it reaches
        # the mixer (that has only its skin's sheet).
        shared = themes.shared_style(colors)
        app = QGuiApplication.instance()
        if app is not None and hasattr(app, "setStyleSheet"):
            if app.styleSheet() != shared:
                app.setStyleSheet(shared)
            if self.styleSheet():
                self.setStyleSheet("")
        else:
            self.setStyleSheet(shared)
        self.dress_skin()
        if app is not None:
            app.setPalette(_palette_for(colors))
        self.refresh_theme_widgets()
        desktop = getattr(self, "desktop", None)
        if desktop is not None:  # the desktop widgets are windows of their own: they follow the look and colours too
            desktop.restyle()
        settings = getattr(self, "settings_window", None)
        if settings is not None and settings.isVisible():  # its pictures of the looks are drawn in the theme in use
            settings.refresh()
        return theme

    def dress_skin(self) -> None:
        """Put the mixer's sheet on the window's content and its status bar (again once they exist, at start-up)."""
        sheet = themes.build_style(themes._current, "calm")
        for part in (self.centralWidget(), self.statusBar()):
            if part is not None and part.styleSheet() != sheet:
                part.setStyleSheet(sheet)

    def set_reduce_effects(self, on: bool) -> None:
        """No faint grid behind the window and no glow on the focused control (0.13.1, the House Standard's effects)."""
        self.engine.mixer.reduce_effects = bool(on)
        themes.set_reduce_effects(on)
        self.apply_theme()  # the grid is part of the style sheet
        console = getattr(self, "console", None)
        if console is not None:
            for child in [console] + console.findChildren(QWidget):
                child.update()
        if self.meter_timer.isActive():  # (Reduce effects means Light smoothness)
            self.meter_timer.setInterval(self._meter_interval())
        self.say("Effects reduced: no glow, grid, scan lines or turning rings." if on else "Effects back on.")

    def _on_system_scheme_changed(self, *_args) -> None:
        if not self._closed:
            self.apply_theme()
