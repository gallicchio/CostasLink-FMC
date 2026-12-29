// answers.v - the table of answers, in memory that software fills while the FPGA runs (docs/research/FASTPATH_TIMING.md, "A table that software fills").
//
//   w      the eight comparators' lines, {QW4..QW1, IW4..IW1}, as the card gives them: 1 and 2 high below their edges, 3 and 4 above theirs. d follows them with no clock: reading this memory is the same tree of gates as a fixed table.
//   wclk   one entry is written on its rising edge while we = 1. The write has its own address, so nothing stands in the way of w. Only the entry that is
//          written can move, so a table may be filled while the link idles, but for the idle's own entry (IDLE): write that one with the transmitter off.
//   base   the idle's answer, kept apart in registers as well: settle.v sends it while nothing has arrived.
//
// After configuration every entry is AT_REST, so an empty table answers nothing. Of the 256 entries a good link uses 25, one for each point of the 5 x 5 grid:
// thresholds are crossed in order, so (I, from two steps under the idle to two over it) 0011, 0010, 0000, 0100, 1100 and the same for Q.
// Fill the other 231 with the idle's answer.
// The memory is eight LUTs a bit in an UltraScale+ (RAM256X1D). A 7-series chip has no such part: SEVEN = 1 takes two RAM128X1D and a gate a bit.
`default_nettype none
module answers #(parameter SEVEN = 0, W = 12, parameter [7:0] IDLE = 8'h00, parameter [W-1:0] AT_REST = 0) (
    input  wire         wclk, we,
    input  wire [7:0]   wa,
    input  wire [W-1:0] wd,
    input  wire [7:0]   w,
    output wire [W-1:0] d,
    output reg  [W-1:0] base
);
    initial base = AT_REST;
    always @(posedge wclk) if (we && wa == IDLE) base <= wd;
    genvar k;
    generate
        for (k = 0; k < W; k = k + 1) begin : b
            if (SEVEN) begin : s
                wire lo, hi;
                (* dont_touch = "true" *) RAM128X1D #(.INIT({128{AT_REST[k]}})) m0 (.DPO(lo), .SPO(), .A(wa[6:0]), .D(wd[k]), .DPRA(w[6:0]), .WCLK(wclk), .WE(we & ~wa[7]));
                (* dont_touch = "true" *) RAM128X1D #(.INIT({128{AT_REST[k]}})) m1 (.DPO(hi), .SPO(), .A(wa[6:0]), .D(wd[k]), .DPRA(w[6:0]), .WCLK(wclk), .WE(we & wa[7]));
                (* dont_touch = "true" *) LUT3 #(.INIT(8'hCA)) x (.O(d[k]), .I0(lo), .I1(hi), .I2(w[7]));
            end else begin : u
                (* dont_touch = "true" *) RAM256X1D #(.INIT({256{AT_REST[k]}})) m (.DPO(d[k]), .SPO(), .A(wa), .D(wd[k]), .DPRA(w), .WCLK(wclk), .WE(we));
            end
        end
    endgenerate
endmodule
`default_nettype wire
