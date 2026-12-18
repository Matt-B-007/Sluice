#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Every check CI runs, in the same order and with the same flags. CI calls this script and nothing else for its checks, so a
# check run here and one run on GitHub cannot differ (House Standard). StowLock runs it before pushing; run it in full before
# making a release zip.
#
#   bash scripts/check.sh                       all sections, in this order: shell, python, rust, tests
#   bash scripts/check.sh shell python          only those sections
#   TAG=v1.2.3 bash scripts/check.sh release    the release workflow's extra check: the tag matches the version files
#   bash scripts/check.sh pipewire              Sluice against a private PipeWire it starts (CI; never a desktop's)
#
# 0.15.0-beta.17: Sluice is Rust only. "python" checks what is left of Python (the developer tools
# in tools/), "rust" the three crates (the engine, the window, the command line), "tests" the script tests (tests/run.sh).
#
# First it looks for every tool the chosen sections need, and lists each missing one with the command that installs it.
# Exit codes: 0 every check passed · 1 a check failed · 3 only tools are missing (nothing was checked).
set -Eeuo pipefail
trap 'exit 1' ERR  # any failing check exits with 1, whatever code the tool itself used

cd "$(dirname "$0")/.."
# shellcheck source=scripts/tool-versions
. scripts/tool-versions

PY="${PYTHON:-python3}"
on_ci=false
if [ "${GITHUB_ACTIONS:-}" = "true" ]; then
    on_ci=true
fi
RUST_DIR=rust/sluice_dsp
RUST_VERSION="$(sed -n 's/^channel = "\(.*\)"/\1/p' "$RUST_DIR/rust-toolchain.toml")"
advisory=()

step() {
    # (0.16.0-beta.3) with the time since the check began, so a step that runs out of time shows which part took it
    printf '\n== %s [%dm%02ds]\n' "$1" $((SECONDS / 60)) $((SECONDS % 60))
}

# ------------------------------------------------------------------------------------------------- tools, checked first
pacman_pkgs=()
aur_pkgs=()
missing=()

need() {  # need WHAT PACKAGES [aur]: note a missing tool and the Arch package(s) that provide it
    local package
    missing+=("$1")
    for package in $2; do
        if [ "${3:-}" = "aur" ]; then
            aur_pkgs+=("$package")
        else
            pacman_pkgs+=("$package")
        fi
    done
}

has_module() {
    "$PY" -c "import $1" >/dev/null 2>&1
}

has_qt_dev() {
    command -v qmake6 >/dev/null 2>&1 || [ -n "${QMAKE:-}" ]
}

find_tools() {
    local section
    for section in "$@"; do
        case "$section" in
            shell)
                if ! command -v shellcheck >/dev/null 2>&1; then
                    need "shellcheck $SHELLCHECK_VERSION (or: pip install shellcheck-py==$SHELLCHECK_PY)" shellcheck
                fi
                ;;
            python | release)
                if ! command -v "$PY" >/dev/null 2>&1; then
                    need "$PY (Python 3, for the developer tools)" python
                elif [ "$section" = python ] && ! has_module pyflakes; then
                    need "pyflakes for $PY (or: pip install pyflakes)" python-pyflakes
                fi
                if [ "$section" = python ] && ! command -v ruff >/dev/null 2>&1; then
                    need "ruff, the Python formatter (or: pip install ruff==$RUFF_VERSION)" ruff
                fi
                if [ "$section" = release ] && ! command -v git >/dev/null 2>&1; then need "git" git; fi
                ;;
            rust | tests)
                if ! command -v cargo >/dev/null 2>&1; then
                    need "Rust $RUST_VERSION with rustfmt and clippy (rustup installs the pinned version by itself)" rustup
                elif ! (cd "$RUST_DIR" && cargo fmt --version >/dev/null 2>&1 && cargo clippy --version >/dev/null 2>&1); then
                    need "rustfmt and clippy (with rustup: rustup component add rustfmt clippy)" rustup
                fi
                if ! pkg-config --exists libpipewire-0.3 2>/dev/null; then
                    need "PipeWire's development files (the engine links to PipeWire)" pipewire
                fi
                ;;
            pipewire)
                for tool in pipewire wireplumber pipewire-pulse pactl pw-cli dbus-daemon; do
                    if ! command -v "$tool" >/dev/null 2>&1; then need "$tool" "pipewire wireplumber pipewire-pulse libpulse dbus"; fi
                done
                ;;
        esac
    done
    if [ "${#missing[@]}" -eq 0 ]; then
        return
    fi
    echo "Some tools these checks need are missing, so nothing was checked. On Arch or CachyOS:"
    if [ "${#pacman_pkgs[@]}" -gt 0 ]; then
        echo "  sudo pacman -S --needed $(printf '%s\n' "${pacman_pkgs[@]}" | sort -u | tr '\n' ' ')"
    fi
    if [ "${#aur_pkgs[@]}" -gt 0 ]; then
        echo "  paru -S --needed $(printf '%s\n' "${aur_pkgs[@]}" | sort -u | tr '\n' ' ')  (from the AUR)"
    fi
    echo "Missing:"
    printf '  - %s\n' "${missing[@]}"
    if [ "$on_ci" = true ]; then
        echo "::error::Tools are missing on the test machine: ${missing[*]}"
    fi
    exit 3
}

# pinned TOOL INSTALLED PINNED COMMAND...: runs a check whose findings can depend on the tool's version. With the pinned
# version (always on GitHub) a finding fails the run. With another version a finding is shown and listed at the end but does
# not fail: GitHub runs the pinned version, and a newer tool may know rules the pinned one does not.
pinned() {
    local tool="$1" installed="$2" wanted="$3"
    shift 3
    if [ "$installed" = "$wanted" ]; then
        "$@"
        return
    fi
    if [ "$on_ci" = true ]; then
        echo "::error::$tool $installed is installed but $wanted is pinned"
        exit 1
    fi
    echo "NOTE: $tool $installed is installed here, $wanted is pinned (GitHub runs $wanted)"
    if ! "$@"; then
        echo "DIFFERS: '$*' found something with $tool $installed; GitHub's $tool $wanted decides"
        advisory+=("$* (with $tool $installed, not the pinned $wanted)")
    fi
}

# ------------------------------------------------------------------------------------------------------------ shell
check_shell() {
    step "Shell scripts: bash -n or sh -n, then shellcheck at default severity"
    local installed script first dialect
    installed="$(shellcheck --version | sed -n 's/^version: //p')"
    for script in install.sh uninstall.sh get.sh bin/sluice bin/sluice-distro scripts/*.sh tools/*.sh tests/*.sh; do
        [ -f "$script" ] || continue
        first="$(head -n 1 "$script")"
        case "$first" in
            *bash*) dialect="bash" ;;
            *) dialect="sh" ;;
        esac
        echo "$script ($dialect)"
        "$dialect" -n "$script"
        pinned shellcheck "$installed" "$SHELLCHECK_VERSION" shellcheck -x -s "$dialect" "$script"
    done
    bash install.sh --help >/dev/null
}

# ------------------------------------------------------------------------------------------------------------ python
check_python() {
    step "Python (the developer tools): pyflakes (any finding fails), then ruff format --check"
    "$PY" -m pyflakes sluice tools
    # one layout for all Python (ruff.toml); "ruff format" fixes what this finds
    pinned ruff "$(ruff --version | sed -n 's/^ruff //p')" "$RUFF_VERSION" ruff format --check sluice tools
    step "The version files and the changelogs agree"
    "$PY" tools/check-version.py
}

# ------------------------------------------------------------------------------------------------------------ rust
# rust_crate DIR: cargo fmt --check, cargo clippy -D warnings, cargo test, with the pinned Rust
rust_crate() {
    local installed
    cd "$1"
    installed="$(cargo --version | awk '{print $2}')"  # with rustup: the version in rust-toolchain.toml
    pinned Rust "$installed" "$RUST_VERSION" cargo fmt --check
    pinned Rust "$installed" "$RUST_VERSION" cargo clippy --all-targets --quiet -- -D warnings
    pinned Rust "$installed" "$RUST_VERSION" cargo test --quiet
    cd - >/dev/null
}

check_rust() {
    step "The engine (rust/sluice_dsp): cargo fmt --check, cargo clippy -D warnings, cargo test"
    rust_crate rust/sluice_dsp
    step "The command line (rust/sluice_cli): cargo fmt --check, cargo clippy -D warnings, cargo test"
    rust_crate rust/sluice_cli
    (cd rust/sluice_cli && cargo build --quiet)
    # the window (Qt Quick) needs the system's Qt 6 development files (qmake6); without them this part is skipped and says so
    step "The window (rust/sluice_app): cargo fmt --check, cargo clippy -D warnings, cargo test"
    if has_qt_dev; then
        rust_crate rust/sluice_app
        (cd rust/sluice_app && cargo build --quiet)
        step "The window: every part drawn, at five sizes, with no QML error or overlap (on the Qt it was built with)"
        # (where Cargo put it: CARGO_TARGET_DIR can move the build folder)
        bash tools/test-window.sh "$(bash tools/window-path.sh)"
        # (0.16.0-beta.2) the robot: every button pressed, every slider and circle moved, as a person would
        step "The window: the robot presses every button, moves every slider and circle, and types (no QML error, its checks pass)"
        bash tools/test-robot.sh "$(bash tools/window-path.sh)"
        # the same against a newer Qt where one is at hand: PySide6 carries its own (a release's window is built against
        # the oldest Qt Sluice supports and must run on the newest). A developer's extra; GitHub installs PySide6 for it.
        # (0.16.0-beta.3: the heading first, and the look for PySide6 with a time limit and nothing to read, after a run on
        # the computer before pushing stalled between the robot and this heading)
        step "The window: the same on the Qt that PySide6 carries (a newer one)"
        newer_qt="$(timeout 60 "$PY" -c 'import PySide6, os; print(os.path.join(os.path.dirname(PySide6.__file__), "Qt", "lib"))' 2>/dev/null </dev/null || true)"
        if [ -n "$newer_qt" ] && [ -f "$newer_qt/libQt6Quick.so.6" ]; then
            SLUICE_QT_LIBS="$newer_qt" bash tools/test-window.sh "$(bash tools/window-path.sh)"
        else
            echo "SKIPPED: the window on a newer Qt (no PySide6 with Qt Quick for $PY: pip install PySide6)"
        fi
    elif [ "$on_ci" = true ]; then
        echo "::error::Qt 6's development files (qmake6) are missing on the test machine"
        exit 1
    else
        echo "SKIPPED: the window (qmake6, from Qt 6's development files, is not installed)"
    fi
}

# ------------------------------------------------------------------------------------------------------------ tests
check_tests() {
    step "Script tests: the installer, the uninstaller, the menu entry, the command, get.sh (tests/run.sh)"
    if ! has_qt_dev && [ ! -x "$(bash tools/window-path.sh)" ]; then
        echo "NOTE: the window is not built here, so the tests use a stand-in for it (they do not draw)"
    fi
    bash tests/run.sh
}

# ------------------------------------------------------------------------------------------------------------ pipewire
# pipewire_test SCRIPT ARGS...: runs one of the tests against a real PipeWire with a time limit of five minutes (each takes
# under one): a PipeWire that stops answering fails the check instead of keeping GitHub waiting for hours
pipewire_test() {
    local status=0
    timeout --kill-after=10 300 bash "$@" || status=$?
    if [ "$status" -eq 124 ] || [ "$status" -eq 137 ]; then
        echo "FAILED: $1 was still running after five minutes; the last step it showed is where it stopped" >&2
        if [ "$on_ci" = true ]; then echo "::error::$1 timed out after five minutes"; fi
    fi
    return "$status"
}

check_pipewire() {
    local window cli
    (cd rust/sluice_cli && cargo build --quiet)
    cli="$(bash tools/window-path.sh debug cli)"
    step "The command line against a real PipeWire (a private one): the clean-up and the checks (tools/test-cli-pipewire.sh)"
    pipewire_test tools/test-cli-pipewire.sh "$cli"
    # the window against a real PipeWire too (devices, defaults, links, an app moved, sound through it at the right
    # level, sluice ctl, WirePlumber restarting, everything given back); it starts its own PipeWire
    window="$(bash tools/window-path.sh)"
    if [ -x "$window" ]; then
        step "The window against a real PipeWire and WirePlumber (a private one; tools/test-window-pipewire.sh)"
        pipewire_test tools/test-window-pipewire.sh "$window"
    elif [ "$on_ci" = true ]; then
        echo "::error::the window is not built (bash scripts/check.sh rust builds it)"
        exit 1
    else
        echo "SKIPPED: the window against a real PipeWire (not built: bash scripts/check.sh rust builds it)"
    fi
}

# ------------------------------------------------------------------------------------------------------------ release
check_release() {
    step "The tag, the version files and the changelogs agree, and the version is newer than every release"
    if [ -z "${TAG:-}" ]; then
        echo "::error::TAG is not set (TAG=v1.2.3 bash scripts/check.sh release)"
        exit 1
    fi
    "$PY" tools/check-version.py --tag "$TAG" --new
}

sections=("$@")
if [ "${#sections[@]}" -eq 0 ]; then
    sections=(shell python rust tests)
fi
for section in "${sections[@]}"; do
    case "$section" in
        shell | python | rust | tests | release | pipewire) ;;
        *)
            echo "Unknown section '$section' (use: shell python rust tests release pipewire)" >&2
            exit 1
            ;;
    esac
done

find_tools "${sections[@]}"
for section in "${sections[@]}"; do
    "check_$section"
done

echo
if [ "${#advisory[@]}" -gt 0 ]; then
    echo "Found only with a tool version other than the pinned one (GitHub uses the pinned versions; look at these):"
    printf '  - %s\n' "${advisory[@]}"
fi
echo "All checks passed: ${sections[*]}"
