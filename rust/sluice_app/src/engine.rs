// SPDX-License-Identifier: GPL-3.0-or-later
//! Sluice's engine for the Rust window (what `sluice/engine.py` and `sluice/pipewire.py` did for the Python one): Sluice's
//! node in PipeWire with a port pair per channel and per output, Sluice's devices ("Sluice: Desktop", "Sluice: Broadcast",
//! "Sluice: Mic", a hidden input for each channel), every channel's effects, the gains from your faders and mutes, the
//! links between all of these and your real devices, moving each app to its channel, and the meters.
//!
//! It runs on a thread of its own: the window sends it the settings whenever they change and reads the latest levels and
//! status, so the window never waits for PipeWire. When Sluice quits it gives back what it changed (your default output and
//! microphone, PipeWire's buffer, WirePlumber's memory of where apps played); the same record lets the next start put
//! them back after a crash.

use std::collections::{BTreeMap, BTreeSet, HashMap};
use std::path::PathBuf;
use std::sync::mpsc::{self, Receiver, RecvTimeoutError, Sender};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use serde_json::{json, Value};
use sluice_dsp::graph::GraphCore;
use sluice_dsp::pw_control::ControlCore;
use sluice_dsp::pw_io::PwCore;
use sluice_dsp::service::routing;

use crate::chain::Effects;

pub const PREFIX: &str = "sluice_";
/// The buffers you can choose (Settings › Audio), in frames: bigger is lighter on the CPU, with a little more delay.
pub const BUFFER_CHOICES: [u32; 4] = [256, 512, 1024, 2048];
pub const CLIENT: &str = "sluice";
pub const MONITOR: &str = "monitor";
pub const STREAM: &str = "stream";
pub const DESKTOP: &str = "desktop";
pub const FEED: &str = "obsfeed";
pub const FEED_SINK: &str = "sluice_obs_desktop";
pub const FEED_DESCRIPTION: &str = "Sluice: everything but your mic (OBS Desktop Audio)";
const NULL_SINK: &str = "support.null-audio-sink";
const SINK_CLASS: &str = "Audio/Sink";
const HIDDEN_CLASS: &str = "Audio/Sink/Internal";
const SOURCE_CLASS: &str = "Audio/Source/Virtual";
const APP_STREAM: &str = "Stream/Output/Audio";
const SINK_KEY: &str = "default.configured.audio.sink";
const SOURCE_KEY: &str = "default.configured.audio.source";
const JSON_TYPE: &str = "Spa:String:JSON";
const MIN_DB: f64 = -60.0;
const FRAME: Duration = Duration::from_millis(50);
const LOOK_AGAIN: Duration = Duration::from_millis(500);
const RECONNECT_AFTER: Duration = Duration::from_secs(3);

/// A device's properties, as PipeWire takes them.
pub type Props = Vec<(String, String)>;

pub fn db_to_linear(db: f64) -> f64 {
    if db <= MIN_DB {
        0.0
    } else {
        10f64.powf(db / 20.0)
    }
}

fn linear_to_db(v: f64) -> f64 {
    if v > 1e-6 {
        20.0 * v.log10()
    } else {
        -90.0
    }
}

pub fn ours(name: &str) -> bool {
    name.starts_with(PREFIX) || name.starts_with("pwmix_")
}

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
    pub effects: Vec<Value>,
}

impl Channel {
    pub fn is_desktop(&self) -> bool {
        self.id == DESKTOP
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

/// A mix (model.Mix): Listen ("monitor") plays to your headphones, Broadcast ("stream") to "Sluice: Broadcast".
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
            MONITOR => "Listen".into(),
            STREAM => "Broadcast".into(),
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
}

fn strings(v: Option<&Value>) -> Vec<String> {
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
                        separate: c
                            .get("separate_output")
                            .and_then(Value::as_bool)
                            .unwrap_or(false),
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

    pub fn desktop(&self) -> Option<&Channel> {
        self.channels.iter().find(|c| c.is_desktop())
    }
    pub fn default_mic(&self) -> Option<&Channel> {
        self.channels.iter().find(|c| !c.devices.is_empty())
    }
    pub fn mix(&self, id: &str) -> Option<&Mix> {
        self.mixes.iter().find(|m| m.id == id)
    }
    /// The gain of a channel's own device: an app channel's follows Broadcast; a microphone's stays at full level.
    pub fn own_device_gain(&self, channel: &Channel) -> f64 {
        if !channel.devices.is_empty() || !self.devices_follow_broadcast {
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

    /// The node's outputs: every mix, the feed for OBS's Desktop Audio, each channel's own device.
    pub fn output_ids(&self) -> Vec<String> {
        let mut ids: Vec<String> = self.mixes.iter().map(|m| m.id.clone()).collect();
        ids.push(FEED.into());
        ids.extend(
            self.channels
                .iter()
                .filter(|c| c.separate)
                .map(|c| format!("solo_{}", c.id)),
        );
        ids
    }
}

// --------------------------------------------------------------------------------------- what Sluice changed, remembered
pub fn state_file() -> PathBuf {
    let base = std::env::var("XDG_STATE_HOME")
        .ok()
        .filter(|v| !v.is_empty())
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            PathBuf::from(std::env::var("HOME").unwrap_or_default()).join(".local/state")
        });
    base.join("sluice").join("pipewire-defaults.json")
}

fn read_state() -> serde_json::Map<String, Value> {
    std::fs::read_to_string(state_file())
        .ok()
        .and_then(|t| serde_json::from_str::<Value>(&t).ok())
        .and_then(|v| v.as_object().cloned())
        .unwrap_or_default()
}

fn write_state(data: &serde_json::Map<String, Value>) {
    let path = state_file();
    if let Some(dir) = path.parent() {
        let _ = std::fs::create_dir_all(dir);
    }
    let tmp = path.with_extension("tmp");
    if std::fs::write(&tmp, serde_json::to_string_pretty(data).unwrap_or_default()).is_ok() {
        let _ = std::fs::rename(&tmp, &path);
    }
}

fn json_name(value: &str) -> String {
    serde_json::from_str::<Value>(value)
        .ok()
        .and_then(|v| v.get("name").and_then(Value::as_str).map(str::to_string))
        .unwrap_or_else(|| value.to_string())
}

// ------------------------------------------------------------------------------------------------------ levels shared
/// What the window shows, updated by the engine 20 times a second.
#[derive(Clone, Debug, Default)]
pub struct Live {
    /// per channel: its sound after its effects (dB), and coming in (dB)
    pub channels: BTreeMap<String, (f64, f64)>,
    /// per mix: what it plays (dB)
    pub mixes: BTreeMap<String, f64>,
    /// per effect: how many dB it takes off now
    pub activity: BTreeMap<String, f64>,
    pub running: bool,
    pub status: String,
    pub errors: Vec<String>,
    pub sample_rate: u64,
    pub blocksize: u64,
    pub xruns: u64,
    pub xruns_ours: u64,
    pub load: f64,
    /// your real outputs and inputs: (node name, what the desktop calls it)
    pub sinks: Vec<(String, String)>,
    pub sources: Vec<(String, String)>,
    /// the apps playing now: (key, name)
    pub apps: Vec<(String, String)>,
    /// the apps recording now: what each records from, and what Sluice changed (app setup's live checks)
    pub recordings: Vec<Recording>,
    /// what Sluice changed in other apps' recordings, newest last: (app, kind "obs" | "obs-back" | "mic", was)
    pub moves: Vec<(String, String, String)>,
    /// how many moves there have been (the window says each new "mic" one once, with Undo)
    pub moves_total: u64,
    /// what OBS records twice, in words (double_recording)
    pub notices: Vec<String>,
}

/// An app recording sound (a "Stream/Input/Audio" node): its names (lower case), and the device it records from.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Recording {
    pub index: u32,
    pub app: String,
    pub names: BTreeSet<String>,
    pub source: String,
}

pub const RECORDERS: [&str; 4] = ["obs", "obs-studio", "obs studio", "com.obsproject.studio"];
pub const VOICE_APPS: [&str; 55] = [
    "discord",
    "discord-canary",
    "discord-ptb",
    "webrtc voiceengine",
    "vesktop",
    "webcord",
    "armcord",
    "legcord",
    "com.discordapp.discord",
    "dev.vencord.vesktop",
    "zoom",
    "zoom.real",
    "us.zoom.zoom",
    "teams",
    "teams-for-linux",
    "com.github.isantop.teams-for-linux",
    "skype",
    "skypeforlinux",
    "slack",
    "com.slack.slack",
    "mumble",
    "ts3client_linux_amd64",
    "teamspeak",
    "teamspeak3",
    "teamspeak-client",
    "element",
    "element-desktop",
    "signal",
    "signal-desktop",
    "telegram-desktop",
    "telegramdesktop",
    "org.telegram.desktop",
    "whatsapp",
    "guilded",
    "jitsi-meet",
    "steam",
    "steamwebhelper",
    "chrome",
    "google-chrome",
    "google chrome",
    "google chrome input",
    "chromium",
    "chromium input",
    "chromium-browser",
    "firefox",
    "firefox-esr",
    "brave",
    "brave-browser",
    "microsoft-edge",
    "msedge",
    "vivaldi",
    "vivaldi-bin",
    "opera",
    "librewolf",
    "zen",
];

impl Recording {
    pub fn is_recorder(&self) -> bool {
        RECORDERS.iter().any(|r| self.names.contains(*r))
    }
    pub fn is_voice(&self) -> bool {
        !self.is_recorder() && VOICE_APPS.iter().any(|v| self.names.contains(*v))
    }
}

/// The apps recording now, from a picture of the graph: each "Stream/Input/Audio" node that is not Sluice's, with the
/// device whose sound reaches it (for a recording of an output, that output).
pub fn recordings(snap: &Value) -> Vec<Recording> {
    let nodes = snap["nodes"].as_array().cloned().unwrap_or_default();
    let name_of: HashMap<u64, String> = nodes
        .iter()
        .filter_map(|n| Some((n["id"].as_u64()?, n.get("node.name")?.as_str()?.to_string())))
        .collect();
    let mut source_of: HashMap<u64, String> = HashMap::new();
    for l in snap["links"].as_array().into_iter().flatten() {
        if let (Some(o), Some(i)) = (l["out_node"].as_u64(), l["in_node"].as_u64()) {
            if let Some(n) = name_of.get(&o) {
                source_of.entry(i).or_insert_with(|| n.clone());
            }
        }
    }
    let text = |n: &Value, k: &str| {
        n.get(k)
            .and_then(Value::as_str)
            .unwrap_or("")
            .trim()
            .to_string()
    };
    let mut out = vec![];
    for n in &nodes {
        if text(n, "media.class") != "Stream/Input/Audio" || text(n, "application.name") == "Sluice"
        {
            continue;
        }
        let Some(index) = n["id"].as_u64() else {
            continue;
        };
        let name = text(n, "node.name");
        if ours(&name) {
            continue;
        }
        let binary = text(n, "application.process.binary")
            .trim_end_matches(" (deleted)")
            .to_string();
        let app = [text(n, "application.name"), binary.clone(), name.clone()]
            .into_iter()
            .find(|s| !s.is_empty())
            .unwrap_or_default();
        let names: BTreeSet<String> = [
            text(n, "application.name"),
            binary,
            text(n, "application.id"),
            text(n, "pipewire.access.portal.app_id"),
            name,
        ]
        .into_iter()
        .filter(|s| !s.is_empty())
        .map(|s| s.to_lowercase())
        .collect();
        out.push(Recording {
            index: index as u32,
            app,
            names,
            source: source_of.get(&index).cloned().unwrap_or_default(),
        });
    }
    out
}

/// An app Sluice moved, to be looked at again (Engine::check_moves).
struct MoveCheck {
    index: u32,
    target: String,
    name: String,
    at: Instant,
    tries: u8,
}

#[derive(Debug, PartialEq)]
enum MoveState {
    Gone,
    Connected,
    /// linked, but to other nodes (by name)
    Elsewhere(Vec<String>),
    /// linked to nothing: its output ports and the target's input ports, (id, channel) each
    Silent {
        outs: Vec<(u32, String)>,
        ins: Vec<(u32, String)>,
    },
}

/// Where stream `index` plays, in a snapshot of the graph, compared with the node named `target`.
fn move_state(snap: &Value, index: u32, target: &str) -> MoveState {
    let nodes = snap["nodes"].as_array().cloned().unwrap_or_default();
    let id_of = |n: &Value| n["id"].as_u64().unwrap_or(u64::MAX) as u32;
    if !nodes.iter().any(|n| id_of(n) == index) {
        return MoveState::Gone;
    }
    let target_id = nodes
        .iter()
        .find(|n| n["node.name"].as_str() == Some(target))
        .map(id_of);
    let name_of = |id: u32| {
        nodes
            .iter()
            .find(|n| id_of(n) == id)
            .and_then(|n| n["node.name"].as_str())
            .unwrap_or("?")
            .to_string()
    };
    let into: BTreeSet<u32> = snap["links"]
        .as_array()
        .into_iter()
        .flatten()
        .filter(|l| l["out_node"].as_u64() == Some(index as u64))
        .filter_map(|l| l["in_node"].as_u64().map(|n| n as u32))
        .collect();
    if target_id.is_some_and(|t| into.contains(&t)) {
        return MoveState::Connected;
    }
    if !into.is_empty() {
        return MoveState::Elsewhere(into.into_iter().map(name_of).collect());
    }
    let ports = |node: Option<u32>, dir: &str| -> Vec<(u32, String)> {
        let mut list: Vec<(u32, String)> = snap["ports"]
            .as_array()
            .into_iter()
            .flatten()
            .filter(|p| node.is_some_and(|n| p["node"].as_u64() == Some(n as u64)))
            .filter(|p| {
                p["port.direction"].as_str() == Some(dir)
                    && p["port.monitor"].as_str() != Some("true")
            })
            .map(|p| {
                (
                    p["id"].as_u64().unwrap_or(0) as u32,
                    p["audio.channel"].as_str().unwrap_or("").to_string(),
                )
            })
            .collect();
        list.sort();
        list
    };
    MoveState::Silent {
        outs: ports(Some(index), "out"),
        ins: ports(target_id, "in"),
    }
}

/// Which output port goes to which input port: the same channel (FL to FL, FR to FR); a mono stream to both sides.
fn pair_ports(outs: &[(u32, String)], ins: &[(u32, String)]) -> Vec<(u32, u32)> {
    let mut pairs = vec![];
    for (o, ch) in outs {
        let same: Vec<u32> = ins
            .iter()
            .filter(|(_, c)| c == ch && !ch.is_empty())
            .map(|(i, _)| *i)
            .collect();
        if !same.is_empty() {
            pairs.extend(same.into_iter().map(|i| (*o, i)));
        } else if outs.len() == 1 || ch == "MONO" {
            pairs.extend(ins.iter().map(|(i, _)| (*o, *i)));
        }
    }
    pairs
}

/// What Sluice changes in other apps' recordings (autoroute.plan in the Python window): (stream, new target or None to
/// take Sluice's target away, kind, app, was).
#[allow(clippy::too_many_arguments)]
pub fn plan_moves(
    recs: &[Recording],
    desktop_sink: &str,
    part_nodes: &BTreeSet<String>,
    raw_mics: &BTreeSet<String>,
    mic_target: Option<&str>,
    obs_auto: bool,
    voice_auto: bool,
    skip: &[String],
) -> Vec<(u32, Option<String>, &'static str, String, String)> {
    let recs: Vec<&Recording> = recs.iter().filter(|r| !r.source.is_empty()).collect();
    let mut moves = vec![];
    let mut apps: BTreeMap<String, Vec<&Recording>> = BTreeMap::new();
    for r in recs.iter().filter(|r| r.is_recorder()) {
        apps.entry(r.app.clone()).or_default().push(r);
    }
    for (app, list) in &apps {
        let records_parts = list.iter().any(|r| part_nodes.contains(&r.source));
        for r in list {
            if obs_auto && !records_parts && r.source == desktop_sink {
                moves.push((
                    r.index,
                    Some(FEED_SINK.to_string()),
                    "obs",
                    app.clone(),
                    r.source.clone(),
                ));
            } else if (!obs_auto || records_parts) && r.source == FEED_SINK {
                moves.push((r.index, None, "obs-back", app.clone(), r.source.clone()));
            }
        }
    }
    if let (true, Some(target)) = (voice_auto, mic_target) {
        for r in &recs {
            if r.is_voice()
                && raw_mics.contains(&r.source)
                && !skip.iter().any(|s| r.names.contains(s))
            {
                moves.push((
                    r.index,
                    Some(target.to_string()),
                    "mic",
                    r.app.clone(),
                    r.source.clone(),
                ));
            } else if r.is_voice() && r.source == target && skip.iter().any(|s| r.names.contains(s))
            {
                // Undo (0.15.0-beta.21): an app someone took off the list is given back its own choice of microphone
                moves.push((r.index, None, "mic-back", r.app.clone(), r.source.clone()));
            }
        }
    }
    moves
}

/// What OBS records twice, in words (0.15.0-beta.21; the Python window warned about both): Sluice: Broadcast together with a
/// channel's own device (that channel is in Broadcast already), or the OBS channel's own device (OBS would hear itself).
pub fn double_recording(
    recs: &[Recording],
    broadcast: &str,
    parts: &BTreeSet<String>,
    obs_own: Option<&str>,
) -> Vec<String> {
    let mut out = vec![];
    let mut by_app: BTreeMap<&str, BTreeSet<&str>> = BTreeMap::new();
    for r in recs
        .iter()
        .filter(|r| r.is_recorder() && !r.source.is_empty())
    {
        by_app
            .entry(r.app.as_str())
            .or_default()
            .insert(r.source.as_str());
    }
    for (app, sources) in by_app {
        if sources.contains(broadcast) {
            let both: Vec<&str> = sources
                .iter()
                .copied()
                .filter(|s| parts.contains(*s) && *s != broadcast && Some(*s) != obs_own)
                .collect();
            if !both.is_empty() {
                out.push(format!(
                    "{app} records Sluice: Broadcast and also {}: those channels are in your recording twice. In {app}, record one or the other.",
                    both.join(", ")
                ));
            }
        }
        if let Some(own) = obs_own.filter(|o| sources.contains(o)) {
            out.push(format!(
                "{app} records {own}, the channel its own sound plays into: it would hear itself. In {app}, take that device out."
            ));
        }
    }
    out
}

enum Cmd {
    Settings(Settings),
    NoiseProfile(Vec<String>, Vec<f64>),
    Refresh,
    Stop(Sender<()>),
}

/// The window's handle on the engine thread.
pub struct EngineHandle {
    tx: Sender<Cmd>,
    pub live: Arc<Mutex<Live>>,
}

impl EngineHandle {
    pub fn start(settings: Settings) -> EngineHandle {
        let (tx, rx) = mpsc::channel();
        let live: Arc<Mutex<Live>> = Arc::default();
        let live_t = live.clone();
        let _ = std::thread::Builder::new()
            .name("sluice-engine".into())
            .spawn(move || run(settings, rx, live_t));
        EngineHandle { tx, live }
    }
    pub fn settings(&self, settings: Settings) {
        let _ = self.tx.send(Cmd::Settings(settings));
    }
    /// Refresh devices and apps: everything looked at again, the links made again.
    pub fn refresh(&self) {
        let _ = self.tx.send(Cmd::Refresh);
    }
    /// Measure my room: these Noise Reducers start from the room's noise.
    pub fn noise_profile(&self, effect_ids: Vec<String>, profile: Vec<f64>) {
        let _ = self.tx.send(Cmd::NoiseProfile(effect_ids, profile));
    }
    /// Gives back what Sluice changed and closes its devices (waits up to five seconds).
    pub fn stop(&self) {
        let (done_tx, done_rx) = mpsc::channel();
        if self.tx.send(Cmd::Stop(done_tx)).is_ok() {
            let _ = done_rx.recv_timeout(Duration::from_secs(5));
        }
    }
    pub fn live(&self) -> Live {
        self.live.lock().map(|l| l.clone()).unwrap_or_default()
    }
}

fn say(live: &Arc<Mutex<Live>>, status: &str) {
    if let Ok(mut l) = live.lock() {
        l.status = status.to_string();
    }
}

fn error(live: &Arc<Mutex<Live>>, text: String) {
    crate::note!("sluice: {text}");
    if let Ok(mut l) = live.lock() {
        if !l.errors.contains(&text) {
            l.errors.push(text);
            if l.errors.len() > 20 {
                l.errors.remove(0);
            }
        }
    }
}

fn run(mut settings: Settings, rx: Receiver<Cmd>, live: Arc<Mutex<Live>>) {
    let mut engine: Option<Engine> = None;
    let mut last_try: Option<Instant> = None;
    loop {
        if engine.is_none()
            && last_try
                .map(|t| t.elapsed() > RECONNECT_AFTER)
                .unwrap_or(true)
        {
            last_try = Some(Instant::now());
            say(&live, "Connecting to PipeWire…");
            match Engine::start(&settings, live.clone()) {
                Ok(e) => engine = Some(e),
                Err(e) => {
                    say(&live, "PipeWire is not reachable");
                    error(&live, format!("Sluice could not start its audio: {e}"));
                }
            }
        }
        match rx.recv_timeout(FRAME) {
            Ok(Cmd::Settings(s)) => {
                settings = s;
                if let Some(e) = engine.as_mut() {
                    e.apply(&settings);
                }
            }
            Ok(Cmd::Refresh) => {
                if let Some(e) = engine.as_mut() {
                    // (a program installed since: found again)
                    e.catalog = crate::catalog::scan(
                        &crate::catalog::desktop_dirs(),
                        &crate::catalog::steam_roots(),
                    );
                    e.make_devices(&settings);
                    e.relink(&settings);
                    e.route_apps(&settings);
                }
            }
            Ok(Cmd::NoiseProfile(ids, profile)) => {
                if let Some(e) = engine.as_mut() {
                    for id in &ids {
                        if let Some(h) = e.effects.handles.get(id) {
                            if h.set_noise_profile(&profile) {
                                crate::note!(
                                    "sluice: the Noise Reducer {id} starts from the room's noise"
                                );
                            }
                        }
                    }
                }
            }
            Ok(Cmd::Stop(done)) => {
                if let Some(e) = engine.take() {
                    e.shutdown();
                }
                let _ = done.send(());
                return;
            }
            Err(RecvTimeoutError::Disconnected) => {
                if let Some(e) = engine.take() {
                    e.shutdown();
                }
                return;
            }
            Err(RecvTimeoutError::Timeout) => {}
        }
        if let Some(e) = engine.as_mut() {
            e.frame(&settings);
            if !e.control.connected() {
                error(
                    &live,
                    "The audio server went away; Sluice connects again when it is back.".into(),
                );
                if let Ok(mut l) = live.lock() {
                    l.running = false;
                }
                engine = None; // (the devices went with PipeWire; they are made again on the next connection)
            }
        }
    }
}

// ----------------------------------------------------------------------------------------------------------- engine
struct Engine {
    control: ControlCore,
    node: PwCore,
    graph: Arc<Mutex<GraphCore>>,
    effects: Effects,
    live: Arc<Mutex<Live>>,
    made: BTreeMap<String, Vec<(String, String)>>,
    applied: Option<Settings>,
    gains: HashMap<(String, String), f64>,
    mix_gains: HashMap<String, (f64, bool)>,
    links: BTreeSet<(u32, u32)>,
    generation: u64,
    looked: Instant,
    real_sink: Option<String>,
    real_source: Option<String>,
    took_defaults: bool,
    changed_buffer: bool,
    routing_state: Value,
    /// apps just moved, to see that they really play into their channel (0.15.0-beta.21)
    checks: Vec<MoveCheck>,
    /// the programs and games installed (catalog.rs), so a channel's app is known by all its names (0.15.0-beta.21)
    catalog: Vec<crate::catalog::Entry>,
    epoch: Instant,
    /// how many times WirePlumber's "default" metadata has appeared (a restart of WirePlumber makes it again)
    defaults_epoch: u64,
    frames: u64,
    /// blocks and each input's missing buffers at the last look, and how many looks in a row each input got none
    missing_seen: (u64, BTreeMap<String, u64>),
    silent_looks: HashMap<String, u32>,
}

impl Engine {
    fn start(settings: &Settings, live: Arc<Mutex<Live>>) -> Result<Engine, String> {
        let control = ControlCore::new("Sluice")?;
        // WirePlumber's "default" metadata, so the real default devices can be read (at most two seconds)
        let waited = Instant::now();
        while !control.has_metadata("default") && waited.elapsed() < Duration::from_secs(2) {
            std::thread::sleep(Duration::from_millis(50));
            let _ = control.sync();
        }
        restore_after_crash(&control);
        let clock: BTreeMap<String, String> = control
            .metadata("settings")
            .into_iter()
            .filter(|(s, _, _, _)| *s == 0)
            .map(|(_, k, _, v)| (k, v))
            .collect();
        let rate = clock
            .get("clock.rate")
            .and_then(|v| v.parse().ok())
            .unwrap_or(48000u32);
        let block = clock
            .get("clock.quantum")
            .and_then(|v| v.parse().ok())
            .unwrap_or(1024u32);
        let node = PwCore::new(CLIENT, rate, block)?;
        let mut mix_ids: Vec<String> = settings.mixes.iter().map(|m| m.id.clone()).collect();
        mix_ids.push(FEED.into());
        let graph = Arc::new(Mutex::new(GraphCore::new(rate, &mix_ids)));
        let mut engine = Engine {
            control,
            node,
            graph,
            effects: Effects::default(),
            live,
            made: BTreeMap::new(),
            applied: None,
            gains: HashMap::new(),
            mix_gains: HashMap::new(),
            links: BTreeSet::new(),
            generation: 0,
            looked: Instant::now(),
            real_sink: None,
            real_source: None,
            took_defaults: false,
            changed_buffer: false,
            routing_state: json!({"history": {}, "sent_to": {}, "backoff": [], "recent": []}),
            checks: Vec::new(),
            catalog: crate::catalog::scan(
                &crate::catalog::desktop_dirs(),
                &crate::catalog::steam_roots(),
            ),
            epoch: Instant::now(),
            defaults_epoch: 0,
            frames: 0,
            missing_seen: (0, BTreeMap::new()),
            silent_looks: HashMap::new(),
        };
        engine.make_devices(settings);
        engine.sync_graph(settings);
        engine.node.set_graph(Some(engine.graph.clone()));
        engine.node.use_native(true);
        engine.node.start()?;
        // links made before the node is ready can stay silent (a link to a port PipeWire has not set up yet): wait for it
        let ready = Instant::now();
        while !matches!(engine.node.state().as_str(), "paused" | "streaming")
            && ready.elapsed() < Duration::from_secs(3)
        {
            std::thread::sleep(Duration::from_millis(20));
        }
        engine.real_sink = engine.real_default("sink");
        engine.real_source = engine.real_default("source");
        crate::note!(
            "sluice: your output is {}, your microphone {}",
            engine.real_sink.as_deref().unwrap_or("(none)"),
            engine.real_source.as_deref().unwrap_or("(none)")
        );
        engine.take_over(settings);
        engine.defaults_epoch = engine.control.metadata_epoch("default");
        engine.applied = Some(settings.clone());
        engine.relink(settings);
        engine.route_apps(settings);
        if let Ok(mut l) = engine.live.lock() {
            l.running = true;
            l.status = "Running".into();
            l.sample_rate = engine.node.sample_rate();
            l.blocksize = engine.node.blocksize();
        }
        crate::note!(
            "sluice: started: {} Hz, {} frames per block, channels {:?}",
            engine.node.sample_rate(),
            engine.node.blocksize(),
            settings
                .channels
                .iter()
                .map(|c| c.id.as_str())
                .collect::<Vec<_>>()
        );
        Ok(engine)
    }

    // ------------------------------------------------------------- devices
    fn make_devices(&mut self, settings: &Settings) {
        let wanted = settings.devices();
        for (name, props) in &wanted {
            if self.made.get(name) == Some(props) {
                continue;
            }
            match self.control.create_node(name, props.clone()) {
                Ok(Ok(())) => {
                    // (in the log again since 0.15.0-beta.19: the Rust window wrote almost nothing there)
                    let label = props
                        .iter()
                        .find(|(k, _)| k == "node.description")
                        .map(|(_, v)| v.as_str())
                        .unwrap_or(name.as_str());
                    crate::note!("sluice: device ready: {label} ({name})");
                    self.made.insert(name.clone(), props.clone());
                }
                Ok(Err(e)) => error(&self.live, format!("Could not make the device {name}: {e}")),
                Err(e) => error(&self.live, format!("Could not make the device {name}: {e}")),
            }
        }
        let names: Vec<String> = wanted.iter().map(|(n, _)| n.clone()).collect();
        let gone: Vec<String> = self
            .made
            .keys()
            .filter(|n| !names.contains(n))
            .cloned()
            .collect();
        for name in gone {
            crate::note!("sluice: device taken away: {name}");
            let _ = self.control.destroy_node(&name);
            self.made.remove(&name);
        }
    }

    /// The graph's channels, effects and the node's ports, as the settings say.
    fn sync_graph(&mut self, settings: &Settings) {
        let ids: Vec<String> = settings.channels.iter().map(|c| c.id.clone()).collect();
        let rate = self.node.sample_rate().max(1) as u32;
        let mut chains = Vec::new();
        for c in &settings.channels {
            if let Some(chain) = self.effects.update(&c.id, &c.effects, rate) {
                chains.push((c.id.clone(), chain));
            }
        }
        let effect_ids: Vec<String> = settings
            .channels
            .iter()
            .flat_map(|c| {
                c.effects
                    .iter()
                    .filter_map(|e| e.get("id").and_then(Value::as_str).map(str::to_string))
            })
            .collect();
        self.effects.keep_only(&effect_ids);
        {
            let mut g = self.graph.lock().unwrap_or_else(|e| e.into_inner());
            for gone in g
                .channels
                .iter()
                .map(|c| c.id.clone())
                .filter(|c| !ids.contains(c))
                .collect::<Vec<_>>()
            {
                self.effects.forget_channel(&gone);
            }
            g.set_channels(&ids);
            for (id, chain) in chains {
                if let Some(ch) = g.channel_mut(&id) {
                    ch.chain = chain;
                }
            }
            for id in settings.output_ids() {
                if !id.starts_with("solo_") && g.mix_mut(&id).is_none() {
                    g.mixes.push(sluice_dsp::graph::MixCore::new(&id));
                }
            }
        }
        if let Err(e) = self.node.sync_ports(&ids, &settings.output_ids()) {
            error(&self.live, format!("Could not set up Sluice's ports: {e}"));
        }
        self.push_gains(settings);
    }

    /// The faders and mutes, into the graph (only what changed).
    fn push_gains(&mut self, settings: &Settings) {
        let mut g = self.graph.lock().unwrap_or_else(|e| e.into_inner());
        let stream = settings.mix(STREAM).cloned();
        for c in &settings.channels {
            let mic_silenced = settings.mic_muted && !c.devices.is_empty();
            let solo = c.separate.then(|| {
                if mic_silenced {
                    0.0
                } else {
                    settings.own_device_gain(c)
                }
            });
            if let Some(ch) = g.channel_mut(&c.id) {
                ch.solo_gain = solo;
                for m in &settings.mixes {
                    let gain = if mic_silenced { 0.0 } else { c.route_gain(m) };
                    if self.gains.get(&(c.id.clone(), m.id.clone())) != Some(&gain) {
                        ch.gains.insert(m.id.clone(), gain);
                        self.gains.insert((c.id.clone(), m.id.clone()), gain);
                    }
                }
                // the feed for OBS's Desktop Audio: Broadcast without the microphones
                let feed = match &stream {
                    Some(s) if c.devices.is_empty() => c.route_gain(s),
                    _ => 0.0,
                };
                ch.gains.insert(FEED.into(), feed);
            }
        }
        for m in &settings.mixes {
            let value = (m.master_gain(), m.limiter);
            if self.mix_gains.get(&m.id) != Some(&value) {
                if let Some(mix) = g.mix_mut(&m.id) {
                    mix.gain = value.0;
                    mix.limiter_on = value.1;
                }
                self.mix_gains.insert(m.id.clone(), value);
            }
        }
        if let Some(feed) = g.mix_mut(FEED) {
            let (gain, limiter) = stream
                .map(|s| (s.master_gain(), s.limiter))
                .unwrap_or((0.0, false));
            feed.gain = gain;
            feed.limiter_on = limiter;
        }
    }

    // ------------------------------------------------------------- defaults
    fn configured(&self, key: &str) -> String {
        self.control
            .metadata("default")
            .into_iter()
            .find(|(s, k, _, _)| *s == 0 && k == key)
            .map(|(_, _, _, v)| json_name(&v))
            .unwrap_or_default()
    }

    /// The real device in use as the default output or microphone (never one of Sluice's).
    fn real_default(&self, kind: &str) -> Option<String> {
        let key = if kind == "sink" { SINK_KEY } else { SOURCE_KEY };
        let snap = self.control.snapshot();
        let real: Vec<&Value> = snap["nodes"]
            .as_array()
            .map(|n| {
                n.iter()
                    .filter(|n| {
                        let class = n.get("media.class").and_then(Value::as_str).unwrap_or("");
                        let name = n.get("node.name").and_then(Value::as_str).unwrap_or("");
                        let wanted = if kind == "sink" {
                            class == SINK_CLASS
                        } else {
                            class == "Audio/Source" || class == SOURCE_CLASS
                        };
                        wanted && !ours(name)
                    })
                    .collect()
            })
            .unwrap_or_default();
        let names: Vec<&str> = real
            .iter()
            .filter_map(|n| n.get("node.name").and_then(Value::as_str))
            .collect();
        let remembered = read_state()
            .get(kind)
            .and_then(Value::as_str)
            .map(str::to_string);
        for candidate in [
            remembered,
            Some(self.configured(key)),
            Some(self.configured(&key.replace(".configured", ""))),
        ]
        .into_iter()
        .flatten()
        {
            if !candidate.is_empty() && !ours(&candidate) && names.contains(&candidate.as_str()) {
                return Some(candidate);
            }
        }
        let prio = |n: &Value| -> i64 {
            n.get("priority.session")
                .or_else(|| n.get("priority.driver"))
                .and_then(Value::as_str)
                .and_then(|v| v.parse().ok())
                .unwrap_or(0)
        };
        real.iter()
            .max_by_key(|n| prio(n))
            .and_then(|n| n.get("node.name").and_then(Value::as_str))
            .map(str::to_string)
    }

    /// Sluice's devices become the default output and microphone (yours are remembered first), and PipeWire's buffer is
    /// set to your choice. WirePlumber's memory of where apps played is switched off while Sluice runs.
    fn take_over(&mut self, settings: &Settings) {
        let mut state = read_state();
        for (kind, key) in [("sink", SINK_KEY), ("source", SOURCE_KEY)] {
            let chosen = self.configured(key);
            if !chosen.is_empty() && !ours(&chosen) {
                state.insert(kind.into(), Value::from(chosen.clone()));
                state.insert(format!("configured_{kind}"), Value::from(chosen));
            } else if !state.contains_key(&format!("configured_{kind}")) {
                let real = self.real_default(kind).unwrap_or_default();
                state.entry(kind.to_string()).or_insert(Value::from(real));
                state.insert(format!("configured_{kind}"), Value::from(""));
            }
        }
        if settings.buffer_frames > 0 && !state.contains_key("force_quantum") {
            let current = self
                .control
                .metadata("settings")
                .into_iter()
                .find(|(s, k, _, _)| *s == 0 && k == "clock.force-quantum")
                .map(|(_, _, _, v)| v)
                .unwrap_or_else(|| "0".into());
            state.insert("force_quantum".into(), Value::from(current));
        }
        if let Some(previous) = wpctl_setting("node.stream.restore-target") {
            if previous != "false" || !state.contains_key("restore_target") {
                state.insert("restore_target".into(), Value::from(previous));
            }
            wpctl_set("node.stream.restore-target", "false");
        }
        write_state(&state);
        let sink = settings.desktop().map(|d| d.sink_name());
        let source = settings
            .default_mic()
            .filter(|c| c.separate)
            .map(|c| format!("{}_mic", c.solo_sink_name()));
        for (key, name) in [(SINK_KEY, sink), (SOURCE_KEY, source)] {
            if let Some(name) = name {
                let _ = self.control.set_metadata(
                    "default",
                    0,
                    key,
                    Some(JSON_TYPE.into()),
                    Some(json!({"name": name}).to_string()),
                );
            }
        }
        self.took_defaults = true;
        if settings.buffer_frames > 0
            && self
                .control
                .set_metadata(
                    "settings",
                    0,
                    "clock.force-quantum",
                    None,
                    Some(settings.buffer_frames.to_string()),
                )
                .unwrap_or(false)
        {
            self.changed_buffer = true;
        }
    }

    /// Gives back the default devices, the buffer and WirePlumber's memory (also after a crash: see restore_after_crash).
    fn give_back(&mut self) {
        give_back(&self.control, self.took_defaults, self.changed_buffer);
        self.took_defaults = false;
        self.changed_buffer = false;
    }

    // ------------------------------------------------------------- links
    fn resolve(&self, device: Option<&str>, kind: &str) -> Option<String> {
        match device {
            None => None,
            Some("") => {
                if kind == "sink" {
                    self.real_sink.clone()
                } else {
                    self.real_source.clone()
                }
            }
            Some(name) => Some(name.to_string()),
        }
    }

    fn mix_sink(&self, mix: &Mix) -> Option<String> {
        if mix.id == STREAM {
            return mix.sink_name().map(|n| format!("{n}_mic"));
        }
        self.resolve(Some(mix.device.as_deref().unwrap_or("")), "sink")
    }

    /// The links that should exist, by port name, from the service's routing rules.
    fn desired(&self, settings: &Settings, snap: &Value) -> (BTreeSet<(String, String)>, bool) {
        let nodes: HashMap<u64, String> = snap["nodes"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|n| Some((n["id"].as_u64()?, n.get("node.name")?.as_str()?.to_string())))
            .collect();
        let mut outs: BTreeMap<String, Vec<String>> = BTreeMap::new();
        let mut ins: BTreeMap<String, Vec<String>> = BTreeMap::new();
        for p in snap["ports"].as_array().into_iter().flatten() {
            let (Some(node), Some(name)) = (
                p["node"].as_u64().and_then(|n| nodes.get(&n)),
                p.get("port.name").and_then(Value::as_str),
            ) else {
                continue;
            };
            if p.get("port.monitor").and_then(Value::as_str) == Some("true") {
                // a sink's monitor ports: what plays into it, as an output of the sink's node
                outs.entry(node.clone())
                    .or_default()
                    .push(format!("{node}:{name}"));
                continue;
            }
            match p.get("port.direction").and_then(Value::as_str) {
                Some("out") => outs
                    .entry(node.clone())
                    .or_default()
                    .push(format!("{node}:{name}")),
                Some("in") => ins
                    .entry(node.clone())
                    .or_default()
                    .push(format!("{node}:{name}")),
                _ => {}
            }
        }
        for list in outs.values_mut().chain(ins.values_mut()) {
            list.sort();
        }
        let output_nodes: Vec<String> = settings
            .mixes
            .iter()
            .filter_map(|m| self.mix_sink(m))
            .chain(
                settings
                    .channels
                    .iter()
                    .filter(|c| c.separate)
                    .map(|c| format!("{}_mic", c.solo_sink_name())),
            )
            .collect();
        let mut channels = Vec::new();
        for c in &settings.channels {
            let mut sources = vec![c.sink_name()];
            for d in &c.devices {
                let Some(mut name) = self.resolve(Some(d), "source") else {
                    continue;
                };
                if let Some(base) = name.strip_suffix(".monitor") {
                    if output_nodes.iter().any(|o| o == base) {
                        continue; // a monitor of Sluice's own output would loop
                    }
                    name = base.to_string();
                }
                sources.push(name);
            }
            channels.push(json!({"sink": c.sink_name(), "sources": sources,
                "in_ports": [format!("{CLIENT}:in_{}_L", c.id), format!("{CLIENT}:in_{}_R", c.id)]}));
        }
        let mixes: Vec<Value> = settings
            .mixes
            .iter()
            .map(|m| {
                // while "hear my stream" is on, the Listen output plays the Broadcast mix instead of the Listen mix
                let source = if m.id == MONITOR && settings.hear_broadcast { STREAM } else { m.id.as_str() };
                json!({"node": self.mix_sink(m),
                       "out_ports": [format!("{CLIENT}:out_{source}_L"), format!("{CLIENT}:out_{source}_R")]})
            })
            .collect();
        let mut feeds = vec![json!({"node": FEED_SINK,
            "out_ports": [format!("{CLIENT}:out_{FEED}_L"), format!("{CLIENT}:out_{FEED}_R")], "required": false})];
        for c in settings.channels.iter().filter(|c| c.separate) {
            feeds.push(json!({"node": format!("{}_mic", c.solo_sink_name()),
                "out_ports": [format!("{CLIENT}:out_solo_{}_L", c.id), format!("{CLIENT}:out_solo_{}_R", c.id)],
                "required": true}));
        }
        // the sinks' input ports: a virtual source made from a null sink takes its sound on its input ports
        let plan = json!({"outputs": outs, "inputs": ins, "channels": channels, "mixes": mixes, "feeds": feeds});
        routing::desired_links(&plan)
    }

    fn relink(&mut self, settings: &Settings) {
        let snap = self.control.snapshot();
        self.list_devices(&snap);
        self.generation = snap["generation"].as_u64().unwrap_or(0);
        let (wanted, _missing) = self.desired(settings, &snap);
        // port name -> id
        let nodes: HashMap<u64, String> = snap["nodes"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|n| Some((n["id"].as_u64()?, n.get("node.name")?.as_str()?.to_string())))
            .collect();
        let mut ids: HashMap<String, u32> = HashMap::new();
        for p in snap["ports"].as_array().into_iter().flatten() {
            if let (Some(node), Some(name), Some(id)) = (
                p["node"].as_u64().and_then(|n| nodes.get(&n)),
                p.get("port.name").and_then(Value::as_str),
                p["id"].as_u64(),
            ) {
                ids.insert(format!("{node}:{name}"), id as u32);
            }
        }
        let existing: BTreeSet<(u32, u32)> = snap["links"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|l| {
                Some((
                    l["out_port"].as_u64()? as u32,
                    l["in_port"].as_u64()? as u32,
                ))
            })
            .collect();
        let wanted_ids: BTreeSet<(u32, u32)> = wanted
            .iter()
            .filter_map(|(o, i)| Some((*ids.get(o)?, *ids.get(i)?)))
            .collect();
        for &(o, i) in wanted_ids.difference(&existing) {
            match self.control.link(o, i) {
                Ok(Ok(())) => {}
                Ok(Err(e)) | Err(sluice_dsp::pw_control::ControlError::Closed(e)) => {
                    error(&self.live, format!("Could not link two ports: {e}"))
                }
                Err(_) => {}
            }
        }
        let stale: Vec<(u32, u32)> = self.links.difference(&wanted_ids).copied().collect();
        let added = wanted_ids.difference(&self.links).count();
        if added > 0 || !stale.is_empty() {
            crate::note!(
                "sluice: links changed: {} wanted (+{added}, -{})",
                wanted_ids.len(),
                stale.len()
            );
        }
        for (o, i) in stale {
            let _ = self.control.unlink(o, i);
        }
        self.links = wanted_ids;
    }

    /// Your real outputs and inputs, for the window's device menus (Sluice's own are left out).
    fn list_devices(&self, snap: &Value) {
        let mut sinks = Vec::new();
        let mut sources = Vec::new();
        for n in snap["nodes"].as_array().into_iter().flatten() {
            let name = n.get("node.name").and_then(Value::as_str).unwrap_or("");
            if name.is_empty() || ours(name) || name == CLIENT {
                continue;
            }
            let description = n
                .get("node.description")
                .or_else(|| n.get("node.nick"))
                .and_then(Value::as_str)
                .unwrap_or(name)
                .to_string();
            match n.get("media.class").and_then(Value::as_str).unwrap_or("") {
                SINK_CLASS => {
                    sources.push((
                        format!("{name}.monitor"),
                        format!("What {description} plays"),
                    ));
                    sinks.push((name.to_string(), description));
                }
                "Audio/Source" | SOURCE_CLASS => sources.push((name.to_string(), description)),
                _ => {}
            }
        }
        sinks.sort_by(|a, b| a.1.cmp(&b.1));
        sources.sort_by(|a, b| {
            (a.0.ends_with(".monitor"), &a.1).cmp(&(b.0.ends_with(".monitor"), &b.1))
        });
        if let Ok(mut l) = self.live.lock() {
            l.sinks = sinks;
            l.sources = sources;
        }
    }

    // ------------------------------------------------------------- apps
    /// Moves each playing app to its channel's input, with the service's rules (when to move, when to leave it alone).
    fn route_apps(&mut self, settings: &Settings) {
        let snap = self.control.snapshot();
        let names: HashMap<u64, String> = snap["nodes"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|n| Some((n["id"].as_u64()?, n.get("node.name")?.as_str()?.to_string())))
            .collect();
        let mut sinks: HashMap<u64, String> = HashMap::new();
        for l in snap["links"].as_array().into_iter().flatten() {
            if let (Some(o), Some(i)) = (l["out_node"].as_u64(), l["in_node"].as_u64()) {
                if let Some(n) = names.get(&i) {
                    sinks.entry(o).or_insert_with(|| n.clone());
                }
            }
        }
        let text = |n: &Value, k: &str| {
            n.get(k)
                .and_then(Value::as_str)
                .unwrap_or("")
                .trim()
                .to_string()
        };
        let mut streams = Vec::new();
        let mut virtual_sinks = Vec::new();
        for n in snap["nodes"].as_array().into_iter().flatten() {
            let name = text(n, "node.name");
            if text(n, "media.class") == SINK_CLASS && text(n, "node.virtual") == "true" {
                virtual_sinks.push(name.clone());
            }
            if text(n, "media.class") != APP_STREAM
                || ours(&name)
                || text(n, "application.name") == "Sluice"
            {
                continue;
            }
            if !text(n, "node.link-group").is_empty()
                || !text(n, "pulse.module.id").is_empty()
                || matches!(
                    text(n, "node.virtual").to_lowercase().as_str(),
                    "true" | "1"
                )
            {
                continue; // a loopback, filter chain or someone's virtual device: never moved
            }
            let Some(index) = n["id"].as_u64() else {
                continue;
            };
            let binary = text(n, "application.process.binary")
                .trim_end_matches(" (deleted)")
                .trim()
                .to_string();
            let app = text(n, "application.name");
            let key = if !binary.is_empty() {
                binary.clone()
            } else if !app.is_empty() {
                app.clone()
            } else {
                name.clone()
            }
            .to_lowercase();
            if key.is_empty() {
                continue;
            }
            let mut aliases: BTreeSet<String> = [
                "application.name",
                "application.id",
                "pipewire.access.portal.app_id",
                "application.icon_name",
            ]
            .iter()
            .map(|k| text(n, k).to_lowercase())
            .collect();
            aliases.insert(binary.to_lowercase());
            let exes: Vec<String> = aliases
                .iter()
                .chain(std::iter::once(&key))
                .filter(|a| a.ends_with(".exe") && a.len() > 4)
                .map(|a| a[..a.len() - 4].to_string())
                .collect();
            aliases.extend(exes);
            // a Steam game: the game id Steam started it with, which works through Proton (0.15.0-beta.21). The process
            // is the stream's own, or its client's (PipeWire's pid from the connection, then the one the app says)
            let pid = text(n, "application.process.id")
                .parse::<u32>()
                .ok()
                .or_else(|| {
                    let client = n["client.id"]
                        .as_str()
                        .and_then(|c| c.parse::<u64>().ok())?;
                    let c = snap["clients"]
                        .as_array()?
                        .iter()
                        .find(|c| c["id"].as_u64() == Some(client))?;
                    ["pipewire.sec.pid", "application.process.id"]
                        .iter()
                        .find_map(|k| c[*k].as_str().and_then(|v| v.parse::<u32>().ok()))
                });
            if let Some(steam) = pid.and_then(crate::catalog::steam_id_of_process) {
                aliases.insert(steam);
            }
            aliases.remove("");
            aliases.insert(key.clone()); // (backend.Stream.names: the key and every other name)
            let shown = if !app.is_empty() {
                app
            } else if !binary.is_empty() {
                binary
            } else {
                name
            };
            streams.push(json!({"index": index, "key": key, "name": shown,
                "sink": sinks.get(&index).cloned().unwrap_or_default(), "names": aliases}));
        }
        if let Ok(mut l) = self.live.lock() {
            let mut apps: Vec<(String, String)> = streams
                .iter()
                .filter_map(|s| {
                    Some((
                        s["key"].as_str()?.to_string(),
                        s["name"].as_str()?.to_string(),
                    ))
                })
                .collect();
            apps.sort();
            apps.dedup_by(|a, b| a.0 == b.0);
            l.apps = apps;
        }
        let world = routing::World::from_json(&json!({
            "prefix": PREFIX,
            "default_sink": self.real_sink.clone().unwrap_or_default(),
            "desktop_sink": settings.desktop().map(|d| d.sink_name()),
            "virtual_sinks": virtual_sinks,
            "channels": settings.channels.iter().map(|c| json!({"sink": c.sink_name(),
                "apps": c.apps.iter().map(|a| json!([a, crate::catalog::expand(&self.catalog, a)])).collect::<Vec<_>>()})).collect::<Vec<_>>(),
        }));
        let now = self.epoch.elapsed().as_secs_f64();
        let plan = routing::plan(&world, &self.routing_state, &streams, now);
        if std::env::var("SLUICE_DEBUG_ROUTING").is_ok() {
            crate::note!(
                "sluice: streams {} -> {}",
                Value::from(streams.clone()),
                plan["actions"]
            );
        }
        let mut results = Vec::new();
        for action in plan["actions"].as_array().into_iter().flatten() {
            // (an app just moved is being looked after by check_moves: moving it again here, before it plays anywhere,
            // looked like a fight and said "keeps being moved back by something else", 0.15.0-beta.21)
            if action["index"]
                .as_u64()
                .is_some_and(|i| self.checks.iter().any(|c| c.index as u64 == i))
            {
                continue;
            }
            if action["do"] == "fight" {
                error(
                    &self.live,
                    format!(
                        "{} keeps being moved back by something else; Sluice will leave it alone for a minute.",
                        action["name"].as_str().unwrap_or("An app")
                    ),
                );
                continue;
            }
            let (Some(index), Some(target)) = (action["index"].as_u64(), action["target"].as_str())
            else {
                continue;
            };
            let ok = self
                .control
                .set_metadata(
                    "default",
                    index as u32,
                    "target.object",
                    None,
                    Some(target.to_string()),
                )
                .unwrap_or(false);
            crate::note!(
                "sluice: {} {} (stream {index}) from {} to {target}",
                if ok { "moved" } else { "could not move" },
                action["name"].as_str().unwrap_or("an app"),
                action["from"]
                    .as_str()
                    .filter(|f| !f.is_empty())
                    .unwrap_or("its device")
            );
            if ok {
                self.checks.retain(|c| c.index != index as u32);
                self.checks.push(MoveCheck {
                    index: index as u32,
                    target: target.to_string(),
                    name: action["name"].as_str().unwrap_or("an app").to_string(),
                    at: Instant::now(),
                    tries: 0,
                });
            }
            let mut done = action.clone();
            done["ok"] = Value::from(ok);
            results.push(done);
        }
        let mut state = json!({});
        for k in ["history", "sent_to", "backoff", "recent"] {
            state[k] = plan[k].clone();
        }
        if !results.is_empty() {
            state = routing::record_moves(&state, &results, now);
        }
        self.routing_state = state;
    }

    // ------------------------------------------------------------- each frame
    fn apply(&mut self, settings: &Settings) {
        let Some(before) = self.applied.clone() else {
            return;
        };
        if &before == settings {
            return;
        }
        let structure = |s: &Settings| {
            (
                s.hear_broadcast,
                s.channels
                    .iter()
                    .map(|c| (c.id.clone(), c.label.clone(), c.separate, c.devices.clone()))
                    .collect::<Vec<_>>(),
                s.mixes
                    .iter()
                    .map(|m| (m.id.clone(), m.device.clone()))
                    .collect::<Vec<_>>(),
            )
        };
        if before.buffer_frames != settings.buffer_frames && settings.buffer_frames > 0 {
            // Settings › Audio › Buffer: PipeWire's buffer changes at once (what it was before Sluice is remembered at start)
            if self
                .control
                .set_metadata(
                    "settings",
                    0,
                    "clock.force-quantum",
                    None,
                    Some(settings.buffer_frames.to_string()),
                )
                .unwrap_or(false)
            {
                self.changed_buffer = true;
                crate::note!(
                    "sluice: the buffer is now {} frames",
                    settings.buffer_frames
                );
            }
        }
        if structure(&before) != structure(settings) {
            self.make_devices(settings);
            self.sync_graph(settings);
            self.relink(settings);
        } else {
            self.sync_graph(settings); // effects (written into their cores, or the chain built again) and the gains
        }
        if before
            .channels
            .iter()
            .map(|c| &c.apps)
            .ne(settings.channels.iter().map(|c| &c.apps))
        {
            self.route_apps(settings);
        }
        self.applied = Some(settings.clone());
    }

    /// OBS's Desktop Audio and voice apps' microphones (Settings › Set up your apps), and the apps recording now.
    /// See that the apps Sluice moved really play into their channel (0.15.0-beta.21). Setting the target is a request to
    /// WirePlumber, which does the linking; a stream caught before it played anywhere (Chrome's, when a video starts) was
    /// sometimes never linked, and stayed silent until the page was reloaded. Two seconds after a move: linked to its
    /// channel, done; linked somewhere else, that is said and left to the usual rules; linked to nothing, the target is set
    /// again, and if it still plays into nothing two seconds later Sluice links it to its channel itself.
    fn check_moves(&mut self) {
        if self.checks.is_empty() {
            return;
        }
        let snap = self.control.snapshot();
        let mut keep = vec![];
        for mut c in std::mem::take(&mut self.checks) {
            if c.at.elapsed() < Duration::from_secs(2) {
                keep.push(c);
                continue;
            }
            match move_state(&snap, c.index, &c.target) {
                MoveState::Gone | MoveState::Connected => {}
                MoveState::Elsewhere(nodes) => crate::note!(
                    "sluice: {} (stream {}) plays into {} instead of {}",
                    c.name,
                    c.index,
                    nodes.join(", "),
                    c.target
                ),
                MoveState::Silent { outs, ins } if c.tries == 0 => {
                    let _ = (outs, ins);
                    crate::note!(
                        "sluice: {} (stream {}) plays into nothing two seconds after it was moved to {}; asking again",
                        c.name,
                        c.index,
                        c.target
                    );
                    let _ =
                        self.control
                            .set_metadata("default", c.index, "target.object", None, None);
                    let _ = self.control.set_metadata(
                        "default",
                        c.index,
                        "target.object",
                        None,
                        Some(c.target.clone()),
                    );
                    c.tries = 1;
                    c.at = Instant::now();
                    keep.push(c);
                }
                MoveState::Silent { outs, ins } => {
                    let pairs = pair_ports(&outs, &ins);
                    let made = pairs
                        .iter()
                        .filter(|(o, i)| matches!(self.control.link(*o, *i), Ok(Ok(()))))
                        .count();
                    crate::note!(
                        "sluice: {} (stream {}) still played into nothing; Sluice linked it to {} itself ({made} of {} links)",
                        c.name,
                        c.index,
                        c.target,
                        pairs.len()
                    );
                    if made == 0 && c.tries < 4 {
                        // (no ports yet: a stream that has not started; looked at again shortly)
                        c.tries += 1;
                        c.at = Instant::now();
                        keep.push(c);
                    }
                }
            }
        }
        self.checks = keep;
    }

    fn autoroute(&mut self, settings: &Settings) {
        let snap = self.control.snapshot();
        let recs = recordings(&snap);
        let desktop = settings
            .desktop()
            .map(|d| d.sink_name())
            .unwrap_or_default();
        let mic = settings.default_mic().filter(|c| c.separate);
        let mic_target = mic.map(|c| format!("{}_mic", c.solo_sink_name()));
        let mut parts: BTreeSet<String> = settings
            .mixes
            .iter()
            .filter(|m| m.id == STREAM)
            .filter_map(|m| m.sink_name().map(|n| format!("{n}_mic")))
            .collect();
        for c in settings.channels.iter().filter(|c| c.separate) {
            if Some(c.id.as_str()) != mic.map(|m| m.id.as_str()) {
                parts.insert(format!("{}_mic", c.solo_sink_name()));
            }
        }
        let raw: BTreeSet<String> = settings
            .channels
            .iter()
            .filter(|c| !c.devices.is_empty())
            .flat_map(|c| c.devices.iter())
            .map(|d| {
                if d.is_empty() {
                    self.real_source.clone().unwrap_or_default()
                } else {
                    d.clone()
                }
            })
            .filter(|d| !d.is_empty())
            .collect();
        let moves = plan_moves(
            &recs,
            &desktop,
            &parts,
            &raw,
            mic_target.as_deref(),
            settings.obs_desktop_auto,
            settings.voice_mic_auto,
            &settings.mic_auto_skip,
        );
        let broadcast = settings
            .mixes
            .iter()
            .find(|m| m.id == STREAM)
            .and_then(|m| m.sink_name())
            .map(|n| format!("{n}_mic"))
            .unwrap_or_default();
        let obs_own = settings
            .channels
            .iter()
            .find(|c| {
                c.separate
                    && c.apps
                        .iter()
                        .any(|a| RECORDERS.contains(&a.to_lowercase().as_str()))
            })
            .map(|c| format!("{}_mic", c.solo_sink_name()));
        let notices = double_recording(&recs, &broadcast, &parts, obs_own.as_deref());
        let mut done = vec![];
        for (index, target, kind, app, was) in moves {
            let ok = self
                .control
                .set_metadata("default", index, "target.object", None, target.clone())
                .unwrap_or(false);
            if ok {
                crate::note!(
                    "sluice: {app}'s recording ({kind}): {was} -> {}",
                    target.as_deref().unwrap_or("its own choice")
                );
                done.push((app, kind.to_string(), was));
            }
        }
        if let Ok(mut l) = self.live.lock() {
            l.recordings = recs;
            l.moves_total += done.len() as u64;
            for n in notices.iter().filter(|n| !l.notices.contains(n)) {
                crate::note!("sluice: {n}");
            }
            l.notices = notices;
            l.moves.extend(done);
            let excess = l.moves.len().saturating_sub(20);
            l.moves.drain(..excess);
        }
    }

    fn frame(&mut self, settings: &Settings) {
        if self.looked.elapsed() >= LOOK_AGAIN {
            self.looked = Instant::now();
            // WirePlumber restarted (it makes its "default" metadata anew, without Sluice's defaults and with its memory
            // switched back on): take them again, as the Python engine's wireplumber_restarted did
            let epoch = self.control.metadata_epoch("default");
            let restarted = epoch != 0 && epoch != self.defaults_epoch;
            if epoch != 0 {
                self.defaults_epoch = epoch;
            }
            if restarted {
                crate::note!("sluice: WirePlumber restarted; taking the default devices again");
                self.take_over(settings);
            }
            self.heal_silent_inputs(settings);
            if restarted || self.control.generation() != self.generation {
                self.relink(settings);
                self.route_apps(settings);
            }
            self.autoroute(settings);
            self.check_moves();
        }
        let (load, _) = self.node.take_load();
        let mut channels = BTreeMap::new();
        let mut mixes = BTreeMap::new();
        {
            let mut g = self.graph.lock().unwrap_or_else(|e| e.into_inner());
            for c in g.channels.iter_mut() {
                channels.insert(
                    c.id.clone(),
                    (linear_to_db(c.peak), linear_to_db(c.input_peak)),
                );
                c.peak = 0.0;
                c.input_peak = 0.0;
            }
            for m in g.mixes.iter_mut() {
                mixes.insert(m.id.clone(), linear_to_db(m.peak));
                m.peak = 0.0;
            }
        }
        self.frames += 1;
        if self.frames.is_multiple_of(20) && std::env::var("SLUICE_DEBUG_LEVELS").is_ok() {
            crate::note!(
                "sluice: levels {channels:?} mixes {mixes:?} blocks {} native {} {} state {} missing {}",
                self.node.block_count(),
                self.node.native_on(),
                self.node.native_blocks(),
                self.node.state(),
                self.node.missing_inputs()
            );
        }
        let activity = self
            .effects
            .handles
            .keys()
            .map(|id| (id.clone(), self.effects.activity_db(id)))
            .collect();
        if let Ok(mut l) = self.live.lock() {
            l.channels = channels;
            l.mixes = mixes;
            l.activity = activity;
            l.xruns = self.node.xruns();
            l.xruns_ours = self.node.xruns_ours();
            l.load = l.load.max(load) * 0.9 + load * 0.1;
            l.sample_rate = self.node.sample_rate();
            l.blocksize = self.node.blocksize();
            let err = self.node.error();
            if !err.is_empty() && !l.errors.contains(&err) {
                l.errors.push(err);
            }
        }
    }

    /// Ports PipeWire never gives a buffer for, though they are linked: a link made while a port was still being set up can
    /// stay like that, silent, for good (seen in about one start in four against a fresh PipeWire). A linked port with no
    /// buffer in every block for two looks in a row has its links made again.
    fn heal_silent_inputs(&mut self, settings: &Settings) {
        let blocks = self.node.block_count();
        let now = self.node.missing_by_input();
        let (b0, before) = std::mem::replace(&mut self.missing_seen, (blocks, now.clone()));
        if blocks < b0 + 10 {
            return;
        }
        let mut broken = Vec::new();
        for (key, count) in &now {
            let delta = count.saturating_sub(before.get(key).copied().unwrap_or(*count));
            let looks = self.silent_looks.entry(key.clone()).or_default();
            if delta >= (blocks - b0) * 9 / 10 {
                *looks += 1;
            } else {
                *looks = 0;
            }
            if *looks >= 2 {
                *looks = 0;
                broken.push(key.clone());
            }
        }
        if broken.is_empty() {
            return;
        }
        let snap = self.control.snapshot();
        let mut ports: HashMap<u64, String> = HashMap::new();
        for p in snap["ports"].as_array().into_iter().flatten() {
            if let (Some(id), Some(name)) =
                (p["id"].as_u64(), p.get("port.name").and_then(Value::as_str))
            {
                ports.insert(id, name.to_string());
            }
        }
        let mut healed = false;
        for key in &broken {
            // "out:<id>": one of the node's outputs (its links start there); else a channel's input (they end there)
            let (output, id) = match key.strip_prefix("out:") {
                Some(id) => (true, id),
                None => (false, key.as_str()),
            };
            let wanted = if output {
                [format!("out_{id}_L"), format!("out_{id}_R")]
            } else {
                [format!("in_{id}_L"), format!("in_{id}_R")]
            };
            let stale: Vec<(u32, u32)> = self
                .links
                .iter()
                .filter(|(o, i)| {
                    let port = if output { *o } else { *i };
                    ports
                        .get(&(port as u64))
                        .map(|n| wanted.contains(n))
                        .unwrap_or(false)
                })
                .copied()
                .collect();
            if stale.is_empty() {
                continue; // (a port nothing is linked to has no buffer: nothing is wrong)
            }
            healed = true;
            crate::note!("sluice: no sound passes Sluice's {key} port; making its links again");
            for link in stale {
                let _ = self.control.unlink(link.0, link.1);
                self.links.remove(&link);
            }
        }
        if healed {
            let _ = self.control.sync();
            self.relink(settings);
        }
    }

    fn shutdown(mut self) {
        crate::note!("sluice: shutting down");
        // apps go back to where they would play without Sluice: their targets are cleared
        for (_, index) in self.routed_streams() {
            let _ = self
                .control
                .set_metadata("default", index, "target.object", None, None);
        }
        self.give_back();
        let _ = self.node.stop();
        self.control.close();
        if let Ok(mut l) = self.live.lock() {
            l.running = false;
            l.status = "Stopped".into();
        }
        crate::note!("sluice: shut down cleanly; your devices and buffer were given back");
    }

    fn routed_streams(&self) -> Vec<(String, u32)> {
        self.control
            .metadata("default")
            .into_iter()
            .filter(|(s, k, _, v)| *s != 0 && k == "target.object" && ours(v))
            .map(|(s, _, _, v)| (v, s))
            .collect()
    }
}

/// `wpctl settings <key>`: WirePlumber 0.5's setting, or None (WirePlumber 0.4 has none of these).
fn wpctl_setting(key: &str) -> Option<String> {
    let out = std::process::Command::new("wpctl")
        .args(["settings", key])
        .output()
        .ok()?;
    if !out.status.success() {
        return None;
    }
    let text = String::from_utf8_lossy(&out.stdout);
    let value = text
        .split("Value:")
        .nth(1)?
        .split_whitespace()
        .next()?
        .to_lowercase();
    Some(if value == "true" || value == "false" {
        value
    } else {
        "true".into()
    })
}

fn wpctl_set(key: &str, value: &str) {
    let _ = std::process::Command::new("wpctl")
        .args(["settings", key, value])
        .output();
}

fn give_back(control: &ControlCore, took_defaults: bool, changed_buffer: bool) {
    let mut state = read_state();
    for (kind, key) in [("sink", SINK_KEY), ("source", SOURCE_KEY)] {
        let current = control
            .metadata("default")
            .into_iter()
            .find(|(s, k, _, _)| *s == 0 && k == key)
            .map(|(_, _, _, v)| json_name(&v))
            .unwrap_or_default();
        if !took_defaults && !ours(&current) {
            continue;
        }
        let configured = state
            .get(&format!("configured_{kind}"))
            .and_then(Value::as_str)
            .unwrap_or("")
            .to_string();
        let _ = if configured.is_empty() {
            control.set_metadata("default", 0, key, None, None)
        } else {
            control.set_metadata(
                "default",
                0,
                key,
                Some(JSON_TYPE.into()),
                Some(json!({"name": configured}).to_string()),
            )
        };
    }
    if changed_buffer || state.contains_key("force_quantum") {
        let previous = state
            .get("force_quantum")
            .and_then(Value::as_str)
            .unwrap_or("0")
            .to_string();
        let _ = control.set_metadata("settings", 0, "clock.force-quantum", None, Some(previous));
        state.remove("force_quantum");
    }
    if let Some(previous) = state
        .get("restore_target")
        .and_then(Value::as_str)
        .map(str::to_string)
    {
        wpctl_set("node.stream.restore-target", &previous);
        state.remove("restore_target");
    }
    write_state(&state);
}

/// Sluice's devices still in PipeWire (name, description), from any program: the Python window's linger after it.
#[allow(dead_code)] // (the command-line program, rust/sluice_cli, compiles this file too and uses it)
pub fn leftover_devices(control: &ControlCore) -> Vec<(u32, String)> {
    let _ = control.sync();
    let snap = control.snapshot();
    snap["nodes"]
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(|n| {
            let name = n.get("node.name").and_then(Value::as_str)?;
            let class = n.get("media.class").and_then(Value::as_str).unwrap_or("");
            (ours(name) && class.starts_with("Audio/"))
                .then(|| (n["id"].as_u64().unwrap_or(0) as u32, name.to_string()))
        })
        .collect()
}

/// `sluice --cleanup`: Sluice's devices left behind (by a crash, or by an older Sluice) are taken out, and the default
/// devices, the buffer and WirePlumber's memory go back as Sluice found them. Only when Sluice is not running.
#[allow(dead_code)] // (the command-line program, rust/sluice_cli, compiles this file too and uses it)
pub fn clean_up() -> Result<String, String> {
    let control = ControlCore::new("Sluice clean-up")?;
    let _ = control.sync();
    restore_after_crash(&control);
    let left = leftover_devices(&control);
    let mut removed = 0;
    // devices an older Sluice made with pactl load-module (a null sink, a remapped source) are taken out by unloading their
    // module: destroying such a node from outside makes pipewire-pulse fail
    let modules = std::process::Command::new("pactl")
        .args(["list", "short", "modules"])
        .stderr(std::process::Stdio::null())
        .output()
        .map(|o| String::from_utf8_lossy(&o.stdout).to_string())
        .unwrap_or_default();
    let mut unloaded: Vec<String> = vec![];
    for line in modules.lines() {
        let mut fields = line.split('\t');
        let (Some(id), Some(_kind), Some(args)) = (fields.next(), fields.next(), fields.next())
        else {
            continue;
        };
        let names: Vec<&str> = args
            .split_whitespace()
            .filter_map(|a| {
                a.strip_prefix("sink_name=")
                    .or_else(|| a.strip_prefix("source_name="))
            })
            .collect();
        if names.iter().any(|n| ours(n)) {
            let done = std::process::Command::new("pactl")
                .args(["unload-module", id])
                .stdout(std::process::Stdio::null())
                .stderr(std::process::Stdio::null())
                .status()
                .is_ok_and(|s| s.success());
            if done {
                unloaded.extend(names.iter().map(|n| n.to_string()));
            }
        }
    }
    for (id, name) in &left {
        if unloaded.contains(name) {
            removed += 1;
            continue;
        }
        let done = std::process::Command::new("pw-cli")
            .args(["destroy", &id.to_string()])
            .stdout(std::process::Stdio::null())
            .stderr(std::process::Stdio::null())
            .status()
            .is_ok_and(|s| s.success());
        if done {
            removed += 1;
        } else {
            crate::note!(
                "sluice: could not remove the leftover device {name} (pw-cli destroy {id})"
            );
        }
    }
    control.close();
    Ok(match (left.len(), removed) {
        (0, _) => "No leftover Sluice devices; the default devices and the buffer are as Sluice found them.".into(),
        (n, r) if r == n => format!("Removed {n} leftover Sluice device(s), and gave back the default devices and the buffer."),
        (n, r) => format!("Removed {r} of {n} leftover Sluice devices (the log says which could not be removed)."),
    })
}

/// After a crash: the default devices and the buffer go back as Sluice found them before it starts again.
fn restore_after_crash(control: &ControlCore) {
    let state = read_state();
    let defaults_ours = [SINK_KEY, SOURCE_KEY].iter().any(|key| {
        control
            .metadata("default")
            .into_iter()
            .any(|(s, k, _, v)| s == 0 && k == *key && ours(&json_name(&v)))
    });
    if defaults_ours || state.contains_key("force_quantum") || state.contains_key("restore_target")
    {
        give_back(control, defaults_ours, false);
    }
}

#[cfg(test)]
mod recording_tests {
    use super::*;

    fn rec(index: u32, app: &str, source: &str) -> Recording {
        Recording {
            index,
            app: app.into(),
            names: [app.to_lowercase()].into_iter().collect(),
            source: source.into(),
        }
    }

    #[test]
    fn obs_recording_broadcast_and_a_channel_is_said_once_and_its_own_channel_too() {
        let parts: BTreeSet<String> = [
            "sluice_stream_mic",
            "sluice_solo_game_mic",
            "sluice_solo_obs_mic",
        ]
        .iter()
        .map(|s| s.to_string())
        .collect();
        let recs = vec![
            rec(1, "OBS", "sluice_stream_mic"),
            rec(2, "OBS", "sluice_solo_game_mic"),
        ];
        let said = double_recording(
            &recs,
            "sluice_stream_mic",
            &parts,
            Some("sluice_solo_obs_mic"),
        );
        assert_eq!(said.len(), 1, "{said:?}");
        assert!(said[0].contains("sluice_solo_game_mic") && said[0].contains("twice"));
        let recs = vec![rec(1, "OBS", "sluice_solo_obs_mic")];
        let said = double_recording(
            &recs,
            "sluice_stream_mic",
            &parts,
            Some("sluice_solo_obs_mic"),
        );
        assert!(
            said.len() == 1 && said[0].contains("hear itself"),
            "{said:?}"
        );
        // Broadcast alone, or channels alone, is fine
        assert!(double_recording(
            &[rec(1, "OBS", "sluice_stream_mic")],
            "sluice_stream_mic",
            &parts,
            None
        )
        .is_empty());
        assert!(double_recording(
            &[rec(1, "OBS", "sluice_solo_game_mic")],
            "sluice_stream_mic",
            &parts,
            None
        )
        .is_empty());
    }

    #[test]
    fn undo_gives_a_voice_app_its_own_microphone_back() {
        let raw: BTreeSet<String> = ["alsa_input.mic".to_string()].into_iter().collect();
        let parts = BTreeSet::new();
        let on_sluice = vec![rec(5, "Discord", "sluice_solo_mic_mic")];
        let back = plan_moves(
            &on_sluice,
            "sluice_desktop",
            &parts,
            &raw,
            Some("sluice_solo_mic_mic"),
            true,
            true,
            &["discord".to_string()],
        );
        assert_eq!(
            back,
            vec![(
                5,
                None,
                "mic-back",
                "Discord".to_string(),
                "sluice_solo_mic_mic".to_string()
            )]
        );
        // not skipped: left on Sluice: Mic
        assert!(plan_moves(
            &on_sluice,
            "sluice_desktop",
            &parts,
            &raw,
            Some("sluice_solo_mic_mic"),
            true,
            true,
            &[]
        )
        .is_empty());
    }
}

#[cfg(test)]
mod move_check_tests {
    use super::*;

    fn graph(links: Value) -> Value {
        json!({
            "nodes": [{"id": 70, "node.name": "Chrome"}, {"id": 50, "node.name": "sluice_ch_browser"}, {"id": 51, "node.name": "sluice_desktop"}],
            "ports": [
                {"id": 701, "node": 70, "port.direction": "out", "audio.channel": "FL"},
                {"id": 702, "node": 70, "port.direction": "out", "audio.channel": "FR"},
                {"id": 501, "node": 50, "port.direction": "in", "audio.channel": "FL"},
                {"id": 502, "node": 50, "port.direction": "in", "audio.channel": "FR"},
                {"id": 503, "node": 50, "port.direction": "out", "audio.channel": "FL", "port.monitor": "true"}
            ],
            "links": links,
        })
    }

    #[test]
    fn a_moved_stream_is_connected_elsewhere_silent_or_gone() {
        let into =
            |n: u32| json!([{"out_node": 70, "in_node": n, "out_port": 701, "in_port": 501}]);
        assert_eq!(
            move_state(&graph(into(50)), 70, "sluice_ch_browser"),
            MoveState::Connected
        );
        assert_eq!(
            move_state(&graph(into(51)), 70, "sluice_ch_browser"),
            MoveState::Elsewhere(vec!["sluice_desktop".into()])
        );
        assert_eq!(
            move_state(&graph(json!([])), 99, "sluice_ch_browser"),
            MoveState::Gone
        );
        let MoveState::Silent { outs, ins } =
            move_state(&graph(json!([])), 70, "sluice_ch_browser")
        else {
            panic!("a stream linked to nothing is silent");
        };
        // (the target's monitor port is not an input)
        assert_eq!(ins, vec![(501, "FL".to_string()), (502, "FR".to_string())]);
        assert_eq!(pair_ports(&outs, &ins), vec![(701, 501), (702, 502)]);
    }

    #[test]
    fn a_mono_stream_goes_to_both_sides() {
        let ins = vec![(501, "FL".to_string()), (502, "FR".to_string())];
        assert_eq!(
            pair_ports(&[(701, "MONO".into())], &ins),
            vec![(701, 501), (701, 502)]
        );
        assert_eq!(pair_ports(&[], &ins), vec![]);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn demo() -> Settings {
        Settings::from_json(&serde_json::from_str(include_str!("demo.json")).unwrap())
    }

    fn rec(index: u32, app: &str, source: &str) -> Recording {
        Recording {
            index,
            app: app.into(),
            names: [app.to_lowercase()].into_iter().collect(),
            source: source.into(),
        }
    }

    #[test]
    fn obs_desktop_audio_gets_the_feed_until_it_records_a_part_of_broadcast() {
        let none = BTreeSet::new();
        let parts: BTreeSet<String> = ["sluice_solo_game_mic".to_string()].into_iter().collect();
        let only_desktop = [rec(5, "obs", "sluice_desktop")];
        let m = plan_moves(
            &only_desktop,
            "sluice_desktop",
            &parts,
            &none,
            None,
            true,
            true,
            &[],
        );
        assert_eq!(
            m,
            vec![(
                5,
                Some(FEED_SINK.to_string()),
                "obs",
                "obs".to_string(),
                "sluice_desktop".to_string()
            )]
        );
        // OBS also records a channel's own device: the person sets up their own sources, so Desktop Audio goes back
        let both = [
            rec(5, "obs", FEED_SINK),
            rec(6, "obs", "sluice_solo_game_mic"),
        ];
        let m = plan_moves(
            &both,
            "sluice_desktop",
            &parts,
            &none,
            None,
            true,
            true,
            &[],
        );
        assert_eq!(
            m,
            vec![(
                5,
                None,
                "obs-back",
                "obs".to_string(),
                FEED_SINK.to_string()
            )]
        );
        // switched off: back too, and nothing is moved
        assert_eq!(
            plan_moves(
                &[rec(5, "obs", FEED_SINK)],
                "sluice_desktop",
                &parts,
                &none,
                None,
                false,
                true,
                &[]
            )[0]
            .2,
            "obs-back"
        );
        assert!(plan_moves(
            &only_desktop,
            "sluice_desktop",
            &parts,
            &none,
            None,
            false,
            true,
            &[]
        )
        .is_empty());
    }

    #[test]
    fn voice_apps_on_the_raw_microphone_hear_sluice_mic_but_not_recorders_or_skipped_apps() {
        let raw: BTreeSet<String> = ["alsa_input.usb".to_string()].into_iter().collect();
        let recs = [
            rec(7, "zoom", "alsa_input.usb"),
            rec(8, "obs", "alsa_input.usb"),
            rec(9, "discord", "alsa_input.usb"),
            rec(10, "audacity", "alsa_input.usb"),
            rec(11, "teams", "sluice_solo_mic_mic"),
        ];
        let m = plan_moves(
            &recs,
            "sluice_desktop",
            &BTreeSet::new(),
            &raw,
            Some("sluice_solo_mic_mic"),
            true,
            true,
            &["discord".into()],
        );
        assert_eq!(m.len(), 1);
        assert_eq!(
            (m[0].0, m[0].1.as_deref(), m[0].2),
            (7, Some("sluice_solo_mic_mic"), "mic")
        );
        assert!(plan_moves(
            &recs,
            "sluice_desktop",
            &BTreeSet::new(),
            &raw,
            Some("sluice_solo_mic_mic"),
            true,
            false,
            &[]
        )
        .is_empty());
    }

    #[test]
    fn recordings_are_read_with_what_they_record_from() {
        let snap = json!({"nodes": [
            {"id": 1, "node.name": "alsa_input.usb", "media.class": "Audio/Source"},
            {"id": 2, "node.name": "zoom_capture", "media.class": "Stream/Input/Audio", "application.name": "ZOOM VoiceEngine",
             "application.process.binary": "zoom"},
            {"id": 3, "node.name": "sluice_rec", "media.class": "Stream/Input/Audio"}],
            "links": [{"out_node": 1, "in_node": 2}], "ports": []});
        let r = recordings(&snap);
        assert_eq!(r.len(), 1);
        assert_eq!(
            (r[0].index, r[0].app.as_str(), r[0].source.as_str()),
            (2, "ZOOM VoiceEngine", "alsa_input.usb")
        );
        assert!(r[0].names.contains("zoom") && r[0].is_voice() && !r[0].is_recorder());
    }

    #[test]
    fn only_the_buffers_you_can_choose_are_used() {
        for (given, used) in [
            (json!(1024), 1024),
            (json!(300), 0),
            (json!("512"), 0),
            (json!(256), 256),
        ] {
            let s = Settings::from_json(&json!({"buffer_frames": given}));
            assert_eq!(s.buffer_frames, used);
        }
    }

    #[test]
    fn the_devices_have_the_names_obs_and_the_desktop_know() {
        let s = demo();
        let names: Vec<String> = s.devices().into_iter().map(|(n, _)| n).collect();
        assert!(names.contains(&"sluice_desktop".to_string()));
        assert!(names.contains(&"sluice_stream_mic".to_string()));
        assert!(names.contains(&FEED_SINK.to_string()));
        assert!(names.contains(&"sluice_ch_game".to_string()));
        let mic = s.channels.iter().find(|c| c.id == "mic").unwrap();
        assert_eq!(mic.solo_description(), "Sluice: Mic");
        let game = s.channels.iter().find(|c| c.id == "game").unwrap();
        assert_eq!(game.solo_description(), "Sluice: Game for OBS");
        assert_eq!(game.description(), "Play to Sluice (Game)");
    }

    #[test]
    fn devices_are_made_in_the_order_obs_lists_them() {
        let descriptions: Vec<String> = demo()
            .devices()
            .into_iter()
            .map(|(_, p)| {
                p.into_iter()
                    .find(|(k, _)| k == "node.description")
                    .unwrap()
                    .1
                    .to_lowercase()
            })
            .collect();
        let mut sorted = descriptions.clone();
        sorted.sort();
        assert_eq!(descriptions, sorted);
    }

    #[test]
    fn a_muted_or_silent_fader_gives_no_sound_and_0_db_is_full() {
        let s = demo();
        let mix = s.mix(STREAM).unwrap().clone();
        let mut c = s.channels[0].clone();
        c.mutes.insert(STREAM.into(), false);
        c.levels.insert(STREAM.into(), 0.0);
        assert_eq!(c.route_gain(&mix), 1.0);
        c.levels.insert(STREAM.into(), -60.0);
        assert_eq!(c.route_gain(&mix), 0.0);
        c.levels.insert(STREAM.into(), -6.0);
        c.mutes.insert(STREAM.into(), true);
        assert_eq!(c.route_gain(&mix), 0.0);
    }

    #[test]
    fn the_outputs_include_the_obs_feed_and_each_channels_own_device() {
        let s = demo();
        let ids = s.output_ids();
        assert!(
            ids.contains(&MONITOR.to_string())
                && ids.contains(&STREAM.to_string())
                && ids.contains(&FEED.to_string())
        );
        for c in s.channels.iter().filter(|c| c.separate) {
            assert!(ids.contains(&format!("solo_{}", c.id)));
        }
    }

    #[test]
    fn a_json_name_is_read_from_the_metadata_value() {
        assert_eq!(
            json_name(r#"{"name": "alsa_output.usb"}"#),
            "alsa_output.usb"
        );
        assert_eq!(json_name("plain"), "plain");
    }
}
