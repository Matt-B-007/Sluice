#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# 0.15.0-beta.16: Sluice's Rust window, drawn in every part (the mixer, its panels, Settings, Fine-tune, the search, the
# menus and dialogs, first run, and each size of window), on the demo mixer with no sound. Fails on any QML error or warning (a type that did not
# load, a binding loop, a property that could not be set, a script error) and on a picture that did not come out.
#   bash tools/test-window.sh [path/to/sluice-window]
# With SLUICE_QT_LIBS (a folder of another Qt 6's libraries; its plugins and qml beside it), the same against that Qt.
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
export QT_QPA_PLATFORM=offscreen XDG_RUNTIME_DIR="$out" HOME="$out"
if [ -n "${SLUICE_QT_LIBS:-}" ]; then
    export LD_LIBRARY_PATH="$SLUICE_QT_LIBS" QT_PLUGIN_PATH="$SLUICE_QT_LIBS/../plugins" QML_IMPORT_PATH="$SLUICE_QT_LIBS/../qml"
    export QML2_IMPORT_PATH="$QML_IMPORT_PATH" LC_ALL=C.UTF-8
fi
failed=0
count=0
# (0.16.0-beta.2: and the smallest window and short ones, where the window says "Sluice layout Error:" if first run does not
# fit; a bug hunt found that)
# (0.16.0-beta.10: the new window's parts: the side panels, Fine-tune, the search, Settings' six sections, more channels
# than fit, the largest text, and the window over the mixer, as rows and at its smallest)
# (0.16.0-beta.13: what the demo never comes to by itself: an update waiting, no sound, no microphone, OBS away. The window also
# says when buttons lie over each other or outside their row, in every one of these: layoutProblems() in Main.qml)
for view in "" muted channel output many large tune effects solo search menu getready getready-fix getready-more ready livebar livebar-muted livebar-fix add newapp notice tuned inputs apps rename onair \
    firstrun firstrun2 firstrun3 firstrun4 uninstall setup measure appsetup shortcuts whatsnew report \
    update-available update-downloading update-ready update-error stopped nomic longnames obs-not-running obs-wrong-password obs-disabled \
    music removed bigtext "music@2560x1440" "bigtext@2560x1440" "music@1920x1080" "music@1600x900" "@3440x1440" "removed@380x680" "music@380x680" \
    fix fixes settings-fix firstrun-fix viewers "fix@380x680" "fixes@380x680" "fixes@300x440" "newapp@760x480" "viewers@380x680" \
    obsmic obsrestart unheard "obsmic@380x680" "obsrestart@380x680" "unheard@760x480" \
    "update-available@1000x640" "update-available@380x680" "stopped@760x480" "stopped@380x680" "nomic@380x680" "newapp@380x680" "tune@1000x640" \
    settings1 settings2 settings3 settings4 settings5 settings6 "@1920x1080" "@1000x640" "@1100x600" "settings1@1000x640" \
    "@760x480" "mic@760x480" "tune@760x480" "search@760x480" "onair@760x480" "getready@760x480" "@380x680" "getready@380x680" "getready-fix@380x680" "channel@380x680" "tune@380x680" \
    "settings1@380x680" "@300x440" "settings3@300x440" "firstrun@300x440" "firstrun2@300x440" "add@300x440" "apps@300x440" "search@300x440" "getready-fix@300x440" "channel@300x440"; do
    name="${view:-main}"
    name="${name//@/-}"
    log="$out/$name.log"
    code=0
    # (0.16.0-beta.3) in a session of its own with no way to a desktop, and everything in it ended afterwards (see
    # tools/test-robot.sh)
    setsid env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS BROWSER=true SLUICE_SNAPSHOT="$out/$name.png" \
        SLUICE_SNAPSHOT_VIEW="$view" timeout -s KILL 30 "$window" --demo >"$log" 2>&1 </dev/null &
    pid=$!
    wait "$pid" || code=$?
    kill -KILL -- "-$pid" 2>/dev/null || true
    # (the offscreen platform has no tray; the Kirigami line is for copies before beta.19, which had a KDE Settings page)
    problems="$(grep -E "TypeError|ReferenceError|Binding loop|Unable to assign|is not a type|unavailable|failed to load|Cannot assign|could not be made|Error:|is not installed|Could not (find|load) the Qt platform plugin|Cannot override|Incorrect argument" "$log" \
        | grep -v "org.kde.kirigami" || true)"
    if [ -n "$problems" ]; then
        echo "FAILED: $name"
        printf '%s\n' "$problems" | head -n 5
        failed=1
    elif [ "$code" = 137 ]; then
        # (0.16.0-beta.3) a window that drew its picture but did not quit was let through, 30 seconds each, so a stall in
        # every part cost 20 minutes and looked like a slow check, not a failure
        echo "FAILED: $name: the window did not quit within 30 seconds of starting (it was stopped)"
        tail -n 5 "$log" | sed 's/^/    /'
        failed=1
    elif [ ! -s "$out/$name.png" ]; then
        # say why: how the window ended (137: still running after 30 s) and the last of what it printed
        echo "FAILED: $name: no picture (the window ended with code $code)"
        tail -n 5 "$log" | sed 's/^/    /'
        failed=1
    fi
    count=$((count + 1))
done
# 0.15.0-beta.20: drag a level with real mouse events, in a window small enough that the cards' page scrolls. Beta.16 to 19
# made every card again on each change, so a dragged dial was destroyed after its first step and stopped moving.
log="$out/drag.log"
if ! env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS SLUICE_SNAPSHOT_VIEW="@1000x640" SLUICE_TEST_DRAG=fader-mic-monitor \
    timeout -s KILL 30 "$window" --demo >"$log" 2>&1 </dev/null; then
    echo "FAILED: dragging a fader: $(grep "sluice-test" "$log" || tail -n 3 "$log")"
    failed=1
fi
if [ "$failed" = 0 ]; then
    echo "The Rust window drew all $count parts without a QML error, and a dragged fader follows the drag${SLUICE_QT_LIBS:+ (with the Qt in $SLUICE_QT_LIBS)}."
fi
exit "$failed"
