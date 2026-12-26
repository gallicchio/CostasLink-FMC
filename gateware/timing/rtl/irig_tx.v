// irig_tx.v - IRIG-B as pulse widths (the DC form): a frame a second of 100 pulses, 10 ms apart. 2 ms: a zero or an empty place. 5 ms: a one. 8 ms: a mark, at place 0 and at every
// place that ends in 9. The rise at place 0 is the second. Lowest bit first: seconds at 1-4, 6-8; minutes 10-13, 15-17; hours 20-23, 25-26; day of the year 30-33, 35-38, 40-41; year 50-53,
// 55-58; eighteen control bits 60-68, 70-78; the second of the day in binary 80-88, 90-97. As RCC 200-04 has format B; the control bits are the user's.
// The calendar counts by itself from a time that the program loads for a second to come, half a second ahead or more. A leap second is not made: load again after one, and after a new year.
// If the station's seconds jump, the code stops and says so.
`default_nettype none
module irig_tx #(parameter MS = 125_000) (
    input  wire clk, start_a, on, load, input wire [31:0] sec_a, at,
    input  wire [6:0] ss, mm, input wire [5:0] hh, input wire [9:0] ddd, input wire [7:0] yy, input wire leap, input wire [16:0] sod, input wire [17:0] cf,
    output reg level = 1'b0, running = 1'b0, waiting = 1'b0, lost = 1'b0
);
    localparam TEN = 10 * MS;
    reg [6:0] s = 7'd0, m = 7'd0; reg [5:0] h = 6'd0; reg [9:0] d = 10'd1; reg [7:0] y = 8'd0; reg [16:0] b = 17'd0;           // the time of the next second to begin
    reg [31:0] due = 32'd0; reg ready = 1'b0;                                                      // ready: s..b are the next second's
    reg [20:0] sub = 21'd0; reg [6:0] idx = 7'd127; reg [3:0] ten = 4'd0; reg [99:0] sh = 100'd0; reg [20:0] wide = 21'd0; reg mid = 1'b0; reg [2:0] st = 3'd0;
    wire [99:0] frame = {2'b00, b[16:9], 1'b0, b[8:0], 1'b0, cf[17:9], 1'b0, cf[8:0], 1'b0, y[7:4], 1'b0, y[3:0], 8'd0, d[9:8], 1'b0, d[7:4], 1'b0, d[3:0], 3'b000, h[5:4], 1'b0, h[3:0],
        2'b00, m[6:4], 1'b0, m[3:0], 1'b0, s[6:4], 1'b0, s[3:0], 1'b0};
    // one more, in decimal digits: 99 -> 00 is never needed at once with a carry beyond
    function [7:0] up; input [7:0] v; up = (v[3:0] == 4'd9) ? {v[7:4] + 4'd1, 4'd0} : v + 8'd1; endfunction
    wire [9:0] d_up = (d[7:0] == 8'h99) ? {d[9:8] + 2'd1, 8'h00} : {d[9:8], up(d[7:0])};
    wire [7:0] s_up = up({1'b0, s}), m_up = up({1'b0, m}), h_up = up({2'b00, h});
    always @(posedge clk) begin
        mid <= idx == 7'd50 && sub == 21'd0;
        if (sub == TEN - 1) begin sub <= 21'd0; idx <= (idx == 7'd127) ? idx : idx + 7'd1; ten <= (ten == 4'd9) ? 4'd0 : ten + 4'd1; sh <= sh >> 1; end else sub <= sub + 21'd1;       // 1
        wide <= (idx == 7'd0 || ten == 4'd9) ? 8 * MS : sh[0] ? 5 * MS : 2 * MS;                       // a cycle late: the rise is `sub` going to 0, and no pulse is that short
        level <= running && on && idx < 7'd100 && (sub < wide || sub < MS);                            // 2
        // half way through a second, what the next one will be
        case (st)
            3'd0: if (mid && running) st <= 3'd1;
            3'd1: begin                                                                                  // the second just begun is s..b as they stand; go one on
                s <= (s == 7'h59) ? 7'h00 : s_up[6:0];
                b <= (h == 6'h23 && m == 7'h59 && s == 7'h59) ? 17'd0 : b + 17'd1;
                st <= (s == 7'h59) ? 3'd2 : 3'd5;
            end
            3'd2: begin m <= (m == 7'h59) ? 7'h00 : m_up[6:0]; st <= (m == 7'h59) ? 3'd3 : 3'd5; end
            3'd3: begin h <= (h == 6'h23) ? 6'h00 : h_up[5:0]; st <= (h == 6'h23) ? 3'd4 : 3'd5; end
            3'd4: begin if (d == (leap ? 10'h366 : 10'h365)) begin d <= 10'h001; y <= (y == 8'h99) ? 8'h00 : up(y); end else d <= d_up; st <= 3'd5; end
            3'd5: begin ready <= 1'b1; st <= 3'd0; end
            default: st <= 3'd0;
        endcase
        if (load) waiting <= 1'b1;
        if (waiting && sec_a + 32'd1 == at && !start_a && !load) begin                                   // its second is the next one
            s <= ss; m <= mm; h <= hh; d <= ddd; y <= yy; b <= sod; due <= at; ready <= 1'b1; st <= 3'd0;
        end
        if (start_a) begin
            idx <= 7'd0; ten <= 4'd0; sub <= 21'd0; sh <= frame; ready <= 1'b0;
            if (ready && sec_a == due) begin running <= 1'b1; due <= sec_a + 32'd1; if (sec_a == at) begin waiting <= 1'b0; if (waiting) lost <= 1'b0; end end
            else if (running) begin running <= 1'b0; lost <= 1'b1; end
        end
        if (!on) begin running <= 1'b0; ready <= 1'b0; waiting <= 1'b0; lost <= 1'b0; end
    end
endmodule
`default_nettype wire
