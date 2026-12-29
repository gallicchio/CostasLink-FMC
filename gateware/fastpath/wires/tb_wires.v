// tb_wires.v - wires_core.v as if it were the board: it takes the helper's commands (timing_io.c) from the PC program and answers them. Behind each pin hangs a wire of known length, open at its
// far end: 112 ohm up and 121 down in the driver, 2.7 pF, 50 ohm, 1 pF at the end; pin k's is 0.70 + 0.05 (k mod 20) ns long, one way. Pins 34 and 35 have no echo.
`timescale 1ps/1fs
`default_nettype none
module LUT2 #(parameter [3:0] INIT = 0) (output wire O, input wire I0, I1); assign #(130) O = INIT[{I1, I0}]; endmodule
module tb;
    localparam real STEP = 2000.0 / 168; localparam NP = 36;
    reg bclk = 0, clk = 0, clkb = 0, clks = 0, rstn = 0; reg [2:0] locked = 0;
    always #5000 bclk = ~bclk;
    always #2000 clk = ~clk;
    real late_s = 0, late_b = 0; reg [1:0] ps_done = 0; wire [1:0] ps_en; wire ps_up;
    always @(clk) clkb <= #(4000 + late_b) clk;                              // a period more, so that a step back is possible
    always @(clk) clks <= #(4000 + late_s) clk;
    always @(posedge bclk) if (|ps_en) begin : mv reg w; reg u; w = ps_en[1]; u = ps_up; repeat (12) @(posedge bclk);
        if (w) late_b = late_b + (u ? STEP : -STEP); else late_s = late_s + (u ? STEP : -STEP); #1 ps_done[w] = 1; @(posedge bclk) #1 ps_done = 0; end
    // ---- the wires. Only the pin that drives is worked out
    wire [NP-1:0] pad_o, pad_t; reg [NP-1:0] seen = 0; wire [NP-1:0] pad_i; wire [NP-1:0] od; assign #(800) od = pad_o; assign #(600) pad_i = seen;
    integer a = -1, was = -1, n = 0, q, nT; real back [0:1023]; real v = 0, ve = 0, w, inc, e = 0, r; localparam real DT = 20.0, CP = 2.7e3, CE = 1.0e3, Z = 50.0;    // fF, ps, ohm: 1 ps = 1 ohm x 1000 fF
    integer rest = 0; reg o = 0, o1 = 0;                                     // nothing is worked out 40 ns after the last edge
    always @(pad_t) begin a = -1; for (q = 0; q < NP; q = q + 1) if (!pad_t[q]) a = q; end
    always #20 begin
        o = a >= 0 ? od[a] : 1'b0; rest = (o != o1 || a != was) ? 0 : rest + 1; o1 = o;
        if (a != was) begin was = a; v = 0; ve = 0; for (q = 0; q < 1024; q = q + 1) back[q] = 0; seen = 0; nT = (700 + 50 * (a % 20)) / 20; end
        if (a >= 34) seen[a] = od[a];
        else if (a >= 0 && rest < 2000) begin
            e = o ? (e + 0.0706 > 1.0 ? 1.0 : e + 0.0706) : (e - 0.0706 < 0.0 ? 0.0 : e - 0.0706); r = o ? 112.0 : 121.0;
            inc = back[n & 1023];
            v = (v + 1000.0 * DT / CP * (e / r + 2 * inc / Z)) / (1 + 1000.0 * DT / CP * (1 / r + 1 / Z));
            w = v - inc; ve = (ve + 1000.0 * DT / CE * 2 * w / Z) / (1 + 1000.0 * DT / CE / Z);
            back[(n + 2 * nT) & 1023] = ve - w; n = n + 1; seen[a] = v > 0.5;
        end
    end
    reg [15:0] aa = 0; reg [31:0] wd = 0; reg awv = 0, wv = 0, arv = 0; wire awr, wr, bv, arr, rv; wire [31:0] rdata;
    wires_core dut (.bclk(bclk), .rstn(rstn), .awaddr(aa), .araddr(aa), .awvalid(awv), .wvalid(wv), .bready(1'b1), .arvalid(arv), .rready(1'b1), .wdata(wd), .awready(awr), .wready(wr),
        .bvalid(bv), .arready(arr), .rvalid(rv), .bresp(), .rresp(), .rdata(rdata), .clk(clk), .clkb(clkb), .clks(clks), .locked(locked), .ps_en(ps_en), .ps_up(ps_up), .ps_done(ps_done),
        .pad_o(pad_o), .pad_t(pad_t), .pad_i(pad_i));
    task put(input [15:0] a, input [31:0] v); begin @(posedge bclk) #1 aa = a; wd = v; awv = 1; wv = 1; @(posedge bclk); while (!awr) @(posedge bclk); #1 awv = 0; wv = 0; while (!bv) @(posedge bclk); @(posedge bclk); end endtask
    task get(input [15:0] a, output [31:0] v); begin @(posedge bclk) #1 aa = a; arv = 1; @(posedge bclk); while (!arr) @(posedge bclk); #1 arv = 0; while (!rv) @(posedge bclk); v = rdata; @(posedge bclk); end endtask
    integer k, m, got; reg [31:0] ad, va, qq; reg [8*64-1:0] line; reg [7:0] op;
    initial begin
        #100000 locked = 7; #200000 rstn = 1; #200000;
        $display("timing_io 1"); $fflush;
        got = $fgets(line, 32'h8000_0000);
        while (got != 0) begin
            ad = 0; va = 0; m = $sscanf(line, "%c %h %h", op, ad, va);
            if (op == "w") begin put(ad[15:0], va); $display("ok"); end
            else if (op == "r") begin va = 1; m = $sscanf(line, "%c %h %d", op, ad, va); for (k = 0; k < va; k = k + 1) begin get(ad[15:0] + 4 * k, qq); $write("%0h ", qq); end $display(""); end
            else if (op == "s") begin #1000000 $display("ok"); end           // a wait is a microsecond here
            else $display("bad");
            $fflush; got = $fgets(line, 32'h8000_0000);
        end
        $finish;
    end
endmodule
`default_nettype wire
