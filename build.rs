// SPDX-License-Identifier: GPL-3.0-only
// Copyright (C) 2025-2026 Anthony Hofmeister

use std::env;
use std::fs;
use std::path::PathBuf;

fn main() {
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());

    if env::var_os("CARGO_FEATURE_LAUNCHPAD_MINI_MK1").is_some() {
        fs::copy("src/sys/driver/launchpad-s-and-mini/memory.x", out.join("memory.x")).unwrap();
        fs::copy("src/sys/driver/launchpad-s-and-mini/device.x", out.join("device.x")).unwrap();
        println!("cargo:rustc-link-search={}", out.display());
        println!("cargo:rerun-if-changed=src/sys/driver/launchpad-s-and-mini/memory.x");
        println!("cargo:rerun-if-changed=src/sys/driver/launchpad-s-and-mini/device.x");
        println!("cargo:rustc-link-arg-bins=--nmagic");
        println!("cargo:rustc-link-arg-bins=-Tlink.x");
    }
}
