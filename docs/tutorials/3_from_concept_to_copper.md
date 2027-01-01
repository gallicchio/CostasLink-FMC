# Tutorial 3: from concept to copper

How a board like this is checked before it is ordered, for people who build instruments and have been bitten by a
board that came back wrong. The claim is modest: none of this replaces the bench. It moves the faults that a
computer can find to the weeks before the order, where they cost an afternoon each.

Twelve animations and eleven slides. Each section first says in plain words what question its model answers, then what it
found on this board. Each animation is in [`anim/`](anim/) as an MP4 for a slide, a GIF and a still; each slide is a
PNG and an SVG in [`img/`](img/). The tag at the top right says whether a picture is a **concept**, a **design**,
**computed**, **estimated** or **simulated**. Nothing of this board is measured: no rev C board exists. The one
measurement in this tutorial is of the board before it (section 6).

All slides in order: [the gallery](README.md). Before this:
[Tutorial 1, a radio that answers in twelve nanoseconds](1_a_radio_that_answers_in_twelve_nanoseconds.md) and
[Tutorial 2, sharing time across the link](2_sharing_time_across_the_link.md).

---

#### Slide: Where each lesson lives on the board

![The board from above, with the tutorial's section numbers at the parts they are about](img/t3_00_board.png)

The signal comes in along the lower edge and goes out along the upper one. The numbers are the sections below, each at the part that taught it.

### 1. Six models, each catching what the last could not

![Six models from the idea down to heat, with what each one caught](img/t3_01_ladder.png)

The whole tutorial on one slide. Each model answers a question that the one above it cannot ask, and all but the last
are finer than the one above. Each line on the right is a fault or a number that its model found in this design, and
that the models above it had passed:

| the model | where | what it caught here |
|---|---|---|
| the idea: timing and noise of the decision | [`sim/concept`](../../sim/concept/NOTES.md) | the grids need 32 and 36 dB, not the 30 and 34 written down; the 5 x 5 grid needs a settling delay |
| the circuit: levels, noise, part tolerances | [`sim/circuit`](../../sim/circuit/NOTES.md) | each comparator must be trimmed by itself: the amplifiers' output level differs by 21 mV from board to board |
| the whole board: every chip a model, the real gateware | [`gateware/bringup/tb`](../../gateware/bringup/README.md) | the program that will switch the first board on is tried before there is a board: 72 tests; it stops on 1523 of 2050 planted faults |
| the copper as laid: makers' measured parts on the routed lines | [`sim/aslaid`](../../sim/aslaid) | two receive amplifiers could have howled through the supply they share (section 8); the gain is within 0.8 dB of the makers' own circuits at 5.8 GHz, 2.0 dB at the worst in the band |
| the field, in 3D | [`sim/field`](../../sim/field), [`sim/launch`](../../sim/launch) | an end launch replaces the through-hole antenna jack, which reflects half the power |
| heat: the board as a plate, part by part | [`sim/thermal.py`](../../sim/thermal.py) | the fan must blow across the card: the power amplifier stands at a missing corner of the T-shaped board |

### 2. The board is generated, not drawn

![The model, what is made from it, the gates and the release](img/t3_03_pipeline.png)

What makes the ladder possible. The circuit is not a drawing; it is a model in Python: 1104 parts and 674 nets, every
pin with its kind, its supply and its limits. The schematic is drawn from the model by a script and read back
through KiCad pin by pin. The board is placed and routed by scripts, and its plotted copper is compared with the
model's nets. The simulated board is the same netlist with a behavioural model in place of each chip, and the real
gateware and bring-up program run against it.

Because every pin has a kind and limits, rules can run on every pin of every net in every power state, with nothing
to list by hand. There are 42 gates, each one script; together they take 8 minutes on a copy of the project, and
one failure stops the release ([`docs/METHOD.md`](../METHOD.md), [`docs/GATES.md`](../GATES.md)).

#### What the board is made of: eight sheets of copper

![Eight sheets of copper, one board](anim/sheets.gif)

[MP4 for a slide](anim/sheets.mp4) · [still](anim/sheets.png)

A circuit board looks like one green plate. It is a stack: sheets of copper foil with glass cloth and resin pressed
between them. Each sheet is etched into its own pattern, and holes plated with copper join the sheets where they have
to meet. This card has eight sheets in 1.6 mm, and about 4000 such holes. The animation shows its real copper.

- **Ground is not empty space.** Three sheets are almost nothing but ground, and ground fills what is left of the
  others. A fast signal needs it: the current that goes out along a trace comes back in the copper right under it
  (section 9 shows why that sets the 50 ohm).
- **The order of the sheets is a decision.** The 5.8 GHz wave stays on the top, because a hole would reflect part of
  it. I and Q cross the board on the third sheet, with ground above and below. The supplies share the fifth sheet, so
  that they take no room from the signals.
- **More sheets bought shorter ways.** The board had six sheets until the supplies' copper was found to fill a third
  of the area that the signals needed ([`docs/DESIGN_NOTES.md`](../DESIGN_NOTES.md), section 17.5).

### 3. The receiver works over 54 dB of input level

![Gain staging: between the noise and the ceiling](anim/levels.gif)

[MP4 for a slide](anim/levels.mp4) · [still](anim/levels.png)

A receiver must cope with signals that differ 250 000 times in power, from a far dish to a transmitter
across the bench. Every stage in it has a floor, its own noise, and a ceiling, the level at which it stops being
linear ("compresses", or clips). Levels are counted in dBm: 0 dBm is one milliwatt, and every 10 dB is a factor of
ten.

Choosing how much gain goes where is called gain staging. A weak signal needs all the gain there is, to stand clear
of the noise at the far end. A strong one, given the same gain, asks a later stage for more than it can deliver.
The stage clips, and a clipped signal no longer tells the comparators how large it was. A step attenuator between
the two amplifiers is the cure: for a strong signal it is turned up, before the signal arrives.

![Levels through the receive chain for the weakest and the strongest signal, against each stage's limit](img/t3_rx_levels.png)

The circuit model follows a signal through the receive chain. Each column is a stage; the black bar above it is
where that stage compresses or reaches its limit. The blue line is the weakest signal that still leaves the 3 x 3
grid its 32 dB over the noise at the comparators: −57 dBm at the jack. The orange line is the strongest, with the
step attenuator turned fully up: −3 dBm, a few dB under where the first amplifier compresses. Between them, 54 dB.

The slide also shows a rule for the bench: the attenuator must be turned up *before* a strong signal arrives, because
the stages behind it clip first.

### 4. 3 dB of noise figure holds up to 10 dB of attenuation

![Noise: the first amplifier decides](anim/firstamp.gif)

[MP4 for a slide](anim/firstamp.mp4) · [still](anim/firstamp.png)

Every amplifier adds noise of its own to what the antenna delivers. The noise figure says by how much the chain as
a whole worsens the signal-to-noise ratio: 3 dB means the receiver itself doubles
the noise. (By convention the antenna is taken to look at surroundings at room temperature, 290 K. This board's 2.0 dB
is a noise temperature of 175 K. A telescope that looks at cold sky receives far less than 290 K, and feels its
receiver's noise all the more.) The first amplifier
matters most, because everything after it sees the signal already enlarged.

The animation is that sentence with this board's numbers (Friis's formula, for those who know it). Count all noise at
the antenna jack, in units of the antenna's own. Whatever loses signal before the first amplifier adds its loss. The
first amplifier adds its own noise in full. Every later stage adds its own divided by the gain in front of it, which
is why a second amplifier, a demodulator and a baseband amplifier together add less than a tenth of what the first
amplifier does. It is also why a radio telescope's first amplifier sits at the feed, often cooled, and why this
board's comes 7 mm of line after its jack's launch.

![Noise figure at the jack against the attenuator's setting](img/t3_noise_figure.png)

With no attenuation the noise figure at the jack is 2.0 dB (computed from the chain as laid and the data sheets'
typical figures). The link budget assumes 3 dB, and that holds up to 10 dB of attenuation. Beyond it the attenuator
uncovers the noise of the stages behind: 7.7 dB of noise figure at 20 dB of attenuation, and from there nearly a dB
for every dB. So the attenuator is a tool for strong signals, not a free level control.

### 5. A wrong board is caught in three cases of four

![Test the test: break the board on purpose](anim/planted.gif)

[MP4 for a slide](anim/planted.mp4) · [still](anim/planted.png)

When the first board arrives, a program will switch it on step by step and say whether it is good. But is the program
any good? A test that has only ever seen a good board has never shown that it can say no. So break the board on
purpose, and watch. A computer can do that before there is a board: the simulated one has every chip and every wire,
and any of them can be broken by changing one line.

![2050 planted faults sorted by whether the bring-up program notices](img/t3_02_faults.png)

The whole-board model answers a question that is usually left to luck: if the board comes back with one fault, will
the first power-up notice? 2050 faults were planted in the simulated board one at a time (a pin open, two
neighbouring pins exchanged, a line stuck, a resistor doubled or missing) and the bring-up program was run on each.

It stops with a named fault on 1523 of them. For 33 only the simulator complains. 494 go unseen, each for a reason that is
written down: mostly pull-downs that count only before the program's first word, and supply pins with a twin. That list
is worth as much as the first number: it says where to look by hand. The simulator does not compute every net, so faults at
the capacitors, at 87 of the 402 resistors and at 21 of the 144 chips were not planted at all. One caution belongs on the slide and is on it: the chip
models and the program were written by the same author from the same data sheets, so a misread data sheet passes
both.

### 6. A long wire is slow to fill

![A long wire is slow to fill](anim/fillwire.gif)

[MP4 for a slide](anim/fillwire.mp4) · [still](anim/fillwire.png)

A wire on a circuit board runs a fraction of a millimetre above a sheet of ground. Two pieces of metal so close, with
an insulator between, are a capacitor: about a tenth of a picofarad for every millimetre. Before the wire's voltage can
change, that capacitor has to be charged, and whatever drives the wire does it through some resistance. A bucket filled
through a straw behaves the same way. The time is the resistance times the capacitance (and 2.2 times that from 10 to
90 % of the way).

#### Slide: The last board's wiring explains its slow edge

![The received edge of the last board and of this one, with and without their wires in the model](img/t3_08_edge.png)

The board before this one had a received edge of 11.5 to 15.8 ns where its model said 6.6. For two months nobody knew
why. The model had allowed 3 pF for a wire that turned out to be 133 mm long and to hold 15 (17 with the chips' pins), behind 240 ohm, and it had
left out the wires in front of it, up to 151 mm long. With the board's own copper in it, the same model gives 14.4 ns.

That is a computation that agrees with a measurement, not yet a proof. The proof would be to change one resistor on that
board and see the edge change with it. But it shows where to look on the next one: this board drives 12 mm from 70 ohm,
and wires that have to be long are built as in section 9, so that they carry a wave and need no filling.

### 7. Too quick to stop: why an amplifier overshoots

![Too quick to stop: why an amplifier overshoots](anim/overshoot.gif)

[MP4 for a slide](anim/overshoot.mp4) · [still](anim/overshoot.png)

An amplifier of this kind works by correcting itself. It compares its output with what the output should be, and pushes
until the two agree. The news of its output takes a moment to come back, because the wire that brings it has to be filled
too (section 6). By the time the amplifier hears that it has arrived, it has gone past. Then it comes back, and settles.
Anyone who has set a shower's temperature through a long pipe knows the effect.

On this board it matters because the decision has no clock. A clocked receiver would look once, after everything has
settled. These comparators look all the time. On the 5 x 5 grid a signal that came back from two steps out went 0.6 of a
step past its resting place, and the line to the next message is at half a step: for part of a nanosecond the board would
have announced a message that nobody sent.

The cure is a capacitor of half a picofarad across the feedback resistor. A quick change passes straight through it, so
the amplifier hears of its own movement at once and begins to stop earlier. It costs a cent and 0.1 ns, and it brings the
0.6 of a step down to 0.35.

Why not a bigger one, and no overshoot at all? Because feedback that is quick enough arrives upside down. Every amplifier
delays its signal a little, and at some frequency that delay is half a period: the correction then comes at the wrong
moment and pushes instead of holding back. If the signal is still being amplified there, the amplifier sings by itself,
as a microphone does before its own loudspeaker. For this part that happens near 750 MHz. With 0.5 pF the signal comes round
the loop 5 dB too weak to keep itself going, with 1 pF only 2.5 dB, and with 2 pF it would not need any help. (Computed, from
the curves in the maker's data sheet.)

What is left of the overshoot falls to the settling delay in the logic, which the 5 x 5 grid needs anyway: a wrong
pattern that lasts for less than a nanosecond never gets out.

Every simulation until the last week of 2026 had missed all this, because they described the amplifier by its bandwidth
alone, and a bandwidth says nothing about overshoot. It came out when the model was asked to reproduce the curves in the
amplifier's own data sheet. The first cure was 1 pF, chosen for its step alone. It did not survive the second question,
which was whether the amplifier would stay quiet.

### 8. Two amplifiers, one supply: how a circuit howls

![Two amplifiers, one supply: how a circuit howls](anim/howl.gif)

[MP4 for a slide](anim/howl.mp4) · [still](anim/howl.png)

The last section was about one amplifier that nearly sang through its own feedback. Two amplifiers can sing together,
through a path that nobody drew as a path: the supply that feeds both.

A receiver needs two in a row, because the signal is so faint. Each gets its current through a small coil. The coil lets
the steady current in and is meant to keep the radio signal out of the supply. It is not perfect, so a capacitor stands
where the coil meets the supply and carries what leaks through to ground.

If that capacitor does its job badly at some frequency, a little of the second amplifier's output runs along the supply and
comes down the first one's coil, at the second amplifier's own input. There it is amplified and sent round again. If each
lap brings back more than the last, the sound grows from nothing, as it does when a microphone stands before its own
loudspeaker. The circuit now makes a strong tone of its own, and the signal from the antenna drowns in it.

On this board the capacitors were 10 pF, the value from the maker's circuit. The maker puts a second, larger one right
beside it. Here the larger one stood a centimetre further on, and a centimetre of trace is itself a small coil. Coil and
capacitor together ring, as a glass does, at one frequency: near 0.8 GHz, where nobody was looking, because the radio works
at 5.8 GHz. Each amplifier had passed its own test for steadiness. The test of the two together, with the copper between
them as it lies on the board, had not been made. By that test some antennas and some warm days would have set it off
(computed). One larger capacitor in each place, 1 nF, ends it, and changes nothing at 5.8 GHz.

The rule to take home: ask of every shared wire what two parts could say to each other through it, and ask it at every
frequency where they have gain, not only at the one you use.

### 9. Why every fast trace is 50 ohm

#### First: when is a wire a wire, and when is it a line?

![When is a wire a wire, and when is it a line?](anim/wireline.gif)

[MP4 for a slide](anim/wireline.mp4) · [still](anim/wireline.png)

Section 6 treated a wire as one capacitor that fills. That is right only if the whole wire is at the same voltage while it fills, and
so only if the change is slow. News runs along a wire at about half the speed of light: 0.6 ns for 100 mm on the outside of this board, 0.7 between its planes. If the edge
takes 5 ns to rise, the far end has heard of it long before it is half up, and the wire rises as one piece. If the edge takes 0.1 ns, the near end
has finished changing before the far end has heard anything. What is on the wire then is a wave, on its way. At an open
end it turns round and comes back.

The rule of thumb: when an edge is shorter than the time there and back, treat the wire as a line. The answer's edges on this board take about a
nanosecond, and some of its wires, between planes, are 97 mm long, 1.4 ns there and back. So they are built as lines too.

#### The line

![Why every fast trace is 50 ohm](anim/line.gif)

[MP4 for a slide](anim/line.mp4) · [still](anim/line.png)

At 5.8 GHz a signal on this board is a wave 28 mm long, so a few millimetres of trace hold a good part of a cycle.
A trace is then not a wire that is at one voltage all along. It is a path that a wave travels down, between the
copper and the ground plane under it.

The trace's shape, its width and its height over the plane, sets the ratio of voltage to current in that wave: the
trace's impedance. As long as the shape stays the same, the wave runs on undisturbed. Where the shape changes, the
ratio no longer fits, and part of the wave turns back. In the animation a trace widens so that its impedance halves:
a third of the pulse's voltage returns, upside down, and 11 % of its power never arrives. What returns also runs
back into the part that sent it, and can upset that.

So the whole radio is built to one impedance: every amplifier's input and output, every trace between them,
the connectors and the cables. Which one matters less than that it is the same everywhere. The world has settled on 50 ohm, a
compromise between what a cable loses and what power it can carry, and the chips, the connectors and the instruments are all made for it. On this board that is a trace 0.30 mm wide, with ground 0.21 mm below it and 0.25 mm to
either side. The next four sections are about the places where keeping it is hard: the pads of the parts, and the jack
where the cable meets the board.

### 10. A pad is wider than its trace: open the plane under it

![A pad is wider than its trace: open the plane under it](anim/relief.gif)

[MP4 for a slide](anim/relief.mp4) · [still](anim/relief.png)

A resistor or capacitor in the line has to be soldered to something. The parts in these lines measure 1.0 x 0.5 mm,
and their two pads are each 0.62 mm wide, twice the trace. More copper over the same ground holds more charge for the
same voltage, and that lowers the impedance: the part with its pads acts as a short piece of 37 ohm line. One such
part sends back 1 % of the power, which is little. But the transmitter's output line has eight such pads in a row, and
echoes add.

The pad cannot shrink, so the ground is moved away. A window is cut in the plane under each pad, and the pad's field
reaches down to the next plane, three times as far. The part then acts as 46 ohm, and sends back 0.05 % (3D field
solve, [`sim/field/CHAIN_CHECK.md`](../../sim/field/CHAIN_CHECK.md)). The board has a hundred of these windows.

### 11. As laid, both chains keep their gain across the band

#### First: how a match is made

![One reflection can cancel another](anim/cancel.gif)

[MP4 for a slide](anim/cancel.mp4) · [still](anim/cancel.png)

The windows of section 10 make one part's echo small. But an input has several such places in a row. Behind this
card's RX jack stand a coil that can feed an amplifier at the mast, a capacitor that keeps that supply out of the
radio, a resistor for the self-test and the first amplifier's own coil. Their echoes added up to 10 % of the power.

There are two ways to be rid of an echo. One is to take away its cause. The other is to make a second echo that
cancels it. Put another small part a little further along the line. It sends back a wave too. How tall that wave is
depends on the part's value, and when its crests come depends on whether it is a coil or a capacitor, and on where it
stands. Two waves of one frequency always add up to one more wave of that frequency. If they are equally tall and the
crest of one meets the trough of the other, they add up to nothing. Then nothing goes back, and because no power is
lost on the way, all of it goes on. Engineers call this a match.

You may be looking through one now. A camera lens or a pair of glasses has a coating a quarter of a wavelength of
light thick. Its front and its back each send back a little light, half a cycle apart, and the glass stops shining.

A match is made for a band, not for all frequencies: at another frequency the same distance is another part of a
wavelength, and the two crests drift apart. Here everything stands within half a wavelength, so it holds from 4.9 to
6.0 GHz.

On this card it cost nothing. Two parts that had to be there anyway do it: the capacitor at the jack is 1.5 pF where
100 pF is usual, and the coil at the amplifier 2.7 nH where its maker shows 18. The echo is now 2 % of the power.

Why care about 10 %, when the signal loses only half a decibel by it? Because of where it goes: back up the antenna's
cable. At the antenna a part of it turns round once more, and comes down again as a late and faint copy of every
message. That is the echo of [Tutorial 1](1_a_radio_that_answers_in_twelve_nanoseconds.md), made at home.

#### Then: the whole chain

![Receive and transmit gain as laid on the board against the makers' own circuits](img/t3_05_chains.png)

A radio chain on paper is the makers' evaluation circuits joined end to end. On a real board the parts stand on this
board's pads and lines, and a few tenths of a picofarad at 5.8 GHz move a match. So each chain is simulated whole on
the routed copper: every amplifier and passive from its maker's measured S-parameters (tables of what the part
reflects and passes on at each frequency), every pad and line extracted from the board file.

As laid, the receive chain has 33 dB at 5.8 GHz and the transmit chain 34 dB, 0.6 and 0.8 dB under the makers' own
circuits (the receiver's fixed 3 dB attenuator counted on both sides). Across the band the worst shortfalls are 1.5
and 2.0 dB, where the makers' circuits peak and this board does not: both chains are flatter than those. An attenuator
sets each chain's level, so that costs a little margin and no function.

### 12. With a strip of ground at the edge, the jack reflects 1/800

![Reflection at the antenna jack for three launches, by 3D field solve](img/t3_04_launch.png)

Where a circuit model is not enough: the place where a coaxial connector meets a line on the board is three
dimensional. A 3D field solve of the connector, its pad, the eight-layer stack and the vias, for three launches.

The through-hole jack of the kind rev A used reflects half the power at 5.8 GHz on a stack this thick: its centre pin,
with the end that sticks out below, is about 1 pF to ground. An end launch alone reflects 2 %. The launch as this
board has it, with a strip of ground left along the board's edge on the layer below, reflects about 1 part in 800
across the band. That strip is 0.25 mm of copper, and no circuit model would have asked for it.

### 13. Where the wave leaves the cable and takes to the board

![The wave leaves the cable and takes to the board](anim/launchwave.gif)

[MP4 for a slide](anim/launchwave.mp4) · [still](anim/launchwave.png)

This is the first version of the launch, the one that returns 2 % (the "end launch alone" of the last slide), set moving. The final one differs by a strip of ground at the edge. A field solver cuts the connector, the pad and the
board into small cells, up to a few million of them for the models here, and steps Maxwell's equations through them
less than a tenth of a picosecond at a time. What comes out is the field everywhere, at every instant. Here it is at
5.8 GHz in two planes: a cut along the connector's pin, and the plane just over the top copper. Orange is the half of
the cycle in which the field points away from the centre conductor, blue the half in which it points toward it. One
half-cycle after another comes down the cable, crosses onto the pad and leaves along the line. The whole picture is a
little over a third of a wavelength long, which is why it shows one or two colours at a time and not a row of ripples.

The still slide below is the same field's strength, in dB below its strongest.

![The electric field at 5.8 GHz in the end launch, from the side and from above](img/t3_07_field.png)

In the cable the field fills the space between the pin and the shell. On the board it has to end up in 0.21 mm of
laminate between a 0.30 mm line and the first inner plane. The pad that takes the pin is 1.5 mm wide, five times
the line, and over a plane that close it would be far under 50 ohm. So all six inner planes are cut away beneath
it, and the pad's field runs through the whole board to the bottom layer, 1.44 mm down. The picture is the check
that the field does what the drawing intends: it fills the cut under the pad and stops at the planes' edge, where
the line takes over.

### 14. The fan must blow across the card, not along it

![The board's temperature with the fan along it and across it, and the power amplifier's lead in four cases](img/t3_06_heat.png)

The last model is a coarse one, and it found the most practical thing. The board is a plate of its real outline, with
each part's own heat (15 W in all with everything on). Rev C's outline is a T, and the power amplifier stands at one
of its missing corners, with less copper around it than on a rectangle.

Moving air cools a surface best where it first meets it. Further on, a layer of slow, warmed air has built up over the surface and
shields it. Along the card the air has 213 mm to go, across it 68. So the same fan does more when it blows across. In a room at 25 °C, with
2 m/s along the card, the amplifier's ground lead reaches 91 °C, and its limit is 85. Across the card it reaches 77, and that way there is
room for a warmer day: up to 33 °C of air. A stronger fan, 3 m/s, does not save the way along the card: 86 °C. (Until a reviewer added up the watts, the model had forgotten one in
sixteen of them, and 3 m/s along the card passed. Now the sum of all parts is held against what comes in, and the program stops if they differ.) The bring-up notes say
where the fan goes, and the release gate checks these cases. (The model takes one average cooling for the whole board. It does not know from which end
the air comes.)

---

## What this did not do

- **No rev C board exists, so nothing here is measured on one.** One part of the logic has met a real chip, and it had a
  fault that its simulation could not show ([Tutorial 1, section 9](1_a_radio_that_answers_in_twelve_nanoseconds.md#9-the-pattern-of-comparators-is-the-message)).
  Every model was written from data sheets, makers' files and the board's own
  geometry. A fault that is in the data sheet, or in what was assumed about a part, is in every model at once.
- **Rev A's lesson stands.** Its received edge was 5 to 9 ns slower than its model, and it took two months to find the
  likely reason (section 6). The first measurement on a built board is that edge.
- **What is still open** is listed where the next person will look: the top of [`HANDOFF.md`](../../HANDOFF.md) and
  [`docs/SIMULATION_PLAN.md`](../SIMULATION_PLAN.md).

The pictures' scripts: [`anims.py`](anims.py), [`figs_board.py`](figs_board.py) and
[`sim/circuit/figures.py`](../../sim/circuit/figures.py).
The lessons from this and the boards before it, written for the next design:
[ai-pcb-design](https://github.com/gallicchio/ai-pcb-design).
