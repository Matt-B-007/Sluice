// SPDX-License-Identifier: GPL-3.0-or-later
//! What Sluice changed (your defaults, PipeWire's buffer, WirePlumber's memory), remembered and given back, also after a crash.
//! (A part of engine.rs, in a file of its own since 0.15.0-beta.22.)

use super::*;

// --------------------------------------------------------------------------------------- what Sluice changed, remembered
pub fn state_file() -> PathBuf {
    let base = std::env::var("XDG_STATE_HOME")
        .ok()
        .filter(|v| !v.is_empty())
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            PathBuf::from(std::env::var("HOME").unwrap_or_default()).join(".local/state")
        });
    base.join("sluice").join("pipewire-defaults.json")
}

pub(super) fn read_state() -> serde_json::Map<String, Value> {
    std::fs::read_to_string(state_file())
        .ok()
        .and_then(|t| serde_json::from_str::<Value>(&t).ok())
        .and_then(|v| v.as_object().cloned())
        .unwrap_or_default()
}

pub(super) fn write_state(data: &serde_json::Map<String, Value>) {
    let path = state_file();
    if let Some(dir) = path.parent() {
        let _ = std::fs::create_dir_all(dir);
    }
    let tmp = path.with_extension("tmp");
    if std::fs::write(&tmp, serde_json::to_string_pretty(data).unwrap_or_default()).is_ok() {
        let _ = std::fs::rename(&tmp, &path);
    }
}

/// One of your real outputs or inputs (never Sluice's), as follow_defaults chooses among them.
#[derive(Clone, Debug, PartialEq)]
pub(super) struct RealDevice {
    pub name: String,
    pub output: bool,
    pub priority: i64,
}

pub(super) fn real_devices(snap: &Value) -> Vec<RealDevice> {
    snap["nodes"]
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(|n| {
            let name = n.get("node.name").and_then(Value::as_str)?;
            let output = match n.get("media.class").and_then(Value::as_str)? {
                SINK_CLASS => true,
                "Audio/Source" | SOURCE_CLASS => false,
                _ => return None,
            };
            let priority = n
                .get("priority.session")
                .or_else(|| n.get("priority.driver"))
                .and_then(Value::as_str)
                .and_then(|v| v.parse().ok())
                .unwrap_or(0);
            (!ours(name)).then(|| RealDevice {
                name: name.to_string(),
                output,
                priority,
            })
        })
        .collect()
}

/// Which device is your default now: `chosen` (in the desktop's settings, "" for none) while it is there; else the one in
/// use, while it is there, unless one just plugged in (`new`) is preferred by the system and you chose none; else the best.
pub(super) fn next_default(
    devices: &[RealDevice],
    output: bool,
    chosen: &str,
    now: Option<&str>,
    new: &BTreeSet<String>,
) -> Option<String> {
    let of_kind: Vec<&RealDevice> = devices.iter().filter(|d| d.output == output).collect();
    let there = |name: &str| of_kind.iter().find(|d| d.name == name).copied();
    if let Some(d) = there(chosen) {
        return Some(d.name.clone());
    }
    let best = |list: Vec<&RealDevice>| {
        list.into_iter()
            .max_by(|a, b| (a.priority, &b.name).cmp(&(b.priority, &a.name)))
            .cloned()
    };
    if let Some(current) = now.and_then(there) {
        let plugged = best(
            of_kind
                .iter()
                .filter(|d| new.contains(&d.name))
                .copied()
                .collect(),
        );
        return Some(match plugged {
            Some(p) if chosen.is_empty() && p.priority > current.priority => p.name,
            _ => current.name.clone(),
        });
    }
    best(of_kind).map(|d| d.name)
}

pub(super) fn json_name(value: &str) -> String {
    serde_json::from_str::<Value>(value)
        .ok()
        .and_then(|v| v.get("name").and_then(Value::as_str).map(str::to_string))
        .unwrap_or_else(|| value.to_string())
}

/// `wpctl settings <key>`: WirePlumber 0.5's setting, or None (WirePlumber 0.4 has none of these).
pub(super) fn wpctl_setting(key: &str) -> Option<String> {
    let out = std::process::Command::new("wpctl")
        .args(["settings", key])
        .output()
        .ok()?;
    if !out.status.success() {
        return None;
    }
    let text = String::from_utf8_lossy(&out.stdout);
    let value = text
        .split("Value:")
        .nth(1)?
        .split_whitespace()
        .next()?
        .to_lowercase();
    Some(if value == "true" || value == "false" {
        value
    } else {
        "true".into()
    })
}

pub(super) fn wpctl_set(key: &str, value: &str) {
    let _ = std::process::Command::new("wpctl")
        .args(["settings", key, value])
        .output();
}

pub(super) fn give_back(control: &ControlCore, took_defaults: bool, changed_buffer: bool) {
    let mut state = read_state();
    for (kind, key) in [("sink", SINK_KEY), ("source", SOURCE_KEY)] {
        let current = control
            .metadata("default")
            .into_iter()
            .find(|(s, k, _, _)| *s == 0 && k == key)
            .map(|(_, _, _, v)| json_name(&v))
            .unwrap_or_default();
        if !took_defaults && !ours(&current) {
            continue;
        }
        let configured = state
            .get(&format!("configured_{kind}"))
            .and_then(Value::as_str)
            .unwrap_or("")
            .to_string();
        let _ = if configured.is_empty() {
            control.set_metadata("default", 0, key, None, None)
        } else {
            control.set_metadata(
                "default",
                0,
                key,
                Some(JSON_TYPE.into()),
                Some(json!({"name": configured}).to_string()),
            )
        };
    }
    if changed_buffer || state.contains_key("force_quantum") {
        let previous = state
            .get("force_quantum")
            .and_then(Value::as_str)
            .unwrap_or("0")
            .to_string();
        let _ = control.set_metadata("settings", 0, "clock.force-quantum", None, Some(previous));
        state.remove("force_quantum");
    }
    if let Some(previous) = state
        .get("restore_target")
        .and_then(Value::as_str)
        .map(str::to_string)
    {
        wpctl_set("node.stream.restore-target", &previous);
        state.remove("restore_target");
    }
    write_state(&state);
}

/// PipeWire's own delay again (0.15.0-beta.29): Settings › Delay set back to Automatic while Sluice runs.
pub(super) fn give_back_buffer(control: &ControlCore) {
    let mut state = read_state();
    let previous = state
        .get("force_quantum")
        .and_then(Value::as_str)
        .unwrap_or("0")
        .to_string();
    let _ = control.set_metadata("settings", 0, "clock.force-quantum", None, Some(previous));
    state.remove("force_quantum");
    write_state(&state);
}

/// Remembers PipeWire's delay before Sluice first sets one (at start, or when Settings › Delay is chosen later).
pub(super) fn remember_buffer(control: &ControlCore) {
    let mut state = read_state();
    if state.contains_key("force_quantum") {
        return;
    }
    let current = control
        .metadata("settings")
        .into_iter()
        .find(|(s, k, _, _)| *s == 0 && k == "clock.force-quantum")
        .map(|(_, _, _, v)| v)
        .unwrap_or_else(|| "0".into());
    state.insert("force_quantum".into(), Value::from(current));
    write_state(&state);
}

/// Sluice's devices still in PipeWire (name, description), from any program: the Python window's linger after it.
#[cfg(sluice_cli)] // (only the command-line program uses it: rust/sluice_cli compiles this file too, with this set)
pub fn leftover_devices(control: &ControlCore) -> Vec<(u32, String)> {
    let _ = control.sync();
    let snap = control.snapshot();
    snap["nodes"]
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(|n| {
            let name = n.get("node.name").and_then(Value::as_str)?;
            let class = n.get("media.class").and_then(Value::as_str).unwrap_or("");
            (ours(name) && class.starts_with("Audio/"))
                .then(|| (n["id"].as_u64().unwrap_or(0) as u32, name.to_string()))
        })
        .collect()
}

/// `sluice --cleanup`: Sluice's devices left behind (by a crash, or by an older Sluice) are taken out, and the default
/// devices, the buffer and WirePlumber's memory go back as Sluice found them. Only when Sluice is not running.
#[cfg(sluice_cli)] // (only the command-line program uses it: rust/sluice_cli compiles this file too, with this set)
pub fn clean_up() -> Result<String, String> {
    let control = ControlCore::new("Sluice clean-up")?;
    let _ = control.sync();
    restore_after_crash(&control);
    let left = leftover_devices(&control);
    let mut removed = 0;
    // devices an older Sluice made with pactl load-module (a null sink, a remapped source) are taken out by unloading their
    // module: destroying such a node from outside makes pipewire-pulse fail
    let modules = std::process::Command::new("pactl")
        .args(["list", "short", "modules"])
        .stderr(std::process::Stdio::null())
        .output()
        .map(|o| String::from_utf8_lossy(&o.stdout).to_string())
        .unwrap_or_default();
    let mut unloaded: Vec<String> = vec![];
    for line in modules.lines() {
        let mut fields = line.split('\t');
        let (Some(id), Some(_kind), Some(args)) = (fields.next(), fields.next(), fields.next())
        else {
            continue;
        };
        let names: Vec<&str> = args
            .split_whitespace()
            .filter_map(|a| {
                a.strip_prefix("sink_name=")
                    .or_else(|| a.strip_prefix("source_name="))
            })
            .collect();
        if names.iter().any(|n| ours(n)) {
            let done = std::process::Command::new("pactl")
                .args(["unload-module", id])
                .stdout(std::process::Stdio::null())
                .stderr(std::process::Stdio::null())
                .status()
                .is_ok_and(|s| s.success());
            if done {
                unloaded.extend(names.iter().map(|n| n.to_string()));
            }
        }
    }
    for (id, name) in &left {
        if unloaded.contains(name) {
            removed += 1;
            continue;
        }
        let done = std::process::Command::new("pw-cli")
            .args(["destroy", &id.to_string()])
            .stdout(std::process::Stdio::null())
            .stderr(std::process::Stdio::null())
            .status()
            .is_ok_and(|s| s.success());
        if done {
            removed += 1;
        } else {
            crate::note!(
                "sluice: could not remove the leftover device {name} (pw-cli destroy {id})"
            );
        }
    }
    control.close();
    Ok(match (left.len(), removed) {
        (0, _) => "No leftover Sluice devices; the default devices and the buffer are as Sluice found them.".into(),
        (n, r) if r == n => format!("Removed {n} leftover Sluice device(s), and gave back the default devices and the buffer."),
        (n, r) => format!("Removed {r} of {n} leftover Sluice devices (the log says which could not be removed)."),
    })
}

/// After a crash: the default devices and the buffer go back as Sluice found them before it starts again.
pub(super) fn restore_after_crash(control: &ControlCore) {
    let state = read_state();
    let defaults_ours = [SINK_KEY, SOURCE_KEY].iter().any(|key| {
        control
            .metadata("default")
            .into_iter()
            .any(|(s, k, _, v)| s == 0 && k == *key && ours(&json_name(&v)))
    });
    if defaults_ours || state.contains_key("force_quantum") || state.contains_key("restore_target")
    {
        give_back(control, defaults_ours, false);
    }
}
