#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Read-only SWD access to a Launchpad Mini mk1 via a CMSIS-DAP probe
# (e.g. Raspberry Pi Debug Probe). Adapter settings come from adapter.cfg.
#
#   lp_swd.sh identify          chip id, flash size, read-protection state
#   lp_swd.sh dump OUTDIR       full flash dump (twice) + option bytes
#   lp_swd.sh server            keep OpenOCD running on 127.0.0.1
#                               (telnet 4444, tcl 6666, gdb 3333); read-only
#                               procs lp_identify / lp_dump are preloaded
#
# Wiring (Launchpad CN_JTAG card-edge, 0.1"):
#   probe SC (SWCLK) -> pin 8   (PA14)
#   probe SD (SWDIO) -> pin 6   (PA13)
#   probe GND        -> pin 3   (or any odd pin 3..11)
#   pin 1 (V3_6_V): leave unconnected. Power the Launchpad from its own USB.
#
# SPEED_KHZ=n overrides the speed from adapter.cfg (try 1000 or 100 if flaky).
# HALT=0 keeps the CPU running during dump (default 1: halt, then resume).
# OPENOCD=path selects OpenOCD binary (default: openocd from PATH).
# Run with sudo if your probe needs it. sudo resets PATH, pass OPENOCD along:
#   sudo OPENOCD="$(command -v openocd)" ./lp_swd.sh identify
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OPENOCD="${OPENOCD:-openocd}"

openocd_base() {
    # Speed must come AFTER target/stm32f1x.cfg, which sets "adapter speed 1000".
    local speed=()
    [[ -n "${SPEED_KHZ:-}" ]] && speed=(-c "adapter speed $SPEED_KHZ")
    if ! command -v "$OPENOCD" > /dev/null 2>&1; then
        echo "openocd not found: install it or set OPENOCD=/path/to/openocd" >&2
        exit 1
    fi
    "$OPENOCD" \
        -f "$SCRIPT_DIR/adapter.cfg" \
        -c "set CPUTAPID 0" \
        -f target/stm32f1x.cfg \
        "${speed[@]}" \
        -c "reset_config none" \
        -f "$SCRIPT_DIR/readonly.tcl" \
        "$@"
}

openocd_once() {
    # poll off: no background polling, so a glitch does not trigger a
    # cascade of re-examinations between our own reads.
    openocd_base \
        -c "gdb_port disabled" -c "tcl_port disabled" -c "telnet_port disabled" \
        -c "init" -c "poll off" "$@" -c "shutdown"
}

case "${1:-}" in
    identify)
        openocd_once -c "lp_identify"
        ;;
    dump)
        out="${2:?usage: lp_swd.sh dump OUTDIR}"
        mkdir -p "$out"
        out="$(cd "$out" && pwd)"
        # Run via sudo: hand the files back to the invoking user, even on failure.
        if [[ -n "${SUDO_USER:-}" ]]; then
            trap 'chown -R "$SUDO_USER": "$out"' EXIT
        fi
        log="$out/openocd_dump.log"
        openocd_once -c "lp_dump $out ${HALT:-1}" 2>&1 | tee "$log" || true
        read -r nchunks chunk < <(sed -n 's/.*LP_DUMP_CHUNKS_OK \([0-9]*\) \([0-9]*\).*/\1 \2/p' "$log" | tail -1) || true
        if [[ -z "${nchunks:-}" ]]; then
            echo "DUMP INCOMPLETE: see $log; lower SPEED_KHZ or fix wiring and rerun"
            exit 1
        fi
        for pass in a b; do
            : > "$out/flash_full_$pass.bin"
            for ((i = 0; i < nchunks; i++)); do
                cat "$(printf '%s/chunks/%s_%03d.bin' "$out" "$pass" "$i")" >> "$out/flash_full_$pass.bin"
            done
        done
        size=$(stat -c %s "$out/flash_full_a.bin")
        if [[ "$size" -ne $((nchunks * chunk)) ]]; then
            echo "DUMP INCOMPLETE: got $size bytes, expected $((nchunks * chunk))"
            exit 1
        fi
        if cmp -s "$out/flash_full_a.bin" "$out/flash_full_b.bin"; then
            echo "both reads identical ($size bytes)"
            sha256sum "$out/flash_full_a.bin"
        else
            echo "WARNING: the two reads differ; first differences:"
            cmp -l "$out/flash_full_a.bin" "$out/flash_full_b.bin" | head -5
            exit 1
        fi
        ;;
    server)
        openocd_base -c "bindto 127.0.0.1" -c "init" -c "poll off"
        ;;
    *)
        sed -n '3,22p' "$0"
        exit 1
        ;;
esac
