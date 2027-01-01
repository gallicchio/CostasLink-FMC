// zcu_time_top.v - the card on a ZCU102, connector J5 (HPC0), VADJ 1.8 V, with both cores: the bring-up core (../../bringup/rtl/clfmc_core.v) at 0x80000000, as ../../bringup/zcu102/zcu_top.v has it, and
// the timing core (../rtl/timing_core.v) at 0x80008000. BUILT ONLY: it has run on nothing.
// The station's time runs on the card's reference: REF_CLK, 25 MHz, which is the TCXO or REF IN (CLK_SEL low), times 60 in an MMCM. REF IN at 10 MHz needs another MULT and DIV (a parameter), so another build.
// With CLK_SEL high it would run on the recovered oscillator instead. Without the clock the timing registers say DEAD, all six outputs are let go (the card's pull-downs take them low) within half a microsecond, and the bring-up core goes on.
// **REF_CLK must be 25 MHz with this bitstream:** the station clock's 125 MHz there (RXREF_SEL, as the acceptance run switches it) would ask the MMCM for 7.5 GHz. clfmc.py refuses that step here.
//  8800 source of each input 0..7, two bits each: 0 its jack (input 7: nothing), 1 the carrier's own 125 MHz oscillator over 97, for the calibration, 2 the pad of the output with the same number
//  8804 [5:0] these outputs belong to the timing core; the others follow the bring-up core as before, some ns later. 0 again after the clock has stood still   8808 {locked}
//  887C "CARD": which top this is, for timing_io.c, which gives the outputs back (8804 = 0) when it ends
//  FFFC, on the bus's own clock: reads (31..16) and writes (15..0) of the timing core that were lost for want of the station's clock; a write clears it
`default_nettype none
module zcu_time_top #(parameter real REF_NS = 40.0, REF_MULT = 60.0, REF_DIV = 3.0) (
    input  wire iw1_p, iw1_n, iw2_p, iw2_n, iw3_p, iw3_n, iw4_p, iw4_n, qw1_p, qw1_n, qw2_p, qw2_n, qw3_p, qw3_n, qw4_p, qw4_n, sgn_i_p, sgn_i_n,
    input  wire in0_p, in0_n, in1_p, in1_n, in2_p, in2_n, in4_p, in4_n, in5_p, in5_n, in6_p, in6_n, ref_clk_p, ref_clk_n,
    output wire txi0_p, txi0_n, txi1_p, txi1_n, txi2_p, txi2_n, txi3_p, txi3_n, txq0_p, txq0_n, txq1_p, txq1_n, txq2_p, txq2_n, txq3_p, txq3_n,
    inout  wire out0, out1, out2, out3, out4, out5,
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
    // ---- two slaves on one bus: address bit 15 chooses
    wire [1:0] av, wv, br, rv, rr, ar, wr, bv, arr, rvv; wire [31:0] rd0, rd1; assign bresp = 2'b00, rresp = 2'b00;
    axil_split u_split (.clk(clk), .rstn(rstn), .awaddr(awaddr), .araddr(araddr), .awvalid(awvalid), .wvalid(wvalid), .bready(bready), .arvalid(arvalid), .rready(rready), .awready(awready), .wready(wready),
        .bvalid(bvalid), .arready(arready), .rvalid(rvalid), .rdata(rdata), .s_awvalid(av), .s_wvalid(wv), .s_bready(br), .s_arvalid(rv), .s_rready(rr), .s_awready(ar), .s_wready(wr), .s_bvalid(bv),
        .s_arready(arr), .s_rvalid(rvv), .rdata0(rd0), .rdata1(rd1));
    wire wr_en, rd_en, rd_done; wire [15:0] wr_addr, rd_addr; wire [31:0] wr_data, rd_data;
    axil_regs u_bus (.clk(clk), .rstn(rstn), .s_axi_awaddr(awaddr[15:0]), .s_axi_awvalid(av[0]), .s_axi_awready(ar[0]), .s_axi_wdata(wdata), .s_axi_wvalid(wv[0]), .s_axi_wready(wr[0]),
        .s_axi_bresp(), .s_axi_bvalid(bv[0]), .s_axi_bready(br[0]), .s_axi_araddr(araddr[15:0]), .s_axi_arvalid(rv[0]), .s_axi_arready(arr[0]), .s_axi_rdata(rd0), .s_axi_rresp(),
        .s_axi_rvalid(rvv[0]), .s_axi_rready(rr[0]), .wr_en(wr_en), .wr_addr(wr_addr), .wr_data(wr_data), .rd_en(rd_en), .rd_addr(rd_addr), .rd_data(rd_data), .rd_done(rd_done));
    wire t_we, t_re; wire [15:0] t_a; wire [31:0] t_wd, t_core; reg [31:0] t_q = 32'd0; wire tclk, tclk5;
    bus_cross u_tbus (.bclk(clk), .rstn(rstn), .awaddr({1'b0, awaddr[14:0]}), .awvalid(av[1]), .awready(ar[1]), .wdata(wdata), .wvalid(wv[1]), .wready(wr[1]), .bresp(), .bvalid(bv[1]),
        .bready(br[1]), .araddr({1'b0, araddr[14:0]}), .arvalid(rv[1]), .arready(arr[1]), .rdata(rd1), .rresp(), .rvalid(rvv[1]), .rready(rr[1]),
        .clk(tclk), .wr_en(t_we), .rd_en(t_re), .addr(t_a), .wr_data(t_wd), .rd_data(t_q));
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
    // ---- the station's clocks: 500 MHz and its quarter
    wire fbt, m500, lockt, again; relock u_re (.bclk(clk), .locked(lockt), .rst(again));       // after an outage of the reference the MMCM wants a reset
    MMCME4_BASE #(.CLKIN1_PERIOD(REF_NS), .DIVCLK_DIVIDE(1), .CLKFBOUT_MULT_F(REF_MULT), .CLKOUT0_DIVIDE_F(REF_DIV), .BANDWIDTH("HIGH")) u_mmt (.CLKIN1(ref_clk), .CLKFBIN(fbt), .CLKFBOUT(fbt), .CLKOUT0(m500),
        .LOCKED(lockt), .PWRDWN(1'b0), .RST(again));
    BUFG u_clk5 (.I(m500), .O(tclk5)); BUFGCE_DIV #(.BUFGCE_DIVIDE(4)) u_tclk (.I(m500), .CE(1'b1), .CLR(1'b0), .O(tclk));
    reg [7:0] rs = 8'hFF; always @(posedge tclk or negedge lockt) if (!lockt) rs <= 8'hFF; else rs <= {rs[6:0], 1'b0};
    wire dead, dead_t; clock_alive u_al (.bclk(clk), .clk(tclk), .locked(lockt), .dead(dead)); cdc_sync u_de (.clk(tclk), .d(dead), .q(dead_t));
    // ---- the timing core: six jacks and two spares in (input 3 is a spare on rev C), six jacks out
    wire [5:0] slow, slow_s, pad; wire [47:0] tbits; wire [53:0] ttap; reg [15:0] src = 16'd0; reg [5:0] own = 6'd0; reg [31:0] tb = 32'd0; reg tcore = 1'b1; wire lk;
    reg [6:0] fc = 7'd0; (* DONT_TOUCH = "TRUE" *) reg fe = 1'b0; always @(posedge c125) begin fc <= (fc == 7'd96) ? 7'd0 : fc + 7'd1; fe <= fc < 7'd48; end
    wire [7:0] jack = {1'b0, line[15:9]}; wire [7:0] tin; wire [7:0] opad = {2'b00, pad};
    genvar g;
    generate for (g = 0; g < 8; g = g + 1) begin : m
        in_mux u_m (.s(src[2*g+1:2*g]), .x({1'b0, opad[g], fe, jack[g]}), .y(tin[g]));
    end
    for (g = 0; g < 6; g = g + 1) begin : p
        reg [7:0] w = 8'd0; always @(posedge tclk) w <= own[g] ? tbits[8*g+7:8*g] : {8{slow_s[g]}};
    end endgenerate
    ser_usp u_ser0 (.clk5(tclk5), .clk(tclk), .rst(rs[7]), .on(1'b1), .dead(dead), .bits(p[0].w), .tap(ttap[8:0]), .back(pad[0]), .pad(out0));
    ser_usp u_ser1 (.clk5(tclk5), .clk(tclk), .rst(rs[7]), .on(1'b1), .dead(dead), .bits(p[1].w), .tap(ttap[17:9]), .back(pad[1]), .pad(out1));
    ser_usp u_ser2 (.clk5(tclk5), .clk(tclk), .rst(rs[7]), .on(1'b1), .dead(dead), .bits(p[2].w), .tap(ttap[26:18]), .back(pad[2]), .pad(out2));
    ser_usp u_ser3 (.clk5(tclk5), .clk(tclk), .rst(rs[7]), .on(1'b1), .dead(dead), .bits(p[3].w), .tap(ttap[35:27]), .back(pad[3]), .pad(out3));
    ser_usp u_ser4 (.clk5(tclk5), .clk(tclk), .rst(rs[7]), .on(1'b1), .dead(dead), .bits(p[4].w), .tap(ttap[44:36]), .back(pad[4]), .pad(out4));
    ser_usp u_ser5 (.clk5(tclk5), .clk(tclk), .rst(rs[7]), .on(1'b1), .dead(dead), .bits(p[5].w), .tap(ttap[53:45]), .back(pad[5]), .pad(out5));
    cdc_sync #(.W(6)) u_slow (.clk(tclk), .d(slow), .q(slow_s)); cdc_sync u_lkt (.clk(tclk), .d(lockt), .q(lk));
    timing_core #(.NCH(8), .NOUT(6), .LAG(7)) u_time (.clk5(tclk5), .clk(tclk), .wr_en(t_we && t_a[14:11] == 4'd0), .rd_en(t_re && t_a[14:11] == 4'd0), .addr(t_a[11:0]), .wr_data(t_wd), .rd_data(t_core),
        .in(tin), .bits(tbits), .tap(ttap), .second_s());
    always @(posedge tclk) begin
        if (t_we && t_a == 16'h0800) src <= t_wd[15:0];
        if (t_we && t_a == 16'h0804) own <= t_wd[5:0];
        if (dead_t) own <= 6'd0;
        case (t_a) 16'h0800: tb <= {16'd0, src}; 16'h0804: tb <= {26'd0, own}; 16'h0808: tb <= {31'd0, lk}; 16'h087C: tb <= 32'h4341_5244; default: tb <= {16'hDEAD, t_a}; endcase
        tcore <= t_a[14:11] == 4'd0; t_q <= tcore ? t_core : tb;
    end
    wire [1:0] st_low, st_in; IOBUF u_st [1:0] (.IO({st_sda, st_scl}), .I(2'b00), .T(~st_low), .O(st_in));      // the station oscillator's bus (rev C)
    wire cal, cal_oe; OBUFT u_cal (.I(cal), .T(~cal_oe), .O(cal_on));
    wire mosi_o, mosi_oe, mosi_i; wire [1:0] i2c_low, i2c_in;
    IOBUF u_mosi (.IO(spi_mosi), .I(mosi_o), .T(~mosi_oe), .O(mosi_i));
    assign i2c_in = 2'b11;                                   // clfmc_io speaks to the bus through the kernel: "mux 1-0075 0"
    clfmc_core #(.CLK_KHZ(100000), .MIN_HALF(10)) u_core (.clk(clk), .rstn(rstn), .wr_en(wr_en), .rd_en(rd_en), .rd_done(rd_done), .wr_addr(wr_addr), .rd_addr(rd_addr), .wr_data(wr_data),
        .rd_data(rd_data), .spi_sclk(spi_sclk), .spi_mosi(mosi_o), .spi_mosi_oe(mosi_oe), .cs_strobe(spi_cs_strobe), .spi_mosi_in(mosi_i), .spi_miso(spi_miso), .loop_hold(tx_on),
        .tx_enable(tx_enable), .i2c_low(i2c_low), .i2c_in(i2c_in), .st_low(st_low), .st_in(st_in), .cal_on(cal), .cal_oe(cal_oe), .line(line), .out(slow), .txi(txi), .txq(txq), .ref_clk(ref_clk), .adc_dco(dco),
        .adc_r(adc_r), .adc_f(adc_f));
    reg [26:0] beat = 27'd0; always @(posedge clk) beat <= beat + 27'd1;
    assign led = {beat[26], 5'd0, tx_on, tx_enable};
endmodule
`default_nettype wire
