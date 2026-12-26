// listen_top.v - looks at a few pins of a connector that should be empty, before anything drives them. It has no output on them at all. Built twice from one layout: with the pads' weak pull-ups, and
// with their weak pull-downs. A pin that nothing holds follows both. Register 0 "TIME" (so timing_io starts), 004 "PULL", 81C [3:0] the pins now, 820 [3:0] pins seen high and 824 seen low since
// the last write to 820.
`default_nettype none
module listen_top (input wire clk125_p, clk125_n, input wire [3:0] pin, output wire [7:0] led);
    wire c125_i, c125, fb1, m100, lock1, clk, rstn;
    IBUFDS u_c125 (.I(clk125_p), .IB(clk125_n), .O(c125_i)); BUFG u_c125g (.I(c125_i), .O(c125));
    MMCME4_BASE #(.CLKIN1_PERIOD(8.0), .DIVCLK_DIVIDE(1), .CLKFBOUT_MULT_F(8.0), .CLKOUT0_DIVIDE_F(10.0)) u_mm1 (.CLKIN1(c125), .CLKFBIN(fb1), .CLKFBOUT(fb1), .CLKOUT0(m100), .LOCKED(lock1),
        .PWRDWN(1'b0), .RST(1'b0));
    BUFG u_clk (.I(m100), .O(clk));
    wire [31:0] awaddr, araddr, wdata, rdata; wire awvalid, awready, wvalid, wready, bvalid, bready, arvalid, arready, rvalid, rready; wire [1:0] bresp, rresp;
    ps_wrapper u_ps (.axi_clk(clk), .clk_ok(lock1), .aresetn(rstn),
        .M_AXI_REG_awaddr(awaddr), .M_AXI_REG_awprot(), .M_AXI_REG_awvalid(awvalid), .M_AXI_REG_awready(awready), .M_AXI_REG_wdata(wdata), .M_AXI_REG_wstrb(), .M_AXI_REG_wvalid(wvalid),
        .M_AXI_REG_wready(wready), .M_AXI_REG_bresp(bresp), .M_AXI_REG_bvalid(bvalid), .M_AXI_REG_bready(bready), .M_AXI_REG_araddr(araddr), .M_AXI_REG_arprot(), .M_AXI_REG_arvalid(arvalid),
        .M_AXI_REG_arready(arready), .M_AXI_REG_rdata(rdata), .M_AXI_REG_rresp(rresp), .M_AXI_REG_rvalid(rvalid), .M_AXI_REG_rready(rready));
    wire wr_en; wire [15:0] wa, ra; reg [31:0] q = 32'd0; wire [3:0] i; reg [3:0] hi = 4'd0, lo = 4'd0;
    axil_regs u_bus (.clk(clk), .rstn(rstn), .s_axi_awaddr(awaddr[15:0]), .s_axi_awvalid(awvalid), .s_axi_awready(awready), .s_axi_wdata(wdata), .s_axi_wvalid(wvalid), .s_axi_wready(wready),
        .s_axi_bresp(bresp), .s_axi_bvalid(bvalid), .s_axi_bready(bready), .s_axi_araddr(araddr[15:0]), .s_axi_arvalid(arvalid), .s_axi_arready(arready), .s_axi_rdata(rdata), .s_axi_rresp(rresp),
        .s_axi_rvalid(rvalid), .s_axi_rready(rready), .wr_en(wr_en), .wr_addr(wa), .wr_data(), .rd_en(), .rd_addr(ra), .rd_data(q), .rd_done());
    cdc_sync #(.W(4)) u_i (.clk(clk), .d(pin), .q(i));
    always @(posedge clk) begin
        if (wr_en && wa == 16'h0820) begin hi <= 4'd0; lo <= 4'd0; end else begin hi <= hi | i; lo <= lo | ~i; end
        case (ra) 16'h0000: q <= 32'h54494D45; 16'h0004: q <= 32'h50554C4C; 16'h081C: q <= {28'd0, i}; 16'h0820: q <= {28'd0, hi}; 16'h0824: q <= {28'd0, lo}; default: q <= {16'hDEAD, ra}; endcase
    end
    assign led = {4'b1010, i};
endmodule
`default_nettype wire
