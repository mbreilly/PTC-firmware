#!/bin/sh
# Writes expected/bench_expected.txt: what each bench test command should print (Icarus Verilog).
set -e
cd "$(dirname "$0")"
iverilog -g2005 -o /tmp/bench_expected_tb.vvp \
    bench_expected_tb.v ../src/top_RTL.v ../src/PWM.v ../src/clock_div.v ../src/wib_i2c_emul.v \
    stubs/xilinx_stubs.v stubs/pdts_endpoint_stub.v
mkdir -p expected
vvp -n /tmp/bench_expected_tb.vvp | grep -v '\$finish' > expected/bench_expected.txt
cat expected/bench_expected.txt
