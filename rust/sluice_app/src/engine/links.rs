// SPDX-License-Identifier: GPL-3.0-or-later
//! Links: which ports Sluice wants linked to which, and making PipeWire's links match.
//! (A part of engine.rs, in a file of its own since 0.15.0-beta.22.)

use super::*;

impl Engine {
    pub(super) fn resolve(&self, device: Option<&str>, kind: &str) -> Option<String> {
        match device {
            None => None,
            Some("") => {
                if kind == "sink" {
                    self.real_sink.clone()
                } else {
                    self.real_source.clone()
                }
            }
            Some(name) => Some(name.to_string()),
        }
    }

    pub(super) fn mix_sink(&self, mix: &Mix) -> Option<String> {
        if mix.id == STREAM {
            return mix.sink_name().map(|n| format!("{n}_mic"));
        }
        self.resolve(Some(mix.device.as_deref().unwrap_or("")), "sink")
    }

    /// The links that should exist, by port name, from the service's routing rules.
    pub(super) fn desired(
        &self,
        settings: &Settings,
        snap: &Value,
    ) -> (BTreeSet<(String, String)>, bool) {
        let nodes: HashMap<u64, String> = snap["nodes"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|n| Some((n["id"].as_u64()?, n.get("node.name")?.as_str()?.to_string())))
            .collect();
        let mut outs: BTreeMap<String, Vec<String>> = BTreeMap::new();
        let mut ins: BTreeMap<String, Vec<String>> = BTreeMap::new();
        for p in snap["ports"].as_array().into_iter().flatten() {
            let (Some(node), Some(name)) = (
                p["node"].as_u64().and_then(|n| nodes.get(&n)),
                p.get("port.name").and_then(Value::as_str),
            ) else {
                continue;
            };
            if p.get("port.monitor").and_then(Value::as_str) == Some("true") {
                // a sink's monitor ports: what plays into it, as an output of the sink's node
                outs.entry(node.clone())
                    .or_default()
                    .push(format!("{node}:{name}"));
                continue;
            }
            match p.get("port.direction").and_then(Value::as_str) {
                Some("out") => outs
                    .entry(node.clone())
                    .or_default()
                    .push(format!("{node}:{name}")),
                Some("in") => ins
                    .entry(node.clone())
                    .or_default()
                    .push(format!("{node}:{name}")),
                _ => {}
            }
        }
        for list in outs.values_mut().chain(ins.values_mut()) {
            list.sort();
        }
        let output_nodes: Vec<String> = settings
            .mixes
            .iter()
            .filter_map(|m| self.mix_sink(m))
            .chain(
                settings
                    .channels
                    .iter()
                    .filter(|c| c.separate)
                    .map(|c| format!("{}_mic", c.solo_sink_name())),
            )
            .chain([MIC_FEED_SOURCE.to_string()])
            .collect();
        let mut channels = Vec::new();
        for c in &settings.channels {
            let mut sources = vec![c.sink_name()];
            for d in &c.devices {
                let Some(mut name) = self.resolve(Some(d), "source") else {
                    continue;
                };
                if let Some(base) = name.strip_suffix(".monitor") {
                    if output_nodes.iter().any(|o| o == base) {
                        continue; // a monitor of Sluice's own output would loop
                    }
                    name = base.to_string();
                }
                sources.push(name);
            }
            channels.push(json!({"sink": c.sink_name(), "sources": sources,
                "in_ports": [format!("{CLIENT}:in_{}_L", c.id), format!("{CLIENT}:in_{}_R", c.id)]}));
        }
        let mixes: Vec<Value> = settings
            .mixes
            .iter()
            .map(|m| {
                // while "hear my stream" is on, the Listen output plays the Broadcast mix instead of the Listen mix
                let source = if m.id == MONITOR && settings.hear_broadcast { STREAM } else { m.id.as_str() };
                json!({"node": self.mix_sink(m),
                       "out_ports": [format!("{CLIENT}:out_{source}_L"), format!("{CLIENT}:out_{source}_R")]})
            })
            .collect();
        let mut feeds = vec![json!({"node": FEED_SINK,
            "out_ports": [format!("{CLIENT}:out_{FEED}_L"), format!("{CLIENT}:out_{FEED}_R")], "required": false})];
        if settings.voice_mic().is_some() {
            feeds.push(json!({"node": MIC_FEED_SOURCE,
                "out_ports": [format!("{CLIENT}:out_{MIC_FEED}_L"), format!("{CLIENT}:out_{MIC_FEED}_R")], "required": false}));
        }
        for c in settings.channels.iter().filter(|c| c.separate) {
            feeds.push(json!({"node": format!("{}_mic", c.solo_sink_name()),
                "out_ports": [format!("{CLIENT}:out_solo_{}_L", c.id), format!("{CLIENT}:out_solo_{}_R", c.id)],
                "required": true}));
        }
        // the sinks' input ports: a virtual source made from a null sink takes its sound on its input ports
        let plan = json!({"outputs": outs, "inputs": ins, "channels": channels, "mixes": mixes, "feeds": feeds});
        routing::desired_links(&plan)
    }

    pub(super) fn relink(&mut self, settings: &Settings) {
        let snap = self.control.snapshot();
        self.list_devices(&snap);
        self.generation = snap["generation"].as_u64().unwrap_or(0);
        let (wanted, _missing) = self.desired(settings, &snap);
        // port name -> id
        let nodes: HashMap<u64, String> = snap["nodes"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|n| Some((n["id"].as_u64()?, n.get("node.name")?.as_str()?.to_string())))
            .collect();
        let mut ids: HashMap<String, u32> = HashMap::new();
        for p in snap["ports"].as_array().into_iter().flatten() {
            if let (Some(node), Some(name), Some(id)) = (
                p["node"].as_u64().and_then(|n| nodes.get(&n)),
                p.get("port.name").and_then(Value::as_str),
                p["id"].as_u64(),
            ) {
                ids.insert(format!("{node}:{name}"), id as u32);
            }
        }
        let existing: BTreeSet<(u32, u32)> = snap["links"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|l| {
                Some((
                    l["out_port"].as_u64()? as u32,
                    l["in_port"].as_u64()? as u32,
                ))
            })
            .collect();
        let wanted_ids: BTreeSet<(u32, u32)> = wanted
            .iter()
            .filter_map(|(o, i)| Some((*ids.get(o)?, *ids.get(i)?)))
            .collect();
        for &(o, i) in wanted_ids.difference(&existing) {
            match self.control.link(o, i) {
                Ok(Ok(())) => {}
                Ok(Err(e)) | Err(sluice_dsp::pw_control::ControlError::Closed(e)) => {
                    error(&self.live, format!("Could not link two ports: {e}"))
                }
                Err(_) => {}
            }
        }
        let stale: Vec<(u32, u32)> = self.links.difference(&wanted_ids).copied().collect();
        let added = wanted_ids.difference(&self.links).count();
        if added > 0 || !stale.is_empty() {
            // (0.15.0-beta.23) once Sluice has started, which of your devices came or went: a report showed 32 links,
            // then 38 a second later, and could not say why (the microphone and output appeared a moment after Sluice)
            let port_of: HashMap<u32, &str> = ids.iter().map(|(k, v)| (*v, k.as_str())).collect();
            let yours = |set: &mut dyn Iterator<Item = &(u32, u32)>| {
                let mut nodes: BTreeSet<String> = BTreeSet::new();
                for (o, i) in set {
                    for p in [o, i] {
                        if let Some(node) = port_of
                            .get(p)
                            .and_then(|n| n.rsplit_once(':'))
                            .map(|(n, _)| n)
                        {
                            if !node.starts_with("sluice") {
                                nodes.insert(node.to_string());
                            }
                        }
                    }
                }
                nodes.into_iter().collect::<Vec<_>>().join(", ")
            };
            let came = if self.links.is_empty() {
                String::new()
            } else {
                yours(&mut wanted_ids.difference(&self.links))
            };
            crate::note!(
                "sluice: links changed: {} wanted (+{added}, -{}){}",
                wanted_ids.len(),
                stale.len(),
                if came.is_empty() {
                    String::new()
                } else {
                    format!("; now linked: {came}")
                }
            );
        }
        for (o, i) in stale {
            let _ = self.control.unlink(o, i);
        }
        self.links = wanted_ids;
    }

    /// Your real outputs and inputs, for the window's device menus (Sluice's own are left out).
    pub(super) fn list_devices(&self, snap: &Value) {
        let mut sinks = Vec::new();
        let mut sources = Vec::new();
        for n in snap["nodes"].as_array().into_iter().flatten() {
            let name = n.get("node.name").and_then(Value::as_str).unwrap_or("");
            if name.is_empty() || ours(name) || name == CLIENT {
                continue;
            }
            let description = n
                .get("node.description")
                .or_else(|| n.get("node.nick"))
                .and_then(Value::as_str)
                .unwrap_or(name)
                .to_string();
            match n.get("media.class").and_then(Value::as_str).unwrap_or("") {
                SINK_CLASS => {
                    sources.push((
                        format!("{name}.monitor"),
                        format!("What {description} plays"),
                    ));
                    sinks.push((name.to_string(), description));
                }
                "Audio/Source" | SOURCE_CLASS => sources.push((name.to_string(), description)),
                _ => {}
            }
        }
        sinks.sort_by(|a, b| a.1.cmp(&b.1));
        sources.sort_by(|a, b| {
            (a.0.ends_with(".monitor"), &a.1).cmp(&(b.0.ends_with(".monitor"), &b.1))
        });
        if let Ok(mut l) = self.live.lock() {
            l.sinks = sinks;
            l.sources = sources;
        }
    }

    /// Ports PipeWire never gives a buffer for, though they are linked: a link made while a port was still being set up can
    /// stay like that, silent, for good (seen in about one start in four against a fresh PipeWire). A linked port with no
    /// buffer in every block for two looks in a row has its links made again.
    pub(super) fn heal_silent_inputs(&mut self, settings: &Settings) {
        let blocks = self.node.block_count();
        let now = self.node.missing_by_input();
        let (b0, before) = std::mem::replace(&mut self.missing_seen, (blocks, now.clone()));
        if blocks < b0 + 10 {
            return;
        }
        let mut broken = Vec::new();
        for (key, count) in &now {
            let delta = count.saturating_sub(before.get(key).copied().unwrap_or(*count));
            let looks = self.silent_looks.entry(key.clone()).or_default();
            if delta >= (blocks - b0) * 9 / 10 {
                *looks += 1;
            } else {
                *looks = 0;
            }
            if *looks >= 2 {
                *looks = 0;
                broken.push(key.clone());
            }
        }
        if broken.is_empty() {
            return;
        }
        let snap = self.control.snapshot();
        let mut ports: HashMap<u64, String> = HashMap::new();
        for p in snap["ports"].as_array().into_iter().flatten() {
            if let (Some(id), Some(name)) =
                (p["id"].as_u64(), p.get("port.name").and_then(Value::as_str))
            {
                ports.insert(id, name.to_string());
            }
        }
        let mut healed = false;
        for key in &broken {
            // "out:<id>": one of the node's outputs (its links start there); else a channel's input (they end there)
            let (output, id) = match key.strip_prefix("out:") {
                Some(id) => (true, id),
                None => (false, key.as_str()),
            };
            let wanted = if output {
                [format!("out_{id}_L"), format!("out_{id}_R")]
            } else {
                [format!("in_{id}_L"), format!("in_{id}_R")]
            };
            let stale: Vec<(u32, u32)> = self
                .links
                .iter()
                .filter(|(o, i)| {
                    let port = if output { *o } else { *i };
                    ports
                        .get(&(port as u64))
                        .map(|n| wanted.contains(n))
                        .unwrap_or(false)
                })
                .copied()
                .collect();
            if stale.is_empty() {
                continue; // (a port nothing is linked to has no buffer: nothing is wrong)
            }
            healed = true;
            // (0.16.0-beta.2: with the computer's load, so a report can tell a busy computer from links gone wrong)
            let busy = std::fs::read_to_string("/proc/loadavg")
                .ok()
                .and_then(|l| l.split_whitespace().next().map(str::to_string))
                .unwrap_or_else(|| "?".into());
            let cores = std::thread::available_parallelism()
                .map(|n| n.get())
                .unwrap_or(0);
            crate::note!(
                "sluice: no sound passes Sluice's {key} port; making its links again (computer load {busy} over the last minute, {cores} threads)"
            );
            for link in stale {
                let _ = self.control.unlink(link.0, link.1);
                self.links.remove(&link);
            }
        }
        if healed {
            let _ = self.control.sync();
            self.relink(settings);
        }
    }
}
