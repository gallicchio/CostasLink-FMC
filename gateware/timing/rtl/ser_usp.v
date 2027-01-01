// ser_usp.v - UltraScale+: eight bits a tick to a pad at 1 Gb/s, then 512 steps of a few ps (ODELAYE3, not trimmed against temperature: the stamper measures what a step is). The pad's level comes back.
// `dead` needs no clock: with the station's clock gone the serializer holds its last bit for ever, so the pad is let go (clock_alive.v).
`default_nettype none
module ser_usp (input wire clk5, clk, rst, on, dead, input wire [7:0] bits, input wire [8:0] tap, output wire back, inout wire pad);
    wire oq, od, t; reg [8:0] tq = 9'd0; reg ld = 1'b0; reg [2:0] w = 3'd0; reg rst1 = 1'b1, off = 1'b1;
    // the new number stands before LOAD and after it
    always @(posedge clk) begin
        rst1 <= rst; ld <= w[1]; w <= {w[1:0], 1'b0};
        if (w == 3'd0 && tap != tq) begin tq <= tap; w[0] <= 1'b1; end
    end
    always @(posedge clk or posedge dead) if (dead) off <= 1'b1; else off <= ~on;
    OSERDESE3 #(.DATA_WIDTH(8), .INIT(1'b0), .SIM_DEVICE("ULTRASCALE_PLUS")) u_s (.OQ(oq), .T_OUT(t), .CLK(clk5), .CLKDIV(clk), .D(bits), .RST(rst1), .T(off));
    ODELAYE3 #(.CASCADE("NONE"), .DELAY_FORMAT("COUNT"), .DELAY_TYPE("VAR_LOAD"), .DELAY_VALUE(0), .REFCLK_FREQUENCY(300.0), .UPDATE_MODE("ASYNC"), .SIM_DEVICE("ULTRASCALE_PLUS")) u_d
        (.DATAOUT(od), .ODATAIN(oq), .CLK(clk), .CNTVALUEIN(tq), .LOAD(ld), .CE(1'b0), .INC(1'b0), .EN_VTC(1'b0), .RST(rst1), .CASC_IN(1'b0), .CASC_RETURN(1'b0), .CASC_OUT(), .CNTVALUEOUT());
    IOBUF u_b (.I(od), .O(back), .T(t), .IO(pad));
endmodule
`default_nettype wire
