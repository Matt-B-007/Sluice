# SPDX-License-Identifier: GPL-3.0-or-later
"""0.15.0-beta.12: the Arch package, what a package-managed copy says about updates and its menu entry, and the documents
on the road to 1.0 (the README, the 1.0 checklist and the testers' guide)."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from sluice import __version__, diagnose, launcher, update_install

ROOT = Path(__file__).resolve().parent.parent
PKGBUILD = ROOT / "packaging" / "aur" / "PKGBUILD"


def _field(name: str) -> str:
    match = re.search(rf"^{name}=(.*)$", PKGBUILD.read_text(encoding="utf-8"), re.MULTILINE)
    assert match, name
    return match.group(1).strip().strip("'\"")


def _array(name: str) -> list:
    text = PKGBUILD.read_text(encoding="utf-8")
    match = re.search(rf"^{name}=\((.*?)\)", text, re.MULTILINE | re.DOTALL)
    assert match, name
    return re.findall(r"'([^']*)'", match.group(1))


# ------------------------------------------------------------------------------------------------- the Arch package
def test_the_arch_package_is_for_this_version():
    assert _field("_tag") == f"v{__version__}"
    assert _field("pkgver") == _pacman_version(__version__)
    assert _field("license") == "('GPL-3.0-or-later')" or "GPL-3.0-or-later" in _array("license")
    text = PKGBUILD.read_text(encoding="utf-8")
    # the release's own zip (tools/make-release.sh names it), from the project's releases page
    assert 'source=("sluice-$_tag.zip::$url/releases/download/$_tag/sluice-$_tag.zip")' in text
    assert _field("url") == "https://github.com/Matt-B-007/Sluice"


def test_the_arch_package_needs_what_sluice_needs():
    """Each of pyproject's dependencies, by its Arch name, and PipeWire."""
    depends = set(_array("depends"))
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    # (0.15.0-beta.13: pedalboard is no longer needed to run Sluice, so it is not in either list)
    arch_names = {"PySide6-Essentials": "pyside6", "numpy": "python-numpy", "cryptography": "python-cryptography"}
    assert "python-pedalboard" not in depends
    for python_name, arch_name in arch_names.items():
        assert f'"{python_name}' in pyproject
        assert arch_name in depends, arch_name
    block = pyproject.split("dependencies = [", 1)[1].split("]", 1)[0]
    named = {re.match(r'\s*"([A-Za-z0-9_-]+)', line).group(1) for line in block.splitlines() if re.match(r'\s*"', line)}
    assert named <= set(arch_names), f"a dependency with no Arch name here: {named - set(arch_names)}"
    assert {"pipewire", "wireplumber", "pipewire-pulse", "python"} <= depends
    assert {"rust", "python-maturin", "python-build", "python-installer"} <= set(_array("makedepends"))


def test_the_arch_package_builds_the_engine_and_installs_the_menu_entry():
    text = PKGBUILD.read_text(encoding="utf-8")
    assert "maturin build --release --locked --offline --auditwheel skip" in text  # (links to the system's PipeWire)
    assert "python -m build --wheel --no-isolation" in text and 'python -m installer --destdir="$pkgdir"' in text
    assert "/usr/share/applications/sluice.desktop" in text and "/usr/share/icons/hicolor/scalable/apps/sluice.svg" in text
    assert (ROOT / "sluice" / "data" / "sluice-launcher.svg").is_file()
    entry = launcher.launcher_text(script=Path("/usr/bin/sluice"))
    assert "Exec=/usr/bin/sluice\n" in entry and "Exec=/usr/bin/sluice --on-air" in entry
    assert (ROOT / "rust" / "sluice_dsp" / "Cargo.lock").is_file()  # (--locked)


def _pacman_version(version: str) -> str:
    """The same as tools/aur-update.sh's sed, run by bash (so the two cannot differ)."""
    script = (ROOT / "tools" / "aur-update.sh").read_text(encoding="utf-8")
    line = next(x for x in script.splitlines() if x.startswith('pkgver="$(printf'))
    command = line.replace('"$version"', f"'{version}'").split("=", 1)[1]
    return subprocess.run(["bash", "-c", f"echo {command}"], capture_output=True, text=True, check=True).stdout.strip()


@pytest.mark.parametrize(
    "version, expected",
    [("0.15.0-beta.12", "0.15.0beta12"), ("1.0.0-rc.1", "1.0.0rc1"), ("1.0.0", "1.0.0"), ("1.2.3", "1.2.3")],
)
def test_the_package_version_has_no_dashes_and_a_test_version_sorts_first(version, expected):
    assert _pacman_version(version) == expected
    assert "-" not in expected


def test_the_aur_script_says_what_it_needs():
    script = ROOT / "tools" / "aur-update.sh"
    usage = subprocess.run(["bash", str(script)], capture_output=True, text=True)
    assert usage.returncode == 2 and "Usage" in usage.stderr
    text = script.read_text(encoding="utf-8")
    assert "signing.verify" in text  # the checksum is used only with a good signature
    assert ".sha256.minisig" in text


# -------------------------------------------------------------------------------------- a copy the package installed
def test_a_package_installed_copy_says_to_update_with_the_package_manager():
    where = "/usr/lib/python3.14/site-packages/sluice/update_install.py"
    assert update_install.system_package(where)
    reason = update_install.unavailable_reason(None, where)
    assert "package manager" in reason and "yay -Syu" in reason
    # a copy from pip in a home folder keeps the message it had
    home = "/home/someone/.venv/lib/python3.14/site-packages/sluice/update_install.py"
    assert not update_install.system_package(home)
    assert "not installed from the release zip" in update_install.unavailable_reason(None, home)


def test_the_self_check_finds_the_packages_menu_entry(tmp_path, monkeypatch):
    home = tmp_path / "home"
    system = tmp_path / "usr" / "share"
    (system / "applications").mkdir(parents=True)
    monkeypatch.setenv("XDG_DATA_HOME", str(home / ".local" / "share"))
    monkeypatch.setenv("XDG_DATA_DIRS", str(system))
    assert launcher.system_entry() is None
    ok, text = diagnose._launcher()
    assert ok and "sluice --install-desktop" in text
    (system / "applications" / "sluice.desktop").write_text(launcher.launcher_text(script=Path("/usr/bin/sluice")))
    assert launcher.system_entry() == system / "applications" / "sluice.desktop"
    ok, text = diagnose._launcher()
    assert ok and "installed with Sluice's package" in text


# ---------------------------------------------------------------------------------------------------- the documents
def test_the_readme_is_short_and_its_links_and_pictures_are_there():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert readme.count("## What's new in ") == 1 and f"## What's new in {__version__}" in readme
    assert len(re.findall(r"^### In beta\.\d+", readme, re.MULTILINE)) <= 1  # (the rest is in the changelog)
    assert "yay -S sluice" in readme
    for target in re.findall(r"\]\(((?:docs/)?[A-Za-z0-9_./-]+\.(?:md|png))\)", readme):
        assert (ROOT / target).is_file(), target
    assert len(readme.splitlines()) < 900


def test_the_road_to_1_0_and_the_testers_guide():
    road = (ROOT / "docs" / "ROAD-TO-1.0.md").read_text(encoding="utf-8")
    for must in ("rc.1", "two weeks", "license", "Fedora", "X11", "AUR"):
        assert must.lower() in road.lower(), must
    assert "- [ ]" in road and "- [x]" in road
    testing = (ROOT / "docs" / "TESTING.md").read_text(encoding="utf-8")
    for must in ("yay -S sluice", "get.sh", "--beta", "Report a problem", "never** contains OBS's password", "private"):
        assert must in testing, must
    assert "Settings › Help & about › Uninstall" in testing
    publishing = (ROOT / "docs" / "PUBLISHING.md").read_text(encoding="utf-8")
    assert "tools/aur-update.sh" in publishing and "makepkg -si" in publishing
