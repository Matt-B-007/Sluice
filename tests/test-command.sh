#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# bin/sluice hands each command to the window or the command-line program (0.15.0-beta.17).

# a Sluice folder whose two programs only say how they were called
stand_ins() {
    local can_start="$1"
    mkdir -p "$HOME/s/bin"
    cp "$ROOT/bin/sluice" "$HOME/s/bin/sluice"
    cat > "$HOME/s/bin/sluice-window" <<STANDIN
#!/bin/sh
[ "\$1" = --can-start ] && exit $can_start
echo "window \$*"
STANDIN
    cat > "$HOME/s/bin/sluice-cli" <<'STANDIN'
#!/bin/sh
echo "cli $*"
STANDIN
    chmod 755 "$HOME/s/bin/"*
}

test_the_window_opens_with_no_option_and_with_window_options() {
    stand_ins 0
    assert_eq "$("$HOME/s/bin/sluice")" "window "
    # (0.16.0-beta.1: --look went with the three looks; any window option goes through the same way)
    assert_eq "$("$HOME/s/bin/sluice" --demo --debug)" "window --demo --debug"
    assert_eq "$("$HOME/s/bin/sluice" --minimized --startup)" "window --minimized --startup"
    assert_eq "$("$HOME/s/bin/sluice" --on-air)" "window --on-air"
}

test_everything_else_goes_to_the_command_line() {
    stand_ins 0
    assert_eq "$("$HOME/s/bin/sluice" ctl mute mic)" "cli ctl mute mic"
    for option in --help --version --diagnose --report --cleanup --update --rollback --install-desktop --uninstall; do
        assert_eq "$("$HOME/s/bin/sluice" "$option")" "cli $option"
    done
    assert_eq "$("$HOME/s/bin/sluice" --uninstall --yes --keep-settings)" "cli --uninstall --yes --keep-settings"
}

test_a_window_that_cannot_start_says_what_to_install() {
    stand_ins 1
    assert_eq "$("$HOME/s/bin/sluice")" "cli --why-no-window"
    assert_eq "$("$HOME/s/bin/sluice" --diagnose)" "cli --diagnose"
}

test_it_works_through_a_link_in_another_folder() {
    stand_ins 0
    mkdir -p "$HOME/elsewhere"
    ln -s "$HOME/s/bin/sluice" "$HOME/elsewhere/sluice"
    assert_eq "$("$HOME/elsewhere/sluice" --version)" "cli --version"
}

test_the_real_command_line_answers_through_it() {
    fake_tree "$HOME/s"
    assert_contains "$("$HOME/s/bin/sluice" --version)" "sluice 0.16.0-beta.14"
    assert_contains "$("$HOME/s/bin/sluice" --help)" "--uninstall"
}
