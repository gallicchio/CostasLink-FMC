# Round 3: GPT-6.3 Astra on rev C (2026-12-31), finding by finding

**Verdict of the review: "Order after the listed changes, not this release unchanged. I found no demonstrated universal board failure."**
110 findings, 12 of them major. Each was held against the netlist, the copper, the data sheet or a run of the program before anything was changed.

- **None of the 12 majors was wrong.** One is in the board's wiring (A1), one in the gateware (F1), ten in the program that will test the card.
- **No finding was wrong as a whole.** A few cost more than they are worth on this revision; they are marked *kept* with the reason.
- **What the card would have done as reviewed:** it would have worked. With a supply at the low end of the jack's range, 11 V, the carrier could have gone on feeding it beside the jack (A1). The first acceptance run would have failed on a good card, several times over (E12, E19, E24, E25, E14), and once would have put 5 V on an input that takes 2.5 (E18).

*Board* = changed in the generator and on the copper. *Program, gateware, model, text* = changed there, with a test where one can be written. *Bench* = a line in `docs/BRINGUP.md`. *Kept* = left as it is, with the reason.

## A. Supplies and logic levels

| | finding | what was done |
|---|---|---|
| A1 | the jack's "I am good" was too low near its lowest voltage: both eFuses on | **Board:** R358 51 k, R359 10 k: 1.53 V or more where 1.223 V are wanted. **Gate:** `tools/jack_range.py` has this divider now; it refuses the old one, and refused my first new one (14.7 k), which had left out AUXOFF's 3 uA |
| A2 | the two converters' dividers and references together | **Board:** 0.1 % feet, 59.0 k and 38.3 k: 5.40 to 5.64 V and 3.78 to 3.95 V |
| A3 | 5V0_A may miss the 5.0 V that the DACs' gain of two needs | **Board:** R242 0.1 % |
| A4 | U1670 gets a clock while its supply is off | *Kept, bench:* some 0.15 V either way at 50 ohm to a dead pin. Its sheet has no figure for it. The order of switching cannot be turned round (its note 1). Measured on the first board |
| A5 | the slow ADC's digital supply may lie over its analog one | **Board:** pin 28 and C1241 on 3V3_A |
| A6 | flip-flops and drivers of the clock outputs on two supplies | *Kept, bench:* one enable, two equal regulators, outputs off until both call themselves good. A dead regulator between them is the case left |
| A7 | with VADJ off the comparators' inputs still get current | *Kept, bench:* some 2 mA a leg, of 10 allowed |
| A8 | an FPGA without a bitstream pulls the chip-select strobe up | **Board:** R420, 2.2 k to ground at the connector's side |
| A9 | U640 sees clocks without supply | *Kept, bench:* known since round 1 |
| A10 | the Si549's bus shifter lacks margin at VADJ 2.625 V | **Board:** R1502 (and its two twins) 0.1 % |

## B. Mechanics

| | finding | what was done |
|---|---|---|
| B1 | the edge jacks' slot is 1.73 mm nominal, not at least | **Text:** gauge every jack, try it on dry (`JACKS_BY_HAND.txt`, order notes) |
| B2 | six more nets under the jacks' metal | **Bench:** probes for each in `docs/BRINGUP.md` |
| B3 | a short at U402.15 would read 100 ohm | **Bench:** probe U500.3 |
| B4 | a via of TONE_RX near the DC jack's live foot | **Board:** moved 1.9 mm away |

## C. Copper and bypassing

| | finding | what was done |
|---|---|---|
| C1 | checks reckoned with 17.5 um inside, the stack has 15.2 | **Model:** both take it from `gen/stack.py` |
| C2 | the mast feeds' tracks 2 K over our own limit | **Board:** 0.25 mm instead of 0.20 |
| C3 | 136 mV lost in the 3.8 V pour | **Board:** the bus is 70 mV higher (A2); some 240 mV are left at the farthest regulator |
| C4 | the clock buffers share bypass capacitors | *Kept:* every supply pin has one within 2.9 mm over an unbroken plane. The edges' jitter is measured on the bench |
| C5 | the synthesizers' pins 28 and 32 are 9 to 12 mm from a capacitor | **Board:** C517, C518, C537, C538 beside them |
| C6 | U350's one via was judged at the FMC's current | **Board:** a hole of 0.4 mm. **Model:** 1.9 A, every part at its maximum and six outputs loaded |
| C7 | the trigger drivers' capacitors stand on the back | *Kept, bench:* 2 to 3 mm and one via, 50 ohm cables and no gates to drive. The ring is looked at |

## D. Protection

| | finding | what was done |
|---|---|---|
| D1 | a cable pulled live puts 66 V on 50 V capacitors | *Kept, text:* no 1.5 pF of 0402 above 50 V in stock. The feed goes off first; the program sees to it, the guide says why |
| D2 | our gate passed a short that takes the eFuse past its sheet | **Model and text:** it now judges volts and microseconds, and says *not covered*. The guide no longer promises survival |
| D3 | 1 uF +-10 % where 1 uF is the least; the ramp's other limit | **Board:** 1.5 uF and a later trip: 1.6 to 19.6 ms by the tolerances. Not every worst case at once: 20.7 ms with the trip pin's leakage, 1.15 uF when hot or cold |
| D4 | the diode at -2.5 V does not hold it at zero | *Kept, bench* |
| D5 | three current-limit resistors at the very edge of their range | **Board:** 6.49 k |
| D6 | two capacitors for three supply pins | **Board:** C1244 |
| D7 | the reference's capacitor on the other face | **Board:** C1245 beside the pins; the 10 uF stays |
| D8 | the converters' ripple is enough only nominally | *Kept:* the sheet's 10 % is a rule of thumb for the nominal case |

## E. The bring-up, its program and guide

| | finding | what was done |
|---|---|---|
| E1, E2, E3, E4, E5, E7 | old revision's words, wrong names, 33 ohm for 47 | **Text and program** |
| E6, E13 | the mast feeds and the PA stay on when a controller dies | **Program:** the helper switches them off at its end, at a signal, after 15 s of silence, and a parent does it when the helper is killed; it reads the pins back. *Kept:* nothing helps when the whole carrier stands still. No hardware cut-off on this revision: the guide asks for a fan of its own and a hand at the switch |
| E8 | a lost first write could switch a whole bank on | **Program:** values are read back before directions |
| E9, E10 | the guard of the carrier's 12 V let too much through, and took silence for zero | **Program:** both sensors must answer; 1.05 A is the most |
| E11 | a dead detector let the receiver open whole | **Program:** it is proven against the converter first |
| E12 | the helper's long waits let the watchdog run out | **Program:** waits go in slices. The simulator's own waits had fed the watchdog, the real ones had not |
| E14, E16, E19, E24 | limits tighter than the parts' tolerance; the thresholds' feedback left out | **Program:** limits from the sheets; the feedback is reckoned in |
| E15 | the mast feeds' lockout limits | **Text** |
| E17 | the dangerous open resistor is the upper one | **Text** |
| E18 | 5 V into an input without its 50 ohm | **Program:** 20 dB in the cable whenever the 50 ohm are off, and they go back on in every case. The pad is proved with the 50 ohm still on |
| E20 | the test of two supplies could pass with R358 missing | **Text:** the jack at 11.0 V, under the carrier's 12 |
| E21 | two data lines exchanged would not show | **Program:** one bit alone walks through the word |
| E22, E26 | the PA warm during a pause; a live load taken off | **Program:** PA and carrier off before every request; the thermistor is watched each second |
| E23, E27, E29 | what a test covers, what RAILS_PG stops, what the ZCU102 can see | **Text and program** |
| E25 | a pause at a cable ended the transmitter's leave | **Program:** asked for again afterwards |
| E28 | `feed RX on` switched the other feed on | **Program:** words are checked before the line is opened |
| E30 | the 25-point test saw 20 patterns | **Program:** all 25 unlike |
| E31 | REF IN without its 50 ohm on a live clock | **Program:** 10 dB in the cable, 50 ohm on |

## F. Gateware

| | finding | what was done |
|---|---|---|
| F1, F2 | watchdog and exit left the T/R switch and the tone as they were | **Gateware and program:** both go to rest, the modulator first |
| F3 | the reference counter timed for 50 MHz, used at 125 | **Gateware:** constrained at 126 MHz, met in every build |
| F4 | the timing bitstream cannot take 125 MHz | **Text and program:** refused there |
| F5, F6 | a stopped clock left outputs high, and a write for its return | **Gateware:** `clock_alive.v` lets the pads go within half a microsecond; the write is withdrawn and counted. *Kept:* in two windows of some 0.1 us a write reported as lost has been done; the program says "may not have" |
| F7 to F12 | flushes, full queues, steps of time, a retrigger: each could leave a pulse high or a stamp out of place | **Gateware:** cured one by one; the timing suite has nine tests more (24), and sees all 33 planted faults |
| F13 | the revision was the program's word alone | **Gateware:** the strap and the key must agree (`card_rev.v`, now in both bring-up builds); it gates the three lines whose sense changed, and the program waits for it before the rest |
| F14 | H23 named an output | **Text:** both ways |
| F15, F16, F17 | the exit's register, two masters at OUT4, invented stamps | **Program** |

## G. The order

| | finding | what was done |
|---|---|---|
| G1 | the review package's own note on coordinates | **Text** (`make_package.py`) |
| G2 | "1.0 mm and more stay open" left out the DC jack's 0.9 mm slots | **Order form:** "Leave all part holes and slots open" |
| G3 | 521 or 520 parts on the back | **Text:** 526 now |
| G4 | the bus buffer's stand-in cannot be reset by software | **Text:** nine clocks, then every supply off |

## H. Clocks, tone and monitor

| | finding | what was done |
|---|---|---|
| H1 | the monitor's bias resistor was the one for high outputs | **Board:** R1724 1 k |
| H2, H3 | the mixer's collectors at 2.5 V, the gate's outputs not at the sheet's load | *Kept, bench:* both known and argued before (`docs/REVC_PLAN.md`); the acceptance run measures each line, the monitor against the attenuator |
| H4 | no bitstream counts GBTCLK0 | **Text:** said so. To be written before rev C's transceivers are used |
| H5 | typical figures called "at worst" | **Text:** modelled |
| H6, H7, H8, H11 | what is stopped, which limits apply, how to switch off, how fast the monitor is | **Text**, and the monitor's model |
| H9 | 10 MHz of 50 and 50 ns does not fit a 4 ns grid | **Program:** `retimed()`, 48 and 52 ns |
| H10 | 6.0 GHz is past the switches' loss figures | **Text and program:** 5.0 and 5.5 first |

## I. Limits at the jacks

I1 to I5: **text**, all five, in the README's table, the guide and the notes. REF OUT is for inputs of high impedance; what the inputs bear and what they are timed for are two lines; 12 V for a 12 V fan; 24 V is never harmless; the T/R switch's limit falls with heat and with what hangs behind it.

## J. The estimates

| | finding | what was done |
|---|---|---|
| J1, J3 | one of two loaded pairs, one of two amplifiers in the budget | **Model:** 1.31 A, 15.8 W (1.28 and 15.4) |
| J2, J5, J6 | 0.9 W had no place on the plate, the jack's path none at all | **Model:** every watt is placed and the sum held against what comes in; the jack's case is a gate too |
| J11 | air along the card | **The README's 3 m/s along the card is withdrawn:** the amplifier's lead would be at 86 to 91 C of 85. Across the card 77 to 82 |
| J4, J12, J13 | cases called limits, a sample called a range, a driver that is not fitted | **Text:** the optical loop takes 72 ns at the least, 22 of them the card's (69 and 19) |
| J7 | the 3 dB pad left out of a comparison | **Text** |
| J8 | the transmit setting is no limit | **Program:** 7 dB at the least; the README says what the corner needs |
| J9 | no filter helps against the leak on the card | **Text:** in the README and as requirement 5's state |
| J10 | the weak end reckoned in steps, not millivolts | **Text, bench:** 16 mV a step against 2 mV of hysteresis; to be measured |

## What the review did not find, and I did while answering it

- Three faults of my own in the cures: the first new divider for A1, a guard that clipped the converter's words while the loop ran, a calibration that passed on one simulated card and failed on another.
- The program let a test select a chip while the carrier loop had the serial bus. `select()` refuses now.

## The reviewer

71 min 48 s, 6,073 AI credits, `max` effort, a package without the design's history (`make_package.py`), names made neutral. Against round 1 (Astra: 67 min, 4,554 credits, cut off by the quota) it read everything it was given and answered every one of its brief's questions.
It recomputed rather than trusted: its own sums of the heat, the copper and the thresholds are what found J2, C6 and E16. Its confidence words were right: what it called *suspected* was open, what it called *verified* held.
