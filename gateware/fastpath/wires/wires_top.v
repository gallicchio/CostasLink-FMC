// wires_top.v - wires_core.v on a ZCU102 with nothing plugged into its FMC connectors. Pins 0 to 33: the seventeen pairs of J5 that the card's quick path and LA06 use; they drive one at a time, 1.8 V, 2 mA. Pins 34, 35:
// address lines A0 and A1 of the memory chip U2 on the logic's side, terminated on the board: no echo. That chip is deselected and its clock enable is low (gateware/timing/nocard/BOARD_TEST.md).
`default_nettype none
module wires_top (input wire clk125_p, clk125_n, inout wire [35:0] pad, output wire mem_cs_n, mem_cke);
    assign mem_cs_n = 1'b1; assign mem_cke = 1'b0;
    wire [35:0] pad_o, pad_t, pad_i; IOBUF u_pad [35:0] (.I(pad_o), .O(pad_i), .T(pad_t), .IO(pad));
    wire c125_i, c125; IBUFDS u_c125 (.I(clk125_p), .IB(clk125_n), .O(c125_i)); BUFG u_c125g (.I(c125_i), .O(c125));
    wire [2:0] lock; wire [1:0] ps_en, ps_done; wire ps_up, fb1, m250, m100, clk, bclk, rstn;
    MMCME4_BASE #(.CLKIN1_PERIOD(8.0), .DIVCLK_DIVIDE(1), .CLKFBOUT_MULT_F(12.0), .CLKOUT0_DIVIDE_F(6.0), .CLKOUT1_DIVIDE(15), .BANDWIDTH("HIGH")) u_mm (.CLKIN1(c125), .CLKFBIN(fb1), .CLKFBOUT(fb1),
        .CLKOUT0(m250), .CLKOUT1(m100), .LOCKED(lock[0]), .PWRDWN(1'b0), .RST(1'b0));
    BUFG u_clk (.I(m250), .O(clk)); BUFG u_b (.I(m100), .O(bclk));
    wire [1:0] fb, mm, moved;                                               // 0: the scope's clock, 1: the second sequencer's; 1500 MHz inside, so a step is 1/56 of 666.7 ps
    genvar g;
    generate for (g = 0; g < 2; g = g + 1) begin : mv
        MMCME4_ADV #(.CLKIN1_PERIOD(8.0), .DIVCLK_DIVIDE(1), .CLKFBOUT_MULT_F(12.0), .CLKOUT0_DIVIDE_F(6.0), .CLKOUT0_USE_FINE_PS("TRUE"), .BANDWIDTH("HIGH")) u (.CLKIN1(c125), .CLKIN2(1'b0),
            .CLKINSEL(1'b1), .CLKFBIN(fb[g]), .CLKFBOUT(fb[g]), .CLKOUT0(mm[g]), .LOCKED(lock[g+1]), .PWRDWN(1'b0), .RST(1'b0), .PSCLK(bclk), .PSEN(ps_en[g]), .PSINCDEC(ps_up), .PSDONE(ps_done[g]),
            .DADDR(7'd0), .DCLK(1'b0), .DEN(1'b0), .DI(16'd0), .DWE(1'b0), .CDDCREQ(1'b0));
        BUFG u_g (.I(mm[g]), .O(moved[g]));
    end endgenerate
    wire [31:0] awaddr, araddr, wdata, rdata; wire awvalid, awready, wvalid, wready, bvalid, bready, arvalid, arready, rvalid, rready; wire [1:0] bresp, rresp;
    ps_wrapper u_ps (.axi_clk(bclk), .clk_ok(lock[0]), .aresetn(rstn),
        .M_AXI_REG_awaddr(awaddr), .M_AXI_REG_awprot(), .M_AXI_REG_awvalid(awvalid), .M_AXI_REG_awready(awready), .M_AXI_REG_wdata(wdata), .M_AXI_REG_wstrb(), .M_AXI_REG_wvalid(wvalid),
        .M_AXI_REG_wready(wready), .M_AXI_REG_bresp(bresp), .M_AXI_REG_bvalid(bvalid), .M_AXI_REG_bready(bready), .M_AXI_REG_araddr(araddr), .M_AXI_REG_arprot(), .M_AXI_REG_arvalid(arvalid),
        .M_AXI_REG_arready(arready), .M_AXI_REG_rdata(rdata), .M_AXI_REG_rresp(rresp), .M_AXI_REG_rvalid(rvalid), .M_AXI_REG_rready(rready));
    wires_core u_c (.bclk(bclk), .rstn(rstn), .awaddr(awaddr[15:0]), .awvalid(awvalid), .awready(awready), .wdata(wdata), .wvalid(wvalid), .wready(wready), .bresp(bresp), .bvalid(bvalid),
        .bready(bready), .araddr(araddr[15:0]), .arvalid(arvalid), .arready(arready), .rdata(rdata), .rresp(rresp), .rvalid(rvalid), .rready(rready),
        .clk(clk), .clkb(moved[1]), .clks(moved[0]), .locked(lock), .ps_en(ps_en), .ps_up(ps_up), .ps_done(ps_done), .pad_o(pad_o), .pad_t(pad_t), .pad_i(pad_i));
endmodule
`default_nettype wire
