# WIB emulation: bench test with expected output

This is how to check the QC board's WIB emulation firmware on real hardware, step by step.
Every command below is shown with the output it should print. The outputs were produced by
simulating the QC firmware (`qc_firmware/src/top_RTL.v`, `wib_i2c_emul.v`) together with a
model of the PTC side, in `qc_firmware/sim/bench_expected_tb.v`. Regenerate them with:

    qc_firmware/sim/run_bench_expected.sh      # writes qc_firmware/sim/expected/bench_expected.txt

Prompts show where to type: `root@qc` is the QC board, `root@ptc` the PTC under test,
`timing-pc$` the PC running the timing master (`dtsbutler`).

## What is simulated and what is not

| Value | Where it comes from |
|---|---|
| Every QC register read (reg 65-70, 125, 127) | Simulated: real QC RTL |
| PTC `peek 0x80020104` bits [13:8] BP_IO and [18:16] WIB_RX_SEL | Simulated QC lines into a model of the PTC: 74x148 encoder, highest low slot n gives WIB_RX_SEL = 7 - n, none gives 7. Bit layout taken from the PTC firmware (`reference_design/src/top_RTL.v`, reg 65); 7 - n from the PTC schematic; agrees with the idle value 0x18073f00 in the QC procedure |
| PTC reg 65 top byte 0x18 (PTC timing locked) | Assumed: the PTC was locked first (procedure 5.5.4 RX test) |
| QC timing lock 0x18000000 | Stub: the timing endpoint IP is replaced by a stub that reports status 8. The simulation proves the register path only. The value is the one the QC procedure expects |
| Crate address 0xA5 | Assumed PTC DIP setting. Use whatever the DIP is set to |
| Round trip ~100 ticks, load 1.5 A | From the QC procedure, not simulated |
| I2C answers | Simulated: real I2C slave RTL driven by a 100 kHz master that does what i2c-tools does |

## Before you start

1. Build the QC firmware from this branch: in Vivado, `source qc_firmware/scripts/create_project.tcl`,
   generate the bitstream, and export it to the QC board the same way the current QC image was made
   (BOOT.BIN on the QC board's SD card). Step 1 below tells you whether the new image is running.
2. PTC and QC board mated, both booted, 48 V and 24 V on. The PTC must leave its own reg 1 bit 3
   (`wib_pe_soc_en`) at 0, so its 74x148 drives the TX MUX. `setup_timing.py` does that.
3. For steps 7 and 8 only: timing master running (`dtsbutler ... io MST_FMC reset`, `synctime`,
   `io EPT_0 reset`, `control-timestamp-broadcast`, procedure 5.5.1) and the PTC locked:

        root@ptc:~# python3 setup_timing.py
        root@ptc:~# poke 0x80020004 0x00010400
        root@ptc:~# poke 0x80020004 0x00010000
        root@ptc:~# peek 0x80020104
        0x18073f00

### If the PTC runs David Drobner's Yocto image (github.com/ddrobner/meta-ptc)

That image changes only the PTC's Linux, not the QC board, so the QC board commands stay as written.
On the PTC the scripts are installed without `.py` (`setup_timing`, `power_on_wib`, `start_i2c`),
and its device tree puts the PCA9546 mux at 0x70 under Linux, so the old bus 0 is split into
mux channel buses (David's qc_soft commits of 2026-12-03 moved the temperature test to bus 5 and the
EEPROM to bus 6). The WIB bus stays 2: his `start_i2c` still talks to the WIBs with `-y 2`.
If step 11 finds nothing, check with `i2cdetect -l`.
`peek`, `poke`, the register map at 0x80020000 and the reg 65 layout are the same.

## 1. The QC board runs the WIB emulation build

    root@qc:~# peek 0x800201f4
    0x51430003
    root@qc:~# peek 0x800201fc
    0xdeadbeef

Proves: the new bitstream is loaded. Anything other than 0x5143xxxx means the old QC image is still running.

## 2. Priority lines while the QC driver is still off

    root@qc:~# poke 0x80020030 0x0000003f
    root@ptc:~# peek 0x80020104
    0x18073f00
    root@qc:~# poke 0x80020030 0x00000000

The QC firmware pulls all six lines low, but its level translator U11 is off at power up (pull-up on
its OE), so the PTC still sees all six high (0x3f) and WIB_RX_SEL 7. Proves: the QC board does not
disturb the PTC before it is told to.

## 3. Turn on the BP_IO driver (U11) and the crate address buffer (U10)

    root@qc:~# poke 0x80020000 0x00810000
    root@ptc:~# peek 0x80020104
    0x18073f00

All lines idle high: nothing asks to transmit yet.

## 4. Each priority line, one at a time

| QC command | PTC `peek 0x80020104` | BP_IO seen | WIB_RX_SEL |
|---|---|---|---|
| `poke 0x80020030 0x00000001` | `0x18073e00` | 111110 | 7 (slot 0 maps to input 7) |
| `poke 0x80020030 0x00000002` | `0x18063d00` | 111101 | 6 |
| `poke 0x80020030 0x00000004` | `0x18053b00` | 111011 | 5 |
| `poke 0x80020030 0x00000008` | `0x18043700` | 110111 | 4 |
| `poke 0x80020030 0x00000010` | `0x18032f00` | 101111 | 3 |
| `poke 0x80020030 0x00000020` | `0x18021f00` | 011111 | 2 |

Proves: each of the six QC lines reaches the right PTC pin through U11 and the backplane connector,
and the PTC's encoder decodes it. A line stuck high or swapped with a neighbour shows up here.
Slot 0 gives the same WIB_RX_SEL as idle (7); the BP_IO bits still show it.

## 5. Two lines at once: the highest slot wins

    root@qc:~# poke 0x80020030 0x00000012
    root@ptc:~# peek 0x80020104
    0x18032d00          # lines 1 and 4 low: WIB_RX_SEL 3 (slot 4), not 6 (slot 1)
    root@qc:~# poke 0x80020030 0x00000021
    root@ptc:~# peek 0x80020104
    0x18021e00          # lines 0 and 5 low: WIB_RX_SEL 2 (slot 5)
    root@qc:~# poke 0x80020030 0x00000000
    root@ptc:~# peek 0x80020104
    0x18073f00

Proves: the encoder's priority order, without needing the timing master.

## 6. Crate address

    root@qc:~# peek 0x8002010c
    0x000001a5

Bit 8 = U10 enabled, low byte = the crate address the PTC drives. The low byte must equal the PTC's
DIP setting (0xA5 here). Flip one switch at a time to check each of the 8 bits.

## 7. Timing lock on each emulated WIB (procedure 5.5.4, all six slots)

For slot n = 0 to 5:

    root@qc:~# poke 0x8002002c 0x0000000n     # emulate WIB n: U14 picks the PTC's timing output n
    root@qc:~# poke 0x80020004 0x00000400     # endpoint reset
    root@qc:~# poke 0x80020004 0x00000000
    root@qc:~# peek 0x80020104
    0x18000000

Or in one go:

    root@qc:~# python3 wib_emulation.py lock all
    WIB 0: reg 65 = 0x18000000  PASS
    ...
    WIB 5: reg 65 = 0x18000000  PASS

Proves: the PTC's timing fan-out reaches every WIB slot. A slot that stays at 0x0n000000 (no bit 28)
has no timing on that BP.SYS_CLK pair. Only this step and step 8 need the timing master.

## 8. Round trip through slot 2

    root@qc:~# poke 0x8002002c 0x00000002
    root@qc:~# peek 0x80020114
    0x00003f12          # BP_IO 0x3f, tx_dis 1 (endpoint not transmitting), slot 2
    timing-pc$ dtsbutler -c local.xml mst MST_FMC align toggle-tx 0 --on
    root@qc:~# peek 0x80020114
    0x00003b02          # tx_dis 0: endpoint transmits, line 2 low
    root@ptc:~# peek 0x80020104
    0x18053b00          # PTC selects input 5 = SYS_CMD 2
    timing-pc$ dtsbutler -c local.xml mst MST_FMC align measure-delay 0
                        # ~100 ticks (procedure); the PTC's front panel TX LED blinks

Proves the whole path: timing master -> PTC SFP -> fan-out slot 2 -> QC endpoint -> QC TX on
SYS_CMD_P/N2 -> PTC encoder and MUX -> PTC SFP -> timing master. Repeat with other slots
(`select n`). `python3 wib_emulation.py priority 2` walks through the "other slot wins" case.

## 9. Load PWM, converter 0 at 25 %

    root@qc:~# poke 0x8002004c 0x00000316     # reset + enable, duty 2, divider 6
    root@qc:~# poke 0x8002004c 0x00000216     # release reset
    # scope on PWM5 (TP41): period 480 ns (2.083 MHz), high ~120 ns, duty 25 %
    # converter 0 load current ~1.5 A (procedure)

Converter n is at `0x8002004c - 4n` (PWM5 drives converter 0, PWM0 drives converter 5).

## 10. LOAD_EN turns the gate driver off

    root@qc:~# poke 0x80020034 0x00000100     # drive LOAD_EN[5:0] = 000000
    # load current drops to ~0 A while PWM keeps running
    root@qc:~# poke 0x80020034 0x00000000     # release: board pull-ups turn them back on
    # load current back to ~1.5 A
    root@qc:~# poke 0x8002004c 0x00000000     # PWM off

## 11. WIB I2C: the PTC reads each emulated WIB

On the PTC, `poke 0x80020000 0x201` first, to turn on its WIB I2C buffer. Bus 2 is the WIB bus.

    root@qc:~# poke 0x80020054 0x00000000
    root@ptc:~# i2cget -y 2 0x3a 0x06
    Error: Read failed            # QC slaves off: nothing at 0x38-0x3d
    root@qc:~# poke 0x80020054 0x00000001
    root@ptc:~# i2cdetect -y -r 2
         0  1  2  3  4  5  6  7  8  9  a  b  c  d  e  f
    00:          -- -- -- -- -- -- -- -- -- -- -- -- --
    10: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
    20: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
    30: -- -- -- -- -- -- -- -- 38 39 3a 3b 3c 3d -- --
    40: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
    50: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
    60: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
    70: -- -- -- -- -- -- -- --
    root@ptc:~# i2cget -y 2 0x3a 0x06
    0xbe
    root@ptc:~# i2cget -y 2 0x3a 0x07
    0xba
    root@ptc:~# i2cget -y 2 0x38 0x04     # {crate[4:0], slot}: 0x28 0x29 0x2a 0x2b 0x2c 0x2d for 0x38..0x3d
    0x28
    root@ptc:~# i2cget -y 2 0x3b 0x05     # {111, crate[9:5]}
    0xe5
    root@ptc:~# i2cset -y 2 0x3a 0x00 0x03
    root@ptc:~# i2cget -y 2 0x3a 0x00
    0x03
    root@ptc:~# i2cget -y 2 0x39 0x00     # other slots keep their own registers
    0x00
    root@qc:~# peek 0x80020118
    0x0003011d          # last reg 0 write 0x03, last slot 1, 0x1d = 29 address matches (incl. i2cdetect)

If anything else answers on bus 2 (for example a MAX7357 at 0x70-0x77 on a real WIB), it will also
show in the grid. The match count depends on what was run since power up; the other fields do not.
The reg 4 values depend on the crate address (0xA5 here): bits [7:3] are crate[4:0].

Proves: the PTC's WIB I2C bus, its buffer, and U12 on the QC board, with the same register map a WIB answers.

## 12. Alerts and power good

    root@qc:~# peek 0x80020108
    0x00001800          # 3.3 V and 2.5 V power good, no alerts

Bits [9:8] and [10] read 1 on an alert, bit 0 on a 12 V IV alert.

## If a step fails

| Symptom | Look at |
|---|---|
| Step 1 not 0x5143xxxx | Old bitstream; rebuild and reload |
| Step 2 shows a line low | U11 enabled at power up (OE pull-up), or a short on that BP_IO line |
| Step 4 one line wrong | That BP_IO trace, U11, or the PTC's 74x148 input |
| Step 6 bit wrong | U10, the DIP switch, or that CRATE_ADDR line |
| Step 7 one slot unlocked | That BP.SYS_CLK pair, U14 input n, or the PTC fan-out |
| Step 8 no reply, BP_IO right | SYS_CMD_P/Nn path or the PTC's TX MUX |
| Step 11 no device | PTC `poke 0x80020000 0x201` missing, U12 / QC_EN, BP.WIB_SCL/SDA |
