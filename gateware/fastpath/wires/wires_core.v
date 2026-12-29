// wires_core.v - how long are the FPGA board's own wires from the chip to an empty FMC connector? Each pin drives weakly and listens to itself. The wave runs to the open
// end and comes back; until then the pin has moved by a third of its swing only, and its input buffer sees nothing. So the echo is the moment at which the pin sees its own edge.
//
// From fastpath/chip/chip_core.v: two sequencers of 64 steps of 4 ns, the second one's clock moved in steps of 11.9 ps; their exclusive or is a pulse of any width. An oscilloscope made of
// registers on a third clock, moved in the same steps, counts how often the signal and the chosen pin were 1. One pin at a time drives, all others are inputs with a weak pull-down.
//
//   0x000 r  "TIME": what the board's helper (gateware/timing/sw/timing_io.c) asks for      0x004 r  "WIRE"
//   0x008 rw which pins drive, 31..0      0x00C rw 35..32
//   0x010 w  move a clock: bit 0 the scope's (else the second sequencer's), bit 1 earlier; bits 31:16 how many steps       r  bit 0: still moving, bit 1: scope busy, bits 4 2: the MMCMs are locked
//   0x014 r  where the scope's clock stands, in steps from where it began (signed)         0x018 the same of the second sequencer's
//   0x01C w  look: k. 2^k rounds are counted         0x020 rw the pin that the scope looks at         0x024 w forget what was seen
//   0x028 r  pins seen high since then, 31..0; 0x02C 35..32      0x030, 0x034 seen low      0x038, 0x03C as they are
//   0x100    64 words, bit 0: the first sequencer      0x200  the second's      0x400 r  64 words: the counts, {the pin, the signal itself}
`default_nettype none
module wires_core #(parameter NP = 36) (
    input  wire        bclk, rstn,
    input  wire [15:0] awaddr, araddr, input wire awvalid, wvalid, bready, arvalid, rready, input wire [31:0] wdata,
    output wire        awready, wready, bvalid, arready, rvalid, output wire [1:0] bresp, rresp, output wire [31:0] rdata,
    input  wire        clk, clkb, clks, input wire [2:0] locked,             // 250 MHz each: the first sequencer's, the second's, the scope's
    output wire [NP-1:0] pad_o, pad_t, input wire [NP-1:0] pad_i,
    output reg  [1:0]  ps_en = 0, output reg ps_up = 0, input wire [1:0] ps_done   // bit 0: the scope's clock, bit 1: the second sequencer's
);
    wire wr_en, rd_en; wire [15:0] wa, ra; wire [31:0] wd; reg [31:0] rd;
    axil_regs #(.AW(16)) u_bus (.clk(bclk), .rstn(rstn), .s_axi_awaddr(awaddr), .s_axi_awvalid(awvalid), .s_axi_awready(awready), .s_axi_wdata(wdata), .s_axi_wvalid(wvalid),
        .s_axi_wready(wready), .s_axi_bresp(bresp), .s_axi_bvalid(bvalid), .s_axi_bready(bready), .s_axi_araddr(araddr), .s_axi_arvalid(arvalid), .s_axi_arready(arready), .s_axi_rdata(rdata),
        .s_axi_rresp(rresp), .s_axi_rvalid(rvalid), .s_axi_rready(rready), .wr_en(wr_en), .wr_addr(wa), .wr_data(wd), .rd_en(rd_en), .rd_done(), .rd_addr(ra), .rd_data(rd));

    (* dont_touch = "true" *) reg [35:0] on = 36'd0; reg [5:0] sel = 6'd0;
    reg [15:0] left = 0; reg which = 0, moving = 0; reg signed [15:0] at_s = 0, at_b = 0;
    always @(posedge bclk) begin
        ps_en <= 0;
        if (wr_en && wa == 16'h008) on[31:0] <= wd;
        if (wr_en && wa == 16'h00C) on[35:32] <= wd[3:0];
        if (wr_en && wa == 16'h020) sel <= wd[5:0];
        if (wr_en && wa == 16'h010 && left == 0) begin left <= wd[31:16]; which <= ~wd[0]; ps_up <= ~wd[1]; end
        else if (left != 0 && !moving) begin ps_en[which] <= 1'b1; moving <= 1'b1; end
        else if (moving && ps_done[which]) begin
            moving <= 1'b0; left <= left - 1'b1;
            if (which) at_b <= ps_up ? at_b + 1'b1 : at_b - 1'b1; else at_s <= ps_up ? at_s + 1'b1 : at_s - 1'b1;
        end
        if (!rstn) on <= 36'd0;
    end

    // ---- the two sequencers. Their counters are let go together, while all clocks still stand where the MMCMs put them
    reg [7:0] ra_ = 8'hFF; reg rel = 1; reg relb = 1, rels = 1;
    always @(posedge clk) begin ra_ <= {ra_[6:0], ~locked[0] | ~locked[1] | ~locked[2]}; rel <= |ra_; end
    always @(posedge clkb) relb <= rel;
    always @(posedge clks) rels <= rel;
    (* ram_style = "distributed" *) reg ma [0:63]; (* ram_style = "distributed" *) reg mb [0:63];
    integer i; initial for (i = 0; i < 64; i = i + 1) begin ma[i] = 1'b0; mb[i] = 1'b0; end
    always @(posedge bclk) begin if (wr_en && wa[15:8] == 8'h01) ma[wa[7:2]] <= wd[0]; if (wr_en && wa[15:8] == 8'h02) mb[wa[7:2]] <= wd[0]; end
    reg [5:0] ca = 0, cb = 0; (* dont_touch = "true" *) reg la = 0, lb = 0;
    always @(posedge clk)  begin ca <= rel ? 6'd0 : ca + 1'b1; la <= ma[ca]; end
    always @(posedge clkb) begin cb <= relb ? 6'd0 : cb + 1'b1; lb <= mb[cb]; end
    (* dont_touch = "true" *) wire sig; (* dont_touch = "true" *) LUT2 #(.INIT(4'h6)) u_x (.O(sig), .I0(la), .I1(lb));
    genvar k;
    generate for (k = 0; k < NP; k = k + 1) begin : out
        (* dont_touch = "true" *) LUT2 #(.INIT(4'h8)) u (.O(pad_o[k]), .I0(sig), .I1(on[k])); assign pad_t[k] = ~on[k]; end endgenerate

    // ---- what the pins say at rest
    (* ASYNC_REG = "true" *) reg [NP-1:0] p0 = 0, p1 = 0; reg [35:0] hi = 0, lo = 0; wire [35:0] now = {{36-NP{1'b0}}, p1};
    always @(posedge bclk) begin p0 <= pad_i; p1 <= p0; if (wr_en && wa == 16'h024) begin hi <= 0; lo <= 0; end else begin hi <= hi | now; lo <= lo | ~now; end end

    // ---- the scope
    (* dont_touch = "true", ASYNC_REG = "true" *) reg [NP:0] cap = 0, cap2 = 0; reg [NP:0] cap3 = 0; (* ASYNC_REG = "true" *) reg [5:0] sel0 = 0, sel1 = 0;
    reg [5:0] cs = 0; reg [5:0] b2 = 0, b3 = 0, b4 = 0, b5 = 0; reg [1:0] s3 = 0; reg [15:0] round = 0; reg run = 0, first = 0, r3 = 0, f3 = 0, r4 = 0, f4 = 0, r5 = 0, f5 = 0, done = 0;
    reg ask = 0; reg [3:0] kk = 0; (* ASYNC_REG = "true" *) reg [2:0] ask_s = 0; (* ASYNC_REG = "true" *) reg [1:0] done_b = 0; reg seen = 0;
    always @(posedge bclk) begin done_b <= {done_b[0], done}; if (wr_en && wa == 16'h01C) begin ask <= ~ask; kk <= wd[3:0]; end end
    wire busy = done_b[1] != ask;
    always @(posedge clks) begin
        sel0 <= sel; sel1 <= sel0;
        cap <= {sig, pad_i}; cap2 <= cap; cap3 <= cap2; cs <= rels ? 6'd0 : cs + 1'b1; b2 <= cs; b3 <= b2; s3 <= {cap3[sel1], cap3[NP]}; b4 <= b3; ask_s <= {ask_s[1:0], ask};
        if (cs == 6'd63) begin                                               // rounds begin and end with step 0
            if (run) begin first <= 1'b0; round <= round - 1'b1; if (round == 0) begin run <= 1'b0; seen <= ask_s[2]; end end
            else if (ask_s[2] != seen) begin run <= 1'b1; first <= 1'b1; round <= (16'd1 << kk) - 1'b1; end
        end
        r3 <= run; f3 <= first; r4 <= r3; f4 <= f3; r5 <= r4; f5 <= f4; b5 <= b4; if (!run && !r3 && !r4 && !r5) done <= seen;
    end
    wire [15:0] cnt [0:1];
    generate for (k = 0; k < 2; k = k + 1) begin : acc
        (* ram_style = "distributed" *) reg [15:0] m [0:63]; reg [15:0] old = 0; reg s4 = 0;
        always @(posedge clks) begin old <= m[b4]; s4 <= s3[k]; if (r5) m[b5] <= (f5 ? 16'd0 : old) + {15'd0, s4}; end
        assign cnt[k] = m[ra[7:2]];
    end endgenerate

    reg [31:0] q0 = 0, q1 = 0;
    always @(posedge bclk) begin
        case (ra)
            16'h000: q0 <= 32'h54494D45; 16'h004: q0 <= 32'h57495245; 16'h008: q0 <= on[31:0]; 16'h00C: q0 <= {28'd0, on[35:32]};
            16'h010: q0 <= {27'd0, locked, busy, left != 0}; 16'h014: q0 <= {{16{at_s[15]}}, at_s}; 16'h018: q0 <= {{16{at_b[15]}}, at_b}; 16'h020: q0 <= {26'd0, sel};
            16'h028: q0 <= hi[31:0]; 16'h02C: q0 <= {28'd0, hi[35:32]}; 16'h030: q0 <= lo[31:0]; 16'h034: q0 <= {28'd0, lo[35:32]}; 16'h038: q0 <= now[31:0]; 16'h03C: q0 <= {28'd0, now[35:32]};
            default: q0 <= 32'd0;
        endcase
        q1 <= {cnt[1], cnt[0]};
        rd <= ra[15:10] == 6'd1 ? q1 : q0;
    end
endmodule
`default_nettype wire
