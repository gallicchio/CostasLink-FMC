# Setting up the quantum position-verification experiments: lessons for the people at the bench

Written 2026-11-26 from this module's plan (`PLAN.md` sections 4 and 6), the station and timing studies
(`docs/ROOF_AND_LAB.md`, `docs/SYNCHRONIZATION.md`, `docs/research/LATENCY_ESTIMATE.md`), and what CostasLink rev A
taught on its bench (`~/pcbs/CostasLink-PYNQ-Z2/docs/NEXT_BOARD_PLAN.md` section 2 and its bring-up log). Labels:
**measured** (rev A, or a part's data sheet), **est** (an estimate to be replaced by a measurement).

## 1. Where the time goes, and what that means for the setup

A position-verification round is a race against light: every nanosecond the prover spends is 15 cm of position it
cannot claim (a signal goes there and back, 30 cm of round trip a nanosecond). The module is built to spend as few as
possible, but **the module is not the largest term at any station**:

| piece of the prover's turnaround | size | source |
|---|---|---|
| this module, receive jack to transmit jack, clockless, 1 of 8, on a ZCU102 | about 11.9 ns (9.9 to 15.1), 3 of them the ZCU102's own wires (measured); about 13 ns with a settle strobe of 1 ns; a channel filter ahead of RX ANT adds 0.6 to 1.8 ns, unless the antennas keep the two carriers 60 dB or more apart (`sim/concept/NOTES.md` section 7) | est (`LATENCY_ESTIMATE.md`; the as-routed copper in section 9 below). Its weakest assumption is the received edge; rev A measured 20.4 to 25 |
| the Pockels cell and its driver | 25 to 55 ns | est, the largest unknown (`TO_FETCH.md` item 6) |
| the photon detector | 10 to 60 ns | by detector type |
| **every metre of cable route** between antennas and optics | **7.6 to 7.8 ns** (crossed twice) | data sheet, foam coax |
| a 30 m round trip on coax, for scale | 236 ns | measured |

**Lessons.**
1. **The cable route decides the result.** Measure the actual routes at the prover's and verifier 0's buildings before
   anything else (`TO_FETCH.md` item 11). A 20 m route is 150 ns: twelve times the module.
2. **No solid-dielectric cable anywhere in the loop**: RF, trigger or detector. Foam coax (LMR-400/600, Heliax) is 45 ns
   faster than RG-58 over a 20 m route, there and back. Fibre is slower than foam coax and adds transceivers (16 to
   64 ns a crossing, measured): keep it for Ethernet.
3. **Keep the optics' cables short**: the boards go where the optics are (split B of `ROOF_AND_LAB.md`), the RF goes
   up the coax, and the detector pulse travels 1 to 2 m, not 20, so the SNSPD's timing is not spent on a cable.

## 2. Bring it up in this order, and do not skip a step

Each step proves something the next one assumes. The order is `PLAN.md` section 6's:

1. **One module answering itself** through its self-test path on the ZedBoard, mounted with its far end on its two
   standoffs (`docs/BRINGUP.md` section 2): power, the EEPROM and VADJ, the
   synthesizers locking, the loop locking to its own carrier, a 1-of-8 symbol decoded. Nothing on the air.
2. **Two modules as a link across the lab**, cabled first (attenuators, no antennas): a ZCU102 and the ZC706. This is
   where the latency numbers are taken (section 6) and the level range is mapped.
3. **A prover on the ZCU102 with a detector and a Pockels cell, one verifier.** The first time the optics are in the
   loop; the trigger outputs drive the real cable to the real driver.
4. **Two modules on the ZCU102: a two-verifier prover.**
5. Our own carrier: a third radio at the prover, and a box on a roof.

**Rev A's lessons for every step**: the level is everything once locked (4 dB more carrier made decisions wrong, 6 dB
less stopped them: measured), so set and record the level before judging anything; and a decision that looks right on
a scope is not a test: count events, millions of them (rev A: 1 wrong in 155 billion over cables, measured).

## 3. The stations

| station | boards | between roof and lab |
|---|---|---|
| verifiers 1 and 2 (no optics) | at the antennas, in a box on the roof with the carrier | power and Ethernet (fibre is fine here: not in the loop) |
| the prover and verifier 0 (optics) | in the lab beside the Pockels cells and detectors | two foam coax per link, carrying RF; nothing active on the roof at first |

- **No transmit/receive switch at the antenna.** Every carrier is on all the time (the far loop is locked to it), so
  a station receives while it transmits. Rev A's switch passed its own transmitter into its receiver 25 dB down in
  either state (measured). Use **one dual-polarized dish per link** (transmit on one polarization, receive on the
  other) or two dishes per link, and **carriers 500 MHz or more apart**: at 200 MHz apart rev A decoded every one of
  2 million of its own events as a reply; at 600 MHz, none in 100 million (measured).
- **Two cards beside each other on one ZCU102** stand jack to jack, the one's TX 13.5 mm from the other's RX: 58 dB (computed in 3D, `sim/field/air_leak.py`), 11 less than a card gives itself. That is enough for links of
  300 m with 700 MHz or more between the neighbour's transmitter and this receiver, and 6 to 8 dB too little for 1 km whenever the neighbour sends (`sim/concept/NOTES.md` section 7): there use two carrier boards, or try a grounded metal wall between the two edges (not simulated). The self-test on one card with the other one sending shows it.
- **Measure the dishes' isolation** (one dish's transmit jack to its neighbour's receive jack, against angle and
  polarization) before trusting a geometry: rev A's test 6.
- **Count the antennas' own delay in the race:** a wave spends 1.6 ns in one of the lab's grids, between the mirror's plane and the plug (measured: 1.07 ns of lead, 0.51 ns from mirror to feed), so receiving and answering add 3.2 ns to the
  card's 11.9, a metre of doubt. A horn, or a panel fed at its plug, saves most of it. And with these antennas use both cures always, and 14 stages in `settle.v` on the 5 x 5 grid (`sim/concept/NOTES.md` section 10).
- **Bare coax works inside about 300 m** even for the 5 x 5 grid with 20 m of LMR-400; at 1 km, 20 m of LMR-400 is 1 dB
  short of what the 3 x 3 grid needs (est, `ROOF_AND_LAB.md` 4). Beyond that, the mast unit (an LNA and PA at the dish, powered up the
  coax by the module's antenna feed) restores the cable's loss; the module's antenna jacks already carry the switched,
  current-limited DC for it. Many dish feeds are a short for DC: switch the feed on only with a mast unit there, and off before a cable is plugged or pulled.
- **Lightning and grounding** where the coax enters the building: arrestors that pass DC if a mast unit is used.

## 4. Synchronizing the verifiers, without trusting the prover

Three layers (`SYNCHRONIZATION.md`):

| layer | from | good to |
|---|---|---|
| frequency | each station's GPSDO, 10 MHz into the module's REF IN | 1e-11 averaged |
| coarse time | the GPSDO's 1 pps into IN2 (PPS), time-stamped | 10 to 20 ns between stations (est) |
| fine time | **two-way time transfer over a radio link between two verifiers**, with these modules | 100 to 200 ps (est) |

**Which GPSDO.** REF IN takes a 10 MHz (or 25 MHz) sine of +7 to +10 dBm (3 dB before the jack for a GPSDO of +13), or 3.3 V logic from a 50 ohm source: a Leo
Bodnar LBE-1420 or LBE-1421 plugs straight in (their maker gives a 3.3 V square wave from 50 ohm, +11 dBm at 10 MHz:
1.65 V peak to peak at the jack, 0.10 V or more beyond the squarer's thresholds at every corner;
`DESIGN_NOTES.md` section 14). The LBE-1421's first output can be switched to 1 PPS: take it to IN2, with its 50 ohm on. From a 50 ohm source
half of the 3.3 V arrives, and the comparator behind the jack sees half of that: set IN2's threshold at 0.4 V. Set either at 25 MHz and the synthesizers keep the register values they have with their own
TCXO. One module's REF OUT (3.3 V logic through 33 ohm) drives the next module's REF IN the same way.

**Lessons.**
1. **The prover's links are never used for synchronization**, however convenient: the prover is the party under test.
2. **Check the measured path delay against its surveyed value every second.** Nobody can make a signal early, but
   someone can delay one direction; a delay shows in the path delay in full. An unexplained change is an alarm, not a
   correction.
3. **GPS is the second witness**, not the first: each second, the radio offset and the 1 pps offset must agree within
   the coarse layer's error, or the round is not trusted.
4. **If two verifiers cannot see each other**, chain them (time transfer is transitive) or put a relay of your own on a
   mast; GPS common view alone is one witness.
5. **One GPSDO per station**: REF OUT of the first module feeds REF IN of the next; 1 pps to one module per carrier.

## 5. Calibrate once per station, and write it down

- **Each GPSDO** side by side before it goes out (GPSDO-PYNQ-Z2 compares thirteen 10 MHz references in 12 ps steps and
  their 1 pps on a 10 ns counter).
- **Each module pair's transmit-plus-receive delay asymmetry**, side by side over a short cable, at the carrier
  frequencies it will use. The two modules are the same design, so most of it cancels; unit to unit about 100 ps (est).
- **Each long coax**, by the module's self-test path (it measures the module's own delays, and with a short at the far
  end of a coax, the cable's). 50 ps a centimetre of mismatch between the two directions' cables.
- **Each verifier-to-verifier link's path delay on its first day**, as the reference for the every-second check.
- **The level at each receive jack** and the comparator thresholds that go with it, each found by sweeping that comparator's own
  DAC (`BRINGUP.md` section 2, "Calibrating the comparators' windows"). The comparator's crossing moves
  about 1 ns per halving of the signal (rev A, measured); the module's level loop holds it within 1 dB, leaving about
  0.15 ns that is constant and calibrated out.
- **The LO's sign is not a calibration**: this module's synthesizers drive the mixers' LO pairs + to − (to keep the
  pairs from crossing on the board). The loop locks with the idle on +I as the comparators see it, so nothing changes;
  but anyone comparing raw I and Q with rev A's will see both signs turned over (`docs/DESIGN_NOTES.md`, "The LO
  pairs' polarity").

## 6. Measuring the latency without fooling yourself

The numbers that will be quoted are requirements 10 to 12 of `PLAN.md` (receive jack to transmit jack; receive jack to
trigger jack; detector jack to transmit jack). How to take them:

1. **Two modules cabled through attenuators**, one sending a symbol on a known edge, the other answering. A scope on
   the sender's transmit jack (through a coupler or splitter) and the answering module's transmit jack, **both channels
   through cables of the same measured delay**; or one channel and a known delay line.
2. **De-embed every cable and adapter**: measure each with the scope's own step or a VNA, and write the numbers next to
   the result. A 30 cm SMA jumper is 1.5 ns.
3. **Take the edge's 50 % point on both channels**, many events, and report the median and the spread, at the level the
   link will run at (the crossing moves with the level).
4. **Measure the received edge at the comparators first** (requirement 1: 4 ns or less, 10 to 90 %). Rev A's edge was
   11.5 to 15.8 ns against 6.6 modelled, and that cost 3 to 6 ns of turnaround. The cause was the copper of its own
   wires (computed, `sim/concept/edge.py`); this module's edge should be about 1.08 ns, with 10 to 28 % of overshoot
   (`docs/DESIGN_NOTES.md` 19.20). If it is slow, everything downstream is slow. Rev A's test 1 (a fast step into each stage in turn) is how to
   find where it goes. Look at the overshoot too, and for a line at 600 to 900 MHz
   at the arms' outputs with a spectrum analyzer. The 0.5 pF at C860, C861, C870 and C871 may not grow: 1 pF brings the amplifier near oscillation.
5. **The FPGA's share** is 2.8 to 3.0 ns for a ZCU102 at room temperature (Vivado's 4.0 to 4.1 ns at the slow corner times
   0.71 to 0.73, measured on that chip without a card, `docs/research/FASTPATH_TIMING.md`). Measure it alone with an LVDS edge in and a
   pin out (rev A's test 2) before blaming the radio.
6. **Count, do not look**: the latency that matters is the one at which the error rate is what the protocol needs, not
   the earliest edge on a scope. Sweep the decision delay and record the error rate at each.

## 7. Interference

- **The lab's WiFi made rev A's daytime errors**: a carrier 1 dB stronger than the wanted one anywhere within 40 MHz
  dragged the loop (measured). Choose the channels against a survey of the band at each station (the window comparators
  and their counters measure the amplitude distribution, `PLAN.md` 3.4), and keep a channel filter ahead of RX ANT (outside the module: rev B has none of its own).
- **How near may Wi-Fi be?** (computed 2026-12-29, `sim/concept/NOTES.md` section 5; one transmitter, free space, on our channel.) For 1 km between dishes the mean of
  another signal may be -67 dBm at the jack: an outdoor access point 530 m to the side of the beam, or 9.5 km inside it; an indoor one behind a wall 30 m to the side. For 8 m of
  room between horns, -39 dBm: a phone or access point in the room 3 m to the side, 29 m inside the beam. A channel filter does not help against a neighbour within 300 MHz of the carrier: it would slow the edge.
- **Gate the receiver** to when an event can come, where the protocol allows it: free immunity.
- **Echoes in a room.** With horns the walls' copies are only 13 dB down (median), and four rooms of ten give false or wrong messages with the 3 x 3 grid, three of four with the 5 x 5, if the thresholds are set on the idle alone.
  Use dishes; set the angle and the thresholds on received messages; and keep the receiver silent for about 0.1 us after each answer (`gateware/fastpath/quiet.v`). With the last two all 200
  simulated rooms worked, with horns as well. **How to see it:** send one message over and over and count the events: twice as many answers as messages is an echo.
- **Licensing**: the university's radio or compliance office decides the band (`TO_FETCH.md` item 8); the 5.8 GHz
  choice is a technical one only with an experimental licence.

## 8. The detectors and the Pockels cells

- **Scope each detector's pulse into 50 Ω first** (amplitude, polarity, rise time, width, baseline: `TO_FETCH.md`
  item 5). The module's detector inputs take either polarity, with thresholds from 12-bit DACs (1.2 mV a
  step over 5 V at the DAC, `PLAN.md` 3.4, before the input's divider), but the thresholds are set from those numbers.
- **The Pockels driver's own delay and jitter**, trigger edge to optical switching, is the largest unknown in the chain
  (`TO_FETCH.md` item 6): measure it with a photodiode before building the timing budget around it.
- **Each trigger output drives 20 m of 50 Ω cable to 3 V or more, edge under 4 ns at the far end, and no pulse at
  power-up** (requirement 14): check all three on the real cable into the real driver before the driver's high voltage
  is connected. The trigger driver only switches the driver's input; the high voltage is the driver's.
- **Every LED off from software** (requirement 17): the optics lab needs dark.

## 9. The module as built: what to expect from it

Filled in from the released board's checks (`tools/final_checks.py`):
- **RF, as laid** (`sim/aslaid/cascade.py` on the routed copper, with the makers' measured parts): receive gain about
  35 dB at 5.8 GHz from the antenna jack to the demodulator's input, flat within about 1 dB across 5-6 GHz; transmit
  about 33 dB from the modulator to the antenna jack. The antenna jacks are end-launch SMAs whose launch was field-solved
  at better than 15 dB return loss across 4.9-6.0 GHz.
- **The fast path's copper** (`tools/fastpath_lengths.py`): the longest pin-to-pin delays of each leg, to add to the
  parts' and the FPGA's shares. See `hardware/checks/fastpath_lengths.json` for the routed numbers.

**What each jack takes** (from the parts' data sheets, 2026-12-29; nothing was tried to destruction):

| jack | the rule | what happens otherwise |
|---|---|---|
| TX OUT to any RX IN, of the same station or another | at least 40 dB between them, and the receive attenuator at 20 dB or more when the cable goes on | the comparators' inputs pass their 3.6 V first, then the demodulator |
| T/R switch, TX side | +27 dBm at most, +24 with the chip at 105 C: 10 dB at the transmit attenuator gives a 5 x 5 grid's corner +20 (computed). The program refuses less than 5 dB without a load | the switch is thrown with more power on it than its sheet allows |
| RX IN's 12 V feed | off before its cable goes on or off | rev B's switch may die of a feed that is a short for DC; rev C has a diode for it |
| OUT0 to OUT5 | no short to ground, no other source | a short on a high output burns its 2 ohm resistor, and takes all six outputs down with it |
| CLK OUT, PPS OUT | outputs: nothing drives them | the gate behind them |
| REF IN, IN0 to IN6 | a source of 5 V is off, or unplugged, while the card has no power | 20 mA go through the inputs' clamps into dead supplies |
| DC jack | 11 to 15 V, centre positive, plugged in first and switched on second. Up to 24 V only leaves the card off | 28 V is the eFuse's absolute maximum, and a live plug overshoots |

## 10. Before the first experiment, settle these

| question | why | where |
|---|---|---|
| the cable routes' lengths at the two optics stations | they are the largest term in the turnaround | `TO_FETCH.md` 11 |
| whether verifier 0 can see verifiers 1 and 2 | the synchronization chain | `SYNCHRONIZATION.md` 7 |
| the Pockels driver's delay and jitter | the largest unknown in the budget | `TO_FETCH.md` 6 |
| the detectors' pulses | the detector inputs' thresholds | `TO_FETCH.md` 5 |
| the band and the licence | which frequencies can be used at all | `TO_FETCH.md` 8 |
| the dishes' isolation | whether one dual-polarized dish per link is enough | rev A's test 6 |
