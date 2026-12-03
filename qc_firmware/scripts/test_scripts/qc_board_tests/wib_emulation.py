#!/usr/bin/env python3
"""WIB emulation on the QC board (run on the QC board, as root).

The QC board stands in for the 6 WIBs a PTC serves. One timing endpoint is
shared by all 6 WIB slots: reg 11 picks the slot (U14 clock MUX for the
timing stream from the PTC, and which slot sends the endpoint TX and pulls its
priority encode line back to the PTC). See qc_firmware/README.md.

    python3 wib_emulation.py status          # firmware ID, slot, lock, alerts, crate address
    python3 wib_emulation.py lock all        # timing lock on WIB slots 0-5 (procedure 5.5.4)
    python3 wib_emulation.py lock 3          # timing lock on slot 3 only
    python3 wib_emulation.py select 2        # leave slot 2 selected, e.g. for the round trip test
    python3 wib_emulation.py crate           # crate address the PTC drives onto the backplane
    python3 wib_emulation.py i2c on|off      # answer as WIB I2C slaves 0x38-0x3D on the PTC's WIB I2C bus
    python3 wib_emulation.py priority 2      # check the PTC's priority encoder picks the highest slot

`priority S` emulates the WIB in slot S and, one case at a time, holds another
slot's transmit line low (reg 12). The PTC passes on the highest-numbered slot
asking to transmit, so the round trip (run on the timing PC) must work when the
other slot is lower than S and must fail when it is higher. S = 0 has no lower
slot and S = 5 no higher one, so pick 1-4 to see both cases.

With `i2c on`, the PTC can read each emulated WIB, as it would a real one:
    i2cget -y <wib bus> 0x38 6   ->  0xbe   (0x38 + slot; reg 4 = crate[4:0]<<3 | slot)

`lock` exits with 1 if any slot fails, so it can be called from the test suite.
"""

import subprocess
import sys
import time

BASE = 0x80020000
REG_LEVEL_SHIFT = 0          # [16] enable BP_IO driver U11, [23] enable crate address buffer U10
REG_TIMING_CTRL = 1          # [10] ep_srst, [11] ep_clk_sel, [17] mmcm0_rst_n
REG_WIB_SEL = 11             # [2:0] emulated WIB slot
REG_BP_OVR = 12
REG_EP_ADDR = 20
REG_WIB_I2C = 21             # [0] QC_EN + WIB I2C slaves
REG_WIB_I2C_STATUS = 70
REG_TIMING_STATUS = 65       # [28] lock, [27:24] endpoint status
REG_ALERTS = 66
REG_CRATE_ADDR = 67
REG_WIB_STATUS = 69
REG_FW_ID = 125

EP_SRST = 1 << 10
BP_IO_EN = 1 << 16
CRATE_ADDR_EN = 1 << 23
LOCKED = 0x18000000          # value the procedure expects in reg 65
LOCK_TIMEOUT_S = 3.0
WIB_SLOTS = range(6)


def addr(reg: int) -> int:
    return BASE + 4 * reg


def peek(reg: int) -> int:
    out = subprocess.run(["peek", hex(addr(reg))], check=True, capture_output=True, text=True).stdout
    return int(out.split()[0], 16)


def poke(reg: int, value: int) -> None:
    subprocess.run(["poke", hex(addr(reg)), hex(value)], check=True, capture_output=True)


def firmware_ok() -> bool:
    fw = peek(REG_FW_ID)
    if fw >> 16 != 0x5143:
        print(f"QC board firmware has no WIB emulation registers (reg 125 = {fw:#010x}). "
              "Load the QC firmware built from qc_firmware/ first.")
        return False
    return True


def enable_buffers() -> None:
    """Turn on the BP_IO driver and the crate address buffer (off at power up)."""
    poke(REG_LEVEL_SHIFT, peek(REG_LEVEL_SHIFT) | BP_IO_EN | CRATE_ADDR_EN)


def select(slot: int) -> None:
    enable_buffers()
    poke(REG_WIB_SEL, slot)


def lock(slot: int) -> tuple[bool, int]:
    """Select a slot, reset the endpoint and wait for lock. Returns (locked, reg 65)."""
    select(slot)
    ctrl = peek(REG_TIMING_CTRL)
    poke(REG_TIMING_CTRL, ctrl | EP_SRST)
    time.sleep(0.1)
    poke(REG_TIMING_CTRL, ctrl & ~EP_SRST)
    deadline = time.time() + LOCK_TIMEOUT_S
    status = peek(REG_TIMING_STATUS)
    while status & 0x1F000000 != LOCKED and time.time() < deadline:
        time.sleep(0.1)
        status = peek(REG_TIMING_STATUS)
    return status & 0x1F000000 == LOCKED, status


def cmd_lock(which: str) -> int:
    slots = list(WIB_SLOTS) if which == "all" else [int(which)]
    failed = 0
    for slot in slots:
        ok, status = lock(slot)
        failed += not ok
        print(f"WIB {slot}: reg 65 = {status:#010x}  {'PASS' if ok else 'FAIL (no lock)'}")
    select(slots[0])
    return 1 if failed else 0


def cmd_priority(slot: int) -> int:
    lock_ok, status = lock(slot)
    if not lock_ok:
        print(f"WIB {slot}: no timing lock (reg 65 = {status:#010x}), fix that first")
        return 1
    others = [o for o in (slot - 1, slot + 1) if 0 <= o <= 5]
    results = []
    for other in others:
        poke(REG_BP_OVR, 1 << other)
        expect = "WORKS" if other < slot else "FAILS (no reply, slot %d has no transmitter)" % other
        print(f"\nEmulating WIB {slot}; slot {other}'s transmit line held low.")
        print("On the timing PC run:  dtsbutler -c local.xml mst MST_FMC align measure-delay 0")
        print(f"Expected: the round trip {expect}.")
        answer = input("Did the round trip work? [y/n] ").strip().lower()
        worked = answer.startswith("y")
        ok = worked == (other < slot)
        results.append(ok)
        print("PASS" if ok else "FAIL")
    poke(REG_BP_OVR, 0)
    print(f"\npriority encoder, slot {slot}: {'PASS' if all(results) else 'FAIL'}")
    return 0 if all(results) else 1


def cmd_status() -> int:
    wib = peek(REG_WIB_STATUS)
    alerts = peek(REG_ALERTS)
    crate = peek(REG_CRATE_ADDR)
    print(f"firmware ID   reg 125 = {peek(REG_FW_ID):#010x}")
    print(f"WIB slot      {wib & 0x7}   endpoint {'transmitting' if not (wib >> 4) & 1 else 'idle'}"
          f"   BP_IO[5:0] = {(wib >> 8) & 0x3F:06b} (active low)")
    print(f"timing        reg 65 = {peek(REG_TIMING_STATUS):#010x} (locked = {LOCKED:#010x})")
    print(f"endpoint addr {peek(REG_EP_ADDR) & 0xFFFF}")
    print(f"alerts        reg 66 = {alerts:#06x}  12V IV {alerts & 1}  2.5V {alerts >> 8 & 1}"
          f"  3.3V {alerts >> 9 & 1}  load IV {alerts >> 10 & 1}  (1 = alert)")
    print(f"crate address {crate & 0xFF:#04x} ({crate & 0xFF:08b})")
    i2c = peek(REG_WIB_I2C_STATUS)
    print(f"WIB I2C       {'on' if peek(REG_WIB_I2C) & 1 else 'off'}, {i2c & 0xFF} transactions answered,"
          f" last slot {(i2c >> 8) & 7}, last reg 0 write {(i2c >> 16) & 0xFF:#04x}")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] not in ("status", "lock", "select", "crate", "i2c", "priority"):
        print(__doc__)
        return 2
    if not firmware_ok():
        return 1
    if argv[1] == "status":
        return cmd_status()
    if argv[1] == "lock":
        return cmd_lock(argv[2] if len(argv) > 2 else "all")
    if argv[1] == "select":
        select(int(argv[2]))
        print(f"WIB slot {int(argv[2])} selected")
        return 0
    if argv[1] == "priority":
        return cmd_priority(int(argv[2]) if len(argv) > 2 else 2)
    if argv[1] == "i2c":
        on = len(argv) > 2 and argv[2] == "on"
        poke(REG_WIB_I2C, 1 if on else 0)
        print(f"WIB I2C slaves 0x38-0x3D {'on' if on else 'off'}")
        return 0
    enable_buffers()
    time.sleep(0.01)
    crate = peek(REG_CRATE_ADDR) & 0xFF
    print(f"crate address {crate:#04x} ({crate:08b})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
