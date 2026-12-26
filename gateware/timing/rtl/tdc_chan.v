// tdc_chan.v - one input of the time stamper: finds the rising edge in the pictures of the delay line, counts the ones (so carries out of order do no harm), and gives the count with the
// number of the 500 MHz edge that took the picture. clk5 is 500 MHz and clk 125 MHz, from one source, their rising edges together.
// The input must be high for 2.5 ns and low for 2.5 ns or more. Of two edges less than 8 ns apart the second is lost.
`default_nettype none
module tdc_chan #(parameter NC = 112, PER = 4, SEED = 1) (
    input  wire clk5, clk, in, en,
    output reg  v = 1'b0, output reg [9:0] code = 10'd0,                       // ones in the picture
    output reg  [1:0] back = 2'd0                                              // the picture was taken `back` periods of clk5 before the clk edge that is three before the one that sets v
);
    localparam N = NC * PER, B = 32, G = (N + B - 1) / B;
    wire [N-1:0] q1;
    tdc_line #(.NC(NC), .PER(PER), .SEED(SEED)) u_line (.clk5(clk5), .in(in), .q(q1));
    // the phase of clk5 in clk: after the edge number j of a tick, ph = j
    reg tg = 1'b0; always @(posedge clk) tg <= ~tg;
    reg tg1 = 1'b0, tg2 = 1'b0; reg [1:0] ph = 2'd0;
    always @(posedge clk5) begin tg1 <= tg; tg2 <= tg1; ph <= (tg1 != tg2) ? 2'd2 : ph + 2'd1; end
    // An edge has come in when one of the first four carries is up and none was a period ago. If the registers catch the edge just at the first carries and miss it, the next picture has
    // it, with a count one whole period larger: the sum is the same.
    reg [N-1:0] q2 = {N{1'b0}}, q3 = {N{1'b0}}, hold = {N{1'b0}};
    reg h = 1'b0, h1 = 1'b0, got = 1'b0, en5 = 1'b0; reg [1:0] hk = 2'd0, rest = 2'd0;
    wire find = h && !h1 && rest == 2'd0 && en5;
    (* max_fanout = 48 *) reg ce = 1'b0;
    always @(posedge clk5) begin
        en5 <= en; q2 <= q1; q3 <= q2; h <= |q1[3:0]; h1 <= h;
        ce <= find; rest <= find ? 2'd3 : rest - {1'b0, rest != 2'd0};         // the held picture stands for four periods: clk is sure to see it
        if (ce) hold <= q3;
        if (ce) begin hk <= ph; got <= ~got; end
    end
    // picture at edge e: h and q2 at e+1, ce and q3 at e+2, hold at e+3, where ph still reads e+2
    wire [1:0] e = hk - 2'd2;
    reg got1 = 1'b0, got2 = 1'b0, v1 = 1'b0; reg [1:0] b0 = 2'd0, b1 = 2'd0; reg [N-1:0] c = {N{1'b0}};
    function [5:0] ones; input [B-1:0] x; integer i; begin ones = 6'd0; for (i = 0; i < B; i = i + 1) ones = ones + {5'd0, x[i]}; end endfunction
    reg [5:0] part [0:G-1]; reg [9:0] all; integer i; wire [G*B-1:0] cx = c;
    initial for (i = 0; i < G; i = i + 1) part[i] = 6'd0;
    always @* begin all = 10'd0; for (i = 0; i < G; i = i + 1) all = all + {4'd0, part[i]}; end
    always @(posedge clk) begin
        got1 <= got; c <= hold; b0 <= 2'd0 - e;                                // e = 0: the edge of clk itself; e = 1, 2, 3: 3, 2, 1 before the next one
        got2 <= got1; v1 <= got1 != got2; b1 <= b0; for (i = 0; i < G; i = i + 1) part[i] <= ones(cx[i*B +: B]);
        v <= v1; code <= all; back <= b1;
    end
endmodule
`default_nettype wire
