// SPDX-License-Identifier: GPL-3.0-or-later
//! The mixer as the window sees it: the settings (channels, mixes, the look) as JSON for QML, and the changes the window
//! makes, written back to the same settings file the Python window uses. Unknown keys are kept as they are.

use std::path::PathBuf;
use std::pin::Pin;
use std::sync::OnceLock;

use cxx_qt::CxxQtType;
use cxx_qt_lib::QString;
use serde_json::Value;

const DEMO: &str = include_str!("demo.json");

#[derive(Default, Debug)]
struct Start {
    demo: bool,
    minimized: bool,
    no_audio: bool,
    look: Option<String>,
    glass: Option<f64>,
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
    if let Ok(mut l) = LISTENER.lock() {
        if let Some(mut listener) = l.take() {
            listener.close();
        }
    }
    let engine = ENGINE.lock().ok().and_then(|mut e| e.take());
    if let Some(e) = engine {
        e.stop();
    }
}

/// Measure my room, its echo, or Check my voice level: the one running now, and what it found.
static MEASURE: std::sync::Mutex<Option<crate::measure::Job>> = std::sync::Mutex::new(None);
static MIC_MUTED: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
static HEAR_BROADCAST: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
/// The connection to OBS (none in the demo, or when switched off).
static OBS: std::sync::Mutex<Option<crate::obs::Obs>> = std::sync::Mutex::new(None);
/// MIDI controllers (read in poll_control, with the socket's requests).
static MIDI: std::sync::Mutex<Option<crate::midi::Hub>> = std::sync::Mutex::new(None);
/// The control socket (sluice ctl, Stream Deck buttons), opened with the window.
static LISTENER: std::sync::Mutex<Option<sluice_dsp::service::control::Listener>> =
    std::sync::Mutex::new(None);

fn engine_settings(data: &Value) -> crate::engine::Settings {
    let mut s = crate::engine::Settings::from_json(data);
    s.mic_muted = MIC_MUTED.load(std::sync::atomic::Ordering::Relaxed);
    s.hear_broadcast = HEAR_BROADCAST.load(std::sync::atomic::Ordering::Relaxed);
    s
}

extern "C" {
    fn sluice_layer_attach(name: *const std::os::raw::c_char, x: i32, y: i32) -> i32;
    fn sluice_layer_place(name: *const std::os::raw::c_char, x: i32, y: i32) -> i32;
    fn sluice_layer_status() -> *const std::os::raw::c_char;
}

/// Whether desktop widgets use KDE's layer-shell, for the bug report.
pub fn layer_status() -> String {
    unsafe { std::ffi::CStr::from_ptr(sluice_layer_status()) }
        .to_string_lossy()
        .into_owned()
}

/// Channels heard for a moment without their effects (0.15.0-beta.21; never saved): "original" (Hear my original
/// microphone: the whole chain off) or "compare" (the two reducers off, to hear what they do).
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
                if what == "original"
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
        // fresh settings: the old file is kept beside, as config.json.bak
        let path = config_path();
        if path.is_file() {
            let backup = path.with_extension("json.bak");
            match std::fs::rename(&path, &backup) {
                Ok(()) => crate::note!(
                    "sluice: --reset: your settings were moved to {}",
                    backup.display()
                ),
                Err(e) => crate::note!("sluice: --reset: could not move your settings aside ({e})"),
            }
        }
    }
    let mut it = args.iter();
    while let Some(arg) = it.next() {
        match arg.as_str() {
            "--look" => start.look = it.next().cloned(),
            "--glass" => start.glass = it.next().and_then(|v| v.parse().ok()),
            _ => {}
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
fn data_dir() -> PathBuf {
    if let Ok(dir) = std::env::var("SLUICE_DATA") {
        return PathBuf::from(dir);
    }
    let mut candidates = vec![];
    if let Ok(exe) = std::env::current_exe() {
        if let Some(dir) = exe.parent() {
            candidates.push(dir.join("../share/sluice/data")); // installed by a package (/usr/bin, /usr/share/sluice)
            candidates.push(dir.join("../sluice/data")); // the Sluice folder: <folder>/bin/sluice-window
            candidates.push(dir.join("../../../../sluice/data")); // rust/sluice_app/target/<profile>/ in the source tree
        }
    }
    candidates.push(PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../sluice/data"));
    candidates
        .into_iter()
        .find(|d| d.join("look").is_dir())
        .map(|d| d.canonicalize().unwrap_or(d))
        .unwrap_or_default()
}

/// A path from a file dialog (file:///...) or typed.
fn local_path(text: &str) -> PathBuf {
    let raw = text.strip_prefix("file://").unwrap_or(text);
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
    Ok(data)
}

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
        "accent" => value
            .as_str()
            .is_some_and(|v| ["plasma", "arc", "nebula", "toxic", "solar", "chrome"].contains(&v)),
        "plugins_noticed" => value.as_array().is_some_and(|a| {
            a.len() <= 100 && a.iter().all(|v| v.as_str().is_some_and(|t| t.len() <= 200))
        }),
        "tray_style" => value
            .as_str()
            .is_some_and(|v| ["colour", "light", "dark"].contains(&v)),
        "readout_mode" => value
            .as_str()
            .is_some_and(|v| ["all", "each", "auto"].contains(&v)),
        "readout_all" => value.as_str().is_some_and(readout_letter),
        "readout_each" => value.as_object().is_some_and(|m| {
            m.len() <= 64 && m.values().all(|v| v.as_str().is_some_and(readout_letter))
        }),
        "level_units" => value
            .as_str()
            .is_some_and(|v| ["both", "percent", "db"].contains(&v)),
        "smoothness" => value
            .as_str()
            .is_some_and(|v| ["light", "smooth", "max"].contains(&v)),
        "buffer_frames" => value
            .as_u64()
            .is_some_and(|v| crate::engine::BUFFER_CHOICES.contains(&(v as u32))),
        "skipped_version" => value.as_str().is_some_and(|v| v.len() <= 40),
        "mic_auto_skip" => value.as_array().is_some_and(|a| {
            a.len() <= 50
                && a.iter()
                    .all(|v| v.as_str().is_some_and(|s| !s.is_empty() && s.len() <= 80))
        }),
        _ => true,
    }
}

/// One of the sixteen dial readout styles, A to P.
fn readout_letter(v: &str) -> bool {
    v.len() == 1 && ("A"..="P").contains(&v)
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
pub fn config_path() -> PathBuf {
    let base = std::env::var("XDG_CONFIG_HOME")
        .ok()
        .filter(|v| !v.is_empty())
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            PathBuf::from(std::env::var("HOME").unwrap_or_default()).join(".config")
        });
    base.join("sluice").join("config.json")
}

/// Writes the settings whole or not at all (a temporary file, then a rename), readable by you alone.
fn write_settings(path: &std::path::Path, data: &Value) -> std::io::Result<()> {
    use std::io::Write;
    use std::os::unix::fs::OpenOptionsExt;

    if let Some(dir) = path.parent() {
        std::fs::create_dir_all(dir)?;
    }
    let tmp = path.with_extension("json.tmp");
    let text = serde_json::to_string_pretty(data).map_err(std::io::Error::other)?;
    // the file being replaced is kept as one of the last few versions (every 15 minutes at most), for Settings › Your
    // settings › Restore; a backup that cannot be made never stops the save
    let now = sluice_dsp::service::settings::now_seconds();
    if let Err(e) = sluice_dsp::service::settings::make_backup(
        path,
        &format!("{text}\n"),
        now,
        sluice_dsp::service::settings::BACKUPS_KEPT,
    ) {
        crate::note!("sluice: could not keep a backup of the settings: {e}");
    }
    let mut file = std::fs::OpenOptions::new()
        .write(true)
        .create(true)
        .truncate(true)
        .mode(0o600)
        .open(&tmp)?;
    file.write_all(text.as_bytes())?;
    file.write_all(b"\n")?;
    file.sync_all()?;
    std::fs::rename(&tmp, path)
}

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
        #[qproperty(QString, look)]
        #[qproperty(f64, glass)]
        #[qproperty(QString, wallpaper)]
        #[qproperty(QString, data_dir)]
        #[qproperty(QString, snapshot)]
        #[qproperty(QString, snapshot_view)]
        #[qproperty(QString, version)]
        #[qproperty(bool, demo)]
        #[qproperty(bool, minimized)]
        #[qproperty(QString, problem)]
        type Mixer = super::MixerRust;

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
        fn choose_look(self: Pin<&mut Mixer>, look: &QString, glass: f64);
        #[qinvokable]
        fn choose_wallpaper(self: Pin<&mut Mixer>, wallpaper: &QString);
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
        /// This version's part of the changelog Sluice carries (data/CHANGELOG.md), for What's new.
        #[qinvokable]
        fn whats_new(self: &Mixer) -> QString;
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
        /// "Reset all settings to the defaults": yours are kept as config.before-reset.json; returns what happened.
        #[qinvokable]
        fn reset_settings(self: Pin<&mut Mixer>) -> QString;
        /// A folder of yours as a file:// address: "settings" or "logs".
        #[qinvokable]
        fn folder(self: &Mixer, kind: &QString) -> QString;
        /// Settings › Background › Choose a picture: your own picture behind the glass.
        #[qinvokable]
        fn choose_picture(self: Pin<&mut Mixer>, path: &QString) -> QString;
        /// Help › Set up your apps: {"problems", "cards"} as JSON (appsetup.rs), from what plays and records now.
        #[qinvokable]
        fn app_setup(self: &Mixer) -> QString;
        /// Settings › Your settings: writes them to a file you choose; returns what happened, in a sentence.
        #[qinvokable]
        fn export_settings(self: &Mixer, path: &QString) -> QString;
        /// Reads a settings file and uses it at once (yours are kept as config.before-import.json); returns what happened.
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
        /// The bug report, cleaned, for showing before it is saved.
        #[qinvokable]
        fn report_text(self: &Mixer) -> QString;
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
        fn go_back(self: &Mixer) -> QString;
        /// Starts Sluice again (to put an update in) and quits this one.
        #[qinvokable]
        fn restart(self: &Mixer);
        /// MIDI: {"inputs", "denied", "bindings", "learning", "learned"} as JSON.
        #[qinvokable]
        fn midi_state(self: &Mixer) -> QString;
        /// MIDI: report the next control moved, instead of acting on it.
        #[qinvokable]
        fn midi_learn(self: &Mixer);
        /// MIDI: keep a binding (the learned control, what it does); "" removes the bindings of that control.
        #[qinvokable]
        fn midi_bind(
            self: &Mixer,
            source: &QString,
            control: &QString,
            action: &QString,
            channel: &QString,
            mix: &QString,
        ) -> QString;
        /// OBS: {"status", "detail", "version", "streaming", "recording", "sources": [...]} as JSON ("" without it).
        #[qinvokable]
        fn obs_state(self: &Mixer) -> QString;
        #[qinvokable]
        fn obs_set_mute(self: &Mixer, source: &QString, muted: bool);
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
        /// Hear a channel without its effects ("original") or without its reducers ("compare"), or as set (""). Never saved.
        #[qinvokable]
        fn set_preview(self: Pin<&mut Mixer>, channel: &QString, what: &QString);
        /// Make a not-yet-shown desktop widget window (by its objectName) a KDE layer-shell widget at (x, y); false: it stays
        /// an ordinary window (0.15.0-beta.21).
        #[qinvokable]
        fn layer_attach(self: &Mixer, name: &QString, x: i32, y: i32) -> bool;
        /// Move a layer-shell widget to (x, y).
        #[qinvokable]
        fn layer_place(self: &Mixer, name: &QString, x: i32, y: i32) -> bool;
        /// An OBS source's fader, in dB (0.15.0-beta.21).
        #[qinvokable]
        fn obs_set_volume(self: &Mixer, source: &QString, db: f64);
        /// Whether you hear an OBS source (Monitor and Output) (0.15.0-beta.21).
        #[qinvokable]
        fn obs_set_hear(self: &Mixer, source: &QString, hear: bool);
        /// Whether Sluice was asked to quit (a signal, or SLUICE_QUIT_AFTER).
        #[qinvokable]
        fn should_quit(self: &Mixer) -> bool;
    }

    impl cxx_qt::Initialize for Mixer {}
}

pub struct MixerRust {
    state: QString,
    look: QString,
    glass: f64,
    wallpaper: QString,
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
            look: QString::from("console"),
            glass: 0.0,
            wallpaper: QString::from("aurora"),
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
        let mut problem = String::new();
        let data = if start.demo {
            serde_json::from_str(DEMO).unwrap_or(Value::Null)
        } else {
            match std::fs::read_to_string(config_path()) {
                Ok(text) => serde_json::from_str(&text).unwrap_or_else(|e| {
                    problem = format!("Your settings could not be read ({e}); the demo mixer is shown and nothing is saved.");
                    Value::Null
                }),
                Err(_) => serde_json::from_str(DEMO).unwrap_or(Value::Null),
            }
        };
        let demo = start.demo || !problem.is_empty() || !config_path().is_file();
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
            if let Some(look) = &start.look {
                this.data["look"] = Value::from(look.as_str());
            }
            if let Some(glass) = start.glass {
                this.data["glass"] = Value::from(glass);
            }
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
        let wants_obs = self
            .as_ref()
            .rust()
            .data
            .get("obs_connect")
            .and_then(Value::as_bool)
            .unwrap_or(true);
        if !demo && wants_obs {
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
        self.as_mut().publish(false);
    }
}

fn text(q: &QString) -> String {
    String::from(q)
}

impl qobject::Mixer {
    /// Tells QML the settings changed, and saves them (never in the demo).
    fn publish(mut self: Pin<&mut Self>, save: bool) {
        let (state, look, glass, wallpaper) = {
            let this = self.as_ref();
            let data = &this.rust().data;
            let look = data
                .get("look")
                .and_then(Value::as_str)
                .unwrap_or("console")
                .to_owned();
            let glass = data.get("glass").and_then(Value::as_f64).unwrap_or(0.0);
            let wallpaper = data
                .get("wallpaper")
                .and_then(Value::as_str)
                .unwrap_or("aurora")
                .to_owned();
            (data.to_string(), look, glass, wallpaper)
        };
        self.as_mut().set_look(QString::from(look.as_str()));
        self.as_mut().set_glass(glass);
        self.as_mut()
            .set_wallpaper(QString::from(wallpaper.as_str()));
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
            if let Err(e) = written {
                let message = format!("Your settings could not be saved: {e}");
                self.as_mut().set_problem(QString::from(message.as_str()));
            }
        }
    }

    fn channel_mut<'a>(data: &'a mut Value, id: &str) -> Option<&'a mut Value> {
        data.get_mut("channels")?
            .as_array_mut()?
            .iter_mut()
            .find(|c| c.get("id").and_then(Value::as_str) == Some(id))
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

    pub fn choose_look(mut self: Pin<&mut Self>, look: &QString, glass: f64) {
        let look = text(look);
        if look != "console" && look != "clean" {
            return;
        }
        {
            let mut this = self.as_mut().rust_mut();
            this.data["look"] = Value::from(look);
            this.data["glass"] = Value::from(glass.clamp(0.0, 1.0));
        }
        self.publish(true);
    }

    pub fn choose_wallpaper(mut self: Pin<&mut Self>, wallpaper: &QString) {
        let wallpaper = text(wallpaper);
        if !["aurora", "midnight", "graphite", "picture"].contains(&wallpaper.as_str()) {
            return;
        }
        self.as_mut().rust_mut().data["wallpaper"] = Value::from(wallpaper);
        self.publish(true);
    }

    /// One of the plain settings (Settings' switches and choices), checked against the kinds the settings file holds.
    pub fn choose_setting(mut self: Pin<&mut Self>, key: &QString, value_json: &QString) {
        const ALLOWED: &[&str] = &[
            "close_action",
            "auto_update",
            "check_daily",
            "minimize_to_tray",
            "update_notify",
            "update_channel",
            "level_units",
            "text_size",
            "reduce_effects",
            "smoothness",
            "readout_mode",
            "accent",
            "buffer_frames",
            "skipped_version",
            "obs_desktop_auto",
            "voice_mic_auto",
            "mic_auto_skip",
            "readout_all",
            "readout_each",
            "tray_style",
            "plugins_noticed",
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
        let changed = {
            let mut this = self.as_mut().rust_mut();
            let data = &mut this.data;
            match op.as_str() {
                "add_channel" => {
                    result = edit::add_channel(data, &s(0));
                    true
                }
                "remove_channel" => edit::remove_channel(data, &s(0)),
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
                "close_all_widgets" => {
                    let had = data["desktop_widgets"]
                        .as_array()
                        .is_some_and(|w| !w.is_empty());
                    data["desktop_widgets"] = serde_json::json!([]);
                    had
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
                "set_mix_device" => edit::set_mix_device(data, &s(0), &s(1)),
                "set_master" => edit::set_master(data, &s(0), f(1)),
                "mark_seen" => {
                    edit::mark_seen(data, &s(0));
                    true
                }
                "add_widget" => edit::add_widget(data, &s(0), &s(1), &s(2)),
                "remove_widget" => edit::remove_widget(data, f(0) as usize),
                "move_widget" => edit::move_widget(data, f(0) as usize, f(1), f(2)),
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

    pub fn poll_control(mut self: Pin<&mut Self>) -> QString {
        use std::sync::atomic::Ordering::Relaxed;
        // MIDI controllers first: each moved control is a request, answered as the socket's are
        let midi_requests = MIDI
            .lock()
            .ok()
            .map(|mut m| {
                let hub = m.get_or_insert_with(crate::midi::Hub::new);
                hub.poll()
            })
            .unwrap_or_default();
        let mut midi_changed = false;
        for request in midi_requests {
            let mut switches = crate::control::Switches {
                mic_muted: MIC_MUTED.load(Relaxed),
                hear_broadcast: HEAR_BROADCAST.load(Relaxed),
            };
            let answer = {
                let mut this = self.as_mut().rust_mut();
                crate::control::handle(&mut this.data, &mut switches, &request, &meters)
            };
            MIC_MUTED.store(switches.mic_muted, Relaxed);
            HEAR_BROADCAST.store(switches.hear_broadcast, Relaxed);
            midi_changed |= answer.changed;
        }
        if midi_changed {
            self.as_mut().publish(true);
        }
        let Ok(guard) = LISTENER.lock() else {
            return QString::default();
        };
        let Some(listener) = guard.as_ref() else {
            return QString::default();
        };
        let mut asked = Vec::new();
        let mut changed = false;
        for (kind, id, text) in listener.take() {
            match kind.as_str() {
                "request" => {
                    let request: Value = serde_json::from_str(&text).unwrap_or(Value::Null);
                    let mut switches = crate::control::Switches {
                        mic_muted: MIC_MUTED.load(Relaxed),
                        hear_broadcast: HEAR_BROADCAST.load(Relaxed),
                    };
                    let answer = {
                        let mut this = self.as_mut().rust_mut();
                        crate::control::handle(&mut this.data, &mut switches, &request, &meters)
                    };
                    MIC_MUTED.store(switches.mic_muted, Relaxed);
                    HEAR_BROADCAST.store(switches.hear_broadcast, Relaxed);
                    listener.reply(id, &answer.reply.to_string());
                    changed |= answer.changed;
                    if let Some(cmd @ ("show" | "on-air")) =
                        request.get("cmd").and_then(Value::as_str)
                    {
                        asked.push(cmd.to_string());
                    }
                }
                "refused" => {
                    crate::note!("sluice: control socket: refused a connection from user id {id}")
                }
                _ => {}
            }
        }
        if !listener.watcher_ids().is_empty() {
            let now = std::time::Instant::now();
            let due = WATCH_AT.lock().map(|mut at| {
                let due = at
                    .map(|t| now.duration_since(t).as_millis() >= 100)
                    .unwrap_or(true);
                if due {
                    *at = Some(now);
                }
                due
            });
            if due.unwrap_or(false) {
                let line =
                    serde_json::json!({"meters": meters(), "mic_muted": MIC_MUTED.load(Relaxed)});
                listener.push_watch(&line.to_string());
            }
        }
        drop(guard);
        if changed {
            self.publish(true);
        }
        QString::from(asked.join(",").as_str())
    }

    pub fn report_text(&self) -> QString {
        extern "C" {
            fn sluice_qt_version() -> *const std::os::raw::c_char;
        }
        let qt = unsafe { std::ffi::CStr::from_ptr(sluice_qt_version()) }
            .to_string_lossy()
            .into_owned();
        let live = ENGINE
            .lock()
            .ok()
            .and_then(|e| e.as_ref().map(|e| e.live()))
            .unwrap_or_default();
        let obs: Option<Value> = OBS
            .lock()
            .ok()
            .and_then(|o| o.as_ref().map(|o| o.state().to_json()));
        let mut text = crate::report::build(&self.rust().data, &live, &qt, obs.as_ref());
        // (whether desktop widgets use KDE's layer-shell, and why not: only the window knows, 0.15.0-beta.21)
        if self.rust().data["desktop_widgets"]
            .as_array()
            .is_some_and(|w| !w.is_empty())
        {
            text = text.replacen(
                "== Log",
                &format!("== Desktop widgets\n{}\n\n== Log", layer_status()),
                1,
            );
        }
        QString::from(text.as_str())
    }

    pub fn save_report(&self, text: &QString) -> QString {
        match crate::report::save(&String::from(text)) {
            Ok(path) => QString::from(format!("Saved as {}", path.display()).as_str()),
            Err(e) => QString::from(format!("Could not save it: {e}").as_str()),
        }
    }

    pub fn check_for_update(&self, download: bool) {
        self.check(download, false)
    }

    pub fn check_daily(&self, download: bool) {
        self.check(download, true)
    }

    fn check(&self, download: bool, automatic: bool) {
        let channel = self.rust().data["update_channel"]
            .as_str()
            .unwrap_or("stable")
            .to_string();
        let skipped = self.rust().data["skipped_version"]
            .as_str()
            .unwrap_or("")
            .trim_start_matches(['v', 'V'])
            .to_string();
        set_update(serde_json::json!({"state": "checking"}));
        std::thread::spawn(move || {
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
                    serde_json::json!({"state": "error", "message": format!("Could not check for updates: {e}")})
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
                            serde_json::json!({"state": "error", "version": r.version, "message": e, "previous": previous})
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

    pub fn update_state(&self) -> QString {
        let v = UPDATE
            .lock()
            .ok()
            .and_then(|u| u.clone())
            .unwrap_or(Value::Null);
        QString::from(
            if v.is_null() {
                String::new()
            } else {
                v.to_string()
            }
            .as_str(),
        )
    }

    pub fn go_back(&self) -> QString {
        match crate::update::install_root().and_then(|root| crate::update::rollback(&root)) {
            Ok(v) => QString::from(
                format!("Went back to Sluice {v}. Start Sluice again to use it.").as_str(),
            ),
            Err(e) => QString::from(e.as_str()),
        }
    }

    pub fn restart(&self) {
        RESTART.store(true, std::sync::atomic::Ordering::Relaxed);
        QUIT.store(true, std::sync::atomic::Ordering::Relaxed);
    }

    pub fn midi_state(&self) -> QString {
        let Ok(mut m) = MIDI.lock() else {
            return QString::default();
        };
        let hub = m.get_or_insert_with(crate::midi::Hub::new);
        let v = serde_json::json!({
            "inputs": hub.inputs(),
            "denied": hub.denied.iter().map(|p| p.display().to_string()).collect::<Vec<_>>(),
            "bindings": hub.bindings,
            "learning": hub.learning,
            "learned": hub.learned.as_ref().map(|(s, k)| serde_json::json!({"source": s, "kind": k})),
        });
        QString::from(v.to_string().as_str())
    }

    pub fn midi_learn(&self) {
        if let Ok(mut m) = MIDI.lock() {
            let hub = m.get_or_insert_with(crate::midi::Hub::new);
            hub.learned = None;
            hub.learning = true;
        }
    }

    pub fn midi_bind(
        &self,
        source: &QString,
        control: &QString,
        action: &QString,
        channel: &QString,
        mix: &QString,
    ) -> QString {
        let source = String::from(source);
        let Ok(mut m) = MIDI.lock() else {
            return QString::default();
        };
        let hub = m.get_or_insert_with(crate::midi::Hub::new);
        hub.bindings
            .retain(|b| b["source"].as_str() != Some(source.as_str()));
        if !String::from(action).is_empty() {
            let b = serde_json::json!({"source": source, "control": String::from(control), "action": String::from(action),
                "channel": String::from(channel), "mix": String::from(mix), "step_db": 1.0});
            match crate::midi::check_binding(&b) {
                Ok(b) => hub.bindings.push(b),
                Err(e) => return QString::from(e.as_str()),
            }
        }
        hub.learned = None;
        match crate::midi::save_bindings(&crate::midi::controls_path(), &hub.bindings) {
            Ok(()) => QString::default(),
            Err(e) => {
                QString::from(format!("Could not save the controller settings: {e}").as_str())
            }
        }
    }

    pub fn obs_state(&self) -> QString {
        let text = OBS
            .lock()
            .ok()
            .and_then(|o| o.as_ref().map(|o| o.state().to_json().to_string()))
            .unwrap_or_default();
        QString::from(text.as_str())
    }

    fn presets_file() -> PathBuf {
        config_path().with_file_name("presets.json")
    }

    pub fn presets(&self, channel: &QString) -> QString {
        let channel = String::from(channel);
        let data = &self.rust().data;
        let list = |l: Vec<(&str, &str, Vec<Value>)>| {
            l.iter()
                .map(|(n, d, _)| serde_json::json!([n, d]))
                .collect::<Vec<_>>()
        };
        let preview = PREVIEW
            .lock()
            .ok()
            .and_then(|p| p.get(&channel).cloned())
            .unwrap_or_default();
        let out = serde_json::json!({
            "rooms": list(crate::presets::rooms()),
            "styles": list(crate::presets::styles()),
            "room": crate::presets::current(data, &channel, "room"),
            "style": crate::presets::current(data, &channel, "style"),
            "mine": crate::presets::load_mine(&Self::presets_file()).keys().cloned().collect::<Vec<_>>(),
            "preview": preview,
        });
        QString::from(out.to_string().as_str())
    }

    pub fn apply_preset(
        mut self: Pin<&mut Self>,
        channel: &QString,
        axis: &QString,
        name: &QString,
    ) {
        let (channel, axis, name) = (
            String::from(channel),
            String::from(axis),
            String::from(name),
        );
        let (entries, personal) = match axis.as_str() {
            "mine" => (
                crate::presets::load_mine(&Self::presets_file())
                    .get(&name)
                    .and_then(Value::as_array)
                    .cloned()
                    .unwrap_or_default(),
                true,
            ),
            a => (
                if a == "room" {
                    crate::presets::rooms()
                } else {
                    crate::presets::styles()
                }
                .into_iter()
                .find(|(n, _, _)| *n == name)
                .map(|(_, _, e)| e)
                .unwrap_or_default(),
                false,
            ),
        };
        if entries.is_empty() {
            return;
        }
        {
            let mut this = self.as_mut().rust_mut();
            crate::presets::apply(&mut this.data, &channel, &entries, personal);
        }
        self.publish(true);
    }

    pub fn save_preset(&self, channel: &QString, name: &QString) -> QString {
        let name: String = String::from(name).trim().chars().take(40).collect();
        if name.is_empty() {
            return QString::from("Give it a name first.");
        }
        let path = Self::presets_file();
        let mut mine = crate::presets::load_mine(&path);
        mine.insert(
            name.clone(),
            Value::from(crate::presets::snapshot(
                &self.rust().data,
                &String::from(channel),
            )),
        );
        match crate::presets::save_mine(&path, &mine) {
            Ok(()) => QString::from(format!("Kept as “{name}”.").as_str()),
            Err(e) => QString::from(format!("Could not keep it: {e}").as_str()),
        }
    }

    pub fn delete_preset(&self, name: &QString) {
        let path = Self::presets_file();
        let mut mine = crate::presets::load_mine(&path);
        if mine.remove(&String::from(name)).is_some() {
            let _ = crate::presets::save_mine(&path, &mine);
        }
    }

    pub fn set_preview(self: Pin<&mut Self>, channel: &QString, what: &QString) {
        let (channel, what) = (String::from(channel), String::from(what));
        if let Ok(mut p) = PREVIEW.lock() {
            if what.is_empty() {
                p.remove(&channel);
            } else {
                p.insert(channel, what);
            }
        }
        send_to_engine(&self.rust().data);
    }

    pub fn layer_attach(&self, name: &QString, x: i32, y: i32) -> bool {
        let name = std::ffi::CString::new(String::from(name)).unwrap_or_default();
        let done = unsafe { sluice_layer_attach(name.as_ptr(), x, y) } == 1;
        static SAID: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
        if !SAID.swap(true, std::sync::atomic::Ordering::Relaxed) {
            crate::note!("sluice: desktop widgets: {}", layer_status());
        }
        done
    }

    pub fn layer_place(&self, name: &QString, x: i32, y: i32) -> bool {
        let name = std::ffi::CString::new(String::from(name)).unwrap_or_default();
        unsafe { sluice_layer_place(name.as_ptr(), x, y) == 1 }
    }

    pub fn installed_apps(&self, again: bool) -> QString {
        static CATALOG: std::sync::Mutex<Option<String>> = std::sync::Mutex::new(None);
        let Ok(mut cached) = CATALOG.lock() else {
            return QString::from("[]");
        };
        if again || cached.is_none() {
            let list = crate::catalog::scan(
                &crate::catalog::desktop_dirs(),
                &crate::catalog::steam_roots(),
            );
            let json: Vec<Value> = list
                .iter()
                .map(|e| serde_json::json!({"name": e.name, "key": e.key, "kind": e.kind}))
                .collect();
            *cached = Some(Value::from(json).to_string());
        }
        QString::from(cached.as_deref().unwrap_or("[]"))
    }

    pub fn obs_set_volume(&self, source: &QString, db: f64) {
        if let Ok(o) = OBS.lock() {
            if let Some(o) = o.as_ref() {
                o.ask(crate::obs::Ask::SetVolume(String::from(source), db));
            }
        }
    }

    pub fn obs_set_hear(&self, source: &QString, hear: bool) {
        if let Ok(o) = OBS.lock() {
            if let Some(o) = o.as_ref() {
                o.ask(crate::obs::Ask::SetHear(String::from(source), hear));
            }
        }
    }

    pub fn obs_set_mute(&self, source: &QString, muted: bool) {
        if let Ok(o) = OBS.lock() {
            if let Some(o) = o.as_ref() {
                o.ask(crate::obs::Ask::SetMute(String::from(source), muted));
            }
        }
    }

    pub fn whats_new(&self) -> QString {
        let path = std::path::PathBuf::from(&start().data_dir).join("CHANGELOG.md");
        let text = std::fs::read_to_string(path).unwrap_or_default();
        QString::from(changelog_section(&text).as_str())
    }

    pub fn set_hear_broadcast(&self, on: bool) {
        HEAR_BROADCAST.store(on, std::sync::atomic::Ordering::Relaxed);
        send_to_engine(&self.rust().data);
    }

    pub fn hear_broadcast(&self) -> bool {
        HEAR_BROADCAST.load(std::sync::atomic::Ordering::Relaxed)
    }

    pub fn mark_glitch(&self) -> QString {
        let live = ENGINE
            .lock()
            .ok()
            .and_then(|e| e.as_ref().map(|e| e.live()))
            .unwrap_or_default();
        crate::note!(
            "sluice: GLITCH heard (marked by you): dropouts {} ({} Sluice's), load {:.0}%, buffer {} at {} Hz, status {}",
            live.xruns,
            live.xruns_ours,
            live.load * 100.0,
            live.blocksize,
            live.sample_rate,
            live.status
        );
        QString::from(
            "Marked in the log. If it happens again, Help › Report a problem includes these marks.",
        )
    }

    pub fn refresh_audio(&self) {
        if let Ok(e) = ENGINE.lock() {
            if let Some(e) = e.as_ref() {
                e.refresh();
            }
        }
        crate::note!("sluice: devices and apps looked at again (Refresh)");
    }

    pub fn reset_settings(mut self: Pin<&mut Self>) -> QString {
        if *self.as_ref().demo() {
            return QString::from("The demo uses no saved settings, so there is nothing to reset.");
        }
        let config = config_path();
        if config.is_file() {
            if let Err(e) =
                std::fs::copy(&config, config.with_file_name("config.before-reset.json"))
            {
                return QString::from(
                    format!("Your settings could not be kept aside ({e}), so nothing was reset.")
                        .as_str(),
                );
            }
        }
        let fresh: Value = serde_json::from_str(DEMO).unwrap_or(Value::Null);
        let keep = ["desktop_widgets", "hints_seen", "notified_version"];
        let mut fresh = fresh;
        for k in keep {
            if let Some(v) = self.as_ref().rust().data.get(k).cloned() {
                fresh[k] = v;
            }
        }
        self.as_mut().rust_mut().data = fresh;
        self.as_mut().publish(true);
        crate::note!("sluice: settings reset to the defaults (yours: config.before-reset.json)");
        QString::from("Done: every setting is back to how a fresh Sluice starts. Your previous ones are kept as config.before-reset.json (Your settings › Import… brings them back).")
    }

    pub fn folder(&self, kind: &QString) -> QString {
        let dir = match kind.to_string().as_str() {
            "logs" => crate::log::state_dir(),
            _ => config_path()
                .parent()
                .map(PathBuf::from)
                .unwrap_or_default(),
        };
        let _ = std::fs::create_dir_all(&dir);
        QString::from(format!("file://{}", dir.display()).as_str())
    }

    pub fn choose_picture(mut self: Pin<&mut Self>, path: &QString) -> QString {
        let path = local_path(&path.to_string());
        if !path.is_file() {
            return QString::from("That picture could not be found.");
        }
        {
            let mut this = self.as_mut().rust_mut();
            this.data["wallpaper_picture"] = Value::from(path.to_string_lossy().to_string());
            this.data["wallpaper"] = Value::from("picture");
        }
        self.as_mut().publish(true);
        QString::default()
    }

    pub fn app_setup(&self) -> QString {
        let data = &self.rust().data;
        let parsed = crate::engine::Settings::from_json(data);
        let mic_target = parsed
            .default_mic()
            .filter(|c| c.separate)
            .map(|c| format!("{}_mic", c.solo_sink_name()))
            .unwrap_or_default();
        let real =
            crate::measure::real_default_source(&crate::engine::state_file()).unwrap_or_default();
        let raw: std::collections::BTreeSet<String> = parsed
            .channels
            .iter()
            .flat_map(|c| c.devices.iter())
            .map(|d| {
                if d.is_empty() {
                    real.clone()
                } else {
                    d.clone()
                }
            })
            .filter(|d| !d.is_empty())
            .collect();
        let live = ENGINE
            .lock()
            .ok()
            .and_then(|e| e.as_ref().map(|e| e.live()))
            .unwrap_or_default();
        let obs: Value = OBS
            .lock()
            .ok()
            .and_then(|o| o.as_ref().map(|o| o.state().to_json()))
            .unwrap_or(Value::Null);
        let page = crate::appsetup::state(data, &live, &mic_target, &raw, &obs);
        QString::from(page.to_string().as_str())
    }

    pub fn measure_start(&self, kind: &QString, channel_id: &QString) -> QString {
        let (kind, channel_id) = (kind.to_string(), channel_id.to_string());
        if *self.demo() {
            return QString::from(
                "The demo has no microphone to listen to. Start Sluice without --demo to measure.",
            );
        }
        let data = &self.rust().data;
        let Some(channel) = data["channels"]
            .as_array()
            .and_then(|c| {
                c.iter()
                    .find(|c| c["id"].as_str() == Some(channel_id.as_str()))
            })
            .cloned()
        else {
            return QString::from("That channel is not there any more.");
        };
        let devices: Vec<String> = channel["devices"]
            .as_array()
            .map(|d| {
                d.iter()
                    .filter_map(Value::as_str)
                    .map(str::to_string)
                    .collect()
            })
            .unwrap_or_default();
        let Some(source) = crate::measure::source_for(&devices, &crate::engine::state_file())
        else {
            return QString::from(
                "No microphone is chosen for this channel yet, so there is nothing to listen to. Pick the microphone on \
                 the channel's input first, then measure again.",
            );
        };
        // the effects ahead of the gate, which the room is judged through (Measure my room only)
        let effects: Vec<Value> = channel["effects"].as_array().cloned().unwrap_or_default();
        let ahead: Vec<Value> = effects
            .iter()
            .take_while(|e| e["type"].as_str() != Some("noise_gate"))
            .cloned()
            .collect();
        let seconds = crate::measure::seconds_for(&kind);
        let cancel = std::sync::Arc::new(std::sync::atomic::AtomicBool::new(false));
        if let Ok(mut job) = MEASURE.lock() {
            if let Some(old) = job.as_ref() {
                old.cancel.store(true, std::sync::atomic::Ordering::Relaxed);
            }
            *job = Some(crate::measure::Job {
                kind: kind.clone(),
                channel: channel_id.clone(),
                started: Some(std::time::Instant::now()),
                seconds,
                cancel: cancel.clone(),
                result: None,
            });
        }
        crate::note!("sluice: {kind} measurement on {channel_id} from {source}");
        std::thread::spawn(move || {
            let rate = crate::measure::RATE;
            let found = match crate::measure::record(Some(&source), seconds, &cancel) {
                Err(e) if e == "stopped" => return,
                Err(e) => serde_json::json!({"status": "failed", "usable": false,
                    "message": format!("I cannot listen right now: {e}.")}),
                Ok((l, r, got)) => {
                    let rate = if got > 0 { got } else { rate };
                    match kind.as_str() {
                        "echo" => crate::measure::analyse_echo(&l, &r, rate),
                        "voice" => crate::measure::analyse_voice(&l, &r, rate),
                        _ => {
                            let run = |audio: &mut [Vec<f32>; 2]| {
                                for effect in &ahead {
                                    crate::chain::run_copy(effect, audio, rate);
                                }
                            };
                            crate::measure::analyse_room(&l, &r, rate, &run)
                        }
                    }
                }
            };
            if let Ok(mut job) = MEASURE.lock() {
                if let Some(job) = job.as_mut() {
                    if std::sync::Arc::ptr_eq(&job.cancel, &cancel) {
                        job.result = Some(found);
                    }
                }
            }
        });
        QString::default()
    }

    pub fn measure_state(&self) -> QString {
        let state = MEASURE
            .lock()
            .ok()
            .and_then(|j| j.as_ref().map(|j| j.state()))
            .unwrap_or_else(|| serde_json::json!({"state": "idle"}));
        QString::from(state.to_string().as_str())
    }

    pub fn measure_cancel(&self) {
        if let Ok(mut job) = MEASURE.lock() {
            if let Some(j) = job.take() {
                j.cancel.store(true, std::sync::atomic::Ordering::Relaxed);
            }
        }
    }

    pub fn measure_use(mut self: Pin<&mut Self>) -> QString {
        let Some((kind, channel_id, found)) = MEASURE.lock().ok().and_then(|mut j| {
            let job = j.take()?;
            Some((job.kind, job.channel, job.result?))
        }) else {
            return QString::default();
        };
        let usable = found["usable"].as_bool().unwrap_or(false)
            || found["quiet_fallback"].as_bool().unwrap_or(false);
        if !usable {
            return QString::default();
        }
        let value = found["value"].as_f64().unwrap_or(0.0);
        let (message, noise_ids, profile) = {
            let mut this = self.as_mut().rust_mut();
            let data = &mut this.data;
            let effects: Vec<Value> = data["channels"]
                .as_array()
                .and_then(|c| {
                    c.iter()
                        .find(|c| c["id"].as_str() == Some(channel_id.as_str()))
                })
                .and_then(|c| c["effects"].as_array().cloned())
                .unwrap_or_default();
            let first = |t: &str| {
                effects
                    .iter()
                    .find(|e| e["type"].as_str() == Some(t))
                    .and_then(|e| e["id"].as_str())
                    .map(str::to_string)
            };
            match kind.as_str() {
                "echo" => match first("echo_reducer") {
                    Some(id) => {
                        crate::edit::set_effect_param(data, &channel_id, &id, "reverb_time", value);
                        (format!("Room echo time is now {value:.1} s."), vec![], None)
                    }
                    None => (
                        "There is no Echo Reducer on this channel.".to_string(),
                        vec![],
                        None,
                    ),
                },
                "voice" => {
                    let id = first("gain")
                        .or_else(|| crate::edit::add_effect(data, &channel_id, "gain"));
                    match id {
                        Some(id) => {
                            let now = effects
                                .iter()
                                .find(|e| e["id"].as_str() == Some(id.as_str()))
                                .map(|e| crate::chain::param(e, "gain_db"))
                                .unwrap_or(0.0);
                            let new = (now + value).clamp(-24.0, 24.0);
                            crate::edit::set_effect_param(data, &channel_id, &id, "gain_db", new);
                            (
                                format!("Gain on this channel is now {new:+.1} dB."),
                                vec![],
                                None,
                            )
                        }
                        None => (
                            "A Gain effect could not be added.".to_string(),
                            vec![],
                            None,
                        ),
                    }
                }
                _ => {
                    let noise: Vec<String> = effects
                        .iter()
                        .filter(|e| e["type"].as_str() == Some("noise_reducer"))
                        .filter_map(|e| e["id"].as_str().map(str::to_string))
                        .collect();
                    let profile: Option<Vec<f64>> = found["profile"]
                        .as_array()
                        .map(|p| p.iter().filter_map(Value::as_f64).collect());
                    match first("noise_gate") {
                        Some(id) => {
                            crate::edit::set_effect_param(
                                data,
                                &channel_id,
                                &id,
                                "threshold_db",
                                value,
                            );
                            (
                                format!("The Noise Gate's threshold is now {value:.1} dB."),
                                noise,
                                profile,
                            )
                        }
                        None => (
                            "There is no Noise Gate on this channel.".to_string(),
                            noise,
                            profile,
                        ),
                    }
                }
            }
        };
        self.as_mut().publish(true);
        if let (Some(profile), false) = (profile, noise_ids.is_empty()) {
            if let Ok(e) = ENGINE.lock() {
                if let Some(e) = e.as_ref() {
                    e.noise_profile(noise_ids, profile);
                }
            }
        }
        QString::from(message.as_str())
    }

    pub fn export_settings(&self, path: &QString) -> QString {
        let path = local_path(&path.to_string());
        if path.as_os_str().is_empty() {
            return QString::from("No file was chosen.");
        }
        QString::from(
            match write_settings(&path, &self.rust().data) {
                Ok(()) => format!("Your settings are saved in {}.", path.display()),
                Err(e) => format!("The settings could not be written there ({e})."),
            }
            .as_str(),
        )
    }

    pub fn import_settings(mut self: Pin<&mut Self>, path: &QString) -> QString {
        let path = local_path(&path.to_string());
        let message = match read_settings_file(&path, self.as_ref().rust().data["version"].as_i64())
        {
            Err(e) => e,
            Ok(data) if *self.as_ref().demo() => {
                let _ = data;
                "The demo uses no saved settings, so nothing was imported.".to_string()
            }
            Ok(data) => {
                let config = config_path();
                if config.is_file() {
                    let _ =
                        std::fs::copy(&config, config.with_file_name("config.before-import.json"));
                }
                self.as_mut().rust_mut().data = data;
                self.as_mut().publish(true);
                crate::note!("sluice: settings taken from {}", path.display());
                "Done: Sluice uses these settings now. Your previous ones are kept as config.before-import.json.".to_string()
            }
        };
        QString::from(message.as_str())
    }

    pub fn backups(&self) -> QString {
        let list: Vec<Value> = sluice_dsp::service::settings::list_backups(&config_path())
            .into_iter()
            .map(|p| serde_json::json!({"path": p.to_string_lossy(), "label": backup_label(&p)}))
            .collect();
        QString::from(Value::from(list).to_string().as_str())
    }

    pub fn cli(&self, args_json: &QString) -> QString {
        let args: Vec<String> = serde_json::from_str(&args_json.to_string()).unwrap_or_default();
        let out = std::process::Command::new(cli_program())
            .args(&args)
            .stdin(std::process::Stdio::null())
            .output();
        QString::from(
            match out {
                Ok(o) => format!(
                    "{}{}",
                    String::from_utf8_lossy(&o.stdout),
                    String::from_utf8_lossy(&o.stderr)
                ),
                Err(e) => format!("Sluice's command-line program could not be run ({e})."),
            }
            .trim_end(),
        )
    }

    pub fn autostart_state(&self) -> QString {
        let base = std::env::var("XDG_CONFIG_HOME")
            .ok()
            .filter(|v| !v.is_empty())
            .map(PathBuf::from)
            .unwrap_or_else(|| {
                PathBuf::from(std::env::var("HOME").unwrap_or_default()).join(".config")
            });
        QString::from(
            match std::fs::read_to_string(base.join("autostart/sluice.desktop")) {
                Ok(text) if text.contains("--minimized") => "minimized",
                Ok(_) => "window",
                Err(_) => "off",
            },
        )
    }

    pub fn uninstall_after_quit(&self, keep_settings: bool) {
        // a separate program that waits for this one to end (it removes the folder this window runs from)
        let cli = cli_program();
        let keep = if keep_settings {
            " --keep-settings"
        } else {
            ""
        };
        let script = format!(
            "while kill -0 {} 2>/dev/null; do sleep 0.2; done; exec '{}' --uninstall --yes{keep}",
            std::process::id(),
            cli.to_string_lossy().replace('\'', "'\\''")
        );
        let log = crate::log::state_dir().join("uninstall.log");
        let output = std::fs::File::create(&log).ok();
        let mut command = std::process::Command::new("setsid");
        command
            .args(["sh", "-c", &script])
            .stdin(std::process::Stdio::null());
        if let Some(file) = output {
            if let Ok(copy) = file.try_clone() {
                command.stdout(file).stderr(copy);
            }
        }
        match command.spawn() {
            Ok(_) => {
                crate::note!(
                    "sluice: removing Sluice once the window has closed (details: {})",
                    log.display()
                );
                QUIT.store(true, std::sync::atomic::Ordering::Relaxed);
            }
            Err(e) => crate::note!("sluice: could not start the uninstaller: {e}"),
        }
    }

    pub fn should_quit(&self) -> bool {
        QUIT.load(std::sync::atomic::Ordering::Relaxed)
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
            "mic_muted": MIC_MUTED.load(std::sync::atomic::Ordering::Relaxed),
            "health": health,
            "moves": l.moves.iter().rev().take(5).map(|(a, k, w)| serde_json::json!([a, k, w])).collect::<Vec<_>>(),
            "moves_total": l.moves_total,
            "notices": l.notices,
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

/// What the updater found or did, for the window: {"state": "checking"|"none"|"available"|"downloading"|"ready"|"error",
/// "version", "message", "can_install", "previous"}.
static UPDATE: std::sync::Mutex<Option<Value>> = std::sync::Mutex::new(None);

fn set_update(v: Value) {
    if let Ok(mut u) = UPDATE.lock() {
        *u = Some(v);
    }
}

static WATCH_AT: std::sync::Mutex<Option<std::time::Instant>> = std::sync::Mutex::new(None);

/// The live levels for the control socket, 0 to 1: "ch:<channel>:<mix>" after effects and fader, "mix:<mix>" at each output.
fn meters() -> Value {
    let mut out = serde_json::Map::new();
    let Ok(engine) = ENGINE.lock() else {
        return Value::Object(out);
    };
    let Some(e) = engine.as_ref() else {
        return Value::Object(out);
    };
    let l = e.live();
    let lin = |db: f64| {
        if db <= -90.0 {
            0.0
        } else {
            ((10f64.powf(db / 20.0)).min(1.0) * 1000.0).round() / 1000.0
        }
    };
    for (id, (out_db, _)) in &l.channels {
        for mix in ["monitor", "stream"] {
            out.insert(format!("ch:{id}:{mix}"), serde_json::json!(lin(*out_db)));
        }
    }
    for (id, db) in &l.mixes {
        out.insert(format!("mix:{id}"), serde_json::json!(lin(*db)));
    }
    Value::Object(out)
}

/// The first version's section of a changelog: from its "## " heading to the next one.
fn changelog_section(text: &str) -> String {
    let mut out = Vec::new();
    for line in text.lines() {
        if line.starts_with("## ") {
            if !out.is_empty() {
                break;
            }
            out.push(line.to_string());
        } else if !out.is_empty() {
            out.push(line.to_string());
        }
    }
    out.join("\n").trim().to_string()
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

    #[test]
    fn settings_take_only_the_values_the_window_offers() {
        use serde_json::json;
        assert!(
            setting_allowed("accent", &json!("nebula"))
                && !setting_allowed("accent", &json!("blue"))
        );
        assert!(
            setting_allowed("smoothness", &json!("max"))
                && !setting_allowed("smoothness", &json!("ultra"))
        );
        assert!(
            setting_allowed("buffer_frames", &json!(2048))
                && !setting_allowed("buffer_frames", &json!(100))
        );
        assert!(
            setting_allowed("plugins_noticed", &json!(["Mic: Thing"]))
                && !setting_allowed("plugins_noticed", &json!("Thing"))
        );
        assert!(
            setting_allowed("tray_style", &json!("dark"))
                && !setting_allowed("tray_style", &json!("pink"))
        );
        assert!(
            setting_allowed("readout_mode", &json!("each"))
                && !setting_allowed("readout_mode", &json!("some"))
        );
        assert!(
            setting_allowed("readout_all", &json!("P"))
                && !setting_allowed("readout_all", &json!("Q"))
        );
        assert!(!setting_allowed("readout_all", &json!("AB")));
        assert!(setting_allowed(
            "readout_each",
            &json!({"mic": "J", "game": "K"})
        ));
        assert!(!setting_allowed("readout_each", &json!({"mic": "Z"})));
        assert!(setting_allowed("skipped_version", &json!("0.15.0-beta.18")));
        assert!(!setting_allowed("skipped_version", &json!("x".repeat(41))));
    }

    use super::*;

    #[test]
    fn whats_new_is_the_first_section_of_the_changelog() {
        let text = "# Changelog\n\n## 2.0\nNew.\n- a\n\n## 1.0\nOld.\n";
        assert_eq!(changelog_section(text), "## 2.0\nNew.\n- a");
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
