# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Anthony Hofmeister

import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import syxtool


class SyxToolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def encode(self, flag, version, data):
        source = self.root / "input.bin"
        output = self.root / "output.syx"
        source.write_bytes(data)
        product = next(p for p in syxtool.PRODUCTS if p.flag == flag)
        with contextlib.redirect_stdout(io.StringIO()):
            syxtool.BinToSyx(product, version, str(source), str(output)).convert()
        return output

    def test_minimk1_init_and_version(self):
        output = self.encode("/minimk1", "999", b"123456789")
        messages = syxtool.parse_sysex_stream(output.read_bytes())
        self.assertEqual([m.msg_type for m in messages], [0x71, 0x73, 0x76])
        self.assertEqual(messages[0].payload, bytes([0x00, 0x36, 0, 0, 0, 9, 9, 9]))

    def test_minimk1_block_order_and_ff_padding(self):
        output = self.encode("/minimk1", "999", bytes(range(65)))
        messages = syxtool.parse_sysex_stream(output.read_bytes())
        self.assertEqual([m.msg_type for m in messages], [0x71, 0x72, 0x72, 0x73, 0x76])
        for message in messages[1:4]:
            self.assertEqual(len(message.payload), 37)

    def test_minimk1_footer_checksum(self):
        data = b"123456789"
        output = self.encode("/minimk1", "999", data)
        messages = syxtool.parse_sysex_stream(output.read_bytes())
        block = data + b"\xff" * (32 - len(data))
        total = 0
        for index, byte in enumerate(block):
            total = (total + (byte << ((index % 4) * 8))) & 0xFFFFFFFF
        checksum = (-total) & 0xFFFFFFFF
        nibbles = bytes((checksum >> shift) & 0xF for shift in range(28, -4, -4))
        self.assertEqual(messages[-1].payload, b"\x00Firmware" + nibbles)

    def test_removed_products_are_unknown(self):
        flags = {p.flag for p in syxtool.PRODUCTS}
        self.assertIn("/minimk1", flags)
        for flag in ["/x", "/minimk3", "/lppmk3", "/mk2", "/lpp", "/sloth", "/flpad", "/flpadmini"]:
            self.assertNotIn(flag, flags)

    def test_legacy_version_rejects_bad_length(self):
        with self.assertRaises(ValueError):
            self.encode("/minimk1", "99", b"123456789")


if __name__ == "__main__":
    unittest.main()
