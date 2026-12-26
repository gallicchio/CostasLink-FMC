# The station's time: stamps, timed edges, 10 MHz, 1 pps, IRIG-B

For the ZCU102 first. `nocard/` is it alone, for a board without the card; `zcu102/` is it beside the bring-up gateware (`../bringup/`), for the card on J5. **The core has run on a bare ZCU102 on 2026-12-26 (`nocard/BOARD_TEST.md` has the numbers): one stamp is good to about 5 ps rms, an edge placed at a random time to 12 ps rms. The card's build has run on nothing.**

| file | what |
|---|---|
| `rtl/timing_core.v` | all of it with its registers (the map is at its head) |
| `rtl/timebase.v` | seconds and ticks of 8 ns; set, slip, keep |
| `rtl/tdc_line.v`, `tdc_chan.v` | the delay line: a chain of 112 CARRY8, 448 taps, a picture every 2 ns; the edge found, the ones counted |
| `rtl/tdc_cal.v` | what each count is worth, from the code density of edges that come at random; the table is changed in one piece while stamps go on |
| `rtl/stamps.v` | second, tick and 1/2^18 of a tick (0.03 ps); one memory of 4095 stamps for all inputs, which fills up and stops, so it has no gaps |
| `rtl/out_chan.v` | an output: a square wave (10 MHz, 1 pps), 125 or 250 MHz, IRIG-B, or single edges from a queue of 16, to 1 ns and a fine step |
| `rtl/irig_tx.v`, `irig_rx.v` | IRIG-B out, with its calendar, and in; the DC form, format B |
| `rtl/bus_cross.v`, `axil_split.v` | the processor's bus on a clock that never stops, the registers on the station's, which may; two cores on one bus |
| `rtl/card_rev.v` | which revision of the card is there, and so which lines may be driven (`docs/TIME_TRANSFER_OPTIONS.md` 10.5). Simulated alone (`tb/tb_rev.v`); in no build yet |
| `rtl/ser_usp.v`, `in_mux.v` | the pads of the UltraScale+: 1 ns steps, then 512 fine ones; the choice of an input's source |
| `sw/timing.py`, `timing_io.c` | the program, and its small helper on the board |
| `tb/` | `tsim.cpp`, the simulator, which knows when every edge truly came; `test_timing.py`, thirteen tests; `test_faults.py`, the same tests on gateware with one line made wrong at a time; `tb_split.v`, the two cores' bus |
| `nocard/` | the ZCU102 without a card: `build.tcl`; `listen.tcl`, which only listens on four FMC pins; `run_timing.py`, the steps on the board, or in the simulator with `--sim build/timing_sim`; **`BOARD_TEST.md`, the test on a bare ZCU102 step by step, with every pin it touches** |
| `zcu102/` | the card's build: both cores; the stamper on the seven jacks, the edges on the six; the station's time from the card's 25 MHz |

    gateware/timing/tb/build.sh; python3 gateware/timing/tb/test_timing.py
    PER=8 SIM_OUT=$PWD/build/timing_sim8 gateware/timing/tb/build.sh      the variant that looks at all eight taps of a CARRY8; run_timing.py --sim takes the folder

## What the tests show, and what they cannot

| block | shown in simulation | not shown |
|---|---|---|
| stamper | every stamp against its edge's true time, over all four pictures in a tick and over the seconds' borders; the four lines agree; taps out of order do no harm | the taps' real widths and places, noise, a register that cannot decide |
| calibration | the histogram holds every edge, the table is its running sum, stamps go on meanwhile | how well a free oscillator covers the line on a board; temperature |
| outputs | each mode's edges against the time asked for, to 0.01 ps of the model; all modes leave at the same time; late edges are dropped and counted | the serializer and the fine delay (models), the pads, jitter |
| IRIG-B | the pad's pulses, one by one, against a frame written from the format's table, over midnight, a plain and a leap year; back in through the reader; the edge's stamp found | another maker's IRIG-B; a cable; the card's comparators and drivers |
| bus | a stopped clock gives DEAD and the bus lives | the processor |

The model of the line, the serializer and the pads is by the same author as the gateware. **The tests are tested:** `test_faults.py` plants 23 faults, and each is seen by at least one test (2026-12-26: 18 of 23 at first; two tests made sharper and one new, then all; run again the same day by another agent: 13 of 13 tests pass, 23 of 23 faults are seen).

**A changed pin map** costs a constraint file (`gen/fmc_pins.py` writes it) and one line per name in the top file. The delay lines are placed in the middle of the chip, whatever the pin. The station's clock into `zcu102/zcu_time_top.v` is three parameters: 25 MHz now, 250 MHz for rev C.

## The builds (Vivado 2022.1, xczu9eg-2, all constraints met)

The first and the third were built again from the committed source later on 2026-12-26. The first came out the same byte for byte. It needs 9.4 GiB of memory at its peak and 8 minutes.

| | worst setup, hold | |
|---|---|---|
| `nocard/`, four taps looked at in each CARRY8 | +0.483, +0.010 ns | the one to run first |
| `nocard/`, all eight taps | +0.453, +0.012 ns | to see whether the other four are worth their registers |
| `nocard/listen.tcl` | +7.702, +0.032 ns | listens on J5's LA06 and LA10 (OUT0 to OUT3 of the card), drives nothing |
| `zcu102/`, the card's | +0.226, +0.010 ns | eight inputs, six outputs, with the bring-up core. It has run on nothing |

The line as routed (computed by Vivado): 20 ps a CARRY8 in the fast corner, 41 in the slow one, so 112 of them are 2.3 to 4.6 ns: longer than the 2 ns between pictures in every corner.
