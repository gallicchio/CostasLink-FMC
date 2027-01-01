// clock_alive.v - does the station's clock run? It comes in from outside and may stop at any moment, with an output high. `dead` rises on a clock that never stops (bclk), or at once with the MMCM's lock,
// some 0.4 us after the last edge, and falls when the clock has run for 10 us. The pads hang on it directly (ser_usp.v): they are let go, and the card's pull-downs take its outputs low.
`default_nettype none
module clock_alive (input wire bclk, clk, locked, output reg dead = 1'b1);
    reg [3:0] n = 4'd0; always @(posedge clk) n <= n + 4'd1;                     // its top bit turns every 64 ns
    wire s, lk; reg d = 1'b0; reg [5:0] quiet = 6'd0; reg [9:0] good = 10'd0;
    cdc_sync u_s (.clk(bclk), .d(n[3]), .q(s)); cdc_sync u_l (.clk(bclk), .d(locked), .q(lk));
    always @(posedge bclk) begin d <= s; quiet <= (s != d) ? 6'd0 : quiet + {5'd0, !quiet[5]}; end
    wire bad = quiet[5] || !lk;                                                  // 320 ns without a turn
    always @(posedge bclk or negedge locked)
        if (!locked) begin dead <= 1'b1; good <= 10'd0; end
        else if (bad) begin dead <= 1'b1; good <= 10'd0; end
        else if (&good) dead <= 1'b0;
        else good <= good + 10'd1;
endmodule
`default_nettype wire
