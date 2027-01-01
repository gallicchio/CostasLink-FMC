// nocard_core.v - the timing core on a carrier without a card: the bus, the core, and sources inside the FPGA for the stamper to look at. No vendor parts: the simulator runs this file too.
//  800 source of each input, two bits each: 0 the free oscillator's edge (the same for all), 1 the stepped clock's edge, 2 and 3 a pad read back: pads 0 and 1 for the
//      inputs 0 and 1, pads 2 and 3 for the inputs 2 and 3
//  804 the free oscillator is divided by this (6 or more)   808 write: so many fine steps of the stepped clock's phase, signed; read: where it stands   80C [0] stepping
//  810 the stepped clock gives an edge every so many cycles (8 or more)   814 {locked}   818 [3:0]: these pads are driven (else they rest)   81C [3:0] the pads' levels now
//  87C "NOCD": which top this is, for timing_io.c, which lets the pads go when it ends
//  7FFC, on the bus's own clock: reads (31..16) and writes (15..0) lost for want of the station's clock; a write clears it. When that clock has stood still, 818 is 0 again
`default_nettype none
module nocard_core #(parameter NCH = 4, NC = 112, PER = 4, TICKS = 125_000_000, MS = 125_000, LAG = 6, SETTLE = 63) (
    input  wire        bclk, rstn,
    input  wire [15:0] awaddr, input wire awvalid, output wire awready, input wire [31:0] wdata, input wire wvalid, output wire wready,
    output wire [1:0]  bresp, output wire bvalid, input wire bready,
    input  wire [15:0] araddr, input wire arvalid, output wire arready, output wire [31:0] rdata, output wire [1:0] rresp, output wire rvalid, input wire rready,
    input  wire        clk5, clk, free_clk, step_clk, input wire [2:0] locked, input wire [3:0] pad_in, output wire [31:0] bits, output wire [35:0] tap, output reg [3:0] pads_on = 4'd0,
    output reg         ps_go = 1'b0, ps_up = 1'b0, input wire ps_done, output wire second_s, free_ev, step_ev, dead
);
    wire wr_en, rd_en; wire [15:0] addr; wire [31:0] wr_data, rd_core;
    reg [31:0] rb = 32'd0; reg bench = 1'b0; reg [31:0] rq = 32'd0;
    bus_cross u_bus (.bclk(bclk), .rstn(rstn), .awaddr(awaddr), .awvalid(awvalid), .awready(awready), .wdata(wdata), .wvalid(wvalid), .wready(wready), .bresp(bresp), .bvalid(bvalid),
        .bready(bready), .araddr(araddr), .arvalid(arvalid), .arready(arready), .rdata(rdata), .rresp(rresp), .rvalid(rvalid), .rready(rready),
        .clk(clk), .wr_en(wr_en), .rd_en(rd_en), .addr(addr), .wr_data(wr_data), .rd_data(rq));
    clock_alive u_al (.bclk(bclk), .clk(clk), .locked(locked[0]), .dead(dead)); wire dead_s; cdc_sync u_de (.clk(clk), .d(dead), .q(dead_s));
    wire core = addr[15:11] == 5'd0; wire [NCH-1:0] in;
    timing_core #(.NCH(NCH), .NOUT(4), .NC(NC), .PER(PER), .TICKS(TICKS), .MS(MS), .LAG(LAG), .SETTLE(SETTLE)) u_core (.clk5(clk5), .clk(clk), .wr_en(wr_en && core), .rd_en(rd_en && core),
        .addr(addr[11:0]), .wr_data(wr_data), .rd_data(rd_core), .in(in), .bits(bits), .tap(tap), .second_s(second_s));
    reg [15:0] src = 16'd0, fdiv = 16'd97, sdiv = 16'd125; reg signed [15:0] todo = 16'sd0, at = 16'sd0; reg run = 1'b0; wire [2:0] lk; reg [NCH*2-1:0] src2 = 0;
    cdc_sync #(.W(3)) u_lk (.clk(clk), .d(locked), .q(lk)); wire [3:0] pl; cdc_sync #(.W(4)) u_pl (.clk(clk), .d(pad_in), .q(pl));
    always @(posedge clk) begin
        ps_go <= 1'b0; src2 <= src[NCH*2-1:0];
        if (wr_en && addr[15:8] == 8'h08) case (addr[7:0])
            8'h00: src <= wr_data[15:0];
            8'h04: fdiv <= wr_data[15:0];
            8'h08: todo <= wr_data[15:0];
            8'h10: sdiv <= wr_data[15:0];
            8'h18: pads_on <= wr_data[3:0];
            default: ;
        endcase
        else if (!run && todo != 0) begin run <= 1'b1; ps_go <= 1'b1; ps_up <= todo > 0; end
        else if (run && ps_done) begin run <= 1'b0; todo <= todo > 0 ? todo - 16'sd1 : todo + 16'sd1; at <= ps_up ? at + 16'sd1 : at - 16'sd1; end
        if (addr[15:8] != 8'h08) rb <= {16'hDEAD, addr};
        else case (addr[7:0])
            8'h00: rb <= {16'd0, src};
            8'h04: rb <= {16'd0, fdiv};
            8'h08: rb <= {{16{at[15]}}, at};
            8'h0C: rb <= {31'd0, run || todo != 0};
            8'h10: rb <= {16'd0, sdiv};
            8'h14: rb <= {29'd0, lk};
            8'h18: rb <= {28'd0, pads_on};
            8'h1C: rb <= {28'd0, pl};
            8'h7C: rb <= 32'h4E4F_4344;
            default: rb <= {16'hDEAD, addr};
        endcase
        if (dead_s) pads_on <= 4'd0;
        bench <= !core; rq <= bench ? rb : rd_core;
    end
    // ---- the two sources. Their settings stand still while they run
    reg [15:0] fc = 16'd0, sc = 16'd0, fd = 16'd97, sd = 16'd125; wire [15:0] fds, sds;
    cdc_sync #(.W(16)) u_fd (.clk(free_clk), .d(fdiv), .q(fds)); cdc_sync #(.W(16)) u_sd (.clk(step_clk), .d(sdiv), .q(sds));
    (* DONT_TOUCH = "TRUE" *) reg fe = 1'b0; (* DONT_TOUCH = "TRUE" *) reg se = 1'b0;
    always @(posedge free_clk) begin fd <= fds; fc <= (fc + 16'd1 >= fd) ? 16'd0 : fc + 16'd1; fe <= fc < {1'b0, fd[15:1]}; end
    always @(posedge step_clk) begin sd <= sds; sc <= (sc + 16'd1 >= sd) ? 16'd0 : sc + 16'd1; se <= sc < 16'd4; end
    assign free_ev = fe; assign step_ev = se;
    genvar g;
    generate for (g = 0; g < NCH; g = g + 1) begin : m
        in_mux u_m (.s(src2[2*g+1:2*g]), .x({pad_in[(g & 2) + 1], pad_in[g & 2], se, fe}), .y(in[g]));
    end endgenerate
endmodule
`default_nettype wire
