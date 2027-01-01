// stamps.v - from pictures to times. Each input's count becomes a time in seconds, ticks of 8 ns and parts of 2^-18 of a tick (0.0305 ps), and waits in a small queue of its own; one after
// another they go to the common memory, which fills up and then stops, so that what is in it has no gap; `lost` counts every stamp that came too fast for the small queues
// (to 65535). `flush` empties the memory and the small queues, and holds them empty for 32 ticks, until what was on its way through the tables has come out: no stamp of an edge from before it comes after it.
`default_nettype none
module stamps #(parameter NCH = 4, NC = 112, PER = 4, DEEP = 12, TICKS = 125_000_000) (
    input  wire clk5, clk, input wire [NCH-1:0] in, en, input wire [31:0] sec, input wire [26:0] tick,
    input  wire [NCH-1:0] cal, input wire [4:0] log2n, output wire [NCH-1:0] busy, input wire [15:0] look, output reg [31:0] seen = 32'd0, output reg [7:0] runs = 8'd0,
    input  wire flush, pop, output wire [DEEP:0] have, output reg full = 1'b0, output reg [95:0] out = 96'd0, output reg [15:0] lost = 16'd0
);
    // The clock edge that sets v is number m; the tick number that `tick` shows just before that edge began at edge m-1. The picture was taken `back` periods before edge m-3. Four more
    // cycles go by in the table, one in the subtraction: the constant below puts them together. The testbench holds it against the true time of the edge.
    localparam LATE = 27'd6;
    reg [26:0] t0 = 27'd0; reg [31:0] s0 = 32'd0;                                // the time LATE + 1 ticks ago
    always @(posedge clk) begin
        if (tick >= LATE) begin t0 <= tick - LATE; s0 <= sec; end else begin t0 <= tick + TICKS[26:0] - LATE; s0 <= sec - 32'd1; end
    end
    reg [4:0] hold = 5'd0; reg hush = 1'b0; always @(posedge clk) begin hold <= flush ? 5'd31 : hold - {4'd0, hold != 5'd0}; hush <= flush || hold != 5'd0; end
    wire [NCH-1:0] ne; wire [90:0] word [0:NCH-1]; reg [NCH-1:0] take = {NCH{1'b0}}; wire [31:0] seen_ [0:NCH-1]; wire [7:0] runs_ [0:NCH-1]; wire [NCH-1:0] miss;
    genvar g;
    generate for (g = 0; g < NCH; g = g + 1) begin : ch
        wire v, vo; wire [9:0] code, codeo; wire [1:0] back, backo; wire [16:0] frac;
        tdc_chan #(.NC(NC), .PER(PER), .SEED(g + 1)) u_t (.clk5(clk5), .clk(clk), .in(in[g]), .en(en[g]), .v(v), .code(code), .back(back));
        tdc_cal #(.N(NC*PER)) u_c (.clk(clk), .v(v), .code(code), .back(back), .start(cal[g]), .log2n(log2n), .busy(busy[g]), .runs(runs_[g]), .vo(vo), .codeo(codeo), .backo(backo),
            .frac(frac), .look(look[10:0]), .seen(seen_[g]));
        // time = t0 ticks - back periods - frac
        reg r1 = 1'b0, r2 = 1'b0; reg [18:0] off = 19'd0; reg [26:0] t1 = 27'd0, t2 = 27'd0; reg [31:0] s1 = 32'd0, s2 = 32'd0; reg [9:0] c1 = 10'd0, c2 = 10'd0; reg [17:0] sub = 18'd0;
        wire [2:0] down = {1'b0, off[18]} + {2'b00, off[17:0] != 18'd0};
        always @(posedge clk) begin
            r1 <= vo; off <= {1'b0, backo, 16'd0} + {2'b00, frac}; t1 <= t0; s1 <= s0; c1 <= codeo;
            r2 <= r1; sub <= 18'd0 - off[17:0]; c2 <= c1;
            if (t1 >= {24'd0, down}) begin t2 <= t1 - {24'd0, down}; s2 <= s1; end else begin t2 <= t1 + TICKS[26:0] - {24'd0, down}; s2 <= s1 - 32'd1; end
        end
        // 16 places
        reg [86:0] q [0:15]; reg [4:0] wp = 5'd0, rp = 5'd0; wire is_full = wp[3:0] == rp[3:0] && wp[4] != rp[4]; reg [86:0] o = 87'd0;
        always @(posedge clk) begin
            if (r2 && !is_full) begin q[wp[3:0]] <= {c2, s2, t2, sub}; wp <= wp + 5'd1; end
            o <= q[rp[3:0]];
            if (take[g]) rp <= rp + 5'd1;
            if (flush || hush) begin wp <= 5'd0; rp <= 5'd0; end
        end
        assign ne[g] = wp != rp; assign word[g] = {4'd0, o}; assign miss[g] = r2 && is_full;
    end endgenerate
    // ---- one after another into the memory: choose, wait for the queue's register, write
    localparam CW = NCH > 8 ? 4 : NCH > 4 ? 3 : NCH > 2 ? 2 : 1;
    reg [CW-1:0] who = {CW{1'b0}}; reg [1:0] st = 2'd0;
    reg [95:0] mem [0:(1<<DEEP)-1]; reg [DEEP:0] wr = {(DEEP+1){1'b0}}, rdp = {(DEEP+1){1'b0}}; reg we = 1'b0; reg [95:0] wd = 96'd0; reg [95:0] mq = 96'd0; integer i;
    reg [NCH-1:0] miss_q = {NCH{1'b0}}; reg [4:0] nm = 5'd0; reg [4:0] sum; always @* begin sum = 5'd0; for (i = 0; i < NCH; i = i + 1) sum = sum + {4'd0, miss_q[i]}; end
    wire [16:0] more = {1'b0, lost} + {12'd0, nm};
    assign have = wr - rdp;
    always @(posedge clk) begin
        take <= {NCH{1'b0}}; we <= 1'b0;
        case (st)
            2'd0: if (ne[who]) st <= 2'd1; else who <= (who == NCH-1) ? {CW{1'b0}} : who + 1'b1;
            2'd1: begin take[who] <= 1'b1; st <= 2'd2; end                       // o has the word of rp by now
            2'd2: begin we <= !full; wd <= {word[who][86:77], {(6-CW){1'b0}}, who, 3'd0, word[who][76:0]}; st <= 2'd3; end
            2'd3: begin who <= (who == NCH-1) ? {CW{1'b0}} : who + 1'b1; st <= 2'd0; end
        endcase
        if (we && !full) begin mem[wr[DEEP-1:0]] <= wd; wr <= wr + 1'b1; if (have == (1 << DEEP) - 2) full <= 1'b1; end
        mq <= mem[rdp[DEEP-1:0]]; out <= mq;
        if (pop && have != 0) rdp <= rdp + 1'b1;
        miss_q <= miss; nm <= sum; lost <= more[16] ? 16'hFFFF : more[15:0];
        if (flush || hush) begin wr <= 0; rdp <= 0; full <= 1'b0; lost <= 16'd0; we <= 1'b0; miss_q <= {NCH{1'b0}}; nm <= 5'd0; st <= 2'd0; take <= {NCH{1'b0}}; end
        seen <= seen_[look[11+:CW]]; runs <= runs_[look[11+:CW]];
    end
endmodule
`default_nettype wire
