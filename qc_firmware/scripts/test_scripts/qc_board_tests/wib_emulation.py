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

`lock` exits with 1 if any slot fails, so it can be called from the test suite.
"""

import subprocess
import sys
import time

BASE = 0x80020000
REG_TIMING_CTRL = 1          # [10] ep_srst, [11] ep_clk_sel, [17] mmcm0_rst_n
REG_WIB_SEL = 11             # [2:0] emulated WIB slot
REG_BP_OVR = 12
REG_EP_ADDR = 20
REG_TIMING_STATUS = 65       # [28] lock, [27:24] endpoint status
REG_ALERTS = 66
REG_CRATE_ADDR = 67
REG_WIB_STATUS = 69
REG_FW_ID = 125

EP_SRST = 1 << 10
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


def select(slot: int) -> None:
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
    return 0


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] not in ("status", "lock", "select", "crate"):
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
    crate = peek(REG_CRATE_ADDR) & 0xFF
    print(f"crate address {crate:#04x} ({crate:08b})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
