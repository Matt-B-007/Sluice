// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0-beta.15: Sluice's settings file, read, checked and written by the service.
//!
//! ``check`` puts right what is wrong in the settings as read (0.15.0-beta.29: see it below).
//! ``save`` writes the file whole or not at all (a new file, then a rename) and keeps the last few versions as backups.

use serde_json::{json, Map, Value};
use std::fs;
use std::io;
use std::path::{Path, PathBuf};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

pub const BACKUPS_KEPT: usize = 5;
pub const BACKUP_EVERY_SECONDS: f64 = 15.0 * 60.0;

/// What each setting may be, checked whenever the settings are read: at start and on Import (0.15.0-beta.29). The window
/// took the file as it was, so a value edited by hand or damaged reached it as it was; now such a value goes back to its
/// default. Only what is wrong is changed, and keys Sluice does not know are kept, so nothing of yours is lost. (This
/// replaces the checker carried over from the Python window, which nothing called and which knew settings that have gone.)
/// Returns what was changed, in words, for the log.
pub fn check(data: &mut Value) -> Vec<String> {
    let mut fixed = Vec::new();
    let Some(d) = data.as_object_mut() else {
        return vec!["the settings are not a set of named values".into()];
    };
    for key in [
        "auto_update",
        "check_daily",
        "reduce_effects",
        "obs_desktop_auto",
        "voice_mic_auto",
        "duck_music",
        "mic_muted",
        "devices_follow_broadcast",
        "warn_talking_muted",
    ] {
        if d.get(key).is_some_and(|v| !v.is_boolean()) {
            d.remove(key);
            fixed.push(format!("{key} was not on or off"));
        }
    }
    // (0.16.0-beta.1) the three looks went: one dark look, so their choices are taken out of older settings
    for key in ["look", "glass", "accent", "wallpaper", "wallpaper_picture"] {
        if d.remove(key).is_some() {
            fixed.push(format!(
                "{key} is no longer a setting (one look since 0.16.0)"
            ));
        }
    }
    let choices: [(&str, &[&str]); 4] = [
        ("close_action", &["tray", "quit", "minimize"]),
        ("update_channel", &["stable", "beta"]),
        ("text_size", &["normal", "large", "larger"]),
        ("live_bar", &["never", "live", "always"]),
    ];
    for (key, allowed) in choices {
        if d.get(key)
            .is_some_and(|v| !v.as_str().is_some_and(|x| allowed.contains(&x)))
        {
            d.remove(key);
            fixed.push(format!("{key} was not one of its choices"));
        }
    }
    // (where the live bar stands, as parts of the screen: 0.16.0-beta.18)
    if d.get("live_bar_at").is_some_and(|v| {
        !v.as_array().is_some_and(|a| {
            a.len() == 2
                && a.iter()
                    .all(|x| x.as_f64().is_some_and(|f| (0.0..=1.0).contains(&f)))
        })
    }) {
        d.remove("live_bar_at");
        fixed.push("live_bar_at was not a place on the screen".into());
    }
    if d.get("buffer_frames").is_some_and(|v| {
        !v.as_u64()
            .is_some_and(|f| [0, 256, 512, 1024, 2048].contains(&f))
    }) {
        d.insert("buffer_frames".into(), json!(0));
        fixed.push("buffer_frames was not one of the delays (now automatic)".into());
    }
    for (key, longest) in [("skipped_version", 40), ("notified_version", 40)] {
        if d.get(key)
            .is_some_and(|v| !v.as_str().is_some_and(|x| x.len() <= longest))
        {
            d.remove(key);
            fixed.push(format!("{key} was not a short text"));
        }
    }
    for (key, most) in [("hints_seen", 500), ("mic_auto_skip", 50)] {
        let wrong = match d.get_mut(key) {
            None => false,
            Some(Value::Array(list)) => {
                let before = list.len();
                list.retain(|x| x.as_str().is_some_and(|t| !t.is_empty() && t.len() <= 200));
                list.truncate(most);
                list.len() != before
            }
            Some(_) => {
                d.remove(key);
                true
            }
        };
        if wrong {
            fixed.push(format!("{key} had entries that were not names"));
        }
    }
    match d.get_mut("channels") {
        None => {}
        Some(Value::Array(list)) => {
            let before = list.len();
            let mut seen = std::collections::BTreeSet::new();
            list.retain(|c| {
                c.get("id").and_then(Value::as_str).is_some_and(|id| {
                    !id.is_empty()
                        && id.len() <= 64
                        && id
                            .chars()
                            .all(|ch| ch.is_ascii_alphanumeric() || ch == '_' || ch == '-')
                        && seen.insert(id.to_string())
                })
            });
            if list.len() != before {
                fixed.push(
                    "a channel with no usable id, or a second with the same id, was left out"
                        .into(),
                );
            }
            for c in list.iter_mut() {
                fixed.extend(check_channel(c));
            }
        }
        Some(_) => {
            d.remove("channels");
            fixed.push("channels was not a list (the default channels are used)".into());
        }
    }
    match d.get_mut("mixes") {
        None => {}
        Some(Value::Array(list)) => {
            let before = list.len();
            list.retain(|m| {
                m.get("id")
                    .and_then(Value::as_str)
                    .is_some_and(|id| !id.is_empty())
            });
            if list.len() != before {
                fixed.push("a mix with no id was left out".into());
            }
            for m in list.iter_mut().filter_map(Value::as_object_mut) {
                let id = m
                    .get("id")
                    .and_then(Value::as_str)
                    .unwrap_or("")
                    .to_string();
                fixed.extend(level(m, "gain_db", &format!("mix {id}")));
                if m.get("mute").is_some_and(|v| !v.is_boolean()) {
                    m.remove("mute");
                    fixed.push(format!("mix {id}: mute was not on or off"));
                }
            }
        }
        Some(_) => {
            d.remove("mixes");
            fixed.push("mixes was not a list".into());
        }
    }
    fixed
}

/// A level in dB at `key`: a number from -60 to +12, or it goes (its default is 0 dB).
fn level(m: &mut Map<String, Value>, key: &str, whose: &str) -> Vec<String> {
    match m.get(key).map(Value::as_f64) {
        Some(Some(db)) if db.is_finite() && (-60.0..=12.0).contains(&db) => vec![],
        Some(Some(db)) if db.is_finite() => {
            m.insert(key.into(), json!(db.clamp(-60.0, 12.0)));
            vec![format!("{whose}: {key} was outside -60 to +12 dB")]
        }
        Some(_) => {
            m.remove(key);
            vec![format!("{whose}: {key} was not a number")]
        }
        None => vec![],
    }
}

/// One channel: its name, colour, levels, mutes, inputs, apps and effects as the window reads them.
fn check_channel(c: &mut Value) -> Vec<String> {
    let id = c["id"].as_str().unwrap_or("").to_string();
    let Some(o) = c.as_object_mut() else {
        return vec![];
    };
    let mut fixed = Vec::new();
    let mut say = |what: &str| fixed.push(format!("channel {id}: {what}"));
    if !o
        .get("label")
        .and_then(Value::as_str)
        .is_some_and(|l| !l.trim().is_empty() && l.chars().count() <= 80)
    {
        o.insert("label".into(), json!(id));
        say("its name was missing or too long (its id is used)");
    }
    if o.get("color")
        .is_some_and(|v| !v.as_str().is_some_and(is_hex_color))
    {
        o.remove("color");
        say("its colour was not a colour");
    }
    match o.get_mut("levels") {
        None => {}
        Some(Value::Object(levels)) => {
            let keys: Vec<String> = levels.keys().cloned().collect();
            let mut out = Vec::new();
            for k in keys {
                out.extend(level(levels, &k, &format!("channel {id}")));
            }
            fixed.extend(out);
        }
        Some(_) => {
            o.remove("levels");
            fixed.push(format!("channel {id}: its levels were not levels"));
        }
    }
    let mut say = |what: &str| fixed.push(format!("channel {id}: {what}"));
    match o.get_mut("mutes") {
        None => {}
        Some(Value::Object(mutes)) => {
            if mutes.values().any(|v| !v.is_boolean()) {
                mutes.retain(|_, v| v.is_boolean());
                say("a mute was not on or off");
            }
        }
        Some(_) => {
            o.remove("mutes");
            say("its mutes were not on or off");
        }
    }
    for key in ["devices", "apps", "effects"] {
        let keep: fn(&Value) -> bool = if key == "effects" {
            Value::is_object
        } else {
            Value::is_string
        };
        match o.get_mut(key) {
            None => {}
            Some(Value::Array(list)) => {
                let before = list.len();
                list.retain(keep);
                if list.len() != before {
                    say(&format!("{key} had entries it could not use"));
                }
            }
            Some(_) => {
                o.remove(key);
                say(&format!("{key} was not a list"));
            }
        }
    }
    for key in ["linked", "separate_output", "duck"] {
        if o.get(key).is_some_and(|v| !v.is_boolean()) {
            o.remove(key);
            say(&format!("{key} was not on or off"));
        }
    }
    fixed
}

fn is_hex_color(c: &str) -> bool {
    c.len() == 7 && c.starts_with('#') && c[1..].chars().all(|ch| ch.is_ascii_hexdigit())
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

/// A copy of the settings before a reset or an import (0.15.0-beta.29: one kind of backup; these were files of their own
/// beside the settings, config.before-reset.json and config.before-import.json, that Go back to earlier settings did not
/// list). Kept with the other backups as config-<time>-before-<what>.json, so it is listed and can be chosen there.
pub fn backup_as(config: &Path, what: &str, now: f64) -> io::Result<Option<PathBuf>> {
    if !config.is_file() {
        return Ok(None);
    }
    let folder = backup_dir(config);
    fs::create_dir_all(&folder)?;
    let target = folder.join(format!("config-{}-before-{what}.json", local_stamp(now)));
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

    #[test]
    fn wrong_values_go_back_to_their_defaults_and_the_rest_is_kept() {
        let mut data = json!({"version": 2, "look": "neon", "buffer_frames": 300, "glass": 4, "duck_music": "yes",
            "something_new": [1, 2], "hints_seen": ["firstrun", 7, ""],
            "channels": [
                {"id": "mic", "label": "  ", "color": "pink", "levels": {"monitor": 99, "stream": "loud"},
                 "mutes": {"monitor": true, "stream": 1}, "apps": ["discord", 3], "effects": [{"type": "gain"}, 5]},
                {"id": "mic"}, {"id": "bad id!"}, 7],
            "mixes": [{"id": "stream", "gain_db": -100, "mute": "no"}, {"label": "x"}]});
        let fixed = check(&mut data);
        assert!(!fixed.is_empty());
        assert_eq!(data["look"], Value::Null);
        assert_eq!(data["buffer_frames"], json!(0));
        // (0.16.0-beta.1: the look settings are taken out whatever they hold; glass was clamped to 1 before)
        assert_eq!(data["glass"], Value::Null);
        assert_eq!(data["duck_music"], Value::Null);
        assert_eq!(data["something_new"], json!([1, 2])); // (kept: Sluice does not know it, so it is not touched)
        assert_eq!(data["hints_seen"], json!(["firstrun"]));
        let channels = data["channels"].as_array().unwrap();
        assert_eq!(channels.len(), 1);
        let mic = &channels[0];
        assert_eq!(mic["label"], json!("mic"));
        assert_eq!(mic["color"], Value::Null);
        assert_eq!(mic["levels"], json!({"monitor": 12.0}));
        assert_eq!(mic["mutes"], json!({"monitor": true}));
        assert_eq!(mic["apps"], json!(["discord"]));
        assert_eq!(mic["effects"], json!([{"type": "gain"}]));
        assert_eq!(data["mixes"], json!([{"id": "stream", "gain_db": -60.0}]));
    }

    #[test]
    fn the_live_bar_has_a_choice_and_a_place_on_the_screen() {
        let mut data = json!({"version": 2, "live_bar": "sometimes", "live_bar_at": [0.5, 7], "channels": [], "mixes": []});
        assert_eq!(check(&mut data).len(), 2);
        assert_eq!(data["live_bar"], Value::Null);
        assert_eq!(data["live_bar_at"], Value::Null);
        let mut data = json!({"version": 2, "live_bar": "live", "live_bar_at": [0.5, 0.0], "channels": [], "mixes": []});
        check(&mut data);
        assert_eq!(data["live_bar"], json!("live"));
        assert_eq!(data["live_bar_at"], json!([0.5, 0.0]));
    }

    #[test]
    fn good_settings_are_not_changed() {
        // (0.16.0-beta.1: without the look settings, which an older file's check now takes out)
        let mut data = json!({"version": 2, "buffer_frames": 512, "warn_talking_muted": true,
            "channels": [{"id": "game", "label": "Game", "color": "#3ddc84", "levels": {"monitor": -6, "stream": 0},
              "mutes": {"stream": false}, "apps": ["steam:730"], "devices": [], "effects": [], "linked": true}],
            "mixes": [{"id": "monitor", "gain_db": 0}]});
        let before = data.clone();
        assert!(check(&mut data).is_empty());
        assert_eq!(data, before);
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
