// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0-beta.15: app routing, in the service: which channel each playing app belongs to, where its sound should go,
//! when to move it and when to leave it alone (something else keeps moving it back), and which ports to link.
//!
//! The decisions are pure: the state they need (the moves made lately, the pauses, the apps heard outside every channel)
//! comes in and the new state goes out with the moves to make, so the window keeps it where everything else can read it.
//! The moves themselves are made by the audio system (PipeWire); ``record_moves`` is told how each went.

use serde_json::{json, Map, Value};
use std::collections::{BTreeSet, HashMap};

pub const UNASSIGNED_MEMORY: f64 = 15.0 * 60.0;
pub const UNASSIGNED_KEEP: usize = 12;
pub const MOVE_RETRY_SECONDS: f64 = 5.0;
pub const FIGHT_MOVES: usize = 3;
pub const FIGHT_WINDOW: f64 = 10.0;
pub const FIGHT_PAUSE: f64 = 60.0;

/// Link two port lists left to right. A mono side feeds (or is fed by) both channels.
pub fn connect(outs: &[String], ins: &[String]) -> BTreeSet<(String, String)> {
    let mut links = BTreeSet::new();
    if outs.is_empty() || ins.is_empty() {
        return links;
    }
    let outs: Vec<String> = if outs.len() == 1 && ins.len() >= 2 {
        vec![outs[0].clone(), outs[0].clone()]
    } else {
        outs.to_vec()
    };
    let ins: Vec<String> = if ins.len() == 1 && outs.len() >= 2 {
        vec![ins[0].clone(), ins[0].clone()]
    } else {
        ins.to_vec()
    };
    for (o, i) in outs.iter().zip(ins.iter()) {
        links.insert((o.clone(), i.clone()));
    }
    links
}

fn strings(v: Option<&Value>) -> Vec<String> {
    v.and_then(|x| x.as_array())
        .map(|a| {
            a.iter()
                .filter_map(|s| s.as_str().map(str::to_string))
                .collect()
        })
        .unwrap_or_default()
}

fn ports(table: &Map<String, Value>, node: &str) -> Vec<String> {
    strings(table.get(node))
}

/// The links that should exist, and whether some port was not there yet. ``plan``: ``{"outputs": {node: [ports]},
/// "inputs": {node: [ports]}, "channels": [{"sink", "sources", "in_ports"}], "mixes": [{"node", "out_ports"}],
/// "feeds": [{"node", "out_ports", "required"}]}`` (a mix's node null: no output chosen).
pub fn desired_links(plan: &Value) -> (BTreeSet<(String, String)>, bool) {
    let empty = Map::new();
    let outputs = plan
        .get("outputs")
        .and_then(|x| x.as_object())
        .unwrap_or(&empty);
    let inputs = plan
        .get("inputs")
        .and_then(|x| x.as_object())
        .unwrap_or(&empty);
    let mut links = BTreeSet::new();
    let mut missing = false;
    for channel in plan
        .get("channels")
        .and_then(|x| x.as_array())
        .into_iter()
        .flatten()
    {
        let sink = channel.get("sink").and_then(|x| x.as_str()).unwrap_or("");
        let in_ports = strings(channel.get("in_ports"));
        for node in strings(channel.get("sources")) {
            let outs = ports(outputs, &node);
            if !outs.is_empty() {
                links.extend(connect(&outs, &in_ports));
            } else if node == sink {
                missing = true;
            }
        }
    }
    for mix in plan
        .get("mixes")
        .and_then(|x| x.as_array())
        .into_iter()
        .flatten()
    {
        let Some(node) = mix.get("node").and_then(|x| x.as_str()) else {
            continue;
        };
        let ins = ports(inputs, node);
        if ins.is_empty() {
            missing = true;
        } else {
            links.extend(connect(&strings(mix.get("out_ports")), &ins));
        }
    }
    for feed in plan
        .get("feeds")
        .and_then(|x| x.as_array())
        .into_iter()
        .flatten()
    {
        let node = feed.get("node").and_then(|x| x.as_str()).unwrap_or("");
        let ins = ports(inputs, node);
        if !ins.is_empty() {
            links.extend(connect(&strings(feed.get("out_ports")), &ins));
        } else if feed
            .get("required")
            .and_then(|x| x.as_bool())
            .unwrap_or(false)
        {
            missing = true;
        }
    }
    (links, missing)
}

// --------------------------------------------------------------------------------------------- where apps go
/// An app a channel remembers, with every name that means the same program
type App = (String, Vec<String>);

pub struct World {
    prefix: String,
    default_sink: String,
    desktop_sink: Option<String>,
    virtual_sinks: Vec<String>,
    /// per channel: its sink, then for each app: the app and every name that means the same program
    channels: Vec<(String, Vec<App>)>,
}

/// A program that runs other people's games, so its name says nothing about which one plays (0.16.0-beta.15): Wine's
/// loader and Godot.
pub fn engine_name(name: &str) -> bool {
    let n = name.to_lowercase();
    matches!(
        n.as_str(),
        "wine" | "wine64" | "wine-preloader" | "wine64-preloader" | "godot"
    ) || n.strip_prefix("godot").is_some_and(|r| {
        r.starts_with(|c: char| !c.is_ascii_alphabetic()) || r.starts_with("engine")
    })
}

impl World {
    pub fn from_json(v: &Value) -> World {
        let channels = v
            .get("channels")
            .and_then(|x| x.as_array())
            .into_iter()
            .flatten()
            .map(|c| {
                let sink = c
                    .get("sink")
                    .and_then(|x| x.as_str())
                    .unwrap_or("")
                    .to_string();
                let apps = c
                    .get("apps")
                    .and_then(|x| x.as_array())
                    .into_iter()
                    .flatten()
                    .filter_map(|a| {
                        let pair = a.as_array()?;
                        Some((pair.first()?.as_str()?.to_string(), strings(pair.get(1))))
                    })
                    .collect();
                (sink, apps)
            })
            .collect();
        World {
            prefix: v
                .get("prefix")
                .and_then(|x| x.as_str())
                .unwrap_or("sluice_")
                .to_string(),
            default_sink: v
                .get("default_sink")
                .and_then(|x| x.as_str())
                .unwrap_or("")
                .to_string(),
            desktop_sink: v
                .get("desktop_sink")
                .and_then(|x| x.as_str())
                .map(str::to_string),
            virtual_sinks: strings(v.get("virtual_sinks")),
            channels,
        }
    }

    /// The channel (its place in the list) a program known by these names belongs to.
    pub fn channel_for(&self, names: &[String]) -> Option<usize> {
        let by = |names: &[String]| {
            self.channels.iter().position(|(_, apps)| {
                apps.iter().any(|(app, same)| {
                    names.contains(app) || same.iter().any(|n| names.contains(n))
                })
            })
        };
        // (0.16.0-beta.15: by its own names first. "godot" on System took every game made with Godot along, also one that
        // you put on Game under its own name.)
        let own: Vec<String> = names.iter().filter(|n| !engine_name(n)).cloned().collect();
        by(&own).or_else(|| by(names))
    }

    /// An output another program made for its own use (Discord's screen share): an app there is left alone.
    pub fn someone_elses(&self, sink: &str) -> bool {
        if sink.is_empty() || sink.starts_with(&self.prefix) || sink == self.default_sink {
            return false;
        }
        self.virtual_sinks.iter().any(|v| v == sink)
    }

    /// Sluice's own outputs no app should play into (what OBS records), not the channels' inputs.
    pub fn internal(&self, sink: &str) -> bool {
        sink.starts_with(&self.prefix) && !sink.starts_with(&format!("{}ch_", self.prefix))
    }

    pub fn target(&self, names: &[String], sink: &str) -> Option<String> {
        if self.someone_elses(sink) {
            return None;
        }
        if let Some(i) = self.channel_for(names) {
            return Some(self.channels[i].0.clone());
        }
        if let Some(desktop) = &self.desktop_sink {
            return Some(desktop.clone());
        }
        if sink.starts_with(&format!("{}ch_", self.prefix)) || self.internal(sink) {
            let d = &self.default_sink;
            if !d.is_empty() && !d.starts_with(&self.prefix) {
                return Some(d.clone());
            }
        }
        None
    }
}

fn f(v: &Value) -> f64 {
    v.as_f64().unwrap_or(0.0)
}

/// One pass of the rules: ``state`` is ``{"history": {index: [times]}, "sent_to": {index: sink}, "backoff": [[index,
/// sink, target, until]], "recent": [[key, name, seen]]}``; ``streams``: ``[{"index", "key", "name", "sink", "names"}]``.
/// Returns the new state, each stream's channel (or null) and target (or null), and the actions: ``{"do": "move", ...}``
/// to make now, ``{"do": "fight", ...}`` for an app something keeps moving back (left alone for a minute).
pub fn plan(world: &World, state: &Value, streams: &[Value], now: f64) -> Value {
    let mut history: HashMap<i64, Vec<f64>> = HashMap::new();
    let mut history_order: Vec<i64> = Vec::new();
    for (k, v) in state
        .get("history")
        .and_then(|x| x.as_object())
        .into_iter()
        .flatten()
    {
        if let Ok(i) = k.parse::<i64>() {
            history.insert(
                i,
                v.as_array()
                    .map(|a| a.iter().map(f).collect())
                    .unwrap_or_default(),
            );
            history_order.push(i);
        }
    }
    let mut sent_to: Vec<(i64, String)> = state
        .get("sent_to")
        .and_then(|x| x.as_object())
        .into_iter()
        .flatten()
        .filter_map(|(k, v)| Some((k.parse::<i64>().ok()?, v.as_str()?.to_string())))
        .collect();
    let mut backoff: Vec<(i64, String, String, f64)> = state
        .get("backoff")
        .and_then(|x| x.as_array())
        .into_iter()
        .flatten()
        .filter_map(|e| {
            let a = e.as_array()?;
            Some((
                a.first()?.as_i64()?,
                a.get(1)?.as_str()?.to_string(),
                a.get(2)?.as_str()?.to_string(),
                f(a.get(3)?),
            ))
        })
        .collect();
    let mut recent: Vec<(String, String, f64)> = state
        .get("recent")
        .and_then(|x| x.as_array())
        .into_iter()
        .flatten()
        .filter_map(|e| {
            let a = e.as_array()?;
            Some((
                a.first()?.as_str()?.to_string(),
                a.get(1)?.as_str()?.to_string(),
                f(a.get(2)?),
            ))
        })
        .collect();

    struct S {
        index: i64,
        key: String,
        name: String,
        sink: String,
        channel: Option<usize>,
        target: Option<String>,
    }
    let parsed: Vec<S> = streams
        .iter()
        .map(|s| {
            let names = strings(s.get("names"));
            let sink = s
                .get("sink")
                .and_then(|x| x.as_str())
                .unwrap_or("")
                .to_string();
            S {
                index: s.get("index").and_then(|x| x.as_i64()).unwrap_or(-1),
                key: s
                    .get("key")
                    .and_then(|x| x.as_str())
                    .unwrap_or("")
                    .to_string(),
                name: s
                    .get("name")
                    .and_then(|x| x.as_str())
                    .unwrap_or("")
                    .to_string(),
                channel: world.channel_for(&names),
                target: world.target(&names, &sink),
                sink,
            }
        })
        .collect();

    // apps heard outside every channel (offered in Playing now for a while)
    for s in &parsed {
        if s.channel.is_none() && !s.sink.starts_with(&world.prefix) {
            match recent.iter_mut().find(|r| r.0 == s.key) {
                Some(r) => {
                    r.1 = s.name.clone();
                    r.2 = now;
                }
                None => recent.push((s.key.clone(), s.name.clone(), now)),
            }
        }
    }
    recent.retain(|r| now - r.2 <= UNASSIGNED_MEMORY);
    if recent.len() > UNASSIGNED_KEEP {
        // (the ones heard longest ago go: 0.16.0-beta.14, it was the ones first heard, playing now or not)
        recent.sort_by(|a, b| a.2.total_cmp(&b.2));
        recent.drain(..recent.len() - UNASSIGNED_KEEP);
    }
    let live: Vec<i64> = parsed.iter().map(|s| s.index).collect();
    history_order.retain(|i| live.contains(i));
    history.retain(|i, _| live.contains(i));
    sent_to.retain(|(i, _)| live.contains(i));
    let on: Vec<(i64, &str)> = parsed.iter().map(|s| (s.index, s.sink.as_str())).collect();
    backoff
        .retain(|(i, _from, target, until)| on.contains(&(*i, target.as_str())) || *until >= now);

    let mut actions = Vec::new();
    for s in &parsed {
        let Some(target) = &s.target else { continue };
        if s.sink == *target {
            continue;
        }
        if backoff.iter().any(|(i, from, t, until)| {
            *i == s.index && *from == s.sink && t == target && *until > now
        }) {
            continue;
        }
        let moved_back = sent_to.iter().any(|(i, t)| *i == s.index && t == target);
        let recent_moves: Vec<f64> = if moved_back {
            history
                .get(&s.index)
                .map(|h| {
                    h.iter()
                        .copied()
                        .filter(|t| now - t < FIGHT_WINDOW)
                        .collect()
                })
                .unwrap_or_default()
        } else {
            vec![]
        };
        if recent_moves.len() >= FIGHT_MOVES {
            backoff.retain(|(i, from, t, _)| !(*i == s.index && *from == s.sink && t == target));
            backoff.push((s.index, s.sink.clone(), target.clone(), now + FIGHT_PAUSE));
            if !history_order.contains(&s.index) {
                history_order.push(s.index);
            }
            history.insert(s.index, vec![]);
            actions.push(json!({"do": "fight", "index": s.index, "name": s.name}));
            continue;
        }
        // (the moves counted for this app go with the action: a move that works stores them with its own time added; one
        // that fails leaves the remembered list as it was)
        actions.push(json!({
            "do": "move", "index": s.index, "name": s.name, "from": s.sink, "target": target,
            "internal_from": world.internal(&s.sink), "history": recent_moves,
        }));
    }
    let mut out_history = Map::new();
    for i in &history_order {
        if let Some(h) = history.get(i) {
            out_history.insert(i.to_string(), json!(h));
        }
    }
    let mut out_sent = Map::new();
    for (i, t) in &sent_to {
        out_sent.insert(i.to_string(), json!(t));
    }
    json!({
        "history": out_history,
        "sent_to": out_sent,
        "backoff": backoff.iter().map(|(i, a, b, u)| json!([i, a, b, u])).collect::<Vec<_>>(),
        "recent": recent.iter().map(|(k, n, t)| json!([k, n, t])).collect::<Vec<_>>(),
        "streams": parsed.iter().map(|s| json!({"index": s.index, "channel": s.channel, "target": s.target})).collect::<Vec<_>>(),
        "actions": actions,
    })
}

/// After the moves: ``results`` is ``[{"index", "from", "target", "ok", "still_there"}]``. A move that worked is
/// remembered (a quick move back by something else is a fight); one that failed waits five seconds before it is tried
/// again.
pub fn record_moves(state: &Value, results: &[Value], now: f64) -> Value {
    let mut out = state.clone();
    for r in results {
        let index = r.get("index").and_then(|x| x.as_i64()).unwrap_or(-1);
        let from = r.get("from").and_then(|x| x.as_str()).unwrap_or("");
        let target = r.get("target").and_then(|x| x.as_str()).unwrap_or("");
        if r.get("ok").and_then(|x| x.as_bool()).unwrap_or(false) {
            let key = index.to_string();
            let mut moves: Vec<Value> = r
                .get("history")
                .and_then(|x| x.as_array())
                .cloned()
                .unwrap_or_default();
            moves.push(json!(now));
            if let Some(h) = out["history"].as_object_mut() {
                h.insert(key.clone(), Value::Array(moves));
            }
            if let Some(s) = out["sent_to"].as_object_mut() {
                s.insert(key, json!(target));
            }
        } else if let Some(b) = out["backoff"].as_array_mut() {
            b.retain(|e| {
                !(e[0].as_i64() == Some(index) && e[1] == json!(from) && e[2] == json!(target))
            });
            b.push(json!([index, from, target, now + MOVE_RETRY_SECONDS]));
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    fn world() -> World {
        World::from_json(&json!({
            "prefix": "sluice_", "default_sink": "speakers", "desktop_sink": "sluice_desktop",
            "virtual_sinks": ["discord_capture"],
            "channels": [{"sink": "sluice_ch_music", "apps": [["spotify", ["spotify", "Spotify"]]]}],
        }))
    }

    /// (0.16.0-beta.15) every game made with Godot was on the channel that "godot" is on, whatever its own name was put on
    #[test]
    fn a_game_goes_by_its_own_name_before_the_program_that_runs_it() {
        let w = World::from_json(&json!({"channels": [
            {"sink": "sluice_ch_system", "apps": [["godot", ["godot"]]]},
            {"sink": "sluice_ch_game", "apps": [["block builder", ["block builder"]]]}]}));
        let names = |l: &[&str]| l.iter().map(|x| x.to_string()).collect::<Vec<_>>();
        assert_eq!(w.channel_for(&names(&["godot", "block builder"])), Some(1));
        assert_eq!(w.channel_for(&names(&["godot", "another game"])), Some(0));
        for n in [
            "wine64-preloader",
            "godot",
            "Godot_v4.5-stable_linux.x86_64",
            "godot4",
        ] {
            assert!(engine_name(n), "{n}");
        }
        for n in ["winecfg.exe", "godothello", "spotify", "block builder"] {
            assert!(!engine_name(n), "{n}");
        }
    }

    #[test]
    fn ports_are_paired_and_mono_feeds_both() {
        let s = |v: &[&str]| v.iter().map(|x| x.to_string()).collect::<Vec<_>>();
        assert_eq!(connect(&s(&["m"]), &s(&["l", "r"])).len(), 2);
        assert_eq!(connect(&s(&["a", "b"]), &s(&["x"])).len(), 2);
        assert!(connect(&s(&[]), &s(&["x"])).is_empty());
    }

    #[test]
    fn apps_go_to_their_channel_or_desktop_and_others_outputs_are_left() {
        let w = world();
        assert_eq!(
            w.target(&["Spotify".into()], "speakers").as_deref(),
            Some("sluice_ch_music")
        );
        assert_eq!(
            w.target(&["firefox".into()], "speakers").as_deref(),
            Some("sluice_desktop")
        );
        assert_eq!(w.target(&["chrome".into()], "discord_capture"), None);
    }

    #[test]
    fn a_fight_pauses_the_app_for_a_minute() {
        let w = world();
        let mut state = json!({"history": {}, "sent_to": {}, "backoff": [], "recent": []});
        let stream = json!({"index": 5, "key": "spotify", "name": "Spotify", "sink": "speakers", "names": ["spotify"]});
        for n in 0..3 {
            let now = n as f64;
            let out = plan(&w, &state, std::slice::from_ref(&stream), now);
            assert_eq!(out["actions"][0]["do"], json!("move"));
            let a = &out["actions"][0];
            let result = json!({"index": 5, "from": a["from"], "target": a["target"], "history": a["history"], "ok": true});
            state = record_moves(&out, &[result], now);
        }
        let out = plan(&w, &state, &[stream], 3.0);
        assert_eq!(out["actions"][0]["do"], json!("fight"));
        assert_eq!(out["backoff"][0][3], json!(63.0));
    }
}
