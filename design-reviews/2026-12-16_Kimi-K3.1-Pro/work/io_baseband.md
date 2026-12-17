# I/O, baseband, interfaces, and equation audit — rev B `f66d640`

## Scope, method, and verdict

This fragment independently covers **A2, A3, C2, C5, C6**, and the group rules for jacks, charged cables, misplaced ground clips, floating inputs, diode orientation/paths, and related back-power/stress questions. It is not a whole-board ordering verdict.

The reviewed source files are clean at `f66d640b4baf992861307cdad44cf1e63ec03880`. A direct comparison of all **843 model components and 2,766 exported pin nodes** passed (`work/io_baseband/netlist_compare.log`). The currently exported netlist differs from the committed netlist only in its timestamp.

**Scoped verdict: address the six major findings before ordering.** The ordinary baseband divider, clock, translator, and LVDS/CMOS interfaces are largely sound, but several power-off and external-fault states are outside component ratings. The transmit-trim equation and the AC-terminated negative-input transfer are also wrong as documented. Confidence labels below refer to reproduction of the circuit and limit; they do not imply that destructive testing was performed.

## Findings

| ID | Severity | Confidence | Area | Finding | Smallest fix |
|---|---|---|---|---|---|
| IO-01 | major | verified | A3, group 7 | LMG1025 inputs can be driven while `5V0_OUT` is off | Move R795 to `5V0_OUT`; add power-good-qualified isolation/current limiting on every `OUTn_3V3` input and verify all power states |
| IO-02 | major | verified | A2, groups 6–7 | A held +5 V input with ±2.5 V off can exceed the TLV3801's 10 mA input limit; AC mode also overloads the 100 Ω 0402 | Use a clamp with guaranteed current sharing and resize the series path, or prevent powered sources before `2V5`/`N2V5` are valid |
| IO-03 | major | verified | A2, C6 | In AC mode the termination FET body diode changes negative DC levels instead of passing them | Use back-to-back termination FETs, or restrict/document/calibrate the negative range |
| IO-04 | major | verified | A3, groups 6–7 | OUT0–OUT5 have no safe continuous-short or externally driven/ESD rating | Add coordinated current limiting and jack protection; rate the series parts and verify short, open, charged-cable, and ESD behavior |
| IO-05 | major | likely | C2, group 7 | The independently powered demodulator can overdrive a disabled/unpowered THS4541 | Sequence `5V0_A` with `5V0_RX`, or disable the demodulator until the THS4541 supply is valid |
| IO-06 | major | verified | group 6 | REF OUT's hard short exceeds the 33 Ω/0402 and buffer ratings | Increase R670 to 39 Ω, 0805/≥0.125 W, then recheck level and waveform; add suitable jack protection |
| IO-07 | minor | verified | C6 | Transmit trim is about 103 µV/step per pin, not 46 µV | Correct software/calculations, or change each 909 Ω trim resistor to about 2.03 kΩ to retain 46 µV/step |
| IO-08 | minor | likely | C6 | If fitted, C862/C872 form roughly a 954 MHz differential pole, not 400 MHz | Use about 5.2 pF for 400 MHz and verify with the FDA model/bench, or correct the note |
| IO-09 | minor | verified | C2, C5, C6 | Required ADC/DAC initialization is incomplete in the design/bring-up notes | Add explicit AD9251 and DAC60508 register sequences, including the ADC shadow-register commit |
| IO-10 | note | verified | C6 | `PART_WITNESSES` closes pin transcriptions, not functional readiness; a few schematic notes are stale | Narrow its conclusion and correct the 100 Ω/1 kΩ, threshold-filter, and expander-supply notes |

## Finding details

### IO-01 — LMG1025 input back-power is not prevented

**Place:** `gen/blocks2.py:252` (R795), `:550–590`; U1101/U1111/U1121/U1131/U1141/U1151 pins 1 and 6, U1100–U1150, and `5V0_TX`/`5V0_OUT`.

Each LMG1025 has `IN+` driven directly by a 3.3 V translator output (`OUTn_3V3`), while `IN-` (`TX_INH`) is pulled up to the independent `5V0_TX` rail. Its own supply is `5V0_OUT`. The translator's partial-power protection does not protect the LMG1025.

* LMG1025-Q1, p. 4, Tables 5.1 and 5.3: `VIN` is bounded by `VDD + 0.3 V`; no `Ioff` feature or allowable powered-off input-current specification is given.
* The 3.3 V logic rail can start in 0.75–1.15 ms (TPS7A20 electrical table), whereas the output LDO's nominal soft start is `4.98 × 4.7 µF / (150 µA + 2.1 mA) = 10.40 ms` (TPS7A94, Equation 3). An FPGA-driven high can therefore precede `5V0_OUT`.
* On power-down, independent loading can leave `5V0_TX` high while `5V0_OUT` is low, applying `TX_INH` above the permitted input voltage. R795 limits that particular path, but the direct `IN+` path has no intentional fault-current limit.

**Smallest fix:** connect R795 to `5V0_OUT`, and prevent every `OUTn_3V3` high from reaching the LMG1025 until its own rail is good. A power-good-qualified switch is the robust fix; a series resistor alone needs a defined LMG1025 clamp-current limit and must not ruin the 1.25 ns pulse target. Test all four combinations of `3V3_D`, `5V0_TX`, and `5V0_OUT` rising/falling.

### IO-02 — Input power-off overdrive exceeds guaranteed limits

**Place:** `front_end()` in `gen/blocks2.py:465–510`; D650 and D1000–D1060, R652 and R1002–R1062, U650 and U1000–U1060.

TLV3801 p. 5, Table 6.1 limits each input to ±10 mA and clamps it to `VEE`/`VCC`. The external BAV99 and the comparator's internal diode are in parallel, but no supplied document establishes which conducts first or guarantees that the comparator stays below 10 mA. The BAV99 PDF is absent, so its own rating is not independently signed off here.

For an ideal +5 V source held at the jack with both analog rails off and an estimated 0.65 V clamp:

| State | Tap / total clamp current | Relevant stress |
|---|---:|---|
| Termination on | tap 2.295 V; 16.45 mA | R100 = 27.1 mW; the two 24.9 Ω parts dissipate 0.294 W and 0.212 W |
| Termination off (AC mode) | 34.83 mA | **R100 = 121.3 mW**, above the stocked 0402's 62.5 mW rating |

The terminated calculation is nodal, not the optimistic `(2.5−0.65)/100` estimate:

`(Vtap−5)/24.9 + Vtap/24.9 + (Vtap−0.65)/100 = 0`.

In AC mode there is no DC current in the second 24.9 Ω part, so `(5−0.65)/(24.9+100) = 34.83 mA`. The estimated external-clamp power is about 10.7 mW with termination on and 22.6 mW with it off, but the unverified diode-current split is the limiting question. Normal +5 V pulses with the rails on are different: the tap is 2.5 V, each 24.9 Ω part sees 0.251 W, and no clamp current is required.

**Smallest fix:** do not rely on uncharacterized diode sharing. Add a guaranteed-lower-forward-voltage clamp and size `Rx2` for the resulting worst-case current and pulse width, or make the +5 V rating explicitly conditional on the analog rails being valid and prevent detector drive while they are off. Any larger resistor must be checked against the 240 ps pulse requirement.

### IO-03 — AC-terminated negative levels have the wrong transfer function

**Place:** `gen/blocks2.py:478–480`, `docs/DESIGN_NOTES.md:299`, `docs/OPTICS_IO.md:24`; Q650 and Q1000–Q1060 with C655/C1005–C1065.

With the termination FET off, a positive DC level charges the 1 nF foot capacitor and the tap follows the jack. A negative level forward-biases the N-FET body diode. If the foot is at −0.6 V and comparator current is negligible:

`Vtap = (Vjack − 0.6)/2`, not `Vjack`.

Examples are −0.8 V at the jack giving −0.700 V at the tap, −1.0 V giving −0.800 V, and −2.0 V giving −1.300 V. The last is below the TLV3801's nominal −1.0 V lower common-mode limit. The diode current is not zero, so the statement that a level sees no load is false in this region. The 49.8 ns high-pass time constant itself is correct.

**Smallest fix:** use two back-to-back FETs for each termination, as already done for the link switches, so neither body diode clamps the foot. Otherwise restrict AC mode to nonnegative inputs, or publish and calibrate the nonlinear negative transfer and a reduced range (about −1.4 V at the jack for the ideal −0.6 V model).

### IO-04 — OUT0–OUT5 short, charged-cable, and ESD stress is unbounded

**Place:** `gen/blocks2.py:550–590`; R1102/R1112/R1122/R1132/R1142/R1152 and J1100–J1150.

The stocked 2 Ω 0603 is rated 0.1 W. LMG1025 p. 5 gives only 100 mA DC output-voltage points and 7 A/5 A peak source/sink figures, not a continuous-short rating. Linearly extrapolating its 0.52 Ω high-side figure gives, before regulator limiting:

`Ishort ≈ 4.98/(2 + 0.52) = 1.98 A`, and `P(R2) ≈ 7.81 W`.

The actual current is nonlinear and the TPS7A94 eventually limits it, but that does not make the resistor or driver safe. Thermal cycling of the regulator is not a rated short-protection scheme for the 0603 or LMG1025.

Other results:

* Source reflection coefficient is approximately `(2.52−50)/(2.52+50) = −0.904`. An open far end first sees about 9.48 V at 4.98 V supply and rings before settling to the 4.98 V source voltage. The far-end transient, not the DC state, is the high-impedance-load hazard.
* A negative charged cable can violate the output's −0.3 V absolute minimum; a sufficiently positive one can exceed 5.75 V or back-feed `5V0_OUT`. There is no external jack TVS. Internal HBM/CDM ratings are not system-level cable/connector ESD qualification.
* A 20 m, 100 pF/m cable charged to 5 V stores only `½ × 2 nF × 25 = 25 nJ`, so its ideal resistor energy is small. The unsafe cases are voltage/absolute-maximum violation and an external source that continues to drive after the initial discharge.

TI does allow OUTH/OUTL to be joined with one shared resistor (LMG1025 p. 10, §7.2); each active pin sees the fitted 2 Ω, so the shared topology is **not** itself a finding. Ringing still needs measurement because the layout was not simulated here.

**Smallest fix:** coordinate a continuous-current-limited driver/protection scheme with jack TVS and pulse-rated series impedance, then test open, short, ± charged cable, and ESD. Merely increasing the 2 Ω resistor's wattage does not qualify the driver.

### IO-05 — THS4541 supply sequencing leaves an input-overdrive case

**Place:** `gen/blocks2.py` `rx()` around the U850 demodulator and U860/U870 networks; R867/R868/R877/R878 and R860/R861/R870/R871.

The demodulator is always enabled on `5V0_RX`; the THS4541s use independent `5V0_A` and are disabled through `3V3_CMP`. THS4541 p. 4, Table 6.1 restricts input/output pins to `Vs−−0.5` through `Vs++0.5` and continuous input current to ±20 mA. Section 8.3.3 (p. 36) discusses ±15 mA internal overdrive-diode absorption.

At `5V0_A = 0` and the demodulator's 3.8 V common-mode maximum, each 22 Ω + 200 Ω path gives an estimated `(3.8−0.5)/222 = 14.9 mA` into a 0.5 V clamp. At the positive extreme of the specified 2 Vpp differential output, the estimate is `(4.3−0.5)/222 = 17.1 mA`. These are below the absolute 20 mA maximum but exceed the voltage range and the section's 15 mA illustrative absorption level. Actual damage is therefore not claimed, but power-off operation is not qualified.

**Smallest fix:** guarantee `5V0_A` before `5V0_RX` in both ramp directions, or use the demodulator enable so its outputs cannot drive until `5V0_A` is valid. The current-limiting resistors alone do not establish a permitted powered-off operating state.

### IO-06 — REF OUT hard short exceeds passive and buffer ratings

**Place:** `gen/blocks.py` `clocks()`, U670/R670/J670.

SN74LVC1G17-Q1 p. 4, Table 5.1 allows ±50 mA continuous output current. R670 is a 33 Ω 0402 rated 62.5 mW. Using the p. 6 output point of 0.7 V drop at 24 mA as a 29.2 Ω linearized output resistance gives:

`Ishort ≈ 3.3/(33 + 29.2) = 53.1 mA`, `P(R670) ≈ 93.0 mW`.

Both are above their ratings, and the actual output resistance is not a guaranteed short-current specification. A negative externally charged cable can also exceed the active output's lower voltage limit; there is no external clamp. With `3V3_A` off, the part's specified `Ioff` behavior is the correct case: a positive line up to 5.5 V has at most 25 µA leakage.

**Smallest fix:** change R670 to 39 Ω in 0805 with at least 0.125 W rating. At 3.37 V this bounds the same linearized short to about 49.6 mA and 96 mW in R670. Recheck the 50 Ω level and edge, and add suitable jack protection for external voltage/ESD.

### IO-07 — Transmit trim scale is wrong

**Place:** `gen/blocks2.py:200–201` (R712/R713, R732/R733), `docs/DESIGN_NOTES.md:212`.

The netlist has 909 Ω from each trim DAC output to its modulator pin. With the documented joined-node source resistance of 26.4–27.6 Ω, the small-signal resistance at the pin is

`Rpin = (174 + Rsource) || 124 || 60 kΩ = 76.50–76.68 Ω`.

The intended DAC60508 span is 0–5 V, so a 12-bit step is `5/4096 = 1.2207 mV`. Therefore

`trim step = (5/4096) × Rpin/909 = 102.7–103.0 µV per pin`, or about 205.5–205.9 µV differentially—not 46 µV per pin.

A full-scale trim contributes about 0.421 V at the pin. That can push a simultaneously high driven level above the modulator's 1 V pin range, so software should not treat the old scale as a bound.

**Smallest fix:** use the calculated scale in firmware and constrain the combined drive/trim range. To retain 46 µV/step, change each 909 Ω to approximately 2.03 kΩ.

### IO-08 — DNP differential-capacitor note does not give 400 MHz

**Place:** `gen/blocks2.py:364`, C862/C872, currently DNP.

For a differential small-signal model, each demod leg presents `25 + 22 = 47 Ω`; the two 200 Ω FDA input resistors are a 400 Ω differential load. Thus the capacitor sees `94 || 400 = 75.76 Ω`, and fitted 2.2 pF gives

`fc = 1/(2π × 75.76 × 2.2 pF) ≈ 954 MHz`.

The DNP parts have no effect in the current build. If fitted to address peaking, they will not create the stated 400 MHz low-pass in this linearized model.

**Smallest fix:** use about 5.2 pF for 400 MHz and verify against the actual THS4541 frequency-dependent input/feedback behavior, or correct the note. This is not an assertion that 400 MHz is the best compensation.

### IO-09 — Initialization instructions omit required settings

**Place:** `gen/sheet_adc.py:86–88`, `gen/sheet_dac.py:63–67`, `docs/BRINGUP.md`; no corresponding ADC/control implementation in the supplied gateware.

* AD9251 Table 16 (p. 33) has register 0x14 default 0x00: not interleaved and 3.3 V CMOS mode. Interleaving is only available over SPI. Registers 0x08–0x18 are shadowed (p. 30), so writing bit 5 alone is insufficient until the transfer register is written.
* At VADJ = 1.8 V, use `0x14 = 0xA0` (1.8 V CMOS plus interleave); at 2.5 V, `0x14 = 0x20` (interleave while retaining the 3.3 V-class mode). Commit with `0xFF = 0x01`. Verify channel order/DCO edge using Figure 3 and a test pattern.
* DAC60508Z powers at zero code with buffer gain 1. For the intended 0–5 V span, explicitly write each chip's GAIN register (address 0x04) to `0x00FF`: REF-DIV = 0 and BUFF7:0 = 1. This also removes the documented reset-value ambiguity. At the 5V0_A minimum of 5.02 V, the divider-disabled headroom margin is 20 mV with a nominal 2.500 V reference, and only 5 mV at the 2.505 V reference maximum (data sheet pp. 21–22 and Table 13, p. 34).

**Smallest fix:** add these exact writes and verification steps to bring-up/software. The electrical design is configurable; the finding is that the supplied notes do not fully specify the configuration on which its operation depends.

### IO-10 — Research closure is narrower than its conclusion, and stale notes need correction

`PART_QUESTIONS_2` appropriately records several unknowns: joined FPGA LVDS outputs are not specified, the TLV3801 single-part thermal-pad connection is not stated, AD9251 channel-B behavior in interleaved mode is not stated, and DAC REF-DIV reset is ambiguous. The sampled pin/table transcriptions in `PART_WITNESSES` agree with the supplied data sheets for the parts in this fragment. It is therefore a reasonable **pin-transcription closure**, but its bare `Nothing blocks the build` conclusion is not functional evidence.

Related corrections:

* `gen/sheet_dac.py:10` says 100 Ω on window thresholds; the exported netlist has R900–R916 (even refs) = 1 kΩ and C900–C916 (even refs) = 1 µF, giving 1 ms.
* `docs/DESIGN_NOTES.md:328` mentions only a 10 µs input-threshold filter. The DAC divider also has `(10k || 15k) × 100 nF = 600 µs`; the later 100 Ω/100 nF is 10 µs.
* The housekeeping docstring says the TCA6408A bus side is on auxiliary 3.3 V, but U1200/U1201 have both VCCI and VCCP on `3V3_D`. The actual connection avoids the VCCP-before-VCCI problem; only the comment is wrong.
* `PART_WITNESSES.md:122` should say that the listed pin definitions are closed, and link the remaining functional validations instead of asserting readiness.

## Answers by prompt number

### A2 — single-threshold inputs

#### Termination, ranges, and thresholds

For all seven IN channels and REF IN, the exported netlist confirms two 24.9 Ω resistors, 100 Ω to the comparator, a 1 nF foot capacitor, and the AO3400A/BAV99 connections.

* **50 Ω mode:** total 49.8 Ω and tap = jack/2 before clamp/bias effects. At an ideal +5 V held at the jack, `I = 100.40 mA` and each resistor dissipates `(5/2)^2/24.9 = 0.251 W`, below the selected part's catalog 0.4 W rating. The termination FET carries the same current and, at the AO3400A's 48 mΩ maximum 2.5 V-gate resistance, dissipates only about 0.484 mW. At −2 V the tap is −1.0 V. Normal −2…+5 V jack input therefore maps to −1…+2.5 V at the pin.
* **AC mode:** `τ = 49.8 Ω × 1 nF = 49.8 ns`; the associated high-pass corner is 3.196 MHz. Positive DC levels pass after the capacitor charges; negative levels have IO-03's body-diode behavior.
* **Power-up termination:** TCA9555 ports are inputs at reset with internal pull-ups (p. 3 description and p. 6 electrical table), so TERM rises with `3V3_D` and turns on each termination FET. AO3400A p. 2 gives 48 mΩ maximum at VGS = 2.5 V. The link gates instead have 4.7 kΩ to ground: the worst 100 µA pull-up produces 0.47 V, below the FET's 0.65 V minimum threshold.
* **DAC threshold before feedback:** `Vtd = 0.6 VDAC − 1.0`, hence −1.0…+2.0 V for 0…5 V. A 12-bit step is 0.7324 mV at the pin and 1.4648 mV at the jack in 50 Ω mode.
* **Differential-input constraint:** TLV3801 p. 5, Table 6.4 specifies ±1.5 V differential. The full threshold and input ranges cannot be used independently. Require `|Vsignal(pin) − Vthreshold(pin)| ≤ 1.5 V` (3 V at the jack in 50 Ω mode), as the design note already says.

#### Hysteresis, including output levels and common mode

TLV3801 p. 7, Table 6.5 gives VOD = 250/350/450 mV and, for `VCC−GND < 2.6 V`, VOCM = 0.92/1.20/1.29 V. Thus the 2.5 V single-ended OUT+ states are approximately `VOCM ± VOD/2`; they are not 0/2.5 V logic levels.

The 3.3 kΩ/100 Ω positive-feedback step is:

`H = VOD × 100/(3300+100)`.

| VOD | External hysteresis at pin | At jack in 50 Ω mode |
|---:|---:|---:|
| 250 mV | 7.353 mV | 14.706 mV |
| 350 mV (typical) | **10.294 mV** | **20.588 mV** |
| 450 mV | 13.235 mV | 26.471 mV |

The advertised 10 mV is therefore verified **typical**, not guaranteed. The internal 2 mV hysteresis is also typical-only; simple addition is not a guaranteed total.

The threshold state is not lossless:

`Vref = (3300 Vtd + 100 Vout)/3400 = 0.970588 Vtd + 0.0294118 Vout`.

At typical VOCM/VOD, the OUT+-low and OUT+-high states give:

| Raw Vtd | Falling-signal threshold (OUT+ low) | Rising-signal threshold (OUT+ high) |
|---:|---:|---:|
| −1.0 V | −0.940441 V | −0.930147 V |
| +2.0 V | +1.971324 V | +1.981618 V |

The 97.06 Ω Thevenin resistance produces at most 0.971 mV error from 10 µA input bias. Using maximum VOCM and VOD with Vtd = −1 V gives 0.762 mA feedback current, not the note's 0.66 mA, but it remains well below the 10 mA output limit. Alternatives recompute correctly: 6.8 kΩ gives 5.07 mV typical and 330 Ω in place of 100 Ω gives 31.8 mV typical with about 3 mV maximum bias error.

#### CMP_EN and back-power

`CMP_EN = VADJ × 100/110 = 0.9091 VADJ`: 1.555 V at the 1.71 V minimum and 2.273 V at 2.5 V. This exceeds the 1.25 V TPS7A94 and 1.2 V LM27761 enable maxima, and the 0.9 V TPS7A20 enable maximum. Gating 2V5, N2V5, and 3V3_CMP from VADJ prevents deliberate LVDS drive into an unpowered FPGA bank. The TLV3801 has no stated supply-sequence order, so the independent rail ramps require bench validation for output glitches, not an inferred sequencing failure.

Other paths:

* Window-threshold DACs remain on 5 V while window comparators are off. Their 1 kΩ series resistors bound the estimated input-clamp current to about 4.4 mA, below the TLV3801's 10 mA limit, and each resistor stays below 62.5 mW.
* An input threshold DAC can drive an unpowered OPA2388 through 10 kΩ with roughly 0.45 mA worst-case, below the 10 mA momentary overvoltage-current limit described on OPA2388 p. 19.
* THS4541 PD uses 10 kΩ from `3V3_CMP`, limiting PD current during early ramp to about 0.3 mA. This addresses the PD pin but not IO-05's analog inputs.
* IO-02 remains: an externally driven detector jack can power the clamp/comparator inputs before CMP_EN enables the rails.

#### Maximum detector pulse and charged cable

No detector model, maximum pulse width, or maximum repetition rate is supplied, so there is no universal detector maximum to certify. The defensible bound is the labeled +5 V held level: 0.251 W per 24.9 Ω resistor with the rails on. A 20 m, 100 pF/m, 5 V charged cable stores 25 nJ; ideally each equal series resistor receives 12.5 nJ, and initial peak power is the same 0.251 W. That energy is benign relative to the continuous rating, but the resistor's maker pulse/SOA curve is unavailable.

At +12 V, outside the label, the simple terminated estimate is already 1.446 W per 24.9 Ω resistor. With the analog rails off, the nodal clamp model gives 47.6 mA and 1.75/1.17 W in the two resistors. A ground clip or external supply beyond the labeled range is therefore not protected.

### A3 — single-ended outputs

#### Normal drive, reflections, and faults

Using the LMG1025 p. 5 maximum 52 mV drop at 100 mA as a 0.52 Ω linearized high-side resistance:

| VDD | Current into 50 Ω | Far-end high | LMG high-side conduction | R2 power | Load power |
|---:|---:|---:|---:|---:|---:|
| 4.75 V | 90.44 mA | 4.522 V | 4.25 mW | 16.36 mW | 409.0 mW |
| 4.98 V | 94.82 mA | 4.741 V | 4.68 mW | 17.98 mW | 449.6 mW |
| 5.25 V | 99.96 mA | 4.998 V | 5.20 mW | 19.99 mW | 499.6 mW |

The nominal “about 4.8 V” claim is reasonable. A matched 50 Ω far end has no load reflection. Open and short behavior, external drive, and ESD are covered in IO-04. For high-impedance loads, fitting 47 Ω instead of 2 Ω provides source back-termination and avoids the roughly 10 V open-cable transient, at the cost of a lower matched-load level.

#### Dissipation versus repetition and pulse width

Let `D = pulse width × repetition rate` for a 50 Ω far-ended cable. At 4.98 V:

* Load, R2, and LMG high-side conduction powers are respectively `449.6D`, `17.98D`, and `4.68D` mW.
* The 100 pF/1 MHz read of Figure 5-1 gives about 1.7 mA supply current and 8.5 mW total internal supply power; add the conduction term above. At 1 MHz the external load's average contribution is `94.82D mA` to regulator current.
* LMG1025 Table 5.5 gives 40 mA at 30 MHz with no load and 51 mA with 100 pF. No-load internal supply power is about 0.200 W, or 13.3 °C rise at the DEE package's 66.7 °C/W. With a 50% 50 Ω duty cycle, add about 2.34 mW conduction and 47.41 mA to the no-load current, giving about 87.4 mA per channel and 0.202 W internal dissipation. The 100 pF/30 MHz point is 0.255 W total supply power, 17.0 °C before resistive-load conduction.
* Static high into 50 Ω has only the 75 µA quiescent maximum plus load current and 4.68 mW high-side conduction.

There is no guaranteed “highest repetition rate” in the supplied data sheet: the table characterizes 30 MHz, Figure 5-1 extends to 60 MHz, and the 1.25 ns minimum input pulse is typical, not a guaranteed full-specification frequency limit.

#### Output regulator loading and back-power

Six outputs held high at 4.98 V require `6 × 94.82 = 568.9 mA`, below the TPS7A94's 1 A recommended output current. The LDO's load-related dissipation is approximately `(5.5−4.98) × 0.5689 = 0.296 W`, before quiescent current. At 30 MHz and 50% duty, the no-load-current estimate gives about 524 mA for six channels. These static/repetition budgets do not include an output short; IO-01 and IO-04 describe back-power and fault states that the budget cannot make safe.

### C2 — baseband

#### THS4541 supplies, common mode, gain, and stability

* Supply is `5V0_A` = 5.02–5.18 V, within THS4541 p. 4's 2.7–5.4 V range. Output common mode is `3.3 × 10/(3.74+10) = 2.40175 V`; the 1 kΩ/100 nF VOCM network has 100 µs and 1.592 kHz, matching the note.
* Local differential gain is `402/200 = 2.010 V/V` (6.064 dB). HI drives IN+ and LO drives IN−, so the differential sign is correct.
* Ideal summing-junction common mode is `(Vdem/Rg + 2.40175/Rf)/(1/Rg+1/Rf)`: 2.935 V at a 3.2 V demod common mode and 3.336 V at 3.8 V. These remain below the 5 V table's guaranteed `Vs+−1.3 = 3.7 V` input-high limit. The worst 14.5 µA bias shifts this only about 1.9 mV through `200 || 402`.
* Including each demod leg's internal 25 Ω and fitted 22 Ω, the 400 Ω differential input load gives `400/(94+400) = 0.8097`; local-FDA gain times this attenuation is 1.628 V/V. The extra attenuation from adding the 22 Ω parts is 0.810 dB, close to the note's approximate 0.9 dB.
* Each ADC leg draws `2.40175/324 = 7.417 mA` DC at common mode. This is within the THS4541's ±75 mA guaranteed output-current level; quiescent and output-stage dissipation is far below the package example in §7.8.
* The 22 Ω output resistors isolate the comparator-arm capacitance. THS4541 §7.7/Figure 7-11 uses 17 Ω for a 22 pF differential load at gain 2, so the fitted value is plausible. The ADC taps are before those resistors but see a smaller effective capacitance. Stability/phase margin and the DNP alternatives were not simulated; this is a bench requirement, not a proven closed check. IO-05 covers power sequencing.

#### Window comparators and DAC thresholds

All nine comparators use 1 kΩ and 1 µF on each threshold: 1 ms, 159.155 Hz. The 5 V/12-bit DAC step is 1.2207 mV at the pin. The TLV3801's single-supply common-mode range is 1.5–3.3 V, so valid threshold codes must be constrained to that interval; a 0–5 V code is not universally valid. The sign threshold belongs near 2.40 V. OFF-state clamp current is bounded by the 1 kΩ resistor as described under A2. DAC initialization is IO-09.

#### AD9251 analog drive and clock

The netlist gives 200 Ω series and 124 Ω shunt per leg:

* ratio `124/(200+124) = 0.382716`; common mode `2.40175 × ratio = 0.91974 V`, within Table 1's 0.5–1.3 V range and near its 0.9 V optimum;
* each leg's DC load is 7.417 mA;
* ADC 2 Vpp full scale corresponds to 5.226 Vpp differential at the THS4541 outputs;
* per-leg source resistance is `200 || 124 = 76.54 Ω`. The external 1.5 pF differential capacitor alone gives 693 MHz. Including the ADC's 6 pF/pin plus the 3 pF/pin differential-equivalent capacitance gives about 231 MHz, consistent with the “about 200 MHz” description;
* VCM has 100 nF, VREF has 1 µF + 100 nF, RBIAS is 10 kΩ, and SENSE is grounded for the internal 1 V reference/2 Vpp span (Tables 1 and 8, and reference text).

The 1.8 V CMOS clock follows AD9251 Figure 54 (p. 25): C691 AC-couples CLK+, C692 bypasses CLK−, and the internal bias is 0.9 V. A 1.8 V swing ideally spans 0–1.8 V, inside Table 3's −0.3 to AVDD+0.2 V pin range and 0.2–3.6 Vpp differential range. With the internal 10 kΩ clock resistance, 100 nF is a 1 ms/159 Hz coupling network, effectively transparent at 80 MHz. The oscillator's 80 MHz rate is within the −80 grade's range.

#### ADC output mode, LVDS, and FMC compatibility

The AD9251 is **CMOS**, including interleaved CMOS DDR—not LVDS. D6A–D13A map to `ADC_D4`–`ADC_D11`, the upper eight bits; D0A–D5A and every B-port output are intentionally open, which is allowed for outputs. DCOB/ORA/ORB are also unused outputs, not floating inputs. SYNC, OEB, and PDWN are grounded.

The generated carrier constraints correctly use `LVCMOS18` on ZCU102 and `LVCMOS25` on ZC706/ZedBoard for ADC data and DCO. DRVDD = VADJ is within the ADC's 1.7–3.6 V supply range at both 1.8 and 2.5 V. SPI logic at VADJ meets the fixed 1.2 V input-high threshold without applying 3.3 V to DRVDD-limited pins. The unused DCO_N leg is held low through R101 and is constrained single-ended.

Comparator outputs are the actual LVDS interfaces. Carrier constraints use `LVDS DIFF_TERM_ADV TERM_100` for UltraScale HP banks and `LVDS_25 DIFF_TERM TRUE` for 7-series HR banks, with the matching 100 Ω termination. The comparator's swapped OUT−/OUT+ assignment preserves the intended logic at the FPGA.

The supplied gateware does not implement ADC capture/configuration. Interleaved initialization, channel order, DCO edge, and 160 MT/s pin timing must be completed as in IO-09; 48 dB from simply using eight bits is an ideal quantization estimate, not measured system SNR.

### C5 — functional interfaces

#### Translators at VADJ = 1.8/2.5 V

| Check | 1.8 V VADJ | 2.5 V VADJ | Verdict |
|---|---:|---:|---|
| AXC data-input high requirement | `0.65 × 1.8 = 1.17 V` | 1.60 V | FPGA high minima (about 1.35/2.05 V from the model's 0.45 V allowance) pass |
| AXC data-input low requirement | `0.35 × 1.8 = 0.63 V` | 0.70 V | 0.45 V maximum model low passes |
| DIR1/DIR2 of U400 | high/low, A→B | high/low, A→B | Correct for SPI and controls |
| U405 direction | B→A | B→A | Correct return direction |
| U407 direction | B→A | B→A | ADC CS crosses 3.3 V down to VADJ |
| OUTn translator to LMG1025 | 3.3 V high | 3.3 V high | Exceeds LMG1025's 2.6 V maximum input-high threshold |
| AXC supply isolation | both rails supported | both rails supported | `Ioff`/VCC isolation is valid; LMG1025 itself lacks it (IO-01) |

References: SN74AXC1T45/8T245 p. 5 recommended conditions and p. 6 electrical characteristics; LMG1025 p. 5. U400 A3–A5 are grounded while B3–B5 are open; U1202 directly drives U402's CS_A0–CS_A2, so there is no hidden grounded select or second driver. U402 G1 uses the translated strobe and both active-low enables are grounded. At reset CS_A = 111 but the strobe is low, so all selects are inactive.

The decoder/inverter sequence is functionally correct: framed parts are written while their addressed decoder output is low, while attenuators shift with strobe low and latch only when their selected inverted LE goes high. The three DAC60508s form a 72-bit daisy chain and their final SDO tri-states with CS high. AD9251 SDIO is used for writes; no ADC readback path is claimed.

#### I2C, expanders, and EEPROM

* U1200/U1201 addresses decode to 0x20/0x21 (TCA6408A Table 8-3, p. 32). U1202 decodes to 0x22 (TCA9555 Table 2, p. 32). Their ports reset as inputs; external resistors establish safe states. Both TCA6408A supplies are actually on `3V3_D`, so its VCCP-before-VCCI recommendation is met by construction.
* TCA4307 EN is `3V3_D × 100/101 = 3.267 V`, above its 0.7 VCC threshold, and 100 kΩ holds it disabled when the module logic is off. The device explicitly provides high impedance below UVLO and when disabled (§7.3.5). READY has the required 10 kΩ pull-up; module-side SCL/SDA have 4.7 kΩ pull-ups.
* TCA9555 TERM defaults high through its internal pull-up, turning on termination; link lines are held below the FET threshold by 4.7 kΩ. P16/P17 are open but have the same default pull-ups and are not floating CMOS inputs. INT on all three expanders is an unused open-drain output and may be left open.
* U101 is 0x50 because E2 is grounded and all reviewed carrier sites ground GA0/GA1. The nonstandard-looking but intentional mapping is GA1→E0 and GA0→E1 (documented in `FMC_FACTS`). E0/E1 are not floating; WC has 10 kΩ to ground and is intentionally writable (M24C02 §§2.3–2.4 and Table 2, p. 9).
* The M24C02-W is on 3P3VAUX ahead of the buffer, so identity works while VADJ is off. Its 2.5–5.5 V supply range and 400 kHz maximum bus rate fit the application. No address conflict was found among 0x20, 0x21, 0x22, and 0x50.

### C6 — equations, netlist values, and research closure

The following independent calculations passed against the exported netlist unless cited as a finding above.

| Item | Independent equation and numeric result | Assessment |
|---|---|---|
| Input termination | `2 × 24.9 = 49.8 Ω`; tap = 0.5 jack; +5 V gives 0.251 W per resistor | Correct in normal 50 Ω mode |
| AC termination | `49.8 Ω × 1 nF = 49.8 ns`; `fc = 3.196 MHz` | Correct; negative DC exception is IO-03 |
| Input threshold divider | `0.6 VDAC − 1 V`; 0.732 mV/pin step | Correct before feedback |
| Input threshold RCs | `(10k || 15k) × 100 nF = 600 µs`; later `100 Ω × 100 nF = 10 µs` | Netlist correct; documentation omitted the first pole |
| Hysteresis | `0.35 × 100/3400 = 10.294 mV` typical | Correct typical; range and common-mode shift derived under A2 |
| THS4541 local gain | `402/200 = 2.010 V/V` | Correct; loaded demod-to-junction gain is 1.628 V/V including FDA gain |
| THS4541 VOCM | `1k × 100 nF = 100 µs`, 1.592 kHz | Correct |
| VMID | `3.3 × 10/(3.74+10) = 2.40175 V`; output `22 Ω × 1 µF = 22 µs`, 7.234 kHz | Correct |
| Window-threshold RC | `1k × 1 µF = 1 ms`, 159.155 Hz | Correct; one schematic note still says 100 Ω |
| ADC divider | 0.382716; 0.91974 V common mode; 7.417 mA/leg | Correct |
| ADC RC | External Cdiff pole 693 MHz; including ADC input capacitance about 231 MHz | “About 200 MHz” is reasonable |
| ADC clock RC | `10k × 100 nF = 1 ms`, 159 Hz | Correct for 80 MHz and internal bias |
| TX main divider | `124/(174+124) = 0.416107` | Correct |
| TX trim | About 103 µV/step/pin with 0–5 V DAC | **IO-07: not 46 µV** |
| Detector pickoff | `51/(1000+51) = −26.281 dB`; nominal line loading 0.204 dB | Matches approximately −26 dB/0.21 dB |
| Additional demod 22 Ω loss | `20log10(450/494) = −0.810 dB` | Approximately 0.8–0.9 dB as documented |
| DNP C862/C872 if fitted | `1/(2π × (94 || 400) × 2.2 pF) = 954 MHz` | **IO-08: not 400 MHz** |
| Clock-edge divider | Typical `3.3 × 68.1/(68.1+124+20) = 1.0595 V`; cited corner 1.1676 V | Correct; reaches about 2.518/−0.068 V around the stated VAC_REF corners |
| VCXO/DAC/integrator RCs | VREF `100 Ω × 1 µF = 100 µs`; VC `100 Ω × 10 nF = 1 µs`; integrator unity-gain scale `1/(2π × 10k × 100 nF) = 159.155 Hz` | Correct as component time constants, not a loop-stability proof |
| CLK_SEL divider | `3.3 × 10/(4.7+10) = 2.245 V` | Correct for the 2.5 V input-select domain |
| Buck dividers | `0.8 × (59+10)/10 = 5.520 V`; `0.8 × (37.4+10)/10 = 3.792 V` | Correct |
| TPS7A94 output setting | `150 µA × 33.2k = 4.98 V`; `150 µA × 34k = 5.10 V`; `150 µA × 16.5k = 2.475 V` | Correct; 4.98 V soft start = 10.40 ms and NR/SS cutoff = 1.020 Hz |
| Negative rail | `−1.22 × (105+100)/100 = −2.501 V` (LM27761 Equation 5) | Correct |
| PA Iadj | Including 115 µA load: `(8 − 3480 × 115 µA)/4.48 = 1.6964 V`; divider supply current 1.811 mA | Matches the intended approximately 1.7 V, not the unloaded 1.786 V |
| Loop-filter component RCs | `820 × 6.8 nF = 5.576 µs`; `2k × 160 pF = 0.320 µs` | Values match; these alone do not prove the 80 kHz loop or phase margin |
| Telemetry dividers | 12 V: `10/(51+10) = 1/6.1`; 5 V: 1/3; 3.3 V: 1/2; 8 V: 1/4; VCXO: 1/2 | Correct; each has a 10 nF local capacitor |
| Telemetry reference/filter | `10 Ω × 10 µF = 100 µs`, 1.592 kHz; nominal reference about 2.475 V | Correct |
| LEDs | `(3.3−2.0)/1k = 1.30 mA`; about 1.23–1.37 mA over 3.23–3.37 V before switch drop | Correct for selected LTST-C191KGKT; resistor power about 1.7 mW |
| Mast-feed current limits | `3.33 kΩ·A/6.65 kΩ = 0.501 A`; `3.33/9.09 = 0.366 A` | Values are consistent with the selected eFuse scaling; antenna-feed inductors are rated 1.45 A and 4 A |

`PART_QUESTIONS_2`'s sampled arithmetic and `PART_WITNESSES`' sampled pin definitions are consistent with the source documents. The closure limitations and required follow-up are IO-09 and IO-10; the documents were not used as a substitute for checking the actual netlist.

## Group rules: external jacks, floating inputs, and diodes

### Every external jack in this scope

| Jack/group | Short / misplaced ground clip | Charged cable / external voltage | Result |
|---|---|---|---|
| IN0–IN6 and REF IN | A center-to-ground short is safe; no supply is driven by the board. +12 V is not safe: even the simple terminated estimate is 1.446 W per 24.9 Ω resistor. | Few-volt pulse energy is small, but sustained drive with the analog rails off causes IO-02. Negative AC mode has IO-03. | Major findings; normal labeled pulses pass |
| OUT0–OUT5 | Hard short is not a protected operating state (IO-04). Grounding an already-low output is harmless. | Negative or >5.75 V can exceed LMG1025 output limits and back-feed the rail. No external TVS. | Major finding |
| REF OUT | Linearized hard short is about 53 mA and 93 mW in R670 (IO-06). | Powered-off positive drive has specified `Ioff`; active overvoltage/negative drive is not protected. | Major finding |
| TX/RX antenna SMAs | With mast feed off, the 100 pF block isolates RF circuitry from DC and the feed has 10 kΩ to ground. With feed on, the eFuse targets about 0.5 A; the 6.8 nH and 1 µH parts are rated 1.45 A and 4 A. | Feed-off static charge drains through 10 kΩ and the inductors. System-level ESD through the 100 pF RF block was not qualified. | Few-volt/short behavior acceptable; ESD unverified |
| Fan header J1400 | `FAN_12V` short is handled by the eFuse's approximately 0.366 A setting. PWM is intentionally open; tach has 10 kΩ to 3.3 V. | D1400 is cathode on `FAN_12V`, anode on ground for inductive return. Misplug/foreign 12 V on tach was not tested. | No new electrical finding in the reviewed connection |
| DC barrel jack J350 | A center-to-sleeve short is upstream of the eFuse and depends on the external supply's current limit. | Reverse-polarity path is blocked by D350; downstream bus protection is outside this fragment. | Use a current-limited 3 A supply; direct input short is not board-limited |

### Floating-input and unused-channel audit

The scripted scan found no unintended unconnected logic input. Specifically:

* U400 B3/B4/B5 are unused **outputs** with A3/A4/A5 grounded; this is intentional after moving select addresses to U1202.
* U500/U520 MUX are unused programmable outputs left open intentionally.
* U1202 P16/P17 are default inputs with internal pull-ups.
* AD9251 port B, DCOB, ORA/ORB, D0A–D5A, and DAC60508 unused outputs are outputs, not floating inputs. Both analog ADC channels are used. AD9251 SYNC/OEB/PDWN/SENSE are grounded; CS/SCLK/SDIO are driven at VADJ.
* THS4541 has no unused channel; PD is driven through 10 kΩ. The OPA2388 spare half is a grounded-input follower with output tied to inverting input.
* CDCLVD1204 unused clock outputs are outputs; unused logic inputs and the SN74AXC data inputs are tied off or driven. PE43711 parallel-control inputs are grounded. MAX2871 RFOUTB pins are tied to their rail as required.
* Open-drain interrupt/fault outputs left unused are not inputs. No floating op-amp section was found.

### Diode and rail-path audit

* Every BAV99 has pin 1/anode on `N2V5`, pin 2/cathode on `2V5`, and pin 3/common on the comparator input after 100 Ω. This is the correct polarity for both clamp directions. There is no unconditional rail-to-rail short; each branch terminates at the source-limited signal node. IO-02 is a stress/sharing issue, not reversed diode placement.
* D350/SS34 is cathode on `JACK_IN`, anode on `12V_JACK`, blocking a reversed barrel supply. D351/SMF20A is cathode on `JACK_IN`, anode on ground. D1400/B5819W is cathode on `FAN_12V`, anode on ground.
* D1211–D1217 have cathodes on `LED_K` or `LED_STAT_K` and anodes through 1 kΩ to their sources, consistent with the open-drain cathode switch. No LED rail-to-rail path was found.
* The exported-netlist/model comparison found no erroneous direct connection of unlike rails through a diode, bead, inductor, or ≤10 Ω element in the reviewed paths. Power-tree-wide supply-pin and back-power coverage beyond these interfaces is assigned to another fragment and is not claimed here.

## Checked and found right

1. **Netlist fidelity:** all 843 model component values and 2,766 pin nodes match the exported KiCad netlist, including all seven DNP annotations.
2. **Normal input behavior:** 49.8 Ω termination, half-scale tap, 49.8 ns AC time constant, raw threshold range/step, and typical 10.294 mV external hysteresis all reproduce.
3. **Termination defaults:** termination on at logic power-up, links held off; AO3400A resistance is negligible relative to 49.8 Ω.
4. **Comparator output logic:** the deliberate input/output swaps give the intended FPGA polarity and valid LVDS levels/termination.
5. **Normal output drive:** approximately 4.74 V at 4.98 V into 50 Ω; matched load has no reflection; shared OUTH/OUTL resistor topology is explicitly allowed.
6. **Output thermal/load budget:** normal driver dissipation is modest, and six static 50 Ω highs use about 0.569 A of the 1 A output LDO budget.
7. **THS4541 DC design:** local gain 2.01, correct sign, safe input common mode at both demod extremes, valid output common mode, and ample output-current margin.
8. **AD9251 analog/reference/clock wiring:** divider/common mode, VREF/VCM/RBIAS/SENSE, 1.8 V single-ended CMOS clock topology, and both channel polarities are correct.
9. **ADC digital compatibility:** upper-eight-bit mapping is D6A–D13A to ADC_D4–D11; carrier constraints are CMOS at the proper VADJ, not mistaken LVDS. Unused outputs may remain open.
10. **VADJ translators:** data/control directions and thresholds pass at both 1.8 and 2.5 V; the LMG1025 correctly receives 3.3 V rather than VADJ directly.
11. **Select bus:** expander-driven address, strobe/decoder, attenuator LE inversion, and 72-bit DAC chain are logically consistent; no select floats.
12. **I2C identity/control:** addresses 0x20/0x21/0x22/0x50, safe reset states, TCA4307 isolation, EEPROM write-control, and GA wiring are consistent.
13. **No unintended floating logic inputs or op-amp sections:** all opens identified have an output, NC, or internally pulled-up justification.
14. **Diode orientation:** all BAV99 clamps, supply Schottky/TVS parts, and LEDs have the intended cathode/anode nets.
15. **C6 arithmetic:** gains, dividers, pickoffs, RCs, regulator set points, clock swing, PA Iadj, telemetry ratios, and LED current reproduce except where explicitly identified as findings.

## Limitations

* No SPICE, IBIS transmission-line run, phase-margin simulation, thermal solver, oscilloscope, ESD gun, or destructive short test was used. Resistance-based short and clamp currents are estimates, not guaranteed device SOA certification. LMG1025 ringing and maximum repetition rate remain unmeasured.
* The supplied datasheets do **not** include the BAV99, RCS0805, or LTST-C191KGKT PDFs. Their catalog values are identified as such; BAV99 pulse/current sharing, resistor pulse overload, and LED limits could not be independently closed. The 1 nF part is catalogued as 50 V X7R, adequate for the labeled few-volt use, but its exact dielectric pulse behavior was not simulated.
* Detector make/model, largest pulse width/amplitude/repetition, and real cable capacitance are unknown. The 20 m × 100 pF/m charged-cable case is an explicit example, not a system requirement. A continuous +5 V held level was used for the labeled worst case.
* THS4541 stability, DNP compensation, ADC sampling settling, DDR timing, and firmware behavior were not verified on hardware. No ADC/SPI capture implementation was present in the supplied gateware.
* The antenna's RF ESD path, fan misplug, and direct DC-input short were assessed only at the connectivity/current level; no connector-level ESD or carrier-damage claim is made.
* Other agents cover supply pins, RF/C1, clocks/C3, power/C4, carrier pinout, layout, and final checks. This fragment does not duplicate or claim those audits.
* The clone became dirty from concurrent work. The reviewed generator/schematic/document sources remained clean; the exported netlist used here differs from the committed file only by its timestamp. No other reviewer directory was read.

## Reproduction commands

Run from the assigned review directory; all commands were read-only except logs under `work/io_baseband/`:

```sh
git -C project rev-parse HEAD
git -C project diff --name-only -- gen docs
python3 work/io_baseband/audit.py > work/io_baseband/audit.log
python3 work/io_baseband/netlist_compare.py > work/io_baseband/netlist_compare.log
git -C project diff --numstat -- hardware/checks/netlist.net
git -C project diff -- hardware/checks/netlist.net
```

`audit.py` independently asserts the selected component values/nets and calculates every quoted analog/fault result. `netlist_compare.py` checks every model component and pin against the exported netlist and exits nonzero on any real mismatch. Datasheet PDFs/text were read directly with file viewers and targeted read-only searches. No build, `final_checks`, install, network access, design edit, or other reviewer-directory read was performed.
