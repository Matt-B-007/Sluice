// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0-beta.15: controllers, in the service: MIDI bytes read into events (running status, real-time bytes skipped),
//! and what an event does under a binding (a fader's level, an encoder's step, a button's mute).

use serde_json::{json, Map, Value};

pub const MIN_DB: f64 = -60.0;

/// One control-change or note event: (kind "cc"/"on"/"off", MIDI channel 1-16, number, value)
pub type MidiEvent = (String, u8, u8, u8);

#[derive(Default)]
pub struct MidiParser {
    status: u8,
    data: Vec<u8>,
}

impl MidiParser {
    pub fn feed(&mut self, bytes: &[u8]) -> Vec<MidiEvent> {
        let mut events = Vec::new();
        for &byte in bytes {
            if byte >= 0xF8 {
                continue; // real-time (clock, active sensing): may come anywhere
            }
            if byte >= 0x80 {
                self.status = if byte < 0xF0 { byte } else { 0 }; // system messages cancel running status
                self.data.clear();
                continue;
            }
            if self.status == 0 {
                continue;
            }
            self.data.push(byte);
            let kind = self.status & 0xF0;
            let need = if kind == 0xC0 || kind == 0xD0 { 1 } else { 2 };
            if self.data.len() < need {
                continue;
            }
            let a = self.data[0];
            let b = self.data.get(1).copied().unwrap_or(0);
            self.data.clear();
            let channel = (self.status & 0x0F) + 1;
            match kind {
                0xB0 => events.push(("cc".into(), channel, a, b)),
                0x90 => events.push((if b != 0 { "on" } else { "off" }.into(), channel, a, b)),
                0x80 => events.push(("off".into(), channel, a, b)),
                _ => {}
            }
        }
        events
    }
}

/// Audio taper for a 0-127 fader: the top is 0 dB, about -12 dB at the middle, the bottom silence.
pub fn fader_to_db(value: i64) -> f64 {
    if value <= 0 {
        return MIN_DB;
    }
    let v = value.min(127) as f64;
    (40.0 * (v / 127.0).log10()).max(MIN_DB)
}

/// A relative encoder's value as clicks: 1-63 clockwise, 65-127 the other way (two's complement).
pub fn encoder_delta(value: i64) -> i64 {
    if value == 0 || value == 64 {
        0
    } else if value < 64 {
        value
    } else {
        value - 128
    }
}

/// The control request an event triggers under a binding, or None.
pub fn request_for(binding: &Value, kind: &str, value: i64) -> Option<Value> {
    let get = |k: &str| binding.get(k).and_then(|x| x.as_str()).unwrap_or("");
    let action = get("action");
    let control = get("control");
    let mut request = Map::new();
    request.insert("cmd".into(), json!(action));
    if !get("channel").is_empty() {
        request.insert("channel".into(), json!(get("channel")));
    }
    if !get("mix").is_empty() {
        request.insert("mix".into(), json!(get("mix")));
    }
    if action == "level" || action == "master" {
        if control == "fader" && kind == "cc" {
            request.insert("db".into(), json!(fader_to_db(value)));
        } else if control == "encoder" && kind == "cc" {
            let clicks = encoder_delta(value);
            if clicks == 0 {
                return None;
            }
            let step = binding
                .get("step_db")
                .and_then(|x| x.as_f64())
                .unwrap_or(1.0);
            request.insert("step".into(), json!(clicks as f64 * step));
        } else {
            return None;
        }
        return Some(Value::Object(request));
    }
    // mute buttons act on press only (a CC counts as pressed above zero)
    let pressed = kind == "on" || (kind == "cc" && value > 0);
    if control != "button" || !pressed {
        return None;
    }
    request.insert("state".into(), json!("toggle"));
    Some(Value::Object(request))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn running_status_and_real_time_bytes() {
        let mut p = MidiParser::default();
        let events = p.feed(&[0xB0, 7, 100, 0xF8, 7, 50, 0x91, 36, 0, 0xC0, 5]);
        assert_eq!(events.len(), 3);
        assert_eq!(events[1], ("cc".to_string(), 1, 7, 50));
        assert_eq!(events[2], ("off".to_string(), 2, 36, 0));
    }

    #[test]
    fn faders_encoders_and_buttons() {
        assert_eq!(fader_to_db(127), 0.0);
        assert_eq!(fader_to_db(0), MIN_DB);
        assert_eq!(encoder_delta(127), -1);
        let b = json!({"action": "mute", "control": "button", "channel": "mic"});
        assert_eq!(
            request_for(&b, "on", 127).unwrap()["state"],
            json!("toggle")
        );
        assert!(request_for(&b, "off", 0).is_none());
    }
}
