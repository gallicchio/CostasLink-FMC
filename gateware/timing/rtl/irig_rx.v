// irig_rx.v - reads IRIG-B (the DC form, see irig_tx.v) from an input: the hundred places of the last whole frame, and the tick at which its first pulse rose. The stamp of that same edge from
// the delay line, which the program finds by this tick, is the second's exact time. The input counts as changed when it has stood still for SETTLE ticks: an edge that bounces is one edge, and
// its time is its first rise. A frame counts when it is whole: two marks in a row, then every pulse 10 ms after the last, a mark at each place that ends in 9 and nowhere else.
`default_nettype none
module irig_rx #(parameter MS = 125_000, SETTLE = 63) (
    input  wire clk, in, inv, input wire [31:0] sec, input wire [26:0] tick,
    output reg [99:0] frame = 100'd0, output reg [31:0] at_sec = 32'd0, output reg [26:0] at_tick = 27'd0, output reg [15:0] frames = 16'd0, errors = 16'd0, output reg good = 1'b0       // good: the last hundred places were a whole frame, and nothing has gone wrong since
);
    (* ASYNC_REG = "TRUE" *) reg [1:0] sy = 2'b00; reg x = 1'b0, lv = 1'b0; reg [6:0] still = 7'd0; reg had = 1'b0; reg [58:0] cand = 59'd0, rose = 59'd0, first = 59'd0;
    reg [20:0] w = 21'd0, gap = 21'd0; reg up = 1'b0, dn = 1'b0;
    wire turn = x != lv && still == SETTLE;
    always @(posedge clk) begin
        sy <= {sy[0], in}; x <= sy[1] ^ inv; up <= 1'b0; dn <= 1'b0;
        still <= (x == lv || turn) ? 7'd0 : still + 7'd1;
        if (!lv && x && !had) begin had <= 1'b1; cand <= {sec, tick}; w <= 21'd0; end                    // the first rise
        else if (had && !lv && !x && still == 7'd0) begin if (w == 4 * SETTLE) had <= 1'b0; else w <= w + 21'd1; end          // it was a spike: low for long after it
        else if (lv && w != 16 * MS) w <= w + 21'd1;
        if (gap != 16 * MS) gap <= gap + 21'd1;
        if (turn) begin lv <= x; if (x) begin up <= 1'b1; rose <= cand; w <= SETTLE; end else begin dn <= 1'b1; had <= 1'b0; end end
        if (up) gap <= 21'd0;
    end
    reg locked = 1'b0, prev = 1'b0, judge = 1'b0, long_ = 1'b0, one = 1'b0, bad = 1'b0; reg [6:0] idx = 7'd0; reg [3:0] ten = 4'd0; reg [99:0] got = 100'd0;
    always @(posedge clk) begin
        judge <= dn; long_ <= w >= 13 * MS / 2; one <= w >= 7 * MS / 2; bad <= w < MS || w >= 19 * MS / 2;
        if (locked && ((up && (gap < 9 * MS || gap > 11 * MS)) || gap == 12 * MS)) begin locked <= 1'b0; good <= 1'b0; prev <= 1'b0; errors <= errors + 16'd1; end
        else if (judge) begin
            prev <= long_ && !bad;
            if (!locked) begin
                if (long_ && prev && !bad) begin locked <= 1'b1; idx <= 7'd1; ten <= 4'd1; first <= rose; end              // the second mark in a row is place 0
            end else if (bad || long_ != (idx == 7'd100 || ten == 4'd9)) begin locked <= 1'b0; good <= 1'b0; prev <= 1'b0; errors <= errors + 16'd1; end
            else begin
                got <= {one & ~long_, got[99:1]};
                if (idx == 7'd100) begin idx <= 7'd1; ten <= 4'd1; first <= rose; end                    // place 0 of the next frame
                else begin idx <= idx + 7'd1; ten <= (ten == 4'd9) ? 4'd0 : ten + 4'd1; end
                if (idx == 7'd99) begin frame <= {1'b0, got[99:2], 1'b0}; {at_sec, at_tick} <= first; frames <= frames + 16'd1; good <= 1'b1; end
            end
        end
    end
endmodule
`default_nettype wire
