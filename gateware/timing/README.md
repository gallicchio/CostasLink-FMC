# The station's time: stamps, timed edges, 10 MHz, 1 pps, IRIG-B

For the ZCU102 first. `nocard/` is it alone, for a board without the card; `zcu102/` is it beside the bring-up gateware (`../bringup/`), for the card on J5. Three states, 2026-12-31:

- **Ran on a real chip** (a bare ZCU102, on four days and through two nights; `nocard/BOARD_TEST.md`): the stamper, its calibration, the timed edges, 10 MHz, 125 MHz, 1 pps, IRIG-B out and in. One stamp is good to 4.6 to 5.4 ps rms; an edge at a random time to 9 to 13 ps rms, **8 on all four outputs with a table of the output's own errors, learned over all of the stamper's counts** (`Timing.learn()`). **Learned once, it was as good 15 hours later** (its entries moved by less than 1 ps rms, on a chip that kept its temperature to 2 degrees); the inputs' delays held to 0.8 ps through a night;
  the 1 ns steps to 52 ps at the most; 1 pps leaves 9.8 ns after the second.
- **A rule from it:** an output's edge leaves up to 49 ps early when the other output of its FMC pair switches with it or just before it; after 20 ns that is over (any other output moves it by 3 ps at most). Learn a table with the partner at rest, and never in one place of the stamper: an edge from its own clock falls on one count and is read up to 30 ps wrong. Two edges that must be exact and may fall within 20 ns of each other go on two pairs: OUT0 and OUT2, not OUT0 and OUT1.
- **Simulated only:** the card's build in `zcu102/`, which is built and has run on nothing; and **everything that GPT-6.3 Astra's review changed on 2026-12-31** (F4 to F17): the pads let go when the station's clock stops, lost writes withdrawn and counted, no pulse that stays high after a flush, a full queue or a step of the time, no stamp from before a flush, `retimed()` for the jacks behind the flip-flops. `nocard/` is built from the new source (all constraints met) and has not run on a board.
- **Open:** the jitter of the output edges (needs a fast oscilloscope), whether such a table holds at a temperature further away than 3 degrees, another board, the stamper's error with a better ruler, everything on the card. The list for the next time is at the end of `nocard/BOARD_TEST.md`.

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
| `rtl/clock_alive.v` | says within half a microsecond that the station's clock has stopped, from a clock that does not; `ser_usp.v` lets the pads go then, and the card's pull-downs take the lines low |
| `rtl/relock.v` | starts the MMCM that makes the station's clocks again after its input had gone away (a pulled REF IN cable): AMD's sheet asks for a reset then. Its own test is `tb/tb_relock.v` |
| `../bringup/rtl/card_rev.v` | which revision of the card is there, and so which lines may be driven (`docs/TIME_TRANSFER_OPTIONS.md` 10.5). In the bring-up core since 2026-12-31, so in both bring-up builds and in `zcu102/`; its own test is `tb/tb_rev.v` |
| `rtl/ser_usp.v`, `in_mux.v` | the pads of the UltraScale+: 1 ns steps, then 512 fine ones; the choice of an input's source |
| `sw/timing.py`, `timing_io.c` | the program, and its small helper on the board |
| `tb/` | `tsim.cpp`, the simulator, which knows when every edge truly came; `test_timing.py`, 25 tests, `tb_rev.v` and `tb_relock.v` among them; `test_faults.py`, the same tests on gateware with one line made wrong at a time; `tb_split.v`, the two cores' bus |
| `nocard/` | the ZCU102 without a card: `build.tcl`; `listen.tcl`, which only listens on four FMC pins; `run_timing.py`, the steps on the board, or in the simulator with `--sim build/timing_sim`; `night.py`, a run every hour through a night; **`BOARD_TEST.md`, the test on a bare ZCU102 step by step, with every pin it touches, its results and what comes next**; `compare_runs.py`, two runs against each other |
| `zcu102/` | the card's build: both cores; the stamper on the six input jacks of rev C, the edges on the six; the station's time from the card's 25 MHz |

    gateware/timing/tb/build.sh; python3 gateware/timing/tb/test_timing.py
    PER=8 SIM_OUT=$PWD/build/timing_sim8 gateware/timing/tb/build.sh      the variant that looks at all eight taps of a CARRY8; run_timing.py --sim takes the folder

## What the tests show, and what they cannot

| block | shown in simulation | not shown |
|---|---|---|
| stamper | every stamp against its edge's true time, over all four pictures in a tick and over the seconds' borders; the four lines agree; taps out of order do no harm | the taps' real widths and places, noise, a register that cannot decide |
| calibration | the histogram holds every edge, the table is its running sum, stamps go on meanwhile | how well a free oscillator covers the line on a board; temperature |
| outputs | each mode's edges against the time asked for, to 0.01 ps of the model; all modes leave at the same time; late edges are dropped and counted | the pads' jitter; the serializer and the fine delay are models here, the board has shown them |
| IRIG-B | the pad's pulses, one by one, against a frame written from the format's table, over midnight, a plain and a leap year; back in through the reader; the edge's stamp found | another maker's IRIG-B; a cable; the card's comparators and drivers |
| bus | a stopped clock gives DEAD and the bus lives; what was called lost is not done later, and is counted at FFFC; the program refuses such an answer | the processor |
| a stopped clock | the pads are let go, and nothing starts by itself when it comes back | how fast the real pads let go |

The model of the line, the serializer and the pads is by the same author as the gateware. **The tests are tested:** `test_faults.py` plants 33 faults, and each is seen by at least one test (2026-12-31; 23 until then) (2026-12-26: 18 of 23 at first; two tests made sharper and one new, then all; run again the same day by another agent: 13 of 13 tests pass, 23 of 23 faults are seen). Two tests came later for the program's tables (`t_place`, `t_offsets`): 15 of 15 pass, and four faults planted in the program by hand are seen by them.

**A changed pin map** costs a constraint file (`gen/fmc_pins.py` writes it) and one line per name in the top file. The delay lines are placed in the middle of the chip, whatever the pin. The station's clock into `zcu102/zcu_time_top.v` is three parameters: 25 MHz now, 250 MHz for rev C.

## The builds (Vivado 2022.1, xczu9eg-2, all constraints met)

The first and the third were built again from the committed source later on 2026-12-26. The first came out the same byte for byte. It needs 9.4 GiB of memory at its peak and 8 minutes.

| | worst setup, hold | |
|---|---|---|
| `nocard/`, four taps looked at in each CARRY8 | +0.483, +0.010 ns (2026-12-31: +0.539) | the one to run first |
| `nocard/`, all eight taps | +0.453, +0.012 ns | to see whether the other four are worth their registers |
| `nocard/listen.tcl` | +7.702, +0.032 ns | listens on J5's LA06 and LA10 (OUT0 to OUT3 of the card), drives nothing |
| `zcu102/`, the card's, built again 2026-12-31 | +0.367, +0.010 ns | eight inputs, six outputs, with the bring-up core. It has run on nothing |

The line as routed (computed by Vivado): 20 ps a CARRY8 in the fast corner, 41 in the slow one, so 112 of them are 2.3 to 4.6 ns: longer than the 2 ns between pictures in every corner.
