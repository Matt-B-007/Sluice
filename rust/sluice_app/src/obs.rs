// SPDX-License-Identifier: GPL-3.0-or-later
//! The connection to OBS: OBS's WebSocket server, found from OBS's own settings
//! (installed normally, as a Flatpak or as a Snap), so you type nothing. The password is read from OBS's file each time
//! and passed on to OBS; Sluice keeps it nowhere: not in its settings, its log or a report.
//!
//! What the window gets: whether OBS is connected and live (streaming, recording), and OBS's sound sources: which of
//! Sluice's devices each records, its mute. The frames, the handshake and the sign-in are the service's
//! (sluice_dsp::service::obs).

use std::io::{Read, Write};
use std::net::TcpStream;
use std::path::{Path, PathBuf};
use std::sync::mpsc::{Receiver, Sender};
use std::sync::{Arc, Mutex};
use std::time::Duration;

use serde_json::{json, Value};
use sluice_dsp::service::obs as ws;

pub const DEFAULT_PORT: u16 = 4455;
const HELLO: u64 = 0;
const IDENTIFY: u64 = 1;
const IDENTIFIED: u64 = 2;
const EVENT: u64 = 5;
const REQUEST: u64 = 6;
const RESPONSE: u64 = 7;
const EVENTS_USUAL: u64 = 1 | (1 << 3) | (1 << 6); // general, inputs, outputs
const EVENTS_ACTIVE: u64 = 1 << 17; // a source comes into, or goes out of, what is live (0.16.0-beta.18: with the scene)
const EVENTS_METERS: u64 = 1 << 16; // each source's sound level, about twenty times a second (0.15.0-beta.21)
const CONFIG_PLACES: [(&str, &str); 3] = [
    ("installed normally", ".config/obs-studio"),
    (
        "Flatpak",
        ".var/app/com.obsproject.Studio/config/obs-studio",
    ),
    ("Snap", "snap/obs-studio/current/.config/obs-studio"),
];

/// OBS's WebSocket server as OBS's own settings describe it. (The password is only ever handed to OBS.)
#[derive(Clone, Default)]
pub struct ServerSettings {
    pub found: bool,
    pub place: String,
    pub known: bool,
    pub enabled: bool,
    pub port: u16,
    pub auth: bool,
    password: String,
}

impl std::fmt::Debug for ServerSettings {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        // (never the password)
        write!(
            f,
            "ServerSettings {{ found: {}, place: {:?}, enabled: {}, port: {}, auth: {} }}",
            self.found, self.place, self.enabled, self.port, self.auth
        )
    }
}

fn from_json(path: &Path) -> Option<Value> {
    let v: Value = serde_json::from_str(&std::fs::read_to_string(path).ok()?).ok()?;
    Some(json!({
        "enabled": v.get("server_enabled").or(v.get("enabled")).cloned().unwrap_or(Value::Bool(false)),
        "port": v.get("server_port").or(v.get("port")).cloned().unwrap_or(Value::Null),
        "auth": v.get("auth_required").or(v.get("auth")).cloned().unwrap_or(Value::Bool(true)),
        "password": v.get("server_password").or(v.get("password")).cloned().unwrap_or(Value::Null),
    }))
}

fn from_ini(path: &Path) -> Option<Value> {
    let text = std::fs::read_to_string(path).ok()?;
    let mut inside = false;
    let mut out = serde_json::Map::new();
    for line in text.lines() {
        let line = line.trim();
        if line.starts_with('[') {
            inside = line == "[OBSWebSocket]";
            continue;
        }
        if !inside {
            continue;
        }
        if let Some((k, v)) = line.split_once('=') {
            let v = v.trim();
            match k.trim() {
                "ServerEnabled" => out.insert("enabled".into(), json!(v == "true")),
                "ServerPort" => out.insert(
                    "port".into(),
                    json!(v.parse::<u64>().unwrap_or(DEFAULT_PORT as u64)),
                ),
                "AuthRequired" => out.insert("auth".into(), json!(v == "true")),
                "ServerPassword" => out.insert("password".into(), json!(v)),
                _ => None,
            };
        }
    }
    if out.is_empty() {
        None
    } else {
        Some(Value::Object(out))
    }
}

/// Reads OBS's WebSocket settings from one of its files.
type Reader = fn(&Path) -> Option<Value>;

/// OBS's WebSocket server settings from OBS's files; of several installs, the one whose settings were written last.
pub fn read_settings(home: &Path) -> ServerSettings {
    let mut best: Option<(std::time::SystemTime, &str, Value)> = None;
    let mut found_place = "";
    for (place, relative) in CONFIG_PLACES {
        let root = home.join(relative);
        if !root.is_dir() {
            continue;
        }
        if found_place.is_empty() {
            found_place = place;
        }
        let candidates: [(PathBuf, Reader); 3] = [
            (
                root.join("plugin_config/obs-websocket/config.json"),
                from_json,
            ),
            (root.join("user.ini"), from_ini),
            (root.join("global.ini"), from_ini),
        ];
        for (path, reader) in candidates {
            let Some(values) = (if path.is_file() { reader(&path) } else { None }) else {
                continue;
            };
            let stamp = std::fs::metadata(&path)
                .and_then(|m| m.modified())
                .unwrap_or(std::time::UNIX_EPOCH);
            if best.as_ref().map(|(s, _, _)| stamp > *s).unwrap_or(true) {
                best = Some((stamp, place, values));
            }
            break;
        }
    }
    let Some((_, place, values)) = best else {
        return ServerSettings {
            found: !found_place.is_empty(),
            place: found_place.into(),
            port: DEFAULT_PORT,
            ..Default::default()
        };
    };
    let port = values["port"]
        .as_u64()
        .filter(|p| (1..=65535).contains(p))
        .unwrap_or(DEFAULT_PORT as u64) as u16;
    ServerSettings {
        found: true,
        place: place.into(),
        known: true,
        enabled: values["enabled"].as_bool().unwrap_or(false),
        port,
        auth: values["auth"].as_bool().unwrap_or(true),
        password: values["password"].as_str().unwrap_or("").to_string(),
    }
}

/// What the window shows of OBS.
#[derive(Clone, Debug, Default)]
pub struct State {
    /// off, no-obs, disabled, not-running, connecting, connected, wrong-password, failed
    pub status: String,
    pub detail: String,
    pub version: String,
    pub streaming: bool,
    pub recording: bool,
    /// since when it streams and records (0.16.0-beta.18), for "Live 1:24:10"
    pub streaming_since: Option<std::time::Instant>,
    pub recording_since: Option<std::time::Instant>,
    pub sources: std::collections::BTreeMap<String, Source>,
}

/// One of OBS's sound sources (0.15.0-beta.21: its fader, its sound and whether you hear it).
#[derive(Clone, Debug, Default)]
pub struct Source {
    pub kind: String,
    /// the device it records ("" for a media or browser source)
    pub device: String,
    pub muted: bool,
    /// OBS's fader for it, in dB (0 = as it comes)
    pub volume_db: f64,
    /// its loudest moment just now, in dB (-90 = silence)
    pub level_db: f64,
    /// OBS_MONITORING_TYPE_NONE, _MONITOR_ONLY or _MONITOR_AND_OUTPUT
    pub monitor: String,
    /// not in the scene that is live, so nobody watching hears it (0.16.0-beta.18)
    pub away: bool,
}

/// Before the name of a device a source is about to be opened on again. No device is called that, and if Sluice stops just
/// then, the source still says which one it belongs to.
const NOT_THERE: &str = "sluice_not_there.";

fn ask_device(
    conn: &mut Conn,
    waiting: &mut std::collections::HashMap<String, (String, String)>,
    kind: &str,
    name: &str,
) {
    if let Ok(id) = conn.request(kind, json!({"inputName": name})) {
        waiting.insert(id, (kind.to_string(), name.to_string()));
    }
}

/// What SetInputSettings is asked with, to put a source on a device.
fn on_device(name: &str, device: &str) -> Value {
    json!({"inputName": name, "inputSettings": {"device_id": device}, "overlay": true})
}

/// (0.16.0-beta.15) The sources of OBS's that record one of Sluice's devices by name: (source, device).
pub fn from_sluice(state: &Value) -> Vec<(String, String)> {
    state["sources"]
        .as_array()
        .into_iter()
        .flatten()
        .filter(|s| s["kind"].as_str().is_some_and(|k| k.starts_with("pulse_")))
        .filter_map(|s| {
            let device = s["device"].as_str().filter(|d| d.starts_with("sluice_"))?;
            Some((s["name"].as_str()?.to_string(), device.to_string()))
        })
        .collect()
}

impl State {
    /// OBS started, or stopped, streaming. `ms`: how long it had been, when OBS says so.
    fn streams(&mut self, on: bool, ms: Option<f64>) {
        self.streaming = on;
        self.streaming_since = since(on, ms, self.streaming_since);
    }
    fn records(&mut self, on: bool, ms: Option<f64>) {
        self.recording = on;
        self.recording_since = since(on, ms, self.recording_since);
    }
    pub fn to_json(&self) -> Value {
        // (of the stream while there is one, else of the recording)
        let live = if self.streaming {
            self.streaming_since
        } else {
            self.recording_since
        };
        json!({
            "status": self.status, "detail": self.detail, "version": self.version,
            "streaming": self.streaming, "recording": self.recording,
            "live_seconds": live.map_or(0, |t| t.elapsed().as_secs()),
            "sources": self.sources.iter().map(|(n, x)| json!({"name": n, "kind": x.kind, "device": x.device, "muted": x.muted,
                "volume_db": x.volume_db, "level_db": x.level_db, "hear": x.monitor != "OBS_MONITORING_TYPE_NONE" && !x.monitor.is_empty(),
                "monitor": x.monitor, "away": x.away}))
                .collect::<Vec<_>>(),
        })
    }
}

/// When an output started: as long ago as OBS says, else now, unless that was known already.
fn since(on: bool, ms: Option<f64>, was: Option<std::time::Instant>) -> Option<std::time::Instant> {
    let now = std::time::Instant::now();
    match (on, ms) {
        (false, _) => None,
        (true, Some(ms)) => now
            .checked_sub(Duration::from_millis(ms.max(0.0) as u64))
            .or(Some(now)),
        (true, None) => was.or(Some(now)),
    }
}

/// Asks the connection to do something.
pub enum Ask {
    SetMute(String, bool),
    /// a source's fader, in dB
    SetVolume(String, f64),
    /// whether you hear a source (Monitor and Output) or not (no monitoring)
    SetHear(String, bool),
    /// the device a source records (0.16.0-beta.15), by its PipeWire name
    SetDevice(String, String),
    /// a source that lost its device, opened again on it: (source, device)
    OpenAgain(String, String),
    Stop,
}

pub struct Obs {
    pub state: Arc<Mutex<State>>,
    tx: Sender<Ask>,
}

impl Obs {
    /// Connects in the background (and again every ten seconds while OBS is not there).
    pub fn start() -> Obs {
        let state = Arc::new(Mutex::new(State {
            status: "connecting".into(),
            ..Default::default()
        }));
        let (tx, rx) = std::sync::mpsc::channel();
        let s = state.clone();
        let _ = std::thread::Builder::new()
            .name("sluice-obs".into())
            .spawn(move || run(s, rx));
        Obs { state, tx }
    }
    pub fn ask(&self, a: Ask) {
        let _ = self.tx.send(a);
    }
    pub fn state(&self) -> State {
        self.state.lock().map(|s| s.clone()).unwrap_or_default()
    }
}

impl Drop for Obs {
    fn drop(&mut self) {
        let _ = self.tx.send(Ask::Stop);
    }
}

fn set(state: &Arc<Mutex<State>>, f: impl FnOnce(&mut State)) {
    if let Ok(mut s) = state.lock() {
        f(&mut s);
    }
}

fn run(state: Arc<Mutex<State>>, rx: Receiver<Ask>) {
    let home = crate::paths::home();
    loop {
        let settings = read_settings(&home);
        let outcome = if !settings.found {
            set(&state, |s| {
                s.status = "no-obs".into();
                s.detail = "OBS's settings were not found on this computer".into();
            });
            Ok(())
        } else if settings.known && !settings.enabled {
            set(&state, |s| {
                s.status = "disabled".into();
                s.detail =
                    "OBS's WebSocket server is off (OBS › Tools › WebSocket Server Settings)"
                        .into();
            });
            Ok(())
        } else {
            session(&state, &settings, &rx)
        };
        match outcome {
            Err(Some(stop)) if stop == "stop" => return,
            Err(Some(e)) if e == CLOSED => set(&state, |s| {
                s.status = "not-running".into();
                s.detail = "OBS was closed (Sluice connects again when it opens)".into();
                s.streams(false, None);
                s.records(false, None);
            }),
            Err(Some(e)) => set(&state, |s| {
                if s.status != "wrong-password" {
                    s.status = "failed".into();
                    s.detail = e;
                }
            }),
            _ => {}
        }
        // wait ten seconds before looking again (or stop)
        match rx.recv_timeout(Duration::from_secs(10)) {
            Ok(Ask::Stop) | Err(std::sync::mpsc::RecvTimeoutError::Disconnected) => return,
            _ => {}
        }
    }
}

/// What a connection that OBS ended (OBS quit) reads as.
const CLOSED: &str = "OBS closed the connection";

struct Conn {
    stream: TcpStream,
    reader: ws::FrameReader,
    next_id: u64,
}

impl Conn {
    fn send(&mut self, op: u64, data: Value) -> std::io::Result<()> {
        let mut mask = [0u8; 4];
        if let Ok(mut f) = std::fs::File::open("/dev/urandom") {
            let _ = f.read_exact(&mut mask);
        }
        let payload = json!({"op": op, "d": data}).to_string();
        self.stream
            .write_all(&ws::encode_frame(0x1, payload.as_bytes(), &mask))
    }
    fn request(&mut self, kind: &str, data: Value) -> std::io::Result<String> {
        self.next_id += 1;
        let id = format!("s{}", self.next_id);
        let mut d = json!({"requestType": kind, "requestId": id});
        if !data.is_null() {
            d["requestData"] = data;
        }
        self.send(REQUEST, d)?;
        Ok(id)
    }
    /// The messages waiting (op, data), or an error when the connection ended.
    fn read(&mut self) -> Result<Vec<(u64, Value)>, String> {
        let mut buf = [0u8; 65536];
        match self.stream.read(&mut buf) {
            Ok(0) => Err(CLOSED.into()),
            Ok(n) => {
                let mut out = Vec::new();
                for (opcode, payload) in self.reader.feed(&buf[..n]) {
                    if opcode == 0x8 {
                        // 4009: OBS did not take the password
                        let code = if payload.len() >= 2 {
                            u16::from_be_bytes([payload[0], payload[1]])
                        } else {
                            0
                        };
                        return Err(if code == 4009 {
                            "wrong-password".into()
                        } else {
                            CLOSED.into()
                        });
                    }
                    if opcode != 0x1 {
                        continue;
                    }
                    if let Ok(v) = serde_json::from_slice::<Value>(&payload) {
                        if let Some(op) = v["op"].as_u64() {
                            out.push((op, v["d"].clone()));
                        }
                    }
                }
                if !self.reader.error.is_empty() {
                    return Err(self.reader.error.clone());
                }
                Ok(out)
            }
            Err(e)
                if matches!(
                    e.kind(),
                    std::io::ErrorKind::WouldBlock | std::io::ErrorKind::TimedOut
                ) =>
            {
                Ok(Vec::new())
            }
            Err(e) => Err(e.to_string()),
        }
    }
}

/// OBS's meter for a source (for each channel: [magnitude, peak, input peak], 0..1) as the loudest peak in dB.
pub fn meter_db(levels: &Value) -> f64 {
    let peak = levels
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(|ch| ch.get(1).and_then(Value::as_f64))
        .fold(0.0_f64, f64::max);
    if peak <= 0.0 {
        -90.0
    } else {
        (20.0 * peak.log10()).max(-90.0)
    }
}

/// Whether an OBS source of this kind has sound of its own. (0.16.0-beta.12: ALSA's, JACK's and those of the PipeWire audio
/// plugin as well, "pipewire_audio_application_capture" and the like; the On air panel did not list them.)
fn has_sound(kind: &str) -> bool {
    [
        "pulse",
        "ffmpeg",
        "browser",
        "vlc",
        "pipewire_audio",
        "alsa",
        "jack",
        "ndi",
    ]
    .iter()
    .any(|k| kind.contains(k))
}

fn new_key() -> String {
    use base64::Engine;
    let mut b = [0u8; 16];
    if let Ok(mut f) = std::fs::File::open("/dev/urandom") {
        let _ = f.read_exact(&mut b);
    }
    base64::engine::general_purpose::STANDARD.encode(b)
}

/// One connection, until it ends. Err(Some("stop")) when asked to stop.
fn session(
    state: &Arc<Mutex<State>>,
    settings: &ServerSettings,
    rx: &Receiver<Ask>,
) -> Result<(), Option<String>> {
    // (0.16.0-beta.12: not on every try. Every ten seconds "OBS needs its password" went to "OBS not connected" and back.)
    set(state, |s| {
        if s.status.is_empty() {
            s.status = "connecting".into();
        }
    });
    let addr = format!("127.0.0.1:{}", settings.port);
    let Ok(stream) = TcpStream::connect_timeout(
        &addr.parse().map_err(|_| Some("bad address".to_string()))?,
        Duration::from_secs(2),
    ) else {
        // (not a failure: OBS is closed, and Sluice looks again in ten seconds. 0.15.0-beta.22: this was "failed", and the
        // bug report left out why)
        set(state, |s| {
            s.status = "not-running".into();
            s.detail = "OBS is not open (Sluice connects when it opens)".into();
        });
        return Ok(());
    };
    stream
        .set_read_timeout(Some(Duration::from_millis(200)))
        .ok();
    let key = new_key();
    let mut s = stream.try_clone().map_err(|e| Some(e.to_string()))?;
    let hello = format!(
        "GET / HTTP/1.1\r\nHost: {addr}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Protocol: obswebsocket.json\r\n\r\n"
    );
    s.write_all(hello.as_bytes())
        .map_err(|e| Some(e.to_string()))?;
    let mut reply = Vec::new();
    let started = std::time::Instant::now();
    while !reply.windows(4).any(|w| w == b"\r\n\r\n") && started.elapsed() < Duration::from_secs(3)
    {
        let mut b = [0u8; 1024];
        match s.read(&mut b) {
            Ok(0) => break,
            Ok(n) => reply.extend_from_slice(&b[..n]),
            Err(_) => {}
        }
    }
    let end = reply
        .windows(4)
        .position(|w| w == b"\r\n\r\n")
        .map(|p| p + 4)
        .unwrap_or(reply.len());
    if let Some(problem) = ws::check_handshake(&reply[..end], &key) {
        return Err(Some(format!("OBS did not take the connection ({problem})")));
    }
    let mut conn = Conn {
        stream,
        reader: ws::FrameReader::default(),
        next_id: 0,
    };
    let extra = reply[end..].to_vec();
    let mut pending: Vec<(u64, Value)> = Vec::new();
    for (opcode, payload) in conn.reader.feed(&extra) {
        if opcode == 0x1 {
            if let Ok(v) = serde_json::from_slice::<Value>(&payload) {
                pending.push((v["op"].as_u64().unwrap_or(99), v["d"].clone()));
            }
        }
    }
    let mut identified = false;
    let mut opening: Vec<(std::time::Instant, String, String)> = vec![];
    let mut checking: std::collections::HashMap<String, String> = std::collections::HashMap::new();
    let mut waiting: std::collections::HashMap<String, (String, String)> =
        std::collections::HashMap::new(); // id -> (kind, input)
    loop {
        // what the window asked for
        while let Ok(ask) = rx.try_recv() {
            match ask {
                Ask::Stop => {
                    // (one half way is finished first)
                    for (_, name, device) in &opening {
                        let _ = conn.request("SetInputSettings", on_device(name, device));
                    }
                    return Err(Some("stop".into()));
                }
                Ask::SetMute(name, muted) if identified => {
                    let _ = conn.request(
                        "SetInputMute",
                        json!({"inputName": name, "inputMuted": muted}),
                    );
                }
                Ask::SetVolume(name, db) if identified => {
                    let _ = conn.request(
                        "SetInputVolume",
                        json!({"inputName": name, "inputVolumeDb": db.clamp(-100.0, 26.0)}),
                    );
                }
                Ask::SetHear(name, hear) if identified => {
                    let kind = if hear {
                        "OBS_MONITORING_TYPE_MONITOR_AND_OUTPUT"
                    } else {
                        "OBS_MONITORING_TYPE_NONE"
                    };
                    let _ = conn.request(
                        "SetInputAudioMonitorType",
                        json!({"inputName": name, "monitorType": kind}),
                    );
                }
                Ask::SetDevice(name, device) if identified => {
                    let _ = conn.request("SetInputSettings", on_device(&name, &device));
                    // (OBS 30 does not say that a source's device changed)
                    ask_device(&mut conn, &mut waiting, "GetInputSettings", &name);
                }
                // (OBS opens a source again only when its device changes, and one it lost still has the same name: first one
                // that is not there, and a second later the right one. At once, OBS 30 kept both open; and by way of
                // Default, a microphone muted on the stream was heard for that second. What it is set to is asked first: it
                // may have been changed in OBS since, and is then not touched.)
                Ask::OpenAgain(name, device) if identified => {
                    checking.insert(name.clone(), device);
                    ask_device(&mut conn, &mut waiting, "GetInputSettings", &name);
                }
                _ => {}
            }
        }
        opening.retain(|(at, name, device)| {
            let wait = std::time::Instant::now() < *at;
            if !wait {
                let _ = conn.request("SetInputSettings", on_device(name, device));
            }
            wait
        });
        let mut messages = std::mem::take(&mut pending);
        match conn.read() {
            Ok(m) => messages.extend(m),
            Err(e) => {
                let wrong = e == "wrong-password";
                set(state, |s| {
                    s.status = if wrong {
                        "wrong-password".into()
                    } else {
                        "failed".into()
                    };
                    s.detail = if wrong {
                        "OBS did not take the password in its own settings".into()
                    } else {
                        e.clone()
                    };
                    s.sources.clear();
                    s.streams(false, None);
                    s.records(false, None);
                });
                return Err(Some(e));
            }
        }
        for (op, d) in messages {
            match op {
                HELLO => {
                    let mut data = json!({"rpcVersion": 1, "eventSubscriptions": EVENTS_USUAL | EVENTS_METERS | EVENTS_ACTIVE});
                    if let Some(auth) = d.get("authentication") {
                        data["authentication"] = json!(ws::auth_string(
                            &settings.password,
                            auth["salt"].as_str().unwrap_or(""),
                            auth["challenge"].as_str().unwrap_or("")
                        ));
                    }
                    conn.send(IDENTIFY, data).map_err(|e| Some(e.to_string()))?;
                }
                IDENTIFIED => {
                    identified = true;
                    set(state, |s| {
                        s.status = "connected".into();
                        s.detail.clear();
                    });
                    for (kind, data) in [
                        ("GetVersion", Value::Null),
                        ("GetInputList", Value::Null),
                        ("GetStreamStatus", Value::Null),
                        ("GetRecordStatus", Value::Null),
                    ] {
                        if let Ok(id) = conn.request(kind, data) {
                            waiting.insert(id, (kind.to_string(), String::new()));
                        }
                    }
                }
                RESPONSE => {
                    let id = d["requestId"].as_str().unwrap_or("").to_string();
                    let Some((kind, input)) = waiting.remove(&id) else {
                        continue;
                    };
                    let r = &d["responseData"];
                    match kind.as_str() {
                        "GetVersion" => set(state, |s| {
                            s.version = r["obsVersion"].as_str().unwrap_or("").to_string()
                        }),
                        "GetStreamStatus" => set(state, |s| {
                            s.streams(
                                r["outputActive"].as_bool().unwrap_or(false),
                                r["outputDuration"].as_f64(),
                            )
                        }),
                        "GetRecordStatus" => set(state, |s| {
                            s.records(
                                r["outputActive"].as_bool().unwrap_or(false),
                                r["outputDuration"].as_f64(),
                            )
                        }),
                        "GetInputList" => {
                            // (0.16.0-beta.12: those that are gone go, and the rest stay as they are. The list was emptied
                            // each time a source changed in OBS, and the On air panel's sliders with it, one of them maybe
                            // just being dragged.)
                            let there: Vec<String> = r["inputs"]
                                .as_array()
                                .into_iter()
                                .flatten()
                                .filter_map(|i| i["inputName"].as_str().map(str::to_string))
                                .collect();
                            set(state, |s| s.sources.retain(|n, _| there.contains(n)));
                            for i in r["inputs"].as_array().into_iter().flatten() {
                                let name = i["inputName"].as_str().unwrap_or("").to_string();
                                let kind = i["inputKind"].as_str().unwrap_or("").to_string();
                                if !has_sound(&kind) {
                                    continue; // (only the sources with sound)
                                }
                                set(state, |s| {
                                    s.sources
                                        .entry(name.clone())
                                        .or_insert_with(|| Source {
                                            level_db: -90.0,
                                            ..Default::default()
                                        })
                                        .kind = kind.clone();
                                });
                                for (ask, data) in [
                                    ("GetInputMute", json!({"inputName": name})),
                                    ("GetInputSettings", json!({"inputName": name})),
                                    ("GetInputVolume", json!({"inputName": name})),
                                    ("GetInputAudioMonitorType", json!({"inputName": name})),
                                    ("GetSourceActive", json!({"sourceName": name})),
                                ] {
                                    if let Ok(id) = conn.request(ask, data) {
                                        waiting.insert(id, (ask.to_string(), name.clone()));
                                    }
                                }
                            }
                        }
                        "GetInputMute" => set(state, |s| {
                            if let Some(src) = s.sources.get_mut(&input) {
                                src.muted = r["inputMuted"].as_bool().unwrap_or(false);
                            }
                        }),
                        "GetInputSettings" => {
                            let set_to = r["inputSettings"]["device_id"]
                                .as_str()
                                .or_else(|| r["inputSettings"]["TargetName"].as_str())
                                .unwrap_or("");
                            let device = set_to.strip_prefix(NOT_THERE).unwrap_or(set_to);
                            set(state, |s| {
                                if let Some(src) = s.sources.get_mut(&input) {
                                    src.device = device.to_string();
                                }
                            });
                            if checking.remove(&input).is_some_and(|d| d == device) {
                                crate::note!(
                                    "sluice: OBS had lost {device}; its source “{input}” is opened again"
                                );
                                let gone = format!("{NOT_THERE}{device}");
                                let _ = conn.request("SetInputSettings", on_device(&input, &gone));
                                opening.push((
                                    std::time::Instant::now() + Duration::from_secs(1),
                                    input.clone(),
                                    device.to_string(),
                                ));
                            }
                        }
                        "GetSourceActive" => set(state, |s| {
                            if let Some(src) = s.sources.get_mut(&input) {
                                src.away = r["videoActive"].as_bool() == Some(false);
                            }
                        }),
                        "GetInputVolume" => set(state, |s| {
                            if let Some(src) = s.sources.get_mut(&input) {
                                src.volume_db = r["inputVolumeDb"].as_f64().unwrap_or(0.0);
                            }
                        }),
                        "GetInputAudioMonitorType" => set(state, |s| {
                            if let Some(src) = s.sources.get_mut(&input) {
                                src.monitor = r["monitorType"].as_str().unwrap_or("").to_string();
                            }
                        }),
                        _ => {}
                    }
                }
                EVENT => {
                    let e = &d["eventData"];
                    match d["eventType"].as_str().unwrap_or("") {
                        "InputMuteStateChanged" => set(state, |s| {
                            if let Some(src) =
                                s.sources.get_mut(e["inputName"].as_str().unwrap_or(""))
                            {
                                src.muted = e["inputMuted"].as_bool().unwrap_or(false);
                            }
                        }),
                        "InputActiveStateChanged" => set(state, |s| {
                            if let Some(src) =
                                s.sources.get_mut(e["inputName"].as_str().unwrap_or(""))
                            {
                                src.away = e["videoActive"].as_bool() == Some(false);
                            }
                        }),
                        "InputVolumeChanged" => set(state, |s| {
                            if let Some(src) =
                                s.sources.get_mut(e["inputName"].as_str().unwrap_or(""))
                            {
                                src.volume_db = e["inputVolumeDb"].as_f64().unwrap_or(0.0);
                            }
                        }),
                        "InputAudioMonitorTypeChanged" => set(state, |s| {
                            if let Some(src) =
                                s.sources.get_mut(e["inputName"].as_str().unwrap_or(""))
                            {
                                src.monitor = e["monitorType"].as_str().unwrap_or("").to_string();
                            }
                        }),
                        "InputVolumeMeters" => set(state, |s| {
                            for i in e["inputs"].as_array().into_iter().flatten() {
                                if let Some(src) =
                                    s.sources.get_mut(i["inputName"].as_str().unwrap_or(""))
                                {
                                    src.level_db = meter_db(&i["inputLevelsMul"]);
                                }
                            }
                        }),
                        "StreamStateChanged" => set(state, |s| {
                            s.streams(e["outputActive"].as_bool().unwrap_or(false), None)
                        }),
                        "RecordStateChanged" => set(state, |s| {
                            s.records(e["outputActive"].as_bool().unwrap_or(false), None)
                        }),
                        // a media or browser source just added in OBS is set to Monitor and Output, once: your stream
                        // gets it and you hear it
                        "InputCreated"
                            if {
                                let kind = e["inputKind"].as_str().unwrap_or("");
                                kind.contains("ffmpeg")
                                    || kind.contains("browser")
                                    || kind.contains("vlc")
                            } =>
                        {
                            let _ = conn.request(
                                "SetInputAudioMonitorType",
                                json!({"inputName": e["inputName"], "monitorType": "OBS_MONITORING_TYPE_MONITOR_AND_OUTPUT"}),
                            );
                            if let Ok(id) = conn.request("GetInputList", Value::Null) {
                                waiting.insert(id, ("GetInputList".into(), String::new()));
                            }
                        }
                        "InputCreated"
                        | "InputRemoved"
                        | "InputNameChanged"
                        | "InputSettingsChanged" => {
                            if let Ok(id) = conn.request("GetInputList", Value::Null) {
                                waiting.insert(id, ("GetInputList".into(), String::new()));
                            }
                        }
                        _ => {}
                    }
                }
                _ => {}
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// (0.16.0-beta.12) only OBS's own sound sources were listed, not the PipeWire audio plugin's or ALSA's
    #[test]
    fn every_kind_of_source_with_sound_is_listed() {
        for kind in [
            "pulse_input_capture",
            "ffmpeg_source",
            "browser_source",
            "vlc_source",
            "pipewire_audio_application_capture",
            "alsa_input_capture",
        ] {
            assert!(has_sound(kind), "{kind}");
        }
        for kind in [
            "image_source",
            "pipewire-screen-capture-source",
            "text_ft2_source_v2",
        ] {
            assert!(!has_sound(kind), "{kind}");
        }
    }

    #[test]
    fn obs_closed_is_not_open_not_failed() {
        // a port nothing listens on: OBS is closed (0.15.0-beta.22: this was "failed", with no reason in the bug report)
        let free = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
        let port = free.local_addr().unwrap().port();
        drop(free);
        let settings = ServerSettings {
            found: true,
            place: String::new(),
            known: true,
            enabled: true,
            port,
            auth: false,
            password: String::new(),
        };
        let state = Arc::new(Mutex::new(State::default()));
        let (_tx, rx) = std::sync::mpsc::channel();
        assert!(session(&state, &settings, &rx).is_ok());
        let s = state.lock().unwrap();
        assert_eq!(s.status, "not-running");
        assert!(s.detail.contains("not open"), "{}", s.detail);
    }

    #[test]
    fn obs_settings_are_read_from_obs_files_and_the_password_never_shows() {
        let home = std::env::temp_dir().join(format!("sluice-obs-{}", std::process::id()));
        let dir = home.join(".config/obs-studio/plugin_config/obs-websocket");
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(
            dir.join("config.json"),
            r#"{"server_enabled": true, "server_port": 4466, "auth_required": true, "server_password": "s3cret"}"#,
        )
        .unwrap();
        let s = read_settings(&home);
        assert!(s.found && s.known && s.enabled && s.auth);
        assert_eq!(s.port, 4466);
        assert_eq!(s.place, "installed normally");
        assert!(!format!("{s:?}").contains("s3cret"));
        std::fs::remove_dir_all(home).unwrap();
    }

    #[test]
    fn older_obs_kept_them_in_its_ini() {
        let home = std::env::temp_dir().join(format!("sluice-obs-ini-{}", std::process::id()));
        let dir = home.join(".config/obs-studio");
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(dir.join("global.ini"), "[General]\nX=1\n[OBSWebSocket]\nServerEnabled=true\nServerPort=4455\nAuthRequired=false\n").unwrap();
        let s = read_settings(&home);
        assert!(s.enabled && !s.auth);
        std::fs::remove_dir_all(home).unwrap();
    }

    /// A pretend OBS: the handshake, Hello, Identified, and answers to the requests Sluice makes.
    fn pretend_obs(
        listener: std::net::TcpListener,
        asked: std::sync::mpsc::Sender<(String, std::time::Instant)>,
    ) {
        let (mut s, _) = listener.accept().unwrap();
        s.set_read_timeout(Some(Duration::from_secs(5))).unwrap();
        let mut req = Vec::new();
        while !req.windows(4).any(|w| w == b"\r\n\r\n") {
            let mut b = [0u8; 1024];
            let n = s.read(&mut b).unwrap();
            req.extend_from_slice(&b[..n]);
        }
        let text = String::from_utf8_lossy(&req).to_string();
        let key = text
            .lines()
            .find_map(|l| l.strip_prefix("Sec-WebSocket-Key: "))
            .unwrap()
            .trim()
            .to_string();
        let reply = format!(
            "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: {}\r\nSec-WebSocket-Protocol: obswebsocket.json\r\n\r\n",
            ws::accept_key(&key)
        );
        s.write_all(reply.as_bytes()).unwrap();
        let send = |s: &mut TcpStream, v: Value| {
            s.write_all(&ws::encode_frame(0x1, v.to_string().as_bytes(), &[]))
                .unwrap()
        };
        send(
            &mut s,
            json!({"op": 0, "d": {"obsWebSocketVersion": "5.0.0", "rpcVersion": 1}}),
        );
        let mut reader = ws::FrameReader::default();
        let started = std::time::Instant::now();
        while started.elapsed() < Duration::from_secs(5) {
            let mut b = [0u8; 65536];
            let n = match s.read(&mut b) {
                Ok(0) | Err(_) => return,
                Ok(n) => n,
            };
            for (_, payload) in reader.feed(&b[..n]) {
                let v: Value = serde_json::from_slice(&payload).unwrap();
                match v["op"].as_u64() {
                    Some(1) => send(&mut s, json!({"op": 2, "d": {"negotiatedRpcVersion": 1}})),
                    Some(6) => {
                        let id = v["d"]["requestId"].clone();
                        let data = match v["d"]["requestType"].as_str().unwrap() {
                            "GetVersion" => json!({"obsVersion": "31.0.0"}),
                            "GetInputList" => {
                                json!({"inputs": [{"inputName": "Sluice Broadcast", "inputKind": "pulse_input_capture"},
                                                               {"inputName": "Camera", "inputKind": "v4l2_input"}]})
                            }
                            "GetInputMute" => json!({"inputMuted": true}),
                            "GetInputSettings" => {
                                json!({"inputSettings": {"device_id": "sluice_stream_mic"}})
                            }
                            "SetInputSettings" => {
                                let _ = asked.send((
                                    v["d"]["requestData"]["inputSettings"]["device_id"]
                                        .as_str()
                                        .unwrap()
                                        .to_string(),
                                    std::time::Instant::now(),
                                ));
                                json!({})
                            }
                            "GetStreamStatus" => {
                                json!({"outputActive": true, "outputDuration": 5_050_000})
                            }
                            "GetSourceActive" => json!({"videoActive": false}),
                            "GetInputVolume" => json!({"inputVolumeDb": -6.0}),
                            "GetInputAudioMonitorType" => {
                                json!({"monitorType": "OBS_MONITORING_TYPE_MONITOR_AND_OUTPUT"})
                            }
                            _ => json!({"outputActive": false}),
                        };
                        send(
                            &mut s,
                            json!({"op": 7, "d": {"requestId": id, "requestStatus": {"result": true}, "responseData": data}}),
                        );
                    }
                    _ => {}
                }
            }
        }
    }

    #[test]
    fn sluice_signs_in_to_obs_and_learns_its_sources() {
        let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
        let port = listener.local_addr().unwrap().port();
        let (asked, changes) = std::sync::mpsc::channel();
        std::thread::spawn(move || pretend_obs(listener, asked));
        let state: Arc<Mutex<State>> = Arc::default();
        let (tx, rx) = std::sync::mpsc::channel();
        let settings = ServerSettings {
            found: true,
            known: true,
            enabled: true,
            port,
            auth: false,
            ..Default::default()
        };
        let s2 = state.clone();
        std::thread::spawn(move || {
            let _ = session(&s2, &settings, &rx);
        });
        let mut ok = false;
        for _ in 0..50 {
            std::thread::sleep(Duration::from_millis(100));
            let s = state.lock().unwrap().clone();
            if s.status == "connected"
                && s.version == "31.0.0"
                && s.streaming
                // (0.16.0-beta.18: how long it has been live, though Sluice came later)
                && s.to_json()["live_seconds"].as_u64().is_some_and(|t| (5050..5100).contains(&t))
                && s.sources
                    .get("Sluice Broadcast")
                    .map(|x| {
                        x.device == "sluice_stream_mic"
                            && x.muted
                            && x.volume_db == -6.0
                            && x.away
                            && x.monitor == "OBS_MONITORING_TYPE_MONITOR_AND_OUTPUT"
                    })
                    .unwrap_or(false)
            {
                ok = true;
                break;
            }
        }
        let s = state.lock().unwrap().clone();
        assert!(ok, "{s:?}");
        assert_eq!(
            from_sluice(&s.to_json()),
            [(
                "Sluice Broadcast".to_string(),
                "sluice_stream_mic".to_string()
            )]
        );
        // (0.16.0-beta.15) a source that lost its device: another one first, and a second later its own again. At once, the
        // real OBS (30.0) kept both open
        tx.send(Ask::OpenAgain(
            "Sluice Broadcast".into(),
            "sluice_stream_mic".into(),
        ))
        .unwrap();
        let next = || changes.recv_timeout(Duration::from_secs(4)).unwrap();
        let (first, then) = (next(), next());
        assert_eq!(
            (first.0.as_str(), then.0.as_str()),
            ("sluice_not_there.sluice_stream_mic", "sluice_stream_mic")
        );
        assert!(then.1 - first.1 >= Duration::from_millis(700));
        // (set to something else in OBS meanwhile: not touched)
        tx.send(Ask::OpenAgain(
            "Sluice Broadcast".into(),
            "sluice_solo_mic_mic".into(),
        ))
        .unwrap();
        tx.send(Ask::SetDevice(
            "Sluice Broadcast".into(),
            "sluice_obs_mic".into(),
        ))
        .unwrap();
        assert_eq!(next().0, "sluice_obs_mic");
        let _ = tx.send(Ask::Stop);
        assert!(
            !s.sources.contains_key("Camera"),
            "a source without sound was listed"
        );
    }

    #[test]
    fn obs_meters_read_as_the_loudest_peak() {
        // [magnitude, peak, input peak] for each channel, 0..1
        assert_eq!(
            meter_db(&json!([[0.1, 0.5, 0.6], [0.1, 0.25, 0.3]])).round(),
            -6.0
        );
        assert_eq!(meter_db(&json!([[0.0, 0.0, 0.0]])), -90.0);
        assert_eq!(meter_db(&json!([])), -90.0);
    }

    #[test]
    fn no_obs_is_said_plainly() {
        let s = read_settings(Path::new("/nonexistent-home"));
        assert!(!s.found);
    }
}
