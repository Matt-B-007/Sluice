#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Removes Sluice: shows what it will remove, asks, then removes it. Same as `sluice --uninstall`, for when the
# `sluice` command is gone. Only your own folders are touched; nothing needs root.
#
#   ./uninstall.sh                  show the list, ask, remove
#   ./uninstall.sh --keep-settings  keep your settings, presets and controller bindings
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
echo "Sluice's command-line program (bin/sluice-cli) was not found, so nothing was removed." >&2
echo "If Sluice was installed with install.sh, its folder is ${XDG_DATA_HOME:-$HOME/.local/share}/sluice." >&2
exit 1
