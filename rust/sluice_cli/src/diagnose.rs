// SPDX-License-Identifier: GPL-3.0-or-later
//! `sluice --diagnose` (and --self-test): checks every moving part and says what is missing, with the command that
//! installs it on your distribution (diagnose.py and setup_check.py in the Python window). Each line starts with
//! OK, FAIL (Sluice needs it), MISS (optional, missing) or -- (not checked here).

use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

use serde_json::Value;

use crate::desktop;

#[derive(Debug, Clone, PartialEq)]
pub enum Mark {
    Ok,
    Fail,
    Miss,
    NotChecked,
}

#[derive(Debug, Clone)]
pub struct Check {
    pub name: &'static str,
    pub mark: Mark,
    pub detail: String,
}

fn check(name: &'static str, mark: Mark, detail: impl Into<String>) -> Check {
    Check {
        name,
        mark,
        detail: detail.into(),
    }
}

/// The program beside this one (bin/<name>), or on the PATH from a package.
pub fn beside(name: &str) -> PathBuf {
    std::env::current_exe()
        .ok()
        .and_then(|e| e.canonicalize().ok())
        .and_then(|e| e.parent().map(|d| d.join(name)))
        .filter(|p| p.is_file())
        .unwrap_or_else(|| PathBuf::from(name))
}

fn run(program: &str, args: &[&str]) -> Option<String> {
    let out = Command::new(program)
        .args(args)
        .stdin(Stdio::null())
        .stderr(Stdio::null())
        .output()
        .ok()?;
    out.status
        .success()
        .then(|| String::from_utf8_lossy(&out.stdout).to_string())
}

/// The command that installs what is named on this distribution (bin/sluice-distro, the installer's list).
pub fn install_command(needs: &[&str]) -> String {
    let script = beside("sluice-distro");
    let mut args: Vec<String> = vec![];
    if let Ok(osr) = std::env::var("SLUICE_OS_RELEASE") {
        args.extend(["--os-release".into(), osr]);
    }
    args.push("command".into());
    args.extend(needs.iter().map(|s| s.to_string()));
    Command::new("sh")
        .arg(&script)
        .args(&args)
        .stderr(Stdio::null())
        .output()
        .ok()
        .filter(|o| o.status.success())
        .map(|o| String::from_utf8_lossy(&o.stdout).trim().to_string())
        .filter(|s| !s.is_empty())
        .unwrap_or_else(|| {
            "install the equivalent packages for your distribution (see the README)".into()
        })
}

/// Can the window start here? (Its program loads only when Qt 6's libraries are there.)
pub fn window_can_start() -> Result<(), String> {
    let window = beside("sluice-window");
    if !window.is_file() {
        return Err(format!(
            "the window program is missing ({}); install Sluice again",
            window.display()
        ));
    }
    match Command::new(&window)
        .arg("--can-start")
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::piped())
        .output()
    {
        Ok(o) if o.status.success() => Ok(()),
        Ok(o) => {
            let why = String::from_utf8_lossy(&o.stderr);
            let lib = why
                .split_whitespace()
                .find(|w| w.starts_with("lib") && w.contains(".so"))
                .map(|w| w.trim_end_matches(':').to_string());
            Err(match lib {
                Some(lib) => format!("Qt 6's libraries are missing ({lib} cannot be loaded)"),
                None => "it does not start (Qt 6's libraries are missing?)".into(),
            })
        }
        Err(e) => Err(format!("it cannot be run ({e})")),
    }
}

/// Sound cards that only play although a profile that also records is there: (card, active profile, better profile).
pub fn inputs_left_unused(cards_json: &str) -> Vec<(String, String, String)> {
    let Ok(Value::Array(cards)) = serde_json::from_str::<Value>(cards_json) else {
        return vec![];
    };
    let mut found = vec![];
    for card in cards {
        let profiles: Vec<(String, i64, i64, i64, bool)> = card["profiles"]
            .as_object()
            .map(|m| {
                m.iter()
                    .map(|(name, p)| {
                        (
                            name.clone(),
                            p["sinks"].as_i64().unwrap_or(0),
                            p["sources"].as_i64().unwrap_or(0),
                            p["priority"].as_i64().unwrap_or(0),
                            p["available"].as_bool().unwrap_or(true),
                        )
                    })
                    .collect()
            })
            .unwrap_or_default();
        let active_name = card["active_profile"].as_str().unwrap_or("");
        let Some(active) = profiles.iter().find(|p| p.0 == active_name) else {
            continue;
        };
        if active.0 == "off" || active.2 > 0 {
            continue;
        }
        let best = profiles
            .iter()
            .filter(|p| p.2 > 0 && p.1 >= active.1 && p.4 && p.0 != "off")
            .max_by_key(|p| (p.1, p.3));
        if let Some(best) = best {
            found.push((
                card["name"].as_str().unwrap_or("").to_string(),
                active.0.clone(),
                best.0.clone(),
            ));
        }
    }
    found
}

fn cards() -> Check {
    let Some(out) = run("pactl", &["-f", "json", "list", "cards"]) else {
        return check(
            "Sound card inputs",
            Mark::NotChecked,
            "not checked (pactl is not installed or not answering)",
        );
    };
    let found = inputs_left_unused(&out);
    if found.is_empty() {
        return check(
            "Sound card inputs",
            Mark::Ok,
            "no sound card has an unused input",
        );
    }
    let lines: Vec<String> = found
        .iter()
        .map(|(name, active, best)| {
            format!(
                "{name} is set to '{active}', which has no microphone input, but '{best}' is available. \
                 To turn the input on: pactl set-card-profile {name} {best}   (undo: pactl set-card-profile {name} {active})"
            )
        })
        .collect();
    check("Sound card inputs", Mark::Ok, lines.join("\n     "))
}

fn launcher() -> Check {
    let name = "Applications-menu launcher";
    if !desktop::is_installed() {
        return match desktop::system_entry() {
            Some(entry) => check(
                name,
                Mark::Ok,
                format!(
                    "in the applications menu (installed with Sluice's package: {})",
                    entry.display()
                ),
            ),
            None => check(
                name,
                Mark::Ok,
                "not in the applications menu (add it with: sluice --install-desktop)",
            ),
        };
    }
    match desktop::launcher_problem() {
        Some(problem) => check(name, Mark::Fail, problem),
        None => check(
            name,
            Mark::Ok,
            "in the applications menu; if clicking it does nothing, read ~/.local/state/sluice/launcher.log",
        ),
    }
}

fn desktop_name() -> String {
    std::env::var("XDG_CURRENT_DESKTOP")
        .unwrap_or_default()
        .to_uppercase()
}

fn has_library(name: &str) -> bool {
    run("ldconfig", &["-p"]).is_some_and(|out| out.contains(name))
        || [
            "/usr/lib",
            "/usr/lib64",
            "/usr/lib/x86_64-linux-gnu",
            "/usr/lib/aarch64-linux-gnu",
        ]
        .iter()
        .any(|d| Path::new(d).join(name).exists())
}

fn on_path(program: &str) -> bool {
    std::env::var_os("PATH")
        .is_some_and(|paths| std::env::split_paths(&paths).any(|d| d.join(program).is_file()))
}

/// Every check, in order.
pub fn run_checks() -> Vec<Check> {
    let mut out = vec![check(
        "Sluice",
        Mark::Ok,
        format!(
            "version {} ({})",
            env!("SLUICE_VERSION"),
            std::env::current_exe()
                .ok()
                .and_then(|e| e.canonicalize().ok())
                .and_then(|e| e.parent().map(|p| p.display().to_string()))
                .unwrap_or_default()
        ),
    )];
    out.push(match window_can_start() {
        Ok(()) => check("The window (Qt 6 Quick)", Mark::Ok, "can start"),
        Err(why) => check(
            "The window (Qt 6 Quick)",
            Mark::Fail,
            format!("{why}. To install: {}", install_command(&["qtquick"])),
        ),
    });
    out.push(
        match sluice_dsp::pw_control::ControlCore::new("Sluice check") {
            Ok(control) => {
                control.close();
                check("PipeWire", Mark::Ok, "running")
            }
            Err(e) => check(
                "PipeWire",
                Mark::Fail,
                format!(
                    "Sluice cannot connect to PipeWire ({e}). Install and start it: {}; then: systemctl --user enable --now pipewire pipewire-pulse wireplumber",
                    install_command(&["pipewire", "pulse", "session"])
                ),
            ),
        },
    );
    out.push(if run("wpctl", &["status"]).is_some() {
        check("WirePlumber", Mark::Ok, "running")
    } else {
        check(
            "WirePlumber",
            Mark::Fail,
            format!(
                "not running or not installed (it connects apps to devices). {}; then: systemctl --user enable --now wireplumber",
                install_command(&["session"])
            ),
        )
    });
    out.push(match run("pactl", &["info"]) {
        Some(info) if info.to_lowercase().contains("pipewire") => {
            check("PipeWire for your apps (pipewire-pulse)", Mark::Ok, "running")
        }
        Some(_) => check(
            "PipeWire for your apps (pipewire-pulse)",
            Mark::Fail,
            format!(
                "your apps talk to PulseAudio, not PipeWire. Install pipewire-pulse: {}",
                install_command(&["pulse"])
            ),
        ),
        None => check(
            "PipeWire for your apps (pipewire-pulse)",
            Mark::Fail,
            format!(
                "pactl does not answer (pipewire-pulse is not running, or pactl is not installed): {}",
                install_command(&["pulse", "pactl"])
            ),
        ),
    });
    out.push(cards());
    out.push(launcher());
    out.push(check(
        "Updates",
        Mark::Ok,
        "signature checking is built in (nothing else to install)",
    ));
    let desktop = desktop_name();
    let kde = desktop.contains("KDE");
    let wayland = std::env::var_os("WAYLAND_DISPLAY").is_some();
    out.push(if !(kde && wayland) {
        check("KDE layer-shell (LayerShellQt)", Mark::NotChecked, "optional, not used on this desktop")
    } else if has_library("libLayerShellQtInterface.so.6") {
        check("KDE layer-shell (LayerShellQt)", Mark::Ok, "installed")
    } else {
        check(
            "KDE layer-shell (LayerShellQt)",
            Mark::Miss,
            format!(
                "optional, missing: lets the On Air panel and the desktop widgets stay on top on Plasma. To install: {}",
                install_command(&["layershell"])
            ),
        )
    });
    out.push(if !kde {
        check("KDE kwriteconfig6 (KConfig)", Mark::NotChecked, "optional, not used on this desktop")
    } else if on_path("kwriteconfig6") {
        check("KDE kwriteconfig6 (KConfig)", Mark::Ok, "installed")
    } else {
        check(
            "KDE kwriteconfig6 (KConfig)",
            Mark::Miss,
            format!(
                "optional, missing: adds the KWin rule that keeps the widgets on top. To install: {}",
                install_command(&["kconfig"])
            ),
        )
    });
    out
}

pub fn format(checks: &[Check]) -> (String, bool) {
    let lines: Vec<String> = checks
        .iter()
        .map(|c| {
            let mark = match c.mark {
                Mark::Ok => "OK  ",
                Mark::Fail => "FAIL",
                Mark::Miss => "MISS",
                Mark::NotChecked => "--  ",
            };
            format!("{mark} {}: {}", c.name, c.detail)
        })
        .collect();
    (
        lines.join("\n"),
        checks.iter().all(|c| c.mark != Mark::Fail),
    )
}

/// `sluice --self-test --quick`: this copy starts, finds its pictures, reads the settings, and has its window (a few
/// seconds, no network, no audio). Returns what failed, or nothing.
pub fn quick(data: &Path, settings: &Path) -> Vec<String> {
    let mut failed = vec![];
    if !data.join("look").is_dir() || !data.join("png/sluice-256.png").is_file() {
        failed.push(format!(
            "Sluice's pictures are missing ({})",
            data.display()
        ));
    }
    if settings.is_file() {
        match std::fs::read_to_string(settings)
            .map_err(|e| e.to_string())
            .and_then(|t| serde_json::from_str::<Value>(&t).map_err(|e| e.to_string()))
        {
            Ok(Value::Object(_)) => {}
            Ok(_) => failed.push("the settings file is not a set of settings".into()),
            Err(e) => failed.push(format!("the settings file cannot be read ({e})")),
        }
    }
    if !beside("sluice-window").is_file() {
        failed.push("the window program is missing".into());
    }
    failed
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_card_that_only_plays_while_a_recording_profile_exists_is_found() {
        let cards = r#"[{"name":"alsa_card.usb","active_profile":"output:analog-stereo","profiles":{
            "output:analog-stereo":{"sinks":1,"sources":0,"priority":6500,"available":true},
            "output:analog-stereo+input:mono-fallback":{"sinks":1,"sources":1,"priority":6501,"available":true},
            "input:mono-fallback":{"sinks":0,"sources":1,"priority":1,"available":true},
            "off":{"sinks":0,"sources":0,"priority":0,"available":true}}},
          {"name":"alsa_card.ok","active_profile":"duplex","profiles":{"duplex":{"sinks":1,"sources":1,"priority":1}}}]"#;
        assert_eq!(
            inputs_left_unused(cards),
            vec![(
                "alsa_card.usb".to_string(),
                "output:analog-stereo".to_string(),
                "output:analog-stereo+input:mono-fallback".to_string()
            )]
        );
        assert!(inputs_left_unused("not json").is_empty());
    }

    #[test]
    fn a_failure_fails_and_a_missing_extra_does_not() {
        let (text, ok) = format(&[
            check("A", Mark::Ok, "fine"),
            check("B", Mark::Miss, "optional, missing: x"),
        ]);
        assert!(ok && text == "OK   A: fine\nMISS B: optional, missing: x");
        let (text, ok) = format(&[check("C", Mark::Fail, "broken")]);
        assert!(!ok && text == "FAIL C: broken");
    }
}
