// tb_relock.v - relock.v with an MMCM as its sheet has it: LOCKED falls when the input stops, and comes back only after a reset with the input running. Ends with "ok" or "FAULT".
`timescale 1ns/1ps
`default_nettype none
module tb_relock;
    reg bclk = 0, run = 1, rclk = 0; always #5 bclk = ~bclk; always #20 rclk = run ? ~rclk : rclk;
    integer bad = 0, resets = 0, k; wire rst; reg locked = 0, spoilt = 0; time edge_ = 0, since = 0;
    relock #(.N(12)) u (.bclk(bclk), .locked(locked), .rst(rst));
    always @(rclk) edge_ = $time;
    always #10 begin                                                               // the MMCM: 4 us to lock
        if ($time - edge_ > 200) begin if (locked) spoilt = 1; locked = 0; since = $time; end
        else if (rst) begin locked = 0; spoilt = 0; since = $time; end
        else if (!spoilt && $time - since > 4000) locked = 1;
    end
    always @(posedge rst) resets = resets + 1;
    initial begin
        #10000 if (!locked || resets != 0) begin bad = bad + 1; $display("power-on: locked %b after %0d resets", locked, resets); end
        for (k = 0; k < 5; k = k + 1) begin
            run = 0; #(3000 + 37000 * k) if (locked) begin bad = bad + 1; $display("locked without a clock"); end
            run = 1; resets = 0; #60000 if (!locked || resets > 1) begin bad = bad + 1; $display("outage %0d: locked %b after %0d resets", k, locked, resets); end
        end
        #200000 if (!locked || resets > 1) begin bad = bad + 1; $display("it does not leave a locked one alone"); end
        $display("%s: %0d wrong", bad ? "FAULT" : "ok", bad); $finish;
    end
endmodule
