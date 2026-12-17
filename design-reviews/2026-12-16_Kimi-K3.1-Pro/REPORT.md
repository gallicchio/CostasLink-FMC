# CostasLink-FMC rev B — independent design review

Reviewed commit: `f66d640`. Independent outside review, completed 2026-12-16. All measurements are calculations/scripts unless explicitly called estimates; no hardware was built.

## 1. Verdict

**DO NOT ORDER this revision.** Re-release and independently re-check after the blocker/major fixes; do not connect Pockels high voltage until its interlock is implemented.
Three most important findings: **P1/P2** violate off-state pin ratings; **B4-1** lacks required HV trigger sequencing; **G3-2** leaves the PA over its estimated lead limit despite fan cooling.
Most likely dead-on-arrival causes and mitigations:
- Off-state back-power through LMG1025/CDCLVD1204 inputs: use domain-local isolation and add DC+AC-coupled power-sequence fault tests before power-up.
- Unbuildable/inconsistent assembly package: remove DNP paste, correct stack metadata, complete CPL/rotation/physical-fit reviews, and inspect a fresh JLC preview.
- RF/thermal/external-fault failures: use the C5 A/B population only on engineering boards, then verify VNA, PA temperature, isolation, open/short/charged cables and carrier fit before production.

## 2. Findings table

| ID | Severity | Confidence | Area | Title | Smallest fix |
|---|---|---|---|---|---|
| P1 | blocker | verified | A3, C4 | Shared `TX_INH` and direct LMG inputs cross independently ramped rails, exceeding pin limits/back-driving domains | Split modulator/driver inhibits with local-rail pull-ups and isolate each LMG IN+ until `5V0_OUT` is valid. |
| P2 | blocker | verified | C3, C4 | Live 3.3 V clocks and `IN_SEL` drive an unpowered CDCLVD1204 | Power U615/U665 from `2V5`; make `IN_SEL` open-drain with a `2V5` pull-up; recheck clock swing. |
| B4-1 | blocker for HV use | verified | B4 | Pockels trigger/HV sequencing and hardware-backed interlock are absent | Implement ≥50 ns dead time, paired-channel drive, refresh and HV-enable interlock; document safe startup/shutdown before HV connection. |
| G3-1 | major | verified | G3 | Thermal script uses a 120 mm plate, omits heat sources/output drivers and lets NaN evade `OVER` | Use the 168 mm outline, reject non-finite/out-of-board sources and include full-load/output-driver cases. |
| G3-2 | major | likely | G3 | Corrected estimates put PA lead/junction above limits even at 2 m/s | Add spreading/vias or reduce dissipation; validate in the actual solar-loaded enclosure. Do not rely on the current fan instruction. |
| B3-1 | major | verified | B3 | Self-test isolation estimate is 70.9 dB (76.9 dB typical), not 98 dB; both controls rest in an undefined state | Define the default state and add about 30 dB off isolation, then measure TX-to-RX leakage. |
| B3-2 | major | likely | B3 | Antenna-only TX/RX isolation can compress/desense the receiver | Require measured ≥44 dB linearity isolation and 98 dB desense isolation; add the external channel filter before RX. |
| B2-1 | major | verified | B2 | Range table mixes peak SNR with an idle-referenced decision requirement | Use one SNR definition; if idle-referenced, subtract 11 dB and derive false rate from the actual decision algorithm. |
| A7-1 | major | verified | A7 | Maximum-budget script omits output load current; full-load estimate is about 1.45–1.49 A at 12 V | Model `5V0_OUT`/duty and remove the legacy output allowance; require the 12 V/3 A jack for full use. |
| B4-2 | major | verified | B4 | Synchronization document assigns full, rather than half, one-way delay to the path estimate | Correct the equation and implement GPS/path/offset alarms with thresholds from the two-way formulas. |
| P10 | major | verified | C4, C5 | ADS7953 +VBD can exceed +VA by 132 mV | Power U1220 pin 28 from `3V3_A` and move its local bypass. |
| P3 | major | verified | C4 | Mast feeds bypass the main OVLO and can pass a 20 V jack supply to mastheads | Connect U1301/U1351 OVLO pins to `OV_JACK`; correct the rail-state propagation. |
| RF-01 | major | verified | C1, C6 | Documented 13 dB TX attenuation yields only about 12.6–15.4 dBm | Use 5.6–8.4 dB starting attenuation and self-test calibration; correct the drive note. |
| RF-02 | major | verified | F3, C5 gate | Low-band C5 can be closed in-model, but TX retains a 6.95 GHz failure and negligible core margin | Evaluate the optional A/B population on coupons/engineering boards with measured IC S-parameters. |
| RF-03 | major | verified | F3 | PE43711/ADL5375 phase-delay assumptions move RX/TX by more than 1 dB | Obtain measured IC S-parameters and retain A/B populations before freezing BOM. |
| RF-04 | major | verified | F4 | PMA matching, shunt-via, cold-bypass and λ/20 stitching rules are violated | Next route: on-pad shunts/via returns, local feed bypasses and completed stitching fences. |
| RF-05 | major | verified | F3, E6 | Extraction silently substitutes 50 ohm without a reference and idealizes cold supply networks | Fail missing references outside launch voids; include cold networks or a sensitivity bound. |
| RF-09 | major | likely | G4 | The 100 dB TX→RX isolation target has no valid rev-B calculation | Measure engineering boards and replace the rev-A PDN model with the current shared-bus geometry. |
| DNP-1 | major | verified | audit 4, E4 | All seven DNP footprints have paste on all 14 pads | Remove DNP paste at generation, regenerate and require zero DNP paste flashes. |
| E4-1 | major | verified | E1, E4 | `.gbrjob` declares uniform 35 µm copper and 0.1857 mm dielectrics, not the ordered stack | Correct physical stack metadata or explicitly override with an unambiguous stack note; verify regenerated job. |
| E6-2 | major | verified | E4, E6 | Release can pass with missing fitted LCSC codes or reported footprint mismatches | Make missing fitted codes and footprint `nbad` fatal; add fault-injection tests. |
| IO-02 | major | verified | A2 | Powered-off input clamps and the 100 ohm 0402 can be overstressed by a held +5 V input | Guarantee clamp-current sharing and resize the series path, or prohibit external drive until ±2.5 V is valid. |
| IO-03 | major | verified | A2, C6 | AC-termination FET body diode distorts negative DC levels | Use back-to-back termination FETs, or restrict and document the negative range. |
| IO-04 | major | verified | A3 | OUT0–OUT5 lack a safe continuous-short, externally driven cable, and system-ESD design | Add coordinated current limiting, pulse-rated impedance and jack protection; test all fault states. |
| IO-05 | major | likely | C2 | The powered demodulator can overdrive disabled/unpowered THS4541s | Sequence `5V0_A` with `5V0_RX`, or hold the demodulator disabled until the FDA rail is valid. |
| IO-06 | major | likely | jack rule 6 | REF OUT hard short exceeds the 33 ohm/0402 and buffer ratings | Use 39 ohm, 0805/≥0.125 W and recheck level/waveform; add jack protection. |
| PP-01 | major | verified | B4, C2 | Executable ADC capture/sign correction and required SPI setup are absent | Implement/test A=+Q, B=−I offset-binary capture, DCO edge, interleave and shadow-register commit on each carrier. |
| MC-01 | major | verified | A1 | Mechanical fit/support is unproved on every carrier site | Obtain carrier CAD or dimensions and approve connector edge, obstacles, pitch, base plate and post lengths per site. |
| MC-02 | major | likely | D2 | Order allows 0.12 mm stencil despite transcribed 0.152 mm Samtec requirement | Require 0.15/0.152 mm at J101 or a step stencil; retain 0.89 mm apertures. |
| MC-03 | major | verified | D3 | End-launch slot/board worst-case fit is not guaranteed | Establish slot minimum and board maximum, enforce board max < slot min, and fit real parts. |
| MC-04 | major | verified | D4 | Exact vertical-SMA, right-angle-SMA and DC-jack drawings/tool envelope are absent | Obtain exact drawings and parts; verify holes, envelopes, contact numbering, plug and wrench access. |
| MC-05 | major | likely | D3 | Both-face soldering/inspection of end-launch SMAs is not explicit | Add a connector-specific top/bottom soldering and inspection work instruction. |
| E6-1 | major | verified | E6 | `final_checks.py` exits successfully with unmet gates | Return/status-exit nonzero when `NOT_MET` is nonempty; see `patches/E6-final-checks-exit-status.patch`. |
| RF-06 | minor | verified | C1, F3 | AD8317 model makes the 5.8 GHz detector tap about 2.76 dB optimistic | Obtain a wideband input model; use the 110 ohm‖0.05 pF 5.8 GHz point and calibrate thresholds. |
| RF-07 | minor | verified | F2 | Final launch lacks mesh-convergence/geometry closure and has an unused-PEC warning | Correct/document geometry, resolve the unused primitive and run a refined-mesh check. |
| RF-08 | minor | verified | C3 | DAC can drive outside the VCXO's 0.3–3.0 V control range; only simulation clamps it | Enforce bounds in the actual SPI driver and test both rails. |
| E2-1 | minor | verified | E2, E6 | TX joined-node model uses 14–33 mm while routed paths are 74.5–81.0 mm | Model the actual distributed geometry and vias; accept measured overshoot or move arrays. |
| E2-2 | minor | likely | E2, E6 | Long FPGA-to-AXC OUT routes have no line termination; first-incident overshoot estimates reach 20–33% | Exercise carrier IBIS at both VADJ values; add source-series places or revise the acceptance rationale. |
| E6-3 | minor | verified | E1, E6 | `gen/project.py` failure is ignored, permitting stale DRC rules | Run it through the monitored `step()` and add a failure-injection test. |
| P4 | minor | verified | C1, C4 | PMA3-83LN+ performance is characterized at 5/6 V, not guaranteed across the 5.292–5.658 V rail | Obtain maker confirmation or characterize gain at rail corners. |
| P5 | minor | verified | C3, audit 1 | Y690 lacks a part JSON and its inline 4.0 V abs-max placeholder is unsupported | Add a root JSON with 1.62–1.98 V operation and unknown abs max. |
| P6 | minor | verified | C4 | PG can assert at 90.0–99.5% of nominal and startup model leaves `5V0_OUT` on | Treat PG as indicative or raise thresholds; add `5V0_OUT` off and independent-ramp tests. |
| P9 | minor | verified | C4 | 10/10.5 V model/note is below worst UVLO turn-on, although the 11 V silk limit is safe | Align model/docs to 11 V or change R350 to 360 kohm for the lower intended range. |
| A7-2 | minor | verified | A7 | Actual per-carrier 12 V capability is not established | Qualify each carrier at load or always use the module jack for full power. |
| A6-1 | minor | verified | A6 | The quoted 47° loop corner omits RSET and higher VCO gain; lock time is nominal simulation only | Measure used-band gain/CP spread and rerun acquisition at slow corners. |
| G1-1 | minor | verified | G1 | The 12 V 0.40 mm track/0.25 mm via 10 °C criterion is below full-load current | Gate with maximum loads; widen to about 0.52 mm and/or add parallel copper/vias. |
| B1-1 | minor | verified | B1 | Turnaround is not guaranteed; ZCU102 J4 slow-corner arithmetic reaches 10.149 ns | Separate typical/slow tables, measure analog delay and optimize/floorplan FPGA routing. |
| IO-07 | minor | verified | C6 | TX trim is about 103 µV/step per pin, not 46 µV | Correct firmware/calculations and bound combined drive, or use about 2.03 kohm trim resistors. |
| IO-08 | minor | likely | C6 | Fitted C862/C872 give about 954 MHz, not 400 MHz | Use about 5.2 pF for 400 MHz and verify with the FDA model/bench, or correct the note. |
| IO-09 | minor | verified | C2, C5 | ADC/DAC initialization instructions omit required register settings | Document and implement AD9251 interleave/commit and DAC60508 gain writes with readback/tests. |
| PP-02 | minor | verified | D1 | ZedBoard documentation permits 1.8 V although generated HR LVDS setup requires 2.5 V | Require J18=2.5 V or add external terminations and a separate 1.8 V constraint set. |
| PP-03 | minor | verified | D1, E6 | Polarity gate is model/FMC-only and accepts unknown/missing evidence | Assert all endpoint functions on model and PCB; reject unknown P/N and test carrier/firmware signs. |
| MC-06 | minor | verified | D1 | PLAN says PG_C2M inhibits operation but D1 is open | Correct PLAN or wire and implement the monitor. |
| MC-07 | minor | verified | D3, F2 | Default end-launch solver geometry is not the routed connector/launch | Import `launch_geom.py`; default to six voids/0.25 taper and model actual legs/slot. |
| RF-10 | note | verified | G2 | Buck harmonics pass even with beads wired, but ferrite curve and low-frequency transients are absent | Add measured bead S-parameters and load/control-transient tests; no harmonic-driven board change. |
| E5-1 | note | verified | E5 | Third back fiducial is at (159.5,12), while order notes/source comment say (111.5,12) | Correct preview documentation; all six physical fiducials plot correctly. |
| P11 | note | verified | C4, G2 | Supply-spur model stops at ten harmonics, missing 79.8/81.9 MHz aliases and RF-band edge content | Extend harmonic/edge-ring analysis and measure at bring-up. |
| P7 | note | verified | C3 | TCXO tolerance and absolute maximum are absent from the maker sheet | Obtain complete specifications or use a fully specified oscillator. |
| P8 | note | verified | audit 1, E6 | Reference/bias pins classed `ana` and AC-coupled back-power paths escape automatic checks | Add explicit internal-node and first-edge power-state rules. |
| G1-2 | note | verified | G1 | Rail tool is a coarse path screen, not a nodal drop solve; one bound comment is reversed | Report per-load drops/headroom and solve finite pour islands; correct the bound comment. |
| IO-10 | note | verified | C6 | Research closure and several schematic notes overstate readiness or are stale | Narrow the conclusion and correct threshold/filter/expander notes. |
| PP-04 | note | verified | C1, C2 | LO-half-turn invariance is overstated for absolute sign/window decisions | Add known-sign loop/LUT tests and record the required phase convention. |
| PP-05 | note | verified | D1 | YC124, HHM1907B1, VITA and some carrier primary documents are absent | Obtain primary documents and encode their pairing/pinning rules. |
| MC-08 | note | verified | A1, D2 | J101 VRML body is inconsistent with its fabrication outline | Use a manufacturer/drawing-derived model for collision checks. |


## 3. Findings in full

### E6-1 — The release runner reports failure only in text, never in its exit status

- **Severity / confidence:** major; verified.
- **Place:** `tools/final_checks.py`, final summary and `if __name__ == "__main__"` block.
- **Evidence:** The unmodified clone's `python3 tools/final_checks.py` run printed `final_checks: 3 gates not met` (carrier-map build, release, and the known C5 chain gate) but the shell observed exit status 0 (`work/final_checks.log`). The source called `main()` without `sys.exit`, and `main()` had no return. Any CI, wrapper, or operator testing only `$?` cannot distinguish this from a clean release.
- **Smallest fix:** Return `1 if NOT_MET else 0` from `main()` and invoke `sys.exit(main())`. Implemented in the review clone as `patches/E6-final-checks-exit-status.patch`. `work/test_final_checks_status.py` mocks the expensive steps and verifies 0 for all-pass and 1 for an injected failure (`work/test_final_checks_status.log`).

### B4-1 — High-voltage Pockels use lacks the required trigger/HV interlock

- **Severity / confidence:** **blocker for connecting the HV Pockels system**; verified requirement and missing implementation. This is not, by itself, a bare-PCB fabrication defect.
- **Place:** `gateware/fastpath/fastpath.v`; `docs/OPTICS_IO.md:58`; `docs/EXPERIMENT_SETUP.md`; supplied BME PCD-dpp and 2025 PCD-bpp manuals.
- **Evidence:** Only a combinational timing dummy is supplied, and the I/O document expressly says there is no hardware interlock. The supplied BME manuals (relevant requirements on pp.3–5) require On/Off separation (≥50 ns unless the factory approves less), operation of both push-pull pairs, periodic refresh before 100 ms, triggers running before HV is enabled, and HV off/zero before triggers stop. Power-up output-low logic does not enforce those run-time/shutdown requirements.
- **Smallest fix:** Implement and test a hardware-backed trigger/HV-enable interlock with paired channels, dead time, refresh and fail-safe shutdown; add the manual sequence to the experiment procedure. A documentation warning patch is `patches/B4-pockels-safety-doc.patch`, but it does not replace the interlock.

### G3-1 — The thermal gate can silently ignore its hottest parts

- **Severity / confidence:** major; verified.
- **Place:** `sim/thermal.py:37,56` and its source-placement/temperature comparisons.
- **Evidence:** The script uses a 120 mm plate although the board is 168 mm long. The PA, modulator, both bucks and several regulators produce `NaN`; Python comparisons with `NaN` do not raise the intended `OVER` flag. All six output drivers are absent from `THETA`. The current README cooling numbers therefore cannot be reproduced as a valid full-board worst-case analysis.
- **Smallest fix:** Use the actual 168×68.5 mm outline, reject every non-finite temperature or out-of-board heat source with nonzero status, and add all six output drivers and full-load cases. The guard/outline patch is `patches/G3-thermal-finite-guard.patch`.

### G3-2 — Corrected thermal estimates do not meet the PA lead rating

- **Severity / confidence:** major; likely model result, not measured temperature.
- **Place:** U770 PMA3-83MP and roof/fan plan in `docs/ROOF_AND_LAB.md`; `work/system_budget/thermal_review.py`.
- **Evidence:** PMA3-83MP gives an 85 °C ground-lead operating limit, 150 °C junction limit and 46.3 °C/W junction-to-lead resistance. Retaining the project's simplified plate method but correcting the outline, including omitted parts and output drivers gives 92.7/146.0 °C PA lead/junction at typical load, 2 m/s and 25 °C; 114.4/179.3 °C at full stress; and 98.7 °C lead even at 6 m/s/25 °C in that model. At 60 °C full load U210 also exceeds 125 °C. Inputs such as ψJB, spreading and enclosure solar load remain uncertain.
- **Smallest fix:** Add paddle thermal vias/spreading or reduce PA dissipation, then validate a populated carrier in the real enclosure at worst ambient. Treat the present 2 m/s instruction as unsupported, not as a proven safe operating bound.

### B3-1 — Self-test leakage is well above the desense allowance and its idle state is undefined

- **Severity / confidence:** major; verified 50-ohm datasheet-based estimate.
- **Place:** TX/RX 1 kohm pick-offs and SKY13370 self-test switch; `gen/blocks2.py:274-282`; DESIGN_NOTES 19.3.
- **Evidence:** Two 26.444 dB pick-offs plus SKY13370 Table 3's guaranteed 18 dB isolation yield **70.889 dB**; the supplied measured S3P gives 76.921 dB at 5.801 GHz. The stated desense allowance is −78 dBm from +20 dBm TX, requiring 98 dB, so the sheet-row path is 27.1 dB too strong. It enters after the external antenna filter. SKY13370 Table 4 defines only 10/01 control states while both controls rest low through 100 kohm, so default isolation is not guaranteed.
- **Smallest fix:** Select a defined default state and add roughly 30 dB more off-only isolation (or a higher-isolation architecture), then measure TX OUT to RX IN over frequency and power.

### B3-2 — Antenna-only isolation can compress the local receiver

- **Severity / confidence:** major; likely because actual antenna/filter isolation is unmeasured.
- **Place:** TX/RX antenna system and RX chain; `docs/ROOF_AND_LAB.md`.
- **Evidence:** At +20 dBm TX, the first LNA's approximately −1.5 dBm input P1dB requires >21.5 dB antenna isolation. With 36.1 dB maximum documented RX gain, avoiding the demodulator's 15 dBm absolute input and 8.2 dBm P1dB requires >41.1 and >43.9 dB respectively. The listed 20 dB dual-polarized antenna isolation is insufficient even for first-stage linearity; estimated 40+40 dB dish/filter isolation still does not reach the 98 dB desense target.
- **Smallest fix:** Measure isolation over angle/frequency, require at least 44 dB for linearity and 98 dB for the desense goal, and place the external channel filter before RX ANT.

### B2-1 — Range calculations mix peak and idle SNR references

- **Severity / confidence:** major specification/calculation issue; verified conditional inconsistency.
- **Place:** `README.md` range table; `docs/ROOF_AND_LAB.md` section 4; `docs/readme_figures.py:593-600,686,708`.
- **Evidence:** The range equation reproduces the published table from 45 dB peak SNR at 1 km. The decision simulation explicitly uses idle SNR, 11 dB lower. If the 30/34 dB decision thresholds are idle-referenced, every range shrinks by `10^(11/20)=3.55`: bare 3×3 at the dish becomes 0.733 rather than 2.60 km, and +27 dBm becomes 1.641 rather than 5.82 km. Separately, the supplied Gaussian model gives 23.72/23.93 dB for one false event/hour at M=8/24, not 30/34 dB; the real decision strobe/gating model is not derived.
- **Smallest fix:** Choose and define one decision-SNR reference, subtract 11 dB everywhere if it is idle-referenced, and derive false-event rate from the actual comparator union, strobe and interference/gating algorithm. A peak-referenced alternative needs its own consistent derivation.

### A7-1 — The 12 V maximum model omits the output drivers' load

- **Severity / confidence:** major; verified omission and engineering estimate, not a guaranteed silicon maximum.
- **Place:** `sim/budget_max.py`; `5V0_OUT` and six LMG1025 channels.
- **Evidence:** The script reproduces 1172 mA with fan but contains no output load. `PENDING_LOADS` also assigns four drivers to `5V0_A`, whereas six are physically on `5V0_OUT`, whose typical modeled load is zero. At 30 MHz/50% high into 50 ohm, the datasheet-current method plus PA voltage-corner current gives **1.454 A** at 12 V, or 1.486 A with the project's 25% unknown-current scaling; six DC-high outputs give 1.478 A. Removing the legacy 5V0_A output allowance changes these only slightly. Two 0.5 A mast feeds bring the estimate to about 2.45–2.49 A, making the 12 V/3 A jack appropriate.
- **Smallest fix:** Add `5V0_OUT`, output duty/load and PA drive cases; remove the legacy output allowance. Require the labeled 12 V/3 A jack for full use and retain “estimate” wording where maxima are unpublished.

### B4-2 — One-way synchronization delay is assigned the wrong factor

- **Severity / confidence:** major experiment-timing issue; verified algebra/documentation error.
- **Place:** `docs/SYNCHRONIZATION.md:42`.
- **Evidence:** For clock offset δ and an added one-way delay Δ, the two-way equations give `offset_estimate=δ+(df−dr)/2+Δ/2` and `path_estimate=(df+dr)/2+Δ/2`. The document says the added delay appears in full in the path estimate. No timestamp/cross-check/alarm gateware is supplied.
- **Smallest fix:** Correct the equation and implement the every-second path/offset and GPS cross-checks with alarm thresholds derived from those formulas. See `patches/B4-sync-equation-doc.patch`.

### P4 — PMA3-83LN+ intermediate supply-voltage performance is not guaranteed

- **Severity / confidence:** minor; verified documentation gap.
- **Place / evidence:** U760/U810/U830 pin 8, `5V5_GB_TX/RX` = 5.292–5.658 V. PMA3-83LN+ p.2 gives 5 V and 6 V characterization points and a 7 V absolute maximum, not guaranteed performance over the continuous interval.
- **Smallest fix:** Obtain maker confirmation over the rail range or characterize gain/noise at minimum/maximum rail. No immediate overvoltage change is required.

### P5 — Y690 is missing its part definition and has an unsupported abs-max placeholder

- **Severity / confidence:** minor; verified.
- **Place / evidence:** `gen/lib.py:296,309`; Y690 pin 4. It is the only active IC/oscillator without a `gen/parts/*.json` definition. TXC 7X p.1 Table 1 supports 1.62–1.98 V operation but states no absolute maximum; the inline 4.0 V placeholder is not maker evidence.
- **Smallest fix:** Add a root JSON definition using 1.62–1.98 V operation and `absmax: null` until the maker supplies a limit. The actual 1.764–1.836 V rail passes operating requirements.

### P6 — Power-good is only indicative and the startup state omits `5V0_OUT`

- **Severity / confidence:** minor; verified.
- **Place / evidence:** `gen/build_model.py:35-36`; five TPS7A94 PG dividers. TPS7A94 p.7 Table 6.5 FB_PG=0.19–0.21 V with the fitted dividers gives trip points at 90.0–99.5% of nominal, below some load minima. Startup modeling also leaves `5V0_OUT` on while turning off TX/RX/A, concealing P1.
- **Smallest fix:** Document PG as indicative only or raise thresholds; add `5V0_OUT` to startup-off and independent regulator-ramp tests. Do not use the wired PG as proof every rail is valid.

### P9 — Low-voltage jack model/note does not match guaranteed UVLO, but the 11 V label is safe

- **Severity / confidence:** minor; verified calculation and documentation reconciliation.
- **Place:** `gen/blocks.py:82,86-87`; U350/R350/R351; `docs/DESIGN_NOTES.md:530`; README/silk DC-input limit.
- **Evidence:** With a 10 V source and modeled diode drop, UV_35=1.1355 V, below TPS25947 p.9 Table 6.5's 1.183 V minimum rising threshold. Worst threshold corresponds to 10.40–10.73 V at the jack, so the model's 10 V minimum and DESIGN_NOTES' 10.5 V statement are not guaranteed. **The actual README/silk minimum of 11 V remains above that worst threshold**, so this is not an 11 V startup blocker.
- **Smallest fix:** Align the model and detailed note to the labeled 11–15 V range, or change R350 from 402 to 360 kohm if 10/10.5 V operation is intended. The 360 kohm value remains above the datasheet's 350 kohm recommendation and gives 1.250 V at the modeled 9.45 V node.

### A7-2 — Actual carrier 12 V capability is unproved

- **Severity / confidence:** minor because the DC-jack path is already specified; verified evidence gap.
- **Place / evidence:** ZCU102 schematic pages 26/30 connect both sites to `VCC12_SW` without a per-port current guarantee; no ZC706/ZedBoard rating evidence is supplied. Direct connection is not proof of unlimited per-site capability.
- **Smallest fix:** Qualify each carrier at actual load or always use the module jack for full-power operation; do not infer harmlessness from the shared-rail topology.

### A6-1 — The quoted 47° loop corner is not the worst modeled corner

- **Severity / confidence:** minor; verified calculation, with true device spread unknown.
- **Place:** `sim/loop_tolerance.py`; MAX2871 p.12 pin 22, p.15 charge pump and p.3 typical VCO sensitivity.
- **Evidence:** `ICP=(1.63/RSET)(1+CP)` gives 2.55686 mA at RSET=5.1 kohm/CP=7; R=1 gives 25 MHz PFD and N=232 gives 5.8 GHz. Exhaustive 5% capacitor/RSET sign corners reproduce 46.78° minimum over 40 MHz/V, but give 44.15° at the datasheet's 100 MHz/V typical gain and 40.06° at a 130 MHz/V stress point. No guaranteed per-band gain or CP-current spread is published. The 0.8–1.5 ms acquisition run uses nominal parts/unwritten gateware.
- **Smallest fix:** Measure gain on the used VCO bands, include CP variation and rerun acquisition at the slow filter corner. Forty-seven degrees is reasonable over the stated 40–80 range, not a guaranteed minimum.

### G1-1 — Full-load current exceeds the 12 V copper's 10 °C design criterion

- **Severity / confidence:** minor thermal-margin issue; verified calculation.
- **Place:** 0.40 mm 12P0V/12V_BUS tracks and 0.25 mm vias; `tools/rail_drop.py` current model.
- **Evidence:** The existing 1.231/1.239 A 10 °C limits use typical loads. The A7 full-load estimate is 1.454–1.486 A, implying roughly 14–15 °C rather than 10 °C. Voltage drop remains small; this is not an immediate fusing prediction.
- **Smallest fix:** Use maximum loads in the gate and widen the neck to about 0.52 mm and/or add parallel vias/copper to retain the same criterion.

### B1-1 — Turnaround is an estimate with carrier-dependent slow-corner overrun

- **Severity / confidence:** minor; verified arithmetic and missing guaranteed maxima.
- **Place:** `docs/research/LATENCY_ESTIMATE.md`, `FASTPATH_TIMING.md`; TLV3801 Table 6.5.
- **Evidence:** Independent copper extraction gives 1.824 ns. Project analog estimates plus FPGA timing give 8.149–8.549 ns using room-temperature scaling, 9.749–10.149 ns on ZCU102 J4 slow corner and 13.749–14.349 ns on ZedBoard. TLV3801's 225 ps is typical, and RF group delays have no guaranteed maximum.
- **Smallest fix:** Publish typical and slow-corner tables separately and measure the analog edge. ZCU102 J5 is the largest quantified carrier choice improvement; within ZCU102, floorplan/shorten the roughly 2.1 ns FPGA routing before focusing on the small LUT.

### P11 — Supply-spur analysis stops before important aliases

- **Severity / confidence:** note; verified model-coverage gap, not a measured spur.
- **Place / evidence:** `sim/supply_spurs.py:94` stops at ten 2.1 MHz harmonics (21 MHz). Harmonic 38 is 79.8 MHz and 39 is 81.9 MHz around the 80 MS/s clock; harmonic 12 is 25.2 MHz near the reference. Exact nominal RF coincidences include 5.0001/5.8002/5.9997 GHz. Their amplitudes depend on edge spectra/layout and are not predicted by a ten-harmonic triangle model.
- **Smallest fix:** Extend harmonic/edge-ring analysis through at least the ADC alias region and assess RF-band energy with regulator/ferrite rejection, then measure at bring-up.

### P7 — TCXO tolerance and absolute maximum are unavailable

- **Severity / confidence:** note; verified evidence gap.
- **Place / evidence:** `gen/parts/tcxo25.json:65-68`; Y600 pin 4. The maker sheet gives a 3.3 V nominal option but no tolerance or absolute maximum, so only nominal compatibility with 3.234–3.366 V can be asserted.
- **Smallest fix:** Obtain the complete manufacturer specification or select a fully specified oscillator.

### P8 — Automatic power checks omit analog reference/bias and AC-coupled source paths

- **Severity / confidence:** note; verified checker-coverage limitation.
- **Place / evidence:** `gen/model.py:323,495-552`. REG/reference/bias pins are present in part JSON but classed `ana`, so they are excluded from automatic supply checks; the resistor-walking source model also cannot see capacitor-coupled clocks (P2).
- **Smallest fix:** Add explicit internal-reference/bias-node rules and first-edge AC-coupled source cases to the power-state tests. The independent table below covers those pins manually.

### G1-2 — Rail resistance is a coarse path screen, not a nodal voltage solve

- **Severity / confidence:** note; verified.
- **Place / evidence:** `tools/rail_drop.py:11` calls shortest-path resistance a lower bound, whereas track-only shortest-path resistance is an upper bound on equivalent resistance. Ideal zero-resistance pour islands can offset the error either way. Whole-rail-current products are not actual per-load drops. Independent island parsing did verify 636 nonoverlapping same-net/layer islands and reproduced every resistance leader.
- **Smallest fix:** Correct the comment, report per-load drops/headroom and solve the resistor network with finite pour-island resistance. Keep the existing figure as a coarse screen.

### P2 — CDCLVD1204 receives live clocks/select while its 2.5 V supply is off

- **Severity / confidence:** **blocker**; verified circuit and absolute pin limit.
- **Place:** `gen/blocks2.py:135-145`; U640 pins 2/3/4/6/7/8; U615/U665; R668/R669 and R6400/R6402/R6410/R6412.
- **Evidence:** In blank-EEPROM/VADJ-off and jack-only states, U250 and U640/`2V5` are off while Y600/Y610 and U615/U665 remain powered at 3.3 V. CDCLVD1204 p.4 §5.1 limits inputs to −0.2…VCC+0.2 V with no Ioff/clamp exemption. Each AC-coupled 25 MHz clock has τ≈1.921 µs against a 20 ns half-period, so 98.96% of an ideal edge reaches the pin; ideal-source upper-bound current is 15.8–16.5 mA through 192.1 ohm into a 0.2 V clamp. Configured-high `IN_SEL` also supplies about 2.29 V open circuit / 0.674 mA into that clamp through 4.7 kohm. The resistor-walking model cannot see the AC-coupled sources.
- **Smallest fix:** Power U615/U665 and their bypasses from `2V5`; SN74LVC1G17-Q1's 5.5 V-tolerant inputs/Ioff then isolate the live sources. Make `IN_SEL` open-drain with a `2V5` pull-up. Recheck amplitude and edge rate at 2.5 V against the clock buffer's input allowance.

### P1 — Shared inhibit and direct inputs violate LMG1025 off-state ratings

- **Severity / confidence:** **blocker**; verified circuit/rating, with occurrence dependent on independent rail timing.
- **Place:** `gen/blocks2.py:252,550-590`; R795; U740 DSOP; U1101/U1111/U1121/U1131/U1141/U1151 IN+/IN−; `5V0_TX`/`5V0_OUT`.
- **Evidence:** LMG1025-Q1 p.4 §5.1 bounds both inputs at `VDD+0.3 V`; p.5 Table 5.5 gives a 100–250 kohm internal IN− pull-up to its own VDD and no powered-off clamp-current exemption. R795 instead pulls shared `TX_INH` to independent `5V0_TX`. With TX at 5.055 V and OUT off, all six internal pull-ups produce a pre-clamp **3.159–4.076 V** node, not ≤0.3 V. With OUT on and TX off, their pull-ups drive the shared node to 0.978–1.896 V and can back-drive U740 DSOP. Independently, each translator can drive IN+ to 3.3 V before the output LDO's calculated 10.40 ms soft start completes; logic rails can start in 0.75–1.15 ms. The model omits both the internal pull-ups and `5V0_OUT` in its startup-off set.
- **Smallest fix:** Use a second/dual open-drain inhibit: one output and pull-up referenced to `5V0_TX` for U740, the other to `5V0_OUT` for the six LMGs. Do not merely move the shared pull-up. Also isolate/power-good-qualify each `OUTn_3V3` IN+ until `5V0_OUT` is valid; a series-resistor-only alternative needs a guaranteed clamp-current rating and pulse-edge verification. Test every independent ramp/droop permutation.

### P10 — ADS7953 digital supply can exceed its analog supply

- **Severity / confidence:** major; verified recommended-operating-condition violation.
- **Place:** `gen/blocks2.py:668`; U1220 pins 21/28/32; independent `3V3_A` and `3V3_D` regulators.
- **Evidence:** ADS7953 p.10 §7.3 requires +VBD≤+VA at all times. The independent rails each span 3.234–3.366 V, permitting +VBD=3.366 V with +VA=3.234 V, a **132 mV** forbidden difference; either can also lead during ramp. This is not an absolute-maximum overvoltage claim.
- **Smallest fix:** Connect +VBD pin 28 to `3V3_A` and move its local bypass to the same rail. Existing logic thresholds remain compatible and both supplies then track.

### P3 — Mast-feed eFuses bypass the main overvoltage lockout

- **Severity / confidence:** major; verified.
- **Place:** `gen/blocks2.py:738`; U1301/U1351 pins 2/5/6; `JACK_IN`, `MTX_FEED`, `MRX_FEED`.
- **Evidence:** U350 uses R356/R357 for a nominal 15.1 V lockout, but both mast-feed eFuses take `JACK_IN` directly and ground OVLO. Their enables rest low, yet after firmware enables a feed, the 20 V laptop state applies approximately 19.45–20 V to the external masthead. The IC itself is rated for this, but the board's external-feed 10–15 V intent is violated. The model incorrectly caps these switch rails at 15 V because parent-rail override is not propagated.
- **Smallest fix:** Tie both mast-feed OVLO pins to `OV_JACK` so they share U350's threshold, and correct the model's switch-rail state propagation.

### RF-01 — TX attenuation documentation is inconsistent with the simulated drive

- **Severity / confidence:** major; verified by calculation.
- **Place:** U740; `sim/tx_drive.py`; `docs/research/TX_DRIVE.md`; DESIGN_NOTES 6.3–6.4.
- **Evidence:** ADL5375 p.5 gives −1.36 dBm at 5.8 GHz with 1 Vpp differential baseband. The simulated full swings are 0.446–0.614 Vpp, giving `−1.36+20log10(V)=−8.37…−5.60 dBm`. With 34.0 dB downstream gain, +20 dBm therefore needs **5.63–8.40 dB** attenuation, not 13 dB. At 13 dB the calculated output is only **12.63–15.40 dBm**. The hardware can reach +20 dBm because less attenuation is available.
- **Smallest fix:** Correct the note and use 5.6–8.4 dB as the self-test calibration starting range; no resistor change is required. See `patches/RF01-tx-attenuation-doc.patch`.

### RF-02 — A candidate closes low-band C5 in-model but is not a production pass

- **Severity / confidence:** major; verified in the as-laid linear model, with the separate wide-band failure reproduced.
- **Place:** L811/L831, L761, C1350, C774, C1300 and `sim/aslaid/cascade.py`.
- **Evidence:** The optional engineering population is: RX L811/L831 18→**3.3 nH** (LQW15AN3N3G00D), RX C1350 100→**22 pF**; TX L761 18→**3.3 nH**, C774 0.3→**0.1 pF**, C1300 100→**2.2 pF**. Existing 0402 copper/topology is retained and the 3.3 nH shunts preserve PMA RF-IN DC continuity. Baseline/proposed worst 4.9–6.0 GHz margins are RX −1.7705→**−0.9298 dB** and TX −2.8599→**−0.9979 dB**. RX passes the original judge; TX is only 0.0021 dB inside its 1 dB threshold and still fails by **2.709 dB at 6.95 GHz**. C775=0.3 pF makes TX 5.0 GHz 0.99 dB worse and stays DNP.
- **Smallest fix:** Use the tabulated values only for an A/B coupon/engineering build. Obtain measured IC S-parameters and require ≥0.5 dB margin plus closure of the 6.95 GHz residue before production. **No population patch was written:** three required LCSC identifiers were unavailable offline, and guessing them would make the package unorderable. The evidence and omissions are preserved in `work/rf_audit/patch_validation.md`; C774 remains fitted and C775 remains DNP.

### RF-03 — Device phase/delay uncertainty exceeds the candidate margin

- **Severity / confidence:** major; verified by model sweep.
- **Place:** `sim/aslaid/devices.py:37-45,104`; PE43711 and ADL5375 blocks.
- **Evidence:** Varying PE43711 reflection phase at 16 dB return loss changes RX by 1.169 dB and TX by 1.741 dB; at 10 dB return loss the changes are 1.784/2.672 dB. PE43711 delay from the assumed 120 ps to 180 ps moves TX by 1.104 dB. ADL5375 output phase offset moves TX by 1.807 dB at 5.8 GHz. No measured PE43711/ADL5375 S-parameters or HHM1907B1 measured model is supplied.
- **Smallest fix:** Obtain measured complex device models and rerun the exact A/B comparison; retain alternative populations until VNA confirmation.

### RF-04 — Routed RF matching and return geometry violates the group's rules

- **Severity / confidence:** major; verified on committed copper.
- **Place:** PMA matching networks, shunt grounds, `TX_D_OUT`, `ST_LINE`, L1301/L1351.
- **Evidence:** Matching parts are 2.27–2.35 mm from their served pins (about 29–30° at 5.8 GHz); seven shunt grounds exceed 0.30 mm from pad edge (0.325–0.485 mm). PMA cold capacitors are 1.015 mm away, and the 1 µH bias-tee cold bypasses are **14.890/21.710 mm** away. `TX_D_OUT` has a 1.69 mm stitch gap against λ/20=1.417 mm; detector/tap gaps are 3.15–5.55 mm. `ST_LINE` has about 4.2 mm without a reference. No RF line uses a supply pour as nearest reference, and every RF signal via has a ground via within λ/20.
- **Smallest fix:** On the next route, place shunts at IC pads with via-in-pad returns, add local feed bypasses and complete stitching/reference fences. Moving parts only in the model does not fix C5 (RX +0.013 dB; TX C774 +0.25 dB).

### RF-05 — As-laid extraction hides missing references and cold-network behavior

- **Severity / confidence:** major; verified statically and against copper.
- **Place:** `sim/aslaid/extract.py:324-329`; `paths.py:62`; `ST_LINE`/detector branches and bias feeds.
- **Evidence:** When no reference copper exists, extraction assigns the nominal 0.25 mm-gap CPWG impedance rather than failing outside explicit launch voids. `ST_LINE` demonstrates real reference-free segments, so the model cannot warn about them. Cold supply nodes are replaced by an ideal 1 nH+0.2 ohm AC ground, omitting the physical 100 pF/1 µH feed and PMA cold networks.
- **Smallest fix:** Fail extraction on missing reference outside a named launch void; include the cold networks or publish a sensitivity bound. Do not treat the current cascade as supply-isolation evidence.

### RF-09 — Rev-B TX→RX supply/pour isolation is unquantified

- **Severity / confidence:** major; likely evidence gap, not a proven leak.
- **Place:** shared 12V_BUS/5V5_SW/3V8_SW and grounds; `sim/aslaid/pdn.py`.
- **Evidence:** Separate RX/TX/PLL LDOs and gain-block beads provide useful separation, but the bucks, ground planes and upstream buses are shared; cold capacitors/beads are not ideal opens at 5.8 GHz. `pdn.py` uses rev-A `+5V_RF`, In2 supply islands, ADL5611 chokes and bench files, so it cannot answer rev B as written.
- **Smallest fix:** Measure TX OUT→RX IN with proper loads/terminations on engineering boards; if pre-order evidence is required, replace the model with the current In4/shared-bus geometry and measured component curves.

### RF-06 — Detector input model is optimistic by about 2.8 dB

- **Severity / confidence:** minor; verified by calculation.
- **Place:** `sim/aslaid/chains.py:65`; U790/U840.
- **Evidence:** The model uses 1 kohm‖0.5 pF, whereas AD8317 Table 1 at 5.8 GHz gives 110 ohm‖0.05 pF. Including the fitted 51 ohm/1 kohm pick-off, the correct parallel resistances are 34.8447 ohm versus 48.5252 ohm, making the modeled detector level **2.7625 dB high** (`work/rf_audit/rf06_check.txt`). Only 5.8 GHz lies inside the 3.9–7.2 GHz cascade band, so a wideband interpolation is unsupported.
- **Smallest fix:** Obtain a frequency-dependent input model and calibrate detector thresholds on the bench. **No detector-model patch was written**, because using the single in-band point as a wideband model would be unjustified.

### RF-07 — End-launch result lacks convergence and exact-geometry closure

- **Severity / confidence:** minor; verified statically from saved run/NPZ.
- **Place:** `sim/launch/endlaunch.py`; `el8_In1toIn6_t025.log`.
- **Evidence:** The final 4.599 M-cell solve reaches −40 dB energy and gives worst S11=−23.0765 dB, with passive 5.8 GHz power accounting. However, all final geometries use effectively one mesh density, the log warns of an unused PEC primitive, and the model's outer-reference spacing is 1.4416 mm versus 1.57 mm nominal board / 1.6028 mm copper-inclusive stack. No refined-mesh run demonstrates convergence.
- **Smallest fix:** Correct/document geometry, identify the unused primitive and run a refined-mesh comparison before treating 23.1 dB as guaranteed. Keep the current result labeled simulated.

### RF-08 — VCXO control limits exist only in simulation

- **Severity / confidence:** minor; verified hardware range and missing implementation.
- **Place:** Y610, U620/U630; `sim/lock/carrier_loop.py`; supplied gateware.
- **Evidence:** VCXO p.3 requires 0.3–3.0 V control; DAC8551 can output 0–3.3 V. The simulation clamps codes, but no production SPI driver implements that bound.
- **Smallest fix:** Enforce 0.3–3.0 V in the actual driver and test both rails. Documentation guidance is in `patches/RF08-vcxo-clamp-doc.patch`.

### RF-10 — Buck harmonic screen passes, with residual low-frequency/model limitations

- **Severity / confidence:** note; verified bound.
- **Place / evidence:** U320/U330 and MPZ1608S601A networks. With every bead replaced by wire, the worst saved buck-originated path is 1.695 µV at 10.5 MHz, 0.231% of a detector threshold LSB; window-comparator worst is 1.609 µV. Bead resonance corners are 30–252 kHz, already 58.5–74.1 dB down at 2.1 MHz.
- **Smallest fix:** Add measured bead S-parameters and low-frequency load/control-transient tests. No harmonic-driven board change is indicated; this does not close P11's higher-frequency aliases.

### DNP-1 — The release stencils all seven DNP capacitors

- **Severity / confidence:** major manufacturing inconsistency; verified in release Gerbers.
- **Place:** C775/C860/C861/C862/C870/C871/C872; `gen/board.py:1162`; F/B.Paste.
- **Evidence:** All 14 DNP pads have paste flashes. The BOM and native position file correctly exclude all seven, so the package gives the assembler paste but no corresponding fitted part. C862/C872 are also via-in-pad endpoints, making their paste particularly consequential. The release has 1,850 top and 1,068 bottom paste flashes overall.
- **Smallest fix:** Remove paste layers from DNP pads at generation, regenerate and assert zero DNP paste flashes while every fitted pad retains paste. See `patches/DNP-remove-paste.patch`. Keep all seven DNP for this order; the fitted-state analog choices remain separate.

### E4-1 — Gerber-job physical stack-up metadata is wrong

- **Severity / confidence:** major; verified in the release `.gbrjob`.
- **Place:** release job file versus `gen/stack.py` / JLC08161H-7628.
- **Evidence:** The job declares eight layers and 1.6 mm total but assigns **0.035 mm copper to every layer** and a uniform **0.1857 mm dielectric**. The intended process has 35 µm outer / 15.2 µm inner copper and the 0.2104/0.2000 mm dielectric sequence. Clean copper DRC cannot detect this metadata mismatch.
- **Smallest fix:** Write the real physical stack into the exported board/job, or explicitly override/remove the misleading metadata with an unambiguous order stack note. Regenerate and compare every layer before ordering; see `patches/E4-stack-metadata.patch` if safely generated.

### E6-2 — Missing part codes and footprint mismatches do not necessarily fail release

- **Severity / confidence:** major release-gate flaw; verified source path, with no asserted current missing code.
- **Place:** `mfg/make_release.py:80,104`.
- **Evidence:** Missing LCSC references are printed but never appended to `failures`. `FC.report()` returns `nbad`, but it is unused, so a reported land-pattern mismatch can pass while selected HOLE/undrawn/bare-rotation conditions alone fail. The current local model has no missing fitted code; the full catalogue footprint report was unavailable offline.
- **Smallest fix:** Make every missing fitted code and any unreviewed footprint `nbad` fatal, with explicit exceptions only where their meaning is documented. Add fault-injection cases in `patches/E6-release-failure-gates.patch`.

### E2-1 — TX joined-node signal-integrity model uses the wrong lengths

- **Severity / confidence:** minor; verified stale geometry/model coverage.
- **Place:** `sim/tx_line.py`; `tools/pin_distance.py` LINES; TXI/TXQ joined nodes.
- **Evidence:** Actual longest paths are 74.5–81.0 mm with two path vias (five over each branched net), but the line model evaluates 14–30 mm and the placement exemption assumes 20–33 mm. Reusing the existing response at actual lengths gives 17.8–18.0% pin overshoot and **15.5–16.2% after the modulator's 750 MHz response**, versus the documented roughly 10%; this still lumps the four distributed branches.
- **Smallest fix:** Evaluate the real distributed geometry and all vias, then explicitly accept the measured margin or move the arrays back beside the modulator. No numerical interface-limit violation is asserted.

### E2-2 — Long FPGA-to-translator OUT routes lack a validated termination strategy

- **Severity / confidence:** minor; geometry verified, waveform estimate likely.
- **Place:** OUT0–OUT5 from J101 to U1100–U1150, 34.5–112.6 mm, 0.10 mm routes.
- **Evidence:** These CMOS lines have only 10 kohm pull-downs/AXC inputs and no series or far termination. The existing 40 ohm FPGA model and solved 59.7/79.9 ohm line impedances predict about 20%/33% first-incident overshoot at a high-Z far end. At VADJ=2.625 V, ideal outer-line undershoot is about −0.87 V; the 40 ohm source bounds the excess-below−0.5 V current to roughly 9 mA, below the AXC 50 mA clamp rating. Threshold recrossing/double-trigger behavior and actual carrier IBIS were not simulated.
- **Smallest fix:** Run actual carrier IBIS at 1.8/2.5 V over mixed-layer routes; add source-series placement or document a validated acceptance rationale. This is not claimed as proven device damage.

### E6-3 — DRC rule generation can fail without marking a failed gate

- **Severity / confidence:** minor; verified.
- **Place:** `tools/final_checks.py:71`.
- **Evidence:** `gen/project.py` runs with `capture_output=True` and no return-code check. A generation failure can leave stale `.kicad_dru` rules while the rest of the run continues. This is distinct from E6-1's final process status and E6-2's release-content checks.
- **Smallest fix:** Invoke rule generation through the monitored `step()` and add an injected nonzero-exit test; included in `patches/E6-release-failure-gates.patch`.

### E5-1 — Back-fiducial preview coordinate is stale

- **Severity / confidence:** note; verified.
- **Place / evidence:** Actual third back fiducial is (159.5,12) mm; order notes/source comment say (111.5,12). All six physical fiducials have correct 1 mm copper dots in 3 mm mask openings and appear in Gerbers.
- **Smallest fix:** Correct only the documentation/comment used for the preview; do not move the physical fiducial. See `patches/E5-fiducial-doc.patch`.

### IO-02 — A held +5 V input overstresses the power-off input network

- **Severity / confidence:** major; verified nodal calculation, with diode-current sharing unresolved.
- **Place:** `front_end()` in `gen/blocks2.py:465-510`; D650/D1000–D1060, R652/R1002–R1062 and their comparators.
- **Evidence:** TLV3801 p.5 Table 6.1 and its overdrive text require input current below 10 mA. With ±2.5 V off, +5 V held at a jack, and an estimated 0.65 V clamp, AC/termination-off mode drives 34.83 mA through the 24.9+100 ohm path: the 100 ohm 0402 dissipates **121.3 mW**, above its 62.5 mW rating. Termination-on mode gives 16.45 mA total clamp current and 0.294/0.212 W in the two 24.9 ohm parts. External BAV99 and internal comparator clamps share unpredictably; no document guarantees the comparator stays below 10 mA. Full calculations are in `work/io_baseband/audit.log`.
- **Smallest fix:** Use a clamp with guaranteed current sharing and resize/re-rate the series path, or explicitly prohibit source drive until both analog rails are valid and enforce that restriction. Recheck any added resistance against the pulse edge.

### IO-03 — The AC-termination body diode changes negative levels

- **Severity / confidence:** major; verified.
- **Place:** `gen/blocks2.py:478-480`; Q650/Q1000–Q1060 and C655/C1005–C1065; `docs/OPTICS_IO.md`.
- **Evidence:** Each N-FET has source at ground and drain on the 1 nF foot. With termination off, a negative input forward-biases the body diode and holds the foot near −0.6 V. With negligible comparator current, `Vtap=(Vjack−0.6)/2`, not `Vjack`: −0.8/−1.0/−2.0 V at the jack gives about −0.70/−0.80/−1.30 V at the tap. The last exceeds the comparator's nominal −1.0 V lower common-mode limit. The existing generator comment notices the clamp but the documentation's “a level sees no load” and either-polarity claim do not include its transfer.
- **Smallest fix:** Use back-to-back FETs for every AC termination. Otherwise restrict AC mode to nonnegative inputs or publish/calibrate the nonlinear map and a reduced negative range.

### IO-04 — OUT0–OUT5 have unbounded open/short/external-fault behavior

- **Severity / confidence:** major; verified topology and calculated stress; actual device SOA is unqualified.
- **Place:** `gen/blocks2.py:550-590`; R1102/R1112/R1122/R1132/R1142/R1152 and J1100–J1150.
- **Evidence:** The stocked 2 ohm 0603 is rated 0.1 W. Linearizing the LMG1025 p.5 100 mA output point gives a pre-limit short estimate of 1.98 A and 7.81 W in that resistor; regulator limiting does not qualify either component for a continuous short. Source reflection coefficient is about −0.904, and an open 50 ohm cable's first far-end excursion is approximately 9.48 V from a 4.98 V rail. External negative/positive drive can exceed the output's −0.3/5.75 V absolute range or back-feed its rail. There is no jack TVS/system-ESD qualification.
- **Smallest fix:** Coordinate a continuous-current-limited driver, pulse-rated series impedance and jack protection, then test open, short, ± charged cable and ESD. Merely increasing resistor wattage does not qualify the driver; changing to 47 ohm would violate the required matched-load level and is not proposed as a drop-in fix.

### IO-05 — THS4541 power-off input overdrive is not qualified

- **Severity / confidence:** major; likely.
- **Place:** U850 to U860/U870 through R867/R868/R877/R878 and R860/R861/R870/R871; independent `5V0_RX` and `5V0_A` rails.
- **Evidence:** THS4541 p.4 Table 6.1 restricts signal pins to `Vs−−0.5…Vs++0.5` and continuous input current to ±20 mA. With `5V0_A=0`, the demodulator's 3.8 V common-mode maximum through each 22+200 ohm path gives an estimated 14.9 mA into a 0.5 V clamp; a positive 2 Vpp differential extreme gives 17.1 mA. These remain below 20 mA but exceed the pin-voltage range and the p.36 section's illustrative ±15 mA absorption condition.
- **Smallest fix:** Guarantee `5V0_A` before `5V0_RX` in both ramp directions, or disable the demodulator until the FDA supply is valid. Qualify the actual clamps rather than relying only on the estimates.

### IO-06 — REF OUT short exceeds passive and buffer ratings

- **Severity / confidence:** major; likely because output resistance is a characterized point, not a guaranteed short specification.
- **Place:** `gen/blocks.py` clocks; U670, R670, J670.
- **Evidence:** SN74LVC1G17-Q1 p.4 Table 5.1 allows ±50 mA continuous output current. Using the p.6 0.7 V/24 mA output point as 29.2 ohm gives `3.3/(33+29.2)=53.1 mA` and **93.0 mW** in R670, versus its 62.5 mW 0402 rating. No external clamp protects active overvoltage/negative drive.
- **Smallest fix:** Change R670 to 39 ohm, 0805/≥0.125 W, then recheck the 50 ohm level and edge; add suitable external jack protection. At the same linearized corner this gives about 49.6 mA and 96 mW.

### PP-01 — ADC capture/configuration is not implemented

- **Severity / confidence:** major system-integration gap; verified absence, not a copper error.
- **Place:** `gateware/fastpath/fastpath.v:6`; `sim/lock/carrier_loop.py:8`; `docs/INTERFACES.md`; AD9251 U910.
- **Evidence:** The RTL is explicitly a timing placeholder with no production ADC receiver. Channel B is wired as −I and channel A as +Q. AD9251 Rev.C p.33 Table 16 defaults register 0x14 to non-interleaved 3.3 V CMOS; pp.30/33 require the interleave setting and shadow-register commit. No executable offset-binary centering/negation, DCO-edge test, register setup or known +I/−I/+Q/−Q pattern test exists. Raw `0−B_code` would also be wrong around mid-code: recovery is `M−(B_code−M)` in signed centered form.
- **Smallest fix:** Implement and simulate the ADC receiver and SPI sequence, constrain the DCO edge, and test all four signs on every carrier. Document any external firmware dependency. No PCB change is indicated.

### MC-01 — Carrier fit and overhang support are not established

- **Severity / confidence:** major release-evidence gap; verified absence of dimensioned proof.
- **Place:** 168×68.5 mm outline; `gen/floorplan.py` HOLES_OVER/H7; `PLAN.md:171-186`; all five carrier sites.
- **Evidence:** The 91.5 mm overhang assumes the carrier edge at x=76.5 mm; the 70.0 mm ZCU102 site pitch is explicitly inferred. UG1182 p.95 establishes outward orientation but its Fig.2-1 is unscaled. No ZC706/ZedBoard mechanical guide or carrier CAD is supplied. H5/H6/H7 support the board only with the documented separate base plate and correctly measured M2.5 posts; no post lengths, stiffness or wrench/vibration load calculation is supplied.
- **Smallest fix:** Measure or obtain CAD for connector centre/rotation, carrier edge, adjacent-site pitch, nearby XYZ envelopes and standoffs; release a per-site base-plate/post drawing before installation. Do not infer fit from electrical pin maps.

### MC-02 — J101 stencil option conflicts with the transcribed Samtec requirement

- **Severity / confidence:** major; likely because the maker PDF itself is unavailable.
- **Place:** `docs/ORDER_NOTES.md:37`; J101 B.Cu/B.Paste.
- **Evidence:** All 160 pads have 0.64 mm lands and 0.125 mm radial paste margin, hence 0.89 mm apertures. `docs/research/FMC_FACTS.md` section 5 transcribes Samtec ASP-134604-01-MKT as 0.152 mm stencil stock, while ORDER_NOTES permits 0.12 mm. The exact PDF could not be fetched because the sandbox blocked public web access.
- **Smallest fix:** Confirm the maker document, then require 0.15/0.152 mm at J101 or a step stencil while retaining 0.89 mm apertures.

### MC-03 — End-launch slot and board-thickness tolerance stack is open

- **Severity / confidence:** major; verified that worst-case fit is not guaranteed.
- **Place:** J1300 (168,6) and J1350 (168,62.5); `docs/ORDER_NOTES.md:17`; Amphenol 132322 Rev.D sheet 1, note 6/side view.
- **Evidence:** The drawing specifies a 1.57 mm nominal board and 1.73 mm slot. The board is 1.60 mm nominal and the order allows 1.70 mm maximum, leaving only 0.03 mm nominal clearance before connector-slot tolerance. The drawing's general tolerance could eliminate that clearance; a specific guaranteed slot minimum was not supplied.
- **Smallest fix:** Obtain a guaranteed slot tolerance or measure production connectors, impose `board maximum < slot minimum`, and perform a real-part insertion/solder fit check.

### MC-04 — Exact connector drawings and wrench access remain unverified

- **Severity / confidence:** major evidence gap; verified absence.
- **Place:** Thirteen C496549 vertical SMAs, two C496551 right-angle SMAs and C381116 J350; `docs/TO_FETCH.md` item 13.
- **Evidence:** The supplied vertical-SMA PDF is C496550, a different offset-pin part. Exact C496549/C496551/C381116 drawings are absent. The universal land has 2.6/1.5 mm centre and 2.8/1.7 mm ground pads, 16.000 mm minimum pitch and 3.9 mm nominal margin to the assumed tool envelope, but no exact leg/body/tool dimensions prove fit. J350's MPN suggests 2.0 mm while a generator comment says 2.1 mm. Sandbox-blocked public fetches prevented closure.
- **Smallest fix:** Obtain the exact maker drawings and parts, verify drills/body envelopes/contact numbering/plug, and perform the listed 1:1 real-part and named-torque-wrench test.

### MC-05 — End-launch both-face assembly is not explicit

- **Severity / confidence:** major; likely assembly omission risk.
- **Place:** J1300/J1350; `docs/ORDER_NOTES.md:34,43`.
- **Evidence:** Both connectors are SMD with one top signal pad and two ground pads on each face. Amphenol sheet 1 shows the centre contact and four ground legs. Generic both-sides/through-hole assembly wording does not explicitly require soldering and inspecting every contact on both faces.
- **Smallest fix:** Add a connector-specific fully-seated, both-face centre/ground soldering and inspection instruction; see `patches/MC-assembly-pg-doc.patch`.

### IO-07 — TX trim scale is wrong

- **Severity / confidence:** minor; verified.
- **Place:** R712/R713/R732/R733 = 909 ohm; `docs/DESIGN_NOTES.md:212`.
- **Evidence:** The pin resistance is `(174+26.4…27.6)||124||60k = 76.50…76.68 ohm`. A 5 V/4096 DAC step therefore produces **102.7–103.0 µV per pin** (about 206 µV differential), not 46 µV. Full-scale trim adds about 0.421 V/pin and can exceed the modulator's intended pin range if software uses the old bound.
- **Smallest fix:** Correct calculations/firmware and constrain combined drive+trim. To retain 46 µV/step, use approximately 2.03 kohm instead; documentation correction is in `patches/IO-documentation-init-trim.patch`.

### IO-08 — Fitted DNP feedback capacitors give about 954 MHz, not 400 MHz

- **Severity / confidence:** minor; likely because the full nonlinear FDA response was not simulated.
- **Place:** C862/C872; `gen/blocks2.py:364`.
- **Evidence:** Differentially, the demod legs present 94 ohm and the FDA inputs 400 ohm, so 2.2 pF sees `94||400=75.76 ohm`; `fc=1/(2π·75.76·2.2 pF)=954 MHz`. The parts are DNP in the current build.
- **Smallest fix:** Use about 5.2 pF for 400 MHz and verify against the actual THS4541 response, or correct the note. This calculation does not assert that 400 MHz is optimal.

### IO-09 — Required ADC/DAC register initialization is incomplete

- **Severity / confidence:** minor documentation/firmware-readiness issue; verified.
- **Place:** `gen/sheet_adc.py:86-88`; `gen/sheet_dac.py:63-67`; `docs/BRINGUP.md`.
- **Evidence:** AD9251 p.33 Table 16 defaults 0x14 to non-interleaved/3.3 V CMOS and p.30 makes 0x08–0x18 shadowed. Required examples are 0x14=0xA0 at VADJ=1.8 V or 0x20 at 2.5 V, then 0xFF=0x01. DAC60508Z needs GAIN register 0x04=0x00FF for the intended divider-disabled, buffer-gain-2, 0–5 V output configuration. These writes/commit/readback tests are absent.
- **Smallest fix:** Add exact initialization and verification to software and bring-up; documentation-only edits are in `patches/IO-documentation-init-trim.patch`.

### PP-02 — ZedBoard VADJ documentation is too broad

- **Severity / confidence:** minor; verified.
- **Place:** `docs/BRINGUP.md:113`; `gateware/constraints/zedboard_lpc.xdc`; `gen/fmc_pins.py` FAMILY.
- **Evidence:** The generated ZedBoard constraints use `LVDS_25`, `DIFF_TERM TRUE` and `LVCMOS25`; UG471 pp.91–94 limits this HR-bank LVDS/internal-termination setup to 2.5 V. Bring-up instead says ZedBoard/ZC706 may use 1.8 or 2.5 V.
- **Smallest fix:** Require ZedBoard J18=2.5 V in the documentation. If 1.8 V is required, add external 100 ohm terminations and a distinct constraint set with internal termination disabled. See `patches/PP02-zedboard-vadj-doc.patch`.

### PP-03 — The upstream polarity checker has structural blind spots

- **Severity / confidence:** minor; verified.
- **Place:** `tools/pair_polarity.py:27-95`; `gen/fmc_pins.py:162`.
- **Evidence:** It discovers only `_P/_N` nets touching J101. Its “26 pairs” are 25 true LVDS pairs plus single-ended ADC_DCO; it cannot see REFIN, LOs, DEM/THS/ADC analog pairs, the RF balun or pseudo-differential clock inputs. Unknown endpoint signs pass, walks can stop at the first chip, and missing carrier `fpga_pn` evidence skips checks. The independent audit found no actual reversal after checking 2,766 placed-pad mappings.
- **Smallest fix:** Add table-driven endpoint/sign assertions for every path on both model and PCB, reject unknown/missing P/N evidence, and add carrier/XDC and ADC sign tests.

### MC-06 — PG_C2M documentation contradicts the placed pad

- **Severity / confidence:** minor; verified.
- **Place:** J101 D01 (6.995,59.015 mm); `PLAN.md:155-157`; `gen/blocks.py:37`.
- **Evidence:** D01's actual net is unconnected and the model deliberately assigns `None`, while PLAN says PG_C2M is read and inhibits operation.
- **Smallest fix:** Correct PLAN to say it is open by design, or wire and implement the described monitor. The documentation patch is `patches/MC-assembly-pg-doc.patch`.

### MC-07 — Default launch-solver geometry is not the routed launch

- **Severity / confidence:** minor; verified.
- **Place:** `sim/launch/endlaunch.py:46,121-122,215-218`.
- **Evidence:** The saved `el8_In1toIn6_t025.log` uses six inner voids and 0.25 mm taper and gives worst S11=−23.077 dB. No-argument execution instead selects only In1/In2 and taper 1.0. `LEG_T=0.30` is used for both faces and the bottom leg is tied to `Z_B`, rather than reproducing drawing dimensions and the 1.73 mm slot. The planar result therefore is not a worst-case assembled-connector proof.
- **Smallest fix:** Import `gen/launch_geom.py`, default to six voids/0.25 taper, model the actual top/bottom legs and slot, then rerun convergence with that geometry.

### IO-10 — Research closure and stale notes are narrower than claimed

- **Severity / confidence:** note; verified.
- **Place / evidence:** `gen/sheet_dac.py:10` says 100 ohm on window thresholds but the netlist has 1 kohm/1 µF (1 ms); `docs/DESIGN_NOTES.md:328` omits the separate `(10k||15k)·100nF=600 µs` pole; the housekeeping docstring wrongly puts TCA6408A bus/port supplies on different rails; `PART_WITNESSES.md:122` concludes readiness from pin transcriptions although its own open questions include ADC/DAC functional behavior.
- **Smallest fix:** Correct the notes and narrow the conclusion to pin-definition closure, linking the remaining functional tests. Included in the conservative documentation patch where unambiguous.

### PP-04 — LO phase-reversal wording needs a functional qualification

- **Severity / confidence:** note; verified.
- **Place:** `gen/blocks2.py:63-66`; both LO paths and `SGN_I` decision logic.
- **Evidence:** Both LO crosses are physically present and intentional. A common LO reversal multiplies both demodulated axes by −1, leaving `I×Q` unchanged, but absolute `SGN_I` and window decisions see a 180 degree rotation until the loop/LUT convention absorbs it. No explicit known-sign firmware test exists.
- **Smallest fix:** Qualify the comment and add a known-sign loop/decision test; no routing change is needed.

### PP-05 — Primary pairing/pinning documents are missing

- **Severity / confidence:** note; verified evidence gap.
- **Place / evidence:** YC124 arrays, T850 HHM1907B1, VITA 57.1 and ZC706/ZedBoard primary pin maps. Placed topology is internally consistent, but maker-internal array pairing/balun phase and direct current-standard text cannot be independently certified from the local files. UG1182 Fig.A-1 and its rev-1.0 schematic provide actual-PDF witnesses for the ZCU102 grid.
- **Smallest fix:** Add the primary documents and encode their pairing rules. Do not substitute a different connector/balun datasheet as evidence.

### MC-08 — J101's coarse VRML body is unsuitable for clearance proof

- **Severity / confidence:** note; verified.
- **Place / evidence:** J101 model versus B.Fab. Conventional VRML scaling gives a 60.85×12.18×6.50 mm main box, while B.Fab is 57.00×14.68 mm and the courtyard differs again. Rear-hole clearance depends on which body is used.
- **Smallest fix:** Use a manufacturer or drawing-derived solid for carrier/standoff collision studies; keep the fabrication outline only as a documented conservative witness.

## 4. Section 7 questions answered by number

### A. New since the last outside look

#### A1 — Overhang, fit and support

##### Board and support geometry actually placed

The outline centre-line is exactly **168.0 x 68.5 mm**, thickness **1.6 mm**, eight copper layers. The statement “91.5 mm beyond the carrier” is equivalent to assuming the carrier edge at x=76.5; it is not a measurement of any carrier. H7 is present in the board and in `HOLES_OVER` at (104.5,50.5), 28.0 mm past that assumed edge.

| Hole | Centre (x,y) | Drill | Ground pad OD | Net | Nearest other courtyard-bbox clearance |
|---|---|---:|---:|---|---|
| H1 | (10.9, 65.75) | 2.7 | 4.6 | GND | 2.705 to J101 courtyard bbox |
| H2 | (10.9, 2.75) | 2.7 | 4.6 | GND | 2.705 to J101 courtyard bbox |
| H3 | (65.5, 63.25) | 2.7 | 4.6 | GND | 3.31002 to D1217 courtyard bbox |
| H4 | (65.5, 6.7) | 2.7 | 4.6 | GND | 6.3843 to R1203 courtyard bbox |
| H5 | (164.5, 13) | 2.7 | 4.6 | GND | 3.53 to J1300 courtyard bbox |
| H6 | (164.5, 55.5) | 2.7 | 4.6 | GND | 3.21513 to L1351 courtyard bbox |
| H7 | (104.5, 50.5) | 2.7 | 4.6 | GND | 5.575 to C260 courtyard bbox |

The nearest-courtyard test is conservative. At H1/H2, J101's courtyard bounding box is 2.705 mm away, but its B.Fab outline is 3.000 mm away; a 5 mm-across-flats hex standoff has corner radius 2.887 mm, leaving 0.113 mm to that fabrication outline, conditional on its agreement with the missing maker drawing. The coarse VRML model is not a valid alternative (MC-08). No component courtyard crosses either long edge. At an **assumed** 70.0 mm two-card pitch, board-to-board gap is 1.50 mm; rear standoff corners may project 0.137 mm beyond each narrowed long edge, leaving 1.226 mm nominal hardware-to-hardware gap. This arithmetic does not prove the pitch or carrier clearance.

The support concept is mechanically sensible but incomplete as an assembly: four FMC-site supports plus H7 in the middle of the overhang and H5/H6 near its far edge form a three-post outboard support. `docs/BRINGUP.md` section 2 correctly requires a common base plate and measured M2.5 posts. Without that plate, correct post lengths and screws, the 91.5 mm cantilever is **not held**. No stiffness, screw-load, wrench-load or vibration calculation was supplied or performed.

##### Height audit and what it does and does not show

- Six vertical SMAs lie over the nominal carrier region on the **outer** face: (38,22.5), (54,22.5), (70,22.5), (38,38.5), (54,38.5), (70,38.5). Seven more are beyond x=76.5. Their exact C496549 height is unknown; the assigned Amphenol 132134-10 STEP is a surrogate, not maker evidence.
- On the inner face at x<=76.5, non-connector model families are 0402/0603/0805 passives, SOT/SC70/WQFN, one SOIC-8 and one small oscillator. U101 at (22.0,4.4) is SO8N, 1.75 mm maximum (ST M24C02 rev 8, Fig. 17/Table 19, p.30). Y690 at (49.8,53.45) is 1.00 +/-0.10 mm (TXC 7X rev A pp.1,3). These are below the locally transcribed VITA 4.7 mm module-inner-face envelope. This is not a complete maximum-height certification for every passive.
- J101 is on the inner face at (8.9,34.25), and its connector envelope is part of the FMC mating interface rather than a generic component-height allowance. The supplied coarse model cannot certify its envelope.
- The two right-angle SMAs, DC jack, fan header and both end-launch SMAs are beyond the nominal carrier edge. Amphenol's flange gives a drawing-derived top height of 0.38 + 6.35/2 = **3.555 mm** at J1300/J1350. The right-angle SMA's 9.5 mm height appears only as a secondary comment in `tools/sma_models.py`; the DC and vertical-SMA heights are unverified.

##### Carrier fit table

| Carrier site | Local mechanical evidence and nearby parts | Fit conclusion | Overhang support conclusion |
|---|---|---|---|
| ZCU102 HPC0, J5 | UG1182 p.95: outward. Fig. 2-1 p.11: right-hand site with power switch, power connector and nearby inductors/power parts; local research specifically flags the pin-40-side obstruction | **Not established.** Need connector-to-edge, site pitch and XYZ envelopes; cannot certify one card or simultaneous J4/J5 cards | H5/H6/H7 can support only to a separate common plate; post length unknown |
| ZCU102 HPC1, J4 | Same outward statement; left-hand site, adjacent FMC site and small switches/components in Fig. 2-1 | **Not established.** The 70 mm pitch and side clearances are inferred, and LA30-33 electrical absence says nothing about fit | Same; also coordinate both cards' plates and post locations |
| ZC706 HPC, J37 | Carrier pin map and constraints only; no mechanical guide/CAD in supplied files | **Not established.** Orientation, edge position, nearby parts and HPC/LPC pitch cannot be inferred from electrical maps | Base plate and three measured posts required; no carrier-specific length can be derived |
| ZC706 LPC, J5 | Same evidence limitation | **Not established**, including simultaneous use with J37 | Same |
| ZedBoard LPC | Constraint/pin map only; no mechanical guide/CAD in supplied files | **Not established** | Same; single site does not remove the outboard-support requirement |

**Exactly what carrier CAD or measurement must establish:** connector-centre XY and rotation; module u-axis direction; carrier edge intersection and therefore actual overhang; adjacent-site pitch; all carrier top/bottom parts and connectors within the module footprint, with height above/below carrier; FMC standoff XY, diameter and height; carrier thickness and feet/base height; and clearance for two modules and their cable/wrench envelopes. A photograph without scale cannot substitute for these dimensions.

#### A2 — Inputs

##### Termination, ranges, and thresholds

For all seven IN channels and REF IN, the exported netlist confirms two 24.9 Ω resistors, 100 Ω to the comparator, a 1 nF foot capacitor, and the AO3400A/BAV99 connections.

* **50 Ω mode:** total 49.8 Ω and tap = jack/2 before clamp/bias effects. At an ideal +5 V held at the jack, `I = 100.40 mA` and each resistor dissipates `(5/2)^2/24.9 = 0.251 W`, below the selected part's catalog 0.4 W rating. The termination FET carries the same current and, at the AO3400A's 48 mΩ maximum 2.5 V-gate resistance, dissipates only about 0.484 mW. At −2 V the tap is −1.0 V. Normal −2…+5 V jack input therefore maps to −1…+2.5 V at the pin.
* **AC mode:** `τ = 49.8 Ω × 1 nF = 49.8 ns`; the associated high-pass corner is 3.196 MHz. Positive DC levels pass after the capacitor charges; negative levels have IO-03's body-diode behavior.
* **Power-up termination:** TCA9555 ports are inputs at reset with internal pull-ups (p. 3 description and p. 6 electrical table), so TERM rises with `3V3_D` and turns on each termination FET. AO3400A p. 2 gives 48 mΩ maximum at VGS = 2.5 V. The link gates instead have 4.7 kΩ to ground: the worst 100 µA pull-up produces 0.47 V, below the FET's 0.65 V minimum threshold.
* **DAC threshold before feedback:** `Vtd = 0.6 VDAC − 1.0`, hence −1.0…+2.0 V for 0…5 V. A 12-bit step is 0.7324 mV at the pin and 1.4648 mV at the jack in 50 Ω mode.
* **Differential-input constraint:** TLV3801 p. 5, Table 6.4 specifies ±1.5 V differential. The full threshold and input ranges cannot be used independently. Require `|Vsignal(pin) − Vthreshold(pin)| ≤ 1.5 V` (3 V at the jack in 50 Ω mode), as the design note already says.

##### Hysteresis, including output levels and common mode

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

##### CMP_EN and back-power

`CMP_EN = VADJ × 100/110 = 0.9091 VADJ`: 1.555 V at the 1.71 V minimum and 2.273 V at 2.5 V. This exceeds the 1.25 V TPS7A94 and 1.2 V LM27761 enable maxima, and the 0.9 V TPS7A20 enable maximum. Gating 2V5, N2V5, and 3V3_CMP from VADJ prevents deliberate LVDS drive into an unpowered FPGA bank. The TLV3801 has no stated supply-sequence order, so the independent rail ramps require bench validation for output glitches, not an inferred sequencing failure.

Other paths:

* Window-threshold DACs remain on 5 V while window comparators are off. Their 1 kΩ series resistors bound the estimated input-clamp current to about 4.4 mA, below the TLV3801's 10 mA limit, and each resistor stays below 62.5 mW.
* An input threshold DAC can drive an unpowered OPA2388 through 10 kΩ with roughly 0.45 mA worst-case, below the 10 mA momentary overvoltage-current limit described on OPA2388 p. 19.
* THS4541 PD uses 10 kΩ from `3V3_CMP`, limiting PD current during early ramp to about 0.3 mA. This addresses the PD pin but not IO-05's analog inputs.
* IO-02 remains: an externally driven detector jack can power the clamp/comparator inputs before CMP_EN enables the rails.

##### Maximum detector pulse and charged cable

No detector model, maximum pulse width, or maximum repetition rate is supplied, so there is no universal detector maximum to certify. The defensible bound is the labeled +5 V held level: 0.251 W per 24.9 Ω resistor with the rails on. A 20 m, 100 pF/m, 5 V charged cable stores 25 nJ; ideally each equal series resistor receives 12.5 nJ, and initial peak power is the same 0.251 W. That energy is benign relative to the continuous rating, but the resistor's maker pulse/SOA curve is unavailable.

At +12 V, outside the label, the simple terminated estimate is already 1.446 W per 24.9 Ω resistor. With the analog rails off, the nodal clamp model gives 47.6 mA and 1.75/1.17 W in the two resistors. A ground clip or external supply beyond the labeled range is therefore not protected.

#### A3 — Outputs

##### Normal drive, reflections, and faults

Using the LMG1025 p. 5 maximum 52 mV drop at 100 mA as a 0.52 Ω linearized high-side resistance:

| VDD | Current into 50 Ω | Far-end high | LMG high-side conduction | R2 power | Load power |
|---:|---:|---:|---:|---:|---:|
| 4.75 V | 90.44 mA | 4.522 V | 4.25 mW | 16.36 mW | 409.0 mW |
| 4.98 V | 94.82 mA | 4.741 V | 4.68 mW | 17.98 mW | 449.6 mW |
| 5.25 V | 99.96 mA | 4.998 V | 5.20 mW | 19.99 mW | 499.6 mW |

The nominal “about 4.8 V” claim is reasonable. A matched 50 Ω far end has no load reflection. Open and short behavior, external drive, and ESD are covered in IO-04. For high-impedance loads, fitting 47 Ω instead of 2 Ω provides source back-termination and avoids the roughly 10 V open-cable transient, at the cost of a lower matched-load level.

##### Dissipation versus repetition and pulse width

Let `D = pulse width × repetition rate` for a 50 Ω far-ended cable. At 4.98 V:

* Load, R2, and LMG high-side conduction powers are respectively `449.6D`, `17.98D`, and `4.68D` mW.
* The 100 pF/1 MHz read of Figure 5-1 gives about 1.7 mA supply current and 8.5 mW total internal supply power; add the conduction term above. At 1 MHz the external load's average contribution is `94.82D mA` to regulator current.
* LMG1025 Table 5.5 gives 40 mA at 30 MHz with no load and 51 mA with 100 pF. No-load internal supply power is about 0.200 W, or 13.3 °C rise at the DEE package's 66.7 °C/W. With a 50% 50 Ω duty cycle, add about 2.34 mW conduction and 47.41 mA to the no-load current, giving about 87.4 mA per channel and 0.202 W internal dissipation. The 100 pF/30 MHz point is 0.255 W total supply power, 17.0 °C before resistive-load conduction.
* Static high into 50 Ω has only the 75 µA quiescent maximum plus load current and 4.68 mW high-side conduction.

There is no guaranteed “highest repetition rate” in the supplied data sheet: the table characterizes 30 MHz, Figure 5-1 extends to 60 MHz, and the 1.25 ns minimum input pulse is typical, not a guaranteed full-specification frequency limit.

##### Output regulator loading and back-power

Six outputs held high at 4.98 V require `6 × 94.82 = 568.9 mA`, below the TPS7A94's 1 A recommended output current. The LDO's load-related dissipation is approximately `(5.5−4.98) × 0.5689 = 0.296 W`, before quiescent current. At 30 MHz and 50% duty, the no-load-current estimate gives about 524 mA for six channels. These static/repetition budgets do not include an output short; IO-01 and IO-04 describe back-power and fault states that the budget cannot make safe.

#### A4 — Hand repairs

##### Electrical disposition by group

`hand_repair_audit.py` parses every literal operation without importing `pcbnew`, then checks it against the preserved board. **All 164 operations reconcile: zero mismatches.** Every added track/via exists with the requested width/diameter, every removed object is absent, and every width change is exact. A separate graph walk of all 14 repaired non-power signal nets found one pad-connected component per net and no dangling track ends. DRC reports no unconnected items. The electrical review is:

| group | verdict, including stubs, islands, current and guards |
|---|---|
| 1, `U790_TADJ` | The 4.33 mm net joins U790.6 to R791.1 through one via. It is a high-impedance analog adjustment, so 0.10 mm is not a current problem. No island or dangling end. |
| 2, U640 | `CLKIN1_P`, `CLK_SEL_B` and all six `VAC_REF` pads are each whole. The new VAC_REF via-in-pad is covered by the filled/capped order. Short 0.10 mm clock/bias runs have no supply-current concern. |
| 3, knot | U651's ground and 3V3_A vias are present; C1203.2 has its ground via. The 3V3_A additions total 13.3 mΩ and 5V0_A 30.2 mΩ track-only, so the 0.30 mm inner runs are not hidden thin feeders. MAST_RX_EN, EXP_RST_N, LD_RX and LD_TX each reach every pad with no dangling end. |
| 4, C1000/MOSI | The 1.59 mm, 0.25 mm ground link has about 3.1 mΩ track resistance and joins C1000.2 to C1002.2. MOSI is whole across its three new vias; 0.10 mm is adequate for slow SPI. No isolated ground pad remains. |
| 5, comparator necks | All five are exactly 0.20 mm over only 0.20 mm length. They are short local 3V3_CMP fan-outs, not long high-current trunks; narrowing removes the 0.075 mm threshold-via clearance problem without a meaningful current penalty. |
| 6, spurs | All seven old segments are absent. ADC_D4, ADC_D5, ADC_D7 and SIG_BAR3 remain whole with no dangling ends. |
| 7, return vias | All three 0.45/0.25 mm ground vias are present. They reduce the intended IN0_IN/IN1_IN/REFIN_TAP return distances without a DRC violation. |
| 8, rail feeders | N2V5 additions are 0.45–0.50 mm and 2V5 0.80 mm. The complete added 2V5 path is 76.8 mΩ track-only, or 17.7 mV at 230 mA. VADJ's 5.096 mm, 0.38 mm In4 link is 15.2 mΩ. No added high-current path remains at signal-track width. |

**MAST_RX_EN detour.** The whole net is 179.02 mm (174 mm of new route plus pre-existing pieces), with nine added vias and about 1.88 Ω added track resistance. That resistance and its static-enable delay are negligible behind R1351's 100 kΩ pull-down. It is not in the latency path. Its guard effect is real but bounded: `pairs.json` records 2.9 mm beside TXI1 at 0.132 mm, under the 5 mm neighbour allowance, and the pair remains 96% coupled with zero leg-to-leg length error. IN4 remains 96% coupled, 0.012 mm between legs; the direct MAST gap on IN4_N is 0.280 mm. There is no continuous switching concern while the enable is held, only a configuration-time transition. No reroute is justified by the evidence.

##### All 164 operation dispositions

| op | operation (generator-frame mm) | disposition against preserved board |
|---|---|---|
| TADJ.1 | add `U790_TADJ` F.Cu, 2 seg, 0.98 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| TADJ.2 | add `U790_TADJ` B.Cu, 3 seg, 3.35 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| TADJ.3 | add `U790_TADJ` via (151.200,25.850) | one 0.45/0.25 mm through via present; fill/cap on order |
| U640.1 | remove `CLKIN1_P` B.Cu (22.200,64.600)-(22.300,64.600) | exact old segment absent; no reintroduced spur |
| U640.2 | remove `CLKIN1_P` B.Cu (22.300,64.600)-(22.500,64.400) | exact old segment absent; no reintroduced spur |
| U640.3 | remove `CLKIN1_P` B.Cu (22.500,64.400)-(22.500,63.900) | exact old segment absent; no reintroduced spur |
| U640.4 | remove `CLKIN1_P` B.Cu (22.500,63.900)-(22.700,63.700) | exact old segment absent; no reintroduced spur |
| U640.5 | remove `CLKIN1_P` B.Cu (22.700,63.700)-(23.600,63.700) | exact old segment absent; no reintroduced spur |
| U640.6 | add `CLKIN1_P` B.Cu, 4 seg, 2.10 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| U640.7 | add `CLK_SEL_B` B.Cu, 3 seg, 1.90 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| U640.8 | add `VAC_REF` In5.Cu, 2 seg, 3.07 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| U640.9 | add `VAC_REF` B.Cu, 2 seg, 1.85 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| U640.10 | add `VAC_REF` via (21.750,65.250) | one 0.45/0.25 mm through via present; fill/cap on order |
| U640.11 | add `VAC_REF` via (20.250,67.700) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.1 | remove `GND` B.Cu (60.200,19.700)-(59.600,19.700) | exact old segment absent; no reintroduced spur |
| KNOT.2 | remove `GND` B.Cu (59.600,19.700)-(59.200,20.100) | exact old segment absent; no reintroduced spur |
| KNOT.3 | remove `GND` via (59.200,20.100) | old via absent |
| KNOT.4 | add `GND` via (60.450,19.700) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.5 | remove `3V3_A` B.Cu (60.200,20.700)-(59.600,20.700) | exact old segment absent; no reintroduced spur |
| KNOT.6 | remove `3V3_A` B.Cu (59.600,20.700)-(59.200,20.700) | exact old segment absent; no reintroduced spur |
| KNOT.7 | remove `3V3_A` via (59.200,20.700) | old via absent |
| KNOT.8 | remove `3V3_A` In4.Cu (59.400,20.800)-(59.200,20.700) | exact old segment absent; no reintroduced spur |
| KNOT.9 | remove `3V3_A` In4.Cu (59.400,20.800)-(61.700,23.100) | exact old segment absent; no reintroduced spur |
| KNOT.10 | add `3V3_A` In4.Cu, 2 seg, 1.05 mm, w0.30 | every segment and width exact; group connectivity reviewed |
| KNOT.11 | add `3V3_A` In4.Cu, 3 seg, 2.48 mm, w0.30 | every segment and width exact; group connectivity reviewed |
| KNOT.12 | add `3V3_A` via (59.650,20.650) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.13 | remove `5V0_A` In5.Cu (55.500,11.600)-(55.500,11.800) | exact old segment absent; no reintroduced spur |
| KNOT.14 | remove `5V0_A` In5.Cu (55.500,11.800)-(56.800,13.100) | exact old segment absent; no reintroduced spur |
| KNOT.15 | remove `5V0_A` In5.Cu (56.800,13.100)-(56.800,14.300) | exact old segment absent; no reintroduced spur |
| KNOT.16 | remove `5V0_A` In5.Cu (56.800,14.300)-(56.600,14.500) | exact old segment absent; no reintroduced spur |
| KNOT.17 | remove `5V0_A` In5.Cu (56.600,14.500)-(56.600,15.100) | exact old segment absent; no reintroduced spur |
| KNOT.18 | remove `5V0_A` via (56.600,15.100) | old via absent |
| KNOT.19 | remove `5V0_A` In2.Cu (56.600,15.100)-(52.600,15.100) | exact old segment absent; no reintroduced spur |
| KNOT.20 | remove `5V0_A` In2.Cu (52.600,15.100)-(51.600,16.100) | exact old segment absent; no reintroduced spur |
| KNOT.21 | remove `5V0_A` In2.Cu (51.600,16.100)-(50.300,16.100) | exact old segment absent; no reintroduced spur |
| KNOT.22 | remove `5V0_A` In2.Cu (50.300,16.100)-(49.800,16.600) | exact old segment absent; no reintroduced spur |
| KNOT.23 | remove `5V0_A` In2.Cu (49.800,16.600)-(49.650,16.750) | exact old segment absent; no reintroduced spur |
| KNOT.24 | add `5V0_A` In2.Cu, 4 seg, 2.73 mm, w0.30 | every segment and width exact; group connectivity reviewed |
| KNOT.25 | add `5V0_A` In5.Cu, 2 seg, 5.28 mm, w0.30 | every segment and width exact; group connectivity reviewed |
| KNOT.26 | add `5V0_A` via (51.800,15.350) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.27 | add `GND` via (60.050,13.000) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.28 | remove `IN4_D` In2.Cu (38.300,16.200)-(38.800,16.700) | exact old segment absent; no reintroduced spur |
| KNOT.29 | remove `IN4_D` In2.Cu (38.800,16.700)-(43.600,16.700) | exact old segment absent; no reintroduced spur |
| KNOT.30 | remove `IN4_D` In2.Cu (43.600,16.700)-(43.900,16.400) | exact old segment absent; no reintroduced spur |
| KNOT.31 | add `IN4_D` In2.Cu, 3 seg, 5.87 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.32 | add `MAST_RX_EN` F.Cu, 3 seg, 1.83 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.33 | add `MAST_RX_EN` In2.Cu, 8 seg, 28.34 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.34 | add `MAST_RX_EN` B.Cu, 4 seg, 7.89 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.35 | add `MAST_RX_EN` In5.Cu, 1 seg, 4.95 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.36 | add `MAST_RX_EN` In2.Cu, 3 seg, 5.75 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.37 | add `MAST_RX_EN` In5.Cu, 4 seg, 9.27 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.38 | add `MAST_RX_EN` In2.Cu, 19 seg, 52.44 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.39 | add `MAST_RX_EN` In5.Cu, 6 seg, 15.74 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.40 | add `MAST_RX_EN` In2.Cu, 12 seg, 42.76 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.41 | add `MAST_RX_EN` B.Cu, 5 seg, 5.64 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.42 | add `MAST_RX_EN` via (56.650,15.100) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.43 | add `MAST_RX_EN` via (31.350,13.250) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.44 | add `MAST_RX_EN` via (27.800,19.200) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.45 | add `MAST_RX_EN` via (27.800,24.150) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.46 | add `MAST_RX_EN` via (31.650,28.100) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.47 | add `MAST_RX_EN` via (38.950,32.850) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.48 | add `MAST_RX_EN` via (82.500,44.200) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.49 | add `MAST_RX_EN` via (94.400,53.050) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.50 | add `MAST_RX_EN` via (132.650,48.550) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.51 | add `EXP_RST_N` F.Cu, 3 seg, 1.47 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.52 | add `EXP_RST_N` In2.Cu, 6 seg, 13.55 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.53 | add `EXP_RST_N` In5.Cu, 5 seg, 11.44 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.54 | add `EXP_RST_N` F.Cu, 3 seg, 3.98 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.55 | add `EXP_RST_N` In5.Cu, 4 seg, 7.89 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.56 | add `EXP_RST_N` In2.Cu, 4 seg, 5.44 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.57 | add `EXP_RST_N` B.Cu, 5 seg, 10.34 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.58 | add `EXP_RST_N` In5.Cu, 4 seg, 4.89 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.59 | add `EXP_RST_N` via (59.250,20.200) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.60 | add `EXP_RST_N` via (71.100,17.200) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.61 | add `EXP_RST_N` via (81.300,14.500) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.62 | add `EXP_RST_N` via (79.950,11.200) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.63 | add `EXP_RST_N` via (73.550,7.600) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.64 | add `EXP_RST_N` via (68.750,8.350) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.65 | add `EXP_RST_N` via (61.700,14.250) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.66 | add `EXP_RST_N` via (57.900,11.700) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.67 | add `EXP_RST_N` F.Cu, 1 seg, 0.74 mm, w0.15 | every segment and width exact; group connectivity reviewed |
| KNOT.68 | remove `LD_RX` F.Cu (58.950,16.887)-(58.950,19.500) | exact old segment absent; no reintroduced spur |
| KNOT.69 | remove `LD_RX` via (58.950,19.500) | old via absent |
| KNOT.70 | remove `LD_RX` In5.Cu (59.100,19.600)-(58.950,19.500) | exact old segment absent; no reintroduced spur |
| KNOT.71 | remove `LD_RX` In5.Cu (59.400,19.600)-(59.100,19.600) | exact old segment absent; no reintroduced spur |
| KNOT.72 | remove `LD_RX` In5.Cu (60.300,20.500)-(59.400,19.600) | exact old segment absent; no reintroduced spur |
| KNOT.73 | remove `LD_RX` In5.Cu (60.300,43.400)-(60.300,20.500) | exact old segment absent; no reintroduced spur |
| KNOT.74 | add `LD_TX` F.Cu, 3 seg, 2.96 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.75 | add `LD_TX` In5.Cu, 4 seg, 13.38 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.76 | add `LD_TX` In2.Cu, 9 seg, 20.42 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.77 | add `LD_TX` In5.Cu, 4 seg, 6.12 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.78 | add `LD_TX` via (59.150,19.550) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.79 | add `LD_TX` via (60.250,32.450) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.80 | add `LD_TX` via (79.550,32.350) | one 0.45/0.25 mm through via present; fill/cap on order |
| KNOT.81 | add `LD_RX` F.Cu, 4 seg, 3.62 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.82 | add `LD_RX` In5.Cu, 6 seg, 24.12 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| KNOT.83 | add `LD_RX` via (58.700,20.400) | one 0.45/0.25 mm through via present; fill/cap on order |
| C1000.1 | remove `MOSI` B.Cu (22.500,23.000)-(22.500,28.800) | exact old segment absent; no reintroduced spur |
| C1000.2 | add `MOSI` B.Cu, 1 seg, 5.10 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| C1000.3 | add `MOSI` via (22.500,28.100) | one 0.45/0.25 mm through via present; fill/cap on order |
| C1000.4 | remove `MOSI` B.Cu (22.500,28.800)-(24.000,30.300) | exact old segment absent; no reintroduced spur |
| C1000.5 | remove `MOSI` B.Cu (24.000,30.300)-(24.000,31.100) | exact old segment absent; no reintroduced spur |
| C1000.6 | remove `MOSI` B.Cu (24.000,31.100)-(24.900,31.100) | exact old segment absent; no reintroduced spur |
| C1000.7 | remove `MOSI` B.Cu (24.900,31.100)-(25.400,31.600) | exact old segment absent; no reintroduced spur |
| C1000.8 | remove `MOSI` B.Cu (25.400,31.600)-(25.400,33.400) | exact old segment absent; no reintroduced spur |
| C1000.9 | remove `MOSI` B.Cu (25.400,33.400)-(25.900,33.900) | exact old segment absent; no reintroduced spur |
| C1000.10 | remove `MOSI` B.Cu (25.900,33.900)-(25.900,37.400) | exact old segment absent; no reintroduced spur |
| C1000.11 | remove `MOSI` B.Cu (25.900,37.400)-(27.000,38.500) | exact old segment absent; no reintroduced spur |
| C1000.12 | remove `MOSI` B.Cu (27.000,38.500)-(27.000,41.800) | exact old segment absent; no reintroduced spur |
| C1000.13 | remove `MOSI` B.Cu (27.000,41.800)-(26.900,41.800) | exact old segment absent; no reintroduced spur |
| C1000.14 | remove `MOSI` B.Cu (26.900,41.800)-(26.600,42.100) | exact old segment absent; no reintroduced spur |
| C1000.15 | remove `MOSI` B.Cu (26.600,42.100)-(26.600,42.800) | exact old segment absent; no reintroduced spur |
| C1000.16 | remove `MOSI` B.Cu (26.600,42.800)-(28.300,44.500) | exact old segment absent; no reintroduced spur |
| C1000.17 | remove `MOSI` B.Cu (28.300,44.500)-(28.300,46.400) | exact old segment absent; no reintroduced spur |
| C1000.18 | add `GND` B.Cu, 3 seg, 1.59 mm, w0.25 | every segment and width exact; group connectivity reviewed |
| C1000.19 | add `MOSI` F.Cu, 2 seg, 2.67 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| C1000.20 | add `MOSI` In5.Cu, 4 seg, 5.65 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| C1000.21 | add `MOSI` In2.Cu, 7 seg, 17.42 mm, w0.10 | every segment and width exact; group connectivity reviewed |
| C1000.22 | add `MOSI` via (20.600,29.950) | one 0.45/0.25 mm through via present; fill/cap on order |
| C1000.23 | add `MOSI` via (16.950,34.000) | one 0.45/0.25 mm through via present; fill/cap on order |
| STUBS.1 | `3V3_CMP` F.Cu (19.800,33.600)-(19.600,33.600) -> w0.20 | one exact segment at requested width; current-carrying review below |
| STUBS.2 | `3V3_CMP` F.Cu (19.800,42.900)-(19.600,42.900) -> w0.20 | one exact segment at requested width; current-carrying review below |
| STUBS.3 | `3V3_CMP` F.Cu (19.800,49.100)-(19.600,49.100) -> w0.20 | one exact segment at requested width; current-carrying review below |
| STUBS.4 | `3V3_CMP` F.Cu (19.800,52.200)-(19.600,52.200) -> w0.20 | one exact segment at requested width; current-carrying review below |
| STUBS.5 | `3V3_CMP` F.Cu (19.800,58.400)-(19.600,58.400) -> w0.20 | one exact segment at requested width; current-carrying review below |
| SPURS.1 | remove `ADC_D4` B.Cu (11.588,39.475)-(11.600,39.500) | exact old segment absent; no reintroduced spur |
| SPURS.2 | remove `ADC_D4` B.Cu (11.600,39.500)-(11.900,39.800) | exact old segment absent; no reintroduced spur |
| SPURS.3 | remove `ADC_D5` B.Cu (11.975,38.188)-(12.000,38.200) | exact old segment absent; no reintroduced spur |
| SPURS.4 | remove `ADC_D5` B.Cu (12.000,38.200)-(12.000,38.500) | exact old segment absent; no reintroduced spur |
| SPURS.5 | remove `ADC_D7` B.Cu (10.367,39.700)-(10.400,39.700) | exact old segment absent; no reintroduced spur |
| SPURS.6 | remove `ADC_D7` B.Cu (10.400,39.700)-(10.600,39.900) | exact old segment absent; no reintroduced spur |
| SPURS.7 | remove `SIG_BAR3` F.Cu (61.750,15.700)-(61.138,15.700) | exact old segment absent; no reintroduced spur |
| RETURN.1 | add `GND` via (27.700,32.600) | one 0.45/0.25 mm through via present; fill/cap on order |
| RETURN.2 | add `GND` via (28.150,27.300) | one 0.45/0.25 mm through via present; fill/cap on order |
| RETURN.3 | add `GND` via (158.850,26.500) | one 0.45/0.25 mm through via present; fill/cap on order |
| FEEDERS.1 | add `N2V5` In5.Cu, 2 seg, 4.11 mm, w0.50 | every segment and width exact; group connectivity reviewed |
| FEEDERS.2 | add `N2V5` B.Cu, 13 seg, 22.52 mm, w0.50 | every segment and width exact; group connectivity reviewed |
| FEEDERS.3 | add `N2V5` In2.Cu, 2 seg, 1.54 mm, w0.50 | every segment and width exact; group connectivity reviewed |
| FEEDERS.4 | add `N2V5` B.Cu, 1 seg, 0.80 mm, w0.45 | every segment and width exact; group connectivity reviewed |
| FEEDERS.5 | add `N2V5` B.Cu, 4 seg, 8.13 mm, w0.50 | every segment and width exact; group connectivity reviewed |
| FEEDERS.6 | add `N2V5` F.Cu, 4 seg, 15.54 mm, w0.50 | every segment and width exact; group connectivity reviewed |
| FEEDERS.7 | add `N2V5` via (24.750,33.550) | one 0.45/0.25 mm through via present; fill/cap on order |
| FEEDERS.8 | add `N2V5` via (25.000,51.600) | one 0.45/0.25 mm through via present; fill/cap on order |
| FEEDERS.9 | add `N2V5` via (25.700,52.850) | one 0.45/0.25 mm through via present; fill/cap on order |
| FEEDERS.10 | add `N2V5` via (32.250,57.900) | one 0.45/0.25 mm through via present; fill/cap on order |
| FEEDERS.11 | add `N2V5` B.Cu, 1 seg, 5.30 mm, w0.50 | every segment and width exact; group connectivity reviewed |
| FEEDERS.12 | add `N2V5` F.Cu, 6 seg, 12.16 mm, w0.50 | every segment and width exact; group connectivity reviewed |
| FEEDERS.13 | add `N2V5` B.Cu, 6 seg, 16.55 mm, w0.50 | every segment and width exact; group connectivity reviewed |
| FEEDERS.14 | add `N2V5` via (80.200,40.100) | one 0.45/0.25 mm through via present; fill/cap on order |
| FEEDERS.15 | add `N2V5` via (84.550,50.400) | one 0.45/0.25 mm through via present; fill/cap on order |
| FEEDERS.16 | add `2V5` B.Cu, 12 seg, 45.31 mm, w0.80 | every segment and width exact; group connectivity reviewed |
| FEEDERS.17 | add `2V5` F.Cu, 3 seg, 14.63 mm, w0.80 | every segment and width exact; group connectivity reviewed |
| FEEDERS.18 | add `2V5` B.Cu, 4 seg, 15.68 mm, w0.80 | every segment and width exact; group connectivity reviewed |
| FEEDERS.19 | add `2V5` In5.Cu, 3 seg, 4.20 mm, w0.80 | every segment and width exact; group connectivity reviewed |
| FEEDERS.20 | add `2V5` In2.Cu, 1 seg, 3.30 mm, w0.80 | every segment and width exact; group connectivity reviewed |
| FEEDERS.21 | add `2V5` B.Cu, 1 seg, 3.40 mm, w0.80 | every segment and width exact; group connectivity reviewed |
| FEEDERS.22 | add `2V5` In2.Cu, 2 seg, 1.93 mm, w0.80 | every segment and width exact; group connectivity reviewed |
| FEEDERS.23 | add `2V5` via (112.300,24.000) | one 0.45/0.25 mm through via present; fill/cap on order |
| FEEDERS.24 | add `2V5` via (126.450,22.850) | one 0.45/0.25 mm through via present; fill/cap on order |
| FEEDERS.25 | add `2V5` via (140.000,17.700) | one 0.45/0.25 mm through via present; fill/cap on order |
| FEEDERS.26 | add `2V5` via (143.450,17.500) | one 0.45/0.25 mm through via present; fill/cap on order |
| FEEDERS.27 | add `2V5` via (146.750,17.500) | one 0.45/0.25 mm through via present; fill/cap on order |
| FEEDERS.28 | add `2V5` via (150.150,17.500) | one 0.45/0.25 mm through via present; fill/cap on order |
| FEEDERS.29 | `VADJ` In4.Cu (10.700,15.200)-(7.100,18.800) -> w0.38 | one exact segment at requested width; current-carrying review below |

#### A5 — Corrected rail and pair gates

**Answer: the independent-island correction is valid for the supplied copper, and the reported resistance leaders are reproduced. It is not by itself proof of correct DC drop.**

- `work/system_budget/island_audit.py` parsed 44 same-net/layer pour groups containing 636 islands. Shapely intersection found **zero** same-net, same-layer intersecting or touching island pairs. Thus the former artificial merging of separate islands is not repeated by hidden geometric overlap.
- The exact-commit `tools/rail_drop.py` run reached every parsed pin, found every expected source, judged 166 chips, and printed zero over its typical-load 250 mΩ/40 mV gates. No `UNREACHED` line occurred.
- Reproduced resistance leaders include VADJ U1150.5 at 218 mΩ, N2V5 D1020.1 at 205 mΩ, 3V3_D U1220.28 at 190 mΩ, and 2V5 U1061.8 at 156 mΩ. The VADJ path inspection traverses distinctly indexed islands; it is not an accidental single node per layer.
- Treating an entire island as one zero-resistance node remains an approximation. Actual per-load voltage ranking and margin are addressed in G1; the resistance leaderboard is not that answer.

**No numerical challenge to the accepted 2.5 mm rule.** Only four vias on `PULSE_NETS` exist. Measuring centre-to-centre against every ground via gives:

| pulse via | nearest ground via | round-trip at 7.1 ps/mm | verdict |
|---|---:|---:|---|
| IN0_JACK at (33.40,27.10) | 1.562 mm | 22.2 ps | worst actual, still below 2.5 mm |
| REFIN_TAP at (160.70,26.60) | 0.804 mm | 11.4 ps | pass |
| IN1_JACK at (34.20,26.60) | 0.728 mm | 10.3 ps | pass |
| REFIN_TAP at (159.50,26.60) | 0.658 mm | 9.3 ps | pass |

The 2.5 mm limit itself is a 35.5 ps round-trip. Compared with the board's fastest specified comparator edge (135 ps), the actual worst is 16% and the limit 26%; compared with the LMG1025's specified 650 ps rising edge into 220 pF, they are 3% and 5%. This does not prove every external detector waveform is benign, but it gives no numeric basis to reject the accepted rule or demand another route. No other `pair_check` rule was reviewed here.

#### A6 — Loop filters at 5%

**Datasheet inputs.** MAX2871 page 12 (pin 22) and page 15 (charge pump) give the CP relation; page 2 gives the integer-N PFD limit; page 3 gives only a **100 MHz/V typical** VCO sensitivity. It has no guaranteed per-band gain table or CP-current min/max.

\[
I_{CP}=\frac{1.63}{R_{SET}}(1+CP),\qquad R_{SET}=5.1\text{ k}\Omega,\quad CP=7
\]
\[
I_{CP}=2.55686\text{ mA};\qquad \pm1\%\ R_{SET}\Rightarrow2.53155\text{–}2.58269\text{ mA}
\]

The code-0/code-15 endpoints evaluate to 0.3196/5.1137 mA, consistent with the datasheet's typical 0.32/5.12 mA rows. With `R=1`, doubler and reference divide-by-two off, \(f_{PFD}=25\text{ MHz}\). \(N=232\) gives \(25\text{ MHz}\times232=5.8\text{ GHz}\), below the 140 MHz integer-N limit.

For the fitted passive filter, independently summed shunt admittances give

\[
Y=sC_1+\frac1{R_2+1/(sC_2)}+\frac1{R_3+1/(sC_3)},\qquad
F(s)=\frac{1/Y}{1+sR_3C_3}
\]
\[
L(s)=\frac{I_{CP}}{2\pi}F(s)\frac{2\pi K_V}{sN}
\]

Inputs are C1=390 pF ±1%, C2=6.8 nF ±5%, C3=160 pF ±5%, R2=820 Ω ±1%, R3=2.00 kΩ ±1%, plus RSET ±1%. All 64 tolerance sign combinations were evaluated at each gain. These gain values are stress points, **not datasheet-guaranteed bands**.

| \(K_V\) (MHz/V) | crossover (kHz) | phase margin (°) | worst closed-loop peaking (dB) |
|---:|---:|---:|---:|
| 40 | 56.76–59.31 | 46.78–50.54 | 3.34 |
| 60 | 79.39–82.82 | 48.04–51.33 | 2.79 |
| 80 | 101.03–105.37 | 46.60–49.93 | 2.58 |
| 100 (datasheet typical) | 121.30–126.85 | 44.15–47.65 | 2.67 |
| 130 | 149.30–156.58 | 40.06–43.69 | 3.30 |

The 25 MHz CP-to-TUNE transimpedance changes by −0.596/+0.620 dB over the five component tolerances, reproducing the project's small spur-filtering change. (Its absolute value is impedance, not dimensionless spur attenuation.)

**Is 47° adequate?** At the stated 40–80 MHz/V stress range, the loop remains stable with ≤3.34 dB peaking, and 47° is a reasonable design margin for the nested 3 kHz carrier loop. It is not a guaranteed worst case: 44.2° occurs at the datasheet's own typical gain and 40.1° at 130 MHz/V. There is no datasheet basis for claiming a guaranteed minimum at all.

**Lock.** A linear unit-frequency-step calculation at the slowest crossover corner takes 27.9 μs to remain within 1%. That is much shorter than the acquisition FFT (1024 samples at 4 MS/s = 256 μs) and its 60 μs post-jump wait, so the 5% capacitors do not dominate the quoted acquisition time. Saved `sim/lock/out/lock.json` covers 23 starts: 22 lock at 0.787–1.504 ms, while the −550 kHz/low-gain run does not lock. However, `carrier_loop.py:8` says the gateware is unwritten, its loop uses nominal 60 MHz/V and nominal components, and it was not rerun at the 5% corners. Therefore **0.8–1.5 ms is plausible simulation evidence, not a verified lock-time bound**.

#### A7 — Maximum 12 V budget and carrier supplies

The supplied script reproduces 893/1072 mA without fan and 973/1172 mA with fan (typical/max-scaled). It has no output load on `5V0_OUT`. For one output at 4.98 V, using the LMG1025 maximum 52 mV drop at 100 mA as 0.52 Ω:

\[
I_{50}=\frac{4.98}{50+2+0.52}=94.896\text{ mA}
\]

The PA's specified voltage coefficient adds \(0.02\text{ mA/mV}\times400\text{ mV}=8\text{ mA}\), giving 183 mA at 8.4 V rather than the 175 mA table maximum at 8.0 V. Output-related current reaches 12 V through the 5.52 V buck at 88% efficiency:

\[
I_{12,add}=\frac{5.52\times6(I_{internal}+D I_{50})}{0.88\times12}
\]

| Case | internal current per driver | six-output 5 V current | total 12 V current | input power | plus two 0.5 A mast feeds |
|---|---:|---:|---:|---:|---:|
| 30 MHz, 50% high, datasheet 40 mA typical | 40 mA | 524.5 mA | **1.454 A** | 17.45 W | 2.454 A |
| Same, project's 25% unknown-current scaling | 50 mA | 584.5 mA | **1.486 A** | 17.83 W | 2.486 A |
| All six DC high, 75 μA quiescent each | 0.075 mA | 569.4 mA | **1.478 A** | 17.73 W | 2.478 A |

These totals conservatively retain a legacy 12.5 mA max-scaled pending output allowance on 5V0_A even though all six drivers moved to 5V0_OUT. Removing that double count subtracts 6.53 mA at 12 V, giving 1.448/1.479/1.471 A respectively (and 2.448/2.479/2.471 A with both mast feeds).

These are engineering upper-case estimates, not guaranteed maxima: the 40 mA driver figure is typical, and the PA has no current-versus-RF-drive guarantee. Nevertheless, they quantify the required supply. The **12 V, 3 A DC-jack label is appropriate**, including two 0.5 A mast feeds with about 0.5 A remaining allowance. U350 protects the board input at 2.5 A; the mast eFuses are separate and also draw from the jack.

The FMC's guaranteed baseline remains 1 A. ZCU102 schematic pages 26 and 30 tie both FMC sites to `VCC12_SW`, with the input switch on page 59; there is no separate per-site regulator/current limit in that path, but this is not evidence of an unlimited per-site rating. The supplied project itself notes that no carrier guide gives a 12 V figure, and ZC706/ZedBoard vendor power evidence was not present. Full operation therefore belongs on the module jack unless each carrier is separately qualified.

### B. The concept and its numbers

#### B1 — Turnaround

The independent fastpath rerun used 6.1 ps/mm on outer copper, 7.1 ps/mm on inner copper and 10 ps/via. It writes only under `work/system_budget/`.

| Leg | Components | Delay |
|---|---|---:|
| RX | demodulator series 8 ps + demodulator→amplifier 712 ps + amplifier→series 10 ps + series→comparator 49 ps + comparator→FMC 120 ps | **899 ps** |
| TX | longest connector→divider pair 920 ps + modulator pin node 5 ps | **925 ps** |
| Total routed copper | RX + TX | **1.824 ns** |

The checked-in JSON's 1.826 ns differs by only 2 ps. Using the project's analog estimates (RX RF 1.3 ns, threshold crossing 1.0 ns, comparator 0.225 ns, TX drive 0.3 ns, TX RF 0.9 ns) gives 5.549 ns outside the FPGA.

| FPGA figure used | Total RX jack→TX jack |
|---|---:|
| ZCU102 room-temperature scaling, 2.6–3.0 ns | **8.149–8.549 ns** |
| ZCU102 J5 slow corner, 4.2–4.4 ns | **9.749–9.949 ns** |
| ZCU102 J4 slow corner, 4.2–4.6 ns | **9.749–10.149 ns** |
| ZedBoard slow corner, 8.2–8.8 ns | **13.749–14.349 ns** |

A guaranteed sum cannot be produced: TLV3801 Table 6.5 gives 225 ps **typical**, no maximum; the RF parts do not guarantee their total group delay; and the 1 ns threshold estimate depends on the received edge. Vivado figures are available placed-and-routed estimates, not measurements.

**Single largest reduction:** among the quantified carrier choices, using ZCU102 J5 instead of ZedBoard removes 4.4 ns at the slow corner. Within ZCU102, the FPGA is still the largest block (4.2–4.6 ns). Its supplied timing breakdown assigns 1.1 + 1.0 = 2.1 ns to routing versus 0.2 ns to the table, so floorplanning/shortening that routing is the productive board-independent optimization; merely shrinking the lookup table cannot recover the whole FPGA delay. A hardwired bypass could remove the FPGA block but changes the architecture and is not a proven smallest fix.

#### B2 — Link budget and false events

Independent link arithmetic at 5.8 GHz:

\[
FSPL=20\log_{10}\frac{4\pi df}{c}=107.716\text{ dB at 1 km}
\]
\[
N=-174+10\log_{10}(200\times10^6)+3=-87.990\text{ dBm}
\]
\[
P_{RX,peak}=20+24+24-107.716=-39.716\text{ dBm},\qquad SNR_{ideal}=48.273\text{ dB}
\]

The table's 45 dB therefore includes 3.27 dB of implicit implementation allowance relative to the ideal antennas/free-space calculation. Its range equation is

\[
d_{km}=10^{(45-L_{cable}-SNR_{need}-6)/20}
\]

That reproduces the published numbers and the 3 km margins (−1.24 dB bare, +5.76 dB at +27 dBm, +8.76 dB at +30 dBm). Removing the 6 dB reserve doubles range; adding 6 dBi at each dish multiplies it by \(10^{12/20}=3.98\).

The inconsistency is that `TX_PEAK_DBM=20` is the 5×5 corner while `IDLE_BELOW_DB=11`, and `lab_snr_db()` explicitly returns **idle** SNR. If 30/34 dB are that same decision-SNR quantity, the starting value must be \(45-11=34\) dB. The conditional correction is:

| Setup | 3×3 published / idle-referenced | 5×5 published / idle-referenced |
|---|---:|---:|
| Module at dish, 0.7 dB | 2.60 / **0.733 km** | 1.64 / **0.462 km** |
| Lab, 20 m LMR-400 each end, 14 dB | 0.562 / **0.158 km** | 0.355 / **0.100 km** |
| Lab, 20 m LMR-600 each end, 9.6 dB | 0.933 / **0.263 km** | 0.589 / **0.166 km** |
| +20 dBm mast PA + LNA | 2.60 / **0.733 km** | 1.64 / **0.462 km** |
| +27 dBm mast PA + LNA | 5.82 / **1.641 km** | 3.67 / **1.035 km** |
| +30 dBm mast PA + LNA | 8.22 / **2.317 km** | 5.19 / **1.462 km** |

At 3 km on that definition, the 3×3 margin including reserve is −12.24 dB bare, −5.24 dB with +27 dBm and −2.24 dB with +30 dBm—not the published positive margins. If the 30/34 dB requirements were instead intentionally peak-referenced, the published ranges survive, but the documents must define and derive that different quantity.

**False events.** The supplied Gaussian noise model has \(A=1/0.98=1.02041\), cascade ENBW 257.606 MHz, and

\[
\sigma=\frac{A}{\sqrt{S(200\text{ MHz}/ENBW)}},\qquad p=Q(0.5/\sigma)
\]

For 2 M decisions/s and \(M\) message opportunities, one false event/hour requires \(p=1/(3600\times2\times10^6M)\). The resulting requirements are 23.72 dB for M=8 and 23.93 dB for M=24, only 0.21 dB apart—not 30/34 dB. At 30 dB this model gives \(p=9.7\times10^{-43}\), and at 34 dB \(p=3.9\times10^{-104}\), per threshold decision. Thus the published numbers are not an analytical false-event rate from the supplied model; they may be empirical allowances, but the real decision strobe, multiple-comparator union bound, pulse/gating behavior and interference model must be documented before a rate can be verified.

#### B3 — Transmitter leakage into the local receiver

**Internal self-test path.** Each 1 kΩ pick-off in a 50 Ω environment gives \(20\log_{10}(1050/50)=26.444\) dB. SKY13370 Table 3 guarantees 18 dB isolation at 3.8–5.85 GHz; its supplied measured S3P has 24.17 dB at 5.801 GHz:

\[
I_{sheet}=26.444+18+26.444=70.889\text{ dB},\qquad I_{typ}=76.921\text{ dB}
\]
\[
P_{RX}=20-I=-50.89\text{ dBm (sheet-row case)},\quad -56.92\text{ dBm (typical)}
\]

These are 50 Ω datasheet-based estimates, not an end-to-end guarantee with the actual 1 kΩ-loaded switch ports. The desense allowance in DESIGN_NOTES 19.3 is correctly \(-88+10=-78\) dBm, requiring \(20-(-78)=98\) dB. The internal path is therefore **27.1 dB above that allowance in the switch-sheet case** (21.1 dB typical), and it enters after any external antenna filter. The 100 dB board target is also unmet. This level is far below compression, so the internal issue is desense/false events, not damage.

Both controls resting at zero is not an off state: SKY13370 Table 4 defines only 10 and 01. The default leak is consequently unverified until software selects a path.

**External antenna path.** Let antenna-only isolation be \(I_A\), so the blocker at RX ANT is \(20-I_A\) dBm. PMA3-83LN's 5 V rows give approximately \(17.2-18.7=-1.5\) dBm input P1dB, so avoiding first-LNA compression requires \(I_A>21.5\) dB. With 36.1 dB maximum documented RX-chain gain, the demodulator's 15 dBm absolute input and 8.2 dBm P1dB require respectively

\[
I_A>20+36.1-15=41.1\text{ dB},\qquad I_A>20+36.1-8.2=43.9\text{ dB}
\]

The LNA's +16 dBm absolute input is not exceeded until isolation falls below 4 dB, but compression/desense occurs much earlier. The listed 20 dB dual-polarized antenna is not enough even for first-stage linearity. Two dishes plus a channel filter can meet 98 dB only by measured combined performance; their lower estimated 40 + 40 = 80 dB is insufficient.

#### B4 — Experiment setup and synchronization

**High voltage/trigger safety (B4-1).** The supplied BME PCD manuals state that On/Off spacing below their rating can damage a push-pull switch, both push-pull pairs must be driven, state must be refreshed before 100 ms expires, triggers must be running before HV is enabled, and HV must be returned to zero/off before triggers stop. The 2025 manual says to remain above 50 ns unless the factory approves less. The module has no hardware interlock, the gateware is only a combinational timing example, and `TX_INH`/power-up holds outputs low. The setup's instruction to test outputs before connecting HV does not cover these run-time and shutdown requirements. This must be fixed before HV connection.

**Shorted output (B4-3).** With 2 Ω external and 0.52 Ω output resistance,

\[
I_{short}\approx\frac{5}{2.52}=1.98\text{ A},\quad P_R=I^2\times2=7.9\text{ W},\quad P_{driver,R}=I^2\times0.52=2.0\text{ W}
\]

The documentation's ideal-switch 2.5 A warning identifies the hazard, but the datasheet-resistance calculation still leaves severe resistor and driver stress and no hardware remedy. A short/open-cable test and current/energy limiting are needed.

**Synchronization (B4-2).** For clock offset \(\delta\), forward/reverse delays \(d_f,d_r\), and an added one-way delay \(\Delta\):

\[
\widehat\delta=\delta+\frac{d_f-d_r}{2}+\frac{\Delta}{2},\qquad
\widehat d=\frac{d_f+d_r}{2}+\frac{\Delta}{2}
\]

Thus added one-way delay appears at **half**, not full, in the path estimate. The two-way formulas themselves are correct only after calibrating asymmetry. The planned GPS second witness and rejection of prover links for synchronization are sound, but no supplied gateware implements timestamps, cross-checks or alarms.

The setup correctly marks cable routes, licensing, lightning/grounding, detector pulses, Pockels delay and dish isolation as open measurements. They remain prerequisites, not verified setup evidence.

### C. The circuit against the data sheets

#### C1 — RF and LO

**Interfaces that match their documents.** MAX2871 REF_IN has 100 nF AC coupling and is driven from 3.3 V CMOS through 33 Ω; this is within the 0.7 Vpp-to-VCC input interval on datasheet p.2, “Reference Oscillator Input.” Each used RF output leg has its own 27 nH pull-up and 1.5 pF DC block. RSET is 5.1 kΩ and NOISE_FILT/BIAS_FILT/REG each have 1 µF, matching the pin table on p.12. Unused RFOUTB pins go directly to VCC_RF, which is the prescribed unused-differential-output connection on p.16. The LO pins are AC-coupled differentially and their polarity reversal is intentional.

ADL5380 has ADJ open as required above 5 GHz, ENBL low for normal operation, and a 1:1 balun with 1.5 pF blocks. Its datasheet p.3 gives −6 to +6 dBm LO drive; p.4 gives 8.2 dBm RF P1dB and −7.5 dB RF return loss at 5.8 GHz. The design meets the intended topology, but the actual MAX2871 differential LO level at 5.8 GHz is not established by the available measured data; only the datasheet’s 3 GHz output test condition is reproduced here. Treat LO level as a bring-up measurement, not a checked number. The same reservation applies to the ADL5375’s −6 to +6 dBm LO input range on datasheet p.6.

The ADL5380-to-THS4541 interface is consistent. With ADJ open, the demodulator common mode is about `5.0−1.2 = 3.8 V`. Each leg sees 22+200 Ω, so the differential source load is about 444 Ω. With 402/200 Ω feedback and 2.40 V Vocm, the THS input common mode is

`2.40×200/602 + 3.80×402/602 = 3.335 V`.

At the lowest stated 5.02 V arm supply, the THS positive input limit of approximately VS+−1.3 V is 3.72 V, leaving 0.385 V. I did not expand this into a general baseband stability audit.

PE43711 uses 3.3 V (within its 2.3–5.5 V range), serial mode high, and all parallel control inputs grounded as required on datasheet pp.3 and 9. Its maximum-attenuation power-up state is correct for both chains. PMA3-83LN+ rails are 5.5 V, between the 5 V and 6 V characterization conditions on p.2, and below the 7 V absolute maximum. PMA3-83MP+ has 8 V and the correct input/output bias topology. Its Iadj calculation includes the datasheet’s 115 µA pin current:

`V(Iadj) = (8/3480 − 115 µA)/(1/3480 + 1/1000) = 1.696 V`.

This confirms the intended 1.7 V operating point on PMA3-83MP+ p.2; the unloaded-divider value of 1.79 V is not the right pin calculation.

AD8317 uses the manufacturer’s standard 52.3 Ω-style termination topology (51 Ω fitted), 47 nF input blocks, and 499 Ω TADJ versus the recommended 500 Ω at 5.8 GHz (datasheet pp.3–4, 11–12, and evaluation Table 5). CLPF is open, which is permitted but changes video response/noise from the table’s 1000 pF condition; verify the intended telemetry bandwidth. The detector *simulation* issue is RF-06 below.

The antenna tees have a 100 pF series block, a 6.8 nH first feed section, a 1 µH DC feed, and an eFuse. RF-04 covers their physical bypass shortcomings. The generic 10 GHz SRF fallback for the molded 1 µH part (`devices.py:210`) is not a credible RF model for that component; no maker RF model is on disk.

**RF-01: TX drive and attenuation arithmetic.** ADL5375 datasheet p.5 characterizes 5.8 GHz output at 1 Vpp differential baseband and gives −1.36 dBm. `TX_DRIVE.md` gives full differential swings of 0.446–0.614 V over all simulated FPGA corners. With the as-laid 34.0 dB downstream gain at 5.8 GHz:

- modulator output = `−1.36 + 20log10(Vdrive)` = **−8.37 to −5.60 dBm**;
- attenuation for +20 dBm = `12.64 + 20log10(Vdrive)` = **5.63 to 8.40 dB**;
- at 13 dB attenuation, TX output = **12.63 to 15.40 dBm**.

The static `tx_drive.py` checks pin range, current, and level spacing correctly (0.457–0.521 V common mode, 0–1 V pins, at most 7.1 mA/leg), but it has no minimum differential-swing or output-power assertion. +20 dBm is still reachable because less attenuation is available; the defect is the documented setting and output estimate, not an unavoidable hardware power ceiling.

#### C2 — Baseband

##### THS4541 supplies, common mode, gain, and stability

* Supply is `5V0_A` = 5.02–5.18 V, within THS4541 p. 4's 2.7–5.4 V range. Output common mode is `3.3 × 10/(3.74+10) = 2.40175 V`; the 1 kΩ/100 nF VOCM network has 100 µs and 1.592 kHz, matching the note.
* Local differential gain is `402/200 = 2.010 V/V` (6.064 dB). HI drives IN+ and LO drives IN−, so the differential sign is correct.
* Ideal summing-junction common mode is `(Vdem/Rg + 2.40175/Rf)/(1/Rg+1/Rf)`: 2.935 V at a 3.2 V demod common mode and 3.336 V at 3.8 V. These remain below the 5 V table's guaranteed `Vs+−1.3 = 3.7 V` input-high limit. The worst 14.5 µA bias shifts this only about 1.9 mV through `200 || 402`.
* Including each demod leg's internal 25 Ω and fitted 22 Ω, the 400 Ω differential input load gives `400/(94+400) = 0.8097`; local-FDA gain times this attenuation is 1.628 V/V. The extra attenuation from adding the 22 Ω parts is 0.810 dB, close to the note's approximate 0.9 dB.
* Each ADC leg draws `2.40175/324 = 7.417 mA` DC at common mode. This is within the THS4541's ±75 mA guaranteed output-current level; quiescent and output-stage dissipation is far below the package example in §7.8.
* The 22 Ω output resistors isolate the comparator-arm capacitance. THS4541 §7.7/Figure 7-11 uses 17 Ω for a 22 pF differential load at gain 2, so the fitted value is plausible. The ADC taps are before those resistors but see a smaller effective capacitance. Stability/phase margin and the DNP alternatives were not simulated; this is a bench requirement, not a proven closed check. IO-05 covers power sequencing.

##### Window comparators and DAC thresholds

All nine comparators use 1 kΩ and 1 µF on each threshold: 1 ms, 159.155 Hz. The 5 V/12-bit DAC step is 1.2207 mV at the pin. The TLV3801's single-supply common-mode range is 1.5–3.3 V, so valid threshold codes must be constrained to that interval; a 0–5 V code is not universally valid. The sign threshold belongs near 2.40 V. OFF-state clamp current is bounded by the 1 kΩ resistor as described under A2. DAC initialization is IO-09.

##### AD9251 analog drive and clock

The netlist gives 200 Ω series and 124 Ω shunt per leg:

* ratio `124/(200+124) = 0.382716`; common mode `2.40175 × ratio = 0.91974 V`, within Table 1's 0.5–1.3 V range and near its 0.9 V optimum;
* each leg's DC load is 7.417 mA;
* ADC 2 Vpp full scale corresponds to 5.226 Vpp differential at the THS4541 outputs;
* per-leg source resistance is `200 || 124 = 76.54 Ω`. The external 1.5 pF differential capacitor alone gives 693 MHz. Including the ADC's 6 pF/pin plus the 3 pF/pin differential-equivalent capacitance gives about 231 MHz, consistent with the “about 200 MHz” description;
* VCM has 100 nF, VREF has 1 µF + 100 nF, RBIAS is 10 kΩ, and SENSE is grounded for the internal 1 V reference/2 Vpp span (Tables 1 and 8, and reference text).

The 1.8 V CMOS clock follows AD9251 Figure 54 (p. 25): C691 AC-couples CLK+, C692 bypasses CLK−, and the internal bias is 0.9 V. A 1.8 V swing ideally spans 0–1.8 V, inside Table 3's −0.3 to AVDD+0.2 V pin range and 0.2–3.6 Vpp differential range. With the internal 10 kΩ clock resistance, 100 nF is a 1 ms/159 Hz coupling network, effectively transparent at 80 MHz. The oscillator's 80 MHz rate is within the −80 grade's range.

##### ADC output mode, LVDS, and FMC compatibility

The AD9251 is **CMOS**, including interleaved CMOS DDR—not LVDS. D6A–D13A map to `ADC_D4`–`ADC_D11`, the upper eight bits; D0A–D5A and every B-port output are intentionally open, which is allowed for outputs. DCOB/ORA/ORB are also unused outputs, not floating inputs. SYNC, OEB, and PDWN are grounded.

The generated carrier constraints correctly use `LVCMOS18` on ZCU102 and `LVCMOS25` on ZC706/ZedBoard for ADC data and DCO. DRVDD = VADJ is within the ADC's 1.7–3.6 V supply range at both 1.8 and 2.5 V. SPI logic at VADJ meets the fixed 1.2 V input-high threshold without applying 3.3 V to DRVDD-limited pins. The unused DCO_N leg is held low through R101 and is constrained single-ended.

Comparator outputs are the actual LVDS interfaces. Carrier constraints use `LVDS DIFF_TERM_ADV TERM_100` for UltraScale HP banks and `LVDS_25 DIFF_TERM TRUE` for 7-series HR banks, with the matching 100 Ω termination. The comparator's swapped OUT−/OUT+ assignment preserves the intended logic at the FPGA.

The supplied gateware does not implement ADC capture/configuration. Interleaved initialization, channel order, DCO edge, and 160 MT/s pin timing must be completed as in IO-09; 48 dB from simply using eight bits is an ideal quantization estimate, not measured system SNR.

#### C3 — Clocks

The TCXO and VCXO are 3.3 V, 15 pF CMOS parts (TCXO p.1; VCXO p.3). Their direct loads and local Schmitt buffers are consistent with that rating. The MAX2871 reference amplitude is adequate, as covered in C1.

For each CDCLVD1204 input, the 3.3 V driver feeds 124 Ω, 10 nF, and 68.1 Ω to VAC_REF. Using the measured/IBIS driver resistance of about 13 Ω, the swing is

`2.64–3.30 × 68.1/(124+68.1+13) = 0.877–1.096 Vpp`.

That is inside the buffer’s 0.3–1.6 Vpp range on p.5. VAC_REF is 1.1–1.35 V (p.6), within the required input common-mode interval. The existing `clk_edge_result.json` gives 0.97–0.98 V/ns at the slow corner against the 0.75 V/ns minimum, and first-edge extrema −0.07/+2.52 V against −0.2/+2.7 V. The three unused output pairs may be left open (CDCLVD1204 pp.10–11). The used LVDS pair goes directly to FMC H4/H5; 100 Ω belongs at the carrier receiver and the generated carrier constraints enable internal termination.

REF IN has two 24.9 Ω parts for an approximately 49.8 Ω switchable termination, the protected 100 Ω comparator input, and the SN65LVDT2 receiver. REF OUT uses an SN74LVC1G17 through 33 Ω. With about 13 Ω driver resistance and a 50 Ω cable/load, its high level is about `3.3×50/(50+33+13) = 1.72 V`, consistent with the documentation’s “about 2 V into 50 Ω”; the 3.3 V label describes CMOS/open-circuit drive, not the terminated amplitude.

**RF-08: VCXO control bounds.** VCXO p.3 specifies 0.3–3.0 V control and at least 5 MΩ input resistance. DAC8551 p.4 permits a 0–VDD reference and 0–VREF output; here both are 3.3 V. The 100 Ω+10 nF control filter and TS5A3159 selection are otherwise reasonable. `carrier_loop.py` clamps codes to the safe interval, but `fastpath.v` contains no DAC/SPI control implementation. The actual driver must enforce that clamp rather than relying on the simulation.

#### C4 — Power architecture

##### 4.1 Buck frequency versus ADC, reference and RF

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

##### 4.2 Regulators at actual load: dropout, rating and noise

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

##### 4.3 Charge pump

U340 uses the maker's topology: 4.7 µF input, 1 µF flying capacitor, 4.7 µF CPOUT and 2.2 µF VOUT; R340/R341 are 105/100 kΩ. The 1.202–1.238 V feedback reference gives about −2.45 to −2.53 V ideal resistor-only output; the model's wider −2.60…−2.40 V envelope remains inside every load's supply requirement. At 84 mA it is below the 250 mA recommended output and 300 mA absolute maximum. The pump's 1.7–2.3 MHz frequency, 35 dB/2 MHz PSRR and 20 µVrms noise are in LM27761 PDF p.5 Table 5.5. CPOUT, VOUT and both flying-capacitor pins are included in the pin tables. `CMP_EN` enables the pump with `2V5`/`3V3_CMP`; N2V5 has no PG, so early conversion/LVDS results are not qualified until all rails settle.

##### 4.4 eFuse settings

For TPS259470A, `RILM(Ω)=3334/IILM(A)` (PDF p.30 Equation 5); 2.2 nF ITIMER with the p.9 Table 6.5 corners gives 1.13–3.19 ms (1.85 ms typical); 10 nF dVdt gives 0.2 V/ms (p.30 Equation 4), approximately 60 ms for a 12 V cold ramp and 20 mA into 100 µF.

| eFuse | current setting | OV/UV and behavior | verdict |
|---|---|---|---|
| U200 carrier | 2.67 kΩ → 1.249 A | 402/54.9 kΩ UVLO starts around 10 V; disabled by `JACK_GOOD` when jack has priority; true reverse blocking | pass for intended carrier input; maximum accuracy/thermal not measured |
| U350 jack | 1.33 kΩ → 2.507 A | same UVLO network, **fails declared 10 V minimum (P9)**; 402/34.8 kΩ OVLO nominal 15.1 V, AUXOFF priority | fix UVLO; OVLO/priority logic otherwise correct |
| U1301/U1351 mast feeds | 6.65 kΩ → 0.501 A each | sourced before U350; OVLO grounded; rest disabled by 100 kΩ | **P3: enabled feed can pass 20 V; share `OV_JACK`** |
| U1400 fan | 9.09 kΩ → 0.367 A | on via 100 kΩ to `3V3_D`; upstream bus is protected; Schottky at output | pass; fan start current must remain below limit or ride through ITIMER |

The 20 V laptop state is safe for U350 itself (19.45–20 V at IN versus 23 V recommended and 28 V absolute), and U350 turns off. It is not safe to assume the separate mast outputs are off after firmware has enabled them (P3). The main dVdt/ITIMER values are internally consistent; the design note's roughly 90 µs source-change hold-up is a changeover calculation, not the 60 ms cold-start ramp.

##### 4.5 Sequencing and power-good

- `CMP_EN=VADJ×10/11`: at minimum 1.71 V it is 1.555 V, above the 1.25 V TPS7A94 enable maximum, 1.2 V LM27761 high minimum and 0.9 V TPS7A20 enable maximum. It disables `2V5`, `3V3_CMP` and `N2V5` with VADJ absent.
- TPS7A20 startup is 0.75 ms typical/1.15 ms maximum; the TPS7A94s are slower and independent. This faster-then-slower ordering is precisely why P1 needs domain-local inhibit pull-ups.
- Five TPS7A94 open-drain PGs join `RAILS_PG`, pulled to `3V3_D` by 47 kΩ (within the 10–100 kΩ recommendation); rising delay is 1.1 ms typical. U400 remains disabled until this signal releases U401, and VADJ's pull-up forces disable with VADJ absent.
- PG is not proof that every rail is in range (P6): each divider may trip at 90.0–99.5% of nominal. TPS7A20 rails, bucks, charge pump and PA LDO have no direct PG in this wired-AND. Fast startup and the much later FPGA configuration make normal operation likely, but a failed PLL LDO is not detected by `RAILS_PG`.
- AXC translators disable both ports if either supply is below 100 mV and allow either supply order. THS4541 PD is driven from `3V3_CMP` through 10 kΩ to avoid live arms driving off comparators. These are correct safeguards.
- P1, P2 and P10 are the remaining ordering/domain violations. S8 must additionally include `5V0_OUT=off` and independent TPS7A94 ramp cases; it currently cannot expose P1.

**Review reconciliation:** the labeled 11 V minimum is above the worst calculated UVLO threshold; P9 is therefore minor and applies to the lower 10/10.5 V model/note, not an 11 V startup failure.

#### C5 — Interfaces

##### Translators at VADJ = 1.8/2.5 V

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

##### I2C, expanders, and EEPROM

* U1200/U1201 addresses decode to 0x20/0x21 (TCA6408A Table 8-3, p. 32). U1202 decodes to 0x22 (TCA9555 Table 2, p. 32). Their ports reset as inputs; external resistors establish safe states. Both TCA6408A supplies are actually on `3V3_D`, so its VCCP-before-VCCI recommendation is met by construction.
* TCA4307 EN is `3V3_D × 100/101 = 3.267 V`, above its 0.7 VCC threshold, and 100 kΩ holds it disabled when the module logic is off. The device explicitly provides high impedance below UVLO and when disabled (§7.3.5). READY has the required 10 kΩ pull-up; module-side SCL/SDA have 4.7 kΩ pull-ups.
* TCA9555 TERM defaults high through its internal pull-up, turning on termination; link lines are held below the FET threshold by 4.7 kΩ. P16/P17 are open but have the same default pull-ups and are not floating CMOS inputs. INT on all three expanders is an unused open-drain output and may be left open.
* U101 is 0x50 because E2 is grounded and all reviewed carrier sites ground GA0/GA1. The nonstandard-looking but intentional mapping is GA1→E0 and GA0→E1 (documented in `FMC_FACTS`). E0/E1 are not floating; WC has 10 kΩ to ground and is intentionally writable (M24C02 §§2.3–2.4 and Table 2, p. 9).
* The M24C02-W is on 3P3VAUX ahead of the buffer, so identity works while VADJ is off. Its 2.5–5.5 V supply range and 400 kHz maximum bus rate fit the application. No address conflict was found among 0x20, 0x21, 0x22, and 0x50.

##### 5.1 I/O expanders and I²C buffer

U1200/U1201 (TCA6408A) use `VCCP=VCCI=3V3_D`; U1202 (TCA9555) also uses `3V3_D`. All are inside 1.65–5.5 V recommended operation and their 6/6.5 V absolute maxima. Tying TCA6408A's two supplies together satisfies the p.31 §10.1 recommendation to ramp VCCP before VCCI; neither can lag the other. Their bus is nevertheless behind U1205, which is the right isolation for an independently supplied carrier.

U1205/TCA4307 is on `3P3VAUX` (2.3–5.5 V recommended, 7 V absolute). Its enable is pulled from `3V3_D` through 1 kΩ with 100 kΩ to ground. Below UVLO its I²C/digital pins are high impedance (PDF p.10 §7.3.5); with `3V3_D` off, the module segment disconnects. `I2C_READY` has the specified 10 kΩ pull-up. `EXP_RST_N` has 10 kΩ to `3V3_D`; unused open-drain INT outputs may be open.

HK_SCL/HK_SDA each have 4.7 kΩ to `3V3_D`, safely above the ≈967 Ω fast-mode minimum at 3.3 V/3 mA and below TCA4307's 45 kΩ upper guidance at 3.3 V. The carrier owns the EEPROM-side pull-ups. The three expanders use 0x20, 0x21 and 0x22; there is no conflict with the 0x50 identity EEPROM. The TCA9555's power-up inputs have weak pull-ups: the select address rests at 7 while its strobe is low, terminations default on, and the 4.7 kΩ link-gate networks keep links off. No expander supply or address blocker was found beyond P10 on the telemetry ADC.

##### 5.2 VADJ translators at 1.8 and 2.5 V

U400 and U405/U407/U1100/U1110/U1120/U1130/U1140/U1150 all have VCCA=VADJ and VCCB=`3V3_D`. Both are within 0.65–3.6 V recommended and 4.2 V absolute operation. VCC isolation/Ioff applies below 100 mV, and either supply can ramp first. U400's OE pull-up to VADJ is the correct power-up default.

Using the model's conservative FPGA high-level bound:

- VADJ=1.8 V: FPGA high ≥1.71−0.45=1.260 V; AXC A-side maximum VIH is 0.65×1.89=1.2285 V, leaving **31.5 mV** worst-case margin.
- VADJ=2.5 V: FPGA high ≥2.375−0.45=1.925 V; AXC's 2.3–2.7 V VIH maximum is 1.6 V, leaving **325 mV**.
- The 3.3 V B-side thresholds and local 3.3 V drivers are compatible. ADC DRVDD also follows VADJ and supports 1.7–3.6 V, so its CMOS outputs always match the carrier bank.

The 1.8 V high margin is small and should be checked against the exact carrier I/O standard and actual loading, but it is positive under the project's stated model. No supply-range blocker exists in these translators. P1 is downstream of the output translators and is not solved by their Ioff behavior.

##### 5.3 DACs, telemetry ADC and identity EEPROM

The three DAC60508Zs have valid VDD/VIO, require no supply sequence, and have adequate gain-two reference headroom as calculated in C4. Their REF pins each have 1 µF, exceeding the 150 nF recommendation.

**P10 is the interface violation:** ADS7953 +VBD must not exceed +VA; independent `3V3_D` and `3V3_A` allow +132 mV in the forbidden direction. Move +VBD to `3V3_A`. REFP is 2.438–2.512 V when `2V5` is on, inside its 2–3 V requirement; REFM is grounded. With VADJ off, `2V5`/REFP is off while the ADC remains powered, so conversions are invalid rather than damaging; software must discard them.

U101/M24C02-W is on `3P3VAUX` (3.135–3.465 V), inside its 2.5–5.5 V W-grade operating range and 6.5 V absolute maximum. It remains readable while VADJ is off. E2 is grounded, GA1/GA0 reach E0/E1 through 100 Ω, and WC has a 10 kΩ pull-down, giving the expected writable 0x50 identity device. The auxiliary-alone state leaves no other module I²C device connected because U1205 isolates HK_SCL/HK_SDA. No EEPROM power or address blocker was found.

#### C6 — Equations and values against the netlist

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

### D. The FMC side and the connectors

#### D1 — Pinout and carriers

##### D1 result

**PASS for the stated carrier revisions and voltages.** All **71 used FMC positions** (50 legs of 25 true LVDS pairs plus 21 single-ended assignments) match the VITA grid and the model. UG1182 Figure A-1 yields 400 HPC grid positions and agrees with the project's LPC transcription at every one of its 160 positions. There are no reused pads, swapped P/N functions, split P/N banks, incorrect XDC balls, or non-clock-capable REF_CLK/ADC_DCO assignments.

Direct primary-PDF comparison covers **134 used ZCU102 legs**: 71 on J5 and 63 on J4 (eight option legs are absent). UG1182 matches 132 directly; the rev-1.0 schematic resolves the guide's two clipped cells, `LA16_P=AG10` and `LA22_N=AG11`. AR68050 confirms that these constraints are **not interchangeable with ZCU102 rev D**: LA01/LA09, LA18/LA26, and J4 LA18 change assignments. The design's “rev 1.0 and later” boundary must be retained; later rev-1.1 evidence was not locally available.

| Carrier site | Required VADJ / family | LA00–16 | IN0/IN1 | TXI0–3 | TXQ0–3 | REF_CLK / ADC_DCO banks | Option and I/O-standard verdict |
|---|---|---|---|---|---|---|---|
| ZCU102 HPC0 J5 | 1.8 V, HP | 66 | 67 | 67 | 67 | 66 / 67 | All options. Inputs `LVDS` + TERM_100; TX `LVDS`; SE `LVCMOS18` |
| ZCU102 HPC1 J4 | 1.8 V, HP | 65 | 66 | 65 | 67 | 65 / 67 | LA30–33 unconnected: IN4–6 and OUT4/5 unavailable by design; axis groups each stay in one bank |
| ZC706 HPC J37 | 2.5 V, HR | 11 | 13 | 13 | 13 | 11 / 13 | All options. Inputs `LVDS_25` + DIFF_TERM; TX `LVDS_25`; SE `LVCMOS25` |
| ZC706 LPC J5 | 2.5 V, HR | 10 | 12 | 12 | 12 | 10 / 12 | All options; same standards |
| ZedBoard LPC | **2.5 V required by these constraints**, HR | 34 | 35 | 35 | 35 | 34 / 35 | All options; same standards. Do not use the 1.8 V jumper setting with this XDC: PP-02 |

The TLV3801 1.2/1.25 V common-mode and 250–450 mV differential range fit the cited HP/HR receiver ranges (E4/E14). The CDCLVD1204 LVDS output is likewise on clock-capable, correctly oriented pairs. These checks concern signal assignment and polarity, not a fresh timing/Signal-Integrity sign-off.

##### Every used pair/group and carrier ball map

Entries are **P-ball/N-ball (bank)**. “SE” means two independent single-ended uses of a nominal pair, not LVDS. The single-ended rows complete D1 signal-assignment coverage; their noninverting translators are evidenced by E11 where present.

| Signal(s) | FMC base | FMC P/N positions | Kind/direction | ZCU102 J5 | ZCU102 J4 | ZC706 J37 | ZC706 J5 | ZedBoard |
|---|---|---|---|---|---|---|---|---|
| IW1 | LA00 | G6/G7 | LVDS M2C | Y4/Y3 (66) | AE5/AF5 (65) | AF20/AG20 (11) | AE13/AF13 (10) | M19/M20 (34) |
| IW2 | LA02 | H7/H8 | LVDS M2C | V2/V1 (66) | AD2/AD1 (65) | AK17/AK18 (11) | AE12/AF12 (10) | P17/P18 (34) |
| IW3 | LA01 | D8/D9 | LVDS M2C | AB4/AC4 (66) | AJ6/AJ5 (65) | AG21/AH21 (11) | AF15/AG15 (10) | N19/N20 (34) |
| IW4 | LA03 | G9/G10 | LVDS M2C | Y2/Y1 (66) | AH1/AJ1 (65) | AH19/AJ19 (11) | AG12/AH12 (10) | N22/P22 (34) |
| QW1 | LA05 | D11/D12 | LVDS M2C | AB3/AC3 (66) | AG3/AH3 (65) | AH23/AH24 (11) | AE16/AE15 (10) | J18/K18 (34) |
| QW2 | LA08 | G12/G13 | LVDS M2C | V4/V3 (66) | AE3/AF3 (65) | AF19/AG19 (11) | AD14/AD13 (10) | J21/J22 (34) |
| QW3 | LA07 | H13/H14 | LVDS M2C | U5/U4 (66) | AD4/AE4 (65) | AJ23/AJ24 (11) | AA15/AA14 (10) | T16/T17 (34) |
| QW4 | LA09 | D14/D15 | LVDS M2C | W2/W1 (66) | AE2/AE1 (65) | AD21/AE21 (11) | AH14/AH13 (10) | R20/R21 (34) |
| SGN_I | LA04 | H10/H11 | LVDS M2C | AA2/AA1 (66) | AF2/AF1 (65) | AJ20/AK20 (11) | AJ15/AK15 (10) | M21/M22 (34) |
| IN2 | LA15 | H19/H20 | LVDS M2C | Y10/Y9 (66) | AD10/AE9 (65) | Y22/Y23 (11) | AB15/AB14 (10) | J16/J17 (34) |
| IN3 | LA16 | G18/G19 | LVDS M2C | Y12/AA12 (66) | AG10/AG9 (65) | AA24/AB24 (11) | AE18/AE17 (10) | J20/K21 (34) |
| IN0 | LA17 | D20/D21 | LVDS M2C | P11/N11 (67) | Y5/AA5 (66) | V23/W24 (13) | AB27/AC27 (12) | B19/B20 (35) |
| IN1 | LA18 | C22/C23 | LVDS M2C | N9/N8 (67) | Y8/Y7 (66) | W25/W26 (13) | AE27/AF27 (12) | D20/C20 (35) |
| TXI0 | LA22 | G24/G25 | LVDS C2M | M15/M14 (67) | AF11/AG11 (65) | V27/W28 (13) | AK27/AK28 (12) | G19/F19 (35) |
| TXI1 | LA23 | D23/D24 | LVDS C2M | L16/K16 (67) | AE12/AF12 (65) | P25/P26 (13) | AJ26/AK26 (12) | E15/D15 (35) |
| TXI2 | LA24 | H28/H29 | LVDS C2M | L12/K12 (67) | AH12/AH11 (65) | T30/U30 (13) | AF30/AG30 (12) | A18/A19 (35) |
| TXI3 | LA25 | G27/G28 | LVDS C2M | M11/L11 (67) | AE10/AF10 (65) | T29/U29 (13) | AF29/AG29 (12) | D22/C22 (35) |
| TXQ0 | LA26 | D26/D27 | LVDS C2M | L15/K15 (67) | T12/R12 (67) | R28/T28 (13) | AJ30/AK30 (12) | F18/E18 (35) |
| TXQ1 | LA27 | C26/C27 | LVDS C2M | M10/L10 (67) | U10/T10 (67) | V28/V29 (13) | AJ28/AJ29 (12) | E21/D21 (35) |
| TXQ2 | LA28 | H31/H32 | LVDS C2M | T7/T6 (67) | T13/R13 (67) | P30/R30 (13) | AD25/AE26 (12) | A16/A17 (35) |
| TXQ3 | LA29 | G30/G31 | LVDS C2M | U9/U8 (67) | W12/W11 (67) | R25/R26 (13) | AE25/AF25 (12) | C17/C18 (35) |
| REF_CLK | CLK0_M2C | H4/H5 | LVDS M2C | AA7/AA6 (66) | AE7/AF7 (65) | AE22/AF22 (11) | AG17/AG16 (10) | L18/L19 (34) |
| IN5 | LA30 | H34/H35 | LVDS M2C | V6/U6 (67) | — | P23/P24 (13) | AB29/AB30 (12) | C15/B15 (35) |
| IN4 | LA31 | G33/G34 | LVDS M2C | V8/V7 (67) | — | N29/P29 (13) | AC29/AD29 (12) | B16/B17 (35) |
| IN6 | LA32 | H37/H38 | LVDS M2C | U11/T11 (67) | — | P21/R21 (13) | Y26/Y27 (12) | A21/A22 (35) |
| OUT0/OUT1 | LA06 | C10/C11 | SE C2M/C2M | AC2/AC1 (66) | AH2/AJ2 (65) | AG22/AH22 (11) | AB12/AC12 (10) | L21/L22 (34) |
| OUT2/OUT3 | LA10 | C14/C15 | SE C2M/C2M | W5/W4 (66) | AH4/AJ4 (65) | AG24/AG25 (11) | AC14/AC13 (10) | R19/T19 (34) |
| ADC_D4/ADC_D5 | LA11 | H16/H17 | SE M2C/M2C | AB6/AB5 (66) | AE8/AF8 (65) | AD23/AE23 (11) | AJ16/AK16 (10) | N17/N18 (34) |
| ADC_D6/ADC_D7 | LA12 | G15/G16 | SE M2C/M2C | W7/W6 (66) | AD7/AD6 (65) | AF23/AF24 (11) | AD16/AD15 (10) | P20/P21 (34) |
| ADC_D8/ADC_D9 | LA13 | D17/D18 | SE M2C/M2C | AB8/AC8 (66) | AG8/AH8 (65) | AA22/AA23 (11) | AH17/AH16 (10) | L17/M17 (34) |
| ADC_D10/ADC_D11 | LA14 | C18/C19 | SE M2C/M2C | AC7/AC6 (66) | AH7/AH6 (65) | AC24/AD24 (11) | AF18/AF17 (10) | K19/K20 (34) |
| SPI_SCLK/SPI_MOSI | LA19 | H22/H23 | SE C2M/C2M | L13/K13 (67) | AA11/AA10 (66) | T24/T25 (13) | AH26/AH27 (12) | G15/G16 (35) |
| SPI_MISO/LOOP_HOLD | LA20 | G21/G22 | SE M2C/C2M | N13/M13 (67) | AB11/AB10 (66) | U25/V26 (13) | AG26/AG27 (12) | G20/G21 (35) |
| TX_ENABLE/SPI_CS_STROBE | LA21 | H25/H26 | SE C2M/C2M | P12/N12 (67) | AC12/AC11 (66) | W29/W30 (13) | AH28/AH29 (12) | E19/E20 (35) |
| ADC_DCO | CLK1_M2C | G2/G3 | SE M2C; N=R101→GND | T8/R8 (67) | P10/P9 (67) | U26/U27 (13) | AC28/AD28 (12) | D18/C19 (35) |
| OUT4/OUT5 | LA33 | G36/G37 | SE C2M/C2M | V12/V11 (67) | — | N26/N27 (13) | Y30/AA30 (12) | B21/B22 (35) |

##### D1 notes on single-ended paths

- OUT0–OUT5 use independent legs of LA06/LA10/LA33. Each reaches its SN74AXC1T45 A pin 3, then B pin 4 noninverting to the corresponding LMG1025 input; there is no differential complement to audit. Optional OUT4/5 are absent only on ZCU102 J4.
- SPI_SCLK/MOSI/CS_STROBE/LOOP_HOLD/TX_ENABLE use U400 A1/A2/A6/A7/A8 (pins 3/4/8/9/10) to B1/B2/B6/B7/B8 (pins 21/20/16/15/14), noninverting. SPI_MISO uses U405 B4→A3; ADC select uses U407 B4→A3. These are SE assignments even though both legs of an FMC pair are occupied.
- ADC_DCO_N is not an FPGA-driven complement: it is only J101.G3 through R101 to ground. Treating CLK1 as an LVDS pair in firmware would be wrong; the XDC correctly defines only single-ended `adc_dco`.

#### D2 — FMC land pattern and stencil

J101 is `Samtec_FMC_ASP-134604-01_4x40_Vertical`, **B.Cu, footprint rotation 0 degrees**; its round SMD pads carry local angle 270 degrees. Measured properties:

| Feature | Placed result | Comparison |
|---|---|---|
| Signal pads | 160; round, 0.64 x 0.64; B.Cu/B.Mask/B.Paste | Matches locally transcribed Samtec pattern |
| Row x coordinates | C 5.725; D 6.995; G 10.805; H 12.075 | Matches VITA u coordinates in local research |
| Column span | n=1 at y=59.015 to n=40 at y=9.485 | 49.530 mm nominal span, 1.27 pitch; seven positions are grid-rounded by <=0.005 |
| Locating holes | (8.900,61.440) and (11.950,7.060); 1.27 NPTH | 54.38 mm y separation and 3.05 mm x offset (54.465 mm centre distance) |
| Stencil | Every one of 160 pads: local paste margin 0.125, hence aperture diameter 0.89 | Aperture size passes; stock thickness does not always comply (MC-02) |
| PCB thickness / side | 1.60; connector on back facing carrier | Appropriate for the intended 10 mm FMC architecture, subject to direct Samtec drawing confirmation |

The exact Samtec ASP-134604-01-MKT PDF and VITA 57.1 PDF were not supplied. Thus this is a placed-pattern check against their dimensions as transcribed in `docs/research/FMC_FACTS.md` sections 4-5, not an independent page-by-page maker-drawing verification. Fully seated placement and X-ray inspection remain necessary.

#### D3 — End-launch SMAs

##### Drawing-to-board comparison

Amphenol 132322 rev D, **sheet 1 of 1**, “Recommended PCB Layout” top/bottom views and the connector side/end views are the primary reference.

| Feature | Drawing | Placed J1300/J1350 / generator | Verdict |
|---|---|---|---|
| Centre pad | 1.50 wide x 4.25 long from edge | 1.50 x 4.25, x=163.75..168.0 | Pass |
| Ground pads, top | Two, each 1.50 x 3.95, starting 0.30 from edge; centres +/-2.77 | Same, x=163.75..167.70 | Pass |
| Ground pads, bottom | Two, same size and 5.54 centre separation | Same; B.Cu/B.Mask/B.Paste present | Pass |
| Centre contact | Diameter 0.76, length 3.81 | `PIN_D/PIN_LEN` same; F.Fab same | Pass |
| Flange / body | 6.35 square; 9.52 behind datum | Same in footprint/model | Pass nominally |
| Board / slot | Board nominal 1.57; slot 1.73 | PCB 1.60; order maximum 1.70 | **Fit not guaranteed (MC-03)** |
| Launch clearance | Centre-to-ground gap 2.77 - (1.50+1.50)/2 = 1.27 | Same | Pass |
| Ground-via positions | Not specified by maker | Three per ground pad at edge offsets 0.9,2.1,3.3; 0.45/0.25 vias | Present at x=167.1,165.9,164.7 on both ground rows |
| Inner void / taper | Design-specific, not maker geometry | Six inner layers; 3.0 x 4.25 void; 0.25 taper | Placed polygons match saved eight-layer simulation |

Placed clearance polygons run from x=168 to x=163.75 and narrow at x=163.5; voids run from x=168 to 163.75 with +/-1.5 mm about each axis. Taper copper overlaps the pad by 0.05 mm and reaches 0.30 mm line width at x=163.5. Both J1300 and J1350 have identical local geometry and correct outward rotation 0 on F.Cu.

| Ref | Pad / face | Actual centre (x,y) | Size (x,y) | Net |
|---|---|---|---|---|
| J1300 | 1 / F.Cu | (165.875, 6) | (4.25, 1.5) | TX_ANT |
| J1300 | 2 / F.Cu | (165.725, 3.23) | (3.95, 1.5) | GND |
| J1300 | 2 / B.Cu | (165.725, 3.23) | (3.95, 1.5) | GND |
| J1300 | 2 / F.Cu | (165.725, 8.77) | (3.95, 1.5) | GND |
| J1300 | 2 / B.Cu | (165.725, 8.77) | (3.95, 1.5) | GND |
| J1350 | 1 / F.Cu | (165.875, 62.5) | (4.25, 1.5) | RX_ANT |
| J1350 | 2 / F.Cu | (165.725, 59.73) | (3.95, 1.5) | GND |
| J1350 | 2 / B.Cu | (165.725, 59.73) | (3.95, 1.5) | GND |
| J1350 | 2 / F.Cu | (165.725, 65.27) | (3.95, 1.5) | GND |
| J1350 | 2 / B.Cu | (165.725, 65.27) | (3.95, 1.5) | GND |

##### Simulation geometry

The saved `el8_In1toIn6_t025.log` uses the actual six-inner-layer void and 0.25 taper, and reports worst 4.9-6.0 GHz S11 -23.0765 dB. The saved NPZ named `t0.2` contains the same numerical result; its one-decimal filename is rounding, not a different 0.20 mm run. No simulation was run here. MC-07 records the default-argument and leg/slot discrepancies, so the result is evidence for the planar launch model, not proof of a worst-case physical assembly.

#### D4 — Vertical SMAs and DC jack

##### Vertical SMA footprint, orientation and access

All thirteen connectors are top-side, rotation 0, on a five-hole symmetric pattern: centre pad 1 diameter 2.6/drill 1.5; four ground pads 2 diameter 2.8/drill 1.7 at +/-2.54 mm in both axes. Rotation has no electrical effect for this symmetric land. Minimum centre spacing is **16.000 mm**. The generator's assumed tool/nut envelope is 7.5 + 4.6 = 12.1 mm, leaving 3.9 mm nominal radial margin at that pitch; the nearest non-vertical SMA/DC axis spacing is 14.259 mm versus its 13.95 mm rule.

This verifies spacing arithmetic, **not torque-wrench access**. No exact wrench model, tool head/handle envelope, cable-nut envelope, connector height or torque specification is supplied. The exact C496549 drawing is missing and TO_FETCH item 13 says the legs have not been measured. Name a wrench and perform the real-part/tool fit check before calling access verified.

| Ref | Signal net | Centre pad 1 (x,y) | Four ground pad 2 centres (x,y) |
|---|---|---|---|
| J1000 | IN0_JACK | (38, 22.5) | (35.46, 19.96); (35.46, 25.04); (40.54, 19.96); (40.54, 25.04) |
| J1010 | IN1_JACK | (54, 22.5) | (51.46, 19.96); (51.46, 25.04); (56.54, 19.96); (56.54, 25.04) |
| J1020 | IN2_JACK | (87, 63.6) | (84.46, 61.06); (84.46, 66.14); (89.54, 61.06); (89.54, 66.14) |
| J1030 | IN3_JACK | (110, 63.6) | (107.46, 61.06); (107.46, 66.14); (112.54, 61.06); (112.54, 66.14) |
| J1040 | IN4_JACK | (70, 22.5) | (67.46, 19.96); (67.46, 25.04); (72.54, 19.96); (72.54, 25.04) |
| J1050 | IN5_JACK | (86, 22.5) | (83.46, 19.96); (83.46, 25.04); (88.54, 19.96); (88.54, 25.04) |
| J1060 | IN6_JACK | (102, 22.5) | (99.46, 19.96); (99.46, 25.04); (104.54, 19.96); (104.54, 25.04) |
| J1100 | OUT0_JACK | (38, 38.5) | (35.46, 35.96); (35.46, 41.04); (40.54, 35.96); (40.54, 41.04) |
| J1110 | OUT1_JACK | (54, 38.5) | (51.46, 35.96); (51.46, 41.04); (56.54, 35.96); (56.54, 41.04) |
| J1120 | OUT2_JACK | (70, 38.5) | (67.46, 35.96); (67.46, 41.04); (72.54, 35.96); (72.54, 41.04) |
| J1130 | OUT3_JACK | (86, 38.5) | (83.46, 35.96); (83.46, 41.04); (88.54, 35.96); (88.54, 41.04) |
| J1140 | OUT4_JACK | (102, 38.5) | (99.46, 35.96); (99.46, 41.04); (104.54, 35.96); (104.54, 41.04) |
| J1150 | OUT5_JACK | (118, 38.5) | (115.46, 35.96); (115.46, 41.04); (120.54, 35.96); (120.54, 41.04) |

##### DC jack

J350 is top-side at (161.5,34.25), rotation **180 degrees**. Its local “plug enters -x” therefore becomes outward +x at the front edge. The netlist assigns pin 1/TIP to `12V_JACK`, pin 2/SLEEVE to GND and pin 3/SWITCH to NC, consistent with the intended centre-positive circuit; this is not independent confirmation of the maker's physical contact numbering (MC-04).

| Pin | Actual centre (x,y) | Pad size (x,y) | Oval drill (x,y) | Net / function |
|---:|---|---|---|---|
| 1 | (158.55, 36.6) | (1.9, 4.4) | (1, 3.5) | 12V_JACK / TIP |
| 2 | (164.45, 36.6) | (1.9, 4.4) | (1, 3.5) | GND / SLEEVE |
| 3 | (161.5, 31.9) | (4.4, 1.9) | (3.5, 1) | NC / SWITCH |

##### Right-angle reference SMAs included in connector audit 3

J650 and J670 are top-side, rotation 0, with centre pad 1 diameter 2.0/drill 1.300022 and four ground pads 2 diameter 2.2/drill 1.599996 at +/-2.55 mm. Their bodies point +x toward the front edge. The exact C496551 drawing is not supplied; `tools/sma_models.py` only gives a secondary transcription of its page 6. Their placed geometry is recorded below, but maker verification remains open.

| Ref | Signal net | Centre pad 1 (x,y) | Four ground pad 2 centres (x,y) |
|---|---|---|---|
| J650 | REFIN_JACK | (161, 20) | (158.45, 17.45); (158.45, 22.55); (163.55, 17.45); (163.55, 22.55) |
| J670 | REFOUT_JACK | (161, 48.5) | (158.45, 45.95); (158.45, 51.05); (163.55, 45.95); (163.55, 51.05) |

### E. Layout, DRC and the order package

#### E1 — DRC rules and exclusions

##### Rules against the local JLC eight-layer process data

The parent-generated `hardware/checks/drc.json` (KiCad 10.0.7, 2026-12-16 16:37:34) has **zero violations, zero unconnected items, and zero parity items**; I did not rerun DRC. The local process description in `gen/project.py` and `docs/research/JLC_8LAYER_STACK.md` gives these comparisons:

| check | configured | local process / purpose | verdict |
|---|---:|---|---|
| minimum clearance | 0.09 mm | 0.09 mm multilayer limit | Meets with no design margin; current board has no violation. |
| minimum track | 0.10 mm | 0.09 mm | Conservative; all hand-added signal runs are 0.10 mm or wider. |
| via land / drill | 0.45 / 0.25 mm | within the documented choice; 0.10 mm annular ring | Meets exactly; filled/capped order is separate and mandatory. |
| hole clearance / hole-to-hole | 0.20 / 0.25 mm | 0.20 mm documented process clearance | Hole-to-hole is 0.05 mm conservative. |
| copper to edge | 0.30 mm | manufacturing clearance; end-launch pads intentionally reach the profile | General rule is sound; `launches.json` verifies both exceptions in plotted Gerbers. |
| pad-to-pad custom rule | 0.127 mm | above the 0.09 mm process minimum | The global relaxation below RF's 0.20 mm does not go below process capability. |
| CPWG / pair-to-pour | 0.25 / 0.30 mm | impedance geometry, not merely DRC clearance | Appropriate for the field-solved geometry. |
| mask dam | DRC minimum web 0; separate `mask_dams.py` 0.10 mm | green-mask LDI capability documented locally | DRC alone would be blind; the separate check's empty report is the evidence. |
| stack | logical eight-layer names only | JLC08161H-7628, 1 oz outer / 0.5 oz inner, 0.2104/0.2000 mm dielectrics | **Not represented correctly in the release job**; see E4-1. DRC cannot catch it. |

##### What the exclusions hide

- `End-launch pad at the edge` is broader than its comment: the condition covers **any item in J1300/J1350**, not only the centre signal pad. The current launch geometry passes the independent Gerber check, so no present edge fault was found. Narrow the exception to the intended signal pads on the next rule cleanup.
- `missing_courtyard`, footprint/library mismatches, `track_not_centered_on_via`, silk overlap/copper/edge, text height/thickness and footprint attribute checks are ignored. `thin_joins.py`, release footprint checks, parity and `silk_marks.py` cover parts of those blind spots, not all of them. In particular, they do not make stale silk PNGs valid evidence of readability.
- `tools/drc.py` fails on errors and unconnected items, not warnings. The current report has no warnings, so this is a gate robustness issue rather than a concealed present violation.
- DRC does not inspect paste, BOM/CPL content, physical stack-up selection, via-fill order, fiducial camera visibility, termination, or analog return quality. The DNP paste and wrong job stack are therefore real faults despite the clean report.

No additional present copper short or unconnected net was found beyond those scopes.

#### E2 — Latency nets, one by one

##### Signal-integrity findings

- **TX joined-node model is stale.** Actual longest paths are 74.5–81.0 mm with two path vias (five vias over each full branched net), 0.30 mm inner copper at 35.1 Ω. `sim/tx_line.py` evaluates only 14–30 mm; `pin_distance.LINES` exempts the nodes and still says 20–33 mm. Running its existing response at the actual lengths gives 17.8–18.0% overshoot at the pin and 15.5–16.2% after the modulator's 750 MHz response, with about 2.06 ns settling. This does not violate a stated numerical interface limit, so it is a minor verified model/coverage defect, not a claimed dead board. A complete check must include the four distributed RN branches and all five vias.
- **OUT0–OUT5 are not transmission-line terminated.** Their only DC loads are 10 kΩ pull-downs and AXC inputs. Using the existing 40 Ω FPGA model and solved 59.7 Ω inner / 79.9 Ω outer single-line impedances, an ideal high-Z far end sees first-incident overshoot of about 20%/33%. At VADJ=2.625 V, the corresponding ideal first undershoot is about −0.52/−0.87 V. The AXC sheet permits negative input excursions when clamp current is observed; the 40 Ω source bounds the outer-case excess below −0.5 V to roughly 9 mA, below its 50 mA rating. Actual carrier IBIS, loss, mixed-layer propagation and threshold recrossing were not available, so this is a margin gap requiring simulation/measurement, not a damage claim.
- **Checked terminations.** ADL5380's 25 Ω per leg plus R22 gives 47 Ω source back-match per leg into the 100 Ω demodulator pairs, with 400 Ω far load. THS outputs use 22 Ω isolation into high-Z comparator fan-out. Every comparator LVDS input at every carrier site explicitly enables 100 Ω on-chip termination; transmit pairs intentionally omit far termination to preserve swing. The input jack termination and output R2/cable consequences are covered by their circuit rules and are not silently called source matches. Where the sources give no guaranteed small-signal output resistance (THS, TLV LVDS and AXC), the table says low-Z/current-mode instead of inventing an impedance; those nets are not labelled matched.

The composite longest-path result is **receive 901 ps + transmit 925 ps = 1.83 ns**. That number alone does not establish signal integrity. The following 121 rows account for every net in the snapshot's `fastpath_lengths` groups. “All track copper” includes branches, so it can exceed the longest pin-to-pin path.

| group | net | path mm / vias / ps | all track copper, layer:mm(width mm) | pads, including branches | driver / termination class |
|---|---|---:|---|---|---|
| demodulator's pins to their 22 ohm | `DEM_QLO_S` | 1.3 / 0 / 8 | F:1.3(0.15) | R878.1,U850.15 | D0: ADL5380 25 Ω/leg to its R22; no branch |
| demodulator's pins to their 22 ohm | `DEM_QHI_S` | 1.3 / 0 / 8 | F:1.3(0.15) | R877.1,U850.16 | D0: ADL5380 25 Ω/leg to its R22; no branch |
| demodulator's pins to their 22 ohm | `DEM_ILO_S` | 1.3 / 0 / 8 | F:1.3(0.15) | R868.1,U850.4 | D0: ADL5380 25 Ω/leg to its R22; no branch |
| demodulator's pins to their 22 ohm | `DEM_IHI_S` | 1.3 / 0 / 8 | F:1.3(0.15) | R867.1,U850.3 | D0: ADL5380 25 Ω/leg to its R22; no branch |
| demodulator to baseband amplifiers | `DEM_IHI` | 97.8 / 2 / 712 | F:2.2(0.15); In2:96.2(0.12) | C862.1,R861.1,R867.2 | D1: 47 Ω/leg back-match to R200; DNP differential C; far load 400 Ω diff |
| demodulator to baseband amplifiers | `DEM_ILO` | 97.8 / 2 / 712 | F:2.2(0.15); In2:96.2(0.12) | C862.2,R860.1,R868.2 | D1: 47 Ω/leg back-match to R200; DNP differential C; far load 400 Ω diff |
| demodulator to baseband amplifiers | `DEM_QHI` | 94.9 / 2 / 692 | F:2.2(0.15); In2:93.4(0.12) | C872.1,R871.1,R877.2 | D1: 47 Ω/leg back-match to R200; DNP differential C; far load 400 Ω diff |
| demodulator to baseband amplifiers | `DEM_QLO` | 94.9 / 2 / 692 | F:2.2(0.15); In2:93.4(0.12) | C872.2,R870.1,R878.2 | D1: 47 Ω/leg back-match to R200; DNP differential C; far load 400 Ω diff |
| demodulator to baseband amplifiers | `Q_INN` | 5.2 / 2 / 52 | F:4.3(0.1/0.15); In5:1.3(0.1) | C870.1,R870.2,R872.1,U870.6 | D2: after R200 into THS summing node/R402; DNP Cf; high-Z, no line termination |
| demodulator to baseband amplifiers | `I_INN` | 5.2 / 2 / 52 | F:4.3(0.1/0.15); In5:1.3(0.1) | C860.1,R860.2,R862.1,U860.6 | D2: after R200 into THS summing node/R402; DNP Cf; high-Z, no line termination |
| demodulator to baseband amplifiers | `Q_INP` | 4.2 / 0 / 26 | F:4.5(0.1/0.15) | C871.1,R871.2,R873.1,U870.4 | D2: after R200 into THS summing node/R402; DNP Cf; high-Z, no line termination |
| demodulator to baseband amplifiers | `I_INP` | 4.2 / 0 / 26 | F:4.5(0.1/0.15) | C861.1,R861.2,R863.1,U860.4 | D2: after R200 into THS summing node/R402; DNP Cf; high-Z, no line termination |
| baseband amplifiers to their output resistors | `Q_AMPP` | 1.6 / 0 / 10 | F:6.8(0.1/0.15) | C870.2,R635.1,R872.2,R875.1,R955.1,U870.9 | A0: THS low-Z; R22, R402, ADC divider and DNP Cf branches (Q also 10 kΩ loop tap) |
| baseband amplifiers to their output resistors | `Q_AMPN` | 1.6 / 0 / 10 | F:6.4(0.1/0.15); In2:0.6(0.1) | C871.2,R636.1,R873.2,R876.1,R957.1,U870.1 | A0: THS low-Z; R22, R402, ADC divider and DNP Cf branches (Q also 10 kΩ loop tap) |
| baseband amplifiers to their output resistors | `I_AMPP` | 1.6 / 0 / 10 | F:5.5(0.1/0.15) | C860.2,R862.2,R865.1,R951.1,U860.9 | A0: THS low-Z; R22, R402, ADC divider and DNP Cf branches (Q also 10 kΩ loop tap) |
| baseband amplifiers to their output resistors | `I_AMPN` | 1.6 / 0 / 10 | F:5.2(0.1/0.15) | C861.2,R863.2,R866.1,R953.1,U860.1 | A0: THS low-Z; R22, R402, ADC divider and DNP Cf branches (Q also 10 kΩ loop tap) |
| output resistors to the comparators | `I_OUTP` | 8.1 / 0 / 49 | F:12.8(0.15) | R865.2,U902.4,U903.4,U908.4 | A1: THS +22 Ω isolation into high-Z comparator fan-out; no far termination |
| output resistors to the comparators | `Q_OUTP` | 5.0 / 0 / 30 | F:8.7(0.15) | R875.2,U906.4,U907.4 | A1: THS +22 Ω isolation into high-Z comparator fan-out; no far termination |
| output resistors to the comparators | `Q_OUTN` | 5.0 / 0 / 30 | F:8.7(0.15) | R876.2,U904.4,U905.4 | A1: THS +22 Ω isolation into high-Z comparator fan-out; no far termination |
| output resistors to the comparators | `I_OUTN` | 5.0 / 0 / 30 | F:8.7(0.15) | R866.2,U900.4,U901.4 | A1: THS +22 Ω isolation into high-Z comparator fan-out; no far termination |
| window comparators to the FMC (LVDS) | `QW3_P` | 18.3 / 1 / 122 | B:4.7(0.1); F:13.7(0.15) | J101.H13,U906.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `QW3_N` | 18.3 / 1 / 122 | B:4.7(0.1); F:13.7(0.15) | J101.H14,U906.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `IW2_P` | 18.3 / 1 / 122 | B:4.6(0.1); F:13.7(0.15) | J101.H07,U901.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `IW2_N` | 18.3 / 1 / 122 | B:4.6(0.1); F:13.7(0.15) | J101.H08,U901.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `IW1_P` | 17.2 / 1 / 115 | B:3.3(0.15); F:14.4(0.15) | J101.G06,U900.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `IW1_N` | 17.2 / 1 / 115 | B:3.3(0.15); F:14.4(0.15) | J101.G07,U900.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `QW2_N` | 16.0 / 1 / 108 | B:3.3(0.15); F:12.9(0.15) | J101.G13,U905.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `QW2_P` | 15.7 / 1 / 106 | B:3.3(0.15); F:12.9(0.15) | J101.G12,U905.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `IW4_P` | 15.2 / 1 / 103 | B:3.3(0.15); F:12.2(0.15) | J101.G09,U903.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `QW4_P` | 15.2 / 1 / 103 | B:1.9(0.15); F:13.6(0.15) | J101.D14,U907.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `QW4_N` | 15.2 / 1 / 103 | B:1.9(0.15); F:13.6(0.15) | J101.D15,U907.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `IW4_N` | 14.9 / 1 / 101 | B:3.3(0.15); F:12.2(0.15) | J101.G10,U903.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `IW3_P` | 13.4 / 1 / 92 | B:2.7(0.15); F:11.3(0.15) | J101.D08,U902.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `IW3_N` | 13.4 / 1 / 92 | B:2.7(0.15); F:11.3(0.15) | J101.D09,U902.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `QW1_P` | 12.6 / 1 / 87 | B:2.7(0.15); F:10.5(0.15) | J101.D11,U904.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `QW1_N` | 12.6 / 1 / 87 | B:2.7(0.15); F:10.5(0.15) | J101.D12,U904.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `SGN_I_P` | 11.4 / 1 / 79 | B:2.3(0.1); F:9.1(0.15) | J101.H10,U908.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| window comparators to the FMC (LVDS) | `SGN_I_N` | 11.4 / 1 / 79 | B:2.3(0.1); F:9.1(0.15) | J101.H11,U908.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input jacks to their comparators | `IN1_JACK` | 23.2 / 1 / 151 | B:2.7(0.3); F:20.5(0.3) | J1010.1,R1010.1 | J0: external 50 Ω source to R24.9; switchable 50 Ω/AC termination follows |
| input jacks to their comparators | `IN2_TAP` | 12.7 / 0 / 78 | F:12.7(0.3) | R1020.2,R1021.1,R1022.1 | J1: two R24.9 plus R100 branches; midpoint feed, not a 50 Ω far termination |
| input jacks to their comparators | `IN6_TAP` | 12.1 / 0 / 74 | F:12.1(0.3) | R1060.2,R1061.1,R1062.1 | J1: two R24.9 plus R100 branches; midpoint feed, not a 50 Ω far termination |
| input jacks to their comparators | `IN0_JACK` | 10.2 / 1 / 72 | B:3.4(0.3); F:6.8(0.3) | J1000.1,R1000.1 | J0: external 50 Ω source to R24.9; switchable 50 Ω/AC termination follows |
| input jacks to their comparators | `IN5_TAP` | 10.1 / 0 / 61 | F:10.1(0.3) | R1050.2,R1051.1,R1052.1 | J1: two R24.9 plus R100 branches; midpoint feed, not a 50 Ω far termination |
| input jacks to their comparators | `IN4_TAP` | 10.1 / 0 / 61 | F:10.1(0.3) | R1040.2,R1041.1,R1042.1 | J1: two R24.9 plus R100 branches; midpoint feed, not a 50 Ω far termination |
| input jacks to their comparators | `IN3_TAP` | 9.6 / 0 / 58 | F:9.6(0.3) | R1030.2,R1031.1,R1032.1 | J1: two R24.9 plus R100 branches; midpoint feed, not a 50 Ω far termination |
| input jacks to their comparators | `IN3_JACK` | 7.0 / 0 / 43 | F:7.0(0.3) | J1030.1,R1030.1 | J0: external 50 Ω source to R24.9; switchable 50 Ω/AC termination follows |
| input jacks to their comparators | `IN2_JACK` | 7.0 / 0 / 43 | F:7.0(0.3) | J1020.1,R1020.1 | J0: external 50 Ω source to R24.9; switchable 50 Ω/AC termination follows |
| input jacks to their comparators | `IN0_IN` | 4.7 / 1 / 39 | B:1.5(0.1); F:5.6(0.1) | D1000.3,R1002.2,U1000.4 | J2: R100 into high-Z TLV input/BAV99; no far 50 Ω termination |
| input jacks to their comparators | `IN1_IN` | 4.6 / 1 / 38 | B:1.5(0.1); F:5.5(0.1) | D1010.3,R1012.2,U1010.4 | J2: R100 into high-Z TLV input/BAV99; no far 50 Ω termination |
| input jacks to their comparators | `IN6_IN` | 5.8 / 0 / 36 | F:6.1(0.1/0.15) | D1060.3,R1062.2,U1060.4 | J2: R100 into high-Z TLV input/BAV99; no far 50 Ω termination |
| input jacks to their comparators | `IN5_IN` | 5.8 / 0 / 36 | F:6.1(0.1/0.15) | D1050.3,R1052.2,U1050.4 | J2: R100 into high-Z TLV input/BAV99; no far 50 Ω termination |
| input jacks to their comparators | `IN4_IN` | 5.2 / 0 / 32 | F:5.5(0.1/0.15) | D1040.3,R1042.2,U1040.4 | J2: R100 into high-Z TLV input/BAV99; no far 50 Ω termination |
| input jacks to their comparators | `IN3_IN` | 4.8 / 0 / 29 | F:5.1(0.1/0.15) | D1030.3,R1032.2,U1030.4 | J2: R100 into high-Z TLV input/BAV99; no far 50 Ω termination |
| input jacks to their comparators | `IN6_JACK` | 4.3 / 0 / 26 | F:4.3(0.3) | J1060.1,R1060.1 | J0: external 50 Ω source to R24.9; switchable 50 Ω/AC termination follows |
| input jacks to their comparators | `IN5_JACK` | 4.3 / 0 / 26 | F:4.3(0.3) | J1050.1,R1050.1 | J0: external 50 Ω source to R24.9; switchable 50 Ω/AC termination follows |
| input jacks to their comparators | `IN4_JACK` | 4.3 / 0 / 26 | F:4.3(0.3) | J1040.1,R1040.1 | J0: external 50 Ω source to R24.9; switchable 50 Ω/AC termination follows |
| input jacks to their comparators | `IN2_IN` | 3.9 / 0 / 24 | F:3.9(0.1) | D1020.3,R1022.2,U1020.4 | J2: R100 into high-Z TLV input/BAV99; no far 50 Ω termination |
| input jacks to their comparators | `IN1_TAP` | 1.9 / 0 / 12 | B:1.9(0.3) | R1010.2,R1011.1,R1012.1 | J1: two R24.9 plus R100 branches; midpoint feed, not a 50 Ω far termination |
| input jacks to their comparators | `IN0_TAP` | 1.9 / 0 / 12 | B:1.9(0.3) | R1000.2,R1001.1,R1002.1 | J1: two R24.9 plus R100 branches; midpoint feed, not a 50 Ω far termination |
| input comparators to the FMC (LVDS) | `IN3_N` | 112.9 / 2 / 820 | F:2.3(0.1/0.15); In2:111.9(0.12) | J101.G19,R1038.1,U1030.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN3_P` | 112.9 / 2 / 820 | F:1.2(0.15); In2:111.9(0.12) | J101.G18,U1030.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN6_P` | 94.6 / 2 / 690 | F:1.2(0.15); In2:93.6(0.12) | J101.H37,U1060.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN6_N` | 94.6 / 2 / 690 | F:2.3(0.1/0.15); In2:93.6(0.12) | J101.H38,R1068.1,U1060.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN2_N` | 81.3 / 2 / 596 | F:2.3(0.1/0.15); In2:80.3(0.12) | J101.H20,R1028.1,U1020.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN2_P` | 81.3 / 2 / 596 | F:1.2(0.15); In2:80.3(0.12) | J101.H19,U1020.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN5_N` | 75.4 / 2 / 554 | F:2.3(0.1/0.15); In5:74.4(0.12) | J101.H35,R1058.1,U1050.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN5_P` | 75.4 / 2 / 554 | F:1.2(0.15); In5:74.4(0.12) | J101.H34,U1050.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN4_N` | 61.2 / 2 / 453 | F:2.3(0.1/0.15); In2:60.2(0.12) | J101.G34,R1048.1,U1040.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN4_P` | 61.1 / 2 / 453 | F:1.2(0.15); In2:60.2(0.12) | J101.G33,U1040.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN1_P` | 20.1 / 1 / 133 | B:2.9(0.1); F:17.8(0.15) | J101.C22,U1010.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN1_N` | 20.1 / 1 / 133 | B:2.9(0.1); F:18.9(0.1/0.15) | J101.C23,R1018.1,U1010.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN0_P` | 18.3 / 1 / 121 | B:1.9(0.15); F:16.7(0.15) | J101.D20,U1000.1 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| input comparators to the FMC (LVDS) | `IN0_N` | 18.3 / 1 / 121 | B:1.9(0.15); F:17.8(0.1/0.15) | J101.D21,R1008.1,U1000.8 | L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module |
| FMC to the output drivers | `OUT5` | 112.6 / 5 / 809 | B:41.3(0.1); F:0.7(0.1); In2:72.6(0.1) | J101.G37,R1150.1,U1150.3 | O0: FPGA CMOS (40 Ω model); 10 kΩ pull-down + AXC input; no series/far termination |
| FMC to the output drivers | `OUT4` | 99.1 / 4 / 684 | B:1.2(0.1/0.15); F:59.1(0.1); In2:19.6(0.1); In5:20.4(0.1) | J101.G36,R1140.1,U1140.3 | O0: FPGA CMOS (40 Ω model); 10 kΩ pull-down + AXC input; no series/far termination |
| FMC to the output drivers | `OUT3` | 83.0 / 2 / 609 | B:1.4(0.15); In2:83.0(0.1) | J101.C15,R1130.1,U1130.3 | O0: FPGA CMOS (40 Ω model); 10 kΩ pull-down + AXC input; no series/far termination |
| FMC to the output drivers | `OUT2` | 65.9 / 2 / 487 | B:1.4(0.15); In2:65.9(0.1) | J101.C14,R1120.1,U1120.3 | O0: FPGA CMOS (40 Ω model); 10 kΩ pull-down + AXC input; no series/far termination |
| FMC to the output drivers | `OUT1` | 49.2 / 3 / 372 | B:0.7(0.15); F:6.9(0.1); In2:19.7(0.1); In5:22.5(0.1) | J101.C11,R1110.1,U1110.3 | O0: FPGA CMOS (40 Ω model); 10 kΩ pull-down + AXC input; no series/far termination |
| FMC to the output drivers | `OUT0` | 34.5 / 2 / 262 | B:2.6(0.1/0.15); F:2.3(0.1); In5:32.2(0.1) | J101.C10,R1100.1,U1100.3 | O0: FPGA CMOS (40 Ω model); 10 kΩ pull-down + AXC input; no series/far termination |
| FMC to the output drivers | `OUT0_3V3` | 4.1 / 2 / 47 | F:2.5(0.1); In5:2.7(0.1) | R1101.1,U1100.4,U1101.1 | O1: AXC CMOS; 10 kΩ + LMG input; short, unterminated |
| FMC to the output drivers | `OUT1_3V3` | 2.6 / 2 / 36 | B:1.8(0.1/0.15); F:1.0(0.1) | R1111.1,U1110.4,U1111.1 | O1: AXC CMOS; 10 kΩ + LMG input; short, unterminated |
| FMC to the output drivers | `OUT3_3V3` | 1.8 / 2 / 32 | B:0.5(0.1); F:1.3(0.1); In5:1.0(0.1) | R1131.1,U1130.4,U1131.1 | O1: AXC CMOS; 10 kΩ + LMG input; short, unterminated |
| FMC to the output drivers | `OUT2_3V3` | 1.8 / 2 / 32 | B:0.5(0.1); F:1.3(0.1); In5:1.0(0.1) | R1121.1,U1120.4,U1121.1 | O1: AXC CMOS; 10 kΩ + LMG input; short, unterminated |
| FMC to the output drivers | `OUT4_3V3` | 2.3 / 0 / 14 | B:0.8(0.1); F:2.5(0.1/0.15) | R1141.1,U1140.4,U1141.1 | O1: AXC CMOS; 10 kΩ + LMG input; short, unterminated |
| FMC to the output drivers | `OUT5_3V3` | 2.3 / 0 / 14 | B:0.8(0.1); F:2.3(0.1) | R1151.1,U1150.4,U1151.1 | O1: AXC CMOS; 10 kΩ + LMG input; short, unterminated |
| FMC to the output drivers | `OUT0_DRV` | 1.6 / 0 / 9 | F:4.7(0.1/0.25) | R1102.1,U1101.4,U1101.5 | O2: LMG low-Z into its R2; short |
| FMC to the output drivers | `OUT3_DRV` | 1.6 / 0 / 9 | F:2.3(0.1/0.25) | R1132.1,U1131.4,U1131.5 | O2: LMG low-Z into its R2; short |
| FMC to the output drivers | `OUT2_DRV` | 1.6 / 0 / 9 | F:2.3(0.1/0.25) | R1122.1,U1121.4,U1121.5 | O2: LMG low-Z into its R2; short |
| FMC to the output drivers | `OUT1_DRV` | 1.6 / 0 / 9 | F:2.3(0.1/0.25) | R1112.1,U1111.4,U1111.5 | O2: LMG low-Z into its R2; short |
| FMC to the output drivers | `OUT5_DRV` | 0.6 / 0 / 4 | F:5.5(0.1/0.15/0.25) | R1152.1,U1151.4,U1151.5 | O2: LMG low-Z into its R2; short |
| FMC to the output drivers | `OUT4_DRV` | 0.6 / 0 / 4 | F:9.3(0.1/0.15/0.25) | R1142.1,U1141.4,U1141.5 | O2: LMG low-Z into its R2; short |
| output drivers to the jacks | `OUT4_JACK` | 8.1 / 0 / 50 | F:8.1(0.3) | J1140.1,R1142.2 | O3: LMG +2 Ω (not source matched) to SMA/external 50 Ω system |
| output drivers to the jacks | `OUT3_JACK` | 7.5 / 0 / 46 | F:7.5(0.3) | J1130.1,R1132.2 | O3: LMG +2 Ω (not source matched) to SMA/external 50 Ω system |
| output drivers to the jacks | `OUT2_JACK` | 7.5 / 0 / 46 | F:7.5(0.3) | J1120.1,R1122.2 | O3: LMG +2 Ω (not source matched) to SMA/external 50 Ω system |
| output drivers to the jacks | `OUT1_JACK` | 6.4 / 0 / 39 | F:6.4(0.3) | J1110.1,R1112.2 | O3: LMG +2 Ω (not source matched) to SMA/external 50 Ω system |
| output drivers to the jacks | `OUT0_JACK` | 5.9 / 0 / 36 | F:5.9(0.3) | J1100.1,R1102.2 | O3: LMG +2 Ω (not source matched) to SMA/external 50 Ω system |
| output drivers to the jacks | `OUT5_JACK` | 4.8 / 0 / 29 | F:4.8(0.3) | J1150.1,R1152.2 | O3: LMG +2 Ω (not source matched) to SMA/external 50 Ω system |
| FMC transmit pairs into the drive network | `TXQ1_N` | 61.8 / 0 / 377 | B:61.8(0.1/0.15) | J101.C27,RN721.2 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXQ1_P` | 61.8 / 0 / 377 | B:61.8(0.1/0.15) | J101.C26,RN721.1 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXI1_N` | 60.3 / 0 / 368 | B:60.3(0.1/0.15) | J101.D24,RN701.2 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXI1_P` | 60.3 / 0 / 368 | B:60.3(0.1/0.15) | J101.D23,RN701.1 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXQ0_P` | 59.1 / 0 / 361 | B:59.1(0.1/0.15) | J101.D26,RN721.3 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXQ0_N` | 59.1 / 0 / 361 | B:59.1(0.1/0.15) | J101.D27,RN721.4 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXI0_N` | 56.2 / 0 / 343 | B:56.2(0.1/0.15) | J101.G25,RN701.4 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXI0_P` | 56.2 / 0 / 343 | B:56.2(0.1/0.15) | J101.G24,RN701.3 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXI3_N` | 55.1 / 0 / 336 | B:55.1(0.1/0.15) | J101.G28,RN700.2 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXI3_P` | 55.1 / 0 / 336 | B:55.1(0.1/0.15) | J101.G27,RN700.1 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXQ3_N` | 54.6 / 0 / 333 | B:54.6(0.1/0.15) | J101.G31,RN720.2 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXQ3_P` | 54.6 / 0 / 333 | B:54.6(0.1/0.15) | J101.G30,RN720.1 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXI2_N` | 53.7 / 0 / 328 | B:53.7(0.15) | J101.H29,RN700.4 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXI2_P` | 53.7 / 0 / 328 | B:53.7(0.15) | J101.H28,RN700.3 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXQ2_P` | 53.2 / 0 / 325 | B:53.2(0.15) | J101.H31,RN720.3 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| FMC transmit pairs into the drive network | `TXQ2_N` | 53.2 / 0 / 325 | B:53.2(0.15) | J101.H32,RN720.4 | T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design |
| drive network into the modulator | `TXI_JP` | 81.0 / 2 / 593 | B:10.8(0.15); In2:78.3(0.3) | R708.1,RN700.6,RN700.8,RN701.6,RN701.8 | T1: four RN68.1 branches to R174; 0.30 mm inner 35.1 Ω line; distributed, not a lumped node |
| drive network into the modulator | `TXI_JN` | 80.5 / 2 / 589 | B:8.2(0.15); In2:78.4(0.3) | R710.1,RN700.5,RN700.7,RN701.5,RN701.7 | T1: four RN68.1 branches to R174; 0.30 mm inner 35.1 Ω line; distributed, not a lumped node |
| drive network into the modulator | `TXQ_JP` | 75.9 / 2 / 558 | B:3.0(0.15); In5:75.2(0.3) | R728.1,RN720.6,RN720.8,RN721.6,RN721.8 | T1: four RN68.1 branches to R174; 0.30 mm inner 35.1 Ω line; distributed, not a lumped node |
| drive network into the modulator | `TXQ_JN` | 74.5 / 2 / 548 | B:5.6(0.15); In5:73.1(0.3) | R730.1,RN720.5,RN720.7,RN721.5,RN721.7 | T1: four RN68.1 branches to R174; 0.30 mm inner 35.1 Ω line; distributed, not a lumped node |
| drive network into the modulator | `BBQN` | 0.8 / 0 / 5 | B:2.5(0.1); F:3.4(0.1); In2:6.1(0.1) | R730.2,R731.1,R733.2,U740.9 | T2: R174 into ADL5375 +124 Ω||909 Ω and pin capacitance; very short |
| drive network into the modulator | `BBIN` | 0.8 / 0 / 5 | F:3.3(0.1/0.15) | R710.2,R711.1,R713.2,U740.22 | T2: R174 into ADL5375 +124 Ω||909 Ω and pin capacitance; very short |
| drive network into the modulator | `BBIP` | 0.7 / 0 / 4 | F:2.9(0.1/0.15) | R708.2,R709.1,R712.2,U740.21 | T2: R174 into ADL5375 +124 Ω||909 Ω and pin capacitance; very short |
| drive network into the modulator | `BBQP` | 0.7 / 0 / 4 | B:1.6(0.1); F:1.5(0.1/0.15) | R728.2,R729.1,R732.2,U740.10 | T2: R174 into ADL5375 +124 Ω||909 Ω and pin capacitance; very short |

#### E3 — Functional placement

| function / sensitive node | measured placement and neighbours | disposition |
|---|---|---|
| Bucks U320/U330 | (144,28) and (144,42), far from the baseband amplifiers at x=27.9 and ADC at x=56; near their high-current loads. The sensitive-net scan found **no actual `SW_3V8` or `SW_5V5` switch-node copper within 0.5 mm**. | Functional power placement is reasonable. `3V8_SW` is the filtered output bus, not the high-dv/dt switch node; it must not be confused with `SW_3V8`. |
| Charge pump U340 | (30.4,18.2), with the input comparators rather than the demodulator. CP_NEG is 4.39 mm; its named neighbours are its own negative rail and static MAST logic. | Appropriate noise segregation. |
| 80 MHz ADC clock | Y690 (49.8,53.45) to U910 (56,50.3): 6.72 mm centre spacing. The only close signal relationships found are ADC_OSC/ADC_CLKP/ADC_CLKN themselves and 1V8_ADC. | Short, functionally grouped clock route; no unrelated logic aggressor found within the 0.5 mm scan. |
| 25 MHz references and carrier clock | Y600 (54,14.5), Y610 (130.8,46.8), U640 (20.4,64.4). VCXO sits beside U500. The carrier clock remains a short back-side pair. | Placement is functional. CLK0_LINE also has 3.83 mm beside OUT1 at 0.10 mm; the solved outer coupling is about 0.126 pF. A lumped 45 Ω estimate gives roughly 19 mV at a 1 ns aggressor edge or 64 mV at 0.3 ns (about 64 ps at a 1 V/ns clock edge), so a future multi-line check is useful but no failure is asserted. |
| VCXO control | VCXO_VC has no continuous logic aggressor in the close list; MAST_RX_EN is static and TEL is slow. VC_SW mainly sees 3V3_A and the reference/DC control nets. | Acceptable for the default DAC loop. |
| MAX2871 filters | CP_RX/CP_TX are 16.87/26.85 mm, LF_RX/LF_TX 0.98 mm and TUNE_RX/TUNE_TX 3.06/3.00 mm. Neighbours are the synthesizers' own quiet nodes/rails and supplies. Current `sim/loop_filter_pickup_result.json` has `over: []`. | Passes the 0.5° logic-edge gate. The larger edge values attached to quiet neighbours in the JSON are hypothetical if those nodes carried 3.3 V logic; the gate correctly does not classify them as logic. |
| Optional analog integrator | INT_SUM is 136.48 mm. CS_VCXO_N shares 6.02 mm on In2 at 0.10 mm: 0.178 pF, 0.59 pC at 3.3 V, or about 5.9 µV on 100 nF. The default DAC configuration isolates this node from the VCXO control. | Small and optional-path only; `loop_filter_pickup.py` does not evaluate this node, so the number was derived here rather than borrowed from its pass. |
| Accurate analog return paths | Each ADC input leg has 1.82–2.23 mm of `3V8_SW` output bus on facing In4/In5, with no intervening ground plane. This is the documented quiet-line/supply-sharing compromise, not direct switch-node injection. | A conservative lumped 30 mV, 2 MHz estimate with 76 Ω load and about 0.06 pF is microvolt-scale. No new blocker; the broader quiet-line return issue remains a limitation, not proof of ideal grounding. |

No courtyard or functional-placement defect was found in the hand-repaired area. `pin_distance.json` has an empty `over` list, but its joined-node exemption is not accepted as waveform evidence (E2-1).

#### E4 — Order package

##### Release artifact audit

| artifact | measured result | verdict / required action |
|---|---|---|
| Gerber ZIP | 18 files; CRC passes; eight copper, two paste, two mask, two silk, profile, PTH/NPTH and job | File set complete. |
| Profile | Rectangle exactly 168.0 × 68.5 mm with a 0.10 mm aperture | Correct. Job's 168.1 × 68.6 mm is the stroke envelope, not another outline. |
| Physical job stack | Eight layers and 1.6 mm total, but every copper layer is 0.035 mm and every dielectric 0.1857 mm | **Wrong physical allocation.** Required is outer 0.035, inner 0.0152 mm and the 0.2104/0.2000 mm JLC sequence. Correct before relying on the package. |
| PTH drill | 0.25 mm: 2,973; 1.0: 4; 1.3: 2; 1.5: 13; 1.6: 8; 1.7: 52; 2.7: 7. Total 3,059 | The 2,973 via holes reconcile exactly with the board. Tool list and EOF valid. |
| NPTH drill | Two 1.27 mm holes | Present and separate. |
| Paste | 1,850 top and 1,068 bottom flashes | **All 14 mandatory-DNP pads are flashed** (two per ref). Remove DNP paste and regenerate. |
| BOM | 137 lines, 824 refs; no duplicates; no DNP ref; no fitted ref without a local LCSC selection | Structurally consistent with 831 model parts less seven DNP. Independent catalogue result was unavailable. |
| Native placement | 824 rows: 416 top, 408 bottom; zero coordinate, footprint, side or native-rotation mismatches; no DNP rows | Native data is correct. Bottom convention verifies as `top-bottom`; no known viewer-half-turn conflict. |
| Full JLC CPL and checks | `CostasLink-FMC_revB_cpl.csv`, `CODE_CHECK.txt`, `FOOTPRINT_CHECK.txt`, `PLACEMENT_CHECKS.txt` were not present at the review cutoff | **Not verified.** There are 43 native footprint/code pairs for which `jlc_rotation.checked()` is false; these still need predicted or human-preview confirmation. Do not infer a pass from native export. |
| Archived silk PNGs | `docs/images/silk_top.png` and `silk_bottom.png` show rev A, old dates and old DET/TRIG labels | Stale; not evidence for rev B. Use actual release Gerbers and a fresh JLC preview. |

##### BOM values, packages and voltage ratings

The BOM was reconciled against `build/board_input.json`, `gen/passives.json`, and the local IC/connectors definitions. No local value/package/code mismatch was found. This is not a substitute for the unavailable catalogue-derived `CODE_CHECK.txt`; stock was not refreshed, and the already documented two-unit PA stock risk remains an order-time check.

For each fitted capacitor group, the following table lists the selected rating and worst direct rail-to-rail voltage found over all eight power states. Signal-only/mixed nodes are bounded by their local circuit domains rather than falsely reported as zero volts. Every rail-derived case has at least 1.5× rating margin.

| value / package / LCSC | rating | worst direct or local-domain assessment | value / package / LCSC | rating | worst direct or local-domain assessment |
|---|---:|---|---|---:|---|
| 100n 0402 C307331 | 50 V | 15.0 V | 10n 0402 C15195 | 50 V | 5.658 V |
| 2n2 0402 C1531 | 50 V | eFuse timing domain, ample | 22u 1206 C342620 | 35 V | 15.0 V |
| 10u 0805 C440198 | 50 V | 15.0 V | 1u 0402 C52923 | 25 V | 8.16 V |
| 4u7 0603 C19666 | 16 V | 5.658 V | 1u 0805 C28323 | 50 V | 3.885 V |
| 2u2 0603 C23630 | 16 V | 3.366 V | 10u 1206 C13585 | 50 V | 20.0 V wrong-jack state |
| 10u 0603 C96446 | 25 V | 8.16 V | 390p 0402 C541474 | 50 V | synthesizer CP domain ≤3.47 V |
| 6n8 0402 C1518206 | 50 V | synthesizer filter domain ≤3.47 V | 160p 0402 C576706 | 50 V | TUNE domain ≤3.47 V |
| 1p5 0402 C76901 | 50 V | RF/ADC local domains ≤5.06 V | 1n 0402 C1523 | 50 V | external-input domain; above specified −2 to +5 V range |
| 100p 0402 C2941926 | 50 V | 5.055 V direct; RF/mast domains below rating | 10p 0402 C32949 | 50 V | 8.16 V |
| 0p3 0402 C76909 | 50 V | PA signal domain, ample | 47p 0402 C1567 | 50 V | RF-switch domain, ample |
| 47n 0402 C880605 | 50 V | detector-input domain, ample | 150n 0402 C7393865 | 16 V | DAC-reference domain ≤5.06 V |
| 1u 0603 C15849 | 50 V | 20.0 V wrong-jack state | 470p 0402 C1537 | 50 V | housekeeping signal domain, ample |

#### E5 — Silkscreen, fiducials and human inspection

| item | correct choice / audit result |
|---|---|
| Board process | 8 layers, 1.6 mm finished (not over 1.70 mm), FR-4 TG155+, 1 oz outer / 0.5 oz inner, ENIG, green mask, impedance control **JLC08161H-7628**. The order page must override the bad job metadata and its stack dialog must be compared with the local stack table. |
| Vias in pads | 313 holes in pads: 105 in two-pin parts, 208 in chip/connector pins; no different-net conflict. Select **Epoxy filled and capped**. This is mandatory, including for C862/C872 if ever fitted, and is not encoded by the release script. |
| Assembly sides | Both sides: 416 top and 408 bottom populated placements. Four-wire Kelvin test and X-ray are appropriate. Through-hole parts must be assembled as the notes specify. |
| Fiducials | Three per face, each a 1 mm copper dot in a 3 mm mask opening, no paste. Top: (3,3), (3,65.5), (156,27). Back: (3,3), (3,65.5), **(159.5,12)**. All 12 copper/mask source circles and all six Gerber marks verified. Update the stale (111.5,12) note before using the preview instructions. |
| Stencil | 0.12 mm baseline; ask about 0.15 mm for the FMC connector as the notes require. Paste alone does not settle the stencil thickness. DNP pads must be absent from it. |
| Panel/support | Long-edge rails only, keeping the jack edge clear. Four-wire test, ENIG, order-number removal and placement confirmation remain manual options. |
| Human-readable silk | Actual source/Gerber text includes TX/RX power and DC limits, every IN name and −2..+5 V limit, every OUT name and 5 V, REF IN/OUT, DC input 11–15 V 3 A, fan voltage/pin 1, and FMC supply/VADJ. Labels are 0.9 mm high except the intentionally narrower 0.75 mm DC/fan labels, above the project's 0.6 mm minimum. |
| Orientation marks | Current `silk_marks.json`: 140 parts reviewed, 103 need marks, **103 marked, zero missing, zero printed over, zero covered when fitted**; 510 references printed and 328 hidden. Confirm the actual rev-B JLC preview rather than the stale rev-A PNGs. |

The order package is therefore **not releasable as produced**, despite its valid archive and native placement data. The two minimum changes are DNP paste removal and stack metadata correction, followed by completion/review of the missing full CPL and catalogue checks.

#### E6 — Blind and omitted gates

##### Structural blind spots

| place | blindness and smallest correction |
|---|---|
| `mfg/make_release.py:80` | `missing` LCSC references are printed but never appended to `failures`. A release can succeed with an unorderable fitted part. Make any missing fitted code fatal. The current local model happens to have none. |
| `mfg/make_release.py:104` | `FC.report()` returns `nbad`, but it is unused. Only selected HOLE/undrawn/bare-rotation conditions become failures; a reported land-pattern mismatch can pass. Include `nbad` in the failure list, with a reviewed exception only where its meaning is explicitly understood. The current `FOOTPRINT_CHECK.txt` was unavailable. |
| `tools/final_checks.py:71` | `gen/project.py` runs with `capture_output=True` and no return-code check. Rule generation can fail and leave stale DRC rules without marking `NOT_MET`. Run it through `step()`. |
| Paste and physical stack | No release gate compares DNP refs with paste components or the job stack with `gen/stack.py`/the JLC table. Add those two checks; both currently fail and must block release. |
| `tools/drc.py` | Warning-severity violations do not fail the wrapper. The current report has none, but future warnings such as hole-to-hole or isolated copper can pass. Fail on warnings too, or document each accepted warning. |
| `pin_distance.LINES` | Long joined-node spans are exempt with a stale 20–33 mm reason; current paths are 74.5–81.0 mm. `fastpath_lengths` reports delay but no overshoot/termination limit. Replace the exemption with a current geometry limit and a line-model check. |
| `sim/loop_filter_pickup.py` | It explicitly skips nodes other than CP/LF/TUNE of the synthesizers. INT_SUM/VCXO control is therefore not covered by its pass. The separate 5.9 µV estimate here is small, but the optional analog loop needs a named check if used. |
| `tools/ref_plane.py` and `tools/loop_pickup.py` | RF reference-plane and selected quiet-node neighbour checks do not prove ground under every accurate analog line or complete return continuity. The supply/quiet-line compromise remains visible only through a separate geometry review. |
| `tools/silk_marks.py` | It checks orientation marks, not every connector label's post-assembly readability, and the archived rev-A PNGs cannot fill that gap. Generate a current release render and inspect it/JLC's preview. |
| `release_checks.simulate()` | It skips JLC pad numbers absent from our pad map and parts without a qualifying by-name fit, so it is not a complete extra/missing-pad proof. Keep `FOOTPRINT_CHECK` and human preview mandatory. |
| `tools/gate_selftest.py` | Only six gates have fault-injection tests, and this self-test is not called by `final_checks`. It would not catch paste, stack, missing-code, footprint-`nbad`, DNP-fitted, or OUT/TX waveform issues. Extend it to those gates. |

##### Tools/simulations not called by `final_checks`

| omitted item | assessment |
|---|---|
| `tools/gate_selftest.py` | Useful fault-injection suite but only six cases; should run after extending, not silently treated as complete. |
| `sim/tx_line.py` | Directly relevant and omitted; its geometry is stale for this board. E2-1 is the resulting blind spot. |
| `sim/budget_max.py` | Maximum 12 V current is not a release gate. The separately documented >10 W full-power/jack decision needs an explicit review when circuit loads change. |
| `sim/thermal.py` | Maximum-temperature estimate and required airflow are not gated. Ordering without a thermal acceptance decision relies on the documented 2 m/s airflow plan, not a final pass. |
| `sim/loop_tolerance.py` | Component-tolerance/phase-margin analysis is not rerun. The stated worst-corner margin therefore is not a release assertion. |
| `sim/supply_spurs.py` | Conducted supply-spur analysis is omitted; it also does not replace the layout coupling review. |
| `sim/lock/carrier_loop.py` | Carrier acquisition/tracking simulation is omitted; the 0.8–1.5 ms lock claim is not revalidated by the release run. |
| `tools/fastpath_timing.py` | Multi-carrier Vivado timing is intentionally heavy and omitted. Current FPGA pin-to-pin figures are prior results, not a fresh gate. |
| `sim/aslaid/gates.py` | Present but **not usable as a rev-B gate**: it still expects rev-A `build/netclasses.json`, references and rail conventions. It must not be counted as checked; port or remove it before citing section 8 RF gates. |
| `sim/aslaid/pdn.py` and TX-to-RX isolation work | The local simulation plan still calls these unfinished. No final PDN cavity/isolation acceptance exists. |
| `sim/aslaid/match_search.py`, `stability.py` | Exploratory RF analyses, not release gates; their omission does not clear RF stability or a chosen match. |
| `sim/xsec.py`, `pair_xsec.py`, `rf_lines.py` | Geometry field solves are not rerun per release. That is reasonable only while the physical stack remains fixed; the incorrect job stack makes order-page verification essential. |
| `tools/fru_image.py` | EEPROM image generation exists but no final binary freshness/consistency gate runs. Check the image at first power-up as the order notes say. |
| `tools/pcb_check.py`, `sch_check.py` | Alternative DRC/ERC wrappers; their substance is covered by `drc.py`/`gen/draw.py`, so these are not missing independent evidence. |
| `pin_walls.py`, `placement_spread.py`, `path_walk.py`, `unrouted_map.py`, `one_net.py`, `one_pair.py`, render/fetch/routing helpers | Diagnostic, generation or interactive tools rather than additional release gates. No omission finding merely for their absence. |

The most consequential omitted gate is not another long simulation: it is a short release-content assertion for DNP paste and physical stack metadata, with a fault-injection case proving each fails when wrong.

Additionally, the unmodified `tools/final_checks.py` returned shell status 0 with three unmet gates (E6-1); the review patch returns nonzero whenever `NOT_MET` is nonempty.

### F. RF layout and the simulations

#### F1 — 50-ohm cross-section

I independently solved the 2D Laplace problem using **linear triangular finite elements and Galerkin field energy**, rather than the project’s finite-difference charge sum (`work/rf_audit/fem_xsec.py`). Geometry follows `docs/research/JLC_8LAYER_STACK.md` and `gen/stack.py`: 0.2104 mm 7628 (εr 4.4), 35 µm copper, 15 µm mask (εr 3.8), and grounded coplanar pours. The mask convention is deliberately the same so that this tests the numerical method rather than changing the physical assumptions.

| gap / width | `sim/xsec_result.json` | Independent FEM |
|---|---:|---:|
| 0.25 / 0.300 mm | 50.63 Ω, εeff 3.325 | **49.576 Ω, εeff 3.3033** |
| 0.20 / 0.282 mm | 50.57 Ω, εeff 3.298 | 49.295 Ω, εeff 3.2720 |
| 0.30 / 0.318 mm | 49.47 Ω, εeff 3.356 | 49.199 Ω, εeff 3.3346 |

The independent secant solution for 50 Ω at a 0.25 mm gap is **0.29452 mm**, versus the project’s rounded 0.300 mm. The 1.05 Ω (2.1%) difference does not change the conclusion that the fitted geometry is nominally 50 Ω. Etch profile, dielectric tolerance, and mask-thickness variation were not swept.

#### F2 — End launch

The committed footprints match Amphenol 132322 drawing rev D, page 1: 4.25×1.50 mm signal pad, 3.95×1.50 mm ground pads beginning 0.30 mm inboard, 2.77 mm centre-to-ground pitch, top and bottom ground pads, 0.76 mm pin reaching 3.81 mm, and a 6.35 mm flange. The committed J1300/J1350 pad dimensions and pitch reproduce these values exactly. All six inner layers are relieved and the signal pad sees B.Cu ground; `hardware/checks/launches.json` also reports the voids clear.

The final saved solve (`el8_In1toIn6_t025.log`) uses a 180×175×146 grid (4.599 M cells), nominal 70 µm transverse/50 µm vertical fine mesh, eight-cell PML on all boundaries, a coax input port, and an MSL output port. It reaches −40 dB energy after 35,784 timesteps. Re-reading the saved NPZ gives:

- worst S11 = **−23.0765 dB at 6.0 GHz** over 4.9–6.0 GHz;
- S11 = −24.0309 dB and S21 = −0.0710 dB at 5.8 GHz;
- `|S11|²+|S21|² = 0.987742` at 5.8 GHz, so the result is not non-passive.

The taper/void sweeps support the selected 0.25 mm taper; no new solve was run. However, all final geometries use effectively one mesh density, the log warns of an unused PEC primitive, and `4×0.2104+3×0.2 = 1.4416 mm` is the model’s outer-reference spacing. The connector drawing calls for a nominal 1.57 mm board and JLC’s copper-inclusive stack totals 1.6028 mm. These are model uncertainties, not evidence that the hardware launch fails. The 23.1 dB claim should remain explicitly “simulated.”

#### F3 — As-laid extraction, cascade and C5

The committed cascade was reused. Its board is geometrically equivalent to the committed board after a 25 mm coordinate translation: all 9,995 segments, 2,973 vias, and 3,080 pads agree within 0.1 µm. Regenerating the baseline from the frozen committed board agrees with the saved result within 0.05 dB at the reported points.

**Device models that can move the answer by at least 1 dB** (`device_sensitivity.py`):

| Assumption varied | RX maximum change | TX maximum change |
|---|---:|---:|
| PE43711 reflection phase, 16 dB return loss | **1.169 dB at 5.4 GHz** | **1.741 dB at 5.1 GHz** |
| PE43711 reflection phase, 10 dB return loss | 1.784 dB | 2.672 dB |
| PE43711 delay changed from assumed 120 ps | 0.357 dB (180 ps) | **0.937 dB (60 ps); 1.104 dB (180 ps)** |
| ADL5375 output reflection phase offset | — | **1.807 dB at 5.8 GHz** |

The TX delay result is larger than the design note’s “0.4 dB or less” statement. No measured PE43711 or ADL5375 S-parameter file is on disk. HHM1907B1 is also represented by an idealized balun without a measured file. These uncertainties dwarf the proposed BOM’s pass margin.

**RF-05: extraction blind spots.** `extract.py:324–329` assigns the ordinary 0.25 mm-gap CPWG impedance whenever `h is None`. The comment describes an SMA launch void, but the condition is not restricted to launch polygons. My copper measurement found the same kind of reference-free geometry on `ST_LINE`: about 4.2 mm total without a reference, including two initial segments with no ground and a 5.66 mm segment only 68% grounded. The model therefore cannot warn about the actual missing return. `TXDET_IN` and `TXDET_SW` have similar local gaps.

In addition, `paths.py:62` turns a passive’s cold supply node into an ideal AC ground through 1 nH+0.2 Ω. Consequently the antenna tee’s 100 pF cold bypass and 1 µH feed branch, and the PMA cold bypass networks, are not extracted as physical networks. This may be a useful first-order approximation, but it is not evidence for bias-tee or supply-isolation performance. A missing-reference condition outside a named launch polygon should fail the gate rather than silently become 50 Ω.

**RF-06: detector input model.** `chains.py:65` assumes 1 kΩ‖0.5 pF. AD8317 Table 1 at 5.8 GHz gives 110 Ω‖0.05 pF. Including the fitted 51 Ω and 1 kΩ pick-off:

- actual-table path: `51||110 = 34.8447 Ω`;
- current model: `51||1000 = 48.5252 Ω`.

The exact parallel-resistor calculation gives **2.7625 dB** of modeled tap-level optimism (`work/rf_audit/rf06_check.txt`). Only 5.8 GHz lies inside the cascade band, so no wideband detector-model patch was written. This does not show a board wiring fault, but detector thresholds must not be taken from that model without calibration.

#### Population changes

Use measured Murata models already on disk, with no schematic topology change:

| Chain | Reference | Baseline | Proposed |
|---|---|---:|---:|
| RX | L811 and L831 | 18 nH, LQW15AN18NG00D | **3.3 nH, LQW15AN3N3G00D** |
| RX | C1350 | 100 pF | **22 pF, GJM1555C1H220JB01D** |
| TX | L761 | 18 nH, LQW15AN18NG00D | **3.3 nH, LQW15AN3N3G00D** |
| TX | C774 | 0.3 pF | **0.1 pF, GJM1555C1HR10WB01D** |
| TX | C1300 | 100 pF | **2.2 pF, GJM1555C1H2R2WB01D** |

The 3.3 nH parts preserve the PMA RF-IN DC path; this is why capacitive substitution was rejected. The model substitutions use the same 0402 footprints and existing copper.

#### Predicted effect

Numbers are from the frozen committed board and the unmodified cascade/judge. Baseline and candidate are evaluated in the same process; the saved committed baseline differs by less than 0.05 dB from regeneration.

| Metric | RX baseline | RX proposed | TX baseline | TX proposed |
|---|---:|---:|---:|---:|
| Worst 4.9–6.0 GHz margin | −1.7705 dB | **−0.9298 dB** | −2.8599 dB | **−0.9979 dB** |
| Worst 3.9–7.2 GHz margin | −1.7705 dB | **−1.6408 dB** | −4.3070 dB | **−2.7091 dB** |
| Gain at 5.2 GHz | 35.2239 dB | **36.3640 dB** | 34.0768 dB | **35.9412 dB** |
| Gain at 5.8 GHz | 35.5409 dB | **35.9217 dB** | 34.0255 dB | **34.0997 dB** |

Thus RX is a **PASS** under `cascade.judge`. TX is **0.0021 dB inside** the core 1 dB threshold and has no robust pass margin, but the known low-band shortfall is removed. **The unmodified TX judge still reports one failure: 2.709 dB at 6.95 GHz.** Do not represent this as full release-gate closure.

#### Rejected alternatives

- Fitting C775=0.3 pF makes TX 5.0 GHz gain 0.99 dB worse and deepens its C5 shortfall by 1.04 dB. Keep it DNP for this candidate.
- Moving the existing shunts onto their pins changes RX worst margin by only +0.013 dB and TX C774 by +0.25 dB; useful layout hygiene, insufficient as C5 repair.
- Exact manufacturer 18 nH input-shunt part substitution is worse (RX −3.24 dB, TX −3.89 dB core margin). Vendor output-choke substitutions have little effect.
- Added antenna-line lengths (0.5–28 mm), sub-1 pF series blocks, added shunt capacitors/inductors at active pins, and a two-element series-L/shunt-C search did not close both chains.

#### Validation required before production

1. Obtain measured PE43711 and ADL5375 complex S-parameters (and preferably HHM1907B1), then rerun this exact A/B comparison. The current model phase uncertainty exceeds 1 dB.
2. Use two engineering boards or an RF coupon: one baseline and one proposed population. Measure S11/S21 from 3.9–7.2 GHz at the same DSA state and bias conditions, with 50 Ω fixtures and launch calibration.
3. Check RF-IN-to-ground DC continuity after changing the inductors, RX noise figure/gain, TX output at +20 dBm, PA compression and stability, and antenna bias-tee operation.
4. Require at least 0.5 dB of headroom below the 1 dB C5 threshold (shortfall no more than 0.5 dB), not merely the modelled 0.0021 dB. Separately close the 6.95 GHz TX residue before calling all RF gates passed.
5. Calibrate TX attenuation with self-test using RF-01’s 5.6–8.4 dB starting range, not the stale 13 dB instruction.

#### F4 — RF layout rules

`layout_audit.py` measures the frozen board directly. At 5.8 GHz, using εeff 3.325 gives λ/20 = **1.417 mm**.

| Rule | Measured result | Verdict / smallest correction |
|---|---|---|
| Matching part on the served pin pad | L811/L831 = 2.291/2.271 mm track to the input pin; L761/C774 = 2.351 mm; L770 output choke = 3.297 mm. These are about 29–30 electrical degrees at 5.8 GHz for 2.35 mm. | **Fails.** Move the matching shunts to the IC pads in the next route. Merely moving them in the model does not by itself fix C5 (RX +0.013 dB; TX C774 +0.25 dB of margin). |
| Ground via at every RF shunt ground pad | Seven cases exceed 0.30 mm from pad edge: C774 0.485, L761 0.451, C775 0.325, L811/L831 0.325 each, R790/R840 0.325 mm each. | **Fails.** Use filled/capped via-in-pad or move a via onto the ground pad. Modelled return inductances are about 0.094–0.159 nH. |
| Bypass at each choke cold end | PMA 10 pF cold caps are 1.015 mm away (1.263 mm for L770). The 1 µH bias-tee feed caps are **14.890 mm (C1352) and 21.710 mm (C1302)** from the cold pads. | **Fails, especially the feed chokes.** Put a small RF bypass directly at each feed cold end; retain the bulk capacitor at the eFuse. |
| Ground under every RF line | No sampled RF segment uses a supply net as its reference. `ST_LINE` has about 4.2 mm with no reference; detector/tap lines have smaller gaps. | Main RX/TX line references are good; **self-test/detector branches fail.** Restore ground or explicitly treat these as uncontrolled-impedance short jumps with field review. |
| Stitching within λ/20 near RF | `TX_D_OUT` has a 1.69 mm gap; `TXDET_IN` 5.55 mm; `TX_TAP_B` 4.72 mm; `TXDET_SW` 3.15 mm. | **Fails at those runs.** One added ground via fixes the main `TX_D_OUT` gap; the branches need local fence completion. |
| Ground via beside RF signal via | Worst measured signal-via-to-ground-via distance is **1.377 mm**, within λ/20. | Pass. |
| No supply beneath an RF line | No non-ground supply reference was found in the 39 RF net classes checked; missing-reference samples are `None`, not supply. | Pass for nearest reference copper. This is not a TX→RX isolation proof. |

### G. Power, thermal and isolation

#### G1 — Rail resistance and drop

The original result reproduces: zero typical-load gate failures. The important interpretation is per-load voltage and full-load current, not just the resistance leaderboard. Values below are \(V=IR\) using the reproduced shortest-path resistance; they are diagnostics, not a full nodal solution.

| Rail/pin | Reproduced drop | Regulator/load margin result |
|---|---:|---|
| 12P0V U200.5 | 11.32 mV typical; **16.9 mV if it carried 1.454 A** | Voltage drop is not limiting; the 10 °C track/via current criterion is (G1-1). The carrier eFuse limits this path, while 12V_BUS from the jack carries the full load. |
| 12V_BUS U330.3 | 4.805 mV typical | Ample regulator voltage headroom; full-load copper again governs. |
| 12V_PA U210.15 / TX_P_OUT U770.8 | 2.199 / 0.802 mV typical; PA pin about 1.03 mV at 183 mA | 7.84 − 0.001 − 7.60 ≈ **239 mV** PA supply margin. |
| 1V8_ADC U910.64 | 1.621 mV | 1.764 − 0.0016 − 1.70 ≈ **62 mV** margin. |
| 2V5 U640.5 | **5.764 mV**, largest modeled per-part drop | 2.4379 − 0.0058 − 2.375 ≈ **57 mV** CDCLVD1204 margin. This, not U1061's whole-rail 36 mV product, is the relevant worst modeled load. |
| 3V3_A U790.7 | 0.991 mV | About 233 mV to the AD8317's 3.0 V minimum. |
| 3V3_CMP U908.7 | 0.207 mV | No supply-margin violation in the circuit model. |
| 3V3_D U1220.28 | 0.190 mV plus unassigned LED pending load | No violation; pending LED current must be included in a future nodal solve. |
| 3V3_PLL_RX U500.10 / TX U520.14 | 2.96 / 3.18 mV using each rail's full 172 mA | About **231 mV** to the MAX2871's 3.0 V minimum. |
| 3V8_IN_PLL_RX U260.3 / TX U270.1 | 4.979 / 2.443 mV typical; RX about 6.08 mV at 210.4 mA | Worst regulator headroom about **128 mV** after dropout and copper. Both 300 mA regulators remain below rating. |
| 3V8_IN_2V5 U250.2 | 3.014 mV typical | Large parent-rail headroom; no issue. |
| 3V8_IN_A / ADC / CMP / D / NEG | 1.342 / 2.099 / 3.425 / 0.335 / 1.390 mV | All regulator ratings/headrooms remain positive at the A7 scaled loads. |
| 5V0_A U932.7 | 0.168 mV | Approximately **23 mV** to the DAC's 5.0 V gain-of-two requirement; small but positive. |
| 5V0_RX U850.6 / 5V0_TX U740.24 | 3.067 / 2.551 mV | About **152/153 mV** to the ADL5380/ADL5375 4.75 V minima. |
| 5V0_OUT U1151.5 | About **7.11 mV** at 97.41 mA | 4.9053 − 0.0071 − 4.75 ≈ **148 mV** LMG1025 margin. This rail is absent from the original per-load model. |
| 5V5_IN_OUT U1160.2 | About **9.94 mV** at 584.46 mA | 5.382 − 0.29 − 0.0099 − 5.0547 = **27.4 mV** worst-line headroom; U1160 remains below its 1 A rating. |
| 5V5_IN_A / RX / TX | 0.742 / 3.205 / 2.682 mV | Positive headroom; no current-rating violation. |
| VADJ U910.28 | 1.418 mV at 10.3 mA | At 1.71 V VADJ and the ADC's 1.70 V DRVDD minimum, only **8.6 mV** remains (about 8.2 mV with 25% current scaling), still positive. U1150's 218 mΩ is not the important ADC margin. |
| N2V5 D1020.1 | Coarse bound 205 mΩ × 84 mA = 17.2 mV | Pending per-chip currents are not assigned. Even this bound leaves the split supplies within their modeled total-voltage ranges. |
| JACK_IN U1301/U1351 | 153/75 mΩ | At 0.5 A mast load, about 76.5/37.5 mV; acceptable within the jack range. |
| FAN_12V | 14 mΩ × 100 mA = 1.4 mV | Negligible voltage drop; the fan current is a pending estimate. |
| RF bias/output nets U810/U830/U760/U770 | 0.242 / 0.244 / 0.197 / 0.802 mV typical | No RF-bias headroom problem found. |

The remaining auxiliary 3.3 V drop is 0.054 mV. `3P3V` is unused, and the switch-bus rails are assessed at their derived regulator inputs above.

For the 0.40 mm/35 μm track and via capacity scaling, preserving 10 °C rise at 1.454–1.486 A requires approximately 0.50–0.52 mm width or parallel copper/vias. The jack-fed 12V_BUS path sees that full current; the carrier 12P0V path's nominal 1.25 A eFuse limit already slightly exceeds its own 1.231/1.239 A criterion. The resulting estimated rise without a change is roughly 14–15 °C rather than 10 °C, so this is a margin finding, not evidence of immediate fusing.

#### G2 — Buck harmonics and ferrites

U320/U330 use 9.09 kΩ RT, selecting the TPS62933F’s 2.1 MHz FCCM operating point (datasheet pp.3 and 7). The 59.0k/10k and 37.4k/10k feedback dividers give 5.520 V and 3.792 V from the 0.8 V reference (p.16). `supply_spurs.py` uses those actual voltages, 4.7 µH inductors, two 22 µF output capacitors, and ten triangle-current harmonics.

The worst buck-originated path in the saved result, **with every bead replaced by a wire**, is 1.695 µV at 10.5 MHz into a detector-comparator input: 0.231% of its 0.733 mV threshold LSB. The worst window-comparator path is 1.609 µV at 2.1 MHz. These bounds also use 0 dB load rejection where a part has no MHz specification, so the missing ferrite curve cannot conceal a larger 2.1 MHz harmonic under that model.

The bead sweep gives 30–252 kHz corners, Q 1.5–12.1, and direct-load peaks up to 21.3 dB. At 2.1 MHz those same networks are already 58.5–74.1 dB down. TPS7A94 rejection is taken from figures 6-4/6-6 and TPS7A20 from figures 5-61/5-63. No buck-harmonic fix is indicated. The unclosed items are the actual MPZ1608S601A measured curve and amplification of low-frequency load/control transients near the bead resonances.

#### G3 — Worst-ambient dissipation

`work/system_budget/thermal_review.py` retains the supplied plate method (0.5 mm cells, copper/FR-4 conduction, natural/forced convection and radiation) but corrects the outline to 168 × 68.5 mm, uses the exact board, scales currents as `budget_max.py`, uses a 15 V jack and 1.4 W PA, and adds six drivers at 0.252 W each (50 mA internal at 5 V plus 50%-duty conduction). Output-driver junctions use the datasheet \(R_{\theta JB}=30.8\) °C/W and 125 °C recommended limit. The full-stress dissipation is about 15.0 W on the board.

| Case | Board mean/max (°C) | PA lead / junction (°C) | Other relevant results (°C) |
|---|---:|---:|---|
| Typical, still air, 40 °C | 77.7 / 108.7 | **122.2 / 175.6** | U210 109.8; U850 board 95.1 |
| Typical, 2 m/s, 25 °C | 52.4 / 79.1 | **92.7 / 146.0** | U210 80.5; U760 lead 76.0 |
| Full stress, 2 m/s, 25 °C | 62.7 / 98.0 | **114.4 / 179.3** | U210 108.1; U320 102.0; hottest output driver 78.3 |
| Full stress, 2 m/s, 40 °C | 76.3 / 111.0 | **127.4 / 192.2** | U210 121.1; little regulator margin |
| Full stress, 2 m/s, 60 °C | 94.4 / 128.2 | **144.7 / 209.5** | **U210 138.4 (>125)**, U320 132.5, hottest output driver 109.4; U760 lead 124.2 (>105) |
| Full stress, 6 m/s, 25 °C | 52.1 / 82.2 | **98.7 / 163.5** | Fan-only remediation still fails PA limits in this model |

The PMA3-83MP datasheet gives an 85 °C ground-lead operating limit, 150 °C junction limit, 1.4 W total-dissipation limit and 46.3 °C/W junction-to-lead resistance. These are verified datasheet limits; the temperatures above are **estimates**, not verification that the hardware reaches them.

Important unverified model inputs remain: several regulator entries use ψJB as though it were a physical junction-to-board resistance, the modulator borrows the demodulator's θJC, paddle/via spreading is approximate, copper fractions are inherited estimates, and a “closed box” is represented only by choosing 40 °C ambient. There is no enclosure self-heating, solar load, mounting conduction or measured 60 °C roof ambient model. The roof plan's roughly 40 W box is also unsupported at full use: one module alone has a 17.5–17.8 W input estimate, so three modules exceed 52 W before the carrier. The output drivers stay below 125 °C in this particular model, but that is not a roof-enclosure certification.

#### G4 — TX to RX supply and pour isolation

Useful separation exists: separate 5V0_RX/5V0_TX LDOs, separate synthesizer LDOs, FB1390/FB1391 for the two gain-block buses, PA on its own 8 V LDO, and 56.5 mm between the antenna-launch centre lines. No RF trace has a supply pour as its nearest reference.

However, 12V_BUS, 5V5_SW, 3V8_SW, and all three ground planes are shared. The 5V5_GB_TX/RX split occurs only after beads from the same buck. Cold capacitors and ferrites cannot be treated as ideal opens at 5.8 GHz: the generic small-cap models are inductive by then, and no measured ferrite curve is present. Shield cans were dropped. These facts do not prove excessive coupling, but they do not establish the 100 dB target either.

`sim/aslaid/pdn.py` is rev-A-specific: its docstring and code use `+5V_RF`, In2 supply islands, ADL5611 chokes, and rev-A bench files. Rev B uses different rails and In2 for signals. It cannot answer rev-B G4 as written. The smallest valid closure is the planned bench measurement with TX OUT loaded, RX IN terminated, and the receiver 500 MHz away; if pre-order evidence is mandatory, build a current-In4/shared-bus transfer model first.

## 5. Mandatory audits

### 5.1 Every IC power pin, by voltage

The brief says seven states, but this commit's `gen/build_model.py::STATES` contains **eight**. All eight were evaluated. A range before brackets is the generated model's rail envelope; brackets list every state having that range. `off` means 0/0 V in the model, not a measured discharge waveform. Datasheet operating limits apply when on. For U310, the table uses the model's 1.764–1.836 V envelope; the actual fixed-1.8 V DBV tolerance is ±40 mV (1.760–1.840 V), which changes no verdict. Regulator dropouts are assessed separately in C4.

| code | state | code | state |
|---|---|---|---|
| S1 | ZCU102, VADJ 1.8 V | S5 | jack only, no carrier |
| S2 | ZC706/ZedBoard, VADJ 2.5 V | S6 | ZCU102 plus jack |
| S3 | blank EEPROM, VADJ off | S7 | 20 V laptop supply in jack |
| S4 | 3.3 V auxiliary alone | S8 | power-up, modeled 5 V rails rising |

The netlist/model comparison found 93 differences, all KiCad-generated names for intentionally unconnected pins; there were **zero connected-node disagreements**. The 20 V mast-feed model error is separately identified in P3 rather than hidden by that comparison.

#### 3. Complete per-IC power-pin tables

**Coverage:** 100/100 active devices (97 U-reference ICs + 3 oscillators), 40 distinct values/variants, 39 circuit definitions (38 root JSON definitions + inline Y690), and **212/212 supply-pin instances**. Tables are grouped by part definition but every instance and its actual pin/net is listed. Additional reference/bias/internal-regulator/switch pins follow the supply rows in the relevant tables. Ground and thermal pads are not counted as supply pins; SKY13370 has no VDD, so its two control pins prove that no supply was omitted. Passive transistors, diodes, connectors and the balun are not ICs.

Citation abbreviations are expanded in each row; no maker text or images are reproduced. `PASS` covers voltage only unless a finding is named. Off-state interface review includes P1/P2 and the C4/C5 discussion.

##### M24C02-W — U101

Maker source: `project/datasheets/st/m24c02.pdf`; direct citations: ST M24C02 PDF p.2 Table 1; p.17 Table 4; p.18 Table 5 (W); p.34 ordering.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 8: **VCC** | 2.5…5.5 V; abs max 6.5 V | U101.8 3P3VAUX: 3.135…3.465 V [S1–S4,S6–S8]; off [S5] | PASS (all powered states; off-state interfaces reviewed) |

##### TPS259470A — U200, U350, U1400, U1301, U1351

Maker source: `project/datasheets/ti/tps25947.pdf`; direct citations: TI SLVSFC9C PDF pp.5–6 pin functions; p.7 §6.1; p.8 §6.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 5: **IN** | 2.7…23 V; abs -15…28 V | U200.5 12P0V: 11.400…12.600 V [S1–S3,S6–S8]; off [S4–S5]<br>U350.5 JACK_IN: off [S1–S4,S8]; 9.450…15.000 V [S5–S6]; 19.450…20.000 V [S7]<br>U1400.5 12V_BUS: 11.300…12.600 V [S1–S3,S7–S8]; off [S4]; 9.400…15.000 V [S5–S6]<br>U1301.5 JACK_IN: off [S1–S4,S8]; 9.450…15.000 V [S5–S6]; 19.450…20.000 V [S7]<br>U1351.5 JACK_IN: off [S1–S4,S8]; 9.450…15.000 V [S5–S6]; 19.450…20.000 V [S7] | U350 UVLO FAIL AT DECLARED 10 V MINIMUM (P9); other inputs PASS |
| 6: **OUT** | ≤min(23 V,VIN+20 V); abs −0.3 V to min(28 V,VIN+21 V) | U200.6 12V_BUS: 11.300…12.600 V [S1–S3,S7–S8]; off [S4]; 9.400…15.000 V [S5–S6]<br>U350.6 12V_BUS: 11.300…12.600 V [S1–S3,S7–S8]; off [S4]; 9.400…15.000 V [S5–S6]<br>U1400.6 FAN_12V: 11.250…12.600 V [S1–S3,S5–S8]; off [S4]<br>U1301.6 MTX_FEED: reset-off; enabled S5–S6 9.35…15 V, S7≈JACK_IN 19.45…20 V (P3; model's 15 V cap is wrong)<br>U1351.6 MRX_FEED: reset-off; enabled S5–S6 9.35…15 V, S7≈JACK_IN 19.45…20 V (P3; model's 15 V cap is wrong) | U1400/U200/U350 PASS; U1301/U1351 FAIL IF ENABLED IN S7 (P3) |

##### TPS62933F — U320, U330

Maker source: `project/datasheets/ti/tps62933.pdf`; direct citations: TI SLUSEA4D PDF pp.3–4 pin functions; p.5 §§8.1, 8.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 3: **VIN** | 3.8…30 V; abs max 32 V | U320.3 12V_BUS: 11.300…12.600 V [S1–S3,S7–S8]; off [S4]; 9.400…15.000 V [S5–S6]<br>U330.3 12V_BUS: 11.300…12.600 V [S1–S3,S7–S8]; off [S4]; 9.400…15.000 V [S5–S6] | PASS (all powered states; off-state interfaces reviewed) |
| 5: **SW** | switch output to 4.7 µH; DC −0.1…30 V, transient −3…32 V; abs DC −0.3…32 V; <10 ns −3…33 V | U320.5 SW_5V5: local bias/reference net; U330.5 SW_3V8: local bias/reference net<br>citation: TI SLUSEA4D p.3 pin functions; p.5 §§8.1, 8.3 | PASS; FCCM 2.1 MHz |
| 6: **BST** | bootstrap from 100 nF to SW; BST−SW ≤5.5 V; abs BST−SW 6 V | U320.6 BST_5V5: local bias/reference net; U330.6 BST_3V8: local bias/reference net<br>citation: TI SLUSEA4D pp.3,5 | PASS |

##### TPS7A4700 — U210

Maker source: `project/datasheets/ti/tps7a47.pdf`; direct citations: TI TPS7A47 PDF p.3 pin functions; p.4 §5.1; p.5 §5.3; p.6 Table 5.5.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 15, 16: **IN** | 3.0…35.0 V; abs max 36 V | U210.15 12V_PA: 11.250…12.600 V [S1–S3,S7–S8]; off [S4]; 9.350…15.000 V [S5–S6]<br>U210.16 12V_PA: 11.250…12.600 V [S1–S3,S7–S8]; off [S4]; 9.350…15.000 V [S5–S6] | PASS (all powered states; off-state interfaces reviewed) |
| 1, 20: **OUT** | 1.4–20.5 V programmable; abs 36 V | U210.1 8V0_PA: 7.840…8.160 V [S1–S3,S5–S8]; off [S4]<br>U210.20 8V0_PA: 7.840…8.160 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 14: **NR** | internal reference/noise-reduction pin; 1 µF fitted; VNR follows the internal reference; no separate abs row | PA_NR: local 1 µF to GND<br>citation: TI TPS7A47 p.3 pin functions; p.6 Table 5.5 | PASS |
| 3: **SENSE** | output sense, tied to OUT; same 8 V output | U210.3 8V0_PA: 7.840…8.160 V [S1–S3,S5–S8]; off [S4]<br>citation: TI TPS7A47 p.3 pin functions | PASS |

##### TPS7A9401 — U220, U230, U240, U250, U1160

Maker source: `project/datasheets/ti/tps7a94.pdf`; direct citations: TI SBVS336C PDF p.3 Table 4-1; p.4 §6.1; p.5 §6.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 1, 2: **IN** | 1.7…5.7 V; abs max 6 V | U220.1 5V5_IN_RX: 5.332…5.658 V [S1–S3,S5–S8]; off [S4]<br>U220.2 5V5_IN_RX: 5.332…5.658 V [S1–S3,S5–S8]; off [S4]<br>U230.1 5V5_IN_TX: 5.332…5.658 V [S1–S3,S5–S8]; off [S4]<br>U230.2 5V5_IN_TX: 5.332…5.658 V [S1–S3,S5–S8]; off [S4]<br>U240.1 5V5_IN_A: 5.332…5.658 V [S1–S3,S5–S8]; off [S4]<br>U240.2 5V5_IN_A: 5.332…5.658 V [S1–S3,S5–S8]; off [S4]<br>U250.1 3V8_IN_2V5: 3.645…3.885 V [S1–S3,S5–S8]; off [S4]<br>U250.2 3V8_IN_2V5: 3.645…3.885 V [S1–S3,S5–S8]; off [S4]<br>U1160.1 5V5_IN_OUT: 5.332…5.658 V [S1–S3,S5–S8]; off [S4]<br>U1160.2 5V5_IN_OUT: 5.332…5.658 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 9, 10: **OUT** | 0.4 V to VIN−VDO (0–5.5 V electrical); abs VIN+0.3 V | U220.9 5V0_RX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8]<br>U220.10 5V0_RX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8]<br>U230.9 5V0_TX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8]<br>U230.10 5V0_TX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8]<br>U240.9 5V0_A: 5.023…5.176 V [S1–S3,S5–S7]; off [S4,S8]<br>U240.10 5V0_A: 5.023…5.176 V [S1–S3,S5–S7]; off [S4,S8]<br>U250.9 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U250.10 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1160.9 5V0_OUT: 4.905…5.055 V [S1–S3,S5–S8]; off [S4]<br>U1160.10 5V0_OUT: 4.905…5.055 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 7: **NR/SS** | 4.7 µF plus RNR/SS; sets output and soft start; no separate rail; abs table governs pin | U220.7 NR_5V0_RX: local bias/reference net; U230.7 NR_5V0_TX: local bias/reference net; U240.7 NR_5V0_A: local bias/reference net; U250.7 NR_2V5: local bias/reference net; U1160.7 NR_5V0_OUT: local bias/reference net<br>citation: TI SBVS336C p.3 Table 4-1; p.5 §6.3; p.6 Table 6.5 | PASS |
| 8: **SNS** | sense input tied to OUT; same output voltage | U220.8 5V0_RX: local bias/reference net; U230.8 5V0_TX: local bias/reference net; U240.8 5V0_A: local bias/reference net; U250.8 2V5: local bias/reference net; U1160.8 5V0_OUT: local bias/reference net<br>citation: TI SBVS336C p.3 Table 4-1 | PASS |

##### TPS7A2033 / TPS7A2018 — U260, U270, U280, U290, U300, U310

Maker source: `project/datasheets/ti/tps7a20.pdf`; direct citations: TI SBVS338H PDF p.4 pin functions; p.5 §§5.1, 5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 1: **IN** | 1.6…6.0 V; abs max 6.5 V | U260.1 3V8_IN_PLL_RX: 3.645…3.885 V [S1–S3,S5–S8]; off [S4]<br>U270.1 3V8_IN_PLL_TX: 3.645…3.885 V [S1–S3,S5–S8]; off [S4]<br>U280.1 3V8_IN_A: 3.645…3.885 V [S1–S3,S5–S8]; off [S4]<br>U290.1 3V8_IN_D: 3.645…3.885 V [S1–S3,S5–S8]; off [S4]<br>U300.1 3V8_IN_CMP: 3.645…3.885 V [S1–S3,S5–S8]; off [S4]<br>U310.1 3V8_IN_ADC: 3.645…3.885 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 5: **OUT** | family 0.8–5.5 V; fixed 3.3 V or 1.8 V; abs min(6.5 V,VIN+0.3 V) | U260.5 3V3_PLL_RX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U270.5 3V3_PLL_TX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U280.5 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U290.5 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U300.5 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U310.5 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

##### LM27761 — U340

Maker source: `project/datasheets/ti/lm27761.pdf`; direct citations: TI LM27761 PDF p.3 pin functions; p.4 §§5.1, 5.3; p.5 Table 5.5.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 1: **VIN** | 2.7…5.5 V; abs max 5.8 V | U340.1 3V8_IN_NEG: 3.645…3.885 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 4: **VOUT** | regulated −5 to −1.5 V; abs \|GND−VOUT\| 5.8 V; 250 mA recommended | U340.4 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5] | PASS (all powered states; off-state interfaces reviewed) |
| 3: **CPOUT** | unregulated inverted pump output; 4.7 µF to GND; continuous output current abs 300 mA | CP_NEG: about −VIN less pump loss; local 4.7 µF<br>citation: TI LM27761 pp.3–5 | PASS at 84 mA |
| 8: **C1+** | flying-capacitor terminal; 1 µF to C1−; switching node, not a DC rail | CP_C1P: 1 µF to CP_C1N<br>citation: TI LM27761 p.3 pin functions; p.1 typical application | PASS |
| 7: **C1-** | flying-capacitor terminal; 1 µF to C1+; switching node, not a DC rail | CP_C1N: 1 µF to CP_C1P<br>citation: TI LM27761 p.3 pin functions; p.1 typical application | PASS |

##### SN74AXC8T245 — U400

Maker source: `project/datasheets/ti/sn74axc8t245.pdf`; direct citations: TI SN74AXC8T245 PDF pp.2–3 pin functions; p.4 §5.1; p.5 §5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 1: **VCCA** | 0.65…3.6 V; abs max 4.2 V | U400.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5] | PASS (all powered states; off-state interfaces reviewed) |
| 23, 24: **VCCB** | 0.65…3.6 V; abs max 4.2 V | U400.23 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U400.24 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

##### SN74LVC1G06 — U401, U795, U1210

Maker source: `project/datasheets/ti/sn74lvc1g06.pdf`; direct citations: TI SCES295AB PDF p.3 pin functions; p.4 §5.1; p.5 §5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 5: **VCC** | 1.65…5.5 V; abs max 6.5 V | U401.5 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U795.5 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1210.5 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

##### SN74LVC138A — U402

Maker source: `project/datasheets/ti/sn74lvc138a.pdf`; direct citations: TI SN74LVC138A PDF p.4 pin functions; p.5 §5.1; p.6 §5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 16: **VCC** | 1.65…3.6 V; abs max 6.5 V | U402.16 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

##### SN74LVC2G04 — U403

Maker source: `project/datasheets/ti/sn74lvc2g04.pdf`; direct citations: TI SN74LVC2G04 PDF p.3 pin functions; p.4 §§5.1, 5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 5: **VCC** | 1.65…5.5 V; abs max 6.5 V | U403.5 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

##### SN74AXC1T45 — U405, U407, U1100, U1110, U1120, U1130, U1140, U1150

Maker source: `project/datasheets/ti/sn74axc1t45.pdf`; direct citations: TI SN74AXC1T45 PDF p.3 pin functions; p.4 §5.1; p.5 §5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 1: **VCCA** | 0.65…3.6 V; abs max 4.2 V | U405.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U407.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U1100.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U1110.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U1120.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U1130.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U1140.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U1150.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5] | PASS (all powered states; off-state interfaces reviewed) |
| 6: **VCCB** | 0.65…3.6 V; abs max 4.2 V | U405.6 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U407.6 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1100.6 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1110.6 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1120.6 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1130.6 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1140.6 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1150.6 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

##### MAX2871 — U500, U520

Maker source: `project/datasheets/rf/max2871.pdf`; direct citations: ADI MAX2871 Rev.4 PDF p.2 Absolute Maximum/DC Electrical; pp.11–12 pin descriptions.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 6: **VCC_CP** | 3.0…3.6 V; abs max 3.9 V | U500.6 3V3_PLL_RX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U520.6 3V3_PLL_TX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 10: **VCC_PLL** | 3.0…3.6 V; abs max 3.9 V | U500.10 3V3_PLL_RX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U520.10 3V3_PLL_TX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 16: **VCC_RF** | 3.0…3.6 V; abs max 3.9 V | U500.16 3V3_PLL_RX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U520.16 3V3_PLL_TX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 17: **VCC_VCO** | 3.0…3.6 V; abs max 3.9 V | U500.17 3V3_PLL_RX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U520.17 3V3_PLL_TX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 28: **VCC_DIG** | 3.0…3.6 V; abs max 3.9 V | U500.28 3V3_PLL_RX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U520.28 3V3_PLL_TX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 32: **VCC_SD** | 3.0…3.6 V; abs max 3.9 V | U500.32 3V3_PLL_RX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U520.32 3V3_PLL_TX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 19: **NOISE_FILT** | VCO noise decoupling, 1 µF required; all other pins: −0.3 V to VCC+0.3 V | U500.19 NF_RX: local bias/reference net; U520.19 NF_TX: local bias/reference net<br>citation: ADI MAX2871 p.2 Absolute Maximum; p.12 pin description | PASS; local 1 µF |
| 23: **BIAS_FILT** | VCO bias decoupling, 1 µF required; all other pins: −0.3 V to VCC+0.3 V | U500.23 BF_RX: local bias/reference net; U520.23 BF_TX: local bias/reference net<br>citation: ADI MAX2871 pp.2,12 | PASS; local 1 µF |
| 24: **REG** | reference-voltage compensation/internal bias node, 1 µF required; no output range or downstream pin published; all other pins: −0.3 V to VCC+0.3 V | U500.24 REG_RX: local bias/reference net; U520.24 REG_TX: local bias/reference net<br>citation: ADI MAX2871 pp.2,12 | PASS; local 1 µF; not model-checked |
| 22: **RSET** | external resistor sets charge-pump current; 5.1 kΩ fitted; all other pins: −0.3 V to VCC+0.3 V | U500.22 RSET_RX: local bias/reference net; U520.22 RSET_TX: local bias/reference net<br>citation: ADI MAX2871 pp.2,12 pin description | PASS; R503/R523 to GND |

##### 25 MHz TCXO, TC32H4 — Y600

Maker source: `project/datasheets/rf/tcxo25.pdf`; direct citations: TXC TC32H4 PDF p.1 PRODUCT SPECIFICATIONS.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 4: **VCC** | 3.3 V nominal option; no tolerance or absolute maximum stated | Y600.4 3V3_PLL_TX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | NOMINAL PASS ONLY (P7): tolerance/abs max unavailable |

##### 25 MHz VCXO, SX3V — Y610

Maker source: `project/datasheets/rf/vcxo25.pdf`; direct citations: SCTF SX3V PDF p.3 item 3; p.4 pad functions.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 4: **VDD** | 3.3 V ±10%; no absolute maximum stated | Y610.4 3V3_PLL_RX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

##### TLV3801 — U650, U900, U901, U902, U903, U904, U905, U906, U907, U908, U1000, U1010, U1020, U1030, U1040, U1050, U1060

Maker source: `project/datasheets/rf/tlv3801.pdf`; direct citations: TI TLV3801 PDF p.3 pin functions; p.5 §§6.1, 6.4.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 6, 7: **VCC** | VCC−VEE 2.7–5.25 V; split VCC−GND 2.4–5.25 V; abs both 5.5 V | U650.6 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U650.7 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U900.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U900.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U901.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U901.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U902.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U902.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U903.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U903.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U904.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U904.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U905.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U905.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U906.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U906.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U907.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U907.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U908.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U908.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U1000.6 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1000.7 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1010.6 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1010.7 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1020.6 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1020.7 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1030.6 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1030.7 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1040.6 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1040.7 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1050.6 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1050.7 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1060.6 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1060.7 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5] | PASS (all powered states; off-state interfaces reviewed) |
| 3: **VEE** | VEE≤GND; same pair specifications; abs pair voltages 5.5 V | U650.3 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U900.3 GND: 0 V [S1–S8]<br>U901.3 GND: 0 V [S1–S8]<br>U902.3 GND: 0 V [S1–S8]<br>U903.3 GND: 0 V [S1–S8]<br>U904.3 GND: 0 V [S1–S8]<br>U905.3 GND: 0 V [S1–S8]<br>U906.3 GND: 0 V [S1–S8]<br>U907.3 GND: 0 V [S1–S8]<br>U908.3 GND: 0 V [S1–S8]<br>U1000.3 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1010.3 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1020.3 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1030.3 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1040.3 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1050.3 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1060.3 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5] | PASS (all powered states; off-state interfaces reviewed) |

##### OPA2388 — U652, U635, U1001, U1041, U1021, U1061

Maker source: `project/datasheets/ti/opa2388.pdf`; direct citations: TI OPA2388 PDF p.5 pin functions; p.6 §§6.1, 6.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 8: **V+** | (V+)−(V−): 2.5–5.5 V single, ±1.25–±2.75 V dual; abs 6 V (±3 V) | U652.8 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U635.8 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1001.8 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1041.8 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1021.8 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1061.8 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5] | PASS (all powered states; off-state interfaces reviewed) |
| 4: **V-** | negative terminal of the same VS specification; abs ±3 V dual | U652.4 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U635.4 GND: 0 V [S1–S8]<br>U1001.4 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1041.4 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1021.4 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1061.4 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5] | PASS (all powered states; off-state interfaces reviewed) |

##### SN65LVDT2 — U651

Maker source: `project/datasheets/ti/sn65lvds2.pdf`; direct citations: TI SN65LVDS1/2/LVDT2 PDF p.4 Table 5-2; p.4 §§6.1, 6.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 1: **VCC** | 2.4…3.6 V; abs max 4 V | U651.1 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

##### SN74LVC1G3157 — U660

Maker source: `project/datasheets/ti/sn74lvc1g3157.pdf`; direct citations: TI SN74LVC1G3157 PDF p.3 pin functions; p.5 §5.1; p.6 §5.4.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 5: **VCC** | 1.65…5.5 V; abs max 6 V | U660.5 3V3_PLL_TX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

##### SN74LVC1G17-Q1 — U670, U665, U615

Maker source: `project/datasheets/ti/sn74lvc1g17.pdf`; direct citations: TI SN74LVC1G17-Q1 PDF p.3 pin functions; p.4 §5.1; p.5 §5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 5: **VCC** | 1.65…5.5 V; abs max 6.5 V | U670.5 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U665.5 3V3_PLL_TX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U615.5 3V3_PLL_RX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

##### CDCLVD1204 — U640

Maker source: `project/datasheets/ti/cdclvd1204.pdf`; direct citations: TI SCAS898C PDF p.3 pin functions; p.4 §§5.1, 5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 5: **VCC** | 2.375…2.625 V; abs max 2.8 V | U640.5 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5] | PASS rail; OFF-STATE INPUT FAILURE (P2) |
| 8: **VAC_REF** | internal bias output 1.10–1.35 V at 100 µA; 0.1 µF recommended; output abs −0.2 V to VCC+0.2 V | VAC_REF: feeds INN0/INN1, C642 and two 68.1 Ω terminations<br>citation: TI SCAS898C p.3 pin functions; p.4 §5.1; p.6 Table 5.5 | PASS when powered; P2 when off |

##### DAC8551 — U620

Maker source: `project/datasheets/ti/dac8551.pdf`; direct citations: TI DAC8551 PDF p.3 pin functions; p.4 §§6.1, 6.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 1: **VDD** | 2.7…5.5 V; abs max 6 V | U620.1 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 2: **VREF** | external reference 0…VDD; input abs −0.3…6 V | VREF_VC: 100 Ω to 3V3_A and 1 µF to GND<br>citation: TI DAC8551 pp.3–4 §§6.1, 6.3 | PASS |

##### TS5A3159A — U630, U638

Maker source: `project/datasheets/ti/ts5a3159.pdf`; direct citations: TI SCDS200F PDF p.3 pin functions; p.4 §§6.1, 6.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 5: **V+** | 1.65…5.5 V; abs max 6.5 V | U630.5 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U638.5 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

##### 80 MHz 1.8 V — Y690

Maker source: `project/datasheets/rf/osc80/txc_7x_series_cmos_xo_revA_2023-11-27_C5203597.pdf`; direct citations: TXC 7X Rev.A PDF p.1 Table 1; p.3 PAD FUNCTION.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 4: **VDD** | 1.62…1.98 V; abs not stated | Y690.4 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4] | PASS operating; ABS MAX UNKNOWN (P5) |

##### ADL5375-05 — U740

Maker source: `project/datasheets/rf/adl5375.pdf`; direct citations: ADI ADL5375 Rev.D PDF p.6 Table 1; p.7 Table 2; p.8 Table 3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 18: **VPS1** | 4.75…5.25 V; abs max 5.5 V | U740.18 5V0_TX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8] | PASS (all powered states; off-state interfaces reviewed) |
| 24: **VPS2** | 4.75…5.25 V; abs max 5.5 V | U740.24 5V0_TX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8] | PASS (all powered states; off-state interfaces reviewed) |

##### PE43711 — U750, U820

Maker source: `project/datasheets/rf/pe43711.pdf`; direct citations: pSemi PE43711 PDF p.2 Table 1; p.3 Table 2; p.24 pinout.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 2: **VDD** | 2.3…5.5 V; abs max 5.5 V | U750.2 3V3_PLL_TX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U820.2 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

##### PMA3-83LN+ — U760, U810, U830

Maker source: `project/datasheets/rf/pma3_83ln.pdf`; direct citations: Mini-Circuits PMA3-83LN+ PDF p.2 Electrical Specifications/Absolute Maximum; p.3 pad description.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 8: **RF-OUT & DC-IN** | +5 V and +6 V operating points (not a guaranteed continuous range); abs +7 V | U760.8 TX_D_OUT: 5.292…5.658 V [S1–S3,S5–S8]; off [S4]<br>U810.8 RX_L_OUT: 5.292…5.658 V [S1–S3,S5–S8]; off [S4]<br>U830.8 RX_G_OUT: 5.292…5.658 V [S1–S3,S5–S8]; off [S4] | CONDITIONAL (P4): safe below abs max; intermediate-voltage performance not guaranteed |

##### PMA3-83MP+ — U770

Maker source: `project/datasheets/rf/pma3_83mp.pdf`; direct citations: Mini-Circuits PMA3-83MP+ PDF p.2 Electrical Specifications/Absolute Maximum; p.3 pad description.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 8: **RF-OUT & VDD** | 7.6…8.4 V; abs max 9 V | U770.8 TX_P_OUT: 7.820…8.160 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 12: **Iadj** | characterized at 1.7 V; 115 µA typical; abs 2.0 V | PA_IADJ: 3.48 kΩ to 8V0_PA, 1 kΩ to GND; ≈1.656–1.732 V loaded<br>citation: Mini-Circuits PMA3-83MP+ p.2 Electrical Specifications/Absolute Maximum | PASS |

##### SKY13370-374LF — U780

Maker source: `project/datasheets/rf/sky13370.pdf`; direct citations: Skyworks SKY13370-374LF PDF p.2 Tables 1–2; p.3 Table 3; p.5 Table 4.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 1: **V1** | control-only GaAs switch: high 1.8–5.0 V, low 0–0.2 V; no VDD pin; control abs 6 V | U780.1 ST_V1: local bias/reference net<br>citation: Skyworks SKY13370-374LF p.2 Tables 1–2; p.3 Table 3; p.5 Table 4 | PASS: 3V3_D controls; no supply pin omitted |
| 3: **V2** | control-only GaAs switch: high 1.8–5.0 V, low 0–0.2 V; no VDD pin; control abs 6 V | U780.3 ST_V2: local bias/reference net<br>citation: Skyworks SKY13370-374LF p.2 Tables 1–2; p.3 Table 3; p.5 Table 4 | PASS: 3V3_D controls; no supply pin omitted |

##### AD8317 — U790, U840

Maker source: `project/datasheets/rf/ad8317.pdf`; direct citations: ADI AD8317 Rev.D PDF p.4 Table 1; p.5 Table 2; p.6 Table 3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 7: **VPOS** | 3.0…5.5 V; abs max 5.7 V | U790.7 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U840.7 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 6: **TADJ** | ground-referenced resistor; 500 Ω recommended at 5.8 GHz; disable threshold is VPOS−0.4 V when open; no separate abs row | U790.6 U790_TADJ: local bias/reference net; U840.6 U840_TADJ: local bias/reference net<br>citation: ADI AD8317 p.4 Table 1; p.6 Table 3; p.12 Table 4 | PASS: 499 Ω to GND |

##### ADL5380 — U850

Maker source: `project/datasheets/rf/adl5380.pdf`; direct citations: ADI ADL5380 Rev.C PDF p.3 Table 1; p.5 Table 2; p.6 Table 3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 6: **VCC1** | 4.75…5.25 V; abs max 5.5 V | U850.6 5V0_RX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8] | PASS (all powered states; off-state interfaces reviewed) |
| 13: **VCC2** | 4.75…5.25 V; abs max 5.5 V | U850.13 5V0_RX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8] | PASS (all powered states; off-state interfaces reviewed) |
| 24: **VCC3** | 4.75…5.25 V; abs max 5.5 V | U850.24 5V0_RX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8] | PASS (all powered states; off-state interfaces reviewed) |
| 19: **ADJ** | open selects default bias/common mode; optional resistor to VS or GND; no separate ADJ abs entry | open (unconnected U850 pin 19)<br>citation: ADI ADL5380 p.6 Table 3; p.21 Table 4 | PASS: documented open condition |

##### THS4541 — U860, U870

Maker source: `project/datasheets/rf/ths4541.pdf`; direct citations: TI SLOS375B PDF p.3 pin functions; p.4 §§6.1, 6.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 10: **Vs+** | (Vs+)−(Vs−): 2.7–5.4 V; abs 5.5 V | U860.10 5V0_A: 5.023…5.176 V [S1–S3,S5–S7]; off [S4,S8]<br>U870.10 5V0_A: 5.023…5.176 V [S1–S3,S5–S7]; off [S4,S8] | PASS (all powered states; off-state interfaces reviewed) |
| 5: **Vs-** | negative terminal of the same total-supply specification; abs total 5.5 V | U860.5 GND: 0 V [S1–S8]<br>U870.5 GND: 0 V [S1–S8] | PASS (all powered states; off-state interfaces reviewed) |
| 7: **Vocm** | Vocm from Vs−+0.91 V to Vs+−1.1 V; 0.1 µF decoupling; pin abs Vs−−0.5 V to Vs++0.5 V | U860.7 I_VOCM: local bias/reference net; U870.7 Q_VOCM: local bias/reference net<br>citation: TI SLOS375B p.4 §6.1; p.33 §8.1; p.37 §8.4.1.1 | PASS: VMID ≈2.4 V through 1 kΩ |

##### AD9251-80 — U910

Maker source: `project/datasheets/rf/ad9251.pdf`; direct citations: ADI AD9251 Rev.C PDF p.4 Table 1; p.10 Table 6; pp.11–12 Table 8.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 49, 50, 53, 54, 59, 60, 63, 64: **AVDD** | 1.7…1.9 V (nom 1.8 V); abs max 2 V | U910.49 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4]<br>U910.50 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4]<br>U910.53 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4]<br>U910.54 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4]<br>U910.59 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4]<br>U910.60 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4]<br>U910.63 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4]<br>U910.64 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 10, 19, 28, 37: **DRVDD** | 1.7…3.6 V; abs max 3.9 V | U910.10 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U910.19 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U910.28 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U910.37 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5] | PASS (all powered states; off-state interfaces reviewed) |
| 55: **VREF** | internal reference output 0.981–1.005 V in 1 V mode; abs −0.3 V to AVDD+0.2 V | ADC_VREF: 1 µF + 100 nF to GND<br>citation: ADI AD9251 p.4 Table 1; p.10 Table 6; p.23 §Voltage Reference | PASS |
| 56: **SENSE** | GND selects fixed internal 1.0 V reference; abs −0.3 V to AVDD+0.2 V | U910.56 GND: 0 V [S1–S8]<br>citation: ADI AD9251 p.10 Table 6; p.23 Table 10 | PASS |
| 57: **VCM** | internal common-mode output, nominal 0.9 V; 0.1 µF decoupling; abs −0.3 V to AVDD+0.2 V | ADC_VCM: 100 nF to GND<br>citation: ADI AD9251 p.4 Table 1; p.10 Table 6; p.12 Table 8; p.35 layout | PASS |
| 58: **RBIAS** | 10 kΩ 1% to GND sets master bias current; abs −0.3 V to AVDD+0.2 V | ADC_RBIAS: R950 10 kΩ to GND<br>citation: ADI AD9251 p.10 Table 6; p.12 Table 8; p.35 RBIAS guidance | PASS |

##### DAC60508Z — U930, U931, U932

Maker source: `project/datasheets/ti/dac60508.pdf`; direct citations: TI SLASEL1D PDF pp.5–6 pin functions; p.6 §§7.1, 7.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 7: **VDD** | 2.7…5.5 V; abs max 6 V | U930.7 5V0_A: 5.023…5.176 V [S1–S3,S5–S7]; off [S4,S8]<br>U931.7 5V0_A: 5.023…5.176 V [S1–S3,S5–S7]; off [S4,S8]<br>U932.7 5V0_A: 5.023…5.176 V [S1–S3,S5–S7]; off [S4,S8] | PASS (all powered states; off-state interfaces reviewed) |
| 16: **VIO** | 1.7…5.5 V; abs max 6 V | U930.16 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U931.16 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U932.16 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 1: **REF** | internal 2.5 V reference output; ≥150 nF; gain=2 requires VDD≥5.0 V; abs −0.3 V to VDD+0.3 V | U930.1 DAC_REF0: local bias/reference net; U931.1 DAC_REF1: local bias/reference net; U932.1 DAC_REF2: local bias/reference net<br>citation: TI SLASEL1D p.6 §§7.1, 7.3; p.23 §8.3.2 | PASS: local 1 µF; VDD≥5.023 V before small copper drop |

##### LMG1025-Q1 — U1101, U1111, U1121, U1131, U1141, U1151

Maker source: `project/datasheets/rf/lmg1025.pdf`; direct citations: TI SNOSD74C PDF p.3 pin functions; p.4 §§5.1, 5.3; p.5 Table 5.5.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 3: **VDD** | 4.75…5.25 V (nom 5 V); abs max 5.75 V | U1101.3 5V0_OUT: 4.905…5.055 V [S1–S3,S5–S8]; off [S4]<br>U1111.3 5V0_OUT: 4.905…5.055 V [S1–S3,S5–S8]; off [S4]<br>U1121.3 5V0_OUT: 4.905…5.055 V [S1–S3,S5–S8]; off [S4]<br>U1131.3 5V0_OUT: 4.905…5.055 V [S1–S3,S5–S8]; off [S4]<br>U1141.3 5V0_OUT: 4.905…5.055 V [S1–S3,S5–S8]; off [S4]<br>U1151.3 5V0_OUT: 4.905…5.055 V [S1–S3,S5–S8]; off [S4] | PASS rail; IN− SEQUENCING FAILURE (P1) |

##### TCA4307 — U1205

Maker source: `project/datasheets/ti/tca4307.pdf`; direct citations: TI TCA4307 PDF p.3 pin functions; p.4 §§5.1, 5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 8: **VCC** | 2.3…5.5 V; abs max 7 V | U1205.8 3P3VAUX: 3.135…3.465 V [S1–S4,S6–S8]; off [S5] | PASS (all powered states; off-state interfaces reviewed) |

##### TCA6408A — U1200, U1201

Maker source: `project/datasheets/ti/tca6408a.pdf`; direct citations: TI SCPS192E PDF p.4 pin functions; p.5 §§6.1, 6.3; p.31 §10.1.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 15: **VCCI** | 1.65…5.5 V; abs max 6.5 V | U1200.15 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1201.15 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 14: **VCCP** | 1.65…5.5 V; abs max 6.5 V | U1200.14 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1201.14 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

##### TCA9555 — U1202

Maker source: `project/datasheets/ti/tca9555.pdf`; direct citations: TI TCA9555 PDF p.4 pin functions; p.5 §§7.1, 7.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 21: **VCC** | 1.65…5.5 V; abs max 6 V | U1202.21 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

##### ADS7953 — U1220

Maker source: `project/datasheets/ti/ads7953.pdf`; direct citations: TI SLAS605C PDF pp.7–9 pin functions; p.10 §§7.1, 7.3; p.13 external reference.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 21, 32: **+VA** | 2.7…5.25 V; abs max 7 V | U1220.21 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1220.32 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 28: **+VBD** | 1.7 V to +VA (the analog supply must always be ≥ digital); abs max 7 V | U1220.28 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | FAIL (P10): independent rails allow +VBD 3.366 V > +VA 3.234 V |
| 31: **REFP** | external reference 2.0–3.0 V; supply/reference circuitry abs limits in §7.1; input current ±10 mA | TEL_REF: 10 Ω to 2V5 and 10 µF to GND<br>citation: TI SLAS605C p.10 §§7.1, 7.3; p.13 external reference | PASS when 2V5 on; conversion invalid with reference off |
| 30: **REFM** | reference ground input; GND potential | U1220.30 GND: 0 V [S1–S8]<br>citation: TI SLAS605C pp.7–9 pin functions | PASS |

### 5.2 Every differential-pair polarity, connector to chip

- **N:** `build/model.json` and `hardware/checks/netlist.net`, followed by pin function through every series element on the stated path.
- **B:** committed `HEAD:hardware/CostasLink-FMC.kicad_pcb`, parsed independently by `work/pair_polarity/trace_pairs.py`. All **2,766** expected pad mappings match; all 16 TX array legs match. The pre-existing working-tree board has the same pad/net assignments despite an origin shift.
- **C:** `build/fmc_carriers.json` and all five XDC files checked independently by `check_fmc.py`; used P/N, balls, same-pair banks, clock capability, and I/O standards have zero errors. ZCU102 was additionally checked directly against UG1182 and its rev-1.0 schematic by `check_zcu102.py`.
- **F:** firmware/RTL evidence. Only direct `IBUFDS`/`OBUFDS` use in the timing placeholder exists; no production ADC correction was found.
- Pin numbers below are component pad numbers, not merely symbol-pin names. “P>N” means the FPGA's normal differential input reads logic high.

| Code | Actual maker/carrier PDF evidence (PDF page, figure/table/section) |
|---|---|
| E1 | MAX2871 Rev. 4: p. 11, Pin Configuration/Pin Description (RFOUTA_P=12, RFOUTA_N=13); p. 16, RFOUTA±/RFOUTB± (required pull-ups and unused-B connection). |
| E2 | ADL5380 Rev. C: p. 6, Figure 2/Table 3 (IHI=3, ILO=4, QLO=15, QHI=16, LOIP=9, LOIN=10, RFIN=21, RFIP=22). |
| E3 | ADL5375 Rev. D: p. 8, Figure 2/Table 3 (LOIP=3, LOIN=4, QBBN=9, QBBP=10, IBBP=21, IBBN=22). |
| E4 | TLV3801 SNOSDD7C: p. 3, Figure 5-1/Table 5-1 (OUT−=1, IN−=4, IN+=5, OUT+=8). |
| E5 | THS4541 SLOS375B: p. 3, Figure 5-2 for the **RUN** package (OUT−=1, IN+=4, IN−=6, OUT+=9); p. 35, Theory of Operation, RUN feedback connections. Table 5-1's numbers are for RGT and were not misapplied. |
| E6 | AD9251 Rev. C: p. 8, Figure 3 (interleaved A/B on A outputs); p. 11, Figure 5/Table 8 (clock, DCO, and digital pins); p. 12, Table 8 continued (VIN pins); p. 25, Figure 54 (single-ended CMOS clock); p. 33, Table 16 (register 0x14 output mode/interleave/invert). |
| E7 | SN65LVDT2 SLLS373M: pp. 3–4, package drawing/Table 5-2 (A=3, B=4, R=5 and LVDT termination); p. 6, §6.6 (receiver thresholds and 90/111/132 Ω internal termination). |
| E8 | CDCLVD1204 SCAS898C: p. 3, Figure 4-1/Table 4-1 (INP1=3, INN1=4, INP0=6, INN0=7, OUTP0=9, OUTN0=10); p. 11, Table 7-1 (input selection). |
| E9 | SN74LVC1G3157 SCES424O: p. 3, Figure 4-2/Table 4-1 (B2=1, B1=3, A=4, S=6); p. 18, Table 7-1 (S low=B1, high=B2). |
| E10 | OPA2388 SBOS777D: p. 5, Figure 5-3/Pin Functions (OUT A=1, −IN A=2, +IN A=3). |
| E11 | SN74AXC1T45 SCES882E: p. 3, Figure 4-1/Table 4-1 (A=3, B=4, DIR=5); p. 18, Table 7-1 (noninverting direction control). SN74AXC8T245 SCES875C: p. 2 pin table; p. 20, Table 7-1. |
| E12 | AMD UG1182 v1.7: p. 116, Figure A-1 (VITA 57.1 grid); pp. 96–104, Tables 3-44–3-48 (HPC0/J5) and 3-49–3-53 (HPC1/J4). Rev-1.0 schematic resolves the two clipped guide cells. AR68050 pp. 1–2 records rev-D/remap differences. |
| E13 | AMD UG471: pp. 91–94, LVDS/LVDS_25 and Tables 1-43/1-44 (HR 2.5 V with internal termination). UG571: pp. 121–123 and Tables 1-54/1-55 (HP 1.8 V, `DIFF_TERM_ADV=TERM_100`). |
| E14 | DS187: p. 12, Table 13; DS191: p. 14, Table 14 (HR LVDS_25 input common mode 0.3–1.5 V and 100–600 mV differential). DS925: p. 23, Table 24 (HP 1.8 V, DC input common mode 0.3–1.425 V). TLV3801's ranges fit these receivers. |

#### Pair tables

##### 1. Window and sign comparators: nine true FMC LVDS pairs

Arm paths used below, including every series resistor:

- **I+:** U860.9 `I_AMPP` → R865.1–2 (22 Ω) → `I_OUTP`. **I−:** U860.1 `I_AMPN` → R866.1–2 (22 Ω) → `I_OUTN`.
- **Q+:** U870.9 `Q_AMPP` → R875.1–2 → `Q_OUTP`. **Q−:** U870.1 `Q_AMPN` → R876.1–2 → `Q_OUTN`.
- Each listed DAC-to-threshold resistor is 1 kΩ and ends at comparator pin 5 (IN+); the analog arm is on pin 4 (IN−). There are no series elements between the LVDS output pins and J101.

| Pair | Analog source and threshold | P leg, source pin/net → destination | N leg, source pin/net → destination | Intended/actual sign and firmware effect | Evidence | Verdict |
|---|---|---|---|---|---|---|
| IW1 | I−→U900.4; U930.2→R900.1–2→`TH_IW1_F`→U900.5 | U900.1 OUT−—`IW1_P`→J101.G6, LA00_P | U900.8 OUT+—`IW1_N`→J101.G7, LA00_N | P>N iff `I_OUTN>TH_IW1`; double swap preserves above-threshold logic; ordinary IBUFDS, no inversion | E2/E4/E5,N,B,C,F | PASS—intentional double swap |
| IW2 | I−→U901.4; U930.3→R902.1–2→`TH_IW2_F`→U901.5 | U901.1 OUT−—`IW2_P`→J101.H7, LA02_P | U901.8 OUT+—`IW2_N`→J101.H8, LA02_N | Same, versus `TH_IW2` | E2/E4/E5,N,B,C,F | PASS—intentional double swap |
| IW3 | I+→U902.4; U930.4→R904.1–2→`TH_IW3_F`→U902.5 | U902.1 OUT−—`IW3_P`→J101.D8, LA01_P | U902.8 OUT+—`IW3_N`→J101.D9, LA01_N | P>N iff `I_OUTP>TH_IW3`; no firmware inversion | E2/E4/E5,N,B,C,F | PASS—intentional double swap |
| IW4 | I+→U903.4; U930.5→R906.1–2→`TH_IW4_F`→U903.5 | U903.1 OUT−—`IW4_P`→J101.G9, LA03_P | U903.8 OUT+—`IW4_N`→J101.G10, LA03_N | Same, versus `TH_IW4` | E2/E4/E5,N,B,C,F | PASS—intentional double swap |
| QW1 | Q−→U904.4; U930.8→R908.1–2→`TH_QW1_F`→U904.5 | U904.1 OUT−—`QW1_P`→J101.D11, LA05_P | U904.8 OUT+—`QW1_N`→J101.D12, LA05_N | P>N iff `Q_OUTN>TH_QW1`; no firmware inversion | E2/E4/E5,N,B,C,F | PASS—intentional double swap |
| QW2 | Q−→U905.4; U930.9→R910.1–2→`TH_QW2_F`→U905.5 | U905.1 OUT−—`QW2_P`→J101.G12, LA08_P | U905.8 OUT+—`QW2_N`→J101.G13, LA08_N | Same, versus `TH_QW2` | E2/E4/E5,N,B,C,F | PASS—intentional double swap |
| QW3 | Q+→U906.4; U930.10→R912.1–2→`TH_QW3_F`→U906.5 | U906.1 OUT−—`QW3_P`→J101.H13, LA07_P | U906.8 OUT+—`QW3_N`→J101.H14, LA07_N | P>N iff `Q_OUTP>TH_QW3`; no firmware inversion | E2/E4/E5,N,B,C,F | PASS—intentional double swap |
| QW4 | Q+→U907.4; U930.11→R914.1–2→`TH_QW4_F`→U907.5 | U907.1 OUT−—`QW4_P`→J101.D14, LA09_P | U907.8 OUT+—`QW4_N`→J101.D15, LA09_N | Same, versus `TH_QW4` | E2/E4/E5,N,B,C,F | PASS—intentional double swap |
| SGN_I | I+→U908.4; U931.2→R916.1–2→`TH_SGN_I_F`→U908.5 | U908.1 OUT−—`SGN_I_P`→J101.H10, LA04_P | U908.8 OUT+—`SGN_I_N`→J101.H11, LA04_N | At mid-threshold, P>N means I>0. A common LO reversal flips this bit until phase convention is restored | E2/E4/E5,N,B,C,F | PASS wired; see PP-04 |

The lower-window N-leg senses (`I_OUTN`, `Q_OUTN`) intentionally describe the negative half of each differential arm; this is not an output-pair error. Threshold order and DAC channel assignment also match.

##### 2. Seven single-threshold inputs: true FMC LVDS pairs

Each analog path is `jack → R(x0) → TAP → R(x0+2) → comparator pin 4`; R(x0+1) is the switchable termination branch, not a hidden pair swap. The listed R(x0+8) is positive-feedback from the N output to threshold pin 5, not a series element to J101. IN0/1, IN2/3, and IN4/5 analog links only change termination for differential-jack use; they do not exchange the FPGA pairs.

| Pair | Analog source path to IN− (pin 4), feedback | P leg | N leg | Sign consequence / firmware | Evidence | Verdict |
|---|---|---|---|---|---|---|
| IN0 | J1000→R1000.1–2→`IN0_TAP`→R1002.1–2→U1000.4; R1008.1–2 to U1000.5 | U1000.1 OUT−—`IN0_P`→J101.D20, LA17_P | U1000.8 OUT+—`IN0_N`→J101.D21, LA17_N | P>N when jack signal exceeds threshold; direct IBUFDS | E4,N,B,C,F | PASS—intentional double swap |
| IN1 | J1010→R1010.1–2→`IN1_TAP`→R1012.1–2→U1010.4; R1018.1–2 to U1010.5 | U1010.1 OUT−—`IN1_P`→J101.C22, LA18_P | U1010.8 OUT+—`IN1_N`→J101.C23, LA18_N | Same | E4,N,B,C,F | PASS—intentional double swap |
| IN2 | J1020→R1020.1–2→`IN2_TAP`→R1022.1–2→U1020.4; R1028.1–2 to U1020.5 | U1020.1 OUT−—`IN2_P`→J101.H19, LA15_P | U1020.8 OUT+—`IN2_N`→J101.H20, LA15_N | Same; 1-pps assignment does not change polarity | E4,N,B,C,F | PASS—intentional double swap |
| IN3 | J1030→R1030.1–2→`IN3_TAP`→R1032.1–2→U1030.4; R1038.1–2 to U1030.5 | U1030.1 OUT−—`IN3_P`→J101.G18, LA16_P | U1030.8 OUT+—`IN3_N`→J101.G19, LA16_N | Same | E4,N,B,C,F | PASS—intentional double swap |
| IN4 | J1040→R1040.1–2→`IN4_TAP`→R1042.1–2→U1040.4; R1048.1–2 to U1040.5 | U1040.1 OUT−—`IN4_P`→J101.G33, LA31_P | U1040.8 OUT+—`IN4_N`→J101.G34, LA31_N | Same; unavailable on ZCU102 J4 by design | E4,N,B,C,F | PASS—intentional double swap |
| IN5 | J1050→R1050.1–2→`IN5_TAP`→R1052.1–2→U1050.4; R1058.1–2 to U1050.5 | U1050.1 OUT−—`IN5_P`→J101.H34, LA30_P | U1050.8 OUT+—`IN5_N`→J101.H35, LA30_N | Same; unavailable on ZCU102 J4 | E4,N,B,C,F | PASS—intentional double swap |
| IN6 | J1060→R1060.1–2→`IN6_TAP`→R1062.1–2→U1060.4; R1068.1–2 to U1060.5 | U1060.1 OUT−—`IN6_P`→J101.H37, LA32_P | U1060.8 OUT+—`IN6_N`→J101.H38, LA32_N | Same; unavailable on ZCU102 J4 | E4,N,B,C,F | PASS—intentional double swap |

##### 3. Carrier reference clock: one true FMC LVDS pair

| Pair | P path | N path | Intended/actual sign | Evidence | Verdict |
|---|---|---|---|---|---|
| REF_CLK | U640.9 OUTP0—`REF_CLK_P`→J101.H4, CLK0_M2C_P | U640.10 OUTN0—`REF_CLK_N`→J101.H5, CLK0_M2C_N | OUTP/OUTN are not crossed; selected clock's rising-edge sense is preserved. Full input/switch paths are in §6 | E8,N,B,C | PASS |

##### 4. Eight TX FPGA-LVDS pairs through resistor arrays and networks

Common paths after each array (all refs/pins included):

- **I:** `TXI_JP` → R708.1–2 (174 Ω) → `BBIP` → U740.21 IBBP; `TXI_JN` → R710.1–2 → `BBIN` → U740.22 IBBN. R709.1–2/R711.1–2 (124 Ω) are the respective shunts; R712.1–2/R713.1–2 (909 Ω) connect `TRIM_IP`/`TRIM_IN` to the same-sign nodes.
- **Q:** `TXQ_JP` → R728.1–2 → `BBQP` → U740.10 QBBP; `TXQ_JN` → R730.1–2 → `BBQN` → U740.9 QBBN. R729.1–2/R731.1–2 are shunts; R732.1–2/R733.1–2 connect `TRIM_QP`/`TRIM_QN` to the same-sign nodes.

The physical arrays implement isolated legs 1↔8, 2↔7, 3↔6, 4↔5 in `board_input.json` and on every committed PCB pad. **Caveat PP-05:** no YC124 maker PDF is present, so this is a verified design/placed-footprint mapping, not a second maker-document verification.

| Pair | P: J101 → array pins → joined node | N: J101 → array pins → joined node | After array | Intended/actual sign and firmware effect | Evidence | Verdict |
|---|---|---|---|---|---|---|
| TXI0 | J101.G24/LA22_P—`TXI0_P`→RN701.3→6→`TXI_JP` | J101.G25/LA22_N—`TXI0_N`→RN701.4→5→`TXI_JN` | I network | P high raises IBBP−IBBN; positive unit contribution. Direct OBUFDS, no inversion | E3,N,B,C,F | PASS topology; array doc PP-05 |
| TXI1 | J101.D23/LA23_P—`TXI1_P`→RN701.1→8→`TXI_JP` | J101.D24/LA23_N—`TXI1_N`→RN701.2→7→`TXI_JN` | I network | Same | E3,N,B,C,F | PASS topology; array doc PP-05 |
| TXI2 | J101.H28/LA24_P—`TXI2_P`→RN700.3→6→`TXI_JP` | J101.H29/LA24_N—`TXI2_N`→RN700.4→5→`TXI_JN` | I network | Same | E3,N,B,C,F | PASS topology; array doc PP-05 |
| TXI3 | J101.G27/LA25_P—`TXI3_P`→RN700.1→8→`TXI_JP` | J101.G28/LA25_N—`TXI3_N`→RN700.2→7→`TXI_JN` | I network | Same | E3,N,B,C,F | PASS topology; array doc PP-05 |
| TXQ0 | J101.D26/LA26_P—`TXQ0_P`→RN721.3→6→`TXQ_JP` | J101.D27/LA26_N—`TXQ0_N`→RN721.4→5→`TXQ_JN` | Q network | P high raises QBBP−QBBN; direct OBUFDS | E3,N,B,C,F | PASS topology; array doc PP-05 |
| TXQ1 | J101.C26/LA27_P—`TXQ1_P`→RN721.1→8→`TXQ_JP` | J101.C27/LA27_N—`TXQ1_N`→RN721.2→7→`TXQ_JN` | Q network | Same | E3,N,B,C,F | PASS topology; array doc PP-05 |
| TXQ2 | J101.H31/LA28_P—`TXQ2_P`→RN720.3→6→`TXQ_JP` | J101.H32/LA28_N—`TXQ2_N`→RN720.4→5→`TXQ_JN` | Q network | Same | E3,N,B,C,F | PASS topology; array doc PP-05 |
| TXQ3 | J101.G30/LA29_P—`TXQ3_P`→RN720.1→8→`TXQ_JP` | J101.G31/LA29_N—`TXQ3_N`→RN720.2→7→`TXQ_JN` | Q network | Same | E3,N,B,C,F | PASS topology; array doc PP-05 |

Reversing one TX source pair would negate only that pair's unit and corrupt the five-level sum; reversing all four on one axis would mirror that axis. No such reversal is present, and the timing RTL uses direct `OBUFDS(I→O, OB)`.

##### 5. Non-FMC analog/digital differential paths

| Path | Positive-named leg and every intermediate device/pin | Negative-named leg and every intermediate device/pin | Intended/actual polarity and sign consequence | Evidence | Verdict |
|---|---|---|---|---|---|
| REFIN LVDS | U650.1 OUT−—`REFIN_P`→U651.3 A | U650.8 OUT+—`REFIN_N`→U651.4 B; R658 feedback to U650.5 | Sense J650→R650→`REFIN_TAP`→R652→U650.4 IN−. Above threshold gives A>B and U651.5 R high. Double swap, no inversion | E4/E7,N,B | PASS—17th TLV3801, missed by upstream checker |
| LO_RX | U500.12 RFOUTA_P→`RFA_P_RX`; L501 pull-up; C515.1–2→`LO_RX_N`→U850.10 LOIN | U500.13 RFOUTA_N→`RFA_N_RX`; L502; C516.1–2→`LO_RX_P`→U850.9 LOIP | Deliberately crossed. Relative to uncrossed LO it multiplies both demodulated axes by −1; `I×Q` unchanged, absolute sign/window decisions see a half-turn | E1/E2,N,B | PASS intentional swap; PP-04 |
| LO_TX | U520.12 RFOUTA_P→`RFA_P_TX`; L521; C535.1–2→`LO_TX_N`→U740.4 LOIN | U520.13 RFOUTA_N→`RFA_N_TX`; L522; C536.1–2→`LO_TX_P`→U740.3 LOIP | Deliberately crossed; shifts modulated carrier phase 180°, with the same absolute-data caveat | E1/E3,N,B | PASS intentional swap; PP-04 |
| DEM_I→THS | U850.3 IHI→`DEM_IHI_S`→R867.1–2→`DEM_IHI`→R861.1–2→`I_INP`→U860.4 IN+ | U850.4 ILO→`DEM_ILO_S`→R868.1–2→`DEM_ILO`→R860.1–2→`I_INN`→U860.6 IN− | R862 joins U860.6 to U860.9 OUT+; R863 joins U860.4 to U860.1 OUT−. Actual `I_AMPP−I_AMPN=+2(IHI−ILO)`, not inverted. C860–C862 are DNP branches | E2/E5,N,B | PASS |
| DEM_Q→THS | U850.16 QHI→`DEM_QHI_S`→R877.1–2→`DEM_QHI`→R871.1–2→`Q_INP`→U870.4 IN+ | U850.15 QLO→`DEM_QLO_S`→R878.1–2→`DEM_QLO`→R870.1–2→`Q_INN`→U870.6 IN− | R872 joins U870.6 to U870.9; R873 joins U870.4 to U870.1. Actual +2Q. C870–C872 are DNP branches | E2/E5,N,B | PASS |
| THS I→windows/sign | U860.9 OUT+→`I_AMPP`→R865.1–2→`I_OUTP`→U902/903/908 pin 4 IN− | U860.1 OUT−→`I_AMPN`→R866.1–2→`I_OUTN`→U900/901 pin 4 IN− | Noninverted +I to all five comparators; each comparator then applies its own double swap | E4/E5,N,B | PASS |
| THS Q→windows | U870.9 OUT+→`Q_AMPP`→R875.1–2→`Q_OUTP`→U906/907 pin 4 IN− | U870.1 OUT−→`Q_AMPN`→R876.1–2→`Q_OUTN`→U904/905 pin 4 IN− | Noninverted +Q to all four comparators | E4/E5,N,B | PASS |
| ADC channel A | U870.9 `Q_AMPP`→R955.1–2→`ADC_AP`→U910.51 VIN+A | U870.1 `Q_AMPN`→R957.1–2→`ADC_AN`→U910.52 VIN−A | R956/R958 are 124 Ω shunts; C963 is differential. Actual channel A=+Q | E2/E5/E6,N,B | PASS |
| ADC channel B | U860.9 `I_AMPP`→R951.1–2→`ADC_BN`→U910.61 VIN−B | U860.1 `I_AMPN`→R953.1–2→`ADC_BP`→U910.62 VIN+B | R952/R954 shunts; C964 differential. Deliberately turned over: channel B=−I. Firmware must undo it, but none is present | E2/E5/E6,N,B,F | PASS wiring; PP-01 compensation gap |
| Q analog fallback | U870.9 `Q_AMPP`→R635.1–2 (10 kΩ)→`INT_SUM`→U635.2 −IN A | U870.1 `Q_AMPN`→R636.1–2→`INT_REF`→U635.3 +IN A | C636 joins U635.1 OUT A to pin 2; C637 joins `INT_REF` to VMID. U638.4 COM=`INT_SUM`, U638.1 NO=`VC_ANA` is the hold/reset switch. Positive Q drives VC_ANA downward; VCXO control sign must be measured | E2/E5/E10,N,B | PASS topology; analog-loop sign bench-dependent |
| DEM RF balun | T850.2 BAL1→`BAL_1`→C850.1–2→`DEM_RFP`→U850.22 RFIP | T850.3 BAL2→`BAL_2`→C851.1–2→`DEM_RFN`→U850.21 RFIN | T850.1 is unbalanced `RX_DEM`; pin 4 is ground. Reversing balanced RF versus LO is another common half-turn, not an I/Q-only mirror | E2,N,B | Topology PASS; HHM1907B1 phase unverified, PP-05 |

##### 6. Clock input pairs and pseudo-differential clock use

| Path | Full source/switch/series path | Complement or output | Polarity consequence | Evidence | Verdict |
|---|---|---|---|---|---|
| CDCL IN0, TCXO or REFIN | Y600.3 `TCXO_OUT`→U660.3 B1, or U651.5 `REFIN_SQ`→U660.1 B2; U660.6 S chooses B1 low/B2 high. U660.4 A=`REF_TX_SRC`→U665.2 A→U665.4 Y=`CLK0_DRV`→R6400.1–2→`CLK0_LINE`→C6400.1–2→`CLKIN0_P`→U640.6 INP0 | U640.7 INN0=`VAC_REF`; R6402 from `CLKIN0_P` to VAC_REF. Output is REF_CLK in §3 | Analog switch and Schmitt buffer are noninverting. IN_SEL low selects IN0; no P/N exchange | E7/E8/E9,N,B | PASS—single-ended into P with biased N, not a driven differential pair |
| CDCL IN1, VCXO | Y610.3 `VCXO_OUT`→U615.2 A→U615.4 Y=`CLK1_DRV`→R6410.1–2→`CLK1_LINE`→C6410.1–2→`CLKIN1_P`→U640.3 INP1 | U640.4 INN1=`VAC_REF`; R6412 bias. IN_SEL high selects IN1 | Same REF_CLK output polarity; source selection does not invert | E8,N,B | PASS—pseudo-differential input |
| ADC sample clock | Y690.3 `ADC_OSC`→C691.1–2→`ADC_CLKP`→U910.1 CLK+ | U910.2 CLK−=`ADC_CLKN`→C692.1–2→GND | Approved single-ended 1.8 V CMOS topology; CLK+ edge sense not crossed | E6,N,B | PASS—pseudo-differential, not LVDS |
| ADC_DCO at FMC | U910.24 DCOA=`ADC_DCO`→J101.G2, CLK1_M2C_P | J101.G3, CLK1_M2C_N→R101.1–2 (1 kΩ)→GND | Single-ended CMOS clock on P, no driven complement. Interleaved channel identity depends on capture edge | E6,N,B,C | Electrical PASS; capture PP-01 |

Unused CDCL outputs 1–3 are open; MAX2871 RFOUTB_P/N on both synthesizers are tied to their RF supply as the unused-output instructions require. They are not silently omitted used pairs.

##### 7. ADC digital outputs to FMC: CMOS, not LVDS pairs

All eight lines are single-ended CMOS at `DRVDD=VADJ`, interleaved on channel-A pins. Six physical LSBs (D0A–D5A), every B data pin, DCOB, ORA, and ORB are unwired. `ADC_D4…D11` therefore carry chip D6A…D13A, with D13A the MSB. Register 0x14 bit 5 and the shadow-register update are required for the stated interleaved mode; no executable configuration was found.

| ADC source pin/net | FMC destination | Actual content / verdict |
|---|---|---|
| U910.34 D6A—`ADC_D4` | J101.H16, LA11_P | High data bit after six-LSB truncation; mapping PASS (E6,N,B,C) |
| U910.35 D7A—`ADC_D5` | J101.H17, LA11_N | Mapping PASS |
| U910.36 D8A—`ADC_D6` | J101.G15, LA12_P | Mapping PASS |
| U910.38 D9A—`ADC_D7` | J101.G16, LA12_N | Mapping PASS |
| U910.39 D10A—`ADC_D8` | J101.D17, LA13_P | Mapping PASS |
| U910.40 D11A—`ADC_D9` | J101.D18, LA13_N | Mapping PASS |
| U910.41 D12A—`ADC_D10` | J101.C18, LA14_P | Mapping PASS |
| U910.42 D13A—`ADC_D11` | J101.C19, LA14_N | MSB; mapping PASS |
| U910.24 DCOA—`ADC_DCO` | J101.G2, CLK1_M2C_P; G3 pulled low | Single-ended clock, mapping PASS; A=+Q/B=−I edge capture remains PP-01 |

The serial setup path is also pin-correct and noninverting: J101.H22→U400.3 A1→U400.21 B1=`SCLK`→U910.45; J101.H23→U400.4 A2→U400.20 B2=`MOSI`→U910.44; U402.9=`CS_ADC_M_N`→U407.4 B→U407.3 A=`CS_ADC_N`→U910.46 (E6/E11,N,B). This confirms routing, not that software writes the required values.

#### Intentional swaps and compensation summary

| Feature | Hardware sign | What it changes | Compensation found |
|---|---|---|---|
| 16 FMC TLV3801 comparators (9 windows/sign + 7 inputs) | Signal on IN− and OUT− on P, OUT+ on N | Two inversions cancel; P>N means sense above threshold | Normal `IBUFDS`; no inversion required. Hardware verified |
| REFIN TLV3801 U650 | Same double swap into SN65LVDT2 A/B | Above-threshold REFIN produces high R and preserves clock edge | Noninverting receiver/switch/buffer verified; no inversion required |
| RX and TX LO | Synthesizer P→mixer LOIN, N→LOIP | Common 180° rotation; both RX axes or TX carrier, not a one-axis mirror | No explicit firmware compensation. Costas `I×Q` is blind; absolute bit/window convention needs PP-04 test |
| THS4541 I/Q arms | HI→IN+, LO→IN− with RUN feedback crossed | +2I and +2Q, **not** inverted | None needed; datasheet RUN figure and feedback rule verified |
| ADC channel B | I_AMPP→VIN−B, I_AMPN→VIN+B | B=−I, one-axis mirror if read directly | Documented `I=−B`, but executable compensation and channel-edge test absent: PP-01 |
| TX LVDS | P→BBxP, N→BBxN through equal arrays/networks | Positive unit on intended axis | Direct `OBUFDS`; no inversion needed |

### 5.3 Connector geometry against makers' drawings and VITA 57.1

J101 is `Samtec_FMC_ASP-134604-01_4x40_Vertical`, **B.Cu, footprint rotation 0 degrees**; its round SMD pads carry local angle 270 degrees. Measured properties:

| Feature | Placed result | Comparison |
|---|---|---|
| Signal pads | 160; round, 0.64 x 0.64; B.Cu/B.Mask/B.Paste | Matches locally transcribed Samtec pattern |
| Row x coordinates | C 5.725; D 6.995; G 10.805; H 12.075 | Matches VITA u coordinates in local research |
| Column span | n=1 at y=59.015 to n=40 at y=9.485 | 49.530 mm nominal span, 1.27 pitch; seven positions are grid-rounded by <=0.005 |
| Locating holes | (8.900,61.440) and (11.950,7.060); 1.27 NPTH | 54.38 mm y separation and 3.05 mm x offset (54.465 mm centre distance) |
| Stencil | Every one of 160 pads: local paste margin 0.125, hence aperture diameter 0.89 | Aperture size passes; stock thickness does not always comply (MC-02) |
| PCB thickness / side | 1.60; connector on back facing carrier | Appropriate for the intended 10 mm FMC architecture, subject to direct Samtec drawing confirmation |

The exact Samtec ASP-134604-01-MKT PDF and VITA 57.1 PDF were not supplied. Thus this is a placed-pattern check against their dimensions as transcribed in `docs/research/FMC_FACTS.md` sections 4-5, not an independent page-by-page maker-drawing verification. Fully seated placement and X-ray inspection remain necessary.

#### D3 — End-launch SMA connectors

##### Drawing-to-board comparison

Amphenol 132322 rev D, **sheet 1 of 1**, “Recommended PCB Layout” top/bottom views and the connector side/end views are the primary reference.

| Feature | Drawing | Placed J1300/J1350 / generator | Verdict |
|---|---|---|---|
| Centre pad | 1.50 wide x 4.25 long from edge | 1.50 x 4.25, x=163.75..168.0 | Pass |
| Ground pads, top | Two, each 1.50 x 3.95, starting 0.30 from edge; centres +/-2.77 | Same, x=163.75..167.70 | Pass |
| Ground pads, bottom | Two, same size and 5.54 centre separation | Same; B.Cu/B.Mask/B.Paste present | Pass |
| Centre contact | Diameter 0.76, length 3.81 | `PIN_D/PIN_LEN` same; F.Fab same | Pass |
| Flange / body | 6.35 square; 9.52 behind datum | Same in footprint/model | Pass nominally |
| Board / slot | Board nominal 1.57; slot 1.73 | PCB 1.60; order maximum 1.70 | **Fit not guaranteed (MC-03)** |
| Launch clearance | Centre-to-ground gap 2.77 - (1.50+1.50)/2 = 1.27 | Same | Pass |
| Ground-via positions | Not specified by maker | Three per ground pad at edge offsets 0.9,2.1,3.3; 0.45/0.25 vias | Present at x=167.1,165.9,164.7 on both ground rows |
| Inner void / taper | Design-specific, not maker geometry | Six inner layers; 3.0 x 4.25 void; 0.25 taper | Placed polygons match saved eight-layer simulation |

Placed clearance polygons run from x=168 to x=163.75 and narrow at x=163.5; voids run from x=168 to 163.75 with +/-1.5 mm about each axis. Taper copper overlaps the pad by 0.05 mm and reaches 0.30 mm line width at x=163.5. Both J1300 and J1350 have identical local geometry and correct outward rotation 0 on F.Cu.

| Ref | Pad / face | Actual centre (x,y) | Size (x,y) | Net |
|---|---|---|---|---|
| J1300 | 1 / F.Cu | (165.875, 6) | (4.25, 1.5) | TX_ANT |
| J1300 | 2 / F.Cu | (165.725, 3.23) | (3.95, 1.5) | GND |
| J1300 | 2 / B.Cu | (165.725, 3.23) | (3.95, 1.5) | GND |
| J1300 | 2 / F.Cu | (165.725, 8.77) | (3.95, 1.5) | GND |
| J1300 | 2 / B.Cu | (165.725, 8.77) | (3.95, 1.5) | GND |
| J1350 | 1 / F.Cu | (165.875, 62.5) | (4.25, 1.5) | RX_ANT |
| J1350 | 2 / F.Cu | (165.725, 59.73) | (3.95, 1.5) | GND |
| J1350 | 2 / B.Cu | (165.725, 59.73) | (3.95, 1.5) | GND |
| J1350 | 2 / F.Cu | (165.725, 65.27) | (3.95, 1.5) | GND |
| J1350 | 2 / B.Cu | (165.725, 65.27) | (3.95, 1.5) | GND |

##### Simulation geometry

The saved `el8_In1toIn6_t025.log` uses the actual six-inner-layer void and 0.25 taper, and reports worst 4.9-6.0 GHz S11 -23.0765 dB. The saved NPZ named `t0.2` contains the same numerical result; its one-decimal filename is rounding, not a different 0.20 mm run. No simulation was run here. MC-07 records the default-argument and leg/slot discrepancies, so the result is evidence for the planar launch model, not proof of a worst-case physical assembly.

#### D4 — Vertical SMAs and DC jack

##### Vertical SMA footprint, orientation and access

All thirteen connectors are top-side, rotation 0, on a five-hole symmetric pattern: centre pad 1 diameter 2.6/drill 1.5; four ground pads 2 diameter 2.8/drill 1.7 at +/-2.54 mm in both axes. Rotation has no electrical effect for this symmetric land. Minimum centre spacing is **16.000 mm**. The generator's assumed tool/nut envelope is 7.5 + 4.6 = 12.1 mm, leaving 3.9 mm nominal radial margin at that pitch; the nearest non-vertical SMA/DC axis spacing is 14.259 mm versus its 13.95 mm rule.

This verifies spacing arithmetic, **not torque-wrench access**. No exact wrench model, tool head/handle envelope, cable-nut envelope, connector height or torque specification is supplied. The exact C496549 drawing is missing and TO_FETCH item 13 says the legs have not been measured. Name a wrench and perform the real-part/tool fit check before calling access verified.

| Ref | Signal net | Centre pad 1 (x,y) | Four ground pad 2 centres (x,y) |
|---|---|---|---|
| J1000 | IN0_JACK | (38, 22.5) | (35.46, 19.96); (35.46, 25.04); (40.54, 19.96); (40.54, 25.04) |
| J1010 | IN1_JACK | (54, 22.5) | (51.46, 19.96); (51.46, 25.04); (56.54, 19.96); (56.54, 25.04) |
| J1020 | IN2_JACK | (87, 63.6) | (84.46, 61.06); (84.46, 66.14); (89.54, 61.06); (89.54, 66.14) |
| J1030 | IN3_JACK | (110, 63.6) | (107.46, 61.06); (107.46, 66.14); (112.54, 61.06); (112.54, 66.14) |
| J1040 | IN4_JACK | (70, 22.5) | (67.46, 19.96); (67.46, 25.04); (72.54, 19.96); (72.54, 25.04) |
| J1050 | IN5_JACK | (86, 22.5) | (83.46, 19.96); (83.46, 25.04); (88.54, 19.96); (88.54, 25.04) |
| J1060 | IN6_JACK | (102, 22.5) | (99.46, 19.96); (99.46, 25.04); (104.54, 19.96); (104.54, 25.04) |
| J1100 | OUT0_JACK | (38, 38.5) | (35.46, 35.96); (35.46, 41.04); (40.54, 35.96); (40.54, 41.04) |
| J1110 | OUT1_JACK | (54, 38.5) | (51.46, 35.96); (51.46, 41.04); (56.54, 35.96); (56.54, 41.04) |
| J1120 | OUT2_JACK | (70, 38.5) | (67.46, 35.96); (67.46, 41.04); (72.54, 35.96); (72.54, 41.04) |
| J1130 | OUT3_JACK | (86, 38.5) | (83.46, 35.96); (83.46, 41.04); (88.54, 35.96); (88.54, 41.04) |
| J1140 | OUT4_JACK | (102, 38.5) | (99.46, 35.96); (99.46, 41.04); (104.54, 35.96); (104.54, 41.04) |
| J1150 | OUT5_JACK | (118, 38.5) | (115.46, 35.96); (115.46, 41.04); (120.54, 35.96); (120.54, 41.04) |

##### DC jack

J350 is top-side at (161.5,34.25), rotation **180 degrees**. Its local “plug enters -x” therefore becomes outward +x at the front edge. The netlist assigns pin 1/TIP to `12V_JACK`, pin 2/SLEEVE to GND and pin 3/SWITCH to NC, consistent with the intended centre-positive circuit; this is not independent confirmation of the maker's physical contact numbering (MC-04).

| Pin | Actual centre (x,y) | Pad size (x,y) | Oval drill (x,y) | Net / function |
|---:|---|---|---|---|
| 1 | (158.55, 36.6) | (1.9, 4.4) | (1, 3.5) | 12V_JACK / TIP |
| 2 | (164.45, 36.6) | (1.9, 4.4) | (1, 3.5) | GND / SLEEVE |
| 3 | (161.5, 31.9) | (4.4, 1.9) | (3.5, 1) | NC / SWITCH |

##### Right-angle reference SMAs included in connector audit 3

J650 and J670 are top-side, rotation 0, with centre pad 1 diameter 2.0/drill 1.300022 and four ground pads 2 diameter 2.2/drill 1.599996 at +/-2.55 mm. Their bodies point +x toward the front edge. The exact C496551 drawing is not supplied; `tools/sma_models.py` only gives a secondary transcription of its page 6. Their placed geometry is recorded below, but maker verification remains open.

| Ref | Signal net | Centre pad 1 (x,y) | Four ground pad 2 centres (x,y) |
|---|---|---|---|
| J650 | REFIN_JACK | (161, 20) | (158.45, 17.45); (158.45, 22.55); (163.55, 17.45); (163.55, 22.55) |
| J670 | REFOUT_JACK | (161, 48.5) | (158.45, 45.95); (158.45, 51.05); (163.55, 45.95); (163.55, 51.05) |

#### Mandatory connector audit 3 — A1 and complete placed coordinates

##### Viewpoint and A1 derivation

The local VITA transcription (`FMC_FACTS.md` section 4, citing ANSI/VITA 57.1-2008 Fig. 5) defines u from the rear edge and v from the pin-1 edge. The board narrows the standard 69.0 mm outline by 0.25 mm on each long side while preserving feature u,v positions: **x=u; y=69-v-0.25**. Standard edge projections are y=-0.25 and y=68.75; the actual outline is y=0 and y=68.5.

In the stated top/outer through-board view, rows run **A, C, D, G, H, K at increasing x** = 3.185, 5.725, 6.995, 10.805, 12.075, 14.615. Column numbers run **1 to 40 at decreasing y** = 59.015 to 9.485. Therefore virtual HPC reference **A1 is (3.185,59.015)**; it is not a populated pad on this LPC part. The first actual LPC pad is **C1 at (5.725,59.015)**; H40 is (12.075,9.485). J101's back-side placement does not change this top-view derivation. AMD UG1182 Fig. A-1 p.116 corroborates row/column naming but is not a mechanical viewpoint drawing. The VITA figure's original caption/viewpoint could not be independently inspected because its PDF is absent.

| Point | VITA u,v | Derived board x,y | Placed result |
|---|---|---|---|
| A1, virtual HPC reference | 3.185, 9.735 | 3.185, 59.015 | No pad, as expected for LPC |
| C1 | 5.725, 9.735 | 5.725, 59.015 | Match |
| D1 | 6.995, 9.735 | 6.995, 59.015 | Match |
| G1 | 10.805, 9.735 | 10.805, 59.015 | Match |
| H1 | 12.075, 9.735 | 12.075, 59.015 | Match |
| K1, virtual | 14.615, 9.735 | 14.615, 59.015 | No pad |
| C40 | 5.725, 59.265 | 5.725, 9.485 | Match |
| H40 | 12.075, 59.265 | 12.075, 9.485 | Match |

##### All 160 J101 pads

`NC` below denotes the actual KiCad `unconnected-(J101-...)` net. Coordinates are actual placed centres, including the seven <=0.005 mm grid-rounding cases; pad size and paste margin are uniformly those in D2.

| n | C: actual (x,y), net | D: actual (x,y), net | G: actual (x,y), net | H: actual (x,y), net |
|---:|---|---|---|---|
| 1 | (5.725, 59.015); GND | (6.995, 59.015); NC | (10.805, 59.015); GND | (12.075, 59.015); NC |
| 2 | (5.725, 57.745); NC | (6.995, 57.745); GND | (10.805, 57.745); ADC_DCO | (12.075, 57.745); GND |
| 3 | (5.725, 56.475); NC | (6.995, 56.475); GND | (10.805, 56.475); ADC_DCO_N | (12.075, 56.475); GND |
| 4 | (5.725, 55.205); GND | (6.995, 55.205); NC | (10.805, 55.205); GND | (12.075, 55.205); REF_CLK_P |
| 5 | (5.725, 53.935); GND | (6.995, 53.935); NC | (10.805, 53.935); GND | (12.075, 53.935); REF_CLK_N |
| 6 | (5.725, 52.665); NC | (6.995, 52.665); GND | (10.805, 52.665); IW1_P | (12.075, 52.665); GND |
| 7 | (5.725, 51.395); NC | (6.995, 51.395); GND | (10.805, 51.39); IW1_N | (12.075, 51.39); IW2_P |
| 8 | (5.725, 50.125); GND | (6.995, 50.125); IW3_P | (10.805, 50.125); GND | (12.075, 50.125); IW2_N |
| 9 | (5.725, 48.855); GND | (6.995, 48.855); IW3_N | (10.805, 48.855); IW4_P | (12.075, 48.855); GND |
| 10 | (5.725, 47.585); OUT0 | (6.995, 47.585); GND | (10.805, 47.585); IW4_N | (12.075, 47.585); SGN_I_P |
| 11 | (5.725, 46.315); OUT1 | (6.995, 46.315); QW1_P | (10.805, 46.315); GND | (12.075, 46.315); SGN_I_N |
| 12 | (5.725, 45.045); GND | (6.995, 45.045); QW1_N | (10.805, 45.045); QW2_P | (12.075, 45.045); GND |
| 13 | (5.725, 43.775); GND | (6.995, 43.775); GND | (10.805, 43.775); QW2_N | (12.075, 43.775); QW3_P |
| 14 | (5.725, 42.505); OUT2 | (6.995, 42.505); QW4_P | (10.805, 42.505); GND | (12.075, 42.505); QW3_N |
| 15 | (5.725, 41.235); OUT3 | (6.995, 41.235); QW4_N | (10.805, 41.235); ADC_D6 | (12.075, 41.235); GND |
| 16 | (5.725, 39.965); GND | (6.995, 39.965); GND | (10.805, 39.965); ADC_D7 | (12.075, 39.965); ADC_D4 |
| 17 | (5.725, 38.695); GND | (6.995, 38.695); ADC_D8 | (10.805, 38.695); GND | (12.075, 38.695); ADC_D5 |
| 18 | (5.725, 37.425); ADC_D10 | (6.995, 37.425); ADC_D9 | (10.805, 37.42); IN3_P | (12.075, 37.42); GND |
| 19 | (5.725, 36.155); ADC_D11 | (6.995, 36.16); GND | (10.805, 36.155); IN3_N | (12.075, 36.155); IN2_P |
| 20 | (5.725, 34.885); GND | (6.995, 34.885); IN0_P | (10.805, 34.885); GND | (12.075, 34.885); IN2_N |
| 21 | (5.725, 33.61); GND | (6.995, 33.615); IN0_N | (10.805, 33.615); SPI_MISO | (12.075, 33.615); GND |
| 22 | (5.725, 32.345); IN1_P | (6.995, 32.345); GND | (10.805, 32.345); LOOP_HOLD | (12.075, 32.345); SPI_SCLK |
| 23 | (5.725, 31.075); IN1_N | (6.995, 31.075); TXI1_P | (10.805, 31.075); GND | (12.075, 31.075); SPI_MOSI |
| 24 | (5.725, 29.805); GND | (6.995, 29.805); TXI1_N | (10.805, 29.805); TXI0_P | (12.075, 29.805); GND |
| 25 | (5.725, 28.535); GND | (6.995, 28.535); GND | (10.805, 28.54); TXI0_N | (12.075, 28.535); TX_ENABLE |
| 26 | (5.725, 27.265); TXQ1_P | (6.995, 27.265); TXQ0_P | (10.805, 27.265); GND | (12.075, 27.265); SPI_CS_STROBE |
| 27 | (5.725, 25.995); TXQ1_N | (6.995, 25.995); TXQ0_N | (10.805, 25.995); TXI3_P | (12.075, 25.995); GND |
| 28 | (5.725, 24.725); GND | (6.995, 24.725); GND | (10.805, 24.725); TXI3_N | (12.075, 24.725); TXI2_P |
| 29 | (5.725, 23.455); GND | (6.995, 23.455); NC | (10.805, 23.455); GND | (12.075, 23.455); TXI2_N |
| 30 | (5.725, 22.185); FMC_SCL | (6.995, 22.185); JTAG_LOOP | (10.805, 22.185); TXQ3_P | (12.075, 22.185); GND |
| 31 | (5.725, 20.915); FMC_SDA | (6.995, 20.915); JTAG_LOOP | (10.805, 20.915); TXQ3_N | (12.075, 20.915); TXQ2_P |
| 32 | (5.725, 19.645); GND | (6.995, 19.645); 3P3VAUX | (10.805, 19.645); GND | (12.075, 19.645); TXQ2_N |
| 33 | (5.725, 18.375); GND | (6.995, 18.375); NC | (10.805, 18.375); IN4_P | (12.075, 18.375); GND |
| 34 | (5.725, 17.105); FMC_GA0 | (6.995, 17.105); NC | (10.805, 17.105); IN4_N | (12.075, 17.105); IN5_P |
| 35 | (5.725, 15.835); 12P0V | (6.995, 15.835); FMC_GA1 | (10.805, 15.835); GND | (12.075, 15.835); IN5_N |
| 36 | (5.725, 14.565); GND | (6.995, 14.565); 3P3V | (10.805, 14.565); OUT4 | (12.075, 14.565); GND |
| 37 | (5.725, 13.295); 12P0V | (6.995, 13.295); GND | (10.805, 13.295); OUT5 | (12.075, 13.295); IN6_P |
| 38 | (5.725, 12.025); GND | (6.995, 12.025); 3P3V | (10.805, 12.025); GND | (12.075, 12.025); IN6_N |
| 39 | (5.725, 10.755); 3P3V | (6.995, 10.755); GND | (10.805, 10.755); VADJ | (12.075, 10.755); GND |
| 40 | (5.725, 9.485); GND | (6.995, 9.485); 3P3V | (10.805, 9.485); GND | (12.075, 9.485); VADJ |

### 5.4 DNP parts, fitted and omitted

##### Model and parity matrix

`work/dnp_layout_order/dnp_model_audit.py` builds the circuit in memory and runs `Circuit.check()` over all eight states in `build_model.STATES`. It changes no files except its JSON result. With all seven off there were **zero findings**. Fitting each one alone produced **zero new findings, zero removed findings and zero errors**, for every one of the seven; fitting all seven together did the same. This is not evidence that the model simulated their analog function:

- `_connected()` removes DNP nodes from live-node counting.
- `_supplies()`, `_levels()`, `_backpower()` and `_conflicts()` skip DNP instances.
- `_dividers()` and `_sources()` omit them as possible current paths, and `_rest_low()` omits their DC loading.
- All seven devices are passive capacitors, so the no-new-finding result proves only that their intended nets have no modelled DC supply/logic conflict. It does not test RF matching, FDA stability, bandwidth, I/Q balance, or transients.

Physically fitting a part changes no board copper, net assignment or schematic parity: the footprints and both nets already exist and the current DRC is clean. A deliberate production fit must instead clear the model/schematic DNP flag so the BOM/CPL includes it. The present BOM and native position export exclude all seven; **the paste Gerbers nevertheless include all 14 pads**.

##### Seven-row both-ways table

Coordinates are pad centres in the generator frame. “Ideal pole” is a first-order estimate, not an FDA stability simulation.

| ref / value | pad 1 and pad 2 | all off: actual copper and consequence | this one fitted: electrical consequence | model, assembly and parity |
|---|---|---|---|---|
| **C775, 0.3 pF** | 1 `TX_P_OUT` (153.115,6.925); 2 `GND` (153.115,7.885) | A 0.70 mm open branch leaves the main PA line at (152.9,6.0) and ends at the empty pad; the ground pad's nearest ground via is 0.635 mm away. The PA output has no added shunt C. | DC-open to ground, not a supply short. At 5.8 GHz, 0.3 pF is about 91 Ω reactive. Existing as-laid results change gain at 5.0/5.5/5.8/6.0 GHz from **33.7/35.3/34.0/34.2 dB off** to **32.7/34.9/33.4/33.5 dB fitted**; fitting costs 1.0/0.4/0.6/0.7 dB. | Zero new model findings. Copper DRC/parity unchanged. Two paste flashes; no BOM/CPL row. |
| **C860, 0.5 pF** | 1 `I_INN` (28.38,51.5); 2 `I_AMPP` (27.42,51.5) | R862 (402 Ω) alone closes this feedback half. Pad 1 has a 0.685 mm empty-pad branch; pad 2 lies on the output routing. | Places 0.5 pF across R862: ideal feedback pole 1/(2π·402·0.5 pF) = **792 MHz**. Fitting C860 without C861 unbalances the I FDA's two feedback halves; there is no DC short. | As above. Keep off as shipped, or evaluate both I capacitors together for the narrow response. |
| **C861, 0.5 pF** | 1 `I_INP` (28.38,59.8); 2 `I_AMPN` (27.42,59.8) | R863 alone closes the other feedback half. Pad 1 lies on the input routing; pad 2 has a 0.685 mm empty-pad branch. | Same 792 MHz ideal pole across R863. Alone, it creates the opposite I-half asymmetry; it does not short the output to a rail. | As above. |
| **C862, 2.2 pF** | 1 `DEM_IHI` (32.3,56.13); 2 `DEM_ILO` (32.3,55.17) | Both signal vias terminate in these two pads; there is **no additional empty-pad stub**. No differential filter capacitor is present. | Adds a differential capacitor on the I pair. With the 94 Ω source pair in parallel with the 400 Ω far load, the first-order pole is about **0.96 GHz** (0.77 GHz without that load), well above the 250 MHz arm band but not a 400 MHz filter. Fitting it alone affects only I. | Zero new findings; via-in-pad DRC/parity unchanged. Two paste flashes make the DNP/via combination important. |
| **C870, 0.5 pF** | 1 `Q_INN` (28.38,36.0); 2 `Q_AMPP` (27.42,36.0) | Q-axis equivalent of C860: R872 only; 0.685 mm branch at pad 1 and through-route at pad 2. | Ideal 792 MHz feedback pole across R872; alone, it unbalances the Q FDA. No DC short. | As above; evaluate with C871 if the narrow response is wanted. |
| **C871, 0.5 pF** | 1 `Q_INP` (28.38,44.3); 2 `Q_AMPN` (27.42,44.3) | R873 alone; both pads join existing through routing, so there is no separate dangling pad branch. | Ideal 792 MHz feedback pole across R873; alone, it creates the opposite Q-half asymmetry. | As above. |
| **C872, 2.2 pF** | 1 `DEM_QHI` (32.3,40.63); 2 `DEM_QLO` (32.3,39.67) | Both pads are via-in-pad endpoints with no additional stub; no differential filter is fitted. | Q-axis equivalent of C862: about 0.96 GHz first-order with source and far load included. Alone, it changes Q only and creates I/Q response mismatch at sufficiently high IF. | As above; two paste flashes, no BOM/CPL row. |

**Disposition.** Keep all seven DNP for this order. The present model and copper are electrically consistent with that choice. Do not interpret the zero model findings as permission to fit arbitrary subsets: the four 0.5 pF parts should be changed in axis pairs after an FDA measurement/simulation, and the two 2.2 pF parts in an I/Q pair after choosing the filter requirement. C775's measured-model gain penalty is already documented. Independently of those choices, remove their paste for the DNP release.

## 6. Checked and found right

The following are reproduced results, not claims inferred from schematic notes. The main log is `work/final_checks.log`; it describes the unmodified design before the review-only `final_checks.py` status patch.

- **Circuit/model tests:** `python3 tests/test_model.py` caught all 13 injected wired faults (`work/test_model.log`). `tools/compare_parts.py` reported no promoted blocking discrepancy (`work/compare_parts.log`); this is only a transcription cross-check, not a datasheet audit.
- **DRC and connectivity:** KiCad DRC reported zero unconnected nets; `thin_joins.py` found zero nets dependent on a join shallower than 0.05 mm. `parity_check.py` found 27 schematic/board differences, all 27 in its documented resistor-array/hole/fiducial class and none unexplained.
- **RF copper:** `detour_check.py` reported zero detoured RF nets; `rf_width.py` found no undocumented narrow 50-ohm top-layer run; `ref_plane.py` checked 62 RF nets / 385 mm and found no chain net lacking a ground reference. `ref_clear.py` found no reference-clock copper within 0.50 mm of TX baseband. These checks do not replace the F4 geometry audit.
- **Gerber launches:** `tools/launch_check.py` read the plotted copper and passed 17 launches and 96 relieved pads. Its per-launch inner-layer clearances are in `work/final_checks.log` and `hardware/checks/launches.json`.
- **Placement and pairs:** `cell_pads.py` judged 244 hand-placed cell parts and 189 shunts with none reversed. `pair_check.py` passed 27 differential pairs plus both LOs; worst same-pair leg mismatch was 0.024 mm on an LO. It checked 88 RF/fast vias and found all return vias within the applicable 1.5/2.5 mm limit. `pair_polarity.py` passed 26 J101 pairs, but this gate reads the model and does not cover every non-FMC pair.
- **Latency and clocks:** `fastpath_lengths.py` reproduced 901 ps receive copper + 925 ps transmit copper = **1.83 ns**. `sim/clk_edge.py` found the slowest of two reference edges was 0.97 V/ns against the 0.75 V/ns requirement.
- **Assembly checks:** 105 two-pad-part and 208 chip/jack vias-in-pad require the specified filled-and-capped order. `mask_dams.py` found no dam below 0.125 mm (narrowest 0.150 mm). `silk_marks.py` found visible pin-1/polarity marks on all 103 rotation-sensitive parts that need one. All 831 placed parts had resolving 3D models.
- **Power and loop filters:** `tools/rail_drop.py` judged the worst supply pin on 166 chips and found none above 250 mohms or 40 mV under its upper-bound method. The loop-pickup checks found no logic line beside either synthesizer loop filter. `sim/loop_tolerance.py` reproduced 46.3 degrees minimum phase margin over its modeled 5%-capacitor/KVCO corners (`work/loop_tolerance.log`); datasheet-corner adequacy is addressed under A6.
- **Power budget as modeled:** `sim/budget_max.py` printed 893 mA typical / 1072 mA maximum without fan and 973 / 1172 mA with fan (`work/budget_max.log`). The DC-jack requirement is already accepted; dynamic output loading and carrier capability are separately audited under A7.

- **Mandatory power audit:** 100/100 active devices (97 U-reference ICs plus three oscillators) and **212/212 supply-pin instances** were tabulated against actual maker PDFs over all eight states. Every steady-state powered rail is inside its documented operating range except the conditional PMA3 documentation case and the relative ADS7953 +VBD/+VA violation; the two blockers are off-state signal-pin violations rather than bad DC rails. No connected-node disagreement was found between model and netlist.
- **Polarity and FMC maps:** independent tracing covered 25 true FMC LVDS pairs, REFIN, both LOs, DEM/THS/ADC analog pairs, TX arrays, clocks and all ADC data. No unintended reversal was found. All **2,766/2,766** placed-pad mappings and 16/16 TX array legs match. All 71 used FMC positions, 160 LPC pad positions and all five XDC sites pass; ZCU102 has direct UG1182/schematic evidence.
- **Connector geometry:** J101 has the correct top-through-board A1/row/column derivation, 0.64 mm lands, 0.89 mm paste apertures and locating holes. Both Amphenol end launches match the drawing's 4.25×1.50 mm signal pad, 3.95×1.50 mm top/bottom grounds and 2.77 mm pitch. Thirteen vertical-SMA lands have 16.000 mm minimum pitch. These are dimensional passes, not physical-fit certification.
- **Netlist and I/O arithmetic:** all 843 model components and 2,766 exported pin nodes match. Normal 49.8 ohm termination, half-scale tap, 49.8 ns AC time constant, typical 10.294 mV hysteresis, THS/ADC dividers/common modes, I2C addresses, translator directions, diode orientation and unused-input handling reproduce. No unintended floating logic input or op-amp section was found.
- **DNP and hand repairs:** each of seven capacitors fitted alone, all seven together, and all-off produce zero new model findings in every power state; this is a DC/model pass only, not RF/FDA approval. All **164/164** hand-repair operations match the board, and all 14 repaired non-power signal nets are whole with no dangling track end.
- **Pour islands and pulse returns:** 636 same-net/layer pour islands have zero geometric overlap/touch. All rail pins/sources are reached and resistance leaders reproduce. The worst of four pulse-line return distances is 1.562 mm (22.2 ps round trip), giving no numerical basis to challenge the accepted 2.5 mm rule.
- **Independent RF checks:** triangular-FEM/Galerkin solution gives **49.576 Ω** for the 0.300/0.25 mm CPWG, supporting the project's 50.63 Ω result. The saved launch solve is passive and reproduces −23.0765 dB worst S11. Frozen-board cascade regeneration agrees with the committed result within 0.05 dB. MAX2871 reference/pull-up/filter connections, ADL5380 topology, PE43711 startup, PMA Iadj and clock swing/edge rates are consistent with their sheets.
- **Manufacturing data that are correct:** the release ZIP/PTH/NPTH/profile are valid, with 2,973 via holes matching the board. Native placement has 824 rows (416 top/408 bottom) and zero board coordinate/footprint/side/native-rotation mismatches; the BOM has 137 lines and excludes every DNP. Every fitted capacitor group has at least 1.5× modeled voltage-rating margin. All six fiducials plot correctly.

The known C5 chain gate is **not** listed as passing: as-laid RX was 1.7 dB short at 5.20 GHz and TX 2.9 dB short at 5.10 GHz relative to the report's reference. The optional RF-02 population improves both in-model but leaves TX's 6.95 GHz failure and no robust margin. Release generation and clean carrier-map regeneration also did not complete, for the environmental reasons in section 7.

## 7. Could not check, and why

- **Catalogue/release closure:** shell networking and public `web_fetch` access were blocked by the sandbox. `mfg/make_release.py` therefore stopped at JLCPCB's catalogue after producing the files used by the geometry audits. Full transformed CPL, current stock, `CODE_CHECK.txt`, `FOOTPRINT_CHECK.txt`, `PLACEMENT_CHECKS.txt` and a live JLC preview were unavailable. Native placement was checked, but 43 footprint/code rotation pairs still need the transformed report or human-preview confirmation. This is why those items are called unverified rather than passed.
- **Independent carrier-map regeneration:** the clean `build.py` failed because the external ADI HDL carrier text files were absent; the ZedBoard master XDC and some Vivado board-source evidence were also unavailable. Author-cached `fmc_carriers.json`/`fmc_pinout.json` were copied only to unblock downstream checks, not treated as independent evidence. ZCU102 was independently checked against UG1182 and its rev-1.0 schematic; ZC706/ZedBoard maps were cross-checked for consistency but not re-derived from primary PDFs.
- **Primary documents still missing:** current VITA 57.1 and Samtec ASP-134604-01-MKT PDFs; exact C496549/C496551 SMA and C381116 DC-jack drawings; YC124 resistor-array and HHM1907B1 balun documents; complete TCXO tolerance/absolute-maximum data; 80 MHz oscillator absolute maximum; BAV99, RCS0805 and selected LED maker PDFs. Public Samtec/LCSC fetch attempts were denied by the sandbox. No different part's drawing was substituted as proof.
- **Mechanical/assembly verification:** no carrier CAD, dimensioned ZC706/ZedBoard mechanics, physical connectors, 1:1 print, named torque wrench, base plate/posts or JLC preview was available. Carrier clearance, connector insertion, standoff loading, both-face solder completion and wrench access therefore remain open. No physical ESD, short, charged-cable or ground-clip test was performed.
- **Analog and signal-integrity limits:** no SPICE, carrier-IBIS transient, full mixed-layer coupled-line, FDA stability, ADC DDR-timing or hardware oscilloscope/VNA measurement was available. Calculated short/clamp currents are estimates, not device-SOA certification. Detector pulse width/repetition, actual cable capacitance and load are unspecified. The existing TX-line model does not include all distributed branches/vias; DNP fitted-state model passes do not simulate RF/FDA behavior.
- **RF field evidence:** existing openEMS/launch and as-laid outputs were reviewed, but no new end-launch solve, refined-mesh convergence run or commercial-solver cross-check was made. Measured PE43711, ADL5375 and HHM1907B1 complex S-parameters, the MPZ1608S601A curve and molded 1 µH RF model were unavailable. LO power at 5.8 GHz, large-signal PA behavior/stability, detector video bandwidth and TX→RX radiated/supply isolation still require bench evidence. The default solver geometry differs from the assembled connector (MC-07), so the 23.1 dB return-loss result remains a planar simulation claim.
- **Timing and gateware:** no new Vivado run was made; saved placed/routed figures were used. Production ADC capture/configuration, synchronization alarms and the Pockels HV interlock are not implemented in the supplied RTL, so those functions cannot be demonstrated here. The carrier-lock simulation is not executable carrier gateware.
- **Power/thermal:** rail ranges are model envelopes rather than measured ramps or component Monte Carlo. `rail_drop.py` is a path-resistance screen, not a finite-pour nodal solve. No hardware thermal/enclosure measurement was available; corrected thermal numbers inherit the simplified plate model and uncertain ψJB/spreading inputs. Driven-PA current and some device maxima are unpublished, so the full-load 12 V values are engineering estimates rather than guaranteed maxima.
- **Source/provenance:** review-only patches and generated outputs made the clone dirty. Board-dependent specialist audits therefore used the exact `f66d640` Git object or a normalized preserved snapshot, with hashes recorded in their fragments. No other reviewer's directory was read and no main-tree design file was changed.

## 8. Publishing concerns

- A targeted scan for API keys, tokens, passwords, private keys and similar credential patterns found none in the tracked design files. No literal absolute home-directory paths were found by the tracked-tree scan. The repository intentionally contains a public contact address and the full design-chat history; those should remain a deliberate publication choice, but no personal details are reproduced here. OpenEMS's own banner addresses in retained simulation logs are third-party project attribution, not leaked credentials.
- The README appropriately says rev B has not been ordered and that its numbers are simulations/estimates. Nevertheless, specific claims need correction or stronger qualification: the 2 m/s cooling statement relies on the blind thermal model (G3); the range table mixes peak/idle SNR (B2); maximum-power text omits output loading (A7); “either polarity” AC-terminated inputs have the negative body-diode transfer (IO-03); and output limits do not establish open/short/charged-cable safety (IO-04). The ZedBoard 1.8/2.5 V wording is corrected by `patches/PP02-zedboard-vadj-doc.patch`.
- “Every part is in stock” is time-sensitive and could not be rechecked without network. The already-known PA stock of two for two boards should be treated as a hard procurement risk, not a continuing guarantee. No new stock assertion is made in this review.
- Mechanical support wording must retain the condition that a separate base plate, correct posts and holder are supplied and fitted; the bare module does not support its own overhang. Return-loss wording should say “planar modeled launch” until the actual connector legs/slot and production tolerance are solved/measured (MC-03/MC-07).
- The review directory contains scripts, numerical results and page/figure citations only: no copied datasheet passages, page images or crops. Public-page fetches were attempted only for manufacturer/distributor part numbers and were blocked by the sandbox; no project data was sent to an outside service.

## 9. Patches and reproduction

All project commands were run in the independent `project/` clone at commit `f66d640`, with `TMPDIR` set to `work/big/tmp`; no tracked file outside the review directory was changed. The concise command history is `work/commands.log`. In order:

```sh
git clone -q --no-hardlinks ~/pcbs/CostasLink-FMC project
ln -s ~/pcbs/CostasLink-FMC/datasheets project/datasheets
mkdir -p project/build work/big/tmp patches
export TMPDIR="$PWD/work/big/tmp"
(cd project && python3 gen/board.py --input) > work/board_input.log 2>&1
(cd project && nice -n 19 ionice -c 3 env OMP_NUM_THREADS=6 COSTASLINK_THREADS=6 \
  python3 tools/final_checks.py) > work/final_checks.log 2>&1
# Cached author-generated carrier JSON was copied only after the clean build failed;
# it unblocked downstream consumers and is not independent carrier-map evidence.
(cd project && python3 tools/compare_parts.py) > work/compare_parts.log 2>&1
(cd project && python3 tools/pair_polarity.py) > work/pair_polarity_gate.log 2>&1
(cd project && python3 sim/budget_max.py) > work/budget_max.log 2>&1
(cd project && nice -n 19 ionice -c 3 python3 sim/loop_tolerance.py) > work/loop_tolerance.log 2>&1
(cd project && python3 tests/test_model.py) > work/test_model.log 2>&1
python3 work/test_final_checks_status.py > work/test_final_checks_status.log 2>&1
```

### Review patches

Every patch is a `git diff` made in a review clone. From this review's `project/` directory, use `git apply ../patches/<name>`. **Apply `RF01-tx-attenuation-doc.patch` before `IO-documentation-init-trim.patch`** because they touch the same sentence; other patches are order-independent. They are proposals, not changes to the main tree.

- `patches/P3-mast-ovlo.patch` — Share `OV_JACK` with both mast feeds and propagate overridden parent rails truthfully.
- `patches/P6-startup-out-off.patch` — Include `5V0_OUT` in the startup-off state.
- `patches/P9-jack-uvlo-doc-model.patch` — Align the low-voltage jack model/note with the safe labeled 11 V minimum.
- `patches/P10-ads7953-supply.patch` — Tie ADS7953 +VBD and its bypass to `3V3_A`.
- `patches/RF01-tx-attenuation-doc.patch` — Correct TX drive/attenuation arithmetic and require self-test calibration.
- `patches/RF08-vcxo-clamp-doc.patch` — Document the mandatory 0.3–3.0 V VCXO software clamp and rail tests.
- `patches/IO-documentation-init-trim.patch` — Correct trim/DNP-pole/stale notes and specify AD9251/DAC60508 initialization.
- `patches/PP02-zedboard-vadj-doc.patch` — Require 2.5 V for ZC706/ZedBoard HR constraints and ZedBoard J18.
- `patches/DNP-remove-paste.patch` — Remove paste from all DNP pads while preserving fitted paste.
- `patches/E4-stack-metadata.patch` — Write the actual JLC08161H-7628 physical stack for Gerber-job export.
- `patches/E5-fiducial-doc.patch` — Correct the third back-fiducial preview coordinate only.
- `patches/E6-final-checks-exit-status.patch` — Return nonzero whenever any final gate is unmet.
- `patches/E6-release-failure-gates.patch` — Fail missing codes/footprint mismatches and monitor DRC-rule generation.
- `patches/G1-rail-drop-comment.patch` — Correct the shortest-path resistance bound comment.
- `patches/G3-thermal-finite-guard.patch` — Use the real outline and reject missing/outside/non-finite thermal inputs/results.
- `patches/MC-assembly-pg-doc.patch` — Require both-face end-launch solder/inspection and correct PG_C2M documentation.
- `patches/B4-pockels-safety-doc.patch` — Add the HV lockout warning and required trigger/HV sequence; no interlock is claimed.
- `patches/B4-sync-equation-doc.patch` — Correct one-way delay to Δ/2 in the synchronization documents.

**No patch is offered as a drop-in fix for P1/P2, the external jack/driver protection redesigns, carrier mechanical fit, RF routing/model uncertainties, HV interlock firmware, PA thermal hardware, or the SNR/isolation system requirements.** Those need coordinated circuit/layout/firmware changes and the measurements listed in their findings. In particular, RF-02 is an engineering A/B option, not a release fix.

### Validation and audit reproduction

The baseline commands above were run first. The seven specialist audits then ran independently; their exact commands and machine-readable outputs are preserved in:

- `work/power_audit.md` §8 and `work/power_audit/`: 100 devices, 212 supply pins, all eight states and maker-page queries.
- `work/pair_polarity.md` reproduction section and `work/pair_polarity/`: placed-board traces, carrier/XDC checks and report-coverage validation.
- `work/mechanical_connectors.md` reproduction section and `work/mechanical_connectors/`: committed-board geometry, mounting, launch and 160-pad FMC audits.
- `work/io_baseband.md` reproduction section and `work/io_baseband/`: equation/netlist audit and all 843-component/2,766-pin comparison.
- `work/system_budget.md` reproduction section and `work/system_budget/`: loop, budget, copper, island, synchronization, self-test and thermal analyses.
- `work/dnp_layout_order.md` reproduction section and `work/dnp_layout_order/`: DNP states, 164 repair operations, 121 latency nets, release/BOM/CPL/geometry checks and patch tests.
- `work/rf_audit.md` reproduction section and `work/rf_audit/`: independent FEM, layout, device sensitivity and the C5 candidate evaluation.

Final validation commands were:

```sh
python3 work/test_final_checks_status.py > work/test_final_checks_status.log 2>&1
(cd project && python3 tests/test_model.py) > work/test_model_patched.log 2>&1
python3 work/validate_all_patches.py
python3 work/assemble_review.py
python3 work/finalize_report.py
```

`work/patch_validation.log` records the combined clean-clone apply, whitespace and AST checks. `work/test_model_patched.log` retains 13/13 wired-fault catches. `work/system_budget/thermal_guard_tests.txt` records seven thermal guard tests; `work/dnp_layout_order/` retains the 14-pad paste, physical-stack and release fault-injection tests. `work/rf_audit/` retains the selected-candidate RX pass and residual TX 6.95 GHz failure. No full build/release was rerun after the proposal patches; the report distinguishes original-board evidence from patched-source validation.
