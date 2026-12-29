// quiet.v - after a message, silence until its echoes are over (sim/concept/over_the_air.py).
//
// The air brings copies of a message: from the ground, from a wall. While the message lasts they move its point a little.
// When it has ended they are still under way, and a copy that is strong enough looks like another message: a ghost. No threshold
// can tell the two apart, but a clock can, because a ghost comes only straight after a message, and the protocol sends none there.
//
// So this module counts from the moment that settle.v lets an answer out (go), and puts the idle's answer on the wires from CUT
// clocks after that, while the message is still there, until LEN clocks later. It drives settle.v's `ov`, which every output has
// already: nothing is added to the answer's path, and nothing here can make an answer late.
//
//   clk    250 MHz here. go comes at any time, so it goes through two registers; with the counter and the output's register the cut comes
//          CUT + 3 to CUT + 4 clocks after go. With CUT = 0 that is 12 to 16 ns of answer (simulated over all phases of the clock: settle_check.py).
//          It must come before the message ends, 18 ns after go for one of 20 ns, and it leaves an answer longer than the far side's settling
//          delay (1.6 ns).
//   LEN    how long the echoes last: the longest way round less the direct one, 3.3 ns a metre.
//   on     0: never. The detectors' answer leg shares `ov` and has priority: or them outside, with its own `base`.
`default_nettype none
module quiet #(parameter CUT = 0, LEN = 24, B = 8) (
    input  wire clk, go, on,
    output reg  mute
);
    (* ASYNC_REG = "true" *) reg [1:0] s = 0;
    reg         was = 0;
    reg [B-1:0] n = 0;                               // clocks left: LEN + CUT down to 0
    initial mute = 0;
    always @(posedge clk) begin
        s    <= {s[0], go};
        was  <= s[1];
        if (n != 0)              n <= n - 1'b1;      // a ghost cannot start it again: it is deaf until it has run out
        else if (s[1] & ~was)    n <= LEN + CUT;
        mute <= on & (n != 0) & (n <= LEN);
    end
endmodule
`default_nettype wire
