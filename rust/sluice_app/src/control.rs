// SPDX-License-Identifier: GPL-3.0-or-later
//! Remote control: other programs and devices drive the mixer through a Unix
//! socket in your private runtime folder. The service's listener (sluice_dsp::service::control) accepts connections,
//! hangs up on any other user and reads each request; this answers them, and is also the `sluice ctl` client.
//!
//! Wire format, as before: one JSON object per line in, one per line out.
//!     {"cmd": "level", "channel": "music", "mix": "listen", "step": -2}   ->   {"ok": true, ...}

use std::io::{BufRead, BufReader, Write};
use std::os::unix::net::UnixStream;
use std::path::PathBuf;
use std::time::Duration;

use serde_json::{json, Value};

use crate::edit;

pub const STATES: [&str; 3] = ["on", "off", "toggle"];

/// The socket's path: $SLUICE_SOCKET, else in $XDG_RUNTIME_DIR, else a private folder of yours in /tmp.
pub fn socket_path(demo: bool) -> Result<PathBuf, String> {
    if let Ok(path) = std::env::var("SLUICE_SOCKET") {
        if !path.is_empty() {
            return Ok(PathBuf::from(path));
        }
    }
    let name = if demo {
        "sluice-control-demo.sock"
    } else {
        "sluice-control.sock"
    };
    if let Ok(base) = std::env::var("XDG_RUNTIME_DIR") {
        if !base.is_empty() {
            return Ok(PathBuf::from(base).join(name));
        }
    }
    use std::os::unix::fs::{DirBuilderExt, MetadataExt};
    let uid = unsafe { libc::getuid() };
    let base = PathBuf::from(format!("/tmp/sluice-{uid}"));
    let _ = std::fs::DirBuilder::new().mode(0o700).create(&base);
    let info = std::fs::symlink_metadata(&base).map_err(|e| e.to_string())?;
    // /tmp is everyone's: a folder of that name somebody else made, or one others can write to, is not used
    if !info.is_dir() || info.uid() != uid || info.mode() & 0o077 != 0 {
        return Err(format!(
            "{} is not a private folder of yours, so Sluice will not put its control socket there",
            base.display()
        ));
    }
    Ok(base.join(name))
}

/// The one Sluice of yours that may run (0.16.0-beta.12): a lock on a file beside the control socket, held until the program ends
/// however it ends. Two started in the same moment (the log-in entry and a desktop that opens your programs again) both
/// found no socket yet, and both ran, with every device there twice. None: there is one, and it was asked to show itself.
/// One that is just closing is waited for, ten seconds at most.
pub fn only_one(ask: &Value) -> Option<Option<std::fs::File>> {
    use std::os::fd::AsRawFd;
    let file = socket_path(false).ok().and_then(|socket| {
        std::fs::OpenOptions::new()
            .create(true)
            .write(true)
            .truncate(false)
            .open(socket.with_file_name("sluice.lock"))
            .ok()
    });
    let Some(file) = file else {
        return Some(None); // (no place for it: as before, the socket alone)
    };
    let started = std::time::Instant::now();
    loop {
        // SAFETY: the descriptor is the open file's own
        if unsafe { libc::flock(file.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } == 0 {
            return Some(Some(file));
        }
        if send(ask, Duration::from_secs(2)).is_ok() {
            return None;
        }
        if started.elapsed() > Duration::from_secs(10) {
            crate::note!(
                "sluice: another Sluice holds the lock and does not answer; starting all the same"
            );
            return Some(None);
        }
        std::thread::sleep(Duration::from_millis(100));
    }
}

/// What the commands can change besides the settings: the live switches.
#[derive(Default, Clone, Debug, PartialEq)]
pub struct Switches {
    pub mic_muted: bool,
    pub hear_broadcast: bool,
}

/// A request answered: the reply, and whether the settings or switches changed.
pub struct Answer {
    pub reply: Value,
    pub changed: bool,
}

fn err(text: impl Into<String>) -> Answer {
    Answer {
        reply: json!({"ok": false, "error": text.into()}),
        changed: false,
    }
}

fn mix_label(id: &str) -> &str {
    match id {
        "monitor" => "listen",
        "stream" => "broadcast",
        other => other,
    }
}

fn channel_id(data: &Value, request: &Value) -> Result<String, String> {
    let name = request
        .get("channel")
        .and_then(Value::as_str)
        .map(str::trim)
        .unwrap_or("");
    if name.is_empty() {
        return Err("which channel? (\"channel\" is missing)".into());
    }
    let wanted = name.to_lowercase();
    let channels = data
        .get("channels")
        .and_then(Value::as_array)
        .cloned()
        .unwrap_or_default();
    for c in &channels {
        let id = c.get("id").and_then(Value::as_str).unwrap_or("");
        let label = c
            .get("label")
            .and_then(Value::as_str)
            .unwrap_or("")
            .to_lowercase();
        if wanted == id || wanted == label {
            return Ok(id.to_string());
        }
    }
    let known: Vec<&str> = channels
        .iter()
        .filter_map(|c| c.get("id").and_then(Value::as_str))
        .collect();
    Err(format!(
        "no channel called '{name}' (channels: {})",
        known.join(", ")
    ))
}

fn mix_ids(data: &Value) -> Vec<String> {
    data.get("mixes")
        .and_then(Value::as_array)
        .map(|m| {
            m.iter()
                .filter_map(|m| m.get("id").and_then(Value::as_str).map(str::to_string))
                .collect()
        })
        .unwrap_or_default()
}

fn mix_id(data: &Value, name: Option<&Value>) -> Result<String, String> {
    let name = name.and_then(Value::as_str).map(str::trim).unwrap_or("");
    if name.is_empty() {
        return Err("which mix? (\"mix\" is missing)".into());
    }
    let wanted = name.to_lowercase();
    for id in mix_ids(data) {
        // (0.16.0-beta.12: "you" too, as the window has called it since 0.16.0; "stream" is its own id)
        if wanted == id || wanted == mix_label(&id) || (wanted == "you" && id == "monitor") {
            return Ok(id);
        }
    }
    let known: Vec<String> = mix_ids(data)
        .iter()
        .map(|m| mix_label(m).to_string())
        .collect();
    Err(format!(
        "no mix called '{name}' (mixes: {})",
        known.join(", ")
    ))
}

fn mixes_named(data: &Value, request: &Value) -> Result<Vec<String>, String> {
    match request.get("mix") {
        None | Some(Value::Null) => Ok(mix_ids(data)),
        Some(Value::String(s)) if s.is_empty() || s == "both" => Ok(mix_ids(data)),
        other => Ok(vec![mix_id(data, other)?]),
    }
}

fn number(request: &Value, key: &str) -> Result<Option<f64>, String> {
    match request.get(key) {
        None | Some(Value::Null) => Ok(None),
        Some(Value::Number(n)) => match n.as_f64() {
            Some(v) if v.is_finite() => Ok(Some(v)),
            _ => Err(format!("'{key}' must be a number")),
        },
        _ => Err(format!("'{key}' must be a number")),
    }
}

fn state(request: &Value, current: bool) -> Result<bool, String> {
    let s = match request.get("state") {
        None | Some(Value::Null) => "toggle".to_string(),
        Some(Value::Bool(true)) => "on".into(),
        Some(Value::Bool(false)) => "off".into(),
        Some(Value::String(s)) => s.clone(),
        _ => String::new(),
    };
    match s.as_str() {
        "toggle" => Ok(!current),
        "on" => Ok(true),
        "off" => Ok(false),
        _ => Err(format!("state must be one of {}", STATES.join(", "))),
    }
}

fn target_db(request: &Value, current: f64) -> Result<f64, String> {
    match (number(request, "db")?, number(request, "step")?) {
        (Some(db), None) => Ok(db.clamp(-60.0, 12.0)),
        (None, Some(step)) => Ok((current + step).clamp(-60.0, 12.0)),
        _ => Err("give exactly one of \"db\" (set) or \"step\" (change by)".into()),
    }
}

fn channel(data: &Value, id: &str) -> Value {
    data.get("channels")
        .and_then(Value::as_array)
        .and_then(|l| {
            l.iter()
                .find(|c| c.get("id").and_then(Value::as_str) == Some(id))
        })
        .cloned()
        .unwrap_or(Value::Null)
}

fn levels_of(data: &Value, c: &Value) -> Value {
    let mut out = serde_json::Map::new();
    for m in mix_ids(data) {
        let db = c["levels"].get(&m).and_then(Value::as_f64).unwrap_or(0.0);
        out.insert(mix_label(&m).to_string(), json!((db * 10.0).round() / 10.0));
    }
    Value::Object(out)
}

fn muted_of(data: &Value, c: &Value) -> Value {
    let mut out = serde_json::Map::new();
    for m in mix_ids(data) {
        out.insert(
            mix_label(&m).to_string(),
            json!(c["mutes"].get(&m).and_then(Value::as_bool).unwrap_or(false)),
        );
    }
    Value::Object(out)
}

fn mix(data: &Value, id: &str) -> Value {
    data.get("mixes")
        .and_then(Value::as_array)
        .and_then(|l| {
            l.iter()
                .find(|m| m.get("id").and_then(Value::as_str) == Some(id))
        })
        .cloned()
        .unwrap_or(Value::Null)
}

/// Answers one request (control_socket.ControlApi.handle). `meters` gives the live levels when asked for them.
pub fn handle(
    data: &mut Value,
    switches: &mut Switches,
    request: &Value,
    meters: &dyn Fn() -> Value,
) -> Answer {
    if !request.is_object() {
        return err("a request must be a JSON object");
    }
    let cmd = request.get("cmd").and_then(Value::as_str).unwrap_or("");
    let result: Result<Value, String> = (|| {
        match cmd {
        "status" => Ok(json!({
            "channels": data.get("channels").and_then(Value::as_array).cloned().unwrap_or_default().iter().map(|c| json!({
                "id": c["id"], "label": c["label"], "linked": c.get("linked").and_then(Value::as_bool).unwrap_or(false),
                "levels": levels_of(data, c), "muted": muted_of(data, c),
                "apps": c.get("apps").cloned().unwrap_or(json!([])),
            })).collect::<Vec<_>>(),
            "hear_broadcast": switches.hear_broadcast,
            "mic_muted": switches.mic_muted,
            "mixes": mix_ids(data).iter().map(|id| { let m = mix(data, id); json!({
                "id": id, "label": if id == "monitor" { "You" } else if id == "stream" { "Stream" } else { id },
                "db": (m.get("gain_db").and_then(Value::as_f64).unwrap_or(0.0) * 10.0).round() / 10.0,
                "muted": m.get("mute").and_then(Value::as_bool).unwrap_or(false),
                "limiter": m.get("limiter").and_then(Value::as_bool).unwrap_or(true)})}).collect::<Vec<_>>(),
        })),
        "meters" => Ok(json!({"meters": meters(), "mic_muted": switches.mic_muted})),
        "level" => {
            let id = channel_id(data, request)?;
            let mixes = mixes_named(data, request)?;
            let c = channel(data, &id);
            let linked = c.get("linked").and_then(Value::as_bool).unwrap_or(false);
            // every new value first: a linked channel moves both faders on one call, so a step is not applied twice
            let mut targets = Vec::new();
            for m in &mixes {
                let current = c["levels"].get(m).and_then(Value::as_f64).unwrap_or(0.0);
                targets.push((m.clone(), target_db(request, current)?));
            }
            let take = if linked { 1 } else { targets.len() };
            for (m, db) in targets.into_iter().take(take) {
                edit::set_level(data, &id, &m, db);
            }
            let c = channel(data, &id);
            Ok(json!({"channel": id, "levels": levels_of(data, &c)}))
        }
        "mute" => {
            let id = channel_id(data, request)?;
            // (0.16.0-beta.12) one answer for both: with one muted and the other not, a toggle swapped the two, and a
            // Stream Deck button never made the channel silent. Now it mutes both unless both are muted already.
            let mixes = mixes_named(data, request)?;
            let c = channel(data, &id);
            let current = mixes
                .iter()
                .all(|m| c["mutes"].get(m).and_then(Value::as_bool).unwrap_or(false));
            let muted = state(request, current)?;
            for m in &mixes {
                edit::set_mute(data, &id, m, muted);
            }
            let c = channel(data, &id);
            Ok(json!({"channel": id, "muted": muted_of(data, &c)}))
        }
        "master" => {
            let id = mix_id(data, request.get("mix"))?;
            let current = mix(data, &id).get("gain_db").and_then(Value::as_f64).unwrap_or(0.0);
            edit::set_master(data, &id, target_db(request, current)?);
            Ok(json!({"mix": id, "db": mix(data, &id)["gain_db"]}))
        }
        "master-mute" => {
            let id = mix_id(data, request.get("mix"))?;
            let current = mix(data, &id).get("mute").and_then(Value::as_bool).unwrap_or(false);
            edit::set_mix_mute(data, &id, state(request, current)?);
            Ok(json!({"mix": id, "muted": mix(data, &id)["mute"]}))
        }
        "hear-broadcast" => {
            switches.hear_broadcast = state(request, switches.hear_broadcast)?;
            Ok(json!({"hear_broadcast": switches.hear_broadcast}))
        }
        "mic-mute" => {
            switches.mic_muted = state(request, switches.mic_muted)?;
            Ok(json!({"mic_muted": switches.mic_muted}))
        }
        // (0.16.0-beta.10) the microphone in voice chats only
        "chat-mute" => {
            let parsed = crate::engine::Settings::from_json(data);
            let Some(mic) = parsed.voice_mic().map(|m| m.id.clone()) else {
                return Err("there is no microphone channel".into());
            };
            let current = channel(data, &mic)["mutes"]
                .get("chat")
                .and_then(Value::as_bool)
                .unwrap_or(false);
            let muted = state(request, current)?;
            edit::set_mute(data, &mic, "chat", muted);
            Ok(json!({"channel": mic, "chat_muted": muted}))
        }
        "assign" => {
            let app = request.get("app").and_then(Value::as_str).map(str::trim).unwrap_or("");
            if app.is_empty() {
                return Err("which app? (\"app\" is missing)".into());
            }
            match request.get("channel").and_then(Value::as_str) {
                None | Some("") | Some("none") => {
                    edit::assign_app(data, app, "");
                    Ok(json!({"app": app, "channel": Value::Null}))
                }
                Some(_) => {
                    let id = channel_id(data, request)?;
                    edit::assign_app(data, app, &id);
                    Ok(json!({"app": app, "channel": id}))
                }
            }
        }
        "show" | "on-air" => Ok(json!({})),
        _ => Err(format!(
            "unknown command '{cmd}'; try: status, level, mute, master, master-mute, assign, hear-broadcast, mic-mute, chat-mute, meters, watch, show, on-air"
        )),
    }
    })();
    match result {
        Ok(Value::Object(mut fields)) => {
            fields.insert("ok".into(), json!(true));
            Answer {
                reply: Value::Object(fields),
                changed: !matches!(cmd, "status" | "meters"),
            }
        }
        Ok(_) => Answer {
            reply: json!({"ok": true}),
            changed: false,
        },
        Err(e) => err(e),
    }
}

// ----------------------------------------------------------------------------------------------------- the client
/// Sends one request to a running Sluice (control_socket.send).
pub fn send(request: &Value, timeout: Duration) -> Result<Value, String> {
    let path = socket_path(false)?;
    let mut stream = UnixStream::connect(&path)
        .map_err(|_| "sluice is not running (or has no control socket)".to_string())?;
    stream.set_read_timeout(Some(timeout)).ok();
    stream.set_write_timeout(Some(timeout)).ok();
    stream
        .write_all(format!("{request}\n").as_bytes())
        .map_err(|e| e.to_string())?;
    let mut line = String::new();
    BufReader::new(stream)
        .read_line(&mut line)
        .map_err(|_| "sluice did not answer in time".to_string())?;
    serde_json::from_str(&line)
        .map_err(|_| "sluice sent an answer that could not be read".to_string())
}

fn format_status(r: &Value) -> String {
    let mut lines = Vec::new();
    for m in r["mixes"].as_array().into_iter().flatten() {
        lines.push(format!(
            "{:<10} master {:>6.1} dB{}",
            m["label"].as_str().unwrap_or(""),
            m["db"].as_f64().unwrap_or(0.0),
            if m["muted"].as_bool().unwrap_or(false) {
                "  MUTED"
            } else {
                ""
            }
        ));
    }
    lines.push(String::new());
    for c in r["channels"].as_array().into_iter().flatten() {
        let parts: Vec<String> = c["levels"]
            .as_object()
            .into_iter()
            .flatten()
            .map(|(name, db)| {
                let muted = c["muted"]
                    .get(name)
                    .and_then(Value::as_bool)
                    .unwrap_or(false);
                format!(
                    "{name} {:>6.1} dB{}",
                    db.as_f64().unwrap_or(0.0),
                    if muted { " (muted)" } else { "" }
                )
            })
            .collect();
        let apps: Vec<&str> = c["apps"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(Value::as_str)
            .collect();
        let apps = if apps.is_empty() {
            String::new()
        } else {
            format!("   apps: {}", apps.join(", "))
        };
        lines.push(format!(
            "{:<10} {}{}",
            c["id"].as_str().unwrap_or(""),
            parts.join("   "),
            apps
        ));
    }
    lines.join("\n")
}

const USAGE: &str = "usage: sluice ctl [--json] COMMAND ...
Control a running sluice (for Stream Deck buttons, scripts and other devices).

  status                                   show every level and mute
  meters                                   show the live levels (0 to 1) once
  watch                                    print the live levels until Ctrl+C
  level CHANNEL [--mix M] (--set DB | --step DB)
  mute CHANNEL [--mix M] [on|off|toggle]
  master MIX (--set DB | --step DB)
  master-mute MIX [on|off|toggle]
  hear-broadcast [on|off|toggle]
  mic-mute [on|off|toggle]                 (everywhere)
  chat-mute [on|off|toggle]                (in voice chats only)
  assign APP CHANNEL                       (CHANNEL 'none' releases it)

M and MIX are listen (or you: what you hear) and broadcast (or stream: what OBS gets).

examples:
  sluice ctl level music --mix you --step -2
  sluice ctl mute mic
  sluice ctl master broadcast --set -6";

/// `sluice ctl ...` (control_socket.run_cli). Returns the exit code.
pub fn run_cli(args: &[String]) -> i32 {
    let mut json_out = false;
    let mut words: Vec<String> = Vec::new();
    let mut request = serde_json::Map::new();
    let mut it = args.iter();
    while let Some(a) = it.next() {
        match a.as_str() {
            "--json" => json_out = true,
            "-h" | "--help" => {
                println!("{USAGE}");
                return 0;
            }
            "--mix" => {
                if let Some(v) = it.next() {
                    request.insert("mix".into(), json!(v));
                }
            }
            "--set" | "--step" => {
                let key = if a == "--set" { "db" } else { "step" };
                match it.next().and_then(|v| v.parse::<f64>().ok()) {
                    Some(v) => {
                        request.insert(key.into(), json!(v));
                    }
                    None => {
                        eprintln!("sluice ctl: {a} needs a number");
                        return 2;
                    }
                }
            }
            other if other.starts_with("--set=") || other.starts_with("--step=") => {
                let (k, v) = other.split_once('=').unwrap_or_default();
                let key = if k == "--set" { "db" } else { "step" };
                match v.parse::<f64>() {
                    Ok(v) => {
                        request.insert(key.into(), json!(v));
                    }
                    Err(_) => {
                        eprintln!("sluice ctl: {k} needs a number");
                        return 2;
                    }
                }
            }
            _ => words.push(a.clone()),
        }
    }
    let Some(cmd) = words.first().cloned() else {
        eprintln!("{USAGE}");
        return 2;
    };
    request.insert("cmd".into(), json!(cmd));
    let rest = &words[1..];
    let stateful = |r: &mut serde_json::Map<String, Value>, w: Option<&String>| -> bool {
        if let Some(s) = w {
            if !STATES.contains(&s.as_str()) {
                eprintln!("sluice ctl: the state must be on, off or toggle");
                return false;
            }
            r.insert("state".into(), json!(s));
        }
        true
    };
    match cmd.as_str() {
        "status" | "meters" => {}
        "watch" => return watch_cli(),
        "level" | "mute" => {
            let Some(c) = rest.first() else {
                eprintln!("sluice ctl: which channel?");
                return 2;
            };
            request.insert("channel".into(), json!(c));
            if cmd == "mute" && !stateful(&mut request, rest.get(1)) {
                return 2;
            }
        }
        "master" | "master-mute" => {
            let Some(m) = rest.first() else {
                eprintln!("sluice ctl: which mix?");
                return 2;
            };
            request.insert("mix".into(), json!(m));
            if cmd == "master-mute" && !stateful(&mut request, rest.get(1)) {
                return 2;
            }
        }
        "hear-broadcast" | "mic-mute" | "chat-mute" => {
            if !stateful(&mut request, rest.first()) {
                return 2;
            }
        }
        "assign" => {
            let (Some(app), Some(channel)) = (rest.first(), rest.get(1)) else {
                eprintln!("sluice ctl: assign APP CHANNEL");
                return 2;
            };
            request.insert("app".into(), json!(app));
            request.insert("channel".into(), json!(channel));
        }
        _ => {
            eprintln!("sluice ctl: unknown command '{cmd}'\n\n{USAGE}");
            return 2;
        }
    }
    match send(&Value::Object(request), Duration::from_secs(3)) {
        Err(e) => {
            eprintln!("sluice ctl: {e}");
            2
        }
        Ok(r) => {
            let ok = r["ok"].as_bool().unwrap_or(false);
            if json_out {
                println!("{r}");
            } else if !ok {
                eprintln!("sluice ctl: {}", r["error"].as_str().unwrap_or("failed"));
            } else if cmd == "status" {
                println!("{}", format_status(&r));
            } else if cmd == "meters" {
                // (0.16.0-beta.12: it printed nothing without --json)
                for (name, v) in r["meters"].as_object().into_iter().flatten() {
                    println!("{name:<28} {:.3}", v.as_f64().unwrap_or(0.0));
                }
            }
            if ok {
                0
            } else {
                1
            }
        }
    }
}

fn watch_cli() -> i32 {
    let path = match socket_path(false) {
        Ok(p) => p,
        Err(e) => {
            eprintln!("sluice ctl: {e}");
            return 2;
        }
    };
    let Ok(mut stream) = UnixStream::connect(path) else {
        eprintln!("sluice ctl: sluice is not running (or has no control socket)");
        return 2;
    };
    stream.set_read_timeout(Some(Duration::from_secs(5))).ok();
    if stream.write_all(b"{\"cmd\": \"watch\"}\n").is_err() {
        return 2;
    }
    for line in BufReader::new(stream).lines() {
        match line {
            Ok(l) => println!("{l}"),
            Err(_) => {
                eprintln!("sluice ctl: sluice stopped sending meters");
                return 2;
            }
        }
    }
    0
}

#[cfg(test)]
mod tests {
    use super::*;

    fn demo() -> Value {
        serde_json::from_str(include_str!("demo.json")).unwrap()
    }

    fn ask(data: &mut Value, sw: &mut Switches, r: Value) -> Value {
        handle(data, sw, &r, &|| json!({})).reply
    }

    #[test]
    fn a_step_on_a_linked_channel_is_applied_once() {
        let mut d = demo();
        let mut sw = Switches::default();
        edit::channel_mut(&mut d, "game").unwrap()["linked"] = json!(true);
        edit::set_level(&mut d, "game", "monitor", -10.0);
        let r = ask(
            &mut d,
            &mut sw,
            json!({"cmd": "level", "channel": "Game", "step": -2}),
        );
        assert_eq!(r["ok"], json!(true));
        assert_eq!(r["levels"]["listen"], json!(-12.0));
        assert_eq!(r["levels"]["broadcast"], json!(-12.0));
    }

    #[test]
    fn mutes_toggle_and_take_a_state() {
        let mut d = demo();
        let mut sw = Switches::default();
        let r = ask(
            &mut d,
            &mut sw,
            json!({"cmd": "mute", "channel": "music", "mix": "broadcast", "state": "on"}),
        );
        assert_eq!(r["muted"]["broadcast"], json!(true));
        let r = ask(
            &mut d,
            &mut sw,
            json!({"cmd": "mute", "channel": "music", "mix": "broadcast"}),
        );
        assert_eq!(r["muted"]["broadcast"], json!(false));
        let r = ask(&mut d, &mut sw, json!({"cmd": "mic-mute"}));
        assert_eq!(r["mic_muted"], json!(true));
        assert!(sw.mic_muted);
        // (0.16.0-beta.10) in voice chats only: saved with the microphone's other mutes, which stay as they are
        let was = channel(&d, "mic")["mutes"].clone();
        let r = ask(&mut d, &mut sw, json!({"cmd": "chat-mute", "state": "on"}));
        assert_eq!(r["chat_muted"], json!(true));
        assert_eq!(channel(&d, "mic")["mutes"]["chat"], json!(true));
        assert_eq!(channel(&d, "mic")["mutes"]["stream"], was["stream"]);
        let r = ask(&mut d, &mut sw, json!({"cmd": "chat-mute"}));
        assert_eq!(r["chat_muted"], json!(false));
    }

    /// (0.16.0-beta.12) with You muted and Stream not, a toggle of both swapped them
    #[test]
    fn a_toggle_of_both_mutes_makes_the_channel_silent() {
        let mut d = demo();
        let mut sw = Switches::default();
        edit::set_mute(&mut d, "music", "monitor", true);
        edit::set_mute(&mut d, "music", "stream", false);
        let toggle = json!({"cmd": "mute", "channel": "music"});
        let r = ask(&mut d, &mut sw, toggle.clone());
        assert_eq!(r["muted"], json!({"listen": true, "broadcast": true}));
        let r = ask(&mut d, &mut sw, toggle);
        assert_eq!(r["muted"], json!({"listen": false, "broadcast": false}));
        // and the window's own word for it
        let r = ask(
            &mut d,
            &mut sw,
            json!({"cmd": "mute", "channel": "music", "mix": "You", "state": "on"}),
        );
        assert_eq!(r["muted"], json!({"listen": true, "broadcast": false}));
    }

    #[test]
    fn bad_requests_say_what_is_wrong() {
        let mut d = demo();
        let mut sw = Switches::default();
        assert!(ask(&mut d, &mut sw, json!([1])).get("error").is_some());
        let r = ask(
            &mut d,
            &mut sw,
            json!({"cmd": "level", "channel": "nope", "db": 0}),
        );
        assert!(r["error"]
            .as_str()
            .unwrap()
            .contains("no channel called 'nope'"));
        let r = ask(
            &mut d,
            &mut sw,
            json!({"cmd": "level", "channel": "game", "db": 0, "step": 1}),
        );
        assert!(r["error"].as_str().unwrap().contains("exactly one"));
        let r = ask(&mut d, &mut sw, json!({"cmd": "frobnicate"}));
        assert!(r["error"].as_str().unwrap().starts_with("unknown command"));
        let r = ask(
            &mut d,
            &mut sw,
            json!({"cmd": "mute", "channel": "game", "state": "maybe"}),
        );
        assert!(r["error"].as_str().unwrap().contains("state must be"));
    }

    #[test]
    fn status_lists_channels_and_mixes_by_their_spoken_names() {
        let mut d = demo();
        let mut sw = Switches::default();
        let r = ask(&mut d, &mut sw, json!({"cmd": "status"}));
        assert!(r["channels"]
            .as_array()
            .unwrap()
            .iter()
            .any(|c| c["id"] == "mic"));
        assert!(r["mixes"]
            .as_array()
            .unwrap()
            .iter()
            .any(|m| m["label"] == "Stream")); // (0.16.0-beta.1: the labels follow the window, You and Stream)
        assert!(r["channels"][0]["levels"].get("listen").is_some());
    }

    #[test]
    fn an_app_is_given_to_a_channel_and_released() {
        let mut d = demo();
        let mut sw = Switches::default();
        let r = ask(
            &mut d,
            &mut sw,
            json!({"cmd": "assign", "app": "Firefox", "channel": "browser"}),
        );
        assert_eq!(r["channel"], json!("browser"));
        let r = ask(
            &mut d,
            &mut sw,
            json!({"cmd": "assign", "app": "firefox", "channel": "none"}),
        );
        assert_eq!(r["channel"], Value::Null);
    }
}
