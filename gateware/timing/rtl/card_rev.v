// card_rev.v - which revision of the card is plugged in, and so what may be driven on the three lines whose use changed from rev B to rev C. docs/TIME_TRANSFER_OPTIONS.md 10.5 has the reasons.
//
//   line        rev B                               rev C                                      no card
//   G3          1 kohm to ground (R101)             ST_SCL, the Si549's bus, pulled up to VADJ  the FPGA pad's own weak pull-down
//   LA16_P      IN3's comparator, driven            ST_SDA, the bus's data, pulled up          nothing
//   LA16_N      IN3's comparator, driven            CAL_ON, the calibration tone               nothing
//   LA20_N      LOOP_HOLD                           TX_ON: high transmits                      nothing
//
// So G3 is the strap: high only on rev C. It is read while this side leaves it alone: after reset, and then the answer is kept, as the bus itself moves the line later. The program reads the card's EEPROM
// and writes the letter it found into `key`. Until the two agree nothing is driven on any of the four lines and `ok` is low, which must also hold TX_ENABLE low.
`default_nettype none
module card_rev #(parameter SETTLE = 20) (                                         // 2^SETTLE cycles without a change: 8 ms at 125 MHz
    input  wire clk, rst, g3, again,                                               // `again`: forget the answer and look anew; taken only while the bus is at rest and the transmitter off (the program's duty)
    input  wire [7:0] key,                                                         // "B", "C", or anything else for "not known"
    output reg  seen = 1'b0, high = 1'b0,                                          // the strap has been read; what it was
    output reg  ok_b = 1'b0, ok_c = 1'b0
);
    reg [SETTLE:0] n = {(SETTLE+1){1'b0}}; wire s; reg p = 1'b0;
    cdc_sync u_s (.clk(clk), .d(g3), .q(s));
    always @(posedge clk) begin
        p <= s;
        if (!seen) begin
            n <= (s != p) ? {(SETTLE+1){1'b0}} : n + 1'b1;
            if (n[SETTLE] && s == p) begin seen <= 1'b1; high <= s; end
        end else n <= {(SETTLE+1){1'b0}};
        ok_b <= seen && !high && key == "B"; ok_c <= seen && high && key == "C";
        if (rst || again) begin seen <= 1'b0; high <= 1'b0; ok_b <= 1'b0; ok_c <= 1'b0; n <= {(SETTLE+1){1'b0}}; end
    end
endmodule
`default_nettype wire
