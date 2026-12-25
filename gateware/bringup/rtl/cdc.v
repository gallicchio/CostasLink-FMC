// Taken unchanged from the bench-tested Quantum-FPGA/Brain-1_Jason/rtl/cdc.v (2026-11), by the same author.
// cdc.v - small clock-domain-crossing helpers used throughout the design.
//
// The design has four unrelated clock domains (PS FCLK, TXUSRCLK, and one
// recovered RXUSRCLK per lane), so every signal that crosses goes through one
// of these three blocks. The XDC declares the domains asynchronous.
`default_nettype none

// Two-flop synchronizer for quasi-static levels.
module cdc_sync #(
    parameter W = 1
) (
    input  wire         clk,
    input  wire [W-1:0] d,
    output wire [W-1:0] q
);
    (* ASYNC_REG = "TRUE" *) reg [W-1:0] s1 = {W{1'b0}};
    (* ASYNC_REG = "TRUE" *) reg [W-1:0] s2 = {W{1'b0}};
    always @(posedge clk) begin
        s1 <= d;
        s2 <= s1;
    end
    assign q = s2;
endmodule

// Single-cycle pulse from one domain to another (toggle + edge detect).
// Pulses must be spaced by more than a few cycles of the slower clock.
module cdc_pulse (
    input  wire src_clk,
    input  wire src_pulse,
    input  wire dst_clk,
    output reg  dst_pulse = 1'b0
);
    reg  tog = 1'b0;
    wire tog_s;
    reg  tog_d = 1'b0;
    always @(posedge src_clk) if (src_pulse) tog <= ~tog;
    cdc_sync u_sync (.clk(dst_clk), .d(tog), .q(tog_s));
    always @(posedge dst_clk) begin
        tog_d     <= tog_s;
        dst_pulse <= tog_s ^ tog_d;
    end
endmodule

// Coherent multi-bit transfer of a free-running bus (counters, status words)
// from src_clk to dst_clk. dst repeatedly requests a snapshot; src copies the
// bus into a holding register and acknowledges; dst then copies the (now
// stable) holding register. All bits of dst_q come from the same src cycle.
module cdc_snapshot #(
    parameter W = 32
) (
    input  wire         src_clk,
    input  wire [W-1:0] src_d,
    input  wire         dst_clk,
    output reg  [W-1:0] dst_q = {W{1'b0}}
);
    reg          req = 1'b0;
    reg          ack = 1'b0;
    reg  [W-1:0] hold = {W{1'b0}};
    wire         req_s, ack_s;
    reg          req_d = 1'b0, ack_d = 1'b0;
    (* max_fanout = 64 *) reg cap = 1'b0;   // drives every bit of hold
    reg  [11:0]  wdog = 12'hFF0; // starts the first request; re-issues it if src_clk was stopped

    cdc_sync u_req (.clk(src_clk), .d(req), .q(req_s));
    always @(posedge src_clk) begin
        req_d <= req_s;
        cap   <= req_s ^ req_d;
        if (cap) begin
            hold <= src_d;
            ack  <= ~ack;
        end
    end

    cdc_sync u_ack (.clk(dst_clk), .d(ack), .q(ack_s));
    always @(posedge dst_clk) begin
        ack_d <= ack_s;
        wdog  <= wdog + 12'd1;
        if (ack_s ^ ack_d) begin
            dst_q <= hold;
            req   <= ~req;
            wdog  <= 12'd0;
        end else if (&wdog) begin
            req   <= ~req;
        end
    end
endmodule
`default_nettype wire
