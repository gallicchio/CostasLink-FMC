# Two-way time transfer with a pair of modules

Jason, 2026-12-17 (Prompt 110): "Using a pair of these boards, come up with a scheme to do 2 way time transfer over
the 5.8 GHz link. If i put a 10 MHz and 1pps into one side, how accurate will these be on the other side? What sets
that limit? How much and how fast can the link conditions change while maintaining accuracy levels degraded by known
amounts? Are there any smaller tweaks to the board that would make this application much better?" And: "Treat the
10 MHz and 1pps as just one example. If a pair of these board across the room on different FPGAs is better at other
time transfer tasks, talk about those too." Then (Prompt 111): "Mark these as possible improvements for the next
revision. Because the revA board that plugs into the PYNQ has the transmit/receive switch and its REF OUT is able to
carry the recovered VCXO, how much better is the revA board at these synchronization tasks? Did we do any tests?
What would be a good measurement to set up? Should I use my GPSDO comparison board?" Sections 10, 12 and 13.
And (Prompt 113): "What is state of the art for wireless time transfer like this... wireless White Rabbit?" Section
14 compares the pair with the best published results, products and open projects.

Nothing here is measured. The simulations run on the board's own chains as laid (`sim/twtt/`). Numbers marked
**est.** come from typical parts, not from this board, and are for the bench to replace. This document extends
`SYNCHRONIZATION.md`, which planned the same layers before any of this was simulated and estimated 100 to 200 ps
for the fine layer. Where the two differ, this one is newer. For position verification, 10 ps between two verifiers
is 1.5 mm.

## 1. The answers

**The scheme.** Station A takes the reference: 10 MHz into REF IN and 1 pps into IN2. Station B follows it.
- **Frequency comes from the carrier.** B's carrier loop locks B's VCXO to A's carrier, and B's FPGA runs on that
  VCXO.
- **Time comes from marks sent both ways.** Each station sends marks: one message each, a 20 ns step on I. Each
  station time-stamps the other's marks in its FPGA, and the two-way difference gives B's offset every
  millisecond.
- **B steers its own timescale.** B shifts its time stamps, its 1 pps and its 10 MHz by that offset.

The board needs no change for any of this; it is gateware, settings and, for the best results, two external parts
(section 2).

**What B's 1 pps and 10 MHz come out as** (est.: the simulations, with typical parts where this board has no
figure):

| | across a room, one antenna each, both directions on one carrier in turn (TDD), calibrated side by side | the link as built: two antennas each, carriers 500 MHz apart (FDD) |
|---|---|---|
| frequency | A's, exactly on average: B's clock is phase-locked to A's carrier, so it never drifts or slips while the link holds | the same |
| B's clock's noise against A's | 0.1 to 0.4 ps rms from the carrier loop (1 Hz to 3 kHz), 0.2 to 0.9 ps from steering | the same |
| the time offset, B's FPGA clock against A's | **5 to 15 ps**: calibration, and temperature at about 1 to 3 ps/°C a module | **add reflections**: 5 to 15 ps with dishes indoors, 50 to 200 ps with horns, up to about 200 ps outdoors over the ground |
| B's physical 1 pps and 10 MHz edges | add B's output drivers: about 5 to 10 ps/°C unless an output is cabled back into an input and measured | the same |
| a single edge's jitter at B's output | 5 to 10 ps rms (the FPGA's clocking and the drivers); placed in steps of 12 to 18 ps on a Zynq-7000, a few ps on a Zynq UltraScale+ | the same |

**What sets the limit.** Noise does not: averaged over a second, it is well under a picosecond. The limit is
whatever delays the two directions differently, which the exchange cannot see:
1. **Reflections.** These matter when the two directions use different antennas or different carriers, as the link
   is built.
2. **Temperature.** Each module's transmit path and receive path drift differently.
3. **B's output drivers.** These count only when the answer has to leave on a cable.

**How fast the link can change** (section 6):
- **Anything the two directions share is followed.** Air, sway and vibration: with a 20 Hz steering loop, 1 cm
  of mast sway at 0.5 Hz leaves 0.7 ps rms.
- **Faster changes are still measured.** The exchange sees them every millisecond, so they can be removed from
  time stamps afterwards.
- **Dropouts under about 10 ms cost nothing.** A 1 s dropout costs about 1 ns while B coasts on its VCXO, and is
  recovered within milliseconds of re-locking.
- **One-sided changes pass straight through, halved.** These are temperature, reflections and antennas moving
  apart.

**Tweaks.** None is needed, and none is advised before this order. Section 10 lists the possible improvements for
the next revision. The large improvements are in how the pair is used:
- **One antenna per station, both directions on one carrier in turn.** Reflections in the air
  then cancel (sections 2 and 4). An echo on the antenna's own cable does not quite: about 1 ps on the carrier, constant, so
  calibrate with the antennas on (section 2.5).
- **A square-wave 10 MHz, or a sine near +10 dBm, into REF IN** (rev C; on rev B +13 dBm). On rev B a +7 dBm sine adds about 5° rms of phase noise
  to the carrier (est.), on rev C about 3°, and +10 dBm about 2.2°. That is a link problem, not only a timing one: from phase noise alone, about 2 % of the
  3 x 3 grid's messages at I = 2, and 11 % of the 5 x 5 grid's at I = 3, would land outside their windows
  (section 5).
- **Outputs that matter cabled back into an input.**
- **Temperature corrected** from the three NTCs already on the board.

**Better jobs for a pair across a room than regenerating 10 MHz and 1 pps** (section 9):
- **One timescale in two FPGAs.** The 7 inputs on each module become one distributed time tagger, 5 to 15 ps
  between the stations.
- **A clock comparator.** It compares two references to about 0.1 ps at 1 s, and to a few ps over hours.
- **Frequency distribution.** It needs no calibration.
- **Path monitoring.** It measures to a fraction of a millimetre.

The less a task needs B's output drivers and FDD's two carriers, the better the pair does it.

## 2. The scheme

### 2.1 Settings

| | station A (reference) | station B (follower) |
|---|---|---|
| REF IN | the 10 MHz: a CMOS square from 50 ohm, or a sine near +10 dBm (section 5; rev B: +13) | nothing, or its own FPGA's forwarded clock (2.4) |
| REF_SEL (transmit reference) | REF IN, with the synthesizer's reference doubler on: 20 MHz at its detector, N 290, charge pump 3.2 mA, the same 80 kHz loop as on the TCXO. The phase noise is the same as without the doubler; the detector's spur is 12 dB lower (section 5) | the TCXO, or REF IN (2.4) |
| CLK_SEL (the FPGA's clock) | the transmit reference: A's FPGA runs on the 10 MHz (the least an MMCM takes) | the VCXO: B's FPGA runs on A's frequency, recovered |
| IN2 | the 1 pps, time-stamped every second | its own 1 pps looped back from OUT0 (2.5), if B's 1 pps matters |
| OUT jacks | | OUT0 the 1 pps, OUT1 the 10 MHz, both from the steered timescale |

The receive synthesizers stay on their VCXOs as built. A's carrier is 290 times its doubled 10 MHz, and B's receiver
multiplies its 25 MHz VCXO by 232. So B's VCXO runs at exactly 2.5 times A's reference. Both synthesizers are in
integer mode, so the ratio is exact and there is nothing to count.

### 2.2 Marks, time stamps, the exchange

- **A mark** is one message: the idle to +1 step on I, held 20 ns, and back. The I window comparator between the
  idle and +1 fires on the way out and on the way back. The FPGA time-stamps both edges with a carry-chain TDC, and
  the mark's time is their mean, its centre. The centre does not move when the threshold is off the step's middle,
  to first order (section 3). That removes the walk that rev A measured on one edge: 1 ns for each halving of the
  level (`SYNCHRONIZATION.md` section 3).
- **Marks are sent from the FPGA's clock at known times.** At 1e5 a second each way they take 0.2 % of the link.
  They can share the link with other messages, and the carrier loop is undisturbed: the marks move only I, so the
  mean stays on +I.
- **Every millisecond, each station has the other's marks' times in its own timescale.** The stamps travel over the
  link itself, or over Ethernet, and B computes its offset as ((t2 - t1) - (t4 - t3))/2 and the path delay as
  ((t2 - t1) + (t4 - t3))/2.
- **B steers its timescale** with an integrating loop (20 Hz is a good choice, section 6), by moving its MMCM's
  phase. A jump of more than 6 sigma (a carrier cycle slip, a re-lock) is applied at once.

### 2.3 FDD or TDD

The link is built for **FDD**. Each module has a TX jack and an RX jack, normally to two antennas, and the two
directions run at once on carriers 500 MHz apart. Two-way transfer cancels only what both directions share, and
reflections are shared only on **the same antenna at the same frequency** (reciprocity). So for time transfer, run
**TDD**:
- **One antenna per station.** The TX and RX jacks join at an SPDT T/R switch (absorptive, 5 to 6 GHz, TTL
  control, 40 dB or more isolation), switched from a spare OUT jack.
- **One carrier both ways.** Program B's transmit synthesizer and A's receive synthesizer to A's carrier.
- **Take turns, in short slots.** Order them A, B, B, A, so a steady change cancels. The channel changes slowly: a
  person walking changes it over about 25 ms (λ/2 at 1 m/s). The slots' length is set by the carrier loops instead,
  which now see their carrier only half the time. Slots of 10 to 20 µs give a frame rate of 12 to 25 kHz, four to
  eight times the loops' 3.1 kHz. Each slot also needs a guard for the flight time: 27 ns across a room, 3.3 µs
  over 1 km. Over long links, narrow the carrier loops instead.
- **The listening station silences its transmitter in a microsecond.** It drives its baseband to zero (I and Q both
  0, the carrier suppressed to the trimmed LO leak) and sets its transmit attenuator (PE43711) to 31.75 dB.
  **Corrected 2026-12-26: the attenuator cannot follow the slots on this board** while the carrier loop runs: they share one serial bus,
  and its select address changes over I2C in some 70 µs. The zero baseband and the switch have to do it alone; what that costs is in
  [`TIME_TRANSFER_OPTIONS.md`](TIME_TRANSFER_OPTIONS.md), section 2.
  **TX_ENABLE stays high.** On rev B taking it low also holds every OUT jack low (TX_INH reaches the LMG1025s'
  IN-), and B's 10 MHz and 1 pps would stop. Rev C has separate enables for the outputs (OUT_EN, and one each for OUT4 and OUT5).
- **Each carrier loop holds while its own station transmits.** The VCXO coasts for 20 µs, which costs well under
  0.1 ps (section 6's coasting).
- A circulator instead of the switch needs no control. But it lets about 20 dB less than the switch through from the
  transmitter, which leaves a static error of the order of a picosecond that moves with temperature.

TDD halves each direction's mark rate. That costs a factor of √2 in noise, which is negligible here. A slot of 20
µs still carries a hundred marks.

### 2.4 B's transmitter on A's frequency (optional)

B's transmitter can stay on its TCXO: the marks' timing comes from B's FPGA, not from its carrier. To put B's carrier
on A's frequency as well, the FPGA forwards the VCXO clock out of an OUT jack (an ODDR, no MMCM), and a cable takes it
to B's REF IN (REF_SEL high). This is needed to:
- relay the frequency onward to a third station;
- measure the two-way carrier phase.

B's carrier then has 1.9° rms of phase noise instead of the TCXO's 0.9° (section 5). The recovered VCXO cannot
reach REF OUT on this board (section 10).

### 2.5 Calibration, once a pair

- **Put the two stations side by side on one reference.** The 10 MHz goes to both REF INs from one splitter, the
  1 pps to both IN2s. Measure the splitter's cables with a scope.
- **Join the two antenna ports** (the T/R switches' common ports) by a cable and an attenuator.
- **Then calibrate once more with the antennas and their own cables on.** An echo to and fro on the antenna's cable meets the
  power amplifier when the station sends and the receiver when it listens, so it is not the same both ways. With 0.3 m
  of cable (the echo 26 dB down: 14 dB of return loss at the antenna (the lab's grids measure 12 to 16), and 10 dB at the card; as laid the card returns 7 to 14 dB, `sim/concept/cable_echo.json`) it moves the
  marks by 22 ps rms and the carrier's phase by about 1 ps rms (simulated, `sim/twtt/revc/audit.py`). It stays constant while cable and
  antenna stay. A calibration with a cable in place of the antennas misses it.
- **Run the exchange.** The offset it reports should be zero. What it does report is the pair's constant, the
  difference of the two stations' (transmit less receive) delays, and it is subtracted in the field.
- **Do it at two or three temperatures,** with a heat gun or a chamber, reading the NTCs at the PA, the demodulator
  and the oscillators. That gives each module's temperature coefficient (section 7).
- **The two FPGAs may differ** (a ZCU102 and a ZedBoard). Their TDCs and I/O delays differ, so the constant
  belongs to the pair of carriers too.

## 3. A mark's timing (`sim/twtt/edge_timing.py`)

![A mark at the comparator; walk; noise](images/twtt_edges.svg)

| | result |
|---|---|
| a mark's centre | 14.4 ns after the edge reaches the far modulator (the rising edge at 4.4 ns, as the README's decision time) |
| threshold off the step's middle by 0.1 step | each edge moves 115 ps; the centre 1.1 ps (second order: 5.1 ps at 0.2) |
| the received level 0.5 dB off and the threshold not moved | each edge 100 ps; the centre 0.9 ps. The gateware scales the threshold with the ADC's measured idle and step, between two trip points found by sweeping that comparator's own DAC (`docs/BRINGUP.md` section 2). The ADC alone cannot place it: the legs' common level differs by about 21 mV from board to board (simulated, 2026-12-28). Within 0.03 step of the middle, the centre is within 0.1 ps |
| noise, one mark's centre, at the idle's S/N in 200 MHz | 33 ps rms at 30 dB, 14 at 38 (across the lab), 6.4 at 45, 3.5 at 50. (Either grid's floor is 25 dB at the idle, `sim/concept/NOTES.md`; this row had 30.) **Through rev C's T/R switches and their four cables**, which take 3 dB, the lab's 38 dB are 35 and a mark is 19 ps (simulated). At 20 dB the falling edge breaks up (234 ps) |
| a small bias at low S/N | +0.7 ps at 30 dB, +1.1 at 25: keep the two directions' S/N alike, or correct from the table |
| the comparator's own delay against overdrive (not simulated) | the TLV3801's sheet gives 5 ps of dispersion. It delays both edges alike, so the centre does not cancel it; with the level held it is a constant. Rev A's slower comparator measured 1 ns per halving of the level (section 12) |
| the carrier | the centre's delay changes 150 ps across 5.0 to 6.0 GHz; 5.8 GHz is 37 ps later than 5.3 (`sim/twtt/edge_timing.py` run again 2026-12-29; on the older chains 200 and 54). In FDD that is part of the pair's constant; in TDD it cancels |
| a time stamp's own spread | **4.6 to 5.4 ps rms on a Zynq UltraScale+, measured** on a bare ZCU102, 2026-12-26 (`gateware/timing/nocard/BOARD_TEST.md`); 12 on a Zynq-7000 (ZC706, ZedBoard), est.: carry-chain TDCs after code-density calibration |
| precision, 1e5 marks a second each way | at 38 dB: 0.05 ps in 1 s, 1.5 ps in 1 ms; through rev C's switches (35 dB) 0.06 and 1.9 |

The TDC's nonlinearity needs care. B's clock is locked to A's, so a mark arrives at the same phase of the TDC's
clock every time and its error never averages out. The launch times are therefore dithered over the TDC's clock
period, from the OSERDES's 1 ns steps, an ODELAY or an MMCM phase step, and the TDC is calibrated by code density
against an unrelated clock.

**The Earth turns while a mark flies.** The trip eastward is a little longer than the trip westward, and no exchange can cancel
that: the clocks' offset is wrong by ωRd/c² = 5.2 ps for each kilometre of east-west distance at the equator, 3.7 at 45° of
latitude (Sagnac's effect; with ω 7.292e-5 rad/s and R 6378 km). It is a constant that the two stations' coordinates give, so the software
subtracts it. North-south distance costs nothing.

## 4. Reflections (`sim/twtt/multipath.py`)

![Reflections outdoors, across a room, and a person crossing](images/twtt_multipath.svg)

Each direction's copies are found by the image method: the ground, or a room's walls, floor and ceiling, once and
twice. Each copy is weighted by both antennas' patterns. Each direction then goes through the board's chain, with
the carrier loop locked to the sum and the level loop normalising it. The clock offset's error is half the
difference of the two directions.

| geometry | FDD, two antennas (as built) | TDD, one antenna each |
|---|---|---|
| across a room, 8 m, 15 dBi horns, 200 random rooms | marks: 65 ps median, 171 at the 90th percentile; carrier phase: 2.3 and 5.9 | 0 |
| the same with 24 dBi dishes | marks: 5.5 and 14; carrier phase: 0.6 and 1.5 | 0 |
| outdoors over the ground, dishes 10 m high, 0.3 to 1.5 km | marks: 84 ps median, 202 at worst; carrier phase: 3.8 and 8.2 | 0 |
| a person crossing the 8 m link (horns) | marks: ±55 ps as they cross, ±1.3 ps averaged over 1 s; carrier phase ±4 | 0 |

Measured on the carrier's phase instead of the marks, the error is 10 to 30 times smaller. A copy of relative
amplitude a and extra delay τ moves the marks' edges by about a·τ, but the carrier's phase by at most a radians: a
times 27 ps at 5.8 GHz. A room's reflections arrive nanoseconds late, so the carrier's phase wins. A carrier-phase exchange needs B's carrier coherent with B's clock (2.4) and A's FPGA
to compare its VCXO with its reference, so it is the second step. TDD with one antenna is simpler and better: it
removes the reflections in the air whatever the method. **The table's zeros are for those.** The echo on the antenna's own cable is
not in this simulation; it leaves about 1 ps on the carrier and 22 ps on the marks with 0.3 m of cable, constant (section 2.5).

## 5. The reference and the carrier (`sim/twtt/ref_noise.py`)

![A's carrier's phase noise by reference, and what B's demodulator sees](images/twtt_ref_noise.svg)

**The figures of this section are rev B's. Rev C gives the comparator the jack's whole voltage: the same jitter at 6 dB less, so its +7 dBm is the row "+13 dBm" here, and +10 dBm gives about 4.9 ps, 2.2° at the carrier and 2.4° at the far demodulator (scaled from this table). +13 dBm itself
reaches -1.4 V, under the -1.0 V that the comparator is specified to: do not use it on rev C without 3 dB before the jack.**

REF IN squares its input with a TLV3801 at half the jack's voltage (rev B). On a 10 MHz sine the slope at the crossing is
slow, so the comparator's input noise becomes jitter: 13.6 ps rms per edge at +7 dBm. The TLV3801's sheet gives no
input noise; 0.3 mV is taken (est.). The transmit synthesizer's 80 kHz loop multiplies that jitter to the carrier,
and B's 3.1 kHz carrier loop cannot follow it.

| the transmit synthesizer's reference | the squarer's jitter | the carrier, 100 Hz to 20 MHz | the far demodulator, after its carrier loop | the far station's clock against the reference, 1 Hz to 3 kHz |
|---|---|---|---|---|
| the TCXO (as built, no REF IN) | | 0.9° rms | 1.2° | 0.12 ps |
| GPSDO sine, +7 dBm | 13.6 ps | 5.8° | 6.0° | 0.42 ps |
| GPSDO sine, +13 dBm | 6.9 ps | 3.0° | 3.2° | 0.24 ps |
| 10 MHz CMOS square from 50 ohm | 0.7 ps | 2.1° | 2.2° | 0.12 ps |
| B's VCXO forwarded by its FPGA into its own REF IN (2.4) | 3.0 ps | 1.9° | 1.5° | 0.13 ps |

- **For time transfer this does not matter.** B's recovered clock follows A's reference to within 0.1 to 0.4 ps
  rms.
- **For the link it does.** The grid is centred on the idle, one step out on I. A phase error φ moves a message at
  I = k by k·φ in Q, against windows ±0.5 step wide. From phase noise alone (est.; Gaussian):

  | the far demodulator's phase noise | 3 x 3, the three messages at I = 2 | 5 x 5, the five at I = 3 |
  |---|---|---|
  | 1.2° (the TCXO) | none | 1e-16 |
  | 2.3° (a 10 MHz square) | 2e-10 | 2e-5 |
  | 3.2° (a +13 dBm sine) | 9e-6 | 0.3 % |
  | 4.6° (+7 dBm, charge pump 0.6 to 1 mA) | 0.2 % | 4 % |
  | 6.0° (+7 dBm, as planned) | 1.7 % | 11 % |

- **The range is wide.** If the comparator's noise is 0.15 or 0.6 mV instead of 0.3, the 6° becomes 3° or 12°.
- **The charge pump helps a little.** Lowering the transmit synthesizer's charge pump from 3.2 mA to 0.6 to 1 mA
  narrows its loop from 81 to 25 to 32 kHz. On a +7 dBm sine that gives 4.6° instead of 6.0°, at 34 to 40° of phase
  margin. Below that the VCO's own noise takes over.
- **So drive REF IN with a square wave, or a sine near +10 dBm (rev B: +13 dBm),** whenever the link carries messages, and the 5 x
  5 grid only from a square wave. The README asks for +7 to +10 dBm.

None of the oscillators' phase noise had been modelled before (the README's lock section says so). These figures
use typical parts (est.) and the MAX2871's own sheet. The detector's spur at 20 MHz passes the loop filter 3.9 dB
less attenuated than at 25 MHz, and at 10 MHz 15.9 dB less, which is one more reason to use the doubler.

## 6. Steering B, and how fast the link can change (`sim/twtt/servo.py`)

![What B's steering follows, its noise, four disturbances](images/twtt_servo.svg)

The model:
- **B's raw clock** is its VCXO: A's frequency, delayed by the one-way path, with 0.2 ps rms of its own noise.
- **Every millisecond** the exchange measures B's offset, plus half of whatever differs between the directions, plus
  the marks' noise (section 3).
- **B steers** with an integrating loop.
- **During a dropout B coasts** on its VCXO with its control held. Its frequency drifts 1.7e-9 a second (est.: 1
  ppm/°C at 0.1 °C/min), plus a random walk. When the link returns, B re-locks to the carrier cycle nearest where it
  coasted to.

| a change | how much, how fast | what it leaves in B's clock (20 Hz steering, 38 dB) | seen by the exchange? |
|---|---|---|---|
| none | | 0.37 ps rms | |
| the path, both ways: air, sway, vibration | any amount; 300 ps of humidity over 10 min | 0.37 ps rms | yes |
| | 1 cm of sway at 0.5 Hz (33 ps) | 0.69 ps rms | yes |
| | 10 ps at 1, 5, 20 Hz | 0.35, 1.7, 5.2 ps rms (100 Hz steering: 0.07, 0.35, 1.4 with 0.8 ps of noise) | yes: every ms, so time stamps can be corrected afterwards |
| the level | S/N down to 25 dB for 20 s | 0.72 ps rms; under about 20 dB the marks break up | yes |
| | the threshold more than 0.03 step from the middle | the centre's walk, 0.1 ps at 0.03 step, 1.1 at 0.1 | from the ADC's levels |
| the link lost | 10 ms | nothing measurable | yes: flagged |
| | 1 s | up to 0.8 to 1.4 ns while coasting (est.), gone within ms of re-lock | yes: flagged |
| a carrier cycle slip | | 172 ps (a carrier cycle) for one update, then removed | yes |
| B's module warming 10 °C (2 ps/°C, est.) | any rate | -10 ps by the end, uncorrected | **no**: only from the NTCs and the calibration's coefficient |
| reflections changing (a person crossing; FDD, horns) | | ±53 ps at the moment, ±1.3 ps averaged over 1 s | **no** (FDD); 0 in TDD with one antenna |
| one station's TX and RX antennas moving apart | 1 mm | 1.7 ps | **no**; 0 with one antenna |

**The noise against the steering bandwidth** is 0.2 to 0.3 ps at 0.5 to 5 Hz and 0.8 ps at 100 Hz, at 38 dB. At 25
dB it is 0.3 to 2.9 ps. Twenty hertz follows anything a mast or a building does. Something faster is recorded
rather than followed.

## 7. Temperature, and what else the exchange cannot see (est.)

Each module's transmit delay and receive delay drift apart with temperature. The offset moves by half the difference
between the two stations' drifts. No part of this board specifies delay against temperature except the comparator.
Every line below is an estimate, to be measured at calibration (2.5).

| part of the path | path | delay | against temperature (est.) |
|---|---|---|---|
| the FPGA's serializer and LVDS output | TX | ~2 ns | 1 to 3 ps/°C (CMOS, about 0.1 %/°C) |
| the FPGA's LVDS input and the route to its TDC | RX | ~1 to 2 ns | 1 to 3 ps/°C |
| the drive network, the modulator's baseband | TX | ~0.3 ns | < 0.1 ps/°C |
| the modulator, driver, PA, launch | TX | ~1 ns | 0.2 to 0.5 ps/°C |
| the LNA, attenuator, demodulator | RX | ~1 ns | 0.2 to 0.5 ps/°C |
| the demodulator's baseband and the arms (336 MHz of noise bandwidth together) | RX | ~0.9 ns | 0.3 to 1 ps/°C (bandwidth about -0.1 %/°C) |
| the TLV3801 | RX | 0.225 ns | ±0.2 ps/°C (its sheet) |
| the board's copper | both | 1.8 ns | < 0.1 ps/°C |
| **one module, transmit less receive** | | | **about 1 to 3 ps/°C**: the FPGA's input and output buffers partly cancel |
| B's output: the FPGA's LVCMOS, the SN74AXC1T45, the LMG1025 | out | ~6 ns | **about 5 to 10 ps/°C** |
| the station's cables, TX and RX separately (FDD) | both | ns | 0.1 ps/°C differential if run together |

- **In a lab held to ±1 °C** this is a few ps.
- **On a roof** it is tens of ps a day, unless corrected from the NTCs at the PA, the demodulator and the
  oscillators.
- **B's output drivers are the largest term,** and the easiest to remove: cable OUT0 (the 1 pps) back into IN2 and
  time-stamp it. The input's path is the comparator (±0.2 ps/°C) and the FPGA's input, so the change in the sum is
  mostly the output's.
- **The self-test path (LOOP_SEL) measures a module's transmit plus receive delay.** It shows whether a module's
  delays are moving, but not the difference that matters, so it flags drift rather than removing it.

## 8. 10 MHz and 1 pps at B: the example in full

**B's 10 MHz.**
- **How it is made.** B's FPGA makes it from the 25 MHz VCXO with an MMCM (1 GHz inside, divided by 100). It
  leaves on OUT1 through the SN74AXC1T45 and LMG1025, at about 4.8 V into 50 ohm, so a 6 dB pad suits most
  instruments' reference inputs.
- **Its frequency is A's,** with no long-term difference: B's VCXO is phase-locked to A's carrier, and that carrier
  is A's 10 MHz times 580. Over a day the difference is the drift of the delays, tens of ps, about 1e-15.
- **Its jitter is the FPGA's** (MMCM and output, 5 to 10 ps rms broadband, est.). It is fine as an instrument's
  reference. For a low-noise synthesis reference, the VCXO's own 25 MHz forwarded without an MMCM is cleaner.

**B's 1 pps.**
- **Its edge** is placed on the steered timescale. On a Zynq-7000 it moves in the MMCM's phase steps, 1/56 of its
  VCO's period: 12 to 18 ps. A Zynq UltraScale+ adds an ODELAY's few-ps taps.
- **Against A's 1 pps** (as A's IN2 saw it), after calibration and with OUT0 looped into IN2:
  - **10 to 20 ps** across a room in TDD with one antenna each, at lab temperature;
  - **add reflections** in FDD (section 4);
  - **add the temperature terms** outdoors (section 7).
- **The reference's 1 pps itself.** A's GPSDO's 1 pps is related to its 10 MHz by the GPSDO. The pair transfers
  whatever A's FPGA time-stamps at IN2. A's 1 pps time stamps are averaged over many seconds against its 10 MHz
  clock, so their own 6 to 12 ps spread drops out.

## 9. Other time-transfer jobs, two modules across a room on two FPGAs

| job | what it needs | how well (est.) | why it suits the pair |
|---|---|---|---|
| **one timescale in two FPGAs** (a wireless White Rabbit) | 2.1 to 2.3; nothing leaves on a cable | 5 to 15 ps between the two FPGAs' time stamps; under 1 ps of noise | no output drivers in the path; the exchange is the time stamps' own |
| **a distributed time tagger** | the same, with detectors on the 7 inputs of each module | coincidences across the room to a time stamp's own 6 to 12 ps rms a hit, plus the timescale's 5 to 15 | the inputs were built for photon detectors; it is position verification's own measurement |
| **a clock comparator**: two references, each in its own REF IN and IN2 | both stations on their own references (CLK_SEL to REF IN at both), the exchange running | 0.1 ps at 1 s (an Allan deviation of about 2e-13), a few ps over hours in a lab (5e-16 at 1 h); limited by the modules' temperature | no steering and no outputs: the offset is the measurement. GPS common view gives ns |
| **frequency only** | B's carrier loop, nothing else | B's clock on A's frequency to 0.1 to 0.4 ps rms, no calibration, reflections averaging out | the carrier does it alone |
| **the path itself** | the exchange's path delay | changes of 0.1 ps (0.03 mm) in a second; over 1 km, the air's refractivity to 0.03 N-units. Over hours, the modules' temperature (a few ps/°C) unless corrected | the same exchange, read for the sum instead of the difference |
| **outputs at agreed times** (Pockels cells at both stations) | the common timescale and an OUT jack | as B's 1 pps: the edge steps and the drivers' drift, 10 to 20 ps with loopback | the outputs are the board's trigger channel |

**Across a room the pair does best at the first three jobs.** None of them needs B's output drivers, and in TDD
with one antenna each, nothing in the room enters. Regenerating 10 MHz and 1 pps works too, but it adds the one
part of the path the exchange cannot measure, the output.

## 10. Possible improvements for the next revision

**None is needed for this order, and none is advised before it.**
- **Everything above runs on the board as routed.** What it needs is gateware, settings, a T/R switch per station,
  and cables.
- **The board already has what the gateware needs:**
  - the transmit attenuator, to silence a TDD slot without taking TX_ENABLE low (not slot by slot: corrected in section 2.3);
  - three NTCs on the telemetry ADC (PA, demodulator, oscillators);
  - the FPGA's clock selectable between the reference and the recovered VCXO.

Possible improvements for the next revision (Prompt 111), most useful first. They are also listed in
`design-reviews/EVALUATION.md`, "Left for the next revision".

| possible improvement | what it buys | today | from rev A |
|---|---|---|---|
| **REF OUT able to carry the recovered VCXO**: a second switch before U670, on one expander line (P16 or P17 of U1202 is spare) | a coherent transponder with one lead (REF OUT to REF IN), as rev A; a relay station's second module on it; SYSTEM.md's relay plan assumes it | the FPGA forwards the VCXO out of an OUT jack: one output spent, B's carrier 1.9° instead of 0.9° | rev A's REF OUT was the VCXO, measured at 1.63 V p-p into 50 ohm, 2.35 ns edges |
| **a T/R switch on the board**: TX OUT and RX IN to one ANT jack, on its own three jacks as on rev A, so a link that wants FDD cables past it | TDD with one antenna, where the reflections in the air cancel (section 4; not the echo on the antenna's own cable, section 2.5), with no part outside the module; one control line from the FPGA | an external SPDT switch per station, driven from an OUT jack | rev A's HMC536 switched in 30 ns but isolated only 25 dB. That does not matter in TDD while the transmitter is muted, but choose 40 dB or more, absorptive |
| **REF IN's comparator on the jack's full voltage**, or a low-noise limiter ahead of it | a +7 dBm sine adds 3° instead of 6° to the carrier | **done in rev C** (R650 0 ohm, R651 49.9 ohm); its sine is then +10 dBm at most | |
| the OUT jacks enabled apart from TX_INH (low priority; **done in rev C**) | a station could switch its modulator fully off and keep its outputs | a zero baseband mutes a TDD slot (section 2.3) | rev A's modulator disable (DSOP) pushed its reference 7 to 16 ppb each time it switched (BRINGUP_LOG 3.9i): mute with the attenuator, not the disable |

## 11. Open, for the bench

- **The comparator's input noise.** Measure the jitter of REF IN's squarer on a 10 MHz sine at +4, +7 and +10 dBm,
  against a square wave. That replaces section 5's 0.3 mV, and with it the grid's error estimates.
- **The oscillators' phase noise:** the VCXO, the TCXO, and the carrier on each reference.
- **The pair's constant and each module's temperature coefficient,** side by side (2.5).
- **The TDC's single-shot spread and nonlinearity** on a Zynq-7000. On a ZCU102 the spread is measured, 4.6 to 5.4 ps rms (section 3); how much of its error against a stepped clock is its own is open.
- **One pair in TDD across a room.** First with cables in place of the air, then with antennas and a person walking
  past. This checks section 4's zero, and with the antennas on it shows their cables' echo (section 2.5).

## 12. Rev A (CostasLink-PYNQ-Z2) at these tasks

**Rev A is not better at them.** Its two features, the T/R switch and REF OUT carrying the recovered VCXO, are
conveniences. On rev B they cost an external switch and an FPGA-forwarded clock on a cable; they do not change what
limits accuracy. What does limit it is rev A's slow decision path:
- **its arms are 94 MHz** where this board's are about 450 MHz;
- **its comparators** move their delay with the level;
- **its time stamps** are on a 1.25 ns sampler.

| | rev A, on a PYNQ-Z2 | rev B, on an FMC carrier |
|---|---|---|
| one antenna, TDD | **on the board**: the HMC536 block (SW TX, SW RX, ANT jacks), 30 ns, 25 dB measured either way (BRINGUP_LOG 4.54) | an external switch |
| the recovered VCXO on a jack | **REF OUT** (an MMCX): a coherent transponder with one lead to REF IN | an OUT jack, forwarded by the FPGA |
| the FPGA on the recovered clock | a lead from REF OUT to TRIG IN, then a Schmitt buffer and the PYNQ-Z2's 200 ohm to a clock-capable pin. TRIG IN is busy, and a tee is needed to transpond at the same time | on the board: CLK_SEL, the CDCLVD1204, an LVDS clock pin |
| the carrier | measured 4.4 to 5.5 GHz; the receive gain falls above 4.5 GHz | 5.0 to 6.0 GHz (simulated) |
| the arms | 94 MHz (THS4541) | about 540 MHz with the places across the feedback empty, as on rev B; less with rev C's 0.5 pF (noise bandwidth, the demodulator included: 493 and 336 MHz) |
| the comparators | TLV3603, 2.5 ns. **Measured: the delay moves 1 ns per halving of the level** (to 40 mV; 7 ns at 25 mV), and **falling edges are 3.4 ns later than rising** (REVB 65) | TLV3801, 225 ps; 5 ps of dispersion (its sheet) |
| one event's timing, one way | **0.26 to 0.34 ns rms** over the dishes, on a scope (BRINGUP_LOG 4.69) | 14 ps at 38 dB; 19 through rev C's switches, 35 dB (simulated) |
| time stamps | the 1.25 ns sampler (0.36 ns rms); a carry-chain TDC proposed (docs/HOSTS.md), not built | a carry-chain TDC on LVDS inputs, written and measured on a bare ZCU102 (4.6 to 5.4 ps rms a stamp); not yet on a card |
| muting a TDD slot | DSOP, 72 to 85 ns off and 112 to 126 ns on. **Measured: it pushes the reference by 7 to 16 ppb** (3.9i), and held gaps of 10 ms or more come back at a random 180° | a zero baseband (section 2.3); no load step |
| the level | the DSA; thresholds set for one level, within about 6 dB | an ADC on I and Q, which reads the level and scales the thresholds with it; each window's place comes from sweeping its own comparator's DAC (`docs/BRINGUP.md` section 2) |
| a reference in | REF IN at 25 MHz, high impedance (tested from a generator, 2.4); no 1 pps input | REF IN at 10 or 25 MHz, squared; the 1 pps on IN2 |
| **two-way time transfer with marks** (est.) | **20 to 50 ps**: at 1 ns per halving, holding each direction's level to 0.2 dB still leaves 30 ps; a table of delay against level helps | **5 to 15 ps** |
| **carrier-phase two-way with a transponder** (est.) | **a few ps**: the comparators are not in the path at all | the same, with the VCXO forwarded by the FPGA |

**The one job rev A does well is carrier-phase transfer.** B transponds through REF OUT to REF IN, and A's VCXO
then carries the round trip. The precision comes from the carrier, not from rev A's slow comparators. The answer is
ambiguous by half a carrier period, 96 ps at 5.2 GHz, but a continuous record tracks through that. This is what
section 13 measures first.

**What rev A has measured, and what it has not.** No time transfer has been run.
- **The time-transfer test itself was never run.** BRINGUP.md stage 4, step 8 (the FPGA on the link's clock and
  the two-way exchange) and QPV_TIMING_REVIEW item 17 were left for later: the gateware for the fabric clock from
  REF OUT was never built.
- **What was measured** (`bringup/BRINGUP_LOG.md`):
  - REF OUT: 25 MHz, 1.63 V p-p into 50 ohm, 2.35 ns edges. It also served to measure the VCXO's pull: 78.8
    ppm/V.
  - REF IN: the transmit synthesizer locked to a generator at 25 MHz (2.4).
  - One-way timing over the dishes: 139.6 and 143.0 ns from B's mark to A's comparator, 0.26 to 0.34 ns rms
    (4.69), and the walk with level (REVB 65). Every one of 5000 events fell within 1.25 ns of A's sampler
    (4.68).
  - The T/R switch and the ways to mute (4.54).
  - The hold: the held phasor walks 0.01 to 2.5 Hz (3.9e), and the modulator's disable pushes the reference
    (3.9i).

## 13. A measurement to set up

**The referee: an instrument outside the link that reads B's physical clock against A's reference.** That is the
one thing the exchange cannot see. Everything in this measurement can run at **25 MHz**:
- the LBE-1421 makes it;
- rev A's REF IN wants it;
- both boards' VCXOs run at it, and rev A's REF OUT carries B's directly;
- rev B's REF IN takes it.

**The RFSoC 4x2 (DroneSDR `GPSDO-comparison`) is the better referee here (Prompt 112, Jason's suggestion).**
- **25 MHz is a run-time change.** The ADCs sample directly and a DDC reads each tone's phase. The NCO frequency
  is set at run time (`RFSoC-MTS-GPSDO.md` section 8, "Which of these can you change without rebuilding?"), so
  25 MHz needs no rebuild.
- **25 MHz suits its inputs better than 10 MHz did.** The baluns (MABA-011118) are rated from 10 MHz, where the
  10 MHz runs sat on the corner. At 25 MHz the tone is 2.5 times above it, and a given phase noise is 2.5 times
  less time.
- **It is quiet at the time scales of the link's changes.** At the 10 MHz fundamental it measured a time deviation
  of 0.06 ps at 10 ms, 0.24 at 0.1 s and 0.32 at 1 s, outdoors (`GPSDO-PYNQ-Z2/analysis/floor_compare/`). The
  DDMTD measured 1.5, 0.5 and 0.18 ps. Sways, walkers, re-locks and the exchange's 1 ms updates all happen between
  10 ms and 1 s.
- **It runs continuously,** at 1 kHz of phase per channel: 16 h with no gap is demonstrated (`GPSDO-comparison`
  README 10.6). At 1 s its best measured floor is an Allan deviation of 1.6e-13, at the 9th harmonic, indoors.
- **Its four channels are enough:**
  - A's reference;
  - B's clock, one way;
  - A's VCXO, the round trip;
  - one spare.
- **Levels: its full scale is 0.71 V p-p at the SMA**, and 3.3 V logic straight in sits at its absolute maximum.
  Pad rev A's REF OUT (1.63 V p-p into 50 ohm) by 10 dB, and the LBE-1421's 3.3 V output by 14 dB.
- **Its own clock cancels between channels,** but its LMK04828 needs a square-wave reference on CLK IN: any
  GPSDO's 10 MHz.
- **The tile matters.** Put the pair that matters most on one ADC tile (A with B, or C with D). How much the
  tile-to-tile clock adds is GPSDO-PYNQ-Z2's open item F6.

**The GPSDO comparison board (DDMTD) at 25 MHz is a firmware change, not a hardware one.** Nothing in a channel is
tuned to 10 MHz:
- the 51 ohm termination with 2k2;
- the 10 nF coupling;
- the BAV99 clamp and the 330 ohm;
- the 74LVC2GU04 squarer with its replica bias;
- the two 74LVC1G80 flip-flops.

All of these work at 25 MHz. The 10 MHz lives in four places:
1. **The Si5351C's settings.** The driver's `Si5351Config(f_helper=25_001_234.4, f_null=25e6, div=32, rev='B')`
   passes its own checks: PLLA at 800.04 MHz, a 32 + fraction ratio; PLLB at 800 MHz, the null at 25 MHz on an
   even integer.
2. **`gen/design.py`'s F_SIGNAL and F_HELPER,** from which the driver's constants are generated. At the same
   1234.4 Hz beat, one count becomes 1.98 ps instead of 12.34, and the phase wraps at 40 ns.
3. **The helper clock's constraint** (`create_clock -period 39.998` in `gateware/xdc/pins.xdc`) and the RTL's
   FREQ_HZ attribute. The logic in the helper's domain is counters and a FIFO, so a rebuild should meet 40 ns
   easily; it is for a clean timing report.
4. **The analysis's unwrap,** from the generated WRAP_PS.

The risk is crosstalk. The board's own TCXO, and the null source made from it, are both at 25 MHz. At 25 MHz they
become co-frequency with the inputs, offset only by the TCXO's error (up to about 62 Hz). Coupling of -60 dB would
then make a wobble of ±6 ps at that offset. Measure the floor at 25 MHz first, two channels from one source, and
look for a line at the TCXO's offset; the null channel against any input gives that offset.

The DDMTD keeps its strengths:
- thirteen channels;
- a time deviation of 0.05 ps from 10 to 100 s, below the RFSoC's 0.3 ps outdoors.

Its rev B is on the roof campaign, and its rev A will do within one helper group.

**The LBE-1421 does 25 MHz on either output.** By the retailers' specification:
- OUT1 is programmable from 1 Hz to 800 MHz, or gives 1 pps;
- OUT2 is programmable from 1 Hz to 1.4 GHz;
- both are 3.3 V into 50 ohm;
- it ships set to 10 MHz.

Whether its two outputs hold a fixed phase to each other is not stated. So take everything that must share a phase
from one output, through a tee.

**Step 0: the referee's own floor.** Split one 25 MHz to every channel to be used, through the cables and pads to be
used, for an hour.

**Step 1: rev A, carrier phase, FDD as rev A runs today.** No CostasLink gateware is needed: the clocks go straight
from the jacks to the referee.
- **The reference.** The LBE-1421's OUT2 is set to 25 MHz and goes through a tee: one side to A's REF IN (JP201 to
  REF IN, high impedance), the other padded into the referee as channel 1. OUT1 at 10 MHz goes to the RFSoC's CLK
  IN.
- **Station A:** its REF OUT, padded, is channel 3: the round trip.
- **Station B transponds.** Its REF OUT goes through a tee to its own REF IN (JP201 to REF IN) and, padded, to
  channel 2: one way.
- **What to compute.** B's offset is (ch2 - ch1) - (ch3 - ch1)/2: the one way less half the round trip. Watch for
  steps of 96 ps, half a carrier period at 5.2 GHz, at any re-lock.
- **Through cables and pads first.** Lengthen the path by 1, 3 and 10 m. Channel 2 moves 5 ns/m and channel 3 10
  ns/m, but **B's offset must not move.** That is the scheme working.
- **Then over the air across the room.** Move one station 10 cm and 1 m, have someone walk through the beam, and
  aim the dishes off and back. B's offset moves by the non-reciprocal part only. Section 4 predicts a few ps with
  FDD's two carriers.
- **Heat one board** with a heat gun to 10 °C over its neighbour's temperature: the module's coefficient.
- **Overnight:** the time deviation of B's offset.

**Step 2: rev A, carrier phase, TDD on one antenna.** Both stations take one carrier and one dish each, behind
their HMC536 blocks. Rev A's T/R sequencer (`seq_gate.v`: TR_A, LOOP_HOLD, TX_DIS) alternates slots of 10 to 100
µs, and B's carrier still comes from its VCXO.
- **What it shows:** whether the walking person's excursions of step 1 vanish, as section 4 predicts.
- **The risks, all measured on rev A:**
  - DSOP's push on the reference at every slot (3.9i);
  - the analog hold's switching at the slot rate;
  - the 180° ambiguity after long holds (3.9e).

  Short slots keep all three small. Watch for 96 ps steps.

**Step 3: rev B, when built: everything at once.**
- **Inputs.** The LBE-1421's OUT2 at 25 MHz is teed to A's REF IN and referee channel 1. As a square wave it is
  the cleanest reference (section 5), and the transmit synthesizer runs at 25 MHz, as on the TCXO. OUT1 gives the
  1 pps into A's IN2, and the RFSoC's CLK IN takes another GPSDO's 10 MHz.
- **Outputs.** B's steered 25 MHz leaves on an OUT jack, padded, to channel 2; A's goes to channel 3.
- **What it tests.**
  - The marks, both ways in TDD through an external switch, at sections 3 and 6's rates.
  - The exchange's own offset, against the referee's.
  - Each of section 6's disturbances, done on purpose: a cable lengthened, a fade, a dropout, a heat gun, a person.

  Then set B's 1 pps against A's once on a scope, to name the cycle and the output's constant.

## 14. Against the state of the art (Prompt 113)

Jason, 2026-12-17: "What is state of the art for wireless time transfer like this... wireless White Rabbit? What are
a few of the best commercial products, research results, and open source projects? How good are they compared to a
tweaked version a pair of CostasLink-FMC boad, each on a ZCU102 or custom Kria carrier?"

Found by web search on 2026-12-17. The others' numbers are their authors' own and measured unless marked. Here
**precision** is a standard deviation, as the exchange reports it, and **accuracy** is an offset against a
reference outside the link.

**"A tweaked pair" means:**
- section 10's improvements: REF OUT on the recovered VCXO, a T/R switch on the board, REF IN's comparator, the
  OUT jacks apart from TX_INH;
- TDD on one antenna each, with marks and the two-way carrier phase (2.4). The marks name the carrier cycle (172 ps
  at 5.8 GHz; they resolve 1.5 ps in 1 ms), and the carrier phase gives the time within it;
- temperature corrected from the three NTCs, or held.

**A ZCU102 or the Kria carrier changes none of the numbers.** Both are Zynq UltraScale+, so both have the same TDC
(4.6 to 5.4 ps rms a stamp, measured on a ZCU102) and the same fine MMCM steps. What the carrier changes:
- **the links a station has:** two FMC sites on a ZCU102, three on the Kria carrier;
- **how well the modules' temperature can be held:** a closed box of our own, against an evaluation board on a
  bench.

### 14.1 The results to compare against

| | how | carrier, distance | precision | stability | accuracy |
|---|---|---|---|---|---|
| **optical two-way with frequency combs** (NIST: [Giorgetta 2013](https://arxiv.org/abs/1211.4902), [Caldwell 2023](https://www.nature.com/articles/s41586-023-06032-5); USTC: [Shen 2022](https://arxiv.org/abs/2203.11272)) | comb pulses both ways through telescopes | 1.5 um light; 2 km, 113 km, 300 km | femtoseconds | below 1e-18 at 1000 s (2 km) | 320 attoseconds over 300 km |
| **White Rabbit over E-band radios** ([Gilligan et al. 2020](https://doi.org/10.1109/TUFFC.2020.2989667)) | standard WR through off-the-shelf Ethernet radios | 71 to 76 GHz, 1.6 GHz wide; 500 m outdoors, 30 dB margin | under 2 ps | ADEV 7.1e-12 at 1 s; TDEV under 10 ps at 10,000 s | sub-ns |
| **two-tone two-way on SDRs** ([Merlo, Mghabghab, Nanzer 2023](https://arxiv.org/abs/2206.08457)) | 40 MHz two-tone pulses, TDD through switches; frequency locked over the air on a second carrier at 4.3 GHz | 5.8 GHz; 90 cm in a lab; USRP X310s | 2.26 ps at 36 dB, 3.94 at 30 | | checked on a 20 GSa/s scope; a slow bias, under about 100 ps over hours to days, limits it |
| the same, six nodes by consensus ([Shandi, Merlo, Nanzer 2024](https://arxiv.org/abs/2410.17356)) | no master; frequency by cable | 2 GHz; nodes 45 cm apart | under 3 ps | | under 13 ps |
| the same, in real time ([Merlo et al. 2025](https://arxiv.org/abs/2506.07267)) | processed on the radios as it runs | over cables | about 60 ps time, 70 ps phase | | |
| LFM two-way ([Prager, Haynes, Moghaddam 2020](https://doi.org/10.1109/TMTT.2020.3014876)) | 50 MHz chirps on USRPs, three nodes | 1 GHz; outdoors | 11.3 ps at 31 dB | | sub-ns |
| **Locata TimeLoc** (commercial; [USNO trials](https://www.locata.com/usno-timing), Locata's [report](https://tam.atis.org/wp-content/uploads/2018/10/6_04_Locata_Benshoof_Precise-T-and-F-using-TimeLoc-Technique.pdf)) | ground transmitters synchronize by listening to each other | 2.4 GHz; km | 51 ps | | under 200 ps |
| **TWSTFT** (the TimeTech SATRE modem, commercial; [NIST](https://tf.nist.gov/general/pdf/2865.pdf), [SDR receivers](https://webtai.bipm.org/ftp/pub/tai/publication/time-calibration/Current/0517-2020_TWSDR_OP_v1-0.pdf)) | two-way through a geostationary satellite | Ku band; between continents | about 0.5 ns | daily swings up to 2 ns, cut 2 to 3 times by SDR receivers | ns, calibrated |
| **ACES's microwave link** (ESA, on the ISS since 2025; [design](https://arxiv.org/abs/1709.06491)) | two-way, Ku up, Ku and S down, the ionosphere removed | ISS to ground | | 0.3 ps at 300 s in common view (**target**); commissioning, first results due in 2026 | |
| UWB, Wi-Fi (from the table in Merlo 2023) | packet time stamps | 3.5 to 6.5 GHz; 2.4 GHz | 477 ps (RFClock); about 650 ps (802.11n) | | ns |
| **a tweaked CostasLink-FMC pair (est.)** | marks and carrier phase both ways in TDD; clocks locked to the carrier; all in the FPGA | 5.8 GHz; a room, or dishes to about 1.5 km | 14 ps a mark at 38 dB (19 through rev C's switches); 1.4 ps in 1 ms; 0.05 ps in 1 s | ADEV about 2e-13 at 1 s; a few ps over hours | 5 to 15 ps in TDD, calibrated |

### 14.2 Where the pair stands

**Among radio links it would be at the top, on paper.**
- **Precision.** Pulse for pulse, Merlo et al.'s 2.26 ps beats a mark's 14 ps (19 through rev C's switches). The pair sends 1e5 marks a second,
  though, so it reaches 1.4 ps in a millisecond and 0.05 ps in a second, and the carrier phase is finer still.
- **Stability at 1 s.** About 30 times better than WR over E-band (2e-13 against 7.1e-12). The pair's clocks are
  locked to a 5.8 GHz carrier; WR recovers its clock from the 1.25 Gb/s data.
- **Accuracy.** 5 to 15 ps in TDD is in line with Shandi et al.'s under 13 ps, which was done with the frequency
  on a cable. It is well inside the slow bias of up to about 100 ps that Merlo et al. measured over days.

**Optical links are a thousand times better.** They are a different class: frequency combs, telescopes, pointing.

**The caveat: the pair's numbers are estimates.** Merlo et al.'s slow bias is the warning. It is the drift of
analog chains, which no two-way exchange sees. This budget's 1 to 3 ps/°C a module has to be measured (section 11)
and then held or corrected.

**What sets the pair apart:**
- **It runs continuously, in the FPGA.** It exchanges every millisecond and steers B at 20 Hz, with no host in the
  loop. The SDR results above process pulses on a host; their real-time version reports about 60 ps.
- **The clock is the carrier.** Frequency transfer costs no second carrier (Merlo et al. used 4.3 GHz for it) and no
  data clock.
- **One antenna each in TDD cancels the reflections in the air.** What is left is the echo on the antenna's own cable, about 1 ps
  on the carrier and constant: calibrate with the antennas on. Merlo et al. switched TDD too; WR over E-band uses two
  directions of a radio, which the calibration must take as constant.
- **Its seven inputs make a distributed time tagger,** with latency the board was built for. None of the others
  has inputs.

**Where the others are ahead:**
- **Range and weather.** WR over E-band ran 500 m outdoors and carried Ethernet; Locata covers km, and TWSTFT
  continents.
- **Networks.** Nanzer's group runs six nodes by consensus, with no master. The pair is point to point; a Kria
  carrier with three cards gives a station three links.
- **They are measured.**

**What would push the pair further:**
1. **Hold the modules' temperature** rather than only correct it. A closed box at ±0.1 °C would take the 1 to 3 ps/°C
   term under 1 ps (est.). This is the largest lever after TDD.
2. **Calibrate the pair's constant more often.** Do it side by side, or with a cable swapped in for the air (2.5).

### 14.3 Commercial products

**No product sells wireless time transfer at picoseconds, as far as this search found.** What is sold:
- **Wireless, at about 0.05 to 1 ns:**
  - Locata TimeLoc: 51 ps and under 200 ps in USNO's trials, by Locata's reports;
  - UWB chips (Qorvo's DW3000: 15.65 ps time stamp ticks, ns synchronization);
  - TWSTFT modems: ns, between continents.
- **Picoseconds, by fibre:** White Rabbit products, Safran's (formerly Seven Solutions') among them.
- **In development:** Xairos's satellite quantum time transfer, an ESA project in its second phase since
  [October 2025](https://www.businesswire.com/news/home/20251031745477/en/).

**The nearest thing to buy is Gilligan et al.'s:** WR equipment through off-the-shelf E-band radios. It is sub-ns,
with an ADEV of 7e-12 at 1 s.

### 14.4 Open-source projects

- **White Rabbit itself** ([the project](https://en.wikipedia.org/wiki/White_Rabbit_Project), CERN's Open Hardware
  Repository): the WR PTP core, switch and cards are open. Wireless WR is this, plus radios.
- **[oscimp/amaranth_twstft](https://github.com/oscimp/amaranth_twstft)** and gr-satre (FEMTO-ST with SYRTE): a
  TWSTFT transmitter and receiver in Amaranth, on Ettus B210 and X310 radios, written to replace the SATRE modem.
- **WR over free-space optics** has been shown over about 1 km ([2025](https://www.mdpi.com/2304-6732/13/11/992)).
- **The SDR results above** run on GNU Radio and USRPs. Their code was not found released, and Prager et al.'s
  method is patented (US 2022/0239541).

None of the open projects is in the pair's estimated class over the air. This repository is public. If the pair
measures as estimated, it would be the open one.
