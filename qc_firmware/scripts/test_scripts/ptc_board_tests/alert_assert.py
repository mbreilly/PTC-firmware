#!/usr/bin/env python3
"""PTC alert line test (procedure v1.4, I2C tests, "alert assert").

For every LTC2945 current/voltage monitor on the PTC this script:
  1. saves the monitor's ALERT enable register (0x01) and its maximum VIN
     threshold (0x24/0x25),
  2. enables the VIN-overvalue alert (ALERT bit 3) and sets the maximum VIN
     threshold to almost zero, so the monitor must pull its ALERT pin low,
  3. checks the monitor's STATUS register (0x02) shows VIN overvalue and that
     the FPGA sees the alert line in register 66 (0x80020108),
  4. puts the saved values back, clears the latched fault (0x03) and checks
     the alert line in register 66 drops again.

Monitors tested (from the PTC schematic and netlist):
  switch channel 3 (TCA9546 0x70, value 0x08):
      0x67..0x6d  12 V outputs WIB0..WIB5 and the SoM  -> reg 66 bits 0..6
      0x6e        48 V input (UT2)                     -> reg 66 bit 24
  switch channel 2 (value 0x04):
      0x6e        2.5 V (UT17)                         -> reg 66 bit 8
      0x6f        3.3 V (UT23)                         -> reg 66 bit 9
The 0x67+n -> bit n order is read from the netlist rail numbering; if a
board shows a different bit, the script reports which one it saw.

Register 66 bits are the inverted open-drain alert pins (reference_design
top_RTL.v: reg bit = ~ALERT), so a bit reads 1 while the alert is asserted.

Works on both PTC images:
  * David's Yocto image: the kernel's pca954x driver owns the switch at 0x70
    and each channel is its own I2C bus ("i2c-N-mux (chan_id C)"); the script
    finds those buses in /sys.
  * The old SD-boot image: no mux driver, so the script selects the channel by
    writing the switch on bus 0, as ecat_test1b does.
Use --bus2/--bus3 to force bus numbers, and --dry-run to print the commands
without touching the hardware.

Exit code 0 when every monitor passes, 1 otherwise.

Fixes over the earlier version: it read register 65 (0x80020104) instead of 66,
treated a 0 as "alert" (the bits are inverted in firmware), never enabled the
LTC2945 ALERT pin (register 0x01), skipped 0x6c and the 2.5/3.3 V monitors on
channel 2, never selected a switch channel, left every monitor with a
near-zero threshold and a latched fault, and printed no PASS/FAIL.
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
import time

SLEEP = 0.25            # David/Adrian: up to 0.25 s between pokes
REG66 = 0x80020108      # power and temperature alerts (read only)
SWITCH_ADDR = 0x70
RESET_REG = 0x80020000  # I2C switches out of reset (old image)
RESET_VAL = 0x00000201

# LTC2945 registers
ALERT_EN = 0x01
STATUS = 0x02
FAULT = 0x03
VIN_MAX_TH_MSB = 0x24
VIN_MAX_TH_LSB = 0x25
VIN_OVER = 1 << 3       # same bit in ALERT, STATUS and FAULT

# (name, switch channel, I2C address, register 66 bit)
MONITORS = [
    ('WIB0 12 V', 3, 0x67, 0),
    ('WIB1 12 V', 3, 0x68, 1),
    ('WIB2 12 V', 3, 0x69, 2),
    ('WIB3 12 V', 3, 0x6a, 3),
    ('WIB4 12 V', 3, 0x6b, 4),
    ('WIB5 12 V', 3, 0x6c, 5),
    ('SoM 12 V', 3, 0x6d, 6),
    ('48 V in', 3, 0x6e, 24),
    ('2.5 V', 2, 0x6e, 8),
    ('3.3 V', 2, 0x6f, 9),
]
ALERT_MASK = 0x7f | (1 << 8) | (1 << 9) | (1 << 24)   # power alert bits only


class Hw:
    """Thin wrapper over i2c-tools and peek/poke (or devmem)."""

    def __init__(self, dry_run=False, verbose=False):
        self.dry = dry_run
        self.verbose = verbose
        self.raw_switch = False      # True on the old image (no mux driver)
        self.devmem = not shutil.which('peek') and bool(shutil.which('devmem'))

    def pause(self, s):
        if not self.dry:
            time.sleep(s)

    def run(self, cmd):
        if self.verbose or self.dry:
            print('  $ ' + ' '.join(cmd))
        if self.dry:
            return ''
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        if out.returncode != 0:
            raise IOError((out.stderr or out.stdout).strip() or 'command failed')
        return out.stdout.strip()

    def get(self, bus, addr, reg):
        out = self.run(['i2cget', '-y', str(bus), hex(addr), hex(reg)])
        return 0 if self.dry else int(out, 16)

    def set(self, bus, addr, reg, val):
        self.run(['i2cset', '-y', str(bus), hex(addr), hex(reg), hex(val)])
        self.pause(0.02)

    def peek(self, addr):
        cmd = ['devmem', hex(addr), '32'] if self.devmem else ['peek', hex(addr)]
        out = self.run(cmd)
        return 0 if self.dry else int(out.split()[-1], 16)

    def poke(self, addr, val):
        cmd = ['devmem', hex(addr), '32', hex(val)] if self.devmem else ['poke', hex(addr), hex(val)]
        self.run(cmd)

    def select(self, bus, channel):
        """On the old image, point the switch on bus 0 at one channel."""
        if self.raw_switch:
            self.run(['i2cset', '-y', '-r', str(bus), hex(SWITCH_ADDR), hex(1 << channel)])
            self.pause(SLEEP)


def find_mux_buses():
    """Return {channel: bus} for the TCA9546 at 0x70 if the kernel owns it."""
    found = {}
    for name_file in glob.glob('/sys/bus/i2c/devices/i2c-*/name'):
        try:
            with open(name_file) as f:
                name = f.read().strip()
        except OSError:
            continue
        m = re.search(r'i2c-\d+-mux \(chan_id (\d+)\)', name)
        if not m:
            continue
        # only the switch at 0x70: its adapters sit under .../<bus>-0070/
        real = os.path.realpath(os.path.dirname(name_file))
        if '-0070' not in real:
            continue
        bus = int(os.path.basename(os.path.dirname(name_file)).split('-')[1])
        found[int(m.group(1))] = bus
    return found


def test_monitor(hw, bus, channel, addr, bit):
    """Assert and release one monitor's alert. Returns (ok, notes)."""
    notes = []
    hw.select(bus, channel)
    saved_alert = hw.get(bus, addr, ALERT_EN)
    saved_msb = hw.get(bus, addr, VIN_MAX_TH_MSB)
    saved_lsb = hw.get(bus, addr, VIN_MAX_TH_LSB)
    ok = True
    try:
        hw.set(bus, addr, FAULT, 0x00)          # clear anything latched first
        hw.pause(SLEEP)
        before = hw.peek(REG66)
        if before & (1 << bit):
            notes.append('alert already set before the test')
            ok = False

        hw.set(bus, addr, ALERT_EN, saved_alert | VIN_OVER)
        hw.set(bus, addr, VIN_MAX_TH_MSB, 0x00)
        hw.set(bus, addr, VIN_MAX_TH_LSB, 0x10)
        hw.pause(SLEEP)

        status = hw.get(bus, addr, STATUS)
        during = hw.peek(REG66)
        if not hw.dry:
            if not status & VIN_OVER:
                notes.append('STATUS 0x%02x: no VIN overvalue' % status)
                ok = False
            new_bits = (during & ALERT_MASK) & ~(before & ALERT_MASK)
            if not during & (1 << bit):
                seen = [b for b in range(32) if new_bits >> b & 1]
                notes.append('reg 66 bit %d not set (reg 66 = 0x%08x%s)' % (
                    bit, during, ', saw bit(s) %s' % seen if seen else ''))
                ok = False
            elif new_bits & ~(1 << bit):
                notes.append('other alert bits also set: 0x%08x' % (new_bits & ~(1 << bit)))
                ok = False
    finally:
        # always put the monitor back the way it was
        hw.set(bus, addr, VIN_MAX_TH_MSB, saved_msb)
        hw.set(bus, addr, VIN_MAX_TH_LSB, saved_lsb)
        hw.set(bus, addr, ALERT_EN, saved_alert)
        hw.set(bus, addr, FAULT, 0x00)
        hw.pause(SLEEP)

    after = hw.peek(REG66)
    if after & (1 << bit):
        notes.append('reg 66 bit %d still set after release' % bit)
        ok = False
    return ok, notes


def check_alert(dry_run=False, verbose=False, bus2=None, bus3=None):
    hw = Hw(dry_run, verbose)
    buses = {} if dry_run else find_mux_buses()
    if bus2 is not None:
        buses[2] = bus2
    if bus3 is not None:
        buses[3] = bus3
    if 2 not in buses or 3 not in buses:
        # old image: the kernel does not own the switch, so bus 0 + raw writes
        hw.raw_switch = True
        buses.setdefault(2, 0)
        buses.setdefault(3, 0)
        print('Switch 0x70 not found as a kernel mux: using bus 0 and selecting channels by hand')
        try:
            hw.poke(RESET_REG, RESET_VAL)        # I2C switches out of reset
            hw.pause(SLEEP)
        except Exception as e:                   # not fatal
            print('  (could not release the I2C switch reset: %s)' % e)
    else:
        print('Kernel mux found: channel 2 = bus %d, channel 3 = bus %d' % (buses[2], buses[3]))

    n_fail = 0
    for name, channel, addr, bit in MONITORS:
        try:
            ok, notes = test_monitor(hw, buses[channel], channel, addr, bit)
        except Exception as e:
            ok, notes = False, ['could not access: %s' % e]
        n_fail += 0 if ok else 1
        print('%-10s ch%d 0x%02x reg66 bit %2d  %s%s' % (
            name, channel, addr, bit, 'PASS' if ok else 'FAIL',
            ('  - ' + '; '.join(notes)) if notes else ''))

    hw.select(buses[3], 3)   # leave the old image's switch where ecat_test1b expects it
    print()
    print('alert_assert: %s (%d of %d monitors passed)' % (
        'PASS' if n_fail == 0 else 'FAIL', len(MONITORS) - n_fail, len(MONITORS)))
    return n_fail == 0


def main():
    ap = argparse.ArgumentParser(description='PTC alert line test')
    ap.add_argument('--dry-run', action='store_true', help='print the commands, touch nothing')
    ap.add_argument('-v', '--verbose', action='store_true', help='print every command')
    ap.add_argument('--bus2', type=int, help='I2C bus number of switch channel 2')
    ap.add_argument('--bus3', type=int, help='I2C bus number of switch channel 3')
    a = ap.parse_args()
    sys.exit(0 if check_alert(a.dry_run, a.verbose, a.bus2, a.bus3) else 1)


if __name__ == '__main__':
    main()
