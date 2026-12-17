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

