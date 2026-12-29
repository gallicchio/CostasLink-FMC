# The clockless path through each carrier's FPGA, by Vivado's timing analysis (2026-11-25)

**These are a tool's figures, not measurements.** Vivado 2022.1 placed and routed `gateware/fastpath/fastpath.v` on
each carrier site from the constraint file `gen/fmc_pins.py` writes for it, and its static timing analysis gave the
delay from input pin to output pin. Test 2 of the plan measures the same paths on the bench.
`python3 tools/fastpath_timing.py` remakes every row.

## What was timed

One module's clockless logic, with no clock in any path:

* eight window comparators and two detectors arrive as LVDS pairs, terminated on the chip;
* each trigger line is a 256-entry table of the eight comparators (**the challenge leg**);
* each of the eight transmit pairs (LVDS outputs) is another such table, overridden by the detectors (**the answer
  leg**, and the radio's own turnaround).

The tables are fixed patterns with no structure, so the tools cannot simplify them: this is what a table of that
size costs when it can hold any function. Every path was constrained to 1 ns so that the tools worked on all of
them. The pins are the ones the module uses on that site: the challenge leg in one bank and the answer leg in
another (PLAN.md 3.1).

## Results

Input pin to output pin, in nanoseconds. "Slow" is the slow process corner at the worst temperature and voltage,
"fast" the fast corner: a real board at room temperature is between them.

| carrier site | FPGA | challenge leg: comparators to triggers | answer leg: detectors to transmit pairs | comparators to transmit pairs (crosses banks) |
|---|---|---|---|---|
| ZCU102 J5 | XCZU9EG-2 | slow 4.0; fast 1.5 to 1.6 | slow 3.8 to 4.1; fast 1.7 to 1.9 | slow 4.2 to 4.4; fast 1.7 to 2.0 |
| ZCU102 J4 | XCZU9EG-2 | slow 4.0 to 4.2; fast 1.6 | slow 3.8 to 4.3; fast 1.7 to 1.9 | slow 4.2 to 4.6; fast 1.8 to 1.9 |
| ZC706 J5 (LPC) | XC7Z045-2 | slow 6.4; fast 2.6 to 2.9 | slow 4.6 to 6.3; fast 2.1 to 3.1 | slow 6.3 to 6.6; fast 2.7 to 3.0 |
| ZC706 J37 (HPC) | XC7Z045-2 | slow 6.2 to 6.4; fast 2.6 to 2.8 | slow 5.1 to 6.1; fast 2.1 to 2.6 | slow 6.3 to 6.8; fast 2.9 to 3.2 |
| ZedBoard | XC7Z020-1 | slow 8.2 to 8.3; fast 2.6 to 2.7 | slow 6.1 to 7.9; fast 2.0 to 2.8 | slow 8.2 to 8.8; fast 2.4 to 2.9 |
| a Kria K26, two fast banks chosen by the script | XCK26-2LV | slow 4.3 to 4.6; fast 1.6 to 1.7 | slow 4.0 to 4.2; fast 1.7 to 1.8 | slow 4.6 to 4.8; fast 1.8 to 2.0 |

(`build/fastpath/<site>/delays.txt`.)

The five FMC rows are the run of 2026-11-27, after the connector's pins were reassigned so that every comparator
pair reaches its pads without crossing another (DESIGN_NOTES.md 18.3: the window pairs and the sign pair moved
within LA00 to LA10, each still in the bank it was in). Against the rows of 2026-11-25 nothing moved by more than
0.2 ns on the ZCU102 or the ZC706 (the ZCU102's answer leg is 0.05 ns faster at both corners). The ZedBoard's
slowest answer path is 1 ns slower at the slow corner (7.9 against 6.9 ns). The K26 row has no FMC pins in it and
was not run again.

## The settle strobe: a requirement (2026-12-28)

`gateware/fastpath/fastpath.v` is a plain look-up table: its outputs follow the comparators at every moment, also while
only some of them have switched. The rows above are for that table. What it does with a half-settled pattern was simulated in
`sim/concept/snr_needed.py`:

| | 3 x 3 grid | 5 x 5 grid |
|---|---|---|
| a wrong pattern passes through, without noise, for | 0.08 ns | 0.85 ns: a move of two steps crosses two thresholds |
| shortest strobe for one wrong decision in 1e9, the idle at 25 dB | 1.0 ns | **1.6 ns** |
| the same, the idle at 38 dB (the lab) | 0.3 ns | **1.0 ns** |

* **The 5 x 5 grid needs a settle strobe before its decision is taken.** The first comparator to switch starts a delay, and the
  table's output is let through at its end. The delay is a setting: 1.6 ns at 25 dB, 1.0 ns at 38 dB (both ratios are the idle over
  the noise in 200 MHz), plus any lateness of one comparator's path against another's.
* **The 3 x 3 grid can do without one while the comparators' paths match to 0.3 ns.** A wrong pattern of 0.3 ns arrives at a far
  receiver at 0.21 of its height, and a threshold is half a step away. The routed paths spread by 0.2 to 0.4 ns at the slow corner,
  so the match has to be held by a constraint and read off each build.
* The strobe comes on top of the delays above. It also stops most false events: 1 ns is worth 1.8 dB of signal to noise, 2 ns 3.0 dB.
* It is not written yet.

## Reading them

* **The ZedBoard row checks the method.** Its chip is the PYNQ-Z2's family and grade, and its 8.2 to 8.8 ns at the
  slow corner is what Vivado gave rev A's own clockless path on the PYNQ-Z2 (8.5 to 9.3 ns within one bank,
  `bringup/LATENCY.md`). Rev A's bench then measured that path at 5.0 to 6.25 ns at room temperature: 0.6 to 0.67
  of the slow-corner figure.
* **Scaled the same way, either leg on a ZCU102 is about 2.5 to 2.8 ns at room temperature**, and on a ZC706 about
  3 to 4.4 ns. That is an estimate from one board's ratio, on another family.
* **Crossing from one bank to the next costs 0.1 to 0.4 ns on a ZCU102** (comparators to transmit pairs against
  either leg alone), far from the 3.5 to 4 ns rev A lost crossing its die: these two banks are neighbours. The
  two legs the protocol needs do not cross at all.
* **The ZCU102's second site, where the answer leg is spread over three banks, loses about 0.2 ns** against the
  first site. A second module there is not handicapped.
* **A Kria K26 is the ZCU102 to within 0.3 ns.** It has no FMC map yet (our carrier will make one), so its run
  (`gateware/fastpath/run_k26.tcl`) put the challenge leg in bank 66 and the answer leg in bank 65. A carrier's
  real pin choice could move it by a few tenths either way.
* **An LVDS output is no slower than a single-ended one.** The first form of the interface drove the modulator
  from eight single-ended lines, and the same paths were then 3.9 to 4.2 ns on the ZCU102 and 7.5 to 9.2 ns on the
  ZedBoard.
* **Where the ZCU102's 3.9 ns goes** (one path, slow corner, first form): the differential input buffer 0.7 ns;
  routing to the table 1.1 ns; the table itself (a LUT and two multiplexers) 0.2 ns; routing to the output 1.0 ns;
  the output buffer 0.9 ns. More than half is routing between the I/O ring and the logic, which a larger or smaller
  table would not change.

## Not done

* Two modules on one ZCU102 with a function of both modules' comparators.
* The settle strobe (delay elements in the I/O ring; PLAN.md section 5, and above): its delay is a setting, added to these.
* A measurement.
