# SPDX-License-Identifier: GPL-3.0-or-later
import os
from pathlib import Path
import subprocess
import sys

import pytest

from sluice import launcher


@pytest.fixture
def data_home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setattr(launcher.shutil, "which", lambda _name: None)  # never run update-desktop-database in tests
    return tmp_path / "share"


def _with_project_on_path() -> dict:
    """The launch script leaves the start folder, so a Sluice that is only importable from a source checkout (as in
    these tests) needs saying where it is. A real install does not."""
    root = str(Path(launcher.__file__).resolve().parents[1])
    return {**os.environ, "PYTHONPATH": root + os.pathsep + os.environ.get("PYTHONPATH", "")}


def test_launcher_text_is_a_valid_desktop_entry():
    text = launcher.launcher_text("/home/me/sluice/.venv/bin/python")
    # 0.15.0-beta.10: the entry has two actions after its main part (for system-wide shortcuts), each with its own Name and
    # Exec: the main part is read by itself
    main, _, actions = text.partition("\n[Desktop Action ")
    lines = dict(line.split("=", 1) for line in main.strip().splitlines() if "=" in line)
    assert lines["Actions"] == "OnAir;MuteMic;"
    assert "Exec=/home/me/sluice/.venv/bin/python -m sluice --on-air\n" in text
    assert "Exec=/home/me/sluice/.venv/bin/python -m sluice --mute-mic\n" in text
    assert "X-KDE-Shortcuts=Meta+Shift+O\n" in text and "X-KDE-Shortcuts=Meta+Shift+M\n" in text
    assert "Ctrl" not in actions  # (taken system-wide, Ctrl+M would stop working in every other program)
    assert text.startswith("[Desktop Entry]\n")
    assert lines["Type"] == "Application" and lines["Name"] == "Sluice" and lines["Terminal"] == "false"
    assert lines["Exec"] == "/home/me/sluice/.venv/bin/python -m sluice"
    with_script = launcher.launcher_text("/home/me/sluice/.venv/bin/python", Path("/home/me/.local/share/sluice/sluice-launch"))
    assert "Exec=/home/me/.local/share/sluice/sluice-launch\n" in with_script
    assert lines["Icon"] == "sluice" and lines["StartupWMClass"] == "sluice"
    assert lines["Categories"].endswith(";") and "Audio" in lines["Categories"]


def test_exec_quotes_paths_with_spaces_and_reserved_characters():
    assert launcher._quote("/usr/bin/python3") == "/usr/bin/python3"
    assert launcher._quote("/home/my user/venv/bin/python") == '"/home/my user/venv/bin/python"'
    assert launcher._quote('/a"b$c`d%e') == '"/a\\"b\\$c\\`d%%e"'
    assert 'Exec="/home/my user/v/bin/python" -m sluice' in launcher.launcher_text("/home/my user/v/bin/python")


def test_install_writes_the_launcher_and_icon_and_uninstall_removes_them(data_home):
    assert not launcher.is_installed()
    installed = launcher.install("/x/python")
    assert installed == data_home / "applications" / "sluice.desktop" and launcher.is_installed()
    assert os.access(installed, os.X_OK)
    icon = data_home / "icons" / "hicolor" / "scalable" / "apps" / "sluice.svg"
    assert icon.read_text().lstrip().startswith("<svg") and "Sluice" in icon.read_text()
    for path in launcher.png_icon_paths():  # PNG sizes too, for desktops that ignore SVG
        assert path.is_file() and path.read_bytes().startswith(b"\x89PNG")
    assert len(launcher.png_icon_paths()) == 8
    launcher.install("/y/python")  # again: just rewrites
    assert "/y/python -m sluice" in launcher.script_path().read_text()
    assert os.access(launcher.script_path(), os.X_OK) and "launcher.log" in launcher.script_path().read_text()
    assert str(launcher.script_path()) in installed.read_text()
    assert "no longer exists" in launcher.launcher_problem()  # /y/python is not a real file
    launcher.install(sys.executable)
    assert launcher.launcher_problem() is None
    assert launcher.uninstall() is True and not installed.exists() and not icon.exists()
    assert not any(path.exists() for path in launcher.png_icon_paths())
    assert launcher.uninstall() is False


def test_the_bundled_icons_ship_with_the_package():
    assert launcher.bundled_icon().is_file()
    assert all(launcher.bundled_png(size).is_file() for size in launcher.PNG_SIZES)


def test_command_line_installs_and_removes(tmp_path):
    env = {
        **os.environ,
        "XDG_DATA_HOME": str(tmp_path / "share"),
        "XDG_STATE_HOME": str(tmp_path / "s"),
        "XDG_CONFIG_HOME": str(tmp_path / "c"),
        "PATH": "/nonexistent:" + os.defpath,
        "QT_QPA_PLATFORM": "offscreen",
    }

    def run(*args):
        return subprocess.run([sys.executable, "-m", "sluice", *args], env=env, capture_output=True, text=True, timeout=60)

    first = run("--install-desktop")
    assert first.returncode == 0 and "applications menu" in first.stdout
    desktop_file = tmp_path / "share" / "applications" / "sluice.desktop"
    assert desktop_file.is_file() and "sluice-launch" in desktop_file.read_text()
    assert sys.executable in (tmp_path / "share" / "sluice" / "sluice-launch").read_text()
    assert run("--uninstall-desktop").stdout.startswith("Removed Sluice")
    assert not desktop_file.exists()
    assert "was not in" in run("--uninstall-desktop").stdout


def test_the_launch_script_really_starts_sluice_and_logs(tmp_path, data_home, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    launcher.install(sys.executable)
    result = subprocess.run(
        [str(launcher.script_path()), "--version"], capture_output=True, text=True, timeout=60, env=_with_project_on_path()
    )
    assert result.returncode == 0
    log = (tmp_path / "state" / "sluice" / "launcher.log").read_text()
    assert "starting (--version)" in log and "sluice " in log


def test_autostart_modes(data_home, monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    assert launcher.autostart_state() == "off"
    launcher.set_autostart("window", sys.executable)
    text = launcher.autostart_path().read_text()
    assert "--startup" in text and "--minimized" not in text and "X-GNOME-Autostart-enabled=true" in text
    assert launcher.autostart_state() == "window" and os.access(launcher.script_path(), os.X_OK)
    launcher.set_autostart("minimized", sys.executable)
    assert launcher.autostart_state() == "minimized" and "--startup --minimized" in launcher.autostart_path().read_text()
    launcher.set_autostart("off")
    assert launcher.autostart_state() == "off" and not launcher.autostart_path().exists()
    launcher.set_autostart("window", sys.executable)
    launcher.uninstall()  # removing the launcher also removes the autostart entry
    assert launcher.autostart_state() == "off"
    with pytest.raises(ValueError):
        launcher.set_autostart("sometimes")


def test_the_launch_script_reports_failure_and_waits_only_at_startup(tmp_path, data_home, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    launcher.install("/bin/false")  # a "Python" that always fails
    result = subprocess.run([str(launcher.script_path()), "--minimized"], capture_output=True, text=True, timeout=30)
    assert result.returncode == 1
    assert "exited with code 1" in (tmp_path / "state" / "sluice" / "launcher.log").read_text()


def test_the_launch_script_is_not_fooled_by_a_folder_named_sluice_in_the_start_folder(tmp_path, data_home, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    (tmp_path / "home" / "sluice" / "sluice").mkdir(parents=True)  # like ~/sluice (the project) with no __init__ in it
    launcher.install(sys.executable)
    text = launcher.script_path().read_text()
    assert text.index('cd "$dir"') < text.index("-m sluice")  # leaves the start folder before starting Python
    result = subprocess.run(
        [str(launcher.script_path()), "--version"],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=tmp_path / "home",
        env=_with_project_on_path(),
    )
    assert result.returncode == 0
