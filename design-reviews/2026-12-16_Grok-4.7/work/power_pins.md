# Power pins, CostasLink-FMC rev B

Read-only check of every IC type on the board. For each supply pin (and the trap pins called out in the review brief): the datasheet pin name for the package actually used, the recommended range (not the absolute maximum), the net on one representative refdes, the rail voltage from `docs/MODEL_CHECKS.md`, and a verdict.

Line numbers are newline counts in `project/datasheets/txt/*.txt` (same numbering as the part-file cites and a normal editor). Python `splitlines()` also breaks on form feeds and will not match. Where pdftotext mixed two columns, the page was re-extracted with `pdftotext -layout -f N -l N` and that is said below.

## How the build loads a part

`gen/lib.py` `ic()` uses `gen/parts/<key>.json` when that file exists (every IC here except the 80 MHz oscillator), and otherwise `gen/parts/a`. `gen/parts/b` is not loaded. `osc80()` is a function in `lib.py`, not a JSON file. `variant()` copies the parent file's supplies, so U310 (TPS7A2018) is checked against `tps7a20.json`, whose OUT range is the 3.3 V option.

No pin-number swap on a supply pin was found between a and b. The supply-limit disagreements that are real, not a unicode hyphen, are in the findings: THS4541 b has null Vs– limits; TPS259470 b omits OUT; PMA pin 8 is a supply in a/build and an analog pin named under key `VDD` in b (same 5/6/7 and 7.6/8.4/9 numbers). OPA2388 and TLV3801 a/b diffs are a hyphen in the pin name, or `pas` vs `pwr` on the TLV3801 thermal pad. Build files match a.

Exposed pads are pin `EP` in the part file and the next numeric pin on the board (9, 11, 13, 17, 21, 25, 33, 65). That is the same pad, not a missing pin.

## Rails used below

From `docs/MODEL_CHECKS.md` (the regulator circuits match these setpoints). Bead nodes are the tree rail minus the model's 0.05 V `filtered()` drop.

| Rail | Volts |
|---|---|
| 5V0_RX, 5V0_TX, 5V0_OUT | 4.91 to 5.05 |
| 5V0_A | 5.02 to 5.18 |
| 5V5_SW | 5.38 to 5.66 (bead node 5.33 to 5.61) |
| 2V5 | 2.44 to 2.51 |
| 3V3_PLL_RX, 3V3_PLL_TX, 3V3_A, 3V3_D, 3V3_CMP | 3.23 to 3.37 |
| 1V8_ADC | 1.76 to 1.84 |
| N2V5 | −2.60 to −2.40 |
| 3V8_SW | 3.70 to 3.88 (bead node 3.65 to 3.83) |
| 8V0_PA | 7.84 to 8.16 |
| 12V_BUS | 11.30 to 12.60 |
| 12P0V | 11.40 to 12.60 |
| 12V_JACK | 10.00 to 15.00; JACK_IN is 0.55 V below that |
| 3P3VAUX | 3.13 to 3.46 |
| VADJ | 1.71 to 1.89 (ZCU102), 2.5 (ZC706/ZedBoard), or 0 (blank EEPROM / VADJ not up) |
| FAN_12V | 11.25 to 12.60 |
| MTX_FEED, MRX_FEED | 9.35 to 15.00 |

40 IC types, 100 U*/Y* refdes. No other U* or Y* value is on the board.

## Non-OK rows

Eleven non-OK rows in `power_pins_findings.json`: seven board **OUT OF RANGE** (TLV3801 IN+, ADS7953 +VBD, LMG1025 IN−, U1400 ILM, U200 OVLO, U350 OVLO at a 20 V laptop, VCXO VC) and four **PART FILE RANGE** (TPS7A2018 OUT copied as 3.3 V, PMA3-83LN+ 5–6 V interpolated, THS4541 b null Vs–, TPS259470 b missing OUT). The three that matter most are the TLV3801 input floor, the ADS7953 supply order, and the fan eFuse ILM resistor.

---

## TLV3801 (TLV3801DSGR) — U650, U900–U908, U1000–U1060

Package WSON-8 DSG, Table 5-1 (`tlv3801.txt` L162–L175). Build file `gen/parts/tlv3801.json`. VCC limits are relative to VEE, and the checker subtracts the other rail (`model.py` `_supplies`), so 2.7 V is the (VCC−VEE) minimum, not an absolute VCC floor. The file does not also check (VCC−GND). Table 5-1 does not mention the exposed pad; Table 5-2 (TLV3802 only, L217) says connect the pad to VEE. The board ties the pad to VEE, which is GND on the single-supply parts.

| Pin | Name | Need | Cite | Net (refdes) | Rail | Verdict |
|---|---|---|---|---|---|---|
| 6, 7 | VCC | Split: (VCC−VEE) 2.7–5.25 and (VCC−GND) 2.4–5.25. Single: (VCC−VEE) 2.7–5.25 with VEE=GND. Abs 5.5 | L279–L281, L237 | 2V5 (U650, U1000–U1060); 3V3_CMP (U900–U908) | 2.44–2.51; 3.23–3.37 | OK. Split (VCC−VEE) 4.84–5.11. (VCC−GND) 2.44 vs 2.4 min, 40 mV. Single 3.23–3.37 |
| 3 | VEE | VEE < GND in split mode; tie to GND for single supply. Abs: VEE not above GND | L280, L173 | N2V5 (split); GND (U900–U908) | −2.60 to −2.40; 0 | OK |
| 2 | GND | Ground | L175 | GND, all | 0 | OK |
| 9 | Thermal pad | Not in Table 5-1. Family note (TLV3802) says tie to VEE | L217 | N2V5 (split); GND (single) | same as VEE | OK |
| 5 | IN+ | WSON input VEE+1.5 to VCC+0.1 | L282 | REFIN_REF (U650); INx_REF (U1000–U1060) | see note | **OUT OF RANGE** on the split-supply parts |

Split-supply input note. The threshold is a 10k over 15k divider from a 0–5 V DAC to N2V5, buffered by an OPA2388 on the same rails (`blocks2.py` L469, L502–L503). At N2V5 = −2.50 that is −1.0 to +2.0 V, and −1.0 V is exactly the floor (VEE+1.5). The rail is −2.60 to −2.40. At −2.40 the divider bottom is −0.96 V and the floor is −0.90 V, so the bottom of the designed span is 60 mV illegal. The top (about 2.0 V) is inside VCC+0.1. U900–U908 are single-supply (VEE=GND, VCC=3V3_CMP); their input floor is 1.5 V, and they are not on this divider. Their supply pins are in range. Input common-mode of U900–U908 was not re-derived.

## LMG1025-Q1 (LMG1025QDEERQ1, DEE) — U1101, U1111, U1121, U1131, U1141, U1151

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 3 | VDD | 4.75 to 5.25. Abs 5.75 | lmg1025.txt L162, L142 | 5V0_OUT, all six | 4.91–5.05 | OK |
| 2 | GND | Ground | pin table | GND | 0 | OK |
| 7 | Thermal pad | GND | part file / board | GND | 0 | OK |
| 1 | IN+ | 0 to VDD. Abs −0.3 to VDD+0.3 | L163, L143 | OUTx_3V3 from the AXC (3.23–3.37) | VDD 4.91–5.05 | OK. 3.37 < 4.91. VIH max threshold 2.6 V, so 3.3 V is a valid high |
| 6 | IN− | 0 to VDD | L163 | TX_INH, all six | pulled to 5V0_TX | **OUT OF RANGE** |

IN− is pulled to 5V0_TX by R795 (10k) when the open-drain U795 is off (`blocks2.py` L252, L584). 5V0_TX and 5V0_OUT are separate TPS7A94s, each 4.91–5.05. Worst case the pin is 5.05 V while VDD is 4.91 V: 140 mV over the recommended max, inside the abs max of VDD+0.3 (5.21 V). Clamp current through 10k is about 14 µA. Not an abs-max violation.

## ADS7953 (ADS7953SRHBR, RHB) — U1220

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 21, 32 | +VA | 2.7 to 5.25. Abs 7. Must be ≥ +VBD | ads7953.txt L720, L3770–L3773 | 3V3_A | 3.23–3.37 | OK as a voltage; see +VBD |
| 28 | +VBD | 1.7 to +VA (ROC). Section 10 also says 1.7 to 5.25, and "the analog supply is always greater than or equal to the digital supply" | L721, L3773 | 3V3_D | 3.23–3.37 | **OUT OF RANGE** |
| 1, 22, 27, 33 | AGND, BDGND, EP | Ground | pin table | GND | 0 | OK |
| REFP | reference | ROC 2.0 to 3.0. EC tables taken at 2.5 ± 0.1 | L722, L779 | TEL_REF, from 2V5 through 10 Ω | 2.44–2.51 | OK vs ROC. 2.44 is 60 mV below the 2.5±0.1 V condition the EC tables use. Part file has no VREF supply entry |

+VA (U280) and +VBD (U290) are separate TPS7A2033s, each 3.23–3.37. Nothing forces them to track. Worst case +VBD is 0.14 V above +VA. The part file's +VBD vmax of 5.25 is the section-10 number and does not encode "≤ +VA".

## TPS259470A (TPS259470ARPWR) — U200, U350, U1301, U1351, U1400

Recommended table `tps25947.txt` L341–L365. Abs max IN/OUT 28 V (L284), EN/UVLO and OVLO 6.5 V (L296–L298). EC tests the part at VOVLO = 0 V (L387), so grounding OVLO to disable it is the datasheet's own condition, not a violation of the 0.5 V programming minimum. b omits the OUT supply; a/build has OUT max 23, abs 28. No pin-number disagreement.

| Pin | Name | Need | Cite | Who | Got | Verdict |
|---|---|---|---|---|---|---|
| 5 | IN | 2.7 to 23. Abs 28 | L344 | U200 12P0V; U350/U1301/U1351 JACK_IN; U1400 12V_BUS | 11.40–12.60; 9.45–14.45 in the declared jack window; 11.30–12.60 | OK. A 20 V laptop on the jack is still under 23 (and the TVS is 20 V standoff) |
| 6 | OUT | up to min(23, VIN+20). Abs 28 | L345 | 12V_BUS, MTX_FEED, MRX_FEED, FAN_12V | inside the IN window | OK |
| 1 | EN/UVLO | max 5 V (pull up through ≥350k if the source can exceed 5 V) | L346, L360 | U200/U350: 402k/54.9k from IN. U1301/U1351: GPIO with 100k to GND. U1400: 100k to 3V3_D | U200 at 12.6 V ≈ 1.51 V; at 28 V ≈ 3.4 V. GPIO/3.3 V pull-up ≤ 3.46 | OK |
| 2 | OVLO | 0.5 to 1.5 when used as a divider. Abs 6.5. Threshold 1.183–1.223 rising | L347, L434 | U200 = JACK_GOOD. U350 = OV_JACK. U1301/U1351/U1400 = GND | see below | **OUT OF RANGE** on U200 at the top of the jack window |
| 9 | ILM | 549 to 6650 Ω | L354 | U200 2.67k; U350 1.33k; U1301/U1351 6.65k; U1400 9.09k | 6.65k is exactly the max | **OUT OF RANGE** on U1400. Others OK |
| 7 | DVDT | capacitor rating VIN+5 V. Pin itself internally limited | L348, L301 | 10 nF to GND on each | pin voltage not a DC rail | OK as a connection. Capacitor voltage rating was not in the netlist |
| 10 | ITIMER | capacitor rating 4 V | L353 | 2.2 nF to GND | not a DC rail | OK as a connection |
| 4 | FLT | max 5 V | L349 | pulled to 3V3_D | 3.23–3.37 | OK |
| 3 | AUXOFF | max 5 V. Open-drain | L351 | U350 drives JACK_GOOD; others open | divider 1.2–1.8 V | OK |
| 8 | GND | Ground | L241 | GND | 0 | OK |

U200 OVLO. JACK_GOOD is 402k/56.2k from JACK_IN (`blocks.py` L93–L94). The design note says 1.3 to 1.8 V while the jack is good, so the FMC eFuse stays off. At a 12 V jack (JACK_IN ≈ 11.45) the pin is about 1.40 V, inside 0.5–1.5. At the declared 15 V jack (JACK_IN ≈ 14.45) it is about 1.77 V, over the 1.5 V recommended max, under the 6.5 V abs max, and still above the 1.2 V threshold so the priority mux still works. Leakage is only specified for 0.5–1.5 V (L436).

U350 OVLO is 402k/34.8k, trip about 15.1 V on JACK_IN (pin at the 1.2 V threshold). Inside 1.5 V in the declared window. A 20 V laptop, which `MODEL_CHECKS.md` treats as a state, puts about 1.55 V on the pin: just over 1.5, under 6.5. Same verdict, smaller margin, fault state rather than the declared window.

U1400 ILM. R1401 is 9.09k, chosen for about 0.37 A (`blocks2.py` L705). The recommended window stops at 6650 Ω / 0.5 A. The limit is not a specified operating point.

## PMA3-83LN+ — U760, U810, U830

Mini-Circuits sheet, 12-lead 3×3. Pin 8 is RF-OUT & DC-IN. Fed through 39 nH from 5V5_GB_* (`blocks2.py` gain_block, L262). Ground pad pin 13 to GND. NC pins 1, 3–7, 9–10 tied to GND; 11 and 12 open.

The sheet does not print a 5.0–6.0 min/max. Features say "single +5V or +6V" (L32, L52). L122 "Device Operating Voltage (VDD) +6.0 +5.0 V" is the two characterization columns (L87), which the part file read as vmin/vmax. Abs max DC on VDD is +7 V (L145). a/build stores that under the pin name, kind `pwr`; b stores the same numbers under key `VDD` and marks the pin `ana`.

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 8 | RF-OUT & DC-IN | Characterized at +5 and +6. Abs +7. No printed window | pma3_83ln.txt L32, L122, L145 | TX_D_OUT, RX_L_OUT, RX_G_OUT, each through 39 nH | 5V5_GB 5.33–5.61 | OK on the board: between the two characterized voltages, under +7, choke present. **Part file 5.0–6.0 is an interpolation** |

## PMA3-83MP+ — U770

Pin 8 is RF-OUT & VDD, through 33 nH and 0 Ω from 8V0_PA (`blocks2.py` L222–L225). Pin 12 Iadj, 3.48k/1k from 8V0_PA (L235–L236). Ground pad to GND.

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 8 | RF-OUT & VDD | Table: 7.6 / 8.0 / 8.4. Page 1 also says operates over +5 to +8. Abs +9 | pma3_83mp.txt L56, L124, L157 | TX_P_OUT via 33 nH | 7.84–8.16 | OK. Choke and 0 Ω present. a/b same name/kind split as the LN, same numbers |
| 12 | Iadj | Characterized at +1.7 V. Abs +2.0 | L87, L128, L155 | PA_IADJ | 8 V × 1/4.48 = 1.75 to 1.82 | OK |

## AD9251-80 (AD9251BCPZ-80, LFCSP-64) — U910

No separate internal LDO pin. SENSE selects the reference. VREF and VCM are bypass pins, not rails.

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 49, 50, 53, 54, 59, 60, 63, 64 | AVDD | 1.7 to 1.9. Abs 2.0 | ad9251.txt L190; abs L457 area | 1V8_ADC | 1.76–1.84 | OK |
| 10, 19, 28, 37 | DRVDD | 1.7 to 3.6. Abs −0.3 to 3.9 | L191; abs L458 | VADJ | 1.71–1.89 or 2.5 when up; 0 when off | OK at 1.8 and 2.5. When VADJ is off, 0 V is outside recommended and inside abs max. SPI and CSB are in the same VADJ domain (U400 A-side, U407, CS pull-up to VADJ), so they are not driven above DRVDD+0.3 |
| 56 | SENSE | AGND to 0.2 V selects the internal 1.0 V reference. Tied to AVDD disables it | PDF p.23 Table 10 (`pdftotext -layout -f 22 -l 24`; the txt mixes columns) | GND | 0 | OK. Internal reference selected |
| 55 | VREF | bypass when internal ref is used. Abs −0.3 to AVDD+0.2 | pin text | ADC_VREF, 1 µF and 100 nF to GND (`blocks2.py` L423–L424) | not a rail | OK. Not shorted |
| 57 | VCM | bypass | pin text | ADC_VCM, 100 nF to GND | not a rail | OK |
| 65 | exposed paddle | must be soldered to PCB ground | L563 | GND | 0 | OK |

a/b disagree on CLK± kind (`in` vs `lvds_in`) and a hyphen in VIN−. Not a supply limit or a pin number.

## MAX2871 (MAX2871ETJ+, TQFN-32) — U500, U520

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 6, 10, 16, 17, 28, 32 | VCC_CP, VCC_PLL, VCC_RF, VCC_VCO, VCC_DIG, VCC_SD | 3.0 to 3.6. Abs 3.9 | max2871.txt L104, L81 | 3V3_PLL_RX (U500), 3V3_PLL_TX (U520) | 3.23–3.37 | OK. Instances differ only in which 3.3 V PLL rail |
| 24 | REG | internal regulator output; place 1 µF to GND | L791; board `blocks2.py` L54 | REG_RX / REG_TX, 1 µF to GND | not shorted to a rail | OK. Not left open, not shorted |
| 22 | RSET | 2.7k to 10k | L148 | RSET_*, resistor to GND | — | OK as a connection (value not re-measured here) |
| 14, 15 | RFOUTB_P/N | unused differential output tied directly to VCC_RF | L1063–L1064 | same 3.3 V PLL rail | 3.23–3.37 | OK |
| 33 | EP | GND | pin table | GND | 0 | OK |
| TUNE (charge pump filter) | VCO tune | 0.5 to VCC−0.5. The table is split across two lines by pdftotext | L200–L201 | passive loop filter from CP_OUT. No higher rail | CP compliance stays inside the 3.3 V supply | OK. No external tune voltage above the rail |

Digital inputs are on 3V3_D while VCC is a PLL 3.3 V rail. Abs max of other pins is VCC+0.3 (L82). Worst-case cross-rail high is 3.37 vs VCC min 3.23, inside VCC+0.3. Not flagged.

## CDCLVD1204 (RGT) — U640

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 5 | VCC | 2.375 to 2.625. Abs 2.8 | cdclvd1204.txt L200, L176 | 2V5 | 2.44–2.51 | OK |
| 1, 17 | GND, EP | GND | pin table | GND | 0 | OK |
| 8 | VAC_REF | 1.1 to 1.35 at 2.5 V (output, bypassed) | L303 | VAC_REF | generated | OK. Unused INN tied to VAC_REF, as the sheet requires |
| IN | LVCMOS high | VIH max = VCC. Abs max VI = VCC+0.2 | L244, L177 | clock inputs | — | Supply pin OK. A first-edge transient the design calculates at 2.52 V is above VCC min (2.44) and inside VCC+0.2 (2.64). Not a DC connection error; not flagged |

## DAC60508Z (RTE) — U930, U931, U932

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 7 | VDD | 2.7 to 5.5. Abs 6 | dac60508.txt L388, L356 | 5V0_A, all three | 5.02–5.18 | OK. Gain-of-2 on the internal 2.5 V ref needs headroom to VREF/DIV (L1676, ROC L398: divider disabled, VDD 3.3–5.5, VREFIN max = VDD/2). At 5.02 V, VDD/2 is 2.51, so 2.5 V has 10 mV. The alarm text is about a wrong divider setting, not this 10 mV |
| 16 | VIO | 1.7 to 5.5. Abs 6 | L390 | 3V3_D | 3.23–3.37 | OK |
| 1 | REF | internal reference output; ≥150 nF to GND. Abs −0.3 to VDD+0.3 | L1670, L360 | DAC_REFx, 150 nF to GND (`blocks2.py` L460) | not a rail | OK. Not shorted |
| 6, 17 | GND, EP | GND | pin table | GND | 0 | OK |

## DAC8551 (DGK) — U620

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 1 | VDD | 2.7 to 5.5. Abs 6 | dac8551.txt L17 | 3V3_A | 3.23–3.37 | OK |
| 2 | VREF | 0 to VDD | pin / ROC | VREF_VC, 3V3_A through 100 Ω, 1 µF to GND | 3.23–3.37, ≤ VDD | OK |
| 8 | GND | GND | pin table | GND | 0 | OK |

VOUT (VC_DAC) can reach VREF. That is legal for the DAC. It is not legal for the VCXO control pin; see Y610.

## AD8317 (LFCSP) — U790, U840

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 7 | VPOS | 3.0 to 5.5. Abs 5.7 | part file cite checked against the VPOS operating row | 3V3_A, both | 3.23–3.37 | OK |
| 2, 9 | COMM, EPAD | GND | pin table | GND | 0 | OK |

VSET is tied to VOUT (the log-detector closed loop), not to a supply. OK.

## ADL5375-05 — U740

Only two supply pins. Datasheet names are VPS1 and VPS2, not a separate VCCLO/VCCBIAS.

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 18, 24 | VPS1, VPS2 | 4.75 to 5.25. Abs 5.5 | adl5375.txt L295; abs-max table lists VPOS 5.5 | 5V0_TX | 4.91–5.05 | OK |
| 1 | DSOP | Logic high min 2.0 V. No DSOP abs max in the abs-max table (VPOS 5.5, baseband 0–2 listed; DSOP is not) | L292, abs table | TX_INH, pulled to 5V0_TX | 4.91–5.05, same rail as VPS | OK. High disables the RF output. 5 V is above the 2.0 V high level and not above the supply |
| EP 25 | EP | GND | pin table | GND | 0 | OK |

## ADL5380 — U850

Datasheet names are VCC1, VCC2, VCC3. There is no separate VCCLO or VCCBIAS pin on this package.

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 6, 13, 24 | VCC1, VCC2, VCC3 | 4.75 to 5.25. Abs 5.5 | adl5380.txt L112, L196 | 5V0_RX | 4.91–5.05 | OK |
| 7 | ENBL | active-low; GND or open fully enables | pin text | GND | 0 | OK |
| 19 | ADJ | open is the default bias | pin text | open | — | OK. Not a supply pin |
| EP 25 | EP | GND | pin table | GND | 0 | OK |

## SKY13370-374LF — U780

No VDD pin. V1 and V2 are the DC control, and they are the supply. Part file `supplies` is empty, so the model does not check them. Pins exist as inputs. Not a missing pin.

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 1, 3 | V1, V2 | High 1.8 to 5.0. Abs 6 | sky13370.txt L159 (Table 3), L82 | ST_V1, ST_V2 from TCA6408A on 3V3_D, 100k pulldowns | 3.23–3.37 when high; 0 when low | OK |
| 5, 7 | GND, exposed pad | GND | pin table | GND | 0 | OK |

## Oscillators

### TCXO TC32H4-25.000-33GNDTNL — Y600

Sheet lists three nominal supplies and no tolerance and no absolute maximum (`tcxo25.txt` L20). The "33" in the MPN is not decoded by the sheet. Part-file VCC limits are null, which matches that. Pin 4 is VCC on the industry 4-pad drawing the part file uses; the txt has no separate pin table.

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 4 | VCC | nominal 3.3 V column (also 1.8 and 2.5 columns). No window printed | L20 | 3V3_PLL_TX | 3.23–3.37 | OK against the 3.3 V column. No tolerance to test |
| 1 | E/D | tied high to run | part file | 3V3_PLL_TX | same | OK as a tie-high enable |
| 2 | GND | GND | — | GND | 0 | OK |

### VCXO SX3V25.000B20100F30TNN — Y610

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 4 | VDD | 3.3 V ±10% (2.97 to 3.63). No abs max in the sheet | vcxo25.txt L80 | 3V3_PLL_RX | 3.23–3.37 | OK |
| 2 | GND | GND | — | GND | 0 | OK |
| 1 | VC | 0.3 to 3.0. Center 1.65. Impedance ≥ 5 MΩ. No abs max | L106, L103, L115 | VCXO_VC | DAC8551 full scale is 3V3_A | **OUT OF RANGE** if the DAC (or the analog path through U630) is at full scale |

Path: U620 VOUT → TS5A3159 → 100 Ω series → VCXO_VC, 10 nF to GND (`blocks2.py` L149–L156). The 100 Ω is not a divider (VC input ≥ 5 MΩ). VREF is 3V3_A, 3.23–3.37, so a full-scale code exceeds 3.0 V. Software may never command that. The hardware allows it. Medium confidence.

### 80 MHz XO 7X80000600 — Y690

No txt. Limits from the PDF (`datasheets/rf/osc80/txc_7x_series_cmos_xo_revA_2023-11-27_C5203597.pdf`, page 1 Table 1 and page 3 pinout) and from `lib.osc80()` (1.62–1.98, abs 4.0). Not a JSON part file, so every pin looks "board only" in the extract. The pin numbers match the PDF.

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 4 | VDD | 1.8 V ±10% (also 2.5 and 3.3 options). This MPN is the 1.8 V, 80 MHz part | PDF p.1 "Supply Voltage 1.8, 2.5, 3.3 (±10%)" | 1V8_ADC | 1.76–1.84 | OK |
| 1 | OE | High or open = run. VIH min 70% VDD | PDF p.2 | 1V8_ADC | same as VDD | OK |
| 2 | GND | GND | PDF p.3 | GND | 0 | OK |

## SN74AXC1T45 — U405, U407, U1100–U1150

DBV. VCCA pin 1, VCCB pin 6, DIR pin 5 referenced to VCCA.

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 1 | VCCA | 0.65 to 3.6. Abs 4.2. Ioff allows either supply at 0 | sn74axc1t45.txt L211, L21, L1098 | VADJ, all eight | 1.71–1.89 or 2.5 when up; 0 when off | OK when up. VADJ off is the Ioff state the sheet specifies, not a recommended-operating point |
| 6 | VCCB | 0.65 to 3.6 | L212 | 3V3_D | 3.23–3.37 | OK |
| 5 | DIR | referenced to VCCA | L21, L221 | GND on U405/U407 (B→A); VADJ on U1100–U1150 (A→B) | same domain as VCCA | OK |
| 2 | GND | GND | — | GND | 0 | OK |

U407 CS_ADC_N is pulled to VADJ, the DRVDD domain, not to 3.3 V.

## SN74AXC8T245 — U400

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 1 | VCCA | 0.65 to 3.6. Ioff, either supply may be 0 | sn74axc8t245.txt L266 area, same family wording as the 1T45 | VADJ | 1.71–1.89 or 2.5, or 0 | OK, same Ioff note |
| 23, 24 | VCCB | 0.65 to 3.6 | L267 area | 3V3_D | 3.23–3.37 | OK |
| 2, 11 | DIR1, DIR2 | DIR1 to VCCA (A→B on the SPI write side); DIR2 low (B→A on the read side) | pin table | VADJ; GND | VCCA domain | OK |
| 12, 13 | GND | GND | — | GND | 0 | OK |

## Other logic, I2C, switches

All of these are on a 3.23–3.37 V rail (or 3P3VAUX 3.13–3.46) inside the recommended window. GND pins are on GND. No instance is on a different voltage class except where noted.

| Part | Refs | Supply pin | Need | Cite | Net | Verdict |
|---|---|---|---|---|---|---|
| SN74LVC138A | U402 | 16 VCC | 1.65–3.6, abs 6.5 | sheet ROC | 3V3_D | OK |
| SN74LVC1G06 | U401, U795, U1210 | 5 VCC | 1.65–5.5, abs 6.5 | sheet ROC | 3V3_D | OK |
| SN74LVC1G17-Q1 | U615, U665, U670 | 5 VCC | 1.65–5.5, abs 6.5 | sheet ROC | 3V3_PLL_RX, 3V3_PLL_TX, 3V3_A | OK. Three rails, same window |
| SN74LVC1G3157 | U660 | 5 VCC | 1.65–5.5, abs 6 | sheet ROC | 3V3_PLL_TX | OK. S from a 3.3 V GPIO |
| SN74LVC2G04 | U403 | 5 VCC | 1.65–5.5, abs 6.5 | sheet ROC | 3V3_D | OK |
| SN65LVDT2 | U651 | 1 VCC | 2.4–3.6, abs 4.0 | sheet ROC | 3V3_A | OK |
| TS5A3159A | U630, U638 | 5 V+ | 1.65–5.5, abs 6.5 | sheet ROC | 3V3_A | OK. IN is a 3.3 V GPIO |
| PE43711 | U750, U820 | 2 VDD | 2.3–5.5, abs 5.5 | pe43711.txt L104 area | 3V3_PLL_TX (U750), 3V3_A (U820) | OK. Control pins are in the VDD domain of each part |
| TCA4307 | U1205 | 8 VCC | 2.3–5.5, abs 7 | sheet ROC | 3P3VAUX | OK. READY pulled to VCC with 10k, as the sheet asks |
| TCA6408A | U1200, U1201 | 15 VCCI, 14 VCCP | each 1.65–5.5, abs 6.5 | sheet ROC | both 3V3_D | OK. Same rail, so no VCCI/VCCP order issue. EP to GND |
| TCA9555 | U1202 | 21 VCC | 1.65–5.5, abs 6.0 | sheet ROC | 3V3_D | OK. EP to GND |
| M24C02-W | U101 | 8 VCC | 2.5–5.5, abs 6.5 | sheet ROC | 3P3VAUX | OK |

## OPA2388 — U635, U652, U1001, U1021, U1041, U1061

Recommended supply is the total, (V+)−(V−), 2.5 to 5.5 (dual ±1.25 to ±2.75). Abs 6. Part file V+ is relative to V− with those limits; V− limits are null on purpose. b is missing the V− entry because of the hyphen in the name, not a different number. a has null V− limits.

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 8 | V+ | total supply 2.5–5.5 | opa2388.txt L15 | 3V3_A (U635); 2V5 (the other five) | 3.23–3.37; 2.44–2.51 | OK |
| 4 | V− | the other side of that total. Split |V−| within ±2.75 | same ROC | GND (U635); N2V5 (others) | 0; −2.60 to −2.40 | OK. Split total 4.84–5.11. |V−| max 2.60 < 2.75 |

## THS4541 — U860, U870

Single supply 2.7 to 5.4, split ±1.35 to ±2.7. Abs total 5.5 (`ths4541.txt` L28, L216). Build/a: Vs+ 2.7–5.4 abs 5.5, Vs− −2.7 to 0. b has Vs– with null limits. That is an a/b supply-limit disagreement. The build uses a.

| Pin | Name | Need | Cite | Net | Rail | Verdict |
|---|---|---|---|---|---|---|
| 10 | Vs+ | 2.7 to 5.4 single-supply. Abs 5.5 | L216, L28 | 5V0_A | 5.02–5.18 | OK. 220 mV under 5.4, 320 mV under abs max |
| 5 | Vs− | 0 in single supply; −2.7 to 0 if split | L28 | GND | 0 | OK |

## TPS7A9401 — U220, U230, U240, U250, U1160

IN recommended 1.7 to 5.7, abs 6.0 (`tps7a94.txt` L228, L188). OUT 0.4 to VIN−VDO, also up to 5.5 in the EC window (L229). EN_UV trip 1.20–1.25 V (L368), abs −0.3 to 6.0 (L188). NR/SS is the reference node, current set by Rset, capacitor 1 to 100 µF recommended (L235); the board uses 4.7 µF. FB_PG is the feedback divider, not a supply.

| Pin | Name | Need | Who | Got | Verdict |
|---|---|---|---|---|---|
| 1, 2 | IN | 1.7–5.7, abs 6.0 | U220/U230/U240/U1160 from 5V5 through a bead; U250 from 3V8 through a bead | 5.33–5.61 (raw bus 5.66, still under 5.7); 3.65–3.83 | OK. Tight on the 5.5 V parts: 40 mV if the bead drop is zero, about 90 mV with the model's 0.05 V drop |
| 9, 10 | OUT | 0.4 to VIN−VDO | 5V0_RX/TX/OUT 4.91–5.05; 5V0_A 5.02–5.18; 2V5 2.44–2.51 | dropout from the bead node is enough at the stated loads | OK |
| 8 | SNS | tied to OUT | same net as OUT | — | OK |
| 3 | EN_UV | turn-on 1.25 V max. Abs 6 | U220/U230/U240/U1160: 100k from their own IN. U250: CMP_EN = VADJ×100/110 | IN divider is under 5.7. CMP_EN is 1.55 V at VADJ 1.71, above 1.25. 0 V when VADJ is off, which is the intended shutdown | OK |
| 7 | NR/SS | Rset to GND, 4.7 µF. Pin sits at the reference, which is the output voltage | 33.2k (5 V parts), 34.0k (5.10 V), 16.5k (2.475 V) | voltage equals VOUT, inside the OUT range | OK |
| 5 | FB_PG | feedback, ~0.2–0.3 V sense, not a rail | divider from OUT | not a supply | OK |
| 4 | PG | open drain, pulled to 3V3_D | RAILS_PG | 3.23–3.37 < 6 abs | OK |
| 6, 11 | GND, EP | GND | GND | 0 | OK |

## TPS7A4700 — U210

IN 3 to 35, abs 36. OUT 1.4 to 20.5 by the ANY-OUT pins. EC condition is program pins OPEN unless grounded (`tps7a47.txt` L295, L905). Grounding a pin adds its voltage to the 1.4 V reference.

| Pin | Name | Need | Net | Rail | Verdict |
|---|---|---|---|---|---|
| 15, 16 | IN | 3–35, abs 36 | 12V_PA (bead from 12V_BUS) | 11.25–12.55 after 0.05 V drop; raw 11.30–12.60 | OK |
| 1, 20 | OUT | set by grounded program pins | 8V0_PA | 7.84–8.16 | OK. 6P4V1 and 0P2V grounded, others open: 1.4+6.4+0.2 = 8.0. Open is the "not selected" state |
| 3 | SENSE | tie to OUT in ANY-OUT mode | 8V0_PA | same | OK |
| 14 | NR | bypass, 1 µF | PA_NR | not a rail | OK |
| 13 | EN | rests low (PA_EN) | GPIO | 0 at rest, 3.3 V when on | OK |
| 7, 21 | GND, EP | GND | GND | 0 | OK |

## TPS7A2033 — U260, U270, U280, U290, U300

Family IN 1.6–6.0, abs 6.5. OUT family range 0.8–5.5 (`tps7a20.txt` L232, L11). The 33 orderable is 3.3 V nominal, ±1.5%. EN high threshold min 0.9 V (L376).

| Pin | Name | Need | Net | Rail | Verdict |
|---|---|---|---|---|---|
| 1 | IN | 1.6–6.0 | 3V8 bead nodes | 3.65–3.83 | OK |
| 5 | OUT | 3.3 nominal for this orderable | 3V3_* | 3.23–3.37 | OK. Matches the 33 suffix and the tree |
| 3 | EN | > 0.9 V to enable | tied to IN, except U300 = CMP_EN | IN is a valid high. CMP_EN is 1.55 V at VADJ min, above 0.9; 0 V when VADJ is off (intended) | OK |
| 2 | GND | GND | GND | 0 | OK |

## TPS7A2018 — U310

Same silicon file. `variant()` copies `tps7a20.json`, so the model file says OUT vmin = vmax = 3.3. The checker skips a regulator's own OUT pin (`model.py` L329), and the circuit declares the rail at 1.8 V, so this wrong range may not fire a supply error. It is still the range the build's part file carries for this MPN.

| Pin | Name | Need | Net | Rail | Verdict |
|---|---|---|---|---|---|
| 1 | IN | 1.6–6.0 | 3V8_IN_ADC | 3.65–3.83 | OK |
| 5 | OUT | Orderable TPS7A2018PDBVR is the 1.8 V fixed option (name; listed at tps7a20.txt L2775). Family ROC 0.8–5.5 | 1V8_ADC | 1.76–1.84 | Board OK. **Part file says 3.3 V** |
| 3 | EN | > 0.9 V | tied to IN | 3.65–3.83 | OK |
| 2 | GND | GND | GND | 0 | OK |

## TPS62933F — U320, U330

VIN 3.8 to 30, abs 32 (`tps62933.txt` L254 area). EN recommended max 5.5 (L255), abs 6 (L219).

| Pin | Name | Need | Net | Rail | Verdict |
|---|---|---|---|---|---|
| 3 | VIN | 3.8–30, abs 32 | 12V_BUS | 11.30–12.60 | OK |
| 2 | EN | max 5.5 | 100k/14.7k from 12V_BUS | about 1.45 V at 11.3 V, 1.62 V at 12.6 V | OK |
| 8 | FB | 0.8 V feedback, not a rail | divider to the output | — | OK |
| 7 | SS | soft-start cap to GND | 10 nF | not a rail | OK |
| 4 | GND | GND | GND | 0 | OK |

## LM27761 — U340

VIN 2.7–5.5, abs 5.8 (`lm27761.txt` L199 area, L130). VOUT −5 to −1.5 (L199). EN high min 1.2 V (L202). CPOUT is the charge-pump flying-cap node, not a load rail.

| Pin | Name | Need | Net | Rail | Verdict |
|---|---|---|---|---|---|
| 1 | VIN | 2.7–5.5 | 3V8_IN_NEG | 3.65–3.83 | OK. Inverted rail is about −3.7 before the LDO; dropout at −5 V / 100 mA is 30 mV (L195), so −2.5 from −3.7 has headroom |
| 4 | VOUT | −5 to −1.5 | N2V5 | −2.60 to −2.40 | OK. Set by 105k/100k, −1.22×(105+100)/100 |
| 6 | EN | ≥ 1.2 V | CMP_EN | 1.55 V at VADJ 1.71; 0 when VADJ off | OK |
| 3 | CPOUT | flying cap | CP_NEG, cap only | not a load | OK |
| 5 | VFB | feedback | divider | not a supply | OK |
| 2, 9 | GND, EP | GND | GND | 0 | OK |

## a/b supply disagreements (even where the board matches the build file)

| Part | What disagrees | Board | Verdict |
|---|---|---|---|
| THS4541 | b `Vs–` limits are null. Build/a `Vs-` is −2.7 to 0, abs not set, Vs+ 2.7–5.4 abs 5.5 | Vs− = GND, inside a's range | Part-file disagreement. Build file is the one with numbers |
| TPS259470 | b has no OUT supply. a/build OUT max 23, abs 28 | OUT follows IN, inside that | Part-file disagreement |
| PMA3-83LN+ / MP+ | a/build: pin 8 kind `pwr`, supply key is the pin name. b: kind `ana`, supply key `VDD`. Numbers match (5/6/7 and 7.6/8.4/9) | see those sections | Name/kind split, not a numeric split. The LN 5–6 window is not printed in the sheet |
| OPA2388 | b has no V− entry (hyphen). a V− limits are null | see OPA2388 | Not a numeric disagreement |
| TLV3801 | thermal pad kind `pas` (a) vs `pwr` (b). Supply numbers match | pad tied to VEE | Kind only |
| TPS7A2018 | not an a/b split. `variant()` copies the 3.3 V file. No b file for tps7a20 | board OUT is 1.8 V | Part file the build uses is wrong for this orderable |

No supply pin number differs between a and b.
