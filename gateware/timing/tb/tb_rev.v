// tb_rev.v - card_rev.v with the three lines as each card holds them: rev B, rev C, no card, and a rev C whose VADJ comes late. Every key is tried on every card. Watches that nothing is driven until strap and
// key agree, that a wrong key never drives, and that the answer stays while the bus moves the strap line. Ends with "ok" or "FAULT".
`timescale 1ns/1ps
`default_nettype none
module tb_rev;
    reg clk = 0, rst = 1, again = 0; always #4 clk = ~clk; reg [7:0] key = 0; reg [1:0] card = 0; reg vadj = 1, scl = 1, on = 1; integer bad = 0, i, j;
    wire g3, seen, high, ok_b, ok_c;
    assign (weak0, weak1) g3 = 1'b0;                                               // the FPGA pad's pull-down
    assign (pull0, pull1) g3 = card == 1 ? 1'b0 : (card == 2 && vadj) ? 1'b1 : 1'bz;
    assign g3 = (ok_c && !scl) ? 1'b0 : 1'bz;                                      // the bus's clock, open drain, only when allowed
    card_rev #(.SETTLE(6)) u (.clk(clk), .rst(rst), .g3(g3), .again(again), .key(key), .seen(seen), .high(high), .ok_b(ok_b), .ok_c(ok_c));
    wire t = !(ok_b || ok_c); wire la20 = t ? 1'bz : ok_c ? on : 1'b0;             // LOOP_HOLD at rest, or TX_ON
    reg early = 0; always @(posedge clk) if (!seen && (ok_b || ok_c)) early <= 1;
    task want; input b, c; input [127:0] what; begin
        if (ok_b !== b || ok_c !== c || (!b && !c && la20 !== 1'bz)) begin bad = bad + 1; $display("%0s: card %0d key %c: ok_b %b ok_c %b line %b", what, card, key, ok_b, ok_c, la20); end
    end endtask
    initial begin
        for (i = 0; i < 3; i = i + 1) for (j = 0; j < 5; j = j + 1) begin
            card = i; key = j == 0 ? 8'h00 : j == 1 ? "B" : j == 2 ? "C" : j == 3 ? "A" : 8'hFF; rst = 1; repeat (4) @(posedge clk); rst = 0;
            repeat (30) @(posedge clk); want(0, 0, "too early");
            repeat (60) @(posedge clk); want(i != 2 && j == 1, i == 2 && j == 2, "settled");
            if (ok_c) for (integer k = 0; k < 40; k = k + 1) begin scl = ~scl; repeat (30) @(posedge clk); want(0, 1, "bus moves"); end
            scl = 1; key = 0; repeat (3) @(posedge clk); want(0, 0, "key gone");
        end
        card = 2; vadj = 0; key = "C"; rst = 1; repeat (4) @(posedge clk); rst = 0; repeat (100) @(posedge clk); want(0, 0, "no VADJ");   // read as B or none: the key does not agree
        vadj = 1; repeat (100) @(posedge clk); want(0, 0, "VADJ late"); @(posedge clk) again <= 1; @(posedge clk) again <= 0; repeat (100) @(posedge clk); want(0, 1, "looked again");
        if (early) bad = bad + 1;
        $display("%s: %0d wrong", bad ? "FAULT" : "ok", bad); $finish;
    end
endmodule
`default_nettype wire
