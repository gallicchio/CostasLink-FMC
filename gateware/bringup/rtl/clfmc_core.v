// clfmc_core.v - the registers and engines a host needs to bring one CostasLink-FMC module up. Plain Verilog, no vendor parts: the carrier's top has those.
//
// What keeps the module silent: tx_enable leaves this chip high only while the program asks for it AND feeds the watchdog. When the watchdog runs out, this request and the two
// beside it are forgotten and have to be made again: the modulator goes off first, a clock later the T/R switch goes to receive (TX_ON) and the calibration tone's switch opens
// (CAL_ON). The output pulses stop, and a flag stays up until it is cleared. On the board a low TX_ENABLE holds the modulator off. **Not on these lines:** the power
// amplifier's supply (PA_EN) and the 12 V of the mast feeds hang on expanders behind I2C. sw/clfmc_io.c switches them off; a carrier that stands still does not.
//
// Registers, 32 bits, byte addresses:
//   000 r   "CLFM"                                   004 r   version
//   008 rw  scratch                                  00C r   status: 0 spi busy, 1 tx_enable as it leaves, 2 the watchdog ran out (sticky), 3 watchdog alive,
//                                                            4 capture done, 5 level window done, 6 loop on, 7 pulses running
//   010 rw  watchdog, ms from now (20000 at most); reads what is left
//   014 rw  control: 0 ask for TX_ENABLE, 1 ask for the pin loop_hold (rev C: TX_ON), 2 clear the watchdog's flag (acts once), 3 ADC's edges exchanged,
//                                                            4 CAL_ON, the calibration tone's switch, 5 the card is a rev C: only then are CAL_ON and the station oscillator's bus driven
//                                                            (on a rev B card a comparator drives those pins, so the program sets 5 after it has read the revision). The gateware looks
//                                                            itself too: 5 holds, and reads back 1, only once the strap has stood high for a millisecond (card_rev.v)
//   018 rw  I2C lines pulled low: 0 SCL, 1 SDA, 2 and 3 the station oscillator's SCL and SDA      01C r   the four lines as they are. While nobody pulls, 2 is the strap: 1 on a rev C
//   020 rw  SPI frame bits 31..0    024 rw 63..32    028 rw 79..64
//   02C rw  SPI: 6..0 bits, 8 part takes the clock's fall, 9 strobe over the frame (else pulsed after it), 22..16 bits read on the data line, 31..24 half period
//   030 w   go (ignored while busy or while the loop has the bus)      030 r  frames sent
//   034 r   what came back 31..0    038 r 63..32     03C r   79..64
//   040 r   reference clock: cycles in 2^GATE_LOG2 of clk              044 r   ADC data clock, the same       048 r   GATE_LOG2 and clk in kHz (31..8)
//   050 rw  level window in cycles of clk; a write starts it           054 rw  which line to read below: 0..3 IW1..4, 4..7 QW1..4, 8 SGN_I, 9..15 IN0..6 (rev C has no IN3: 0)
//   058 r   cycles that line was high in the window  05C r   its rises since the last clear                    060 w   clear all rises;  060 r  all sixteen lines now
//   070 rw  transmit pattern: 3..0 TXI, 7..4 TXQ, 11..8 and 15..12 the second pattern, 16 alternate between the two
//   074 rw  cycles of clk each pattern stands (alternating)
//   080 rw  output pulses: width, cycles of clk (1 ms at most)         084 rw  period            088 rw  how many (0: none)      08C w  start on these outputs (5..0)
//           While a train runs all four stand as they are, so that no write can lengthen a pulse; only 0 written to 08C stops it
//   090 rw  capture: each entry the mean of 2^n samples, n = 0 to 9      094 w   start        098 r   next entry: I 31..16, Q 15..0, full scale +-32768; moves on
//   09C w   back to the first entry;  r  entries in the buffer
//   0A0 rw  loop: 0 on, 1 hold                       0A4 rw  proportional gain                   0A8 rw  integral gain            0AC rw  code to start from (loads the integrator)
//   0B0 rw  lowest code, highest code (15..0, 31..16)                  0B4 r   last code written 0B8 r   last phase error, signed, 32768 = half a turn
//   0BC r   mean of I, Q over the last microsecond (signed 16 each)    0C0 r   writes of the loop
//   0C4 r   gates of the clock counters that have passed
`default_nettype none
//   100 to 110  the clockless answer, only where the top asks for it with FAST: fast_answer.v. Elsewhere they read DEAD0100 to DEAD0110
module clfmc_core #(parameter CLK_KHZ = 100000, MS = CLK_KHZ, GATE_LOG2 = 20, CAP_AW = 12, MIN_HALF = 10, FAST = 0) (      // FAST: 0 none, 1 UltraScale+, 7 7-series
    input  wire        clk, rstn,
    input  wire        wr_en, rd_en,
    input  wire        rd_done,
    input  wire [15:0] wr_addr, rd_addr,
    input  wire [31:0] wr_data,
    output reg  [31:0] rd_data = 32'd0,
    // the slow lines on the connector
    output wire        spi_sclk, spi_mosi, spi_mosi_oe, cs_strobe,
    input  wire        spi_mosi_in, spi_miso,
    output wire        loop_hold, tx_enable,
    output reg  [1:0]  i2c_low = 2'b00,
    input  wire [1:0]  i2c_in,
    output wire [1:0]  st_low,               // rev C: the station oscillator's bus, 0 SCL, 1 SDA, high pulls low
    input  wire [1:0]  st_in,
    output wire        cal_on, cal_oe,       // rev C: lets the calibration tone through; undriven until the program has read "rev C"
    // the fast ones
    input  wire [15:0] line,                // IN6..IN0, SGN_I, QW4..1, IW4..1
    output wire [5:0]  out,
    output wire [3:0]  txi, txq,
    input  wire        ref_clk, adc_dco,
    input  wire [7:0]  adc_r, adc_f         // the ADC's bus as taken on DCO's rise and on its fall, both in adc_dco's domain
);
    localparam [31:0] VERSION = 32'h2026_1231;
    // ---- the watchdog and what hangs on it
    reg [31:0] ms_cnt = 32'd0; reg ms_tick = 1'b0;
    always @(posedge clk) begin
        ms_tick <= (ms_cnt == MS - 1);
        ms_cnt <= (ms_cnt == MS - 1) ? 32'd0 : ms_cnt + 32'd1;
    end
    reg [14:0] dog = 15'd0; reg bitten = 1'b0;
    reg want_tx = 1'b0, hold = 1'b0, swap = 1'b0, cal = 1'b0, ask_c = 1'b0; reg [1:0] st_pull = 2'b00;
    wire card_c;
    wire alive = dog != 15'd0;
    reg  tx_q = 1'b0;
    always @(posedge clk) tx_q <= rstn & want_tx & alive;
    assign tx_enable = tx_q, loop_hold = hold;
    assign cal_oe = card_c, cal_on = card_c & cal, st_low = card_c ? st_pull : 2'b00;
    wire w = wr_en;
    card_rev #(.SETTLE($clog2(MS))) u_rev (.clk(clk), .rst(!rstn), .g3(st_in[0]), .again(!ask_c), .key(ask_c ? "C" : 8'h00), .seen(), .high(), .ok_b(), .ok_c(card_c));      // asked for again, it looks again; the bus is at rest then
    wire [15:0] wa = wr_addr;
    reg gone = 1'b0;                                // the modulator is off since a clock, for want of the watchdog
    always @(posedge clk) begin
        if (w && wa == 16'h010) dog <= wr_data > 32'd20000 ? 15'd20000 : wr_data[14:0];
        else if (ms_tick && alive) dog <= dog - 15'd1;
        if (w && wa == 16'h014) begin
            want_tx <= wr_data[0] & alive; hold <= wr_data[1] & alive; cal <= wr_data[4] & alive;          // asked for without a fed watchdog, they are not remembered either
            swap <= wr_data[3]; ask_c <= wr_data[5];
            if (wr_data[2]) bitten <= 1'b0;
        end
        gone <= !alive;
        if (!alive && (want_tx || hold || cal)) begin want_tx <= 1'b0; bitten <= 1'b1; if (gone) begin hold <= 1'b0; cal <= 1'b0; end end
        if (!rstn) begin dog <= 15'd0; want_tx <= 1'b0; hold <= 1'b0; bitten <= 1'b0; swap <= 1'b0; cal <= 1'b0; ask_c <= 1'b0; end
    end
    // ---- the serial bus: the program's frames, or the loop's
    reg [79:0] sd = 80'd0; reg [31:0] scfg = 32'd0; reg sgo = 1'b0; reg [31:0] frames = 32'd0;
    wire lp_on; wire lp_go; wire [15:0] lp_code;
    wire sbusy, sdone; wire [79:0] sback;
    wire go = lp_on ? lp_go : sgo;
    spi_engine #(.MIN_HALF(MIN_HALF)) u_spi (.clk(clk), .rstn(rstn), .start(go), .data(lp_on ? {56'd0, 8'h00, lp_code} : sd), .bits(lp_on ? 7'd24 : scfg[6:0]),
        .falling(lp_on | scfg[8]), .frame(lp_on | scfg[9]), .rel(lp_on ? 7'd0 : scfg[22:16]), .half(lp_on ? MIN_HALF[7:0] : scfg[31:24]),
        .busy(sbusy), .done(sdone), .back(sback), .sclk(spi_sclk), .mosi(spi_mosi), .mosi_oe(spi_mosi_oe), .strobe(cs_strobe), .miso(spi_miso), .mosi_in(spi_mosi_in));
    always @(posedge clk) begin
        sgo <= 1'b0;
        if (w) case (wa)
            16'h020: sd[31:0] <= wr_data;
            16'h024: sd[63:32] <= wr_data;
            16'h028: sd[79:64] <= wr_data[15:0];
            16'h02C: scfg <= wr_data;
            16'h030: sgo <= !lp_on && !sbusy;
            default: ;
        endcase
        if (sdone) frames <= frames + 32'd1;
        if (!rstn) frames <= 32'd0;
    end
    // ---- the clocks. gates counts gates: a program that has switched a clock waits until three more have passed, and does not take an old count for a new one
    reg [31:0] gates = 32'd0; reg [GATE_LOG2-1:0] gcnt = 0;
    always @(posedge clk) begin gcnt <= gcnt + 1'b1; if (&gcnt) gates <= gates + 32'd1; end
    wire [31:0] f_ref, f_dco;
    freq_counter #(.GATE_LOG2(GATE_LOG2)) u_fr (.ref_clk(clk), .meas_clk(ref_clk), .count(f_ref));
    freq_counter #(.GATE_LOG2(GATE_LOG2)) u_fd (.ref_clk(clk), .meas_clk(adc_dco), .count(f_dco));
    // ---- sixteen lines: how much of a window each was high, and how often it rose
    wire [15:0] ls; reg [15:0] ld = 16'd0;
    cdc_sync #(.W(16)) u_ls (.clk(clk), .d(line), .q(ls));
    reg [31:0] win = 32'd0, wleft = 32'd0; reg wdone = 1'b0;
    reg [31:0] high [0:15]; reg [31:0] rise [0:15];
    reg [3:0] pick = 4'd0; reg clr = 1'b0, wgo = 1'b0;
    integer k;
    initial for (k = 0; k < 16; k = k + 1) begin high[k] = 32'd0; rise[k] = 32'd0; end
    always @(posedge clk) begin
        ld <= ls; clr <= w && wa == 16'h060; wgo <= w && wa == 16'h050;
        if (w && wa == 16'h050) win <= wr_data;
        if (w && wa == 16'h054) pick <= wr_data[3:0];
        if (wgo) begin wleft <= win; wdone <= 1'b0; end
        else if (wleft != 32'd0) begin wleft <= wleft - 32'd1; wdone <= (wleft == 32'd1); end
        for (k = 0; k < 16; k = k + 1) begin
            if (wgo) high[k] <= 32'd0; else if (wleft != 32'd0 && ls[k]) high[k] <= high[k] + 32'd1;
            if (clr) rise[k] <= 32'd0; else if (ls[k] && !ld[k]) rise[k] <= rise[k] + 32'd1;
        end
    end
    // ---- the transmit pairs: standing patterns, two that alternate, or what the clockless table answers
    reg [7:0] txr = 8'h33;
    reg [31:0] tpat = 32'h0000_3333, tper = 32'd100, tcnt = 32'd0; reg tsel = 1'b0;
    always @(posedge clk) begin
        if (w && wa == 16'h070) tpat <= wr_data;
        if (w && wa == 16'h074) tper <= wr_data;
        if (!tpat[16]) begin tcnt <= 32'd0; tsel <= 1'b0; end
        else if (tcnt >= tper) begin tcnt <= 32'd1; tsel <= ~tsel; end
        else tcnt <= tcnt + 32'd1;
        txr <= tsel ? tpat[15:8] : tpat[7:0];
    end
    wire [31:0] fa_ctl, fa_now, fa_sel, fa_count, fa_gates;
    generate if (FAST != 0) begin : fa
        fast_answer #(.SEVEN(FAST == 7)) u (.clk(clk), .rstn(rstn), .allow(tx_q), .w(w), .wa(wa), .wd(wr_data), .line(line), .pat(txr), .tx({txq, txi}),
            .ctl(fa_ctl), .now(fa_now), .sel(fa_sel), .count(fa_count), .gates(fa_gates));
    end else begin : no
        assign {txq, txi} = txr, fa_ctl = 32'hDEAD_0100, fa_now = 32'hDEAD_0104, fa_sel = 32'hDEAD_0108, fa_count = 32'hDEAD_010C, fa_gates = 32'hDEAD_0110;
    end endgenerate
    // ---- the outputs' pulses, only while the transmitter is allowed
    reg [31:0] pwid = 32'd100, pper = 32'd1000, pnum = 32'd1, pcnt = 32'd0, pleft = 32'd0; reg [5:0] pmask = 6'd0, pout = 6'd0;
    assign out = pout; wire rest = pleft == 32'd0;
    always @(posedge clk) begin
        if (w && rest && wa == 16'h080) pwid <= wr_data > MS ? MS : wr_data;
        if (w && rest && wa == 16'h084) pper <= wr_data;
        if (w && rest && wa == 16'h088) pnum <= wr_data;
        if (w && wa == 16'h08C && rest) begin pmask <= wr_data[5:0]; pleft <= pnum; pcnt <= 32'd0; end
        else if (w && wa == 16'h08C && wr_data[5:0] == 6'd0) pleft <= 32'd0;
        else if (!rest) begin
            if (pcnt + 32'd1 >= pper && pcnt >= pwid) begin pcnt <= 32'd0; pleft <= pleft - 32'd1; end else pcnt <= pcnt + 32'd1;
        end
        pout <= (pleft != 32'd0 && pcnt < pwid && tx_q) ? pmask : 6'd0;
        if (!tx_q || !rstn) pleft <= 32'd0;
    end
    // ---- the ADC: channel A carries +Q, channel B carries -I (docs/INTERFACES.md). Offset binary comes in as the chip's default; both are made signed here
    reg signed [8:0] ai = 9'd0, aq = 9'd0;
    wire swap_d; cdc_sync u_sw (.clk(adc_dco), .d(swap), .q(swap_d));
    wire [7:0] cha = swap_d ? adc_f : adc_r, chb = swap_d ? adc_r : adc_f;
    always @(posedge adc_dco) begin
        aq <= $signed({1'b0, cha}) - 9'sd128;
        ai <= 9'sd128 - $signed({1'b0, chb});
    end
    // the buffer: means of 2^n samples, scaled so that a full-scale input is +-32768 whatever n is
    reg [3:0] cn = 4'd0; reg cgo_t = 1'b0;
    wire cgo_d; wire [3:0] cn_d;
    cdc_sync #(.W(4)) u_cn (.clk(adc_dco), .d(cn), .q(cn_d));
    cdc_pulse u_cg (.src_clk(clk), .src_pulse(w && wa == 16'h094), .dst_clk(adc_dco), .dst_pulse(cgo_d));
    reg [31:0] mem [0:(1 << CAP_AW) - 1];
    reg [CAP_AW:0] cw = {1'b1, {CAP_AW{1'b0}}}; reg signed [18:0] si = 19'd0, sq = 19'd0; reg [9:0] cc = 10'd0; reg crun = 1'b0;
    wire [9:0] last = (10'd1 << cn_d) - 10'd1;
    wire signed [18:0] ni = si + 19'(ai), nq = sq + 19'(aq);
    wire signed [26:0] zi = $signed({ni, 8'd0}) >>> cn_d, zq = $signed({nq, 8'd0}) >>> cn_d;
    always @(posedge adc_dco) begin
        if (cgo_d) begin cw <= 0; crun <= 1'b1; cc <= 10'd0; si <= 19'd0; sq <= 19'd0; end
        else if (crun) begin
            if (cc == last) begin
                mem[cw[CAP_AW-1:0]] <= {zi > 32767 ? 16'h7FFF : zi[15:0], zq[15:0]};   // -(-128) does not fit
                 cw <= cw + 1'b1; cc <= 10'd0; si <= 19'd0; sq <= 19'd0;
                if (&cw[CAP_AW-1:0]) crun <= 1'b0;
            end else begin cc <= cc + 10'd1; si <= ni; sq <= nq; end
        end
    end
    wire crun_s; cdc_sync u_cr (.clk(clk), .d(crun), .q(crun_s));
    reg cwait = 1'b0, cseen = 1'b0, cdone = 1'b0; reg [CAP_AW-1:0] cr = 0; reg [31:0] cq = 32'd0;
    always @(posedge clk) begin
        cq <= mem[cr];
        if (w && wa == 16'h090) cn <= wr_data[3:0] > 4'd9 ? 4'd9 : wr_data[3:0];
        if (w && wa == 16'h094) begin cwait <= 1'b1; cseen <= 1'b0; cdone <= 1'b0; cr <= 0; end
        else if (cwait) begin
            if (crun_s) cseen <= 1'b1;
            if (cseen && !crun_s) begin cwait <= 1'b0; cdone <= 1'b1; end
        end
        if (w && wa == 16'h09C) cr <= 0; else if (rd_done && rd_addr == 16'h098) cr <= cr + 1'b1;
        if (!rstn) begin cwait <= 1'b0; cdone <= 1'b0; end
    end
    // ---- the carrier loop
    wire [31:0] lp_stat; wire [31:0] lp_mean; wire [15:0] lp_err; wire [31:0] lp_writes; wire [31:0] lp_kp, lp_ki, lp_lim, lp_ctl; wire [15:0] lp_start;
    carrier_loop u_lp (.clk(clk), .rstn(rstn), .w(w), .wa(wa), .wd(wr_data), .adc_clk(adc_dco), .ai(ai), .aq(aq),
        .bus_free(!sbusy), .on(lp_on), .go(lp_go), .code(lp_code), .err(lp_err), .mean(lp_mean), .writes(lp_writes), .ctl(lp_ctl), .kp(lp_kp), .ki(lp_ki), .lim(lp_lim), .start_code(lp_start));
    // ---- I2C pins
    always @(posedge clk) begin
        if (w && wa == 16'h018) {st_pull, i2c_low} <= wr_data[3:0];
        if (!rstn) {st_pull, i2c_low} <= 4'b0000;
    end
    wire [3:0] i2c_s; cdc_sync #(.W(4)) u_i2 (.clk(clk), .d({st_in, i2c_in}), .q(i2c_s));
    reg [31:0] scratch = 32'd0;
    always @(posedge clk) if (w && wa == 16'h008) scratch <= wr_data;
    // ---- reading: two steps, axil_regs takes the answer four cycles after rd_en
    reg [31:0] r0 = 32'd0;
    localparam [23:0] KHZ = CLK_KHZ; localparam [7:0] GL = GATE_LOG2;
    always @(posedge clk) begin
        case (rd_addr)
            16'h000: r0 <= 32'h434C_464D;
            16'h004: r0 <= VERSION;
            16'h008: r0 <= scratch;
            16'h00C: r0 <= {24'd0, pleft != 32'd0, lp_on, wdone, cdone, alive, bitten, tx_q, sbusy | sgo};
            16'h010: r0 <= {17'd0, dog};
            16'h014: r0 <= {26'd0, card_c, cal, swap, 1'b0, hold, want_tx};
            16'h018: r0 <= {28'd0, st_pull, i2c_low};
            16'h01C: r0 <= {28'd0, i2c_s};
            16'h020: r0 <= sd[31:0];
            16'h024: r0 <= sd[63:32];
            16'h028: r0 <= {16'd0, sd[79:64]};
            16'h02C: r0 <= scfg;
            16'h030: r0 <= frames;
            16'h034: r0 <= sback[31:0];
            16'h038: r0 <= sback[63:32];
            16'h03C: r0 <= {16'd0, sback[79:64]};
            16'h040: r0 <= f_ref;
            16'h044: r0 <= f_dco;
            16'h048: r0 <= {KHZ, GL};
            16'h050: r0 <= win;
            16'h054: r0 <= {28'd0, pick};
            16'h058: r0 <= high[pick];
            16'h05C: r0 <= rise[pick];
            16'h060: r0 <= {16'd0, ls};
            16'h070: r0 <= tpat;
            16'h074: r0 <= tper;
            16'h080: r0 <= pwid;
            16'h084: r0 <= pper;
            16'h088: r0 <= pnum;
            16'h090: r0 <= {28'd0, cn};
            16'h098: r0 <= cq;
            16'h09C: r0 <= 32'd1 << CAP_AW;
            16'h0A0: r0 <= lp_ctl;
            16'h0A4: r0 <= lp_kp;
            16'h0A8: r0 <= lp_ki;
            16'h0AC: r0 <= {16'd0, lp_start};
            16'h0B0: r0 <= lp_lim;
            16'h0B4: r0 <= {16'd0, lp_code};
            16'h0B8: r0 <= {{16{lp_err[15]}}, lp_err};
            16'h0BC: r0 <= lp_mean;
            16'h0C0: r0 <= lp_writes;
            16'h0C4: r0 <= gates;
            16'h100: r0 <= fa_ctl;
            16'h104: r0 <= fa_now;
            16'h108: r0 <= fa_sel;
            16'h10C: r0 <= fa_count;
            16'h110: r0 <= fa_gates;
            default: r0 <= 32'hDEAD_0000 | {16'd0, rd_addr};
        endcase
        rd_data <= r0;
    end
endmodule
`default_nettype wire
