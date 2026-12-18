#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# 0.15.0: start a private PipeWire, WirePlumber and pipewire-pulse for the tests against a real PipeWire (CI, a test machine),
# with a pretend pair of headphones and a pretend microphone. Prints the environment to use, for example:
#   eval "$(bash tools/start-test-pipewire.sh)" && bash tools/test-cli-pipewire.sh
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
# (0.16.0-beta.2) pipewire-pulse's own folder is made here, before any daemon starts: pipewire-pulse looks for it, finds it
# missing, makes it, and takes "File exists" as fatal when something else made it in between (Arch on GitHub: "mkdir()
# .../pulse failed: File exists", then "failed to create context"). Found there, it is not made again.
mkdir -m 700 "$runtime/pulse"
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
start_pulse() {
    pipewire-pulse >>"$runtime/pipewire-pulse.log" 2>&1 &
    pulse_pid=$!
    echo "$pulse_pid" >>"$runtime/pids"
}
start_pulse
pulse_starts=1
# pipewire-pulse can take a while to take connections on a busy CI machine (a fixed wait once gave "pa_context_connect()
# failed: Connection refused"): each step is tried again for up to 30 seconds, and its log is shown if it never works
retry() {
    local tries=0
    until "$@" >/dev/null 2>&1; do
        tries=$((tries + 1))
        # (and pipewire-pulse started again, up to three times, if it quit: see the folder made above)
        if ! kill -0 "$pulse_pid" 2>/dev/null && [ "$pulse_starts" -lt 3 ]; then
            echo "start-test-pipewire: pipewire-pulse quit; starting it again" >&2
            start_pulse
            pulse_starts=$((pulse_starts + 1))
        fi
        if [ "$tries" -ge 150 ]; then
            echo "start-test-pipewire: this kept failing for 30 seconds: $*" >&2
            for log in pipewire wireplumber pipewire-pulse; do
                echo "--- $log.log" >&2
                tail -n 20 "$runtime/$log.log" >&2 || true
            done
            return 1
        fi
        sleep 0.2
    done
}
retry pactl info
retry pactl load-module module-null-sink sink_name=fake_headphones sink_properties=device.description=Headphones
retry pactl load-module module-null-sink sink_name=fake_mic media.class=Audio/Source/Virtual \
    sink_properties=device.description=Microphone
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
