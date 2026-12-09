# SPDX-License-Identifier: GPL-3.0-only
"""cc_step: config, device table, protocol gate, engine."""

import mido
import pytest

from launchpad_remap import device, launchpad as lp
from launchpad_remap.config import ConfigError, parse
from launchpad_remap.engine import Engine
from launchpad_remap.gui import Model, specs_from_device


def one(spec, **extra):
    cfg = parse({"pages": {"p": {"top.0": spec}}, **extra})
    return cfg.pages["p"]["top.0"]


def test_parse_cc_step():
    m = one({"cc_step": 74, "step": -8, "min": 5, "channel": 3})
    assert (m.action, m.number, m.step, m.off_value, m.channel) == ("cc_step", 74, -8, 5, 2)
    m = one({"cc_step": 74, "step": 8, "max": 100})
    assert (m.step, m.off_value) == (8, 100)
    m = one({"cc_step": 74, "step": -3})
    assert (m.step, m.off_value) == (-3, 0)
    m = one({"cc_step": 74})
    assert (m.step, m.off_value, m.mode) == (8, 127, "momentary")
    assert "CC74 +8" in m.describe()


def test_default_step_from_global_size():
    m = one({"cc_step": 74}, behavior={"cc_step_size": 5})
    assert m.step == 5
    m = one({"cc_step": 74, "step": -5}, behavior={"cc_step_size": 5})
    assert m.step == -5
    assert one({"cc_step": 74, "step": 2}, behavior={"cc_step_size": 5}).step == 2


@pytest.mark.parametrize("spec, extra, needle", [
    ({"cc_step": 74, "step": 8, "min": 0}, {}, "only valid with a negative step"),
    ({"cc_step": 74, "step": -8, "max": 100}, {}, "only valid with a positive step"),
    ({"cc_step": 74, "step": 0}, {}, "must not be 0"),
    ({"cc_step": 74, "step": 64}, {}, "expected integer -63..63"),
    ({"cc_step": 128}, {}, "expected integer 0..127"),
    ({"cc_step": 74, "max": 128}, {}, "expected integer 0..127"),
    ({"cc_step": 74, "channel": 17}, {}, "expected integer 1..16"),
    ({"cc_step": 74, "value": 1}, {}, "does not accept"),
    ({"cc_step": 74, "off_value": 1}, {}, "does not accept"),
    ({"cc_step": 74, "mode": "toggle"}, {}, "does not accept"),
    ({"cc_step": 74, "velocity": 1}, {}, "does not accept"),
    ({"cc_step": 74, "release": "90 00 00"}, {}, "does not accept"),
    ({"note": 1, "step": 2}, {}, "only valid together with 'cc_step'"),
    ({"note": 1, "min": 2}, {}, "only valid together with 'cc_step'"),
    ({"cc_step": 74, "note": 1}, {}, "exactly one"),
    ({"cc_step": 74}, {"behavior": {"cc_step_size": 0}}, "expected integer 1..63"),
    ({"cc_step": 74}, {"behavior": {"cc_step_size": 64}}, "expected integer 1..63"),
])
def test_cc_step_errors(spec, extra, needle):
    with pytest.raises(ConfigError, match=needle):
        one(spec, **extra)


def test_cc_step_size_edges_ok():
    assert one({"cc_step": 1}, behavior={"cc_step_size": 1}).step == 1
    assert one({"cc_step": 1}, behavior={"cc_step_size": 63}).step == 63


# --- device ----------------------------------------------------------------


def table_of(*specs):
    page = {f"top.{i}": s for i, s in enumerate(specs)}
    return device.build_table(parse({"pages": {"p": page}}))


def test_encode_cc_step():
    t = table_of({"cc_step": 74, "step": -8, "min": 4, "channel": 3},
                 {"cc_step": 20, "step": 8, "max": 100})
    a, b = t.banks[0][91], t.banks[0][92]
    assert a == bytes([device.KIND_CC_STEP, 0, 2, 74, 0x78, 4, 0b1100, 0])
    assert b == bytes([device.KIND_CC_STEP, 0, 0, 20, 0x08, 100, 0b1100, 0])
    assert device.KIND_CC_STEP == 8 and device.PROTOCOL_VERSION == 3
    assert device.signed7(0x78) == -8


class FakeLink:
    def __init__(self, table):
        self.table = table

    def read_entry(self, bank, slot):
        if bank < len(self.table.banks):
            return self.table.banks[bank].get(slot, bytes(8))
        return bytes(8)


def test_device_round_trip():
    cfg = parse({"pages": {"p": {
        "top.0": {"cc_step": 74, "step": -8, "min": 4, "channel": 3},
        "top.1": {"cc_step": 20, "step": 8, "max": 100},
        "top.2": {"cc_step": 21, "step": -1},
        "top.3": {"cc_step": 22},
    }}})
    table = device.build_table(cfg)
    pages = specs_from_device(FakeLink(table), table.pages, log=lambda *_: None)
    s = pages["p"]
    assert (s["top.0"]["cc_step"], s["top.0"]["step"], s["top.0"]["min"], s["top.0"]["channel"]) == (74, -8, 4, 3)
    assert s["top.1"]["max"] == 100 and "step" not in s["top.1"]
    assert s["top.2"]["step"] == -1 and "min" not in s["top.2"]
    assert "step" not in s["top.3"] and "max" not in s["top.3"]  # default step omitted
    model = Model()
    model.pages = pages
    model.sections = {"behavior": {"start_page": "p"}}
    assert device.build_table(model.config()).banks == table.banks


def test_model_serialization_omits_defaults():
    model = Model()
    model.load_data({"behavior": {"cc_step_size": 5}, "pages": {"p": {
        "top.0": {"cc_step": 74},
        "top.1": {"cc_step": 74, "step": -5},
        "top.2": {"cc_step": 74, "step": 3, "max": 90},
    }}}, None)
    p = model.pages["p"]
    assert "step" not in p["top.0"] and "max" not in p["top.0"]
    assert p["top.1"]["step"] == -5 and "min" not in p["top.1"]
    assert p["top.2"]["step"] == 3 and p["top.2"]["max"] == 90
    assert model.sections["behavior"]["cc_step_size"] == 5
    assert device.build_table(model.config()).banks[0][91][4] == 5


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
    t = table_of({"cc_step": 74}, {"note": 1})
    for proto in (1, 2):
        link = ProtoLink(proto)
        with pytest.raises(device.DeviceError,
                           match=f"protocol {proto} does not support cc_step; flash the updated CoreFW"):
            device.upload(t, link, log=lambda *_: None)
        assert link.sent == []
    with pytest.raises(device.DeviceError, match="keep failing"):
        device.upload(t, ProtoLink(3), log=lambda *_: None)  # passes the gate
    steps = table_of({"channel_step": 1})
    with pytest.raises(device.DeviceError, match="protocol 1 does not support channel_step/program_step"):
        device.upload(steps, ProtoLink(1), log=lambda *_: None)
    with pytest.raises(device.DeviceError, match="keep failing"):
        device.upload(steps, ProtoLink(2), log=lambda *_: None)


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


def _btn(button, down):
    led = lp.led_message(button, lp.OFF)
    if led.type == "note_on":
        return mido.Message("note_on", note=led.note, velocity=127 if down else 0)
    return mido.Message("control_change", control=led.control, value=127 if down else 0)


def press(e, button):
    e._on_device(_btn(button, True))


def release(e, button):
    e._on_device(_btn(button, False))


def tap(e, button):
    press(e, button)
    release(e, button)


def values(e):
    return [m.value for m in e.vout.sent if m.type == "control_change"]


def test_clamp_both_ends_and_resend_at_limit():
    e = engine({"top.0": {"cc_step": 74, "step": 50, "max": 120},
                "top.1": {"cc_step": 74, "step": -50, "min": 10}})
    tap(e, "top.0")
    tap(e, "top.0")
    tap(e, "top.0")
    assert values(e) == [50, 100, 120]
    tap(e, "top.0")
    assert values(e) == [50, 100, 120, 120]  # re-sent at the limit, no wrap
    e.vout.sent.clear()
    tap(e, "top.1")
    tap(e, "top.1")
    tap(e, "top.1")
    assert values(e) == [70, 20, 10]
    tap(e, "top.1")
    assert values(e)[-1] == 10
    assert len(e.vout.sent) == 4  # no release message


def test_default_limits():
    e = engine({"top.0": {"cc_step": 7}, "top.1": {"cc_step": 7, "step": -8}})
    tap(e, "top.1")
    assert values(e) == [0]  # starts at 0, clamps at min 0
    for _ in range(17):
        tap(e, "top.0")
    assert values(e)[-1] == 127


def test_sync_from_plain_cc_button():
    e = engine({"top.0": {"cc_step": 74, "step": 8},
                "grid.0.0": {"cc": 74, "value": 100, "off_value": 0}})
    press(e, "grid.0.0")
    tap(e, "top.0")
    assert values(e) == [100, 108]
    e2 = engine({"top.0": {"cc_step": 74, "step": 8},
                 "grid.0.0": {"cc": 74, "value": 100, "mode": "toggle", "off_value": 20}})
    tap(e2, "grid.0.0")
    tap(e2, "top.0")
    assert values(e2) == [100, 108]
    tap(e2, "grid.0.0")
    tap(e2, "top.0")
    assert values(e2)[-2:] == [20, 28]


def test_sync_from_incoming_host_cc():
    e = engine({"top.0": {"cc_step": 74, "step": 8}})
    e._on_host(mido.Message("control_change", channel=0, control=74, value=60))
    tap(e, "top.0")
    assert values(e) == [68]
    e._on_host(mido.Message("control_change", channel=0, control=75, value=1))  # other cc
    tap(e, "top.0")
    assert values(e) == [68, 76]


def test_channel_offset_applies():
    e = engine({"top.0": {"channel_step": 1}, "top.1": {"cc_step": 74, "step": 8, "channel": 2}})
    tap(e, "top.1")
    assert (e.vout.sent[-1].channel, e.vout.sent[-1].value) == (1, 8)
    tap(e, "top.0")
    tap(e, "top.1")  # channel 2 + offset 1 -> index 2, own value store
    assert (e.vout.sent[-1].channel, e.vout.sent[-1].value) == (2, 8)
    tap(e, "top.1")
    assert e.vout.sent[-1].value == 16
    e._on_host(mido.Message("control_change", channel=2, control=74, value=40))
    tap(e, "top.1")
    assert (e.vout.sent[-1].channel, e.vout.sent[-1].value) == (2, 48)


def test_led_at_limit_and_held_invert():
    e = engine({"top.0": {"cc_step": 74, "step": 60, "max": 60, "color": "green", "off_color": "red"},
                "top.1": {"cc_step": 74, "step": -60, "min": 0, "color": "green", "off_color": "red"}})
    m0, m1 = e.cfg.pages["p"]["top.0"], e.cfg.pages["p"]["top.1"]
    assert e._desired("top.0") == m0.color  # value 0, not at max
    assert e._desired("top.1") == m1.off_color  # value 0 == min
    press(e, "top.0")  # steps to max while held
    assert e._desired("top.0") == m0.color  # at limit, held inverts
    release(e, "top.0")
    assert e._desired("top.0") == m0.off_color  # at max
    assert e._desired("top.1") == m1.color
    press(e, "top.0")
    assert e._desired("top.0") == m0.color  # held, still at limit: inverted
    release(e, "top.0")
    e._on_host(mido.Message("control_change", channel=0, control=74, value=50))
    assert e._desired("top.0") == m0.color
