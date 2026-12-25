// SPDX-License-Identifier: GPL-3.0-or-later
//! Looking after Sluice: the bug report, updates, What's new, your settings' backups and files, logging in and removing Sluice.
//! (A part of mixer.rs, in a file of its own since 0.15.0-beta.22.)

use super::*;

/// What the updater found or did, for the window: {"state": "checking"|"none"|"available"|"downloading"|"ready"|"error",
/// "version", "message", "can_install", "previous"}.
pub(super) static UPDATE: std::sync::Mutex<Option<Value>> = std::sync::Mutex::new(None);

/// Counts the updater's news, so the pulse knows when to tell the window.
pub(super) static UPDATE_NEWS: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);

pub(super) fn set_update(v: Value) {
    if let Ok(mut u) = UPDATE.lock() {
        *u = Some(v);
    }
    UPDATE_NEWS.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
}

/// The first version's section of a changelog: from its "## " heading to the next one, without the parts written for
/// developers (0.15.0-beta.29: What's new showed the tests and the scripts too). Those start with a bold heading such as
/// "**Tests**" or "**Under the hood**".
pub(super) fn changelog_section(text: &str) -> String {
    const FOR_DEVELOPERS: [&str; 5] = [
        "**Tests",
        "**Under the hood",
        "**For developers",
        "**Code",
        "**Checks",
    ];
    let mut out = Vec::new();
    let mut skipping = false;
    for line in text.lines() {
        if line.starts_with("## ") {
            if !out.is_empty() {
                break;
            }
            out.push(line.to_string());
        } else if !out.is_empty() {
            if line.starts_with("**") {
                skipping = FOR_DEVELOPERS.iter().any(|h| line.starts_with(h));
            }
            if !skipping {
                out.push(line.to_string());
            }
        }
    }
    out.join("\n").trim().to_string()
}

/// What's new, for you (0.16.0-beta.3): the changelog's section up to its notes for developers ("**Tests changed",
/// "**For developers"), with "<" and ">" written so Markdown shows them: a "<name>" in it was taken for a tag, and every
/// line after it showed as an empty bullet.
pub(super) fn whats_new_text(section: &str) -> String {
    let mut out: Vec<String> = vec![];
    for line in section.lines() {
        let t = line.trim_start();
        if t.starts_with("**Tests changed") || t.starts_with("**For developers") {
            break;
        }
        // (not inside `code`, where Markdown shows the text as it is)
        let escaped: Vec<String> = line
            .split('`')
            .enumerate()
            .map(|(i, part)| {
                if i % 2 == 1 {
                    part.to_string()
                } else {
                    part.replace('&', "&amp;")
                        .replace('<', "&lt;")
                        .replace('>', "&gt;")
                }
            })
            .collect();
        out.push(escaped.join("`"));
    }
    while out.last().is_some_and(|l| l.trim().is_empty()) {
        out.pop();
    }
    out.join("\n")
}

/// What's new in short (0.16.0-beta.13): the section up to its first heading of its own ("**The window**" on a line alone),
/// when there are points before it; else all of it.
pub(super) fn whats_new_in_short(text: &str) -> String {
    let heading = |l: &str| l.len() > 4 && l.starts_with("**") && l.ends_with("**");
    let mut points = false;
    let mut out: Vec<&str> = vec![];
    for line in text.lines() {
        if points && heading(line) {
            return out.join("\n").trim_end().to_string();
        }
        points |= line.starts_with("- ");
        out.push(line);
    }
    text.to_string()
}

/// What the demo may run of the command line: what only looks (0.16.0-beta.2).
fn demo_may_run(args: &[String]) -> bool {
    args.iter().any(|a| a == "--dry-run")
        || matches!(
            args.first().map(String::as_str),
            Some("--diagnose" | "--version" | "--help" | "--autostart-state")
        )
}

impl qobject::Mixer {
    pub fn report_text(&self, extra: &QString) -> QString {
        extern "C" {
            fn sluice_qt_version() -> *const std::os::raw::c_char;
            fn sluice_graphics_info() -> *const std::os::raw::c_char;
            fn sluice_window_problems() -> *const std::os::raw::c_char;
        }
        let qt = unsafe { std::ffi::CStr::from_ptr(sluice_qt_version()) }
            .to_string_lossy()
            .into_owned();
        let live = ENGINE
            .lock()
            .ok()
            .and_then(|e| e.as_ref().map(|e| e.live()))
            .unwrap_or_default();
        let obs: Option<Value> = OBS
            .lock()
            .ok()
            .and_then(|o| o.as_ref().map(|o| o.state().to_json()));
        // (whether you hear Broadcast is not saved, so the report is told: 0.15.0-beta.22)
        let mut settings = self.rust().data.clone();
        settings["hear_broadcast"] =
            Value::from(HEAR_BROADCAST.load(std::sync::atomic::Ordering::Relaxed));
        // what only the window knows (0.15.0-beta.23: each says "none" out loud rather than being left out)
        let graphics = format!(
            "{}\n{}",
            unsafe { std::ffi::CStr::from_ptr(sluice_graphics_info()) }.to_string_lossy(),
            crate::report::graphics_cards()
        );
        // (desktop widgets and MIDI controllers went in 0.15.0-beta.29)
        // (0.16.0-beta.2) the window's own section, its last problems (QML errors), whether this is the demo and how the
        // last Hear myself went
        let hear = super::effects::HEAR_LAST
            .lock()
            .map(|l| l.clone())
            .ok()
            .filter(|l| !l.is_empty())
            .unwrap_or_else(|| "not used since Sluice started".into());
        let mut own = String::from(extra).trim().to_string();
        own.push_str(&format!(
            "\n{}\nplay back 5 s: {hear}",
            if *self.demo() {
                "THIS IS THE DEMO: the levels, channels and voice above are the demo's, not yours"
            } else {
                "not the demo"
            }
        ));
        let problems = unsafe { std::ffi::CStr::from_ptr(sluice_window_problems()) }
            .to_string_lossy()
            .into_owned();
        let window = [
            ("The window".to_string(), own.trim().to_string()),
            (
                "Window problems (the last 20)".to_string(),
                problems.trim().to_string(),
            ),
            ("Window and graphics".to_string(), graphics),
        ];
        let text = crate::report::build(&settings, &live, &qt, obs.as_ref(), &window);
        QString::from(text.as_str())
    }

    pub fn save_report(&self, text: &QString) -> QString {
        match crate::report::save(&String::from(text)) {
            Ok(path) => QString::from(format!("Saved as {}", path.display()).as_str()),
            Err(e) => QString::from(format!("Could not save it: {e}").as_str()),
        }
    }

    pub fn check_for_update(&self, download: bool) {
        self.check(download, false)
    }

    pub fn check_daily(&self, download: bool) {
        self.check(download, true)
    }

    pub fn update_state(&self) -> QString {
        let v = UPDATE
            .lock()
            .ok()
            .and_then(|u| u.clone())
            .unwrap_or(Value::Null);
        QString::from(
            if v.is_null() {
                String::new()
            } else {
                v.to_string()
            }
            .as_str(),
        )
    }

    pub fn start_note(&self) -> QString {
        let said = START_NOTE
            .lock()
            .map(|mut n| std::mem::take(&mut *n))
            .unwrap_or_default();
        QString::from(said.as_str())
    }

    pub fn go_back(mut self: Pin<&mut Self>) -> QString {
        // (0.16.0-beta.2) the demo changes nothing of your real Sluice
        if *self.as_ref().demo() {
            return QString::from("The demo changes nothing: start Sluice without --demo to go back to the version before.");
        }
        match crate::update::install_root().and_then(|root| crate::update::rollback(&root)) {
            Ok(v) => {
                // (0.16.0-beta.12) the version you left is passed over by the daily look, as if you had pressed Skip: with
                // Updates on "By themselves" it was downloaded again fifteen seconds later and went in at the next start
                self.as_mut().rust_mut().data["skipped_version"] =
                    Value::from(env!("SLUICE_VERSION"));
                self.publish(true);
                QString::from(
                    format!("Went back to Sluice {v}. Start Sluice again to use it.").as_str(),
                )
            }
            Err(e) => QString::from(e.as_str()),
        }
    }

    pub fn restart(&self) {
        RESTART.store(true, std::sync::atomic::Ordering::Relaxed);
        QUIT.store(true, std::sync::atomic::Ordering::Relaxed);
    }

    /// What's new in this version: the few things you will notice, or `all` of them.
    pub fn whats_new(&self, all: bool) -> QString {
        let path = std::path::PathBuf::from(&start().data_dir).join("CHANGELOG.md");
        let text = std::fs::read_to_string(path).unwrap_or_default();
        let section = whats_new_text(&changelog_section(&text));
        if all {
            QString::from(section.as_str())
        } else {
            QString::from(whats_new_in_short(&section).as_str())
        }
    }

    pub fn mark_glitch(&self) -> QString {
        let live = ENGINE
            .lock()
            .ok()
            .and_then(|e| e.as_ref().map(|e| e.live()))
            .unwrap_or_default();
        crate::note!(
            "sluice: GLITCH heard (marked by you): dropouts {} ({} Sluice's), load {:.0}%, buffer {} at {} Hz, status {}",
            live.xruns,
            live.xruns_ours,
            live.load * 100.0,
            live.blocksize,
            live.sample_rate,
            live.status
        );
        QString::from(
            "Marked in the log. If it happens again, Settings › Help › Report a problem includes these marks.",
        )
    }

    pub fn reset_settings(mut self: Pin<&mut Self>) -> QString {
        if *self.as_ref().demo() {
            // (0.15.0-beta.29) settings that could not be read show the demo: a reset there writes fresh ones, keeping
            // the damaged file aside, for the next start
            if self.as_ref().problem().is_empty() {
                return QString::from(
                    "The demo uses no saved settings, so there is nothing to reset.",
                );
            }
            let config = config_path();
            let _ = std::fs::rename(&config, config.with_file_name("config.unreadable.json"));
            return match std::fs::write(&config, super::FRESH) {
                Ok(()) => QString::from("Done: fresh settings are saved. Quit Sluice and open it again to use them (the damaged file is kept as config.unreadable.json)."),
                Err(e) => QString::from(format!("Fresh settings could not be saved ({e}).").as_str()),
            };
        }
        let config = config_path();
        let now = sluice_dsp::service::settings::now_seconds();
        if let Err(e) = sluice_dsp::service::settings::backup_as(&config, "reset", now) {
            return QString::from(
                format!("Your settings could not be kept aside ({e}), so nothing was reset.")
                    .as_str(),
            );
        }
        let fresh: Value = serde_json::from_str(super::FRESH).unwrap_or(Value::Null);
        let keep = ["hints_seen", "notified_version"];
        let mut fresh = fresh;
        for k in keep {
            if let Some(v) = self.as_ref().rust().data.get(k).cloned() {
                fresh[k] = if k == "hints_seen" {
                    crate::edit::hints_after_reset(&v)
                } else {
                    v
                };
            }
        }
        self.as_mut().rust_mut().data = fresh;
        self.as_mut().publish(true);
        crate::note!("sluice: settings reset to the defaults (yours are kept with the backups)");
        QString::from("Done: every setting is back to how a fresh Sluice starts. Your previous ones are kept: Earlier settings lists them as “before reset”.")
    }

    pub fn folder(&self, kind: &QString) -> QString {
        let dir = match kind.to_string().as_str() {
            "logs" => crate::log::state_dir(),
            _ => config_path()
                .parent()
                .map(PathBuf::from)
                .unwrap_or_default(),
        };
        let _ = std::fs::create_dir_all(&dir);
        QString::from(format!("file://{}", dir.display()).as_str())
    }

    pub fn export_settings(&self, path: &QString) -> QString {
        let path = local_path(&path.to_string());
        if path.as_os_str().is_empty() {
            return QString::from("No file was chosen.");
        }
        QString::from(
            match serde_json::to_string_pretty(&self.rust().data)
                .map_err(std::io::Error::other)
                .and_then(|text| write_whole(&path, &text))
            {
                Ok(()) => format!("Your settings are saved in {}.", path.display()),
                Err(e) => format!("The settings could not be written there ({e})."),
            }
            .as_str(),
        )
    }

    pub fn import_settings(mut self: Pin<&mut Self>, path: &QString) -> QString {
        let path = local_path(&path.to_string());
        let message = match read_settings_file(&path, self.as_ref().rust().data["version"].as_i64())
        {
            Err(e) => e,
            Ok(data) if *self.as_ref().demo() => {
                let _ = data;
                "The demo uses no saved settings, so nothing was imported.".to_string()
            }
            Ok(mut data) => {
                let config = config_path();
                let now = sluice_dsp::service::settings::now_seconds();
                // (0.16.0-beta.12: as Start over does. It went on, and said that yours were kept)
                if let Err(e) = sluice_dsp::service::settings::backup_as(&config, "import", now) {
                    return QString::from(
                        format!(
                            "Your settings could not be kept aside ({e}), so nothing was imported."
                        )
                        .as_str(),
                    );
                }
                bring_up_to_date(&mut data, &Self::presets_file());
                self.as_mut().rust_mut().data = data;
                self.as_mut().publish(true);
                crate::note!("sluice: settings taken from {}", path.display());
                "Done: Sluice uses these settings now. Your previous ones are kept: Earlier settings lists them as “before import”.".to_string()
            }
        };
        QString::from(message.as_str())
    }

    pub fn backups(&self) -> QString {
        let list: Vec<Value> = sluice_dsp::service::settings::list_backups(&config_path())
            .into_iter()
            .map(|p| serde_json::json!({"path": p.to_string_lossy(), "label": backup_label(&p)}))
            .collect();
        QString::from(Value::from(list).to_string().as_str())
    }

    pub fn cli(&self, args_json: &QString) -> QString {
        let args: Vec<String> = serde_json::from_str(&args_json.to_string()).unwrap_or_default();
        // (0.16.0-beta.2) the demo only looks: Start when I log in, uninstalling and the like changed the real Sluice
        if *self.demo() && !demo_may_run(&args) {
            return QString::from(
                "The demo changes nothing: start Sluice without --demo to do that.",
            );
        }
        let out = std::process::Command::new(cli_program())
            .args(&args)
            .stdin(std::process::Stdio::null())
            .output();
        QString::from(
            match out {
                Ok(o) => format!(
                    "{}{}",
                    String::from_utf8_lossy(&o.stdout),
                    String::from_utf8_lossy(&o.stderr)
                ),
                Err(e) => format!("Sluice's command-line program could not be run ({e})."),
            }
            .trim_end(),
        )
    }

    pub fn autostart_state(&self) -> QString {
        QString::from(crate::paths::autostart_state())
    }

    pub fn uninstall_after_quit(&self, keep_settings: bool) {
        if *self.demo() {
            crate::note!("sluice: the demo does not uninstall Sluice");
            return;
        }
        // a separate program that waits for this one to end (it removes the folder this window runs from)
        let cli = cli_program();
        let keep = if keep_settings {
            " --keep-settings"
        } else {
            ""
        };
        let script = format!(
            "while kill -0 {} 2>/dev/null; do sleep 0.2; done; exec '{}' --uninstall --yes{keep}",
            std::process::id(),
            cli.to_string_lossy().replace('\'', "'\\''")
        );
        let log = crate::log::state_dir().join("uninstall.log");
        let output = std::fs::File::create(&log).ok();
        let mut command = std::process::Command::new("setsid");
        command
            .args(["sh", "-c", &script])
            .stdin(std::process::Stdio::null());
        if let Some(file) = output {
            if let Ok(copy) = file.try_clone() {
                command.stdout(file).stderr(copy);
            }
        }
        match command.spawn() {
            Ok(_) => {
                crate::note!(
                    "sluice: removing Sluice once the window has closed (details: {})",
                    log.display()
                );
                QUIT.store(true, std::sync::atomic::Ordering::Relaxed);
            }
            Err(e) => crate::note!("sluice: could not start the uninstaller: {e}"),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{whats_new_in_short, whats_new_text};

    #[test]
    fn whats_new_in_short_stops_at_the_first_heading_after_its_points() {
        let text = "## 1.0\n**A summary\nof two lines.**\n\n- one\n  more of it\n- two\n\n**The window**\n- three";
        assert_eq!(
            whats_new_in_short(text),
            "## 1.0\n**A summary\nof two lines.**\n\n- one\n  more of it\n- two"
        );
        // (no points before a heading: an older changelog, shown whole)
        let old = "## 1.0\n**A summary.**\n\n**The window**\n- three\n\n**More**\n- four";
        assert!(whats_new_in_short(old).contains("- three"));
    }

    /// (0.16.0-beta.3) a "<name>" made every bullet after it empty, and the testing notes were shown to everybody
    #[test]
    fn whats_new_shows_angle_brackets_and_stops_before_the_notes_for_developers() {
        let section = "## 1.0\n- shows as \"<name> (changed)\"\n- `a<b` stays\n- the next line\n\n**Tests changed, and why**\n- a test";
        let text = whats_new_text(section);
        assert!(text.contains("&lt;name&gt; (changed)"), "{text}");
        assert!(text.contains("the next line"));
        assert!(text.contains("`a<b` stays"), "{text}");
        assert!(
            !text.contains("Tests changed") && !text.contains("a test"),
            "{text}"
        );
    }
}
