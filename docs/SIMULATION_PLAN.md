# What is simulated before the order, and how (Prompt 15, 2026-11-25)

Jason: "I don't want any annoying 'does not meet specs at 5 GHz or 5.5 GHz or 6 GHz' types of surprises when the boards
come back." The method is CLAUDE_PCB.md section 14, "Simulate the circuit the copper makes", which came from rev A's
receive chain losing about 30 dB at 5.8 GHz on lines that passed every other check. The tools are rev A's
(`~/pcbs/CostasLink-PYNQ-Z2/sim/aslaid`, `sim/launch`), adapted here. Python with openEMS, scikit-rf, SciPy:
`~/.local/micromamba/envs/em/bin/python`.

Pass criteria (section 14, step 6), across 4.9 to 6.0 GHz and 20 % either side (3.9 to 7.2 GHz): every as-laid path
within 1 dB of the vendor circuit placed at the pins; no dip or peak of 3 dB that the reference lacks; each IC port's
return loss what its vendor assumed; every launch better than 15 dB return loss in the band.

## Where each study stands (2026-12-28, rev C)

**Only two things are measured:** the time stamper, on a bare ZCU102, and rev A's bench. No card of rev B or rev C exists. Everything
else here is simulated or computed.

| study | what it asks | what it found | measured? |
|---|---|---|---|
| `sim/concept/` | the decision's signal to noise, its timing, the position it leaves | For one false event an hour the 3 x 3 grid needs 32.1 dB at the peak and the 5 x 5 36.2, both 25.2 dB at the idle. Range of the bare module 2.0 and 1.3 km. Turnaround 8.6 ns (6.7 to 12.3), about 9.6 with a settle strobe of 1 ns; the 5 x 5 grid needs a strobe | no. The received edge is the weakest assumption: rev A lost 4 to 7 ns there |
| `sim/circuit/` | levels, noise, tolerances, power, from the data sheets and the chains as laid | Noise figure 2.2 to 2.3 dB, under 3 dB up to 8 dB of attenuation. The weakest peak is about -57 dBm for the 3 x 3 grid (-55 until late on 2026-12-28, with the arm's wider noise bandwidth counted twice). Each window needs its own comparator swept. -20 dBm at 0 dB of attenuation drives the comparators' inputs past their rating | no |
| `sim/twtt/` | two-way time transfer: marks, reflections, the reference, steering | a mark 17 ps rms at 38 dB; 0.06 ps averaged over 1 s; 5 to 15 ps between two stations taking turns (est.) | the time stamper: 4.6 to 5.4 ps rms a stamp (`gateware/timing/nocard/BOARD_TEST.md`). Rev A's one-way timing, 0.26 to 0.34 ns rms |
| `sim/twtt/revc/` | the same on rev C: station clock, calibration tone, taking turns, transmit monitor | a mark 22.8 ps through the switches. The tone's two lines vanish at 47.6 and 47.8 % duty: measure both on every board. The leak while listening is larger than planned on the idle. Pilots must be counted and balanced | no |
| `sim/aslaid/` | both 5 GHz chains from the routed copper | receive 4.8 dB under the makers' circuits at the worst (5.25 GHz), 3.0 dB of it the pad put in on purpose; transmit 2.9 dB (5.15 GHz). Known and accepted (C5); the tables are below | no. The method is from rev A, whose chain lost 28 to 32 dB on the bench |
| `sim/field/launch.py` | the antenna jacks' launch, in 3D on all eight layers | 29 dB of return loss or better, 4.9 to 6.0 GHz; it was 17 before a strip of ground was added at the edge | no |
| `sim/launch/` | the older launch solves | replaced by `sim/field/launch.py`, whose mesh has the line at its right impedance; rows 2 and 2b below | no |
| `sim/thermal.py` | the board's temperatures, on the real T outline since 2026-12-28 | 13.5 W on the board. The power amplifier's lead, limit 85 C, air 25 C: 74 C with a fan across the card at 2 m/s, 82 C along it at 3 m/s, 87 C along it at 2 m/s. The gate: across at 2 m/s or more, or along at 3 m/s or more | no. Rev A's thermistor read 48 to 56 C where the same film figures gave a mean of about 43 C |
| `sim/lock/` | the carrier loop in the FPGA, and the analog fallback | locks within 0.6 to 1.5 ms from anywhere the VCXO reaches; 3.1 kHz of crossover, 49 degrees of margin; row 11 below. The analog fallback has 2.0 to 8.7 kHz and 48 to 55 degrees, over the detector gains it may see (`sim/lock/analog_loop.py`) | no. Rev A's analog loop is measured and is the comparison |
| `gateware/bringup/tb/` | the simulated board, wired from KiCad's netlist, with the program for the first evening | passes its 42 tests; the acceptance run stops on 1478 of 2045 planted faults of rev C | no: the core has run on a bare ZCU102 against a stand-in inside the FPGA, not with a card |
| `sim/field/tr_switch.py` | the transmit/receive switch's three 5.8 GHz lines as laid, in 3D | **running, 2026-12-28: no result yet** | no |
| `sim/field/chain_check.py` | a 3D field solve against two building blocks of the circuit model that `sim/aslaid/` uses: a plain line, and one 0402 part on it | the line agrees to 3 % (51.4 against 49.8 ohm). The relief window in In1 takes one series part's return loss from 20 to 33 dB at 5.8 GHz; the circuit model gives 29 to 30 dB either way, and makes each series part 5.8 ps too short. The chains' own sections are set up and **not solved**: the 1 dB gate still rests on the circuit model alone ([`sim/field/CHAIN_CHECK.md`](../sim/field/CHAIN_CHECK.md)). It also found 3.6 mm of line counted twice at each antenna jack in `cascade.py`, corrected the same day | no |

## The plan of 2026-11-25, row by row

Written for rev B, whose radio rev C keeps. The statuses are brought up to 2026-12-28.

| # | what | needs | tool | status |
|---|---|---|---|---|
| 1 | the 50 ohm line's width on this stack, by field solve with the solder mask | the stack | `sim/xsec.py` | **done**: 0.30 mm with a 0.25 mm gap is 49.8 ohm (the closed form's 0.29 is 51.3); the RF class is now 0.30 |
| 2 | the edge SMA's launch (BWSMA-KWE-Z001) on six layers: antipad on In1 to In4 and B.Cu, pad, taper | the stack | `sim/launch/launch_fmc.py` (openEMS) | **fails**: S11 at 5.8 GHz -3.1, -4.0, -4.2 dB with 2.6, 3.4, 4.0 mm antipads (`sim/launch/antipad_*.log`); the launch fits a 0.8-1.0 pF shunt. The cause under test (`sim/launch/launch_ab.py`): the centre pin's stub, 1.6 mm of barrel in a 32 ohm antipad and 1.9 mm of pin below the board, about 37 degrees at 5.8 GHz. openEMS's two "unused primitive" warnings are a fence via inside the absorbing boundary and the 0.02 mm "no taper" sliver (`sim/launch/launch_dry.py`): harmless |
| 2b | the antenna jacks as end launches instead (Amphenol 132322): the pin on a 1.5 mm pad that runs to the edge, the inner planes voided 3.0 mm wide under the pad, a 1 mm taper to the 50 ohm line, three ground vias down each ground pad, the flange's legs on both faces | the stack | `sim/launch/endlaunch.py` (openEMS; results `sim/launch/el_*.npz`) | **passes with all four inner planes voided**: worst S11 -15.1 dB in 4.9-6.0 GHz (at 6.0), -15.6 at 5.8 GHz, S21 -0.20 dB. Fewer voids: In1-In3 -14.8 (-14.9 with a 4 mm void), In1-In2 -12.3. The board voids all four (`launch_geom.VOID_LAYERS`; checked in the gerbers by `tools/launch_check.py`). **On the eight-layer stack** (all six inner layers voided, `sim/launch/el8_In1toIn6*.log`, 2026-11-26/27) the same 1 mm taper gives -14.9 dB worst in band, 0.05 dB short; the taper lies beyond the voids over In1 and is a shunt capacitance, so its length is what matters: 1.5 mm -11.8 dB, 1.0 mm -14.9, 0.5 mm -19.2, **0.25 mm -23.1 dB** (-24.0 at 5.8 GHz, -18.7 over 3.9 to 7.2 GHz). A wider void (4.0 mm) and a narrower (2.6 mm) are both slightly worse than 3.0 mm (-14.5 dB each at the 1 mm taper). The eight-layer board has the 0.25 mm taper (`launch_geom.TAPER`). The four-void solve's one "unused primitive (Box)" warning needs the top pour and the ground via at (3.3, +2.77) together (bisected box by box); openEMS's PEC dump shows that via's metal whole, 2016 vertical edges like each of the other five: harmless |
| 3 | the vertical SMA's launch (BWSMA-KE-Z001), for the detector and trigger edges (to 3 GHz) and REF OUT | the stack | row 2's result | **done by row 2**: the same through-hole stub, about 0.9 pF. Into 50 ohm both sides that is 25 ps, against pulses rising in hundreds of picoseconds; 17 dB return loss at 1 GHz. The vertical jacks stay |
| 4 | an 0402 part on the 0.30 mm line: the pad's capacitance to In1 0.21 mm below, with and without a relief window | the stack | `sim/aslaid/cascade.py` (the extraction's pad model, parallel-plate x 1.2) | **done**: about 0.08 pF a pad over In1; the pads cost each chain about 1.2 dB at 5.8 GHz. Relief windows in In1 under every 50 ohm passive pad (82, `gen/copper.rf_relief`; no In2 track under them) took back half a dB in each |
| 5 | each RF path as laid (jack to LNA, LNA to attenuator, ..., demodulator; modulator to PA to jack; each LO; the taps and the self-test path) against the vendor circuit at the pins | the 50 ohm copper (laid first, never moved: `sim/aslaid/rf_board.py` pours it before the routing is done) | `sim/aslaid/chains.py`: every passive from its maker's measured file (`datasheets/rf/sparams/passives`, Murata, series-through, fixture removed) | **done, and a gate on every routed board**; it is not met, and accepted ("The chains whole", below). Found and fixed: the demodulator 25 mm from the chain's end (RX_DEM 30 mm at 67 ohm through two vias, 5.4 dB); every line into a 0.5 mm pitch pin (a 0.2 mm neck now); the LO pairs crossing (swapped in the circuit). The driver now stands beside the PA (6.7 mm), and the launches are solved (`sim/field/launch.py`) |
| 6 | each RF IC's supply pin, each choke's cold end, each bead with its capacitors: impedance across the band; bead resonances | the routed board | `sim/aslaid/pdn.py` adapted | the beads' resonances and the switchers' spurs at the comparators done by circuit, not by the routed copper (`sim/supply_spurs.py`, DESIGN_NOTES S3, 2026-12-09); the RF ICs' supply pins across the band on the routed board: not done |
| 7 | the transmitter's leak into the receiver through the rails and the pours; the isolation budget | the routed board | the same | not simulated. A budget is computed (DESIGN_NOTES 19.3); the leak is measured at bring-up (`docs/BRINGUP.md` section 3) |
| 8 | DC drop of every rail at its full current, from its regulator to each load pin | the routed board | a resistance network of the copper (`tools/rail_drop.py`, `tools/neck_check.py`) | **done, gates on every routed board**: 0 over their limits (`docs/GATES.md` rows 11 and 16) |
| 9 | the LVDS lines (the comparators' outputs, the drive network's legs): length and skew per pair; the drive network's levels with the as-laid copper | the routed board | `tools/pair_check.py` (in the release run: every pair on one layer set with equal vias, its legs within 0.10 mm, 60 % or more of it at its gap; the two LOs' legs equal); `sim/pair_xsec.py` (the pairs' and the node lines' impedances, a 2D field solve); `sim/tx_line.py` case C (the joined node as a line); `sim/tx_drive.py` with the copper's R and C | the pair gate runs on every routed board (DESIGN_NOTES.md 18); the five levels with the drivers' models and the parts' tolerances: done, 109 mV a step at 1.8 V, the worst grid point 0.07 step off (`sim/circuit/tx_levels.py`); not with the copper's R and C in the same run |
| 10 | the layout gates of section 14 (a matching part on the pin's pad, a ground via in every shunt's pad, a bypass on each choke's cold pad, stitching within 2.5 mm near RF, no supply under an RF line) | the routed board | `tools/pin_distance.py`, `tools/cell_pads.py`, `tools/ground_check.py`, `tools/ref_plane.py` | **done, gates on every routed board**: 0 over (`docs/GATES.md` rows 24 to 33) |
| 11 | the carrier loop in the FPGA, acquiring and tracking with a PRBS on, against rev A's measured analog loop | the parts (VCXO, DAC, ADC, MAX2871 filter) and the chains (`docs/readme_figures.iq_steps`) | `sim/lock/carrier_loop.py` (results `sim/lock/out/lock.json`) | **done**: locks from anywhere within +-550 kHz the VCXO reaches in 0.6 to 1.5 ms with a 3 x 3 PRBS on (an FFT, a jump, a second FFT for the VCXO's gain, then a phase loop on the mean; the carrier 16 to 20 dB above the rest of each FFT); 3.1 kHz crossover, 49° margin with 7 us from sample to DAC and a write every 6 us (the serial bus's 5 MHz; run again 2026-12-24); rev A's loop filter gives the synthesizer 58 to 151 kHz. Found: tracking every sample's mean makes a 5 x 5 PRBS 7.2° rms of phase (the corners 0.46 step rms), so the loop tracks on the idle's samples (0.05°) or decision-directed (0.05°); both of those have eight false zeros, so they take over only once the mean's phase agrees, and a watch on the mean sends the loop back to pull in. Gateware to be written to it (DESIGN_NOTES.md 16) |
| 12 | the transmit drive's lines: the resistors at the connector or at the modulator, and the legs' width | the FPGA maker's driver model (row 9's), the carrier's line (assumed 80 mm at 50 ohm), the routed lengths | `sim/tx_line.py` (results `sim/tx_line_result.json`) | **done, and it moved the resistors**: at the connector, with the joined node run 64 to 104 mm to the modulator, a step overshoots 36 % and takes 1.8 to 3.0 ns to stay within 5 %; at the modulator with each leg 0.20 mm wide (50 ohm) on In2, 10 % (22 % at 0.10 mm, 65 ohm). The 10 % is the driver's 40 ohm against the line's 50 (DESIGN_NOTES.md 6.7) |
| 13 | each reference clock's edge at the clock buffer's input, against the 1.5 V/ns its sheet asks of an LVCMOS input | the oscillators' sheets (rise times), the routed lines' lengths | `sim/clk_edge.py` (the half circuit in the frequency domain, as row 12's) | **done, 2026-11-27**: 0.11 to 0.22 V/ns with a 1k/1k divider at each oscillator and the divided clock on the line; 0.9 to 1.0 V/ns with a 74LVC1G17 at each source, 124 ohm into the line and 68.1 ohm to VAC_REF at the pin (the driver's edge and output resistance assumed: 1.0 ns, 20 ohm); the resistors are sized by the first edge after a rest, which must stay inside the pin's -0.2 V to 2.7 V (-0.07 to 2.52 V at the corners; 68.1 and 100 ohm, 1.4 V/ns, would reach 3.3 V). The circuit was changed to this (DESIGN_NOTES.md 17.8). As laid (S4), the two lines read from the routed board since 2026-12-10 and a release gate at the 0.75 V/ns of the differential input it is driven as: on build/capF8 1.5 V/ns typical, 0.96 at the slow corner of TI's IBIS model. To measure on rev A: the edge at the buffer's pin, and the pin at power-up |
| 14 | what a logic edge, a supply's ripple or a clock beside a synthesizer's charge-pump, loop-filter or tuning node does to its LO | the routed board's neighbours of each node, tracks, pads and vias within 0.5 mm (`tools/loop_pickup.py`, `hardware/checks/loop_pickup.json`); the stack's coupling per mm, solved (`sim/pair_xsec.py`); the filter, the charge pump, the VCO's 100 MHz/V | `sim/loop_filter_pickup.py` (results `sim/loop_filter_pickup_result.json`), a release gate | **done, 2026-12-09, and it moved the router**: no logic edge may step either LO by more than 0.5 degree (the 5 x 5 grid's corner moves 0.025 of a step). On build/capF3 MISO_M ran 5.8 mm beside CP_TX at 0.30 mm on In2: 2.2 degrees. The router now keeps logic 1 mm off these nodes (DESIGN_NOTES.md 19.8). On build/capF8 no logic line is within 0.5 mm; the largest neighbour is a supply, 3V3_D's pour over 5 mm of CP_TX on In5 (0.15 pF: 30 mV of ripple at 1.5 MHz is -80 dBc) |

## The chains whole (`sim/aslaid/cascade.py`; the routed board in `hardware/`, rev C, 2026-12-28)

Each chain from jack to demodulator (receive) and modulator to jack (transmit), with the amplifiers' measured files
less their test boards' shunt parts (`devices.two_port_y_bare`; the files include them, and the board's own would count
twice), against the makers' circuits at the pins. The jacks are the 3D solve of `sim/field/launch.py`, joined at the end of each jack's stub (until 2026-12-28 the 3.6 mm of line from there to the solve's own port were in the solve and in the extraction both: 0.1 to 0.2 dB in the as-laid gains). The gate: no more
than 1 dB below the pins' circuit less the path's own line loss (0.034 dB/mm at 5.8 GHz: 35 mm receive, 28 mm transmit)
at 4.9-6.0 GHz.

| chain | 5.0 GHz | 5.5 | 5.8 | 6.0 | 6.5 | gate |
|---|---|---|---|---|---|---|
| receive, as laid (dB) | 32.6 | 31.8 | 32.1 | 32.6 | 32.0 | **not met**: 4.8 dB short at 5.25 GHz, 3.0 dB of it the pad before the demodulator |
| receive, at the pins less the line | 37.2 | 36.4 | 35.8 | 35.6 | 34.6 | |
| transmit, as laid | 33.7 | 35.2 | 33.9 | 34.0 | 31.4 | **not met**: 2.9 dB short at 5.15 GHz |
| transmit, at the pins less the line | 36.3 | 35.2 | 33.4 | 33.2 | 32.6 | |

But for the pad (put in on 2026-12-24, DESIGN_NOTES 19.19) the receive chain is within the gate from about 5.8 GHz up; the transmit chain is from 5.5 to 6.0 GHz. Both miss it toward 5.0 GHz, where the makers' circuits have the amplifiers'
gain peak (near 5.2 GHz) and the board's stages, each a little mismatched, do not. It is recorded, not fixed: at
5.8 GHz the receive chain is 3.6 dB under the reference with the pad and the transmit chain 0.5 dB over it, the transmitter's
small-signal gain is more than 10 dB above what the power amplifier can use, and the parts that set the match are
0402 places that can be changed on the bench.

What the routed board's run changed (2026-11-27; the figures from here on are that day's, before the pad):

- **The PA's output shunt capacitor (C775, 0.3 pF, the maker's test board's) is a place, not fitted.** By sections
  (each terminated in 50 ohm, one shunt part left out at a time): from the PA's output pin to the jack the copper
  as laid lost 1.2 dB more than the reference, flat across the band, and 0.8 to 0.9 dB of it was that capacitor on
  top of the pad's and the line's own capacitance. Without it the whole chain gains 0.4 to 1.0 dB at every frequency
  (33.7 / 35.3 / 34.0 / 34.2 dB at 5.0 / 5.5 / 5.8 / 6.0 GHz against 32.7 / 34.9 / 33.4 / 33.5). The input's 0.3 pF
  stays: without it the chain gains 1.2 dB at 5.0 GHz and loses 1.3 to 1.7 dB at 5.8 to 6.0.
- From the jack to the first LNA's input the board loses 0.4 dB more than the reference; 0.21 dB of that is the
  self-test tap's 1 kohm, by design.
- The same numbers, to 0.01 dB, on last night's routed board (`build/trialX5`): the day's routing did not touch the
  50 ohm chains.
- The planned copper of 2026-11-26 with rev A's lumped launch had read: receive 35.7 / 35.3 / 35.7 / 35.7 dB and
  within the gate, transmit 33.8 / 34.4 / 33.3 / 33.0 and 2.7 dB short at 5.1 to 5.4 GHz.

The makers' reference chokes are Coilcraft's own data since 2026-11-26 (Jason fetched the 0402CS and 0603CS zips and
SPICE notes: `datasheets/rf/sparams/passives/coilcraft`). Their lumped model gives the files exactly and ends just
above each part's self-resonance (0402CS-39N 5.2 GHz, 0603CS-33N 3.7 GHz); above that it is extrapolated. At 5.8 GHz
the 0603CS-33N is 472 ohm capacitive against this board's LQW18AN33N at 481, and the 0402CS-39N 2.3 kohm against the
LQW15AN39N's 3.9 kohm: the substitutions change nothing that matters. The cascade with Coilcraft's parts in the reference (on the board of
2026-11-26, not the table's): receive 35.2 dB, transmit 33.2 dB at 5.8 GHz, both within 0.6 dB of the pins' circuit
less the line.
