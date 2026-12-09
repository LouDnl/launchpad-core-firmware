# SWD tools for Launchpad Mini mk1

OpenOCD scripts for a Launchpad Mini mk1 (STM32F103C8) over SWD with a
CMSIS-DAP probe, for example a Raspberry Pi Debug Probe.

| File | Purpose |
|---|---|
| `lp_swd.sh` | Read-only: `identify`, `dump OUTDIR`, `server` |
| `readonly.tcl` | OpenOCD procs for `lp_swd.sh`; no erase, write or unlock commands |
| `lp_restore.sh` | Full 64 KB flash restore from a backup image; dry-run by default |
| `restore.tcl` | OpenOCD procs for `lp_restore.sh` only |
| `adapter.cfg` | Probe config (CMSIS-DAP, SWD) |

Requirements: OpenOCD with `interface/cmsis-dap.cfg` and `target/stm32f1x.cfg`,
bash, coreutils. Scripts call `openocd` from `PATH`; set `OPENOCD=/path/to/openocd`
to pick another binary.

## Wiring

Launchpad card-edge connector `CN_JTAG` (0.1" pitch):

| Probe | Launchpad `CN_JTAG` |
|---|---|
| SC (SWCLK) | pin 8 (PA14) |
| SD (SWDIO) | pin 6 (PA13) |
| GND | pin 3 (or any odd pin 3..11) |
| (none) | pin 1 (3.6 V supply): leave unconnected |

Power Launchpad from its own USB cable. Pin 12 is NRST; these scripts do
not use it (`reset_config none`).

SWD link on this board is marginal: use `SPEED_KHZ=100` if reads fail. Speed is
applied after `target/stm32f1x.cfg`, which sets 1000 kHz on its own.

## sudo

Probe access may need root. sudo resets `PATH`, pass `OPENOCD` along:

```sh
sudo OPENOCD="$(command -v openocd)" SPEED_KHZ=100 ./lp_swd.sh identify
```

Output files and logs written under sudo are handed back to calling user.

## lp_swd.sh (read only)

```sh
./lp_swd.sh identify          # chip id, flash size, read and write protection, chip UID
./lp_swd.sh dump OUTDIR       # full flash read twice, compared, plus option bytes
./lp_swd.sh server            # OpenOCD on 127.0.0.1 (telnet 4444, tcl 6666, gdb 3333)
```

- `identify` prints `RESULT: read protection OFF` when a dump is possible. With
  read protection active, stop: do not unlock, unlocking mass-erases chip and
  bootloader.
- `dump` reads flash in 256-byte chunks with retries, two full passes, and
  writes `OUTDIR/flash_full_a.bin` and `OUTDIR/flash_full_b.bin`. Both must be
  identical; script prints their sha256. `HALT=0` keeps CPU running during dump
  (default: halt, then resume). Log: `OUTDIR/openocd_dump.log`.
- Without `SPEED_KHZ`, `lp_swd.sh` runs at 1000 kHz (target config default).

## lp_restore.sh (full flash restore)

Writes a complete 64 KB image to 0x08000000: Novation bootloader, firmware and
settings page. Last resort only. Restoring stock firmware alone works without a
probe: enter bootloader mode and send a stock `.syx` with `tools/flash.py`.

### Stock image

Stock image is not part of this repository. Use your own backup, made from your
own unit with `lp_swd.sh dump` before any change: `OUTDIR/flash_full_a.bin`.
Keep sha256 printed by `dump` next to it and pass it with `--sha256`.

### Dry-run (default, writes nothing)

```sh
sudo OPENOCD="$(command -v openocd)" ./lp_restore.sh backup/flash_full_a.bin \
    --sha256 <sha256 from dump>
```

Checks, any failure aborts:

- image exactly 65536 bytes, plausible vector table (initial SP in SRAM, Thumb
  reset vector in flash), sha256 equal to `--sha256` when given
- `DBGMCU_IDCODE` 0x20036410, flash size 64 KB, flash bank 0x08000000 / 65536
- `FLASH_OBR`: read protection off, no option byte error
- `FLASH_WRPR` 0xffffffff (no page write protected)
- two chip state reads identical

Then compares flash to image with `verify_image` (reads only, CPU keeps
running, no SRAM work area) and prints chip UID and `flash vs image matches`
or `differs`.

### Write

```sh
sudo OPENOCD="$(command -v openocd)" ./lp_restore.sh backup/flash_full_a.bin \
    --sha256 <sha256 from dump> --write
```

1. All dry-run checks; flash already equal to image: stop, nothing written.
2. Chip UID printed; type it back exactly (needs an interactive terminal).
   Any mismatch aborts.
3. Image re-hashed; any change since step 1 aborts.
4. New OpenOCD session repeats every chip check plus UID; any mismatch aborts
   before a flash command runs.
5. Halt (`reset halt`, plain `halt` as fallback), `flash write_image erase`,
   `verify_image`, `reset run`. Up to 3 attempts; on failure CPU stays halted.

Exit codes: 0 done or nothing to do, 1 check failed (nothing written),
2 write or verify failed. Never runs `stm32f1x unlock`, mass erase or option
byte writes; protected chips fail checks instead.

Options: `--log FILE` (default `./lp_restore.log`, appended), `--sha256 HEX`,
`SPEED_KHZ` (default 100), `OPENOCD`.

### Warnings

- Full restore overwrites bootloader. Wrong image, interrupted write or a
  failed verify leaves a unit without a working bootloader: no USB, no `.syx`
  updates, recovery only over SWD.
- Use only an image dumped from a Launchpad Mini mk1 (STM32F103C8), ideally your
  own unit. An image that reconfigures PA13/PA14 at boot can lock out SWD
  without NRST wiring.
- Needs a stable probe link: short wires, common ground, `SPEED_KHZ=100`, no
  USB unplug during write. Run a dry-run first; it must pass cleanly.
- On `WRITE FAILED`: keep power and probe connected, fix link, rerun `--write`
  with same image.
