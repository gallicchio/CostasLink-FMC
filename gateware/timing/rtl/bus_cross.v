// bus_cross.v - AXI4-Lite slave on a clock that never stops, for registers on a clock that may: the station's, which comes in from outside.
// Each access is handed over and waited for. If no answer comes within 2^TO cycles, a read gives DEAD and the address, either is counted as lost, and the bus lives: a bus that waits for
// ever hangs the processor with its Linux. **What was called lost is withdrawn,** so that it is not done when
// the clock comes back (until 2026-12-31 the first write of an outage was). Two narrow cases are left, in which a write reported as lost has been done all the same, once: the clock stopped within some 24 ns after
// the write, or came back within some 0.1 us of the 5 us at which it was given up. So "lost" means "not known to be done": read the register back, or write it again.
// The bus says OK all the same, for an error there may stop Linux; so the register STAT, on the bus's side, counts them, the reads in its upper half and the writes in its lower: read it before and
// after what matters. A write to it clears it.
// On the other side: wr_en or rd_en for one cycle with the address, and rd_data is taken LAT cycles after rd_en.
`default_nettype none
module bus_cross #(parameter AW = 16, TO = 9, LAT = 5, STAT = 16'h7FFC) (
    input  wire          bclk, rstn,
    input  wire [AW-1:0] awaddr, input wire awvalid, output reg awready = 1'b0, input wire [31:0] wdata, input wire wvalid, output reg wready = 1'b0,
    output wire [1:0]    bresp, output reg bvalid = 1'b0, input wire bready,
    input  wire [AW-1:0] araddr, input wire arvalid, output reg arready = 1'b0, output reg [31:0] rdata = 32'd0, output wire [1:0] rresp, output reg rvalid = 1'b0, input wire rready,
    input  wire          clk, output reg wr_en = 1'b0, output reg rd_en = 1'b0, output reg [AW-1:0] addr = {AW{1'b0}}, output reg [31:0] wr_data = 32'd0, input wire [31:0] rd_data
);
    assign bresp = 2'b00;
    assign rresp = 2'b00;
    // ---- the bus's side: a_, d_ and we stand still from the request to its answer, also when the bus has long been told DEAD: the clock may come back and take them
    reg [AW-1:0] a_ = {AW{1'b0}}; reg [31:0] d_ = 32'd0; reg we = 1'b0, wr_ = 1'b0, req = 1'b0, wait_ = 1'b0; reg [TO:0] t = {(TO+1){1'b0}}; reg [AW-1:0] asked = {AW{1'b0}};
    reg here = 1'b0, cancel = 1'b0; reg [15:0] gone = 16'd0, blind = 16'd0;                       // an access to STAT; the request is withdrawn; writes lost, reads lost
    reg  ack = 1'b0; reg [31:0] back = 32'd0; wire ack_s;
    cdc_sync u_ack (.clk(bclk), .d(ack), .q(ack_s));
    wire sw = awaddr == STAT[AW-1:0], sr = araddr == STAT[AW-1:0];
    wire idle = !wait_ && !bvalid && !rvalid && !awready && !arready;
    always @(posedge bclk) begin
        awready <= 1'b0; wready <= 1'b0; arready <= 1'b0;
        if (idle && awvalid && wvalid) begin
            awready <= 1'b1; wready <= 1'b1; wr_ <= 1'b1; wait_ <= 1'b1; here <= sw; t <= {ack_s != req && !sw, {TO{1'b0}}};
            if (ack_s == req && !sw) begin a_ <= awaddr; d_ <= wdata; we <= 1'b1; req <= ~req; cancel <= 1'b0; end
        end else if (idle && arvalid) begin
            arready <= 1'b1; asked <= araddr; wr_ <= 1'b0; wait_ <= 1'b1; here <= sr; t <= {ack_s != req && !sr, {TO{1'b0}}};      // an old request still unanswered: dead at once
            if (ack_s == req && !sr) begin a_ <= araddr; we <= 1'b0; req <= ~req; cancel <= 1'b0; end
        end else if (wait_) begin
            t <= t + 1'b1;
            if (here) begin
                wait_ <= 1'b0; here <= 1'b0; rdata <= {blind, gone};
                if (wr_) begin bvalid <= 1'b1; gone <= 16'd0; blind <= 16'd0; end else rvalid <= 1'b1;
            end else if (t[TO] || (ack_s == req && t[TO-1:0] != 0)) begin
                wait_ <= 1'b0; if (wr_) bvalid <= 1'b1; else rvalid <= 1'b1;
                rdata <= t[TO] ? {16'hDEAD, {(16-AW){1'b0}}, asked} : back;
                if (t[TO]) begin cancel <= 1'b1; if (wr_ && !(&gone)) gone <= gone + 16'd1; if (!wr_ && !(&blind)) blind <= blind + 16'd1; end
            end
        end
        if (bvalid && bready) bvalid <= 1'b0;
        if (rvalid && rready) rvalid <= 1'b0;
        if (!rstn) begin awready <= 1'b0; wready <= 1'b0; arready <= 1'b0; bvalid <= 1'b0; rvalid <= 1'b0; wait_ <= 1'b0; here <= 1'b0; end
    end
    // ---- the registers' side. The request is looked at a cycle later than the word that withdraws it
    wire req_s, cancel_s; reg req_d = 1'b0, req_e = 1'b0; reg [LAT:0] go = {(LAT+1){1'b0}};
    cdc_sync u_req (.clk(clk), .d(req), .q(req_s)); cdc_sync u_can (.clk(clk), .d(cancel), .q(cancel_s));
    always @(posedge clk) begin
        req_d <= req_s; req_e <= req_d; wr_en <= 1'b0; rd_en <= 1'b0; go <= {go[LAT-1:0], 1'b0};
        if (req_d != req_e) begin addr <= a_; wr_data <= d_; wr_en <= we & ~cancel_s; rd_en <= ~we & ~cancel_s; go[0] <= 1'b1; end
        if (go[LAT]) begin back <= rd_data; ack <= req_e; end
    end
endmodule
`default_nettype wire
