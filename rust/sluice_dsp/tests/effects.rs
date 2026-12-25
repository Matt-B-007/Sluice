// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0-beta.17: what Sluice's effects must do to real signals (until 0.15.0-beta.16 the Python tests checked this,
//! against pedalboard and numpy). Each test feeds a tone or noise through one effect and measures the result.

use sluice_dsp::mix::{stats, PeakLimiter};
use sluice_dsp::native::{
    Biquad, Compressor, Effect, Gain, HighPass, Limiter, NoiseGate, Shape, Stereo,
};

const RATE: u32 = 48_000;

fn tone(freq: f64, amplitude: f32, seconds: f64) -> Stereo {
    let n = (RATE as f64 * seconds) as usize;
    let one: Vec<f32> = (0..n)
        .map(|i| {
            amplitude * (2.0 * std::f64::consts::PI * freq * i as f64 / RATE as f64).sin() as f32
        })
        .collect();
    [one.clone(), one]
}

fn noise(amplitude: f32, seconds: f64) -> Stereo {
    let n = (RATE as f64 * seconds) as usize;
    let mut state: u32 = 12345;
    let one: Vec<f32> = (0..n)
        .map(|_| {
            state = state.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
            amplitude * ((state >> 8) as f32 / (1u32 << 24) as f32 * 2.0 - 1.0)
        })
        .collect();
    [one.clone(), one]
}

/// The RMS level (dB) of the second half (after the effect has settled).
fn level_db(audio: &Stereo) -> f64 {
    let half = &audio[0][audio[0].len() / 2..];
    let rms = (half.iter().map(|v| (*v as f64).powi(2)).sum::<f64>() / half.len() as f64).sqrt();
    20.0 * rms.max(1e-12).log10()
}

fn peak(audio: &Stereo) -> f32 {
    audio
        .iter()
        .flat_map(|c| c.iter())
        .fold(0.0f32, |m, v| m.max(v.abs()))
}

#[test]
fn a_gain_moves_the_level_by_its_decibels() {
    let mut audio = tone(1000.0, 0.25, 0.5);
    let before = level_db(&audio);
    Gain { gain_db: -6.0 }.process(&mut audio, RATE);
    assert!((level_db(&audio) - before + 6.0).abs() < 0.05);
}

#[test]
fn the_high_pass_takes_out_rumble_and_keeps_the_voice() {
    let mut low = tone(40.0, 0.5, 1.0);
    let mut voice = tone(1000.0, 0.5, 1.0);
    let (lb, vb) = (level_db(&low), level_db(&voice));
    HighPass::new(120.0).process(&mut low, RATE);
    HighPass::new(120.0).process(&mut voice, RATE);
    // (a first-order filter, as JUCE's: 6 dB an octave, about 10 dB at 40 Hz for a 120 Hz cutoff)
    assert!(
        lb - level_db(&low) > 8.0,
        "40 Hz only {:.1} dB down",
        lb - level_db(&low)
    );
    assert!((vb - level_db(&voice)).abs() < 0.5);
}

#[test]
fn a_peak_filter_lifts_its_own_frequency_by_its_gain() {
    let mut at = tone(2000.0, 0.1, 1.0);
    let mut away = tone(200.0, 0.1, 1.0);
    let (ab, wb) = (level_db(&at), level_db(&away));
    Biquad::new(Shape::Peak, 2000.0, 6.0, 1.0).process(&mut at, RATE);
    Biquad::new(Shape::Peak, 2000.0, 6.0, 1.0).process(&mut away, RATE);
    assert!((level_db(&at) - ab - 6.0).abs() < 0.3);
    assert!((level_db(&away) - wb).abs() < 1.0);
}

#[test]
fn the_compressor_turns_loud_sound_down_and_leaves_quiet_sound() {
    let mut loud = tone(500.0, 0.9, 1.0);
    let mut quiet = tone(500.0, 0.01, 1.0);
    let (lb, qb) = (level_db(&loud), level_db(&quiet));
    Compressor::new(-20.0, 4.0, 5.0, 100.0).process(&mut loud, RATE);
    Compressor::new(-20.0, 4.0, 5.0, 100.0).process(&mut quiet, RATE);
    assert!(
        lb - level_db(&loud) > 8.0,
        "only {:.1} dB less",
        lb - level_db(&loud)
    );
    assert!((qb - level_db(&quiet)).abs() < 0.5);
}

#[test]
fn the_noise_gate_closes_on_hiss_and_opens_for_speech() {
    let mut hiss = noise(0.002, 1.0);
    let mut speech = tone(300.0, 0.3, 1.0);
    let (hb, sb) = (level_db(&hiss), level_db(&speech));
    NoiseGate::new(-40.0, 10.0, 1.0, 100.0).process(&mut hiss, RATE);
    NoiseGate::new(-40.0, 10.0, 1.0, 100.0).process(&mut speech, RATE);
    assert!(
        hb - level_db(&hiss) > 10.0,
        "hiss only {:.1} dB down",
        hb - level_db(&hiss)
    );
    assert!((sb - level_db(&speech)).abs() < 0.5);
}

#[test]
fn the_limiter_effect_clips_at_full_scale_and_brings_quiet_sound_up() {
    // pedalboard's (JUCE's) limiter: the make-up gain comes after the compressors, so it does not hold its threshold,
    // but nothing leaves it above full scale (the mix's own PeakLimiter holds the ceiling: see the next test)
    let mut loud = tone(800.0, 1.0, 0.5);
    Limiter::new(-6.0, 100.0).process(&mut loud, RATE);
    assert!(peak(&loud) <= 1.0);
    let mut quiet = tone(800.0, 0.03, 0.5);
    let before = level_db(&quiet);
    Limiter::new(-6.0, 100.0).process(&mut quiet, RATE);
    assert!(level_db(&quiet) > before + 3.0);
}

#[test]
fn the_mix_limiter_never_lets_a_sample_past_its_ceiling() {
    let mut audio = noise(1.0, 0.5);
    for v in audio[0].iter_mut().step_by(97) {
        *v = 4.0; // spikes far over full scale
    }
    let mut limiter = PeakLimiter::new(RATE, -1.0, 50.0);
    let [l, r] = &mut audio;
    limiter.process(l, r);
    assert!(peak(&audio) as f64 <= limiter.ceiling() + 1e-6);
}

#[test]
fn stats_give_the_peak_and_say_when_a_block_is_silent_or_broken() {
    let silent = vec![0.0f32; 256];
    let (p, any, finite) = stats(&silent, &silent);
    assert!(p == 0.0 && !any && finite);
    let mut loud = vec![0.1f32; 256];
    loud[10] = -1.25;
    let (p, any, finite) = stats(&loud, &silent);
    assert!(p == 1.25 && any && finite);
    loud[11] = f32::NAN;
    let (p, _, finite) = stats(&loud, &silent);
    assert!(
        p == 1.25 && !finite,
        "a NaN is left out of the peak and reported"
    );
}

#[test]
fn effects_survive_silence_and_extreme_settings_without_nan() {
    let mut effects: Vec<Box<dyn Effect>> = vec![
        Box::new(Gain { gain_db: 24.0 }),
        Box::new(HighPass::new(20_000.0)),
        Box::new(Biquad::new(Shape::LowShelf, 10.0, -24.0, 0.1)),
        Box::new(Biquad::new(Shape::HighShelf, 23_000.0, 24.0, 10.0)),
        Box::new(Compressor::new(-60.0, 20.0, 0.1, 1.0)),
        Box::new(NoiseGate::new(0.0, 100.0, 0.1, 1.0)),
        Box::new(Limiter::new(-30.0, 1.0)),
    ];
    for effect in effects.iter_mut() {
        let mut silent: Stereo = [vec![0.0; 4800], vec![0.0; 4800]];
        effect.process(&mut silent, RATE);
        let mut loud = tone(5000.0, 1.0, 0.1);
        effect.process(&mut loud, RATE);
        assert!(silent
            .iter()
            .chain(loud.iter())
            .flatten()
            .all(|v| v.is_finite()));
    }
}

// ---------------------------------------------------------------------------------------------- the voice chain
use sluice_dsp::voice::{CeilingLimiter, DeEsser, VoiceGate};

/// The voice chain processes in blocks, as the engine does.
fn in_blocks(audio: &mut Stereo, mut each: impl FnMut(&mut Stereo)) {
    let n = audio[0].len();
    let mut start = 0;
    while start < n {
        let end = (start + 1024).min(n);
        let mut block: Stereo = [audio[0][start..end].to_vec(), audio[1][start..end].to_vec()];
        each(&mut block);
        audio[0][start..end].copy_from_slice(&block[0]);
        audio[1][start..end].copy_from_slice(&block[1]);
        start = end;
    }
}

#[test]
fn the_voice_chains_ceiling_holds_its_threshold_and_says_how_much_it_took() {
    let mut audio = tone(700.0, 1.0, 0.5);
    let mut limiter = CeilingLimiter::new(RATE);
    limiter.set_threshold_db(-3.0);
    in_blocks(&mut audio, |b| limiter.process(b));
    assert!(peak(&audio) as f64 <= 10f64.powf(-3.0 / 20.0) + 1e-6);
    assert!(
        limiter.activity_db < -2.5,
        "it took {} dB",
        limiter.activity_db
    );
}

#[test]
fn the_voice_gate_lets_speech_through_and_turns_a_quiet_room_down() {
    let mut room = noise(0.001, 1.0);
    let mut speech = tone(250.0, 0.3, 1.0);
    let (rb, sb) = (level_db(&room), level_db(&speech));
    let mut gate = VoiceGate::new(RATE);
    in_blocks(&mut room, |b| gate.process(b));
    let mut gate = VoiceGate::new(RATE);
    in_blocks(&mut speech, |b| gate.process(b));
    assert!(
        rb - level_db(&room) > 15.0,
        "the room only {:.1} dB down",
        rb - level_db(&room)
    );
    assert!((sb - level_db(&speech)).abs() < 0.5);
}

#[test]
fn the_de_esser_turns_down_an_s_and_leaves_a_vowel() {
    let mut s_sound = noise(0.2, 1.0);
    HighPass::new(5000.0).process(&mut s_sound, RATE); // hiss above the split: an "s"
    let mut vowel = tone(300.0, 0.2, 1.0);
    let (sb, vb) = (level_db(&s_sound), level_db(&vowel));
    let mut de = DeEsser::new(RATE);
    in_blocks(&mut s_sound, |b| de.process(b));
    let mut de = DeEsser::new(RATE);
    in_blocks(&mut vowel, |b| de.process(b));
    assert!(
        sb - level_db(&s_sound) > 2.0,
        "the s only {:.1} dB down",
        sb - level_db(&s_sound)
    );
    assert!((vb - level_db(&vowel)).abs() < 0.5);
}

/// (0.16.0-beta.14) one NaN from a device stayed in the filter's memory, and the channel was silent until Sluice was closed; an
/// infinity did the same to a mix's limiter
#[test]
fn a_bad_sample_does_not_silence_a_channel() {
    use sluice_dsp::graph::{GraphCore, Proc};
    struct Filter(Biquad);
    impl Proc for Filter {
        fn run(&mut self, buf: &mut Stereo, sr: u32) {
            self.0.process(buf, sr)
        }
    }
    static GOOD: [f32; 512] = {
        let mut s = [0.3f32; 512];
        let mut i = 0;
        while i < 512 {
            s[i] = -0.3;
            i += 2;
        }
        s
    };
    for bad in [f32::NAN, f32::INFINITY, f32::MAX] {
        let mut broken = GOOD;
        broken[5] = bad;
        let broken: &'static [f32; 512] = Box::leak(Box::new(broken));
        let mut g = GraphCore::new(48000, &["you".to_string()]);
        g.set_channels(&["mic".to_string()]);
        let c = g.channel_mut("mic").unwrap();
        c.gains.insert("you".into(), 1.0);
        c.chain.push(Box::new(Filter(Biquad::new(
            Shape::HighPass,
            80.0,
            0.0,
            0.7,
        ))));
        g.prime();
        let peak = |g: &GraphCore| g.mixes[0].out[0].iter().fold(0.0f32, |m, x| m.max(x.abs()));
        g.process(512, |_| Some((&GOOD, &GOOD)));
        let before = peak(&g);
        assert!(before > 0.25, "{before}");
        g.process(512, |_| Some((&broken[..], &broken[..])));
        assert!(g.mixes[0].out.iter().flatten().all(|x| x.is_finite()));
        // (the limiter lets go within a second or so)
        for _ in 0..200 {
            g.process(512, |_| Some((&GOOD, &GOOD)));
        }
        assert!(
            (peak(&g) - before).abs() < 0.02,
            "{bad}: {} not {before}",
            peak(&g)
        );
    }
}
