# SPDX-License-Identifier: GPL-3.0-only
# READ-ONLY helpers for dumping a Launchpad Mini mk1 (STM32F103C8) over SWD.
#
# Deliberately contains NO erase/write/unlock/reset/option-byte commands.
# Never run `stm32f1x unlock`, `stm32f1x mass_erase`, `flash erase*`,
# `flash write*`, `program` or `stm32f1x options_write` on this device:
# removing read protection mass-erases the chip, including Novation's
# bootloader, and the stock firmware would be gone for good.

proc rd32 {addr} {
    return [lindex [read_memory $addr 32 1] 0]
}

proc rd16 {addr} {
    return [lindex [read_memory $addr 16 1] 0]
}

proc lp_identify {} {
    set idcode [rd32 0xE0042000]
    set devid  [expr {$idcode & 0xFFF}]
    set revid  [expr {($idcode >> 16) & 0xFFFF}]
    set flash_kb [rd16 0x1FFFF7E0]
    set uid [read_memory 0x1FFFF7E8 32 3]
    set obr  [rd32 0x4002201C]
    set wrpr [rd32 0x40022020]
    set rdp_active [expr {($obr >> 1) & 1}]
    set ob [read_memory 0x1FFFF800 16 8]

    echo [format "DBGMCU_IDCODE   0x%08x  (dev 0x%03x, rev 0x%04x; 0x410 = STM32F1 medium density)" $idcode $devid $revid]
    echo [format "flash size      %d KB (from 0x1FFFF7E0)" $flash_kb]
    echo [format "unique id       %08x %08x %08x" {*}$uid]
    echo [format "FLASH_OBR       0x%08x  RDPRT=%d  OPTERR=%d" $obr $rdp_active [expr {$obr & 1}]]
    echo [format "FLASH_WRPR      0x%08x  (1 bits = page group NOT write protected)" $wrpr]
    set obtxt ""
    foreach h $ob { append obtxt [format "%04x " $h] }
    echo "option bytes    $obtxt (RDP byte 0xA5 in low byte of first halfword = unprotected)"
    if {$rdp_active} {
        echo "RESULT: READ PROTECTION ACTIVE. Flash cannot be read over SWD. Stop here; do not unlock."
    } else {
        echo "RESULT: read protection OFF. A full flash dump is possible (run the dump step)."
    }
    # Peek at both vector tables; with RDP active these read as 0 or fault.
    if {[catch {
        echo [format "bootloader vec  SP=0x%08x  Reset=0x%08x  (0x08000000)" [rd32 0x08000000] [rd32 0x08000004]]
        echo [format "app vec         SP=0x%08x  Reset=0x%08x  (0x08003000)" [rd32 0x08003000] [rd32 0x08003004]]
    } err]} {
        echo "flash read failed: $err"
    }
    return $rdp_active
}

# Run a read with retries; a marginal SWD link drops out now and then and
# OpenOCD reconnects on the next access.
proc lp_retry {tries script} {
    for {set t 1} {$t <= $tries} {incr t} {
        if {![catch {uplevel 1 $script} err]} {
            return 1
        }
        echo "  attempt $t failed: $err"
        sleep 50
    }
    return 0
}

# Dump flash in small chunks, two full passes (a, b), each chunk retried.
# With halt=1 the CPU is halted first (stops LED/button scanning noise) and
# resumed at the end; halting changes no memory. The shell wrapper
# concatenates the chunks and compares the passes.
set LP_CHUNK 256

proc lp_dump {outdir {halt 1}} {
    global LP_CHUNK
    set rdp 1
    if {![lp_retry 8 {set rdp [lp_identify]}]} {
        echo "LP_DUMP_FAILED: could not identify chip"
        return
    }
    if {$rdp} {
        echo "LP_DUMP_FAILED: read protection active"
        return
    }
    set kb 0
    lp_retry 8 {set kb [rd16 0x1FFFF7E0]}
    if {$kb < 16 || $kb > 512} {
        echo "LP_DUMP_FAILED: implausible flash size $kb"
        return
    }
    if {$halt} {
        if {[lp_retry 8 {halt 500}]} {
            echo "cpu halted for the dump"
        } else {
            echo "could not halt cpu, dumping with it running"
        }
    }
    set nchunks [expr {$kb * 1024 / $LP_CHUNK}]
    file mkdir $outdir/chunks
    set ok 1
    foreach pass {a b} {
        echo [format "pass %s: %d x %d bytes from 0x08000000" $pass $nchunks $LP_CHUNK]
        for {set i 0} {$i < $nchunks && $ok} {incr i} {
            set addr [expr {0x08000000 + $i * $LP_CHUNK}]
            set f [format "%s/chunks/%s_%03d.bin" $outdir $pass $i]
            if {![lp_retry 12 {dump_image $f $addr $LP_CHUNK}]} {
                echo [format "LP_DUMP_FAILED: chunk %d (0x%08x) pass %s" $i $addr $pass]
                set ok 0
            }
        }
    }
    if {$ok} {
        lp_retry 8 {dump_image $outdir/option_bytes.bin 0x1FFFF800 16}
        lp_retry 8 {dump_image $outdir/system_info.bin 0x1FFFF7E0 32}
    }
    if {$halt} {
        if {[lp_retry 8 {resume}]} {
            echo "cpu resumed"
        } else {
            echo "could not resume cpu: unplug and replug the Launchpad USB"
        }
    }
    if {$ok} {
        echo "LP_DUMP_CHUNKS_OK $nchunks $LP_CHUNK"
    }
}
