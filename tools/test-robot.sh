#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# 0.16.0-beta.2: the robot. On the demo mixer it presses every button the window shows, then every button that opened, drags
# every slider, scrolls, types into and resets every level, types into every text field and presses the shortcuts, as a
# person would (real mouse and key events, sent by the window itself when SLUICE_TEST_ROBOT=1; see app.cpp). Fails on any
# QML error while it does (tools/test-window.sh only draws each part), and on any of its checks: the typing box closes after
# Enter, Escape closes Fine-tune, the wheel leaves a slider not chosen alone, the narrow window reaches Settings and comes back,
# the search finds every setting.
# A bug hunt on 0.16.0-beta.1 found 33 bugs this way that drawing alone had not.
#   bash tools/test-robot.sh [path/to/sluice-window]
set -euo pipefail
cd "$(dirname "$0")/.."
window="${1:-$(bash tools/window-path.sh)}"
if [ ! -x "$window" ]; then
    echo "FAILED: there is no window program at $window (build it first: cd rust/sluice_app && cargo build)"
    exit 1
fi
out="$(mktemp -d)"
# (0.16.0-beta.3) the program, not a shell function or alias of that name, with a time limit and nothing to read, so the
# clean-up can never wait for an answer
trap 'timeout 60 rm -rf -- "${out:?}" </dev/null || true' EXIT
started_all=$SECONDS
export QT_QPA_PLATFORM=offscreen LC_ALL=C.UTF-8
if [ -n "${SLUICE_QT_LIBS:-}" ]; then
    export LD_LIBRARY_PATH="$SLUICE_QT_LIBS" QT_PLUGIN_PATH="$SLUICE_QT_LIBS/../plugins" QML_IMPORT_PATH="$SLUICE_QT_LIBS/../qml"
    export QML2_IMPORT_PATH="$QML_IMPORT_PATH"
fi
# (0.16.0-beta.2, after it ran out of time on GitHub: the screens run side by side, as many as there are processor cores
# up to 4, each with its own limit, and each says how long it took, so a slow or stuck one is named)
lanes="$(nproc 2>/dev/null || echo 2)"
[ "$lanes" -gt 4 ] && lanes=4
[ "$lanes" -lt 1 ] && lanes=1
# shellcheck disable=SC2329  # (one_screen is run by xargs, through bash -c below, so shellcheck cannot see it called)
one_screen() {
    local run="$1" view todo name home log code=0 started
    view="${run%%:*}"
    todo="${run#*:}"
    name="${view:-main}"
    name="${name//@/-}"
    home="$out/home-$name"
    mkdir -p "$home/run"
    chmod 700 "$home/run"
    log="$out/$name.log"
    started=$SECONDS
    # (0.16.0-beta.3) with no way to a desktop (no display, no session bus), so what the robot presses (Logs, Settings, the
    # project's page) opens nothing on a computer that has one; in a session of its own, and everything in it ended
    # afterwards, so nothing a window started can outlive its screen and keep the check from finishing
    setsid env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS BROWSER=true HOME="$home" XDG_RUNTIME_DIR="$home/run" \
        SLUICE_TEST_ROBOT=1 SLUICE_SNAPSHOT_VIEW="$view" SLUICE_ROBOT_DO="$todo" \
        timeout -s KILL 300 "$window" --demo >"$log" 2>&1 </dev/null &
    local pid=$!
    wait "$pid" || code=$?
    kill -KILL -- "-$pid" 2>/dev/null || true
    echo "$code $((SECONDS - started))" >"$out/$name.result"
}
export -f one_screen
export out window
# (each: the view, then what the robot does there (SLUICE_ROBOT_DO): the faders on the mixer at each size and in the side
# panel, the sliders in Fine-tune, buttons and typing everywhere; 0.16.0-beta.10: the new window's parts)
all="buttons,typing,faders,keys"
light="buttons,typing"
runs=(":$all" "tune:buttons,typing,sliders" "effects:$light" "channel:$light,faders" "output:$light,faders"
    "@760x480:$all" "@380x680:$all" "many:faders"
    "settings1:$light" "settings2:$light" "settings3:$light" "settings4:$light" "settings5:$light" "settings6:$light"
    "search:$light" "menu:$light" "add:$light" "apps:$light" "inputs:$light" "rename:$light" "newapp:$light" "onair:$light,sliders"
    "getready-fix:$light" "getready-more:$light" "livebar-muted:$light" "livebar-fix:$light"
    "firstrun:$light" "firstrun2:$light" "firstrun3:$light" "firstrun4:$light" "whatsnew:$light" "appsetup:$light" "uninstall:$light" "report:$light"
    "update-available:$light" "stopped:$light" "nomic:$light" "obs-wrong-password:$light")
# shellcheck disable=SC2016  # ($1 is the inner bash's, so the single quotes are meant)
printf '%s\n' "${runs[@]}" | xargs -P "$lanes" -I{} bash -c 'one_screen "$1"' _ {}
failed=0
presses=0
for run in "${runs[@]}"; do
    view="${run%%:*}"
    name="${view:-main}"
    name="${name//@/-}"
    log="$out/$name.log"
    read -r code took <"$out/$name.result" || { code=1; took="?"; }
    problems="$(grep -E "TypeError|ReferenceError|Binding loop|Unable to assign|is not a type|unavailable|failed to load|Cannot assign|could not be made|Error:|Cannot override|Incorrect argument|CHECK .* FAIL" "$log" || true)"
    if [ -n "$problems" ]; then
        echo "FAILED: $name"
        # the action before each problem, so it can be found again
        grep -nE "^ROBOT: (click|  click|type into|slide|fader)|TypeError|ReferenceError|Error:|CHECK .* FAIL" "$log" \
            | grep -B1 -E "TypeError|ReferenceError|Error:|FAIL" | head -n 12 | sed 's/^/    /'
        failed=1
    elif ! grep -q "^ROBOT: done" "$log"; then
        echo "FAILED: $name: the robot did not finish in 300 seconds (the window ended with code $code); its last actions:"
        tail -n 5 "$log" | sed 's/^/    /'
        failed=1
    fi
    n="$(grep -cE "^ROBOT: (  )?click" "$log" || true)"
    presses=$((presses + n))
    echo "  $name: $n presses, ${took}s"
done
if [ "$failed" = 0 ]; then
    echo "The robot pressed $presses buttons on ${#runs[@]} screens ($lanes at a time, $((SECONDS - started_all))s), slid, scrolled and typed, with no QML error and every check passing${SLUICE_QT_LIBS:+ (with the Qt in $SLUICE_QT_LIBS)}."
fi
exit "$failed"
