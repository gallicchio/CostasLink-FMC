// tb_settle.v - settle.v against comparator edges that settle_check.py writes (times in ps, from the concept model's trajectories with noise). The gates: tb_luts.v.
`timescale 1ps/1ps
`default_nettype none
module tb;
    parameter SKEW = 0;                              // ps: `away` reaches the chain's gates up to this much apart
    parameter GATE = 150, TABLE = 450;               // ps a gate with its wire; ps for the 256-entry table
    parameter N = 24;
    reg  [7:0] w = 8'h00;                            // {QW4..QW1, IW4..IW1}: the idle
    reg  [N-1:0] start;
    reg  plain, ring;
    wire [7:0] d, y;
    wire go, mute;
    reg  clk = 0, on = 0;                            // quiet.v on a clock of 250 MHz that knows nothing of the messages
    assign #(TABLE) d = w;                           // the identity is the table: a wrong pattern shows as itself
    settle #(.N(N), .W(8)) dut (.i_lo(w[1]), .i_hi(w[2]), .q_lo(w[5]), .q_hi(w[6]), .start(start), .plain(plain), .ring(ring),
                                .d(d), .base(8'h00), .ov({8{mute}}), .y(y), .go(go));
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
