// SPDX-License-Identifier: GPL-3.0-or-later
//! The settings as the engine reads them: channels, mixes and the rest.
//! (A part of engine.rs, in a file of its own since 0.15.0-beta.22.)

use super::*;

// ------------------------------------------------------------------------------------------------- the settings, read
/// A channel as the engine needs it (model.Channel).
#[derive(Clone, Debug, PartialEq)]
pub struct Channel {
    pub id: String,
    pub label: String,
    pub devices: Vec<String>,
    pub apps: Vec<String>,
    pub levels: BTreeMap<String, f64>,
    pub mutes: BTreeMap<String, bool>,
    pub separate: bool,
    /// lowered while you talk (0.16.0-beta.18)
    pub duck: bool,
    pub effects: Vec<Value>,
}

impl Channel {
    pub fn is_desktop(&self) -> bool {
        self.id == DESKTOP
    }
    /// Whether a microphone (or another input) plays into it. (0.16.0-beta.12) "What … plays", the sound of one of your
    /// outputs, is not one: a channel with only that was taken for your microphone if Mic had none, and was silenced,
    /// unseen, by Mute me everywhere.
    pub fn has_microphone(&self) -> bool {
        self.devices.iter().any(|d| !d.ends_with(".monitor"))
    }
    pub fn sink_name(&self) -> String {
        if self.is_desktop() {
            format!("{PREFIX}desktop")
        } else {
            format!("{PREFIX}ch_{}", self.id)
        }
    }
    pub fn description(&self) -> String {
        if self.is_desktop() {
            "Sluice: Desktop".into()
        } else {
            format!("Play to Sluice ({})", self.label)
        }
    }
    pub fn solo_sink_name(&self) -> String {
        format!("{PREFIX}solo_{}", self.id)
    }
    /// What recorders list for this channel alone: "Sluice: Mic", or "Sluice: Game for OBS" without a microphone.
    pub fn solo_description(&self) -> String {
        if !self.devices.is_empty() || self.label.trim().to_lowercase().ends_with("obs") {
            format!("Sluice: {}", self.label)
        } else {
            format!("Sluice: {} for OBS", self.label)
        }
    }
    pub fn route_gain(&self, mix: &Mix) -> f64 {
        if self.mutes.get(&mix.id).copied().unwrap_or(false) {
            return 0.0;
        }
        db_to_linear(self.levels.get(&mix.id).copied().unwrap_or(0.0))
    }
}

/// A mix (model.Mix): You ("monitor") plays to your headphones, Stream ("stream") to "Sluice: Stream".
#[derive(Clone, Debug, PartialEq)]
pub struct Mix {
    pub id: String,
    pub device: Option<String>,
    pub gain_db: f64,
    pub mute: bool,
    pub limiter: bool,
}

impl Mix {
    pub fn label(&self) -> String {
        match self.id.as_str() {
            // (0.16.0-beta.1: Listen and Broadcast were renamed; PipeWire knows the stream as "Sluice: Stream" now. OBS
            // finds it by its node name, sluice_stream, which did not change)
            MONITOR => "You".into(),
            STREAM => "Stream".into(),
            other => other.to_string(),
        }
    }
    pub fn sink_name(&self) -> Option<String> {
        (self.id == STREAM).then(|| format!("{PREFIX}{}", self.id))
    }
    pub fn master_gain(&self) -> f64 {
        if self.mute {
            0.0
        } else {
            db_to_linear(self.gain_db)
        }
    }
}

#[derive(Clone, Debug, Default, PartialEq)]
pub struct Settings {
    pub channels: Vec<Channel>,
    pub mixes: Vec<Mix>,
    pub buffer_frames: u32,
    pub devices_follow_broadcast: bool,
    pub mic_muted: bool,
    /// "Hear my stream": the Listen output plays the Broadcast mix, to check what the audience hears
    pub hear_broadcast: bool,
    /// Settings › Set up your apps: OBS's Desktop Audio gets the feed (everything but your mic), and voice apps that
    /// record your microphone directly hear Sluice: Mic instead (except the apps someone pressed Undo for)
    pub obs_desktop_auto: bool,
    pub voice_mic_auto: bool,
    pub mic_auto_skip: Vec<String>,
    /// Settings › Sound › Lower music while I talk (0.15.0-beta.29, off unless chosen): the music channels go down by
    /// DUCK_DB while your microphone hears you, and back up a moment after you stop
    pub duck_music: bool,
}

/// The microphone's mute for voice chats (0.16.0-beta.10), kept with its mutes for You and Stream; not a mix.
pub const CHAT: &str = "chat";

/// How far music goes down while you talk (0.15.0-beta.29).
pub const DUCK_DB: f64 = -12.0;

pub(super) fn strings(v: Option<&Value>) -> Vec<String> {
    v.and_then(Value::as_array)
        .map(|a| {
            a.iter()
                .filter_map(|s| s.as_str().map(str::to_string))
                .collect()
        })
        .unwrap_or_default()
}

impl Settings {
    pub fn from_json(data: &Value) -> Settings {
        let channels = data
            .get("channels")
            .and_then(Value::as_array)
            .map(|list| {
                list.iter()
                    .map(|c| Channel {
                        id: c
                            .get("id")
                            .and_then(Value::as_str)
                            .unwrap_or("")
                            .to_string(),
                        label: c
                            .get("label")
                            .and_then(Value::as_str)
                            .unwrap_or("")
                            .to_string(),
                        devices: strings(c.get("devices")),
                        apps: strings(c.get("apps")),
                        levels: c
                            .get("levels")
                            .and_then(Value::as_object)
                            .map(|m| {
                                m.iter()
                                    .map(|(k, v)| (k.clone(), v.as_f64().unwrap_or(0.0)))
                                    .collect()
                            })
                            .unwrap_or_default(),
                        mutes: c
                            .get("mutes")
                            .and_then(Value::as_object)
                            .map(|m| {
                                m.iter()
                                    .map(|(k, v)| (k.clone(), v.as_bool().unwrap_or(false)))
                                    .collect()
                            })
                            .unwrap_or_default(),
                        // (0.15.0-beta.29) every channel but Desktop has its own device for OBS ("Sluice: Game for OBS"):
                        // it was a choice per channel, and a channel without it could not be recorded on its own
                        separate: c.get("id").and_then(Value::as_str) != Some("desktop")
                            || c.get("separate_output").and_then(Value::as_bool) == Some(true),
                        duck: c.get("duck").and_then(Value::as_bool) == Some(true),
                        effects: c
                            .get("effects")
                            .and_then(Value::as_array)
                            .cloned()
                            .unwrap_or_default(),
                    })
                    .filter(|c| !c.id.is_empty())
                    .collect()
            })
            .unwrap_or_default();
        let mixes = data
            .get("mixes")
            .and_then(Value::as_array)
            .map(|list| {
                list.iter()
                    .map(|m| Mix {
                        id: m
                            .get("id")
                            .and_then(Value::as_str)
                            .unwrap_or("")
                            .to_string(),
                        device: m.get("device").and_then(Value::as_str).map(str::to_string),
                        gain_db: m.get("gain_db").and_then(Value::as_f64).unwrap_or(0.0),
                        mute: m.get("mute").and_then(Value::as_bool).unwrap_or(false),
                        limiter: m.get("limiter").and_then(Value::as_bool).unwrap_or(true),
                    })
                    .filter(|m| m.id == MONITOR || m.id == STREAM)
                    .collect()
            })
            .unwrap_or_default();
        Settings {
            channels,
            mixes,
            hear_broadcast: false,
            obs_desktop_auto: data.get("obs_desktop_auto").and_then(Value::as_bool) != Some(false),
            voice_mic_auto: data.get("voice_mic_auto").and_then(Value::as_bool) != Some(false),
            duck_music: data.get("duck_music").and_then(Value::as_bool) == Some(true),
            mic_auto_skip: strings(data.get("mic_auto_skip"))
                .into_iter()
                .map(|s| s.to_lowercase())
                .collect(),
            buffer_frames: data
                .get("buffer_frames")
                .and_then(Value::as_u64)
                .map(|v| v as u32)
                .filter(|v| BUFFER_CHOICES.contains(v))
                .unwrap_or(0),
            devices_follow_broadcast: data
                .get("devices_follow_broadcast")
                .and_then(Value::as_bool)
                .unwrap_or(true),
            mic_muted: data
                .get("mic_muted")
                .and_then(Value::as_bool)
                .unwrap_or(false),
        }
    }

    /// A channel that is lowered while you talk: the Music channel, or one with "music" in its name (0.15.0-beta.29), and any
    /// other you chose it for in its panel (0.16.0-beta.18). Never your microphone itself.
    pub fn ducks(&self, channel: &Channel) -> bool {
        let music = channel.id == "music" || channel.label.to_lowercase().contains("music");
        (channel.duck || self.duck_music && music)
            && self.default_mic().is_none_or(|m| m.id != channel.id)
    }

    pub fn desktop(&self) -> Option<&Channel> {
        self.channels.iter().find(|c| c.is_desktop())
    }
    pub fn default_mic(&self) -> Option<&Channel> {
        self.channels.iter().find(|c| c.has_microphone())
    }
    /// The microphone voice chats hear (Sluice: Mic, the default microphone while Sluice runs).
    pub fn voice_mic(&self) -> Option<&Channel> {
        self.default_mic().filter(|c| c.separate)
    }
    pub fn mix(&self, id: &str) -> Option<&Mix> {
        self.mixes.iter().find(|m| m.id == id)
    }
    /// The gain of a channel's own device: it follows Stream, except Sluice: Mic's, which stays at full level for voice
    /// chats (OBS has its own copy of that one: MIC_FEED). (0.16.0-beta.8: a second microphone's or a capture card's stayed at
    /// full level too, so muting its Stream did not mute it in OBS.)
    pub fn own_device_gain(&self, channel: &Channel) -> f64 {
        let voice = self.voice_mic().is_some_and(|m| m.id == channel.id);
        // (0.16.0-beta.10) the microphone's own mute for voice chats, apart from your stream's and your headphones'
        if voice && channel.mutes.get(CHAT).copied().unwrap_or(false) {
            return 0.0;
        }
        if voice || !self.devices_follow_broadcast {
            return 1.0;
        }
        match self.mix(STREAM) {
            Some(stream) => channel.route_gain(stream) * stream.master_gain(),
            None => 1.0,
        }
    }

    /// Every device Sluice makes, sorted by name as OBS lists them: (node name, properties).
    pub fn devices(&self) -> Vec<(String, Props)> {
        let sink = |description: &str, class: &str| {
            vec![
                ("factory.name".to_string(), NULL_SINK.to_string()),
                ("media.class".into(), class.into()),
                ("node.description".into(), description.into()),
                ("audio.position".into(), "FL,FR".into()),
                ("monitor.channel-volumes".into(), "true".into()),
                ("node.virtual".into(), "true".into()),
            ]
        };
        let source = |description: &str| {
            vec![
                ("factory.name".to_string(), NULL_SINK.to_string()),
                ("media.class".into(), SOURCE_CLASS.into()),
                ("node.description".into(), description.into()),
                ("audio.position".into(), "FL,FR".into()),
                ("node.virtual".into(), "true".into()),
            ]
        };
        let mut out: Vec<(String, String, Props)> = Vec::new();
        for mix in &self.mixes {
            if let Some(name) = mix.sink_name() {
                let d = format!("Sluice: {}", mix.label());
                out.push((d.clone(), format!("{name}_mic"), source(&d)));
            }
        }
        out.push((
            FEED_DESCRIPTION.into(),
            FEED_SINK.into(),
            sink(FEED_DESCRIPTION, HIDDEN_CLASS),
        ));
        if let Some(mic) = self.voice_mic() {
            // (in the lists as the other channels' devices for OBS are, so it can be picked there too)
            let d = format!("Sluice: {} for OBS", mic.label);
            out.push((d.clone(), MIC_FEED_SOURCE.into(), source(&d)));
        }
        for c in &self.channels {
            let class = if c.is_desktop() {
                SINK_CLASS
            } else {
                HIDDEN_CLASS
            };
            out.push((
                c.description(),
                c.sink_name(),
                sink(&c.description(), class),
            ));
            if c.separate {
                out.push((
                    c.solo_description(),
                    format!("{}_mic", c.solo_sink_name()),
                    source(&c.solo_description()),
                ));
            }
        }
        out.sort_by_key(|(d, _, _)| d.to_lowercase());
        out.into_iter()
            .map(|(_, n, mut p)| {
                p.sort();
                (n, p)
            })
            .collect()
    }

    /// The node's outputs: every mix, the feeds for OBS (Desktop Audio, your microphone), each channel's own device.
    pub fn output_ids(&self) -> Vec<String> {
        let mut ids: Vec<String> = self.mixes.iter().map(|m| m.id.clone()).collect();
        ids.push(FEED.into());
        if self.voice_mic().is_some() {
            ids.push(MIC_FEED.into());
        }
        ids.extend(
            self.channels
                .iter()
                .filter(|c| c.separate)
                .map(|c| format!("solo_{}", c.id)),
        );
        ids
    }
}
