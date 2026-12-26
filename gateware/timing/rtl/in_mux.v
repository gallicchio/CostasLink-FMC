// in_mux.v - one lookup table before the chain: which source
`default_nettype none
module in_mux (input wire [1:0] s, input wire [3:0] x, output wire y);
`ifdef SYNTHESIS
    (* DONT_TOUCH = "TRUE" *) LUT6 #(.INIT(64'hFF00F0F0CCCCAAAA)) u (.O(y), .I0(x[0]), .I1(x[1]), .I2(x[2]), .I3(x[3]), .I4(s[0]), .I5(s[1]));
`else
    assign y = x[s];
`endif
endmodule
`default_nettype wire
