// SPDX-License-Identifier: GPL-3.0-or-later
//! Room, Voice style and your presets, comparing, and measuring the room and your voice.
//! (A part of mixer.rs, in a file of its own since 0.15.0-beta.22.)

use super::*;

/// Hear myself: (stage: 0 idle, 1 recording, 2 playing; stop) and its last problem (0.16.0-beta.1).
static HEAR: (std::sync::atomic::AtomicU8, std::sync::atomic::AtomicBool) = (
    std::sync::atomic::AtomicU8::new(0),
    std::sync::atomic::AtomicBool::new(false),
);
static HEAR_ERROR: std::sync::Mutex<String> = std::sync::Mutex::new(String::new());
/// How the last Hear myself went, for the bug report (0.16.0-beta.2).
pub static HEAR_LAST: std::sync::Mutex<String> = std::sync::Mutex::new(String::new());
const HEAR_SECONDS: f64 = 5.0;

impl qobject::Mixer {
    pub fn presets(&self, channel: &QString) -> QString {
        let channel = String::from(channel);
        let data = &self.rust().data;
        let list = |l: Vec<(&str, &str, Vec<Value>)>| {
            l.iter()
                .map(|(n, d, _)| serde_json::json!([n, d]))
                .collect::<Vec<_>>()
        };
        let preview = PREVIEW
            .lock()
            .ok()
            .and_then(|p| p.get(&channel).cloned())
            .unwrap_or_default();
        let out = serde_json::json!({
            "rooms": list(crate::presets::rooms()),
            "styles": list(crate::presets::styles()),
            "room": crate::presets::current(data, &channel, "room"),
            "style": crate::presets::current(data, &channel, "style"),
            "mine": crate::presets::load_mine(&Self::presets_file()).keys().cloned().collect::<Vec<_>>(),
            "preview": preview,
        });
        QString::from(out.to_string().as_str())
    }

    pub fn apply_preset(
        mut self: Pin<&mut Self>,
        channel: &QString,
        axis: &QString,
        name: &QString,
    ) {
        let (channel, axis, name) = (
            String::from(channel),
            String::from(axis),
            String::from(name),
        );
        let (entries, personal) = match axis.as_str() {
            "mine" => (
                crate::presets::load_mine(&Self::presets_file())
                    .get(&name)
                    .and_then(Value::as_array)
                    .cloned()
                    .unwrap_or_default(),
                true,
            ),
            a => (
                if a == "room" {
                    crate::presets::rooms()
                } else {
                    crate::presets::styles()
                }
                .into_iter()
                .find(|(n, _, _)| *n == name)
                .map(|(_, _, e)| e)
                .unwrap_or_default(),
                false,
            ),
        };
        if entries.is_empty() {
            return;
        }
        {
            let mut this = self.as_mut().rust_mut();
            crate::presets::apply(&mut this.data, &channel, &entries, personal);
            // (0.16.0-beta.1) Tone on the front is measured from here; (0.16.0-beta.2) and Advanced's marks and Resets
            if axis == "room" {
                let mine = crate::presets::load_mine(&Self::presets_file());
                crate::presets::remember_room(&mut this.data, &channel, &name, &mine);
            } else {
                crate::presets::remember_base(&mut this.data, &channel, &name, personal);
            }
        }
        self.publish(true);
    }

    pub fn save_preset(&self, channel: &QString, name: &QString) -> QString {
        // (0.16.0-beta.2) the demo wrote your real presets file
        if *self.demo() {
            return QString::from(
                "The demo keeps nothing: start Sluice without --demo to save your own presets.",
            );
        }
        let name: String = String::from(name).trim().chars().take(40).collect();
        if name.is_empty() {
            return QString::from("Give it a name first.");
        }
        let path = Self::presets_file();
        let mut mine = crate::presets::load_mine(&path);
        mine.insert(
            name.clone(),
            Value::from(crate::presets::snapshot(
                &self.rust().data,
                &String::from(channel),
            )),
        );
        match crate::presets::save_mine(&path, &mine) {
            Ok(()) => QString::from(format!("Kept as “{name}”.").as_str()),
            Err(e) => QString::from(format!("Could not keep it: {e}").as_str()),
        }
    }

    pub fn delete_preset(&self, name: &QString) {
        if *self.demo() {
            return;
        }
        let path = Self::presets_file();
        let mut mine = crate::presets::load_mine(&path);
        if mine.remove(&String::from(name)).is_some() {
            let _ = crate::presets::save_mine(&path, &mine);
        }
    }

    pub fn voice(&self, channel: &QString) -> QString {
        QString::from(
            crate::presets::voice_summary(
                &self.rust().data,
                &String::from(channel),
                &crate::presets::load_mine(&Self::presets_file()),
            )
            .to_string()
            .as_str(),
        )
    }

    pub fn hear_myself(&self, channel: &QString) -> QString {
        let channel = String::from(channel);
        if *self.demo() {
            return QString::from(
                "The demo has no microphone. Start Sluice without --demo to hear yourself.",
            );
        }
        let data = &self.rust().data;
        let Some(sink) = self.headphones() else {
            return QString::from(NO_HEADPHONES);
        };
        if HEAR.0.load(std::sync::atomic::Ordering::Relaxed) != 0 {
            HEAR.1.store(true, std::sync::atomic::Ordering::Relaxed);
            return QString::default();
        }
        HEAR.1.store(false, std::sync::atomic::Ordering::Relaxed);
        HEAR.0.store(1, std::sync::atomic::Ordering::Relaxed);
        // (0.16.0-beta.12) muted in voice chats, Sluice: Mic is silent: it recorded five seconds of nothing. OBS's copy of your
        // microphone is heard then, unless that is muted too.
        let muted = |what: &str| {
            data["channels"]
                .as_array()
                .into_iter()
                .flatten()
                .any(|c| c["id"] == channel.as_str() && c["mutes"][what] == true)
        };
        let source = match (muted(crate::engine::CHAT), muted(crate::engine::STREAM)) {
            (false, _) => format!("sluice_solo_{channel}_mic"),
            (true, false) => crate::engine::MIC_FEED_SOURCE.to_string(),
            (true, true) => {
                HEAR.0.store(0, std::sync::atomic::Ordering::Relaxed);
                return QString::from(
                    "Your microphone is muted on your stream and in voice chats, so there is nothing to hear. Unmute it for one of them, then try again.",
                );
            }
        };
        play_back(source, sink);
        QString::default()
    }

    /// Your headphones: the ones chosen, or your real default output.
    fn headphones(&self) -> Option<String> {
        self.rust().data["mixes"]
            .as_array()
            .and_then(|m| m.iter().find(|m| m["id"].as_str() == Some("monitor")))
            .and_then(|m| m["device"].as_str())
            .filter(|d| !d.is_empty())
            .map(str::to_string)
            .or_else(|| crate::measure::real_default_sink(&crate::engine::state_file()))
    }

    /// Play what my viewers would hear (0.16.0-beta.18): five seconds of Sluice: Stream, then in your headphones only (the player
    /// goes straight to them, past the mixer, so it is never in the stream itself). The recording is deleted afterwards.
    pub fn hear_stream(&self) -> QString {
        if *self.demo() {
            return QString::from(
                "The demo has no sound. Start Sluice without --demo to hear your stream.",
            );
        }
        let Some(sink) = self.headphones() else {
            return QString::from(NO_HEADPHONES);
        };
        if HEAR.0.load(std::sync::atomic::Ordering::Relaxed) != 0 {
            HEAR.1.store(true, std::sync::atomic::Ordering::Relaxed);
            return QString::default();
        }
        HEAR.1.store(false, std::sync::atomic::Ordering::Relaxed);
        HEAR.0.store(1, std::sync::atomic::Ordering::Relaxed);
        play_back(STREAM_SOURCE.into(), sink);
        QString::default()
    }

    pub fn hear_myself_state(&self) -> QString {
        let stage = HEAR.0.load(std::sync::atomic::Ordering::Relaxed);
        let error = HEAR_ERROR
            .lock()
            .map(|mut e| std::mem::take(&mut *e))
            .unwrap_or_default();
        let state = ["idle", "recording", "playing"][usize::from(stage.min(2))];
        QString::from(
            serde_json::json!({"state": state, "error": error})
                .to_string()
                .as_str(),
        )
    }

    pub fn set_preview(self: Pin<&mut Self>, channel: &QString, what: &QString) {
        let (channel, what) = (String::from(channel), String::from(what));
        if let Ok(mut p) = PREVIEW.lock() {
            if what.is_empty() {
                p.remove(&channel);
            } else {
                p.insert(channel, what);
            }
        }
        send_to_engine(&self.rust().data);
    }

    pub fn measure_start(&self, kind: &QString, channel_id: &QString) -> QString {
        let (kind, channel_id) = (kind.to_string(), channel_id.to_string());
        if *self.demo() {
            return QString::from(
                "The demo has no microphone to listen to. Start Sluice without --demo to measure.",
            );
        }
        let data = &self.rust().data;
        let Some(channel) = data["channels"]
            .as_array()
            .and_then(|c| {
                c.iter()
                    .find(|c| c["id"].as_str() == Some(channel_id.as_str()))
            })
            .cloned()
        else {
            return QString::from("That channel is not there any more.");
        };
        let devices: Vec<String> = channel["devices"]
            .as_array()
            .map(|d| {
                d.iter()
                    .filter_map(Value::as_str)
                    .map(str::to_string)
                    .collect()
            })
            .unwrap_or_default();
        let Some(source) = crate::measure::source_for(&devices, &crate::engine::state_file())
        else {
            return QString::from(
                "No microphone is chosen for this channel yet, so there is nothing to listen to. Choose one in \
                 Settings › Sound first, then measure again.",
            );
        };
        // the effects ahead of the gate, which the room is judged through (Measure my room only)
        let effects: Vec<Value> = channel["effects"].as_array().cloned().unwrap_or_default();
        let ahead: Vec<Value> = effects
            .iter()
            .take_while(|e| e["type"].as_str() != Some("noise_gate"))
            .cloned()
            .collect();
        let seconds = crate::measure::seconds_for(&kind);
        let cancel = std::sync::Arc::new(std::sync::atomic::AtomicBool::new(false));
        if let Ok(mut job) = MEASURE.lock() {
            if let Some(old) = job.as_ref() {
                old.cancel.store(true, std::sync::atomic::Ordering::Relaxed);
            }
            *job = Some(crate::measure::Job {
                kind: kind.clone(),
                channel: channel_id.clone(),
                started: Some(std::time::Instant::now()),
                seconds,
                cancel: cancel.clone(),
                result: None,
            });
        }
        crate::note!("sluice: {kind} measurement on {channel_id} from {source}");
        std::thread::spawn(move || {
            let rate = crate::measure::RATE;
            let found = match crate::measure::record(Some(&source), seconds, &cancel) {
                Err(e) if e == "stopped" => return,
                Err(e) => serde_json::json!({"status": "failed", "usable": false,
                    "message": format!("I cannot listen right now: {e}.")}),
                Ok((l, r, got)) => {
                    let rate = if got > 0 { got } else { rate };
                    match kind.as_str() {
                        "echo" => crate::measure::analyse_echo(&l, &r, rate),
                        "voice" => crate::measure::analyse_voice(&l, &r, rate),
                        _ => {
                            let run = |audio: &mut [Vec<f32>; 2]| {
                                for effect in &ahead {
                                    crate::chain::run_copy(effect, audio, rate);
                                }
                            };
                            crate::measure::analyse_room(&l, &r, rate, &run)
                        }
                    }
                }
            };
            if let Ok(mut job) = MEASURE.lock() {
                if let Some(job) = job.as_mut() {
                    if std::sync::Arc::ptr_eq(&job.cancel, &cancel) {
                        job.result = Some(found);
                    }
                }
            }
        });
        QString::default()
    }

    pub fn measure_state(&self) -> QString {
        let state = MEASURE
            .lock()
            .ok()
            .and_then(|j| j.as_ref().map(|j| j.state()))
            .unwrap_or_else(|| serde_json::json!({"state": "idle"}));
        QString::from(state.to_string().as_str())
    }

    pub fn measure_cancel(&self) {
        if let Ok(mut job) = MEASURE.lock() {
            if let Some(j) = job.take() {
                j.cancel.store(true, std::sync::atomic::Ordering::Relaxed);
            }
        }
    }

    pub fn measure_use(mut self: Pin<&mut Self>) -> QString {
        let Some((kind, channel_id, found)) = MEASURE.lock().ok().and_then(|mut j| {
            let job = j.take()?;
            Some((job.kind, job.channel, job.result?))
        }) else {
            return QString::default();
        };
        let usable = found["usable"].as_bool().unwrap_or(false)
            || found["quiet_fallback"].as_bool().unwrap_or(false);
        if !usable {
            return QString::default();
        }
        let value = found["value"].as_f64().unwrap_or(0.0);
        let status = found["status"].as_str().unwrap_or("").to_string();
        let mine = crate::presets::load_mine(&Self::presets_file());
        let (message, noise_ids, profile) = {
            let mut this = self.as_mut().rust_mut();
            let data = &mut this.data;
            // (0.16.0-beta.3) a new install starts with noise removal and room echo off: Tune my mic turns them on when it
            // hears a noisy room or a long echo, and says so; and what it measures is where the voice starts from, so it
            // is not marked as moved in Advanced (a measured room echo was, in a bug report)
            let reducers_off = |data: &Value, kind: &str| {
                crate::presets::effects_of(data, &channel_id)
                    .iter()
                    .find(|e| e["type"].as_str() == Some(kind))
                    .is_none_or(|e| e["bypass"].as_bool().unwrap_or(false))
            };
            let mut turned_on = String::new();
            match kind.as_str() {
                "room" if status == "ok" && reducers_off(data, "noise_reducer") => {
                    let normal = crate::presets::rooms()
                        .into_iter()
                        .find(|(n, _, _)| *n == "Normal")
                        .map(|(_, _, e)| e)
                        .unwrap_or_default();
                    crate::presets::apply(data, &channel_id, &normal, false);
                    crate::presets::remember_room(data, &channel_id, "Normal", &mine);
                    turned_on = " Your room has noise, so noise removal and room echo are now on (Noise: Low).".into();
                }
                "echo" if value >= 0.4 && reducers_off(data, "echo_reducer") => {
                    let entry = serde_json::json!({"type": "echo_reducer", "bypass": false, "params": {"reverb_time": value, "reduction_db": 9.0}});
                    crate::presets::apply(data, &channel_id, &[entry], false);
                    turned_on = " Your room echoes, so room echo is now on.".into();
                }
                "room" if status == "quiet_room" && reducers_off(data, "noise_reducer") => {
                    turned_on = " Your room is quiet, so noise removal stays off.".into();
                }
                _ => {}
            }
            let effects: Vec<Value> = data["channels"]
                .as_array()
                .and_then(|c| {
                    c.iter()
                        .find(|c| c["id"].as_str() == Some(channel_id.as_str()))
                })
                .and_then(|c| c["effects"].as_array().cloned())
                .unwrap_or_default();
            let first = |t: &str| {
                effects
                    .iter()
                    .find(|e| e["type"].as_str() == Some(t))
                    .and_then(|e| e["id"].as_str())
                    .map(str::to_string)
            };
            let result = match kind.as_str() {
                "echo" => match first("echo_reducer") {
                    Some(id) => {
                        crate::edit::set_effect_param(data, &channel_id, &id, "reverb_time", value);
                        (format!("Room echo time is now {value:.1} s."), vec![], None)
                    }
                    None => (
                        "There is no Echo Reducer on this channel.".to_string(),
                        vec![],
                        None,
                    ),
                },
                "voice" => {
                    let id = first("gain")
                        .or_else(|| crate::edit::add_effect(data, &channel_id, "gain"));
                    match id {
                        Some(id) => {
                            let now = effects
                                .iter()
                                .find(|e| e["id"].as_str() == Some(id.as_str()))
                                .map(|e| crate::chain::param(e, "gain_db"))
                                .unwrap_or(0.0);
                            let new = (now + value).clamp(-24.0, 24.0);
                            crate::edit::set_effect_param(data, &channel_id, &id, "gain_db", new);
                            (
                                format!("Gain on this channel is now {new:+.1} dB."),
                                vec![],
                                None,
                            )
                        }
                        None => (
                            "A Gain effect could not be added.".to_string(),
                            vec![],
                            None,
                        ),
                    }
                }
                _ => {
                    let noise: Vec<String> = effects
                        .iter()
                        .filter(|e| e["type"].as_str() == Some("noise_reducer"))
                        .filter_map(|e| e["id"].as_str().map(str::to_string))
                        .collect();
                    let profile: Option<Vec<f64>> = found["profile"]
                        .as_array()
                        .map(|p| p.iter().filter_map(Value::as_f64).collect());
                    match first("noise_gate") {
                        Some(id) => {
                            crate::edit::set_effect_param(
                                data,
                                &channel_id,
                                &id,
                                "threshold_db",
                                value,
                            );
                            (
                                format!("The Noise Gate's threshold is now {value:.1} dB."),
                                noise,
                                profile,
                            )
                        }
                        None => (
                            "There is no Noise Gate on this channel.".to_string(),
                            noise,
                            profile,
                        ),
                    }
                }
            };
            // what it set is where the voice starts from now
            let kinds: Vec<String> = match kind.as_str() {
                "echo" => vec!["echo_reducer".into()],
                "voice" => vec!["gain".into()],
                _ => vec![
                    "noise_gate".into(),
                    "noise_reducer".into(),
                    "echo_reducer".into(),
                ],
            };
            crate::presets::rebase(data, &channel_id, &mine, &kinds);
            (format!("{}{turned_on}", result.0), result.1, result.2)
        };
        self.as_mut().publish(true);
        if let (Some(profile), false) = (profile, noise_ids.is_empty()) {
            if let Ok(e) = ENGINE.lock() {
                if let Some(e) = e.as_ref() {
                    e.noise_profile(noise_ids, profile);
                }
            }
        }
        QString::from(message.as_str())
    }
}

const NO_HEADPHONES: &str =
    "Sluice does not know your headphones yet. Choose them in Settings › Sound, then try again.";
/// What your stream gets, as PipeWire knows it.
const STREAM_SOURCE: &str = "sluice_stream_mic";

/// Five seconds of this source, then on these headphones, in the background (HEAR has how far it is).
fn play_back(source: String, sink: String) {
    crate::note!("sluice: play back 5 s: {source} for 5 s, then on {sink}");
    std::thread::spawn(move || {
        let result = crate::measure::hear_back(&source, &sink, HEAR_SECONDS, &HEAR.0, &HEAR.1);
        let stopped = HEAR.1.load(std::sync::atomic::Ordering::Relaxed);
        let last = match &result {
            Ok(()) if stopped => format!("stopped before the end ({})", crate::log::stamp()),
            Ok(()) => format!(
                "recorded {source} and played it on {sink} ({})",
                crate::log::stamp()
            ),
            Err(e) => format!("did not work: {e} ({})", crate::log::stamp()),
        };
        if let Ok(mut l) = HEAR_LAST.lock() {
            *l = last;
        }
        if let Err(e) = result {
            crate::note!("sluice: play back 5 s: {e}");
            if let Ok(mut why) = HEAR_ERROR.lock() {
                *why = e;
            }
        }
    });
}
