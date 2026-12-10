#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# install.sh: the program goes in ~/.local/share/sluice/program, the command in ~/.local/bin, Sluice in the menu; nothing
# of Python (was test_install_location.py and others).

program() { echo "$HOME/.local/share/sluice/program"; }

test_a_release_is_installed_for_this_user_only() {
    fake_tree "$HOME/Downloads/sluice"
    local out
    out="$(SLUICE_ALLOW_ROOT=1 bash "$HOME/Downloads/sluice/install.sh" --no-system --no-launch --yes 2>&1)"
    assert_contains "$out" "This copy carries them ready-made."
    assert_file "$(program)/bin/sluice-window"
    assert_file "$(program)/bin/sluice-cli"
    assert_file "$(program)/install.sh"
    assert_contains "$(cat "$HOME/.local/bin/sluice")" "exec '$(program)/bin/sluice' \"\$@\""
    assert_contains "$(cat "$HOME/.local/bin/sluice")" "Written by Sluice's install.sh"
    assert_file "$HOME/.local/share/applications/sluice.desktop"
    assert_contains "$("$HOME/.local/bin/sluice" --version)" "sluice 0.15.0-beta.22"
    [ ! -e "$(program)/.venv" ] || fail "no Python environment may be made"
    assert_file "$HOME/Downloads/sluice/install.sh"  # (--yes: the download is kept, and it says so)
    assert_contains "$out" "is no longer needed; you can delete it"
}

test_installing_over_a_python_era_copy_removes_its_old_environment() {
    fake_tree "$HOME/Downloads/sluice"
    mkdir -p "$(program)/.venv/bin" "$(program)/sluice"
    echo old > "$(program)/sluice/ui_window.py"
    SLUICE_ALLOW_ROOT=1 bash "$HOME/Downloads/sluice/install.sh" --no-system --no-launch --yes >/dev/null 2>&1
    assert_no_file "$(program)/.venv"
    assert_no_file "$(program)/sluice/ui_window.py"
    assert_file "$(program)/sluice/__init__.py"
}

test_a_dry_run_changes_nothing() {
    fake_tree "$HOME/Downloads/sluice"
    local out
    out="$(SLUICE_ALLOW_ROOT=1 bash "$HOME/Downloads/sluice/install.sh" --dry-run --no-system 2>&1)"
    assert_contains "$out" "(dry run)"
    assert_no_file "$(program)"
    assert_no_file "$HOME/.local/bin/sluice"
}

test_another_programs_command_is_left_alone() {
    fake_tree "$HOME/Downloads/sluice"
    mkdir -p "$HOME/.local/bin"
    printf '#!/bin/sh\necho mine\n' > "$HOME/.local/bin/sluice"
    chmod 755 "$HOME/.local/bin/sluice"
    local out
    out="$(SLUICE_ALLOW_ROOT=1 bash "$HOME/Downloads/sluice/install.sh" --no-system --no-launch --yes --no-desktop 2>&1)"
    assert_contains "$out" "is not Sluice's, so it was left alone"
    assert_eq "$("$HOME/.local/bin/sluice")" "mine"
}

test_the_options_and_refusing_root() {
    fake_tree "$HOME/s"
    assert_contains "$(bash "$HOME/s/install.sh" --help)" "--no-system"
    if bash "$HOME/s/install.sh" --frobnicate 2>/dev/null; then fail "an unknown option must fail"; fi
    if [ "$(id -u)" = 0 ]; then
        assert_contains "$(bash "$HOME/s/install.sh" --dry-run 2>&1 || true)" "not as root"
    fi
}

test_the_installer_and_the_scripts_have_no_python_in_them() {
    local script
    for script in install.sh uninstall.sh get.sh bin/sluice bin/sluice-distro; do
        if grep -nE -- '-m venv|pip install|python3? -m sluice|\.venv/bin/|PYTHONPATH' "$ROOT/$script"; then
            fail "$script still uses Python"
        fi
    done
}
