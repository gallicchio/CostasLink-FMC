# CostasLink-FMC

**A 5 to 6 GHz radio link, designed to answer a message in about 12 ns, for quantum position verification.** It is a card that plugs onto an FPGA board (by FMC, the standard connector for that).
Two and a half metres of cable add about as much delay as this card's whole path from its receive jack, through the FPGA, to its transmit jack. The experiment's photon detectors and Pockels-cell triggers plug into the same card, on the same fast path, and
two cards can compare their stations' clocks over the link to picoseconds.

![The module, rendered by KiCad](docs/images/readme_render_angle.png)

> **Where it stands.** No board of this design has been built. Everything below is simulated, computed or estimated
> unless it says **measured**; what is measured was measured on the predecessor,
> [CostasLink-PYNQ-Z2](https://github.com/gallicchio/CostasLink-PYNQ-Z2) ("rev A") and its antennas, or on a bare FPGA board.
> This page describes **rev C**, the design in `hardware/` and `mfg/release_revC/`: reviewed, checked, chosen to be built, and not ordered yet.
> **Rev B**, the same radio without the station clock, is kept frozen as a way back, in
> `mfg/revB-potential-release-2026-12-26/` alone. Which is which: the top of [`HANDOFF.md`](HANDOFF.md).

## Three tutorials

Written for someone meeting these techniques for the first time: how a radio carries a message, how it can decide
without a clock, how two clocks are compared through an unknown delay, and how a board is checked before it is
ordered. The board gives each idea its numbers and a place to go. Every picture is a 16:9 slide, drawn by a script
from the numbers in this repository: fifty-six animations (MP4 for a slide, GIF for a page, PNG still) and forty-two
still slides (PNG and SVG). [All of them in the order of a talk, and three short
routes through them](docs/tutorials/README.md): for quantum optics, for radio astronomy, for building electronics.
To show them from a laptop, clone this repository and open `docs/tutorials/talk.html` in a browser: full screen, with the arrow keys.
What listeners ask afterwards, answered in a few lines each: [questions](docs/tutorials/questions.md).

| [1. A radio that answers in twelve nanoseconds](docs/tutorials/1_a_radio_that_answers_in_twelve_nanoseconds.md) | [2. Sharing time across the link](docs/tutorials/2_sharing_time_across_the_link.md) | [3. From concept to copper](docs/tutorials/3_from_concept_to_copper.md) |
|---|---|---|
| [![Position verification is a race against light](docs/tutorials/img/t1_01_race.png)](docs/tutorials/1_a_radio_that_answers_in_twelve_nanoseconds.md) | [![Send a mark each way, and the path between drops out](docs/tutorials/img/t2_01_twoway.png)](docs/tutorials/2_sharing_time_across_the_link.md) | [![Six models, each catching what the last could not](docs/tutorials/img/t3_01_ladder.png)](docs/tutorials/3_from_concept_to_copper.md) |
| Starts from nothing: the race against light, and its quantum version; a wave as two numbers, I and Q; modulating, the wave in the air, demodulating; a carrier from a crystal, and locking to it; deciding with comparators and no clock, and the table in the FPGA; one message through the card, a wire that hears its own echo, the 12 ns leg by leg, and how to time them; noise and range; echoes, and other people's waves | Two clocks compared through an unknown delay; three rulers from GPS down to the carrier's phase; what cancels and what does not; the station clock; timing an edge to 5 ps with a 2 ns clock (measured); the card's own calibration loops, the clock as a comb of tones, and taking turns on one antenna | How a board is checked before it is ordered: a circuit that is a program, six models from the idea to heat, what each one asks and what it caught; gain staging, why the first amplifier decides the noise, why every fast trace is 50 ohm, and a 3D field solve set moving |

The fifty-six animations stand [together further down](#the-ideas-animated).

## The problem

![Proving where you are: a race against light](docs/tutorials/anim/race.gif)

In position verification, verifiers send a prover challenges and time its answers. Whoever answers fast enough must be near the place
where the challenges meet, because light could not have carried them elsewhere and back in time.

With ordinary messages two impostors could still cheat: one near each verifier, each keeps a copy of what it hears and passes one on, and both
answer in time. So one challenge is a **single photon**, which cannot be copied. The other comes by radio and says how that photon is to be
measured. At the prover the radio message sets a Pockels cell in front of the photon detectors, a detector clicks, and the click is the answer, sent
back by radio. This card is the radio both times. The impostors must now guess, and no pair without entanglement
shared beforehand can be right more than 85 % of the time ([the film](docs/tutorials/anim/impostors.mp4), [where the bound is from](docs/tutorials/1_a_radio_that_answers_in_twelve_nanoseconds.md#2-the-quantum-version-one-challenge-is-a-photon)).

But for as long as the prover's own electronics take, the answer could have
come from anywhere that light crosses in that time: **30 cm for every nanosecond**. A clocked software radio takes a
microsecond or more, which is hundreds of metres. Rev A took 20.4 to 25 ns (measured). This card is designed for
about 12 ns from its receive jack to its transmit jack: a stretch of 3.6 m, 1.8 m to either side. With the optics in between, the card is in the loop twice: from its receive jack to a trigger output, and from a detector's
click to its transmit jack. Of the 72 ns that the whole loop takes at the least (±11 m), 22 are the card's (estimated).

![The prover's loop: the card, the Pockels cell, the photon detector, the card again, with the least each can take](docs/tutorials/img/t1_02_station.png)

## The method: decide without a clock

![A sampled radio's waits beside this card's path, to one scale](docs/tutorials/img/t1_03_clockless.png)

An ordinary digital radio samples its signal, and then every stage waits for a clock: the converter on this very
card needs 112 ns to deliver one sample. None of that is thinking. So the answer's path here has no clock in it.

![The 3 x 3 and 5 x 5 grids on the I/Q plane, and one message against time](docs/tutorials/img/t1_04_grid.png)

A radio wave can be changed in two ways, in its height and in its timing. The two together are drawn as a point on a plane, whose
coordinates are called I and Q ([Tutorial 1, section 3](docs/tutorials/1_a_radio_that_answers_in_twelve_nanoseconds.md#3-one-wave-two-numbers-i-and-q)).
The far transmitter idles on its bare carrier, one point of that plane. A message is one step on the I/Q plane to a point of a 3 x 3 grid
(8 messages) or a 5 x 5 grid (24), held for 20 ns, and back. The receiver mixes the signal down to I and Q and
compares each with fixed thresholds between the grid's rows and columns. The pattern of comparators that have
tripped is the message, decided on the edge as the signal crosses, not after the symbol is over. (The 5 x 5 grid's logic waits 1 to 1.7 ns more, until the edge has come to rest.)

![The pattern of comparators is the message](docs/tutorials/anim/windows.gif)

Idling *on the carrier* does a second job: a stream in which all messages are equally frequent averages to the idle, so there is always power at
the carrier and exactly one phase for the receiver to lock to. Rev A's two-phase signal averaged to nothing, and its
loop, a Costas loop, could lock two ways. (The project is named after that loop, and this card no longer needs one.)

## How this board does it

![The card's block diagram: receive chain, comparators, FPGA, resistor network, transmit chain, inputs and outputs](docs/tutorials/img/t1_05_card.png)

The answer's path, in order:

1. **Antenna jack to baseband.** Two low-noise amplifiers with a step attenuator between them (33 dB of gain, a noise
   figure of 2.0 dB at the jack), then an I/Q demodulator (ADL5380) that mixes the signal with the receive oscillator
   down to I and Q.
2. **A fast edge.** Two differential amplifiers (THS4541) bring I and Q to the comparators' level with an edge of
   1.08 ns (10 to 90 %, simulated).
3. **Nine comparators** (TLV3801, 225 ps): four thresholds an axis and the sign of I. Each has its own DAC channel,
   so each is trimmed by itself. Their outputs, each a pair of wires with opposite signals (LVDS), go straight to the FPGA's pins, through the connector 10 mm away.
4. **Look-up tables** in the FPGA, on the board that this card plugs onto, turn the pattern into the answer: any fixed rule that one chooses. No flip-flop is in the
   path. The same tables read the six inputs from the photon detectors and drive the six 5 V trigger outputs.
5. **No transmit converter.** Eight of the FPGA's own LVDS pairs are added through resistor arrays into five levels
   an axis, which drive the I/Q modulator (ADL5375) directly.
6. **Baseband to antenna jack.** A step attenuator, a driver and a power amplifier: +20 dBm.

Everything slow runs beside the path and not in it: an 80 MS/s converter and a loop in the FPGA that hold the
receive oscillator on the far carrier; two synthesizers; the thresholds and levels from DACs; a self-test path from
the transmitter into the receiver.

![The board from above with the receive path along one edge and the transmit path along the other](docs/tutorials/img/t1_07_board.png)

On the board the signal crosses once each way: antenna jacks at the free end, the FPGA's connector at the other, the
receive chain along one long edge and the transmit chain along the other. Distance is now the largest part, 5 of the 12 ns: 1.8 ns
of the turnaround is the routed copper, and 3 ns more are the FPGA board's own wires between its connector and
its chip, there and back (measured on a ZCU102, the evaluation board from AMD that this card is laid out for first).

![One message through the card: wave, bits, wave](docs/tutorials/anim/through.gif)

![The turnaround leg by leg, the last board beside this one](docs/tutorials/img/t1_latency_legs.png)

Where the time goes, against rev A's measured 20 to 25 ns. The sum is **11.9 ns typical**, and about 13 ns once a 1 ns settling delay in the logic is counted, which the 5 x 5 grid
needs. Two cases worked out on either side of it gave 9.9 and 15.1 ns; they show what it hangs on and are no limits, since no data sheet gives a slowest figure for these comparators. Of the last bar, the copper, 3.1 ns are the FPGA board's: its connector stands 117 mm from its chip, and nothing on this card can win that back.
The first bar is the lesson of rev A, whose received edge was 5 to 9 ns slower than its model. The model had left
out the capacitance of its own wires, up to 151 mm long behind hundreds of ohms; with them in, it gives the edge that was
measured (computed 2026-12-28; [the story in Tutorial 3](docs/tutorials/3_from_concept_to_copper.md#6-a-long-wire-is-slow-to-fill)).
This board drives short wires from low resistances. Its edge is still the first thing to measure, and the whole turnaround the second:
with a cable and 40 dB of attenuators from its transmit jack to its receive jack the card rings, and [times itself](docs/tutorials/1_a_radio_that_answers_in_twelve_nanoseconds.md#how-do-you-time-twelve-nanoseconds)
([`sim/concept/NOTES.md`](sim/concept/NOTES.md), [`docs/research/LATENCY_ESTIMATE.md`](docs/research/LATENCY_ESTIMATE.md)).

**From jack to jack is not from antenna to antenna.** A station that sends on one carrier while it receives on another
must keep its own +20 dBm out of its receiver: 61 to 88 dB in all, by grid and distance, with the carriers 500 MHz
apart. What the antennas do not give, a filter ahead of the receive jack must, and it adds 0.6 to 1.8 ns. **A filter does not help against what leaks on the card itself,** behind the jack: 69 to 71 dB stand between its two antenna jacks' stretches (computed).
That is enough for the 3 x 3 grid at 500 MHz's distance. The 5 x 5 at 1 km asks for 74 there, so it needs carriers farther apart, or the two directions in turn. And an antenna is not a point:
in each of the lab's grid dishes a wave spends 1.6 ns between the mirror and the plug (measured), 3.2 ns for the way in and the way out. With the carriers
900 MHz apart and 65 dB between the antennas the 3 x 3 grid needs no filter at 1 km (computed,
[`sim/concept/NOTES.md`](sim/concept/NOTES.md) section 7).

### The same card as a schematic

![The first page of the schematic: the receiver at the top left, the FPGA's side at the right, the transmitter at the bottom left, the fast path in orange](docs/images/schematic/01_block_diagram.png)

The first page follows the signal: in at the top left, through the FPGA at the right, out at the bottom left, with the path that counts in orange. Behind it is a sheet for each block, thirteen in all. Every sheet is cut into
framed sections, and the boxes have one meaning a colour: yellow says what a part is, **blue says why it is done this way and not the obvious other way**, green gives the level at a node, red is a limit. The receiver's sheet:

![The receiver's sheet: antenna feed, gain, demodulator, amplifiers and nine comparators, each section in a frame with its reasons](docs/images/schematic/02_rx.png)

[All fourteen pages as one PDF](docs/images/CostasLink-FMC_schematic.pdf), or [as pictures](docs/images/schematic).

## The ideas, animated

Each runs for 20 to 60 seconds and loops; click one to play it.

| | | | | | |
|---|---|---|---|---|---|
| [![A race against light](docs/tutorials/anim/race.png)](docs/tutorials/anim/race.gif)<br>A race against light | [![One challenge is a photon](docs/tutorials/anim/qpv.png)](docs/tutorials/anim/qpv.gif)<br>One challenge is a photon | [![Impostors and a photon](docs/tutorials/anim/impostors.png)](docs/tutorials/anim/impostors.gif)<br>Impostors and a photon | [![One message, five forms](docs/tutorials/anim/forms.png)](docs/tutorials/anim/forms.gif)<br>One message, five forms | [![One wave, two numbers](docs/tutorials/anim/iq.png)](docs/tutorials/anim/iq.gif)<br>One wave, two numbers | [![Eight wires set the wave](docs/tutorials/anim/modulate.png)](docs/tutorials/anim/modulate.gif)<br>Eight wires set the wave |
| [![Six metres of the wave](docs/tutorials/anim/air.png)](docs/tutorials/anim/air.gif)<br>Six metres of the wave | [![How a dish makes a beam](docs/tutorials/anim/beam.png)](docs/tutorials/anim/beam.gif)<br>How a dish makes a beam | [![Multiply by the carrier](docs/tutorials/anim/demodulate.png)](docs/tutorials/anim/demodulate.gif)<br>Multiply by the carrier | [![How a circuit multiplies](docs/tutorials/anim/flip.png)](docs/tutorials/anim/flip.gif)<br>How a circuit multiplies | [![5.8 GHz from a crystal](docs/tutorials/anim/pll.png)](docs/tutorials/anim/pll.gif)<br>5.8 GHz from a crystal | [![Lock](docs/tutorials/anim/lock.png)](docs/tutorials/anim/lock.gif)<br>Lock |
| [![The pattern is the message](docs/tutorials/anim/windows.png)](docs/tutorials/anim/windows.gif)<br>The pattern is the message | [![The eye diagram](docs/tutorials/anim/eye.png)](docs/tutorials/anim/eye.gif)<br>The eye diagram | [![Real parts bend the grid](docs/tutorials/anim/bent.png)](docs/tutorials/anim/bent.gif)<br>Real parts bend the grid | [![Wait until it settles](docs/tutorials/anim/settle.png)](docs/tutorials/anim/settle.gif)<br>Wait until it settles | [![No clock to wait for](docs/tutorials/anim/clockless.png)](docs/tutorials/anim/clockless.gif)<br>No clock to wait for | [![A table, not a program](docs/tutorials/anim/table.png)](docs/tutorials/anim/table.gif)<br>A table, not a program |
| [![A wire hears its own echo](docs/tutorials/anim/wireecho.png)](docs/tutorials/anim/wireecho.gif)<br>A wire hears its own echo | [![Wave, bits, wave](docs/tutorials/anim/through.png)](docs/tutorials/anim/through.gif)<br>Wave, bits, wave | [![Twelve nanoseconds](docs/tutorials/anim/turnaround.png)](docs/tutorials/anim/turnaround.gif)<br>Twelve nanoseconds | [![How to time 12 ns](docs/tutorials/anim/ownring.png)](docs/tutorials/anim/ownring.gif)<br>How to time 12 ns | [![What is a decibel?](docs/tutorials/anim/decibel.png)](docs/tutorials/anim/decibel.gif)<br>What is a decibel? | [![Why 32 dB](docs/tutorials/anim/noise.png)](docs/tutorials/anim/noise.gif)<br>Why 32 dB |
| [![How many photons is that?](docs/tutorials/anim/photons.png)](docs/tutorials/anim/photons.gif)<br>How many photons is that? | [![Follow the power](docs/tutorials/anim/budget.png)](docs/tutorials/anim/budget.gif)<br>Follow the power | [![A message comes twice](docs/tutorials/anim/echo.png)](docs/tutorials/anim/echo.gif)<br>A message comes twice | [![A dish has an echo too](docs/tutorials/anim/inside.png)](docs/tutorials/anim/inside.gif)<br>A dish has an echo too | [![An edge is many tones](docs/tutorials/anim/tones.png)](docs/tutorials/anim/tones.gif)<br>An edge is many tones | [![The price of speed](docs/tutorials/anim/window.png)](docs/tutorials/anim/window.gif)<br>The price of speed |
| [![Hear a whisper while you shout](docs/tutorials/anim/shout.png)](docs/tutorials/anim/shout.gif)<br>Hear a whisper while you shout | [![Two dishes, one star](docs/tutorials/anim/fringe.png)](docs/tutorials/anim/fringe.gif)<br>Two dishes, one star | [![Two clocks compared](docs/tutorials/anim/twoway.png)](docs/tutorials/anim/twoway.gif)<br>Two clocks compared | [![Three rulers](docs/tutorials/anim/rulers.png)](docs/tutorials/anim/rulers.gif)<br>Three rulers | [![From a phase to a time](docs/tutorials/anim/phase.png)](docs/tutorials/anim/phase.gif)<br>From a phase to a time | [![What averages away](docs/tutorials/anim/average.png)](docs/tutorials/anim/average.gif)<br>What averages away |
| [![Two clocks make one good one](docs/tutorials/anim/steer.png)](docs/tutorials/anim/steer.gif)<br>Two clocks make one good one | [![What cancels](docs/tutorials/anim/cancels.png)](docs/tutorials/anim/cancels.gif)<br>What cancels | [![Timing an edge to 5 ps](docs/tutorials/anim/stamper.png)](docs/tutorials/anim/stamper.gif)<br>Timing an edge to 5 ps | [![The card times itself](docs/tutorials/anim/selfcal.png)](docs/tutorials/anim/selfcal.gif)<br>The card times itself | [![A clock as a comb of tones](docs/tutorials/anim/comb.png)](docs/tutorials/anim/comb.gif)<br>A clock as a comb of tones | [![Finer than one step](docs/tutorials/anim/dither.png)](docs/tutorials/anim/dither.gif)<br>Finer than one step |
| [![A slow clock, a fast edge](docs/tutorials/anim/sampler.png)](docs/tutorials/anim/sampler.gif)<br>A slow clock, a fast edge | [![Taking turns](docs/tutorials/anim/turns.png)](docs/tutorials/anim/turns.gif)<br>Taking turns | [![Gain staging](docs/tutorials/anim/levels.png)](docs/tutorials/anim/levels.gif)<br>Gain staging | [![The first amplifier decides](docs/tutorials/anim/firstamp.png)](docs/tutorials/anim/firstamp.gif)<br>The first amplifier decides | [![Eight sheets of copper](docs/tutorials/anim/sheets.png)](docs/tutorials/anim/sheets.gif)<br>Eight sheets of copper | [![Test the test](docs/tutorials/anim/planted.png)](docs/tutorials/anim/planted.gif)<br>Test the test |
| [![A long wire is slow to fill](docs/tutorials/anim/fillwire.png)](docs/tutorials/anim/fillwire.gif)<br>A long wire is slow to fill | [![Why an amplifier overshoots](docs/tutorials/anim/overshoot.png)](docs/tutorials/anim/overshoot.gif)<br>Why an amplifier overshoots | [![How a circuit howls](docs/tutorials/anim/howl.png)](docs/tutorials/anim/howl.gif)<br>How a circuit howls | [![When is a wire a line?](docs/tutorials/anim/wireline.png)](docs/tutorials/anim/wireline.gif)<br>When is a wire a line? | [![Why 50 ohm](docs/tutorials/anim/line.png)](docs/tutorials/anim/line.gif)<br>Why 50 ohm | [![A window under each pad](docs/tutorials/anim/relief.png)](docs/tutorials/anim/relief.gif)<br>A window under each pad |
| [![One echo cancels another](docs/tutorials/anim/cancel.png)](docs/tutorials/anim/cancel.gif)<br>One echo cancels another | [![Cable to board, in 3D](docs/tutorials/anim/launchwave.png)](docs/tutorials/anim/launchwave.gif)<br>Cable to board, in 3D |  |  |  |  |

## Time between stations (rev C)

![Two stations exchange a mark each way; the four time stamps and what they give](docs/tutorials/img/t2_01_twoway.png)

Verifiers can time an answer only as well as their clocks agree. The link that carries the challenges can compare
them: a mark each way, and everything the two trips share drops out. What does not drop out is each card's own
transmitter and receiver delay, so rev C measures both on the card itself.

![The three calibration loops on the board](docs/tutorials/img/t2_05_selfcal.png)

Rev C adds, on a tongue 45 mm long between the antenna jacks:

- **a station clock**: one low-noise 250 MHz oscillator (Si549), steered by the two-way result, from which the
  FPGA's time base, both carriers (21 and 23 times 250 MHz: 5.25 and 5.75 GHz) and the clock outputs are all cut. (This is
  a mode of its own. As a pure message link the receiver follows the far station's carrier instead, [as below](#locking-to-the-carrier));
- **a calibration tone**: the same clock through a fast gate makes a comb with a line on each carrier, fed into the
  receiver to read its delay;
- **a transmit monitor**: a mixer at the T/R switch's ANT jack that compares what is sent with the same comb line;
- **a transmit/receive switch** on three jacks of its own, so that both directions can share one antenna and one
  carrier, in turns;
- **CLK OUT and PPS OUT** jacks, retimed by the station clock at the jack.

The FPGA's time stamper is the one part of this that has run: **4.6 to 5.4 ps rms for one stamp, measured** on a
bare ZCU102 ([`gateware/timing/nocard/BOARD_TEST.md`](gateware/timing/nocard/BOARD_TEST.md)). The prediction for a
pair of cards is 5 to 15 ps between the two stations' timescales, set by their calibration against each other
([`docs/TIME_TRANSFER.md`](docs/TIME_TRANSFER.md), [`docs/REVC_PLAN.md`](docs/REVC_PLAN.md)).

## How it was checked

![Six models from the idea down to heat, with what each one caught](docs/tutorials/img/t3_01_ladder.png)

The circuit is a model in Python (1104 parts, 674 nets); the schematic, the copper and a simulated board are made
from it and checked against it. Six models, each but the last finer than the one before, each with something it caught in this design.
The bring-up program already runs against the simulated board, and stops on 1523 of 2050 faults planted in its
wiring. With all known faults at once (own transmitter, echo, noise, bent
grid), made-up boards gave no wrong answer in 43 200 simulated messages of the 3 x 3 grid (20 were answered twice, all in the one case with isolation and echo both at their limits; other people's transmitters were not in it), a third of them sent through the lab's two dishes as a network analyzer measured them ([`sim/concept`](sim/concept/NOTES.md), section 9).
None of it replaces the bench ([Tutorial 3](docs/tutorials/3_from_concept_to_copper.md),
[`docs/METHOD.md`](docs/METHOD.md), [`docs/GATES.md`](docs/GATES.md)).

## What it does, so far on paper

| | simulated, computed or estimated | measured |
|---|---|---|
| **turnaround, RX jack to TX jack** (clockless, 1 of 8, ZCU102) | **11.9 ns typical** (9.9 and 15.1 in two cases on either side, no limits); about 13 ns with a 1 ns settling delay: 2.6 m of RG58. Measured on a bare ZCU102 on 2026-12-29: the 3 ns of that board's own wires, and how quick its chip is against the tools' figures, from which the FPGA's share follows. 1.8 ns is this board's copper as routed | rev A: 20.4 to 25 ns |
| RX jack to an output jack | about 13 to 14 ns, est., with the 5 V drivers that are fitted | |
| input jack to TX jack | about 9 ns, est. | |
| received edge at the comparators, 10 to 90 % | 1.08 ns, with 10 to 17 % of overshoot (simulated, `sim/concept/latency.py`, `sim/baseband.py`); 4 ns or less is required | rev A: 11.5 to 15.8 ns |
| signal to noise needed, at full transmit power in 200 MHz | 32 dB for the 3 x 3 grid, 36 dB for the 5 x 5: one false message an hour. With a settling delay of 1 ns 1 dB less, with none 1 dB more | |
| carrier loop | one lock point; locked from 21 starts out of 21 within ±500 kHz, in 0.6 to 1.5 ms with messages flowing; 0.05° rms tracking ([below](#locking-to-the-carrier)) | rev A: two lock points |
| band | 5 to 6 GHz, receive and transmit, each with its own synthesized oscillator (LO) | |
| receive gain, RX jack to the demodulator | 32.5 to 33.1 dB across 4.9 to 6.0 GHz (33.0 at 5.8), as laid, a 3 dB pad before the demodulator included | |
| receive noise figure, at the jack | 2.0 dB with no attenuation; 3 dB or less up to 10 dB of attenuation | |
| receive level | a peak of −57 dBm (3 x 3 grid; −53 for the 5 x 5) to −3 dBm at the jack, with the attenuator set for the level. At the weak end a step is only 16 mV at a comparator, whose own hysteresis is 2: to be measured there | |
| transmit gain, modulator to TX jack | 33.9 to 35.4 dB across 4.9 to 6.0 GHz (34.2 at 5.8), as laid | |
| antenna jacks' return loss | the launch by itself 29 dB or better across 4.9 to 6.0 GHz (3D field solve on two meshes); the whole card as an antenna's cable sees it 11 dB or better (RX) and 6.7 dB or better (TX) in the two bands, with both jacks' copper solved in 3D: there the amplifiers' own return counts, not the jack's | |
| range, 3 x 3 grid | 2.0 km with the modules at the dishes; 4.6 km with a +27 dBm PA and an LNA at each dish ([below](#range)) | |
| 50 ohm lines | 0.30 mm grounded coplanar waveguide, 49.8 ohm by 2D field solve, 0.034 dB/mm at 5.8 GHz | |
| power | about 1000 mA from the FPGA board's 12 V as the radio alone (the FMC allows 1 A); **1313 mA, 15.8 W with the station clock and the tone on**, 15 W of it as heat on the card: more than an FPGA board gives, so a fully used card runs from its own DC jack | |
| cooling | **a fan across the card, over both faces, at 2 m/s or more** ([below](#power-and-cooling)) | |
| **time transfer, two modules** (one antenna each, the directions in turn, calibrated side by side) | **5 to 15 ps** between the two FPGAs' timescales; 0.1 ps or less of noise after 1 s. What limits it: calibration, and each module's temperature, 0.5 to 1.5 ps/°C | |
| the same with two antennas and two carriers | add the reflections: 5 to 15 ps with dishes indoors, 50 to 200 ps outdoors over the ground | |
| a timing mark, one way | 14 ps rms at 38 dB of signal to noise, 19 ps through the T/R switch and its cables (35 dB); 2 ps or less averaged over 1 ms | |
| station clock at the FPGA | 0.11 ps rms (12 kHz to 20 MHz), 0.25 ps (20 Hz to 3 kHz), modelled from typical figures of the data sheets | |
| a time stamp on an input | 12 ps rms on a Zynq-7000, est. | **4.6 to 5.4 ps rms** in a ZCU102's logic, no card fitted |
| inputs | 6 single-threshold inputs (3 on ZCU102 J4): either polarity, a threshold each from a 12-bit DAC, 50 ohm or AC terminated from software | |
| outputs | 6 single-ended 5 V outputs (4 on ZCU102 J4), each into 20 m of 50 ohm at 3 V or more; CLK OUT and PPS OUT at 3.3 V, retimed by the station clock | |
| FPGA boards | with an FMC LPC connector and 1.8 or 2.5 V on it for the signals (VADJ): ZCU102, ZC706, ZedBoard; pins mapped and timed at five such connectors | |
| board | a T, 213 x 68.5 mm, 8 layers, 1104 parts: 76.5 mm over the FPGA board, the rest beyond its edge on five M2.5 standoffs to a base plate ([`docs/BRINGUP.md`](docs/BRINGUP.md) section 2) | |
| enclosure | none of its own: it rides on its FPGA board, in the lab or in that board's box on the roof | |

## Range

![Signal to noise against distance, with the grids' needs](docs/tutorials/img/t1_08_range.png)

How far one link reaches at 5.8 GHz, by link budget (estimated), for the 3 x 3 grid (idle and 1 of 8) and the 5 x 5:

| set-up, the same at both ends | 3 x 3 | 5 x 5 |
|---|---|---|
| module at the dish, 1 m of cable, no amplifiers | **2.0 km** | 1.3 km |
| module in the lab, 20 m of LMR-400 to each dish | 0.44 km | 0.28 km |
| module in the lab, 20 m of LMR-600 to each dish | 0.73 km | 0.46 km |
| 20 m of cable; a +20 dBm PA and an LNA at each dish | 2.0 km | 1.3 km |
| 20 m of cable; a +27 dBm PA and an LNA at each dish | **4.6 km** | 2.8 km |
| 20 m of cable; a +30 dBm PA and an LNA at each dish | 6.5 km | 4.0 km |

**3 km on the 3 x 3 grid** is 3.3 dB beyond the bare module. A +27 dBm amplifier and an LNA at each dish reach it
with 3.7 dB to spare. The receive jack already carries the LNA's DC (10 to 15 V, 0.5 A); for the amplifier's, a coil (L1301) has to be soldered on at the transmit jack.

The budget: +20 dBm at the transmitter's peak; 24 dBi dishes at both ends; free space, 107.7 dB
at 1 km; 4 dB allowed for cables, connectors, pointing and polarisation; a 3 dB noise figure in 200 MHz: 44 dB of
signal to noise at 1 km. The 3 x 3 grid needs
32 dB at the peak and the 5 x 5 36 (one false message an hour), with 6 dB held back for Fresnel clearance and
weather. Without that reserve every range doubles; 30 dBi dishes add 12 dB and take the bare module to about
8 km. **These are distances for dishes that give their 24 dBi.** The lab's two grids are sold as 24 and measured 19 to 22 each, which makes 1.1 to 1.9 km of
the 2.0 ([`sim/concept/NOTES.md`](sim/concept/NOTES.md) section 10). Outdoors the link needs an experimental licence in any case, because its quick edges make it 530 MHz wide
([`sim/concept/NOTES.md`](sim/concept/NOTES.md) section 8); above +20 dBm the radiated power is one more question for it. The working:
[`docs/ROOF_AND_LAB.md`](docs/ROOF_AND_LAB.md) section 4.

## The connectors

| top: every connector labelled with what it is, in or out, and its limit | bottom: the FMC connector |
|---|---|
| ![Top](docs/images/readme_render_top.png) | ![Bottom](docs/images/readme_render_bottom.png) |

| connector | direction | keep it within |
|---|---|---|
| TX antenna | out | +20 dBm peak as it is meant to be used. **The attenuator sets that, nothing limits it:** the 5 x 5 grid's corner needs 10.7 to 12.5 dB there, and with less the jack gives up to some 26 dBm. Put a load of 1 W on it. Its bias tee's 1 uH (L1301) is **not fitted**, so it carries no DC; fitted, 10 to 15 V DC when switched on, and then no instrument without a DC block |
| RX antenna | in | **+16 dBm** at most (the first amplifier's absolute maximum), and that only with the receive attenuator at 31.75 dB, as it is after power-up. **Turn the attenuator down only as far as the signal allows:** 20 dB up to −10 dBm at the jack, 10 dB up to −20 dBm, 0 dB up to −30 dBm. More drives the window comparators' inputs past their 3.6 V (computed). A bias tee as on TX |
| T/R ANT, T/R TX IN, T/R RX OUT | the transmit/receive switch's three jacks | +27 dBm at most at 85 °C, +24 at 105 °C, nothing while the card is off. **With T/R RX OUT joined to RX antenna, +17 dBm at ANT:** the receiver behind it bears +16. Short cables join TX antenna to T/R TX IN and T/R RX OUT to RX antenna when one antenna serves both directions; left open otherwise |
| IN0 to IN2, IN4 to IN6 | in, 50 ohm or AC terminated (set from software) | −2 to +5 V with the 50 ohm on, as at power-up; −1 to +2.5 V with it off; **±1.5 V at most while the module is off**. That is what they bear; for the best timing keep the signal's two levels within 1.5 V of the threshold at the comparator, which has half of the jack's voltage with the 50 ohm on. IN2 is the 1 pps. IN4 to IN6 are not wired on ZCU102 J4 |
| OUT0 to OUT5 | out | about 4.8 V into 50 ohm; never driven from outside, never shorted while high. OUT4 and OUT5 are not wired on ZCU102 J4 |
| CLK OUT, PPS OUT | out | 3.3 V logic (1.6 V and 2.4 V into 50 ohm), retimed by the station clock. They take their data from OUT4 and OUT5, so they do not work on ZCU102 J4 |
| REF IN | in, 50 ohm | 10 or 25 MHz: a sine of +7 dBm (up to +10), or 3.3 V logic from a 50 ohm source (its threshold set from software). **−2 to +2.5 V at most.** A sine of +13 dBm does no harm, but its lowest point lies under what the comparator is specified for: put a 3 dB attenuator before the jack |
| REF OUT | out | 3.3 V CMOS through 33 ohm, DC-coupled, **for an input of high impedance**; into 50 ohm it gives 1.6 V and 32 mA, more than the 24 that its driver is meant for: what REF IN gets, the 25 MHz TCXO, the VCXO, or the station clock's 125 MHz |
| fan header | out, 4 pins, pin 1 ground | **a PC fan's 3- or 4-pin plug**, 12 V from the module's bus, limited to 0.5 A. **It gets what comes in:** with 15 V in the DC jack 14.3 V, so a 12 V fan wants 12 V there. On at power-up, off from software |
| DC jack | in, centre positive, plugged from above | **11 to 15 V, a 3 A supply.** Needed for a fully used card and to send DC up the antenna cables. The module and its two feeds up the antenna cables lock out above about 17 V; **24 V is too much all the same**, for the clamp before the lockout. Pulling this plug in a run restarts the radio, even with the FPGA board's 12 V there. A plug for a 2.0 or 2.1 mm pin. **Plug in first, switch on second**: a live plug rings |
| FMC connector (back) | in from the FPGA board | 12 V, VADJ 1.8 or 2.5 V, 3.3 V auxiliary; the fast signals both ways |

Each connector's name is on the silkscreen beside it, most with their direction and limit. The reasons for each limit:
[`docs/DESIGN_NOTES.md`](docs/DESIGN_NOTES.md) section 14. Seven LEDs on the long edge show power, the two
synthesizers' lock, the link, and a three-step signal bar for pointing an antenna; software turns them
all off, for the optics lab.

| the SMA grid | the free end: antennas, the tongue, DC, fan |
|---|---|
| ![The SMA grid's labels](docs/images/readme_render_jacks_grid.png) | ![The free end's labels](docs/images/readme_render_jacks_edge.png) |

## Power and cooling

![The board's temperature with the fan along it and across it, and the power amplifier's lead in four cases](docs/tutorials/img/t3_06_heat.png)

- **Put a fan beside the card, blowing across it** (across its short dimension, over the power amplifier at the
  antenna end), at 2 m/s or more, over both faces. A 60 to 80 mm 12 V fan on the card's own header does
  it, with 12 V in the DC jack. The power amplifier's ground lead is rated to 85 °C: with air at 25 °C it reaches 77 °C with 2 m/s across the
  card (82 °C from a 15 V supply), 91 °C with 2 m/s along it, 86 °C with 3, and about 107 °C in still air (simulated, `sim/thermal.py`; a release gate).
- **From the FPGA board's 12 V alone** the card runs as the radio: about 1000 mA typical with its fan (computed), of the 1 A that
  the FMC standard asks of such a board, with no margin.
- **With the station clock and the tone on** it should draw 1313 mA, 15.8 W (computed): use the DC jack. A supply in the jack powers
  everything, and the FPGA board's 12 V then carries nothing. Its plug goes in first and the supply is switched on
  second.
- **The DC jack is also the only source for the antenna feeds**: each antenna jack has a bias tee for 10 to 15 V,
  up to 0.5 A, for an amplifier at the dish (the transmit jack's only once L1301 is soldered on).
- The FPGA board must be on either way: its VADJ drives the lines to the FPGA.

First power-up, rail by rail and connector by connector: [`docs/BRINGUP.md`](docs/BRINGUP.md).

## The RF chains, as laid

![Receive and transmit gain as laid on the board against the makers' own circuits](docs/tutorials/img/t3_05_chains.png)

Each chain is simulated whole on the routed copper: every passive and amplifier from its maker's measured
S-parameters, the copper extracted from the board. The reference is the makers' own circuits at the pins, with the
line the board needs between them. At 5.8 GHz the receiver is 3.6 dB under it and the transmitter 0.8 dB. 3 dB of the receiver's are a pad put there on purpose, which guards the demodulator. Without it the worst across the
band are 1.5 and 2.0 dB, where the makers' circuits peak and this board does not. A search over the
matching parts' values found none that lifts the low end of the band without losing gain at 5.8 GHz. An attenuator
sets each chain's level, so this costs a little margin and no function
([`docs/SIMULATION_PLAN.md`](docs/SIMULATION_PLAN.md)).

## The antenna jack, by 3D field solve

![Reflection at the antenna jack for three launches, by 3D field solve](docs/tutorials/img/t3_04_launch.png)

![The electric field at 5.8 GHz in the end launch, from the side and from above](docs/tutorials/img/t3_07_field.png)

Rev A's kind of through-hole SMA, solved on a stack of this thickness, reflects half its power at 5.8 GHz: its
centre pin's barrel and stub are about 1 pF to ground. This board's antenna jacks are end launches with every inner
plane cut away under the pad, but for a strip of layer 2's ground 0.25 mm wide along the board's edge. Solved in
openEMS with the connector, pad, taper, vias and the eight-layer stack, they return 29 dB or better across the band
([`sim/field/launch.py`](sim/field/launch.py)); without that strip it would be 17. In the side cut (drawn without
the strip) the field under the pad reaches the bottom pour, which keeps the wide pad near 50 ohm.

## The latency path in copper

![Rev C's routed copper with the receive path, the transmit path and the 50 ohm lines drawn over it](docs/tutorials/img/t1_09_copper.png)

Rev C's fast path is rev B's copper, piece for piece
([`tools/fastpath_same.py`](tools/fastpath_same.py)). The length of each leg is read from the board file, pin to pin through the routed copper, vias
included, and the delay is computed from it ([`tools/fastpath_lengths.py`](tools/fastpath_lengths.py),
[`hardware/checks/fastpath_lengths.json`](hardware/checks/fastpath_lengths.json)):

| leg | its longest net | length | vias | delay |
|---|---|---:|---:|---:|
| demodulator to its 22 ohm back-termination | DEM_QLO_S | 1 mm | 0 | 0.01 ns |
| 22 ohm to the baseband amplifiers (a pair between planes) | DEM_IHI | 97 mm | 2 | 0.71 ns |
| amplifiers to their output resistors | Q_AMPP | 2 mm | 0 | 0.01 ns |
| output resistors to the window comparators | I_OUTP | 8 mm | 0 | 0.05 ns |
| comparators to the FMC (LVDS pairs) | QW3_P | 18 mm | 1 | 0.12 ns |
| FMC to the transmit drive's resistor arrays (pairs, on the back) | TXQ1_N | 62 mm | 0 | 0.38 ns |
| arrays, joined node and divider into the modulator | TXI_JP | 81 mm | 2 | 0.59 ns |
| **turnaround's copper, RX to TX** (the receive leg, and the slowest transmit pair whole) | | | | **1.83 ns** |
| input jacks to their comparators | IN1_JACK | 23 mm | 1 | 0.15 ns |
| input comparators to the FMC (LVDS pairs) | IN6_P | 95 mm | 2 | 0.69 ns |
| FMC to the output drivers, through their level translators | OUT5 | 113 mm | 5 | 0.81 ns |
| output drivers to the jacks | OUT4_JACK | 8 mm | 0 | 0.05 ns |

The antenna jacks are at the far end of the board from the connector, and distance is the largest part of what is left: the
board was lengthened for the inputs and outputs (`docs/IO_OPTIONS.md`).

Every pair of the fast path is laid by hand before anything else is routed ([`gen/fastpath.py`](gen/fastpath.py)), as a
pair end to end, at a geometry field-solved on this stack ([`sim/pair_xsec.py`](sim/pair_xsec.py)): 100 ohm between
the legs, 0.15 mm tracks 0.15 mm apart outside and 0.12 mm tracks 0.20 mm apart between planes. The legs of each of
the transmit pairs, the comparators' pairs and the demodulator's I and Q are equal to 0.00 mm. Each axis's four
transmit pairs join in a 35 ohm line, near the 29.5 ohm of the four in parallel, so a step reaches the modulator once
([`sim/tx_line.py`](sim/tx_line.py)).

## The received trajectories

![From the idle to every message of the 3 x 3 and 5 x 5 grids and back, through the board's own chains, simulated](docs/images/readme_iq.png)

The idle is the carrier, on +I, one step out from zero; the carrier loop locks to it, and the 5 x 5 grid's corner is
11 dB above it, the PA's linear reach. Each message is a 20 ns step from the idle to a grid point and back, decided
once I and Q settle inside its windows. Simulated through the board's own chains: each axis's four LVDS pairs
delayed as routed; the drive network and the modulator; the TX and RX chains as laid, from the routed
copper; the demodulator and the amplifiers ([`sim/baseband.py`](sim/baseband.py)); and the noise of a demonstration across the lab as
rev A's was, with 10 m of foam coax to a dish at each end and about 16 m of air. There the idle arrives at −50 dBm,
38 dB above the noise in 200 MHz, where one false message an hour needs 25 dB at the idle (32 and 36 dB at the
grids' peaks). Sixteen noisy runs a message are drawn faintly round each path.

The 3 x 3 grid's messages are decided 4.4 to 4.5 ns after the edge reaches the far modulator, the 5 x 5 grid's in
4.4 to 4.7 ns. Each step overshoots by a sixth of its size and settles. The 0.5 pF across each amplifier's feedback
resistors keeps it that small: without it the return from a two-step move would pass the threshold on the far side.
More than 0.5 pF would bring the amplifier near oscillation.

Paths to off-axis points cross other windows on the way: a step of two grid squares shows another valid message for
0.7 ns. So the logic for the 5 x 5 grid waits a settling delay of 1 to 1.7 ns after the first
comparator trips; the 3 x 3 grid can do without one while its paths match to 0.3 ns. The delay is a
chain of gates ([`gateware/fastpath/settle.v`](gateware/fastpath/settle.v)). It ran in a bare ZCU102 on 2026-12-29: 12 gates
held back a wrong answer that lasted 0.58 ns without them (measured,
[`docs/research/FASTPATH_TIMING.md`](docs/research/FASTPATH_TIMING.md)). The bring-up program calibrates each
comparator, so far in simulation only. Not in these paths: the mixers' quadrature errors, the oscillators' phase
noise, the PA's compression and the modulator's carrier leak. Set against the half step on their own, they leave the
3 x 3 grid's messages safe, and the 5 x 5 grid's as long as the leak was trimmed within 10 °C and the thresholds
were set on received messages (computed, [`sim/concept/NOTES.md`](sim/concept/NOTES.md) section 6). Rev A's measured constellations are in
[CostasLink-PYNQ-Z2](https://github.com/gallicchio/CostasLink-PYNQ-Z2) (`docs/TRAJECTORIES.md`).

## Locking to the carrier

![The lock points of a signal that averages to zero and of one that idles on its carrier](docs/tutorials/img/t1_06_lock.png)

The receive LO must sit on the far transmitter's carrier, in frequency and phase. Three stages do it, each well
inside the next:

| | what it does | bandwidth |
|---|---|---|
| the carrier loop, in the FPGA | reads I and Q from the ADC at 80 MS/s; writes the 16-bit DAC (23 Hz a step at the LO) every 6 us, over the serial bus's 5 MHz | 3.1 kHz, 49° of margin with 7 us from sample to DAC |
| the VCXO's control | the DAC through 100 ohm into 10 nF, then the VCXO's modulation input | 15 kHz or more |
| the receive synthesizer (MAX2871) | multiplies the VCXO's 25 MHz by 232 to the LO; rev A's loop filter | 58 to 151 kHz across its VCO's gain, 42 to 50° of margin |

![The closed-loop responses: the carrier loop at 3 kHz inside the VCXO's 15 kHz and the synthesizer's 80 kHz](docs/images/readme_lock_loops.png)

**No Costas loop needed.** The grid is centred on the idle, so a stream of messages averages to the idle and the
signal keeps a line at the carrier however busy the link. Rev A's BPSK averaged to nothing, so its Costas loop had
two lock points, 0° and 180°, that nothing could tell apart. This board is to lock to the line, at one point: the idle
on +I.

**How it acquires** (simulated, with messages as slow as rev A's demonstration sent them, 300 ns in every 500; the gateware is to be written to this):
1. An FFT of 1024 means of 250 ns (±2 MHz in 256 us) finds the carrier, 16 to 20 dB above anything else with a
   3 x 3 stream of messages on.
2. The DAC jumps by it; a second FFT 60 us later gives the VCXO's gain, so the next jump lands within about 100 Hz.
3. A phase loop on the angle of every sample's mean pulls in. It has only the one zero.
4. Once the idle's own samples agree within 0.2 rad for 50 us, the loop tracks on them alone and holds through every
   symbol; a watch on the mean's phase sends it back to step 3 past 0.35 rad.

![Time to lock against the starting offset, rev A measured and this board simulated; the lock points of four detectors](docs/images/readme_lock_pullin.png)

**Pull-in.** The two ends can start ±63 ppm apart (±365 kHz at 5.8 GHz). Rev A's analog loop, computed from its measured
drift: from above the carrier it locks in up to 0.17 s; from 15 kHz below down to 90 or 125, by the carrier's frequency, it parks in a false lock 43 to
49 kHz below; further down it runs to its rail, and software finds it again in about 2 s. This board's loop, simulated, locked from
21 starts spread over ±500 kHz, each with another oscillator gain, in 0.6 to 1.5 ms with messages flowing. That is a sample and no proof: with the least gain the oscillator's control reaches ±494 kHz.

![The receiver's I and Q as a scope's persistence while the loop locks with a 3 x 3 PRBS on, and the frequency and phase against time](docs/images/readme_lock_prbs.png)

![A 5 x 5 PRBS locked three ways, as a scope's persistence, and the phase error against the loop's bandwidth](docs/images/readme_lock_quality.png)

**Locking quality.** Tracking every sample's mean reads each message's Q as phase: 7.2° rms with a 5 x 5 stream and
a 3 kHz loop, enough to move the corner points 0.45 of a step. Holding through symbols, or deciding each sample
against its nearest point, leaves 0.05° rms: the DAC's 23 Hz steps and the receiver's noise. Not modelled: the
oscillators' phase noise, interferers, the level loop. The simulation is
[`sim/lock/carrier_loop.py`](sim/lock/carrier_loop.py).

## What it costs to build

Five bare boards with two assembled by JLCPCB, itemised as their cart is ([`mfg/cost_estimate.py`](mfg/cost_estimate.py):
fees scaled from an earlier 6-layer order of ours, parts at JLCPCB's prices on 2026-12-29):

| | low | high |
|---|---:|---:|
| bare boards (5): 8-layer engineering, board, ENIG, controlled stack-up, TG155, 4-wire test | $106 | $194 |
| components for 2 boards (168 lines, with JLCPCB's attrition and minimum buys) | $1,108 | $1,108 |
| loading the 116 Extended part codes ($2.70 each) | $313 | $313 |
| assembly fees: setup, stencil, SMT and through-hole, fixture, X-ray, depanel | $113 | $113 |
| two parts bought elsewhere and sent in (the Si549 and the ADL5380) | $50 | $150 |
| US duty, 35 % of the goods, pre-collected by JLCPCB | $592 | $658 |
| shipping, UPS Express Saver with duty paid, about 2 weeks door to door | $25 | $40 |
| **total, delivered** | **$2,308** | **$2,577** |
| per assembled board | $1,154 | $1,288 |

Most of it is silicon: sixteen 225 ps comparators, three 8-channel DACs, an 80 MS/s ADC, the station clock, the RF
chips. The board lines are scaled by rev B's rectangle; the T's enclosing rectangle is 27 % larger, about $22 more.
The five end-launch jacks of a board come from Digi-Key, about $10 each, and are soldered by hand; they are not in
the table. What to buy first: [`docs/ORDER_NOTES.md`](docs/ORDER_NOTES.md).

## Setting up an experiment with it

The first power-up of a board, rail by rail and connector by connector: [`docs/BRINGUP.md`](docs/BRINGUP.md). Then
[`docs/EXPERIMENT_SETUP.md`](docs/EXPERIMENT_SETUP.md): where the time goes at a station (every metre of cable route
costs more than this module), the bring-up order, where the boards go, synchronizing the verifiers without trusting
the prover, what to calibrate, how to measure latency without fooling yourself, and what rev A's bench taught.

## What is here

| path | what |
|---|---|
| [`docs/tutorials/`](docs/tutorials/README.md) | the three tutorials, their fifty-six animations ([`anim/`](docs/tutorials/anim)) and forty-two slides ([`img/`](docs/tutorials/img)), with the scripts that draw them |
| [`docs/images/CostasLink-FMC_schematic.pdf`](docs/images/CostasLink-FMC_schematic.pdf) | the schematic, fourteen pages: the card as a block diagram, then a sheet for each block, with boxes that say what each section does and why it is done this way ([each page as a picture](docs/images/schematic)); drawn from the model and read back pin by pin |
| [`PLAN.md`](PLAN.md), [`docs/DESIGN_NOTES.md`](docs/DESIGN_NOTES.md), [`docs/REVC_PLAN.md`](docs/REVC_PLAN.md) | the specification; each block's decisions and their reasons; what rev C adds |
| [`gen/`](gen/), [`hardware/`](hardware/) | the circuit model, the schematic and board generators, and the KiCad project they write |
| [`sim/`](sim/), [`docs/SIMULATION_PLAN.md`](docs/SIMULATION_PLAN.md) | the models: concept, circuit, chains as laid, field solves, heat, the carrier loop, time transfer; what each found |
| [`docs/INTERFACES.md`](docs/INTERFACES.md), [`gateware/`](gateware/) | every signal on the FMC connector; the constraints and timing for five carrier sites |
| [`gateware/bringup/`](gateware/bringup/README.md) | gateware and a PC program for a first power-up, and a board simulated from the netlist to run them against; no real board has seen them |
| [`gateware/timing/`](gateware/timing/) | the time stamper, timed outputs, 10 MHz, 1 pps and IRIG-B; run on a bare ZCU102 |
| [`docs/TIME_TRANSFER.md`](docs/TIME_TRANSFER.md) | time and frequency transfer over the link: the method, the budget, the published links it is compared with |
| [`docs/OPTICS_IO.md`](docs/OPTICS_IO.md) | the inputs and outputs, for whoever connects detectors and Pockels drivers |
| [`docs/ORDER_NOTES.md`](docs/ORDER_NOTES.md), [`docs/FRU_EEPROM.md`](docs/FRU_EEPROM.md) | the options to set on the JLCPCB order; the identity EEPROM to write before first power-up on a ZCU102 |
| [`docs/METHOD.md`](docs/METHOD.md), [`docs/GATES.md`](docs/GATES.md), [`tools/`](tools/) | how the board is made from its model; every release gate and what it asks |
| [`design-reviews/`](design-reviews/) | top-to-bottom design reviews of the card, and the prompt they were run from |

## Design rules

The documents and code here cite `CLAUDE_PCB.md` by section number. That file is now
[ai-pcb-design](https://github.com/gallicchio/ai-pcb-design), a public guide to the lessons of
these boards; its [LEGACY.md](https://github.com/gallicchio/ai-pcb-design/blob/main/LEGACY.md)
says where each old section went.

## Credits

Designed by Jason Gallicchio with Claude (Anthropic's Fable 5.2 and Opus 5.5, in Claude Code), starting 2026-11-25.
Every prompt and response is in [`CLAUDE_CODE_CHAT.md`](CLAUDE_CODE_CHAT.md). Hardware CERN-OHL-P-2.0
([`LICENSE-HARDWARE.txt`](LICENSE-HARDWARE.txt)), software MIT ([`LICENSE`](LICENSE)).

---

If you work on quantum position verification, low-latency radio or fast optical timing, and want to build on this,
compare notes or try a board: **jason@hmc.edu**
