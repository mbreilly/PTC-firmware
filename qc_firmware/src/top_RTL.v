`timescale 1ns / 1ps
//////////////////////////////////////////////////////////////////////////////////
// QC board (ptc4a_qc) top level: emulates the 6 WIBs that a PTC powers and times.
//
// For each WIB slot n (0-5) the QC board provides:
//   - a 12V load (PWMn + LOAD_ENn) for the DC-DC load test
//   - the timing stream the PTC fans out to slot n, picked by the U14 clock MUX
//     (MUX_SEL = n) and decoded by one timing endpoint (MUX_CLK_IN -> rec_d)
//   - the WIB's timing TX back to the PTC: the endpoint's txd is sent on
//     SYS_CMD_Pn/Nn (WIB_TX[n]) and the slot's priority encode line BP_IO[n]
//     is pulled low (active low) while the endpoint transmits, so the PTC's
//     priority encoder routes that slot to its SFP for the round trip test
//   - read back of what the PTC drives onto the backplane (crate address, SoC aux IO)
//
// See qc_firmware/README.md for the register map.
//////////////////////////////////////////////////////////////////////////////////

module top_RTL(
    input               clk_axi,
    input [64*32-1:0]   reg_rw_in,
    output [64*32-1:0]  reg_ro_out,

    // Timing
    output              SYS_CMD,        // endpoint TX (also driven out on SYS_CMD_P/N)
    output              SOC_AUX_CLK,    // MMCM test clock (not routed to a pin)
    input               MUX_CLK,        // timing stream from the WIB slot picked by U14
    output [2:0]        MUX_SEL,        // U14 clock MUX select = emulated WIB slot
    output [5:0]        WIB_TX,         // timing TX back to the PTC, one per WIB slot
    output              TIMING_GOOD,

    output [5:0]        BP_IO,          // WIB priority encode lines to the PTC, active low
    inout               BP_IO_OE,       // level translator enable (N)

    inout [7:0]         CRATE_ADDR,     // crate address from the PTC (U10 is fixed PTC -> FPGA, never driven)
    output              CRATE_ADDR_OE,  // U10 enable, active low (10k pull-up on the board)

    // PTC's I2C bus to the WIBs (BP.WIB_SCL/SDA through U12, enabled by QC_EN)
    input               I2C_SCL,
    inout               I2C_SDA,
    output              QC_EN,

    inout [15:0]        SOC_AUX_IO,     // PTC SoC aux IO, read back only

    // Local regulators and their monitors
    output              EN_3V3,
    output              EN_2V5,
    input               VP2V5_ALERT,
    input               VP3V3_ALERT,
    input               VP2V5_PG,
    input               VP3V3_PG,
    input               VP12_IV_ALERT,
    input               LOAD_IV_ALERT,

    // Loads
    output [5:0]        PWM,
    inout  [5:0]        LOAD_EN
    );

    // *** R/W register map (reg n is at 0x80020000 + 4*n) ***
    // Reg 0, level translator control: [16] enable U11 (BP_IO to the PTC),
    // [23] enable U10 (crate address from the PTC). Both translators are off at
    // power up (pull-ups on their OE pins) until these bits are set.
    wire        bp_io_en        = reg_rw_in[ 0*32 + 16];
    wire        crate_addr_en   = reg_rw_in[ 0*32 + 23];

    // Reg 1, timing control
    wire        ep_srst         = reg_rw_in[ 1*32 + 10];
    wire        ep_clk_sel      = reg_rw_in[ 1*32 + 11];
    wire        mmcm0_rst_n     = reg_rw_in[ 1*32 + 17];

    // Reg 2, 3, local regulators
    assign EN_3V3 = ~reg_rw_in[ 2*32];
    assign EN_2V5 = ~reg_rw_in[ 3*32];

    // Reg 11, emulated WIB slot: U14 clock MUX, TX demux and priority encode line
    wire [2:0]  wib_sel         = reg_rw_in[11*32 +: 3];
    assign MUX_SEL = wib_sel;

    // Reg 12, force priority encode lines low (test only), bit n = slot n
    wire [5:0]  bp_ovr          = reg_rw_in[12*32 +: 6];

    // Reg 13, load enables: [5:0] LOAD_EN level, [8] drive LOAD_EN (0 = leave the
    // pins tri-stated, as in earlier firmware, so the board's own pulls decide)
    wire [5:0]  load_en_val     = reg_rw_in[13*32 +: 6];
    wire        load_en_drive   = reg_rw_in[13*32 + 8];

    // Reg 21, WIB I2C emulation: [0] QC_EN (connect the FPGA to the PTC's WIB I2C
    // bus through U12) and answer as the WIB configuration slaves 0x38-0x3D
    wire        wib_i2c_en      = reg_rw_in[21*32];

    // Reg 20, timing endpoint address (default 0, the address the procedure's
    // "measure-delay 0" uses)
    wire [15:0] ep_addr         = reg_rw_in[20*32 +: 16];

    // *** Timing endpoint (emulated WIB) ***
    wire [3:0]  timing_stat;
    wire        ep_tx_dis;
    wire        clk125_from_ts;
    reg         timing_lock = 1'b0;

    pdts_endpoint_wrapper ts_ep_wrp
    (
        .addr       (ep_addr),
        .clk        (),
        .clk2x      (clk125_from_ts),
        .rdy        (),
        .rec_clk    (1'b0),
        .rec_d      (MUX_CLK),
        .rst        (),
        .sclk       (clk_axi),
        .srst       (ep_srst),
        .stat       (timing_stat),
        .sync       (),
        .sync_stb   (),
        .ts_clk_sel (ep_clk_sel),
        .tstamp     (),
        .tx_dis     (ep_tx_dis),
        .txd        (SYS_CMD)
    );

    always @(posedge clk_axi)
        timing_lock <= (timing_stat == 4'h8);
    assign TIMING_GOOD = timing_lock;

    // TX back to the PTC on the selected slot only. Combinational on purpose:
    // txd is a serial line in the endpoint's clock domain and must not be
    // re-sampled on clk_axi.
    genvar n;
    generate
        for (n = 0; n < 6; n = n + 1) begin : wib
            assign WIB_TX[n] = (wib_sel == n) ? SYS_CMD : 1'b0;
            // Priority encode lines idle high; the selected slot goes low while
            // the endpoint transmits (tx_dis low). bp_ovr forces a line low.
            assign BP_IO[n]  = ((wib_sel == n) ? ep_tx_dis : 1'b1) & ~bp_ovr[n];
        end
    endgenerate

    // *** Loads: reg 14 + n drives PWM[n] ***
    generate
        for (n = 0; n < 6; n = n + 1) begin : load
            wire [31:0] r = reg_rw_in[(14 + n)*32 +: 32];
            PWM pwm_inst
            (
                .clk      (clk_axi),
                .en       (r[9]),
                .rst      (r[8]),
                .duty_inc (r[7]),
                .duty_dec (r[6]),
                .duty     (r[5:3]),
                .div      (r[2:0]),
                .PWM_out  (PWM[n])
            );
            IOBUF load_en_buf (.T(~load_en_drive), .I(load_en_val[n]), .O(), .IO(LOAD_EN[n]));
        end
    endgenerate

    // *** Buffers ***
    IOBUF bpoe_buf (.T(~bp_io_en), .I(1'b0), .O(), .IO(BP_IO_OE));

    wire [7:0] crate_addr_in;
    IOBUF addroe_buf (.T(~crate_addr_en), .I(1'b0), .O(), .IO(CRATE_ADDR_OE));
    generate
        for (n = 0; n < 8; n = n + 1) begin : addr
            IOBUF addr_buf (.T(1'b1), .I(1'b0), .O(crate_addr_in[n]), .IO(CRATE_ADDR[n]));
        end
    endgenerate

    // *** WIB I2C configuration slaves ***
    wire       i2c_sda_in, i2c_sda_low;
    wire [7:0] i2c_matches, i2c_last_reg0;
    wire [2:0] i2c_last_slot;
    assign QC_EN = wib_i2c_en;
    IOBUF i2c_sda_buf (.T(~i2c_sda_low), .I(1'b0), .O(i2c_sda_in), .IO(I2C_SDA));
    wib_i2c_emul wib_i2c
    (
        .clk         (clk_axi),
        .en          (wib_i2c_en),
        .crate_id    ({2'b00, crate_addr_in}),
        .scl_in      (I2C_SCL),
        .sda_in      (i2c_sda_in),
        .sda_low     (i2c_sda_low),
        .match_count (i2c_matches),
        .last_slot   (i2c_last_slot),
        .last_reg0   (i2c_last_reg0)
    );

    wire [15:0] soc_aux_in;
    generate
        for (n = 0; n < 16; n = n + 1) begin : aux
            IOBUF aux_buf (.T(1'b1), .I(1'b0), .O(soc_aux_in[n]), .IO(SOC_AUX_IO[n]));
        end
    endgenerate

    // MMCM test clock
    wire mmcm0_locked;
    mmcm0 fake_clk
    (
        .clk_out1 (SOC_AUX_CLK),
        .resetn   (mmcm0_rst_n),
        .locked   (mmcm0_locked),
        .clk_in1  (clk_axi)
    );

    // *** RO register map (reg 64 + n is at 0x80020100 + 4*n) ***
    // Every bit is driven so unused bits read 0.
    wire [31:0] ro [0:63];
    generate
        for (n = 0; n < 64; n = n + 1) begin : ro_bus
            assign reg_ro_out[n*32 +: 32] = ro[n];
        end
    endgenerate

    // Reg 65 (0x80020104): timing status and lock, as before (0x18000000 = locked)
    assign ro[1]  = {3'b000, timing_lock, timing_stat, 24'd0};
    // Reg 66 (0x80020108): alerts and power good (alerts read 1 when asserted)
    assign ro[2]  = {19'd0, VP3V3_PG, VP2V5_PG, ~LOAD_IV_ALERT, ~VP3V3_ALERT, ~VP2V5_ALERT, 7'd0, ~VP12_IV_ALERT};
    // Reg 67 (0x8002010c): crate address on the backplane
    assign ro[3]  = {23'd0, crate_addr_en, crate_addr_in};
    // Reg 68 (0x80020110): PTC SoC aux IO
    assign ro[4]  = {16'd0, soc_aux_in};
    // Reg 69 (0x80020114): emulated WIB slot, endpoint TX, priority encode lines
    assign ro[5]  = {18'd0, BP_IO, 3'b000, ep_tx_dis, 1'b0, wib_sel};
    // Reg 70 (0x80020118): WIB I2C emulation: transactions answered, last slot, last reg 0 write
    assign ro[6]  = {8'd0, i2c_last_reg0, 5'd0, i2c_last_slot, i2c_matches};
    // Reg 125 (0x800201f4): QC firmware ID, "QC" + version
    assign ro[61] = 32'h5143_0003;
    // Reg 126 (0x800201f8), reg 127 (0x800201fc): test
    assign ro[62] = {31'd0, mmcm0_locked};
    assign ro[63] = 32'hdeadbeef;

    generate
        for (n = 0; n < 64; n = n + 1) begin : ro_zero
            if (n != 1 && n != 2 && n != 3 && n != 4 && n != 5 && n != 6 && n != 61 && n != 62 && n != 63)
                assign ro[n] = 32'd0;
        end
    endgenerate

endmodule
