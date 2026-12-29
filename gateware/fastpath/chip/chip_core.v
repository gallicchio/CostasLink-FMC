// chip_core.v - settle.v and quiet.v on a real FPGA with no card: who plays the comparators, and an oscilloscope made of registers.
//
// Two sequencers of 64 steps of 4 ns (256 ns, over and over) play the eight comparators. Each comparator is their exclusive or, and the second one's clock can be
// moved in steps of 11.9 ps. So any comparator can change at any moment, for any time: a pattern that is wrong for 0.7 ns, a peak of noise of 0.3 ns.
// The scope: eight nets go to eight registers on a third clock that can be moved in the same steps. Over 2^k rounds it counts how often each net was 1 in each of
// the 64 steps. Moved through 4 ns, that is the waveform of 256 ns with 336 points a step.
//
//   0x000 r  "TIME": what the board's helper (gateware/timing/sw/timing_io.c) asks for      0x004 r  "SETL", or "SETM" with MEM = 1
//   0x008 rw the chain's start bits (24)      0x00C rw 1: plain, 2: ring, 4: quiet, 8: ov, 16: IW2 goes out of two pins and comes back in
//   0x010 w  move a clock: bit 0 the scope's (else the second sequencer's), bit 1 earlier; bits 31:16 how many steps       r  bit 0: still moving, bit 1: scope busy, bits 4 2: the MMCMs are locked
//   0x014 rw where the scope's clock stands, in steps from where it began (signed)         0x018 the same of the second sequencer's
//   0x01C w  look: k. 2^k rounds are counted         0x020 w  count the ring for 2^20 bus clocks (10.5 ms)     r  the count, bit 31 while it runs
//   0x100    64 words: the first sequencer's bytes {QW4..QW1, IW4..IW1}      0x200  the second's
//   0x400 r  64 x 4 words: the counts, two nets a word: comparator IW2, go | y0, y1 | y2, y3 | mute, the ruler (with 16 in 0x00C: the two pins read back)
//   0x800 w  256 words, with MEM = 1: the table of answers (answers.v), eight outputs a pattern. With MEM = 0 the tables are fixed.
// The ruler is IW2 again after a walk through far places of the chip: mostly wire, where the chain is mostly gates.
`default_nettype none
module chip_core #(parameter N = 24, RB = 20, MEM = 0) (
    input  wire        bclk, rstn,
    input  wire [15:0] awaddr, araddr, input wire awvalid, wvalid, bready, arvalid, rready, input wire [31:0] wdata,
    output wire        awready, wready, bvalid, arready, rvalid, output wire [1:0] bresp, rresp, output wire [31:0] rdata,
    input  wire        clk, clkb, clks, input wire [2:0] locked,             // 250 MHz each: the first sequencer's and quiet's, the second's, the scope's
    output wire [1:0]  pad_o, input wire [1:0] pad_i,
    output reg  [1:0]  ps_en = 0, output reg ps_up = 0, input wire [1:0] ps_done   // bit 0: the scope's clock, bit 1: the second sequencer's
);
    wire wr_en, rd_en; wire [15:0] wa, ra; wire [31:0] wd; reg [31:0] rd;
    axil_regs #(.AW(16)) u_bus (.clk(bclk), .rstn(rstn), .s_axi_awaddr(awaddr), .s_axi_awvalid(awvalid), .s_axi_awready(awready), .s_axi_wdata(wdata), .s_axi_wvalid(wvalid),
        .s_axi_wready(wready), .s_axi_bresp(bresp), .s_axi_bvalid(bvalid), .s_axi_bready(bready), .s_axi_araddr(araddr), .s_axi_arvalid(arvalid), .s_axi_arready(arready), .s_axi_rdata(rdata),
        .s_axi_rresp(rresp), .s_axi_rvalid(rvalid), .s_axi_rready(rready), .wr_en(wr_en), .wr_addr(wa), .wr_data(wd), .rd_en(rd_en), .rd_done(), .rd_addr(ra), .rd_data(rd));

    // ---- the settings
    (* dont_touch = "true" *) reg [N-1:0] start = 1;
    (* dont_touch = "true" *) reg plain = 1, ring = 0, hush = 0, over = 0, loop = 0;
    reg [15:0] left = 0; reg which = 0, moving = 0; reg signed [15:0] at_s = 0, at_b = 0;
    always @(posedge bclk) begin
        ps_en <= 0;
        if (wr_en && wa == 16'h008) start <= wd[N-1:0];
        if (wr_en && wa == 16'h00C) {loop, over, hush, ring, plain} <= wd[4:0];
        if (wr_en && wa == 16'h010 && left == 0) begin left <= wd[31:16]; which <= ~wd[0]; ps_up <= ~wd[1]; end
        else if (left != 0 && !moving) begin ps_en[which] <= 1'b1; moving <= 1'b1; end
        else if (moving && ps_done[which]) begin
            moving <= 1'b0; left <= left - 1'b1;
            if (which) at_b <= ps_up ? at_b + 1'b1 : at_b - 1'b1; else at_s <= ps_up ? at_s + 1'b1 : at_s - 1'b1;
        end
    end

    // ---- the two sequencers. Their counters are let go together, while all clocks still stand where the MMCMs put them
    reg [7:0] ra_ = 8'hFF; reg rel = 1; reg relb = 1, rels = 1;
    always @(posedge clk) begin ra_ <= {ra_[6:0], ~locked[0] | ~locked[1] | ~locked[2]}; rel <= |ra_; end
    always @(posedge clkb) relb <= rel;
    always @(posedge clks) rels <= rel;
    (* ram_style = "distributed" *) reg [7:0] ma [0:63]; (* ram_style = "distributed" *) reg [7:0] mb [0:63];
    integer i; initial for (i = 0; i < 64; i = i + 1) begin ma[i] = 8'h00; mb[i] = 8'h00; end
    always @(posedge bclk) begin if (wr_en && wa[15:8] == 8'h01) ma[wa[7:2]] <= wd[7:0]; if (wr_en && wa[15:8] == 8'h02) mb[wa[7:2]] <= wd[7:0]; end
    reg [5:0] ca = 0, cb = 0; (* dont_touch = "true" *) reg [7:0] la = 8'h00, lb = 0;
    always @(posedge clk)  begin ca <= rel ? 6'd0 : ca + 1'b1; la <= ma[ca]; end
    always @(posedge clkb) begin cb <= relb ? 6'd0 : cb + 1'b1; lb <= mb[cb]; end
    (* dont_touch = "true" *) wire [7:0] w;                                 // the comparators
    genvar k;
    generate for (k = 0; k < 8; k = k + 1) begin : cmp (* dont_touch = "true" *) LUT2 #(.INIT(4'h6)) u (.O(w[k]), .I0(la[k]), .I1(lb[k])); end endgenerate

    // ---- what is under test: a table for each output, settle.v, quiet.v
    localparam [8*256-1:0] T = {                                             // the first eight of fastpath.v's unrelated tables
        256'h8A9A276BCFBFA1C877C56284DAB79CD4C2B3293D20E9E5EAF02AC60ACC93ED87, 256'h90CFD47D7C19BB42158D9554F7B46BCED55C4D79FD5F24D6613C31C3839A2DDF,
        256'h324E7738926CFBE5F4BF8D8D8C31D763DA06C80ABB1185EB4F7C7B5757F59584, 256'hB7E151628AED2A6ABF7158809CF4F3C762E7160F38B4DA56A784D9045190CFEF,
        256'hBA7C9045F12C7F9924A19947B3916CF70801F2E2858EFC16636920D871574E69, 256'h9216D5D98979FB1BD1310BA698DFB5AC2FFD72DBD01ADFB7B8E1AFED6A267E96,
        256'h452821E638D01377BE5466CF34E90C6CC0AC29B7C97C50DD3F84D5B5B5470917, 256'h243F6A8885A308D313198A2E03707344A4093822299F31D0082EFA98EC4E6C89};
    (* dont_touch = "true" *) wire [7:0] d, y; wire [7:0] idle; wire go, mute;
    generate if (MEM) begin : filled
        answers #(.W(8)) u_table (.wclk(bclk), .we(wr_en && wa[15:10] == 6'd2), .wa(wa[9:2]), .wd(wd[7:0]), .w(w), .d(d), .base(idle));
    end else for (k = 0; k < 8; k = k + 1) begin : tb assign d[k] = T[256*k +: 256] >> w; assign idle[k] = T[256*k + 8'h00]; end endgenerate
    settle #(.N(N), .W(8)) u_settle (.i_lo(w[1]), .i_hi(w[2]), .q_lo(w[5]), .q_hi(w[6]), .start(start), .plain(plain), .ring(ring), .d(d), .base(idle), .ov({8{mute | over}}), .y(y), .go(go));
    quiet u_quiet (.clk(clk), .go(go), .on(hush), .mute(mute));
    (* dont_touch = "true" *) wire [4:0] walk; assign walk[0] = w[1];        // the ruler
    generate for (k = 0; k < 4; k = k + 1) begin : rul (* dont_touch = "true" *) LUT1 #(.INIT(2'h2)) u (.O(walk[k+1]), .I0(walk[k])); end endgenerate

    generate for (k = 0; k < 2; k = k + 1) begin : out (* dont_touch = "true" *) LUT2 #(.INIT(4'h8)) u (.O(pad_o[k]), .I0(w[1]), .I1(loop)); end endgenerate

    // ---- the scope
    wire [9:0] net = {pad_i, walk[4], mute, y[3:0], go, w[1]};
    (* dont_touch = "true", ASYNC_REG = "true" *) reg [9:0] cap = 0, cap2 = 0;
    reg [5:0] cs = 0; reg [5:0] b2 = 0, b3 = 0, b4 = 0; reg [9:0] s3 = 0; reg [15:0] round = 0; reg run = 0, first = 0, r3 = 0, f3 = 0, r4 = 0, f4 = 0, done = 0;
    reg ask = 0; reg [3:0] kk = 0; (* ASYNC_REG = "true" *) reg [2:0] ask_s = 0; (* ASYNC_REG = "true" *) reg [1:0] done_b = 0; reg seen = 0;
    always @(posedge bclk) begin done_b <= {done_b[0], done}; if (wr_en && wa == 16'h01C) begin ask <= ~ask; kk <= wd[3:0]; end end
    wire busy = done_b[1] != ask;
    always @(posedge clks) begin
        cap <= net; cap2 <= cap; cs <= rels ? 6'd0 : cs + 1'b1; b2 <= cs; s3 <= cap2; b3 <= b2; ask_s <= {ask_s[1:0], ask};
        if (cs == 6'd63) begin                                               // rounds begin and end with step 0
            if (run) begin first <= 1'b0; round <= round - 1'b1; if (round == 0) begin run <= 1'b0; seen <= ask_s[2]; end end
            else if (ask_s[2] != seen) begin run <= 1'b1; first <= 1'b1; round <= (16'd1 << kk) - 1'b1; end
        end
        r3 <= run; f3 <= first; r4 <= r3; f4 <= f3; b4 <= b3; if (!run && !r3 && !r4) done <= seen;
    end
    wire [15:0] cnt [0:9]; wire [5:0] rbin = ra[9:4];
    generate for (k = 0; k < 10; k = k + 1) begin : acc
        (* ram_style = "distributed" *) reg [15:0] m [0:63]; reg [15:0] old = 0; reg s4 = 0;
        always @(posedge clks) begin old <= m[b3]; s4 <= s3[k]; if (r4) m[b4] <= (f4 ? 16'd0 : old) + {15'd0, s4}; end
        assign cnt[k] = m[rbin];
    end endgenerate

    // ---- the ring's counter
    wire osc, osc_g; reg [RB+1:0] gate = 0; (* ASYNC_REG = "true" *) reg [1:0] g_s = 0; reg [31:0] turns = 0; reg gd = 0;
    (* dont_touch = "true" *) LUT2 #(.INIT(4'h8)) u_osc (.O(osc), .I0(go), .I1(ring));
    BUFG u_osc_g (.I(osc), .O(osc_g));
    always @(posedge bclk) if (wr_en && wa == 16'h020) gate <= {2'b11, {RB{1'b0}}}; else if (gate[RB+1]) gate <= gate - 1'b1;
    reg open_r = 0; always @(posedge bclk) open_r <= gate[RB+1] && !gate[RB];                 // 2^RB clocks
    always @(posedge osc_g) begin g_s <= {g_s[0], open_r}; gd <= g_s[1]; if (g_s[1] & ~gd) turns <= 32'd1; else if (g_s[1]) turns <= turns + 1'b1; end

    reg [31:0] q0 = 0, q1 = 0;
    always @(posedge bclk) begin
        case (ra)
            16'h000: q0 <= 32'h54494D45; 16'h004: q0 <= MEM ? 32'h5345544D : 32'h5345544C; 16'h008: q0 <= {{32-N{1'b0}}, start}; 16'h00C: q0 <= {27'd0, loop, over, hush, ring, plain};
            16'h010: q0 <= {27'd0, locked, busy, left != 0}; 16'h014: q0 <= {{16{at_s[15]}}, at_s}; 16'h018: q0 <= {{16{at_b[15]}}, at_b}; 16'h020: q0 <= {gate[RB+1], turns[30:0]};
            default: q0 <= 32'd0;
        endcase
        q1 <= loop && ra[3:2] == 2'd3 ? {cnt[9], cnt[8]} : {cnt[{1'b0, ra[3:2], 1'b1}], cnt[{1'b0, ra[3:2], 1'b0}]};
        rd <= ra[15:10] == 6'd1 ? q1 : q0;
    end
endmodule
`default_nettype wire
