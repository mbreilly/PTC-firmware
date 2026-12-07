`timescale 1ns / 1ps
// Minimal behavioural stand-ins for the Xilinx primitives and IP used by
// top_RTL.v, so the QC board logic can be simulated with Icarus Verilog
// (no Vivado needed). Not used by the Vivado build.
module IOBUF (input I, input T, output O, inout IO);
    assign IO = T ? 1'bz : I;
    assign O  = IO;
endmodule

module mmcm0 (output clk_out1, input resetn, output locked, input clk_in1);
    assign clk_out1 = resetn & clk_in1;
    assign locked   = resetn;
endmodule
