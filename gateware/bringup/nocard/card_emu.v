// card_emu.v - a small stand-in for the CostasLink-FMC card, inside the FPGA, so that clfmc_core.v can run on a carrier with nothing in its FMC connector.
//
// It is a model for the gateware and its software, not for the board: tb/test_board.py's simulated board is the one wired from the netlist. What it has:
//   the serial bus   a chain of 72 bits (the three threshold converters), the transmit attenuator, the VCXO's DAC, the ADC's chip number on the shared data line
//   the radio        a carrier that beats against a VCXO which follows the DAC's code, with noise, phase noise and phase steps on request, and the eight transmit pairs as
//                    points on it; out come the converter's two channels, the eight window comparators and SGN_I, all on the converter's own clock
//   the jacks        IN0 to IN5 are OUT0 to OUT5; IN6 is the converter's clock over 80
// Registers, from 1000:
//   1000 r  "EMUL"      1004 rw 2..0 which part is selected (the card has an I2C expander for this), 4 the part takes the clock's rise, 8 the carrier carries the
//                       transmit pairs (else it stands at +I), 9 the converter's clock stops, 10 the jacks' cables are out
//   1008 rw beat at code 32768, 2^32 = the converter's clock (signed)    100C rw the same per code (signed)
//   1010 rw amplitude, 0 to 255 (about full scale at 250)     1014 rw noise, 0 to 255     1018 rw phase noise: a random walk, 0 to 65535
//   101C w  a step in phase, 2^32 = a turn
//   1020 r  the VCXO DAC's code   1024 r writes of it   1028 r frames of a wrong length for it   102C r attenuator, 0.25 dB steps   1030 r cycles of clk that TX_ENABLE was high; w clears
`default_nettype none
module card_emu (
    input  wire        clk, rstn, wr_en,
    input  wire [15:0] wr_addr, rd_addr,
    input  wire [31:0] wr_data,
    output reg  [31:0] rd_data = 32'd0,
    input  wire        sclk, mosi, mosi_oe, strobe, tx_enable,
    output reg         miso = 1'b0,
    output wire        mosi_in,
    input  wire [5:0]  out,
    input  wire [3:0]  txi, txq,
    output wire [15:0] line,
    output wire        dco_stop,
    input  wire        dco,
    output reg  [7:0]  adc_r = 8'd128, adc_f = 8'd128
);
    reg [10:0] ctl = 11'd0; reg signed [31:0] foff = 32'sd0, slope = 32'sd0; reg [7:0] ampl = 8'd0, noise = 8'd0; reg [15:0] pn = 16'd0; reg [31:0] pstep = 32'd0; reg ptog = 1'b0;
    assign dco_stop = ctl[9];
    // ---- the serial bus, as the parts on the card take it
    wire [2:0] sel = ctl[2:0];
    reg sd = 1'b0, td = 1'b0, oed = 1'b1; reg [71:0] sh = 72'd0; reg [7:0] nb = 8'd0, id = 8'h23;
    wire edge_ = ctl[4] ? (sclk & ~sd) : (~sclk & sd);
    reg [15:0] code = 16'd32768; reg ctog = 1'b0; reg [31:0] nw = 32'd0, nbad = 32'd0, ten = 32'd0; reg [6:0] att = 7'd0;
    always @(posedge clk) begin
        sd <= sclk; td <= strobe; oed <= mosi_oe;
        if (edge_) begin miso <= sh[71]; sh <= {sh[70:0], mosi}; if (~&nb) nb <= nb + 8'd1; end
        if (strobe & ~td) nb <= 8'd0;
        if (oed) id <= 8'h23; else if (~sclk & sd) id <= {id[6:0], 1'b0};
        if (td & ~strobe && sel == 3'd5) begin
            if (nb == 8'd24 && sh[23:16] == 8'd0) begin code <= sh[15:0]; ctog <= ~ctog; nw <= nw + 32'd1; end else nbad <= nbad + 32'd1;
        end
        if (strobe & ~td && sel == 3'd3) att <= {sh[1], sh[2], sh[3], sh[4], sh[5], sh[6], sh[7]};       // the lowest bit came first
        ten <= (wr_en && wr_addr == 16'h1030) ? 32'd0 : ten + {31'd0, tx_enable};
        if (wr_en) case (wr_addr)
            16'h1004: ctl <= wr_data[10:0];
            16'h1008: foff <= wr_data;
            16'h100C: slope <= wr_data;
            16'h1010: ampl <= wr_data[7:0];
            16'h1014: noise <= wr_data[7:0];
            16'h1018: pn <= wr_data[15:0];
            16'h101C: begin pstep <= wr_data; ptog <= ~ptog; end
            default: ;
        endcase
        if (!rstn) begin ctl <= 11'd0; ampl <= 8'd0; end
        case (rd_addr)
            16'h1000: rd_data <= 32'h454D_554C;
            16'h1004: rd_data <= {21'd0, ctl};
            16'h1008: rd_data <= foff;
            16'h100C: rd_data <= slope;
            16'h1010: rd_data <= {24'd0, ampl};
            16'h1014: rd_data <= {24'd0, noise};
            16'h1018: rd_data <= {16'd0, pn};
            16'h1020: rd_data <= {16'd0, code};
            16'h1024: rd_data <= nw;
            16'h1028: rd_data <= nbad;
            16'h102C: rd_data <= {25'd0, att};
            16'h1030: rd_data <= ten;
            default:  rd_data <= 32'hDEAD_0000 | {16'd0, rd_addr};
        endcase
    end
    assign mosi_in = mosi_oe ? mosi : id[7];
    // ---- everything below runs on the converter's clock. The settings stand still while they are used, or come with a toggle
    wire ct, pt; reg ct1 = 1'b0, pt1 = 1'b0;
    cdc_sync #(.W(2)) u_tg (.clk(dco), .d({ptog, ctog}), .q({pt, ct}));
    wire signed [31:0] foff_d, slope_d; wire [7:0] ampl_d, noise_d; wire [15:0] pn_d; wire tl_d, nc_d; wire [6:0] att_d; wire [5:0] out_d; wire [3:0] ti, tq;
    cdc_sync #(.W(105)) u_st (.clk(dco), .d({foff, slope, ampl, noise, pn, ctl[8], ctl[10], att}), .q({foff_d, slope_d, ampl_d, noise_d, pn_d, tl_d, nc_d, att_d}));
    cdc_sync #(.W(14)) u_sx (.clk(dco), .d({out, txi, txq}), .q({out_d, ti, tq}));
    reg [63:0] r1 = 64'h9E3779B97F4A7C15, r2 = 64'hD1B54A32D192ED03;
    function [63:0] xs(input [63:0] x); reg [63:0] y; begin y = x ^ (x << 13); y = y ^ (y >> 7); xs = y ^ (y << 17); end endfunction
    reg signed [16:0] cd = 17'sd0; reg signed [31:0] fv = 32'sd0, fw = 32'sd0, pr = 32'sd0; reg [31:0] ph = 32'd0, pj = 32'd0;
    wire signed [9:0] c, s; wire [12:0] g;
    emu_tables u_tab (.clk(dco), .a(ph[31:22]), .c(c), .s(s), .att(att_d), .g(g));
    function signed [3:0] lev(input [3:0] p); lev = $signed({1'b0, {2'd0, p[0]} + {2'd0, p[1]} + {2'd0, p[2]} + {2'd0, p[3]}}) - 4'sd2; endfunction    // -2 to +2; two pairs up is nothing
    reg signed [3:0] li = 4'sd2, lq = 4'sd0;
    reg signed [13:0] a1 = 0, a2 = 0, a3 = 0, a4 = 0; reg signed [14:0] zi = 0, zq = 0; reg [20:0] gp = 0; reg signed [12:0] ga = 0; reg signed [27:0] vi = 0, vq = 0;
    reg signed [9:0] n1 = 0, n2 = 0; reg signed [18:0] m1 = 0, m2 = 0; reg signed [13:0] wi = 0, wq = 0;
    function signed [9:0] four(input [31:0] x); four = 10'($signed(x[7:0])) + 10'($signed(x[15:8])) + 10'($signed(x[23:16])) + 10'($signed(x[31:24])); endfunction      // rms 148
    function signed [8:0] clip(input signed [13:0] x); clip = x > 14'sd127 ? 9'sd127 : x < -14'sd127 ? -9'sd127 : x[8:0]; endfunction
    wire signed [8:0] oi = clip(wi), oq = clip(wq);
    reg [8:0] cmp = 9'd0; reg [6:0] jk = 7'd0; reg [5:0] div = 6'd0;
    always @(posedge dco) begin
        r1 <= xs(r1); r2 <= xs(r2);
        ct1 <= ct; pt1 <= pt;
        if (ct != ct1) cd <= $signed({1'b0, code}) - 17'sd32768;
        fv <= 32'(slope_d * cd); fw <= foff_d + fv;
        pr <= 32'($signed({1'b0, pn_d}) * $signed(r1[63:48])); pj <= (pt != pt1 ? pstep : 32'd0) + pr;
        ph <= ph + fw + pj;
        li <= tl_d ? lev(ti) : 4'sd2; lq <= tl_d ? lev(tq) : 4'sd0;
        a1 <= 14'(li * c); a2 <= 14'(lq * s); a3 <= 14'(li * s); a4 <= 14'(lq * c);
        zi <= 15'(a1) - 15'(a2); zq <= 15'(a3) + 15'(a4);                      // 1022 at a full I
        gp <= ampl_d * g; ga <= $signed({1'b0, gp[20:9]});                     // the attenuator on the amplitude: 2040 at 255 and 0 dB
        vi <= 28'(zi * ga); vq <= 28'(zq * ga);                                // 1022 * 2040 / 2^14 = 127
        n1 <= four(r1[31:0]); n2 <= four(r2[31:0]);
        m1 <= 19'($signed({1'b0, noise_d}) * n1); m2 <= 19'($signed({1'b0, noise_d}) * n2);                                // rms 148 * noise / 2^11 steps
        wi <= 14'((vi + 28'sd8192) >>> 14) + 14'((m1 + 19'sd1024) >>> 11); wq <= 14'((vq + 28'sd8192) >>> 14) + 14'((m2 + 19'sd1024) >>> 11);
        adc_r <= 8'(9'sd128 + oq); adc_f <= 8'(9'sd128 - oi);                  // A = +Q, B = -I
        cmp <= {oi > 0, {2{oq > 0}}, {2{oq < 0}}, {2{oi > 0}}, {2{oi < 0}}};
        div <= div == 6'd39 ? 6'd0 : div + 6'd1;
        jk <= {div == 6'd39 ? ~jk[6] : jk[6], nc_d ? 6'd0 : out_d};
    end
    assign line = {jk, cmp};
endmodule
`default_nettype wire
