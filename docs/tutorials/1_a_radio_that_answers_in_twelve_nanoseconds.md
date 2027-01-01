# Tutorial 1: a radio that answers in twelve nanoseconds

For someone who has never built a radio. It starts from why a physicist would want a radio that answers quickly,
explains from the beginning how a radio carries a message (a wave, two numbers, a multiplier), and ends at one real
board, which gives each idea a number and a place to go.

Short animations carry the argument. Each is in [`anim/`](anim/) three times: an MP4 (1920 x 1080) for a
slide, a GIF that plays by itself on this page, and a PNG still. The still slides between them hold this board's
figures; each is a PNG and an SVG in [`img/`](img/). The tag at a picture's top right says what it is: **concept** (a
drawing of an idea), **design**, **computed**, **estimated**, **simulated** or **measured**. No board of this design
has been built. What is measured was measured on its predecessor,
[CostasLink-PYNQ-Z2](https://github.com/gallicchio/CostasLink-PYNQ-Z2) ("rev A"), on two dishes that the lab owns, or on a
bare FPGA board (an FPGA is a chip whose logic you wire up yourself).

All pictures in order, for all three tutorials: [the gallery](README.md).
Next: [Tutorial 2, sharing time across the link](2_sharing_time_across_the_link.md);
[Tutorial 3, from concept to copper](3_from_concept_to_copper.md).

---

## Part 1. Why answer fast

### 1. Proving where you are: a race against light

![Proving where you are: a race against light](anim/race.gif)

[MP4 for a slide](anim/race.mp4) · [still](anim/race.png)

Suppose someone must prove that they are standing at a certain place: not that they hold a key, but where they are.
Two verifiers stand either side of the place. Each sends a challenge, timed so that the two arrive there at the same
moment, and each times the answer. The answer needs both challenges. A prover at the place has both the moment they
meet, and answers at once. Anyone elsewhere gets one of them late and can never make up the time, because nothing
outruns light.

The prover's own electronics spoil this. If they take 25 ns, both answers come 25 ns late, and the verifiers have to
allow for it. But then an impostor 3.75 m to one side, with faster electronics, is no later. Every nanosecond that the
electronics take becomes 30 cm of doubt about where the prover is: the distance light covers in that time.

That stretch is this board's whole reason: the faster the prover's radio answers, the less room an impostor has.

Why radio, and not a laser or a fibre? Light in glass runs a third slower than light in air, so a fibre gives the impostor
a head start. A laser beam through the air is as fast as radio, but it has to be aimed, and fog stops it. Radio
goes at the speed of light, through weather, to a dish that need only point about right.

#### Slide: Position verification is a race against light

![Two verifiers either side of a prover; the challenges and the answers as lines in space and time](img/t1_01_race.png)

The animation's last frame as one drawing: space across, time upward. The challenges and the answers are lines at
the speed of light, and the shaded stretch is where the answers could have come from.

#### Slide: Twelve nanoseconds of electronics leaves 3.6 m of doubt, at any distance

![The stretch the prover could be in, for three radios, drawn to scale on a link of 1 km and enlarged](img/t1_position_slack.png)

The stretch is the speed of light times the turnaround, whatever the distance between the verifiers. A clocked
software radio that takes 1.72 µs (published, [arXiv:2404.09660](https://arxiv.org/abs/2404.09660)) leaves 516 m,
half of a link of 1 km. Rev A took 20 to 25 ns (measured): 6 to 7.5 m. This board should take 11.9 ns from jack to jack: 3.6 m.
When its logic waits a moment for the signal to settle (section 9) that becomes about 13 ns, and 3.9 m. Only the radio's
share is drawn here.

### 2. The quantum version: one challenge is a photon

![The quantum version: one challenge is a photon](anim/qpv.gif)

[MP4 for a slide](anim/qpv.mp4) · [still](anim/qpv.png)

With ordinary messages alone, the race can be cheated by two impostors together (the next animation shows how). So one
challenge is made a thing that cannot be copied: a single photon, polarised in a way that only the verifiers
know. The other challenge, by radio, says how the photon is to be measured. The prover sets its optics as the radio
says, measures the photon, and radios the result to both verifiers. They check that it is right, and that it came in
time.

The radio's half is the same race as before, run twice in every round: hear how to measure and set the optics, then
send the result. Every nanosecond of it is 30 cm of room for an impostor.

#### Why one challenge is a photon

![Two impostors can cheat a race, but not copy a photon](anim/impostors.gif)

[MP4 for a slide](anim/impostors.mp4) · [still](anim/impostors.png)

Let the place be empty, and put an impostor on either side of it. With ordinary messages each of them catches the nearer
challenge, keeps a copy, and lets the other copy run on. Soon both have both challenges, and each answers the verifier
on their own side. Both answers are right and in time, and nobody stood at the place.

A single photon spoils this. The impostor who meets it first can let it pass, and then has nothing to answer from. Or
they can keep it until the radio message arrives and says how to measure it, but then the result reaches the farther
verifier too late. Or they can measure it at once, before knowing how, and pass on what they saw. Measured the wrong
way, a photon gives a random answer, and there is no second photon to try again. What they cannot do is copy it: no
machine can copy an unknown quantum state.

The best that such a pair can do is to be right 85 % of the time, or wrong in one round of seven (cos² 22.5°:
[arXiv:1009.2490](https://arxiv.org/abs/1009.2490), [arXiv:2405.13717](https://arxiv.org/abs/2405.13717)). An honest
prover with perfect parts is never wrong, so thirty rounds would settle it. Real optics make errors of their own and
lose most of the photons, and then it takes many more rounds, and protocols made for that, to tell the two apart.
(Impostors who share entangled particles beforehand can do better, and protocols are designed to make them need a
great many. That is the physicists' half of the problem.)

#### Slide: The radio is two short legs of the prover's loop

![The prover's loop: the card, the Pockels cell, the photon detector, the card again, with the least each can take](img/t1_02_station.png)

The same round as hardware. The radio's challenge names a measurement basis. The card hears it and triggers a Pockels
cell, a crystal that turns the photon's polarisation when a voltage is put across it; the cell sets the basis; the
photon, sent so as to arrive just after the cell has turned, is detected; the card sends the click back by radio. The
card is in the loop twice: radio in to trigger out (13 to 14 ns), and detector in to radio out (about 9 ns). Both are
estimates.

The optics take longer than the card: the least the whole loop can take is about 72 ns, ±11 m. Two metres of cable, there
and back, cost more than one pass through the card. So the card carries the detectors' inputs and the triggers' outputs
itself, next to the radio ([`docs/EXPERIMENT_SETUP.md`](../EXPERIMENT_SETUP.md), section 1).

## Part 2. How a radio carries a message

![One message, five forms](anim/forms.gif)

[MP4 for a slide](anim/forms.mp4) · [still](anim/forms.png)

Before the details, the whole idea. A message is a name: one of eight, so three bits are enough to write it down. Bits
cannot fly, so the message changes its form on the way. The bits choose a point on a grid. The point sets a wave: how
tall it is, and where its crests stand. The wave crosses the air. At the other end it is turned back into a point, and
four comparators each ask one question about that point: is it past my line? The pattern of their answers belongs to one
message only, and so the bits are back.

Every section of this part is one of those changes, looked at more closely.

#### Slide: The whole way: a message in, the answer out

![The far station, the air, and this card's parts, with the tutorial's section numbers, over a time line](img/t1_00_map.png)

The rest of this tutorial on one page. A message leaves the far station, crosses the air, and passes through this
card's receive side to the FPGA. The FPGA's table chooses the answer, and it goes out through the transmit side. The
number at each part is the section that explains it. The strip below is the same way as time, to scale; section 13
goes through it.

### 3. One wave, two numbers: I and Q

![One wave, two numbers: I and Q](anim/iq.gif)

[MP4 for a slide](anim/iq.mp4) · [still](anim/iq.png)

A radio wave at one frequency is as simple as a signal gets. It goes up and down, here 5.8 billion times a second,
and only two things about it can be changed: how high it goes, and when it peaks. Engineers draw it as an arrow that
turns once a cycle. The wave is that arrow seen from the side. The arrow's length is the wave's height, its
*amplitude*. The angle by which it leads a reference arrow is its timing, its *phase*.

Now turn the paper along with the reference. The reference stands still, and so does the signal's arrow: its tip is
a point. The point's two coordinates are called **I** ("in phase": along the reference) and **Q** ("quadrature": a
quarter turn ahead of it). Everything a transmitter does to its carrier is a movement of this point, and everything
a receiver learns is where the point is.

On this board the reference is the bare carrier. The transmitter rests with its point one step out along I: the
*idle*. A message is a move of the point to another place on a grid, held for 20 ns, and back. One of the places is
the origin: for that message the transmitter goes silent.

### 4. Eight wires set the wave

![Eight wires set the wave](anim/modulate.gif)

[MP4 for a slide](anim/modulate.mp4) · [still](anim/modulate.png)

A circuit moves the point with two multipliers, called *mixers*. One multiplies the carrier by a voltage I. The
other multiplies a copy of the carrier, shifted a quarter turn, by a voltage Q. The two products are added, and the
sum is exactly the wave whose point is (I, Q). A chip that does this is an I/Q modulator.

So the logic only has to set two voltages, and it does it in the plainest way. Four wires an axis, all of equal
weight, are joined through resistors: the level is how many of the four are high. Two high is the middle, and each
further wire is one step. Because the weights are equal, a level can never jump the wrong way while wires switch: on
its way from two wires to four it passes three, and nothing else. A small fixed offset on I moves the resting point
one step out, onto the carrier.

**On this board** the wires are LVDS pairs (two wires that always switch in opposite directions, by a few tenths of a
volt: fast, and quiet) from the FPGA's own pins, through 68 ohm resistors, into the modulator
(an ADL5375). There is no converter chip and no clock between the logic and the wave. Four wires give five levels an
axis: a 5 x 5 grid, which is 24 messages and the idle. Using the middle three levels gives a 3 x 3 grid: 8 messages.

#### Slide: A message is one step on the I/Q plane

![The 3 x 3 and 5 x 5 grids on the I/Q plane, and one message against time](img/t1_04_grid.png)

The grid as the receiver sees it, with the idle at its centre, and one axis against time. The dashed lines are the
thresholds of section 9.

### 5. A message is six metres of the wave

![A message is six metres of the wave](anim/air.gif)

[MP4 for a slide](anim/air.mp4) · [still](anim/air.png)

The wave leaves the antenna at the speed of light, 30 cm every nanosecond, and any change made at the transmitter
rides along with it. A 20 ns message is a 6 m piece of the wave with a different height or phase, travelling between
two long stretches of idle. Nothing about it can reach the receiver sooner than the piece itself. The flight time,
3.3 µs for each kilometre, is the part of the delay that belongs to physics.

Two things follow. The receiver cannot know that a message is coming until its front arrives. And it need not wait for
the rest: this board's comparators have decided about 3 ns after the front reaches the receive jack, and their answer is at the FPGA before 5,
while most of the 6 m is still in the air.

The wave also thins as it spreads. After 1 km at 5.8 GHz, one part in 60 billion of the power sent would reach a plain
antenna: 108 decibels (dB) down, where every 10 dB is a factor of ten in power. Dishes at both ends, which concentrate
the beam, win back 48 dB of that. What is left has to stand well clear of the receiver's own noise, and that sets the
range (section 14).

#### How a dish makes a beam

![How a dish makes a beam](anim/beam.gif)

[MP4 for a slide](anim/beam.mp4) · [still](anim/beam.png)

A small antenna sends its wave every way at once, and only a sliver of it goes to the other station. A dish does not
make more power. It makes the parts of the wave agree.

Its shape, a parabola, has one property that matters: from the small antenna in front of it, by way of any point of the
mirror, to a straight line across its mouth, the way is always equally long. So a crest that leaves the small antenna
reaches the whole of that line at one moment, and the wave goes on as a flat front as wide as the dish.

Far away, straight ahead, every part of that front has come equally far. The parts arrive in step and add up. A
little to the side, one edge of the dish is further away than the other, and its part comes late. Draw each part as an
arrow, as in section 3, and lay the arrows end to end: in step they make one long arrow, out of step they curl. When one
edge is about a wavelength late the curl closes on itself, and nothing is left. So the beam is narrow when the dish is
many wavelengths wide.

A wave of 5.8 GHz is 5 cm long. The dishes of this link are about seven of those across, 35 cm (computed from their
24 dBi). That gives a beam about 9° wide, 250 times as strong as a wave sent evenly every way. Listening works
the same way round: the dish gathers 250 times as much from ahead, and is nearly deaf to the side.

### 6. The receiver multiplies by its own carrier

![The receiver multiplies by its own carrier](anim/demodulate.gif)

[MP4 for a slide](anim/demodulate.mp4) · [still](anim/demodulate.png)

The receiver undoes the modulator with the same trick. It multiplies the incoming wave by its own copy of the
carrier and smooths the product. When wave and copy rise and fall together, their product is never negative and its
average is large. When they are a quarter turn apart, the product is negative as often as positive and averages to
nothing. So the average measures how much of the wave is in step with the copy: that is I. A second multiplier, with
a copy a quarter turn ahead, gives Q. The chip is an I/Q demodulator.

The smoothing has to remove the ripple, which is at twice the carrier, and still let the two levels move fast. A
carrier of several GHz leaves room for both: here the ripple is at 11.6 GHz, and the levels pass 0.3 GHz, enough for
a step of about a nanosecond.

**On this board** the demodulator is an ADL5380, after two low-noise amplifiers and a step attenuator. Its I and Q
outputs go through one fast amplifier each, straight to the comparators of section 9.

#### How a circuit multiplies

![How a circuit multiplies: a switch that swaps two wires](anim/flip.gif)

[MP4 for a slide](anim/flip.mp4) · [still](anim/flip.png)

Multiplying sounds like arithmetic. But to do it in numbers one would first have to sample the wave, and that costs time
that this card does not have. A mixer does it with a switch.

Let the wave come in on two wires, one always the opposite of the other. Pass both straight through, and the output is
the wave: times one. Cross them over, and the output is the wave upside down: times minus one. Four transistors are
enough to do either.

Now let the carrier throw the switch, straight for one half of its turn and crossed for the other. When the wave keeps
step with the carrier, the switch turns over each time the wave does, and every trough comes out as a crest: the average
is above zero. When the wave comes half a turn late, the average is below zero by as much. A quarter turn late, it is
zero. So the average tells how much of the wave keeps step with the carrier, and that is I. A second switch, thrown
a quarter turn ahead of the first, tells Q.

Multiplying by a square wave of plus and minus one is not quite multiplying by a smooth carrier. The difference is a
fixed factor, and some faster ripple that the smoothing takes away with the rest. The modulator of section 4 is the
same circuit used the other way: a steady voltage goes in, the carrier throws the switch, and a wave comes out.

### 7. 5.8 GHz from a 25 MHz crystal

![5.8 GHz from a 25 MHz crystal](anim/pll.gif)

[MP4 for a slide](anim/pll.mp4) · [still](anim/pll.png)

Both ends need a carrier: a steady wave at 5.8 GHz. Nothing small enough for a circuit board is both that fast and
steady. (An atomic clock is, but it is an instrument, not a part.) A quartz crystal holds its frequency to parts in a
million, but it rings at tens of megahertz. A tunable oscillator on a chip reaches 6 GHz, but it drifts with every
change of temperature and supply.

A synthesizer joins the two. It counts the fast oscillator's turns and marks every 232nd. It sets those marks
against the crystal's ticks. And it steers the fast oscillator, a little faster when its mark comes late and a little
slower when early, until mark and tick fall together. From then on the oscillator makes exactly 232 turns for each
one of the crystal's: 5.8 GHz from 25 MHz, and over anything longer than some microseconds as
steady as the crystal. The arrangement is called a phase-locked loop.

**On this board** there are two synthesizers, one for the carrier it sends and one for the receiver's copy. The
receiver's (a MAX2871) multiplies a 25 MHz crystal oscillator by 232, and a voltage can pull that crystal's frequency by about
one part in ten thousand either way. The 5.8 GHz moves by the same part, some 0.7 MHz, about twice what two such crystals can
disagree by. That voltage is the handle the next section's loop turns. (On the carriers that
Tutorial 2 uses for timing, 5.25 and 5.75 GHz, the counts are 210 and 230. There both synthesizers can also run from
the station's own clock instead.)

### 8. Lock: stop the picture turning

![Lock: stop the picture turning](anim/lock.gif)

[MP4 for a slide](anim/lock.mp4) · [still](anim/lock.png)

The receiver's copy of the carrier comes from its own oscillator, and two oscillators never agree exactly. One part
in a million at 5.8 GHz is 5.8 kHz: seen from the receiver, the whole picture of points turns 5800 times a second,
and thresholds drawn on the plane would mean nothing.

A feedback loop stops it. It watches the average position of the received point. If the average is above the I axis,
the receiver's oscillator is behind and is sped up; if below, slowed down. The loop comes to rest with the average on
the I axis, on its positive side.

Here the average is the idle, because the grid of messages is centred on it and all messages are sent about equally
often. So however busy the link, there is power at the carrier and exactly one resting place.

Rev A sent data as two opposite points, which average to zero: nothing is left at the carrier to lock to. The classic way out
is the loop that John Costas described in 1956. It multiplies I by Q, and the product shows a turn of the picture
whichever of the two points is being sent. But for the same reason it cannot tell the picture from the picture upside
down: it has two resting places, 0° and 180° (measured). The project is named after that loop. This board does better by
not needing it.

**On this board** the loop runs in the FPGA on samples from an analog-to-digital converter and steers the crystal
oscillator that the receiver's 5.8 GHz is multiplied up from. It may use a clock: it is beside the answer's path, not
in it. It locks in 0.6 to 1.5 ms (simulated, [`sim/lock`](../../sim/lock/carrier_loop.py)).

#### Slide: Idling on the carrier leaves one place to lock

![The lock points of a signal that averages to zero and of one that idles on its carrier](img/t1_06_lock.png)

## Part 3. Deciding without a clock

### 9. The pattern of comparators is the message

![The pattern of comparators is the message](anim/windows.gif)

[MP4 for a slide](anim/windows.mp4) · [still](anim/windows.png)

A comparator makes the simplest decision an electronic part can make. Its output is high while its input is above a
threshold voltage, and low otherwise. It has no clock: it answers as the input crosses, a fixed fraction of a
nanosecond later.

Draw each comparator's threshold as a line on the I/Q plane. Two lines an axis cut the plane into nine windows, one
around each point of the 3 x 3 grid. Which window the signal is in can be read straight from which comparators are
high. A look-up table, a few logic cells that also have no clock, turns that pattern into whatever the answer should
be: wires to the transmitter, or a trigger for the experiment.

The decision is taken on the message's leading edge, as the signal crosses a line. Nothing waits for the message to
end.

**On this board** there are nine comparators (TLV3801, 0.225 ns): four thresholds an axis, enough for the 5 x 5 grid,
and one for the sign of I. They stand 10 mm from the FPGA's connector, and each threshold has its own DAC channel (a digital-to-analog converter: a number in, a voltage out), so
each can be set where its own comparator really trips.

#### Will a threshold be enough? The eye diagram

![How an eye diagram is made, and what closes it](anim/eye.gif)

[MP4 for a slide](anim/eye.mp4) · [still](anim/eye.png)

The usual way to answer that takes one picture. Watch the signal at the comparator for a long time. Take a piece two
messages long, step along by one message, take the next piece, and lay them all over one another. Where the levels
hold still the traces pile up into lines, and where the level changes they cross. Between them are holes that no trace
ever enters, shaped a little like eyes. A threshold through the middle of an eye tells the level above from the
level below, every time, for as long as the eye is open.

So the picture shows two things at once. How tall the eye is says how much more noise the link can stand. How wide it
is says for how long a sampled radio could take its sample. Noise closes it from above and below, slow electronics
from the sides. A comparator never picks a moment: for it, what counts is the height, and how soon after the edge the
eye opens. The next slide is this board's own signal, one message long.

#### Slide: On the way out each threshold is crossed once, at 4.4 ns

![I and Q at the comparators for all 8 messages, with noise, and the moment of decision](img/t1_eye.png)

Not folded this time: idle, step, and idle again, simulated through this board's own chains: the transmit drive, the
modulator, both radio chains as laid on the copper, the demodulator and the amplifiers, with the noise of a link
across a room. All 8 messages of the 3 x 3 grid are overlaid, six noisy runs each. On its way out every trace crosses
its threshold once and stays across until the message ends: the decision is 4.4 ns after the edge reaches the far
modulator ([`sim/concept`](../../sim/concept/NOTES.md)).

#### When the pattern on the way looks like a message

![When the pattern on the way looks like a message](anim/settle.gif)

[MP4 for a slide](anim/settle.mp4) · [still](anim/settle.png)

A finer grid says more with each step, and it brings a new difficulty. In the 5 x 5 grid the way from the idle to a
far point leads through other points' windows. While the signal is in one of them the comparators show a perfectly
good pattern, and it is the wrong one. The table cannot know that the signal is only passing through.

The cure is patience: wait until the signal has had time to arrive, then look. That is the settling delay that turns 11.9 ns into
about 13. The question is what to wait with.
A clock would bring back the wait for its next tick. A chain of gates needs none: each gate passes a change on a
fraction of a nanosecond after it gets it, so the length of the chain is a delay. Here the chain starts when the
signal leaves the idle's own window. When the change comes out of the far end, the answer is let out and held. If the
signal goes back to the idle before that, it was only a peak of noise: the whole chain clears, and nothing was said.

Gates are faster in one chip than in the next, and faster cold than hot. So the chain can also be joined into a ring
that chases its own tail. Counting how often it goes round tells how long a gate takes on this chip today.

**On this board** the 3 x 3 grid can do without the wait, while the paths of I and Q match to 0.3 ns. The 5 x 5 grid
needs 1 to 1.7 ns of it. The chain is written, and it has run in a real FPGA, though without the card.

#### Slide: The wait keeps the wrong answer in

![Waveforms inside an FPGA: a wrong answer 0.58 ns long without the wait, none with it](img/t1_10_chip.png)

This is the first part of the design that is measured and not simulated. In a bare FPGA of the kind this card plugs
into, registers played the comparators: the first switches, and 0.7 ns later the second. One output of the table ought
to say the same before and after. Without the wait it says something else in between. With 12 gates of waiting it does
not move, and another output, which ought to answer, does so 2.4 ns after the first comparator. How a chip with a
clock of 4 ns can draw such a picture of itself is in
[Tutorial 2, section 10](2_sharing_time_across_the_link.md#10-measuring-what-is-smaller-than-the-smallest-step).

The test paid for itself. The ring counted two turns for each one, because the gates of the chain do not all hear the
"clear" at the same moment. In the simulation every wire had been equally long. It is mended, and
[`docs/research/FASTPATH_TIMING.md`](../research/FASTPATH_TIMING.md) has the numbers.

### 10. A sampler waits for its clock; a comparator does not

![A sampler waits for its clock; a comparator does not](anim/clockless.gif)

[MP4 for a slide](anim/clockless.mp4) · [still](anim/clockless.png)

Almost every digital radio works another way. It measures I and Q many times a second with an analog-to-digital
converter and does the rest as arithmetic. That is flexible, and it is slow in one particular way: every step waits
for a clock. The converter on this very card hands each sample down nine internal stages, one a tick, before the
number comes out: 112 ns at 80 million samples a second (its data sheet). A signal that just missed a tick waits up to
12.5 ns more for the next; the animation shows 120 ns in all. This card's amplifier and comparator have answered after
1.4 ns, the climb of the edge included. In 120 ns light travels 36 m, and all of it is doubt about where the prover
is.

None of that waiting is thinking. So the answer's path on this card has no clock in it at all. Comparators decide, a
look-up table combines, and the result leaves the FPGA's pins, each as fast as the signal moves. The converter is
still on the card, beside the path, for the slow jobs: holding lock and setting levels.

#### Slide: No clock in the answer's path

![A sampled radio's waits beside this card's path, to one scale](img/t1_03_clockless.png)

The parts of a sampled radio in a row, and this card's in a row below. The bars compare times, to one scale. The second bar is another
fast way into an FPGA and out again, its gigabit serial ports: 32 to 42 ns (measured on a ZCU102), before anything has been decided.

### 11. Inside the FPGA: a table, not a program

![Inside the FPGA: a table, not a program](anim/table.gif)

[MP4 for a slide](anim/table.mp4) · [still](anim/table.png)

An FPGA is a chip full of small look-up tables and the wiring to join them as one likes. A look-up table is the
simplest thing digital logic can be: a few wires in, one wire out, and for every pattern of the inputs a stored 0 or
1. It computes nothing and waits for nothing. When an input changes, the output follows as fast as the transistors
switch.

Most designs put a clocked register after every table, so that everything moves in step, and that is where the
waiting of the last section comes from. On this card's fast path the registers are left out. The comparators' wires
come in at the pins, and each wire to the transmitter, and each trigger line for the experiment, is one table of
them. What the answer is for each pattern is whatever has been written into the tables: in the animation, to send
back the point that was heard; in an experiment, the protocol's rule. A new rule is a new set of tables loaded into
the FPGA, and no copper changes.

The animation draws the 3 x 3 grid's four wires and nine cells. The real tables take all eight comparators and have
256 entries each, so that they can hold any rule at all
([`docs/research/FASTPATH_TIMING.md`](../research/FASTPATH_TIMING.md)).

Pin to pin that takes about 3.2 ns on a ZCU102. The FPGA tools' timing analysis promises, for any chip that may be sold, no more than
4.6 ns (a slow one, hot) and no less than 1.7. The second is a promise about the quickest edge on the quickest chip, and nobody should count on it: the slowest
edge on that same chip takes some 3 ns. What a real chip does was measured on one, without this card: its gates and wires take 0.71 to 0.73 of the slow
chip's time, and so the 3.2. From pin to pin it has not been measured yet. It is the largest single leg of the 11.9 ns.

#### How long is a wire that nobody can reach?

![A wire hears its own echo](anim/wireecho.gif)

[MP4 for a slide](anim/wireecho.mp4) · [still](anim/wireecho.png)

There is a leg that is easy to forget. The FPGA sits on a board that was bought, 12 cm from the plug that this card goes
into, and nobody writes down how long the wires between the two are. The first estimate of this card's speed guessed half
a nanosecond for them, there and back. They take three. (The wires are about twice as long as the way: they wind, so that all of them come out alike.)

The FPGA can measure it alone, with nothing plugged in. One of its pins switches on. A long wire does not follow at once:
the news has to travel along it, and until it has been to the end and back the pin feels only the wire, which holds it down
at a third of the full voltage. At the open end the wave cannot go on. It piles up to twice its height and turns round, and
when it comes home it lifts the pin past the half, where the pin's own input says "1". So the wire's length is a waiting
time: 3.2 ns there and back, 1.6 ns one way (measured on a ZCU102, on 34 pins, all alike to 0.04 ns).

One doubt is left: when did the edge leave? The film's last picture answers it with two records of the same pin. If the
pin was switched off only a moment before, it has not come to rest, and the same step carries it over the half at once. If
it has rested, only the echo can. The time between the two is the echo's alone, and everything the chip adds on the way
drops out.

Every answer goes along such a wire twice, in from the plug and out to it: 3.1 ns of the 11.9, with the plug itself. (Of the 1.6 ns about 0.1 is inside the chip's own
case, and the sum counts that with the chip.)
([`gateware/fastpath/wires`](../../gateware/fastpath/wires), and
[what was done](../../gateware/timing/nocard/BOARD_TEST.md#how-long-the-boards-own-wires-to-j5-are-2026-12-29-measured).)

#### Slide: A chain of gates is a clock-free timer

![Delay against the number of gates, measured, between the tools' slowest and fastest chip](img/t1_11_gates.png)

The chain of section 9, measured gate by gate in the same FPGA. The band is what the tools promise for any chip, from
a fast one in the cold to a slow one in the heat (the slowest edge on each). A real one at room temperature stands near the fast edge.

## Part 4. This board

### 12. One message through the card: wave, bits, wave

![One message through the card: wave, bits, wave](anim/through.gif)

[MP4 for a slide](anim/through.mp4) · [still](anim/through.png)

Everything so far, on one time axis: what a probe would show at five places on the board while one challenge comes
in and its answer goes out. The step in the wave reaches the receive jack. Amplified and mixed down, it is a level,
I, that rises towards its threshold. As it crosses, a comparator flips, and from there to the transmit wires the
message is bits. The FPGA takes the comparators' pattern through one look-up table and switches the wires. The wires
set the modulator, and the answer leaves the transmit jack as a step in the outgoing wave.

No trace in the picture waits for anything. Each starts as soon as the one above it allows, and the delays between
them are the time signals take to cross copper and silicon.

### 13. Twelve nanoseconds, leg by leg

![Twelve nanoseconds, leg by leg](anim/turnaround.gif)

[MP4 for a slide](anim/turnaround.mp4) · [still](anim/turnaround.png)

The same path as a budget, from the receive jack to the transmit jack. Each leg is a delay set by physics or by a data
sheet: the amplifiers, the copper between parts, the edge's own rise, the comparator, the FPGA board's wires, the FPGA
from pin to pin, and the same again on the way out. They add up to 11.9 ns (estimated; 9.9 to 15.1 ns over temperature,
supply and the spread between parts). In that time light goes 3.6 m. The settling delay of section 9, where the logic uses
one, adds 1 to 1.7 ns.

A quarter of it is the FPGA. Two fifths, 5 ns, is copper: a signal on a circuit board covers about 15 cm a
nanosecond, so distance on the board is delay. Of those 5 ns, 3 are in the board that was bought, and no change on this
card wins them back. A carrier with its connector right beside the FPGA would.

#### How do you time twelve nanoseconds?

![How to time twelve nanoseconds](anim/ownring.gif)

[MP4 for a slide](anim/ownring.mp4) · [still](anim/ownring.png)

A sum of delays is a prediction. To check it one would like a stopwatch between the receive jack and the transmit jack, and
12 ns is short for any stopwatch. The way out is old, and chip makers use it for their gates: let the thing time itself.

Join the transmit jack to the receive jack with a cable, and with 40 dB of attenuators in it, because the transmitter by itself is far too strong
for the receiver. Take two points of the grid, call them low and high, and fill the FPGA's table with a contrary rule: hear low, say high;
hear high, say low. Now no answer can stand. Each one goes round, is heard, and is turned over, and the card flips back and
forth as fast as its own delay lets it. One flip is one trip round. A counter needs no speed for this, only patience: 9,695 flips in 164 µs are
16.9 ns for each trip. The cable and its attenuators are 5 ns of that, which can be measured alone. The rest is the card.

The same trick finds a single late part. Let only one of the eight comparators steer the ring, then the next: they ought to
agree. The bring-up program does that for every comparator and every output pair. (The method's own error is about 2 ps, simulated in
[`sim/concept/ring.py`](../../sim/concept/ring.py). The numbers in the film are computed ones: there is no card yet.)

#### Slide: Every fast signal goes straight to the FPGA's pins

![The card's block diagram: receive chain, comparators, FPGA, resistor network, transmit chain, inputs and outputs](img/t1_05_card.png)

The card is an FMC mezzanine: it plugs onto an FPGA board (a ZCU102, ZC706 or ZedBoard). Along the bottom, the receive
side: antenna jack, low-noise amplifiers, I/Q demodulator, amplifiers, comparators, and from them LVDS pairs straight
into the FPGA. Along the top, the transmit side: eight of the FPGA's own LVDS outputs, added through resistors,
drive the I/Q modulator. In the middle, the experiment's own signals, on the same kind of path: six inputs for photon
detectors and six 5 V outputs for Pockels-cell triggers. The FPGA uses look-up tables only, with no flip-flop in the
path. Everything slow (carrier lock, synthesizers, thresholds, self-test) runs beside the path.

#### Slide: The signal crosses the board once each way

![The board from above with the receive path along one edge and the transmit path along the other](img/t1_07_board.png)

The same blocks on the board as drawn, transmit above and receive below as in the diagram (rev C, 213 x 68.5 mm, eight
layers). The antenna jacks are at the free end and the FPGA's connector at the other, so each signal crosses the board
once and never turns back. The receive chain runs along one long edge and the transmit chain along the other, as far
apart as the board allows.

#### Slide: This card's share of the copper: 1.8 ns, laid before all else

![Rev C's routed copper with the receive path, the transmit path and the 50 ohm lines drawn over it](img/t1_09_copper.png)

The board as its copper, all eight layers at once. A script lays the fast path's pairs before anything else is
routed, each as a pair from end to end, and the rest of the routing goes round them. Receive, in blue: the
demodulator's I and Q run 97 mm between two ground planes to the amplifiers and the comparators beside the FPGA's
connector. Transmit, in green: eight pairs leave the connector on one layer with no via, meet their resistors, and
two summed pairs run 81 mm to the modulator. Each way is 0.9 ns. The other 3 ns of copper are in the board that the card
plugs into, and were there before.

#### Slide: The last board took 20 to 25 ns; this one should take 12

![The turnaround leg by leg, the last board beside this one](img/t1_latency_legs.png)

Against rev A's measured total. The four large savings: 1.1 ns instead of 7.5 until the received edge reaches its
threshold (a wider demodulator and amplifiers), a 0.225 ns comparator with LVDS outputs instead of a 4.4 ns one, 3.2 ns through
a larger and faster FPGA instead of 5.6, and LVDS pins straight into the modulator instead of a 2.4 ns driver.

The first bar has a story. Rev A's received edge was 5 to 9 ns slower than its own model, because the model had left out
its long wires ([Tutorial 3, section 6](3_from_concept_to_copper.md#6-a-long-wire-is-slow-to-fill)). This board's are short,
and its edge is still the first thing to measure once it is built.

### 14. What limits it: noise, range, and what else is in the air

#### First: what is a decibel?

![Decibels: count the zeros](anim/decibel.gif)

[MP4 for a slide](anim/decibel.mp4) · [still](anim/decibel.png)

One card sends 100 milliwatts. One kilometre away the other receives 40 billionths of a watt. No drawing can show
both on a plain scale: were the first bar a kilometre tall, the second would be less than half a millimetre. So radio engineers count
factors of ten. **Ten times more is 10 decibels (dB) up, ten times less is 10 down.** A hundred times is 20, a
thousand times is 30, and twice is very nearly 3.

It makes long chains easy. Each thing on a wave's way multiplies its power by something, and in decibels multiplying
becomes adding: a dish that aims the wave, so that it is 250 times stronger straight ahead, is +24, and the spreading
over the first kilometre is −108. (The next kilometre costs only 6 more, because it only doubles the distance.) A power can be
written the same way, if everybody starts from the same place. Counted from one milliwatt the unit is called dBm:
100 milliwatts is +20 dBm, and 40 nanowatts is −44 dBm.

#### Why the noise matters all the time

![Why 32 dB: a peak of noise is a false message](anim/noise.gif)

[MP4 for a slide](anim/noise.mp4) · [still](anim/noise.png)

A decision with no clock has no moment at which noise is ignored. A clocked receiver looks at its signal once a
symbol and is blind in between. A comparator is always looking, and a peak of noise that crosses its line while the
link idles is a false message.

How often that happens depends on how far the line is from the idle, counted in units of the noise's own size. That
count is what a signal-to-noise ratio measures. It too is given in decibels: 32 dB is a signal 1600 times as strong as
the noise. And the dependence is very steep, because large peaks of noise are
rare in the way the tails of a bell curve are rare. In the animation the same noise is drawn at four strengths. At
20 dB of signal to noise, peaks cross all the time. At 26 dB the trace looks clean, yet a million peaks a second
still cross. At 29 dB, 800 a second. At 32 dB, one an hour. (The signal is counted at the grid's farthest point, where the transmitter gives all it has. The
idle, beside which the noise does its harm, is 7 dB weaker.) So there is a least signal to noise that the link needs,
and from it a greatest distance.

#### Slide: The noise allows 1 of 8 from 32 dB, 1 of 24 from 36 dB

![False messages an hour against signal to noise, for the two grids](img/t1_snr_needed.png)

For one false message an hour the 3 x 3 grid needs 32 dB, and the 5 x 5 grid 36 dB (simulated). Both are counted as
the link budget below counts them: the signal at the grid's farthest point, over the noise in 200 MHz. (The 200 MHz are a yardstick, so that all links are counted alike; the receiver itself is open wider.) The
5 x 5 grid's farthest point is 11 dB above its idle and not 7, and that is the 4 dB between the two. How long the
logic waits before it believes the comparators moves both by a decibel either way, because most peaks of noise are
over in a fraction of a nanosecond. That is the width of the bands. At the left edge the logic waits 1 ns, and the
card answers in about 13 ns; at the right edge it does not wait, and answers in 11.9.

The 5 x 5 grid has one more need. A step of two grid squares crosses two thresholds, and for 0.7 ns between them the
comparators show a different, valid message. The logic therefore waits for a short settling delay after the first
comparator trips (1 to 1.7 ns) before it lets the answer out. On the 3 x 3 grid a diagonal step crosses two
thresholds as well, one on each axis, but within 0.1 ns of each other: too short to matter, so it can do without.

#### How many photons is that?

![How many photons is that?](anim/photons.gif)

[MP4 for a slide](anim/photons.mp4) · [still](anim/photons.png)

Anyone from a quantum optics lab knows this plane already. I and Q are the two quadratures of one mode of the field, and a
receiver that measures both at once is a dual homodyne detector. Only the numbers are different, and photons are the unit
that shows how different.

In the 1.5 ns that the comparators' filter looks at, over a link of 1 km, one step of the grid is 3.2 million photons. The
noise is 2000: about 1000 because the surroundings are warm, and 1000 more from the receiver itself. The trembling that
quantum mechanics asks for is there as well: half a photon in an empty mode, and half a photon more for whoever measures I
and Q both. Beside 2000, nobody will ever see it here.

- **For a radio astronomer** the numbers are the other way round. A bright source in the sky, a quasar of one jansky, puts about
  half a photon into each such look of a 25 m dish. A cooled telescope, with 25 K of noise in all, adds 90. So a telescope averages:
  over a million looks for that source, which is 1.5 ms, and for one a thousand times fainter over a million times as many, which is
  25 minutes (for a signal five times its own uncertainty). Two telescopes add their waves in step, for minutes at a time, so their
  clocks must hold still that long (Tutorial 2).
- **For a quantum physicist** it says why the photon in the protocol is light. In a mode of 1550 nm light the surroundings put
  0.000 000 000 000 01 photons, so a detector that counts clicks can see a single one. (I and Q of that light would still tremble
  by their one photon. A photon counter does not notice it.) At 5.8 GHz a single photon would drown among 1000. The other challenge, which
  needs no secrecy but only speed, can go by radio.

The counting is in [`sim/concept/photons.py`](../../sim/concept/photons.py) (computed).

#### Real parts bend the grid

![Real parts bend the grid](anim/bent.gif)

[MP4 for a slide](anim/bent.mp4) · [still](anim/bent.png)

Noise is not the only thing that moves a point. Each message should land in the middle of its window, half a step from
the nearest threshold, and real parts use up some of that half step before any noise arrives.

The largest is the carrier's leak. A modulator told to send nothing still lets a little bare carrier through. Added to every
message, that is the same small push for all of them, and at 5.8 GHz it is as large as the whole half step. Worse, the
receiver's lock knows only that the idle belongs on +I. It turns the picture until the idle is there, and the far
points, which turn with it, miss their windows. The cure is to send the opposite push: four small voltages at the
modulator's inputs, set until the leak is gone. The leak changes with temperature, so they are set on a warm board.

The other three are smaller. The mixers' two copies of the carrier are a degree or two away from a true quarter turn, so
the squares of the grid lean. The transmit amplifier gives a little less than it should at full power, so the corners are
pulled in. And the oscillators tremble: their phase wanders by about a degree, which swings the whole picture round the
origin, and the far points the furthest. That is one more reason why a finer grid is harder than its spacing says.

What cannot be trimmed can be followed. Each threshold is set half way between the messages as they really arrive, not
where the drawing has them. Then the 5 x 5 grid keeps 0.29 of its half step of 0.50, before noise and trembling, in 99 boards of 100, even 10 °C away from
where the leak was trimmed; the 3 x 3 grid keeps 0.43 (computed, [`sim/concept`](../../sim/concept/NOTES.md), section 6).

#### Follow the power across the link

![Follow the power: 100 mW leaves, 40 nW is plenty](anim/budget.gif)

[MP4 for a slide](anim/budget.mp4) · [still](anim/budget.png)

How far does the link reach, then? Follow the power from one card to the other, in decibels. It is one sum.

The transmitter's 100 mW is aimed by a dish, up 24. A kilometre of air takes 108, simply because the wave spreads.
The other dish gathers, up 24, and 4 are allowed for cables, connectors and dishes that point a little wrong. What
arrives is 40 billionths of a watt. That is plenty, because the receiver's own noise is 27 000 times smaller still,
44 dB lower. The 3 x 3 grid needs 32 of those 44, and 6 are held back for a rainy day. Six are left over. Each
doubling of the distance spreads the same power over four times the area and costs 6, so they buy one doubling, and
the reach is 2 km.

#### Slide: Two small dishes carry the 3 x 3 grid for 1 to 2 km

![Signal to noise against distance, with the grids' needs](img/t1_08_range.png)

The link budget at 5.8 GHz with a dish at each end that gathers 250 times what a plain antenna would (24 dBi) and the
card at the dish: 100 mW (+20 dBm) at the transmitter's peak gives 44 dB of signal to noise at 1 km, with 4 dB allowed
for cables and pointing (estimated). Holding 6 dB back for weather, the 3 x 3 grid reaches 2.0 km and the 5 x 5 grid
1.3 km. A +27 dBm amplifier and a low-noise amplifier at each dish take that to 4.6 and 2.8 km; the antenna jacks can
already feed them DC ([`docs/ROOF_AND_LAB.md`](../ROOF_AND_LAB.md), section 4). The thick bar is what the lab's own two
dishes would do. They gather less than the 24 dBi that is printed on them, as "A dish has an echo of its own", below, tells.

#### The message comes twice

![The same message, twice](anim/echo.gif)

[MP4 for a slide](anim/echo.mp4) · [still](anim/echo.png)

So far the wave had one way to go. In fact it takes every way there is. Part of it goes down to the ground, is thrown
back as from a dull mirror, and reaches the other dish as well. That way is longer, so this copy comes late: 30 cm of
detour is one nanosecond.

While the link idles nobody can tell. The wave and its copy add up to one steady wave, and the receiver takes the sum
for the idle. A message is different, because it begins and ends. When it has ended, its copy is still arriving, and
if the copy is strong enough it stands past a threshold. The comparators cannot know that this is old news. They
report a message, and the card answers something that nobody sent.

There are three cures, and this link uses all of them:

- **Send little of the wave to where it could come back from.** That is what a dish is for. In a room 8 m long, wide
  horns let the walls send back a copy 13 dB down, a twentieth of the power; dishes make it 27 dB, a five-hundredth
  (computed for 200 rooms).
- **Set the thresholds on messages as they arrive**, not on the idle alone, so that copies which come early are
  already counted in.
- **Be silent for a while after each answer.** A copy can only come after its own message, so for a tenth of a
  microsecond the card says nothing. This needs a clock, and the answer's path has none. That is no contradiction:
  the clock only decides when an answer ends. It never makes one wait.

On a roof there is a fourth: the right height. The ground turns the copy upside down. If the copy's way is also half a
wave longer, 2.6 cm, it is in step again with the wave itself, and helps rather than hurts. For dishes 1 km apart that is
3.6 m above the open roof or ground between them
([`docs/ROOF_AND_LAB.md`](../ROOF_AND_LAB.md), section 4).

The antenna's own cable makes a copy too. A little of the wave turns round where the cable meets the card, runs back up,
turns round again at the antenna, and comes down a second time. What keeps that copy faint is a good match at the card's
jack: [Tutorial 3](3_from_concept_to_copper.md), section 11, shows how one is made.

#### A dish has an echo of its own

![A dish has an echo of its own](anim/inside.gif)

[MP4 for a slide](anim/inside.mp4) · [still](anim/inside.png)

A dish looks like the simplest thing in the whole link: a mirror. But the mirror only turns the wave. What makes the wave
is a small antenna in front of it, and a lead carries the signal from the plug, through the middle of the mirror, out to
that small antenna. So the wave first travels away along the lead, for 1.1 ns, then back to the mirror, for half a
nanosecond, and only then leaves for the other station.

That has two consequences, and both could be measured on the two grid dishes that the lab already owns.

- **It costs time.** One pass through a dish takes 1.6 ns. A station that hears a question and answers it passes through
  a dish twice, so 3.2 ns come on top of the card's 11.9. No electronics can win them back; a shorter lead can.
- **It makes copies.** Wherever the wave meets a change, a little turns round. Some goes from the small antenna back to
  the plug and out again, and is late by twice the lead: 2 ns. Some goes from the mirror back to the small antenna and
  out again, and is late by twice that way: 1 ns. Each copy carries about a sixtieth of the power, which is an eighth of
  the field that the animation draws. (From the lengths one expects 1.0 and 2.1 ns; measured were 1.2 and 2.0. That the copies really take these two ways is likely, not shown.)

What does it do to a message? Its end is a little less sharp. With nine points on the plane the steps are large and
nothing goes wrong: in the simulation, with these antennas and every other known fault at once, 14 400 messages of
14 400 were read correctly. With twenty-five points the steps are half as large, and the logic must wait a little longer
before it believes its comparators, 1.65 ns in place of 1.2 (13.5 ns for the answer). Then 15 of 7200 were wrong at the worse of two carriers; with 1.2
it was 154.

The measurement had one more surprise. The dishes are sold as 24 dBi, which means that they gather 250 times what a
plain antenna would. Measured, they gather 80 to 160 times. So with these two dishes the 3 x 3 grid reaches 1.1 to
1.9 km, not the 2.0 of the sum. (It is not worse than that because the measurement already holds most of the 4 dB that the sum sets
aside for cables and pointing.) A number from a catalogue is a promise; put your own measurement into the sum
as soon as you have one.

#### A quick edge takes a lot of room

![A quick edge is made of many tones](anim/tones.gif)

[MP4 for a slide](anim/tones.mp4) · [still](anim/tones.png)

A carrier by itself is one pure tone. It takes no room at all: another station could sit right beside it. A message
takes room, because a message is a change.

Any shape, however sharp its corners, can be built by adding smooth waves. One slow wave gives the message's rough
outline, with edges of 9 ns. A second wave, three times as quick and a third as tall, makes the edges steeper. A
third, five times as quick and a fifth as tall, makes them steeper again, and so on through the odd numbers. For an edge of 1 ns it takes tones of up to about 400 million turns a second. Put
such a message on a carrier, and each of its tones appears twice, once above the carrier and once below it. So the
message spreads over the air on both sides.

**That is why speed costs bandwidth: the quicker the edge, the wider the message.** This card's messages fill 534 MHz
(99 % of their power, computed). A Wi-Fi channel is 20 MHz wide, and the whole 5.8 GHz band that is open to everybody
is 125. That is why the link needs a licence of its own outdoors. A gentler edge would fit into less, but the
edge is what makes this answer quick.

#### Other people's waves

![The price of speed: an open window](anim/window.gif)

[MP4 for a slide](anim/window.mp4) · [still](anim/window.png)

What a sender spreads out, the receiver must let in. A radio usually shares the air by listening through a narrow
window. Each user has a channel, and a filter shuts out everything beside it. But a narrow filter is slow. It is like a heavy wheel: it takes time to start and time to stop.
Through a window as wide as a Wi-Fi channel, 20 MHz, an edge takes 35 ns to come in, three times as long as this
card's whole answer.

The rule is simple: the width of the window times the time of the edge is about 0.7. An edge of 1 ns needs a window
0.7 GHz wide, and so this card's receiver is open that far. **That is the price of speed. Whoever else sends within
0.7 GHz is heard too.** Their waves push the point about on the I/Q plane, as noise does. A weak one stays inside the
threshold. A strong one reaches it, and is a false message.

How strong is too strong? For a link of 1 km, an outdoor Wi-Fi access point should be half a kilometre away from the
line between the dishes, if it uses our own frequency (computed, in open air). That is why a dish helps twice: it
gathers the wanted wave, and it is nearly deaf to the side. The other help is to listen only when a message can come.

#### Hearing a whisper while you shout

![How to hear a whisper while you shout](anim/shout.gif)

[MP4 for a slide](anim/shout.mp4) · [still](anim/shout.png)

In the position experiment every station sends all the time, so that the others can stay locked to its carrier. The
prover therefore listens while it sends. Its own 100 mW leaves from a dish beside the one that catches a message of
40 nanowatts: two million times stronger, a step away.

Three things keep the two apart. The dishes look away from each other, so little gets across. The two waves have
different carriers, so in the receiver the wrong one turns into a fast ripple, and part of that is smoothed away with the
rest. And a filter in front of the receiver can let one carrier through and hold the other back.

The filter has a price that no better part can avoid. To tell two pitches apart, one has to listen until they have
drifted apart by about one beat. For carriers 500 MHz apart one beat is 2 ns, and the filter that a link of 1 km would need
adds 1.8 ns to the answer (computed). A musician knows the same rule: two notes that lie close together
take a moment to tell apart. So the better way is to put the carriers further apart, and to spend the effort on the
dishes. With 900 MHz between the carriers and dishes that keep all but a millionth from getting across (60 dB; 65 to be safe with every other fault at once), the 3 x 3 grid needs
no filter. And one thing no filter in front of the receiver can take away: the faint noise that our own transmitter makes on the
very pitch we listen to. Only the dishes keep that out ([`sim/concept`](../../sim/concept/NOTES.md), section 7; how well two dishes really do is still to be measured).

### 15. For the record: three more of this board's numbers

These three are for a reader who wants to check the design, not for a first talk.

#### Slide: Decided in 4.2 to 4.8 ns, noise and all

![Time to the decision against signal to noise, for the two grids](img/t1_decision_time.png)

A threshold crossed on a sloping edge is crossed a little early or late when noise rides on the edge. This is how
much: the band holds 98 % of decisions. At the signal to noise the grid needs anyway, noise makes the latest of
them less than 0.3 ns later than the middle one.
Noise costs errors long before it costs time.

#### Slide: Every window must be set by its own comparator

![Where the windows' edges can lie on the grid, uncalibrated and calibrated](img/t1_window_tolerance.png)

A threshold is a voltage from a DAC, compared with one wire of the amplifier's output pair. Part
tolerances move both: the pair's common level alone differs by about 21 mV from board to board. With only the
amplifier's own offset taken out (the wide bands), an edge of the 5 x 5 grid can lie on top of a grid point. So the
program sweeps each comparator's own DAC channel across the idle signal, finds where
that comparator really trips, and sets it from that. The narrow bands are what is left, with 20 °C of drift after the
sweep (simulated over 200 000 boards, [`sim/circuit`](../../sim/circuit/NOTES.md)).

#### Slide: The five transmit levels land within 4 % of a step

![The transmit levels as designed and their spread with tolerance](img/t1_tx_levels.png)

Four pairs that were exactly alike would each add the same step, and the five levels would lie on a straight line. They
are not quite alike. With 1 % resistors and 2 % between pairs, the levels land within 4 % of a step of that line,
against a limit of 20 % of a step (simulated from the FPGA maker's own models of its pins).

---

## What is known and what is not

| | |
|---|---|
| measured, in an FPGA without the card | the settling delay and its gates: 0.71 to 0.73 of the time that the tools give for the slowest chip; the FPGA board's own wires: 1.6 ns each way, by their echo |
| measured, on rev A | 20.4 to 25 ns turnaround; a Costas loop with two lock points; a received edge that takes 11.5 to 15.8 ns to rise |
| measured, on the lab's two grid dishes | 1.6 ns for one pass; copies 1 and 2 ns late; 19 to 22 dBi, where 24 is printed |
| simulated or estimated, for this board | everything else above: 11.9 ns typical (about 13 with a settling delay), 32 and 36 dB, 2.0 km |
| the first things to measure on a built board | the received edge at the comparators; the turnaround, jack to jack; the false-message rate against level |

The sources: [`sim/concept/NOTES.md`](../../sim/concept/NOTES.md) (noise, timing, position),
[`sim/circuit/NOTES.md`](../../sim/circuit/NOTES.md) (levels, tolerances),
[`docs/research/LATENCY_ESTIMATE.md`](../research/LATENCY_ESTIMATE.md), and the pictures' own scripts:
[`anims.py`](anims.py), [`figs_method.py`](figs_method.py) and [`figs_board.py`](figs_board.py).
