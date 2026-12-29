// sim_top.v - what the simulator runs: the bus slave and the core, as every carrier's top has them, with short milliseconds and a short clock gate
`default_nettype none
module sim_top #(parameter MS = 2000, GATE_LOG2 = 16) (
    input  wire        clk, rstn,
    input  wire [15:0] awaddr, input wire awvalid, output wire awready, input wire [31:0] wdata, input wire wvalid, output wire wready,
    output wire [1:0]  bresp, output wire bvalid, input wire bready,
    input  wire [15:0] araddr, input wire arvalid, output wire arready, output wire [31:0] rdata, output wire [1:0] rresp, output wire rvalid, input wire rready,
    output wire        spi_sclk, spi_mosi, spi_mosi_oe, cs_strobe, input wire spi_mosi_in, spi_miso,
    output wire        tx_on, tx_enable, output wire [1:0] i2c_low, input wire [1:0] i2c_in, output wire [1:0] st_low, input wire [1:0] st_in, output wire cal_on, cal_oe,
    input  wire [15:0] line, output wire [5:0] out, output wire [3:0] txi, txq,
    input  wire        ref_clk, adc_dco, input wire [7:0] adc_r, adc_f,
    output wire [4:0]  fast_gates,             // the settling chain's gates in the answers' way, 0: none
    output wire        fast_on                 // the clockless answers go out: the board's model then keeps time finer than the clock
);
    assign fast_on = u_core.fa.u.on;
    integer k; reg [4:0] g; always @* begin g = 0; for (k = 0; k < 24; k = k + 1) if (u_core.fa.u.start[k]) g = 24 - k; end
    assign fast_gates = u_core.fa.u.plain ? 5'd0 : g;
    wire wr_en, rd_en, rd_done; wire [15:0] wr_addr, rd_addr; wire [31:0] wr_data, rd_data;
    axil_regs u_bus (.clk(clk), .rstn(rstn), .s_axi_awaddr(awaddr), .s_axi_awvalid(awvalid), .s_axi_awready(awready), .s_axi_wdata(wdata), .s_axi_wvalid(wvalid), .s_axi_wready(wready),
        .s_axi_bresp(bresp), .s_axi_bvalid(bvalid), .s_axi_bready(bready), .s_axi_araddr(araddr), .s_axi_arvalid(arvalid), .s_axi_arready(arready), .s_axi_rdata(rdata), .s_axi_rresp(rresp),
        .s_axi_rvalid(rvalid), .s_axi_rready(rready), .wr_en(wr_en), .wr_addr(wr_addr), .wr_data(wr_data), .rd_en(rd_en), .rd_addr(rd_addr), .rd_data(rd_data), .rd_done(rd_done));
    clfmc_core #(.CLK_KHZ(100000), .MS(MS), .GATE_LOG2(GATE_LOG2), .FAST(1)) u_core (.clk(clk), .rstn(rstn), .wr_en(wr_en), .rd_en(rd_en), .rd_done(rd_done), .wr_addr(wr_addr), .rd_addr(rd_addr),
        .wr_data(wr_data), .rd_data(rd_data), .spi_sclk(spi_sclk), .spi_mosi(spi_mosi), .spi_mosi_oe(spi_mosi_oe), .cs_strobe(cs_strobe), .spi_mosi_in(spi_mosi_in), .spi_miso(spi_miso),
        .loop_hold(tx_on), .tx_enable(tx_enable), .i2c_low(i2c_low), .i2c_in(i2c_in), .st_low(st_low), .st_in(st_in), .cal_on(cal_on), .cal_oe(cal_oe), .line(line), .out(out), .txi(txi), .txq(txq), .ref_clk(ref_clk), .adc_dco(adc_dco), .adc_r(adc_r), .adc_f(adc_f));
endmodule
`default_nettype wire
