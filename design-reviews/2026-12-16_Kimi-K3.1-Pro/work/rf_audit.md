# CostasLink-FMC rev B independent RF audit

Reviewed commit: `f66d640b4baf992861307cdad44cf1e63ec03880` (`f66d640`). Scope is the RF/clock items C1 and C3, F1–F4, G2/G4, and the known RF-chain C5 gate (not the separate interface item called C5 in the review prompt).

## Verdict

**Do not order production boards unchanged. An engineering A/B build is reasonable after the population changes below, but TX still has a separate 6.95 GHz wide-band failure.** No catastrophic power or RF-pin error was found. The most important new results are:

1. The documented 13 dB TX attenuator setting is inconsistent with the simulated baseband drive; the calculated setting is 5.6–8.4 dB. +20 dBm remains possible after self-test calibration.
2. Small, DC-safe inductor/capacitor changes close the known low-band C5 defect in the existing model for both chains. RX passes the original judge. TX passes 4.9–6.0 GHz but still fails at 6.95 GHz.
3. PE43711 and ADL5375 model assumptions each move answers by more than 1 dB. The sub-0.1 dB margin of the proposed values is not production evidence without measured IC S-parameters and VNA confirmation.
4. The routed board breaks several stated RF layout rules: PMA matching parts are 2.27–2.35 mm from their pins, shunt ground vias miss the pad-edge limit, one main-line stitch gap is 1.69 mm, and the bias-tee feed bypasses are 14.9/21.7 mm away.

## Findings table

| ID | Severity | Confidence | Place | Finding | Smallest fix |
|---|---|---|---|---|---|
| RF-01 | Major | Verified by calculation | U740; `sim/tx_drive.py`; `docs/research/TX_DRIVE.md`; DESIGN_NOTES 6.3–6.4 | The 0.446–0.614 Vpp drive gives −8.37 to −5.60 dBm at 5.8 GHz, not “about −3 dBm.” A 13 dB attenuator setting yields about 12.6–15.4 dBm, not +20 dBm. | Correct the note to 5.6–8.4 dB attenuation and calibrate with self-test. No resistor change is required to reach +20 dBm. |
| RF-02 | Major | Verified in the as-laid model | L811/L831, L761, C1350, C774, C1300 | Values below the prior 10 nH search bound close the known low-band C5 failure. TX retains a separate 6.95 GHz failure. | Populate the A/B values in the C5 section and validate on RF coupons/engineering boards. |
| RF-03 | Major | Verified by model sweep | `sim/aslaid/devices.py:37–45,104`; PE43711 and ADL5375 blocks | Unknown reflection phase/delay changes RX by 1.17 dB and TX by 1.74 dB; ADL5375 output phase changes TX by 1.81 dB. | Obtain measured IC S-parameters before freezing the candidate BOM; retain A/B population options. |
| RF-04 | Major | Verified on committed copper | PMA matching networks, shunt grounds, `TX_D_OUT`, `ST_LINE`, L1301/L1351 | On-pin placement, ground-via, cold-bypass, and λ/20 stitching rules are broken. | Next route: place shunts at the IC pads with via-in-pad returns; add local feed bypasses and stitching. |
| RF-05 | Major | Verified statically and against copper | `sim/aslaid/extract.py:324–329`; `paths.py:62`; RF net lists | The cascade substitutes a nominal 50 Ω line when no reference copper exists and idealizes the bias-tee/cold-supply nodes, hiding real reference gaps and cold-network effects. | Fail extraction outside explicit launch voids; include the cold networks or report a sensitivity bound. |
| RF-06 | Minor | Verified by calculation | `sim/aslaid/chains.py:65`; U790/U840 | The 1 kΩ‖0.5 pF detector model makes the 5.8 GHz tap level about 2.8 dB optimistic versus the datasheet’s 110 Ω‖0.05 pF. | Use the AD8317 frequency-dependent input model and recalibrate detector thresholds on the bench. |
| RF-07 | Minor | Verified statically | `sim/launch/endlaunch.py`; `el8_In1toIn6_t025.log` | The final launch has no mesh-convergence run, has an unused-PEC warning, and its zero-thickness outer-reference spacing is 1.4416 mm rather than the drawing’s nominal 1.57 mm board. | Correct/document the geometry, identify the unused primitive, and run one refined-mesh check before treating 23.1 dB as guaranteed. |
| RF-08 | Minor | Verified by netlist and source | Y610, U620/U630; `sim/lock/carrier_loop.py`; `gateware/fastpath/fastpath.v` | DAC hardware can drive 0–3.3 V into a 0.3–3.0 V VCXO control input. The simulation clamps codes, but no production SPI implementation is present to audit. | Enforce 0.3–3.0 V in the actual SPI driver and test both rails. |
| RF-09 | Major | Likely; unquantified isolation, not a proven leak | Shared 12 V/5V5_SW/3V8_SW and grounds; `sim/aslaid/pdn.py` | The 100 dB TX→RX board-isolation target has no valid rev-B calculation. `pdn.py` models rev-A nets, devices, and stack usage. | Measure TX OUT→RX IN on engineering boards and replace `pdn.py` with the current In4/shared-bus model if a number is needed before ordering. |
| RF-10 | Note | Verified bound; residual model limitation | U320/U330 and MPZ1608S601A networks | The buck-harmonic result is comfortably below a threshold LSB even with beads replaced by wires, but the actual ferrite curve and low-frequency/load-transient excitation are absent. | Add the measured bead S-parameters and a low-frequency transient test; no harmonic-driven board change is indicated. |

## Detailed evidence and numbered answers

### C1 — RF and LO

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

### C3 — Clocks

The TCXO and VCXO are 3.3 V, 15 pF CMOS parts (TCXO p.1; VCXO p.3). Their direct loads and local Schmitt buffers are consistent with that rating. The MAX2871 reference amplitude is adequate, as covered in C1.

For each CDCLVD1204 input, the 3.3 V driver feeds 124 Ω, 10 nF, and 68.1 Ω to VAC_REF. Using the measured/IBIS driver resistance of about 13 Ω, the swing is

`2.64–3.30 × 68.1/(124+68.1+13) = 0.877–1.096 Vpp`.

That is inside the buffer’s 0.3–1.6 Vpp range on p.5. VAC_REF is 1.1–1.35 V (p.6), within the required input common-mode interval. The existing `clk_edge_result.json` gives 0.97–0.98 V/ns at the slow corner against the 0.75 V/ns minimum, and first-edge extrema −0.07/+2.52 V against −0.2/+2.7 V. The three unused output pairs may be left open (CDCLVD1204 pp.10–11). The used LVDS pair goes directly to FMC H4/H5; 100 Ω belongs at the carrier receiver and the generated carrier constraints enable internal termination.

REF IN has two 24.9 Ω parts for an approximately 49.8 Ω switchable termination, the protected 100 Ω comparator input, and the SN65LVDT2 receiver. REF OUT uses an SN74LVC1G17 through 33 Ω. With about 13 Ω driver resistance and a 50 Ω cable/load, its high level is about `3.3×50/(50+33+13) = 1.72 V`, consistent with the documentation’s “about 2 V into 50 Ω”; the 3.3 V label describes CMOS/open-circuit drive, not the terminated amplitude.

**RF-08: VCXO control bounds.** VCXO p.3 specifies 0.3–3.0 V control and at least 5 MΩ input resistance. DAC8551 p.4 permits a 0–VDD reference and 0–VREF output; here both are 3.3 V. The 100 Ω+10 nF control filter and TS5A3159 selection are otherwise reasonable. `carrier_loop.py` clamps codes to the safe interval, but `fastpath.v` contains no DAC/SPI control implementation. The actual driver must enforce that clamp rather than relying on the simulation.

### F1 — 50-ohm cross-section

I independently solved the 2D Laplace problem using **linear triangular finite elements and Galerkin field energy**, rather than the project’s finite-difference charge sum (`work/rf_audit/fem_xsec.py`). Geometry follows `docs/research/JLC_8LAYER_STACK.md` and `gen/stack.py`: 0.2104 mm 7628 (εr 4.4), 35 µm copper, 15 µm mask (εr 3.8), and grounded coplanar pours. The mask convention is deliberately the same so that this tests the numerical method rather than changing the physical assumptions.

| gap / width | `sim/xsec_result.json` | Independent FEM |
|---|---:|---:|
| 0.25 / 0.300 mm | 50.63 Ω, εeff 3.325 | **49.576 Ω, εeff 3.3033** |
| 0.20 / 0.282 mm | 50.57 Ω, εeff 3.298 | 49.295 Ω, εeff 3.2720 |
| 0.30 / 0.318 mm | 49.47 Ω, εeff 3.356 | 49.199 Ω, εeff 3.3346 |

The independent secant solution for 50 Ω at a 0.25 mm gap is **0.29452 mm**, versus the project’s rounded 0.300 mm. The 1.05 Ω (2.1%) difference does not change the conclusion that the fitted geometry is nominally 50 Ω. Etch profile, dielectric tolerance, and mask-thickness variation were not swept.

### F2 — End launch

The committed footprints match Amphenol 132322 drawing rev D, page 1: 4.25×1.50 mm signal pad, 3.95×1.50 mm ground pads beginning 0.30 mm inboard, 2.77 mm centre-to-ground pitch, top and bottom ground pads, 0.76 mm pin reaching 3.81 mm, and a 6.35 mm flange. The committed J1300/J1350 pad dimensions and pitch reproduce these values exactly. All six inner layers are relieved and the signal pad sees B.Cu ground; `hardware/checks/launches.json` also reports the voids clear.

The final saved solve (`el8_In1toIn6_t025.log`) uses a 180×175×146 grid (4.599 M cells), nominal 70 µm transverse/50 µm vertical fine mesh, eight-cell PML on all boundaries, a coax input port, and an MSL output port. It reaches −40 dB energy after 35,784 timesteps. Re-reading the saved NPZ gives:

- worst S11 = **−23.0765 dB at 6.0 GHz** over 4.9–6.0 GHz;
- S11 = −24.0309 dB and S21 = −0.0710 dB at 5.8 GHz;
- `|S11|²+|S21|² = 0.987742` at 5.8 GHz, so the result is not non-passive.

The taper/void sweeps support the selected 0.25 mm taper; no new solve was run. However, all final geometries use effectively one mesh density, the log warns of an unused PEC primitive, and `4×0.2104+3×0.2 = 1.4416 mm` is the model’s outer-reference spacing. The connector drawing calls for a nominal 1.57 mm board and JLC’s copper-inclusive stack totals 1.6028 mm. These are model uncertainties, not evidence that the hardware launch fails. The 23.1 dB claim should remain explicitly “simulated.”

### F3 — As-laid extraction, cascade, and C5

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

- actual-table path: `51||110 = 34.8447 Ω`, tap ratio `34.8447/(1000+34.8447) = 0.033671`;
- current model: `51||1000 = 48.5252 Ω`, tap ratio `48.5252/(1000+48.5252) = 0.046280`.

The modeled detector level is therefore `20log10(0.046280/0.033671) = **2.7625 dB**` high (2.8 dB rounded; the exact value depends on frequency interpolation). This does not show a board wiring fault, but detector thresholds must not be taken from that model without calibration.

### F4 — RF layout rules measured on board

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

### G2 — Buck harmonics, LDO rejection, and ferrites

U320/U330 use 9.09 kΩ RT, selecting the TPS62933F’s 2.1 MHz FCCM operating point (datasheet pp.3 and 7). The 59.0k/10k and 37.4k/10k feedback dividers give 5.520 V and 3.792 V from the 0.8 V reference (p.16). `supply_spurs.py` uses those actual voltages, 4.7 µH inductors, two 22 µF output capacitors, and ten triangle-current harmonics.

The worst buck-originated path in the saved result, **with every bead replaced by a wire**, is 1.695 µV at 10.5 MHz into a detector-comparator input: 0.231% of its 0.733 mV threshold LSB. The worst window-comparator path is 1.609 µV at 2.1 MHz. These bounds also use 0 dB load rejection where a part has no MHz specification, so the missing ferrite curve cannot conceal a larger 2.1 MHz harmonic under that model.

The bead sweep gives 30–252 kHz corners, Q 1.5–12.1, and direct-load peaks up to 21.3 dB. At 2.1 MHz those same networks are already 58.5–74.1 dB down. TPS7A94 rejection is taken from figures 6-4/6-6 and TPS7A20 from figures 5-61/5-63. No buck-harmonic fix is indicated. The unclosed items are the actual MPZ1608S601A measured curve and amplification of low-frequency load/control transients near the bead resonances.

### G4 — TX→RX supply and pour isolation

Useful separation exists: separate 5V0_RX/5V0_TX LDOs, separate synthesizer LDOs, FB1390/FB1391 for the two gain-block buses, PA on its own 8 V LDO, and 56.5 mm between the antenna-launch centre lines. No RF trace has a supply pour as its nearest reference.

However, 12V_BUS, 5V5_SW, 3V8_SW, and all three ground planes are shared. The 5V5_GB_TX/RX split occurs only after beads from the same buck. Cold capacitors and ferrites cannot be treated as ideal opens at 5.8 GHz: the generic small-cap models are inductive by then, and no measured ferrite curve is present. Shield cans were dropped. These facts do not prove excessive coupling, but they do not establish the 100 dB target either.

`sim/aslaid/pdn.py` is rev-A-specific: its docstring and code use `+5V_RF`, In2 supply islands, ADL5611 chokes, and rev-A bench files. Rev B uses different rails and In2 for signals. It cannot answer rev-B G4 as written. The smallest valid closure is the planned bench measurement with TX OUT loaded, RX IN terminated, and the receiver 500 MHz away; if pre-order evidence is mandatory, build a current-In4/shared-bus transfer model first.

## Known C5: concrete low-band fix proposal

### Population changes

Use measured Murata models already on disk, with no schematic topology change:

| Chain | Reference | Baseline | Proposed |
|---|---|---:|---:|
| RX | L811 and L831 | 18 nH, LQW15AN18NG00D | **3.3 nH, LQW15AN3N3G00D** |
| RX | C1350 | 100 pF | **22 pF, GJM1555C1H220JB01D** |
| TX | L761 | 18 nH, LQW15AN18NG00D | **3.3 nH, LQW15AN3N3G00D** |
| TX | C774 | 0.3 pF | **0.1 pF, GJM1555C1HR10WB01D** |
| TX | C1300 | 100 pF | **2.2 pF, GJM1555C1H2R2WB01D** |

The 3.3 nH parts preserve the PMA RF-IN DC path; this is why capacitive substitution was rejected. The model substitutions use the same 0402 footprints and existing copper.

### Predicted effect

Numbers are from the frozen committed board and the unmodified cascade/judge. Baseline and candidate are evaluated in the same process; the saved committed baseline differs by less than 0.05 dB from regeneration.

| Metric | RX baseline | RX proposed | TX baseline | TX proposed |
|---|---:|---:|---:|---:|
| Worst 4.9–6.0 GHz margin | −1.7705 dB | **−0.9298 dB** | −2.8599 dB | **−0.9979 dB** |
| Worst 3.9–7.2 GHz margin | −1.7705 dB | **−1.6408 dB** | −4.3070 dB | **−2.7091 dB** |
| Gain at 5.2 GHz | 35.2239 dB | **36.3640 dB** | 34.0768 dB | **35.9412 dB** |
| Gain at 5.8 GHz | 35.5409 dB | **35.9217 dB** | 34.0255 dB | **34.0997 dB** |

Thus RX is a **PASS** under `cascade.judge`. TX is **0.0021 dB inside** the core 1 dB threshold and has no robust pass margin, but the known low-band shortfall is removed. **The unmodified TX judge still reports one failure: 2.709 dB at 6.95 GHz.** Do not represent this as full release-gate closure.

### Rejected alternatives

- Fitting C775=0.3 pF makes TX 5.0 GHz gain 0.99 dB worse and deepens its C5 shortfall by 1.04 dB. Keep it DNP for this candidate.
- Moving the existing shunts onto their pins changes RX worst margin by only +0.013 dB and TX C774 by +0.25 dB; useful layout hygiene, insufficient as C5 repair.
- Exact manufacturer 18 nH input-shunt part substitution is worse (RX −3.24 dB, TX −3.89 dB core margin). Vendor output-choke substitutions have little effect.
- Added antenna-line lengths (0.5–28 mm), sub-1 pF series blocks, added shunt capacitors/inductors at active pins, and a two-element series-L/shunt-C search did not close both chains.

### Validation required before production

1. Obtain measured PE43711 and ADL5375 complex S-parameters (and preferably HHM1907B1), then rerun this exact A/B comparison. The current model phase uncertainty exceeds 1 dB.
2. Use two engineering boards or an RF coupon: one baseline and one proposed population. Measure S11/S21 from 3.9–7.2 GHz at the same DSA state and bias conditions, with 50 Ω fixtures and launch calibration.
3. Check RF-IN-to-ground DC continuity after changing the inductors, RX noise figure/gain, TX output at +20 dBm, PA compression and stability, and antenna bias-tee operation.
4. Require at least 0.5 dB of headroom below the 1 dB C5 threshold (shortfall no more than 0.5 dB), not merely the modelled 0.0021 dB. Separately close the 6.95 GHz TX residue before calling all RF gates passed.
5. Calibrate TX attenuation with self-test using RF-01’s 5.6–8.4 dB starting range, not the stale 13 dB instruction.

## Checked and found right

- Independent FEM supports the 0.300/0.25 mm line as nominally 50 Ω (49.58 Ω).
- End-launch land dimensions, pin reach, ground-pad pitch, inner-layer voids, and final saved S11 are consistent; no new 1–2 h solve was needed.
- MAX2871 reference coupling, RF pull-ups, unused-output connection, RSET, and filter-pin capacitors are correct.
- ADL5380 ADJ/ENBL, balun topology, THS4541 source load/common mode, ADL5375 baseband pin voltage/current limits, PE43711 serial startup, and PMA supplies/Iadj are correct.
- TCXO/VCXO output types, CDCLVD1204 bias/swing/edge rates, unused outputs, and REF IN/OUT termination topology are correct subject to RF-08.
- Every measured RF signal via has a ground via within λ/20, and no RF line uses a supply pour as its nearest reference.
- The buck fundamental/harmonic bound is comfortably below comparator threshold steps even with no ferrite attenuation.

## Limitations and reproduction commands

### Limitations

- This was a static/read-only audit plus small linear-network evaluations. I did **not** run build, `final_checks`, DRC/ERC, release generation, installation, network access, or a new openEMS solve.
- No measured IC S-parameters, HHM1907B1 model, MPZ1608S601A curve, or molded 1 µH RF model was available. No parts-stock claim was checked.
- The C5 candidate is an analytical A/B proposal using the project’s cascade and measured passive files, not independent electromagnetic proof. The TX wide-band gate remains open.
- LO power at 5.8 GHz, joined-LVDS-driver regulation, large-signal PA behavior/stability, detector video bandwidth, and TX→RX radiated/supply isolation still require bench evidence.
- THS4541 was reviewed only where it meets the demodulator/RF chain, as requested.
- The clone’s generated `hardware/` board changed externally during the audit. All reported geometry was rerun against `work/rf_audit/CostasLink-FMC.f66d640.kicad_pcb`, extracted with `git show` from the requested commit. No design file was edited by this audit.

### Reproduction

Run from `~/pcbs/CostasLink-FMC/design-reviews/2026-12-16_Kimi-K3.1-Pro`:

```sh
git -C project show f66d640:hardware/CostasLink-FMC.kicad_pcb \
  > work/rf_audit/CostasLink-FMC.f66d640.kicad_pcb
git -C project show f66d640:sim/aslaid/out/cascade.json \
  > work/rf_audit/cascade.f66d640.json
mkdir -p work/rf_audit/tmp
export PYTHONDONTWRITEBYTECODE=1
export ASLAID_PCB="$PWD/work/rf_audit/CostasLink-FMC.f66d640.kicad_pcb"
export TMPDIR="$PWD/work/rf_audit/tmp"
export MATCH_PROCS=1
EM=~/.local/micromamba/envs/em/bin/python

python3 work/rf_audit/fem_xsec.py
$EM work/rf_audit/layout_audit.py
$EM work/rf_audit/device_sensitivity.py
$EM work/rf_audit/c5_large_shunts.py
$EM work/rf_audit/c5_final_candidates.py
$EM work/rf_audit/c5_tx_refine.py
$EM work/rf_audit/c5_vendor_parts.py
$EM work/rf_audit/c5_selected.py
```

`c5_selected.py` writes no design files and finishes with `RX selected []` (PASS) and the single TX 6.95 GHz failure. Detailed JSON/log evidence is under `work/rf_audit/`; `fem_xsec.json`, `layout_audit.json`, `device_sensitivity.json`, `c5_final_candidates.json`, and `c5_tx_refine.json` contain the numbers quoted above. The C775 rejection was reproduced with:

```sh
cd project
$EM sim/aslaid/match_search.py eval tx
$EM sim/aslaid/match_search.py eval tx C775=0p3
```
