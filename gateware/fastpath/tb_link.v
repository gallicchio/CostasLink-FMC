// tb_link.v - the whole way of an answer, answers.v, settle.v and quiet.v as fastpath_link.v joins them, against noisy messages (link_check.py writes them, with the tables).
// Lines of the input: "t e ww" the comparators' pattern from t ps on; "t w aa ddd" one entry of the table, written at t. Of the output: "t y ddd" what goes to the pins.
`timescale 1ps/1ps
`default_nettype none
module tb;
    parameter SKEW = 0, GATE = 150, TABLE = 450, N = 24;
    reg  [7:0]  w = 8'h00, wa = 0;
    reg  [11:0] wd = 0;
    reg         wclk = 0, clk = 0, on = 1;
    reg  [N-1:0] start;
    wire [11:0] d, base, y;
    wire        go, mute;
    answers #(.W(12), .AT_REST(12'h0A5)) u_table (.wclk(wclk), .we(1'b1), .wa(wa), .wd(wd), .w(w), .d(d), .base(base));
    settle #(.N(N), .W(12)) u_settle (.i_lo(w[1]), .i_hi(w[2]), .q_lo(w[5]), .q_hi(w[6]), .start(start), .plain(1'b0), .ring(1'b0),
                                      .d(d), .base(base), .ov({12{mute}}), .y(y), .go(go));
    always #2000 clk = ~clk;
    quiet u_quiet (.clk(clk), .go(go), .on(on), .mute(mute));
    integer f, o, n, stage;
    reg [63:0] t;
    reg [7:0]  k;
    reg [15:0] v, u;
    reg [1023:0] fin, fout;
    initial begin
        if (!$value$plusargs("in=%s", fin) || !$value$plusargs("out=%s", fout) || !$value$plusargs("stages=%d", stage)) $finish;
        start = 1 << (N - stage);
        o = $fopen(fout, "w");
        f = $fopen(fin, "r");
        n = $fscanf(f, "%d %c %h %h\n", t, k, v, u);
        while (n == 4) begin
            #(t - $time);
            if (k == "e") w = v;
            else begin wa = v; wd = u; #100 wclk = 1; #100 wclk = 0; end
            n = $fscanf(f, "%d %c %h %h\n", t, k, v, u);
        end
        #100000 $fclose(o); $finish;
    end
    always @(y) $fwrite(o, "%0d y %03x\n", $time, y);
endmodule
