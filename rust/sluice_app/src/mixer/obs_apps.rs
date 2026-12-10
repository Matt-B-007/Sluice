// SPDX-License-Identifier: GPL-3.0-or-later
//! OBS, the apps on this computer and Set up your apps.
//! (A part of mixer.rs, in a file of its own since 0.15.0-beta.22.)

use super::*;

impl qobject::Mixer {
    pub fn obs_state(&self) -> QString {
        let text = OBS
            .lock()
            .ok()
            .and_then(|o| o.as_ref().map(|o| o.state().to_json().to_string()))
            .unwrap_or_default();
        QString::from(text.as_str())
    }

    pub fn obs_set_volume(&self, source: &QString, db: f64) {
        if let Ok(o) = OBS.lock() {
            if let Some(o) = o.as_ref() {
                o.ask(crate::obs::Ask::SetVolume(String::from(source), db));
            }
        }
    }

    pub fn obs_set_hear(&self, source: &QString, hear: bool) {
        if let Ok(o) = OBS.lock() {
            if let Some(o) = o.as_ref() {
                o.ask(crate::obs::Ask::SetHear(String::from(source), hear));
            }
        }
    }

    pub fn obs_set_mute(&self, source: &QString, muted: bool) {
        if let Ok(o) = OBS.lock() {
            if let Some(o) = o.as_ref() {
                o.ask(crate::obs::Ask::SetMute(String::from(source), muted));
            }
        }
    }

    pub fn installed_apps(&self, again: bool) -> QString {
        static CATALOG: std::sync::Mutex<Option<String>> = std::sync::Mutex::new(None);
        let Ok(mut cached) = CATALOG.lock() else {
            return QString::from("[]");
        };
        if again || cached.is_none() {
            let list = crate::catalog::scan(
                &crate::catalog::desktop_dirs(),
                &crate::catalog::steam_roots(),
            );
            let json: Vec<Value> = list
                .iter()
                .map(|e| serde_json::json!({"name": e.name, "key": e.key, "kind": e.kind}))
                .collect();
            *cached = Some(Value::from(json).to_string());
        }
        QString::from(cached.as_deref().unwrap_or("[]"))
    }

    pub fn app_setup(&self) -> QString {
        let data = &self.rust().data;
        let parsed = crate::engine::Settings::from_json(data);
        let mic_target = parsed
            .default_mic()
            .filter(|c| c.separate)
            .map(|c| format!("{}_mic", c.solo_sink_name()))
            .unwrap_or_default();
        let real =
            crate::measure::real_default_source(&crate::engine::state_file()).unwrap_or_default();
        let raw: std::collections::BTreeSet<String> = parsed
            .channels
            .iter()
            .flat_map(|c| c.devices.iter())
            .map(|d| {
                if d.is_empty() {
                    real.clone()
                } else {
                    d.clone()
                }
            })
            .filter(|d| !d.is_empty())
            .collect();
        let live = ENGINE
            .lock()
            .ok()
            .and_then(|e| e.as_ref().map(|e| e.live()))
            .unwrap_or_default();
        let obs: Value = OBS
            .lock()
            .ok()
            .and_then(|o| o.as_ref().map(|o| o.state().to_json()))
            .unwrap_or(Value::Null);
        let page = crate::appsetup::state(data, &live, &mic_target, &raw, &obs);
        QString::from(page.to_string().as_str())
    }
}
