# The module's latency: an estimate, piece by piece (2026-11-25)

**Nothing here is measured on this board: it is not built.** Each piece says where its figure comes from. Rev A's
column is from its bench (`bringup/LATENCY.md` in the rev A repository). The requirement numbers are PLAN.md
section 4's.

## The two legs the protocol needs, on a ZCU102 or a Kria K26

**Challenge in to trigger out** (requirement 11): the receive jack to a trigger jack.

| piece | figure | from |
|---|---|---|
| receive RF: jack, filter bank's through path, LNA, attenuator, gain, demodulator | about 1.3 ns | est, from rev A's 1.1 ns with one part more |
| the received edge reaching its threshold | about 1.1 ns | simulated 2026-12-28 (`sim/baseband.py`); this row had 1 ns, from 0.3 of a 3 to 4 ns edge. Rev A's edge was 12 to 16 ns against 6.6 by its model, for its own wiring (`sim/concept/edge.py`) |
| comparator (TLV3801) | 0.23 ns | its data sheet, typical at 50 mV of overdrive |
| comparator to the FPGA's pin | about 1.9 ns | est: 40 mm of pair on the card, 0.3 ns, and the ZCU102's own wire from its connector to the FPGA, 1.5 ns, measured on 34 pins of J5 on 2026-12-29 (`gateware/fastpath/wires`). The card's 0.3 was all this row had until then |
| FPGA, pin to pin | 2.8 to 3.0 ns | Vivado's 4.0 to 4.1 ns at the slow corner times 0.71 to 0.73, measured on a bare ZU9EG on 2026-12-29 (`FASTPATH_TIMING.md`). It was 2.5 to 2.8, scaled by rev A's ratio |
| FPGA's pin to the trigger driver | about 1.9 ns | est: the same 1.5 ns again (the triggers' pins were not among the 34), and 0.3 on the card |
| trigger driver | 4 to 5 ns | a translator and a gate driver, as fitted (data sheets). The 1 ns of a fast amplifier stood here as the lower end until 2026-12-31: the card has none (Astra's J13); `docs/DESIGN_NOTES.md` section 9 |
| **total** | **about 13 to 14 ns** | requirement 11 asks for 12: missed by 1 to 2 ns |

**Detector in to answer out** (requirement 12): a detector jack to the transmit jack.

| piece | figure | from |
|---|---|---|
| detector input: divider, clamp, comparator (TLV3801) | about 0.5 ns | data sheet 0.23 ns, the rest est |
| to the FPGA's pin | about 1.9 ns | est: 0.3 ns on the card, 1.5 on the ZCU102 (the detectors' pins were not among those measured) |
| FPGA, pin to pin | 2.8 to 3.0 ns | Vivado's 3.9 to 4.1 ns at the slow corner, scaled as above |
| the FPGA's pin to the modulator | about 2.5 ns | 1.5 ns on the ZCU102, measured, and 0.93 on the card, as routed. This row was missing until 2026-12-29 |
| the transmit drive network into the modulator | about 0.3 ns | est: 80 ohm into a few picofarads, and the pairs' own edges |
| transmit RF: modulator, attenuator, driver, PA, coupler, jack | about 0.9 ns | est, from rev A's 0.5 ns with three parts more |
| **total** | **about 9 ns** | requirement 12 asks for 8 |

Together about 22 to 24 ns of electronics at the prover (12 to 16 until the ZCU102's wires were measured), beside the Pockels driver's own 25 to 55 ns and the cable
to the roof (`docs/ROOF_AND_LAB.md`).

## The radio's own turnaround, for comparison with rev A

Receive jack to transmit jack with no optics (requirement 10): what rev A measured at 20.4 to 25 ns.

| piece | rev A | this module on a ZCU102 (est) |
|---|---|---|
| receive RF | about 1.1 ns | about 1.3 ns |
| the received edge reaching its threshold | 1 to 3 ns by model, plus 4 to 7 ns: 3 to 4 of them the capacitance of its long wires (computed 2026-12-28) | about 1.1 ns |
| comparator | 2.5 to 3.1 ns (TLV3603) | 0.23 ns (TLV3801) |
| comparator output into the FPGA | about 1.6 ns (through the PYNQ-Z2's 200 ohm) | about 0.3 ns |
| FPGA, pin to pin | 5.0 to 6.25 ns, measured | 3.0 to 3.4 ns (Vivado's 4.2 to 4.6 ns, scaled; this path crosses banks) |
| transmit drive into the modulator | about 2.4 ns (the 200 ohm again) | about 0.3 ns |
| transmit RF | about 0.5 ns | about 0.9 ns |
| traces and connector not counted above | 1 to 1.5 ns | about 4.5 ns: 2.8 on the ZCU102, in and out (3.1 less the 0.3 counted above), and 1.7 on the card: the 168 mm board of D+2 (2026-12-16) has 1.83 ns of copper on the two legs as routed, 0.73 ns more than the 122 mm board's 1.1 (`tools/fastpath_lengths.py`) |
| **total** | **20.4 to 25 ns, measured** | **11.6 to 12.0 ns, the rows added; about 13 ns with a settle strobe of about 1 ns** |

**The total was corrected on 2026-12-28.** It had said "about 9 to 10 ns", and the rows do not add to that. A second
calculation, leg by leg and once whole in the time domain (`sim/concept/latency.py`: simulated, but for the FPGA and the carrier's wires, which were measured on a bare ZCU102), gives for the 3 x 3 grid:

| | low | typical | high |
|---|---|---|---|
| no strobe, the plain table of `gateware/fastpath/fastpath.v` | 9.9 ns | **11.9 ns** | 15.1 ns |
| with a settle strobe of 1 ns | | **about 13 ns** | |

(9.4 ns, 7.1 to 13.1, until the carrier's wires were measured on 2026-12-29: 3.1 ns both ways with the connector, where 0.6 had been guessed. 9.3 ns until the antenna jacks were matched, 2026-12-29: the sum went from 9.32 to 9.37. 8.9 until the FPGA was measured, the same night. 8.6 ns, 6.7 to 12.3, until the evening of the 28th: the model then got the amplifier as its sheet has it, the copper of each baseband node, and the 0.5 pF across each
amplifier's feedback that halves its overshoot. `sim/concept/NOTES.md`, section 2.)

The 5 x 5 grid takes up to 0.4 ns more, and a strobe of 1.0 to 1.6 ns or more counted from its first comparator, which it cannot do without
(`FASTPATH_TIMING.md`, "The settle strobe").

**The weakest assumption** is the received edge again. The other two were measured on a bare ZCU102 on 2026-12-29: the FPGA takes 0.71 to 0.73 of Vivado's slow corner at about 30 C (two chips), and the board's own wires
between the FPGA and J5 are 1.46 to 1.53 ns long each way (the lab's two boards agree to 0.03 ns on every pin). The edge was the weakest before too: rev A lost 4 to 7 ns there, and nobody knew why. Its model had left out the copper of its
own wires, 37 to 151 mm behind 200 and 240 ohm; with it the model gives 14.2 to 14.6 ns from 10 to 90 %, and 11.5 to 15.8 were measured
(`sim/concept/edge.py`, computed). This board's edge is 1.08 ns, and 2.2 with every stray capacitance five times what it is taken to be (simulated).
It remains the first thing to measure.

**What the measurement of the wires says.** The FPGA stands 117 mm from J5 on a ZCU102, and AMD laid all the pairs to one length, 1.5 ns. So 3 of the 12 ns are the carrier's, and no change on this card wins them back. A carrier
with its connector beside the FPGA would: every 10 mm less between the two is 0.13 ns less, there and back.

The figure given to Jason on 2026-11-25 was 9 to 10 ns, with the TLV3604 comparator (0.8 ns); the TLV3801 chosen
since takes 0.6 ns off. Neither figure had a settle strobe in it.

## What would move it

* **The edge.** Twice as slow as simulated would add 1.1 ns.
* The settle strobe: its own delay, in every leg that starts at the window comparators (the first and third tables; not the detector's).
* A channel filter ahead of RX ANT, which a station needs that sends on another carrier while it receives: 0.6 to 3.6 ns by the carriers' distance and the antennas' isolation (computed 2026-12-29, `sim/concept/NOTES.md` section 7; 2 to 3 was the estimate).
* 1 of 24 instead of 1 of 8: about 1 ns more wait at a 3 ns edge (0.6 of the edge instead of 0.3).
* A ZC706 instead of a ZCU102: about 1 to 1.5 ns more in each leg. A ZedBoard: about 2.5 ns more.
