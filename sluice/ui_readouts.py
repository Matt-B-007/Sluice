# SPDX-License-Identifier: GPL-3.0-or-later
"""0.14.0: the readouts: the small live display under the number in every dial (Settings > Appearance > Dial readout). Sixteen
styles, all drawn from the channel's level as it changes (Sluice measures loudness, not pitch, so the bar-shaped styles move with
the sound's loudness). Each dial keeps one ReadoutState; ``step`` feeds it about nine times a second and ``draw`` paints it into a
rectangle (styles are designed in a 96 x 30 box and scaled to fit). Style L also fills the dial's centre (``draw_rain_field``)."""

from __future__ import annotations

import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

from . import ui_hud as hud

STYLES = (
    ("A", "Pulse bars", "Mirrored bars scroll across like a voice print. Each word is a burst; pauses go flat."),
    ("B", "Phosphor scope", "An oscilloscope trace that swells with the sound and leaves a fading afterglow."),
    (
        "C",
        "Spectrum",
        "Sixteen bars that leap with the sound, with white caps that fall slowly. They follow loudness, not pitch.",
    ),
    ("D", "Dot matrix", "A scrolling LED grid: each column is a moment, lit from the bottom up."),
    ("E", "Vectorscope", "A cloud of points that blooms with loudness and swirls as the sound changes."),
    ("F", "Waterfall", "Rows of light rain downward: new sound appears at the top and fades as it falls."),
    ("G", "Atom", "Three electrons orbit a glowing nucleus. They spin faster and the core flares as it gets louder."),
    ("H", "Radar", "A sweep circles the scope and leaves a blip wherever there was sound; louder blips sit further out."),
    ("I", "DNA helix", "A double helix twists past. Its strands pull apart on loud moments and close in silence."),
    ("J", "Heartbeat", "A monitor trace: every burst of sound is a beat, and silence is a flatline."),
    ("K", "Warp rings", "Rings launch from the centre on each beat and race outward like a jump to lightspeed."),
    ("L", "Code rain", "Glyphs stream down the centre of the dial, behind the number: faster and denser when it is louder."),
    ("M", "Holo cube", "A wireframe cube turns like a hologram. It grows with the sound and shrinks back in silence."),
    ("N", "Ion thruster", "Particles burst out of a glowing core: more of them, faster and further, the louder it is."),
    ("O", "Pulsar", "A star whose outline pulses with the sound, with a fading echo of the moment before."),
    ("P", "Neural net", "A web of nodes; every sound fires synapses that flash and fade. Loud moments light up chains."),
)
LETTERS = tuple(s[0] for s in STYLES)
NAMES = {s[0]: s[1] for s in STYLES}
BLURBS = {s[0]: s[2] for s in STYLES}
DEFAULT = "A"
MODES = ("all", "each", "auto")
_GLYPHS = "01ΔΣΨΩ◊7ACEF3958"
_SHAPE = (0.55, 0.85, 1, 0.95, 0.85, 0.75, 0.66, 0.6, 0.54, 0.48, 0.42, 0.36, 0.3, 0.24, 0.18, 0.12)
_NODES = ((8, 6), (10, 24), (22, 14), (32, 4), (34, 26), (46, 15), (58, 5), (60, 25), (72, 14), (82, 4), (86, 25), (92, 14))
_SYN = (
    (0, 2),
    (1, 2),
    (2, 3),
    (2, 4),
    (3, 5),
    (4, 5),
    (3, 6),
    (5, 6),
    (5, 7),
    (4, 7),
    (6, 8),
    (7, 8),
    (6, 9),
    (8, 9),
    (8, 10),
    (9, 11),
    (10, 11),
    (0, 1),
)


def auto_style(channel) -> str:
    """Auto by type: a heartbeat for voices, warp rings for games, a spectrum for music, pulse bars for everything else."""
    name = (getattr(channel, "label", "") or "").lower()
    apps = " ".join(getattr(channel, "apps", []) or []).lower()
    if getattr(channel, "devices", None) or any(w in name for w in ("chat", "voice", "discord", "call", "team")):
        return "J"
    if "game" in name or "steam" in apps:
        return "K"
    if any(w in name + " " + apps for w in ("music", "spotify", "song", "radio")):
        return "C"
    return "A"


def style_for(mixer, channel) -> str:
    """The style a channel's dials show, from the setting (every channel, each its own, or auto by type)."""
    mode = getattr(mixer, "readout_mode", "auto")
    if mode == "all":
        return mixer.readout_all if mixer.readout_all in LETTERS else DEFAULT
    if mode == "each":
        chosen = (mixer.readout_each or {}).get(channel.id)
        return chosen if chosen in LETTERS else auto_style(channel)
    return auto_style(channel)


class ReadoutState:
    """What a readout remembers between frames. ``step(level)`` with the level as 0..1 on the dial's scale."""

    def __init__(self, seed: int = 0) -> None:
        self.rand = random.Random(seed or None)
        r = self.rand
        self.level = 0.0
        self.phase = r.random() * 6
        self.hist = [0.0] * 32
        self.spec = [0.0] * 16
        self.peaks = [0.0] * 16
        self.fall = [[0.0] * 16 for _ in range(6)]
        self.frames: list = []
        self.orbit = 0.0
        self.angle = 0.0
        self.blips: list = []
        self.warp = [2.0, 6.0, 10.0]
        self.particles: list = []
        self.syn_age: dict = {}
        self._rain = None  # 0.14.0-beta.5: the code rain's 132 cells are made when a code-rain readout first needs them

    @property
    def rain(self) -> list:
        if self._rain is None:
            r = self.rand
            self._rain = [
                {
                    "speed": 0.3 + r.random() * 0.5,
                    "acc": r.random(),
                    "cells": [[r.choice(_GLYPHS), r.random() * 0.25] for _ in range(11)],
                }
                for _ in range(12)
            ]
        return self._rain

    def step(self, level: float, style: str = None) -> None:
        """Move on one frame. With ``style`` (0.14.0-beta.3) only what that readout draws is worked out: a dial shows one style,
        and working out all sixteen every frame cost most of a readout's time."""
        r = self.rand
        level = max(0.0, min(1.0, level))
        self.level = self.level * 0.45 + level * 0.55
        lv = self.level
        self.phase += 0.9
        self.hist = self.hist[1:] + [lv]

        def wants(letters: str) -> bool:
            return style is None or style in letters

        if wants("CFO"):
            self.spec = [min(1.0, s * lv * (0.6 + 0.5 * r.random()) * 1.3) for s in _SHAPE]
            self.peaks = [max(self.spec[i], p - 0.035) for i, p in enumerate(self.peaks)]
        if wants("FO"):
            self.fall = [list(self.spec)] + self.fall[:5]
        if wants("B"):
            amp, pts = lv * 13, []
            for x in range(0, 97, 2):
                y = 15 + math.sin(x * 0.28 + self.phase) * amp * (0.75 + 0.25 * math.sin(x * 0.07 + self.phase * 0.5))
                pts.append((x, y + (r.random() - 0.5) * amp * 0.25))
            self.frames = [pts] + self.frames[:3]
        if wants("G"):
            self.orbit += 0.12 + lv * 0.5
        if wants("H"):
            self.angle = (self.angle + 0.32) % (math.pi * 2)
            if lv > 0.35:
                self.blips.append([self.angle, 3 + lv * 11, 0])
            self.blips = [[a, rad, age + 1] for a, rad, age in self.blips if age + 1 < 18]
        if wants("K"):
            self.warp = [w + 0.6 + lv * 0.9 for w in self.warp if w + 0.6 + lv * 0.9 < 14]
            if lv > 0.5 and (not self.warp or self.warp[-1] > 2.2):
                self.warp.append(0.0)
        if wants("N"):
            for _ in range(round(lv * 5)):
                a, sp = r.random() * math.pi * 2, 0.6 + lv * 2.4 * r.random()
                self.particles.append([48.0, 15.0, math.cos(a) * sp * 1.8, math.sin(a) * sp * 0.7, 1.0])
            self.particles = [
                [x + vx, y + vy, vx, vy, life - 0.09]
                for x, y, vx, vy, life in self.particles
                if life - 0.09 > 0 and -2 < x + vx < 98
            ][-60:]
        if wants("P"):
            self.syn_age = {k: v + 1 for k, v in self.syn_age.items() if v + 1 <= 6}
            fires = (3 if lv > 0.7 else 1) if r.random() < lv else 0
            for _ in range(fires):
                self.syn_age[r.randrange(len(_SYN))] = 0
        if wants("L"):
            for col in self.rain:
                col["acc"] += col["speed"] * (0.6 + lv)
                for cell in col["cells"]:
                    if r.random() < 0.06:
                        cell[0] = r.choice(_GLYPHS)
                while col["acc"] >= 1:
                    col["acc"] -= 1
                    head = [r.choice(_GLYPHS), 1.0 if r.random() < 0.15 + lv * 0.8 else 0.05]
                    col["cells"] = [head] + [[c, e * 0.8] for c, e in col["cells"][:10]]


def _glow_pen(p: QPainter, color: str, width: float) -> None:
    p.setPen(QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))


def _halo(p: QPainter, path: QPainterPath, color: str, width: float) -> None:
    if hud.reduce():
        return
    p.setPen(
        QPen(hud.qcolor(color, 0.22), width + 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    )
    p.drawPath(path)


def draw(p: QPainter, rect: QRectF, style: str, state: ReadoutState, color: str) -> None:
    """Paint ``style`` into ``rect`` (scaled from the 96 x 30 design box)."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(rect.topLeft())
    p.scale(rect.width() / 96.0, rect.height() / 30.0)
    s, lv = state, state.level
    light, white = hud.mix_text("monitor") if color == hud.LISTEN else hud.mix_text("stream"), QColor(hud.TEXT)
    if color not in (hud.LISTEN, hud.CAST):
        light = hud.TEXT2
    dim = QColor("#151c26")
    if style == "A":
        for i, h in enumerate(s.hist[-24:]):
            hh = max(1.5, h * 28)
            p.fillRect(QRectF(i * 4, (30 - hh) / 2, 2.2, hh), QColor(hud.TEXT if h > 0.85 else color))
    elif style == "B":
        p.setPen(QPen(dim, 0.6))
        p.drawLine(QPointF(0, 15), QPointF(96, 15))
        for i, frame in enumerate(s.frames):
            path = QPainterPath(QPointF(*frame[0]))
            for pt in frame[1:]:
                path.lineTo(QPointF(*pt))
            if i == 0:
                _halo(p, path, color, 1.3)
            pen = QPen(hud.qcolor(color, (1, 0.45, 0.22, 0.1)[i]), 1.3 if i == 0 else 0.8)
            p.setPen(pen)
            p.drawPath(path)
    elif style == "C":
        for i, x in enumerate(s.spec):
            h = max(1.0, x * 27)
            p.fillRect(QRectF(i * 6, 29 - h, 4.4, h), QColor(hud.MUTE if x > 0.85 else color))
            p.fillRect(QRectF(i * 6, 27.5 - s.peaks[i] * 27, 4.4, 1.2), white)
    elif style == "D":
        for col, h in enumerate(s.hist[-20:]):
            for row in range(4):
                on = (row + 0.5) / 4 <= h * 1.05
                p.fillRect(
                    QRectF(col * 4.8 + 0.5, 25 - row * 7, 3, 3), white if on and row == 3 else QColor(color) if on else dim
                )
    elif style == "E":
        p.setPen(QPen(QColor(hud.EDGE), 0.7))
        p.drawEllipse(QPointF(48, 15), 14.5, 14.5)
        p.setPen(QPen(dim, 0.6))
        p.drawLine(QPointF(33, 15), QPointF(63, 15))
        p.drawLine(QPointF(48, 0), QPointF(48, 30))
        for i in range(36):
            t = i / 36 * math.pi * 2
            rad = lv * (0.75 + 0.25 * s.rand.random())
            x, y = 48 + math.sin(t * 2 + s.phase) * rad * 13, 15 + math.sin(t * 3 + s.phase * 1.3) * rad * 13
            p.fillRect(QRectF(x - 0.7, y - 0.7, 1.4, 1.4), hud.qcolor(light, 0.4 + 0.6 * s.rand.random()))
    elif style == "F":
        for ri, row in enumerate(s.fall):
            for ci, x in enumerate(row):
                c = hud.qcolor(hud.TEXT if x > 0.8 else light if x > 0.5 else color, min(1.0, 0.08 + x) * (1 - ri * 0.12))
                p.fillRect(QRectF(ci * 6, ri * 5, 5.4, 4.4), c)
    elif style == "G":
        p.setPen(QPen(hud.qcolor(color, 0.35), 0.6))
        for deg in (0, 60, 120):
            p.save()
            p.translate(48, 15)
            p.rotate(deg)
            p.drawEllipse(QPointF(0, 0), 17, 5)
            p.restore()
        core = 2.2 + lv * 2.6
        if not hud.reduce():
            p.setBrush(hud.qcolor(color, 0.3))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(48, 15), core + 2.5, core + 2.5)
        p.setBrush(white)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(48, 15), core, core)
        for k, deg in enumerate((0, 60, 120)):
            rad = math.radians(deg)
            for j in range(4):
                t = s.orbit * (1 + k * 0.25) + k * 2.1 - j * 0.22
                ex, ey = 17 * math.cos(t), 5 * math.sin(t)
                x, y = 48 + ex * math.cos(rad) - ey * math.sin(rad), 15 + ex * math.sin(rad) + ey * math.cos(rad)
                p.setBrush(hud.qcolor(light, (1, 0.45, 0.25, 0.12)[j]))
                p.drawEllipse(QPointF(x, y), 1.6 if j == 0 else 0.9, 1.6 if j == 0 else 0.9)
    elif style == "H":
        p.setBrush(Qt.BrushStyle.NoBrush)
        for rad, c in ((14.5, hud.EDGE), (9.5, "#1d2633"), (4.5, "#1d2633")):
            p.setPen(QPen(QColor(c), 0.6))
            p.drawEllipse(QPointF(48, 15), rad, rad)
        wedge = QPainterPath(QPointF(48, 15))
        wedge.arcTo(QRectF(33.5, 0.5, 29, 29), -math.degrees(s.angle - 0.7), -math.degrees(0.7))
        wedge.closeSubpath()
        p.fillPath(wedge, hud.qcolor(color, 0.14))
        p.setPen(QPen(QColor(light), 0.9))
        p.drawLine(QPointF(48, 15), QPointF(48 + 14.5 * math.cos(s.angle), 15 + 14.5 * math.sin(s.angle)))
        for a, rad, age in s.blips:
            p.fillRect(QRectF(48 + rad * math.cos(a) - 1, 15 + rad * math.sin(a) - 1, 2, 2), hud.qcolor(hud.TEXT, 1 - age / 18))
    elif style == "I":
        p.setPen(Qt.PenStyle.NoPen)
        for i, h in enumerate(s.hist[-24:]):
            x, ph, amp = i * 4 + 2, i * 0.42 + s.phase * 0.5, 3 + h * 9
            c1 = math.cos(ph)
            y1, y2 = 15 + math.sin(ph) * amp, 15 - math.sin(ph) * amp
            if i % 2 == 0:
                p.setPen(QPen(hud.qcolor(color, 0.15 + h * 0.4), 0.6))
                p.drawLine(QPointF(x, y1), QPointF(x, y2))
                p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(hud.qcolor(color, 0.35 + 0.65 * (c1 + 1) / 2))
            p.drawEllipse(QPointF(x, y1), 1 + 0.25 * (c1 + 1), 1 + 0.25 * (c1 + 1))
            p.setBrush(hud.qcolor(light, 0.35 + 0.65 * (1 - c1) / 2))
            p.drawEllipse(QPointF(x, y2), 1 + 0.25 * (1 - c1), 1 + 0.25 * (1 - c1))
    elif style == "J":
        p.setPen(QPen(dim, 0.6))
        p.drawLine(QPointF(0, 15), QPointF(96, 15))
        path = QPainterPath(QPointF(0, 15))
        for i, h in enumerate(s.hist[-16:]):
            x, a = i * 6, (h * 13 if h > 0.3 else 0.6)
            for dx, dy in ((1.6, 0), (2.4, -a), (3.2, a * 0.55), (4.0, 0), (6.0, 0)):
                path.lineTo(QPointF(x + dx, 15 + dy))
        _halo(p, path, hud.LIVE, 1.1)
        p.setPen(QPen(QColor(hud.LIVE), 1.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPath(path)
        p.setBrush(white)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(96, 15), 1.8, 1.8)
    elif style == "K":
        p.setBrush(Qt.BrushStyle.NoBrush)
        for w in s.warp:
            p.setPen(QPen(hud.qcolor(light, max(0.0, 1 - w / 14)), 0.4 + w * 0.08))
            p.drawEllipse(QPointF(48, 15), w * 3.4, w * 1.15)
        p.setPen(QPen(hud.qcolor(hud.TEXT, lv * 0.7), 0.6))
        for i in range(8):
            a = i / 8 * math.pi * 2 + 0.3
            r1 = 6 + lv * 8
            r2 = r1 + 3 + lv * 10
            p.drawLine(
                QPointF(48 + math.cos(a) * r1 * 2.6, 15 + math.sin(a) * r1 * 0.9),
                QPointF(48 + math.cos(a) * r2 * 2.6, 15 + math.sin(a) * r2 * 0.9),
            )
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(white)
        p.drawEllipse(QPointF(48, 15), 1.6, 1.6)
    elif style == "L":
        font = hud.mono_font(6.6)  # decoration: the digital rain's falling characters, not text to read
        p.setFont(font)
        for ci, col in enumerate(s.rain):
            for ri, (ch, e) in enumerate(col["cells"][:5]):
                p.setPen(hud.qcolor(hud.TEXT if e > 0.9 else light if e > 0.45 else color, max(0.08, e)))
                p.drawText(QPointF(ci * 8 + 1, ri * 6.4 + 5.6), ch)
    elif style == "M":
        ax, ay, sc = s.phase * 0.35, s.phase * 0.55, 6 + lv * 6
        verts = []
        for x in (-1, 1):
            for y in (-1, 1):
                for z in (-1, 1):
                    y1, z1 = y * math.cos(ax) - z * math.sin(ax), y * math.sin(ax) + z * math.cos(ax)
                    x2, z2 = x * math.cos(ay) + z1 * math.sin(ay), -x * math.sin(ay) + z1 * math.cos(ay)
                    f = 1 + z2 * 0.18
                    verts.append((48 + x2 * sc * f, 14 + y1 * sc * 0.9 * f, z2))
        for a, b in ((0, 1), (0, 2), (1, 3), (2, 3), (4, 5), (4, 6), (5, 7), (6, 7), (0, 4), (1, 5), (2, 6), (3, 7)):
            p.setPen(QPen(hud.qcolor(light, 0.45 + 0.4 * ((verts[a][2] + verts[b][2]) / 4 + 0.5)), 0.8))
            p.drawLine(QPointF(verts[a][0], verts[a][1]), QPointF(verts[b][0], verts[b][1]))
        for v in verts:
            p.fillRect(QRectF(v[0] - 0.9, v[1] - 0.9, 1.8, 1.8), white)
        p.setPen(QPen(hud.qcolor(color, 0.3), 0.6))
        p.drawLine(QPointF(30, 28), QPointF(66, 28))
    elif style == "N":
        for x, y, _vx, _vy, life in s.particles:
            size = 0.8 + life * 1.2
            p.fillRect(QRectF(x, y, size, size), hud.qcolor(hud.TEXT if life > 0.75 else light, life))
        core = 1.6 + lv * 1.8
        p.setPen(Qt.PenStyle.NoPen)
        if not hud.reduce():
            p.setBrush(hud.qcolor(color, 0.35))
            p.drawEllipse(QPointF(48, 15), core + 2.5, core + 2.5)
        p.setBrush(white)
        p.drawEllipse(QPointF(48, 15), core, core)
    elif style == "O":
        for i, frame in enumerate((s.spec, s.fall[1] if len(s.fall) > 1 else s.spec)):
            path = QPainterPath()
            for k in range(65):
                t = k / 64 * math.pi * 2
                band = (k if k < 32 else 64 - k) // 2 % 16
                rad = 6 + frame[band] * 8 + math.sin(t * 6 + s.phase) * lv * 0.8
                pt = QPointF(48 + math.cos(t) * rad * 1.25, 15 + math.sin(t) * rad * 0.95)
                path.moveTo(pt) if k == 0 else path.lineTo(pt)
            path.closeSubpath()
            if i == 0:
                p.fillPath(path, hud.qcolor(color, 0.1))
                _halo(p, path, color, 1.0)
                p.setPen(QPen(QColor(light), 1.0))
            else:
                p.setPen(QPen(hud.qcolor(color, 0.3), 0.7))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(white)
        p.drawEllipse(QPointF(48, 15), 3.2, 3.2)
    elif style == "P":
        hot: dict = {}
        p.setPen(QPen(QColor(hud.EDGE), 0.6))
        for a, b in _SYN:
            p.drawLine(QPointF(*_NODES[a]), QPointF(*_NODES[b]))
        for k, age in s.syn_age.items():
            a, b = _SYN[k]
            o = 1 - age / 7
            hot[a], hot[b] = max(hot.get(a, 0), o), max(hot.get(b, 0), o)
            p.setPen(QPen(hud.qcolor(light, o), 1.0))
            p.drawLine(QPointF(*_NODES[a]), QPointF(*_NODES[b]))
        p.setPen(Qt.PenStyle.NoPen)
        for i, (x, y) in enumerate(_NODES):
            h = hot.get(i, 0)
            p.setBrush(QColor(hud.TEXT if h > 0.5 else light if h > 0 else hud.EDGE_HI))
            p.drawEllipse(QPointF(x, y), 1.2 + h * 1.2, 1.2 + h * 1.2)
    p.restore()


def draw_rain_field(p: QPainter, center: QPointF, radius: float, state: ReadoutState, color: str) -> None:
    """Style L in a dial: the rain fills the circle behind the number."""
    p.save()
    font = hud.mono_font(max(6.0, radius * 0.17))
    p.setFont(font)
    light = hud.mix_text("monitor") if color == hud.LISTEN else hud.mix_text("stream")
    step_x, step_y = radius * 2 / 12, radius * 2 / 10.5
    for ci, col in enumerate(state.rain):
        for ri, (ch, e) in enumerate(col["cells"]):
            x, y = center.x() - radius + (ci + 0.5) * step_x, center.y() - radius + (ri + 0.8) * step_y
            d = math.hypot(x - center.x(), y - center.y())
            if d >= radius:
                continue
            fade = 0.5 if d > radius * 0.8 else 0.85
            p.setPen(hud.qcolor(hud.TEXT if e > 0.9 else light if e > 0.45 else color, max(0.1, e) * fade))
            p.drawText(QRectF(x - step_x, y - step_y, step_x * 2, step_y * 2), int(Qt.AlignmentFlag.AlignCenter), ch)
    p.restore()
