// SPDX-License-Identifier: GPL-3.0-only
// Copyright (C) 2025-2026 Anthony Hofmeister

use crate::app::AppId;
use crate::sys::midi::MidiPort;

const FAMILY_CODE: [u8; 2] = [0x36, 0x00];

pub fn execute(_app: AppId, _port: MidiPort, _data: &[u8]) -> bool {
    if matches!(_data, [0xf0, 0x7e, _, 0x06, 0x01, 0xf7]) {
        let [family_lsb, family_msb] = FAMILY_CODE;

        let response = [
            0xf0, 0x7e, 0x00, 0x06, 0x02, 0x00, 0x20, 0x29,
            family_lsb, family_msb,
            0x00, 0x00,
            0x00,
            0x09, 0x09, 0x09,
            0xf7,
        ];

        crate::driver::send_midi(_port, &response);
        return true;
    }

    false
}
