#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# sluice --uninstall and uninstall.sh: it lists first, removes only Sluice's own files, keeps what you ask to keep, and
# checks that nothing is left (was test_uninstall.py).

program() { echo "$HOME/.local/share/sluice/program"; }

# an installed Sluice with settings, logs, a lock file, the menu entry and the command
installed() {
    fake_tree "$(program)"
    "$(program)/bin/sluice-cli" --install-desktop >/dev/null
    mkdir -p "$HOME/.config/sluice" "$HOME/.local/state/sluice" "$HOME/.local/bin" "$HOME/.config/pwmix"
    echo '{}' > "$HOME/.config/sluice/config.json"
    echo log > "$HOME/.local/state/sluice/sluice.log"
    printf "#!/bin/sh\n# Written by Sluice's install.sh: starts Sluice\nexec '%s/bin/sluice' \"\$@\"\n" "$(program)" > "$HOME/.local/bin/sluice"
    touch "$XDG_RUNTIME_DIR/sluice.lock"
}

test_a_dry_run_lists_everything_and_removes_nothing() {
    installed
    local out home="~"  # (the list writes your home folder as ~)
    out="$("$(program)/bin/sluice-cli" --uninstall --dry-run)"
    assert_contains "$out" "$home/.local/share/applications/sluice.desktop  (applications-menu entry)"
    assert_contains "$out" "$home/.config/sluice  (settings and presets)"
    assert_contains "$out" "$home/.local/bin/sluice  (the sluice command)"
    assert_contains "$out" "$home/.local/share/sluice/program  (the Sluice folder"
    assert_contains "$out" "(settings or logs from the old name (pwmix))"
    assert_contains "$out" "(dry run) nothing was removed."
    assert_file "$(program)/install.sh"
    assert_file "$HOME/.config/sluice/config.json"
}

test_everything_goes_and_the_check_says_nothing_is_left() {
    installed
    local out
    out="$("$(program)/bin/sluice-cli" --uninstall --yes)"
    assert_contains "$out" "Checked: nothing of Sluice is left on this computer."
    assert_contains "$out" "System packages such as PipeWire and Qt stay."
    assert_no_file "$(program)"
    assert_no_file "$HOME/.local/share/sluice"
    assert_no_file "$HOME/.config/sluice"
    assert_no_file "$HOME/.local/state/sluice"
    assert_no_file "$HOME/.local/bin/sluice"
    assert_no_file "$HOME/.local/share/applications/sluice.desktop"
    assert_no_file "$XDG_RUNTIME_DIR/sluice.lock"
}

test_keep_settings_keeps_the_settings_and_the_logs() {
    installed
    local out
    out="$("$(program)/bin/sluice-cli" --uninstall --yes --keep-settings)"
    assert_contains "$out" "except what you chose to keep"
    assert_file "$HOME/.config/sluice/config.json"
    assert_file "$HOME/.local/state/sluice/sluice.log"
    assert_no_file "$(program)"
}

test_another_programs_sluice_command_is_never_touched() {
    installed
    printf '#!/bin/sh\necho somebody else\n' > "$HOME/.local/bin/sluice"
    "$(program)/bin/sluice-cli" --uninstall --yes >/dev/null
    assert_file "$HOME/.local/bin/sluice"
}

test_no_answer_removes_nothing() {
    installed
    if echo no | "$(program)/bin/sluice-cli" --uninstall >/dev/null; then fail "saying no must fail"; fi
    assert_file "$(program)/install.sh"
}

test_a_git_clone_stays_unless_you_say_it_may_go() {
    fake_tree "$HOME/clone"
    mkdir "$HOME/clone/.git"
    local out
    out="$("$HOME/clone/bin/sluice-cli" --uninstall --yes)"
    assert_contains "$out" "it is a git clone"
    assert_file "$HOME/clone/install.sh"
    "$HOME/clone/bin/sluice-cli" --uninstall --yes --remove-git-folder >/dev/null
    assert_no_file "$HOME/clone"
}

test_uninstall_sh_removes_the_installed_copy_even_from_a_download() {
    installed
    fake_tree "$HOME/Downloads/sluice"
    bash "$HOME/Downloads/sluice/uninstall.sh" --yes >/dev/null
    assert_no_file "$(program)"
    assert_file "$HOME/Downloads/sluice/install.sh"
}

test_run_from_a_download_it_removes_the_installed_copy_and_keeps_the_download() {
    # (0.15.0-beta.29) it removed the download it ran from, and left the installed copy
    installed
    fake_tree "$HOME/Downloads/sluice"
    local out
    out="$("$HOME/Downloads/sluice/bin/sluice-cli" --uninstall --yes)"
    assert_no_file "$(program)"
    assert_file "$HOME/Downloads/sluice/install.sh"
    # and with no installed copy, the download stays, saying why
    out="$("$HOME/Downloads/sluice/bin/sluice-cli" --uninstall --yes)"
    assert_contains "$out" "it is a download, not the installed copy"
    assert_file "$HOME/Downloads/sluice/install.sh"
}

test_a_build_in_a_source_folder_never_removes_that_folder() {
    local out
    out="$("$(cli_program)" --uninstall --dry-run)"
    assert_contains "$out" "or is a build in a source folder"
    assert_not_contains "$out" "(the Sluice folder"
}

# (0.16.0-beta.14) an install from the source that stopped before its programs were built could not be removed
test_an_unfinished_install_can_be_removed() {
    local from="$HOME/download"
    mkdir -p "$from" "$(program)/sluice"
    cp "$ROOT/uninstall.sh" "$from/"
    touch "$(program)/sluice/__init__.py" "$(program)/install.sh"
    assert_contains "$(bash "$from/uninstall.sh" --dry-run)" "It would be removed"
    [ -d "$(program)" ] || fail "a dry run removed it"
    assert_contains "$(bash "$from/uninstall.sh" --yes)" "Removed."
    [ ! -e "$HOME/.local/share/sluice" ] || fail "it is still there"
}
