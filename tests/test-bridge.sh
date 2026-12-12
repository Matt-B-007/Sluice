#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# The bridge (0.15.0-beta.17): a copy installed before beta.17 updates itself with its Python updater, which tries out the
# new version by importing it and then starts it with Python. Both must work with what is left of Python here.

needs_python() { command -v python3 >/dev/null 2>&1 || { echo "SKIPPED: no python3 here"; exit 0; }; }

test_the_old_updaters_try_out_passes_and_finds_the_version() {
    needs_python
    fake_tree "$HOME/new"
    mkdir -p "$HOME/old"
    # the check from 0.15.0-beta.15's update_install.py (_CHECK), as it runs it
    local check out
    check='import os, sys
tree, root = os.path.realpath(sys.argv[1]), os.path.realpath(sys.argv[2])
sys.path[:] = [p for p in sys.path if os.path.realpath(p or ".") != root]
sys.path.insert(0, tree)
import sluice, sluice.engine, sluice.model, sluice.ui
for name, module in list(sys.modules.items()):
    where = getattr(module, "__file__", None)
    if (name == "sluice" or name.startswith("sluice.")) and where:
        assert os.path.realpath(where).startswith(tree + os.sep), (name, where)
print(sluice.__version__)'
    out="$(cd "$HOME/new" && python3 -I -c "$check" "$HOME/new" "$HOME/old")"
    assert_eq "$out" "0.15.0-beta.23"
    for needed in pyproject.toml install.sh sluice/__init__.py bin/sluice-window; do assert_file "$HOME/new/$needed"; done
    [ ! -e "$HOME/new/sluice/selftest.py" ] || fail "the old updater would run a Python self-test"
    grep -q '^dependencies = \[\]' "$HOME/new/pyproject.toml" || fail "the old updater would pip-install dependencies"
}

test_starting_with_python_hands_over_to_the_rust_program() {
    needs_python
    fake_tree "$HOME/s"
    assert_contains "$(cd "$HOME" && PYTHONPATH="$HOME/s" python3 -m sluice --version)" "sluice 0.15.0-beta.23"
    # the console script an editable install wrote calls run(); older ones called main()
    assert_contains "$(PYTHONPATH="$HOME/s" python3 -c 'import sys; from sluice.__main__ import run; sys.exit(run(["--version"]))')" "sluice 0.15.0-beta.23"
    assert_contains "$(PYTHONPATH="$HOME/s" python3 -c 'import sys; from sluice.__main__ import main; sys.exit(main(["--help"]))')" "--uninstall"
}

test_the_bridge_brings_an_old_menu_entry_up_to_date() {
    needs_python
    fake_tree "$HOME/s"
    mkdir -p "$HOME/.local/share/applications" "$HOME/.local/share/sluice"
    printf '[Desktop Entry]\nExec=x\n' > "$HOME/.local/share/applications/sluice.desktop"
    printf '#!/bin/sh\n/gone/.venv/bin/python -m sluice "$@"\n' > "$HOME/.local/share/sluice/sluice-launch"
    PYTHONPATH="$HOME/s" python3 -m sluice --version >/dev/null
    assert_contains "$(cat "$HOME/.local/share/sluice/sluice-launch")" "'$HOME/s/bin/sluice' \"\$@\""
}

test_only_the_bridge_is_left_of_python() {
    local left
    local file
    left=""
    # sorted the same way on every computer (a glob's order follows the language setting: en_US skips the underscores)
    for file in "$ROOT"/sluice/*.py; do left="$left$(basename "$file")"$'\n'; done
    left="$(printf '%s' "$left" | LC_ALL=C sort | tr '\n' ' ')"
    assert_eq "$left" "__init__.py __main__.py engine.py model.py ui.py "
    for stub in engine model ui; do
        [ "$(grep -cv '^#\|^"""\|^$' "$ROOT/sluice/$stub.py")" -le 2 ] || fail "sluice/$stub.py must stay empty"
    done
}
