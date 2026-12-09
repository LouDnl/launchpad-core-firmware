// SPDX-License-Identifier: GPL-3.0-only
// Copyright (C) 2025-2026 Anthony Hofmeister

use crate::app::AppId;
use crate::sys::midi::MidiPort;

pub fn execute(_app: AppId, _port: MidiPort, _data: &[u8]) -> bool {

    false
}

