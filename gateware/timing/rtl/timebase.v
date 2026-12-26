// timebase.v - the station's time: seconds and ticks of 8 ns. Two copies. The outputs' (_a) runs LAG ticks ahead of the stamps' (_s), to make up for the way through the output's
// registers and serializer, so that an edge asked for at a time leaves close to it, as a stamp calls that time. What is left is a constant, to be measured.
`default_nettype none
module timebase #(parameter TICKS = 125_000_000, LAG = 8) (
    input  wire clk, set, slip, input wire [31:0] set_sec, input wire [26:0] set_tick,        // set: the outputs' copy takes this time
    input  wire signed [27:0] slip_by,                                                          // slip: this many ticks are added, once; less than a second either way
    output reg [31:0] sec_a = 32'd0, output reg [26:0] tick_a = 27'd0, output reg start_a = 1'b0,            // start_a: this is tick 0 of a second
    output wire [31:0] sec_s, output wire [26:0] tick_s
);
    localparam signed [28:0] T = TICKS;
    reg signed [28:0] n = 29'sd1, add = 29'sd1; reg [31:0] s = 32'd0;                           // the next tick, not yet folded into its second
    wire over = n >= T, under = n < 29'sd0;
    wire signed [28:0] f = over ? n - T : under ? n + T : n;
    wire [31:0] fs = over ? s + 32'd1 : under ? s - 32'd1 : s;
    always @(posedge clk) begin
        add <= slip ? 29'sd1 + {slip_by[27], slip_by} : 29'sd1;
        tick_a <= f[26:0]; sec_a <= fs; start_a <= f == 29'sd0;
        n <= f + add; s <= fs;
        if (set) begin n <= {2'b00, set_tick}; s <= set_sec; end
    end
    reg [58:0] sh [0:LAG-2]; reg [58:0] q = 59'd0; integer i;
    initial for (i = 0; i < LAG-1; i = i + 1) sh[i] = 59'd0;
    always @(posedge clk) begin sh[0] <= {sec_a, tick_a}; for (i = 1; i < LAG-1; i = i + 1) sh[i] <= sh[i-1]; q <= sh[LAG-2]; end
    assign {sec_s, tick_s} = q;
endmodule
`default_nettype wire
