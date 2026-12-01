# SPDX-License-Identifier: GPL-3.0-or-later
"""The "Before Sluice can start" screen (0.15.0).

0.14 went quietly into demo mode when a needed part was missing, which looked as if Sluice simply did not work. Now the window
says what is missing, why Sluice needs it and the command that installs it (with Copy), and Check again starts Sluice again to
look. "Try the demo" is a link under it, for looking around without changing anything."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

TITLE = "Before Sluice can start"


def lines_for(results: list) -> list:
    """[(name, why, command)] for each thing that keeps Sluice from starting. A result is a setup-check result, or a sentence
    (an unexpected error)."""
    out = []
    for result in results:
        part = getattr(result, "part", None)
        if part is None:
            out.append(("Sluice could not connect to the sound system", str(result), ""))
            continue
        reason = (getattr(result, "reason", "") or "").strip()
        why = part.purpose + (f" {reason[:1].upper()}{reason[1:].rstrip('.')}." if reason else "")
        out.append((part.name, why, getattr(result, "command", "") or ""))
    return out


class BeforeStart(QFrame):
    def __init__(self, window, results: list) -> None:
        super().__init__()
        self.window_ = window
        self.setObjectName("firstrun")
        self.setAccessibleName(TITLE)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 32, 40, 28)
        outer.setSpacing(14)
        title = QLabel(TITLE.upper())
        title.setObjectName("beforetitle")
        title.setStyleSheet("font-family: 'Chakra Petch'; font-size: 22px; font-weight: 700; letter-spacing: 3px;")
        outer.addWidget(title)
        intro = QLabel(
            "Sluice needs these on your computer to play sound. Run each command in a terminal (it asks for your "
            "password), then press Check again."
        )
        intro.setObjectName("hint")
        intro.setWordWrap(True)
        outer.addWidget(intro)
        holder = QWidget()
        rows = QVBoxLayout(holder)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(12)
        self.copy_buttons: list = []
        commands = []
        for name, why, command in lines_for(results):
            card = QFrame()
            card.setObjectName("settingsgroup")
            box = QVBoxLayout(card)
            box.setContentsMargins(18, 14, 18, 14)
            box.setSpacing(6)
            head = QLabel(name)
            head.setStyleSheet("font-weight: 600;")
            box.addWidget(head)
            text = QLabel(why)
            text.setObjectName("hint")
            text.setWordWrap(True)
            box.addWidget(text)
            if command:
                commands.append(command)
                line = QHBoxLayout()
                shown = QLabel(command)
                shown.setObjectName("setupcommand")
                shown.setWordWrap(True)
                shown.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                line.addWidget(shown, 1)
                copy = QPushButton("Copy command")
                copy.setAccessibleName(f"Copy the command for {name}")
                copy.setToolTip("Copy it, to paste into a terminal")
                copy.clicked.connect(lambda _c=False, c=command, b=copy: self._copy(c, b))
                line.addWidget(copy, 0, Qt.AlignmentFlag.AlignTop)
                self.copy_buttons.append(copy)
                box.addLayout(line)
            rows.addWidget(card)
        rows.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(holder)
        scroll.viewport().setAutoFillBackground(False)
        holder.setAutoFillBackground(False)
        scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        outer.addWidget(scroll, 1)
        buttons = QHBoxLayout()
        self.again = QPushButton("Check again")
        self.again.setObjectName("primary")
        self.again.setFixedHeight(40)
        self.again.setToolTip("Start Sluice again and look for them")
        self.again.clicked.connect(self.check_again)
        buttons.addWidget(self.again)
        buttons.addStretch(1)
        outer.addLayout(buttons)
        self.demo_link = QLabel(
            'Want to look around first? <a href="demo">Try the demo</a>. It changes nothing on your computer.'
        )
        self.demo_link.setObjectName("hint")
        self.demo_link.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        self.demo_link.linkActivated.connect(lambda _href: window.leave_before_start())
        outer.addWidget(self.demo_link)
        self.commands = commands

    def _copy(self, command: str, button: QPushButton) -> None:
        QGuiApplication.clipboard().setText(command)
        button.setText("Copied")
        QTimer.singleShot(1500, button, lambda: button.setText("Copy command"))

    def check_again(self) -> None:
        self.window_.check_again_before_start()
