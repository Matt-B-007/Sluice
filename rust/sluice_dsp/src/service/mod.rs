// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0-beta.15: Sluice's service: its inner workings in Rust, under the window. Settings, the control socket (your own
//! user only), app routing, updates and their signatures, the bug report's clean-up and the OBS connection.
//! It runs inside Sluice's own process (no second program to start, stop or update), with threads of its own where it
//! waits for something (the control socket). The window asks it and shows what it says.

pub mod control;
pub mod obs;
pub mod redact;
pub mod routing;
pub mod settings;
pub mod updates;
