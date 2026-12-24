#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# The command-line program (bin/sluice-cli): its options, the quick self-test, the bug report, the remote control and the
# clean-up when there is nothing to clean or reach.

test_help_version_and_unknown_options() {
    fake_tree "$HOME/s"
    local cli="$HOME/s/bin/sluice-cli"
    assert_contains "$("$cli" --help)" "remote control (Stream Deck buttons, scripts): sluice ctl --help"
    assert_eq "$("$cli" --version)" "sluice 0.16.0-beta.10"
    local code=0
    "$cli" --frobnicate 2>/dev/null || code=$?
    assert_eq "$code" 2
}

test_the_quick_self_test_passes_on_a_whole_copy_and_names_what_is_missing() {
    fake_tree "$HOME/s"
    assert_contains "$("$HOME/s/bin/sluice-cli" --self-test --quick)" "Self-test passed"
    # (0.15.0-beta.29) its name in the help now: --diagnose --quick; the old name above still works
    assert_contains "$("$HOME/s/bin/sluice-cli" --diagnose --quick)" "Self-test passed"
    mkdir -p "$HOME/.config/sluice" && echo "not json" > "$HOME/.config/sluice/config.json"
    local out code=0
    out="$("$HOME/s/bin/sluice-cli" --self-test --quick)" || code=$?
    assert_eq "$code" 1
    assert_contains "$out" "FAIL the settings file cannot be read"
    rm "$HOME/.config/sluice/config.json" "$HOME/s/bin/sluice-window"
    out="$("$HOME/s/bin/sluice-cli" --self-test --quick || true)"
    assert_contains "$out" "FAIL the window program is missing"
}

test_the_bug_report_is_written_and_cleaned_of_names() {
    fake_tree "$HOME/s"
    mkdir -p "$HOME/.local/state/sluice"
    # (the token is made up: the test checks the report strips it out. gitleaks:allow tells secret scanners so.)
    echo "a line about $HOME/secret and token=abc123def456" > "$HOME/.local/state/sluice/sluice.log" # gitleaks:allow
    "$HOME/s/bin/sluice-cli" --report "$HOME/report.txt" >/dev/null
    assert_file "$HOME/report.txt"
    local text
    text="$(cat "$HOME/report.txt")"
    assert_contains "$text" "Sluice bug report"
    assert_contains "$text" "0.16.0-beta.10"
    assert_not_contains "$text" "$HOME"
    assert_not_contains "$text" "abc123def456"
}

test_remote_control_without_a_running_sluice_says_so() {
    fake_tree "$HOME/s"
    local out code=0
    out="$("$HOME/s/bin/sluice-cli" ctl status 2>&1)" || code=$?
    [ "$code" != 0 ] || fail "ctl must fail when Sluice is not running"
    assert_contains "$out" "not running"
    assert_contains "$("$HOME/s/bin/sluice-cli" ctl --help)" "sluice ctl"
}

test_updates_say_plainly_where_they_cannot_be_installed() {
    fake_tree "$HOME/s"
    mkdir "$HOME/s/.git"
    local out
    out="$("$HOME/s/bin/sluice-cli" --rollback 2>&1 || true)"
    assert_contains "$out" "git checkout"
}

test_the_clean_up_without_pipewire_fails_gently() {
    fake_tree "$HOME/s"
    local out code=0
    out="$(PIPEWIRE_REMOTE=/nonexistent/socket "$HOME/s/bin/sluice-cli" --cleanup 2>&1)" || code=$?
    assert_eq "$code" 1
    assert_contains "$out" "could not reach PipeWire"
}

test_the_why_no_window_message_names_the_package_command() {
    fake_tree "$HOME/s"
    printf '#!/bin/sh\necho "error while loading shared libraries: libQt6Quick.so.6: cannot open" >&2\nexit 127\n' > "$HOME/s/bin/sluice-window"
    local out
    out="$(PATH="/usr/bin:/bin" SLUICE_OS_RELEASE=/dev/null "$HOME/s/bin/sluice-cli" --why-no-window 2>&1 || true)"
    assert_contains "$out" "Sluice's window cannot start: Qt 6's libraries are missing (libQt6Quick.so.6 cannot be loaded)"
    printf 'ID=arch\n' > "$HOME/osr"
    out="$(PATH="/usr/bin:/bin" SLUICE_OS_RELEASE="$HOME/osr" "$HOME/s/bin/sluice-cli" --why-no-window 2>&1 || true)"
    assert_contains "$out" "sudo pacman -S --needed qt6-declarative qt6-base"
}
