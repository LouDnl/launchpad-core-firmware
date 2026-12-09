# SPDX-License-Identifier: GPL-3.0-only
import mido
import pytest

from launchpad_remap import launchpad as lp
from launchpad_remap.config import ConfigError, parse


def test_decode_and_led_addresses_round_trip():
    for button in lp.ALL_BUTTONS:
        led = lp.led_message(button, lp.OFF)
        if led.type == "note_on":
            press = mido.Message("note_on", note=led.note, velocity=127)
        else:
            press = mido.Message("control_change", control=led.control, value=127)
        assert lp.decode(press) == (button, True)


def test_release_variants():
    assert lp.decode(mido.Message("note_on", note=0x11, velocity=0)) == ("grid.1.1", False)
    assert lp.decode(mido.Message("note_off", note=0x78)) == ("side.7", False)
    assert lp.decode(mido.Message("control_change", control=111, value=0)) == ("top.7", False)
    assert lp.decode(mido.Message("note_on", note=0x09, velocity=127)) is None


def test_colors():
    assert lp.COLORS["red"] == 0x0F
    assert lp.COLORS["green"] == 0x3C
    assert lp.COLORS["amber"] == 0x3F
    assert lp.COLORS["amber_low"] == 0x1D


def test_note_names_and_middle_c():
    cfg = parse({"pages": {"p": {"grid.0.0": {"note": "C4"}, "grid.0.1": {"note": "F#3"}}}})
    assert cfg.pages["p"]["grid.0.0"].on_msgs[0].note == 60
    assert cfg.pages["p"]["grid.0.1"].on_msgs[0].note == 54
    cfg = parse({"behavior": {"middle_c_octave": 3}, "pages": {"p": {"grid.0.0": {"note": "C3"}}}})
    assert cfg.pages["p"]["grid.0.0"].on_msgs[0].note == 60


def test_layout_bottom_left_and_override():
    cfg = parse({"pages": {"p": {
        "layout": {"start": 36, "row_step": 4},
        "grid.0.0": {"cc": 1},
    }}})
    page = cfg.pages["p"]
    assert page["grid.7.0"].on_msgs[0].note == 36
    assert page["grid.6.1"].on_msgs[0].note == 41
    assert page["grid.0.0"].on_msgs[0].type == "control_change"


def test_global_merged_and_page_override():
    cfg = parse({
        "global": {"top.0": {"page": "b"}, "top.1": {"cc": 5}},
        "pages": {"a": {}, "b": {"top.1": {"cc": 6}}},
    })
    assert cfg.pages["a"]["top.1"].on_msgs[0].control == 5
    assert cfg.pages["b"]["top.1"].on_msgs[0].control == 6
    assert cfg.start_page == "a"


@pytest.mark.parametrize("data, needle", [
    ({"pages": {"p": {"grid.9.0": {"note": 1}}}}, "invalid button"),
    ({"pages": {"p": {"grid.0.0": {"note": 1, "cc": 2}}}}, "exactly one"),
    ({"pages": {"p": {"grid.0.0": {"page": "nope"}}}}, "unknown page"),
    ({"pages": {"p": {"grid.0.0": {"note": 1, "colour": "red"}}}}, "unknown key"),
    ({"pages": {"p": {"grid.0.0": {"note": 1, "color": "pink"}}}}, "unknown colour"),
    ({"pages": {"p": {"grid.0.0": {"send": "ZZ"}}}}, "cannot parse"),
    ({"output": {"name": "My Launchpad Mini thing"}}, "must not contain"),
])
def test_errors(data, needle):
    with pytest.raises(ConfigError, match=needle):
        parse(data)


# --- on-device table (CoreFW remap mode) -----------------------------------

from launchpad_remap import device


def test_corefw_index_matches_firmware_layout():
    assert device.corefw_index("grid.7.0") == 11  # bottom-left
    assert device.corefw_index("grid.0.7") == 88  # top-right pad
    assert device.corefw_index("side.0") == 89
    assert device.corefw_index("side.7") == 19
    assert device.corefw_index("top.0") == 91
    assert device.corefw_index("top.7") == 98
    assert len({device.corefw_index(b) for b in lp.ALL_BUTTONS}) == 80


def test_color_byte():
    assert device.color_byte(lp.COLORS["red"]) == 0b0011
    assert device.color_byte(lp.COLORS["green"]) == 0b1100
    assert device.color_byte(lp.COLORS["amber_low"]) == 0b0101
    assert device.color_byte(lp.COLORS["off"]) == 0


def test_build_table_entries_and_banks():
    cfg = parse({
        "behavior": {"start_page": "b"},
        "global": {"top.0": {"page": "a", "color": "amber", "off_color": "amber_low"}},
        "pages": {
            "a": {"grid.7.0": {"note": 36, "channel": 10, "velocity": 100, "color": "red"}},
            "b": {"grid.0.0": {"cc": 20, "mode": "toggle", "value": 100, "off_value": 5}},
        },
    })
    t = device.build_table(cfg)
    assert t.pages == ["b", "a"]  # start page first -> bank 0
    a = t.banks[1]
    assert a[11] == bytes([device.KIND_NOTE, 0, 9, 36, 100, 0, 0b0011, 0])
    assert a[91] == bytes([device.KIND_BANK, 0, 0, 1, 0, 0, 0b1111, 0b0101])
    b = t.banks[0]
    assert b[81] == bytes([device.KIND_CC, device.FLAG_TOGGLE, 0, 20, 100, 5, 0b1100, 0])


def test_build_table_rejects_raw_send_and_too_many_pages():
    with pytest.raises(device.DeviceError, match="not supported"):
        device.build_table(parse({"pages": {"p": {"grid.0.0": {"send": "B0 07 64"}}}}))
    with pytest.raises(device.DeviceError, match="3 pages"):
        device.build_table(parse({"pages": {k: {} for k in "abcd"}}))


def test_example_config_fits_device_except_raw_send():
    from pathlib import Path
    from launchpad_remap.config import load
    cfg = load(Path(__file__).parent.parent / "src/launchpad_remap/example_config.toml")
    with pytest.raises(device.DeviceError):
        device.build_table(cfg)  # example has 4 pages and raw MMC sysex


def test_device_example_config_builds():
    from pathlib import Path
    from launchpad_remap.config import load
    cfg = load(Path(__file__).parent.parent / "src/launchpad_remap/example_device.toml")
    t = device.build_table(cfg)
    assert t.pages == ["pads", "keys", "mixer"]
    assert all(len(e) == 8 for bank in t.banks for e in bank.values())
    assert all(0 <= x < 128 for bank in t.banks for e in bank.values() for x in e)
