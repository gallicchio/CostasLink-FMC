# Questions a listener may ask

Short answers for after a talk, each with the picture that helps. Every number is from the tutorials, where it is
explained; nothing of this board is measured unless the answer says so.

## From people who work with quantum optics

**Is twelve nanoseconds measured?** A quarter of it was, on an FPGA board without this card: 3 ns in that board's own wires. How quick its
chip is against its maker's figures was measured there too, and from that another 3 follow. The card does not exist yet: the rest is data sheets and the copper as routed. The sum,
11.9 ns, may come out between 9.9 and 15.1. The board before it took 20.4 to 25 ns, and that is measured from end to end.
The first card can measure its own with a cable and an attenuator: [how to time twelve nanoseconds](anim/ownring.mp4).
[Twelve nanoseconds, leg by leg](anim/turnaround.mp4)

**The whole loop takes at least 69 ns, and the card is only 19 of them. Why fight for so few?** Because the radio is in
that loop twice: once to hear how the photon is to be measured, once to send the result. An ordinary software radio
needs more than a thousand nanoseconds for that, and then nothing else in the loop would matter. With this card the radio is the
smaller part, and the next things to improve are the Pockels cell and the cables. [The loop as hardware](img/t1_02_station.png)

**Why is only one of the two challenges a photon?** One is enough. An impostor can copy the radio message as often as
they like, but not the photon, and the answer needs both. Radio also does what a single photon cannot: it can be
amplified, it arrives every time, and it passes through fog. [Two impostors and a photon](anim/impostors.mp4)

**What if the impostors share entangled particles?** Then they can do better than 85 %, and how much entanglement they
need depends on the protocol. There are protocols with a single photon a round in which that need grows with the
number of ordinary bits in the challenge ([Bluhm, Christandl and Speelman 2022](https://arxiv.org/abs/2104.06301)). So
the ordinary part of the challenge matters, and that part is what this card receives.

**How many bits is one message?** Three with nine points on the plane (eight messages and the idle), about four and a
half with twenty-five. A longer challenge would be several messages in a row, and the FPGA would have to remember the
earlier ones. That is a change of its logic, not of the board. It is not written yet. [The pattern of comparators is
the message](anim/windows.mp4)

**Why not send the message by laser or fibre?** Light in a fibre runs a third slower than in air, so an impostor would
have a head start. A laser through the air is as fast as radio, but it has to be aimed well, and fog stops it. [A race
against light](anim/race.mp4)

**You decide with comparators. What about errors?** If the signal is 32 dB above the noise, noise makes about one
false message an hour on the grid of nine points. In a simulation with every fault of our own hardware and of the way that we know of at once, 43 200
messages of 43 200 were read correctly (20 were answered twice, all in the one case with isolation and echo both at their limits; other people's transmitters were not in it). On the finer grid at most two in a thousand were wrong, at the limits of what
it can bear, if the logic waits 1.65 ns before it believes its comparators. With 1.2 ns, and through the lab's own
dishes, it was two in a hundred. [Why 32 dB](anim/noise.mp4)

## From radio astronomers

**How well do the two clocks agree in the end?** Predicted: 0.1 ps of noise or less, and an error of 5 to 15 ps that
comes from calibration, not from noise. Only the time stamper has been measured, in an FPGA without this card: 5 ps
for one edge. [What sets the limit](img/t2_error_budget.png)

**Why not White Rabbit?** Where there is a fibre, use it: it exists, it is open, and it works. This is for two
stations without a fibre between them. White Rabbit has also been sent over commercial radios, at 71 to 76 GHz over
500 m, with a precision under 2 ps ([Gilligan and others 2020](https://doi.org/10.1109/TUFFC.2020.2989667)).

**Why not GPS alone?** GPS tells which second it is, and is good to 10 or 20 ns. At 5.8 GHz a single nanosecond is
almost six turns of the fringe. The link uses GPS only to tell which of its time marks is which. [Three rulers](anim/rulers.mp4)

**Does the weather between the stations spoil it?** Hardly. Both trips go through the same air at nearly the same
time, so what the air adds cancels. What does not cancel is what each card adds in its own transmitter and receiver,
and that is why the card times itself. [The one assumption](anim/cancels.mp4)

**Is a comparator not a crude way to look at a signal?** For a message that stands far above the noise, one bit is all
that is asked: on which side of the line is it? A telescope's signal is the other case. It is buried in noise, and still
many telescopes record only one or two bits a sample: the noise carries the signal over the threshold a little more or a little
less often, and an average brings it out. This card's slow converter uses the same trick on a faint tone. [Smaller than the smallest step](anim/dither.mp4)

## From people who build electronics

**Why an FMC card and not one board with everything?** The FPGA board can be bought, with its memory, its software and
its power supply. What cannot be bought is the radio. The price is one connector in the fast path and the wires
between it and the FPGA: 3 of the 11.9 ns, measured. [A wire hears its own echo](anim/wireecho.mp4)

**Why not a faster converter in place of the comparators?** A converter delivers a number, some clock ticks later;
then logic has to look at it. For this question a number is more than is needed. "Which side of the line?" is one bit,
and it is in the FPGA about 2 ns after the crossing, most of them spent in wires. [A sampler waits for its clock](anim/clockless.mp4)

**No clock at all? How do you know that all the bits have arrived?** You do not, at once. Between two points the
pattern is wrong for up to a nanosecond. The coarse grid can do without a wait as long as the paths of I and Q are
equally long to 0.3 ns. On the fine one the logic has to wait, and it does so by letting a change run through a chain
of gates. That is a delay, not a clock, and it has run in a real chip. [Wait until it settles](anim/settle.mp4)

**May one transmit this?** Outdoors, in the United States, only with an experimental licence: the quick edges make the
signal 534 MHz wide, and the band at 5.8 GHz that is open to everybody is 125 MHz wide. (There is more open room above
5.925 GHz, but under rules that this signal was not made for.) The bench work goes through cables. [A quick edge is
made of many tones](anim/tones.mp4)

**What will go wrong with the first board?** If we knew, it would be corrected. On the last one it was the received
edge, 5 to 9 ns slower than its model. So that edge is the first thing to measure on this one. [A long wire is slow to
fill](anim/fillwire.mp4)
