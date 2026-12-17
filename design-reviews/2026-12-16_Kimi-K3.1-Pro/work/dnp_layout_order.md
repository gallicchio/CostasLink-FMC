# CostasLink-FMC rev B: independent DNP, hand-repair, layout and order audit

Scope: commit `f66d640`, mandatory DNP audit 4, A4, A5 (`pair_check` pulse-line rule only), E1–E6, and section 8 layout/manufacturing items not assigned to the RF reviewer. Sources are restricted to `project/` and its local datasheets. No build, `final_checks`, installation, network access, or tracked-file edit was performed.

## Verdict and findings

**Do not order this release unchanged.** Remove solder paste from all 14 DNP pads and correct or explicitly override the Gerber job's incorrect physical stack-up metadata, then regenerate and inspect the package. The current copper DRC report is clean, all 164 hand-repair operations are present as intended, and no DNP fitted state creates a model-level supply/logic short. Those checks do not clear the two release defects.

| id | severity | confidence | area | finding | smallest fix |
|---|---|---|---|---|---|
| DNP-1 | major | verified | audit 4 / E4 | All seven DNP footprints (14 pads) have paste flashes in the release Gerbers. | Remove the paste layers from DNP pads at `gen/board.py:1162`; regenerate and require zero DNP paste flashes. |
| E4-1 | major | verified | E1 / E4 | `.gbrjob` declares 0.035 mm copper throughout and uniform 0.1857 mm dielectrics, contradicting JLC08161H-7628. | Write the real physical stack into the board before export (or remove the misleading job and supply an unambiguous stack note); verify the regenerated job. |
| E2-1 | minor | verified | E2 / E6 | Actual TX joined nodes are 74.5–81.0 mm, but the line model and placement exemptions assume 14–33 mm. The existing model gives 15.5–16.2% post-modulator overshoot at actual lengths, not the documented roughly 10%. | Evaluate the actual distributed geometry and either accept the measured margin explicitly or move the arrays back beside the modulator. |
| E2-2 | minor | geometry verified; waveform likely | E2 / E6 | OUT0–OUT5 are 34.5–112.6 mm, 0.10 mm single-ended routes with only 10 kΩ pull-downs and no series/far termination. The 40 Ω driver model predicts 20–33% first-incident overshoot on the solved line impedances. | Exercise actual carrier IBIS at 1.8/2.5 V; add source-series places or narrow the acceptance rationale after that check. |
| E6-1 | minor | verified | E4 / E6 | Release gates can succeed with missing LCSC codes or reported footprint mismatches; `final_checks` also ignores `gen/project.py`'s exit status. | Append these conditions to the failure list and monitor the project-generation subprocess. |
| E5-1 | note | verified | E5 | Actual third back fiducial is at (159.5, 12), while order notes and `floorplan.py` say (111.5, 12). All six fiducials do plot correctly. | Update the documentation/source coordinate used for preview instructions. |

## Snapshot and limitations

The requested commit is `f66d640`. The supplied working board was already modified. The committed board has SHA-256 `d93a02b63b81f76737931898810298eafd4a6c6cf2bacb9d190beb5178eb600d`; the preserved current snapshot has `3eb66445dcc9043207c8e6c1c8b812d928828f516996e931e74f83cdf07e9dc0`. Its coordinates are in the generator frame; the committed board is translated +25,+25 mm. After subtracting 25 mm, only 3/9,995 track segments and 2/2,973 vias differ at all, and those residuals are only 0.0001 mm serialization rounding (four pad comparisons likewise). Geometry below therefore uses the snapshot without treating serialization changes as design changes. The snapshot has 9,995 track segments, 2,973 vias, 838 footprints and 44 filled-zone entries.

## Mandatory audit 4: seven DNP capacitors, both ways

### Model and parity matrix

`work/dnp_layout_order/dnp_model_audit.py` builds the circuit in memory and runs `Circuit.check()` over all eight states in `build_model.STATES`. It changes no files except its JSON result. With all seven off there were **zero findings**. Fitting each one alone produced **zero new findings, zero removed findings and zero errors**, for every one of the seven; fitting all seven together did the same. This is not evidence that the model simulated their analog function:

- `_connected()` removes DNP nodes from live-node counting.
- `_supplies()`, `_levels()`, `_backpower()` and `_conflicts()` skip DNP instances.
- `_dividers()` and `_sources()` omit them as possible current paths, and `_rest_low()` omits their DC loading.
- All seven devices are passive capacitors, so the no-new-finding result proves only that their intended nets have no modelled DC supply/logic conflict. It does not test RF matching, FDA stability, bandwidth, I/Q balance, or transients.

Physically fitting a part changes no board copper, net assignment or schematic parity: the footprints and both nets already exist and the current DRC is clean. A deliberate production fit must instead clear the model/schematic DNP flag so the BOM/CPL includes it. The present BOM and native position export exclude all seven; **the paste Gerbers nevertheless include all 14 pads**.

### Seven-row both-ways table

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

## A4: every hand-repair operation

### Electrical disposition by group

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

### All 164 operation dispositions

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

## A5: pulse-line ground-via rule only

**No numerical challenge to the accepted 2.5 mm rule.** Only four vias on `PULSE_NETS` exist. Measuring centre-to-centre against every ground via gives:

| pulse via | nearest ground via | round-trip at 7.1 ps/mm | verdict |
|---|---:|---:|---|
| IN0_JACK at (33.40,27.10) | 1.562 mm | 22.2 ps | worst actual, still below 2.5 mm |
| REFIN_TAP at (160.70,26.60) | 0.804 mm | 11.4 ps | pass |
| IN1_JACK at (34.20,26.60) | 0.728 mm | 10.3 ps | pass |
| REFIN_TAP at (159.50,26.60) | 0.658 mm | 9.3 ps | pass |

The 2.5 mm limit itself is a 35.5 ps round-trip. Compared with the board's fastest specified comparator edge (135 ps), the actual worst is 16% and the limit 26%; compared with the LMG1025's specified 650 ps rising edge into 220 pF, they are 3% and 5%. This does not prove every external detector waveform is benign, but it gives no numeric basis to reject the accepted rule or demand another route. No other `pair_check` rule was reviewed here.

## E1: DRC rules and exclusions

### Rules against the local JLC eight-layer process data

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

### What the exclusions hide

- `End-launch pad at the edge` is broader than its comment: the condition covers **any item in J1300/J1350**, not only the centre signal pad. The current launch geometry passes the independent Gerber check, so no present edge fault was found. Narrow the exception to the intended signal pads on the next rule cleanup.
- `missing_courtyard`, footprint/library mismatches, `track_not_centered_on_via`, silk overlap/copper/edge, text height/thickness and footprint attribute checks are ignored. `thin_joins.py`, release footprint checks, parity and `silk_marks.py` cover parts of those blind spots, not all of them. In particular, they do not make stale silk PNGs valid evidence of readability.
- `tools/drc.py` fails on errors and unconnected items, not warnings. The current report has no warnings, so this is a gate robustness issue rather than a concealed present violation.
- DRC does not inspect paste, BOM/CPL content, physical stack-up selection, via-fill order, fiducial camera visibility, termination, or analog return quality. The DNP paste and wrong job stack are therefore real faults despite the clean report.

No additional present copper short or unconnected net was found beyond those scopes.

## E2: latency nets on copper

### Signal-integrity findings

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

## E3: functional placement and noise neighbours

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

## E4/E5: release and human-readable manufacturing audit

### Release artifact audit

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

### BOM values, packages and voltage ratings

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

### Order-page and assembly rules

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

## E6: blind gates and omitted checks

### Structural blind spots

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

### Tools/simulations not called by `final_checks`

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

## Checked-right items

- All seven DNP configurations are intentional opens at DC; every individual and combined in-memory fitted model run has zero new findings, and no pad-to-pad short or parity change is created by fitting.
- All 164 hand-repair operations are exact against the preserved board. All 14 repaired non-power signal nets are whole with no dangling track ends. Added supply paths have appropriate widths and bounded resistance.
- MAST_RX_EN is a static enable, not a latency signal; its DC resistance is negligible and the TXI1/IN4 pair metrics still pass.
- The accepted pulse rule has only four affected vias; the worst actual return distance is 1.562 mm, comfortably inside 2.5 mm.
- Current DRC is clean. The manufacturing clearances, via/hole rules, CPWG/pair clearances, mask-dam supplement and launch checks are otherwise consistent with the local JLC process data.
- The release archive is complete and valid; PTH via count matches the board exactly, the profile is correct, and the BOM excludes every DNP ref with no duplicate or locally missing part code.
- Every fitted capacitor selection has at least 1.5× rating margin over its worst modeled direct rail voltage. Native placement has zero board mismatches and correct top/bottom populations.
- All six fiducials are present on both faces with correct copper/mask geometry. Via-in-pad count is 313 and the order notes correctly require filling/capping.
- Connector names/limits and all 103 required orientation marks are present; no mark is printed over or hidden after assembly. Current loop-filter pickup and pair reports have no failures.
- Functional placement keeps the buck switch nodes and charge pump away from the sensitive nodes scanned, groups the ADC clock with the ADC, and keeps the MAX2871 filter passives close. The optional integrator's closest logic injection is small and isolated in default operation.

## Limitations and reproduction commands

### Limitations

1. The working board changed after the commit, so all geometry is explicitly tied to the preserved snapshot/hash above, not silently to the raw committed board. The +25,+25 mm page transform explains the coordinate-frame difference; normalized copper and pads match except for the 0.0001 mm serialization residuals counted above.
2. I did not run build, DRC, `final_checks`, release generation, routing, installation or network jobs. DRC/loop/pair results are parent-generated evidence. My targeted checks are the scripts below and the native position export.
3. Full JLC-transformed CPL, code/footprint reports and placement preview were absent. No current stock or online process verification was attempted. Native rotations are not a substitute for the 43 unchecked footprint/code pairs.
4. No SPICE, carrier IBIS transient, mixed-layer coupled-line field solve, FDA stability run or new RF cascade was performed. OUT waveform numbers are first-incident bounds using the existing 40 Ω/line models; joined-node numbers reuse `sim/tx_line.py` but still lump its distributed branches. C775 uses the existing as-laid comparison; other DNP effects are first-order analog assessments.
5. Signal-connected capacitor voltage assessment is by local circuit domain, not an exhaustive charged-cable/ESD fault sweep. Generic catalogue codes were not independently re-fetched. Courtyard overlap and every silk label's final body visibility were not independently rendered; the archived PNGs are stale.
6. The RF chains, power-pin transcription, connector geometry and other agents' assigned subjects were outside this report. No other reviewer directory was read.

### Commands actually run (successful forms)

From the review directory, with bytecode generation disabled:

```sh
cd project
git rev-parse --short HEAD
git status --short
git show HEAD:hardware/CostasLink-FMC.kicad_pcb | sha256sum
cd ..
mkdir -p work/dnp_layout_order
cp project/hardware/CostasLink-FMC.kicad_pcb work/dnp_layout_order/board_snapshot.kicad_pcb
(cd project && git show HEAD:hardware/CostasLink-FMC.kicad_pcb) > work/dnp_layout_order/board_committed.kicad_pcb
sha256sum work/dnp_layout_order/board_snapshot.kicad_pcb

PYTHONDONTWRITEBYTECODE=1 python3 -B work/dnp_layout_order/dnp_model_audit.py
PYTHONDONTWRITEBYTECODE=1 python3 -B work/dnp_layout_order/hand_repair_audit.py
python3 -B work/dnp_layout_order/hand_repair_table.py
PYTHONDONTWRITEBYTECODE=1 python3 -B work/dnp_layout_order/topology_audit.py
PYTHONDONTWRITEBYTECODE=1 python3 -B work/dnp_layout_order/neighbor_audit.py
PYTHONDONTWRITEBYTECODE=1 python3 -B work/dnp_layout_order/release_audit.py

PYTHONDONTWRITEBYTECODE=1 python3 -B project/tools/fastpath_lengths.py \
  work/dnp_layout_order/board_snapshot.kicad_pcb
PYTHONDONTWRITEBYTECODE=1 python3 -B work/dnp_layout_order/latency_table.py
PYTHONDONTWRITEBYTECODE=1 python3 -B project/tools/via_in_pad.py \
  "$PWD/work/dnp_layout_order/board_snapshot.kicad_pcb"

~/.local/kicad10/AppDir/AppRun kicad-cli pcb export pos --format csv --units mm \
  --side both --use-drill-file-origin -o work/dnp_layout_order/pos_native.csv \
  work/dnp_layout_order/board_snapshot.kicad_pcb

# Existing tx_line response, at the four measured joined-node lengths (results in tx_joined_node_actual.json)
PYTHONDONTWRITEBYTECODE=1 python3 -B - <<'PY'
import sys, json
sys.path.insert(0, 'project/sim')
import tx_line as T
rows = []
for net, mm in [('TXQ_JN', 74.5), ('TXQ_JP', 75.9), ('TXI_JN', 80.5), ('TXI_JP', 81.0)]:
    pin, rf = T.response('C', mm, 35.1)
    rows.append(dict(net=net, mm=mm, z0=35.1,
                     at_the_pin=T.measure(pin), after_750_MHz=T.measure(rf)))
json.dump(rows, open('work/dnp_layout_order/tx_joined_node_actual.json', 'w'), indent=1)
print(rows)
PY
```

Additional small read-only Python probes reconciled DNP pad degrees/branches, drill tool counts, paste component blocks, fiducial circles, native positions, bottom-side convention, local part selections and capacitor ratings; their persistent results are `topology_results.json`, `release_results.json`, `pos_native.csv`, `cap_voltage_audit.json`, `neighbor_results.json`, `hand_repair_results.json`, and `dnp_model_results.json`. No datasheet text or image is reproduced in this report.

## Verified patch addendum (2026-12-16 follow-up)

Four separately applicable patches were prepared without board generation, rerouting or a full release:

| patch | exact change | focused verification |
|---|---|---|
| `patches/DNP-remove-paste.patch` | Adds `remove_paste(fp)` in `gen/board.py`, removing both paste layers with `GetLayerSet()/SetLayerSet()` and calling it in the existing DNP branch. Copper, mask, DNP/BOM/position behavior are untouched. | `dnp_paste_verify.py` applied the actual patched function and ran paste-only exports before/after. All 14 DNP pads lost paste; every non-DNP pad's paste/copper/mask layer set was unchanged and every fitted Gerber component block was byte-identical. Top 1850→1840, bottom 1068→1064, total 2918→2904 flashes. See `dnp_paste_verify.log/.json`. |
| `patches/E4-stack-metadata.patch` | Adds the JLC08161H-7628 physical stack writer to `gen/stack.py` and routes all three `gen/board.py` save paths through one wrapper. Non-eight-layer generation remains a no-op. | `stack_metadata_verify.py` ran the actual writer, a subsequent KiCad save, and an F.Cu-only export. `.gbrjob` contains F/B copper 0.035 mm, all six inner layers 0.0152 mm, prepregs 0.2104 mm and cores 0.2000 mm in the required order. The N=6 file was unchanged. See `stack_metadata_verify.log/.json`. |
| `patches/E6-release-failure-gates.patch` | Makes missing fitted LCSC codes and every `FC.report()` `nbad` hard failure; replaces the unmonitored `gen/project.py` subprocess with `step("the project's design rules", ...)`. The pre-existing `NOT_MET` return/exit change is not included or reverted. | `e6_failure_gates_verify.py`: valid mocked release returned 0; missing-code and footprint-`nbad` injections each returned 1; `gen/project.py` used the monitored step; an injected nonzero exit entered `NOT_MET`. The existing `patches/E6-final-checks-exit-status.patch` applied unchanged in the combined test. See `e6_failure_gates_verify.log/.json`. |
| `patches/E5-fiducial-doc.patch` | Changes only the order note's third back-fiducial coordinate to the actual board's (159.5,12) and labels it as the actual board position. | Source board still has B.Cu and B.Mask circles at (159.5,12). `gen/floorplan.py` was deliberately not changed: it generates the physical mark and moving it was outside scope. |

`git diff --check` passed for every source diff and all combined changes. Each patch applied independently to a fresh f66d640 clone; all four applied together, and each passed `apply --check` against the current concurrent tree. Combined modified Python files compile. Applied files byte-matched the tested sources. `patch_apply_validation.log` records these results and the unchanged exit-patch compatibility check. Temporary apply clones and prototype files were removed; test scripts and logs remain under `work/dnp_layout_order/`.

**Omissions / unverified work.** No full board generation, release, DRC, CPL preview or online process check was run. No generator-side fiducial move and no alternative stack implementation was included. Nothing requested remains unpatched because of uncertainty; all four delivered patches have focused verification.
