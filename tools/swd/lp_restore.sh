#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Full flash restore of a Launchpad Mini mk1 (STM32F103C8) over SWD with a
# CMSIS-DAP probe. Writes a complete 64 KB image to 0x08000000, Novation
# bootloader included. Last resort only. Firmware alone: send a .syx over
# bootloader with tools/flash.py, no probe needed.
#
#   lp_restore.sh IMAGE [--sha256 HEX] [--log FILE]
#       dry-run (default): check chip and image, compare flash to IMAGE,
#       write nothing
#   lp_restore.sh IMAGE --write [--sha256 HEX] [--log FILE]
#       same checks, retype chip UID, then halt, erase + write, verify, reset
#
# Checks, all mandatory, any failure aborts before flash is touched:
#   DBGMCU_IDCODE 0x20036410, flash size 64 KB, FLASH_OBR RDPRT=0 and
#   OPTERR=0, FLASH_WRPR 0xffffffff, flash bank 0x08000000 / 65536 bytes,
#   two identical chip state reads, IMAGE exactly 65536 bytes with a
#   plausible vector table, IMAGE sha256 equal to --sha256 when given.
# --write also needs an interactive terminal and an exact retype of chip UID;
# write session repeats every check, UID included, before erasing.
# Never unlocks, never mass erases, never writes option bytes.
#
# SPEED_KHZ=n sets SWD speed (default 100). OPENOCD=path selects OpenOCD
# (default: openocd from PATH). Log: --log FILE, default ./lp_restore.log
# (appended). sudo resets PATH, pass OPENOCD along:
#   sudo OPENOCD="$(command -v openocd)" ./lp_restore.sh IMAGE
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OPENOCD="${OPENOCD:-openocd}"
SPEED_KHZ="${SPEED_KHZ:-100}"
IMAGE_SIZE=65536

usage() {
    sed -n '3,26p' "$0"
    exit "${1:-1}"
}

image=""
write=0
want_sha=""
log="./lp_restore.log"

while (($#)); do
    case "$1" in
        --write) write=1 ;;
        --sha256)
            [[ $# -ge 2 ]] || usage 1
            want_sha="$2"
            shift
            ;;
        --log)
            [[ $# -ge 2 ]] || usage 1
            log="$2"
            shift
            ;;
        -h | --help) usage 0 ;;
        -*) echo "unknown option: $1" >&2; usage 1 ;;
        *)
            if [[ -n "$image" ]]; then
                echo "only one IMAGE allowed" >&2
                usage 1
            fi
            image="$1"
            ;;
    esac
    shift
done
[[ -n "$image" ]] || usage 1

: >> "$log"
if [[ -n "${SUDO_USER:-}" ]]; then
    trap 'chown "$SUDO_USER": "$log"' EXIT
fi

say() {
    printf '%s\n' "$*" | tee -a "$log"
}

die() {
    say "ABORT: $*"
    say "nothing written"
    exit 1
}

say "=== lp_restore $(date '+%Y-%m-%d %H:%M:%S') mode=$([[ $write -eq 1 ]] && echo write || echo dry-run) speed=${SPEED_KHZ} kHz"

[[ "$SPEED_KHZ" =~ ^[0-9]+$ ]] || die "SPEED_KHZ must be a number of kHz"
command -v "$OPENOCD" > /dev/null 2>&1 \
    || die "openocd not found: install it or set OPENOCD=/path/to/openocd"
[[ -f "$SCRIPT_DIR/adapter.cfg" && -f "$SCRIPT_DIR/restore.tcl" ]] \
    || die "adapter.cfg or restore.tcl missing next to lp_restore.sh"

# --- image checks -----------------------------------------------------------

[[ -f "$image" ]] || die "image not found or not a regular file: $image"
img="$(realpath -e -- "$image")"
# Path goes into an OpenOCD Tcl command: allow only plain characters.
[[ "$img" =~ ^[A-Za-z0-9._/+-]+$ ]] \
    || die "image path has characters outside [A-Za-z0-9._/+-]: copy or rename it"

size="$(stat -c %s -- "$img")"
say "image           $img"
say "image size      $size bytes"
[[ "$size" -eq "$IMAGE_SIZE" ]] || die "image size $size is not $IMAGE_SIZE"

sha="$(sha256sum -- "$img" | cut -d' ' -f1)"
say "image sha256    $sha"
if [[ -n "$want_sha" ]]; then
    [[ "$want_sha" =~ ^[0-9A-Fa-f]{64}$ ]] || die "--sha256 needs 64 hex digits"
    want_sha="${want_sha,,}"
    [[ "$sha" == "$want_sha" ]] || die "image sha256 is not --sha256 $want_sha"
    say "image sha256    matches --sha256"
fi

# Vector table at offset 0: initial SP inside 20 KB SRAM, reset vector a
# Thumb address inside 64 KB flash. Catches empty, erased or wrong-base images.
read -r -a vb < <(od -An -v -tu1 -N8 -- "$img")
[[ ${#vb[@]} -eq 8 ]] || die "could not read image vector table"
sp=$(( vb[0] | vb[1] << 8 | vb[2] << 16 | vb[3] << 24 ))
rv=$(( vb[4] | vb[5] << 8 | vb[6] << 16 | vb[7] << 24 ))
say "$(printf 'image vectors   SP=0x%08x  Reset=0x%08x' "$sp" "$rv")"
(( sp > 0x20000000 && sp <= 0x20005000 && (sp & 3) == 0 )) \
    || die "$(printf 'implausible initial SP 0x%08x' "$sp")"
(( (rv & 1) == 1 && (rv & ~1) >= 0x08000000 && (rv & ~1) < 0x08010000 )) \
    || die "$(printf 'implausible reset vector 0x%08x' "$rv")"

# --- OpenOCD sessions -------------------------------------------------------

session=""
session_rc=0

# run_session WORKAREA TCLCMD: WORKAREA "none" disables SRAM work area.
# Output goes to terminal and log; this session's lines end up in $session.
run_session() {
    local wa=()
    [[ "$1" == none ]] && wa=(-c "set WORKAREASIZE 0")
    local start
    start="$(wc -l < "$log")"
    session_rc=0
    "$OPENOCD" \
        -f "$SCRIPT_DIR/adapter.cfg" \
        -c "set CPUTAPID 0" \
        "${wa[@]}" \
        -f target/stm32f1x.cfg \
        -c "adapter speed $SPEED_KHZ" \
        -c "reset_config none" \
        -f "$SCRIPT_DIR/restore.tcl" \
        -c "gdb_port disabled" -c "tcl_port disabled" -c "telnet_port disabled" \
        -c "init" -c "poll off" \
        -c "$2" \
        -c "shutdown" 2>&1 | tee -a "$log" || session_rc=$?
    session="$(tail -n +"$((start + 1))" "$log")"
}

marker() {
    grep -q "^$1" <<< "$session"
}

say "--- session 1: read-only checks"
run_session none "lp_restore_check {$img}"
if ! marker LP_RESTORE_CHECK_OK; then
    reason="$(sed -n 's/^LP_RESTORE_ABORT //p' <<< "$session" | tail -1)"
    die "chip checks failed (openocd rc=$session_rc): ${reason:-no result, check wiring or lower SPEED_KHZ}"
fi
uid="$(sed -n 's/^LP_RESTORE_UID //p' <<< "$session" | sort -u)"
[[ "$uid" =~ ^[0-9a-f]{8}\ [0-9a-f]{8}\ [0-9a-f]{8}$ ]] || die "could not read chip UID"

if marker LP_RESTORE_FLASH_MATCHES; then
    flash_state=matches
else
    flash_state=differs
fi
say "flash vs image  $flash_state"

if [[ $write -eq 0 ]]; then
    say "dry-run complete, chip UID: $uid"
    say "nothing written; rerun with --write to restore"
    exit 0
fi

if [[ "$flash_state" == matches ]]; then
    say "flash already equals image"
    say "nothing written"
    exit 0
fi

# --- confirmation -------------------------------------------------------------

[[ -t 0 && -t 1 ]] || die "--write needs an interactive terminal on stdin and stdout"
say ""
say "About to ERASE and WRITE all 64 KB of flash, bootloader included."
say "chip UID: $uid"
printf 'Retype chip UID exactly as shown to continue: '
typed=""
read -r typed || true
# Strip leading and trailing whitespace only.
typed="${typed#"${typed%%[![:space:]]*}"}"
typed="${typed%"${typed##*[![:space:]]}"}"
[[ "$typed" == "$uid" ]] || die "typed UID does not match chip UID"
say "chip UID confirmed"

# Image must not change between checks and write.
[[ "$(stat -c %s -- "$img")" -eq "$IMAGE_SIZE" ]] || die "image size changed"
[[ "$(sha256sum -- "$img" | cut -d' ' -f1)" == "$sha" ]] || die "image changed since check"

# --- write ----------------------------------------------------------------------

say "--- session 2: write"
read -r u0 u1 u2 <<< "$uid"
run_session default "lp_restore_write {$img} $u0 $u1 $u2"

if marker LP_RESTORE_WRITE_OK; then
    [[ $session_rc -eq 0 ]] || say "note: openocd exit code $session_rc after verified write"
    say "RESTORE OK: flash written and verified, chip reset"
    exit 0
fi
if marker LP_RESTORE_ABORT; then
    reason="$(sed -n 's/^LP_RESTORE_ABORT //p' <<< "$session" | tail -1)"
    die "write session checks failed: $reason"
fi
if ! marker LP_RESTORE_ERASE_BEGIN; then
    die "write session ended before erase (openocd rc=$session_rc): check wiring or lower SPEED_KHZ"
fi
say "WRITE FAILED (openocd rc=$session_rc): flash may be partly erased."
say "Keep Launchpad USB power and probe connected, do not unplug."
say "Fix wiring or lower SPEED_KHZ, then rerun lp_restore.sh --write with same image."
exit 2
