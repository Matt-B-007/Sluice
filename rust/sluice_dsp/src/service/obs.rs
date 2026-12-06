// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0-beta.15: talking to OBS, in the service: the WebSocket handshake and frames (RFC 6455) and the sign-in answer
//! obs-websocket 5 asks for. The password is only used to make that answer: it is never kept, logged or reported.

use base64::Engine as _;
use sha1::Sha1;
use sha2::{Digest, Sha256};

pub const WS_GUID: &str = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";
pub const OP_CONTINUE: u8 = 0x0;
pub const MAX_MESSAGE: u64 = 8 * 1024 * 1024;

fn b64(bytes: &[u8]) -> String {
    base64::engine::general_purpose::STANDARD.encode(bytes)
}

/// base64(sha256(base64(sha256(password + salt)) + challenge))
pub fn auth_string(password: &str, salt: &str, challenge: &str) -> String {
    let secret = b64(&Sha256::digest(format!("{password}{salt}").as_bytes()));
    b64(&Sha256::digest(format!("{secret}{challenge}").as_bytes()))
}

/// What the server must answer to this key in Sec-WebSocket-Accept.
pub fn accept_key(key: &str) -> String {
    b64(&Sha1::digest(format!("{key}{WS_GUID}").as_bytes()))
}

/// None when the server's answer upgrades the connection for this key, else what is wrong with it.
pub fn check_handshake(reply: &[u8], key: &str) -> Option<String> {
    let text: String = reply.iter().map(|b| *b as char).collect(); // (latin-1)
    let lines: Vec<&str> = text.split("\r\n").collect();
    let first = lines.first().copied().unwrap_or("");
    let parts: Vec<&str> = first.splitn(3, ' ').collect();
    if parts.len() < 2 || parts[1] != "101" {
        let shown: String = first.chars().take(60).collect();
        return Some(format!("not a WebSocket server ({shown})"));
    }
    let mut accept: Option<String> = None;
    for line in &lines[1..] {
        if let Some((name, value)) = line.split_once(':') {
            if super::pyrules::py_strip(name).to_lowercase() == "sec-websocket-accept" {
                accept = Some(super::pyrules::py_strip(value).to_string()); // (the last one counts, as in a dict)
            }
        }
    }
    if accept.as_deref() != Some(accept_key(key).as_str()) {
        return Some("the server's answer does not match".into());
    }
    None
}

/// One whole frame. A client's frames are masked with the four bytes given; a server's are not (an empty mask).
pub fn encode_frame(opcode: u8, payload: &[u8], mask: &[u8]) -> Vec<u8> {
    let mut out = vec![0x80 | (opcode & 0x0F)];
    let masked = if mask.is_empty() { 0 } else { 0x80 };
    let size = payload.len();
    if size < 126 {
        out.push(masked | size as u8);
    } else if size < 65536 {
        out.push(masked | 126);
        out.extend_from_slice(&(size as u16).to_be_bytes());
    } else {
        out.push(masked | 127);
        out.extend_from_slice(&(size as u64).to_be_bytes());
    }
    if mask.is_empty() {
        out.extend_from_slice(payload);
    } else {
        out.extend_from_slice(&mask[..4.min(mask.len())]);
        out.extend(
            payload
                .iter()
                .enumerate()
                .map(|(i, b)| b ^ mask[i % mask.len().min(4)]),
        );
    }
    out
}

/// Takes bytes as they arrive and gives whole messages: (opcode, payload). Pieces of one message are put together;
/// control frames (ping, pong, close) come out as they are.
#[derive(Default)]
pub struct FrameReader {
    buffer: Vec<u8>,
    parts: Vec<u8>,
    kind: u8,
    pub error: String,
}

impl FrameReader {
    fn take(&mut self) -> Option<(bool, u8, Vec<u8>)> {
        let data = &self.buffer;
        if data.len() < 2 {
            return None;
        }
        let fin = data[0] & 0x80 != 0;
        let opcode = data[0] & 0x0F;
        let masked = data[1] & 0x80 != 0;
        let mut size = (data[1] & 0x7F) as u64;
        let mut at = 2usize;
        if size == 126 {
            if data.len() < 4 {
                return None;
            }
            size = u16::from_be_bytes([data[2], data[3]]) as u64;
            at = 4;
        } else if size == 127 {
            if data.len() < 10 {
                return None;
            }
            let mut b = [0u8; 8];
            b.copy_from_slice(&data[2..10]);
            size = u64::from_be_bytes(b);
            at = 10;
        }
        if size > MAX_MESSAGE {
            self.error = "a message that is too large".into();
            return None;
        }
        let mut mask = [0u8; 4];
        if masked {
            if data.len() < at + 4 {
                return None;
            }
            mask.copy_from_slice(&data[at..at + 4]);
            at += 4;
        }
        let size = size as usize;
        if data.len() < at + size {
            return None;
        }
        let mut payload = data[at..at + size].to_vec();
        self.buffer.drain(..at + size);
        if masked {
            for (i, b) in payload.iter_mut().enumerate() {
                *b ^= mask[i % 4];
            }
        }
        Some((fin, opcode, payload))
    }

    pub fn feed(&mut self, data: &[u8]) -> Vec<(u8, Vec<u8>)> {
        self.buffer.extend_from_slice(data);
        let mut out = Vec::new();
        while self.error.is_empty() {
            let Some((fin, opcode, payload)) = self.take() else {
                break;
            };
            if opcode >= 0x8 {
                out.push((opcode, payload));
                continue;
            }
            if opcode != OP_CONTINUE {
                self.parts.clear();
                self.kind = opcode;
            }
            self.parts.extend_from_slice(&payload);
            if self.parts.len() as u64 > MAX_MESSAGE {
                self.error = "a message that is too large".into();
                break;
            }
            if fin {
                out.push((self.kind, std::mem::take(&mut self.parts)));
            }
        }
        out
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_rfc_example_key_and_frames() {
        assert_eq!(
            accept_key("dGhlIHNhbXBsZSBub25jZQ=="),
            "s3pPLMBiTxaQ9kYGzzhZRbK+xOo="
        );
        let frame = encode_frame(1, b"hello", &[1, 2, 3, 4]);
        let mut reader = FrameReader::default();
        let (a, b) = frame.split_at(3);
        assert!(reader.feed(a).is_empty());
        assert_eq!(reader.feed(b), vec![(1, b"hello".to_vec())]);
        let reply = format!(
            "HTTP/1.1 101 Switching\r\nSec-WebSocket-Accept: {}\r\n\r\n",
            accept_key("k")
        );
        assert_eq!(check_handshake(reply.as_bytes(), "k"), None);
        assert!(check_handshake(b"HTTP/1.1 200 OK\r\n", "k").is_some());
        assert_eq!(auth_string("pw", "salt", "chal").len(), 44);
    }
}
