#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# The applications-menu entry, the start script and the login entry (sluice --install-desktop, --autostart; was
# test_launcher.py).

apps() { echo "$HOME/.local/share/applications/sluice.desktop"; }
script() { echo "$HOME/.local/share/sluice/sluice-launch"; }

test_install_writes_the_entry_the_script_and_every_icon_and_uninstall_removes_them() {
    fake_tree "$HOME/s"
    "$HOME/s/bin/sluice-cli" --install-desktop >/dev/null
    assert_file "$(apps)"
    assert_file "$(script)"
    [ -x "$(script)" ] && [ -x "$(apps)" ] || fail "the entry and the script must be runnable"
    assert_file "$HOME/.local/share/icons/hicolor/scalable/apps/sluice.svg"
    local size
    # (0.15.0-beta.29: the SVG and two PNGs; there were eight sizes)
    for size in 32 256; do
        assert_file "$HOME/.local/share/icons/hicolor/${size}x${size}/apps/sluice.png"
        head -c 4 "$HOME/.local/share/icons/hicolor/${size}x${size}/apps/sluice.png" | grep -q PNG || fail "not a PNG: $size"
    done
    assert_contains "$(cat "$(apps)")" "Exec=$(script)"
    assert_contains "$(cat "$(apps)")" "[Desktop Action MuteMic]"
    assert_contains "$(cat "$(script)")" "'$HOME/s/bin/sluice' \"\$@\""
    assert_not_contains "$(cat "$(script)")" "python"
    # a size an older Sluice put there goes too
    mkdir -p "$HOME/.local/share/icons/hicolor/48x48/apps"
    cp "$HOME/.local/share/icons/hicolor/32x32/apps/sluice.png" "$HOME/.local/share/icons/hicolor/48x48/apps/sluice.png"
    "$HOME/s/bin/sluice-cli" --uninstall-desktop >/dev/null
    assert_no_file "$(apps)"
    assert_no_file "$(script)"
    assert_no_file "$HOME/.local/share/icons/hicolor/48x48/apps/sluice.png"
    assert_no_file "$HOME/.local/share/icons/hicolor/256x256/apps/sluice.png"
}

test_the_start_script_really_starts_sluice_and_logs_a_failure() {
    fake_tree "$HOME/s"
    # the window, for this test: says how it was called, and fails when asked to
    cat > "$HOME/s/bin/sluice-window" <<'STANDIN'
#!/bin/sh
[ "$1" = --can-start ] && exit 0
echo "started with $*"
[ "$1" = --fail ] && exit 3
exit 0
STANDIN
    "$HOME/s/bin/sluice-cli" --install-desktop >/dev/null
    PATH="/usr/bin:/bin" "$(script)" --demo
    local log="$HOME/.local/state/sluice/launcher.log"
    assert_contains "$(cat "$log")" "started with --demo"
    if PATH="/usr/bin:/bin" "$(script)" --fail; then fail "a failed start must fail"; fi
    assert_contains "$(cat "$log")" "sluice exited with code 3"
}

test_the_start_script_is_not_fooled_by_a_folder_named_sluice_where_it_starts() {
    fake_tree "$HOME/s"
    cat > "$HOME/s/bin/sluice-window" <<'STANDIN'
#!/bin/sh
[ "$1" = --can-start ] && exit 0
echo "from $(pwd)"
STANDIN
    "$HOME/s/bin/sluice-cli" --install-desktop >/dev/null
    mkdir -p "$HOME/work/sluice"
    (cd "$HOME/work" && "$(script)")
    assert_contains "$(cat "$HOME/.local/state/sluice/launcher.log")" "from $HOME/.local/state/sluice"
}

test_autostart_window_minimized_and_off() {
    fake_tree "$HOME/s"
    local entry="$HOME/.config/autostart/sluice.desktop"
    "$HOME/s/bin/sluice-cli" --autostart minimized >/dev/null
    assert_contains "$(cat "$entry")" "Exec=$(script) --startup --minimized"
    assert_file "$(script)"
    "$HOME/s/bin/sluice-cli" --autostart window >/dev/null
    assert_contains "$(cat "$entry")" "Exec=$(script) --startup"
    assert_not_contains "$(cat "$entry")" "--minimized"
    "$HOME/s/bin/sluice-cli" --autostart off >/dev/null
    assert_no_file "$entry"
    if "$HOME/s/bin/sluice-cli" --autostart sometimes 2>/dev/null; then fail "an unknown mode must be refused"; fi
}

test_an_entry_from_the_python_window_is_brought_up_to_date_and_none_is_made_where_there_was_none() {
    fake_tree "$HOME/s"
    "$HOME/s/bin/sluice-cli" --refresh-desktop
    assert_no_file "$(apps)"
    mkdir -p "$(dirname "$(apps)")" "$(dirname "$(script)")" "$HOME/.config/autostart"
    printf '[Desktop Entry]\nName=Sluice\nExec=%s\n' "$(script)" > "$(apps)"
    printf '#!/bin/sh\n/old/.venv/bin/python -m sluice "$@"\n' > "$(script)"
    printf '[Desktop Entry]\nExec=%s --startup --minimized\n' "$(script)" > "$HOME/.config/autostart/sluice.desktop"
    "$HOME/s/bin/sluice-cli" --refresh-desktop
    assert_contains "$(cat "$(script)")" "'$HOME/s/bin/sluice' \"\$@\""
    assert_contains "$(cat "$(apps)")" "Actions=OnAir;MuteMic;"
    assert_file "$HOME/.local/share/icons/hicolor/256x256/apps/sluice.png"
    assert_contains "$(cat "$HOME/.config/autostart/sluice.desktop")" "--startup --minimized"
}

# (0.16.0-beta.12) sizes an older Sluice put there were left by an update, so the taskbar went on showing the old logo
test_an_update_takes_away_the_logos_of_sizes_no_longer_shipped() {
    fake_tree "$HOME/s"
    "$HOME/s/bin/sluice-cli" --install-desktop >/dev/null
    local icons="$HOME/.local/share/icons/hicolor" size
    for size in 16 24 48 64 128 512; do
        mkdir -p "$icons/${size}x${size}/apps"
        echo old > "$icons/${size}x${size}/apps/sluice.png"
        echo theirs > "$icons/${size}x${size}/apps/other.png"
    done
    "$HOME/s/bin/sluice-cli" --refresh-desktop
    for size in 16 24 48 64 128 512; do
        assert_no_file "$icons/${size}x${size}/apps/sluice.png"
        assert_file "$icons/${size}x${size}/apps/other.png"
    done
    assert_file "$icons/32x32/apps/sluice.png"
    assert_file "$icons/256x256/apps/sluice.png"
    assert_file "$icons/scalable/apps/sluice.svg"
}

test_the_package_entry_runs_the_system_command() {
    fake_tree "$HOME/s"
    local entry
    entry="$("$HOME/s/bin/sluice-cli" --print-desktop-entry /usr/bin/sluice)"
    assert_contains "$entry" "Exec=/usr/bin/sluice"$'\n'
    assert_contains "$entry" "Exec=/usr/bin/sluice --on-air"
}
