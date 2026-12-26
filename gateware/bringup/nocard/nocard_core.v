// nocard_core.v - the bus slave, clfmc_core.v as every carrier has it, and the stand-in for the card (card_emu.v). No vendor parts: the simulator runs this file too.
`default_nettype none
module nocard_core #(parameter CLK_KHZ = 100000, MS = CLK_KHZ, GATE_LOG2 = 20) (
    input  wire        clk, rstn,
    input  wire [15:0] awaddr, input wire awvalid, output wire awready, input wire [31:0] wdata, input wire wvalid, output wire wready,
    output wire [1:0]  bresp, output wire bvalid, input wire bready,
    input  wire [15:0] araddr, input wire arvalid, output wire arready, output wire [31:0] rdata, output wire [1:0] rresp, output wire rvalid, input wire rready,
    input  wire        ref_clk, dco, output wire dco_stop, tx_enable
);
    wire wr_en, rd_en, rd_done; wire [15:0] wr_addr, rd_addr; wire [31:0] wr_data, rd_core, rd_emu;
    reg [31:0] emu_q = 32'd0; always @(posedge clk) emu_q <= rd_emu;
    axil_regs u_bus (.clk(clk), .rstn(rstn), .s_axi_awaddr(awaddr), .s_axi_awvalid(awvalid), .s_axi_awready(awready), .s_axi_wdata(wdata), .s_axi_wvalid(wvalid), .s_axi_wready(wready),
        .s_axi_bresp(bresp), .s_axi_bvalid(bvalid), .s_axi_bready(bready), .s_axi_araddr(araddr), .s_axi_arvalid(arvalid), .s_axi_arready(arready), .s_axi_rdata(rdata), .s_axi_rresp(rresp),
        .s_axi_rvalid(rvalid), .s_axi_rready(rready), .wr_en(wr_en), .wr_addr(wr_addr), .wr_data(wr_data), .rd_en(rd_en), .rd_addr(rd_addr), .rd_data(rd_addr[15:12] == 4'd1 ? emu_q : rd_core), .rd_done(rd_done));
    wire sclk, mosi, oe, strobe, mosi_in, miso, hold; wire [1:0] i2c_low; wire [15:0] line; wire [5:0] out; wire [3:0] txi, txq; wire [7:0] adc_r, adc_f;
    clfmc_core #(.CLK_KHZ(CLK_KHZ), .MS(MS), .GATE_LOG2(GATE_LOG2)) u_core (.clk(clk), .rstn(rstn), .wr_en(wr_en), .rd_en(rd_en), .rd_done(rd_done), .wr_addr(wr_addr), .rd_addr(rd_addr),
        .wr_data(wr_data), .rd_data(rd_core), .spi_sclk(sclk), .spi_mosi(mosi), .spi_mosi_oe(oe), .cs_strobe(strobe), .spi_mosi_in(mosi_in), .spi_miso(miso),
        .loop_hold(hold), .tx_enable(tx_enable), .i2c_low(i2c_low), .i2c_in(~i2c_low), .line(line), .out(out), .txi(txi), .txq(txq), .ref_clk(ref_clk), .adc_dco(dco), .adc_r(adc_r), .adc_f(adc_f));
    card_emu u_card (.clk(clk), .rstn(rstn), .wr_en(wr_en), .wr_addr(wr_addr), .rd_addr(rd_addr), .wr_data(wr_data), .rd_data(rd_emu), .sclk(sclk), .mosi(mosi), .mosi_oe(oe), .strobe(strobe),
        .tx_enable(tx_enable), .miso(miso), .mosi_in(mosi_in), .out(out), .txi(txi), .txq(txq), .line(line), .dco_stop(dco_stop), .dco(dco), .adc_r(adc_r), .adc_f(adc_f));
endmodule
`default_nettype wire
