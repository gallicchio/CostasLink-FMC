// tb_chip.v - chip_core.v as if it were the board: it takes the helper's commands (timing_io.c) from the PC program on standard input and answers them. A gate is GATE ps, so what the
// program measures is known beforehand. The two moved clocks step by 1/56 of 666.7 ps as the MMCMs do.
`timescale 1ps/1fs
`default_nettype none
module LUT1 #(parameter [1:0] INIT = 0) (output wire O, input wire I0); assign #(tb.WALK) O = INIT[I0]; endmodule
module LUT2 #(parameter [3:0] INIT = 0) (output wire O, input wire I0, I1); assign #(tb.GATE) O = INIT[{I1, I0}]; endmodule
module LUT3 #(parameter [7:0] INIT = 0) (output wire O, input wire I0, I1, I2);
    // five gates in a row hear `away` (their I0) late by SKEW, the sixth does not: on a chip each has its own way to it
    integer late = 0, n = 0, j; reg i0 = 0; reg [8*100-1:0] me;
    initial if (INIT == 8'hA8) begin                                         // its number, from its own name: ...st[NUMBER].u
        $swrite(me, "%m");
        for (j = 99; j >= 0; j = j - 1) if (me[8*j +: 8] >= "0" && me[8*j +: 8] <= "9") n = 10 * n + me[8*j +: 8] - "0";
        late = n % 6 == 5 ? 0 : tb.SKEW;
    end
    always @(I0) i0 <= #(late) I0;
    wire [3:0] a = I2 ? INIT[7:4] : INIT[3:0]; wire [1:0] b = I1 ? a[3:2] : a[1:0]; assign #(tb.GATE) O = i0 ? b[1] : b[0];
endmodule
module LUT4 #(parameter [15:0] INIT = 0) (output wire O, input wire I0, I1, I2, I3);
    wire [7:0] a = I3 ? INIT[15:8] : INIT[7:0]; wire [3:0] b = I2 ? a[7:4] : a[3:0]; wire [1:0] c = I1 ? b[3:2] : b[1:0]; assign #(tb.GATE) O = I0 ? c[1] : c[0];
endmodule
module LUT6 #(parameter [63:0] INIT = 0) (output wire O, input wire I0, I1, I2, I3, I4, I5);
    wire [31:0] a = I5 ? INIT[63:32] : INIT[31:0]; wire [15:0] b = I4 ? a[31:16] : a[15:0]; wire [7:0] c = I3 ? b[15:8] : b[7:0];
    wire [3:0] d = I2 ? c[7:4] : c[3:0]; wire [1:0] e = I1 ? d[3:2] : d[1:0]; assign #(tb.GATE) O = I0 ? e[1] : e[0];
endmodule
module RAM256X1D #(parameter [255:0] INIT = 0) (output wire DPO, SPO, input wire [7:0] A, DPRA, input wire D, WCLK, WE);
    reg [255:0] m = INIT; always @(posedge WCLK) if (WE) m[A] <= D; assign #(tb.GATE) DPO = m[DPRA]; assign #(tb.GATE) SPO = m[A];
endmodule
module BUFG (input wire I, output wire O); assign O = I; endmodule
module tb;
    parameter SKEW = 400, MEM = 0; parameter real GATE = 130, WALK = 300; localparam real STEP = 2000.0 / 168;
    reg bclk = 0, clk = 0, clkb = 0, clks = 0, rstn = 0; reg [2:0] locked = 0;
    always #5000 bclk = ~bclk;
    always #2000 clk = ~clk;
    real late_s = 0, late_b = 0; integer ns = 0, nb = 0; reg [1:0] ps_done = 0; wire [1:0] ps_en; wire ps_up;
    always @(clk) clkb <= #(4000 + late_b) clk;                              // half a period more, so that a step back is possible
    always @(clk) clks <= #(4000 + late_s) clk;
    always @(posedge bclk) if (|ps_en) begin : mv reg w; reg u; w = ps_en[1]; u = ps_up; repeat (12) @(posedge bclk);
        if (w) late_b = late_b + (u ? STEP : -STEP); else late_s = late_s + (u ? STEP : -STEP); #1 ps_done[w] = 1; @(posedge bclk) #1 ps_done = 0; end
    wire [1:0] pad_o, pad_i; assign #(1500) pad_i = pad_o;
    reg [15:0] aa = 0; reg [31:0] wd = 0; reg awv = 0, wv = 0, arv = 0; wire awr, wr, bv, arr, rv; wire [31:0] rdata;
    chip_core #(.RB(10), .MEM(MEM)) dut (.bclk(bclk), .rstn(rstn), .awaddr(aa), .araddr(aa), .awvalid(awv), .wvalid(wv), .bready(1'b1), .arvalid(arv), .rready(1'b1), .wdata(wd), .awready(awr), .wready(wr),
        .bvalid(bv), .arready(arr), .rvalid(rv), .bresp(), .rresp(), .rdata(rdata), .clk(clk), .clkb(clkb), .clks(clks), .locked(locked), .ps_en(ps_en), .ps_up(ps_up), .ps_done(ps_done), .pad_o(pad_o), .pad_i(pad_i));
    task put(input [15:0] a, input [31:0] v); begin @(posedge bclk) #1 aa = a; wd = v; awv = 1; wv = 1; @(posedge bclk); while (!awr) @(posedge bclk); #1 awv = 0; wv = 0; while (!bv) @(posedge bclk); @(posedge bclk); end endtask
    task get(input [15:0] a, output [31:0] v); begin @(posedge bclk) #1 aa = a; arv = 1; @(posedge bclk); while (!arr) @(posedge bclk); #1 arv = 0; while (!rv) @(posedge bclk); v = rdata; @(posedge bclk); end endtask
    integer k, n, got; reg [31:0] a, v, q; reg [8*64-1:0] line; reg [7:0] op; time t0;
    initial begin
        #100000 locked = 7; #200000 rstn = 1; #200000;
        $display("timing_io 1"); $fflush;
        got = $fgets(line, 32'h8000_0000);
        while (got != 0) begin
            a = 0; v = 0; n = $sscanf(line, "%c %h %h", op, a, v);
            if (op == "w") begin put(a[15:0], v); $display("ok"); end
            else if (op == "r") begin v = 1; n = $sscanf(line, "%c %h %d", op, a, v); for (k = 0; k < v; k = k + 1) begin get(a[15:0] + 4 * k, q); $write("%0h ", q); end $display(""); end
            else if (op == "s") begin #1000000 $display("ok"); end           // a wait is a microsecond here
            else $display("bad");
            $fflush; got = $fgets(line, 32'h8000_0000);
        end
        $finish;
    end
endmodule
`default_nettype wire
