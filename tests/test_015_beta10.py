# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.10: Sluice connects to OBS through OBS's own WebSocket server (the settings it reads, the protocol, a stand-in
server); OBS's own sound sources with their faders; the OBS channel's card; channels OBS does not record; Hear my stream
follows what OBS records; two whole rows of cards at 1680x860; filled mute buttons with a line through the icon; the playing
bars in the Clean look's dials; the On Air panel's history and its ways in; actions for system-wide shortcuts; Steam names;
the report's reading of microphones (AU files) and its new parts."""

import json
import struct
import time

import numpy as np
import pytest

from fake_obs import FakeObs
from sluice import app_setup, launcher, looks, obs_ws, report
from sluice.apps import Catalog
from sluice.audio_io import NullIO
from sluice.backend import MockSystem, Recording, Stream
from sluice.engine import Engine, plain_stream_name
from sluice.linker import NullLinker
from sluice.model import MONITOR, STREAM, Mixer


def _settle(qapp, times=6):
    for _ in range(times):
        qapp.processEvents()


def _wait(qapp, until, seconds=3.0):
    """Let the event loop run (the connection to the stand-in OBS is real, over a local port) until ``until()`` is true."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        qapp.processEvents()
        if until():
            return True
        time.sleep(0.005)
    return bool(until())


def _window(qapp, tmp_path, mixer=None, size=(1680, 960)):
    from sluice.ui import MainWindow

    system = MockSystem()
    system.add_demo_streams()
    engine = Engine(mixer or Mixer.demo(), system, NullIO(realtime=False), NullLinker())
    engine.start()
    engine.apply_rules(1.0)
    window = MainWindow(engine, config_file=tmp_path / "config.json")
    window.resize(*size)
    window.show()
    _settle(qapp)
    return window


@pytest.fixture
def win(qapp, tmp_path):
    window = _window(qapp, tmp_path)
    yield window
    window.shutdown()
    window.engine.shutdown()


@pytest.fixture
def obs(qapp, tmp_path):
    fake = FakeObs()
    fake.write_settings(tmp_path / "home")
    yield fake
    fake.close()


def _connect(win, obs, qapp, tmp_path):
    win.obs.home = tmp_path / "home"
    win.obs.start()
    assert _wait(qapp, lambda: win.engine.obs.connected and len(win.engine.obs.sources) == 3 and win.engine.obs.version)
    # (and until every request Sluice made has been answered: the sources' details, a first monitoring change)
    assert _wait(qapp, lambda: not win.obs._pending, 5.0)
    return win.engine.obs


# ------------------------------------------------------------------------------------------------- OBS: without a window
def test_the_sign_in_answer_and_the_websocket_frames_follow_their_standards():
    # RFC 6455's own examples
    assert obs_ws.accept_key("dGhlIHNhbXBsZSBub25jZQ==") == "s3pPLMBiTxaQ9kYGzzhZRbK+xOo="
    assert obs_ws.encode_frame(obs_ws.OP_TEXT, b"Hello", mask=b"") == bytes.fromhex("810548656c6c6f")
    assert obs_ws.encode_frame(obs_ws.OP_TEXT, b"Hello", mask=bytes.fromhex("37fa213d")) == bytes.fromhex(
        "818537fa213d7f9f4d5158"
    )
    reader = obs_ws.FrameReader()
    assert reader.feed(bytes.fromhex("818537fa213d7f9f4d5158")) == [(obs_ws.OP_TEXT, b"Hello")]
    # a message in two pieces, with a ping between them, arriving a byte at a time
    stream = bytes.fromhex("010348656c") + bytes.fromhex("8900") + bytes.fromhex("80026c6f")
    out = []
    for byte in stream:
        out += reader.feed(bytes([byte]))
    assert out == [(obs_ws.OP_PING, b""), (obs_ws.OP_TEXT, b"Hello")]
    long = b"x" * 70000  # (a 64-bit length)
    assert obs_ws.FrameReader().feed(obs_ws.encode_frame(obs_ws.OP_TEXT, long)) == [(obs_ws.OP_TEXT, long)]
    assert obs_ws.FrameReader().feed(obs_ws.encode_frame(obs_ws.OP_TEXT, b"y" * 300, mask=b"")) == [(obs_ws.OP_TEXT, b"y" * 300)]
    too_big = obs_ws.FrameReader()
    too_big.feed(bytes([0x81, 127]) + struct.pack("!Q", obs_ws.MAX_MESSAGE + 1))
    assert too_big.error
    # obs-websocket's sign-in: base64(sha256(base64(sha256(password + salt)) + challenge))
    import base64
    import hashlib

    secret = base64.b64encode(hashlib.sha256(b"pw" + b"salt").digest())
    assert obs_ws.auth_string("pw", "salt", "chal") == base64.b64encode(hashlib.sha256(secret + b"chal").digest()).decode()
    hello = {"authentication": {"salt": "salt", "challenge": "chal"}}
    assert obs_ws.identify(hello, "pw")["authentication"] == obs_ws.auth_string("pw", "salt", "chal")
    assert "authentication" not in obs_ws.identify({}, "pw") and obs_ws.identify({}, "")["eventSubscriptions"] == 73
    key = obs_ws.new_key()
    good = f"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nSec-WebSocket-Accept: {obs_ws.accept_key(key)}".encode()
    assert obs_ws.check_handshake(good, key) is None
    assert "not a WebSocket server" in obs_ws.check_handshake(b"HTTP/1.1 200 OK\r\nServer: x", key)
    assert obs_ws.check_handshake(good, obs_ws.new_key()) is not None
    assert (
        obs_ws.peak_of([[0.2, 0.5, 0.6], [0.1, 0.9, 0.9]]) == 0.9
        and obs_ws.peak_of("x") == 0.0
        and obs_ws.peak_of([[1, 7]]) == 1.0
    )
    assert obs_ws.parse(b"not json") is None and obs_ws.parse(b'{"op": 5, "d": {"a": 1}}') == (5, {"a": 1})


def test_obs_settings_are_found_for_every_kind_of_install(tmp_path):
    home = tmp_path
    assert obs_ws.read_settings(home) == obs_ws.ServerSettings()  # no OBS here
    root = home / ".config" / "obs-studio"
    root.mkdir(parents=True)
    found = obs_ws.read_settings(home)
    assert found.found and not found.known and found.place == "installed normally"  # OBS, but it never set the server up
    (root / "global.ini").write_text(
        "[General]\nName=x\n\n[OBSWebSocket]\nFirstLoad=false\nServerEnabled=true\nServerPort=4460\nAuthRequired=true\nServerPassword=old-pw\n"
    )
    old = obs_ws.read_settings(home)
    assert (old.known, old.enabled, old.port, old.auth, old.password) == (True, True, 4460, True, "old-pw")
    folder = root / "plugin_config" / "obs-websocket"
    folder.mkdir(parents=True)
    (folder / "config.json").write_text(
        json.dumps({"server_enabled": False, "server_port": 4455, "server_password": "new-pw", "auth_required": True})
    )
    new = obs_ws.read_settings(home)  # where OBS keeps them now wins over the old file
    assert (new.enabled, new.port, new.password) == (False, 4455, "new-pw")
    flat = home / ".var/app/com.obsproject.Studio/config/obs-studio/plugin_config/obs-websocket"
    flat.mkdir(parents=True)
    (flat / "config.json").write_text(json.dumps({"server_enabled": True, "server_port": "70000", "server_password": 5}))
    import os

    os.utime(flat / "config.json", (time.time() + 50, time.time() + 50))  # (written last: the install in use)
    pak = obs_ws.read_settings(home)
    assert (pak.place, pak.enabled, pak.port, pak.password) == ("Flatpak", True, obs_ws.DEFAULT_PORT, "")
    assert "new-pw" not in repr(new) and "old-pw" not in repr(old)  # the password is never in what gets printed
    (folder / "config.json").write_text("{broken")
    assert obs_ws.read_settings(home).place == "Flatpak"
    snap = tmp_path / "other"
    (snap / "snap/obs-studio/current/.config/obs-studio").mkdir(parents=True)
    assert obs_ws.read_settings(snap).place == "Snap"


def test_what_obs_records_and_what_it_misses():
    engine = Engine(Mixer.demo(), MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    try:
        assert engine.obs_records() == ("", set()) and engine.obs_missing_channels() == []
        engine.recordings_now = [Recording(1, "OBS", "obs", "sluice_stream_mic")]
        assert engine.obs_records() == ("one", set()) and engine.obs_missing_channels() == []
        engine.recordings_now = [
            Recording(1, "OBS", "obs", "sluice_solo_mic_mic"),
            Recording(2, "OBS", "obs", "sluice_solo_game_mic"),
            Recording(3, "Discord", "discord", "sluice_solo_mic_mic"),
        ]
        mode, ids = engine.obs_records()
        assert mode == "per" and ids == {"mic", "game"}
        missing = [c.id for c in engine.obs_missing_channels()]
        assert "music" in missing and "mic" not in missing and "game" not in missing
        engine.set_mute("music", STREAM, True)  # (not in Broadcast: nothing is missing from the stream)
        assert "music" not in [c.id for c in engine.obs_missing_channels()]
        # Hear my stream: only what OBS records, while it records channels one by one and nothing records Broadcast
        assert engine.hear_only() is None
        engine.set_hear_broadcast(True)
        assert engine.hear_only() == {"mic", "game"}
        gains = engine._applied_gains
        assert gains[("game", STREAM)] > 0 and gains[("browser", STREAM)] == 0.0 and gains[("browser", MONITOR)] > 0
        engine.recordings_now.append(Recording(4, "Recorder", "simplescreenrecorder", "sluice_stream_mic"))
        assert engine.hear_only() is None  # another program records Broadcast: it is left whole
        engine.check_raw_mic(engine._born + 100.0)
        engine.set_hear_broadcast(False)
        assert engine._applied_gains[("browser", STREAM)] > 0
    finally:
        engine.shutdown()


# ---------------------------------------------------------------------------------------------- OBS: the connection
def test_sluice_connects_reads_the_sources_and_sets_a_new_one_so_that_you_hear_it(win, obs, qapp, tmp_path):
    state = _connect(win, obs, qapp, tmp_path)
    assert obs.identified == 1 and state.version == "31.0.2" and state.place == "installed normally"
    assert sorted(state.sources) == ["Alerts", "Mic", "Start page music"]  # (the camera has no sound: not a source here)
    # (each source's details come in answers of their own, one after another: waited for, not assumed. Under a busy full
    # run, asserting them at once failed now and then.)
    assert _wait(qapp, lambda: state.sources["Mic"].device == "sluice_solo_mic_mic") and state.sources["Mic"].sluice
    assert [s.name for s in state.own_sources()] == ["Alerts", "Start page music"]
    # the media source was not monitored: set to Monitor and Output, once, with Undo; the capture is left alone
    assert _wait(qapp, lambda: obs.inputs["Start page music"]["monitor"] == obs_ws.MONITOR_AND_OUTPUT)
    assert _wait(qapp, lambda: state.sources["Start page music"].heard and win.changes.items)
    assert obs.inputs["Mic"]["monitor"] == obs_ws.MONITOR_NONE
    change = win.changes.items[0]
    assert "Start page music" in change.text and "Monitor and Output" in change.text
    win.changes.undo(change)
    assert _wait(qapp, lambda: obs.inputs["Start page music"]["monitor"] == obs_ws.MONITOR_NONE)
    assert "Start page music" in win.engine.mixer.obs_sources_seen
    # a source added later in OBS appears and is set too; one you turned off stays off
    obs.add_source("Outro video")
    assert _wait(
        qapp, lambda: "Outro video" in state.sources and obs.inputs["Outro video"]["monitor"] == obs_ws.MONITOR_AND_OUTPUT
    )
    assert obs.inputs["Start page music"]["monitor"] == obs_ws.MONITOR_NONE
    obs.send_event("InputNameChanged", {"oldInputName": "Outro video", "inputName": "Outro"})
    obs.send_event("InputRemoved", {"inputName": "Alerts"})
    assert _wait(qapp, lambda: "Outro" in state.sources and "Alerts" not in state.sources and "Outro video" not in state.sources)
    # the password is not kept, logged or reported
    assert win.obs._password == ""
    text = win._obs_summary() + " ".join(what for _when, what in win.obs.history)
    assert obs.password not in text and "Connected to OBS 31.0.2" in text and "Start page music" in text


def test_faders_move_both_ways_and_on_air_knows_when_obs_is_live(win, obs, qapp, tmp_path):
    state = _connect(win, obs, qapp, tmp_path)
    win.open_obs_sources()
    dialog = win.obs_sources_dialog
    assert _wait(qapp, lambda: list(dialog.rows) == ["Alerts", "Start page music"])
    assert _wait(qapp, lambda: obs.subscriptions & obs_ws.EVENTS_METERS)  # the meters are asked for while it is open
    row = dialog.rows["Start page music"]
    row.slider.setValue(800)  # Sluice's 100% (0 dB)
    assert _wait(qapp, lambda: abs(obs.inputs["Start page music"]["db"]) < 0.05)
    row.slider.setValue(0)
    assert _wait(qapp, lambda: obs.inputs["Start page music"]["db"] <= -99.0) and row.value.text() == "Off"
    obs.move_fader("Alerts", -20.0)  # moved in OBS: Sluice follows
    assert _wait(qapp, lambda: state.sources["Alerts"].db == -20.0)
    assert _wait(qapp, lambda: "−20.0 dB" in dialog.rows["Alerts"].value.text())
    dialog.rows["Alerts"].mute.click()
    assert _wait(qapp, lambda: obs.inputs["Alerts"]["muted"] is True) and dialog.rows["Alerts"].mute.text() == "Muted"
    dialog.rows["Alerts"].hear.click()
    assert _wait(qapp, lambda: obs.inputs["Alerts"]["monitor"] == obs_ws.MONITOR_NONE)
    obs.meters({"Start page music": 0.5})
    assert _wait(qapp, lambda: state.sources["Start page music"].peak == 0.5) and row.meter.value() > 0
    dialog.close()
    assert _wait(qapp, lambda: not obs.subscriptions & obs_ws.EVENTS_METERS)  # and no longer when it is closed
    # live
    width = win.on_air_button.width()
    assert win.on_air_button.text() == "On Air"
    obs.go_live(True)
    assert _wait(qapp, lambda: "Live" in win.on_air_button.text()) and state.streaming
    assert win.on_air_button.width() == width  # (the top bar does not move)
    obs.go_live(False)
    assert _wait(qapp, lambda: win.on_air_button.text() == "On Air")
    # OBS closes: Sluice waits and comes back by itself
    obs.send_event("ExitStarted", {})
    assert _wait(qapp, lambda: state.status == obs_ws.WAITING and not state.sources)
    win.obs.poke()
    assert _wait(qapp, lambda: state.connected and obs.identified == 2)


def test_a_wrong_password_a_server_that_is_off_and_turning_it_off(win, obs, qapp, tmp_path):
    home = tmp_path / "home"
    obs.write_settings(home, enabled=False)
    win.obs.home = home
    win.obs.start()
    assert win.engine.obs.status == obs_ws.DISABLED
    section = next(c for c in app_setup.state(win.engine)[1] if c.key == "obs").sections[0]
    assert section.title == "Connect to OBS" and any("Enable WebSocket server" in what for what, _where in section.steps)
    real, obs.password = obs.password, "something-else"  # the file says one password, the server wants another
    obs.write_settings(home)
    obs.password = real
    obs.write_settings = None
    folder = home / ".config/obs-studio/plugin_config/obs-websocket/config.json"
    data = json.loads(folder.read_text())
    data["server_password"] = "wrong"
    folder.write_text(json.dumps(data))
    win.obs.poke()
    assert _wait(qapp, lambda: win.engine.obs.status == obs_ws.WRONG_PASSWORD)
    win.obs.poke()
    assert win.obs.socket is None  # (it waits a minute before trying that password again)
    win.set_obs_connect(False)
    assert win.engine.obs.status == obs_ws.OFF and json.loads(win.config_file.read_text())["obs_connect"] is False
    section = next(c for c in app_setup.state(win.engine)[1] if c.key == "obs").sections[0]
    assert section.checks[0].button == ("Connect to OBS", "obsconnect:on")


def test_the_obs_channels_card_shows_obs_sources_in_place_of_a_dial(win, obs, qapp, tmp_path):
    """beta.10 showed a panel here ("2 IN OBS" and a Sources button). 0.15.0-beta.11 (the user's choice, "A") puts a real
    Broadcast dial there instead, that moves OBS's own faders: its own test is in test_015_beta11. This one keeps what is
    the same: OBS's controls in place of Sluice's Broadcast dial, the card's size, Sources, and no alarm."""
    engine = win.engine
    engine.system.streams.append(Stream(9, "obs", "OBS", engine.system.sinks[0].name))
    engine.apply_rules(1.0)
    win.refresh_sources()
    win.make_obs_channel()
    _settle(qapp)
    card = next(c for c in win.console.cards if c.channel.label == "OBS")
    other = next(c for c in win.console.cards if c.channel.id == "game")
    controls = card.obs_broadcast
    assert controls.dial.isVisibleTo(win) and not card.dials[STREAM].isVisibleTo(win) and not card.mutes[STREAM].isVisibleTo(win)
    assert card.dials[MONITOR].isVisibleTo(win)  # how loud you hear it stays a dial
    assert not other.obs_broadcast.dial.isVisibleTo(win) and other.dials[STREAM].isVisibleTo(win)
    assert card.height() == other.height()  # (the card keeps its size)
    assert controls.dial.placeholder == "SET IN OBS" and controls.sources.text().upper() == "CONNECT"
    _connect(win, obs, qapp, tmp_path)
    assert _wait(qapp, lambda: controls.dial.placeholder == "" and controls.sources.text().upper() == "SOURCES")
    controls.sources.click()
    assert win.obs_sources_dialog is not None and win.obs_sources_dialog.isVisible()
    win.obs_sources_dialog.close()
    # with OBS recording channels one by one, the OBS channel in Broadcast is no alarm (a beta.9 report)
    engine.set_mute(card.channel.id, STREAM, False)
    # (the mock audio system says so too: the engine's own check, every few seconds, reads what it lists)
    engine.system.recs = engine.recordings_now = [Recording(1, "OBS", "obs", "sluice_solo_game_mic")]
    win.update_needs()
    assert not any(i.key.startswith("obsloop") for i in win.needs_items())


def test_channels_obs_does_not_record_are_named_and_can_be_added(win, obs, qapp, tmp_path, monkeypatch):
    from sluice import ui_dialog

    engine = win.engine
    # (the mock audio system says so too: the engine's own check, every few seconds, reads what it lists)
    engine.system.recs = engine.recordings_now = [
        Recording(1, "OBS", "obs", "sluice_solo_mic_mic"),
        Recording(2, "OBS", "obs", "sluice_solo_game_mic"),
    ]
    missing = [c.label for c in engine.obs_missing_channels()]
    assert "Music" in missing and "Game" not in missing
    section = next(c for c in app_setup.state(engine)[1] if c.key == "obs").sections[0]
    line = next(c for c in section.checks if "not in OBS" in c.text)
    assert "Music" in line.text and line.button is None and "Audio Input Capture" in line.text  # not connected: how to do it
    _connect(win, obs, qapp, tmp_path)
    section = next(c for c in app_setup.state(engine)[1] if c.key == "obs").sections[0]
    line = next(c for c in section.checks if "not in OBS" in c.text)
    assert line.button == ("Add to OBS", "obsadd:")
    asked = []
    monkeypatch.setattr(ui_dialog, "question", lambda *a, **k: (asked.append(a[2]), ui_dialog.Button.No)[1])
    win.add_missing_to_obs()
    assert len(asked) == 1 and "Music" in asked[0] and "Main" in asked[0] and obs.created == []  # asked first; No: nothing
    monkeypatch.setattr(ui_dialog, "question", lambda *a, **k: ui_dialog.Button.Yes)
    win.add_missing_to_obs()
    assert _wait(qapp, lambda: len(obs.created) == len(missing))
    made = {c["inputName"]: c for c in obs.created}
    music = made["Sluice: Music"]
    assert music["sceneName"] == "Main" and music["inputKind"] == "pulse_input_capture"  # the kind OBS records the others with
    assert music["inputSettings"] == {"device_id": "sluice_solo_music_mic"}
    assert _wait(qapp, lambda: "Sluice: Music" in engine.obs.sources and engine.obs.sources["Sluice: Music"].sluice)
    assert "Sluice: Music" not in [s.name for s in engine.obs.own_sources()]  # a Sluice channel: not one of OBS's own
    assert obs.inputs["Sluice: Music"]["monitor"] == obs_ws.MONITOR_NONE  # (a capture is never monitored by itself)


# ------------------------------------------------------------------------------------------------------ the window
def test_two_whole_rows_of_cards_show_at_1680_by_860(qapp, tmp_path):
    """A beta.9 report: at 1680x860 the second row's mute buttons were under the bottom of the window (55 px too little)."""
    for look in ("console", "clean"):
        mixer = Mixer.demo()
        mixer.hints_seen.append("firstrun")  # (not the welcome screen: the cards)
        mixer.look = look
        window = _window(qapp, tmp_path, mixer, size=(1680, 860))
        try:
            _settle(qapp, 12)
            console = window.console
            viewport = console.scroll.viewport()
            assert console._dial_used < console.base_dial_size(2)
            second = console.cards[console._columns]
            bottom = second.mapTo(viewport, second.rect().bottomLeft()).y()
            assert bottom <= viewport.height(), look
            for mute in second.mutes.values():
                assert mute.mapTo(viewport, mute.rect().bottomLeft()).y() <= viewport.height()
            window.resize(1680, 1200)  # room for the usual size again
            _settle(qapp, 12)
            assert console._dial_used == console.base_dial_size(2)
            window.resize(1000, 680)  # not even the smallest shows two rows: the usual size, and the list scrolls
            _settle(qapp, 12)
            assert console._dial_used == console.base_dial_size(2)
        finally:
            window.shutdown()
            window.engine.shutdown()


def test_mute_buttons_always_have_an_icon_to_cross_out(qapp, tmp_path):
    mixer = Mixer.demo()
    mixer.hints_seen.append("firstrun")
    window = _window(qapp, tmp_path, mixer, size=(1680, 860))
    try:
        _settle(qapp, 12)
        card = window.console.cards[0]
        assert window.console._dial_used == 100
        for mute in card.mutes.values():
            assert mute.icon_painter is not None and mute.slash and mute.width() >= 116
        master = window.console.master
        assert master.mutes[MONITOR].icon_painter is not None and master.mutes[MONITOR].slash
    finally:
        window.shutdown()
        window.engine.shutdown()


def test_the_clean_dial_shows_playing_bars_in_signal_colours(qapp):
    from PySide6.QtGui import QColor

    from sluice import ui_hud as hud
    from sluice.ui_dial import Dial

    looks.set_look("clean", 0.0)
    hud.apply_look()
    hud.set_reduce(True)  # (the bars stand still: the picture is the same each time)
    try:
        dial = Dial("Listen", hud.LISTEN, size=128)
        dial.resize(128, 128)

        def seen(level: float, muted: bool = False) -> dict:
            dial.set_muted(muted)
            dial.live = dial.peak = level
            image = dial.grab().toImage()
            found = {"green": 0, "amber": 0, "red": 0, "blue fill": 0}
            for x in range(40, 88):
                for y in range(74, 100):  # where the bars are, under the dB
                    c = image.pixelColor(x, y)
                    for name, wanted in (("green", hud.LIVE), ("amber", hud.WARN), ("red", hud.MUTE)):
                        w = QColor(wanted)
                        if abs(c.red() - w.red()) + abs(c.green() - w.green()) + abs(c.blue() - w.blue()) < 60:
                            found[name] += 1
            centre = image.pixelColor(64, 40)
            found["blue fill"] = int(centre.blue() > centre.red() + 25)
            return found

        quiet = seen(0.0)
        assert quiet["green"] == quiet["amber"] == quiet["red"] == 0
        playing = seen(hud.db_to_pos(-20.0))
        assert playing["green"] > 10 and playing["amber"] == 0 and playing["red"] == 0
        assert playing["blue fill"] == 0  # (beta.9 filled the centre with the mix's colour)
        loud = seen(hud.db_to_pos(-3.0))
        assert loud["amber"] > 10 and loud["green"] == 0
        clipping = seen(1.0)
        assert clipping["red"] > 10
        assert seen(0.9, muted=True) == {"green": 0, "amber": 0, "red": 0, "blue fill": 0}
    finally:
        hud.set_reduce(False)


def test_the_on_air_panel_keeps_a_history_and_every_way_in_opens_it(win, qapp):
    from PySide6.QtWidgets import QSystemTrayIcon

    win.toggle_on_air_panel(source="tray menu")
    _settle(qapp)
    panel = win._popover
    assert panel.isVisible() and panel.patience >= 1.0  # (the menu takes the focus as it closes: no closing over that)
    assert "opening (tray menu; window open)" in win.on_air_history[-1][1]
    win.toggle_on_air_panel(source="top bar")
    assert not panel.isVisible() and "closed (asked again: top bar)" in win.on_air_history[-1][1]
    # just closed: only a click on the tray icon is taken for the click that closed it
    win.toggle_on_air_panel(source="tray click")
    assert not panel.isVisible() and "not opened" in win.on_air_history[-1][1]
    win.toggle_on_air_panel(source="shortcut")
    assert panel.isVisible()
    panel.hide()
    win.engine.mixer.tray_click = "panel"
    panel.hidden_at = 0.0
    win._on_tray_activated(QSystemTrayIcon.ActivationReason.Trigger)
    assert panel.isVisible() and "tray click" in win.on_air_history[-1][1]
    panel.hide()
    # the running Sluice is asked from outside ("sluice --on-air", which a system-wide shortcut runs)
    from sluice.control_socket import ControlApi

    seen = []
    api = ControlApi(win.engine, on_change=seen.append)
    assert api.handle({"cmd": "on-air"}) == {"ok": True} and seen == ["on-air"]
    summary = win._on_air_summary()
    assert "opening (tray menu" in summary and "closed (asked again" in summary
    assert len(win.on_air_history) <= 30


def test_actions_for_system_wide_shortcuts(tmp_path, monkeypatch, capsys):
    from sluice import __main__ as main_module

    assert launcher.GLOBAL_KEYS == {"OnAir": "Meta+Shift+O", "MuteMic": "Meta+Shift+M"}
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    assert launcher.has_actions() is None and launcher.refresh_if_old() is False  # no entry: none is made
    path = launcher.launcher_path()
    path.parent.mkdir(parents=True)
    path.write_text("[Desktop Entry]\nType=Application\nName=Sluice\nExec=sluice\n")  # an entry from before
    assert launcher.has_actions() is False
    monkeypatch.setattr(launcher, "_refresh_menu_cache", lambda *_a: None)
    monkeypatch.setattr(launcher, "_refresh_icon_caches", lambda *_a: None)
    assert launcher.refresh_if_old() is True and launcher.has_actions() is True
    assert launcher.refresh_if_old() is False  # (once)
    # the two commands talk to the running Sluice and say so when there is none
    sent = []
    import sluice.control_socket as control

    monkeypatch.setattr(control, "send", lambda request, **_k: (sent.append(request), {"ok": True})[1])
    assert main_module.main(["--on-air"]) == 0 and main_module.main(["--mute-mic"]) == 0
    assert sent == [{"cmd": "on-air"}, {"cmd": "mic-mute", "state": "toggle"}]

    def nobody(_request, **_k):
        raise ConnectionRefusedError("no socket")

    monkeypatch.setattr(control, "send", nobody)
    assert main_module.main(["--on-air"]) == 1 and "not running" in capsys.readouterr().err


# ------------------------------------------------------------------------------------------------------ Steam names
def test_a_steam_game_installed_later_gets_its_name(tmp_path):
    steam = tmp_path / "steam"
    apps = steam / "steamapps"
    apps.mkdir(parents=True)
    (apps / "appmanifest_10.acf").write_text('"AppState"\n{\n\t"appid"\t\t"10"\n\t"name"\t\t"Old Game"\n}\n')
    catalog = Catalog.scan(desktop_dirs=[], steam_roots=[steam], home=tmp_path)
    engine = Engine(Mixer.demo(), MockSystem(), NullIO(realtime=False), NullLinker(), catalog=catalog)
    engine.start()
    try:
        assert engine.app_label("steam:10") == "Old Game" and catalog.scans == 1
        assert engine.app_label("steam:5152560") == "Steam game 5152560" and catalog.scans == 2  # looked again: not there
        (apps / "appmanifest_5152560.acf").write_text('"AppState"\n{\n\t"appid"\t\t"5152560"\n\t"name"\t\t"Shred a Billion"\n}\n')
        assert engine.app_label("steam:5152560") == "Steam game 5152560" and catalog.scans == 2  # (not again so soon)
        assert engine.app_label("steam:999") == "Steam game 999" and catalog.scans == 2  # (once a minute in all)
        engine._label_rescans.clear()
        engine._last_rescan = -1e9
        assert engine.app_label("steam:5152560") == "Shred a Billion" and catalog.scans == 3
        # a game the list never gets: the name it plays under, kept for when it is not running; never its sound library's
        stream = Stream(7, "shredabillion.exe", "FMOD Ex App", "sluice_ch_game", aliases=frozenset({"steam:777"}))
        assert plain_stream_name(stream) == "shredabillion"
        assert plain_stream_name(Stream(8, "moon", "Moon Sweepers", "x")) == "Moon Sweepers"
        engine.streams = [stream]
        engine._label_rescans["steam:777"] = time.monotonic()
        assert engine.app_label("steam:777") == "shredabillion"
        engine.streams = []
        assert engine.app_label("steam:777") == "shredabillion" and engine.mixer.app_names == {"steam:777": "shredabillion"}
    finally:
        engine.shutdown()
    assert Catalog().rescan() is False  # (a list that was not read from the disk has nothing to read again)


def test_app_names_and_the_obs_settings_are_saved(tmp_path):
    mixer = Mixer.demo()
    mixer.app_names = {"steam:777": "shredabillion"}
    mixer.obs_connect = False
    mixer.obs_sources_seen = ["Start page music"]
    path = tmp_path / "config.json"
    mixer.save(path)
    again = Mixer.load(path)
    assert (again.app_names, again.obs_connect, again.obs_sources_seen) == (
        {"steam:777": "shredabillion"},
        False,
        ["Start page music"],
    )
    data = json.loads(path.read_text())
    for key in ("app_names", "obs_connect", "obs_sources_seen"):
        del data[key]
    path.write_text(json.dumps(data))
    old = Mixer.load(path)
    assert (old.app_names, old.obs_connect, old.obs_sources_seen) == ({}, True, [])


# ----------------------------------------------------------------------------------------------------- the report
def _sound(channels: int = 18) -> np.ndarray:
    frames = np.zeros((4800, channels), dtype=np.float32)
    t = np.arange(4800)
    for c in (0, 1, 6, 7, 14, 15, 16, 17):  # (the inputs a beta.9 report marked "data"; the others were silent)
        frames[:, c] = 0.5 * np.sin(t * 0.05 * (c + 1))
    return frames


def test_the_report_reads_the_au_file_newer_pipewire_writes_to_a_pipe():
    """A beta.9 report marked the pair the microphone is on as "data, not sound" while the voice reached OBS: big-endian
    samples (an AU file) were read as little-endian."""
    frames = _sound()
    big = frames.astype(">f4").tobytes()
    au = b".snd" + struct.pack(">IIIII", 28, 0xFFFFFFFF, 6, 48000, 18) + b"\0\0\0\0" + big
    samples, how, data = report._samples_by_input(au, 18)
    assert how.startswith("an AU file, f32be, 18 channels") and data == [] and abs(float(np.abs(samples).max()) - 0.5) < 1e-3
    samples, how, data = report._samples_by_input(big, 18)  # no header at all: the floats only make sense this way round
    assert "f32be" in how and data == [] and abs(float(np.abs(samples[:, 0]).max()) - 0.5) < 1e-3
    samples, how, data = report._samples_by_input(frames.astype("<f4").tobytes(), 18)
    assert ", f32, " in how and data == []
    wide = np.zeros((480, 2), dtype=">i2")
    wide[:, 0] = 16384
    au16 = b".snd" + struct.pack(">IIIII", 24, 0xFFFFFFFF, 3, 48000, 2) + wide.tobytes()
    samples, how, data = report._samples_by_input(au16, 2)
    assert "s16be" in how and abs(float(samples[:, 0].max()) - 0.5) < 1e-3
    assert report._samples_by_input(b".snd" + struct.pack(">IIIII", 24, 0, 99, 48000, 2) + b"\0" * 64, 2)[0] is None
    # the pair in use is never condemned by this reading alone
    odd = frames.copy()
    odd[:, 0] = 7.0e9

    class _Process:
        def communicate(self, timeout=None):
            return odd.astype("<f4").tobytes(), b""

        def kill(self):
            pass

    text = report.input_levels("elgato", 18, popen=lambda *a, **k: _Process(), meter=0.25)
    assert "could not be read as sound here" in text and "not your microphone" in text and "-12 dB" in text


def test_the_report_has_the_new_parts(win, obs, qapp, tmp_path, monkeypatch):
    _connect(win, obs, qapp, tmp_path)
    win.toggle_on_air_panel(source="window menu")
    win._popover.hide()
    # (the mock audio system says so too: the engine's own check, every few seconds, reads what it lists)
    win.engine.system.recs = win.engine.recordings_now = [Recording(1, "OBS", "obs", "sluice_solo_game_mic")]
    info = win._report_info()
    assert "Connected to OBS 31.0.2" in info["obs"] and "Monitor and Output" in info["obs"]
    assert "OBS records channels one by one" in info["obs"] and "not recorded by OBS: " in info["obs"]
    assert obs.password not in json.dumps(info)
    assert "opening (window menu" in info["on_air"]
    assert "Meta+Shift+O" in info["shortcuts"] and "Ctrl+Shift+O" in info["shortcuts"]
    assert "Installed programs last read" in info["steam"]
    assert "painted a second" in info["drawing"] or "Nothing was drawn" in info["drawing"]
    game = next(line for line in info["channels"].splitlines() if line.startswith("Game"))
    music = next(line for line in info["channels"].splitlines() if line.startswith("Music"))
    assert game.endswith("OBS records it") and music.endswith("not in OBS")
    monkeypatch.setattr(report, "_run", lambda *a, **k: "Setting 'node.stream.restore-target' not found")
    assert "Sluice" in report._restore_target()
    # the Clean look has no dial readouts: the report no longer says "readouts all" for it
    win.engine.mixer.readout_mode = "all"
    win.set_look("clean")
    assert "no dial readouts" in win._console_summary() and "readouts all" not in win._console_summary()
    path = win.config_file
    monkeypatch.setattr(report, "config_path", lambda: path)
    assert "readouts none (the Clean look has none)" in report.look_summary()


def test_drawing_is_counted(qapp):
    from sluice import ui_hud as hud
    from sluice.ui_dial import Dial

    hud.paint_summary()
    dial = Dial("Listen", hud.LISTEN, size=128)
    dial.resize(128, 128)
    for _ in range(5):
        dial.grab()
    assert hud.PAINT["count"] >= 5 and hud.PAINT["seconds"] > 0.0
    hud.PAINT["since"] -= 10.0
    text = hud.paint_summary()
    assert "painted a second" in text and "console look" in text and hud.PAINT["count"] == 0


# ------------------------------------------------------------------------------------------------- the update pill (beta.10)
def _offer(latest="9.9.9"):
    from sluice.update_check import UpdateResult

    return UpdateResult("available", "0.15.0-beta.10", latest, "https://example.com/r", notes="- **New.**")


def _staging(monkeypatch, win, tmp_path, fail=""):
    """install_root and stage replaced: the download reports its progress, then succeeds (or fails with ``fail``)."""
    from sluice import update_install

    monkeypatch.setattr(update_install, "install_root", lambda *a: tmp_path)
    monkeypatch.setattr(update_install, "offer_problem", lambda root, result: "")

    def stage(result, root, progress=None):
        for done in (0, 45, 100):
            if progress is not None:  # (the automatic update shows no progress)
                progress(done, 100)
        if fail:
            raise update_install.UpdateError(fail)
        return result.latest

    win._stage_update = stage


def test_one_click_on_the_pill_downloads_with_progress_then_offers_restart(qapp, win, monkeypatch, tmp_path):
    """Click: the download runs in the background with its progress on the pill (no window in the way), then the pill says
    "Restart to update"; clicking that restarts into it. Right-click has What's new and Skip this version."""
    _staging(monkeypatch, win, tmp_path)
    seen = []
    win._update_bridge.pill_progress.connect(lambda d, t: seen.append(win.update_pill.text()))
    win._daily_result(_offer())
    assert win.update_pill.isVisibleTo(win) and win.update_pill.text() == "Update to 9.9.9"
    win._pill_menu()
    assert [a.text() for a in win._pill_menu_shown.actions()] == ["What's new", "Skip this version"]
    win._pill_menu_shown.close()
    win.update_pill.click()
    assert _wait(qapp, lambda: win._pill_state == "ready")
    assert win.update_pill.text() == "Restart to update" and "installed when you close Sluice" in win.update_pill.toolTip()
    assert win._update_progress_dialog is None  # (Update now in the dialog still shows one)
    win._set_pill("downloading", None, 45)
    assert win.update_pill.text() == "Downloading 45%" and not win.update_pill.isEnabled()
    win._set_pill("ready", None)
    win._pill_menu()
    assert [a.text() for a in win._pill_menu_shown.actions()] == ["What's new", "Restart now"]
    win._pill_menu_shown.close()
    restarted = []
    monkeypatch.setattr(win, "restart_into_update", lambda: restarted.append(True))
    win.update_pill.click()
    assert restarted == [True]


def test_a_failed_download_from_the_pill_says_why_and_can_be_tried_again(qapp, win, monkeypatch, tmp_path):
    from sluice import ui_dialog

    _staging(monkeypatch, win, tmp_path, fail="the checksum did not match")
    warned = []
    monkeypatch.setattr(ui_dialog, "warning", lambda parent, title, text: warned.append(text))
    win._daily_result(_offer())
    win.update_pill.click()
    assert _wait(qapp, lambda: bool(warned))
    assert "checksum" in warned[0] and win._pill_state == "available" and win.update_pill.text() == "Update to 9.9.9"


def test_the_automatic_update_shows_restart_to_update_and_looks_every_hour(qapp, win, monkeypatch, tmp_path):
    from sluice import ui_window, update_install

    _staging(monkeypatch, win, tmp_path)
    monkeypatch.setattr(update_install, "unavailable_reason", lambda root: "")
    looks_made = []
    win._update_check = lambda current, **kw: looks_made.append(1) or _offer()
    win.engine.mixer.auto_update = True
    win._auto_update_check()
    assert _wait(qapp, lambda: win._pill_state == "ready")
    assert win.update_pill.text() == "Restart to update" and "installed when you close Sluice" in win.status_label.text()
    assert looks_made == [1]
    win.engine.mixer.last_update_check -= ui_window.UPDATE_LOOK_SECONDS + 1
    win._daily_check()  # the hourly look: nothing to do while one waits
    assert looks_made == [1]
    win._set_pill("", None)
    win._update_check = lambda current, **kw: looks_made.append(1) or _offer("9.9.10")
    win.engine.mixer.last_update_check = time.time() - 30 * 60
    win._daily_check()  # not yet an hour since the last look
    assert looks_made == [1]
    win.engine.mixer.last_update_check -= ui_window.UPDATE_LOOK_SECONDS + 1
    win._daily_check()
    assert _wait(qapp, lambda: win._pill_state == "ready") and looks_made == [1, 1]


def test_sluice_looks_hourly_and_when_opened_from_the_tray_after_15_minutes(qapp, win, monkeypatch):
    from sluice import ui_window

    assert ui_window.UPDATE_LOOK_SECONDS <= 3600
    looks_made = []
    win._update_check = lambda current, **kw: looks_made.append(1) or _offer()
    mixer = win.engine.mixer
    mixer.last_update_check = time.time() - 10 * 60
    win.open_from_tray()
    assert looks_made == []  # 10 minutes: too soon
    mixer.last_update_check = time.time() - 16 * 60
    win.open_from_tray()
    assert _wait(qapp, lambda: win._pill_state == "available") and looks_made == [1]
    win.bring_to_front()  # (the sluice command and the like: no look)
    assert looks_made == [1]


def test_an_update_waiting_from_before_shows_at_start(qapp, win, monkeypatch, tmp_path):
    from sluice import update_install

    monkeypatch.setattr(update_install, "install_root", lambda *a: tmp_path)
    monkeypatch.setattr(update_install, "staged", lambda root: {"version": "9.9.9"})
    win.show_waiting_update()
    assert win._pill_state == "ready" and win.update_pill.text() == "Restart to update"


def test_the_tray_dot_and_the_on_air_panel_show_the_update(qapp, win):
    from sluice import ui_icons

    assert "update" in ui_icons.TRAY_DOTS
    win.engine.raw_mic = None
    assert win._tray_dot() != "update"
    win._daily_result(_offer())
    assert win._tray_dot() == "update"
    win.toggle_on_air_panel(source="tray click")
    panel = win._popover
    _settle(qapp)
    assert panel.update_button.isVisibleTo(panel) and panel.update_button.text() == "Update to 9.9.9"
    win._set_pill("ready", None)
    assert panel.update_button.text() == "Restart to update"
    win._set_pill("", None)
    assert not panel.update_button.isVisibleTo(panel) and win._tray_dot() is None
    panel.hide()


@pytest.mark.parametrize("look", ["console", "clean"])
def test_the_pill_moves_nothing_and_fits_a_1000_px_window(qapp, tmp_path, look):
    """Before beta.10, the pill sat at the far right: everything after the stretch slid left when it appeared, and in a
    1000 px window the bar needed 1109 px (Console) or 1076 px (Clean)."""
    for width in (1000, 1400, 1700):
        win = _window(qapp, tmp_path, size=(width, 860))
        try:
            win.set_look(look)
            _settle(qapp)
            bar = win.top_bar
            right = [w for w in (win.needs_button, win.on_air_button, win.settings_button) if w.isVisible()]
            before = [w.mapTo(win, w.rect().topLeft()).x() for w in right]
            for state in ("available", "downloading", "ready"):
                win._set_pill(state, _offer(), 45)
                _settle(qapp)
                assert bar.layout().minimumSize().width() <= bar.width(), (width, state, win.update_pill.text())
                assert [w.mapTo(win, w.rect().topLeft()).x() for w in right] == before, (width, state)
                assert win.update_pill.isVisible()
        finally:
            win.shutdown()
            win.engine.shutdown()
