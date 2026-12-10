// SPDX-License-Identifier: GPL-3.0-or-later
//! Sluice's command line (0.15.0-beta.17): everything `sluice` does besides the window. It links no Qt, so it works where
//! the window cannot start (a missing Qt package): it says what is missing, removes Sluice, cleans up after a crash.
//! bin/sluice sends each command to this program or to the window (bin/sluice-window).
//!
//! The control socket, the engine's names, the updater, the bug report and the log are the window's own code (the same
//! files, compiled in here too), so both programs always agree.

// The window's modules are compiled in whole; this program uses only part of them (the rest is the window's).
#![allow(dead_code)]

#[macro_use]
#[path = "../../sluice_app/src/log.rs"]
mod log;
#[path = "../../sluice_app/src/catalog.rs"]
mod catalog;
#[path = "../../sluice_app/src/chain.rs"]
mod chain;
#[path = "../../sluice_app/src/control.rs"]
mod control;
#[path = "../../sluice_app/src/edit.rs"]
mod edit;
#[path = "../../sluice_app/src/engine.rs"]
mod engine;
#[path = "../../sluice_app/src/measure.rs"]
mod measure;
#[path = "../../sluice_app/src/report.rs"]
mod report;
#[path = "../../sluice_app/src/update.rs"]
mod update;

mod desktop;
mod diagnose;
mod uninstall;

use std::io::{BufRead, Write};
use std::path::PathBuf;

const HELP: &str = "usage: sluice [option]

Virtual audio mixer for PipeWire. With no option, Sluice's window opens (or comes to the front).

the window:
  --demo                 the demo mixer: touches no audio and saves nothing
  --reset                start with fresh settings (the old ones are kept as config.json.bak)
  --minimized            start with the window minimized (to the tray if you chose that)
  --debug                log every detail (links, commands) to the log file and the terminal
  --on-air               open or close the On Air panel of the running Sluice
  --mute-mic             mute or unmute your microphone in the running Sluice

checks and help:
  --diagnose             check that everything Sluice needs is installed and running
  --self-test [--quick]  the same as --diagnose; with --quick, only whether this copy is whole (no audio, no network)
  --report [FILE]        write a bug report (default: ~/sluice-report-VERSION-DATE-TIME.txt); it is cleaned of names
  --cleanup              remove Sluice's devices left behind by a crash, and give back the default devices
  --version              the version

updates (a Sluice unpacked from its zip; a package is updated by your package manager):
  --update               download and check the newest version; it goes in when Sluice starts next
  --rollback             go back to the version before the last update

the desktop:
  --install-desktop      add Sluice to the applications menu (your own folders only)
  --uninstall-desktop    remove Sluice from the applications menu
  --autostart MODE       start Sluice when you log in: window, minimized, or off

removing Sluice:
  --uninstall            remove Sluice completely (shows what it will remove and asks first)
     --keep-settings     keep your settings, presets, controller bindings and logs
     --clear-caches      also clear the pip and cargo download caches (other programs share them)
     --remove-git-folder also remove the Sluice folder when it is a git clone (unpushed changes are lost)
     --yes               do not ask
     --dry-run           show what would be removed and change nothing

remote control (Stream Deck buttons, scripts): sluice ctl --help";

/// Sluice's data folder (the pictures and icons): $SLUICE_DATA, then beside the program, then the source tree.
pub fn data_dir() -> PathBuf {
    if let Ok(dir) = std::env::var("SLUICE_DATA") {
        return PathBuf::from(dir);
    }
    let mut candidates = vec![];
    if let Ok(exe) = std::env::current_exe() {
        let exe = exe.canonicalize().unwrap_or(exe);
        if let Some(dir) = exe.parent() {
            candidates.push(dir.join("../share/sluice/data"));
            candidates.push(dir.join("../sluice/data"));
            candidates.push(dir.join("../../../../sluice/data"));
        }
    }
    candidates.push(PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../sluice/data"));
    candidates
        .into_iter()
        .find(|d| d.join("look").is_dir())
        .map(|d| d.canonicalize().unwrap_or(d))
        .unwrap_or_default()
}

/// The settings file (the window's).
pub fn config_path() -> PathBuf {
    desktop::config_home().join("sluice").join("config.json")
}

fn settings() -> serde_json::Value {
    std::fs::read_to_string(config_path())
        .ok()
        .and_then(|t| serde_json::from_str(&t).ok())
        .unwrap_or_else(|| serde_json::json!({}))
}

fn ask(question: &str) -> String {
    print!("{question}");
    let _ = std::io::stdout().flush();
    let mut line = String::new();
    let _ = std::io::stdin().lock().read_line(&mut line);
    line
}

/// Whether a Sluice window is running (it answers on its control socket).
fn sluice_runs() -> bool {
    control::send(
        &serde_json::json!({"cmd": "status"}),
        std::time::Duration::from_millis(800),
    )
    .is_ok()
}

fn leftover_device_names() -> Vec<String> {
    match sluice_dsp::pw_control::ControlCore::new("Sluice check") {
        Ok(control) => {
            let names = engine::leftover_devices(&control)
                .into_iter()
                .map(|(_, n)| n)
                .collect();
            control.close();
            names
        }
        Err(_) => vec![],
    }
}

/// The window cannot start: say what to install (in the terminal and as a desktop notification).
fn why_no_window() -> i32 {
    let why = diagnose::window_can_start()
        .err()
        .unwrap_or_else(|| "it did not start".into());
    let command = diagnose::install_command(&["qtquick"]);
    let text = format!(
        "Sluice's window cannot start: {why}.\nInstall Qt 6's Qt Quick, then start Sluice again:\n    {command}"
    );
    eprintln!("sluice: {text}");
    crate::note!("sluice: the window cannot start: {why}");
    let _ = std::process::Command::new("notify-send")
        .args(["-i", "sluice", "Sluice cannot start", &text])
        .stdout(std::process::Stdio::null())
        .stderr(std::process::Stdio::null())
        .status();
    1
}

fn report(path: Option<&str>) -> i32 {
    let live = engine::Live::default();
    let text = report::build(
        &settings(),
        &live,
        "(not loaded: written from the command line)",
        None,
    );
    let saved = match path {
        Some(p) if !p.is_empty() => std::fs::write(p, &text)
            .map(|_| PathBuf::from(p))
            .map_err(|e| e.to_string()),
        _ => report::save(&text),
    };
    match saved {
        Ok(p) => {
            println!("Wrote the bug report: {}\nIt is cleaned of your name, your computer's name and anything like a password. Read it before you share it.", p.display());
            0
        }
        Err(e) => {
            eprintln!("sluice: could not write the bug report: {e}");
            1
        }
    }
}

fn update_now() -> i32 {
    let channel = settings()["update_channel"]
        .as_str()
        .unwrap_or("stable")
        .to_string();
    println!("Checking for a newer version ({channel})...");
    let root = update::install_root();
    match update::check(env!("SLUICE_VERSION"), &channel) {
        Err(e) => {
            eprintln!("sluice: could not check for updates: {e}");
            1
        }
        Ok(None) => {
            println!("Sluice {} is up to date.", env!("SLUICE_VERSION"));
            0
        }
        Ok(Some(release)) => match root {
            Err(why) => {
                println!("Sluice {} is out. {why}", release.version);
                1
            }
            Ok(root) => {
                println!("Downloading and checking Sluice {}...", release.version);
                match update::stage(&release, &root) {
                    Err(e) => {
                        eprintln!("sluice: {e}");
                        1
                    }
                    Ok(v) if sluice_runs() => {
                        println!("Sluice {v} is downloaded and checked. It goes in when Sluice starts again.");
                        0
                    }
                    Ok(v) => match update::apply_staged(&root) {
                        Ok(_) => {
                            println!("Sluice {v} is installed.");
                            0
                        }
                        Err(e) => {
                            eprintln!("sluice: {e}");
                            1
                        }
                    },
                }
            }
        },
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    std::process::exit(run(&args));
}

fn run(args: &[String]) -> i32 {
    if args.first().map(String::as_str) == Some("ctl") {
        return control::run_cli(&args[1..]);
    }
    let has = |flag: &str| args.iter().any(|a| a == flag);
    let value_of = |flag: &str| {
        args.iter()
            .position(|a| a == flag)
            .and_then(|i| args.get(i + 1))
            .filter(|v| !v.starts_with("--"))
            .cloned()
    };
    for a in args {
        let known = [
            "-h",
            "--help",
            "--version",
            "--diagnose",
            "--self-test",
            "--quick",
            "--report",
            "--cleanup",
            "--update",
            "--rollback",
            "--install-desktop",
            "--uninstall-desktop",
            "--autostart",
            "--refresh-desktop",
            "--uninstall",
            "--keep-settings",
            "--clear-caches",
            "--remove-git-folder",
            "--yes",
            "--dry-run",
            "--why-no-window",
            "--debug",
            "--verify-signature",
            "--print-desktop-entry",
            "--measure",
        ];
        let is_value = args
            .iter()
            .position(|x| x == a)
            .and_then(|i| i.checked_sub(1))
            .is_some_and(|i| {
                args[i] == "--report"
                    || args[i] == "--autostart"
                    || args[i] == "--print-desktop-entry"
            })
            || ((args.iter().any(|x| x == "--verify-signature")
                || args.iter().any(|x| x == "--measure"))
                && !a.starts_with("--"));
        if !known.contains(&a.as_str()) && !is_value {
            eprintln!("sluice: unknown option {a} (try: sluice --help)");
            return 2;
        }
    }
    if args.is_empty() || has("-h") || has("--help") {
        println!("{HELP}");
        return 0;
    }
    if has("--version") {
        println!("sluice {}", env!("SLUICE_VERSION"));
        return 0;
    }
    if has("--verify-signature") {
        // (the release tools: a checksum file and its minisign signature, against Sluice's two keys)
        let files: Vec<&String> = args.iter().filter(|a| !a.starts_with("--")).collect();
        let [data, signature] = files.as_slice() else {
            eprintln!("usage: sluice-cli --verify-signature FILE FILE.minisig");
            return 2;
        };
        let read = |p: &str| std::fs::read(p).map_err(|e| format!("{p}: {e}"));
        return match read(data).and_then(|d| {
            let s = read(signature)?;
            sluice_dsp::service::updates::verify(
                &d,
                &String::from_utf8_lossy(&s),
                &sluice_dsp::service::updates::sluice_keys(),
            )
            .map_err(|e| e.to_string())
        }) {
            Ok(who) => {
                println!("Good signature ({who} key)");
                0
            }
            Err(e) => {
                eprintln!("sluice: the signature is not valid: {e}");
                1
            }
        };
    }
    if has("--measure") {
        // (for support and the tests: a measurement from a PipeWire source, as the window makes it, printed as JSON)
        let words: Vec<&String> = args.iter().filter(|a| !a.starts_with("--")).collect();
        let (Some(kind), source) = (words.first(), words.get(1)) else {
            eprintln!("usage: sluice-cli --measure room|echo|voice [SOURCE]");
            return 2;
        };
        let cancel = std::sync::atomic::AtomicBool::new(false);
        let seconds = measure::seconds_for(kind);
        return match measure::record(source.map(|s| s.as_str()), seconds, &cancel) {
            Err(e) => {
                eprintln!("sluice: {e}");
                1
            }
            Ok((l, r, rate)) => {
                let mut found = match kind.as_str() {
                    "echo" => measure::analyse_echo(&l, &r, rate),
                    "voice" => measure::analyse_voice(&l, &r, rate),
                    _ => measure::analyse_room(&l, &r, rate, &|_| {}),
                };
                found["profile"] = serde_json::Value::Null;
                println!("{found}");
                0
            }
        };
    }
    if has("--print-desktop-entry") {
        // (the Arch package: the menu entry for a system-wide install, run straight from the command given)
        let command = value_of("--print-desktop-entry").unwrap_or_else(|| "/usr/bin/sluice".into());
        print!("{}", desktop::launcher_text(std::path::Path::new(&command)));
        return 0;
    }
    if has("--why-no-window") {
        return why_no_window();
    }
    if has("--self-test") && has("--quick") {
        let failed = diagnose::quick(&data_dir(), &config_path());
        if failed.is_empty() {
            println!(
                "Self-test passed: Sluice {} is whole.",
                env!("SLUICE_VERSION")
            );
            return 0;
        }
        for f in &failed {
            println!("FAIL {f}");
        }
        return 1;
    }
    if has("--diagnose") || has("--self-test") {
        let (text, ok) = diagnose::format(&diagnose::run_checks());
        println!("{text}");
        if !ok {
            println!(
                "\nSomething above needs attention: each FAIL line says what to install or start."
            );
        }
        return i32::from(!ok);
    }
    if has("--report") {
        return report(value_of("--report").as_deref());
    }
    if has("--update") {
        return update_now();
    }
    if has("--rollback") {
        return match update::install_root().and_then(|root| update::rollback(&root)) {
            Ok(v) => {
                println!("Went back to Sluice {v}.");
                0
            }
            Err(e) => {
                eprintln!("sluice: {e}");
                1
            }
        };
    }
    if has("--cleanup") {
        if sluice_runs() {
            eprintln!("sluice: Sluice is running, so its devices are in use. Quit it first, then run sluice --cleanup.");
            return 1;
        }
        return match engine::clean_up() {
            Ok(text) => {
                println!("{text}");
                0
            }
            Err(e) => {
                eprintln!(
                    "sluice: could not reach PipeWire ({e}), so there is nothing to clean up."
                );
                1
            }
        };
    }
    if has("--install-desktop") {
        return match desktop::install(&data_dir()) {
            Ok(path) => {
                println!(
                    "Sluice is in the applications menu ({}).",
                    uninstall::short(&path)
                );
                0
            }
            Err(e) => {
                eprintln!("sluice: could not add Sluice to the applications menu: {e}");
                1
            }
        };
    }
    if has("--uninstall-desktop") {
        println!(
            "{}",
            if desktop::uninstall() {
                "Sluice is no longer in the applications menu."
            } else {
                "Sluice was not in the applications menu."
            }
        );
        return 0;
    }
    if has("--refresh-desktop") {
        for what in desktop::refresh(&data_dir()) {
            crate::note!("sluice: brought {what} up to date");
        }
        // (and, once, the Python environment a copy from before beta.17 still has)
        if let Some(root) = uninstall::install_root() {
            for what in desktop::retire_python(&root, &desktop::bin_home()) {
                crate::note!("sluice: {what}");
            }
        }
        return 0;
    }
    if has("--autostart") {
        let mode = value_of("--autostart").unwrap_or_default();
        return match desktop::set_autostart(&mode) {
            Ok(()) => {
                println!(
                    "{}",
                    match mode.as_str() {
                        "off" => "Sluice no longer starts when you log in.",
                        "minimized" => "Sluice starts minimized when you log in.",
                        _ => "Sluice starts with its window when you log in.",
                    }
                );
                0
            }
            Err(e) => {
                eprintln!("sluice: {e}");
                2
            }
        };
    }
    if has("--uninstall") {
        let opts = uninstall::Options {
            keep_settings: has("--keep-settings"),
            assume_yes: has("--yes"),
            dry_run: has("--dry-run"),
            clear_caches: has("--clear-caches"),
            remove_git: has("--remove-git-folder"),
        };
        let cleanup = || {
            if sluice_runs() {
                return Err("Sluice is still running".to_string());
            }
            engine::clean_up()
        };
        return uninstall::run(
            &opts,
            &mut |q| ask(q),
            &mut |s| println!("{s}"),
            &cleanup,
            &leftover_device_names,
        );
    }
    eprintln!("sluice: nothing to do (try: sluice --help)");
    2
}

#[cfg(test)]
mod tests {
    use super::*;

    fn strings(a: &[&str]) -> Vec<String> {
        a.iter().map(|s| s.to_string()).collect()
    }

    #[test]
    fn unknown_options_are_refused_and_values_are_not_options() {
        assert_eq!(run(&strings(&["--frobnicate"])), 2);
        assert_eq!(run(&strings(&["--version"])), 0);
        assert_eq!(run(&strings(&["--autostart", "sometimes"])), 2);
    }
}
