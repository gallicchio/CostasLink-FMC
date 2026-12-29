# Tutorial 1: a radio that answers in ten nanoseconds

For physicists who know what a qubit and a mixer are, and have not built a radio. Sixteen slides: the first eight are
the method, which any board could use; the last eight are how this board is laid out to get the most from it.

Every picture is a 16:9 slide, as a PNG (2560 x 1440) and an SVG beside it in [`img/`](img/). The tag at each slide's
top right says what the numbers are: **concept**, **design**, **computed**, **estimated**, **simulated** or
**measured**. No rev C board exists yet. What is measured here was measured on the predecessor,
[CostasLink-PYNQ-Z2](https://github.com/gallicchio/CostasLink-PYNQ-Z2) ("rev A"), or on a bare FPGA board.

All slides in order, for all three tutorials: [the gallery](README.md).
Next: [Tutorial 2, sharing time across the link](2_sharing_time_across_the_link.md);
[Tutorial 3, from concept to copper](3_from_concept_to_copper.md).

---

## Part 1. The method

### 1. Position verification is a race against light

![Two verifiers either side of a prover; the challenges and the answers as lines in space and time](img/t1_01_race.png)

Two verifiers stand either side of the place to be proved. Each sends a challenge timed to arrive there at the same
moment, and each times the answer. An honest prover answers at once. Someone elsewhere would need a signal faster
than light to answer both in time.

The prover's own electronics spoil this. For as long as they take, the answer could as well have come from a
stretch of space that light crosses in that time. The verifiers cannot tell a slow prover at the right place from a
fast impostor beside it.

### 2. Ten nanoseconds of electronics leaves 3 m of doubt, at any distance

![The stretch the prover could be in, as a share of the verifiers' distance, for three radios](img/t1_position_slack.png)

The stretch is the speed of light times the turnaround: 30 cm for each nanosecond, whatever the distance between the
verifiers. A clocked software radio that takes 1.7 µs (published, [arXiv:2404.09660](https://arxiv.org/abs/2404.09660))
leaves 516 m, which is all of a short link. Rev A took 20 to 25 ns (measured): 6 to 7.5 m. This board is designed for
about 10 ns: 3 m. Only the radio's share is drawn here.

### 3. The radio is two short legs of the prover's loop

![The prover's loop: the card, the Pockels cell, the photon detector, the card again, with the least each can take](img/t1_02_station.png)

In the quantum protocol the challenge names a measurement basis. The card hears it by radio and triggers a Pockels
cell; the cell sets the basis; a photon sent by a verifier is detected; the card sends the click back by radio. The
card is in the loop twice: radio in to trigger out (7 to 11 ns), and detector in to radio out (4.5 to 5 ns). Both are
estimates.

The optics take longer than the card: the least the whole loop can take is about 62 ns, ±9 m. Two metres of cable
cost as much as the card. So the card carries the detectors' inputs and the triggers' outputs itself, next to the
radio, and the rest of this tutorial is about not wasting the card's share
([`docs/EXPERIMENT_SETUP.md`](../EXPERIMENT_SETUP.md), section 1).

### 4. No clock in the answer's path

![A sampled radio's waits beside this card's path, to one scale](img/t1_03_clockless.png)

An ordinary digital radio samples, and every stage then waits for a clock. The converter on this very card needs
9 clocks at 80 MS/s to deliver a sample: 112 ns (its data sheet). Two crossings of an FPGA's serial transceivers cost
32 to 42 ns (measured on a ZCU102). None of that is thinking; it is waiting.

So the answer's path here has no clock in it. Comparators decide, look-up tables combine, and the result leaves the
FPGA's pins, all as fast as the signals travel. The converter is still on the card, beside the path, for the slow
loops that keep the radio tuned.

### 5. A message is one step on the I/Q plane

![The 3 x 3 and 5 x 5 grids on the I/Q plane, and one message against time](img/t1_04_grid.png)

A radio signal has two amplitudes, I and Q: the parts in step with the carrier and a quarter cycle behind it. The
transmitter idles on its bare carrier, one grid step out along +I. A message is one step to another grid point, held
for 20 ns, and back. With a 3 x 3 grid there are 8 messages (3 bits); with 5 x 5, 24.

The receiver mixes the signal down to I and Q and compares each with fixed thresholds between the grid's rows and
columns: four comparators an axis. The pattern of comparators that have tripped *is* the message. It is decided on
the edge, as the signal crosses the threshold, not after the symbol is over.

### 6. Each axis crosses its threshold once, 4 ns after the edge

![I and Q at the comparators for all 8 messages, with noise, and the moment of decision](img/t1_eye.png)

The same picture, simulated through this board's own chains: the transmit drive, the modulator, both radio chains as
laid on the copper, the demodulator and the baseband amplifiers, with the noise of a link across a room. All 8
messages of the 3 x 3 grid are overlaid, six noisy runs each. Every trace crosses its threshold once and stays
across: the decision is at 4.0 ns after the edge reaches the far modulator
([`sim/concept`](../../sim/concept/NOTES.md)).

### 7. The noise allows 1 of 8 from 32 dB, 1 of 24 from 36 dB

![False messages an hour against signal to noise, for the two grids](img/t1_snr_needed.png)

A decision with no clock has no moment at which noise is ignored: a noise peak that crosses a threshold while the
link idles is a false message. How often that happens falls very steeply with signal to noise. For one false message
an hour the 3 x 3 grid needs 32 dB at full transmit power and the 5 x 5 grid 36 dB, in 200 MHz (simulated; the
documents had said 30 and 34, and were corrected on 2026-12-28).

The 5 x 5 grid has one more need. A step of two grid squares crosses two thresholds, and for 0.85 ns between them the
comparators show a different, valid message. The logic therefore waits for a short settling delay after the first
comparator trips (1 to 1.6 ns) before it lets the answer out. The 3 x 3 grid can do without.

### 8. Idling on the carrier leaves one place to lock

![The lock points of a signal that averages to zero and of one that idles on its carrier](img/t1_06_lock.png)

The receiver's oscillator must match the sender's carrier in phase, or I and Q turn into each other. Rev A sent
two-phase data that averages to zero, so its loop could lock at 0° or at 180°, and nothing told them apart
(measured). Here the grid is centred on the idle, so any stream of messages averages to the idle: there is always
power at the carrier and one phase to lock to. The loop runs in the FPGA from the converter's samples, beside the
path, and locks in 0.6 to 1.5 ms (simulated, [`sim/lock`](../../sim/lock/carrier_loop.py)).

---

## Part 2. How this board implements it

### 9. Every fast signal goes straight to the FPGA's pins

![The card's block diagram: receive chain, comparators, FPGA, resistor network, transmit chain, inputs and outputs](img/t1_05_card.png)

The whole card as blocks. Along the top, the receive side: antenna jack, low-noise amplifiers, I/Q demodulator,
baseband amplifiers, window comparators, and from them LVDS pairs straight into the FPGA. Along the bottom, the
transmit side: eight of the FPGA's own LVDS outputs are added through resistors into five levels an axis, which
drive the I/Q modulator directly; there is no converter. In the middle, the experiment's own signals: six inputs for
photon detectors, six 5 V outputs for Pockels-cell triggers, on the same kind of path.

The FPGA is on the carrier board (a ZCU102, ZC706 or ZedBoard), and uses look-up tables only, with no flip-flop in
the path. Everything slow (carrier lock, synthesizers, thresholds, self-test) runs beside the path.

### 10. The signal crosses the board once each way

![The board from above with the receive path along one edge and the transmit path along the other](img/t1_07_board.png)

The same blocks on the real board (rev C, 213 x 68.5 mm, eight layers). The antenna jacks are at the free end and the
FPGA's connector at the other, so each signal crosses the board once and never turns back. The receive chain runs
along one long edge and the transmit chain along the other, as far apart as the board allows. The nine window
comparators stand 10 mm from the connector's pins.

### 11. 1.8 ns of the answer is copper, laid before all else

![Rev C's routed copper with the receive path, the transmit path and the 50 ohm lines drawn over it](img/t1_09_copper.png)

The same board as its copper, all eight layers at once. A script lays the fast path's pairs before anything else is
routed, each as a pair from end to end, and the rest of the routing goes round them.

Receive, in blue: the demodulator's I and Q run 97 mm between two ground planes to the amplifiers and the nine
comparators beside the FPGA's connector. Transmit, in orange: eight pairs leave the connector on one layer with no
via, meet their resistors, and two summed pairs run 81 mm to the modulator. Each way is 0.9 ns.

Distance is now most of what layout can still change. The antenna jacks are at the free end and the FPGA at the
other, and the board was lengthened for the timing jacks between them: 1.8 ns of the turnaround is this copper.

### 12. Rev A took 20 to 25 ns; this board should take about 9

![The turnaround leg by leg, rev A beside this board](img/t1_latency_legs.png)

Where the time goes, receive jack to transmit jack, against rev A's measured total. The three large savings: a
received edge of 0.8 ns instead of 7.5 (wider demodulator and amplifiers), a 225 ps comparator with LVDS output
instead of a 4.4 ns one, and LVDS pins straight into the modulator instead of a 2.4 ns driver. The sum is 8.6 ns
typical, with a range of 6.7 to 12.3 over process, voltage and temperature; 9 to 10 ns with the settling delay
counted.

The weakest assumption is the first bar. Rev A's received edge was 4 to 7 ns slower than its own model, and the
reason was never found. Measuring that edge is the first test of a built board.

### 13. Decided in 4 to 4.5 ns; noise adds under 0.3 ns

![Time to the decision against signal to noise, for the two grids](img/t1_decision_time.png)

A threshold crossed on a sloping edge is crossed a little early or late when noise rides on the edge. This is how
much: the band holds 98 % of decisions. At the signal to noise the grid needs anyway, the spread is under 0.3 ns, and
it shrinks as the link gets stronger. Noise costs errors long before it costs time.

### 14. Every window must be set by its own comparator

![Where the windows' edges can lie on the grid, uncalibrated and calibrated](img/t1_window_tolerance.png)

A threshold is a voltage from a DAC, compared with one leg of the differential signal. Part tolerances move both: the
legs' common level alone differs by about 21 mV from board to board. Uncalibrated (the wide bands), an edge can lie on
top of a grid point. The cure is in the design: every comparator has its own DAC channel, so the program sweeps each
one across the idle signal, finds where that comparator really trips, and sets it from that. The narrow bands are
what is left, with 20 °C of drift after the sweep (simulated over 200 000 boards,
[`sim/circuit`](../../sim/circuit/NOTES.md)).

### 15. The five transmit levels land within 4 % of a step

![The transmit levels as designed and their spread with tolerance](img/t1_tx_levels.png)

The transmitter has no DAC. Four LVDS pairs an axis, each a current that is on one way or the other, are added through
resistor arrays: five levels. Whether the pairs are alike or not, the five levels stay on a straight line, because
each pair adds the same step. With 1 % resistors and 2 % between pairs, the levels land within 4 % of a step, against
a limit of 5 % of the grid's width (simulated from the FPGA maker's IBIS models).

### 16. Two small dishes carry the 3 x 3 grid for 2 km

![Signal to noise against distance, with the grids' needs](img/t1_08_range.png)

The link budget at 5.8 GHz with a 24 dBi dish at each end and the card at the dish: +20 dBm at the transmitter's peak
gives 45 dB of signal to noise at 1 km (estimated). Holding 6 dB back for pointing and weather, the 3 x 3 grid reaches
2.0 km and the 5 x 5 grid 1.3 km. A +27 dBm amplifier and a low-noise amplifier at each dish take that to 4.6 and
2.9 km; the antenna jacks can already feed them DC ([`docs/ROOF_AND_LAB.md`](../ROOF_AND_LAB.md), section 4).

---

## What is known and what is not

| | |
|---|---|
| measured, on rev A | 20.4 to 25 ns turnaround; a Costas loop with two lock points; an 11.5 to 15.8 ns received edge |
| simulated or estimated, for this board | everything else above: 8.6 ns typical (9 to 10 with a settling delay), 32 and 36 dB, 2.0 km |
| the first things to measure on a built board | the received edge at the comparators; the turnaround, jack to jack; the false-message rate against level |

The sources: [`sim/concept/NOTES.md`](../../sim/concept/NOTES.md) (noise, timing, position),
[`sim/circuit/NOTES.md`](../../sim/circuit/NOTES.md) (levels, tolerances),
[`docs/research/LATENCY_ESTIMATE.md`](../research/LATENCY_ESTIMATE.md), and the slides' own scripts,
[`figs_method.py`](figs_method.py) and [`figs_board.py`](figs_board.py).
