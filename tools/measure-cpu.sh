#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# 0.15.0-beta.22: how much processor time the Rust window uses, against a real, private PipeWire and WirePlumber (never a
# desktop's sound), with its window open and with it hidden (in the tray). It draws without a screen (offscreen), so the
# numbers are for comparing one version with another on the same computer, not what a desktop with a graphics card shows.
#   bash tools/measure-cpu.sh [path/to/sluice-window] [seconds]
set -euo pipefail
cd "$(dirname "$0")/.."
window="${1:-$(bash tools/window-path.sh)}"
seconds="${2:-20}"
if [ ! -x "$window" ]; then
    echo "FAILED: there is no window program at $window"
    exit 1
fi
started="$(bash tools/start-test-pipewire.sh)"
eval "$started"
export XDG_CONFIG_HOME="$XDG_RUNTIME_DIR/config" XDG_STATE_HOME="$XDG_RUNTIME_DIR/state"
trap 'kill ${pid:-} ${player:-} 2>/dev/null || true; xargs kill <"$XDG_RUNTIME_DIR/pids" 2>/dev/null || true; rm -rf "$XDG_RUNTIME_DIR"' EXIT
mkdir -p "$XDG_CONFIG_HOME/sluice"
python3 - "$XDG_CONFIG_HOME/sluice/config.json" <<'PY'
import json, sys
demo = json.load(open("rust/sluice_app/src/demo.json"))
for c in demo["channels"]:
    if c["id"] == "mic":
        c["devices"] = [""]
    if c["id"] == "music":
        c["apps"] = ["pw-play"]
demo["buffer_frames"] = 512
demo["first_run_done"] = True
json.dump(demo, open(sys.argv[1], "w"))
PY
ticks() { awk '{ print $14 + $15 }' "/proc/$1/stat"; }
hz="$(getconf CLK_TCK)"
# sound playing on the Music channel the whole time, so the meters move
noise="$XDG_RUNTIME_DIR/noise.wav"
python3 - "$noise" <<'PY'
import math, struct, sys, wave
w = wave.open(sys.argv[1], "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000)
w.writeframes(b"".join(struct.pack("<hh", int(8000 * math.sin(i / 20)), int(8000 * math.sin(i / 23))) for i in range(48000 * 120)))
w.close()
PY
measure() {
    local what="$1"; shift
    SLUICE_QUIT_AFTER=$((seconds + 30)) QT_QPA_PLATFORM=offscreen "$window" "$@" >"$XDG_RUNTIME_DIR/window.log" 2>&1 &
    pid=$!
    timeout 60 pw-play "$noise" >/dev/null 2>&1 &
    player=$!
    sleep 8   # (started, devices made, the app moved)
    local a b
    a="$(ticks "$pid")"
    sleep "$seconds"
    b="$(ticks "$pid")"
    kill "$player" 2>/dev/null || true
    timeout 15 "$window" ctl quit >/dev/null 2>&1 || kill "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
    awk -v d="$((b - a))" -v hz="$hz" -v s="$seconds" -v w="$what" 'BEGIN { printf "%-16s %5.1f%% of one processor\n", w, 100 * d / hz / s }'
}
measure "window open"
measure "hidden (tray)" --minimized
