#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# bin/sluice-distro: which family a distribution is, and the command that installs what Sluice needs (was test_distro.py).

osr() { printf '%s\n' "$@" > "$HOME/os-release"; echo "$HOME/os-release"; }
distro() { sh "$ROOT/bin/sluice-distro" --os-release "$1" "${@:2}"; }

test_families_are_known_by_their_id_or_what_they_are_like() {
    assert_eq "$(distro "$(osr ID=cachyos ID_LIKE=arch)" family)" arch
    assert_eq "$(distro "$(osr ID=manjaro)" family)" arch
    assert_eq "$(distro "$(osr ID=pop 'ID_LIKE="ubuntu debian"')" family)" debian
    assert_eq "$(distro "$(osr ID=nobara 'ID_LIKE="fedora"')" family)" fedora
    assert_eq "$(distro "$(osr 'ID="opensuse-tumbleweed"' 'ID_LIKE="opensuse suse"')" family)" suse
    assert_eq "$(distro "$(osr ID=void)" family)" void
    assert_eq "$(distro "$(osr ID=nixos)" family)" unknown
    assert_eq "$(distro "$HOME/no-such-file" family)" unknown
}

test_the_window_s_packages_on_each_family() {
    assert_eq "$(distro "$(osr ID=arch)" command qtquick)" "sudo pacman -S --needed qt6-declarative qt6-base"
    assert_contains "$(distro "$(osr ID=ubuntu)" command qtquick)" "sudo apt install qml6-module-qtquick qml6-module-qtquick-controls"
    assert_contains "$(distro "$(osr ID=ubuntu)" command qtquick)" "qml6-module-qt-labs-platform libqt6widgets6"
    assert_eq "$(distro "$(osr ID=fedora)" command qtquick)" "sudo dnf install qt6-qtdeclarative qt6-qtbase-gui"
    assert_eq "$(distro "$(osr ID=opensuse-leap)" command qtquick)" "sudo zypper install qt6-declarative-imports libQt6Widgets6"
    # (openSUSE calls them Mesa-libGL1 and Mesa-libEGL1: "libGL1" and "libEGL1" do not exist there, 0.15.0-beta.25)
    assert_eq "$(distro "$(osr ID=opensuse-tumbleweed)" packages gl)" "Mesa-libGL1 Mesa-libEGL1 libxkbcommon-x11-0 fontconfig"
}

test_everything_sluice_needs_is_listed_once_and_no_python() {
    local all
    all="$(distro "$(osr ID=ubuntu)" packages)"
    assert_contains "$all" "pipewire pipewire-pulse wireplumber pulseaudio-utils"
    assert_contains "$all" "qml6-module-qtquick"
    assert_not_contains "$all" "python"
    assert_eq "$(distro "$(osr ID=arch)" packages pipewire pipewire pulse)" "pipewire pipewire-pulse"
}

test_an_unknown_distribution_gets_a_sentence_not_a_command() {
    assert_eq "$(distro "$(osr ID=gentoo)" command qtquick)" "Install the equivalent packages for your distribution (see the README)."
    assert_eq "$(distro "$(osr ID=gentoo)" name)" "an unrecognised distribution"
    if distro "$(osr ID=arch)" frobnicate 2>/dev/null; then fail "an unknown question should fail"; fi
}

test_building_from_source_names_rust_and_the_development_files() {
    assert_eq "$(distro "$(osr ID=debian)" command rust clang pwdev qtdev)" \
        "sudo apt install cargo clang libpipewire-0.3-dev qt6-base-dev qt6-base-dev-tools qt6-declarative-dev"
}
