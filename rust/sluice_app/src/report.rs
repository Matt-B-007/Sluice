// SPDX-License-Identifier: GPL-3.0-or-later
//! The bug report (report.py in the Python window): what a beta tester sends when something goes wrong. It is shown in
//! full before it is saved, and cleaned first: your user name, computer name, home folder, serial numbers, addresses and
//! anything that looks like a password or token are replaced (the service's own rules, sluice_dsp::service::redact).
//! OBS's password is never in it: Sluice never keeps it.

use std::process::Command;

use serde_json::Value;

use crate::engine::Live;

fn run(cmd: &str, args: &[&str]) -> String {
    let child = Command::new(cmd)
        .args(args)
        .stdin(std::process::Stdio::null())
        .output();
    match child {
        Ok(out) => {
            let mut text = String::from_utf8_lossy(&out.stdout).into_owned();
            text.push_str(&String::from_utf8_lossy(&out.stderr));
            text.trim_end().to_string()
        }
        Err(_) => format!("({cmd} is not installed)"),
    }
}

fn section(title: &str, body: &str) -> String {
    format!("== {title}\n{}\n\n", body.trim_end())
}

fn os_name() -> String {
    std::fs::read_to_string("/etc/os-release")
        .unwrap_or_default()
        .lines()
        .find_map(|l| {
            l.strip_prefix("PRETTY_NAME=")
                .map(|v| v.trim_matches('"').to_string())
        })
        .unwrap_or_else(|| "unknown".into())
}

fn tail(path: &std::path::Path, lines: usize) -> String {
    let text = std::fs::read_to_string(path).unwrap_or_default();
    let all: Vec<&str> = text.lines().collect();
    all[all.len().saturating_sub(lines)..].join("\n")
}

/// The whole report, cleaned.
pub fn build(settings: &Value, live: &Live, qt_version: &str) -> String {
    let mut out = String::new();
    out.push_str(&format!(
        "Sluice bug report, {} UTC\n\n",
        crate::log::stamp()
    ));
    out.push_str(&section(
        "Sluice",
        &format!(
            "version {} (the Rust window, sluice-window {})",
            env!("SLUICE_VERSION"),
            env!("CARGO_PKG_VERSION")
        ),
    ));
    let env = |k: &str| std::env::var(k).unwrap_or_else(|_| "(not set)".into());
    out.push_str(&section(
        "System",
        &format!(
            "{}\nkernel {}\ndesktop {} ({})\nQt {}",
            os_name(),
            std::fs::read_to_string("/proc/sys/kernel/osrelease")
                .unwrap_or_default()
                .trim(),
            env("XDG_CURRENT_DESKTOP"),
            env("XDG_SESSION_TYPE"),
            qt_version
        ),
    ));
    let pw = run("pw-cli", &["info", "0"]);
    let pw_version: Vec<&str> = pw
        .lines()
        .filter(|l| l.contains("version") || l.contains("core.name"))
        .take(4)
        .collect();
    out.push_str(&section(
        "Audio",
        &format!(
            "{}\nWirePlumber: {}\n{}",
            pw_version.join("\n"),
            run("wireplumber", &["--version"])
                .lines()
                .next()
                .unwrap_or(""),
            run("pactl", &["info"])
        ),
    ));
    out.push_str(&section(
        "Sluice's audio",
        &format!(
            "running: {} ({})\n{} Hz, {} frames per block\ndropouts: {} ({} Sluice's own)\nload: {:.0}% of each block\nproblems: {}",
            live.running,
            live.status,
            live.sample_rate,
            live.blocksize,
            live.xruns,
            live.xruns_ours,
            live.load * 100.0,
            if live.errors.is_empty() { "none".to_string() } else { live.errors.join(" | ") }
        ),
    ));
    let mut channels = String::new();
    for c in settings
        .get("channels")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
    {
        let effects: Vec<String> = c["effects"]
            .as_array()
            .into_iter()
            .flatten()
            .map(|e| {
                format!(
                    "{}{}",
                    e["type"].as_str().unwrap_or("?"),
                    if e["bypass"].as_bool().unwrap_or(false) {
                        " (off)"
                    } else {
                        ""
                    }
                )
            })
            .collect();
        channels.push_str(&format!(
            "{}: {} device(s), {} app(s), own device {}, effects: {}\n",
            c["id"].as_str().unwrap_or("?"),
            c["devices"].as_array().map(|a| a.len()).unwrap_or(0),
            c["apps"].as_array().map(|a| a.len()).unwrap_or(0),
            c["separate_output"].as_bool().unwrap_or(false),
            if effects.is_empty() {
                "none".into()
            } else {
                effects.join(", ")
            }
        ));
    }
    out.push_str(&section(
        "Settings",
        &format!(
            "look {}, glass {}, buffer {} frames, update channel {}\n{}",
            settings["look"].as_str().unwrap_or("?"),
            settings["glass"],
            settings["buffer_frames"],
            settings["update_channel"].as_str().unwrap_or("?"),
            channels
        ),
    ));
    out.push_str(&section(
        "Sluice's devices and links",
        &sluice_links(&run("pw-link", &["-l"])),
    ));
    out.push_str(&section(
        "Log (the last 200 lines)",
        &tail(&crate::log::log_path(), 200),
    ));
    let home = std::env::var("HOME").unwrap_or_default();
    let user = std::env::var("USER").unwrap_or_default();
    let host = std::fs::read_to_string("/proc/sys/kernel/hostname")
        .unwrap_or_default()
        .trim()
        .to_string();
    sluice_dsp::service::redact::anonymize(&out, &home, &user, &host)
}

/// Only the links to and from Sluice (the rest of the audio graph is the person's own business).
fn sluice_links(text: &str) -> String {
    // a port of something else linked to Sluice keeps its name above the link (0.15.0-beta.19: the name was left out, so
    // "|<- sluice:out_monitor_L" stood under nothing and the report did not say it was your headphones)
    let mut out = Vec::new();
    let mut keep = false;
    let mut header: Option<&str> = None;
    for line in text.lines() {
        if !line.starts_with(' ') {
            keep = line.contains("sluice");
            header = Some(line);
            if keep {
                out.push(line.to_string());
            }
        } else if keep {
            out.push(line.to_string());
        } else if line.contains("sluice") {
            if let Some(h) = header.take() {
                out.push(h.to_string());
            }
            out.push(line.to_string());
        }
    }
    out.join("\n")
}

/// Saves the report in your home folder; returns where.
pub fn save(text: &str) -> Result<std::path::PathBuf, String> {
    let home = std::path::PathBuf::from(std::env::var("HOME").unwrap_or_default());
    let name = format!(
        "sluice-report-{}.txt",
        crate::log::stamp().replace([' ', ':'], "-")
    );
    let path = home.join(name);
    std::fs::write(&path, text).map_err(|e| e.to_string())?;
    Ok(path)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_sluices_links_are_kept() {
        let text = "alsa:out\n  |-> other:in\nsluice:out_monitor_L\n  |-> alsa:playback\nfirefox:out\n  |-> sluice_ch_browser:in\n";
        let kept = sluice_links(text);
        assert!(kept.contains("sluice:out_monitor_L"));
        assert!(kept.contains("sluice_ch_browser"));
        assert!(!kept.contains("other:in"));
        assert!(!kept.contains("alsa:out"));
        // (the app's port is named above its link into Sluice: no link stands under nothing)
        assert!(
            kept.contains("firefox:out\n  |-> sluice_ch_browser:in"),
            "{kept}"
        );
        assert!(!kept.starts_with(' '));
    }

    #[test]
    fn the_report_is_cleaned_of_your_name_and_home() {
        let settings: Value = serde_json::from_str(include_str!("demo.json")).unwrap();
        let report = build(&settings, &Live::default(), "6.4.2");
        let home = std::env::var("HOME").unwrap_or_default();
        if home.len() > 1 {
            assert!(!report.contains(&home), "the home folder is in the report");
        }
        assert!(report.contains("== Settings"));
        assert!(report.contains("mic:"));
    }
}
