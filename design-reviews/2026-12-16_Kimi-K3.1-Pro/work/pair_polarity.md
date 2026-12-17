# CostasLink-FMC rev B differential-pair polarity audit

**Design reviewed:** commit `f66d640b4baf992861307cdad44cf1e63ec03880` (`f66d640`).  
**Scope:** independent audit 2 and D1 only; no overall manufacturing verdict. All design reads were from `project/` and its `datasheets/` link. No network, installation, build, `final_checks`, or design edit was used.

## Verdict

**No unintended schematic/netlist or placed-pad polarity reversal was found.** The intentional TLV3801 double swaps, both LO crosses, and ADC channel-B turnover are present as documented. The TX resistor-array pad mapping and every used FMC P/N carrier mapping agree with the committed board.

This is **not yet an end-to-end sign-closure pass**:

- **PP-01 (major):** executable ADC capture/sign correction is absent. `I = −B`, the interleaved A/B DCO edge, and required SPI setup are documentation, not tested gateware in this commit.
- **PP-05 (note):** the YC124 resistor-array and HHM1907B1 balun maker documents are absent locally. Their circuit topology is checked, but maker-internal pairing/phase is not independently closed here. The current VITA standard and the ZC706/ZedBoard primary pin-map documents are also absent; UG1182 supplies an actual-PDF VITA cross-check.

## Findings

| ID | Severity | Confidence | Place | Finding | Smallest fix |
|---|---|---|---|---|---|
| PP-01 | Major | Verified | `gateware/fastpath/fastpath.v:6`; `sim/lock/carrier_loop.py:8`; `gen/blocks2.py:404-446`; `docs/INTERFACES.md:74` | No production ADC capture exists. The required channel-B sign correction, interleaved channel order, DCO edge, and SPI register/update sequence are unimplemented and untested here. Wrong capture mirrors I or exchanges I/Q and can prevent the intended loop from working. | Implement and simulate the ADC receiver: set interleaved mode and apply the shadow-register update, capture A=+Q and B=−I with offset-binary centering, constrain the DCO edge, and test known +I/−I/+Q/−Q patterns on every carrier. Document any external firmware dependency explicitly. No PCB change is indicated. |
| PP-02 | Minor | Verified | `docs/BRINGUP.md:113`; `gateware/constraints/zedboard_lpc.xdc`; `gen/fmc_pins.py:FAMILY` | Bring-up says ZedBoard/ZC706 “VADJ at 1.8 or 2.5 V”, but the HR constraints require 2.5 V for `LVDS_25` outputs and internal termination. A ZedBoard at 1.8 V has no valid generated termination setup. | Require ZedBoard J18=2.5 V in bring-up and the carrier table. If 1.8 V must be supported, provide external 100 Ω terminations and a separate constraint set with internal termination disabled. |
| PP-03 | Minor | Verified | `tools/pair_polarity.py:27-95`; `gen/fmc_pins.py:162` | The polarity checker is model-only and FMC-only. It misses every non-FMC pair, comparator input sense, THS feedback, ADC clock/data semantics, and carrier/firmware sign handling. Unknown pin signs are accepted, and missing carrier `fpga_pn` evidence is skipped. | Add table-driven endpoint/pin-function assertions for all paths in this report, run them on `board_input.json` and the committed PCB pads, reject unknown/missing P/N evidence, and add carrier/XDC and ADC capture tests. |
| PP-04 | Note | Verified | `gen/blocks2.py:63-66`; `gateware/fastpath/fastpath.v:6` | A common LO reversal leaves `I×Q` unchanged, but it is not literally invisible to an absolute BPSK decision: `SGN_I` and absolute window decisions flip until the loop/lookup convention absorbs the 180° phase change. No explicit LO-sign firmware compensation is present. | Qualify the comment and add a known-sign loop/decision test. If the intended loop locks to +I or the decision tables absorb the half-turn, record that requirement; no routing change is needed. |
| PP-05 | Note | Verified evidence gap | `gen/floorplan.py:139`; `T850`; `docs/research/FMC_FACTS.md:1-20`; `build/fmc_carriers.json` | Local primary evidence is missing for YC124 array pairing, HHM1907B1 balun phase, the current VITA 57.1 text, and ZC706/ZedBoard pin maps. | Add the maker/carrier documents to the local read-only datasheet set and encode their pairing rules in the independent checker. Retain UG1182 Figure A-1 and the rev-1.0 schematic as witnesses. |

### PP-01 detail: what the ADC correction must mean

The AD9251 starts in offset-binary format unless configured otherwise. With mid-code `M`, channel B satisfies approximately `B_code − M = −kI`; recovery is `I ∝ −(B_code − M) = M − B_code`, not simply raw-code `0 − B_code`. Truncation to the eight wired high bits must occur with a documented rounding/saturation rule. The actual PDF establishes the interleaved A-then-B sequence on channel-A pins (E6, Figure 3), but the design document leaves the capturing DCO edge to implementation/bench confirmation. `gateware/fastpath/fastpath.v` is explicitly a timing placeholder and has no ADC ports; `sim/lock/carrier_loop.py` explicitly says the gateware is not written.

## Method and evidence codes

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

## Pair tables

### 1. Window and sign comparators: nine true FMC LVDS pairs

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

### 2. Seven single-threshold inputs: true FMC LVDS pairs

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

### 3. Carrier reference clock: one true FMC LVDS pair

| Pair | P path | N path | Intended/actual sign | Evidence | Verdict |
|---|---|---|---|---|---|
| REF_CLK | U640.9 OUTP0—`REF_CLK_P`→J101.H4, CLK0_M2C_P | U640.10 OUTN0—`REF_CLK_N`→J101.H5, CLK0_M2C_N | OUTP/OUTN are not crossed; selected clock's rising-edge sense is preserved. Full input/switch paths are in §6 | E8,N,B,C | PASS |

### 4. Eight TX FPGA-LVDS pairs through resistor arrays and networks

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

### 5. Non-FMC analog/digital differential paths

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

### 6. Clock input pairs and pseudo-differential clock use

| Path | Full source/switch/series path | Complement or output | Polarity consequence | Evidence | Verdict |
|---|---|---|---|---|---|
| CDCL IN0, TCXO or REFIN | Y600.3 `TCXO_OUT`→U660.3 B1, or U651.5 `REFIN_SQ`→U660.1 B2; U660.6 S chooses B1 low/B2 high. U660.4 A=`REF_TX_SRC`→U665.2 A→U665.4 Y=`CLK0_DRV`→R6400.1–2→`CLK0_LINE`→C6400.1–2→`CLKIN0_P`→U640.6 INP0 | U640.7 INN0=`VAC_REF`; R6402 from `CLKIN0_P` to VAC_REF. Output is REF_CLK in §3 | Analog switch and Schmitt buffer are noninverting. IN_SEL low selects IN0; no P/N exchange | E7/E8/E9,N,B | PASS—single-ended into P with biased N, not a driven differential pair |
| CDCL IN1, VCXO | Y610.3 `VCXO_OUT`→U615.2 A→U615.4 Y=`CLK1_DRV`→R6410.1–2→`CLK1_LINE`→C6410.1–2→`CLKIN1_P`→U640.3 INP1 | U640.4 INN1=`VAC_REF`; R6412 bias. IN_SEL high selects IN1 | Same REF_CLK output polarity; source selection does not invert | E8,N,B | PASS—pseudo-differential input |
| ADC sample clock | Y690.3 `ADC_OSC`→C691.1–2→`ADC_CLKP`→U910.1 CLK+ | U910.2 CLK−=`ADC_CLKN`→C692.1–2→GND | Approved single-ended 1.8 V CMOS topology; CLK+ edge sense not crossed | E6,N,B | PASS—pseudo-differential, not LVDS |
| ADC_DCO at FMC | U910.24 DCOA=`ADC_DCO`→J101.G2, CLK1_M2C_P | J101.G3, CLK1_M2C_N→R101.1–2 (1 kΩ)→GND | Single-ended CMOS clock on P, no driven complement. Interleaved channel identity depends on capture edge | E6,N,B,C | Electrical PASS; capture PP-01 |

Unused CDCL outputs 1–3 are open; MAX2871 RFOUTB_P/N on both synthesizers are tied to their RF supply as the unused-output instructions require. They are not silently omitted used pairs.

### 7. ADC digital outputs to FMC: CMOS, not LVDS pairs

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

## Intentional swaps and compensation summary

| Feature | Hardware sign | What it changes | Compensation found |
|---|---|---|---|
| 16 FMC TLV3801 comparators (9 windows/sign + 7 inputs) | Signal on IN− and OUT− on P, OUT+ on N | Two inversions cancel; P>N means sense above threshold | Normal `IBUFDS`; no inversion required. Hardware verified |
| REFIN TLV3801 U650 | Same double swap into SN65LVDT2 A/B | Above-threshold REFIN produces high R and preserves clock edge | Noninverting receiver/switch/buffer verified; no inversion required |
| RX and TX LO | Synthesizer P→mixer LOIN, N→LOIP | Common 180° rotation; both RX axes or TX carrier, not a one-axis mirror | No explicit firmware compensation. Costas `I×Q` is blind; absolute bit/window convention needs PP-04 test |
| THS4541 I/Q arms | HI→IN+, LO→IN− with RUN feedback crossed | +2I and +2Q, **not** inverted | None needed; datasheet RUN figure and feedback rule verified |
| ADC channel B | I_AMPP→VIN−B, I_AMPN→VIN+B | B=−I, one-axis mirror if read directly | Documented `I=−B`, but executable compensation and channel-edge test absent: PP-01 |
| TX LVDS | P→BBxP, N→BBxN through equal arrays/networks | Positive unit on intended axis | Direct `OBUFDS`; no inversion needed |

## D1 — FMC pinout against VITA 57.1 and every carrier

### D1 result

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

### Every used pair/group and carrier ball map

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

### D1 notes on single-ended paths

- OUT0–OUT5 use independent legs of LA06/LA10/LA33. Each reaches its SN74AXC1T45 A pin 3, then B pin 4 noninverting to the corresponding LMG1025 input; there is no differential complement to audit. Optional OUT4/5 are absent only on ZCU102 J4.
- SPI_SCLK/MOSI/CS_STROBE/LOOP_HOLD/TX_ENABLE use U400 A1/A2/A6/A7/A8 (pins 3/4/8/9/10) to B1/B2/B6/B7/B8 (pins 21/20/16/15/14), noninverting. SPI_MISO uses U405 B4→A3; ADC select uses U407 B4→A3. These are SE assignments even though both legs of an FMC pair are occupied.
- ADC_DCO_N is not an FPGA-driven complement: it is only J101.G3 through R101 to ground. Treating CLK1 as an LVDS pair in firmware would be wrong; the XDC correctly defines only single-ended `adc_dco`.

## Missing checks and blind spots

1. **Scope of `tools/pair_polarity.py`:** it discovers only `_P/_N` nets touching J101. Its “26 pairs” line means 25 true LVDS pairs plus the special single-ended ADC_DCO base. It cannot see REFIN, LO_RX/TX, DEM/THS/ADC analog pairs, the Q integrator, the RF balun, or the two CDCL pseudo-differential inputs.
2. **Unknown is treated as acceptable:** its `sign()` result zero passes an endpoint. Printed endpoints are truncated, and a net reaching any chip stops the walk, so later chip-to-chip polarity can disappear from the result.
3. **Intentional swaps are only output exceptions:** `SWAPS={"TLV3801":("OUT-","OUT+")}` does not assert IN−/IN+ sense, THS RUN feedback, LO cross, ADC-B inversion, or any sign consequence in RTL.
4. **No physical/datasheet proof in the upstream checker:** it builds the model and hardcodes array pairing `n→9−n`; it does not read the committed board or maker documents. This audit independently matched the physical pads but could not close the missing YC124/HHM1907B1 documents.
5. **Carrier evidence can silently disappear:** the generator checks P/N only when `fpga_pn` is populated. Current used pairs all have evidence and pass, but a future missing function string would skip rather than fail. The detailed ball-map sources for ZC706/ZedBoard are not present locally for this independent re-read.
6. **Carrier revision and voltage are part of polarity/signal identity:** ZCU102 rev D remaps functional pairs; ZedBoard at 1.8 V invalidates the generated HR termination setup. Neither condition is a copper P/N swap, but both can look like one in operation.
7. **Firmware is the largest blind spot:** no executable ADC-B negation, offset-binary centering, DCO channel-edge test, interleave register sequence, or production sign-decision test exists in the commit. Direct fastpath `IBUFDS`/`OBUFDS` confirms only the timing placeholder's convention.
8. **Absolute BPSK wording:** `I×Q` invariance does not by itself prove `SGN_I` or an absolute window LUT is invariant to an LO half-turn. This needs a functional test, not another netlist-only pass.

## Coverage and what was found right

- Followed **25 used FMC LVDS pairs**: 9 window/sign, 7 external-input, 8 TX, and REF_CLK.
- Followed the **17th TLV3801**, REFIN, through SN65LVDT2 and the reference switch into the CDCL clock path.
- Followed both MAX2871 A outputs through every pull-up/DC block to both mixer LO pin pairs; unused B outputs were also accounted for.
- Followed ADL5380 IHI/ILO and QHI/QLO through source resistors, both THS4541 RUN input/feedback networks, all nine window/sign destinations, both ADC analog inputs, and the Q analog integrator. The RF balun path was also traced.
- Followed all eight TX pairs through all four physical resistor arrays, common summing nodes, 174 Ω series resistors, shunts, trim injection, and ADL5375 pins.
- Followed both CDCL single-ended inputs, REF_CLK, ADC sample clock, ADC_DCO, and all eight ADC data lines. Unused ADC and clock-buffer outputs were explicitly classified.
- Checked all 71 used FMC positions against the VITA transcription and actual UG1182 grid, every used pair on all five carrier sites, all five XDC files, bank voltages, P/N functions, clock capability, and option omissions.
- Verified the committed placed board, not just the model: 2,766/2,766 expected pad mappings and 16/16 TX array legs match; working/committed pad-net assignments are identical.
- Re-ran the existing read-only checker: zero failures for its coverage. Its output is in `work/pair_polarity/upstream_pair_polarity.log`.

## Limitations

1. **No YC124 or HHM1907B1 PDF:** array and balun topology is verified from design/placed pads, but maker-internal electrical pairing/phase remains an evidence gap (PP-05). No polarity failure is asserted without that evidence.
2. **No current VITA 57.1 standard PDF:** the direct standard text was not read. The actual UG1182 VITA figure and the project's 2008-rule transcription agree completely; 2010/2019 changes outside the used grid are outside this audit.
3. **No ZC706/ZedBoard primary pin-map guides locally:** their generated two-source maps and XDCs are internally consistent and independently cross-checked, but not independently re-derived from primary PDFs under the no-network rule. ZCU102 does not have this limitation.
4. **Copper connectivity versus pad-net polarity:** the committed board's pad/net assignments were independently parsed. A fresh geometric copper-connectivity extraction, DRC, impedance check, assembly orientation inspection, or final gate was deliberately not run.
5. **No production firmware or bench measurement:** ADC capture, SPI contents, absolute LO/data sign, and VCXO control sign are not proven by this hardware audit. `sim/lock` is a design simulation, not executable carrier gateware.
6. **Later carrier revisions:** the ZCU102 map is verified for rev 1.0; rev D needs another map, and the requested rev-1.1 change document was not locally available.

## Reproduction commands and artifacts

Run from `~/pcbs/CostasLink-FMC/design-reviews/2026-12-16_Kimi-K3.1-Pro`:

```sh
python3 work/pair_polarity/trace_pairs.py | tee work/pair_polarity/trace_pairs.log
mkdir -p work/pair_polarity/tmp
PYTHONDONTWRITEBYTECODE=1 TMPDIR="$PWD/work/pair_polarity/tmp" \
  python3 project/tools/pair_polarity.py | tee work/pair_polarity/upstream_pair_polarity.log
python3 work/pair_polarity/datasheet_pages.py | tee work/pair_polarity/datasheet_pages.log
python3 work/pair_polarity/check_fmc.py | tee work/pair_polarity/check_fmc.log
python3 work/pair_polarity/check_zcu102.py | tee work/pair_polarity/check_zcu102.log
python3 work/pair_polarity/build_report.py
python3 work/pair_polarity/validate_report.py | tee work/pair_polarity/report_validation.log
```

`trace_pairs.py` reads the committed PCB with `git -C project show HEAD:hardware/CostasLink-FMC.kicad_pcb`. `datasheet_pages.py` invokes `pdftotext` on the actual local PDFs and records only page locations. `document_availability.log` records the absent-document searches. `traces.json`, `fmc_checks.json`, and `zcu102_checks.json` contain structured results; `report_validation.log` records the final 46-signal/path-coverage assertions. No datasheet text or images are reproduced in this report.
