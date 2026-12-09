// SPDX-License-Identifier: GPL-3.0-only
// Copyright (C) 2025-2026 Anthony Hofmeister

use crate::app::setup::page::Page;
use crate::app::setup::text::Text;
use crate::app::{AppId, SurfaceEvent};
use crate::sys::led;

const PERFORMANCE_BUTTON: u8 = 11;
const PROGRAMMER_BUTTON: u8 = 13;
const DAW_BUTTON: u8 = 12;
const REMAP_BUTTON: u8 = 14;
const PALETTE_RAINBOW_BUTTON: u8 = 25;
const CUSTOM_PALETTE_START: u8 = 26;
const SYSTEM_PALETTE_START: u8 = 15;

pub struct InitPage {
    text: Text,
    current_mode: AppId,
    selected_mode: Option<AppId>,
    requested_app_switch: Option<AppId>,
}

impl InitPage {
    pub const fn new() -> Self {
        Self {
            text: Text::new(
                [0b11111101, 0b10100101, 0b10110111, 0b11100101],
                0b11000111,
                0xff0000,
                0xffcccc,
            ),
            current_mode: AppId::Performance,
            selected_mode: None,
            requested_app_switch: None,
        }
    }

    pub fn set_current_mode(&mut self, app: AppId) {
        if matches!(
            app,
            AppId::Performance | AppId::Programmer | AppId::Daw | AppId::Remap
        ) {
            self.current_mode = app;
            self.selected_mode = None;
        }
    }

    pub fn take_selected_mode(&mut self) -> Option<AppId> {
        self.selected_mode.take()
    }

    pub fn take_requested_app_switch(&mut self) -> Option<AppId> {
        self.requested_app_switch.take()
    }

    fn active_mode(&self) -> AppId {
        self.selected_mode.unwrap_or(self.current_mode)
    }

    fn draw_mode_selector(&self) {
        let mode = self.active_mode();
        led::set(
            DAW_BUTTON,
            if mode == AppId::Daw {
                0x00ff00
            } else {
                0x004000
            },
        );

        led::set(
            PERFORMANCE_BUTTON,
            if mode == AppId::Performance {
                0x4000ff
            } else {
                0x100040
            },
        );

        led::set(
            PROGRAMMER_BUTTON,
            if mode == AppId::Programmer {
                0xff4000
            } else {
                0x401000
            },
        );

        led::set(
            REMAP_BUTTON,
            if mode == AppId::Remap {
                0xffff00
            } else {
                0x404000
            },
        );
    }

    fn draw_palette_selector(&self) {
        {
            led::set(PALETTE_RAINBOW_BUTTON, 0x000000);
            for slot in 0..3 {
                led::set(CUSTOM_PALETTE_START + slot, 0x000000);
            }
            for system_palette in 0..4 {
                led::set(SYSTEM_PALETTE_START + system_palette, 0x000000);
            }
        }
    }

}

impl Page for InitPage {
    fn on_enter(&mut self) {
        led::set_raw(89, 0x550000);

        self.text.draw();
        led::set(57, 0x100000);
        self.draw_mode_selector();
        self.draw_palette_selector();
    }

    fn on_surface(&mut self, event: SurfaceEvent) {
        if !event.pressed {
            return;
        }

        match event.index {
            DAW_BUTTON => {
                self.selected_mode = Some(AppId::Daw);
                self.draw_mode_selector();
            }
            PERFORMANCE_BUTTON => {
                self.selected_mode = Some(AppId::Performance);
                self.draw_mode_selector();
            }
            PROGRAMMER_BUTTON => {
                self.selected_mode = Some(AppId::Programmer);
                self.draw_mode_selector();
            }
            REMAP_BUTTON => {
                self.selected_mode = Some(AppId::Remap);
                self.draw_mode_selector();
            }
            _ => {}
        }
    }

    fn on_tick(&mut self) {
    }
}

