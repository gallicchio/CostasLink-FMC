# A2 inputs and A3 outputs

Scope: IN0–IN6, REF IN (same `front_end`), OUT0–OUT5. Connections below were read from `build/board_input.json`, not from the design-note prose. IN0 is the pattern; the other inputs match (same values, refdes +10). No BAV99 datasheet and no RCS0805 pulse curve are in `datasheets/txt`. Diode drop used where a curve is missing: 0.7 V, stated as an assumption.

Damage first: a held-high output into a short destroys the 2 Ω 0603. A charged cable of a few volts does not. Power-up does not pulse an output and does not, by itself, overcurrent a comparator.

## Blocker

**A held-high output into a short (or a scope ground clip on the centre pin while the output is high) puts 2.9–3.9 W into a 100 mW resistor, and drops the shared 5 V rail to about 3.3 V.**

- Wired: U1101 LMG1025-Q1 OUTH and OUTL both on `OUT0_DRV`, R1102 2 Ω (`0603WAF200KT5E`, 100 mW, 75 V; `gen/passives.json` L612) to `OUT0_JACK`. Same for R1112–R1152. One regulator, U1160 TPS7A9401, for all six. Not per channel.
- Ron from the datasheet, not from the project's 2.5 A. `VDD−VOH` is 52 mV at 100 mA (`lmg1025.txt` L222), so Ron_high = 0.52 Ω at that current only. Source impedance 0.52+2.00 = 2.52 Ω. An unconstrained 4.98 V short would be 1.98 A and 7.9 W in the 2 Ω.
- The LDO will not supply 1.98 A. R1163 280 kΩ || R1164 12.4 kΩ = 11.87 kΩ, and 11.87 kΩ < 12.5 kΩ selects the full limit (`tps7a94.txt` L1529): 1.2 / 1.3 / 1.4 A (`L334`). Short current is therefore 1.2–1.4 A, not the 2.5 A in `docs/OPTICS_IO.md` L59 and `docs/DESIGN_NOTES.md` L526.
- Resistor dissipation at that current: 1.2²×2 = 2.88 W to 1.4²×2 = 3.92 W, against 0.100 W. Rail sags to 1.2×2.52 = 3.02 V … 1.4×2.52 = 3.53 V. Every other output loses its 5 V with it.
- 50% duty, no repetition rate required: if the on-interval is long enough for the LDO to limit, average power is 1.44–1.96 W. If the 26 µF on `5V0_OUT` holds the rail up, on-current stays 1.98 A and 50% average is 3.94 W. Either way it is more than 10× the rating. A single 1.25 ns short pulse is about 10 nJ and is not this case.
- Driver die at 1.3 A: I²×0.52 = 0.88 W, +59 °C at RθJA 66.7 °C/W (`lmg1025.txt` L172). Survivable at 25 °C ambient; the resistor opens first. Ron is only specified at 100 mA, so the die number is an estimate. The resistor number does not depend on Ron.
- While the rail is at 3.3 V, `TX_INH` is still pulled to `5V0_TX` (4.98 V) by R795 10 kΩ. That is 1.4 V over the LMG1025 IN− absolute maximum of VDD+0.3 (`lmg1025.txt` L143), on all six drivers, at about 0.1 mA per pin. Spec violation; the 10 kΩ makes destruction of the input unlikely. The certain failure is R1102.
- Verdict: **blocker**. Confidence: verified (netlist and the FB divider); the 2.9 W figure is derived from L222 and L336.

The project already says a short is not allowed. The claim that a short does not damage a part is still false. The project's 2.5 A overstates the current, because U1160 folds, and understates nothing about the damage.

## A2 inputs

Pattern, verified on IN0: J1000.1 `IN0_JACK` — R1000 24.9 — `IN0_TAP` — R1001 24.9 — `IN0_X`. `IN0_X` has C1005 1 nF to GND and Q1000 AO3400A drain (gate `TERM_IN0`, source GND). `IN0_TAP` — R1002 100 — `IN0_IN`. D1000 pin 1 = `N2V5`, pin 2 = `2V5`, pin 3 = `IN0_IN` (generator symbol: pin 1 anode, pin 2 cathode, pin 3 junction; `gen/lib.py` L268). U1000 TLV3801DSGR pin 4 IN− = `IN0_IN`, pin 5 IN+ = `IN0_REF`, pin 1 OUT− = `IN0_P` (J101.D20), pin 8 OUT+ = `IN0_N` (J101.D21 and R1008). Supplies pin 6/7 = `2V5`, pin 3 and pad = `N2V5`, pin 2 = GND.

### 1. Termination FET and the two 24.9 Ω

**The FET is on once 3V3_D is up. Vgs = 3.3 V. A DC 5 V on the jack puts 251 mW in each 24.9 Ω. A DC 0 V puts 0 mW. A cable charged to 5 V or less puts about 0 mA into the clamp if the FET is on.**

`TERM_IN0` is only Q1000 gate and U1202.5 (TCA9555 P04). No pull-down. Configuration registers reset to 1111 1111, all inputs (`tca9555.txt` L1591–L1592, L1077). An undriven input is pulled high (`L157–L158`) by the internal 100 kΩ (`L1163`). Vgs = 3.3 V after VPOR (1.2–1.5 V, `L337`). Before 3V3_D rises the gate is floating; Ciss is 630 pF (`ao3400a.txt` dynamic table), so 100 kΩ × 630 pF ≈ 63 µs once the pull-up has a supply. Software can turn it off later. The design notes (`DESIGN_NOTES.md` L305) match this. They do not match a claim that the termination is off until the FPGA writes.

AO3400A: VDS 30 V, VGS ±12 V, ID 5.7 A at 25 °C (`ao3400a.txt` L36–L38). VGS(th) 0.65 / 1.05 / 1.45 V at 250 µA (`L73`). RDS(on) at VGS = 2.5 V, ID = 3 A: 24 typical / 48 max; the text extract prints the unit as mW, which is the ohm glyph. 3.3 V is inside ±12 V and above threshold. At 100 mA and 48 mΩ, VDS ≈ 5 mV. The FET is not the stressed part.

DC, FET on, rails up (the 50 Ω mode the notes specify for +5 V):

- Jack held at 5 V: I = 5 / 49.8 = 100.4 mA. Each 24.9 Ω drops 2.50 V and dissipates 251 mW. Rating in `passives.json` L719 is 400 mW. 251/400 = 63%. Tap sits at 2.50 V, so the clamp to +2.5 V is at the edge and takes ~0 mA.
- Jack held at 0 V: 0 mA, 0 mW. A short to ground on an input does nothing.
- The pulse curve is not in `datasheets/txt`. A pulse whose instantaneous power is under the continuous rating does not need that curve. 251 mW is the worst of these cases, and it is under 400 mW. The local spec string does not say the temperature the 400 mW applies at.

Cable charged to a few volts, stated model: 50 Ω coax, 100 pF/m (80 pF/m if foam), 2 m lab lead or the 20 m length in `OPTICS_IO.md` L58. Energy = ½CV².

| charge | C | energy |
|---|---|---|
| 5 V, 2 m, 100 pF/m | 200 pF | 2.5 nJ |
| 5 V, 20 m, 100 pF/m | 2.0 nF | 25 nJ |
| 3 V, 2 m | 200 pF | 0.9 nJ |

Transmission-line launch into the 49.8 Ω termination: I = V/100. At 5 V that is 50 mA, 62 mW in each 24.9 Ω for one round trip (about 200 ns at 0.66c over 20 m, ~12 nJ in each resistor). The tap is at V/2. For V ≤ 5 V the tap is ≤ 2.5 V, so peak current into D1000 and into U1000 pin 4 is ~0 mA. A few-volt charged cable in the power-up (FET on) state does not stress the clamp.

FET off, the second 24.9 Ω carries no DC. A sustained 5 V then puts (5 − 2.5 − 0.7) / 124.9 = 14.4 mA into the pin node if the rails are up, and 5 mW in R1000. That is the AC-mode level case, which the notes limit to +2.5 V (`DESIGN_NOTES.md` L307), not the 50 Ω +5 V case.

Link FETs Q1001/Q1002 are a different net: sources tied on `LINK_IN01_S`, not grounded; gates `LINK_IN01` with R1006 4.7 kΩ to GND. Typical gate voltage 3.3 × 4.7/104.7 = 0.15 V. Worst case, if the pull-up sources the full 100 µA IIL (`tca9555.txt` L364), 0.47 V. Both are under VGS(th) min 0.65 V. Off at power-up, as the notes say. Back-to-back, so the body diodes do not join `IN0_X` to `IN1_X` while off.

Verdict: **ok** for the 251 mW vs 400 mW, and for a few-volt cable with the FET on. **note** that the gate is floating until 3V3_D rises, and that 251 mW has no derating curve in the repo. Confidence: verified.

### 2. The 1 nF

**50 V rating. A few volts is under 10% of that. With the FET off there is no DC path to ground for a positive level.**

C1005 is `C 1n 0402`, 1 nF, 50 V, X7R (`passives.json` L751). Charge-sharing a 2 nF, 5 V cable into the 1 nF ends at 3.3 V. Still far under 50 V.

DC path, FET off: R1001 has no DC load except C1005, which is open, and Q1000, which is off. A positive level has no path to GND. It reaches the pin through R1000+R1002 and is clamped only if it exceeds the rail by a diode drop. A negative level below about −0.7 V forward-biases the AO3400A body diode (anode at the grounded source, cathode at `IN0_X`). VSD is 0.7 V typical / 1 V max at 1 A (`ao3400a.txt` L82). The notes' −0.6 V is a bit optimistic; at low current it is under the 0.7 V / 1 A figure. The foot is held near −0.7 V, not at the jack voltage. VDS rating 30 V is not approached by a few volts.

Verdict: **ok**. Confidence: verified (value and nets); 50 V rating is from `passives.json`, not a separate capacitor datasheet text.

### 3. BAV99 clamps, and rails that are off

**The clamp path is real. Positive excursions go to `2V5`, negative to `N2V5`. With both rails up, a 5 V jack in 50 Ω mode does not forward-bias them. With the rails off and the FET off, a sustained 5 V puts 13.4 mA into the pin node.**

D1000, and D1010–D1060 and D650 (REF IN), are the same: pin 1 anode on `N2V5`, pin 2 cathode on `2V5`, pin 3 on the comparator pin. Upper diode conducts when the pin exceeds `2V5` by Vf. Lower diode conducts when the pin is below `N2V5` by Vf. The series pair is reverse-biased by 5 V when both rails are up; it does not join the rails. There is no BAV99 datasheet in `datasheets/txt`, so no Vf or surge-current row is cited. The notes' 215 mA is not used here.

The comparator's own clamps are on the same pin. WSON inputs are diode-clamped to VEE and VCC (`tlv3801.txt` L247). Absolute maximum pin voltage is VEE−0.3 to VCC+0.3, and pin current is ±10 mA (`L233–L236`). Section 7.4.1 says a current over the internal differential clamp must be kept under 10 mA (`L920`). The external diode is in parallel with the internal diode, with no resistor between them. R1002 limits the sum. It does not force the BAV99 to take the excess. The split is unknown. Any number below is the current available at the pin, which the chip may see all of.

Rails up, FET on, jack at +5 V: tap at 2.50 V, clamp current ~0. The documented 50 Ω range does not use this clamp.

Rails off. `2V5` (U250) is actively discharged by 195 Ω when its input is up and CMP_EN is low (`tps7a94.txt` L404, L1211, L1286). `N2V5` (U340) is pulled to GND by about 1.85 mA (`lm27761.txt` L506, L524). CMP_EN is VADJ × 100/110 (R281 10 kΩ, R282 100 kΩ), so both rails are off whenever the carrier bank is off, including DC-jack use.

Solved with the 49.8 Ω termination, the 100 Ω, and the 195 Ω discharge, Vf = 0.7 V:

- FET on (power-up default), jack +5 V: pin-node current 5.9 mA, `2V5` rises to 1.14 V, pin at 1.84 V. Current is under 10 mA. Voltage is 0.4 V past the discharged rail, which the 10 mA rule is written to cover. The same 1.14 V appears on U640 (CDCLVD1204), which is also on `2V5`. Not a demonstrated destroyed part. It is a back-powered rail.
- FET off, jack +5 V, discharge active: 13.4 mA, `2V5` rises to 2.62 V, pin at 3.32 V. Over the 10 mA absolute maximum if the chip takes the current, and still over it at a 50/50 split (6.7 mA is under; the point is the split is not enforced). This is a sustained +5 V level with termination off, which the notes do not claim is safe. It is one register write away from the default.
- Fully unpowered (12 V off, discharge off, gate at 0 so FET off): the first instant is (5 − 0.7) / 124.9 = 34 mA into the pin, decaying as the ~22 µF on `2V5` charges (about 0.5 × 22 µF × 2.5² = 70 µJ). Peak over the limit, energy small, duration milliseconds. Not rated.

A negative jack of −2 V, FET on, rails discharged: the 1.85 mA pulldown saturates and `N2V5` sits at about −0.51 V with the pin at −1.21 V. Current is the pulldown's 1.85 mA, under 10 mA.

Verdict: **ok** for the documented 50 Ω, rails-up, +5 V case (clamp current ~0). **major** for a sustained +5 V with termination off and VADJ off (13.4 mA available at a pin whose limit is 10 mA, and the external diode does not guarantee the split). **note** for the default FET-on back-power to 1.14 V. Confidence: nets verified; 13.4 mA derived; BAV99 share not verifiable from this repo.

### 4. Threshold range versus common-mode

**After the gain register is written, the pin spans −1.000 V to +1.999 V. That range is inside the common-mode window, touching the bottom edge. At power-up the pin is −1.000 V and full scale is only +0.50 V.**

U931 pin 3 is `IN0_D` (DAC60508Z). R1004 10 kΩ to `IN0_TDIV`, R1005 15 kΩ to `N2V5`, U1001 OPA2388 follower, then R1003 100 Ω, C1002 100 nF, R1007 100 Ω to `IN0_REF`.

DAC60508Z resets to code 0 (`dac60508.txt` L2358–L2369) and gain defaults to 1, not 2 (`L1590–L1591`). Internal reference 2.5 V. Vdac = code/4096 × 2.5 × GAIN. The divider is

V_TDIV = (15 × Vdac + 10 × (−2.5)) / 25 = 0.6 × Vdac − 1.0

| code | gain | Vdac | pin |
|---|---|---|---|
| 0 | 1 or 2 | 0 | −1.000 V |
| 4095 | 1 (power-up default) | 2.499 V | +0.500 V |
| 4095 | 2 (the notes' setting) | 4.999 V | +1.999 V |

The −1.0 to +2.0 V range exists only after BUFF-GAIN is set and REF-DIV cleared. `5V0_A` is 150 µA × 34.0 kΩ = 5.10 V (`tps7a94.txt` L277, R242). Gain-of-2 full scale is 5.00 V, so headroom is 100 mV. The DAC's load is 0.3 mA; the headroom row at no load is 4 mV typical (`dac60508.txt` L487). 100 mV is enough. OPA2388 on ±2.5 V can swing to within 15 mV of the rail at no load (`opa2388.txt` L503–L508). −1.0 V and +2.0 V are both inside that.

TLV3801 recommended input range, WSON, is VEE+1.5 to VCC+0.1 (`tlv3801.txt` L282), and the common-mode row is VEE+1.5 to VCC (`L333`). On these supplies that is −1.00 V to +2.60 V recommended, −1.00 V to +2.50 V for the common-mode spec. +2.00 V is 0.50 V inside. −1.00 V is the inclusive minimum, not below it. The DC hysteresis shift (below) pulls the low end up to about −0.87 V, so the pin itself sits slightly inside.

Verdict: **ok** for "does the common-mode include the range", at the bottom edge. **note** that the top of the range is not there until software sets the gain. Confidence: verified.

### 5. Hysteresis

**10.3 mV typical, 7.4 to 13.2 mV across the VOD limits. It is the datasheet's LVDS hysteresis, and the polarity is right. The 2.9% software map is not: the DC shift is 5.7%.**

R1008 is 3.3 kΩ from `IN0_N` (OUT+, pin 8) to `IN0_REF` (IN+). R1007 is 100 Ω from `IN0_TH_F` to `IN0_REF`. There is no 100 Ω across the LVDS pair on this board: `IN0_P` is only J101.D20 and U1000.1; `IN0_N` is J101.D21, U1000.8, and R1008.

The output is LVDS, not CMOS. VOD is 250 / 350 / 450 mV (`tlv3801.txt` L372). The application circuit's equation 10 is VHYS = VOD × R1/(R1+R2) (`L1111`), with R1 the series resistor and R2 the feedback (their example solves R1 = 8.3 kΩ against R2 = 50 kΩ). Here the fast step is against R1007 only, because C1002 holds `IN0_TH_F`:

VHYS = VOD × 100 / 3400 = 7.35 / 10.29 / 13.24 mV

That is 15 / 21 / 26 mV at the jack in 50 Ω mode, because the two 24.9 Ω halve the signal. The project's 10 mV is the typical, not the minimum. Internal VHYS is 2 mV typical (`L316`) and is not in equation 10. Polarity: signal is on IN−. When IN− rises through IN+, OUT+ falls, pulling IN+ down, which reinforces. Positive feedback. Correct, and not a CMOS rail-to-rail hysteresis.

Two corrections to the notes, neither of them a destroyed part:

- DC path from the op-amp output to IN+ is R1003+R1007 = 200 Ω, not 100 Ω. The cap does not shunt DC. The pin sits 200/3500 = 5.7% of the way from the op-amp output to OUT+, not 2.9%. At a −1.0 V setting and VOCM = 1.2 V the pin is at −0.874 V, a 126 mV shift, about 60 mV more than the 2.9% map. VOCM on this board is the VCC−GND < 2.6 V row: 0.92 / 1.2 / 1.29 V (`L362`), not 1.25 V. The equation uses VOD, so the common-mode row does not change the 10.3 mV step. It does change the DC offset.
- The 10.3 mV number assumes the carrier fits 100 Ω. Section 7.4.2 says the ±350 mV swing is with that resistor (`L923`). Without it, VOD is not the table value and the step is not 10 mV. OUT+ also sources (1.2 − (−1.0))/3300 = 0.67 mA typical, 0.76 mA at the VOCM/VOD corners, into one leg only. Output current absolute maximum is 10 mA (`L238`), so this is not an overcurrent. It is 20% of a 3.5 mA LVDS leg and it unbalances the pair. Bias current of 10 µA (`L350`) on 200 Ω is 2 mV DC, not the 1 mV the notes get from the single 100 Ω.

Verdict: **note**. The 10 mV equation is right at typical VOD. The damage-adjacent issue is the missing on-board 100 Ω, which makes the swing depend on the carrier. Confidence: verified.

### 6. Power-up and CMP_EN

**The comparator has no enable pin. Its outputs are specified only when VCC−VEE ≥ 2.7 V and VCC−GND ≥ 2.4 V. Those supplies are off when the FPGA bank is off, so it cannot source into an unpowered bank.**

TLV3801 functional mode is that one condition (`tlv3801.txt` L877–L878`). Nothing in the text states the output state below it, or with the supplies at 0 V. CMP_EN is not a pin on U1000. It enables U250 (`2V5`) and U340 (`N2V5`). CMP_EN = VADJ × 100/110. When the carrier bank is off, the comparator supplies are off (and discharged, A2.3). An unpowered output has no supply to drive J101.D20/D21 from. The FPGA pin is an input. No back-power path was found in that direction.

A glitch while the rails ramp is not ruled out by the datasheet. FPGA configuration is much slower than the LDO soft-start, so a ramp glitch arrives before the pin is listened to. That is a timing argument, not a datasheet row.

Verdict: **note**. The "drives nothing into an unpowered bank" claim holds because the supplies track VADJ, not because the datasheet promises Hi-Z. Confidence: wiring verified; output-off state not in the datasheet.

### 7. Largest pulse versus the clamp and the 0805

**`OPTICS_IO.md` has no measured detector amplitude. The specified maximum in 50 Ω mode is +5 V at the jack, which is +2.5 V at the tap and 5.1 mA (DC) or 6.7 mA (fast edge) through the internal differential clamp against a −1 V threshold. Both are under 10 mA. The 0805 sees 251 mW.**

`OPTICS_IO.md` L25 limits "−2 to +5 V without damage" to the 50 Ω mode. L72 says the largest pulse is not yet measured. Using the specified corner, not a measured one:

Internal path is two 50 Ω and back-to-back diodes (`tlv3801.txt` L885–L918). Equation 1: I = (Vdiff − 2×Vf) / 100, with 2×Vf ≈ 1.4 V, and that current must stay under 10 mA (`L920`). External resistance adds to the 100 Ω.

50 Ω mode, jack +5 V so the tap is a 2.5 V source with 12.5 Ω, threshold −1.0 V:

- DC, 200 Ω on the threshold side: I = (2.5 − (−1) − 1.4) / (100+112+200) = 5.1 mA. Pins end at 1.93 V and 0.02 V. Differential 1.91 V.
- Fast edge, C1002 holding, 100 Ω on the threshold side: 6.7 mA. Pins at 1.74 V and −0.33 V.

Both under 10 mA. Both over the ±1.5 V recommended differential (`L284`). The notes already say to keep the signal within 1.5 V of the threshold (`DESIGN_NOTES.md` L314). The two advertised ranges, taken together, violate that recommended row. They do not violate the 10 mA absolute maximum in 50 Ω mode. "Misreading" is the honest word; "damage" is not shown.

AC mode, sustained +5 V (outside the notes' +2.5 V level limit), rails up: the rail clamp holds the pin near 3.0 V and the source pushes about 16 mA into the pin node. That is the A2.3 major, reached after the 1 nF has charged (50 ns). A pulse shorter than that still looks like 50 Ω and stays in the 5–7 mA regime.

0805 at the specified +5 V: 251 mW each, under 400 mW, as in A2.1. A pulse is less energy than the DC hold. No pulse-curve citation is possible from this repo, and none is needed while the pulse power is under the continuous rating.

Verdict: **note** for the specified 50 Ω corner (recommended differential exceeded, absolute maximum not). **major** only if termination is off and a +5 V level is held (16 mA at the pin). Confidence: derived; no measured detector pulse to cite.

## A3 outputs

Pattern, verified on OUT0: J101 FPGA net `OUT0` — R1100 10 kΩ to GND — U1100 SN74AXC1T45 pin 3 (A). VCCA pin 1 = `VADJ`, VCCB pin 6 = `3V3_D`, DIR pin 5 = `VADJ`, B pin 4 = `OUT0_3V3` — R1101 10 kΩ to GND — U1101 pin 1 IN+. U1101 pin 6 IN− = `TX_INH`, pin 3 VDD = `5V0_OUT`, pins 4 and 5 (`OUTH` and `OUTL`) both `OUT0_DRV` — R1102 2 Ω — J1100 `OUT0_JACK`. No other part on the jack. U1160 is the only source of `5V0_OUT`.

### 1. Source impedance, reflection, far end, short

**Zs = 2.52 Ω. Γ looking into the driver is −0.904. Far end into 50 Ω is 4.76 V. Far end open, first peak 9.52 V. Into a short, 1.2–1.4 A and 2.9–3.9 W in the 2 Ω. No repetition rate is stated anywhere in the docs read for this slice.**

Ron_high = 52 mV / 100 mA = 0.52 Ω (`lmg1025.txt` L222), typical, at 100 mA. Zs = 2.52 Ω.

- Into a long 50 Ω cable the launch sees 50 Ω. I = 4.98 / 52.52 = 95 mA. Far-end voltage, matched, 4.76 V. The notes' 4.8 V is 5 × 50/52, which drops Ron. Γ at a matched far end is 0.
- Γ at the source, for a wave coming back: (2.52 − 50)/(2.52 + 50) = −0.904.
- Open far end, Γ = +1. First arrival doubles to 9.52 V, then rings. The notes' "toward 10 V" is this number. In the resistive model the driver pin itself stays near 5.05 V on that first reflection, because Ron is 0.52 Ω and the 2 Ω drops the reverse current. That is under VDD+0.3. The datasheet still wants the 2 Ω specifically so inductive ringing stays under VDD+0.3 (`L492`). One shared 2 Ω after the join is the arrangement `L487` allows; `L492` also says 2 Ω on each pin. The pins are tied, so neither has its own resistor. Note, not a calculated overstress.
- Short: see the blocker. Continuous: 2.88–3.92 W. 50% : 1.44–3.94 W depending on whether the rail sags. The docs claim a shortest pulse of 1.25 ns (`OPTICS_IO.md` L53) and a 20 m cable, not a maximum repetition rate. Average short power does not need a rate.

Verdict: **blocker** for the short, continuous or 50%. **ok** for 4.76 V into 50 Ω (the 4.8 V claim is within 50 mV). **note** for 9.52 V at an open far end. Confidence: verified.

### 2. Driver dissipation versus the package

**At the only high rate the datasheet characterises, 30 MHz, the driver dissipates 0.20 W with no load and 0.25 W into 100 pF. That is a 13–17 °C rise. The package can take 1.50 W at 25 °C ambient before Tj hits 125 °C. The docs claim no rate to compute against.**

No switching-energy (E_sw) row was found in `lmg1025.txt`. The number used is IVDD,op: 40 mA typical at 30 MHz, no load, 2 Ω in series with each output; 51 mA typical with 100 pF (`L199–L203`). No maximum is printed on those rows.

- P = 40 mA × 4.98 V = 0.199 W, +13 °C at 66.7 °C/W.
- P = 51 mA × 4.98 V = 0.254 W, +17 °C. Energy per cycle at 30 MHz is 8.5 nJ, of which ½×100 pF×5² = 1.25 nJ is the load. This is backed out of the supply current, not a datasheet energy.

Recommended Tj max is 125 °C, absolute 150 °C (`L166`, `L146`). At 25 °C ambient the recommended budget is (125−25)/66.7 = 1.50 W. At 85 °C it is 0.60 W. The 30 MHz point is under both. Quiescent with both inputs low is 75 µA max (`L197`); that is not the rest state here (IN− is high). No IQ row matches IN− high and IN+ low. Rest dissipation is the DC low-side drop, which is ~0 with no load current.

A short's die dissipation (0.75–1.0 W at the LDO limit, or ~2 W if the cap holds 5 V and Ron stays 0.52 Ω) is the case that approaches the package limit, and the resistor fails first.

Verdict: **ok** at 30 MHz into a normal load. **note** that this is the datasheet's rate, not a rate the project claims, and that there is no E_sw row. Confidence: derived from L199–L203 and L172.

### 3. ESD, a charged cable, a scope ground clip

**Nothing at the jack absorbs ESD. The LMG1025 output and the 2 Ω do. A cable charged to a few volts does not hurt the shared regulator. A scope ground clip while the output is high is the short in the blocker.**

No TVS, no diode, no capacitor on `OUT0_JACK` except through R1102. LMG1025 ESD rating is ±2000 V HBM and ±500 V CDM (`lmg1025.txt` L155–L156). That is a device test (100 pF, 1.5 kΩ), not a cable-discharge rating. Output pin absolute maximum is 5.75 V (`L144`). Peak source 7 A, peak sink 5 A (`L225`, `L227`), not continuous ratings.

Charged cable, same model as A2: 25 nJ for 20 m at 5 V. Discharged into 2.52 Ω, peak about 2.0 A, time constant about 5 ns. Inside the 5–7 A peak rating, energy negligible. If the board is unpowered, a positive cable forward-biases the high-side body diode into `5V0_OUT`. Charge 2 nF × 5 V = 10 nC into ~26 µF is 0.4 mV. The regulator is not meaningfully back-powered by a few volts.

Scope ground clip on the centre pin: if the output is low (the rest state), it is ground to ground. If the output is high, it is the short. U1160 current-limits at 1.2–1.4 A and R1102 dissipates 2.9–3.9 W. The regulator is exposed, and it is the one regulator for all six channels.

Verdict: **ok** for a few-volt charge. **blocker** for the ground clip while high (same part as the short). **major** that a real cable ESD hit has no dedicated absorber and the HBM row is not a system rating. Confidence: verified that no ESD part is on the jack.

### 4. Level translator and power-up order

**VCCA = VADJ, VCCB = 3V3_D, DIR = VADJ, so the direction is A→B whenever VADJ is a valid supply. The driver IC is powered from `5V0_OUT` and can be on while the FPGA bank is off. It does not go high in that state.**

U1100 recommended supplies are 0.65–3.6 V, absolute maximum 4.2 V (`sn74axc1t45.txt` L164–L165, L211–L212). FMC VADJ up to 3.3 V is inside that. If either supply is below 100 mV, all I/Os go Hi-Z (`L18`, `L30`). Ioff is ±5 µA typical, ±7.5 µA max (`L313`). Either rail may be up alone. DIR is referenced to VCCA (`L21`). Tied to VADJ, it is a high whenever VCCA is up, so the translator drives B from A. Internal pull-down is 288 kΩ typical (`L1090`), plus the external 10 kΩ on both sides.

LMG1025 IN+ high threshold can be as high as 2.6 V (`lmg1025.txt` L212). A 1.8 V or 2.5 V bank is not a guaranteed high. The 3.3 V translation is required, and 3.3 V is under VDD (recommended max = VDD, `L163`) when `5V0_OUT` is up.

Power-up combinations:

- FPGA bank off, module on: VCCA ≈ 0, translator isolated, R1101 holds IN+ low. `5V0_OUT` is up anyway (U1160 enables from its own input, not from VADJ). The driver is powered and OUTL holds the jack low (truth table `L443`: IN− high forces OUTL low; UVLO also pulls OUTL down, `L435`). No pulse. This is "on" as in powered, not "on" as in a high output.
- `TX_EN` is pulled down by R402 10 kΩ and comes from U400, which isolates the same way. U795 (SN74LVC1G06) then leaves `TX_INH` pulled to `5V0_TX` by R795. IN− high, IN+ low: output low. The "low at power-up" claim holds.
- Steady state, both 5 V rails at their setpoints: R232 and R1162 are both 33.2 kΩ, 1%, and INR/SS is 150 µA ±1% (`tps7a94.txt` L277–L282). Each rail is 4.980 V ± about 2% and ±2 mV offset. Worst difference about 0.20 V, under the 0.3 V absolute-maximum margin. Not a steady-state violation.
- During a short, or if `5V0_OUT` is still at 0 while `5V0_TX` is up: IN− is at 4.98 V against VDD+0.3. Current is limited by 10 kΩ to 0.5 mA per pin, 3 mA for six. The datasheet gives no input-current absolute maximum, only the voltage (`L143`). This is the major that rides along with the short. The two soft-starts are the same 4.7 µF and the same 150 µA, so a normal ramp should track, but nothing enforces the 0.3 V during the ramp.

Verdict: **ok** that the driver does not pulse while the FPGA bank is off. **note** that the driver is nonetheless powered in that state. **major** for `TX_INH` versus VDD+0.3 when `5V0_OUT` has collapsed (the short) or has not yet risen. Confidence: verified.

## Floating inputs, diode paths, low-ohm joins

Floating, in this slice:

- `TERM_INn` has no pull-down. Floating until 3V3_D and the expander's pull-up rise. Then high, so the FET is on. Not left floating in operation.
- U1061 unit B is not floating: pin 5 (+IN) is GND, pins 6 and 7 tied (`U1061_SPARE`), a ground follower. Unit A is IN6's threshold buffer.
- U300 pin 4 is named N/C in the part model. Not a functional input.
- LMG1025 IN+ has R1101 10 kΩ and an internal 100–250 kΩ pull-down (`lmg1025.txt` L214). IN− has R795 to `5V0_TX` and an internal pull-up to its own VDD (`L216`). Neither floats. They are pulled to different rails.
- No 100 Ω on any LVDS pair on this board.

Diode paths between rails:

- BAV99 series pair, eight of them (IN0–IN6 and REF IN): reverse by 5 V when both ±2.5 V rails are up. Not a conducting join. Each diode separately joins the signal pin to one rail.
- TLV3801 input clamps join every input pin to `2V5` and to `N2V5` (`tlv3801.txt` L247).
- AO3400A body diode joins each `INn_X` to GND.
- LMG1025 IN− clamp joins `5V0_TX` to `5V0_OUT` through R795 10 kΩ. This is the only diode path found between those two rails. It conducts when `5V0_OUT` is more than about 0.3 V below `5V0_TX`.

Rails joined by a bead, an inductor, or ≤10 Ω, touching this slice:

- FB1160, 600 Ω at 100 MHz, joins `5V5_SW` to `5V5_IN_OUT` (U1160's input). DC resistance is not in the local text; a bead's DC resistance is well under 10 Ω. This joins a bus to its filtered LDO input, not two regulated outputs.
- R1260, 10 Ω, joins `2V5` to `TEL_REF`. `TEL_REF` is an ADC sense node (R1246/R1248/R1250 10 kΩ, C1242 10 µF, U1220.31), not a second rail. It is a 10 Ω join from the comparator rail to that node, exactly at the 10 Ω line.
- No bead, inductor, or ≤10 Ω part joins `2V5` to `N2V5`, or `5V0_OUT` to `5V0_TX`. The 5 V join is the 10 kΩ plus the input clamp, above.

## Assumptions that move a number

- Diode Vf = 0.7 V where no curve is in the repo. The 13.4 mA and 5.9 mA figures move by about 1 mA if Vf is 0.4 V instead.
- Cable capacitance 100 pF/m, or 80 pF/m for foam. Energy scales with C and with V². The conclusion (nanojoules, not damage) does not.
- LMG1025 Ron at 1 A equals the 100 mA figure. Used only for the die estimate. The resistor power at the LDO limit does not use it.
- "A few volts" was computed at 3 V and at 5 V. A cable at 10 V is the open-far-end case already numbered (9.52 V), not this model.
