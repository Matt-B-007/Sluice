// SPDX-License-Identifier: GPL-3.0-or-later
//! The programs and games on this computer (0.15.0-beta.21, which beta.16's window had lost):
//! from the desktop-entry files every Linux app menu uses (`*.desktop`) and Steam's game manifests in all your Steam
//! libraries. A channel remembers a program by its key: its binary for an ordinary app, `steam:<game id>` for a Steam game.
//! A Steam game is recognised by the game id Steam starts it with (`SteamGameId` in its environment), so it works through
//! Proton and before it has ever played. Nothing here needs PipeWire or Qt, so it is all tested directly.

use std::collections::BTreeSet;
use std::path::{Path, PathBuf};

pub const STEAM_PREFIX: &str = "steam:";
const SKIP_STEAM: [&str; 4] = [
    "proton",
    "steam linux runtime",
    "steamworks common",
    "steam runtime",
];

#[derive(Clone, Debug, PartialEq)]
pub struct Entry {
    /// what people read
    pub name: String,
    /// what a channel remembers (lower case)
    pub key: String,
    /// "app" or "game"
    pub kind: String,
    /// where it was installed from: "steam", "epic", "lutris", "bottles", or "" for a program of the system's own
    pub from: &'static str,
    /// every lower-case name that means this program, the key included
    pub aliases: BTreeSet<String>,
}

/// The folders desktop entries are in: yours, Flatpak's, and the system's (XDG_DATA_DIRS).
pub fn desktop_dirs() -> Vec<PathBuf> {
    let home = crate::paths::home();
    let data_home = std::env::var_os("XDG_DATA_HOME")
        .map(PathBuf::from)
        .unwrap_or_else(|| home.join(".local/share"));
    let mut dirs = vec![
        data_home.join("applications"),
        data_home.join("flatpak/exports/share/applications"),
    ];
    let system =
        std::env::var("XDG_DATA_DIRS").unwrap_or_else(|_| "/usr/local/share:/usr/share".into());
    dirs.extend(
        system
            .split(':')
            .filter(|b| !b.is_empty())
            .map(|b| PathBuf::from(b).join("applications")),
    );
    dirs.push(PathBuf::from("/var/lib/flatpak/exports/share/applications"));
    let mut seen = BTreeSet::new();
    dirs.retain(|d| seen.insert(d.clone()));
    dirs
}

/// Where Steam keeps itself: native, the older link, and Flatpak's.
pub fn steam_roots() -> Vec<PathBuf> {
    let home = crate::paths::home();
    vec![
        home.join(".local/share/Steam"),
        home.join(".steam/steam"),
        home.join(".var/app/com.valvesoftware.Steam/.local/share/Steam"),
    ]
}

/// This computer's programs and games.
pub fn here() -> Vec<Entry> {
    let home = crate::paths::home();
    scan(&desktop_dirs(), &steam_roots(), &home)
}

/// Everything installed, sorted by name, one entry per key (a Steam game found twice is listed once).
pub fn scan(desktop: &[PathBuf], steam: &[PathBuf], home: &Path) -> Vec<Entry> {
    let mut out: Vec<Entry> = vec![];
    let mut keys = BTreeSet::new();
    for dir in desktop {
        let mut files: Vec<PathBuf> = std::fs::read_dir(dir)
            .into_iter()
            .flatten()
            .flatten()
            .map(|e| e.path())
            .filter(|p| p.extension().is_some_and(|x| x == "desktop"))
            .collect();
        files.sort();
        for f in files {
            if let Some(e) = desktop_entry(&f) {
                if keys.insert(e.key.clone()) {
                    out.push(e);
                }
            }
        }
    }
    let launchers = lutris_games(home)
        .into_iter()
        .chain(epic_games(home))
        .chain(bottles_programs(home));
    for e in steam_games(steam).into_iter().chain(launchers) {
        if keys.insert(e.key.clone()) {
            out.push(e);
        }
    }
    out.sort_by_key(|e| e.name.to_lowercase());
    out
}

fn entry_values(text: &str) -> std::collections::HashMap<String, String> {
    let mut values = std::collections::HashMap::new();
    let mut inside = false;
    for line in text.lines() {
        let line = line.trim();
        if line.starts_with('[') {
            inside = line == "[Desktop Entry]";
            continue;
        }
        if inside && !line.starts_with('#') {
            if let Some((k, v)) = line.split_once('=') {
                values
                    .entry(k.trim().to_string())
                    .or_insert_with(|| v.trim().to_string());
            }
        }
    }
    values
}

/// A command's words, a quoted one whole (0.16.0-beta.14: it was cut at its spaces, so an app in a folder with a space in its
/// name, "/opt/My App/app", was taken for a program called "my").
fn words_of(command: &str) -> Vec<String> {
    let mut out = vec![];
    let (mut word, mut any, mut quote) = (String::new(), false, None);
    let mut chars = command.chars().peekable();
    while let Some(c) = chars.next() {
        match quote {
            Some(q) if c == q => quote = None,
            Some('"') if c == '\\' && chars.peek().is_some_and(|n| "\"\\$`".contains(*n)) => {
                word.extend(chars.next());
            }
            Some(_) => word.push(c),
            None if c == '"' || c == '\'' => (quote, any) = (Some(c), true),
            None if c.is_whitespace() => {
                if any || !word.is_empty() {
                    out.push(std::mem::take(&mut word));
                }
                any = false;
            }
            None => word.push(c),
        }
    }
    if any || !word.is_empty() {
        out.push(word);
    }
    out
}

/// (binary, extra names) from an Exec line: `env VAR=x prog`, `flatpak run org.app.Id`, `/usr/bin/prog %U`.
pub fn binary_from_exec(command: &str) -> (String, BTreeSet<String>) {
    let mut extra = BTreeSet::new();
    let cleaned: String = {
        let mut out = String::new();
        let mut chars = command.chars().peekable();
        while let Some(c) = chars.next() {
            if c == '%'
                && chars
                    .peek()
                    .is_some_and(|n| n.is_ascii_alphabetic() || *n == '%')
            {
                chars.next();
            } else {
                out.push(c);
            }
        }
        out
    };
    let mut tokens = words_of(&cleaned);
    while tokens.first().is_some_and(|t| {
        t == "env" || (t.contains('=') && !t.starts_with('-') && !t.starts_with('/'))
    }) {
        tokens.remove(0);
    }
    let Some(first) = tokens.first() else {
        return (String::new(), extra);
    };
    let first = Path::new(first)
        .file_name()
        .map(|f| f.to_string_lossy().to_lowercase())
        .unwrap_or_default();
    if first == "flatpak" {
        if let Some(i) = tokens.iter().position(|t| t == "run") {
            let rest = &tokens[i + 1..];
            let command_option = rest
                .iter()
                .find_map(|t| t.strip_prefix("--command="))
                .unwrap_or("");
            let app_id = rest
                .iter()
                .find(|t| !t.starts_with('-'))
                .cloned()
                .unwrap_or_default();
            if !app_id.is_empty() {
                extra.insert(app_id.to_lowercase());
            }
            let binary = Path::new(command_option)
                .file_name()
                .map(|f| f.to_string_lossy().to_lowercase())
                .filter(|b| !b.is_empty())
                .unwrap_or_else(|| app_id.rsplit('.').next().unwrap_or("").to_lowercase());
            return (binary, extra);
        }
    }
    (first, extra)
}

/// One desktop entry, or None for one that is hidden, not a program, or only a shell or Steam launcher.
pub fn desktop_entry(path: &Path) -> Option<Entry> {
    let values = entry_values(&std::fs::read_to_string(path).ok()?);
    let get = |k: &str| values.get(k).map(String::as_str).unwrap_or("");
    if !get("Type").is_empty() && get("Type") != "Application" {
        return None;
    }
    if get("NoDisplay").eq_ignore_ascii_case("true") || get("Hidden").eq_ignore_ascii_case("true") {
        return None;
    }
    let (name, command) = (get("Name"), get("Exec"));
    if name.is_empty() || command.is_empty() {
        return None;
    }
    let game = get("Categories").split(';').any(|c| c == "Game");
    // a Steam game's own menu entry: steam://rungameid/<id>
    for marker in ["steam://rungameid/", "steam://run/"] {
        if let Some(i) = command.find(marker) {
            let id: String = command[i + marker.len()..]
                .chars()
                .take_while(char::is_ascii_digit)
                .collect();
            if !id.is_empty() {
                let key = format!("{STEAM_PREFIX}{id}");
                return Some(Entry {
                    name: name.into(),
                    aliases: [key.clone(), name.to_lowercase()].into_iter().collect(),
                    key,
                    kind: "game".into(),
                    from: "steam",
                });
            }
        }
    }
    let (binary, extra) = binary_from_exec(command);
    if binary.is_empty() || ["steam", "sh", "bash", "env"].contains(&binary.as_str()) {
        return None;
    }
    let mut aliases: BTreeSet<String> = extra;
    aliases.insert(binary.clone());
    aliases.insert(name.to_lowercase());
    if let Some(stem) = path.file_stem() {
        aliases.insert(stem.to_string_lossy().to_lowercase());
    }
    if !get("StartupWMClass").is_empty() {
        aliases.insert(get("StartupWMClass").to_lowercase());
    }
    Some(Entry {
        name: name.into(),
        key: binary,
        kind: if game { "game" } else { "app" }.into(),
        from: "",
        aliases,
    })
}

/// Steam's libraries: each root, and every "path" its libraryfolders.vdf lists, that has a steamapps folder.
pub fn steam_libraries(roots: &[PathBuf]) -> Vec<PathBuf> {
    let mut out: Vec<PathBuf> = vec![];
    for root in roots {
        let mut candidates = vec![root.clone()];
        if let Ok(text) = std::fs::read_to_string(root.join("steamapps/libraryfolders.vdf")) {
            candidates.extend(quoted_values(&text, "path").into_iter().map(PathBuf::from));
        }
        for c in candidates {
            if let Ok(real) = c.canonicalize() {
                if real.join("steamapps").is_dir() && !out.contains(&real) {
                    out.push(real);
                }
            }
        }
    }
    out
}

/// The values of `"key" "value"` lines in Steam's text files.
fn quoted_values(text: &str, key: &str) -> Vec<String> {
    let want = format!("\"{key}\"");
    text.lines()
        .filter_map(|l| {
            let l = l.trim();
            let rest = l.strip_prefix(&want)?.trim();
            Some(rest.trim_matches('"').to_string())
        })
        .collect()
}

pub fn steam_games(roots: &[PathBuf]) -> Vec<Entry> {
    let mut out = vec![];
    for library in steam_libraries(roots) {
        let mut manifests: Vec<PathBuf> = std::fs::read_dir(library.join("steamapps"))
            .into_iter()
            .flatten()
            .flatten()
            .map(|e| e.path())
            .filter(|p| {
                let n = p
                    .file_name()
                    .map(|f| f.to_string_lossy().to_string())
                    .unwrap_or_default();
                n.starts_with("appmanifest_") && n.ends_with(".acf")
            })
            .collect();
        manifests.sort();
        for m in manifests {
            let Ok(text) = std::fs::read_to_string(&m) else {
                continue;
            };
            let (Some(id), Some(title)) = (
                quoted_values(&text, "appid").into_iter().next(),
                quoted_values(&text, "name").into_iter().next(),
            ) else {
                continue;
            };
            let title = title.trim().to_string();
            if title.is_empty()
                || !id.chars().all(|c| c.is_ascii_digit())
                || SKIP_STEAM
                    .iter()
                    .any(|s| title.to_lowercase().starts_with(s))
            {
                continue; // (tools, not games)
            }
            let key = format!("{STEAM_PREFIX}{id}");
            out.push(Entry {
                name: title.clone(),
                aliases: [key.clone(), title.to_lowercase(), format!("steam_app_{id}")]
                    .into_iter()
                    .collect(),
                key,
                kind: "game".into(),
                from: "steam",
            });
        }
    }
    out
}

// ---------------------------------------------------------------- games from Lutris, Epic (Heroic) and Bottles
// (0.16.0-beta.10) The Python Sluice listed these; they were left out when the window was written anew in Rust
// (0.15.0-beta.17), while the guide still said they were listed.

/// A Windows program from a launcher. It plays under its program file's name ("hades.exe", or "hades" without the ending),
/// so those are its other names.
fn launcher_entry(
    from: &'static str,
    key: &str,
    name: &str,
    exe: &str,
    kind: &str,
) -> Option<Entry> {
    let name = name.trim();
    let file = exe
        .trim()
        .trim_matches(|c| c == '"' || c == '\'')
        .rsplit(['/', '\\'])
        .next()
        .unwrap_or("")
        .to_lowercase();
    if name.is_empty() || file.is_empty() {
        return None; // (without a program file it could never be told apart when it plays)
    }
    let key = key.to_lowercase();
    let mut aliases: BTreeSet<String> = [key.clone(), name.to_lowercase()].into_iter().collect();
    if let Some(stem) = file.strip_suffix(".exe").filter(|s| !s.is_empty()) {
        aliases.insert(stem.to_string());
    }
    aliases.insert(file);
    Some(Entry {
        name: name.into(),
        key,
        kind: kind.into(),
        from,
        aliases,
    })
}

/// `name: value` on a line of a launcher's YAML file, the value without its quotes.
fn yaml_line(line: &str) -> Option<(&str, &str)> {
    let (k, v) = line.trim().split_once(':')?;
    let v = v.trim().trim_matches(|c| c == '"' || c == '\'');
    Some((k.trim().trim_start_matches("- "), v))
}

/// "deep-rock-galactic-1712345678" is Deep Rock Galactic: Lutris names a game's file by its short name and when it was made.
fn lutris_title(stem: &str) -> (String, String) {
    let slug = match stem.rsplit_once('-') {
        Some((s, n)) if n.len() >= 9 && n.chars().all(|c| c.is_ascii_digit()) => s,
        _ => stem,
    };
    let title: Vec<String> = slug
        .split('-')
        .filter(|w| !w.is_empty())
        .map(|w| {
            let mut c = w.chars();
            c.next()
                .map(|f| f.to_uppercase().collect::<String>() + c.as_str())
                .unwrap_or_default()
        })
        .collect();
    (slug.to_string(), title.join(" "))
}

/// Lutris's games: a file for each, which names its program. (Its list proper is a database; the files say enough, and it
/// deletes a game's file with the game.)
pub fn lutris_games(home: &Path) -> Vec<Entry> {
    let mut out = vec![];
    for dir in [
        ".local/share/lutris/games",
        ".config/lutris/games",
        ".var/app/net.lutris.Lutris/data/lutris/games",
        ".var/app/net.lutris.Lutris/config/lutris/games",
    ] {
        for file in files_in(&home.join(dir), "yml") {
            let Ok(text) = std::fs::read_to_string(&file) else {
                continue;
            };
            let stem = file
                .file_stem()
                .map(|s| s.to_string_lossy().to_string())
                .unwrap_or_default();
            let (slug, mut title) = lutris_title(&stem);
            let mut exe = String::new();
            for line in text.lines() {
                match yaml_line(line) {
                    Some(("exe", v)) if exe.is_empty() => exe = v.to_string(),
                    // (some files carry the game's own name)
                    Some(("name", v)) if !line.starts_with(' ') && !v.is_empty() => {
                        title = v.to_string()
                    }
                    _ => {}
                }
            }
            out.extend(launcher_entry(
                "lutris",
                &format!("lutris:{slug}"),
                &title,
                &exe,
                "game",
            ));
        }
    }
    out
}

/// The files with this ending in a folder, in order.
fn files_in(dir: &Path, ending: &str) -> Vec<PathBuf> {
    let mut files: Vec<PathBuf> = std::fs::read_dir(dir)
        .into_iter()
        .flatten()
        .flatten()
        .map(|e| e.path())
        .filter(|p| p.extension().is_some_and(|x| x == ending))
        .collect();
    files.sort();
    files
}

/// Epic's installed games, from the list Heroic and Legendary keep (installed.json).
pub fn epic_games(home: &Path) -> Vec<Entry> {
    let mut out = vec![];
    for file in [
        ".config/heroic/legendaryConfig/legendary/installed.json",
        ".var/app/com.heroicgameslauncher.hgl/config/heroic/legendaryConfig/legendary/installed.json",
        ".config/legendary/installed.json",
    ] {
        let list = std::fs::read_to_string(home.join(file))
            .ok()
            .and_then(|t| serde_json::from_str::<serde_json::Value>(&t).ok());
        for (id, game) in list
            .as_ref()
            .and_then(serde_json::Value::as_object)
            .into_iter()
            .flatten()
        {
            out.extend(launcher_entry(
                "epic",
                &format!("epic:{id}"),
                game["title"].as_str().unwrap_or(""),
                game["executable"].as_str().unwrap_or(""),
                "game",
            ));
        }
    }
    out
}

/// The programs in Bottles' bottles: each bottle's bottle.yml lists them under External_Programs, with a name and a file.
pub fn bottles_programs(home: &Path) -> Vec<Entry> {
    let mut out = vec![];
    for root in [
        ".local/share/bottles/bottles",
        ".var/app/com.usebottles.bottles/data/bottles/bottles",
    ] {
        let mut bottles: Vec<PathBuf> = std::fs::read_dir(home.join(root))
            .into_iter()
            .flatten()
            .flatten()
            .map(|e| e.path())
            .collect();
        bottles.sort();
        for bottle in bottles {
            let Ok(text) = std::fs::read_to_string(bottle.join("bottle.yml")) else {
                continue;
            };
            let label = bottle
                .file_name()
                .map(|n| n.to_string_lossy().to_string())
                .unwrap_or_default();
            let mut inside = false;
            // a program is a line of its own two spaces in ("  abc-123:"), its name and file under it further in
            let (mut name, mut exe) = (String::new(), String::new());
            let mut done = |name: &mut String, exe: &mut String| {
                let key = format!("bottles:{label}:{name}");
                out.extend(launcher_entry("bottles", &key, name, exe, "game"));
                name.clear();
                exe.clear();
            };
            for line in text.lines() {
                let depth = line.len() - line.trim_start().len();
                if depth == 0 && !line.trim().is_empty() {
                    inside = line.starts_with("External_Programs");
                    done(&mut name, &mut exe);
                    continue;
                }
                let Some((k, v)) = yaml_line(line).filter(|_| inside) else {
                    continue;
                };
                match k {
                    _ if v.is_empty() && depth <= 2 => done(&mut name, &mut exe),
                    "name" => name = v.to_string(),
                    "executable" => exe = v.to_string(),
                    "path" if exe.is_empty() => exe = v.to_string(),
                    _ => {}
                }
            }
            done(&mut name, &mut exe);
        }
    }
    out
}

/// The Steam game id a running program was started with (SteamGameId, SteamAppId, or Proton's STEAM_COMPAT_APP_ID, in its
/// environment), as a key.
pub fn steam_id_of_process(pid: u32) -> Option<String> {
    let data = std::fs::read(format!("/proc/{pid}/environ")).ok()?;
    steam_id_of_environment(&data)
}

fn steam_id_of_environment(data: &[u8]) -> Option<String> {
    let mut game = None;
    let mut app = None;
    let mut compat = None;
    let mut folder = None;
    for item in data.split(|b| *b == 0) {
        let item = String::from_utf8_lossy(item);
        // (0.16.0-beta.7) the folder Proton keeps the game's Windows in is named after its id
        for var in ["STEAM_COMPAT_DATA_PATH=", "WINEPREFIX="] {
            if let Some((_, rest)) = item
                .strip_prefix(var)
                .and_then(|v| v.split_once("/compatdata/"))
            {
                let id = rest.split('/').next().unwrap_or("");
                if !id.is_empty() && id != "0" && id.chars().all(|c| c.is_ascii_digit()) {
                    folder = Some(id.to_string());
                }
            }
        }
        for (var, slot) in [
            ("SteamGameId=", &mut game),
            ("SteamAppId=", &mut app),
            ("STEAM_COMPAT_APP_ID=", &mut compat),
        ] {
            if let Some(v) = item.strip_prefix(var) {
                if !v.is_empty() && v != "0" && v.chars().all(|c| c.is_ascii_digit()) {
                    *slot = Some(v.to_string());
                }
            }
        }
    }
    game.or(app)
        .or(compat)
        .or(folder)
        .map(|id| format!("{STEAM_PREFIX}{id}"))
}

/// (0.16.0-beta.5) The Steam game id of a program or of one that started it, and which: a Proton game's sound can come
/// first from one of Wine's own programs (svchost.exe), which does not always carry the game's id, so it played on Desktop
/// for up to five seconds until the stream took the game's name. Up to eight programs up, never Steam itself (which
/// carries no game's id) or the first program.
pub fn steam_id_of_process_tree(pid: u32) -> Option<(String, &'static str)> {
    if let Some(id) = steam_id_of_process(pid) {
        return Some((id, "its own program"));
    }
    let mut p = pid;
    for _ in 0..8 {
        p = parent_of(p)?;
        if p <= 1 {
            return None;
        }
        if let Some(id) = steam_id_of_process(p) {
            return Some((id, "the program that started it"));
        }
    }
    None
}

/// (0.16.0-beta.7) For a Windows program that is not known as a Steam game: the end of the Wine folder it runs in and the
/// program that started it, for the log and the bug report.
pub fn wine_origin(pid: u32) -> Option<String> {
    let data = std::fs::read(format!("/proc/{pid}/environ")).unwrap_or_default();
    let parent = parent_of(pid)
        .and_then(|p| std::fs::read_to_string(format!("/proc/{p}/comm")).ok())
        .unwrap_or_default();
    wine_words(&data, parent.trim())
}

fn wine_words(environment: &[u8], parent: &str) -> Option<String> {
    let prefix = environment.split(|b| *b == 0).find_map(|item| {
        String::from_utf8_lossy(item)
            .strip_prefix("WINEPREFIX=")
            .map(str::to_string)
    });
    let folder = match prefix {
        // (its last name only: the whole path would say who you are)
        Some(p) => p
            .trim_end_matches('/')
            .trim_end_matches("/pfx")
            .rsplit('/')
            .next()
            .filter(|n| !n.is_empty())
            .map(|n| format!("Wine folder {n}")),
        None => Some("Wine's usual folder".to_string()),
    }?;
    Some(if parent.is_empty() {
        folder
    } else {
        format!("{folder}, started by {parent}")
    })
}

/// The program that started this one (/proc/PID/stat's fourth field, after the name in brackets, which can hold spaces).
fn parent_of(pid: u32) -> Option<u32> {
    let stat = std::fs::read_to_string(format!("/proc/{pid}/stat")).ok()?;
    parent_in_stat(&stat)
}

fn parent_in_stat(stat: &str) -> Option<u32> {
    let rest = &stat[stat.rfind(')')? + 1..];
    rest.split_whitespace().nth(1)?.parse().ok()
}

/// Every name that means the same program as `key` (at least the key itself).
pub fn expand(catalog: &[Entry], key: &str) -> BTreeSet<String> {
    let mut names: BTreeSet<String> = catalog
        .iter()
        .find(|e| e.key == key)
        .map(|e| e.aliases.clone())
        .unwrap_or_default();
    names.insert(key.to_string());
    names
}

#[cfg(test)]
mod tests {
    /// (0.16.0-beta.5) Proton's own variable counts too, and the parent is read past a name with spaces and brackets
    #[test]
    fn a_steam_game_is_known_by_protons_variable_and_through_the_program_that_started_it() {
        assert_eq!(
            super::steam_id_of_environment(b"HOME=/x\0STEAM_COMPAT_APP_ID=2806050\0"),
            Some("steam:2806050".to_string())
        );
        assert_eq!(
            super::steam_id_of_environment(b"SteamGameId=730\0STEAM_COMPAT_APP_ID=2806050\0"),
            Some("steam:730".to_string())
        );
        assert_eq!(super::steam_id_of_environment(b"SteamAppId=0\0"), None);
        // (0.16.0-beta.7) the game's own Windows folder says its id when nothing else does
        assert_eq!(
            super::steam_id_of_environment(
                b"WINEPREFIX=/home/x/Steam/steamapps/compatdata/5527800/pfx/\0"
            ),
            Some("steam:5527800".to_string())
        );
        assert_eq!(
            super::steam_id_of_environment(b"WINEPREFIX=/home/x/compatdata/0/pfx\0"),
            None
        );
        assert_eq!(
            super::wine_words(b"WINEPREFIX=/home/x/Games/moon/pfx\0", "lutris"),
            Some("Wine folder moon, started by lutris".to_string())
        );
        assert_eq!(
            super::wine_words(b"HOME=/home/x\0", ""),
            Some("Wine's usual folder".to_string())
        );
        assert_eq!(
            super::parent_in_stat("4242 (svchost.exe) S 4100 4242 4100 0"),
            Some(4100)
        );
        assert_eq!(super::parent_in_stat("17 (a (b) c) R 9 17 17 0"), Some(9));
        // this test's own process: its parent is real, and nothing above it is a Steam game
        let me = std::process::id();
        assert!(super::parent_of(me).is_some());
    }

    use super::*;

    fn temp(name: &str) -> PathBuf {
        let dir =
            std::env::temp_dir().join(format!("sluice-catalog-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        dir
    }

    #[test]
    fn exec_lines_give_the_binary() {
        assert_eq!(binary_from_exec("/usr/bin/spotify %U").0, "spotify");
        assert_eq!(binary_from_exec("env GDK_BACKEND=x11 obs").0, "obs");
        let (b, extra) = binary_from_exec(
            "/usr/bin/flatpak run --branch=stable --arch=x86_64 com.discordapp.Discord",
        );
        assert_eq!(b, "discord");
        assert!(extra.contains("com.discordapp.discord"));
        assert_eq!(
            binary_from_exec("flatpak run --command=vlc org.videolan.VLC --started-from-file %U").0,
            "vlc"
        );
    }

    #[test]
    fn desktop_entries_and_steam_games_are_found() {
        let apps = temp("apps");
        std::fs::write(apps.join("spotify.desktop"), "[Desktop Entry]\nType=Application\nName=Spotify\nExec=spotify %U\nStartupWMClass=Spotify\n").unwrap();
        std::fs::write(
            apps.join("hidden.desktop"),
            "[Desktop Entry]\nName=Hidden\nExec=hidden\nNoDisplay=true\n",
        )
        .unwrap();
        std::fs::write(apps.join("bg3.desktop"), "[Desktop Entry]\nName=Baldur's Gate 3\nExec=steam steam://rungameid/1086940\nCategories=Game;\n").unwrap();
        std::fs::write(
            apps.join("steam.desktop"),
            "[Desktop Entry]\nName=Steam\nExec=/usr/bin/steam %U\n",
        )
        .unwrap();
        let steam = temp("steam");
        let other = temp("library");
        std::fs::create_dir_all(steam.join("steamapps")).unwrap();
        std::fs::create_dir_all(other.join("steamapps")).unwrap();
        std::fs::write(
            steam.join("steamapps/libraryfolders.vdf"),
            format!(
                "\"libraryfolders\"\n{{\n  \"1\"\n  {{\n    \"path\"    \"{}\"\n  }}\n}}\n",
                other.display()
            ),
        )
        .unwrap();
        std::fs::write(
            other.join("steamapps/appmanifest_1086940.acf"),
            "\"AppState\"\n{\n\t\"appid\"\t\t\"1086940\"\n\t\"name\"\t\t\"Baldur's Gate 3\"\n}\n",
        )
        .unwrap();
        std::fs::write(
            other.join("steamapps/appmanifest_730.acf"),
            "\"AppState\"\n{\n\t\"appid\"\t\t\"730\"\n\t\"name\"\t\t\"Counter-Strike 2\"\n}\n",
        )
        .unwrap();
        std::fs::write(steam.join("steamapps/appmanifest_1493710.acf"), "\"AppState\"\n{\n\t\"appid\"\t\t\"1493710\"\n\t\"name\"\t\t\"Proton Experimental\"\n}\n").unwrap();
        let found = scan(
            std::slice::from_ref(&apps),
            std::slice::from_ref(&steam),
            Path::new("/nowhere"),
        );
        let keys: Vec<&str> = found.iter().map(|e| e.key.as_str()).collect();
        assert_eq!(
            keys,
            vec!["steam:1086940", "steam:730", "spotify"],
            "{found:?}"
        );
        let spotify = found.iter().find(|e| e.key == "spotify").unwrap();
        assert_eq!(spotify.kind, "app");
        assert!(expand(&found, "steam:730").contains("steam_app_730"));
        assert!(expand(&found, "something-typed").contains("something-typed"));
        for d in [apps, steam, other] {
            let _ = std::fs::remove_dir_all(d);
        }
    }

    /// (0.16.0-beta.10) the games of Lutris, Epic (Heroic) and Bottles, known by the program file they play as
    #[test]
    fn games_from_other_launchers_are_found_by_name_and_program() {
        let home = temp("launchers");
        let put = |path: &str, text: &str| {
            let file = home.join(path);
            std::fs::create_dir_all(file.parent().unwrap()).unwrap();
            std::fs::write(file, text).unwrap();
        };
        put(
            ".local/share/lutris/games/deep-rock-1712345678.yml",
            "game:\n  exe: /games/DRG/FSD-Win64-Shipping.exe\n  prefix: /games/drg\nwine: {}\n",
        );
        put(
            ".local/share/lutris/games/steam-one-1712345679.yml",
            "game:\n  appid: 730\n",
        );
        put(
            ".config/heroic/legendaryConfig/legendary/installed.json",
            r#"{"Sugar": {"title": "Rocket League", "executable": "Binaries/Win64/RocketLeague.exe"}, "X": 3}"#,
        );
        put(".config/legendary/installed.json", "{ not json");
        put(
            ".local/share/bottles/bottles/Gaming/bottle.yml",
            "Name: Gaming\nExternal_Programs:\n  abc-1:\n    executable: notepad++.exe\n    name: Notepad++\n    path: C:\\\\Notepad++\\\\notepad++.exe\n  abc-2:\n    name: 'Old Game'\n    path: C:\\Old\\OLD.EXE\nLatencyFleX: ''\n",
        );
        let found = scan(&[], &[], &home);
        let seen: Vec<(&str, &str, &str)> = found
            .iter()
            .map(|e| (e.name.as_str(), e.key.as_str(), e.from))
            .collect();
        assert_eq!(
            seen,
            vec![
                ("Deep Rock", "lutris:deep-rock", "lutris"),
                ("Notepad++", "bottles:gaming:notepad++", "bottles"),
                ("Old Game", "bottles:gaming:old game", "bottles"),
                ("Rocket League", "epic:sugar", "epic"),
            ]
        );
        // what plays is called by its program file, with .exe or without
        assert!(expand(&found, "epic:sugar").contains("rocketleague.exe"));
        assert!(expand(&found, "epic:sugar").contains("rocketleague"));
        assert!(expand(&found, "lutris:deep-rock").contains("fsd-win64-shipping.exe"));
        assert!(expand(&found, "bottles:gaming:old game").contains("old.exe"));
        let _ = std::fs::remove_dir_all(home);
    }

    #[test]
    fn a_steam_game_is_known_by_the_id_steam_started_it_with() {
        // (this process was not started by Steam)
        assert_eq!(steam_id_of_process(std::process::id()), None);
        assert_eq!(steam_id_of_process(u32::MAX), None);
    }

    /// (0.16.0-beta.14) a program in a folder with a space in its name was known by the wrong name
    #[test]
    fn a_quoted_program_is_one_word() {
        let binary = |c: &str| binary_from_exec(c).0;
        assert_eq!(binary("\"/opt/My App/app\" %U"), "app");
        assert_eq!(binary("env NAME=\"a b\" '/opt/x y/Tool' --flag"), "tool");
        assert_eq!(binary("wine \"C:\\\\Program Files\\\\game.exe\""), "wine");
        assert_eq!(binary("/usr/bin/firefox %u"), "firefox");
    }
}
