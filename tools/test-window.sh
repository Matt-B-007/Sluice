#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# 0.15.0-beta.16: Sluice's Rust window, drawn in every look and every part (the main window, Effects, Settings, On Air,
# the channel dialogs, the tour), on the demo mixer with no sound. Fails on any QML error or warning (a type that did not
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
trap 'rm -rf "$out"' EXIT
export QT_QPA_PLATFORM=offscreen XDG_RUNTIME_DIR="$out" HOME="$out"
if [ -n "${SLUICE_QT_LIBS:-}" ]; then
    export LD_LIBRARY_PATH="$SLUICE_QT_LIBS" QT_PLUGIN_PATH="$SLUICE_QT_LIBS/../plugins" QML_IMPORT_PATH="$SLUICE_QT_LIBS/../qml"
    export QML2_IMPORT_PATH="$QML_IMPORT_PATH" LC_ALL=C.UTF-8
fi
failed=0
count=0
for pair in "console 0" "clean 0" "clean 1"; do
    read -r look glass <<<"$pair"
    for view in "" effects settings settings-sound settings-desktop settings-widgets settings-updates settings-yours help onair inputs apps tour add uninstall setup measure appsetup readouts notice menu "@1000x640" "inputs@1000x640" "effects@1000x640"; do
        name="${look}-${glass}-${view:-main}"
        log="$out/$name.log"
        code=0
        SLUICE_SNAPSHOT="$out/$name.png" SLUICE_SNAPSHOT_VIEW="$view" timeout -s KILL 30 "$window" --demo --look "$look" --glass "$glass" \
            >"$log" 2>&1 || code=$?
        # (the offscreen platform has no tray; the Kirigami line is for copies before beta.19, which had a KDE Settings page)
        problems="$(grep -E "TypeError|ReferenceError|Binding loop|Unable to assign|is not a type|unavailable|failed to load|Cannot assign|could not be made|Error:|is not installed|Could not (find|load) the Qt platform plugin" "$log" \
            | grep -v "org.kde.kirigami" || true)"
        if [ -n "$problems" ]; then
            echo "FAILED: $name"
            printf '%s\n' "$problems" | head -n 5
            failed=1
        elif [ ! -s "$out/$name.png" ]; then
            # say why: how the window ended (137: still running after 30 s) and the last of what it printed
            echo "FAILED: $name: no picture (the window ended with code $code)"
            tail -n 5 "$log" | sed 's/^/    /'
            failed=1
        fi
        count=$((count + 1))
    done
done
# 0.15.0-beta.20: drag a dial with real mouse events, in a window small enough that the cards' page scrolls. Beta.16 to 19
# made every card again on each change, so a dragged dial was destroyed after its first step and stopped moving.
for look in console clean; do
    log="$out/drag-$look.log"
    if ! SLUICE_SNAPSHOT_VIEW="@1000x640" SLUICE_TEST_DRAG=dial-mic-stream timeout -s KILL 30 "$window" --demo --look "$look" >"$log" 2>&1; then
        echo "FAILED: dragging a dial ($look): $(grep "sluice-test" "$log" || tail -n 3 "$log")"
        failed=1
    fi
done
if [ "$failed" = 0 ]; then
    echo "The Rust window drew all $count parts and looks without a QML error, and a dragged dial follows the drag${SLUICE_QT_LIBS:+ (with the Qt in $SLUICE_QT_LIBS)}."
fi
exit "$failed"
