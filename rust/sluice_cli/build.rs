// SPDX-License-Identifier: GPL-3.0-or-later
//! The version Sluice says it is (sluice/__init__.py), the same as the window's.
fn main() {
    let init = std::fs::read_to_string("../../sluice/__init__.py").unwrap_or_default();
    let version = init
        .lines()
        .find_map(|l| {
            l.strip_prefix("__version__ = \"")
                .and_then(|r| r.strip_suffix('"'))
                .map(str::to_owned)
        })
        .unwrap_or_else(|| std::env::var("CARGO_PKG_VERSION").unwrap_or_default());
    println!("cargo:rustc-env=SLUICE_VERSION={version}");
    println!("cargo:rerun-if-changed=../../sluice/__init__.py");
}
