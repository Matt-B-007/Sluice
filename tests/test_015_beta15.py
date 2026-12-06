# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.15: Sluice's inner workings in a Rust service (in the engine's library, sluice_dsp 0.17.0): settings, the
control socket (your own user only), app routing, updates and signatures, the report's clean-up, controllers and OBS.

Every other test runs against the service (and, with SLUICE_NO_RUST=1, against the Python fallback). The tests here
compare the two directly on many made-up inputs, so a difference shows up even where no other test looks."""

from __future__ import annotations

import json
import os
import random
import socket
import threading
import time
from pathlib import Path

import pytest

from sluice import model, service

ROOT = Path(__file__).resolve().parent.parent
rust = service.rust()
needs_service = pytest.mark.skipif(rust is None, reason="the Rust service is not installed (or SLUICE_NO_RUST is set)")


# ------------------------------------------------------------------------------------------------------ made-up inputs
ODD_TEXTS = ["", " ", "a", "Mic", "mic\n", "Bad Id", "x" * 30, "　pad　", "#ff6b9a", "#FF6B9A", "#12345g", "#abcdef\n"]
ODD_TEXTS += ["console", "clean", "aurora", "picture", "plasma", "G", "Z", "beta", "stable", "tray", "quit", "0.5", " 1e-1 "]


def odd_value(r: random.Random, depth: int = 0):
    kind = r.randrange(9 if depth < 2 else 6)
    if kind == 0:
        return None
    if kind == 1:
        return r.choice([True, False])
    if kind == 2:
        return r.choice([0, 1, 2, -5, 512, 1024, 7, 19999, 20000, -20000, 5001, 64, 127])
    if kind == 3:
        return r.choice([0.0, 0.5, 1.5, -3.25, 99.0, -99.0, 12.0, 2.0, 1e-5])
    if kind in (4, 5):
        return r.choice(ODD_TEXTS)
    if kind == 6:
        return [odd_value(r, depth + 1) for _ in range(r.randrange(4))]
    return {r.choice(ODD_TEXTS + ["monitor", "stream", "x", "y"]): odd_value(r, depth + 1) for _ in range(r.randrange(4))}


def some_of(r: random.Random, good, odd_chance=0.3):
    return odd_value(r) if r.random() < odd_chance else good


def made_up_settings(r: random.Random) -> dict:
    base = model.Mixer.demo().to_dict()
    data = {}
    for key, value in base.items():
        if key == "version":
            data[key] = 2
        elif r.random() < 0.15:
            continue  # left out
        else:
            data[key] = some_of(r, value, 0.25)
    for extra in ("theme", "skin", "look_colors", "skin_colors", "house_colors", "layout", "widget_skin", "widget_look"):
        if r.random() < 0.3:
            data[extra] = r.choice([None, True, False, "calm", "nexus", "glass", "original", "tile", "", "list", "dark"])
    if r.random() < 0.5:
        data["panel_places"] = {
            r.choice(ODD_TEXTS): r.choice([[1, 2], [True, 3], [1.0, 2], [1], [30000, 1], "x"]) for _ in range(3)
        }
    if r.random() < 0.5:
        data["desktop_widgets"] = [
            {
                "kind": r.choice(["mic", "channel", "dial", "nope", 3]),
                "mix": some_of(r, "monitor"),
                "channel": some_of(r, "music"),
                "x": some_of(r, 10),
                "y": some_of(r, -10),
                "places": some_of(r, {"DP-1": [1, 2], "": [1, 2], "HDMI": [1, True]}),
                "screen": some_of(r, "DP-1"),
            }
            for _ in range(r.randrange(4))
        ]
    if isinstance(data.get("channels"), list):
        for channel in data["channels"]:
            if isinstance(channel, dict):
                for key in list(channel):
                    if r.random() < 0.2:
                        channel[key] = odd_value(r)
                if isinstance(channel.get("levels"), dict) and r.random() < 0.6:
                    for mix in ("monitor", "stream"):
                        channel["levels"][mix] = r.choice([-80, -60.0, -12.5, 0, 6.5, 12, 30.0, True, "3", None])
                if isinstance(channel.get("mutes"), dict) and r.random() < 0.4:
                    channel["mutes"]["monitor"] = r.choice([True, False, 1, "yes", None])
                if r.random() < 0.3 and isinstance(channel.get("effects"), list):
                    channel["effects"].append(
                        r.choice(
                            [
                                {"kind": "vst3", "path": "/p/Plug.vst3"},
                                {"kind": "vst3", "name": "Named"},
                                {"kind": "builtin", "type": "gain", "id": "ABC"},
                                5,
                            ]
                        )
                    )
        if r.random() < 0.2:
            data["channels"].append(
                dict(data["channels"][0]) if data["channels"] and isinstance(data["channels"][0], dict) else {}
            )
    if r.random() < 0.05:
        data["version"] = r.choice([1, 2.0, "2", True, None])
    if isinstance(data.get("mixes"), list) and r.random() < 0.5:
        data["mixes"].append(
            {
                "id": r.choice(["monitor", "stream", "recording"]),
                "device": some_of(r, "speakers"),
                "gain_db": r.choice([-99, 0, 3.5, 40, True, "1"]),
                "mute": some_of(r, True),
                "limiter": some_of(r, False),
            }
        )
    return data


def _with_counter_ids(monkeypatch, make):
    counter = iter(range(10**6))
    monkeypatch.setattr(model, "new_effect_id", lambda: f"n{next(counter)}")
    return make()


def _both(monkeypatch, data):
    """(the service's mixer, Python's mixer), or None where Python cannot read the data at all."""
    try:
        python = _with_counter_ids(monkeypatch, lambda: model.Mixer._from_dict_python(json.loads(json.dumps(data))))
    except Exception:
        return None
    checked = json.loads(rust.settings_check(json.dumps(data), model.settings_rules()))
    ours = _with_counter_ids(monkeypatch, lambda: model.Mixer._from_checked(checked))
    return ours, python


# ------------------------------------------------------------------------------------------------------------ settings
@needs_service
def test_the_service_reads_settings_exactly_as_python_did(monkeypatch):
    r = random.Random(1515)
    compared = 0
    for _ in range(1500):
        data = made_up_settings(r)
        pair = _both(monkeypatch, data)
        if pair is None:
            continue
        ours, python = pair
        assert ours.to_dict() == python.to_dict(), json.dumps(data)[:2000]
        assert ours.dropped_plugins == python.dropped_plugins
        for attr in ("theme", "skin", "layout", "widget_skin", "widget_theme", "skin_colors"):  # (read, no longer written)
            assert getattr(ours, attr) == getattr(python, attr), (attr, data.get(attr))
        compared += 1
    assert compared > 1300


@needs_service
def test_real_settings_files_from_older_versions_read_the_same(monkeypatch, tmp_path):
    """Settings as 0.14, 0.15.0-beta.12 and beta.14 wrote them (the beta.12 copy in the tests is a real one)."""
    samples = [model.Mixer.demo().to_dict(), model.Mixer.default().to_dict()]
    old = model.Mixer.demo().to_dict()
    old["channels"][0]["effects"].append({"kind": "vst3", "path": "/usr/lib/vst3/Comp.vst3", "name": "Comp"})
    old["recording_mix"] = "recording"
    old["mixes"].append({"id": "recording", "device": None, "gain_db": 0.0, "mute": False, "limiter": True})
    del old["channels"][1]  # (no Desktop channel: settings from 0.14)
    samples.append(old)
    for data in samples:
        ours, python = _both(monkeypatch, data)
        assert ours.to_dict() == python.to_dict() and ours.dropped_plugins == python.dropped_plugins


OLD_VERSIONS = [("0.15.0-beta.14", "SLUICE_BETA14", "/tmp/b14/sluice"), ("0.15.0-beta.13", "SLUICE_BETA13", "/tmp/b13/sluice")]


@pytest.mark.parametrize("version,variable,default", OLD_VERSIONS)
def test_going_back_settings_carry_over_both_ways(tmp_path, version, variable, default):
    """Going back a version (Settings > Updates > Go back): the version before's own code (from its release zip, when it is
    on this computer), with this version's engine still installed (going back keeps it), reads what this version saved and
    runs its audio graph; what it saves, this version reads."""
    import subprocess
    import sys

    old = Path(os.environ.get(variable, default))
    if not (old / "sluice" / "model.py").is_file():
        pytest.skip(f"{version} is not unpacked here (set {variable} to its folder)")
    path = tmp_path / "config.json"
    mixer = model.Mixer.demo()
    mixer.look, mixer.glass, mixer.accent = "clean", 0.4, "solar"
    mixer.set_level("music", "monitor", -7.5)
    mixer.save(path)
    assert json.loads(path.read_text()) == mixer.to_dict()  # (the same file Python wrote)
    code = """
import json, sys
import numpy as np
from sluice import __version__, spectral
from sluice.audio_io import NullIO
from sluice.backend import MockSystem
from sluice.engine import Engine
from sluice.linker import NullLinker
from sluice.model import Mixer
m = Mixer.load(sys.argv[1])
read = m.to_dict()
engine = Engine(m, MockSystem(), NullIO(realtime=False), NullLinker())
engine.start()
engine.graph.process({c.id: np.zeros((2, 256), np.float32) for c in m.channels}, 256)
seen = {"version": __version__, "backend": spectral.BACKEND, "settings": read}
m.accent = "toxic"
m.save(sys.argv[1])
engine.shutdown()
print(json.dumps(seen))
"""
    env = dict(os.environ, PYTHONPATH=str(old), QT_QPA_PLATFORM="offscreen")
    done = subprocess.run([sys.executable, "-c", code, str(path)], capture_output=True, text=True, env=env, timeout=120, cwd="/")
    assert done.returncode == 0, done.stderr[-2000:]
    seen = json.loads(done.stdout.strip().splitlines()[-1])
    assert seen["version"] == version
    assert seen["backend"] == ("rust" if rust is not None else seen["backend"])  # (the newer engine works for it)
    assert seen["settings"] == mixer.to_dict()
    back = model.Mixer.load(path)
    assert back.accent == "toxic" and back.channel("music").levels["monitor"] == -7.5 and back.look == "clean"


@needs_service
def test_the_service_saves_whole_and_keeps_backups(tmp_path):
    path = tmp_path / "config.json"
    mixer = model.Mixer.default()
    mixer.save(path, backups=True)
    assert not model.list_backups(path)  # nothing to keep yet
    mixer.accent = "toxic"
    mixer.save(path, backups=True)
    backups = model.list_backups(path)
    assert len(backups) == 1 and json.loads(backups[0].read_text())["accent"] == "plasma"
    assert not (tmp_path / "config.tmp").exists()
    mixer.accent = "solar"
    mixer.save(path, backups=True)  # (within 15 minutes: no new backup)
    assert len(model.list_backups(path)) == 1
    later = time.time() + 16 * 60
    assert model.make_backup(path, "{}", now=later) is not None
    assert model.backup_before(path, "0.16") is not None and model.backup_before(path, "0.16") is None
    for n in range(8):
        model.make_backup(path, f'{{"n": {n}}}', now=later + (n + 1) * 1000)
        path.write_text(f'{{"n": {n}}}')
    assert len([p for p in model.list_backups(path) if "-before-" not in p.name]) <= model.BACKUPS_KEPT


# ------------------------------------------------------------------------------------------------------------ routing
def _engine_pair():
    from sluice.audio_io import NullIO
    from sluice.backend import Device, MockSystem
    from sluice.engine import Engine
    from sluice.linker import NullLinker

    engines = []
    for _ in range(2):
        system = MockSystem()
        system.sinks.append(Device("discord_capture", "Discord screen share", virtual=True))
        engine = Engine(model.Mixer.demo(), system, NullIO(realtime=False), NullLinker())
        engine.start()
        engines.append(engine)
    return engines


def _state(engine) -> dict:
    return {
        "history": dict(engine._move_history),
        "sent_to": dict(engine._sent_to),
        "backoff": dict(engine._move_backoff),
        "recent": dict(engine.recent_unassigned),
        "sinks": [(s.index, s.sink) for s in engine.system.streams],
        "errors": list(engine.errors),
        "notices": list(engine._notices),
    }


@needs_service
def test_the_service_moves_apps_exactly_as_python_did(monkeypatch):
    """Apps start and stop, something keeps moving one back, moves fail, an app sits on another program's output: step by
    step, the service and the Python rules make the same moves, remember the same things and say the same things."""
    from sluice.backend import Stream

    ours, theirs = _engine_pair()
    r = random.Random(77)
    keys = [
        ("spotify", frozenset()),
        ("discord", frozenset()),
        ("vlc", frozenset()),
        ("firefox", frozenset()),
        ("gamelauncher", frozenset()),
        ("hl2_linux", frozenset({"steam:220"})),
        ("obs", frozenset()),
        ("alerts", frozenset()),
    ]
    sinks = [
        "alsa_output.usb-Headset.analog-stereo",
        "discord_capture",
        "sluice_ch_music",
        "sluice_stream",
        "sluice_desktop",
        "sluice_solo_game",
        "alsa_output.pci-0000_01_00.1.hdmi-stereo",
    ]
    next_index = 100
    now = 10.0
    for step in range(400):
        now += r.choice([0.5, 0.5, 1.0, 3.0, 7.0, 400.0])
        roll = r.random()
        for engine in (ours, theirs):
            engine.system.move_error = None
        if roll < 0.25:
            key, aliases = r.choice(keys) if r.random() < 0.6 else (f"tool{r.randrange(20)}", frozenset())
            sink = r.choice(sinks)
            for engine in (ours, theirs):
                engine.system.streams.append(Stream(next_index, key, key.title(), sink, aliases))
            next_index += 1
        elif roll < 0.4 and ours.system.streams:
            at = r.randrange(len(ours.system.streams))
            for engine in (ours, theirs):
                del engine.system.streams[at]
        elif roll < 0.65 and ours.system.streams:  # something else moves an app (back)
            at = r.randrange(len(ours.system.streams))
            sink = r.choice(sinks)
            for engine in (ours, theirs):
                engine.system.streams[at].sink = sink
        elif roll < 0.75:  # a move fails (the app was put somewhere else first, so there is one to make)
            at = r.randrange(len(ours.system.streams)) if ours.system.streams else None
            for engine in (ours, theirs):
                engine.system.move_error = RuntimeError("busy")
                if at is not None:
                    engine.system.streams[at].sink = sinks[0]
        elif roll < 0.8:
            app = r.choice(keys)[0]
            channel = r.choice(["music", "game", "chat", None])
            for engine in (ours, theirs):
                engine.mixer.assign_app(app, channel)
        ours.apply_rules(now)
        with monkeypatch.context() as m:
            m.setattr(service, "_rust", None)
            theirs.apply_rules(now)
        assert _state(ours) == _state(theirs), f"step {step}"
    # and a fight on purpose: something moves Spotify back to the headphones every half second
    for engine in (ours, theirs):
        engine.system.move_error = None
        engine.mixer.assign_app("spotify", "music")
        engine.system.streams.append(Stream(999, "spotify", "Spotify", sinks[0]))
    for step in range(8):
        now += 0.5
        ours.apply_rules(now)
        with monkeypatch.context() as m:
            m.setattr(service, "_rust", None)
            theirs.apply_rules(now)
        assert _state(ours) == _state(theirs), f"fight step {step}"
        for engine in (ours, theirs):
            next(st for st in engine.system.streams if st.index == 999).sink = sinks[0]
    assert ours.system.moves and any("keeps being moved back" in e for e in ours.errors)


@needs_service
def test_the_service_links_the_same_ports():
    ours, theirs = _engine_pair()
    for engine in (ours, theirs):
        engine.mixer.channel("mic").devices = [
            "",
            "alsa_input.usb-Blue_Yeti.analog-stereo",
            "alsa_output.usb-Headset.analog-stereo.monitor",
        ]
    assert ours.desired_links() == ours._desired_links_service(rust)
    python = service._rust
    try:
        service._rust = None
        wanted = theirs.desired_links()
    finally:
        service._rust = python
    assert ours.desired_links() == wanted and wanted[0]


# ------------------------------------------------------------------------------------------- updates, report, controllers, OBS
def python(fn, *args, **kwargs):
    """``fn`` run by the Python fallback (the service switched off for the call)."""
    saved = service._rust
    service._rust = None
    try:
        return fn(*args, **kwargs)
    finally:
        service._rust = saved


@needs_service
def test_the_service_reads_versions_and_releases_as_python_did():
    from sluice import update_check as uc

    r = random.Random(9)
    words = ["", "-", ".", " ", "-beta", "beta", "-rc.", "rc", "a", "b", "pre", "alpha", "-Beta.", "x", "-dev", "RC"]
    for _ in range(3000):
        text = r.choice(["", " ", "v", "vv", "  v"]) + ".".join(str(r.randrange(30)) for _ in range(r.randrange(0, 5)))
        text += r.choice(words) + r.choice(["", str(r.randrange(20)), " 3", ".x", "..1"]) + r.choice(["", "+build", " "])
        for fn in (uc.parse_version, uc.is_prerelease, uc.version_key):
            assert fn(text) == python(fn, text), (fn.__name__, text)
        other = f"{r.randrange(3)}.{r.randrange(20)}.{r.randrange(3)}{r.choice(words)}{r.randrange(4)}"
        assert uc.is_newer(text, other) == python(uc.is_newer, text, other)

    def asset(name, https=True):
        return {"name": name, "browser_download_url": ("https://" if https else "http://") + "x.example/" + name}

    for _ in range(600):
        releases = []
        for _ in range(r.randrange(6)):
            tag = r.choice(["v0.15.0-beta.14", "v0.15.0-beta.15", "v0.15.0", "v0.14.2", "0.16.0-rc.1", "", None, 5, "junk"])
            item = {"tag_name": tag}
            if r.random() < 0.2:
                item["draft"] = r.choice([True, False, 1, 0, "", "yes"])
            if r.random() < 0.85:
                name = f"sluice-{tag}.zip" if isinstance(tag, str) and tag else "sluice-x.zip"
                files = [
                    asset(name, r.random() < 0.9),
                    asset(name + ".sha256", r.random() < 0.9),
                    asset(name + ".sha256.minisig"),
                ]
                item["assets"] = r.sample(files, r.randrange(len(files) + 1)) if r.random() < 0.5 else files
                if r.random() < 0.1:
                    item["assets"] = r.choice([None, {}, "x", [5]])
            releases.append(item)
        for channel in ("stable", "beta"):
            assert uc.pick_release(releases, channel) == python(uc.pick_release, releases, channel)
        for item in releases:
            assert uc.find_assets(item) == python(uc.find_assets, item)
            _zip, checksum = python(uc.find_assets, item)
            assert uc.find_signature(item, checksum) == python(uc.find_signature, item, checksum)


@needs_service
def test_the_service_checks_downloads_and_signatures_as_python_did(tmp_path):
    pytest.importorskip("cryptography")
    from minisign_helper import make_key, minisign

    from sluice import signing, update_install

    blob = tmp_path / "sluice.zip"
    blob.write_bytes(os.urandom(3 * 1024 * 1024 + 17))
    assert update_install.sha256_of(blob) == python(update_install.sha256_of, blob)
    digest = python(update_install.sha256_of, blob)
    for text in [
        f"{digest}  sluice.zip\n",
        f"{digest.upper()} *dir/sluice.zip",
        f"junk\n{digest}  other.zip\n{digest}",
        digest,
        f"  {digest}\tsluice.zip  ",
        f"{digest[:-1]}  sluice.zip",
        "",
        f"{digest}  sluice.zip\r\n",
    ]:
        assert update_install.parse_checksum(text, "sluice.zip") == python(update_install.parse_checksum, text, "sluice.zip")

    private, key_id, public = make_key()
    other, other_id, other_public = make_key(b"\x09" * 8)
    trusted = [signing.parse_public_key(public)]
    data = b"abc123  sluice-v1.zip\n"
    cases = [
        minisign(private, key_id, data),
        minisign(private, key_id, data, prehash=False),
        minisign(private, key_id, data + b"x"),  # (the data changed)
        minisign(other, key_id, data),  # (another key with the same id)
        minisign(other, other_id, data),  # (a key nobody trusts)
        minisign(private, key_id, data).replace("trusted comment: Sluice", "trusted comment: Other"),
        "nonsense",
        "untrusted comment: x\nAAAA\ntrusted comment: y\nAAAA\n",
        minisign(private, key_id, data).replace("\n", "\r\n"),
    ]
    for signature in cases:
        results = []
        for run in (lambda: signing.verify(data, signature, trusted), lambda: python(signing.verify, data, signature, trusted)):
            try:
                results.append(("ok", run()))
            except signing.SignatureError as exc:
                results.append(("refused", str(exc)))
        assert results[0] == results[1], signature
    assert signing.verify(data, cases[0], trusted) == f"key {trusted[0].shown_id}"


@needs_service
def test_the_service_keeps_sluices_two_keys_the_same_as_python():
    from sluice import signing

    text = (ROOT / "rust" / "sluice_dsp" / "src" / "service" / "updates.rs").read_text()
    listed = text.split("pub const PUBLIC_KEYS", 1)[1].split("];", 1)[0]
    for name, key in signing.PUBLIC_KEYS.items():
        assert f'"{name}"' in listed and f'"{key}"' in listed
        assert listed.index(f'"{name}"') < listed.index(f'"{key}"')


@needs_service
def test_the_service_cleans_reports_as_python_did(monkeypatch):
    import platform

    from sluice import report

    sample = Path("/mnt/user-data/uploads/687594aa-attachment.txt")
    texts = [sample.read_text(errors="replace")] if sample.is_file() else []
    texts.append(
        "User Name: alice\n  Host Name: box.lan\nCookie: 1234\nSerialNumber: XYZ123\n/home/alice/.config and /Users/bob/x "
        "and Z:\\home\\alice\\games and C:\\Users\\Bob\\x\n2026-12-06T11:27:32.1+00:00 oldbox kernel: usb 1-1\n"
        "/run/user/1000/pulse alsa_input.usb-Elgato_Systems_Wave_XLR_ABCD123456-00.multichannel usb-Foo_Bar_12345678-1\n"
        "aa:bb:cc:dd:ee:ff 0a_1b_2c_3d_4e_5f 192.168.1.2 10.0.0.1 0.11.0.1 ==0.10.0 127.0.0.1 255.255.255.255 1.2.3.4.5 v1.2.3.4\n"
        "fe80::1 ::1 :: 2001:db8::7 19:02:00 a::b 1:2:3:4:5:6:7:8 1:2:3:4:5:6:7:8:9 dead::beef::1\n"
        "76561198012345678 steam:1240440 ghp_" + "a" * 30 + " github_pat_" + "b" * 25 + "\n"
        "api_key=abcdef1 token: zzzzzz password = hunter22 Secret:<secret> passwd=12345\n"
        "Authorization: Bearer abc.def Authorization: token xyz\n"
        "ALICE alice alice2 malice Box BOX box.lan box\u3000x \x1cHost Name: y\n"
    )
    r = random.Random(4)
    for _ in range(200):  # (pieces of the texts above, shuffled, with odd separators)
        lines = "\n".join(texts[-1].splitlines()).split(" ")
        r.shuffle(lines)
        texts.append(r.choice([" ", "\n", "\t", ",", "\x1c"]).join(lines))
    for user, host in [("alice", "box.lan"), ("al", "localhost"), ("root", "x"), ("bob.smith", "my-pc.home.arpa"), ("", "")]:
        monkeypatch.setenv("USER", user)
        monkeypatch.setattr(platform, "node", lambda h=host: h)
        monkeypatch.setattr(Path, "home", classmethod(lambda cls, u=user: Path(f"/home/{u}" if u else "/")))
        for text in texts:
            assert report.anonymize(text) == python(report.anonymize, text), (user, host, text[:300])


@needs_service
def test_the_service_reads_controllers_as_python_did():
    from sluice import midi

    r = random.Random(5)
    for _ in range(300):
        data = bytes(
            r.choice([r.randrange(256), r.choice([0xB0, 0x90, 0x80, 0xC0, 0xD0, 0xF0, 0xF8, 0xE0]) | r.randrange(16)])
            for _ in range(r.randrange(40))
        )
        a, b = midi.Parser(), python(midi.Parser)
        assert a.feed(data) == b.feed(data) and a.feed(data[::-1]) == b.feed(data[::-1])
    for value in list(range(-3, 140)) + [10**6]:
        assert midi.fader_to_db(value) == python(midi.fader_to_db, value)
        assert midi.encoder_delta(value) == python(midi.encoder_delta, value)
    for _ in range(2000):
        binding = midi.Binding(
            "cc:1:7",
            r.choice(midi.KINDS),
            r.choice(["level", "mute", "master", "master-mute"]),
            r.choice(["", "mic"]),
            r.choice(["", "listen"]),
            r.choice([0.5, 1.0, 3.0]),
        )
        event = midi.MidiEvent(r.choice(["cc", "on", "off"]), 1, 7, r.randrange(128))
        assert midi.request_for(binding, event) == python(midi.request_for, binding, event)


@needs_service
def test_the_service_speaks_to_obs_as_python_did():
    from sluice import obs_ws

    r = random.Random(6)
    for _ in range(200):
        payload = os.urandom(r.choice([0, 1, 125, 126, 127, 65535, 65536, 70000]))
        mask = r.choice([b"", os.urandom(4)])
        opcode = r.choice([1, 2, 8, 9, 10])
        frame = obs_ws.encode_frame(opcode, payload, mask)
        assert frame == python(obs_ws.encode_frame, opcode, payload, mask)
        pieces = [frame[i : i + 7] for i in range(0, len(frame), 7)] if len(frame) < 2000 else [frame]
        a, b = obs_ws.FrameReader(), python(obs_ws.FrameReader)
        for piece in pieces:
            assert a.feed(piece) == b.feed(piece)
    big = bytes([0x81, 127]) + (obs_ws.MAX_MESSAGE + 1).to_bytes(8, "big")
    a, b = obs_ws.FrameReader(), python(obs_ws.FrameReader)
    assert a.feed(big) == b.feed(big) and a.error == b.error != ""
    first = obs_ws.encode_frame(1, b"he", b"")[:1]
    parts = bytes([0x01, 2]) + b"he" + bytes([0x80, 3]) + b"llo"  # (one message in two pieces)
    a, b = obs_ws.FrameReader(), python(obs_ws.FrameReader)
    assert a.feed(parts) == b.feed(parts) == [(1, b"hello")] and first
    key = obs_ws.new_key()
    good = f"HTTP/1.1 101 Switching Protocols\r\nSec-WebSocket-Accept: {python(obs_ws.accept_key, key)}\r\n\r\n".encode()
    for reply in [
        good,
        b"HTTP/1.1 200 OK\r\n\r\n",
        b"garbage",
        good.replace(b"101", b"1O1"),
        b"HTTP/1.1 101\r\nsec-websocket-accept:  x \r\n",
    ]:
        assert obs_ws.check_handshake(reply, key) == python(obs_ws.check_handshake, reply, key)
    for password, salt, challenge in [("", "", ""), ("hunter2", "c2FsdA==", "Y2hhbA=="), ("p\u00e4ss", "s", "c")]:
        assert obs_ws.auth_string(password, salt, challenge) == python(obs_ws.auth_string, password, salt, challenge)


@needs_service
def test_the_control_socket_is_the_services_and_only_yours(qapp, tmp_path):
    from sluice import control_socket

    class Api:
        engine = type("E", (), {"mic_muted": False})()

        def handle(self, request):
            return {"ok": True, "echo": request.get("cmd")}

        def meters(self):
            return {}

    path = str(tmp_path / "s.sock")
    server = control_socket.ControlServer(Api(), path)
    try:
        assert type(server).__name__ == "ServiceControlServer" and server.listening
        assert os.stat(path).st_mode & 0o777 == 0o600
        out = {}

        def client():
            out["mine"] = control_socket.send({"cmd": "status"}, path=path)
            s = socket.socket(socket.AF_UNIX)
            s.settimeout(3)
            s.connect(path)
            s.sendall(b"x" * (70 * 1024))
            out["big"] = json.loads(s.recv(4096).decode())
            s.close()

        thread = threading.Thread(target=client)
        thread.start()
        while thread.is_alive():
            qapp.processEvents()
            thread.join(0.005)
        assert out["mine"] == {"ok": True, "echo": "status"}
        assert out["big"] == {"ok": False, "error": "request too large"}
        server.pretend_peer_uid(os.getuid() + 1)  # someone else
        s = socket.socket(socket.AF_UNIX)
        s.settimeout(3)
        s.connect(path)
        try:
            s.sendall(b'{"cmd": "status"}\n')
            got = s.recv(4096)
        except (BrokenPipeError, ConnectionResetError):  # (hung up on before or after it was sent: either way, nothing)
            got = b""
        assert got == b""  # hung up on, nothing read or answered
        s.close()
    finally:
        server.close()
    assert not os.path.exists(path)


# ------------------------------------------------------------------------------------------------------------ the report
def test_the_report_names_the_service_and_compares_with_the_version_before(tmp_path, monkeypatch):
    from sluice import efficiency, logs, report

    line = report.service_summary()
    if rust is not None:
        assert line.startswith("Service: Rust (engine 0.17.0): settings, control socket, app routing, updates")
    else:
        assert line.startswith("Service: Python (the fallback")
    monkeypatch.setattr(logs, "state_dir", lambda: tmp_path)
    beta14 = {
        "taken": 1.0,
        "seconds": 1860.0,
        "cpu_seconds": 91.0,
        "by_state": {"open": {"seconds": 1860.0, "cpu_seconds": 91.0}},
        "rss_mb": 268.0,
        "startup": {"window shown": 0.44},
        "pid": 1,
    }
    (tmp_path / efficiency.SNAPSHOT_NAME).write_text(json.dumps(beta14))  # (no "version": beta.14 wrote it)
    (tmp_path / "running").write_text("x")
    monkeypatch.setattr(logs, "running_path", lambda: tmp_path / "running")
    tracker = efficiency.Tracker()
    tracker.write()
    history = efficiency.read_history()
    assert [h["version"] for h in history] == ["the version before", report.__version__]
    assert history[0]["cpu"] == pytest.approx(91.0 / 18.6, abs=0.01) and history[0]["rss_mb"] == 268.0
    now = {
        "seconds": 600.0,
        "cpu_seconds": 24.0,
        "by_state": {"open": {"seconds": 600.0, "cpu_seconds": 24.0}},
        "rss_mb": 190.0,
        "startup": {"window shown": 0.41},
    }
    said = efficiency.before_after_line(now)
    assert said.startswith("Before and after: the version before: CPU 4.9%, 4.9% with the window open, RAM 268 MB")
    assert f"-> {report.__version__}: CPU 4.0%" in said and "window shown 0.41 s after start (over 10 min)" in said
    assert report.before_after(now).startswith("\nBefore and after:")
    assert efficiency.before_after_line(now, history=[]) == "" and report.before_after(None) == ""
    tracker.write()  # (written again: still one entry for each version)
    assert len(efficiency.read_history()) == 2
