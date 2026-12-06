// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0-beta.13: the Noise Reducer's "AI" choice: RNNoise (the `nnnoiseless` crate, BSD-3-Clause), a small neural network
//! trained to tell a voice from noise. Unlike the Standard reducer it follows noise that changes (a keyboard, a dog, a fan
//! speeding up). It works on 10 ms frames of 48 kHz sound, so the sound is delayed by one frame (10 ms), and it is only made
//! for 48 kHz (`sluice/effects.py` uses the Standard reducer at any other rate).

use crate::native::Stereo;
use nnnoiseless::DenoiseState;
use std::collections::VecDeque;

pub const FRAME: usize = DenoiseState::FRAME_SIZE; // 480 samples: 10 ms at 48 kHz
const SCALE: f32 = 32768.0; // RNNoise works on 16-bit sample values

struct Side {
    state: Box<DenoiseState<'static>>,
    input: VecDeque<f32>,
    output: VecDeque<f32>,
    frame_in: [f32; FRAME],
    frame_out: [f32; FRAME],
}

impl Side {
    fn new() -> Self {
        let mut output = VecDeque::with_capacity(16384);
        output.resize(FRAME, 0.0f32); // the one frame of delay
        Side {
            state: DenoiseState::new(),
            input: VecDeque::with_capacity(16384),
            output,
            frame_in: [0.0; FRAME],
            frame_out: [0.0; FRAME],
        }
    }

    /// Takes `audio` in and gives as many samples back (one frame late). `floor` is how much of the removed noise is left
    /// in (0 = all of it removed). Returns the sums of the squares going in and coming out of the frames it finished.
    fn run(&mut self, audio: &mut [f32], floor: f32) -> (f64, f64) {
        let (mut before, mut after) = (0.0f64, 0.0f64);
        self.input.extend(audio.iter().copied());
        while self.input.len() >= FRAME {
            for (slot, x) in self.frame_in.iter_mut().zip(self.input.drain(..FRAME)) {
                *slot = x * SCALE;
            }
            self.state
                .process_frame(&mut self.frame_out, &self.frame_in);
            for (dry, wet) in self.frame_in.iter().zip(self.frame_out.iter()) {
                let out = (wet + floor * (dry - wet)) / SCALE;
                let d = dry / SCALE;
                before += (d as f64) * (d as f64);
                after += (out as f64) * (out as f64);
                self.output.push_back(out);
            }
        }
        for x in audio.iter_mut() {
            *x = self.output.pop_front().unwrap_or(0.0);
        }
        (before, after)
    }
}

pub struct AiDenoise {
    pub sample_rate: u32,
    pub reduction_db: f64,
    pub activity_db: f64,
    sides: [Side; 2],
}

impl AiDenoise {
    pub fn new(sample_rate: u32) -> Self {
        AiDenoise {
            sample_rate,
            reduction_db: 12.0,
            activity_db: 0.0,
            sides: [Side::new(), Side::new()],
        }
    }

    pub fn process(&mut self, audio: &mut Stereo) {
        let floor = 10f64.powf(-self.reduction_db.max(0.0) / 20.0) as f32;
        let (mut before, mut after) = (0.0f64, 0.0f64);
        for (side, channel) in self.sides.iter_mut().zip(audio.iter_mut()) {
            let (b, a) = side.run(channel, floor);
            before += b;
            after += a;
        }
        if before > 1e-12 {
            let now = (10.0 * ((after + 1e-12) / before).log10()).clamp(-60.0, 0.0);
            self.activity_db = 0.8 * self.activity_db + 0.2 * now;
        }
    }
}
