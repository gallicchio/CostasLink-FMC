# Better time transfer on this card: the options

A draft of 2026-12-26 (Prompt 127), for Jason to choose from. **He chose option D the same day (Prompt 129): it is drawn as rev C on the branch `revC`; notes for it are in section 10.** Rev B's board is not changed for it. The gateware that every option needs is being written since (`gateware/timing/`). Rev B stays a potential release
(`mfg/revB-potential-release-2026-12-26/`). The scheme and the simulations behind the numbers are in [`TIME_TRANSFER.md`](TIME_TRANSFER.md), called TT below.

Every number is marked: **M** measured, **S** simulated, **C** computed, **D** a fact of the design (netlist, data sheet, pin map), **G** a guess. No card of rev B exists, so nothing marked M was measured on one.
Other repositories: RabbitEars, ECP5-white-rabbit ("the node") and ECP5-2ADC-2DAC.

## 1. In short

- **Rev B can do two-way time transfer as it is, once the gateware is written.** None of that gateware exists yet: no time stamps, no exchange, no 10 MHz, 1 pps or IRIG-B.
- **What the two-way link itself can reach is set by antennas and temperature, not by the converters:** two carriers on two antennas leave reflections, 65 to 84 ps in the middle and 171 to 202 ps at the bad end (S, TT 4) with horns
  or outdoors; one carrier on one antenna in turn leaves none of them but the echo on the antenna's own cable, about 1 ps on the carrier and constant (S): calibrate with the antennas on.
- **What the board itself lacks is in its clock tree:** the FPGA sees one clock at a time, the recovered clock reaches neither REF OUT nor the transmitter, and no output edge is remade by a clean clock.
- **The order advised:** write the time stamper and the outputs first and try them on a bare ZCU102; run rev A's carrier-phase test; measure on two rev B cards; then build option D, the board with a clean steered clock. Section 7.

## 2. What rev B can and cannot do for time

| | rev B | mark, where |
|---|---|---|
| time stamps on the seven inputs | the comparators and the pins are there. A carry-chain time stamper is written since (`gateware/timing/`): **4.6 to 5.4 ps rms a stamp on a bare ZCU102** (`gateware/timing/nocard/BOARD_TEST.md`, 2026-12-26); 12 expected on a Zynq-7000. Not tried on a card | M; G for the Zynq-7000; 21.1 ps a code was measured on an ECP5 (M, ECP5-2ADC-2DAC) |
| timed edges on the six outputs | today whole cycles of the register clock, 8 or 10 ns. With a serializer 1 ns, with the delay taps of a ZCU102 a few ps, on a Zynq-7000 12 to 18 ps by phase steps | D, `clfmc_core.v`; G, TT 8 |
| ... and their drift | 5 to 10 ps/°C, the largest term. A cable from OUT0 to IN2 measures it | G, TT 7 |
| 10 MHz out | from an OUT jack through the FPGA, 5 to 10 ps rms | G, TT 8 |
| 125 MHz out | **no.** The output driver draws 40 mA at 30 MHz with no load; scaled to 125 MHz that is 0.8 W, some 60 °C over the room. REF OUT passes only REF IN or the TCXO | C from the LMG1025's sheet; D |
| 125 MHz in | **not as it is.** The way to the FPGA passes an SN74LVC1G17, good to 100 MHz by its sheet. 10 and 25 MHz are the design's | D |
| 1 pps in, out | IN2, any OUT jack | D |
| IRIG-B in, out | the DC form fits an input's threshold and an output's 5 V; gateware only. The node has it written and simulated (its `gateware/g6/irig.py`) | D; S there |
| the received carrier's phase as a number | an angle every 0.8 us against the receiver's own oscillator, which the loop holds at zero. **Against the local reference: not available,** because the FPGA gets the reference or the VCXO, never both | D, `gen/blocks2.py` U640 |
| ... the way round it | a cable from REF OUT to IN3 gives the FPGA the second clock | D |
| the carrier from the station's clock | the transmitter: a whole number times the TCXO or REF IN, so its phase is the reference's. The receiver: a whole number times the VCXO. The transmitter on the VCXO needs a cable from an OUT jack to REF IN | D, TT 2.4 |
| one antenna | an external switch, driven by an OUT jack | D |
| temperature | three thermistors on the converter behind the same serial bus as the VCXO's. Reading one means stopping the carrier loop for some 0.2 ms | D; C |

**A correction to TT 2.3, found while writing this.** TT silences the listening station's transmitter with its attenuator in every slot of 10 to 20 us. **That cannot be done while the carrier loop runs:** the loop
writes 4.8 us of every 6.4 us on the one serial bus, and the select address comes from an expander on I2C, 72 us for one change at 400 kHz (C, from `gen/blocks2.py` U1202 and `carrier_loop.v`). What is left on rev B is the baseband at zero.
The modulator's leak is then 18 dB under full power as it comes, and about 70 dB when nulled at the same temperature; the null fades to 23 to 29 dB at -40 and +85 °C (D, its sheet, read off a figure). What gets back into the own receiver, at the
same carrier, bends the phase it measures. In the clock, in ps (C; a part that stands still is calibrated out):

| the path | leak nulled to 40 dB, a switch of 40 dB | nulled to 40, a switch of 60 | not nulled (18 dB), a switch of 40 |
|---|---|---|---|
| a room, 8 m, 15 dBi horns | 0.08 | 0.01 | 1.1 |
| 300 m, 24 dBi dishes | 0.4 | 0.04 | 5 |
| 1 km, 24 dBi dishes | 1.3 | 0.13 | 17 |

So: null the leak at the working temperature, and take a switch of 60 dB for anything beyond a room. With slots of a millisecond or more the attenuator can follow, where the logic reaches the card's I2C itself (the ZedBoard; on a ZCU102 the way leads over the
processor's bus). The oscillators coast that long at no cost that shows (S, TT 6).

**FDD cannot name the carrier cycle outdoors.** The carrier's phase alone leaves steps of 86 ps (half a cycle at 5.8 GHz). The marks have to pick the right one, within 43 ps, and in FDD outdoors they are wrong by 84 ps in the middle case.
In TDD on one antenna they are not (S, TT 4).

## 3. What the other boards taught

| lesson | from | here |
|---|---|---|
| one carrier, one antenna, in turn: 0.3 ps rms and 1.3 worst in the clock of a moving link; two carriers 500 MHz apart on two antennas: 3.9 and 19 (S, with corrections from attitude) | the drone study | options B2, C, D |
| two hosts over cables hold their flight time to 0.30 ps for 43 minutes; four links in a ring close to 1.4 ps rms from one program start to the next, and to 17.6 ps when everything is reset (M, no radio yet) | RabbitEars | an FPGA's transceivers and logic are good enough. **A calibration holds until the next reset:** build the self-check in |
| what sending and the receiver's oscillator share does not cancel: 6 ps of drift there is 5.9 ps of clock error (C) | RabbitEars | the reference's way to both synthesizers must be short, common and warm-stable |
| the loop that follows the other clock runs on the board, not on a PC: 0 of 71 silences lose the link, 21 of 54 the old way (M) | RabbitEars | the exchange and the steering go into gateware or the carrier's own processor |
| 10 and 125 MHz are patterns remade by a flip-flop on a clean 250 MHz oscillator, never a divided clock: a divider's phase is new at each start. 0.23 ps at the 10 MHz jack for the oscillator alone (C) | the node | option D |
| every output jack is watched by an input of the FPGA | the node | options C, D: it takes out the 5 to 10 ps/°C |
| White Rabbit over a cable between two ZCU102: locked in 36 s, 0.5 ps rms by its own reckoning, the round trip back within 16 ps over six loads (M; no instrument was on a pulse) | the node | option A |
| a clock that breaks can change block memories for good (M) | DroneChirp-TXR | memories shut while CLK_SEL or a transceiver's clock changes |

## 4. The options

Prices are for two assembled boards of five made, delivered, from `mfg/cost_estimate.py` on 2026-12-26 08:04: **rev B $1,742 to $1,876** and $63 of jacks. A new board is ordered *instead of* rev B, or after it. Agent hours are hours of a session by the
clock, with the router and Vivado in them, guessed from this repository's own history: the D+2 change took 28 hours from its first sketch to a routed board with every gate met, the ZCU102 bench design 1.5 hours. Lab sessions are of 1 to 2 hours, and
begin when there is a board.

| | what changes | new board? | the clock between two stations | jacks | order | agent hours (G) | lab sessions (G) |
|---|---|---|---|---|---|---|---|
| **A** beside the card | White Rabbit or a RabbitEars module in the ZCU102's own cages, joined to this card's gateware; or the node on REF IN and IN2 | no | WR: some 10 ps after a load (M, round trip). RabbitEars: 5 ps rms aimed at (G); hosts alone 1.4 to 17.6 (M) | from the card as in B; from the node all of them | $0; the node: $1,198 and its sent-in parts | 8 to 15 | 2 to 3 |
| **B1** gateware on rev B, FDD | time stamps, timed outputs, marks, exchange, steering, 10 MHz, 1 pps, IRIG-B | no | 0.06 ps of noise in 1 s (S). Error: 5 to 15 ps with dishes indoors, 65 to 200 with horns or outdoors (S). Moving: 3.9 rms, 19 worst (S) | 10 MHz, 1 pps, IRIG-B, 7 stamps, 6 timed edges | $0 | 10 to 20 | 4 to 6 |
| **B2** B1 and an external switch, TDD | a switch and four cables a station; the TX and RX on one carrier; the carrier's phase both ways | no: cables, and two resistors at REF IN if wanted | 5 to 15 ps still (G); moving 0.3 rms, 1.3 worst (S) | as B1, less one OUT for the switch and one for the VCXO, less IN3 | $150 to 400 of connectorised parts for the pair (G) | 6 to 10 more | 3 more |
| **C** small new board | the clock switches, the T/R switch, REF IN, a loop at the outputs | yes | as B2 with no cables; the drift of 1 pps out measured in service | as B1; the recovered clock on REF OUT | about +$100: **$1,840 to $1,975** (C, the switch's price a guess) | 15 to 25 | as B2 |
| **D** clean steered clock | C and one Si549, retiming flip-flops, a clock for the carrier's transceivers | yes; the new part can be left unfitted | 2 to 5 ps within a run, 5 to 15 with a calibration carried over (G) | 10 and 125 MHz and 1 pps remade; the rest as B1 | about +$450: **$2,190 to $2,320** (C), with the Si549 sent in | 30 to 50 | 6 to 8 |
| **E** major | D and an FPGA on the card that owns the loops, the slots and the clocks | yes, a new floorplan | as D, better in upkeep than in ps (G) | as D | **$2,900 to $3,600** (G); FPGA and Si549 sent in | 80 to 150 | 10 or more |

**The range** between two stations comes out of the same exchange. On a moving link its error is 3.2 to 5.7 ps rms (1.0 to 1.7 mm), 12 to 18 worst, whichever option (S, the drone study): reflections add there and do not cancel. On a fixed link changes of 0.1 ps show
in a second (G, TT 9).

### A. Beside the card

- The ZCU102 has four cages of its own. White Rabbit has run in one, over a cable; RabbitEars' gateware in all four, over cables and in loopback (M). No RabbitEars module exists yet. Joined with this card's core in one FPGA, the card's inputs are stamped in that time. The card needs nothing new.
- **It is also the referee:** a second, independent tie between two stations tells how good the card's own link is.
- Four RabbitEars modules are ordered. Their carrier, 5812.5 MHz, lies in this card's band, so the position-verification link moves away from 5.8 GHz. How far is not known: +17 dBm from the module (C, its budget) beside this receiver has to be tried.
- White Rabbit over fibre is the surest way to picoseconds wherever a fibre can lie. It needs no licence and has no reflections.
- A ZedBoard has no cages.

### B1 and B2. Rev B as it is

- **B1's parts, in the order to write them:** the time stamper with its calibration; timed edges; 10 MHz, 1 pps, IRIG-B; marks and their stamps; the exchange over the link; steering; the log. The first three need no radio and no card: a bare ZCU102 shows them.
- **B2's cables, a station:** TX OUT and RX IN to the switch, its control from an OUT jack, REF OUT to IN3 (the second clock), and at the follower an OUT jack to REF IN (the transmitter on the recovered clock).
- **Two resistors at REF IN** (the two 24.9 ohm: 0 and 49.9) give its comparator the whole voltage: a +7 dBm sine then adds about 3° to the carrier and not 6 (S, TT 10). The jack then takes about half the voltage it does now.
- **Position verification and TDD do not run at once:** the answer leaves while the challenge still arrives. A pair changes between them by software, or runs a short TDD burst now and then that measures what FDD's reflections add. Relocking takes about 1 ms (S).

### C. The small new board

1. **The transmitter's reference and REF OUT each from the TCXO, REF IN or the VCXO.** Two more analog switches; the follower's cable goes.
2. **Both clocks to the FPGA at once.** The second one goes on GBTCLK0_M2C, which this card leaves open (`gen/lib.py`). It ends on a transceiver's reference pins on the ZCU102 and the ZC706 (D, `build/fmc_carriers.json`), from where the logic can have it
   (from memory of AMD's guide: to check). It costs no pin of the LA rows: **all 68 of them are used.** Not on a ZedBoard.
3. **A T/R switch with three jacks of its own,** so that the fast link's path does not pass it. Its control line takes the place of LOOP_HOLD, if the analog fallback loop is given up.
4. **A fast mute:** a second switch before the driver on the same line.
5. **OUT0 back into IN2 through 510 ohm,** switched: the 1 pps is measured without a cable.
6. **Two thermometers on I2C** at the transmit and the receive chain: read while the loop runs.
7. REF IN on its full voltage; the outputs apart from the transmitter's inhibit; and the list "for the next revision" in `HANDOFF.md`.

### D. The clean steered clock

- **One Si549 at 250 MHz is the station's time.** The two-way result steers it. It feeds the transmit synthesizer, the FPGA, the flip-flops that remake the 10 or 125 MHz and the 1 pps, and by GBTCLK0 the carrier's transceivers. So White Rabbit or a RabbitEars in the
  carrier's cages can run on the card's own clock (the ZCU102's cages are the transceiver group next to that pin: 230 beside 229, D; that they may share it is from memory).
- **The carriers then sit on multiples of 250 MHz: 5.25 and 5.75 GHz.** The synthesizers take 210 MHz at most (D), so the 250 is divided, and a divider starts in any of its phases. One period of 250 MHz is 21 or 23 whole cycles of those carriers, so
  the carrier's phase is the same whichever it is (C). At 5.8 GHz each start could be off by a fifth of a cycle, 34 ps. The phase detectors stay at 25 MHz and the loop filters as they are.
- **The VCXO stays** for the fast link: its loop, its synthesizer and the fast path (9.3 ns, est.; about 10.5 with a settle strobe of 1 ns) are not touched. For TDD the receiver's synthesizer can be switched to the Si549. The received carrier's angle against the station's time is then what the ADC reads, every 0.8 us.
- **The pins are the difficulty.** The Si549's bus takes two and the flip-flops' data at least two. Candidates: the lowest two of the ADC's eight bits, IN3, or the free transceiver pair DP0, which could carry both patterns to the flip-flops. To settle before the schematic.
- **Room is the other one.** No shield cans fitted for want of it (DESIGN_NOTES 19.3). The board may grow only beside the fast path: 48 mm put into the middle cost 0.34 ns a board (C, IO_OPTIONS).
- **A calibration tone** for the receiver fits here: section 9.1.
- **A variant by parts:** without the Si549 and the flip-flops the same board is option C.

### E. The major redesign

- A block diagram: the fast path as it is; beside it an FPGA of the card's own (the node's ECP5), its two Si549 and phase detector, both synthesizers on switchable references, one antenna jack with the switch and a coupler that feeds a tone at the antenna's plane into the receiver, watched outputs, and
  one fast pair to the host.
- It frees the ADC's eight LA pins and most of the serial bus's six, works the same on a ZedBoard, and lives through a reload of the host's FPGA.
- **Not advised.** The node is this half already, designed and routed. Beside a rev B it costs $1,198 and its sent-in parts for two, and it leaves the fast path alone.

## 5. What it does to position verification

- A, B1, B2: nothing. The comparators, the FPGA's fast path and the transmit network stay as they are. In B1 the marks take 0.2 % of the link (C).
- C, D: nothing if the clock parts stand outside the path from the connector to the antennas and to IN0, IN1 and OUT0 to OUT3. That has to be a gate: no longer than rev B's, net for net.
- E: 0.3 ns or more a board if the middle grows (C, by the D+2 change).
- **Every new board stacks its risk on a rev B that nobody has built.** A fault of the receive chain would show only on the board that also has the new clocks.

## 6. Against the published results

From TT 14, the authors' own measurements against estimates of ours:

| | precision | accuracy |
|---|---|---|
| two-tone on SDRs, 5.8 GHz (Merlo, Mghabghab, Nanzer 2023) | 2.26 ps | a slow bias, under about 100 ps over days |
| the same with six nodes (Shandi, Merlo, Nanzer 2024) | under 3 ps | under 13 ps, frequency by cable |
| the same in real time, over cables (Merlo et al. 2025) | about 60 ps | |
| White Rabbit over E-band radios (Gilligan et al. 2020) | under 2 ps; 7.1e-12 at 1 s | sub-ns |
| Locata TimeLoc, commercial | 51 ps | under 200 ps |
| **B2, C** | 0.06 ps in 1 s (S); about 2e-13 at 1 s (G) | 5 to 15 ps (G) |
| **D** | the same | 5 to 15 ps, **at a jack** (G) |

So D would stand level with the best published accuracy over the air, some 30 times steadier than White Rabbit over E-band at 1 s, and 4 to 12 times better than the real-time result. All of that is on paper. Optical links are a thousand times better and out of reach.

## 7. By gain for the effort

1. **The time stamper, timed edges, 10 MHz, 1 pps and IRIG-B on a bare ZCU102** (the first part of B1). No order, no radio; everything else uses it.
2. **Rev A's carrier-phase test** (TT 13, step 1). Two boards that exist, cables, and the RFSoC as referee. It was planned and never run. It tells whether the scheme holds at picoseconds before a board is drawn for it.
3. **A: White Rabbit in the ZCU102's cage, joined to this core.** A distributed time stamper as soon as there is one card at each end, and the referee for all that follows.
4. **B1 and B2 on two rev B cards.** The marks, the leak, the switch and the temperature coefficient are measured on them.
5. **D, drawn with what those cards showed.** Rather than C: either needs a new route and every gate again, which is most of the work, and D adds the jacks that were asked for. If it must be cheap, D with the clock parts left off is C.
6. E: no.

**The choice for Jason** is between 4 and 5: two rev B cards first, for about $1,800 to $1,940 with their jacks, or straight to D and one order less. Cards first is the safer way.

## 8. Not known, and what would settle it

| not known | what settles it |
|---|---|
| does the carrier-phase scheme hold at picoseconds on these parts | rev A, two boards, TT 13 step 1; then step 2 for one carrier on one antenna |
| two synthesizers of one card on the same frequency: do they pull each other | the same step 2; on rev B, TDD into a cable and an attenuator |
| a module's temperature coefficient, 1 to 3 ps/°C (G) | two cards side by side on one reference, a heat gun on one, the thermistors logged |
| the time stamper's real spread and nonlinearity | done on a bare ZCU102, 2026-12-26: 4.6 to 5.4 ps rms a stamp (M). Open: a Zynq-7000, and a better ruler for the nonlinearity |
| REF IN's jitter on a sine: 0.3 mV of comparator noise is taken (G) | the carrier's phase noise with +7 and +13 dBm and with a square wave |
| the output driver's drift, also the MX1025D's that stands in for it | OUT0 to IN2 by a cable, warm and cold |
| the Si549's noise while it is written to all the time | the node, once it is built |
| RabbitEars beside this receiver | one module sending in a cage, the card's error count against its own carrier |

## 9. Two additions, checked against the netlist, the floorplan and the data sheets (2026-12-26)

### 9.1 A calibration tone into the receiver, as radio telescopes have it

**The idea.** A comb made from the station's 250 MHz has lines at 5.25 and 5.75 GHz, the carriers of option D. Fed in at the antenna, a line passes the whole receiver beside the other station's signal. The difference of the two phases is then the arrival at
the feed point against the station's clock: the receiver's delay and its oscillator's phase are in both, and drop out.

**Verdict: it holds, for D and E, and rev B already has the place to feed it in. The gain is smaller than hoped: 2 to 5 ps carried over from day to day (G), not 1 to 3.** Within a run it takes away the receiver's half of a module's 1 to 3 ps/°C.

- **One flip-flop does not make these lines.** Clocked at 250 MHz it toggles at 125 MHz, a square wave with odd multiples only: 5.25 GHz is its 42nd and 5.75 its 46th, both nothing. What does: the 250 MHz itself, square, through a fast gate. The carriers
  are its 21st and 23rd multiples, both odd (C).
- **The gate must be fast.** The lines for one side into 50 ohm (C, edges taken as Gaussian): CML with 35 ps edges and 0.4 V, -30 and -32 dBm. ECL with 110 to 150 ps and 0.8 V, -42 to -60 and -47 to -68 dBm, and there the line's phase hangs on the edge's shape. So a 35 ps part.
- **The feed point exists.** R801, 1 kohm, joins the self-test line to the receiver's input, -26 dB. It sits 9 mm from the jack, behind the DC block. The stretch between is left out of the calibration: some 50 ps of passive line, about 0.01 ps/°C (G). A coupler at the jack
  itself would gain nothing more.
- **The level.** -30 dBm less 26 is -56 at the LNA and about -24 at the mixer (32 dB from jack to demodulator). That is more than needed, and would push the decision points of a weak link. With another 25 dB of pad: -81 dBm at the LNA, -49 at the mixer. The noise is then 0.017 ps in a
  second with the tone on 5 % of the time and the converter's folding, 0.001 ps with it always on (computed, `sim/twtt/revc/tone.py`). As drawn on rev C the line is lower, -84 and -85 dBm at the receiver, and hangs on the clock's duty cycle (`REVC_PLAN.md` section 4); the noise of the receiver in its 200 MHz is -88 dBm.
- **It falls on the mixer's zero.** The two stations run at the same rate, so the line stands still in the I/Q plane, on top of the converter's and mixer's offsets. Switch it on and off some times a second and take the difference (gateware). The offsets drop out.
- **Off:** the gate stands still, so there is no line but what couples round it: 40 dB down or better (G), -121 dBm at the LNA, 33 dB under the noise. It is off during position verification. Its state is the program's to set and the log's to keep.
- **The pin:** P16 of the expander U1202 is free (`gen/blocks2.py`). A change takes some 72 us on the I2C bus: enough for this gate.
- **The room:** beside R801 a circle of 4.8 mm radius holds no pad on the front, and one of 11 mm radius near the jack none on the back (C, from the board file; tracks not looked at). The gate and its pad fit. The 250 MHz must come from the middle of the board, 14 cm: 0.05 to 0.1 ps/°C (G).
- **What it moves and does not remove.** The clock's way to the gate and the gate's own delay (about 0.5 ps/°C for ECL, G) take the receiver's place. The transmitter's delay is still found only by the loopback: the tap R775, the switch U780, R801. In two bands that needs the
  receiver tuned to the transmitter's carrier for a moment, so a pause of the link; in turns on one carrier the pause is there. That path is also the leak that caps the isolation (DESIGN_NOTES, "The self-test path caps the isolation").
- **It is section E's coupler.** E had "a coupler that feeds a tone at the antenna's plane into the receiver". This says how the tone is made and gated, and that R801 is the coupler. It moves from E into D for about a gate, a pad, a regulator and a line: some $5 to $10 a card (G).
- **Rev B cannot have it:** no 250 MHz on the card. A wire from outside onto R801 would try the idea: a signal generator locked to the station at 5.8 GHz and -30 dBm does the same as one line of the comb.

### 9.2 Both stations step together between carriers

**The idea.** On one carrier at a time, each way in turn, both stations step from 5.25 to 5.75 GHz and back. The difference of the two carriers' phases is a delay over 500 MHz of span.

**Verdict: it holds, in gateware and program only, on rev B too. Two corrections: two carriers do not show a bend, and the marks are still needed, but only to half a nanosecond.**

- **The phase comes back.** 5.25 and 5.75 GHz are 210 and 230 times the 25 MHz at the phase detector: whole-number settings, and the reference divider is 1 on rev B. Each edge of the reference is a whole number of carrier cycles, so a lock always ends on the same phase (C). Two things move it a little: the
  charge pump's offset, which goes with the tuning voltage, and heat. So the program must name the oscillator's band itself (`VAS_SHDN` = 1), or the chip may pick another band each time, with another voltage. How well it comes back is not measured (G: a few ps).
- **In option D the reference is divided** (250 MHz by 2 and by 5). The dividers run on through a step, so a run is consistent. After a new start only carriers on multiples of 250 MHz are safe; the ones between can be off by tenths of a cycle.
- **A step takes 0.3 to 0.5 ms** (C): two or three words on the serial bus to each synthesizer with the select over I2C, 0.1 to 0.2 ms; the chip's choice of its band, 10 periods of 50 kHz, 0.2 ms, which the program saves by naming the band; the loop, 80 kHz wide, 50 to 60 us to a thousandth of a radian.
  The receive loop stands still meanwhile; the VCXO need not move, as the receiver's carrier is a multiple of it too. Driven by the program as it is, with each word over the kernel's I2C, a few ms (G). Ten steps a second cost little of the link's time.
- **What it names.** In the two-way difference 500 MHz of span repeats every 1 ns, and a degree of error is 2.8 ps (C). A half cycle of the carrier is 87 to 95 ps. So the cycle is named if the phase between the two carriers is known to 15 degrees. The marks have to say only which nanosecond: 65 to
  200 ps are good enough for that. The filters' and amplifiers' own delay between the carriers is in it, and must be calibrated once per module by a cable.
- **What it is for.** On one carrier in turns the marks already came out right in simulation, as the path is the same both ways (S). So this is a second witness there, not a need. In two bands at once it would help more, and there it cannot be done: each way has its own carrier.
- **To see a reflection, step over more carriers.** Two points make a line. All 21 multiples of 25 MHz from 5.25 to 5.75 GHz give the echo's place to 2 ns (0.6 m) without doubt up to 40 ns, in about 10 ms of steps (C). On rev B each of them comes back to its phase, the divider being 1.
- **Not looked at:** whether the antennas and the radio rules allow each of these carriers. 5.25 to 5.725 GHz has other rules than 5.725 to 5.875.
- **First test, without a radio:** rev A or B with a cable and an attenuator: step a thousand times, and look at how the angle repeats on each carrier.

## 10. Notes for rev C (option D)

From the work on sections 2, 4 and 9 and on `gateware/timing/`. Computed or read from the netlist and the pin map unless marked. Nothing here has been drawn or tried.

### 10.1 Pins: three are needed, and three can be had without losing a jack

- **The flip-flops need none.** Their data can be the lines of outputs that exist: the FPGA already puts any pattern on them (10, 125 MHz, 1 pps; `out_chan.v`). The line goes to the 5 V driver as today, and to the flip-flop's D.
  - **A trap:** the 5 V driver must then be switched off by itself. At 125 MHz it would lose some 0.8 W. Today all six drivers hang on `TX_INH` together (`gen/blocks2.py`, IN- of each LMG1025). Give each of these lines a switch of its own, off at rest.
  - The same change parts the outputs from the transmitter's inhibit, which rev C wants anyway: a clock output must not stop because the transmitter is off.
  - Take them from OUT0 to OUT3. OUT4 and OUT5 are not there on connector J4 of a ZCU102.
- **The second clock needs none:** GBTCLK0 (D4, D5) is open on this card. It ends on a transceiver's clock pins on both ZCU102 connectors (J5: 229; J4: 130) and both ZC706 ones, and nowhere on a ZedBoard (D, `build/fmc_carriers.json`). The ZCU102's nets there are named with a second `_C`: a
  capacitor on the carrier, so check who has it before adding one. How the FPGA's logic gets it: the pins' own buffer and a transceiver's clock buffer, no transceiver needed (built in Vivado for J5 on 2026-12-26, also with the MMCM that makes the timing core's 500 MHz fed from it: no rule broken, timing met; not run, and what jitter that way adds is not known).
  Which clock goes where: the steered 250 MHz on GBTCLK0 serves White Rabbit in the cages. The logic then has its clean clock through that pin too, and H4/H5 can keep the VCXO. The other way round the timing core has the plain way in. **Advised: the 250 MHz on both** (the clock buffer U640 has three outputs
  unused), and the VCXO only where the fast link needs it, or on U640's second input as now.
- **The three that are needed:** the Si549's two bus lines, straight from the FPGA (the card's own I2C runs through the processor and is too slow to steer by, and the serial bus is full while the carrier loop runs), and the line that turns transmit and receive.

| free it, best first | how many | what it costs |
|---|---|---|
| **CLK1_M2C_N** (G3; ZCU102 J5 ball R8, J4 P9; ZC706 U27, AD28; ZedBoard C19) | 1 | nothing: the card holds it low beside the ADC's clock on the P leg. Every carrier has it on an ordinary pin. It is the ADC clock's partner on the carrier, so only a slow edge may go there: the bus's clock with a series resistor, not the T/R line. By the FMC's convention the pin is an input of the carrier |
| **LOOP_HOLD** (LA20_N) | 1 | nothing: the fallback loop's integrator may be reset from the expander. U1202 has P16 and P17 free. The fallback loop stays |
| **ADC_D4** (LA11_P), the lowest bit | 1 | 7 bits of 8. For a phase that stands still with no noise at half of full scale: 0.4 ps at the worst place instead of 0.2 (C). Noise spreads it |
| IN3 (LA16, a pair) | 2 | one jack, the slow one |
| ADC_D5 with D4 | 1 more | 6 bits: 0.9 ps the same way |

- **What was chosen (2026-12-26):** Jason would rather keep eight bits of ADC and drop a jack. IN3 goes. CLK1_M2C_N is the bus's clock (ST_SCL), LA16_P its data (ST_SDA), LA16_N the tone's fast switch (CAL_ON), LA20_N is TX_ON; LA11_P stays ADC_D4. The table is what it was chosen from.
- P16 is what section 9.1 wanted for the tone's gate. With LOOP_HOLD on P17 both fit.

### 10.2 What the timing gateware asks of the board

- **The pin map is free.** Any LA pin will do for an input or an output on a ZCU102: all are in its fast banks, with the serializer and the fine delay. The delay lines sit in the middle of the chip whatever the pin. A new map is a new constraint file (`gen/fmc_pins.py` writes it) and one line per name in
  `gateware/timing/zcu102/zcu_time_top.v`.
- **250 MHz as the station's clock is a parameter there:** `REF_NS` 4.0, `REF_MULT` 4, `REF_DIV` 2. Better than today's 25 MHz times 60.
- **No length matching for the flip-flops' data.** The gateware moves the edge in steps of 1 ns and of a few ps, and finds the middle of the 4 ns by looking where the flip-flop's output jumps. **For that the flip-flop's output must come back to an input of the FPGA**, on the card, once at least.
- **Put the watching tap behind the last driver, at the jack** (section 4, C.5), and make it switchable, off at rest. A tap from each remade output into IN2 through a small switch would watch them all in turn.
- **After every new lock the FPGA's 125 MHz stands on either of two edges of the 250.** That is harmless while a remade output is watched: a stamp of it says which. It is another reason for the tap.
- **D is 1.8 V, single-ended.** A CML or ECL flip-flop needs its other data input at the middle of that (0.9 V) and its D within its own range: pad or shift it, and give D and the threshold the same supply so that they move together.
- **Clear the flip-flops' power-up:** what the clean outputs do before the FPGA is loaded should be "low" by pull-downs, as `must_rest_low` checks for the other lines.
- **The Si549 at 3.3 V has a 3.3 V bus**, the FMC 1.8 V: two shifted lines. The node uses the part with 3.3 V and LVDS out, 110 mA at most; its library has the footprint and the symbol (ECP5-white-rabbit, `gen/lib.py`, `gen/library.py`, `docs/PARTS.md`).
- **The tone's gate and both flip-flops want the same 250 MHz with the fewest parts between.** What they share drops out, what they do not is drift. One fan-out beside the oscillator, then a pair to each.

### 10.3 Room, on rev B's board

Free of parts and their courtyards, in the board's own coordinates (mm, the board spans 24.9 to 193.1 by 24.9 to 93.5). **Tracks, planes and the shield's places were not looked at.**

| where | front | back | good for |
|---|---|---|---|
| x 60 to 84, y 26 to 36, at the top edge above the TCXO (79, 39.5) and the reference switch U660 (81, 41; back) | 24 x 10 | 12 x 10 at (62, 32) | **the Si549 (7 x 5), its regulator and the fan-out.** The TCXO's and REF IN's lines end here already |
| x 123 to 135, y 26 to 36, beside the transmit synthesizer U520 (143.5, 39) | 12 x 10 | the same | the divider for the synthesizers; a clean output's flip-flop and driver |
| x 26 to 40, y 32 to 78, over the FMC connector | 14 x 46 | the connector | slow parts only: every LA line passes below. An expander, shifters |
| near the receive jack: (174, 84) on the back, a circle of 4.8 mm at (184, 92.5) on the front | small | 12 x 10 | the tone's gate and pad, beside R801 (184, 86.1) |
| (95, 73) and (119, 78) | - | 12 x 10 each | regulators |

- **New jacks are the real question:** the two rows of vertical SMAs (x 63 to 143, y 47.5 and 63.5) are full, and so are the right edge's launches (y 31, 45, 73.5, 87.5). T/R wants three jacks, the clean outputs two or three.
  The first candidate for a clean output is the top edge between x 60 and 84.
- Growing the board in the middle costs the fast path 0.34 ns for 48 mm (C). At the right-hand end behind the launches it costs nothing there.

### 10.4 Traps in the scripts

- **`mfg/make_release.py` writes to `mfg/release/`** (OUT, line 49), and `tools/final_checks.py`, `tools/trial_checks.py`, `tools/check_order_notes.py` and `mfg/cost_estimate.py` know that folder too. For rev C it must be `mfg/release_revC/`: change it in one place that they all read, first of all. `BI.REV` in
  `gen/board_info.py` is in every file name.
- **A new work tree has no `build/`:** it is not in git. `build/fmc_carriers.json` (the carriers' pins, which the pin map reads), `build/board_input.json` and `build/net_loads.json` must be made or copied. Copy, do not link: a script run in one tree would write into the other.
- **`tools/hand_repair.py` belongs to the copper of `build/d2r6` alone,** and `tools/variant_3x3.py` and `variant_more.py` to that board after it. After a new route none of them may run. The 3 x 3 mm amplifier, the 3 dB pad (R836 to R838) and R1306 are in the model and the floorplan since commit 3c69f5c.
  **The amplifiers' hand-laid copper and the keep-outs under the jacks' bodies are only in those two scripts:** carry them over as planned copper and as keep-outs before the route. Compare rev C's netlist with rev B's, part by part, before the first route.
- **`gen/floorplan.py` CELLS are placed by hand** and hold absolute places. A part added in one is not moved out of the way by anything.
- **A route takes about 3 hours** at this size. Run the planning-only board first (`COSTASLINK_PLANNED=1`, HANDOFF "Rebuild").
- **The simulated board** (`gateware/bringup/sim/`) reads KiCad's netlist, but its chips are models: a new chip needs one, or it does nothing there (the 3 x 3 mm amplifier's doubled output pins stopped the first run). Run `tb/test_board.py` after the schematic is drawn: it finds a crossed select line before the order.
- **The list for this route:** HANDOFF.md, "For the next revision", and the same phrase in DESIGN_NOTES.md. Still open of it: 100 ohm at each output of U402 and U403, 47 uF of electrolytic beside C350, a divider at the OVLO pins of U1301 and U1351, U651 beside U650, the three vias under C745, a switched and
  terminated injection at the receive end (section 9.1 wants the same place), node A's capacitor at the 6.8 nH's pad.

### 10.5 Which revision is it: how gateware and program learn it, and what they do when they cannot

Rev C changes four lines (`docs/REVC_PLAN.md` section 0 on its branch). LA20_N low is rest on both cards, but **rev B's program holds it high most of the time** (LOOP_HOLD high rests the fallback loop, `clfmc.py`), and that is TX_ON on rev C.

| line | rev B | rev C |
|---|---|---|
| CLK1_M2C_N (G3) | 1 kohm to ground | ST_SCL, the Si549's bus clock |
| LA16_P (G18) | **an output of IN3's comparator** | ST_SDA, the bus's data, open drain |
| LA16_N (G19) | **the same comparator's other output** | CAL_ON: lets the calibration tone into the receiver; counts only while CAL_ARM is set on an expander |
| LA20_N (G22) | LOOP_HOLD | TX_ON; counts only while TR_ARM is set |

On a rev B card a bus master or a CAL_ON driven here would work against the comparator. The other way round, a rev B bitstream on a rev C card ends the pair with 100 ohm, which joins ST_SDA and CAL_ON: nothing comes of it, as CAL_ARM rests low.
**A bitstream is for one revision:** LA16 is a pair with an end in one and two single lines in the other, and that is fixed when it is built. `card_rev.v` therefore does not choose between two uses; it holds the lines back when the card is not the one the bitstream was built for.

**Four witnesses, none of which needs a new part:**

| witness | rev B | rev C | no card | who reads it |
|---|---|---|---|---|
| **G3, the strap** | low: 1 kohm to ground (R101) | high, **if rev C pulls the bus clock up to VADJ on the FMC's side of its shifter** (4.7 kohm; the FPGA pad's own pull-down is some ten times weaker) | low: the pad's own pull-down | the gateware, before it drives anything |
| **the EEPROM's part number** | "CostasLink-FMC rev B" | must say "rev C" (`tools/fru_image.py`) | does not answer | the program, over the carrier's I2C. On a ZCU102 it is always written: with a blank one the carrier leaves VADJ off |
| **0x23 on the card's I2C** (added when rev C's plan put its new expander U1203 there) | silent | answers | silent | the program |
| **U1202 P17**, only while it is an input: an expander keeps its state when the FPGA alone is loaded anew | high: nothing on it but the expander's own pull-up (100 uA at most, its sheet) | low: LOOP_HOLD_M with its 10 kohm to ground (R404) | does not answer | the program, before it makes P17 an output |

**The gateware** (`gateware/timing/rtl/card_rev.v`, simulated with all three cards and with right and wrong letters): after its reset it leaves all four lines alone, waits until G3 has stood still for 8 ms, and keeps what it saw, as the bus moves the line later. The program writes the letter from the EEPROM into a register.
Only when both agree does it drive: LOOP_HOLD for "B", TX_ON and the bus for "C". **Until then it drives none of the four and holds TX_ENABLE low.** A loose card or a VADJ that comes late looks like "B or none", which then disagrees with the letter: the program asks for a second look.

**The program:** clears rev C's TR_ARM and CAL_ARM first (U1203: the value, then the direction), then reads the EEPROM, the strap, 0x23 and P17.
- All agree: it writes the letter and goes on.
- The EEPROM is blank or unreadable: it says so and offers the reading steps only. `--card-rev C` by hand lets the receiver, the clocks and the bus run, if the strap agrees; **it does not transmit before the EEPROM is written.**
- Two disagree: it stops, names both, drives nothing. There is no switch to overrule the strap.

**What this asks of rev C:** the pull-up on G3's FMC side, to VADJ itself and not to a rail that comes up later; the same on LA16_P; "rev C" in the EEPROM's image; LOOP_HOLD_M's 10 kohm kept; a pull-down on TX_ON at the card.
**Rev C's plan adds TR_ARM and CAL_ARM** (U1203, low at rest): TX_ON counts only while TR_ARM is high, so no bitstream of rev B's can transmit on a rev C card or turn its switch.
**Rev B's program** (`gateware/bringup/sw/clfmc.py`) reads EEPROM, 0x23 and P17 since 2026-12-26 before it drives anything, and stops at a rev C card (`tb/test_board.py`, `t_revision`; the EEPROM's part of it alone, as the simulated board is a rev B). A copy from before that day does not look.

### 10.6 What rev C's clocks and its transmit monitor ask of the gateware

- **The 250 MHz on GBTCLK0 arrives inverted,** 2 ns. It is always the same, so it is a number in the gateware and no search. The flip-flops' data window is found by looking anyway (10.2).
- **The ADC's clock is not the VCXO.** It is an oscillator of its own, 80 MHz (Y690), locked to nothing. So the VCXO reaches the FPGA only through U640's second input, on CLK0, in the place of the TCXO or REF IN. The ADC's own clock is measured against the station's by the stamper: ADC_DCO, divided, on an input of it.
  For a phase that stands still that clock hardly matters; for the marks it does, as the samples' times come from it.
- **The transmit monitor** (a mixer at the ANT jack against the comb's line, read by an ADS1115 over I2C) needs pilots at +I, +Q, -I and -Q. `TXI` and `TXQ` can hold any of the four today (register 070). What the slow converter asks for: **the pilot must be the same through a whole conversion,** 1.2 ms at its fastest. Either the pilot stands that long,
  or short pilots of one direction come evenly among the data all through it. The gateware keeps count of which direction it is in and the program reads the converter in its step. The start of a conversion goes over the processor's I2C and wanders by a millisecond or so, so each direction stands for 10 ms or more: 25 rounds a second at the most, enough for heat.
  The phase is atan2 of the two differences (+Q less -Q, +I less -I), so the mixer's offset drops out, and so does the pilots' share of the time as long as it is the same for all four.
- **The transmit delay in turns on one carrier, with no new part:** the receiver's angle is taken in the station's own slot too. Gateware only.
- **CAL_ON** goes on and off with the slots, from the same list of times as TX_ON.
