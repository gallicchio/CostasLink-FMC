// tdc_line.v - the delay line: the input runs up a chain of carries, and the clock of 500 MHz takes a picture of how far it has come. PER of the 8 carries of each CARRY8 are looked at.
// For UltraScale+. Without SYNTHESIS it is a model: tap widths that differ by large factors, neighbours out of order, one wide step, as real chains have them. The chain must be longer
// than a period of the clock in the fastest silicon: NC carries of 8 bits. The registers sit beside their carries.
`default_nettype none
`ifndef SYNTHESIS
`timescale 1ps/1fs
`endif
module tdc_line #(parameter NC = 112, PER = 4, SEED = 1) (input wire clk5, in, output wire [NC*PER-1:0] q);
    localparam N = NC * PER;
`ifdef SYNTHESIS
    (* DONT_TOUCH = "TRUE" *) wire [NC*8-1:0] co;
    (* DONT_TOUCH = "TRUE" *) reg [N-1:0] r = {N{1'b0}};
    genvar g, b;
    generate for (g = 0; g < NC; g = g + 1) begin : c
        wire ci; if (g == 0) assign ci = in; else assign ci = co[8*g-1];
        (* DONT_TOUCH = "TRUE" *) CARRY8 #(.CARRY_TYPE("SINGLE_CY8")) u (.CI(ci), .CI_TOP(1'b0), .DI(8'h00), .S(8'hFF), .O(), .CO(co[8*g+7:8*g]));
        for (b = 0; b < PER; b = b + 1) begin : t
            always @(posedge clk5) r[g*PER+b] <= co[8*g + (b+1)*8/PER - 1];
        end
    end endgenerate
    assign q = r;
`else
    // the model works from the times of the input's last changes: a tap shows what the input was `late` ps ago
    reg [N-1:0] r = {N{1'b0}}; real late [0:N-1]; real sum, w, t0 = -1.0e9, t1 = -1.0e9, t2 = -1.0e9, back; integer i, seed; reg was = 1'b0;
    initial begin
        seed = SEED; sum = 10.0;
        for (i = 0; i < N; i = i + 1) begin
            w = ($unsigned($random(seed)) % 1000) / 1000.0;                      // 0..1
            w = 12.0 * w * w + (i % PER == 0 ? 3.0 : 0.0) + (i == 60 * PER ? 25.0 : 0.0);           // 4.8 ps on average; one wide step where the clock's region ends
            sum = sum + w; late[i] = sum;
        end
        for (i = 3; i < N; i = i + 7) late[i] = late[i] - 9.0;                   // out of order: bubbles
    end
    always @(in) if (in != was) begin was = in; t2 = t1; t1 = t0; t0 = $realtime; end
    always @(posedge clk5) begin
        back = $realtime;
        if (back - t0 > 8000.0) r <= {N{was}};                                    // nothing on its way
        else for (i = 0; i < N; i = i + 1) r[i] <= (back - late[i] >= t0) ? was : (back - late[i] >= t1) ? ~was : (back - late[i] >= t2) ? was : ~was;
    end
    assign q = r;
`endif
endmodule
`default_nettype wire
