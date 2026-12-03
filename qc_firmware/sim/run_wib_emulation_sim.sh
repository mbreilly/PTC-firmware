#!/bin/sh
# Simulates the QC board WIB emulation logic with Icarus Verilog (apt install iverilog).
set -e
cd "$(dirname "$0")"
iverilog -g2005 -Wall -o /tmp/wib_emulation_tb.vvp \
    wib_emulation_tb.v ../src/top_RTL.v ../src/PWM.v ../src/clock_div.v ../src/wib_i2c_emul.v \
    stubs/xilinx_stubs.v stubs/pdts_endpoint_stub.v
vvp -n /tmp/wib_emulation_tb.vvp
