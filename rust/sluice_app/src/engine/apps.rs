// SPDX-License-Identifier: GPL-3.0-or-later
//! Apps: what plays and records where, moving each app to its channel and checking it got there, and what OBS records.
//! (A part of engine.rs, in a file of its own since 0.15.0-beta.22.)

use super::*;

/// An app recording sound (a "Stream/Input/Audio" node): its names (lower case), and the device it records from.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Recording {
    pub index: u32,
    pub app: String,
    pub names: BTreeSet<String>,
    pub source: String,
    /// its program asked that it is not moved, as OBS does for a device chosen by name (0.16.0-beta.15)
    pub pinned: bool,
}

pub const RECORDERS: [&str; 4] = ["obs", "obs-studio", "obs studio", "com.obsproject.studio"];
pub const VOICE_APPS: [&str; 55] = [
    "discord",
    "discord-canary",
    "discord-ptb",
    "webrtc voiceengine",
    "vesktop",
    "webcord",
    "armcord",
    "legcord",
    "com.discordapp.discord",
    "dev.vencord.vesktop",
    "zoom",
    "zoom.real",
    "us.zoom.zoom",
    "teams",
    "teams-for-linux",
    "com.github.isantop.teams-for-linux",
    "skype",
    "skypeforlinux",
    "slack",
    "com.slack.slack",
    "mumble",
    "ts3client_linux_amd64",
    "teamspeak",
    "teamspeak3",
    "teamspeak-client",
    "element",
    "element-desktop",
    "signal",
    "signal-desktop",
    "telegram-desktop",
    "telegramdesktop",
    "org.telegram.desktop",
    "whatsapp",
    "guilded",
    "jitsi-meet",
    "steam",
    "steamwebhelper",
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
];

impl Recording {
    pub fn is_recorder(&self) -> bool {
        RECORDERS.iter().any(|r| self.names.contains(*r))
    }
    pub fn is_voice(&self) -> bool {
        !self.is_recorder() && VOICE_APPS.iter().any(|v| self.names.contains(*v))
    }
}

/// The apps recording now, from a picture of the graph: each "Stream/Input/Audio" node that is not Sluice's, with the
/// device whose sound reaches it (for a recording of an output, that output).
/// A stream named after the library playing it, not the program (Discord's voice is "WEBRTC VoiceEngine", Chromium-based
/// apps say "Chromium"): the window shows the program's own name instead (0.15.0-beta.29).
pub(crate) fn generic_stream_name(name: &str) -> bool {
    let n = name.to_lowercase();
    [
        "webrtc",
        "voiceengine",
        "chromium",
        "audiostream",
        "audio stream",
        "alsa plug-in",
        "playback",
        "sdl application",
        "openal",
    ]
    .iter()
    .any(|g| n.contains(g))
}

/// Wine trying each of your sound devices, to learn what it can do (0.16.0-beta.12): short silent streams, one after another,
/// each time a Windows game looks at the devices. Sluice moved every one to the Game channel, 146 times in 29 seconds as one
/// game started, so Wine asked the wrong device, and nothing else was left in the log. They are left alone, and are no apps.
pub(crate) fn is_device_test(app: &str, media: &str) -> bool {
    app.eq_ignore_ascii_case("winepulse device refresh")
        || media.eq_ignore_ascii_case("format test stream")
}

/// (0.16.0-beta.15) A stream that is not to be moved: its program chose a device by name and told PipeWire so. WirePlumber
/// then keeps its link, and when it was asked to move the stream anyway, just after that had started, it made a second link
/// beside the first: OBS had your microphone twice, one of them not muted with your stream. True too while its properties
/// are still coming, which takes a moment.
pub(super) fn is_pinned(node: &Value) -> bool {
    let yes = |k: &str| matches!(node[k].as_str(), Some("true" | "1"));
    node["full"] == false || yes("node.dont-reconnect") || yes("node.dont-move")
}

pub fn recordings(snap: &Value) -> Vec<Recording> {
    let nodes = snap["nodes"].as_array().cloned().unwrap_or_default();
    let name_of: HashMap<u64, String> = nodes
        .iter()
        .filter_map(|n| Some((n["id"].as_u64()?, n.get("node.name")?.as_str()?.to_string())))
        .collect();
    let mut source_of: HashMap<u64, String> = HashMap::new();
    for l in snap["links"].as_array().into_iter().flatten() {
        if let (Some(o), Some(i)) = (l["out_node"].as_u64(), l["in_node"].as_u64()) {
            if let Some(n) = name_of.get(&o) {
                source_of.entry(i).or_insert_with(|| n.clone());
            }
        }
    }
    let text = |n: &Value, k: &str| {
        n.get(k)
            .and_then(Value::as_str)
            .unwrap_or("")
            .trim()
            .to_string()
    };
    let mut out = vec![];
    for n in &nodes {
        if text(n, "media.class") != "Stream/Input/Audio" || text(n, "application.name") == "Sluice"
        {
            continue;
        }
        let Some(index) = n["id"].as_u64() else {
            continue;
        };
        let name = text(n, "node.name");
        if ours(&name) {
            continue;
        }
        let binary = text(n, "application.process.binary")
            .trim_end_matches(" (deleted)")
            .to_string();
        let app = [text(n, "application.name"), binary.clone(), name.clone()]
            .into_iter()
            .find(|s| !s.is_empty())
            .unwrap_or_default();
        let names: BTreeSet<String> = [
            text(n, "application.name"),
            binary,
            text(n, "application.id"),
            text(n, "pipewire.access.portal.app_id"),
            name,
        ]
        .into_iter()
        .filter(|s| !s.is_empty())
        .map(|s| s.to_lowercase())
        .collect();
        out.push(Recording {
            index: index as u32,
            app,
            names,
            source: source_of.get(&index).cloned().unwrap_or_default(),
            pinned: is_pinned(n),
        });
    }
    out
}

/// An app Sluice moved, to be looked at again (Engine::check_moves).
pub(super) struct MoveCheck {
    index: u32,
    /// which stream of that number it was (0.16.0-beta.7: "born", pw_control.rs)
    born: u64,
    target: String,
    name: String,
    at: Instant,
    tries: u8,
}

/// (0.16.0-beta.7) A game that opens its sound again (No Asteroids, Shred a Billion, Halo) closes one stream and starts
/// another, and PipeWire gives the new one the same number. Sluice took it for the stream it had just moved, left it alone
/// for two seconds, and counted its moves towards "keeps being moved back by something else". What was remembered of a
/// number is dropped here when a new stream has it; `now` is each stream's number and which appearance it is.
pub(super) fn forget_reused(
    known: &mut HashMap<u64, u64>,
    checks: &mut Vec<MoveCheck>,
    state: &mut Value,
    now: &[(u64, u64)],
) {
    for (index, born) in now {
        if known.get(index).is_some_and(|b| b != born) {
            for k in ["history", "sent_to"] {
                if let Some(m) = state[k].as_object_mut() {
                    m.remove(&index.to_string());
                }
            }
            if let Some(b) = state["backoff"].as_array_mut() {
                b.retain(|e| e[0].as_u64() != Some(*index));
            }
        }
    }
    checks.retain(|c| {
        !now.iter()
            .any(|(i, born)| *i == c.index as u64 && *born != c.born)
    });
    *known = now.iter().copied().collect();
}

#[derive(Debug, PartialEq)]
pub(super) enum MoveState {
    Gone,
    Connected,
    /// linked, but to other nodes (by name)
    Elsewhere(Vec<String>),
    /// linked to nothing: its output ports and the target's input ports, (id, channel) each
    Silent {
        outs: Vec<(u32, String)>,
        ins: Vec<(u32, String)>,
    },
}

/// Whether the stream a check is about is still the one that has its number (0.16.0-beta.11). An app that closes within two
/// seconds of being moved leaves its number to whatever opens next, which can be a recording: OBS's was then taken for the
/// app, seen to play into nothing (a recording never plays), and pointed at the app's channel.
pub(super) fn still_there(snap: &Value, index: u32, born: u64) -> bool {
    snap["nodes"].as_array().into_iter().flatten().any(|n| {
        n["id"].as_u64() == Some(index as u64)
            && n["media.class"].as_str().map(str::trim) == Some(APP_STREAM)
            && n["born"].as_u64().unwrap_or(0) == born
    })
}

/// Where stream `index` plays, in a snapshot of the graph, compared with the node named `target`.
pub(super) fn move_state(snap: &Value, index: u32, target: &str) -> MoveState {
    let nodes = snap["nodes"].as_array().cloned().unwrap_or_default();
    let id_of = |n: &Value| n["id"].as_u64().unwrap_or(u64::MAX) as u32;
    if !nodes.iter().any(|n| id_of(n) == index) {
        return MoveState::Gone;
    }
    let target_id = nodes
        .iter()
        .find(|n| n["node.name"].as_str() == Some(target))
        .map(id_of);
    let name_of = |id: u32| {
        nodes
            .iter()
            .find(|n| id_of(n) == id)
            .and_then(|n| n["node.name"].as_str())
            .unwrap_or("?")
            .to_string()
    };
    let into: BTreeSet<u32> = snap["links"]
        .as_array()
        .into_iter()
        .flatten()
        .filter(|l| l["out_node"].as_u64() == Some(index as u64))
        .filter_map(|l| l["in_node"].as_u64().map(|n| n as u32))
        .collect();
    if target_id.is_some_and(|t| into.contains(&t)) {
        return MoveState::Connected;
    }
    if !into.is_empty() {
        return MoveState::Elsewhere(into.into_iter().map(name_of).collect());
    }
    let ports = |node: Option<u32>, dir: &str| -> Vec<(u32, String)> {
        let mut list: Vec<(u32, String)> = snap["ports"]
            .as_array()
            .into_iter()
            .flatten()
            .filter(|p| node.is_some_and(|n| p["node"].as_u64() == Some(n as u64)))
            .filter(|p| {
                p["port.direction"].as_str() == Some(dir)
                    && p["port.monitor"].as_str() != Some("true")
            })
            .map(|p| {
                (
                    p["id"].as_u64().unwrap_or(0) as u32,
                    p["audio.channel"].as_str().unwrap_or("").to_string(),
                )
            })
            .collect();
        list.sort();
        list
    };
    MoveState::Silent {
        outs: ports(Some(index), "out"),
        ins: ports(target_id, "in"),
    }
}

/// Which output port goes to which input port: the same channel (FL to FL, FR to FR); a mono stream to both sides.
pub(super) fn pair_ports(outs: &[(u32, String)], ins: &[(u32, String)]) -> Vec<(u32, u32)> {
    let mut pairs = vec![];
    for (o, ch) in outs {
        let same: Vec<u32> = ins
            .iter()
            .filter(|(_, c)| c == ch && !ch.is_empty())
            .map(|(i, _)| *i)
            .collect();
        if !same.is_empty() {
            pairs.extend(same.into_iter().map(|i| (*o, i)));
        } else if outs.len() == 1 || ch == "MONO" {
            pairs.extend(ins.iter().map(|(i, _)| (*o, *i)));
        }
    }
    pairs
}

/// What plan_moves goes by (0.15.0-beta.22: one value, not eight arguments, which needed a lint switched off).
pub struct MovePlan<'a> {
    /// Sluice: Desktop's node
    pub desktop_sink: &'a str,
    /// the devices that carry one channel each (OBS recording one of these is set up by hand)
    pub part_nodes: &'a BTreeSet<String>,
    /// the real microphones a voice app should not record
    pub raw_mics: &'a BTreeSet<String>,
    /// Sluice: Mic, where voice apps go
    pub mic_target: Option<&'a str>,
    /// move OBS from Sluice: Desktop to "everything but your mic"
    pub obs_auto: bool,
    /// move voice apps to Sluice: Mic
    pub voice_auto: bool,
    /// the apps Sluice leaves alone (Undo)
    pub skip: &'a [String],
}

/// What Sluice changes in other apps' recordings: (stream, new target or None to
/// take Sluice's target away, kind, app, was).
pub fn plan_moves(
    recs: &[Recording],
    plan: &MovePlan,
) -> Vec<(u32, Option<String>, &'static str, String, String)> {
    let MovePlan {
        desktop_sink,
        part_nodes,
        raw_mics,
        mic_target,
        obs_auto,
        voice_auto,
        skip,
    } = *plan;
    let recs: Vec<&Recording> = recs
        .iter()
        .filter(|r| !r.source.is_empty() && !r.pinned)
        .collect();
    let mut moves = vec![];
    let mut apps: BTreeMap<String, Vec<&Recording>> = BTreeMap::new();
    for r in recs.iter().filter(|r| r.is_recorder()) {
        apps.entry(r.app.clone()).or_default().push(r);
    }
    for (app, list) in &apps {
        let records_parts = list.iter().any(|r| part_nodes.contains(&r.source));
        for r in list {
            if mic_target == Some(r.source.as_str()) {
                // (0.16.0-beta.8) always, whatever is chosen above: Sluice: Mic does not follow the microphone's Stream, so
                // a microphone muted on the stream was still heard there. This is the same sound, with its Stream level
                // and mute.
                moves.push((
                    r.index,
                    Some(MIC_FEED_SOURCE.to_string()),
                    "obs-mic",
                    app.clone(),
                    r.source.clone(),
                ));
            } else if obs_auto && !records_parts && r.source == desktop_sink {
                moves.push((
                    r.index,
                    Some(FEED_SINK.to_string()),
                    "obs",
                    app.clone(),
                    r.source.clone(),
                ));
            } else if (!obs_auto || records_parts) && r.source == FEED_SINK {
                moves.push((r.index, None, "obs-back", app.clone(), r.source.clone()));
            }
        }
    }
    if let (true, Some(target)) = (voice_auto, mic_target) {
        for r in &recs {
            if r.is_voice()
                && raw_mics.contains(&r.source)
                && !skip.iter().any(|s| r.names.contains(s))
            {
                moves.push((
                    r.index,
                    Some(target.to_string()),
                    "mic",
                    r.app.clone(),
                    r.source.clone(),
                ));
            } else if r.is_voice() && r.source == target && skip.iter().any(|s| r.names.contains(s))
            {
                // Undo (0.15.0-beta.21): an app someone took off the list is given back its own choice of microphone
                moves.push((r.index, None, "mic-back", r.app.clone(), r.source.clone()));
            }
        }
    }
    moves
}

/// What OBS records twice, in words (0.15.0-beta.21; the Python window warned about both): Sluice: Stream together with a
/// channel's own device (that channel is in Broadcast already), or the OBS channel's own device (OBS would hear itself).
pub fn double_recording(
    recs: &[Recording],
    broadcast: &str,
    parts: &BTreeSet<String>,
    obs_own: Option<&str>,
) -> Vec<String> {
    let mut out = vec![];
    let mut by_app: BTreeMap<&str, BTreeSet<&str>> = BTreeMap::new();
    for r in recs
        .iter()
        .filter(|r| r.is_recorder() && !r.source.is_empty())
    {
        by_app
            .entry(r.app.as_str())
            .or_default()
            .insert(r.source.as_str());
    }
    for (app, sources) in by_app {
        if sources.contains(broadcast) {
            let both: Vec<&str> = sources
                .iter()
                .copied()
                .filter(|s| parts.contains(*s) && *s != broadcast && Some(*s) != obs_own)
                .collect();
            if !both.is_empty() {
                out.push(format!(
                    "{app} records Sluice: Stream and also {}: those channels are in your recording twice. In {app}, record one or the other.",
                    both.join(", ")
                ));
            }
        }
        if let Some(own) = obs_own.filter(|o| sources.contains(o)) {
            out.push(format!(
                "{app} records {own}, the channel its own sound plays into: it would hear itself. In {app}, take that device out."
            ));
        }
    }
    out
}

impl Engine {
    /// Moves each playing app to its channel's input, with the service's rules (when to move, when to leave it alone).
    pub(super) fn route_apps(&mut self, settings: &Settings) {
        let snap = self.control.snapshot();
        let names: HashMap<u64, String> = snap["nodes"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|n| Some((n["id"].as_u64()?, n.get("node.name")?.as_str()?.to_string())))
            .collect();
        let mut sinks: HashMap<u64, String> = HashMap::new();
        for l in snap["links"].as_array().into_iter().flatten() {
            if let (Some(o), Some(i)) = (l["out_node"].as_u64(), l["in_node"].as_u64()) {
                if let Some(n) = names.get(&i) {
                    sinks.entry(o).or_insert_with(|| n.clone());
                }
            }
        }
        let text = |n: &Value, k: &str| {
            n.get(k)
                .and_then(Value::as_str)
                .unwrap_or("")
                .trim()
                .to_string()
        };
        let mut streams = Vec::new();
        let mut born: Vec<(u64, u64)> = Vec::new();
        let mut virtual_sinks = Vec::new();
        for n in snap["nodes"].as_array().into_iter().flatten() {
            let name = text(n, "node.name");
            if text(n, "media.class") == SINK_CLASS && text(n, "node.virtual") == "true" {
                virtual_sinks.push(name.clone());
            }
            if text(n, "media.class") != APP_STREAM
                || ours(&name)
                || text(n, "application.name") == "Sluice"
            {
                continue;
            }
            if is_device_test(&text(n, "application.name"), &text(n, "media.name"))
                || is_device_test(&name, "")
            {
                continue;
            }
            if !text(n, "node.link-group").is_empty()
                || !text(n, "pulse.module.id").is_empty()
                || matches!(
                    text(n, "node.virtual").to_lowercase().as_str(),
                    "true" | "1"
                )
            {
                continue; // a loopback, filter chain or someone's virtual device: never moved
            }
            let Some(index) = n["id"].as_u64() else {
                continue;
            };
            let binary = text(n, "application.process.binary")
                .trim_end_matches(" (deleted)")
                .trim()
                .to_string();
            let app = text(n, "application.name");
            // (0.16.0-beta.15) a game that runs in Wine or Godot by its own name: every one of them was "wine64-preloader" or
            // "godot", so only the first was asked about, and one channel held them all
            let engine = routing::engine_name(&binary);
            let key = if engine && !app.is_empty() && !generic_stream_name(&app) {
                app.clone()
            } else if !binary.is_empty() {
                binary.clone()
            } else if !app.is_empty() {
                app.clone()
            } else {
                name.clone()
            }
            .to_lowercase();
            if key.is_empty() {
                continue;
            }
            let mut aliases: BTreeSet<String> = [
                "application.name",
                "application.id",
                "pipewire.access.portal.app_id",
                "application.icon_name",
            ]
            .iter()
            .map(|k| text(n, k).to_lowercase())
            .collect();
            aliases.insert(binary.to_lowercase());
            let exes: Vec<String> = aliases
                .iter()
                .chain(std::iter::once(&key))
                .filter(|a| a.ends_with(".exe") && a.len() > 4)
                .map(|a| a[..a.len() - 4].to_string())
                .collect();
            aliases.extend(exes);
            // a Steam game: the game id Steam started it with, which works through Proton (0.15.0-beta.21). The process
            // is the stream's own, or its client's (PipeWire's pid from the connection, then the one the app says)
            let pid = text(n, "application.process.id")
                .parse::<u32>()
                .ok()
                .or_else(|| {
                    let client = n["client.id"]
                        .as_str()
                        .and_then(|c| c.parse::<u64>().ok())?;
                    let c = snap["clients"]
                        .as_array()?
                        .iter()
                        .find(|c| c["id"].as_u64() == Some(client))?;
                    ["pipewire.sec.pid", "application.process.id"]
                        .iter()
                        .find_map(|k| c[*k].as_str().and_then(|v| v.parse::<u32>().ok()))
                });
            // (0.16.0-beta.5: or the program that started it: a Proton game's sound can come first from Wine's svchost.exe)
            let found = pid.and_then(crate::catalog::steam_id_of_process_tree);
            let steam = found.as_ref().map(|(id, _)| id.clone());
            // (0.16.0-beta.7: a Windows program that is not known as a Steam game says which Wine folder it runs in and
            // what started it: a report could not say whose svchost.exe had played on Desktop)
            let via = match found {
                Some((_, how)) => how.to_string(),
                None if key.ends_with(".exe") || binary.to_lowercase().starts_with("wine") => pid
                    .and_then(crate::catalog::wine_origin)
                    .unwrap_or_default(),
                None => String::new(),
            };
            born.push((index, n["born"].as_u64().unwrap_or(0)));
            if let Some(steam) = &steam {
                aliases.insert(steam.clone());
            }
            aliases.remove("");
            aliases.insert(key.clone()); // (backend.Stream.names: the key and every other name)
                                         // (0.15.0-beta.29) what the window lists as playing: a Steam game by its Steam id, so it is the same entry as
                                         // the installed game (it was listed twice, once by Proton's program name, and said to play on Desktop), and a
                                         // program whose stream has a library's name (Discord's "WEBRTC VoiceEngine") by its own name
            let shown_key = steam.clone().unwrap_or_else(|| key.clone());
            let shown = if !app.is_empty() && !generic_stream_name(&app) {
                app
            } else if !binary.is_empty() {
                binary
            } else if !app.is_empty() {
                app
            } else {
                name
            };
            streams.push(json!({"index": index, "key": key, "shown_key": shown_key, "name": shown, "age_ms": n["seen_ms_ago"].as_u64(),
                "sink": sinks.get(&index).cloned().unwrap_or_default(), "names": aliases, "steam_via": via,
                "game": engine || steam.is_some(), "pinned": is_pinned(n)}));
        }
        if let Ok(mut l) = self.live.lock() {
            let mut apps: Vec<(String, String)> = streams
                .iter()
                .filter_map(|s| {
                    Some((
                        s["shown_key"].as_str()?.to_string(),
                        s["name"].as_str()?.to_string(),
                    ))
                })
                .collect();
            apps.sort();
            apps.dedup_by(|a, b| a.0 == b.0);
            l.apps = apps;
            // (0.16.0-beta.5) a Steam game's other names, as its stream gives them (its program's name, "cs2"): a channel
            // that holds the game by its Steam id and by one of these holds it twice, from before Sluice knew games by id
            let mut same: Vec<(String, Vec<String>)> = streams
                .iter()
                .filter_map(|s| {
                    let key = s["shown_key"].as_str()?;
                    if !key.starts_with(crate::catalog::STEAM_PREFIX) {
                        return None;
                    }
                    let others: Vec<String> = s["names"]
                        .as_array()?
                        .iter()
                        .filter_map(|n| n.as_str())
                        .filter(|n| {
                            !n.is_empty()
                                && *n != key
                                && !n.starts_with(crate::catalog::STEAM_PREFIX)
                                && !n.starts_with("steam_app_")
                        })
                        .map(str::to_string)
                        .collect();
                    Some((key.to_string(), others))
                })
                .collect();
            same.sort();
            same.dedup_by(|a, b| a.0 == b.0);
            l.same_game = same;
        }
        let world = routing::World::from_json(&json!({
            "prefix": PREFIX,
            "default_sink": self.real_sink.clone().unwrap_or_default(),
            "desktop_sink": settings.desktop().map(|d| d.sink_name()),
            "virtual_sinks": virtual_sinks,
            "channels": settings.channels.iter().map(|c| json!({"sink": c.sink_name(),
                "apps": c.apps.iter().map(|a| json!([a, crate::catalog::expand(&self.catalog, a)])).collect::<Vec<_>>()})).collect::<Vec<_>>(),
        }));
        let now = self.epoch.elapsed().as_secs_f64();
        forget_reused(
            &mut self.born,
            &mut self.checks,
            &mut self.routing_state,
            &born,
        );
        let plan = routing::plan(&world, &self.routing_state, &streams, now);
        if std::env::var("SLUICE_DEBUG_ROUTING").is_ok() {
            crate::note!(
                "sluice: streams {} -> {}",
                Value::from(streams.clone()),
                plan["actions"]
            );
        }
        if let Ok(mut l) = self.live.lock() {
            l.games = streams
                .iter()
                .filter(|s| s["game"] == true)
                .filter_map(|s| s["shown_key"].as_str().map(str::to_string))
                .collect();
            l.on_channel = plan["streams"]
                .as_array()
                .into_iter()
                .flatten()
                .zip(&streams)
                .filter_map(|(p, s)| {
                    let channel = settings.channels.get(p["channel"].as_u64()? as usize)?;
                    Some((s["shown_key"].as_str()?.to_string(), channel.id.clone()))
                })
                .collect();
        }
        let mut results = Vec::new();
        for action in plan["actions"].as_array().into_iter().flatten() {
            // (an app just moved is being looked after by check_moves: moving it again here, before it plays anywhere,
            // looked like a fight and said "keeps being moved back by something else", 0.15.0-beta.21)
            if action["index"]
                .as_u64()
                .is_some_and(|i| self.checks.iter().any(|c| c.index as u64 == i))
            {
                continue;
            }
            // (0.16.0-beta.15) one that plays where its program wants it to is left there: see is_pinned
            if action["from"].as_str().is_some_and(|f| !f.is_empty())
                && streams
                    .iter()
                    .any(|s| s["index"] == action["index"] && s["pinned"] == true)
            {
                continue;
            }
            if action["do"] == "fight" {
                error(
                    &self.live,
                    format!(
                        "{} keeps being moved back by something else; Sluice will leave it alone for a minute.",
                        action["name"].as_str().unwrap_or("An app")
                    ),
                );
                continue;
            }
            let (Some(index), Some(target)) = (action["index"].as_u64(), action["target"].as_str())
            else {
                continue;
            };
            let ok = self
                .control
                .set_metadata(
                    "default",
                    index as u32,
                    "target.object",
                    None,
                    Some(target.to_string()),
                )
                .unwrap_or(false);
            // how long after the app appeared (only for one that just started: an old one moved again says nothing)
            let age = streams
                .iter()
                .find(|s| s["index"].as_u64() == Some(index))
                .and_then(|s| s["age_ms"].as_u64())
                .filter(|ms| *ms < 60_000);
            let via = streams
                .iter()
                .find(|s| s["index"].as_u64() == Some(index))
                .and_then(|s| s["steam_via"].as_str())
                .unwrap_or("")
                .to_string();
            let origin = if via.starts_with("Wine") {
                format!(" ({via})")
            } else {
                String::new()
            };
            if ok {
                if let (Some(ms), Ok(mut l)) = (age, self.live.lock()) {
                    l.app_moves.push((
                        action["name"].as_str().unwrap_or("an app").to_string(),
                        target.to_string(),
                        ms,
                        via,
                    ));
                    let extra = l.app_moves.len().saturating_sub(30); // (0.16.0-beta.5: 30, shown grouped)
                    l.app_moves.drain(..extra);
                }
            }
            crate::note!(
                "sluice: {} {} (stream {index}){} from {} to {target}{origin}",
                if ok { "moved" } else { "could not move" },
                action["name"].as_str().unwrap_or("an app"),
                age.map(|ms| format!(", {ms} ms after it appeared,"))
                    .unwrap_or_default(),
                action["from"]
                    .as_str()
                    .filter(|f| !f.is_empty())
                    // (0.15.0-beta.23: was "its device". An empty "from" is a stream not playing into anything yet,
                    // as Chrome's new one when a video starts.)
                    .unwrap_or("nowhere yet (it was not playing into anything)")
            );
            if ok {
                self.checks.retain(|c| c.index != index as u32);
                self.checks.push(MoveCheck {
                    index: index as u32,
                    born: born
                        .iter()
                        .find(|(i, _)| *i == index)
                        .map(|(_, b)| *b)
                        .unwrap_or(0),
                    target: target.to_string(),
                    name: action["name"].as_str().unwrap_or("an app").to_string(),
                    at: Instant::now(),
                    tries: 0,
                });
            }
            let mut done = action.clone();
            done["ok"] = Value::from(ok);
            results.push(done);
        }
        let mut state = json!({});
        for k in ["history", "sent_to", "backoff", "recent"] {
            state[k] = plan[k].clone();
        }
        if !results.is_empty() {
            state = routing::record_moves(&state, &results, now);
        }
        self.routing_state = state;
    }

    /// OBS's Desktop Audio and voice apps' microphones (Settings › Set up your apps), and the apps recording now.
    /// See that the apps Sluice moved really play into their channel (0.15.0-beta.21). Setting the target is a request to
    /// WirePlumber, which does the linking; a stream caught before it played anywhere (Chrome's, when a video starts) was
    /// sometimes never linked, and stayed silent until the page was reloaded. Two seconds after a move: linked to its
    /// channel, done; linked somewhere else, that is said and left to the usual rules; linked to nothing, the target is set
    /// again, and if it still plays into nothing two seconds later Sluice links it to its channel itself.
    ///
    /// (0.16.0-beta.7) Linked somewhere else: said, and true is returned, so the rules run again at once. The rules skip a
    /// stream for the two seconds it is looked after here, and nothing made them run again afterwards, so one put back on
    /// Desktop in that time stayed there until something else changed. (The fight rule still leaves alone one moved back
    /// three times in ten seconds.)
    pub(super) fn check_moves(&mut self) -> bool {
        if self.checks.is_empty() {
            return false;
        }
        let mut again = false;
        let snap = self.control.snapshot();
        let mut keep = vec![];
        for mut c in std::mem::take(&mut self.checks) {
            if c.at.elapsed() < Duration::from_secs(2) {
                keep.push(c);
                continue;
            }
            if !still_there(&snap, c.index, c.born) {
                continue;
            }
            match move_state(&snap, c.index, &c.target) {
                MoveState::Gone | MoveState::Connected => {}
                MoveState::Elsewhere(nodes) => {
                    crate::note!(
                        "sluice: {} (stream {}) plays into {} instead of {}; moving it again",
                        c.name,
                        c.index,
                        nodes.join(", "),
                        c.target
                    );
                    again = true;
                }
                MoveState::Silent { outs, ins } if c.tries == 0 => {
                    let _ = (outs, ins);
                    crate::note!(
                        "sluice: {} (stream {}) plays into nothing two seconds after it was moved to {}; asking again",
                        c.name,
                        c.index,
                        c.target
                    );
                    let _ =
                        self.control
                            .set_metadata("default", c.index, "target.object", None, None);
                    let _ = self.control.set_metadata(
                        "default",
                        c.index,
                        "target.object",
                        None,
                        Some(c.target.clone()),
                    );
                    c.tries = 1;
                    c.at = Instant::now();
                    keep.push(c);
                }
                MoveState::Silent { outs, ins } => {
                    let pairs = pair_ports(&outs, &ins);
                    let made = pairs
                        .iter()
                        .filter(|(o, i)| matches!(self.control.link(*o, *i), Ok(Ok(()))))
                        .count();
                    crate::note!(
                        "sluice: {} (stream {}) still played into nothing; Sluice linked it to {} itself ({made} of {} links)",
                        c.name,
                        c.index,
                        c.target,
                        pairs.len()
                    );
                    if made == 0 && c.tries < 4 {
                        // (no ports yet: a stream that has not started; looked at again shortly)
                        c.tries += 1;
                        c.at = Instant::now();
                        keep.push(c);
                    }
                }
            }
        }
        self.checks = keep;
        again
    }

    pub(super) fn autoroute(&mut self, settings: &Settings) {
        let snap = self.control.snapshot();
        let recs = recordings(&snap);
        let desktop = settings
            .desktop()
            .map(|d| d.sink_name())
            .unwrap_or_default();
        let mic = settings.voice_mic();
        let mic_target = mic.map(|c| format!("{}_mic", c.solo_sink_name()));
        let mut parts: BTreeSet<String> = settings
            .mixes
            .iter()
            .filter(|m| m.id == STREAM)
            .filter_map(|m| m.sink_name().map(|n| format!("{n}_mic")))
            .collect();
        for c in settings.channels.iter().filter(|c| c.separate) {
            if Some(c.id.as_str()) != mic.map(|m| m.id.as_str()) {
                parts.insert(format!("{}_mic", c.solo_sink_name()));
            }
        }
        let raw: BTreeSet<String> = settings
            .channels
            .iter()
            .filter(|c| !c.devices.is_empty())
            .flat_map(|c| c.devices.iter())
            .map(|d| {
                if d.is_empty() {
                    self.real_source.clone().unwrap_or_default()
                } else {
                    d.clone()
                }
            })
            .filter(|d| !d.is_empty())
            .collect();
        let moves = plan_moves(
            &recs,
            &MovePlan {
                desktop_sink: &desktop,
                part_nodes: &parts,
                raw_mics: &raw,
                mic_target: mic_target.as_deref(),
                obs_auto: settings.obs_desktop_auto,
                voice_auto: settings.voice_mic_auto,
                skip: &settings.mic_auto_skip,
            },
        );
        let broadcast = settings
            .mixes
            .iter()
            .find(|m| m.id == STREAM)
            .and_then(|m| m.sink_name())
            .map(|n| format!("{n}_mic"))
            .unwrap_or_default();
        let obs_own = settings
            .channels
            .iter()
            .find(|c| {
                c.separate
                    && c.apps
                        .iter()
                        .any(|a| RECORDERS.contains(&a.to_lowercase().as_str()))
            })
            .map(|c| format!("{}_mic", c.solo_sink_name()));
        // (0.16.0-beta.8: your microphone is in Stream too, so OBS recording both has you twice; that was not said)
        let mut twice = parts.clone();
        twice.insert(MIC_FEED_SOURCE.to_string());
        // (0.16.0-beta.12: the devices by the names OBS shows; it said "sluice_solo_music_mic")
        let shown: Vec<(String, String)> = settings
            .channels
            .iter()
            .map(|c| (format!("{}_mic", c.solo_sink_name()), c.solo_description()))
            .chain(mic.map(|m| {
                let name = format!("Sluice: {} for OBS", m.label);
                (MIC_FEED_SOURCE.to_string(), name)
            }))
            .collect();
        let notices: Vec<String> = double_recording(&recs, &broadcast, &twice, obs_own.as_deref())
            .into_iter()
            .map(|n| {
                shown
                    .iter()
                    .fold(n, |n, (node, name)| n.replace(node.as_str(), name))
            })
            .collect();
        let mut done = vec![];
        // (0.16.0-beta.12) a recording that stays where it is (its program holds on to it) was asked to move twice a second
        // for as long as it lasted, with a line in the log and a message in the window each time: now three times, two
        // seconds apart, and it is told once
        let born: HashMap<u64, u64> = snap["nodes"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|n| Some((n["id"].as_u64()?, n["born"].as_u64().unwrap_or(0))))
            .collect();
        let key_of = |index: u32, target: &Option<String>| {
            (
                born.get(&(index as u64)).copied().unwrap_or(0),
                target.clone().unwrap_or_default(),
            )
        };
        // (one that went where it was asked to is no longer in the list, and starts anew if it is ever moved back)
        let wanted: BTreeSet<(u64, String)> =
            moves.iter().map(|(i, t, ..)| key_of(*i, t)).collect();
        self.asked_recordings.retain(|k, _| wanted.contains(k));
        for (index, target, kind, app, was) in moves {
            let key = key_of(index, &target);
            let asked = self.asked_recordings.get(&key).copied();
            if asked.is_some_and(|(n, at)| n >= 3 || at.elapsed() < Duration::from_secs(2)) {
                continue;
            }
            let times = asked.map_or(0, |(n, _)| n) + 1;
            self.asked_recordings.insert(key, (times, Instant::now()));
            let ok = self
                .control
                .set_metadata("default", index, "target.object", None, target.clone())
                .unwrap_or(false);
            if times == 3 {
                crate::note!("sluice: {app}'s recording stays on {was}; Sluice leaves it alone");
            }
            if ok && times == 1 {
                crate::note!(
                    "sluice: {app}'s recording ({kind}): {was} -> {}",
                    target.as_deref().unwrap_or("its own choice")
                );
                done.push((app, kind.to_string(), was));
            }
        }
        // (0.16.0-beta.15) what OBS records, written down as it changes: a report made with OBS closed could not say
        let obs: BTreeSet<String> = recs
            .iter()
            .filter(|r| r.is_recorder() && !r.source.is_empty())
            .map(|r| r.source.clone())
            .collect();
        if obs != self.obs_records.0 {
            self.obs_records = (obs, Instant::now(), false);
        } else if !self.obs_records.2 && self.obs_records.1.elapsed() > Duration::from_secs(2) {
            self.obs_records.2 = true;
            if !(self.obs_records.0.is_empty() && self.obs_said.is_empty()) {
                let list: Vec<&str> = self.obs_records.0.iter().map(String::as_str).collect();
                self.obs_said = list.join(", ");
                crate::note!(
                    "sluice: OBS records {}",
                    if list.is_empty() {
                        "nothing from Sluice any more"
                    } else {
                        self.obs_said.as_str()
                    }
                );
            }
        }
        if let Ok(mut l) = self.live.lock() {
            l.obs_mic = mic_target.as_ref().is_some_and(|m| {
                recs.iter()
                    .any(|r| r.is_recorder() && r.pinned && &r.source == m)
            });
            l.recordings = recs;
            l.moves_total += done.len() as u64;
            for n in notices.iter().filter(|n| !l.notices.contains(n)) {
                crate::note!("sluice: {n}");
            }
            l.notices = notices;
            l.moves.extend(done);
            let excess = l.moves.len().saturating_sub(20);
            l.moves.drain(..excess);
        }
    }

    pub(super) fn routed_streams(&self) -> Vec<(String, u32)> {
        self.control
            .metadata("default")
            .into_iter()
            .filter(|(s, k, _, v)| *s != 0 && k == "target.object" && ours(v))
            .map(|(s, _, _, v)| (v, s))
            .collect()
    }
}

#[cfg(test)]
mod recording_tests {
    use super::*;

    fn rec(index: u32, app: &str, source: &str) -> Recording {
        Recording {
            index,
            app: app.into(),
            names: [app.to_lowercase()].into_iter().collect(),
            source: source.into(),
            pinned: false,
        }
    }

    #[test]
    fn obs_recording_broadcast_and_a_channel_is_said_once_and_its_own_channel_too() {
        let parts: BTreeSet<String> = [
            "sluice_stream_mic",
            "sluice_solo_game_mic",
            "sluice_solo_obs_mic",
        ]
        .iter()
        .map(|s| s.to_string())
        .collect();
        let recs = vec![
            rec(1, "OBS", "sluice_stream_mic"),
            rec(2, "OBS", "sluice_solo_game_mic"),
        ];
        let said = double_recording(
            &recs,
            "sluice_stream_mic",
            &parts,
            Some("sluice_solo_obs_mic"),
        );
        assert_eq!(said.len(), 1, "{said:?}");
        assert!(said[0].contains("sluice_solo_game_mic") && said[0].contains("twice"));
        let recs = vec![rec(1, "OBS", "sluice_solo_obs_mic")];
        let said = double_recording(
            &recs,
            "sluice_stream_mic",
            &parts,
            Some("sluice_solo_obs_mic"),
        );
        assert!(
            said.len() == 1 && said[0].contains("hear itself"),
            "{said:?}"
        );
        // Broadcast alone, or channels alone, is fine
        assert!(double_recording(
            &[rec(1, "OBS", "sluice_stream_mic")],
            "sluice_stream_mic",
            &parts,
            None
        )
        .is_empty());
        assert!(double_recording(
            &[rec(1, "OBS", "sluice_solo_game_mic")],
            "sluice_stream_mic",
            &parts,
            None
        )
        .is_empty());
    }

    #[test]
    fn undo_gives_a_voice_app_its_own_microphone_back() {
        let raw: BTreeSet<String> = ["alsa_input.mic".to_string()].into_iter().collect();
        let parts = BTreeSet::new();
        let on_sluice = vec![rec(5, "Discord", "sluice_solo_mic_mic")];
        let back = plan_moves(
            &on_sluice,
            &MovePlan {
                desktop_sink: "sluice_desktop",
                part_nodes: &parts,
                raw_mics: &raw,
                mic_target: Some("sluice_solo_mic_mic"),
                obs_auto: true,
                voice_auto: true,
                skip: &["discord".to_string()],
            },
        );
        assert_eq!(
            back,
            vec![(
                5,
                None,
                "mic-back",
                "Discord".to_string(),
                "sluice_solo_mic_mic".to_string()
            )]
        );
        // not skipped: left on Sluice: Mic
        assert!(plan_moves(
            &on_sluice,
            &MovePlan {
                desktop_sink: "sluice_desktop",
                part_nodes: &parts,
                raw_mics: &raw,
                mic_target: Some("sluice_solo_mic_mic"),
                obs_auto: true,
                voice_auto: true,
                skip: &[]
            }
        )
        .is_empty());
    }
}

#[cfg(test)]
mod move_check_tests {
    use super::*;

    fn graph(links: Value) -> Value {
        json!({
            "nodes": [{"id": 70, "node.name": "Chrome"}, {"id": 50, "node.name": "sluice_ch_browser"}, {"id": 51, "node.name": "sluice_desktop"}],
            "ports": [
                {"id": 701, "node": 70, "port.direction": "out", "audio.channel": "FL"},
                {"id": 702, "node": 70, "port.direction": "out", "audio.channel": "FR"},
                {"id": 501, "node": 50, "port.direction": "in", "audio.channel": "FL"},
                {"id": 502, "node": 50, "port.direction": "in", "audio.channel": "FR"},
                {"id": 503, "node": 50, "port.direction": "out", "audio.channel": "FL", "port.monitor": "true"}
            ],
            "links": links,
        })
    }

    #[test]
    fn a_moved_stream_is_connected_elsewhere_silent_or_gone() {
        let into =
            |n: u32| json!([{"out_node": 70, "in_node": n, "out_port": 701, "in_port": 501}]);
        assert_eq!(
            move_state(&graph(into(50)), 70, "sluice_ch_browser"),
            MoveState::Connected
        );
        assert_eq!(
            move_state(&graph(into(51)), 70, "sluice_ch_browser"),
            MoveState::Elsewhere(vec!["sluice_desktop".into()])
        );
        assert_eq!(
            move_state(&graph(json!([])), 99, "sluice_ch_browser"),
            MoveState::Gone
        );
        let MoveState::Silent { outs, ins } =
            move_state(&graph(json!([])), 70, "sluice_ch_browser")
        else {
            panic!("a stream linked to nothing is silent");
        };
        // (the target's monitor port is not an input)
        assert_eq!(ins, vec![(501, "FL".to_string()), (502, "FR".to_string())]);
        assert_eq!(pair_ports(&outs, &ins), vec![(701, 501), (702, 502)]);
    }

    /// (0.16.0-beta.11) an app that closed just after it was moved, and what took its number
    #[test]
    fn a_number_given_to_something_else_is_not_the_app_that_was_moved() {
        let snap = |class: &str, born: u64| json!({"nodes": [{"id": 210, "node.name": "pw-record", "media.class": class, "born": born}]});
        assert!(still_there(&snap(APP_STREAM, 7), 210, 7));
        // OBS's recording, or another app's sound, with the number the app had
        assert!(!still_there(&snap("Stream/Input/Audio", 8), 210, 7));
        assert!(!still_there(&snap(APP_STREAM, 8), 210, 7));
        assert!(!still_there(&json!({"nodes": []}), 210, 7));
    }

    #[test]
    fn a_mono_stream_goes_to_both_sides() {
        let ins = vec![(501, "FL".to_string()), (502, "FR".to_string())];
        assert_eq!(
            pair_ports(&[(701, "MONO".into())], &ins),
            vec![(701, 501), (701, 502)]
        );
        assert_eq!(pair_ports(&[], &ins), vec![]);
    }

    #[test]
    fn a_library_name_is_not_shown_as_the_program() {
        assert!(super::generic_stream_name("WEBRTC VoiceEngine"));
        assert!(super::generic_stream_name("Chromium"));
        assert!(!super::generic_stream_name("Spotify"));
        assert!(!super::generic_stream_name("Firefox"));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// (0.16.0-beta.7) a game that opens its sound again gets the same number: the new stream is moved at once, and its
    /// moves are not counted with the old one's
    #[test]
    fn a_new_stream_with_an_old_number_starts_afresh() {
        let check = |index, born| MoveCheck {
            index,
            born,
            target: "sluice_ch_game".into(),
            name: "game".into(),
            at: Instant::now(),
            tries: 0,
        };
        let mut known: HashMap<u64, u64> = [(439, 10), (50, 11)].into();
        let mut checks = vec![check(439, 10), check(50, 11)];
        let mut state = json!({"history": {"439": [1.0, 2.0], "50": [3.0]}, "sent_to": {"439": "a", "50": "b"},
            "backoff": [[439, "x", "y", 9.0], [50, "x", "y", 9.0]], "recent": []});
        let now = [(439, 20), (50, 11)];
        forget_reused(&mut known, &mut checks, &mut state, &now);
        assert_eq!(checks.iter().map(|c| c.index).collect::<Vec<_>>(), [50]);
        assert_eq!(state["history"], json!({"50": [3.0]}));
        assert_eq!(state["sent_to"], json!({"50": "b"}));
        assert_eq!(state["backoff"], json!([[50, "x", "y", 9.0]]));
        // closed while nobody looked, then a new one: the old move's check goes too
        let mut known = HashMap::new();
        let mut checks = vec![check(439, 10)];
        forget_reused(&mut known, &mut checks, &mut state, &[(439, 30)]);
        assert!(checks.is_empty());
    }
}
