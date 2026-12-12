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

/// The first version's section of a changelog: from its "## " heading to the next one.
pub(super) fn changelog_section(text: &str) -> String {
    let mut out = Vec::new();
    for line in text.lines() {
        if line.starts_with("## ") {
            if !out.is_empty() {
                break;
            }
            out.push(line.to_string());
        } else if !out.is_empty() {
            out.push(line.to_string());
        }
    }
    out.join("\n").trim().to_string()
}

impl qobject::Mixer {
    pub fn report_text(&self) -> QString {
        extern "C" {
            fn sluice_qt_version() -> *const std::os::raw::c_char;
            fn sluice_graphics_info() -> *const std::os::raw::c_char;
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
        let widgets = self.rust().data["desktop_widgets"]
            .as_array()
            .map(|w| w.len())
            .unwrap_or(0);
        // (whether desktop widgets use KDE's layer-shell, and why not: 0.15.0-beta.21)
        let widgets = if widgets == 0 {
            "none".to_string()
        } else {
            format!("{widgets} on the desktop\n{}", layer_status())
        };
        let controllers = match MIDI.lock() {
            Ok(m) => match m.as_ref() {
                Some(h) => format!(
                    "{}; {} control(s) assigned{}",
                    if h.inputs() == 0 {
                        "none plugged in".to_string()
                    } else {
                        h.port_names().join(", ")
                    },
                    h.bindings.len(),
                    if h.denied.is_empty() {
                        String::new()
                    } else {
                        format!("; not allowed to read: {}", h.denied.len())
                    }
                ),
                None => "none plugged in".to_string(),
            },
            Err(_) => "unknown".to_string(),
        };
        let window = [
            ("Window and graphics".to_string(), graphics),
            ("Desktop widgets".to_string(), widgets),
            ("Controllers".to_string(), controllers),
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

    pub fn go_back(&self) -> QString {
        match crate::update::install_root().and_then(|root| crate::update::rollback(&root)) {
            Ok(v) => QString::from(
                format!("Went back to Sluice {v}. Start Sluice again to use it.").as_str(),
            ),
            Err(e) => QString::from(e.as_str()),
        }
    }

    pub fn restart(&self) {
        RESTART.store(true, std::sync::atomic::Ordering::Relaxed);
        QUIT.store(true, std::sync::atomic::Ordering::Relaxed);
    }

    pub fn whats_new(&self) -> QString {
        let path = std::path::PathBuf::from(&start().data_dir).join("CHANGELOG.md");
        let text = std::fs::read_to_string(path).unwrap_or_default();
        QString::from(changelog_section(&text).as_str())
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
            "Marked in the log. If it happens again, Help › Report a problem includes these marks.",
        )
    }

    pub fn reset_settings(mut self: Pin<&mut Self>) -> QString {
        if *self.as_ref().demo() {
            return QString::from("The demo uses no saved settings, so there is nothing to reset.");
        }
        let config = config_path();
        if config.is_file() {
            if let Err(e) =
                std::fs::copy(&config, config.with_file_name("config.before-reset.json"))
            {
                return QString::from(
                    format!("Your settings could not be kept aside ({e}), so nothing was reset.")
                        .as_str(),
                );
            }
        }
        let fresh: Value = serde_json::from_str(DEMO).unwrap_or(Value::Null);
        let keep = ["desktop_widgets", "hints_seen", "notified_version"];
        let mut fresh = fresh;
        for k in keep {
            if let Some(v) = self.as_ref().rust().data.get(k).cloned() {
                fresh[k] = v;
            }
        }
        self.as_mut().rust_mut().data = fresh;
        self.as_mut().publish(true);
        crate::note!("sluice: settings reset to the defaults (yours: config.before-reset.json)");
        QString::from("Done: every setting is back to how a fresh Sluice starts. Your previous ones are kept as config.before-reset.json (Your settings › Import… brings them back).")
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

    pub fn choose_picture(mut self: Pin<&mut Self>, path: &QString) -> QString {
        let path = local_path(&path.to_string());
        if !path.is_file() {
            return QString::from("That picture could not be found.");
        }
        {
            let mut this = self.as_mut().rust_mut();
            this.data["wallpaper_picture"] = Value::from(path.to_string_lossy().to_string());
            this.data["wallpaper"] = Value::from("picture");
        }
        self.as_mut().publish(true);
        QString::default()
    }

    pub fn export_settings(&self, path: &QString) -> QString {
        let path = local_path(&path.to_string());
        if path.as_os_str().is_empty() {
            return QString::from("No file was chosen.");
        }
        QString::from(
            match write_settings(&path, &self.rust().data) {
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
            Ok(data) => {
                let config = config_path();
                if config.is_file() {
                    let _ =
                        std::fs::copy(&config, config.with_file_name("config.before-import.json"));
                }
                self.as_mut().rust_mut().data = data;
                self.as_mut().publish(true);
                crate::note!("sluice: settings taken from {}", path.display());
                "Done: Sluice uses these settings now. Your previous ones are kept as config.before-import.json.".to_string()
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
