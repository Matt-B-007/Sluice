// SPDX-License-Identifier: GPL-3.0-or-later
//! MIDI controllers (midi.py in the Python window): faders, knobs and buttons that drive the mixer. Sluice reads the raw
//! ALSA MIDI device files (/dev/snd/midiC*D*) every USB MIDI device makes, and never sends anything to a device. Each
//! binding ("this control does that") is kept in controls.json beside the settings, as before; what a control does is a
//! control-socket request (control.rs), made by the service's rules (sluice_dsp::service::controllers).

use std::collections::BTreeMap;
use std::io::Read;
use std::os::unix::fs::OpenOptionsExt;
use std::path::{Path, PathBuf};

use serde_json::{json, Value};
use sluice_dsp::service::controllers::{self, MidiParser};

pub const MAX_BINDINGS: usize = 256;
const KINDS: [&str; 3] = ["fader", "encoder", "button"];
const ACTIONS: [&str; 4] = ["level", "mute", "master", "master-mute"];

pub fn controls_path() -> PathBuf {
    crate::mixer::config_path().with_file_name("controls.json")
}

/// A binding checked as midi.Binding.from_dict did, or why not.
pub fn check_binding(b: &Value) -> Result<Value, String> {
    let source = b["source"].as_str().unwrap_or("");
    let parts: Vec<&str> = source.split(':').collect();
    if parts.len() != 3 || !["cc", "note"].contains(&parts[0]) {
        return Err(format!("bad source '{source}'"));
    }
    let control = b["control"].as_str().unwrap_or("");
    if !KINDS.contains(&control) {
        return Err(format!("bad control '{control}'"));
    }
    let action = b["action"].as_str().unwrap_or("");
    if !ACTIONS.contains(&action) {
        return Err(format!("bad action '{action}'"));
    }
    let step = b.get("step_db").and_then(Value::as_f64).unwrap_or(1.0);
    if !(step > 0.0 && step <= 12.0) {
        return Err(format!("bad step {step}"));
    }
    let text = |k: &str| -> String { b[k].as_str().unwrap_or("").chars().take(64).collect() };
    Ok(
        json!({"source": source, "control": control, "action": action, "channel": text("channel"), "mix": text("mix"),
              "step_db": step}),
    )
}

pub fn load_bindings(path: &Path) -> Vec<Value> {
    let Ok(text) = std::fs::read_to_string(path) else {
        return Vec::new();
    };
    let raw: Value = serde_json::from_str(&text).unwrap_or(Value::Null);
    raw["bindings"]
        .as_array()
        .into_iter()
        .flatten()
        .take(MAX_BINDINGS)
        .filter_map(|b| match check_binding(b) {
            Ok(b) => Some(b),
            Err(e) => {
                crate::note!("sluice: ignoring a controller binding: {e}");
                None
            }
        })
        .collect()
}

pub fn save_bindings(path: &Path, bindings: &[Value]) -> Result<(), String> {
    if let Some(dir) = path.parent() {
        std::fs::create_dir_all(dir).map_err(|e| e.to_string())?;
    }
    let tmp = path.with_extension("tmp");
    let text = serde_json::to_string_pretty(&json!({"version": 1, "bindings": bindings}))
        .map_err(|e| e.to_string())?;
    std::fs::write(&tmp, text).map_err(|e| e.to_string())?;
    std::fs::rename(&tmp, path).map_err(|e| e.to_string())
}

/// The physical control an event came from: "cc:1:7" or "note:1:36".
pub fn source_of(kind: &str, channel: u8, number: u8) -> String {
    format!(
        "{}:{channel}:{number}",
        if kind == "cc" { "cc" } else { "note" }
    )
}

struct Port {
    file: std::fs::File,
    parser: MidiParser,
}

/// Every MIDI input, read without waiting; plugged-in devices are found again every two seconds.
#[derive(Default)]
pub struct Hub {
    ports: BTreeMap<PathBuf, Port>,
    pub denied: Vec<PathBuf>,
    pub bindings: Vec<Value>,
    /// the next control moved is reported here instead of acting (the Controllers dialog's "Learn")
    pub learning: bool,
    pub learned: Option<(String, String)>, // (source, kind)
    last_scan: Option<std::time::Instant>,
}

impl Hub {
    /// A hub with the bindings from controls.json.
    pub fn new() -> Hub {
        Hub {
            bindings: load_bindings(&controls_path()),
            ..Default::default()
        }
    }

    pub fn rescan(&mut self) {
        if self
            .last_scan
            .map(|t| t.elapsed().as_secs() < 2)
            .unwrap_or(false)
        {
            return;
        }
        self.last_scan = Some(std::time::Instant::now());
        let found: Vec<PathBuf> = std::fs::read_dir("/dev/snd")
            .into_iter()
            .flatten()
            .flatten()
            .map(|e| e.path())
            .filter(|p| {
                p.file_name()
                    .and_then(|n| n.to_str())
                    .map(|n| n.starts_with("midiC"))
                    .unwrap_or(false)
            })
            .collect();
        self.ports.retain(|p, _| found.contains(p));
        self.denied.clear();
        for path in found {
            if self.ports.contains_key(&path) {
                continue;
            }
            match std::fs::OpenOptions::new()
                .read(true)
                .custom_flags(libc::O_NONBLOCK)
                .open(&path)
            {
                Ok(file) => {
                    crate::note!("sluice: MIDI input: {}", path.display());
                    self.ports.insert(
                        path,
                        Port {
                            file,
                            parser: MidiParser::default(),
                        },
                    );
                }
                Err(_) => self.denied.push(path),
            }
        }
    }

    pub fn inputs(&self) -> usize {
        self.ports.len()
    }

    /// The controllers' devices (/dev/snd/midiC1D0), for the bug report.
    pub fn port_names(&self) -> Vec<String> {
        self.ports.keys().map(|p| p.display().to_string()).collect()
    }

    /// Reads what is waiting; returns the requests the bindings make of it.
    pub fn poll(&mut self) -> Vec<Value> {
        self.rescan();
        let mut requests = Vec::new();
        let mut lost = Vec::new();
        for (path, port) in self.ports.iter_mut() {
            let mut buf = [0u8; 4096];
            loop {
                match port.file.read(&mut buf) {
                    Ok(0) => break,
                    Ok(n) => {
                        for (kind, channel, number, value) in port.parser.feed(&buf[..n]) {
                            let source = source_of(&kind, channel, number);
                            if self.learning {
                                if kind != "off" {
                                    self.learning = false;
                                    self.learned = Some((source, kind));
                                }
                                continue;
                            }
                            for b in self
                                .bindings
                                .iter()
                                .filter(|b| b["source"].as_str() == Some(source.as_str()))
                            {
                                if let Some(r) = controllers::request_for(b, &kind, value as i64) {
                                    requests.push(r);
                                }
                            }
                        }
                    }
                    Err(e) if e.kind() == std::io::ErrorKind::WouldBlock => break,
                    Err(_) => {
                        lost.push(path.clone());
                        break;
                    }
                }
            }
        }
        for path in lost {
            crate::note!("sluice: MIDI input lost: {}", path.display());
            self.ports.remove(&path);
        }
        requests
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bindings_are_checked_as_before() {
        assert!(check_binding(
            &json!({"source": "cc:1:7", "control": "fader", "action": "level", "channel": "mic"})
        )
        .is_ok());
        assert!(check_binding(
            &json!({"source": "pitch:1:7", "control": "fader", "action": "level"})
        )
        .is_err());
        assert!(check_binding(
            &json!({"source": "cc:1:7", "control": "fader", "action": "explode"})
        )
        .is_err());
        assert!(check_binding(
            &json!({"source": "cc:1:7", "control": "encoder", "action": "level", "step_db": 99})
        )
        .is_err());
    }

    #[test]
    fn bindings_are_saved_and_read_back() {
        let dir = std::env::temp_dir().join(format!("sluice-midi-{}", std::process::id()));
        let path = dir.join("controls.json");
        let b = check_binding(&json!({"source": "note:1:36", "control": "button", "action": "mute", "channel": "mic"})).unwrap();
        save_bindings(&path, std::slice::from_ref(&b)).unwrap();
        assert_eq!(load_bindings(&path), vec![b]);
        std::fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn a_control_is_named_by_its_kind_channel_and_number() {
        assert_eq!(source_of("cc", 1, 7), "cc:1:7");
        assert_eq!(source_of("off", 2, 36), "note:2:36");
    }
}
