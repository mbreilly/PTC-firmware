`timescale 1ns / 1ps
// Testbench for the QC board WIB emulation logic in src/top_RTL.v.
// Run with ./run_wib_emulation_sim.sh (Icarus Verilog). Prints PASS/FAIL per check.
module wib_emulation_tb;
    reg clk = 0;
    always #5 clk = ~clk;                      // clk_axi = 100 MHz, as on the board

    reg  [64*32-1:0] reg_rw = 0;
    wire [64*32-1:0] reg_ro;

    reg  mux_clk = 0;
    reg  vp12_alert = 1, load_alert = 1, vp25_alert = 1, vp33_alert = 1;
    reg  vp25_pg = 1, vp33_pg = 0;
    wire [2:0]  mux_sel;
    wire [5:0]  wib_tx, bp_io, pwm, load_en;
    wire [7:0]  crate_addr;
    wire [15:0] soc_aux;
    wire sys_cmd, aux_clk, timing_good, bp_io_oe, crate_addr_oe, en_3v3, en_2v5, qc_en;

    // PTC's WIB I2C bus: open drain with pull-ups, driven by the I2C master tasks below
    reg  m_scl_low = 0, m_sda_low = 0;
    wire i2c_scl, i2c_sda;
    assign (weak1, strong0) i2c_scl = 1'b1;
    assign (weak1, strong0) i2c_sda = 1'b1;
    assign i2c_scl = m_scl_low ? 1'b0 : 1'bz;
    assign i2c_sda = m_sda_low ? 1'b0 : 1'bz;

    reg  [7:0]  crate_drive = 8'hz;
    reg  [15:0] aux_drive   = 16'hz;
    assign crate_addr = crate_drive;
    assign soc_aux    = aux_drive;

    top_RTL dut (
        .clk_axi(clk), .reg_rw_in(reg_rw), .reg_ro_out(reg_ro),
        .SYS_CMD(sys_cmd), .SOC_AUX_CLK(aux_clk), .MUX_CLK(mux_clk), .MUX_SEL(mux_sel),
        .WIB_TX(wib_tx), .TIMING_GOOD(timing_good), .BP_IO(bp_io), .BP_IO_OE(bp_io_oe),
        .CRATE_ADDR(crate_addr), .CRATE_ADDR_OE(crate_addr_oe), .SOC_AUX_IO(soc_aux),
        .I2C_SCL(i2c_scl), .I2C_SDA(i2c_sda), .QC_EN(qc_en),
        .EN_3V3(en_3v3), .EN_2V5(en_2v5),
        .VP2V5_ALERT(vp25_alert), .VP3V3_ALERT(vp33_alert), .VP2V5_PG(vp25_pg), .VP3V3_PG(vp33_pg),
        .VP12_IV_ALERT(vp12_alert), .LOAD_IV_ALERT(load_alert),
        .PWM(pwm), .LOAD_EN(load_en)
    );

    integer fails = 0, checks = 0;
    task check(input cond, input [8*80-1:0] what);
        begin
            checks = checks + 1;
            if (cond) $display("PASS  %0s", what);
            else begin fails = fails + 1; $display("FAIL  %0s", what); end
        end
    endtask

    // poke: reg n is at 0x80020000 + 4n
    task poke(input integer n, input [31:0] v);
        begin @(negedge clk); reg_rw[n*32 +: 32] = v; @(negedge clk); end
    endtask
    function [31:0] peek(input integer n);   // RO reg n (64..127)
        peek = reg_ro[(n-64)*32 +: 32];
    endfunction

    // measure PWM[ch] duty (in 1/1000) and period (ns) over a window
    integer hi, tot, edges, t_first, t_last;
    task measure_pwm(input integer ch, input integer window_ns);
        integer t; reg prev;
        begin
            hi = 0; tot = 0; edges = 0; t_first = 0; t_last = 0; prev = pwm[ch];
            for (t = 0; t < window_ns; t = t + 10) begin
                @(posedge clk); #1;
                tot = tot + 1; if (pwm[ch]) hi = hi + 1;
                if (pwm[ch] && !prev) begin
                    if (edges == 0) t_first = $time; t_last = $time; edges = edges + 1;
                end
                prev = pwm[ch];
            end
        end
    endtask

    // --- I2C master, 400 kHz ---
    localparam Q = 625;   // quarter bit, ns
    task i2c_start; begin m_sda_low = 0; m_scl_low = 0; #Q; m_sda_low = 1; #Q; m_scl_low = 1; #Q; end endtask
    task i2c_stop;  begin m_sda_low = 1; #Q; m_scl_low = 0; #Q; m_sda_low = 0; #Q; end endtask
    task i2c_bit_out(input b); begin m_sda_low = ~b; #Q; m_scl_low = 0; #(2*Q); m_scl_low = 1; #Q; end endtask
    task i2c_bit_in(output b); begin m_sda_low = 0; #Q; m_scl_low = 0; #Q; b = i2c_sda; #Q; m_scl_low = 1; #Q; end endtask
    task i2c_wr(input [7:0] d, output ack);
        integer j; reg b;
        begin
            for (j = 7; j >= 0; j = j - 1) i2c_bit_out(d[j]);
            i2c_bit_in(b); ack = ~b;
        end
    endtask
    task i2c_rd(input last, output [7:0] d);
        integer j; reg b;
        begin
            for (j = 7; j >= 0; j = j - 1) begin i2c_bit_in(b); d[j] = b; end
            i2c_bit_out(last);   // NACK on the last byte
        end
    endtask
    reg a1, a2, a3;
    reg [7:0] d0, d1, d2, d3;

    integer n, k, ok;
    initial begin
        repeat (5) @(posedge clk);

        check(peek(125) == 32'h51430003, "reg 125 reads the QC firmware ID 0x51430003");
        check(peek(127) == 32'hdeadbeef, "reg 127 still reads 0xdeadbeef");
        check(load_en === 6'bzzzzzz,      "LOAD_EN tri-stated by default (as in earlier firmware)");
        check(bp_io == 6'b111111,         "priority encode lines idle high");

        // --- each emulated WIB slot ---
        for (n = 0; n < 6; n = n + 1) begin
            poke(11, n);
            check(mux_sel == n, "MUX_SEL follows reg 11");
            ok = 1;
            for (k = 0; k < 4; k = k + 1) begin
                mux_clk = ~mux_clk; #1;
                if (wib_tx !== ({5'b0, mux_clk} << n)) ok = 0;
            end
            check(ok, "endpoint TX goes out on the selected slot only");
            dut.ts_ep_wrp.tx_dis_r = 0; #1;
            check(bp_io == ~(6'b1 << n), "selected slot pulls its priority encode line low while transmitting");
            check(peek(69) == {18'd0, ~(6'b1 << n), 3'b000, 1'b0, 1'b0, n[2:0]}, "reg 69 shows slot, tx and BP_IO");
            dut.ts_ep_wrp.tx_dis_r = 1; #1;
            check(bp_io == 6'b111111, "line released when the endpoint stops transmitting");
        end
        poke(11, 6); #1;
        check(wib_tx == 6'b0 && bp_io == 6'b111111, "slot 6/7 (no WIB) drives nothing");

        // --- timing lock, procedure 5.5.4: poke 0x80020004 0x400, then 0, peek 0x80020104 ---
        poke(11, 0);
        dut.ts_ep_wrp.stat_r = 4'h8;
        poke(1, 32'h400); @(posedge clk); #1;
        check(peek(65) == 32'h0, "reg 65 reads 0 while the endpoint is in reset");
        poke(1, 32'h0); @(posedge clk); #1;
        check(peek(65) == 32'h18000000, "reg 65 reads 0x18000000 when locked (procedure value)");
        check(timing_good == 1, "TIMING_GOOD set when locked");

        // --- endpoint address ---
        poke(20, 3); #1;
        check(dut.ts_ep_wrp.addr == 16'd3, "reg 20 sets the endpoint address");
        poke(20, 0);

        // --- BP_IO override ---
        poke(12, 6'b000010); #1;
        check(bp_io == 6'b111101, "reg 12 forces a priority encode line low");
        poke(12, 0);

        // --- load enables ---
        poke(13, 32'h12a); #1;
        check(load_en === 6'b101010, "reg 13 drives LOAD_EN when bit 8 is set");
        poke(13, 32'h02a); #1;
        check(load_en === 6'bzzzzzz, "LOAD_EN released when bit 8 is clear");

        // --- crate address and SoC aux IO from the PTC ---
        crate_drive = 8'ha5; aux_drive = 16'h1234; #1;
        check(peek(67) == 32'ha5,   "reg 67 reads the crate address the PTC drives");
        check(peek(68) == 32'h1234, "reg 68 reads the PTC SoC aux IO");
        crate_drive = 8'hz; aux_drive = 16'hz;

        // --- WIB I2C configuration slaves (0x38 | slot) ---
        crate_drive = 8'ha5;
        i2c_start; i2c_wr({7'h38, 1'b0}, a1); i2c_stop;
        check(!a1 && qc_en == 0, "WIB I2C slaves silent while reg 21 [0] is clear");
        poke(21, 1);
        check(qc_en == 1, "reg 21 [0] drives QC_EN");
        i2c_start; i2c_wr({7'h3a, 1'b0}, a1); i2c_wr(8'h00, a2); i2c_wr(8'h03, a3); i2c_stop;
        check(a1 && a2 && a3, "slot 2 (0x3A) acks a write of reg 0 = 0x03");
        i2c_start; i2c_wr({7'h3a, 1'b0}, a1); i2c_wr(8'h00, a2);
        i2c_start; i2c_wr({7'h3a, 1'b1}, a3); i2c_rd(1, d0); i2c_stop;
        check(a1 && a2 && a3 && d0 == 8'h03, "slot 2 reads back reg 0 = 0x03");
        i2c_start; i2c_wr({7'h39, 1'b0}, a1); i2c_wr(8'h00, a2);
        i2c_start; i2c_wr({7'h39, 1'b1}, a3); i2c_rd(1, d0); i2c_stop;
        check(d0 == 8'h00, "slot 1 has its own reg 0 (still 0)");
        i2c_start; i2c_wr({7'h3b, 1'b0}, a1); i2c_wr(8'h04, a2);
        i2c_start; i2c_wr({7'h3b, 1'b1}, a3); i2c_rd(0, d0); i2c_rd(0, d1); i2c_rd(0, d2); i2c_rd(1, d3); i2c_stop;
        $display("      slot 3 regs 4-7: %h %h %h %h", d0, d1, d2, d3);
        check(d0 == {5'h05, 3'd3} && d1 == 8'he5, "slot 3 reports crate address 0xA5 and slot 3 (regs 4, 5)");
        check(d2 == 8'hbe && d3 == 8'hba, "regs 6, 7 read 0xBE 0xBA as on a WIB");
        i2c_start; i2c_wr({7'h3e, 1'b0}, a1); i2c_stop;
        check(!a1, "no answer at 0x3E (only 6 slots)");
        check(peek(70) == {8'd0, 8'h03, 5'd0, 3'd3, 8'd7}, "reg 70 counts 7 address matches, last slot 3, last reg 0 write 0x03");
        poke(21, 0);
        crate_drive = 8'hz;

        // --- alerts and power good ---
        check(peek(66) == 32'h0800, "reg 66 quiet: no alerts, 2.5V PG high");
        vp12_alert = 0; load_alert = 0; #1;
        check(peek(66) == 32'h0c01, "reg 66 shows 12V and load IV alerts");
        vp12_alert = 1; load_alert = 1;

        // --- load PWM, procedure 5.4.1: converter at 0x8002004c = reg 19 = PWM[5] ---
        poke(19, 32'h316); repeat (20) @(posedge clk);
        poke(19, 32'h216); repeat (200) @(posedge clk);
        measure_pwm(5, 20000);
        $display("      0x216: duty %0d/1000, period %0d ns", hi*1000/tot, (t_last-t_first)/(edges-1));
        check(hi*1000/tot == 250, "0x216 gives 25% duty");
        check((t_last-t_first)/(edges-1) == 480, "0x216 gives a 480 ns period (2.08 MHz)");
        poke(19, 32'h23e); repeat (200) @(posedge clk);
        measure_pwm(5, 20000);
        check(hi*1000/tot == 875, "0x23e gives 87.5% duty (about 100% load)");
        poke(19, 32'h0); repeat (20) @(posedge clk);
        measure_pwm(5, 2000);
        check(hi == 0, "0x0 turns the load off");
        check(pwm[4:0] == 5'b0, "other loads stay off");

        $display("%0d checks, %0d failed", checks, fails);
        if (fails == 0) $display("ALL PASS"); else $display("SOME CHECKS FAILED");
        $finish;
    end
endmodule
