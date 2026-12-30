// SPDX-License-Identifier: GPL-3.0-or-later
//! Sluice's window in Qt Quick, hosted by Rust (0.15.0-beta.16; the only window since 0.15.0-beta.17). Everything else
//! `sluice` does is the command-line program beside it (bin/sluice-cli), which needs no Qt.
//!
//!     sluice-window                 the window, on your settings
//!     sluice-window --demo          the demo mixer (nothing saved)
//!     SLUICE_SNAPSHOT=out.png sluice-window --demo                 draw the window once into a picture and quit

#[macro_use]
mod log;
mod appsetup;
mod catalog;
mod chain;
mod control;
mod edit;
mod engine;
mod health;
mod measure;
mod mixer;
mod obs;
mod paths;
mod presets;
mod report;
mod update;

use cxx_qt_lib::{QQmlApplicationEngine, QUrl};

extern "C" {
    fn sluice_app_new(icon_path: *const std::os::raw::c_char) -> *mut std::ffi::c_void;
    fn sluice_app_exec(app: *mut std::ffi::c_void) -> i32;
    fn sluice_app_leave(code: i32) -> !;
    fn sluice_test_drag(app: *mut std::ffi::c_void, name: *const std::os::raw::c_char);
    fn sluice_test_robot(app: *mut std::ffi::c_void);
    fn sluice_app_quit_on_last_window(app: *mut std::ffi::c_void, quit: bool);
    fn sluice_windows_light();
}

/// A program beside this one (bin/<name>).
fn beside(name: &str) -> std::path::PathBuf {
    std::env::current_exe()
        .ok()
        .and_then(|e| e.canonicalize().ok())
        .and_then(|e| e.parent().map(|d| d.join(name)))
        .unwrap_or_else(|| std::path::PathBuf::from(name))
}

/// The command that installs what is named (bin/sluice-distro, the installer's list).
fn install_command(need: &str) -> String {
    std::process::Command::new("sh")
        .arg(beside("sluice-distro"))
        .args(["command", need])
        .stderr(std::process::Stdio::null())
        .output()
        .ok()
        .filter(|o| o.status.success())
        .map(|o| String::from_utf8_lossy(&o.stdout).trim().to_string())
        .filter(|s| !s.is_empty())
        .unwrap_or_else(|| "sudo pacman -S --needed qt6-declarative qt6-base".into())
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if let Some(png) = args
        .iter()
        .position(|a| a == "--screenshot")
        .and_then(|i| args.get(i + 1))
    {
        // (a developer option: one picture of the window, then quit; the same as SLUICE_SNAPSHOT)
        std::env::set_var("SLUICE_SNAPSHOT", png);
    }
    if args.iter().any(|a| a == "--can-start") {
        // the program and Qt's libraries load (the sluice command asks before choosing this window)
        println!("ok");
        return;
    }
    if let Some(flag) = args.iter().find(|a| *a == "--on-air" || *a == "--mute-mic") {
        // the applications menu's actions: to the running Sluice, or start one
        let cmd = if flag == "--on-air" {
            "on-air"
        } else {
            "mic-mute"
        };
        if control::send(
            &serde_json::json!({"cmd": cmd}),
            std::time::Duration::from_secs(2),
        )
        .is_ok()
        {
            return;
        }
    } else if args.get(1).map(String::as_str) != Some("ctl")
        && !args
            .iter()
            .any(|a| a == "--demo" || a == "--rollback" || a == "--version")
        && std::env::var_os("SLUICE_SNAPSHOT").is_none()
        && control::send(
            &serde_json::json!({"cmd": "show"}),
            std::time::Duration::from_secs(2),
        )
        .is_ok()
    {
        // Sluice already runs: its window comes to the front (one Sluice at a time)
        if args.iter().any(|a| a == "--reset") {
            // (0.16.0-beta.12: said; it showed the window and reset nothing)
            eprintln!("sluice: Sluice is running, so nothing was reset. Quit it first (Ctrl+Q in its window), then run sluice --reset.");
            std::process::exit(1);
        }
        return;
    }
    let real = !args
        .iter()
        .any(|a| a == "--demo" || a == "--rollback" || a == "--version")
        && args.get(1).map(String::as_str) != Some("ctl")
        && std::env::var_os("SLUICE_SNAPSHOT").is_none();
    // (held until the program ends; starting again after an update lets go of it by itself)
    let _only_one = if real {
        let ask = if args.iter().any(|a| a == "--on-air") {
            "on-air"
        } else if args.iter().any(|a| a == "--mute-mic") {
            "mic-mute"
        } else {
            "show"
        };
        match control::only_one(&serde_json::json!({"cmd": ask})) {
            Some(lock) => lock,
            None => return,
        }
    } else {
        None
    };
    if args.get(1).map(String::as_str) == Some("ctl") {
        std::process::exit(control::run_cli(&args[2..]));
    }
    if args.iter().any(|a| a == "--rollback") {
        // go back to the version before the last update (as `sluice --rollback` did)
        match update::install_root().and_then(|root| update::rollback(&root)) {
            Ok(v) => println!("Went back to Sluice {v}."),
            Err(e) => {
                eprintln!("sluice: {e}");
                std::process::exit(1);
            }
        }
        return;
    }
    if !args.iter().any(|a| a == "--demo") {
        // an update downloaded last time is put in now, before anything of the old version runs
        if let Ok(root) = update::install_root() {
            log::UPDATING.store(true, std::sync::atomic::Ordering::Relaxed);
            let staged = update::apply_staged(&root);
            if !matches!(staged, Ok(Some(_))) {
                log::UPDATING.store(false, std::sync::atomic::Ordering::Relaxed);
            }
            match staged {
                Ok(Some(v)) => {
                    crate::note!("sluice: installed the update to {v}; starting it");
                    // (0.16.0-beta.2) a copy put in before install.sh wrote down how (0.15.0-beta.27): the bug report said
                    // "not written down" after a dozen updates. Only install.sh and get.sh put a copy here.
                    let by = root.join(".installed-by");
                    if !by.exists() {
                        let _ = std::fs::write(
                            &by,
                            format!(
                                "install.sh or the one-line installer (before 0.15.0-beta.27), then Sluice's own updates (noted {})\n",
                                &crate::log::stamp()[..10]
                            ),
                        );
                    }
                    let exe = root.join("bin").join("sluice-window");
                    use std::os::unix::process::CommandExt;
                    let err = std::process::Command::new(exe).args(&args[1..]).exec();
                    crate::note!("sluice: could not start the new version: {err}");
                }
                Ok(None) => {}
                Err(e) => crate::note!("sluice: {e}"),
            }
        }
    }
    if args.iter().any(|a| a == "--version") {
        println!(
            "sluice-window {} (Sluice {})",
            env!("CARGO_PKG_VERSION"),
            env!("SLUICE_VERSION")
        );
        return;
    }
    if std::env::var_os("QT_QUICK_CONTROLS_STYLE").is_none() {
        // Fusion takes Sluice's colours (the window's palette) everywhere, the same on every desktop
        std::env::set_var("QT_QUICK_CONTROLS_STYLE", "Fusion");
    }
    mixer::configure_from_args(&args);
    mixer::install_quit_signals();
    // the window's icon: every size in sluice/data/png (the rendered logo at large sizes, bolder flat ones at small sizes)
    let icon = mixer::data_path("png");
    let icon = std::ffi::CString::new(icon.to_string_lossy().as_bytes()).unwrap_or_default();
    let app = unsafe { sluice_app_new(icon.as_ptr()) };
    let mut engine = QQmlApplicationEngine::new();
    if let Some(engine) = engine.as_mut() {
        engine.load(&QUrl::from("qrc:/qt/qml/Sluice/qml/Main.qml"));
    }
    // (0.15.0-beta.23: the window lets go of its drawings while it is hidden; see app.cpp)
    unsafe { sluice_windows_light() };
    if !mixer::WINDOW_UP.load(std::sync::atomic::Ordering::Relaxed) {
        // the window's QML did not load (the messages above say why; usually a Qt Quick module is missing): say what to
        // install, here and as a desktop notification, rather than run with no window
        let command = install_command("qtquick");
        let text = format!(
            "Sluice's window could not be made (a Qt 6 Quick module is missing?). Install Qt Quick, then start Sluice again:\n    {command}"
        );
        eprintln!("sluice: {text}");
        crate::note!(
            "sluice-window: the window could not be made (is a Qt 6 Quick package missing?)"
        );
        if std::env::var_os("SLUICE_SNAPSHOT").is_none() {
            let _ = std::process::Command::new("notify-send")
                .args(["-i", "sluice", "Sluice cannot start", &text])
                .stdout(std::process::Stdio::null())
                .stderr(std::process::Stdio::null())
                .status();
        }
        std::process::exit(1);
    }
    if !args.iter().any(|a| a == "--demo") && std::env::var_os("SLUICE_SNAPSHOT").is_none() {
        // where this session begins, for the report's numbers (also after an update restarts the window: 0.15.0-beta.29)
        crate::report::mark_session_start();
        // a menu entry or login entry written by an older Sluice is brought up to date (in the background)
        let cli = beside("sluice-cli");
        if cli.is_file() {
            let _ = std::process::Command::new(cli)
                .arg("--refresh-desktop")
                .stdout(std::process::Stdio::null())
                .stderr(std::process::Stdio::null())
                .spawn();
        }
    }
    // without a tray, closing the window quits (with one, the window decides: Settings › Closing the window)
    unsafe { sluice_app_quit_on_last_window(app, std::env::var_os("SLUICE_SNAPSHOT").is_some()) };
    if let Ok(name) = std::env::var("SLUICE_TEST_DRAG") {
        let name = std::ffi::CString::new(name).unwrap_or_default();
        unsafe { sluice_test_drag(app, name.as_ptr()) };
    }
    // (0.16.0-beta.2, tools/test-robot.sh) the robot that presses every button
    if std::env::var_os("SLUICE_TEST_ROBOT").is_some() {
        unsafe { sluice_test_robot(app) };
    }
    let code = unsafe { sluice_app_exec(app) };
    mixer::LEFT_LOOP.store(true, std::sync::atomic::Ordering::Relaxed);
    mixer::stop_engine(); // gives back the default devices, the buffer and WirePlumber's memory
    if mixer::RESTART.load(std::sync::atomic::Ordering::Relaxed) {
        // to put an update in (or after going back): this program again, from the Sluice folder if there is one
        let exe = update::install_root()
            .map(|r| r.join("bin").join("sluice-window"))
            .ok()
            .filter(|p| p.is_file())
            .or_else(|| std::env::current_exe().ok());
        if let Some(exe) = exe {
            use std::os::unix::process::CommandExt;
            // (0.16.0-beta.12: not --reset again, which cleared the settings a second time when an update restarted Sluice)
            let again = args[1..].iter().filter(|a| *a != "--reset");
            let err = std::process::Command::new(exe).args(again).exec();
            crate::note!("sluice: could not start again: {err}");
        }
    }
    unsafe { sluice_app_leave(code) }
}
