// SPDX-License-Identifier: GPL-3.0-or-later
//! Sluice's log: ~/.local/state/sluice/sluice.log, rotated at 512 KB with three old copies
//! kept, each line with the time. Everything is written to the terminal too. `note!` writes a line.

use std::io::Write;
use std::path::PathBuf;
use std::sync::Mutex;

const MAX_BYTES: u64 = 512 * 1024;
const BACKUPS: u32 = 3;
static FILE: Mutex<Option<std::fs::File>> = Mutex::new(None);

pub use crate::paths::state_dir;

pub fn log_path() -> PathBuf {
    state_dir().join("sluice.log")
}

fn rotate() {
    let path = log_path();
    if std::fs::metadata(&path)
        .map(|m| m.len() < MAX_BYTES)
        .unwrap_or(true)
    {
        return;
    }
    for n in (1..BACKUPS).rev() {
        let _ = std::fs::rename(
            path.with_extension(format!("log.{n}")),
            path.with_extension(format!("log.{}", n + 1)),
        );
    }
    let _ = std::fs::rename(&path, path.with_extension("log.1"));
}

/// The time as the log writes it (UTC, to the second).
pub fn stamp() -> String {
    let secs = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0);
    let (days, rest) = (secs / 86400, secs % 86400);
    // civil date from days since 1970 (Howard Hinnant's algorithm)
    let z = days as i64 + 719468;
    let era = z.div_euclid(146097);
    let doe = z - era * 146097;
    let yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    let y = yoe + era * 400 + if m <= 2 { 1 } else { 0 };
    format!(
        "{y:04}-{m:02}-{d:02} {:02}:{:02}:{:02}",
        rest / 3600,
        rest / 60 % 60,
        rest % 60
    )
}

pub fn write(line: &str) {
    eprintln!("{line}");
    let Ok(mut file) = FILE.lock() else { return };
    if file.is_none() {
        let _ = std::fs::create_dir_all(state_dir());
        rotate();
        *file = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(log_path())
            .ok();
        // only the window starts a session in the log; the command line (bin/sluice-cli, which shares this file) marks
        // its lines instead (0.15.0-beta.19: both wrote "session started", so one start showed two sessions)
        if let (Some(f), true) = (file.as_mut(), env!("CARGO_PKG_NAME") == "sluice_app") {
            // (the old version putting an update in place before the new one starts is not a session, 0.15.0-beta.21)
            let what = if UPDATING.load(std::sync::atomic::Ordering::Relaxed) {
                "putting in an update"
            } else {
                "session started"
            };
            let _ = writeln!(
                f,
                "--- sluice {what} {} (Rust window {})",
                stamp(),
                env!("SLUICE_VERSION")
            );
        }
    }
    // (0.16.0-beta.12: rotated while Sluice runs too, not only as it starts: one left on for weeks had one log without end)
    if file
        .as_ref()
        .and_then(|f| f.metadata().ok())
        .is_some_and(|m| m.len() >= MAX_BYTES)
    {
        *file = None;
        rotate();
        *file = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(log_path())
            .ok();
    }
    if let Some(f) = file.as_mut() {
        let from = if env!("CARGO_PKG_NAME") == "sluice_app" {
            ""
        } else {
            " (command line)"
        };
        let _ = writeln!(f, "{}{from} {line}", stamp());
    }
}

#[macro_export]
macro_rules! note {
    ($($arg:tt)*) => { $crate::log::write(&format!($($arg)*)) };
}

/// Set while the old version puts a downloaded update in place, so the log does not call that a session.
pub static UPDATING: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

#[cfg(test)]
mod tests {
    #[test]
    fn the_time_is_written_as_a_date() {
        let s = super::stamp();
        assert_eq!(s.len(), 19);
        assert!(s.starts_with("20"));
        assert_eq!(&s[4..5], "-");
    }
}
