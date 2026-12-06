# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.11: the mix's name under the dial with a larger percent and dB, the voice chain's arcs, band and meters, a
real Broadcast dial on OBS's channel, the app's own icon on a channel's tile, and OBS's re-confirmations no longer taken for
new connections. Every one is checked in both looks (Console and Clean) and at three window sizes."""

from __future__ import annotations

import math

import pytest

from fake_obs import FakeObs
from test_015_beta10 import _connect, _settle, _wait, _window
from sluice.backend import Stream
from sluice.model import MONITOR, Mixer, voice_chain_effects

LOOKS = ("console", "clean")
SIZES = ((1000, 700), (1400, 860), (1680, 860))


@pytest.fixture
def obs(qapp, tmp_path):
    fake = FakeObs()
    fake.write_settings(tmp_path / "home")
    yield fake
    fake.close()


def _mixer(look: str) -> Mixer:
    mixer = Mixer.demo()
    mixer.hints_seen.append("firstrun")  # (the cards, not the welcome screen)
    mixer.look = look
    return mixer


def _with_obs_channel(win, qapp):
    engine = win.engine
    engine.system.streams.append(Stream(9, "obs", "OBS", engine.system.sinks[0].name))
    engine.apply_rules(1.0)
    win.refresh_sources()
    win.make_obs_channel()
    _settle(qapp)
    return next(c for c in win.console.cards if c.channel.label == "OBS")


def _inside(child, parent) -> bool:
    top_left = child.mapTo(parent, child.rect().topLeft())
    bottom_right = child.mapTo(parent, child.rect().bottomRight())
    return parent.rect().contains(top_left) and parent.rect().contains(bottom_right)


# ------------------------------------------------------------------------------------------------ 1. the dials' names
def test_the_largest_number_stays_inside_the_ring_at_every_dial_size(qapp):
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QFontMetricsF

    from sluice import ui_hud as hud
    from sluice.ui_dial import NUMBER_ROOM, WIDEST_LEVEL, Dial

    for size in (92, 100, 112, 128, 144, 176):
        for big in (False, True):
            dial = Dial("Broadcast", hud.CAST, size=size, big=big)
            dial.caption_inside = False
            k = size / 120.0
            px = dial.number_size(k)
            metrics = QFontMetricsF(hud.mono_font(px, 600))
            box = dial.centre_boxes(k, QPointF(0, 0))[0]
            corner = math.hypot(metrics.horizontalAdvance(WIDEST_LEVEL) / 2, box.center().y() - metrics.capHeight() / 2)
            assert corner <= NUMBER_ROOM * k + 0.01, (size, big)
            inside = Dial("Broadcast", hud.CAST, size=size, big=big)
            if not big:  # (a card's dials: larger than with the name inside, the Console's 20 units)
                assert px > 20 * k
            assert dial.unit_size(k) >= 11 and dial.unit_size(k) >= inside.unit_size(k)


@pytest.mark.parametrize("look", LOOKS)
def test_each_card_names_its_mixes_under_the_dials_and_master_keeps_them_inside(qapp, tmp_path, look):
    window = _window(qapp, tmp_path, _mixer(look), size=(1680, 860))
    try:
        _settle(qapp, 12)
        card = window.console.cards[0]
        for mix_id, dial in card.dials.items():
            name = card.mix_names[mix_id]
            assert not dial.caption_inside and name.isVisibleTo(window)
            assert name.text().upper() == dial.caption.upper()
            box = card.dial_boxes[mix_id]
            # under the dial (tucked into the open bottom of its ring), and above its mute button
            assert name.geometry().top() > dial.geometry().top() + dial.height() * 0.8
            assert (
                box.mapTo(card, box.rect().bottomLeft()).y()
                < card.mutes[mix_id].mapTo(card, card.mutes[mix_id].rect().topLeft()).y()
            )
        for dial in window.console.master.dials.values():
            assert dial.caption_inside  # (Master's dials have no room under them)
    finally:
        window.shutdown()
        window.engine.shutdown()


# ------------------------------------------------------------------------------------------------- 3. OBS's own dial
@pytest.mark.parametrize("look", LOOKS)
def test_the_obs_dial_moves_all_of_obss_own_faders_together(qapp, tmp_path, obs, look):
    window = _window(qapp, tmp_path, _mixer(look), size=(1680, 960))
    try:
        card = _with_obs_channel(window, qapp)
        controls = card.obs_broadcast
        assert controls.dial.placeholder == "SET IN OBS" and not controls.dial.isEnabled()
        _connect(window, obs, qapp, tmp_path)
        assert _wait(qapp, lambda: controls.dial.isEnabled())
        # OBS's own sources: "Start page music" at -6 dB and "Alerts" at 0 dB (the fake's "Mic" records Sluice: not moved)
        assert controls.dial.db == pytest.approx(0.0)  # the loudest
        obs.requests.clear()
        controls._turned(-10.0)
        assert _wait(qapp, lambda: obs.inputs["Alerts"]["db"] == pytest.approx(-10.0))
        assert _wait(qapp, lambda: obs.inputs["Start page music"]["db"] == pytest.approx(-16.0))  # the balance kept
        assert obs.inputs["Mic"]["db"] == 0.0
        controls._turned(5.0)  # past 100%: OBS's faders go no higher
        assert controls.dial.db == 0.0
        assert _wait(qapp, lambda: obs.inputs["Alerts"]["db"] == pytest.approx(0.0))
        assert _wait(qapp, lambda: obs.inputs["Start page music"]["db"] == pytest.approx(-6.0))
        # Mute mutes them all; unmuting leaves muted the one that was muted before
        window.obs.set_muted("Start page music", True)
        assert _wait(qapp, lambda: obs.inputs["Start page music"]["muted"])
        controls.mute.click()
        assert _wait(qapp, lambda: obs.inputs["Alerts"]["muted"])
        _settle(qapp)
        card.sync()
        assert controls.mute.isChecked() and controls.dial.muted
        controls.mute.click()
        assert _wait(qapp, lambda: not obs.inputs["Alerts"]["muted"])
        _settle(qapp, 10)
        assert obs.inputs["Start page music"]["muted"]
        # a fader moved in OBS shows on the dial
        controls._turned_at = 0.0
        obs.move_fader("Alerts", -3.0)
        assert _wait(qapp, lambda: (card.sync(), controls.dial.db)[1] == pytest.approx(-3.0))
    finally:
        window.shutdown()
        window.engine.shutdown()


@pytest.mark.parametrize("look", LOOKS)
@pytest.mark.parametrize("size", SIZES)
def test_obss_column_lines_up_with_listen_and_nothing_is_cut_off(qapp, tmp_path, look, size):
    """beta.10's panel was sized from its mute button before the style sheet gave the button its height: its Sources button
    sat 5 px above the Listen mute beside it. Now the column is built as every other (a dial, its name, a row of buttons)."""
    window = _window(qapp, tmp_path, _mixer(look), size=size)
    try:
        card = _with_obs_channel(window, qapp)
        _settle(qapp, 12)
        controls = card.obs_broadcast

        def y(w):
            return w.mapTo(card, w.rect().topLeft()).y()

        assert y(controls.box) == y(card.dial_boxes[MONITOR])
        assert y(controls.dial) == y(card.dials[MONITOR])
        assert y(controls.name) == y(card.mix_names[MONITOR])
        assert y(controls.row) == y(card.mutes[MONITOR])
        assert controls.row.height() == card.mutes[MONITOR].height()
        for part in (controls.dial, controls.name, controls.mute, controls.sources):
            assert _inside(part, card), (look, size, part)
        if look == "console":  # the button's word fits ("CONNE…" was cut off)
            button = controls.sources
            assert button.width() >= button.sizeHint().width()
    finally:
        window.shutdown()
        window.engine.shutdown()


# ------------------------------------------------------------------------------------------------- 5. OBS reconnects
def test_opening_and_closing_the_sources_window_is_not_a_new_connection(qapp, tmp_path, obs):
    """A beta.10 report showed "Connected to OBS" four times in five minutes. OBS answers a Reidentify (the meters turned on
    or off as the Sources window opens and closes) with Identified, and Sluice took each for a new connection."""
    window = _window(qapp, tmp_path, _mixer("console"))
    try:
        _connect(window, obs, qapp, tmp_path)
        connected_lines = [t for _w, t in window.obs.history if t.startswith("Connected to OBS ")]
        assert len(connected_lines) == 1
        obs.requests.clear()
        window.obs.want_meters(True)
        _settle(qapp, 20)
        window.obs.want_meters(False)
        _settle(qapp, 20)
        assert not any(kind in ("GetInputList", "GetVersion") for kind, _d in obs.requests)
        assert len([t for _w, t in window.obs.history if t.startswith("Connected to OBS ")]) == 1
        assert window.engine.obs.connected
        # a connection that really ends says why
        for client in list(obs.clients):
            client["socket"].disconnectFromHost()
        assert _wait(qapp, lambda: not window.engine.obs.connected)
        assert any(t.startswith("Lost the connection to OBS") for _w, t in window.obs.history)
    finally:
        window.shutdown()
        window.engine.shutdown()


# ------------------------------------------------------------------------------------------------ 6. the channel tiles
def test_a_channels_tile_shows_its_app_or_its_kind(qapp, tmp_path, monkeypatch):
    from PySide6.QtGui import QImage

    from sluice import ui_icons
    from sluice.ui_console import channel_kind

    def fake_image(spec, label, key=""):
        if "discord" in (key + label).lower():
            image = QImage(16, 16, QImage.Format.Format_ARGB32)
            image.fill(0xFF5865F2)
            return image
        return None

    monkeypatch.setattr(ui_icons, "app_image", fake_image)
    for look in LOOKS:
        window = _window(qapp, tmp_path, _mixer(look), size=(1680, 960))
        try:
            cards = {c.channel.id: c for c in window.console.cards}
            chat = cards["chat"]
            chat.channel.apps = ["discord"]
            window.console.app_images.clear()
            chat.refresh_tags()
            assert chat.monogram.image is not None and "discord" in chat.monogram.toolTip().lower()
            game = cards["game"]
            game.channel.apps = ["steam:1", "steam:2"]
            game.refresh_tags()
            assert game.monogram.image is None and game.monogram.kind == "game"  # (two apps: the channel's kind)
            mic = next(c for c in window.console.cards if c.channel.devices)
            assert mic.monogram.image is None and mic.monogram.kind == "mic"
            for card in window.console.cards:
                card.monogram.grab()  # (drawn in this look without an error)
        finally:
            window.shutdown()
            window.engine.shutdown()

    class Ch:
        def __init__(self, cid, label, devices=()):
            self.id, self.label, self.devices = cid, label, list(devices)

    assert channel_kind(Ch("x1", "Comms")) == "wave"
    assert channel_kind(Ch("x2", "Team voice")) == "chat"
    assert channel_kind(Ch("browser", "Browser")) == "globe"
    assert channel_kind(Ch("obs", "OBS")) == "broadcast"
    assert channel_kind(Ch("x3", "Desk", devices=["usb-mic"])) == "mic"


# ------------------------------------------------------------------------------------------------ 2. the voice chain
def test_the_effects_arcs_follow_what_each_effect_does():
    from types import SimpleNamespace as NS

    from sluice.ui_console import effect_state

    def param(values):
        return lambda key, fallback: values.get(key, fallback)

    gate = NS(type="noise_gate", bypass=False)
    assert effect_state(gate, param({"threshold_db": -40}), -20)[0] == 1.0  # open
    work, taken, _value, short = effect_state(gate, param({"threshold_db": -40, "depth_db": 24}), -55)
    assert work == 0.0 and taken == 24 and short == "Closed"
    comp = NS(type="compressor", bypass=False)
    work, taken, value, _short = effect_state(comp, param({"threshold_db": -18, "ratio": 3}), -6)
    assert taken == pytest.approx(8.0) and 0 < work < 1 and "8.0" in value
    limiter = NS(type="limiter", bypass=False)
    assert effect_state(limiter, param({"threshold_db": -2}), -10)[0] == 0.0
    assert effect_state(limiter, param({"threshold_db": -2}), 1)[0] > 0
    assert effect_state(NS(type="compressor", bypass=True), param({}), 0)[:2] == (0.0, 0.0)


def test_the_engine_gives_the_level_after_the_microphones_effects(qapp):
    from sluice.audio_io import NullIO
    from sluice.backend import MockSystem
    from sluice.engine import Engine
    from sluice.linker import NullLinker

    engine = Engine(Mixer.demo(), MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    try:
        levels = engine.levels()
        mic = next(c for c in engine.mixer.channels if c.devices)
        assert f"fx:{mic.id}" in levels and f"in:{mic.id}" in levels
        assert not any(key == f"fx:{c.id}" for c in engine.mixer.channels if not c.devices for key in levels)
    finally:
        engine.shutdown()


@pytest.mark.parametrize("look", LOOKS)
def test_the_voice_band_and_meters_show_the_voice_through_the_chain(qapp, tmp_path, look):
    window = _window(qapp, tmp_path, _mixer(look), size=(1680, 960))
    try:
        you = window.console.you
        strip = you._mic_strip()
        strip.channel.effects = voice_chain_effects()
        you.rebuild_chain()
        _settle(qapp, 8)
        assert you.stage.inn is not None and you.stage.out is not None and you.modules
        assert len(you.stage.modules) == len(you.modules)
        mic = strip.channel.id
        window.engine.mic_muted = False
        for _ in range(3):
            you._chain_at = 0.0
            you.push(0.3, {f"in:{mic}": 0.5, f"fx:{mic}": 0.2})
        assert len(you.stage.levels) == len(you.modules) + 2
        assert you.stage.levels[0] == pytest.approx(you.stage.inn.frac) and you.stage.inn.db == pytest.approx(
            20 * math.log10(0.5)
        )
        assert you.stage.out.db == pytest.approx(20 * math.log10(0.2))
        assert you.stage.levels[-1] < you.stage.levels[0]  # the chain takes the voice down here
        you.stage.grab()  # (the band drawn in this look without an error)
        # muted: no band, a slash on each arc
        window.engine.mic_muted = True
        you._chain_at = 0.0
        you.push(0.3, {f"in:{mic}": 0.5, f"fx:{mic}": 0.2})
        assert max(you.stage.levels) == 0.0 and all(m.muted for m in you.modules)
        # a switched-off effect does no work
        window.engine.mic_muted = False
        strip.channel.effects[0].bypass = True
        you.rebuild_chain()
        you._chain_at = 0.0
        you.push(0.3, {f"in:{mic}": 0.5, f"fx:{mic}": 0.2})
        assert you.modules[0].work == 0.0
    finally:
        window.shutdown()
        window.engine.shutdown()


# ----------------------------------------------------------------------------------- the same in both looks, every size
@pytest.mark.parametrize("size", SIZES)
def test_every_new_part_is_there_and_whole_in_both_looks(qapp, tmp_path, size):
    """The user asked that every feature works in both looks: the same controls do the same thing in each, and nothing
    is cut off, at a small, a usual and a large window."""
    seen = {}
    for look in LOOKS:
        window = _window(qapp, tmp_path, _mixer(look), size=size)
        try:
            card = _with_obs_channel(window, qapp)
            you = window.console.you
            you._mic_strip().channel.effects = voice_chain_effects()
            you.rebuild_chain()
            _settle(qapp, 12)
            parts = []
            for c in window.console.cards:
                for mix_id, name in c.mix_names.items():
                    if c.dial_boxes[mix_id].isVisibleTo(window):
                        assert name.width() >= name.sizeHint().width() - 1, (look, size, name.text())  # the whole name
                        assert _inside(name, c), (look, size)
                        parts.append(("name", mix_id))
                assert c.monogram.isVisibleTo(window)
            controls = card.obs_broadcast
            assert controls.box.isVisibleTo(window) and controls.mute.isVisibleTo(window) and controls.sources.isVisibleTo(window)
            parts.append(("obs", "dial, mute, sources"))
            compact = bool(you._compact)
            if not compact:
                assert you.stage.inn.isVisibleTo(window) and you.stage.out.isVisibleTo(window)
                for module in you.modules:
                    assert _inside(module, you.chain_panel), (look, size)
            parts.append(("chain", "summary" if compact else "band"))
            seen[look] = sorted(set(parts))
        finally:
            window.shutdown()
            window.engine.shutdown()
    assert seen["console"] == seen["clean"], size
