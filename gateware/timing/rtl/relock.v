// relock.v - starts an MMCM again whose input clock had gone away. AMD's sheet asks for it: "the MMCM must be reset after LOCKED is deasserted" (UG974, MMCME4_BASE), and the station's clock comes from outside:
// somebody pulls REF IN's cable, or the card's reference is switched. Until 2026-12-31 RST was tied low here, and whether the clock came back after that was luck.
// It runs on a clock that never stops. While there is no lock it gives a reset of 32 cycles every 2^N, 1.3 ms at 100 MHz, which is 13 times the 0.1 ms that a lock may take (DS925); at power-on the first lock comes before the first reset.
`default_nettype none
module relock #(parameter N = 17) (input wire bclk, locked, output reg rst = 1'b0);
    wire lk; reg [N-1:0] n = {N{1'b0}};
    cdc_sync u_l (.clk(bclk), .d(locked), .q(lk));
    always @(posedge bclk) begin n <= lk ? {N{1'b0}} : n + 1'b1; rst <= !lk && (&n[N-1:5]); end
endmodule
`default_nettype wire
