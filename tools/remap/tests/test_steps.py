# SPDX-License-Identifier: GPL-3.0-only
"""channel_step / program_step: config, device table, engine."""

import mido
import pytest

from launchpad_remap import device, launchpad as lp
from launchpad_remap.config import ConfigError, parse
from launchpad_remap.engine import Engine
from launchpad_remap.gui import Model, specs_from_device


def one(spec, **extra):
    cfg = parse({"pages": {"p": {"top.0": spec}}, **extra})
    return cfg.pages["p"]["top.0"]


def test_parse_steps():
    m = one({"channel_step": -1})
    assert (m.action, m.step, m.mode) == ("channel_step", -1, "momentary")
    m = one({"program_step": 2, "max": 31, "channel": 3})
    assert (m.action, m.step, m.max_program, m.channel) == ("program_step", 2, 31, 2)
    assert one({"program_step": 1}).max_program == 127
    assert "channel step -1" in one({"channel_step": -1}).describe()
    assert "max 31" in one({"program_step": 1, "max": 31}).describe()


@pytest.mark.parametrize("spec, needle", [
    ({"channel_step": 0}, "must not be 0"),
    ({"channel_step": 16}, "expected integer -15..15"),
    ({"channel_step": True}, "expected integer"),
    ({"program_step": 64}, "expected integer -63..63"),
    ({"program_step": 0}, "must not be 0"),
    ({"program_step": 1, "max": 128}, "expected integer 0..127"),
    ({"channel_step": 1, "max": 5}, "only valid together with 'program_step'"),
    ({"note": 1, "max": 5}, "only valid together with 'program_step'"),
    ({"channel_step": 1, "mode": "toggle"}, "does not accept"),
    ({"channel_step": 1, "value": 3}, "does not accept"),
    ({"channel_step": 1, "channel": 2}, "does not accept"),
    ({"program_step": 1, "off_value": 3}, "does not accept"),
    ({"program_step": 1, "release": "90 00 00"}, "does not accept"),
    ({"channel_step": 1, "note": 3}, "exactly one"),
])
def test_step_errors(spec, needle):
    with pytest.raises(ConfigError, match=needle):
        one(spec)


def test_step_colors_and_label_allowed():
    m = one({"channel_step": 1, "color": "red", "off_color": "amber_low", "label": "Ch+"})
    assert m.label == "Ch+" and m.color == lp.COLORS["red"]


# --- device ----------------------------------------------------------------


def table_of(top):
    return device.build_table(parse({"pages": {"p": {"top.0": top[0], "top.1": top[1]}}}))


def test_encode_steps_and_negative_wire_value():
    t = table_of(({"channel_step": -1}, {"program_step": 1, "max": 31, "channel": 4}))
    a, b = t.banks[0][91], t.banks[0][92]
    assert a == bytes([device.KIND_CHANNEL_STEP, 0, 0, 0x7F, 0, 0, 0b1100, 0])
    assert b == bytes([device.KIND_PROGRAM_STEP, 0, 3, 0x01, 31, 0, 0b1100, 0])
    assert (device.KIND_CHANNEL_STEP, device.KIND_PROGRAM_STEP) == (6, 7)
    assert device.signed7(0x7F) == -1 and device.signed7(0x01) == 1
    assert device.signed7(0x41) == -63 and device.signed7(0x3F) == 63


class FakeLink:
    def __init__(self, table):
        self.table = table

    def read_entry(self, bank, slot):
        if bank < len(self.table.banks):
            return self.table.banks[bank].get(slot, bytes(8))
        return bytes(8)


def test_device_round_trip_steps():
    cfg = parse({"pages": {"p": {
        "top.0": {"channel_step": -1, "color": "red"},
        "top.1": {"channel_step": 15},
        "top.2": {"program_step": 1},
        "top.3": {"program_step": -63, "max": 31, "channel": 5},
    }}})
    table = device.build_table(cfg)
    pages = specs_from_device(FakeLink(table), table.pages, log=lambda *_: None)
    spec = pages["p"]
    assert spec["top.0"]["channel_step"] == -1
    assert spec["top.1"]["channel_step"] == 15
    assert spec["top.2"]["program_step"] == 1 and "max" not in spec["top.2"]
    assert spec["top.3"]["program_step"] == -63 and spec["top.3"]["max"] == 31
    assert spec["top.3"]["channel"] == 5
    model = Model()
    model.pages = pages
    model.sections = {"behavior": {"start_page": "p"}}
    assert device.build_table(model.config()).banks == table.banks


class ProtoLink:
    def __init__(self, protocol):
        self.protocol = protocol
        self.sent = []

    def info(self):
        return {"protocol": self.protocol, "banks": 3, "slots": 100, "active": 0, "stored_mask": 0}

    def send(self, *data):
        self.sent.append(data)

    def read_entry(self, bank, slot):
        return bytes(8)


def test_protocol_gate():
    steps = table_of(({"channel_step": 1}, {"note": 1}))
    link = ProtoLink(1)
    with pytest.raises(device.DeviceError, match="protocol 1 does not support channel_step/program_step"):
        device.upload(steps, link, log=lambda *_: None)
    assert link.sent == []
    plain = device.build_table(parse({"pages": {"p": {"top.0": {"note": 1}}}}))
    with pytest.raises(device.DeviceError, match="keep failing"):
        device.upload(plain, ProtoLink(1), log=lambda *_: None)  # passes the gate, fails later
    with pytest.raises(device.DeviceError, match="remap protocol 4"):
        device.upload(plain, ProtoLink(4), log=lambda *_: None)


# --- engine ----------------------------------------------------------------


class Out:
    def __init__(self):
        self.sent = []

    def send(self, m):
        self.sent.append(m)


def engine(pages, **extra):
    e = Engine(parse({"pages": {"p": pages}, **extra}))
    e.vout = Out()
    return e


def press(e, button):
    e._on_device(_btn(button, True))


def release(e, button):
    e._on_device(_btn(button, False))


def _btn(button, down):
    led = lp.led_message(button, lp.OFF)
    if led.type == "note_on":
        return mido.Message("note_on", note=led.note, velocity=127 if down else 0)
    return mido.Message("control_change", control=led.control, value=127 if down else 0)


def tap(e, button):
    press(e, button)
    release(e, button)


def last(e):
    return e.vout.sent[-1]


def test_channel_offset_wraps_and_shifts_note():
    e = engine({"top.0": {"channel_step": 1}, "top.1": {"channel_step": -1},
                "grid.0.0": {"note": 60, "channel": 16}})
    for _ in range(15):
        tap(e, "top.0")
    assert e.ch_offset == 15
    tap(e, "top.0")
    assert e.ch_offset == 0  # 15 + 1 wraps
    tap(e, "top.1")
    assert e.ch_offset == 15  # 0 - 1 wraps
    e.vout.sent.clear()
    tap(e, "grid.0.0")  # base ch 16 (index 15) + 15 -> index 14
    assert [m.channel for m in e.vout.sent] == [14, 14]
    assert [m.type for m in e.vout.sent] == ["note_on", "note_off"]


def test_program_step_wraps_with_max():
    e = engine({"top.0": {"program_step": 1, "max": 31}, "top.1": {"program_step": -1, "max": 31}})
    tap(e, "top.1")
    assert last(e).program == 31 and last(e).type == "program_change"  # 0 - 1 wraps
    tap(e, "top.0")
    assert last(e).program == 0  # 31 + 1 wraps
    tap(e, "top.0")
    assert last(e).program == 1
    n = len(e.vout.sent)
    release(e, "top.0")
    assert len(e.vout.sent) == n  # nothing on release


def test_program_step_per_channel_and_absolute_program():
    e = engine({"top.0": {"channel_step": 1}, "top.1": {"program_step": 1},
                "top.2": {"program": 10}})
    tap(e, "top.1")
    assert (last(e).channel, last(e).program) == (0, 1)
    tap(e, "top.2")
    assert last(e).program == 10 and e.programs[0] == 10
    tap(e, "top.1")
    assert last(e).program == 11
    tap(e, "top.0")  # offset 1: channel 1 has its own program
    tap(e, "top.1")
    assert (last(e).channel, last(e).program) == (1, 1)
    assert e.programs[0] == 11


def test_held_release_on_captured_channel():
    e = engine({"top.0": {"channel_step": 1}, "grid.0.0": {"note": 60, "channel": 1}})
    press(e, "grid.0.0")
    press(e, "top.0")  # offset changes while the pad is held
    release(e, "grid.0.0")
    on, off = e.vout.sent
    assert (on.type, on.channel) == ("note_on", 0)
    assert (off.type, off.channel) == ("note_off", 0)
    e.vout.sent.clear()
    tap(e, "grid.0.0")
    assert [m.channel for m in e.vout.sent] == [1, 1]


def test_toggle_state_is_per_channel():
    e = engine({"top.0": {"channel_step": 1}, "grid.0.0": {"cc": 7, "mode": "toggle", "value": 100}})
    tap(e, "grid.0.0")
    assert e.state[("p", "grid.0.0", 0)] is True
    tap(e, "top.0")
    assert e.state.get(("p", "grid.0.0", 1), False) is False
    assert e._desired("grid.0.0") == e.cfg.pages["p"]["grid.0.0"].off_color
    tap(e, "grid.0.0")  # on at channel 1
    tap(e, "grid.0.0")  # off at channel 1
    assert [(m.channel, m.value) for m in e.vout.sent] == [(0, 100), (1, 100), (1, 0)]


def test_step_led_states():
    e = engine({"top.0": {"channel_step": 1, "color": "green", "off_color": "red"},
                "top.1": {"program_step": 1, "color": "green", "off_color": "red"}})
    m0, m1 = e.cfg.pages["p"]["top.0"], e.cfg.pages["p"]["top.1"]
    assert e._desired("top.0") == m0.off_color and e._desired("top.1") == m1.off_color
    press(e, "top.0")
    assert e.ch_offset == 1
    assert e._desired("top.0") == m0.off_color  # held inverts the active colour
    release(e, "top.0")
    assert e._desired("top.0") == m0.color
    tap(e, "top.1")  # program on effective channel 1 is now 1
    assert e._desired("top.1") == m1.color
    press(e, "top.1")
    assert e._desired("top.1") == m1.off_color


def test_host_feedback_resolves_offset():
    e = engine({"top.0": {"channel_step": 1}, "grid.0.0": {"note": 60, "channel": 1}})
    e._on_host(mido.Message("note_on", channel=3, note=60, velocity=100))
    assert e.state[("p", "grid.0.0", 3)] is True
    assert ("p", "grid.0.0", 0) not in e.state
