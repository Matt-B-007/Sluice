// SPDX-License-Identifier: GPL-3.0-or-later
//! A channel's effects, built from the settings with the engine's own Rust effects (the same cores the Python window used
//! through `sluice_dsp`'s Python classes, so the sound is the same). Each effect keeps its core while the window turns its
//! knobs: a changed setting is written into the running core, and only a changed list (an effect added, removed, moved,
//! switched off or on) builds the chain again.
//!
//! Neighbouring Echo Reducer and Standard Noise Reducer run as one spectral pass, as `spectral.Joint` did.

use std::collections::HashMap;
use std::sync::{Arc, Mutex, MutexGuard};

use serde_json::Value;
use sluice_dsp::denoise::AiDenoise;
use sluice_dsp::graph::Proc;
use sluice_dsp::native::{self, Effect, Shape, Stereo};
use sluice_dsp::reducers::{EchoState, NoiseState};
use sluice_dsp::stft::{Stft, K};
use sluice_dsp::voice::{CeilingLimiter, DeEsser, LinkedCompressor, VoiceGate};

/// The AI noise reducer's only sample rate (effects.AI_RATE).
pub const AI_RATE: u32 = 48000;

fn locked<T>(m: &Mutex<T>) -> MutexGuard<'_, T> {
    m.lock().unwrap_or_else(|e| e.into_inner())
}

/// A setting of an effect, or its default (effects.BUILTINS).
pub fn param(effect: &Value, key: &str) -> f64 {
    effect
        .get("params")
        .and_then(|p| p.get(key))
        .and_then(Value::as_f64)
        .unwrap_or_else(|| {
            default_param(
                effect.get("type").and_then(Value::as_str).unwrap_or(""),
                key,
            )
        })
}

/// The defaults of every built-in effect's settings (effects.BUILTINS).
pub fn default_param(kind: &str, key: &str) -> f64 {
    match (kind, key) {
        ("gain", "gain_db") => 0.0,
        ("highpass", "cutoff_frequency_hz") => 100.0,
        ("echo_reducer", "reverb_time") => 0.6,
        ("echo_reducer", "reduction_db") => 9.0,
        ("noise_reducer", "reduction_db") => 12.0,
        ("noise_reducer", "ai") => 0.0,
        ("noise_gate", "threshold_db") => -40.0,
        ("noise_gate", "depth_db") => 24.0,
        ("noise_gate", "attack_ms") => 2.0,
        ("noise_gate", "hold_ms") => 120.0,
        ("noise_gate", "release_ms") => 150.0,
        ("eq", "low_hz") => 120.0,
        ("eq", "low_db") => -2.0,
        ("eq", "mid_hz") => 250.0,
        ("eq", "mid_db") => -4.0,
        ("eq", "mid_q") => 1.0,
        ("eq", "high_hz") => 10000.0,
        ("eq", "high_db") => 1.0,
        ("deesser", "reduction_db") => 6.0,
        ("compressor", "threshold_db") => -18.0,
        ("compressor", "ratio") => 3.0,
        ("compressor", "attack_ms") => 10.0,
        ("compressor", "release_ms") => 100.0,
        ("compressor", "makeup_db") => 2.0,
        ("limiter", "threshold_db") => -2.0,
        ("limiter", "release_ms") => 60.0,
        _ => 0.0,
    }
}

/// A spectral reducer's state; its spectral frame is the pass's (one reducer alone is a pass of one, as in Python).
pub struct NoiseCore {
    st: NoiseState,
}

pub struct EchoCore {
    st: EchoState,
}

/// One effect's running core(s), shared between the chain the audio runs and the window that turns its knobs.
#[derive(Clone)]
pub enum Handle {
    Gain(Arc<Mutex<native::Gain>>),
    HighPass(Arc<Mutex<native::Biquad>>),
    Eq(Arc<Mutex<[native::Biquad; 3]>>),
    Noise(Arc<Mutex<NoiseCore>>),
    Echo(Arc<Mutex<EchoCore>>),
    Ai(Arc<Mutex<AiDenoise>>),
    Gate(Arc<Mutex<VoiceGate>>),
    DeEsser(Arc<Mutex<DeEsser>>),
    Compressor(Arc<Mutex<LinkedCompressor>>),
    Limiter(Arc<Mutex<CeilingLimiter>>),
}

impl Handle {
    /// A new core for this effect, with its settings.
    pub fn new(effect: &Value, sample_rate: u32) -> Option<Handle> {
        let kind = effect.get("type").and_then(Value::as_str)?;
        let p = |k: &str| param(effect, k);
        let h = match kind {
            "gain" => Handle::Gain(Arc::new(Mutex::new(native::Gain {
                gain_db: p("gain_db"),
            }))),
            "highpass" => Handle::HighPass(Arc::new(Mutex::new(native::Biquad::new(
                Shape::HighPass,
                p("cutoff_frequency_hz"),
                0.0,
                std::f64::consts::FRAC_1_SQRT_2,
            )))),
            "eq" => Handle::Eq(Arc::new(Mutex::new([
                native::Biquad::new(
                    Shape::LowShelf,
                    p("low_hz"),
                    p("low_db"),
                    std::f64::consts::FRAC_1_SQRT_2,
                ),
                native::Biquad::new(Shape::Peak, p("mid_hz"), p("mid_db"), p("mid_q")),
                native::Biquad::new(
                    Shape::HighShelf,
                    p("high_hz"),
                    p("high_db"),
                    std::f64::consts::FRAC_1_SQRT_2,
                ),
            ]))),
            "noise_reducer" if p("ai") >= 0.5 && sample_rate == AI_RATE => {
                Handle::Ai(Arc::new(Mutex::new(AiDenoise::new(sample_rate))))
            }
            "noise_reducer" => Handle::Noise(Arc::new(Mutex::new(NoiseCore {
                st: NoiseState::new(p("reduction_db")),
            }))),
            "echo_reducer" => Handle::Echo(Arc::new(Mutex::new(EchoCore {
                st: EchoState::new(sample_rate, p("reverb_time"), p("reduction_db")),
            }))),
            "noise_gate" => Handle::Gate(Arc::new(Mutex::new(VoiceGate::new(sample_rate)))),
            "deesser" => Handle::DeEsser(Arc::new(Mutex::new(DeEsser::new(sample_rate)))),
            "compressor" => {
                Handle::Compressor(Arc::new(Mutex::new(LinkedCompressor::new(sample_rate))))
            }
            "limiter" => Handle::Limiter(Arc::new(Mutex::new(CeilingLimiter::new(sample_rate)))),
            _ => return None,
        };
        h.apply(effect);
        Some(h)
    }

    /// Whether this core is still the right kind for the effect (the Noise Reducer's Standard or AI choice).
    pub fn fits(&self, effect: &Value, sample_rate: u32) -> bool {
        let ai = param(effect, "ai") >= 0.5 && sample_rate == AI_RATE;
        match (
            effect.get("type").and_then(Value::as_str).unwrap_or(""),
            self,
        ) {
            ("noise_reducer", Handle::Ai(_)) => ai,
            ("noise_reducer", Handle::Noise(_)) => !ai,
            ("gain", Handle::Gain(_))
            | ("highpass", Handle::HighPass(_))
            | ("eq", Handle::Eq(_))
            | ("echo_reducer", Handle::Echo(_))
            | ("noise_gate", Handle::Gate(_))
            | ("deesser", Handle::DeEsser(_))
            | ("compressor", Handle::Compressor(_))
            | ("limiter", Handle::Limiter(_)) => true,
            _ => false,
        }
    }

    /// Writes the effect's settings into the running core (as Python's setters did: the next block uses them).
    pub fn apply(&self, effect: &Value) {
        let p = |k: &str| param(effect, k);
        match self {
            Handle::Gain(g) => locked(g).gain_db = p("gain_db"),
            Handle::HighPass(f) => locked(f).freq = p("cutoff_frequency_hz"),
            Handle::Eq(f) => {
                let mut f = locked(f);
                f[0].freq = p("low_hz");
                f[0].gain_db = p("low_db");
                f[1].freq = p("mid_hz");
                f[1].gain_db = p("mid_db");
                f[1].q = p("mid_q");
                f[2].freq = p("high_hz");
                f[2].gain_db = p("high_db");
            }
            Handle::Noise(n) => locked(n).st.reduction_db = p("reduction_db"),
            Handle::Echo(e) => {
                let mut e = locked(e);
                e.st.reverb_time = p("reverb_time");
                e.st.reduction_db = p("reduction_db");
            }
            Handle::Ai(_) => {}
            Handle::Gate(g) => {
                let mut g = locked(g);
                g.threshold_db = p("threshold_db");
                g.depth_db = p("depth_db");
                g.attack_ms = p("attack_ms");
                g.hold_ms = p("hold_ms");
                g.release_ms = p("release_ms");
            }
            Handle::DeEsser(d) => locked(d).reduction_db = p("reduction_db"),
            Handle::Compressor(c) => {
                let mut c = locked(c);
                c.threshold_db = p("threshold_db");
                c.ratio = p("ratio");
                c.attack_ms = p("attack_ms");
                c.release_ms = p("release_ms");
                c.makeup_db = p("makeup_db");
            }
            Handle::Limiter(l) => {
                let mut l = locked(l);
                l.set_threshold_db(p("threshold_db"));
                l.set_release_ms(p("release_ms"));
            }
        }
    }

    /// How many dB the effect takes off right now (0 or negative), for the voice chain's arcs.
    pub fn activity_db(&self) -> f64 {
        match self {
            Handle::Noise(n) => locked(n).st.activity_db,
            Handle::Echo(e) => locked(e).st.activity_db,
            Handle::Gate(g) => locked(g).activity_db,
            Handle::DeEsser(d) => locked(d).activity_db,
            Handle::Compressor(c) => locked(c).activity_db,
            Handle::Limiter(l) => locked(l).activity_db,
            _ => 0.0,
        }
    }

    fn spectral(&self) -> bool {
        matches!(self, Handle::Noise(_) | Handle::Echo(_))
    }
}

impl Handle {
    /// Measure my room: the Noise Reducer starts from the room's noise (its spectrum, as the reducer measures it).
    pub fn set_noise_profile(&self, profile: &[f64]) -> bool {
        match self {
            Handle::Noise(n) => {
                locked(n).st.set_profile(Some(profile.to_vec()));
                true
            }
            _ => false,
        }
    }
}

/// A fresh copy of one effect run over a recording, in the engine's block size, without touching the live one (Measure
/// my room runs the effects ahead of the gate this way). The reducers are left out: they adapt over the first seconds.
pub fn run_copy(effect: &Value, buf: &mut Stereo, sample_rate: u32) {
    if effect
        .get("bypass")
        .and_then(Value::as_bool)
        .unwrap_or(false)
    {
        return;
    }
    let Some(handle) = Handle::new(effect, sample_rate) else {
        return;
    };
    if handle.spectral() {
        return;
    }
    let mut proc = Plain(handle);
    let n = buf[0].len();
    let mut start = 0;
    while start < n {
        let end = (start + 1024).min(n);
        let mut block: Stereo = [buf[0][start..end].to_vec(), buf[1][start..end].to_vec()];
        proc.run(&mut block, sample_rate);
        buf[0][start..end].copy_from_slice(&block[0]);
        buf[1][start..end].copy_from_slice(&block[1]);
        start = end;
    }
}

struct Plain(Handle);

impl Proc for Plain {
    fn run(&mut self, buf: &mut Stereo, sr: u32) {
        match &self.0 {
            Handle::Gain(g) => locked(g).process(buf, sr),
            Handle::HighPass(f) => locked(f).process(buf, sr),
            Handle::Eq(f) => {
                let mut f = locked(f);
                for b in f.iter_mut() {
                    b.process(buf, sr);
                }
            }
            Handle::Ai(a) => locked(a).process(buf),
            Handle::Gate(g) => locked(g).process(buf),
            Handle::DeEsser(d) => locked(d).process(buf),
            Handle::Compressor(c) => locked(c).process(buf),
            Handle::Limiter(l) => locked(l).process(buf),
            Handle::Noise(_) | Handle::Echo(_) => {}
        }
    }
    fn wake(&mut self) {
        match &self.0 {
            Handle::Gate(g) => locked(g).wake(),
            Handle::DeEsser(d) => locked(d).wake(),
            Handle::Compressor(c) => locked(c).wake(),
            _ => {}
        }
    }
}

/// One or more neighbouring spectral reducers in one pass: the first one's gains, each next one's multiplied in (as
/// `joint_gains` in the engine).
struct Joint {
    stft: Stft,
    parts: Vec<Handle>,
    gain: Vec<f64>,
    part_gain: Vec<f64>,
}

impl Proc for Joint {
    fn run(&mut self, buf: &mut Stereo, _sr: u32) {
        let Joint {
            stft,
            parts,
            gain,
            part_gain,
        } = self;
        let mut noise: Vec<MutexGuard<'_, NoiseCore>> = Vec::new();
        let mut echo: Vec<MutexGuard<'_, EchoCore>> = Vec::new();
        let mut order: Vec<(bool, usize)> = Vec::new(); // (is noise, index)
        for p in parts.iter() {
            match p {
                Handle::Noise(n) => {
                    order.push((true, noise.len()));
                    noise.push(locked(n));
                }
                Handle::Echo(e) => {
                    order.push((false, echo.len()));
                    echo.push(locked(e));
                }
                _ => {}
            }
        }
        stft.process_buf(buf, |power, out| {
            for (i, (is_noise, at)) in order.iter().enumerate() {
                let target: &mut [f64] = if i == 0 {
                    &mut gain[..]
                } else {
                    &mut part_gain[..]
                };
                if *is_noise {
                    noise[*at].st.gain(power, target);
                } else {
                    echo[*at].st.gain(power, target);
                }
                if i > 0 {
                    for k in 0..K {
                        gain[k] *= part_gain[k];
                    }
                }
            }
            out.copy_from_slice(&gain[..]);
        });
    }
    fn wake(&mut self) {
        self.stft.wake();
        for p in &self.parts {
            match p {
                Handle::Noise(n) => locked(n).st.wake(),
                Handle::Echo(e) => locked(e).st.wake(),
                _ => {}
            }
        }
    }
}

/// Every channel's effects, kept by effect id across rebuilds.
#[derive(Default)]
pub struct Effects {
    pub handles: HashMap<String, Handle>,
    /// per channel: the list's shape the chain was built from (ids, types, choices and switches, in order)
    shapes: HashMap<String, String>,
}

fn shape_of(effects: &[Value], sample_rate: u32) -> String {
    effects
        .iter()
        .map(|e| {
            format!(
                "{}:{}:{}:{}",
                e.get("id").and_then(Value::as_str).unwrap_or(""),
                e.get("type").and_then(Value::as_str).unwrap_or(""),
                e.get("bypass").and_then(Value::as_bool).unwrap_or(false),
                param(e, "ai") >= 0.5 && sample_rate == AI_RATE
            )
        })
        .collect::<Vec<_>>()
        .join("|")
}

impl Effects {
    /// Writes the settings into the running cores; returns a new chain when the channel's list changed shape.
    pub fn update(
        &mut self,
        channel_id: &str,
        effects: &[Value],
        sample_rate: u32,
    ) -> Option<Vec<Box<dyn Proc>>> {
        for e in effects {
            let Some(id) = e.get("id").and_then(Value::as_str) else {
                continue;
            };
            match self.handles.get(id) {
                Some(h) if h.fits(e, sample_rate) => h.apply(e),
                _ => {
                    if let Some(h) = Handle::new(e, sample_rate) {
                        self.handles.insert(id.to_string(), h);
                    }
                }
            }
        }
        let shape = shape_of(effects, sample_rate);
        if self.shapes.get(channel_id) == Some(&shape) {
            return None;
        }
        self.shapes.insert(channel_id.to_string(), shape);
        Some(self.chain(effects, sample_rate))
    }

    /// Forgets the cores of effects no channel has any more.
    pub fn keep_only(&mut self, ids: &[String]) {
        self.handles.retain(|id, _| ids.contains(id));
    }

    pub fn forget_channel(&mut self, channel_id: &str) {
        self.shapes.remove(channel_id);
    }

    fn chain(&self, effects: &[Value], sample_rate: u32) -> Vec<Box<dyn Proc>> {
        let mut out: Vec<Box<dyn Proc>> = Vec::new();
        let mut run: Vec<Handle> = Vec::new();
        let flush = |run: &mut Vec<Handle>, out: &mut Vec<Box<dyn Proc>>| {
            if !run.is_empty() {
                out.push(Box::new(Joint {
                    stft: Stft::new(sample_rate),
                    parts: std::mem::take(run),
                    gain: vec![1.0; K],
                    part_gain: vec![1.0; K],
                }));
            }
        };
        for e in effects {
            if e.get("bypass").and_then(Value::as_bool).unwrap_or(false) {
                continue;
            }
            let Some(h) = e
                .get("id")
                .and_then(Value::as_str)
                .and_then(|id| self.handles.get(id))
            else {
                continue;
            };
            if h.spectral() && run.len() < 4 {
                run.push(h.clone());
                continue;
            }
            flush(&mut run, &mut out);
            if h.spectral() {
                run.push(h.clone());
            } else {
                out.push(Box::new(Plain(h.clone())));
            }
        }
        flush(&mut run, &mut out);
        out
    }

    pub fn activity_db(&self, effect_id: &str) -> f64 {
        self.handles
            .get(effect_id)
            .map(Handle::activity_db)
            .unwrap_or(0.0)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn tone(frames: usize, amp: f32) -> Stereo {
        let s: Vec<f32> = (0..frames).map(|i| amp * (i as f32 * 0.05).sin()).collect();
        [s.clone(), s]
    }

    #[test]
    fn a_chain_is_built_again_only_when_its_list_changes() {
        let mut fx = Effects::default();
        let list = vec![
            json!({"id": "a", "type": "highpass", "bypass": false, "params": {"cutoff_frequency_hz": 80.0}}),
            json!({"id": "b", "type": "compressor", "bypass": false, "params": {}}),
        ];
        assert_eq!(fx.update("mic", &list, 48000).map(|c| c.len()), Some(2));
        let mut turned = list.clone();
        turned[0]["params"]["cutoff_frequency_hz"] = json!(120.0);
        assert!(fx.update("mic", &turned, 48000).is_none()); // a knob: written into the core
        match &fx.handles["a"] {
            Handle::HighPass(f) => assert_eq!(locked(f).freq, 120.0),
            _ => panic!("not a high-pass"),
        }
        turned[1]["bypass"] = json!(true);
        assert_eq!(fx.update("mic", &turned, 48000).map(|c| c.len()), Some(1));
    }

    #[test]
    fn echo_and_noise_reducers_side_by_side_are_one_pass() {
        let mut fx = Effects::default();
        let list = vec![
            json!({"id": "e", "type": "echo_reducer", "bypass": false, "params": {}}),
            json!({"id": "n", "type": "noise_reducer", "bypass": false, "params": {}}),
            json!({"id": "g", "type": "noise_gate", "bypass": false, "params": {}}),
        ];
        let mut chain = fx.update("mic", &list, 48000).unwrap();
        assert_eq!(chain.len(), 2);
        let mut buf = tone(4096, 0.3);
        for p in chain.iter_mut() {
            p.run(&mut buf, 48000);
        }
        assert!(buf[0].iter().all(|x| x.is_finite()));
    }

    #[test]
    fn the_ai_choice_needs_48_khz() {
        let ai = json!({"id": "n", "type": "noise_reducer", "params": {"ai": 1.0}});
        assert!(matches!(Handle::new(&ai, 48000), Some(Handle::Ai(_))));
        assert!(matches!(Handle::new(&ai, 44100), Some(Handle::Noise(_))));
    }

    #[test]
    fn a_gain_changes_the_sound_by_its_decibels() {
        let mut fx = Effects::default();
        let list = vec![json!({"id": "g", "type": "gain", "params": {"gain_db": -6.0206}})];
        let mut chain = fx.update("c", &list, 48000).unwrap();
        let mut buf = tone(256, 0.8);
        let before = buf[0][10];
        chain[0].run(&mut buf, 48000);
        assert!((buf[0][10] - before * 0.5).abs() < 1e-4);
    }
}
