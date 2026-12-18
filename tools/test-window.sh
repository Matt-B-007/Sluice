#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# 0.15.0-beta.16: Sluice's Rust window, drawn in every part (0.16.0-beta.1: the mixer, System, Advanced, the menus and
# dialogs, first run, a compact window and the strip), on the demo mixer with no sound. Fails on any QML error or warning (a type that did not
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
# (0.16.0-beta.2: and the smallest window, 300 × 480, and short ones, where the window says "Sluice layout Error:" if the mic
# card's buttons overlap its dials or first run does not fit; a bug hunt found both)
# (0.16.0-beta.1: one look, so each part once; the parts are the new window's: the mixer, a selected card, System, Voice ›
# Advanced and Solo, the ⋯ menu, Add a channel, the new-app question, first run's four steps, and the window compact and
# as a strip)
for view in "" selected muted system advanced solo menu add newapp notice tuned inputs apps rename onair firstrun firstrun2 \
    firstrun3 firstrun4 uninstall setup measure appsetup shortcuts whatsnew report "@1000x640" "@600x760" "system@1000x640" \
    "advanced@1000x640" "system@600x760" \
    "@300x480" "system@300x480" "firstrun@300x480" "firstrun2@300x480" "add@300x480" "@1100x600" "system@1100x600" \
    "@760x480" "advanced@760x480"; do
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
# 0.15.0-beta.20: drag a circle with real mouse events, in a window small enough that the cards' page scrolls. Beta.16 to 19
# made every card again on each change, so a dragged dial was destroyed after its first step and stopped moving.
# (0.16.0-beta.1: one circle for both levels; dragging its middle moves your level, the mic's here)
log="$out/drag.log"
if ! env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS SLUICE_SNAPSHOT_VIEW="@1000x640" SLUICE_TEST_DRAG=dial-mic \
    timeout -s KILL 30 "$window" --demo >"$log" 2>&1 </dev/null; then
    echo "FAILED: dragging a circle: $(grep "sluice-test" "$log" || tail -n 3 "$log")"
    failed=1
fi
if [ "$failed" = 0 ]; then
    echo "The Rust window drew all $count parts without a QML error, and a dragged circle follows the drag${SLUICE_QT_LIBS:+ (with the Qt in $SLUICE_QT_LIBS)}."
fi
exit "$failed"
