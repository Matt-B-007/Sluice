#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# 0.15.0-beta.16: Sluice's Rust window against a real, private PipeWire and WirePlumber (never a desktop's sound): it makes
# its devices, takes the default output and microphone, links its node to the pretend headphones and microphone, moves an
# app to its channel, carries sound, and gives everything back when it quits.
#   bash tools/test-window-pipewire.sh [path/to/sluice-window]
set -euo pipefail
cd "$(dirname "$0")/.."
window="${1:-$(bash tools/window-path.sh)}"
if [ ! -x "$window" ]; then
    echo "FAILED: there is no window program at $window (build it first: cd rust/sluice_app && cargo build)"
    exit 1
fi
started="$(bash tools/start-test-pipewire.sh)"
eval "$started"
# (the window's settings and its record of what it changed live in the private folder too)
export XDG_CONFIG_HOME="$XDG_RUNTIME_DIR/config" XDG_STATE_HOME="$XDG_RUNTIME_DIR/state"
# (the window and the test's players are stopped too, if a failure left them running)
trap 'kill ${pid:-} ${player:-} ${obs:-} ${zoom:-} ${pinned:-} ${busy[@]:-} 2>/dev/null || true; xargs kill <"$XDG_RUNTIME_DIR/pids" 2>/dev/null || true; rm -rf "$XDG_RUNTIME_DIR"' EXIT
mkdir -p "$XDG_CONFIG_HOME/sluice"
python3 - "$XDG_CONFIG_HOME/sluice/config.json" <<'PY'
import json, sys
demo = json.load(open("rust/sluice_app/src/demo.json"))
for c in demo["channels"]:
    if c["id"] == "mic":
        c["devices"] = [""]
        c["separate_output"] = True
    if c["id"] == "music":
        c["apps"] = ["pw-play"]
    if c["id"] == "game":
        c["apps"] = ["steam:730"]  # (a Steam game, known by its game id: 0.15.0-beta.21)
demo["buffer_frames"] = 512
json.dump(demo, open(sys.argv[1], "w"))
PY
fail() {
    echo "FAILED: $*" >&2
    # (the window's last messages, not its level readings, 0.15.0-beta.21: those filled the 30 lines)
    grep -v "^sluice: levels " "$XDG_RUNTIME_DIR/window.log" | tail -n 30 >&2 || true
    exit 1
}
# Every PipeWire tool, and sluice ctl, gets a time limit: one that hangs (a PipeWire that stops answering) fails the test
# with what it was doing, instead of waiting until GitHub gives up after hours (0.15.0-beta.17: a run waited 77 minutes).
# (timeout runs the program itself, not these functions, so nothing calls itself.)
pactl() { timeout 15 pactl "$@"; }
pw-metadata() { timeout 15 pw-metadata "$@"; }
pw-link() { timeout 15 pw-link "$@"; }
pw-dump() { timeout 15 pw-dump; }
pw-top() { timeout 15 pw-top "$@"; }
ctl() { timeout 15 "$window" ctl "$@"; }
# Whether a process still runs: there, and not a zombie (one that has stopped but was not yet collected by its parent).
# (0.15.0-beta.27: WirePlumber is started by tools/start-test-pipewire.sh, which exits, so it is handed to process 1. In
# GitHub's containers process 1 is a placeholder that never collects anything, so a stopped WirePlumber stayed a zombie,
# `kill -0` still found it, and the test said "the old WirePlumber did not stop" on Debian, Fedora and Arch.)
still_running() {
    kill -0 "$1" 2>/dev/null || return 1
    local state
    state="$(sed 's/.*) //' "/proc/$1/stat" 2>/dev/null | cut -d' ' -f1)"
    [ -n "$state" ] && [ "$state" != Z ] && [ "$state" != X ]
}
# what the test is doing now, so a log that stops shows where
doing() { echo "  ... $*" >&2; }
defaults() { pw-metadata -n default 0 2>/dev/null || true; }
# (the test tells the window to quit at the end, as a logout does; SLUICE_QUIT_AFTER is only a backstop. It used to be
# the only way, after 32 seconds, which a slow GitHub machine could reach before the test had finished.)
SLUICE_TEST_REPORT="$XDG_RUNTIME_DIR/report.txt" SLUICE_DEBUG_LEVELS=1 SLUICE_QUIT_AFTER=240 QT_QPA_PLATFORM=offscreen "$window" >"$XDG_RUNTIME_DIR/window.log" 2>&1 &
pid=$!
doing "the window makes its devices and takes the defaults"
ok=false
for _ in $(seq 1 60); do
    if pactl list short sinks 2>/dev/null | grep -q sluice_desktop && defaults | grep -q '"name":"sluice_desktop"'; then
        sleep 0.5 # (the microphone is made the default a moment after the output, 0.16.0-beta.15)
        ok=true
        break
    fi
    sleep 0.2
done
"$ok" || fail "Sluice: Desktop was not made the default output"
pactl list short sources | grep -q sluice_stream_mic || fail "Sluice: Stream is missing"
pactl list short sources | grep -q sluice_solo_mic_mic || fail "Sluice: Mic is missing"
defaults | grep -q '"name":"sluice_solo_mic_mic"' || fail "Sluice: Mic was not made the default microphone"
pw-metadata -n settings 0 clock.force-quantum 2>/dev/null | grep -q "'512'" || fail "the buffer was not set to 512"
doing "the links"
# the links: the node to the headphones, the microphone into the node, Stream into its source (You and Stream: the
# mixes' names from 0.16.0-beta.1, Listen and Broadcast before)
# (0.16.0-beta.11: waited for, up to ten seconds. They were looked at once, one second after the devices, and on a busy
# machine Sluice was still making them.)
sleep 1
for _ in $(seq 1 45); do
    links="$(pw-link -l 2>/dev/null)"
    if grep -A1 'sluice:out_monitor_L' <<<"$links" | grep -q fake_headphones &&
        grep -A1 'sluice:out_stream_L' <<<"$links" | grep -q sluice_stream_mic; then break; fi
    sleep 0.2
done
grep -q 'sluice:out_monitor_L' <<<"$links" || fail "You (the headphones' mix) is not linked"
grep -A1 'sluice:out_monitor_L' <<<"$links" | grep -q fake_headphones || fail "You does not play to the headphones"
grep -A1 'sluice:out_stream_L' <<<"$links" | grep -q sluice_stream_mic || fail "Stream does not reach Sluice: Stream"
grep -B1 'sluice:in_mic_L' <<<"$links" | grep -q fake_mic || grep -A1 'fake_mic:monitor_FL' <<<"$links" | grep -q 'sluice:in_mic_L' || fail "the microphone is not linked into Sluice"
doing "an app is moved to its channel"
# an app on the Music channel is moved to Music's input
python3 -c "import wave,struct,math; w=wave.open(\"$XDG_RUNTIME_DIR/tone.wav\",\"wb\"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000); w.writeframes(b\"\".join(struct.pack(\"<hh\", int(9000*math.sin(i*0.06)), int(9000*math.sin(i*0.06))) for i in range(48000*8)))"
pw-play "$XDG_RUNTIME_DIR/tone.wav" >/dev/null 2>&1 &
player=$!
moved=false
for _ in $(seq 1 40); do
    if pw-link -l 2>/dev/null | grep -A2 -i 'pw-play' | grep -q 'sluice_ch_music'; then
        moved=true
        break
    fi
    sleep 0.2
done
"$moved" || fail "the app was not moved to its channel"
# its sound comes out of the headphones, through Sluice (the Music channel is heard in You). Tried three times: the first
# recording can start before the move has settled.
heard() {
    timeout 1.5 pw-record --target fake_headphones -P stream.capture.sink=true --rate 48000 --channels 2 --format s16 \
        "$XDG_RUNTIME_DIR/heard.wav" >/dev/null 2>&1 &
    local recorder=$!
    sleep 0.7
    pw-link -l 2>/dev/null | grep -A1 "pw-record\|^fake_headphones:monitor" | head -n 6 >"$XDG_RUNTIME_DIR/recorder-links" || true
    wait "$recorder" || true
    python3 - "$XDG_RUNTIME_DIR/heard.wav" <<'PY'
import struct, sys, wave
w = wave.open(sys.argv[1])
data = w.readframes(w.getnframes())
peak = max((abs(v) for v in struct.unpack("<%dh" % (len(data) // 2), data)), default=0)
# the tone is 9000; Music is at -8 dB in You, so about 3600 should arrive (Sluice's mixing and gain, measured)
print("headphones peak", peak, w.getnframes(), file=sys.stderr)
sys.exit(0 if 3000 < peak < 4200 else 1)
PY
}
doing "sound reaches the headphones"
sound=false
for _ in 1 2 3 4 5; do
    if heard; then
        sound=true
        break
    fi
done
if ! "$sound"; then
    echo "what the recorder was linked to:" >&2
    cat "$XDG_RUNTIME_DIR/recorder-links" >&2 || true
    pw-top -b -n 2 2>/dev/null | grep -v " 0 *$" | tail -n 25 >&2 || true
    pw-dump 2>/dev/null | python3 -c "
import json, sys
objs = json.load(sys.stdin)
for o in objs:
    if o.get('type', '').endswith('Link'):
        i = o.get('info', {})
        print('link', o['id'], i.get('output-port-id'), '->', i.get('input-port-id'), i.get('state'), i.get('error'))
" | grep -v "active None" >&2 || true
    grep "levels" "$XDG_RUNTIME_DIR/window.log" | tail -n 4 >&2 || true
    grep -c "levels" "$XDG_RUNTIME_DIR/window.log" >&2 || true
fi
"$sound" || fail "no sound reached the headphones through Sluice (or not at Music's You level)"
doing "sluice ctl"
# the control socket (sluice ctl, Stream Deck buttons)
# (each answer is read whole before it is searched: grep -q stops reading at the first match, and sluice ctl, still
# writing, was then cut off, which pipefail counted as a failure)
answer="$(ctl status)" || fail "sluice ctl status failed: $answer"
grep -q "^music" <<<"$answer" || fail "sluice ctl status did not list the channels: $answer"
answer="$(ctl --json mic-mute on)" || fail "sluice ctl mic-mute on failed: $answer"
grep -q '"mic_muted":true' <<<"$answer" || fail "sluice ctl mic-mute did not mute the microphone: $answer"
ctl mic-mute off >/dev/null || fail "sluice ctl mic-mute off failed"
ctl level music --mix listen --set -60 >/dev/null || fail "sluice ctl level failed"
sleep 0.5
heard || true  # (Music turned all the way down: nothing should arrive now)
python3 - "$XDG_RUNTIME_DIR/heard.wav" <<'PY' || fail "Music was turned down with sluice ctl, but its sound still arrived"
import struct, sys, wave
w = wave.open(sys.argv[1])
data = w.readframes(w.getnframes())
sys.exit(0 if max((abs(v) for v in struct.unpack("<%dh" % (len(data) // 2), data)), default=0) < 50 else 1)
PY
if ctl level nothing --set 0 >/dev/null 2>&1; then fail "sluice ctl accepted a channel that does not exist"; fi

kill "$player" 2>/dev/null || true

doing "an app that WirePlumber does not link ends up in its channel"
# (0.15.0-beta.21: Chrome's new stream, moved before it played anywhere, was sometimes never linked by WirePlumber and stayed
# silent. A player that asks not to be linked at all is the same for Sluice: it must see the stream plays into nothing,
# ask again, then link it to Music itself.)
sleep 1
pw-play -P '{ node.autoconnect = false }' "$XDG_RUNTIME_DIR/tone.wav" >/dev/null 2>&1 &
player=$!
linked=false
for _ in $(seq 1 60); do
    if pw-link -l 2>/dev/null | grep -A2 -i 'pw-play' | grep -q 'sluice_ch_music'; then
        linked=true
        break
    fi
    sleep 0.2
done
"$linked" || fail "an app WirePlumber did not link was not linked to its channel: $(grep -i 'pw-play\|plays into' "$XDG_RUNTIME_DIR/window.log" | tail -n 4)"
grep -q "linked it to sluice_ch_music itself" "$XDG_RUNTIME_DIR/window.log" ||
    fail "the window did not say it linked the app itself: $(grep -i 'plays into' "$XDG_RUNTIME_DIR/window.log" | tail -n 3)"
kill "$player" 2>/dev/null || true

doing "an app that goes back to Desktop just after it was moved is moved again"
# (0.16.0-beta.7) a Proton game (No Asteroids) opened its sound again on the default device just after Sluice moved it, and
# then stayed on Desktop: for the two seconds after a move the rules leave the stream alone, and nothing made them run
# again. Here the player is put back on Desktop inside those two seconds, as the game did.
sleep 1
pw-play "$XDG_RUNTIME_DIR/tone.wav" >/dev/null 2>&1 &
player=$!
on_music=false
for _ in $(seq 1 40); do
    if pw-link -l 2>/dev/null | grep -A2 -i 'pw-play' | grep -q 'sluice_ch_music'; then
        on_music=true
        break
    fi
    sleep 0.1
done
"$on_music" || fail "the app was not moved to its channel before it was put back"
input="$(pactl -f json list sink-inputs 2>/dev/null | python3 -c 'import json,sys
for s in json.load(sys.stdin):
    if "pw-play" in (s.get("properties", {}).get("application.name", "") + s.get("properties", {}).get("application.process.binary", "")):
        print(s["index"]); break')"
[ -n "$input" ] || fail "the player's stream was not found"
pactl move-sink-input "$input" sluice_desktop || fail "the player could not be put back on Desktop"
# (asked again while it is not there: PipeWire can still be busy with Sluice's own move, and the request is then lost)
for _ in 1 2 3 4 5; do
    sleep 0.2
    if pw-link -l 2>/dev/null | grep -A2 -i 'pw-play' | grep -q 'sluice_desktop'; then break; fi
    pactl move-sink-input "$input" sluice_desktop || true
done
back=false
for _ in $(seq 1 50); do
    sleep 0.2
    if grep -q "plays into sluice_desktop instead of sluice_ch_music; moving it again" "$XDG_RUNTIME_DIR/window.log" &&
        pw-link -l 2>/dev/null | grep -A2 -i 'pw-play' | grep -q 'sluice_ch_music'; then
        back=true
        break
    fi
done
"$back" || fail "the app put back on Desktop was not moved to its channel again: $(grep -i 'pw-play\|plays into' "$XDG_RUNTIME_DIR/window.log" | tail -n 4)"
kill "$player" 2>/dev/null || true

doing "an app that closes its sound and opens a new one is moved at once"
# (0.16.0-beta.7) what No Asteroids really did: PipeWire gives the new stream the old one's number, and Sluice took it for the
# one it had just moved and left it on Desktop. The second player starts as the first one ends, well within the two seconds
# a moved stream is looked after; it must be moved by the rules, not found on Desktop two seconds later.
sleep 1
before="$(grep -c 'instead of sluice_ch_music' "$XDG_RUNTIME_DIR/window.log" || true)"
for _ in 1 2 3 4 5; do
    pw-play "$XDG_RUNTIME_DIR/tone.wav" >/dev/null 2>&1 &
    player=$!
    reopened=false
    for _ in $(seq 1 100); do
        if pw-link -l 2>/dev/null | grep -A2 -i 'pw-play' | grep -q 'sluice_ch_music'; then
            reopened=true
            break
        fi
        sleep 0.1
    done
    "$reopened" || fail "a new stream was not moved to its channel: $(grep -i 'pw-play' "$XDG_RUNTIME_DIR/window.log" | tail -n 4)"
    kill "$player" 2>/dev/null || true
    wait "$player" 2>/dev/null || true
done
after="$(grep -c 'instead of sluice_ch_music' "$XDG_RUNTIME_DIR/window.log" || true)"
[ "$before" = "$after" ] || fail "a new stream was taken for the one before it: $(grep -i 'pw-play' "$XDG_RUNTIME_DIR/window.log" | tail -n 6)"
grep -q "keeps being moved back" "$XDG_RUNTIME_DIR/window.log" && fail "opening its sound again counted as being moved back"

doing "a Steam game is known by its game id"
# (0.15.0-beta.21) a program Steam started with SteamGameId=730 plays on the channel that has "steam:730", whatever it is
# called (a Proton game is wine64-preloader or steam_app_730 to PipeWire)
SteamGameId=730 pw-cat --playback -P '{ application.name = "steam_app_730" }' "$XDG_RUNTIME_DIR/tone.wav" >/dev/null 2>&1 &
player=$!
moved=false
for _ in $(seq 1 40); do
    if pw-link -l 2>/dev/null | grep -A2 -i 'steam_app_730\|pw-cat' | grep -q 'sluice_ch_game'; then
        moved=true
        break
    fi
    sleep 0.2
done
kill "$player" 2>/dev/null || true
"$moved" || fail "the Steam game (SteamGameId=730) was not moved to the Game channel: $(grep -i 'steam\|moved' "$XDG_RUNTIME_DIR/window.log" | tail -n 3)"

doing "OBS and a call app are set up"
# apps that set themselves up (Help › Set up your apps): OBS recording Desktop Audio gets the feed (everything but your
# mic), and a call app that picked the microphone by name hears Sluice: Mic
pw-record -P '{ application.name = "OBS" application.process.binary = "obs" stream.capture.sink = true }' \
    --target sluice_desktop "$XDG_RUNTIME_DIR/obs.wav" >/dev/null 2>&1 &
obs=$!
pw-record -P '{ application.name = "zoom" application.process.binary = "zoom" }' --target fake_mic \
    "$XDG_RUNTIME_DIR/zoom.wav" >/dev/null 2>&1 &
zoom=$!
routed=false
for _ in $(seq 1 30); do
    meta="$(pw-metadata -n default 2>/dev/null || true)"
    if grep -q "target.object.*sluice_obs_desktop" <<<"$meta" && grep -q "target.object.*sluice_solo_mic_mic" <<<"$meta"; then
        routed=true
        break
    fi
    sleep 0.2
done
# (0.16.0-beta.11) and they stay there: the game above closed just after it was moved, and PipeWire gives its number to one of
# these two. Two seconds after the move Sluice looked at that number again, took it for the game, and pointed OBS's
# recording at the Game channel. (On a slow machine that came before the check above, which then failed now and then.)
if "$routed"; then
    sleep 2.5
    meta="$(pw-metadata -n default 2>/dev/null || true)"
    grep -q "target.object.*sluice_ch_game" <<<"$meta" &&
        fail "a recording that got a closed game's number was sent to the game's channel: $(grep target.object <<<"$meta")"
fi
kill "$obs" "$zoom" 2>/dev/null || true
"$routed" || fail "OBS's Desktop Audio was not given the feed, or the call app was not given Sluice: Mic: $(grep target.object <<<"$meta")"

doing "your microphone muted on the stream is muted in OBS, and not in a voice chat"
# (0.16.0-beta.8) OBS and a call app both pick Sluice: Mic. It stays at full level for the call, so OBS is given its own copy,
# which follows the microphone's Stream. A tone goes into the pretend microphone, and what each of the two hears is measured.
# (the tone is linked by hand: an app cannot be told to play into a microphone)
long_tone="$XDG_RUNTIME_DIR/long.wav"
python3 -c "import wave,sys; r=wave.open(sys.argv[1]); d=r.readframes(r.getnframes()); w=wave.open(sys.argv[2],'wb'); w.setparams(r.getparams()); w.writeframes(d*8)" \
    "$XDG_RUNTIME_DIR/tone.wav" "$long_tone"
pw-cat --playback -P '{ node.name = "mic_tone" node.autoconnect = false application.name = "mic_tone" node.link-group = "mic_tone" }' "$long_tone" >/dev/null 2>&1 &
player=$!
for _ in $(seq 1 30); do
    if pw-link mic_tone:output_FL fake_mic:input_FL 2>/dev/null && pw-link mic_tone:output_FR fake_mic:input_FR 2>/dev/null; then break; fi
    sleep 0.2
done
pw-link -l 2>/dev/null | grep -A1 'mic_tone:output_FL' | grep -q fake_mic || fail "the tone could not be linked into the pretend microphone"
# hears APP: the loudest thing APP hears of Sluice: Mic in a second and a half (after it has had half a second to be moved)
hears() {
    local file="$XDG_RUNTIME_DIR/hears-$1.wav"
    timeout 3 pw-record -P "{ application.name = \"$1\" application.process.binary = \"$1\" }" --target sluice_solo_mic_mic \
        --rate 48000 --channels 2 --format s16 "$file" >/dev/null 2>&1 || true
    python3 - "$file" <<'PY'
import struct, sys, wave
w = wave.open(sys.argv[1])
data = w.readframes(w.getnframes())
v = struct.unpack("<%dh" % (len(data) // 2), data)[-96000:]  # (the last second)
print(max((abs(x) for x in v), default=0))
PY
}
ctl mute mic --mix stream off >/dev/null || fail "sluice ctl could not unmute the microphone's Stream"
obs_on="$(hears obs)"
grep -q "obs's recording (obs-mic): sluice_solo_mic_mic -> sluice_obs_mic" "$XDG_RUNTIME_DIR/window.log" ||
    fail "OBS was not given its own copy of the microphone: $(grep 'recording (' "$XDG_RUNTIME_DIR/window.log" | tail -n 3)"
ctl mute mic --mix stream on >/dev/null || fail "sluice ctl could not mute the microphone's Stream"
obs_off="$(hears obs)"
call_off="$(hears zoom)"
echo "      heard: OBS $obs_on, and with the microphone's Stream muted $obs_off; the call app then $call_off" >&2
[ "$obs_on" -gt 300 ] || fail "OBS did not hear the microphone at all ($obs_on)"
[ "$obs_off" -le 2 ] || fail "OBS still hears the microphone with its Stream muted ($obs_off)"
[ "$call_off" -gt 300 ] || fail "a voice chat no longer hears the microphone when only its Stream is muted ($call_off)"
ctl mute mic --mix stream off >/dev/null || true
# (0.16.0-beta.10) and the other way round: muted in voice chats only
ctl chat-mute on >/dev/null || fail "sluice ctl could not mute the microphone in voice chats"
call_muted="$(hears zoom)"
obs_still="$(hears obs)"
ctl chat-mute off >/dev/null || fail "sluice ctl could not unmute the microphone in voice chats"
echo "      heard: muted in voice chats, the call app $call_muted and OBS $obs_still" >&2
[ "$call_muted" -le 2 ] || fail "a voice chat still hears the microphone when it is muted there ($call_muted)"
[ "$obs_still" -gt 300 ] || fail "OBS no longer hears the microphone when only voice chats are muted ($obs_still)"
kill "$player" 2>/dev/null || true

doing "OBS with Sluice: Mic chosen by name is left with one microphone"
# (0.16.0-beta.15: OBS says then that it is not to be moved; asked to move all the same, WirePlumber 0.5 gave it a second one)
asked_before="$(grep -c "recording (obs-mic)" "$XDG_RUNTIME_DIR/window.log" || true)"
pw-record -P '{ application.name = "OBS" application.process.binary = "obs" node.name = "pinned-obs" node.dont-reconnect = true }' \
    --target sluice_solo_mic_mic "$XDG_RUNTIME_DIR/pinned.wav" >/dev/null 2>&1 &
pinned=$!
sleep 4
from="$(pw-link -l 2>/dev/null | sed -n '/^pinned-obs:input_FL/,/^[^ ]/p' | grep -c '|<-' || true)"
kill "$pinned" 2>/dev/null || true
[ "$from" = 1 ] || fail "OBS's recording has $from links, not one"
[ "$(grep -c "recording (obs-mic)" "$XDG_RUNTIME_DIR/window.log" || true)" = "$asked_before" ] || fail "a recording that is not to be moved was asked to move"
doing "OBS recording a channel twice is said"
# (0.15.0-beta.21) OBS recording Sluice: Stream (Sluice: Broadcast before 0.16.0-beta.1) and the Music channel's own device has Music in it twice
pw-record -P '{ application.name = "OBS" application.process.binary = "obs" }' --target sluice_stream_mic \
    "$XDG_RUNTIME_DIR/obs1.wav" >/dev/null 2>&1 &
obs=$!
pw-record -P '{ application.name = "OBS" application.process.binary = "obs" }' --target sluice_solo_music_mic \
    "$XDG_RUNTIME_DIR/obs2.wav" >/dev/null 2>&1 &
zoom=$!
said=false
for _ in $(seq 1 30); do
    if grep -q "records Sluice: Stream and also Sluice: Music for OBS" "$XDG_RUNTIME_DIR/window.log"; then
        said=true
        break
    fi
    sleep 0.2
done
kill "$obs" "$zoom" 2>/dev/null || true
"$said" || fail "OBS recording Stream and the Music channel's device was not said: $(grep -i 'records' "$XDG_RUNTIME_DIR/window.log" | tail -n 3)"

# (0.16.0-beta.12) your default output was read once, as Sluice started: headphones chosen in the desktop's sound menu were not
# used, unplugged ones were still played to, and Sluice was not the default any more
doing "another output is chosen, unplugged and plugged in again"
plays_to() { # plays_to NODE: within five seconds, your mix goes to it, and Sluice: Desktop is the default
    for _ in $(seq 1 25); do
        if pw-link -l 2>/dev/null | grep -A1 '^sluice:out_monitor_L' | grep -q "$1" && defaults | grep -q '"name":"sluice_desktop"'; then return 0; fi
        sleep 0.2
    done
    return 1
}
headset="$(pactl load-module module-null-sink sink_name=fake_headset sink_properties=device.description=Headset)"
sleep 1
plays_to fake_headphones || fail "an output nobody chose was taken as it was plugged in"
pactl set-default-sink fake_headset
plays_to fake_headset || fail "the output chosen in the desktop is not used"
pactl unload-module "$headset"
plays_to fake_headphones || fail "with the chosen output unplugged, the other one is not used"
headset="$(pactl load-module module-null-sink sink_name=fake_headset sink_properties=device.description=Headset)"
plays_to fake_headset || fail "the chosen output, plugged in again, is not used"
pactl set-default-sink fake_headphones
plays_to fake_headphones || fail "the first output, chosen again, is not used"
pactl unload-module "$headset"

doing "an output chosen while programs connect is followed"
# (0.16.0-beta.15) PipeWire tells the programs that listen nothing of a change made while another program is just
# connecting: Sluice went on playing into the old output, and apps played past it. Three programs connect over and over
# here, so most changes are lost, as when a game starts.
headset="$(pactl load-module module-null-sink sink_name=fake_headset sink_properties=device.description=Headset)"
sleep 1
busy=()
for _ in 1 2 3; do
    (while :; do timeout 5 pw-metadata -n default 0 >/dev/null 2>&1 || true; done) &
    busy+=($!)
done
followed=""
for output in fake_headset fake_headphones; do
    pactl set-default-sink "$output"
    plays_to "$output" || followed="$output"
done
kill "${busy[@]}" 2>/dev/null || true
[ -z "$followed" ] || fail "$followed, chosen while programs connect, is not used"
pactl unload-module "$headset"

doing "what is not an app is left alone"
# (0.16.0-beta.12) Play back 5 s's own player (it was moved to Desktop, so your stream heard the recording), and Wine trying the
# sound devices (moved 146 times as one game started)
pw-play -P '{ node.name = sluice_playback }' --target fake_headphones "$XDG_RUNTIME_DIR/tone.wav" >/dev/null 2>&1 &
obs=$!
pw-play -P '{ application.name = "winepulse device refresh" node.name = "winepulse" }' --target fake_headphones "$XDG_RUNTIME_DIR/tone.wav" >/dev/null 2>&1 &
zoom=$!
sleep 2
for node in sluice_playback winepulse; do
    pw-link -l 2>/dev/null | grep -A1 "^$node:output_FL" | grep -q fake_headphones || fail "$node does not play where it was told to: $(pw-link -l | grep -A1 "^$node:output_FL" | tail -n 1)"
done
kill "$obs" "$zoom" 2>/dev/null || true

doing "WirePlumber restarts"
# WirePlumber restarts (an update, a crash): Sluice takes the default output back
# (0.15.0-beta.21: the old WirePlumber is waited for before the new one starts, and the window must have seen the restart
# before the defaults are checked. The test read the old WirePlumber's defaults before it had gone, passed at once, and
# told the window to quit before the new one was up; or the two ran together for a moment.)
wp_pid="$(sed -n 3p "$XDG_RUNTIME_DIR/pids")"
kill "$wp_pid"
for _ in $(seq 1 50); do still_running "$wp_pid" || break; sleep 0.1; done
still_running "$wp_pid" && fail "the old WirePlumber did not stop"
wireplumber >"$XDG_RUNTIME_DIR/wireplumber2.log" 2>&1 &
echo $! >>"$XDG_RUNTIME_DIR/pids"
seen=false
for _ in $(seq 1 75); do
    if grep -q "WirePlumber restarted" "$XDG_RUNTIME_DIR/window.log"; then
        seen=true
        break
    fi
    sleep 0.2
done
"$seen" || fail "the window did not notice WirePlumber restarting (within 15 seconds)"
back=false
for _ in $(seq 1 40); do
    sleep 0.25
    if defaults | grep -q '"name":"sluice_desktop"'; then
        back=true
        break
    fi
done
"$back" || fail "Sluice did not take the default output back after WirePlumber restarted"
doing "the bug report has every section"
# (0.15.0-beta.23) the report the window makes, as Help › Report a problem does (SLUICE_TEST_REPORT, eight seconds after
# it started): what used to be missing, and "none" said out loud ("reduce motion": called that from 0.16.0-beta.1)
report="$XDG_RUNTIME_DIR/report.txt"
[ -s "$report" ] || fail "the window did not write its bug report"
# (a copy for a person to read, when asked: SLUICE_KEEP_REPORT=file)
if [ -n "${SLUICE_KEEP_REPORT:-}" ]; then cp "$report" "$SLUICE_KEEP_REPORT"; fi
for part in "== Warnings" "== Window and graphics" "Qt Quick draws with" "graphics cards:" \
    "memory " "MB its own" "reduce motion " "plugins taken off:" "  devices: " "  apps: " "  effects: " \
    "PipeWire 1." "== Log" "graphics card drawing:" "== Last session" "computer: " "installed: " "set for drawing: " \
    "== Your sound devices" "== App moves" "running for " "the most "; do
    grep -qF -- "$part" "$report" || fail "the bug report has no \"$part\""
done
grep -q "device ready:" "$XDG_STATE_HOME/sluice/sluice.log" && fail "the log still has a line for each device made"
grep -qE "sluice: [0-9]+ devices ready" "$XDG_STATE_HOME/sluice/sluice.log" || fail "the log does not say the devices are ready"
doing "the window quits and gives everything back"
kill -TERM "$pid" 2>/dev/null || true
for _ in $(seq 1 150); do still_running "$pid" || break; sleep 0.2; done
still_running "$pid" && fail "the window did not quit within 30 seconds of being asked"
wait "$pid" || fail "the window did not quit cleanly"
# (0.16.0-beta.11: up to ten seconds. Sluice gives the choice back before it ends; it is WirePlumber that then says which
# device is the default, a moment later on a busy machine, and this looked in that moment.)
for _ in $(seq 1 50); do
    defaults | grep -q sluice_ || break
    sleep 0.2
done
defaults | grep -q sluice_ && fail "Sluice's devices are still the defaults after it quit"
after_sink="$(defaults | sed -n 's/.*default.configured.audio.sink.*"name":"\([^"]*\)".*/\1/p')"
# (0.16.0-beta.12: the output chosen last while Sluice ran, above. It was the one from before Sluice started.)
[ "$after_sink" = fake_headphones ] || fail "the output chosen last was not given back (now $after_sink)"
pactl list short sinks | grep -q sluice_ && fail "Sluice's devices are still there after it quit"
pw-metadata -n settings 0 clock.force-quantum 2>/dev/null | grep -q "'512'" && fail "the buffer was not given back"
grep -q "WirePlumber restarted" "$XDG_RUNTIME_DIR/window.log" || fail "the window did not notice WirePlumber restarting"
# (0.16.0-beta.12) two started in the same moment both found no other one, and both ran, with every device there twice
doing "two started at once: one runs"
QT_QPA_PLATFORM=offscreen "$window" >"$XDG_RUNTIME_DIR/one.log" 2>&1 &
obs=$!
QT_QPA_PLATFORM=offscreen "$window" >"$XDG_RUNTIME_DIR/two.log" 2>&1 &
zoom=$!
for _ in $(seq 1 75); do
    if pactl list short sinks 2>/dev/null | grep -q sluice_desktop && ! { still_running "$obs" && still_running "$zoom"; }; then break; fi
    sleep 0.2
done
running=0
for p in "$obs" "$zoom"; do if still_running "$p"; then running=$((running + 1)); fi; done
[ "$running" = 1 ] || fail "started twice at once, $running Sluices run"
[ "$(pactl list short sinks | grep -c sluice_desktop)" = 1 ] || fail "started twice at once, Sluice's devices are not there once"
kill "$obs" "$zoom" 2>/dev/null || true
for _ in $(seq 1 100); do still_running "$obs" || still_running "$zoom" || break; sleep 0.1; done
grep "^sluice:" "$XDG_RUNTIME_DIR/window.log" | grep -v levels || true
echo "The Rust window works with a real PipeWire: devices, defaults, buffer, links, app moving, OBS and call apps set up,"
echo "and giving back."
