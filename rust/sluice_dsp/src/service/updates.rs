// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0-beta.15: updates, in the service: reading version names, choosing the newest release a channel takes, finding
//! a release's files, checking a download's SHA-256, and checking the minisign signature on the checksum file.
//!
//! A signature is accepted from either of Sluice's two keys (the main one and the backup), and only from them. The
//! messages are the ones Sluice has always shown.

use base64::Engine as _;
use blake2::{Blake2b512, Digest as _};
use ed25519_dalek::{Signature, VerifyingKey};
use serde_json::Value;
use sha2::Sha256;
use std::io::Read;
use std::path::Path;

pub const PUBLIC_KEYS: [(&str, &str); 2] = [
    (
        "primary",
        "RWQcs3jtP2jTiAMafwQX8UwciSjOH4o9tQcCVvYl2NkdnOeVupKPlhvC",
    ),
    (
        "backup",
        "RWRObC9qlP598z1kmTFw7W+TKYKk3w2/63qWyRWkvRSkqGwGEgjmOlGe",
    ),
];

// ------------------------------------------------------------------------------------------------ versions
fn is_space(c: char) -> bool {
    c.is_whitespace()
}

/// ``^\s*v?(\d+(?:\.\d+)*)``: the numbers at the start, and how far they went (in bytes), or None.
fn leading_numbers(text: &str) -> Option<(Vec<u64>, usize)> {
    let mut rest = text.trim_start_matches(is_space);
    let start = text.len() - rest.len();
    if let Some(r) = rest.strip_prefix('v') {
        if r.starts_with(|c: char| c.is_ascii_digit()) {
            rest = r;
        }
    }
    let begin = text.len() - rest.len();
    let bytes = rest.as_bytes();
    let mut numbers = Vec::new();
    let mut i = 0;
    loop {
        let digits_start = i;
        while i < bytes.len() && bytes[i].is_ascii_digit() {
            i += 1;
        }
        if i == digits_start {
            if numbers.is_empty() {
                return None;
            }
            i = digits_start - 1; // (the "." before had no digits after it: not part of the version)
            break;
        }
        numbers.push(rest[digits_start..i].parse::<u64>().unwrap_or(u64::MAX));
        if i < bytes.len()
            && bytes[i] == b'.'
            && i + 1 < bytes.len()
            && bytes[i + 1].is_ascii_digit()
        {
            i += 1;
            continue;
        }
        break;
    }
    let _ = start;
    Some((numbers, begin + i))
}

pub fn parse_version(text: &str) -> Vec<u64> {
    leading_numbers(text).map(|(n, _)| n).unwrap_or_default()
}

/// After the numbers: ``\s*[-.]?\s*(alpha|beta|pre|rc|a|b)\s*[-.]?\s*(\d*)`` (any case): (rank, number).
fn pre_release(text: &str) -> Option<(u64, u64)> {
    let (_, end) = leading_numbers(text)?;
    let mut rest = &text[end..];
    rest = rest.trim_start_matches(is_space);
    if let Some(r) = rest.strip_prefix(['-', '.']) {
        rest = r;
    }
    rest = rest.trim_start_matches(is_space);
    let words: [(&str, u64); 6] = [
        ("alpha", 0),
        ("beta", 1),
        ("pre", 1),
        ("rc", 2),
        ("a", 0),
        ("b", 1),
    ];
    let (word, rank) = words.iter().find(|(w, _)| {
        rest.get(..w.len())
            .is_some_and(|p| p.eq_ignore_ascii_case(w))
    })?;
    let mut after = &rest[word.len()..];
    after = after.trim_start_matches(is_space);
    if let Some(r) = after.strip_prefix(['-', '.']) {
        after = r;
    }
    after = after.trim_start_matches(is_space);
    let digits: String = after.chars().take_while(|c| c.is_ascii_digit()).collect();
    Some((
        *rank,
        if digits.is_empty() {
            0
        } else {
            digits.parse::<u64>().unwrap_or(u64::MAX)
        },
    ))
}

pub fn is_prerelease(text: &str) -> bool {
    pre_release(text).is_some()
}

/// A key that sorts versions as people mean them: 0.13.0-beta.1 < 0.13.0-beta.2 < 0.13.0-rc.1 < 0.13.0 < 0.13.1. Empty for
/// a name that is not a version (never newer).
pub fn version_key(text: &str) -> Vec<u64> {
    let mut numbers = parse_version(text);
    if numbers.is_empty() {
        return numbers;
    }
    while numbers.len() < 4 {
        numbers.push(0);
    }
    match pre_release(text) {
        None => numbers.extend([9, 0]),
        Some((rank, n)) => numbers.extend([rank, n]),
    }
    numbers
}

pub fn is_newer(latest: &str, current: &str) -> bool {
    let a = version_key(latest);
    !a.is_empty() && a > version_key(current)
}

// ------------------------------------------------------------------------------------------------ releases
/// Python's truth test for a JSON value
fn truthy(v: Option<&Value>) -> bool {
    match v {
        None | Some(Value::Null) => false,
        Some(Value::Bool(b)) => *b,
        Some(Value::Number(n)) => n.as_f64() != Some(0.0),
        Some(Value::String(s)) => !s.is_empty(),
        Some(Value::Array(a)) => !a.is_empty(),
        Some(Value::Object(o)) => !o.is_empty(),
    }
}

/// ``str(value)`` for the JSON values a tag or a link can be
fn py_str(v: &Value) -> String {
    match v {
        Value::String(s) => s.clone(),
        Value::Bool(true) => "True".into(),
        Value::Bool(false) => "False".into(),
        Value::Null => "None".into(),
        other => other.to_string(),
    }
}

fn assets(data: &Value) -> Vec<&Value> {
    match data.get("assets") {
        Some(Value::Array(a)) => a.iter().collect(),
        _ => vec![],
    }
}

fn link_of(asset: &Value) -> String {
    let v = asset.get("browser_download_url");
    if truthy(v) {
        py_str(v.unwrap_or(&Value::Null))
    } else {
        String::new()
    }
}

fn zip_name(name: &str) -> bool {
    name.strip_prefix("sluice-")
        .and_then(|r| r.strip_suffix(".zip"))
        .is_some_and(|mid| {
            !mid.is_empty()
                && mid
                    .chars()
                    .all(|c| c.is_ascii_alphanumeric() || matches!(c, '.' | '_' | '-'))
        })
}

/// The (zip, checksum) addresses of a release: ``sluice-<tag>.zip`` and ``sluice-<tag>.zip.sha256``, https only.
pub fn find_assets(data: &Value) -> (String, String) {
    let mut found: Vec<(String, String)> = Vec::new();
    for asset in assets(data) {
        let Some(name) = asset.get("name").and_then(|n| n.as_str()) else {
            continue;
        };
        if !asset.is_object() {
            continue;
        }
        let link = link_of(asset);
        if link.to_lowercase().starts_with("https://") {
            match found.iter_mut().find(|(n, _)| n == name) {
                Some(entry) => entry.1 = link,
                None => found.push((name.to_string(), link)),
            }
        }
    }
    for (name, link) in &found {
        let wanted = format!("{name}.sha256");
        if zip_name(name) {
            if let Some((_, sum)) = found.iter().find(|(n, _)| *n == wanted) {
                return (link.clone(), sum.clone());
            }
        }
    }
    (String::new(), String::new())
}

/// The address of ``<checksum file>.minisig`` in the same release, or "".
pub fn find_signature(data: &Value, checksum_url: &str) -> String {
    if checksum_url.is_empty() {
        return String::new();
    }
    let wanted = format!("{}.minisig", checksum_url.rsplit('/').next().unwrap_or(""));
    for asset in assets(data) {
        if asset.get("name").and_then(|n| n.as_str()) == Some(wanted.as_str()) {
            let link = link_of(asset);
            if link.to_lowercase().starts_with("https://") {
                return link;
            }
        }
    }
    String::new()
}

/// From GitHub's list of releases: the place of the newest one this channel takes (stable: full versions only; beta:
/// either). Drafts, releases without a tag and (when the list has the files) releases without their zip are skipped.
pub fn pick_release(releases: &Value, channel: &str) -> Option<usize> {
    let mut best: Option<(usize, Vec<u64>)> = None;
    for (i, item) in releases.as_array()?.iter().enumerate() {
        if !item.is_object() || truthy(item.get("draft")) || !truthy(item.get("tag_name")) {
            continue;
        }
        if item.get("assets").is_some() && find_assets(item) == (String::new(), String::new()) {
            continue;
        }
        let tag = py_str(&item["tag_name"]);
        if channel != "beta" && is_prerelease(&tag) {
            continue;
        }
        let key = version_key(&tag);
        if !key.is_empty() && best.as_ref().is_none_or(|(_, b)| key > *b) {
            best = Some((i, key));
        }
    }
    best.map(|(i, _)| i)
}

// ------------------------------------------------------------------------------------------------ checksums
pub fn sha256_of(path: &Path) -> std::io::Result<String> {
    let mut file = std::fs::File::open(path)?;
    let mut digest = Sha256::new();
    let mut block = vec![0u8; 1024 * 1024];
    loop {
        let n = file.read(&mut block)?;
        if n == 0 {
            break;
        }
        digest.update(&block[..n]);
    }
    Ok(digest
        .finalize()
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect())
}

/// Python's ``str.splitlines()``
pub fn py_splitlines(text: &str) -> Vec<&str> {
    let mut out = Vec::new();
    let mut start = 0;
    let mut chars = text.char_indices().peekable();
    while let Some((i, c)) = chars.next() {
        let breaks = matches!(
            c,
            '\n' | '\r'
                | '\u{0b}'
                | '\u{0c}'
                | '\u{1c}'
                | '\u{1d}'
                | '\u{1e}'
                | '\u{85}'
                | '\u{2028}'
                | '\u{2029}'
        );
        if breaks {
            out.push(&text[start..i]);
            let mut end = i + c.len_utf8();
            if c == '\r' {
                if let Some((j, '\n')) = chars.peek().copied() {
                    chars.next();
                    end = j + 1;
                }
            }
            start = end;
        }
    }
    if start < text.len() {
        out.push(&text[start..]);
    }
    out
}

/// The hash from a ``sha256sum`` file (``<hash>  <name>``), or a bare hash; "" when it cannot be trusted.
pub fn parse_checksum(text: &str, filename: &str) -> String {
    for line in py_splitlines(text) {
        let line = str::trim(line);
        let mut parts = line.splitn(2, is_space);
        let Some(first) = parts.next() else { continue };
        if first.len() != 64 || !first.chars().all(|c| c.is_ascii_hexdigit()) {
            continue;
        }
        if let Some(rest) = parts.next() {
            let rest = str::trim(rest);
            if !rest.is_empty() {
                let name = rest.trim_start_matches('*');
                let base = name.rsplit('/').next().unwrap_or("");
                if base != filename {
                    continue; // a line for another file
                }
            }
        }
        return first.to_lowercase();
    }
    String::new()
}

// ------------------------------------------------------------------------------------------------ signatures
#[derive(Clone)]
pub struct PublicKey {
    pub name: String,
    pub key_id: [u8; 8],
    pub key: [u8; 32],
}

fn b64(text: &str, size: usize, what: &str) -> Result<Vec<u8>, String> {
    let raw = base64::engine::general_purpose::STANDARD
        .decode(str::trim(text).as_bytes())
        .map_err(|_| format!("{what} is not valid base64"))?;
    if raw.len() != size {
        return Err(format!("{what} has the wrong length"));
    }
    Ok(raw)
}

pub fn parse_public_key(name: &str, text: &str) -> Result<PublicKey, String> {
    let raw = b64(text, 42, "the public key")?;
    if &raw[..2] != b"Ed" {
        return Err("the public key is not an Ed25519 minisign key".into());
    }
    let mut key_id = [0u8; 8];
    key_id.copy_from_slice(&raw[2..10]);
    let mut key = [0u8; 32];
    key.copy_from_slice(&raw[10..]);
    Ok(PublicKey {
        name: name.into(),
        key_id,
        key,
    })
}

pub fn sluice_keys() -> Vec<PublicKey> {
    PUBLIC_KEYS
        .iter()
        .filter_map(|(n, k)| parse_public_key(n, k).ok())
        .collect()
}

/// Check ``data`` against a ``.minisig`` file's text. Returns the name of the key that signed it, or what is wrong.
pub fn verify(data: &[u8], signature_file: &str, trusted: &[PublicKey]) -> Result<String, String> {
    let lines: Vec<&str> = py_splitlines(signature_file)
        .into_iter()
        .map(|l| l.trim_end_matches('\r'))
        .collect();
    if lines.len() < 4
        || !lines[0].starts_with("untrusted comment:")
        || !lines[2].starts_with("trusted comment: ")
    {
        return Err("the signature file is not in minisign's format".into());
    }
    let sig = b64(lines[1], 74, "the signature")?;
    let (algorithm, key_id, signature) = (&sig[..2], &sig[2..10], &sig[10..]);
    let message: Vec<u8> = match algorithm {
        b"ED" => Blake2b512::digest(data).to_vec(),
        b"Ed" => data.to_vec(),
        _ => return Err("the signature uses an algorithm Sluice does not know".into()),
    };
    let comment = &lines[2].as_bytes()["trusted comment: ".len()..];
    let global = b64(lines[3], 64, "the trusted comment's signature")?;
    for key in trusted {
        if key.key_id != key_id {
            continue;
        }
        let wrong = || {
            "the signature does not match: the file was changed or not signed by Sluice's key"
                .to_string()
        };
        let public = VerifyingKey::from_bytes(&key.key).map_err(|_| wrong())?;
        let first = Signature::from_slice(signature).map_err(|_| wrong())?;
        public
            .verify_strict(&message, &first)
            .map_err(|_| wrong())?;
        let mut signed = signature.to_vec();
        signed.extend_from_slice(comment);
        let second = Signature::from_slice(&global).map_err(|_| wrong())?;
        public
            .verify_strict(&signed, &second)
            .map_err(|_| wrong())?;
        return Ok(key.name.clone());
    }
    Err("the file was signed with a key Sluice does not know".into())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn versions_sort_as_people_mean_them() {
        assert!(is_newer("0.15.0-beta.15", "0.15.0-beta.14"));
        assert!(is_newer("0.15.0", "0.15.0-rc.1"));
        assert!(is_newer("0.15.0-rc.1", "0.15.0-beta.9"));
        assert!(!is_newer("nonsense", "0.1"));
        assert_eq!(version_key("v1.2"), vec![1, 2, 0, 0, 9, 0]);
        assert_eq!(version_key("0.13.0rc1"), vec![0, 13, 0, 0, 2, 1]);
        assert_eq!(parse_version("1.2.x"), vec![1, 2]);
        assert!(is_prerelease("0.13.0 - Beta . 3"));
        assert!(!is_prerelease("0.13.0"));
    }

    #[test]
    fn the_newest_release_with_its_files_is_picked() {
        let asset = |n: &str| json!({"name": n, "browser_download_url": format!("https://x/{n}")});
        let releases = json!([
            {"tag_name": "v0.2.0", "assets": [asset("sluice-v0.2.0.zip"), asset("sluice-v0.2.0.zip.sha256")]},
            {"tag_name": "v0.3.0-beta.1", "assets": [asset("sluice-v0.3.0-beta.1.zip"), asset("sluice-v0.3.0-beta.1.zip.sha256")]},
            {"tag_name": "v0.4.0", "assets": [asset("sluice-v0.4.0.zip")]},
            {"tag_name": "v0.9.0", "draft": true},
        ]);
        assert_eq!(pick_release(&releases, "stable"), Some(0));
        assert_eq!(pick_release(&releases, "beta"), Some(1));
        assert_eq!(
            find_signature(&releases[0], "https://x/sluice-v0.2.0.zip.sha256"),
            ""
        );
    }

    #[test]
    fn checksum_lines_are_read_for_the_right_file() {
        let h = "a".repeat(64);
        assert_eq!(
            parse_checksum(&format!("{h}  sluice.zip\n"), "sluice.zip"),
            h
        );
        assert_eq!(
            parse_checksum(&format!("{h} *dir/sluice.zip"), "sluice.zip"),
            h
        );
        assert_eq!(parse_checksum(&format!("{h}  other.zip"), "sluice.zip"), "");
        assert_eq!(parse_checksum(&h, "sluice.zip"), h);
        assert_eq!(py_splitlines("a\r\nb\rc\n"), vec!["a", "b", "c"]);
    }

    /// (0.16.0-beta.9) made with minisign 0.11 and a key used only for this: a good signature is accepted, and one changed
    /// file, comment, signature or key is not (only refusals were tested before)
    #[test]
    fn a_real_signature_is_accepted_and_a_changed_one_is_not() {
        let data = b"abc123  sluice-v9.9.9.zip\n";
        let key = parse_public_key(
            "test",
            "RWSf7D+T5q9zXrL8QH2tgIeCcD6ZPMbuUmqFnEXBFHdevFCJnPIpqEKX",
        )
        .unwrap();
        let sig = [
            "untrusted comment: signature from minisign secret key",
            "RUSf7D+T5q9zXgtYfa/Uiriz78n/M2Exs0ZFp6WmKW1bLfKG4mMqu0ajIqGx40/BAbFF9VVRIM+vhu0V1uSmRNZupL4vxjgYEAs=",
            "trusted comment: Sluice test",
            "HgdThs2dRCtG2VS9fb18WzNzwWvDodXq4ojxPl07Gf6SvWBbigkeE313NSzfw2t4PYEEt1vHyDBlB/Q8uWQeBA==",
        ];
        let text = |l: &[&str]| format!("{}\n", l.join("\n"));
        let trusted = [key.clone()];
        assert_eq!(verify(data, &text(&sig), &trusted), Ok("test".to_string()));
        assert!(verify(b"abc124  sluice-v9.9.9.zip\n", &text(&sig), &trusted).is_err());
        let mut other = sig;
        other[2] = "trusted comment: Sluice fake";
        assert!(verify(data, &text(&other), &trusted).is_err());
        let mut raw = base64::engine::general_purpose::STANDARD
            .decode(sig[1])
            .unwrap();
        raw[40] ^= 1;
        let changed = base64::engine::general_purpose::STANDARD.encode(&raw);
        other = sig;
        other[1] = &changed;
        assert!(verify(data, &text(&other), &trusted).is_err());
        // the same key number with another key, and Sluice's own keys, which did not sign it
        let mut wrong = key;
        wrong.key = sluice_keys()[0].key;
        assert!(verify(data, &text(&sig), &[wrong]).is_err());
        assert!(verify(data, &text(&sig), &sluice_keys()).is_err());
    }

    #[test]
    fn sluices_two_keys_are_read() {
        let keys = sluice_keys();
        assert_eq!(keys.len(), 2);
        assert_eq!(keys[0].name, "primary");
        let bad = "untrusted comment: x\nAAAA\ntrusted comment: y\nAAAA\n";
        assert!(verify(b"data", bad, &keys).is_err());
    }
}
