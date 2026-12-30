// SPDX-License-Identifier: GPL-3.0-or-later
//! The mixer as the window sees it: the settings (channels, mixes, choices) as JSON for QML, and the changes the window
//! makes, written back to the settings file. Unknown keys are kept as they are.

use std::path::PathBuf;
use std::pin::Pin;
use std::sync::OnceLock;

use cxx_qt::CxxQtType;
use cxx_qt_lib::QString;
use serde_json::Value;

const DEMO: &str = include_str!("demo.json");
/// What a fresh Sluice starts with, and what "Reset all settings" goes back to (0.15.0-beta.29: both used the demo's
/// settings, so a new install was stuck in the demo and a reset brought the demo's Elgato mic and apps).
pub(crate) const FRESH: &str = include_str!("fresh.json");

#[derive(Default, Debug)]
struct Start {
    demo: bool,
    minimized: bool,
    no_audio: bool,
    snapshot: String,
    data_dir: String,
}

static START: OnceLock<Start> = OnceLock::new();
/// The engine (none in the demo or with --no-audio), kept here so the program can stop it after the window closes.
static ENGINE: std::sync::Mutex<Option<crate::engine::EngineHandle>> = std::sync::Mutex::new(None);

/// Set by SIGTERM or SIGINT (a logout, `kill`, Ctrl+C) or when SLUICE_QUIT_AFTER's seconds are up: the window quits as
/// if closed, so what Sluice changed is given back.
static QUIT: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

extern "C" fn on_signal(_: libc::c_int) {
    QUIT.store(true, std::sync::atomic::Ordering::Relaxed); // (only an atomic store: safe in a signal handler)
}

/// Set when the window's mixer object is made: the window loaded. (Without it, the window failed to load: see main.)
pub static WINDOW_UP: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
/// Set once the window's loop has ended (the engine is being stopped).
pub static LEFT_LOOP: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

pub fn install_quit_signals() {
    unsafe {
        libc::signal(libc::SIGTERM, on_signal as *const () as libc::sighandler_t);
        libc::signal(libc::SIGINT, on_signal as *const () as libc::sighandler_t);
    }
    if let Some(seconds) = std::env::var("SLUICE_QUIT_AFTER")
        .ok()
        .and_then(|v| v.parse::<f64>().ok())
    {
        std::thread::spawn(move || {
            std::thread::sleep(std::time::Duration::from_secs_f64(seconds.max(0.0)));
            QUIT.store(true, std::sync::atomic::Ordering::Relaxed);
        });
    }
}

/// Set by restart(): once the window has closed and the engine given back what it changed, Sluice starts again.
pub static RESTART: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

pub fn stop_engine() {
    if let Ok(mut o) = OBS.lock() {
        o.take();
    }
    let engine = ENGINE.lock().ok().and_then(|mut e| e.take());
    if let Some(e) = engine {
        e.stop();
    }
    // (0.16.0-beta.12: after the engine. A Sluice opened again while this one was still giving your devices back took them at
    // the same moment; it asks this socket first, and now waits until this one is done.)
    if let Ok(mut l) = LISTENER.lock() {
        if let Some(mut listener) = l.take() {
            listener.close();
        }
    }
}

/// Measure my room, its echo, or Check my voice level: the one running now, and what it found.
static MEASURE: std::sync::Mutex<Option<crate::measure::Job>> = std::sync::Mutex::new(None);
static MIC_MUTED: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
static HEAR_BROADCAST: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
/// A dial is being dragged or turned (0.15.0-beta.22): each change goes to the engine at once, but it is saved, and given to
/// the rest of the window, once, when the dial is let go. Every step used to write the settings file and make the whole
/// window read every setting again, dozens of times a second, and the dials flickered.
static HOLD: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
/// Something changed while a dial was held.
static HELD_CHANGE: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
/// The connection to OBS (none in the demo, or when switched off).
static OBS: std::sync::Mutex<Option<crate::obs::Obs>> = std::sync::Mutex::new(None);
/// The control socket (sluice ctl, Stream Deck buttons), opened with the window.
static LISTENER: std::sync::Mutex<Option<sluice_dsp::service::control::Listener>> =
    std::sync::Mutex::new(None);

fn engine_settings(data: &Value) -> crate::engine::Settings {
    let mut s = crate::engine::Settings::from_json(data);
    s.mic_muted = MIC_MUTED.load(std::sync::atomic::Ordering::Relaxed);
    s.hear_broadcast = HEAR_BROADCAST.load(std::sync::atomic::Ordering::Relaxed);
    s
}

/// Channels heard for a moment without their effects (0.15.0-beta.21; never saved): "original" (Hold to compare: the
/// whole chain off), "compare" (the two reducers off, to hear what they do) or "solo:<effect id>" (only that effect on).
static PREVIEW: std::sync::Mutex<std::collections::BTreeMap<String, String>> =
    std::sync::Mutex::new(std::collections::BTreeMap::new());

fn send_to_engine(data: &Value) {
    let preview = PREVIEW.lock().map(|p| p.clone()).unwrap_or_default();
    let shown;
    let data = if preview.is_empty() {
        data
    } else {
        let mut copy = data.clone();
        for c in copy["channels"].as_array_mut().into_iter().flatten() {
            let Some(what) = c["id"].as_str().and_then(|id| preview.get(id)).cloned() else {
                continue;
            };
            for e in c["effects"].as_array_mut().into_iter().flatten() {
                let kind = e["type"].as_str().unwrap_or("");
                let id = e["id"].as_str().unwrap_or("");
                // ("solo:<id>", 0.16.0-beta.1: Voice › Advanced's S, only that effect heard)
                let solo_other = what.strip_prefix("solo:").is_some_and(|keep| keep != id);
                if what == "original"
                    || solo_other
                    || (what == "compare" && (kind == "echo_reducer" || kind == "noise_reducer"))
                {
                    e["bypass"] = Value::from(true);
                }
            }
        }
        shown = copy;
        &shown
    };
    if let Ok(e) = ENGINE.lock() {
        if let Some(e) = e.as_ref() {
            e.settings(engine_settings(data));
        }
    }
}

/// Reads the command line once, before the window is made.
pub fn configure_from_args(args: &[String]) {
    let mut start = Start {
        demo: args.iter().any(|a| a == "--demo"),
        minimized: args.iter().any(|a| a == "--minimized"),
        ..Default::default()
    };
    if args.iter().any(|a| a == "--debug") {
        // every detail to the log (the levels and the links, each change)
        std::env::set_var("SLUICE_DEBUG_LEVELS", "1");
        std::env::set_var("SLUICE_DEBUG_ROUTING", "1");
    }
    if args.iter().any(|a| a == "--reset") && !start.demo {
        // fresh settings: the old file is kept with the backups (0.15.0-beta.29: it was config.json.bak, beside them)
        let path = config_path();
        let now = sluice_dsp::service::settings::now_seconds();
        match sluice_dsp::service::settings::backup_as(&path, "reset", now) {
            Ok(Some(kept)) => match std::fs::remove_file(&path) {
                Ok(()) => crate::note!(
                    "sluice: --reset: your settings are kept as {}",
                    kept.display()
                ),
                Err(e) => crate::note!("sluice: --reset: could not start fresh ({e})"),
            },
            Ok(None) => {}
            Err(e) => crate::note!(
                "sluice: --reset: could not keep your settings aside, so they stay ({e})"
            ),
        }
    }
    start.snapshot = std::env::var("SLUICE_SNAPSHOT").unwrap_or_default();
    start.data_dir = data_dir().to_string_lossy().into_owned();
    let _ = START.set(start);
}

/// A file in Sluice's data folder.
pub fn data_path(name: &str) -> PathBuf {
    PathBuf::from(&start().data_dir).join(name)
}

fn start() -> &'static Start {
    START.get_or_init(Start::default)
}

/// Sluice's data folder (the pictures, the fonts): $SLUICE_DATA, then beside the program (installed), then the source tree.
use crate::paths::data_dir;

/// A path from a file dialog (file:///...) or typed.
fn local_path(text: &str) -> PathBuf {
    let raw = text.strip_prefix("file://").unwrap_or(text);
    let raw = match raw.strip_prefix("localhost/") {
        Some(_) if raw.len() < text.len() => &raw["localhost".len()..],
        _ => raw,
    };
    // (a file dialog writes spaces and other characters as %20 and so on)
    let mut bytes = vec![];
    let mut it = raw.bytes();
    while let Some(b) = it.next() {
        if b == b'%' {
            let hex: Vec<u8> = it.by_ref().take(2).collect();
            if let Some(v) = std::str::from_utf8(&hex)
                .ok()
                .and_then(|h| u8::from_str_radix(h, 16).ok())
            {
                bytes.push(v);
                continue;
            }
            bytes.push(b);
            bytes.extend(hex);
        } else {
            bytes.push(b);
        }
    }
    PathBuf::from(String::from_utf8_lossy(&bytes).to_string())
}

/// A settings file, checked as the Python window checked it: Sluice's settings, of the same settings version.
pub fn read_settings_file(path: &std::path::Path, version: Option<i64>) -> Result<Value, String> {
    let text = std::fs::read_to_string(path)
        .map_err(|e| format!("That file could not be read as settings ({e})."))?;
    let data: Value = serde_json::from_str(&text)
        .map_err(|e| format!("That file could not be read as settings ({e})."))?;
    let channels_ok = data["channels"].as_array().is_some_and(|c| !c.is_empty());
    let version_ok = version.is_none() || data["version"].as_i64() == version;
    if !data.is_object() || !channels_ok || !version_ok {
        return Err("That file does not look like Sluice settings, so nothing was changed.".into());
    }
    let mut data = data;
    let mut fixed = sluice_dsp::service::settings::check(&mut data);
    fixed.extend(complete(&mut data));
    for what in fixed {
        crate::note!("sluice: settings in {}: {what}", path.display());
    }
    Ok(data)
}

/// What Sluice cannot do without, put back from a fresh Sluice's settings when a file lacks it (0.16.0-beta.12): any channel at
/// all, Desktop (the default output while Sluice runs), You and Stream. Without them there was no sound and no word why.
pub fn complete(data: &mut Value) -> Vec<String> {
    let fresh: Value = serde_json::from_str(FRESH).unwrap_or(Value::Null);
    let mut out = vec![];
    if !data.is_object() {
        return out;
    }
    if data["version"].as_i64().is_none() {
        data["version"] = fresh["version"].clone();
    }
    if data["channels"].as_array().is_none_or(|c| c.is_empty()) {
        data["channels"] = fresh["channels"].clone();
        out.push("there were no channels (a fresh Sluice's are used)".to_string());
    }
    for (list, ids) in [
        ("channels", &[crate::engine::DESKTOP][..]),
        (
            "mixes",
            &[crate::engine::MONITOR, crate::engine::STREAM][..],
        ),
    ] {
        if !data[list].is_array() {
            data[list] = Value::Array(vec![]);
        }
        for id in ids {
            let has = |l: &Value| {
                l.as_array()
                    .and_then(|a| a.iter().find(|x| x["id"] == *id).cloned())
            };
            if has(&data[list]).is_none() {
                if let (Some(one), Some(all)) = (has(&fresh[list]), data[list].as_array_mut()) {
                    all.push(one);
                    out.push(format!("{id} was missing from the {list}, and is back"));
                }
            }
        }
    }
    out
}

/// Settings from an older Sluice brought up to date: one of each effect, and where each voice started. True when anything
/// changed.
fn bring_up_to_date(data: &mut Value, presets: &std::path::Path) -> bool {
    let mut tidied = false;
    for (channel, n) in crate::edit::single_effects(data) {
        crate::note!(
            "sluice: {channel}: {n} extra copies of its effects taken off (made by a drag before 0.16.0-beta.10)"
        );
        tidied = true;
    }
    for what in crate::presets::tidy(data, &crate::presets::load_mine(presets)) {
        crate::note!("sluice: voice: {what} (kept once, for settings from before 0.16.0-beta.2)");
        tidied = true;
    }
    tidied
}

/// The settings as Sluice starts (load_settings).
#[derive(Debug, Default)]
pub struct Loaded {
    pub data: Value,
    /// they cannot be reached at all (not allowed, a broken disk): the demo is shown and nothing is written
    pub problem: String,
    /// a word for the window: damaged settings were put aside, and which ones are used instead
    pub said: String,
    /// to be saved at once (a first start, or put right)
    pub save: bool,
}

/// Reads the settings file. (0.16.0-beta.12) One that is damaged (empty after a power cut, half written, not settings at all) is
/// put aside as config.unreadable.json and the newest of the saved earlier versions is used, or a fresh Sluice's. It was
/// meant to show the demo with a Reset button, but the window had no settings at all then: it stayed empty, carried no
/// sound and could not be closed.
pub fn load_settings(path: &std::path::Path) -> Loaded {
    let fresh = || serde_json::from_str(FRESH).unwrap_or(Value::Null);
    let bytes = match std::fs::read(path) {
        Ok(b) => b,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => {
            return Loaded {
                data: fresh(),
                save: true,
                ..Default::default()
            }
        }
        // (not one that is only not there: it was taken for a first start, and fresh settings were saved over yours)
        Err(e) => {
            return Loaded {
                data: serde_json::from_str(DEMO).unwrap_or(Value::Null),
                problem: format!(
                    "Your settings could not be read ({e}); the demo mixer is shown and nothing is saved."
                ),
                ..Default::default()
            }
        }
    };
    let why = match serde_json::from_slice::<Value>(&bytes) {
        Ok(mut data) if data.is_object() => {
            let mut fixed = sluice_dsp::service::settings::check(&mut data);
            let missing = complete(&mut data);
            let save = !missing.is_empty();
            fixed.extend(missing);
            for what in fixed {
                crate::note!("sluice: settings: {what}");
            }
            return Loaded {
                data,
                save,
                ..Default::default()
            };
        }
        Ok(_) => "they are not a set of named values".to_string(),
        Err(e) => e.to_string(),
    };
    let aside = path.with_file_name("config.unreadable.json");
    if let Err(e) = std::fs::rename(path, &aside) {
        return Loaded {
            data: serde_json::from_str(DEMO).unwrap_or(Value::Null),
            problem: format!(
                "Your settings are damaged and could not be put aside ({e}); the demo mixer is shown and nothing is saved."
            ),
            ..Default::default()
        };
    }
    let earlier = sluice_dsp::service::settings::list_backups(path)
        .into_iter()
        .find_map(|p| read_settings_file(&p, None).ok().map(|d| (d, p)));
    let (data, used) = match earlier {
        Some((data, p)) => (
            data,
            format!("the ones saved {}", backup_label(&p).replace("  ", " ")),
        ),
        None => (
            fresh(),
            "a fresh Sluice's (there were no earlier ones)".into(),
        ),
    };
    crate::note!(
        "sluice: settings: damaged ({why}); put aside as config.unreadable.json, and used {used}"
    );
    Loaded {
        data,
        said: format!(
            "Your settings file was damaged, so Sluice uses {used}.\n\nThe damaged file is kept as config.unreadable.json in the settings folder. Earlier settings are in Settings › Backup and reset."
        ),
        save: true,
        ..Default::default()
    }
}

/// What load_settings had to say, until the window has asked for it (start_note).
static START_NOTE: std::sync::Mutex<String> = std::sync::Mutex::new(String::new());

/// "Dec 08, 07:05  (6 channels) · before 0.15.0-beta.17" for config-20261208-070512[-before-0.15.0-beta.17].json.
pub fn backup_label(path: &std::path::Path) -> String {
    const MONTHS: [&str; 12] = [
        "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
    ];
    let stem = path.file_stem().and_then(|s| s.to_str()).unwrap_or("");
    let stamp = stem.strip_prefix("config-").unwrap_or(stem);
    let when = (|| {
        let month: usize = stamp.get(4..6)?.parse().ok()?;
        Some(format!(
            "{} {}, {}:{}",
            MONTHS.get(month.checked_sub(1)?)?,
            stamp.get(6..8)?,
            stamp.get(9..11)?,
            stamp.get(11..13)?
        ))
    })()
    .unwrap_or_else(|| stem.to_string());
    let count = std::fs::read_to_string(path)
        .ok()
        .and_then(|t| serde_json::from_str::<Value>(&t).ok())
        .and_then(|d| d["channels"].as_array().map(|c| c.len()))
        .unwrap_or(0);
    let mut label = format!("{when}  ({count} channels)");
    if let Some((_, version)) = stem.rsplit_once("-before-") {
        label.push_str(&format!("  · before {version}"));
    }
    label
}

/// The values a setting may take (the Python window's model checked the same).
pub fn setting_allowed(key: &str, value: &Value) -> bool {
    match key {
        // (0: automatic, PipeWire's own: 0.15.0-beta.29)
        "buffer_frames" => value
            .as_u64()
            .is_some_and(|v| v == 0 || crate::engine::BUFFER_CHOICES.contains(&(v as u32))),
        "live_bar" => ["never", "live", "always"].contains(&value.as_str().unwrap_or("")),
        "live_bar_at" => value.as_array().is_some_and(|a| {
            a.len() == 2
                && a.iter()
                    .all(|v| v.as_f64().is_some_and(|f| (0.0..=1.0).contains(&f)))
        }),
        "skipped_version" => value.as_str().is_some_and(|v| v.len() <= 40),
        "mic_auto_skip" => value.as_array().is_some_and(|a| {
            a.len() <= 50
                && a.iter()
                    .all(|v| v.as_str().is_some_and(|s| !s.is_empty() && s.len() <= 80))
        }),
        _ => true,
    }
}

/// What went wrong with an update, in a sentence (0.15.0-beta.29: the network library's own message was shown, a long line
/// with a web address that did not wrap). The whole error is in the log.
pub(crate) fn friendly_update_error(doing: &str, e: &str) -> String {
    let low = e.to_lowercase();
    let why = if [
        "dns",
        "resolve",
        "connect",
        "network is unreachable",
        "no route",
    ]
    .iter()
    .any(|w| low.contains(w))
    {
        "Sluice could not reach GitHub. Check that this computer is online, then try again."
    } else if low.contains("timed out") || low.contains("timeout") {
        "GitHub took too long to answer. Try again in a minute."
    } else if low.contains("403") || low.contains("429") || low.contains("rate limit") {
        "GitHub is not answering Sluice just now (too many checks from this network). Try again in an hour."
    } else if low.contains("signature")
        || low.contains("minisig")
        || low.contains("checksum")
        || low.contains("sha256")
    {
        "The download did not match its signature, so it was not put in. Nothing changed; try again later."
    } else if low.contains("space") || low.contains("permission") || low.contains("read-only") {
        "Sluice could not write the update to its folder (no room, or not allowed). Nothing changed."
    } else {
        "Something went wrong; the log has the details (Settings › Help › Report a problem includes it). Nothing changed."
    };
    format!("Could not {doing}. {why}")
}

/// The command-line program beside the window (bin/sluice-cli).
fn cli_program() -> PathBuf {
    std::env::current_exe()
        .ok()
        .and_then(|e| e.canonicalize().ok())
        .and_then(|e| e.parent().map(|d| d.join("sluice-cli")))
        .unwrap_or_else(|| PathBuf::from("sluice-cli"))
}

/// The settings file, as model.config_path() has it.
pub use crate::paths::config_path;

/// Writes the settings whole or not at all (a temporary file, then a rename), readable by you alone.
fn write_settings(path: &std::path::Path, data: &Value) -> std::io::Result<()> {
    if let Some(dir) = path.parent() {
        std::fs::create_dir_all(dir)?;
    }
    let text = serde_json::to_string_pretty(data).map_err(std::io::Error::other)?;
    // the file being replaced is kept as one of the last few versions (every 15 minutes at most), for Settings › Backup
    // and reset › Go back to earlier settings; a backup that cannot be made never stops the save
    let now = sluice_dsp::service::settings::now_seconds();
    if let Err(e) = sluice_dsp::service::settings::make_backup(
        path,
        &format!("{text}\n"),
        now,
        sluice_dsp::service::settings::BACKUPS_KEPT,
    ) {
        crate::note!("sluice: could not keep a backup of the settings: {e}");
    }
    write_whole(path, &text)
}

/// Settings written to a file of your choice (Export). (0.16.0-beta.12: apart from write_settings, which keeps the file being
/// replaced: exporting over an earlier export made a "backups" folder beside it, in your home folder.)
fn write_whole(path: &std::path::Path, text: &str) -> std::io::Result<()> {
    use std::io::Write;
    use std::os::unix::fs::OpenOptionsExt;
    let tmp = path.with_extension("json.tmp");
    let mut file = std::fs::OpenOptions::new()
        .write(true)
        .create(true)
        .truncate(true)
        .mode(0o600)
        .open(&tmp)?;
    file.write_all(text.as_bytes())?;
    file.write_all(b"\n")?;
    file.sync_all()?;
    std::fs::rename(&tmp, path).inspect_err(|_| {
        let _ = std::fs::remove_file(&tmp);
    })
}

// (0.15.0-beta.22: mixer.rs was 2,200 lines; its parts by area are in files of their own)
mod care;
mod control;
mod effects;
mod obs_apps;
use care::*;

#[cxx_qt::bridge]
pub mod qobject {
    unsafe extern "C++" {
        include!("cxx-qt-lib/qstring.h");
        type QString = cxx_qt_lib::QString;
    }

    extern "RustQt" {
        #[qobject]
        #[qml_element]
        #[qproperty(QString, state)]
        #[qproperty(QString, data_dir)]
        #[qproperty(QString, snapshot)]
        #[qproperty(QString, snapshot_view)]
        #[qproperty(QString, version)]
        #[qproperty(bool, demo)]
        #[qproperty(bool, minimized)]
        #[qproperty(QString, problem)]
        type Mixer = super::MixerRust;

        /// A dial is held (true) or let go (false): see HOLD.
        #[qinvokable]
        fn hold(self: Pin<&mut Mixer>, on: bool);
        /// Sets a channel's level in a mix (dB), and saves.
        #[qinvokable]
        fn set_level(self: Pin<&mut Mixer>, channel: &QString, mix: &QString, db: f64);
        #[qinvokable]
        fn set_mute(self: Pin<&mut Mixer>, channel: &QString, mix: &QString, muted: bool);
        #[qinvokable]
        fn set_linked(self: Pin<&mut Mixer>, channel: &QString, linked: bool);
        #[qinvokable]
        fn set_effect_bypass(
            self: Pin<&mut Mixer>,
            channel: &QString,
            effect: &QString,
            bypass: bool,
        );
        #[qinvokable]
        fn set_mix_mute(self: Pin<&mut Mixer>, mix: &QString, muted: bool);
        #[qinvokable]
        fn choose_setting(self: Pin<&mut Mixer>, key: &QString, value_json: &QString);
        /// The latest levels and status from the engine, as JSON ("" without an engine).
        #[qinvokable]
        fn live(self: &Mixer) -> QString;
        /// One of the edits in edit.rs, by name, with its arguments as a JSON list; returns its result ("" or an id).
        #[qinvokable]
        fn edit(self: Pin<&mut Mixer>, op: &QString, args_json: &QString) -> QString;
        /// "Mute my microphone": every microphone channel silent, its own device too (not saved: Sluice starts unmuted).
        #[qinvokable]
        fn set_mic_muted(self: Pin<&mut Mixer>, muted: bool);
        #[qinvokable]
        fn mic_muted(self: &Mixer) -> bool;
        /// What the window should say once as it opens (damaged settings put aside), or "".
        #[qinvokable]
        fn start_note(self: &Mixer) -> QString;
        /// This version's part of the changelog Sluice carries (data/CHANGELOG.md), for What's new.
        #[qinvokable]
        fn whats_new(self: &Mixer, all: bool) -> QString;
        /// Measure my room ("room"), its echo ("echo") or Check my voice level ("voice") on a channel: starts listening to
        /// its microphone; returns "" or why it cannot.
        #[qinvokable]
        fn measure_start(self: &Mixer, kind: &QString, channel_id: &QString) -> QString;
        /// {"state": "idle" | "listening" (with "progress") | "done" (with "result")} as JSON.
        #[qinvokable]
        fn measure_state(self: &Mixer) -> QString;
        #[qinvokable]
        fn measure_cancel(self: &Mixer);
        /// Uses what was found: the gate's threshold (and the Noise Reducer's start), the Echo Reducer's room time, or the
        /// Gain effect (added if there is none); returns what changed, in a sentence.
        #[qinvokable]
        fn measure_use(self: Pin<&mut Mixer>) -> QString;
        /// "Hear my stream" (Ctrl+H): the headphones play the Broadcast mix, to check what the audience hears.
        #[qinvokable]
        fn set_hear_broadcast(self: &Mixer, on: bool);
        #[qinvokable]
        fn hear_broadcast(self: &Mixer) -> bool;
        /// "I heard a glitch" (Ctrl+Shift+G): a mark in the log with the audio's state now, for the bug report.
        #[qinvokable]
        fn mark_glitch(self: &Mixer) -> QString;
        /// "Refresh devices and apps": the devices and apps looked at again, the links made again.
        #[qinvokable]
        fn refresh_audio(self: &Mixer);
        /// "Reset all settings to the defaults": yours are kept with the backups; returns what happened.
        #[qinvokable]
        fn reset_settings(self: Pin<&mut Mixer>) -> QString;
        /// A folder of yours as a file:// address: "settings" or "logs".
        #[qinvokable]
        fn folder(self: &Mixer, kind: &QString) -> QString;
        /// Help › Set up your apps: {"problems", "cards"} as JSON (appsetup.rs), from what plays and records now.
        #[qinvokable]
        fn app_setup(self: &Mixer) -> QString;
        /// Settings › Backup and reset: writes them to a file you choose; returns what happened, in a sentence.
        #[qinvokable]
        fn export_settings(self: &Mixer, path: &QString) -> QString;
        /// Reads a settings file and uses it at once (yours are kept with the backups); returns what happened.
        #[qinvokable]
        fn import_settings(self: Pin<&mut Mixer>, path: &QString) -> QString;
        /// The earlier versions kept, newest first: [{"path", "label"}] as JSON.
        #[qinvokable]
        fn backups(self: &Mixer) -> QString;
        /// Runs the command-line program beside the window (bin/sluice-cli) with these arguments (a JSON list) and returns
        /// what it said: the setup check, the uninstall list, start at login.
        #[qinvokable]
        fn cli(self: &Mixer, args_json: &QString) -> QString;
        /// What logging in does now: "off", "window" or "minimized".
        #[qinvokable]
        fn autostart_state(self: &Mixer) -> QString;
        /// Removes Sluice once this window has closed (the command-line program does it, and says what it did in the log).
        #[qinvokable]
        fn uninstall_after_quit(self: &Mixer, keep_settings: bool);
        /// Answers what came in on the control socket and sends the meters to programs watching; returns the command
        /// names that ask the window for something ("show", "on-air"), comma-separated.
        #[qinvokable]
        fn poll_control(self: Pin<&mut Mixer>) -> QString;
        /// The bug report, cleaned, for showing before it is saved; `extra` is what only the window's QML knows (its
        /// layout, the voice, Solo, the tray), put in before the log (0.16.0-beta.2: it came after the log, at the end).
        #[qinvokable]
        fn report_text(self: &Mixer, extra: &QString) -> QString;
        /// Saves the report text in your home folder; returns where (or why not).
        #[qinvokable]
        fn save_report(self: &Mixer, text: &QString) -> QString;
        /// Looks for an update in the background; the answer comes from update_state() (JSON).
        #[qinvokable]
        fn check_for_update(self: &Mixer, download: bool);
        /// The daily check (Settings › Updates): the same, passing over a version you chose to skip.
        #[qinvokable]
        fn check_daily(self: &Mixer, download: bool);
        #[qinvokable]
        fn update_state(self: &Mixer) -> QString;
        /// Goes back to the version before the last update (the window then restarts).
        #[qinvokable]
        fn go_back(self: Pin<&mut Mixer>) -> QString;
        /// Starts Sluice again (to put an update in) and quits this one.
        #[qinvokable]
        fn restart(self: &Mixer);
        /// OBS: {"status", "detail", "version", "streaming", "recording", "sources": [...]} as JSON ("" without it).
        #[qinvokable]
        fn obs_state(self: &Mixer) -> QString;
        #[qinvokable]
        fn obs_set_mute(self: &Mixer, source: &QString, muted: bool);
        #[qinvokable]
        fn obs_use_its_mic(self: &Mixer) -> i32;
        #[qinvokable]
        fn obs_open_again(self: &Mixer, names: &QString);
        /// The programs and games installed (catalog.rs), as JSON: [{name, key, kind}], sorted by name (0.15.0-beta.21).
        /// `again`: look on disk again (a program installed since).
        #[qinvokable]
        fn installed_apps(self: &Mixer, again: bool) -> QString;
        /// The Effects window's choices for a channel, as JSON: {rooms, styles: [[name, note]], room, style ("" when a value
        /// was moved), mine: [names], preview: "" | "original" | "compare"} (0.15.0-beta.21).
        #[qinvokable]
        fn presets(self: &Mixer, channel: &QString) -> QString;
        /// Apply a choice: axis "room", "style" or "mine".
        #[qinvokable]
        fn apply_preset(self: Pin<&mut Mixer>, channel: &QString, axis: &QString, name: &QString);
        /// Keep the channel's effects as one of your presets; says what happened.
        #[qinvokable]
        fn save_preset(self: &Mixer, channel: &QString, name: &QString) -> QString;
        #[qinvokable]
        fn delete_preset(self: &Mixer, name: &QString);
        /// The three voice dials of a channel (presets::voice_summary), as JSON (0.16.0-beta.1).
        #[qinvokable]
        fn voice(self: &Mixer, channel: &QString) -> QString;
        /// Hear myself (0.16.0-beta.1): records five seconds of the channel as it comes out of its effects, then plays
        /// it on your headphones; returns "" or why it cannot.
        #[qinvokable]
        fn hear_myself(self: &Mixer, channel: &QString) -> QString;
        /// Hear what your viewers would (0.16.0-beta.18): the same with five seconds of your stream.
        #[qinvokable]
        fn hear_stream(self: &Mixer) -> QString;
        /// {"state": "idle" | "recording" | "playing", "progress": 0..1, "error"} as JSON.
        #[qinvokable]
        fn hear_myself_state(self: &Mixer) -> QString;
        /// Hear a channel without its effects ("original") or without its reducers ("compare"), or as set (""). Never saved.
        #[qinvokable]
        fn set_preview(self: Pin<&mut Mixer>, channel: &QString, what: &QString);
        /// An OBS source's fader, in dB (0.15.0-beta.21).
        #[qinvokable]
        fn obs_set_volume(self: &Mixer, source: &QString, db: f64);
        /// Whether you hear an OBS source (Monitor and Output) (0.15.0-beta.21).
        #[qinvokable]
        fn obs_set_hear(self: &Mixer, source: &QString, hear: bool);
        /// Whether Sluice was asked to quit (a signal, or SLUICE_QUIT_AFTER).
        #[qinvokable]
        fn should_quit(self: &Mixer) -> bool;
        /// Starts the thread that tells the window when there is something to do (0.15.0-beta.22): see pulse().
        #[qinvokable]
        fn start_pulse(self: Pin<&mut Mixer>);
        /// Sluice was asked to quit.
        #[qsignal]
        fn quit_asked(self: Pin<&mut Mixer>);
        /// The control socket asked the window for something ("show", "on-air"), comma-separated.
        #[qsignal]
        fn control_asked(self: Pin<&mut Mixer>, asked: QString);
        /// The updater has news (update_state()).
        #[qsignal]
        fn update_changed(self: Pin<&mut Mixer>);
    }

    impl cxx_qt::Initialize for Mixer {}
    impl cxx_qt::Threading for Mixer {}
}

pub struct MixerRust {
    state: QString,
    data_dir: QString,
    snapshot: QString,
    snapshot_view: QString,
    version: QString,
    demo: bool,
    minimized: bool,
    problem: QString,
    data: Value,
}

impl Default for MixerRust {
    fn default() -> Self {
        Self {
            state: QString::default(),
            data_dir: QString::default(),
            snapshot: QString::default(),
            snapshot_view: QString::default(),
            version: QString::from(env!("SLUICE_VERSION")),
            demo: false,
            minimized: false,
            problem: QString::default(),
            data: Value::Null,
        }
    }
}

impl cxx_qt::Initialize for qobject::Mixer {
    fn initialize(mut self: Pin<&mut Self>) {
        WINDOW_UP.store(true, std::sync::atomic::Ordering::Relaxed);
        let start = start();
        let Loaded {
            mut data,
            problem,
            said,
            mut save,
        } = if start.demo {
            Loaded {
                data: serde_json::from_str(DEMO).unwrap_or(Value::Null),
                ..Default::default()
            }
        } else {
            load_settings(&config_path())
        };
        // (0.16.0-beta.2) settings from before: where each voice started (the nearest style and room), kept once
        if problem.is_empty() && !start.demo {
            save |= bring_up_to_date(&mut data, &Self::presets_file());
        }
        if let Ok(mut n) = START_NOTE.lock() {
            *n = said;
        }
        let demo = start.demo || !problem.is_empty();
        if !demo {
            let _ = sluice_dsp::service::settings::backup_before(
                &config_path(),
                env!("SLUICE_VERSION"),
                sluice_dsp::service::settings::now_seconds(),
            );
        }
        {
            let mut this = self.as_mut().rust_mut();
            this.data = data;
            this.demo = demo;
        }
        self.as_mut().set_problem(QString::from(problem.as_str()));
        self.as_mut().set_demo(demo);
        self.as_mut()
            .set_minimized(start.minimized && start.snapshot.is_empty());
        self.as_mut().set_data_dir(QString::from(
            format!("file://{}/", start.data_dir).as_str(),
        ));
        self.as_mut()
            .set_snapshot(QString::from(start.snapshot.as_str()));
        let view = std::env::var("SLUICE_SNAPSHOT_VIEW").unwrap_or_default();
        self.as_mut()
            .set_snapshot_view(QString::from(view.as_str()));
        match crate::control::socket_path(demo) {
            Ok(path) => match sluice_dsp::service::control::Listener::open(&path) {
                Ok(listener) => {
                    if let Ok(mut l) = LISTENER.lock() {
                        *l = Some(listener);
                    }
                }
                Err(e) => crate::note!(
                    "sluice: could not open the control socket {}: {e}",
                    path.display()
                ),
            },
            Err(e) => crate::note!("sluice: no control socket: {e}"),
        }
        // (0.15.0-beta.29) Sluice always connects to OBS by itself, from OBS's own settings; the hidden obs_connect off
        // switch went (one way to reach OBS)
        if !demo {
            if let Ok(mut o) = OBS.lock() {
                *o = Some(crate::obs::Obs::start());
            }
        }
        if !demo && !start.no_audio {
            let settings = {
                let this = self.as_ref();
                crate::engine::Settings::from_json(&this.rust().data)
            };
            if let Ok(mut e) = ENGINE.lock() {
                *e = Some(crate::engine::EngineHandle::start(settings));
            }
        }
        // (a snapshot draws the window and quits: it never writes your settings)
        self.as_mut().publish(save && start.snapshot.is_empty());
    }
}

fn text(q: &QString) -> String {
    String::from(q)
}

impl qobject::Mixer {
    /// Tells QML the settings changed, and saves them (never in the demo).
    fn publish(mut self: Pin<&mut Self>, save: bool) {
        use std::sync::atomic::Ordering::Relaxed;
        if save && HOLD.load(Relaxed) {
            // (the sound follows the dial now; the window and the file when it is let go)
            send_to_engine(&self.as_ref().rust().data);
            HELD_CHANGE.store(true, Relaxed);
            return;
        }
        let state = self.as_ref().rust().data.to_string();
        self.as_mut().set_state(QString::from(state.as_str()));
        if save {
            let this = self.as_ref();
            send_to_engine(&this.rust().data);
        }
        if save && !*self.as_ref().demo() {
            let written = {
                let this = self.as_ref();
                write_settings(&config_path(), &this.rust().data)
            };
            match written {
                Err(e) => {
                    let message = format!(
                        "Your settings could not be saved ({e}). Sluice tries again at your next change."
                    );
                    self.as_mut().set_problem(QString::from(message.as_str()));
                }
                // (0.16.0-beta.12: it stayed, red across the window, after the next save had worked)
                Ok(()) if !self.as_ref().problem().is_empty() => {
                    self.as_mut().set_problem(QString::default());
                }
                Ok(()) => {}
            }
        }
    }

    fn channel_mut<'a>(data: &'a mut Value, id: &str) -> Option<&'a mut Value> {
        data.get_mut("channels")?
            .as_array_mut()?
            .iter_mut()
            .find(|c| c.get("id").and_then(Value::as_str) == Some(id))
    }

    pub fn hold(self: Pin<&mut Self>, on: bool) {
        use std::sync::atomic::Ordering::Relaxed;
        HOLD.store(on, Relaxed);
        if !on && HELD_CHANGE.swap(false, Relaxed) {
            self.publish(true);
        }
    }

    pub fn set_level(mut self: Pin<&mut Self>, channel: &QString, mix: &QString, db: f64) {
        let changed = crate::edit::set_level(
            &mut self.as_mut().rust_mut().data,
            &text(channel),
            &text(mix),
            db,
        );
        if changed {
            self.publish(true);
        }
    }

    pub fn set_mute(mut self: Pin<&mut Self>, channel: &QString, mix: &QString, muted: bool) {
        let changed = crate::edit::set_mute(
            &mut self.as_mut().rust_mut().data,
            &text(channel),
            &text(mix),
            muted,
        );
        if changed {
            self.publish(true);
        }
    }

    pub fn set_linked(mut self: Pin<&mut Self>, channel: &QString, linked: bool) {
        let channel = text(channel);
        {
            let mut this = self.as_mut().rust_mut();
            let Some(ch) = Self::channel_mut(&mut this.data, &channel) else {
                return;
            };
            ch["linked"] = Value::from(linked);
            // (0.16.0-beta.2) the difference Link keeps is taken afresh from the levels at the next move
            if let Some(o) = ch.as_object_mut() {
                o.remove("link_gap");
            }
        }
        self.publish(true);
    }

    pub fn set_effect_bypass(
        mut self: Pin<&mut Self>,
        channel: &QString,
        effect: &QString,
        bypass: bool,
    ) {
        let (channel, effect) = (text(channel), text(effect));
        {
            let mut this = self.as_mut().rust_mut();
            let Some(ch) = Self::channel_mut(&mut this.data, &channel) else {
                return;
            };
            if let Some(effects) = ch.get_mut("effects").and_then(Value::as_array_mut) {
                for e in effects
                    .iter_mut()
                    .filter(|e| e.get("id").and_then(Value::as_str) == Some(effect.as_str()))
                {
                    e["bypass"] = Value::from(bypass);
                }
            }
        }
        self.publish(true);
    }

    pub fn set_mix_mute(mut self: Pin<&mut Self>, mix: &QString, muted: bool) {
        let changed =
            crate::edit::set_mix_mute(&mut self.as_mut().rust_mut().data, &text(mix), muted);
        if changed {
            self.publish(true);
        }
    }

    /// One of the plain settings (Settings' switches and choices), checked against the kinds the settings file holds.
    pub fn choose_setting(mut self: Pin<&mut Self>, key: &QString, value_json: &QString) {
        const ALLOWED: &[&str] = &[
            "close_action",
            "auto_update",
            "check_daily",
            "update_channel",
            "text_size",
            "reduce_effects",
            "buffer_frames",
            "skipped_version",
            "obs_desktop_auto",
            "voice_mic_auto",
            "duck_music",
            "mic_auto_skip",
            // (0.16.0-beta.1) Voice › Advanced: say so when you talk while your microphone is muted
            "warn_talking_muted",
            // (0.16.0-beta.18) the small bar over a game: when, and where you put it
            "live_bar",
            "live_bar_at",
        ];
        let key = text(key);
        if !ALLOWED.contains(&key.as_str()) {
            return;
        }
        let Ok(value) = serde_json::from_str::<Value>(&text(value_json)) else {
            return;
        };
        let same_kind = {
            let this = self.as_ref();
            match this.rust().data.get(&key) {
                Some(old) => std::mem::discriminant(old) == std::mem::discriminant(&value),
                None => true,
            }
        };
        if !same_kind || !setting_allowed(&key, &value) {
            return;
        }
        self.as_mut().rust_mut().data[key.as_str()] = value;
        self.publish(true);
    }
}

impl qobject::Mixer {
    pub fn edit(mut self: Pin<&mut Self>, op: &QString, args_json: &QString) -> QString {
        use crate::edit;
        let args: Vec<Value> = serde_json::from_str(&String::from(args_json)).unwrap_or_default();
        let s = |i: usize| {
            args.get(i)
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string()
        };
        let f = |i: usize| args.get(i).and_then(Value::as_f64).unwrap_or(0.0);
        let op = String::from(op);
        let mut result = String::new();
        // (your own presets: Tone and the Resets measure from them when the voice started from one)
        let mine = if matches!(op.as_str(), "set_tone" | "restore_base") {
            crate::presets::load_mine(&Self::presets_file())
        } else {
            serde_json::Map::new()
        };
        let changed = {
            let mut this = self.as_mut().rust_mut();
            let data = &mut this.data;
            match op.as_str() {
                "add_channel" => {
                    result = edit::add_channel(data, &s(0));
                    true
                }
                "remove_channel" => edit::remove_channel(data, &s(0)),
                "set_duck" => edit::set_duck(data, &s(0), args.get(1) == Some(&Value::Bool(true))),
                "set_effect_on" => {
                    edit::set_effect_on(data, &s(0), &s(1), args.get(2) == Some(&Value::Bool(true)))
                }
                "restore_channel" => {
                    let at = args.get(1).and_then(Value::as_u64).unwrap_or(0) as usize;
                    edit::restore_channel(data, args.first().unwrap_or(&Value::Null), at)
                }
                "rename_channel" => edit::rename_channel(data, &s(0), &s(1)),
                "set_channel_color" => edit::set_channel_color(data, &s(0), &s(1)),
                "set_devices" => {
                    let list: Vec<String> = args
                        .get(1)
                        .and_then(Value::as_array)
                        .map(|a| {
                            a.iter()
                                .filter_map(|v| v.as_str().map(str::to_string))
                                .collect()
                        })
                        .unwrap_or_default();
                    edit::set_devices(data, &s(0), &list)
                }
                "assign_app" => {
                    edit::assign_app(data, &s(0), &s(1));
                    true
                }
                "give_obs_channel" => {
                    result = edit::give_obs_channel(data);
                    true
                }
                "add_effect" => match edit::add_effect(data, &s(0), &s(1)) {
                    Some(id) => {
                        result = id;
                        true
                    }
                    None => false,
                },
                "remove_effect" => edit::remove_effect(data, &s(0), &s(1)),
                "set_effect_param" => edit::set_effect_param(data, &s(0), &s(1), &s(2), f(3)),
                "move_effect" => edit::move_effect(data, &s(0), &s(1), f(2) as i64),
                "apply_voice_chain" => edit::apply_voice_chain(data, &s(0)),
                // (0.16.0-beta.1) the voice dials on the front: Tone's tilt in dB, Steady on or off
                "set_tone" => crate::presets::set_tone(data, &s(0), f(1), &mine),
                // (0.16.0-beta.2) Back to the preset ([ch]) and a section's Reset ([ch, [kinds]]): where the voice started
                "restore_base" => {
                    let kinds: Option<Vec<String>> =
                        args.get(1).and_then(Value::as_array).map(|k| {
                            k.iter()
                                .filter_map(Value::as_str)
                                .map(str::to_string)
                                .collect()
                        });
                    crate::presets::restore_base(data, &s(0), &mine, kinds.as_deref())
                }
                "set_steady" => crate::presets::set_steady(data, &s(0), f(1) > 0.5),
                // (0.16.0-beta.4) Undo after Tune my mic: where the voice started from, put back as it was (Tune my mic
                // makes what it measured the new start, so after Undo everything showed as changed)
                "set_voice_base" => crate::presets::set_base(
                    data,
                    &s(0),
                    args.get(1).cloned().unwrap_or(Value::Null),
                ),
                // (0.16.0-beta.1) Undo after Tune my mic: an effect's settings and switch put back as they were
                "restore_effect" => {
                    let e = args.get(1).cloned().unwrap_or(Value::Null);
                    let id = e["id"].as_str().unwrap_or("").to_string();
                    let mut any = false;
                    for (k, v) in e["params"].as_object().into_iter().flatten() {
                        if let Some(v) = v.as_f64() {
                            any |= edit::set_effect_param(data, &s(0), &id, k, v);
                        }
                    }
                    if let Some(c) = edit::channel_mut(data, &s(0)) {
                        if let Some(x) = c["effects"].as_array_mut().and_then(|l| {
                            l.iter_mut().find(|x| x["id"].as_str() == Some(id.as_str()))
                        }) {
                            x["bypass"] = Value::from(e["bypass"].as_bool().unwrap_or(false));
                            any = true;
                        }
                    }
                    any
                }
                "set_mix_device" => edit::set_mix_device(data, &s(0), &s(1)),
                "set_master" => edit::set_master(data, &s(0), f(1)),
                // (0.16.0-beta.7: each one given; only the first was kept, so a desktop service was never written down as
                // placed, and without a System channel it was "placed" again at every look: the settings were saved some
                // thirty times a second and no app was asked about)
                "mark_seen" => edit::mark_all_seen(data, &args),
                "set_notified_version" => {
                    data["notified_version"] = Value::from(s(0));
                    true
                }
                _ => false,
            }
        };
        if changed {
            self.publish(true);
        }
        QString::from(result.as_str())
    }

    pub fn set_mic_muted(self: Pin<&mut Self>, muted: bool) {
        MIC_MUTED.store(muted, std::sync::atomic::Ordering::Relaxed);
        let this = self.as_ref();
        send_to_engine(&this.rust().data);
    }

    pub fn mic_muted(&self) -> bool {
        MIC_MUTED.load(std::sync::atomic::Ordering::Relaxed)
    }

    fn check(&self, download: bool, automatic: bool) {
        // (0.16.0-beta.2) the demo may look for an update but never downloads one
        let download = download && !*self.demo();
        let channel = self.rust().data["update_channel"]
            .as_str()
            .unwrap_or("stable")
            .to_string();
        let skipped = self.rust().data["skipped_version"]
            .as_str()
            .unwrap_or("")
            .trim_start_matches(['v', 'V'])
            .to_string();
        // (0.16.0-beta.14) one at a time: a double-click on Download started two, and each threw away what the other had
        static BUSY: std::sync::Mutex<()> = std::sync::Mutex::new(());
        set_update(serde_json::json!({"state": "checking"}));
        std::thread::spawn(move || {
            let _one = BUSY.lock().unwrap_or_else(|e| e.into_inner());
            let root = crate::update::install_root();
            let previous = root
                .as_ref()
                .map(|r| crate::update::previous_version(r))
                .unwrap_or_default();
            let found = crate::update::check(env!("SLUICE_VERSION"), &channel).map(|r| {
                // the daily check (which downloads when updates go in by themselves) passes over a skipped version;
                // asking by hand still shows it
                r.filter(|r| !(automatic && r.version.trim_start_matches(['v', 'V']) == skipped))
            });
            let state = match (found, &root) {
                (Err(e), _) => {
                    crate::note!("sluice: could not check for updates: {e}");
                    serde_json::json!({"state": "error", "message": friendly_update_error("check for updates", &e.to_string())})
                }
                (Ok(None), _) => {
                    serde_json::json!({"state": "none", "message": "Sluice is up to date.", "previous": previous})
                }
                (Ok(Some(r)), Err(why)) => {
                    serde_json::json!({"state": "available", "version": r.version, "message": why,
                    "can_install": false, "previous": previous})
                }
                (Ok(Some(r)), Ok(root)) if download => {
                    set_update(serde_json::json!({"state": "downloading", "version": r.version}));
                    match crate::update::stage(&r, root) {
                        Ok(v) => serde_json::json!({"state": "ready", "version": v,
                            "message": format!("Sluice {v} is downloaded and checked. It goes in when Sluice starts again."), "previous": previous}),
                        Err(e) => {
                            crate::note!("sluice: could not put the update in: {e}");
                            serde_json::json!({"state": "error", "version": r.version, "message": friendly_update_error("download the update", &e.to_string()), "previous": previous})
                        }
                    }
                }
                (Ok(Some(r)), Ok(_)) => {
                    serde_json::json!({"state": "available", "version": r.version, "can_install": true,
                    "message": format!("Sluice {} is out.", r.version), "notes": r.notes, "previous": previous})
                }
            };
            set_update(state);
        });
    }

    fn presets_file() -> PathBuf {
        config_path().with_file_name("presets.json")
    }

    pub fn set_hear_broadcast(&self, on: bool) {
        HEAR_BROADCAST.store(on, std::sync::atomic::Ordering::Relaxed);
        send_to_engine(&self.rust().data);
    }

    pub fn hear_broadcast(&self) -> bool {
        HEAR_BROADCAST.load(std::sync::atomic::Ordering::Relaxed)
    }

    pub fn refresh_audio(&self) {
        if let Ok(e) = ENGINE.lock() {
            if let Some(e) = e.as_ref() {
                e.refresh();
            }
        }
        crate::note!("sluice: devices and apps looked at again (Refresh)");
    }

    pub fn live(&self) -> QString {
        let Ok(engine) = ENGINE.lock() else {
            return QString::default();
        };
        let Some(e) = engine.as_ref() else {
            return QString::default();
        };
        let l = e.live();
        let health = health_now(&l);
        let data = serde_json::json!({
            "channels": l.channels.iter().map(|(k, (out, inn))| (k.clone(), serde_json::json!([out, inn])))
                .collect::<serde_json::Map<String, Value>>(),
            "mixes": l.mixes,
            "activity": l.activity,
            "running": l.running,
            "status": l.status,
            "errors": l.errors,
            "sample_rate": l.sample_rate,
            "blocksize": l.blocksize,
            "xruns": l.xruns,
            "xruns_ours": l.xruns_ours,
            "load": l.load,
            "sinks": l.sinks,
            "sources": l.sources,
            "apps": l.apps,
            "same_game": l.same_game,
            "on_channel": l.on_channel,
            "mic_muted": MIC_MUTED.load(std::sync::atomic::Ordering::Relaxed),
            "hear_broadcast": HEAR_BROADCAST.load(std::sync::atomic::Ordering::Relaxed),
            "health": health,
            "moves": l.moves.iter().rev().take(5).map(|(a, k, w)| serde_json::json!([a, k, w])).collect::<Vec<_>>(),
            "moves_total": l.moves_total,
            "notices": l.notices,
            "games": l.games,
            "obs_mic": l.obs_mic,
            "obs_open": l.recordings.iter().any(|r| r.is_recorder())
                || l.apps.iter().any(|(k, _)| crate::engine::RECORDERS.contains(&k.to_lowercase().as_str())),
            "obs_records": l.recordings.iter().filter(|r| r.is_recorder() && !r.source.is_empty()).map(|r| &r.source).collect::<Vec<_>>(),
        });
        QString::from(data.to_string().as_str())
    }
}

/// Audio health (0.15.0-beta.19): the crackles the engine counted, when, and what to do about them.
static HEALTH: std::sync::Mutex<Option<(crate::health::Crackles, std::time::Instant, u64, f64)>> =
    std::sync::Mutex::new(None);

fn health_now(l: &crate::engine::Live) -> Value {
    use crate::health;
    let Ok(mut guard) = HEALTH.lock() else {
        return Value::Null;
    };
    let (crackles, epoch, logged, logged_at) = guard.get_or_insert_with(|| {
        (
            health::Crackles::default(),
            std::time::Instant::now(),
            0,
            -99.0,
        )
    });
    let now = epoch.elapsed().as_secs_f64();
    crackles.update(l.xruns, now);
    // crackles in the log, at most every ten seconds, with what they need for a bug report
    if crackles.total > *logged && now - *logged_at >= 10.0 {
        crate::note!(
            "sluice: crackles: {} more ({} counted, {} while Sluice ran late), {} in the last minute; buffer {} frames at {} Hz, load {:.0}%",
            crackles.total - *logged,
            l.xruns,
            l.xruns_ours,
            crackles.within(60.0, now),
            l.blocksize,
            l.sample_rate,
            l.load * 100.0
        );
        *logged = crackles.total;
        *logged_at = now;
    }
    let frames = l.blocksize as u32;
    let rate = if l.sample_rate > 0 {
        l.sample_rate as u32
    } else {
        48000
    };
    let state = crackles.state(now);
    let offer = crackles.offer(frames, now, 0.0);
    serde_json::json!({
        "state": state,
        "title": health::title(state),
        "frames": frames,
        "rate": rate,
        "delay": health::delay_text(frames, rate),
        "quality": health::rate_text(rate),
        "total": crackles.total,
        "ours": l.xruns_ours,
        "minute": crackles.within(60.0, now),
        "last": crackles.last_ago(now).map(health::ago_text),
        "bars": crackles.bars(now),
        "offer": offer,
        "offer_delay": offer.map(|f| health::delay_text(f, rate)),
        "choices": crate::engine::BUFFER_CHOICES.iter().map(|f| serde_json::json!([f, health::delay_text(*f, rate)])).collect::<Vec<_>>(),
    })
}

#[cfg(test)]
mod tests {
    use super::{backup_label, local_path, read_settings_file, setting_allowed};

    #[test]
    fn a_file_dialogs_address_becomes_a_path() {
        assert_eq!(
            local_path("file:///home/me/my%20settings.json"),
            std::path::PathBuf::from("/home/me/my settings.json")
        );
        assert_eq!(
            local_path("/tmp/x.json"),
            std::path::PathBuf::from("/tmp/x.json")
        );
        assert_eq!(
            local_path("file:///a%zz"),
            std::path::PathBuf::from("/a%zz")
        );
    }

    #[test]
    fn only_sluices_own_settings_of_this_version_are_imported() {
        let dir = std::env::temp_dir().join(format!("sluice-import-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let good = dir.join("good.json");
        std::fs::write(&good, r#"{"version": 2, "channels": [{"id": "mic"}]}"#).unwrap();
        assert!(read_settings_file(&good, Some(2)).is_ok());
        assert!(read_settings_file(&good, Some(3))
            .unwrap_err()
            .contains("does not look like Sluice settings"));
        let empty = dir.join("empty.json");
        std::fs::write(&empty, r#"{"version": 2, "channels": []}"#).unwrap();
        assert!(read_settings_file(&empty, Some(2)).is_err());
        let broken = dir.join("broken.json");
        std::fs::write(&broken, "{not json").unwrap();
        assert!(read_settings_file(&broken, Some(2))
            .unwrap_err()
            .contains("could not be read as settings"));
        assert!(read_settings_file(&dir.join("missing.json"), Some(2)).is_err());
        let backup = dir.join("config-20261208-070512-before-0.15.0-beta.17.json");
        std::fs::write(&backup, r#"{"version": 2, "channels": [{}, {}, {}]}"#).unwrap();
        assert_eq!(
            backup_label(&backup),
            "Dec 08, 07:05  (3 channels)  · before 0.15.0-beta.17"
        );
        std::fs::remove_dir_all(&dir).unwrap();
    }

    fn folder(name: &str) -> std::path::PathBuf {
        let dir = std::env::temp_dir().join(format!("sluice-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        dir
    }

    /// (0.16.0-beta.12) damaged settings left an empty window that carried no sound and could not be closed
    #[test]
    fn damaged_settings_are_put_aside_and_the_last_good_ones_used() {
        let dir = folder("damaged");
        let path = dir.join("config.json");
        // none yet: a first start
        let l = load_settings(&path);
        assert!(l.save && l.problem.is_empty() && l.said.is_empty());
        assert!(l.data["channels"].as_array().unwrap().len() >= 5);
        for bad in [
            &b""[..],
            b"null",
            b"[]",
            b"{\"version\": 2,",
            b"\xff\xfe\x00",
        ] {
            std::fs::write(&path, bad).unwrap();
            let l = load_settings(&path);
            assert!(l.save && l.problem.is_empty(), "{bad:?}");
            assert!(l.said.contains("a fresh Sluice's"), "{}", l.said);
            assert!(l.data["channels"].as_array().unwrap().len() >= 5);
            assert!(!path.exists());
            assert_eq!(
                std::fs::read(dir.join("config.unreadable.json")).unwrap(),
                bad
            );
        }
        // with earlier ones kept: the newest that can be read
        std::fs::create_dir_all(dir.join("backups")).unwrap();
        let mine = r#"{"version": 2, "channels": [{"id": "mic", "label": "Mine"}]}"#;
        std::fs::write(dir.join("backups/config-20261201-080000.json"), mine).unwrap();
        std::fs::write(dir.join("backups/config-20261202-080000.json"), "rubbish").unwrap();
        std::fs::write(&path, "").unwrap();
        let l = load_settings(&path);
        assert_eq!(l.data["channels"][0]["label"], "Mine");
        assert!(l.said.contains("Dec 01, 08:00"), "{}", l.said);
        std::fs::remove_dir_all(&dir).unwrap();
    }

    /// (0.16.0-beta.12) without Desktop, You or Stream there was no sound, and no word why
    #[test]
    fn what_sluice_cannot_do_without_is_put_back() {
        let ids = |d: &Value, list: &str| -> Vec<String> {
            d[list]
                .as_array()
                .unwrap()
                .iter()
                .map(|x| x["id"].as_str().unwrap().to_string())
                .collect()
        };
        let mut d = serde_json::json!({"channels": [{"id": "mic"}], "mixes": [{"id": "stream", "gain_db": -3.0}]});
        assert_eq!(complete(&mut d).len(), 2);
        assert_eq!(ids(&d, "channels"), ["mic", "desktop"]);
        assert_eq!(ids(&d, "mixes"), ["stream", "monitor"]);
        assert_eq!(d["mixes"][0]["gain_db"], -3.0);
        assert_eq!(d["version"], 2);
        assert!(complete(&mut d).is_empty());
        let mut d = serde_json::json!({});
        complete(&mut d);
        assert!(ids(&d, "channels").len() >= 5 && ids(&d, "mixes").len() == 2);
        // a whole set of settings is left as it is
        for whole in [FRESH, DEMO] {
            let was: Value = serde_json::from_str(whole).unwrap();
            let mut now = was.clone();
            assert!(complete(&mut now).is_empty());
            assert_eq!(was, now);
        }
    }

    /// (0.16.0-beta.12) exporting over an earlier export made a "backups" folder beside it
    #[test]
    fn an_export_leaves_nothing_else_behind() {
        let dir = folder("export");
        let path = dir.join("mine.json");
        for text in ["{}", "{\"a\": 1}"] {
            write_whole(&path, text).unwrap();
        }
        assert_eq!(std::fs::read_to_string(&path).unwrap(), "{\"a\": 1}\n");
        assert_eq!(std::fs::read_dir(&dir).unwrap().count(), 1);
        std::fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn an_update_error_is_a_sentence_without_the_web_address() {
        let e = "error sending request for url (https://api.github.com/repos/Matt-B-007/Sluice/releases): dns error";
        let said = friendly_update_error("check for updates", e);
        assert!(
            said.starts_with("Could not check for updates. Sluice could not reach GitHub"),
            "{said}"
        );
        assert!(!said.contains("https://"));
        assert!(friendly_update_error("check for updates", "HTTP 403").contains("too many checks"));
    }

    #[test]
    fn settings_take_only_the_values_the_window_offers() {
        use serde_json::json;
        // (0.16.0-beta.1: the accent colour went with the Console look; the window no longer offers it)
        assert!(
            setting_allowed("buffer_frames", &json!(2048))
                && setting_allowed("buffer_frames", &json!(0))
                && !setting_allowed("buffer_frames", &json!(100))
        );
        assert!(setting_allowed("skipped_version", &json!("0.15.0-beta.18")));
        assert!(!setting_allowed("skipped_version", &json!("x".repeat(41))));
    }

    use super::*;

    #[test]
    fn whats_new_is_the_first_section_of_the_changelog() {
        let text = "# Changelog\n\n## 2.0\nNew.\n- a\n\n## 1.0\nOld.\n";
        assert_eq!(changelog_section(text), "## 2.0\nNew.\n- a");
        // (0.15.0-beta.29) the parts for developers are left out, and what follows them for you is kept
        let text =
            "## 2.0\n**Fixes**\n- a\n\n**Tests** (none loosened)\n- t\n\n**New**\n- b\n\n## 1.0\n";
        assert_eq!(
            changelog_section(text),
            "## 2.0\n**Fixes**\n- a\n\n**New**\n- b"
        );
    }

    #[test]
    fn the_demo_settings_read() {
        let data: Value = serde_json::from_str(DEMO).unwrap();
        assert!(data["channels"].as_array().unwrap().len() >= 4);
        assert!(data["mixes"]
            .as_array()
            .unwrap()
            .iter()
            .any(|m| m["id"] == "stream"));
    }

    #[test]
    fn settings_are_written_whole_and_private() {
        use std::os::unix::fs::PermissionsExt;
        let dir = std::env::temp_dir().join(format!("sluice-app-test-{}", std::process::id()));
        let path = dir.join("config.json");
        write_settings(&path, &serde_json::json!({"look": "clean", "keep": [1, 2]})).unwrap();
        let back: Value = serde_json::from_str(&std::fs::read_to_string(&path).unwrap()).unwrap();
        assert_eq!(back["keep"], serde_json::json!([1, 2]));
        assert_eq!(
            std::fs::metadata(&path).unwrap().permissions().mode() & 0o777,
            0o600
        );
        assert!(!path.with_extension("json.tmp").exists());
        std::fs::remove_dir_all(dir).unwrap();
    }
}
