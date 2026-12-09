# SPDX-License-Identifier: GPL-3.0-only
"""Runtime: device <-> virtual port translation, LED state, hot-plug."""

from __future__ import annotations

import logging
import queue
import time

import mido

from . import launchpad as lp
from .config import Config, Mapping

log = logging.getLogger("launchpad_remap")

RETRY_SECONDS = 2.0
PRESENCE_CHECK_SECONDS = 1.0
_PASSTHROUGH = object()  # marks an unmapped button that was forwarded raw


def find_port(names: list[str], match: str, exclude_prefix: str) -> str | None:
    match = match.lower()
    for name in names:
        if name.startswith(exclude_prefix + ":"):
            continue
        if match in name.lower():
            return name
    return None


class Engine:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.page = cfg.start_page
        # (scope, button, channel offset) -> on; offset is 0 for unshifted actions
        self.state: dict[tuple[str, str, int], bool] = {}
        # button -> (Mapping, offset captured at press) | _PASSTHROUGH
        self.held: dict[str, object] = {}
        self.ch_offset = 0  # device-wide channel offset 0..15
        self.programs = [0] * 16  # last program per output channel
        self.cc_values: dict[tuple[int, int], int] = {}  # (channel, cc) -> last value
        self.leds: dict[str, int] = {}  # last velocity sent per button
        self.q: queue.Queue = queue.Queue()
        self.gen = 0  # bumps per connection, drops stale callbacks
        self.dev_in = None
        self.dev_out = None
        self.dev_name = ""
        self.vout = None
        self.vin = None
        self.running = True

    # -- lifecycle ----------------------------------------------------------

    def run(self) -> None:
        name = self.cfg.port_name
        self.vout = mido.open_output(name, client_name=name)
        log.info("virtual output port %r ready (connect your DAW input to it)", name)
        if self.cfg.host_feedback:
            self.vin = mido.open_input(
                name, client_name=name, callback=lambda m: self.q.put(("host", 0, m))
            )
            log.info("virtual input port %r ready (optional LED feedback from DAW)", name)

        next_try = 0.0
        next_check = 0.0
        try:
            while self.running:
                now = time.monotonic()
                if self.dev_in is None:
                    if now >= next_try:
                        if not self._connect():
                            next_try = now + RETRY_SECONDS
                elif now >= next_check:
                    next_check = now + PRESENCE_CHECK_SECONDS
                    if self.dev_name not in mido.get_input_names():
                        log.warning("device %r disappeared", self.dev_name)
                        self._disconnect(reset=False)
                try:
                    src, gen, msg = self.q.get(timeout=0.25)
                except queue.Empty:
                    continue
                if src == "dev":
                    if gen == self.gen and self.dev_in is not None:
                        self._on_device(msg)
                else:
                    self._on_host(msg)
        finally:
            self._disconnect(reset=True)
            for port in (self.vin, self.vout):
                if port is not None:
                    port.close()
            log.info("stopped")

    def stop(self, *_):
        """Ask run() to exit; safe to call from a signal handler or thread."""
        self.running = False

    def _connect(self) -> bool:
        exclude = self.cfg.port_name
        iname = find_port(mido.get_input_names(), self.cfg.device_match, exclude)
        oname = find_port(mido.get_output_names(), self.cfg.device_match, exclude)
        if not iname or not oname:
            if self.gen == 0 and not getattr(self, "_warned", False):
                log.warning("no device matching %r yet, waiting...", self.cfg.device_match)
                self._warned = True
            return False
        self.gen += 1
        gen = self.gen
        try:
            self.dev_out = mido.open_output(oname)
            self.dev_in = mido.open_input(
                iname, callback=lambda m, g=gen: self.q.put(("dev", g, m))
            )
        except (OSError, IOError) as e:  # port vanished between listing and opening
            log.warning("could not open %r: %s", iname, e)
            self._disconnect(reset=False)
            return False
        self.dev_name = iname
        log.info("connected to %r", iname)
        self.dev_out.send(lp.RESET)
        self.leds = {b: lp.OFF for b in lp.ALL_BUTTONS}
        self._draw()
        return True

    def _disconnect(self, reset: bool) -> None:
        # Release anything still held so the DAW never sees stuck notes.
        for button in list(self.held):
            self._release(button)
        if self.dev_out is not None and reset:
            try:
                self.dev_out.send(lp.RESET)
            except Exception:  # noqa: BLE001 - device may already be gone
                pass
        for port in (self.dev_in, self.dev_out):
            if port is not None:
                try:
                    port.close()
                except Exception:  # noqa: BLE001
                    pass
        self.dev_in = self.dev_out = None
        self.dev_name = ""

    # -- event handling -----------------------------------------------------

    @staticmethod
    def _shifted(m: Mapping) -> bool:
        return m.action in ("note", "cc", "program", "program_step", "cc_step")

    def _key(self, m: Mapping, button: str, offset: int) -> tuple[str, str, int]:
        return (m.scope, button, offset if self._shifted(m) else 0)

    @staticmethod
    def _shift(msgs: list[mido.Message], offset: int) -> list[mido.Message]:
        return [x.copy(channel=(x.channel + offset) % 16) for x in msgs]

    def _emit(self, msgs: list[mido.Message]) -> None:
        for m in msgs:
            self.vout.send(m)
            log.debug("  -> %s", m)

    def _emit_cc(self, msgs: list[mido.Message]) -> None:
        """Emit and remember the value per (channel, cc) for cc_step."""
        for m in msgs:
            self.cc_values[(m.channel, m.control)] = m.value
        self._emit(msgs)

    def _on_device(self, msg: mido.Message) -> None:
        decoded = lp.decode(msg)
        if decoded is None:
            return
        button, pressed = decoded
        log.debug("%s %s (page %s)", button, "down" if pressed else "up", self.page)
        if pressed:
            m = self.cfg.pages[self.page].get(button)
            if m is not None:
                self._press(button, m)
            elif self.cfg.unmapped == "passthrough":
                self.held[button] = _PASSTHROUGH
                self._emit([msg])
        elif self.held.get(button) is _PASSTHROUGH:
            del self.held[button]
            self._emit([msg])
        else:
            self._release(button)
        self._draw()

    def _press(self, button: str, m: Mapping) -> None:
        offset = self.ch_offset
        key = self._key(m, button, offset)
        self.held[button] = (m, offset)
        if m.action == "channel_step":
            self.ch_offset = (self.ch_offset + m.step) % 16
            log.info("channel offset -> %d", self.ch_offset)
        elif m.action == "program_step":
            ch = (m.channel + offset) % 16
            program = (self.programs[ch] + m.step) % (m.max_program + 1)
            self.programs[ch] = program
            self._emit([mido.Message("program_change", channel=ch, program=program)])
        elif m.action == "cc_step":
            ch = (m.channel + offset) % 16
            value = self.cc_values.get((ch, m.number), 0) + m.step
            value = min(value, m.off_value) if m.step > 0 else max(value, m.off_value)
            self._emit_cc([mido.Message("control_change", channel=ch, control=m.number, value=value)])
        elif m.page:
            if m.page != self.page:
                log.info("page -> %s", m.page)
                self.page = m.page
        elif m.mode == "toggle":
            new = not self.state.get(key, False)
            self.state[key] = new
            (self._emit_cc if m.action == "cc" else self._emit)(
                self._shift(m.on_msgs if new else m.off_msgs, offset)
            )
        else:
            if self.cfg.local_feedback:
                self.state[key] = True
            if m.action == "program":
                self.programs[(m.channel + offset) % 16] = m.number
            msgs = self._shift(m.on_msgs, offset) if self._shifted(m) else m.on_msgs
            (self._emit_cc if m.action == "cc" else self._emit)(msgs)

    def _release(self, button: str) -> None:
        # Uses the mapping captured at press time, so switching pages while
        # holding a pad still sends the matching release.
        held = self.held.pop(button, None)
        if not isinstance(held, tuple):
            return
        m, offset = held
        if m.page or m.mode == "toggle" or m.action in ("channel_step", "program_step", "cc_step"):
            return
        if self.cfg.local_feedback:
            self.state[self._key(m, button, offset)] = False
        msgs = self._shift(m.off_msgs, offset) if self._shifted(m) else m.off_msgs
        (self._emit_cc if m.action == "cc" else self._emit)(msgs)

    def _on_host(self, msg: mido.Message) -> None:
        if msg.type in ("note_on", "note_off"):
            key = ("note", msg.channel, msg.note)
            value = msg.velocity if msg.type == "note_on" else 0
        elif msg.type == "control_change":
            key = ("cc", msg.channel, msg.control)
            value = msg.value
            self.cc_values[(msg.channel, msg.control)] = value
        else:
            return
        kind, msg_channel, number = key
        hit = False
        for offset in range(16):
            # Each entry resolves to exactly one offset for a given message channel.
            base = (kind, (msg_channel - offset) % 16, number)
            for scope, button, m in self.cfg.feedback_index.get(base, ()):
                self.state[(scope, button, offset)] = value != m.feedback_off_value
                hit = True
        if not hit and msg.type != "control_change":
            return
        log.debug("feedback %s", msg)
        self._draw()

    # -- LEDs ---------------------------------------------------------------

    def _desired(self, button: str) -> int:
        m = self.cfg.pages[self.page].get(button)
        if m is None:
            return lp.OFF
        if m.page:
            return m.color if m.page == self.page else m.off_color
        if m.action in ("channel_step", "program_step"):
            if m.action == "channel_step":
                active = self.ch_offset != 0
            else:
                active = self.programs[(m.channel + self.ch_offset) % 16] != 0
            held = button in self.held
            return m.color if active != held else m.off_color
        if m.action == "cc_step":
            at_limit = self.cc_values.get(((m.channel + self.ch_offset) % 16, m.number), 0) == m.off_value
            return m.off_color if at_limit != (button in self.held) else m.color
        return m.color if self.state.get(self._key(m, button, self.ch_offset)) else m.off_color

    def _draw(self) -> None:
        if self.dev_out is None:
            return
        for button in lp.ALL_BUTTONS:
            v = self._desired(button)
            if self.leds.get(button) != v:
                self.dev_out.send(lp.led_message(button, v))
                self.leds[button] = v
