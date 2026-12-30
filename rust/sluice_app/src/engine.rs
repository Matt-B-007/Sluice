// SPDX-License-Identifier: GPL-3.0-or-later
//! Sluice's engine for the window: Sluice's
//! node in PipeWire with a port pair per channel and per output, Sluice's devices ("Sluice: Desktop", "Sluice: Stream",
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

// (0.15.0-beta.22: engine.rs was 2,700 lines; its parts are in files of their own. The paths are written out because the
// command-line program compiles this file too, from another folder.)
#[path = "engine/apps.rs"]
mod apps;
#[path = "engine/giveback.rs"]
mod giveback;
#[path = "engine/links.rs"]
mod links;
#[path = "engine/settings.rs"]
mod settings;
pub use apps::*;
pub use giveback::*;
pub use settings::*;

pub const PREFIX: &str = "sluice_";
/// The buffers you can choose (Settings › Audio), in frames: bigger is lighter on the CPU, with a little more delay.
pub const BUFFER_CHOICES: [u32; 4] = [256, 512, 1024, 2048];
pub const CLIENT: &str = "sluice";
pub const MONITOR: &str = "monitor";
pub const STREAM: &str = "stream";
pub const DESKTOP: &str = "desktop";
pub const FEED: &str = "obsfeed";
pub const FEED_SINK: &str = "sluice_obs_desktop";
/// Your microphone for OBS (0.16.0-beta.8): "Sluice: Mic" with its Stream level and mute. Sluice: Mic itself stays at full
/// level, because voice chats hear it; OBS heard it too, so muting the microphone's Stream did not mute it on the stream.
pub const MIC_FEED: &str = "micfeed";
pub const MIC_FEED_SOURCE: &str = "sluice_obs_mic";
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
/// (0.16.0-beta.15) PipeWire does not always tell Sluice that the default devices changed (see reread_defaults): how long after
/// a program connected they are read again, and how often in any case.
const REREAD_AFTER: Duration = Duration::from_millis(250);
const REREAD_EVERY: Duration = Duration::from_secs(5);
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
    /// (0.16.0-beta.12) of those, the ones that belong to a channel: key -> the channel's id
    pub on_channel: BTreeMap<String, String>,
    /// the last apps Sluice moved to their channel, newest last: (name, channel's device, ms after the app appeared), for
    /// the bug report (0.15.0-beta.27)
    pub app_moves: Vec<(String, String, u64, String)>,
    /// (0.16.0-beta.5) each Steam game playing now and its other names (see engine/apps.rs)
    pub same_game: Vec<(String, Vec<String>)>,
    /// the apps recording now: what each records from, and what Sluice changed (app setup's live checks)
    pub recordings: Vec<Recording>,
    /// what Sluice changed in other apps' recordings, newest last: (app, kind "obs" | "obs-back" | "mic", was)
    pub moves: Vec<(String, String, String)>,
    /// how many moves there have been (the window says each new "mic" one once, with Undo)
    pub moves_total: u64,
    /// what OBS records twice, in words (double_recording)
    pub notices: Vec<String>,
    /// (0.16.0-beta.15) OBS records Sluice: Mic by name, the voice chats' copy, which your stream's mute does not reach
    pub obs_mic: bool,
    /// (0.16.0-beta.15) of the apps playing now, the games: from Steam, or run by Wine or Godot
    pub games: Vec<String>,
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
        if let Err(e) = std::thread::Builder::new()
            .name("sluice-engine".into())
            .spawn(move || run(settings, rx, live_t))
        {
            // (0.16.0-beta.14: said; the window looked as if all was well, with no sound)
            error(&live, format!("Sluice could not start its audio: {e}"));
        }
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
                Ok(e) => {
                    engine = Some(e);
                    // (0.16.0-beta.12) it works now: what went wrong before is over. It was kept, and the tray showed its
                    // yellow dot until Sluice was closed, after one restart of PipeWire or a slow log-in
                    if let Ok(mut l) = live.lock() {
                        l.errors.clear();
                    }
                }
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
                    e.catalog = crate::catalog::here();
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
                    // (0.16.0-beta.12: the meters stood still where the sound had stopped)
                    l.channels.clear();
                    l.mixes.clear();
                    l.activity.clear();
                }
                engine = None; // (the devices went with PipeWire; they are made again on the next connection)
            }
        }
    }
}

/// The faders and mutes, into the graph. (0.16.0-beta.7: every level each time. Only those that had changed were written,
/// from a list of what had been written before, and a channel removed and added again under the same name found its old
/// levels in that list: nothing was written to the new one, and it was silent until its dial was moved.)
fn set_gains(g: &mut GraphCore, settings: &Settings, ducked: bool) {
    let stream = settings.mix(STREAM);
    let mic = settings.voice_mic().map(|c| c.id.as_str());
    for c in &settings.channels {
        let mic_silenced = settings.mic_muted && c.has_microphone();
        // (Lower music while I talk: 0.15.0-beta.29; the graph ramps each change over a block, so it is smooth.
        // 0.16.0-beta.7: in the channel's own device for OBS and in OBS's Desktop Audio too, not only in You and Stream)
        let duck = if ducked && settings.ducks(c) {
            db_to_linear(DUCK_DB)
        } else {
            1.0
        };
        let Some(ch) = g.channel_mut(&c.id) else {
            continue;
        };
        ch.solo_gain = c.separate.then(|| {
            if mic_silenced {
                0.0
            } else {
                settings.own_device_gain(c) * duck
            }
        });
        for m in &settings.mixes {
            let gain = if mic_silenced {
                0.0
            } else {
                c.route_gain(m) * duck
            };
            ch.gains.insert(m.id.clone(), gain);
        }
        // the feed for OBS's Desktop Audio: Stream without your microphone, which OBS has as Mic/Aux. (0.16.0-beta.12: only
        // that one is left out. Every channel with an input was, so a capture card or a second microphone on a channel of
        // its own never reached a fresh OBS, though the window says OBS gets all your channels.)
        let feed = match stream {
            Some(s) if !mic_silenced && mic != Some(c.id.as_str()) => c.route_gain(s) * duck,
            _ => 0.0,
        };
        ch.gains.insert(FEED.into(), feed);
        // OBS's copy of your microphone: Sluice: Mic with its Stream level and mute (0.16.0-beta.8)
        let mic_feed = match stream {
            Some(s) if !mic_silenced && mic == Some(c.id.as_str()) => c.route_gain(s) * duck,
            _ => 0.0,
        };
        ch.gains.insert(MIC_FEED.into(), mic_feed);
    }
    for m in &settings.mixes {
        if let Some(mix) = g.mix_mut(&m.id) {
            mix.gain = m.master_gain();
            mix.limiter_on = m.limiter;
        }
    }
    for id in [FEED, MIC_FEED] {
        if let Some(feed) = g.mix_mut(id) {
            let (gain, limiter) = stream
                .map(|s| (s.master_gain(), s.limiter))
                .unwrap_or((0.0, false));
            feed.gain = gain;
            feed.limiter_on = limiter;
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
    links: BTreeSet<(u32, u32)>,
    generation: u64,
    looked: Instant,
    real_sink: Option<String>,
    real_source: Option<String>,
    /// your real outputs and inputs at the last look, and when Sluice took the default devices back (follow_defaults)
    real_devices: BTreeSet<String>,
    retaken: Vec<Instant>,
    /// (0.16.0-beta.15) reading the default devices again: how many programs had connected at the last look, when one did
    /// that was not followed by a reading yet, when they were last read, and how many changes only that showed
    clients_seen: u64,
    connected_at: Option<Instant>,
    reread: Instant,
    missed: u64,
    /// (0.16.0-beta.12) how often each recording was asked to move, and when last (autoroute)
    asked_recordings: HashMap<(u64, String), (u8, Instant)>,
    /// what OBS records from Sluice, since when, and whether the log says so; and what the log said last
    obs_records: (BTreeSet<String>, Instant, bool),
    obs_said: String,
    took_defaults: bool,
    changed_buffer: bool,
    routing_state: Value,
    /// apps just moved, to see that they really play into their channel (0.15.0-beta.21)
    checks: Vec<MoveCheck>,
    /// each app stream's number and which appearance it is (0.16.0-beta.7: forget_reused)
    born: HashMap<u64, u64>,
    /// the programs and games installed (catalog.rs), so a channel's app is known by all its names (0.15.0-beta.21)
    catalog: Vec<crate::catalog::Entry>,
    epoch: Instant,
    /// how many times WirePlumber's "default" metadata has appeared (a restart of WirePlumber makes it again)
    defaults_epoch: u64,
    frames: u64,
    /// blocks and each input's missing buffers at the last look, and how many looks in a row each input got none
    missing_seen: (u64, BTreeMap<String, u64>),
    silent_looks: HashMap<String, u32>,
    /// music is lowered now because you are talking, and when your voice was last heard (0.15.0-beta.29)
    ducked: bool,
    voice_heard: Option<Instant>,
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
        mix_ids.push(MIC_FEED.into());
        let graph = Arc::new(Mutex::new(GraphCore::new(rate, &mix_ids)));
        let mut engine = Engine {
            control,
            node,
            graph,
            effects: Effects::default(),
            live,
            made: BTreeMap::new(),
            applied: None,
            links: BTreeSet::new(),
            generation: 0,
            looked: Instant::now(),
            real_sink: None,
            real_source: None,
            real_devices: BTreeSet::new(),
            retaken: Vec::new(),
            clients_seen: 0,
            connected_at: None,
            reread: Instant::now(),
            missed: 0,
            asked_recordings: HashMap::new(),
            obs_records: (BTreeSet::new(), Instant::now(), true),
            obs_said: String::new(),
            took_defaults: false,
            changed_buffer: false,
            ducked: false,
            voice_heard: None,
            routing_state: json!({"history": {}, "sent_to": {}, "backoff": [], "recent": []}),
            checks: Vec::new(),
            born: HashMap::new(),
            catalog: crate::catalog::here(),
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
        engine.real_devices = real_devices(&engine.control.snapshot())
            .into_iter()
            .map(|d| d.name)
            .collect();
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
        let mut ready = 0;
        for (name, props) in &wanted {
            if self.made.get(name) == Some(props) {
                continue;
            }
            match self.control.create_node(name, props.clone()) {
                Ok(Ok(())) => {
                    ready += 1;
                    self.made.insert(name.clone(), props.clone());
                }
                Ok(Err(e)) => error(&self.live, format!("Could not make the device {name}: {e}")),
                Err(e) => error(&self.live, format!("Could not make the device {name}: {e}")),
            }
        }
        // (one line, 0.15.0-beta.23: a line for each of the seventeen filled the log, and a bug report's 200 lines reached
        // back only four sessions. A device that could not be made is still named, above.)
        if ready > 0 {
            crate::note!(
                "sluice: {ready} device{} ready",
                if ready == 1 { "" } else { "s" }
            );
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
            for (id, chain) in chains.iter_mut() {
                if let Some(ch) = g.channel_mut(id) {
                    std::mem::swap(&mut ch.chain, chain); // (the old one is let go of below, after the lock)
                }
            }
            for id in settings.output_ids() {
                if !id.starts_with("solo_") && g.mix_mut(&id).is_none() {
                    g.mixes.push(sluice_dsp::graph::MixCore::new(&id));
                }
            }
        }
        drop(chains);
        if let Err(e) = self.node.sync_ports(&ids, &settings.output_ids()) {
            error(&self.live, format!("Could not set up Sluice's ports: {e}"));
        }
        self.push_gains(settings);
    }

    /// The faders and mutes, into the graph.
    fn push_gains(&mut self, settings: &Settings) {
        let mut g = self.graph.lock().unwrap_or_else(|e| e.into_inner());
        set_gains(&mut g, settings, self.ducked);
        g.prime();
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

    /// PipeWire tells the programs that are listening nothing of a change made while another program is just connecting
    /// (0.16.0-beta.15, PipeWire 1.0.5 and 1.6.12 alike). An output chosen in the desktop at that moment was never followed,
    /// and apps played past Sluice. So the defaults are read again just after a program connects, and every few seconds.
    fn reread_defaults(&mut self) {
        let clients = self.control.clients_seen();
        if clients != self.clients_seen {
            self.clients_seen = clients;
            self.connected_at.get_or_insert_with(Instant::now);
        }
        if self
            .connected_at
            .is_some_and(|t| t.elapsed() >= REREAD_AFTER)
            || self.reread.elapsed() >= REREAD_EVERY
        {
            self.connected_at = None;
            self.reread = Instant::now();
            let _ = self.control.reread_metadata("default", false);
        }
        let missed = self.control.metadata_missed("default");
        if missed != self.missed {
            self.missed = missed;
            self.looked = Instant::now()
                .checked_sub(LOOK_AGAIN)
                .unwrap_or(self.looked); // (look at them now)
        }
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
            .voice_mic()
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

    /// Your default output and microphone, as they change while Sluice runs (0.16.0-beta.12; they were read once, at the
    /// start: headphones unplugged went on being played to, one you chose in the desktop's sound menu was not used, and
    /// what was chosen there stayed the default in Sluice's place). Looked at twice a second:
    ///   - one you choose in the desktop's sound menu is the one Sluice uses, and Sluice is the default again;
    ///   - one that is unplugged: the next best is used, and yours again when it is back;
    ///   - with none chosen in the desktop, one plugged in that the system would prefer is used.
    ///
    /// True when a device changed (the links are to be made again).
    fn follow_defaults(&mut self, settings: &Settings) -> bool {
        if !self.took_defaults {
            return false;
        }
        let source = settings
            .voice_mic()
            .map(|c| format!("{}_mic", c.solo_sink_name()));
        let taken = [
            (SINK_KEY, settings.desktop().map(|d| d.sink_name())),
            (SOURCE_KEY, source),
        ];
        let differs = |engine: &Self| {
            taken
                .iter()
                .any(|(key, name)| name.as_ref().is_some_and(|n| *n != engine.configured(key)))
        };
        // (0.16.0-beta.15: before taking them back, read them again; what Sluice has heard can be out of date, and taking
        // back what was never taken used up the five times below)
        let changed = differs(self) && {
            let _ = self.control.reread_metadata("default", true);
            differs(self)
        };
        // (a program that keeps choosing its own is given way to after five times in twenty seconds, for a minute)
        self.retaken
            .retain(|t| t.elapsed() < Duration::from_secs(60));
        let lately = self
            .retaken
            .iter()
            .filter(|t| t.elapsed() < Duration::from_secs(20))
            .count();
        if changed && lately < 5 && self.retaken.len() < 6 {
            self.retaken.push(Instant::now());
            crate::note!(
                "sluice: took the default devices back ({} times in the last minute): the output was {}, the microphone {}",
                self.retaken.len(),
                self.configured(SINK_KEY),
                self.configured(SOURCE_KEY)
            );
            self.take_over(settings);
        }
        let devices = real_devices(&self.control.snapshot());
        let names: BTreeSet<String> = devices.iter().map(|d| d.name.clone()).collect();
        let new: BTreeSet<String> = names.difference(&self.real_devices).cloned().collect();
        self.real_devices = names;
        let mut state = read_state();
        let mut moved = false;
        for (kind, what) in [("sink", "output"), ("source", "microphone")] {
            let now = if kind == "sink" {
                self.real_sink.clone()
            } else {
                self.real_source.clone()
            };
            let chosen = state
                .get(&format!("configured_{kind}"))
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string();
            let next = next_default(&devices, kind == "sink", &chosen, now.as_deref(), &new);
            if next == now {
                continue;
            }
            crate::note!(
                "sluice: your {what} is now {} (it was {})",
                next.as_deref().unwrap_or("(none)"),
                now.as_deref().unwrap_or("(none)")
            );
            state.insert(kind.into(), Value::from(next.clone().unwrap_or_default()));
            if kind == "sink" {
                self.real_sink = next;
            } else {
                self.real_source = next;
            }
            moved = true;
        }
        if moved {
            write_state(&state);
        }
        moved
    }

    /// Gives back the default devices, the buffer and WirePlumber's memory (also after a crash: see restore_after_crash).
    fn give_back(&mut self) {
        give_back(&self.control, self.took_defaults, self.changed_buffer);
        self.took_defaults = false;
        self.changed_buffer = false;
    }

    // ------------------------------------------------------------- links

    // ------------------------------------------------------------- apps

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
        if before.buffer_frames != settings.buffer_frames
            && settings.buffer_frames == 0
            && self.changed_buffer
        {
            // Settings › Delay › Automatic (0.15.0-beta.29): PipeWire decides again, as before Sluice set one
            giveback::give_back_buffer(&self.control);
            self.changed_buffer = false;
            crate::note!("sluice: the buffer is PipeWire's own again");
        }
        if before.buffer_frames != settings.buffer_frames && settings.buffer_frames > 0 {
            // Settings › Delay: PipeWire's buffer changes at once (what it was before Sluice is remembered first)
            giveback::remember_buffer(&self.control);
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

    fn frame(&mut self, settings: &Settings) {
        self.reread_defaults();
        if self.looked.elapsed() >= LOOK_AGAIN {
            self.looked = Instant::now();
            // WirePlumber restarted (it makes its "default" metadata anew, without Sluice's defaults and with its memory
            // switched back on): take them again
            let epoch = self.control.metadata_epoch("default");
            let restarted = epoch != 0 && epoch != self.defaults_epoch;
            if epoch != 0 {
                self.defaults_epoch = epoch;
            }
            if restarted {
                crate::note!("sluice: WirePlumber restarted; taking the default devices again");
                self.take_over(settings);
            }
            let followed = self.follow_defaults(settings);
            if followed {
                self.relink(settings);
                self.route_apps(settings);
            }
            self.heal_silent_inputs(settings);
            if restarted && !followed {
                self.relink(settings);
                self.route_apps(settings);
            }
            self.autoroute(settings);
            if self.check_moves() {
                // (0.16.0-beta.7: one moved back elsewhere is moved again now, not at the next change)
                self.route_apps(settings);
            }
        }
        // Something changed in PipeWire (an app started to play, a device came or went): acted on in this frame, within
        // 50 ms. (0.15.0-beta.27: until now only every half second, so an app starting to play, Chrome's new stream for
        // each video, played into Desktop at Desktop's volume for up to half a second before it was moved to its channel.
        // Looking is one number compared; the work is done only when it changed.)
        if self.control.generation() != self.generation {
            self.relink(settings);
            self.route_apps(settings);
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
        self.follow_voice(settings, &channels);
        // (0.16.0-beta.18: the meters show a channel lowered while you talk as loud as it is, not as it was before that)
        if self.ducked {
            for c in settings.channels.iter().filter(|c| settings.ducks(c)) {
                if let Some((out, _)) = channels.get_mut(&c.id) {
                    *out += DUCK_DB;
                }
            }
        }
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
                if l.errors.len() > 20 {
                    l.errors.remove(0); // (as error() keeps them)
                }
            }
        }
    }

    /// Lower music while I talk (0.15.0-beta.29): your voice is the microphone channel after its effects (so a closed
    /// Noise Gate is silence), louder than -40 dB; music goes back up 0.8 s after the last word.
    fn follow_voice(&mut self, settings: &Settings, channels: &BTreeMap<String, (f64, f64)>) {
        let want = settings.channels.iter().any(|c| settings.ducks(c)) && !settings.mic_muted && {
            let talking = settings
                .channels
                .iter()
                // (0.16.0-beta.12: your microphone's channel only; the sound of a capture card on a channel of its own
                // lowered the music too)
                .filter(|c| settings.default_mic().is_some_and(|m| m.id == c.id))
                .any(|c| channels.get(&c.id).is_some_and(|(after, _)| *after > -40.0));
            if talking {
                self.voice_heard = Some(Instant::now());
            }
            self.voice_heard
                .is_some_and(|t| t.elapsed() < std::time::Duration::from_millis(800))
        };
        if want != self.ducked {
            self.ducked = want;
            self.push_gains(settings);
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
}

#[cfg(test)]
mod tests {
    use super::*;

    fn demo() -> Settings {
        Settings::from_json(&serde_json::from_str(include_str!("demo.json")).unwrap())
    }

    /// (0.16.0-beta.7) removed and added again under the same name, a channel at 100% was silent
    #[test]
    fn a_channel_added_again_under_its_old_name_has_its_levels() {
        let mut data: Value = serde_json::from_str(include_str!("fresh.json")).unwrap();
        let mut g = GraphCore::new(48000, &[MONITOR.into(), STREAM.into(), FEED.into()]);
        let mut put = |data: &Value| {
            let s = Settings::from_json(data);
            g.set_channels(&s.channels.iter().map(|c| c.id.clone()).collect::<Vec<_>>());
            set_gains(&mut g, &s, false);
            g.channel_mut("music").map(|c| c.gains.clone())
        };
        for m in [MONITOR, STREAM] {
            crate::edit::set_level(&mut data, "music", m, 0.0);
            crate::edit::set_mute(&mut data, "music", m, false);
        }
        let before = put(&data).unwrap();
        crate::edit::remove_channel(&mut data, "music");
        assert!(put(&data).is_none());
        assert_eq!(crate::edit::add_channel(&mut data, "Music"), "music");
        let after = put(&data).unwrap();
        assert_eq!(after.get(MONITOR), Some(&1.0));
        assert_eq!(after, before);
    }

    /// (0.16.0-beta.7) Lower music while I talk reached You and Stream, but not what OBS records of Music on its own
    #[test]
    fn music_is_lowered_everywhere_while_you_talk() {
        let mut data: Value = serde_json::from_str(include_str!("fresh.json")).unwrap();
        data["duck_music"] = json!(true);
        let s = Settings::from_json(&data);
        let mut g = GraphCore::new(48000, &[MONITOR.into(), STREAM.into(), FEED.into()]);
        g.set_channels(&s.channels.iter().map(|c| c.id.clone()).collect::<Vec<_>>());
        let mut all = |id: &str, ducked: bool| {
            set_gains(&mut g, &s, ducked);
            let c = g.channel_mut(id).unwrap();
            [
                c.gains[MONITOR],
                c.gains[STREAM],
                c.gains[FEED],
                c.solo_gain.unwrap(),
            ]
        };
        let (up, down) = (all("music", false), all("music", true));
        for (u, d) in up.iter().zip(down) {
            assert!(
                *u > 0.0 && (d / u - db_to_linear(DUCK_DB)).abs() < 1e-9,
                "{up:?} {down:?}"
            );
        }
        assert_eq!(all("game", false), all("game", true));
    }

    /// (0.16.0-beta.18) any channel can be lowered while you talk, with music's own switch off; your microphone never is
    #[test]
    fn a_channel_chosen_for_it_is_lowered_while_you_talk() {
        let mut data: Value = serde_json::from_str(include_str!("fresh.json")).unwrap();
        let ducks = |data: &Value, id: &str| {
            let s = Settings::from_json(data);
            s.channels.iter().any(|c| c.id == id && s.ducks(c))
        };
        assert!(!ducks(&data, "game") && !ducks(&data, "music"));
        assert!(crate::edit::set_duck(&mut data, "game", true));
        assert!(ducks(&data, "game") && !ducks(&data, "music"));
        assert!(crate::edit::set_duck(&mut data, "mic", true));
        assert!(!ducks(&data, "mic"));
        assert!(crate::edit::set_duck(&mut data, "game", false));
        assert!(!ducks(&data, "game"));
        assert!(!crate::edit::set_duck(&mut data, "nowhere", true));
    }

    /// (0.16.0-beta.12) your default output and microphone were read once, as Sluice started
    #[test]
    fn the_default_device_follows_what_is_chosen_unplugged_and_plugged_in() {
        let dev = |name: &str, priority: i64| RealDevice {
            name: name.into(),
            output: true,
            priority,
        };
        let new = |names: &[&str]| names.iter().map(|n| n.to_string()).collect::<BTreeSet<_>>();
        let none = BTreeSet::new();
        let mut all = vec![
            dev("speakers", 1000),
            dev("hdmi", 600),
            dev("headset", 1100),
        ];
        all.push(RealDevice {
            name: "webcam".into(),
            output: false,
            priority: 2000,
        });
        let pick =
            |list: &[RealDevice], chosen: &str, now: Option<&str>, new: &BTreeSet<String>| {
                next_default(list, true, chosen, now, new).unwrap_or_default()
            };
        // one chosen in the desktop, whatever is in use or preferred
        assert_eq!(pick(&all, "hdmi", Some("speakers"), &none), "hdmi");
        // it is unplugged: what is in use stays, else the best; and it is used again when it is back
        assert_eq!(pick(&all, "gone", Some("speakers"), &none), "speakers");
        assert_eq!(pick(&all, "gone", Some("gone"), &none), "headset");
        assert_eq!(
            pick(&all[..2], "headset", Some("headset"), &none),
            "speakers"
        );
        assert_eq!(
            pick(&all, "headset", Some("speakers"), &new(&["headset"])),
            "headset"
        );
        // none chosen: a preferred one that was there all along changes nothing; one just plugged in is used
        assert_eq!(pick(&all, "", Some("speakers"), &none), "speakers");
        assert_eq!(
            pick(&all, "", Some("speakers"), &new(&["headset"])),
            "headset"
        );
        assert_eq!(
            pick(&all, "", Some("speakers"), &new(&["hdmi"])),
            "speakers"
        );
        // nothing is left (or only inputs)
        assert_eq!(
            next_default(&all[3..], true, "", Some("speakers"), &none),
            None
        );
        assert_eq!(
            next_default(&all, false, "", None, &none).as_deref(),
            Some("webcam")
        );
    }

    /// (0.16.0-beta.12) a game made Sluice move Wine's test of each sound device, 146 times in 29 seconds
    #[test]
    fn wine_trying_the_sound_devices_is_no_app() {
        assert!(is_device_test("winepulse device refresh", ""));
        assert!(is_device_test("Halo.exe", "format test stream"));
        assert!(!is_device_test("Halo.exe", "audio stream #1"));
    }

    /// (0.16.0-beta.12) the sound of an output is not a microphone; a second microphone or a capture card on a channel of its
    /// own is in what OBS's Desktop Audio gets, and "mute me everywhere" silences every microphone
    #[test]
    fn only_microphones_are_microphones_and_obs_gets_every_other_input() {
        let mut data: Value = serde_json::from_str(include_str!("fresh.json")).unwrap();
        for (id, device) in [
            ("game", "alsa_output.hdmi.monitor"),
            ("music", "alsa_input.guest"),
        ] {
            crate::edit::channel_mut(&mut data, id).unwrap()["devices"] = json!([device]);
        }
        let gains = |data: &Value, muted: bool, id: &str| {
            let mut s = Settings::from_json(data);
            s.mic_muted = muted;
            let mut g = GraphCore::new(
                48000,
                &[MONITOR.into(), STREAM.into(), FEED.into(), MIC_FEED.into()],
            );
            g.set_channels(&s.channels.iter().map(|c| c.id.clone()).collect::<Vec<_>>());
            set_gains(&mut g, &s, false);
            let c = g.channel_mut(id).unwrap();
            (c.gains[STREAM], c.gains[FEED])
        };
        let on = |g: (f64, f64)| (g.0 > 0.0, g.1 > 0.0);
        assert_eq!(on(gains(&data, false, "mic")), (true, false));
        assert_eq!(on(gains(&data, false, "game")), (true, true));
        assert_eq!(on(gains(&data, false, "music")), (true, true));
        assert_eq!(on(gains(&data, true, "mic")), (false, false));
        assert_eq!(on(gains(&data, true, "game")), (true, true));
        assert_eq!(on(gains(&data, true, "music")), (false, false));
        // with nothing on Mic, a channel with only an output's sound does not become your microphone
        crate::edit::channel_mut(&mut data, "mic").unwrap()["devices"] = json!([]);
        let s = Settings::from_json(&data);
        assert_eq!(s.voice_mic().map(|c| c.id.as_str()), Some("music"));
        crate::edit::channel_mut(&mut data, "music").unwrap()["devices"] = json!([]);
        assert!(Settings::from_json(&data).voice_mic().is_none());
    }

    fn rec(index: u32, app: &str, source: &str) -> Recording {
        Recording {
            index,
            app: app.into(),
            names: [app.to_lowercase()].into_iter().collect(),
            source: source.into(),
            pinned: false,
        }
    }

    #[test]
    fn obs_desktop_audio_gets_the_feed_until_it_records_a_part_of_broadcast() {
        let none = BTreeSet::new();
        let parts: BTreeSet<String> = ["sluice_solo_game_mic".to_string()].into_iter().collect();
        let only_desktop = [rec(5, "obs", "sluice_desktop")];
        let m = plan_moves(
            &only_desktop,
            &MovePlan {
                desktop_sink: "sluice_desktop",
                part_nodes: &parts,
                raw_mics: &none,
                mic_target: None,
                obs_auto: true,
                voice_auto: true,
                skip: &[],
            },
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
            &MovePlan {
                desktop_sink: "sluice_desktop",
                part_nodes: &parts,
                raw_mics: &none,
                mic_target: None,
                obs_auto: true,
                voice_auto: true,
                skip: &[],
            },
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
                &MovePlan {
                    desktop_sink: "sluice_desktop",
                    part_nodes: &parts,
                    raw_mics: &none,
                    mic_target: None,
                    obs_auto: false,
                    voice_auto: true,
                    skip: &[]
                }
            )[0]
            .2,
            "obs-back"
        );
        assert!(plan_moves(
            &only_desktop,
            &MovePlan {
                desktop_sink: "sluice_desktop",
                part_nodes: &parts,
                raw_mics: &none,
                mic_target: None,
                obs_auto: false,
                voice_auto: true,
                skip: &[]
            }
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
            &MovePlan {
                desktop_sink: "sluice_desktop",
                part_nodes: &BTreeSet::new(),
                raw_mics: &raw,
                mic_target: Some("sluice_solo_mic_mic"),
                obs_auto: true,
                voice_auto: true,
                skip: &["discord".into()],
            },
        );
        assert_eq!(m.len(), 1);
        assert_eq!(
            (m[0].0, m[0].1.as_deref(), m[0].2),
            (7, Some("sluice_solo_mic_mic"), "mic")
        );
        assert!(plan_moves(
            &recs,
            &MovePlan {
                desktop_sink: "sluice_desktop",
                part_nodes: &BTreeSet::new(),
                raw_mics: &raw,
                mic_target: Some("sluice_solo_mic_mic"),
                obs_auto: true,
                voice_auto: false,
                skip: &[]
            }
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

    /// (0.16.0-beta.8) muting the microphone's Stream was shown, and OBS, recording Sluice: Mic, still heard it
    #[test]
    fn muting_the_microphones_stream_mutes_it_in_obs_and_not_in_voice_chats() {
        let mut data: Value = serde_json::from_str(include_str!("fresh.json")).unwrap();
        let mut g = GraphCore::new(
            48000,
            &[MONITOR.into(), STREAM.into(), FEED.into(), MIC_FEED.into()],
        );
        // (what OBS gets of the microphone, what voice chats get)
        let mut heard = |data: &Value| {
            let s = Settings::from_json(data);
            g.set_channels(&s.channels.iter().map(|c| c.id.clone()).collect::<Vec<_>>());
            set_gains(&mut g, &s, false);
            let others: f64 = s
                .channels
                .iter()
                .filter(|c| c.id != "mic")
                .map(|c| g.channel_mut(&c.id).unwrap().gains[MIC_FEED])
                .sum();
            assert_eq!(others, 0.0, "only the microphone is in its feed");
            let master = g.mix_mut(MIC_FEED).unwrap().gain;
            let c = g.channel_mut("mic").unwrap();
            (c.gains[MIC_FEED] * master, c.solo_gain.unwrap())
        };
        assert_eq!(heard(&data), (1.0, 1.0));
        crate::edit::set_mute(&mut data, "mic", STREAM, true);
        assert_eq!(heard(&data), (0.0, 1.0));
        crate::edit::set_mute(&mut data, "mic", STREAM, false);
        // its Stream level
        crate::edit::set_level(&mut data, "mic", STREAM, -6.0);
        let (obs, chat) = heard(&data);
        assert!((obs - db_to_linear(-6.0)).abs() < 1e-9 && chat == 1.0);
        crate::edit::set_level(&mut data, "mic", STREAM, 0.0);
        // the whole Stream muted
        crate::edit::set_mix_mute(&mut data, STREAM, true);
        assert_eq!(heard(&data), (0.0, 1.0));
        crate::edit::set_mix_mute(&mut data, STREAM, false);
        // Mute my microphone: everywhere
        data["mic_muted"] = json!(true);
        assert_eq!(heard(&data), (0.0, 0.0));
    }

    /// (0.16.0-beta.10) the microphone's third mute: voice chats do not hear you, your stream and you do
    #[test]
    fn muting_the_microphone_in_voice_chats_leaves_the_stream_and_the_others_alone() {
        let mut data: Value = serde_json::from_str(include_str!("fresh.json")).unwrap();
        crate::edit::set_mute(&mut data, "mic", "chat", true);
        crate::edit::set_mute(&mut data, "mic", MONITOR, false);
        let mut g = GraphCore::new(
            48000,
            &[MONITOR.into(), STREAM.into(), FEED.into(), MIC_FEED.into()],
        );
        let s = Settings::from_json(&data);
        g.set_channels(&s.channels.iter().map(|c| c.id.clone()).collect::<Vec<_>>());
        set_gains(&mut g, &s, false);
        let c = g.channel_mut("mic").unwrap();
        assert_eq!(c.solo_gain, Some(0.0), "what voice chats record");
        assert_eq!(c.gains[MIC_FEED], 1.0, "OBS's copy");
        assert_eq!((c.gains[MONITOR], c.gains[STREAM]), (1.0, 1.0));
        crate::edit::set_mute(&mut data, "mic", "chat", false);
        set_gains(&mut g, &Settings::from_json(&data), false);
        assert_eq!(g.channel_mut("mic").unwrap().solo_gain, Some(1.0));
        // on a channel that is not the voice microphone it means nothing
        let gain = |data: &Value| {
            let s = Settings::from_json(data);
            let game = s.channels.iter().find(|c| c.id == "game").unwrap();
            s.own_device_gain(game)
        };
        let was = gain(&data);
        crate::edit::set_mute(&mut data, "game", "chat", true);
        assert!(was > 0.0 && gain(&data) == was);
    }

    /// (0.16.0-beta.8) a second microphone or a capture card is not the one voice chats hear, so its own device follows Stream
    #[test]
    fn a_second_input_channels_own_device_follows_stream() {
        let mut data: Value = serde_json::from_str(include_str!("fresh.json")).unwrap();
        let id = crate::edit::add_channel(&mut data, "Capture card");
        crate::edit::channel_mut(&mut data, &id).unwrap()["devices"] = json!(["alsa_input.card"]);
        crate::edit::set_mute(&mut data, &id, STREAM, true);
        let s = Settings::from_json(&data);
        let c = s.channels.iter().find(|c| c.id == id).unwrap();
        assert_eq!(s.voice_mic().unwrap().id, "mic");
        assert_eq!(s.own_device_gain(c), 0.0);
        assert_eq!(s.own_device_gain(s.voice_mic().unwrap()), 1.0);
    }

    #[test]
    fn obs_recording_sluice_mic_is_given_its_own_copy_whatever_else_it_records() {
        let parts: BTreeSet<String> = ["sluice_solo_game_mic".to_string()].into_iter().collect();
        let none = BTreeSet::new();
        for obs_auto in [true, false] {
            let recs = [
                rec(5, "obs", "sluice_solo_mic_mic"),
                rec(6, "obs", "sluice_solo_game_mic"),
                rec(7, "discord", "sluice_solo_mic_mic"),
                rec(8, "obs", MIC_FEED_SOURCE),
            ];
            let m = plan_moves(
                &recs,
                &MovePlan {
                    desktop_sink: "sluice_desktop",
                    part_nodes: &parts,
                    raw_mics: &none,
                    mic_target: Some("sluice_solo_mic_mic"),
                    obs_auto,
                    voice_auto: true,
                    skip: &[],
                },
            );
            assert_eq!(m.len(), 1, "{m:?}");
            assert_eq!(
                (m[0].0, m[0].1.as_deref(), m[0].2),
                (5, Some(MIC_FEED_SOURCE), "obs-mic")
            );
        }
        // and your microphone in OBS does not count as setting up a source per channel: Desktop Audio keeps the feed
        let m = plan_moves(
            &[
                rec(5, "obs", MIC_FEED_SOURCE),
                rec(6, "obs", "sluice_desktop"),
            ],
            &MovePlan {
                desktop_sink: "sluice_desktop",
                part_nodes: &parts,
                raw_mics: &none,
                mic_target: Some("sluice_solo_mic_mic"),
                obs_auto: true,
                voice_auto: true,
                skip: &[],
            },
        );
        assert_eq!(m.len(), 1);
        assert_eq!(m[0].1.as_deref(), Some(FEED_SINK));
    }

    /// (0.16.0-beta.15) OBS says of a device chosen by name that it is not to be moved. Asked all the same, WirePlumber made a
    /// second link beside the first: OBS had your microphone twice, one of them not muted with your stream
    #[test]
    fn a_recording_that_is_not_to_be_moved_is_never_asked_to() {
        let snap = |full: bool, extra: &str| {
            let mut node = json!({"id": 9, "full": full, "media.class": "Stream/Input/Audio", "node.name": "OBS",
                "application.process.binary": "obs"});
            if !extra.is_empty() {
                node[extra] = json!("true");
            }
            json!({"nodes": [{"id": 1, "full": true, "node.name": "sluice_solo_mic_mic"}, node],
                "links": [{"id": 3, "out_node": 1, "out_port": 1, "in_node": 9, "in_port": 2}]})
        };
        let none = BTreeSet::new();
        let moves = |snap: &Value| {
            plan_moves(
                &recordings(snap),
                &MovePlan {
                    desktop_sink: "sluice_desktop",
                    part_nodes: &none,
                    raw_mics: &none,
                    mic_target: Some("sluice_solo_mic_mic"),
                    obs_auto: true,
                    voice_auto: true,
                    skip: &[],
                },
            )
            .len()
        };
        assert_eq!(moves(&snap(true, "")), 1, "OBS on Default is moved");
        assert_eq!(moves(&snap(true, "node.dont-reconnect")), 0);
        assert_eq!(moves(&snap(true, "node.dont-move")), 0);
        assert_eq!(moves(&snap(false, "")), 0, "not known yet");
        let r = recordings(&snap(true, "node.dont-reconnect"));
        assert!(r[0].pinned && r[0].source == "sluice_solo_mic_mic");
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
