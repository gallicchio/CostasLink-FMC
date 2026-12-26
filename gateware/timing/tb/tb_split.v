// tb_split.v - axil_split.v with the two slaves that the card's top has, axil_regs (a register file of 16 words) and bus_cross (another, on an unrelated clock that also stops for a while), and a hasty master
// that has its next request up at once and is ready early, late or always. Every read is held against what was written. Ends with "ok" or "FAULT".
`timescale 1ns/1ps
`default_nettype none
module tb_split;
    reg clk = 0, tclk = 0, rstn = 0, run = 1; always #5 clk = ~clk; always #3.93 if (run) tclk = ~tclk;
    reg [31:0] awaddr = 0, araddr = 0, wdata = 0; reg awvalid = 0, wvalid = 0, bready = 0, arvalid = 0, rready = 0; wire awready, wready, bvalid, arready, rvalid; wire [31:0] rdata, rd0, rd1;
    wire [1:0] av, wv, br, rv, rr, ar, wr, bv, arr, rvv;
    axil_split u (.clk(clk), .rstn(rstn), .awaddr(awaddr), .araddr(araddr), .awvalid(awvalid), .wvalid(wvalid), .bready(bready), .arvalid(arvalid), .rready(rready), .awready(awready), .wready(wready),
        .bvalid(bvalid), .arready(arready), .rvalid(rvalid), .rdata(rdata), .s_awvalid(av), .s_wvalid(wv), .s_bready(br), .s_arvalid(rv), .s_rready(rr), .s_awready(ar), .s_wready(wr), .s_bvalid(bv),
        .s_arready(arr), .s_rvalid(rvv), .rdata0(rd0), .rdata1(rd1));
    reg [31:0] m0 [0:15], m1 [0:15], w0 [0:15], w1 [0:15]; integer i, n, bad = 0, dead = 0; initial for (i = 0; i < 16; i = i + 1) begin m0[i] = 0; m1[i] = 0; w0[i] = 0; w1[i] = 0; end
    wire we0, re0, we1, re1; wire [15:0] wa0, ra0, a1; wire [31:0] d0, d1; reg [31:0] q0 = 0, q1 = 0;
    axil_regs s0 (.clk(clk), .rstn(rstn), .s_axi_awaddr(awaddr[15:0]), .s_axi_awvalid(av[0]), .s_axi_awready(ar[0]), .s_axi_wdata(wdata), .s_axi_wvalid(wv[0]), .s_axi_wready(wr[0]), .s_axi_bresp(),
        .s_axi_bvalid(bv[0]), .s_axi_bready(br[0]), .s_axi_araddr(araddr[15:0]), .s_axi_arvalid(rv[0]), .s_axi_arready(arr[0]), .s_axi_rdata(rd0), .s_axi_rresp(), .s_axi_rvalid(rvv[0]), .s_axi_rready(rr[0]),
        .wr_en(we0), .wr_addr(wa0), .wr_data(d0), .rd_en(re0), .rd_addr(ra0), .rd_data(q0), .rd_done());
    bus_cross s1 (.bclk(clk), .rstn(rstn), .awaddr(awaddr[15:0]), .awvalid(av[1]), .awready(ar[1]), .wdata(wdata), .wvalid(wv[1]), .wready(wr[1]), .bresp(), .bvalid(bv[1]), .bready(br[1]),
        .araddr(araddr[15:0]), .arvalid(rv[1]), .arready(arr[1]), .rdata(rd1), .rresp(), .rvalid(rvv[1]), .rready(rr[1]), .clk(tclk), .wr_en(we1), .rd_en(re1), .addr(a1), .wr_data(d1), .rd_data(q1));
    always @(posedge clk) begin if (we0) m0[wa0[5:2]] <= d0; q0 <= m0[ra0[5:2]]; end
    always @(posedge tclk) begin if (we1) m1[a1[5:2]] <= d1; q1 <= m1[a1[5:2]]; end
    task write; input s; input [3:0] k; input [31:0] v; integer late; begin
        awaddr <= {16'h8000, s, 9'd0, k, 2'b00}; wdata <= v; awvalid <= 1; wvalid <= 1; late = $random & 3; bready <= late == 0; @(posedge clk); while (!(awvalid && awready)) @(posedge clk);
        awvalid <= 0; wvalid <= 0; while (!(bvalid && bready)) begin if (late > 0) late = late - 1; bready <= late == 0; @(posedge clk); end bready <= 0;
    end endtask
    task read; input s; input [3:0] k; input [31:0] want; input ok_dead; integer late; begin
        araddr <= {16'h8000, s, 9'd0, k, 2'b00}; arvalid <= 1; late = $random & 3; rready <= late == 0; @(posedge clk); while (!(arvalid && arready)) @(posedge clk);
        arvalid <= 0; while (!(rvalid && rready)) begin if (late > 0) late = late - 1; rready <= late == 0; @(posedge clk); end
        if (ok_dead) dead = dead + (rdata[31:16] == 16'hDEAD); else if (rdata !== want) begin bad = bad + 1; if (bad < 5) $display("slave %0d word %0d: %h, not %h", s, k, rdata, want); end
        rready <= 0;
    end endtask
    reg s; reg [3:0] k; reg [31:0] v;
    initial begin
        repeat (10) @(posedge clk); rstn <= 1; repeat (4) @(posedge clk);
        for (n = 0; n < 4000; n = n + 1) begin
            s = $random; k = $random; v = $random;
            if ($random & 1) begin write(s, k, v); if (s) w1[k] = v; else w0[k] = v; end else read(s, k, s ? w1[k] : w0[k], 0);
        end
        fork                                                                      // a read and a write at the same time, to either slave
            for (n = 0; n < 500; n = n + 1) begin v = $random; write(n[0], 4'd1 + n[3:1], v); if (n[0]) w1[1 + n[3:1]] = v; else w0[1 + n[3:1]] = v; end
            for (i = 0; i < 700; i = i + 1) read(i[1], 4'd12, i[1] ? w1[12] : w0[12], 0);
        join
        run = 0; read(1, 4'd3, 0, 1); read(0, 4'd3, w0[3], 0); read(1, 4'd4, 0, 1); write(0, 4'd5, 32'h55); w0[5] = 32'h55; read(0, 4'd5, 32'h55, 0); run = 1;
        repeat (20) @(posedge clk); read(1, 4'd3, w1[3], 0); read(1, 4'd4, w1[4], 0);
        if (dead != 2) begin bad = bad + 1; $display("the stopped clock was not told: %0d", dead); end
        $display("%s: %0d wrong", bad ? "FAULT" : "ok", bad); $finish;
    end
    initial begin #20000000 $display("FAULT: no end"); $finish; end
endmodule
`default_nettype wire
