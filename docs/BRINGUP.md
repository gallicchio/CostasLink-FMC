# First power-up of a rev B board

A checklist for the first board back from JLCPCB, before it is used for anything (CLAUDE_PCB.md's "a bring-up
plan, a connector test each"; DESIGN_NOTES.md 19.2 row 20). It comes before `docs/EXPERIMENT_SETUP.md` section 2,
which starts at "one module answering itself". It is a **draft written from the design files (2026-12-09)**, not
from a board. Each expected figure names where it comes from; correct it here when the bench disagrees.

**Three rules for the DC jack, every time** (they cost nothing, and a board is about $900):
1. **Plug in first, switch on second.** With a wall brick: its plug into the module first, then the brick into the mains. A live plug rings to nearly twice
   its voltage (DESIGN_NOTES.md 19.12).
2. **11 to 15 V, centre positive, a plug for a 2.0 or 2.1 mm pin** (5.5 mm outside; the pin's size is read from the jack's part number, DC-005-5A-2.0).
3. **Never a laptop's 19 or 20 V.** The module itself locks it out, but the two mast switches do not: they sit before the lockout, and software could then put
   that voltage on the antennas' cables (section 3).

What the evening needs: a bench supply with a current limit, an ohmmeter, a multimeter; six SMA cables, a 50 ohm load for 6 GHz, a 10 dB and a 30 dB pad, a
10 MHz sine source (its middle at 0 V), a PC fan with 3 or 4 pins, two 33 ohm 10 W resistors, a DC-pass tee; for the edges a scope, for section 3's radio rows a
spectrum analyser and a signal generator.

## 0. Before any power

- **Look.** JLCPCB's X-ray of the FMC connector (ordered: `docs/ORDER_NOTES.md`). Every part that fits turned round
  has a pin-1 or cathode mark on the silkscreen (`tools/silk_marks.py`): check the chips, diodes and the LEDs
  against them.
- **No rail shorted to ground.** Measure each rail at its capacitor (the ground pad beside it) with an ohmmeter.
- **The DC jack J350, rev C:** its centre pin to ground, with a plug pushed in and wiggled, and no supply behind it. It must read open, above 100 kohm. The jack stands on live metal; only the pour of its own net should be under it (the review of 2026-12-26, finding 12).
  Compare the boards with each other rather than with a number: the loads differ rail by rail.

| rail | capacitor (face) | made by |
|---|---|---|
| 12V_BUS | C205 (back) | the FMC's or the jack's eFuse (U200, U350) |
| 5V5_SW, 3V8_SW | C323, C333 (top) | the two TPS62933F (U320, U330), 1.7 MHz |
| 8V0_PA | C212 (top) | TPS7A4700 (U210), off until PA_EN |
| 5V0_RX, 5V0_TX, 5V0_A | C225, C235, C245 (top) | TPS7A94 (U220, U230, U240) |
| 2V5 | C255 (top) | TPS7A94 (U250), only with the carrier's VADJ |
| 3V3_PLL_RX, 3V3_PLL_TX, 3V3_A, 3V3_D | C261, C271, C281, C291 (back) | TPS7A2033 (U260 to U290) |
| 3V3_CMP | C302 (back) | TPS7A2033 (U300), only with VADJ |
| 1V8_ADC | C312 (top) | TPS7A2018 (U310) |
| N2V5 | C343 (back) | LM27761 (U340), only with VADJ |
| 5V0_OUT | C1166 (top) | TPS7A94 (U1160), the output drivers |
| 12P0V, the carrier's 12 V | C208 (top) | the carrier |
| VADJ | C400 (top) | the carrier |
| 3P3VAUX | C1206 (back) | the carrier |

  The last three are the carrier's own supplies: a short there is the carrier's trouble, so look before the module is first mated. Also from C208's 12 V pad to
  the FMC connector's pins beside it: C34 (GA0), D35 (GA1), D36 and C39 (3.3 V): no connection.
  Seven of these capacitors have no name on the silkscreen. Their supply pads, x from the board's FMC end and y from the transmit antenna's long edge: C212 (140.4, 11.9),
  C235 (136.9, 12.6), C245 (33.9, 64.9), C255 (59.5, 61.3), C333 (150.4, 47.6); on the back C271 (125.9, 11.4), C302 (23.7, 64.9).
- **The five resistors that set the voltages for everything behind them stand there, and are soldered**: R320 and R321 (143.7 and 144.8, 25.5), R330 and R331
  (143.7 and 144.8, 39.5), R340 (back, 32, 19.2) with R341 (32.5, 19.7). A missing R321, or R320 with a wrong value, puts up to 12 V on the 5.5 V rail and
  destroys what hangs on it before any program can see it (simulated, DESIGN_NOTES.md 19.13).
  Look also at R323 (143.6, 31.9) and R333 (back, 139.9, 41.3), 14.7 k each: they divide the supply for the enable pins of U320 and U330. With one missing, the pin gets
  the whole 12 V through 100 k; it bears 6 V. The rails come up as usual, so no program sees it.
- **Three more to look at or measure**, for the transmitter: R772, 1 k (146.5, 1.6), holds the power amplifier's bias pin at 1.8 V, and without it the pin goes over its
  2.0 V. R211 (149.5, 14.2) reads 100 k to ground and R401 (back, 15.2, 4.1) 2.2 k: they keep the amplifier's supply and the modulator off until the gateware
  speaks, and no program can see them missing.
- **The tracks under the jacks.** Thirteen of the vertical jacks are flat, grounded metal squares that stand on the board, and signals pass below some of them. The
  solder mask insulates them. The ink printed over it is a second coat that nobody rates, neither JLCPCB nor the jack's maker (searched 2026-12-24). So measure each
  to ground at the pin named, power off: none may read under 10 ohm, and the two boards must agree. MOSI U620.7, SPI_SCLK U910.45, PA_EN R211.1 (149.0, 14.2; it reads R211's 100 k), LE_ATT_TX
  U750.16, LOOP_HOLD_M U638.6, CS_SYN_RX_N U402.15, TRIM_QP U932.4, IN0_TDIV U1001.3, IN2_TDIV U1021.3, ADC_D8 U910.39, ADC_D11 U910.42, and under the two
  right-angle jacks ST_LINE R801.1 (159.0, 60.6) and REFIN_TAP R650.2. A scratch there stops a function and damages nothing: all are logic or small signals.
- **The identity EEPROM** before the board first goes on a ZCU102: a blank one gets 0 V of VADJ there
  (`docs/FRU_EEPROM.md`). The ZC706 and the ZedBoard do not read it.
- **The two antenna jacks come separately**: J1300 and J1350 are soldered by hand (`mfg/release/JACKS_BY_HAND.txt`), after section 1 and before the
  transmitter is ever switched on.

## 1. From the DC jack alone, no carrier

A 12 V bench supply into J350 (centre positive), its current limit at 1 A, plugged in first and switched on second (a live plug
rings: DESIGN_NOTES.md 19.12). The eFuse turns on above about 10.5 V at
the jack and locks out above about 17.5 V (DESIGN_NOTES.md 1.1a, 14, 19.12).

- **Expected current: about 0.45 to 0.6 A without a fan, 0.08 A more with one** on J1400, which runs from power-up (est.: rev B's model, 893 mA from 12 V
  without a fan; rev C with its station clock and tone off is within 3 % of it; less the PA's 144 mA, as PA_EN rests low, and about 150 mA for the three rails that wait for VADJ; less again
  while the synthesizers are not programmed).
- **The rails, at their capacitors** (the ranges are the model's, with each regulator's tolerance):

| rail | expected |
|---|---|
| 12V_BUS | the supply less about 0.5 V (the SS34 and the eFuse) |
| 5V5_SW | 5.38 to 5.66 V |
| 3V8_SW | 3.70 to 3.88 V |
| 5V0_RX, 5V0_TX | 4.91 to 5.05 V |
| 5V0_A | 5.02 to 5.18 V |
| 3V3_PLL_RX, 3V3_PLL_TX, 3V3_A, 3V3_D | 3.23 to 3.37 V |
| 5V0_OUT | 4.91 to 5.05 V |
| 1V8_ADC | 1.76 to 1.84 V |
| 8V0_PA | 0 V (PA_EN low) |
| 2V5, N2V5, 3V3_CMP | 0 V: they follow the carrier's VADJ (CMP_EN) |

- **The LEDs**: the power LED (D1211, at (52, 66)) lights at power-up. The others follow the synthesizers, the FPGA and the expander, and are dark until those run.
- **The lockout, once**: raise the supply slowly to 18.5 V and back. Above 16.7 to 17.9 V at the jack's eFuse the board's current must fall to nearly nothing, and come back below
  15.2 V. A lockout resistor that is missing (R356, R357) shows nowhere else. (The parts before the lockout stand 23 V.) No fan on J1400 for this test, and never with an antenna
  cable on.
- **The two 12 V inputs, once**: with the DC jack powered and the carrier's 12 V on, R202 (the carrier side's current monitor) reads 0 V and R352 does not. If R358 is missing or wrong, both read: the jack no longer
  switches the carrier's 12 V off. Neither supply feeds the other even then.
- **Feel for heat** in the first minute: the regulators and the buck converters. Nothing should be hot with the PA
  off.

**Now the two antenna jacks**, by `mfg/release/JACKS_BY_HAND.txt`; after that an ohmmeter from each pin to its shell.

## 2. On a carrier

**Mount it first, the far end on its own standoffs** (DESIGN_NOTES.md 19.2 row 26). The first 76.5 mm of the module
stand on the carrier, on the FMC's four M2.5 standoffs. The other 136.5 mm reach past the carrier's edge and carry the
radio, both antenna jacks, REF IN, REF OUT, six of the twelve input and output jacks, the DC jack and the fan
header, and beyond x 168 rev C's tongue, 45 mm long, with the station clock, its two jacks and the T/R switch's three. Held only at the connector end, a cable's pull or a wrench on a jack bends the board at the FMC connector.
Without its two feet the tongue twists 3 to 5 degrees under an SMA wrench's 0.56 N m, some 2000 to 3000 microstrain, where ceramic capacitors crack (computed; about 1000 is the usual limit); with them each foot takes 16 N.

- **One flat base plate under both** (acrylic, plywood or aluminium, larger than the carrier and the module together).
  The carrier stands on it on its own feet or standoffs, screwed down through its mounting holes.
- **Five M2.5 standoffs from the module's overhang to the plate.** Rev C's two are H8 and H9 on the tongue, 20 mm from its end. H5 and H6 are 3.5 mm in from the far edge and
  42.5 mm apart: H5 between TX OUT and REF IN, H6 between REF OUT and RX IN. H7 is in the middle of the overhang
  (Prompt 85), at (104.5, 50.5) in the table below: south of OUT4's and OUT5's jacks, 39 mm past the FMC's holes. They are 2.7 mm, plated and
  grounded, like the FMC's four, so the same screws and standoffs fit all nine. Nothing stands within 3.2 mm of either
  on either face, so a hex standoff of up to 5 mm across flats fits (its corners reach 2.9 mm). Round all nine holes,
  on both faces, no copper but ground within 3.2 mm of the centre (a DRC rule), so a standoff's corner, a screw's head
  or a washer up to 6 mm bears on solder mask over ground or bare board, never over another net.
- **The standoff's length is measured, not assumed**: the height of the module's underside above the plate at its far
  end, with the module mated and its four FMC screws tight. It is the FMC's 10 mm stack, plus the carrier's thickness,
  plus the carrier's height above the plate, so it differs from carrier to carrier. Build it from male-female M2.5 hex
  standoffs, and washers to shim, so that it just touches the plate before its screw is tightened. A standoff too long
  or too short bends the board as much as the cable it is there to stop.
- **Screws**: M2.5 x 5 or 6 mm from the top, pan head (5.0 mm) or socket head (4.5 mm).
- **Metal standoffs**: the holes are ground, and the standard grounds its standoffs. A metal plate then joins the
  module's ground to the carrier's through the plate as well; a plastic or wooden plate adds no second path.
- **Tighten each SMA with the jack's body held** (a second wrench, or a hand on the board's far end), so that the
  torque stays out of the board.
- **On the roof** the box's floor is the plate: the same five holes, the same standoffs (`docs/ROOF_AND_LAB.md`
  section 5).
- **A printed holder under the jacks** (Prompt 86) can take the push of a wrench where it goes in. On the back, each
  vertical jack's 9.6 mm square holds nothing but its own five legs: the placer keeps every part off it on both
  faces. The routed board's vias there are filled and capped, so they are flat under the mask.
  - **A boss under each jack past the carrier's edge**, about 9 mm square, standing on the board between the legs. It
    needs a pocket for each leg: 4 mm across and as deep as the legs come through (measure it; about 3 mm on a
    1.6 mm board), at the centre and at +-2.54 mm in x and y.
  - **Posts at H5 to H9**, the same height as the bosses: the holder screws on with the board.
  - **Other bare places on the back** past the carrier: a strip along the north edge, 1.0 mm wide at the narrowest
    (x 124 to 148) and 3 to 10 mm elsewhere; a band from y 50.6 to 58.7 between x 77 and 108 (the demodulator lines'
    lane, which keeps parts off both faces); and x 100 to 108 from y 40 to 60. Along the south edge, IN2's
    front end stands west of its jack on both faces.
  - The six jacks over the carrier (x 38 to 70) cannot be reached from below: the FMC's standoffs at x 65.5 hold
    them.

  Viewed from the top, x from the board's FMC end and y from the long edge on the transmit antenna's side (TX OUT
  is at y 6, RX IN at y 62.5). The holder sees them mirrored.

  | | x, mm | y, mm |
  |---|---|---|
  | jacks past the carrier's edge: IN5 (J1050), IN6 (J1060) | 86, 102 | 22.5 |
  | IN2 (J1020), along the south edge (rev C has no IN3) | 87 | 63.6 |
  | rev C's CLK (J1540), PPS (J1550), on the tongue | 177.5 | 20.2, 48.3 |
  | OUT3 (J1130), OUT4 (J1140), OUT5 (J1150) | 86, 102, 118 | 38.5 |
  | H7 | 104.5 | 50.5 |
  | H5, H6 | 164.5 | 13.0, 55.5 |
  | H8, H9, on the tongue | 193 | 17.0, 51.5 |
  | the FMC's two holes nearest the overhang | 65.5 | 6.7, 63.25 |
  | the carrier's edge, the main board's edge, the tongue's end | 76.5, 168.0, 213.0 | |

Then power: the ZedBoard or the ZC706 first (no EEPROM needed), VADJ at 2.5 V (the ZedBoard's constraints use LVDS_25; 1.8 V only on a carrier whose constraints are written for
it. On a ZedBoard this is the jumper VADJ SELECT, J18: look at it, and measure VADJ at C400 before anything else), the jack unplugged: the
carrier's 12 V now feeds the bus through U200.

- **The rails that follow VADJ come up**: 2V5 2.44 to 2.51 V, N2V5 -2.60 to -2.40 V, 3V3_CMP 3.23 to 3.37 V. The back is out of reach now: the first two are
  also at D1000 (top, at (29.5, 32.5)), pin 2 and pin 1; 3V3_CMP is the program's telemetry channel 5.
- **"Rails good" goes high** (RAILS_PG: about 3.3 V at R209's pad at (50.6, 60.5); its other pad is always 3.3 V), and with it the translators that carry SPI and I2C.
  If it stays low, nothing the carrier writes reaches the module: measure each TPS7A94's FB_PG pin (FB_5V0_RX,
  FB_5V0_TX, FB_5V0_A, FB_2V5, FB_5V0_OUT, at the 12.4 k resistors); each reads about 0.23 V with its rail up
  and the trip is 0.19 to 0.21 V (DESIGN_NOTES.md 2.3).
- **Software waits 0.5 s after "rails good" before it sets the DAC60508s' gain.** The regulators reach 87 % fast
  and the rest slowly, and the DACs need 5V0_A at 5.0 V for their gain of two; earlier, they raise their reference
  alarm and hold every output at 0 V until it is cleared (DESIGN_NOTES.md 2.3).
- **The fan runs before the PA is enabled, and it blows across the card**, along its short dimension: 2 m/s or more. Along the card's length it takes 3 m/s or more.
  - **Where to put it:** a 60 to 80 mm fan close beside the long edge on TX OUT's side (y 0 in the table above), blowing toward the opposite long edge, its middle at about x 150. The power amplifier U770 stands
    there, at (150, 6), at the top edge near the antenna jacks. The air should pass over both faces of the board. Full speed.
  - **Why:** the PA's ground lead is rated to 85 C. Computed with everything on, 12 V, a 25 C room (`sim/thermal.py`, 2026-12-28, the first run on the board's real T outline):

    | air | the PA's lead |
    |---|---|
    | **across the card**, 2 m/s | **74 C** |
    | across the card, 3 m/s | 70 C |
    | along the card, 2 m/s | 87 C: over |
    | along the card, 3 m/s | 82 C |
    | still | about 103 C: over |

    About 14 W is dissipated on the board. Watch the PA's thermistor (channel 13, on the back right under the PA) for the first minutes with PA_EN high.
    Computed with everything on and air at 25 C (`sim/thermistors.py`): 71 C with 2 m/s across the card, 84 C with 2 m/s along it, 99 C in still air. The PA's lead is 3 to 4 C warmer and may reach 85 C: **switch the PA off when channel 13 passes 80 C.**
- **The 12 V current** (typical figures, `docs/MODEL_CHECKS.md` and `sim/circuit/power_heat.py`): rev C as the radio alone about 1.0 A with the PA and an 80 mA fan on, about 0.77 A with both off. The station clock and its regulators add 0.17 A, the tone 0.11 A more:
  **1.28 A, 15.4 W, with everything on, past what U200 may allow**; with every part at its maximum 1.56 A. Six outputs held high add 0.3 A more. **Run a fully used card from 12 V at its DC jack** (U200 limits at 1.25 A, 1.1 A at the least). Measure it on the carrier's side if its 12 V can be measured; otherwise from telemetry
  channel 9.
- **Telemetry**: the ADS7953 (U1220) reads 0 to 2.475 V, its reference the 2.5 V rail through 10 ohm. **It reads
  nothing until VADJ is up**, because its reference is a VADJ rail. Expected, by its dividers (`gen/blocks2.py`
  housekeeping):

| channel | what | divider | expected |
|---:|---|---|---|
| 0 | VCXO_VC, the VCXO's control | 1/2 | half the control voltage |
| 1, 2 | RXDET_V, TXDET_V, the log detectors | none | the detector's output (AD8317): dBm at its pin = 15 (16 at 5.8 GHz) less 1 dB for each 22 mV. The pin stands 18 to 22 dB under the demodulator, 23 to 33 dB under the TX jack (26, 27, 30, 32 and 30 at 5.0, 5.25, 5.5, 5.8 and 6.0 GHz; computed, `docs/DESIGN_NOTES.md` 19.22) |
| 3 | 12V_BUS | 10k of 61k | about 1.97 V at 12.0 V |
| 4 | 5V0_A | 1/3 | about 1.70 V |
| 5 | 3V3_CMP | 1/2 | about 1.65 V |
| 6, 7 | 5V0_RX, 5V0_TX | 1/3 | about 1.66 V |
| 8 | 8V0_PA | 1/4 | 0 V with PA_EN low, 2.0 V with it high |
| 9 | the FMC eFuse's current (ILM, 2.67 k) | none | 0.48 V per A (0.18 mA per A on ILM: DESIGN_NOTES.md 1.1a) |
| 10 | the jack eFuse's current (ILM, 1.33 k) | none | 0.24 V per A |
| 11, 12 | the mast feeds' currents (ILM, 6.65 k) | none | 0 with the feeds off (their rest) |
| 13 to 15 | the PA's, the demodulator's and the oscillators' thermistors (10 k NTC under 10 k to the reference) | | about 1.24 V at 25 C, falling as they warm |

- **The fan** (J1400): on from power-up; writing GPIO0 low turns it off (DESIGN_NOTES.md 19.5).

**The ZedBoard first** (`gateware/bringup/README.md`, "At the bench"): Linux on it with ssh, `clfmc_io` compiled there, the bitstream loaded. The PC needs Python 3 and ssh.

**By program** (since 2026-12-24; run against a simulated board only, `gateware/bringup/README.md`). On a ZedBoard with the bitstream of `gateware/bringup/zedboard/`:

- `clfmc.py --host root@zedboard check` does the telemetry above, the expanders, the EEPROM, the converter's patterns, the threshold converters, all fifteen comparators,
  both oscillators and the receive synthesizer. It transmits nothing. It stops at the first fault and names the parts to look at.
- `clfmc.py --host root@zedboard selftest --load`, with **a 50 ohm load on TX OUT**: the transmitter, the self-test path, both attenuators, the VCXO's gain, the carrier
  loop in the FPGA, every transmit pair, and the analog loop.
- `clfmc.py --host root@zedboard acceptance --load [--jack]`: all of that, then section 3 connector by connector; it says what to plug in. **Take the DC jack and `--jack` for rev C:** the last part takes up to 1.28 A at 12 V, more than the carrier's fuse on the card (U200) is sure to give.
- **A threshold is meant at the comparator, which sits at the tap between two 24.9 ohm resistors.** With the input's 50 ohm on, the tap has half of the jack's voltage.
- **Which edge of the converter's clock carries which channel** is found from the converter's own test patterns, not assumed.
- **The trims rest at 0.5 V, not at 0 V**: at 0 V each pulls the modulator's bias down by 0.04 V (`docs/DESIGN_NOTES.md` 6.3).
- **The modulator's carrier leak is trimmed before any point is judged** (since 2026-12-29). At 5.8 GHz the ADL5375 lets about -21 dBm of carrier through whatever the pattern (its figure 9): half a step of the grid.
  `selftest` finds it from two opposite points, takes it away with the four trims, and keeps their volts and the temperature (`Module.nulled`). **Trim after the board is warm, at the frequency of the link, and again when the
  temperature has moved by 10 C**: a tenth of a step is back by then, which the 3 x 3 grid can bear and the 5 x 5 cannot for long (computed, `sim/concept/NOTES.md` section 6).
- **What the program does not see:** the LEDs, REF OUT's level and REF IN passed on to REF OUT, the FPGA's second clock GBTCLK0 (the bring-up gateware has no transceiver), the edges of the clean CLK and PPS, the spectrum at TX OUT, the sensitivity at RX IN, the edges of OUT0 to OUT5 and heat. Those stay for the scope, the analyser and the hand.

**Calibrating the comparators' windows: `clfmc.py --host root@zedboard --jack --load windows FILE`**, and part of `acceptance` (2026-12-28; run against the simulated board only: there it finds every comparator's zero within 2 mV and its slope within 2 % at the self-test's weak signal). It does the steps below through the card's own transmitter, all nine comparators at once, tries the result on 25 points of the grid and writes the codes to FILE, with the four trims' volts and the temperature they were found at.

The same by hand, and why: every window comparator, U900 to U907, and the sign comparator U908 is swept on **its own** threshold DAC. One sweep shared by all, or the
ADC's reading of the arms' offsets, does not find the windows: the legs' common level differs by about 21 mV (one sd) from board to board, and the ADC sees only the difference of the legs. All figures are simulated (`sim/circuit/baseband_mc.py`, 200 000 boards).

1. Let the board warm up with the fan on. VADJ up, the comparators and the arms on.
2. **Carrier off** (nothing on RX IN, the attenuator at 31.75 dB). Every leg now rests at its common level, about 2.4 V.
3. For the first comparator, step its DAC through 2.4 V, one code (1.2 mV) at a time, until its output turns. Wait at least 5 ms after each step: the threshold pin has 1 kohm and 1 uF, 1 ms. Average several crossings, from both sides, since the
   comparator has 2 mV of hysteresis. Write down the code, t0.
4. **A known signal of one step on that comparator's axis**, at the level of the link. For I the locked idle is one step by itself. For Q hold a message one step out on Q. The ADC gives the step's size: its reading less its reading with the carrier off.
5. Sweep the same DAC again and write down the code, t1.
6. Set the threshold to t0 + e x (t1 - t0), where e is the window's edge in steps from zero. On I, where the idle stands at 1: 0.5 and 1.5 for the 3 x 3 grid, and -0.5 and 2.5 as well for the 5 x 5. On Q: -0.5 and 0.5, and -1.5 and 1.5 as well.
7. Repeat steps 3, 5 and 6 for each of the other comparators, each on its own DAC.
8. Keep the codes with the board's number, the level, the carrier frequency and the thermistors' readings. Sweep again when the board's temperature has moved by 20 C or the level is another.

| the farthest window edge, 99 % of boards, in steps | nothing calibrated | the arm's offset by the ADC only | each comparator swept | and 20 C later |
|---|---|---|---|---|
| full size (450 mV a step), 3 x 3 | 0.14 | 0.14 | 0.00 | 0.01 |
| full size (300 mV), 5 x 5 | 0.22 | 0.21 | 0.01 | 0.02 |
| a peak of -42 dBm (800 m), 3 x 3 | 0.60 | 0.58 | 0.02 | 0.05 |
| a peak of -42 dBm (800 m), 5 x 5 | 0.96 | 0.94 | 0.05 | 0.09 |

(A window edge half a step off lies on a grid point.)

## 3. Each connector once

`clfmc.py acceptance` does the logic of these rows and says what to plug in. What it cannot do yet needs a line of Python with its `Module` class (`gateware/bringup/README.md`): a carrier that
stands for an analyser, an input's threshold left at a value, REF_SEL left high, both feeds on at once.
**Switch a mast feed off before its cable goes on or off.** Many dish feeds are a short for DC. Rev C bears one plugged on to a live feed (D1351, `sim/circuit/mast_feed.py`); rev B has no such diode, and its switch may die of it. **The program switches both feeds off when it ends, whatever ended it; pulling the carrier's bitstream does not.** **The mast feeds have a lockout of their own in rev C** (R1390, R1391 at both eFuses): off above 17.0 to 17.6 V in the jack, on again below 15.4 to 16.0 V (computed from the data sheet's limits). Rev B has none, and there a supply over 17 V would go on to the antennas' cables;
the program still refuses to switch one on unless the module is running from the jack, which means that the jack's voltage is in range.

The limits are the README's connector table; the reasons, DESIGN_NOTES.md 14.

**The receive attenuator U820 is set before a signal reaches RX IN** (2026-12-28; computed from the data sheets and the chain as laid, `sim/circuit/rx_levels.py`). It wakes at 31.75 dB.

| the strongest signal at RX IN | U820 at least |
|---|---|
| up to -30 dBm | 0 dB |
| up to -20 dBm | 10 dB |
| up to -10 dBm | 20 dB |
| up to +16 dBm, the first amplifier's maximum | **31.75 dB** |

- **The comparators' inputs give way first.** The TLV3801 takes its supply + 0.3 V, so 3.6 V (its data sheet, 6.1). At -20 dBm with 0 dB a leg of an arm reaches about 4.0 V. It passes 3.6 V at about -26 dBm with 0 dB and at about -6 dBm with 20 dB.
- **The demodulator comes second:** +15 dBm at most. At +16 dBm in the jack, 20 dB leave it no margin at the worst corner (+15.1 dBm), 23 dB about 2 to 3 dB. But at 23 dB the comparators still see about 4.0 V; at 31.75 dB they see 3.4 V.
- So the older rule, "at least 20 dB set at U820 before anything over -20 dBm reaches the receive jack", is not enough by itself: it allows 0 dB at -20 dBm, and 20 dB at +16 dBm. **The program guards the demodulator only** (it refuses to go under 20 dB above about -23 dBm at the jack).

| connector | test |
|---|---|
| REF IN | 10 MHz, +7 dBm sine, then 3.3 V logic from 50 ohm, its threshold set to the middle of each: the transmit synthesizer locks to it with REF_SEL high. On a scope, the squared output's jitter on sines of +4, +7 and +10 dBm (not more: +13 leaves the comparator's specified range) against the logic: about 10, 7, 5 and 1 ps rms are expected if the comparator's noise is 0.3 mV (est., `docs/TIME_TRANSFER.md` section 5) |
| REF OUT | into 50 ohm on a scope: about 1.6 V p-p at the reference's frequency |
| TX antenna | through 30 dB or more into a spectrum analyser: the carrier at the synthesizer's frequency, its level with the attenuator's setting. **The bias tee off** (it rests off) |
| RX antenna, first with nothing sent | `clfmc.py selftest` looks for this itself: with the transmitter off, RXDET_V reads under -30 dBm at 0 dB and at 31.75 dB of attenuation. More is an oscillation of the receiver's own amplifiers (near 800 MHz through their shared supply, `docs/DESIGN_NOTES.md` 19.21) or a real signal. Once each with the jack open, shorted and on its antenna: 0.8 GHz is outside the antenna's band, and it can be anything there |
| RX antenna | a signal generator at -60 dBm: RXDET_V moves with it; the arms and the ADC see the beat. **Never above -30 dBm, unless the attenuator was just set by the table above**: the programs leave it anywhere from 20 to 0 dB. At 0 dB a signal over about -25 dBm drives the comparators' inputs past their rating, and one over about -17 dBm the demodulator (the 3 dB pad before it does not prevent that: DESIGN_NOTES 19.19). Never above +16 dBm at all |
| both antenna jacks, with a network analyser (once, on the first board) | 4.9 to 6.0 GHz, its power -30 dBm or less, the board on, U820 at 31.75 dB, the PA on with the modulator muted: what each jack returns. Computed for the board as laid: RX IN -16 dB at 5.25 GHz and -11 dB at 5.8, TX OUT -8 and -10 dB. This is one half of the echo that an antenna's cable makes (`docs/DESIGN_NOTES.md` 19.23); the antenna's own return is the other: measure that too, at the end of its cable. More than 3 dB worse than computed on every board: C1350, C1300 or L811 is not what the bill says |
| IN0 to IN6 | a pulse generator, **-2 to +5 V with the termination on, -1 to +2.5 V with it off**: each comparator fires at the threshold its DAC sets, both ways; a 3.3 V pulse per second on IN2. Then a pair joined (IN0 and IN1) from a differential source |
| OUT0 to OUT5 | into 50 ohm (and then 20 m of cable): about 4.8 V into 50 ohm, an edge under 4 ns, low at power-up, while the FPGA is unconfigured and while its enable is low (OUT_EN for OUT0 to OUT3, OUT4_EN, OUT5_EN; the transmitter's inhibit does not touch them in rev C) |
| DC jack and the mast feeds | a **12 V** supply in the jack (plugged in, then switched on) and a 33 ohm, 10 W resistor on the RX antenna jack through a DC-pass tee, 0.36 A: the feed switches on from software, and its eFuse limits at 0.5 A. The transmit feed's choke L1301 is not fitted: test that eFuse at its output (C1302) with the load there. **Then the jack's diode D350** (on the back, between the jack and U350): with the card running and 33 ohm, 10 W on each feed (0.36 A at 12 V; the limit may trip from 0.425 A on; the transmit one at C1302), its case temperature after ten minutes. Over 100 C: keep the feeds under 0.25 A each (DESIGN_NOTES 19.11) |
| CLK, PPS (rev C's tongue) | into 50 ohm on a scope, OUT4 and OUT5 driven by the FPGA: **CLK OUT about 1.6 V** (one output of 50 ohm, computed; 3.3 V into an open input), **PPS OUT about 2.4 V** (three joined, 20 ohm), each edge on the station clock's; nothing while ST_EN is off. The acceptance run counts their pulses, but sees no edge. **Never into a short:** the LMK00105's sheet gives no rating for a shorted output |
| **the turnaround**, by the card's own ring | `clfmc.py turnaround --load`, with a bitstream whose core has the clockless table (`FAST`, `gateware/bringup/README.md`): the answer goes back into the receiver, and half the ring's period is once round the card. It names a comparator or a transmit pair that is late by 0.25 to 0.35 ns or more. **From jack to jack:** `turnaround NS --load` with a cable of NS nanoseconds and 40 dB of pads from TX OUT to RX IN; 11.9 ns expected on a ZCU102, 9.9 to 15.1 possible (computed). On a ZedBoard 11.8 to 12.5 ns and that board's own wires, there and back, which nobody has measured (some 1 to 3 ns): its chip takes 6.2 to 6.9 ns of it, by rev A's ratio to the tools' 10.35. Simulated only |
| T/R switch: ANT, TX, RX | a carrier of 0 dBm at 5.8 GHz: ANT to RX at rest, ANT to TX while transmitting, the open way 30 dB down or more. **+27 dBm at most**, the switch's own limit while it is thrown with power on (HMC8038's data sheet, 85 C; +24 at 105 C) |
| the station's three supplies | with a meter, the program holding ST_EN and TONE_EN up: 3V3_ST at FB1510, 3V3_DRV at C1565, 3V3_TONE at C1665, each 3.2 to 3.4 V. The program sees only that they call themselves good |
| REF IN to REF OUT | 10 MHz into REF IN with RO_SEL high: the same 10 MHz at REF OUT |
| GBTCLK0 | 250 MHz at the FPGA's transceiver clock pin, with a bitstream that has one (`gateware/timing/zcu102`) |
| fan | a 3- or 4-pin PC fan: it starts at power-up, stops on GPIO0 low. **Its plug does not go onto J1400 while a cable is on REF OUT** (3.8 to 4.4 mm are free between the DC jack and the cable's nut, by the drawings; a 4-pin plug is 5.8 mm wide, a 3-pin one 4.8): join it with single 2.54 mm jumper leads, pin 1 to ground |
| the comb in the receiver | the station clock on, the tone gate off (TONE_EN low), 50 ohm on RX IN, the attenuator at 0 dB, the receiver tuned 100 kHz from 5.25 GHz and then from 5.75 GHz: the beat's size with ST_EN on against ST_EN off. The 250 MHz's 21st and 23rd harmonics fall on the two carriers, and vias of that clock stand 0.65 mm from the T/R switch's receive line. A steady leak 40 dB under the signal moves the phase by 0.3 ps at most (computed) |
| the station clock's supply | the voltage across C1500 (U1500's input) with everything on: **3.57 V or more.** It is computed as 3.57 V at the worst corner and about 3.65 V typically. Under 3.54 V the regulator may drop out and pass the converter's ripple to the clock |
| the transmit monitor | its mixer U1720 hangs on the ANT line through 499 ohm. **Leave the tone's supply on through a whole run:** switching it may step the carrier's phase at the ANT jack by up to 0.6 ps (computed). Its outputs stand at about 2.5 V, under the 3.1 V of its data sheet: see whether the reading follows the attenuator in even steps. **A risk:** the pilots bring its LO input to -8.8 dBm at the usual transmit setting (computed), and its data sheet asks for -6 dBm; its gain is shown flat down to -12 dBm at 1.8 GHz only. Try pilots at more power if the reading is weak or uneven |
| the calibration tone's two lines, **on every board** | `clfmc.py acceptance` measures both. By hand: the tone on, RX IN with 50 ohm, the attenuator at 0 dB, the receiver tuned beside 5.25 GHz and then beside 5.75 GHz: the size of each line. About -84 and -85 dBm at the receiver are expected at 50 % duty, -86 and -88 at the gate's typical 49 % (computed). They vanish at 47.6 % and 47.8 %, and the clock parts' sheets allow 45 to 55 %. If one is missing, use the even harmonics at 5.0, 5.5 or 6.0 GHz as the carrier pair: they are strong when the odd ones are weak |
| the LO's push by the mute | TX OUT against the other card or a counter, TX_ON thrown at 1 kHz, once with TX_ENABLE following it and once with TX_ENABLE held high and a zero baseband: the frequency and the phase after each slot. Rev A: 7 to 16 ppb while the modulator was off (`docs/TIME_TRANSFER.md`) |

- **The transmitter in the card's own receiver** (DESIGN_NOTES 19.3 and 19.11): the self-test measures it, the transmitter into its load, 0.1 MHz from the receiver's carrier. It closes U1680 alone, then U780 alone, and the
  beat must fall by 6 dB or more each time (12 to 20 are expected): a switch that does not answer shows as no change. Then both are closed, and what is left must be 60 dB down or more. **69 to 72 dB are expected, and they come through the air over the card**
  (computed, `sim/field/air_leak.py`), not through the switches, which alone would leave 89 to 106. A link of 1 km asks for 74 (3 x 3) or 85 (5 x 5) with its carriers 500 MHz apart, 60 or 71 with 900, and 7 to 11 dB less with `quiet.v`.
  **Under 60**: move the load on TX OUT and its cable, put 50 ohm on RX IN, look for a lid or a hand close above the jacks. For a link the card stays in the second state (`apart()`: CAL_RX_ARM set, CAL_ON
  high, TONE_EN low, U780 to its detector). R801 stays on. L1301 is not fitted, which takes the transmitter off the feeds'
  copper (DESIGN_NOTES 19.11, the bias tees); if it is fitted later for a masthead device, measure again.

Then `docs/EXPERIMENT_SETUP.md` section 2: one module answering itself through its self-test path.
