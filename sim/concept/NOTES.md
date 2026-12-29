# The concept checked: signal to noise, latency, position (2026-12-28)

**Nothing here is measured on this board.** Labels: measured (rev A), data sheet, simulated (these scripts), computed, guess.

| script | does | writes | time |
|---|---|---|---|
| `../baseband.py` | the transmit drive and the receive arm, each as one response, checked against the makers' sheets | `../baseband.json` | 3 s |
| `model.py` | the chain of `docs/readme_figures.py`, the noise, the thresholds | | |
| `snr_needed.py` | false events, wrong decisions, decision time | `snr_needed.json` | 8 min, 0.4 GB |
| `latency.py` | the legs, the whole turnaround in the time domain | `latency.json` | 2 s |
| `edge.py` | rev A's received edge explained; what the 0.5 pF does here (section 4) | `edge.json` | 10 s |
| `position.py` | the region a turnaround leaves | `position.json` | 1 s |
| `over_the_air.py` | echoes and other people's transmitters against the decision (section 5) | `over_the_air.json` | 26 s |
| `points.py` | mixers' errors, carrier leak, phase noise against the half step (section 6) | `points.json` | 3 s |
| `own_transmitter.py` | a station's own transmitter in its receiver, the filter that asks for, and the filter's time (section 7) | `own_transmitter.json` | 10 s |
| `occupied.py` | how wide the transmitted signal is, and its density over the band, for the licence (section 8) | `occupied.json` | 2 s |
| `everything.py` | all the faults at once, on made-up boards, through the gates (section 9) | `everything.json` | 1 min |
| `photons.py` | the link's levels counted in photons, for the tutorials: a step of the grid, the noise, the vacuum, a quasar, a mode of light | `photons.json` | 1 s |
| `figures.py` | the `t1_*` figures of `docs/tutorials/img/` (not t1_01 to t1_04) | `fig_t1_*.json` | 15 s |

    cd ~/pcbs/CostasLink-FMC/sim/concept && for s in snr_needed latency position edge figures; do python $s.py; done

## 1. Signal to noise

**Two ratios are mixed in the documents.** The range budget's 45 dB at 1 km is the transmitter's **peak** (+20 dBm, the
grid's far corner) over the noise. README's lab example and `readme_iq.png` give the **idle's** ratio (38 dB) and set it
against the same 30 and 34. The corner is 6.9 dB over the idle on the 3 x 3 grid, 11.0 dB on the 5 x 5.

| for one false event an hour | idle's ratio | peak's ratio, 3 x 3 | 5 x 5 |
|---|---|---|---|
| the logic does not wait (the plain table) | 26.0 dB | 32.9 | 37.0 |
| **the documents' figures: they hold from 0.6 ns of settling delay** | **25.2** | **32.1** | **36.2** |
| it waits 1 ns | 24.0 | 30.9 | 35.0 |
| 2 ns | 22.9 | 29.7 | 33.9 |

The idle and its nearest thresholds are the same on both grids, so the need at the idle is one number. The documents' figures were computed on 2026-12-28 with two plain
poles, 390 and 320 MHz, 276 MHz of noise bandwidth, and no wait. With the arm as it is now built (`sim/baseband.py`, 0.5 pF across each 402 ohm) the bandwidth is 336 MHz,
0.9 dB more, and with nothing across the 402 ohm it would be 493 MHz. The tolerances move that by about 1 dB either way. The figures were kept, with the
condition in the table: the settling delay exists since the same day (`gateware/fastpath/settle.v`) and the 5 x 5 grid cannot do without it.

Until 2026-12-28 the documents had 30 and 34 (`NEXT_BOARD_PLAN.md` 3.1: half a step is 25 rms at 45 dB, 7.5 needed), with the noise taken in
200 MHz: 1.4 dB. 7.65 rms are needed, not 7.5: 0.2 dB. Rounding 34.7 down to 34: the rest. The receive chain's own ripple would add
0.1 dB, a 5 mV untrimmed comparator offset 0.3 dB; neither is included.

Method: Rice's rate for four thresholds, rms noise frequency 256 MHz. Monte Carlo over 3.1 ms agrees
within 5 % from 1e6 to 3e8 events a second (3864 counted at the lowest). The one an hour itself is an extrapolation of a
Gaussian tail: spurs and bursts are not in it. Echoes and interference: section 5.

**Decision rule.** The documents have two and leave the choice open:
* *plain*: `gateware/fastpath/fastpath.v`, a table that follows the comparators. The 11.9 ns are for this one.
* *strobe*: PLAN.md section 5 and `NEXT_BOARD_PLAN.md` 4.3: the first comparator starts a delay of "a nanosecond or two",
  then the table is let through. FASTPATH_TIMING.md ("Not done") says its delay comes on top. Its value is set nowhere.

| | 3 x 3 | 5 x 5 |
|---|---|---|
| wrong pattern passes through for, without noise (plain) | 0.11 ns (I and Q copper differ) | **0.72 ns** (two-step moves cross two thresholds) |
| last comparator, after the first edge at the far modulator | 4.37 to 4.46 ns | 4.37 to 4.75 ns |
| its jitter within one message: idle at 25 / 30 / 38 dB | 81 / 47 / 19 ps rms | 61 / 35 / 14 ps rms |
| 1 to 99 % over all messages, idle at 25 dB | 4.22 to 4.65 ns | 4.26 to 4.84 ns |
| wrong decisions with a 0.5 ns strobe, idle at 25 dB | 1e-4 | **0.67** |
| with 1 ns | 1e-11 (computed) | 3e-7 (computed) |
| with 2 ns | 1e-11 (computed) | 4e-7 (computed) |
| shortest strobe for 1e-9 wrong: idle at 30 / 38 dB | 0.5 / 0.3 ns | 1.0 / 0.8 ns |

On the 5 x 5 grid at 25 dB no strobe short of 2.3 ns gives 1e-9: a pattern taken at the top of the overshoot stands a third of a step from the next threshold, five times the
noise, which is where the 3e-7 comes from. Add to the shortest strobe any lateness of one comparator's path against another's (Vivado: 0.2 to 0.4 ns spread at the
slow corner): 1.0 to 1.6 ns covers all of it. A strobe also removes most false events: 0.5 ns saves 0.6 dB, 1 ns 2.0, 2 ns 3.2.

**The strobe is written** (2026-12-28): `gateware/fastpath/settle.v`, a chain of gates and no clock. It restarts whenever the comparators show
the idle, which the strobe of the table above does not, so noise does not start it. Its own checks, routed: `docs/research/FASTPATH_TIMING.md`.

At a far receiver, a wrong pattern that passes for 0.3 ns arrives at 0.26 of its height, for 0.7 ns at 0.58 (simulated);
a threshold is half a step away. The 3 x 3 grid can live without a strobe while the paths match to about 0.3 ns. The
5 x 5 cannot.

The times above start when the first edge reaches the far modulator, as `iq_setup` does (it subtracts 0.88 ns) and `readme_iq.png` says; from the
connector they are 0.88 ns longer. Monte Carlo and the analytic tails agree
within about 50 % where both are above 1e-3 and the idle is at 20 dB or more; below that, noise starts the strobe before
the message does, which only the Monte Carlo has.

**Range with the documents' 32.1 and 36.2 dB** (computed, same budget and 6 dB reserve): bare module 2.0 and 1.3 km (documents 2.6, 1.6);
+27 dBm at the dish 4.6 and 2.8 km (5.8, 3.7); at 3 km on the 3 x 3 grid 3.7 dB to spare (5.8).

## 2. Latency, RX jack to TX jack, 3 x 3, no strobe

| leg | low | typical | high | source | documents |
|---|---|---|---|---|---|
| receive RF | 0.89 | 0.89 | 1.3 | simulated: phase slope of `sim/aslaid` (makers' S-parameters, routed copper) | 1.3, est |
| edge to its threshold | 1.03 | 1.14 | 2.20 | simulated (`sim/baseband.py`): ADL5380 390 MHz (sheet), THS4541 as a loop fitted to its sheet, 0.5 pF across its 402 ohm, 22 ohm into the comparators' copper; low: without the 0.5 pF; high: twice as slow | about 1 |
| comparator | 0.21 | 0.23 | 0.25 | TLV3801 sheet 6.5, figure 6-15 | 0.23 |
| copper to the connector | 0.92 | 0.92 | 0.92 | `hardware/checks/fastpath_lengths.json` | in 1.7 |
| connector and carrier's traces, both ways | 3.0 | 3.1 | 3.2 | **measured** on a ZCU102 by its own echo (`gateware/fastpath/wires`): 1.46 to 1.53 ns of board each way, all 32 legs of the quick path alike to 0.04; about 0.05 for the connector's other half (its maker's report) | 0.3 one way, none on the other |
| FPGA | 1.7 | 3.2 | 4.6 | Vivado fast corner; its slow corner times 0.72, **measured on a ZU9EG**; slow corner | 3.0 to 3.4 |
| copper to the modulator | 0.93 | 0.93 | 0.93 | as above | in 1.7 |
| drive and modulator baseband | 0.36 | 0.36 | 0.51 | simulated (`sim/baseband.py`): the drive's lines and 71 ohm into the modulator's pin, 3.9 pF; ADL5375 750 MHz (sheet) | 0.3 |
| transmit RF | 0.9 | 1.10 | 1.2 | simulated, as receive | 0.9 |
| **total** | **9.9** | **11.9** | **15.1** | | **11.9, about 13 with a strobe** |

* **It was 9.4 ns (7.1 to 13.1) until the carrier's traces were measured on 2026-12-29.** Their row was a guess, 0.6 ns both ways, and is 3.1: the ZCU102's FPGA stands 117 mm from its connector J5, and the
  board's wires between them are laid 1.5 ns long, all alike. The 2.5 ns are the FPGA board's, not the card's: no change on the card wins them back, and a carrier with its connector beside the FPGA would.
* **It was 9.3 ns until the antenna jacks were matched on 2026-12-29** (C1350, C1300, L811: 0.05 ns, 9.32 to 9.37). **It was 8.9 ns until the FPGA was measured on 2026-12-29, and 8.6 ns (6.7 to 12.3) until the evening of 2026-12-28.** The plain poles left out the amplifier's own input capacitance, the 71 ohm in front of the
  modulator's pin and the comparators' copper: 0.31 ns. The 0.5 pF that halves the overshoot costs 0.10 ns. The RF legs came out 0.04 ns shorter.
* **The whole in the time domain:** 8.4 to 8.9 ns with the decision logic taken as a constant 3.0 to 3.4 ns; the connector and the carrier's traces
  (3.1 ns, measured) bring it to 11.5 to 12.0. A 1 ns strobe: about 13. A 5 x 5 grid: up to 0.3 more, and a strobe of 1 ns or more from the first comparator.
* **FPGA.** FASTPATH_TIMING.md's corners are 1.7 to 4.4 ns on the ZCU102's J5 and 1.8 to 4.6 on its J4. A ZU9EG on a ZCU102, at about 30 C and with no card, took
  0.73 of the slow corner for a gate and 0.71 for wires and for a pin out and in (`gateware/fastpath/chip/`, 2026-12-29): 3.0 to 3.4 ns. That is one chip. Until then
  the ratio was rev A's 0.6 to 0.67, from another family, and the leg 2.6 to 3.0.
* **The low end, 9.9, is a bound and no forecast.** Its 1.7 ns is the quickest edge of the quickest chip. The slowest pin to pin at that same corner is 3.2 to 3.3 ns in the bring-up bitstream (slow corner 4.7 to 4.9; Vivado, 2026-12-29), and a verifier waits for the slowest edge: with a quick chip about 11.5 is the least to hope for.
* **Comparator overdrive.** 5 ps from 20 to 100 mV, 15 ps from 10 mV to 1 V (sheet 6.5). The settled level is about 150 mV
  past the threshold on one leg. Not a concern. No maximum delay is given in the sheet.
* **Edge.** 1.08 ns, 10 to 90 %, at the comparators (simulated), against the required 4 ns; 2.2 ns with every stray capacitance five times what it is taken to be.
  THS4541's slew limit (1500 V/us) is about twice what the 5 x 5's two-step move asks.
* **Weakest assumption:** the edge, then the spread between chips (the FPGA's corners are -1.5, +1.4 ns from the measured one). Until 2026-12-29 it was the carrier's traces.
  Rev A's edge was 4 to 7 ns slower than its model;
  section 4 gives the reason, and this board has nothing like it. It is computed and not measured, so the edge is still the first thing to measure.
* Not modelled: the RF delay inside the ADL5380 and ADL5375 (no sheet gives it), compression.

## 3. Position

One dimension, everything outside the prover at c, attackers' electronics instant, no shared entanglement, perfect
verifier clocks. An instant attacker at x + d has both parts of the challenge d/c late and answers the farther way d/c
later still: it passes while 2 d / c <= T. So **c T / 2 either way (15 cm a ns), a region c T long (30 cm a ns)**, whatever
the verifiers' distance. `position.py` checks it on arrival times. README's sentence is right as the half-width;
the figure shows the whole region. A published experiment uses the same relation: range = c x excess delay, 247.8 ns and
74.3 m ([arXiv:2602.01787](https://arxiv.org/abs/2602.01787)).

| turnaround | region | of 0.3 km | 1 km | 3 km | 10 km |
|---|---|---|---|---|---|
| 12 ns, this board (est) | 3.6 m | 1.2 % | 0.36 % | 0.12 % | 0.04 % |
| 20.4 to 25 ns, rev A (measured) | 6.1 to 7.5 m | 2.0 to 2.5 % | 0.6 to 0.75 % | 0.20 to 0.25 % | 0.06 to 0.07 % |
| 1.72 us, a channel emulator in a USRP X310's FPGA (published, measured) | 516 m | all | 52 % | 17 % | 5 % |

Sources: [arXiv:2404.09660](https://arxiv.org/abs/2404.09660), figure 4 (its RFNoC buffers are most of it, so it is one FPGA
radio and not the best possible one). Converters alone, DAC input to ADC output at 2.5 GSa/s on another platform: 0.12 us
([arXiv:2402.06520](https://arxiv.org/abs/2402.06520)), 36 m. **This is the radio's share only**: a prover's detector, Pockels cell and
cables add far more (`docs/EXPERIMENT_SETUP.md` section 1).

## 4. The received edge: why rev A's was slow, and what 0.5 pF does here (`edge.py`, computed)

**Rev A.** Its model took 3 pF at the transmit ladder's 240 ohm node and 10 pF on each header line behind 200 ohm. The board has 133 mm of track on
the I node and 59 mm on the Q node, 14.6 and 7.2 pF, and 37 to 151 mm on the header lines, 5 to 18 pF.

| 10 to 90 % at the comparators | |
|---|---|
| its model | 6.6 ns |
| the same model with the copper in it, 10 pF of the PYNQ-Z2's own on each line (the model's figure) | 14.2 ns (I), 14.6 (Q) |
| with 5 pF or 20 pF there instead | 12.7; 17.7 to 18.7 |
| **measured** (its BRINGUP_LOG 4.85, 4.86) | **11.5 to 15.8 ns** |

At the threshold that is 3 to 4 ns, of the 4 to 7 that were missing. The RF chains add nothing: 6.4 ns with them, 6.6 without; the resonance at its
LNA's input, suspected before, is not the cause. What would confirm it on rev A: one bit at a time, TX_I0 (37 mm) against TX_Q1 (151 mm) should
show different edges; or 100 ohm in place of the ladder's 240 should shorten all of them.

**This board** has no such node. Its longest baseband nodes that are not matched lines are 12 to 13 mm, driven from 22 to 153 ohm. The demodulator's 97 mm are a
50 ohm line driven from 47 ohm. The joined node of the transmit drive is a 78 mm line, too, and rings: 12 % of overshoot by itself.

**The amplifier.** The concept model had it as a 320 MHz pole. Its sheet gives 500 MHz and 10 % of overshoot at a gain of 2, and with the drive's ringing the
two add up:

| each of 4800 messages of the 5 x 5 grid, idle at 25 dB | overshoot | noise | the return to the idle shows the far side |
|---|---|---|---|
| plain poles (every simulation until 2026-12-28) | none | 276 MHz | never |
| the places C860, C861, C870, C871 empty (the board until then) | 29 %, 0.6 step on a two-step move | 493 MHz, 2.5 dB more | **2804 times**: the threshold there is 0.5 step off |
| **0.5 pF in them (the board now)** | 17 %, 0.35 step | 336 MHz, 0.9 dB more | 98 times on the plain table; never behind 0.9 ns of settling delay |
| 1 pF in them | 9 %, 0.19 step | 259 MHz, 0.3 dB less | never, but the amplifier is then 2.6 dB from oscillating |

Over 150 draws of the tolerances 0.5 pF leaves 11 to 28 % of overshoot; empty places 17 to 47 %. **Why not more than 0.5 pF:** the amplifier's own gain levels off near 750 MHz where its
phase turns over, and `sim/baseband.py` counts the margin by the sheet's curves at every run (`docs/DESIGN_NOTES.md` 19.20). By those curves the overshoot itself is less, 10 %.

## 5. What the air adds: echoes, and other people's waves (`over_the_air.py`, 2026-12-29, computed)

Until then echoes had been computed for the time transfer only, and an interferer only for rev A's carrier loop.

**Echoes.** While the link idles a steady echo is invisible: the carrier and level loops take the sum for the idle. A message shows it twice. Before the copy
arrives the step has the wrong size and angle; after the message has ended the copy goes on, and can look like another message (a ghost). One copy, later than
about 0.4 ns, at its worst phase:

| the copy against the direct wave | -30 dB | -25 | -20 | -17 | -15 |
|---|---|---|---|---|---|
| eats of the half step (0.50), 3 x 3 grid | 0.21 | 0.25 | 0.33 | 0.41 | 0.48 |
| 5 x 5 | 0.34 | 0.41 | **0.55** | **0.70** | **0.85** |
| without any echo (the chain's own ringing) | 0.15, 0.24 | | | | |

So with the thresholds set on the idle the 3 x 3 grid stands a copy of about -15 dB and the 5 x 5 one of about -22. **Two cures, and with both far more is allowed:**

* **Set the loop's angle and the thresholds on messages as they arrive**, not on the idle alone. That takes away the wrong size and angle. The thresholds can be set so today (DACs, 1.2 mV a step). The angle cannot: `gateware/bringup/rtl/carrier_loop.v` holds the samples' mean at zero and has no other angle to hold. A core that carries messages needs one register for it, subtracted from `err`, and must take the angle from the idle's samples alone.
* **Keep silent after an answer until the copies are over** (`gateware/fastpath/quiet.v`: a clock beside the path that can end an answer and never delays one).

| 200 random rooms, 8 m of link, idle at 38 dB | strongest echo (median) | carry the 3 x 3 / 5 x 5 grid | with both cures |
|---|---|---|---|
| horns, 15 dBi | -13 dB | 61 % / 25 % | all / all |
| dishes, 24 dBi | -27 dB | all / 80 % | all / all |

The cures are simulated in gates too, with noise and a copy of -8 dB (`gateware/fastpath/settle_check.py`): 48 of 256 messages showed another pattern and were answered
twice without `quiet.v`, none with it. **The price:** no message may come until the copies are over, about 0.1 us here.

(All with the chain as it is since the antenna jacks were matched, DESIGN_NOTES 19.23. Before, it rang a little more by itself: 0.18 and 0.29, -24 dB for the 5 x 5. The horns' row said 44 % and 18 % until the evening's end: what is left of a message had been measured over half a nanosecond at its start, not a whole one.)

**The antenna's own cable makes a copy too** (`cable_echo.py`). What comes down the cable is returned a little by the card, by the antenna once more, and arrives a round trip late; the sending end makes
another. With 14 dB of return loss at the antennas, 1 m of LMR-400 and both ends in step at 5.8 GHz they came to -16.5 dB with 100 pF at the jacks and come to -19.2 dB with 1.5 pF: the 3 x 3 grid has room (0.34 of its half step), the 5 x 5 not
(0.58). 10 m of cable make it -25.5 dB, 20 m -32.5. With both jacks' copper from the 3D solves (`sim/field/CHAIN_CHECK.md`) it is 1 to 2 dB more, -17.8 at the worst with 1 m: 0.38 and 0.65. Both cures leave 0.57 and 0.51 of the half step free whatever the cable. The card's return is the whole board as laid; the antenna's was a guess from data sheets of its kind, and the lab's two grids measure 12 to 16 dB (section 10).

**On a roof the height matters.** The open ground (or roof) between the dishes sends a copy back, and a 24 dBi dish does not tell it from the direct wave.

* With both dishes sqrt(wavelength x distance) / 2 above it (2.0 m at 300 m, 3.6 at 1 km, 5.1 at 2 km), the copy comes 0.09 ns late and in step: harmless, and +2 to +5 dB.
* At twice that height it cancels: -3 dB over grass, -14 over something smooth or wet.
* Higher, it comes 0.7 to 9 ns late and needs the cures. The phase of the copy turns once for wavelength x distance / (2 x height) at one end: 2.6 m at 1 km and 10 m up.

The ground's reflection is taken as 0.3 (rough, grass) and 0.8 (smooth or wet), and as flat. Real roofs have edges: measure.

**Other people's waves.** The receive arm is open: it takes off 0.2 dB at 100 MHz from the carrier, 0.9 at 200, 2.4 at 300, 5.3 at 400, 9 at 500, 20 at 800. With 6 dB of signal to
noise in reserve another wave's peak may stand 12 dB under the idle (17 with 3 dB in reserve, 9 with 12). For Wi-Fi, whose peaks stand about 8 dB over its mean (est):

| keep this far away, in the beam / beside it | outdoor access point, 36 dBm EIRP | indoor, 23 dBm, behind a 12 dB wall | indoor, no wall |
|---|---|---|---|
| 1 km between dishes (mean allowed at the jack -67 dBm) | 9.5 km / 530 m | 530 m / 30 m | 2.1 km / 120 m |
| 8 m of room between horns (-39 dBm) | 130 m / 13 m | 7 m / 1 m | 29 m / 3 m |

Free space, one transmitter, on the carrier's own channel. A channel filter does not help against a neighbour within some 300 MHz without slowing the edge. What does: the beam, distance,
another band, and listening only when a message is due.

## 6. What the parts themselves do to the points (`points.py`, 2026-12-29, computed)

Until this day the budget had noise, ringing, the windows' tolerance and echoes. It had no mixer errors, no carrier leak, and the oscillators' phase noise only in
`docs/TIME_TRANSFER.md` section 5. They count: a threshold is half a step from a point, and the 5 x 5 grid's far corner is 3.6 steps from the origin, so 1 degree there is 0.06 of a step.

Taken from the half step at the worst point, each alone, 99 boards of 100, thresholds placed from the idle:

| what | 3 x 3 | 5 x 5 | from |
|---|---|---|---|
| the four pairs of an axis are not equal, 0.8 % rms | 0.04 | 0.08 | resistors 1 %, the pairs' levels a guess |
| the modulator's angle and balance (sideband -40 dBc) | 0.02 | 0.03 | ADL5375 figure 11 |
| the demodulator's angle (-1.25 degrees) and balance (0.08 dB) | 0.03 | 0.06 | ADL5380 figures 72 and 75 |
| the power amplifier squeezes the corner by 0.32 dB | 0.02 | 0.10 | `sim/circuit/tx_levels.json`, the worse of its two models |
| the chain still rings when the logic takes the point | 0.00 | 0.15 | section 1's chain |
| **the modulator's carrier leak, never trimmed** | 0.61: **all of it** | 1.65: **all of it** | ADL5375 figure 9: -21 dBm at 5.8 GHz, half a step |
| the same, 10 C away from where it was trimmed | 0.08 | 0.15 | ADL5375 figure 10 |
| phase noise at the far corner, rms: 1.17 degrees | 0.04 | 0.06 | `sim/twtt/ref_noise.py`, on the TCXO |
| for comparison, the link's noise at 1 km, rms | 0.02 | 0.03 | section 1 |

The leak does more than move the picture: the carrier loop turns idle and leak together onto +I, and every other point is turned with them.

All of them together, on 4000 made-up boards. "Left" is what remains of the half step of 0.5 before noise, in 99 boards of 100; "wrong" is the chance that a message is taken for another at 1 km, on the worst board of 100:

| thresholds | since the trim | 3 x 3 left | wrong | 5 x 5 left | wrong |
|---|---|---|---|---|---|
| from the idle, by the drawing | 0 C | 0.44 | 8e-25 | 0.26 | 8e-7 |
| from the idle, by the drawing | 10 C | 0.37 | 2e-18 | 0.14 | 8e-4 |
| from the idle, by the drawing | 20 C | 0.29 | 1e-12 | 0.00 | 9e-2 |
| half way between received messages | 0 C | 0.50 | 2e-32 | 0.40 | 4e-12 |
| half way between received messages | 10 C | 0.43 | 9e-25 | 0.29 | 4e-8 |
| half way between received messages | 20 C | 0.34 | 3e-17 | 0.16 | 1e-4 |

* **The 3 x 3 grid does not care.** **The 5 x 5 grid needs both:** the leak trimmed again when the board has moved by 10 C, and each threshold set half way between the messages as they are received (section 5 asks for the same because of echoes).
* **An untrimmed board does not work on either grid.** The bring-up program now trims the leak before it judges any point, and keeps the volts and the temperature. It judged first until this day:
  the simulated board had no leak, and with a data sheet's leak in it a good board failed at its first corner.
* The needs of section 1 are for false messages out of the idle. They are not changed: the idle stands next to the origin, where all of this is small.
* The modulator's and the demodulator's angles are taken to add. Echoes are not in this table. Nothing here is measured.

## 7. A station that sends while it receives (`own_transmitter.py`, 2026-12-29, computed)

In the position experiment every carrier is on all the time, so the prover's own +20 dBm stands beside a wave of -44 dBm. The carriers are 500 MHz apart or more. `docs/DESIGN_NOTES.md`
19.3 asked for 98 dB between the two jacks, 40 to 60 of them from a channel filter outside the card. **Nobody had asked what that filter does to the time: it stands in the answer's path, and
the 11.9 ns do not contain it.**

**98 dB is more than the decision needs.** It puts the own carrier under the receiver's noise. The own carrier comes out as a tone at the difference of the two, the arm takes 9 dB off it at 500 MHz, 17 at 700, 23 at 900,
and it may use what the link has in reserve beyond the 6 dB held back:

| TX to RX, antennas and filter together | 500 MHz apart | 700 | 900 |
|---|---|---|---|
| 3 x 3, 300 m | 59 dB | 51 | 45 |
| 3 x 3, 1 km | 74 | 66 | 60 |
| 5 x 5, 300 m | 64 | 56 | 50 |
| 5 x 5, 1 km | 85 | 78 | 71 |

**The table takes the own transmitter for a steady tone of its peak. Really it is quieter or louder than that, and the logic decides which.** Between answers it idles, 7 dB lower on the 3 x 3 grid and 11 on the 5 x 5. While it
answers, the edges of its own messages fall into the receiver's channel as well: 2.4 to 2.7 dB more than the table with 500 MHz between the carriers, 4 to 5 at 700, 5 to 6 at 900 (in the time domain, every message of the grid).
So with logic that looks away while the card itself sends (`gateware/fastpath/quiet.v`, about 0.1 us from each answer) the table has 7 to 11 dB to spare, and without it it is short by 2 to 6. Use the quiet time.

**And never less than 55 dB, whatever the table says.** The own carrier passes the amplifiers and the mixer before the arm takes it off. With the attenuator at 0 dB the mixer is 1 dB down at -24.7 dBm at the RX jack; from 55 dB on,
the own carrier (+20 dBm less 55) squeezes the wanted signal by less than 2 %. So the three places under 55 in the table read 55.

**What a filter costs.** The quickest band-pass of up to five poles that gives the rejection and has the point within 0.15 of a step of its place when the logic takes it:

| the filter must give | 500 MHz apart | 700 | 900 |
|---|---|---|---|
| 10 dB | +0.8 ns | +0.6 | +0.6 |
| 20 dB | +1.5 | +1.1 | +0.8 |
| 25 dB | +1.8 | +1.3 | +1.1 |
| 30 dB | +2.1 | +1.5 | +1.2 |
| 40 dB | +2.8 | +2.1 | +1.6 |
| 50 dB | +3.6 | +2.7 | +2.2 |

* **Two cross-polarized dishes of 50 dB, 1 km, 3 x 3, 500 MHz apart: a filter of 25 dB, and the turnaround is 13.7 ns, not 11.9.** With 900 MHz between the carriers a filter of 10 dB does, and it is 12.5. With 60 dB between the dishes and
  900 MHz, no filter is needed. So put the carriers as far apart as the chains allow (4.9 to 6.0 GHz) and buy isolation in the antennas: there it costs no time.
* **No filter in front of RX helps against the transmitter's own noise**, which falls on the receiver's channel: about -128 dBm/Hz at the TX jack (the modulator's -153 from its sheet, taken to be the same 500 MHz away as at 20 MHz, and 23.5 dB of gain).
  It equals the receiver's noise when the antennas give 44 dB, and costs 1 dB of signal to noise at 50 dB. **So the antennas must give 50 dB by themselves**, or a second filter goes behind TX and costs its time too.
  The synthesizer's noise so far from its carrier is not in this: its sheet stops short of it.
* **The card's own share must stay under the same numbers, and nothing outside the card can help with it.** The self-test's way joins TX OUT to RX IN through two 1 kohm resistors and two switches. With only its first switch
  (U780) closed, as the program left it until 2026-12-29, it gives 66 to 81 dB (`sim/aslaid/selftest_path.py`, 5.0 to 6.0 GHz, 0.02 to 0.06 pF across each resistor): less than the 74 that 3 x 3 asks for at 1 km, in half of the
  cases. Rev C has a second switch in the same way (U1680). Turned to the calibration tone's line, with the tone's supply off, it brings the way to **89 to 106 dB**. So a link runs in that state: `apart()` in the bring-up program,
  CAL_RX_ARM and CAL_ON high, TONE_EN low.
* **Over the card and through the air it is 69 dB at the worst frequency, 5.2 to 5.3 GHz, and 71 at 5.8** (2026-12-29, computed: `sim/field/air_leak.py`, a 3D solve of the strip with both jacks, both lines and all
  eight layers, 50 ohm on both jacks, no cans). That is less than the two switches leave, so it is the card's own number. With `quiet.v` it carries the 3 x 3 grid at 1 km from 500 MHz between the carriers on; without `quiet.v`, or with
  the 5 x 5 grid at 1 km, put 900 MHz between them. The antennas' own leak comes on top: two ways of 69 dB each may add to 63.
* **Two cards side by side on one ZCU102 hear each other 58 dB down, 59 at 5.8 GHz** (the same solve: the one card's TX jack stands 13.5 mm from the other's RX jack). `quiet.v` does not know when the neighbour sends, so the
  table holds with 2 to 6 dB added. At 300 m the 3 x 3 grid stands that from 700 MHz between the carriers on. At 1 km it does not, not even with 900 MHz (66 dB asked, 58 to 60 given): only while the neighbour idles. Cures to try: a grounded wall of
  metal between the two cards' edges (not simulated), or two carrier boards.
* The self-test closes each switch alone, looks that the beat falls, and then measures what is left with both closed: 60 dB or more, or it stops.
* Measure the two antennas' isolation in place before the filter is chosen. It is the first number of this section, and here a guess (40 to 60 dB).
* The filters are ideal: no loss, no spread. A real one of a few poles takes 1 to 2 dB (a guess), which come off the range.
* Links on one carrier that take turns (`docs/TIME_TRANSFER.md`) have none of this: the transmitter is off while the receiver listens.

## 8. How wide is what the card sends? (`occupied.py`, 2026-12-29, computed)

The question a licence office asks first, and it had no number here. A message is a step on the plane with a quick edge, so its spectrum falls slowly:

| | 3 x 3 | 5 x 5 |
|---|---|---|
| the bare carrier between messages, at the TX jack (the grid's corner at +20 dBm) | +13.1 dBm | +9.0 dBm |
| what the messages add, one after the other without a pause | +14.8 dBm | +15.1 dBm |
| the width that holds 99 % of what they add | **534 MHz** | 534 MHz |

| radiated density with a 24 dBi dish, dBm in 1 MHz, 3 x 3 (5 x 5 is within 0.5 dB), mean | 20 MHz from the carrier | 50 | 137 | 250 | 500 |
|---|---|---|---|---|---|
| 10 000 messages a second | -18 | -28 | -34 | -40 | -52 |
| 1 million a second | +2 | -8 | -14 | -20 | -32 |
| one after the other | +19 | +9 | +3 | -3 | -15 |

* **The width comes from the edge, not from the rate.** Fewer messages lower the whole curve; only a slower edge would make it narrower, and the edge is what the card is for.
* **The unlicensed band is too narrow for it.** 5.725 to 5.850 GHz is 125 MHz wide. Its rule for the emissions outside ([47 CFR 15.407](https://www.ecfr.gov/current/title-47/chapter-I/subchapter-A/part-15/subpart-E/section-15.407)) comes down to
  -27 dBm in 1 MHz from 75 MHz beyond the band's edge on, 137 MHz from its middle. A dish of 24 dBi meets that, as a mean, only under about 45 000 messages a second, and with one carrier in the middle of the band; the two carriers
  500 MHz apart that a two-way link wants cannot both be there. So the links outdoors need the experimental licence (`docs/research/BANDS_AND_ANTENNAS.md`), and the reason is the width, not the power.
* **For its form:** two carriers between 4.9 and 6.0 GHz, 0.1 W each, 44 dBm radiated in the dish's beam, 534 MHz occupied, digital quadrature modulation in 20 ns symbols. A cabled test, or one into loads, needs none of it.
* Not in it: the power amplifier's bending, which adds shoulders near the carrier, and the harmonics. How the rules are read here is mine: the university's office decides (`docs/TO_FETCH.md` item 8).

## 9. All the faults at once (`everything.py`, 2026-12-29, simulated)

Sections 1 to 7 take one thing at a time, and more than one of them hands out the same reserve. Here made-up boards carry everything together: the mixers' angles, unequal pairs, the squeeze, the leak, the ringing, one copy of each message by
another way, the station's own transmitter answering meanwhile, trembling oscillators, thermal noise, thresholds with their errors. The comparators' edges then go through `settle.v` and `quiet.v` in simulated gates, and the answers are judged.

| grid | distance | TX to RX | the copy | since the trim | thresholds set on | wrong | answered twice |
|---|---|---|---|---|---|---|---|
| 3 x 3 | 300 m | 61 dB at 500 MHz | -15 dB | 10 C | settled | 0 of 7200 | 20 |
| 3 x 3 | 1000 m | 76 dB at 500 MHz | -15 dB | 10 C | settled | 0 of 7200 | none |
| 3 x 3 | 1000 m | 65 dB at 900 MHz | -15 dB | 10 C | settled | 0 of 7200 | none |
| 5 x 5 | 300 m | 56 dB at 900 MHz | -22 dB | 10 C | settled | 3 of 7200 | none |
| 5 x 5 | 1000 m | 77 dB at 900 MHz | -22 dB | 10 C | settled | 5 of 7200 | none |
| 5 x 5 | 1000 m | 77 dB at 900 MHz | -22 dB | 10 C | taken | 4 of 7200 | none |
| 3 x 3 | 300 m | 64 dB at 500 MHz | -17 dB | 10 C | settled | 0 of 7200 | none |
| 5 x 5 | 1000 m | 80 dB at 900 MHz | -24 dB | 10 C | settled | 0 of 7200 | none |
| 5 x 5 | 1000 m | 80 dB at 900 MHz | -24 dB | 10 C | taken | 1 of 7200 | none |
| 3 x 3 | 1000 m | 76 dB at 500 MHz | measured antennas, 5.25 GHz | 10 C | settled | 0 of 7200 | none |
| 3 x 3 | 1000 m | 76 dB at 500 MHz | measured antennas, 5.75 GHz | 10 C | settled | 0 of 7200 | none |
| 5 x 5 | 1000 m | 88 dB at 500 MHz | measured antennas, 5.25 GHz | 10 C | taken | 6 of 7200 | none |
| 5 x 5 | 1000 m | 88 dB at 500 MHz | measured antennas, 5.75 GHz | 10 C | taken | 154 of 7200 | none |
| 5 x 5, settled for 1.65 ns | 1000 m | 88 dB at 500 MHz | measured antennas, 5.25 GHz | 10 C | taken | 0 of 7200 | none |
| 5 x 5, settled for 1.65 ns | 1000 m | 88 dB at 500 MHz | measured antennas, 5.75 GHz | 10 C | taken | 15 of 7200 | none |
| 3 x 3 | 1000 m | 61 dB at 500 MHz | -15 dB | 10 C | settled | 4960 of 7200 | 5808 |
| 5 x 5 | 1000 m | 77 dB at 900 MHz | -12 dB | 20 C | idle | 2119 of 7200 | none |

"Settled": on messages held until they rest, as the bring-up program does it. "Taken": on the points as they stand when the timer ends. "Idle": by the drawing. The last two rows lie beyond the limits, to show that the test can fail. Run again on 2026-12-29 with the station's own answer 13 ns after the message in place
of 10.5 (section 2): only the two rows with double answers moved, and by little.

* **With every fault at the limit that its own section gives it, the 3 x 3 grid makes no mistake, and the 5 x 5 about one in 2000.** With 3 dB more between TX and RX and a copy 2 dB weaker the double answers go as well.
  A protocol that catches a cheat by 15 wrong answers in 100 does not notice one in 2000.
* **The isolation must count the own messages' edges** (section 7): 61 dB in place of 59 for the first row. At 55 dB, which the steady tone alone would nearly allow, 17 of 480 went wrong.
* **The few mistakes that were looked at, five, are all of one kind:** on one board in some hundreds, the receiver's own overshoot carries a point over the next threshold for a nanosecond, just when the timer ends. Setting the thresholds on the points as they are taken
  halves them or better when the board has moved by 20 C (31 against 101 in 14 400); at 10 C it hardly matters.
* **A longer settling time does not help the 5 x 5 grid** once the echo and the own answer are there: 15 to 17 wrong in 4800 with 1.5 and 1.8 ns, none with 1.2, 35 with 0.9.
* The answer's moment wanders with the message by 0.3 to 0.5 ns (1 to 99 %). The verifiers must allow for it.
* Not in it: other people's transmitters, more than one copy, a gate delay other than the 0.15 ns taken here, and anything measured.

## 10. The lab's own antennas, measured (`measured_air.py`, 2026-12-29)

Until here the antennas were ideal: 24 dBi each, with no memory. Rev A's two grid antennas (sold as 24 dBi, 5.15 to 5.85 GHz) were **measured** facing each other across a room of about 16 m with their 10 m cables, on 2026-11-03 and again on
2026-11-06 (HP 8720ES, 3 to 6.5 GHz), and each cable by itself. The sweep is a radio channel, and this card's messages can be sent through it, in simulation.

* **They are weaker than their label.** Together 41 dB at 5.75 GHz and 39 at 5.25 (Friis, cables taken off), 19 to 20 dBi each. In October, freshly peaked, 44 dB at 5.8 GHz (rev A's `BRINGUP.md`). The budget has 48 less 3.3 for connectors, pointing and
  polarisation. So with these antennas the ranges are 0.94 of the table's at the best, 0.65 at 5.75 GHz and 0.56 at 5.25 as they stood in November: **1.1 to 1.9 km for the 3 x 3 grid, not 2.0.**
* **They make a copy of their own: -14 dB, 2.1 ns late,** the same in both measurements and with the cables divided out. That is stronger than what section 5 allows either grid at the worst phase without the cures (-15 and -22 dB). The room's own echoes are all more than 28 dB down.
  Seen finer, there are two of -18 dB, at 1.2 and 2.0 ns. Those are the times of one more trip between feed and mirror, and of one more trip along the antenna's own lead; that these cause them is likely, not shown.
* **What it takes of the half step (0.5):** at this card's two carriers 3 x 3 0.08 to 0.28, 5 x 5 0.25 to 0.59; at 5.5 GHz up to 0.47 and 0.86 (0.15 and 0.24 without antennas). **With both cures of section 5 at least 0.46 and 0.42 are left** (0.57 and 0.51 without antennas). So with these
  antennas the 3 x 3 grid could do without the cures at 5.25 and 5.75 GHz, and the 5 x 5 could not. Another carrier or another antenna moves it: use both always.
* **With all the faults of section 9 as well,** the 3 x 3 grid still answers 14 400 messages of 14 400 right. The 5 x 5 grid errs in 2 of 100 at 5.75 GHz with a settling time of 1.2 ns, and in 2 of 1000 with 1.65 ns: with such antennas set `settle.v` to 14 stages, not 11.
* **A wave spends 1.6 ns in each of them:** 1.07 ns in the lead from the plug to the feed and 0.51 ns between feed and mirror (15 cm), read from the reflections at the plug, four readings within 0.04 ns. The prover receives through one and answers through one:
  **3.2 ns on top of the card's 11.9,** before any cable. An antenna whose feed is its plug (a horn, or a coax-fed panel) saves most of that.
* **They return 12 to 16 dB into their cables** in the two bands (10.4 at the worst frequency). `cable_echo.py` had guessed 14.

