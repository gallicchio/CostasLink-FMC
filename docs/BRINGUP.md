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

A 12 V bench supply into J350 (centre positive), its current limit at 1 A. The eFuse turns on above about 10.5 V at
the jack and locks out above about 15.6 V (DESIGN_NOTES.md 1.1a, 14).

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

The ZedBoard or the ZC706 first (no EEPROM needed), VADJ at 1.8 or 2.5 V, the jack unplugged: the carrier's 12 V now
feeds the bus through U200.

- **The rails that follow VADJ come up**: 2V5 2.44 to 2.51 V, N2V5 -2.60 to -2.40 V, 3V3_CMP 3.23 to 3.37 V.
- **The 12 V current**: about 0.71 A with the PA off and no fan (the model's 853 mA less the PA's 144); 0.93 A with
  the PA on and an 80 mA fan (the FMC allows 1 A; U200 trips at 1.25 A). Measure it on the carrier's side if its 12 V can be measured; otherwise from telemetry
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

## 3. Each connector once

The limits are the README's connector table; the reasons, DESIGN_NOTES.md 14.

| connector | test |
|---|---|
| REF IN | 10 MHz, +7 dBm sine, then 3.3 V logic from 50 ohm: the transmit synthesizer locks to it with REF_SEL high |
| REF OUT | into 50 ohm on a scope: about 1.8 V p-p at the reference's frequency |
| 1 PPS IN | a 3.3 V pulse from 50 ohm: the FPGA sees each edge |
| TX antenna | through 30 dB or more into a spectrum analyser: the carrier at the synthesizer's frequency, its level with the attenuator's setting. **The bias tee off** (it rests off) |
| RX antenna | a signal generator at -60 dBm: RXDET_V moves with it; the arms and the ADC see the beat. Never above +16 dBm |
| detector A, B | a pulse generator, -2 to +5 V: the comparators fire at the thresholds the DACs set |
| trigger 0 to 3 | into 50 ohm (and then 20 m of cable): about 4.5 V into 50 ohm, an edge under 4 ns, low at power-up and while the FPGA is unconfigured |
| DC jack and the mast feeds | a 12 V supply in the jack and a 50 ohm load on each antenna jack through a DC-pass tee: each feed switches on from software, and its eFuse limits at 0.5 A |
| fan | a 3- or 4-pin PC fan: it starts at power-up, stops on GPIO0 low |

Then `docs/EXPERIMENT_SETUP.md` section 2: one module answering itself through its self-test path.
