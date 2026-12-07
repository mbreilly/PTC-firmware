#!/usr/bin/env python3
"""Standalone command-line QC checks for a PTC under test.

Runs ON THE PTC (logged in as root), on either image:
  * the Yocto QC image (ptc-image-qc, I2C switch 0x70 owned by the pca954x
    driver, its channels show up as their own buses, e.g. 5 and 6), or
  * the older PetaLinux image (everything on bus 0, the script writes the
    I2C switch at 0x70 itself, like start_i2c / ecat_test1b).
It needs only python3, i2c-tools (i2cget/i2cset) and peek/poke, which are on
both images. Nothing is installed; copy it to /tmp and run it:

    scp ptc_qc_cli.py root@<ptc>:/tmp/        (or paste it over the serial port)
    python3 /tmp/ptc_qc_cli.py buses
    python3 /tmp/ptc_qc_cli.py all --serial PTC001

Sub-commands (see --help):
  buses      show which bus each sensor answers on (run this first)
  iv         PTC voltage/current sensors (LTC2945, 0x67-0x6f)
  temp       PTC temperature sensors (TMP117, 0x48-0x4b on both switch channels)
  eeprom     EEPROM unique ID (0x50, register 0xfa, 6 bytes)
  dip        crate address DIP switches (reg 67, 0x8002010c bits 31-24, inverted)
  timing     reset the timing endpoint and read its status (reg 65, 0x80020104)
  alert      ALERT test: forces each LTC2945 / TMP117 alert and checks that the
             FPGA sees it in reg 66 (0x80020108), then puts every sensor back
  led        OVER TEMP LED (reg 11 bit 1) or AUX/SPARE LED (reg 11 bit 0) on/off
  qciv       QC board sensors read from the PTC over the WIB I2C bus (bus 2)
  power      DC-DC converters on/off (regs 4-9, same as power_on_wib)
  all        buses, iv, temp, eeprom, dip, timing (no alert, no LEDs)

Every reading is printed and, with --serial, appended to /tmp/<serial>_cli.csv
(the root file system is in RAM on the QC image: copy the CSV off the PTC).

Register facts are from reference_design/src/top_RTL.v (master, 2026-12-04) and
the LTC2945 / TMP117 register maps. Not yet run on hardware: check the first
run by hand against the raw commands printed with --verbose.
"""

import argparse
import csv
import datetime
import glob
import os
import re
import subprocess
import sys
import time

BASE = 0x80020000


def reg_addr(n):
    return BASE + 4 * n


REG_TIMING_CTRL = reg_addr(1)     # 0x80020004
REG_XMC_LED = reg_addr(11)        # 0x8002002c  bit0 = AUX/SPARE LED (and XMC JTAG enable!), bit1 = OVER TEMP LED, bit8 = XMC reset_n
REG_SFP_STAT = reg_addr(64)       # 0x80020100
REG_TIMING_STAT = reg_addr(65)    # 0x80020104
REG_ALERTS = reg_addr(66)         # 0x80020108
REG_DIP = reg_addr(67)            # 0x8002010c

MUX_ADDR = 0x70
CH_MAIN = 3   # switch value 0x08: 12 V sensors 0x67-0x6d, 48 V sensor 0x6e, temps 0x48-0x4b, EEPROM
CH_AUX = 2    # switch value 0x04: 2.5 V (0x6e) and 3.3 V (0x6f) sensors, temps 0x48-0x4b

VERBOSE = False
RESULTS = []

# ---------------------------------------------------------------- helpers


def run(cmd, check=True):
    if VERBOSE:
        print("  $ " + " ".join(cmd))
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True)
    if check and p.returncode != 0:
        raise RuntimeError("%s failed: %s" % (" ".join(cmd), p.stderr.strip()))
    return p.stdout.strip()


def peek(addr):
    out = run(["peek", "0x%08x" % addr])
    m = re.search(r"0x[0-9a-fA-F]+", out)
    if not m:
        raise RuntimeError("peek 0x%08x gave %r" % (addr, out))
    return int(m.group(0), 16)


def poke(addr, val):
    run(["poke", "0x%08x" % addr, "0x%08x" % val])


def i2c_word(bus, dev, reg):
    """i2cget word, swapped back to the chip's MSB-first order."""
    out = run(["i2cget", "-y", str(bus), "0x%02x" % dev, "0x%02x" % reg, "w"])
    v = int(out, 16)
    return ((v & 0xff) << 8) | (v >> 8)


def i2c_byte(bus, dev, reg):
    return int(run(["i2cget", "-y", str(bus), "0x%02x" % dev, "0x%02x" % reg]), 16)


def i2c_set_byte(bus, dev, reg, val):
    run(["i2cset", "-y", str(bus), "0x%02x" % dev, "0x%02x" % reg, "0x%02x" % val])


def i2c_set_word_msb(bus, dev, reg, val):
    """Write a 16-bit register MSB first (i2cset 'w' sends the LSB first)."""
    swapped = ((val & 0xff) << 8) | (val >> 8)
    run(["i2cset", "-y", str(bus), "0x%02x" % dev, "0x%02x" % reg, "0x%04x" % swapped, "w"])


def record(test, item, value, unit, limits, result):
    RESULTS.append({"time": datetime.datetime.now().isoformat(timespec="seconds"),
                    "test": test, "item": item, "value": value, "unit": unit,
                    "limits": limits, "result": result})
    print("  %-10s %-24s %12s %-4s %-18s %s" % (test, item, value, unit, limits, result))


def judge(value, lo, hi):
    if value is None:
        return "FAIL"
    return "PASS" if lo <= value <= hi else "FAIL"


# ---------------------------------------------------------------- bus map


class Buses(object):
    """Finds the bus for each I2C switch channel on either image."""

    def __init__(self, main=None, aux=None, old=None):
        self.mux_children = {}
        for path in glob.glob("/sys/bus/i2c/devices/i2c-*/name"):
            try:
                name = open(path).read().strip()
            except OSError:
                continue
            m = re.search(r"mux \(chan_id (\d+)\)", name)
            if m:
                bus = int(re.search(r"i2c-(\d+)", path).group(1))
                self.mux_children[int(m.group(1))] = bus
        if old is None:
            old = not self.mux_children and main is None and aux is None
        self.old = old
        self.main = main
        self.aux = aux
        if self.main is None:
            self.main = 0 if old else self.mux_children.get(CH_MAIN)
        if self.aux is None:
            self.aux = 0 if old else self.mux_children.get(CH_AUX)

    def describe(self):
        if self.old:
            return ("older image mode: bus 0, the script switches 0x70 itself "
                    "(0x08 = main channel, 0x04 = aux channel)")
        return ("Yocto mode: I2C switch channels are buses %s; main channel (3) = bus %s, "
                "aux channel (2) = bus %s" % (self.mux_children, self.main, self.aux))

    def select(self, chan):
        """Return the bus to use for a switch channel, switching it if needed."""
        if self.old:
            run(["i2cset", "-y", "-r", "0", "0x%02x" % MUX_ADDR, "0x%02x" % (1 << chan)], check=False)
            time.sleep(0.05)
            return 0
        bus = self.main if chan == CH_MAIN else self.aux
        if bus is None:
            raise RuntimeError("no bus found for I2C switch channel %d; pass --main-bus/--aux-bus" % chan)
        return bus


def take_switches_out_of_reset():
    # same as start_i2c / ecat_test1b: reg 0 = 0x201
    try:
        poke(reg_addr(0), 0x201)
    except RuntimeError as e:
        print("  warning: " + str(e))


# ---------------------------------------------------------------- tests

# (switch channel, address, name, sense resistor ohms, Vmin, Vmax, Imax or None)
LTC2945 = [
    (CH_MAIN, 0x67, "WIB0 12V", 0.005, 12.00, 12.35, None),
    (CH_MAIN, 0x68, "WIB1 12V", 0.005, 12.00, 12.35, None),
    (CH_MAIN, 0x69, "WIB2 12V", 0.005, 12.00, 12.35, None),
    (CH_MAIN, 0x6a, "WIB3 12V", 0.005, 12.00, 12.35, None),
    (CH_MAIN, 0x6b, "WIB4 12V", 0.005, 12.00, 12.35, None),
    (CH_MAIN, 0x6c, "WIB5 12V", 0.005, 12.00, 12.35, None),
    (CH_MAIN, 0x6d, "SoM 12V", 0.005, 12.00, 12.35, 2.0),
    (CH_MAIN, 0x6e, "48V input", 0.0025, 40.0, 56.0, None),
    (CH_AUX, 0x6e, "2.5V local", 0.020, 2.40, 2.60, 2.0),
    (CH_AUX, 0x6f, "3.3V local", 0.020, 3.20, 3.40, 2.0),
]
# reg 66 bit for each sensor's ALERT line (top_RTL.v)
ALERT_BIT = {(CH_MAIN, 0x67): 0, (CH_MAIN, 0x68): 1, (CH_MAIN, 0x69): 2, (CH_MAIN, 0x6a): 3,
             (CH_MAIN, 0x6b): 4, (CH_MAIN, 0x6c): 5, (CH_MAIN, 0x6d): 6,
             (CH_MAIN, 0x6e): 24, (CH_AUX, 0x6e): 8, (CH_AUX, 0x6f): 9}
TEMPS = [(CH_MAIN, a) for a in (0x48, 0x49, 0x4a, 0x4b)] + [(CH_AUX, a) for a in (0x48, 0x49, 0x4a, 0x4b)]


def read_ltc2945(bus, addr, r_sense):
    vin = (i2c_word(bus, addr, 0x1e) >> 4) * 0.025
    amps = (i2c_word(bus, addr, 0x14) >> 4) * 25e-6 / r_sense
    return vin, amps


def cmd_iv(b, args):
    print("PTC IV sensors (" + b.describe() + ")")
    load = args.load
    for chan, addr, name, r, vlo, vhi, imax in LTC2945:
        try:
            bus = b.select(chan)
            v, i = read_ltc2945(bus, addr, r)
        except (RuntimeError, ValueError) as e:
            record("iv", "%s 0x%02x" % (name, addr), "n/a", "", "", "FAIL (%s)" % e)
            continue
        record("iv", "%s 0x%02x V" % (name, addr), "%.3f" % v, "V", "%.2f-%.2f" % (vlo, vhi), judge(v, vlo, vhi))
        if imax is not None:
            record("iv", "%s 0x%02x I" % (name, addr), "%.3f" % i, "A", "<= %.1f" % imax, judge(i, 0, imax))
        elif name.startswith("WIB") and load == 25:
            record("iv", "%s 0x%02x I" % (name, addr), "%.3f" % i, "A", "1.4-1.6 (25%)", judge(i, 1.4, 1.6))
        else:
            record("iv", "%s 0x%02x I" % (name, addr), "%.3f" % i, "A", "record", "INFO")


def cmd_temp(b, args):
    print("PTC temperature sensors (TMP117), room = %s C" % args.room)
    for chan, addr in TEMPS:
        label = "%s 0x%02x" % ("main" if chan == CH_MAIN else "aux", addr)
        try:
            bus = b.select(chan)
            dev_id = i2c_word(bus, addr, 0x0f)
            raw = i2c_word(bus, addr, 0x00)
            if raw & 0x8000:
                raw -= 0x10000
            t = raw * 0.0078125
        except (RuntimeError, ValueError) as e:
            record("temp", label, "n/a", "C", "", "FAIL (%s)" % e)
            continue
        if (dev_id & 0x0fff) != 0x0117:
            note = " (ID 0x%04x, not a TMP117?)" % dev_id
        else:
            note = ""
        if args.room is not None:
            res = judge(t, args.room - 5, args.room + 5)
            lim = "%.0f+-5" % args.room
        else:
            res, lim = ("PASS" if 15 <= t <= 40 else "FAIL"), "15-40"
        record("temp", label, "%.2f" % t, "C", lim, res + note)


def cmd_eeprom(b, args):
    print("EEPROM 0x50, register 0xfa, 6 bytes")
    bus = b.select(CH_MAIN)
    if args.eeprom_bus is not None:
        bus = args.eeprom_bus
    try:
        out = run(["i2cget", "-y", str(bus), "0x50", "0xfa", "i", "6"])
        hexid = "".join(x[2:] for x in out.split())
        int(hexid, 16)
        ok = len(hexid) == 12 and hexid not in ("ffffffffffff", "000000000000")
        record("eeprom", "unique ID (bus %d)" % bus, hexid, "hex", "12 hex digits", "PASS" if ok else "FAIL")
    except (RuntimeError, ValueError) as e:
        record("eeprom", "unique ID (bus %d)" % bus, "n/a", "", "", "FAIL (%s)" % e)


def cmd_dip(b, args):
    raw = peek(REG_DIP)
    inv = (~(raw >> 24)) & 0xff
    bits = "".join(str((inv >> i) & 1) for i in range(8))
    print("Crate address DIP switches, switch 1 first (1 = ON): " + bits)
    if raw == 0:
        print("  reg 67 reads 0x00000000: PTC firmware older than 2026-12-04 has no DIP read-back;"
              " every switch would show ON.")
    expect = args.expect
    if expect is None:
        record("dip", "switches", bits, "", "record", "INFO")
    else:
        record("dip", "switches", bits, "", expect, "PASS" if bits == expect else "FAIL")


STAT_TEXT = {0x0: "in reset / starting", 0x1: "waiting for SFP signal", 0x2: "waiting for CDR lock",
             0x3: "waiting for comma alignment", 0x4: "waiting for 8b10b decode",
             0x5: "waiting for phase adjust", 0x6: "waiting for time stamp",
             0x7: "time stamp received, waiting", 0x8: "READY",
             0xc: "error in RX", 0xd: "time stamp error", 0xe: "PHY error after lock"}


def cmd_timing(b, args):
    print("Timing endpoint (setup_timing sequence, then status of reg 65)")
    sfp = peek(REG_SFP_STAT)
    for n in range(3):
        f = (sfp >> (8 * n)) & 7
        print("  SFP%d: TX_FAULT=%d LOS=%d PRESENT_N=%d   (want 0 0 0 on the timing SFP)" %
              (n, f & 1, (f >> 1) & 1, (f >> 2) & 1))
    poke(REG_TIMING_CTRL, 0x00010400)   # PTC SFP as timing source, endpoint in reset
    time.sleep(1)
    poke(REG_TIMING_CTRL, 0x00010000)   # endpoint out of reset
    stat = None
    for _ in range(int(args.wait * 2)):
        time.sleep(0.5)
        v = peek(REG_TIMING_STAT)
        stat = (v >> 24) & 0xf
        if stat == 0x8:
            break
    lock = (v >> 28) & 1
    print("  reg 65 = 0x%08x: endpoint status 0x%x (%s), lock %d, BP_IO 0x%02x, WIB_RX_SEL %d" %
          (v, stat, STAT_TEXT.get(stat, "?"), lock, (v >> 8) & 0x3f, (v >> 16) & 7))
    record("timing", "reg 65", "0x%08x" % v, "hex", "0x18xxxxxx", "PASS" if stat == 8 and lock else "FAIL")


def cmd_alert(b, args):
    print("ALERT test: force each sensor's alert, look for it in reg 66 (0x80020108), restore")
    base = peek(REG_ALERTS)
    print("  reg 66 before: 0x%08x" % base)
    for chan, addr, name, r, vlo, vhi, imax in LTC2945:
        bit = ALERT_BIT[(chan, addr)]
        label = "%s 0x%02x" % (name, addr)
        bus = old_alert = old_thr = None
        try:
            bus = b.select(chan)
            old_alert = i2c_byte(bus, addr, 0x01)
            old_thr = i2c_word(bus, addr, 0x24)
            i2c_set_word_msb(bus, addr, 0x24, 0x0010)  # max VIN threshold ~0 V
            i2c_set_byte(bus, addr, 0x01, 0x08)        # ALERT pin on max-VIN fault
            time.sleep(0.3)
            fault = i2c_byte(bus, addr, 0x03)
            during = peek(REG_ALERTS)
        except (RuntimeError, ValueError) as e:
            record("alert", label, "n/a", "", "", "FAIL (%s)" % e)
            continue
        finally:
            if bus is not None and old_thr is not None:
                for step in ((i2c_set_byte, 0x01, 0x00), (i2c_set_word_msb, 0x24, old_thr or 0xfff0),
                             (i2c_set_byte, 0x03, 0x00), (i2c_set_byte, 0x01, old_alert or 0)):
                    try:
                        step[0](bus, addr, step[1], step[2])  # restore; 0x03 <- 0 clears the latched fault
                    except RuntimeError as e:
                        print("  RESTORE FAILED for 0x%02x reg 0x%02x: %s (power-cycle the PTC)" % (addr, step[1], e))
        time.sleep(0.2)
        after = peek(REG_ALERTS)
        changed = ((during ^ base) >> bit) & 1
        released = not (((after ^ base) >> bit) & 1)
        ok = bool(fault & 0x08) and changed and released
        record("alert", label + " bit %d" % bit,
               "%d->%d->%d" % ((base >> bit) & 1, (during >> bit) & 1, (after >> bit) & 1),
               "", "flips, then back", ("PASS" if ok else "FAIL") +
               ("" if fault & 0x08 else " (sensor fault bit not set)"))
    # TMP117: high limit to 0 C makes every sensor alert (all eight, one at a time)
    for chan, addr in TEMPS:
        label = "%s 0x%02x" % ("temp main" if chan == CH_MAIN else "temp aux", addr)
        try:
            bus = b.select(chan)
            old_hi = i2c_word(bus, addr, 0x02)
            i2c_set_word_msb(bus, addr, 0x02, 0x0000)
            time.sleep(1.2)  # one TMP117 conversion cycle (default 1 s)
            during = peek(REG_ALERTS)
            i2c_set_word_msb(bus, addr, 0x02, old_hi)
            time.sleep(1.2)
            i2c_word(bus, addr, 0x01)  # reading config clears the alert flag in alert mode
            after = peek(REG_ALERTS)
        except (RuntimeError, ValueError) as e:
            record("alert", label, "n/a", "", "", "FAIL (%s)" % e)
            continue
        bits = [k for k in (16, 17, 18) if ((during ^ base) >> k) & 1]
        back = ((after ^ base) >> 16) & 7 == 0
        record("alert", label + " OVER_TEMP", "bits %s" % (bits or "none"), "",
               "one of 16-18 flips", "PASS" if bits and back else "FAIL")
    print("  reg 66 after: 0x%08x (should equal the value before)" % peek(REG_ALERTS))
    print("  Note: the OVER TEMP LED is NOT driven by these alerts in top_RTL.v; it is reg 11 bit 1"
          " (python3 ptc_qc_cli.py led overtemp on).")


def cmd_led(b, args):
    v = peek(REG_XMC_LED)
    if args.which == "overtemp":
        mask = 0x2
    else:
        mask = 0x1
        if args.state == "on":
            print("  WARNING: reg 11 bit 0 also takes the XMC JTAG pins out of tri-state; bit 8 is set"
                  " too so the XMC is not held in reset. Do the AUX LED check after the EtherCAT test.")
            v |= 0x100
    v = (v | mask) if args.state == "on" else (v & ~mask)
    if args.which == "aux" and args.state == "off":
        v &= ~0x100
    poke(REG_XMC_LED, v)
    print("  reg 11 (0x8002002c) = 0x%08x; look at the %s LED" % (v, "OVER TEMP" if mask == 2 else "AUX"))


def cmd_qciv(b, args):
    """QC board LTC2945s through the WIB I2C bus (as qc_iv_sensors.py): WIB n = mux 0x70+n, sensor 0x6c-n."""
    print("QC board IV sensors on bus %d (mux 0x70+n, sensor 0x6c-n)" % args.wib_bus)
    for n in range(6):
        mux, dev = 0x70 + n, 0x6c - n
        try:
            run(["i2cset", "-y", str(args.wib_bus), "0x%02x" % mux, "0x01"])
            time.sleep(0.05)
            v, i = read_ltc2945(args.wib_bus, dev, 0.005)
        except (RuntimeError, ValueError) as e:
            record("qciv", "WIB%d" % n, "n/a", "", "", "FAIL (%s)" % e)
            continue
        finally:
            run(["i2cset", "-y", str(args.wib_bus), "0x%02x" % mux, "0x00"], check=False)
        record("qciv", "WIB%d V" % n, "%.3f" % v, "V", "12.00-12.35", judge(v, 12.0, 12.35))
        if args.load == 25:
            record("qciv", "WIB%d I" % n, "%.3f" % i, "A", "1.4-1.6 (25%)", judge(i, 1.4, 1.6))
        else:
            record("qciv", "WIB%d I" % n, "%.3f" % i, "A", "record", "INFO")


def cmd_power(b, args):
    which = range(6) if args.converter == "all" else [int(args.converter)]
    for n in which:
        poke(reg_addr(4 + n), 1 if args.state == "on" else 0)
        print("  converter %d (WIB%d) %s: poke 0x%08x" % (n, n, args.state, reg_addr(4 + n)))


def cmd_buses(b, args):
    print(b.describe())
    for path in sorted(glob.glob("/dev/i2c-*"), key=lambda p: int(p.split("-")[-1])):
        print("  " + path)
    for chan in (CH_MAIN, CH_AUX):
        try:
            bus = b.select(chan)
        except RuntimeError as e:
            print("  channel %d: %s" % (chan, e))
            continue
        found = []
        for addr in (0x48, 0x49, 0x4a, 0x4b, 0x50, 0x67, 0x68, 0x69, 0x6a, 0x6b, 0x6c, 0x6d, 0x6e, 0x6f):
            p = subprocess.run(["i2cget", "-y", str(bus), "0x%02x" % addr, "0x00"],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if p.returncode == 0:
                found.append("0x%02x" % addr)
        print("  channel %d (%s) -> bus %d answers at: %s" %
              (chan, "main" if chan == CH_MAIN else "aux", bus, " ".join(found) or "nothing"))
    print("  expect main: 0x48-0x4b 0x50 0x67-0x6e;  aux: 0x48-0x4b 0x6e 0x6f")


def main():
    global VERBOSE
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serial", help="PTC serial (e.g. PTC001): results go to /tmp/<serial>_cli.csv")
    ap.add_argument("--main-bus", type=int, help="bus of I2C switch channel 3 (0x08); default: found in sysfs")
    ap.add_argument("--aux-bus", type=int, help="bus of I2C switch channel 2 (0x04); default: found in sysfs")
    ap.add_argument("--old-image", action="store_true", help="force older PetaLinux mode (bus 0, script switches 0x70)")
    ap.add_argument("--verbose", "-v", action="store_true", help="print every i2c/peek/poke command")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("buses")
    p = sub.add_parser("iv"); p.add_argument("--load", type=int, choices=[0, 25])
    p = sub.add_parser("temp"); p.add_argument("--room", type=float, help="room temperature in C")
    p = sub.add_parser("eeprom"); p.add_argument("--eeprom-bus", type=int)
    p = sub.add_parser("dip"); p.add_argument("--expect", help="e.g. 10000000 when only switch 1 is ON")
    p = sub.add_parser("timing"); p.add_argument("--wait", type=float, default=5.0)
    sub.add_parser("alert")
    p = sub.add_parser("led"); p.add_argument("which", choices=["overtemp", "aux"]); p.add_argument("state", choices=["on", "off"])
    p = sub.add_parser("qciv"); p.add_argument("--wib-bus", type=int, default=2); p.add_argument("--load", type=int, choices=[0, 25])
    p = sub.add_parser("power"); p.add_argument("converter", help="0-5 or all"); p.add_argument("state", choices=["on", "off"])
    p = sub.add_parser("all"); p.add_argument("--room", type=float); p.add_argument("--load", type=int, choices=[0, 25])
    args = ap.parse_args()
    VERBOSE = args.verbose
    if not args.cmd:
        ap.print_help()
        return 1

    take_switches_out_of_reset()
    b = Buses(args.main_bus, args.aux_bus, True if args.old_image else None)

    if args.cmd == "all":
        args.eeprom_bus, args.expect, args.wait = None, None, 5.0
        for f in (cmd_buses, cmd_iv, cmd_temp, cmd_eeprom, cmd_dip, cmd_timing):
            try:
                f(b, args)
            except RuntimeError as e:
                print("  %s stopped: %s" % (f.__name__, e))
    else:
        globals()["cmd_" + args.cmd](b, args)

    if args.serial and RESULTS:
        path = "/tmp/%s_cli.csv" % args.serial
        new = not os.path.exists(path)
        with open(path, "a") as f:
            w = csv.DictWriter(f, fieldnames=["serial"] + list(RESULTS[0].keys()))
            if new:
                w.writeheader()
            for r in RESULTS:
                r = dict(r); r["serial"] = args.serial
                w.writerow(r)
        print("results appended to " + path)
    fails = [r for r in RESULTS if r["result"].startswith("FAIL")]
    if RESULTS:
        print("%d readings, %d FAIL" % (len(RESULTS), len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
