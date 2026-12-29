# The pictures, in the order of a talk

Thirty-five animations and thirty-eight slides in three walk-throughs. An animation (marked ▶) teaches one idea in 16 to
27 seconds and loops; it is an MP4 (1920 x 1080) for a slide, a GIF that plays by itself on a web page, and a PNG
still. A slide is a PNG (2560 x 1440) and an SVG for print. All are 16:9, with nothing smaller than 14 pt on a full
slide. The tag at a picture's top right says what it is: **concept** (a drawing of an idea), **design**,
**computed**, **estimated**, **simulated** or **measured**. No rev C board exists; what is measured was measured on
the predecessor or on a bare FPGA board.

Every picture is drawn by a script from the numbers in this repository, in one style
([`docs/figstyle.py`](../figstyle.py)): to change one, change its script and run it.

| the tutorial | the pictures' scripts |
|---|---|
| [1. A radio that answers in ten nanoseconds](1_a_radio_that_answers_in_ten_nanoseconds.md) | [`anims.py`](anims.py), [`figs_method.py`](figs_method.py), [`figs_board.py`](figs_board.py), [`sim/concept/figures.py`](../../sim/concept/figures.py), [`sim/circuit/figures.py`](../../sim/circuit/figures.py) |
| [2. Sharing time across the link](2_sharing_time_across_the_link.md) | [`anims.py`](anims.py), [`figs_method.py`](figs_method.py), [`figs_board.py`](figs_board.py), [`sim/twtt/revc/figures.py`](../../sim/twtt/revc/figures.py) |
| [3. From concept to copper](3_from_concept_to_copper.md) | [`figs_board.py`](figs_board.py), [`sim/circuit/figures.py`](../../sim/circuit/figures.py) |

    ~/.local/micromamba/envs/em/bin/python docs/tutorials/anims.py                   # all the animations
    ~/.local/micromamba/envs/em/bin/python docs/tutorials/anims.py iq --frames 2,6   # two stills of one, to look at
    ~/.local/micromamba/envs/em/bin/python docs/tutorials/figs_method.py             # all of its slides
    ~/.local/micromamba/envs/em/bin/python docs/tutorials/figs_board.py t1_07_board  # one slide
    python3 docs/tutorials/gallery.py                                                # this page's tables, from the tutorials
    python3 docs/tutorials/check_numbers.py                                          # do the texts still say what the simulations gave?

## Three short routes

Ten pictures or so each, about fifteen minutes. The links go to the films; the words are what each is there to say.

**For people who work with quantum optics: why and how a radio answers in ten nanoseconds**

| show | to say |
|---|---|
| [Proving where you are](anim/race.mp4) | The whole reason for speed: every nanosecond of electronics is 30 cm of doubt. |
| [The quantum version](anim/qpv.mp4) | One challenge is a photon whose state nobody can copy unread. The other comes by radio, over a link like this one. |
| [One wave, two numbers](anim/iq.mp4) | A carrier has a height and a phase: two numbers, I and Q, and so a place on a plane. |
| [A message is six metres of the wave](anim/air.mp4) | A message is a step to another place on that plane, 20 ns long. The answer is on its way before the message has all arrived. |
| [The receiver multiplies by its own carrier](anim/demodulate.mp4) | Averaging the wave times a copy of the carrier gives I and Q back. |
| [The pattern of comparators is the message](anim/windows.mp4) | Comparators cut the plane into windows. Their pattern of ones and zeros is the message. |
| [A sampler waits for its clock](anim/clockless.mp4) | The one unusual choice: nothing on the path waits for a clock. |
| [One message through the card](anim/through.mp4) | Wave, voltage, bit, bit, wave: the same ideas in this card's own numbers. |
| [Nine nanoseconds, leg by leg](anim/turnaround.mp4) | Where the time goes. The FPGA's one table is the longest leg. |
| [Rev A against this board](img/t1_latency_legs.png) | What was changed to get from 20 to 25 ns down to about 9. |

**For radio astronomers: two stations, one time**

| show | to say |
|---|---|
| [Two dishes, one star](anim/fringe.mp4) | The need: at 5.8 GHz one picosecond between the dishes turns the fringe by 2°. |
| [Two clocks, an unknown delay](anim/twoway.mp4) | A mark each way: half the difference is the clocks, half the sum is the path. |
| [The one assumption](anim/cancels.mp4) | The path may move as it likes. The card's own delays may not. |
| [Noise averages away](anim/average.mp4) | After a second the noise is gone. What is left is the fixed errors. |
| [Three rulers](anim/rulers.mp4) | GPS names the mark, the mark names the carrier's cycle, the phase gives the picoseconds. |
| [A clock with sharp edges is a comb of tones](anim/comb.mp4) | Phase calibration, as at a telescope: the 250 MHz clock's 21st and 23rd harmonics. |
| [The card times itself](anim/selfcal.mp4) | The tone takes the signal's own way, so the receiver's drift can be subtracted. |
| [The stations take turns](anim/turns.mp4) | One antenna and one carrier, so that both trips really are the same. |
| [Two imperfect clocks make one good one](anim/steer.mp4) | Quartz for the short run, the link for the long run. |
| [What sets the limit](img/t2_error_budget.png) | Calibration does, at 5 to 15 ps: an estimate, nothing is measured yet. |

**For anyone who builds electronics: what a fast board has to get right**

| show | to say |
|---|---|
| [Gain staging](anim/levels.mp4) | Between the noise and the ceiling: why there are two amplifiers and an attenuator. |
| [The first amplifier decides](anim/firstamp.mp4) | Why the first part after the antenna is the one to spend money on. |
| [Why every fast trace is 50 ohm](anim/line.mp4) | A trace is a road for a wave, and every change of width sends some of it back. |
| [A pad is wider than its trace](anim/relief.mp4) | The cure for a pad: a window in the ground under it. |
| [The wave leaves the cable](anim/launchwave.mp4) | The same thing at the antenna jack, as a 3D field solver sees it. |
| [A long wire is slow to fill](anim/fillwire.mp4) | Why the last board's edge was slow: a large resistor into a long wire. |
| [Too quick to stop](anim/overshoot.mp4) | The opposite fault, and why its cure must stay small. |
| [A peak of noise is a false message](anim/noise.mp4) | Why a link needs 32 dB, from the tail of one bell curve. |
| [Test the test](anim/planted.mp4) | A checking program is itself checked, with 2045 boards broken on purpose. |

## 1. A radio that answers in ten nanoseconds

[The tutorial](1_a_radio_that_answers_in_ten_nanoseconds.md)

**Why answer fast**

| | |
|---|---|
| 1. ▶ Proving where you are: a race against light<br>[![Proving where you are: a race against light](anim/race.png)](anim/race.gif)<br>[MP4](anim/race.mp4) · [GIF](anim/race.gif) · [still](anim/race.png) | 2. Position verification is a race against light<br>[![Position verification is a race against light](img/t1_01_race.png)](img/t1_01_race.png)<br>[PNG](img/t1_01_race.png) · [SVG](img/t1_01_race.svg) |
| 3. Ten nanoseconds of electronics leaves 3 m of doubt, at any distance<br>[![Ten nanoseconds of electronics leaves 3 m of doubt, at any distance](img/t1_position_slack.png)](img/t1_position_slack.png)<br>[PNG](img/t1_position_slack.png) · [SVG](img/t1_position_slack.svg) | 4. ▶ The quantum version: one challenge is a photon<br>[![The quantum version: one challenge is a photon](anim/qpv.png)](anim/qpv.gif)<br>[MP4](anim/qpv.mp4) · [GIF](anim/qpv.gif) · [still](anim/qpv.png) |
| 5. The radio is two short legs of the prover's loop<br>[![The radio is two short legs of the prover's loop](img/t1_02_station.png)](img/t1_02_station.png)<br>[PNG](img/t1_02_station.png) · [SVG](img/t1_02_station.svg) |  |

**How a radio carries a message**

| | |
|---|---|
| 6. ▶ One wave, two numbers: I and Q<br>[![One wave, two numbers: I and Q](anim/iq.png)](anim/iq.gif)<br>[MP4](anim/iq.mp4) · [GIF](anim/iq.gif) · [still](anim/iq.png) | 7. ▶ Eight wires set the wave<br>[![Eight wires set the wave](anim/modulate.png)](anim/modulate.gif)<br>[MP4](anim/modulate.mp4) · [GIF](anim/modulate.gif) · [still](anim/modulate.png) |
| 8. A message is one step on the I/Q plane<br>[![A message is one step on the I/Q plane](img/t1_04_grid.png)](img/t1_04_grid.png)<br>[PNG](img/t1_04_grid.png) · [SVG](img/t1_04_grid.svg) | 9. ▶ A message is six metres of the wave<br>[![A message is six metres of the wave](anim/air.png)](anim/air.gif)<br>[MP4](anim/air.mp4) · [GIF](anim/air.gif) · [still](anim/air.png) |
| 10. ▶ The receiver multiplies by its own carrier<br>[![The receiver multiplies by its own carrier](anim/demodulate.png)](anim/demodulate.gif)<br>[MP4](anim/demodulate.mp4) · [GIF](anim/demodulate.gif) · [still](anim/demodulate.png) | 11. ▶ 5.8 GHz from a 25 MHz crystal<br>[![5.8 GHz from a 25 MHz crystal](anim/pll.png)](anim/pll.gif)<br>[MP4](anim/pll.mp4) · [GIF](anim/pll.gif) · [still](anim/pll.png) |
| 12. ▶ Lock: stop the picture turning<br>[![Lock: stop the picture turning](anim/lock.png)](anim/lock.gif)<br>[MP4](anim/lock.mp4) · [GIF](anim/lock.gif) · [still](anim/lock.png) | 13. Idling on the carrier leaves one place to lock<br>[![Idling on the carrier leaves one place to lock](img/t1_06_lock.png)](img/t1_06_lock.png)<br>[PNG](img/t1_06_lock.png) · [SVG](img/t1_06_lock.svg) |

**Deciding without a clock**

| | |
|---|---|
| 14. ▶ The pattern of comparators is the message<br>[![The pattern of comparators is the message](anim/windows.png)](anim/windows.gif)<br>[MP4](anim/windows.mp4) · [GIF](anim/windows.gif) · [still](anim/windows.png) | 15. ▶ How an eye diagram is made, and what closes it<br>[![How an eye diagram is made, and what closes it](anim/eye.png)](anim/eye.gif)<br>[MP4](anim/eye.mp4) · [GIF](anim/eye.gif) · [still](anim/eye.png) |
| 16. On the way out each threshold is crossed once, at 4.4 ns<br>[![On the way out each threshold is crossed once, at 4.4 ns](img/t1_eye.png)](img/t1_eye.png)<br>[PNG](img/t1_eye.png) · [SVG](img/t1_eye.svg) | 17. ▶ When the pattern on the way looks like a message<br>[![When the pattern on the way looks like a message](anim/settle.png)](anim/settle.gif)<br>[MP4](anim/settle.mp4) · [GIF](anim/settle.gif) · [still](anim/settle.png) |
| 18. ▶ A sampler waits for its clock; a comparator does not<br>[![A sampler waits for its clock; a comparator does not](anim/clockless.png)](anim/clockless.gif)<br>[MP4](anim/clockless.mp4) · [GIF](anim/clockless.gif) · [still](anim/clockless.png) | 19. No clock in the answer's path<br>[![No clock in the answer's path](img/t1_03_clockless.png)](img/t1_03_clockless.png)<br>[PNG](img/t1_03_clockless.png) · [SVG](img/t1_03_clockless.svg) |
| 20. ▶ Inside the FPGA: a table, not a program<br>[![Inside the FPGA: a table, not a program](anim/table.png)](anim/table.gif)<br>[MP4](anim/table.mp4) · [GIF](anim/table.gif) · [still](anim/table.png) |  |

**This board**

| | |
|---|---|
| 21. ▶ One message through the card: wave, bits, wave<br>[![One message through the card: wave, bits, wave](anim/through.png)](anim/through.gif)<br>[MP4](anim/through.mp4) · [GIF](anim/through.gif) · [still](anim/through.png) | 22. ▶ Nine nanoseconds, leg by leg<br>[![Nine nanoseconds, leg by leg](anim/turnaround.png)](anim/turnaround.gif)<br>[MP4](anim/turnaround.mp4) · [GIF](anim/turnaround.gif) · [still](anim/turnaround.png) |
| 23. Every fast signal goes straight to the FPGA's pins<br>[![Every fast signal goes straight to the FPGA's pins](img/t1_05_card.png)](img/t1_05_card.png)<br>[PNG](img/t1_05_card.png) · [SVG](img/t1_05_card.svg) | 24. The signal crosses the board once each way<br>[![The signal crosses the board once each way](img/t1_07_board.png)](img/t1_07_board.png)<br>[PNG](img/t1_07_board.png) · [SVG](img/t1_07_board.svg) |
| 25. 1.8 ns of the answer is copper, laid before all else<br>[![1.8 ns of the answer is copper, laid before all else](img/t1_09_copper.png)](img/t1_09_copper.png)<br>[PNG](img/t1_09_copper.png) · [SVG](img/t1_09_copper.svg) | 26. Rev A took 20 to 25 ns; this board should take about 9<br>[![Rev A took 20 to 25 ns; this board should take about 9](img/t1_latency_legs.png)](img/t1_latency_legs.png)<br>[PNG](img/t1_latency_legs.png) · [SVG](img/t1_latency_legs.svg) |
| 27. ▶ Why 32 dB: a peak of noise is a false message<br>[![Why 32 dB: a peak of noise is a false message](anim/noise.png)](anim/noise.gif)<br>[MP4](anim/noise.mp4) · [GIF](anim/noise.gif) · [still](anim/noise.png) | 28. The noise allows 1 of 8 from 32 dB, 1 of 24 from 36 dB<br>[![The noise allows 1 of 8 from 32 dB, 1 of 24 from 36 dB](img/t1_snr_needed.png)](img/t1_snr_needed.png)<br>[PNG](img/t1_snr_needed.png) · [SVG](img/t1_snr_needed.svg) |
| 29. ▶ Follow the power: one part in 60 billion is enough<br>[![Follow the power: one part in 60 billion is enough](anim/budget.png)](anim/budget.gif)<br>[MP4](anim/budget.mp4) · [GIF](anim/budget.gif) · [still](anim/budget.png) | 30. Two small dishes carry the 3 x 3 grid for 2 km<br>[![Two small dishes carry the 3 x 3 grid for 2 km](img/t1_08_range.png)](img/t1_08_range.png)<br>[PNG](img/t1_08_range.png) · [SVG](img/t1_08_range.svg) |
| 31. Decided in 4.2 to 4.8 ns, noise and all<br>[![Decided in 4.2 to 4.8 ns, noise and all](img/t1_decision_time.png)](img/t1_decision_time.png)<br>[PNG](img/t1_decision_time.png) · [SVG](img/t1_decision_time.svg) | 32. Every window must be set by its own comparator<br>[![Every window must be set by its own comparator](img/t1_window_tolerance.png)](img/t1_window_tolerance.png)<br>[PNG](img/t1_window_tolerance.png) · [SVG](img/t1_window_tolerance.svg) |
| 33. The five transmit levels land within 4 % of a step<br>[![The five transmit levels land within 4 % of a step](img/t1_tx_levels.png)](img/t1_tx_levels.png)<br>[PNG](img/t1_tx_levels.png) · [SVG](img/t1_tx_levels.svg) |  |

## 2. Sharing time across the link

[The tutorial](2_sharing_time_across_the_link.md)

**Why stations share time**

| | |
|---|---|
| 1. ▶ Two dishes, one star: why astronomers share time<br>[![Two dishes, one star: why astronomers share time](anim/fringe.png)](anim/fringe.gif)<br>[MP4](anim/fringe.mp4) · [GIF](anim/fringe.gif) · [still](anim/fringe.png) |  |

**The method**

| | |
|---|---|
| 2. ▶ Two clocks compared through an unknown delay<br>[![Two clocks compared through an unknown delay](anim/twoway.png)](anim/twoway.gif)<br>[MP4](anim/twoway.mp4) · [GIF](anim/twoway.gif) · [still](anim/twoway.png) | 3. Send a mark each way, and the path between drops out<br>[![Send a mark each way, and the path between drops out](img/t2_01_twoway.png)](img/t2_01_twoway.png)<br>[PNG](img/t2_01_twoway.png) · [SVG](img/t2_01_twoway.svg) |
| 4. ▶ Three rulers: each tells the next which tick<br>[![Three rulers: each tells the next which tick](anim/rulers.png)](anim/rulers.gif)<br>[MP4](anim/rulers.mp4) · [GIF](anim/rulers.gif) · [still](anim/rulers.png) | 5. Three rulers: each tells the next which tick<br>[![Three rulers: each tells the next which tick](img/t2_02_rulers.png)](img/t2_02_rulers.png)<br>[PNG](img/t2_02_rulers.png) · [SVG](img/t2_02_rulers.svg) |
| 6. ▶ Noise averages away; a fixed error does not<br>[![Noise averages away; a fixed error does not](anim/average.png)](anim/average.gif)<br>[MP4](anim/average.mp4) · [GIF](anim/average.gif) · [still](anim/average.png) | 7. Noise averages away in milliseconds; drift does not<br>[![Noise averages away in milliseconds; drift does not](img/t2_precision_vs_averaging.png)](img/t2_precision_vs_averaging.png)<br>[PNG](img/t2_precision_vs_averaging.png) · [SVG](img/t2_precision_vs_averaging.svg) |
| 8. ▶ The one assumption: both trips take equally long<br>[![The one assumption: both trips take equally long](anim/cancels.png)](anim/cancels.gif)<br>[MP4](anim/cancels.mp4) · [GIF](anim/cancels.gif) · [still](anim/cancels.png) | 9. The air cancels; each card's own two delays do not<br>[![The air cancels; each card's own two delays do not](img/t2_04_stays.png)](img/t2_04_stays.png)<br>[PNG](img/t2_04_stays.png) · [SVG](img/t2_04_stays.svg) |

**How this board implements it**

| | |
|---|---|
| 10. One clean oscillator is the station's time<br>[![One clean oscillator is the station's time](img/t2_03_clock_tree.png)](img/t2_03_clock_tree.png)<br>[PNG](img/t2_03_clock_tree.png) · [SVG](img/t2_03_clock_tree.svg) | 11. ▶ Two imperfect clocks make one good one<br>[![Two imperfect clocks make one good one](anim/steer.png)](anim/steer.gif)<br>[MP4](anim/steer.mp4) · [GIF](anim/steer.gif) · [still](anim/steer.png) |
| 12. Quartz for the short run, the link for the long run<br>[![Quartz for the short run, the link for the long run](img/t2_station_clock.png)](img/t2_station_clock.png)<br>[PNG](img/t2_station_clock.png) · [SVG](img/t2_station_clock.svg) | 13. ▶ Timing an edge finer than the clock ticks<br>[![Timing an edge finer than the clock ticks](anim/stamper.png)](anim/stamper.gif)<br>[MP4](anim/stamper.mp4) · [GIF](anim/stamper.gif) · [still](anim/stamper.png) |
| 14. The FPGA stamps an edge to 5 ps rms<br>[![The FPGA stamps an edge to 5 ps rms](img/t2_06_stamper.png)](img/t2_06_stamper.png)<br>[PNG](img/t2_06_stamper.png) · [SVG](img/t2_06_stamper.svg) | 15. ▶ The card times itself: a known tone down the same path<br>[![The card times itself: a known tone down the same path](anim/selfcal.png)](anim/selfcal.gif)<br>[MP4](anim/selfcal.mp4) · [GIF](anim/selfcal.gif) · [still](anim/selfcal.png) |
| 16. The card times its own receiver and transmitter<br>[![The card times its own receiver and transmitter](img/t2_05_selfcal.png)](img/t2_05_selfcal.png)<br>[PNG](img/t2_05_selfcal.png) · [SVG](img/t2_05_selfcal.svg) | 17. ▶ A clock with sharp edges is a comb of tones<br>[![A clock with sharp edges is a comb of tones](anim/comb.png)](anim/comb.gif)<br>[MP4](anim/comb.mp4) · [GIF](anim/comb.gif) · [still](anim/comb.png) |
| 18. Two lines of the 250 MHz clock land on the two carriers<br>[![Two lines of the 250 MHz clock land on the two carriers](img/t2_tone_comb.png)](img/t2_tone_comb.png)<br>[PNG](img/t2_tone_comb.png) · [SVG](img/t2_tone_comb.svg) | 19. ▶ One antenna, one carrier: the stations take turns<br>[![One antenna, one carrier: the stations take turns](anim/turns.png)](anim/turns.gif)<br>[MP4](anim/turns.mp4) · [GIF](anim/turns.gif) · [still](anim/turns.png) |
| 20. Taking turns costs one flight time per turn<br>[![Taking turns costs one flight time per turn](img/t2_tdd_slots.png)](img/t2_tdd_slots.png)<br>[PNG](img/t2_tdd_slots.png) · [SVG](img/t2_tdd_slots.svg) | 21. With one antenna and one carrier, calibration sets the limit<br>[![With one antenna and one carrier, calibration sets the limit](img/t2_error_budget.png)](img/t2_error_budget.png)<br>[PNG](img/t2_error_budget.png) · [SVG](img/t2_error_budget.svg) |
| 22. On paper, level with the best radio links<br>[![On paper, level with the best radio links](img/t2_state_of_art.png)](img/t2_state_of_art.png)<br>[PNG](img/t2_state_of_art.png) · [SVG](img/t2_state_of_art.svg) |  |

## 3. From concept to copper

[The tutorial](3_from_concept_to_copper.md)

**How the design was checked**

| | |
|---|---|
| 1. Six models, each catching what the last could not<br>[![Six models, each catching what the last could not](img/t3_01_ladder.png)](img/t3_01_ladder.png)<br>[PNG](img/t3_01_ladder.png) · [SVG](img/t3_01_ladder.svg) | 2. The board is generated, not drawn<br>[![The board is generated, not drawn](img/t3_03_pipeline.png)](img/t3_03_pipeline.png)<br>[PNG](img/t3_03_pipeline.png) · [SVG](img/t3_03_pipeline.svg) |
| 3. ▶ Gain staging: between the noise and the ceiling<br>[![Gain staging: between the noise and the ceiling](anim/levels.png)](anim/levels.gif)<br>[MP4](anim/levels.mp4) · [GIF](anim/levels.gif) · [still](anim/levels.png) | 4. The receiver works over 54 dB of input level<br>[![The receiver works over 54 dB of input level](img/t3_rx_levels.png)](img/t3_rx_levels.png)<br>[PNG](img/t3_rx_levels.png) · [SVG](img/t3_rx_levels.svg) |
| 5. ▶ Noise: the first amplifier decides<br>[![Noise: the first amplifier decides](anim/firstamp.png)](anim/firstamp.gif)<br>[MP4](anim/firstamp.mp4) · [GIF](anim/firstamp.gif) · [still](anim/firstamp.png) | 6. 3 dB of noise figure holds up to 8 dB of attenuation<br>[![3 dB of noise figure holds up to 8 dB of attenuation](img/t3_noise_figure.png)](img/t3_noise_figure.png)<br>[PNG](img/t3_noise_figure.png) · [SVG](img/t3_noise_figure.svg) |
| 7. ▶ Test the test: break the board on purpose<br>[![Test the test: break the board on purpose](anim/planted.png)](anim/planted.gif)<br>[MP4](anim/planted.mp4) · [GIF](anim/planted.gif) · [still](anim/planted.png) | 8. A wrong board is caught in seven cases of ten<br>[![A wrong board is caught in seven cases of ten](img/t3_02_faults.png)](img/t3_02_faults.png)<br>[PNG](img/t3_02_faults.png) · [SVG](img/t3_02_faults.svg) |
| 9. ▶ A long wire is slow to fill<br>[![A long wire is slow to fill](anim/fillwire.png)](anim/fillwire.gif)<br>[MP4](anim/fillwire.mp4) · [GIF](anim/fillwire.gif) · [still](anim/fillwire.png) | 10. The last board's wiring explains its slow edge<br>[![The last board's wiring explains its slow edge](img/t3_08_edge.png)](img/t3_08_edge.png)<br>[PNG](img/t3_08_edge.png) · [SVG](img/t3_08_edge.svg) |
| 11. ▶ Too quick to stop: why an amplifier overshoots<br>[![Too quick to stop: why an amplifier overshoots](anim/overshoot.png)](anim/overshoot.gif)<br>[MP4](anim/overshoot.mp4) · [GIF](anim/overshoot.gif) · [still](anim/overshoot.png) | 12. ▶ Why every fast trace is 50 ohm<br>[![Why every fast trace is 50 ohm](anim/line.png)](anim/line.gif)<br>[MP4](anim/line.mp4) · [GIF](anim/line.gif) · [still](anim/line.png) |
| 13. ▶ A pad is wider than its trace: open the plane under it<br>[![A pad is wider than its trace: open the plane under it](anim/relief.png)](anim/relief.gif)<br>[MP4](anim/relief.mp4) · [GIF](anim/relief.gif) · [still](anim/relief.png) | 14. As laid, both chains keep their gain across the band<br>[![As laid, both chains keep their gain across the band](img/t3_05_chains.png)](img/t3_05_chains.png)<br>[PNG](img/t3_05_chains.png) · [SVG](img/t3_05_chains.svg) |
| 15. An end launch reflects 1/800 of the power, not half<br>[![An end launch reflects 1/800 of the power, not half](img/t3_04_launch.png)](img/t3_04_launch.png)<br>[PNG](img/t3_04_launch.png) · [SVG](img/t3_04_launch.svg) | 16. ▶ The wave leaves the cable and takes to the board<br>[![The wave leaves the cable and takes to the board](anim/launchwave.png)](anim/launchwave.gif)<br>[MP4](anim/launchwave.mp4) · [GIF](anim/launchwave.gif) · [still](anim/launchwave.png) |
| 17. Where the wave leaves the cable and takes to the board<br>[![Where the wave leaves the cable and takes to the board](img/t3_07_field.png)](img/t3_07_field.png)<br>[PNG](img/t3_07_field.png) · [SVG](img/t3_07_field.svg) | 18. The fan must blow across the card, not along it<br>[![The fan must blow across the card, not along it](img/t3_06_heat.png)](img/t3_06_heat.png)<br>[PNG](img/t3_06_heat.png) · [SVG](img/t3_06_heat.svg) |
