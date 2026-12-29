// tb_luts.v - the chip's cells for the benches here: gates of tb.GATE ps each, memory of tb.TABLE ps (module tb is the bench that uses them).
`timescale 1ps/1ps
`default_nettype none
// the LUTs as trees of multiplexers, so that an input that is not known yet does not matter where the table does not ask for it
module LUT3 #(parameter [7:0] INIT = 0) (output wire O, input wire I0, I1, I2);
    wire [3:0] a = I2 ? INIT[7:4] : INIT[3:0];
    wire [1:0] b = I1 ? a[3:2] : a[1:0];
    // five gates in a row hear `away` (their I0) late by SKEW, the sixth does not: on a chip each has its own way to it
    integer late = 0, n = 0, j; reg i0 = 0; reg [8*100-1:0] me;
    initial if (INIT == 8'hA8) begin                                         // its number, from its own name: ...st[NUMBER].u
        $swrite(me, "%m");
        for (j = 99; j >= 0; j = j - 1) if (me[8*j +: 8] >= "0" && me[8*j +: 8] <= "9") n = 10 * n + me[8*j +: 8] - "0";
        late = n % 6 == 5 ? 0 : tb.SKEW;
    end
    always @(I0) i0 <= #(late) I0;
    assign #(tb.GATE) O = i0 ? b[1] : b[0];
endmodule
module LUT4 #(parameter [15:0] INIT = 0) (output wire O, input wire I0, I1, I2, I3);
    wire [7:0] a = I3 ? INIT[15:8] : INIT[7:0]; wire [3:0] b = I2 ? a[7:4] : a[3:0]; wire [1:0] c = I1 ? b[3:2] : b[1:0]; assign #(tb.GATE) O = I0 ? c[1] : c[0];
endmodule
module LUT6 #(parameter [63:0] INIT = 0) (output wire O, input wire I0, I1, I2, I3, I4, I5);
    wire [31:0] a = I5 ? INIT[63:32] : INIT[31:0];
    wire [15:0] b = I4 ? a[31:16] : a[15:0];
    wire [7:0] c = I3 ? b[15:8] : b[7:0];
    wire [3:0] d = I2 ? c[7:4] : c[3:0];
    wire [1:0] e = I1 ? d[3:2] : d[1:0];
    assign #(tb.GATE) O = I0 ? e[1] : e[0];
endmodule
// the memory of answers.v: written on a clock at its own address, read with no clock
module RAM256X1D #(parameter [255:0] INIT = 0) (output wire DPO, SPO, input wire [7:0] A, DPRA, input wire D, WCLK, WE);
    reg [255:0] m = INIT;
    always @(posedge WCLK) if (WE) m[A] <= D;
    assign #(tb.TABLE) DPO = m[DPRA];
    assign #(tb.TABLE) SPO = m[A];
endmodule
