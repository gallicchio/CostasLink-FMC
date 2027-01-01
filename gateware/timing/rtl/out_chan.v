// out_chan.v - one timed output: eight bits of 1 ns every tick for a serializer of 1 Gb/s, and a setting for the fine delay behind it. No vendor parts.
//   mode 0  low                       1  a square wave from a counter: `period` ns, `high` ns of it high, its phase set anew at every second's start (10 MHz, 1 PPS, ...)
//        2  IRIG-B (`irig`)           3  the same eight bits every tick, bit 0 first (125 MHz: 0F; 250 MHz: 33)
//        4  single edges, each at its own time, from a queue of 16. Two edges need 200 ns between them: the fine delay takes large steps only while the output stands still.
//           **No pulse stays high:** a rise whose time has gone by is dropped, a fall whose time has gone by is made at once (until 2026-12-31 it was dropped too, and the output stood
//           high until the next edge: after a pulse shorter than 200 ns, or a clock set forward over the fall). A rise is taken only while the queue has a place left for its fall.
//           `late` counts all three: dropped, made at once, and refused. What is left: a clock set back during a pulse keeps it high until the fall's time has come again.
// Every mode has the same delay: an edge asked for at tick 0, bit 0 leaves where a square wave with first = 0 rises, and the IRIG code's second too.
// A square wave's period must divide a second (else its phase jumps once a second), and is 8 ns or more.
`default_nettype none
module out_chan (
    input  wire clk, start_a, irig, input wire [31:0] sec_a, input wire [26:0] tick_a,
    input  wire [2:0] mode, input wire inv, input wire [29:0] period, high, first,             // first: the place in its period of the second's first bit
    input  wire [7:0] same, input wire [8:0] fine,
    input  wire push, input wire [71:0] ev,                                                     // {level, fine[8:0], bit[2:0], second[31:0], tick[26:0]}
    input  wire flush, output wire [4:0] waiting, output wire armed, output reg [15:0] late = 16'd0, sent = 16'd0,
    output reg  [7:0] bits = 8'd0, output reg [8:0] tap = 9'd0
);
    integer i;
    // The numbers are the cycles after the one in which tick_a names the tick.
    // ---- the square wave. pos: the place of this tick's bit 0
    reg [30:0] pos = 31'd0; reg signed [31:0] dh = 32'sd0, de = 32'sd0; reg [3:0] nh = 4'd0, ne = 4'd8, hs = 4'd0; reg [7:0] sq = 8'd0;
    wire [30:0] nx = pos + 31'd8;
    always @(posedge clk) begin
        if (start_a) pos <= {1'b0, first}; else pos <= (nx >= {1'b0, period}) ? nx - {1'b0, period} : nx;                                         // 1
        dh <= $signed({2'b00, high}) - $signed({1'b0, pos}); de <= $signed({2'b00, period}) - $signed({1'b0, pos});                               // 2: bits to the fall and to the period's end
        nh <= (dh <= 0) ? 4'd0 : (dh >= 8) ? 4'd8 : dh[3:0]; ne <= (de >= 8) ? 4'd8 : de[3:0]; hs <= (high >= 8) ? 4'd8 : high[3:0];              // 3
        for (i = 0; i < 8; i = i + 1) sq[i] <= (i < ne) ? (i < nh) : (i - ne < hs);                                                               // 4
    end
    // ---- the queue of single edges: 9 ticks for the last one to leave, then the next one's fine delay, 9 ticks for that to settle, then armed
    localparam GUARD = 2'd0, LOAD = 2'd1, SETTLE = 2'd2, ARMED = 2'd3;
    reg [1:0] st = GUARD; reg [3:0] g = 4'd9;
    reg [71:0] q [0:15]; reg [4:0] wp = 5'd0, rp = 5'd0; reg [71:0] o = 72'd0;
    assign waiting = wp - rp, armed = st == SETTLE || st == ARMED;
    wire room = waiting < 5'd15 || (waiting == 5'd15 && !ev[71]), refuse = push && !room; reg gone = 1'b0;                                          // gone: an edge's time had gone by
    wire o_lev = o[71]; wire [8:0] o_fine = o[70:62]; wire [2:0] o_bit = o[61:59]; wire [31:0] o_sec = o[58:27]; wire [26:0] o_tick = o[26:0];
    wire signed [31:0] ds = sec_a - o_sec;
    reg eqs = 1'b0, eqt = 1'b0, after_s = 1'b0, after_t = 1'b0, now_ = 1'b0, nl = 1'b0, lev = 1'b0; reg [2:0] nb = 3'd0; reg [7:0] eb = 8'd0, eb1 = 8'd0;
    always @(posedge clk) begin
        eqs <= ds == 0; eqt <= tick_a == o_tick; after_s <= ds > 0; after_t <= tick_a > o_tick;                                                   // 1
        now_ <= 1'b0; gone <= 1'b0; late <= late + {15'd0, gone} + {15'd0, refuse};
        if (push && room) begin q[wp[3:0]] <= ev; wp <= wp + 5'd1; end
        case (st)
            GUARD: if (g == 4'd0) st <= LOAD; else g <= g - 4'd1;
            LOAD: if (wp != rp && !push) begin o <= q[rp[3:0]]; rp <= rp + 5'd1; g <= 4'd9; st <= SETTLE; end
            SETTLE: if (g == 4'd0) st <= ARMED; else g <= g - 4'd1;
            ARMED: begin
                g <= 4'd9;
                if (eqs && eqt) begin now_ <= 1'b1; nb <= o_bit; nl <= o_lev; sent <= sent + 16'd1; st <= GUARD; end                              // 2
                else if (after_s || (eqs && after_t)) begin
                    gone <= 1'b1;
                    if (lev && !o_lev) begin now_ <= 1'b1; nb <= 3'd0; nl <= 1'b0; st <= GUARD; end else st <= LOAD;
                end
            end
        endcase
        for (i = 0; i < 8; i = i + 1) eb[i] <= (now_ && i >= nb) ? nl : lev;                                                                      // 3
        eb1 <= eb;                                                                                                                                // 4
        if (now_) lev <= nl;
        if (mode != 3'd4) begin lev <= 1'b0; now_ <= 1'b0; end
        if (flush) begin wp <= 5'd0; rp <= 5'd0; st <= GUARD; g <= 4'd9; late <= 16'd0; sent <= 16'd0; lev <= 1'b0;
            now_ <= 1'b0; gone <= 1'b0; eb <= 8'd0; eb1 <= 8'd0; end          // and the edge that is leaving at this very tick: until 2026-12-31 a rise caught so stood high for good
    end
    reg [1:0] ir = 2'd0; reg [7:0] x;                                                                                                             // irig comes in cycle 2
    always @* case (mode) 3'd1: x = sq; 3'd2: x = {8{ir[1]}}; 3'd3: x = same; 3'd4: x = eb1; default: x = 8'h00; endcase
    always @(posedge clk) begin
        ir <= {ir[0], irig};
        bits <= x ^ {8{inv}};                                                                                                                     // 5
        tap <= (mode != 3'd4) ? fine : (st == SETTLE) ? o_fine : tap;
    end
endmodule
`default_nettype wire
