`timescale 1ns / 1ps
//////////////////////////////////////////////////////////////////////////////////
// I2C slave that answers like the WIB's PTC configuration slave
// (wib_i2cSlaveTop in DUNE-DAQ dune-wib-firmware / wib_sim), for all 6 WIB slots
// at once, so the PTC's I2C path to the WIBs can be tested on the QC board.
//
// Address 0x38 | slot (0x38-0x3D). Register map per slot, as on the WIB:
//   0-3  read/write (on the WIB, reg 0 = {bus_select, activate} of the I2C wormhole)
//   4    {crate[4:0], slot}
//   5    {3'b111, crate[9:5]}
//   6    0xBE
//   7    0xBA
// Write: [addr+W] [reg] [data]... (auto increment). Read: [addr+R] [data]... from
// the register pointer. Written independently from the WIB code.
//////////////////////////////////////////////////////////////////////////////////

module wib_i2c_emul (
    input            clk,         // 100 MHz
    input            en,          // answer only when enabled
    input  [9:0]     crate_id,
    input            scl_in,
    input            sda_in,
    output reg       sda_low = 1'b0,   // 1 = pull SDA low
    output reg [7:0] match_count = 8'd0,
    output reg [2:0] last_slot = 3'd0,
    output reg [7:0] last_reg0 = 8'd0
);
    // --- synchronise and filter (8 clocks = 80 ns) ---
    reg [2:0] scl_sync = 3'b111, sda_sync = 3'b111;
    reg [3:0] scl_cnt = 0, sda_cnt = 0;
    reg       scl = 1'b1, sda = 1'b1, scl_d = 1'b1, sda_d = 1'b1;
    always @(posedge clk) begin
        scl_sync <= {scl_sync[1:0], scl_in};
        sda_sync <= {sda_sync[1:0], sda_in};
        if (scl_sync[2] == scl) scl_cnt <= 0;
        else if (scl_cnt == 4'd7) begin scl <= scl_sync[2]; scl_cnt <= 0; end
        else scl_cnt <= scl_cnt + 1'b1;
        if (sda_sync[2] == sda) sda_cnt <= 0;
        else if (sda_cnt == 4'd7) begin sda <= sda_sync[2]; sda_cnt <= 0; end
        else sda_cnt <= sda_cnt + 1'b1;
        scl_d <= scl;
        sda_d <= sda;
    end
    wire scl_rise = scl & ~scl_d;
    wire scl_fall = ~scl & scl_d;
    wire start    = scl & scl_d & sda_d & ~sda;
    wire stop     = scl & scl_d & ~sda_d & sda;

    // --- registers 0-3 for each slot ---
    reg [7:0] rw_regs [0:23];
    integer i;
    initial for (i = 0; i < 24; i = i + 1) rw_regs[i] = 8'd0;

    localparam IDLE = 3'd0, ADDR = 3'd1, ACK_ADDR = 3'd2, WBYTE = 3'd3,
               ACK_W = 3'd4, RDATA = 3'd5, RACK = 3'd6;
    reg [2:0] state = IDLE;
    reg [3:0] bitcnt = 0;
    reg [7:0] shift = 0;
    reg [7:0] tx = 0;
    reg [2:0] slot = 0;
    reg [7:0] ptr = 0;
    reg       rw = 0, first = 0, nack = 0;

    function [7:0] rd;
        input [2:0] s;
        input [7:0] r;
        case (r)
            8'd0, 8'd1, 8'd2, 8'd3: rd = rw_regs[s * 4 + r[1:0]];
            8'd4: rd = {crate_id[4:0], s};
            8'd5: rd = {3'b111, crate_id[9:5]};
            8'd6: rd = 8'hBE;
            8'd7: rd = 8'hBA;
            default: rd = 8'h00;
        endcase
    endfunction

    wire [6:0] addr7 = shift[7:1];
    wire       addr_hit = en && addr7[6:3] == 4'b0111 && addr7[2:0] < 3'd6;   // 0x38-0x3D

    always @(posedge clk) begin
        if (start) begin
            state <= ADDR; bitcnt <= 0; sda_low <= 1'b0;
        end else if (stop) begin
            state <= IDLE; sda_low <= 1'b0;
        end else case (state)
            IDLE: sda_low <= 1'b0;
            ADDR: begin
                if (scl_rise) begin shift <= {shift[6:0], sda}; bitcnt <= bitcnt + 1'b1; end
                if (scl_fall && bitcnt == 4'd8) begin
                    if (addr_hit) begin
                        sda_low <= 1'b1;               // ACK
                        rw <= shift[0];
                        slot <= addr7[2:0];
                        last_slot <= addr7[2:0];
                        match_count <= match_count + 1'b1;
                        state <= ACK_ADDR;
                    end else
                        state <= IDLE;
                end
            end
            ACK_ADDR: if (scl_fall) begin
                if (rw) begin
                    tx <= rd(slot, ptr); ptr <= ptr + 1'b1;
                    sda_low <= ~rd(slot, ptr) >> 7;
                    bitcnt <= 4'd1;
                    state <= RDATA;
                end else begin
                    sda_low <= 1'b0;
                    bitcnt <= 0; first <= 1'b1;
                    state <= WBYTE;
                end
            end
            WBYTE: begin
                if (scl_rise) begin shift <= {shift[6:0], sda}; bitcnt <= bitcnt + 1'b1; end
                if (scl_fall && bitcnt == 4'd8) begin
                    sda_low <= 1'b1;                   // ACK
                    if (first) begin
                        ptr <= shift; first <= 1'b0;
                    end else begin
                        if (ptr < 8'd4) rw_regs[slot * 4 + ptr[1:0]] <= shift;
                        if (ptr == 8'd0) last_reg0 <= shift;
                        ptr <= ptr + 1'b1;
                    end
                    state <= ACK_W;
                end
            end
            ACK_W: if (scl_fall) begin
                sda_low <= 1'b0; bitcnt <= 0; state <= WBYTE;
            end
            RDATA: if (scl_fall) begin
                if (bitcnt < 4'd8) begin
                    sda_low <= ~tx[7 - bitcnt];
                    bitcnt <= bitcnt + 1'b1;
                end else begin
                    sda_low <= 1'b0;                   // release for the master's ACK/NACK
                    state <= RACK;
                end
            end
            RACK: begin
                if (scl_rise) nack <= sda;
                if (scl_fall) begin
                    if (nack) state <= IDLE;
                    else begin
                        tx <= rd(slot, ptr); ptr <= ptr + 1'b1;
                        sda_low <= ~rd(slot, ptr) >> 7;
                        bitcnt <= 4'd1;
                        state <= RDATA;
                    end
                end
            end
            default: state <= IDLE;
        endcase
    end
endmodule
