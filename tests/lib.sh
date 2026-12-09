#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Helpers for Sluice's script tests (0.15.0-beta.17: the tests of the installer, the uninstaller, the menu entry, the
# command and the bridge, which were Python tests until the Python window went). tests/run.sh sources this.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export ROOT

fail() {  # fail WHY: this test fails, with the reason
    echo "$*" >&2
    exit 1
}

assert_file() { [ -f "$1" ] || fail "missing file: $1"; }
assert_no_file() { [ ! -e "$1" ] && [ ! -L "$1" ] || fail "should be gone: $1"; }
assert_contains() {  # assert_contains TEXT PART
    case "$1" in *"$2"*) ;; *) fail "expected to find '$2' in: $(printf '%s' "$1" | head -c 600)" ;; esac
}
assert_not_contains() {
    case "$1" in *"$2"*) fail "did not expect '$2' in: $(printf '%s' "$1" | head -c 600)" ;; *) ;; esac
}
assert_eq() { [ "$1" = "$2" ] || fail "expected '$2', got '$1'"; }

# a pretend home folder for one test: nothing of the real one is read or written
fresh_home() {
    HOME="$(mktemp -d "${TMPDIR:-/tmp}/sluice-test-home.XXXXXX")"
    export HOME
    unset XDG_DATA_HOME XDG_CONFIG_HOME XDG_STATE_HOME XDG_CACHE_HOME XDG_BIN_HOME CARGO_HOME SLUICE_SOCKET
    export XDG_RUNTIME_DIR="$HOME/run" SLUICE_NO_DESKTOP_TOOLS=1
    mkdir -p "$XDG_RUNTIME_DIR"
    chmod 700 "$XDG_RUNTIME_DIR"
}

# the built programs (tests/run.sh builds them first)
cli_program() { bash "$ROOT/tools/window-path.sh" debug cli; }
window_program() { bash "$ROOT/tools/window-path.sh" debug window; }

# fake_tree DIR: a Sluice folder as a release zip unpacks it (the source files, with the built programs in bin/)
fake_tree() {
    local dir="$1"
    mkdir -p "$dir"
    tar -C "$ROOT" --exclude=./.git --exclude='./rust/*/target' --exclude=./dist --exclude=__pycache__ -cf - \
        install.sh uninstall.sh get.sh pyproject.toml LICENSE README.md sluice bin tools rust/sluice_app/rust-toolchain.toml \
        | tar -C "$dir" -xf -
    cp "$(cli_program)" "$dir/bin/sluice-cli"
    if [ -x "$(window_program)" ]; then
        cp "$(window_program)" "$dir/bin/sluice-window"
    else  # (no Qt development files here: a stand-in that can start, for the tests that do not draw)
        cat > "$dir/bin/sluice-window" <<'STANDIN'
#!/bin/sh
[ "$1" = --can-start ] && exit 0
echo "sluice-window $*"
STANDIN
    fi
    chmod 755 "$dir/bin/"*
}
