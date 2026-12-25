// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0-beta.15: the bug report's clean-up, in the service. Your user name, computer name, home folder, serial numbers,
//! network and Bluetooth addresses, Steam account ids and anything that looks like a password or a token are replaced
//! with placeholders (~ <user> <host> <serial> <ip> <mac> <steamid> <secret>) before a report is shown, saved or sent.
//!
//! The same rules, in the same order, as Sluice's Python had. (Python's ``\s`` also takes the four separator characters
//! \x1c to \x1f; the patterns here say so, so both read a text alike.)

use fancy_regex::{Captures, Regex};
use std::net::Ipv6Addr;
use std::sync::OnceLock;

struct Patterns {
    windows_home: Regex,
    user_line: Regex,
    host_line: Regex,
    cookie_line: Regex,
    serial: Regex,
    kernel_host: Regex,
    run_user: Regex,
    home: Regex,
    usb_serial: Regex,
    mac: Regex,
    ipv4: Regex,
    ipv6: Regex,
    steam: Regex,
    github: Regex,
    secret: Regex,
    authorization: Regex,
}

/// ``\s`` as Python means it
const S: &str = r"[\s\x1c-\x1f]";
const NS: &str = r"[^\s\x1c-\x1f]";

fn re(pattern: &str) -> Regex {
    let p = pattern
        .replace(r"\S", "\u{0}")
        .replace(r"\s", S)
        .replace('\u{0}', NS);
    Regex::new(&p).unwrap_or_else(|e| panic!("bad pattern {pattern}: {e}"))
}

fn patterns() -> &'static Patterns {
    static P: OnceLock<Patterns> = OnceLock::new();
    P.get_or_init(|| Patterns {
        windows_home: Regex::new(r"(?i)\b[A-Z]:\\(?:home|users)\\[^\\\s\x1c-\x1f]+").unwrap(),
        user_line: re(r"(?m)^(\s*User Name:\s*).+$"),
        host_line: re(r"(?m)^(\s*Host Name:\s*).+$"),
        cookie_line: re(r"(?m)^(\s*Cookie:\s*).+$"),
        serial: re(r"(SerialNumber:\s*)\S+"),
        kernel_host: re(r"(?m)^(\d{4}-\d\d-\d\dT[\d:.+-]+\s+)\S+(\s+kernel:)"),
        run_user: re(r"/run/user/\d+"),
        home: Regex::new(r"/(?:home|Users)/[^/\s\x1c-\x1f]+").unwrap(),
        usb_serial: re(r"(usb-[A-Za-z0-9]+(?:_[A-Za-z0-9]+)*?)_([A-Z0-9]{8,})(-\d+)"),
        mac: re(r"(?i)\b(?:[0-9a-f]{2}[:_]){5}[0-9a-f]{2}\b"),
        ipv4: re(r"(?<![\w.=-])((?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3})(?![\w.])"),
        ipv6: re(r"(?<![\w:])[0-9A-Fa-f]{0,4}(?::[0-9A-Fa-f]{0,4}){2,7}(?![\w:])"),
        steam: re(r"\b7656119\d{10}\b"),
        github: re(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
        secret: Regex::new(
            r#"(?i)(?<![a-z0-9])((?:api[_-]?key|access[_-]?token|auth[_-]?token|token|secret|password|passwd)["']?[\s\x1c-\x1f]*[=:][\s\x1c-\x1f]*["']?)(?!<secret>)[^\s\x1c-\x1f"',;]+"#,
        )
        .unwrap(),
        authorization: re(r"(?i)(Authorization:\s*(?:Bearer|token)\s+)\S+"),
    })
}

fn sub(pattern: &Regex, text: &str, with: &str) -> String {
    pattern.replace_all(text, with).into_owned()
}

fn ip_or_version(caps: &Captures) -> String {
    let text = caps.get(1).map(|m| m.as_str()).unwrap_or("");
    let first: u32 = text
        .split('.')
        .next()
        .and_then(|n| n.parse().ok())
        .unwrap_or(0);
    if first == 0 || text.starts_with("127.") || text == "255.255.255.255" {
        text.to_string()
    } else {
        "<ip>".to_string()
    }
}

fn ipv6_or_not(caps: &Captures) -> String {
    let text = caps.get(0).map(|m| m.as_str()).unwrap_or("");
    if !text.chars().any(|c| c.is_ascii_digit()) {
        return text.to_string(); // "a::b" in a program's text is not an address
    }
    match text.parse::<Ipv6Addr>() {
        Ok(a) if !(a.is_loopback() || a.is_unspecified()) => "<ip>".to_string(),
        _ => text.to_string(),
    }
}

/// Replace details that identify a person or a machine. ``home``, ``user`` and ``host`` are this computer's.
pub fn anonymize(text: &str, home: &str, user: &str, host: &str) -> String {
    let p = patterns();
    let home = home.trim_end_matches('/');
    let mut t = if !home.is_empty() && home != "/" {
        text.replace(home, "~")
    } else {
        text.to_string()
    };
    t = sub(&p.windows_home, &t, "~");
    t = sub(&p.user_line, &t, "${1}<user>");
    t = sub(&p.host_line, &t, "${1}<host>");
    t = sub(&p.cookie_line, &t, "${1}<cookie>");
    t = sub(&p.serial, &t, "${1}<serial>");
    let short_host = if host.is_empty() {
        ""
    } else {
        host.split('.').next().unwrap_or("")
    };
    for (word, placeholder) in [(user, "<user>"), (host, "<host>"), (short_host, "<host>")] {
        let lower = word.to_lowercase();
        if !word.is_empty()
            && word.chars().count() >= 3
            && !["root", "localhost", "user", "host"].contains(&lower.as_str())
        {
            let pattern = format!(
                r"(?i)(?<![A-Za-z0-9]){}(?![A-Za-z0-9])",
                fancy_regex::escape(word)
            );
            if let Ok(r) = Regex::new(&pattern) {
                t = r
                    .replace_all(&t, fancy_regex::NoExpand(placeholder))
                    .into_owned();
            }
        }
    }
    t = sub(&p.kernel_host, &t, "${1}<host>${2}");
    t = sub(&p.run_user, &t, "/run/user/<uid>");
    t = sub(&p.home, &t, "~");
    t = sub(&p.usb_serial, &t, "${1}_<serial>${3}");
    t = sub(&p.mac, &t, "<mac>");
    t = p
        .ipv4
        .replace_all(&t, |c: &Captures| ip_or_version(c))
        .into_owned();
    t = p
        .ipv6
        .replace_all(&t, |c: &Captures| ipv6_or_not(c))
        .into_owned();
    t = sub(&p.steam, &t, "<steamid>");
    t = sub(&p.github, &t, "<secret>");
    t = sub(&p.secret, &t, "${1}<secret>");
    t = sub(&p.authorization, &t, "${1}<secret>");
    t
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn identifying_details_are_replaced() {
        let text = "home /home/alice/x\nUser Name: alice\nHost Name: box\nalsa_input.usb-Elgato_Wave_ABCD1234EF-00.x\n\
                    addr 192.168.1.20 version 0.11.0.1 loop 127.0.0.1 mac aa:bb:cc:dd:ee:ff\n\
                    fe80::1:2 time 19:02:00 steam 76561198000000000 token=abcdef123 ghp_abcdefghijklmnopqrstuvwx\n\
                    /run/user/1000/pulse ALICE said hi; malice stays\n";
        let out = anonymize(text, "/home/alice", "alice", "box.lan");
        // (0.16.0-beta.14: short ones too, and as JSON writes them)
        let short = anonymize(
            "password=abc token: xy1 {\"server_password\": \"q1\"}",
            "",
            "",
            "",
        );
        assert_eq!(
            short,
            "password=<secret> token: <secret> {\"server_password\": \"<secret>\"}"
        );
        assert!(out.contains("home ~/x"));
        assert!(out.contains("User Name: <user>"));
        assert!(out.contains("Host Name: <host>"));
        assert!(out.contains("usb-Elgato_Wave_<serial>-00"));
        assert!(out.contains("addr <ip> version 0.11.0.1 loop 127.0.0.1 mac <mac>"));
        assert!(out.contains("<ip> time 19:02:00 steam <steamid> token=<secret> <secret>"));
        assert!(out.contains("/run/user/<uid>/pulse <user> said hi; malice stays"));
    }
}
