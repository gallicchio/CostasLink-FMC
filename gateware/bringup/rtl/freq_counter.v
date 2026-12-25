// Taken unchanged from the bench-tested Quantum-FPGA/Brain-1_Jason/rtl/freq_counter.v (2026-11), by the same author.
// freq_counter.v - measure an unknown clock against a reference clock.
//
// Every 2^GATE_LOG2 cycles of ref_clk the free-running counter in the
// meas_clk domain is snapshotted; `count` is the number of meas_clk cycles in
// the last gate, so  f_meas = count * f_ref / 2^GATE_LOG2.
// If meas_clk is not running, count reads 0.
`default_nettype none
module freq_counter #(
    parameter GATE_LOG2 = 26
) (
    input  wire        ref_clk,
    input  wire        meas_clk,
    output reg  [31:0] count = 32'd0
);
    // measured domain
    reg  [31:0] cnt = 32'd0;
    reg  [31:0] hold = 32'd0;
    reg         ack = 1'b0;
    wire        req_s;
    reg         req_d = 1'b0;

    // reference domain
    reg  [GATE_LOG2-1:0] gate = {GATE_LOG2{1'b0}};
    reg         req = 1'b0;
    wire        ack_s;
    reg         ack_d = 1'b0;
    reg  [31:0] prev = 32'd0;
    reg         seen = 1'b0;

    always @(posedge meas_clk) begin
        cnt   <= cnt + 32'd1;
        req_d <= req_s;
        if (req_s ^ req_d) begin
            hold <= cnt;
            ack  <= ~ack;
        end
    end
    cdc_sync u_req (.clk(meas_clk), .d(req), .q(req_s));
    cdc_sync u_ack (.clk(ref_clk),  .d(ack), .q(ack_s));

    always @(posedge ref_clk) begin
        gate  <= gate + 1'b1;
        ack_d <= ack_s;
        if (&gate) begin
            req  <= ~req;
            seen <= 1'b0;
            if (!seen) count <= 32'd0;      // no answer during the last gate
        end
        if (ack_s ^ ack_d) begin
            count <= hold - prev;
            prev  <= hold;
            seen  <= 1'b1;
        end
    end
endmodule
`default_nettype wire
