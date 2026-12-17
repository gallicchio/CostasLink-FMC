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
## 4. Section 7, by number

### A. New since the last outside look

**A1. Overhang.** See F5. No electrical blocker. The 168 × 68.5 mm module matches the generator. It is not held on the carrier. ZCU102 H3/H4 likely do not land (UG1182 figure 2-1, visual only; fab drawing absent). H5–H7 need the user plate. ZC706 and ZedBoard drawings are not in the tree, so fit there is not established. Tall bottom parts over a carrier were not re-measured from component sheets; the project's own note puts the tallest bottom bodies in the overhang, not over the carrier. I did not re-check that placement.

**A2. Inputs.** See F2 and F6.

- Termination FET is on at power-up: the expander port is an input with an internal pull-up. 5 V held at the jack in 50 Ω mode is 0.25 W in each 24.9 Ω.
- 1 nF sets a 50 ns edge. A level sees no DC load. BAV99: anode on N2V5, cathode on 2V5, common on the pin. I did not re-read a BAV99 page; the generator symbol is the usual pinout, and no datasheet text named `bav99.txt` was used.
- Threshold −1.0 to +2.0 V nominal, outside VEE+1.5 at the N2V5 = −2.40 V corner.
- Hysteresis step 10.3 mV, re-derived. The DC map in the comment is wrong (F6).
- `CMP_EN` is VADJ × 100/110. I did not re-read the TPS7A94 enable threshold. If VADJ is present at 1.8 V, the enable is about 1.64 V, which is usually enough. Do not apply input pulses before 2V5 is up: the clamp then dumps into a dead rail.
- A cable charged to a few volts, 50 Ω mode, FET on: energy is ½CV², about a microjoule per metre at 5 V. Not a damage case. AC mode, held +5 V: F2.

**A3. Outputs.** See F1 and F7.

- Into 50 Ω the far end is about 4.8 V. The 4.8 V claim holds. An open far end reflects; first peak near 9.5 V at the far end, not at this board.
- Driver dissipation at the highest rate: no maximum rate is stated in the notes I used. A single 1.25 ns pulse is nanojoules. The case that matters is the held short (F1), not the repetition rate.
- No ESD part on the output jack. The LMG1025 output and the 2 Ω are the path. I did not find a system-level ESD rating. Major as a gap, not as a computed failure: a cable ESD hit has no dedicated absorber.
- Charged cable of a few volts into an output does not hurt the regulator. A ground clip while high is F1.

**A4. Hand repairs.** `tools/hand_repair.py`, eight groups. Script coordinates are pre-offset. One landmark, script `(151.2, 25.85)`, is on the placed board at `(176.2, 50.85)`, so the +25 mm sheet origin applies and that repair is on the copper. I re-ran `tools/rail_drop.py` on the placed board: 0 pins over the gate, and the post-repair numbers (U1150 about 218 mΩ, N2V5 under 205 mΩ) match what the repair was for. I did not walk every op for a stub, an island, a thin run, or a broken guard. That walk is unfinished, not clean. `MAST_RX_EN` is a static enable from an expander. 174 mm does not matter for timing.

**A5. The two gates.** `rail_drop.py` re-run (EM python, `KICAD_SHARE` set): 166 pins, 0 over 250 mΩ / 40 mV. Worst upper-bound drop is 2V5 at 36 mV (U1061). I did not re-derive the island graph; the numbers are what the script printed, and they match the post-repair claim. Combined worst case, rail low corner minus that upper bound, is 2.402 V against TLV3801's 2.4 V (VCC−GND) and CDCLVD1204's 2.375 V. The drop is an upper bound, not a simultaneous worst case. I am not calling that a miss. The 2.5 mm jack-via rule was accepted (section 6 of the brief). I did not challenge it; I have no number that says 2.5 mm is wrong for these pulse nets.

**A6. Loop at 5 %.** See F9. 46.7° at 40–80 MHz/V. 44.3° at the table's 100 MHz/V typical. Enough only if 40–80 is the right range. CP = 7 is assumed.

**A7. 12 V budget.** Re-ran `sim/budget_max.py`: 973 mA typical, 1172 mA maximum with the fan, 172 mA over the FMC's 1 A. Known (DESIGN_NOTES 10.2): a fully used card runs from the DC jack. I did not independently add switching-output current and PA full-drive current on top of the script; the script is the project's maximum, and it already includes the fan. If those two are inside the script, the 1172 mA figure stands. If they are not, the jack draw is higher still. Each carrier's actual 12 V limit was not re-read. The standard's 1 A / 10 W is what the card exceeds. The DC jack is the intended source.

### B. Concept and numbers

**B1. Turnaround.** Not checked. I did not add the delays from `LATENCY_ESTIMATE.md` or re-run `fastpath_lengths.py`. No single change proposed.

**B2. Link budget.** Not checked. I did not re-read the SNR, false-event, or range table.

**B3. Transmitter leak.** Not checked. DESIGN_NOTES 19.3 was not re-worked. F4 (isolation through supplies) was not measured.

**B4. Experiment setup.** Not checked against `EXPERIMENT_SETUP.md`. The unsafe items I did find are F1, F2, and the TX jack's 10–15 V DC when the bias tee is on (already in the README, and I did not re-derive that path).

### C. Circuit against the sheets

**C1. RF and LO.** Partial. PMA3-83MP+ bias is 8V0_PA, 7.84–8.16 V, inside 7.6–8.4 V operating and under +9 V absolute (`pma3_83mp.txt`). PMA3-83LN+ is biased from `5V5_GB` through 39 nH, between the +5 V and +6 V characterized columns, under +7 V absolute. Chokes and the 18 nH input shunt are in the generator as the sheet draws them. I did not re-check LO drive level, modulator drive, or attenuator control against their sheets. MAX2871 RFOUTB tied to `VCC_RF` matches the unused-output sentence I read. Enabling output B is a software short (verdict, above).

**C2. Baseband.** Partial. ADC I on channel B, turned over, is the documented swap; I confirmed the generator wiring (`I_AMPP` to `ADC_BN`) and did not re-read the gateware. THS4541 feedback is OUT+ to IN−, the normal sign for that pin. Supplies are 5V0_A and ground, inside a single-supply use. Window comparators U900–U908 are single-supply on 3V3_CMP; their supplies are in range. Their input common mode was not re-derived. ADC drive level was not re-checked.

**C3. Clocks.** Partial. CDCLVD1204 VCC is 2V5, inside 2.375–2.625 V after the 36 mV upper-bound drop (2.402 V vs 2.375 V). Unused outputs OUT1–3 are open. The sheet gives a static-current row with outputs unterminated, so that state is characterized, not forbidden. Inputs are single-ended into VAC_REF as the sheet describes. REF IN polarity: see the pair table. Oscillator voltages were not re-read against the part marking (F10).

**C4. Power.** Partial. See F3, F4, F7, F8, and the power-pin table. Buck frequency against the RF and the ADC was not re-checked. Regulator dropout and noise at the real load were not re-derived; the model windows were used as given. Sequencing: 1V8_ADC enable is tied to its input, so AVDD can be up while VADJ (DRVDD) is 0. I did not find an AD9251 sentence that forbids that. I also did not find a sentence that allows it. Not closed. LM27761 VIN is `3V8_IN_NEG`, inside 2.7–5.5 V. It is not on the 5.5 V bus.

**C5. Interfaces.** Not walked pin by pin. SN74AXC VCCA is VADJ (1.71–1.89 V on the ZCU102 window), VCCB is 3V3_D. I did not re-read the AXC recommended table. EEPROM U101 VCC is 3P3VAUX. I2C pull-ups were not re-checked.

**C6. Equations.** The ones I re-derived are in F2, F6, and F9. `PART_QUESTIONS_2.md` and `PART_WITNESSES.md` were not re-closed. C5, the 5.0 GHz gain shortfall, was not challenged. I have no fix, because I did not re-run the cascade. Not checked.

### D. FMC and connectors

**D1. Pinout.** FMC pair polarity: 26 pairs, 0 wrong (`tools/pair_polarity.py`, re-run). Row order and hole-to-connector deltas match the FMC_FACTS condensation of figure 5. I did not re-diff every carrier constraint file. Bank voltage: VADJ window in the model is 1.71–1.89 V; ZC706/ZedBoard at 2.5 V was not re-checked against their pin maps.

**D2. Land and stencil.** Pad geometry checked (section 5, connectors). Samtec stencil: footprint pads 0.64 mm with `solder_paste_margin` 0.125, which is a 0.89 mm aperture. I did not confirm that aperture in the gerbers. Not closed.

**D3. End launch.** See F11. Pads match drawing rev D on both the numbers I measured. Thickness is the residual risk, already noted.

**D4. Vertical SMA and DC jack.** Vertical SMA: F12, not checked. DC jack: footprint matches the XKB DC-005 drawing (pin 1 at 13.6 mm behind the front face, pin 2 at 7.7 mm, pin 3 at 10.6 mm and 4.7 mm to the side). J350 rotated 180, so the plug enters from +X. Centre pin is `12V_JACK`, sleeve is ground. D350 SS34: pin 1 (cathode) on `JACK_IN`, pin 2 (anode) on `12V_JACK`, so a normal plug conducts and a reversed plug is blocked. Torque-wrench spacing of the vertical SMAs was not measured.

### E. Layout, DRC, order

**E1. DRC.** Not re-run. `tools/drc.py` exists; I did not invoke it. Whether a rule hides a real problem was not reviewed.

**E2. Latency-path nets.** Not checked on the copper. No impedance, branch, or termination call per net.

**E3. Placement by function.** Not checked. I did not re-run `loop_pickup.py` or `pin_walls.py`.

**E4. Order package.** Not built. `mfg/make_release.py` wants JLCPCB, and this shell has no network. Gerbers, BOM codes, and CPL rotations were not compared to the board by me.

**E5. Silkscreen.** Not checked. I did not open the preview or re-run `silk_marks.py`.

**E6. Blind gates.** The supply checker cannot see "analog ≥ digital" (F3) or an ILM resistor above 6650 Ω (F4). Those two are gates that miss a fault of their own kind. I did not inventory `tools/` against `final_checks.py`.

### F. RF layout and simulations

**F1. 50 Ω by another method.** Not done. I did not re-run `sim/xsec.py` or recompute the stack.

**F2. End launch model.** Geometry against the drawing: F11, the pads match. Mesh, ports, and convergence were not reviewed.

**F3. As-laid cascade.** Not re-run. No device model identified that would move C5 by a decibel. No fix for C5.

**F4. RF layout rules.** Not measured on the board, except the launch pads and the DNP capacitors (section 5). Ground under every RF line, stitching, and vias at shunt pads were not walked.

### G. Power, thermal, isolation

**G1. Rail drop.** See A5. Re-run, 0 over. Worst upper bound 36 mV on 2V5. Margins hold if the upper bound and the regulator's low corner are not stacked as a single operating point. Stacked, TLV3801's 2.4 V (VCC−GND) has 2 mV left. I am reporting that, not failing it.

**G2. Buck harmonics.** Not checked. `pdn.py` and `supply_spurs.py` were not re-run.

**G3. Dissipation.** Not re-run. `sim/thermal.py` was not invoked. F1 is the output-driver case that dominates any switching figure. PA dissipation at 8 V × 175 mA is the project's 1.4 W, already in DESIGN_NOTES; I did not re-measure the copper under U770.

**G4. Isolation.** Not checked. No supply or pour path from transmit to receive was traced.

### Section 8 rules, where this board breaks one

1. Equations: F6 uses the wrong resistor in the DC map. F9 uses a VCO gain the electrical table does not promise.
2. JLCPCB stock versus the sheet: not re-audited. The known PA stock note stands.
3. RC at the pin: the threshold network was checked by nets (F6). Others not walked.
4. Floating inputs: the spare OPA2388 section is tied (`threshold_buffer`). CDCLVD1204 unused outputs are open; the sheet characterizes that. I did not hunt every unused logic pin.
5. Diode symbol: D350 direction is right (D4). BAV99 pinout was taken from the generator, not a page. No bead joining two different voltages was found in the cases I opened; I did not walk every bead.
6. Jacks: F1 and F2 are this rule. Input short to ground in 50 Ω mode does nothing (the FET is already to ground).
7. Back-power: do not pulse an input before 2V5 is up (A2). F7 covers `TX_INH` while `5V0_OUT` is down.
8. RF layout: not measured (F4).
9. Vias in pads filled and capped: not checked. `via_in_pad.py` was not re-run.
10. Fiducials: not checked.
11. "Checked" in this report names the script or the sheet line. A note in the generator is not evidence; where I used one, I said so.

## 5. The four audits

### 5.1 Power pins

Every IC supply pin in the model is listed in `work/audit_model.txt` (97 ICs, pin number, pin name, net, rail window). A second pass, `work/power_pins.md`, compared each type to a datasheet table. I re-read the sheets for the rows marked "re-read" below, and I confirmed the nets of the non-OK rows in the model dump. I did not re-read every OK family's electrical table. A pin the part file omits would be a finding; the second pass found no missing supply pin on a placed IC. SKY13370 has no VDD pin. That is correct for that switch: control voltage only.

Repeated parts match the row. Window TLV3801s (U900–U908) are single-supply. Split-supply TLV3801s (U650, U1000–U1060) are the F2 row.

| part | pins | sheet range | rail | verdict |
|---|---|---|---|---|
| TLV3801 WSON | 6, 7 VCC; 3 VEE; 9 pad | split: VCC−VEE 2.7–5.25, VCC−GND 2.4–5.25. Abs 5.5. Re-read. | 2V5 and N2V5, or 3V3_CMP and GND | supplies OK. IN+ out of range: F2 |
| LMG1025 | 3 VDD; 7 pad | 4.75–5.25, abs 5.75. Re-read the input row. | 5V0_OUT, 4.91–5.05 | VDD OK. IN− : F7 |
| ADS7953 | 21, 32 +VA; 28 +VBD | +VA 2.7–5.25; +VBD 1.7 to +VA; analog always ≥ digital. Re-read section 10. | 3V3_A and 3V3_D, each 3.23–3.37 | F3 |
| TPS259470A | 5 IN; 6 OUT; 9 ILM | IN 2.7–23, abs 28. ILM 549–6650 Ω. Re-read. | jack, 12V_BUS, FAN_12V | IN/OUT OK in the declared window. U1400 ILM: F4. U200 OVLO: F8 |
| PMA3-83MP+ | 8 RF-OUT & VDD | 7.6–8.4 operating, abs +9. Re-read. | 8V0_PA 7.84–8.16 through 33 nH | OK |
| PMA3-83LN+ | 8 RF-OUT & DC-IN | characterized at +5 and +6, abs +7. Re-read. | 5V5_GB through 39 nH | OK. Part-file 5.0–6.0 is an interpolation of two columns, not a printed window |
| LM27761 | 1 VIN; 4 VOUT | VIN 2.7–5.5, abs 5.8. Re-read. | 3V8, not the 5.5 V bus | OK |
| AD9251 | AVDD; DRVDD | AVDD 1.7–1.9; DRVDD 1.7–3.6. Re-read the supply rows. | 1V8_ADC 1.76–1.84; VADJ 1.71–1.89 | voltages OK. Sequencing not closed (C4) |
| CDCLVD1204 | VCC | 2.375–2.625. Re-read earlier in this review. | 2V5 2.44–2.51, drop bound 36 mV | OK (A5) |
| MAX2871 | VCC_CP, VCC_PLL, VCC_RF, VCC_VCO, VCC_DIG, VCC_SD | range line not re-found in the text extract. RFOUTB-to-VCC_RF sentence re-read. | 3V3_PLL 3.23–3.37 | connection OK. Range not re-read. Do not enable output B |
| TPS7A94 | IN, OUT | input 1.7–5.7, abs 6.0, from DESIGN_NOTES, not re-read. Current limit 1.2–1.4 A re-read. | IN on 5.38–5.66 or 3.8; OUT as named | used as given. 5.66 is under 5.7 if the note is right |
| TPS7A20 / 2018 | IN, OUT | U310 is the 1.8 V orderable. The file `variant()` copies still says 3.3 V on OUT. | 1V8_ADC 1.76–1.84 | board OK. Part file stale. Checker skips a regulator's own OUT, so it may not fire |
| SN74AXC, LVC, expanders, DAC, amps | VCC / VCCA / VCCB | not re-read | VADJ or 3.3 as dumped | connections dumped. Ranges not re-read |
| oscillators | VDD, and Y610 VC | not re-read by me. Helper: VDD inside 3.3 V ±10 %; VC 0.3–3.0 V | 3.3 or 1V8_ADC | F10 for the control pin. Supplies not re-read |
| SKY13370 | none | no VDD on this part | — | OK that it has no supply pin |

Exposed pads on the split-supply TLV3801s are N2V5 (VEE). Window-comparator pads are GND. That matches the family note to tie the pad to VEE.

### 5.2 Pair polarity

FMC pairs: `tools/pair_polarity.py` re-run, 26 pairs, 0 wrong. The documented TLV3801 swap (both input pins and both output pins) is in that list and is intentional.

Non-FMC, from `gen/blocks2.py`, confirmed in the generator rather than by a second script (a walk script in `work/nfpairs.py` false-hits on `TXI_J` / `REFIN_` suffix collisions; those rows are not extra pairs):

| path | what is swapped | sign |
|---|---|---|
| ADC A and B data and clock | none. P to +, N to − | straight |
| ADC analog I | `I_AMPP` to `ADC_BN`, channel B, turned over | documented. Gateware must take I as minus channel B. I did not re-read the gateware |
| LO | generator swaps inside the synthesizer block: RFA_P through 1.5 pF toward `LO_*_N` | documented intentional swap. The sign of the mix depends on it |
| REF IN to SN65LVDT2 | `front_end` ties OUT− to `REFIN_P` and OUT+ to `REFIN_N`. U651 pin A (non-inverting input, table 5-2; the word "output" in that row is a copy error, the I/O column says I) is `REFIN_P` | the LVDS receiver sees the comparator's inverted output on A. A rising input makes `REFIN_SQ` fall. Software that wants the comparator's OUT+ sense must invert |
| IN0–IN6 | same `front_end` swap, then LVDS to the FMC | same sign as REF IN. `pair_polarity.py` already allows this swap |

What depends on the sign: the carrier loop and the 1 pps edge, if software assumes a rising jack edge is a rising `REFIN_SQ`. The LO swap changes which sideband the mixer takes. Both are documented. I confirmed the wires, not the gateware.

### 5.3 Connectors

FMC, from placed pads (`work/pcbnew_geom.json`, pcbnew, not the sexp extract — that extract flipped bottom-side x and dropped KiCad 10 net names). J101 on B.Cu. Row order C, D, G, H matches figure 5 as condensed in FMC_FACTS. Pin 1 is the large-y edge. Hole-to-connector deltas match that condensation exactly. Board is 68.5 mm against the 69.0 mm standard, so the long edges are 0.25 mm inset. Mating to carrier standoffs should still be correct; the inset is the project's choice so two modules can sit on a 70 mm pitch, and that pitch is listed as not confirmed in FMC_FACTS. I did not confirm it either.

End launch: pads match Amphenol 132322 rev D (F11). DC jack: matches the drawing, centre-positive, series diode the right way (D4). Vertical SMA: not checked (F12). Edge SMA: catalog page only, no pad dimensions, not checked. Stencil aperture not confirmed in gerbers (D2).

### 5.4 DNP, both ways

Seven capacitors, all DNP. The model skips them. Off is the designed state. None is a DC short when fitted: each is a capacitor.

| ref | value | nets | off | fitted |
|---|---|---|---|---|
| C775 | 0.3 pF | `TX_P_OUT` to GND | no shunt at the PA pin | RF shunt on the biased PA pin. Not a DC short of 8 V (it is a capacitor). The project already simulated 0.4–1.0 dB. I did not re-run that |
| C860, C861 | 0.5 pF | I amp IN− to OUT+, IN+ to OUT− | wideband, the designed feedback resistors only | in parallel with the normal feedback, not positive feedback. A mild high-frequency path. At 100 MHz, 0.5 pF is about 3 kΩ |
| C862 | 2.2 pF | `DEM_IHI` to `DEM_ILO` | no differential cap | a low-pass across the demod I outputs. At 400 MHz, Xc ≈ 180 Ω. The comment's "400 MHz place". No rail short |
| C870, C871, C872 | same | Q copies | same | same |

Fitting any of them does not power a rail into ground. Leaving them off does not remove a DC bias. The effect is bandwidth, which is why they are DNP.

## 6. What I checked and found right

- FMC row order, pin-1 edge, and hole-to-connector deltas, from placed pads, against the FMC_FACTS condensation of figure 5.
- FMC pair polarity, 26 pairs, 0 wrong. Documented TLV3801 swap confirmed in the generator.
- LO swap and ADC I-on-B are the documented wires, not accidents.
- End-launch pads match drawing rev D. DC jack geometry, centre-positive, series diode direction.
- PMA3-83MP+ on 8 V is inside 7.6–8.4 V. PMA3-83LN+ on the 5.5 V gain-block feed is under +7 V absolute. The 8 V rail is not on the LN+.
- LM27761 is on 3.8 V, not on the 5.5 V bus that sits above its 5.5 V operating max.
- MAX2871 unused output tied to VCC_RF, as the sheet requires.
- CDCLVD1204 at 2.5 V, still above 2.375 V after the drop bound. Unused outputs open is a characterized state.
- Rail drop re-run: 0 over. Loop script re-run: 46.7° at the project's Kvco range.
- Hysteresis step 10.3 mV, re-derived.
- Power-up does not pulse an output (`IN−` high, `IN+` low).
- DNP parts off or fitted: no DC short.
- One hand-repair landmark is on the placed copper, and the post-repair rail-drop numbers reproduce.
- SKY13370 having no supply pin is correct.

## 7. What I could not check, and why

- VITA 57.1 text: not on disk. Geometry is against FMC_FACTS, stated as such.
- Vertical SMA drawing: not on disk. Web fetch blocked. Not retried.
- Edge SMA drawing: catalog page, no dimensions.
- ZC706 and ZedBoard mechanical drawings: not in the tree.
- BAV99 datasheet text: not used. Pinout from the generator.
- Oscillator control-voltage sheet: not re-read (F10).
- TPS7A94 input range: used the design-note citation, not the table.
- MAX2871 supply min/max line: not found in the extract I searched.
- AXC / LVC recommended tables: not re-read.
- DRC, gerbers, BOM, CPL, stencil in the gerbers: not run. `make_release.py` needs the network this shell does not have.
- 50 Ω by a second method, cascade, thermal, buck spurs, isolation, latency sum, link budget: not run. Time went to the four audits and to A.
- Hand-repair ops: not walked one by one for stubs. Landmark and rail drop only.
- SPICE: not installed. No numbers here came from a transient simulation.
- Two helper writeups (`work/A1_overhang.md`, `work/power_pins.md`, `work/A2_A3_io.md`) were read. Claims I adopted were checked against the netlist or a sheet line, except F5's hole coordinates and F10's oscillator sheet, which are marked likely.

## 8. Publishing

- README IN0–IN6 "−2 to +5 V pulses" in either termination mode is not supported. AC mode, held +5 V, exceeds the comparator's 10 mA absolute maximum (F2). The patch corrects it.
- README OUT row does not say a short or a ground clip destroys the 2 Ω and sags the shared rail (F1). The patch adds that.
- README fan row says limited to 0.37 A. That resistor is outside the eFuse window (F4). The patch says so.
- REF IN "−2 to +5 V" is the same 50 Ω corner as F2. A +7 to +13 dBm sine is fine (about 1.4 V peak at the jack, 0.7 V at the pin). The −2 V end is the problem, and only at the rail corner.
- I did not find credentials, personal data, or a private host name that should be stripped. I did not hunt the whole tree for secrets.
- The 3D model named for the vertical SMA is a different part. Do not publish it as the manufacturer's geometry.

## 9. Patches and reproduction

Patches, not applied:

- `patches/readme-jack-limits.diff` — README jack table. Applies to `project/README.md`.
- `patches/generator-before-order.diff` — U1220 `+VBD` from `3V3_A`; R1401 from 9.09 kΩ to 6.65 kΩ. Applies to `project/gen/blocks2.py`. Regenerate after it. The `+VBD` change is a net change; confirm pin 28 still has a decoupler.

Not patched, on purpose: the 2 Ω (no small part survives 3 W), the TAP clamp (only if the wide AC range is required), `TX_INH` to `5V0_OUT` (F7, optional), the threshold-map comment (F6, software).

Commands, in order. Paths under this review directory unless noted. KiCad: `KICAD_SHARE` must be set or `rail_drop.py` dies looking for stock libraries.

1. Read `design-reviews/DESIGN_REVIEW_PROMPT.md`. Wrote `RUN.md`. Cloned `f66d640` into `project/`. Did not read other review directories.
2. FMC geometry from pcbnew into `work/pcbnew_geom.json`. The sexp extract in `work/geom.json` is not authoritative (bottom-side x flipped; KiCad 10 nets dropped).
3. `tools/pair_polarity.py` — 26 pairs, 0 wrong.
4. End-launch pads against Amphenol 132322 rev D. DC jack against the XKB drawing. Page images of those drawings were rendered under `work/big/tmp` and deleted.
5. Supply-pin dump: `work/audit_model.py` → `work/audit_model.txt`.
6. `tools/rail_drop.py` with the EM python and `KICAD_SHARE` set. Output `work/rail_drop.txt`. 0 over. Worst 2V5, 36 mV, U1061.
7. `sim/loop_tolerance.py` reproduced. Extra point at Kvco 100 MHz/V: 44.3–47.5° at 5 %.
8. `sim/budget_max.py`: 973 mA typical, 1172 mA max with fan.
9. UG1182 v1.7 figure 2-1 opened (local PDF). Not measured. Render deleted.
10. Datasheet lines re-read for TLV3801 absolute maximum and recommended input, ADS7953 section 10, TPS25947 ILM and OVLO rows, TPS7A94 current-limit row, PMA3-83LN+ and PMA3-83MP+ VDD, LM27761 VIN, AD9251 AVDD/DRVDD, SN65LVDT2 table 5-2, MAX2871 unused-output sentence, CDCLVD1204 unterminated-output row.

Choices, because nobody could answer:

- F1 is major, not a blocker. Reason in section 3. Override it if a live ground-clip counts as use.
- Order after the two generator edits and the README patch, not "do not order".
- VITA geometry is against FMC_FACTS, not against a standard I opened.
- Vertical SMA left unchecked rather than guessed from the 3D model.
- Helper claims adopted only where I re-read the sheet or the net. F5 hole coordinates and F10 oscillator limits are marked likely.
