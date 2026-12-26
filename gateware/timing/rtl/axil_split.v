// axil_split.v - one AXI4-Lite master, two slaves; address bit SEL chooses. One read and one write at a time: the next is held back until the answer to the last has been taken.
`default_nettype none
module axil_split #(parameter SEL = 15) (
    input  wire clk, rstn, input wire [31:0] awaddr, araddr, input wire awvalid, wvalid, bready, arvalid, rready, output wire awready, wready, bvalid, arready, rvalid, output wire [31:0] rdata,
    output wire [1:0] s_awvalid, s_wvalid, s_bready, s_arvalid, s_rready, input wire [1:0] s_awready, s_wready, s_bvalid, s_arready, s_rvalid, input wire [31:0] rdata0, rdata1
);
    reg wb = 1'b0, rb = 1'b0, ws = 1'b0, rs = 1'b0; wire aw = awaddr[SEL], ar = araddr[SEL];          // busy, and with which
    assign s_awvalid = (awvalid && !wb) ? 2'd1 << aw : 2'd0, s_wvalid = (wvalid && awvalid && !wb) ? 2'd1 << aw : 2'd0, s_arvalid = (arvalid && !rb) ? 2'd1 << ar : 2'd0;
    assign awready = !wb && s_awready[aw], wready = !wb && s_wready[aw], arready = !rb && s_arready[ar];
    assign bvalid = wb && s_bvalid[ws], rvalid = rb && s_rvalid[rs], rdata = rs ? rdata1 : rdata0;
    assign s_bready = (wb && bready) ? 2'd1 << ws : 2'd0, s_rready = (rb && rready) ? 2'd1 << rs : 2'd0;
    always @(posedge clk) begin
        if (awvalid && awready) begin wb <= 1'b1; ws <= aw; end else if (bvalid && bready) wb <= 1'b0;   // both slaves here take the address and the data together
        if (arvalid && arready) begin rb <= 1'b1; rs <= ar; end else if (rvalid && rready) rb <= 1'b0;
        if (!rstn) begin wb <= 1'b0; rb <= 1'b0; end
    end
endmodule
`default_nettype wire
