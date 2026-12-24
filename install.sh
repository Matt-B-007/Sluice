#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Installs Sluice for your user, nothing system-wide: the program goes in ~/.local/share/sluice/program, the `sluice`
# command in ~/.local/bin, and Sluice in the applications menu. Nothing it needs stays in the folder you downloaded, and
# at the end it offers to delete that folder. Sluice is two Rust programs (0.15.0-beta.17: no Python): a release carries
# them ready-made; from the source code (a git clone) they are built here, which needs Rust and Qt 6's development files.
# It can also install the system packages Sluice needs, but only if you say yes, and it never removes any.
#
#   ./install.sh                  check, offer the system packages, install, check again
#   ./install.sh --yes            do not ask before running the package command (the download folder is then kept)
#   ./install.sh --no-system      skip the system packages (you installed them yourself)
#   ./install.sh --dry-run        show what would be done and change nothing
#   ./install.sh --no-desktop     leave the applications menu alone
#   ./install.sh --in-place       install in this folder instead (for working on Sluice's code)
#   ./install.sh --no-launch      do not start Sluice at the end
#   ./install.sh --uninstall      remove Sluice instead (the same as uninstall.sh)
set -u

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$here" || exit 1

assume_yes=0; system=1; dry=0; desktop=1; in_place=0; launch=1
for arg in "$@"; do
    case "$arg" in
        --no-launch) launch=0 ;;
        --uninstall) shift_args=(); for a in "$@"; do [ "$a" = "--uninstall" ] || shift_args+=("$a"); done
                     exec bash "$here/uninstall.sh" "${shift_args[@]}" ;;
        --yes|-y) assume_yes=1 ;;
        --no-system) system=0 ;;
        --dry-run) dry=1 ;;
        --desktop) desktop=1 ;;   # (the default since 0.12.0)
        --no-desktop) desktop=0 ;;
        --in-place) in_place=1 ;;
        -h|--help) sed -n '3,16p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Unknown option: $arg (try --help)" >&2; exit 2 ;;
    esac
done

say()  { printf '%s\n' "$*"; }
step() { printf '\n== %s\n' "$*"; }
run()  { if [ "$dry" = 1 ]; then say "   (dry run) $*"; else "$@"; fi; }

if [ "$(id -u)" = 0 ] && [ -z "${SLUICE_ALLOW_ROOT:-}" ]; then
    say "Please run this as your normal user, not as root: Sluice installs into your own folders." >&2
    exit 1
fi

osr="${SLUICE_OS_RELEASE:-/etc/os-release}"
distro() { sh "$here/bin/sluice-distro" --os-release "$osr" "$@"; }

step "Your system"
say "Your system is $(distro name)."
if command -v pactl >/dev/null 2>&1 && pactl info 2>/dev/null | grep -qi pipewire; then
    say "Sound server: PipeWire (good)"
else
    say "Sound server: PipeWire was not detected. Sluice needs PipeWire and WirePlumber (with pipewire-pulse for apps)."
fi

if [ "$system" = 1 ]; then
    step "System packages"
    cmd="$(distro command)"
    case "$(distro family)" in
        unknown)
            # (0.16.0-beta.8: CachyOS only for now. Nothing is stopped: someone may know what they are doing.)
            say "Sluice is only for CachyOS for now: it has not been tested here, and this script does not know this"
            say "system's package names. It needs PipeWire (with pipewire-pulse and WirePlumber) and Qt 6's Qt Quick." ;;
        *)
            say "Sluice needs these system packages. This is the command that installs whatever is missing:"
            say ""
            say "    $cmd"
            say ""
            if [ "$dry" = 1 ]; then
                say "   (dry run) not running it"
            else
                reply="n"
                if [ "$assume_yes" = 1 ]; then reply="y"; else read -r -p "Run it now? [y/N] " reply; fi
                case "$reply" in
                    y|Y|yes) $cmd || { say "The package command failed or was cancelled. Fix that and run ./install.sh again." >&2; exit 1; } ;;
                    *) say "Skipped. Run the command above yourself before starting Sluice." ;;
                esac
            fi ;;
    esac
fi

# 0.12.0: the program lives in its own folder, not in the download.
data_home="${XDG_DATA_HOME:-$HOME/.local/share}"
target="$data_home/sluice/program"
bin_dir="${XDG_BIN_HOME:-$HOME/.local/bin}"
download="$here"
if [ "$in_place" = 1 ]; then
    target="$here"
fi
target_real="$(cd "$target" 2>/dev/null && pwd || echo "$target")"
if [ "$target_real" != "$here" ]; then
    step "Copying Sluice to $target"
    if [ "$dry" = 1 ]; then
        say "   (dry run) copy the program files from $here to $target (not .git, caches or build folders)"
    else
        mkdir -p "$target" || { say "Could not create $target." >&2; exit 1; }
        # replace the program files a copy there has (so files an older version had do not linger); keep the Rust build
        # caches (a source install builds faster the second time)
        for entry in "$here"/* "$here"/.[!.]*; do
            [ -e "$entry" ] || continue
            name="$(basename "$entry")"
            case "$name" in .venv|.git|.update|.previous|.pytest_cache|*.egg-info|__pycache__) continue ;; esac
            if [ "$name" = rust ] && [ -d "$target/rust" ]; then
                for crate in "$target"/rust/*; do
                    [ -d "$crate" ] || continue
                    find "$crate" -mindepth 1 -maxdepth 1 ! -name target -exec rm -rf {} +
                done
            else
                rm -rf "${target:?}/$name"
            fi
        done
        rm -rf "$target/.update" "$target/.previous"
        tar -C "$here" --exclude=./.venv --exclude=./.git --exclude=./.update --exclude=./.previous \
            --exclude=./rust/sluice_dsp/target --exclude=./rust/sluice_app/target --exclude=./rust/sluice_cli/target \
            --exclude=__pycache__ --exclude=.pytest_cache --exclude='*.egg-info' \
            -cf - . | tar -C "$target" -xf - || { say "Could not copy Sluice to $target." >&2; exit 1; }
        # how this copy was put in, for the bug report (0.15.0-beta.27; Sluice's own updates leave it as it is)
        if [ -n "${SLUICE_FROM_GET:-}" ]; then by="the one-line installer (get.sh)"; else by="install.sh (from the zip or the source)"; fi
        printf '%s, %s\n' "$by" "$(date -u +%Y-%m-%d)" > "$target/.installed-by" || true
        say "Copied."
    fi
    here="$target"
    if [ "$dry" = 1 ]; then cd /; else cd "$here" || exit 1; fi
fi

step "Sluice's programs"
# 0.15.0-beta.17: the window (bin/sluice-window) and the command line (bin/sluice-cli). A release carries them ready-made;
# a source checkout builds them here (Rust, clang, and PipeWire's and Qt 6's development files).
if [ -x bin/sluice-window ] && [ -x bin/sluice-cli ]; then
    say "This copy carries them ready-made."
elif [ "$dry" = 1 ]; then
    say "   (dry run) build bin/sluice-window and bin/sluice-cli with cargo (this copy has no ready-made programs)"
else
    say "This copy has no ready-made programs (it is the source code), so they are built now. That needs:"
    say "    $(distro command rust clang pwdev qtdev)"
    if ! command -v cargo >/dev/null 2>&1; then
        say "Rust (cargo) is not installed. Install the packages above, then run ./install.sh again." >&2
        exit 1
    fi
    if command -v rustup >/dev/null 2>&1 && [ -z "${RUSTUP_TOOLCHAIN:-}" ] && [ -f rust/sluice_app/rust-toolchain.toml ]; then
        # build with the Rust you already have, not the exact version the checks pin (that would download it first)
        pinned_rust="$(sed -n 's/^channel = "\(.*\)"/\1/p' rust/sluice_app/rust-toolchain.toml)"
        if [ -n "$pinned_rust" ] && ! rustup toolchain list 2>/dev/null | grep -q "^$pinned_rust"; then
            default_rust="$(rustup default 2>/dev/null | awk '{print $1}')"
            if [ -n "$default_rust" ]; then
                export RUSTUP_TOOLCHAIN="$default_rust"
            fi
        fi
    fi
    command -v qmake6 >/dev/null 2>&1 || [ -n "${QMAKE:-}" ] || { [ -x /usr/lib/qt6/bin/qmake ] && export QMAKE=/usr/lib/qt6/bin/qmake; }
    build_log="$(mktemp)"
    for crate in sluice_app sluice_cli; do
        say "Building $crate (a few minutes the first time)..."
        if ! (cd "rust/$crate" && cargo build --release --quiet) >"$build_log" 2>&1; then
            cat "$build_log" >&2
            say "The build failed. Install the packages above, then run ./install.sh again (details: $build_log)." >&2
            exit 1
        fi
    done
    rm -f "$build_log"
    mkdir -p bin
    for which in window cli; do
        program="sluice-$which"
        cp "$(bash tools/window-path.sh release "$which")" "bin/$program" || { say "Could not copy $program to bin/." >&2; exit 1; }
        strip "bin/$program" 2>/dev/null || true
        chmod 755 "bin/$program"
    done
    say "Built."
fi

step "The window"
if [ "$dry" = 1 ]; then
    say "   (dry run) bin/sluice-window --can-start"
elif bin/sluice-window --can-start >/dev/null 2>&1; then
    say "The window can start here."
else
    say "The window cannot start yet: Qt 6's Qt Quick is missing. Install it, then start Sluice:"
    say "    $(distro command qtquick)"
fi

step "Checking"
if [ "$dry" = 1 ]; then
    say "   (dry run) bin/sluice --version; bin/sluice --diagnose"
else
    bin/sluice --version
    bin/sluice --diagnose || say "Something above needs attention. Each line says what to install or start."
fi

step "The sluice command"
command_file="$bin_dir/sluice"
command="sluice"
if [ -e "$command_file" ] && ! grep -q "Written by Sluice's install.sh" "$command_file" 2>/dev/null; then
    say "$command_file exists and is not Sluice's, so it was left alone. Start Sluice with: $here/bin/sluice"
    command="$here/bin/sluice"
elif [ "$dry" = 1 ]; then
    say "   (dry run) write $command_file"
else
    mkdir -p "$bin_dir"
    {
        printf '#!/bin/sh\n'
        printf "# Written by Sluice's install.sh: starts Sluice from where it is installed. (Uninstalling removes it.)\n"
        printf 'exec %s "$@"\n' "'$here/bin/sluice'"
    } > "$command_file"
    chmod 755 "$command_file"
    say "Written: $command_file"
    case ":$PATH:" in
        *":$bin_dir:"*) ;;
        *) say "($bin_dir is not in your PATH, so in a terminal type the whole path: $command_file)"; command="$command_file" ;;
    esac
fi

if [ "$desktop" = 1 ]; then
    step "Applications menu"
    run bin/sluice --install-desktop
fi

# 0.15.0-beta.17: Python is gone; a copy installed before has a virtual environment nothing uses any more
if [ -d "$here/.venv" ]; then
    run rm -rf "$here/.venv" "$here/sluice.egg-info"
    say "Removed the old Python environment ($here/.venv): Sluice no longer uses Python."
fi

step "Done"
say "Sluice is installed in $here."
[ "$desktop" = 1 ] && say "Start it from your applications menu, or in a terminal:  $command"
[ "$desktop" = 1 ] || say "Start it:                     $command"
say "Try the interface only:       $command --demo"
say "Something wrong?              $command --report"

# 0.13.1 (House Standard): start Sluice at the end, unless asked not to, or there is no desktop to show it on, or it already runs
if [ "$launch" = 1 ] && [ "$dry" = 0 ] && { [ -n "${WAYLAND_DISPLAY:-}" ] || [ -n "${DISPLAY:-}" ]; } \
        && ! pgrep -u "$(id -u)" -x sluice-window >/dev/null 2>&1; then
    say ""
    say "Starting Sluice... (next time, from the applications menu or with: $command)"
    if command -v setsid >/dev/null 2>&1; then
        setsid "$command" >/dev/null 2>&1 < /dev/null &
    else
        nohup "$command" >/dev/null 2>&1 < /dev/null &
    fi
fi

# 0.12.0: the download is no longer needed. Offer to delete it, only when it is plainly a Sluice download: not a git
# clone (it may hold your own changes), not the installed copy, not your home folder.
if [ "$download" != "$here" ] && [ -z "${SLUICE_FROM_GET:-}" ]; then  # (get.sh deletes its own download)
    safe=1
    [ -e "$download/.git" ] && safe=0
    case "$download" in "$HOME"|"/"|"$data_home"*) safe=0 ;; esac
    for f in install.sh sluice/__init__.py bin/sluice; do [ -e "$download/$f" ] || safe=0; done
    if [ "$safe" = 1 ]; then
        say ""
        if [ "$dry" = 1 ]; then
            say "   (dry run) would offer to delete the download folder $download"
        elif [ "$assume_yes" = 1 ]; then
            say "The folder you downloaded ($download) is no longer needed; you can delete it, and the zip too."
        else
            reply="n"
            read -r -p "Sluice no longer needs the folder you downloaded ($download). Delete it now? [y/N] " reply
            case "$reply" in
                y|Y|yes)
                    cd / && rm -rf -- "$download" && say "Deleted $download. (The zip you downloaded can go too.)" ;;
                *) say "Kept. You can delete $download yourself at any time." ;;
            esac
        fi
    elif [ -e "$download/.git" ]; then
        say ""
        say "($download is a git clone, so it was left as it is. Sluice runs from $here, not from it.)"
    fi
fi
