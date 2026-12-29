// fastpath_settle.v - fastpath.v with the settling delay (settle.v) between the tables and the pins, for timing on a real chip (run_settle.tcl).
// The settings come over JTAG (USER1): 24 bits of `start`, plain, ring; back comes a count of the ring's turns. Nothing here runs from a clock but that register.
module fastpath_settle #(parameter N = 24) (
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

    // the same twelve unrelated 256-entry tables as fastpath.v
    localparam [12*256-1:0] T = {
        256'h428A2F9871374491B5C0FBCFE9B5DBA53956C25B59F111F1923F82A4AB1C5ED5, 256'h1F83D9ABFB41BD6B5BE0CD19137E2179510E527FADE682D19B05688C2B3E6C1F,
        256'h95F9060875714587531957435A0B4C9CC9A4D0E81B9F8C9F3E2C9B0D2A6E5F71, 256'h6A09E667F3BCC908B2FB1366EA957D3E3ADEC17512775099DA2F590B0667322A,
        256'h8A9A276BCFBFA1C877C56284DAB79CD4C2B3293D20E9E5EAF02AC60ACC93ED87, 256'h90CFD47D7C19BB42158D9554F7B46BCED55C4D79FD5F24D6613C31C3839A2DDF,
        256'h324E7738926CFBE5F4BF8D8D8C31D763DA06C80ABB1185EB4F7C7B5757F59584, 256'hB7E151628AED2A6ABF7158809CF4F3C762E7160F38B4DA56A784D9045190CFEF,
        256'hBA7C9045F12C7F9924A19947B3916CF70801F2E2858EFC16636920D871574E69, 256'h9216D5D98979FB1BD1310BA698DFB5AC2FFD72DBD01ADFB7B8E1AFED6A267E96,
        256'h452821E638D01377BE5466CF34E90C6CC0AC29B7C97C50DD3F84D5B5B5470917, 256'h243F6A8885A308D313198A2E03707344A4093822299F31D0082EFA98EC4E6C89};
    localparam [7:0] IDLE = 8'h00;                                       // {QW4..QW1, IW4..IW1} at the idle: all low (settle.v)
    (* dont_touch = "true" *) wire [11:0] d;
    wire [11:0] idle, base, ov;
    genvar k;
    generate
        for (k = 0; k < 12; k = k + 1) begin : tb
            assign d[k] = T[256*k +: 256] >> w;
            assign idle[k] = T[256*k + IDLE];
        end
    endgenerate
    // the detectors' answer leg, as in fastpath.v: it goes out at once, whatever the radio says
    wire [1:0] det = {db, da};
    wire       any = |det;
    wire [7:0] ans = {det[0] | det[1], det[0] & det[1], det[1], det[0], det[1] ^ sgn, det[0], det[1], det[0] ^ sgn};
    assign base = {any ? ans : idle[11:4], idle[3:0]};
    assign ov   = {{8{any}}, 4'b0000};

    (* dont_touch = "true" *) reg [N-1:0] start = 1;
    (* dont_touch = "true" *) reg plain = 0, ring = 0;
    wire go;
    settle #(.N(N), .W(12)) u_settle (.i_lo(w[1]), .i_hi(w[2]), .q_lo(w[5]), .q_hi(w[6]), .start(start), .plain(plain), .ring(ring),
                                      .d(d), .base(base), .ov(ov), .y({tx, trig3, trig2, trig1, trig0}), .go(go));

    // settings and the ring's count, over JTAG
    wire tck, tdi, sel, shift, capture, update, osc, osc_g;
    BSCANE2 #(.JTAG_CHAIN(1)) u_bscan (.TCK(tck), .TDI(tdi), .SEL(sel), .SHIFT(shift), .CAPTURE(capture), .UPDATE(update), .TDO(sr[0]),
                                       .DRCK(), .RESET(), .RUNTEST(), .TMS());
    (* dont_touch = "true" *) LUT2 #(.INIT(4'h8)) u_osc (.O(osc), .I0(go), .I1(ring));
    BUFG u_osc_g (.I(osc), .O(osc_g));
    reg [31:0] turns = 0, sr = 0;
    always @(posedge osc_g) turns <= turns + 1;
    always @(posedge tck)
        if (sel & capture) sr <= turns;                                  // read twice: it is not held while it is read
        else if (sel & shift) sr <= {tdi, sr[31:1]};
    always @(posedge update) if (sel) {ring, plain, start} <= sr[31 -: N + 2];
endmodule
