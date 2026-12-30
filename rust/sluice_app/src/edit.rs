// SPDX-License-Identifier: GPL-3.0-or-later
//! The changes the window makes to the settings, beyond a fader or a mute:
//! channels added, renamed, given devices or removed; apps given to a channel; effects added, set, moved or removed; a
//! mix's device and master level. Each works on the settings as JSON, so keys the Rust window does not know are kept.

use serde_json::{json, Value};

pub const CHANNEL_COLORS: [&str; 8] = [
    "#2dd4bf", "#3ddc84", "#ff9f43", "#b78cff", "#a3e635", "#f5c542", "#e879f9", "#8aa0b8",
];
pub const BUILTIN_ORDER: [&str; 9] = [
    "gain",
    "highpass",
    "echo_reducer",
    "noise_reducer",
    "noise_gate",
    "eq",
    "deesser",
    "compressor",
    "limiter",
];
pub const VOICE_CHAIN: [&str; 7] = [
    "highpass",
    "echo_reducer",
    "noise_reducer",
    "noise_gate",
    "eq",
    "compressor",
    "limiter",
];

pub fn builtin_name(kind: &str) -> &'static str {
    match kind {
        "gain" => "Gain",
        "highpass" => "High-pass",
        "echo_reducer" => "Echo Reducer",
        "noise_reducer" => "Noise Reducer",
        "noise_gate" => "Noise Gate",
        "eq" => "3-Band EQ",
        "deesser" => "De-esser",
        "compressor" => "Compressor",
        "limiter" => "Limiter",
        _ => "",
    }
}

/// model.slugify: lower case, letters and digits, "_" between, at most 16 characters.
pub fn slugify(label: &str) -> String {
    let mut out = String::new();
    let mut gap = false;
    for ch in label.to_lowercase().chars() {
        if ch.is_ascii_lowercase() || ch.is_ascii_digit() {
            if gap && !out.is_empty() {
                out.push('_');
            }
            gap = false;
            out.push(ch);
        } else {
            gap = true;
        }
    }
    let out: String = out.chars().take(16).collect();
    let out = out.trim_end_matches('_').to_string();
    if out.is_empty() {
        "channel".into()
    } else {
        out
    }
}

/// A new effect id: eight hex digits (model.new_effect_id).
pub fn new_effect_id() -> String {
    let mut bytes = [0u8; 4];
    if let Ok(mut f) = std::fs::File::open("/dev/urandom") {
        use std::io::Read;
        let _ = f.read_exact(&mut bytes);
    }
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

fn channels(data: &mut Value) -> Option<&mut Vec<Value>> {
    data.get_mut("channels")?.as_array_mut()
}

pub fn channel_mut<'a>(data: &'a mut Value, id: &str) -> Option<&'a mut Value> {
    channels(data)?
        .iter_mut()
        .find(|c| c.get("id").and_then(Value::as_str) == Some(id))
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

/// Adds a channel (model.Mixer.add_channel): its own device for OBS, at full level and unmuted in every mix, linked.
pub fn add_channel(data: &mut Value, label: &str) -> String {
    let label: String = label.trim().chars().take(24).collect();
    let label = if label.is_empty() {
        "Channel".to_string()
    } else {
        label
    };
    let base = slugify(&label);
    let taken: Vec<String> = data
        .get("channels")
        .and_then(Value::as_array)
        .map(|c| {
            c.iter()
                .filter_map(|c| c.get("id").and_then(Value::as_str).map(str::to_string))
                .collect()
        })
        .unwrap_or_default();
    let mut id = base.clone();
    let mut n = 2;
    while taken.contains(&id) {
        id = format!("{base}_{n}");
        n += 1;
    }
    let mixes = mix_ids(data);
    let color = CHANNEL_COLORS[taken.len() % CHANNEL_COLORS.len()];
    let channel = json!({
        "id": id, "label": label, "color": color, "devices": [], "apps": [],
        "levels": mixes.iter().map(|m| (m.clone(), json!(0.0))).collect::<serde_json::Map<String, Value>>(),
        "mutes": mixes.iter().map(|m| (m.clone(), json!(false))).collect::<serde_json::Map<String, Value>>(),
        "linked": true, "separate_output": true, "effects": [],
    });
    if data.get("channels").and_then(Value::as_array).is_none() {
        data["channels"] = json!([]);
    }
    if let Some(list) = channels(data) {
        list.push(channel);
    }
    id
}

/// Removes a channel; the Desktop channel stays (it is where every app on no other channel plays).
pub fn remove_channel(data: &mut Value, id: &str) -> bool {
    if id == "desktop" {
        return false;
    }
    match channels(data) {
        Some(list) => {
            let before = list.len();
            list.retain(|c| c.get("id").and_then(Value::as_str) != Some(id));
            list.len() != before
        }
        None => false,
    }
}

/// Undo for remove_channel (0.16.0-beta.17): the channel as it was, in the place where it was. An app you have put on another channel
/// since stays there, as each belongs to one. False if there is one with its id again.
pub fn restore_channel(data: &mut Value, channel: &Value, at: usize) -> bool {
    let Some(id) = channel["id"].as_str().filter(|i| !i.is_empty()) else {
        return false;
    };
    let Some(list) = channels(data) else {
        return false;
    };
    if list.iter().any(|c| c["id"].as_str() == Some(id)) {
        return false;
    }
    let elsewhere: Vec<Value> = list
        .iter()
        .flat_map(|c| c["apps"].as_array().into_iter().flatten().cloned())
        .collect();
    let mut back = channel.clone();
    if let Some(apps) = back["apps"].as_array_mut() {
        apps.retain(|a| !elsewhere.contains(a));
    }
    let at = at.min(list.len());
    list.insert(at, back);
    true
}

pub fn rename_channel(data: &mut Value, id: &str, label: &str) -> bool {
    let label: String = label.trim().chars().take(24).collect();
    if label.is_empty() {
        return false;
    }
    match channel_mut(data, id) {
        Some(c) => {
            c["label"] = Value::from(label);
            true
        }
        None => false,
    }
}

pub fn set_channel_color(data: &mut Value, id: &str, color: &str) -> bool {
    let ok = color.len() == 7
        && color.starts_with('#')
        && color[1..].chars().all(|c| c.is_ascii_hexdigit());
    match (ok, channel_mut(data, id)) {
        (true, Some(c)) => {
            c["color"] = Value::from(color.to_lowercase());
            true
        }
        _ => false,
    }
}

/// The channel's devices (inputs: "" is your default microphone).
pub fn set_devices(data: &mut Value, id: &str, devices: &[String]) -> bool {
    match channel_mut(data, id) {
        Some(c) => {
            let mut list: Vec<String> = Vec::new();
            for d in devices {
                if !list.contains(d) {
                    list.push(d.clone());
                }
            }
            c["devices"] = json!(list);
            true
        }
        None => false,
    }
}

/// Makes an app belong to exactly one channel ("" for none: it plays on Desktop).
/// Give OBS a channel (0.15.0-beta.21; the Python window's button in Set up your apps): a channel named OBS with OBS on
/// it, so what OBS plays (its media and browser sources, with "I hear it") has a dial of its own in Listen; muted in
/// Broadcast, because OBS records that sound itself and your stream would get it twice. The channel's id, or the id of the
/// channel OBS is already on.
pub fn give_obs_channel(data: &mut Value) -> String {
    let has = data["channels"].as_array().into_iter().flatten().find(|c| {
        c["apps"].as_array().into_iter().flatten().any(|a| {
            crate::engine::RECORDERS.contains(&a.as_str().unwrap_or("").to_lowercase().as_str())
        })
    });
    if let Some(c) = has {
        return c["id"].as_str().unwrap_or("").to_string();
    }
    let id = add_channel(data, "OBS");
    assign_app(data, "obs", &id);
    set_mute(data, &id, "stream", true);
    id
}

pub fn assign_app(data: &mut Value, app: &str, channel_id: &str) {
    let app = app.trim().to_lowercase();
    if app.is_empty() {
        return;
    }
    if let Some(list) = channels(data) {
        for c in list.iter_mut() {
            if let Some(apps) = c.get_mut("apps").and_then(Value::as_array_mut) {
                apps.retain(|a| a.as_str() != Some(app.as_str()));
            }
        }
    }
    if !channel_id.is_empty() {
        if let Some(c) = channel_mut(data, channel_id) {
            if c.get("apps").and_then(Value::as_array).is_none() {
                c["apps"] = json!([]);
            }
            if let Some(apps) = c.get_mut("apps").and_then(Value::as_array_mut) {
                apps.push(Value::from(app));
            }
        }
    }
}

fn effects_mut<'a>(data: &'a mut Value, channel_id: &str) -> Option<&'a mut Vec<Value>> {
    let c = channel_mut(data, channel_id)?;
    if c.get("effects").and_then(Value::as_array).is_none() {
        c["effects"] = json!([]);
    }
    c.get_mut("effects")?.as_array_mut()
}

fn new_effect(kind: &str) -> Value {
    json!({"id": new_effect_id(), "kind": "builtin", "name": builtin_name(kind), "type": kind, "path": "",
           "plugin_name": "", "bypass": false, "params": {}, "state": ""})
}

/// Puts the built-in effects in the order they run (model.canonical_order), keeping everything else in its place.
fn canonical_order(effects: &mut [Value]) {
    let rank = |e: &Value| {
        let kind = e.get("type").and_then(Value::as_str).unwrap_or("");
        BUILTIN_ORDER
            .iter()
            .position(|k| *k == kind)
            .unwrap_or(BUILTIN_ORDER.len())
    };
    let slots: Vec<usize> = (0..effects.len())
        .filter(|i| {
            effects[*i]
                .get("kind")
                .and_then(Value::as_str)
                .unwrap_or("builtin")
                == "builtin"
        })
        .collect();
    let mut ordered: Vec<Value> = slots.iter().map(|i| effects[*i].clone()).collect();
    ordered.sort_by_key(rank);
    for (slot, e) in slots.into_iter().zip(ordered) {
        effects[slot] = e;
    }
}

fn is_builtin(e: &Value, kind: &str) -> bool {
    e.get("kind").and_then(Value::as_str).unwrap_or("builtin") == "builtin"
        && e.get("type").and_then(Value::as_str) == Some(kind)
}

/// Takes off the second and later of each built-in effect on a channel (0.16.0-beta.10: see add_effect), keeping the first,
/// which is the one the window shows. How many went, by channel.
pub fn single_effects(data: &mut Value) -> Vec<(String, usize)> {
    let mut out = vec![];
    for c in channels(data).into_iter().flatten() {
        let id = c["id"].as_str().unwrap_or("?").to_string();
        let Some(effects) = c.get_mut("effects").and_then(Value::as_array_mut) else {
            continue;
        };
        let before = effects.len();
        let mut seen: Vec<String> = vec![];
        effects.retain(|e| {
            let kind = e
                .get("type")
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string();
            if !is_builtin(e, &kind) || builtin_name(&kind).is_empty() {
                return true;
            }
            let new = !seen.contains(&kind);
            seen.push(kind);
            new
        });
        if effects.len() != before {
            out.push((id, before - effects.len()));
        }
    }
    out
}

/// Adds a built-in effect where it usually runs in the chain (before the first effect that usually runs after it);
/// returns its id. (0.15.0-beta.24: the other effects stay where you put them. Until beta.23 adding one put the whole
/// chain back in the usual order, undoing any effect you had moved.)
pub fn add_effect(data: &mut Value, channel_id: &str, kind: &str) -> Option<String> {
    if builtin_name(kind).is_empty() {
        return None;
    }
    let effects = effects_mut(data, channel_id)?;
    // (0.16.0-beta.10) one of each: dragging the slider of a part that was off added another at every step of the drag, since
    // the window sees the settings again only when it is let go
    if let Some(e) = effects.iter().find(|e| is_builtin(e, kind)) {
        return e["id"].as_str().map(str::to_string);
    }
    let rank = |k: &str| {
        BUILTIN_ORDER
            .iter()
            .position(|o| *o == k)
            .unwrap_or(BUILTIN_ORDER.len())
    };
    let mine = rank(kind);
    let at = effects
        .iter()
        .position(|e| {
            e.get("kind").and_then(Value::as_str).unwrap_or("builtin") == "builtin"
                && rank(e.get("type").and_then(Value::as_str).unwrap_or("")) > mine
        })
        .unwrap_or(effects.len());
    let e = new_effect(kind);
    let id = e["id"].as_str().map(str::to_string);
    effects.insert(at, e);
    id
}

/// Lower this channel while you talk (0.16.0-beta.18).
pub fn set_duck(data: &mut Value, channel_id: &str, on: bool) -> bool {
    let Some(c) = channel_mut(data, channel_id) else {
        return false;
    };
    c["duck"] = json!(on);
    true
}

/// A switch in a channel's panel (0.16.0-beta.18): the effect of this kind on (added, if the channel has none) or off (kept, with what
/// it was set to).
pub fn set_effect_on(data: &mut Value, channel_id: &str, kind: &str, on: bool) -> bool {
    let there = effects_mut(data, channel_id).and_then(|l| {
        l.iter()
            .find(|e| is_builtin(e, kind))
            .map(|e| e["id"].clone())
    });
    let id = match there {
        Some(id) => id,
        None if on => match add_effect(data, channel_id, kind) {
            Some(id) => json!(id),
            None => return false,
        },
        None => return false,
    };
    match effects_mut(data, channel_id).and_then(|l| l.iter_mut().find(|e| e["id"] == id)) {
        Some(e) => {
            e["bypass"] = json!(!on);
            true
        }
        None => false,
    }
}

pub fn remove_effect(data: &mut Value, channel_id: &str, effect_id: &str) -> bool {
    match effects_mut(data, channel_id) {
        Some(effects) => {
            let before = effects.len();
            effects.retain(|e| e.get("id").and_then(Value::as_str) != Some(effect_id));
            before != effects.len()
        }
        None => false,
    }
}

/// One setting of an effect, kept within its range (effects.BUILTINS).
pub fn set_effect_param(
    data: &mut Value,
    channel_id: &str,
    effect_id: &str,
    key: &str,
    value: f64,
) -> bool {
    let Some(effects) = effects_mut(data, channel_id) else {
        return false;
    };
    let Some(e) = effects
        .iter_mut()
        .find(|e| e.get("id").and_then(Value::as_str) == Some(effect_id))
    else {
        return false;
    };
    let kind = e
        .get("type")
        .and_then(Value::as_str)
        .unwrap_or("")
        .to_string();
    let Some((lo, hi)) = param_range(&kind, key) else {
        return false;
    };
    if !value.is_finite() {
        return false;
    }
    if e.get("params").and_then(Value::as_object).is_none() {
        e["params"] = json!({});
    }
    e["params"][key] = json!(value.clamp(lo, hi));
    true
}

/// The ranges of every built-in effect's settings (effects.BUILTINS).
pub fn param_range(kind: &str, key: &str) -> Option<(f64, f64)> {
    Some(match (kind, key) {
        ("gain", "gain_db") => (-24.0, 24.0),
        ("highpass", "cutoff_frequency_hz") => (20.0, 500.0),
        ("echo_reducer", "reverb_time") => (0.2, 2.0),
        ("echo_reducer", "reduction_db") => (0.0, 20.0),
        ("noise_reducer", "reduction_db") => (0.0, 24.0),
        ("noise_reducer", "ai") => (0.0, 1.0),
        ("noise_gate", "threshold_db") => (-80.0, 0.0),
        ("noise_gate", "depth_db") => (0.0, 60.0),
        ("noise_gate", "attack_ms") => (0.5, 50.0),
        ("noise_gate", "hold_ms") => (0.0, 500.0),
        ("noise_gate", "release_ms") => (10.0, 1000.0),
        ("eq", "low_hz") => (40.0, 500.0),
        ("eq", "low_db") | ("eq", "mid_db") | ("eq", "high_db") => (-15.0, 15.0),
        ("eq", "mid_hz") => (200.0, 5000.0),
        ("eq", "mid_q") => (0.3, 5.0),
        ("eq", "high_hz") => (2000.0, 12000.0),
        ("deesser", "reduction_db") => (0.0, 12.0),
        ("compressor", "threshold_db") => (-60.0, 0.0),
        ("compressor", "ratio") => (1.0, 20.0),
        ("compressor", "attack_ms") => (1.0, 100.0),
        ("compressor", "release_ms") => (10.0, 1000.0),
        ("compressor", "makeup_db") => (0.0, 24.0),
        ("limiter", "threshold_db") => (-20.0, 0.0),
        ("limiter", "release_ms") => (10.0, 500.0),
        _ => return None,
    })
}

/// Moves an effect up (-1) or down (+1) among the channel's effects.
pub fn move_effect(data: &mut Value, channel_id: &str, effect_id: &str, delta: i64) -> bool {
    let Some(effects) = effects_mut(data, channel_id) else {
        return false;
    };
    let Some(at) = effects
        .iter()
        .position(|e| e.get("id").and_then(Value::as_str) == Some(effect_id))
    else {
        return false;
    };
    let to = at as i64 + delta;
    if to < 0 || to >= effects.len() as i64 {
        return false;
    }
    effects.swap(at, to as usize);
    true
}

/// The recommended voice chain, in place of the channel's built-in effects (model.voice_chain_effects).
pub fn apply_voice_chain(data: &mut Value, channel_id: &str) -> bool {
    let Some(effects) = effects_mut(data, channel_id) else {
        return false;
    };
    effects.retain(|e| e.get("kind").and_then(Value::as_str).unwrap_or("builtin") != "builtin");
    for kind in VOICE_CHAIN {
        effects.push(new_effect(kind));
    }
    canonical_order(effects);
    true
}

pub fn set_mix_device(data: &mut Value, mix_id: &str, device: &str) -> bool {
    let Some(mixes) = data.get_mut("mixes").and_then(Value::as_array_mut) else {
        return false;
    };
    match mixes
        .iter_mut()
        .find(|m| m.get("id").and_then(Value::as_str) == Some(mix_id))
    {
        Some(m) if mix_id == "monitor" => {
            m["device"] = Value::from(device);
            true
        }
        _ => false,
    }
}

pub fn set_master(data: &mut Value, mix_id: &str, db: f64) -> bool {
    if !db.is_finite() {
        return false; // (as set_level: 0.16.0-beta.14)
    }
    let Some(mixes) = data.get_mut("mixes").and_then(Value::as_array_mut) else {
        return false;
    };
    match mixes
        .iter_mut()
        .find(|m| m.get("id").and_then(Value::as_str) == Some(mix_id))
    {
        Some(m) => {
            m["gain_db"] = json!(((db.clamp(-60.0, 12.0)) * 10.0).round() / 10.0);
            true
        }
        None => false,
    }
}

/// A channel's level in a mix (model.Mixer.set_level). A linked channel's other mixes move by the same amount, so a
/// difference you set between You and Stream is kept (0.16.0-beta.1; they all took the same level before).
pub fn set_level(data: &mut Value, channel_id: &str, mix_id: &str, db: f64) -> bool {
    let db = if db.is_finite() {
        db.clamp(-60.0, 12.0)
    } else {
        return false;
    };
    let mixes = mix_ids(data);
    if !mixes.iter().any(|m| m == mix_id) {
        return false; // (no such mix: 0.16.0-beta.14, it said that it had)
    }
    let Some(c) = channel_mut(data, channel_id) else {
        return false;
    };
    let linked = c.get("linked").and_then(Value::as_bool).unwrap_or(false);
    if c.get("levels").and_then(Value::as_object).is_none() {
        c["levels"] = json!({});
    }
    if linked {
        // (0.16.0-beta.2) the difference between the mixes is kept with the channel ("link_gap", each mix's level less the
        // first's) from the first move after Link is switched on, so a mix held at silence or at the top on the way does
        // not lose it: before, both went down to -60 dB and came back up together, and the difference was gone.
        let level = |c: &Value, m: &str| c["levels"][m].as_f64().unwrap_or(0.0);
        if !c["link_gap"].is_object() {
            let first = mixes.first().map(|m| level(c, m)).unwrap_or(0.0);
            let gap: serde_json::Map<String, Value> = mixes
                .iter()
                .map(|m| (m.clone(), json!(level(c, m) - first)))
                .collect();
            c["link_gap"] = Value::Object(gap);
        }
        let gap = |c: &Value, m: &str| c["link_gap"][m].as_f64().unwrap_or(0.0);
        let reference = db - gap(c, mix_id);
        for m in &mixes {
            let moved = if m == mix_id {
                db
            } else {
                (reference + gap(c, m)).clamp(-60.0, 12.0)
            };
            c["levels"][m.as_str()] = json!(moved);
        }
    } else {
        c["levels"][mix_id] = json!(db);
    }
    true
}

pub fn set_mute(data: &mut Value, channel_id: &str, mix_id: &str, muted: bool) -> bool {
    let Some(c) = channel_mut(data, channel_id) else {
        return false;
    };
    if c.get("mutes").and_then(Value::as_object).is_none() {
        c["mutes"] = json!({});
    }
    c["mutes"][mix_id] = json!(muted);
    true
}

pub fn set_mix_mute(data: &mut Value, mix_id: &str, muted: bool) -> bool {
    let Some(mixes) = data.get_mut("mixes").and_then(Value::as_array_mut) else {
        return false;
    };
    match mixes
        .iter_mut()
        .find(|m| m.get("id").and_then(Value::as_str) == Some(mix_id))
    {
        Some(m) => {
            m["mute"] = json!(muted);
            true
        }
        None => false,
    }
}

/// Remembers each hint given (0.16.0-beta.7); whether any was new.
pub fn mark_all_seen(data: &mut Value, keys: &[Value]) -> bool {
    let before = data["hints_seen"].as_array().map_or(0, Vec::len);
    for k in keys.iter().filter_map(Value::as_str) {
        mark_seen(data, k);
    }
    data["hints_seen"].as_array().map_or(0, Vec::len) != before
}

/// What Reset keeps of hints_seen (0.16.0-beta.7): the hints themselves, not which apps were asked about or placed. Reset
/// takes every app off its channel, and one marked as asked about was never asked about again, so it stayed on Desktop;
/// and not that noise removal was chosen, since a reset turns it off again.
pub fn hints_after_reset(hints: &Value) -> Value {
    let apps = [
        "desktop-app:",
        "desktop-service:",
        "placed-app:",
        "unheard:",
    ];
    hints
        .as_array()
        .into_iter()
        .flatten()
        .filter(|h| {
            let h = h.as_str().unwrap_or("");
            h != "noise-chosen" && !apps.iter().any(|a| h.starts_with(a))
        })
        .cloned()
        .collect()
}

/// Remembers that a hint or the tour was seen (model.hints_seen).
pub fn mark_seen(data: &mut Value, key: &str) {
    if data.get("hints_seen").and_then(Value::as_array).is_none() {
        data["hints_seen"] = json!([]);
    }
    if let Some(list) = data.get_mut("hints_seen").and_then(Value::as_array_mut) {
        if !list.iter().any(|v| v.as_str() == Some(key)) {
            list.push(Value::from(key));
        }
    }
}

#[cfg(test)]
mod obs_channel_tests {
    use super::*;

    /// (0.16.0-beta.7) only the first of several was kept; and one already there is no change, so nothing is saved
    #[test]
    fn every_hint_given_is_remembered_and_once() {
        let mut data = json!({});
        let two = [json!("placed-app:kded6"), json!("desktop-service:kded6")];
        assert!(mark_all_seen(&mut data, &two));
        assert_eq!(data["hints_seen"], json!(two));
        assert!(!mark_all_seen(&mut data, &two));
        assert_eq!(data["hints_seen"], json!(two));
    }

    /// (0.16.0-beta.7) after Reset, apps are asked about and placed again; first run and the other hints stay seen
    #[test]
    fn reset_forgets_which_apps_were_asked_about() {
        let hints = json!([
            "firstrun",
            "desktop-app:vlc",
            "noise-chosen",
            "placed-app:steam:730",
            "desktop-service:kded6",
            "listen-note"
        ]);
        assert_eq!(
            hints_after_reset(&hints),
            json!(["firstrun", "listen-note"])
        );
        assert_eq!(hints_after_reset(&Value::Null), json!([]));
    }

    #[test]
    fn obs_gets_a_channel_muted_in_broadcast_once() {
        let mut data: Value = serde_json::from_str(include_str!("demo.json")).unwrap();
        let id = give_obs_channel(&mut data);
        let c = data["channels"]
            .as_array()
            .unwrap()
            .iter()
            .find(|c| c["id"] == id)
            .unwrap()
            .clone();
        assert_eq!(c["label"], "OBS");
        assert!(c["apps"].as_array().unwrap().iter().any(|a| a == "obs"));
        assert_eq!(c["mutes"]["stream"], true);
        // a second time: the same channel, no new one
        let count = data["channels"].as_array().unwrap().len();
        assert_eq!(give_obs_channel(&mut data), id);
        assert_eq!(data["channels"].as_array().unwrap().len(), count);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn demo() -> Value {
        serde_json::from_str(include_str!("demo.json")).unwrap()
    }

    /// (0.16.0-beta.10) dragging the slider of a part that was off made a new effect at every step
    #[test]
    fn a_channel_has_one_of_each_effect() {
        let mut d = demo();
        let first = add_effect(&mut d, "game", "gain").unwrap();
        for _ in 0..5 {
            assert_eq!(add_effect(&mut d, "game", "gain"), Some(first.clone()));
        }
        let count = |d: &Value, kind: &str| {
            d["channels"]
                .as_array()
                .unwrap()
                .iter()
                .find(|c| c["id"] == "game")
                .unwrap()["effects"]
                .as_array()
                .unwrap()
                .iter()
                .filter(|e| e["type"] == kind)
                .count()
        };
        assert_eq!(count(&d, "gain"), 1);
        // settings that already have copies: the first stays
        let copy =
            json!({"id": "x1", "kind": "builtin", "type": "gain", "params": {"gain_db": 6.0}});
        for _ in 0..3 {
            channel_mut(&mut d, "game").unwrap()["effects"]
                .as_array_mut()
                .unwrap()
                .push(copy.clone());
        }
        let compressors = count(&d, "compressor");
        assert_eq!(single_effects(&mut d), vec![("game".to_string(), 3)]);
        assert_eq!(
            (count(&d, "gain"), count(&d, "compressor")),
            (1, compressors)
        );
        assert!(single_effects(&mut d).is_empty());
    }

    #[test]
    fn ids_are_made_from_names_as_python_made_them() {
        assert_eq!(slugify("Voice Chat!"), "voice_chat");
        assert_eq!(slugify("  "), "channel");
        assert_eq!(slugify("A very long channel name here"), "a_very_long_chan");
        let mut d = demo();
        assert_eq!(add_channel(&mut d, "Game"), "game_2");
        let c = channel_mut(&mut d, "game_2").unwrap();
        assert_eq!(c["separate_output"], json!(true));
        assert_eq!(c["levels"]["stream"], json!(0.0));
    }

    #[test]
    fn the_desktop_channel_stays() {
        let mut d = demo();
        assert!(!remove_channel(&mut d, "desktop"));
        assert!(remove_channel(&mut d, "game"));
        assert!(channel_mut(&mut d, "game").is_none());
    }

    #[test]
    fn an_app_belongs_to_one_channel_at_most() {
        let mut d = demo();
        assign_app(&mut d, "Discord", "game");
        assign_app(&mut d, "discord", "music");
        let count = d["channels"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|c| c["apps"].as_array().unwrap().iter().any(|a| a == "discord"))
            .count();
        assert_eq!(count, 1);
        assert!(channel_mut(&mut d, "music").unwrap()["apps"]
            .as_array()
            .unwrap()
            .iter()
            .any(|a| a == "discord"));
        assign_app(&mut d, "discord", "");
        assert!(!channel_mut(&mut d, "music").unwrap()["apps"]
            .as_array()
            .unwrap()
            .iter()
            .any(|a| a == "discord"));
    }

    #[test]
    fn effects_go_where_they_run_and_settings_stay_in_range() {
        let mut d = demo();
        let lim = add_effect(&mut d, "game", "limiter").unwrap();
        let hp = add_effect(&mut d, "game", "highpass").unwrap();
        let ids: Vec<String> = channel_mut(&mut d, "game").unwrap()["effects"]
            .as_array()
            .unwrap()
            .iter()
            .map(|e| e["id"].as_str().unwrap().to_string())
            .collect();
        assert!(ids.iter().position(|i| *i == hp) < ids.iter().position(|i| *i == lim));
        // an effect you moved stays where you put it when another is added
        assert!(move_effect(&mut d, "game", &hp, 1)); // (past the compressor)
        assert!(move_effect(&mut d, "game", &hp, 1)); // (past the limiter)
        let gain = add_effect(&mut d, "game", "gain").unwrap();
        let ids: Vec<String> = channel_mut(&mut d, "game").unwrap()["effects"]
            .as_array()
            .unwrap()
            .iter()
            .map(|e| e["id"].as_str().unwrap().to_string())
            .collect();
        assert!(ids.iter().position(|i| *i == lim) < ids.iter().position(|i| *i == hp));
        assert_eq!(ids.first(), Some(&gain));
        assert!(set_effect_param(
            &mut d,
            "game",
            &lim,
            "threshold_db",
            -99.0
        ));
        let e = channel_mut(&mut d, "game").unwrap()["effects"]
            .as_array()
            .unwrap()
            .iter()
            .find(|e| e["id"] == lim.as_str())
            .unwrap()
            .clone();
        assert_eq!(e["params"]["threshold_db"], json!(-20.0));
        assert!(!set_effect_param(&mut d, "game", &lim, "nonsense", 1.0));
        assert!(remove_effect(&mut d, "game", &lim));
        assert!(apply_voice_chain(&mut d, "game"));
        assert_eq!(
            channel_mut(&mut d, "game").unwrap()["effects"]
                .as_array()
                .unwrap()
                .len(),
            VOICE_CHAIN.len()
        );
    }

    #[test]
    fn a_linked_channel_moves_both_levels_by_the_same_amount() {
        // (0.16.0-beta.1: the difference between them is kept; they both took the same level before)
        let mut d = demo();
        let c = channel_mut(&mut d, "game").unwrap();
        c["linked"] = json!(true);
        c["levels"] = json!({"monitor": -2.0, "stream": 0.0});
        set_level(&mut d, "game", "stream", -6.0);
        let c = channel_mut(&mut d, "game").unwrap().clone();
        assert_eq!(c["levels"]["stream"], json!(-6.0));
        assert_eq!(c["levels"]["monitor"], json!(-8.0));
        // (0.16.0-beta.2) down to silence and back: the 2 dB between them is still there
        set_level(&mut d, "game", "stream", -59.0);
        assert_eq!(
            channel_mut(&mut d, "game").unwrap()["levels"]["monitor"],
            json!(-60.0)
        );
        set_level(&mut d, "game", "stream", -6.0);
        assert_eq!(
            channel_mut(&mut d, "game").unwrap()["levels"]["monitor"],
            json!(-8.0)
        );
        channel_mut(&mut d, "game").unwrap()["linked"] = json!(false);
        set_level(&mut d, "game", "monitor", 99.0);
        let c = channel_mut(&mut d, "game").unwrap().clone();
        assert_eq!(c["levels"]["monitor"], json!(12.0));
        assert_eq!(c["levels"]["stream"], json!(-6.0));
    }

    #[test]
    fn effect_ids_are_eight_hex_digits() {
        let id = new_effect_id();
        assert_eq!(id.len(), 8);
        assert!(id.chars().all(|c| c.is_ascii_hexdigit()));
    }

    #[test]
    fn a_level_needs_a_mix_that_is_there_and_a_real_number() {
        let mut data: Value = serde_json::from_str(include_str!("demo.json")).unwrap();
        let before = data.clone();
        assert!(!set_level(&mut data, "game", "bogus", -10.0));
        assert!(!set_level(&mut data, "game", "monitor", f64::NAN));
        assert!(!set_master(&mut data, "monitor", f64::NAN));
        assert_eq!(data, before);
        assert!(set_level(&mut data, "game", "monitor", -10.0));
    }

    /// (0.16.0-beta.18) the switches of a channel's panel
    #[test]
    fn an_effect_is_switched_on_and_off_and_keeps_its_settings() {
        let mut d = json!({"channels": [{"id": "game", "label": "Game", "effects": []}]});
        assert!(!set_effect_on(&mut d, "game", "compressor", false)); // (nothing to switch off)
        assert!(set_effect_on(&mut d, "game", "compressor", true));
        assert_eq!(d["channels"][0]["effects"].as_array().unwrap().len(), 1);
        assert_eq!(d["channels"][0]["effects"][0]["bypass"], json!(false));
        let id = d["channels"][0]["effects"][0]["id"]
            .as_str()
            .unwrap()
            .to_string();
        assert!(set_effect_param(&mut d, "game", &id, "ratio", 5.0));
        assert!(set_effect_on(&mut d, "game", "compressor", false));
        assert_eq!(d["channels"][0]["effects"][0]["bypass"], json!(true));
        assert!(set_effect_on(&mut d, "game", "compressor", true));
        assert_eq!(d["channels"][0]["effects"].as_array().unwrap().len(), 1);
        assert_eq!(
            d["channels"][0]["effects"][0]["params"]["ratio"],
            json!(5.0)
        );
        assert!(!set_effect_on(&mut d, "game", "no such thing", true));
        assert!(!set_effect_on(&mut d, "nowhere", "compressor", true));
    }

    /// (0.16.0-beta.17) Undo after Remove channel
    #[test]
    fn a_removed_channel_comes_back_as_it_was() {
        let before = json!({"channels": [
            {"id": "desktop", "label": "Desktop", "apps": []},
            {"id": "music", "label": "Tunes", "apps": ["spotify", "vlc"], "levels": {"monitor": -8.0, "stream": -18.0},
             "mutes": {"stream": true}, "effects": [{"type": "compressor", "ratio": 3.0}], "linked": false},
            {"id": "game", "label": "Game", "apps": []}]});
        let music = before["channels"][1].clone();
        let mut d = before.clone();
        assert!(remove_channel(&mut d, "music"));
        assert!(restore_channel(&mut d, &music, 1));
        assert_eq!(d, before);
        // once only, and never something that is no channel
        assert!(!restore_channel(&mut d, &music, 1));
        assert!(!restore_channel(&mut d, &json!({}), 0));
        // an app put on another channel meanwhile stays there; a place that is gone is the end
        assert!(remove_channel(&mut d, "music"));
        d["channels"][1]["apps"] = json!(["vlc"]);
        assert!(restore_channel(&mut d, &music, 9));
        assert_eq!(d["channels"][2]["apps"], json!(["spotify"]));
        assert_eq!(d["channels"][1]["apps"], json!(["vlc"]));
    }
}
