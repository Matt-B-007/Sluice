# SPDX-License-Identifier: GPL-3.0-or-later
"""0.14.0: the console's dial, the level control on every channel card and in Master out. A 270-degree ring of 40 segments lights
with the sound now (red past 0 dB, a white segment holds the peak); a needle and a glowing arc show where the level is set; the
centre shows the mix, the value and the chosen readout (ui_readouts). Set it by dragging up or down (Shift: fine), the mouse wheel
(once it is selected, so scrolling the window past it changes nothing) or the arrow keys; Home (or a double-click) puts it back to
0 dB; Enter or a right-click lets you type a level."""

from __future__ import annotations

import math
import time

from PySide6.QtCore import QLineF, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QInputDialog, QMenu, QSizePolicy, QWidget

from . import ui_hud as hud
from . import ui_readouts as readouts
from .model import MAX_DB, MIN_DB

SEGMENTS = 40
MAJOR_PCT = (25.0, 50.0, 75.0, 100.0, 125.0, 150.0)  # 0.15.0-beta.6: the marks round a dial, in percent (100% is the bright one)
MAJOR = tuple(round(60.0 * math.log10(p / 100.0), 3) for p in MAJOR_PCT)  # the same marks in dB
# 0.14.0-beta.3: how often a dial redraws and its readout moves is the Smoothness setting (ui_hud.frame_seconds and
# readout_seconds): 15 and 9 a second before, 30 and 15 now by default.


def _angle(pos: float) -> float:
    """Degrees (screen: clockwise from 3 o'clock) for 0..1 on the ring, which opens at the bottom."""
    return 135 + 270 * pos


def _pt(c: QPointF, r: float, pos: float) -> QPointF:
    a = math.radians(_angle(pos))
    return QPointF(c.x() + r * math.cos(a), c.y() + r * math.sin(a))


FALL_PER_SECOND = 1.8  # 0.14.0-beta.5: how fast the ring falls (0.06 a frame at 30 frames a second, as at Smooth)
PEAK_FALL_PER_SECOND = 0.36  # ...and the peak mark (0.012 a frame)
SCALE_MIN_PX = 9.0  # 0.14.0-beta.5: the smallest scale text round a dial is drawn (beta.6 draws none: kept for the widgets)
UNIT_MIN_PX = (
    10.0  # ...and the small line under its number (0.15.0-beta.6: 10 px; it was 8.5, and is now the dB under the percent)
)


class Dial(QWidget):
    """``changed(db)`` while it is turned. ``set_db`` shows a value without emitting; ``push(peak)`` feeds the live sound."""

    changed = Signal(float)

    def __init__(self, caption: str, color: str, *, size: int = 144, stereo: bool = False, big: bool = False) -> None:
        super().__init__()
        self.caption = caption
        self.color = color
        self.stereo = stereo
        self.big = big
        self.db = 0.0
        self.muted = False
        self.linked = False
        self.style_letter = readouts.DEFAULT
        self.state = readouts.ReadoutState()
        self.live = 0.0
        self.live2 = 0.0
        self.peak = 0.0
        self.spin = 0.0
        self._target = 0.0
        self._last_frame = 0.0
        self._fell_at = 0.0
        self._last_step = 0.0
        self._drag_y = None
        self._drag_db = 0.0
        self._shown = (-1, -1)  # the lit and peak segments last painted
        self._idle = 0
        self._dirty = True
        self._base = None  # the parts that only change with the size, colour or state, drawn once (see _base_layer)
        self.mute_color = hud.MUTE  # 0.15.0-beta.7: a Listen dial mutes in grey (only what leaves your stream is red)
        self.caption_optional = False  # 0.15.0-beta.7: leave the mix's name out when it does not fit (Master's small dials)
        # 0.15.0-beta.11: a channel card writes the mix's name under the dial ("BROADCAST" ran into the percent inside the
        # ring); the room it leaves goes to a larger percent and dB. Master and the desktop widgets keep it inside.
        self.caption_inside = True
        self.key_focus = False  # 0.15.0-beta.14: focus came from the keyboard (the focus ring is drawn only then)
        self.placeholder = ""  # 0.15.0-beta.11: words shown in place of the level while the dial cannot be used ("SET IN OBS")
        self._base_key = None
        self.setFixedSize(size, size)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._describe()

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.size()

    def set_size(self, size: int) -> None:
        """0.15.0-beta.7: a new size (the Master column's blocks get smaller in a short window)."""
        if size != self.width():
            self.setFixedSize(size, size)
            self._base = None
            self._dirty = True
            self.update()

    # ------------------------------------------------------------------ values
    def set_db(self, db: float) -> None:
        db = max(MIN_DB, min(MAX_DB, db))
        if abs(db - self.db) > 1e-6:
            self.db = db
            self._describe()
            self._dirty = True
            self.update()

    def set_muted(self, muted: bool) -> None:
        if muted != self.muted:
            self.muted = muted
            self._describe()
            self._dirty = True
            self.update()

    def set_linked(self, linked: bool) -> None:
        if linked != self.linked:
            self.linked = linked
            self.update()

    def set_style(self, letter: str) -> None:
        if letter != self.style_letter:
            self.style_letter = letter if letter in readouts.LETTERS else readouts.DEFAULT
            self.update()

    def _describe(self) -> None:
        text = "muted" if self.muted else ("off" if self.db <= MIN_DB + 0.05 else f"{self.db:+.1f} dB".replace("-", "−"))
        self.setAccessibleName(f"{self.caption} level")
        self.setAccessibleDescription(text)
        self.setToolTip(
            f"{self.caption}: {text}. Drag up or down (Shift: finer), or select it and scroll or use the arrow keys. "
            "Home or a double-click: 0 dB. Enter or a right-click: type a level."
        )

    def push(self, peak: float, peak2: float = None) -> None:
        """The sound now (linear peak, 1.0 = 0 dBFS). Repaints at most 20 times a second, only when something it shows has
        moved; after a moment of silence it stops drawing altogether (the readout and the ring hold still until sound returns)."""
        self._target = 0.0 if self.muted else hud.peak_to_pos(peak)
        target2 = 0.0 if self.muted else hud.peak_to_pos(peak if peak2 is None else peak2)
        now = time.monotonic()
        if now - self._last_frame < hud.frame_seconds() * 0.92:  # (Smoothness; a little early, so a timer tick is not missed)
            if self._target > self.live:  # (a new peak is not missed between frames)
                self.live = self._target
            return
        # 0.14.0-beta.5: the ring and the peak fall at the same speed in seconds whatever the Smoothness (they fell a step per
        # frame, so at Light, half the frames, they took twice as long to settle and the dials kept drawing for seconds longer)
        dt = min(0.2, now - self._fell_at) if self._fell_at else hud.frame_seconds()
        self._fell_at = now
        fall = FALL_PER_SECOND * dt
        self.live = self._target if self._target > self.live else max(self._target, self.live - fall)
        self.live2 = target2 if target2 > self.live2 else max(target2, self.live2 - fall)
        self.peak = self.live if self.live > self.peak else max(0.0, self.peak - PEAK_FALL_PER_SECOND * dt)
        silent = self._target <= 0 and self.live <= 0 and self.peak <= 0 and self.state.level < 0.01
        self._idle = self._idle + 1 if silent else 0
        if self._idle > 10 and not self._dirty:
            return
        changed = self._dirty
        if now - self._last_step >= hud.readout_seconds() * 0.92:
            self._last_step = now
            self.state.step(self.live / max(0.05, hud.db_to_pos(self.db)) if self.db > MIN_DB else 0.0, self.style_letter)
            if not hud.reduce() and self.live > 0:  # 0.14.0-beta.4: the ring turns only while there is sound
                self.spin = (self.spin + 2.4) % 360
            changed = not hud.reduce() or changed
        shown = (int(self.live * SEGMENTS), int(self.peak * SEGMENTS))
        if shown != self._shown:
            changed = True
        if changed:
            self._shown = shown
            self._dirty = False
            self._last_frame = now
            self.update()

    # ------------------------------------------------------------------ input
    def _emit(self, db: float) -> None:
        db = round(max(MIN_DB, min(MAX_DB, db)), 1)
        if abs(db - self.db) < 1e-6:
            return
        self.set_db(db)
        self.changed.emit(db)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_y = event.position().y()
            self._drag_db = self.db
            self.setFocus(Qt.FocusReason.MouseFocusReason)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_y is None:
            return
        # 0.15.0-beta.6: along the ring's travel (the percent scale), so the pointer follows the ring
        per_px = 1.0 / (self.height() * 1.6)
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            per_px /= 5
        self._emit(hud.pos_to_db(hud.db_to_pos(self._drag_db) + (self._drag_y - event.position().y()) * per_px))

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_y = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, _event) -> None:  # noqa: N802
        self._emit(0.0)

    def wheelEvent(self, event) -> None:  # noqa: N802
        if not self.hasFocus():  # 0.14.0-beta.2: scrolling the window over a dial scrolls the window, it does not change a level
            event.ignore()
            return
        notches = event.angleDelta().y() / 120.0
        self._emit(hud.step_db(self.db, notches, bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)))
        event.accept()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        key, fine = event.key(), bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        moves = {  # 0.15.0-beta.6: steps of 1% (Shift 0.5%), or 1 dB (Shift 0.1 dB) when levels show in dB; Page 10 steps
            Qt.Key.Key_Up: 1,
            Qt.Key.Key_Right: 1,
            Qt.Key.Key_Down: -1,
            Qt.Key.Key_Left: -1,
            Qt.Key.Key_PageUp: 10,
            Qt.Key.Key_PageDown: -10,
        }
        if key in moves:
            self._emit(hud.step_db(self.db, moves[key], fine and abs(moves[key]) == 1))
        elif key == Qt.Key.Key_Home:
            self._emit(0.0)
        elif key == Qt.Key.Key_End:
            self._emit(MIN_DB)
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_F2):
            self.ask_level()
        else:
            super().keyPressEvent(event)
            return
        if not self.key_focus:  # (a key that moved the dial after a click: the ring shows from now on)
            self.key_focus = True
            self.update()

    def ask_level(self) -> None:
        """0.14.0-beta.2: type an exact level (the old cards had a number box)."""
        value, ok = QInputDialog.getDouble(
            self,
            f"{self.caption} level",
            f"{self.caption} level in dB ({MIN_DB:g} is off, up to +{MAX_DB:g}):",
            round(self.db, 1),
            MIN_DB,
            MAX_DB,
            1,
        )
        if ok:
            self._emit(value)

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        menu = QMenu(self)
        menu.addAction("Type a level…", self.ask_level)
        menu.addAction("0 dB", lambda: self._emit(0.0))
        menu.addAction("Off", lambda: self._emit(MIN_DB))
        menu.exec(event.globalPos())
        menu.deleteLater()

    def focusInEvent(self, event) -> None:  # noqa: N802
        # 0.15.0-beta.14: the dotted focus ring is for the keyboard (Tab, a shortcut). A click also gives the dial the
        # keyboard, but the ring then looked like something the sound was doing ("a white circle around the dial").
        self.key_focus = event.reason() in (
            Qt.FocusReason.TabFocusReason,
            Qt.FocusReason.BacktabFocusReason,
            Qt.FocusReason.ShortcutFocusReason,
        )
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:  # noqa: N802
        self.update()
        super().focusOutEvent(event)

    # ------------------------------------------------------------------ painting
    def _base_layer(self, k: float, c: QPointF, color: str) -> QPixmap:
        """The scale, the unlit segments and the scale's two ends: a picture redrawn only when the dial's size, colour or state
        changes (0.14.0: the meters repaint many times a second; this keeps each repaint cheap)."""
        ratio = self.devicePixelRatioF()
        key = (
            self.width(),
            self.height(),
            ratio,
            color,
            self.muted,
            self.stereo,
            hud.reduce(),
            self.caption if self.caption_inside else "",
            self.big,
        )
        if self._base is not None and self._base_key == key:
            return self._base
        pixmap = QPixmap(round(self.width() * ratio), round(self.height() * ratio))
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for i in range(21):
            pos = i / 20
            p.setPen(QPen(QColor("#2a3340"), 0.8 * k))
            p.drawLine(_pt(c, 55.5 * k, pos), _pt(c, 58 * k, pos))
        for db in MAJOR:
            pos = hud.db_to_pos(db)
            if db == 0:  # 0.15.0-beta.6: 100%, a longer bright mark (the boost past it is drawn in amber)
                p.setPen(QPen(QColor(hud.TEXT), 1.6 * k))
                p.drawLine(_pt(c, 53 * k, pos), _pt(c, 59 * k, pos))
            else:
                p.setPen(QPen(QColor("#5d6878"), 1.2 * k))
                p.drawLine(_pt(c, 54 * k, pos), _pt(c, 58 * k, pos))
        seg_w = 2.4 * k
        for r_in, r_out in [(47, 52), (39.5, 44.5)] if self.stereo else [(43, 51)]:
            # 0.15.0-beta.10: only a mute that leaves the stream darkens the ring; a muted Listen keeps its unlit ring (the
            # Headphones dial looked smaller than Stream's beside it)
            p.setPen(QPen(QColor("#2a171b" if self.muted and self.mute_color == hud.MUTE else hud.SEG_OFF), seg_w))
            for i in range(SEGMENTS):
                pos = (i + 0.5) / SEGMENTS
                p.drawLine(_pt(c, r_in * k, pos), _pt(c, r_out * k, pos))
        # 0.15.0-beta.6: no "−∞" and "+12" under the dial any more: the big number says the level, and the bright mark is 100%
        # the mix's name, made small enough to fit inside the ring at that height (0.14.0-beta.2: "BROADCAST" and "RECORDING"
        # touched the ring on the smallest dials)
        # 0.15.0-beta.6: never under 10 px (it went down to 5): the letters close up first, then the ring's room decides
        pixels = max(10.0, 8 * k * (1.1 if self.big else 1.0))
        font = hud.hud_font(pixels, 600, 24)
        caption = self.caption.upper()
        # 0.15.0-beta.10: the name sits 3 units lower and its room is measured where its top corners are ("BROADCAST" touched
        # the ring's inner ticks)
        h = max(13.0, 10 * k)
        room = 2 * math.sqrt(max(1.0, (39 * k) ** 2 - (23.5 * k + h / 2) ** 2)) - 4 * k
        for spacing in (16, 8, 2):
            if QFontMetricsF(font).horizontalAdvance(caption) <= room:
                break
            font = hud.hud_font(pixels, 600, spacing)
        while QFontMetricsF(font).horizontalAdvance(caption) > room and pixels > 9:  # (0.15.0-beta.10: 9 px on 100 px dials)
            pixels -= 0.5
            font = hud.hud_font(pixels, 600, 2)
        fits = QFontMetricsF(font).horizontalAdvance(caption) <= room
        if (not fits and self.caption_optional) or not self.caption_inside:  # (0.15.0-beta.7: a small Master dial)
            caption = ""
        p.setFont(font)
        p.setPen(QColor(color))
        p.drawText(QRectF(c.x() - 40 * k, c.y() - 23.5 * k - h / 2, 80 * k, h), int(Qt.AlignmentFlag.AlignCenter), caption)
        p.end()
        rings = [(47, 52), (39.5, 44.5)] if self.stereo else [(43, 51)]
        self._lines = [
            [QLineF(_pt(c, r_in * k, (i + 0.5) / SEGMENTS), _pt(c, r_out * k, (i + 0.5) / SEGMENTS)) for i in range(SEGMENTS)]
            for r_in, r_out in rings
        ]
        self._band = [  # the soft glow behind lit segments, as wide strokes (a wide arc path cost three times as much)
            [
                QLineF(_pt(c, (r_in - 2) * k, (i + 0.5) / SEGMENTS), _pt(c, (r_out + 2) * k, (i + 0.5) / SEGMENTS))
                for i in range(SEGMENTS)
            ]
            for r_in, r_out in rings
        ]
        self._band_w = [2 * math.pi * ((r_in + r_out) / 2) * k * 0.75 / SEGMENTS for r_in, r_out in rings]
        self._base, self._base_key = pixmap, key
        return pixmap

    def _set_layer(self, k: float, c: QPointF, color: str) -> QPixmap:
        """Where it is set: a glowing arc and a white needle with a lit tip. Kept as a picture until the level, the colour or the
        state changes (0.14.0-beta.2: the arcs were the costliest part of every repaint)."""
        ratio = self.devicePixelRatioF()
        reduce = hud.reduce()
        key = (self.width(), self.height(), ratio, color, round(self.db, 2), self.muted, self.linked, self.stereo, reduce)
        if getattr(self, "_set_key", None) == key:
            return self._set
        pixmap = QPixmap(round(self.width() * ratio), round(self.height() * ratio))
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pos = hud.db_to_pos(self.db)
        r_arc = (36 if self.stereo else 39) * k
        mark = hud.TEXT if (self.linked and not self.muted) else color
        if pos > 0.004:
            path = QPainterPath(_pt(c, r_arc, 0))
            path.arcTo(QRectF(c.x() - r_arc, c.y() - r_arc, 2 * r_arc, 2 * r_arc), -_angle(0), -270 * pos)
            if not reduce:
                p.setPen(QPen(hud.qcolor(mark, 0.25), 5 * k))
                p.drawPath(path)
            pen = QPen(QColor(mark), 2.2 * k)
            if self.muted:
                pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawPath(path)
            if pos > hud.NORMAL_AT + 0.002 and not self.muted:  # 0.15.0-beta.6: the boost past 100% in amber
                boost = QPainterPath(_pt(c, r_arc, hud.NORMAL_AT))
                boost.arcTo(
                    QRectF(c.x() - r_arc, c.y() - r_arc, 2 * r_arc, 2 * r_arc),
                    -_angle(hud.NORMAL_AT),
                    -270 * (pos - hud.NORMAL_AT),
                )
                p.setPen(QPen(QColor(hud.WARN), 2.6 * k))
                p.drawPath(boost)
        tip = _pt(c, 58 * k, pos)
        p.setPen(QPen(QColor(hud.TEXT), 1.3 * k))
        p.drawLine(_pt(c, r_arc - 3 * k, pos), tip)
        p.setPen(Qt.PenStyle.NoPen)
        if not reduce:
            p.setBrush(hud.qcolor(color, 0.35))
            p.drawEllipse(tip, 4.5 * k, 4.5 * k)
        p.setBrush(QColor(hud.TEXT))
        p.drawEllipse(tip, 2.4 * k, 2.4 * k)
        p.end()
        self._set, self._set_key = pixmap, key
        return pixmap

    def paintEvent(self, event) -> None:  # noqa: N802
        """0.15.0-beta.7: the text inside a dial keeps its size whatever Text size says (it has to fit the ring: at Larger,
        "BROADCAST" ran into "100%")."""
        started = time.perf_counter()
        with hud.unscaled():
            self._paint(event)
        hud.paint_took(time.perf_counter() - started)

    def _paint(self, _event) -> None:
        if hud.CLEAN:  # 0.15.0-beta.9
            return self._paint_clean()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height())
        k = side / 120.0
        c = QPointF(self.width() / 2, self.height() / 2)
        color = hud.EDGE_HI if self.placeholder else self.mute_color if self.muted else self.color
        reduce = hud.reduce()
        p.drawPixmap(0, 0, self._base_layer(k, c, color))
        rings = [(47, 52, self.live), (39.5, 44.5, self.live2)] if self.stereo else [(43, 51, self.live)]
        seg_w = 2.4 * k
        zero = hud.db_to_pos(0.0)
        zero_index = int(zero * SEGMENTS)
        for ring, (r_in, r_out, level) in enumerate(rings):
            lines = self._lines[ring]
            count = 0 if self.muted else min(SEGMENTS, int(level * SEGMENTS + 0.5))
            if count and not reduce:  # one soft band behind the lit segments (cheaper than a halo on each)
                p.setPen(QPen(hud.qcolor(color, 0.16), self._band_w[ring], Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
                p.drawLines(self._band[ring][:count])
            if count:  # 0.14.0-beta.2: drawn in one call per colour (it was one call per segment)
                p.setPen(QPen(QColor(color), seg_w))
                p.drawLines(lines[: min(count, zero_index)])
                if count > zero_index:
                    p.setPen(QPen(QColor(hud.MUTE), seg_w))
                    p.drawLines(lines[zero_index:count])
            if not self.muted and self.peak > 0.02:
                p.setPen(QPen(QColor(hud.TEXT), seg_w))
                p.drawLine(lines[max(0, min(SEGMENTS - 1, int(self.peak * SEGMENTS)))])
        # the turning dashed ring and its four marks (still with Reduce effects)
        p.save()
        p.translate(c)
        p.rotate(self.spin)
        pen = QPen(hud.qcolor(color, 0.3), 0.8 * k, Qt.PenStyle.CustomDashLine)
        pen.setDashPattern([1.5, 4.0])
        p.setPen(pen)
        p.drawEllipse(QPointF(0, 0), 33 * k, 33 * k)
        p.setPen(QPen(hud.qcolor(color, 0.5), 0.8 * k))
        for a in range(4):
            p.drawLine(QPointF(0, -34.5 * k), QPointF(0, -31.5 * k))
            p.rotate(90)
        p.restore()
        if self.placeholder:
            p.setFont(hud.hud_font(max(10.0, 9 * k), 700, 4))
            p.setPen(QColor(hud.DIM))
            p.drawText(
                QRectF(c.x() - 34 * k, c.y() - 14 * k, 68 * k, 28 * k),
                int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap),
                self.placeholder,
            )
            p.end()
            return
        if self.style_letter == "L":
            readouts.draw_rain_field(p, c, 30 * k, self.state, self.color)
        p.drawPixmap(0, 0, self._set_layer(k, c, color))
        # the centre: the mix, the value, the unit and the readout
        big, unit = hud.level_parts(self.db)
        text = "MUTED" if self.muted else big
        number, unit_box, readout_box = self.centre_boxes(k, c)
        if self.muted:
            size = 13 * k
        elif self.caption_inside:
            size = (23 if self.big else 20) * k
        else:
            size = self.number_size(k)
        p.setFont(hud.mono_font(size, 600))
        if not reduce and not self.muted:
            p.setPen(hud.qcolor(color, 0.35))
            p.drawText(number.translated(0, 1), int(Qt.AlignmentFlag.AlignCenter), text)
        p.setPen(QColor((hud.TEXT2 if self.mute_color != hud.MUTE else hud.MUTE_TEXT) if self.muted else hud.TEXT))
        p.drawText(number, int(Qt.AlignmentFlag.AlignCenter), text)
        p.setFont(hud.mono_font(self.unit_size(k), 500))  # 0.15.0-beta.6: at least 10 px (beta.11: 11 with the name outside)
        p.setPen(QColor(hud.DIM))
        if not self.muted and unit:
            p.drawText(unit_box, int(Qt.AlignmentFlag.AlignCenter), unit)
        if self.style_letter != "L":
            readouts.draw(p, readout_box, self.style_letter, self.state, self.color)
        if self.hasFocus() and self.key_focus:
            p.setPen(QPen(QColor(hud.TEXT), 1, Qt.PenStyle.DotLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, 60 * k - 1, 60 * k - 1)
        p.end()


def centre_boxes(self, k: float, c: QPointF) -> tuple:
    """Where the Console dial's centre draws the number, the unit line and the readout. 0.15.0-beta.11: with the mix's name
    under the dial, the number moves up into the room the name had, and everything is larger."""
    if self.caption_inside:
        return (
            QRectF(c.x() - 40 * k, c.y() - 21 * k, 80 * k, 22 * k),
            QRectF(c.x() - 32 * k, c.y() + 0.5 * k, 64 * k, max(12.0, 8 * k)),
            QRectF(c.x() - 28 * k, c.y() + 10 * k, 56 * k, 17.5 * k),
        )
    unit_h = max(13.0, 11 * k)
    return (
        QRectF(c.x() - 40 * k, c.y() - 24 * k, 80 * k, 24 * k),
        QRectF(c.x() - 32 * k, c.y() + 0.5 * k, 64 * k, unit_h),
        QRectF(c.x() - 28 * k, c.y() + 0.5 * k + unit_h, 56 * k, 17.5 * k),
    )


NUMBER_ROOM = 34.0  # (in dial units) the radius inside the set arc and its glow, which the number must stay within
_NUMBER_SIZES: dict = {}
WIDEST_LEVEL = "158%"  # the widest the number gets ("+12.0" in dB is no wider)


def number_size(self, k: float) -> float:
    """The largest number (at most 23 units, 25 on a big dial) whose widest text stays inside the set arc."""
    from PySide6.QtGui import QFontMetricsF as _Metrics

    key = (round(k, 4), self.big)
    if key in _NUMBER_SIZES:  # (worked out once for each dial size: it is asked on every repaint)
        return _NUMBER_SIZES[key]
    size = (25 if self.big else 23) * k
    number = self.centre_boxes(k, QPointF(0, 0))[0]
    while size > 10:
        metrics = _Metrics(hud.mono_font(size, 600))
        half = metrics.horizontalAdvance(WIDEST_LEVEL) / 2
        top = number.center().y() - metrics.capHeight() / 2  # (centred: the digits' top)
        if math.hypot(half, top) <= NUMBER_ROOM * k:
            break
        size -= 0.5
    _NUMBER_SIZES[key] = size
    return size


def unit_size(self, k: float) -> float:
    if self.caption_inside:
        return max(UNIT_MIN_PX, 7 * k)
    return max(11.0, 9 * k)


Dial.centre_boxes = centre_boxes
Dial.number_size = number_size
Dial.unit_size = unit_size


def _paint_clean(self) -> None:
    """0.15.0-beta.9, the Clean look's dial: a thin track, the level as a smooth arc with a dot (past 100% in amber), the sound
    right now as a brighter inner arc (red where it clips; two arcs for stereo) and a soft fill that grows with it; the
    percent large, the dB and the mix's name small. The dial readouts belong to the Console look."""
    p = QPainter(self)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    side = min(self.width(), self.height())
    k = side / 120.0
    c = QPointF(self.width() / 2, self.height() / 2)
    color = self.mute_color if self.muted else self.color
    round_cap = Qt.PenCapStyle.RoundCap
    if self.placeholder:  # 0.15.0-beta.11: the track and the words only
        r = 48 * k
        p.setPen(QPen(QColor(hud.SEG_OFF), 6 * k, Qt.PenStyle.SolidLine, round_cap))
        p.drawArc(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), -135 * 16, -270 * 16)
        p.setFont(hud.text_font(max(11.0, 10 * k), 600))
        p.setPen(QColor(hud.DIM))
        p.drawText(
            QRectF(c.x() - 34 * k, c.y() - 16 * k, 68 * k, 32 * k),
            int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap),
            hud.case(self.placeholder),
        )
        p.end()
        return
    solid = Qt.PenStyle.SolidLine

    def arc(radius: float, start: float, end: float, pen: QPen) -> None:
        """An arc from ``start`` to ``end`` (0 to 1 around the dial)."""
        box = QRectF(c.x() - radius, c.y() - radius, 2 * radius, 2 * radius)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(box, int((-135 - 270 * start) * 16), int(-270 * (end - start) * 16))

    r = 48 * k
    arc(r, 0.0, 1.0, QPen(QColor(hud.SEG_OFF), 6 * k, solid, round_cap))
    pos = hud.db_to_pos(self.db)
    if pos > 0.001:
        arc(r, 0.0, pos, QPen(hud.qcolor(color, 0.75 if self.muted else 1.0), 6 * k, solid, round_cap))
        if pos > hud.NORMAL_AT + 0.002 and not self.muted:  # the boost past 100% in amber
            arc(r, hud.NORMAL_AT, pos, QPen(QColor(hud.WARN), 6 * k, solid, round_cap))
    # the sound right now
    levels = [self.live, self.live2] if self.stereo else [self.live]
    loudest = 0.0 if self.muted else max(0.0, min(1.0, max(levels)))
    # 0.15.0-beta.10: three small bars between the dB and the mix's name say that sound is playing (the coloured glow that
    # filled the centre is gone: it competed with the rings). Green; amber when loud (over -6 dB); red where it clips. Flat and
    # dim when silent. With Reduce effects they show the level without bouncing.
    if not self.muted:
        zero = hud.db_to_pos(0.0)
        if loudest <= 0.01:
            ink = hud.qcolor(hud.DIM, 0.55)
        else:
            ink = QColor(hud.MUTE if loudest > zero else hud.WARN if loudest > hud.db_to_pos(-6.0) else hud.LIVE)
        phase = 0.0 if hud.reduce() else time.monotonic() * 7.0
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ink)
        for i in range(3):
            wobble = 1.0 if hud.reduce() else 0.55 + 0.45 * abs(math.sin(phase + i * 1.9))
            height = (2.6 + 11.5 * loudest * wobble) * k if loudest > 0.01 else 2.6 * k
            x = c.x() + (i - 1) * 6.4 * k - 1.8 * k
            p.drawRoundedRect(QRectF(x, c.y() + 33.5 * k - height, 3.6 * k, height), 1.8 * k, 1.8 * k)
    if loudest > 0.01:
        zero = hud.db_to_pos(0.0)
        width = (2.6 if self.stereo else 4) * k
        for index, level in enumerate(levels):
            level = max(0.0, min(1.0, level))
            if level <= 0.01:
                continue
            radius = (41.5 - 4.2 * index if self.stereo else 41) * k
            arc(radius, 0.0, min(level, zero), QPen(hud.qcolor(color, 0.95), width, solid, round_cap))
            if level > zero:  # over 0 dB: it clips
                arc(radius, zero, level, QPen(QColor(hud.MUTE), width, solid, round_cap))
        if self.peak > 0.02:  # the highest it has just been
            a = math.radians(135 + 270 * max(0.0, min(1.0, self.peak)))
            p.setPen(QPen(QColor(hud.TEXT), 1.6 * k, solid, round_cap))
            p.drawLine(
                QPointF(c.x() + 39 * k * math.cos(a), c.y() + 39 * k * math.sin(a)),
                QPointF(c.x() + 43 * k * math.cos(a), c.y() + 43 * k * math.sin(a)),
            )
    # the 100% mark
    a = math.radians(135 + 270 * hud.NORMAL_AT)
    p.setPen(QPen(QColor(hud.DIM), 1.5 * k))
    p.drawLine(
        QPointF(c.x() + 53 * k * math.cos(a), c.y() + 53 * k * math.sin(a)),
        QPointF(c.x() + 57 * k * math.cos(a), c.y() + 57 * k * math.sin(a)),
    )
    # the dot where it is set
    a = math.radians(135 + 270 * pos)
    dot = QPointF(c.x() + r * math.cos(a), c.y() + r * math.sin(a))
    p.setPen(QPen(QColor(24, 26, 34), 2 * k))
    p.setBrush(QColor(hud.TEXT))
    p.drawEllipse(dot, 5.5 * k, 5.5 * k)
    big, unit = hud.level_parts(self.db)
    centre = int(Qt.AlignmentFlag.AlignCenter)
    # 0.15.0-beta.11: with the mix's name under the dial (a channel card), the number and the dB are larger
    p.setFont(
        hud.text_font(
            (13 if self.muted else (24 if self.big else 22) if not self.caption_inside else 21 if self.big else 19) * k, 600
        )
    )
    p.setPen(QColor((hud.TEXT2 if self.mute_color != hud.MUTE else hud.MUTE_TEXT) if self.muted else hud.TEXT))
    p.drawText(QRectF(c.x() - 44 * k, c.y() - 16 * k, 88 * k, 26 * k), centre, "Muted" if self.muted else hud.case(big))
    small = hud.text_font(max(UNIT_MIN_PX, 8.5 * k), 500)
    p.setFont(hud.text_font(max(11.0, 10 * k), 500) if not self.caption_inside else small)
    p.setPen(QColor(hud.DIM))
    if not self.muted and unit:
        p.drawText(QRectF(c.x() - 40 * k, c.y() + 6 * k, 80 * k, 16 * k), centre, hud.case(unit))
    p.setFont(small)
    caption = self.caption[:1].upper() + self.caption[1:].lower() if self.caption_inside else ""
    room = 62 * k  # (the opening at the bottom of the ring)
    if QFontMetricsF(small).horizontalAdvance(caption) <= room or not self.caption_optional:
        caption = QFontMetricsF(small).elidedText(caption, Qt.TextElideMode.ElideRight, room)
        p.drawText(QRectF(c.x() - 40 * k, c.y() + 35 * k, 80 * k, 14 * k), centre, caption)
    if self.hasFocus() and self.key_focus:
        p.setPen(QPen(QColor(hud.TEXT), 1, Qt.PenStyle.DotLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(c, 60 * k - 1, 60 * k - 1)
    p.end()


Dial._paint_clean = _paint_clean
