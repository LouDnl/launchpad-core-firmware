# SPDX-License-Identifier: GPL-3.0-only
"""GUI model tests (no display needed)."""

import tomllib
from pathlib import Path

import pytest

from launchpad_remap import device
from launchpad_remap.config import load, parse
from launchpad_remap.gui import Model, dump_toml, specs_from_device

EXAMPLES = Path(__file__).parent.parent / "src/launchpad_remap"


def signature(cfg):
    """Everything that matters about a config, per page and button."""
    return {
        page: {
            b: (m.page, [x.hex() for x in m.on_msgs], [x.hex() for x in m.off_msgs],
                m.mode, m.color, m.off_color, m.label)
            for b, m in mappings.items()
        }
        for page, mappings in cfg.pages.items()
    } | {"__start": cfg.start_page}


@pytest.mark.parametrize("name", ["example_config.toml", "example_device.toml"])
def test_import_export_round_trip(name, tmp_path):
    original = load(EXAMPLES / name)
    model = Model()
    model.load_file(EXAMPLES / name)
    text = dump_toml(model.to_data())
    out = tmp_path / "out.toml"
    out.write_text(text)
    assert signature(load(out)) == signature(original)
    # buttons shared by every page come back as [global]
    assert "top.0" in tomllib.loads(text)["global"]


def test_dump_quotes_keys_and_values():
    text = dump_toml({"pages": {"my page": {"grid.0.0": {"label": 'say "hi"', "note": 1}}}})
    data = tomllib.loads(text)
    assert data["pages"]["my page"]["grid.0.0"]["label"] == 'say "hi"'


class FakeLink:
    def __init__(self, table):
        self.table = table

    def read_entry(self, bank, slot):
        if bank < len(self.table.banks):
            return self.table.banks[bank].get(slot, bytes(8))
        return bytes(8)


def test_read_from_device_reproduces_uploaded_table():
    cfg = load(EXAMPLES / "example_device.toml")
    table = device.build_table(cfg)
    pages = specs_from_device(FakeLink(table), table.pages, log=lambda *_: None)
    model = Model()
    model.pages = pages
    model.sections = {"behavior": {"start_page": table.pages[0]}}
    again = device.build_table(model.config())
    assert again.pages == table.pages
    assert again.banks == table.banks
