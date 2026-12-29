# The diagrams, in the order of a talk

Thirty-seven slides in three walk-throughs. Each is 16:9, as a PNG (2560 x 1440) for a slide and an SVG for print,
with nothing smaller than 14 pt on a full slide. The tag at each slide's top right says what its numbers are:
**concept**, **design**, **computed**, **estimated**, **simulated** or **measured**. No rev C board exists; what is
measured was measured on the predecessor or on a bare FPGA board.

Every slide is drawn by a script from the numbers in this repository, in one style
([`docs/figstyle.py`](../figstyle.py)): to change a slide, change its script and run it.

| the tutorial | the slides' scripts |
|---|---|
| [1. A radio that answers in ten nanoseconds](1_a_radio_that_answers_in_ten_nanoseconds.md) | [`figs_method.py`](figs_method.py), [`figs_board.py`](figs_board.py), [`sim/concept/figures.py`](../../sim/concept/figures.py), [`sim/circuit/figures.py`](../../sim/circuit/figures.py) |
| [2. Sharing time across the link](2_sharing_time_across_the_link.md) | [`figs_method.py`](figs_method.py), [`figs_board.py`](figs_board.py), [`sim/twtt/revc/figures.py`](../../sim/twtt/revc/figures.py) |
| [3. From concept to copper](3_from_concept_to_copper.md) | [`figs_board.py`](figs_board.py), [`sim/circuit/figures.py`](../../sim/circuit/figures.py) |

    ~/.local/micromamba/envs/em/bin/python docs/tutorials/figs_method.py            # all of its slides
    ~/.local/micromamba/envs/em/bin/python docs/tutorials/figs_board.py t1_07_board  # one slide

## 1. A radio that answers in ten nanoseconds

[The tutorial](1_a_radio_that_answers_in_ten_nanoseconds.md)

**The method**

| | |
|---|---|
| 1. Position verification is a race against light<br>[![Position verification is a race against light](img/t1_01_race.png)](img/t1_01_race.png)<br>[PNG](img/t1_01_race.png) · [SVG](img/t1_01_race.svg) | 2. Ten nanoseconds of electronics leaves 3 m of doubt, at any distance<br>[![Ten nanoseconds of electronics leaves 3 m of doubt, at any distance](img/t1_position_slack.png)](img/t1_position_slack.png)<br>[PNG](img/t1_position_slack.png) · [SVG](img/t1_position_slack.svg) |
| 3. The radio is two short legs of the prover's loop<br>[![The radio is two short legs of the prover's loop](img/t1_02_station.png)](img/t1_02_station.png)<br>[PNG](img/t1_02_station.png) · [SVG](img/t1_02_station.svg) | 4. No clock in the answer's path<br>[![No clock in the answer's path](img/t1_03_clockless.png)](img/t1_03_clockless.png)<br>[PNG](img/t1_03_clockless.png) · [SVG](img/t1_03_clockless.svg) |
| 5. A message is one step on the I/Q plane<br>[![A message is one step on the I/Q plane](img/t1_04_grid.png)](img/t1_04_grid.png)<br>[PNG](img/t1_04_grid.png) · [SVG](img/t1_04_grid.svg) | 6. Each axis crosses its threshold once, 4 ns after the edge<br>[![Each axis crosses its threshold once, 4 ns after the edge](img/t1_eye.png)](img/t1_eye.png)<br>[PNG](img/t1_eye.png) · [SVG](img/t1_eye.svg) |
| 7. The noise allows 1 of 8 from 32 dB, 1 of 24 from 36 dB<br>[![The noise allows 1 of 8 from 32 dB, 1 of 24 from 36 dB](img/t1_snr_needed.png)](img/t1_snr_needed.png)<br>[PNG](img/t1_snr_needed.png) · [SVG](img/t1_snr_needed.svg) | 8. Idling on the carrier leaves one place to lock<br>[![Idling on the carrier leaves one place to lock](img/t1_06_lock.png)](img/t1_06_lock.png)<br>[PNG](img/t1_06_lock.png) · [SVG](img/t1_06_lock.svg) |

**How this board implements it**

| | |
|---|---|
| 9. Every fast signal goes straight to the FPGA's pins<br>[![Every fast signal goes straight to the FPGA's pins](img/t1_05_card.png)](img/t1_05_card.png)<br>[PNG](img/t1_05_card.png) · [SVG](img/t1_05_card.svg) | 10. The signal crosses the board once each way<br>[![The signal crosses the board once each way](img/t1_07_board.png)](img/t1_07_board.png)<br>[PNG](img/t1_07_board.png) · [SVG](img/t1_07_board.svg) |
| 11. 1.8 ns of the answer is copper, laid before all else<br>[![1.8 ns of the answer is copper, laid before all else](img/t1_09_copper.png)](img/t1_09_copper.png)<br>[PNG](img/t1_09_copper.png) · [SVG](img/t1_09_copper.svg) | 12. Rev A took 20 to 25 ns; this board should take about 9<br>[![Rev A took 20 to 25 ns; this board should take about 9](img/t1_latency_legs.png)](img/t1_latency_legs.png)<br>[PNG](img/t1_latency_legs.png) · [SVG](img/t1_latency_legs.svg) |
| 13. Decided in 4 to 4.5 ns; noise adds under 0.3 ns<br>[![Decided in 4 to 4.5 ns; noise adds under 0.3 ns](img/t1_decision_time.png)](img/t1_decision_time.png)<br>[PNG](img/t1_decision_time.png) · [SVG](img/t1_decision_time.svg) | 14. Every window must be set by its own comparator<br>[![Every window must be set by its own comparator](img/t1_window_tolerance.png)](img/t1_window_tolerance.png)<br>[PNG](img/t1_window_tolerance.png) · [SVG](img/t1_window_tolerance.svg) |
| 15. The five transmit levels land within 4 % of a step<br>[![The five transmit levels land within 4 % of a step](img/t1_tx_levels.png)](img/t1_tx_levels.png)<br>[PNG](img/t1_tx_levels.png) · [SVG](img/t1_tx_levels.svg) | 16. Two small dishes carry the 3 x 3 grid for 2 km<br>[![Two small dishes carry the 3 x 3 grid for 2 km](img/t1_08_range.png)](img/t1_08_range.png)<br>[PNG](img/t1_08_range.png) · [SVG](img/t1_08_range.svg) |

## 2. Sharing time across the link

[The tutorial](2_sharing_time_across_the_link.md)

**The method**

| | |
|---|---|
| 1. Send a mark each way, and the path between drops out<br>[![Send a mark each way, and the path between drops out](img/t2_01_twoway.png)](img/t2_01_twoway.png)<br>[PNG](img/t2_01_twoway.png) · [SVG](img/t2_01_twoway.svg) | 2. Three rulers: each tells the next which tick<br>[![Three rulers: each tells the next which tick](img/t2_02_rulers.png)](img/t2_02_rulers.png)<br>[PNG](img/t2_02_rulers.png) · [SVG](img/t2_02_rulers.svg) |
| 3. Noise averages away in milliseconds; drift does not<br>[![Noise averages away in milliseconds; drift does not](img/t2_precision_vs_averaging.png)](img/t2_precision_vs_averaging.png)<br>[PNG](img/t2_precision_vs_averaging.png) · [SVG](img/t2_precision_vs_averaging.svg) | 4. The air cancels; each card's own two delays do not<br>[![The air cancels; each card's own two delays do not](img/t2_04_stays.png)](img/t2_04_stays.png)<br>[PNG](img/t2_04_stays.png) · [SVG](img/t2_04_stays.svg) |

**How this board implements it**

| | |
|---|---|
| 5. One clean oscillator is the station's time<br>[![One clean oscillator is the station's time](img/t2_03_clock_tree.png)](img/t2_03_clock_tree.png)<br>[PNG](img/t2_03_clock_tree.png) · [SVG](img/t2_03_clock_tree.svg) | 6. 0.3 ps of clock jitter hides under a 5 ps time stamp<br>[![0.3 ps of clock jitter hides under a 5 ps time stamp](img/t2_station_clock.png)](img/t2_station_clock.png)<br>[PNG](img/t2_station_clock.png) · [SVG](img/t2_station_clock.svg) |
| 7. The FPGA stamps an edge to 5 ps rms<br>[![The FPGA stamps an edge to 5 ps rms](img/t2_06_stamper.png)](img/t2_06_stamper.png)<br>[PNG](img/t2_06_stamper.png) · [SVG](img/t2_06_stamper.svg) | 8. The card times its own receiver and transmitter<br>[![The card times its own receiver and transmitter](img/t2_05_selfcal.png)](img/t2_05_selfcal.png)<br>[PNG](img/t2_05_selfcal.png) · [SVG](img/t2_05_selfcal.svg) |
| 9. Two lines of the 250 MHz clock land on the two carriers<br>[![Two lines of the 250 MHz clock land on the two carriers](img/t2_tone_comb.png)](img/t2_tone_comb.png)<br>[PNG](img/t2_tone_comb.png) · [SVG](img/t2_tone_comb.svg) | 10. Taking turns costs one flight time per turn<br>[![Taking turns costs one flight time per turn](img/t2_tdd_slots.png)](img/t2_tdd_slots.png)<br>[PNG](img/t2_tdd_slots.png) · [SVG](img/t2_tdd_slots.svg) |
| 11. With one antenna and one carrier, calibration sets the limit<br>[![With one antenna and one carrier, calibration sets the limit](img/t2_error_budget.png)](img/t2_error_budget.png)<br>[PNG](img/t2_error_budget.png) · [SVG](img/t2_error_budget.svg) | 12. On paper, level with the best radio links<br>[![On paper, level with the best radio links](img/t2_state_of_art.png)](img/t2_state_of_art.png)<br>[PNG](img/t2_state_of_art.png) · [SVG](img/t2_state_of_art.svg) |

## 3. From concept to copper

[The tutorial](3_from_concept_to_copper.md)

**How the design was checked**

| | |
|---|---|
| 1. Six models, each catching what the last could not<br>[![Six models, each catching what the last could not](img/t3_01_ladder.png)](img/t3_01_ladder.png)<br>[PNG](img/t3_01_ladder.png) · [SVG](img/t3_01_ladder.svg) | 2. The board is generated, not drawn<br>[![The board is generated, not drawn](img/t3_03_pipeline.png)](img/t3_03_pipeline.png)<br>[PNG](img/t3_03_pipeline.png) · [SVG](img/t3_03_pipeline.svg) |
| 3. The receiver works over 52 dB of input level<br>[![The receiver works over 52 dB of input level](img/t3_rx_levels.png)](img/t3_rx_levels.png)<br>[PNG](img/t3_rx_levels.png) · [SVG](img/t3_rx_levels.svg) | 4. 3 dB of noise figure holds up to 8 dB of attenuation<br>[![3 dB of noise figure holds up to 8 dB of attenuation](img/t3_noise_figure.png)](img/t3_noise_figure.png)<br>[PNG](img/t3_noise_figure.png) · [SVG](img/t3_noise_figure.svg) |
| 5. A wrong board is caught in seven cases of ten<br>[![A wrong board is caught in seven cases of ten](img/t3_02_faults.png)](img/t3_02_faults.png)<br>[PNG](img/t3_02_faults.png) · [SVG](img/t3_02_faults.svg) | 6. As laid, both chains keep their gain across the band<br>[![As laid, both chains keep their gain across the band](img/t3_05_chains.png)](img/t3_05_chains.png)<br>[PNG](img/t3_05_chains.png) · [SVG](img/t3_05_chains.svg) |
| 7. An end launch reflects 1/800 of the power, not half<br>[![An end launch reflects 1/800 of the power, not half](img/t3_04_launch.png)](img/t3_04_launch.png)<br>[PNG](img/t3_04_launch.png) · [SVG](img/t3_04_launch.svg) | 8. Where the wave leaves the cable and takes to the board<br>[![Where the wave leaves the cable and takes to the board](img/t3_07_field.png)](img/t3_07_field.png)<br>[PNG](img/t3_07_field.png) · [SVG](img/t3_07_field.svg) |
| 9. The fan must blow across the card, not along it<br>[![The fan must blow across the card, not along it](img/t3_06_heat.png)](img/t3_06_heat.png)<br>[PNG](img/t3_06_heat.png) · [SVG](img/t3_06_heat.svg) |  |
