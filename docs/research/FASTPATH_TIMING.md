# The clockless path through each carrier's FPGA, by Vivado's timing analysis (2026-11-25)

**These are a tool's figures, not measurements.** What a real chip does with the same kind of path was measured on 2026-12-29 ("On a real chip", below): 0.71 to 0.73 of the slow corner. Vivado 2022.1 placed and routed `gateware/fastpath/fastpath.v` on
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
`sim/concept/snr_needed.py` (run again on 2026-12-29 with the arms as now built, `sim/baseband.py`):

| | 3 x 3 grid | 5 x 5 grid |
|---|---|---|
| a wrong pattern passes through, without noise, for | 0.09 ns | 0.69 ns: a move of two steps crosses two thresholds |
| shortest strobe for one wrong decision in 1e9, the idle at 30 dB | 0.5 ns | **0.9 ns** |
| the same, the idle at 38 dB (the lab) | 0.3 ns | **0.8 ns** |
| wrong decisions with 1 ns, the idle at 25 dB | 1e-11 | 3e-7 |

* **The 5 x 5 grid needs a settle strobe before its decision is taken.** The first comparator to switch starts a delay, and the
  table's output is let through at its end. The delay is a setting: 0.9 ns at 30 dB, 0.8 ns at 38 dB (both ratios are the idle over
  the noise in 200 MHz), plus any lateness of one comparator's path against another's, 0.2 to 0.4 ns: 1.0 to 1.6 ns in all.
* **The 3 x 3 grid can do without one while the comparators' paths match to 0.3 ns.** A wrong pattern of 0.3 ns arrives at a far
  receiver at 0.26 of its height, and a threshold is half a step away. The routed paths spread by 0.2 to 0.4 ns at the slow corner,
  so the match has to be held by a constraint and read off each build.
* The strobe comes on top of the delays above. It also stops most false events: 1 ns is worth 2.0 dB of signal to noise, 2 ns 3.2 dB.
* It is written: next section.

## The settle strobe, written (2026-12-28)

`gateware/fastpath/settle.v`, between the table and the pins. No clock: a chain of up to 24 gates is the timer.

* **It starts when the signal leaves the idle's own window**, the four thresholds round the idle (IW2, IW3, QW2, QW3). It clears at once when the signal
  comes back, so a short peak of noise never gets to the end.
* **At its end the table's answer is held and let out, until the signal is back at the idle.** So the windows that it crosses on its way back do not show either.
* **The table works while the chain runs**, so the wait replaces the table's delay instead of adding to it. `plain` = 1 takes the chain out: the table's output at every moment.
* **The delay is a setting in gates; a ring turns it into nanoseconds.** With `ring` = 1 the chain feeds itself, and a counter reads its period. The period is the chain's own delay at that
  setting plus one constant (the way back round), so the difference between two settings is the delay between them on that chip at that temperature. Without this the same setting is twice as long in a slow chip as in a fast one.
* The detectors' answer leg goes past it (`ov`).

**Simulated with the concept model's noisy messages** (`gateware/fastpath/settle_check.py 60`, 11 s; a gate with its wire taken as 0.15 ns, the table as 0.45), 5 x 5 grid, 1440 messages a row:

| | idle 25 dB: another message showed | idle 38 dB |
|---|---|---|
| the plain table | 702 | 488 |
| 9 gates, the pattern still for 0.9 ns when it is taken | 0 | 0 |
| 11 gates, 1.2 ns | 0 | 0 |
| 13 gates, 1.5 ns | 0 | 0 |

On the 3 x 3 grid at 25 dB the plain table was wrong in 3 of 480, and with 7 gates (0.6 ns) in none. In 60 us of noise alone on an idle of 17 dB (much too weak, so that there is something to count)
the plain table gave 946 false answers, 9 gates 27, 13 gates none.

**Placed and routed on the ZCU102's J5** (`run_settle.tcl`; every setting in `settle_zcu102_j5.txt`), input pin to trigger pin:

| | slow corner | fast corner |
|---|---|---|
| the plain table, through this module | 4.6 ns | 1.9 ns |
| 6 gates | 5.9 | 2.5 |
| 12 gates | 7.4 | 3.2 |
| 24 gates | 10.0 | 4.5 |
| one gate more | 0.24 | 0.11 |

* The module costs the plain table one gate more: up to 0.6 ns at the slow corner against the rows above.
* **The routed netlist, simulated with Vivado's delays on every gate and wire** (`settle_routed.py`, 40 s), takes all of 192 noisy 5 x 5 messages at 25 dB: from 6 gates up at the slow corner, from 10 at the
  fast one (8 there lose 3). The plain table shows another message for up to 0.6 ns at both. Too few gates are worse than none: the wrong pattern is then held for the whole message.
* So the 5 x 5 grid's answer comes 1.0 to 1.6 ns after the plain table's, as the budget has it.
* On the ZedBoard a gate costs 0.80 ns (slow) or 0.28 (fast), so two to six gates are enough there (`settle_zedboard.txt`; not simulated after routing).

### Silence after an answer (`quiet.v`, 2026-12-29)

A message's echoes are still under way when it ends, and a strong one looks like another message (`sim/concept/NOTES.md` section 5). No threshold can tell them apart, but a clock can: a ghost comes only
straight after a message.

* **`gateware/fastpath/quiet.v` drives `ov`, the input that every output has already.** It sees `go` through two registers, cuts the answer 12 to 16 ns after it began, and keeps the idle's answer
  on the wires for 24 clocks of 250 MHz (96 ns). Nothing is added to the answer's path, so the turnaround does not change. A ghost cannot start it again.
* 12 registers, 5 tables and 2 carry chains (yosys).
* **Simulated** with the 3 x 3 grid at 38 dB and one echo, thresholds set on the messages, 128 messages a row (`settle_check.py`):

| echo | answered twice, without | with `quiet.v` |
|---|---|---|
| -11 dB, 9 ns late | 0 | 0 |
| -8 dB, 4 ns late | 16 | **0** |
| -8 dB, 18 ns late | 32 | **0** |

* **It does not cure thresholds set on the idle alone**: at -11 dB 32 of 128 messages then showed another pattern while they lasted, with it or without. Set them on received messages.
* The answer is now 12 to 16 ns long and not 20. The far side needs 1.6 ns of settling delay and its own edge, so that is long enough.

### A table that software fills (`answers.v`, 2026-12-29)

Until then every figure here was taken with fixed tables, on the word that a table that can be filled costs the same. A link needs one that can: which answer belongs to which message is what the experiment chooses.

* **`gateware/fastpath/answers.v`**: 256 words, one for each pattern of the eight comparators, in memory made of logic cells (eight cells a bit). It is read with no clock, as a fixed table is, and written at an address of its own.
  After configuration every word is the one at rest, so an empty table answers nothing.
* **`fastpath_link.v`** is the whole way of an answer: this table, `settle.v`, `quiet.v` and the detectors' leg past them. **Placed and routed on the ZCU102's J5** (`run_settle.tcl ... link`; every setting in `link_zcu102_j5.txt`):

| comparator pin to transmit pin | fixed tables, slow corner / fast | filled by software |
|---|---|---|
| the table alone | 4.57 / 1.84 ns | 4.74 / 1.79 |
| 11 gates of settling | 7.00 / 3.04 | 7.33 / 3.11 |
| detector pin to transmit pin | 4.10 / 1.76 | 4.36 / 1.87 |

* So it costs **0.1 to 0.3 ns at the slow corner**. The two were also placed apart from one another, so a part of that is chance.
* **On the real chip** (`chip/run_chip.py --memory`, `chip/measured_memory.json`): the table takes 0.21 to 0.38 ns where the fixed ones took 0.11 to 0.37 (placed apart, so the difference is partly the wires'). All 1024 entries that the scope can see were right, with two different fillings.
* **It may be filled while the link runs**: 6496 writes to other entries moved the one being read in none of 59 million looks (the scope moved through 4 ns in steps of 36 ps). The entry being read changes at once, of course; so the idle's own is written with the transmitter off.
* **Simulated** (`link_check.py`, 5 x 5 grid, idle at 25 dB, 13 gates): an empty table answered none of 480 messages; a filled one gave each of 480 its own word; a second one loaded word by word while messages came gave the old word or the new and
  nothing else; one wrong word was found each time.
* A 7-series chip has no memory cell of 256 x 1 with a second address: there `SEVEN = 1` takes two of 128 x 1 and a gate. Both forms give the same answers with Xilinx's own models of the memories (`gateware/fastpath/answers_check.py`: 2524 looks, four planted faults seen).
* **Inside the bring-up core** (`gateware/bringup/rtl/fast_answer.v`, on with the core's parameter `FAST`): the table, the settling delay and a counter that times the card as a ring (`gateware/bringup/README.md`). Simulated, and built for the ZCU102: 4.90 ns pin to pin at the slow corner and 1.93 at the fast one, with the whole core around it (`gateware/bringup/zcu102/zcu_fast.xdc`). For the ZedBoard 10.35 and 2.68 ns, against 8.2 to 8.8 for its fixed tables above: two memories, a gate and the
  settling's gates, at 0.8 ns each. It has run on no card.

## On a real chip (measured, 2026-12-29)

`settle.v`, `quiet.v` and tables of the same kind ran in the ZU9EG of a ZCU102 with no card (`gateware/fastpath/chip/`: `chip_core.v`, `run_chip.py`; the numbers in `measured.json`). Registers play
the eight comparators, in steps of 12 ps, and an oscilloscope made of registers draws the nets: the same 256 ns again and again, looked at 12 ps later each time, 256 looks a point. A run takes half a
minute and repeats to 5 ps. The chip stood at about 30 C. `run_chip.py --sim` runs the same steps against a simulated board.

| | measured | Vivado, slow corner | fast corner | measured / slow |
|---|---|---|---|---|
| a long way round, mostly wire | 3.89 ns | 5.50 | 3.70 | 0.71 |
| out of a pin and back in, two pins (SSTL at 1.2 V, not the card's LVDS) | 3.70, 3.72 | 5.23, 5.22 | 3.48, 3.51 | 0.71 |
| the chain, each gate more | 0.169 | 0.232 | 0.158 | 0.73 |
| the chain, 2, 12 and 24 gates | 0.43, 2.19, 3.94 | 0.51, 2.95, 5.30 | 0.37, 2.04, 3.64 | 0.85, 0.74, 0.74 |
| four outputs' tables | 0.11, 0.17, 0.24, 0.37 | 0.10, 0.25, 0.34, 0.53 | 0.14, 0.21, 0.30, 0.40 | too short to say |

(Each is less the comparator's own net, and in doubt by about 0.05 ns, because the scope's clock does not reach all its registers at the same moment. So the short delays say nothing about a ratio.
The chain is 0.053 ns and 0.73 of Vivado's slow corner, to 13 ps rms over all 24 lengths, which is why its shortest settings look slower than the rest.)

* **This chip is 5 to 7 % slower than Vivado's fast corner and takes 0.71 to 0.73 of its slow one**: by its gates, its wires and its pins. So the ZCU102's 4.2 to 4.6 ns become 3.0 to 3.4 at room temperature.
* **A second chip says the same** (the lab's other ZCU102, the same evening, `chip/measured_board1.json`): 0.70 to 0.73 of the slow corner; its long way round is 0.5 % slower and its gates are 2.4 % faster (0.165 ns each for 0.169). Two chips, both near 30 C: what a hot one does is not measured.
* **The settling delay does what it is for.** Two comparators that switch 0.7 ns apart make an output that should stay quiet say the wrong thing for 0.58 ns through the plain table. Behind 12 gates it does
  not move in any of 256 looks. A wrong pattern gets out if it lasts 0.6 ns with 4 gates, 1.2 with 8, 2.1 with 12 (steps of 0.1); a lone peak of noise 0.80, 1.45 and 2.3 ns.
* **`quiet.v` works**: a ghost 4 ns after a message is answered without it and not with it. Silence began 14 ns after go.
* **The idle's pattern was wrong until this day, and the numbers above are the second run's.** The modules took the idle for 0x33, as if every comparator watched a positive leg. IW1, IW2, QW1 and QW2 watch
  the negative legs (`docs/INTERFACES.md`, Polarity), so with I one step up and Q in the middle all eight lines are low: 0x00. With 0x33 the chain would never have been cleared on a real card, and nothing answered. No check had
  seen it, because each took the same pattern from the same place; the ring's test did, whose lines come from the card's netlist. All of them now take the pattern from there. The two runs agree to 25 ps.
* **The ring counted double, and is mended.** `away` reaches the gates up to 0.4 ns apart. When go cleared the chain, the last gate was cleared first, saw the one in front of it still up, and rose again:
  two edges a turn, and a calibration wrong by a factor of two. Now the clear holds until every gate is down (`hold` in `settle.v`). The ring's period less the scope's delay is then the same for every
  length, 1.23 to 1.25 ns from 12 gates on. The simulation had equal wires and could not show it; `settle_check.py` now has a chip with unequal ones, on which the old module fails.
* **For the same reason a return to the idle must last 0.35 to 0.5 ns, as the build goes, to clear all 24 gates.** In simulated noise that makes 9 % more false answers behind 1 ns of waiting and 25 % behind 1.3 ns (idle at 17 dB), as if the signal were less than 0.1 dB weaker: nothing to change.
* **With one gate nothing is answered**: go comes before the table does, and what is held is still the idle's. The shortest setting has to be longer than the table.

## Reading them

* **The ZedBoard row checks the method.** Its chip is the PYNQ-Z2's family and grade, and its 8.2 to 8.8 ns at the
  slow corner is what Vivado gave rev A's own clockless path on the PYNQ-Z2 (8.5 to 9.3 ns within one bank,
  `bringup/LATENCY.md`). Rev A's bench then measured that path at 5.0 to 6.25 ns at room temperature: 0.6 to 0.67
  of the slow-corner figure.
* **Either leg on a ZCU102 is about 2.8 to 3.0 ns at room temperature**, by the ratio measured on its own chip (above). On a ZC706 it is about
  3 to 4.4 ns by the PYNQ-Z2's ratio, which is that family's: an estimate.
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
* The same measurement from pin to pin through LVDS buffers, with the card or a loop on the connector.
