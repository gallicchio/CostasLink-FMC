// axil_regs.v - AXI4-Lite slave to a simple register bus. From Quantum-FPGA/Brain-1_Jason/rtl/axil_bridge.v, with time for a read to go through a RAM:
// rd_en pulses with rd_addr valid, rd_data is taken four cycles later, and rd_done pulses then: a register that moves on when it is read must wait for that. Byte strobes are ignored: software writes whole words.
// The answer to a write comes one cycle after the data are taken, as AXI asks. The original gave it in the same cycle, and a master that was always ready for it could miss it
// (found by the master in tb/xsim/ps_wrapper.v; the big simulator's own master had hidden it).
`default_nettype none
module axil_regs #(parameter AW = 16) (
    input  wire          clk, rstn,
    input  wire [AW-1:0] s_axi_awaddr,
    input  wire          s_axi_awvalid,
    output reg           s_axi_awready = 1'b0,
    input  wire [31:0]   s_axi_wdata,
    input  wire          s_axi_wvalid,
    output reg           s_axi_wready = 1'b0,
    output wire [1:0]    s_axi_bresp,
    output reg           s_axi_bvalid = 1'b0,
    input  wire          s_axi_bready,
    input  wire [AW-1:0] s_axi_araddr,
    input  wire          s_axi_arvalid,
    output reg           s_axi_arready = 1'b0,
    output reg  [31:0]   s_axi_rdata = 32'd0,
    output wire [1:0]    s_axi_rresp,
    output reg           s_axi_rvalid = 1'b0,
    input  wire          s_axi_rready,
    output reg           wr_en = 1'b0,
    output reg  [AW-1:0] wr_addr = {AW{1'b0}},
    output reg  [31:0]   wr_data = 32'd0,
    output reg           rd_en = 1'b0,
    output reg           rd_done = 1'b0,
    output reg  [AW-1:0] rd_addr = {AW{1'b0}},
    input  wire [31:0]   rd_data
);
    assign s_axi_bresp = 2'b00;
    assign s_axi_rresp = 2'b00;
    reg [3:0] rw = 4'd0;
    always @(posedge clk) begin
        s_axi_awready <= 1'b0; s_axi_wready <= 1'b0; s_axi_arready <= 1'b0; wr_en <= 1'b0; rd_en <= 1'b0;
        rw <= {rw[2:0], rd_en}; rd_done <= rw[3];
        if (s_axi_awvalid && s_axi_wvalid && !s_axi_bvalid && !s_axi_awready) begin
            s_axi_awready <= 1'b1; s_axi_wready <= 1'b1;
            wr_en <= 1'b1; wr_addr <= s_axi_awaddr; wr_data <= s_axi_wdata;
        end
        if (s_axi_awready) s_axi_bvalid <= 1'b1;                 // this edge took the address and the data
        else if (s_axi_bready) s_axi_bvalid <= 1'b0;
        if (s_axi_arvalid && !s_axi_rvalid && !rd_en && rw == 4'd0 && !s_axi_arready) begin
            s_axi_arready <= 1'b1; rd_en <= 1'b1; rd_addr <= s_axi_araddr;
        end
        if (rw[3]) begin s_axi_rdata <= rd_data; s_axi_rvalid <= 1'b1; end
        if (s_axi_rvalid && s_axi_rready) s_axi_rvalid <= 1'b0;
        if (!rstn) begin
            s_axi_awready <= 1'b0; s_axi_wready <= 1'b0; s_axi_bvalid <= 1'b0; s_axi_arready <= 1'b0; s_axi_rvalid <= 1'b0;
            wr_en <= 1'b0; rd_en <= 1'b0; rw <= 4'd0;
        end
    end
endmodule
`default_nettype wire
