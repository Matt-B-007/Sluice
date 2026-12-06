# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.13: a built-in de-esser, the Noise Reducer's AI kind (nnnoiseless), VST3 plugins no longer loaded (and
pedalboard no longer needed to run Sluice), and a control socket that accepts only your own user."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from test_015_beta10 import _settle, _window
from sluice import control_socket, dsp, effects, engine_install, spectral, voicefx
from sluice.effects import BUILTINS, EffectInstance, PlainStage, Stage
from sluice.model import BUILTIN_ORDER, VOICE_CHAIN, Effect, Mixer, canonical_order, new_effect_id, voice_chain_effects

ROOT = Path(__file__).resolve().parent.parent
SR = 48000
needs_rust = pytest.mark.skipif(voicefx.AiDenoise is None, reason="the Rust engine is switched off (SLUICE_NO_RUST)")
needs_graph = pytest.mark.skipif(not dsp.NATIVE_GRAPH, reason="the Rust graph is switched off (SLUICE_NO_RUST)")


def stereo(x):
    return np.stack([x, x]).astype(np.float32)


def run(fx, audio, sizes=(1024, 333, 512, 128)):
    out, i, k = [], 0, 0
    while i < audio.shape[1]:
        n = sizes[k % len(sizes)]
        out.append(np.asarray(fx.process(np.ascontiguousarray(audio[:, i : i + n]))))
        i, k = i + n, k + 1
    return np.concatenate(out, axis=1)


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(np.square(x, dtype=np.float64))) + 1e-12)


def vowel(seconds=1.0):
    t = np.arange(int(SR * seconds)) / SR
    return 0.3 * np.sin(2 * np.pi * 180 * t) + 0.15 * np.sin(2 * np.pi * 700 * t) + 0.05 * np.sin(2 * np.pi * 2400 * t)


def ess(seconds=1.0, seed=1):
    """An "s": noise that leans to the top (white noise differenced twice)."""
    noise = np.random.default_rng(seed).standard_normal(int(SR * seconds) + 2)
    return np.diff(np.diff(noise)) * 0.05


def coloured_noise(seconds, exponent, seed=2):
    """Noise that falls with frequency: 0.5 is pink, 1 is brown (a fan, an air conditioner)."""
    n = int(SR * seconds)
    spectrum = np.fft.rfft(np.random.default_rng(seed).standard_normal(n))
    freq = np.fft.rfftfreq(n, 1 / SR)
    freq[0] = 1.0
    shaped = np.fft.irfft(spectrum / freq**exponent, n)
    return shaped / np.std(shaped)


# ------------------------------------------------------------------------------------------------- the de-esser
def test_the_de_esser_turns_an_s_down_and_leaves_a_vowel_alone():
    fx = voicefx.PythonDeEsser(SR)
    fx.reduction_db = 6.0
    v = stereo(vowel())
    out = run(fx, v)
    assert np.max(np.abs(out - v)) < 2e-6 and fx.activity_db == 0.0  # a vowel: what goes in comes out
    fx = voicefx.PythonDeEsser(SR)
    fx.reduction_db = 6.0
    s = stereo(ess())
    out = run(fx, s)
    cut = rms_db(s[:, SR // 4 :]) - rms_db(out[:, SR // 4 :])
    assert 2.5 < cut <= 6.05 and fx.activity_db == pytest.approx(-6.0, abs=0.05)  # the top is down by the Amount
    fx.reduction_db = 0.0  # Amount 0: nothing (after the release)
    run(fx, s[:, : SR // 2])
    tail = s[:, SR // 2 :]
    assert np.max(np.abs(run(fx, tail) - tail)) < 2e-6
    # silence and near-silence: nothing to do, nothing odd
    quiet = np.zeros((2, 2048), dtype=np.float32)
    assert not np.any(run(voicefx.PythonDeEsser(SR), quiet)) and np.all(np.isfinite(run(fx, quiet)))


@needs_rust
@pytest.mark.parametrize("rate", [44100, 48000, 96000])
def test_the_rust_de_esser_is_the_python_one(rate):
    import sluice_dsp

    signal = stereo(np.concatenate([vowel(0.4), ess(0.4), vowel(0.3) + ess(0.3)]))
    signal[1] *= 0.7  # (the two sides differ)
    python, rust = voicefx.PythonDeEsser(rate), sluice_dsp.DeEsser(rate)
    python.reduction_db = rust.reduction_db = 9.0
    a, b = run(python, signal), run(rust, signal)
    assert a.shape == b.shape == signal.shape and a.dtype == b.dtype == np.float32
    assert np.max(np.abs(a - b)) < 1e-6
    assert rust.activity_db == pytest.approx(python.activity_db, abs=1e-6)
    python.wake()
    rust.wake()
    assert np.max(np.abs(run(python, signal) - run(rust, signal))) < 1e-6


def test_the_de_esser_is_a_built_in_effect_after_the_eq_and_before_the_compressor():
    assert BUILTIN_ORDER.index("eq") < BUILTIN_ORDER.index("deesser") < BUILTIN_ORDER.index("compressor")
    assert "deesser" in BUILTINS and ("deesser", "De-esser") in effects.builtin_names()
    assert "deesser" not in VOICE_CHAIN  # (added from the Effects window: nobody's chain changes by itself)
    chain = voice_chain_effects() + [Effect(new_effect_id(), "builtin", "De-esser", type="deesser")]
    order = [e.type for e in canonical_order(chain)]
    assert order.index("eq") + 1 == order.index("deesser") == order.index("compressor") - 1
    instance = EffectInstance(Effect("d1", "builtin", "De-esser", type="deesser", params={"reduction_db": 40.0}))
    assert instance.usable and isinstance(instance.stage, PlainStage)
    assert instance.effect.params == {"reduction_db": 12.0}  # held to its range
    out = instance.stage.process(stereo(ess(0.2)), SR)
    assert out.shape == (2, int(SR * 0.2))
    assert instance.stage.activity_db < -3.0  # (what the voice chain's arc reads)


# ----------------------------------------------------------------------------------------------------- AI denoise
@needs_rust
def test_the_ai_reducer_removes_noise_that_the_reduction_allows_and_keeps_the_length():
    import sluice_dsp

    assert sluice_dsp.AiDenoise.DELAY_FRAMES == 480
    fan = stereo(coloured_noise(4.0, 1.0) * 0.01)
    for reduction, least, most in ((12.0, 11.0, 12.5), (24.0, 20.0, 24.5)):
        ai = sluice_dsp.AiDenoise(SR)
        ai.reduction_db = reduction
        out = run(ai, fan)
        assert out.shape == fan.shape and np.all(np.isfinite(out))  # as many samples out as in, at any block size
        cut = rms_db(fan[:, 2 * SR :]) - rms_db(out[:, 2 * SR :])
        assert least < cut < most, (reduction, cut)
        assert ai.activity_db < -6.0
    # Reduction 0 is the sound itself, one frame (10 ms) late
    ai = sluice_dsp.AiDenoise(SR)
    ai.reduction_db = 0.0
    out = run(ai, fan)
    assert np.max(np.abs(out[:, 480:] - fan[:, :-480])) < 1e-6 and not np.any(out[:, :480])
    # a voice-like sound alone comes through (a buzz made of harmonics, not a real voice: within 4 dB)
    t = np.arange(3 * SR) / SR
    voiced = sum(np.sin(2 * np.pi * 140 * k * t) / k for k in range(1, 30)) * 0.08 * (np.sin(2 * np.pi * 2 * t) > 0)
    ai = sluice_dsp.AiDenoise(SR)
    kept = run(ai, stereo(voiced))
    assert abs(rms_db(kept[:, SR:]) - rms_db(stereo(voiced)[:, SR:])) < 4.0
    with pytest.raises(ValueError):
        sluice_dsp.AiDenoise(44100)


def test_the_noise_reducer_has_a_kind_standard_or_ai():
    spec = next(s for s in BUILTINS["noise_reducer"].params if s.key == "ai")
    assert spec.choices == ("Standard", "AI") and spec.default == 0
    standard = EffectInstance(Effect("n1", "builtin", "Noise Reducer", type="noise_reducer"))
    assert standard.effect.params["ai"] == 0.0
    assert isinstance(standard.stage, Stage) and not isinstance(standard.stage, PlainStage)  # joins the Echo Reducer
    info = next(i for i in standard.param_infos() if i.key == "ai")
    assert info.choices == ("Standard", "AI")
    standard.set_param("ai", 0.7)  # a choice is a whole number
    assert standard.effect.params["ai"] == 1.0
    standard.set_param("reduction_db", 18.0)  # ("ai" is not a setting of the processor: no error setting the others)
    assert standard.stage.values == {"reduction_db": 18.0}
    out = standard.stage.process(stereo(vowel(0.1)), SR)
    assert out.shape == (2, SR // 10)


@needs_rust
def test_ai_runs_at_48_khz_and_standard_stands_in_at_other_rates():
    ai = EffectInstance(Effect("n2", "builtin", "Noise Reducer", type="noise_reducer", params={"ai": 1.0}))
    assert isinstance(ai.stage, PlainStage)
    assert type(ai.stage.ensure(48000)).__name__ == "AiDenoise"
    assert effects.ai_note(48000) == ""
    other = EffectInstance(Effect("n3", "builtin", "Noise Reducer", type="noise_reducer", params={"ai": 1.0}))
    assert type(other.stage.ensure(44100)).__name__ == "NoiseReducer"
    assert "44.1 kHz" in effects.ai_note(44100) and "Standard" in effects.ai_note(44100)
    out = other.stage.process(stereo(vowel(0.1))[:, :4410], 44100)
    assert out.shape == (2, 4410)


def test_ai_without_the_engine_is_standard_and_says_so(monkeypatch):
    monkeypatch.setattr(voicefx, "AiDenoise", None)
    instance = EffectInstance(Effect("n4", "builtin", "Noise Reducer", type="noise_reducer", params={"ai": 1.0}))
    assert instance.usable and not isinstance(instance.stage, PlainStage)
    assert "engine" in effects.ai_note(48000)


@pytest.fixture
def rig(tmp_path):
    from sluice.audio_io import NullIO
    from sluice.backend import MockSystem
    from sluice.engine import Engine
    from sluice.linker import NullLinker

    engine = Engine(Mixer.demo(), MockSystem(), NullIO(realtime=False), NullLinker())
    engine.start()
    yield engine
    engine.shutdown()


@needs_rust
def test_choosing_ai_makes_the_effect_again_and_the_chain_stays_in_rust(rig):
    engine = rig
    mic = next(c for c in engine.mixer.channels if c.devices)
    reducer = next(e for e in mic.effects if e.type == "noise_reducer")
    before = engine.effect_instance(reducer.id)
    before.stage.profile = "kept"
    engine.set_effect_param(reducer.id, "ai", 1.0)
    after = engine.effect_instance(reducer.id)
    assert after is not before and isinstance(after.stage, PlainStage) and reducer.params["ai"] == 1.0
    assert after.stage.profile == "kept"  # (Measure my room's noise profile, for when Standard is chosen again)
    engine.io.process_once(256)  # (the chain is swapped on the audio thread, at the next block)
    board = engine.graph.channels[mic.id].board
    assert board is not None and after.stage in board._parts
    assert engine.graph._native_items(engine.graph.channels[mic.id]) is not None  # every part has a Rust twin
    engine.set_effect_param(reducer.id, "ai", 1.0)  # the same choice again: nothing is remade
    assert engine.effect_instance(reducer.id) is after
    engine.set_effect_param(reducer.id, "reduction_db", 20.0)  # a slider still reaches the live effect
    engine.io.process_once(256)
    assert reducer.params["reduction_db"] == 20.0 and after.stage.values["reduction_db"] == 20.0
    assert after.stage.ensure(engine.io.sample_rate).reduction_db == 20.0
    engine.set_effect_param(reducer.id, "ai", 0.0)
    assert not isinstance(engine.effect_instance(reducer.id).stage, PlainStage)
    # the de-esser on the same channel, in its place, also in Rust
    added = engine.add_effect(mic.id, Effect(new_effect_id(), "builtin", "De-esser", type="deesser"))
    assert added.usable
    types = [e.type for e in mic.effects]
    assert types.index("eq") + 1 == types.index("deesser")
    engine.io.process_once(256)
    assert engine.graph._native_items(engine.graph.channels[mic.id]) is not None


@needs_graph
def test_the_rust_graph_runs_a_chain_with_the_new_effects():
    import sluice_dsp

    class Host:
        def __init__(self):
            self.graph, self.on = None, False

        def set_native(self, graph):
            self.graph = graph

        def use_native(self, on):
            self.on = on

    graph = dsp.Graph(SR, ["monitor", "stream"])
    graph.set_channels(["mic"])
    items = [
        PlainStage(lambda sr: sluice_dsp.AiDenoise(sr), {"reduction_db": 12.0}),
        PlainStage(lambda sr: voicefx.DeEsser(sr), {"reduction_db": 6.0}),
    ]
    graph.set_chain("mic", [SimpleNamespace(items=items)])
    host = Host()
    assert graph.attach_native(host)
    graph.set_gain("mic", "stream", 1.0)
    assert graph.native_active and host.on and graph.native_reason == ""
    # the same blocks through the Rust graph and through a Python graph with its own copies of the effects: the same sound
    reference = dsp.Graph(SR, ["monitor", "stream"])
    reference.set_channels(["mic"])
    reference.set_chain(
        "mic",
        [
            SimpleNamespace(
                items=[
                    PlainStage(lambda sr: sluice_dsp.AiDenoise(sr), {"reduction_db": 12.0}),
                    PlainStage(lambda sr: voicefx.PythonDeEsser(sr), {"reduction_db": 6.0}),
                ]
            )
        ],
    )
    reference.set_gain("mic", "stream", 1.0)
    graph.live = reference.live = True
    sound = stereo(np.concatenate([vowel(0.5) + coloured_noise(0.5, 1.0) * 0.01, ess(0.5), vowel(0.5)]))
    for start in range(0, sound.shape[1] - 512, 512):
        block = np.ascontiguousarray(sound[:, start : start + 512])
        got = graph.native.process({"mic": block.copy()}, 512)
        want = reference.process({"mic": block.copy()}, 512)
        assert np.all(np.isfinite(got["stream"]))
        assert np.max(np.abs(got["stream"] - want["stream"])) < 1e-5, start


# ------------------------------------------------------------------------------------------- no pedalboard needed
@needs_rust
def test_sluice_runs_its_whole_voice_chain_without_pedalboard():
    """In its own process, with pedalboard made impossible to import: every effect of the voice chain (and Gain and the
    De-esser) builds, the chain runs, and the Rust graph takes all of it."""
    code = """
import sys
sys.modules["pedalboard"] = None  # importing it now fails
import numpy as np
from sluice import dsp, effects
from sluice.effects import EffectInstance
from sluice.model import Effect, voice_chain_effects, canonical_order
assert effects._pedalboard() is None and effects.can_build()
chain = voice_chain_effects() + [Effect("g", "builtin", "Gain", type="gain"), Effect("d", "builtin", "De-esser", type="deesser")]
instances = [EffectInstance(e) for e in canonical_order(chain)]
assert all(i.usable for i in instances), [(i.effect.type, i.error) for i in instances]
graph = dsp.Graph(48000, ["monitor", "stream"])
graph.set_channels(["mic"])
graph.set_chain("mic", instances)
channel = graph.channels["mic"]
assert channel.board is not None
assert graph._native_items(channel) is not None
audio = (np.random.default_rng(0).standard_normal((2, 4800)) * 0.1).astype(np.float32)
out = channel.board(audio, 48000)
assert out.shape == audio.shape and np.all(np.isfinite(out))
print("ok")
"""
    env = dict(os.environ, PYTHONPATH=str(ROOT), QT_QPA_PLATFORM="offscreen")
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, timeout=120)
    assert done.returncode == 0 and done.stdout.strip() == "ok", done.stderr[-2000:]


def test_pedalboard_is_only_for_the_tests():
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    needed = pyproject.split("dependencies = [", 1)[1].split("]", 1)[0]
    assert "pedalboard" not in needed
    extras = pyproject.split("[project.optional-dependencies]", 1)[1].split("[", 1)[0]
    assert "pedalboard" in extras
    assert "python-pedalboard" not in (ROOT / "packaging" / "aur" / "PKGBUILD").read_text(encoding="utf-8")


def test_the_engines_number_is_the_same_everywhere():
    cargo = (ROOT / "rust" / "sluice_dsp" / "Cargo.toml").read_text(encoding="utf-8")
    wheel = (ROOT / "rust" / "sluice_dsp" / "pyproject.toml").read_text(encoding="utf-8")
    assert f'version = "{engine_install.ENGINE_VERSION}"' in cargo and f'version = "{engine_install.ENGINE_VERSION}"' in wheel
    assert spectral.RUST_EXPECTED == engine_install.ENGINE_VERSION == "0.17.0"  # (0.15.0-beta.15: the service is in it)
    assert "nnnoiseless" in cargo and "default-features = false" in cargo
    if spectral.BACKEND == "rust":
        assert spectral.RUST_VERSION == engine_install.ENGINE_VERSION and not spectral.rust_is_older()
    assert spectral.rust_is_older("0.15.0")  # the engine before: Sluice asks for the new one


# ---------------------------------------------------------------------------------------- VST3 plugins retired
def _config_with_a_plugin(tmp_path) -> Path:
    mixer = Mixer.default()
    data = mixer.to_dict()
    mic = next(c for c in data["channels"] if c["devices"])
    mic["effects"].insert(
        2,
        {
            "id": "abc123",
            "kind": "vst3",
            "name": "Shiny Reverb",
            "path": "/x/Shiny.vst3",
            "plugin_name": "Shiny",
            "state": "QUJD",
        },
    )
    path = tmp_path / "config.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_a_saved_vst3_plugin_is_taken_off_kept_in_the_file_and_named_once(tmp_path):
    path = _config_with_a_plugin(tmp_path)
    before = json.loads(path.read_text(encoding="utf-8"))
    mixer = Mixer.load(path)
    mic = next(c for c in mixer.channels if c.devices)
    assert all(e.kind == "builtin" for e in mic.effects)
    wanted = [e["type"] for e in next(c for c in before["channels"] if c["devices"])["effects"] if e["kind"] == "builtin"]
    assert [e.type for e in mic.effects] == wanted  # the other effects are as they were
    assert mixer.dropped_plugins == [(mic.label, "Shiny Reverb")]
    assert [(cid, entry["name"], entry["state"]) for cid, entry in mixer.retired_effects] == [(mic.id, "Shiny Reverb", "QUJD")]
    mixer.save(path)
    again = Mixer.load(path)
    assert again.dropped_plugins == []  # said once
    assert again.retired_effects == mixer.retired_effects  # and still in the file
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["retired_effects"][0]["effect"]["path"] == "/x/Shiny.vst3"
    # junk in that key is ignored
    saved["retired_effects"] = [5, {"channel": 1}, {"channel": "mic", "effect": "x"}]
    assert Mixer.from_dict(saved).retired_effects == []


def test_needs_a_look_names_the_plugin_until_it_is_dismissed(qapp, tmp_path):
    path = _config_with_a_plugin(tmp_path)
    mixer = Mixer.load(path)
    mixer.hints_seen.append("firstrun")
    window = _window(qapp, tmp_path, mixer)
    try:
        item = next(i for i in window.needs_items() if i.key == "vst3-retired")
        assert "Shiny Reverb" in item.line and "Mic" in item.line and "going back a version" in item.more
        assert window.retired_plugins() == [("Mic", "Shiny Reverb")]
        item.ignore()
        assert not any(i.key == "vst3-retired" for i in window.needs_items())
        assert "vst3-retired" in window.engine.mixer.hints_seen
    finally:
        window.shutdown()
        window.engine.shutdown()


def test_the_version_before_reads_what_this_one_saves(tmp_path):
    """Going back a version: 0.15.0-beta.12's own code (from its release zip, when it is on this computer) reads a settings
    file saved by this version with a De-esser, the Noise Reducer set to AI and a retired plugin: every channel, level and
    older effect is there, and nothing raises."""
    old = Path(os.environ.get("SLUICE_BETA12", "/tmp/b12/sluice"))
    if not (old / "sluice" / "model.py").is_file():
        pytest.skip("0.15.0-beta.12 is not unpacked here (set SLUICE_BETA12 to its folder)")
    path = _config_with_a_plugin(tmp_path)
    mixer = Mixer.load(path)
    mic = next(c for c in mixer.channels if c.devices)
    mic.effects.append(Effect(new_effect_id(), "builtin", "De-esser", type="deesser", params={"reduction_db": 5.0}))
    mic.effects = canonical_order(mic.effects)
    next(e for e in mic.effects if e.type == "noise_reducer").params["ai"] = 1.0
    mixer.set_level("music", "monitor", -7.5)
    mixer.save(path)
    code = """
import json, sys
from sluice import __version__
from sluice.model import Mixer
from sluice.effects import EffectInstance
m = Mixer.load(sys.argv[1])
mic = next(c for c in m.channels if c.devices)
usable = {e.type: EffectInstance(e).usable for e in mic.effects}
print(json.dumps({"version": __version__, "channels": [c.id for c in m.channels], "types": [e.type for e in mic.effects],
                  "usable": usable, "music": m.channel("music").levels["monitor"]}))
"""
    env = dict(os.environ, PYTHONPATH=str(old), QT_QPA_PLATFORM="offscreen")
    done = subprocess.run([sys.executable, "-c", code, str(path)], capture_output=True, text=True, env=env, timeout=120, cwd="/")
    assert done.returncode == 0, done.stderr[-2000:]
    seen = json.loads(done.stdout.strip().splitlines()[-1])
    assert seen["version"] == "0.15.0-beta.12"
    assert seen["channels"] == [c.id for c in mixer.channels] and seen["music"] == -7.5
    assert [t for t in seen["types"] if t != "deesser"] == [e.type for e in mic.effects if e.type != "deesser"]
    assert seen["usable"]["noise_reducer"] and seen["usable"]["compressor"]  # (the unknown "ai" setting is ignored there)
    assert seen["usable"].get("deesser") is False  # the De-esser is unknown to beta.12: kept in the list, skipped


# ------------------------------------------------------------------------------------------- the control socket
def test_the_control_socket_knows_who_is_at_the_other_end():
    import socket

    a, b = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        assert control_socket.peer_uid(a.fileno()) == os.getuid()
        assert a.fileno() >= 0 and b.fileno() >= 0  # (asking closes neither end)
        a.sendall(b"x")
        assert b.recv(1) == b"x"
    finally:
        a.close()
        b.close()
    assert control_socket.peer_uid(-1) is None and control_socket.peer_uid(None) is None


def test_a_connection_from_another_user_is_hung_up_on(qapp, tmp_path, monkeypatch):
    from PySide6.QtNetwork import QLocalSocket

    class Api:
        engine = SimpleNamespace(mic_muted=False)

        def handle(self, request):
            return {"ok": True}

        def meters(self):
            return {}

    path = str(tmp_path / "c.sock")
    server = control_socket.ControlServer(Api(), path)
    assert server.listening
    assert os.stat(path).st_mode & 0o077 == 0  # the file itself: nothing for other users
    try:
        # (0.15.0-beta.15: the check is in the service, which a Python stand-in for peer_uid cannot reach; both versions
        # take the other user's id through pretend_peer_uid instead)
        server.pretend_peer_uid(os.getuid() + 1)
        client = QLocalSocket()
        client.connectToServer(path)
        assert client.waitForConnected(1000)
        for _ in range(50):
            qapp.processEvents()
            if client.state() == QLocalSocket.LocalSocketState.UnconnectedState:
                break
            client.waitForDisconnected(20)
        assert client.state() == QLocalSocket.LocalSocketState.UnconnectedState and not server._buffers
        server.pretend_peer_uid(None)  # (asked of the system again: it says you)
        mine = QLocalSocket()
        mine.connectToServer(path)
        assert mine.waitForConnected(1000)
        # (0.15.0-beta.15: the service accepts on its own thread, so the test waits for it, up to 3 s, instead of assuming
        # that ten turns of the window's loop are enough; on a busy computer they were not)
        for _ in range(150):
            _settle(qapp, 1)
            if server._buffers:
                break
            time.sleep(0.02)
        assert len(server._buffers) == 1
        mine.abort()
    finally:
        server.close()


def test_a_tmp_folder_that_is_not_privately_yours_is_refused(tmp_path, monkeypatch):
    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    monkeypatch.delenv("SLUICE_SOCKET", raising=False)
    shared = tmp_path / "shared"
    shared.mkdir(mode=0o777)
    os.chmod(shared, 0o777)
    monkeypatch.setattr(control_socket.os, "getuid", os.getuid)
    real = os.path.join
    monkeypatch.setattr(control_socket, "socket_path", control_socket.socket_path)

    def fake_tmp(demo=False):  # the same checks, on a folder the test can make
        import stat

        info = os.lstat(shared)
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise OSError(f"{shared} is not a private folder of yours")
        return real(shared, "sluice-control.sock")

    monkeypatch.setattr(control_socket, "socket_path", fake_tmp)
    with pytest.raises(ConnectionError):
        control_socket.safe_socket_path()
    os.chmod(shared, 0o700)
    assert control_socket.safe_socket_path().endswith("sluice-control.sock")
    # with no socket at all, the server simply does not listen
    server = control_socket.ControlServer(SimpleNamespace(), "")
    assert not server.listening
    server.close()


# -------------------------------------------------------------------------------------------------- the windows
@pytest.mark.parametrize("look", ["console", "clean"])
def test_the_effects_window_and_the_voice_chain_show_the_new_effects(qapp, tmp_path, look):
    from sluice.ui_effects import ChoiceRow, EffectsDialog

    mixer = Mixer.demo()
    mixer.hints_seen.append("firstrun")
    mixer.look = look
    window = _window(qapp, tmp_path, mixer)
    try:
        engine = window.engine
        mic = next(c for c in engine.mixer.channels if c.devices)
        mic.effects = voice_chain_effects()
        for effect in mic.effects:
            engine._instances[effect.id] = EffectInstance(effect)
        deesser = Effect(new_effect_id(), "builtin", "De-esser", type="deesser")
        engine.add_effect(mic.id, deesser)
        dialog = EffectsDialog(engine, mic, window)
        dialog.show()
        _settle(qapp)
        dialog._build_add_menu()
        assert "De-esser" in [a.text() for a in dialog.add_button.menu().actions()]
        names = [dialog.list.item(i).text() for i in range(dialog.list.count())]
        row = next(i for i, n in enumerate(names) if "Noise Reducer" in n)
        dialog.list.setCurrentRow(row)
        _settle(qapp)
        choice = dialog._choices["ai"]
        assert isinstance(choice, ChoiceRow) and [choice.box.itemText(i) for i in range(choice.box.count())] == ["Standard", "AI"]
        assert "reduction_db" in dialog._rows and "ai" not in dialog._rows
        reducer = next(e for e in mic.effects if e.type == "noise_reducer")
        choice.box.setCurrentIndex(1)
        _settle(qapp, 10)
        assert reducer.params["ai"] == 1.0
        assert dialog._choices["ai"].box.currentIndex() == 1  # shown again, with AI chosen
        if voicefx.AiDenoise is not None:
            assert isinstance(engine.effect_instance(reducer.id).stage, PlainStage)
        dialog.close()
        # the voice chain: the De-esser's module, with an arc that follows what the effect is taking off
        you = window.console.you
        you.rebuild_chain()
        _settle(qapp, 8)
        if not you._compact:
            module = next(m for m in you.modules if m.effect.type == "deesser")
            stage = engine.effect_instance(deesser.id).stage
            stage.process(np.stack([ess(0.2), ess(0.2)]).astype(np.float32), SR)
            module.update_live(-12.0)
            assert module.work > 0.5 and "6" in module.value
            module.effect.bypass = True
            module.update_live(-12.0)
            assert module.work == 0.0
            module.effect.bypass = False
            module.grab()
            ai_module = next(m for m in you.modules if m.effect.type == "noise_reducer")
            ai_module.update_live(-12.0)
            assert ai_module.value.upper() == "AI"
    finally:
        window.shutdown()
        window.engine.shutdown()
