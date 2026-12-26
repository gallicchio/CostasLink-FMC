# The station's time: stamps, timed edges, 10 MHz, 1 pps, IRIG-B

For the ZCU102 first. It stands beside the bring-up gateware (`../bringup/`) and is not joined to it yet. **Simulated; on no board yet.**

| file | what |
|---|---|
| `rtl/timing_core.v` | all of it with its registers (the map is at its head) |
| `rtl/timebase.v` | seconds and ticks of 8 ns; set, slip, keep |
| `rtl/tdc_line.v`, `tdc_chan.v` | the delay line: a chain of 112 CARRY8, 448 taps, a picture every 2 ns; the edge found, the ones counted |
| `rtl/tdc_cal.v` | what each count is worth, from the code density of edges that come at random; the table is changed in one piece while stamps go on |
| `rtl/stamps.v` | second, tick and 1/2^18 of a tick (0.03 ps); one memory of 4095 stamps for all inputs, which fills up and stops, so it has no gaps |
| `rtl/out_chan.v` | an output: a square wave (10 MHz, 1 pps), 125 or 250 MHz, IRIG-B, or single edges from a queue of 16, to 1 ns and a fine step |
| `rtl/irig_tx.v`, `irig_rx.v` | IRIG-B out, with its calendar, and in; the DC form, format B |
| `rtl/bus_cross.v` | the processor's bus on a clock that never stops; the registers on the station's, which may |
| `sw/timing.py`, `timing_io.c` | the program, and its small helper on the board |
| `tb/` | `tsim.cpp`, the simulator, which knows when every edge truly came; `test_timing.py`, twelve tests |
| `nocard/` | the ZCU102 without a card |

    gateware/timing/tb/build.sh; python3 gateware/timing/tb/test_timing.py

## What the tests show, and what they cannot

| block | shown in simulation | not shown |
|---|---|---|
| stamper | every stamp against its edge's true time, over all four pictures in a tick and over the seconds' borders; the four lines agree; taps out of order do no harm | the taps' real widths and places, noise, a register that cannot decide |
| calibration | the histogram holds every edge, the table is its running sum, stamps go on meanwhile | how well a free oscillator covers the line on a board; temperature |
| outputs | each mode's edges against the time asked for, to 0.01 ps of the model; all modes leave at the same time; late edges are dropped and counted | the serializer and the fine delay (models), the pads, jitter |
| IRIG-B | the pad's pulses, one by one, against a frame written from the format's table, over midnight, a plain and a leap year; back in through the reader; the edge's stamp found | another maker's IRIG-B; a cable; the card's comparators and drivers |
| bus | a stopped clock gives DEAD and the bus lives | the processor |

The model of the line, the serializer and the pads is by the same author as the gateware.
