# CostasLink-FMC

Low Latency (9 to 10 ns) 5-6 GHz few-kilometer Radio Link for Quantum Position Verification. Your two 1-meter SMA cables going in and out? They add more latency than this board's RF-FPGA-RF round trip!

**One low-latency 5–6 GHz radio link on an FMC card, with seven fast inputs for photon detectors and six fast outputs
for Pockels-cell triggers**,
for quantum position verification. It is designed to answer a message in about 9 to 10 ns, receive jack to transmit
jack: the delay of 1.8 to 2.0 m of RG58 cable.

![The module, rendered by KiCad](docs/images/readme_render_angle.png)

| top: every connector labelled with what it is, in or out, and its limit | bottom: the FMC connector |
|---|---|
| ![Top](docs/images/readme_render_top.png) | ![Bottom](docs/images/readme_render_bottom.png) |

> **Two revisions are here.** To order today: **rev B**, only from `mfg/revB-potential-release-2026-12-26/` (frozen; its KiCad files are at the tag of the same name). **Rev C** is `hardware/` and `mfg/release_revC/`: a candidate, **not finished, not to be ordered yet**.
> It adds a station clock, clean clock jacks, a transmit/receive switch and a calibration tone on a tongue 45 mm long, and has six fast inputs instead of seven. Its state: the top of [`HANDOFF.md`](HANDOFF.md); what it is: [`docs/REVC_PLAN.md`](docs/REVC_PLAN.md).
> The text and pictures below are still rev B's where they do not say otherwise.

**The text below describes rev B.** Rev A is its predecessor, [CostasLink-PYNQ-Z2](https://github.com/gallicchio/CostasLink-PYNQ-Z2),
a different board on a PYNQ-Z2's header, which was built and measured. Rev B is designed, routed and checked for
JLCPCB and has not been ordered: every number below is a simulation or an estimate.

**A potential release** (tag `revB-potential-release-2026-12-26`): kept as a release that can be ordered as it is; further work on time transfer goes on beside it and must not change these files in place.

> **Powering it.** 11 to 15 V at the DC jack, centre positive. **Plug it in first, then switch the supply on**: a live 15 V plug can ring past
> what the input's fuse chip survives. The carrier's own 12 V is enough for a first test; for transmitting at full power use the DC jack.
> First power-up: [docs/BRINGUP.md](docs/BRINGUP.md).

## Why

In quantum position verification, verifiers send a prover challenges by radio and time its answers. A prover that
answers fast enough must be where it claims, because light could not carry the challenge to an accomplice and back
in time. Every nanosecond of electronics is 15 cm of position the prover cannot prove.

So this radio decides each message without a clock. Window comparators slice the demodulated I and Q straight into
the FPGA's fabric. The answer goes from the FPGA's pins through a resistor network straight into the modulator. The
experiment's photon detectors and Pockels cells join the same fast path.

![How the module works: the receive chain, the window comparators, the FPGA, the transmit chain](docs/images/readme_block.svg)

## What it does, so far on paper

| | simulated or estimated | measured |
|---|---|---|
| **turnaround, RX jack to TX jack** (clockless, 1 of 8, ZCU102) | **about 9 to 10 ns**, est.: 1.8 to 2.0 m of RG58 or RG174 (solid polyethylene, 5.05 ns/m). 1.8 ns of it is the board's copper as routed | |
| RX jack to an output jack | about 7 to 11 ns, est. | |
| input jack to TX jack | about 4.5 to 5 ns, est. | |
| received edge at the comparators, 10 to 90 % | 4 ns or less, required | |
| carrier loop | one lock point; locks from anywhere the VCXO reaches in 0.6 to 1.5 ms with a PRBS on; 0.05° rms tracking ([below](#locking-to-the-carrier)) | |
| band | 5 to 6 GHz, receive and transmit, two synthesized LOs | |
| receive gain, RX jack to the demodulator | 31.7 to 32.6 dB across 5.0 to 6.0 GHz (32.0 at 5.8), as laid, a 3 dB pad before the demodulator included | |
| transmit gain, modulator to TX jack | 33.5 to 35.2 dB across 5.0 to 6.0 GHz (33.8 at 5.8), as laid | |
| antenna jacks' return loss | 29 dB or better across 4.9 to 6.0 GHz, 3D field solve on two meshes | |
| range, 3 x 3 grid | 2.6 km with the modules at the dishes; 5.8 km with a +27 dBm PA and an LNA at each dish (est.; [below](#range)) | |
| 50 ohm lines | 0.30 mm grounded coplanar waveguide, 49.8 ohm by 2D field solve, 0.034 dB/mm at 5.8 GHz | |
| power | 974 mA from the carrier's 12 V as rev B's radio (the FMC allows 1 A), 11.7 W typical; 1247 mA, 15.0 W with rev C's station clock and tone: over the standard's 10 W for a module, so a fully used card runs from its own DC jack | |
| cooling | **air across the card, 2 m/s or more**: a 60 to 80 mm 12 V fan beside the card, on the card's own fan header (on at power-up, off from software). In still air the PA's ground lead reaches about 100 C against its 85 C rating; at 2 m/s about 82 C, at 3 m/s about 78 C (est., `sim/thermal.py`, a release gate at 2 m/s). Put the fan close, at full speed | |
| timing inputs | 10 or 25 MHz from a GPSDO, sine (+7 to +13 dBm) or 3.3 V logic from 50 ohm; the 1 pps on IN2; REF OUT to the next module | |
| **time transfer, two modules** (one antenna each, the directions in turn, calibrated side by side) | **5 to 15 ps** between the two FPGAs' timescales; under 1 ps of noise averaged over 1 s (est., [docs/TIME_TRANSFER.md](docs/TIME_TRANSFER.md)). What limits it: calibration, and each module's temperature, 1 to 3 ps/°C | |
| the same, as the link is built (two antennas, carriers 500 MHz apart) | add the reflections: 5 to 15 ps with dishes indoors, 50 to 200 ps with horns or outdoors over the ground (simulated) | |
| a timing mark, one way | 17 ps rms at 38 dB of signal to noise; 1.9 ps averaged over 1 ms and 0.06 ps over 1 s, at 1e5 marks a second (simulated) | |
| frequency transfer | B's clock phase-locked to A's carrier: 0.1 to 0.4 ps rms (1 Hz to 3 kHz), with no drift or slip while the link holds (simulated) | |
| clock comparison | two references, one at each module, compared to 0.1 ps at 1 s (an Allan deviation of about 2e-13), and to a few ps over hours (est.) | |
| a dropout | under 10 ms costs nothing; 1 s costs up to about 1 ns while B coasts, gone within milliseconds of re-lock (simulated) | |
| 1 pps and 10 MHz made at B | add B's output drivers, 5 to 10 ps/°C, unless the output is cabled back into an input (est.) | |
| a time stamp on an input | 6 ps rms with a carry-chain TDC on a ZCU102, 12 on a Zynq-7000 (est.) | |
| inputs | 7 single-threshold inputs (4 on ZCU102 J4): either polarity, a threshold each from a 12-bit DAC, 50 ohm or AC terminated from software | |
| outputs | 6 single-ended outputs (4 on ZCU102 J4), each into 20 m of 50 ohm at 3 V or more, edge under 4 ns, required | |
| carriers | FMC LPC at VADJ 1.8 or 2.5 V: ZCU102, ZC706, ZedBoard; pins mapped and timed on five carrier sites | |
| board | 168 x 68.5 mm, 8 layers, about 830 parts: 76.5 mm on the carrier, 91.5 mm beyond its edge for the jacks, held there by three M2.5 standoffs to a base plate, and a printed holder can take a wrench's push under each jack ([docs/BRINGUP.md](docs/BRINGUP.md) section 2) | |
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

**3 km on the 3 x 3 grid** is 1.2 dB beyond the bare module. A +27 dBm amplifier and an LNA at each dish reach it
with 5.8 dB to spare, and the antenna jacks already carry their DC (10 to 15 V, 0.5 A).

The budget: +20 dBm peak; 24 dBi dishes at both ends (the ones in hand); free space, 107.7 dB at 1 km; a 200 MHz arm
with a 3 dB noise figure, 45 dB of signal to noise at 1 km before any cable. The 3 x 3 grid needs 30 dB and the
5 x 5 34 (a false event an hour), with 6 dB held back for pointing, Fresnel clearance and weather. Without that
reserve every range doubles; 30 dBi dishes add 12 dB and take the bare module to about 10 km. Above +20 dBm the
radiated power is a question for the licence. The working: [`docs/ROOF_AND_LAB.md`](docs/ROOF_AND_LAB.md) section 4.

## The connectors

| connector | direction | keep it within |
|---|---|---|
| TX antenna | out | +20 dBm peak. Its bias tee's 1 uH (L1301) is **not fitted**, so it carries no DC; fitted, 10 to 15 V DC when switched on, and then no instrument without a DC block |
| RX antenna | in | **+16 dBm** at most (the LNA's absolute maximum), and that only with the receive attenuator at 20 dB or more, as it is after power-up (31.75 dB); at 0 dB of attenuation **-20 dBm**, which puts +12 dBm on the demodulator; it takes +15, and the amplifier before it can give more, even through the 3 dB pad (est.); works from -75 to -15 dBm; a bias tee as on TX |
| IN0 to IN6 | in, 50 ohm or AC terminated (set from software) | -2 to +5 V pulses; about ±2.5 V held DC; **±1.5 V at most while the module is off** (its termination is off then, and the input's clamp takes the current). A pulse more than 3 V past the threshold (50 ohm mode) nudges the threshold for its length (DESIGN_NOTES 8). IN2 is the 1 pps. IN4 to IN6 are not wired on ZCU102 J4 |
| OUT0 to OUT5 | out | about 4.8 V into 50 ohm; never driven from outside, never shorted while high (2.5 A through its 2 ohm resistor). OUT4 and OUT5 are not wired on ZCU102 J4 |
| REF IN | in, 50 ohm | 10 or 25 MHz, -2 to +5 V: a sine of +7 to +13 dBm, or 3.3 V logic from a 50 ohm source (its threshold set from software); a Leo Bodnar LBE-1420 or LBE-1421, or another module's REF OUT. Logic or +13 dBm keeps the carrier's phase noise lowest: a +7 dBm sine may add 5° rms (est., `docs/TIME_TRANSFER.md` section 5) |
| REF OUT | out | 3.3 V CMOS through 33 ohm, DC-coupled: 10 MHz or the 25 MHz TCXO. Into 50 ohm, about 1.8 V p-p (its buffer then gives 35 mA at the peak, past the 24 mA its data sheet recommends, within its 50 mA maximum) |
| fan header | out, 4 pins, pin 1 ground | **a PC fan's 3- or 4-pin plug**: 1 ground, 2 +12 V, 3 tachometer, 4 PWM (left open: full speed). 12 V from the module's bus, limited to 0.5 A (0.43 to 0.58 A); a quiet 60 to 80 mm fan draws 0.05 to 0.1 A. On at power-up, off from software. With a supply in the DC jack the fan sees that supply's voltage: use 12 V there, or a fan rated for more |
| DC jack | in, centre positive | **11 to 15 V, a 3 A supply. Needed to send DC up the antenna cables, and for a fully used card** (the FMC's 10 W). The module locks out above about 17.5 V, but the two feeds up the antenna cables do not: never a laptop's 20 V. A reversed plug sees a diode. A plug for a 2.0 or 2.1 mm pin. **Plug in first, switch on second** |
| FMC connector (back) | in from the carrier | 12 V (974 mA typical, 1247 mA with the station clock and the tone, of the 1 A the standard asks a carrier for; a fully used card runs from the DC jack instead), VADJ 1.8 or 2.5 V, 3.3 V auxiliary; the fast signals both ways |

Each connector's name, direction and limit are on the silkscreen beside it; where there is no room, the label stands
off with an arrow. Every part that fits its pads turned round has a pin-1 or cathode mark with nothing printed over
it ([`tools/silk_marks.py`](tools/silk_marks.py)). The reasons for each limit: [`docs/DESIGN_NOTES.md`](docs/DESIGN_NOTES.md)
section 14.

Seven LEDs on the long edge, left to right as the silkscreen names them: power, the receive and transmit
synthesizers locked, the link (the carrier loop's state, set by the FPGA), and a three-step signal bar for pointing
an antenna. One software switch turns them all off, for the optics lab.

| the SMA grid | the right edge: antennas, REF IN, 1 PPS, DC, fan |
|---|---|
| ![The SMA grid's labels](docs/images/readme_render_jacks_grid.png) | ![The right edge's labels](docs/images/readme_render_jacks_edge.png) |

**When to plug in the DC jack.**
- **For the radio, when the fan is on its header.** From the carrier's 12 V alone the card draws 893 mA typical
  and 1.07 A with every part at its maximum; with the 0.08 A fan its cooling needs, 0.97 and 1.17 A
  (`sim/budget_max.py`). The FMC standard asks every carrier for 1 A (none of the three carriers' guides gives a
  figure of its own), and the module's fuse trips at 1.25 A. On the carrier alone it runs on typical figures, with
  no margin once the fan is on; a supply in the jack takes the carrier's 12 V out of the question.
- **Only to power something at the antennas.** Each antenna jack has a bias tee that can put 10 to 15 V DC, up to
  0.5 A, up its cable, for an amplifier at the dish (the transmit jack's only once L1301, a 1 uH 1008, is soldered
  on: it is left off, because through it the transmitter's carrier reached the receive side; DESIGN_NOTES 19.11). That DC comes from the jack alone: two such feeds are more than
  any FMC supplies. Without a supply in the jack the feeds stay off.
- **When a supply is in the jack, it powers everything** and the carrier's 12 V carries nothing. Use 11 to 15 V
  rated for 3 A. Its plug goes in first, and the supply is switched on second: a live plug rings.
- The carrier must be on either way: its VADJ drives the lines to the FPGA, and its auxiliary 3.3 V the identity
  EEPROM.

## Where the time goes

| | rev A (CostasLink-PYNQ-Z2), measured | rev B (this board), on paper |
|---|---|---|
| turnaround, RX jack to TX jack | 20.4 to 25 ns | about 9 to 10 ns |
| received edge at the comparators, 10 to 90 % | 11.5 to 15.8 ns | 4 ns or less, required |
| carrier loop | two lock points, a false lock, 2 s to lock by software | one lock point, 0.6 to 1.5 ms |
| host | a PYNQ-Z2, through its 40-pin header | any FMC carrier at 1.8 or 2.5 V |
| messages | idle and 1 of 4; 1 of 8 over cables | idle and 1 of 8, then 1 of 16 or 24 |
| transmitter | saturated, two-bit ladders | linear, five levels per axis |
| loops (carrier, level, thresholds) | analog, trimmed by software over I2C | closed in the FPGA from a fast ADC on I and Q |
| the board's view of itself | five comparators and an 860 S/s ADC | the ADC as a sampling scope: constellation and edges |
| detectors and Pockels cells | none | seven single-threshold inputs, six outputs |

![Rev A's turnaround against this board's, leg by leg](docs/images/readme_latency.svg)

The 225 ps comparators (TLV3801), LVDS straight into the FPGA, and the FPGA's own LVDS pairs driving the modulator
through resistors take 12 to 16 ns off rev A. The largest unknown is the received edge: rev A's was twice as slow as
its model, so the first bench test is to find out why
([`docs/research/LATENCY_ESTIMATE.md`](docs/research/LATENCY_ESTIMATE.md)).

## The RF chains, as laid

![Receive and transmit gain as laid against the makers' circuits at the pins](docs/images/readme_chains.svg)

Each chain is simulated whole on the routed copper: every passive and amplifier from its maker's measured
S-parameters, the copper extracted from the board. The reference is the makers' own circuits at the pins, less the
line the board needs between them; the target is within 1 dB. The receiver carries a 3 dB pad before the demodulator
that the reference does not have: at 5.8 GHz it is 3.7 dB under, 0.7 dB without the pad, and the transmitter is
0.4 dB over. Toward 5.0 GHz both fall short (the receiver by 4.9 dB, 1.9 without the pad, the transmitter by 3.2 dB at
the worst): the amplifiers' gain peak near 5.2 GHz is not reproduced, and as laid both chains are flatter than the makers'
circuits. A search over the matching parts' values found none that lifts 5.0 GHz without losing gain at 5.8. An
attenuator sets each chain's level, so this costs margin at the low end of the band, not function ([`docs/SIMULATION_PLAN.md`](docs/SIMULATION_PLAN.md)).

## The antenna jack, by 3D field solve

![S11 of the end launch against the through-hole SMA](docs/images/readme_launch.svg)

![The electric field at 5.8 GHz in the end launch](docs/images/readme_field.png)

Rev A's kind of through-hole SMA, solved on a stack of this thickness, reflects half its power at 5.8 GHz: its
centre pin's barrel and stub are about 1 pF to ground. This board's antenna jacks are end launches with every inner
plane cut away under the pad, but for a strip of layer 2's ground 0.25 mm wide along the board's edge. Solved in openEMS
with the connector, pad, taper, vias and the eight-layer stack, they return 29 dB or better across the band
([`sim/field/launch.py`](sim/field/launch.py)); without that strip it would be 17. In the side cut (drawn without the
strip) the field under the pad reaches the bottom pour, which keeps the wide pad near 50 ohm.

## The latency path in copper

![The latency path's nets and the 50 ohm lines in the routed board](docs/images/readme_fastpath.png)

Each leg measured pin to pin through the routed copper, vias included
([`tools/fastpath_lengths.py`](tools/fastpath_lengths.py), [`hardware/checks/fastpath_lengths.json`](hardware/checks/fastpath_lengths.json)):

| leg | its longest net | length | vias | delay |
|---|---|---:|---:|---:|
| demodulator to its 22 ohm back-termination | DEM_QLO_S | 1 mm | 0 | 0.01 ns |
| 22 ohm to the baseband amplifiers (a pair between planes) | DEM_IHI | 98 mm | 2 | 0.71 ns |
| amplifiers to their output resistors | Q_AMPP | 2 mm | 0 | 0.01 ns |
| output resistors to the window comparators | I_OUTP | 8 mm | 0 | 0.05 ns |
| comparators to the FMC (LVDS pairs) | QW3_P | 18 mm | 1 | 0.12 ns |
| FMC to the transmit drive's resistor arrays (pairs, on the back) | TXQ1_N | 62 mm | 0 | 0.38 ns |
| arrays, joined node and divider into the modulator | TXI_JP | 81 mm | 2 | 0.59 ns |
| **turnaround's copper, RX to TX** (the receive leg, and the slowest transmit pair whole) | | | | **1.83 ns** |
| input jacks to their comparators | IN1_JACK | 23 mm | 1 | 0.15 ns |
| input comparators to the FMC (LVDS pairs) | IN3_N | 113 mm | 2 | 0.82 ns |
| FMC to the output drivers, through their level translators | OUT5 | 113 mm | 5 | 0.81 ns |
| output drivers to the jacks | OUT4_JACK | 8 mm | 0 | 0.05 ns |

The receive leg is 0.90 ns. Taken pair by pair, the slowest transmit pair is 0.93 ns from the connector to the
modulator's pin. The antenna jacks are 159 mm from the connector, at the far end of the board from it, and distance
is most of what is left: the board was lengthened by 48 mm for the inputs and outputs (`docs/IO_OPTIONS.md`).

Every differential pair is laid by hand before anything else is routed ([`gen/fastpath.py`](gen/fastpath.py)), as a
pair end to end, at a geometry field-solved on this stack ([`sim/pair_xsec.py`](sim/pair_xsec.py)):

| pairs | where | each pair's two legs |
|---|---|---|
| the FPGA's 8 transmit pairs | one bus on the back, no via, 53 to 62 mm, into four 68 ohm resistor arrays; each axis's joined line then runs 75 to 81 mm to the modulator | equal to 0.00 mm |
| the 9 window and sign comparators' | on the top over the connector, one via pair each, 11 to 18 mm | equal to 0.00 mm |
| the 7 inputs' comparators' | to the connector, one or two via pairs each, 19 to 113 mm | within 0.013 mm |
| the demodulator's I and Q | between planes, back-terminated at the chip, 96 and 99 mm | equal to 0.00 mm |
| the reference clock to the carrier | on the back, no via, 16 mm | equal to 0.00 mm |
| the two LOs, synthesizer to mixer | on the top through their series capacitors | within 0.03 mm (0.3 degrees at 5.8 GHz) |

100 ohm between the legs either way: 0.15 mm tracks 0.15 mm apart outside, 0.12 mm 0.20 mm apart between planes; 68 to
98 % of each pair runs at that gap ([`tools/pair_check.py`](tools/pair_check.py)). Each axis's four pairs join in a
35 ohm line, the impedance of the four in parallel, so a step reaches the modulator once ([`sim/tx_line.py`](sim/tx_line.py)).

## What it costs to build

Five bare boards with two assembled by JLCPCB, itemised as their cart is ([`mfg/cost_estimate.py`](mfg/cost_estimate.py):
fees scaled from an earlier 6-layer order of ours, parts at JLCPCB's prices on 2026-12-24):

| | low | high |
|---|---:|---:|
| bare boards (5): 8-layer engineering, board, ENIG, controlled stack-up, TG155, 4-wire test | $106 | $194 |
| components for 2 boards (141 lines, with JLCPCB's attrition and minimum buys) | $830 | $830 |
| loading the 96 Extended part codes ($2.70 each) | $259 | $259 |
| assembly fees: setup, stencil, SMT and through-hole, fixture, X-ray, depanel | $110 | $110 |
| US duty, 35 % of the goods, pre-collected by JLCPCB | $457 | $488 |
| shipping, UPS Express Saver with duty paid, about 2 weeks door to door | $25 | $40 |
| **total, delivered** | **$1,788** | **$1,921** |
| per assembled board | $894 | $961 |

Most of it is silicon: seventeen 225 ps comparators, three 8-channel DACs, an 80 MS/s ADC, the RF chips. Each further
assembled board adds about $640 to $770 with duty. On 2026-12-24 every part was in
JLCPCB's stock, four of them barely (`docs/ORDER_NOTES.md` says what to buy first). The two antenna jacks of a board
come from Digi-Key, about $10 each, and are soldered by hand; they are not in the table.

## The received trajectories

![From the idle to every message of the 3 x 3 and 5 x 5 grids and back, through the board's own chains, simulated](docs/images/readme_iq.png)

The idle is the carrier, on +I, one step out from zero; the carrier loop locks to it, and the 5 x 5 grid's corner is
11 dB above it, the PA's linear reach. Each message is a 20 ns step from the idle to a grid point and back, decided
once I and Q settle inside its windows. Simulated through the board's own chains:
- each axis's four LVDS pairs, delayed as routed;
- the drive network and the modulator's 750 MHz;
- the TX and RX chains as laid, complex, from the routed copper (1.9 ns of group delay between them);
- the demodulator's 390 MHz and the arms' 320 MHz, and each axis's receive copper;
- the noise of a demonstration across the lab as rev A's was: 10 m of foam coax to a dish at each end, about 16 m
  of air, 59 dB jack to jack. The idle arrives at -50 dBm, 38 dB above the noise in 200 MHz (the 3 x 3 grid needs 30,
  the 5 x 5 34). Sixteen noisy runs a message are drawn faintly round each path.

Each axis's four transmit pairs reach its divider within 0.025 ns of each other (I about 0.03 ns after Q), so little
of a path's shape is skew. The 3 x 3 grid's messages are decided 4.0 to 4.1 ns after the first pair switches, the
5 x 5 grid's in 4.0 to 4.6 ns. Paths to off-axis points
cross other windows on the way, so the gateware decides when both axes have settled. Not modelled: quadrature errors,
the loop's phase noise, the PA's compression (`docs/readme_figures.py`, `iq_trajectories`). Rev A's measured
constellations are in [CostasLink-PYNQ-Z2](https://github.com/gallicchio/CostasLink-PYNQ-Z2) (`docs/TRAJECTORIES.md`).

## Locking to the carrier

The receive LO must sit on the far transmitter's carrier, in frequency and phase. Three stages do it, each well
inside the next:

| | what it does | bandwidth |
|---|---|---|
| the carrier loop, in the FPGA | reads I and Q from the ADC at 80 MS/s; writes the 16-bit DAC (23 Hz a step at the LO) every 6 us, over the serial bus's 5 MHz | 3.1 kHz, 49° of margin with 7 us from sample to DAC |
| the VCXO's control | the DAC through 100 ohm into 10 nF, then the VCXO's modulation input | 15 kHz or more |
| the receive synthesizer (MAX2871) | multiplies the VCXO's 25 MHz by 232 to the LO; rev A's loop filter | 58 to 151 kHz across its VCO's gain, 42 to 50° of margin |

![The closed-loop responses: the carrier loop at 3 kHz inside the VCXO's 15 kHz and the synthesizer's 80 kHz](docs/images/readme_lock_loops.png)

**No Costas loop needed.** The grid is centred on the idle, so a PRBS of messages averages to the idle and the signal
keeps a line at the carrier however busy the link. Rev A's BPSK averaged to nothing, so its Costas loop had two lock
points, 0° and 180°, that nothing could tell apart. This board locks to the line, at one point: the idle on +I.

**How it acquires** (simulated; the gateware is to be written to this):
1. An FFT of 1024 means of 250 ns (±2 MHz in 256 us) finds the carrier, 16 to 20 dB above anything else with a
   3 x 3 PRBS on.
2. The DAC jumps by it; a second FFT 60 us later gives the VCXO's gain, so the next jump lands within about 100 Hz.
3. A phase loop on the angle of every sample's mean pulls in. It has only the one zero.
4. Once the idle's own samples agree within 0.2 rad for 50 us, the loop tracks on them alone and holds through every
   symbol; a watch on the mean's phase sends it back to step 3 past 0.35 rad.

![Time to lock against the starting offset, rev A measured and this board simulated; the lock points of four detectors](docs/images/readme_lock_pullin.png)

**Pull-in.** The two ends can start ±63 ppm apart (±365 kHz at 5.8 GHz). Rev A's analog loop, from its measured
drift: from above the carrier it locked in up to 0.17 s; from 15 to 125 kHz below it parked in a false lock 43 to
49 kHz below; further down it ran to its rail, and software found it again in about 2 s. This board's loop locks from
anywhere in that range in 0.6 to 1.5 ms with a PRBS on; the one miss, -550 kHz, was beyond what that VCXO can reach.

On the right of that figure: the angle of the mean has one lock point; the two detectors that track well (the idle's
samples alone, and decision-directed) have eight false ones each. So they are given the loop only near the lock, and
watched while they hold it.

![The receiver's I and Q as a scope's persistence while the loop locks with a 3 x 3 PRBS on, and the frequency and phase against time](docs/images/readme_lock_prbs.png)

**Locking with a PRBS on**, as a scope would show it: the grid spinning at +250 kHz; after one jump, 35.4 kHz left;
the phase loop taking over at 0.89 ms; locked at 0.06° rms.

![A 5 x 5 PRBS locked three ways, as a scope's persistence, and the phase error against the loop's bandwidth](docs/images/readme_lock_quality.png)

**Locking quality.** Tracking every sample's mean reads each message's Q as phase: 7.2° rms with a 5 x 5 PRBS and a
3 kHz loop, enough to move the corner points 0.46 of a step. Holding through symbols, or deciding each sample against
its nearest point, leaves 0.05° rms: the DAC's 23 Hz steps and the receiver's noise.

| | rev A: an analog Costas loop, measured | rev B: in the FPGA, simulated |
|---|---|---|
| detector | sign(I) x Q: a comparator switching the Q arm | the angle of the ADC's samples: their mean to pull in, the idle's alone to track |
| lock points | two, 0° and 180° | one: the idle on +I |
| pull-in | from above, in up to 0.17 s; from 15 to 125 kHz below, a false lock; further below, a rail | from anywhere the VCXO reaches, in 0.6 to 1.5 ms |
| recovery | about 2 s, by software | the gateware's own: about 1 ms |
| false locks | 43 to 49 kHz below the carrier; an interferer drags it to a rail | none while pulling in; the trackers' false zeros are fenced off by the watch |
| bandwidth | 2.8 to 4.5 kHz, damping 0.4 to 0.9, both moving with the level | 3.1 kHz at any level: an angle, and a gain the FFT measured |
| phase error with data on | not measured | 0.05° rms tracking the idle, a 5 x 5 PRBS across the lab |
| offsets | the Q arm's mid-point 4 to 10 mV from its integrator's reference | read with the carrier off, and subtracted |

Not modelled: the oscillators' phase noise (neither data sheet gives any), interferers, the level loop. The simulation
is [`sim/lock/carrier_loop.py`](sim/lock/carrier_loop.py).

## Setting up an experiment with it

The first power-up of a board, rail by rail and connector by connector: [`docs/BRINGUP.md`](docs/BRINGUP.md). Then
[`docs/EXPERIMENT_SETUP.md`](docs/EXPERIMENT_SETUP.md): where the time goes at a station (every metre of cable route
costs more than this module), the bring-up order, where the boards go, synchronizing the verifiers without trusting
the prover, what to calibrate, how to measure latency without fooling yourself, and what rev A's bench taught.

## What is here

| path | what |
|---|---|
| [`docs/images/CostasLink-FMC_schematic.pdf`](docs/images/CostasLink-FMC_schematic.pdf) | the schematic: page 1 a block diagram of the eleven sheets, every signal between them a wire; drawn from the model and read back pin by pin |
| [`PLAN.md`](PLAN.md), [`docs/DESIGN_NOTES.md`](docs/DESIGN_NOTES.md) | the specification; each block's decisions and their reasons |
| [`gen/`](gen/), [`hardware/`](hardware/) | the circuit model, the schematic and board generators, and the KiCad project they write |
| [`sim/`](sim/), [`docs/SIMULATION_PLAN.md`](docs/SIMULATION_PLAN.md) | the field solves, the chains as laid, the carrier loop; what each found |
| [`docs/INTERFACES.md`](docs/INTERFACES.md), [`gateware/`](gateware/) | every signal on the FMC connector; the constraints and timing for five carrier sites |
| [`gateware/bringup/`](gateware/bringup/README.md) | gateware and a PC program for a first power-up on a ZedBoard, and a board simulated from the netlist to run them against; no real board has seen them |
| [`docs/OPTICS_IO.md`](docs/OPTICS_IO.md) | the inputs and outputs, for whoever connects detectors and Pockels drivers; what a part swap changes |
| [`docs/IO_OPTIONS.md`](docs/IO_OPTIONS.md) | how the inputs and outputs were chosen: the FMC's spare pins, the options, what the chosen one cost in length and latency |
| [`docs/ORDER_NOTES.md`](docs/ORDER_NOTES.md), [`docs/FRU_EEPROM.md`](docs/FRU_EEPROM.md) | the options to set on the JLCPCB order; the identity EEPROM to write before first power-up on a ZCU102 |
| [`tools/final_checks.py`](tools/final_checks.py), [`mfg/make_release.py`](mfg/make_release.py) | every release gate in one run; the JLCPCB files |
| [`design-reviews/DESIGN_REVIEW_PROMPT.md`](design-reviews/DESIGN_REVIEW_PROMPT.md) | a top-to-bottom design review of the card, written for other AI models to run, each in its own folder there |

## Design rules

The documents and code here cite `CLAUDE_PCB.md` by section number. That file is now
[ai-pcb-design](https://github.com/gallicchio/ai-pcb-design), a public guide to the lessons of
these boards; its [LEGACY.md](https://github.com/gallicchio/ai-pcb-design/blob/main/LEGACY.md)
says where each old section went.

## Credits

Designed by Jason Gallicchio with Claude (Anthropic's Fable 5.2 and Opus 5.5, in Claude Code), starting 2026-11-25.
Every prompt and response is in [`CLAUDE_CODE_CHAT.md`](CLAUDE_CODE_CHAT.md). Hardware CERN-OHL-P-2.0
([`LICENSE-HARDWARE.txt`](LICENSE-HARDWARE.txt)), software MIT ([`LICENSE`](LICENSE)).

---

If you work on quantum position verification, low-latency radio or fast optical timing, and want to build on this,
compare notes or try a board: **jason@hmc.edu**
