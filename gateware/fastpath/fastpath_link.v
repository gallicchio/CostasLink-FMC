// fastpath_link.v - the whole way of an answer through the FPGA: a table that software fills (answers.v), the settling delay (settle.v), the silence after an answer
// (quiet.v), and the detectors' leg past them. For timing on a real chip (run_settle.tcl with "link"); fastpath_settle.v is the same with fixed tables.
// JTAG (USER1), 32 bits: 1 0 0000 0000 00 AAAAAAAA DDDDDDDDDDDD.. writes a table's entry; 0 .. sets quiet, ring, plain and `start`. Back comes the count of the ring's turns.
module fastpath_link #(parameter N = 24) (
    input  wire iw1_p, iw1_n, iw2_p, iw2_n, iw3_p, iw3_n, iw4_p, iw4_n,
    input  wire qw1_p, qw1_n, qw2_p, qw2_n, qw3_p, qw3_n, qw4_p, qw4_n,
    input  wire sgn_i_p, sgn_i_n, det_a_p, det_a_n, det_b_p, det_b_n,
    output wire txi0_p, txi0_n, txi1_p, txi1_n, txi2_p, txi2_n, txi3_p, txi3_n,
    output wire txq0_p, txq0_n, txq1_p, txq1_n, txq2_p, txq2_n, txq3_p, txq3_n,
    output wire trig0, trig1, trig2, trig3
);
    wire [7:0] w, tx;
    wire sgn, da, db;
    IBUFDS b0 (.I(iw1_p), .IB(iw1_n), .O(w[0]));
    IBUFDS b1 (.I(iw2_p), .IB(iw2_n), .O(w[1]));
    IBUFDS b2 (.I(iw3_p), .IB(iw3_n), .O(w[2]));
    IBUFDS b3 (.I(iw4_p), .IB(iw4_n), .O(w[3]));
    IBUFDS b4 (.I(qw1_p), .IB(qw1_n), .O(w[4]));
    IBUFDS b5 (.I(qw2_p), .IB(qw2_n), .O(w[5]));
    IBUFDS b6 (.I(qw3_p), .IB(qw3_n), .O(w[6]));
    IBUFDS b7 (.I(qw4_p), .IB(qw4_n), .O(w[7]));
    IBUFDS b8 (.I(sgn_i_p), .IB(sgn_i_n), .O(sgn));
    IBUFDS b9 (.I(det_a_p), .IB(det_a_n), .O(da));
    IBUFDS ba (.I(det_b_p), .IB(det_b_n), .O(db));
    OBUFDS o0 (.I(tx[0]), .O(txi0_p), .OB(txi0_n));
    OBUFDS o1 (.I(tx[1]), .O(txi1_p), .OB(txi1_n));
    OBUFDS o2 (.I(tx[2]), .O(txi2_p), .OB(txi2_n));
    OBUFDS o3 (.I(tx[3]), .O(txi3_p), .OB(txi3_n));
    OBUFDS o4 (.I(tx[4]), .O(txq0_p), .OB(txq0_n));
    OBUFDS o5 (.I(tx[5]), .O(txq1_p), .OB(txq1_n));
    OBUFDS o6 (.I(tx[6]), .O(txq2_p), .OB(txq2_n));
    OBUFDS o7 (.I(tx[7]), .O(txq3_p), .OB(txq3_n));

    // the settings and the tables, over JTAG
    wire tck, tdi, sel, shift, capture, update, osc, osc_g, clk_i, clk;
    reg  [31:0] turns = 0, sr = 0;
    (* dont_touch = "true" *) reg [N-1:0] start = 1;
    (* dont_touch = "true" *) reg plain = 0, ring = 0, silence = 0;
    BSCANE2 #(.JTAG_CHAIN(1)) u_bscan (.TCK(tck), .TDI(tdi), .SEL(sel), .SHIFT(shift), .CAPTURE(capture), .UPDATE(update), .TDO(sr[0]),
                                       .DRCK(), .RESET(), .RUNTEST(), .TMS());
    wire upd;
    BUFG u_upd (.I(update), .O(upd));
    always @(posedge tck)
        if (sel & capture) sr <= turns;                                  // read twice: it is not held while it is read
        else if (sel & shift) sr <= {tdi, sr[31:1]};
    always @(posedge upd) if (sel & ~sr[31]) {silence, ring, plain, start} <= sr[30 -: N + 3];
    // a clock for quiet.v: the chip's own configuration oscillator, some 50 MHz; a link has the station clock here
    STARTUPE3 u_start (.CFGMCLK(clk_i), .CFGCLK(), .DI(), .EOS(), .PREQ(), .DO(4'b0), .DTS(4'hF), .FCSBO(1'b1), .FCSBTS(1'b1), .GSR(1'b0), .GTS(1'b0), .KEYCLEARB(1'b1),
                       .PACK(1'b0), .USRCCLKO(1'b0), .USRCCLKTS(1'b1), .USRDONEO(1'b1), .USRDONETS(1'b1));
    BUFG u_clk (.I(clk_i), .O(clk));

    wire [11:0] d, idle;
    answers #(.W(12)) u_table (.wclk(upd), .we(sel & sr[31]), .wa(sr[19:12]), .wd(sr[11:0]), .w(w), .d(d), .base(idle));
    // the detectors' answer leg: it goes out at once, whatever the radio says, and before the silence
    wire [1:0] det = {db, da};
    wire       any = |det;
    wire       go, mute;
    wire [7:0] ans = {det[0] | det[1], det[0] & det[1], det[1], det[0], det[1] ^ sgn, det[0], det[1], det[0] ^ sgn};
    wire [11:0] base = {any ? ans : idle[11:4], idle[3:0]};
    wire [11:0] ov   = {{8{any | mute}}, {4{mute}}};
    settle #(.N(N), .W(12)) u_settle (.i_lo(w[1]), .i_hi(w[2]), .q_lo(w[5]), .q_hi(w[6]), .start(start), .plain(plain), .ring(ring),
                                      .d(d), .base(base), .ov(ov), .y({tx, trig3, trig2, trig1, trig0}), .go(go));
    quiet u_quiet (.clk(clk), .go(go), .on(silence), .mute(mute));

    (* dont_touch = "true" *) LUT2 #(.INIT(4'h8)) u_osc (.O(osc), .I0(go), .I1(ring));
    BUFG u_osc_g (.I(osc), .O(osc_g));
    always @(posedge osc_g) turns <= turns + 1;
endmodule
