// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0-beta.15: Sluice's service: its inner workings in Rust, under the window. Settings, the control socket (your own
//! user only), app routing, updates and their signatures, the bug report's clean-up, controllers and the OBS connection.
//! It runs inside Sluice's own process (no second program to start, stop or update), with threads of its own where it
//! waits for something (the control socket). The window asks it and shows what it says.

pub mod control;
pub mod controllers;
pub mod obs;
pub mod pyrules; // (plain Rust: reads JSON as Python did)
pub mod redact;
pub mod routing;
pub mod settings;
pub mod updates;

/// The parts that run in the service (the bug report lists them).
pub const PARTS: [&str; 7] = [
    "settings",
    "control socket",
    "app routing",
    "updates",
    "report clean-up",
    "controllers",
    "OBS",
];
