# The test on a bare ZCU102, step by step

What is tried: the time stamper, the timed edges, 10 MHz, 125 MHz, 1 pps and IRIG-B, on a real chip for the first time, with no card. **Run on 2026-12-26, twice, on 2026-12-29 after a new load, twice, and through the two nights that followed; the results are at the end. On 2026-12-29 another design on the same board measured how long its own wires to J5 are ([below](#how-long-the-boards-own-wires-to-j5-are-2026-12-29-measured)).** Pins and nets: AMD's UG1182 v1.7 and the board's schematic, rev 1.0.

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
- **The lab's other ZCU102 gives the same** (number 1, 2026-12-29, 17:24, by Jason's word; `gateware/fastpath/wires/measured_board1.json`): 1.58 to 1.65 ns, mean 1.62 on both boards, no pin more than 0.03 ns apart. VADJ was read before on each, from its own monitor (U65): 1.80 V with no card in.
- What it is not: another temperature, the pins of the detectors and triggers, or J4.
- **For the rest of 2026-12-29 the session that keeps this board has said yes to volatile runs of this kind** when nobody has claimed it: claim, run, give back, release. After that ask again.

    python3 gateware/fastpath/wires/run_wires.py --help        the steps; --sim 3 18: against a simulated board whose wires are known; fit: the lengths again from the stored numbers

## Again after three days and a new load (2026-12-29, 17:02 to 17:09, measured)

Two runs of the mended runner, every step inside its limit both times. The chip had been loaded with other designs in between.

| | first run | second run |
|---|---|---|
| 320 edges at random times, pad 0: no table | 13.2 ps rms | 11.9 |
| the run's own table | 10.0 | 9.6 |
| **the table of 2026-12-26** | **10.0** | **9.6** |
| the inputs' delays, taken off and measured anew: largest left | 0.25 ps | 0.24 |
| their change since 2026-12-26 | 2.1 ps at most | 2.9 |
| IRIG-B | 8 frames, 0 errors | the same |
| 1 ns steps, largest error: pad 2 (LA06_P), the others switching / at rest | 35.3 / **4.1** ps | 35.1 / **3.4** |
| pad 3 (LA06_N) | 27.6 / 16.5 | 27.4 / 14.5 |
| pads 0 and 1 (memory pins) | 24.4 / 23.0, 21.7 / 18.2 | 25.8 / 22.9, 21.2 / 20.3 |

- **Pad 0's table outlived a new load and three days** (it is the only pad that the 320 edges try). The fine delay's own table, over the same three days: 3 ps at most on pads 0 and 2, but **21 ps on pad 1 and 30 on pad 3**, where two runs of one day agree to 4. Drift is not the likely cause: the mended runner leaves each pad at step 0 when it goes on to the next,
  where the first one left it at step 16. So pads 1 and 3 were scanned now with their partner's edge on top of their own. **Step 12 confirms it:** the partner's edge at the same moment moves the fine table by up to 22 ps on pad 1 and by 24 to 66 on pad 3; 16 ns away, by 7 and 4 at most.
- **An edge is moved by its pair partner.** An output on LA06_P or LA06_N that switches within some 10 ns of the other one leaves up to 35 to 40 ps earlier than one that switches alone. That it is the partner, and not the two memory pins, follows from both days' records: on the 26th
  the memory pins stood at step 16 and on the 29th at step 0, and LA06_P's errors were the same to a few ps; LA06_N's early steps moved from 13 to 16, where LA06_P stood then, to 1 to 7, where it stood now. Then asked directly, one neighbour at a time (`run --only 12 --fmc`, 17:16 the same day):

  | an edge, against the same edge with everything else at rest | beside its pair partner | beside any other of the four |
  |---|---|---|
  | LA06_P | **40 ps early** at 2 ns after the partner's (read over all counts on 2026-12-30: 47 at most) | 1 ps |
  | LA06_N | **42 ps early**, the same place | 1.4 ps |
  | pad 0 (its partner is pad 1) | 2 ps in steps of 2 ns; up to 14 when the two edges all but coincide | 3 ps |
- Alone, LA06_N shows the uneven halves of the clock as pads 0 and 1 do (every second ns 10 to 15 ps early), and a table of eight takes that off. LA06_P shows none of it. *(Wrong, 2026-12-30: it does, 4 to 12 ps; see the next section.)*
- **For the card:** OUT0 and OUT1 are LA06_P and LA06_N; OUT2 and OUT3 share LA10, OUT4 and OUT5 LA33. **Two edges that must be right to better than 50 ps and may fall within 20 ns of each other belong on two pairs, OUT0 and OUT2 say,** and an output's table is learned with its partner at rest. The figure is for 2 mA and slow edges on bare pins; with
  the card's buffers behind them it has to be measured again.

## The night of 2026-12-29 and the morning after: learn a table over all counts

Sixteen runs, one an hour from 17:20 to 08:24, all passed; the warmest of the chip's three thermometers went from 30.0 to 27.0 degC and back to 28.1. RabbitEars' bitstream went back, Linux ran on. Each run against the first (`night.py table`):

| | pad 0 | pad 1 | pad 2 (LA06_P) | pad 3 (LA06_N) |
|---|---:|---:|---:|---:|
| 1 ns steps, largest rms change of the night | 1.0 ps | 1.6 | 2.8 | **5.6** |
| the inputs' own delays, largest change | | 0.8 ps, all inputs | | |

Through a new load (between the first run and the second): 0.5 to 0.9 ps. So pad 0 held to 1 ps, pads 1 to 3 did not. **Most likely it was the reading that moved, not the outputs' tables;** only a night with tables learned the new way can prove it:

- An edge made from the stamper's own clock meets its line always in the same place. All 2000 stamps may then fall on one count (their scatter was 0.00 ps at some steps), and their mean is the middle of that count, not the edge. Most counts are 7 ps wide, the widest 50 to 60.
- The outputs as a whole leave 3 to 10 ps earlier when the chip has cooled by some 3 degrees (1 to 2 ps/K on pads 0 and 1, 3 to 5 on the slow FMC pads, input included; correlation with the temperature 0.85 to 0.96). That carries an edge from one count to the next, and the table seems to change. Computed with the measured widths, this one shift explains nearly half of the change on pads 2 and 3.

**So the table was learned in another way** (`Timing.learn()`, step 13; the same design, pins and drive; two runs, 08:28 and 08:30): each of the eight ns is scanned with the whole fine delay, 64 steps, and averaged. Then 480 edges at random times, which had no part in it:

| rms, first run / second run | pad 0 | pad 1 | pad 2 | pad 3 |
|---|---:|---:|---:|---:|
| no table | 13.5 / 13.0 ps | 11.9 / 12.0 | 9.9 / 9.3 | 10.0 / 10.6 |
| learned in one place, as before | 9.0 / 8.5 | 8.6 / 8.7 | 9.4 / 8.7 | 8.2 / 8.8 |
| **learned over all counts** | **8.5 / 8.1** | **7.9 / 8.0** | **8.5 / 8.0** | **7.5 / 8.0** |
| the first run's table on the second run's edges | 8.1 | 8.1 | 8.0 | 8.0 |
| the night's sixteen one-place tables on the same edges, best and worst | 8.9, 9.1 | 9.0, 9.3 | 10.0, 10.5 | 9.8, **12.6** |

- Two such tables, two minutes apart, differ by 0.14 to 0.36 ps rms, 1.1 at most. The 8 ps contain one stamp's own error, 4.6 to 5.4.
- **All four pads now show the same pattern:** every second ns leaves later than its neighbours, by 16 to 21 ps on pads 0 and 1, 8 to 17 on LA06_N, 4 to 12 on LA06_P. It comes from the clock they share. One place had hidden it on LA06_P.
- **Read with care, because taken in one place:** the 40 ps by which a pair partner moves an edge, and the fine tables with the partner's edge on top. *(Read again over all counts the next evening: up to 49 ps, see the next section.)*
- Not known on that morning: whether a table learned over all counts holds through a night. *(It does, see the next section.)*

**For the card:** calibrate the stamper, then `learn()` every output with its partner at rest, about ten seconds each. The absolute delay of an output moves with the temperature by some ps per degree; a table does not take that off, a measured loop on the board does.

## The night of 2026-12-30: a table learned once holds, and the pair partner's true size

`night.py run --swept` on the same board, design, pins and drive: first step 14, then sixteen runs of steps 1, 2 and 13, one an hour from 17:04 to 08:04. All passed. The chip stayed between 29.3 and 31.6 degC, RabbitEars' bitstream went back, Linux ran on.

**A table learned over all counts is learned once and kept.** Each run's tables against the first run's, the worst of the night:

| | pad 0 | pad 1 | pad 2 (LA06_P) | pad 3 (LA06_N) |
|---|---:|---:|---:|---:|
| 1 ns steps, rms change | 0.7 ps | 0.7 | 0.7 | 0.4 |
| the night before, learned in one place | 1.0 | 1.6 | 2.8 | 5.6 |
| fine delay, rms change | 0.5 | 0.9 | 0.4 | 0.4 |
| largest change of any one entry | 2.1 | 1.9 | 1.7 | 1.3 |

And on edges at random times, which had no part in any table (rms, best and worst of the runs):

| the table used | pad 0 | pad 1 | pad 2 | pad 3 |
|---|---:|---:|---:|---:|
| each run's own, minutes old | 7.5 to 8.3 ps | 7.1 to 8.1 | 7.5 to 8.4 | 7.3 to 8.2 |
| **the first run's, up to 15 hours old** | 7.5 to 8.3 | 7.2 to 8.0 | 7.5 to 8.4 | 7.3 to 8.2 |
| the morning's (08:29), with another design loaded in between | 7.4 to 8.3 | 7.2 to 8.1 | 7.5 to 8.3 | 7.2 to 8.2 |

- So the drift that the first night seemed to show was mostly the way of reading, as supposed.
- **Its limits:** one board, one bitstream, and a chip that moved by 2.2 degrees only. How far a table holds over a wide range of temperature is not known.

**The pair partner, read over all counts** (step 14; both edges rise and walk together over 2 ns; against the same edge with the partner at rest):

| the partner's edge comes | 4 ns after | 1 ns after | together | 1 ns before | 2 | 3 | 5 | 8 | 12 | 20 ns before |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| LA06_P moves by | 1 ps | -25 | -41 | -43 | -41 | **-47** | -33 | -23 | -10 | -2 |
| LA06_N | 1 | -26 | -38 | -46 | -44 | **-49** | -35 | -25 | -13 | -2 |
| pad 0 (memory pin) | -1 | -1 | 0 | -2 | -2 | -1 | -1 | -1 | 0 | 0 |
| pad 1 | -1 | -1 | 1 | -2 | -1 | 0 | 1 | 0 | 0 | 0 |

- Minus is early. The 40 ps were right, a little small: up to 49 ps at 3 ns. Two edges that coincide move **both**, by about 40 ps.
- It is over 20 ns after the partner's edge. An edge that has already left is still moved if the partner's follows within a nanosecond or so (these pads' edges are slow); 4 ns later it is not.
- Not measured: a partner that falls while this one rises.
- **For the card:** 20 ns between two edges of one pair, or two pairs.

**A fault in step 13, found in this night's records and mended.** It read the counter of late edges after the command that clears it, so its "0 late" said nothing. And 11 of the night's 3840 groups of eight edges are missing without a word, all before 22:05. No figure above rests on them. Most likely commands were held up on the network for more than the 50 ms that the program allowed; the records cannot prove it.
Step 13 now reads the counts first, reports every group that is missing and why, fails if one is missing without a late command, and allows 80 ms. In the simulator, with commands made late, it counts them. On the board on 2026-12-31 at 08:07: 240 of 240 groups arrived, and 240 of 240 with only 20 ms allowed.

## Next time on the board

The same three designs, the same pins and levels. `run --fmc` takes 3 and a half minutes.

1. A table over a wide range of temperature: a cold start, or the chip warmed. (Both nights had 3 degrees or less.) And the pair partner's effect when it falls while the other rises.
2. The inputs' delays hold for one bitstream and one source: the way from the source to each input is in them, so the stepped clock's edge gives other numbers. **On the card it needs one pulse from outside on all jacks, through a splitter and equal cables.**
3. Another board: is its table another one?
4. **For Jason, with an instrument: the jitter of the output edges.** No measurement inside the FPGA can show it, as the stamper has the same clock.
   - Instrument: a real-time oscilloscope of 4 GHz or more at 20 GS/s with 50 ohm inputs and jitter software. The inventory of instruments lists an Agilent 54855A and a Tektronix TDS7404. Their own jitter floor must be looked up and measured first; it may be as large as what is sought. A 100 MHz oscilloscope cannot do it. For 10 and 125 MHz
     alone a phase noise analyzer is better.
   - Connection: the bare board has no coaxial jack on these outputs. It takes a breakout board on J5 that brings C10 and C11 (LA06_P, LA06_N) and ground to coax. Then two 50 ohm cables of equal length: one output against the other shows what the two do not share; one output alone, against a clock recovered by the software, shows the jitter that includes the oscillator.
   - It needs a new bitstream: the pads now drive 2 mA with slow edges, about 0.1 V into 50 ohm (computed), too little for a jitter measurement. **A stronger drive, and something plugged into J5, both go beyond what Jason has agreed to: ask him first.**
