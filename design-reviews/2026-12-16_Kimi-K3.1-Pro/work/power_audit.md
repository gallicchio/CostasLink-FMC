# CostasLink-FMC rev B — independent power and interface audit fragment

**Reviewed commit:** `f66d640b4baf992861307cdad44cf1e63ec03880` (`f66d640`).  
**Scope:** mandatory audit 1, plus C4 and the power/interface portions of C5.  
**Primary connectivity:** the parent-generated `project/hardware/checks/netlist.net`, checked against `project/build/model.json`; maker PDFs and their direct `pdftotext` extractions under `project/datasheets/` were the authority, not either part-file transcription.

## 1. Verdict and findings

**Do not order unchanged.** Two independent off-state/sequencing paths can violate device pin ratings (P1, P2). Once those are isolated and the mast-feed OVLO bypass (P3), jack UVLO setting (P9), and ADS7953 relative-supply connection (P10) are fixed, every steady-state supply voltage in the generated netlist is within its documented operating range, subject to the explicitly conditional PMA3 and oscillator documentation items below. No other missing IC power pin was found in the 99 JSON-backed devices.

| id | severity | confidence | place | finding | smallest fix |
|---|---|---|---|---|---|
| P1 | blocker | verified circuit/rating; timing dependent | `gen/blocks2.py:252,584`, `TX_INH`, R795, U1101/U1111/U1121/U1131/U1141/U1151 pin 6, U740 pin 1 | Shared inhibit links independently ramped `5V0_TX` and `5V0_OUT`; can exceed LMG1025 IN− absolute maximum and back-drive the modulator domain | Split `TX_INH` into two open-drain outputs with separate pull-ups: `5V0_TX` for U740, `5V0_OUT` for the six LMG1025s |
| P2 | blocker | verified | `gen/blocks2.py:135-145`, U640 pins 2,3,4,6,7,8; U615/U665; R668/R669; R6400/R6402/R6410/R6412 | With `2V5` off, live 3.3 V 25 MHz sources and a configured-high `CLK_SEL` still drive CDCLVD1204 inputs limited to VCC+0.2 V | Power U615/U665 from `2V5` (their inputs are 5.5 V tolerant) and make `IN_SEL` open-drain with a `2V5` pull-up; recheck clock swing |
| P10 | major | verified | `gen/blocks2.py:668`, U1220 pins 21,28,32; `3V3_A`, `3V3_D` | ADS7953 requires +VBD≤+VA, but independent rails allow 3.366 V digital > 3.234 V analog | Power +VBD pin 28 from `3V3_A` and move its local bypass accordingly |
| P9 | major | verified | `gen/blocks.py:82,86-87`, U350 pin 1, R350/R351, 10 V jack state | At the declared 10 V jack minimum, UV_35≈1.136 V is below the 1.183 V minimum rising threshold; U350 can stay off | Change R350 from 402 kΩ to 360 kΩ (still above the 350 kΩ recommendation), or declare a ≥10.8 V input minimum and fix the model |
| P3 | major | verified | `gen/blocks2.py:738`, U1301/U1351 pins 2,5,6; `JACK_IN`, `MTX_FEED`, `MRX_FEED` | Mast feeds bypass the main OVLO and can apply a 20 V laptop supply to external mastheads when enabled | Connect both mast-feed OVLO pins to the existing `OV_JACK` divider instead of GND |
| P4 | minor | verified | `gen/blocks2.py:215,296,303`, U760/U810/U830 pin 8, `5V5_GB_TX/RX` | PMA3-83LN+ has 5 V and 6 V characterization points, not a guaranteed continuous 5–6 V range; rail is 5.292–5.658 V | Obtain maker confirmation over the rail range or characterize/guarantee gain at min/max rail; no immediate overvoltage fix needed |
| P5 | minor | verified | `gen/lib.py:296,309`, Y690 pin 4 | Y690 is the only IC/oscillator with no `gen/parts/*.json`; the inline model uses an unsupported 4.0 V abs-max placeholder absent from the maker sheet | Add a root JSON definition; use 1.62–1.98 V operating and `absmax: null` unless maker data arrive |
| P6 | minor | verified | `gen/build_model.py:35-36`, `gen/blocks.py:145-174`, five TPS7A94 PG dividers, `RAILS_PG` | PG can assert at 90.0–99.5% of nominal, below some load minima; startup state also forgets to turn `5V0_OUT` off | Document PG as indicative only, or raise thresholds; add `5V0_OUT` to the startup-off set and add independent-ramp tests |
| P11 | note | verified | `sim/supply_spurs.py:94`, ADC/RF clocks | Spur model stops at ten harmonics, missing 79.8 MHz near the 80 MS/s clock and all GHz RF harmonics; 2.1 MHz also has exact 5.0001/5.8002/5.9997 GHz harmonics | Extend harmonic/edge-ring analysis through at least 80 MHz and assess RF-band energy; measure at bring-up |
| P12 | minor | verified | `gen/build_model.py:44-50`, `gen/blocks2.py:550-590`, U1160 and six LMG1025s | Model puts four drivers on `5V0_A`; netlist has six on `5V0_OUT`, whose typical modeled load is zero | Move the load to the real rail and add repetition/duty/cable waveform before a maximum-power claim |
| P7 | note | verified | `gen/parts/tcxo25.json:65-68`, Y600 pin 4 | Maker sheet gives a 3.3 V nominal option but no tolerance or absolute maximum, so a full range verdict is impossible | Obtain the manufacturer's complete specification or use a fully specified oscillator |
| P8 | note | verified | `gen/model.py:323,495-552`, model coverage, several analog pins | REG/reference/bias pins are present in JSON but classed `ana`, hence excluded from automatic supply checks; model also omits capacitor-coupled back-power paths | Add explicit audit rules for internal reference/bias nodes and first-edge AC-coupled source paths |

### P1 — shared inhibit crosses independently timed 5 V domains

R795 pulls `TX_INH` up to `5V0_TX`; the net drives U740 DSOP and all six LMG1025 IN− pins on `5V0_OUT`. LMG1025 datasheet PDF p.4 §5.1 limits IN− to VDD+0.3 V, and p.5 Table 5.5 gives an internal 100–250 kΩ pull-up from IN− to its own VDD. Thus:

- `5V0_TX=5.055 V`, `5V0_OUT=0`: including all six internal pull-ups together, the pre-clamp Thevenin drive on `TX_INH` is **3.159–4.076 V**, not ≤0.3 V. R795 can source 0.476 mA into a 0.3 V clamp; no LMG1025 clamp-current exemption is specified.
- `5V0_OUT=5.055 V`, `5V0_TX=0`: the six internal pull-ups raise `TX_INH`; with R795 to the off TX rail, the pre-clamp Thevenin range is **0.978–1.896 V**, back-driving U740 DSOP while its supply is off. The ADL5375 sheet does not provide a power-off DSOP tolerance.
- The five TPS7A94s have independent soft starts/loads; matching regulator types do not guarantee tracking. Existing S8 turns off `5V0_TX`, RX and A but leaves `5V0_OUT` on, while the model does not represent IN−'s internal pull-up. Normal FPGA configuration delay does not remove the analog path.

**Smallest robust fix:** a second SN74LVC1G06 (or dual open-drain device) driven by `TX_EN`; keep U740's inhibit/pull-up on `5V0_TX`, and put the LMG inhibit/pull-up on `5V0_OUT`. Do not merely move the shared pull-up to the other rail.

### P2 — CDCLVD1204 is off while clock and select sources stay live

In S3/S5 (`VADJ` off), U250 and therefore U640/`2V5` are off, but U260/U270, Y600/Y610 and U615/U665 remain on. CDCLVD1204 PDF p.4 §5.1 limits inputs to −0.2…VCC+0.2 V and provides no Ioff or clamp-current rating. Each clock crosses a series capacitor, so the resistor-walking model sees no source; at 25 MHz the 124+68.1 Ω and 10 nF path has τ≈1.92 µs versus a 20 ns half-period, hence essentially the whole edge reaches the pin. The ideal-source upper-bound clamp-current estimate is **15.8–16.5 mA per edge** at 3.234–3.366 V; driver resistance reduces but does not eliminate it. `IN_SEL` can independently be held high by U1200/`3V3_D`; its divider gives ≈2.29 V open circuit and ≈0.674 mA into a 0.2 V clamp through 4.7 kΩ.

**Smallest robust fix:** move U615/U665 VCC and their bypass capacitors to `2V5`; SN74LVC1G17-Q1 accepts 5.5 V inputs and has Ioff, so they isolate when `2V5` is absent. Recheck amplitude/edge rate at 2.5 V (the existing 0.3–1.6 Vpp differential input allowance provides room). Replace the push-pull `IN_SEL` divider with an open-drain, `2V5`-referenced driver and pull-up. Treating only the clocks leaves pin 2 exposed.

### P3 — mast feeds bypass the 15 V lockout

U350 has R356/R357 for a nominal 15.1 V lockout, but U1301/U1351 take `JACK_IN` directly and ground OVLO. Their enables rest low, but once firmware enables either feed, S7 applies `JACK_IN≈19.45–20 V` to the enabled output. The model incorrectly reports MTX/MRX_FEED≤15 V because `Circuit.rail_range()` does not propagate the state's parent-rail override through these switch rails. TPS25947 PDF p.8 §6.3 permits the IC itself to 23 V, so this is an external-equipment overvoltage, not an eFuse overvoltage. Tie U1301/U1351 pin 2 to `OV_JACK` to share the existing threshold.

### P9 — the declared 10 V jack minimum does not guarantee turn-on

At 10 V input, the modeled SS34 drop leaves `JACK_IN=9.45 V`. R350/R351 produce `UV_35=1.1355 V`, below TPS25947 PDF p.9 Table 6.5's 1.183 V minimum rising threshold (1.223 V maximum). The threshold corresponds to `JACK_IN=9.845–10.178 V`, or approximately **10.40–10.73 V at the jack before diode variation**. The state instead forces `12V_BUS` on at 9.4 V, hiding the failure. R350=360 kΩ gives `UV_35=1.250 V` at 9.45 V and a nominal source start window of 9.49–9.79 V, guaranteeing the declared 10 V minimum while retaining the required ≥350 kΩ pull-up. Alternatively raise the documented minimum to at least 10.8 V and correct the state.

### P10 — ADS7953 digital supply can exceed its analog supply

ADS7953 PDF p.10 §7.3 limits +VBD to +VA, and its supply guidance requires analog ≥ digital at all times. U1220 uses independent TPS7A20s: `3V3_A=3.234…3.366 V`, `3V3_D=3.234…3.366 V`. Thus +VBD can be **132 mV above +VA** in steady state, and either regulator can lead during startup. Absolute maximum is not exceeded, but recommended operation is. Tie +VBD pin 28 to `3V3_A`; the existing 3.3 V logic thresholds remain compatible and both pins then ramp together.

### Other findings and coverage qualifications

P4 is a performance-guarantee gap, not an absolute-maximum violation (7 V abs). P5's actual TXC 7X PDF p.1 Table 1 gives 1.8/2.5/3.3 V ±10%, so Y690's 1.764–1.836 V rail is valid; it supplies no absolute maximum. P6 uses TPS7A94 PDF p.7 Table 6.5: FB_PG=0.19–0.21 V. The 280/287/133 kΩ upper and 12.4 kΩ lower resistors produce trips at 90.0–99.5% of nominal; typical is about 94.8%, not a guaranteed 95%. P7 is confined to missing vendor data. P8 records why this audit went beyond the model's `kind:pwr` set; all extra pins are tabulated below. P11 is a verification gap, not a claim of measured RF interference.

## 2. State definitions and rail-range convention

The brief says seven states, but this commit's `gen/build_model.py::STATES` contains **eight**. All eight were evaluated. A range before brackets is the generated model's rail envelope; brackets list every state having that range. `off` means 0/0 V in the model, not a measured discharge waveform. Datasheet operating limits apply when on. For U310, the table uses the model's 1.764–1.836 V envelope; the actual fixed-1.8 V DBV tolerance is ±40 mV (1.760–1.840 V), which changes no verdict. Regulator dropouts are assessed separately in C4.

| code | state | code | state |
|---|---|---|---|
| S1 | ZCU102, VADJ 1.8 V | S5 | jack only, no carrier |
| S2 | ZC706/ZedBoard, VADJ 2.5 V | S6 | ZCU102 plus jack |
| S3 | blank EEPROM, VADJ off | S7 | 20 V laptop supply in jack |
| S4 | 3.3 V auxiliary alone | S8 | power-up, modeled 5 V rails rising |

The netlist/model comparison found 93 differences, all KiCad-generated names for intentionally unconnected pins; there were **zero connected-node disagreements**. The 20 V mast-feed model error is separately identified in P3 rather than hidden by that comparison.

## 3. Complete per-IC power-pin tables

**Coverage:** 100/100 active devices (97 U-reference ICs + 3 oscillators), 40 distinct values/variants, 39 circuit definitions (38 root JSON definitions + inline Y690), and **212/212 supply-pin instances**. Tables are grouped by part definition but every instance and its actual pin/net is listed. Additional reference/bias/internal-regulator/switch pins follow the supply rows in the relevant tables. Ground and thermal pads are not counted as supply pins; SKY13370 has no VDD, so its two control pins prove that no supply was omitted. Passive transistors, diodes, connectors and the balun are not ICs.

Citation abbreviations are expanded in each row; no maker text or images are reproduced. `PASS` covers voltage only unless a finding is named. Off-state interface review includes P1/P2 and the C4/C5 discussion.

### M24C02-W — U101

Maker source: `project/datasheets/st/m24c02.pdf`; direct citations: ST M24C02 PDF p.2 Table 1; p.17 Table 4; p.18 Table 5 (W); p.34 ordering.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 8: **VCC** | 2.5…5.5 V; abs max 6.5 V | U101.8 3P3VAUX: 3.135…3.465 V [S1–S4,S6–S8]; off [S5] | PASS (all powered states; off-state interfaces reviewed) |

### TPS259470A — U200, U350, U1400, U1301, U1351

Maker source: `project/datasheets/ti/tps25947.pdf`; direct citations: TI SLVSFC9C PDF pp.5–6 pin functions; p.7 §6.1; p.8 §6.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 5: **IN** | 2.7…23 V; abs -15…28 V | U200.5 12P0V: 11.400…12.600 V [S1–S3,S6–S8]; off [S4–S5]<br>U350.5 JACK_IN: off [S1–S4,S8]; 9.450…15.000 V [S5–S6]; 19.450…20.000 V [S7]<br>U1400.5 12V_BUS: 11.300…12.600 V [S1–S3,S7–S8]; off [S4]; 9.400…15.000 V [S5–S6]<br>U1301.5 JACK_IN: off [S1–S4,S8]; 9.450…15.000 V [S5–S6]; 19.450…20.000 V [S7]<br>U1351.5 JACK_IN: off [S1–S4,S8]; 9.450…15.000 V [S5–S6]; 19.450…20.000 V [S7] | U350 UVLO FAIL AT DECLARED 10 V MINIMUM (P9); other inputs PASS |
| 6: **OUT** | ≤min(23 V,VIN+20 V); abs −0.3 V to min(28 V,VIN+21 V) | U200.6 12V_BUS: 11.300…12.600 V [S1–S3,S7–S8]; off [S4]; 9.400…15.000 V [S5–S6]<br>U350.6 12V_BUS: 11.300…12.600 V [S1–S3,S7–S8]; off [S4]; 9.400…15.000 V [S5–S6]<br>U1400.6 FAN_12V: 11.250…12.600 V [S1–S3,S5–S8]; off [S4]<br>U1301.6 MTX_FEED: reset-off; enabled S5–S6 9.35…15 V, S7≈JACK_IN 19.45…20 V (P3; model's 15 V cap is wrong)<br>U1351.6 MRX_FEED: reset-off; enabled S5–S6 9.35…15 V, S7≈JACK_IN 19.45…20 V (P3; model's 15 V cap is wrong) | U1400/U200/U350 PASS; U1301/U1351 FAIL IF ENABLED IN S7 (P3) |

### TPS62933F — U320, U330

Maker source: `project/datasheets/ti/tps62933.pdf`; direct citations: TI SLUSEA4D PDF pp.3–4 pin functions; p.5 §§8.1, 8.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 3: **VIN** | 3.8…30 V; abs max 32 V | U320.3 12V_BUS: 11.300…12.600 V [S1–S3,S7–S8]; off [S4]; 9.400…15.000 V [S5–S6]<br>U330.3 12V_BUS: 11.300…12.600 V [S1–S3,S7–S8]; off [S4]; 9.400…15.000 V [S5–S6] | PASS (all powered states; off-state interfaces reviewed) |
| 5: **SW** | switch output to 4.7 µH; DC −0.1…30 V, transient −3…32 V; abs DC −0.3…32 V; <10 ns −3…33 V | U320.5 SW_5V5: local bias/reference net; U330.5 SW_3V8: local bias/reference net<br>citation: TI SLUSEA4D p.3 pin functions; p.5 §§8.1, 8.3 | PASS; FCCM 2.1 MHz |
| 6: **BST** | bootstrap from 100 nF to SW; BST−SW ≤5.5 V; abs BST−SW 6 V | U320.6 BST_5V5: local bias/reference net; U330.6 BST_3V8: local bias/reference net<br>citation: TI SLUSEA4D pp.3,5 | PASS |

### TPS7A4700 — U210

Maker source: `project/datasheets/ti/tps7a47.pdf`; direct citations: TI TPS7A47 PDF p.3 pin functions; p.4 §5.1; p.5 §5.3; p.6 Table 5.5.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 15, 16: **IN** | 3.0…35.0 V; abs max 36 V | U210.15 12V_PA: 11.250…12.600 V [S1–S3,S7–S8]; off [S4]; 9.350…15.000 V [S5–S6]<br>U210.16 12V_PA: 11.250…12.600 V [S1–S3,S7–S8]; off [S4]; 9.350…15.000 V [S5–S6] | PASS (all powered states; off-state interfaces reviewed) |
| 1, 20: **OUT** | 1.4–20.5 V programmable; abs 36 V | U210.1 8V0_PA: 7.840…8.160 V [S1–S3,S5–S8]; off [S4]<br>U210.20 8V0_PA: 7.840…8.160 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 14: **NR** | internal reference/noise-reduction pin; 1 µF fitted; VNR follows the internal reference; no separate abs row | PA_NR: local 1 µF to GND<br>citation: TI TPS7A47 p.3 pin functions; p.6 Table 5.5 | PASS |
| 3: **SENSE** | output sense, tied to OUT; same 8 V output | U210.3 8V0_PA: 7.840…8.160 V [S1–S3,S5–S8]; off [S4]<br>citation: TI TPS7A47 p.3 pin functions | PASS |

### TPS7A9401 — U220, U230, U240, U250, U1160

Maker source: `project/datasheets/ti/tps7a94.pdf`; direct citations: TI SBVS336C PDF p.3 Table 4-1; p.4 §6.1; p.5 §6.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 1, 2: **IN** | 1.7…5.7 V; abs max 6 V | U220.1 5V5_IN_RX: 5.332…5.658 V [S1–S3,S5–S8]; off [S4]<br>U220.2 5V5_IN_RX: 5.332…5.658 V [S1–S3,S5–S8]; off [S4]<br>U230.1 5V5_IN_TX: 5.332…5.658 V [S1–S3,S5–S8]; off [S4]<br>U230.2 5V5_IN_TX: 5.332…5.658 V [S1–S3,S5–S8]; off [S4]<br>U240.1 5V5_IN_A: 5.332…5.658 V [S1–S3,S5–S8]; off [S4]<br>U240.2 5V5_IN_A: 5.332…5.658 V [S1–S3,S5–S8]; off [S4]<br>U250.1 3V8_IN_2V5: 3.645…3.885 V [S1–S3,S5–S8]; off [S4]<br>U250.2 3V8_IN_2V5: 3.645…3.885 V [S1–S3,S5–S8]; off [S4]<br>U1160.1 5V5_IN_OUT: 5.332…5.658 V [S1–S3,S5–S8]; off [S4]<br>U1160.2 5V5_IN_OUT: 5.332…5.658 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 9, 10: **OUT** | 0.4 V to VIN−VDO (0–5.5 V electrical); abs VIN+0.3 V | U220.9 5V0_RX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8]<br>U220.10 5V0_RX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8]<br>U230.9 5V0_TX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8]<br>U230.10 5V0_TX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8]<br>U240.9 5V0_A: 5.023…5.176 V [S1–S3,S5–S7]; off [S4,S8]<br>U240.10 5V0_A: 5.023…5.176 V [S1–S3,S5–S7]; off [S4,S8]<br>U250.9 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U250.10 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1160.9 5V0_OUT: 4.905…5.055 V [S1–S3,S5–S8]; off [S4]<br>U1160.10 5V0_OUT: 4.905…5.055 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 7: **NR/SS** | 4.7 µF plus RNR/SS; sets output and soft start; no separate rail; abs table governs pin | U220.7 NR_5V0_RX: local bias/reference net; U230.7 NR_5V0_TX: local bias/reference net; U240.7 NR_5V0_A: local bias/reference net; U250.7 NR_2V5: local bias/reference net; U1160.7 NR_5V0_OUT: local bias/reference net<br>citation: TI SBVS336C p.3 Table 4-1; p.5 §6.3; p.6 Table 6.5 | PASS |
| 8: **SNS** | sense input tied to OUT; same output voltage | U220.8 5V0_RX: local bias/reference net; U230.8 5V0_TX: local bias/reference net; U240.8 5V0_A: local bias/reference net; U250.8 2V5: local bias/reference net; U1160.8 5V0_OUT: local bias/reference net<br>citation: TI SBVS336C p.3 Table 4-1 | PASS |

### TPS7A2033 / TPS7A2018 — U260, U270, U280, U290, U300, U310

Maker source: `project/datasheets/ti/tps7a20.pdf`; direct citations: TI SBVS338H PDF p.4 pin functions; p.5 §§5.1, 5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 1: **IN** | 1.6…6.0 V; abs max 6.5 V | U260.1 3V8_IN_PLL_RX: 3.645…3.885 V [S1–S3,S5–S8]; off [S4]<br>U270.1 3V8_IN_PLL_TX: 3.645…3.885 V [S1–S3,S5–S8]; off [S4]<br>U280.1 3V8_IN_A: 3.645…3.885 V [S1–S3,S5–S8]; off [S4]<br>U290.1 3V8_IN_D: 3.645…3.885 V [S1–S3,S5–S8]; off [S4]<br>U300.1 3V8_IN_CMP: 3.645…3.885 V [S1–S3,S5–S8]; off [S4]<br>U310.1 3V8_IN_ADC: 3.645…3.885 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 5: **OUT** | family 0.8–5.5 V; fixed 3.3 V or 1.8 V; abs min(6.5 V,VIN+0.3 V) | U260.5 3V3_PLL_RX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U270.5 3V3_PLL_TX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U280.5 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U290.5 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U300.5 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U310.5 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

### LM27761 — U340

Maker source: `project/datasheets/ti/lm27761.pdf`; direct citations: TI LM27761 PDF p.3 pin functions; p.4 §§5.1, 5.3; p.5 Table 5.5.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 1: **VIN** | 2.7…5.5 V; abs max 5.8 V | U340.1 3V8_IN_NEG: 3.645…3.885 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 4: **VOUT** | regulated −5 to −1.5 V; abs \|GND−VOUT\| 5.8 V; 250 mA recommended | U340.4 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5] | PASS (all powered states; off-state interfaces reviewed) |
| 3: **CPOUT** | unregulated inverted pump output; 4.7 µF to GND; continuous output current abs 300 mA | CP_NEG: about −VIN less pump loss; local 4.7 µF<br>citation: TI LM27761 pp.3–5 | PASS at 84 mA |
| 8: **C1+** | flying-capacitor terminal; 1 µF to C1−; switching node, not a DC rail | CP_C1P: 1 µF to CP_C1N<br>citation: TI LM27761 p.3 pin functions; p.1 typical application | PASS |
| 7: **C1-** | flying-capacitor terminal; 1 µF to C1+; switching node, not a DC rail | CP_C1N: 1 µF to CP_C1P<br>citation: TI LM27761 p.3 pin functions; p.1 typical application | PASS |

### SN74AXC8T245 — U400

Maker source: `project/datasheets/ti/sn74axc8t245.pdf`; direct citations: TI SN74AXC8T245 PDF pp.2–3 pin functions; p.4 §5.1; p.5 §5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 1: **VCCA** | 0.65…3.6 V; abs max 4.2 V | U400.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5] | PASS (all powered states; off-state interfaces reviewed) |
| 23, 24: **VCCB** | 0.65…3.6 V; abs max 4.2 V | U400.23 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U400.24 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

### SN74LVC1G06 — U401, U795, U1210

Maker source: `project/datasheets/ti/sn74lvc1g06.pdf`; direct citations: TI SCES295AB PDF p.3 pin functions; p.4 §5.1; p.5 §5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 5: **VCC** | 1.65…5.5 V; abs max 6.5 V | U401.5 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U795.5 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1210.5 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

### SN74LVC138A — U402

Maker source: `project/datasheets/ti/sn74lvc138a.pdf`; direct citations: TI SN74LVC138A PDF p.4 pin functions; p.5 §5.1; p.6 §5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 16: **VCC** | 1.65…3.6 V; abs max 6.5 V | U402.16 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

### SN74LVC2G04 — U403

Maker source: `project/datasheets/ti/sn74lvc2g04.pdf`; direct citations: TI SN74LVC2G04 PDF p.3 pin functions; p.4 §§5.1, 5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 5: **VCC** | 1.65…5.5 V; abs max 6.5 V | U403.5 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

### SN74AXC1T45 — U405, U407, U1100, U1110, U1120, U1130, U1140, U1150

Maker source: `project/datasheets/ti/sn74axc1t45.pdf`; direct citations: TI SN74AXC1T45 PDF p.3 pin functions; p.4 §5.1; p.5 §5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 1: **VCCA** | 0.65…3.6 V; abs max 4.2 V | U405.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U407.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U1100.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U1110.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U1120.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U1130.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U1140.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U1150.1 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5] | PASS (all powered states; off-state interfaces reviewed) |
| 6: **VCCB** | 0.65…3.6 V; abs max 4.2 V | U405.6 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U407.6 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1100.6 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1110.6 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1120.6 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1130.6 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1140.6 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1150.6 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

### MAX2871 — U500, U520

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

### 25 MHz TCXO, TC32H4 — Y600

Maker source: `project/datasheets/rf/tcxo25.pdf`; direct citations: TXC TC32H4 PDF p.1 PRODUCT SPECIFICATIONS.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 4: **VCC** | 3.3 V nominal option; no tolerance or absolute maximum stated | Y600.4 3V3_PLL_TX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | NOMINAL PASS ONLY (P7): tolerance/abs max unavailable |

### 25 MHz VCXO, SX3V — Y610

Maker source: `project/datasheets/rf/vcxo25.pdf`; direct citations: SCTF SX3V PDF p.3 item 3; p.4 pad functions.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 4: **VDD** | 3.3 V ±10%; no absolute maximum stated | Y610.4 3V3_PLL_RX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

### TLV3801 — U650, U900, U901, U902, U903, U904, U905, U906, U907, U908, U1000, U1010, U1020, U1030, U1040, U1050, U1060

Maker source: `project/datasheets/rf/tlv3801.pdf`; direct citations: TI TLV3801 PDF p.3 pin functions; p.5 §§6.1, 6.4.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 6, 7: **VCC** | VCC−VEE 2.7–5.25 V; split VCC−GND 2.4–5.25 V; abs both 5.5 V | U650.6 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U650.7 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U900.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U900.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U901.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U901.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U902.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U902.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U903.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U903.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U904.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U904.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U905.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U905.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U906.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U906.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U907.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U907.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U908.6 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U908.7 3V3_CMP: 3.234…3.366 V [S1–S2,S6–S8]; off [S3–S5]<br>U1000.6 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1000.7 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1010.6 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1010.7 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1020.6 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1020.7 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1030.6 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1030.7 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1040.6 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1040.7 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1050.6 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1050.7 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1060.6 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1060.7 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5] | PASS (all powered states; off-state interfaces reviewed) |
| 3: **VEE** | VEE≤GND; same pair specifications; abs pair voltages 5.5 V | U650.3 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U900.3 GND: 0 V [S1–S8]<br>U901.3 GND: 0 V [S1–S8]<br>U902.3 GND: 0 V [S1–S8]<br>U903.3 GND: 0 V [S1–S8]<br>U904.3 GND: 0 V [S1–S8]<br>U905.3 GND: 0 V [S1–S8]<br>U906.3 GND: 0 V [S1–S8]<br>U907.3 GND: 0 V [S1–S8]<br>U908.3 GND: 0 V [S1–S8]<br>U1000.3 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1010.3 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1020.3 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1030.3 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1040.3 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1050.3 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1060.3 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5] | PASS (all powered states; off-state interfaces reviewed) |

### OPA2388 — U652, U635, U1001, U1041, U1021, U1061

Maker source: `project/datasheets/ti/opa2388.pdf`; direct citations: TI OPA2388 PDF p.5 pin functions; p.6 §§6.1, 6.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 8: **V+** | (V+)−(V−): 2.5–5.5 V single, ±1.25–±2.75 V dual; abs 6 V (±3 V) | U652.8 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U635.8 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1001.8 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1041.8 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1021.8 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5]<br>U1061.8 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5] | PASS (all powered states; off-state interfaces reviewed) |
| 4: **V-** | negative terminal of the same VS specification; abs ±3 V dual | U652.4 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U635.4 GND: 0 V [S1–S8]<br>U1001.4 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1041.4 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1021.4 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5]<br>U1061.4 N2V5: -2.600…-2.400 V [S1–S2,S6–S8]; off [S3–S5] | PASS (all powered states; off-state interfaces reviewed) |

### SN65LVDT2 — U651

Maker source: `project/datasheets/ti/sn65lvds2.pdf`; direct citations: TI SN65LVDS1/2/LVDT2 PDF p.4 Table 5-2; p.4 §§6.1, 6.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 1: **VCC** | 2.4…3.6 V; abs max 4 V | U651.1 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

### SN74LVC1G3157 — U660

Maker source: `project/datasheets/ti/sn74lvc1g3157.pdf`; direct citations: TI SN74LVC1G3157 PDF p.3 pin functions; p.5 §5.1; p.6 §5.4.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 5: **VCC** | 1.65…5.5 V; abs max 6 V | U660.5 3V3_PLL_TX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

### SN74LVC1G17-Q1 — U670, U665, U615

Maker source: `project/datasheets/ti/sn74lvc1g17.pdf`; direct citations: TI SN74LVC1G17-Q1 PDF p.3 pin functions; p.4 §5.1; p.5 §5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 5: **VCC** | 1.65…5.5 V; abs max 6.5 V | U670.5 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U665.5 3V3_PLL_TX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U615.5 3V3_PLL_RX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

### CDCLVD1204 — U640

Maker source: `project/datasheets/ti/cdclvd1204.pdf`; direct citations: TI SCAS898C PDF p.3 pin functions; p.4 §§5.1, 5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 5: **VCC** | 2.375…2.625 V; abs max 2.8 V | U640.5 2V5: 2.438…2.512 V [S1–S2,S6–S8]; off [S3–S5] | PASS rail; OFF-STATE INPUT FAILURE (P2) |
| 8: **VAC_REF** | internal bias output 1.10–1.35 V at 100 µA; 0.1 µF recommended; output abs −0.2 V to VCC+0.2 V | VAC_REF: feeds INN0/INN1, C642 and two 68.1 Ω terminations<br>citation: TI SCAS898C p.3 pin functions; p.4 §5.1; p.6 Table 5.5 | PASS when powered; P2 when off |

### DAC8551 — U620

Maker source: `project/datasheets/ti/dac8551.pdf`; direct citations: TI DAC8551 PDF p.3 pin functions; p.4 §§6.1, 6.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 1: **VDD** | 2.7…5.5 V; abs max 6 V | U620.1 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 2: **VREF** | external reference 0…VDD; input abs −0.3…6 V | VREF_VC: 100 Ω to 3V3_A and 1 µF to GND<br>citation: TI DAC8551 pp.3–4 §§6.1, 6.3 | PASS |

### TS5A3159A — U630, U638

Maker source: `project/datasheets/ti/ts5a3159.pdf`; direct citations: TI SCDS200F PDF p.3 pin functions; p.4 §§6.1, 6.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 5: **V+** | 1.65…5.5 V; abs max 6.5 V | U630.5 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U638.5 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

### 80 MHz 1.8 V — Y690

Maker source: `project/datasheets/rf/osc80/txc_7x_series_cmos_xo_revA_2023-11-27_C5203597.pdf`; direct citations: TXC 7X Rev.A PDF p.1 Table 1; p.3 PAD FUNCTION.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 4: **VDD** | 1.62…1.98 V; abs not stated | Y690.4 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4] | PASS operating; ABS MAX UNKNOWN (P5) |

### ADL5375-05 — U740

Maker source: `project/datasheets/rf/adl5375.pdf`; direct citations: ADI ADL5375 Rev.D PDF p.6 Table 1; p.7 Table 2; p.8 Table 3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 18: **VPS1** | 4.75…5.25 V; abs max 5.5 V | U740.18 5V0_TX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8] | PASS (all powered states; off-state interfaces reviewed) |
| 24: **VPS2** | 4.75…5.25 V; abs max 5.5 V | U740.24 5V0_TX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8] | PASS (all powered states; off-state interfaces reviewed) |

### PE43711 — U750, U820

Maker source: `project/datasheets/rf/pe43711.pdf`; direct citations: pSemi PE43711 PDF p.2 Table 1; p.3 Table 2; p.24 pinout.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 2: **VDD** | 2.3…5.5 V; abs max 5.5 V | U750.2 3V3_PLL_TX: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U820.2 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

### PMA3-83LN+ — U760, U810, U830

Maker source: `project/datasheets/rf/pma3_83ln.pdf`; direct citations: Mini-Circuits PMA3-83LN+ PDF p.2 Electrical Specifications/Absolute Maximum; p.3 pad description.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 8: **RF-OUT & DC-IN** | +5 V and +6 V operating points (not a guaranteed continuous range); abs +7 V | U760.8 TX_D_OUT: 5.292…5.658 V [S1–S3,S5–S8]; off [S4]<br>U810.8 RX_L_OUT: 5.292…5.658 V [S1–S3,S5–S8]; off [S4]<br>U830.8 RX_G_OUT: 5.292…5.658 V [S1–S3,S5–S8]; off [S4] | CONDITIONAL (P4): safe below abs max; intermediate-voltage performance not guaranteed |

### PMA3-83MP+ — U770

Maker source: `project/datasheets/rf/pma3_83mp.pdf`; direct citations: Mini-Circuits PMA3-83MP+ PDF p.2 Electrical Specifications/Absolute Maximum; p.3 pad description.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 8: **RF-OUT & VDD** | 7.6…8.4 V; abs max 9 V | U770.8 TX_P_OUT: 7.820…8.160 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 12: **Iadj** | characterized at 1.7 V; 115 µA typical; abs 2.0 V | PA_IADJ: 3.48 kΩ to 8V0_PA, 1 kΩ to GND; ≈1.656–1.732 V loaded<br>citation: Mini-Circuits PMA3-83MP+ p.2 Electrical Specifications/Absolute Maximum | PASS |

### SKY13370-374LF — U780

Maker source: `project/datasheets/rf/sky13370.pdf`; direct citations: Skyworks SKY13370-374LF PDF p.2 Tables 1–2; p.3 Table 3; p.5 Table 4.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 1: **V1** | control-only GaAs switch: high 1.8–5.0 V, low 0–0.2 V; no VDD pin; control abs 6 V | U780.1 ST_V1: local bias/reference net<br>citation: Skyworks SKY13370-374LF p.2 Tables 1–2; p.3 Table 3; p.5 Table 4 | PASS: 3V3_D controls; no supply pin omitted |
| 3: **V2** | control-only GaAs switch: high 1.8–5.0 V, low 0–0.2 V; no VDD pin; control abs 6 V | U780.3 ST_V2: local bias/reference net<br>citation: Skyworks SKY13370-374LF p.2 Tables 1–2; p.3 Table 3; p.5 Table 4 | PASS: 3V3_D controls; no supply pin omitted |

### AD8317 — U790, U840

Maker source: `project/datasheets/rf/ad8317.pdf`; direct citations: ADI AD8317 Rev.D PDF p.4 Table 1; p.5 Table 2; p.6 Table 3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 7: **VPOS** | 3.0…5.5 V; abs max 5.7 V | U790.7 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U840.7 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 6: **TADJ** | ground-referenced resistor; 500 Ω recommended at 5.8 GHz; disable threshold is VPOS−0.4 V when open; no separate abs row | U790.6 U790_TADJ: local bias/reference net; U840.6 U840_TADJ: local bias/reference net<br>citation: ADI AD8317 p.4 Table 1; p.6 Table 3; p.12 Table 4 | PASS: 499 Ω to GND |

### ADL5380 — U850

Maker source: `project/datasheets/rf/adl5380.pdf`; direct citations: ADI ADL5380 Rev.C PDF p.3 Table 1; p.5 Table 2; p.6 Table 3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 6: **VCC1** | 4.75…5.25 V; abs max 5.5 V | U850.6 5V0_RX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8] | PASS (all powered states; off-state interfaces reviewed) |
| 13: **VCC2** | 4.75…5.25 V; abs max 5.5 V | U850.13 5V0_RX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8] | PASS (all powered states; off-state interfaces reviewed) |
| 24: **VCC3** | 4.75…5.25 V; abs max 5.5 V | U850.24 5V0_RX: 4.905…5.055 V [S1–S3,S5–S7]; off [S4,S8] | PASS (all powered states; off-state interfaces reviewed) |
| 19: **ADJ** | open selects default bias/common mode; optional resistor to VS or GND; no separate ADJ abs entry | open (unconnected U850 pin 19)<br>citation: ADI ADL5380 p.6 Table 3; p.21 Table 4 | PASS: documented open condition |

### THS4541 — U860, U870

Maker source: `project/datasheets/rf/ths4541.pdf`; direct citations: TI SLOS375B PDF p.3 pin functions; p.4 §§6.1, 6.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 10: **Vs+** | (Vs+)−(Vs−): 2.7–5.4 V; abs 5.5 V | U860.10 5V0_A: 5.023…5.176 V [S1–S3,S5–S7]; off [S4,S8]<br>U870.10 5V0_A: 5.023…5.176 V [S1–S3,S5–S7]; off [S4,S8] | PASS (all powered states; off-state interfaces reviewed) |
| 5: **Vs-** | negative terminal of the same total-supply specification; abs total 5.5 V | U860.5 GND: 0 V [S1–S8]<br>U870.5 GND: 0 V [S1–S8] | PASS (all powered states; off-state interfaces reviewed) |
| 7: **Vocm** | Vocm from Vs−+0.91 V to Vs+−1.1 V; 0.1 µF decoupling; pin abs Vs−−0.5 V to Vs++0.5 V | U860.7 I_VOCM: local bias/reference net; U870.7 Q_VOCM: local bias/reference net<br>citation: TI SLOS375B p.4 §6.1; p.33 §8.1; p.37 §8.4.1.1 | PASS: VMID ≈2.4 V through 1 kΩ |

### AD9251-80 — U910

Maker source: `project/datasheets/rf/ad9251.pdf`; direct citations: ADI AD9251 Rev.C PDF p.4 Table 1; p.10 Table 6; pp.11–12 Table 8.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 49, 50, 53, 54, 59, 60, 63, 64: **AVDD** | 1.7…1.9 V (nom 1.8 V); abs max 2 V | U910.49 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4]<br>U910.50 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4]<br>U910.53 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4]<br>U910.54 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4]<br>U910.59 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4]<br>U910.60 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4]<br>U910.63 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4]<br>U910.64 1V8_ADC: 1.764…1.836 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 10, 19, 28, 37: **DRVDD** | 1.7…3.6 V; abs max 3.9 V | U910.10 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U910.19 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U910.28 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5]<br>U910.37 VADJ: 1.710…1.890 V [S1,S6–S8]; 2.375…2.625 V [S2]; off [S3–S5] | PASS (all powered states; off-state interfaces reviewed) |
| 55: **VREF** | internal reference output 0.981–1.005 V in 1 V mode; abs −0.3 V to AVDD+0.2 V | ADC_VREF: 1 µF + 100 nF to GND<br>citation: ADI AD9251 p.4 Table 1; p.10 Table 6; p.23 §Voltage Reference | PASS |
| 56: **SENSE** | GND selects fixed internal 1.0 V reference; abs −0.3 V to AVDD+0.2 V | U910.56 GND: 0 V [S1–S8]<br>citation: ADI AD9251 p.10 Table 6; p.23 Table 10 | PASS |
| 57: **VCM** | internal common-mode output, nominal 0.9 V; 0.1 µF decoupling; abs −0.3 V to AVDD+0.2 V | ADC_VCM: 100 nF to GND<br>citation: ADI AD9251 p.4 Table 1; p.10 Table 6; p.12 Table 8; p.35 layout | PASS |
| 58: **RBIAS** | 10 kΩ 1% to GND sets master bias current; abs −0.3 V to AVDD+0.2 V | ADC_RBIAS: R950 10 kΩ to GND<br>citation: ADI AD9251 p.10 Table 6; p.12 Table 8; p.35 RBIAS guidance | PASS |

### DAC60508Z — U930, U931, U932

Maker source: `project/datasheets/ti/dac60508.pdf`; direct citations: TI SLASEL1D PDF pp.5–6 pin functions; p.6 §§7.1, 7.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 7: **VDD** | 2.7…5.5 V; abs max 6 V | U930.7 5V0_A: 5.023…5.176 V [S1–S3,S5–S7]; off [S4,S8]<br>U931.7 5V0_A: 5.023…5.176 V [S1–S3,S5–S7]; off [S4,S8]<br>U932.7 5V0_A: 5.023…5.176 V [S1–S3,S5–S7]; off [S4,S8] | PASS (all powered states; off-state interfaces reviewed) |
| 16: **VIO** | 1.7…5.5 V; abs max 6 V | U930.16 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U931.16 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U932.16 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 1: **REF** | internal 2.5 V reference output; ≥150 nF; gain=2 requires VDD≥5.0 V; abs −0.3 V to VDD+0.3 V | U930.1 DAC_REF0: local bias/reference net; U931.1 DAC_REF1: local bias/reference net; U932.1 DAC_REF2: local bias/reference net<br>citation: TI SLASEL1D p.6 §§7.1, 7.3; p.23 §8.3.2 | PASS: local 1 µF; VDD≥5.023 V before small copper drop |

### LMG1025-Q1 — U1101, U1111, U1121, U1131, U1141, U1151

Maker source: `project/datasheets/rf/lmg1025.pdf`; direct citations: TI SNOSD74C PDF p.3 pin functions; p.4 §§5.1, 5.3; p.5 Table 5.5.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 3: **VDD** | 4.75…5.25 V (nom 5 V); abs max 5.75 V | U1101.3 5V0_OUT: 4.905…5.055 V [S1–S3,S5–S8]; off [S4]<br>U1111.3 5V0_OUT: 4.905…5.055 V [S1–S3,S5–S8]; off [S4]<br>U1121.3 5V0_OUT: 4.905…5.055 V [S1–S3,S5–S8]; off [S4]<br>U1131.3 5V0_OUT: 4.905…5.055 V [S1–S3,S5–S8]; off [S4]<br>U1141.3 5V0_OUT: 4.905…5.055 V [S1–S3,S5–S8]; off [S4]<br>U1151.3 5V0_OUT: 4.905…5.055 V [S1–S3,S5–S8]; off [S4] | PASS rail; IN− SEQUENCING FAILURE (P1) |

### TCA4307 — U1205

Maker source: `project/datasheets/ti/tca4307.pdf`; direct citations: TI TCA4307 PDF p.3 pin functions; p.4 §§5.1, 5.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 8: **VCC** | 2.3…5.5 V; abs max 7 V | U1205.8 3P3VAUX: 3.135…3.465 V [S1–S4,S6–S8]; off [S5] | PASS (all powered states; off-state interfaces reviewed) |

### TCA6408A — U1200, U1201

Maker source: `project/datasheets/ti/tca6408a.pdf`; direct citations: TI SCPS192E PDF p.4 pin functions; p.5 §§6.1, 6.3; p.31 §10.1.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 15: **VCCI** | 1.65…5.5 V; abs max 6.5 V | U1200.15 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1201.15 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 14: **VCCP** | 1.65…5.5 V; abs max 6.5 V | U1200.14 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1201.14 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

### TCA9555 — U1202

Maker source: `project/datasheets/ti/tca9555.pdf`; direct citations: TI TCA9555 PDF p.4 pin functions; p.5 §§7.1, 7.3.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 21: **VCC** | 1.65…5.5 V; abs max 6 V | U1202.21 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |

### ADS7953 — U1220

Maker source: `project/datasheets/ti/ads7953.pdf`; direct citations: TI SLAS605C PDF pp.7–9 pin functions; p.10 §§7.1, 7.3; p.13 external reference.

| pin(s), datasheet name | required operating range; absolute maximum | instance.pin → connected rail and all-state range | verdict |
|---|---|---|---|
| 21, 32: **+VA** | 2.7…5.25 V; abs max 7 V | U1220.21 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4]<br>U1220.32 3V3_A: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | PASS (all powered states; off-state interfaces reviewed) |
| 28: **+VBD** | 1.7 V to +VA (the analog supply must always be ≥ digital); abs max 7 V | U1220.28 3V3_D: 3.234…3.366 V [S1–S3,S5–S8]; off [S4] | FAIL (P10): independent rails allow +VBD 3.366 V > +VA 3.234 V |
| 31: **REFP** | external reference 2.0–3.0 V; supply/reference circuitry abs limits in §7.1; input current ±10 mA | TEL_REF: 10 Ω to 2V5 and 10 µF to GND<br>citation: TI SLAS605C p.10 §§7.1, 7.3; p.13 external reference | PASS when 2V5 on; conversion invalid with reference off |
| 30: **REFM** | reference ground input; GND potential | U1220.30 GND: 0 V [S1–S8]<br>citation: TI SLAS605C pp.7–9 pin functions | PASS |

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
