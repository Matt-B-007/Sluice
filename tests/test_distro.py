# SPDX-License-Identifier: GPL-3.0-or-later

import pytest

from sluice import distro

RELEASES = {
    "cachyos": {"ID": "cachyos", "ID_LIKE": "arch"},
    "arch": {"ID": "arch"},
    "manjaro": {"ID": "manjaro", "ID_LIKE": "arch"},
    "ubuntu": {"ID": "ubuntu", "ID_LIKE": "debian"},
    "mint": {"ID": "linuxmint", "ID_LIKE": "ubuntu debian"},
    "pop": {"ID": "pop", "ID_LIKE": "ubuntu debian"},
    "debian": {"ID": "debian"},
    "fedora": {"ID": "fedora"},
    "nobara": {"ID": "nobara", "ID_LIKE": "rhel centos fedora"},
    "tumbleweed": {"ID": "opensuse-tumbleweed", "ID_LIKE": "opensuse suse"},
    "leap": {"ID": "opensuse-leap", "ID_LIKE": "suse opensuse"},
    "void": {"ID": "void"},
}


@pytest.mark.parametrize(
    "name,expected",
    [
        ("cachyos", "arch"),
        ("arch", "arch"),
        ("manjaro", "arch"),
        ("ubuntu", "debian"),
        ("mint", "debian"),
        ("pop", "debian"),
        ("debian", "debian"),
        ("fedora", "fedora"),
        ("nobara", "fedora"),
        ("tumbleweed", "suse"),
        ("leap", "suse"),
        ("void", "void"),
    ],
)
def test_families_are_recognised(name, expected):
    assert distro.family(RELEASES[name]) == expected


def test_unknown_systems_get_no_family_and_a_plain_hint():
    for info in ({"ID": "alpine"}, {"ID": "nixos"}, {"ID": "gentoo"}, {}):
        assert distro.family(info) is None
        assert (
            distro.install_hint(["pipewire"], info) == "Install the equivalent packages for your distribution (see the README)."
        )


def test_install_commands_use_each_distributions_own_names():
    # 0.15.0: no JACK library or pw-link any more; building the engine yourself needs PipeWire's development files
    assert distro.install_hint(["session"], RELEASES["cachyos"]) == "sudo pacman -S --needed wireplumber"
    assert distro.install_hint(["pulse", "pwdev"], RELEASES["ubuntu"]) == "sudo apt install pipewire-pulse libpipewire-0.3-dev"
    assert distro.install_hint(["pulse"], RELEASES["fedora"]) == "sudo dnf install pipewire-pulseaudio"
    assert distro.install_hint(["pwdev"], RELEASES["tumbleweed"]) == "sudo zypper install pipewire-devel"
    assert distro.packages_for(["xcb", "venv", "gl"], RELEASES["ubuntu"])[:2] == ["libxcb-cursor0", "python3-venv"]
    assert distro.packages_for(["pipewire", "pipewire"], RELEASES["arch"]) == ["pipewire"]  # no duplicates


def test_every_family_has_a_name_for_every_need_and_an_installer():
    needs = set(distro.PACKAGES["arch"])
    for fam in distro.PACKAGES:
        assert set(distro.PACKAGES[fam]) == needs
        assert fam in distro.INSTALLERS and fam in distro.FAMILY_NAMES


def test_os_release_is_parsed(tmp_path):
    path = tmp_path / "os-release"
    path.write_text('# comment\nNAME="Linux Mint"\nID=linuxmint\nID_LIKE="ubuntu debian"\nVERSION_ID=\'22\'\n')
    info = distro.read_os_release(str(path))
    assert info["ID"] == "linuxmint" and info["ID_LIKE"] == "ubuntu debian" and info["VERSION_ID"] == "22"
    assert distro.read_os_release(str(tmp_path / "missing")) == {}


# ------------------------------------------------------------------ the JACK library fix
def make_lib_dir(root, *parts, lib="libjack.so.0"):
    folder = root.joinpath(*parts)
    folder.mkdir(parents=True)
    (folder / lib).write_bytes(b"")
    return str(folder)


def test_cli_family_and_command(tmp_path, capsys):
    from sluice import distro

    f = tmp_path / "os-release"
    f.write_text('ID=ubuntu\nID_LIKE="debian"\n')
    assert distro.main(["--os-release", str(f), "family"]) == 0
    assert capsys.readouterr().out.strip() == "debian"
    assert distro.main(["--os-release", str(f), "command"]) == 0
    assert "apt install" in capsys.readouterr().out
    assert distro.main(["bogus"]) == 2
