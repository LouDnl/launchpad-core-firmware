// SPDX-License-Identifier: GPL-3.0-only
// Copyright (C) 2025-2026 Anthony Hofmeister
// Remap mode, added for the Launchpad Mini mk1.

//! Remap mode: every button sends what the user-defined table in
//! [`crate::sys::remap`] says (note, CC, program change, bank switch, the
//! native programmer-mode note, or a channel / program / CC step). LEDs show
//! each entry's on/off colour, and the host can drive them by sending the
//! mapped note/CC back on the MIDI port.

use crate::app::apptrait::App;
use crate::app::events::{AftertouchEvent, MidiEvent, SurfaceEvent};
use crate::driver;
use crate::sys::led;
use crate::sys::midi::MidiPort;
use crate::sys::remap::{
    self, Entry, KIND_BANK, KIND_CC, KIND_CC_STEP, KIND_CHANNEL_STEP, KIND_NATIVE, KIND_NONE,
    KIND_NOTE, KIND_PROGRAM, KIND_PROGRAM_STEP, SLOTS,
};

/// `held[slot]` is 0 when not held, otherwise the bank and output channel
/// captured at press time: bits 0-1 = 1 + bank, bits 2-5 = channel. Zero init
/// keeps the app (and AppHost) in .bss instead of .data.
const NOT_HELD: u8 = 0;
const _: () = assert!(remap::BANKS <= 3);

pub struct RemapApp {
    held: [u8; SLOTS],
    drawn_generation: u16,
}

impl RemapApp {
    pub const fn new() -> Self {
        Self {
            held: [NOT_HELD; SLOTS],
            drawn_generation: 0,
        }
    }

    /// Send a CC and update its value in the CC step store.
    #[inline(never)]
    fn send_cc(ch: u8, cc: u8, value: u8) {
        remap::with(|s| s.sync_cc(ch, cc, value));
        driver::send_midi(MidiPort::Midi, &[0xb0 | ch, cc, value]);
    }

    /// `ch` is the output channel from [`remap::State::channel`].
    fn send_on(index: u8, e: &Entry, ch: u8) {
        match e.kind {
            KIND_NOTE => {
                let velocity = if e.on_value == 0 { 127 } else { e.on_value };
                driver::send_midi(MidiPort::Midi, &[0x90 | ch, e.number, velocity]);
            }
            KIND_CC => Self::send_cc(ch, e.number, e.on_value),
            KIND_PROGRAM => {
                // Program steps continue from this program.
                remap::with(|s| s.set_program(ch, e.number));
                driver::send_midi(MidiPort::Midi, &[0xc0 | ch, e.number]);
            }
            KIND_NATIVE => driver::send_midi(MidiPort::Midi, &[0x90 | ch, index, 127]),
            _ => {}
        }
    }

    fn send_off(index: u8, e: &Entry, ch: u8) {
        match e.kind {
            KIND_NOTE => driver::send_midi(MidiPort::Midi, &[0x80 | ch, e.number, e.off_value]),
            KIND_CC => Self::send_cc(ch, e.number, e.off_value),
            KIND_NATIVE => driver::send_midi(MidiPort::Midi, &[0x80 | ch, index, 0]),
            _ => {}
        }
    }

    /// `held` inverts the colour of a step button while it is pressed.
    fn draw_slot(index: u8, held: bool) {
        let color = remap::with(|s| {
            let bank = s.active;
            let e = s.entry(bank, index);
            let ch = s.channel(&e);
            let on = match e.kind {
                KIND_NONE => return None,
                KIND_BANK => e.number == bank,
                KIND_CHANNEL_STEP => (s.ch_offset != 0) != held,
                KIND_PROGRAM_STEP => (s.program(ch) != 0) != held,
                // Off colour at the limit of this button.
                KIND_CC_STEP => (s.cc_value(ch, e.number) != e.off_value) != held,
                _ => s.is_lit(ch, bank, index),
            };
            Some(if on { e.color_on } else { e.color_off })
        });
        let color = color.unwrap_or(0);
        // bits 0-1 red, bits 2-3 green, each 0..3 -> 6-bit LED level 0..63
        let r = (color & 0x03) * 21;
        let g = ((color >> 2) & 0x03) * 21;
        led::set_rgb(index, r, g, 0);
    }

    fn draw_all(&mut self) {
        for index in 1..SLOTS as u8 {
            Self::draw_slot(index, self.held[index as usize] != NOT_HELD);
        }
        self.drawn_generation = remap::with(|s| s.generation);
    }
}

impl App for RemapApp {
    fn on_enter(&mut self) {
        led::clear();
        self.held = [NOT_HELD; SLOTS];
        self.draw_all();
    }

    fn on_exit(&mut self) {
        // Release held buttons to prevent stuck notes on the host.
        for index in 0..SLOTS {
            let held = self.held[index];
            if held != NOT_HELD {
                let e = remap::with(|s| s.entry((held & 3) - 1, index as u8));
                if !e.is_toggle() {
                    Self::send_off(index as u8, &e, held >> 2);
                }
                self.held[index] = NOT_HELD;
            }
        }
    }

    fn on_surface(&mut self, event: SurfaceEvent) {
        let index = event.index;
        if index as usize >= SLOTS {
            return;
        }

        if event.pressed {
            let (bank, e, ch) = remap::with(|s| {
                let e = s.entry(s.active, index);
                (s.active, e, s.channel(&e))
            });
            self.held[index as usize] = (ch << 2) | (bank + 1);
            // Bank and step presses: on_tick redraws on the generation change.
            match e.kind {
                KIND_NONE => return,
                KIND_BANK => {
                    remap::with(|s| s.select_bank(e.number));
                    return;
                }
                KIND_CHANNEL_STEP => {
                    remap::with(|s| s.step_channel(e.step()));
                    return;
                }
                KIND_PROGRAM_STEP => {
                    let program = remap::with(|s| s.step_program(ch, e.step(), e.on_value));
                    driver::send_midi(MidiPort::Midi, &[0xc0 | ch, program]);
                    return;
                }
                KIND_CC_STEP => {
                    // Momentary: every press sends, the toggle flag is ignored.
                    let value = remap::with(|s| s.step_cc(ch, &e));
                    Self::send_cc(ch, e.number, value);
                    return;
                }
                _ => {}
            }
            if e.is_toggle() {
                let now_on = remap::with(|s| {
                    let on = !s.is_lit(ch, bank, index);
                    s.set_lit(ch, bank, index, on);
                    on
                });
                if now_on {
                    Self::send_on(index, &e, ch);
                } else {
                    Self::send_off(index, &e, ch);
                }
            } else {
                remap::with(|s| s.set_lit(ch, bank, index, true));
                Self::send_on(index, &e, ch);
            }
            Self::draw_slot(index, true);
        } else {
            // Release with the bank and channel captured at press time:
            // switching banks or channels while holding a pad still sends the
            // matching note off.
            let held = self.held[index as usize];
            if held == NOT_HELD {
                return;
            }
            let (bank, ch) = ((held & 3) - 1, held >> 2);
            self.held[index as usize] = NOT_HELD;
            let e = remap::with(|s| s.entry(bank, index));
            match e.kind {
                KIND_NONE | KIND_BANK => return,
                // Step buttons only drop the held colour.
                KIND_CHANNEL_STEP | KIND_PROGRAM_STEP | KIND_CC_STEP => {}
                _ if e.is_toggle() => return,
                _ => {
                    remap::with(|s| s.set_lit(ch, bank, index, false));
                    Self::send_off(index, &e, ch);
                }
            }
            Self::draw_slot(index, false);
        }
    }

    fn on_midi(&mut self, event: MidiEvent) {
        if event.port != MidiPort::Midi {
            return;
        }
        let ch = event.status & 0x0f;
        let (kind, on) = match event.status & 0xf0 {
            0x90 => (KIND_NOTE, event.data2 > 0),
            0x80 => (KIND_NOTE, false),
            0xb0 => (KIND_CC, true),
            _ => return,
        };
        let changed = remap::with(|s| {
            if kind == KIND_CC {
                // on_tick redraws the step buttons on the generation change.
                s.sync_cc(ch, event.data1, event.data2);
            }
            let mut changed = false;
            for bank in 0..remap::BANKS as u8 {
                for slot in 0..SLOTS as u8 {
                    // Any base channel matches: the lit bit belongs to the
                    // channel offset that maps the entry to `ch`.
                    let e = s.entry(bank, slot);
                    if e.kind != kind || e.number != event.data1 {
                        continue;
                    }
                    let lit = if kind == KIND_CC { event.data2 != e.off_value } else { on };
                    if s.is_lit(ch, bank, slot) != lit {
                        s.set_lit(ch, bank, slot, lit);
                        changed = true;
                    }
                }
            }
            changed
        });
        if changed {
            self.draw_all();
        }
    }

    fn on_aftertouch(&mut self, _event: AftertouchEvent) {}

    fn on_tick(&mut self) {
        if remap::with(|s| s.generation) != self.drawn_generation {
            self.draw_all();
        }
    }
}
