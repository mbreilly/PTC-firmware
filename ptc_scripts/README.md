# read_48v: PTC 48 V input current, voltage and power

A small script for the PTC's own Linux (David's Yocto image, meta-ptc
`ptc-scripts` recipe), in the same style as `start_i2c`.
`meta-ptc-0001-read_48v.patch` adds it to meta-ptc
(`git am` it in meta-ptc; it adds the file and two lines to `ptc-scripts.bb`).

```
read_48v                  one reading
read_48v --reset-peak     clear the chip's max/min first
read_48v --watch 1        once a second, Ctrl-C to stop
read_48v --csv --watch 1  CSV for a log or the QC spreadsheet
read_48v --max-amps 3     exit 1 if the peak current since the last reset is above 3 A
```

Example: `48V input:  48.00 V   1.23 A    59.0 W   (peak  3.50 A, min  0.96 A, V 47.60..48.40)`

## Why on the PTC and not in the QC board firmware

The 48 V current is measured on the PTC, and only the PTC's SoC can reach it.
Checked against the ptc4a_v1j netlist and the final BOM (2026-12-10c):

- UT2 LTC2945 senses across RT8 || RT9 (2 x 5 mOhm = 2.5 mOhm) between FT1 and
  VP48_IN. It sits on the PWR_SENSE bus, channel 3 of the TCA9546 UT16 (0x70).
- UT16's upstream bus goes only to the SoC (JT8.111/113, SOC_I2C, through
  RT102/RT104, fitted). The MCU link (RT105/RT106) is DNP.
- The I2C bus that reaches the QC board is the WIB bus: SoC JT12.120/122 ->
  UT29 -> RT114/RT115 -> JT16.32/34 -> QC J13.32/34. The only bridge from that
  bus to the sensor bus (UT25 + RT108/RT109, and RT112/RT113) is DNP.
- The QC board itself has no 48 V net and no monitor on its 24 V input.

So the QC board FPGA cannot read UT2. A PTC FPGA register is possible but would
need a second I2C master on the same bus as Linux's AXI IIC and the mux driver,
which is more risk than this script.

## What is confirmed and what is not

- Confirmed from netlist + BOM: the bus path above, the 2.5 mOhm shunt, and the
  address straps (ADR1 tied low by RB15, ADR0 open: RT10, RT11, RB16 DNP).
- Inferred: address 0x6E from those straps (LTC2945 table). It agrees with
  David's `start_i2c`, which already reads 0x6E with 2.5 mOhm.
- Inferred: the bus number. The script looks for the adapter named
  `i2c-N-mux (chan_id 3)` in sysfs. On the Yocto image it is bus 5 or 6: the
  netlist puts the TMP117s (UT8/9/12/28) and the ID EEPROM UT39 on channel 3
  too, and David's 2026-12-03 board_qc fixes read the TMP117s on bus 5 but the
  EEPROM on bus 6, so one of those is not channel 3 as wired.
  Use `--bus N` to force it, and `--raw-mux` on an image without the mux driver.
- Not run on hardware yet. Tried only against fake `i2cget`/`i2cset`.
  First run on a PTC: `i2cdetect -y 5` should show 0x6E (and 0x48-0x4A, 0x67-0x6D).

LSBs: current 25 uV / 2.5 mOhm = 10 mA (full scale 40.95 A), voltage 25 mV.
