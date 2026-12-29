// fast_answer.v - the clockless answer inside the bring-up core: the eight comparators through a table that the program fills, on to the eight transmit pairs.
//
// The table and the settling delay are the link's own (gateware/fastpath/answers.v and settle.v). At rest `ov` puts the program's standing pattern on the pairs,
// through the same last gate, so nothing is added to the answer's way and the rest of the core works as before. The answers go out only while TX_ENABLE does:
// when the watchdog runs out, the pattern is back.
//
// What it is there for first: the card times itself. TX OUT goes back into the receiver, the table answers "high" with "low" and "low" with "high", and the loop rings.
// Half its period is the turnaround and the way from TX to RX (sim/concept/ring.py: right to 2 ps). The counter below counts one line's rises for that.
//
// Registers (clfmc_core.v has the others):
//   100 rw  0 the table answers, 1 plain: the table at every moment, no settling; 31..8 where the settling chain begins, one bit: bit 31 one gate, bit 8 twenty-four
//   104 w   a table's entry: 7..0 the comparators' pattern, {QW4..QW1, IW4..IW1}; 15..8 the answer, {TXQ, TXI}.   r: the lines and the answer at this moment, as in a write
//   108 rw  which line is counted, as at 054
//   10C r   its rises in the last gate of 2^GATE_LOG2 cycles                    110 r  gates passed since the last write to 108, up to 15; 11..8 GATE_LOG2
`default_nettype none
module fast_answer #(parameter SEVEN = 0, GATE_LOG2 = 14, N = 24) (
    input  wire        clk, rstn, allow,
    input  wire        w,
    input  wire [15:0] wa,
    input  wire [31:0] wd,
    input  wire [15:0] line,
    input  wire [7:0]  pat,
    output wire [7:0]  tx,
    output wire [31:0] ctl, now, sel, count, gates
);
    reg  on = 1'b0, plain = 1'b1, we = 1'b0; reg [N-1:0] start = 1; reg [3:0] pick = 4'd0; reg [15:0] ent = 16'd0;
    // what the last gate gets: registers, so that no two gates of a decision race on the pairs
    (* dont_touch = "true" *) reg [7:0] base = 8'h33, ov = 8'hFF;
    wire [7:0] d, idle; wire go;
    always @(posedge clk) begin
        we <= w && wa == 16'h104;
        if (w && wa == 16'h104) ent <= wd[15:0];
        if (w && wa == 16'h100) {start, plain, on} <= {wd[31 -: N], wd[1:0]};
        if (w && wa == 16'h108) pick <= wd[3:0];
        if (!allow || !rstn) on <= 1'b0;                 // forgotten, not paused: the program has to ask again
        base <= on ? idle : pat;
        ov   <= {8{~on}};
    end
    answers #(.W(8), .AT_REST(8'h33), .SEVEN(SEVEN)) u_table (.wclk(clk), .we(we), .wa(ent[7:0]), .wd(ent[15:8]), .w(line[7:0]), .d(d), .base(idle));
    settle #(.N(N), .W(8)) u_settle (.i_lo(line[1]), .i_hi(line[2]), .q_lo(line[5]), .q_hi(line[6]), .start(start), .plain(plain), .ring(1'b0), .d(d), .base(base), .ov(ov), .y(tx), .go(go));
    // ---- how often a line rises: up to some 300 MHz, where the sixteen counters of the core lose edges at 50
    (* dont_touch = "true" *) wire picked;
    assign picked = line[pick];
    freq_counter #(.GATE_LOG2(GATE_LOG2)) u_n (.ref_clk(clk), .meas_clk(picked), .count(count));
    reg [GATE_LOG2-1:0] g = 0; reg [3:0] n = 4'd0;
    always @(posedge clk) begin
        g <= g + 1'b1;
        if (w && (wa == 16'h108 || wa == 16'h100)) n <= 4'd0;
        else if (&g && n != 4'd15) n <= n + 4'd1;
    end
    reg [15:0] l0 = 16'd0, l1 = 16'd0;
    always @(posedge clk) begin l0 <= {tx, line[7:0]}; l1 <= l0; end
    localparam [3:0] GL = GATE_LOG2;
    assign ctl = {start, {30 - N{1'b0}}, plain, on}, sel = {28'd0, pick}, gates = {20'd0, GL, 4'd0, n}, now = {16'd0, l1};
endmodule
`default_nettype wire
