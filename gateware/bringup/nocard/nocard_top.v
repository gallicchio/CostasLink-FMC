// nocard_top.v - a ZCU102 with nothing used in its FMC connectors: clfmc_core.v on the real processor bus and real clocks, against the stand-in for the card (card_emu.v).
// No FMC pin is in this design. The registers and the bus run from CLK_125, an oscillator on the board, and not from the processor's PL0 clock, which Linux may switch off:
// a read would then never end, and the processor hangs with it. The converter's 80 MHz and the reference's 25 MHz come from the other oscillator, USER_SI570 (300 MHz), which
// is only listened to: so the two sides of every crossing drift against each other, as they will with the card.
// The transmitters of all four SFP cages stay off (sfp_en low: the board inverts it).
`default_nettype none
module nocard_top (input wire clk125_p, clk125_n, si570_p, si570_n, output wire [3:0] sfp_en, output wire [7:0] led);
    wire c125_i, c125, fb1, m100, m100_b, lock1, clk, rstn;
    IBUFDS u_c125 (.I(clk125_p), .IB(clk125_n), .O(c125_i)); BUFG u_c125g (.I(c125_i), .O(c125));
    MMCME4_BASE #(.CLKIN1_PERIOD(8.0), .DIVCLK_DIVIDE(1), .CLKFBOUT_MULT_F(8.0), .CLKOUT0_DIVIDE_F(10.0)) u_mm1 (.CLKIN1(c125), .CLKFBIN(fb1), .CLKFBOUT(fb1), .CLKOUT0(m100), .LOCKED(lock1),
        .PWRDWN(1'b0), .RST(1'b0));
    BUFG u_clk (.I(m100), .O(clk));
    wire c300_i, fb2, m80, m25, lock2, dco, ref_clk, dco_stop, go80;
    IBUFDS u_c300 (.I(si570_p), .IB(si570_n), .O(c300_i));
    MMCME4_BASE #(.CLKIN1_PERIOD(3.333), .DIVCLK_DIVIDE(1), .CLKFBOUT_MULT_F(4.0), .CLKOUT0_DIVIDE_F(15.0), .CLKOUT1_DIVIDE(48)) u_mm2 (.CLKIN1(c300_i), .CLKFBIN(fb2), .CLKFBOUT(fb2),
        .CLKOUT0(m80), .CLKOUT1(m25), .LOCKED(lock2), .PWRDWN(1'b0), .RST(1'b0));
    cdc_sync u_go (.clk(ref_clk), .d(~dco_stop), .q(go80));
    BUFGCE u_dco (.I(m80), .CE(go80), .O(dco)); BUFG u_ref (.I(m25), .O(ref_clk));
    wire [31:0] awaddr, araddr, wdata, rdata; wire awvalid, awready, wvalid, wready, bvalid, bready, arvalid, arready, rvalid, rready, tx_enable; wire [1:0] bresp, rresp;
    ps_wrapper u_ps (.axi_clk(clk), .clk_ok(lock1), .aresetn(rstn),
        .M_AXI_REG_awaddr(awaddr), .M_AXI_REG_awprot(), .M_AXI_REG_awvalid(awvalid), .M_AXI_REG_awready(awready), .M_AXI_REG_wdata(wdata), .M_AXI_REG_wstrb(), .M_AXI_REG_wvalid(wvalid),
        .M_AXI_REG_wready(wready), .M_AXI_REG_bresp(bresp), .M_AXI_REG_bvalid(bvalid), .M_AXI_REG_bready(bready), .M_AXI_REG_araddr(araddr), .M_AXI_REG_arprot(), .M_AXI_REG_arvalid(arvalid),
        .M_AXI_REG_arready(arready), .M_AXI_REG_rdata(rdata), .M_AXI_REG_rresp(rresp), .M_AXI_REG_rvalid(rvalid), .M_AXI_REG_rready(rready));
    nocard_core #(.CLK_KHZ(100000)) u_all (.clk(clk), .rstn(rstn), .awaddr(awaddr[15:0]), .awvalid(awvalid), .awready(awready), .wdata(wdata), .wvalid(wvalid), .wready(wready), .bresp(bresp),
        .bvalid(bvalid), .bready(bready), .araddr(araddr[15:0]), .arvalid(arvalid), .arready(arready), .rdata(rdata), .rresp(rresp), .rvalid(rvalid), .rready(rready),
        .ref_clk(ref_clk), .dco(dco), .dco_stop(dco_stop), .tx_enable(tx_enable));
    assign sfp_en = 4'b0000;
    reg [26:0] beat = 27'd0; always @(posedge clk) beat <= beat + 27'd1;
    assign led = {beat[26], lock2, lock1, 4'd0, tx_enable};
endmodule
`default_nettype wire
