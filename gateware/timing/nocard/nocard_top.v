// nocard_top.v - the station's time on a ZCU102 without a card. Clocks: CLK_125, the oscillator on the board, makes 500 MHz and 125 MHz for the stamps, 100 MHz for the processor's bus, and in a second
// MMCM a 125 MHz whose phase moves in steps of 1/56 of 667 ps. USER_SI570 (300 MHz) is another oscillator, only listened to: its edges fall anywhere.
// Pads 0, 1: two address lines of the board's own DDR4 chip on the PL side, which stays in reset, deselected, its clock enable low. Pads 2, 3: two pins of the EMPTY connector J5, those of the card's
// OUT0 and OUT1. All four rest until register 818 switches them on. Never load this with anything in J5. No SFP pin is here.
`default_nettype none
module nocard_top #(parameter PER = 4) (input wire clk125_p, clk125_n, si570_p, si570_n, inout wire [3:0] pad, output wire mem_cs_n, mem_cke, output wire [7:0] led);
    wire c125_i, c125, fb1, m500, m100, lock1, clk5, clk, bclk, rstn;
    IBUFDS u_c125 (.I(clk125_p), .IB(clk125_n), .O(c125_i)); BUFG u_c125g (.I(c125_i), .O(c125));
    MMCME4_BASE #(.CLKIN1_PERIOD(8.0), .DIVCLK_DIVIDE(1), .CLKFBOUT_MULT_F(12.0), .CLKOUT0_DIVIDE_F(3.0), .CLKOUT1_DIVIDE(15), .BANDWIDTH("HIGH")) u_mm1 (.CLKIN1(c125), .CLKFBIN(fb1), .CLKFBOUT(fb1),
        .CLKOUT0(m500), .CLKOUT1(m100), .LOCKED(lock1), .PWRDWN(1'b0), .RST(1'b0));
    BUFG u_clk5 (.I(m500), .O(clk5)); BUFGCE_DIV #(.BUFGCE_DIVIDE(4)) u_clk (.I(m500), .CE(1'b1), .CLR(1'b0), .O(clk)); BUFG u_b (.I(m100), .O(bclk));
    wire fb2, mstep, lock2, step_clk, ps_go, ps_up, ps_done;
    MMCME4_ADV #(.CLKIN1_PERIOD(8.0), .DIVCLK_DIVIDE(1), .CLKFBOUT_MULT_F(12.0), .CLKOUT0_DIVIDE_F(12.0), .CLKOUT0_USE_FINE_PS("TRUE"), .BANDWIDTH("HIGH")) u_mm2 (.CLKIN1(c125), .CLKIN2(1'b0),
        .CLKINSEL(1'b1), .CLKFBIN(fb2), .CLKFBOUT(fb2), .CLKOUT0(mstep), .LOCKED(lock2), .PWRDWN(1'b0), .RST(1'b0), .PSCLK(clk), .PSEN(ps_go), .PSINCDEC(ps_up), .PSDONE(ps_done),
        .DADDR(7'd0), .DCLK(1'b0), .DEN(1'b0), .DI(16'd0), .DWE(1'b0), .CDDCREQ(1'b0));
    BUFG u_step (.I(mstep), .O(step_clk));
    wire c300_i, free_clk; IBUFDS u_c300 (.I(si570_p), .IB(si570_n), .O(c300_i)); BUFG u_free (.I(c300_i), .O(free_clk));
    wire [31:0] awaddr, araddr, wdata, rdata; wire awvalid, awready, wvalid, wready, bvalid, bready, arvalid, arready, rvalid, rready; wire [1:0] bresp, rresp;
    ps_wrapper u_ps (.axi_clk(bclk), .clk_ok(lock1), .aresetn(rstn),
        .M_AXI_REG_awaddr(awaddr), .M_AXI_REG_awprot(), .M_AXI_REG_awvalid(awvalid), .M_AXI_REG_awready(awready), .M_AXI_REG_wdata(wdata), .M_AXI_REG_wstrb(), .M_AXI_REG_wvalid(wvalid),
        .M_AXI_REG_wready(wready), .M_AXI_REG_bresp(bresp), .M_AXI_REG_bvalid(bvalid), .M_AXI_REG_bready(bready), .M_AXI_REG_araddr(araddr), .M_AXI_REG_arprot(), .M_AXI_REG_arvalid(arvalid),
        .M_AXI_REG_arready(arready), .M_AXI_REG_rdata(rdata), .M_AXI_REG_rresp(rresp), .M_AXI_REG_rvalid(rvalid), .M_AXI_REG_rready(rready));
    wire [3:0] back, pads_on; wire [31:0] bits; wire [35:0] tap; wire second_s, dead;
    nocard_core #(.PER(PER)) u_all (.bclk(bclk), .rstn(rstn), .awaddr(awaddr[15:0]), .awvalid(awvalid), .awready(awready), .wdata(wdata), .wvalid(wvalid), .wready(wready), .bresp(bresp), .bvalid(bvalid),
        .bready(bready), .araddr(araddr[15:0]), .arvalid(arvalid), .arready(arready), .rdata(rdata), .rresp(rresp), .rvalid(rvalid), .rready(rready), .clk5(clk5), .clk(clk), .free_clk(free_clk),
        .step_clk(step_clk), .locked({1'b1, lock2, lock1}), .pad_in(back), .bits(bits), .tap(tap), .pads_on(pads_on), .ps_go(ps_go), .ps_up(ps_up), .ps_done(ps_done), .second_s(second_s),
        .free_ev(), .step_ev(), .dead(dead));
    reg [7:0] rs = 8'hFF; always @(posedge clk or negedge lock1) if (!lock1) rs <= 8'hFF; else rs <= {rs[6:0], 1'b0};
    genvar g;
    generate for (g = 0; g < 4; g = g + 1) begin : p
        ser_usp u_ser (.clk5(clk5), .clk(clk), .rst(rs[7]), .on(pads_on[g]), .dead(dead), .bits(bits[8*g+7:8*g]), .tap(tap[9*g+8:9*g]), .back(back[g]), .pad(pad[g]));
    end endgenerate
    assign mem_cs_n = 1'b1; assign mem_cke = 1'b0;
    reg [23:0] lit = 24'd0; always @(posedge clk) lit <= second_s ? 24'hFFFFFF : lit - {23'd0, lit != 24'd0};
    assign led = {lit != 24'd0, lock2, lock1, 1'b0, pads_on};
endmodule
`default_nettype wire
