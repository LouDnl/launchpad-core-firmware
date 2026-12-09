# SPDX-License-Identifier: GPL-3.0-only
# Full flash restore helpers for a Launchpad Mini mk1 (STM32F103C8) over SWD.
# Loaded by lp_restore.sh only; lp_swd.sh never loads this file.
#
# lp_restore_check IMG          read only: chip checks, then compare flash to IMG
# lp_restore_write IMG U0 U1 U2 repeat all checks, require chip UID "U0 U1 U2",
#                               then erase + write 0x08000000..0x0800FFFF, verify, reset
#
# Flash commands used: `flash probe`, `flash list`, `flash write_image erase`
# and `verify_image`. Read protection, write protection and option bytes are
# read, never changed: no unlock, no mass erase, no option byte write. A chip
# with read or write protection set fails checks and stays untouched.
#
# Machine-readable result lines for lp_restore.sh:
#   LP_RESTORE_UID <w0> <w1> <w2>    chip UID as read (words of 0x1FFFF7E8)
#   LP_RESTORE_CHECK_OK              all chip checks passed
#   LP_RESTORE_ABORT <reason>        a check failed, flash untouched
#   LP_RESTORE_FLASH_MATCHES         flash equals IMG
#   LP_RESTORE_FLASH_DIFFERS <msg>   flash differs from IMG (or read failed)
#   LP_RESTORE_ERASE_BEGIN           erase + write about to run (each attempt)
#   LP_RESTORE_VERIFY_OK             written flash equals IMG
#   LP_RESTORE_WRITE_OK              write verified, reset issued
#   LP_RESTORE_WRITE_FAILED <msg>    write or verify failed, CPU left halted

set LP_R_IDCODE   0x20036410
set LP_R_FLASH_KB 64
set LP_R_BASE     0x08000000
set LP_R_SIZE     65536
set LP_R_ATTEMPTS 3

proc lp_r_rd32 {addr} {
    return [lindex [read_memory $addr 32 1] 0]
}

proc lp_r_rd16 {addr} {
    return [lindex [read_memory $addr 16 1] 0]
}

# Run a script with retries; a marginal SWD link drops out at times.
proc lp_r_retry {tries script} {
    for {set t 1} {$t <= $tries} {incr t} {
        if {![catch {uplevel 1 $script} err]} {
            return 1
        }
        echo "  attempt $t failed: $err"
        sleep 50
    }
    return 0
}

# Read identity and protection registers into one string:
# IDCODE FLASH_KB OBR WRPR UID0 UID1 UID2 (hex words, flash size decimal).
proc lp_r_read_state {} {
    set idcode   [lp_r_rd32 0xE0042000]
    set flash_kb [lp_r_rd16 0x1FFFF7E0]
    set uid      [read_memory 0x1FFFF7E8 32 3]
    set obr      [lp_r_rd32 0x4002201C]
    set wrpr     [lp_r_rd32 0x40022020]
    return [format "%08x %d %08x %08x %08x %08x %08x" \
        $idcode $flash_kb $obr $wrpr {*}$uid]
}

# Check chip and image. expect_uid empty: no UID comparison.
# Return 1 when every check passes, else print LP_RESTORE_ABORT and return 0.
proc lp_r_check_all {img expect_uid} {
    global LP_R_IDCODE LP_R_FLASH_KB LP_R_BASE LP_R_SIZE

    # Two reads that must agree: a glitched read never passes as chip state.
    set s1 ""
    set s2 ""
    if {![lp_r_retry 8 {set s1 [lp_r_read_state]}] ||
        ![lp_r_retry 8 {set s2 [lp_r_read_state]}]} {
        echo "LP_RESTORE_ABORT could not read chip state"
        return 0
    }
    if {$s1 ne $s2} {
        echo "LP_RESTORE_ABORT chip state reads differ: {$s1} vs {$s2}"
        return 0
    }
    lassign $s1 idcode flash_kb obr wrpr u0 u1 u2
    set uid "$u0 $u1 $u2"
    scan $idcode %x idcode_n
    scan $obr    %x obr_n
    scan $wrpr   %x wrpr_n
    set rdprt  [expr {($obr_n >> 1) & 1}]
    set opterr [expr {$obr_n & 1}]

    echo [format "DBGMCU_IDCODE   0x%s  (expected 0x%08x)" $idcode $LP_R_IDCODE]
    echo [format "flash size      %d KB  (expected %d KB)" $flash_kb $LP_R_FLASH_KB]
    echo [format "FLASH_OBR       0x%s  RDPRT=%d  OPTERR=%d" $obr $rdprt $opterr]
    echo [format "FLASH_WRPR      0x%s  (expected 0xffffffff: no page write protected)" $wrpr]
    echo "LP_RESTORE_UID $uid"

    set bad {}
    if {$idcode_n != $LP_R_IDCODE} {
        lappend bad [format "DBGMCU_IDCODE 0x%s is not 0x%08x" $idcode $LP_R_IDCODE]
    }
    if {$flash_kb != $LP_R_FLASH_KB} {
        lappend bad "flash size $flash_kb KB is not $LP_R_FLASH_KB KB"
    }
    if {$rdprt} {
        lappend bad "read protection active (FLASH_OBR RDPRT=1); do not unlock"
    }
    if {$opterr} {
        lappend bad "option byte load error (FLASH_OBR OPTERR=1)"
    }
    if {$wrpr_n != 0xFFFFFFFF} {
        lappend bad "write protection set (FLASH_WRPR 0x$wrpr); do not change option bytes"
    }
    if {$expect_uid ne "" && $uid ne $expect_uid} {
        lappend bad "chip UID {$uid} is not confirmed UID {$expect_uid}"
    }

    # Flash bank as probed by stm32f1x driver (probe reads ID and size only).
    set base -1
    set size -1
    if {![lp_r_retry 8 {flash probe 0}]} {
        lappend bad "flash probe failed"
    } elseif {[catch {
        set bank [lindex [flash list] 0]
        set base [dict get $bank base]
        set size [dict get $bank size]
    } err]} {
        lappend bad "flash list failed: $err"
    } else {
        echo [format "flash bank 0    base 0x%08x  size %d" $base $size]
        if {$base != $LP_R_BASE || $size != $LP_R_SIZE} {
            lappend bad [format "flash bank 0 is 0x%08x/%d, expected 0x%08x/%d" \
                $base $size $LP_R_BASE $LP_R_SIZE]
        }
    }

    if {![file isfile $img]} {
        lappend bad "image $img not found"
    } elseif {[file size $img] != $LP_R_SIZE} {
        lappend bad "image size [file size $img] is not $LP_R_SIZE"
    }

    if {[llength $bad]} {
        foreach b $bad {
            echo "check failed: $b"
        }
        echo "LP_RESTORE_ABORT [lindex $bad 0]"
        return 0
    }
    echo "LP_RESTORE_CHECK_OK"
    return 1
}

# Read only. CPU keeps running; lp_restore.sh starts this session with a zero
# work area: verify_image reads flash back instead of loading a checksum
# routine into SRAM.
proc lp_restore_check {img} {
    global LP_R_BASE
    if {![lp_r_check_all $img ""]} {
        return
    }
    echo "comparing flash to image (read only)"
    if {[catch {verify_image $img $LP_R_BASE bin} err]} {
        echo "LP_RESTORE_FLASH_DIFFERS $err"
    } else {
        echo "LP_RESTORE_FLASH_MATCHES"
    }
}

# Halt CPU: reset halt first (stops firmware and peripherals before
# erase), plain halt as fallback. Return 1 when target reports halted.
proc lp_r_halted {} {
    if {[catch {[target current] curstate} st]} {
        return 0
    }
    return [expr {$st eq "halted"}]
}

proc lp_r_halt {} {
    if {[catch {reset halt} err]} {
        echo "  reset halt failed: $err"
    }
    if {![lp_r_halted]} {
        lp_r_retry 8 {halt 500}
    }
    return [lp_r_halted]
}

# Erase + write + verify. Every check from lp_r_check_all runs again in this
# session, chip UID included, before any flash command.
proc lp_restore_write {img u0 u1 u2} {
    global LP_R_BASE LP_R_ATTEMPTS
    foreach w [list $u0 $u1 $u2] {
        if {![regexp {^[0-9a-f]{8}$} $w]} {
            echo "LP_RESTORE_ABORT malformed UID word {$w}"
            return
        }
    }
    if {![lp_r_check_all $img "$u0 $u1 $u2"]} {
        return
    }
    for {set a 1} {$a <= $LP_R_ATTEMPTS} {incr a} {
        echo "write attempt $a of $LP_R_ATTEMPTS"
        if {![lp_r_halt]} {
            echo "  cpu not halted, flash untouched in this attempt"
            continue
        }
        echo "LP_RESTORE_ERASE_BEGIN"
        if {[catch {flash write_image erase $img $LP_R_BASE bin} err]} {
            echo "  write failed: $err"
            continue
        }
        set verified 0
        for {set v 1} {$v <= 3} {incr v} {
            if {![catch {verify_image $img $LP_R_BASE bin} err]} {
                set verified 1
                break
            }
            echo "  verify $v failed: $err"
        }
        if {!$verified} {
            continue
        }
        echo "LP_RESTORE_VERIFY_OK"
        if {[catch {reset run} err]} {
            echo "reset failed: $err; unplug and replug Launchpad USB"
        }
        echo "LP_RESTORE_WRITE_OK"
        return
    }
    echo "LP_RESTORE_WRITE_FAILED no verified write after $LP_R_ATTEMPTS attempts; cpu left halted"
}
