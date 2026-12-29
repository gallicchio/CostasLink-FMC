// tb_answers.v - answers.v in both its forms beside each other, against a copy of the table: SEVEN = 0 (RAM256X1D, UltraScale+) and SEVEN = 1 (two RAM128X1D and a gate, 7-series).
// The memories and the gate are Xilinx's own models (Vivado's data/verilog/src/unisims). answers_check.py runs it, and runs it again with faults planted.
`timescale 1ps/1ps
`default_nettype none
module tb;
    reg         clk = 0, we = 0;
    reg  [7:0]  wa = 0, w = 0;
    reg  [11:0] wd = 0, table_ [0:255], idle;
    wire [11:0] du, ds, bu, bs;
    answers #(.SEVEN(0), .AT_REST(12'h0A5)) ultra (.wclk(clk), .we(we), .wa(wa), .wd(wd), .w(w), .d(du), .base(bu));
    answers #(.SEVEN(1), .AT_REST(12'h0A5)) seven (.wclk(clk), .we(we), .wa(wa), .wd(wd), .w(w), .d(ds), .base(bs));
    integer k, n = 0, badu = 0, bads = 0;
    task look;
        integer j;
        for (j = 0; j < 256; j = j + 1) begin
            w = j; #1000;
            n = n + 1; badu = badu + (du !== table_[j]); bads = bads + (ds !== table_[j]);
        end
    endtask
    task edge_; begin #1000 clk = 1; #1000 clk = 0; end endtask
    initial begin
        for (k = 0; k < 256; k = k + 1) table_[k] = 12'h0A5;
        idle = 12'h0A5;
        #200000 look;                                                           // before a word was written: every pattern gives the rest (Xilinx's models hold still for 100 ns)
        for (k = 0; k < 1500; k = k + 1) begin                                 // writes anywhere, some with the enable low, and a look at another place meanwhile
            wa = $random; wd = $random; we = ($random & 3) != 0; w = $random;
            if (k % 100 == 50) begin wa = 0; we = 1; end
            edge_;
            if (we) begin table_[wa] = wd; if (wa == 0) idle = wd; end
            n = n + 1; badu = badu + (du !== table_[w]) + (bu !== idle); bads = bads + (ds !== table_[w]) + (bs !== idle);
            if (k % 500 == 499) look;
        end
        $display("answers: %0d looks, RAM256X1D wrong %0d, RAM128X1D wrong %0d", n, badu, bads);
        $finish;
    end
endmodule
