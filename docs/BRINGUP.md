# First power-up of a rev B board

A checklist for the first board back from JLCPCB, before it is used for anything (CLAUDE_PCB.md's "a bring-up
plan, a connector test each"; DESIGN_NOTES.md 19.2 row 20). It comes before `docs/EXPERIMENT_SETUP.md` section 2,
which starts at "one module answering itself". It is a **draft written from the design files (2026-12-09)**, not
from a board. Each expected figure names where it comes from; correct it here when the bench disagrees.

## 0. Before any power

- **Look.** JLCPCB's X-ray of the FMC connector (ordered: `docs/ORDER_NOTES.md`). Every part that fits turned round
  has a pin-1 or cathode mark on the silkscreen (`tools/silk_marks.py`): check the chips, diodes and the LEDs
  against them.
- **No rail shorted to ground.** Measure each rail at its capacitor (the ground pad beside it) with an ohmmeter.
  Compare the boards with each other rather than with a number: the loads differ rail by rail.

| rail | capacitor (face) | made by |
|---|---|---|
| 12V_BUS | C205 (back) | the FMC's or the jack's eFuse (U200, U350) |
| 5V5_SW, 3V8_SW | C323, C333 (top) | the two TPS62933F (U320, U330), 2.1 MHz |
| 8V0_PA | C212 (top) | TPS7A4700 (U210), off until PA_EN |
| 5V0_RX, 5V0_TX, 5V0_A | C225, C235, C245 (top) | TPS7A94 (U220, U230, U240) |
| 2V5 | C255 (top) | TPS7A94 (U250), only with the carrier's VADJ |
| 3V3_PLL_RX, 3V3_PLL_TX, 3V3_A, 3V3_D | C261, C271, C281, C291 (back) | TPS7A2033 (U260 to U290) |
| 3V3_CMP | C302 (back) | TPS7A2033 (U300), only with VADJ |
| 1V8_ADC | C312 (top) | TPS7A2018 (U310) |
| N2V5 | C343 (back) | LM27761 (U340), only with VADJ |

- **The identity EEPROM** before the board first goes on a ZCU102: a blank one gets 0 V of VADJ there
  (`docs/FRU_EEPROM.md`). The ZC706 and the ZedBoard do not read it.

## 1. From the DC jack alone, no carrier

A 12 V bench supply into J350 (centre positive), its current limit at 1 A, plugged in first and switched on second (a live plug
rings: DESIGN_NOTES.md 19.12). The eFuse turns on above about 10.5 V at
the jack and locks out above about 17.5 V (DESIGN_NOTES.md 1.1a, 14, 19.12).

- **Expected current: about 0.55 to 0.65 A** (est.: the model's 933 mA from 12 V, `docs/MODEL_CHECKS.md`, less the
  PA's 144 mA, as PA_EN rests low, and about 150 mA for the three rails that wait for VADJ; less again while the
  synthesizers are not programmed; 80 mA of it is a fan on J1400, which runs from power-up).
- **The rails, at their capacitors** (the ranges are the model's, with each regulator's tolerance):

| rail | expected |
|---|---|
| 12V_BUS | the supply less about 0.5 V (the SS34 and the eFuse) |
| 5V5_SW | 5.38 to 5.66 V |
| 3V8_SW | 3.70 to 3.88 V |
| 5V0_RX, 5V0_TX | 4.91 to 5.05 V |
| 5V0_A | 5.02 to 5.18 V |
| 3V3_PLL_RX, 3V3_PLL_TX, 3V3_A, 3V3_D | 3.23 to 3.37 V |
| 1V8_ADC | 1.76 to 1.84 V |
| 8V0_PA | 0 V (PA_EN low) |
| 2V5, N2V5, 3V3_CMP | 0 V: they follow the carrier's VADJ (CMP_EN) |

- **The LEDs** are on from power-up (LED_EN pulled up) until software turns them off; the power LED at least
  should light.
- **Feel for heat** in the first minute: the regulators and the buck converters. Nothing should be hot with the PA
  off.

## 2. On a carrier

**Mount it first, the far end on its own standoffs** (DESIGN_NOTES.md 19.2 row 26). The first 76.5 mm of the module
stand on the carrier, on the FMC's four M2.5 standoffs. The other 91.5 mm reach past the carrier's edge and carry the
radio, both antenna jacks, REF IN, REF OUT, seven of the thirteen input and output jacks, the DC jack and the fan
header. Held only at the connector end, a cable's pull or a wrench on a jack bends the board at the FMC connector.

- **One flat base plate under both** (acrylic, plywood or aluminium, larger than the carrier and the module together).
  The carrier stands on it on its own feet or standoffs, screwed down through its mounting holes.
- **Three M2.5 standoffs from the module's overhang to the plate.** H5 and H6 are 3.5 mm in from the far edge and
  42.5 mm apart: H5 between TX OUT and REF IN, H6 between REF OUT and RX IN. H7 is in the middle of the overhang
  (Prompt 85), at (104.5, 50.5) in the table below: south of OUT4's and OUT5's jacks, 39 mm past the FMC's holes. They are 2.7 mm, plated and
  grounded, like the FMC's four, so the same screws and standoffs fit all seven. Nothing stands within 3.2 mm of either
  on either face, so a hex standoff of up to 5 mm across flats fits (its corners reach 2.9 mm). Round all seven holes,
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
- **On the roof** the box's floor is the plate: the same three holes, the same standoffs (`docs/ROOF_AND_LAB.md`
  section 5).
- **A printed holder under the jacks** (Prompt 86) can take the push of a wrench where it goes in. On the back, each
  vertical jack's 9.6 mm square holds nothing but its own five legs: the placer keeps every part off it on both
  faces. The routed board's vias there are filled and capped, so they are flat under the mask.
  - **A boss under each jack past the carrier's edge**, about 9 mm square, standing on the board between the legs. It
    needs a pocket for each leg: 4 mm across and as deep as the legs come through (measure it; about 3 mm on a
    1.6 mm board), at the centre and at +-2.54 mm in x and y.
  - **Posts at H5, H6 and H7**, the same height as the bosses: the holder screws on with the board.
  - **Other bare places on the back** past the carrier: a strip along the north edge, 1.0 mm wide at the narrowest
    (x 124 to 148) and 3 to 10 mm elsewhere; a band from y 50.6 to 58.7 between x 77 and 108 (the demodulator lines'
    lane, which keeps parts off both faces); and x 100 to 108 from y 40 to 60. Along the south edge, IN2's and IN3's
    front ends stand west of their jacks on both faces.
  - The six jacks over the carrier (x 38 to 70) cannot be reached from below: the FMC's standoffs at x 65.5 hold
    them.

  Viewed from the top, x from the board's FMC end and y from the long edge on the transmit antenna's side (TX OUT
  is at y 6, RX IN at y 62.5). The holder sees them mirrored.

  | | x, mm | y, mm |
  |---|---|---|
  | jacks past the carrier's edge: IN5 (J1050), IN6 (J1060) | 86, 102 | 22.5 |
  | IN2 (J1020), IN3 (J1030), along the south edge | 87, 110 | 63.6 |
  | OUT3 (J1130), OUT4 (J1140), OUT5 (J1150) | 86, 102, 118 | 38.5 |
  | H7 | 104.5 | 50.5 |
  | H5, H6 | 164.5 | 13.0, 55.5 |
  | the FMC's two holes nearest the overhang | 65.5 | 6.7, 63.25 |
  | the carrier's edge, the board's far end | 76.5, 168.0 | |

Then power: the ZedBoard or the ZC706 first (no EEPROM needed), VADJ at 2.5 V (the ZedBoard's constraints use LVDS_25; 1.8 V only on a carrier whose constraints are written for
it), the jack unplugged: the
carrier's 12 V now feeds the bus through U200.

- **The rails that follow VADJ come up**: 2V5 2.44 to 2.51 V, N2V5 -2.60 to -2.40 V, 3V3_CMP 3.23 to 3.37 V.
- **"Rails good" goes high** (RAILS_PG, at R209: about 3.3 V), and with it the translators that carry SPI and I2C.
  If it stays low, nothing the carrier writes reaches the module: measure each TPS7A94's FB_PG pin (FB_5V0_RX,
  FB_5V0_TX, FB_5V0_A, FB_2V5, FB_5V0_OUT, at the 12.4 k resistors); each reads about 0.23 V with its rail up
  and the trip is 0.19 to 0.21 V (DESIGN_NOTES.md 2.3).
- **Software waits 0.5 s after "rails good" before it sets the DAC60508s' gain.** The regulators reach 87 % fast
  and the rest slowly, and the DACs need 5V0_A at 5.0 V for their gain of two; earlier, they raise their reference
  alarm and hold every output at 0 V until it is cleared (DESIGN_NOTES.md 2.3).
- **The fan runs before the PA is enabled.** The PA's ground lead is rated to 85 C; at 2 m/s across the card it
  reaches about 82 C, at 3 m/s about 78 C, in still air about 100 C (est., `sim/thermal.py`). Put the fan close, at
  full speed, and watch the PA's thermistor (channel 13) for the first minutes with PA_EN high.
- **The 12 V current** (typical figures, `docs/MODEL_CHECKS.md`): 0.75 A with the PA off and no fan, 0.89 A with the PA on, 0.97 A with an 80 mA fan as well; with every
  part at its maximum 1.17 A, over the FMC's 1 A. Six outputs held high add 0.3 A more. Run a fully used card from its DC jack (U200 limits at 1.25 A, 1.1 A at the least). Measure it on the carrier's side if its 12 V can be measured; otherwise from telemetry
  channel 9.
- **Telemetry**: the ADS7953 (U1220) reads 0 to 2.475 V, its reference the 2.5 V rail through 10 ohm. **It reads
  nothing until VADJ is up**, because its reference is a VADJ rail. Expected, by its dividers (`gen/blocks2.py`
  housekeeping):

| channel | what | divider | expected |
|---:|---|---|---|
| 0 | VCXO_VC, the VCXO's control | 1/2 | half the control voltage |
| 1, 2 | RXDET_V, TXDET_V, the log detectors | none | the detector's output (AD8317) |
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

**By program** (since 2026-12-24; run against a simulated board only, `gateware/bringup/README.md`). On a ZedBoard with the bitstream of `gateware/bringup/zedboard/`:

- `clfmc.py --host root@zedboard check` does the telemetry above, the expanders, the EEPROM, the converter's patterns, the threshold converters, all sixteen comparators,
  both oscillators and the receive synthesizer. It transmits nothing. It stops at the first fault and names the parts to look at.
- `clfmc.py --host root@zedboard selftest --load`, with **a 50 ohm load on TX OUT**: the transmitter, the self-test path, both attenuators, the VCXO's gain, the carrier
  loop in the FPGA, every transmit pair, and the analog loop.
- `clfmc.py --host root@zedboard acceptance --load [--jack]`: all of that, then section 3 connector by connector; it says what to plug in.
- **A threshold is meant at the comparator, which sits at the tap between two 24.9 ohm resistors.** With the input's 50 ohm on, the tap has half of the jack's voltage.
- **Which edge of the converter's clock carries which channel** is found from the converter's own test patterns, not assumed.
- **The trims rest at 0.5 V, not at 0 V**: at 0 V each pulls the modulator's bias down by 0.04 V (`docs/DESIGN_NOTES.md` 6.3).
- **What the program does not see:** the LEDs, REF OUT, the spectrum at TX OUT, the sensitivity at RX IN, the edges of OUT0 to OUT5 and heat. Those stay for the scope, the analyser and the hand.

## 3. Each connector once

The limits are the README's connector table; the reasons, DESIGN_NOTES.md 14.

| connector | test |
|---|---|
| REF IN | 10 MHz, +7 dBm sine, then 3.3 V logic from 50 ohm, its threshold set to the middle of each: the transmit synthesizer locks to it with REF_SEL high. On a scope, the squared output's jitter on the +7 and +13 dBm sines against the logic: about 14, 7 and 1 ps rms are expected if the comparator's noise is 0.3 mV (est., `docs/TIME_TRANSFER.md` section 5) |
| REF OUT | into 50 ohm on a scope: about 1.8 V p-p at the reference's frequency |
| TX antenna | through 30 dB or more into a spectrum analyser: the carrier at the synthesizer's frequency, its level with the attenuator's setting. **The bias tee off** (it rests off) |
| RX antenna | a signal generator at -60 dBm: RXDET_V moves with it; the arms and the ADC see the beat. Never above +16 dBm |
| IN0 to IN6 | a pulse generator, -2 to +5 V: each comparator fires at the threshold its DAC sets, with the termination on and off; a 3.3 V pulse per second on IN2. Then a pair joined (IN0 and IN1) from a differential source |
| OUT0 to OUT5 | into 50 ohm (and then 20 m of cable): about 4.8 V into 50 ohm, an edge under 4 ns, low at power-up, while the FPGA is unconfigured and while the transmitter is inhibited |
| DC jack and the mast feeds | a 12 V supply in the jack and a 50 ohm load on the RX antenna jack through a DC-pass tee: the feed switches on from software, and its eFuse limits at 0.5 A. The transmit feed's choke L1301 is not fitted: test that eFuse at its output (C1302) with the load there. **Then the jack's diode D350** (on the back, between the jack and U350): with the card running and a 24 ohm load on each feed (0.5 A; the transmit one at C1302), its case temperature after ten minutes. Over 100 C: keep the feeds under 0.25 A each (DESIGN_NOTES 19.11) |
| fan | a 3- or 4-pin PC fan: it starts at power-up, stops on GPIO0 low |

- **The self-test path's leak** (DESIGN_NOTES 19.3 and 19.11): the transmitter at full power into a load on TX
  OUT, RX IN terminated, the receiver tuned 500 MHz away, the self-test switch in its detector state. The beat in
  both arms, from the FPGA's FFT, against the noise. The estimate is -51 to -66 dBm at RX IN; 19.3 allows -78. If
  the beat is near the decision margin, again with R801 lifted (on one board): the difference is the self-test
  path's share. R801 goes back for the self-test below. L1301 is not fitted, which takes the transmitter off the feeds'
  copper (DESIGN_NOTES 19.11, the bias tees); if it is fitted later for a masthead device, measure again.

Then `docs/EXPERIMENT_SETUP.md` section 2: one module answering itself through its self-test path.
