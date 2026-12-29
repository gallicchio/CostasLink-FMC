// cells.v - the chip's cells that the clockless answer is made of (gateware/fastpath), without their delays: the board's model puts the whole way's delay in one place
`default_nettype none
module LUT3 #(parameter [7:0] INIT = 0) (output wire O, input wire I0, I1, I2); assign O = INIT[{I2, I1, I0}]; endmodule
module LUT4 #(parameter [15:0] INIT = 0) (output wire O, input wire I0, I1, I2, I3); assign O = INIT[{I3, I2, I1, I0}]; endmodule
module LUT6 #(parameter [63:0] INIT = 0) (output wire O, input wire I0, I1, I2, I3, I4, I5); assign O = INIT[{I5, I4, I3, I2, I1, I0}]; endmodule
module RAM256X1D #(parameter [255:0] INIT = 0) (output wire DPO, SPO, input wire [7:0] A, DPRA, input wire D, WCLK, WE);
    reg [255:0] m = INIT; always @(posedge WCLK) if (WE) m[A] <= D; assign DPO = m[DPRA], SPO = m[A]; endmodule
module RAM128X1D #(parameter [127:0] INIT = 0) (output wire DPO, SPO, input wire [6:0] A, DPRA, input wire D, WCLK, WE);
    reg [127:0] m = INIT; always @(posedge WCLK) if (WE) m[A] <= D; assign DPO = m[DPRA], SPO = m[A]; endmodule
`default_nettype wire
