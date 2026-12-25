// SPDX-License-Identifier: GPL-3.0-or-later
//! The bug report: what a beta tester sends when something goes wrong. It is shown in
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
/// The report. `window` is what only the window knows (its graphics), as sections put in before
/// the log; the command line gives none.
pub fn build(
    settings: &Value,
    live: &Live,
    qt_version: &str,
    obs: Option<&Value>,
    window: &[(String, String)],
) -> String {
    let mut out = String::new();
    out.push_str(&format!(
        "Sluice bug report, {} UTC\n\n",
        crate::log::stamp()
    ));
    out.push_str(&section(
        "Sluice",
        &format!(
            "version {} (the Rust window, sluice-window {})\n{}",
            env!("SLUICE_VERSION"),
            env!("CARGO_PKG_VERSION"),
            usage()
        ),
    ));
    out.push_str(&section(
        "Last session",
        &last_session(&std::fs::read_to_string(crate::log::log_path()).unwrap_or_default()),
    ));
    let env = |k: &str| std::env::var(k).unwrap_or_else(|_| "(not set)".into());
    out.push_str(&section(
        "System",
        &format!(
            "{}\nkernel {}\ndesktop {} ({})\nQt {}\n{}\ninstalled: {}\nset for drawing: {}",
            os_name(),
            std::fs::read_to_string("/proc/sys/kernel/osrelease")
                .unwrap_or_default()
                .trim(),
            env("XDG_CURRENT_DESKTOP"),
            env("XDG_SESSION_TYPE"),
            qt_version,
            computer_text(
                &std::fs::read_to_string("/proc/cpuinfo").unwrap_or_default(),
                &std::fs::read_to_string("/proc/meminfo").unwrap_or_default()
            ),
            install_text(),
            drawing_settings(|k| std::env::var(k).ok())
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
    let dump = run("pw-dump", &[]);
    out.push_str(&section("Your sound devices", &sound_devices(&dump)));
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
    // what the window warns about now (a voice app switched, OBS recording twice): 0.15.0-beta.23, "none" said out loud
    out.push_str(&section(
        "Warnings",
        &if live.notices.is_empty() {
            "none".to_string()
        } else {
            live.notices.join("\n")
        },
    ));
    // (0.16.0-beta.2) your own presets (the voice line names the one a channel started from) and the Steam games' names
    let mine =
        crate::presets::load_mine(&crate::paths::config_path().with_file_name("presets.json"));
    let steam: std::collections::HashMap<String, String> =
        crate::catalog::steam_games(&crate::catalog::steam_roots())
            .into_iter()
            .map(|e| (e.key, e.name))
            .collect();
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
            .map(effect_text)
            .collect();
        // (0.15.0-beta.23: the devices and apps by name, and each effect's values: a report said "6 app(s)", and the
        // gate's threshold could not be seen)
        // (0.16.0-beta.1) the front's three voice dials, as the window shows them; (0.16.0-beta.2) where the voice started
        // (the style, your own preset or, for settings from before, the nearest style) and what moved since, in Advanced's
        // words: the report of 2026-12-17 said "style your own" for Natural with two values moved
        let v = crate::presets::voice_summary(settings, c["id"].as_str().unwrap_or(""), &mine);
        let voice = if c["effects"].as_array().is_some_and(|e| !e.is_empty()) {
            voice_text(&v)
        } else {
            String::new()
        };
        channels.push_str(&format!(
            "{}: {}{}; own device {}{voice}\n  devices: {}\n  apps: {}\n  effects: {}\n",
            c["id"].as_str().unwrap_or("?"),
            levels_and_mutes(c),
            link_gap_text(c),
            c["separate_output"].as_bool().unwrap_or(false),
            names(&c["devices"], "the default microphone"),
            app_names(&c["apps"], &steam),
            if effects.is_empty() {
                "none".into()
            } else {
                effects.join("; ")
            }
        ));
    }
    out.push_str(&section(
        "Settings",
        &format!(
            "buffer {} frames, update channel {}\n{}\nplugins taken off: {}\nyour own presets: {}\n{}",
            settings["buffer_frames"],
            settings["update_channel"].as_str().unwrap_or("?"),
            window_text(settings),
            retired_plugins(settings),
            if mine.is_empty() { "none".to_string() } else { mine.keys().cloned().collect::<Vec<_>>().join(", ") },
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
            // (0.16.0-beta.2: the mixes by the names the window gives them, You and Stream, not "monitor" and "stream")
            format!(
                "{} to {}{}",
                mix_name(id),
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
    out.push_str(&section("Apps playing", &streams(&dump)));
    // how soon each app was moved to its channel after it started playing (0.15.0-beta.27)
    out.push_str(&section(
        "App moves (the last 30, the same app together: how soon after it appeared)",
        &app_moves_text(&live.app_moves),
    ));
    if let Some(o) = obs {
        out.push_str(&section("OBS", &obs_text(o)));
    }
    out.push_str(&section(
        "Sluice's devices and links (each link once: what plays into what)",
        &sluice_links(&run("pw-link", &["-l"])),
    ));
    for (title, body) in window {
        out.push_str(&section(title, body));
    }
    out.push_str(&section(
        "Log (the last 200 lines)",
        &tail(&crate::log::log_path(), 200),
    ));
    let home = crate::paths::home().to_string_lossy().into_owned();
    let user = std::env::var("USER")
        .or_else(|_| std::env::var("LOGNAME"))
        .ok()
        .filter(|u| !u.is_empty())
        // (neither is set: your home folder is named after you)
        .or_else(|| home.rsplit('/').next().map(str::to_string))
        .unwrap_or_default();
    let host = std::fs::read_to_string("/proc/sys/kernel/hostname")
        .unwrap_or_default()
        .trim()
        .to_string();
    sluice_dsp::service::redact::anonymize(&out, &home, &user, &host)
}

/// The graphics cards and their drivers, from /sys/class/drm: "card1: amdgpu (1002:73BF)".
pub fn graphics_cards() -> String {
    let mut cards: Vec<String> = std::fs::read_dir("/sys/class/drm")
        .into_iter()
        .flatten()
        .flatten()
        .filter_map(|e| {
            let name = e.file_name().into_string().ok()?;
            let rest = name.strip_prefix("card")?;
            if rest.is_empty() || !rest.chars().all(|c| c.is_ascii_digit()) {
                return None; // (card1-DP-1 and the like are its outputs)
            }
            let uevent =
                std::fs::read_to_string(e.path().join("device/uevent")).unwrap_or_default();
            let get = |k: &str| {
                uevent
                    .lines()
                    .find_map(|l| l.strip_prefix(k))
                    .unwrap_or("?")
                    .to_string()
            };
            Some(format!("{name}: {} ({})", get("DRIVER="), get("PCI_ID=")))
        })
        .collect();
    cards.sort();
    if cards.is_empty() {
        "graphics cards: none found".into()
    } else {
        format!("graphics cards: {}", cards.join(", "))
    }
}

/// "a, b" from a list of names, or "none" when it is empty; an empty name is `blank` (a channel's "" device is the
/// default microphone).
fn names(list: &Value, blank: &str) -> String {
    let v: Vec<&str> = list
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(Value::as_str)
        .map(|n| if n.is_empty() { blank } else { n })
        .collect();
    if v.is_empty() {
        "none".to_string()
    } else {
        v.join(", ")
    }
}

/// An effect with its values: "noise_gate (depth_db 24, threshold_db -45)", and "off" when it is.
fn effect_text(e: &Value) -> String {
    let mut params: Vec<String> = e["params"]
        .as_object()
        .into_iter()
        .flatten()
        .map(|(k, v)| match v.as_f64() {
            Some(n) => format!("{k} {}", (n * 100.0).round() / 100.0),
            None => format!("{k} {v}"),
        })
        .collect();
    params.sort();
    format!(
        "{}{}{}",
        e["type"].as_str().unwrap_or("?"),
        if params.is_empty() {
            String::new()
        } else {
            format!(" ({})", params.join(", "))
        },
        if e["bypass"].as_bool().unwrap_or(false) {
            " off"
        } else {
            ""
        }
    )
}

/// The window's choices that change how much it draws (0.16.0-beta.1: one look, so the look, glass and accent went), and
/// the choices the new window added.
fn window_text(s: &Value) -> String {
    let or = |k: &str, d: &str| {
        s[k].as_str()
            .filter(|v| !v.is_empty())
            .unwrap_or(d)
            .to_string()
    };
    let seen = |k: &str| {
        s["hints_seen"]
            .as_array()
            .is_some_and(|a| a.iter().any(|h| h.as_str() == Some(k)))
    };
    let (asked, placed) = new_apps(s);
    format!(
        "reduce motion {}, text size {}, first run {}, talking-while-muted warning {}\nnew apps asked about: {}\nnew apps placed by themselves: {}",
        s["reduce_effects"].as_bool().unwrap_or(false),
        or("text_size", "normal"),
        if seen("firstrun") { "done or skipped" } else { "not done" },
        if s["warn_talking_muted"].as_bool() == Some(false) { "off" } else { "on" },
        if asked.is_empty() { "none".to_string() } else { asked.join(", ") },
        if placed.is_empty() { "none".to_string() } else { placed.join(", ") }
    )
}

/// (0.16.0-beta.5) the new apps asked about, and those Sluice placed by itself (a desktop service to System, a Steam game to
/// Game) with why: plasmashell, placed by itself, was listed as asked about
fn new_apps(s: &Value) -> (Vec<String>, Vec<String>) {
    let hints: Vec<&str> = s["hints_seen"]
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(Value::as_str)
        .collect();
    let service = |k: &str| hints.contains(&format!("desktop-service:{k}").as_str());
    let placed_mark = |k: &str| hints.contains(&format!("placed-app:{k}").as_str());
    let mut asked = vec![];
    let mut placed = vec![];
    for h in &hints {
        if let Some(k) = h.strip_prefix("desktop-app:") {
            if !service(k) && !placed_mark(k) {
                asked.push(k.to_string());
            }
        } else if let Some(k) = h.strip_prefix("desktop-service:") {
            placed.push(format!("{k} (a desktop service)"));
        } else if let Some(k) = h.strip_prefix("placed-app:") {
            if !service(k) {
                placed.push(format!(
                    "{k} ({})",
                    if k.starts_with(crate::catalog::STEAM_PREFIX) {
                        "a Steam game"
                    } else {
                        "by itself"
                    }
                ));
            }
        }
    }
    (asked, placed)
}

/// The VST3 plugins taken off channels (kept in the settings, not loaded), or "none".
fn retired_plugins(s: &Value) -> String {
    let mut out = vec![];
    for c in s["channels"].as_array().into_iter().flatten() {
        for e in c["effects"].as_array().into_iter().flatten() {
            let t = e["type"].as_str().unwrap_or("");
            if e["kind"].as_str() == Some("vst3") || t == "plugin" || t == "vst3" {
                let name = e["plugin_name"]
                    .as_str()
                    .filter(|n| !n.is_empty())
                    .or(e["name"].as_str())
                    .unwrap_or("a plugin");
                out.push(format!("{}: {name}", c["id"].as_str().unwrap_or("?")));
            }
        }
    }
    if out.is_empty() {
        "none".into()
    } else {
        out.join(", ")
    }
}

/// The window's own use of memory and processor time, read from /proc (the window that is running, also when the command
/// line makes the report): "memory 108 MB (49 MB its own), processor 1.8% on average since it started, 12 threads".
fn usage() -> String {
    let pid = std::fs::read_dir("/proc")
        .into_iter()
        .flatten()
        .flatten()
        .filter_map(|e| e.file_name().into_string().ok())
        .filter(|n| n.chars().all(|c| c.is_ascii_digit()))
        .find(|p| {
            std::fs::read_to_string(format!("/proc/{p}/comm"))
                .is_ok_and(|c| c.trim() == "sluice-window")
        });
    let Some(pid) = pid else {
        return "the window is not running".into();
    };
    let status = std::fs::read_to_string(format!("/proc/{pid}/status")).unwrap_or_default();
    let stat = std::fs::read_to_string(format!("/proc/{pid}/stat")).unwrap_or_default();
    let uptime = std::fs::read_to_string("/proc/uptime").unwrap_or_default();
    // SAFETY: sysconf only reads a value
    let hz = unsafe { libc::sysconf(libc::_SC_CLK_TCK) }.max(1) as f64;
    // (0.15.0-beta.29) an update restarts the window in the same process, so the process's own start and processor time
    // counted the session before it too: the window notes where its session began, and the numbers start there
    let since = std::fs::read_to_string(crate::log::state_dir().join("session-start"))
        .ok()
        .and_then(|t| session_mark(&t, &pid));
    usage_text(&status, &stat, &uptime, hz, since)
}

/// The mark the window leaves when its session starts: "<pid> <seconds since boot> <processor ticks so far>".
fn session_mark(text: &str, pid: &str) -> Option<(f64, f64)> {
    let mut it = text.split_whitespace();
    if it.next()? != pid {
        return None; // (a mark from another run)
    }
    Some((it.next()?.parse().ok()?, it.next()?.parse().ok()?))
}

/// Notes where this window's session begins (see usage): at start, and again after an update restarts it.
pub fn mark_session_start() {
    let stat = std::fs::read_to_string("/proc/self/stat").unwrap_or_default();
    let after: Vec<&str> = stat
        .rsplit_once(')')
        .map(|(_, r)| r.split_whitespace().collect())
        .unwrap_or_default();
    let ticks: f64 = [11, 12]
        .iter()
        .filter_map(|i| after.get(*i).and_then(|v| v.parse::<f64>().ok()))
        .sum();
    let up = std::fs::read_to_string("/proc/uptime")
        .ok()
        .and_then(|u| {
            u.split_whitespace()
                .next()
                .and_then(|v| v.parse::<f64>().ok())
        })
        .unwrap_or(0.0);
    let dir = crate::log::state_dir();
    let _ = std::fs::create_dir_all(&dir);
    let _ = std::fs::write(
        dir.join("session-start"),
        format!("{} {up:.2} {ticks}\n", std::process::id()),
    );
}

fn usage_text(
    status: &str,
    stat: &str,
    uptime: &str,
    hz: f64,
    since: Option<(f64, f64)>,
) -> String {
    let field = |k: &str| {
        status
            .lines()
            .find(|l| l.starts_with(k))
            .and_then(|l| l.split_whitespace().nth(1))
            .and_then(|v| v.parse::<u64>().ok())
            .unwrap_or(0)
    };
    // (the fields after the program's name, which is in brackets and may hold spaces)
    let after: Vec<&str> = stat
        .rsplit_once(')')
        .map(|(_, r)| r.split_whitespace().collect())
        .unwrap_or_default();
    let num = |i: usize| {
        after
            .get(i)
            .and_then(|v| v.parse::<f64>().ok())
            .unwrap_or(0.0)
    };
    let up: f64 = uptime
        .split_whitespace()
        .next()
        .and_then(|v| v.parse().ok())
        .unwrap_or(0.0);
    // utime, stime and starttime are fields 14, 15 and 22 of /proc/<pid>/stat: 11, 12 and 19 after the name
    let (start_up, start_ticks) = since.unwrap_or((num(19) / hz, 0.0));
    let busy = (num(11) + num(12) - start_ticks).max(0.0) / hz;
    let alive = up - start_up;
    let cpu = if alive > 0.0 {
        100.0 * busy / alive
    } else {
        0.0
    };
    // (0.15.0-beta.27: the highest it has been and how long it has run, so a slow leak shows)
    let secs = alive.max(0.0) as u64;
    let running = if secs >= 3600 {
        format!("{} h {} min", secs / 3600, secs % 3600 / 60)
    } else {
        format!("{} min", secs / 60)
    };
    format!(
        "memory {} MB ({} MB its own, the most {} MB), processor {:.1}% on average since it started, {} threads\nrunning for {running}",
        field("VmRSS:") / 1024,
        field("RssAnon:") / 1024,
        field("VmHWM:") / 1024,
        cpu,
        field("Threads:")
    )
}

/// The computer: its processor and memory (0.15.0-beta.27), from /proc/cpuinfo and /proc/meminfo.
fn computer_text(cpuinfo: &str, meminfo: &str) -> String {
    let model = cpuinfo
        .lines()
        .find(|l| l.starts_with("model name"))
        .and_then(|l| l.split_once(':'))
        .map(|(_, v)| v.trim().to_string())
        .unwrap_or_else(|| "an unknown processor".into());
    let threads = cpuinfo
        .lines()
        .filter(|l| l.starts_with("processor"))
        .count();
    let kb: f64 = meminfo
        .lines()
        .find(|l| l.starts_with("MemTotal:"))
        .and_then(|l| l.split_whitespace().nth(1))
        .and_then(|v| v.parse().ok())
        .unwrap_or(0.0);
    format!(
        "computer: {model}, {threads} threads, {:.1} GB of memory",
        kb / 1024.0 / 1024.0
    )
}

/// How this copy was installed and where (0.15.0-beta.27).
fn install_text() -> String {
    let Ok(exe) = std::env::current_exe() else {
        return "unknown".into();
    };
    let exe = exe.canonicalize().unwrap_or(exe);
    let folder = exe
        .parent()
        .map(|p| p.display().to_string())
        .unwrap_or_default();
    if exe.starts_with("/usr") {
        return format!("by your package manager, in {folder}");
    }
    if exe.components().any(|c| c.as_os_str() == "target") {
        return format!("built from source, running from {folder}");
    }
    let root = exe.parent().and_then(|p| p.parent());
    let by = root
        .and_then(|r| std::fs::read_to_string(r.join(".installed-by")).ok())
        .map(|t| t.trim().to_string())
        .filter(|t| !t.is_empty())
        .unwrap_or_else(|| "install.sh or the one-line installer (which one was not written down before 0.15.0-beta.27)".into());
    format!(
        "in {}, by {}{}",
        root.map(|r| r.display().to_string()).unwrap_or(folder),
        noted(&by),
        last_update(&std::fs::read_to_string(crate::log::log_path()).unwrap_or_default())
    )
}

/// (0.16.0-beta.5) the date at the end of the note Sluice wrote for a copy from before 0.15.0-beta.27 is when it wrote the
/// note, once ("…then Sluice's own updates, 2026-12-18"), so it read like the last update's date: said as "noted …"
fn noted(by: &str) -> String {
    match by.rsplit_once(", ") {
        Some((head, date))
            if head.ends_with("Sluice's own updates")
                && date.len() == 10
                && date.as_bytes()[4] == b'-' =>
        {
            format!("{head} (noted {date})")
        }
        _ => by.to_string(),
    }
}

/// (0.16.0-beta.5) the last update, from the log: "; last updated 0.16.0-beta.3 -> 0.16.0-beta.4, 2026-12-19 00:14 UTC"
fn last_update(log: &str) -> String {
    log.lines()
        .rev()
        .find_map(|l| {
            let (stamp, rest) = l.split_once(" sluice: updated ")?;
            let stamp = stamp.get(..16)?;
            Some(format!("; last updated {}, {stamp} UTC", rest.trim()))
        })
        .unwrap_or_default()
}

/// The settings that change how Qt draws or which graphics card it uses, when any is set (0.15.0-beta.27).
fn drawing_settings(get: impl Fn(&str) -> Option<String>) -> String {
    let set: Vec<String> = [
        "QT_QPA_PLATFORM",
        "QSG_RHI_BACKEND",
        "QT_QUICK_BACKEND",
        "QSG_RENDER_LOOP",
        "QT_SCALE_FACTOR",
        "QT_SCREEN_SCALE_FACTORS",
        "QT_ENABLE_HIGHDPI_SCALING",
        "QT_FONT_DPI",
        "DRI_PRIME",
        "__NV_PRIME_RENDER_OFFLOAD",
        "__GLX_VENDOR_LIBRARY_NAME",
        "__EGL_VENDOR_LIBRARY_FILENAMES",
        "LIBGL_ALWAYS_SOFTWARE",
    ]
    .iter()
    .filter_map(|k| get(k).map(|v| format!("{k}={v}")))
    .collect();
    if set.is_empty() {
        "nothing".into()
    } else {
        set.join(", ")
    }
}

/// Your real sound devices (not Sluice's), each with how it runs now (0.15.0-beta.27), from pw-dump.
fn sound_devices(dump: &str) -> String {
    let Ok(Value::Array(objects)) = serde_json::from_str::<Value>(dump) else {
        return "(pw-dump gave nothing)".into();
    };
    let mut lines = vec![];
    for o in &objects {
        if o["type"].as_str() != Some("PipeWire:Interface:Node") {
            continue;
        }
        let props = &o["info"]["props"];
        let class = props["media.class"].as_str().unwrap_or("");
        let kind = match class {
            "Audio/Sink" => "output",
            "Audio/Source" => "input",
            _ => continue,
        };
        let name = props["node.name"].as_str().unwrap_or("?");
        if name.starts_with(crate::engine::PREFIX) {
            continue;
        }
        let format = &o["info"]["params"]["Format"][0];
        let pick = |key: &str, prop: &str| {
            format[key]
                .as_u64()
                .map(|v| v.to_string())
                .or_else(|| format[key].as_str().map(str::to_string))
                .or_else(|| props[prop].as_u64().map(|v| v.to_string()))
                .or_else(|| props[prop].as_str().map(str::to_string))
        };
        // (only what is known: an idle device often says only its channels; 0.15.0-beta.28, it said "? ? Hz")
        let format_rate: Vec<String> = [
            pick("format", "audio.format"),
            pick("rate", "audio.rate").map(|r| format!("{r} Hz")),
        ]
        .into_iter()
        .flatten()
        .collect();
        let how = match (format_rate.join(" "), pick("channels", "audio.channels")) {
            (fr, None) if fr.is_empty() => "format not known while it is idle".to_string(),
            (fr, None) => fr,
            (fr, Some(c)) if fr.is_empty() => format!("{c} channels"),
            (fr, Some(c)) => format!("{fr}, {c} channels"),
        };
        let virt = if props["node.virtual"].as_str() == Some("true")
            || props["node.virtual"].as_bool() == Some(true)
        {
            ", virtual"
        } else {
            ""
        };
        lines.push(format!(
            "{kind}: {name} ({}): {how}, {}{virt}",
            props["node.description"]
                .as_str()
                .unwrap_or("no description"),
            o["info"]["state"].as_str().unwrap_or("?")
        ));
    }
    lines.sort();
    if lines.is_empty() {
        "none found".into()
    } else {
        lines.join("\n")
    }
}

/// How the session before this one ended (0.15.0-beta.27), from the log: each session starts with a "--- sluice session
/// started" line, and a clean end says "shut down cleanly".
fn last_session(log: &str) -> String {
    let starts: Vec<usize> = log
        .match_indices("--- sluice session started")
        .map(|(i, _)| i)
        .collect();
    let [.., before, now] = starts[..] else {
        return "no earlier session in the log".into();
    };
    let earlier = &log[before..now];
    if earlier.contains("shut down cleanly") {
        return "ended cleanly".into();
    }
    let last = earlier
        .lines()
        .rev()
        .find(|l| !l.trim().is_empty() && !l.starts_with("---"))
        .unwrap_or("(nothing)");
    format!("did NOT end cleanly (it crashed, froze, or was stopped); its last line: {last}")
}

/// A channel's levels, mutes and Link: "You 80% (-5.8 dB), Stream 100% (+0.0 dB) muted, linked" (0.16.0-beta.1: You and
/// Stream were Listen and Broadcast).
fn levels_and_mutes(c: &Value) -> String {
    let mut parts = vec![];
    for (id, name) in [("monitor", "You"), ("stream", "Stream")] {
        let db = c["levels"][id].as_f64().unwrap_or(0.0);
        let pct = if db <= -60.0 {
            0.0
        } else {
            100.0 * 10f64.powf(db / 60.0)
        };
        let muted = c["mutes"][id].as_bool().unwrap_or(false);
        // (rounded first, and -0.0 made 0.0: a level a hair under zero said "-0.0 dB", 0.15.0-beta.27)
        let db = (db * 10.0).round() / 10.0 + 0.0;
        parts.push(format!(
            "{name} {pct:.0}% ({db:+.1} dB){}",
            if muted { " muted" } else { "" }
        ));
    }
    // (0.16.0-beta.10) the microphone's third mute
    if c["mutes"][crate::engine::CHAT].as_bool() == Some(true) {
        parts.push("voice chats muted".into());
    }
    parts.push(
        if c["linked"].as_bool().unwrap_or(false) {
            "linked"
        } else {
            "not linked"
        }
        .to_string(),
    );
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

/// A mix by the name the window gives it (0.16.0-beta.2).
fn mix_name(id: &str) -> &str {
    match id {
        "monitor" => "You",
        "stream" => "Stream",
        other => other,
    }
}

/// How far apart Link keeps a linked channel's two levels, when they differ (0.16.0-beta.2).
fn link_gap_text(c: &Value) -> String {
    if !c["linked"].as_bool().unwrap_or(false) {
        return String::new();
    }
    let gap = c["link_gap"]["stream"]
        .as_f64()
        .zip(c["link_gap"]["monitor"].as_f64())
        .map(|(s, m)| s - m)
        .unwrap_or_else(|| {
            c["levels"]["stream"].as_f64().unwrap_or(0.0)
                - c["levels"]["monitor"].as_f64().unwrap_or(0.0)
        });
    let gap = (gap * 10.0).round() / 10.0 + 0.0;
    if gap.abs() < 0.05 {
        String::new()
    } else {
        format!(
            " (Link keeps Stream {:.1} dB {} You)",
            gap.abs(),
            if gap < 0.0 { "below" } else { "above" }
        )
    }
}

/// Apps by name: a Steam game's number with its name where this computer's Steam knows it (0.16.0-beta.2: a report listed
/// eight "steam:1240440"s).
fn app_names(list: &Value, steam: &std::collections::HashMap<String, String>) -> String {
    let v: Vec<String> = list
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(Value::as_str)
        .map(|k| match steam.get(k) {
            Some(n) => format!("{k} ({n})"),
            None => k.to_string(),
        })
        .collect();
    if v.is_empty() {
        "none".into()
    } else {
        v.join(", ")
    }
}

/// The voice line: "voice: Natural, changed: even out, limit; started from Natural and Normal (the nearest: settings
/// from before 0.16.0-beta.2); noise low, tone +0.0 dB, steady on".
fn voice_text(v: &Value) -> String {
    let style = v["style"].as_str().unwrap_or("");
    let base = v["base_style"].as_str().unwrap_or("");
    let moved: Vec<&str> = v["changed"]
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(Value::as_str)
        .map(crate::presets::part_name)
        .collect();
    let mine = |b: bool| if b { " (your own preset)" } else { "" };
    let now = if !style.is_empty() {
        format!(
            "{style}{}",
            mine(v["style_mine"].as_bool().unwrap_or(false))
        )
    } else if moved.is_empty() {
        format!("{base}{}", mine(v["base_mine"].as_bool().unwrap_or(false)))
    } else {
        format!(
            "{base}{}, changed: {}",
            mine(v["base_mine"].as_bool().unwrap_or(false)),
            moved.join(", ")
        )
    };
    let room = v["base_room"]
        .as_str()
        .filter(|r| !r.is_empty())
        .unwrap_or("?");
    // (0.16.0-beta.3) on a style or your own preset exactly, that is where it is, with its room; "started from" only
    // when something moved (a report said "Matt (your own preset); started from Natural and Normal")
    let start = if !style.is_empty() {
        format!("room {room}")
    } else {
        format!(
            "started from {} and {room}{}",
            if base.is_empty() { "?" } else { base },
            if v["derived"].as_bool().unwrap_or(false) {
                " (the nearest: not kept yet)"
            } else {
                ""
            }
        )
    };
    format!(
        "\n  voice: {now}; {start}; noise {}, tone {}, steady {}",
        v["noise"].as_str().unwrap_or("?"),
        if v["tone_custom"].as_bool().unwrap_or(false) {
            "custom".to_string()
        } else {
            format!("{:+.1} dB", v["tone"].as_f64().unwrap_or(0.0) + 0.0)
        },
        if v["steady"].as_bool().unwrap_or(false) {
            "on"
        } else {
            "off"
        },
    )
}

/// Where a mix really plays. Stream always goes to Sluice: Stream (OBS records it); a person hears it only with
/// "Hear my stream", through the You mix's output. (0.15.0-beta.22: the report said "the default output")
fn mix_destination(id: &str, device: Option<&str>, settings: &Value) -> String {
    if id == "stream" {
        let heard = settings["hear_broadcast"].as_bool().unwrap_or(false);
        return format!(
            "Sluice: Stream (sluice_stream_mic){}",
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
    // (0.15.0-beta.23: no space at the end when OBS gives no version, as when it is closed)
    let version = o["version"].as_str().filter(|v| !v.is_empty());
    // (0.16.0-beta.2: in words; a report said "not-running: OBS is not open")
    let status_words = match status {
        "connected" => "connected",
        "not-running" => "not running",
        "connecting" => "connecting",
        "disabled" => "turned off",
        "failed" => "could not connect",
        "no-obs" => "not installed",
        "wrong-password" => "the password did not work",
        "off" => "off (Sluice does not connect to OBS)",
        other => other,
    };
    format!(
        "{}{}{}{}{}\nsources: {}",
        status_words,
        why.map(|d| format!(": {d}")).unwrap_or_default(),
        // (0.16.0-beta.5: named, and as the last one seen when OBS is not connected; it read "not open (…) 33.0.3")
        version
            .map(|v| if status == "connected" {
                format!(" to OBS {v}")
            } else {
                format!("; the last OBS seen was {v}")
            })
            .unwrap_or_default(),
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
    let home = crate::paths::home();
    let name = format!(
        "sluice-report-{}.txt",
        crate::log::stamp().replace([' ', ':'], "-")
    );
    let path = home.join(name);
    std::fs::write(&path, text).map_err(|e| e.to_string())?;
    Ok(path)
}

/// (0.16.0-beta.5) the app moves, one line for each app and where it went, in the order they last moved: one game's
/// streams filled all ten lines, and nothing said how a Steam game was known
fn app_moves_text(moves: &[(String, String, u64, String)]) -> String {
    if moves.is_empty() {
        return "none since Sluice started".to_string();
    }
    let mut groups: Vec<(String, String, String, Vec<u64>)> = vec![];
    for (name, to, ms, via) in moves {
        if let Some(i) = groups.iter().position(|g| &g.0 == name && &g.1 == to) {
            let mut g = groups.remove(i);
            g.3.push(*ms);
            if !via.is_empty() {
                g.2 = via.clone();
            }
            groups.push(g);
        } else {
            groups.push((name.clone(), to.clone(), via.clone(), vec![*ms]));
        }
    }
    groups
        .iter()
        .map(|(name, to, via, times)| {
            let when = if times.len() == 1 {
                format!("{} ms", times[0])
            } else {
                format!(
                    "{} times, {} to {} ms",
                    times.len(),
                    times.iter().min().unwrap_or(&0),
                    times.iter().max().unwrap_or(&0)
                )
            };
            let how = if via.is_empty() {
                String::new()
            } else {
                format!(" (a Steam game, known by {via})")
            };
            // (0.16.0-beta.7: or, for a Windows program that is no Steam game, where it comes from)
            let how = if via.starts_with("Wine") {
                format!(" ({via})")
            } else {
                how
            };
            format!("{name} to {to}: {when}{how}")
        })
        .collect::<Vec<_>>()
        .join("\n")
}

#[cfg(test)]
mod tests {
    /// (0.16.0-beta.5) an app placed by itself is not listed as asked about (plasmashell was)
    #[test]
    fn apps_placed_by_themselves_are_not_listed_as_asked_about() {
        let s = serde_json::json!({"hints_seen": ["desktop-app:konsole", "desktop-app:kded6", "desktop-app:plasmashell",
            "desktop-service:plasmashell", "placed-app:plasmashell", "placed-app:steam:730", "firstrun"]});
        let (asked, placed) = super::new_apps(&s);
        assert_eq!(asked, vec!["konsole", "kded6"]);
        assert_eq!(
            placed,
            vec![
                "plasmashell (a desktop service)",
                "steam:730 (a Steam game)"
            ]
        );
    }

    /// (0.16.0-beta.5) the note's date is said as when it was noted, and the last update comes from the log
    #[test]
    fn the_install_line_says_when_it_was_noted_and_the_last_update() {
        assert_eq!(
            super::noted("install.sh or the one-line installer (before 0.15.0-beta.27), then Sluice's own updates, 2026-12-18"),
            "install.sh or the one-line installer (before 0.15.0-beta.27), then Sluice's own updates (noted 2026-12-18)"
        );
        assert_eq!(
            super::noted("install.sh, 0.15.0-beta.27"),
            "install.sh, 0.15.0-beta.27"
        );
        let log = "2026-12-18 23:03:22 sluice: updated 0.16.0-beta.2 -> 0.16.0-beta.3\n\
                   2026-12-19 00:14:04 sluice: updated 0.16.0-beta.3 -> 0.16.0-beta.4\n\
                   2026-12-19 00:14:04 sluice: installed the update to 0.16.0-beta.4; starting it\n";
        assert_eq!(
            super::last_update(log),
            "; last updated 0.16.0-beta.3 -> 0.16.0-beta.4, 2026-12-19 00:14 UTC"
        );
        assert_eq!(super::last_update(""), "");
    }

    /// (0.16.0-beta.5) one line for each app and channel, with how a Steam game was known
    #[test]
    fn app_moves_are_grouped_and_say_how_a_game_was_known() {
        let m = |n: &str, to: &str, ms: u64, via: &str| {
            (n.to_string(), to.to_string(), ms, via.to_string())
        };
        let text = super::app_moves_text(&[
            m("svchost.exe", "sluice_desktop", 3, ""),
            m("Halo", "sluice_ch_game", 24, "the program that started it"),
            m("Chrome", "sluice_ch_browser", 30, ""),
            m("Halo", "sluice_ch_game", 4781, "its own program"),
        ]);
        assert_eq!(
            text,
            "svchost.exe to sluice_desktop: 3 ms\nChrome to sluice_ch_browser: 30 ms\n\
             Halo to sluice_ch_game: 2 times, 24 to 4781 ms (a Steam game, known by its own program)"
        );
        assert_eq!(super::app_moves_text(&[]), "none since Sluice started");
    }

    use super::*;

    #[test]
    fn pipewire_is_named_with_its_version() {
        let info = "\tid: 0\n\tpermissions: rwxm\n\ttype: PipeWire:Interface:Core/4\n\tcookie: 1\n\tuser-name: \"m\"\n\thost-name: \"pc\"\n\tversion: \"1.6.12\"\n\tname: \"pipewire-0\"\n*\tproperties:\n*\t\tcore.name = \"pipewire-0\"\n";
        assert_eq!(pipewire_version(info), "PipeWire 1.6.12");
        assert_eq!(pipewire_version(""), "PipeWire: pw-cli did not answer");
    }

    #[test]
    fn the_stream_goes_to_its_own_device() {
        let off = serde_json::json!({});
        assert_eq!(
            mix_destination("stream", None, &off),
            "Sluice: Stream (sluice_stream_mic)"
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
            // (0.16.0-beta.2: in words; it said "not-running:")
            obs_text(&o).starts_with("not running: OBS is not open"),
            "{}",
            obs_text(&o)
        );
        let c = serde_json::json!({"status": "connected", "detail": "", "version": "31.0"});
        assert!(
            // (0.16.0-beta.5: "to OBS 31.0"; the version stood alone)
            obs_text(&c).starts_with("connected to OBS 31.0"),
            "{}",
            obs_text(&c)
        );
        // (0.16.0-beta.5) closed, the last version seen says so: it read "… (Sluice connects when it opens) 33.0.3"
        let closed = serde_json::json!({"status": "not-running", "detail": "OBS is not open (Sluice connects when it opens)", "version": "33.0.3"});
        assert!(
            obs_text(&closed).starts_with("not running: OBS is not open (Sluice connects when it opens); the last OBS seen was 33.0.3\n"),
            "{}",
            obs_text(&closed)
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
            // (0.16.0-beta.1: You and Stream, and whether they are linked)
            "You 0% (-60.0 dB) muted, Stream 100% (+0.0 dB), not linked"
        );
        // a level a hair under zero is +0.0 dB, never -0.0
        let c = serde_json::json!({"levels": {"monitor": -0.02, "stream": -0.04}, "linked": true});
        assert_eq!(
            levels_and_mutes(&c),
            "You 100% (+0.0 dB), Stream 100% (+0.0 dB), linked"
        );
        let o = serde_json::json!({"status": "connected", "version": "33.0.3", "streaming": true, "recording": false,
            "sources": [{"name": "Mic", "kind": "pulse_input_capture", "device": "sluice_stream_mic", "muted": false}]});
        assert_eq!(
            obs_text(&o),
            "connected to OBS 33.0.3, streaming\nsources: Mic (pulse_input_capture, sluice_stream_mic)"
        );
    }

    #[test]
    fn the_report_is_cleaned_of_your_name_and_home() {
        let settings: Value = serde_json::from_str(include_str!("demo.json")).unwrap();
        let window = [(
            "Window and graphics".to_string(),
            "OpenGL, scale 1".to_string(),
        )];
        let report = build(&settings, &Live::default(), "6.4.2", None, &window);
        let home = std::env::var("HOME").unwrap_or_default();
        if home.len() > 1 {
            assert!(!report.contains(&home), "the home folder is in the report");
        }
        assert!(report.contains("== Settings"));
        assert!(report.contains("mic:"));
        // (0.15.0-beta.23) what was missing: warnings said out loud, the window's sections, the look's settings, apps,
        // devices and effects' values
        assert!(report.contains("== Warnings\nnone"), "{report}");
        assert!(
            report.contains("== Window and graphics\nOpenGL, scale 1"),
            "{report}"
        );
        // (0.15.0-beta.29: smoothness, readouts and level units went from the window, so from this line)
        // (0.16.0-beta.1: called "reduce motion", as the System tab says, and the window's own settings are with it)
        assert!(
            report.contains("reduce motion false, text size normal"),
            "{report}"
        );
        assert!(report.contains("plugins taken off: none"), "{report}");
        assert!(report.contains("apps: spotify, vlc"), "{report}");
        assert!(
            report.contains("devices: alsa_input.usb-Elgato"),
            "{report}"
        );
        assert!(
            report.contains("highpass (cutoff_frequency_hz 80)"),
            "{report}"
        );
    }

    #[test]
    fn the_computer_drawing_settings_and_devices_are_in_words() {
        let cpu = "processor\t: 0\nmodel name\t: AMD Ryzen 7 9800X3D 8-Core Processor\n\nprocessor\t: 1\nmodel name\t: AMD Ryzen 7 9800X3D 8-Core Processor\n";
        assert_eq!(
            computer_text(cpu, "MemTotal:       65536000 kB\nMemFree: 1 kB\n"),
            "computer: AMD Ryzen 7 9800X3D 8-Core Processor, 2 threads, 62.5 GB of memory"
        );
        assert_eq!(
            computer_text("", ""),
            "computer: an unknown processor, 0 threads, 0.0 GB of memory"
        );
        assert_eq!(drawing_settings(|_| None), "nothing");
        assert_eq!(
            drawing_settings(|k| (k == "DRI_PRIME").then(|| "1".to_string())),
            "DRI_PRIME=1"
        );
        let dump = r#"[
            {"type": "PipeWire:Interface:Node", "info": {"state": "running", "props": {"media.class": "Audio/Sink",
              "node.name": "alsa_output.usb-Elgato", "node.description": "Wave XLR"},
              "params": {"Format": [{"format": "S24LE", "rate": 48000, "channels": 2}]}}},
            {"type": "PipeWire:Interface:Node", "info": {"state": "suspended", "props": {"media.class": "Audio/Source",
              "node.name": "alsa_input.usb-Elgato", "node.description": "Wave XLR mic"}}},
            {"type": "PipeWire:Interface:Node", "info": {"state": "running", "props": {"media.class": "Audio/Sink",
              "node.name": "sluice_desktop", "node.description": "Sluice: Desktop"}}},
            {"type": "PipeWire:Interface:Node", "info": {"props": {"media.class": "Stream/Output/Audio", "node.name": "chrome"}}}
        ]"#;
        assert_eq!(
            sound_devices(dump),
            "input: alsa_input.usb-Elgato (Wave XLR mic): format not known while it is idle, suspended\n\
             output: alsa_output.usb-Elgato (Wave XLR): S24LE 48000 Hz, 2 channels, running"
        );
        assert_eq!(sound_devices("[]"), "none found");
        // an idle device that says only its channels: no "? ? Hz"
        let idle = r#"[{"type": "PipeWire:Interface:Node", "info": {"state": "suspended", "props": {"media.class": "Audio/Sink",
              "node.name": "alsa_output.hdmi", "node.description": "HDMI", "audio.channels": 2}}}]"#;
        assert_eq!(
            sound_devices(idle),
            "output: alsa_output.hdmi (HDMI): 2 channels, suspended"
        );
    }

    #[test]
    fn the_last_session_says_whether_it_ended_cleanly() {
        let clean = "--- sluice session started 1\na\nsluice: shut down cleanly; x\n--- sluice session started 2\nb\n";
        assert_eq!(last_session(clean), "ended cleanly");
        let crashed = "--- sluice session started 1\n2026 sluice: moved Chrome\n--- sluice session started 2\nb\n";
        assert_eq!(
            last_session(crashed),
            "did NOT end cleanly (it crashed, froze, or was stopped); its last line: 2026 sluice: moved Chrome"
        );
        assert_eq!(
            last_session("--- sluice session started 1\n"),
            "no earlier session in the log"
        );
        // an update in between: the session before it shut down cleanly first
        let updated = "--- sluice session started 1\nsluice: shut down cleanly\n--- sluice putting in an update 2\n--- sluice session started 2\n";
        assert_eq!(last_session(updated), "ended cleanly");
    }

    #[test]
    fn its_own_use_is_read_from_proc() {
        // (a made-up program, named with a space and a bracket as /proc allows)
        let status =
            "Name:\tsluice-window\nVmHWM:\t  131072 kB\nVmRSS:\t  110592 kB\nRssAnon:\t   50176 kB\nThreads:\t12\n";
        let mut stat = vec!["4242", "(sluice) window)", "S"];
        let rest: Vec<String> = (4..=52)
            .map(|i| match i {
                14 => "300".to_string(),  // utime: 3 s
                15 => "100".to_string(),  // stime: 1 s
                22 => "1000".to_string(), // started 10 s after boot
                _ => "0".to_string(),
            })
            .collect();
        stat.extend(rest.iter().map(String::as_str));
        let text = usage_text(status, &stat.join(" "), "210.00 400.00", 100.0, None);
        // busy 4 s over the 200 s it has run: 2%
        assert_eq!(
            text,
            "memory 108 MB (49 MB its own, the most 128 MB), processor 2.0% on average since it started, 12 threads\nrunning for 3 min"
        );
    }

    #[test]
    fn after_an_update_the_session_starts_at_the_restart() {
        // the process started 10 s after boot, but the window restarted (an update) at 150 s with 3 s of processor used
        let status =
            "VmHWM:\t  131072 kB\nVmRSS:\t  110592 kB\nRssAnon:\t   50176 kB\nThreads:\t12\n";
        let mut stat = vec!["4242", "(sluice-window)", "S"];
        let rest: Vec<String> = (4..=52)
            .map(|i| match i {
                14 => "400".to_string(),
                15 => "100".to_string(),
                22 => "1000".to_string(),
                _ => "0".to_string(),
            })
            .collect();
        stat.extend(rest.iter().map(String::as_str));
        assert_eq!(
            session_mark("4242 150.00 300\n", "4242"),
            Some((150.0, 300.0))
        );
        assert_eq!(session_mark("99 150.00 300\n", "4242"), None);
        let text = usage_text(
            status,
            &stat.join(" "),
            "210.00 400.00",
            100.0,
            Some((150.0, 300.0)),
        );
        // busy 2 s over the 60 s since the restart: 3.3%, running for 1 min
        assert!(text.contains("processor 3.3% on average"), "{text}");
        assert!(text.ends_with("running for 1 min"), "{text}");
    }

    #[test]
    fn an_effect_shows_its_values_and_whether_it_is_off() {
        let e = serde_json::json!({"type": "noise_gate", "bypass": true, "params": {"threshold_db": -45.0, "depth_db": 24.0}});
        assert_eq!(
            effect_text(&e),
            "noise_gate (depth_db 24, threshold_db -45) off"
        );
        let plain = serde_json::json!({"type": "eq", "bypass": false, "params": {}});
        assert_eq!(effect_text(&plain), "eq");
    }
}
