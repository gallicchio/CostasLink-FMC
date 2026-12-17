# CostasLink-FMC rev B: the author's own review (Claude Opus 5.5)

Commit f66d640; the board's copper as at d8edd77. Written by the model that generated and routed the board, before
any outside report was read (`RUN.md`). It is not an independent review. Its job is the brief's four audits done
from the netlist and the data sheets rather than from the part files, and the author's own list of what is most
likely to go wrong.

## 1. Verdict

**Order as it is.** This review found no blocker and no major fault.
- **The four audits pass:**
  - every IC's supply is inside its data sheet's range, and each regulator's output, worked out from its own
    resistors, is where its rail's name says;
  - every analog pair has the sign the documents give;
  - the FMC connector is the right way round and in the standard's place;
  - the seven trim capacitors are harmless either way.
- **One documentation note (F1):** the arms' gain is 1.81, not 2.

The three things that matter most are not design faults. They are the order's own risks:
1. **JLCPCB's placement of the 43 footprints that `PLACEMENT_CHECKS.txt` lists**, and the one part moved to
   JLCPCB's origin. A part turned 90° or 180° is the commonest cause of a dead board.
   **Mitigation:** check every listed footprint in JLCPCB's preview, pin 1 against the silkscreen mark, before
   paying.
2. **The FMC connector's joints** (J101, 160 pins, on the back). Nobody has reported JLCPCB placing it. Its paste is
   Samtec's 0.89 mm apertures (checked in the gerber: 160 flashes), but Samtec also asks for nitrogen reflow.
   **Mitigation:** ask for nitrogen if offered. At bring-up, run the continuity and I2C steps (`docs/BRINGUP.md`)
   before the card goes on a carrier.
3. **The PA's stock** (U770 PMA3-83MP+): 2 at JLCPCB on 2026-12-16, exactly two boards' need.
   **Mitigation:** order at once, or buy two elsewhere and consign them.

## 2. Findings

| id | severity | confidence | area | title | fix |
|---|---|---|---|---|---|
| F1 | note | verified | C2, C6 | The arms' gain is 1.81, not the 2 the documents give | correct the documents; or 178 ohm for 200 if 2 is wanted |

## 3. Findings in full

**F1. The arms' gain is 1.81 from the demodulator's pins, not 2.**

The claim:
- *Place:* `gen/blocks2.py` lines 290, 329 and 352, `docs/DESIGN_NOTES.md` line 482, `docs/INTERFACES.md` line 65
  (written by `gen/fmc_pins.py` line 229) and `docs/readme_figures.py` line 574.
- *What they say:* "gain 2 (402 / 200 ohm)" and "its _P leg is 2 x (HI - LO)".

The evidence:
- Each THS4541's input resistor is 200 ohm (R860, R861, R870, R871) behind a 22 ohm series resistor at the
  demodulator (R867, R868, R877, R878). From the pins, Rg is therefore 222 ohm, and the gain is 402/222 = 1.81
  (−0.9 dB).
- From the ADL5380's internal source, the gain is 402/247 = 1.63 (−1.8 dB). The demodulator puts 25 ohm in series
  on each output, 50 ohm differential: adl5380.txt L606-608.
- By the same count, the noise gain is 2.63, not 3, so the arms' bandwidth is about 320 MHz rather than the stated
  283 MHz: slightly better.

The effect: no calculation uses the 2 (searched `sim/`, `tools/`, `gen/` and `gateware/`). The thresholds are set in
software from measured levels. So nothing is mis-sized: the arms swing about 10 % less than the documents say.

The fix: correct the five places. Or, if 2 is wanted, 178 ohm in place of each 200 (402/(178 + 22) = 2.01).

## 4. The brief's questions, by number

This review spent its time on the four audits and the order's risks. The four outside reviews cover the rest.
- **A1. The overhang:** not checked again here. The module is 168 x 68.5 mm, centred on the standard's 69 mm
  (0.25 mm inside each edge). Holes H1 to H7 are grounded, as rule 3.23 asks.
- **A2. The inputs:**
  - **Hysteresis:** 350 mV x 100/3.4k = 10.3 mV, which agrees with DESIGN_NOTES section 8.
  - **Feedback sense:** the feedback goes from OUT+ to IN+, where the threshold is, so it is positive feedback, as
    hysteresis needs.
  - **Terminations:** all 16 are the 0.4 W 0805 (C4309448 in the BOM), not the 62.5 mW 0402 that an unused
    `passives.json` entry describes.
  - **Charged cables:** not computed.
- **A3. The outputs:** not checked.
- **A4. The hand repairs:** not re-read. The VAC_REF via in a pad (repair 2) relies on filled and capped vias, which
  `docs/ORDER_NOTES.md` asks for.
- **A5. `tools/rail_drop.py`:** not re-derived.
- **A6. The loop filters:** see DESIGN_NOTES 19.10. Not redone.
- **A7. The 12 V budget:** not redone.
- **B1 to B4:** not checked.
- **C1. RF and LO:**
  - **The PA's supply:** 8.0 V from the TPS7A4700, with 6P4V1 and 0P2V grounded: 1.4 + 6.4 + 0.2 = 8.0. It reaches
    pin 8 through R770 (0 ohm) and L770 (33 nH), inside the data sheet's 7.6 to 8.4 V (9 V maximum).
  - **The PA's current-set pin:** R771/R772 (3.48k/1k) gives 1.786 V unloaded. The pin's 115 uA through the
    divider's 777 ohm drops that to 1.70 V, the data sheet's test point.
  - **The three LNAs:** 5.52 V from the buck through beads and chokes, inside the 5 to 6 V range and below the
    7 V maximum.
- **C2. Baseband:** the signs and F1. The comparators' OUT− goes to each pair's _P pin on purpose (section 5).
- **C3. Clocks:** not checked.
- **C4. Power:** every regulator's output recomputed from the netlist's resistors (section 5). The comparators'
  rails start only once VADJ is up (CMP_EN = 0.91 x VADJ): no LVDS output drives an unpowered FPGA bank.
- **C5. Interfaces:** the supplies only (section 5).
- **C6. Equations:** F1.
- **D1. The pinout:** not checked again. `tools/pair_polarity.py` passes.
- **D2. The connector:** geometry and paste, section 5.
- **D3, D4. The SMAs and the DC jack:** not checked against the makers' drawings.
- **E1 to E6:** not checked again. The gates' results are in `tools/final_checks.py`'s last run: one gate not met
  (C5).
- **F1 to F4, G1 to G4:** not checked.

## 5. The four audits

### 5.1 Every IC's power pins, by voltage

From `hardware/checks/netlist.net` by `work/power_pins.py` (the full list is `work/power_pins.txt`), against each
data sheet's recommended range. Each range was checked in the data sheet's own text
(`datasheets/txt/`); the line is cited where it was not obvious. Each regulator's output was worked out from the netlist's own resistors, not taken
from the rail's name:
- **The bucks (TPS62933F):** VFB is 0.8 V, so 0.8 x (1 + 59.0/10) = 5.52 V and 0.8 x (1 + 37.4/10) = 3.79 V.
- **The TPS7A94s:** the output is I(NR/SS) 150 uA ±1 % times R(NR/SS) (tps7a94.txt L280):
  - 33.2k gives 4.98 V (5V0_RX, 5V0_TX, 5V0_OUT);
  - 34.0k gives 5.10 V (5V0_A, on purpose: `gen/blocks.py` line 161);
  - 16.5k gives 2.475 V (2V5).

  The FB_PG dividers set only power-good, at 0.2 V x (1 + R1/R2): 94 to 97 % of each output.
- **The charge pump (LM27761):** −1.22 V x (1 + 105k/100k) = −2.50 V.
- **The TPS7A4700:** 8.0 V (C1).
- **The fixed parts:** the TPS7A20s are 3.3 V and 1.8 V.

| IC (references) | supply pins | rail | needs | verdict |
|---|---|---|---|---|
| MAX2871 (U500, U520) | VCC_CP, DIG, PLL, RF, SD, VCO | 3V3_PLL_RX / _TX, 3.3 V | 3.0 to 3.6 V | ok |
| ADL5380 (U850) | VCC1-3 | 5V0_RX, 4.98 V | 4.75 to 5.25 V | ok |
| ADL5375-05 (U740) | VPS1, VPS2 | 5V0_TX, 4.98 V | 4.75 to 5.25 V | ok |
| THS4541 (U860, U870) | Vs+ | 5V0_A, 5.10 V | 2.7 to 5.4 V | ok |
| AD9251-80 (U910) | AVDD x8 / DRVDD x4 | 1V8_ADC / VADJ 1.8 or 2.5 V | 1.7 to 1.9 / 1.7 to 3.6 V | ok |
| TLV3801, windows (U900-U908) | VCC 6, 7; VEE to ground | 3V3_CMP | 2.7 to 5.25 V (5.5 absolute; tlv3801.txt L21, L233) | ok |
| TLV3801, inputs (U650, U1000-U1060) | VCC / VEE | 2V5 / N2V5: 4.98 V across, at most 5.06 V (the pump's VFB 1.238 V and 1 % resistors) | 2.7 to 5.25 V across | ok, 0.19 V to spare at the worst |
| OPA2388 (U652, U1001-U1061 / U635) | V+ / V− | ±2.5 V / 3V3_A and ground | 2.5 to 5.5 V across | ok |
| DAC60508Z (U930-U932) | VDD / VIO | 5V0_A / 3V3_D | 2.7 to 5.5 / 1.7 to 5.5 V | ok |
| DAC8551 (U620), ADS7953 (U1220) | VDD; +VA / +VBD | 3V3_A; 3V3_A / 3V3_D | 2.7 to 5.5 V | ok |
| AD8317 (U790, U840) | VPOS | 3V3_A | 3.0 to 5.5 V | ok |
| PE43711 (U750 / U820) | VDD | 3V3_PLL_TX / 3V3_A | 2.3 to 5.5 V | ok |
| CDCLVD1204 (U640) | VCC | 2V5, 2.475 V ±1 % | 2.5 V nominal, 2.8 V absolute (cdclvd1204.txt L152, L176) | ok |
| SN65LVDT2 (U651) | VCC | 3V3_A | 3.0 to 3.6 V | ok |
| LMG1025-Q1 (U1101-U1151) | VDD | 5V0_OUT, 4.98 V | 4.75 to 5.25 V | ok |
| SN74AXC1T45, AXC8T245 | VCCA / VCCB | VADJ / 3V3_D | 0.65 to 3.6 V | ok |
| LVC1G17, 1G06, 1G3157, 2G04, LVC138, TS5A3159A | VCC | 3.3 V rails | 1.65 to 5.5 V | ok |
| TCA6408A, TCA9555, TCA4307, M24C02 | VCC(I/P) | 3V3_D; 3P3VAUX (EEPROM, buffer) | 1.65 to 5.5 V | ok |
| PMA3-83MP+ (U770) | pin 8 through L770; Iadj | 8.0 V; 1.70 V | 7.6 to 8.4 V (9 V max) | ok |
| PMA3-83LN+ (U760, U810, U830) | pin 8 through 39 nH | 5V5_GB, 5.52 V | 5 to 6 V (7 V max) | ok |
| TPS259470A (U200, U350, U1301, U1351, U1400) | IN | 12P0V, 12V_BUS, JACK_IN | 2.7 to 23 V | ok |

All the regulators have their inputs above their outputs with headroom: 0.42 to 0.54 V on the TPS7A94s and
TPS7A20s, and 4 V on the PA's LDO, which dissipates about 0.7 W.

### 5.2 Every analog pair's sign, chip to chip

Traced by `work/pair_trace.py`. The FMC pairs are checked by `tools/pair_polarity.py` and are not repeated here.

| pair | path | sign | documented |
|---|---|---|---|
| RX LO | U500 RFOUTA_P → C515 → U850 LOIN; RFOUTA_N → C516 → LOIP | crossed | yes (`gen/blocks2.py` synth): a 180° LO, absorbed by the carrier loop |
| TX LO | U520 RFOUTA_P → C535 → U740 LOIN; _N → C536 → LOIP | crossed | the same |
| I arm | U850 IHI → R867 → R861 → U860 IN+; ILO → R868 → R860 → IN−; Rf 402 from OUT− to IN+ and OUT+ to IN− | I_AMPP − I_AMPN = 1.81 (IHI − ILO) | yes ("not inverted", INTERFACES 65; F1 for the gain) |
| Q arm | U850 QHI → R877 → R871 → U870 IN+; QLO → R878 → R870 → IN− | the same | yes |
| ADC, channel B | I_AMPP → R951 → VIN−B; I_AMPN → R953 → VIN+B | −I | yes ("channel B is −I") |
| ADC, channel A | Q_AMPP → R955 → VIN+A; Q_AMPN → R957 → VIN−A | +Q | yes |
| window comparators | IN+ = threshold, IN− = I_OUTN (IW1, IW2) or I_OUTP (IW3, IW4, SGN_I); likewise Q; TLV3801 pin 1 (OUT−, tlv3801.txt table 5-1) → _P | pair high when the arm is above its threshold | yes (`tools/pair_polarity.py` SWAPS; INTERFACES 63) |

### 5.3 The FMC connector, from the placed pads

`work/fmc_geometry.py`; VITA 57.1 figure 5 as transcribed in `docs/research/FMC_FACTS.md` section 4. u is measured
from the rear (connector-end) edge and v from the pin-1-side edge. The board's rear edge is x = 25.

| feature | standard | placed | |
|---|---|---|---|
| connector centre | u 8.9, v 34.5 | (33.9, 59.25): u 8.9 | ok |
| rows C, D, G, H | u 5.725, 6.995, 10.805, 12.075 | x 30.725, 31.995, 35.805, 37.075 | ok |
| pin 40 | v 59.265 | y 34.485, with pin 1's edge at y 93.75 | ok |
| width | 69.0 | 68.5, 0.25 mm inside each standard edge | ok |
| side | the module's face toward the carrier | B.Cu | ok |

**Handedness**, which no distance can show:
- **The carrier's footprint:** KiCad's carrier-side ASP-134486-01, drawn from the carrier's top, has C1 → C40 =
  (+49.53, 0) and C1 → H1 = (0, +6.35). Their cross product is positive.
- **The module's footprint as drawn:** ASP-134604-01, drawn from the module's own mounting face, has a negative
  cross product.
- **As placed:** flipped onto B, it has C01 → C40 = (0, −49.53) and C01 → H01 = (+6.35, 0), a positive cross
  product, the carrier's own.

Seen from above, each module pad therefore lies over its mate. This rests on two footprints drawn from two of
Samtec's drawings agreeing, not on a single source.

**Paste** (`work/fmc_paste.py`): every J101 pad has a 0.125 mm paste margin (`gen/board.py` line 1266). The back
paste gerber holds 160 flashes of a 0.89 mm aperture: Samtec's stencil.

The end-launch and vertical SMAs and the DC jack were not checked against their makers' drawings here.

### 5.4 The parts not fitted, both ways

| part | where | not fitted | fitted |
|---|---|---|---|
| C775 0.3 pF | shunt at the PA's output, TX_P_OUT | the as-laid cascade's case | about −j92 ohm at 5.8 GHz: a small shunt trim of the output match, as meant |
| C860, C861 0.5 pF | across the I arm's 402 ohm feedback | the cascade's and the arms' case | a pole at 1/(2π x 402 x 0.5 pF) = 790 MHz: stable (feedback capacitance lowers the high-frequency gain) |
| C870, C871 0.5 pF | the same on Q | | the same |
| C862, C872 2.2 pF | across each arm's inputs, after the 22 ohm | | with 2 x 247 ohm a pole near 146 MHz: about 1 ns of added delay on the latency path. Leave them off unless the demodulator's LO leak needs filtering |

None is on a supply, and none can damage anything fitted or not.

## 6. Checked and found right

- All the above.
- **The comparator rails' enable** (CMP_EN, R281/R282 from VADJ) holds the window comparators, the clock buffer
  (2V5) and the −2.5 V pump off until the carrier powers VADJ. So no card output drives an FPGA bank whose VCCO is
  off.
- **The copper layer-number markers:** no 10 x 2.2 mm spot is clear of tracks, pads and vias on all eight layers
  (`work/marker_window_scan.py`). This agrees with HANDOFF.

## 7. Not checked

- **A1:** the fit on each carrier.
- **A3:** the outputs.
- **A4 to A7.**
- **B, D3, D4, E, F and G**, apart from what the gates already run.
- **The SMA and DC-jack footprints** against their makers' drawings.
- **The charged-cable case** at each jack.
- **Thermal.**

These are left to the four outside reviews, which run at the same time on the same commit.

## 8. Publishing concerns

None found in the repository's files this review touched. This directory holds no data sheet text: it cites pages
and lines.

## 9. Patches and reproduction

There are no patches: F1 is a documentation fix, to be made after the round.

To reproduce, from this directory, with the clone set up by the brief's recipe in `project/`:
```
python3 work/power_pins.py ../../hardware/checks/netlist.net > work/power_pins.txt
python3 work/nets.py TX_P_OUT RX_L_OUT FB_2V5            # a net and what feeds it
python3 work/pair_trace.py                               # the analog pairs, chip to chip
~/.local/kicad10/AppDir/AppRun python3.11 work/fmc_geometry.py ../../hardware/CostasLink-FMC.kicad_pcb
~/.local/kicad10/AppDir/AppRun python3.11 work/fmc_paste.py ../../hardware/CostasLink-FMC.kicad_pcb
unzip -p ../../mfg/release/CostasLink-FMC_revB_gerbers.zip '*B_Paste*' | grep 'C,0.89'
```
