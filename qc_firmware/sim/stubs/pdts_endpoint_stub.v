`timescale 1ns / 1ps
// Stand-in for pdts_endpoint_wrapper: the testbench sets stat/tx_dis directly
// and txd follows rec_d, so routing of the timing stream can be checked.
module pdts_endpoint_wrapper (
    input sclk, input srst, input [15:0] addr, input ts_clk_sel,
    input rec_clk, input rec_d,
    output [3:0] stat, output clk, output clk2x, output rst, output rdy,
    output [7:0] sync, output sync_stb, output [63:0] tstamp,
    output txd, output tx_dis
);
    reg [3:0] stat_r   = 4'h0;
    reg       tx_dis_r = 1'b1;
    assign stat   = srst ? 4'h0 : stat_r;
    assign tx_dis = tx_dis_r;
    assign txd    = rec_d;
    assign clk = sclk; assign clk2x = sclk; assign rst = srst; assign rdy = (stat == 4'h8);
    assign sync = 8'd0; assign sync_stb = 1'b0; assign tstamp = 64'd0;
endmodule
