// timing_core.v - the station's time: stamps of the inputs, timed outputs, IRIG-B both ways, and their registers. No vendor parts but the delay line (tdc_line.v). The clocks, the serializers and the
// fine delays are the top's. Every register is in the domain of clk (125 MHz, the station's); bus_cross.v brings the processor there.
//
//  000 "TIME"   004 date   008 scratch   00C {NCH, NOUT, taps[11:0], LAG}          010 [NCH-1:0] calibrating, [31] stamp memory full (stopped)
//  020 second, 024 tick to set   028 write 1: set, 2: slip by [02C] ticks (signed), 4: keep the time now   030, 034 the time kept (as stamps have it)
//  040 inputs on   044 write: bit k begins the calibration of input k   048 log2 of the edges it takes   04C what to look at: {input, table or histogram, count[9:0]}   050 the look   054 tables made
//  060 stamps waiting   064 stamps lost   068, 06C, 070 the oldest stamp: {tick[13:0], sub[17:0]}, {second[18:0], tick[26:14]}, {count[9:0], input[5:0], 000, second[31:19]}; reading 070 moves on   074 write: empties it
//  100 + 40 k, output k: 00 {inv [8], mode [2:0]}   04 period ns   08 high ns   0C first   10 fine delay   14 the eight bits of mode 3   20 second, 24 tick   28 write {level [16], fine [12:4], bit [2:0]}: the edge
//                        goes into the queue   2C write: empties the queue; read {armed [5], waiting [4:0]}   30 {late, sent}
//  300 IRIG out: {on}   304 {hh, mm, ss} in decimal digits [22:0]   308 {leap [31], yy [23:16], ddd [9:0]}   30C second of the day   310 the second it belongs to   314 control bits   318 write: load   31C {lost, waiting, running}
//  340 IRIG in: {inv [8], input [3:0]}   344..350 the frame's places 0..99   354 second   358 tick   35C {locked [31], errors [27:16], frames [15:0]}
`default_nettype none
module timing_core #(parameter NCH = 4, NOUT = 2, NC = 112, PER = 4, TICKS = 125_000_000, MS = 125_000, LAG = 6, DEEP = 12, SETTLE = 63) (
    input  wire clk5, clk, input wire wr_en, rd_en, input wire [11:0] addr, input wire [31:0] wr_data, output reg [31:0] rd_data = 32'd0,
    input  wire [NCH-1:0] in, output wire [8*NOUT-1:0] bits, output wire [9*NOUT-1:0] tap, output wire second_s
);
    integer i;
    reg [31:0] scratch = 32'd0;
    // ---- time
    reg set = 1'b0, slip = 1'b0, keep = 1'b0; reg [31:0] set_sec = 32'd0, k_sec = 32'd0; reg [26:0] set_tick = 27'd0, k_tick = 27'd0; reg [27:0] slip_by = 28'd0;
    wire [31:0] sec_a, sec_s; wire [26:0] tick_a, tick_s; wire start_a;
    timebase #(.TICKS(TICKS), .LAG(LAG)) u_time (.clk(clk), .set(set), .slip(slip), .set_sec(set_sec), .set_tick(set_tick), .slip_by(slip_by), .sec_a(sec_a), .tick_a(tick_a), .start_a(start_a),
        .sec_s(sec_s), .tick_s(tick_s));
    assign second_s = tick_s == 27'd0;
    // ---- stamps
    reg [NCH-1:0] en = {NCH{1'b0}}, cal = {NCH{1'b0}}; reg [4:0] log2n = 5'd20; reg [15:0] look = 16'd0; reg flush = 1'b0, pop = 1'b0;
    wire [NCH-1:0] busy; wire [31:0] seen; wire [7:0] runs; wire [DEEP:0] have; wire full; wire [95:0] st; wire [15:0] lost;
    stamps #(.NCH(NCH), .NC(NC), .PER(PER), .DEEP(DEEP), .TICKS(TICKS)) u_st (.clk5(clk5), .clk(clk), .in(in), .en(en), .sec(sec_s), .tick(tick_s), .cal(cal), .log2n(log2n), .busy(busy),
        .look(look), .seen(seen), .runs(runs), .flush(flush), .pop(pop), .have(have), .full(full), .out(st), .lost(lost));
    // ---- outputs
    reg [2:0] mode [0:NOUT-1]; reg [NOUT-1:0] inv = {NOUT{1'b0}}, push = {NOUT{1'b0}}, wipe = {NOUT{1'b0}}; reg [29:0] per [0:NOUT-1], high [0:NOUT-1], first [0:NOUT-1]; reg [8:0] fine [0:NOUT-1];
    reg [7:0] same [0:NOUT-1]; reg [31:0] ev_s = 32'd0; reg [26:0] ev_t = 27'd0; reg [12:0] ev_w = 13'd0; wire [4:0] ew [0:NOUT-1]; wire [NOUT-1:0] ea; wire [15:0] el [0:NOUT-1], es [0:NOUT-1]; wire irig;
    initial for (i = 0; i < NOUT; i = i + 1) begin mode[i] = 3'd0; per[i] = 30'd100; high[i] = 30'd50; first[i] = 30'd0; fine[i] = 9'd0; same[i] = 8'd0; end
    genvar g;
    generate for (g = 0; g < NOUT; g = g + 1) begin : o
        out_chan u_o (.clk(clk), .start_a(start_a), .irig(irig), .sec_a(sec_a), .tick_a(tick_a), .mode(mode[g]), .inv(inv[g]), .period(per[g]), .high(high[g]), .first(first[g]), .same(same[g]),
            .fine(fine[g]), .push(push[g]), .ev({ev_w, ev_s, ev_t}), .flush(wipe[g]), .waiting(ew[g]), .armed(ea[g]), .late(el[g]), .sent(es[g]), .bits(bits[8*g+7:8*g]), .tap(tap[9*g+8:9*g]));
    end endgenerate
    // ---- IRIG-B
    reg it_on = 1'b0, it_load = 1'b0; reg [22:0] it_hms = 23'd0; reg [31:0] it_day = 32'd1, it_at = 32'd0; reg [16:0] it_sod = 17'd0; reg [17:0] it_cf = 18'd0; wire it_run, it_wait, it_lost;
    irig_tx #(.MS(MS)) u_it (.clk(clk), .start_a(start_a), .on(it_on), .load(it_load), .sec_a(sec_a), .at(it_at), .ss(it_hms[6:0]), .mm(it_hms[14:8]), .hh(it_hms[21:16]), .ddd(it_day[9:0]),
        .yy(it_day[23:16]), .leap(it_day[31]), .sod(it_sod), .cf(it_cf), .level(irig), .running(it_run), .waiting(it_wait), .lost(it_lost));
    reg [8:0] ir_c = 9'd0; wire [99:0] ir_f; wire [31:0] ir_s; wire [26:0] ir_t; wire [15:0] ir_n, ir_e; wire ir_l; wire [15:0] in16 = in;
    irig_rx #(.MS(MS), .SETTLE(SETTLE)) u_ir (.clk(clk), .in(in16[ir_c[3:0]]), .inv(ir_c[8]), .sec(sec_s), .tick(tick_s), .frame(ir_f), .at_sec(ir_s), .at_tick(ir_t), .frames(ir_n), .errors(ir_e),
        .good(ir_l));
    // ---- registers
    wire oa = addr[11:8] == 4'd1 || addr[11:8] == 4'd2; wire [2:0] on = {addr[9], addr[7:6]}; localparam [2:0] O0 = 3'd0;                  // 100 -> 0, 140 -> 1, ... 200 -> 4
    wire [2:0] ok = on; reg [31:0] ro = 32'd0, rt = 32'd0; reg was = 1'b0;
    always @(posedge clk) begin
        set <= 1'b0; slip <= 1'b0; keep <= 1'b0; flush <= 1'b0; pop <= 1'b0; cal <= {NCH{1'b0}}; push <= {NOUT{1'b0}}; wipe <= {NOUT{1'b0}}; it_load <= 1'b0;
        if (keep) begin k_sec <= sec_s; k_tick <= tick_s; end
        if (wr_en) case (addr)
            12'h008: scratch <= wr_data;
            12'h020: set_sec <= wr_data;
            12'h024: set_tick <= wr_data[26:0];
            12'h028: begin set <= wr_data[0]; slip <= wr_data[1]; keep <= wr_data[2]; end
            12'h02C: slip_by <= wr_data[27:0];
            12'h040: en <= wr_data[NCH-1:0];
            12'h044: cal <= wr_data[NCH-1:0];
            12'h048: log2n <= wr_data[4:0];
            12'h04C: look <= wr_data[15:0];
            12'h074: flush <= 1'b1;
            12'h300: it_on <= wr_data[0];
            12'h304: it_hms <= wr_data[22:0];
            12'h308: it_day <= wr_data;
            12'h30C: it_sod <= wr_data[16:0];
            12'h310: it_at <= wr_data;
            12'h314: it_cf <= wr_data[17:0];
            12'h318: it_load <= 1'b1;
            12'h340: ir_c <= wr_data[8:0];
            default: ;
        endcase
        if (wr_en && oa && ok < NOUT) case (addr[5:0])
            6'h00: begin mode[ok] <= wr_data[2:0]; inv[ok] <= wr_data[8]; end
            6'h04: per[ok] <= wr_data[29:0];
            6'h08: high[ok] <= wr_data[29:0];
            6'h0C: first[ok] <= wr_data[29:0];
            6'h10: fine[ok] <= wr_data[8:0];
            6'h14: same[ok] <= wr_data[7:0];
            6'h20: ev_s <= wr_data;
            6'h24: ev_t <= wr_data[26:0];
            6'h28: begin ev_w <= {wr_data[16], wr_data[12:4], wr_data[2:0]}; push[ok] <= 1'b1; end
            6'h2C: wipe[ok] <= 1'b1;
            default: ;
        endcase
        // reading, in three steps
        case (addr[5:0])
            6'h00: ro <= {23'd0, inv[ok], 5'd0, mode[ok]};
            6'h04: ro <= {2'd0, per[ok]};
            6'h08: ro <= {2'd0, high[ok]};
            6'h0C: ro <= {2'd0, first[ok]};
            6'h10: ro <= {23'd0, fine[ok]};
            6'h14: ro <= {24'd0, same[ok]};
            6'h2C: ro <= {26'd0, ea[ok], ew[ok]};
            6'h30: ro <= {el[ok], es[ok]};
            default: ro <= {20'hDEAD0, addr};
        endcase
        case (addr)
            12'h000: rt <= 32'h54494D45;
            12'h004: rt <= 32'h20261231;
            12'h008: rt <= scratch;
            12'h00C: begin rt <= 32'd0; rt[31:28] <= NCH; rt[27:24] <= NOUT; rt[19:8] <= NC * PER; rt[7:0] <= LAG; end
            12'h010: begin rt <= 32'd0; rt[NCH-1:0] <= busy; rt[31] <= full; end
            12'h020: rt <= set_sec;
            12'h024: rt <= {5'd0, set_tick};
            12'h02C: rt <= {4'd0, slip_by};
            12'h030: rt <= k_sec;
            12'h034: rt <= {5'd0, k_tick};
            12'h040: begin rt <= 32'd0; rt[NCH-1:0] <= en; end
            12'h048: rt <= {27'd0, log2n};
            12'h04C: rt <= {16'd0, look};
            12'h050: rt <= seen;
            12'h054: rt <= {24'd0, runs};
            12'h060: begin rt <= 32'd0; rt[DEEP:0] <= have; end
            12'h064: rt <= {16'd0, lost};
            12'h068: rt <= st[31:0];
            12'h06C: rt <= st[63:32];
            12'h070: rt <= st[95:64];
            12'h300: rt <= {31'd0, it_on};
            12'h304: rt <= {9'd0, it_hms};
            12'h308: rt <= it_day;
            12'h30C: rt <= {15'd0, it_sod};
            12'h310: rt <= it_at;
            12'h314: rt <= {14'd0, it_cf};
            12'h31C: rt <= {29'd0, it_lost, it_wait, it_run};
            12'h340: rt <= {23'd0, ir_c};
            12'h344: rt <= ir_f[31:0];
            12'h348: rt <= ir_f[63:32];
            12'h34C: rt <= ir_f[95:64];
            12'h350: rt <= {28'd0, ir_f[99:96]};
            12'h354: rt <= ir_s;
            12'h358: rt <= {5'd0, ir_t};
            12'h35C: rt <= {ir_l, 3'd0, ir_e[11:0], ir_n};
            default: rt <= {20'hDEAD0, addr};
        endcase
        rd_data <= oa ? (ok < NOUT ? ro : {20'hDEAD0, addr}) : rt;
        was <= rd_en && addr == 12'h070; pop <= was;                              // the stamp moves on after it was read: rd_data is taken 5 cycles after rd_en, so later still
    end
endmodule
`default_nettype wire
