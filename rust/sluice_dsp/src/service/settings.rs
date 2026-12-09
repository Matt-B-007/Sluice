// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0-beta.15: Sluice's settings file, read, checked and written by the service.
//!
//! ``check`` takes the file's text and returns what is valid in it, cleaned, with the same rules (and the same results) as
//! ``Mixer.from_dict`` had in Python: a setting that is missing or not right is left out, and Sluice keeps its default.
//! The lists of allowed values come from the caller (``rules``), so there is one place that says what they are.
//! ``save`` writes the file whole or not at all (a new file, then a rename) and keeps the last few versions as backups.

use super::pyrules::*;
use serde_json::{json, Map, Value};
use std::fs;
use std::io;
use std::path::{Path, PathBuf};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

pub const BACKUPS_KEPT: usize = 5;
pub const BACKUP_EVERY_SECONDS: f64 = 15.0 * 60.0;

/// The allowed values, from Python's model (``model.settings_rules()``).
pub struct Rules {
    version: Value,
    buffer_choices: Vec<i64>,
    close_choices: Vec<String>,
    level_units: Vec<String>,
    text_sizes: Vec<String>,
    accent_keys: Vec<String>,
    readout_modes: Vec<String>,
    readout_letters: Vec<String>,
    looks: Vec<String>,
    default_look: String,
    default_glass: f64,
    wallpapers: Vec<String>,
    default_wallpaper: String,
    min_db: f64,
    max_db: f64,
    channel_colors: Vec<String>,
    retired_colors: Map<String, Value>,
    builtin_order: Vec<String>,
    desktop: String,
    monitor: String,
    mixes: Vec<(String, String)>,
    widget_kinds: Vec<String>,
    max_widgets: usize,
    max_places: usize,
}

fn strings(v: &Value, key: &str) -> Result<Vec<String>, String> {
    v.get(key)
        .and_then(|x| x.as_array())
        .map(|a| {
            a.iter()
                .filter_map(|s| s.as_str().map(str::to_string))
                .collect()
        })
        .ok_or_else(|| format!("the rules have no list {key}"))
}

fn string(v: &Value, key: &str) -> Result<String, String> {
    v.get(key)
        .and_then(|x| x.as_str())
        .map(str::to_string)
        .ok_or_else(|| format!("the rules have no {key}"))
}

fn number(v: &Value, key: &str) -> Result<f64, String> {
    v.get(key)
        .and_then(|x| x.as_f64())
        .ok_or_else(|| format!("the rules have no number {key}"))
}

impl Rules {
    pub fn from_json(text: &str) -> Result<Rules, String> {
        let v: Value = serde_json::from_str(text).map_err(|e| e.to_string())?;
        let mixes = v
            .get("mixes")
            .and_then(|m| m.as_array())
            .ok_or("the rules have no mixes")?
            .iter()
            .filter_map(|p| {
                Some((
                    p.get(0)?.as_str()?.to_string(),
                    p.get(1)?.as_str()?.to_string(),
                ))
            })
            .collect();
        Ok(Rules {
            version: v.get("version").cloned().unwrap_or(Value::Null),
            buffer_choices: v
                .get("buffer_choices")
                .and_then(|x| x.as_array())
                .map(|a| a.iter().filter_map(|n| n.as_i64()).collect())
                .unwrap_or_default(),
            close_choices: strings(&v, "close_choices")?,
            level_units: strings(&v, "level_units")?,
            text_sizes: strings(&v, "text_sizes")?,
            accent_keys: strings(&v, "accent_keys")?,
            readout_modes: strings(&v, "readout_modes")?,
            readout_letters: strings(&v, "readout_letters")?,
            looks: strings(&v, "looks")?,
            default_look: string(&v, "default_look")?,
            default_glass: number(&v, "default_glass")?,
            wallpapers: strings(&v, "wallpapers")?,
            default_wallpaper: string(&v, "default_wallpaper")?,
            min_db: number(&v, "min_db")?,
            max_db: number(&v, "max_db")?,
            channel_colors: strings(&v, "channel_colors")?,
            retired_colors: v
                .get("retired_colors")
                .and_then(|x| x.as_object())
                .cloned()
                .unwrap_or_default(),
            builtin_order: strings(&v, "builtin_order")?,
            desktop: string(&v, "desktop")?,
            monitor: string(&v, "monitor")?,
            mixes,
            widget_kinds: strings(&v, "widget_kinds")?,
            max_widgets: number(&v, "max_widgets")? as usize,
            max_places: number(&v, "max_places")? as usize,
        })
    }

    fn clamp_db(&self, db: f64) -> f64 {
        // max(MIN_DB, min(MAX_DB, db)) with Python's argument order (no NaN reaches here: JSON has none)
        let low = if db < self.max_db { db } else { self.max_db };
        if low > self.min_db {
            low
        } else {
            self.min_db
        }
    }
}

/// ``data.get("version") != CONFIG_VERSION`` as Python compares: 2 and 2.0 are the same (a bool is 0 or 1).
fn same_number(v: Option<&Value>, want: &Value) -> bool {
    match (v.and_then(as_f64), want.as_f64()) {
        (Some(a), Some(b)) => a == b,
        _ => false,
    }
}

/// ``re.match(r"^#[0-9a-fA-F]{6}$", c)`` (Python's ``$`` also allows one newline at the end)
fn is_hex_color(c: &str) -> bool {
    let body = c.strip_suffix('\n').unwrap_or(c);
    body.len() == 7 && body.starts_with('#') && body[1..].chars().all(|x| x.is_ascii_hexdigit())
}

fn s(v: &str) -> Value {
    Value::String(v.to_string())
}

fn choices(list: &[&str]) -> Vec<String> {
    list.iter().map(|x| x.to_string()).collect()
}

/// ``list(d.items())[:n]``
fn first_items(m: &Map<String, Value>, n: usize) -> impl Iterator<Item = (&String, &Value)> {
    m.iter().take(n)
}

fn clean_places(value: Option<&Value>, max_places: usize) -> Map<String, Value> {
    let mut out = Map::new();
    if let Some(Value::Object(m)) = value {
        for (name, pair) in first_items(m, max_places) {
            let n = py_len(name);
            if n == 0 || n > 60 {
                continue;
            }
            if let Value::Array(p) = pair {
                if p.len() == 2
                    && p.iter().all(|x| {
                        is_int(x) && x.as_i64().is_some_and(|i| (-5000..=20000).contains(&i))
                    })
                {
                    out.insert(name.clone(), json!([p[0], p[1]]));
                }
            }
        }
    }
    out
}

fn clean_widget_spec(spec: &Value, rules: &Rules) -> Option<Value> {
    let m = spec.as_object()?;
    let kind = one_of(m.get("kind"), &rules.widget_kinds)?;
    let t = |key: &str| -> Value {
        match m.get(key) {
            Some(Value::String(x)) if (1..=60).contains(&py_len(x)) => s(x),
            _ => Value::Null,
        }
    };
    let n = |key: &str| -> Value {
        match m.get(key) {
            Some(x) if is_int(x) && x.as_i64().is_some_and(|i| (-5000..=20000).contains(&i)) => {
                x.clone()
            }
            _ => Value::Null,
        }
    };
    let mut out = Map::new();
    out.insert("kind".into(), s(kind));
    out.insert("mix".into(), t("mix"));
    out.insert("channel".into(), t("channel"));
    out.insert("x".into(), n("x"));
    out.insert("y".into(), n("y"));
    if kind == "channel" && out["channel"].is_null() {
        return None;
    }
    let places = clean_places(m.get("places"), rules.max_places);
    if !places.is_empty() {
        let screen = t("screen");
        let on_it = screen.as_str().is_some_and(|x| places.contains_key(x));
        out.insert("places".into(), Value::Object(places));
        if on_it {
            out.insert("screen".into(), screen);
        }
    }
    Some(Value::Object(out))
}

fn effect_from_dict(item: &Value) -> Option<Value> {
    let m = item.as_object()?;
    if text(m.get("kind")) != Some("builtin") {
        return None;
    }
    let t = |key: &str| text(m.get(key)).unwrap_or("").to_string();
    let id = t("id");
    let good_id = py_fullmatch(&id, |c| c.is_ascii_lowercase() || c.is_ascii_digit(), 1, 16);
    let mut params = Map::new();
    if let Some(Value::Object(p)) = m.get("params") {
        for (k, v) in p {
            if is_number(v) {
                params.insert(k.clone(), json!(v.as_f64().unwrap_or(0.0)));
            }
        }
    }
    let name = [t("name"), t("type")]
        .into_iter()
        .find(|x| !x.is_empty())
        .unwrap_or_else(|| "Effect".to_string());
    Some(json!({
        "id": if good_id { s(&id) } else { Value::Null },
        "kind": "builtin",
        "name": name,
        "type": t("type"),
        "path": t("path"),
        "plugin_name": t("plugin_name"),
        "bypass": matches!(m.get("bypass"), Some(Value::Bool(true))),
        "params": params,
        "state": t("state"),
    }))
}

/// A VST3 plugin's name for the one-time note (0.15.0-beta.13), or None for anything else.
fn retired_plugin_name(item: &Value) -> Option<String> {
    let m = item.as_object()?;
    if text(m.get("kind")) != Some("vst3") {
        return None;
    }
    let name = text(m.get("name")).unwrap_or("");
    let path = text(m.get("path")).unwrap_or("");
    let last = path.rsplit('/').next().unwrap_or("");
    let shown = [name, last]
        .into_iter()
        .find(|x| !x.is_empty())
        .unwrap_or("a VST3 plugin");
    Some(py_head(shown, 80))
}

fn canonical_order(effects: Vec<Value>, order: &[String]) -> Vec<Value> {
    let rank = |e: &Value| -> usize {
        let t = e.get("type").and_then(|x| x.as_str()).unwrap_or("");
        order.iter().position(|k| k == t).unwrap_or(order.len())
    };
    let mut sorted = effects;
    sorted.sort_by_key(rank); // (stable, as Python's sorted; every effect is built-in now)
    sorted
}

/// What ``Mixer.from_dict`` keeps of saved settings: ``{"ok": false}`` when they are not Sluice's (or from another
/// version), else ``{"ok": true, "set": {attribute: value}, "mixes": [...], "channels": [...] or null, ...}``.
pub fn check(data: &Value, rules: &Rules) -> Value {
    let Some(d) = data.as_object() else {
        return json!({"ok": false});
    };
    if !same_number(d.get("version"), &rules.version) {
        return json!({"ok": false});
    }
    let mut set = Map::new();
    let mut put = |k: &str, v: Value| {
        set.insert(k.to_string(), v);
    };
    if let Some(frames) = d.get("buffer_frames") {
        if is_int(frames)
            && frames
                .as_i64()
                .is_some_and(|f| rules.buffer_choices.contains(&f))
        {
            put("buffer_frames", frames.clone());
        }
    }
    if let Some(x) = one_of(d.get("close_action"), &rules.close_choices) {
        put("close_action", s(x));
    }
    put("auto_update", json!(is_true(d.get("auto_update"))));
    put("check_daily", json!(!is_false(d.get("check_daily"))));
    if let Some(x) = one_of(d.get("tray_click_v2"), &choices(&["panel", "window"])) {
        put("tray_click", s(x));
    }
    put(
        "minimize_to_tray",
        json!(is_true(d.get("minimize_to_tray"))),
    );
    put(
        "obs_desktop_auto",
        json!(!is_false(d.get("obs_desktop_auto"))),
    );
    put("voice_mic_auto", json!(!is_false(d.get("voice_mic_auto"))));
    if let Some(Value::Array(skip)) = d.get("mic_auto_skip") {
        let kept: Vec<Value> = skip
            .iter()
            .filter_map(|k| k.as_str())
            .filter(|k| !k.is_empty())
            .map(|k| s(&py_head(k, 80)))
            .take(50)
            .collect();
        put("mic_auto_skip", Value::Array(kept));
    }
    put("panel_pinned", json!(is_true(d.get("panel_pinned"))));
    if let Some(Value::Object(places)) = d.get("panel_places") {
        let mut out = Map::new();
        for (k, v) in first_items(places, 16) {
            if let Value::Array(p) = v {
                let nums: Vec<Option<i64>> = p.iter().map(as_int_or_bool).collect();
                let whole = p.iter().all(|n| is_int(n) || n.is_boolean());
                if p.len() == 2 && whole && nums.iter().all(|n| n.is_some_and(|i| i.abs() < 20000))
                {
                    out.insert(py_head(k, 80), json!([nums[0], nums[1]]));
                }
            }
        }
        put("panel_places", Value::Object(out));
    }
    put("update_notify", json!(!is_false(d.get("update_notify"))));
    if let Some(x) = text(d.get("notified_version")).filter(|x| py_len(x) <= 40) {
        put("notified_version", s(x));
    }
    if let Some(x) = d.get("last_update_check").filter(|x| is_number(x)) {
        put("last_update_check", json!(x.as_f64().unwrap_or(0.0)));
    }
    if let Some(x) = text(d.get("skipped_version")).filter(|x| py_len(x) <= 40) {
        put("skipped_version", s(x));
    }
    if let Some(x) = one_of(d.get("update_channel"), &choices(&["stable", "beta"])) {
        put("update_channel", s(x));
    }
    if let Some(x) = one_of(d.get("level_units"), &rules.level_units) {
        put("level_units", s(x));
    }
    if let Some(x) = one_of(d.get("text_size"), &rules.text_sizes) {
        put("text_size", s(x));
    }
    if let Some(x) = text(d.get("theme")).filter(|x| (1..=80).contains(&py_len(x))) {
        put("theme", s(x));
    }
    // data.get("skin", data.get("look")): the key "skin" counts when present, even if null
    let skin = if d.contains_key("skin") {
        d.get("skin")
    } else {
        d.get("look")
    };
    let skin = match text(skin) {
        Some("original") => Some("calm"),
        other => other,
    };
    if let Some(x) = skin.filter(|x| ["calm", "nexus", "tile", "glass"].contains(x)) {
        put("skin", s(x));
    }
    if let Some(x) = one_of(d.get("layout"), &choices(&["columns", "rows", "list"])) {
        put("layout", s(x));
    }
    let widget_skin = if d.contains_key("widget_skin") {
        d.get("widget_skin")
    } else {
        d.get("widget_look")
    };
    match text(widget_skin) {
        Some(x @ ("" | "calm" | "tile")) => put("widget_skin", s(x)),
        Some("nexus") => put("widget_skin", s("tile")),
        Some("glass") | Some("original") => put("widget_skin", s("calm")),
        _ => {}
    }
    if let Some(x) = text(d.get("widget_theme")).filter(|x| py_len(x) <= 80) {
        put("widget_theme", s(x));
    }
    let skin_colors = if d.contains_key("skin_colors") {
        d.get("skin_colors")
    } else {
        d.get("look_colors")
    };
    match skin_colors {
        Some(Value::Bool(b)) if is_true(d.get("house_colors")) => put("skin_colors", json!(*b)),
        _ => put("skin_colors", json!(false)),
    }
    put("reduce_effects", json!(is_true(d.get("reduce_effects"))));
    if let Some(x) = one_of(d.get("accent"), &rules.accent_keys) {
        put("accent", s(x));
    }
    put(
        "look",
        s(one_of(d.get("look"), &rules.looks).unwrap_or(&rules.default_look)),
    );
    let glass = match d.get("glass") {
        Some(Value::String(t)) => py_float_text(t),
        Some(v) => as_f64(v),
        None => None,
    };
    let glass = match glass {
        Some(g) if !g.is_nan() => g.clamp(0.0, 1.0),
        _ => rules.default_glass,
    };
    put("glass", json!(glass));
    put(
        "wallpaper",
        s(one_of(d.get("wallpaper"), &rules.wallpapers).unwrap_or(&rules.default_wallpaper)),
    );
    put(
        "wallpaper_picture",
        s(text(d.get("wallpaper_picture"))
            .filter(|x| py_len(x) <= 4096)
            .unwrap_or("")),
    );
    if let Some(x) = one_of(d.get("readout_mode"), &rules.readout_modes) {
        put("readout_mode", s(x));
    }
    if let Some(x) = one_of(d.get("readout_all"), &rules.readout_letters) {
        put("readout_all", s(x));
    }
    // the tray icon's style (0.15.0-beta.19): the logo's colours, white for a dark panel, dark for a light one
    if let Some(x) = one_of(d.get("tray_style"), &choices(&["colour", "light", "dark"])) {
        put("tray_style", s(x));
    }
    if let Some(x) = one_of(d.get("smoothness"), &choices(&["light", "smooth", "max"])) {
        put("smoothness", s(x));
    }
    if let Some(x) = one_of(
        d.get("console_focus"),
        &choices(&["monitor", "stream", "both"]),
    ) {
        put("console_focus", s(x));
    }
    if let Some(Value::Object(each)) = d.get("readout_each") {
        let mut out = Map::new();
        for (k, v) in first_items(each, 64) {
            if let Some(letter) = one_of(Some(v), &rules.readout_letters) {
                out.insert(k.clone(), s(letter));
            }
        }
        put("readout_each", Value::Object(out));
    }
    for key in ["desktop_widgets", "hidden_widgets"] {
        if let Some(Value::Array(widgets)) = d.get(key) {
            let mut seen: Vec<(Value, Value, Value)> = Vec::new();
            let mut into = Vec::new();
            for item in widgets {
                if let Some(spec) = clean_widget_spec(item, rules) {
                    let id = (
                        spec["kind"].clone(),
                        spec["mix"].clone(),
                        spec["channel"].clone(),
                    );
                    if !seen.contains(&id) && into.len() < rules.max_widgets {
                        seen.push(id);
                        into.push(spec);
                    }
                }
            }
            put(key, Value::Array(into));
        }
    }
    if let Some(Value::Object(names)) = d.get("app_names") {
        let out: Map<String, Value> = first_items(names, 200)
            .filter(|(_, v)| v.is_string())
            .map(|(k, v)| (k.clone(), v.clone()))
            .collect();
        put("app_names", Value::Object(out));
    }
    put("obs_connect", json!(!is_false(d.get("obs_connect"))));
    if let Some(Value::Array(seen)) = d.get("obs_sources_seen") {
        put(
            "obs_sources_seen",
            Value::Array(
                seen.iter()
                    .filter(|x| x.is_string())
                    .take(200)
                    .cloned()
                    .collect(),
            ),
        );
    }
    if let Some(Value::Array(hints)) = d.get("hints_seen") {
        put(
            "hints_seen",
            Value::Array(
                hints
                    .iter()
                    .filter(|x| x.is_string())
                    .take(50)
                    .cloned()
                    .collect(),
            ),
        );
    }
    if let Some(Value::Array(folders)) = d.get("vst3_folders") {
        let kept = folders
            .iter()
            .filter(|x| x.as_str().is_some_and(|f| !f.is_empty()))
            .take(50)
            .cloned()
            .collect();
        put("vst3_folders", Value::Array(kept));
    }
    let mut retired: Vec<Value> = Vec::new();
    if let Some(Value::Array(list)) = d.get("retired_effects") {
        retired = list
            .iter()
            .filter_map(|r| {
                let m = r.as_object()?;
                let channel = m.get("channel")?.as_str()?;
                let effect = m.get("effect")?.as_object()?;
                Some(json!([channel, effect]))
            })
            .take(200)
            .collect();
    }

    // the mixes: only ones the default set has (the Recording mix of 0.14 is gone)
    let mut mixes = Vec::new();
    if let Some(Value::Array(items)) = d.get("mixes") {
        for item in items {
            let Some(m) = item.as_object() else { continue };
            let Some(id) = text(m.get("id")) else {
                continue;
            };
            let Some((_, kind)) = rules.mixes.iter().find(|(mid, _)| mid == id) else {
                continue;
            };
            let mut patch = Map::new();
            patch.insert("id".into(), s(id));
            if *kind == rules.monitor {
                if let Some(device) = m.get("device") {
                    if device.is_null() || device.is_string() {
                        patch.insert("device".into(), device.clone());
                    }
                }
            }
            if let Some(g) = m.get("gain_db").filter(|g| is_number_or_bool(g)) {
                patch.insert(
                    "gain_db".into(),
                    json!(rules.clamp_db(as_f64(g).unwrap_or(0.0))),
                );
            }
            for flag in ["mute", "limiter"] {
                if let Some(Value::Bool(b)) = m.get(flag) {
                    patch.insert(flag.into(), json!(*b));
                }
            }
            mixes.push(Value::Object(patch));
        }
    }

    // the channels
    let mut dropped: Vec<Value> = Vec::new();
    let mut channels_out = Value::Null;
    if let Some(Value::Array(raw)) = d.get("channels") {
        let mut channels: Vec<Value> = Vec::new();
        let mut seen: Vec<String> = Vec::new();
        for item in raw {
            let Some(m) = item.as_object() else { continue };
            let Some(cid) = text(m.get("id")) else {
                continue;
            };
            let id_ok = py_fullmatch(
                cid,
                |c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == '_',
                1,
                24,
            );
            if !id_ok || seen.iter().any(|x| x == cid) {
                continue;
            }
            seen.push(cid.to_string());
            let label = match text(m.get("label")) {
                Some(l) if !py_strip(l).is_empty() => py_head(py_strip(l), 24),
                _ => cid.to_string(),
            };
            let color = match text(m.get("color")) {
                Some(c) if is_hex_color(c) => rules
                    .retired_colors
                    .get(&c.to_lowercase())
                    .cloned()
                    .unwrap_or_else(|| s(c)),
                _ => s(&rules.channel_colors[channels.len() % rules.channel_colors.len()]),
            };
            let linked = match m.get("linked") {
                Some(Value::Bool(b)) => *b,
                _ => true,
            };
            let devices: Vec<Value> = match m.get("devices") {
                Some(Value::Array(a)) => a.iter().filter(|x| x.is_string()).cloned().collect(),
                _ => vec![],
            };
            let apps: Vec<Value> = match m.get("apps") {
                Some(Value::Array(a)) => a.iter().filter(|x| x.is_string()).cloned().collect(),
                _ => vec![],
            };
            let empty = Map::new();
            let levels_in = m
                .get("levels")
                .and_then(|x| x.as_object())
                .unwrap_or(&empty);
            let mutes_in = m.get("mutes").and_then(|x| x.as_object()).unwrap_or(&empty);
            let mut levels = Map::new();
            let mut mutes = Map::new();
            for (mid, _) in &rules.mixes {
                let level = levels_in
                    .get(mid)
                    .filter(|x| is_number(x))
                    .and_then(|x| x.as_f64());
                levels.insert(
                    mid.clone(),
                    json!(level.map(|l| rules.clamp_db(l)).unwrap_or(0.0)),
                );
                mutes.insert(
                    mid.clone(),
                    json!(matches!(mutes_in.get(mid), Some(Value::Bool(true)))),
                );
            }
            let mut effects = Vec::new();
            if let Some(Value::Array(list)) = m.get("effects") {
                for e in list {
                    if let Some(name) = retired_plugin_name(e) {
                        retired.push(json!([cid, e]));
                        dropped.push(json!([label, name]));
                        continue;
                    }
                    if let Some(effect) = effect_from_dict(e) {
                        effects.push(effect);
                    }
                }
            }
            channels.push(json!({
                "id": cid,
                "label": label,
                "color": color,
                "linked": linked,
                "separate": cid != rules.desktop,
                "devices": devices,
                "apps": apps,
                "levels": levels,
                "mutes": mutes,
                "effects": canonical_order(effects, &rules.builtin_order),
            }));
        }
        if !channels.is_empty() || raw.is_empty() {
            channels_out = Value::Array(channels);
        }
    }
    json!({
        "ok": true,
        "set": set,
        "retired_effects": retired,
        "mixes": mixes,
        "channels": channels_out,
        "dropped_plugins": dropped,
    })
}

// ------------------------------------------------------------------------------------------------- writing
fn local_stamp(now: f64) -> String {
    let secs = now.floor() as libc::time_t;
    let mut tm: libc::tm = unsafe { std::mem::zeroed() };
    unsafe {
        libc::localtime_r(&secs, &mut tm);
    }
    format!(
        "{:04}{:02}{:02}-{:02}{:02}{:02}",
        tm.tm_year + 1900,
        tm.tm_mon + 1,
        tm.tm_mday,
        tm.tm_hour,
        tm.tm_min,
        tm.tm_sec
    )
}

pub fn now_seconds() -> f64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs_f64())
        .unwrap_or(0.0)
}

pub fn backup_dir(config: &Path) -> PathBuf {
    config.parent().unwrap_or(Path::new(".")).join("backups")
}

/// The saved earlier versions, newest first (the names are times, so sorting the names sorts the time).
pub fn list_backups(config: &Path) -> Vec<PathBuf> {
    let Ok(entries) = fs::read_dir(backup_dir(config)) else {
        return vec![];
    };
    let mut found: Vec<PathBuf> = entries
        .filter_map(|e| e.ok())
        .map(|e| e.path())
        .filter(|p| {
            p.file_name()
                .and_then(|n| n.to_str())
                .is_some_and(|n| n.starts_with("config-") && n.ends_with(".json"))
        })
        .collect();
    found.sort();
    found.reverse();
    found
}

/// ``shutil.copy2``: the bytes, the permissions and the times (the 15-minute rule reads the backup's time).
fn copy_keeping_times(from: &Path, to: &Path) -> io::Result<()> {
    fs::copy(from, to)?;
    let meta = fs::metadata(from)?;
    let times = fs::FileTimes::new()
        .set_accessed(meta.accessed()?)
        .set_modified(meta.modified()?);
    fs::OpenOptions::new()
        .write(true)
        .open(to)?
        .set_times(times)
}

fn modified_seconds(path: &Path) -> Option<f64> {
    let t = fs::metadata(path).ok()?.modified().ok()?;
    Some(
        t.duration_since(UNIX_EPOCH)
            .unwrap_or(Duration::ZERO)
            .as_secs_f64(),
    )
}

/// Before ``config`` is replaced by ``new_text``: keep the old file as a backup, unless nothing changed or one was made in
/// the last 15 minutes; then delete the oldest beyond ``keep``. Returns the new backup, if one was made.
pub fn make_backup(
    config: &Path,
    new_text: &str,
    now: f64,
    keep: usize,
) -> io::Result<Option<PathBuf>> {
    if !config.is_file() {
        return Ok(None);
    }
    let old = fs::read_to_string(config)?;
    let existing = list_backups(config);
    if old == new_text {
        return Ok(None);
    }
    if let Some(newest) = existing.first() {
        if old == fs::read_to_string(newest)? {
            return Ok(None);
        }
        if now - modified_seconds(newest).unwrap_or(0.0) < BACKUP_EVERY_SECONDS {
            return Ok(None);
        }
    }
    let folder = backup_dir(config);
    fs::create_dir_all(&folder)?;
    let stamp = local_stamp(now);
    let mut target = folder.join(format!("config-{stamp}.json"));
    let mut counter = 1;
    while target.exists() {
        counter += 1;
        target = folder.join(format!("config-{stamp}-{counter}.json"));
    }
    copy_keeping_times(config, &target)?;
    for stale in list_backups(config).into_iter().skip(keep) {
        let _ = fs::remove_file(stale);
    }
    Ok(Some(target))
}

/// A copy of the settings as they were before a big update first changed them, once per version, whatever the
/// 15-minute rule says.
pub fn backup_before(config: &Path, version: &str, now: f64) -> io::Result<Option<PathBuf>> {
    if !config.is_file() {
        return Ok(None);
    }
    let end = format!("-before-{version}");
    if list_backups(config).iter().any(|p| {
        p.file_stem()
            .and_then(|n| n.to_str())
            .is_some_and(|n| n.ends_with(&end))
    }) {
        return Ok(None);
    }
    let folder = backup_dir(config);
    fs::create_dir_all(&folder)?;
    let target = folder.join(format!("config-{}{}.json", local_stamp(now), end));
    copy_keeping_times(config, &target)?;
    Ok(Some(target))
}

/// Write the settings whole or not at all: ``<name>.tmp`` first, then renamed over the file. With ``backups``, the file
/// being replaced is kept first (a backup that cannot be made never stops the save: its error is returned as a warning).
pub fn save(path: &Path, text: &str, backups: bool, now: f64) -> io::Result<Option<String>> {
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)?;
    }
    let mut warning = None;
    if backups {
        if let Err(e) = make_backup(path, text, now, BACKUPS_KEPT) {
            warning = Some(e.to_string());
        }
    }
    let tmp = path.with_extension("tmp");
    fs::write(&tmp, text)?;
    fs::rename(&tmp, path)?;
    Ok(warning)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn rules() -> Rules {
        Rules::from_json(
            r##"{"version": 2, "buffer_choices": [256, 512, 1024, 2048], "close_choices": ["quit", "minimize", "tray"],
            "level_units": ["both", "db", "percent"], "text_sizes": ["normal", "large", "larger"],
            "accent_keys": ["plasma"], "readout_modes": ["all", "each", "auto"], "readout_letters": ["A", "G"],
            "looks": ["console", "clean"], "default_look": "console", "default_glass": 0.0,
            "wallpapers": ["aurora", "picture"], "default_wallpaper": "aurora", "min_db": -60.0, "max_db": 12.0,
            "channel_colors": ["#2dd4bf", "#3ddc84"], "retired_colors": {"#ff6b9a": "#a3e635"},
            "builtin_order": ["gain", "highpass", "eq", "compressor"], "desktop": "desktop", "monitor": "monitor",
            "mixes": [["monitor", "monitor"], ["stream", "stream"]], "widget_kinds": ["mic", "channel"],
            "max_widgets": 12, "max_places": 8}"##,
        )
        .unwrap()
    }

    #[test]
    fn not_sluices_or_another_version_is_refused() {
        assert_eq!(check(&json!([1]), &rules())["ok"], json!(false));
        assert_eq!(check(&json!({"version": 3}), &rules())["ok"], json!(false));
        assert_eq!(check(&json!({"version": 2.0}), &rules())["ok"], json!(true));
        // (2 == 2.0 in Python too)
    }

    #[test]
    fn channels_are_cleaned_as_before() {
        let data = json!({"version": 2, "channels": [
            {"id": "mic", "label": "  My mic  ", "color": "#FF6B9A", "levels": {"monitor": 99, "stream": true},
             "mutes": {"monitor": true}, "effects": [
                {"kind": "builtin", "type": "compressor", "id": "Bad id"},
                {"kind": "vst3", "path": "/x/Thing.vst3"},
                {"kind": "builtin", "type": "gain", "id": "abc", "params": {"db": 3, "no": true}}]},
            {"id": "mic"}, {"id": "Bad"}, 7]});
        let out = check(&data, &rules());
        let ch = &out["channels"][0];
        assert_eq!(out["channels"].as_array().unwrap().len(), 1);
        assert_eq!(ch["label"], json!("My mic"));
        assert_eq!(ch["color"], json!("#a3e635")); // (the retired colour, looked up in lower case, gets its new one)
        assert_eq!(ch["levels"], json!({"monitor": 12.0, "stream": 0.0}));
        assert_eq!(ch["effects"][0]["type"], json!("gain"));
        assert_eq!(ch["effects"][0]["params"], json!({"db": 3.0}));
        assert_eq!(ch["effects"][1]["id"], Value::Null);
        assert_eq!(out["dropped_plugins"], json!([["My mic", "Thing.vst3"]]));
    }

    #[test]
    fn the_tray_style_is_kept_when_it_is_one_of_the_three() {
        let out = check(&json!({"version": 2, "tray_style": "dark"}), &rules());
        assert_eq!(out["set"]["tray_style"], json!("dark"));
        let out = check(&json!({"version": 2, "tray_style": "pink"}), &rules());
        assert_eq!(out["set"].get("tray_style"), None);
    }

    #[test]
    fn backups_follow_the_fifteen_minute_rule() {
        let dir = std::env::temp_dir().join(format!("sluice-settings-test-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        let config = dir.join("config.json");
        save(&config, "one", true, 1000.0).unwrap();
        assert!(list_backups(&config).is_empty()); // nothing to keep yet
        save(&config, "two", true, 2000.0).unwrap();
        assert_eq!(list_backups(&config).len(), 1);
        save(&config, "three", true, now_seconds()).unwrap();
        assert_eq!(fs::read_to_string(&config).unwrap(), "three");
        assert!(!dir.join("config.tmp").exists());
        let _ = fs::remove_dir_all(&dir);
    }
}
