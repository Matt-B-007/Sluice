// SPDX-License-Identifier: GPL-3.0-or-later
//! Where Sluice keeps things: the settings file, the log and its record of what it changed, the pictures and changelog it
//! carries, and the login entry. One copy for both programs (0.15.0-beta.22): the window and the command line
//! (rust/sluice_cli compiles this file too) each had their own, written slightly differently.

use std::path::PathBuf;

/// Your home folder: $HOME, or what the system has for you where that is not set (0.16.0-beta.14; it was the folder Sluice was
/// started in).
pub fn home() -> PathBuf {
    std::env::home_dir().unwrap_or_default()
}

/// An XDG folder: the variable when it is set and not empty, otherwise the usual place in your home folder.
pub fn env_dir(var: &str, fallback: &str) -> PathBuf {
    std::env::var(var)
        .ok()
        .filter(|v| !v.is_empty())
        .map(PathBuf::from)
        .unwrap_or_else(|| home().join(fallback))
}

/// ~/.config, or $XDG_CONFIG_HOME.
pub fn config_home() -> PathBuf {
    env_dir("XDG_CONFIG_HOME", ".config")
}

/// The settings file: ~/.config/sluice/config.json.
pub fn config_path() -> PathBuf {
    config_home().join("sluice").join("config.json")
}

/// The log and Sluice's record of what it changed: ~/.local/state/sluice.
pub fn state_dir() -> PathBuf {
    env_dir("XDG_STATE_HOME", ".local/state").join("sluice")
}

/// The login entry: ~/.config/autostart/sluice.desktop.
pub fn autostart_path() -> PathBuf {
    config_home().join("autostart").join("sluice.desktop")
}

/// What logging in does now: "off", "window" or "minimized".
pub fn autostart_state() -> &'static str {
    match std::fs::read_to_string(autostart_path()) {
        Ok(text) if text.contains("--minimized") => "minimized",
        Ok(_) => "window",
        Err(_) => "off",
    }
}

/// The pictures, the changelog and the rest Sluice carries (sluice/data), found from where the program is.
pub fn data_dir() -> PathBuf {
    if let Ok(dir) = std::env::var("SLUICE_DATA") {
        return PathBuf::from(dir);
    }
    let mut candidates = vec![];
    if let Ok(exe) = std::env::current_exe() {
        let exe = exe.canonicalize().unwrap_or(exe);
        if let Some(dir) = exe.parent() {
            candidates.push(dir.join("../share/sluice/data")); // installed by a package (/usr/bin, /usr/share/sluice)
            candidates.push(dir.join("../sluice/data")); // the Sluice folder: <folder>/bin/sluice-window
            candidates.push(dir.join("../../../../sluice/data")); // rust/<crate>/target/<profile>/ in the source tree
        }
    }
    candidates.push(PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../sluice/data"));
    candidates
        .into_iter()
        // (its fonts folder marks it: 0.16.0-beta.1, the look folder went with the three looks)
        .find(|d| d.join("fonts").is_dir())
        .map(|d| d.canonicalize().unwrap_or(d))
        .unwrap_or_default()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn an_xdg_folder_is_its_variable_or_the_usual_place() {
        // (a variable of the test's own: the others are read by tests running at the same time)
        std::env::set_var("SLUICE_TEST_XDG_DIR", "/tmp/somewhere");
        assert_eq!(
            env_dir("SLUICE_TEST_XDG_DIR", ".x"),
            PathBuf::from("/tmp/somewhere")
        );
        std::env::set_var("SLUICE_TEST_XDG_DIR", "");
        assert_eq!(env_dir("SLUICE_TEST_XDG_DIR", ".x"), home().join(".x"));
        std::env::remove_var("SLUICE_TEST_XDG_DIR");
        assert_eq!(env_dir("SLUICE_TEST_XDG_DIR", ".x"), home().join(".x"));
        assert!(config_path().ends_with("sluice/config.json"));
        assert!(autostart_path().ends_with("autostart/sluice.desktop"));
    }
}
