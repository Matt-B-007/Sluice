// SPDX-License-Identifier: GPL-3.0-or-later
//! Audio health in plain words (0.15.0-beta.19; health.py in the Python window, which beta.16's window had lost): when the
//! engine counted dropouts (crackles), so the window can say how many in the last minute and draw the last ten minutes;
//! "ok", "crackle" or "bad" from that; and the delay worth suggesting (larger after crackles, one step back down after
//! half an hour without one when it was raised). Nothing here touches Qt or PipeWire, so it is all tested directly.

use std::collections::VecDeque;

use crate::engine::BUFFER_CHOICES;

pub const STRIP_SECONDS: f64 = 600.0; // the strip shows the last 10 minutes
pub const STRIP_BARS: usize = 60; // one bar per 10 seconds
const BAD_PER_MINUTE: usize = 8; // this many in a minute: "breaking up"
const CRACKLE_PER_MINUTE: usize = 2; // this many in a minute, or CRACKLE_PER_5_MIN in five: "crackling"
const CRACKLE_PER_5_MIN: usize = 4;
const LOWER_AFTER_SECONDS: f64 = 1800.0; // a raised delay is offered back down after 30 minutes without a crackle
pub const DEFAULT_FRAMES: u32 = 512;

pub fn delay_ms(frames: u32, rate: u32) -> f64 {
    1000.0 * frames as f64 / rate.max(1) as f64
}

pub fn delay_text(frames: u32, rate: u32) -> String {
    format!("{:.0} ms", delay_ms(frames, rate))
}

pub fn rate_text(rate: u32) -> String {
    let k = rate as f64 / 1000.0;
    if (k - k.round()).abs() < 1e-9 {
        format!("{k:.0} kHz")
    } else {
        format!("{k:.1} kHz")
    }
}

/// When dropouts were counted (seconds on a steady clock), for an hour at most.
#[derive(Default)]
pub struct Crackles {
    times: VecDeque<f64>,
    pub total: u64,
    seen: u64,
}

impl Crackles {
    /// `counted`: the dropouts counted so far (it goes back to 0 when the engine starts again).
    pub fn update(&mut self, counted: u64, now: f64) {
        if counted < self.seen {
            self.seen = counted;
            return;
        }
        let new = counted - self.seen;
        self.seen = counted;
        for _ in 0..new.min(200) {
            if self.times.len() >= 5000 {
                self.times.pop_front();
            }
            self.times.push_back(now);
        }
        self.total += new;
        while self.times.front().is_some_and(|t| now - t > 3600.0) {
            self.times.pop_front();
        }
    }

    pub fn within(&self, seconds: f64, now: f64) -> usize {
        self.times.iter().filter(|t| now - **t <= seconds).count()
    }

    pub fn last_ago(&self, now: f64) -> Option<f64> {
        self.times.back().map(|t| now - t)
    }

    /// How many crackles fell in each 10 s of the last 10 minutes, oldest first.
    pub fn bars(&self, now: f64) -> Vec<u32> {
        let mut out = vec![0; STRIP_BARS];
        let span = STRIP_SECONDS / STRIP_BARS as f64;
        for t in &self.times {
            let age = now - t;
            if (0.0..STRIP_SECONDS).contains(&age) {
                out[STRIP_BARS - 1 - (age / span) as usize] += 1;
            }
        }
        out
    }

    /// "ok", "crackle" or "bad".
    pub fn state(&self, now: f64) -> &'static str {
        let minute = self.within(60.0, now);
        if minute >= BAD_PER_MINUTE {
            "bad"
        } else if minute >= CRACKLE_PER_MINUTE || self.within(300.0, now) >= CRACKLE_PER_5_MIN {
            "crackle"
        } else {
            "ok"
        }
    }

    /// The delay (in frames) worth suggesting now, or None: after crackles the next larger one; after a long quiet spell
    /// with the delay raised above the default, one step back down (never below the default).
    pub fn offer(&self, frames: u32, now: f64, started: f64) -> Option<u32> {
        if self.state(now) != "ok" {
            return BUFFER_CHOICES.iter().copied().find(|f| *f > frames);
        }
        if frames > DEFAULT_FRAMES {
            let quiet = self.last_ago(now).unwrap_or(now - started);
            if quiet >= LOWER_AFTER_SECONDS {
                return BUFFER_CHOICES
                    .iter()
                    .copied()
                    .rfind(|f| *f >= DEFAULT_FRAMES && *f < frames);
            }
        }
        None
    }
}

pub fn title(state: &str) -> &'static str {
    match state {
        "bad" => "Breaking up",
        "crackle" => "Crackling",
        _ => "Audio healthy",
    }
}

/// "just now", "12 s ago", "4 min ago", "2 h ago"
pub fn ago_text(seconds: f64) -> String {
    if seconds < 5.0 {
        "just now".into()
    } else if seconds < 90.0 {
        format!("{:.0} s ago", seconds)
    } else if seconds < 5400.0 {
        format!("{:.0} min ago", seconds / 60.0)
    } else {
        format!("{:.0} h ago", seconds / 3600.0)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn counts_new_crackles_and_forgets_after_an_hour() {
        let mut c = Crackles::default();
        c.update(0, 0.0);
        c.update(3, 10.0);
        assert_eq!((c.total, c.within(60.0, 20.0)), (3, 3));
        c.update(3, 20.0); // (no new ones)
        assert_eq!(c.total, 3);
        c.update(0, 30.0); // the engine started again: its count went back to 0
        c.update(1, 40.0);
        assert_eq!(c.total, 4);
        c.update(1, 4000.0);
        assert_eq!(c.within(3600.0, 4000.0), 0);
        assert_eq!(c.total, 4);
    }

    #[test]
    fn states_follow_python_rules() {
        let mut c = Crackles::default();
        assert_eq!(c.state(0.0), "ok");
        c.update(1, 0.0);
        assert_eq!(c.state(1.0), "ok");
        c.update(2, 1.0);
        assert_eq!(c.state(2.0), "crackle");
        c.update(10, 2.0);
        assert_eq!(c.state(3.0), "bad");
        assert_eq!(c.state(400.0), "ok");
        // four in five minutes, but never two in one minute: crackling
        let mut d = Crackles::default();
        for (i, t) in [0.0, 70.0, 140.0, 210.0].iter().enumerate() {
            d.update(i as u64 + 1, *t);
        }
        assert_eq!(d.state(215.0), "crackle");
    }

    #[test]
    fn offers_a_larger_delay_after_crackles_and_a_smaller_one_after_quiet() {
        let mut c = Crackles::default();
        c.update(3, 100.0);
        assert_eq!(c.offer(512, 101.0, 0.0), Some(1024));
        assert_eq!(c.offer(2048, 101.0, 0.0), None);
        // half an hour later, raised to 1024: back to 512 offered, never below the default
        assert_eq!(c.offer(1024, 100.0 + 1801.0, 0.0), Some(512));
        assert_eq!(c.offer(512, 100.0 + 1801.0, 0.0), None);
        assert_eq!(Crackles::default().offer(2048, 1900.0, 0.0), Some(1024));
    }

    #[test]
    fn bars_and_words() {
        let mut c = Crackles::default();
        c.update(2, 590.0);
        c.update(3, 5.0 + 590.0);
        let bars = c.bars(600.0);
        assert_eq!(bars.len(), STRIP_BARS);
        assert_eq!(bars[STRIP_BARS - 1], 1); // 5 s ago
        assert_eq!(bars[STRIP_BARS - 2], 2); // 10 s ago
        assert_eq!(delay_text(1024, 48000), "21 ms");
        assert_eq!(rate_text(48000), "48 kHz");
        assert_eq!(rate_text(44100), "44.1 kHz");
        assert_eq!(ago_text(30.0), "30 s ago");
        assert_eq!(ago_text(600.0), "10 min ago");
        assert_eq!(title("crackle"), "Crackling");
    }
}
