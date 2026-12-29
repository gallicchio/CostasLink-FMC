// tb_settle_routed.v - fastpath_settle.v as Vivado placed and routed it, with its delays (SDF), against the comparator edges of settle_check.py.
// Writes every change of the twelve answers. settle_routed.py runs it and judges.
`timescale 1ps/1ps
module tb;
    reg  [7:0] w = 8'h33;
    wire [7:0] tp, tn;
    wire [3:0] trig;
    fastpath_settle dut (
        .iw1_p(w[0]), .iw1_n(~w[0]), .iw2_p(w[1]), .iw2_n(~w[1]), .iw3_p(w[2]), .iw3_n(~w[2]), .iw4_p(w[3]), .iw4_n(~w[3]),
        .qw1_p(w[4]), .qw1_n(~w[4]), .qw2_p(w[5]), .qw2_n(~w[5]), .qw3_p(w[6]), .qw3_n(~w[6]), .qw4_p(w[7]), .qw4_n(~w[7]),
        .sgn_i_p(1'b1), .sgn_i_n(1'b0), .det_a_p(1'b0), .det_a_n(1'b1), .det_b_p(1'b0), .det_b_n(1'b1),
        .txi0_p(tp[0]), .txi0_n(tn[0]), .txi1_p(tp[1]), .txi1_n(tn[1]), .txi2_p(tp[2]), .txi2_n(tn[2]), .txi3_p(tp[3]), .txi3_n(tn[3]),
        .txq0_p(tp[4]), .txq0_n(tn[4]), .txq1_p(tp[5]), .txq1_n(tn[5]), .txq2_p(tp[6]), .txq2_n(tn[6]), .txq3_p(tp[7]), .txq3_n(tn[7]),
        .trig0(trig[0]), .trig1(trig[1]), .trig2(trig[2]), .trig3(trig[3]));
    wire [11:0] y = {tp, trig};
    integer f, o, n, stage;
    reg [63:0] t;
    reg [7:0] v;
    reg [23:0] s;
    string fin, fout;
    initial begin
        if (!$value$plusargs("in=%s", fin) || !$value$plusargs("out=%s", fout) || !$value$plusargs("stages=%d", stage)) $finish;
        s = (stage == 0) ? 0 : (24'd1 << (24 - stage));
        force dut.start = s;
        force dut.plain = (stage == 0);
        force dut.ring = 1'b0;
        o = $fopen(fout, "w");
        f = $fopen(fin, "r");
        #200000;                                     // the global reset of Vivado's models ends at 100 ns
        n = $fscanf(f, "%d %h\n", t, v);
        while (n == 2) begin
            #(200000 + t - $time) w = v;
            n = $fscanf(f, "%d %h\n", t, v);
        end
        #100000 $fclose(o);
        $finish;
    end
    always @(y) if ($time > 150000) $fwrite(o, "%0d y %03x\n", $time - 200000, y);
endmodule
