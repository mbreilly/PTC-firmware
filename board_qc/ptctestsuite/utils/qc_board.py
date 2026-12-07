# This is a utility to handle setting loads on the QC board

import asyncio
from loguru import logger as lg
from ptctestsuite.config import parameters

# can reuse this function to setup ssh, just need to change the IP
from ptctestsuite.utils import init_ptc

import serial_asyncio
# can do this entirely over serial in theory
# will need to test and then think about this
import asyncssh

# want to track QC board state
class qc_board_handler:
    def __init__(self, serial_port='/dev/ttyUSB1', baudrate=115200, ip_address = parameters.qc_ip, debug_run = False) -> bool:
        self.serial_port = serial_port
        self.baudrate = baudrate
        self.ip_address = ip_address
        self.debug_run = debug_run

    def pwm_value(self, freq: int, duty_cycle: float) -> str:
        """Computes hex value for PWM parameters

        Args:
            freq (int): Frequency in MHz
            duty_cycle (float): Duty cycle as a decimal (float between 0 and 1) 

        Returns:
            str: PWM hex value
        """
        # do nothing for now until I figure this out
        return ""

    # sshclient wrapper function
    def sshclient(self) -> asyncssh.SSHClientConnection:
        return asyncssh.connect(f"{self.ip_address}", username=parameters.qc_user, password=parameters.qc_password, known_hosts=None)

    async def setup_networking(self) -> bool:
        timeout = 1
        lg.info("Setting up QC Board Networking")
        # error handling?
        status = await init_ptc(
            serial_port=self.serial_port,
            baudrate=self.baudrate,
            timeout=timeout,
            ip_address=self.ip_address,
            debug_run = self.debug_run 
        )
        lg.info(f"Set up QC board networking with status {status}")
        return status

    async def poke(self, addr: int, value: int) -> bool:
        if self.debug_run:
            lg.info(f"[debug] QC board poke {hex(addr)} {hex(value)}")
            return True
        try:
            async with self.sshclient() as conn:
                r = await conn.run(f"poke {hex(addr)} {hex(value)}", check=True)
            return True
        except (OSError, asyncssh.Error) as e:
            lg.error(f"QC board poke {hex(addr)} {hex(value)} failed: {e}")
            return False

    async def peek(self, addr: int) -> int | None:
        if self.debug_run:
            lg.info(f"[debug] QC board peek {hex(addr)}")
            return None
        try:
            async with self.sshclient() as conn:
                r = await conn.run(f"peek {hex(addr)}", check=True)
            return int(str(r.stdout).split()[0], 16)
        except (OSError, asyncssh.Error, ValueError, IndexError) as e:
            lg.error(f"QC board peek {hex(addr)} failed: {e}")
            return None

    async def wib_timing_lock(self, slot: int) -> tuple[bool, int | None]:
        """Timing lock of the QC board's emulated WIB in one slot (procedure 5.5.4).

        Selects the slot (reg 11), resets the timing endpoint (reg 1 bit 10) and
        reads reg 65, which is 0x18000000 when locked. Needs QC firmware with the
        WIB emulation registers (reg 125 = 0x5143xxxx).

        Returns:
            (locked, reg 65 value or None if it could not be read)
        """
        level = await self.peek(parameters.qc_level_shift_addr) or 0
        await self.poke(parameters.qc_level_shift_addr, level | (1 << 16) | (1 << 23))
        if not await self.poke(parameters.qc_wib_sel_addr, slot):
            return False, None
        ctrl = await self.peek(parameters.qc_timing_ctrl_addr) or 0
        await self.poke(parameters.qc_timing_ctrl_addr, ctrl | 0x400)
        await asyncio.sleep(0.1)
        await self.poke(parameters.qc_timing_ctrl_addr, ctrl & ~0x400)
        status = None
        for _ in range(int(parameters.qc_timing_lock_timeout / 0.2)):
            await asyncio.sleep(0.2)
            status = await self.peek(parameters.qc_timing_status_addr)
            if status is not None and status & 0x1F000000 == parameters.qc_timing_locked:
                return True, status
        return False, status

    async def set_load(self, converter: int, value: int) -> bool:
        """Sets the PWM load on one DC-DC converter output (procedure 4.4.1).

        Args:
            converter (int): DC-DC converter / WIB number, 0-5
            value (int): PWM register value, e.g. 0x216 for 25% load

        Returns:
            bool: True if the register writes succeeded
        """
        addr = parameters.qc_load_base_addr - 4 * converter
        # procedure writes 0x316 first, then the load value
        if not await self.poke(addr, parameters.qc_load_enable_value):
            return False
        ok = await self.poke(addr, value)
        await asyncio.sleep(parameters.load_settle_time)
        return ok

    async def load_off(self, converter: int) -> bool:
        addr = parameters.qc_load_base_addr - 4 * converter
        return await self.poke(addr, parameters.qc_load_off_value)

    # have decided to use context managers instead to avoid not closing the SSH
    # session instead we just close it every time :) I don't think it'll be that
    # bad but can refactor later if we need to 
    """
    # create an ssh client on the QC board
    async def start_ssh(self) -> asyncssh.SSHClientConnection:
        try:
            conn = asyncssh.connect(f"{self.ip_address}", username='root', password='', known_hosts=None)
        except asyncssh.Error as e:
            lg.critical("SSH Connection Error!")
            return # type: ignore
        return conn # type: ignore
    """