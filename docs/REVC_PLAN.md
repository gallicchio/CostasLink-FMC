# Rev C: what was decided before the schematic (option D), and since

2026-12-26. Drawn and routed since; nothing is built. Where a section below differs from the board, the board and the table at the end hold. *Computed*, *data sheet* and *guess* are marked. The reasons behind option D are in `TIME_TRANSFER_OPTIONS.md`, sections 3, 4 and 10. Rev B stays frozen in `mfg/revB-potential-release-2026-12-26/`.

## 0. The owner's answer of 2026-12-26, and what it changes

Eight bits of ADC, one jack fewer; the radio and the timing pushed as far as is reasonable; a bigger board is fine. This section overrules the ones below until they are rewritten from the new netlist.

**The jack that goes is IN3** (LA16, G18 and G19).
- **Why not IN4, IN5, IN6, OUT4 or OUT5:** they sit on LA30 to LA33, which connector J4 of the ZCU102 does not have. The station clock could then not be steered on J4, and two cards on one ZCU102 is the natural bench test of a time link. LA15 and LA16 are on every site.
- **Why not IN2:** it is the 1 PPS by convention, and OUT0's loop-back ends there.
- **What is lost:** a slow single-threshold input, and joining IN2 and IN3 into one LVDS input. J4 keeps IN0, IN1 and IN2; the other sites keep six inputs.
- **LA11_P** is ADC_D4 again, as on rev B.
- **LA16_P (G18)** is ST_SDA, open drain, with the 4.7 kohm to VADJ that says rev C.
- **LA16_N (G19)** is CAL_ON, from the FPGA: the tone reaches the receiver only while it is high *and* an expander line, CAL_ARM, is set. The tone can then be put into guard times of the link in under a microsecond, where I2C takes some 72 us.
- **On a rev B card both pins are outputs of IN3's comparator.** The gateware must leave CAL_ON undriven until the program has read "rev C". Rev B's gateware puts 100 ohm across the pair on a rev C card; CAL_ARM rests low, so nothing comes of it.
- **The watch of CLK and PPS moves to IN4.** IN4 is absent on J4, but so are CLK and PPS.

**A bitstream is for one revision.** LA16 is a terminated pair on rev B and two single lines on rev C, fixed when the bitstream is built. `gateware/bringup/rtl/card_rev.v` only holds lines back on the wrong card; it does not make one bitstream fit both.

**What was weighed for the timing.** Gains are for a card's own delay. (C) computed, (S) data sheet, (G) guess.

| item | gain | parts, area | risk | verdict |
|---|---|---|---|---|
| **Transmit delay watched while the link runs**: a mixer at the ANT jack multiplies a sample of the signal sent with the station's comb line; a 16-bit converter on I2C reads it | the card's transmit chain's 0.2 to 0.7 ps/°C (and what the FPGA's own buffers add) falls to the mixer's and gate's own, some 0.3 (G) | LTC5510 (C688646, 22 free, $10.4; C459909, the same part on tray, 28 free, $15.0; asked 10:23 Pacific), ADS1115 (C37593, $1.2), 12 passives; 80 mm² | data averages to zero, so the gateware must send pilots pointing at +I, +Q, -I, -Q in turn. New circuit, not simulated | **draw** |
| **The same in turns on one carrier, without new parts**: the self-test path stays closed while the station sends; its receiver is free then | the loop less the tone gives the transmitter | none | the receiver sees -30 dBm or so, another gain setting than the link's (G) | **a mode of the program**; the first check of the mixer |
| **Tone fed in at the ANT jack** | takes in the T/R switch, two cables and the 9 mm: some 0.05 ps/°C (G), and all of a changed cable | a 1 kohm, a block, one more SKY13370; 10 mm² | none seen; R801's feed stays for use without the switch | **draw** |
| CML tone gate, NB7L1008MM | its phase depends less on the edge | the same land, other load | 3 in stock at $25 (asked 10:21 Pacific) | **no**; the lands allow it later |
| **Shield can on the station clock** | still air, less pick-up (G) | a ring of bare grounded copper on the tongue | JLCPCB has no frame in stock: soldered by hand, or left off | **draw the ring** |
| Shield cans on the transmit and receive chains | isolation, not measured (G) | a 1 mm ring all round each | the ring's place is taken by rev B's parts: **the fast path would move** | **no.** Jason, 2026-12-26, about 11:06: "I'll leave the shield cans off for now." No can and no ring; see below for a later one |
| **T/R isolation of 60 dB** | 51 dB of the switch (S) and 82 dB of the mute (S): over 100 dB for the signal (C) | T/R lines on the tongue, between rows of ground vias, away from both chains | what leaks on the board is unknown until measured | **layout only** |
| DDMTD helper, a second Si549 | finer steps than the time stamper; the drift of the input's comparator and the FPGA stays (G) | an Si549, two flip-flops, their supply: some 150 mA | a second free-running clock beside the first | **no**: the FPGA has both clocks at once and can make the helper's clock itself |
| **References measured against the station clock** | none new | none | - | **one at a time**: the station on GBTCLK0, and TCXO, REF IN or VCXO on CLK0 through U640. See below for two at once |
| ADC sampled from the station clock (250 / 4 = 62.5 MHz) instead of its free 80 MHz oscillator Y690 | next to none, see below | a divider, a multiplexer, 6 passives | the carrier loop's gateware at another rate | **no** |
| **Outputs watched** | - | none new | CLK and PPS share IN4 | **has it** |
| **Two more thermometers**: at the station clock and at the T/R switch | a slope can be taken out (G) | two TMP1075; 30 mm² | none | **draw** |
| **A regulator for the CLK and PPS drivers** | their 125 MHz current stays out of the flip-flops' supply | a TPS7A94 and 10 passives; 60 mm² | more power | **draw** |

The tongue grows from 30 to about 45 mm for this.

**Two references at once** (REF IN and the VCXO, both against the station) lack a clock input. It matters in one case: the station follows an outside standard while the VCXO follows the other station.
- Without a change: a cable takes REF IN's source, or REF OUT set to the VCXO, to a free IN jack. The time stamper sees it there, with the jack's comparator in the path. Or U640 is switched to and fro once a second, which is enough for steering.
- A proper answer would be a clock-capable pair more, and the connector has none. Not drawn.

**The ADC on the station's clock gains nothing worth its price.**
- The carrier's phase is read at baseband. In turns on one carrier the difference of the two stations is at most some kilohertz: a sampling instant wrong by 1 ns then moves the phase by a millionth of a cycle, 0.2 fs (C).
- The marks only choose the right carrier cycle. They must be good to half of one, 95 ps at 5.25 GHz (C). Measuring Y690 against the station in gateware costs well under 1 ps after a millisecond (C, if one stamp is good to 50 ps: G).
- The price is in the carrier loop. A sample takes 16 ns, not 12.5: with some 15 clocks of delay (G) that is 53 ns more, 2 degrees of the 47 to 49 degrees of margin at its 103 kHz (C), and every filter and coefficient anew.

**The LTC5510 is shared:** RabbitEars' board uses it too. Fifty are free in both packings, two cards of rev C need two.

**What the transmit monitor is: a tracker of heat for the mode with two carriers.** It does not see single slots. In turns on one carrier the self-test path gives the transmit delay at the link's own speed, with no new part.

**How long a pilot must be.** The ADS1115 makes 860 readings a second at most, 1.2 ms each (data sheet), and the processor's I2C starts them with about a millisecond of wander.
- The converter averages. **The mixer limits** (corrected 2026-12-28, `sim/twtt/revc/monitor.py`): its output follows the direction of the symbol sent and not its size, so it is not "the comb line times the symbol". Data that go equally often in each direction average to nothing, and the pilots' share is left. Short pilots spread evenly among the data in 10 to 20 us slots add up the same as one long one.
- **The bring-up program measures slower than what follows assumes:** eight single conversions a direction, 42.4 ms of waits alone for four directions, the bus and the PC on top (Astra's H11, 2026-12-31). It tests the part. A tracker has to let the converter run and note when each reading was taken.
- **The direction must stand still for 10 ms.** All pilots point at +I, then -I, +Q, -Q: 40 ms a round, 25 rounds a second at most. The filter (1 kohm and 100 nF a leg) settles in under 1 ms; the program drops the readings that touch a step.
- +I less -I takes away the mixer's offsets and the carrier leaking into its other port, which do not turn with the symbol.
- **Noise.** The comb line gives some 8 mV at the mixer's output (G: -28 dBm in, -2 dB; computed since: 7.8 to 10.8 mV at 5.25 GHz, 6.5 to 9.0 at 5.75). The converter's noise is 7.8 uV rms at +-0.256 V (S). With pilots 10 % of the time that is about 0.02 ps in one second, with 1 % some 0.2 ps (C).
- **The gateware must count the symbols sent and balance them,** the pilots included: as much in each direction as in the others. Scrambling alone is not enough. Random data leave 0.1 ps in one second with 10 % pilots and 1.0 to 1.2 ps with 1 % (simulated), several times the converter's noise.
- No cheap way to make it fast was found: the serial bus belongs to the carrier loop, and no FMC pin is free.
- **It works above some +17 dBm at the TX jack:** the mixer wants -6 dBm or more at its LO (S) and gets the transmitter less some 23 dB. With the attenuator turned down it does not count. **A risk for the bench:** at the usual setting the grid's corner gives +20 dBm, but the pilots only +14.9 dBm, so -8.8 dBm at the mixer's LO against its minimum of -6 (computed). The sheet shows the gain flat down to -12 dBm at 1.8 GHz. **The -6 dBm is its figure up to 5 GHz only, and its outputs are specified from 1 MHz up, not at DC** (Astra's H7, 2026-12-31). So neither station carrier has a limit to meet: what counts is a measurement of both outputs' gain and offset against the pilots' power, the phase and the temperature, held against the self-test's path. R1724 at IADJ is 1 kohm since 2026-12-31, the sheet's value for an output below 1200 MHz; 1.8 kohm stood there, its value for higher ones (H1).

**What a can over the transmit or the receive chain would need later** ("for now" leaves the question open):
- a ring of bare grounded copper, about 1 mm wide, all round each chain on the top, with ground vias along it. Rev B's parts stand where it would run, so they and the copper between them move;
- a way through the wall for each line that enters or leaves: a notch in the can, or the line on an inner layer under the ring;
- the fast path drawn, simulated and measured for length again: `tools/fastpath_same.py` compares it with rev B's and would fail, as it should;
- the lines under the lid looked at again, because a lid close above a microstrip changes its impedance and a closed box can resonate in the band (not computed);
- a can: JLCPCB has no frame in stock, so it is soldered by hand.

The ring on the tongue, for a hand-soldered can over the station clock, is another matter and stays.

**A cover against draughts, in place of the two shield cans.** The holes at (65.5, 5.5), (65.5, 62.05), (104.5, 50.5), (164.5, 13), (164.5, 55.5) and the two at the tongue's end go right through and are grounded. Longer screws through the feet's holes carry a flat lid, bent sheet or printed, over everything from the FMC connector to the tongue's end.
- It stands 12 mm above the board, over the tallest part but the vertical jacks; those pass through holes in it.
- It stops moving air. It shields nothing until sheet metal touches the grounded holes, and even then not between the chains.

## 1. Pins: three lines change their use, none is added

| FMC line | rev B | rev C | cost |
|---|---|---|---|
| CLK1_M2C_N (G3) | held low by R101 | **Si549 bus clock**, slow edges, a resistor in series | none: it is a plain pin on all five carrier connectors (`build/fmc_carriers.json`) |
| LA11_P (H16); **overruled by section 0: ADC_D4 stays, the bus data went to LA16_P** | ADC_D4, the ADC's lowest bit used | **Si549 bus data** | the ADC has 7 bits instead of 8. A phase that stands still at half of full scale: 0.4 ps at the worst place instead of 0.2 (computed) |
| LA20_N (G22) | LOOP_HOLD | **TX_ON**: transmit when high, receive and mute when low | none: LOOP_HOLD, a slow line for the fallback loop, moves to U1202 P17 |

- GBTCLK0_M2C (D4, D5) was open and carries the second clock. The ZCU102 has capacitors of its own there. This card has them too, because not every carrier must have them.
- The notes put TX_ON on LA11_P and the bus data on LA20_N. Exchanged here: LA20_N already goes through a channel of U400 to 3.3 V, which is what TX_ON needs.
- LA20_N at rest is low (2.2 kohm to ground on the FMC's side, 10 kohm behind the translator).

**What rev B's gateware really does with LA20_N** (read 2026-12-26 in `gateware/bringup`): low from configuration until the program starts (`clfmc_core.v`, `hold` resets to 0); **high while the program runs** (`clfmc.py` writes 2 to register 14); low again for the test of the analog loop. So a rev B bitstream shows both levels, and no polarity of one line
can mean "receive, muted" for all of them.

**The choice: TX_ON counts only after rev C's program has armed it.** A line of the new expander U1203, TR_ARM, is joined with TX_ON in a gate. TR_ARM rests low by a resistor, at an I2C address that rev B's program does not know. TR_ARM is joined with TX_ENABLE in a second gate, for the mute. The result:

| LA20_N | TR_ARM | state |
|---|---|---|
| nothing drives it (low) | low | receive, muted |
| rev B's bitstream at rest (low) | low | receive, muted |
| rev B's bitstream running (high) | low | receive, muted |
| rev C, high | high | transmit, if TX_ENABLE is high too |
| rev C, low | high | receive. Muted if TX_ENABLE is low; with it high the modulator stays on, for slots muted by a zero baseband |

- The polarity stays active high, as `gateware/bringup/rtl/card_rev.v` has it. Rev B's gateware cannot transmit on a rev C card at all.
- **One gap:** the expander keeps its state when only the FPGA is loaded anew. Rev C's program must clear TR_ARM when it ends. If it was killed, a rev B program that asks to transmit then does transmit.

**How the revision is read** (`TIME_TRANSFER_OPTIONS.md` 10.5). G3 is the strap: 1 kohm to ground on rev B, 4.7 kohm to VADJ on rev C, on the FMC's side of the shifter, fitted in every variant. LA11_P has the same pull-up. The EEPROM's part number says "rev C". **An answer at I2C address 0x23 is the simpler
sign:** only rev C has the expander U1203. U1202 P17 is low on rev C and high on rev B, but it counts only while its direction bit says "input": the expander keeps its state when the FPGA is loaded anew, and a program may have made it an output.

**Expander lines that must rest low: 4.7 kohm to ground, not 10.** The TCA9555 pulls each pin up with 100 uA at most at 0 V (its sheet). Over 4.7 kohm that is 0.47 V. The limits it must stay under: 0.8 V for the 74LVC gates at 3 to 3.6 V (margin 0.33 V), 0.99 V for the switches SN74LVC1G66, 0.4 V for the OE of the LMK00105,
which therefore gets a gate before it (U1538, U1568, U1573) and the same 4.7 kohm. R404 becomes 4.7 kohm too, since the switch U638 reads that line as well as the expander.

**Rev C's program at its start:** clear TR_ARM (the value first, then the direction), read EEPROM, strap and 0x23, then write the revision to `card_rev.v` (its timer runs on a clock that always lives, `gateware/timing/rtl/clock_alive.v` tells it that the other does).

**Lines looked at for the Si549's data line instead of ADC_D4:**

| line | why not |
|---|---|
| SPI_SCLK, SPI_MOSI, SPI_MISO, SPI_CS_STROBE | the carrier loop writes the VCXO's DAC over them all the time |
| TX_ENABLE | its watchdog must work with no bus alive |
| ADC_DCO | the ADC's clock |
| IN2, IN3 (LA15, LA16) | each is a jack; IN2 is the 1 pps by convention |
| OUT4, OUT5, IN4 to IN6 (LA30 to LA33) | jacks, and absent on ZCU102 J4 |
| the comparators, the transmit pairs, IN0, IN1, OUT0 to OUT3 | the fast path |
| the card's own I2C (C30, C31) | goes through the processor: too slow and uneven to steer by |

No slow line is left that an expander could take: rev B already moved the select address there. LOOP_HOLD was the last.
- The clean CLK and PPS outputs take their data from OUT4 and OUT5 (LA33). OUT0 to OUT3 would also reach connector J4 of the ZCU102, which has no LA33, but a tap on them is a change to the fast path. **So the two clean jacks do not work on J4**, and each shares its pattern with its 5 V jack.

## 2. The clock tree

```
Si549 250 MHz --> LMK1D1204 --> GBTCLK0_M2C (FPGA)
VCXO 25 MHz ----> (select)  --> flip-flop clocks, in a chain: divide-by-2, CLK, PPS
                            --> tone gate (own switched supply) --> pad --> R801 at the receive end

divide-by-2 (125 MHz) --> LMK00105 --> transmit mux, receive mux, REF OUT mux
CLK flip-flop (D = OUT4) --> LMK00105 --> CLK OUT jack; the watch is a switch at the jack (U1630)
PPS flip-flop (D = OUT5) --> LMK00105, outputs joined --> PPS OUT jack; the watch is a switch at the jack (U1631)

transmit synthesizer <-- TCXO | REF IN | VCXO | 125 MHz
REF OUT              <-- TCXO | REF IN | VCXO | 125 MHz
receive synthesizer  <-- VCXO (rest) | 125 MHz (one-carrier mode)
CLK0_M2C (FPGA)      <-- TCXO | REF IN | VCXO | the station clock's 125 MHz: the transmitter's reference, or the VCXO (CLK_SEL)
```

- **125 MHz to the synthesizers, not 250:** the MAX2871 takes 210 MHz at most (data sheet). Its R = 5 makes 25 MHz, and 5.25 and 5.75 GHz are whole multiples of 25 MHz: 210 and 230.
- **Which 25 MHz edge a synthesizer locks to does not matter at those carriers,** because 125 MHz edges are a whole number of carrier cycles apart (42 and 46). Nor does the divide-by-2's start: 4 ns is 21 and 23 cycles (computed).
- **The copies of a reference that is not in use are stopped, not the oscillators.** U1535 stops its three copies of the 125 MHz and U1600 the VCXO's copy VCXO_B. But Y610 goes on driving U1607, U615 and U1600, Y600 U1601 and U1604, and a signal at REF IN its comparator U651: 25 MHz stands beside the 125 MHz then (Astra's H6, 2026-12-31). On the bench, look for lines 25 MHz and its small difference away from the carrier. A leak of one reference into another is multiplied by the synthesizer's 210 to 232: 46 to 47 dB (computed). The selectors are logic multiplexers with drive, one set for each destination, not shared passive switches.
- **Everything new is off at power-up,** and the selects rest at rev B's choices.

## 3. Transmit, receive and the outputs

- **T/R switch on three jacks of its own.** The fast path does not pass it. Control is TX_ON.
- **Mute:** the modulator's DSOP pin gets NOT (TX_EN AND TR_ARM). Nothing is added to the RF chain. Off in 100 ns, on in 220 ns, some 82 dB down (data sheet, typical); the carrier that leaks past an ADL5375 is not measured here.
- **Why the mute does not hang on TX_ON** (changed by the design review of 2026-12-26; until then it did, by TX_GO). Rev A measured that switching the modulator pushes the transmit LO by 7 to 16 ppb, and that after gaps of 10 ms or more its phase comes back at a random 180 degrees (`TIME_TRANSFER.md`, the table of mutes). With one line for the switch and
  the mute, every receive slot would have switched the modulator, with no way round it. Now the gateware chooses: TX_ENABLE low in the slot (some 82 dB down, and the push), or TX_ENABLE high and a zero baseband (the carrier's leak stays, behind the switch's 40 to 51 dB; no push). Whether rev C's own regulators make the push smaller is the first thing to measure for time transfer.
- **The switch's closed port** then takes the transmitter's power into its own 50 ohm: 24 dBm at 105 C, 27 dBm at 85 C (its sheet); TX OUT gives +20 dBm.
- **The outputs leave the transmitter's inhibit.** OUT0 to OUT3 share an enable; OUT4 and OUT5 have one each, off at rest. At 125 MHz a 5 V driver would lose about 0.8 W (computed), so OUT4's stays off while CLK OUT is used.
- **IRIG-B:** the DC form goes out at 5 V on any OUT jack and in at any IN jack with its threshold. The AM form can be read by a threshold. **There is no AM output.**

## 4. New parts

JLCPCB, asked 2026-12-26 09:02 to 09:12 Pacific with `tools/jlc_api.py`. *Free* is what is not held for others.

| part | code | places | stock (free) | price at 2 |
|---|---|---|---|---|
| Si549, LVDS, 3.3 V: 549BACB001937ACG | bought first | 1 | - | see CONSIGNMENT.md; the program sets 250 MHz |
| LMK1D1204RGTR | C2985730 | 1 | 224 | $5.27 (at 20) |
| MC100EP52DG | C603229 | 3 | 52 (33) | $9.86 |
| LMK00105SQX | C962537 | 3 | 451 (438) | $5.08 |
| NB7L1008MNTXG (the ECL part; the CML one is NB7L1008M**M**N), the tone gate | C899920 | 1 | 33 (33) | $10.71 |
| HMC8038LP4CETR, T/R switch | C208270 | 1 | 156 (133) | $7.42 (at 20) |
| DC-012-5A-2.0, vertical DC jack | C381117 | 1 | 4899 | $0.23 (at 20) |
| SN74LVC2G157DCUR, 2:1 | C473347 | 7 | 735 (718) | $0.61 |
| SN74LVC1G34, SN74LVC1G00, PCA9306, TMP1075, TCA9555 | | | over 10,000 each but TCA9555 (not asked today) | under $0.40 |

- **T/R switch:** the HMC8038 isolates 51 dB from 4 to 6 GHz, 40 dB at least, and settles in 170 ns (its sheet, from JLCPCB's part page). The 60 dB of its title is below 4 GHz. The PE42423 has 41 dB and 500 ns; it is the second choice, with other pins.
- **What reaches 60 dB is the switch and the mute together.** With the modulator's DSOP high the signal is some 82 dB down and the carrier that still leaks is at -51 dBm at 5.25 GHz and -45 at 5.8 at the modulator's output (its sheet's Figure 27, read off the plot), 47 and 41 dB under the grid's corner. With the switch's 51 dB that is 98 and 92 dB (computed). The 0.04 ps at 300 m
  and 0.13 ps at 1 km for a 60 dB path then hold **only with both stations at full power** (`sim/twtt/revc/tdd.py`, simulated). The idle and the pilots are lower, so the error is larger: on the idle 0.15 ps at 300 m and 0.52 ps at 1 km. That is with the leak of 2.15 GHz, -53 dBm; Figure 27 has it 2 dB higher at 5.25 GHz and 8 dB at 5.8, which makes at most 0.4 and 1.3 ps.
  A receiver hears only its own leak during the flight time, so the gateware can measure it there and subtract it. What leaks on the board itself, past the switch, is not known and must be measured.
- **Shared, scarce parts:** ECP5-white-rabbit's two boards take 6 of the 33 free MC100EP52, rev C's two take 6 more. Same pins: MC10EP52 (0 in stock) and the MC100EP52DR2G on reel (C603230, 10). MC100EP51 has a reset where this has D's inverse: not a stand-in. **There is no real second source at JLCPCB;** both boards' parts should be bought
  in one go.
- **NB7L1008:** the CML part NB7L1008M has the same pins but another load (C603390, 3 in stock; asked 2026-12-26 09:43 Pacific). No other part with the same pins was found. The NB7L14M (C891910, 8 in stock, $22.85) does the same with four outputs in a 16-pin package: a change of the board.
- **Tone gate:** ECL, 50 ps edges and 750 mV (data sheet, typical), 165 mA of its own and 27 mA for each of the two loaded pairs, Q0 and Q1. Its lines are -27 dBm at 5.25 GHz and -29 dBm at 5.75 GHz before the pad (computed, Gaussian edges; -33 and -36 with the slowest edges the sheet allows). After the pad, R801, two switches
  (2.3 dB) and 91 mm of track (3.1 dB) that is **-84 and -85 dBm at the receiver** at 50 % duty (computed, `sim/twtt/revc/tone.py`). The -79 and -81 dBm written here until 2026-12-28 left out the switches and the track. The noise is still far below what is needed: 0.017 ps in a second as used.
- **The two lines depend on the clock's duty cycle, and can vanish.** They are the 21st and 23rd harmonics of 250 MHz, 5.25 and 5.75 GHz. At the gate's typical 49 % they are -86 and -88 dBm. At 47.6 % and 47.8 % (or 52.4 and 52.2 %) they are zero (computed); the sheets of the Si549, the LMK1D1204
  and the NB7L1008 each allow 45 to 55 %, and nothing on the board corrects it. **Both lines must be measured on every board.** The fallback is a carrier pair on the even harmonics, 5.0 and 5.5 GHz (6.0 only last: the switches U1680 and U1683 are specified for loss and isolation to 5.85 GHz), which are nothing at 50 % and grow as the odd ones fade. The transmit monitor uses the same comb.
- **The tone's order:** the station clock runs first, then the gate's supply (TONE_EN); at the end the supply goes first. With no clock at its input the gate may oscillate by itself (its sheet, note 1).
- **CLK OUT and PPS OUT come late after their enable:** the LMK00105's enable is taken over by its own input clock, so the first PPS comes 2 to 3 seconds after PPS_OE (computed). Programs must wait for it. **Switching off takes edges as well:** two falling ones and a rise of the very line it passes on (its sheet, 7.3.3.1). So a program ends the pattern low, takes the enable away while pulses still come, and stops the pattern afterwards; a line that stopped high stays high (Astra's H8, 2026-12-31).

## 5. What each fitting does

| fitted | what works |
|---|---|
| **D complete** | all of the above |
| **D without the tone** (gate, its supply switch, pad) | everything but the calibration tone |
| **C** (also without Si549, flip-flops and their buffers) | references from TCXO, REF IN or VCXO; VCXO on GBTCLK0; T/R, mute, OUT0 to IN2, thermometers. No 125 MHz, no clean jacks |
| **no new part at all** | works as rev B only if the reference multiplexers and the mute gate stay: they replaced U660 and stand in the transmitter's lines. These two groups are therefore fitted always |

## 6. Power

Rev C with everything on draws **1313 mA from 12 V, 15.8 W** (computed from the data sheets' typical currents, `docs/MODEL_CHECKS.md`), against the FMC's 1000 mA; 1.61 A with every part at its maximum. About 15 W of it is dissipated on the board. As the radio alone, the station clock and the tone off, it is about 1000 mA (rev B's own figure was 974). **A fully used card therefore runs from 12 V at its DC jack**, with a fan across the card at 2 m/s or more, or along it at 3 m/s or more (`docs/BRINGUP.md` section 2).

## 7. Where it goes

Rev B's copper stays; only changed and new nets are laid. `tools/revc_eco.py` and `tools/revc_place.py` do it, and `tools/fastpath_same.py` compares the fast path with rev B's, piece for piece.

**The outline is a T.** Rev B's 168 x 68.5 mm board keeps its antenna jacks at the front edge. Between them a tongue grows, 45 mm long and 41.5 mm wide (x 168 to 213, y 13.5 to 55.0). It carries the station clock, the CLK and PPS jacks and the transmit/receive switch with its three jacks. The width leaves a torque wrench its 7.5 mm at each antenna jack.

**How it is held.** Rev B already overhangs the carrier by 91.5 mm and stands there on H5 and H6, at x 164.5. The tongue adds two grounded holes, H8 and H9, at (193.0, 17.0) and (193.0, 51.5), for two more standoffs of the same height.
- With the feet, a cable's pull at the new jacks goes into the bench, not into the FMC connector.
- Without them, the tongue's end is 48.5 mm past H5 and H6: 1 N there is 0.05 N m about them (computed). If no standoff is fitted at all, the lever on the connector grows from 168 to 213 mm, 27 % (computed). **Fit the feet.**

**What the outline costs.** JLCPCB prices the enclosing rectangle: 213 x 68.5 mm, 146 cm², where rev B is 115 cm². By `mfg/cost_estimate.py`'s scaling this is about $16 more for five boards, $22 with duty (computed; no quote asked).

**The vertical jacks.** REF IN, REF OUT and DC IN stand up where they lay flat, because the tongue is in front of them. They stand past x 157 mm, some 80 mm beyond the FMC's front edge, so nothing of the ZCU102, ZC706 or ZedBoard is above or beside them (from the FMC outline, not tried on a carrier). REF IN and REF OUT use the old jacks' holes. A right-angle plug fits DC IN; try a real jack on a 1:1 print first.

**The alternatives.**
- *No growth: the top edge at x 60 to 84, y 26 to 36, or the back.* The back has room for the small parts. There is none for two vertical jacks 16 mm apart and three jacks at 5.8 GHz. Jacks on the long edge would point into a neighbouring card, and a vertical through-hole jack is poor at 5.8 GHz.
- *A shorter tongue.* 30 mm was the first plan. Placing and routing the parts for real took 45 mm.

**Things moved for it.** C351, the 47 uF against ringing at the DC jack, stands on the tongue's back, some 50 mm from C350: the first free place for a part of 9.5 x 7 mm. Its own 0.3 ohm does the damping and swamps the track.

**The FPGA's second clock** runs 191.7 mm to GBTCLK0 on In2 as one coupled pair without a via between its ends. Its legs change names at C1524 and C1525, because the buffer's order is the mirror of the connector's. The FPGA sees 250 MHz inverted: 2 ns, the same at every start.

## Decisions Jason can reverse

**2026-12-29, Jason: "Go with rev C."** Rev C is the revision that is built; rev B stays frozen and is not ordered. The table stands as it was built.

Made while he was away (Prompt 134 of 11:26). Each can be turned round; the last column says what that costs.

| decision | why | the other way |
|---|---|---|
| The pair to GBTCLK0 runs on In2, not In5 | both layers have a way without a via between the ends; the router's shorter one is on In2 | a new route |
| Its two legs change names at C1524 and C1525, so the carrier sees 250 MHz inverted | no crossing, so no four more vias; 2 ns, the same at every start | four vias in a 191 mm pair |
| SI_P and SI_N change names at the buffer's input | the oscillator's pins stand mirrored to the buffer's, and a crossing would cost four vias. Every clock of the board comes out of that buffer, so no edge moves against another | four vias in a 3 mm pair |
| The two outputs of the flip-flops U1530, U1540 and U1550 change names, and U1540 and U1550 take their data on D- | the outputs then leave in the order in which the buffers take them, so short pairs do not cross. The retimed CLK and PPS keep their sense; the 125 MHz starts in either phase anyway | a crossing with vias in each of three pairs |
| A pair of the station clock is judged by the skew at each receiver, 30 ps at most, not by rev B's 0.10 mm between the legs | the pairs are 1 to 25 mm long and one feeds three chips. The skew is constant, and 30 ps is a fifth of the fastest edge there. `tools/pair_check.py` prints each one | rev B's rule, with longer legs and more vias |
| Seven slow lines (chip selects, MISO_M, CMP_EN) are laid again | rev B's tracks closed the way for new nets. None is in the fast path | another place for the new parts |
| The ring for the can is openings in the mask over the ground that is there, in pieces, not a closed band | a closed band would push parts and lines off the tongue. The can is soldered by hand at those places, and needs a notch where a track crosses | a longer tongue |
| A 0.25 mm via of the 12 V path may warm by 12 °C, not 10 (`tools/rail_drop.py`) | rev C draws 1.31 A at 12 V by typical figures, which is 11.4 °C by the same formula (1.25 A and 10.1 °C before every load was counted). It flows only from the DC jack: the FMC may give 1 A | a second via at five places, and a tool that shares the current between them |
| The small logic at the end of the tongue hangs on 0.5 ohm of 3V3_D track | it draws 0.35 mA in all, so 0.2 mV. Everything there that draws current has its own supply | a pour on a layer that is full |
| Y1510 is the Si549 that distributors stock, 549BACB001937ACG (C17333112), since 2026-12-28; before that one made to order | it can be bought now, and it is ECP5-white-rabbit's part too. It wakes at 125 MHz at an address that no public page gives, so the program looks for it and sets 250 MHz each time its supply comes up (`station_clock` in `gateware/bringup/sw/clfmc.py`). Until then the FPGA's second clock runs at 125 MHz: **the timing gateware has to do the same before it uses that clock** (not written) | a made-to-order 549BACC......ACG: 250 MHz from the start, some weeks and a part number from Skyworks. Same pads, nothing else to change |
| The two small expanders stand away from the clock parts, and the transmit reference's three multiplexers about 13 mm south of where they were first wanted | over the transmit bus their lines could not cross | a new placement and route |
| Two ground stitching vias beside R611 are gone | its two pads need a way out each | R611 elsewhere |
| The net REF_RX of rev B is laid again | its old track enclosed R611's pad, which now joins the new multiplexer U1607. It is a synthesizer's reference, not in the QPV fast path | R611 or U1607 placed elsewhere, and a new route |
| In1 is cut away under eight pads of the transmit/receive switch's parts (C1616, C1617 and C1618 at both ends, R1720 and R1721 at the line's end), since 2026-12-28 | in the 3D solve ANT returned 13.5 dB with the ground whole, short of the 15 dB gate; with the cuts it returns 21.4 dB or better over 4.9 to 6.0 GHz. No track moved (`sim/field/TR_SWITCH.md`) | the ground whole again: take `TR_LINES` out of `gen/netclass.py`; the link would lose about 0.1 dB |
| C860, C861, C870 and C871 hold 0.5 pF (GJM1555C1HR50WB01D, C76912), since 2026-12-29; on rev B they are empty places | without them a step at the comparators goes 19 to 29 % too far, and on the 5 x 5 grid the return from a two-step move passes the far side's threshold; they also let 1.6 dB more noise through. With 0.5 pF: 10 to 17 %, 63 degrees of phase margin instead of 48, and 0.1 ns more in the turnaround. Not more than 0.5 pF: 1 pF leaves the amplifier 2.6 dB from oscillating (computed, `docs/DESIGN_NOTES.md` 19.20). No copper changed | leave the four out: `dnp=True` in `gen/blocks2.py` |
| C810, C830 and C760, at the cold ends of three amplifiers' chokes, hold 1 nF (0402B102K500NT, C1523) instead of 10 pF, since 2026-12-29; rev B has 10 pF | with 10 pF the receiver's two amplifiers could oscillate near 800 MHz through the supply they share, with some antennas and at some temperatures; with 1 nF they cannot with any (computed, `docs/DESIGN_NOTES.md` 19.21). No copper changed | 10 pF again in `ln_block`, `gen/blocks2.py`; the gate "the receive pair stable" will then fail |
| C1350 and C1300, the blocks at the antenna jacks, are 1.5 pF (GJM1555C1H1R5WB01D, C76901) and L811, the first amplifier's input coil, 2.7 nH (LQW15AN2N7G80D, C412269), since 2026-12-29; rev B has 100 pF and 18 nH | the stretch from each jack to its amplifier returned a tenth of the wave, which goes up the antenna's cable and comes back as a copy of every message. The three values match it: 11 dB of return loss become 22 at RX, 9 become 13 at TX, with 0.5 dB less loss at each (computed, `docs/DESIGN_NOTES.md` 19.23). No copper changed | 100 pF and 18 nH again in `gen/blocks2.py` (`JACKB`, `l_in`); the gate "each stretch of the chains" will then fail |
| The oscillator Y1510's solder mask opens exactly at its pads, as on the whole board; its sheet wants 0.06 mm more all round (seen 2026-12-31) | the pads are large (1.95 x 1.55 and 0.75 x 1.80 mm), so they solder either way, and foreign copper lies only 0.10 to 0.125 mm from five of them (GND vias, SI_SDA, 3V3_ST, 3V3_SI): a wider opening would leave 0.04 to 0.065 mm of mask over it | an opening 0.06 mm wider, with those vias and tracks moved away: a change of the layout |
| CAL_ON and the Si549's bus stay undriven until the program has read "rev C" | on a rev B card a comparator drives those pins | none sensible: two outputs could fight |
| **After GPT-6.3 Astra's review (2026-12-31)**, by `tools/revc_astra_round.py` on the finished copper: six capacitors more (C517, C518, C537, C538 at pins 28 and 32 of the two synthesizers, C1244, C1245 at the slow ADC), R420 from SPI_CS_STROBE to ground, the slow ADC's digital supply on 3V3_A, a wider way for the two mast feeds, a 0.4 mm via at the DC jack's eFuse, one via of TONE_RX away from the jack's foot; values round the two converters, the jack's "I am good", the starts of three regulators and the currents of three eFuses | each finding and what was done: `design-reviews/README.md`, `docs/DESIGN_NOTES.md` 19.29. Nothing in the fast path moved | the board as reviewed is commit 5ee6fe9 |
