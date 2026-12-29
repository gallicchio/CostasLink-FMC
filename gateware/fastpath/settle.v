// settle.v - the settling delay of the clockless decision (docs/research/FASTPATH_TIMING.md).
//
// Eight comparators say where the signal is, and a table turns their pattern into an answer. On the way from the idle
// to a far point of the 5 x 5 grid the signal crosses other points' windows, so for up to 0.85 ns the pattern is a
// wrong one. This module lets the table's answer out only when the signal has been away from the idle for a set time.
//
//   away   one of the four thresholds round the idle is crossed. They are the idle's own window, as the card's lines have it: IW2 and QW2
//          watch the arms' negative legs and are high BELOW their edges (I under 0.5 steps, Q under -0.5), IW3 and QW3 are high above theirs
//          (I over 1.5, Q over 0.5). At the idle, I = 1 and Q = 0, all eight lines of the card are low, and any that rises is news.
//          (Until 2026-12-29 this file took IW2 and QW2 for high above, as if all eight watched positive legs: `away` would have stood high
//          for ever on a card. The bring-up core's model of the board, made from KiCad's netlist, showed it.)
//   x      a chain of N gates. `away` enters at the stage whose `start` bit is 1 and runs down from there, so N - k
//          gates delay it for start[k]. Every gate also needs `away` itself: when the signal comes back, or when it was
//          only a peak of noise, the whole chain clears at once and is ready again.
//   go     the end of the chain: the signal has been away all that time without a break.
//   q      the table's answer, followed while go = 0 and held while go = 1. So the windows that the signal crosses on its
//          way back to the idle do not show either.
//   y      the held answer while go = 1, else the idle's. The table works while the chain runs, so its own delay costs
//          nothing. plain = 1: the table's output at every moment, as in fastpath.v (enough for the 3 x 3 grid).
//          ov = 1: `base` goes out whatever the radio says (the detectors' answer leg).
//   ring   1: the chain feeds itself and rings; its period, less that with another start, is the gates' delay on this
//          chip at this temperature. That is how a setting in stages becomes one in nanoseconds.
//   hold   only for the ring: once go has risen, `away` stays down until every gate of the chain is down. Without it the
//          last gate, cleared before the one in front of it, rose a second time, and a counter saw two edges a turn
//          (measured on a ZU9EG, 2026-12-29: `away` reaches the gates up to 0.4 ns apart; a simulation with equal wires
//          does not show it). For the same reason a return to the idle must last about 0.5 ns to clear all 24 gates.
//
// No clock anywhere. The gates are placed by hand as LUTs, because a synthesizer would remove a chain that does nothing
// but wait. The three loops (q, the ring, and its hold) are meant; the constraints file says so to Vivado.
`default_nettype none
module settle #(parameter N = 24, W = 12) (
    input  wire         i_lo, i_hi, q_lo, q_hi,      // IW2, IW3, QW2, QW3
    input  wire [N-1:0] start,                       // one bit 1: where the chain begins
    input  wire         plain, ring,
    input  wire [W-1:0] d,                           // the table's answer to the pattern of this moment
    input  wire [W-1:0] base, ov,                    // the idle's answer; the override (then base is what it overrides with)
    output wire [W-1:0] y,
    output wire         go
);
    (* dont_touch = "true" *) wire away;
    (* dont_touch = "true" *) wire [N:0] x;
    assign x[0] = 1'b0;
    wire any = |x[N:1];
    (* dont_touch = "true" *) wire hold;
    (* dont_touch = "true" *) LUT4 #(.INIT(16'hEA00)) u_hold (.O(hold), .I0(x[N]), .I1(any), .I2(hold), .I3(ring));       // ring & (go | any & hold)
    // ring ? !hold : i_lo | i_hi | q_lo | q_hi
    (* dont_touch = "true" *) LUT6 #(.INIT(64'h0000FFFEFFFFFFFE)) u_away (.O(away), .I0(i_lo), .I1(i_hi), .I2(q_lo), .I3(q_hi), .I4(ring), .I5(hold));
    genvar k;
    generate
        for (k = 0; k < N; k = k + 1) begin : st     // away & (start | the stage before)
            (* dont_touch = "true" *) LUT3 #(.INIT(8'hA8)) u (.O(x[k+1]), .I0(away), .I1(start[k]), .I2(x[k]));
        end
        for (k = 0; k < W; k = k + 1) begin : an
            (* dont_touch = "true" *) wire q;
            (* dont_touch = "true" *) LUT3 #(.INIT(8'hE2)) u_q (.O(q), .I0(d[k]), .I1(x[N]), .I2(q));       // go ? q : d
            (* dont_touch = "true" *) LUT6 #(.INIT(64'hFF00FF00AAAACFC0)) u_y                                  // ov ? base : plain ? d : go ? q : base
                (.O(y[k]), .I0(d[k]), .I1(q), .I2(x[N]), .I3(base[k]), .I4(plain), .I5(ov[k]));
        end
    endgenerate
    assign go = x[N];
endmodule
`default_nettype wire
