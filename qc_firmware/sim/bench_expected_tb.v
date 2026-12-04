`timescale 1ns / 1ps
// Replays the bench test commands (docs: qc_firmware/doc/WIB_emulation_bench_test.md) against
// the QC board logic in src/top_RTL.v plus a small model of the PTC side, and prints the
// output each command should give on the real boards. Run: ./run_bench_expected.sh
//
// PTC-side model (from the PTC schematic and reference_design/src/top_RTL.v):
//   - BP_IO lines have pull-ups on the PTC; they only follow the QC FPGA when U11 is on (reg 0 [16])
//   - 74x148 priority encoder: highest slot n with BP_IO[n] low gives WIB_RX_SEL = 7 - n, none gives 7
//   - TX MUX input 7 - n carries SYS_CMD n back to the timing SFP
//   - PTC reg 65 (0x80020104) = {lock[28], status[27:24], WIB_RX_SEL[18:16], BP_IO[13:8]}
//   - crate address lines carry the PTC's crate DIP switch value (bench setting assumed 0xA5 here)
// Not modelled: the real DCSK timing endpoint (stub says "locked" after reset), the timing master,
// analog loads. Those expected values come from the QC procedure and are marked as such.
module bench_expected_tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg  [64*32-1:0] reg_rw = 0;
    wire [64*32-1:0] reg_ro;
    reg  mux_clk = 0;
    wire [2:0]  mux_sel;
    wire [5:0]  wib_tx, bp_io_fpga, pwm, load_en;
    wire [7:0]  crate_addr;
    wire [15:0] soc_aux;
    wire sys_cmd, aux_clk, timing_good, bp_io_oe, crate_addr_oe, en_3v3, en_2v5, qc_en;

    // ---- PTC side ----
    localparam [7:0] DIP = 8'ha5;
    wire crate_buf_on = (crate_addr_oe === 1'b0);
    assign crate_addr = crate_buf_on ? DIP : 8'hzz;
    assign soc_aux = 16'h0000;
    wire bp_buf_on = (bp_io_oe === 1'b0);
    wire [5:0] ptc_bp_io = bp_buf_on ? bp_io_fpga : 6'h3f;
    reg  [2:0] ptc_rx_sel;
    integer h;
    always @(*) begin
        ptc_rx_sel = 3'd7;
        for (h = 0; h < 6; h = h + 1) if (!ptc_bp_io[h]) ptc_rx_sel = 3'd7 - h;
    end
    wire [31:0] ptc_reg65 = {3'b000, 1'b1, 4'h8, 5'd0, ptc_rx_sel, 2'b00, ptc_bp_io, 8'h00};

    reg  m_scl_low = 0, m_sda_low = 0;
    wire i2c_scl, i2c_sda;
    assign (weak1, strong0) i2c_scl = 1'b1;
    assign (weak1, strong0) i2c_sda = 1'b1;
    assign i2c_scl = m_scl_low ? 1'b0 : 1'bz;
    assign i2c_sda = m_sda_low ? 1'b0 : 1'bz;

    top_RTL dut (
        .clk_axi(clk), .reg_rw_in(reg_rw), .reg_ro_out(reg_ro),
        .SYS_CMD(sys_cmd), .SOC_AUX_CLK(aux_clk), .MUX_CLK(mux_clk), .MUX_SEL(mux_sel),
        .WIB_TX(wib_tx), .TIMING_GOOD(timing_good), .BP_IO(bp_io_fpga), .BP_IO_OE(bp_io_oe),
        .CRATE_ADDR(crate_addr), .CRATE_ADDR_OE(crate_addr_oe), .SOC_AUX_IO(soc_aux),
        .I2C_SCL(i2c_scl), .I2C_SDA(i2c_sda), .QC_EN(qc_en),
        .EN_3V3(en_3v3), .EN_2V5(en_2v5),
        .VP2V5_ALERT(1'b1), .VP3V3_ALERT(1'b1), .VP2V5_PG(1'b1), .VP3V3_PG(1'b1),
        .VP12_IV_ALERT(1'b1), .LOAD_IV_ALERT(1'b1),
        .PWM(pwm), .LOAD_EN(load_en)
    );
    // board pull-ups on LOAD_EN (10k to 3V3)
    assign (weak1, weak0) load_en = 6'h3f;

    // ---- command helpers, printing like the boards do ----
    task qc_poke(input [31:0] a, input [31:0] v);
        begin
            @(negedge clk); reg_rw[((a - 32'h80020000) >> 2)*32 +: 32] = v; repeat (3) @(negedge clk);
            $display("root@qc:~# poke 0x%08x 0x%08x", a, v);
        end
    endtask
    task qc_peek(input [31:0] a);
        begin
            repeat (3) @(posedge clk); #1;
            $display("root@qc:~# peek 0x%08x\n0x%08x", a, reg_ro[((a - 32'h80020100) >> 2)*32 +: 32]);
        end
    endtask
    task ptc_peek65; begin #1; $display("root@ptc:~# peek 0x80020104\n0x%08x", ptc_reg65); end endtask
    task note(input [8*120-1:0] s); $display("# %0s", s); endtask
    task step(input [8*120-1:0] s); $display("\n===== %0s", s); endtask

    localparam Q = 1250;   // 100 kHz I2C, as i2c-tools on the PTC
    task i2c_start; begin m_sda_low = 0; m_scl_low = 0; #Q; m_sda_low = 1; #Q; m_scl_low = 1; #Q; end endtask
    task i2c_stop;  begin m_sda_low = 1; #Q; m_scl_low = 0; #Q; m_sda_low = 0; #Q; end endtask
    task i2c_bit_out(input b); begin m_sda_low = ~b; #Q; m_scl_low = 0; #(2*Q); m_scl_low = 1; #Q; end endtask
    task i2c_bit_in(output b); begin m_sda_low = 0; #Q; m_scl_low = 0; #Q; b = i2c_sda; #Q; m_scl_low = 1; #Q; end endtask
    task i2c_wr(input [7:0] d, output ack);
        integer j; reg b;
        begin for (j = 7; j >= 0; j = j - 1) i2c_bit_out(d[j]); i2c_bit_in(b); ack = ~b; end
    endtask
    task i2c_rd(output [7:0] d);
        integer j; reg b;
        begin for (j = 7; j >= 0; j = j - 1) begin i2c_bit_in(b); d[j] = b; end i2c_bit_out(1'b1); end
    endtask
    reg a1, a2, a3; reg [7:0] d;
    task i2cget(input [6:0] addr, input [7:0] r);
        begin
            i2c_start; i2c_wr({addr, 1'b0}, a1);
            if (a1) begin i2c_wr(r, a2); i2c_start; i2c_wr({addr, 1'b1}, a3); i2c_rd(d); end
            i2c_stop;
            $display("root@ptc:~# i2cget -y 2 0x%02x 0x%02x", addr, r);
            if (a1) $display("0x%02x", d); else $display("Error: Read failed");
        end
    endtask
    task i2cset(input [6:0] addr, input [7:0] r, input [7:0] v);
        begin
            i2c_start; i2c_wr({addr, 1'b0}, a1); if (a1) begin i2c_wr(r, a2); i2c_wr(v, a3); end i2c_stop;
            $display("root@ptc:~# i2cset -y 2 0x%02x 0x%02x 0x%02x", addr, r, v);
            if (!a1) $display("Error: Write failed");
        end
    endtask
    task i2cdetect;
        integer row, col; reg [6:0] ad; reg [7:0] rl;
        begin
            $display("root@ptc:~# i2cdetect -y -r 2");
            $display("     0  1  2  3  4  5  6  7  8  9  a  b  c  d  e  f");
            for (row = 0; row < 8; row = row + 1) begin
                rl = row * 16;
                $write("%h:", rl);
                for (col = 0; col < 16; col = col + 1) begin
                    ad = row * 16 + col;
                    if (ad < 7'h03 || ad > 7'h77) $write("   ");
                    else begin
                        // -r: address + R, read one byte, NACK, stop (as i2cdetect -r does)
                        i2c_start; i2c_wr({ad, 1'b1}, a1); if (a1) i2c_rd(d); i2c_stop;
                        if (a1) $write(" %h", ad); else $write(" --");
                    end
                end
                $write("\n");
            end
        end
    endtask

    // PWM measurement at the FPGA pin
    task measure(input integer ch);
        integer t, hi, tot, e, t0, t1; reg prev;
        begin
            hi = 0; tot = 0; e = 0; t0 = 0; t1 = 0; prev = pwm[ch];
            for (t = 0; t < 20000; t = t + 10) begin
                @(posedge clk); #1; tot = tot + 1; if (pwm[ch]) hi = hi + 1;
                if (pwm[ch] && !prev) begin if (e == 0) t0 = $time; t1 = $time; e = e + 1; end
                prev = pwm[ch];
            end
            if (e > 1)
                $display("# scope on PWM%0d: period %0d ns (%.3f MHz), high %0d ns, duty %.1f %%",
                         ch, (t1 - t0) / (e - 1), 1000.0 * (e - 1) / (t1 - t0),
                         hi * ((t1 - t0) / (e - 1)) / tot, 100.0 * hi / tot);
            else
                $display("# scope on PWM%0d: flat %0s, duty %.1f %%", ch, pwm[ch] ? "high" : "low", 100.0 * hi / tot);
        end
    endtask

    integer n;
    initial begin
        repeat (5) @(posedge clk);
        $display("# Expected bench output, generated by qc_firmware/sim/bench_expected_tb.v");
        $display("# Assumptions: PTC crate DIP = 0xA5, timing master running, QC firmware 0x51430003");

        step("1. QC firmware is the WIB emulation build");
        qc_peek(32'h800201f4);
        qc_peek(32'h800201fc);

        step("2. Priority lines before the BP_IO driver is on (PTC pull-ups, idle)");
        qc_poke(32'h80020030, 32'h3f);
        note("QC forces all six lines low, but U11 is still off, so the PTC must still see 0x3f and select 7:");
        ptc_peek65;
        qc_poke(32'h80020030, 32'h0);

        step("3. Turn on the BP_IO driver (U11) and the crate address buffer (U10)");
        qc_poke(32'h80020000, 32'h00810000);
        ptc_peek65;

        step("4. Each priority line, one at a time (QC reg 12 = 0x80020030)");
        for (n = 0; n < 6; n = n + 1) begin
            qc_poke(32'h80020030, 32'h1 << n);
            ptc_peek65;
        end
        step("5. Two lines at once: the highest slot must win");
        qc_poke(32'h80020030, 32'h12);
        note("lines 1 and 4 low: WIB_RX_SEL must be 3 (slot 4), not 6 (slot 1)");
        ptc_peek65;
        qc_poke(32'h80020030, 32'h21);
        note("lines 0 and 5 low: WIB_RX_SEL must be 2 (slot 5)");
        ptc_peek65;
        qc_poke(32'h80020030, 32'h0);
        ptc_peek65;

        step("6. Crate address (PTC crate DIP switch = 0xA5)");
        qc_peek(32'h8002010c);
        note("on the bench: the low byte must equal the PTC's DIP setting; set one switch at a time to see each bit");

        step("7. Timing lock on each emulated WIB (needs the timing master and PTC timing set up)");
        note("the endpoint is a stub here, set to report status 8 (locked); 0x18000000 is the value the QC procedure expects");
        note("this checks the register path (reset bit, slot select, lock bit 28); real lock needs the hardware");
        dut.ts_ep_wrp.stat_r = 4'h8;
        for (n = 0; n < 6; n = n + 1) begin
            qc_poke(32'h8002002c, n);
            qc_poke(32'h80020004, 32'h00000400);
            qc_poke(32'h80020004, 32'h00000000);
            qc_peek(32'h80020104);
        end
        note("same in one go: python3 wib_emulation.py lock all  ->  WIB 0..5: reg 65 = 0x18000000  PASS");

        step("8. Round trip through slot 2 (timing PC: dtsbutler ... align toggle-tx 0 --on, then measure-delay 0)");
        qc_poke(32'h8002002c, 2);
        qc_peek(32'h80020114);
        note("idle above: BP_IO 0x3f, tx_dis 1, slot 2. Now the timing master enables TX on endpoint 0:");
        dut.ts_ep_wrp.tx_dis_r = 0;
        qc_peek(32'h80020114);
        ptc_peek65;
        note("PTC sees line 2 low and selects MUX input 5 = SYS_CMD 2; measure-delay 0 should report ~100 ticks (procedure)");
        dut.ts_ep_wrp.tx_dis_r = 1;

        step("9. Load PWM, converter 0 = reg 19 (0x8002004c), 25 %");
        qc_poke(32'h8002004c, 32'h316);
        qc_poke(32'h8002004c, 32'h216);
        repeat (300) @(posedge clk);
        measure(5);
        note("expected load current 1.5 A on converter 0 (procedure); PWM5 test point TP41");
        step("10. LOAD_EN switches the gate driver off while PWM keeps running");
        qc_poke(32'h80020034, 32'h00000100);
        #1; $display("# LOAD_EN[5:0] pins = %b (driver EN low = off): load current must drop to ~0 A", load_en);
        qc_poke(32'h80020034, 32'h00000000);
        #1; $display("# LOAD_EN[5:0] pins = %b (released, pull-ups): load current back to 1.5 A", load_en);
        qc_poke(32'h8002004c, 32'h0);
        measure(5);

        step("11. WIB I2C (PTC: poke 0x80020000 0x201 turns on its WIB I2C buffer)");
        qc_poke(32'h80020054, 32'h0);
        note("QC slaves off: nothing from the FPGA at 0x38-0x3D (MAX7357 muxes on powered slots may still answer at 0x70-0x77)");
        i2cget(7'h3a, 8'h06);
        qc_poke(32'h80020054, 32'h1);
        i2cdetect;
        i2cget(7'h3a, 8'h06);
        i2cget(7'h3a, 8'h07);
        for (n = 0; n < 6; n = n + 1) i2cget(7'h38 + n, 8'h04);
        i2cget(7'h3b, 8'h05);
        i2cset(7'h3a, 8'h00, 8'h03);
        i2cget(7'h3a, 8'h00);
        i2cget(7'h39, 8'h00);
        qc_peek(32'h80020118);
        note("reg 70 = {last reg 0 write, last slot, address matches since power up}; the count includes the i2cdetect probes");

        step("12. Alerts and power good, everything normal");
        qc_peek(32'h80020108);
        $finish;
    end
endmodule
