# CostasLink-FMC rev B — independent system budgets

Review target: `f66d640b4baf992861307cdad44cf1e63ec03880` (`f66d640`). Scope: A5 (`rail_drop` only), A6, A7, B1–B4, G1 and G3. Evidence is limited to `project/` and its supplied datasheets. I made no design-file edits. Board-dependent checks use the exact Git object copied to `work/system_budget/board_f66d640.kicad_pcb` (SHA-256 `d93a02b6…5178eb`), not the clone's modified working-tree board.

**Terminology.** *Verified* means independently reproduced from files and equations, not measured on hardware. *Estimate* means a model with unverified physical inputs. Datasheet typical values are never called guaranteed maxima.

## Assessment

Do not connect the high-voltage Pockels system or deploy a fully loaded roof station before B4-1 and G3-2 are resolved. The three most important results are the missing Pockels safety interlock, the thermal model's omission of its hottest parts followed by over-limit corrected estimates, and the self-test leak/desense path. This is not a whole-board order verdict because the requested scope is only the budgets above.

## Findings

| ID | Severity | Confidence | Area | Finding and place | Smallest fix |
|---|---|---|---|---|---|
| B4-1 | **blocker** | **verified** | B4 | Required Pockels trigger timing and HV sequencing are not implemented. Only a timing dummy exists in `gateware/fastpath/fastpath.v`; `docs/OPTICS_IO.md:58` says no hardware interlock. The supplied BME manuals require ≥50 ns On/Off separation, operation of both switch pairs, periodic retrigger, and triggers running before HV is enabled. | Implement and test a hardware-backed trigger interlock and HV enable: ≥50 ns dead time, paired channels, retrigger well below 100 ms, and HV off/zero before triggers can stop. Add the manual's startup/shutdown sequence to the experiment procedure. |
| G3-1 | **major** | **verified** | G3 | `sim/thermal.py:37` models a 120 mm plate although the board is 168 mm. The PA, modulator, both bucks and several regulators return `NaN`; comparisons with `NaN` do not raise the intended `OVER` flag. Output drivers are absent from `THETA` (`:56`). | Use the actual outline, reject any non-finite temperature or out-of-bounds heat source, and include all six output drivers and full-load cases. |
| G3-2 | **major** | **likely** | G3 | The corrected plate **estimate** puts the PA lead/junction at 92.7/146.0 °C for typical load, 2 m/s and 25 °C, above the 85 °C lead rating; at 1.4 W it gives 114.4/179.3 °C. At 60 °C full load, U210 also exceeds 125 °C. Even 6 m/s at 25 °C leaves the PA lead at 98.7 °C in this model. | Add paddle thermal vias/heat spreading or reduce PA dissipation, then validate a populated carrier inside the actual solar-loaded enclosure at 60 °C ambient. Do not rely on the present 2 m/s fan instruction. |
| B3-1 | **major** | **verified** | B3 | The 50 Ω datasheet-based self-test isolation estimate is only 70.9 dB using the switch's guaranteed row (76.9 dB from measured S-parameters), not the required 98 dB. It bypasses the external RX filter. `gen/blocks2.py:274-282` also rests both SKY13370 controls low, an undefined switch state, so no default isolation is guaranteed. | Use a defined default state and roughly 30 dB more off isolation (a ≥48 dB-isolation switch or equivalent off-only attenuation), then measure TX OUT to RX IN. |
| B3-2 | **major** | **likely** | B3 | Antenna-only isolation can compress the RX even before desense. At +20 dBm TX, estimated requirements are >21.5 dB to avoid first-LNA P1dB, >41.1 dB to stay below the demodulator absolute input, and >43.9 dB to avoid its P1dB; the listed 20 dB dual-polarized antenna is insufficient. | Measure antenna isolation over angle/frequency and require ≥44 dB for linearity and 98 dB total for the desense target, adding the external channel filter before RX ANT. |
| B2-1 | **major** | **verified** | B2 | The range table starts with constellation-peak SNR, while `docs/readme_figures.py:593-600,686,708` defines the decision requirement against idle SNR, 11 dB lower. On that definition ranges are 3.55× too long. The 30/34 dB false-event requirements also have no supplied derivation and do not follow from the supplied Gaussian model. | Use one explicit decision-SNR reference throughout and derive false rate from the real decision/gating algorithm. If the requirements are idle-referenced, subtract 11 dB in every range calculation. |
| A7-1 | **major** | **verified** | A7 | `sim/budget_max.py` omits output load current. With six outputs at 30 MHz into 50 Ω and the PA voltage-corner current, the estimate is 1.454 A at 12 V (1.486 A with the project's 25% unknown-current scaling), not 1.172 A. | Add `5V0_OUT` and output duty/load, and remove the legacy output allowance on 5V0_A; require the labeled 12 V, 3 A jack for full use. Keep the result labeled an estimate because driven-PA and driver-current maxima are unpublished. |
| B4-2 | **major** | **verified** | B4 | `docs/SYNCHRONIZATION.md:42` says a one-way delay appears in full in the two-way path estimate. It appears at half that value, the same magnitude as the induced clock-offset error. No synchronization/alarm gateware is supplied. | Correct the equation and implement the every-second path/offset and GPS cross-checks with alarm thresholds derived from the actual two-way formulas. |
| B4-3 | **major** | **verified** | B4 | A shorted output is not hardware-protected. Including the datasheet output resistance gives about 1.98 A, 7.9 W in the 2 Ω 0603 and 2.0 W in the driver; the LMG1025 has no continuous 50 Ω/short rating. | Add fault/current limiting or an energy-limited driver and require the connector/load test before enabling outputs. Retain a prominent short/open-cable prohibition. |
| A7-2 | **minor** | **verified** | A7 | Actual carrier capability is not established. ZCU102 J4/J5 connect directly to `VCC12_SW` (schematic pages 26 and 30), but that shows no per-port current guarantee. Supplied evidence for ZC706/ZedBoard ratings is absent. | Qualify each carrier at the actual load or always use the module jack for full-power operation; remove the unsupported inference that >1 A is harmless on every carrier. |
| A6-1 | **minor** | **verified** | A6 | The reproduced 47° corner is not a true worst case. Including RSET tolerance gives 44.2° at the datasheet's 100 MHz/V typical VCO gain and 40.1° at 130 MHz/V. The datasheet supplies neither per-band guaranteed gain nor CP-current spread. Lock time is simulated only with nominal parts and unwritten gateware. | Measure gain over the used VCO bands, include CP variation in the loop model, and run the carrier acquisition simulation at the slow filter corner before claiming 0.8–1.5 ms. |
| G1-1 | **minor** | **verified** | G1 | The 12 V current check uses typical loads. Its 0.40 mm track and 0.25 mm via limits are 1.231/1.239 A at 10 °C rise, below the 1.454–1.486 A full-load estimate. | Use maximum loads in the gate; widen the neck to about 0.52 mm and/or add a parallel via to retain the same 10 °C criterion. |
| B1-1 | **minor** | **verified** | B1 | The 9–10 ns claim is not guaranteed. Reproduced copper is 1.824 ns; project analog estimates plus scaled FPGA timing sum to 8.149–8.549 ns, while ZCU102 J4 slow-corner timing gives up to 10.149 ns. Comparator/RF group delays have no guaranteed maxima. | Publish typical and slow-corner tables separately and measure the analog edge. Optimize/floorplan the FPGA path and rerun Vivado. |
| G1-2 | **note** | **verified** | G1 | The rail tool is not a nodal DC solve. Its Dijkstra comment (`tools/rail_drop.py:11`) calls the path resistance a lower bound, whereas shortest-path resistance is an upper bound on track-only equivalent resistance; idealizing each pour island can offset either way. Whole-rail-current products do not identify the worst real load drop. | Report per-load drops and regulator/load headroom, then solve the resistor network including finite pour-island resistance. Keep the existing whole-rail figure only as a coarse screen. |

## Numbered answers

### A5 — `rail_drop` island handling only

**Answer: the independent-island correction is valid for the supplied copper, and the reported resistance leaders are reproduced. It is not by itself proof of correct DC drop.**

- `work/system_budget/island_audit.py` parsed 44 same-net/layer pour groups containing 636 islands. Shapely intersection found **zero** same-net, same-layer intersecting or touching island pairs. Thus the former artificial merging of separate islands is not repeated by hidden geometric overlap.
- The exact-commit `tools/rail_drop.py` run reached every parsed pin, found every expected source, judged 166 chips, and printed zero over its typical-load 250 mΩ/40 mV gates. No `UNREACHED` line occurred.
- Reproduced resistance leaders include VADJ U1150.5 at 218 mΩ, N2V5 D1020.1 at 205 mΩ, 3V3_D U1220.28 at 190 mΩ, and 2V5 U1061.8 at 156 mΩ. The VADJ path inspection traverses distinctly indexed islands; it is not an accidental single node per layer.
- Treating an entire island as one zero-resistance node remains an approximation. Actual per-load voltage ranking and margin are addressed in G1; the resistance leaderboard is not that answer.

### A6 — MAX2871 loop, 5% C0G corners and lock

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

### A7 — Maximum 12 V input and carrier/DC-jack supplies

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

### B1 — RX-to-TX turnaround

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

### B2 — Decision SNR, false-event rate and range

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

### B3 — TX leakage into the local RX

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

### B4 — Experiment setup and synchronization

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

### G1 — Rail resistance/drop versus regulator and load margins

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

### G3 — Worst-ambient dissipation and roof enclosure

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

## Checked and found right

- Exact commit and board object identified; all board-dependent outputs were reproduced from that object.
- A5: no overlapping pour islands, no unreached pins, no missing sources, and the published resistance leaders reproduce.
- A6: CP formula/current, PFD/N relation, nominal loop behavior and the small 5% C0G effect reproduce; the 25 MHz filter change is only −0.60/+0.62 dB.
- A7: supplied typical/max baseline reproduces (973/1172 mA with fan); regulator current ratings and the 3 A jack choice are adequate for the quantified full-load cases.
- B1: routed copper is confirmed to within 2 ps of the checked-in result. The existing claim is explicitly labeled an estimate, and even the slow ZedBoard arithmetic remains below 15 ns before unknown analog overruns.
- B2: published range arithmetic, 6 dB reserve behavior and two-antenna gain scaling are internally consistent. The issue is the SNR reference, not the exponent arithmetic.
- B3: the project's \(-88+10=-78\) dBm allowed blocker and 98 dB system-isolation arithmetic are correct. Internal leakage does not approach compression.
- B4: keeping prover links out of verifier synchronization and using GPS as a second witness are appropriate; licensing, lightning, route length and dish isolation are explicitly listed as open rather than silently omitted.
- G1: no main regulator/load voltage or current-rating violation was found in the reproduced drops. Positive tight margins include 27.4 mV at U1160 input, 23 mV on 5V0_A and 8.6 mV at the ADC VADJ pin.
- G3: the PA's datasheet thermal limits and output-driver RθJB are correctly distinguished from model estimates in the corrected audit.

## Limitations

- No other reviewer directory, network, installation, `build.py`, or `tools/final_checks.py` was used. I made no design-source edits.
- The clone already had a modified board before this review, and additional working-tree files changed concurrently during it; none of those changes came from the commands here and none was reverted. All reported board results use `git show f66d640:...` extracted under the allowed work directory.
- No Vivado run, oscilloscope/VNA measurement, full RF leakage extraction, full nodal DC network solve, or hardware thermal measurement was performed. Vivado values and saved carrier-lock runs are supplied evidence only.
- MAX2871 per-band guaranteed gain/CP spread and driven-PA current are not published in the supplied sheets. Therefore true worst-case loop margin and absolute maximum 12 V current cannot be guaranteed from these documents.
- ZC706/ZedBoard vendor supply-rating documents were not supplied. ZCU102 topology was checked, not its total system power capacity.
- The range correction is conditional on the simulation's explicit idle-SNR definition. A different peak-referenced requirement could preserve the published table, but it needs a consistent derivation and false-event model.
- The corrected thermal numbers inherit the supplied simplified plate model. They establish that the shipped script is blind and that the cooling claim is unsupported; they are not measured junction/lead temperatures or an enclosure safety certification.

## Reproduction commands

All commands ran from the review directory with writes confined to `work/system_budget*` as requested. `EM` below is `~/.local/micromamba/envs/em/bin/python`.

```sh
export PYTHONDONTWRITEBYTECODE=1
export TMPDIR="$PWD/work/system_budget"
EM=~/.local/micromamba/envs/em/bin/python
git -C project log -1 --format='%H %ci %s'
git -C project show f66d640:hardware/CostasLink-FMC.kicad_pcb \
  > work/system_budget/board_f66d640.kicad_pcb

(cd project && python3 sim/loop_tolerance.py) \
  > work/system_budget/loop_project.txt
(cd project && python3 sim/budget_max.py) \
  > work/system_budget/budget_max.txt
(cd project && $EM tools/rail_drop.py \
  ../work/system_budget/board_f66d640.kicad_pcb) \
  > work/system_budget/rail_drop_f66d640.txt
(cd project && python3 sim/thermal.py --list) \
  > work/system_budget/thermal_typical.txt

python3 work/system_budget/budget_calc.py \
  > work/system_budget/budget_calc.txt
python3 work/system_budget/fastpath_lengths_review.py \
  work/system_budget/board_f66d640.kicad_pcb \
  > work/system_budget/fastpath_review_f66d640.txt
$EM work/system_budget/rail_drop_instrumented.py \
  work/system_budget/board_f66d640.kicad_pcb \
  > work/system_budget/rail_actual_f66d640.txt
python3 work/system_budget/thermal_review.py \
  > work/system_budget/thermal_review.txt
$EM work/system_budget/island_audit.py \
  > work/system_budget/island_audit.txt
$EM work/system_budget/switch_audit.py \
  > work/system_budget/switch_audit.txt
```

Additional evidence read without creating project outputs:

```sh
# Exact VADJ resistance path
(cd project && RAIL_DROP_STEPS=U1150.5 $EM tools/rail_drop.py \
  ../work/system_budget/board_f66d640.kicad_pcb --path VADJ) \
  > work/system_budget/vadj_path.txt

# ZCU102 FMC supply topology and Pockels trigger requirements
pdftotext -layout project/datasheets/zcu102/zcu102_schematic_rev1.0_0381701_2016-09.pdf -
pdftotext -layout 'project/datasheets/from_uiuc/BME PCD-dpp_Manual.pdf' -
pdftotext -layout 'project/datasheets/from_uiuc/PCD-bpp_Manual-2025 Revision.pdf' -
```

Machine-readable results are beside this report: `budget_calc.json`, `thermal_review.json`, `island_audit.json`, and `switch_audit.json`. The two instrumented analyzers are copies with output redirected/diagnostics added; they do not alter the design.
