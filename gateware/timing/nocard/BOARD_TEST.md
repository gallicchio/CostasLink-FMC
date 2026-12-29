# The test on a bare ZCU102, step by step

What is tried: the time stamper, the timed edges, 10 MHz, 125 MHz, 1 pps and IRIG-B, on a real chip for the first time, with no card. **Run on 2026-12-26, twice; the results are at the end. On 2026-12-29 another design on the same board measured how long its own wires to J5 are ([below](#how-long-the-boards-own-wires-to-j5-are-2026-12-29-measured)).** Pins and nets: AMD's UG1182 v1.7 and the board's schematic, rev 1.0.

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
| 11 (new, simulated only) | each input's own delay against input 0; then taken off and measured anew | under 2 ps left |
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
- **The errors of steps 5 and 6 repeat** from run to run to better than 1 ps rms. What that is worth: the next section.
- **An rms at a pad here is not the edge's jitter.** The edge and the stamper share a clock, so an edge often stands within one count: some places read 0.0 ps. The jitter needs an instrument outside, or an unrelated clock.
- The fine delay has one or two places in each pad's 127 steps where the mean did not move, none where it went back.
- The delays of the four inputs differ by up to 402 ps, by their routing. That is fixed in one bitstream, and must be taken off.

## Can the errors be corrected? (the two runs' recorded data)

`compare_runs.py` makes a table from the first run and takes it off the second. The data are measured on the board; the tables were applied afterwards on the PC.

| second run, ps rms (largest) | as it was | less the first run's table |
|---|---|---|
| stamper against the stepped clock, four inputs | 4.7 to 5.1 (21.0) | 0.6 (2.2) |
| 1 ns steps, pads 0 and 1 | 11.5 (26.6), 9.9 (18.9) | 0.8 (3.4), 0.7 (1.9) |
| 1 ns steps, pads 2 and 3 (J5) | 14.0 (37.7), 17.3 (52.1) | 0.5 (1.1), 0.8 (3.0) |
| 320 edges at random times, pad 0, which had no part in the table | 11.5 (32.2) | 8.4 (26.1) |
| the same with the runs exchanged | 12.3 (38.4) | 8.4 (25.1) |

- **The stamps get no correction.** The 0.6 ps shows only that the error repeats, not whose it is. Most of it is the ruler's: 70 % of the square of what the four inputs share repeats every 666.7 ps, the period of the oscillator that makes the stepped clock (a third would
  by chance), and the four curves fit best without any shift although the inputs stand up to 402 ps apart on their lines. A table made from it would write the ruler's errors into the stamps. The stamper's own error is then under 5 ps rms; how far under is open. It takes a better ruler.
- **The outputs do get one.** On pads 0 and 1 the odd ns of a tick leave some 20 ps before or after the even ones, as from a clock with unequal halves (the cause is a guess). The table found in one step makes other edges better in another, and makes them worse when it is applied one ns off (21 to 22 ps rms).
- **Pads 2 and 3 are not understood.** Their errors do not repeat every 8 ns: pad 3 is 40 ps earlier at the steps 13 to 16 than at 5 to 8. The other pads' edges stood at step 16 then, so a neighbour that switches at the same moment may pull it (a guess). Until that is known a table of eight is good for pads 0 and 1 only.
- **What two runs of one load, two minutes apart, cannot show:** a new load, another day, another temperature, another board.

**In the program since then, simulated only:** `Timing.learned()` and `edge_ps()` (`../sw/timing.py`) place an edge at any ps with the output's own table; `Stamps.less()` takes the inputs' own delays off. Step 8 runs without and with the table, step 11 measures the inputs' delays, step 6 looks once more with
the other pads at rest, and step 5 records where on the line each place was. `--old FILE` takes an earlier run's numbers along.

## How long the board's own wires to J5 are (2026-12-29, measured)

The quick path's answer crosses the ZCU102 twice, from J5 to the FPGA and back, and the latency sum had only a guess for that: 0.3 ns each way. `gateware/fastpath/wires/` measures it, with nothing plugged in.

**How.** One pin at a time sends an edge and listens to itself. The driver has 112 ohm (AMD's IBIS file) and the wire about 50, so the edge first moves the pin by a third of the swing; the input decides near the half and sees nothing. The wave
runs to the open end at J5, doubles there, comes back and carries the pin over. When the low before the edge was short, the pin had not come to rest, and the same edge carries it over at once. **The difference between the two is once there and
back,** and all that the chip adds on the way is the same in both and falls out. A wire without loss is then fitted to thirteen lengths of the low (1.5 to 10 ns, and 64).

| 34 pins of J5: the 16 pairs that carry the comparators and the transmit drive, and LA06 | one way |
|---|---|
| from the chip to the open end | 1.59 to 1.63 ns |
| of it inside the FPGA's package (Vivado) | 0.08 to 0.15 ns |
| **on the board** | **1.46 to 1.53 ns, mean 1.51** |

- **All alike, so AMD matched the lengths,** package and board together. The FPGA stands 117 mm from J5 (UG1182's photograph with its dimensions); the wires are about twice that long.
- The first run, in the morning, with the timing test's own design and LA06 only, gave 1.60 to 1.70 ns one way. The two agree.
- Before anything drove, all 34 pins followed the weak pull-ups and then the weak pull-downs. Then 1.8 V, 2 mA, slow edges, one pin at a time; the memory chip's two address lines, which end on the board, showed no echo, as they should.
- The run took half a minute, all of it with loading, listening and giving back two minutes. Linux stayed up, the board's own bitstream was loaded again and the board was as it had been found.
- What it is not: another ZCU102, another temperature, the pins of the detectors and triggers, or J4.
- **For the rest of 2026-12-29 the session that keeps this board has said yes to volatile runs of this kind** when nobody has claimed it: claim, run, give back, release. After that ask again.

    python3 gateware/fastpath/wires/run_wires.py --help        the steps; --sim 3 18: against a simulated board whose wires are known; fit: the lengths again from the stored numbers

## Next time on the board

The same three designs, the same pins and levels; nothing here needs a new bitstream but the last point. About 8 minutes with `--fmc` (a guess: `run` took 2, and step 6 now looks twice).

1. `run --fmc --old build/zcu102_timing/run_2026-12-26_115533.json`, **after a new load**. Then once more without a load: step 9 (IRIG-B) must pass both times.
2. Does the table outlive a load? Step 8 prints three lines: no table, this run's, the old run's. The old one holds if its rms is within 1 ps of this run's own.
3. The inputs' delays: step 11 leaves under 2 ps, and prints the change since the old run. The value holds for one bitstream and one source: the way from the source to each input is in it, so the stepped clock's edge gives other numbers. **On the card it needs one pulse from outside on all jacks, through a splitter and equal cables.**
4. Pads 2 and 3: does the 40 ps go away when the other pads rest? Step 6 says.
5. **For Jason, with an instrument: the jitter of the output edges.** No measurement inside the FPGA can show it, as the stamper has the same clock.
   - Instrument: a real-time oscilloscope of 4 GHz or more at 20 GS/s with 50 ohm inputs and jitter software. The inventory of instruments lists an Agilent 54855A and a Tektronix TDS7404. Their own jitter floor must be looked up and measured first; it may be as large as what is sought. A 100 MHz oscilloscope cannot do it. For 10 and 125 MHz
     alone a phase noise analyzer is better.
   - Connection: the bare board has no coaxial jack on these outputs. It takes a breakout board on J5 that brings C10 and C11 (LA06_P, LA06_N) and ground to coax. Then two 50 ohm cables of equal length: one output against the other shows what the two do not share; one output alone, against a clock recovered by the software, shows the jitter that includes the oscillator.
   - It needs a new bitstream: the pads now drive 2 mA with slow edges, about 0.1 V into 50 ohm (computed), too little for a jitter measurement. **A stronger drive, and something plugged into J5, both go beyond what Jason has agreed to: ask him first.**
