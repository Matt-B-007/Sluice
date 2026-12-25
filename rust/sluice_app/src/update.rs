// SPDX-License-Identifier: GPL-3.0-or-later
//! Updates, for a copy of Sluice unpacked from its zip:
//!
//! * The release list comes from GitHub over https; the newest release your channel takes (stable, or beta too) is
//!   picked with the service's rules.
//! * Its checksum file must carry a good minisign signature from one of Sluice's two keys, and the zip must match the
//!   checksum. Anything else stops the update: nothing is installed.
//! * The zip is unpacked into `.update/` inside the Sluice folder, refusing absolute paths, `..`, links, too many files
//!   or too many bytes, and must hold the version the release promised.
//! * The swap happens when Sluice starts next (never while it runs); the old files go to `.previous/`, and "go back"
//!   puts them back. A system package (installed under /usr, the AUR's) is updated by your package manager instead.

use std::io::Read;
use std::path::{Path, PathBuf};
use std::time::Duration;

use serde_json::{json, Value};
use sluice_dsp::service::updates;

pub const RELEASE_URL: &str = "https://api.github.com/repos/Matt-B-007/Sluice/releases?per_page=20";
pub const WORK: &str = ".update";
pub const PREVIOUS: &str = ".previous";
pub const READY: &str = "ready.json";
const PROTECTED: [&str; 5] = [".venv", ".git", WORK, PREVIOUS, "sluice.egg-info"];
const MAX_ZIP_BYTES: u64 = 100 * 1024 * 1024;
const MAX_UNPACKED_BYTES: u64 = 300 * 1024 * 1024;
const MAX_FILES: usize = 5000;
const TRUSTED_HOST: &str = "github.com";

/// A newer release, found.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Release {
    pub version: String,
    pub zip_url: String,
    pub checksum_url: String,
    pub signature_url: String,
    pub notes: String,
}

fn agent() -> ureq::Agent {
    // (0.16.0-beta.12: twenty seconds without a word, not twenty for everything. The whole download had to be done in twenty
    // seconds, so on a connection slower than about 4 Mbit/s an update could never be fetched.)
    ureq::AgentBuilder::new()
        .timeout_connect(Duration::from_secs(20))
        .timeout_read(Duration::from_secs(20))
        .timeout_write(Duration::from_secs(20))
        .user_agent(&format!("Sluice/{}", env!("SLUICE_VERSION")))
        .redirects(5)
        .build()
}

/// Only https, and only GitHub (or its download hosts): a release is never fetched from anywhere else.
pub fn check_url(url: &str) -> Result<(), String> {
    let rest = url
        .strip_prefix("https://")
        .ok_or("an update address must be https")?;
    let host = rest.split('/').next().unwrap_or("").to_lowercase();
    if host == TRUSTED_HOST
        || host.ends_with(".github.com")
        || host.ends_with(".githubusercontent.com")
    {
        Ok(())
    } else {
        Err(format!("an update must come from GitHub, not {host}"))
    }
}

fn fetch_text(url: &str) -> Result<String, String> {
    check_url(url)?;
    let response = agent().get(url).call().map_err(|e| e.to_string())?;
    let mut text = String::new();
    response
        .into_reader()
        .take(4 * 1024 * 1024)
        .read_to_string(&mut text)
        .map_err(|e| e.to_string())?;
    Ok(text)
}

/// The newest release this channel takes, if it is newer than `current`.
pub fn check(current: &str, channel: &str) -> Result<Option<Release>, String> {
    let text = fetch_text(RELEASE_URL)?;
    newest_of(
        &serde_json::from_str(&text)
            .map_err(|e| format!("GitHub's answer could not be read: {e}"))?,
        current,
        channel,
    )
}

/// The decision itself (no network): pick the release, check it is newer, find its files.
pub fn newest_of(
    releases: &Value,
    current: &str,
    channel: &str,
) -> Result<Option<Release>, String> {
    let Some(i) = updates::pick_release(releases, channel) else {
        return Ok(None);
    };
    let release = &releases[i];
    let tag = release["tag_name"].as_str().unwrap_or("");
    let version = tag.trim_start_matches(['v', 'V']).to_string();
    if version.is_empty() || !updates::is_newer(&version, current) {
        return Ok(None);
    }
    let (zip_url, checksum_url) = updates::find_assets(release);
    if zip_url.is_empty() || checksum_url.is_empty() {
        return Err(format!(
            "Sluice {version} has no zip or checksum file on its release page yet."
        ));
    }
    let signature_url = updates::find_signature(release, &checksum_url);
    Ok(Some(Release {
        version,
        zip_url,
        checksum_url,
        signature_url,
        notes: release["body"].as_str().unwrap_or("").to_string(),
    }))
}

/// The folder this copy of Sluice was unpacked to, or why it cannot update itself.
pub fn install_root() -> Result<PathBuf, String> {
    let exe = std::env::current_exe().map_err(|e| e.to_string())?;
    let exe = exe.canonicalize().unwrap_or(exe);
    if exe.starts_with("/usr") {
        return Err("This Sluice was installed by your package manager: update it there (on Arch: yay -Syu).".into());
    }
    // <root>/bin/sluice-window, or the source tree's rust/sluice_app/target/<profile>/sluice-window
    let candidates: Vec<PathBuf> = exe
        .ancestors()
        .skip(1)
        .take(5)
        .map(Path::to_path_buf)
        .collect();
    let root = candidates
        .into_iter()
        .find(|d| d.join("sluice").join("__init__.py").is_file() && d.join("install.sh").is_file())
        .ok_or("This Sluice was not unpacked from its zip, so it cannot update itself.")?;
    if root.join(".git").exists() {
        return Err("This Sluice is a git checkout: update it with git pull.".into());
    }
    let probe = root.join(".sluice-write-test");
    std::fs::write(&probe, b"").map_err(|_| {
        format!(
            "Sluice cannot write to {}, so it cannot update itself there.",
            root.display()
        )
    })?;
    let _ = std::fs::remove_file(probe);
    Ok(root)
}

/// The version written in a Sluice folder (sluice/__init__.py), or "".
pub fn disk_version(folder: &Path) -> String {
    std::fs::read_to_string(folder.join("sluice").join("__init__.py"))
        .unwrap_or_default()
        .lines()
        .find_map(|l| {
            l.strip_prefix("__version__ = \"")
                .and_then(|r| r.strip_suffix('"'))
                .map(str::to_string)
        })
        .unwrap_or_default()
}

fn download(url: &str, dest: &Path) -> Result<(), String> {
    check_url(url)?;
    let response = agent().get(url).call().map_err(|e| e.to_string())?;
    let mut reader = response.into_reader().take(MAX_ZIP_BYTES + 1);
    let mut file = std::fs::File::create(dest).map_err(|e| e.to_string())?;
    let n = std::io::copy(&mut reader, &mut file).map_err(|e| e.to_string())?;
    if n > MAX_ZIP_BYTES {
        return Err("the download is larger than any Sluice release".into());
    }
    Ok(())
}

/// Unpacks the release zip safely into `dest` (one folder around everything is taken off).
pub fn extract(zip_path: &Path, dest: &Path) -> Result<(), String> {
    let file = std::fs::File::open(zip_path).map_err(|e| e.to_string())?;
    let mut archive = zip::ZipArchive::new(file)
        .map_err(|_| "The downloaded file is not a valid zip.".to_string())?;
    if archive.is_empty() || archive.len() > MAX_FILES {
        return Err("The downloaded zip is empty or has an unreasonable number of files.".into());
    }
    let mut names = Vec::new();
    let mut total = 0u64;
    for i in 0..archive.len() {
        let entry = archive.by_index(i).map_err(|e| e.to_string())?;
        let name = entry.name().map_err(|e| e.to_string())?.to_string();
        let parts: Vec<&str> = name.split('/').collect();
        if name.starts_with('/')
            || name.contains('\\')
            || parts.contains(&"..")
            || name.get(1..2) == Some(":")
        {
            return Err(format!(
                "The downloaded zip contains an unsafe path ({name})."
            ));
        }
        if entry
            .unix_mode()
            .map(|m| m & 0o170000 == 0o120000)
            .unwrap_or(false)
        {
            return Err(format!(
                "The downloaded zip contains a link ({name}), which a release never does."
            ));
        }
        total += entry.size();
        names.push(name);
    }
    if total > MAX_UNPACKED_BYTES {
        return Err("The downloaded zip would unpack to an unreasonable size.".into());
    }
    let tops: std::collections::BTreeSet<&str> = names
        .iter()
        .map(|n| n.split('/').next().unwrap_or(""))
        .collect();
    let strip = tops.len() == 1 && names.iter().all(|n| n.contains('/'));
    std::fs::create_dir_all(dest).map_err(|e| e.to_string())?;
    for i in 0..archive.len() {
        let mut entry = archive.by_index(i).map_err(|e| e.to_string())?;
        let name = entry.name().map_err(|e| e.to_string())?.to_string();
        let relative = if strip {
            name.split_once('/').map(|x| x.1).unwrap_or("")
        } else {
            name.as_str()
        };
        if relative.is_empty() {
            continue;
        }
        let target = dest.join(relative);
        if entry.is_dir() {
            std::fs::create_dir_all(&target).map_err(|e| e.to_string())?;
            continue;
        }
        if let Some(parent) = target.parent() {
            std::fs::create_dir_all(parent).map_err(|e| e.to_string())?;
        }
        let mut out = std::fs::File::create(&target).map_err(|e| e.to_string())?;
        std::io::copy(&mut entry, &mut out).map_err(|e| e.to_string())?;
        use std::os::unix::fs::PermissionsExt;
        let executable = entry.unix_mode().map(|m| m & 0o111 != 0).unwrap_or(false);
        let _ = std::fs::set_permissions(
            &target,
            std::fs::Permissions::from_mode(if executable { 0o755 } else { 0o644 }),
        );
    }
    Ok(())
}

/// The unpacked release must look like Sluice, carry the version promised, and hold the Rust window.
pub fn check_tree(tree: &Path, expected: &str) -> Result<(), String> {
    for needed in ["install.sh", "sluice/__init__.py", "bin/sluice-window"] {
        if !tree.join(needed).is_file() {
            return Err(format!(
                "The downloaded release is missing {needed}, so it was not installed."
            ));
        }
    }
    let found = disk_version(tree);
    if found != expected.trim_start_matches(['v', 'V']) {
        return Err(format!(
            "The download says it is version {}, not {expected}, so it was not installed.",
            if found.is_empty() { "unknown" } else { &found }
        ));
    }
    Ok(())
}

/// Downloads, verifies and unpacks a release into `root/.update`; nothing of the running Sluice changes.
pub fn stage(release: &Release, root: &Path) -> Result<String, String> {
    let version = release.version.clone();
    let current = disk_version(root);
    if !current.is_empty() && !updates::is_newer(&version, &current) {
        return Err(format!("Sluice {current} is already installed here."));
    }
    if let Some(waiting) = staged(root) {
        if waiting == version {
            return Ok(version);
        }
    }
    let work = root.join(WORK);
    let _ = std::fs::remove_dir_all(&work);
    let result = (|| {
        std::fs::create_dir_all(&work).map_err(|e| e.to_string())?;
        let checksum = fetch_text(&release.checksum_url)
            .map_err(|e| format!("Could not download the checksum file: {e}"))?;
        // releases fail closed: an unsigned or wrongly signed release is never installed
        if release.signature_url.is_empty() {
            return Err("This release is not signed, so Sluice will not install it.".to_string());
        }
        let signature = fetch_text(&release.signature_url)
            .map_err(|e| format!("Could not download the signature: {e}"))?;
        let who = updates::verify(checksum.as_bytes(), &signature, &updates::sluice_keys())
            .map_err(|e| {
                format!("The release's signature is not valid ({e}). Nothing was installed.")
            })?;
        crate::note!("sluice: the release's checksum file is signed with Sluice's {who} key");
        let name = release
            .zip_url
            .split('?')
            .next()
            .unwrap_or("")
            .rsplit('/')
            .next()
            .unwrap_or("sluice.zip")
            .to_string();
        let wanted = updates::parse_checksum(&checksum, &name);
        if wanted.is_empty() {
            return Err(
                "The checksum file for this release could not be read, so it was not downloaded."
                    .to_string(),
            );
        }
        let archive = work.join(&name);
        download(&release.zip_url, &archive)
            .map_err(|e| format!("Could not download the update: {e}"))?;
        if updates::sha256_of(&archive).map_err(|e| e.to_string())? != wanted {
            return Err("The downloaded file does not match its checksum (it is damaged or incomplete). Nothing was installed.".to_string());
        }
        let tree = work.join("tree");
        extract(&archive, &tree)?;
        let _ = std::fs::remove_file(&archive);
        check_tree(&tree, &version)?;
        std::fs::write(
            work.join(READY),
            json!({"version": version, "sha256": wanted, "name": name}).to_string(),
        )
        .map_err(|e| e.to_string())?;
        Ok(version.clone())
    })();
    if result.is_err() {
        let _ = std::fs::remove_dir_all(&work);
    }
    result
}

/// The version waiting in `.update`, if one is ready.
pub fn staged(root: &Path) -> Option<String> {
    let text = std::fs::read_to_string(root.join(WORK).join(READY)).ok()?;
    let data: Value = serde_json::from_str(&text).ok()?;
    data["version"].as_str().map(str::to_string)
}

fn top_names(folder: &Path) -> Vec<String> {
    let mut names: Vec<String> = std::fs::read_dir(folder)
        .into_iter()
        .flatten()
        .flatten()
        .map(|e| e.file_name().to_string_lossy().into_owned())
        .filter(|n| !PROTECTED.contains(&n.as_str()))
        .collect();
    names.sort();
    names
}

/// Installs the waiting release (when Sluice starts): the old files go to `.previous`. Returns the new version.
pub fn apply_staged(root: &Path) -> Result<Option<String>, String> {
    let Some(version) = staged(root) else {
        return Ok(None);
    };
    let tree = root.join(WORK).join("tree");
    let current = disk_version(root);
    if disk_version(&tree) != version
        || (!current.is_empty() && !updates::is_newer(&version, &current))
    {
        let _ = std::fs::remove_dir_all(root.join(WORK)); // stale: already installed, or not what it claims
        return Ok(None);
    }
    let names = top_names(&tree);
    let moved: Vec<String> = names
        .iter()
        .filter(|n| root.join(n).exists())
        .cloned()
        .collect();
    let added: Vec<String> = names
        .iter()
        .filter(|n| !moved.contains(n))
        .cloned()
        .collect();
    let previous = root.join(PREVIOUS);
    let _ = std::fs::remove_dir_all(&previous);
    std::fs::create_dir_all(&previous).map_err(|e| e.to_string())?;
    std::fs::write(
        previous.join("manifest.json"),
        json!({"version": current, "moved": moved, "added": added, "installed": version})
            .to_string(),
    )
    .map_err(|e| e.to_string())?;
    for name in &names {
        let step = (|| -> std::io::Result<()> {
            if moved.contains(name) {
                std::fs::rename(root.join(name), previous.join(name))?;
            }
            std::fs::rename(tree.join(name), root.join(name))
        })();
        if let Err(e) = step {
            return Err(match restore(root, &previous, &moved, &added) {
                Ok(()) => format!("The update could not be installed ({e}). Sluice is as it was."),
                Err(why) => format!("The update could not be installed ({e}). {why}"),
            });
        }
    }
    let _ = std::fs::remove_dir_all(root.join(WORK));
    crate::note!("sluice: updated {current} -> {version}");
    Ok(Some(version))
}

/// The old files back in their places. What could not be put back is named, and its copy is left in `previous`
/// (0.16.0-beta.14: nothing was said, and going back then deleted the only copy).
fn restore(root: &Path, previous: &Path, moved: &[String], added: &[String]) -> Result<(), String> {
    let mut stuck: Vec<String> = vec![];
    for name in added {
        let p = root.join(name);
        let _ = if p.is_dir() {
            std::fs::remove_dir_all(&p)
        } else {
            std::fs::remove_file(&p)
        };
    }
    for name in moved {
        // (0.16.0-beta.12) only what has its old copy waiting: an update that failed half way had not moved the rest yet,
        // and those were deleted with nothing to put in their place, so Sluice was broken by the undoing
        if !previous.join(name).exists() {
            continue;
        }
        let p = root.join(name);
        if p.exists() {
            let _ = if p.is_dir() {
                std::fs::remove_dir_all(&p)
            } else {
                std::fs::remove_file(&p)
            };
        }
        if let Err(e) = std::fs::rename(previous.join(name), &p) {
            crate::note!("sluice: could not put {name} back: {e}");
            stuck.push(name.clone());
        }
    }
    if stuck.is_empty() {
        Ok(())
    } else {
        Err(format!(
            "{} could not be put back; the old copy is in {}. Installing Sluice again puts it right.",
            stuck.join(", "),
            previous.display()
        ))
    }
}

/// The version before the last update, if it can be gone back to.
pub fn previous_version(root: &Path) -> String {
    std::fs::read_to_string(root.join(PREVIOUS).join("manifest.json"))
        .ok()
        .and_then(|t| serde_json::from_str::<Value>(&t).ok())
        .and_then(|d| d["version"].as_str().map(str::to_string))
        .unwrap_or_default()
}

/// Puts the version before the last update back. Returns that version.
pub fn rollback(root: &Path) -> Result<String, String> {
    let version = previous_version(root);
    if version.is_empty() {
        return Err("There is no earlier version to go back to.".into());
    }
    let previous = root.join(PREVIOUS);
    let data: Value = serde_json::from_str(
        &std::fs::read_to_string(previous.join("manifest.json")).map_err(|e| e.to_string())?,
    )
    .map_err(|e| e.to_string())?;
    let list = |k: &str| -> Vec<String> {
        data[k]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|v| v.as_str().map(str::to_string))
            .collect()
    };
    restore(root, &previous, &list("moved"), &list("added"))?;
    let _ = std::fs::remove_dir_all(&previous);
    let _ = std::fs::remove_dir_all(root.join(WORK));
    crate::note!("sluice: went back to {version}");
    Ok(version)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn temp(name: &str) -> PathBuf {
        let p = std::env::temp_dir().join(format!("sluice-update-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&p);
        std::fs::create_dir_all(&p).unwrap();
        p
    }

    fn write_zip(path: &Path, files: &[(&str, &str, u32)]) {
        let file = std::fs::File::create(path).unwrap();
        let mut zip = zip::ZipWriter::new(file);
        for (name, body, mode) in files {
            let options = zip::write::SimpleFileOptions::default().unix_permissions(*mode);
            zip.start_file(*name, options).unwrap();
            std::io::Write::write_all(&mut zip, body.as_bytes()).unwrap();
        }
        zip.finish().unwrap();
    }

    fn release_tree(dir: &Path, version: &str) -> Vec<(String, String, u32)> {
        let _ = dir;
        vec![
            ("sluice-x/install.sh".into(), "#!/bin/sh\n".into(), 0o755),
            (
                "sluice-x/sluice/__init__.py".into(),
                format!("__version__ = \"{version}\"\n"),
                0o644,
            ),
            ("sluice-x/bin/sluice-window".into(), "binary".into(), 0o755),
        ]
    }

    #[test]
    fn only_github_over_https() {
        assert!(
            check_url("https://github.com/Matt-B-007/Sluice/releases/download/v1/x.zip").is_ok()
        );
        assert!(check_url("https://objects.githubusercontent.com/x").is_ok());
        assert!(check_url("http://github.com/x").is_err());
        assert!(check_url("https://evil.example/github.com/x").is_err());
    }

    #[test]
    fn an_unsafe_zip_is_refused() {
        let dir = temp("unsafe");
        write_zip(&dir.join("bad.zip"), &[("../outside.txt", "x", 0o644)]);
        assert!(extract(&dir.join("bad.zip"), &dir.join("tree"))
            .unwrap_err()
            .contains("unsafe path"));
        assert!(!dir.join("outside.txt").exists());
    }

    /// (0.16.0-beta.9) a zip that says one name in its list and another beside the file itself ("zip cloaking", CVE-2026-115905):
    /// only the name in the list may be used, or nothing at all
    #[test]
    fn a_cloaked_zip_writes_nothing_outside() {
        let dir = temp("cloaked");
        let zip = dir.join("cloaked.zip");
        write_zip(&zip, &[("sluice/aaaaa.txt", "x", 0o644)]);
        let mut bytes = std::fs::read(&zip).unwrap();
        let (seen, hidden) = (b"sluice/aaaaa.txt", b"../../hidden.txt");
        let at = bytes.windows(seen.len()).position(|w| w == seen).unwrap();
        bytes[at..at + seen.len()].copy_from_slice(hidden); // (beside the file; the list, at the end, keeps the first name)
        assert!(bytes.windows(seen.len()).any(|w| w == seen));
        std::fs::write(&zip, bytes).unwrap();
        let tree = dir.join("a").join("b").join("tree");
        if extract(&zip, &tree).is_ok() {
            assert!(tree.join("aaaaa.txt").is_file());
        }
        for d in [&dir, &dir.join("a"), &dir.join("a").join("b")] {
            assert!(!d.join("hidden.txt").exists());
        }
    }

    #[test]
    fn a_zip_with_a_link_is_refused() {
        let dir = temp("link");
        let file = std::fs::File::create(dir.join("link.zip")).unwrap();
        let mut zip = zip::ZipWriter::new(file);
        zip.add_symlink(
            "sluice/x",
            "/etc/passwd",
            zip::write::SimpleFileOptions::default(),
        )
        .unwrap();
        zip.finish().unwrap();
        assert!(extract(&dir.join("link.zip"), &dir.join("tree")).is_err());
        assert!(!dir.join("tree").join("x").exists());
    }

    #[test]
    fn a_release_is_unpacked_swapped_in_and_can_be_gone_back_from() {
        let root = temp("swap");
        std::fs::create_dir_all(root.join("sluice")).unwrap();
        std::fs::write(root.join("sluice/__init__.py"), "__version__ = \"1.0.0\"\n").unwrap();
        std::fs::write(root.join("install.sh"), "old").unwrap();
        std::fs::create_dir_all(root.join(".venv")).unwrap();
        let files = release_tree(&root, "1.1.0");
        let refs: Vec<(&str, &str, u32)> = files
            .iter()
            .map(|(a, b, c)| (a.as_str(), b.as_str(), *c))
            .collect();
        std::fs::create_dir_all(root.join(WORK)).unwrap();
        write_zip(&root.join(WORK).join("r.zip"), &refs);
        extract(
            &root.join(WORK).join("r.zip"),
            &root.join(WORK).join("tree"),
        )
        .unwrap();
        check_tree(&root.join(WORK).join("tree"), "v1.1.0").unwrap();
        assert!(check_tree(&root.join(WORK).join("tree"), "1.2.0").is_err());
        std::fs::write(root.join(WORK).join(READY), r#"{"version": "1.1.0"}"#).unwrap();
        assert_eq!(apply_staged(&root).unwrap(), Some("1.1.0".into()));
        assert_eq!(disk_version(&root), "1.1.0");
        assert!(
            root.join(".venv").is_dir(),
            "a protected folder was touched"
        );
        use std::os::unix::fs::PermissionsExt;
        assert_eq!(
            std::fs::metadata(root.join("bin/sluice-window"))
                .unwrap()
                .permissions()
                .mode()
                & 0o777,
            0o755
        );
        assert_eq!(previous_version(&root), "1.0.0");
        assert_eq!(rollback(&root).unwrap(), "1.0.0");
        assert_eq!(disk_version(&root), "1.0.0");
        assert_eq!(
            std::fs::read_to_string(root.join("install.sh")).unwrap(),
            "old"
        );
        assert!(!root.join("bin").exists());
    }

    /// (0.16.0-beta.12) an update that fails half way is undone without losing what had not been moved yet
    #[test]
    fn undoing_half_an_update_leaves_the_rest_alone() {
        let root = temp("half");
        let previous = root.join(PREVIOUS);
        std::fs::create_dir_all(&previous).unwrap();
        std::fs::write(previous.join("a"), "old a").unwrap();
        std::fs::write(root.join("a"), "new a").unwrap();
        std::fs::write(root.join("b"), "old b").unwrap();
        std::fs::create_dir_all(root.join("sluice")).unwrap();
        std::fs::write(root.join("sluice/x"), "old x").unwrap();
        restore(
            &root,
            &previous,
            &["a".into(), "b".into(), "sluice".into()],
            &["c".into()],
        )
        .unwrap();
        let read = |n: &str| std::fs::read_to_string(root.join(n)).unwrap_or_default();
        assert_eq!(
            (
                read("a").as_str(),
                read("b").as_str(),
                read("sluice/x").as_str()
            ),
            ("old a", "old b", "old x")
        );
    }

    /// (0.16.0-beta.14) going back deleted the old copy even when it had not been put back
    #[test]
    fn going_back_keeps_the_old_copy_of_what_could_not_be_put_back() {
        let root = temp("stuck");
        let previous = root.join(PREVIOUS);
        std::fs::create_dir_all(previous.join("gone")).unwrap();
        std::fs::write(previous.join("gone/file"), "old").unwrap();
        // (its folder is not there any more, so it cannot be put back)
        std::fs::write(
            previous.join("manifest.json"),
            json!({"version": "1.0.0", "moved": ["gone/file"], "added": []}).to_string(),
        )
        .unwrap();
        let why = rollback(&root).unwrap_err();
        assert!(why.contains("gone/file could not be put back"), "{why}");
        assert_eq!(
            std::fs::read_to_string(previous.join("gone/file")).unwrap(),
            "old"
        );
    }

    #[test]
    fn the_newest_release_on_the_channel_is_picked() {
        let releases = json!([
            {"tag_name": "v0.16.0-beta.1", "prerelease": true, "draft": false, "body": "b",
             "assets": [{"name": "sluice-v0.16.0-beta.1.zip", "browser_download_url": "https://github.com/x/sluice-v0.16.0-beta.1.zip"},
                        {"name": "sluice-v0.16.0-beta.1.zip.sha256", "browser_download_url": "https://github.com/x/sluice-v0.16.0-beta.1.zip.sha256"},
                        {"name": "sluice-v0.16.0-beta.1.zip.sha256.minisig", "browser_download_url": "https://github.com/x/sluice-v0.16.0-beta.1.zip.sha256.minisig"}]},
            {"tag_name": "v0.14.0", "prerelease": false, "draft": false, "body": "s", "assets": []}
        ]);
        let found = newest_of(&releases, "0.15.0-beta.16", "beta")
            .unwrap()
            .unwrap();
        assert_eq!(found.version, "0.16.0-beta.1");
        assert!(found.signature_url.ends_with(".minisig"));
        assert!(newest_of(&releases, "0.15.0-beta.16", "stable")
            .unwrap()
            .is_none()); // 0.14.0 is older
    }
}
