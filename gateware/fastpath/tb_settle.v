// tb_settle.v - settle.v against comparator edges that settle_check.py writes (times in ps, from the concept model's trajectories with noise).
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
module tb;
    parameter SKEW = 0;                              // ps: `away` reaches the chain's gates up to this much apart
    parameter GATE = 150, TABLE = 450;               // ps a gate with its wire; ps for the 256-entry table
    parameter N = 24;
    reg  [7:0] w = 8'h33;                            // {QW4..QW1, IW4..IW1}: the idle
    reg  [N-1:0] start;
    reg  plain, ring;
    wire [7:0] d, y;
    wire go, mute;
    reg  clk = 0, on = 0;                            // quiet.v on a clock of 250 MHz that knows nothing of the messages
    assign #(TABLE) d = w;                           // the identity is the table: a wrong pattern shows as itself
    settle #(.N(N), .W(8)) dut (.i_lo(w[1]), .i_hi(w[2]), .q_lo(w[5]), .q_hi(w[6]), .start(start), .plain(plain), .ring(ring),
                                .d(d), .base(8'h33), .ov({8{mute}}), .y(y), .go(go));
    always #2000 clk = ~clk;
    quiet u_quiet (.clk(clk), .go(go), .on(on), .mute(mute));
    integer f, o, n, stage;
    reg [63:0] t;
    reg [7:0] v;
    reg [1023:0] fin, fout;
    initial begin
        if (!$value$plusargs("in=%s", fin) || !$value$plusargs("out=%s", fout) || !$value$plusargs("stages=%d", stage)) $finish;
        plain = (stage == 0); ring = 0;
        start = (stage == 0) ? 0 : (1 << (N - stage));
        o = $fopen(fout, "w");
        f = $fopen(fin, "r");
        if ($test$plusargs("ring")) #20000 ring = 1;
        on = $test$plusargs("quiet");
        n = $fscanf(f, "%d %h\n", t, v);
        while (n == 2) begin
            #(t - $time) w = v;
            n = $fscanf(f, "%d %h\n", t, v);
        end
        #100000 $fclose(o); $finish;
    end
    always @(y) $fwrite(o, "%0d y %02x\n", $time, y);
    always @(posedge go) if (ring) $fwrite(o, "%0d ring\n", $time);
endmodule
