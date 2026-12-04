# Building the QC board firmware (WIB emulation)

A short checklist for building `qc_firmware/` in Vivado and getting it onto the QC board.
The repo's main README has the full petalinux steps; this page only adds what is specific
to the QC build.

Tools: Vivado 2022.2 and petalinux 2022.2 on Linux (what the repo README uses). The part is
`xczu5ev-sfvc784-2-i` (Enclustra Mercury XU5). Pin constraints are in `src/Mercury_XU5_PE1.tcl`.

## 0. Optional: simulate first (no Vivado needed)

    sudo apt install iverilog
    qc_firmware/sim/run_wib_emulation_sim.sh      # ends with ALL PASS (60 checks)
    qc_firmware/sim/run_bench_expected.sh         # expected bench output

## 1. Create the project and build the bitstream

    git fetch origin claude/project-thread-3kryc7 && git checkout claude/project-thread-3kryc7
    cd qc_firmware
    vivado &                                      # start it from qc_firmware/
    # in the Tcl console:
    source ./scripts/create_project.tcl

Then **Generate Bitstream** (runs synthesis and implementation).

## 2. What to check before using the bitstream

These are the places where hand-written firmware most often goes wrong. Each takes a minute.

| Check | Where | What you want |
|---|---|---|
| Synthesis errors | Messages | None. Our new file is `src/wib_i2c_emul.v`; it must be in the source list |
| Critical warnings | Messages | No "port not found", "no PACKAGE_PIN", or "unconnected port" warning for SYS_CMD_P/N0..5, I2C_SCL/SDA, QC_EN, LOAD_EN0..5, VP2V5_PG, VP3V3_PG, LOAD_IV_ALERT |
| Pins | Implemented design > I/O Ports | SYS_CMD_P0..5 are outputs, LVDS. LOAD_EN0..5 and I2C_SDA are bidirectional |
| Timing | Report Timing Summary | WNS and WHS not negative |
| Utilisation | Report Utilization | Small increase over the old QC build (one I2C slave, a few muxes) |

Any of these failing is a real finding about the generated firmware: note it (a screenshot
of the message is enough) and it can be fixed.

## 3. Package and boot

Follow the repo README, "Building software" and "Booting software":
export hardware with the bitstream (`.xsa`), `petalinux-config --get-hw-description`,
`petalinux-build`, `petalinux-package --boot ... -o BOOT.bin`, then copy `BOOT.bin`,
`image.ub` and `boot.scr` to the BOOT partition of the QC board's SD card.

If only the FPGA logic changed and the QC board already boots its petalinux, rebuilding
BOOT.bin with the new bitstream and replacing only that file on the SD card is enough.

## 4. First check on the board

    root@qc:~# peek 0x800201f4
    0x51430003

Then run the bench test: `qc_firmware/doc/WIB_emulation_bench_test.md`.
