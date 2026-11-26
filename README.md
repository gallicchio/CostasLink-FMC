# CostasLink-FMC

Low Latency (~10 ns) 5-6 GHz 3 km Radio Link for Quantum Position Verification

**One low-latency 5–6 GHz radio link on an FMC card, with photon-detector inputs and Pockels-cell trigger outputs**,
for quantum position verification. It follows [CostasLink-PYNQ-Z2](https://github.com/gallicchio/CostasLink-PYNQ-Z2)
(rev A), which measured 20.4 to 25 ns from its receive jack to its transmit jack. This board is designed for about 8
to 9 ns.

![The module, rendered by KiCad](docs/images/readme_render_angle.png)

Rev A of this board is designed and in its last routing passes for JLCPCB; nothing has been ordered or built yet. The
renders and the copper map show the latest routed board. Every number below is a simulation or an estimate, beside a
column for the measurement.

## Why

In quantum position verification, verifiers send a prover challenges by radio and time its answers. A prover who
answers fast enough must be where it claims to be, because light could not have carried the challenge to an
accomplice and back in time. Every nanosecond the prover's electronics spend is 15 cm of position it cannot prove. So
this radio decides each message without a clock: window comparators slice the demodulated I and Q straight into the
FPGA's fabric, and the answer goes from the FPGA's pins through a resistor network straight into the modulator. The
experiment's photon detectors and Pockels cells connect to the same fast path.

![How the module works: the receive chain, the window comparators, the FPGA, the transmit chain](docs/images/readme_block.svg)

| | rev A (CostasLink-PYNQ-Z2), measured | this board |
|---|---|---|
| host | a PYNQ-Z2, through its 40-pin header | any FMC carrier at 1.8 or 2.5 V |
| messages | idle and 1 of 4; 1 of 8 over cables | idle and 1 of 8, then 1 of 16 or 24 |
| transmitter | saturated, two-bit ladders | linear, five levels per axis |
| loops (carrier, level, thresholds) | analog, trimmed by software over I2C | closed in the FPGA from a fast ADC on I and Q |
| the board's view of itself | five comparators and an 860 S/s ADC | the ADC as a sampling scope: constellation and edges |
| detectors and Pockels cells | none | two detector inputs with thresholds, four trigger outputs |

## What it does, so far on paper

| | simulated or estimated | measured |
|---|---|---|
| **turnaround, RX jack to TX jack** (clockless, 1 of 8, ZCU102) | **about 8 to 9 ns**, est. (rev A: 20.4 to 25, measured) | |
| RX jack to a trigger jack | about 7 to 11 ns, est. | |
| detector jack to TX jack | about 4.5 to 5 ns, est. | |
| received edge at the comparators, 10 to 90 % | 4 ns or less, required (rev A: 11.5 to 15.8, measured) | |
| band | 5 to 6 GHz, receive and transmit, two synthesized LOs | |
| receive gain, RX jack to the demodulator | 35.0 to 35.8 dB across 4.8 to 6.2 GHz, as laid | |
| transmit gain, modulator to TX jack | 32.9 to 34.5 dB across 4.8 to 6.2 GHz, as laid | |
| antenna jacks' return loss | 15.1 dB or better across 4.9 to 6.0 GHz, 3D field solve | |
| 50 ohm lines | 0.30 mm grounded coplanar waveguide, 49.8 ohm by 2D field solve, 0.034 dB/mm at 5.8 GHz | |
| power | 852 mA from the carrier's 12 V (the FMC allows 1 A), 10.2 W typical; or from its own DC jack | |
| timing inputs | 10 MHz from a GPSDO (+7 to +13 dBm), 1 pps; REF OUT to the next module | |
| detector inputs | 2, either polarity, each with thresholds from 12-bit DACs | |
| trigger outputs | 4, each into 20 m of 50 ohm at 3 V or more, edge under 4 ns, required | |
| carriers | FMC LPC at VADJ 1.8 or 2.5 V: ZCU102, ZC706, ZedBoard; pins mapped and timed on five carrier sites | |
| board | 120 x 68.5 mm, 6 layers, 688 parts: 76.5 mm on the carrier, 43.5 mm beyond its edge for the jacks | |
| enclosure | none of its own: it rides on its carrier, in the lab or in the carrier's box on the roof | |

## The jacks

Each SMA carries its name, its direction and its limit on the silkscreen beside it.

| jack | direction | keep it within |
|---|---|---|
| TX antenna | out | +20 dBm peak; **10 to 15 V DC on it when the mast feed is on**: no instrument without a DC block then |
| RX antenna | in | **+16 dBm** at most (the LNA's absolute maximum); works from -75 to -15 dBm; the mast feed as TX |
| detector A, B | in, 50 ohm | -2 to +5 V pulses; about ±2.5 V held DC |
| trigger 0 to 3 | out | about 4.5 V into 50 ohm; never driven from outside |
| REF IN | in, 50 ohm | 10 MHz sine, +7 to +13 dBm |
| REF OUT | out | 3.3 V CMOS through 33 ohm: 10 MHz or the 25 MHz TCXO |
| 1 PPS IN | in, 50 ohm | 2.5 to 5 V |

The reasons for each are in [`docs/DESIGN_NOTES.md`](docs/DESIGN_NOTES.md) section 14.

## Where the time goes

![Rev A's turnaround against this board's, leg by leg](docs/images/readme_latency.svg)

The comparators (TLV3801, 225 ps at 50 mV of overdrive), LVDS straight into the FPGA, and the FPGA's own LVDS pairs
driving the modulator through a resistor network take 12 to 16 ns off rev A. The largest unknown is the received edge:
rev A's was twice as slow as its model predicted, so the first bench test is to find out why
([`docs/research/LATENCY_ESTIMATE.md`](docs/research/LATENCY_ESTIMATE.md)).

## The RF chains, as laid

![Receive and transmit gain as laid against the makers' circuits at the pins](docs/images/readme_chains.svg)

Each chain is simulated whole on the routed copper. Every passive comes from its maker's measured S-parameters, the
amplifiers from their makers' measured files, and the copper is extracted from the board. The chains come out flatter
than the makers' own circuits placed at the pins, and up to 2 to 3 dB lower in places, against a 1 dB target. An
attenuator sets each chain's level (the transmitter has more than 10 dB of gain to spare), so the shortfall costs link
margin, not function; it is tracked in [`docs/SIMULATION_PLAN.md`](docs/SIMULATION_PLAN.md).

## The antenna jack, by 3D field solve

![S11 of the end launch against the through-hole SMA](docs/images/readme_launch.svg)

![The electric field at 5.8 GHz in the end launch](docs/images/readme_field.png)

Rev A's kind of through-hole SMA, field-solved on this six-layer stack, reflects half its power at 5.8 GHz. Its centre
pin's barrel and stub look like a 1 pF capacitor to ground. This board's antenna jacks are end launches with all four
inner planes cut away under the pad. Solved in openEMS with the connector, the pad, the taper, the vias and the stack,
they reach 15 dB return loss or better across the band ([`sim/launch/endlaunch.py`](sim/launch/endlaunch.py)).
In the side cut, the field under the 1.5 mm pad reaches all the way down to the bottom pour: with the inner planes
cut away, the wide pad that takes the pin keeps close to 50 ohm. Seen from above, the field leaves the pad's wide gaps
and narrows into the line's.

## The latency path in copper

![The latency path's nets and the 50 ohm lines in the routed board](docs/images/readme_fastpath.png)

The nets on the latency path are placed with the same weight as the 50 ohm lines and routed before everything else.
[`tools/fastpath_lengths.py`](tools/fastpath_lengths.py) measures each leg pin to pin through the copper, vias
included ([`hardware/checks/fastpath_lengths.json`](hardware/checks/fastpath_lengths.json)).

## The schematic

![Two of the nine window comparators](docs/images/readme_sch_cmp.png)

Two of the nine window comparators. Each compares I or Q with its own threshold from a DAC and sends LVDS straight to
the FPGA. The schematic is drawn by [`gen/draw.py`](gen/draw.py) from the circuit model, then read back through
KiCad's netlist and compared pin by pin. The whole schematic is
[`docs/images/CostasLink-FMC_schematic.pdf`](docs/images/CostasLink-FMC_schematic.pdf).

## The board

| top | bottom, with the FMC connector |
|---|---|
| ![Top](docs/images/readme_render_top.png) | ![Bottom](docs/images/readme_render_bottom.png) |

Parts with no maker's 3D model are drawn as plain bodies of their size (`docs/readme_figures.py`).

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
| [`mfg/release/`](mfg/release/) | gerbers, drill, BOM and placement for JLCPCB |
| [`sim/`](sim/) | the 2D and 3D field solves, the chains as laid, the transmit drive from the FPGA maker's driver models |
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
