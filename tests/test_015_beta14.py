# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.14, the fixes from the beta.13 reports: cards make their tags again only when they differ (the window
flickered and went black in places when OBS closed), the voice band is drawn only when it changes (the CPU had doubled),
a dial's focus ring is for the keyboard, the report says when the engine was last put in and how, and it counts what is
alive so that a leak can be told from memory not yet given back."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFocusEvent, QKeyEvent

from test_015_beta10 import _settle, _window
from sluice import efficiency, engine_install, report, update_install
from sluice import ui_hud as hud
from sluice.backend import Stream
from sluice.model import Mixer, voice_chain_effects


def _mixer(look: str = "console") -> Mixer:
    mixer = Mixer.demo()
    mixer.hints_seen.append("firstrun")
    mixer.look = look
    return mixer


# ------------------------------------------------------------------------------- cards and tags (OBS closing)
def test_a_cards_tags_are_made_again_only_when_they_differ(qapp, tmp_path):
    window = _window(qapp, tmp_path, _mixer())
    try:
        engine = window.engine
        window.refresh_sources()
        _settle(qapp)
        cards = window.console.cards
        before = {card.channel.id: list(card.tags) for card in cards}
        add_before = [
            window.console.add_card.apps_box.itemAt(i).widget() for i in range(window.console.add_card.apps_box.count())
        ]
        for _ in range(5):  # nothing changed: nothing is thrown away
            window.refresh_sources()
        assert all(card.refresh_tags() is False for card in cards)
        for card in cards:
            assert len(card.tags) == len(before[card.channel.id])
            assert all(a is b for a, b in zip(card.tags, before[card.channel.id])), card.channel.id
        add_now = [window.console.add_card.apps_box.itemAt(i).widget() for i in range(window.console.add_card.apps_box.count())]
        assert all(a is b for a, b in zip(add_now, add_before)) and len(add_now) == len(add_before)
        # A channel starts to make sound: its card lights (the tags' lights change where they are), and nothing is made
        # again. (Found by StowLock on the first beta.14 zip: the card's light was part of what was compared, so the Mic
        # card's tags were rebuilt whenever it lit or went dark, and this test failed when that fell inside it.)
        for card in cards:
            card.push({f"ch:{card.channel.id}:{mix_id}": 0.8 for mix_id in card.dials})
        assert all(card._light == hud.LIVE for card in cards)
        assert all(card.refresh_tags() is False for card in cards)
        for card in cards:
            card._sound_at = -100.0  # (long silent)
            card.push({})
        assert all(card._light == hud.SEG_OFF for card in cards)
        assert all(card.refresh_tags() is False for card in cards)
        for card in cards:
            assert all(a is b for a, b in zip(card.tags, before[card.channel.id])), card.channel.id
            assert all(tag.light == hud.SEG_OFF for tag in card.tags if hasattr(tag, "light"))
        # an app nobody has assigned starts playing: it shows on Desktop; that card's tags are made again, the others kept
        engine.system.streams.append(Stream(77, "newplayer", "New Player", engine.system.sinks[0].name))
        engine.apply_rules(1.0)
        changed = [card.channel.id for card in cards if card.refresh_tags()]
        assert changed == ["desktop"]
        for card in cards:
            if card.channel.id not in changed:
                assert all(a is b for a, b in zip(card.tags, before[card.channel.id]))
        music = next(c for c in cards if c.channel.id == "music")
        assert music.refresh_tags(force=True) is True  # (a caller that needs them made again can say so)
    finally:
        window.shutdown()
        window.engine.shutdown()


def test_obs_closing_changes_its_own_card_once_and_the_channel_area_is_painted_again(qapp, tmp_path, monkeypatch):
    """A report: with OBS's seven sound streams on a channel, closing OBS made the window flicker and parts of it stayed
    black until it was scrolled. Each stream that went made every card throw its tags away and make them again."""
    window = _window(qapp, tmp_path, _mixer())
    try:
        engine = window.engine
        for i in range(7):
            engine.system.streams.append(Stream(100 + i, "obs", "OBS", engine.system.sinks[0].name))
        engine.apply_rules(1.0)
        window.refresh_sources()
        window.make_obs_channel()
        _settle(qapp, 10)
        window.refresh_sources()
        cards = window.console.cards
        rebuilt = {card.channel.id: 0 for card in cards}
        for card in cards:
            original = card._rebuild_tags

            def counted(entries, _o=original, _id=card.channel.id):
                rebuilt[_id] += 1
                return _o(entries)

            monkeypatch.setattr(card, "_rebuild_tags", counted)
        repaints = []
        monkeypatch.setattr(window.console, "repaint_soon", lambda: repaints.append(1))
        # the streams go one after another, with a refresh after each (as the engine's half-second check does)
        when = 2.0
        while any(s.key == "obs" for s in engine.system.streams):
            engine.system.streams.remove(next(s for s in engine.system.streams if s.key == "obs"))
            when += 0.5
            engine.apply_rules(when)
            window.refresh_sources()
        obs_card = next(c for c in cards if c.channel.label == "OBS")
        others = [n for cid, n in rebuilt.items() if cid != obs_card.channel.id]
        assert sum(others) == 0, rebuilt  # no other card was touched (each was rebuilt 7 times before)
        assert rebuilt[obs_card.channel.id] <= 2, rebuilt  # its own tags: playing, then not
        assert 1 <= len(repaints) <= 3  # the whole channel area painted again after what did change
    finally:
        window.shutdown()
        window.engine.shutdown()


# ------------------------------------------------------------------------------------------ the voice band's cost
@pytest.mark.parametrize("look", ["console", "clean"])
def test_the_voice_band_is_drawn_only_when_it_changes(qapp, tmp_path, monkeypatch, look):
    """A report: Sluice's CPU with the window open went from 4.4% to 8.1%. The band (and the glass modules over it) was
    drawn 20 times a second whatever happened: about 170 repaints a second with a silent microphone."""
    window = _window(qapp, tmp_path, _mixer(look), size=(1680, 960))
    try:
        you = window.console.you
        strip = you._mic_strip()
        strip.channel.effects = voice_chain_effects()
        you.rebuild_chain()
        _settle(qapp, 8)
        mic = strip.channel.id
        window.engine.mic_muted = False
        draws = []
        monkeypatch.setattr(you.stage, "update", lambda *a: draws.append(1))
        module_draws = []
        for module in you.modules:
            monkeypatch.setattr(module, "update", lambda *a: module_draws.append(1))

        def push(level_in, level_out, times):
            for _ in range(times):
                you._chain_at = 0.0
                you.push(level_in, {f"in:{mic}": level_in, f"fx:{mic}": level_out})

        push(0.00005, 0.0, 40)  # a silent microphone: it settles, then nothing is drawn
        settled, settled_modules = len(draws), len(module_draws)
        push(0.00005, 0.0, 40)
        assert len(draws) == settled and len(module_draws) == settled_modules
        push(0.5, 0.2, 3)  # a voice: drawn again
        assert len(draws) > settled
        steady = len(draws)
        push(0.5, 0.2, 40)  # held at one level: settles again
        after_hold = len(draws)
        push(0.5, 0.2, 40)
        assert len(draws) == after_hold and after_hold - steady < 40
        assert you.stage.levels and you.stage.levels[0] > 0.5  # (what it shows is right)
    finally:
        window.shutdown()
        window.engine.shutdown()


# ------------------------------------------------------------------------------------------------ the focus ring
def test_a_dials_focus_ring_is_for_the_keyboard(qapp):
    from sluice import ui_hud as hud
    from sluice.ui_dial import Dial

    dial = Dial("Broadcast", hud.CAST, size=100)
    dial.focusInEvent(QFocusEvent(QEvent.Type.FocusIn, Qt.FocusReason.MouseFocusReason))
    assert dial.key_focus is False  # a click: no ring (it looked like something the sound was doing)
    dial.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Up, Qt.KeyboardModifier.NoModifier))
    assert dial.key_focus is True  # the keys are in use now: the ring shows
    dial.focusInEvent(QFocusEvent(QEvent.Type.FocusIn, Qt.FocusReason.MouseFocusReason))
    assert dial.key_focus is False
    dial.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_A, Qt.KeyboardModifier.NoModifier))
    assert dial.key_focus is False  # (a key that does nothing to the dial)
    for reason in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason, Qt.FocusReason.ShortcutFocusReason):
        dial.focusInEvent(QFocusEvent(QEvent.Type.FocusIn, reason))
        assert dial.key_focus is True
    dial.grab()  # (drawn either way without an error)


# -------------------------------------------------------------------------------------------------- the report
def test_the_report_says_when_the_engine_was_last_put_in_and_how(tmp_path, monkeypatch):
    state = tmp_path / "engine-rebuild.json"
    monkeypatch.setattr(update_install, "rebuild_state_path", lambda: state)
    wheel = tmp_path / "engine" / f"sluice_dsp-{engine_install.ENGINE_VERSION}-cp310-abi3-linux_{engine_install.machine()}.whl"
    wheel.parent.mkdir()
    wheel.write_bytes(b"")

    class Done:
        returncode, stdout, stderr = 0, "", ""

    assert engine_install.install(folder=tmp_path, run=lambda *a, **k: Done()) == ""
    seen = update_install.last_rebuild()
    assert seen["result"] == "ok" and seen["how"] == "installed ready-built"
    line = report.engine_summary(version="0.16.0", expected="0.16.0", older=False, error="", rebuild=seen)
    assert "Engine last put in:" in line and "(installed ready-built), worked" in line
    update_install.remember_rebuild("")  # a build here still says so
    assert update_install.last_rebuild()["how"] == "built here"
    old = {"at": 1.0, "result": "ok"}  # a record from before this version has no "how"
    assert "(built here), worked" in report.engine_summary(
        version="0.16.0", expected="0.16.0", older=False, error="", rebuild=old
    )


def test_the_report_counts_what_is_alive(qapp):
    objects, widgets = efficiency.things_alive()
    assert objects > 1000 and widgets >= 0
    line = efficiency.things_line({"things_baseline": [50000, 600], "things_now": [50100, 640]})
    assert "50100 Python objects and 640 widgets" in line and "50000 and 600" in line
    assert efficiency.things_line({}) == "" and efficiency.things_line({"things_now": [1, 1], "things_baseline": None}) == ""


def test_the_repaint_after_a_change_stops_with_its_view(qapp, tmp_path):
    """Found before release, on Python 3.10: the delayed repaint was a bare QTimer.singleShot, which outlived a closed
    window and painted a view Qt had already deleted (a crash). The timers now belong to the view."""
    from PySide6.QtCore import QTimer
    from shiboken6 import delete

    window = _window(qapp, tmp_path, _mixer())
    try:
        view = window.console
        view.repaint_soon()
        timers = view._repaint_timers
        assert [t.interval() for t in timers] == [0, 180] and all(t.isSingleShot() and t.isActive() for t in timers)
        assert all(t.parent() is view for t in timers)
        view.repaint_soon()  # asked again: the same two timers, started again
        assert (
            view._repaint_timers is timers
            and len(view.findChildren(QTimer, options=Qt.FindChildOption.FindDirectChildrenOnly)) >= 2
        )
    finally:
        window.shutdown()
        window.engine.shutdown()
    delete(window)  # the view goes with its window, timers still pending
    _settle(qapp, 30)  # (nothing fires into the deleted view)
