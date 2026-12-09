#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Prints where `cargo build` puts one of Sluice's programs: the window (sluice-window, the default) or the command line
# (cli: sluice-cli), debug build unless "release" is given. Cargo's build folder is the crate's target/ unless
# CARGO_TARGET_DIR (or a Cargo setting) moves it, so Cargo is asked.
#   bash tools/window-path.sh [debug|release] [window|cli]
set -euo pipefail
profile="${1:-debug}"
case "${2:-window}" in
    cli) crate=sluice_cli; program=sluice-cli ;;
    *) crate=sluice_app; program=sluice-window ;;
esac
cd "$(dirname "$0")/../rust/$crate"
target=""
if command -v cargo >/dev/null 2>&1; then
    target="$(cargo metadata --no-deps --format-version 1 2>/dev/null | grep -o '"target_directory":"[^"]*"' | head -n 1 \
        | sed 's/^"target_directory":"//; s/"$//' || true)"
fi
printf '%s/%s/%s\n' "${target:-$PWD/target}" "$profile" "$program"
