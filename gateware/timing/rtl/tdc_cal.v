// tdc_cal.v - what each count of the delay line is worth. The tap widths are unknown and differ by large factors. Edges that come at random against the clock fall on each count in
// proportion to its width: so a histogram of 2^log2n such edges (the code density) is a table of the widths, and its running sum the table of times, with the period of the clock as
// the only standard. The table that stamps are read from stays in use until the new one is whole.
// In: v and code. Out, four cycles later: vo, codeo, and frac: the time from the edge to the picture in parts of 2^-16 of a period of the 500 MHz clock (0.03 ps); the middle of the count.
`default_nettype none
module tdc_cal #(parameter N = 448) (
    input  wire clk, v, input wire [9:0] code, input wire [1:0] back,
    input  wire start, input wire [4:0] log2n,                                  // start: a new histogram of 2^log2n edges, 10 to 24
    output reg  busy = 1'b0, output reg [7:0] runs = 8'd0,                      // tables made
    output reg  vo = 1'b0, output reg [9:0] codeo = 10'd0, output reg [1:0] backo = 2'd0, output reg [16:0] frac = 17'd0,
    input  wire [10:0] look, output reg [31:0] seen = 32'd0                     // look: {0, count}: the histogram; {1, count}: the table in use
);
    integer i;
    // ---- the table, two banks
    reg [16:0] lut [0:2047]; reg bank = 1'b0; reg [16:0] lq = 17'd0, lq2 = 17'd0; reg lwe = 1'b0; reg [10:0] lwa = 11'd0; reg [16:0] lwd = 17'd0; reg [10:0] la = 11'd0;
    initial for (i = 0; i < 2048; i = i + 1) lut[i] = ((i % 1024) * 65536 / N > 65536) ? 17'd65536 : (i % 1024) * 65536 / N;         // before the first calibration: all counts alike
    reg v1 = 1'b0, v2 = 1'b0, v3 = 1'b0; reg [9:0] c1 = 10'd0, c2 = 10'd0, c3 = 10'd0; reg [1:0] k1 = 2'd0, k2 = 2'd0, k3 = 2'd0; reg p2 = 1'b0, p3 = 1'b0;
    always @(posedge clk) begin
        v1 <= v; c1 <= code; k1 <= back; la <= v ? {bank, code} : {bank, look[9:0]};             // a look takes a free cycle; the reader asks long before it reads
        lq <= lut[la]; v2 <= v1; c2 <= c1; k2 <= k1; p2 <= ~v1;
        lq2 <= lq; v3 <= v2; c3 <= c2; k3 <= k2; p3 <= p2;
        frac <= lq2; vo <= v3; codeo <= c3; backo <= k3;
        if (lwe) lut[lwa] <= lwd;
    end
    // ---- the histogram: read, wait, write. An edge that comes sooner than three cycles after another is left out
    reg [24:0] hist [0:1023]; reg [24:0] hq = 25'd0, hq2 = 25'd0; reg [9:0] ha = 10'd0; reg hwe = 1'b0; reg [9:0] hwa = 10'd0; reg [24:0] hwd = 25'd0;
    initial for (i = 0; i < 1024; i = i + 1) hist[i] = 25'd0;
    always @(posedge clk) begin hq <= hist[ha]; hq2 <= hq; if (hwe) hist[hwa] <= hwd; end
    localparam IDLE = 3'd0, CLEAR = 3'd1, FILL = 3'd2, SUM = 3'd3, LAST = 3'd4;
    reg [2:0] st = IDLE; reg [2:0] w = 3'd0; reg [9:0] a = 10'd0; reg [24:0] n = 25'd0, cum = 25'd0; reg [25:0] mid = 26'd0; reg [4:0] lg = 5'd20; reg [41:0] wide = 42'd0;
    always @(posedge clk) begin
        hwe <= 1'b0; lwe <= 1'b0; busy <= st != IDLE;
        case (st)
            IDLE: begin ha <= look[9:0]; a <= 10'd0; n <= 25'd0; cum <= 25'd0; w <= 3'd0; lg <= log2n; if (start) st <= CLEAR; end
            CLEAR: begin hwe <= 1'b1; hwa <= a; hwd <= 25'd0; a <= a + 10'd1; if (&a) st <= FILL; end
            FILL: begin
                if (w != 3'd0) w <= w - 3'd1;
                else if (v) begin ha <= code; w <= 3'd4; end
                if (w == 3'd1) begin hwe <= 1'b1; hwa <= ha; hwd <= hq2 + 25'd1; n <= n + 25'd1; end
                if (n[lg]) begin st <= SUM; w <= 3'd0; a <= 10'd0; end           // n = 2^lg
            end
            SUM: begin                                                             // six cycles a count
                w <= (w == 3'd5) ? 3'd0 : w + 3'd1;
                case (w)
                    3'd0: ha <= a;
                    3'd3: begin mid <= {cum, 1'b0} + {1'b0, hq2}; cum <= cum + hq2; end         // twice the sum up to the middle of this count
                    3'd4: wide <= {16'd0, mid} << (5'd24 - lg);                   // times 2^(16-1-lg), and 2^9 more
                    3'd5: begin lwe <= 1'b1; lwa <= {~bank, a}; lwd <= wide[25:9]; a <= a + 10'd1; if (&a) st <= LAST; end
                    default: ;
                endcase
            end
            LAST: begin if (!lwe) begin bank <= ~bank; runs <= runs + 8'd1; st <= IDLE; end end
            default: st <= IDLE;
        endcase
        if (st != IDLE && start) begin st <= CLEAR; a <= 10'd0; n <= 25'd0; cum <= 25'd0; w <= 3'd0; lg <= log2n; end      // begun again
        if (p3) seen <= {15'd0, lq2};
        if (!look[10]) seen <= {7'd0, hq2};
    end
endmodule
`default_nettype wire
