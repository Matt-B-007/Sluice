// SPDX-License-Identifier: GPL-3.0-or-later
//! The Effects window's two small choices and your own presets (0.15.0-beta.21, the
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
        ("Normal", "An ordinary room: some fan or traffic and a little echo.",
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

pub fn effects_of<'a>(data: &'a Value, channel_id: &str) -> Vec<&'a Value> {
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
    // (0.16.0-beta.14) a file that is there but cannot be read as styles is kept: the next style saved wrote over it, and all of
    // yours were gone
    if std::fs::read_to_string(path)
        .is_ok_and(|t| !serde_json::from_str::<Value>(&t).is_ok_and(|v| v.is_object()))
    {
        let aside = path.with_file_name("presets.unreadable.json");
        std::fs::rename(path, &aside).map_err(|e| e.to_string())?;
        crate::note!(
            "sluice: your styles could not be read; they are kept as {}",
            aside.display()
        );
    }
    let tmp = path.with_extension("json.tmp");
    let write = || -> std::io::Result<()> {
        use std::io::Write;
        let mut file = std::fs::File::create(&tmp)?;
        file.write_all(text.as_bytes())?;
        file.sync_all()?;
        std::fs::rename(&tmp, path)
    };
    write().map_err(|e| {
        let _ = std::fs::remove_file(&tmp);
        e.to_string()
    })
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

// (0.16.0-beta.2) The voice as it was when its style (or your own preset) and its room were chosen is kept whole with
// the channel, in "voice_base": {style, mine (true for your own preset), room, effects: [the effects then, as preset
// entries]}. Advanced's marks, its Resets and Back to the preset all go by it, so they cover your own presets and every
// part (the gate, Soften S sounds, the input level), not only what the four styles set. Settings from before have no copy:
// the style and room nearest to the voice stand in for the ones chosen (`base`), and Sluice keeps that copy the first time
// it starts (`tidy`).

/// How many of the entries the channel's effects are not as (a choice's distance from the voice now).
fn mismatches(data: &Value, channel_id: &str, entries: &[Value]) -> usize {
    entries
        .iter()
        .filter(|e| !matches(data, channel_id, std::slice::from_ref(e)))
        .count()
}

/// The style or room nearest to the channel's voice (the fewest entries that differ; the first on a tie).
pub fn nearest(data: &Value, channel_id: &str, axis_name: &str) -> &'static str {
    axis(axis_name)
        .into_iter()
        .min_by_key(|(_, _, entries)| mismatches(data, channel_id, entries))
        .map(|(n, _, _)| n)
        .unwrap_or("")
}

/// Where the channel's voice started: the style or preset chosen, the room, and the effects as they were then.
pub struct Base {
    pub style: String,
    pub mine: bool,
    pub room: String,
    pub effects: Vec<Value>,
    /// (not kept with the channel yet: worked out from the nearest style and room)
    pub derived: bool,
}

/// The effects a style (or your own preset) and a room give the channel now, without changing it.
fn effects_after(
    data: &Value,
    channel_id: &str,
    style: &[Value],
    personal: bool,
    room: &[Value],
) -> Vec<Value> {
    let mut copy = data.clone();
    apply(&mut copy, channel_id, style, personal);
    apply(&mut copy, channel_id, room, false);
    snapshot(&copy, channel_id)
}

pub fn base(data: &Value, channel_id: &str, mine: &serde_json::Map<String, Value>) -> Base {
    let kept = channel_of(data, channel_id)
        .map(|c| c["voice_base"].clone())
        .unwrap_or(Value::Null);
    let named = |n: &str, a: &str| {
        axis(a)
            .into_iter()
            .find(|(x, _, _)| *x == n)
            .map(|(_, _, e)| e)
    };
    let mut style = kept["style"].as_str().unwrap_or("").to_string();
    let mut is_mine = kept["mine"].as_bool().unwrap_or(false)
        || (named(&style, "style").is_none() && mine.contains_key(&style));
    let style_entries: Option<Vec<Value>> = if is_mine {
        mine.get(&style).and_then(Value::as_array).cloned()
    } else {
        named(&style, "style")
    };
    let style_entries = match style_entries {
        Some(e) => e,
        None => {
            // (no style kept, or your preset was deleted since: the nearest style)
            style = nearest(data, channel_id, "style").to_string();
            is_mine = false;
            named(&style, "style").unwrap_or_default()
        }
    };
    let mut room = kept["room"].as_str().unwrap_or("").to_string();
    let room_entries = match named(&room, "room") {
        Some(e) => e,
        None => {
            room = nearest(data, channel_id, "room").to_string();
            named(&room, "room").unwrap_or_default()
        }
    };
    match kept["effects"].as_array() {
        Some(e) => Base {
            style,
            mine: is_mine,
            room,
            effects: e.clone(),
            derived: false,
        },
        None => Base {
            effects: effects_after(data, channel_id, &style_entries, is_mine, &room_entries),
            style,
            mine: is_mine,
            room,
            derived: true,
        },
    }
}

fn keep_base(data: &mut Value, channel_id: &str, b: &Base) {
    if let Some(c) = edit::channel_mut(data, channel_id) {
        c["voice_base"] =
            json!({"style": b.style, "mine": b.mine, "room": b.room, "effects": b.effects});
    }
}

/// Keeps the channel's voice as it is now as where it started, with the style (or your own preset, `mine`) just chosen.
pub fn remember_base(data: &mut Value, channel_id: &str, style: &str, mine: bool) {
    let room = channel_of(data, channel_id)
        .and_then(|c| c["voice_base"]["room"].as_str())
        .map(str::to_string)
        .unwrap_or_else(|| nearest(data, channel_id, "room").to_string());
    let b = Base {
        style: style.to_string(),
        mine,
        room,
        effects: snapshot(data, channel_id),
        derived: false,
    };
    keep_base(data, channel_id, &b);
}

/// Keeps the room just chosen: its two reducers as they are now, the rest as it was.
pub fn remember_room(
    data: &mut Value,
    channel_id: &str,
    room: &str,
    mine: &serde_json::Map<String, Value>,
) {
    let mut b = base(data, channel_id, mine);
    let now = snapshot(data, channel_id);
    let kinds = ["echo_reducer", "noise_reducer"];
    b.effects
        .retain(|e| !kinds.contains(&e["type"].as_str().unwrap_or("")));
    b.effects.extend(
        now.into_iter()
            .filter(|e| kinds.contains(&e["type"].as_str().unwrap_or(""))),
    );
    b.room = room.to_string();
    keep_base(data, channel_id, &b);
}

/// An effect kind in the words Voice › Advanced uses (0.16.0-beta.2; shared by the bug report and the log since 0.16.0-beta.3).
pub fn part_name(kind: &str) -> &str {
    match kind {
        "noise_gate" => "gate",
        "noise_reducer" => "noise removal",
        "echo_reducer" => "room echo",
        "eq" => "tone curve",
        "highpass" => "cut low rumble",
        "deesser" => "soften S sounds",
        "compressor" => "even out",
        "limiter" => "limit",
        "gain" => "input level",
        other => other,
    }
}

/// Settings from before 0.16.0-beta.2: each channel with effects gets the copy of where its voice started (the nearest
/// style and room), once. What was done, for the log.
pub fn tidy(data: &mut Value, mine: &serde_json::Map<String, Value>) -> Vec<String> {
    let ids: Vec<String> = data["channels"]
        .as_array()
        .into_iter()
        .flatten()
        .filter(|c| {
            c["effects"].as_array().is_some_and(|e| !e.is_empty())
                && !c["voice_base"]["effects"].is_array()
        })
        .filter_map(|c| c["id"].as_str().map(str::to_string))
        .collect();
    ids.into_iter()
        .map(|id| {
            let b = base(data, &id, mine);
            keep_base(data, &id, &b);
            // (in Advanced's words: 0.16.0-beta.3, it said "echo_reducer, compressor")
            let moved: Vec<String> = changed_kinds(data, &id, mine)
                .iter()
                .map(|k| part_name(k).to_string())
                .collect();
            format!(
                "{id}'s voice starts from {} and {}{}",
                b.style,
                b.room,
                if moved.is_empty() {
                    String::new()
                } else {
                    format!(", changed: {}", moved.join(", "))
                }
            )
        })
        .collect()
}

/// The same switch and values, a value either side leaves out being its default (a part added with its starting
/// values keeps none of them).
fn same_values(e: &Value, want: &Value) -> bool {
    let keys: std::collections::BTreeSet<&String> = [e, want]
        .iter()
        .flat_map(|x| {
            x["params"]
                .as_object()
                .into_iter()
                .flatten()
                .map(|(k, _)| k)
        })
        .collect();
    e["bypass"].as_bool().unwrap_or(false) == want["bypass"].as_bool().unwrap_or(false)
        && keys
            .iter()
            .all(|k| (crate::chain::param(e, k) - crate::chain::param(want, k)).abs() < 1e-3)
}

/// The kinds of effect that differ from where the voice started: a value moved, switched on or off, or added since.
pub fn changed_kinds(
    data: &Value,
    channel_id: &str,
    mine: &serde_json::Map<String, Value>,
) -> Vec<String> {
    let b = base(data, channel_id, mine);
    let now = effects_of(data, channel_id);
    let mut out: Vec<String> = vec![];
    let mut add = |k: &str| {
        if !k.is_empty() && !out.iter().any(|o| o == k) {
            out.push(k.to_string());
        }
    };
    for want in &b.effects {
        let kind = want["type"].as_str().unwrap_or("");
        match now.iter().find(|e| e["type"].as_str() == Some(kind)) {
            Some(e) if same_values(e, want) => {}
            None if want["bypass"].as_bool().unwrap_or(false) => {}
            _ => add(kind),
        }
    }
    for e in &now {
        let kind = e["type"].as_str().unwrap_or("");
        let builtin = e["kind"].as_str().unwrap_or("builtin") == "builtin";
        if builtin
            && !e["bypass"].as_bool().unwrap_or(false)
            && !b.effects.iter().any(|w| w["type"].as_str() == Some(kind))
        {
            add(kind);
        }
    }
    out
}

/// Takes these kinds as they are now into where the voice started (0.16.0-beta.3: what Tune my mic measured for you is
/// not a change from your style).
pub fn rebase(
    data: &mut Value,
    channel_id: &str,
    mine: &serde_json::Map<String, Value>,
    kinds: &[String],
) {
    let mut b = base(data, channel_id, mine);
    let now = snapshot(data, channel_id);
    let wanted = |e: &Value| kinds.iter().any(|k| e["type"].as_str() == Some(k.as_str()));
    b.effects.retain(|e| !wanted(e));
    b.effects.extend(now.into_iter().filter(|e| wanted(e)));
    keep_base(data, channel_id, &b);
}

/// Puts the voice back where it started (all of it, or only these kinds): the values then, and a part added since
/// switched off. Whether anything changed.
pub fn restore_base(
    data: &mut Value,
    channel_id: &str,
    mine: &serde_json::Map<String, Value>,
    kinds: Option<&[String]>,
) -> bool {
    let wanted = |k: &str| kinds.is_none_or(|ks| ks.iter().any(|x| x == k));
    let b = base(data, channel_id, mine);
    let before = data.clone();
    // (each value the part has now is set: one the copy leaves out goes back to its default)
    let now = effects_of(data, channel_id)
        .into_iter()
        .cloned()
        .collect::<Vec<_>>();
    let entries: Vec<Value> = b
        .effects
        .iter()
        .filter(|e| wanted(e["type"].as_str().unwrap_or("")))
        .map(|want| {
            let mut w = want.clone();
            let kind = want["type"].as_str().unwrap_or("");
            if let Some(e) = now.iter().find(|e| e["type"].as_str() == Some(kind)) {
                for (k, _) in e["params"].as_object().into_iter().flatten() {
                    if w["params"].get(k).is_none() {
                        w["params"][k.as_str()] = json!(crate::chain::param(want, k));
                    }
                }
            }
            w
        })
        .collect();
    apply(data, channel_id, &entries, true);
    let extra: Vec<String> = effects_of(data, channel_id)
        .iter()
        .filter(|e| {
            let kind = e["type"].as_str().unwrap_or("");
            e["kind"].as_str().unwrap_or("builtin") == "builtin"
                && wanted(kind)
                && kind != "limiter"
                && !b.effects.iter().any(|w| w["type"].as_str() == Some(kind))
        })
        .filter_map(|e| e["id"].as_str().map(str::to_string))
        .collect();
    for id in extra {
        set_bypass(data, channel_id, &id, true);
    }
    if b.derived {
        keep_base(data, channel_id, &b);
    }
    *data != before
}

/// The EQ's bands where the voice started, for Tone: [low_db, mid_db, high_db, low_hz, mid_hz, high_hz].
fn base_of(
    data: &Value,
    channel_id: &str,
    mine: &serde_json::Map<String, Value>,
) -> Option<Vec<f64>> {
    base(data, channel_id, mine)
        .effects
        .iter()
        .find(|e| e["type"].as_str() == Some("eq"))
        .map(eq_values)
}

/// (0.16.0-beta.4) where a channel's voice started from, put back as it was before (null: none was written down)
pub fn set_base(data: &mut Value, channel_id: &str, base: Value) -> bool {
    let Some(c) = crate::edit::channel_mut(data, channel_id) else {
        return false;
    };
    let Some(map) = c.as_object_mut() else {
        return false;
    };
    if base.is_object() {
        map.insert("voice_base".into(), base);
    } else {
        map.remove("voice_base");
    }
    true
}

/// The three dials as the window shows them, as JSON: {style (the style or your own preset the voice is exactly on, or
/// ""), style_mine, base_style (where it started), base_mine, base_room, derived, room, noise: "off"|"low"|"high", tone
/// (dB, minus is warmer), tone_custom, has_eq, steady, effects: count, changed: [kinds]}.
pub fn voice_summary(
    data: &Value,
    channel_id: &str,
    mine: &serde_json::Map<String, Value>,
) -> Value {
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
            let base = base_of(data, channel_id, mine).unwrap_or_else(|| now.clone());
            let (dl, dm, dh) = (now[0] - base[0], now[1] - base[1], now[2] - base[2]);
            let tilt = (dh - dl) / 2.0;
            // (the bands moved some other way than Tone moves them: the mid, a frequency, or low and high together)
            let custom = dm.abs() > 0.05
                || (dh + dl).abs() > 0.1
                || (3..6).any(|i| (now[i] - base[i]).abs() > 0.5);
            (tilt, custom)
        }
    };
    let b = base(data, channel_id, mine);
    // (your own preset the voice started from comes first: one saved from Broadcast with a gate of its own is also
    // Broadcast to the styles, which only look at what they set)
    let started_mine = b.mine
        && mine
            .get(&b.style)
            .and_then(Value::as_array)
            .is_some_and(|e| !e.is_empty() && matches(data, channel_id, e));
    // (and from your own preset, moved since, it is that preset changed, not a style it happens to match)
    let mut style = if started_mine {
        b.style.clone()
    } else if b.mine {
        String::new()
    } else {
        current(data, channel_id, "style")
    };
    let mut style_mine = started_mine;
    if style.is_empty() && !b.mine {
        // (your own preset, exactly as saved)
        if let Some(name) = mine
            .iter()
            .find(|(_, e)| {
                e.as_array()
                    .is_some_and(|e| !e.is_empty() && matches(data, channel_id, e))
            })
            .map(|(n, _)| n.clone())
        {
            style = name;
            style_mine = true;
        }
    }
    json!({
        "style": style,
        "style_mine": style_mine,
        "base_style": b.style,
        "base_mine": b.mine,
        "base_room": b.room,
        "derived": b.derived,
        "room": current(data, channel_id, "room"),
        "noise": noise,
        "tone": (tone * 10.0).round() / 10.0,
        "tone_custom": custom,
        "has_eq": eq.is_some(),
        "steady": on("compressor"),
        "effects": effects.len(),
        "changed": changed_kinds(data, channel_id, mine),
    })
}

/// Tone: tilts the EQ from where the voice style left it, `tilt` dB brighter (minus: warmer): the high band up by that
/// much and the low band down by it. An EQ is added (or switched on) if the channel has none on.
pub fn set_tone(
    data: &mut Value,
    channel_id: &str,
    tilt: f64,
    mine: &serde_json::Map<String, Value>,
) -> bool {
    if !tilt.is_finite() {
        return false;
    }
    let tilt = tilt.clamp(-6.0, 6.0);
    if eq_of(data, channel_id).is_none() && edit::add_effect(data, channel_id, "eq").is_none() {
        return false;
    }
    if base_of(data, channel_id, mine).is_none() {
        // (where the voice started had no EQ: the EQ as it is now is where Tone starts)
        let mut b = base(data, channel_id, mine);
        b.effects.extend(
            snapshot(data, channel_id)
                .into_iter()
                .filter(|e| e["type"].as_str() == Some("eq")),
        );
        keep_base(data, channel_id, &b);
    }
    let (Some(base), Some(eq)) = (base_of(data, channel_id, mine), eq_of(data, channel_id)) else {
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

    fn none() -> serde_json::Map<String, Value> {
        serde_json::Map::new()
    }

    fn id_of(data: &Value, kind: &str) -> String {
        effects_of(data, "mic")
            .iter()
            .find(|e| e["type"] == kind)
            .and_then(|e| e["id"].as_str())
            .unwrap()
            .to_string()
    }

    /// (0.16.0-beta.2) Natural with Even out at 4 : 1 and the limit at -5 dB, and no record of the style chosen (settings
    /// from before 0.16): the bug report of 2026-12-17 said "your own"
    fn natural_moved() -> Value {
        let mut data = demo();
        apply(&mut data, "mic", &styles()[0].2, false);
        apply(&mut data, "mic", &rooms()[1].2, false);
        let (c, l) = (id_of(&data, "compressor"), id_of(&data, "limiter"));
        edit::set_effect_param(&mut data, "mic", &c, "ratio", 4.0);
        edit::set_effect_param(&mut data, "mic", &l, "threshold_db", -5.0);
        edit::channel_mut(&mut data, "mic").unwrap()["voice_base"] = Value::Null;
        data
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
        remember_base(&mut data, "mic", "Broadcast", false);
        let v = voice_summary(&data, "mic", &none());
        assert_eq!(v["tone"], json!(0.0));
        assert_eq!(v["tone_custom"], json!(false));
        assert!(set_tone(&mut data, "mic", -3.0, &none()));
        let v = voice_summary(&data, "mic", &none());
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
        assert_eq!(
            voice_summary(&data, "mic", &none())["tone_custom"],
            json!(true)
        );
    }

    #[test]
    fn noise_follows_the_room_and_steady_is_the_compressor() {
        let mut data = demo();
        apply(&mut data, "mic", &rooms()[0].2, false);
        assert_eq!(voice_summary(&data, "mic", &none())["noise"], json!("off"));
        apply(&mut data, "mic", &rooms()[1].2, false);
        assert_eq!(voice_summary(&data, "mic", &none())["noise"], json!("low"));
        apply(&mut data, "mic", &rooms()[2].2, false);
        assert_eq!(voice_summary(&data, "mic", &none())["noise"], json!("high"));
        assert!(set_steady(&mut data, "mic", false));
        assert_eq!(voice_summary(&data, "mic", &none())["steady"], json!(false));
        assert!(set_steady(&mut data, "mic", true));
        assert_eq!(voice_summary(&data, "mic", &none())["steady"], json!(true));
    }

    #[test]
    fn settings_from_before_start_from_the_nearest_style_and_say_what_moved() {
        let mut data = natural_moved();
        let v = voice_summary(&data, "mic", &none());
        assert_eq!(v["style"], json!(""));
        assert_eq!(v["base_style"], json!("Natural"));
        assert_eq!(v["base_room"], json!("Normal"));
        assert_eq!(v["derived"], json!(true));
        assert_eq!(v["changed"], json!(["compressor", "limiter"]));
        // the first start keeps that, once
        let said = tidy(&mut data, &none());
        assert!(
            said.iter().any(|s| s
                .contains("mic's voice starts from Natural and Normal, changed: even out, limit")),
            "{said:?}"
        );
        assert_eq!(
            voice_summary(&data, "mic", &none())["derived"],
            json!(false)
        );
        assert!(tidy(&mut data, &none()).is_empty(), "only once");
        // Back to the preset: Natural again, and nothing marked
        assert!(restore_base(&mut data, "mic", &none(), None));
        let v = voice_summary(&data, "mic", &none());
        assert_eq!(v["style"], json!("Natural"));
        assert_eq!(v["changed"], json!([]));
    }

    #[test]
    fn your_own_preset_is_recognised_marked_and_put_back() {
        let mut data = demo();
        edit::add_effect(&mut data, "mic", "deesser").unwrap();
        apply(&mut data, "mic", &styles()[1].2, false);
        let gate = id_of(&data, "noise_gate");
        edit::set_effect_param(&mut data, "mic", &gate, "threshold_db", -37.0);
        let mut mine = none();
        mine.insert("Late night".into(), Value::from(snapshot(&data, "mic")));
        remember_base(&mut data, "mic", "Late night", true);
        let v = voice_summary(&data, "mic", &mine);
        assert_eq!(
            v["style"],
            json!("Late night"),
            "not \"Late night (changed)\""
        );
        assert_eq!(v["style_mine"], json!(true));
        assert_eq!(v["changed"], json!([]));
        // a part no style sets is marked too, and Reset of just that part puts it back
        edit::set_effect_param(&mut data, "mic", &gate, "threshold_db", -50.0);
        let ds = id_of(&data, "deesser");
        edit::set_effect_param(&mut data, "mic", &ds, "reduction_db", 4.0);
        let v = voice_summary(&data, "mic", &mine);
        assert_eq!(v["style"], json!(""));
        assert_eq!(v["base_style"], json!("Late night"));
        assert_eq!(v["base_mine"], json!(true));
        assert_eq!(v["changed"], json!(["noise_gate", "deesser"]));
        assert!(restore_base(
            &mut data,
            "mic",
            &mine,
            Some(&["noise_gate".to_string()])
        ));
        assert_eq!(
            voice_summary(&data, "mic", &mine)["changed"],
            json!(["deesser"])
        );
        assert!(restore_base(&mut data, "mic", &mine, None));
        assert_eq!(
            voice_summary(&data, "mic", &mine)["style"],
            json!("Late night")
        );
    }

    #[test]
    fn a_part_added_since_is_marked_and_switched_off_by_back_to_the_preset() {
        // (the demo's mic has no Soften S sounds)
        let mut data = demo();
        apply(&mut data, "mic", &styles()[0].2, false);
        remember_base(&mut data, "mic", "Natural", false);
        assert_eq!(voice_summary(&data, "mic", &none())["changed"], json!([]));
        edit::add_effect(&mut data, "mic", "deesser").unwrap();
        assert_eq!(
            voice_summary(&data, "mic", &none())["changed"],
            json!(["deesser"])
        );
        assert!(restore_base(&mut data, "mic", &none(), None));
        assert_eq!(voice_summary(&data, "mic", &none())["changed"], json!([]));
        let d = effects_of(&data, "mic")
            .into_iter()
            .find(|e| e["type"] == "deesser")
            .unwrap()
            .clone();
        assert_eq!(d["bypass"], json!(true));
    }

    #[test]
    fn choosing_a_room_keeps_what_else_moved() {
        let mut data = natural_moved();
        tidy(&mut data, &none());
        apply(&mut data, "mic", &rooms()[2].2, false);
        remember_room(&mut data, "mic", "Noisy", &none());
        let v = voice_summary(&data, "mic", &none());
        assert_eq!(v["base_room"], json!("Noisy"));
        assert_eq!(v["changed"], json!(["compressor", "limiter"]));
    }

    /// (0.16.0-beta.3) a new install starts on Natural with the Quiet room (noise removal and room echo off, and the window
    /// says so), nothing marked as moved and nothing for the first start to tidy: it had four parts, no tone curve, and
    /// started as "Natural (changed)" with a note about settings from before
    #[test]
    fn a_new_install_starts_on_natural_and_quiet_with_nothing_moved() {
        let mut data: Value = serde_json::from_str(include_str!("fresh.json")).unwrap();
        let v = voice_summary(&data, "mic", &none());
        assert_eq!(v["style"], json!("Natural"));
        assert_eq!(v["room"], json!("Quiet"));
        assert_eq!(v["noise"], json!("off"));
        assert_eq!(v["derived"], json!(false));
        assert_eq!(v["changed"], json!([]));
        assert!(tidy(&mut data, &none()).is_empty());
    }

    #[test]
    fn what_tune_my_mic_measures_is_not_marked_as_moved() {
        let mut data: Value = serde_json::from_str(include_str!("fresh.json")).unwrap();
        let gate = id_of(&data, "noise_gate");
        edit::set_effect_param(&mut data, "mic", &gate, "threshold_db", -33.0);
        assert_eq!(
            voice_summary(&data, "mic", &none())["changed"],
            json!(["noise_gate"])
        );
        rebase(&mut data, "mic", &none(), &["noise_gate".to_string()]);
        assert_eq!(voice_summary(&data, "mic", &none())["changed"], json!([]));
    }

    /// (0.16.0-beta.4) Undo after Tune my mic put the gate back but kept the start Tune my mic wrote, so the voice showed as
    /// changed when it was exactly as before
    #[test]
    fn undo_after_tune_my_mic_leaves_nothing_marked_as_moved() {
        let mut data: Value = serde_json::from_str(include_str!("fresh.json")).unwrap();
        let before = data["channels"][0]["voice_base"].clone();
        assert_eq!(data["channels"][0]["id"], "mic");
        let gate = id_of(&data, "noise_gate");
        // Tune my mic: a measured gate, written down as the new start
        edit::set_effect_param(&mut data, "mic", &gate, "threshold_db", -33.0);
        rebase(&mut data, "mic", &none(), &["noise_gate".to_string()]);
        // Undo: the gate as it was, and the start as it was
        let fresh: Value = serde_json::from_str(include_str!("fresh.json")).unwrap();
        let old = fresh["channels"][0]["effects"]
            .as_array()
            .unwrap()
            .iter()
            .find(|e| e["type"] == "noise_gate")
            .unwrap()
            .clone();
        let c = edit::channel_mut(&mut data, "mic").unwrap();
        for e in c["effects"].as_array_mut().unwrap() {
            if e["type"] == "noise_gate" {
                *e = old.clone();
            }
        }
        assert_eq!(
            voice_summary(&data, "mic", &none())["changed"],
            json!(["noise_gate"]),
            "without the start put back"
        );
        assert!(set_base(&mut data, "mic", before));
        assert_eq!(voice_summary(&data, "mic", &none())["changed"], json!([]));
        assert_eq!(voice_summary(&data, "mic", &none())["style"], "Natural");
    }

    /// (0.16.0-beta.14) a damaged file of your styles was written over by the next one saved
    #[test]
    fn styles_that_cannot_be_read_are_kept_when_one_is_saved() {
        let dir = std::env::temp_dir().join(format!("sluice-styles-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        let path = dir.join("presets.json");
        std::fs::write(&path, "{\"Evening\": [{").unwrap();
        let mut mine = load_mine(&path);
        assert!(mine.is_empty());
        mine.insert("New".into(), json!([]));
        save_mine(&path, &mine).unwrap();
        assert!(load_mine(&path).contains_key("New"));
        let kept = std::fs::read_to_string(dir.join("presets.unreadable.json")).unwrap();
        assert!(kept.contains("Evening"));
        // (a good file is only written over)
        std::fs::remove_file(dir.join("presets.unreadable.json")).unwrap();
        save_mine(&path, &mine).unwrap();
        assert!(!dir.join("presets.unreadable.json").exists());
        std::fs::remove_dir_all(&dir).unwrap();
    }
}
