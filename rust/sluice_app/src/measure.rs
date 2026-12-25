// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0-beta.17: Measure my room, Measure my room's echo and Check my voice level (room.py and ui_room.py in the Python
//! window, the same rules and words). A few seconds of the channel's microphone are recorded (pw-record, from the
//! microphone itself, before Sluice's effects), then judged here; the heavy arithmetic is the engine's (sluice_dsp's
//! room.rs), as it was for the Python window.
//!
//! * the room: the loudest moment of every 10 ms while you stay quiet; the gate goes a little above the loud end of those,
//!   and the Noise Reducer starts from the room's noise;
//! * the echo: one clap, then how fast its echo dies away (backward integration, fitted between 5 and 20 dB down);
//! * the voice: how loud your talking is, against -20 dB with the peaks under -3 dB.

use std::path::Path;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant};

use serde_json::{json, Value};
use sluice_dsp::room;

pub const RATE: u32 = 48_000;
pub const LISTEN_SECONDS: f64 = 5.0;
pub const SKIP_SECONDS: f64 = 0.5;
const BLOCK_MS: f64 = 10.0;
const MARGIN_DB: f64 = 4.0;
pub const CEILING_DB: f64 = -22.0;
pub const FLOOR_DB: f64 = -60.0;
const NOTHING_DB: f64 = -80.0;
const SUDDEN_DB: f64 = 12.0;
pub const ECHO_SECONDS: f64 = 4.0;
const CLAP_OVER_NOISE_DB: f64 = 35.0;
const MIN_ECHO: f64 = 0.15;
const MAX_ECHO: f64 = 2.0;
pub const VOICE_SECONDS: f64 = 6.0;
const VOICE_TARGET_DB: f64 = -20.0;
const VOICE_PEAK_DB: f64 = -3.0;
const VOICE_RAISE_DB: f64 = 3.0;
const VOICE_LOWER_DB: f64 = 1.5;
const VOICE_BLOCK_MS: f64 = 50.0;
const VOICE_SPREAD_DB: f64 = 8.0;
const STFT_N: usize = 1024;
const STFT_HOP: usize = 256;

const NOTHING_MESSAGE: &str = "I couldn't pick up any sound at all. Either your room is extremely quiet, or this microphone \
isn't reaching Sluice (check your microphone in Settings › Sound, and its own mute). If the Mic meter moves when you talk, the room is \
simply quiet, and the quietest gate setting (-60 dB) is fine.";
const SHORT_MESSAGE: &str = "That was too short to measure. Please try again.";
const UNCLEAR_ECHO: &str = "The echo died away too quickly to measure: your room may have very little echo. Leave the Echo \
Reducer on a short time such as 0.3 s.";

/// What a measurement found: "status" (ok, quiet_room, too_loud, disturbed, silent; no_clap, unclear; too_quiet,
/// no_speech), "usable", the value to use, and the message, as JSON for the window.
pub type Finding = Value;

// ------------------------------------------------------------------------------------------------ small arithmetic
/// numpy's percentile (linear between the two nearest values).
pub fn percentile(values: &[f64], q: f64) -> f64 {
    if values.is_empty() {
        return f64::NAN;
    }
    let mut v = values.to_vec();
    v.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
    let pos = (v.len() - 1) as f64 * q / 100.0;
    let (lo, hi) = (pos.floor() as usize, pos.ceil() as usize);
    v[lo] + (v[hi] - v[lo]) * (pos - lo as f64)
}

fn peak(l: &[f32], r: &[f32]) -> f64 {
    l.iter().chain(r).fold(0.0f32, |m, v| m.max(v.abs())) as f64
}

fn skip(l: &[f32], r: &[f32], rate: u32) -> (Vec<f32>, Vec<f32>) {
    let from = ((SKIP_SECONDS * rate as f64) as usize).min(l.len());
    (l[from..].to_vec(), r[from..].to_vec())
}

// ------------------------------------------------------------------------------------------------------- the room
/// `l`, `r`: the channel's input while you stay quiet, already through the effects ahead of the gate (`ahead`).
pub fn analyse_room(
    l: &[f32],
    r: &[f32],
    rate: u32,
    ahead: &dyn Fn(&mut [Vec<f32>; 2]),
) -> Finding {
    let (l, r) = skip(l, r, rate);
    let profile = |l: &[f32], r: &[f32]| room::noise_profile(l, r, STFT_N, STFT_HOP);
    let finding = |status: &str,
                   threshold: f64,
                   noise: f64,
                   message: String,
                   reason: &str,
                   prof: Option<Vec<f64>>| {
        json!({"status": status, "usable": matches!(status, "ok" | "quiet_room" | "too_loud"),
               "quiet_fallback": status == "silent" && reason == "nothing", "value": threshold, "noise_db": noise,
               "message": message, "reason": reason, "profile": prof})
    };
    if l.len() < rate as usize {
        return finding(
            "silent",
            FLOOR_DB,
            NOTHING_DB,
            SHORT_MESSAGE.into(),
            "short",
            None,
        );
    }
    if peak(&l, &r) < 10f64.powf(NOTHING_DB / 20.0) {
        return finding(
            "silent",
            FLOOR_DB,
            NOTHING_DB,
            NOTHING_MESSAGE.into(),
            "nothing",
            None,
        );
    }
    let raw = (l.clone(), r.clone());
    let mut audio = [l, r];
    ahead(&mut audio);
    let size = ((rate as f64 * BLOCK_MS / 1000.0) as usize).max(1);
    let peaks = room::block_peaks_db(&audio[0], &audio[1], size);
    if peaks.len() < 50 {
        return finding(
            "silent",
            FLOOR_DB,
            NOTHING_DB,
            SHORT_MESSAGE.into(),
            "short",
            None,
        );
    }
    let (p50, p95, p99) = (
        percentile(&peaks, 50.0),
        percentile(&peaks, 95.0),
        percentile(&peaks, 99.0),
    );
    if p99 - p50 > SUDDEN_DB {
        return finding(
            "disturbed",
            CEILING_DB.min(p95 + MARGIN_DB),
            p95,
            "I heard something sudden (talking, a cough, a door, a keyboard?) while measuring, so the result could be set \
             too high and cut into your voice. Please try again and stay quiet for the whole time."
                .into(),
            "",
            None,
        );
    }
    let threshold = p95 + MARGIN_DB;
    let prof = Some(profile(&raw.0, &raw.1));
    if threshold < FLOOR_DB {
        return finding(
            "quiet_room",
            FLOOR_DB,
            p95,
            format!("Your room is very quiet (about {p95:.0} dB). The gate is set to {FLOOR_DB:.0} dB and will hardly need to work."),
            "",
            prof,
        );
    }
    if threshold > CEILING_DB {
        return finding(
            "too_loud",
            CEILING_DB,
            p95,
            format!(
                "Your room is loud: its noise reaches about {p95:.0} dB, close to the level of ordinary speech. The gate \
                 is set as high as is safe ({CEILING_DB:.0} dB), but it can only quiet part of the noise. Moving the \
                 microphone closer to your mouth, or turning its gain down, helps more than any setting."
            ),
            "",
            prof,
        );
    }
    let threshold = (threshold * 10.0).round() / 10.0;
    finding(
        "ok",
        threshold,
        p95,
        format!("Your room's noise reaches about {p95:.0} dB. The gate threshold is set to {threshold:.1} dB, just above it."),
        "",
        prof,
    )
}

// ------------------------------------------------------------------------------------------------------- the echo
pub fn analyse_echo(l: &[f32], r: &[f32], rate: u32) -> Finding {
    let finding = |status: &str, value: f64, message: &str| json!({"status": status, "usable": status == "ok", "value": value, "message": message});
    if l.len() < rate as usize * 2 || peak(l, r) < 10f64.powf(NOTHING_DB / 20.0) {
        return finding(
            "silent",
            0.0,
            "I heard nothing at all. Is the right microphone selected and not muted?",
        );
    }
    let block = ((rate as f64 * 0.003) as usize).max(1);
    let lf: Vec<f64> = l.iter().map(|v| *v as f64).collect();
    let rf: Vec<f64> = r.iter().map(|v| *v as f64).collect();
    let energy = room::echo_energy(&lf, &rf, rate as f64, block);
    let blocks = energy.len();
    if blocks < 8 {
        return finding(
            "silent",
            0.0,
            "I heard nothing at all. Is the right microphone selected and not muted?",
        );
    }
    let db: Vec<f64> = energy.iter().map(|e| 10.0 * e.log10()).collect();
    let top = db
        .iter()
        .enumerate()
        .fold(0, |best, (i, v)| if *v > db[best] { i } else { best });
    let noise_power = percentile(&energy, 50.0);
    let late = blocks.saturating_sub((0.4 * rate as f64 / block as f64) as usize);
    if db[top] - 10.0 * noise_power.log10() < CLAP_OVER_NOISE_DB || top > late {
        return finding(
            "no_clap",
            0.0,
            "I did not hear a clear clap. Clap once, sharply and close to the microphone, then stay quiet. In a loud room \
             a louder clap or a closer microphone helps.",
        );
    }
    let tail = &energy[top..];
    // the echo's end: where it sinks into the room's own noise (smoothed over three blocks, numpy's "same" convolution)
    let smooth: Vec<f64> = (0..tail.len())
        .map(|i| {
            let a = if i > 0 { tail[i - 1] } else { 0.0 };
            let c = tail.get(i + 1).copied().unwrap_or(0.0);
            (a + tail[i] + c) / 3.0
        })
        .collect();
    let end = smooth
        .iter()
        .position(|v| *v < noise_power * 4.0)
        .unwrap_or(tail.len());
    let useful: Vec<f64> = tail[..end]
        .iter()
        .map(|v| (v - noise_power).max(1e-18))
        .collect();
    if useful.len() < 8 {
        return finding("unclear", 0.0, UNCLEAR_ECHO);
    }
    let mut edc = vec![0.0; useful.len()];
    let mut sum = 0.0;
    for i in (0..useful.len()).rev() {
        sum += useful[i];
        edc[i] = sum;
    }
    let edc_db: Vec<f64> = edc.iter().map(|v| 10.0 * (v / edc[0]).log10()).collect();
    let (Some(a), Some(b)) = (
        edc_db.iter().position(|v| *v <= -5.0),
        edc_db.iter().position(|v| *v <= -20.0),
    ) else {
        return finding("unclear", 0.0, UNCLEAR_ECHO);
    };
    if b < a + 3 {
        return finding("unclear", 0.0, UNCLEAR_ECHO);
    }
    // a straight line through the fall between 5 and 20 dB down (np.polyfit, degree 1)
    let points: Vec<(f64, f64)> = (a..=b)
        .map(|i| (i as f64 * block as f64 / rate as f64, edc_db[i]))
        .collect();
    let n = points.len() as f64;
    let (sx, sy) = points
        .iter()
        .fold((0.0, 0.0), |(x, y), p| (x + p.0, y + p.1));
    let (mx, my) = (sx / n, sy / n);
    let (num, den) = points.iter().fold((0.0, 0.0), |(u, d), p| {
        (u + (p.0 - mx) * (p.1 - my), d + (p.0 - mx).powi(2))
    });
    let slope = if den > 0.0 { num / den } else { 0.0 };
    if slope >= -1.0 {
        return finding(
            "unclear",
            0.0,
            "I could not tell how the echo dies away. Please try again, with no other sounds.",
        );
    }
    let rt60 = ((-60.0 / slope).clamp(MIN_ECHO, MAX_ECHO) * 100.0).round() / 100.0;
    finding(
        "ok",
        rt60,
        &format!("Your room's echo takes about {rt60:.1} seconds to die away."),
    )
}

// ------------------------------------------------------------------------------------------------------ the voice
pub fn analyse_voice(l: &[f32], r: &[f32], rate: u32) -> Finding {
    let finding = |status: &str, level: f64, pk: f64, change: f64, message: String| {
        json!({"status": status, "usable": matches!(status, "too_quiet" | "too_loud"), "value": change,
               "level_db": level, "peak_db": pk, "message": message})
    };
    let (l, r) = skip(l, r, rate);
    if l.len() < 2 * rate as usize {
        return finding("silent", NOTHING_DB, NOTHING_DB, 0.0, SHORT_MESSAGE.into());
    }
    if peak(&l, &r) < 10f64.powf(NOTHING_DB / 20.0) {
        return finding(
            "silent",
            NOTHING_DB,
            NOTHING_DB,
            0.0,
            "I heard nothing at all. Is the right microphone selected and not muted? (Check the Mic channel's input and \
             the mute buttons.)"
                .into(),
        );
    }
    let small = ((rate as f64 * BLOCK_MS / 1000.0) as usize).max(1);
    let peak_db = percentile(&room::block_peaks_db(&l, &r, small), 99.0);
    let size = ((rate as f64 * VOICE_BLOCK_MS / 1000.0) as usize).max(1);
    let block_db: Vec<f64> = room::block_power(&l, &r, size)
        .into_iter()
        .map(|p| 10.0 * p.max(1e-12).log10())
        .collect();
    let loud_end = percentile(&block_db, 95.0);
    let spoken: Vec<f64> = block_db
        .iter()
        .copied()
        .filter(|v| *v > loud_end - 15.0)
        .collect();
    if loud_end - percentile(&block_db, 10.0) < VOICE_SPREAD_DB || spoken.len() < 10 {
        return finding(
            "no_speech",
            loud_end,
            peak_db,
            0.0,
            "I could not tell your voice from the room. Please try again, talking in your normal voice the whole time, as \
             if you were on a call."
                .into(),
        );
    }
    let level = 10.0
        * (spoken.iter().map(|v| 10f64.powf(v / 10.0)).sum::<f64>() / spoken.len() as f64).log10();
    let headroom = VOICE_PEAK_DB - peak_db;
    let change = (VOICE_TARGET_DB - level).min(headroom);
    let facts = format!(
        "Your voice averages about {level:.0} dB, with its loudest moments near {peak_db:.0} dB."
    );
    let rounded = (change * 10.0).round() / 10.0;
    if change >= VOICE_RAISE_DB {
        return finding(
            "too_quiet",
            level,
            peak_db,
            rounded,
            format!(
                "{facts} That is on the quiet side: for streaming and recording aim for about {VOICE_TARGET_DB:.0} dB. \
                 Raise the microphone's level by about {change:.0} dB (in your sound settings, with the knob on your \
                 interface, or let Sluice add it). A voice this quiet also leaves the Compressor with nothing to do."
            ),
        );
    }
    if change <= -VOICE_LOWER_DB {
        return finding(
            "too_loud",
            level,
            peak_db,
            rounded,
            format!(
                "{facts} That is loud enough to risk clipping on your loudest words. Lower the microphone's level by \
                 about {:.0} dB.",
                -change
            ),
        );
    }
    finding(
        "ok",
        level,
        peak_db,
        0.0,
        format!("{facts} That is a good level: no change needed."),
    )
}

// ------------------------------------------------------------------------------------------------- the recording
/// A WAV file's samples as two channels (f32 or 16-bit; mono is copied to both). The data chunk is read to the file's end
/// (a recording stopped from outside may not have its length written).
pub fn read_wav(bytes: &[u8]) -> Result<(Vec<f32>, Vec<f32>, u32), String> {
    if bytes.len() < 12 || &bytes[0..4] != b"RIFF" || &bytes[8..12] != b"WAVE" {
        return Err("the recording is not a WAV file".into());
    }
    let (mut format, mut channels, mut rate, mut bits) = (0u16, 0u16, 0u32, 0u16);
    let mut at = 12;
    while at + 8 <= bytes.len() {
        let id = &bytes[at..at + 4];
        let len = u32::from_le_bytes([bytes[at + 4], bytes[at + 5], bytes[at + 6], bytes[at + 7]])
            as usize;
        let body = at + 8;
        if id == b"fmt " && body + 16 <= bytes.len() {
            format = u16::from_le_bytes([bytes[body], bytes[body + 1]]);
            channels = u16::from_le_bytes([bytes[body + 2], bytes[body + 3]]);
            rate = u32::from_le_bytes([
                bytes[body + 4],
                bytes[body + 5],
                bytes[body + 6],
                bytes[body + 7],
            ]);
            bits = u16::from_le_bytes([bytes[body + 14], bytes[body + 15]]);
            if format == 0xFFFE && body + 26 <= bytes.len() {
                format = u16::from_le_bytes([bytes[body + 24], bytes[body + 25]]);
                // WAVE_FORMAT_EXTENSIBLE
            }
        } else if id == b"data" {
            if channels == 0 {
                return Err("the recording has no format".into());
            }
            let end = if len == 0 || body + len > bytes.len() {
                bytes.len()
            } else {
                body + len
            };
            let data = &bytes[body..end];
            let samples: Vec<f32> = match (format, bits) {
                (3, 32) => data
                    .chunks_exact(4)
                    .map(|c| f32::from_le_bytes([c[0], c[1], c[2], c[3]]))
                    .collect(),
                (1, 16) => data
                    .chunks_exact(2)
                    .map(|c| i16::from_le_bytes([c[0], c[1]]) as f32 / 32768.0)
                    .collect(),
                _ => {
                    return Err(format!(
                        "the recording's format ({format}, {bits} bits) is not one Sluice reads"
                    ))
                }
            };
            let ch = channels as usize;
            let frames = samples.len() / ch;
            let l: Vec<f32> = (0..frames).map(|i| samples[i * ch]).collect();
            let r: Vec<f32> = (0..frames)
                .map(|i| samples[i * ch + (ch > 1) as usize])
                .collect();
            return Ok((l, r, rate));
        }
        at = body + len + (len & 1);
    }
    Err("the recording has no sound in it".into())
}

/// Records `seconds` from a PipeWire source (None: the default microphone) with pw-record. `cancel` stops it early.
pub fn record(
    source: Option<&str>,
    seconds: f64,
    cancel: &AtomicBool,
) -> Result<(Vec<f32>, Vec<f32>, u32), String> {
    let file = recording_folder().join(format!(
        "sluice-measure-{}-{}.wav",
        std::process::id(),
        seconds as u32
    ));
    let mut command = std::process::Command::new("pw-record");
    command.args([
        "--rate",
        &RATE.to_string(),
        "--channels",
        "2",
        "--format",
        "f32",
    ]);
    if let Some(source) = source.filter(|s| !s.is_empty()) {
        command.args(["--target", source]);
    }
    // pw-record's messages go to a file, not a pipe: a pipe nobody reads while it records fills up after 64 KiB of
    // warnings (a slow machine), and pw-record would then wait for ever
    let messages = file.with_extension("log");
    let stderr = std::fs::File::create(&messages)
        .map(std::process::Stdio::from)
        .unwrap_or_else(|_| std::process::Stdio::null());
    command
        .arg(&file)
        .stdin(std::process::Stdio::null())
        .stdout(std::process::Stdio::null())
        .stderr(stderr);
    let mut child = command
        .spawn()
        .map_err(|e| format!("pw-record could not be started ({e}); it comes with PipeWire"))?;
    let started = Instant::now();
    while started.elapsed() < Duration::from_secs_f64(seconds + 0.3) {
        if cancel.load(Ordering::Relaxed) {
            break;
        }
        if let Ok(Some(status)) = child.try_wait() {
            let why = std::fs::read_to_string(&messages).unwrap_or_default();
            let _ = std::fs::remove_file(&file);
            let _ = std::fs::remove_file(&messages);
            return Err(format!(
                "the recording stopped by itself ({status}): {}",
                why.trim()
            ));
        }
        std::thread::sleep(Duration::from_millis(50));
    }
    unsafe {
        libc::kill(child.id() as libc::pid_t, libc::SIGINT); // pw-record finishes the file on Ctrl+C
    }
    // it finishes the file within a moment; one that does not answer is stopped after five seconds rather than waited for
    let asked = Instant::now();
    while matches!(child.try_wait(), Ok(None)) {
        if asked.elapsed() > Duration::from_secs(5) {
            let _ = child.kill();
            let _ = child.wait();
            break;
        }
        std::thread::sleep(Duration::from_millis(20));
    }
    let _ = std::fs::remove_file(&messages);
    let bytes = std::fs::read(&file).map_err(|e| format!("the recording could not be read ({e})"));
    let _ = std::fs::remove_file(&file);
    if cancel.load(Ordering::Relaxed) {
        return Err("stopped".into());
    }
    read_wav(&bytes?)
}

/// The real default microphone, which Sluice remembered when it made its own the default (pipewire-defaults.json).
pub fn real_default_source(state_file: &Path) -> Option<String> {
    let data: Value = serde_json::from_str(&std::fs::read_to_string(state_file).ok()?).ok()?;
    data["source"]
        .as_str()
        .filter(|s| !s.is_empty())
        .map(str::to_string)
}

/// Your real headphones or speakers, which Sluice remembered when it made its own output the default (0.16.0-beta.1).
pub fn real_default_sink(state_file: &Path) -> Option<String> {
    let data: Value = serde_json::from_str(&std::fs::read_to_string(state_file).ok()?).ok()?;
    data["sink"]
        .as_str()
        .filter(|s| !s.is_empty())
        .map(str::to_string)
}

/// The player's name in PipeWire while you hear yourself (its "sluice_" is what the engine leaves alone).
const PLAYBACK_NODE: &str = "sluice_playback";

/// Where a recording of your microphone is kept while it is needed (0.16.0-beta.12): your own runtime folder, which nobody
/// else on the computer can read. It was /tmp, where every user of the computer could.
fn recording_folder() -> std::path::PathBuf {
    std::env::var_os("XDG_RUNTIME_DIR")
        .map(std::path::PathBuf::from)
        .filter(|d| d.is_dir())
        .unwrap_or_else(std::env::temp_dir)
}

/// Hear myself (0.16.0-beta.1): `seconds` of `source` recorded with pw-record, then played on `sink` with pw-play.
/// `stage` says where it is (1 recording, 2 playing); `cancel` stops either. The recording is deleted afterwards.
pub fn hear_back(
    source: &str,
    sink: &str,
    seconds: f64,
    stage: &std::sync::atomic::AtomicU8,
    cancel: &AtomicBool,
) -> Result<(), String> {
    let file = recording_folder().join(format!("sluice-hear-{}.wav", std::process::id()));
    let run = |program: &str, args: Vec<String>, limit: Option<f64>| -> Result<(), String> {
        let mut child = std::process::Command::new(program)
            .args(&args)
            .stdin(std::process::Stdio::null())
            .stdout(std::process::Stdio::null())
            .stderr(std::process::Stdio::null())
            .spawn()
            .map_err(|e| format!("{program} could not be started ({e}); it comes with PipeWire"))?;
        let started = Instant::now();
        loop {
            if cancel.load(Ordering::Relaxed)
                || limit.is_some_and(|l| started.elapsed().as_secs_f64() > l)
            {
                unsafe {
                    libc::kill(child.id() as libc::pid_t, libc::SIGINT);
                }
                let asked = Instant::now();
                while matches!(child.try_wait(), Ok(None)) {
                    if asked.elapsed() > Duration::from_secs(3) {
                        let _ = child.kill();
                        let _ = child.wait();
                        break;
                    }
                    std::thread::sleep(Duration::from_millis(20));
                }
                return Ok(());
            }
            if let Ok(Some(status)) = child.try_wait() {
                // (0.16.0-beta.2) a recording ends only when it is stopped: one that ends by itself found no source, and
                // a player that fails says so (both were taken for done, and nothing was heard, with no word why)
                if limit.is_some() {
                    return Err(format!(
                        "{program} stopped by itself ({status}): is {} there?",
                        args.get(1).map(String::as_str).unwrap_or("the device")
                    ));
                }
                if !status.success() {
                    return Err(format!(
                        "{program} could not play it ({status}): is {} there?",
                        args.get(1).map(String::as_str).unwrap_or("the device")
                    ));
                }
                return Ok(());
            }
            // (a player that never ends is stopped after the recording's length and a little more)
            if limit.is_none() && started.elapsed().as_secs_f64() > seconds + 5.0 {
                let _ = child.kill();
                let _ = child.wait();
                return Ok(());
            }
            std::thread::sleep(Duration::from_millis(30));
        }
    };
    let path = file.to_string_lossy().to_string();
    stage.store(1, Ordering::Relaxed);
    let recorded = run(
        "pw-record",
        vec![
            "--target".into(),
            source.into(),
            "--rate".into(),
            RATE.to_string(),
            "--channels".into(),
            "2".into(),
            path.clone(),
        ],
        Some(seconds),
    );
    let played = recorded.and_then(|()| {
        if cancel.load(Ordering::Relaxed) {
            return Ok(());
        }
        // (a header and nothing more: nothing came from the source)
        if std::fs::metadata(&file).map(|m| m.len()).unwrap_or(0) < 1024 {
            return Err(format!("nothing was recorded from {source}"));
        }
        stage.store(2, Ordering::Relaxed);
        run(
            "pw-play",
            vec![
                "--target".into(),
                sink.into(),
                // (0.16.0-beta.12) by a name of Sluice's own, so Sluice does not take it for an app: it was moved to
                // Desktop, and your stream heard the recording too
                "-P".into(),
                format!("{{ node.name={PLAYBACK_NODE} }}"),
                path.clone(),
            ],
            None,
        )
    });
    let _ = std::fs::remove_file(&file);
    stage.store(0, Ordering::Relaxed);
    played
}

/// Where the recording comes from: the channel's first chosen input, or your real default microphone.
pub fn source_for(devices: &[String], state_file: &Path) -> Option<String> {
    // (0.16.0-beta.12: the first microphone, your default one too. With your default microphone and another on one channel it
    // listened to the other; and what an output plays is no microphone.)
    match devices.iter().find(|d| !d.ends_with(".monitor")) {
        Some(d) if !d.is_empty() => Some(d.clone()),
        _ => real_default_source(state_file),
    }
}

/// A measurement running in the background, and what it found.
#[derive(Default)]
pub struct Job {
    pub kind: String,
    pub channel: String,
    pub started: Option<Instant>,
    pub seconds: f64,
    pub cancel: Arc<AtomicBool>,
    pub result: Option<Finding>,
}

impl Job {
    pub fn state(&self) -> Value {
        let progress = self
            .started
            .map(|t| (t.elapsed().as_secs_f64() / self.seconds.max(0.1)).min(1.0))
            .unwrap_or(0.0);
        match (&self.result, self.started) {
            (Some(r), _) => {
                json!({"state": "done", "kind": self.kind, "channel": self.channel, "result": r})
            }
            (None, Some(_)) => {
                json!({"state": "listening", "kind": self.kind, "channel": self.channel, "progress": progress})
            }
            _ => json!({"state": "idle"}),
        }
    }
}

pub fn seconds_for(kind: &str) -> f64 {
    match kind {
        "echo" => ECHO_SECONDS,
        "voice" => VOICE_SECONDS,
        _ => LISTEN_SECONDS,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn tone(freq: f64, amp: f32, seconds: f64) -> Vec<f32> {
        (0..(RATE as f64 * seconds) as usize)
            .map(|i| {
                amp * (2.0 * std::f64::consts::PI * freq * i as f64 / RATE as f64).sin() as f32
            })
            .collect()
    }

    fn hiss(amp: f32, seconds: f64, seed: u32) -> Vec<f32> {
        let mut s = seed;
        (0..(RATE as f64 * seconds) as usize)
            .map(|_| {
                s = s.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
                amp * ((s >> 8) as f32 / (1u32 << 24) as f32 * 2.0 - 1.0)
            })
            .collect()
    }

    fn none(_: &mut [Vec<f32>; 2]) {}

    #[test]
    fn percentiles_are_numpys() {
        let v = [1.0, 2.0, 3.0, 4.0];
        assert_eq!(percentile(&v, 50.0), 2.5);
        assert_eq!(percentile(&v, 100.0), 4.0);
        assert!((percentile(&v, 95.0) - 3.85).abs() < 1e-12);
    }

    #[test]
    fn a_steady_room_sets_the_gate_just_above_its_noise() {
        let n = hiss(0.01, 5.0, 7); // about -40 dB at its loud end
        let f = analyse_room(&n, &n, RATE, &none);
        assert_eq!(f["status"], "ok", "{f}");
        let t = f["value"].as_f64().unwrap();
        let noise = f["noise_db"].as_f64().unwrap();
        assert!((t - noise - 4.0).abs() < 0.11 && t > -60.0 && t < -22.0);
        assert_eq!(f["profile"].as_array().unwrap().len(), STFT_N / 2 + 1);
    }

    #[test]
    fn talking_while_measuring_is_noticed_and_silence_is_said_plainly() {
        let mut n = hiss(0.003, 5.0, 3);
        let voice = tone(220.0, 0.5, 0.4);
        n[96_000..96_000 + voice.len()].copy_from_slice(&voice);
        assert_eq!(analyse_room(&n, &n, RATE, &none)["status"], "disturbed");
        let silent = vec![0.0f32; RATE as usize * 5];
        let f = analyse_room(&silent, &silent, RATE, &none);
        assert!(f["status"] == "silent" && f["quiet_fallback"] == true && f["value"] == FLOOR_DB);
        let short = vec![0.1f32; 1000];
        assert_eq!(analyse_room(&short, &short, RATE, &none)["reason"], "short");
    }

    #[test]
    fn a_loud_room_stops_at_the_ceiling_and_a_quiet_one_at_the_floor() {
        let loud = hiss(0.3, 5.0, 9);
        let f = analyse_room(&loud, &loud, RATE, &none);
        assert!(f["status"] == "too_loud" && f["value"] == CEILING_DB);
        let quiet = hiss(0.0002, 5.0, 4);
        let f = analyse_room(&quiet, &quiet, RATE, &none);
        assert!(f["status"] == "quiet_room" && f["value"] == FLOOR_DB);
        // the effects ahead of the gate count: a gain of +20 dB makes the quiet room an ordinary one
        let boost = |a: &mut [Vec<f32>; 2]| a.iter_mut().flatten().for_each(|v| *v *= 10.0);
        let f = analyse_room(&quiet, &quiet, RATE, &boost);
        assert_eq!(f["status"], "ok", "{f}");
    }

    #[test]
    fn a_clap_with_an_echo_gives_its_time() {
        // a clap, then an echo dying away at 60 dB in 0.6 s, over a quiet room
        let mut l = hiss(0.0001, 4.0, 11);
        let start = RATE as usize;
        let decay = hiss(0.9, 1.5, 5);
        for (i, v) in decay.iter().enumerate() {
            let t = i as f64 / RATE as f64;
            l[start + i] += v * 10f32.powf((-60.0 * t / 0.6) as f32 / 20.0);
        }
        let f = analyse_echo(&l, &l, RATE);
        assert_eq!(f["status"], "ok", "{f}");
        let rt = f["value"].as_f64().unwrap();
        assert!((rt - 0.6).abs() < 0.15, "measured {rt} s");
        let quiet = hiss(0.001, 4.0, 2);
        assert_eq!(analyse_echo(&quiet, &quiet, RATE)["status"], "no_clap");
        let silent = vec![0.0f32; RATE as usize * 4];
        assert_eq!(analyse_echo(&silent, &silent, RATE)["status"], "silent");
    }

    /// Speech-like: bursts of a tone with pauses of room noise between.
    fn talking(amp: f32) -> Vec<f32> {
        let mut out = hiss(0.0005, 6.0, 8);
        let word = tone(180.0, amp, 0.25);
        let mut at = (0.6 * RATE as f64) as usize;
        while at + word.len() < out.len() {
            for (i, v) in word.iter().enumerate() {
                out[at + i] += v;
            }
            at += (0.4 * RATE as f64) as usize;
        }
        out
    }

    #[test]
    fn a_quiet_voice_is_told_to_come_up_and_a_loud_one_to_go_down() {
        let quiet = talking(0.02);
        let f = analyse_voice(&quiet, &quiet, RATE);
        assert_eq!(f["status"], "too_quiet", "{f}");
        assert!(f["value"].as_f64().unwrap() >= 3.0);
        let loud = talking(0.95);
        let f = analyse_voice(&loud, &loud, RATE);
        assert_eq!(f["status"], "too_loud", "{f}");
        assert!(f["value"].as_f64().unwrap() <= -1.5);
        let good = talking(0.14);
        let f = analyse_voice(&good, &good, RATE);
        assert_eq!(f["status"], "ok", "{f}");
        let room = hiss(0.01, 6.0, 1);
        assert_eq!(analyse_voice(&room, &room, RATE)["status"], "no_speech");
    }

    #[test]
    fn wav_files_are_read_as_pw_record_writes_them() {
        let samples: Vec<f32> = vec![0.5, -0.5, 0.25, -0.25];
        let mut wav = b"RIFF\0\0\0\0WAVEfmt ".to_vec();
        wav.extend(16u32.to_le_bytes());
        wav.extend(3u16.to_le_bytes()); // float
        wav.extend(2u16.to_le_bytes());
        wav.extend(48_000u32.to_le_bytes());
        wav.extend((48_000u32 * 8).to_le_bytes());
        wav.extend(8u16.to_le_bytes());
        wav.extend(32u16.to_le_bytes());
        wav.extend(b"data");
        wav.extend(0u32.to_le_bytes()); // (the length not written: read to the end)
        for s in &samples {
            wav.extend(s.to_le_bytes());
        }
        let (l, r, rate) = read_wav(&wav).unwrap();
        assert_eq!((l, r, rate), (vec![0.5, 0.25], vec![-0.5, -0.25], 48_000));
        assert!(read_wav(b"not a wav").is_err());
    }

    #[test]
    fn the_recording_comes_from_the_channels_input_or_your_real_microphone() {
        let dir = std::env::temp_dir().join(format!("sluice-measure-test-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let state = dir.join("pipewire-defaults.json");
        std::fs::write(&state, r#"{"source": "alsa_input.usb-mic", "sink": "x"}"#).unwrap();
        assert_eq!(
            source_for(&["alsa_input.webcam".into()], &state).as_deref(),
            Some("alsa_input.webcam")
        );
        assert_eq!(
            source_for(&["".into()], &state).as_deref(),
            Some("alsa_input.usb-mic")
        );
        assert_eq!(source_for(&[], &dir.join("missing.json")), None);
        // (0.16.0-beta.12: the first microphone, your default one too; never what an output plays)
        let both = ["".to_string(), "alsa_input.webcam".to_string()];
        assert_eq!(source_for(&both, &state), source_for(&["".into()], &state));
        let sound = [
            "alsa_output.x.monitor".to_string(),
            "alsa_input.webcam".into(),
        ];
        assert_eq!(
            source_for(&sound, &state).as_deref(),
            Some("alsa_input.webcam")
        );
        std::fs::remove_dir_all(&dir).unwrap();
    }
}
