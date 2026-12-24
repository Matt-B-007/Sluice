#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# bin/sluice-distro: whether this is CachyOS, and the command that installs what Sluice needs. (0.16.0-beta.10: CachyOS only.)

osr() { printf '%s\n' "$@" > "$HOME/os-release"; echo "$HOME/os-release"; }
distro() { sh "$ROOT/bin/sluice-distro" --os-release "$1" "${@:2}"; }

test_cachyos_is_known_and_other_systems_are_not_supported() {
    assert_eq "$(distro "$(osr ID=cachyos ID_LIKE=arch)" family)" cachyos
    assert_eq "$(distro "$(osr 'ID="cachyos"' 'ID_LIKE="arch"')" name)" "CachyOS"
    assert_eq "$(distro "$(osr ID=arch)" family)" arch
    assert_eq "$(distro "$(osr ID=endeavouros ID_LIKE=arch)" family)" arch
    assert_contains "$(distro "$(osr ID=arch)" name)" "not supported"
    assert_eq "$(distro "$(osr ID=fedora)" family)" unknown
    assert_contains "$(distro "$(osr ID=ubuntu 'ID_LIKE="debian"')" name)" "not supported"
    assert_eq "$(distro "$HOME/no-such-file" family)" unknown
}

test_the_packages() {
    assert_eq "$(distro "$(osr ID=cachyos)" command qtquick)" "sudo pacman -S --needed qt6-declarative qt6-base"
    assert_eq "$(distro "$(osr ID=cachyos)" packages)" \
        "pipewire pipewire-pulse wireplumber libpulse xcb-util-cursor qt6-declarative qt6-base"
    assert_eq "$(distro "$(osr ID=cachyos)" packages pipewire pipewire pulse)" "pipewire pipewire-pulse"
}

test_another_system_gets_a_sentence_not_a_command() {
    assert_contains "$(distro "$(osr ID=gentoo)" command qtquick)" "only for CachyOS"
    assert_eq "$(distro "$(osr ID=gentoo)" packages qtquick)" ""
    if distro "$(osr ID=cachyos)" frobnicate 2>/dev/null; then fail "an unknown question should fail"; fi
}

test_building_from_source_names_rust_and_the_development_files() {
    assert_eq "$(distro "$(osr ID=cachyos)" command rust clang pwdev qtdev)" \
        "sudo pacman -S --needed rust clang pipewire qt6-base qt6-declarative"
}
