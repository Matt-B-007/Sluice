// SPDX-License-Identifier: GPL-3.0-or-later
//! `sluice --uninstall`: removes Sluice in steps you see first (uninstall.py in the Python window).
//!
//! * keep my settings (--keep-settings): the program and everything it left around go; your settings folder (channels,
//!   effects, presets) and your logs stay, in case you install Sluice again;
//! * otherwise everything that has to do with Sluice goes, then it checks and tells you that nothing is left.
//!
//! All of it is in your home folder or your runtime folder; nothing needs root. It removes a folder only when it really is
//! a Sluice folder, never your home folder. A git clone goes only when you say so (--remove-git-folder, or yes when
//! asked), because it may hold changes you have not pushed. System packages such as PipeWire, files Sluice did not create
//! and the shared download caches (unless --clear-caches) stay.

use std::path::{Path, PathBuf};

use crate::desktop;

pub const STAYS: [&str; 2] = [
    "System packages such as PipeWire and Qt stay.",
    "Files Sluice did not create stay: zips you downloaded, a separate Sluice-repo clone, your recordings.",
];
const DESKTOP_KINDS: [&str; 4] = [
    "applications-menu entry",
    "start-at-login entry",
    "launcher script",
    "icon",
];

#[derive(Debug, Clone, PartialEq)]
pub struct Item {
    pub path: PathBuf,
    pub what: String,
}

#[derive(Debug, Default)]
pub struct Plan {
    pub items: Vec<Item>,
    pub kept: Vec<(PathBuf, String)>,
    pub install_root: Option<PathBuf>,
    pub keep_settings: bool,
    pub git_folder: bool,
    pub git_removed: bool,
}

impl Plan {
    pub fn nothing(&self) -> bool {
        self.items.is_empty()
    }
    /// "Remove everything" asks about a git clone before going on.
    pub fn asks_about_git(&self) -> bool {
        self.git_folder && !self.git_removed && !self.keep_settings
    }
}

use crate::paths::env_dir;

pub fn settings_dir() -> PathBuf {
    desktop::config_home().join("sluice")
}

pub use crate::paths::state_dir;

fn legacy_dirs() -> Vec<PathBuf> {
    vec![
        desktop::config_home().join("pwmix"),
        env_dir("XDG_STATE_HOME", ".local/state").join("pwmix"),
    ]
}

pub fn cache_dirs() -> Vec<(PathBuf, &'static str)> {
    vec![
        (
            env_dir("XDG_CACHE_HOME", ".cache").join("pip"),
            "pip download cache",
        ),
        (
            env_dir("CARGO_HOME", ".cargo").join("registry"),
            "cargo download cache",
        ),
    ]
}

/// The single-copy lock and the control sockets.
pub fn runtime_files() -> Vec<PathBuf> {
    let uid = unsafe { libc::getuid() };
    let mut bases: Vec<String> = vec![];
    for base in [
        std::env::var("XDG_RUNTIME_DIR").unwrap_or_default(),
        format!("/tmp/sluice-{uid}"),
        "/tmp".into(),
    ] {
        if !base.is_empty() && !bases.contains(&base) {
            bases.push(base);
        }
    }
    let mut paths = vec![];
    for base in bases {
        for name in [
            "sluice.lock",
            "sluice-control.sock",
            "sluice-control-demo.sock",
        ] {
            paths.push(Path::new(&base).join(name));
        }
    }
    if let Ok(over) = std::env::var("SLUICE_SOCKET") {
        if !over.is_empty() {
            paths.push(PathBuf::from(over));
        }
    }
    paths
}

/// The Sluice folder this program runs from: <folder>/bin/sluice-cli, or the source tree's build folder.
pub fn install_root() -> Option<PathBuf> {
    let exe = std::env::current_exe().ok()?;
    let exe = exe.canonicalize().unwrap_or(exe);
    if exe.components().any(|c| c.as_os_str() == "target") {
        return None; // a build in a source folder (cargo's target/): that folder is never removed from here
    }
    exe.ancestors()
        .skip(1)
        .take(5)
        .find(|d| d.join("sluice/__init__.py").is_file() && d.join("install.sh").is_file())
        .map(Path::to_path_buf)
}

/// Where install.sh puts the program (0.12.0 and later).
pub fn installed_folder() -> PathBuf {
    desktop::data_home().join("sluice/program")
}

/// The Sluice folder to remove (0.15.0-beta.29): the installed copy when there is one, wherever this program runs from
/// (run from a download, it used to remove the download and leave the installed copy), else the folder it runs from.
pub fn uninstall_root() -> Option<PathBuf> {
    let installed = installed_folder();
    if installed.join("install.sh").is_file() && installed.join("sluice/__init__.py").is_file() {
        return Some(installed);
    }
    install_root()
}

/// Why the Sluice folder will not be removed, or "" when it is safe to.
pub fn folder_problem(root: Option<&Path>, allow_git: bool) -> String {
    let Some(root) = root else {
        return "this Sluice was installed by your package manager (remove it there; on Arch: sudo pacman -R sluice), or is a build in a source folder".into();
    };
    let root = root.canonicalize().unwrap_or_else(|_| root.to_path_buf());
    let home = desktop::home()
        .canonicalize()
        .unwrap_or_else(|_| desktop::home());
    if root == home || Some(root.as_path()) == home.parent() || root.parent().is_none() {
        return "that folder is too important to remove".into();
    }
    if root.join(".git").exists() && !allow_git {
        return "it is a git clone: it may hold changes you have not pushed, so it stays unless you say it may go".into();
    }
    // (0.15.0-beta.29) a download run from where it was unpacked is not the installed copy: it is yours, and stays
    let installed = installed_folder();
    let installed = installed.canonicalize().unwrap_or(installed);
    if !root.join(".git").exists() && root != installed {
        return format!(
            "it is a download, not the installed copy ({}): delete it yourself if you no longer want it",
            short(&installed)
        );
    }
    if !["install.sh", "sluice/__init__.py"]
        .iter()
        .all(|n| root.join(n).exists())
    {
        return "it does not look like a Sluice folder".into();
    }
    let parent = root.parent().unwrap_or(Path::new("/"));
    let c = std::ffi::CString::new(parent.to_string_lossy().as_bytes()).unwrap_or_default();
    if unsafe { libc::access(c.as_ptr(), libc::W_OK) } != 0 {
        return "its parent folder is not writable".into();
    }
    String::new()
}

fn exists(path: &Path) -> bool {
    path.exists() || path.is_symlink()
}

pub fn plan(
    keep_settings: bool,
    root: Option<PathBuf>,
    clear_caches: bool,
    remove_git: bool,
) -> Plan {
    let mut result = Plan {
        install_root: root,
        keep_settings,
        ..Plan::default()
    };
    let mut desktop_files = vec![
        (desktop::launcher_path(), "applications-menu entry"),
        (desktop::autostart_path(), "start-at-login entry"),
        (desktop::script_path(), "launcher script"),
        (desktop::icon_path(), "icon"),
    ];
    desktop_files.extend(desktop::png_icon_paths().into_iter().map(|p| (p, "icon")));
    for (path, what) in desktop_files {
        if exists(&path) {
            result.items.push(Item {
                path,
                what: what.into(),
            });
        }
    }
    if desktop::is_our_command(&desktop::command_path()) {
        result.items.push(Item {
            path: desktop::command_path(),
            what: "the sluice command".into(),
        });
    }
    for (path, what, kept) in [
        (
            settings_dir(),
            "settings and presets",
            "your settings and presets (you chose to keep them)",
        ),
        (
            state_dir(),
            "logs, notes and the crash log",
            "your logs, notes and the crash log (you chose to keep them)",
        ),
    ] {
        if exists(&path) {
            if keep_settings {
                result.kept.push((path, kept.into()));
            } else {
                result.items.push(Item {
                    path,
                    what: what.into(),
                });
            }
        }
    }
    for path in legacy_dirs() {
        if exists(&path) {
            result.items.push(Item {
                path,
                what: "settings or logs from the old name (pwmix)".into(),
            });
        }
    }
    for path in runtime_files() {
        if exists(&path) {
            result.items.push(Item {
                path,
                what: "lock or control-socket file".into(),
            });
        }
    }
    let root = result.install_root.clone();
    result.git_folder = root.as_ref().is_some_and(|r| r.join(".git").exists());
    result.git_removed = result.git_folder && remove_git && !keep_settings;
    let problem = folder_problem(root.as_deref(), result.git_removed);
    match (&root, problem.is_empty()) {
        (Some(r), true) => {
            let mut what =
                "the Sluice folder, with the program, its build folders and update copies"
                    .to_string();
            if result.git_removed {
                what.push_str(" (a git clone: any unpushed changes in it are lost)");
            }
            result.items.push(Item {
                path: r.clone(),
                what,
            });
        }
        _ => {
            let place = root
                .as_ref()
                .map(|r| format!(" ({})", short(r)))
                .unwrap_or_default();
            result.kept.push((
                root.clone().unwrap_or_else(|| PathBuf::from(".")),
                format!("the program files{place} stay: {problem}"),
            ));
        }
    }
    if clear_caches {
        for (path, what) in cache_dirs() {
            if exists(&path) {
                result.items.push(Item {
                    path,
                    what: format!("{what} (shared with other programs)"),
                });
            }
        }
    }
    result
}

/// A path with your home folder written as ~.
pub fn short(path: &Path) -> String {
    let home = desktop::home();
    match path.strip_prefix(&home) {
        Ok(rest) if !home.as_os_str().is_empty() => format!("~/{}", rest.display()),
        _ => path.display().to_string(),
    }
}

pub fn describe(result: &Plan) -> String {
    let mut lines = vec!["Sluice will remove:".to_string()];
    if result.items.is_empty() {
        lines.push("  (nothing: it is not installed here)".into());
    }
    for item in &result.items {
        lines.push(format!("  - {}  ({})", short(&item.path), item.what));
    }
    for (path, why) in &result.kept {
        lines.push(format!("Left alone: {}: {why}", short(path)));
    }
    lines.join("\n")
}

/// Removes a file or folder (never following a link out of it). None, or why it failed.
fn remove(path: &Path) -> Option<String> {
    let meta = match std::fs::symlink_metadata(path) {
        Ok(m) => m,
        Err(_) => return None,
    };
    let result = if meta.is_dir() {
        std::fs::remove_dir_all(path)
    } else {
        std::fs::remove_file(path)
    };
    match result {
        Ok(()) => None,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => None,
        Err(e) => Some(e.to_string()),
    }
}

/// Other Sluice programs still running: (process, its command line). Reads /proc.
pub fn running_processes() -> Vec<(u32, String)> {
    let me = std::process::id();
    let parent = unsafe { libc::getppid() } as u32;
    let mut found = vec![];
    let Ok(entries) = std::fs::read_dir("/proc") else {
        return found;
    };
    for entry in entries.flatten() {
        let Ok(pid) = entry.file_name().to_string_lossy().parse::<u32>() else {
            continue;
        };
        if pid == me || pid == parent {
            continue;
        }
        let Ok(raw) = std::fs::read(entry.path().join("cmdline")) else {
            continue;
        };
        let parts: Vec<String> = raw
            .split(|b| *b == 0)
            .filter(|p| !p.is_empty())
            .map(|p| String::from_utf8_lossy(p).to_string())
            .collect();
        if parts.is_empty() || parts.iter().any(|p| p == "--uninstall") {
            continue;
        }
        let name = |p: &str| {
            Path::new(p)
                .file_name()
                .map(|n| n.to_string_lossy().to_string())
        };
        let runs = parts.windows(2).any(|w| w[0] == "-m" && w[1] == "sluice")
            || ["sluice", "sluice-window", "sluice-cli"]
                .iter()
                .any(|n| name(&parts[0]).as_deref() == Some(n));
        if runs {
            let line = parts.join(" ");
            found.push((pid, line.chars().take(80).collect()));
        }
    }
    found
}

/// What of Sluice is still there after removing (what you chose to keep is not counted).
pub fn leftovers(result: &Plan, devices: &[String]) -> Vec<String> {
    let mut left: Vec<String> = result
        .items
        .iter()
        .filter(|i| exists(&i.path))
        .map(|i| format!("{} ({}) is still there", short(&i.path), i.what))
        .collect();
    left.extend(
        devices
            .iter()
            .map(|d| format!("the virtual audio device {d} still exists")),
    );
    left.extend(
        running_processes()
            .into_iter()
            .map(|(pid, cmd)| format!("a Sluice program is still running (process {pid}: {cmd})")),
    );
    left
}

/// Does it. 0 when everything planned is gone, 1 when something could not be removed (or, with `check`, is left over).
pub fn execute(
    result: &Plan,
    say: &mut dyn FnMut(&str),
    devices_after: &dyn Fn() -> Vec<String>,
    check: bool,
) -> i32 {
    let mut failures: Vec<(PathBuf, String)> = vec![];
    let desktop_paths: Vec<&PathBuf> = result
        .items
        .iter()
        .filter(|i| DESKTOP_KINDS.contains(&i.what.as_str()))
        .map(|i| &i.path)
        .collect();
    if !desktop_paths.is_empty() {
        desktop::uninstall();
    }
    for item in &result.items {
        if desktop_paths.contains(&&item.path) || Some(&item.path) == result.install_root.as_ref() {
            continue;
        }
        if let Some(problem) = remove(&item.path) {
            failures.push((item.path.clone(), problem));
        }
    }
    // the program's own folder last (this program runs from it; Linux lets it finish)
    if let Some(root) = &result.install_root {
        if result.items.iter().any(|i| &i.path == root) {
            if let Some(problem) = remove(root) {
                failures.push((root.clone(), problem));
            }
        }
    }
    let home = desktop::sluice_home();
    if std::fs::read_dir(&home)
        .map(|mut d| d.next().is_none())
        .unwrap_or(false)
    {
        let _ = std::fs::remove_dir(&home);
    }
    for (path, problem) in &failures {
        say(&format!("Could not remove {}: {problem}", short(path)));
    }
    if check {
        let left = leftovers(result, &devices_after());
        if !left.is_empty() {
            let lines: Vec<String> = left.iter().map(|l| format!("  - {l}")).collect();
            say(&format!("Left over:\n{}", lines.join("\n")));
            return 1;
        }
        if failures.is_empty() {
            say(if result.kept.is_empty() {
                "Checked: nothing of Sluice is left on this computer."
            } else {
                "Checked: nothing of Sluice is left except what you chose to keep."
            });
        }
    }
    i32::from(!failures.is_empty())
}

pub struct Options {
    pub keep_settings: bool,
    pub assume_yes: bool,
    pub dry_run: bool,
    pub clear_caches: bool,
    pub remove_git: bool,
}

pub fn run(
    opts: &Options,
    ask: &mut dyn FnMut(&str) -> String,
    say: &mut dyn FnMut(&str),
    cleanup_devices: &dyn Fn() -> Result<String, String>,
    devices_after: &dyn Fn() -> Vec<String>,
) -> i32 {
    let root = uninstall_root();
    let mut result = plan(
        opts.keep_settings,
        root.clone(),
        opts.clear_caches,
        opts.remove_git,
    );
    if result.asks_about_git() && !opts.assume_yes && !opts.dry_run {
        say("The Sluice folder is a git clone. Deleting it also deletes any changes in it that you have not committed or pushed.");
        let answer =
            ask("Delete the git folder too? Type yes to delete it, anything else keeps it: ");
        if matches!(answer.trim().to_lowercase().as_str(), "y" | "yes") {
            result = plan(opts.keep_settings, root, opts.clear_caches, true);
        }
    }
    say(&describe(&result));
    if result.nothing() {
        return 0;
    }
    if opts.dry_run {
        say("(dry run) nothing was removed.");
        return 0;
    }
    if !opts.assume_yes {
        let answer = ask("Remove all of that? Type yes to continue: ");
        if !matches!(answer.trim().to_lowercase().as_str(), "y" | "yes") {
            say("Nothing was removed.");
            return 1;
        }
    }
    if let Err(e) = cleanup_devices() {
        say(&format!(
            "Could not check for leftover devices ({e}); continuing."
        ));
    }
    let code = execute(&result, say, devices_after, true);
    if code == 0 {
        say(&STAYS.join("\n"));
    }
    code
}
