// zcu_top.v - CostasLink-FMC on a ZCU102, connector J5 (HPC0), VADJ 1.8 V: the processor, the core, and the pins as gateware/constraints/zcu102_j5_hpc0.xdc names them.
// Made from zedboard/zed_top.v; what differs: the processor, the double-rate registers of this family, no I2C pins (the connector's I2C goes to the processor).
// The converter sends channel A after its clock's rise and channel B after its fall, changing at the edges; the clock comes later than the data by its way through
// the global buffer, and so lands inside the eye. build.tcl's constraints say so, and the build fails if it does not.
`default_nettype none
module zcu_top (
    input  wire iw1_p, iw1_n, iw2_p, iw2_n, iw3_p, iw3_n, iw4_p, iw4_n, qw1_p, qw1_n, qw2_p, qw2_n, qw3_p, qw3_n, qw4_p, qw4_n, sgn_i_p, sgn_i_n,
    input  wire in0_p, in0_n, in1_p, in1_n, in2_p, in2_n, in4_p, in4_n, in5_p, in5_n, in6_p, in6_n, ref_clk_p, ref_clk_n,
    output wire txi0_p, txi0_n, txi1_p, txi1_n, txi2_p, txi2_n, txi3_p, txi3_n, txq0_p, txq0_n, txq1_p, txq1_n, txq2_p, txq2_n, txq3_p, txq3_n,
    output wire out0, out1, out2, out3, out4, out5,
    input  wire adc_d4, adc_d5, adc_d6, adc_d7, adc_d8, adc_d9, adc_d10, adc_d11, adc_dco,
    output wire spi_sclk, spi_cs_strobe, tx_on, tx_enable, inout wire spi_mosi, input wire spi_miso, inout wire st_scl, st_sda, output wire cal_on,
    input  wire clk125_p, clk125_n, output wire [3:0] sfp_en,
    output wire [7:0] led
);
    // The registers and the processor's port run on the board's own 125 MHz oscillator, not on the processor's PL0 clock: Linux may switch PL0 off, and a read then never ends
    // and hangs the processor. The transmitters of the four SFP cages stay off (the board inverts sfp_en).
    wire c125_i, c125, fb1, m100, lock1, clk, rstn;
    IBUFDS u_c125 (.I(clk125_p), .IB(clk125_n), .O(c125_i)); BUFG u_c125g (.I(c125_i), .O(c125));
    MMCME4_BASE #(.CLKIN1_PERIOD(8.0), .DIVCLK_DIVIDE(1), .CLKFBOUT_MULT_F(8.0), .CLKOUT0_DIVIDE_F(10.0)) u_mm1 (.CLKIN1(c125), .CLKFBIN(fb1), .CLKFBOUT(fb1), .CLKOUT0(m100), .LOCKED(lock1),
        .PWRDWN(1'b0), .RST(1'b0));
    BUFG u_clk (.I(m100), .O(clk));
    assign sfp_en = 4'b0000;
    wire [31:0] awaddr, araddr; wire [31:0] wdata, rdata; wire awvalid, awready, wvalid, wready, bvalid, bready, arvalid, arready, rvalid, rready; wire [1:0] bresp, rresp;
    ps_wrapper u_ps (.axi_clk(clk), .clk_ok(lock1), .aresetn(rstn),
        .M_AXI_REG_awaddr(awaddr), .M_AXI_REG_awprot(), .M_AXI_REG_awvalid(awvalid), .M_AXI_REG_awready(awready), .M_AXI_REG_wdata(wdata), .M_AXI_REG_wstrb(), .M_AXI_REG_wvalid(wvalid),
        .M_AXI_REG_wready(wready), .M_AXI_REG_bresp(bresp), .M_AXI_REG_bvalid(bvalid), .M_AXI_REG_bready(bready), .M_AXI_REG_araddr(araddr), .M_AXI_REG_arprot(), .M_AXI_REG_arvalid(arvalid),
        .M_AXI_REG_arready(arready), .M_AXI_REG_rdata(rdata), .M_AXI_REG_rresp(rresp), .M_AXI_REG_rvalid(rvalid), .M_AXI_REG_rready(rready));
    wire wr_en, rd_en, rd_done; wire [15:0] wr_addr, rd_addr; wire [31:0] wr_data, rd_data;
    axil_regs u_bus (.clk(clk), .rstn(rstn), .s_axi_awaddr(awaddr[15:0]), .s_axi_awvalid(awvalid), .s_axi_awready(awready), .s_axi_wdata(wdata), .s_axi_wvalid(wvalid), .s_axi_wready(wready),
        .s_axi_bresp(bresp), .s_axi_bvalid(bvalid), .s_axi_bready(bready), .s_axi_araddr(araddr[15:0]), .s_axi_arvalid(arvalid), .s_axi_arready(arready), .s_axi_rdata(rdata), .s_axi_rresp(rresp),
        .s_axi_rvalid(rvalid), .s_axi_rready(rready), .wr_en(wr_en), .wr_addr(wr_addr), .wr_data(wr_data), .rd_en(rd_en), .rd_addr(rd_addr), .rd_data(rd_data), .rd_done(rd_done));
    // ---- pairs in, pairs out
    wire [15:0] line;
    wire [15:0] lp = {in6_p, in5_p, in4_p, 1'b0, in2_p, in1_p, in0_p, sgn_i_p, qw4_p, qw3_p, qw2_p, qw1_p, iw4_p, iw3_p, iw2_p, iw1_p};
    wire [15:0] ln = {in6_n, in5_n, in4_n, 1'b1, in2_n, in1_n, in0_n, sgn_i_n, qw4_n, qw3_n, qw2_n, qw1_n, iw4_n, iw3_n, iw2_n, iw1_n};
    IBUFDS u_line [14:0] (.I({lp[15:13], lp[11:0]}), .IB({ln[15:13], ln[11:0]}), .O({line[15:13], line[11:0]}));
    assign line[12] = 1'b0;                                  // IN3: rev C gave its pins to ST_SDA and CAL_ON
    wire [3:0] txi, txq;
    OBUFDS u_tx [7:0] (.I({txq, txi}), .O({txq3_p, txq2_p, txq1_p, txq0_p, txi3_p, txi2_p, txi1_p, txi0_p}), .OB({txq3_n, txq2_n, txq1_n, txq0_n, txi3_n, txi2_n, txi1_n, txi0_n}));
    wire ref_i, ref_clk, dco_i, dco;
    IBUFDS u_ref (.I(ref_clk_p), .IB(ref_clk_n), .O(ref_i)); BUFG u_refg (.I(ref_i), .O(ref_clk));
    IBUF u_dco (.I(adc_dco), .O(dco_i)); BUFG u_dcog (.I(dco_i), .O(dco));
    wire [7:0] ad, adc_r, adc_f;
    IBUF u_ad [7:0] (.I({adc_d11, adc_d10, adc_d9, adc_d8, adc_d7, adc_d6, adc_d5, adc_d4}), .O(ad));
    IDDRE1 #(.DDR_CLK_EDGE("SAME_EDGE_PIPELINED"), .IS_CB_INVERTED(1'b1)) u_iddr [7:0] (.C(dco), .CB(dco), .D(ad), .R(1'b0), .Q1(adc_r), .Q2(adc_f));
    wire [1:0] st_low, st_in; IOBUF u_st [1:0] (.IO({st_sda, st_scl}), .I(2'b00), .T(~st_low), .O(st_in));      // the station oscillator's bus (rev C)
    wire cal, cal_oe; OBUFT u_cal (.I(cal), .T(~cal_oe), .O(cal_on));
    wire mosi_o, mosi_oe, mosi_i; wire [1:0] i2c_low, i2c_in;
    IOBUF u_mosi (.IO(spi_mosi), .I(mosi_o), .T(~mosi_oe), .O(mosi_i));
    assign i2c_in = 2'b11;                                   // clfmc_io speaks to the bus through the kernel: "mux 1-0075 0"
    clfmc_core #(.CLK_KHZ(100000), .MIN_HALF(10), .FAST(1)) u_core (.clk(clk), .rstn(rstn), .wr_en(wr_en), .rd_en(rd_en), .rd_done(rd_done), .wr_addr(wr_addr), .rd_addr(rd_addr), .wr_data(wr_data),
        .rd_data(rd_data), .spi_sclk(spi_sclk), .spi_mosi(mosi_o), .spi_mosi_oe(mosi_oe), .cs_strobe(spi_cs_strobe), .spi_mosi_in(mosi_i), .spi_miso(spi_miso), .loop_hold(tx_on),
        .tx_enable(tx_enable), .i2c_low(i2c_low), .i2c_in(i2c_in), .st_low(st_low), .st_in(st_in), .cal_on(cal), .cal_oe(cal_oe), .line(line), .out({out5, out4, out3, out2, out1, out0}), .txi(txi), .txq(txq), .ref_clk(ref_clk), .adc_dco(dco),
        .adc_r(adc_r), .adc_f(adc_f));
    reg [26:0] beat = 27'd0; always @(posedge clk) beat <= beat + 27'd1;
    assign led = {beat[26], 5'd0, tx_on, tx_enable};
endmodule
`default_nettype wire
