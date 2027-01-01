# Circuit-level checks of the claims (2026-12-28)

Independent calculations from the data sheets, the circuit model and the copper as laid. Nothing here is measured. Each
number says what it is: **data sheet**, **simulated**, **computed** or **guess**. Typical values unless a line says worst.
Run with `~/.local/micromamba/envs/em/bin/python sim/circuit/<script>`, in this order; each writes the JSON of its name.

| script | what | time |
|---|---|---|
| `rfchain.py` | the chains as laid, opened at each active part (used by the others) | 18 s |
| `rx_noise.py` | 1: noise figure, arm bandwidth | 87 s |
| `rx_levels.py` | 2: levels, compression, absolute limits | 51 s |
| `baseband_mc.py` | 3: baseband response, noise, window edges (needs 1 and 2) | 4 s |
| `tx_levels.py` | 4: five levels, the corner's compression (needs the IBIS files that ship with Vivado) | 18 s |
| `power_heat.py` (plain `python3` does) | 5: 12 V current, temperatures | 21 s |
| `figures.py` | the four figures, and their data as `fig_*.json` | 5 s |

## 1. Noise figure

Friis over the as-laid circuit with available gains; amplifiers' noise from the maker's tables, demodulator's from its
figure 37 read by eye (0.2 dB). The signal to noise of one axis is P / (k T F B), B the arm's one-sided noise bandwidth.

| | 5.25 GHz | 5.75 GHz | 5.8 GHz |
|---|---|---|---|
| noise figure at 0 dB of attenuation, typical (computed) | 1.99 dB | 2.05 | 2.04 |
| the same, first amplifiers at 1.9 dB, demodulator at 85 °C | 2.46 | 2.50 | 2.50 |
| 3 dB reached at an attenuation of | 10.3 dB | 10.0 | 10.0 |
| at 20 dB / 31.75 dB of attenuation | 7.6 / 18.1 | 7.7 / 18.3 | 7.7 / 18.3 |

(2.2 to 2.3 dB, and 3 dB up to 8 dB of attenuation, until the antenna jack was matched on 2026-12-29: DESIGN_NOTES 19.23. All levels in this file
are after it; the windows' table too.)

* "3 dB noise figure" (`docs/ROOF_AND_LAB.md:124`, `README.md:90`): **holds up to 10 dB of attenuation.** The copper, the
  bias tee and the tap ahead of the first amplifier cost 0.5 dB. There is no ESD diode on this line in the model.
* "200 MHz arm": **no.** With the documents' two poles (390 and 320 MHz) the noise bandwidth is 276 MHz (computed). That is 1.4 dB more noise.
  (Late on 2026-12-28 the amplifier was modelled from its sheet, `sim/baseband.py`: 493 MHz with nothing across its feedback resistors, 336 MHz with
  the 0.5 pF now fitted: 0.9 dB more than this note's figures, which keep the 276 MHz.)
* The two nearly cancel: noise at the jack -87.3 dBm against the document's -88. The range table stands to 1 dB.
* The budget's needs, 30 and 34 dB, are the grid's *peak* over the noise. `README.md:261` sets the *idle's* 38 dB against
  them: in peak terms that link has 45 dB (3 x 3) or 49 dB (5 x 5). `sim/concept/snr_needed.py` works on the needs themselves.

## 2. Levels

Compression by Rapp's curve through each data sheet's 1 dB point. How far an amplifier goes past it is a **guess**, run at 1.0 and 2.2 dB.

* **-20 dBm at 0 dB gives +12 dBm at the demodulator** (`README.md:101`, `docs/DESIGN_NOTES.md:2742`): now +12.3 to +12.9
  over 5 to 6 GHz. It is safe for the demodulator (+15). It is not a *working* level: the demodulator's 1 dB point is +8.3 dBm.
* **At that level the comparators' inputs pass their rating.** An arm's leg reaches about 4.0 V; the TLV3801 allows
  3.6 V (its supply + 0.3 V) and 10 mA. Through 22 ohm that is up to 11 mA (computed; the clamp's own drop is unknown).
  A leg passes 3.6 V at -26 dBm at the jack with 0 dB of attenuation, or -6 dBm with 20 dB. `docs/DESIGN_NOTES.md:1693`
  looked at the unpowered case only.
* **+16 dBm with 20 dB** (`README.md:101`): the demodulator gets +12.6 to +14.1 dBm, and up to +15.1 with the
  attenuator at its tolerance (1.45 dB short, data sheet). `docs/DESIGN_NOTES.md:2544` says no level can do it: there is no
  margin at the worst corner. 23 dB would leave 3 dB.
* **"Works from -75 to -15 dBm"** (`docs/ROOF_AND_LAB.md:140`, `docs/DESIGN_NOTES.md:543`, `PLAN.md:350`): the top holds; **the
  bottom does not.** With the budget's own 30 dB the weakest peak is -57 dBm for the 3 x 3 and -53 dBm for the 5 x 5; with the 32.1 and 36.2 dB the concept study found (`sim/concept/`), -57 and -53 dBm, which is what the documents now say. (This line said -55 and -51 for some hours on 2026-12-28. Those levels stood 32.1 and 36.2 dB over the noise in the arm's 276 MHz; but the two needs are counted against the noise in the budget's 200 MHz, `sim/concept/model.py`, and already allow for the arm's width: 1.4 dB twice.) An idle of -75 dBm
  is 4 mV on a leg, 0.4 of a step of the ADC's eight bits. The attenuator has 31.75 dB, so it cannot hold the idle within 1 dB over 60 dB either.
* First to compress, on a peak at 5.8 GHz: the demodulator up to about 24 dB of attenuation (-24.7 dBm at 0 dB, -4.7 at 20 dB),
  then the first amplifier (-0.3 dBm). The comparators' input range (1.5 to 3.3 V) ends 4 dB before the demodulator compresses.
* A full-size grid needs a peak of -28 dBm (3 x 3) or -27 dBm (5 x 5) at the jack. Below that the grid shrinks with the signal.

## 3. Baseband

* Gain 1.81 from the demodulator's pins, 1.63 from behind its 25 ohm; ±0.013 (one sd). -3 dB at 256 to 306 MHz.
  10 to 90 % edge of the baseband alone **1.1 to 1.35 ns** against the estimate of 1 ns and the limit of 4 ns: holds. (With the amplifier from its sheet
  and the 0.5 pF: 1.08 ns, transmit drive and RF chains included, 17 % of overshoot. `sim/concept/NOTES.md` section 4.)
* Noise on a comparator's leg at 0 dB: 1.0 to 1.1 mV rms (276 MHz).
* **Where a window's edge lies**, 200 000 boards, the farthest edge, 99 % of boards, as a part of one step:

| peak at the jack | grid | step, a leg | nothing calibrated | arm's offset read by the ADC | each comparator swept | and 20 °C later |
|---|---|---|---|---|---|---|
| full size | 3 x 3 | 450 mV | 0.14 | 0.14 | 0.00 | 0.01 |
| full size | 5 x 5 | 300 mV | 0.22 | 0.21 | 0.01 | 0.02 |
| -36 dBm (400 m) | 3 x 3 | 177 mV | 0.31 | 0.30 | 0.01 | 0.03 |
| -36 dBm (400 m) | 5 x 5 | 110 mV | 0.50 | 0.49 | 0.02 | 0.05 |
| -42 dBm (800 m) | 3 x 3 | 89 mV | 0.60 | 0.58 | 0.02 | 0.05 |
| -42 dBm (800 m) | 5 x 5 | 55 mV | 0.96 | 0.94 | 0.05 | 0.09 |
| -50.3 dBm (2.1 km) | 3 x 3 | 34 mV | 1.54 | 1.50 | 0.04 | 0.14 |

* **The calibration the documents describe does not do it.** They read the arms' offsets with the ADC, carrier off, and subtract
  (`docs/REVA_ROWS.md:31`), and set thresholds from the ADC's idle and step (`docs/TIME_TRANSFER.md:174`, `:398`). The windows sit on one leg each.
  The largest error is the legs' common mode: 21 mV (one sd), from the 3.3 V regulator's ±1.5 % through R637 and R638. The ADC
  reads the difference of the legs and cannot see it, and adds 9 mV of its own (offset, and its divider's 1 % resistors).
* **What does:** sweep each comparator's own threshold DAC until it trips, with the carrier off and again on a known
  signal, and place the window between. All the parts are on the board; it is gateware and software. No part value has to change.
* Guesses in it: the 25 ohm's ±15 %, the 3.3 V regulator's 20 ppm/°C, a fifth and a tenth for the drift of the demodulator's offset and of
  the comparator's bias current. The demodulator's common mode is 3.2 V in one table and 3.8 V in the other: the range between is used.

## 4. Transmitter

* One step at the modulator: 109 mV (1.8 V banks; 103 to 115 over the model's corners), 134 mV (2.5 V; 126 to 142), pins at 0.35 to 0.65 V of
  the 0 to 1 V allowed. `docs/research/TX_DRIVE.md` has 117 and 144 mV without the trims' 909 ohm: 7 % less with them.
* 1 % resistors alone: worst grid point 0.02 step off (99 % of boards), error vector 0.6 %. With 2 % between the four pairs of an axis
  (a **guess**: no sheet gives it) 0.04 step on the 3 x 3 and 0.07 on the 5 x 5, error vector 2.8 and 2.1 %. The limit, 5 % of the extent, is 0.1 and 0.2 step. Holds.
* +20 dBm at the jack: the PA gives 20.8 to 20.9 dBm, 3.6 dB (5.0 GHz) to 5.3 dB (5.8 GHz) under its 1 dB point (data view, 24.4 and
  26.2 dBm). The 5 x 5 corner loses 0.02 to 0.18 dB by Rapp's curve, 0.25 to 0.52 dB by the third-order intercept: 0.1 to 0.2 step inward. "The PA's linear reach"
  (`README.md:253`) holds at 5.8 GHz and is at its 5 % limit near 5.25 GHz.
* `gen/sheet_tx.py:162` said "+22 dBm at 1 dB compression at 6 GHz". The maker's data view gives 26.2 dBm (8 V, 25 °C); corrected to +26 dBm on 2026-12-28.

## 5. Power and heat

12 V current, mA, typical (every part at its maximum). "Corrected" changes three currents, below.

| fitting | the model's currents | corrected |
|---|---|---|
| D complete | 1247 (1514) | 1268 (1560) |
| D without the tone | 1139 (1379) | 1160 (1423) |
| C | 994 (1197) | **1015** (1234) |
| no new part | 967 (1164) | 988 (1201) |

* `README.md:57` and `:108`: 1247 reproduced. 974 is rev B's own figure; rev C without its new parts comes to 967. All of rev C's parts are
  in the model at data-sheet currents.
* Corrections: `gen/build_model.py:57` still says four TLV3801 and two OPA2388 on -2.5 V, and there are seven and five (+26 mA at 12 V);
  the PMA3-83LN+ draws about 67 mA at its 5.4 to 5.5 V, not 60 (+11); the ADL5380 about 216 mA with ADJ open (figure 39), not 245 (-15).
* `sim/budget_max.py` has none of rev C's parts in its table and uses 1.25: the Si549 is 1.46 and the TPS7A9401 1.47.
* **Heat: `sim/thermal.py` cools a rectangle, and the board is a T.** 8 % of the plate it cools is not there. With the real outline the PA's lead
  is **87 °C at 2 m/s, over its 85** (`README.md:58` says 82), and 82 at 3 m/s; from a 15 V jack 91 and 86. *(2026-12-31, with every watt in its place, Astra's J2, J3, J5, J6: 91 °C at 2 m/s along the card, 86 at 3, 77 at 2 m/s **across** it; from a 15 V jack 97, 91 and 82. Air along the card is no longer enough.)* Without the tone 84 at 2 m/s.
* Rev C's parts are not in that script's list of parts looked at. Looked at here, at 2 m/s and 25 °C: the hottest junctions are the MC100EP52s, about 94 °C of 125
  (their junction-to-board figure is a **guess**, 110 °C/W). None is over. In a 40 °C box several pass their 85 °C board rating.

## Uncertain, or not done

* No SPICE run of the baseband with the makers' models; the response is poles from the data sheets.
* The amplifiers' behaviour past 1 dB of compression, and how alike four LVDS pairs of one bank are: first things to measure.
* The levels are for a constant tone; no error vector was run through the whole chain with memory.
* Sources: the files under `datasheets/`; no web search was made.
