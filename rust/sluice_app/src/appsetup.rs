// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0-beta.17: what Help › Set up your apps shows: a card per app (Discord, OBS,
//! games, browsers and music, calls), each with numbered steps in the app's own words and live checks that tick themselves,
//! and the things that need a look at the top. It only reads what the engine already knows: what plays, what records,
//! and what the settings say.
//!
//! A check is {"ok": true | false | null, "text", "button": [label, token] | null, "avoid"}: true is a tick, false needs a
//! look, null is "not yet" (the app is not open). The window acts on a button's token: "assign:<channel>:<app>",
//! "pick:<app>", "mic:<app>", "obsmic:", "copy:<name>", "obsconnect:on", "obssources:".

use std::collections::BTreeSet;

use serde_json::{json, Value};

use crate::engine::{Live, Recording, FEED_SINK, MIC_FEED_SOURCE, RECORDERS, VOICE_APPS};

const DISCORD: [&str; 7] = [
    "discord",
    "webrtc voiceengine",
    "vesktop",
    "webcord",
    "armcord",
    "legcord",
    "com.discordapp.discord",
];
const NOT_CALLS: [&str; 20] = [
    "chrome",
    "google-chrome",
    "google chrome",
    "google chrome input",
    "chromium",
    "chromium input",
    "chromium-browser",
    "firefox",
    "firefox-esr",
    "brave",
    "brave-browser",
    "microsoft-edge",
    "msedge",
    "vivaldi",
    "vivaldi-bin",
    "opera",
    "librewolf",
    "zen",
    "steam",
    "steamwebhelper",
];

fn calls() -> Vec<&'static str> {
    VOICE_APPS
        .iter()
        .copied()
        .filter(|a| !DISCORD.contains(a) && !NOT_CALLS.contains(a))
        .collect()
}

/// "Discord" for Discord's microphone stream ("WEBRTC VoiceEngine"), "OBS" for OBS's names; otherwise as it is.
pub fn friendly(app: &str) -> String {
    match app.trim().to_lowercase().as_str() {
        "webrtc voiceengine" => "Discord".into(),
        "obs" | "obs-studio" | "com.obsproject.studio" => "OBS".into(),
        // (0.15.0-beta.29) a program's name as its binary is spelt ("discord", "firefox") starts with a capital, and a
        // Steam game Sluice has no title for is never shown by its number
        n if n.starts_with("steam:") => "A Steam game".into(),
        n if !n.is_empty() && app.trim() == n && !n.contains(' ') => {
            let mut c = n.chars();
            c.next()
                .map(|f| f.to_uppercase().collect::<String>() + c.as_str())
                .unwrap_or_default()
        }
        _ => app.to_string(),
    }
}

fn check(ok: Option<bool>, text: impl Into<String>, button: Option<(&str, String)>) -> Value {
    json!({"ok": ok, "text": text.into(), "button": button.map(|(l, t)| json!([l, t])), "avoid": false})
}

fn in_group(names: &BTreeSet<String>, group: &[&str]) -> bool {
    group.iter().any(|g| names.contains(*g))
}

/// The settings' channels: (id, label, apps, devices, separate, solo sink name).
struct Ch {
    id: String,
    label: String,
    apps: Vec<String>,
    devices: Vec<String>,
}

fn channels(settings: &Value) -> Vec<Ch> {
    settings["channels"]
        .as_array()
        .into_iter()
        .flatten()
        .map(|c| {
            let list = |k: &str| {
                c[k].as_array()
                    .into_iter()
                    .flatten()
                    .filter_map(Value::as_str)
                    .map(|s| s.to_lowercase())
                    .collect::<Vec<_>>()
            };
            Ch {
                id: c["id"].as_str().unwrap_or("").to_string(),
                label: c["label"].as_str().unwrap_or("").to_string(),
                apps: list("apps"),
                devices: c["devices"]
                    .as_array()
                    .into_iter()
                    .flatten()
                    .filter_map(Value::as_str)
                    .map(str::to_string)
                    .collect(),
            }
        })
        .collect()
}

/// The channel an app plays on (its key in a channel's apps), or None (Desktop). (0.16.0-beta.12: or as the engine worked it
/// out, by every name the app has: a game from Epic, Lutris or Bottles, and an app installed as a Flatpak, was said to play
/// on Desktop while it played on its channel.)
fn channel_of<'a>(chs: &'a [Ch], live: &Live, key: &str) -> Option<&'a Ch> {
    let on = live.on_channel.get(key);
    let key = key.to_lowercase();
    chs.iter()
        .find(|c| c.id != "desktop" && (c.apps.contains(&key) || on == Some(&c.id)))
}

/// One line per thing said (0.15.0-beta.29): an app with several streams (Discord's voice and its sounds) or several
/// recordings was listed once for each.
fn dedupe(checks: Vec<Value>) -> Vec<Value> {
    let mut seen = BTreeSet::new();
    checks
        .into_iter()
        .filter(|c| seen.insert(c["text"].as_str().unwrap_or_default().to_string()))
        .collect()
}

fn status(checks: &[Value], running: bool, idle: &str) -> Value {
    if let Some(bad) = checks.iter().find(|c| c["ok"] == false) {
        return json!({"ok": false, "text": bad["text"]});
    }
    if !running {
        return json!({"ok": null, "text": idle});
    }
    let good: Vec<&str> = checks
        .iter()
        .filter(|c| c["ok"] == true)
        .filter_map(|c| c["text"].as_str())
        .take(2)
        .collect();
    json!({"ok": true, "text": if good.is_empty() { idle.to_string() } else { good.join(" · ") }})
}

/// What the page shows: {"problems": [...], "cards": [...], "obs_gets": {...}}. `mic_target`: Sluice: Mic's node; `raw_mics`: the real
/// microphones Sluice's microphone channels use; `obs`: the OBS connection's state (JSON, or null).
pub fn state(
    settings: &Value,
    live: &Live,
    mic_target: &str,
    raw_mics: &BTreeSet<String>,
    obs: &Value,
) -> Value {
    let chs = channels(settings);
    let mut problems: Vec<Value> = vec![];
    let recs: Vec<&Recording> = live
        .recordings
        .iter()
        .filter(|r| !r.source.is_empty())
        .collect();
    let seen = Seen {
        settings,
        chs: &chs,
        live,
        recs: &recs,
        mic_target,
        raw: raw_mics,
    };
    let cards = vec![
        voice_card(
            &seen,
            &VoiceApps {
                key: "discord",
                title: "Discord",
                icon: "chat",
                group: &DISCORD,
            },
            &mut problems,
        ),
        obs_card(settings, &recs, live, mic_target, obs),
        apps_card(&chs, live),
        voice_card(
            &seen,
            &VoiceApps {
                key: "calls",
                title: "Zoom, Teams and other calls",
                icon: "camera",
                group: &calls(),
            },
            &mut problems,
        ),
    ];
    // what OBS records twice (0.15.0-beta.21: the engine works it out each time it looks; see engine::double_recording)
    for n in &live.notices {
        problems.push(json!({"title": "Recorded twice", "detail": n}));
    }
    if live.obs_mic {
        problems.push(json!({"title": "OBS has the wrong copy of your microphone",
            "detail": "It records Sluice: Mic, which is for voice chats: muting My stream does not mute you in OBS. The right one is Sluice: Mic for OBS.",
            "button": ["Switch it", "obsmic:"]}));
    }
    json!({"problems": problems, "cards": cards, "obs_gets": obs_gets(&recs, live, mic_target)})
}

/// (0.16.0-beta.16) What OBS records of Sluice's at this moment, for first run and On air, which said that OBS gets your mic and
/// all you play as soon as OBS was connected. "mic": true its own copy, false the wrong one, null none; "all": every channel
/// in one source; "some": one or more channels, each from its own.
fn obs_gets(recs: &[&Recording], live: &Live, mic_target: &str) -> Value {
    let has = |wanted: &dyn Fn(&str) -> bool| {
        recs.iter()
            .any(|r| r.is_recorder() && wanted(r.source.trim_end_matches(".monitor")))
    };
    let mic = if live.obs_mic {
        Some(false)
    } else if has(&|s| s == MIC_FEED_SOURCE) {
        Some(true)
    } else {
        None
    };
    let feed = FEED_SINK.trim_end_matches(".monitor");
    json!({
        "mic": mic,
        "all": has(&|s| s == feed || s == "sluice_stream" || s == "sluice_stream_mic"),
        "some": has(&|s| s.starts_with("sluice_solo_") && s != mic_target),
    })
}

/// What the cards are made from (0.15.0-beta.22: one value, not five arguments each, which needed a lint switched off).
struct Seen<'a> {
    settings: &'a Value,
    chs: &'a [Ch],
    live: &'a Live,
    recs: &'a [&'a Recording],
    mic_target: &'a str,
    raw: &'a BTreeSet<String>,
}

/// A voice-app card: its key, title, icon and the apps it covers.
struct VoiceApps<'a> {
    key: &'a str,
    title: &'a str,
    icon: &'a str,
    group: &'a [&'a str],
}

fn voice_card(seen: &Seen, apps: &VoiceApps, problems: &mut Vec<Value>) -> Value {
    let Seen {
        settings,
        chs,
        live,
        recs,
        mic_target,
        raw,
    } = *seen;
    let VoiceApps {
        key,
        title,
        icon,
        group,
    } = *apps;
    let auto = settings["voice_mic_auto"].as_bool() != Some(false);
    let skip: Vec<&str> = settings["mic_auto_skip"]
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(Value::as_str)
        .collect();
    let mine: Vec<&(String, String)> = live
        .apps
        .iter()
        .filter(|(k, n)| {
            group.contains(&k.to_lowercase().as_str()) || group.contains(&n.to_lowercase().as_str())
        })
        .collect();
    let heard: Vec<&&Recording> = recs.iter().filter(|r| in_group(&r.names, group)).collect();
    let mut names: BTreeSet<String> = mine.iter().map(|(_, n)| friendly(n)).collect();
    names.extend(heard.iter().map(|r| friendly(&r.app)));
    let running = !mine.is_empty() || !heard.is_empty();
    let chat = chs.iter().find(|c| c.id == "chat").or_else(|| {
        chs.iter()
            .find(|c| c.id != "desktop" && c.devices.is_empty())
    });
    let mut checks = vec![];
    if mine.is_empty() {
        checks.push(check(
            None,
            "Its sound goes to a channel. Sluice looks when it plays",
            None,
        ));
    }
    for (k, n) in &mine {
        let name = friendly(n);
        match channel_of(chs, live, k) {
            Some(c) => checks.push(check(
                Some(true),
                format!("{name}'s sound goes to {}", c.label),
                None,
            )),
            None => checks.push(check(
                Some(false),
                format!("{name}'s sound goes to Desktop (no channel of its own)"),
                chat.map(|c| ("Put on channel", format!("assign:{}:{k}", c.id))),
            )),
        }
    }
    if heard.is_empty() {
        checks.push(check(None, "Hears Sluice: Mic (checked in a call)", None));
    }
    for r in &heard {
        let name = friendly(&r.app);
        if r.source == mic_target {
            checks.push(check(Some(true), format!("{name} hears Sluice: Mic"), None));
        } else if raw.contains(&r.source) {
            let token = format!("mic:{}", r.names.iter().next().cloned().unwrap_or_default());
            checks.push(check(
                Some(false),
                format!("{name} hears your microphone directly"),
                Some(("Use Sluice: Mic", token.clone())),
            ));
            problems.push(json!({"title": format!("{name} hears your microphone directly"),
                "detail": "Your effects and Sluice's mute do not reach it.", "button": ["Use Sluice: Mic", token],
                // (0.16.0-beta.16) you pressed Undo for it, or turned the switch off: said here, not as something to fix
                "chosen": !auto || r.names.iter().any(|n| skip.contains(&n.as_str()))}));
        } else {
            // (0.16.0-beta.12: by the name people know it by, not PipeWire's "alsa_input.usb-…")
            let device = live
                .sources
                .iter()
                .find(|(n, _)| *n == r.source)
                .map_or(r.source.as_str(), |(_, said)| said.as_str());
            checks.push(check(Some(true), format!("{name} hears {device}"), None));
        }
    }
    let checks = dedupe(checks);
    let steps: Vec<[&str; 2]> = if key == "discord" {
        vec![
            [
                "Open Discord's settings",
                "The gear by your name › Voice & Video",
            ],
            [
                "Set both devices to Default",
                "Input Device: Default · Output Device: Default",
            ],
            [
                "That's all",
                "Sluice puts Discord's sound on Chat and gives it Sluice: Mic",
            ],
        ]
    } else {
        vec![
            [
                "Open the app's audio settings",
                "Zoom: Settings › Audio · Teams: Settings › Devices · Slack: Preferences › Audio",
            ],
            [
                "Set the speaker and microphone to Default",
                "Or to Sluice: Desktop and Sluice: Mic if Default is not there",
            ],
            [
                "Put the app on a channel once",
                "Click the Chat channel, then Add an app in its panel",
            ],
        ]
    };
    let idle = if names.is_empty() {
        "Not open now".to_string()
    } else {
        format!(
            "{} is open",
            names.into_iter().collect::<Vec<_>>().join(", ")
        )
    };
    json!({"key": key, "title": title, "icon": icon, "status": status(&checks, running, &idle), "running": running,
           "steps": steps, "checks": checks, "switch": "voice_mic_auto", "sections": []})
}

fn obs_card(
    settings: &Value,
    recs: &[&Recording],
    live: &Live,
    mic_target: &str,
    obs: &Value,
) -> Value {
    let obs_recs: Vec<&&Recording> = recs.iter().filter(|r| r.is_recorder()).collect();
    let nodes: BTreeSet<&str> = obs_recs.iter().map(|r| r.source.as_str()).collect();
    let running = !obs_recs.is_empty()
        || live.apps.iter().any(|(k, n)| {
            RECORDERS.contains(&k.to_lowercase().as_str())
                || RECORDERS.contains(&n.to_lowercase().as_str())
        });
    // the channels with their own device in Broadcast (what OBS with a source per channel records)
    let parsed = crate::engine::Settings::from_json(settings);
    let stream = parsed.mix(crate::engine::STREAM).cloned();
    let wanted: Vec<(String, String)> = parsed
        .channels
        .iter()
        .filter(|c| c.separate && stream.as_ref().is_none_or(|m| c.route_gain(m) > 0.0))
        .map(|c| {
            if parsed.voice_mic().is_some_and(|m| m.id == c.id) {
                // (0.16.0-beta.8: OBS's own copy of your microphone, which follows its Stream level and mute)
                let name = format!("Sluice: {} for OBS", c.label);
                (MIC_FEED_SOURCE.to_string(), name)
            } else {
                (format!("{}_mic", c.solo_sink_name()), c.solo_description())
            }
        })
        .collect();
    // (Sluice: Mic itself for a moment, until Sluice gives OBS its own copy of it)
    let has_mic = nodes.contains(mic_target) || nodes.contains(MIC_FEED_SOURCE);
    let per = nodes
        .iter()
        .any(|n| *n != MIC_FEED_SOURCE && wanted.iter().any(|(w, _)| w == n));
    let auto = settings["obs_desktop_auto"].as_bool() != Some(false);
    // (0.16.0-beta.15: there was a tick for this)
    let wrong_mic = check(
        Some(false),
        "OBS records Sluice: Mic, which is for voice chats: muting My stream does not mute you there",
        Some(("Switch it", "obsmic:".into())),
    );
    let one_checks = vec![
        check(
            if nodes.contains(FEED_SINK) {
                Some(true)
            } else if !auto {
                Some(false)
            } else {
                None
            },
            "Desktop Audio gets all your channels except your mic",
            None,
        ),
        if live.obs_mic {
            wrong_mic.clone()
        } else {
            check(
                if has_mic { Some(true) } else { None },
                "OBS has its own copy of your microphone",
                None,
            )
        },
    ];
    let mut per_checks: Vec<Value> = wanted
        .iter()
        .map(|(node, name)| {
            if node == MIC_FEED_SOURCE && live.obs_mic {
                wrong_mic.clone()
            } else if nodes.contains(node.as_str()) {
                check(Some(true), name.clone(), None)
            } else {
                check(
                    None,
                    name.clone(),
                    Some(("Copy name", format!("copy:{name}"))),
                )
            }
        })
        .collect();
    let mut avoid = check(
        if nodes.contains("sluice_stream_mic") {
            Some(false)
        } else {
            None
        },
        "Don't add Sluice: Stream or Sluice: OBS",
        None,
    );
    avoid["avoid"] = json!(true);
    per_checks.push(avoid);
    let one_steps = vec![
        [
            "Open OBS's audio settings",
            "File › Settings › Audio › Global Audio Devices",
        ],
        [
            "Set Desktop Audio and Mic/Auxiliary Audio to Default",
            "Sluice is the default, so that is all",
        ],
        [
            "Set the levels in Sluice",
            "Each channel's Stream slider (the coral one)",
        ],
    ];
    let per_steps = vec![
        ["Turn off OBS's own audio", "File › Settings › Audio › Global Audio Devices: Desktop Audio and Mic/Auxiliary Audio to Disabled"],
        ["Add a source for each channel", "Sources › + › Audio Input Capture (PulseAudio) › name it › pick its device below"],
        ["Using more than one scene?", "In each other scene: + › Audio Input Capture › Add Existing"],
        ["Separate recording tracks (optional)", "Edit › Advanced Audio Properties › Tracks"],
    ];
    let status = if live.obs_mic {
        json!({"ok": false, "text": "Records the wrong copy of your microphone"})
    } else if obs_recs.is_empty() {
        json!({"ok": null, "text": if running { "OBS is open, not recording from Sluice yet" } else { "Not open now" }})
    } else if nodes.contains(FEED_SINK) {
        json!({"ok": true, "text": format!("Records all your channels{}", if has_mic { " and your microphone" } else { "" })})
    } else if per {
        let got: Vec<String> = wanted
            .iter()
            .filter(|(n, _)| nodes.contains(n.as_str()))
            .map(|(_, name)| name.replace("Sluice: ", "").replace(" for OBS", ""))
            .collect();
        json!({"ok": true, "text": format!("Records {}", got.join(", "))})
    } else {
        status(&one_checks, true, "Records from Sluice")
    };
    // connecting to OBS's own remote control (its WebSocket server)
    // (0.16.0-beta.12: by its status. A "connected" was looked for that the connection never had, so this went on saying how
    // to connect, with an empty line for a check, while Sluice and OBS were connected.)
    let connected = obs["status"].as_str() == Some("connected");
    let version = obs["version"].as_str().unwrap_or("");
    let detail = if connected {
        format!("Connected to OBS {version}").trim_end().to_string()
    } else {
        obs["detail"]
            .as_str()
            .filter(|d| !d.is_empty())
            .unwrap_or("Not connected to OBS")
            .to_string()
    };
    let mut connect_checks = vec![];
    let mut connect_steps: Vec<[&str; 2]> = vec![];
    if connected {
        connect_checks.push(check(Some(true), detail.clone(), None));
        let n = obs["sources"].as_array().map(|s| s.len()).unwrap_or(0);
        connect_checks.push(if n > 0 {
            check(
                Some(true),
                format!(
                    "{n} sound source{} in OBS itself: their faders are in Sluice too",
                    if n == 1 { "" } else { "s" }
                ),
                Some(("OBS sources", "obssources:".into())),
            )
        } else {
            check(
                None,
                "No sound sources in OBS itself yet (a media or browser source appears here)",
                None,
            )
        });
    } else {
        connect_checks.push(check(None, detail, None));
        connect_steps = vec![
            [
                "In OBS, open Tools › WebSocket Server Settings",
                "OBS 28 or newer has it built in",
            ],
            [
                "Turn on Enable WebSocket server, then OK",
                "Leave authentication on: Sluice reads the password from OBS's own settings",
            ],
            [
                "That's all",
                "Sluice connects by itself within a few seconds, each time OBS is open",
            ],
        ];
    }
    let plays = live
        .apps
        .iter()
        .any(|(k, _)| RECORDERS.contains(&k.to_lowercase().as_str()));
    let mut hear_checks = vec![if plays {
        check(Some(true), "OBS plays its sound through Sluice", None)
    } else {
        check(
            None,
            "OBS plays its sound through Sluice (checked while a source plays)",
            None,
        )
    }];
    // OBS's own sound on a channel of its own, muted in Broadcast (0.15.0-beta.21)
    let obs_channel = parsed.channels.iter().find(|c| {
        c.apps
            .iter()
            .any(|a| RECORDERS.contains(&a.to_lowercase().as_str()))
    });
    hear_checks.push(match obs_channel {
        None => check(
            Some(false),
            "OBS's sound has a channel of its own, so you set how loud you hear it",
            Some(("Give OBS a channel", "obschannel:".into())),
        ),
        Some(c) if stream.as_ref().is_some_and(|m| c.route_gain(m) > 0.0) => check(
            Some(false),
            format!("{} is on your Stream: OBS records its sound already, so your stream could get it twice", c.label),
            Some(("Take it off the Stream", format!("obsmute:{}", c.id))),
        ),
        Some(c) => check(Some(true), format!("OBS's sound is on {}, off your Stream", c.label), None),
    });
    let hear_steps = vec![
        ["Open the source's audio settings in OBS", "Edit › Advanced Audio Properties"],
        ["Set its Audio Monitoring to Monitor and Output", "Your stream gets it and OBS plays it for you. (Monitor Only: you hear it, your stream does not)"],
        ["Leave OBS's Monitoring Device on Default", "File › Settings › Audio › Advanced › Monitoring Device"],
        ["Set how loud you hear it in Sluice", "The You slider of the OBS channel (the white one)"],
    ];
    let (steps, checks, mode) = if per {
        (per_steps, per_checks, "per")
    } else {
        (one_steps, one_checks, "one")
    };
    json!({"key": "obs", "title": "OBS", "icon": "broadcast", "status": status, "running": running, "mode": mode,
           "steps": steps, "checks": checks, "switch": "obs_desktop_auto",
           "sections": [
               {"title": "Connect to OBS", "intro": "Sluice can talk to OBS through OBS's own remote control. It then shows OBS's sound sources with their faders, sets a new one so that you hear it, and knows when you are live.",
                "steps": connect_steps, "checks": connect_checks},
               {"title": "Hear OBS's music and sounds", "intro": "Music or sounds you add as a source in OBS (a start page, alerts, a video) go to your stream inside OBS. To hear them yourself:",
                "steps": hear_steps, "checks": hear_checks}]})
}

fn apps_card(chs: &[Ch], live: &Live) -> Value {
    let mut checks = vec![];
    for (k, n) in &live.apps {
        let names: BTreeSet<String> = [k.to_lowercase(), n.to_lowercase()].into_iter().collect();
        if in_group(&names, &VOICE_APPS)
            || in_group(&names, &RECORDERS)
            || in_group(&names, &DISCORD)
        {
            continue; // (Discord, calls and OBS have their own cards)
        }
        let name = friendly(n);
        match channel_of(chs, live, k) {
            Some(c) => checks.push(check(Some(true), format!("{name} is on {}", c.label), None)),
            None => checks.push(check(
                None,
                format!("{name} is on Desktop (no channel of its own)"),
                Some(("Choose a channel", format!("pick:{k}"))),
            )),
        }
    }
    let checks = dedupe(checks);
    let running = !checks.is_empty();
    let good = checks.iter().filter(|c| c["ok"] == true).count();
    let desktop = checks.len() - good;
    // (0.15.0-beta.29: "Nothing to set" showed above a list of apps playing on Desktop)
    let status = if good > 0 && desktop == 0 {
        json!({"ok": true, "text": format!("{good} playing on their channels")})
    } else if good > 0 {
        json!({"ok": true, "text": format!("{good} on their channels, {desktop} on Desktop")})
    } else if desktop > 0 {
        json!({"ok": null, "text": format!("{desktop} playing on Desktop")})
    } else {
        json!({"ok": null, "text": "Nothing playing"})
    };
    json!({"key": "apps", "title": "Games, browsers and music", "icon": "gamepad", "status": status, "running": running,
           "steps": [
               ["Leave the app's sound on Default", "Most games and browsers have no setting at all: nothing to do"],
               ["Put the app on a channel once", "Click a channel, then Add an app in its panel"],
               ["That's all", "Sluice remembers it and moves it there every time it plays"]],
           "checks": checks, "switch": "", "sections": []})
}

#[cfg(test)]
mod tests {
    use super::*;

    fn rec(app: &str, source: &str) -> Recording {
        Recording {
            index: 1,
            app: app.into(),
            names: [app.to_lowercase()].into_iter().collect(),
            source: source.into(),
            pinned: false,
        }
    }

    fn settings() -> Value {
        json!({"channels": [
            {"id": "desktop", "label": "Desktop", "apps": []},
            {"id": "mic", "label": "Mic", "devices": [""], "separate_output": true, "apps": []},
            {"id": "chat", "label": "Chat", "apps": ["discord"], "separate_output": true},
            {"id": "music", "label": "Music", "apps": ["spotify"]}]})
    }

    #[test]
    fn discord_on_its_channel_and_hearing_sluice_mic_is_all_ticks() {
        let live = Live {
            apps: vec![("discord".into(), "Discord".into())],
            recordings: vec![rec("WEBRTC VoiceEngine", "sluice_solo_mic_mic")],
            ..Live::default()
        };
        let s = state(
            &settings(),
            &live,
            "sluice_solo_mic_mic",
            &BTreeSet::new(),
            &Value::Null,
        );
        let discord = &s["cards"][0];
        assert_eq!(discord["status"]["ok"], true, "{discord}");
        assert!(discord["checks"]
            .to_string()
            .contains("Discord hears Sluice: Mic"));
        assert!(s["problems"].as_array().unwrap().is_empty());
    }

    /// (0.16.0-beta.12) it said how to connect while OBS was connected, and that a game was on Desktop when its channel
    /// holds it by the launcher's name for it
    #[test]
    fn a_connected_obs_and_a_game_by_another_name_are_recognised() {
        let live = Live {
            apps: vec![("rocketleague.exe".into(), "RocketLeague.exe".into())],
            on_channel: [("rocketleague.exe".to_string(), "music".to_string())].into(),
            ..Live::default()
        };
        let page = |obs: Value| state(&settings(), &live, "", &BTreeSet::new(), &obs);
        let s =
            page(json!({"status": "connected", "detail": "", "version": "32.0", "sources": []}));
        let connect = &s["cards"][1]["sections"][0];
        assert_eq!(connect["checks"][0]["text"], "Connected to OBS 32.0");
        assert_eq!(connect["checks"][0]["ok"], true);
        assert!(connect["steps"].as_array().unwrap().is_empty());
        assert_eq!(
            s["cards"][2]["checks"][0]["text"],
            "RocketLeague.exe is on Music"
        );
        let s = page(json!({"status": "not-running", "detail": "OBS is not open"}));
        let connect = &s["cards"][1]["sections"][0];
        assert_eq!(connect["checks"][0]["text"], "OBS is not open");
        assert!(!connect["steps"].as_array().unwrap().is_empty());
    }

    #[test]
    fn a_call_app_on_the_raw_microphone_is_a_problem_with_a_button() {
        let live = Live {
            recordings: vec![rec("zoom", "alsa_input.usb-mic")],
            ..Live::default()
        };
        let raw: BTreeSet<String> = ["alsa_input.usb-mic".to_string()].into_iter().collect();
        let s = state(
            &settings(),
            &live,
            "sluice_solo_mic_mic",
            &raw,
            &Value::Null,
        );
        let calls = &s["cards"][3];
        assert_eq!(calls["status"]["ok"], false);
        assert_eq!(
            s["problems"][0]["title"],
            // (0.15.0-beta.29: a program known only by its lowercase name is written with a capital)
            "Zoom hears your microphone directly"
        );
        assert_eq!(s["problems"][0]["button"][1], "mic:zoom");
        assert_eq!(s["problems"][0]["chosen"], false);
        let mut own = settings();
        own["mic_auto_skip"] = json!(["zoom"]);
        let s = state(&own, &live, "sluice_solo_mic_mic", &raw, &Value::Null);
        assert_eq!(s["problems"][0]["chosen"], true);
    }

    /// (0.16.0-beta.16) first run said that OBS gets your mic and all you play as soon as OBS was connected
    #[test]
    fn what_obs_gets_is_what_it_records() {
        let gets = |sources: &[&str], obs_mic: bool| {
            let live = Live {
                recordings: sources.iter().map(|s| rec("obs", s)).collect(),
                obs_mic,
                ..Live::default()
            };
            let connected = json!({"status": "connected"});
            state(
                &settings(),
                &live,
                "sluice_solo_mic_mic",
                &BTreeSet::new(),
                &connected,
            )["obs_gets"]
                .clone()
        };
        let said = |mic: Option<bool>, all: bool, some: bool| json!({"mic": mic, "all": all, "some": some});
        assert_eq!(gets(&[], false), said(None, false, false));
        assert_eq!(
            gets(&[MIC_FEED_SOURCE, FEED_SINK], false),
            said(Some(true), true, false)
        );
        let game = "sluice_solo_game_mic";
        assert_eq!(
            gets(&[MIC_FEED_SOURCE, game], false),
            said(Some(true), false, true)
        );
        assert_eq!(
            gets(&["sluice_solo_mic_mic", game], true),
            said(Some(false), false, true)
        );
        // (the wrong copy of the microphone alone is not "one or more channels")
        assert_eq!(
            gets(&["sluice_solo_mic_mic"], true),
            said(Some(false), false, false)
        );
    }

    #[test]
    fn obs_recording_the_feed_records_everything_and_an_app_on_desktop_can_be_given_a_channel() {
        let live = Live {
            apps: vec![
                ("firefox".into(), "Firefox".into()),
                ("spotify".into(), "Spotify".into()),
                ("vlc".into(), "VLC".into()),
            ],
            recordings: vec![rec("obs", FEED_SINK), rec("obs", "sluice_solo_mic_mic")],
            ..Live::default()
        };
        let s = state(
            &settings(),
            &live,
            "sluice_solo_mic_mic",
            &BTreeSet::new(),
            &Value::Null,
        );
        assert_eq!(
            s["cards"][1]["status"]["text"],
            "Records all your channels and your microphone"
        );
        let apps = s["cards"][2]["checks"].to_string();
        assert!(
            apps.contains("Spotify is on Music")
                && apps.contains("VLC is on Desktop")
                && apps.contains("pick:vlc")
        );
        assert!(
            !apps.contains("Firefox"),
            "browsers are calls' and Discord's business: {apps}"
        );
    }

    /// (0.16.0-beta.15) there was a tick beside the microphone your stream's mute does not reach
    #[test]
    fn obs_on_the_voice_chats_microphone_is_a_problem_with_a_button() {
        for others in [vec![], vec![rec("obs", "sluice_solo_chat_mic")]] {
            let mut recordings = vec![rec("obs", "sluice_solo_mic_mic")];
            recordings.extend(others);
            let live = Live {
                recordings,
                obs_mic: true,
                ..Live::default()
            };
            let s = state(
                &settings(),
                &live,
                "sluice_solo_mic_mic",
                &BTreeSet::new(),
                &Value::Null,
            );
            assert_eq!(s["cards"][1]["status"]["ok"], false);
            assert!(s["cards"][1]["checks"].to_string().contains("obsmic:"));
            assert_eq!(s["problems"][0]["button"][1], "obsmic:");
        }
    }

    #[test]
    fn obs_with_a_source_per_channel_names_them_and_offers_to_copy_the_rest() {
        let live = Live {
            recordings: vec![rec("obs", "sluice_solo_chat_mic")],
            ..Live::default()
        };
        let s = state(
            &settings(),
            &live,
            "sluice_solo_mic_mic",
            &BTreeSet::new(),
            &Value::Null,
        );
        let obs = &s["cards"][1];
        assert_eq!(obs["mode"], "per");
        assert_eq!(obs["status"]["text"], "Records Chat");
        assert!(obs["checks"].to_string().contains("copy:Sluice: Mic"));
    }
}
