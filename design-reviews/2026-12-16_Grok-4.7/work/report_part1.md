# Design review — CostasLink-FMC rev B

Reviewer: Grok 4.7 (grok-4.7), GitHub Copilot CLI 1.0.128, reasoning xhigh. Commit `f66d640`. Clone in this directory's `project/`. Finished 2026-12-16. Nobody was available to answer questions; the choices below are the ones I made.

Viewpoint for the FMC geometry: `docs/research/FMC_FACTS.md`'s condensation of VITA 57.1 figure 5, top view, `u` from the rear edge, `v` from the pin-1 edge. The 2010 and 2019 texts were not on disk. I did not read any other `design-reviews/` report.

## 1. The verdict

**Order after the listed fixes.** Not "do not order". Power-up, as wired, does not drive an output and does not overcurrent a comparator. The copper can be ordered once two generator changes are in and the board is regenerated, and once the README no longer invites the two damage cases below. Those are the fixes. A live ground-clip on a driven output is the closest thing to a blocker; I did not make it one, and section 3 says why.

The three findings that matter most:

1. A held-high output into a short, or a scope ground on the centre pin while the output is high, puts 2.9–3.9 W into the 100 mW 2 Ω resistor and sags the one 5 V rail that feeds all six drivers.
2. The README's −2 to +5 V pulse claim, in AC-terminated mode, drives the TLV3801 input past its 10 mA absolute maximum. The designed threshold also sits outside the recommended input range at the negative-rail corner, and the differential can exceed ±1.5 V in ordinary use.
3. ADS7953 `+VBD` can sit 0.14 V above `+VA`. The sheet says the analog supply is always at least the digital supply. The fan eFuse ILM resistor is outside the only window the sheet specifies.

Most likely causes of a board that is dead, or dead after the first afternoon, and what catches each:

- Following the README and holding +5 V on an input with termination off. Catches it: the README patch, before anyone uses the board. Until then, leave termination on (it is on at power-up) and do not hold a positive level in AC mode.
- Driving any output high into a short or a ground clip. Catches it: the same README patch. The resistor is then a spare, not a surprise, and `5V0_OUT` is expected to sag. A current limit under 100 mA would remove it; no 0603 does.
- Finished thickness over 1.70 mm, if `docs/ORDER_NOTES.md` is skipped. The end-launch slot is 1.73 mm for a 1.57 mm board. Catch: measure the finished board before the jacks are pressed in. The note is already there.
- U770 (PMA3-83MP+) nearly out of stock (2 pieces at JLCPCB on the review date; known). Catch: buy it before the assembly order, or the card comes back without the PA.
- Gateware setting MAX2871 `RFB_EN`. RFOUTB is tied to `VCC_RF`, which is what the sheet requires for an unused output, and is a short if that output is enabled. Catch: leave `RFB_EN` at 0. Not a hardware fault.
- Loading the far jacks on a ZCU102 without the user plate. H3/H4 likely do not land on that carrier. Catch: the plate in `docs/BRINGUP.md`, before any wrench. Not an electrical failure.

## 2. Findings table

| id | severity | confidence | area | title | fix |
|---|---|---|---|---|---|
| F1 | major | verified | A3, rule 6 | Held-high output into a short destroys the 2 Ω and sags `5V0_OUT` | README warning now. No small copper fix survives 3 W. |
| F2 | major | verified | A2, publishing | README pulse range exceeds TLV3801 input current and recommended range | README patch. Copper only if that range is required. |
| F3 | major | verified | C4, 4.1 | ADS7953 `+VBD` can exceed `+VA` | Generator: `+VBD` from `3V3_A`. |
| F4 | major | verified | A3, C4 | Fan eFuse ILM is 9.09 kΩ, outside 549–6650 Ω | Generator: `R1401` to 6.65 kΩ (0.5 A). |
| F5 | major | likely | A1 | Overhang is not held; ZCU102 H3/H4 likely do not land | Plate before any load. Do not claim four standoffs on the ZCU102. |
| F6 | minor | verified | A2 | Threshold DC map is 5.7 %, not the documented 2.9 % | Correct the comment and the software map. |
| F7 | minor | verified | A3, rule 7 | LMG `IN−` is pulled to a different 5 V rail | Pull `TX_INH` to `5V0_OUT`, or accept 140 mV and 14 µA. |
| F8 | minor | verified | C4 | FMC eFuse OVLO is above 1.5 V at a 15 V jack | Accept: still under 6.5 V abs max, and the mux still works. |
| F9 | note | verified | A6 | Loop margin is 44° at the sheet's typical VCO gain | Cite the electrical table, not only 40–80 MHz/V. |
| F10 | note | likely | C3 | VCXO control pin can be driven above 3.0 V | Clamp the DAC in software. I did not re-read that sheet. |
| F11 | note | verified | D3 | End-launch slot assumes 1.57 mm; stack is 1.60 mm before mask | Already in `ORDER_NOTES`. Measure the finished board. |
| F12 | note | — | D4 | Vertical SMA drawing was not on disk; web fetch was blocked | Do not treat the 3D model as the drawing. |

No finding is a blocker under the judgment in section 3. F1 is the one that would be, if a ground clip on a live output counts as use.

## 3. Each finding

### F1 — Held-high output into a short

**Severity:** major. **Confidence:** verified.

**Place:** `gen/blocks2.py` outputs; R1102 (and R1112–R1152), `0603WAF200KT5E`, 2 Ω, 100 mW (`gen/passives.json`). U1160 is the only source of `5V0_OUT`. U1101 pins 4 and 5 (`OUTH`, `OUTL`) are both on `OUT0_DRV`.

**Evidence:** The unconstrained short of a 4.98 V rail through 2.52 Ω (2 Ω plus the driver's 0.52 Ω, from `VDD−VOH` = 52 mV at 100 mA, `lmg1025.txt`) would be 1.98 A and 7.9 W. The LDO will not supply that. `tps7a94.txt` gives the current limit as 1.2 / 1.3 / 1.4 A on the row I read. Short current is therefore 1.2–1.4 A. Power in the 2 Ω is 1.2²×2 = 2.88 W to 1.4²×2 = 3.92 W, about 30× the rating. The rail sags to about 3.0–3.5 V, and every other output is on that same regulator. The project's 2.5 A / 12.5 W figure overstates the current, because the LDO folds, and understates nothing about the damage. A few-volt charged cable is not this case: the energy is microjoules. Power-up is not this case: `IN+` is held low and `IN−` is high, so the output is low (`lmg1025.txt` truth table; `TX_INH` pulled up by R795).

**Why this is not a blocker:** it does not happen at power-up, and it does not happen into 50 Ω. It requires the output to be driven high into a short or a ground clip. No series resistor of this class survives 3 W continuous, so "fix the part" is not a small change. A polyfuse or a lower current limit would be a redesign of the pulse edge. The README must say the resistor is sacrificial. If a ground clip on a live output is treated as normal bench use, call this a blocker and do not hand the board over until there is a current limit under the resistor's rating.

**Smallest fix:** `patches/readme-jack-limits.diff`. Not a generator change.

### F2 — Input range against the TLV3801

**Severity:** major. **Confidence:** verified.

**Place:** `gen/blocks2.py` `front_end` (the 24.9 Ω pair, the 100 Ω, the BAV99, the TLV3801). README line for IN0–IN6. Same circuit on REF IN, which is 50 Ω only.

**Evidence:** `tlv3801.txt` absolute maximum ratings: input pins from VEE, VEE−0.3 to VCC+0.3; current into an input pin, ±10 mA. Recommended, WSON: VEE+1.5 to VCC+0.1; differential ±1.5 V.

- AC mode, pulse longer than the termination time constant. The second 24.9 Ω ends on 1 nF, τ = 49.8 Ω × 1 nF = 50 ns. After that, a held voltage is not halved. Path to the pin is 24.9 + 100 = 124.9 Ω. At a pin voltage of VCC+0.3 = 2.8 V, a +5 V jack pushes (5.0−2.8)/124.9 = 17.6 mA. At a 0.7 V clamp (pin ≈ 3.2 V) the current is still 14 mA, and the pin is above VCC+0.3. Either reading exceeds 10 mA. The README states −2 to +5 V for both termination modes.
- AC mode, negative. The FET body diode holds the X node above about −0.7 V, so a −2 V jack does not reach the pin unhalved. The pin sits near −1.35 V, about 0.35 V below VEE+1.5, inside VEE−0.3. Spec miss, not an absolute-maximum current.
- 50 Ω mode, −2 V at the jack: the pin sees −1.0 V. That is exactly VEE+1.5 at N2V5 = −2.50 V, and 100 mV below it at the model's high corner, N2V5 = −2.40 V (floor −0.90 V). The termination is to ground, so the pin does not track the rail.
- Threshold. 10 kΩ over 15 kΩ from a 0–5 V DAC to N2V5, buffered. Bottom is 0.4×N2V5: −1.00 V at −2.50 V, −0.96 V at −2.40 V. The bottom of the designed span is outside the recommended input range at that corner. Top is about +2.0 V, inside VCC+0.1.
- Differential. Recommended ±1.5 V. At rest in 50 Ω mode the signal is 0 V. A threshold of +2.0 V is already 2.0 V of differential. Signal −1.0 V and threshold +2.0 V is 3.0 V. The sheet does not promise the comparison outside that range. I did not find a separate absolute maximum on differential voltage.

5 V held in 50 Ω mode is 5/49.8 = 100 mA, 0.25 W in each 24.9 Ω. The generator comment says those parts are 0.4 W. I did not re-read the resistor sheet. Inside 0.4 W if the comment is right.

**Smallest fix:** the README patch, which narrows the claim to what the sheet allows. If the advertised AC-mode range is required, clamp at the TAP node (before the 100 Ω) so the clamp current does not enter the pin, and raise the threshold floor to VEE+1.5. That is a copper change. I did not draw it.

### F3 — ADS7953 supply order

**Severity:** major. **Confidence:** verified.

**Place:** `gen/blocks2.py`, the `conn` dict for U1220. Pin 21 and pin 32 `+VA` = `3V3_A`. Pin 28 `+VBD` = `3V3_D`. Confirmed in `work/audit_model.txt`.

**Evidence:** `ads7953.txt`, section 10, Power Supply Recommendations: the analog supply is always greater than or equal to the digital supply. Each rail is a TPS7A2033, model window 3.234–3.366 V. Nothing forces them to track. Worst case `+VBD` is 0.13 V above `+VA`. 0.14 V is below a hard diode drop, so I do not claim the ESD structure between the rails is in hard conduction. The rule is written as "always". The part file's `+VBD` maximum does not encode "≤ +VA", so the supply checker cannot see it.

**Smallest fix:** `patches/generator-before-order.diff`, `+VBD` from `3V3_A`. One net. Regenerate, and check that pin 28 still reaches a decoupler. I did not measure that route.

### F4 — Fan current-limit resistor

**Severity:** major. **Confidence:** verified.

**Place:** `gen/blocks2.py`, R1401, `R("9k09")` from `ILM_FAN` to ground. Comment says 0.37 A. README fan row repeats 0.37 A.

**Evidence:** `tps25947.txt` recommended operating conditions: ILM pin resistance 549 to 6650 Ω. 9.09 kΩ is above that window. The other eFuses are inside it (U1301 and U1351 at 6.65 kΩ, the top). Outside the window the 0.37 A figure is not a specified operating point. The part still has its own switch-current maximum (5.5 A in that same table), so a fan short is not unlimited. The claim that is false is the 0.37 A limit.

**Smallest fix:** same generator patch, R1401 to 6.65 kΩ. That is the window's top, about 0.5 A, still above a quiet fan's start surge (the comment's own 0.05–0.15 A running, twice that starting). Footprint size does not change. BOM only, after regenerate.

### F5 — Overhang not held

**Severity:** major. **Confidence:** likely, not a dimensioned measurement.

**Place:** holes H3 `(65.50, 63.25)`, H4 `(65.50, 6.70)`, 56.6 mm forward of J101 at `x = 8.90`. H5–H7 at `x = 164.5` and `x = 104.5`. Outline 168.0 × 68.5 mm. Occupied length about 178 mm once the end-launch barrels are on.

**Evidence:** I opened UG1182 v1.7 figure 2-1 (printed page 11). It is a photograph. The guide says the figure is visual only. The FMC connectors sit at a board edge in that photograph; there is no shelf on the order of 56 mm past them. I could not resolve callout numbers at the resolution I rendered, and the fab drawing is not in the tree. A helper measured the placed holes against `gen/floorplan.py` and they match; I confirmed the outline and the connector frame earlier in this review, not every hole. ZC706 and ZedBoard mechanical drawings are not on disk. Fit there is not established.

H5–H7 bolt only to the user plate in `docs/BRINGUP.md`. Without that plate, a wrench on the far jacks loads the FMC connector. On the ZCU102 the lever is the overhang past the carrier edge, not a 76.5 mm stance. The project's "first 76.5 mm on four standoffs" is not supported for this carrier.

**Smallest fix:** procedure, not copper. State in the bring-up note that the plate is required before any load on the far end, and that H3/H4 are not a ZCU102 support. A 5 mm hex at H1/H2 overhangs the long edge by 0.14 mm (helper measurement; I did not re-measure the hex). Minor.

### F6 — Threshold map

**Severity:** minor. **Confidence:** verified.

**Place:** `gen/blocks2.py` `front_end`, the three resistors after the TLV3801 add. Comment says the feedback pulls the threshold 2.9 % of the way to the output common mode.

**Evidence:** DC path from the op-amp output (`n_TH`) to `IN+` (`n_REF`) is 100 Ω + 100 Ω = 200 Ω. The 100 nF is on `n_TH_F` and does not shunt DC. The 3.3 kΩ is from `OUT+` to `n_REF`. Fraction toward the output is 200/3500 = 5.7 %, not 100/3400 = 2.9 %. At a −1.0 V setting and a 1.2 V output common mode, the pin is about 125 mV above the setting, roughly 60 mV more than the documented map. The AC step is still 350 mV × 100/3400 = 10.3 mV: the capacitor holds the first 100 Ω, and that half of the comment is right. I re-derived 10.3 mV from the same resistors and from `tlv3801.txt` (350 mV VOD).

**Smallest fix:** correct the comment and whatever software inverts the 2.9 % map. No part change.

### F7 — LMG input pulled to the other 5 V

**Severity:** minor. **Confidence:** verified.

**Place:** `gen/blocks2.py`, R795 10 kΩ from `5V0_TX` to `TX_INH`. U1101 pin 6 `IN−`. VDD is `5V0_OUT`, a different TPS7A94.

**Evidence:** `lmg1025.txt` recommended input 0 to VDD; absolute maximum −0.3 to VDD+0.3. Both rails are 4.905–5.055 V. Worst case the pin is 5.05 V on a 4.91 V VDD: 140 mV over recommended, inside VDD+0.3, about 14 µA through 10 kΩ. If `5V0_OUT` is down (the F1 short, or before that regulator rises) and `5V0_TX` is up, the pin is above VDD+0.3. The 10 kΩ keeps that current near 0.1 mA. Not a normal power-up damage path: both regulators share `5V5_SW`, and `IN+` is held low.

**Smallest fix:** pull `TX_INH` to `5V0_OUT` instead of `5V0_TX`. One net. I did not put it in the generator patch; it is not required to order if the 140 mV is accepted.

### F8 — OVLO at the top of the jack window

**Severity:** minor. **Confidence:** verified against the table; the divider arithmetic is the helper's, and it matches 402 kΩ/56.2 kΩ.

**Place:** U200 pin 2, `JACK_GOOD`, 402 kΩ/56.2 kΩ from `JACK_IN`.

**Evidence:** `tps25947.txt` OVLO recommended 0.5 to 1.5 V, absolute maximum 6.5 V. At a 15 V jack the pin is about 1.8 V: over 1.5 V, under 6.5 V, and still above the 1.2 V threshold, so the priority mux still works. The design wants this eFuse off while the jack is good. Leakage is specified only inside 0.5–1.5 V.

**Smallest fix:** none for the order. Accept it, or note the leakage is unspecified at the top of the jack window.

### F9 — Loop margin at the table's VCO gain

**Severity:** note. **Confidence:** verified (script re-run, plus one extra point).

**Place:** `sim/loop_tolerance.py`, DESIGN_NOTES 19.10. RSET 5.1 kΩ, CP code 7 assumed.

**Evidence:** Charge-pump current 1.63/RSET×(1+CP) = 2.557 mA, matching the script. At C2/C3 5 % and the project's 40–80 MHz/V, worst phase margin 46.7°. The electrical table (`max2871.txt`) says 100 MHz/V typical and does not give a min or max. At 100 MHz/V and 5 % the corners I ran were 44.3–47.5°. 47° is enough for this loop only if 40–80 MHz/V is the right range. The table does not promise that. CP code 7 is not confirmed in gateware.

**Smallest fix:** cite the table in DESIGN_NOTES 19.10. Not a part change.

### F10 — VCXO control above 3.0 V

**Severity:** note. **Confidence:** likely. A helper read `vcxo25.txt` (control 0.3 to 3.0 V, no absolute maximum stated) and the DAC path (DAC8551 to the TS5A3159 to 100 Ω, so full scale is not divided). I did not re-read that oscillator sheet. DAC full scale is `3V3_A`, 3.23–3.37 V. Software may never command it. Include it so it is not lost.

**Smallest fix:** clamp the DAC code. No copper.

### F11 — End-launch thickness

**Severity:** note. **Confidence:** verified.

**Place:** Amphenol 132322, drawing rev D. Slot 1.73 mm, called out for a 1.57 mm board. Signal pad 4.25 × 1.50 mm from the edge; grounds inset 0.30 mm, 3.95 × 1.50 mm, centres ±2.77 mm. The footprint matches that drawing. Stack JLC08161H-7628 is 1.6028 mm without mask. `ORDER_NOTES` already asks for finished thickness ≤ 1.70 mm, because JLCPCB ±10 % reaches 1.76 mm.

**Smallest fix:** already written. Measure the finished board. If the note is ignored, the jack may not seat.

### F12 — Vertical SMA not checked

**Severity:** note. **Confidence:** not checked.

**Place:** BWSMA-KE-Z001, thirteen jacks. `TO_FETCH` item 13. The placed 3D model is a different Amphenol part. The edge-mount BWSMA-KWE-Z001 file on disk is a catalog page with no pad dimensions; the footprint (signal drill 1.30 mm, grounds on a 5.10 mm square) could not be checked against a drawing. Web fetch was blocked. I did not retry it.

**Smallest fix:** none until the drawing is in the tree.
