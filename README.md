# CostasLink-FMC

Low Latency (8 to 9 ns) 5-6 GHz few-kilometer Radio Link for Quantum Position Verification. Those two 1-meter SMA cables going in and out? They add more latency than this board's RF-FPGA-RF round trip!

**One low-latency 5–6 GHz radio link on an FMC card, with photon-detector inputs and Pockels-cell trigger outputs**,
for quantum position verification. It is designed to answer a message in about 8 to 9 ns, receive jack to transmit
jack: the time a signal spends in 1.6 to 1.8 m of RG58 cable.

![The module, rendered by KiCad](docs/images/readme_render_angle.png)

| top: every connector labelled with what it is, in or out, and its limit | bottom: the FMC connector |
|---|---|
| ![Top](docs/images/readme_render_top.png) | ![Bottom](docs/images/readme_render_bottom.png) |

Rev A of this board is designed, routed and checked for JLCPCB; nothing has been ordered or built yet. Every number
below is a simulation or an estimate, beside a column for the measurement. Parts with no maker's 3D model are drawn as
plain bodies of their size.

## Why

In quantum position verification, verifiers send a prover challenges by radio and time its answers. A prover who
answers fast enough must be where it claims to be, because light could not have carried the challenge to an
accomplice and back in time. Every nanosecond the prover's electronics spend is 15 cm of position it cannot prove. So
this radio decides each message without a clock: window comparators slice the demodulated I and Q straight into the
FPGA's fabric, and the answer goes from the FPGA's pins through a resistor network straight into the modulator. The
experiment's photon detectors and Pockels cells connect to the same fast path.

![How the module works: the receive chain, the window comparators, the FPGA, the transmit chain](docs/images/readme_block.svg)

## What it does, so far on paper

| | simulated or estimated | measured |
|---|---|---|
| **turnaround, RX jack to TX jack** (clockless, 1 of 8, ZCU102) | **about 8 to 9 ns**, est.: the delay of 1.6 to 1.8 m of RG58 or RG174 cable (solid polyethylene, 5.05 ns/m). 1.1 ns of it is the board's copper as routed | |
| RX jack to a trigger jack | about 7 to 11 ns, est. | |
| detector jack to TX jack | about 4.5 to 5 ns, est. | |
| received edge at the comparators, 10 to 90 % | 4 ns or less, required | |
| carrier loop | one lock point; locks from anywhere the VCXO reaches in 0.8 to 1.5 ms with a PRBS on; 0.02° rms tracking ([Locking](#locking-to-the-carrier)) | |
| band | 5 to 6 GHz, receive and transmit, two synthesized LOs | |
| receive gain, RX jack to the demodulator | 34.9 to 36.1 dB across 5.0 to 6.0 GHz (35.6 at 5.8), as laid | |
| transmit gain, modulator to TX jack | 33.7 to 35.3 dB across 5.0 to 6.0 GHz (34.0 at 5.8), as laid | |
| antenna jacks' return loss | 23.1 dB or better across 4.9 to 6.0 GHz, 3D field solve | |
| range, 3 x 3 grid | 2.6 km with the modules at the dishes; 5.8 km with a +27 dBm PA and an LNA at each dish (est.; [Range](#range)) | |
| 50 ohm lines | 0.30 mm grounded coplanar waveguide, 49.8 ohm by 2D field solve, 0.034 dB/mm at 5.8 GHz | |
| power | 852 mA from the carrier's 12 V (the FMC allows 1 A), 10.2 W typical; or from its own DC jack | |
| timing inputs | 10 or 25 MHz from a GPSDO, sine (+7 to +13 dBm) or 3.3 V logic from 50 ohm; 1 pps; REF OUT to the next module | |
| detector inputs | 2, either polarity, each with thresholds from 12-bit DACs | |
| trigger outputs | 4, each into 20 m of 50 ohm at 3 V or more, edge under 4 ns, required | |
| carriers | FMC LPC at VADJ 1.8 or 2.5 V: ZCU102, ZC706, ZedBoard; pins mapped and timed on five carrier sites | |
| board | 120 x 68.5 mm, 8 layers, 682 parts: 76.5 mm on the carrier, 43.5 mm beyond its edge for the jacks | |
| enclosure | none of its own: it rides on its carrier, in the lab or in the carrier's box on the roof | |

## Range

How far one link reaches at 5.8 GHz, by link budget (est.), for the 3 x 3 grid (idle and 1 of 8) and the 5 x 5:

| set-up, the same at both ends | 3 x 3 | 5 x 5 |
|---|---|---|
| module at the dish, 1 m of cable, no amplifiers | **2.6 km** | 1.6 km |
| module in the lab, 20 m of LMR-400 to each dish | 0.55 km | 0.35 km |
| module in the lab, 20 m of LMR-600 to each dish | 0.9 km | 0.6 km |
| 20 m of cable; a +20 dBm PA and an LNA at each dish | 2.6 km | 1.6 km |
| 20 m of cable; a +27 dBm PA and an LNA at each dish | **5.8 km** | 3.7 km |
| 20 m of cable; a +30 dBm PA and an LNA at each dish | 8.2 km | 5.2 km |

**3 km on the 3 x 3 grid** is 1.2 dB beyond the bare module, and within reach, with 5.8 dB to spare, of a +27 dBm
amplifier and an LNA at each dish. The module's antenna jacks already carry their DC (10 to 15 V, 0.5 A).

The budget: +20 dBm peak from the module; 24 dBi dishes at both ends (the ones already in hand); free space (107.7 dB at 1 km); the
receiver's noise in a 200 MHz arm with a 3 dB noise figure, which gives 45 dB of signal to noise at 1 km before any
cable; 30 dB needed for the 3 x 3 grid and 34 for the 5 x 5 (a false event an hour); and 6 dB held back for pointing,
Fresnel-zone clearance and weather. Without that reserve every range doubles. Dish gain counts at both ends: 30 dBi
dishes (about 0.7 m) in place of 24 dBi add 12 dB, and take the bare module to about 10 km. A lab station at one end
only lands halfway between its rows. Above +20 dBm, the radiated power is a question for the licence. The working is
in [`docs/ROOF_AND_LAB.md`](docs/ROOF_AND_LAB.md) section 4.

## The connectors

Every connector carries its name, its direction and its limit on the silkscreen beside it; where the parts round a
jack leave no room, the label stands off and an arrow points to it. Every part that fits its pads turned round (84
of them) has a pin-1 or cathode mark with nothing printed over it, and a 0.5 mm dot as well where the footprint's
own mark is small ([`tools/silk_marks.py`](tools/silk_marks.py)); reference designators are printed only where
they cover nothing.

| the SMA grid | the right edge: antennas, REF IN, 1 PPS, DC |
|---|---|
| ![The SMA grid's labels](docs/images/readme_render_jacks_grid.png) | ![The right edge's labels](docs/images/readme_render_jacks_edge.png) |

| connector | direction | keep it within |
|---|---|---|
| TX antenna | out | +20 dBm peak; **10 to 15 V DC on it when the mast feed is on**: no instrument without a DC block then |
| RX antenna | in | **+16 dBm** at most (the LNA's absolute maximum); works from -75 to -15 dBm; the mast feed as TX |
| detector A, B | in, 50 ohm | -2 to +5 V pulses; about ±2.5 V held DC |
| trigger 0 to 3 | out | about 4.5 V into 50 ohm; never driven from outside |
| REF IN | in, 50 ohm | 10 or 25 MHz: a sine of +7 to +13 dBm, or 3.3 V logic from a 50 ohm source (a Leo Bodnar LBE-1420 or LBE-1421; another module's REF OUT) |
| REF OUT | out | 3.3 V CMOS through 33 ohm: 10 MHz or the 25 MHz TCXO |
| 1 PPS IN | in, 10 kohm | 2.5 to 5 V; a 3.3 V pulse from a 50 ohm source (an LBE-1421's 1 PPS) arrives whole |
| DC jack | in, centre positive | 10.5 to 15 V to run (locked out above about 15.6 V; survives 28 V; a reversed plug sees a diode); 2.5 A limit |
| FMC connector (back) | in from the carrier | 12 V (852 mA of its 1 A), VADJ 1.8 or 2.5 V, 3.3 V auxiliary; the fast signals both ways |

The reasons for each are in [`docs/DESIGN_NOTES.md`](docs/DESIGN_NOTES.md) section 14.

**Power: the FMC connector or the DC jack.** Every rail of the module is made from one 12 V bus. The carrier's 12 V
(FMC pins C35 and C37) and the DC jack each reach it through an electronic fuse:
- **From the FMC alone the whole radio runs**: 852 mA typical of the 1 A the FMC standard allows (the fuse trips at
  1.25 A). Nothing else is needed on a ZCU102, a ZC706 or a ZedBoard.
- **The DC jack (10.5 to 15 V) is needed for the DC up the antenna cables** (a mast amplifier or converter, 0.5 A a
  jack): those two feeds are wired to the jack only. It is also how the module runs off a carrier.
- **With both there, the jack carries everything** and the carrier's 12 V nothing: the choice for a carrier that
  should not give an ampere through its FMC, or a hot day.
- The carrier's VADJ (1.8 or 2.5 V) powers only the lines to the FPGA, and its auxiliary 3.3 V the identity EEPROM;
  its main 3.3 V is not used. So the carrier must be on for the module to be talked to, whichever way it is powered.

## Where the time goes

This board follows [CostasLink-PYNQ-Z2](https://github.com/gallicchio/CostasLink-PYNQ-Z2) (rev A in what follows),
which was built and measured. Its measurements, beside what this board is designed for:

| | rev A (CostasLink-PYNQ-Z2), measured | this board, on paper |
|---|---|---|
| turnaround, RX jack to TX jack | 20.4 to 25 ns | about 8 to 9 ns |
| received edge at the comparators, 10 to 90 % | 11.5 to 15.8 ns | 4 ns or less, required |
| carrier loop | two lock points, a false lock, 2 s to lock by software | one lock point, 0.8 to 1.5 ms |
| host | a PYNQ-Z2, through its 40-pin header | any FMC carrier at 1.8 or 2.5 V |
| messages | idle and 1 of 4; 1 of 8 over cables | idle and 1 of 8, then 1 of 16 or 24 |
| transmitter | saturated, two-bit ladders | linear, five levels per axis |
| loops (carrier, level, thresholds) | analog, trimmed by software over I2C | closed in the FPGA from a fast ADC on I and Q |
| the board's view of itself | five comparators and an 860 S/s ADC | the ADC as a sampling scope: constellation and edges |
| detectors and Pockels cells | none | two detector inputs with thresholds, four trigger outputs |

![Rev A's turnaround against this board's, leg by leg](docs/images/readme_latency.svg)

The comparators (TLV3801, 225 ps at 50 mV of overdrive), LVDS straight into the FPGA, and the FPGA's own LVDS pairs
driving the modulator through a resistor network take 12 to 16 ns off rev A. The largest unknown is the received edge:
rev A's was twice as slow as its model predicted, so the first bench test is to find out why
([`docs/research/LATENCY_ESTIMATE.md`](docs/research/LATENCY_ESTIMATE.md)).

## The RF chains, as laid

![Receive and transmit gain as laid against the makers' circuits at the pins](docs/images/readme_chains.svg)

Each chain is simulated whole on the routed copper. Every passive comes from its maker's measured S-parameters, the
amplifiers from their makers' measured files, and the copper is extracted from the board. The reference is the
makers' own circuits placed at the pins, less the loss of the line the board needs between them, and the target is
to be within 1 dB of it. At 5.8 GHz the receiver is 0.2 dB under it and the transmitter 0.6 dB over. Toward 5.0 GHz
both fall short, the receiver by 1.7 dB and the transmitter by 2.9 dB at the worst frequency: the amplifiers' own
gain peak near 5.2 GHz is not reproduced. An attenuator sets each chain's level (the transmitter has more than 10 dB
of gain to spare), so the shortfall costs link margin at the low end of the band, not function; it is tracked in
[`docs/SIMULATION_PLAN.md`](docs/SIMULATION_PLAN.md).

## The antenna jack, by 3D field solve

![S11 of the end launch against the through-hole SMA](docs/images/readme_launch.svg)

![The electric field at 5.8 GHz in the end launch](docs/images/readme_field.png)

Rev A's kind of through-hole SMA, field-solved on a six-layer stack of this thickness, reflects half its power at
5.8 GHz. Its centre pin's barrel and stub look like a 1 pF capacitor to ground. This board's antenna jacks are end
launches with all six inner planes cut away under the pad. Solved in openEMS with the connector, the pad, the taper,
the vias and the eight-layer stack, they reach 23 dB return loss or better across the band
([`sim/launch/endlaunch.py`](sim/launch/endlaunch.py)). In the side cut, the field under the 1.5 mm pad reaches all
the way down to the bottom pour: with the inner planes cut away, the wide pad that takes the pin keeps close to
50 ohm. Seen from above, the field leaves the pad's wide gaps and narrows into the line's.

## The latency path in copper

![The latency path's nets and the 50 ohm lines in the routed board](docs/images/readme_fastpath.png)

The critical paths, measured pin to pin through the routed copper, vias included, between the chips and connectors
on each leg ([`tools/fastpath_lengths.py`](tools/fastpath_lengths.py),
[`hardware/checks/fastpath_lengths.json`](hardware/checks/fastpath_lengths.json)):

| leg | its longest net | length | vias | delay |
|---|---|---:|---:|---:|
| demodulator to its 22 ohm back-termination | DEM_QLO_S | 1 mm | 0 | 0.01 ns |
| 22 ohm to the baseband amplifiers (a pair between planes) | DEM_IHI | 50 mm | 2 | 0.37 ns |
| amplifiers to their output resistors | Q_AMPP | 2 mm | 0 | 0.01 ns |
| output resistors to the window comparators | I_OUTP | 8 mm | 0 | 0.05 ns |
| comparators to the FMC (LVDS pairs) | QW3_P | 16 mm | 1 | 0.10 ns |
| FMC to the transmit drive's resistor arrays (pairs, on the back) | TXQ1_N | 62 mm | 0 | 0.38 ns |
| arrays, joined node and divider into the modulator | TXI_JP | 33 mm | 2 | 0.25 ns |
| **turnaround's copper, RX to TX** | | | | **1.13 ns** |
| detector inputs to their comparators | DETB_DIV | 19 mm | 2 | 0.15 ns |
| detector comparators to the FMC | DET_B_P | 20 mm | 1 | 0.13 ns |
| FMC to the trigger drivers | TRIG2 | 58 mm | 3 | 0.44 ns |
| trigger drivers to the jacks | TRIG0_JACK | 11 mm | 0 | 0.07 ns |

The transmit figure is taken pair by pair, from the connector through its resistor, the joined node and the divider to
the modulator's pin: 0.58 ns for the slowest of the eight. The antenna jacks are 111 mm from the connector, and
distance is most of what is left.

Every differential pair is laid by hand before anything else is routed ([`gen/fastpath.py`](gen/fastpath.py)), as a
pair from end to end, at a geometry field-solved on this stack ([`sim/pair_xsec.py`](sim/pair_xsec.py)):

| pairs | where | each pair's two legs |
|---|---|---|
| the FPGA's 8 transmit pairs | one bus on the back, no via, 53 to 62 mm, into four 68 ohm resistor arrays beside the modulator | equal to 0.00 mm |
| the 9 window and sign comparators' and the 4 detectors' | on the top over the connector, one via pair each, 13 to 20 mm | equal to 0.00 mm |
| the demodulator's I and Q | between planes, back-terminated at the chip, 48 and 50 mm | equal to 0.00 mm |
| the reference clock to the carrier | on the back, no via, 16 mm | equal to 0.00 mm |
| the two LOs, synthesizer to mixer | on the top through their series capacitors | within 0.03 mm (0.3 degrees at 5.8 GHz) |

Tracks are 0.15 mm, 0.15 mm apart, on an outer layer and 0.12 mm, 0.20 mm apart, between planes: 100 ohm between the
legs either way. 74 to 97 % of each pair runs at that gap; the rest is its two ends. The release is held to this by
[`tools/pair_check.py`](tools/pair_check.py) ([`hardware/checks/pairs.json`](hardware/checks/pairs.json)). The node
that each axis's four pairs join in is a 35 ohm line, the impedance of the four resistors and their pairs side by
side, so a step reaches the modulator once ([`sim/tx_line.py`](sim/tx_line.py)).

## What it costs to build

Five bare boards with two assembled by JLCPCB, itemised as their cart is (`mfg/cost_estimate.py`: the fees from an
earlier 6-layer order of ours, scaled to this board's 82 cm2 and its eight layers; the parts at JLCPCB's prices on
2026-11-26):

| | low | high |
|---|---:|---:|
| bare boards (5): 8-layer engineering, board, ENIG, controlled stack-up, TG155, 4-wire test | $89 | $188 |
| components for 2 boards (131 lines, with JLCPCB's attrition and minimum buys) | $839 | $839 |
| loading the 93 Extended part codes ($2.70 each) | $251 | $251 |
| assembly fees: setup, stencil, SMT and through-hole, fixture, X-ray, depanel | $107 | $107 |
| consigned parts (every part is in JLCPCB's stock for 2 boards) | $0 | $0 |
| US duty, 35 % of the goods, pre-collected by JLCPCB | $450 | $485 |
| shipping, UPS Express Saver with duty paid, about 2 weeks door to door | $25 | $40 |
| **total, delivered** | **$1,761** | **$1,910** |
| per assembled board | $881 | $955 |

Most of it is silicon: thirteen 225 ps comparators, three 8-channel DACs, an 80 MS/s ADC, the RF chips. Each further
assembled board adds about $560 with duty.

## The received trajectories

![From the idle to every message of the 3 x 3 and 5 x 5 grids and back, through the board's own chains, simulated](docs/images/readme_iq.png)

The idle is the carrier, on +I, about one step out from zero: the carrier loop locks to it, and the 5 x 5 grid's corner
is 11 dB above it, the PA's linear reach. Each message is a 20 ns step from the idle to a point of the grid and back,
and the window comparators decide it once I and Q have settled inside its windows. The paths are simulated through
the board's own chains:
- each axis's four LVDS pairs, delayed as routed;
- the drive network and the modulator's 750 MHz;
- the TX and RX RF chains as laid, complex, from the routed copper's cascade (1.9 ns of group delay between them);
- the demodulator's 390 MHz and the arms' 283 MHz;
- each axis's receive copper;
- the receiver's noise of a demonstration across the lab as rev A's was: each board on 10 m of foam coax to a dish,
  about 16 m of air, 59 dB jack to jack as measured on rev A (less its T/R switches, which this board does not have).
  With +20 dBm at the 5 x 5 grid's corner, the idle reaches the RX jack at -50 dBm: 38 dB above the noise in 200 MHz,
  where the 3 x 3 grid needs 30 and the 5 x 5 34. Sixteen runs a message, drawn faintly round the noiseless path.

The transmit pairs arrive nearly together as routed (I's four over 0.02 ns, Q's over 0.01 ns, the I axis 0.03 ns after
the Q), so little of a path's shape is skew. The 3 x 3 grid's messages are decided 3.7 to
3.8 ns after the first pair switches, the 5 x 5 grid's in 3.7 to 4.2 ns: its outer points must cross the +-1.5
thresholds as well. Paths to off-axis points cross other messages' windows on the way, so the gateware decides when
both axes have settled, not on the first window entered. Not modelled: the modulator's and demodulator's quadrature
errors, the carrier loop's phase noise, the PA's compression (`docs/readme_figures.py`, `iq_trajectories`).
Rev A's measured constellations, and the study of its schemes they came from, are in
[CostasLink-PYNQ-Z2](https://github.com/gallicchio/CostasLink-PYNQ-Z2) (`docs/TRAJECTORIES.md`, `bringup/plots/`).

## Locking to the carrier

The receive LO must sit on the far transmitter's carrier, in frequency and in phase. Three stages do it, each well
inside the next:

| | what it does | bandwidth |
|---|---|---|
| the carrier loop, in the FPGA | reads I and Q from the ADC at 80 MS/s; writes the 16-bit DAC (23 Hz a step at the LO) once a microsecond | 3.1 kHz, 60° of margin with 2 us from sample to DAC |
| the VCXO's control | the DAC through 100 ohm into 10 nF, then the VCXO's modulation input | 15 kHz or more |
| the receive synthesizer (MAX2871) | multiplies the VCXO's 25 MHz by 232 to the LO; rev A's loop filter, which locked there | 58 to 151 kHz across its VCO's gain, 42 to 50° of margin |

![The closed-loop responses: the carrier loop at 3 kHz inside the VCXO's 15 kHz and the synthesizer's 80 kHz](docs/images/readme_lock_loops.png)

**Why a PRBS needs no Costas loop here.** The grid is centred on the idle, so a PRBS of messages averages to the
idle: the received signal keeps a line at the carrier however busy the link. Rev A's BPSK had none (+1 and -1 average
to nothing), so its loop squared the data away, sign(I) x Q, a Costas loop, and so had two lock points, 0° and 180°,
that nothing could tell apart. This board locks to the line, with one lock point: the idle on +I.

**How it acquires** (simulated; the gateware is to be written to this):
1. An FFT of 1024 means of 250 ns (+-2 MHz in 256 us) finds the carrier, 16 to 20 dB above anything else with a 3 x 3
   PRBS on.
2. The DAC jumps by it; 60 us later a second FFT, and the two give the VCXO's gain (its data sheet gives only the
   range), so the next jump lands within about 100 Hz.
3. A phase loop on the angle of every sample's mean pulls in. It has only the one zero.
4. Once the idle's own samples read the phase within 0.2 rad for 50 us, and the mean's phase over 128 us agrees, the
   loop tracks on the idle's samples alone: it holds through every symbol. A watch on the mean's phase over 0.5 ms
   sends it back to step 3 past 0.35 rad.

![Time to lock against the starting offset, rev A measured and this board simulated; the lock points of four detectors](docs/images/readme_lock_pullin.png)

**Pull-in and false locks.** The two ends' oscillators can start up to +-63 ppm apart (+-365 kHz at 5.8 GHz: the
VCXO's +-50 ppm and the far TCXO's +-13). Rev A's analog loop, from its own measured drift integrated from each start
(three carriers):
- from anywhere above the carrier it came down to the lock, in up to 0.17 s;
- from 15 to 20 kHz below down to 90 to 125 kHz below it parked in a false lock, 43 to 49 kHz below;
- from further down it ran to its rail and stayed.

Software found it again in about 2 s. This board's loop locks from anywhere in that range, 0.8 to 1.5 ms after the
carrier appears, with a PRBS on. The one start it missed, -550 kHz, was beyond what that VCXO (at 0.85 of its nominal
gain) can reach.

On the right of that figure are the detectors' lock points:
- the angle of the mean has one;
- the two that track well, the idle's samples alone and decision-directed (each sample against its nearest point,
  the Costas loop's generalisation), have eight false ones each, where the grid turned by 36 to 135° puts other
  points in the idle's window or in the wrong cells.

That is why those two are handed the loop only near the lock, and watched while they hold it.

![The receiver's I and Q as a scope's persistence while the loop locks with a 3 x 3 PRBS on, and the frequency and phase against time](docs/images/readme_lock_prbs.png)

**Locking with a PRBS on**, as a scope would show it:
1. the grid spinning at +250 kHz;
2. after one jump (a VCXO 15 % stronger than nominal), 36.5 kHz left;
3. the phase loop taking over at 41°;
4. locked, 0.03° rms.

It takes 1.13 ms in all.

![A 5 x 5 PRBS locked three ways, as a scope's persistence, and the phase error against the loop's bandwidth](docs/images/readme_lock_quality.png)

**Locking quality.** Tracking every sample's mean takes each message's Q as phase. With a 5 x 5 PRBS and a 3 kHz loop
that is 6.5° rms, which moves the corner points 0.41 of a step rms against windows +-0.5 wide; a 300 Hz loop still
leaves 2.4°. Holding through symbols, or deciding each sample against its nearest point, leaves 0.02 to 0.03° rms:
the DAC's 23 Hz steps (0.017° alone) and the receiver's noise across the lab.

| | rev A: an analog Costas loop, measured | this board: in the FPGA, simulated |
|---|---|---|
| detector | sign(I) x Q: a comparator switching the Q arm | the angle of the ADC's samples: their mean to pull in, the idle's alone to track |
| lock points | two, 0° and 180° | one: the idle on +I |
| pull-in | from above, in up to 0.17 s; from 15 to 125 kHz below, a false lock; further below, a rail | from anywhere the VCXO reaches, in 0.8 to 1.5 ms |
| recovery | about 2 s, by software | the gateware's own: about 1 ms |
| false locks | 43 to 49 kHz below the carrier; an interferer drags it to a rail | none while pulling in; the trackers' false zeros are fenced off by the watch |
| bandwidth | 2.8 to 4.5 kHz, damping 0.4 to 0.9, both moving with the level | 3.1 kHz at any level: an angle, and a gain the FFT measured |
| phase error with data on | not measured | 0.02° rms tracking the idle, a 5 x 5 PRBS across the lab |
| offsets | the Q arm's mid-point 4 to 10 mV from its integrator's reference | read with the carrier off, and subtracted |

Not modelled:
- the VCXO's and TCXO's phase noise (neither data sheet gives any);
- interferers (rev A's study of them is its `docs/LOCK.md`);
- the level loop (the idle's level is taken as held).

The simulation is `sim/lock/carrier_loop.py`; its numbers are in `sim/lock/out/lock.json`.

## Setting up an experiment with it

[`docs/EXPERIMENT_SETUP.md`](docs/EXPERIMENT_SETUP.md) covers:
- where the time goes at a station: every metre of cable route costs more than this module;
- the bring-up order;
- where the boards go;
- synchronizing the verifiers without trusting the prover;
- what to calibrate;
- how to measure latency without fooling yourself;
- what rev A's bench taught.

## What is here

| path | what |
|---|---|
| [`PLAN.md`](PLAN.md) | the specification: decisions, the interface, the circuits, the order of work |
| [`docs/DESIGN_NOTES.md`](docs/DESIGN_NOTES.md) | each block's decisions and their reasons |
| [`gen/`](gen/) | the circuit model ([`model.py`](gen/model.py), [`blocks.py`](gen/blocks.py), [`parts/`](gen/parts/): each part transcribed from its data sheet with citations), the schematic ([`draw.py`](gen/draw.py)) and the board ([`board.py`](gen/board.py), [`copper.py`](gen/copper.py)), all generated |
| [`hardware/`](hardware/) | the KiCad project the generators write; [`hardware/checks/`](hardware/checks/) has DRC, ERC and the fast path's lengths |
| [`docs/images/CostasLink-FMC_schematic.pdf`](docs/images/CostasLink-FMC_schematic.pdf) | the whole schematic, drawn from the model by [`gen/draw.py`](gen/draw.py) and read back pin by pin |
| [`mfg/make_release.py`](mfg/make_release.py) | writes the gerbers, drill, BOM and placement for JLCPCB from the board into `mfg/release/` (not kept in the repository before an order) |
| [`sim/`](sim/) | the 2D and 3D field solves, the chains as laid, the transmit drive from the FPGA maker's driver models, the carrier loop ([`sim/lock/`](sim/lock/)) |
| [`docs/SIMULATION_PLAN.md`](docs/SIMULATION_PLAN.md) | every simulation, what it found, and what changed because of it |
| [`docs/INTERFACES.md`](docs/INTERFACES.md) | every signal on the FMC connector, checked on five carrier sites |
| [`gateware/`](gateware/) | a constraint file for each carrier site, and the clockless path timed on each |
| [`docs/EXPERIMENT_SETUP.md`](docs/EXPERIMENT_SETUP.md) | how to set up the experiments, and what rev A taught |
| [`docs/ROOF_AND_LAB.md`](docs/ROOF_AND_LAB.md), [`docs/SYNCHRONIZATION.md`](docs/SYNCHRONIZATION.md) | where the boards go; how the verifiers agree in time |
| [`docs/DESIGN_REVIEW_PROMPT.md`](docs/DESIGN_REVIEW_PROMPT.md) | a top-to-bottom design review, written for other AI agents to run |
| [`tools/final_checks.py`](tools/final_checks.py) | every release gate in one run |
| [`CLAUDE_CODE_CHAT.md`](CLAUDE_CODE_CHAT.md) | every prompt and response |

## Credits

Designed by Jason Gallicchio with Claude (Anthropic's Fable 5.2 and Opus 5.5, in Claude Code), starting 2026-11-25.
Every prompt and response is in [`CLAUDE_CODE_CHAT.md`](CLAUDE_CODE_CHAT.md). Hardware CERN-OHL-P-2.0
([`LICENSE-HARDWARE.txt`](LICENSE-HARDWARE.txt)), software MIT ([`LICENSE`](LICENSE)).

---

If you work on quantum position verification, low-latency radio or fast optical timing, and want to build on this,
compare notes or try a board: **jason@hmc.edu**
