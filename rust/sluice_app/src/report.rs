// SPDX-License-Identifier: GPL-3.0-or-later
//! The bug report (report.py in the Python window): what a beta tester sends when something goes wrong. It is shown in
//! full before it is saved, and cleaned first: your user name, computer name, home folder, serial numbers, addresses and
//! anything that looks like a password or token are replaced (the service's own rules, sluice_dsp::service::redact).
//! OBS's password is never in it: Sluice never keeps it.

use std::process::Command;

use serde_json::Value;

use crate::engine::Live;

fn run(cmd: &str, args: &[&str]) -> String {
    let child = Command::new(cmd)
        .args(args)
        .stdin(std::process::Stdio::null())
        .output();
    match child {
        Ok(out) => {
            let mut text = String::from_utf8_lossy(&out.stdout).into_owned();
            text.push_str(&String::from_utf8_lossy(&out.stderr));
            text.trim_end().to_string()
        }
        Err(_) => format!("({cmd} is not installed)"),
    }
}

fn section(title: &str, body: &str) -> String {
    format!("== {title}\n{}\n\n", body.trim_end())
}

fn os_name() -> String {
    std::fs::read_to_string("/etc/os-release")
        .unwrap_or_default()
        .lines()
        .find_map(|l| {
            l.strip_prefix("PRETTY_NAME=")
                .map(|v| v.trim_matches('"').to_string())
        })
        .unwrap_or_else(|| "unknown".into())
}

fn tail(path: &std::path::Path, lines: usize) -> String {
    let text = std::fs::read_to_string(path).unwrap_or_default();
    let all: Vec<&str> = text.lines().collect();
    all[all.len().saturating_sub(lines)..].join("\n")
}

/// The whole report, cleaned.
pub fn build(settings: &Value, live: &Live, qt_version: &str, obs: Option<&Value>) -> String {
    let mut out = String::new();
    out.push_str(&format!(
        "Sluice bug report, {} UTC\n\n",
        crate::log::stamp()
    ));
    out.push_str(&section(
        "Sluice",
        &format!(
            "version {} (the Rust window, sluice-window {})",
            env!("SLUICE_VERSION"),
            env!("CARGO_PKG_VERSION")
        ),
    ));
    let env = |k: &str| std::env::var(k).unwrap_or_else(|_| "(not set)".into());
    out.push_str(&section(
        "System",
        &format!(
            "{}\nkernel {}\ndesktop {} ({})\nQt {}",
            os_name(),
            std::fs::read_to_string("/proc/sys/kernel/osrelease")
                .unwrap_or_default()
                .trim(),
            env("XDG_CURRENT_DESKTOP"),
            env("XDG_SESSION_TYPE"),
            qt_version
        ),
    ));
    let pw = run("pw-cli", &["info", "0"]);
    // (0.15.0-beta.22: "PipeWire 1.6.12", not pw-cli's raw lines)
    let pw_version = pipewire_version(&pw);
    // (0.15.0-beta.21: WirePlumber's version, not only its name; of pactl's lines only those that matter)
    let wp = run("wireplumber", &["--version"]);
    let wp_line = wp
        .lines()
        .find(|l| l.contains("Linked with"))
        .or_else(|| wp.lines().find(|l| l.contains("libwireplumber")))
        .or_else(|| wp.lines().next())
        .unwrap_or("")
        .trim()
        .to_string();
    let pactl = run("pactl", &["info"]);
    let pactl_kept: Vec<&str> = pactl
        .lines()
        .filter(|l| {
            [
                "Server Name",
                "Default Sink",
                "Default Source",
                "Default Sample Specification",
            ]
            .iter()
            .any(|k| l.starts_with(k))
        })
        .collect();
    out.push_str(&section(
        "Audio",
        &format!(
            "{pw_version}\nWirePlumber: {wp_line}\n{}",
            pactl_kept.join("\n")
        ),
    ));
    out.push_str(&section(
        "Sluice's audio",
        &format!(
            "running: {} ({})\n{} Hz, {} frames per block\ndropouts: {} ({} Sluice's own)\nload: {:.0}% of each block\nproblems: {}",
            live.running,
            live.status,
            live.sample_rate,
            live.blocksize,
            live.xruns,
            live.xruns_ours,
            live.load * 100.0,
            if live.errors.is_empty() { "none".to_string() } else { live.errors.join(" | ") }
        ),
    ));
    let mut channels = String::new();
    for c in settings
        .get("channels")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
    {
        let effects: Vec<String> = c["effects"]
            .as_array()
            .into_iter()
            .flatten()
            .map(|e| {
                format!(
                    "{}{}",
                    e["type"].as_str().unwrap_or("?"),
                    if e["bypass"].as_bool().unwrap_or(false) {
                        " (off)"
                    } else {
                        ""
                    }
                )
            })
            .collect();
        channels.push_str(&format!(
            "{}: {}; {} device(s), {} app(s), own device {}, effects: {}\n",
            c["id"].as_str().unwrap_or("?"),
            levels_and_mutes(c),
            c["devices"].as_array().map(|a| a.len()).unwrap_or(0),
            c["apps"].as_array().map(|a| a.len()).unwrap_or(0),
            c["separate_output"].as_bool().unwrap_or(false),
            if effects.is_empty() {
                "none".into()
            } else {
                effects.join(", ")
            }
        ));
    }
    out.push_str(&section(
        "Settings",
        &format!(
            "look {}, glass {}, buffer {} frames, update channel {}\n{}",
            settings["look"].as_str().unwrap_or("?"),
            settings["glass"],
            settings["buffer_frames"],
            settings["update_channel"].as_str().unwrap_or("?"),
            channels
        ),
    ));
    let mixes: Vec<String> = settings
        .get("mixes")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .map(|m| {
            let id = m["id"].as_str().unwrap_or("?");
            format!(
                "{} to {}{}",
                id,
                mix_destination(id, m["device"].as_str(), settings),
                if m["muted"].as_bool().unwrap_or(false) {
                    " (muted)"
                } else {
                    ""
                }
            )
        })
        .collect();
    if !mixes.is_empty() {
        out.push_str(&section("Mixes", &mixes.join("\n")));
    }
    // every app's stream, where Sluice asked PipeWire to send it and where it really goes (0.15.0-beta.21: a stream that
    // went nowhere, as Chrome's did, was not in the report at all)
    out.push_str(&section("Apps playing", &streams(&run("pw-dump", &[]))));
    if let Some(o) = obs {
        out.push_str(&section("OBS", &obs_text(o)));
    }
    out.push_str(&section(
        "Sluice's devices and links (each link once: what plays into what)",
        &sluice_links(&run("pw-link", &["-l"])),
    ));
    out.push_str(&section(
        "Log (the last 200 lines)",
        &tail(&crate::log::log_path(), 200),
    ));
    let home = std::env::var("HOME").unwrap_or_default();
    let user = std::env::var("USER").unwrap_or_default();
    let host = std::fs::read_to_string("/proc/sys/kernel/hostname")
        .unwrap_or_default()
        .trim()
        .to_string();
    sluice_dsp::service::redact::anonymize(&out, &home, &user, &host)
}

/// A channel's levels and mutes: "Listen 80%, Broadcast 100% (muted)".
fn levels_and_mutes(c: &Value) -> String {
    let mut parts = vec![];
    for (id, name) in [("monitor", "Listen"), ("stream", "Broadcast")] {
        let db = c["levels"][id].as_f64().unwrap_or(0.0);
        let pct = if db <= -60.0 {
            0.0
        } else {
            100.0 * 10f64.powf(db / 60.0)
        };
        let muted = c["mutes"][id].as_bool().unwrap_or(false);
        parts.push(format!(
            "{name} {pct:.0}% ({db:+.1} dB){}",
            if muted { " muted" } else { "" }
        ));
    }
    parts.join(", ")
}

/// The app streams in `pw-dump`'s output: each one's name, number and state, the target Sluice set for it in PipeWire's
/// `default` metadata, and the nodes it is linked to.
fn streams(dump: &str) -> String {
    let Ok(Value::Array(objects)) = serde_json::from_str::<Value>(dump) else {
        return "(pw-dump gave nothing)".into();
    };
    let name_of = |id: u64| -> String {
        objects
            .iter()
            .find(|o| o["id"].as_u64() == Some(id))
            .and_then(|o| o["info"]["props"]["node.name"].as_str())
            .unwrap_or("?")
            .to_string()
    };
    let mut targets = std::collections::HashMap::new();
    for o in &objects {
        if o["type"].as_str() == Some("PipeWire:Interface:Metadata")
            && o["props"]["metadata.name"].as_str() == Some("default")
        {
            for m in o["metadata"].as_array().into_iter().flatten() {
                if m["key"].as_str() == Some("target.object") {
                    let value = match &m["value"] {
                        Value::String(t) => t.clone(),
                        other => other.to_string(),
                    };
                    targets.insert(m["subject"].as_u64().unwrap_or(0), value);
                }
            }
        }
    }
    let mut out = vec![];
    for o in &objects {
        let props = &o["info"]["props"];
        if props["media.class"].as_str() != Some("Stream/Output/Audio") {
            continue;
        }
        let id = o["id"].as_u64().unwrap_or(0);
        let links: Vec<String> = objects
            .iter()
            .filter(|l| {
                l["type"].as_str() == Some("PipeWire:Interface:Link")
                    && l["info"]["output-node-id"].as_u64() == Some(id)
            })
            .map(|l| name_of(l["info"]["input-node-id"].as_u64().unwrap_or(0)))
            .collect::<std::collections::BTreeSet<_>>()
            .into_iter()
            .collect();
        out.push(format!(
            "{} (stream {id}, {}): Sluice asked for {}; plays into {}",
            props["application.name"]
                .as_str()
                .or(props["node.name"].as_str())
                .unwrap_or("?"),
            o["info"]["state"].as_str().unwrap_or("?"),
            targets.get(&id).map(String::as_str).unwrap_or("nothing"),
            if links.is_empty() {
                "NOTHING (silent)".to_string()
            } else {
                links.join(", ")
            }
        ));
    }
    if out.is_empty() {
        "(no app is playing)".into()
    } else {
        out.join("\n")
    }
}

/// OBS as Sluice sees it (never the password: Sluice does not keep it).
/// "PipeWire 1.6.12" from pw-cli's info about the server (its "version:" line), or what it said.
fn pipewire_version(info: &str) -> String {
    let version = info.lines().find_map(|l| {
        let l = l.trim().trim_start_matches('*').trim();
        l.strip_prefix("version:")
            .map(|v| v.trim().trim_matches('"').to_string())
    });
    match version {
        Some(v) if !v.is_empty() => format!("PipeWire {v}"),
        _ if info.trim().is_empty() => "PipeWire: pw-cli did not answer".into(),
        _ => "PipeWire: version not found".into(),
    }
}

/// Where a mix really plays. Broadcast always goes to Sluice: Broadcast (OBS records it); a person hears it only with
/// "Hear my stream", through the Listen mix's output. (0.15.0-beta.22: the report said "the default output")
fn mix_destination(id: &str, device: Option<&str>, settings: &Value) -> String {
    if id == "stream" {
        let heard = settings["hear_broadcast"].as_bool().unwrap_or(false);
        return format!(
            "Sluice: Broadcast (sluice_stream_mic){}",
            if heard {
                ", and you hear it (Hear my stream)"
            } else {
                ""
            }
        );
    }
    device
        .filter(|d| !d.is_empty())
        .unwrap_or("the default output")
        .to_string()
}

fn obs_text(o: &Value) -> String {
    let sources: Vec<String> = o["sources"]
        .as_array()
        .into_iter()
        .flatten()
        .map(|s| {
            format!(
                "{} ({}{}){}",
                s["name"].as_str().unwrap_or("?"),
                s["kind"].as_str().unwrap_or("?"),
                s["device"]
                    .as_str()
                    .filter(|d| !d.is_empty())
                    .map(|d| format!(", {d}"))
                    .unwrap_or_default(),
                if s["muted"].as_bool().unwrap_or(false) {
                    " muted"
                } else {
                    ""
                }
            )
        })
        .collect();
    // (0.15.0-beta.22: why it is not connected, too; a report said only "failed")
    let status = o["status"].as_str().unwrap_or("?");
    let why = o["detail"]
        .as_str()
        .filter(|d| !d.is_empty() && status != "connected");
    format!(
        "{}{} {}{}{}\nsources: {}",
        status,
        why.map(|d| format!(": {d}")).unwrap_or_default(),
        o["version"].as_str().unwrap_or(""),
        if o["streaming"].as_bool().unwrap_or(false) {
            ", streaming"
        } else {
            ""
        },
        if o["recording"].as_bool().unwrap_or(false) {
            ", recording"
        } else {
            ""
        },
        if sources.is_empty() {
            "none".into()
        } else {
            sources.join("; ")
        }
    )
}

/// Only the links to and from Sluice (the rest of the audio graph is the person's own business), each once: under the
/// port that plays (0.15.0-beta.21: each link was listed twice, from both ends).
fn sluice_links(text: &str) -> String {
    // (a port of something else that plays into Sluice keeps its name above the link, 0.15.0-beta.19; only the "|->" lines,
    // so each link is there once and a port with nothing playing from it is left out)
    let mut out = Vec::new();
    let mut header: Option<&str> = None;
    let mut header_shown = false;
    for line in text.lines() {
        if !line.starts_with(' ') {
            header = Some(line);
            header_shown = false;
        } else if line.trim_start().starts_with("|->") {
            let h = header.unwrap_or("");
            if h.contains("sluice") || line.contains("sluice") {
                if !header_shown {
                    out.push(h.to_string());
                    header_shown = true;
                }
                out.push(line.to_string());
            }
        }
    }
    out.join("\n")
}

/// Saves the report in your home folder; returns where.
pub fn save(text: &str) -> Result<std::path::PathBuf, String> {
    let home = std::path::PathBuf::from(std::env::var("HOME").unwrap_or_default());
    let name = format!(
        "sluice-report-{}.txt",
        crate::log::stamp().replace([' ', ':'], "-")
    );
    let path = home.join(name);
    std::fs::write(&path, text).map_err(|e| e.to_string())?;
    Ok(path)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pipewire_is_named_with_its_version() {
        let info = "\tid: 0\n\tpermissions: rwxm\n\ttype: PipeWire:Interface:Core/4\n\tcookie: 1\n\tuser-name: \"m\"\n\thost-name: \"pc\"\n\tversion: \"1.6.12\"\n\tname: \"pipewire-0\"\n*\tproperties:\n*\t\tcore.name = \"pipewire-0\"\n";
        assert_eq!(pipewire_version(info), "PipeWire 1.6.12");
        assert_eq!(pipewire_version(""), "PipeWire: pw-cli did not answer");
    }

    #[test]
    fn broadcast_goes_to_its_own_device() {
        let off = serde_json::json!({});
        assert_eq!(
            mix_destination("stream", None, &off),
            "Sluice: Broadcast (sluice_stream_mic)"
        );
        let on = serde_json::json!({"hear_broadcast": true});
        assert!(mix_destination("stream", Some(""), &on).contains("you hear it"));
        assert_eq!(
            mix_destination("monitor", Some("stereo_elgato"), &off),
            "stereo_elgato"
        );
        assert_eq!(mix_destination("monitor", None, &off), "the default output");
    }

    #[test]
    fn obs_says_why_it_is_not_connected() {
        let o = serde_json::json!({"status": "not-running", "detail": "OBS is not open (Sluice connects when it opens)"});
        assert!(
            obs_text(&o).starts_with("not-running: OBS is not open"),
            "{}",
            obs_text(&o)
        );
        let c = serde_json::json!({"status": "connected", "detail": "", "version": "31.0"});
        assert!(
            obs_text(&c).starts_with("connected 31.0"),
            "{}",
            obs_text(&c)
        );
    }

    #[test]
    fn only_sluices_links_are_kept() {
        let text = "alsa:out\n  |-> other:in\nsluice:out_monitor_L\n  |-> alsa:playback\nfirefox:out\n  |-> sluice_ch_browser:in\n";
        let kept = sluice_links(text);
        assert!(kept.contains("sluice:out_monitor_L"));
        assert!(kept.contains("sluice_ch_browser"));
        assert!(!kept.contains("other:in"));
        assert!(!kept.contains("alsa:out"));
        // (the app's port is named above its link into Sluice: no link stands under nothing)
        assert!(
            kept.contains("firefox:out\n  |-> sluice_ch_browser:in"),
            "{kept}"
        );
        assert!(!kept.starts_with(' '));
    }

    #[test]
    fn each_link_is_listed_once() {
        let text = "sluice:out_monitor_L\n  |-> alsa:playback_FL\nalsa:playback_FL\n  |<- sluice:out_monitor_L\n";
        let kept = sluice_links(text);
        assert_eq!(kept, "sluice:out_monitor_L\n  |-> alsa:playback_FL");
    }

    #[test]
    fn a_stream_that_plays_into_nothing_is_in_the_report() {
        let dump = r#"[
          {"id": 50, "type": "PipeWire:Interface:Node", "info": {"state": "running", "props": {"media.class": "Audio/Sink", "node.name": "sluice_ch_browser"}}},
          {"id": 70, "type": "PipeWire:Interface:Node", "info": {"state": "running", "props": {"media.class": "Stream/Output/Audio", "application.name": "Google Chrome", "node.name": "Chrome"}}},
          {"id": 71, "type": "PipeWire:Interface:Node", "info": {"state": "running", "props": {"media.class": "Stream/Output/Audio", "application.name": "Spotify"}}},
          {"id": 90, "type": "PipeWire:Interface:Link", "info": {"output-node-id": 71, "input-node-id": 50}},
          {"id": 91, "type": "PipeWire:Interface:Link", "info": {"output-node-id": 71, "input-node-id": 50}},
          {"id": 30, "type": "PipeWire:Interface:Metadata", "props": {"metadata.name": "default"},
           "metadata": [{"subject": 70, "key": "target.object", "type": "Spa:Id", "value": "sluice_ch_browser"}]}
        ]"#;
        let text = streams(dump);
        assert!(text.contains("Google Chrome (stream 70, running): Sluice asked for sluice_ch_browser; plays into NOTHING (silent)"), "{text}");
        assert!(text.contains("Spotify (stream 71, running): Sluice asked for nothing; plays into sluice_ch_browser"), "{text}");
        assert_eq!(streams("[]"), "(no app is playing)");
        assert_eq!(streams("not json"), "(pw-dump gave nothing)");
    }

    #[test]
    fn levels_mutes_and_obs_are_in_words() {
        let c = serde_json::json!({"levels": {"monitor": -60.0, "stream": 0.0}, "mutes": {"monitor": true}});
        assert_eq!(
            levels_and_mutes(&c),
            "Listen 0% (-60.0 dB) muted, Broadcast 100% (+0.0 dB)"
        );
        let o = serde_json::json!({"status": "connected", "version": "33.0.3", "streaming": true, "recording": false,
            "sources": [{"name": "Mic", "kind": "pulse_input_capture", "device": "sluice_stream_mic", "muted": false}]});
        assert_eq!(
            obs_text(&o),
            "connected 33.0.3, streaming\nsources: Mic (pulse_input_capture, sluice_stream_mic)"
        );
    }

    #[test]
    fn the_report_is_cleaned_of_your_name_and_home() {
        let settings: Value = serde_json::from_str(include_str!("demo.json")).unwrap();
        let report = build(&settings, &Live::default(), "6.4.2", None);
        let home = std::env::var("HOME").unwrap_or_default();
        if home.len() > 1 {
            assert!(!report.contains(&home), "the home folder is in the report");
        }
        assert!(report.contains("== Settings"));
        assert!(report.contains("mic:"));
    }
}
