// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0-beta.15: small helpers that read JSON values the way Sluice's Python did (``isinstance`` checks, ``str.strip``,
//! ``re.match`` with ``$``), so a setting read by the service comes out exactly as it did before.

use serde_json::Value;

/// ``isinstance(v, int) and not isinstance(v, bool)``
pub fn is_int(v: &Value) -> bool {
    matches!(v, Value::Number(n) if n.is_i64() || n.is_u64())
}

/// ``isinstance(v, (int, float)) and not isinstance(v, bool)``
pub fn is_number(v: &Value) -> bool {
    matches!(v, Value::Number(_))
}

/// ``isinstance(v, (int, float))`` (a bool counts: it is an int in Python)
pub fn is_number_or_bool(v: &Value) -> bool {
    matches!(v, Value::Number(_) | Value::Bool(_))
}

/// ``float(v)`` for a number or a bool
pub fn as_f64(v: &Value) -> Option<f64> {
    match v {
        Value::Number(n) => n.as_f64(),
        Value::Bool(b) => Some(if *b { 1.0 } else { 0.0 }),
        _ => None,
    }
}

/// An integer value (a bool counts as 0 or 1, as ``isinstance(v, int)`` does)
pub fn as_int_or_bool(v: &Value) -> Option<i64> {
    match v {
        Value::Number(n) => n.as_i64(),
        Value::Bool(b) => Some(*b as i64),
        _ => None,
    }
}

pub fn is_true(v: Option<&Value>) -> bool {
    matches!(v, Some(Value::Bool(true)))
}

pub fn is_false(v: Option<&Value>) -> bool {
    matches!(v, Some(Value::Bool(false)))
}

/// ``str.isspace`` for one character
pub fn py_isspace(c: char) -> bool {
    matches!(
        c,
        '\t' | '\n'
            | '\u{0b}'
            | '\u{0c}'
            | '\r'
            | '\u{1c}'..='\u{1f}'
            | ' '
            | '\u{85}'
            | '\u{a0}'
            | '\u{1680}'
            | '\u{2000}'..='\u{200a}'
            | '\u{2028}'
            | '\u{2029}'
            | '\u{202f}'
            | '\u{205f}'
            | '\u{3000}'
    )
}

/// ``str.strip()``
pub fn py_strip(s: &str) -> &str {
    s.trim_matches(py_isspace)
}

/// ``len(s)`` (code points)
pub fn py_len(s: &str) -> usize {
    s.chars().count()
}

/// ``s[:n]`` (code points)
pub fn py_head(s: &str, n: usize) -> String {
    s.chars().take(n).collect()
}

/// ``re.match("^[...]{lo,hi}$", s)``: every character allowed, a length in range, and (as Python's ``$``) one newline
/// allowed at the very end.
pub fn py_fullmatch(s: &str, allowed: impl Fn(char) -> bool, lo: usize, hi: usize) -> bool {
    let body = s.strip_suffix('\n').unwrap_or(s);
    let n = py_len(body);
    n >= lo && n <= hi && body.chars().all(allowed)
}

/// ``float(text)`` for a string, as Python reads one (spaces around, ``_`` between digits, inf and nan)
pub fn py_float_text(text: &str) -> Option<f64> {
    let t = py_strip(text);
    if t.is_empty() {
        return None;
    }
    let cleaned: String = if t.contains('_') {
        let chars: Vec<char> = t.chars().collect();
        for (i, c) in chars.iter().enumerate() {
            if *c == '_' {
                let before = i > 0 && chars[i - 1].is_ascii_digit();
                let after = i + 1 < chars.len() && chars[i + 1].is_ascii_digit();
                if !(before && after) {
                    return None;
                }
            }
        }
        t.chars().filter(|c| *c != '_').collect()
    } else {
        t.to_string()
    };
    let lower = cleaned.to_ascii_lowercase();
    let unsigned = lower.trim_start_matches(['+', '-']);
    if unsigned.len() + 1 < lower.len() {
        return None; // (two signs)
    }
    if unsigned
        .chars()
        .any(|c| !(c.is_ascii_digit() || matches!(c, '.' | 'e' | '+' | '-')))
        && !matches!(unsigned, "inf" | "infinity" | "nan")
    {
        return None;
    }
    lower.parse::<f64>().ok()
}

/// A string value, or None
pub fn text(v: Option<&Value>) -> Option<&str> {
    match v {
        Some(Value::String(s)) => Some(s.as_str()),
        _ => None,
    }
}

/// ``value in (...)`` for a tuple of strings
pub fn one_of<'a>(v: Option<&'a Value>, choices: &[String]) -> Option<&'a str> {
    match v {
        Some(Value::String(s)) if choices.iter().any(|c| c == s) => Some(s.as_str()),
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn strip_and_match_follow_python() {
        assert_eq!(py_strip("\u{1c} a b \u{3000}"), "a b");
        assert!(py_fullmatch("abc\n", |c| c.is_ascii_lowercase(), 1, 24));
        assert!(!py_fullmatch("abc\n\n", |c| c.is_ascii_lowercase(), 1, 24));
        assert!(!py_fullmatch("", |c| c.is_ascii_lowercase(), 1, 24));
        assert_eq!(py_float_text(" 0.5 "), Some(0.5));
        assert_eq!(py_float_text("1_0"), Some(10.0));
        assert_eq!(py_float_text("_1"), None);
        assert_eq!(py_float_text("abc"), None);
        assert!(py_float_text("-inf").unwrap().is_infinite());
    }
}
