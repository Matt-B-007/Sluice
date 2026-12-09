#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# 0.15.0-beta.17: Sluice's command line against a real, private PipeWire and WirePlumber (never a desktop's sound):
# sluice --diagnose finds PipeWire, WirePlumber and pipewire-pulse running, sluice --cleanup takes away a Sluice device
# left behind and gives the default output back, and Measure my room records the microphone (as the window does).
#   bash tools/test-cli-pipewire.sh [path/to/sluice-cli]
set -euo pipefail
cd "$(dirname "$0")/.."
cli="${1:-$(bash tools/window-path.sh debug cli)}"
if [ ! -x "$cli" ]; then
    echo "FAILED: there is no command-line program at $cli (build it first: cd rust/sluice_cli && cargo build)"
    exit 1
fi
started="$(bash tools/start-test-pipewire.sh)"
eval "$started"
export XDG_CONFIG_HOME="$XDG_RUNTIME_DIR/config" XDG_STATE_HOME="$XDG_RUNTIME_DIR/state" HOME="$XDG_RUNTIME_DIR"
trap 'xargs kill <"$XDG_RUNTIME_DIR/pids" 2>/dev/null || true; rm -rf "$XDG_RUNTIME_DIR"' EXIT
failed=0
fail() { echo "FAILED: $*"; failed=1; }
# Every PipeWire tool gets a time limit, as in test-window-pipewire.sh: one that hangs fails the test instead of waiting
# for hours. (timeout runs the program itself, not these functions.)
pactl() { timeout 15 pactl "$@"; }
pw-cli() { timeout 15 pw-cli "$@"; }

report="$(timeout 60 "$cli" --diagnose || true)"
for line in "OK   PipeWire: running" "OK   WirePlumber: running" "OK   PipeWire for your apps (pipewire-pulse): running"; do
    grep -qF "$line" <<<"$report" || fail "--diagnose did not say: $line"$'\n'"$report"
done

# a Sluice device left behind (as a crash of the old Python window left them), made the default output
before="$(pactl get-default-sink)"
pactl load-module module-null-sink sink_name=sluice_leftover sink_properties=node.description=Leftover >/dev/null
# and one a PipeWire client made and left lingering (taken out with pw-cli destroy)
pw-cli create-node adapter '{ factory.name=support.null-audio-sink node.name=sluice_lingering media.class=Audio/Sink object.linger=true audio.position=[FL FR] }' >/dev/null
for _ in $(seq 1 50); do
    pactl list short sinks | grep -q sluice_leftover && pactl list short sinks | grep -q sluice_lingering && break
    sleep 0.1
done
pactl set-default-sink sluice_leftover
mkdir -p "$XDG_STATE_HOME/sluice"
printf '{"configured_sink": "%s"}\n' "$before" > "$XDG_STATE_HOME/sluice/pipewire-defaults.json"
out="$(timeout 60 "$cli" --cleanup)" || fail "--cleanup failed: $out"
grep -q "Removed 2 leftover Sluice device" <<<"$out" || fail "--cleanup did not say it removed both devices: $out"
for _ in $(seq 1 50); do pactl list short sinks | grep -q "sluice_" || break; sleep 0.1; done
if pactl list short sinks | grep -q "sluice_"; then fail "a leftover device is still there: $(pactl list short sinks)"; fi
now="$(pactl get-default-sink)"
[ "$now" = "$before" ] || fail "the default output is $now, not $before as before"
out="$(timeout 60 "$cli" --cleanup)" || fail "a second --cleanup failed: $out"
grep -q "No leftover Sluice devices" <<<"$out" || fail "a second --cleanup found something: $out"

# Measure my room, as the window records it: from the pretend microphone, first while a steady hiss plays into it
# (about -40 dB), then with nothing (silence)
python3 - "$XDG_RUNTIME_DIR/hiss.wav" <<'PY'
import random, struct, sys, wave
random.seed(5)
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000)
    frames = bytearray()
    for _ in range(48000 * 8):
        v = int(32767 * 0.01 * (random.random() * 2 - 1))
        frames += struct.pack("<hh", v, v)
    w.writeframes(bytes(frames))
PY
# (a microphone that hears what is played: a sink, and a source made from what that sink plays)
pactl load-module module-null-sink sink_name=test_feed sink_properties=device.description=Feed >/dev/null
pactl load-module module-remap-source master=test_feed.monitor source_name=test_mic \
    source_properties=device.description=TestMic >/dev/null
for _ in $(seq 1 50); do pactl list short sources | grep -q test_mic && break; sleep 0.1; done
pw-play --target test_feed "$XDG_RUNTIME_DIR/hiss.wav" &
player=$!
sleep 0.5
room="$(timeout 60 "$cli" --measure room test_mic)" || fail "--measure room failed: $room"
kill "$player" 2>/dev/null || true
wait "$player" 2>/dev/null || true
grep -q '"status":"ok"' <<<"$room" || fail "the hiss was not measured as an ordinary room: $room"
threshold="$(sed -n 's/.*"value":\(-[0-9.]*\).*/\1/p' <<<"$room")"
case "$threshold" in -[2-5][0-9]*) ;; *) fail "the gate threshold $threshold is not between -22 and -60 dB: $room" ;; esac
quiet="$(timeout 60 "$cli" --measure room test_mic)" || fail "--measure room (silence) failed: $quiet"
grep -q '"status":"silent"' <<<"$quiet" || fail "silence was not said plainly: $quiet"

if [ "$failed" = 0 ]; then
    echo "The command line works with a real PipeWire: the checks see it, the clean-up gives everything back, and"
    echo "Measure my room records the microphone and finds its noise."
fi
exit "$failed"
