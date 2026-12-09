# SPDX-License-Identifier: GPL-3.0-only
"""Software key remapper for the Novation Launchpad mk1 / Launchpad Mini mk1."""

from __future__ import annotations

import argparse
import logging
import os
import signal
import sys
import time
from importlib import resources
from pathlib import Path

import mido

from . import launchpad as lp
from .config import ConfigError, load
from .engine import Engine, find_port

DEFAULT_CONFIG = (
    Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    / "launchpad-remap"
    / "config.toml"
)


def _open_device(match: str):
    iname = find_port(mido.get_input_names(), match, "Launchpad Remap")
    oname = find_port(mido.get_output_names(), match, "Launchpad Remap")
    if not iname or not oname:
        sys.exit(f"no MIDI port matching {match!r} found; try: launchpad-remap ports")
    return mido.open_input(iname), mido.open_output(oname), iname


def cmd_run(args) -> int:
    try:
        cfg = load(args.config)
    except ConfigError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2
    engine = Engine(cfg)
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, engine.stop)
    engine.run()
    return 0


def cmd_check(args) -> int:
    try:
        cfg = load(args.config)
    except ConfigError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2
    print(f"config OK: {args.config}")
    print(f"  device match : {cfg.device_match!r}")
    print(f"  virtual port : {cfg.port_name!r} (feedback {'on' if cfg.host_feedback else 'off'})")
    print(f"  start page   : {cfg.start_page}")
    for name, page in cfg.pages.items():
        print(f"\n[page {name}] {len(page)} mapped button(s)")
        for button in lp.ALL_BUTTONS:
            if button in page:
                print(f"  {button:<10} {page[button].describe()}")
    return 0


def cmd_monitor(args) -> int:
    """Print button names as you press them; handy while writing a config."""
    inp, out, name = _open_device(args.match)
    print(f"monitoring {name!r}; press buttons, Ctrl+C to quit")
    out.send(lp.RESET)
    try:
        for msg in inp:
            decoded = lp.decode(msg)
            if decoded is None:
                print(f"  (unrecognised) {msg}")
                continue
            button, pressed = decoded
            out.send(lp.led_message(button, lp.COLORS["amber"] if pressed else lp.OFF))
            if pressed:
                print(f"  {button:<10} raw: {msg.hex()}")
    except KeyboardInterrupt:
        pass
    finally:
        out.send(lp.RESET)
    return 0


def cmd_leds(args) -> int:
    """Show the colour palette on the grid, one named colour per pad."""
    inp, out, name = _open_device(args.match)
    inp.close()
    out.send(lp.RESET)
    names = list(lp.COLORS)
    print("palette shown on grid, reading left to right, top to bottom:")
    for i, cname in enumerate(names):
        r, c = divmod(i, 8)
        out.send(lp.led_message(f"grid.{r}.{c}", lp.COLORS[cname]))
        print(f"  grid.{r}.{c:<3} {cname}")
    # Full red/green matrix in the bottom half: row = green 0..3, col = red 0..3.
    for g in range(4):
        for rr in range(4):
            out.send(lp.led_message(f"grid.{4 + g}.{rr}", lp.color(rr, g)))
    print("  rows 4-7, cols 0-3: raw matrix, green 0..3 downward, red 0..3 rightward")
    print("Ctrl+C to clear and quit")
    try:
        signal.pause()
    except KeyboardInterrupt:
        pass
    finally:
        out.send(lp.RESET)
    return 0


def cmd_upload(args) -> int:
    from . import device

    try:
        cfg = load(args.config)
        table = device.build_table(cfg)
    except (ConfigError, device.DeviceError) as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2
    for bank, (name, entries) in enumerate(zip(table.pages, table.banks)):
        print(f"bank {bank}: page {name!r}, {len(entries)} buttons")
    if args.dry_run:
        return 0
    try:
        link = device.Link(args.port)
    except device.DeviceError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"uploading to {link.name!r}")
    try:
        device.upload(table, link)
    except device.DeviceError as e:
        print(f"upload failed: {e}", file=sys.stderr)
        return 1
    finally:
        link.close()
    print("done. In the Launchpad's setup menu (hold top button 5), pad 14 selects Remap mode;")
    print("it is also the start-up mode whenever a table is stored.")
    return 0


def cmd_gui(args) -> int:
    from .gui import run

    path = args.config if args.config.exists() else None
    run(path)
    return 0


def cmd_ports(args) -> int:
    print("inputs:")
    for n in mido.get_input_names():
        print(f"  {n}")
    print("outputs:")
    for n in mido.get_output_names():
        print(f"  {n}")
    return 0


def cmd_init(args) -> int:
    target: Path = args.config
    if target.exists():
        print(f"{target} already exists, not touching it")
        return 1
    target.parent.mkdir(parents=True, exist_ok=True)
    text = resources.files(__package__).joinpath("example_config.toml").read_text()
    target.write_text(text)
    print(f"wrote example config to {target}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="launchpad-remap",
        description="Remap Novation Launchpad mk1 / Mini mk1 buttons to arbitrary MIDI.",
    )
    ap.add_argument("-v", "--verbose", action="store_true", help="log every event")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def with_config(p):
        p.add_argument("-c", "--config", type=Path, default=DEFAULT_CONFIG,
                       help=f"config file (default: {DEFAULT_CONFIG})")
        return p

    def with_match(p):
        p.add_argument("-m", "--match", default="Launchpad Mini",
                       help="substring of the device's MIDI port name")
        return p

    with_config(sub.add_parser("run", help="run the remapper")).set_defaults(fn=cmd_run)
    with_config(sub.add_parser("check", help="validate config and list mappings")).set_defaults(
        fn=cmd_check
    )
    with_config(sub.add_parser("init", help="write an example config")).set_defaults(fn=cmd_init)
    with_match(sub.add_parser("monitor", help="show names of pressed buttons")).set_defaults(
        fn=cmd_monitor
    )
    with_match(sub.add_parser("leds", help="show the LED colour palette")).set_defaults(
        fn=cmd_leds
    )
    up = with_config(sub.add_parser(
        "upload", help="store the config on a Launchpad running the CoreFW remap firmware"))
    up.add_argument("--port", help="substring of the device MIDI port (default: 'MINI (MIDI)')")
    up.add_argument("--dry-run", action="store_true", help="only build and show the table")
    up.set_defaults(fn=cmd_upload)
    with_config(sub.add_parser("gui", help="open the config editor")).set_defaults(fn=cmd_gui)
    sub.add_parser("ports", help="list MIDI ports").set_defaults(fn=cmd_ports)

    args = ap.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
