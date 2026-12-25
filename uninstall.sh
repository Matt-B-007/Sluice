#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Removes Sluice: shows what it will remove, asks, then removes it. Same as `sluice --uninstall`, for when the
# `sluice` command is gone. Only your own folders are touched; nothing needs root.
#
#   ./uninstall.sh                  show the list, ask, remove
#   ./uninstall.sh --keep-settings  keep your settings, presets and logs
#   ./uninstall.sh --dry-run        only show the list
#   ./uninstall.sh --yes            do not ask
set -u
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# the installed copy removes itself (run from a download, this removes the installed Sluice, not the download)
installed="${XDG_DATA_HOME:-$HOME/.local/share}/sluice/program/bin/sluice-cli"
for cli in "$installed" "$here/bin/sluice-cli"; do
    if [ -x "$cli" ]; then
        exec "$cli" --uninstall "$@"
    fi
done
# (0.16.0-beta.14) an install from the source code that stopped before its programs were built: only this folder was made
program="${XDG_DATA_HOME:-$HOME/.local/share}/sluice/program"
if [ -f "$program/sluice/__init__.py" ] && [ -f "$program/install.sh" ] && [ "$program" != "$here" ]; then
    echo "An installation of Sluice that was not finished is in $program."
    reply=n
    for arg in "$@"; do
        case "$arg" in
            --dry-run) echo "(dry run) It would be removed."; exit 0 ;;
            --yes|-y) reply=y ;;
        esac
    done
    [ "$reply" = y ] || read -r -p "Remove it? [y/N] " reply
    case "$reply" in
        y|Y|yes)
            rm -rf -- "${program:?}" || exit 1
            rmdir "$(dirname "$program")" 2>/dev/null || true
            echo "Removed."
            exit 0 ;;
        *) echo "Nothing was removed."; exit 1 ;;
    esac
fi
echo "Sluice's command-line program (bin/sluice-cli) was not found, so nothing was removed." >&2
echo "If Sluice was installed with install.sh, its folder is ${XDG_DATA_HOME:-$HOME/.local/share}/sluice." >&2
exit 1
