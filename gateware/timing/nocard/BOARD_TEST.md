# The test on a bare ZCU102, step by step

What is tried: the time stamper, the timed edges, 10 MHz, 125 MHz, 1 pps and IRIG-B, on a real chip for the first time, with no card. **Run on 2026-12-26, twice; the results are at the end.** Pins and nets: AMD's UG1182 v1.7 and the board's schematic, rev 1.0.

The rules for this board: Linux on it stays running. No power switching, no JTAG, no console, no flash, no change to the SD card's boot files. If Linux stops answering: stop, tell the coordinating session, touch nothing more.

## What is loaded, and how

Three designs, one after the other, over Linux (`fpgautil`, which hands the file to the kernel's FPGA manager). They live in the FPGA's volatile configuration: the next load or a power cycle removes them. `fpgautil` puts the file into the board's `/lib/firmware` (on this board that is the SD card's system partition) while it loads and takes it away again: the commands stand in the program itself; `preflight` and `back` compare that folder before and after.

| file in `build/zcu102_timing/` | what it does |
|---|---|
| `listen_pullup.bin` | reads four FMC pins with the pads' weak pull-ups. It has no output on them |
| `listen_pulldown.bin` | the same layout with weak pull-downs |
| `clfmc_zcu102_timing.bin` | the test |

The program on the board is `timing_io`, in `/tmp/clfmc_timing`. It ends when the connection closes, and lets go of all four test pads then.

## Every pin

**Driven on an FMC connector: two pins, both on J5, which is empty.** Nothing on J4.

| J5 | net | FPGA pin | level | what is sent |
|---|---|---|---|---|
| C10 | FMC_HPC0_LA06_P | AC2 | LVCMOS18, 0 and 1.8 V, 2 mA, slow edges | a 1 MHz square wave, moved in steps of 1 ns and of the fine delay |
| C11 | FMC_HPC0_LA06_N | AC1 | the same | the same |

They are driven only with `run --fmc`, which refuses unless `listen` has passed since the board's start. The rest of the time they are inputs with a weak pull-down.

**Read on J5, never driven:** C14 (LA10_P, W5) and C15 (LA10_N, W4), LVCMOS18, by the two listening designs.

**The board's own DDR4 chip on the logic's side (U2, bank 64). Linux does not use it; its memory is the SODIMM on the processor.**

| net | FPGA pin | what is done |
|---|---|---|
| DDR4_A0, DDR4_A1 | AM8, AM9 | driven, SSTL12 (1.2 V, terminated on the board to 0.6 V): square waves up to 125 MHz, 1 pps, IRIG-B, single edges |
| DDR4_CS_B | AP2 | driven high, SSTL12, and stays so: the chip is not selected |
| DDR4_CKE | AM3 | driven low, SSTL12, and stays so: the chip's clock is off |
| DDR4_RESET_B_LS | AH9 | not driven. R667, 1.00 kohm to ground on the board, holds the chip in reset (schematic page 7) |

**Every other pin**

| pins | what is done |
|---|---|
| eight user LEDs: AG14, AF13, AE13, AJ14, AJ15, AH13, AH14, AL12 | driven, LVCMOS33 |
| CLK_125: G21, F21; USER_SI570, 300 MHz: AL8, AL7 | clock inputs, only read. No oscillator is set |
| all others of the logic: the rest of J4 and J5, the SFP cages with their transmitter switches (A12, A13, B13, C13; low is off), HDMI, Pmod | not used: inputs with a weak pull-down |
| transceivers | none used |

Loading replaces the keeper's design, so any link through the SFP cages ends.

**No register hangs on the processor's clock PL0, which this Linux keeps off.** Checked in the source and in the routed designs before the first load: the bus clock of the processor block (MAXIGP2ACLK) comes from the 125 MHz oscillator through the design's own MMCM, 100 MHz; PL0 to PL3 are connected to nothing.

## The steps

`ZCU_SUDO` holds the board's sudo password, `ZCU_KEY` the login's key file if ssh does not know it; `BOARD` stands for its login. All commands run from the repository's root, with `R="python3 gateware/timing/nocard/run_timing.py --host $BOARD"`.

| | command | result that lets the test go on | about |
|---|---|---|---|
| 0 | the coordinating session has handed the board over, and the keeper has ended its programs and released its claim. `bench_claims.py claim ZCU102@2 --by CostasLink-FMC --hours 1 --to "timing gateware, volatile; J5 LA06 driven at 1.8 V"` | the claim is taken without `--force` | 1 min |
| 1 | `$R preflight` | the FPGA manager says `operating`; no driver sits on an address of the logic; nobody holds `/dev/mem`; a sum is shown for the keeper's bitstream `/tmp/rabbit.bit`. All this is written to `board_found.json` | 1 min |
| 2 | **`$R listen`**: before anything drives an FMC pin | with pull-ups all four pins read 1, and never 0 in half a second; with pull-downs all read 0, and never 1. **Anything else: no FMC pin is driven**, and step 4 runs without `--fmc` | 2 min |
| 3 | `$R load` | `BIN FILE loaded through FPGA manager successfully`, then `operating` | 1 min |
| 4 | `$R run --fmc` | the limits below. Before it drives a pad it reads both FMC pins at rest once more: 0 | 10 min |
| 5 | `$R back` | the keeper's own file, the same by its md5 as in step 1, is loaded again; `/tmp/clfmc_timing` is gone; same boot, same `/lib/firmware`. Ends with `the board is as it was found` | 1 min |
| 6 | `bench_claims.py release ZCU102@2 --by CostasLink-FMC`, and tell the coordinating session. The keeper's program makes its own checks of the receivers' tables after a load | | 1 min |

The times were estimates made before; the whole test with one repeat took 5 minutes on 2026-12-26, `run` alone 2. If anything stops half way, steps 5 and 6 are still done, unless Linux is gone.

## What `run` measures, and what passes

| step of `run` | measured | passes |
|---|---|---|
| 1 | names; 2000 random words over the bus; clocks; the station's time against this computer's | 0 wrong, locked |
| 2 | 2^22 edges of a free oscillator on each of four delay lines: how wide each count is; the table made again eight times | every edge counted, and the line at least 8 taps longer than 2 ns |
| 3 | one edge on two inputs, 25 000 times a pair: rms, largest, each input's own share | rms under 25 ps, none over 200 |
| 4 | 500 edges in a row about a straight line | a number, no limit |
| 5 | a clock moved in steps of 23.8 ps over 8 ns: the stamper's error by this second ruler | under 15 ps rms |
| 6 | at each driven pad: the fine delay's step and evenness; one edge out and back, rms; sixteen steps of 1 ns | each 1 ns step within 100 ps |
| 7 | 1 pps against the stamps' second; 10 MHz against 1 pps; 125 MHz | 1 pps within 60 ns (the way out and back is not taken off); every 10 MHz cycle within 200 ps; 125 MHz under 25 ps rms |
| 8 | 320 single edges at random times | under 30 ps rms about their mean |
| 9 | IRIG-B out at a pad and in again, over the turn of a year | the right time, at least 5 frames, no error |
| 10 | drift with the chip's warmth | left out unless `--secs` is given: it loads the board's processor fully |

The limits are guesses made before any measurement, wide enough for a delay line of this kind. A number outside a limit is reported as it is, and the limit is not moved.

**What this test cannot show:** the card's comparators, drivers and jacks; another maker's 1 pps or IRIG-B; the clock of the card; an edge measured by an instrument outside the FPGA. The stamper and the outputs share one clock here, so that clock's own jitter partly falls out.

## Results, 2026-12-26, 11:53 to 11:57 (measured)

Look at the pins: with pull-ups all four read 1 and never 0, with pull-downs 0 and never 1. The board was given back as found.

| step | first run | repeat, without a new load |
|---|---|---|
| 1 | 2000 words, 0 wrong; locked | the same |
| 2 | 257 to 264 counts in 2 ns, 7.6 to 7.8 ps in the mean, the widest 58 to 60; 4.8 to 5.0 ps rms within a count; tables made again agree to 0.16 ps rms, 0.64 at most | 0.14, 0.52 |
| 3 | two inputs, one edge: 6.8 to 7.6 ps rms, 55 at most. One stamp's own share: 4.6 to 5.3 ps | 6.8 to 7.7, 56; 4.6 to 5.4 |
| 4 | 7.95 ps rms about a line, both clocks in it | 7.96 |
| 5 | 4.7 to 5.1 ps rms, 19.8 at most | 4.7 to 5.1, 21.0. The two runs' curves agree to 0.6 ps rms |
| 6, DDR4 pads | fine delay 3.45 to 3.47 ps a step, 1749 to 1754 ps in all; 1 ns steps: 25.7 ps at most | 26.6 |
| 6, FMC pads LA06_P, LA06_N | 3.54 and 3.50 ps a step, 1785 and 1777 ps in all; 1 ns steps: 37.8 and 52.4 ps at most | 37.7, 52.1 |
| 7 | 1 pps 9.83 ns after the second, 4.7 ps rms (5 pulses); 10 MHz 5.5 ps rms; 125 MHz 5.3 ps rms | 9.83 ns, 0.0; 5.5; 5.3 |
| 8 | 320 edges, none late, 12.3 ps rms, 38 at most | 11.5, 32 |
| 9 | right time over the year's end, 8 frames, 0 errors | right time, 16 frames, **1 error: not passed** |

- **The one failure is the runner's.** The reader counts from the load on: the 8 frames and the end of the first run's code (one error) were still in it. The same happens in the simulator when the step runs twice, and no longer since the runner takes the difference. The mended runner has not been on the board.
- **The errors of steps 5 and 6 repeat** from run to run to better than 1 ps rms, so a table could take most of them out.
- **An rms at a pad here is not the edge's jitter.** The edge and the stamper share a clock, so an edge often stands within one count: some places read 0.0 ps. The jitter needs an instrument outside, or an unrelated clock.
- The fine delay has one or two places in each pad's 127 steps where the mean did not move, none where it went back.
- The delays of the four inputs differ by up to 402 ps, by their routing. That is fixed in one bitstream, and must be taken off.
