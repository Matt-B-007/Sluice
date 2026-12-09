// SPDX-License-Identifier: GPL-3.0-or-later
//! Sluice's audio engine in Rust: its PipeWire node and control connection, the mixing graph, the effects and the service
//! (settings, the control socket, app routing, updates, reports, controllers, OBS). A plain Rust library: the window
//! (rust/sluice_app) and the command line (rust/sluice_cli) use it. (Until 0.15.0-beta.17 it was also a Python module.)

pub mod denoise;
pub mod graph;
pub mod mix;
pub mod native;
pub mod pw_control;
pub mod pw_io;
pub mod reducers;
pub mod room;
pub mod service;
pub mod stft;
pub mod voice;
