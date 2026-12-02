# PTC QC Firmware
### Maintainer
- TBD

### Contributors
- Eliot Keener (eliotk@iastate.edu)
- Adrian Nikolica
- Godwin Mayers

## Description
This repository is meant as a subset of firmware specifically designed for the QC project of PTCv4. Using the firmware from the reference_design directory as a base, the firmware was edited for the QC board including implementations for Pulse Width Modulation (PWM), clock dividers, and a 8 to 1 (really 6 to 1) decoder that interfaces with the hardware clock mux. A more detailed description of the clock divider is provided below.

## Clock Divider Frequencies
The written clock divider uses an 3 bit counter, so divisions up to 7 are possible. For a nominal 50 MHz clock, the output of the divider will look like:

| Div     |  Frequency  | Period  | Frequency (PWM) | Period (PWM) |
| ------- | ----------- | --------| ----------------| ------------ |
| 1       | 25MHz       | 40ns    | 625 KHz         | 1600ns       |
| 2       | 12.5MHz     | 80ns    | 312.5 KHz       | 3200ns       |
| 3       | ~8.3MHz     | 120ns   | ~208 KHz        | 4800ns       |
| 4       | 6.25MHz     | 160ns   | 156.2 KHz       | 6400ns       |
| 5       | 5MHz        | 200ns   | 125 KHz         | 8000ns       |
| 6       | ~4.17MHz    | 240ns   | ~104 KHz        | 9600ns       |
| 7       | ~3.57MHz    | 280ns   | ~89 KHz         | 11200ns      |

It is important to note that the PWM module uses the output of this clock divider almost as if it were the main clock. By virtue of PWM, this means the effective output will be divided again, and the PWM module was also written with a 3 bit counter.

## Directory Structure
| Directory    |  Purpose  | 
| ------- | ----------- | 
| src                        | Verilog source files, constraint files for the project       | 
| ip_repo                    | User-generate IP                                             | 
| sim                        | Simple Verilog testbench       | 
| scripts                    | Build Scripts       | 
| scripts/test_scripts       | Tests written to run the QC tests       | 
| Verilog_Modules            | Verilog modules and testbenches to prepare for firmware implementation       | 


## RW Register Map
Because the FPGA runs petalinux, you can use peek and poke to view its registers. Unlike i2cget and i2cset, the commands will look like `peek [addr]` and `poke [addr] [data]`, so you do not need to determine the i2c address of the FPGA.

| reg no.         | bits    | name            | description                                              |            |     
| --------------- | ------- | --------------- | -------------------------------------------------------- | ---------- | 
| 0               | [16]    | bp_io_en        |                                                          |            |      
| 0               | [23]    | crate_addre_en  |                                                          |            |      
| 0               | [31:24] | crate_addr_out  |                                                          |            |      
|                 |         |                 |                                                          |            |          
| 1               | [10]    | ep_srst         |                                                          |            |         
| 1               | [11]    | ep_clk_sel      |                                                          |            |         
| 1               | [17]    | mmcm0_rst_n     |                                                          |            |         
|                 |         |                 |                                                          |            |         
| 2               | [0]     | EN_3V3          |                                                          |            |         
| 3               | [0]     | EN_2V5          |                                                          |            |         
| 10              | [6:0]   | vp12_sync_en    |                                                          |            |         
| 10              | [7]     | lvsync_en       |                                                          |            |         
|                 |         |                 |                                                          |            |         
| 11              | [2:0]   | WIB_SEL         | Emulated WIB slot 0-5: U14 clock MUX select (MUX_SEL), which SYS_CMD_Pn pair carries the endpoint TX, and which BP_IO line is pulled | slot |
|                 |         |                 |                                                          |            |
| 12              | [5:0]   | BP_OVR          | Force BP_IO lines low (test only), e.g. BP_OVR[1]=1 pulls BP_IO1 down | override |
|                 |         |                 |                                                          |            |
| 13              | [5:0]   | LOAD_EN         | Level driven on LOAD_EN5..0 when bit 8 is set            |            |
| 13              | [8]     | LOAD_EN_DRIVE   | 1 = drive LOAD_EN pins, 0 = tri-state (default, same as earlier firmware) |  |
|                 |         |                 |                                                          |            |
| 14              | [9]     | PWM_EN0         | Allows the PWM module to produce an output               | enable     |         
| 14              | [8]     | PWM_RST0        | Sets the duty cycle to what is set in bits 5:3           | rst        |         
| 14              | [7]     | PWM_INC0        | Increases the duty cycle by 12.5%                        | inc        |         
| 14              | [6]     | PWM_DEC0        | Decreases the duty cycle by 12.5%                        | dec        |         
| 14              | [5:3]   | PWM_DUTY0       | Sets the duty cycle to this value when reset is asserted | duty cycle |         
| 14              | [2:0]   | PWM_DIV0        | Clock divider value                                      | clk divide |         
|                 |         |                 |                                                          |            |         
| 15              | [9]     | PWM_EN1         | Allows the PWM module to produce an output               | enable     |         
| 15              | [8]     | PWM_RST1        | Sets the duty cycle to what is set in bits 5:3           | rst        |  
| 15              | [7]     | PWM_INC1        | Increases the duty cycle by 12.5%                        | inc        |  
| 15              | [6]     | PWM_DEC1        | Decreases the duty cycle by 12.5%                        | dec        |  
| 15              | [5:3]   | PWM_DUTY1       | Sets the duty cycle to this value when reset is asserted | duty cycle |  
| 15              | [2:0]   | PWM_DIV1        | Clock divider value                                      | clk divide |  
|                 |         |                 |                                                          |            |  
| 16              | [9]     | PWM_EN2         | Allows the PWM module to produce an output               | enable     |  
| 16              | [8]     | PWM_RST2        | Sets the duty cycle to what is set in bits 5:3           | rst        |  
| 16              | [7]     | PWM_INC2        | Increases the duty cycle by 12.5%                        | inc        |  
| 16              | [6]     | PWM_DEC2        | Decreases the duty cycle by 12.5%                        | dec        |  
| 16              | [5:3]   | PWM_DUTY2       | Sets the duty cycle to this value when reset is asserted | duty cycle |  
| 16              | [2:0]   | PWM_DIV2        | Clock divider value                                      | clk divide |  
|                 |         |                 |                                                          |            |  
| 17              | [9]     | PWM_EN3         | Allows the PWM module to produce an output               | enable     |  
| 17              | [8]     | PWM_RST3        | Sets the duty cycle to what is set in bits 5:3           | rst        |  
| 17              | [7]     | PWM_INC3        | Increases the duty cycle by 12.5%                        | inc        |  
| 17              | [6]     | PWM_DEC3        | Decreases the duty cycle by 12.5%                        | dec        |  
| 17              | [5:3]   | PWM_DUTY3       | Sets the duty cycle to this value when reset is asserted | duty cycle |  
| 17              | [2:0]   | PWM_DIV3        | Clock divider value                                      | clk divide |  
|                 |         |                 |                                                          |            |  
| 18              | [9]     | PWM_EN4         | Allows the PWM module to produce an output               | enable     |  
| 18              | [8]     | PWM_RST4        | Sets the duty cycle to what is set in bits 5:3           | rst        |  
| 18              | [7]     | PWM_INC4        | Increases the duty cycle by 12.5%                        | inc        |  
| 18              | [6]     | PWM_DEC4        | Decreases the duty cycle by 12.5%                        | dec        |  
| 18              | [5:3]   | PWM_DUTY4       | Sets the duty cycle to this value when reset is asserted | duty cycle |  
| 18              | [2:0]   | PWM_DIV4        | Clock divider value                                      | clk divide |  
|                 |         |                 |                                                          |            |  
| 19              | [9]     | PWM_EN5         | Allows the PWM module to produce an output               | enable     |  
| 19              | [8]     | PWM_RST5        | Sets the duty cycle to what is set in bits 5:3           | rst        |  
| 19              | [7]     | PWM_INC5        | Increases the duty cycle by 12.5%                        | inc        |  
| 19              | [6]     | PWM_DEC5        | Decreases the duty cycle by 12.5%                        | dec        |  
| 19              | [5:3]   | PWM_DUTY5       | Sets the duty cycle to this value when reset is asserted | duty cycle |  
| 19              | [2:0]   | PWM_DIV5        | Clock divider value                                      | clk divide |  
|                 |         |                 |                                                          |            |  
| 20              | [15:0]  | EP_ADDR         | Timing endpoint address (default 0, as used by `measure-delay 0`) |   |  

# RO Register Map
RO register n is at 0x80020000 + 4n (reg 65 = 0x80020104). Unused bits read 0.

| reg no.          | bits    | name            | description                                              |
| ---------------- | ------- | --------------- | -------------------------------------------------------- |
| 65               | [27:24] | timing_stat     | Endpoint status, 0x8 = ready                             |
| 65               | [28]    | timing_lock     | 1 when status is 0x8. Locked reads 0x18000000            |
|                  |         |                 |                                                          |
| 66               | [0]     | VP12_IV_ALERT   | 1 = alert (pin is active low)                            |
| 66               | [8]     | VP2V5_ALERT     | 1 = alert (pin is active low)                            |
| 66               | [9]     | VP3V3_ALERT     | 1 = alert (pin is active low)                            |
| 66               | [10]    | LOAD_IV_ALERT   | 1 = alert (pin is active low)                            |
| 66               | [11]    | VP2V5_PG        | Power good pin level                                     |
| 66               | [12]    | VP3V3_PG        | Power good pin level                                     |
|                  |         |                 |                                                          |
| 67               | [7:0]   | CRATE_ADDR      | Crate address read from the backplane (what the PTC drives) |
| 67               | [8]     | crate_addr_en   | Copy of reg 0 [23]                                       |
|                  |         |                 |                                                          |
| 68               | [15:0]  | SOC_AUX_IO      | PTC SoC aux IO levels (read only, never driven)          |
|                  |         |                 |                                                          |
| 69               | [2:0]   | WIB_SEL         | Selected WIB slot                                        |
| 69               | [4]     | ep_tx_dis       | 0 = endpoint transmitting                                |
| 69               | [13:8]  | BP_IO           | Priority encode lines as driven, active low             |
|                  |         |                 |                                                          |
| 125              | [31:0]  | fw_id           | 0x5143xxxx ("QC" + version), 0x51430002 now              |
| 126              | [0]     | mmcm0_locked    | Test                                                     |
| 127              | [31:0]  | 32'hdeadbeef    | Test                                                     |

## WIB emulation
The QC board stands in for the 6 WIBs a PTC serves. For each WIB slot n:

| What the PTC does                          | What the QC board does                                                         |
| ------------------------------------------ | ------------------------------------------------------------------------------ |
| Powers the WIB with 12V                     | Loads it: PWM register 14+n (0x316 then 0x216/0x226/0x236/0x23e, 0 = off)      |
| Fans the timing stream out to the WIB       | U14 picks slot WIB_SEL (reg 11) into the one timing endpoint; lock in reg 65   |
| Takes timing TX back from the WIB whose priority encode line is low | Sends the endpoint TX on SYS_CMD_P/N[WIB_SEL] and pulls BP_IO[WIB_SEL] low while transmitting |
| Drives the crate address                    | Reads it back in reg 67                                                        |

Only one slot is emulated at a time, so the timing tests step through the slots:

    python3 scripts/test_scripts/qc_board_tests/wib_emulation.py lock all   # lock on slots 0-5
    python3 scripts/test_scripts/qc_board_tests/wib_emulation.py select 0   # then run measure-delay 0

The logic can be simulated without Vivado: `sim/run_wib_emulation_sim.sh` (Icarus Verilog,
stubs for the Xilinx primitives and the endpoint).

Open hardware questions (need the ptc4a_qc schematic):
- SYS_CMD_P0..5/N0..5 are driven as LVDS outputs (WIB TX back to the PTC). Earlier
  firmware declared them as inputs and left them unconnected. Confirm on the schematic
  that these pairs go from the QC FPGA to the PTC, and whether SYS_CMD_P/N (H4/H3) is still used.
- LOAD_EN polarity and what it gates. The pins stay tri-stated unless reg 13 [8] is set.
- PWM register 14+n vs converter number: the procedure says converter 0 is 0x8002004c (reg 19),
  i.e. the registers run backwards, while board_qc's `qc_load_base_addr + 4*n` assumes reg 14 = converter 0.
