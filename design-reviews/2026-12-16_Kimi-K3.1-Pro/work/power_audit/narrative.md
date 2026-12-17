## 4. C4 — power architecture, frequency, load, protection and sequencing

### 4.1 Buck frequency versus ADC, reference and RF

U320/U330 are the **F** variant in forced continuous conduction, not a pulse-skipping/spread-spectrum variant (TPS6293x PDF p.3 Table 6 and p.1 features). R324/R334 are 9.09 kΩ, for **2100 kHz** (PDF p.7 Table 8.5, oscillator-frequency rows). Both are below their 3 A rating at the model's 0.724 A (`5V5_SW`) and 1.030 A (`3V8_SW`) downstream totals. At the worst 9.4 V input and maximum outputs, calculated off-times are 189.6 ns (5.5 V buck) and 279.4 ns (3.8 V buck), above the 140 ns minimum; on-times are also above 70 ns. The buck enable itself is marginal at exactly 9.4 V: resistor division plus the 0.7 µA pull-up gives about 1.275 V versus a 1.28 V maximum enable threshold, so guaranteed startup needs about 9.44 V. P9's main-eFuse threshold is the larger low-voltage error.

Frequency coincidences must not be dismissed:

| harmonic | frequency | consequence / assessment |
|---|---|---|
| 12 × 2.1 MHz | 25.2 MHz | 200 kHz from the 25 MHz TCXO/VCXO reference; supply/phase-noise analysis should include it |
| 38 × 2.1 MHz | 79.8 MHz | 200 kHz below the 80 MS/s ADC clock; can alias to 200 kHz |
| 39 × 2.1 MHz | 81.9 MHz | 1.9 MHz above the ADC clock; aliases to 1.9 MHz |
| 2381 × 2.1 MHz | 5.0001 GHz | exact nominal RF-band coincidence |
| 2762 × 2.1 MHz | 5.8002 GHz | exact nominal coincidence near the stated 5.8 GHz channel |
| 2857 × 2.1 MHz | 5.9997 GHz | exact nominal RF-band-edge coincidence |
| LM27761, 1.7–2.3 MHz | near the bucks | beat notes with 2.1 MHz can span 0–400 kHz; at 2.0 MHz the 40th harmonic is 80 MHz |

The 2381st/2762nd/2857th harmonic amplitudes are governed by switch-node edges, package/layout resonances and filtering, not by an ideal 2.1 MHz sinusoid. This is not proof of an RF spur; equally, the supplied simulation cannot clear it. `sim/supply_spurs.py::bus_ripple` stops at ten harmonics (21 MHz), so it misses the 79.8/81.9 MHz aliases and every RF harmonic (P11). Evaluating its passive/triangle model to 40 harmonics gives 79.8 MHz capacitor-node amplitudes of about 12.8 µV on 5V5_SW and 67 nV on 3V8_SW; the 81.9 MHz values are 2.34 µV and 10.5 µV. These are not ADC-input predictions: phase, LDO/bead rejection and ADC supply rejection must still be applied.

The existing `project/sim/supply_spurs_result.json` was read but not regenerated. Its fundamental estimates are 194 µV peak (5V5) and 164 µV peak (3V8) at the output capacitors. With its bead models, most regulator paths are below 100 µV at the comparator inputs. Its deliberately zero-rejection LM27761 bound is 1 mV, so the 100 µV requirement is not proven by that bound; bring-up measurement remains necessary. No independent time-domain switch/ADC simulation or board measurement was run.

### 4.2 Regulators at actual load: dropout, rating and noise

Headroom below is `minimum filtered input − maximum output`. The actual-load dropout estimates linearly scale the guaranteed full-current TPS7A94/7A47 dropout; this is an engineering estimate, not a datasheet guarantee at that exact current. Where no scaling is needed, the full-current maximum is used directly. Noise figures are typical datasheet test points, not maxima and not measured board noise.

| regulator / rail | actual or bounding load | headroom | dropout assessment | noise / verdict |
|---|---|---|---|---|
| U320 `5V5_SW` | 0.724 A model total | buck, not LDO | 3 A rated; pulse widths pass above | ≈194 µVpk fundamental before downstream filtering; pass rating |
| U330 `3V8_SW` | 1.030 A model total | buck, not LDO | 3 A rated; pulse widths pass above | ≈164 µVpk fundamental; pass rating |
| U210 `8V0_PA` | 144 mA typ, 175 mA max PA | 3.090 V | 450 mV max at 1 A; ≈65 mV scaled at 144 mA | ≈6–7 µVrms interpolated between 5/10 V points, PDF p.7 Fig.5-1; large margin |
| U220 `5V0_RX` | 245 mA | 0.277 V | 240 mV max at 1 A; ≈59 mV scaled; ≈218 mV remaining | 0.46 µVrms typ, 10 Hz–100 kHz; pass |
| U230 `5V0_TX` | 194 mA | 0.277 V | ≈47 mV scaled; ≈230 mV remaining | 0.46 µVrms typ; pass |
| U240 `5V0_A` | 45.2 mA model total | 0.156 V | ≈11 mV scaled; ≈145 mV remaining | 0.46 µVrms typ; pass; DAC headroom checked below |
| U250 `2V5` | 230 mA | 1.133 V | ≈55 mV scaled; ≈1.078 V remaining | 0.46 µVrms typ; pass |
| U1160 `5V0_OUT` | six × 75 µA quiescent max; 0.577 A with all six outputs high into 50 Ω + 2 Ω | 0.277 V | ≈139 mV scaled at 0.577 A; ≈138 mV remaining | 0.46 µVrms typ; rail passes static load, but waveform/thermal maximum is not closed |
| U260/U270 `3V3_PLL_RX/TX` | 172 mA each, including pending estimate | 0.279 V | ≤145 mV max at 300 mA (DBV, 3.3 V); ≥134 mV remaining | 7 µVrms typ at 300 mA; pass |
| U280 `3V3_A` | 53 mA | 0.279 V | same ≤145 mV bound | 7 µVrms typ; pass |
| U290 `3V3_D` | 10.04 mA including LEDs | 0.279 V | same ≤145 mV bound | 7 µVrms typ; pass |
| U300 `3V3_CMP` | 180 mA | 0.279 V | same ≤145 mV bound | 7 µVrms typ; pass |
| U310 `1V8_ADC` | 106 mA | 1.805 V using 1.840 V output max | ≤200 mV max at 300 mA (DBV, 1.5–2.5 V); large margin | 7 µVrms typ at 300 mA; pass |
| U340 `N2V5` | 84 mA | ≈1.31–1.55 V from −VIN pump estimate | 30 mV typ at 100 mA, VOUT=−5 V; large margin | 20 µVrms typ at 80 mA; 35 dB PSRR at 2 MHz; pass |

TPS7A94 sources: PDF p.6 Table 6.5 (150/240 mV at 1 A), p.7 (noise and 51 dB at 1 MHz) and p.8 Fig.6-4/6-6 for PSRR/headroom. TPS7A20 sources: PDF pp.6–7 Table 5.5 (145/200 mV and 7 µVrms). TPS7A47 sources: PDF p.6 Table 5.5 (450 mV max) and p.7 Fig.5-1 (noise versus output). LM27761 sources: PDF p.5 Table 5.5 (frequency, 2 Ω pump resistance, 30 mV dropout, 35 dB PSRR, 20 µVrms). A buck's 88% efficiency in the power tree is an assumption, not a guaranteed measured efficiency.

The DAC60508s require VDD≥5.0 V with internal 2.5 V reference and gain two (PDF p.6 §7.3 and p.23 §8.3.2). The source minimum is 5.0235 V. `rail_drop.py` gives at most 34 mΩ to a DAC, or 1.5 mV at the whole 45 mA rail current, leaving approximately **21 mV margin**. This passes but should be checked at temperature and maximum DAC output loading. DAC60508 explicitly has no required VDD/VIO sequence (PDF p.40 §10).

`PENDING_LOADS` is stale for the trigger drivers: it estimates four LMG1025s on `5V0_A`; the netlist has six on `5V0_OUT`, whose modeled typical load is therefore zero. At 30 MHz the datasheet gives 40 mA per driver with no capacitive load and 51 mA with 100 pF (LMG1025 PDF p.5 Table 5.5), before cable/load current. The all-high static case is bounded above, but no maximum repetition rate/duty specification was supplied, so a maximum 12 V and thermal budget cannot be certified here (P12).

### 4.3 Charge pump

U340 uses the maker's topology: 4.7 µF input, 1 µF flying capacitor, 4.7 µF CPOUT and 2.2 µF VOUT; R340/R341 are 105/100 kΩ. The 1.202–1.238 V feedback reference gives about −2.45 to −2.53 V ideal resistor-only output; the model's wider −2.60…−2.40 V envelope remains inside every load's supply requirement. At 84 mA it is below the 250 mA recommended output and 300 mA absolute maximum. The pump's 1.7–2.3 MHz frequency, 35 dB/2 MHz PSRR and 20 µVrms noise are in LM27761 PDF p.5 Table 5.5. CPOUT, VOUT and both flying-capacitor pins are included in the pin tables. `CMP_EN` enables the pump with `2V5`/`3V3_CMP`; N2V5 has no PG, so early conversion/LVDS results are not qualified until all rails settle.

### 4.4 eFuse settings

For TPS259470A, `RILM(Ω)=3334/IILM(A)` (PDF p.30 Equation 5); 2.2 nF ITIMER with the p.9 Table 6.5 corners gives 1.13–3.19 ms (1.85 ms typical); 10 nF dVdt gives 0.2 V/ms (p.30 Equation 4), approximately 60 ms for a 12 V cold ramp and 20 mA into 100 µF.

| eFuse | current setting | OV/UV and behavior | verdict |
|---|---|---|---|
| U200 carrier | 2.67 kΩ → 1.249 A | 402/54.9 kΩ UVLO starts around 10 V; disabled by `JACK_GOOD` when jack has priority; true reverse blocking | pass for intended carrier input; maximum accuracy/thermal not measured |
| U350 jack | 1.33 kΩ → 2.507 A | same UVLO network, **fails declared 10 V minimum (P9)**; 402/34.8 kΩ OVLO nominal 15.1 V, AUXOFF priority | fix UVLO; OVLO/priority logic otherwise correct |
| U1301/U1351 mast feeds | 6.65 kΩ → 0.501 A each | sourced before U350; OVLO grounded; rest disabled by 100 kΩ | **P3: enabled feed can pass 20 V; share `OV_JACK`** |
| U1400 fan | 9.09 kΩ → 0.367 A | on via 100 kΩ to `3V3_D`; upstream bus is protected; Schottky at output | pass; fan start current must remain below limit or ride through ITIMER |

The 20 V laptop state is safe for U350 itself (19.45–20 V at IN versus 23 V recommended and 28 V absolute), and U350 turns off. It is not safe to assume the separate mast outputs are off after firmware has enabled them (P3). The main dVdt/ITIMER values are internally consistent; the design note's roughly 90 µs source-change hold-up is a changeover calculation, not the 60 ms cold-start ramp.

### 4.5 Sequencing and power-good

- `CMP_EN=VADJ×10/11`: at minimum 1.71 V it is 1.555 V, above the 1.25 V TPS7A94 enable maximum, 1.2 V LM27761 high minimum and 0.9 V TPS7A20 enable maximum. It disables `2V5`, `3V3_CMP` and `N2V5` with VADJ absent.
- TPS7A20 startup is 0.75 ms typical/1.15 ms maximum; the TPS7A94s are slower and independent. This faster-then-slower ordering is precisely why P1 needs domain-local inhibit pull-ups.
- Five TPS7A94 open-drain PGs join `RAILS_PG`, pulled to `3V3_D` by 47 kΩ (within the 10–100 kΩ recommendation); rising delay is 1.1 ms typical. U400 remains disabled until this signal releases U401, and VADJ's pull-up forces disable with VADJ absent.
- PG is not proof that every rail is in range (P6): each divider may trip at 90.0–99.5% of nominal. TPS7A20 rails, bucks, charge pump and PA LDO have no direct PG in this wired-AND. Fast startup and the much later FPGA configuration make normal operation likely, but a failed PLL LDO is not detected by `RAILS_PG`.
- AXC translators disable both ports if either supply is below 100 mV and allow either supply order. THS4541 PD is driven from `3V3_CMP` through 10 kΩ to avoid live arms driving off comparators. These are correct safeguards.
- P1, P2 and P10 are the remaining ordering/domain violations. S8 must additionally include `5V0_OUT=off` and independent TPS7A94 ramp cases; it currently cannot expose P1.

## 5. C5 — expanders, VADJ translators, I²C and EEPROM

### 5.1 I/O expanders and I²C buffer

U1200/U1201 (TCA6408A) use `VCCP=VCCI=3V3_D`; U1202 (TCA9555) also uses `3V3_D`. All are inside 1.65–5.5 V recommended operation and their 6/6.5 V absolute maxima. Tying TCA6408A's two supplies together satisfies the p.31 §10.1 recommendation to ramp VCCP before VCCI; neither can lag the other. Their bus is nevertheless behind U1205, which is the right isolation for an independently supplied carrier.

U1205/TCA4307 is on `3P3VAUX` (2.3–5.5 V recommended, 7 V absolute). Its enable is pulled from `3V3_D` through 1 kΩ with 100 kΩ to ground. Below UVLO its I²C/digital pins are high impedance (PDF p.10 §7.3.5); with `3V3_D` off, the module segment disconnects. `I2C_READY` has the specified 10 kΩ pull-up. `EXP_RST_N` has 10 kΩ to `3V3_D`; unused open-drain INT outputs may be open.

HK_SCL/HK_SDA each have 4.7 kΩ to `3V3_D`, safely above the ≈967 Ω fast-mode minimum at 3.3 V/3 mA and below TCA4307's 45 kΩ upper guidance at 3.3 V. The carrier owns the EEPROM-side pull-ups. The three expanders use 0x20, 0x21 and 0x22; there is no conflict with the 0x50 identity EEPROM. The TCA9555's power-up inputs have weak pull-ups: the select address rests at 7 while its strobe is low, terminations default on, and the 4.7 kΩ link-gate networks keep links off. No expander supply or address blocker was found beyond P10 on the telemetry ADC.

### 5.2 VADJ translators at 1.8 and 2.5 V

U400 and U405/U407/U1100/U1110/U1120/U1130/U1140/U1150 all have VCCA=VADJ and VCCB=`3V3_D`. Both are within 0.65–3.6 V recommended and 4.2 V absolute operation. VCC isolation/Ioff applies below 100 mV, and either supply can ramp first. U400's OE pull-up to VADJ is the correct power-up default.

Using the model's conservative FPGA high-level bound:

- VADJ=1.8 V: FPGA high ≥1.71−0.45=1.260 V; AXC A-side maximum VIH is 0.65×1.89=1.2285 V, leaving **31.5 mV** worst-case margin.
- VADJ=2.5 V: FPGA high ≥2.375−0.45=1.925 V; AXC's 2.3–2.7 V VIH maximum is 1.6 V, leaving **325 mV**.
- The 3.3 V B-side thresholds and local 3.3 V drivers are compatible. ADC DRVDD also follows VADJ and supports 1.7–3.6 V, so its CMOS outputs always match the carrier bank.

The 1.8 V high margin is small and should be checked against the exact carrier I/O standard and actual loading, but it is positive under the project's stated model. No supply-range blocker exists in these translators. P1 is downstream of the output translators and is not solved by their Ioff behavior.

### 5.3 DACs, telemetry ADC and identity EEPROM

The three DAC60508Zs have valid VDD/VIO, require no supply sequence, and have adequate gain-two reference headroom as calculated in C4. Their REF pins each have 1 µF, exceeding the 150 nF recommendation.

**P10 is the interface violation:** ADS7953 +VBD must not exceed +VA; independent `3V3_D` and `3V3_A` allow +132 mV in the forbidden direction. Move +VBD to `3V3_A`. REFP is 2.438–2.512 V when `2V5` is on, inside its 2–3 V requirement; REFM is grounded. With VADJ off, `2V5`/REFP is off while the ADC remains powered, so conversions are invalid rather than damaging; software must discard them.

U101/M24C02-W is on `3P3VAUX` (3.135–3.465 V), inside its 2.5–5.5 V W-grade operating range and 6.5 V absolute maximum. It remains readable while VADJ is off. E2 is grounded, GA1/GA0 reach E0/E1 through 100 Ω, and WC has a 10 kΩ pull-down, giving the expected writable 0x50 identity device. The auxiliary-alone state leaves no other module I²C device connected because U1205 isolates HK_SCL/HK_SDA. No EEPROM power or address blocker was found.

## 6. Additional finding: stale output-load model (P12)

**Severity:** minor; **confidence:** verified. **Place:** `gen/build_model.py::PENDING_LOADS`, `gen/blocks2.py::outputs`, U1160 and U1101/U1111/U1121/U1131/U1141/U1151. The model assigns four drivers to `5V0_A` while six are physically on `5V0_OUT`; typical 5V0_OUT current is zero. This does not overstress U1160 in the static all-high bound, but it invalidates the typical rail allocation and any maximum-power claim with outputs switching. **Smallest fix:** associate six LMG1025s with `5V0_OUT`, use the 75 µA quiescent maximum per driver, and add the specified pulse repetition/duty and cable-load waveform before asserting a maximum 12 V budget.

## 7. Checks that passed

- All 212 supply-pin instances have actual netlist mappings; every steady-state powered rail is within its part's recommended range except the conditional PMA3 documentation case and the relative +VBD/+VA violation P10. No supply-pin absolute maximum is exceeded by a DC rail in the modeled states.
- Split TLV3801 rails meet both VCC−VEE=2.7–5.25 V and VCC−GND=2.4–5.25 V; OPA2388 total supply is within 5.5 V; THS4541 is within 5.4 V.
- CDCLVD1204's powered VCC range, DAC60508 reference headroom, AD9251 AVDD/DRVDD ranges, ADS7953 reference voltage and all logic/expander/EEPROM ranges pass. P2 concerns signal pins while VCC is off, not VCC itself.
- Every regulator has adequate DC input/headroom at its actual or bounded load. The DAC's minimum 5 V margin remains about 21 mV after the modeled copper drop. Bucks meet minimum on/off pulse widths.
- MAX2871 REG/NOISE_FILT/BIAS_FILT each have 1 µF; RSET is 5.1 kΩ. CDCLVD1204 VAC_REF has 100 nF and feeds both unused negative inputs. AD9251 has the required reference/VCM decoupling and 10 kΩ RBIAS. AD8317 uses 499 Ω versus 500 Ω recommended at 5.8 GHz. PMA3-83MP Iadj is approximately 1.656–1.732 V loaded and below its 2.0 V absolute maximum.
- The main eFuse current, dVdt and ITIMER values are internally consistent. The charge-pump capacitor topology and load rating pass. AXC Ioff and TCA4307 powered-off high impedance correctly isolate their respective off domains.

## 8. Commands, scripts and reproducibility

All work stayed under `design-reviews/2026-12-16_Kimi-K3.1-Pro/work/`; no design file was edited, no network/install was used, and `build.py`/`tools/final_checks.py` were not run. The clone was already at `f66d640` and its generated netlist was already present from the parent.

```sh
# Revision and existing generated artifacts
 git -C project rev-parse HEAD
 git -C project status --short

# Structured inventory, all eight states, numerical checks, and table generation
 PYTHONDONTWRITEBYTECODE=1 python3 work/power_audit/inventory.py
 PYTHONDONTWRITEBYTECODE=1 python3 work/power_audit/states.py
 PYTHONDONTWRITEBYTECODE=1 python3 work/power_audit/checks.py > work/power_audit/checks.log
 PYTHONDONTWRITEBYTECODE=1 python3 work/power_audit/make_report.py

# Individual datasheet queries used during the audit, consolidated for verbatim rerun
 sh work/power_audit/datasheet_queries.sh
 # (Terminal output was inspected, not copied into this report or a datasheet-text log.)

# The 80 MHz oscillator PDF had no supplied txt extraction; read its maker text directly
 pdfinfo project/datasheets/rf/osc80/txc_7x_series_cmos_xo_revA_2023-11-27_C5203597.pdf | grep -E 'Pages|Title|Producer'
 pdftotext -layout project/datasheets/rf/osc80/txc_7x_series_cmos_xo_revA_2023-11-27_C5203597.pdf - | head -150

# Read-only copper resistance/drop model (writes only this audit's log)
 PYTHONDONTWRITEBYTECODE=1 nice -n 19 ionice -c 3 \
   ~/.local/micromamba/envs/em/bin/python project/tools/rail_drop.py \
   > work/power_audit/rail_drop.log

# Existing spur result was parsed without running its writing main(); calculations through 40 harmonics
 PYTHONDONTWRITEBYTECODE=1 python3 work/power_audit/checks.py

# Assemble and validate this standalone fragment
 cat work/power_audit/tables.md work/power_audit/narrative.md > work/power_audit.md
 PYTHONDONTWRITEBYTECODE=1 python3 work/power_audit/validate.py
```

`states.py` imports `build_model` and calls only `build()` in memory to use the exact rail graph and `STATES`; it never calls `main()`, runs no build and writes only `work/power_audit/states.{json,tsv}`. `inventory.py` writes `inventory.json`, `power_pins.tsv` and `netlist_diffs.txt`. `checks.py` consolidates the interactive arithmetic into a repeatable script. `rail_drop.log` is the only retained tool-output log; datasheet terminal text was not retained to avoid reproducing maker documents.

**Snapshot provenance:** `inventory.json` SHA-256 `380fc66b992a9bffc2b7a47a533fad45e53661d06698dc07968334d63d332c70`; `states.json` SHA-256 `8932fe773d9fc01cdd640b7ca4e86e5c809efe73c862a287eeb09982733b5c77`. The parent modified design files after these snapshots; those later edits are not reviewed. Every finding's generator line number was checked against `git -C project show f66d640:<path>` and matches the requested commit. Start from a clean `f66d640` checkout before rerunning `inventory.py` or `states.py`; then rerun `checks.py`, `make_report.py`, assembly and `validate.py`.

## 9. Limitations

1. Rail ranges are the model's min/max envelopes, not independent component Monte Carlo or measured voltages. U310's true ±40 mV tolerance is called out; the mast-feed 20 V model error and P9 forced-on state were corrected manually rather than accepted. Real ramps, discharge and reverse current need oscilloscope verification.
2. Off-state failure analysis is analytical. No SPICE, transient solver, thermal solver, hardware or oscilloscope was used. Actual LMG1025 clamp current and CDCLVD1204 input behavior require bench validation after the isolation fixes; the datasheet violations themselves do not depend on proving damage.
3. Output pulse repetition/duty and cable loads are unspecified, so U1160/12 V maximum dynamic current and thermal performance are not certified. The linearized actual-load LDO dropout estimates are explicitly approximations; full-current maxima are used where conservative.
4. The existing supply-spur curves/result were not independently re-simulated. Harmonics above 21 MHz, ADC alias phase and GHz edge-ring content remain open (P11). The 100 µV comparator-spur requirement is not proven by the zero-rejection bound.
5. The TCXO's tolerance/absolute maximum and the 80 MHz oscillator's absolute maximum are unavailable in the supplied maker sheets. PMA3-83LN+ performance between its 5 V and 6 V test points is not guaranteed by that sheet. No external masthead datasheet was supplied; P3 uses the board's own 15 V lockout intent.
6. `rail_drop.py` is a copper/model analysis, not a measurement. Its whole-rail-current upper bound was used only where relevant; it does not replace transient PDN or thermal verification.
7. This fragment covers mandatory audit 1 and C4/C5 power/interfaces only. It does not claim coverage of differential polarity, connector geometry, DNP fitting, RF gain, layout DRC or the full release gates.
