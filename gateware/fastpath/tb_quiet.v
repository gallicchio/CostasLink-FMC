// tb_quiet.v - when quiet.v's silence begins and how long it lasts, over all phases of its clock, with a ghost in the middle (run by settle_check.py)
`timescale 1ps/1ps
module tb_quiet;
    reg  clk = 0, go = 0;
    wire mute;
    always #2000 clk = ~clk;
    quiet u (.clk(clk), .go(go), .on(1'b1), .mute(mute));
    integer i;
    real t0, up, dn, lo = 1e9, hi = 0, llo = 1e9, lhi = 0;
    initial begin
        #10000;
        for (i = 0; i < 400; i = i + 1) begin
            #(200000 + 37 * i % 4000) go = 1; t0 = $realtime;
            fork
                begin #18400 go = 0; #3000 go = 1; #15000 go = 0; end       // the message; a ghost of it
                begin @(posedge mute) up = $realtime - t0; @(negedge mute) dn = $realtime - t0; end
            join
            if (up < lo) lo = up;
            if (up > hi) hi = up;
            if (dn - up < llo) llo = dn - up;
            if (dn - up > lhi) lhi = dn - up;
        end
        $display("%.3f %.3f %.3f %.3f", lo / 1000, hi / 1000, llo / 1000, lhi / 1000);
        $finish;
    end
endmodule
