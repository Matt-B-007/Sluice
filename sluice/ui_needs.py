# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.6: "needs a look": one button in the top bar and one panel for every warning and every automatic change.

The button says "▲ 2 need a look" (amber) while something is wrong and "● All good" otherwise. The panel lists each problem
in the same short form everywhere (a title, one line about what it means for your stream, one main button, More for the why
and the steps, Ignore this), and under it the changes Sluice made by itself or you made with a fix, each with Undo, for the
whole session. It takes the place of the warning pill, the warnings dialog and the status bar's 30-second Undo."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from . import ui_hud as hud
from .ui_console import _heading, _label

MAX_CHANGES = 10


@dataclass
class Item:
    """One problem: ``actions`` is [(label, callable)]; the first is the main one."""

    key: str
    title: str
    line: str
    more: str = ""
    actions: list = field(default_factory=list)
    ignore: Optional[Callable] = None
    tone: str = "warn"


@dataclass
class Change:
    text: str
    undo: Callable
    kind: str = ""  # "auto": Sluice set up another app; "delay": a delay fix
    at: float = field(default_factory=time.monotonic)


class Changes:
    """The session's changes that can be undone, newest first."""

    def __init__(self) -> None:
        self.items: list = []

    def add(self, text: str, undo: Callable, kind: str = "") -> Change:
        change = Change(text, undo, kind)
        self.items.insert(0, change)
        del self.items[MAX_CHANGES:]
        return change

    def undo(self, change: Change) -> None:
        if change in self.items:
            self.items.remove(change)
            change.undo()


def ago(seconds: float) -> str:
    if seconds < 60:
        return "just now"
    if seconds < 3600:
        return f"{seconds / 60:.0f} min ago"
    return f"{seconds / 3600:.0f} h ago"


class NeedsPanel(QDialog):
    """The panel the top bar's button opens."""

    def __init__(self, window) -> None:
        super().__init__(window)
        self.window_ = window
        self.setWindowTitle("Needs a look")
        self.setObjectName("needspanel")
        self.setStyleSheet(f"QDialog#needspanel {{ background: {hud.BG}; }}")
        self.setMinimumWidth(480)
        self.expanded: set = set()
        self._sig = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setStyleSheet(f"QScrollArea {{ background: {hud.BG}; }}")
        self.body = QWidget()
        self.body.setStyleSheet(f"background: {hud.BG};")
        self.box = QVBoxLayout(self.body)
        self.box.setContentsMargins(16, 16, 16, 16)
        self.box.setSpacing(10)
        scroll.setWidget(self.body)
        outer.addWidget(scroll)
        self.resize(520, 560)

    def refresh(self, force: bool = False) -> None:
        items = self.window_.needs_items()
        changes = self.window_.changes.items
        now = time.monotonic()
        sig = (
            tuple((i.key, i.title, i.line, i.more, tuple(a[0] for a in i.actions)) for i in items),
            tuple((id(c), c.text, ago(now - c.at)) for c in changes),
            tuple(sorted(self.expanded)),
        )
        if sig == self._sig and not force:
            return
        self._sig = sig
        while self.box.count():
            item = self.box.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        self.box.addWidget(_heading("NEEDS A LOOK"))
        if not items:
            calm = hud.Panel(hud.LIVE, edge=hud.EDGE)
            lay = QVBoxLayout(calm)
            lay.setContentsMargins(14, 12, 14, 12)
            lay.addWidget(_label("●  ALL GOOD", font=hud.mono_font(12, 700), color=hud.LIVE))
            lay.addWidget(_label("Nothing needs a look right now.", font=hud.text_font(12.5), color=hud.TEXT2, wrap=True))
            self.box.addWidget(calm)
        for item in items:
            self.box.addWidget(self._card(item))
        self.box.addWidget(_heading("RECENT CHANGES"))
        if not changes:
            self.box.addWidget(
                _label(
                    "Nothing yet. When Sluice sets up an app for you, or you use a fix, it shows here with Undo.",
                    font=hud.text_font(12),
                    color=hud.DIM,
                    wrap=True,
                )
            )
        for change in changes:
            row = QWidget()
            lay = QHBoxLayout(row)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(10)
            text = QVBoxLayout()
            text.setSpacing(1)
            text.addWidget(_label(change.text, font=hud.text_font(12.5), color=hud.TEXT, wrap=True))
            text.addWidget(_label(ago(now - change.at), font=hud.mono_font(10, 500), color=hud.DIM))
            lay.addLayout(text, 1)
            undo = hud.HudButton("Undo", height=26)
            undo.setToolTip("Put it back as it was")
            undo.clicked.connect(lambda _c=False, c=change: self._undo(c))
            lay.addWidget(undo, 0, Qt.AlignmentFlag.AlignTop)
            self.box.addWidget(row)
        self.box.addStretch(1)

    def _card(self, item: Item) -> QWidget:
        color = hud.MUTE if item.tone == "danger" else hud.WARN
        card = hud.Panel(color, edge=color)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(6)
        lay.addWidget(
            _label(("■  " if item.tone == "danger" else "▲  ") + item.title, font=hud.mono_font(12, 700), color=color, wrap=True)
        )
        lay.addWidget(_label(item.line, font=hud.text_font(12.5), color=hud.TEXT, wrap=True))
        row = QHBoxLayout()
        row.setSpacing(8)
        for i, (label, slot) in enumerate(item.actions):
            button = hud.HudButton(label, item.tone if i == 0 else "plain", checkable=i == 0, height=28)
            if i == 0:
                button.setChecked(True)
            button.clicked.connect(lambda _c=False, s=slot: self._do(s))
            row.addWidget(button)
        row.addStretch(1)
        if item.more:
            open_ = item.key in self.expanded
            more = hud.HudButton("Less ▴" if open_ else "More ▾", height=28)
            more.clicked.connect(lambda _c=False, k=item.key: self._toggle(k))
            row.addWidget(more)
        lay.addLayout(row)
        if item.more and item.key in self.expanded:
            lay.addWidget(_label(item.more, font=hud.text_font(12), color=hud.TEXT2, wrap=True))
            if item.ignore is not None:
                ignore = hud.HudButton("Ignore this", height=26)
                ignore.setToolTip("Stop showing this warning. Settings › General can show ignored warnings again.")
                ignore.clicked.connect(lambda _c=False, s=item.ignore: self._do(s))
                lay.addWidget(ignore, 0, Qt.AlignmentFlag.AlignLeft)
        return card

    def _toggle(self, key: str) -> None:
        if key in self.expanded:
            self.expanded.discard(key)
        else:
            self.expanded.add(key)
        self.refresh(force=True)

    def _do(self, slot) -> None:
        slot()
        self.window_.update_needs()
        self.refresh(force=True)

    def _undo(self, change: Change) -> None:
        self.window_.changes.undo(change)
        self.window_.update_needs()
        self.refresh(force=True)
