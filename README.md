# CostasLink-FMC

Low Latency (8 to 9 ns) 5-6 GHz few-kilometer Radio Link for Quantum Position Verification. Your two 1-meter SMA cables going in and out? They add more latency than this board's RF-FPGA-RF round trip!

**One low-latency 5–6 GHz radio link on an FMC card, with photon-detector inputs and Pockels-cell trigger outputs**,
for quantum position verification. It is designed to answer a message in about 8 to 9 ns, receive jack to transmit
jack: the time a signal spends in 1.6 to 1.8 m of RG58 cable.

![The module, rendered by KiCad](docs/images/readme_render_angle.png)

| top: every connector labelled with what it is, in or out, and its limit | bottom: the FMC connector |
|---|---|
| ![Top](docs/images/readme_render_top.png) | ![Bottom](docs/images/readme_render_bottom.png) |

**This board is rev B.** Rev A is its predecessor, [CostasLink-PYNQ-Z2](https://github.com/gallicchio/CostasLink-PYNQ-Z2),
a different board on a PYNQ-Z2's header, which was built and measured. Rev B is designed, routed and checked for
JLCPCB and has not been ordered: every number below is a simulation or an estimate.

## Why

In quantum position verification, verifiers send a prover challenges by radio and time its answers. A prover who
answers fast enough must be where it claims to be, because light could not have carried the challenge to an
accomplice and back in time. Every nanosecond the prover's electronics spend is 15 cm of position it cannot prove. So
this radio decides each message without a clock: window comparators slice the demodulated I and Q straight into the
FPGA's fabric, and the answer goes from the FPGA's pins through a resistor network straight into the modulator. The
experiment's photon detectors and Pockels cells connect to the same fast path.

![How the module works: the receive chain, the window comparators, the FPGA, the transmit chain](docs/images/readme_block.svg)

## What it does, on paper

| | simulated or estimated | measured |
|---|---|---|
| **turnaround, RX jack to TX jack** (clockless, 1 of 8, ZCU102) | **about 8 to 9 ns**, est.; 1.1 ns of it is the board's copper as routed | |
| RX jack to a trigger jack | about 7 to 11 ns, est. | |
| detector jack to TX jack | about 4.5 to 5 ns, est. | |
| band | 5 to 6 GHz, receive and transmit, two synthesized LOs | |
| range, 3 x 3 grid | 2.6 km with the modules at the dishes; 5.8 km with a +27 dBm PA and an LNA at each dish ([more](docs/TOUR.md#range)) | |
| carrier loop | one lock point; locks in 0.8 to 1.5 ms with a PRBS on ([more](docs/TOUR.md#locking-to-the-carrier)) | |
| timing inputs | 10 or 25 MHz from a GPSDO (sine or 3.3 V logic), 1 pps; REF OUT to the next module | |
| detector inputs, trigger outputs | 2 inputs with thresholds; 4 outputs into 50 ohm, edges under 4 ns | |
| carriers | FMC LPC at VADJ 1.8 or 2.5 V: ZCU102, ZC706, ZedBoard | |
| power | 852 mA from the carrier's 12 V (the FMC allows 1 A), or its own DC jack | |
| board | 120 x 68.5 mm, 8 layers, 682 parts; about $900 a board assembled ([more](docs/TOUR.md#what-it-costs-to-build)) | |

## The connectors

| connector | direction | keep it within |
|---|---|---|
| TX antenna | out | +20 dBm peak; **10 to 15 V DC on it when the mast feed is on**: no instrument without a DC block then |
| RX antenna | in | **+16 dBm** at most (the LNA's absolute maximum); works from -75 to -15 dBm; the mast feed as TX |
| detector A, B | in, 50 ohm | -2 to +5 V pulses; about ±2.5 V held DC |
| trigger 0 to 3 | out | about 4.5 V into 50 ohm; never driven from outside |
| REF IN | in, 50 ohm | 10 or 25 MHz: a sine of +7 to +13 dBm, or 3.3 V logic from a 50 ohm source (a Leo Bodnar LBE-1420 or LBE-1421; another module's REF OUT) |
| REF OUT | out | 3.3 V CMOS through 33 ohm: 10 MHz or the 25 MHz TCXO |
| 1 PPS IN | in, 10 kohm | 2.5 to 5 V; a 3.3 V pulse from a 50 ohm source arrives whole |
| DC jack | in, centre positive | 10.5 to 15 V to run (locked out above about 15.6 V; a reversed plug sees a diode); needed for the antennas' mast feeds |
| FMC connector (back) | in from the carrier | 12 V (852 mA of its 1 A), VADJ 1.8 or 2.5 V, 3.3 V auxiliary; the fast signals both ways |

Each is labelled on the silkscreen with its name, direction and limit; the reasons are in
[`docs/DESIGN_NOTES.md`](docs/DESIGN_NOTES.md) section 14, and powering it from the FMC, the jack or both in
[`docs/TOUR.md`](docs/TOUR.md#power-the-fmc-connector-or-the-dc-jack).

## More

[**The longer tour**](docs/TOUR.md): range by link budget; where the time goes, beside rev A's measurements; the RF
chains and the antenna jack as simulated on the routed copper; the latency path and the differential pairs in copper;
what it costs to build; the received trajectories; how it locks to the carrier.

| path | what |
|---|---|
| [`docs/images/CostasLink-FMC_schematic.pdf`](docs/images/CostasLink-FMC_schematic.pdf) | the schematic, drawn from the model and read back pin by pin |
| [`PLAN.md`](PLAN.md), [`docs/DESIGN_NOTES.md`](docs/DESIGN_NOTES.md) | the specification; each block's decisions and their reasons |
| [`docs/EXPERIMENT_SETUP.md`](docs/EXPERIMENT_SETUP.md) | setting up an experiment with it, and what rev A's bench taught |
| [`gen/`](gen/), [`hardware/`](hardware/) | the circuit model, the schematic and board generators, and the KiCad project they write |
| [`sim/`](sim/), [`docs/SIMULATION_PLAN.md`](docs/SIMULATION_PLAN.md) | the field solves, the chains as laid, the carrier loop; what each found |
| [`docs/INTERFACES.md`](docs/INTERFACES.md), [`gateware/`](gateware/) | every signal on the FMC connector; the constraints and timing for five carrier sites |
| [`tools/final_checks.py`](tools/final_checks.py), [`mfg/make_release.py`](mfg/make_release.py) | every release gate in one run; the JLCPCB files |
| [`docs/DESIGN_REVIEW_PROMPT.md`](docs/DESIGN_REVIEW_PROMPT.md) | a top-to-bottom design review, written for other AI agents to run |

## Credits

Designed by Jason Gallicchio with Claude (Anthropic's Fable 5.2 and Opus 5.5, in Claude Code), starting 2026-11-25.
Every prompt and response is in [`CLAUDE_CODE_CHAT.md`](CLAUDE_CODE_CHAT.md). Hardware CERN-OHL-P-2.0
([`LICENSE-HARDWARE.txt`](LICENSE-HARDWARE.txt)), software MIT ([`LICENSE`](LICENSE)).

---

If you work on quantum position verification, low-latency radio or fast optical timing, and want to build on this,
compare notes or try a board: **jason@hmc.edu**
