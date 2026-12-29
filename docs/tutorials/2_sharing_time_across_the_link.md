# Tutorial 2: sharing time across the link

In Tutorial 1 two *verifiers*, stations either side of a place, send challenges to a *prover* who claims to stand
there, and time the answers. They can do that only as well as their two clocks agree. The same radio link that carries
the challenges can compare the clocks, and rev C of this board was drawn to do that well. The method is two-way time
transfer. Radio astronomers who have worked with very long baseline interferometry (VLBI) will recognise two of its
tools: a group delay (when a mark arrives) that finds the cycle, and a phase delay (where the carrier's wave stands)
that reads it.

It needs little from Tutorial 1: a carrier is a steady radio wave, and between messages the transmitter goes on
sending it bare, which is called the *idle*. Thirteen animations and twelve slides: why stations share time, four
steps of the method, which any pair of radios could use, and nine on how this board is built for it. Each animation is
in [`anim/`](anim/) as an MP4 for a slide, a GIF and a still; each slide is a PNG and an SVG in [`img/`](img/). The
tag at the top right says whether a picture is a **concept**, a **design**, **computed**, **estimated**, **simulated**
or **measured**. What is measured
was measured in a bare FPGA: the time stamper of section 8, and the picture of a wire in section 10. Two numbers near the end are measured on other hardware of ours, and say so.

All slides in order: [the gallery](README.md). Before this:
[Tutorial 1, a radio that answers in twelve nanoseconds](1_a_radio_that_answers_in_twelve_nanoseconds.md). After:
[Tutorial 3, from concept to copper](3_from_concept_to_copper.md).

---

## Why two stations need one time

![Two dishes, one star: why astronomers share time](anim/fringe.gif)

[MP4 for a slide](anim/fringe.mp4) · [still](anim/fringe.png)

Two dishes far apart look at the same star. Its wave reaches one of them first, and the other after an extra stretch
of path that depends on where the star is. Multiply what the two dishes hear and average for a while. If the waves
arrive in step the average is positive, half a wave out of step it is negative. As the Earth turns, the extra path
changes and the average rises and falls: fringes. Each fringe is one wavelength of path, 5.2 cm at 5.8 GHz, over a
distance between the dishes that can be thousands of kilometres. That is how radio astronomy sees detail far finer
than any one dish could.

The multiplying can be done later, from recordings, as long as each station wrote down *when* it heard what. An error
in one station's clock looks exactly like a star in another place. At 5.8 GHz a wave lasts 172 ps, so 1 ps of clock
error turns the fringe by 2°. (Astronomers can take out a steady error by looking now and then at a source whose place they
know. What they cannot take out that way is what the clocks and the air do between two such looks.)

Position verification needs shared time for a plainer reason: its verifiers turn a time into a distance, and 10 ps
between their clocks is 1.5 mm of doubt about where the prover is. The same is true of anything that compares events
in two places, such as two halves of an entangled pair detected in two laboratories: the times agree only as well as
the clocks do. So how do two stations come to share a time, when all they have between them is a radio link?

## Part 1. The method

### 1. Send a mark each way, and the path between drops out

![Two clocks compared through an unknown delay](anim/twoway.gif)

[MP4 for a slide](anim/twoway.mp4) · [still](anim/twoway.png)

Two stations each have a clock, and nobody knows how far apart the clocks are or how long a signal takes between
them. Each station sends a mark when its own clock reads zero, and reads its own clock when the other's mark arrives.
In the animation B's clock is 12 ns ahead and the path takes 100 ns. A's mark leaves at A's zero and takes 100 ns, but
B's clock is ahead, so B reads 112. B's mark left 12 ns early by A's reckoning, so A reads 88. Half the difference of
the two readings is 12 ns, the clocks' offset. Half their sum is 100 ns, the path. Neither station needed to know
either beforehand.

![Two stations exchange a mark each way; the four time stamps and what they give](img/t2_01_twoway.png)

The same as a diagram, with a mark each way at any time: A sends and notes when (t₁); B notes when it hears it (t₂).
Then B sends one (t₃) and A hears it (t₄). Each station reads only its own clock.

Everything that both trips share drops out of the difference: the air, the distance, a mast that sways. What stays is
whatever delays one direction and not the other. The rest of this tutorial is about making that small. Ten
picoseconds between two verifiers is 1.5 mm of position.

### 2. Three rulers: each tells the next which tick

![Three rulers: each tells the next which tick](anim/rulers.gif)

[MP4 for a slide](anim/rulers.mp4) · [still](anim/rulers.png)

Anything that repeats can serve as a ruler for time, and every such ruler has the same weakness: it cannot say
which of its own ticks it is on. A mark sent every 10 µs times an arrival finely, but a clock that is wrong by
exactly 10 µs would give the same reading. The finest ruler on a radio link is the carrier itself, a wave whose
phase can be read to a small part of a cycle, and it repeats 5 billion times a second.

The cure is a coarser ruler that is only good enough to name the tick. Each row of the animation is the one above,
enlarged.

The coarsest ruler here is GPS. It is not needed for that: the link carries messages, so a mark could just as well be
sent with its number, as systems that share time over fibre do. But a GPS receiver costs little, works from the moment
it is switched on, and tells the station the date as well.

![Three rulers on one time axis: GPS, the marks, the carrier's phase](img/t2_02_rulers.png)

No one ruler is both long and fine. The carrier's phase reads to a fraction of a picosecond but repeats every
190 ps: it cannot say which cycle. One mark reads to 14 ps across a room, or about 20 through the
switches of section 11, and the marks repeat every 10 µs. One pulse a second from GPS (1 pps) reads to
10 or 20 ns and repeats every second.

So each ruler names the tick of the next finer one, and to do that it must read to better than half of that tick. In
each direction the marks must be good to half a carrier cycle, 95 ps, and are, with room. This is the group delay and
the phase delay of VLBI, on one link.

#### From a phase to a time

![From a phase to a time](anim/phase.gif)

[MP4 for a slide](anim/phase.mp4) · [still](anim/phase.png)

How does a phase become a time? Station B hears A's carrier and holds it against its own. The two waves have the same
rate, because one clock is steered to the other, but they are not in step. The receiver's I and Q give the angle
between them directly: it is the angle at which the point stands on the I/Q plane. A whole turn is one cycle, 190 ps
at 5.25 GHz, so 72° is a fifth of that: B reads A's wave 38 ps late. Or late by 38 ps and one whole cycle, or two: a
phase cannot tell, and there the marks help.

A does the same with B's carrier. From here on it is section 1 again: half the difference of the two readings is the clocks'
offset, and the path drops out.

### 3. Noise averages away in milliseconds; drift does not

![Noise averages away; a fixed error does not](anim/average.gif)

[MP4 for a slide](anim/average.mp4) · [still](anim/average.png)

One mark's time is read with noise, so it is a little wrong, by a different amount each time. The mean of many is
better: their errors partly cancel, and the mean improves as the square root of their number. A hundred times the
marks, ten times the precision. That is why a link with 14 ps of noise on each mark can speak of hundredths of a
picosecond.

An error that is the same in every mark is another matter. An echo, or an amplifier that has warmed, moves them all
alike, and the mean moves with them. Averaging longer gives a more exact wrong answer. So the design work goes into
what does not average.

![The clock comparison's error against averaging time, with what does not average](img/t2_precision_vs_averaging.png)

One mark is good to 14 ps across a room (simulated, the idle 38 dB over the noise). At 100 000 marks a second each way
their average is under 2 ps after a millisecond and 0.05 ps after a second. The carrier's phase is finer still from
the start: 0.02 ps after a millisecond. That is the reading's own noise. Two stations' clocks agree less well than that, to about
0.5 ps, because each clock moves a little between one correction and the next (section 6).

(The 100 000 marks a second are for the time a station is sending. When two stations take turns, as in section 11, each gets
somewhat under half of them, and the noise is half as large again.)

So noise is not what limits a link like this. What limits it does not average: reflections that differ between the
two directions, and delays inside each card that change with temperature. The bands on the slide show their size.

### 4. The air cancels; each card's own two delays do not

![The one assumption: both trips take equally long](anim/cancels.gif)

[MP4 for a slide](anim/cancels.mp4) · [still](anim/cancels.png)

Two-way transfer rests on one assumption: that the trip from A to B takes as long as the trip from B to A. Whatever
lengthens both alike changes nothing. Whatever lengthens one of them only is read as a clock error, of half its size.
Nothing in the readings gives it away.

One such difference is built into the world. While a mark flies, the Earth turns, and the station it flies to has
moved: the trip eastward is a little longer than the trip westward. It makes up to 5 ps of clock error for each
kilometre of east-west distance. It is known exactly from where the stations stand, so it is subtracted.

![Both directions through both stations: what is shared and what is not](img/t2_04_stays.png)

Follow one mark each way. With one antenna at each station, shared by transmitter and receiver, and one carrier for
both directions, both marks cross the same cable, antenna and air. All of that is shared and drops out,
reflections included.

What is left is each card's own transmitter delay less its own receiver delay, T − R, at A and at B. No link can
cancel those: they are inside the cards, before the paths join. So each card must measure its own T and R. One more
thing stays: an echo on a station's own antenna cable, about 1 ps on the carrier and 20 ps on the marks. It is fixed, which is why the
calibration is done with the antennas connected (computed, [`sim/twtt/revc`](../../sim/twtt/revc/NOTES.md)).

---

## Part 2. How this board implements it

### 5. One clean oscillator is the station's time

![The station clock and the four things cut from it](img/t2_03_clock_tree.png)

Rev C has one low-noise 250 MHz oscillator, the station clock, which the two-way result steers in frequency. When the
card keeps time, four things are cut from it and from nothing else: the FPGA's time base, which stamps every input and
times every mark; both synthesizers, so the carriers are exact multiples, 21 and 23 times 250 MHz; the flip-flops at
the clock and 1 pps output jacks, where the FPGA says which edge and the clock says when; and a fast gate whose
harmonics are a calibration tone.

One oscillator means one time. Nothing on the card that keeps time can drift against anything else that does. (For
messages alone, with both directions at once on two carriers, the receiver can run from its own crystal oscillator
instead, and the loop of Tutorial 1, section 8, steers that.)

### 6. Quartz for the short run, the link for the long run

![Two imperfect clocks make one good one](anim/steer.gif)

[MP4 for a slide](anim/steer.mp4) · [still](anim/steer.png)

There are two ways for a clock to be wrong. A quartz oscillator is smooth from one moment to the next, but over
seconds and minutes it wanders. The other station's clock, seen through the link, does not wander away, but every
reading of it is noisy. Neither will do alone.

Steering takes the good half of each. Station B reads the difference and turns its quartz a little toward what the
link says, again and again. What matters is how fast it reacts. Too gently, and the quartz has wandered off before it
is corrected. Too eagerly, and B follows every noisy reading. Somewhere in between the sum of the two is least. The
same idea steers a quartz by GPS, and it ties the quartz inside a hydrogen maser to the atoms: a flywheel for the
short run, a reference for the long run.

Counted in picoseconds, even a good quartz has wandered after a few hundredths of a second. So on this card the best
speed is near 20 Hz, a correction that settles in about that time. It leaves about 0.5 ps between the two clocks,
where 1 Hz would leave 7 ps and 100 Hz about 0.8 (computed, from the oscillator's data sheet and the marks' simulated
noise at 38 dB).

![The station clock's phase noise at the FPGA, with the jitter in two bands](img/t2_station_clock.png)

What the steering cannot reach is the quartz's own jitter, faster than the loop. As it reaches the FPGA, oscillator and
the chip that copies it for all its users together, it is 0.25 ps from 20 Hz to 3 kHz and 0.11 ps rms from 12 kHz to 20 MHz (computed from their data
sheets). One time stamp cannot resolve less than about 5 ps, so the clock is not what limits the card.

### 7. The FPGA stamps an edge to 5 ps rms

![Timing an edge finer than the clock ticks](anim/stamper.gif)

[MP4 for a slide](anim/stamper.mp4) · [still](anim/stamper.png)

Digital logic counts clock ticks, and the time stamper's clock ticks every 2 ns. Counting ticks can only say
between which two ticks an edge came, and 2 ns is 400 times too coarse for a clock comparison in picoseconds.

The trick is to let the edge itself measure the rest. It is sent down a chain of the FPGA's fastest logic cells, each
of which passes it on a few picoseconds after the one before. When the next tick comes, every cell's state is
captured at once. The cells that the edge had already reached read 1, the rest 0, and the number of ones says how
long before the tick the edge came. The time stamp is the tick's number, less what the chain says.

![The measured widths of the delay line's counts and the stamp's error across the clock's tick](img/t2_06_stamper.png)

This one is measured, on a ZCU102 with no card fitted. The chain is the FPGA's fast carry logic: 257 counts in 2 ns,
7.8 ps each on average, the widest 58 ps. The counts are unequal, so they are calibrated from edges that arrive at
random times: a wide cell catches more of them, in proportion to its width.

After that, one stamp's own share is 4.6 to 5.4 ps rms, and its error against a clock stepped in 23.8 ps steps is
5.0 ps rms; two runs two minutes apart agree to 0.6 ps
([`gateware/timing/nocard/BOARD_TEST.md`](../../gateware/timing/nocard/BOARD_TEST.md)).

That the two runs agree has a second meaning. The error is the same every time. (Whose it is, is open: most of it seems to be that of the stepped clock which played the ruler, and the
stamper's own part is under 5 ps.) Whatever part belongs to a place along the chain, two stations in step would have every mark land on that same place, with the same error, and no averaging would
help. So the marks are sent at slightly shifting times, known to both sides. They land all along the chain, and then
the errors average like noise.

### 8. The card times its own receiver and transmitter

![The card times itself: a known tone down the same path](anim/selfcal.gif)

[MP4 for a slide](anim/selfcal.mp4) · [still](anim/selfcal.png)

The carrier's phase is read at the end of the receiver, not at the antenna. Between the two lies the receiver's delay,
and it moves with temperature: by 0.2 to 0.5 ps for each °C in the receiver's radio part, and 0.5 to 1.5 ps for the
whole card, both ways and with the logic (estimated). A card that warms by 10 °C would
report that the other clock has moved, when only its own amplifiers have.

The cure is an old one from radio astronomy, where a calibration tone is fed into the receiver at the telescope. Send
something whose time you know down the same path as the thing you want to know. Here it is a tone made from the
station clock. It lies exactly on the carrier, enters where the carrier enters, and suffers what it suffers. At 5.25
GHz a delay of 1 ps turns its phase by 1.9°, which is easy to read. Subtract it, and what the receiver's radio part
added is gone, whatever the temperature.

The tone has a limit. After the demodulator it is a steady level, and a steady level cannot show that the
comparators and the FPGA behind it have become slower. Those delay the marks, not the carrier's phase. The marks have
only to pick the right cycle, 95 ps either way, so a few picoseconds there do no harm; the third loop below shows them.

![The three calibration loops on the board](img/t2_05_selfcal.png)

On the board there are three such loops, for the two delays that no link cancels:

1. **The receiver's delay.** A fast gate chops the 250 MHz clock into 50 ps edges, which makes a comb with a line
   every 250 MHz. Two of its lines fall exactly on the two carriers. Fed into the receiver's input, a line is a tone
   whose phase the FPGA reads through the receiver's radio part.
2. **The transmitter's delay.** A mixer at the antenna jack multiplies a sample of what the transmitter sends with
   the same comb line. Its output is slow and is read by a slow converter.
3. **Both together**, at the link's own speed: the transmitter switched into the receiver. This loop needs no new
   part, and checks the other two.

Loops 1 and 2 each give 0.02 ps in one second (computed; the transmitter's with a known signal, a "pilot", sent 10 %
of the time).

### 9. Two lines of the 250 MHz clock land on the two carriers

![A clock with sharp edges is a comb of tones](anim/comb.gif)

[MP4 for a slide](anim/comb.mp4) · [still](anim/comb.png)

Any wave that repeats is a sum of pure tones at whole multiples of its repeat rate. A smooth wave at 250 MHz is one
tone. Sharp corners need high multiples to draw them, so a 250 MHz clock with 50 ps edges has a tone at every
multiple of 250 MHz, up past 6 GHz. On a spectrum analyser that is a row of lines like the teeth of a comb.

Every tooth is locked to the clock, because it is the clock. The card has two carriers, one for each direction when
both run at once, and they were put where teeth fall: 5.25 GHz is 21 × 250 MHz and 5.75 GHz is 23 × 250 MHz. A little
of the comb is let into the receiver's input, where the receiver sees it as a faint steady tone exactly on its
carrier. (To measure it, the receiver is tuned 0.2 MHz to one side. The tone then comes out as a slow wave instead of
a steady level, which cannot be mistaken for the electronics' own offset.) That is done between the turns of section
11, when nothing else arrives. The tone set out with the station clock's own timing, so its phase at the far end of
the receive chain follows the chain's delay as the card warms. (A phase repeats every cycle, 190 ps, so one tone shows
the changes of the delay, not all of it.) Radio astronomers will know this as the phase-calibration tone of very long
baseline interferometry.

![The comb's lines from 4.5 to 6.5 GHz at the receiver's input](img/t2_tone_comb.png)

The comb at the receiver's input. The lines at 5.25 and 5.75 GHz are −86 and −88 dBm, far below the signal and
more than 50 dB above the noise after a millisecond of averaging (computed).

The risk on this slide: these are odd harmonics of a square wave, and their size depends on how square it is. The
slide is drawn for a clock that is high 49 % of the time, the gate's typical figure; the two lines vanish at 47.6 %
and 47.8 %. So both lines are to be measured on every board. The even harmonics, 5.0, 5.5 and 6.0 GHz, are the
fallback: they vanish at exactly 50 %, where the odd ones are at their strongest.

### 10. Measuring what is smaller than the smallest step

![Measuring what is smaller than the smallest step](anim/dither.gif)

[MP4 for a slide](anim/dither.mp4) · [still](anim/dither.png)

The tone of the last section is faint. At the converter that turns the receiver's voltage into numbers it is about a tenth
of one step high. A converter can only say which step the voltage stands on, as a ruler without fine marks can only say
"more than 20, less than 21". A wave that stays between two marks leaves no trace at all in the numbers.

The way out is to move the ruler. Lift the signal by an eighth of a step and record again, then by two eighths, and so
on. In some of the eight records the wave straddles a mark: its crests are counted one higher and its troughs are not.
How often that happens depends on the wave's true height, and over the eight records it comes out nearly exactly. The
lifts do the coarse part, and the receiver's own small noise smooths what is left between them. The mean shows the
wave at its right size, though no single number in any record was finer than a whole step.

This is called dither, and it is why a recording needs far fewer bits than one would think. Noise can do the lifting by
itself, if there is enough of it. Radio telescopes often record the sky with only one or two bits a sample, because the
sky and the receiver bring more noise than a step is wide, and the averaging does the rest. It costs something: one bit keeps 64 % of
the sensitivity that perfect converters would give, two bits 88 %.

On this board the receiver's own noise is too small to do it alone, a small part of a step. So the program lifts the signal
through a register that the converter has for another purpose, setting its zero. The tone then reads true to 0.2 %
(on the simulated board).

#### The same trick in time

![A slow clock that sees a fast edge](anim/sampler.gif)

[MP4 for a slide](anim/sampler.mp4) · [still](anim/sampler.png)

Dither moves the voltage under a coarse ruler. The same can be done with time. A register in an FPGA looks at a wire
once a tick, every 4 ns, and what happens between two ticks it never sees. But if the same thing happens again and
again, the register can look at the next one a little later than at the last. A few hundred looks later it has seen
every moment once, and the looks side by side are a picture of the event with a point every 12 ps.

A look says only 0 or 1. Near an edge some looks find it passed already and some do not, because every clock trembles
a little. So each point is looked at 256 times, and the share of ones says where in the edge it is. The fastest
sampling oscilloscopes work this way, and so do pump-and-probe experiments with lasers: a slow detector, and a delay
that is moved in small steps.

The waveform in the animation is real. It comes from an FPGA that measured itself while it tried out the settling
delay of
[Tutorial 1, section 9](1_a_radio_that_answers_in_twelve_nanoseconds.md#9-the-pattern-of-comparators-is-the-message).

### 11. Taking turns costs one flight time per turn

![One antenna, one carrier: the stations take turns](anim/turns.gif)

[MP4 for a slide](anim/turns.mp4) · [still](anim/turns.png)

Two-way transfer cancels the path only as far as the path is the same both ways. The card can run both directions at
once, each on its own carrier and antenna, and for messages it does. For time that is no good: two antennas at each
station, or two carriers, make two paths: each has its own cables, its own antenna and its own reflections off the
ground and the buildings, and the difference between them does not cancel. The cure is to send both directions through
one antenna on one carrier, and then the stations cannot talk at once. They take turns, as people do on a hand-held
radio.

![One exchange over 1 km, to scale, and the turn enlarged](img/t2_tdd_slots.png)

One antenna and one carrier means the stations take turns. Drawn to scale for 1 km and 20 µs slots: A sends while B
listens, then B sends. Each turn costs the flight time, 3.3 µs, in which nobody is sending, and 0.27 µs
for the switch and the modulator to settle. The rest of the time carries data and marks. The transmit/receive
(T/R) switch is on the board, on its own three jacks, outside the fast path.

### 12. With one antenna and one carrier, calibration sets the limit

![The error budget of the clock comparison, term by term](img/t2_error_budget.png)

The budget, on a logarithmic scale. The two top rows are the reflections that two carriers and two antennas would
leave, 5 to 15 ps indoors and 50 to 200 ps outdoors; they cancel when both directions share one antenna and one
carrier. What stays then is the calibration of the two cards against each other, done once, side by side: 5 to
15 ps (estimated). Below it, each card's temperature, 0.5 to 1.5 ps for each °C, which the loops of section 8 are
there to follow, and what leaks past the switch from the card's own transmitter while it listens: up to 5 ps at 1 km if
nothing is done about it (a guess), less if the card measures it during the flight time and subtracts it. The rest averages away:
the time stamper's 5 ps is for one edge, and there are tens of thousands a second, sent at shifting times (section 7).

### 13. On paper, level with the best radio links

![Published time-transfer links and this pair of cards' prediction](img/t2_state_of_art.png)

Published links and one cable test of ours, with the noise after averaging as a dot and the error or slow drift as the
bar's right end, from GPS common view down to optical two-way transfer with frequency combs. This pair of cards is
predicted at 0.1 ps of noise or less and 5 to 15 ps of error, level with the best radio links. It is a prediction: the
hatched bar is the only one on the slide for something not yet built.

---

## What is known and what is not

| | |
|---|---|
| measured | in a ZCU102 with no card fitted: one time stamp, 4.6 to 5.4 ps rms, and the picture of a wire in section 10 |
| simulated or computed | the marks' noise, the station clock's jitter, the tone's level, the noise of the transmitter's own check (section 8), what cancels |
| estimated | calibration to 5 to 15 ps; 0.5 to 1.5 ps for each °C of one card |
| the first things to measure | both comb lines' levels on each board; how far the transmit carrier is pushed when the modulator is muted (rev A: 7 to 16 parts in a billion); the leak past the T/R switch on the board itself |

The sources: [`sim/twtt/revc/NOTES.md`](../../sim/twtt/revc/NOTES.md), [`docs/TIME_TRANSFER.md`](../TIME_TRANSFER.md),
[`docs/REVC_PLAN.md`](../REVC_PLAN.md), and the slides' own scripts, [`figs_method.py`](figs_method.py),
[`figs_board.py`](figs_board.py) and [`sim/twtt/revc/figures.py`](../../sim/twtt/revc/figures.py).
