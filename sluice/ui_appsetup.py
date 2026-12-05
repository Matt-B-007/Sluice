# SPDX-License-Identifier: GPL-3.0-or-later
"""Settings › Set up your apps, drawn (0.15.0-beta.4): what needs a look at the top with a button for each, then one card per
app with its live status, numbered steps with the click paths in the app's own words, a checklist that ticks itself, and the
switch for what Sluice does for that app. The OBS card shows the steps for the way OBS is used (one source, or a source per
channel, read from what it records); the other way is one click away. The content comes from app_setup."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QVBoxLayout, QWidget

from . import app_setup, ui_icons

MARK = {True: "✓", False: "⚠", None: "○"}  # a tick, a warning, a circle (not yet)
MARK_NAME = {True: "setupok", False: "setupwarn", None: "setuppending"}


def _label(text: str, name: str, wrap: bool = True) -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setWordWrap(wrap)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


class AppSetupPage(QWidget):
    """The cards. ``settings`` is the Settings window (for its switch rows and its Copy buttons)."""

    def __init__(self, settings) -> None:
        super().__init__()
        self.settings = settings
        self.window_ = settings.window_
        self.expanded: dict = {}  # card key -> opened or closed by the person (else: open when the app runs or needs a look)
        self.obs_mode = ""  # the OBS way the person picked to read about ("" = the one OBS is used in)
        self.signature = None
        self.cards: dict = {}
        self.problems: list = []
        self._bound: list = []  # the switch rows this page added to Settings' list
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(12)

    # ----------------------------------------------------------------------------------------------------------- building
    def refresh(self, force: bool = False) -> None:
        problems, cards = app_setup.state(self.window_.engine)
        signature = (repr(problems), repr(cards), self.obs_mode, tuple(sorted(self.expanded.items())))
        if signature == self.signature and not force:
            return
        self.signature = signature
        self.problems = problems
        self.cards = {card.key: card for card in cards}
        mine = set(map(id, self._bound))  # the switches of the cards being replaced leave Settings' list with them
        self.settings.bound[:] = [b for b in self.settings.bound if id(b) not in mine]
        self._bound = []
        while self.box.count():
            item = self.box.takeAt(0)
            if item.widget() is not None:
                item.widget().hide()
                item.widget().deleteLater()
        self.box.addWidget(self._attention(problems))
        for card in cards:
            self.box.addWidget(self._card(card))

    def _attention(self, problems: list) -> QFrame:
        frame = QFrame()
        frame.setObjectName("setupcard")
        frame.setProperty("warn", bool(problems))
        box = QVBoxLayout(frame)
        box.setContentsMargins(16, 12, 16, 12)
        box.setSpacing(8)
        if not problems:
            row = QHBoxLayout()
            row.addWidget(_label(MARK[True], MARK_NAME[True], False))
            row.addWidget(_label("Everything is set up", "setuptitle"), 1)
            box.addLayout(row)
            box.addWidget(_label("Leave your apps on Default: Sluice does the rest.", "rowhint"))
            frame.setAccessibleName("Everything is set up")
            return frame
        count = len(problems)
        box.addWidget(_label(f"{count} thing{'s' if count != 1 else ''} need{'' if count != 1 else 's'} a look", "setuptitle"))
        for problem in problems:
            row = QHBoxLayout()
            row.setSpacing(10)
            row.addWidget(_label(MARK[False], MARK_NAME[False], False), 0, Qt.AlignmentFlag.AlignTop)
            text = QVBoxLayout()
            text.setSpacing(2)
            text.addWidget(_label(problem.title, "rowname"))
            text.addWidget(_label(problem.detail, "rowhint"))
            if getattr(problem, "more", ""):  # 0.15.0-beta.6: the full sentence, under More
                more_text = _label(problem.more, "rowhint")
                more_text.setVisible(False)
                more = QPushButton("More \u25be")
                more.setFlat(True)
                more.setObjectName("morelink")
                more.setCursor(Qt.CursorShape.PointingHandCursor)
                more.clicked.connect(
                    lambda _c=False, t=more_text, b=more: (
                        t.setVisible(not t.isVisible()),
                        b.setText("Less \u25b4" if t.isVisible() else "More \u25be"),
                    )
                )
                text.addWidget(more, 0, Qt.AlignmentFlag.AlignLeft)
                text.addWidget(more_text)
            row.addLayout(text, 1)
            row.addWidget(self._button(*problem.button), 0, Qt.AlignmentFlag.AlignTop)
            box.addLayout(row)
        frame.setAccessibleName(f"{count} things need a look")
        return frame

    def _card(self, card) -> QFrame:
        frame = QFrame()
        frame.setObjectName("setupcard")
        frame.setProperty("card", card.key)
        frame.setAccessibleName(card.title)
        box = QVBoxLayout(frame)
        box.setContentsMargins(16, 12, 16, 12)
        box.setSpacing(10)
        opened = self.expanded.get(card.key, card.running or card.status.ok is False)
        head = QHBoxLayout()
        head.setSpacing(12)
        icon = QLabel()
        icon.setPixmap(ui_icons.themed_icon(card.icon, "text2").pixmap(22, 22))
        head.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
        words = QVBoxLayout()
        words.setSpacing(2)
        words.addWidget(_label(card.title, "setuptitle"))
        status = _label(f"{MARK[card.status.ok]}  {card.status.text}", MARK_NAME[card.status.ok])
        words.addWidget(status)
        head.addLayout(words, 1)
        toggle = QPushButton("Hide" if opened else "Show steps")
        toggle.setObjectName("setuptoggle")
        toggle.setAccessibleName(("Hide the steps for " if opened else "Show the steps for ") + card.title)
        toggle.clicked.connect(lambda _c=False, k=card.key, o=opened: self._toggle(k, not o))
        head.addWidget(toggle, 0, Qt.AlignmentFlag.AlignTop)
        box.addLayout(head)
        frame.status_label = status
        frame.toggle = toggle
        if not opened:
            return frame
        steps, checks = card.steps, card.checks
        if card.modes:
            mode = self.obs_mode or card.mode
            steps, checks = card.modes[mode]
            box.addLayout(self._modes(card, mode))
        for number, (what, where) in enumerate(steps, 1):
            row = QHBoxLayout()
            row.setSpacing(12)
            dot = QLabel(str(number))
            dot.setObjectName("stepnum")
            dot.setAlignment(Qt.AlignmentFlag.AlignCenter)
            dot.setFixedSize(24, 24)
            row.addWidget(dot, 0, Qt.AlignmentFlag.AlignTop)
            text = QVBoxLayout()
            text.setSpacing(2)
            text.addWidget(_label(what, "rowname"))
            text.addWidget(_label(where, "rowhint"))
            row.addLayout(text, 1)
            box.addLayout(row)
        if checks:
            box.addWidget(
                _label("Checked live" if card.key != "obs" or mode == app_setup.OBS_ONE else "Your channels in OBS", "setupsub")
            )
            for check in checks:
                row = QHBoxLayout()
                row.setSpacing(10)
                mark = "\u2298" if check.avoid else MARK[check.ok]  # (a no-entry sign for what not to add)
                row.addWidget(_label(mark, MARK_NAME[check.ok], False))
                row.addWidget(_label(check.text, "setupline"), 1)
                if check.button:
                    row.addWidget(self._button(*check.button))
                box.addLayout(row)
        for section in getattr(card, "sections", []):  # 0.15.0-beta.9: a further part (OBS: hearing its music and sounds)
            box.addWidget(self._section(section))
        if card.switch and hasattr(self.window_, card.switch) and not (card.modes and mode != app_setup.OBS_ONE):
            # (OBS's switch is about one source: it is shown with those steps only)
            holder = QFrame()
            holder.setObjectName("settingsgroup")
            inner = QVBoxLayout(holder)
            inner.setContentsMargins(0, 0, 0, 0)
            before = len(self.settings.bound)
            self.settings._bind(inner, getattr(self.window_, card.switch))
            self._bound += self.settings.bound[before:]
            box.addWidget(holder)
        return frame

    def _section(self, section) -> QFrame:
        frame = QFrame()
        frame.setObjectName("setupsection")
        frame.setAccessibleName(section.title)
        box = QVBoxLayout(frame)
        box.setContentsMargins(0, 8, 0, 0)
        box.setSpacing(10)
        box.addWidget(_label(section.title, "setuptitle"))
        if section.intro:
            box.addWidget(_label(section.intro, "rowhint"))
        for number, (what, where) in enumerate(section.steps, 1):
            row = QHBoxLayout()
            row.setSpacing(12)
            dot = QLabel(str(number))
            dot.setObjectName("stepnum")
            dot.setAlignment(Qt.AlignmentFlag.AlignCenter)
            dot.setFixedSize(24, 24)
            row.addWidget(dot, 0, Qt.AlignmentFlag.AlignTop)
            text = QVBoxLayout()
            text.setSpacing(2)
            text.addWidget(_label(what, "rowname"))
            text.addWidget(_label(where, "rowhint"))
            row.addLayout(text, 1)
            box.addLayout(row)
        if section.checks:
            box.addWidget(_label("Checked live", "setupsub"))
            for check in section.checks:
                row = QHBoxLayout()
                row.setSpacing(10)
                row.addWidget(_label(MARK[check.ok], MARK_NAME[check.ok], False))
                row.addWidget(_label(check.text, "setupline"), 1)
                if check.button:
                    row.addWidget(self._button(*check.button))
                box.addLayout(row)
        return frame

    def _modes(self, card, mode: str) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)
        for key, text in ((app_setup.OBS_ONE, "One source (simplest)"), (app_setup.OBS_PER, "A source per channel")):
            button = QPushButton(text + ("  ·  in use" if key == card.mode and card.running else ""))
            button.setObjectName("setupmode")
            button.setCheckable(True)
            button.setChecked(key == mode)
            button.setAccessibleName(f"OBS: {text}")
            button.clicked.connect(lambda _c=False, k=key: self._pick_mode(k))
            row.addWidget(button, 1)
        return row

    def _button(self, label: str, token: str) -> QPushButton:
        button = QPushButton(label)
        button.setAccessibleName(label)
        button.clicked.connect(lambda _c=False, t=token, b=button: self.act(t, b))
        return button

    # ------------------------------------------------------------------------------------------------------------ actions
    def _toggle(self, key: str, opened: bool) -> None:
        self.expanded[key] = opened
        self.refresh()

    def _pick_mode(self, mode: str) -> None:
        self.obs_mode = mode
        self.refresh()

    def act(self, token: str, button: QPushButton = None) -> None:
        """What a button on the page does: "show:obs" opens that card, "copy:<name>" copies a device name, "mic:<app>" gives a
        voice app Sluice: Mic, "assign:<channel>:<app>" and "pick:<app>" put an app on a channel; "obschannel:" gives OBS's own
        sound a channel (muted in Broadcast), "obsmute:<channel>" mutes one in Broadcast, "obslisten:<channel>" unmutes its
        Listen."""
        kind, _, rest = token.partition(":")
        engine = self.window_.engine
        if kind == "show":
            self.expanded[rest] = True
            self.refresh()
            self.settings.scroll_to_card(rest)
        elif kind == "copy" and button is not None:
            self.settings._copy_command(rest, button)
        elif kind == "mic":
            engine.use_sluice_mic(rest)
            self.refresh(force=True)
        elif kind == "assign":
            channel, _, app = rest.partition(":")
            engine.assign_app(app, channel)
            self.window_.refresh_sources() if hasattr(self.window_, "refresh_sources") else None
            self.refresh(force=True)
        elif kind == "obschannel":  # 0.15.0-beta.9: OBS's own sound on a channel of its own, not in Broadcast
            self.window_.make_obs_channel()
            self.refresh(force=True)
        elif kind == "obsconnect":  # 0.15.0-beta.10
            self.window_.set_obs_connect(rest == "on")
            self.refresh(force=True)
        elif kind == "obssources":
            self.window_.open_obs_sources()
        elif kind == "obsadd":
            self.window_.add_missing_to_obs()
            self.refresh(force=True)
        elif kind == "obsmute":
            self.window_.mute_obs_in_broadcast(rest)
            self.refresh(force=True)
        elif kind == "obslisten":
            engine.set_mute(rest, "monitor", False)
            self.window_.refresh_sources() if hasattr(self.window_, "refresh_sources") else None
            self.refresh(force=True)
        elif kind == "pick" and button is not None:
            menu = QMenu(button)
            for channel in engine.mixer.channels:
                if not channel.is_desktop and not channel.devices:
                    menu.addAction(channel.label, lambda c=channel.id, a=rest: self.act(f"assign:{c}:{a}"))
            menu.popup(button.mapToGlobal(button.rect().bottomLeft()))
            self._menu = menu
