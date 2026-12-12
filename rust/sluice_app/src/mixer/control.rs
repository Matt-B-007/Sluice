// SPDX-License-Identifier: GPL-3.0-or-later
//! The control socket, MIDI controllers and the pulse that tells the window when there is something to do.
//! (A part of mixer.rs, in a file of its own since 0.15.0-beta.22.)

use super::*;

/// The pulse has asked the window to answer the control socket and has not been answered yet.
pub(super) static CONTROL_QUEUED: std::sync::atomic::AtomicBool =
    std::sync::atomic::AtomicBool::new(false);

pub(super) static PULSE_STARTED: std::sync::atomic::AtomicBool =
    std::sync::atomic::AtomicBool::new(false);

/// The window used to ask, on timers, 20 times a second whether the control socket had a request, 5 times whether to quit
/// and twice whether the updater had news, even in the tray. This thread watches for those instead and wakes the window only
/// when there is something to do (0.15.0-beta.22). It waits on the control socket itself; it asks the window every 50 ms
/// only while a program watches the meters or a MIDI controller is plugged in, and otherwise once a second (to notice a
/// controller plugged in).
pub(super) fn pulse(qt: cxx_qt::CxxQtThread<qobject::Mixer>) {
    use std::sync::atomic::Ordering::Relaxed;
    let mut news = UPDATE_NEWS.load(Relaxed);
    let mut last_poll = std::time::Instant::now();
    // (for tools/test-window-pipewire.sh, 0.15.0-beta.23: SLUICE_TEST_REPORT=<file> writes the bug report there, made as
    // Help › Report a problem makes it, once, eight seconds after the window starts)
    let mut test_report = std::env::var("SLUICE_TEST_REPORT")
        .ok()
        .filter(|p| !p.is_empty());
    let started = std::time::Instant::now();
    loop {
        if started.elapsed() >= std::time::Duration::from_secs(8) {
            if let Some(path) = test_report.take() {
                let _ = qt.queue(move |m| {
                    let _ = std::fs::write(&path, String::from(&m.report_text()));
                });
            }
        }
        let fd = LISTENER
            .lock()
            .ok()
            .and_then(|l| l.as_ref().map(|l| l.notify_fd()));
        let mut readable = false;
        if let Some(fd) = fd {
            let mut p = libc::pollfd {
                fd,
                events: libc::POLLIN,
                revents: 0,
            };
            // SAFETY: one pollfd that lives for the call; the descriptor is the listener's own pipe
            readable = unsafe { libc::poll(&mut p, 1, 50) } > 0 && p.revents & libc::POLLIN != 0;
        } else {
            std::thread::sleep(std::time::Duration::from_millis(50));
        }
        if QUIT.load(Relaxed) {
            let _ = qt.queue(|mut m| m.as_mut().quit_asked());
            return;
        }
        let busy = LISTENER
            .lock()
            .ok()
            .is_some_and(|l| l.as_ref().is_some_and(|l| !l.watcher_ids().is_empty()))
            || MIDI
                .try_lock()
                .ok()
                .is_some_and(|m| m.as_ref().is_some_and(|h| h.inputs() > 0));
        let due = readable || busy || last_poll.elapsed() >= std::time::Duration::from_secs(1);
        if due && !CONTROL_QUEUED.swap(true, Relaxed) {
            last_poll = std::time::Instant::now();
            let sent = qt.queue(|mut m| {
                CONTROL_QUEUED.store(false, Relaxed);
                let asked = m.as_mut().poll_control();
                if !asked.is_empty() {
                    m.as_mut().control_asked(asked);
                }
            });
            if sent.is_err() {
                return; // (the window is gone)
            }
        }
        let now = UPDATE_NEWS.load(Relaxed);
        if now != news {
            news = now;
            if qt.queue(|mut m| m.as_mut().update_changed()).is_err() {
                return;
            }
        }
    }
}

pub(super) static WATCH_AT: std::sync::Mutex<Option<std::time::Instant>> =
    std::sync::Mutex::new(None);

/// The live levels for the control socket, 0 to 1: "ch:<channel>:<mix>" after effects and fader, "mix:<mix>" at each output.
pub(super) fn meters() -> Value {
    let mut out = serde_json::Map::new();
    let Ok(engine) = ENGINE.lock() else {
        return Value::Object(out);
    };
    let Some(e) = engine.as_ref() else {
        return Value::Object(out);
    };
    let l = e.live();
    let lin = |db: f64| {
        if db <= -90.0 {
            0.0
        } else {
            ((10f64.powf(db / 20.0)).min(1.0) * 1000.0).round() / 1000.0
        }
    };
    for (id, (out_db, _)) in &l.channels {
        for mix in ["monitor", "stream"] {
            out.insert(format!("ch:{id}:{mix}"), serde_json::json!(lin(*out_db)));
        }
    }
    for (id, db) in &l.mixes {
        out.insert(format!("mix:{id}"), serde_json::json!(lin(*db)));
    }
    Value::Object(out)
}

impl qobject::Mixer {
    pub fn poll_control(mut self: Pin<&mut Self>) -> QString {
        use std::sync::atomic::Ordering::Relaxed;
        // MIDI controllers first: each moved control is a request, answered as the socket's are
        let midi_requests = MIDI
            .lock()
            .ok()
            .map(|mut m| {
                let hub = m.get_or_insert_with(crate::midi::Hub::new);
                hub.poll()
            })
            .unwrap_or_default();
        let mut midi_changed = false;
        for request in midi_requests {
            let mut switches = crate::control::Switches {
                mic_muted: MIC_MUTED.load(Relaxed),
                hear_broadcast: HEAR_BROADCAST.load(Relaxed),
            };
            let answer = {
                let mut this = self.as_mut().rust_mut();
                crate::control::handle(&mut this.data, &mut switches, &request, &meters)
            };
            MIC_MUTED.store(switches.mic_muted, Relaxed);
            HEAR_BROADCAST.store(switches.hear_broadcast, Relaxed);
            midi_changed |= answer.changed;
        }
        if midi_changed {
            self.as_mut().publish(true);
        }
        let Ok(guard) = LISTENER.lock() else {
            return QString::default();
        };
        let Some(listener) = guard.as_ref() else {
            return QString::default();
        };
        let mut asked = Vec::new();
        let mut changed = false;
        for (kind, id, text) in listener.take() {
            match kind.as_str() {
                "request" => {
                    let request: Value = serde_json::from_str(&text).unwrap_or(Value::Null);
                    let mut switches = crate::control::Switches {
                        mic_muted: MIC_MUTED.load(Relaxed),
                        hear_broadcast: HEAR_BROADCAST.load(Relaxed),
                    };
                    let answer = {
                        let mut this = self.as_mut().rust_mut();
                        crate::control::handle(&mut this.data, &mut switches, &request, &meters)
                    };
                    MIC_MUTED.store(switches.mic_muted, Relaxed);
                    HEAR_BROADCAST.store(switches.hear_broadcast, Relaxed);
                    listener.reply(id, &answer.reply.to_string());
                    changed |= answer.changed;
                    if let Some(cmd @ ("show" | "on-air")) =
                        request.get("cmd").and_then(Value::as_str)
                    {
                        asked.push(cmd.to_string());
                    }
                }
                "refused" => {
                    crate::note!("sluice: control socket: refused a connection from user id {id}")
                }
                _ => {}
            }
        }
        if !listener.watcher_ids().is_empty() {
            let now = std::time::Instant::now();
            let due = WATCH_AT.lock().map(|mut at| {
                let due = at
                    .map(|t| now.duration_since(t).as_millis() >= 100)
                    .unwrap_or(true);
                if due {
                    *at = Some(now);
                }
                due
            });
            if due.unwrap_or(false) {
                let line =
                    serde_json::json!({"meters": meters(), "mic_muted": MIC_MUTED.load(Relaxed)});
                listener.push_watch(&line.to_string());
            }
        }
        drop(guard);
        if changed {
            self.publish(true);
        }
        QString::from(asked.join(",").as_str())
    }

    pub fn start_pulse(self: Pin<&mut Self>) {
        use cxx_qt::Threading;
        if PULSE_STARTED.swap(true, std::sync::atomic::Ordering::Relaxed) {
            return;
        }
        let qt = self.qt_thread();
        let _ = std::thread::Builder::new()
            .name("sluice-pulse".into())
            .spawn(move || pulse(qt));
    }

    pub fn should_quit(&self) -> bool {
        QUIT.load(std::sync::atomic::Ordering::Relaxed)
    }

    pub fn midi_state(&self) -> QString {
        let Ok(mut m) = MIDI.lock() else {
            return QString::default();
        };
        let hub = m.get_or_insert_with(crate::midi::Hub::new);
        let v = serde_json::json!({
            "inputs": hub.inputs(),
            "denied": hub.denied.iter().map(|p| p.display().to_string()).collect::<Vec<_>>(),
            "bindings": hub.bindings,
            "learning": hub.learning,
            "learned": hub.learned.as_ref().map(|(s, k)| serde_json::json!({"source": s, "kind": k})),
        });
        QString::from(v.to_string().as_str())
    }

    pub fn midi_learn(&self) {
        if let Ok(mut m) = MIDI.lock() {
            let hub = m.get_or_insert_with(crate::midi::Hub::new);
            hub.learned = None;
            hub.learning = true;
        }
    }

    pub fn midi_bind(
        &self,
        source: &QString,
        control: &QString,
        action: &QString,
        channel: &QString,
        mix: &QString,
    ) -> QString {
        let source = String::from(source);
        let Ok(mut m) = MIDI.lock() else {
            return QString::default();
        };
        let hub = m.get_or_insert_with(crate::midi::Hub::new);
        hub.bindings
            .retain(|b| b["source"].as_str() != Some(source.as_str()));
        if !String::from(action).is_empty() {
            let b = serde_json::json!({"source": source, "control": String::from(control), "action": String::from(action),
                "channel": String::from(channel), "mix": String::from(mix), "step_db": 1.0});
            match crate::midi::check_binding(&b) {
                Ok(b) => hub.bindings.push(b),
                Err(e) => return QString::from(e.as_str()),
            }
        }
        hub.learned = None;
        match crate::midi::save_bindings(&crate::midi::controls_path(), &hub.bindings) {
            Ok(()) => QString::default(),
            Err(e) => {
                QString::from(format!("Could not save the controller settings: {e}").as_str())
            }
        }
    }
}
