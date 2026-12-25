// SPDX-License-Identifier: GPL-3.0-or-later
//! Sluice in the desktop's applications menu, and starting it at login.
//!
//! Everything goes in your own folders, nothing needs root: the menu entry in ~/.local/share/applications, the icons in
//! ~/.local/share/icons, and a small start script in ~/.local/share/sluice (it keeps what went wrong in launcher.log,
//! because a menu entry has no terminal). The entry runs the `sluice` command beside this program.

use std::path::{Path, PathBuf};

pub const APP_ID: &str = "sluice";
/// The PNG icons Sluice ships beside its SVG (0.15.0-beta.29: two; a bold small one and a large one).
pub const PNG_SIZES: [u32; 2] = [32, 256];
/// Every size an older Sluice put in the menu, so uninstalling still takes them all away.
pub const OLD_PNG_SIZES: [u32; 8] = [16, 24, 32, 48, 64, 128, 256, 512];
pub const COMMAND_MARK: &str = "# Written by Sluice's install.sh";
pub const AUTOSTART_MODES: [&str; 3] = ["off", "window", "minimized"];
/// Keys the desktop can bind system-wide (KDE lists them under System Settings › Shortcuts › Sluice).
pub const GLOBAL_KEYS: [(&str, &str, &str, &str); 2] = [
    ("OnAir", "On Air panel", "--on-air", "Meta+Shift+O"),
    (
        "MuteMic",
        "Mute my microphone",
        "--mute-mic",
        "Meta+Shift+M",
    ),
];

use crate::paths::env_dir;

pub use crate::paths::home;

pub fn data_home() -> PathBuf {
    env_dir("XDG_DATA_HOME", ".local/share")
}

pub use crate::paths::config_home;

pub fn bin_home() -> PathBuf {
    env_dir("XDG_BIN_HOME", ".local/bin")
}

pub fn launcher_path() -> PathBuf {
    data_home()
        .join("applications")
        .join(format!("{APP_ID}.desktop"))
}

pub use crate::paths::autostart_path;

/// Sluice's own folder in your data folder: the program (install.sh puts it in program/) and the start script.
pub fn sluice_home() -> PathBuf {
    data_home().join("sluice")
}

pub fn script_path() -> PathBuf {
    sluice_home().join("sluice-launch")
}

pub fn icon_path() -> PathBuf {
    data_home().join(format!("icons/hicolor/scalable/apps/{APP_ID}.svg"))
}

pub fn png_icon_paths() -> Vec<PathBuf> {
    OLD_PNG_SIZES
        .iter()
        .map(|s| data_home().join(format!("icons/hicolor/{s}x{s}/apps/{APP_ID}.png")))
        .collect()
}

/// The `sluice` command install.sh writes in ~/.local/bin.
pub fn command_path() -> PathBuf {
    bin_home().join("sluice")
}

/// True when the `sluice` command there is the one install.sh wrote (another program's is never touched).
pub fn is_our_command(path: &Path) -> bool {
    std::fs::read(path)
        .map(|b| String::from_utf8_lossy(&b[..b.len().min(400)]).contains(COMMAND_MARK))
        .unwrap_or(false)
}

/// The `sluice` command beside this program (bin/sluice in the Sluice folder, /usr/bin/sluice from a package).
pub fn sluice_command() -> PathBuf {
    std::env::current_exe()
        .ok()
        .and_then(|exe| exe.canonicalize().ok())
        .and_then(|exe| exe.parent().map(|d| d.join("sluice")))
        .unwrap_or_else(|| PathBuf::from("sluice"))
}

/// One argument of a desktop-file Exec line (spaces, quotes and the characters the format reserves).
pub fn quote(arg: &str) -> String {
    if !arg.is_empty()
        && arg
            .chars()
            .all(|c| c.is_alphanumeric() || "-_./+:=@%,".contains(c))
    {
        return arg.to_string();
    }
    let escaped = arg
        .replace('\\', "\\\\")
        .replace('"', "\\\"")
        .replace('$', "\\$")
        .replace('`', "\\`")
        .replace('%', "%%");
    format!("\"{escaped}\"")
}

/// A shell word (single quotes).
fn sh_quote(arg: &str) -> String {
    format!("'{}'", arg.replace('\'', "'\\''"))
}

/// The script the menu entry and the login entry run: Sluice's own errors go to launcher.log, and a failed start shows a
/// desktop notification. At login it waits (up to 30 s) for PipeWire, which may still be starting.
pub fn script_text(command: &Path) -> String {
    format!(
        "#!/bin/sh\n\
         # Written by 'sluice --install-desktop'. Errors from starting Sluice from the menu end up in launcher.log.\n\
         dir=\"${{XDG_STATE_HOME:-$HOME/.local/state}}/sluice\"\n\
         mkdir -p \"$dir\"\n\
         log=\"$dir/launcher.log\"\n\
         cd \"$dir\" || cd /\n\
         if [ -f \"$log\" ] && [ \"$(wc -c < \"$log\")\" -gt 200000 ]; then : > \"$log\"; fi\n\
         echo \"--- $(date) starting ($*)\" >> \"$log\"\n\
         # At login PipeWire may still be starting: wait for it (up to 30 s) instead of falling back to demo mode.\n\
         if [ \"$1\" = \"--startup\" ]; then\n\
         \x20   for i in $(seq 1 30); do pactl info >/dev/null 2>&1 && break; sleep 1; done\n\
         fi\n\
         {} \"$@\" >> \"$log\" 2>&1\n\
         code=$?\n\
         if [ \"$code\" -ne 0 ]; then\n\
         \x20   echo \"sluice exited with code $code\" >> \"$log\"\n\
         \x20   command -v notify-send >/dev/null 2>&1 && notify-send -i sluice \"Sluice could not start\" \"Details: $log\"\n\
         fi\n\
         exit $code\n",
        sh_quote(&command.to_string_lossy())
    )
}

pub fn launcher_text(script: &Path) -> String {
    let exec = quote(&script.to_string_lossy());
    let mut text = format!(
        "[Desktop Entry]\n\
         Type=Application\n\
         Name=Sluice\n\
         GenericName=Audio Mixer\n\
         Comment=Virtual audio mixer for PipeWire: what you hear and what your stream gets, each with its own levels and mutes\n\
         Exec={exec}\n\
         Icon={APP_ID}\n\
         Terminal=false\n\
         Categories=AudioVideo;Audio;Mixer;\n\
         Keywords=audio;mixer;pipewire;stream;obs;microphone;effects;\n\
         StartupWMClass={APP_ID}\n\
         Actions=OnAir;MuteMic;\n"
    );
    for (id, name, flag, keys) in GLOBAL_KEYS {
        text.push_str(&format!(
            "\n[Desktop Action {id}]\nName={name}\nExec={exec} {flag}\nX-KDE-Shortcuts={keys}\n"
        ));
    }
    text
}

pub fn autostart_text(minimized: bool, script: &Path) -> String {
    format!(
        "[Desktop Entry]\n\
         Type=Application\n\
         Name=Sluice\n\
         Comment=Starts the Sluice audio mixer when you log in\n\
         Exec={}{}\n\
         Icon={APP_ID}\n\
         Terminal=false\n\
         X-GNOME-Autostart-enabled=true\n\
         X-GNOME-Autostart-Delay=3\n",
        quote(&script.to_string_lossy()),
        if minimized {
            " --startup --minimized"
        } else {
            " --startup"
        }
    )
}

/// The icons Sluice ships (in its data folder) and where the menu's copies go.
fn icon_pairs(data: &Path) -> Vec<(PathBuf, PathBuf)> {
    let mut pairs = vec![(data.join("sluice-launcher.svg"), icon_path())];
    for size in PNG_SIZES {
        let target = data_home().join(format!("icons/hicolor/{size}x{size}/apps/{APP_ID}.png"));
        pairs.push((data.join(format!("png/sluice-{size}.png")), target));
    }
    pairs
}

/// Icons of sizes Sluice no longer ships, left by an older one (0.16.0-beta.12). They were never taken away by an update, so the
/// desktop went on using them: a taskbar 48 or 64 pixels high showed the logo of 0.15.0-beta.28, three logos ago.
fn old_icons() -> Vec<PathBuf> {
    OLD_PNG_SIZES
        .iter()
        .filter(|s| !PNG_SIZES.contains(s))
        .map(|s| data_home().join(format!("icons/hicolor/{s}x{s}/apps/{APP_ID}.png")))
        .filter(|p| p.is_file())
        .collect()
}

fn write_script() -> std::io::Result<PathBuf> {
    use std::os::unix::fs::PermissionsExt;
    let script = script_path();
    std::fs::create_dir_all(sluice_home())?;
    std::fs::write(&script, script_text(&sluice_command()))?;
    std::fs::set_permissions(&script, std::fs::Permissions::from_mode(0o755))?;
    Ok(script)
}

/// Writes the menu entry, the start script and the icons. Returns the entry's path.
pub fn install(data: &Path) -> std::io::Result<PathBuf> {
    use std::os::unix::fs::PermissionsExt;
    for (source, target) in icon_pairs(data) {
        if source.is_file() {
            if let Some(dir) = target.parent() {
                std::fs::create_dir_all(dir)?;
            }
            std::fs::copy(&source, &target)?;
        }
    }
    for old in old_icons() {
        let _ = std::fs::remove_file(old);
    }
    let script = write_script()?;
    let launcher = launcher_path();
    if let Some(dir) = launcher.parent() {
        std::fs::create_dir_all(dir)?;
    }
    std::fs::write(&launcher, launcher_text(&script))?;
    std::fs::set_permissions(&launcher, std::fs::Permissions::from_mode(0o755))?;
    refresh_caches();
    Ok(launcher)
}

/// Takes the menu entry, the login entry, the start script and the icons away. True when anything was there.
pub fn uninstall() -> bool {
    let mut removed = false;
    let mut paths = vec![
        launcher_path(),
        autostart_path(),
        script_path(),
        icon_path(),
    ];
    paths.extend(png_icon_paths());
    for path in paths {
        if std::fs::remove_file(&path).is_ok() {
            removed = true;
        }
    }
    refresh_caches();
    removed
}

pub fn is_installed() -> bool {
    launcher_path().is_file()
}

/// "off", "window" or "minimized": what logging in does now.
pub use crate::paths::autostart_state;

pub fn set_autostart(mode: &str) -> Result<(), String> {
    if !AUTOSTART_MODES.contains(&mode) {
        return Err(format!(
            "--autostart takes one of: {}",
            AUTOSTART_MODES.join(", ")
        ));
    }
    let path = autostart_path();
    if mode == "off" {
        let _ = std::fs::remove_file(&path);
        return Ok(());
    }
    let script = write_script().map_err(|e| e.to_string())?;
    if let Some(dir) = path.parent() {
        std::fs::create_dir_all(dir).map_err(|e| e.to_string())?;
    }
    std::fs::write(&path, autostart_text(mode == "minimized", &script)).map_err(|e| e.to_string())
}

/// An entry written by an older Sluice is brought up to date (a start script that ran the Python window, no actions, old
/// icons). Nothing is made where there was nothing. Returns what was refreshed, for the log.
pub fn refresh(data: &Path) -> Vec<&'static str> {
    let mut done = vec![];
    if is_installed() {
        let script_ok = std::fs::read_to_string(script_path())
            .map(|t| t == script_text(&sluice_command()))
            .unwrap_or(false);
        let entry_ok = std::fs::read_to_string(launcher_path())
            .map(|t| t == launcher_text(&script_path()))
            .unwrap_or(false);
        let icons_ok = icon_pairs(data)
            .iter()
            .all(|(s, t)| !s.is_file() || std::fs::read(s).ok() == std::fs::read(t).ok());
        if !(script_ok && entry_ok && icons_ok && old_icons().is_empty()) && install(data).is_ok() {
            done.push("the applications-menu entry");
        }
    }
    let mode = autostart_state();
    if mode != "off" {
        let wanted = autostart_text(mode == "minimized", &script_path());
        if std::fs::read_to_string(autostart_path()).ok().as_deref() != Some(wanted.as_str())
            && set_autostart(mode).is_ok()
        {
            done.push("the start-at-login entry");
        }
    }
    done
}

/// The applications-menu entry a system package installed (the Arch package's), if any.
pub fn system_entry() -> Option<PathBuf> {
    let dirs = std::env::var("XDG_DATA_DIRS")
        .ok()
        .filter(|v| !v.is_empty())
        .unwrap_or_else(|| "/usr/local/share:/usr/share".into());
    dirs.split(':')
        .filter(|d| !d.is_empty())
        .map(|d| {
            Path::new(d)
                .join("applications")
                .join(format!("{APP_ID}.desktop"))
        })
        .find(|p| p.is_file())
}

/// What is wrong with the menu entry, if anything (its start script is gone, or runs a program that is gone).
pub fn launcher_problem() -> Option<String> {
    if !is_installed() {
        return None;
    }
    let Ok(text) = std::fs::read_to_string(script_path()) else {
        return Some(
            "the launcher's start script is missing; run: sluice --install-desktop".into(),
        );
    };
    for line in text.lines() {
        let line = line.trim();
        if let Some(rest) = line.strip_prefix('\'') {
            if let Some((program, _)) = rest.split_once('\'') {
                if !Path::new(program).is_file() {
                    return Some(format!(
                        "the launcher starts {program}, which no longer exists; run: sluice --install-desktop"
                    ));
                }
            }
        }
    }
    None
}

/// Asks the desktop to notice at once (optional: failing is harmless).
fn refresh_caches() {
    let apps = data_home().join("applications");
    let icons = data_home().join("icons/hicolor");
    for (tool, args) in [
        (
            "update-desktop-database",
            vec![apps.to_string_lossy().to_string()],
        ),
        (
            "gtk-update-icon-cache",
            vec![
                "-q".into(),
                "-t".into(),
                icons.to_string_lossy().to_string(),
            ],
        ),
        ("kbuildsycoca6", vec!["--noincremental".into()]),
    ] {
        if std::env::var_os("SLUICE_NO_DESKTOP_TOOLS").is_some() {
            return; // (the tests: never touch the real desktop's caches)
        }
        let _ = std::process::Command::new(tool)
            .args(args)
            .stdout(std::process::Stdio::null())
            .stderr(std::process::Stdio::null())
            .status();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn exec_arguments_are_quoted_as_desktop_files_want() {
        assert_eq!(quote("/home/me/x"), "/home/me/x");
        assert_eq!(quote("/home/my folder/x"), "\"/home/my folder/x\"");
        assert_eq!(quote("a$b%c\"d"), "\"a\\$b%%c\\\"d\"");
    }

    #[test]
    fn the_entry_has_the_global_actions_and_runs_the_script() {
        let text = launcher_text(Path::new("/h/.local/share/sluice/sluice-launch"));
        assert!(text.starts_with("[Desktop Entry]\n"));
        assert!(text.contains("Exec=/h/.local/share/sluice/sluice-launch\n"));
        assert!(text.contains("[Desktop Action OnAir]\nName=On Air panel\nExec=/h/.local/share/sluice/sluice-launch --on-air\nX-KDE-Shortcuts=Meta+Shift+O"));
        assert!(text.contains(
            "Exec=/h/.local/share/sluice/sluice-launch --mute-mic\nX-KDE-Shortcuts=Meta+Shift+M"
        ));
        assert!(text.contains("Actions=OnAir;MuteMic;"));
    }

    #[test]
    fn the_script_runs_the_command_and_waits_for_pipewire_at_login() {
        let text = script_text(Path::new("/opt/it's/bin/sluice"));
        assert!(text.contains("'/opt/it'\\''s/bin/sluice' \"$@\" >> \"$log\" 2>&1"));
        assert!(text.contains("pactl info"));
        assert!(!text.contains("python"));
    }

    #[test]
    fn autostart_says_minimized_when_asked() {
        assert!(autostart_text(true, Path::new("/s")).contains("Exec=/s --startup --minimized\n"));
        assert!(autostart_text(false, Path::new("/s")).contains("Exec=/s --startup\n"));
    }
}

/// The old Python environment (0.15.0-beta.19): copies installed before beta.17 still have <folder>/.venv (several hundred
/// MB of Python, PySide6 and numpy) that nothing uses any more; install.sh removed it, but updates did not. Taken away when
/// the window starts, after the `sluice` command an old install.sh wrote (which may start that Python) is pointed at this
/// copy's bin/sluice. Returns what was done, for the log.
pub fn retire_python(root: &Path, bin_dir: &Path) -> Vec<String> {
    let mut done = vec![];
    let venv = root.join(".venv");
    if !venv.is_dir() {
        return done;
    }
    let command_file = bin_dir.join("sluice");
    if let Ok(text) = std::fs::read_to_string(&command_file) {
        let ours = text.contains("Written by Sluice's install.sh");
        let wanted = command_text(&root.join("bin/sluice"));
        if ours && text != wanted {
            if std::fs::write(&command_file, &wanted).is_err() {
                return done; // (the old command still needs the old environment: leave both)
            }
            done.push(format!(
                "pointed {} at the new programs",
                command_file.display()
            ));
        }
    }
    let size = folder_size(&venv);
    if std::fs::remove_dir_all(&venv).is_ok() {
        let _ = std::fs::remove_dir_all(root.join("sluice.egg-info"));
        done.push(format!(
            "removed the old Python environment ({} MB)",
            size / 1_000_000
        ));
    }
    done
}

/// The `sluice` command install.sh writes (the same text, so the two agree).
pub fn command_text(sluice: &Path) -> String {
    format!(
        "#!/bin/sh\n# Written by Sluice's install.sh: starts Sluice from where it is installed. (Uninstalling removes it.)\nexec '{}' \"$@\"\n",
        sluice.display()
    )
}

fn folder_size(dir: &Path) -> u64 {
    let mut total = 0;
    let mut stack = vec![dir.to_path_buf()];
    while let Some(d) = stack.pop() {
        for entry in std::fs::read_dir(&d).into_iter().flatten().flatten() {
            match entry.file_type() {
                Ok(t) if t.is_dir() => stack.push(entry.path()),
                Ok(t) if t.is_file() => total += entry.metadata().map(|m| m.len()).unwrap_or(0),
                _ => {}
            }
        }
    }
    total
}

#[cfg(test)]
mod retire_tests {
    use super::*;

    fn temp(name: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!("sluice-retire-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        dir
    }

    #[test]
    fn the_old_environment_goes_and_the_old_command_is_pointed_at_the_new_programs() {
        let root = temp("root");
        let bin = temp("bin");
        std::fs::create_dir_all(root.join(".venv/lib")).unwrap();
        std::fs::write(root.join(".venv/lib/big"), vec![0u8; 2_000_000]).unwrap();
        std::fs::write(
            bin.join("sluice"),
            "#!/bin/sh\n# Written by Sluice's install.sh: old\nexec '/x/.venv/bin/python' -m sluice \"$@\"\n",
        )
        .unwrap();
        let done = retire_python(&root, &bin);
        assert!(!root.join(".venv").exists());
        assert_eq!(
            std::fs::read_to_string(bin.join("sluice")).unwrap(),
            command_text(&root.join("bin/sluice"))
        );
        assert_eq!(done.len(), 2, "{done:?}");
        assert!(done[1].contains("2 MB"), "{done:?}");
        // a second time: nothing left to do
        assert!(retire_python(&root, &bin).is_empty());
        let _ = std::fs::remove_dir_all(&root);
        let _ = std::fs::remove_dir_all(&bin);
    }

    #[test]
    fn someone_elses_sluice_command_is_left_alone() {
        let root = temp("root2");
        let bin = temp("bin2");
        std::fs::create_dir_all(root.join(".venv")).unwrap();
        std::fs::write(bin.join("sluice"), "#!/bin/sh\necho mine\n").unwrap();
        retire_python(&root, &bin);
        assert_eq!(
            std::fs::read_to_string(bin.join("sluice")).unwrap(),
            "#!/bin/sh\necho mine\n"
        );
        assert!(!root.join(".venv").exists());
        let _ = std::fs::remove_dir_all(&root);
        let _ = std::fs::remove_dir_all(&bin);
    }
}
