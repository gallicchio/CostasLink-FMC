# The concept checked: signal to noise, latency, position (2026-12-28)

**Nothing here is measured on this board.** Labels: measured (rev A), data sheet, simulated (these scripts), computed, guess.

| script | does | writes | time |
|---|---|---|---|
| `model.py` | the chain of `docs/readme_figures.py`, the noise, the thresholds | | |
| `snr_needed.py` | false events, wrong decisions, decision time | `snr_needed.json` | 5 min, 0.4 GB |
| `latency.py` | the legs, the whole turnaround in the time domain | `latency.json` | 2 s |
| `position.py` | the region a turnaround leaves | `position.json` | 1 s |
| `figures.py` | the `t1_*` figures of `docs/tutorials/img/` (not t1_01 to t1_04) | `fig_t1_*.json` | 15 s |

    cd ~/pcbs/CostasLink-FMC/sim/concept && for s in snr_needed latency position figures; do python $s.py; done

## 1. Signal to noise

**Two ratios are mixed in the documents.** The range budget's 45 dB at 1 km is the transmitter's **peak** (+20 dBm, the
grid's far corner) over the noise. README's lab example and `readme_iq.png` give the **idle's** ratio (38 dB) and set it
against the same 30 and 34. The corner is 6.9 dB over the idle on the 3 x 3 grid, 11.0 dB on the 5 x 5.

| for one false event an hour, bare comparators | idle's ratio | peak's ratio | documents (peak) |
|---|---|---|---|
| 3 x 3 | **25.2 dB** | **32.1 dB** | 30 |
| 5 x 5 | **25.2 dB** (same idle, same nearest thresholds) | **36.2 dB** | 34 |

Why 2.2 dB more than the documents (`NEXT_BOARD_PLAN.md` 3.1: half a step is 25 rms at 45 dB, 7.5 needed): the arm's
noise bandwidth is 276 MHz, not 200 (390 and 320 MHz poles): 1.4 dB. 7.65 rms are needed, not 7.5: 0.2 dB. Rounding
34.7 down to 34: the rest. The receive chain's own ripple would add 0.1 dB (281 against 274 MHz), a 5 mV untrimmed
comparator offset 0.3 dB, a 500 MHz arm about 1 dB; none is included.

Method: Rice's rate for four thresholds, rms noise frequency sqrt(390 x 320) = 353 MHz. Monte Carlo over 3.1 ms agrees
within 5 % from 1e6 to 3e8 events a second (3864 counted at the lowest). The one an hour itself is an extrapolation of a
Gaussian tail: interference, spurs and bursts are not in it.

**Decision rule.** The documents have two and leave the choice open:
* *plain*: `gateware/fastpath/fastpath.v`, a table that follows the comparators. The 9 to 10 ns are for this one.
* *strobe*: PLAN.md section 5 and `NEXT_BOARD_PLAN.md` 4.3: the first comparator starts a delay of "a nanosecond or two",
  then the table is let through. FASTPATH_TIMING.md ("Not done") says its delay comes on top. Its value is set nowhere.

| | 3 x 3 | 5 x 5 |
|---|---|---|
| wrong pattern passes through for, without noise (plain) | 0.08 ns (I and Q copper differ) | **0.85 ns** (two-step moves cross two thresholds) |
| last comparator, after the first edge at the far modulator | 3.95 to 4.03 ns | 3.95 to 4.46 ns |
| its jitter within one message: idle at 25 / 30 / 38 dB | 93 / 53 / 22 ps rms | 80 / 45 / 18 ps rms |
| 1 to 99 % over all messages, idle at 25 dB | 3.79 to 4.28 ns | 3.83 to 4.62 ns |
| wrong decisions with a 0.5 ns strobe, idle at 25 dB | 8e-4 | **0.67** |
| with 1 ns | 9e-10 (computed) | **0.9 %** |
| with 2 ns | 2e-13 (computed) | 7e-13 (computed) |
| shortest strobe for 1e-9 wrong: idle at 25 / 38 dB | 1.0 / 0.3 ns | 1.6 / 1.0 ns |

Add to the shortest strobe any lateness of one comparator's path against another's (Vivado: 0.2 to 0.4 ns spread at the
slow corner). A strobe also removes most false events: 1 ns saves 1.8 dB, 2 ns 3.0 dB (peak 30.3 and 29.1 dB for the
3 x 3, 34.4 and 33.2 for the 5 x 5). So **30 and 34 dB hold only with a strobe of 1 to 2 ns, and the 9 to 10 ns as added
up is without one.**

At a far receiver, a wrong pattern that passes for 0.3 ns arrives at 0.21 of its height, for 0.85 ns at 0.56 (simulated);
a threshold is half a step away. The 3 x 3 grid can live without a strobe while the paths match to about 0.3 ns. The
5 x 5 cannot.

The times above start when the first edge reaches the far modulator, as `iq_setup` does (it subtracts 0.88 ns); from the
connector, "the first pair switches" in `readme_iq.png` is 0.88 ns earlier. Monte Carlo and the analytic tails agree
within about 50 % where both are above 1e-3 and the idle is at 20 dB or more; below that, noise starts the strobe before
the message does, which only the Monte Carlo has.

**Range with 32.1 and 36.2 dB** (computed, same budget and 6 dB reserve): bare module 2.0 and 1.3 km (documents 2.6, 1.6);
+27 dBm at the dish 4.6 and 2.8 km (5.8, 3.7); at 3 km on the 3 x 3 grid 3.7 dB to spare (5.8).

## 2. Latency, RX jack to TX jack, 3 x 3, no strobe

| leg | low | typical | high | source | documents |
|---|---|---|---|---|---|
| receive RF | 0.88 | 0.88 | 1.3 | simulated: phase slope of `sim/aslaid` (makers' S-parameters, routed copper) | 1.3, est |
| edge to its threshold | 0.66 | 0.80 | 1.52 | simulated: ADL5380 390 MHz (sheet, specifications), THS4541 850 MHz GBW (sheet, 7.5) over a noise gain of 2.63 = 320 MHz; low 500 MHz; high: twice as slow, as rev A's was | about 1 |
| comparator | 0.21 | 0.23 | 0.25 | TLV3801 sheet 6.5, figure 6-15 | 0.23 |
| copper to the connector | 0.92 | 0.92 | 0.92 | `hardware/checks/fastpath_lengths.json` | in 1.7 |
| connector and carrier's traces, both ways | 0.2 | 0.6 | 1.2 | **guess** | 0.3 one way, none on the other |
| FPGA | 1.7 | 2.8 | 4.6 | Vivado fast corner; scaled; slow corner | 2.6 to 3.0 |
| copper to the modulator | 0.93 | 0.93 | 0.93 | as above | in 1.7 |
| drive and modulator baseband | 0.28 | 0.28 | 0.4 | simulated: ADL5375 750 MHz (sheet), 40 ohm into 3 pF | 0.3 |
| transmit RF | 0.9 | 1.11 | 1.2 | simulated, as receive | 0.9 |
| **total** | **6.7** | **8.6** | **12.3** | | **9 to 10** |

* **The documents' own rows add to 8.3 to 8.7 ns, not 9 to 10** (`LATENCY_ESTIMATE.md`, last table).
* **The whole in the time domain:** 7.7 to 8.1 ns with the decision logic taken as a constant 2.6 to 3.0 ns; the same legs
  added: 7.7 to 8.1. The guess for connector and carrier brings it to 8.3 to 8.7. A 1 ns strobe: about 9.6. A 5 x 5 grid:
  up to 0.5 more, and a strobe of 1.6 ns or more from the first comparator.
* **FPGA.** 2.6 to 3.0 is inside FASTPATH_TIMING.md's corners (ZCU102 J5 1.7 to 4.4, J4 1.8 to 4.6) and is 0.6 to 0.67 of the
  slow one. The ratio is one board's, on another family. Taking rev A's place *between* the corners instead (0.40 to 0.62 of
  the way, with the ZedBoard's) gives 2.8 to 3.4.
* **Comparator overdrive.** 5 ps from 20 to 100 mV, 15 ps from 10 mV to 1 V (sheet 6.5). The settled level is about 150 mV
  past the threshold on one leg. Not a concern. No maximum delay is given in the sheet.
* **Edge.** 1.46 ns, 10 to 90 %, at the comparators (simulated), against the required 4 ns and the estimate's 3 to 4.
  THS4541's slew limit (1500 V/us) is about twice what the 5 x 5's two-step move asks.
* **Weakest assumption:** that the edge is what the model says. Rev A lost 4 to 7 ns nobody has explained; all of it again
  would be 13 to 16 ns. Then the FPGA's scaling (-1.1, +1.8 ns), then the carrier's traces.
* Not modelled: the RF delay inside the ADL5380 and ADL5375 (no sheet gives it), compression, reflections of the drive.

## 3. Position

One dimension, everything outside the prover at c, attackers' electronics instant, no shared entanglement, perfect
verifier clocks. An instant attacker at x + d has both parts of the challenge d/c late and answers the farther way d/c
later still: it passes while 2 d / c <= T. So **c T / 2 either way (15 cm a ns), a region c T long (30 cm a ns)**, whatever
the verifiers' distance. `position.py` checks it on arrival times. README's sentence is right as the half-width;
the figure shows the whole region. A published experiment uses the same relation: range = c x excess delay, 247.8 ns and
74.3 m ([arXiv:2602.01787](https://arxiv.org/abs/2602.01787)).

| turnaround | region | of 0.3 km | 1 km | 3 km | 10 km |
|---|---|---|---|---|---|
| 10 ns, this board (est) | 3.0 m | 1.0 % | 0.30 % | 0.10 % | 0.03 % |
| 20.4 to 25 ns, rev A (measured) | 6.1 to 7.5 m | 2.0 to 2.5 % | 0.6 to 0.75 % | 0.20 to 0.25 % | 0.06 to 0.07 % |
| 1.72 us, a channel emulator in a USRP X310's FPGA (published, measured) | 516 m | all | 52 % | 17 % | 5 % |

Sources: [arXiv:2404.09660](https://arxiv.org/abs/2404.09660), figure 4 (its RFNoC buffers are most of it, so it is one FPGA
radio and not the best possible one). Converters alone, DAC input to ADC output at 2.5 GSa/s on another platform: 0.12 us
([arXiv:2402.06520](https://arxiv.org/abs/2402.06520)), 36 m. **This is the radio's share only**: a prover's detector, Pockels cell and
cables add far more (`docs/EXPERIMENT_SETUP.md` section 1).
