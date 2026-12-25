// spi_engine.v - the module's serial bus: one frame of 1 to 80 bits, most significant first, clock resting low.
//
// The select is not a wire of its own. The I2C expander U1202 holds the address of one of eight parts, and the strobe asserts that part's select while it is
// high (docs/DESIGN_NOTES.md 3). Two kinds of part hang on the bus:
//   framed parts (synthesizers, DACs, both ADCs): the strobe is high over the whole frame. FRAME = 1.
//   the attenuators PE43711: they shift on every clock and are transparent while their latch line is high, so the bits go out with the strobe low and the
//   strobe is pulsed afterwards. FRAME = 0.
// FALLING = 0: the part takes a bit on the clock's rise, so data change on its fall (MAX2871, PE43711, ADS7953, AD9251).
// FALLING = 1: the part takes a bit on the clock's fall, so data change on its rise (DAC60508, DAC8551).
// What comes back is taken at the end of each bit, as the next edge leaves this chip: a part answers up to 75 ns after the edge that asks (the clock behind
// 330 ohm rises in 40 ns), and it holds its bit until it sees the next one.
// RELEASE: so many bits at the end of the frame are read on the data line itself, which this side lets go (the AD9251 has one line for both ways).
// HALF: half a clock period in cycles of clk. The bus is good for 5 MHz (sim/slow_lines.py): a smaller HALF than MIN_HALF is raised to it.
`default_nettype none
module spi_engine #(parameter MIN_HALF = 10) (
    input  wire        clk, rstn,
    input  wire        start,           // ignored while busy
    input  wire [79:0] data,            // the frame, right-aligned
    input  wire [6:0]  bits,            // 1 to 80; anything else does nothing
    input  wire        falling, frame,
    input  wire [6:0]  rel,
    input  wire [7:0]  half,
    output reg         busy = 1'b0,
    output reg         done = 1'b0,     // one cycle at the end
    output reg  [79:0] back = 80'd0,    // what came on MISO, or on the data line in the released bits; right-aligned
    output reg         sclk = 1'b0, mosi = 1'b0, mosi_oe = 1'b1, strobe = 1'b0,
    input  wire        miso, mosi_in
);
    localparam IDLE = 3'd0, LEAD = 3'd1, A = 3'd2, B = 3'd3, TAIL = 3'd4, PULSE = 3'd5, GAP = 3'd6;
    reg [2:0]  st = IDLE;
    reg [79:0] sh = 80'd0;
    reg [6:0]  left = 7'd0, relq = 7'd0;
    reg        fall = 1'b0, frm = 1'b0;
    reg [7:0]  h = 8'd0, cnt = 8'd0;
    reg [1:0]  mi = 2'b00, di = 2'b00;
    always @(posedge clk) begin mi <= {mi[0], miso}; di <= {di[0], mosi_in}; end
    wire tick = (cnt == 8'd0);
    wire good = (bits != 7'd0) && (bits <= 7'd80);
    always @(posedge clk) begin
        done <= 1'b0;
        cnt <= tick ? h : cnt - 8'd1;
        case (st)
        IDLE: if (start && good) begin
            sh <= data << (7'd80 - bits); left <= bits; relq <= rel; fall <= falling; frm <= frame;
            h <= (half < MIN_HALF ? MIN_HALF[7:0] : half) - 8'd1; cnt <= (half < MIN_HALF ? MIN_HALF[7:0] : half) - 8'd1;
            back <= 80'd0; busy <= 1'b1; strobe <= frame; st <= LEAD;
            mosi <= falling ? 1'b0 : data[bits - 7'd1];
        end
        LEAD: if (tick) begin            // half a period from the select to the first edge
            st <= A;
            if (fall) begin sclk <= 1'b1; mosi <= sh[79]; end
        end
        A: if (tick) begin               // the middle of the bit
            sclk <= ~fall; st <= B;
        end
        B: if (tick) begin               // its end: take what came, put the next bit on
            back <= {back[78:0], mosi_oe ? mi[1] : di[1]};
            sh <= {sh[78:0], 1'b0}; left <= left - 7'd1;
            if (left == 7'd1) begin sclk <= 1'b0; st <= TAIL; end
            else begin sclk <= fall; mosi <= sh[78]; st <= A; if (left - 7'd1 <= relq) mosi_oe <= 1'b0; end
        end
        TAIL: if (tick) begin
            strobe <= ~frm; mosi_oe <= 1'b1; st <= frm ? GAP : PULSE;
        end
        PULSE: if (tick) begin strobe <= 1'b0; st <= GAP; end
        GAP: if (tick) begin             // the selects rest between two frames
            busy <= 1'b0; done <= 1'b1; st <= IDLE; mosi <= 1'b0;
        end
        default: st <= IDLE;
        endcase
        if (!rstn) begin st <= IDLE; busy <= 1'b0; sclk <= 1'b0; mosi <= 1'b0; mosi_oe <= 1'b1; strobe <= 1'b0; end
    end
endmodule
`default_nettype wire
