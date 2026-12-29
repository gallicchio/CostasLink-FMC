# The pictures, in the order of a talk

Fifty-six animations and forty-two slides in three walk-throughs. An animation (marked ▶) teaches one idea in 19 to
60 seconds and loops; it is an MP4 (1920 x 1080) for a slide, a GIF that plays by itself on a web page, and a PNG
still. A slide is a PNG (2560 x 1440) and an SVG for print. All are 16:9, with nothing smaller than 14 pt on a full
slide. The tag at a picture's top right says what it is: **concept** (a drawing of an idea), **design**,
**computed**, **estimated**, **simulated** or **measured**. No rev C board exists; what is measured was measured on
the predecessor, on a bare FPGA board or on the lab's two dishes.

Every picture is drawn by a script from the numbers in this repository, in one style
([`docs/figstyle.py`](../figstyle.py)): to change one, change its script and run it.

| the tutorial | the pictures' scripts |
|---|---|
| [1. A radio that answers in twelve nanoseconds](1_a_radio_that_answers_in_twelve_nanoseconds.md) | [`anims.py`](anims.py), [`figs_method.py`](figs_method.py), [`figs_board.py`](figs_board.py), [`sim/concept/figures.py`](../../sim/concept/figures.py), [`sim/circuit/figures.py`](../../sim/circuit/figures.py) |
| [2. Sharing time across the link](2_sharing_time_across_the_link.md) | [`anims.py`](anims.py), [`figs_method.py`](figs_method.py), [`figs_board.py`](figs_board.py), [`sim/twtt/revc/figures.py`](../../sim/twtt/revc/figures.py) |
| [3. From concept to copper](3_from_concept_to_copper.md) | [`figs_board.py`](figs_board.py), [`sim/circuit/figures.py`](../../sim/circuit/figures.py) |

    ~/.local/micromamba/envs/em/bin/python docs/tutorials/anims.py                   # all the animations
    ~/.local/micromamba/envs/em/bin/python docs/tutorials/anims.py iq --frames 2,6   # two stills of one, to look at
    ~/.local/micromamba/envs/em/bin/python docs/tutorials/figs_method.py             # all of its slides
    ~/.local/micromamba/envs/em/bin/python docs/tutorials/figs_board.py t1_07_board  # one slide
    python3 docs/tutorials/gallery.py                                                # this page's tables, from the tutorials
    python3 docs/tutorials/check_numbers.py                                          # do the texts still say what the simulations gave?

**The schematic is made to be shown too:** a [block diagram](../images/schematic/01_block_diagram.png) that follows the signal, and a page for each
of its blocks, with boxes that say what each part does (yellow), why it is done this way (blue), the level at a node (green) and a limit (red). Each page is a
picture 3200 points wide in [`docs/images/schematic/`](../images/schematic/), and all are in [one PDF](../images/CostasLink-FMC_schematic.pdf) to zoom into. For a
first look at the board: the [receiver](../images/schematic/02_rx.png), the [transmitter](../images/schematic/04_tx.png) and the
[clocks](../images/schematic/05_clocks.png).

## Three short routes

Thirteen to twenty-one pictures each. The films alone run for six to twelve minutes; with talk, plan twenty to thirty, and leave out what your
listeners know. The links go to the films; the words are what each is there to say.

**To show one from a laptop:** clone this repository and open `docs/tutorials/talk.html` in a browser. It plays these three routes, or a whole
tutorial, one picture at a time and full screen, with the arrow keys or a presenter's remote; `N` shows the words. It needs no network.
For afterwards: [questions a listener may ask](questions.md), answered in a few lines each.

**For people who work with quantum optics: why and how a radio answers in twelve nanoseconds**

| show | to say |
|---|---|
| [Proving where you are](anim/race.mp4) | The whole reason for speed: every nanosecond of electronics is 30 cm of doubt. |
| [The quantum version](anim/qpv.mp4) | One challenge is a photon whose state nobody can copy unread. The other comes by radio, over a link like this one. |
| [Two impostors and a photon](anim/impostors.mp4) | With ordinary messages a pair of impostors would win. With a photon the best they can do is wrong one time in seven. |
| [One message, five forms](anim/forms.mp4) | The whole idea of a radio link in half a minute: bits, a point, a wave, a point, a pattern. |
| [One wave, two numbers](anim/iq.mp4) | A carrier has a height and a phase: two numbers, I and Q, and so a place on a plane. |
| [A message is six metres of the wave](anim/air.mp4) | A message is a step to another place on that plane, 20 ns long. The answer is on its way before the message has all arrived. |
| [How a dish makes a beam](anim/beam.mp4) | The one part everybody knows by sight: a mirror whose shape makes all parts of the wave agree. |
| [The receiver multiplies by its own carrier](anim/demodulate.mp4) | Averaging the wave times a copy of the carrier gives I and Q back. |
| [The pattern of comparators is the message](anim/windows.mp4) | Comparators cut the plane into windows. Their pattern of ones and zeros is the message. |
| [How many photons is that?](anim/photons.mp4) | The same plane as in a quantum optics lab, with 2000 photons of noise in place of one: why the photon is light and this message is radio. |
| [A sampler waits for its clock](anim/clockless.mp4) | The one unusual choice: nothing on the path waits for a clock. |
| [One message through the card](anim/through.mp4) | Wave, voltage, bit, bit, wave: the same ideas in this card's own numbers. |
| [The same message, twice](anim/echo.mp4) | What the air adds: a copy by a longer way looks like a new message. Silence after each answer cures it. |
| [A dish has an echo of its own](anim/inside.mp4) | Two real dishes, measured: 1.6 ns to get through one, and a small part of the wave goes some of the way twice. |
| [How to hear a whisper while you shout](anim/shout.mp4) | How a station listens beside its own transmitter, and why a filter always costs time. |
| [A wire hears its own echo](anim/wireecho.mp4) | A leg that nobody had written down, measured with nothing but the chip at its end: 3 ns, there and back. |
| [Twelve nanoseconds, leg by leg](anim/turnaround.mp4) | Where the time goes. The FPGA's one table is the longest leg; the wires on both boards together are longer. |
| [How to time twelve nanoseconds](anim/ownring.mp4) | How anyone can check it: the card's answer goes back into its own ear, made weak, and a slow counter does the rest. |
| [The last board against this one](img/t1_latency_legs.png) | What was changed to get from 20 to 25 ns down to about 12. |

**For radio astronomers: two stations, one time**

| show | to say |
|---|---|
| [Two dishes, one star](anim/fringe.mp4) | The need: at 5.8 GHz one picosecond between the dishes turns the fringe by 2°. |
| [How many photons is that?](anim/photons.mp4) | A bright quasar is half a photon among ninety: why telescopes average, and why two of them need clocks that hold still. |
| [Two clocks, an unknown delay](anim/twoway.mp4) | A mark each way: half the difference is the clocks, half the sum is the path. |
| [The one assumption](anim/cancels.mp4) | The path may move as it likes. The card's own delays may not. |
| [Noise averages away](anim/average.mp4) | After a second the noise is gone. What is left is the fixed errors. |
| [Three rulers](anim/rulers.mp4) | GPS names the mark, the mark names the carrier's cycle, the phase gives the picoseconds. |
| [From a phase to a time](anim/phase.mp4) | How an angle on the I/Q plane is a time: 72° of a 190 ps cycle is 38 ps. |
| [A clock with sharp edges is a comb of tones](anim/comb.mp4) | Phase calibration, as at a telescope: the 250 MHz clock's 21st and 23rd harmonics. |
| [The card times itself](anim/selfcal.mp4) | The tone takes the signal's own way, so the receiver's drift can be subtracted. |
| [Smaller than the smallest step](anim/dither.mp4) | How that faint tone is read with coarse steps: the reason why one or two bits are enough for a telescope. |
| [The stations take turns](anim/turns.mp4) | One antenna and one carrier, so that both trips really are the same. |
| [Two imperfect clocks make one good one](anim/steer.mp4) | Quartz for the short run, the link for the long run. |
| [What sets the limit](img/t2_error_budget.png) | Calibration does, at 5 to 15 ps: an estimate, nothing is measured yet. |

**For anyone who builds electronics: what a fast board has to get right**

| show | to say |
|---|---|
| [Eight sheets of copper, one board](anim/sheets.mp4) | What a circuit board is, on this one's real copper, and the way of a message through its layers. |
| [Gain staging](anim/levels.mp4) | Between the noise and the ceiling: why there are two amplifiers and an attenuator. |
| [How a circuit multiplies](anim/flip.mp4) | The heart of most radios: a switch that swaps two wires in time with the carrier. Here it is four transistors. |
| [Real parts bend the grid](anim/bent.mp4) | Leak, lean, squeeze and tremble: what the parts take before any noise arrives, and what gives it back. |
| [The first amplifier decides](anim/firstamp.mp4) | Why the first part after the antenna is the one to spend money on. |
| [When is a wire a line?](anim/wireline.mp4) | When the edge is shorter than the time there and back, a wire is a road for a wave. |
| [A wire hears its own echo](anim/wireecho.mp4) | How long is a wire that no probe can reach? Drive one end and wait. |
| [Why every fast trace is 50 ohm](anim/line.mp4) | A trace is a road for a wave, and every change of width sends some of it back. |
| [A pad is wider than its trace](anim/relief.mp4) | The cure for a pad: a window in the ground under it. |
| [One reflection can cancel another](anim/cancel.mp4) | A match: a second echo, as tall and half a cycle late, makes the first one vanish. The antenna jack's went from 10 % to 2 %. |
| [The wave leaves the cable](anim/launchwave.mp4) | The same thing at the antenna jack, as a 3D field solver sees it. |
| [A long wire is slow to fill](anim/fillwire.mp4) | Why the last board's edge was slow: a large resistor into a long wire. |
| [Too quick to stop](anim/overshoot.mp4) | The opposite fault, and why its cure must stay small. |
| [Two amplifiers, one supply](anim/howl.mp4) | Parts that are each sound can howl together, through a wire that nobody thought of as a path. |
| [What is a decibel?](anim/decibel.mp4) | Count the zeros: every “times” becomes a “plus”. Show it first to listeners who have not met it. |
| [A peak of noise is a false message](anim/noise.mp4) | Why a link needs 32 dB, from the tail of one bell curve. |
| [A quick edge is made of many tones](anim/tones.mp4) | Speed costs bandwidth: an edge of 1 ns fills hundreds of megahertz on both sides of the carrier. |
| [The price of speed](anim/window.mp4) | A quick edge needs a wide-open receiver, and that lets everybody else in. |
| [The wait keeps the wrong answer in](img/t1_10_chip.png) | Measured in a real FPGA: a wrong answer half a nanosecond long, and a chain of gates that keeps it in. |
| [A slow clock that sees a fast edge](anim/sampler.mp4) | How the FPGA drew that picture of itself, with a clock of 4 ns. |
| [Test the test](anim/planted.mp4) | A checking program is itself checked, with 2046 boards broken on purpose. |

## 1. A radio that answers in twelve nanoseconds

[The tutorial](1_a_radio_that_answers_in_twelve_nanoseconds.md)

**Why answer fast**

| | |
|---|---|
| 1. ▶ Proving where you are: a race against light<br>[![Proving where you are: a race against light](anim/race.png)](anim/race.gif)<br>[MP4](anim/race.mp4) · [GIF](anim/race.gif) · [still](anim/race.png) | 2. Position verification is a race against light<br>[![Position verification is a race against light](img/t1_01_race.png)](img/t1_01_race.png)<br>[PNG](img/t1_01_race.png) · [SVG](img/t1_01_race.svg) |
| 3. Twelve nanoseconds of electronics leaves 3.6 m of doubt, at any distance<br>[![Twelve nanoseconds of electronics leaves 3.6 m of doubt, at any distance](img/t1_position_slack.png)](img/t1_position_slack.png)<br>[PNG](img/t1_position_slack.png) · [SVG](img/t1_position_slack.svg) | 4. ▶ The quantum version: one challenge is a photon<br>[![The quantum version: one challenge is a photon](anim/qpv.png)](anim/qpv.gif)<br>[MP4](anim/qpv.mp4) · [GIF](anim/qpv.gif) · [still](anim/qpv.png) |
| 5. ▶ Two impostors can cheat a race, but not copy a photon<br>[![Two impostors can cheat a race, but not copy a photon](anim/impostors.png)](anim/impostors.gif)<br>[MP4](anim/impostors.mp4) · [GIF](anim/impostors.gif) · [still](anim/impostors.png) | 6. The radio is two short legs of the prover's loop<br>[![The radio is two short legs of the prover's loop](img/t1_02_station.png)](img/t1_02_station.png)<br>[PNG](img/t1_02_station.png) · [SVG](img/t1_02_station.svg) |

**How a radio carries a message**

| | |
|---|---|
| 7. ▶ One message, five forms<br>[![One message, five forms](anim/forms.png)](anim/forms.gif)<br>[MP4](anim/forms.mp4) · [GIF](anim/forms.gif) · [still](anim/forms.png) | 8. The whole way: a message in, the answer out<br>[![The whole way: a message in, the answer out](img/t1_00_map.png)](img/t1_00_map.png)<br>[PNG](img/t1_00_map.png) · [SVG](img/t1_00_map.svg) |
| 9. ▶ One wave, two numbers: I and Q<br>[![One wave, two numbers: I and Q](anim/iq.png)](anim/iq.gif)<br>[MP4](anim/iq.mp4) · [GIF](anim/iq.gif) · [still](anim/iq.png) | 10. ▶ Eight wires set the wave<br>[![Eight wires set the wave](anim/modulate.png)](anim/modulate.gif)<br>[MP4](anim/modulate.mp4) · [GIF](anim/modulate.gif) · [still](anim/modulate.png) |
| 11. A message is one step on the I/Q plane<br>[![A message is one step on the I/Q plane](img/t1_04_grid.png)](img/t1_04_grid.png)<br>[PNG](img/t1_04_grid.png) · [SVG](img/t1_04_grid.svg) | 12. ▶ A message is six metres of the wave<br>[![A message is six metres of the wave](anim/air.png)](anim/air.gif)<br>[MP4](anim/air.mp4) · [GIF](anim/air.gif) · [still](anim/air.png) |
| 13. ▶ How a dish makes a beam<br>[![How a dish makes a beam](anim/beam.png)](anim/beam.gif)<br>[MP4](anim/beam.mp4) · [GIF](anim/beam.gif) · [still](anim/beam.png) | 14. ▶ The receiver multiplies by its own carrier<br>[![The receiver multiplies by its own carrier](anim/demodulate.png)](anim/demodulate.gif)<br>[MP4](anim/demodulate.mp4) · [GIF](anim/demodulate.gif) · [still](anim/demodulate.png) |
| 15. ▶ How a circuit multiplies: a switch that swaps two wires<br>[![How a circuit multiplies: a switch that swaps two wires](anim/flip.png)](anim/flip.gif)<br>[MP4](anim/flip.mp4) · [GIF](anim/flip.gif) · [still](anim/flip.png) | 16. ▶ 5.8 GHz from a 25 MHz crystal<br>[![5.8 GHz from a 25 MHz crystal](anim/pll.png)](anim/pll.gif)<br>[MP4](anim/pll.mp4) · [GIF](anim/pll.gif) · [still](anim/pll.png) |
| 17. ▶ Lock: stop the picture turning<br>[![Lock: stop the picture turning](anim/lock.png)](anim/lock.gif)<br>[MP4](anim/lock.mp4) · [GIF](anim/lock.gif) · [still](anim/lock.png) | 18. Idling on the carrier leaves one place to lock<br>[![Idling on the carrier leaves one place to lock](img/t1_06_lock.png)](img/t1_06_lock.png)<br>[PNG](img/t1_06_lock.png) · [SVG](img/t1_06_lock.svg) |

**Deciding without a clock**

| | |
|---|---|
| 19. ▶ The pattern of comparators is the message<br>[![The pattern of comparators is the message](anim/windows.png)](anim/windows.gif)<br>[MP4](anim/windows.mp4) · [GIF](anim/windows.gif) · [still](anim/windows.png) | 20. ▶ How an eye diagram is made, and what closes it<br>[![How an eye diagram is made, and what closes it](anim/eye.png)](anim/eye.gif)<br>[MP4](anim/eye.mp4) · [GIF](anim/eye.gif) · [still](anim/eye.png) |
| 21. On the way out each threshold is crossed once, at 4.4 ns<br>[![On the way out each threshold is crossed once, at 4.4 ns](img/t1_eye.png)](img/t1_eye.png)<br>[PNG](img/t1_eye.png) · [SVG](img/t1_eye.svg) | 22. ▶ When the pattern on the way looks like a message<br>[![When the pattern on the way looks like a message](anim/settle.png)](anim/settle.gif)<br>[MP4](anim/settle.mp4) · [GIF](anim/settle.gif) · [still](anim/settle.png) |
| 23. The wait keeps the wrong answer in<br>[![The wait keeps the wrong answer in](img/t1_10_chip.png)](img/t1_10_chip.png)<br>[PNG](img/t1_10_chip.png) · [SVG](img/t1_10_chip.svg) | 24. ▶ A sampler waits for its clock; a comparator does not<br>[![A sampler waits for its clock; a comparator does not](anim/clockless.png)](anim/clockless.gif)<br>[MP4](anim/clockless.mp4) · [GIF](anim/clockless.gif) · [still](anim/clockless.png) |
| 25. No clock in the answer's path<br>[![No clock in the answer's path](img/t1_03_clockless.png)](img/t1_03_clockless.png)<br>[PNG](img/t1_03_clockless.png) · [SVG](img/t1_03_clockless.svg) | 26. ▶ Inside the FPGA: a table, not a program<br>[![Inside the FPGA: a table, not a program](anim/table.png)](anim/table.gif)<br>[MP4](anim/table.mp4) · [GIF](anim/table.gif) · [still](anim/table.png) |
| 27. ▶ A wire hears its own echo<br>[![A wire hears its own echo](anim/wireecho.png)](anim/wireecho.gif)<br>[MP4](anim/wireecho.mp4) · [GIF](anim/wireecho.gif) · [still](anim/wireecho.png) | 28. A chain of gates is a clock-free timer<br>[![A chain of gates is a clock-free timer](img/t1_11_gates.png)](img/t1_11_gates.png)<br>[PNG](img/t1_11_gates.png) · [SVG](img/t1_11_gates.svg) |

**This board**

| | |
|---|---|
| 29. ▶ One message through the card: wave, bits, wave<br>[![One message through the card: wave, bits, wave](anim/through.png)](anim/through.gif)<br>[MP4](anim/through.mp4) · [GIF](anim/through.gif) · [still](anim/through.png) | 30. ▶ Twelve nanoseconds, leg by leg<br>[![Twelve nanoseconds, leg by leg](anim/turnaround.png)](anim/turnaround.gif)<br>[MP4](anim/turnaround.mp4) · [GIF](anim/turnaround.gif) · [still](anim/turnaround.png) |
| 31. ▶ How to time twelve nanoseconds<br>[![How to time twelve nanoseconds](anim/ownring.png)](anim/ownring.gif)<br>[MP4](anim/ownring.mp4) · [GIF](anim/ownring.gif) · [still](anim/ownring.png) | 32. Every fast signal goes straight to the FPGA's pins<br>[![Every fast signal goes straight to the FPGA's pins](img/t1_05_card.png)](img/t1_05_card.png)<br>[PNG](img/t1_05_card.png) · [SVG](img/t1_05_card.svg) |
| 33. The signal crosses the board once each way<br>[![The signal crosses the board once each way](img/t1_07_board.png)](img/t1_07_board.png)<br>[PNG](img/t1_07_board.png) · [SVG](img/t1_07_board.svg) | 34. This card's share of the copper: 1.8 ns, laid before all else<br>[![This card's share of the copper: 1.8 ns, laid before all else](img/t1_09_copper.png)](img/t1_09_copper.png)<br>[PNG](img/t1_09_copper.png) · [SVG](img/t1_09_copper.svg) |
| 35. The last board took 20 to 25 ns; this one should take 12<br>[![The last board took 20 to 25 ns; this one should take 12](img/t1_latency_legs.png)](img/t1_latency_legs.png)<br>[PNG](img/t1_latency_legs.png) · [SVG](img/t1_latency_legs.svg) | 36. ▶ Decibels: count the zeros<br>[![Decibels: count the zeros](anim/decibel.png)](anim/decibel.gif)<br>[MP4](anim/decibel.mp4) · [GIF](anim/decibel.gif) · [still](anim/decibel.png) |
| 37. ▶ Why 32 dB: a peak of noise is a false message<br>[![Why 32 dB: a peak of noise is a false message](anim/noise.png)](anim/noise.gif)<br>[MP4](anim/noise.mp4) · [GIF](anim/noise.gif) · [still](anim/noise.png) | 38. The noise allows 1 of 8 from 32 dB, 1 of 24 from 36 dB<br>[![The noise allows 1 of 8 from 32 dB, 1 of 24 from 36 dB](img/t1_snr_needed.png)](img/t1_snr_needed.png)<br>[PNG](img/t1_snr_needed.png) · [SVG](img/t1_snr_needed.svg) |
| 39. ▶ How many photons is that?<br>[![How many photons is that?](anim/photons.png)](anim/photons.gif)<br>[MP4](anim/photons.mp4) · [GIF](anim/photons.gif) · [still](anim/photons.png) | 40. ▶ Real parts bend the grid<br>[![Real parts bend the grid](anim/bent.png)](anim/bent.gif)<br>[MP4](anim/bent.mp4) · [GIF](anim/bent.gif) · [still](anim/bent.png) |
| 41. ▶ Follow the power: 100 mW leaves, 40 nW is plenty<br>[![Follow the power: 100 mW leaves, 40 nW is plenty](anim/budget.png)](anim/budget.gif)<br>[MP4](anim/budget.mp4) · [GIF](anim/budget.gif) · [still](anim/budget.png) | 42. Two small dishes carry the 3 x 3 grid for 1 to 2 km<br>[![Two small dishes carry the 3 x 3 grid for 1 to 2 km](img/t1_08_range.png)](img/t1_08_range.png)<br>[PNG](img/t1_08_range.png) · [SVG](img/t1_08_range.svg) |
| 43. ▶ The same message, twice<br>[![The same message, twice](anim/echo.png)](anim/echo.gif)<br>[MP4](anim/echo.mp4) · [GIF](anim/echo.gif) · [still](anim/echo.png) | 44. ▶ A dish has an echo of its own<br>[![A dish has an echo of its own](anim/inside.png)](anim/inside.gif)<br>[MP4](anim/inside.mp4) · [GIF](anim/inside.gif) · [still](anim/inside.png) |
| 45. ▶ A quick edge is made of many tones<br>[![A quick edge is made of many tones](anim/tones.png)](anim/tones.gif)<br>[MP4](anim/tones.mp4) · [GIF](anim/tones.gif) · [still](anim/tones.png) | 46. ▶ The price of speed: an open window<br>[![The price of speed: an open window](anim/window.png)](anim/window.gif)<br>[MP4](anim/window.mp4) · [GIF](anim/window.gif) · [still](anim/window.png) |
| 47. ▶ How to hear a whisper while you shout<br>[![How to hear a whisper while you shout](anim/shout.png)](anim/shout.gif)<br>[MP4](anim/shout.mp4) · [GIF](anim/shout.gif) · [still](anim/shout.png) | 48. Decided in 4.2 to 4.8 ns, noise and all<br>[![Decided in 4.2 to 4.8 ns, noise and all](img/t1_decision_time.png)](img/t1_decision_time.png)<br>[PNG](img/t1_decision_time.png) · [SVG](img/t1_decision_time.svg) |
| 49. Every window must be set by its own comparator<br>[![Every window must be set by its own comparator](img/t1_window_tolerance.png)](img/t1_window_tolerance.png)<br>[PNG](img/t1_window_tolerance.png) · [SVG](img/t1_window_tolerance.svg) | 50. The five transmit levels land within 4 % of a step<br>[![The five transmit levels land within 4 % of a step](img/t1_tx_levels.png)](img/t1_tx_levels.png)<br>[PNG](img/t1_tx_levels.png) · [SVG](img/t1_tx_levels.svg) |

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
| 6. ▶ From a phase to a time<br>[![From a phase to a time](anim/phase.png)](anim/phase.gif)<br>[MP4](anim/phase.mp4) · [GIF](anim/phase.gif) · [still](anim/phase.png) | 7. ▶ Noise averages away; a fixed error does not<br>[![Noise averages away; a fixed error does not](anim/average.png)](anim/average.gif)<br>[MP4](anim/average.mp4) · [GIF](anim/average.gif) · [still](anim/average.png) |
| 8. Noise averages away in milliseconds; drift does not<br>[![Noise averages away in milliseconds; drift does not](img/t2_precision_vs_averaging.png)](img/t2_precision_vs_averaging.png)<br>[PNG](img/t2_precision_vs_averaging.png) · [SVG](img/t2_precision_vs_averaging.svg) | 9. ▶ The one assumption: both trips take equally long<br>[![The one assumption: both trips take equally long](anim/cancels.png)](anim/cancels.gif)<br>[MP4](anim/cancels.mp4) · [GIF](anim/cancels.gif) · [still](anim/cancels.png) |
| 10. The air cancels; each card's own two delays do not<br>[![The air cancels; each card's own two delays do not](img/t2_04_stays.png)](img/t2_04_stays.png)<br>[PNG](img/t2_04_stays.png) · [SVG](img/t2_04_stays.svg) |  |

**How this board implements it**

| | |
|---|---|
| 11. One clean oscillator is the station's time<br>[![One clean oscillator is the station's time](img/t2_03_clock_tree.png)](img/t2_03_clock_tree.png)<br>[PNG](img/t2_03_clock_tree.png) · [SVG](img/t2_03_clock_tree.svg) | 12. ▶ Two imperfect clocks make one good one<br>[![Two imperfect clocks make one good one](anim/steer.png)](anim/steer.gif)<br>[MP4](anim/steer.mp4) · [GIF](anim/steer.gif) · [still](anim/steer.png) |
| 13. Quartz for the short run, the link for the long run<br>[![Quartz for the short run, the link for the long run](img/t2_station_clock.png)](img/t2_station_clock.png)<br>[PNG](img/t2_station_clock.png) · [SVG](img/t2_station_clock.svg) | 14. ▶ Timing an edge finer than the clock ticks<br>[![Timing an edge finer than the clock ticks](anim/stamper.png)](anim/stamper.gif)<br>[MP4](anim/stamper.mp4) · [GIF](anim/stamper.gif) · [still](anim/stamper.png) |
| 15. The FPGA stamps an edge to 5 ps rms<br>[![The FPGA stamps an edge to 5 ps rms](img/t2_06_stamper.png)](img/t2_06_stamper.png)<br>[PNG](img/t2_06_stamper.png) · [SVG](img/t2_06_stamper.svg) | 16. ▶ The card times itself: a known tone down the same path<br>[![The card times itself: a known tone down the same path](anim/selfcal.png)](anim/selfcal.gif)<br>[MP4](anim/selfcal.mp4) · [GIF](anim/selfcal.gif) · [still](anim/selfcal.png) |
| 17. The card times its own receiver and transmitter<br>[![The card times its own receiver and transmitter](img/t2_05_selfcal.png)](img/t2_05_selfcal.png)<br>[PNG](img/t2_05_selfcal.png) · [SVG](img/t2_05_selfcal.svg) | 18. ▶ A clock with sharp edges is a comb of tones<br>[![A clock with sharp edges is a comb of tones](anim/comb.png)](anim/comb.gif)<br>[MP4](anim/comb.mp4) · [GIF](anim/comb.gif) · [still](anim/comb.png) |
| 19. Two lines of the 250 MHz clock land on the two carriers<br>[![Two lines of the 250 MHz clock land on the two carriers](img/t2_tone_comb.png)](img/t2_tone_comb.png)<br>[PNG](img/t2_tone_comb.png) · [SVG](img/t2_tone_comb.svg) | 20. ▶ Measuring what is smaller than the smallest step<br>[![Measuring what is smaller than the smallest step](anim/dither.png)](anim/dither.gif)<br>[MP4](anim/dither.mp4) · [GIF](anim/dither.gif) · [still](anim/dither.png) |
| 21. ▶ A slow clock that sees a fast edge<br>[![A slow clock that sees a fast edge](anim/sampler.png)](anim/sampler.gif)<br>[MP4](anim/sampler.mp4) · [GIF](anim/sampler.gif) · [still](anim/sampler.png) | 22. ▶ One antenna, one carrier: the stations take turns<br>[![One antenna, one carrier: the stations take turns](anim/turns.png)](anim/turns.gif)<br>[MP4](anim/turns.mp4) · [GIF](anim/turns.gif) · [still](anim/turns.png) |
| 23. Taking turns costs one flight time per turn<br>[![Taking turns costs one flight time per turn](img/t2_tdd_slots.png)](img/t2_tdd_slots.png)<br>[PNG](img/t2_tdd_slots.png) · [SVG](img/t2_tdd_slots.svg) | 24. With one antenna and one carrier, calibration sets the limit<br>[![With one antenna and one carrier, calibration sets the limit](img/t2_error_budget.png)](img/t2_error_budget.png)<br>[PNG](img/t2_error_budget.png) · [SVG](img/t2_error_budget.svg) |
| 25. On paper, level with the best radio links<br>[![On paper, level with the best radio links](img/t2_state_of_art.png)](img/t2_state_of_art.png)<br>[PNG](img/t2_state_of_art.png) · [SVG](img/t2_state_of_art.svg) |  |

## 3. From concept to copper

[The tutorial](3_from_concept_to_copper.md)

**How the design was checked**

| | |
|---|---|
| 1. Where each lesson lives on the board<br>[![Where each lesson lives on the board](img/t3_00_board.png)](img/t3_00_board.png)<br>[PNG](img/t3_00_board.png) · [SVG](img/t3_00_board.svg) | 2. Six models, each catching what the last could not<br>[![Six models, each catching what the last could not](img/t3_01_ladder.png)](img/t3_01_ladder.png)<br>[PNG](img/t3_01_ladder.png) · [SVG](img/t3_01_ladder.svg) |
| 3. The board is generated, not drawn<br>[![The board is generated, not drawn](img/t3_03_pipeline.png)](img/t3_03_pipeline.png)<br>[PNG](img/t3_03_pipeline.png) · [SVG](img/t3_03_pipeline.svg) | 4. ▶ Eight sheets of copper, one board<br>[![Eight sheets of copper, one board](anim/sheets.png)](anim/sheets.gif)<br>[MP4](anim/sheets.mp4) · [GIF](anim/sheets.gif) · [still](anim/sheets.png) |
| 5. ▶ Gain staging: between the noise and the ceiling<br>[![Gain staging: between the noise and the ceiling](anim/levels.png)](anim/levels.gif)<br>[MP4](anim/levels.mp4) · [GIF](anim/levels.gif) · [still](anim/levels.png) | 6. The receiver works over 54 dB of input level<br>[![The receiver works over 54 dB of input level](img/t3_rx_levels.png)](img/t3_rx_levels.png)<br>[PNG](img/t3_rx_levels.png) · [SVG](img/t3_rx_levels.svg) |
| 7. ▶ Noise: the first amplifier decides<br>[![Noise: the first amplifier decides](anim/firstamp.png)](anim/firstamp.gif)<br>[MP4](anim/firstamp.mp4) · [GIF](anim/firstamp.gif) · [still](anim/firstamp.png) | 8. 3 dB of noise figure holds up to 10 dB of attenuation<br>[![3 dB of noise figure holds up to 10 dB of attenuation](img/t3_noise_figure.png)](img/t3_noise_figure.png)<br>[PNG](img/t3_noise_figure.png) · [SVG](img/t3_noise_figure.svg) |
| 9. ▶ Test the test: break the board on purpose<br>[![Test the test: break the board on purpose](anim/planted.png)](anim/planted.gif)<br>[MP4](anim/planted.mp4) · [GIF](anim/planted.gif) · [still](anim/planted.png) | 10. A wrong board is caught in three cases of four<br>[![A wrong board is caught in three cases of four](img/t3_02_faults.png)](img/t3_02_faults.png)<br>[PNG](img/t3_02_faults.png) · [SVG](img/t3_02_faults.svg) |
| 11. ▶ A long wire is slow to fill<br>[![A long wire is slow to fill](anim/fillwire.png)](anim/fillwire.gif)<br>[MP4](anim/fillwire.mp4) · [GIF](anim/fillwire.gif) · [still](anim/fillwire.png) | 12. The last board's wiring explains its slow edge<br>[![The last board's wiring explains its slow edge](img/t3_08_edge.png)](img/t3_08_edge.png)<br>[PNG](img/t3_08_edge.png) · [SVG](img/t3_08_edge.svg) |
| 13. ▶ Too quick to stop: why an amplifier overshoots<br>[![Too quick to stop: why an amplifier overshoots](anim/overshoot.png)](anim/overshoot.gif)<br>[MP4](anim/overshoot.mp4) · [GIF](anim/overshoot.gif) · [still](anim/overshoot.png) | 14. ▶ Two amplifiers, one supply: how a circuit howls<br>[![Two amplifiers, one supply: how a circuit howls](anim/howl.png)](anim/howl.gif)<br>[MP4](anim/howl.mp4) · [GIF](anim/howl.gif) · [still](anim/howl.png) |
| 15. ▶ When is a wire a wire, and when is it a line?<br>[![When is a wire a wire, and when is it a line?](anim/wireline.png)](anim/wireline.gif)<br>[MP4](anim/wireline.mp4) · [GIF](anim/wireline.gif) · [still](anim/wireline.png) | 16. ▶ Why every fast trace is 50 ohm<br>[![Why every fast trace is 50 ohm](anim/line.png)](anim/line.gif)<br>[MP4](anim/line.mp4) · [GIF](anim/line.gif) · [still](anim/line.png) |
| 17. ▶ A pad is wider than its trace: open the plane under it<br>[![A pad is wider than its trace: open the plane under it](anim/relief.png)](anim/relief.gif)<br>[MP4](anim/relief.mp4) · [GIF](anim/relief.gif) · [still](anim/relief.png) | 18. ▶ One reflection can cancel another<br>[![One reflection can cancel another](anim/cancel.png)](anim/cancel.gif)<br>[MP4](anim/cancel.mp4) · [GIF](anim/cancel.gif) · [still](anim/cancel.png) |
| 19. As laid, both chains keep their gain across the band<br>[![As laid, both chains keep their gain across the band](img/t3_05_chains.png)](img/t3_05_chains.png)<br>[PNG](img/t3_05_chains.png) · [SVG](img/t3_05_chains.svg) | 20. With a strip of ground at the edge, the jack reflects 1/800<br>[![With a strip of ground at the edge, the jack reflects 1/800](img/t3_04_launch.png)](img/t3_04_launch.png)<br>[PNG](img/t3_04_launch.png) · [SVG](img/t3_04_launch.svg) |
| 21. ▶ The wave leaves the cable and takes to the board<br>[![The wave leaves the cable and takes to the board](anim/launchwave.png)](anim/launchwave.gif)<br>[MP4](anim/launchwave.mp4) · [GIF](anim/launchwave.gif) · [still](anim/launchwave.png) | 22. Where the wave leaves the cable and takes to the board<br>[![Where the wave leaves the cable and takes to the board](img/t3_07_field.png)](img/t3_07_field.png)<br>[PNG](img/t3_07_field.png) · [SVG](img/t3_07_field.svg) |
| 23. At 2 m/s the fan must blow across the card, not along it<br>[![At 2 m/s the fan must blow across the card, not along it](img/t3_06_heat.png)](img/t3_06_heat.png)<br>[PNG](img/t3_06_heat.png) · [SVG](img/t3_06_heat.svg) |  |
