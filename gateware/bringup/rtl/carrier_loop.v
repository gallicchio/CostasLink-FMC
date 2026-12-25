// carrier_loop.v - the phase loop that holds the receiver's LO on the carrier: ADC, angle, PI, and the VCXO's DAC U620 over the serial bus.
//
// It is the "pull in" loop of sim/lock/carrier_loop.py: the angle of the samples' mean, one lock point (I > 0). Finding the carrier first (an FFT over the capture
// buffer, a jump of the DAC) is the program's work: sw/clfmc.py. Tracking on the idle's samples alone, for a link that carries messages, is not here yet.
//
// Every 64 samples (0.8 us at 80 MS/s) give one angle, 32768 = half a turn. Every eighth angle the DAC is written: 6.4 us, as the bus at 5 MHz allows.
//   code = integrator / 2^32 + KP * (sum of the eight angles) / 2^23          integrator += KI * angle, at every angle
// KP and KI are signed: a VCXO that slows down with voltage takes negative ones. The integrator and the code both stay inside the limits.
// While ON the loop owns the serial bus. The expander's address must be the VCXO's DAC before, and stay so.
`default_nettype none
module carrier_loop (
    input  wire        clk, rstn, w,
    input  wire [15:0] wa,
    input  wire [31:0] wd,
    input  wire        adc_clk,
    input  wire signed [8:0] ai, aq,
    input  wire        bus_free,
    output wire        on,
    output reg         go = 1'b0,
    output reg  [15:0] code = 16'd32768,
    output reg signed [15:0] err = 16'sd0,
    output reg  [31:0] mean = 32'd0,
    output reg  [31:0] writes = 32'd0,
    output wire [31:0] ctl,
    output reg signed [31:0] kp = 32'sd0, ki = 32'sd0,
    output reg  [31:0] lim = {16'd59577, 16'd5958},      // 3.0 and 0.3 V of 3.3
    output reg  [15:0] start_code = 16'd32768
);
    reg en = 1'b0, hold = 1'b0;
    assign on = en, ctl = {30'd0, hold, en};
    // ---- the mean of 64 samples
    reg [5:0] n = 6'd0; reg signed [14:0] si = 15'sd0, sq = 15'sd0; reg [31:0] m = 32'd0; reg tog = 1'b0;
    wire signed [14:0] ti = si + 15'(ai), tq = sq + 15'(aq);
    always @(posedge adc_clk) begin
        n <= n + 6'd1;
        if (&n) begin
            m <= {ti == 15'sd8192 ? 16'h7FFF : {ti[13:0], 2'b00}, tq == 15'sd8192 ? 16'h7FFF : {tq[13:0], 2'b00}}; tog <= ~tog; si <= 15'sd0; sq <= 15'sd0;
        end else begin si <= ti; sq <= tq; end
    end
    wire ts; reg td = 1'b0; cdc_sync u_t (.clk(clk), .d(tog), .q(ts));
    // ---- the angle: 16 steps of a CORDIC, two guard bits
    function signed [17:0] at(input [3:0] k);
        case (k)
            4'd0: at = 18'sd32768;
            4'd1: at = 18'sd19344;
            4'd2: at = 18'sd10221;
            4'd3: at = 18'sd5188;
            4'd4: at = 18'sd2604;
            4'd5: at = 18'sd1303;
            4'd6: at = 18'sd652;
            4'd7: at = 18'sd326;
            4'd8: at = 18'sd163;
            4'd9: at = 18'sd81;
            4'd10: at = 18'sd41;
            4'd11: at = 18'sd20;
            4'd12: at = 18'sd10;
            4'd13: at = 18'sd5;
            4'd14: at = 18'sd3;
            4'd15: at = 18'sd1;
        endcase
    endfunction
    reg signed [19:0] x = 20'sd0, y = 20'sd0; reg signed [17:0] z = 18'sd0; reg [3:0] it = 4'd0; reg rot = 1'b0, got = 1'b0;
    wire signed [15:0] mi = m[31:16], mq = m[15:0];
    wire signed [17:0] zr = z + 18'sd2;
    always @(posedge clk) begin
        td <= ts; got <= 1'b0;
        if (ts != td) begin
            mean <= m; rot <= 1'b1; it <= 4'd0;
            if (mi < 0) begin x <= -(20'(mi) <<< 1); y <= -(20'(mq) <<< 1); z <= 18'h20000; end           // the other half plane: half a turn on
            else begin x <= 20'(mi) <<< 1; y <= 20'(mq) <<< 1; z <= 18'sd0; end
        end else if (rot) begin
            if (y >= 0) begin x <= x + (y >>> it); y <= y - (x >>> it); z <= z + at(it); end
            else begin x <= x - (y >>> it); y <= y + (x >>> it); z <= z - at(it); end
            it <= it + 4'd1;
            if (&it) begin rot <= 1'b0; got <= 1'b1; end
        end
    end
    // ---- PI. z counts modulo a turn, as it should
    reg signed [55:0] acc = 56'sd0; reg signed [18:0] es = 19'sd0; reg [2:0] cnt = 3'd0; reg [2:0] step = 3'd0; reg last = 1'b0;
    reg signed [47:0] pi_ = 48'sd0; reg signed [50:0] pp = 51'sd0; reg signed [31:0] c = 32'sd0;
    wire signed [55:0] lo = $signed({8'd0, lim[15:0], 32'd0}), hi = $signed({8'd0, lim[31:16], 32'd0});
    wire signed [17:0] clo = $signed({2'b00, lim[15:0]}), chi = $signed({2'b00, lim[31:16]});
    reg pend = 1'b0;
    wire signed [55:0] an = acc + 56'(pi_);
    always @(posedge clk) begin
        go <= 1'b0; step <= {step[1:0], 1'b0};
        if (got) begin err <= zr[17:2]; step[0] <= en & ~hold; end
        if (step[0]) begin pi_ <= ki * err; es <= es + 19'(err); last <= &cnt; cnt <= cnt + 3'd1; end
        if (step[1]) begin
            acc <= an > hi ? hi : an < lo ? lo : an;
            pp <= kp * es;
        end
        if (step[2] && last) begin
            c <= 32'($signed(acc[55:32])) + 32'($signed(pp[50:23])); es <= 19'sd0; pend <= 1'b1;
        end
        if (pend && bus_free && !go) begin
            code <= (c < 32'(clo)) ? lim[15:0] : (c > 32'(chi)) ? lim[31:16] : c[15:0];
            go <= 1'b1; pend <= 1'b0; writes <= writes + 32'd1;
        end
        if (w) case (wa)
            16'h0A0: begin
                en <= wd[0]; hold <= wd[1];
                if (wd[0] && !en) begin acc <= $signed({8'd0, start_code, 32'd0}); es <= 19'sd0; cnt <= 3'd0; writes <= 32'd0; pend <= 1'b0; end
            end
            16'h0A4: kp <= wd;
            16'h0A8: ki <= wd;
            16'h0AC: start_code <= wd[15:0];
            16'h0B0: lim <= wd;
            default: ;
        endcase
        if (!en) pend <= 1'b0;
        if (!rstn) begin en <= 1'b0; hold <= 1'b0; pend <= 1'b0; end
    end
endmodule
`default_nettype wire
