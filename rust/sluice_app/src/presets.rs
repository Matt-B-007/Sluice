// SPDX-License-Identifier: GPL-3.0-or-later
//! The Effects window's two small choices and your own presets (0.15.0-beta.21; presets.py in the Python window, the
//! same values). *Room* is about the space around you and only sets the two reducers; *Voice style* is about how you want
//! to sound and only sets the high-pass, EQ, compressor and limiter. Each effect belongs to one of them, so the two never
//! fight. Neither sets the gate threshold or the Gain: they depend on your microphone (Measure my room, Check my voice
//! level). Presets you save yourself keep everything, those two included, in presets.json beside the settings file.

use serde_json::{json, Value};

use crate::edit;

fn entry(kind: &str, bypass: bool, params: &[(&str, f64)]) -> Value {
    json!({"type": kind, "bypass": bypass,
           "params": params.iter().map(|(k, v)| (k.to_string(), json!(v))).collect::<serde_json::Map<String, Value>>()})
}

/// [(name, what it is, entries)]
pub fn rooms() -> Vec<(&'static str, &'static str, Vec<Value>)> {
    vec![
        ("Quiet", "Treated or very quiet room: both reducers off (no extra delay).",
         vec![entry("echo_reducer", true, &[]), entry("noise_reducer", true, &[])]),
        ("Normal", "An ordinary room: some fan or traffic and a little echo. The starting choice.",
         vec![entry("echo_reducer", false, &[("reverb_time", 0.6), ("reduction_db", 9.0)]), entry("noise_reducer", false, &[("reduction_db", 12.0)])]),
        ("Noisy", "A loud fan, bare walls: more reduction and a longer echo time.",
         vec![entry("echo_reducer", false, &[("reverb_time", 0.8), ("reduction_db", 12.0)]), entry("noise_reducer", false, &[("reduction_db", 18.0)])]),
        ("Very noisy", "As much reduction as is sensible. Some risk of a thin voice: only if Noisy is not enough.",
         vec![entry("echo_reducer", false, &[("reverb_time", 1.0), ("reduction_db", 15.0)]), entry("noise_reducer", false, &[("reduction_db", 22.0)])]),
    ]
}

pub fn styles() -> Vec<(&'static str, &'static str, Vec<Value>)> {
    let chain = |hp: f64, eq: [f64; 7], comp: [f64; 5], lim: [f64; 2]| {
        vec![
            entry("highpass", false, &[("cutoff_frequency_hz", hp)]),
            entry(
                "eq",
                false,
                &[
                    ("low_hz", eq[0]),
                    ("low_db", eq[1]),
                    ("mid_hz", eq[2]),
                    ("mid_db", eq[3]),
                    ("mid_q", eq[4]),
                    ("high_hz", eq[5]),
                    ("high_db", eq[6]),
                ],
            ),
            entry(
                "compressor",
                false,
                &[
                    ("threshold_db", comp[0]),
                    ("ratio", comp[1]),
                    ("attack_ms", comp[2]),
                    ("release_ms", comp[3]),
                    ("makeup_db", comp[4]),
                ],
            ),
            entry(
                "limiter",
                false,
                &[("threshold_db", lim[0]), ("release_ms", lim[1])],
            ),
        ]
    };
    vec![
        (
            "Natural",
            "Sounds like you, only tidier. The starting choice.",
            chain(
                80.0,
                [120.0, -1.0, 250.0, -2.0, 1.0, 4000.0, 2.0],
                [-28.0, 2.5, 15.0, 120.0, 3.0],
                [-2.0, 60.0],
            ),
        ),
        (
            "Broadcast",
            "Warm, full and even, like radio or a podcast.",
            chain(
                80.0,
                [150.0, 2.0, 300.0, -1.5, 1.0, 3500.0, 3.0],
                [-30.0, 3.5, 12.0, 160.0, 6.0],
                [-1.5, 60.0],
            ),
        ),
        (
            "Game chat",
            "Clear and punchy so teammates hear every word over the game.",
            chain(
                110.0,
                [200.0, -2.0, 300.0, -2.0, 1.0, 3000.0, 4.0],
                [-34.0, 6.0, 6.0, 100.0, 8.0],
                [-3.0, 50.0],
            ),
        ),
        (
            "Recording",
            "Close to the raw microphone with room left to edit later.",
            chain(
                60.0,
                [120.0, 0.0, 250.0, 0.0, 1.0, 8000.0, 0.0],
                [-18.0, 1.5, 30.0, 200.0, 0.0],
                [-3.0, 80.0],
            ),
        ),
    ]
}

fn axis(name: &str) -> Vec<(&'static str, &'static str, Vec<Value>)> {
    if name == "room" {
        rooms()
    } else {
        styles()
    }
}

fn effects_of<'a>(data: &'a Value, channel_id: &str) -> Vec<&'a Value> {
    data["channels"]
        .as_array()
        .into_iter()
        .flatten()
        .find(|c| c["id"].as_str() == Some(channel_id))
        .and_then(|c| c["effects"].as_array())
        .map(|e| e.iter().collect())
        .unwrap_or_default()
}

/// Whether the channel's effects are as these entries say (each value within 0.001, bypass the same; an effect a
/// bypassed entry names may also be missing).
fn matches(data: &Value, channel_id: &str, entries: &[Value]) -> bool {
    let effects = effects_of(data, channel_id);
    entries.iter().all(|want| {
        let kind = want["type"].as_str().unwrap_or("");
        let bypass = want["bypass"].as_bool().unwrap_or(false);
        match effects.iter().find(|e| e["type"].as_str() == Some(kind)) {
            None => bypass,
            Some(e) => {
                e["bypass"].as_bool().unwrap_or(false) == bypass
                    && (bypass
                        || want["params"]
                            .as_object()
                            .into_iter()
                            .flatten()
                            .all(|(k, v)| {
                                (crate::chain::param(e, k) - v.as_f64().unwrap_or(0.0)).abs() < 1e-3
                            }))
            }
        }
    })
}

/// The Room or Voice style choice the channel is on, or "" when a value has been moved ("(changed)").
pub fn current(data: &Value, channel_id: &str, axis_name: &str) -> String {
    axis(axis_name)
        .into_iter()
        .find(|(_, _, entries)| matches(data, channel_id, entries))
        .map(|(n, _, _)| n.to_string())
        .unwrap_or_default()
}

/// Set the channel's effects as the entries say: effects it lacks are added (in the usual order), the others changed.
/// Ready-made choices never set the gate threshold or the Gain (`personal` presets do). How many effects were set.
pub fn apply(data: &mut Value, channel_id: &str, entries: &[Value], personal: bool) -> usize {
    let mut done: Vec<String> = vec![];
    for want in entries {
        let kind = want["type"].as_str().unwrap_or("").to_string();
        if edit::builtin_name(&kind).is_empty() || (kind == "gain" && !personal) {
            continue;
        }
        let bypass = want["bypass"].as_bool().unwrap_or(false);
        let found = effects_of(data, channel_id)
            .iter()
            .find(|e| {
                e["type"].as_str() == Some(kind.as_str())
                    && !done.iter().any(|d| e["id"].as_str() == Some(d))
            })
            .and_then(|e| e["id"].as_str().map(str::to_string));
        let id = match found {
            Some(id) => id,
            None if bypass => continue, // (nothing to switch off)
            None => match edit::add_effect(data, channel_id, &kind) {
                Some(id) => id,
                None => continue,
            },
        };
        for (k, v) in want["params"].as_object().into_iter().flatten() {
            if kind == "noise_gate" && k == "threshold_db" && !personal {
                continue;
            }
            edit::set_effect_param(data, channel_id, &id, k, v.as_f64().unwrap_or(0.0));
        }
        if let Some(e) = data["channels"]
            .as_array_mut()
            .into_iter()
            .flatten()
            .find(|c| c["id"].as_str() == Some(channel_id))
            .and_then(|c| c["effects"].as_array_mut())
            .and_then(|list| {
                list.iter_mut()
                    .find(|e| e["id"].as_str() == Some(id.as_str()))
            })
        {
            e["bypass"] = json!(bypass);
        }
        done.push(id);
    }
    done.len()
}

/// The channel's effects as preset entries (your own presets keep everything).
pub fn snapshot(data: &Value, channel_id: &str) -> Vec<Value> {
    effects_of(data, channel_id)
        .into_iter()
        .filter(|e| e["kind"].as_str().unwrap_or("builtin") == "builtin")
        .map(|e| json!({"type": e["type"], "bypass": e["bypass"].as_bool().unwrap_or(false), "params": e["params"].clone()}))
        .collect()
}

/// Your presets, {name: entries}; a missing or damaged file is no presets.
pub fn load_mine(path: &std::path::Path) -> serde_json::Map<String, Value> {
    std::fs::read_to_string(path)
        .ok()
        .and_then(|t| serde_json::from_str::<Value>(&t).ok())
        .and_then(|v| v.as_object().cloned())
        .map(|m| m.into_iter().filter(|(_, v)| v.is_array()).collect())
        .unwrap_or_default()
}

pub fn save_mine(
    path: &std::path::Path,
    presets: &serde_json::Map<String, Value>,
) -> Result<(), String> {
    let text =
        serde_json::to_string_pretty(&Value::Object(presets.clone())).map_err(|e| e.to_string())?;
    let tmp = path.with_extension("json.tmp");
    std::fs::write(&tmp, text).map_err(|e| e.to_string())?;
    std::fs::rename(&tmp, path).map_err(|e| e.to_string())
}

// --------------------------------------------------------------------------- the three voice dials (0.16.0-beta.1)
//
// The window's front shows a channel's effects as three dials: Noise (the Room choice: Off is Quiet, Low is Normal,
// High is Noisy or more), Tone (warmer or brighter: the EQ's low and high bands tilted against each other, measured
// from the voice style last chosen) and Steady (the Compressor on or off). Voice › Advanced turns every value itself.

/// The EQ's bands as they were when a voice style was last chosen, kept with the channel ("voice_base"), so Tone can be
/// measured from them: [low_db, mid_db, high_db, low_hz, mid_hz, high_hz].
const EQ_KEYS: [&str; 6] = ["low_db", "mid_db", "high_db", "low_hz", "mid_hz", "high_hz"];

fn channel_of<'a>(data: &'a Value, channel_id: &str) -> Option<&'a Value> {
    data["channels"]
        .as_array()?
        .iter()
        .find(|c| c["id"].as_str() == Some(channel_id))
}

fn eq_of(data: &Value, channel_id: &str) -> Option<Value> {
    effects_of(data, channel_id)
        .into_iter()
        .find(|e| e["type"].as_str() == Some("eq"))
        .cloned()
}

fn eq_values(eq: &Value) -> Vec<f64> {
    EQ_KEYS.iter().map(|k| crate::chain::param(eq, k)).collect()
}

/// Remembers the EQ as it is now as the start of Tone, with the style's name (after a voice style or a preset of your
/// own is chosen).
pub fn remember_base(data: &mut Value, channel_id: &str, style: &str) {
    let base = eq_of(data, channel_id).map(|e| eq_values(&e));
    if let Some(c) = edit::channel_mut(data, channel_id) {
        let room = c["voice_base"]["room"].clone();
        c["voice_base"] = json!({"style": style, "eq": base.unwrap_or_default(), "room": room});
    }
}

/// Remembers the Room choice last made, so Advanced can mark what moved since (0.16.0-beta.1).
pub fn remember_room(data: &mut Value, channel_id: &str, room: &str) {
    if let Some(c) = edit::channel_mut(data, channel_id) {
        if !c["voice_base"].is_object() {
            c["voice_base"] = json!({});
        }
        c["voice_base"]["room"] = json!(room);
    }
}

/// The kinds of effect whose values differ from the style and room last chosen (each entry within 0.001, on or off the
/// same), for Advanced's marks.
fn changed_kinds(data: &Value, channel_id: &str) -> Vec<String> {
    let base = channel_of(data, channel_id)
        .map(|c| c["voice_base"].clone())
        .unwrap_or(Value::Null);
    let mut entries: Vec<Value> = vec![];
    for (axis_name, key) in [("style", "style"), ("room", "room")] {
        if let Some(name) = base[key].as_str() {
            if let Some((_, _, e)) = axis(axis_name).into_iter().find(|(n, _, _)| *n == name) {
                entries.extend(e);
            }
        }
    }
    entries
        .iter()
        .filter(|want| !matches(data, channel_id, std::slice::from_ref(want)))
        .filter_map(|want| want["type"].as_str().map(str::to_string))
        .collect()
}

fn base_of(data: &Value, channel_id: &str) -> Option<Vec<f64>> {
    let b = channel_of(data, channel_id)?["voice_base"]["eq"].as_array()?;
    let v: Vec<f64> = b.iter().filter_map(Value::as_f64).collect();
    (v.len() == EQ_KEYS.len()).then_some(v)
}

/// The three dials as the window shows them, as JSON: {style, base_style, room, noise: "off"|"low"|"high", tone (dB,
/// minus is warmer), tone_custom, has_eq, steady, effects: count}.
pub fn voice_summary(data: &Value, channel_id: &str) -> Value {
    let effects = effects_of(data, channel_id);
    let on = |kind: &str| {
        effects
            .iter()
            .any(|e| e["type"].as_str() == Some(kind) && !e["bypass"].as_bool().unwrap_or(false))
    };
    let reduction = effects
        .iter()
        .find(|e| {
            e["type"].as_str() == Some("noise_reducer") && !e["bypass"].as_bool().unwrap_or(false)
        })
        .map(|e| crate::chain::param(e, "reduction_db"));
    let noise = match reduction {
        None if !on("echo_reducer") => "off",
        Some(db) if db > 13.0 => "high",
        _ => "low",
    };
    let eq = eq_of(data, channel_id).filter(|e| !e["bypass"].as_bool().unwrap_or(false));
    let (tone, custom) = match &eq {
        None => (0.0, false),
        Some(e) => {
            let now = eq_values(e);
            let base = base_of(data, channel_id).unwrap_or_else(|| now.clone());
            let (dl, dm, dh) = (now[0] - base[0], now[1] - base[1], now[2] - base[2]);
            let tilt = (dh - dl) / 2.0;
            // (the bands moved some other way than Tone moves them: the mid, a frequency, or low and high together)
            let custom = dm.abs() > 0.05
                || (dh + dl).abs() > 0.1
                || (3..6).any(|i| (now[i] - base[i]).abs() > 0.5);
            (tilt, custom)
        }
    };
    let base_style = channel_of(data, channel_id)
        .and_then(|c| c["voice_base"]["style"].as_str())
        .unwrap_or("")
        .to_string();
    let base_room = channel_of(data, channel_id)
        .and_then(|c| c["voice_base"]["room"].as_str())
        .unwrap_or("")
        .to_string();
    json!({
        "style": current(data, channel_id, "style"),
        "base_style": base_style,
        "room": current(data, channel_id, "room"),
        "noise": noise,
        "tone": (tone * 10.0).round() / 10.0,
        "tone_custom": custom,
        "has_eq": eq.is_some(),
        "steady": on("compressor"),
        "effects": effects.len(),
        "changed": changed_kinds(data, channel_id),
        "base_room": base_room,
    })
}

/// Tone: tilts the EQ from where the voice style left it, `tilt` dB brighter (minus: warmer): the high band up by that
/// much and the low band down by it. An EQ is added (or switched on) if the channel has none on.
pub fn set_tone(data: &mut Value, channel_id: &str, tilt: f64) -> bool {
    if !tilt.is_finite() {
        return false;
    }
    let tilt = tilt.clamp(-6.0, 6.0);
    if eq_of(data, channel_id).is_none() && edit::add_effect(data, channel_id, "eq").is_none() {
        return false;
    }
    if base_of(data, channel_id).is_none() {
        let style = channel_of(data, channel_id)
            .and_then(|c| c["voice_base"]["style"].as_str())
            .unwrap_or("")
            .to_string();
        remember_base(data, channel_id, &style);
    }
    let (Some(base), Some(eq)) = (base_of(data, channel_id), eq_of(data, channel_id)) else {
        return false;
    };
    let id = eq["id"].as_str().unwrap_or("").to_string();
    if eq["bypass"].as_bool().unwrap_or(false) {
        set_bypass(data, channel_id, &id, false);
    }
    edit::set_effect_param(data, channel_id, &id, "low_db", base[0] - tilt)
        && edit::set_effect_param(data, channel_id, &id, "high_db", base[2] + tilt)
}

/// Steady: the Compressor on or off (added, as the voice style has it, if the channel has none).
pub fn set_steady(data: &mut Value, channel_id: &str, on: bool) -> bool {
    let id = effects_of(data, channel_id)
        .into_iter()
        .find(|e| e["type"].as_str() == Some("compressor"))
        .and_then(|e| e["id"].as_str().map(str::to_string));
    let id = match id {
        Some(id) => id,
        None if on => match edit::add_effect(data, channel_id, "compressor") {
            Some(id) => id,
            None => return false,
        },
        None => return true,
    };
    set_bypass(data, channel_id, &id, !on)
}

fn set_bypass(data: &mut Value, channel_id: &str, effect_id: &str, bypass: bool) -> bool {
    let Some(c) = edit::channel_mut(data, channel_id) else {
        return false;
    };
    match c["effects"]
        .as_array_mut()
        .and_then(|l| l.iter_mut().find(|e| e["id"].as_str() == Some(effect_id)))
    {
        Some(e) => {
            e["bypass"] = json!(bypass);
            true
        }
        None => false,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn demo() -> Value {
        serde_json::from_str(include_str!("demo.json")).unwrap()
    }

    #[test]
    fn a_choice_is_applied_and_then_recognised_and_moving_a_value_is_changed() {
        let mut data = demo();
        apply(&mut data, "mic", &styles()[2].2, false);
        assert_eq!(current(&data, "mic", "style"), "Game chat");
        apply(&mut data, "mic", &rooms()[0].2, false);
        assert_eq!(current(&data, "mic", "room"), "Quiet");
        assert_eq!(
            current(&data, "mic", "style"),
            "Game chat",
            "a Room choice does not touch the voice style"
        );
        // a value moved by 0.01: changed
        let hp = effects_of(&data, "mic")
            .iter()
            .find(|e| e["type"] == "highpass")
            .unwrap()["id"]
            .as_str()
            .unwrap()
            .to_string();
        edit::set_effect_param(&mut data, "mic", &hp, "cutoff_frequency_hz", 110.01);
        assert_eq!(current(&data, "mic", "style"), "");
    }

    #[test]
    fn ready_made_choices_leave_the_gate_and_gain_but_your_own_keep_them() {
        let mut data = demo();
        let gate = |d: &Value| {
            effects_of(d, "mic")
                .iter()
                .find(|e| e["type"] == "noise_gate")
                .map(|e| crate::chain::param(e, "threshold_db"))
        };
        let before = gate(&data);
        let mine =
            vec![json!({"type": "noise_gate", "bypass": false, "params": {"threshold_db": -33.0}})];
        apply(&mut data, "mic", &styles()[0].2, false);
        assert_eq!(gate(&data), before);
        apply(&mut data, "mic", &mine, true);
        assert_eq!(gate(&data), Some(-33.0));
        let snap = snapshot(&data, "mic");
        assert!(snap.iter().any(|e| e["type"] == "noise_gate"));
    }

    #[test]
    fn your_presets_are_kept_in_a_file() {
        let path = std::env::temp_dir().join(format!("sluice-presets-{}.json", std::process::id()));
        let mut m = serde_json::Map::new();
        m.insert(
            "Late night".into(),
            json!([{"type": "gain", "bypass": false, "params": {"gain_db": 3.0}}]),
        );
        save_mine(&path, &m).unwrap();
        assert_eq!(load_mine(&path), m);
        std::fs::write(&path, "not json").unwrap();
        assert!(load_mine(&path).is_empty());
        let _ = std::fs::remove_file(path);
    }
    #[test]
    fn tone_tilts_the_eq_from_the_style_and_moving_the_mid_is_custom() {
        let mut data = demo();
        apply(&mut data, "mic", &styles()[1].2, false);
        remember_base(&mut data, "mic", "Broadcast");
        let v = voice_summary(&data, "mic");
        assert_eq!(v["tone"], json!(0.0));
        assert_eq!(v["tone_custom"], json!(false));
        assert!(set_tone(&mut data, "mic", -3.0));
        let v = voice_summary(&data, "mic");
        assert_eq!(v["tone"], json!(-3.0)); // warmer
        assert_eq!(v["tone_custom"], json!(false));
        assert_eq!(v["base_style"], json!("Broadcast"));
        let eq = effects_of(&data, "mic")
            .into_iter()
            .find(|e| e["type"] == "eq")
            .unwrap()["id"]
            .as_str()
            .unwrap()
            .to_string();
        edit::set_effect_param(&mut data, "mic", &eq, "mid_db", 3.0);
        assert_eq!(voice_summary(&data, "mic")["tone_custom"], json!(true));
    }

    #[test]
    fn noise_follows_the_room_and_steady_is_the_compressor() {
        let mut data = demo();
        apply(&mut data, "mic", &rooms()[0].2, false);
        assert_eq!(voice_summary(&data, "mic")["noise"], json!("off"));
        apply(&mut data, "mic", &rooms()[1].2, false);
        assert_eq!(voice_summary(&data, "mic")["noise"], json!("low"));
        apply(&mut data, "mic", &rooms()[2].2, false);
        assert_eq!(voice_summary(&data, "mic")["noise"], json!("high"));
        assert!(set_steady(&mut data, "mic", false));
        assert_eq!(voice_summary(&data, "mic")["steady"], json!(false));
        assert!(set_steady(&mut data, "mic", true));
        assert_eq!(voice_summary(&data, "mic")["steady"], json!(true));
    }
}
