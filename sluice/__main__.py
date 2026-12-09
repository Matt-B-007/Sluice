# SPDX-License-Identifier: GPL-3.0-or-later
"""The bridge (0.15.0-beta.17): a copy of Sluice installed before 0.15.0-beta.17 starts Sluice with Python (its menu entry,
its `sluice` command, and its updater after an update). This brings that copy's menu entry up to date and hands over to
the Rust program, bin/sluice, with the same arguments. It needs nothing but Python itself."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    command = ROOT / "bin" / "sluice"
    if not command.is_file():
        print(f"sluice: {command} is missing; install Sluice again (see the README).", file=sys.stderr)
        return 1
    cli = ROOT / "bin" / "sluice-cli"
    if cli.is_file() and os.access(cli, os.X_OK):
        try:  # the menu entry and the login entry: from this Python to bin/sluice
            subprocess.run([str(cli), "--refresh-desktop"], timeout=20, capture_output=True)
        except (OSError, subprocess.SubprocessError):
            pass
    os.execv("/bin/sh", ["/bin/sh", str(command), *args])
    return 1  # (not reached: execv replaces this program)


main = run  # (older entry points used either name)

if __name__ == "__main__":
    raise SystemExit(run())
