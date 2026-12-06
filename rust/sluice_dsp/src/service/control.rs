// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0-beta.15: the control socket, in the service. Other programs (``sluice ctl``, a Stream Deck button) send one JSON
//! object per line and get one back.
//!
//! Only your own user can use it: the socket's file is yours alone (0600, in your private runtime folder), and for every
//! connection the system is asked who is at the other end (``SO_PEERCRED``); anyone else is hung up on before a byte is
//! read. The listening and the reading happen on the service's own threads; the window only answers requests. It learns
//! of them through a pipe it watches (no polling), takes them with ``take``, and answers with ``reply``.

use serde_json::Value;
use std::collections::{HashMap, VecDeque};
use std::io::{ErrorKind, Read, Write};
use std::os::fd::{AsRawFd, RawFd};
use std::os::unix::fs::{FileTypeExt, PermissionsExt};
use std::os::unix::net::{UnixListener, UnixStream};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Mutex, MutexGuard};
use std::thread::JoinHandle;
use std::time::Duration;

pub const MAX_REQUEST: usize = 64 * 1024;
pub const MAX_WATCHERS: usize = 8;
pub const WATCH_MS: u64 = 100;
/// How long a connection may take to send its request (a watcher, once watching, has no limit).
const READ_TIMEOUT: Duration = Duration::from_secs(60);
/// At most this many connections at once (each has a thread while it sends its request).
const MAX_OPEN: usize = 64;

/// What happened, for the window: ``("request", id, text)``, ``("refused", uid, "")``, ``("watch", id, "")``,
/// ``("unwatch", id, "")``, ``("error", 0, message)``.
pub type Event = (String, u64, String);

fn locked<T>(m: &Mutex<T>) -> MutexGuard<'_, T> {
    m.lock().unwrap_or_else(|p| p.into_inner())
}

/// The user id of the program at the other end of a local socket, or None when the system cannot say.
pub fn peer_uid(fd: RawFd) -> Option<u32> {
    if fd < 0 {
        return None;
    }
    let mut cred = libc::ucred {
        pid: 0,
        uid: 0,
        gid: 0,
    };
    let mut len = std::mem::size_of::<libc::ucred>() as libc::socklen_t;
    let rc = unsafe {
        libc::getsockopt(
            fd,
            libc::SOL_SOCKET,
            libc::SO_PEERCRED,
            &mut cred as *mut libc::ucred as *mut libc::c_void,
            &mut len,
        )
    };
    if rc == 0 && len as usize == std::mem::size_of::<libc::ucred>() {
        Some(cred.uid)
    } else {
        None
    }
}

struct Shared {
    events: Mutex<VecDeque<Event>>,
    open: Mutex<HashMap<u64, UnixStream>>,
    watchers: Mutex<Vec<u64>>,
    stop: AtomicBool,
    next_id: AtomicU64,
    notify_w: RawFd,
    my_uid: u32,
    pretend_uid: Mutex<Option<u32>>,
}

impl Shared {
    fn tell(&self, event: Event) {
        locked(&self.events).push_back(event);
        let byte = [1u8];
        unsafe {
            libc::write(self.notify_w, byte.as_ptr() as *const libc::c_void, 1);
        }
    }

    fn hang_up(&self, id: u64) {
        if let Some(stream) = locked(&self.open).remove(&id) {
            let _ = stream.shutdown(std::net::Shutdown::Both);
        }
        let mut watchers = locked(&self.watchers);
        if let Some(i) = watchers.iter().position(|w| *w == id) {
            watchers.remove(i);
            drop(watchers);
            self.tell(("unwatch".into(), id, String::new()));
        }
    }
}

fn answer(stream: &mut UnixStream, text: &str) {
    let _ = stream.write_all(text.as_bytes());
    let _ = stream.write_all(b"\n");
    let _ = stream.flush();
}

fn refuse(stream: &mut UnixStream, message: &str) {
    answer(
        stream,
        &serde_json::json!({"ok": false, "error": message}).to_string(),
    );
    // Say no more, then read what the program is still sending (a little, briefly) before hanging up: closing with
    // unread bytes would reset the connection, and the answer would be lost on the way.
    let _ = stream.shutdown(std::net::Shutdown::Write);
    let _ = stream.set_read_timeout(Some(Duration::from_millis(500)));
    let mut sink = [0u8; 8192];
    let mut left: usize = 4 * 1024 * 1024;
    while left > 0 {
        match stream.read(&mut sink) {
            Ok(0) | Err(_) => break,
            Ok(n) => left = left.saturating_sub(n),
        }
    }
    let _ = stream.shutdown(std::net::Shutdown::Both);
}

/// One connection: read its line, then pass it on (or, for "watch", keep it until it closes).
fn serve(shared: Arc<Shared>, id: u64, mut stream: UnixStream) {
    let _ = stream.set_read_timeout(Some(READ_TIMEOUT));
    let mut buffer: Vec<u8> = Vec::new();
    let mut chunk = [0u8; 4096];
    let line = loop {
        if let Some(at) = buffer.iter().position(|b| *b == b'\n') {
            break buffer[..at].to_vec();
        }
        if buffer.len() > MAX_REQUEST {
            refuse(&mut stream, "request too large");
            shared.hang_up(id);
            return;
        }
        match stream.read(&mut chunk) {
            Ok(0) | Err(_) => {
                shared.hang_up(id);
                return;
            }
            Ok(n) => buffer.extend_from_slice(&chunk[..n]),
        }
    };
    if buffer.len() > MAX_REQUEST {
        refuse(&mut stream, "request too large");
        shared.hang_up(id);
        return;
    }
    let parsed: Option<Value> = std::str::from_utf8(&line)
        .ok()
        .and_then(|t| serde_json::from_str(t).ok());
    let Some(request) = parsed else {
        refuse(&mut stream, "that is not valid JSON");
        shared.hang_up(id);
        return;
    };
    if request.get("cmd").and_then(|c| c.as_str()) == Some("watch") {
        {
            let mut watchers = locked(&shared.watchers);
            if watchers.len() >= MAX_WATCHERS {
                drop(watchers);
                refuse(&mut stream, "too many programs are watching the meters");
                shared.hang_up(id);
                return;
            }
            answer(
                &mut stream,
                &serde_json::json!({"ok": true, "watching": true, "interval_ms": WATCH_MS})
                    .to_string(),
            );
            watchers.push(id);
        }
        shared.tell(("watch".into(), id, String::new()));
        let _ = stream.set_read_timeout(None);
        loop {
            match stream.read(&mut chunk) {
                Ok(0) => break,
                Ok(_) => continue, // (a watcher has nothing more to say; anything it sends is ignored)
                Err(e) if e.kind() == ErrorKind::Interrupted => continue,
                Err(_) => break,
            }
        }
        shared.hang_up(id);
        return;
    }
    // ordinary requests are answered by the window (``reply``); the connection stays open until then
    shared.tell((
        "request".into(),
        id,
        String::from_utf8_lossy(&line).into_owned(),
    ));
}

pub struct Listener {
    shared: Arc<Shared>,
    listener_fd: RawFd,
    notify_r: RawFd,
    path: PathBuf,
    thread: Option<JoinHandle<()>>,
}

impl Listener {
    pub fn open(path: &Path) -> std::io::Result<Listener> {
        if let Ok(meta) = std::fs::symlink_metadata(path) {
            if meta.file_type().is_socket() {
                std::fs::remove_file(path)?; // a stale socket from a crash (Sluice runs once per user)
            } else {
                return Err(std::io::Error::new(
                    ErrorKind::AlreadyExists,
                    format!("{} is not a socket", path.display()),
                ));
            }
        }
        let listener = UnixListener::bind(path)?;
        std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600))?;
        let mut fds = [0 as RawFd; 2];
        if unsafe { libc::pipe2(fds.as_mut_ptr(), libc::O_CLOEXEC | libc::O_NONBLOCK) } != 0 {
            return Err(std::io::Error::last_os_error());
        }
        let shared = Arc::new(Shared {
            events: Mutex::new(VecDeque::new()),
            open: Mutex::new(HashMap::new()),
            watchers: Mutex::new(Vec::new()),
            stop: AtomicBool::new(false),
            next_id: AtomicU64::new(1),
            notify_w: fds[1],
            my_uid: unsafe { libc::getuid() },
            pretend_uid: Mutex::new(None),
        });
        let listener_fd = listener.as_raw_fd();
        let s = shared.clone();
        let thread = std::thread::Builder::new()
            .name("sluice-control".into())
            .spawn(move || {
                for incoming in listener.incoming() {
                    if s.stop.load(Ordering::SeqCst) {
                        break;
                    }
                    let Ok(mut stream) = incoming else {
                        if s.stop.load(Ordering::SeqCst) {
                            break;
                        }
                        std::thread::sleep(Duration::from_millis(20)); // (out of descriptors: wait a moment)
                        continue;
                    };
                    let real = peer_uid(stream.as_raw_fd());
                    let uid = locked(&s.pretend_uid).or(real);
                    if uid.is_some_and(|u| u != s.my_uid) {
                        let _ = stream.shutdown(std::net::Shutdown::Both);
                        s.tell(("refused".into(), uid.unwrap_or(0) as u64, String::new()));
                        continue;
                    }
                    if locked(&s.open).len() >= MAX_OPEN {
                        refuse(&mut stream, "too many connections");
                        continue;
                    }
                    let id = s.next_id.fetch_add(1, Ordering::SeqCst);
                    let Ok(copy) = stream.try_clone() else {
                        continue;
                    };
                    locked(&s.open).insert(id, copy);
                    let s2 = s.clone();
                    if std::thread::Builder::new()
                        .name("sluice-control-c".into())
                        .spawn(move || serve(s2, id, stream))
                        .is_err()
                    {
                        s.hang_up(id);
                    }
                }
            })?;
        Ok(Listener {
            shared,
            listener_fd,
            notify_r: fds[0],
            path: path.to_path_buf(),
            thread: Some(thread),
        })
    }

    /// The pipe's end to watch: readable whenever there is something to ``take``.
    pub fn notify_fd(&self) -> RawFd {
        self.notify_r
    }

    pub fn take(&self) -> Vec<Event> {
        let mut drain = [0u8; 256];
        while unsafe {
            libc::read(
                self.notify_r,
                drain.as_mut_ptr() as *mut libc::c_void,
                drain.len(),
            )
        } > 0
        {}
        locked(&self.shared.events).drain(..).collect()
    }

    /// Answer a request and hang up (as before: one request per connection).
    pub fn reply(&self, id: u64, text: &str) -> bool {
        let stream = locked(&self.shared.open).remove(&id);
        match stream {
            Some(mut stream) => {
                answer(&mut stream, text);
                let _ = stream.shutdown(std::net::Shutdown::Both);
                true
            }
            None => false,
        }
    }

    /// Send a line to every watcher; one that cannot take it is hung up on.
    pub fn push_watch(&self, line: &str) -> usize {
        let ids: Vec<u64> = locked(&self.shared.watchers).clone();
        let mut gone = Vec::new();
        {
            let open = locked(&self.shared.open);
            for id in &ids {
                match open.get(id) {
                    Some(stream) => {
                        let mut s: &UnixStream = stream;
                        let _ = s.set_write_timeout(Some(Duration::from_millis(200)));
                        if s.write_all(line.as_bytes())
                            .and_then(|_| s.write_all(b"\n"))
                            .is_err()
                        {
                            gone.push(*id);
                        }
                    }
                    None => gone.push(*id),
                }
            }
        }
        for id in &gone {
            self.shared.hang_up(*id);
        }
        ids.len() - gone.len()
    }

    pub fn open_ids(&self) -> Vec<u64> {
        let mut ids: Vec<u64> = locked(&self.shared.open).keys().copied().collect();
        ids.sort();
        ids
    }

    pub fn watcher_ids(&self) -> Vec<u64> {
        locked(&self.shared.watchers).clone()
    }

    /// For the tests: treat every new connection as coming from this user (None: ask the system, as always).
    pub fn pretend_peer_uid(&self, uid: Option<u32>) {
        *locked(&self.shared.pretend_uid) = uid;
    }

    pub fn close(&mut self) {
        if self.thread.is_none() {
            return;
        }
        self.shared.stop.store(true, Ordering::SeqCst);
        unsafe {
            libc::shutdown(self.listener_fd, libc::SHUT_RDWR); // wakes the thread waiting in accept
        }
        let _ = UnixStream::connect(&self.path); // (and this, where shutdown does not)
        if let Some(t) = self.thread.take() {
            let _ = t.join();
        }
        let ids: Vec<u64> = locked(&self.shared.open).keys().copied().collect();
        for id in ids {
            self.shared.hang_up(id);
        }
        locked(&self.shared.watchers).clear();
        let _ = std::fs::remove_file(&self.path);
        unsafe {
            libc::close(self.notify_r);
            libc::close(self.shared.notify_w);
        }
    }
}

impl Drop for Listener {
    fn drop(&mut self) {
        self.close();
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::BufRead;

    fn wait_for(listener: &Listener, kind: &str) -> Event {
        for _ in 0..200 {
            if let Some(e) = listener.take().into_iter().find(|e| e.0 == kind) {
                return e;
            }
            std::thread::sleep(Duration::from_millis(10));
        }
        panic!("no {kind} event");
    }

    #[test]
    fn a_request_is_passed_on_and_answered() {
        let path =
            std::env::temp_dir().join(format!("sluice-control-test-{}.sock", std::process::id()));
        let mut listener = Listener::open(&path).unwrap();
        assert_eq!(
            std::fs::metadata(&path).unwrap().permissions().mode() & 0o777,
            0o600
        );
        let client = std::thread::spawn({
            let path = path.clone();
            move || {
                let mut s = UnixStream::connect(&path).unwrap();
                s.write_all(b"{\"cmd\": \"status\"}\n").unwrap();
                let mut line = String::new();
                std::io::BufReader::new(s).read_line(&mut line).unwrap();
                line
            }
        });
        let (_, id, text) = wait_for(&listener, "request");
        assert!(text.contains("status"));
        assert!(listener.reply(id, "{\"ok\": true}"));
        assert_eq!(client.join().unwrap().trim(), "{\"ok\": true}");
        // another user is hung up on
        listener.pretend_peer_uid(Some(unsafe { libc::getuid() } + 1));
        let mut s = UnixStream::connect(&path).unwrap();
        let _ = s.write_all(b"{\"cmd\": \"status\"}\n");
        let mut buf = Vec::new();
        let _ = s.read_to_end(&mut buf);
        assert!(buf.is_empty());
        wait_for(&listener, "refused");
        listener.close();
        assert!(!path.exists());
    }
}
