// The clockless path of one module, for timing only (docs/research/FASTPATH_TIMING.md).
// Eight window comparators and two detectors come in as LVDS; a table of the eight windows drives each trigger
// line (the challenge leg) and, combined with the detectors, each transmit line (the answer leg and the radio's
// own turnaround). No clock is in any path. The tables are fixed 256-entry functions with no structure, so the
// tools cannot simplify them. What a table that software fills costs more: fastpath_link.v, 0.1 to 0.3 ns at the slow corner.
module fastpath (
    input  wire iw1_p, iw1_n, iw2_p, iw2_n, iw3_p, iw3_n, iw4_p, iw4_n,
    input  wire qw1_p, qw1_n, qw2_p, qw2_n, qw3_p, qw3_n, qw4_p, qw4_n,
    input  wire sgn_i_p, sgn_i_n, det_a_p, det_a_n, det_b_p, det_b_n,
    output wire txi0_p, txi0_n, txi1_p, txi1_n, txi2_p, txi2_n, txi3_p, txi3_n,
    output wire txq0_p, txq0_n, txq1_p, txq1_n, txq2_p, txq2_n, txq3_p, txq3_n,
    output wire trig0, trig1, trig2, trig3
);
    // the transmit drive is eight LVDS pairs, each steering its current one way or the other (PLAN.md 3.4)
    wire txi0, txi1, txi2, txi3, txq0, txq1, txq2, txq3;
    OBUFDS o0 (.I(txi0), .O(txi0_p), .OB(txi0_n));
    OBUFDS o1 (.I(txi1), .O(txi1_p), .OB(txi1_n));
    OBUFDS o2 (.I(txi2), .O(txi2_p), .OB(txi2_n));
    OBUFDS o3 (.I(txi3), .O(txi3_p), .OB(txi3_n));
    OBUFDS o4 (.I(txq0), .O(txq0_p), .OB(txq0_n));
    OBUFDS o5 (.I(txq1), .O(txq1_p), .OB(txq1_n));
    OBUFDS o6 (.I(txq2), .O(txq2_p), .OB(txq2_n));
    OBUFDS o7 (.I(txq3), .O(txq3_p), .OB(txq3_n));
    wire [7:0] w;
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

    // twelve unrelated 256-entry tables (digits of pi, e and sqrt 2 in hexadecimal: no structure to exploit)
    localparam [255:0] T0  = 256'h243F6A8885A308D313198A2E03707344A4093822299F31D0082EFA98EC4E6C89;
    localparam [255:0] T1  = 256'h452821E638D01377BE5466CF34E90C6CC0AC29B7C97C50DD3F84D5B5B5470917;
    localparam [255:0] T2  = 256'h9216D5D98979FB1BD1310BA698DFB5AC2FFD72DBD01ADFB7B8E1AFED6A267E96;
    localparam [255:0] T3  = 256'hBA7C9045F12C7F9924A19947B3916CF70801F2E2858EFC16636920D871574E69;
    localparam [255:0] T4  = 256'hB7E151628AED2A6ABF7158809CF4F3C762E7160F38B4DA56A784D9045190CFEF;
    localparam [255:0] T5  = 256'h324E7738926CFBE5F4BF8D8D8C31D763DA06C80ABB1185EB4F7C7B5757F59584;
    localparam [255:0] T6  = 256'h90CFD47D7C19BB42158D9554F7B46BCED55C4D79FD5F24D6613C31C3839A2DDF;
    localparam [255:0] T7  = 256'h8A9A276BCFBFA1C877C56284DAB79CD4C2B3293D20E9E5EAF02AC60ACC93ED87;
    localparam [255:0] T8  = 256'h6A09E667F3BCC908B2FB1366EA957D3E3ADEC17512775099DA2F590B0667322A;
    localparam [255:0] T9  = 256'h95F9060875714587531957435A0B4C9CC9A4D0E81B9F8C9F3E2C9B0D2A6E5F71;
    localparam [255:0] T10 = 256'h1F83D9ABFB41BD6B5BE0CD19137E2179510E527FADE682D19B05688C2B3E6C1F;
    localparam [255:0] T11 = 256'h428A2F9871374491B5C0FBCFE9B5DBA53956C25B59F111F1923F82A4AB1C5ED5;

    // the challenge leg: comparators to triggers
    assign trig0 = T0[w];
    assign trig1 = T1[w];
    assign trig2 = T2[w];
    assign trig3 = T3[w];
    // the transmit lines: a table of the windows, overridden by the detectors (the answer leg), with the sign
    wire [1:0] det = {db, da};
    assign txi0 = (det == 2'b00) ? T4[w]  : det[0] ^ sgn;
    assign txi1 = (det == 2'b00) ? T5[w]  : det[1];
    assign txi2 = (det == 2'b00) ? T6[w]  : det[0];
    assign txi3 = (det == 2'b00) ? T7[w]  : det[1] ^ sgn;
    assign txq0 = (det == 2'b00) ? T8[w]  : det[0];
    assign txq1 = (det == 2'b00) ? T9[w]  : det[1];
    assign txq2 = (det == 2'b00) ? T10[w] : det[0] & det[1];
    assign txq3 = (det == 2'b00) ? T11[w] : det[0] | det[1];
endmodule
