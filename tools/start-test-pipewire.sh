#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# 0.15.0: start a private PipeWire, WirePlumber and pipewire-pulse for tests/test_real_pipewire.py (CI, a test machine),
# with a pretend pair of headphones and a pretend microphone. Prints the environment to use, for example:
#   eval "$(bash tools/start-test-pipewire.sh)" && SLUICE_REAL_PIPEWIRE=1 python -m pytest -q tests/test_real_pipewire.py
# It never touches a running desktop's sound: everything lives in its own runtime folder. To stop it again:
#   xargs kill <"$XDG_RUNTIME_DIR/pids"
set -euo pipefail

runtime="$(mktemp -d "${TMPDIR:-/tmp}/sluice-pw-XXXXXX")"
chmod 700 "$runtime"
export XDG_RUNTIME_DIR="$runtime"
# The daemons get folders of their own too: WirePlumber keeps the default devices it was last given in its state folder, and
# one shared with the desktop (or with the last test run) would hand this one "Sluice: Desktop" as the default before Sluice
# has even started, which made the tests flaky.
export XDG_STATE_HOME="$runtime/state" XDG_CONFIG_HOME="$runtime/config" XDG_DATA_HOME="$runtime/data"
mkdir -p "$XDG_STATE_HOME" "$XDG_CONFIG_HOME" "$XDG_DATA_HOME"
unset PIPEWIRE_REMOTE PULSE_SERVER
dbus-daemon --session --address="unix:path=$runtime/bus" --fork --print-pid >"$runtime/pids"
export DBUS_SESSION_BUS_ADDRESS="unix:path=$runtime/bus"
pipewire >"$runtime/pipewire.log" 2>&1 &
echo $! >>"$runtime/pids"
for _ in $(seq 1 100); do
    pw-cli info 0 >/dev/null 2>&1 && break
    sleep 0.1
done
wireplumber >"$runtime/wireplumber.log" 2>&1 &
echo $! >>"$runtime/pids"
pipewire-pulse >"$runtime/pipewire-pulse.log" 2>&1 &
echo $! >>"$runtime/pids"
for _ in $(seq 1 50); do
    pactl info >/dev/null 2>&1 && break
    sleep 0.2
done
pactl load-module module-null-sink sink_name=fake_headphones sink_properties=device.description=Headphones >/dev/null
pactl load-module module-null-sink sink_name=fake_mic media.class=Audio/Source/Virtual \
    sink_properties=device.description=Microphone >/dev/null
# ready once WirePlumber has picked those two as the defaults (it owns the "default" metadata the tests read)
for _ in $(seq 1 100); do
    found="$(pw-metadata -n default 0 2>/dev/null || true)"
    case "$found" in
        *default.audio.sink*default.audio.source* | *default.audio.source*default.audio.sink*) break ;;
    esac
    sleep 0.1
done
printf 'export XDG_RUNTIME_DIR=%q\n' "$runtime"
printf 'export DBUS_SESSION_BUS_ADDRESS=%q\n' "$DBUS_SESSION_BUS_ADDRESS"
