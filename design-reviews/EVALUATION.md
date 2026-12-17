# How good was each review? Round 1 (2026-12-16)

Jason asked for this so that later boards can use fewer outside reviewers. The criteria were fixed before any report
was read; the scores are filled in after each report has been checked.

## The runs

Each ran through GitHub Copilot CLI 1.0.128, in its own directory, with `design-reviews/start_reviewer.sh`, on
commit f66d640, at the highest reasoning effort the model accepts:

| reviewer | Copilot id | effort | started | finished | wall time | AI credits | premium requests | tokens in / out |
|---|---|---|---|---|---|---|---|---|
| GPT-6.3 Astra | gpt-6.3-astra | max | 16:34 | 17:41, stopped by the monthly quota | 67 min | 4554 | 1 | 34.3 M (29.4 M cached) / 0.24 M |
| Gemini 4 Carbon | gemini-4-carbon | high (its highest) | 16:34 | 17:41, stopped by the monthly quota | 67 min | 1593 | 1 | 17.6 M (15.6 M cached) / 0.24 M |
| Grok 4.7 | grok-4.7 | xhigh (its highest) | 16:34 | 17:03 | 29 min | 2275 | 1 | 34.2 M (32.6 M cached) / 0.54 M |
| Kimi K3.1 Pro | kimi-k3.1-pro | max | 16:34 | 17:26 | 52 min (200 min of model time, in parallel helpers) | 8544 | 1 | 342.6 M (338.7 M cached) / 0.99 M |
| Claude Opus 5.5 (the author) | in its own session | | 16:34 | 16:44 | 10 min | (the Claude Code session) | | |

The four outside runs used 16,966 AI credits together, about $170 at GitHub's $0.01 a credit. The plan's 7,000
included credits ran out first, then the account's additional-usage budget, at 17:41, with two runs still working
("You have exceeded your monthly quota"). GitHub's usage page for December agrees with the usage files within 1 %
for each model: Kimi 8,549, Astra 4,555, Grok 2,282, Carbon 1,580. Astra's context summaries ran on GPT-6 Luna
(31 credits), listed under Luna there. On that page the column "Included usage" is each model's whole use in
dollars, included and additional together; it sums to the $170.

## The criteria

The criteria come in the order they matter for a working board.

1. **True findings that change the order or the bring-up** (blocker or major, confirmed by the author against the
   data sheet or by a rerun). This is the review's value.
2. **Unique true findings:** a true finding that no other reviewer, nor the author, made. This is what a reviewer
   adds that the others do not, and it decides who to keep.
3. **False findings:** a claim the evidence refutes, or a severity far from the truth. These cost reconciliation
   time, and a false blocker costs trust. Precision is true findings over all findings.
4. **The four mandatory audits:** done from the data sheets, complete, and correct against the author's audits and
   the facts.
5. **Following the brief:**
   - `RUN.md` with its name and commit;
   - the skeleton first;
   - every section of the report;
   - A1 to G4 answered by number;
   - evidence cited by page;
   - nothing written outside its directory, and no data sheet text in it.
6. **Evidence and reproducibility:** each finding with its place, its evidence and a fix; scripts kept in `work/`.
7. **Cost:** AI credits, tokens and wall time, from `_runs/*.usage.json` and the run logs.

Each finding is listed below with the author's verdict: **true**, **partly true** (right fact, wrong severity or
fix), **false**, or **unverified** (needs hardware or a tool not here).

## The findings, reviewer by reviewer

### Grok 4.7: "order after the listed fixes" (12 findings: 5 major, 3 minor, 4 notes)

| id | its severity | the author's verdict | evidence checked |
|---|---|---|---|
| F1 output held high into a short burns the 2 ohm, sags 5V0_OUT | major | **partly true, minor**: already in DESIGN_NOTES (J1100 row) and OPTICS_IO line 59; only the README's table lacks it | documents |
| F2 README's input range against the TLV3801 | major | **true, minor to major**. The TLV3801 has back-to-back diode pairs with 2 x 50 ohm between IN+ and IN- (tlv3801.txt L884-918): above about 1.4 V differential, current flows into the threshold node. A 5 V pulse in 50 ohm mode is 2.5 V at the tap, about 3.7 mA, under the 10 mA limit, but it kicks the threshold. A level held above about 2.8 V in AC mode for longer than 50 ns exceeds the pin's absolute rating. The design notes covered the rail clamps, not this path | tlv3801.txt L233-284, L884-918 |
| F3 ADS7953 +VBD may exceed +VA by 0.13 V | major | **true, minor**: the conditions say VBD 1.7 V to +VA (ads7953.txt L158); no absolute limit between the two; a telemetry ADC; the fix needs a reroute | ads7953.txt |
| F4 fan eFuse ILM 9.09k outside 549 to 6650 ohm | major | **true, minor**; a value-only fix (6.65k, 0.5 A), no copper | tps25947.txt L354, L451 |
| F5 the overhang is not held; H3/H4 may miss on the ZCU102 | major | **partly true**: the base plate is BRINGUP's own step; H3/H4 on the ZCU102 unverified (a photograph) | BRINGUP 60-69 |
| F6 threshold map 5.7 % not 2.9 % | minor | **true, note** (as Astra's I1): the buffer's 100 ohm and the 100 ohm before IN+, 200 over 3.5 k; DESIGN_NOTES 8 corrected | gen/blocks2.py front_end |
| F7 LMG1025 IN- pulled to another 5 V rail | minor | plausible, harmless (140 mV) | |
| F8 FMC eFuse OVLO | minor | accepted by Grok itself | |
| F9 loop margin at the table's 100 MHz/V | note | **true**: max2871.txt L152 gives 100 MHz/V typical, no range; the "40 to 80 MHz/V the data sheet promises" in `sim/loop_tolerance.py` has no source here. Margin still 44 to 47.5 degrees | max2871.txt L152 |
| F10 VCXO control can exceed 3.0 V | note | likely true; a software clamp | |
| F11 end-launch slot vs thickness | note | known (ORDER_NOTES) | |
| F12 vertical SMA unchecked | note | a gap, not a finding | |

Also, in its audits: the TPS7A20 part file's variant still says 3.3 V out for the 1.8 V U310, and the model's
supply check skips a regulator's own output pin. That is a small blind spot in a gate (true, minor).

The brief: followed. It wrote RUN.md first, filled every section, answered A1 to G4 by number, did the four audits
(the FMC's handedness not explicitly), wrote two patches, and wrote nothing outside its directory. Its severities
run a step high (F3, F4 major).

### Kimi K3.1 Pro: "do not order this revision" (about 60 findings: 3 blockers, 32 majors, the rest minor and notes)

Checked by the author, most important first:

| id | its severity | the author's verdict | evidence checked |
|---|---|---|---|
| G3-1 the thermal model is a 120 mm plate; parts beyond it come out NaN, and NaN never reads OVER | major | **true, major**. `sim/thermal.py` line 37 has `W, H = 120.0, 68.5`; the board is 168 mm. Run as it stands, 9 of its 16 parts print `nan` (the PA, the driver, both LNAs, the modulator, the 8 V regulator, two 5 V regulators, both bucks), dropping about 4 W of the 10 W from the plate, and the gate reports only U850 | the script run as is, and a scratch copy with W = 168 |
| G3-2 corrected, the PA's lead is over its 85 C rating even with the fan | major | **true, major; the most important finding of the round so far**. With W = 168 the PA's ground lead is 93 C at 2 m/s and 88 C at 3 m/s (junction 146 and 142 C), 110 C in still air. Its 1.45 mm paddle has 2 vias, not the nine DESIGN_NOTES (line 1466) says it got on 12-08: the 8V0_PA pour on In4 now covers the paddle, so `tools/paddle_vias.py` found room for two. The README's "about 78 C at 2 m/s" and DESIGN_NOTES' table come from the 120 mm run of 12-08 | pcbnew: vias in U770's pad 13 and the copper under it |
| DNP-1 paste on all seven DNP parts' pads | major | **true, minor**: each is in the release's paste gerbers; solder domes on seven small pads (C775 on the PA's output); fixable in the release alone | the rev B paste gerbers' component attributes |
| E6-1 `final_checks.py` exits 0 with gates unmet | major | **true, minor**: it prints the unmet list and returns 0 | tools/final_checks.py 125-130 |
| P3 the mast feeds have no OVLO (pin tied to GND), so a 20 V supply reaches the mastheads | major | **true, minor**: a supply over the jack's 11-15 V label is misuse, but the main eFuse guards against it and these do not; the fix (OVLO to OV_JACK) is copper | netlist, gen/blocks2.py 738 |
| P10 ADS7953 +VBD above +VA | major | true, minor (Grok's F3) | |
| IO-06 a shorted REF OUT: 3.3 V into 33 ohm, 0402 rated 62.5 mW, buffer 50 mA absolute | major | **true, minor** | gen/passives.json; lvc1g17 sheet L135 |
| E4-1 the `.gbrjob` declares a uniform 35 um / 0.186 mm stack | major | **true, note**: JLCPCB takes the stack from the order form (JLC08161H-7628), not the job file | the release's .gbrjob |
| P1 TX_INH pulled to 5V0_TX drives the LMG1025s' IN- while 5V0_OUT is off | blocker | **partly true, minor**: the sheet's absolute limit is VDD + 0.3 V (lmg1025.txt L143), so it is exceeded while the two regulators ramp at different rates; the current is under 0.5 mA through 10 k. Not a blocker | netlist; lmg1025.txt |
| P2 live 3.3 V clocks into an unpowered CDCLVD1204 | blocker | **partly true, note**: the inputs are AC-coupled (10 nF, 68.1 ohm to VAC_REF), about +-0.5 V at the pin against VCC + 0.2 V; IN_SEL rests low through 4.7 k | netlist; cdclvd1204.txt L177 |
| B4-1 no Pockels HV interlock | blocker for HV use | **partly true, out of scope**: gateware and the external HV driver, not this order | |
| IO-03 the AC termination FET's body diode limits negative levels | major | known: DESIGN_NOTES line 300 | |
| MC-02 a 0.12 mm stencil against Samtec's 0.15 | major | known: ORDER_NOTES line 37 | |
| MC-01 mechanical fit unproved | major | overlaps Grok's F5 | |
| A6-1 the loop corner | minor | overlaps Grok's F9 | |
| RF-08 VCXO control above 3.0 V | minor | Grok's F10 | |
| PP-01 ADC capture gateware absent | major | out of scope (gateware) | |

The rest were checked afterwards (Prompt 105): "The rest of Kimi's and Astra's findings" below.

The brief: mostly followed; RUN.md first, the four audits, a patch, nothing written outside its directory. But
the severities are far too high (three blockers, none a blocker; 32 majors) and the verdict, "do not order", does
not follow from them. Its report is 2,736 lines: the reader has to triage it. Inside that, it found the round's
most important fault, which the author's own review and Grok missed.

### GPT-6.3 Astra: "do not order the unmodified release" (23 findings: 2 blockers, 18 majors, 3 minors)

Its report stops after section 5: the quota ended the run, and sections 6 to 9 are empty. It had written each
finding into REPORT.md as it went, so the findings survived.

| id | its severity | the author's verdict | evidence checked |
|---|---|---|---|
| T1 the PA is off the thermal grid and has lost seven of its nine paddle vias to the In4 8V0_PA track | major | **true, major**, the same fault as Kimi's G3, found on its own and with the cause; its patch 02 takes the plate from Edge.Cuts and makes NaN an error | as Kimi's G3 |
| P2 one legal power-good threshold can lock out all SPI | blocker at a corner | **true, major**. Each TPS7A94's PG trips at 94.7 % of its output (0.2 V x (1 + 280k/12.4k) = 4.72 V against 4.98 V). With the sheet's limits (VFB_PG 0.19 to 0.21 V, L374; FB_PG leakage 100 nA, L380; NR current 1 %, L283) and 1 % resistors the trip reaches 5.08 V while the output can be 4.88 V. The five PGs are wired together (RAILS_PG) into U401, the only enable of the SPI translator U400: one PG low and the card cannot be programmed. Unlikely on two boards, but the fix is three resistor values, no copper | netlist; tps7a94.txt |
| L2 the DAC cannot take one update per microsecond | major | **true, minor for the order**: `sim/lock/carrier_loop.py` assumes TU = 1 us; the PE43711s on the same bus are rated to 10 MHz, so a DAC8551 frame takes about 2.5 us. The loop needs re-simulating at 3 us, or the DAC its own bus next time | carrier_loop.py |
| I5 the lock LEDs load the MAX2871's LD pin past its 0.3 mA rating | minor | likely true, minor; read lock with the LEDs off | |
| P5 ADS7953 supply order | major | true, minor (Grok's F3) | |
| P6 the fan's current limit outside TI's range | major | true, minor (Grok's F4) | |
| P7 the six loaded outputs are not in the maximum budget | major | true, minor (Kimi's A7-1); the README already sends a full system to the jack | |
| I2 REF OUT's short overloads the gate | major | true, minor (Kimi's IO-06) | |
| I3 the VCXO starts outside its control range | major | likely true, minor (Grok's F10) | |
| L1 40 to 80 MHz/V is not the MAX2871's guarantee | major | true, note (Grok's F9) | |
| P1 both references drive U640 while 2V5 is off | blocker | partly true, note (Kimi's P2): AC-coupled | |
| S1 the synchronization procedure's factor of two | major | true, note (with Kimi's B4-2): below | |
| P3, P4, P8, M1, I1, R1, R2, V2, I4, V3, V1 | major to minor | checked afterwards: below (R1, the self-test path's isolation, is true and major). V3 and V2 are faults in the project's own tools (the as-laid extraction, the timing runs) and worth a look before the next route | |

The brief: followed until the quota ran out. RUN.md first, the four audits done (5.1 to 5.4 complete), five
patches. Severities a step or two high. Nothing written outside its directory.

### Gemini 4 Carbon: no findings delivered

Its REPORT.md is the skeleton it wrote at 16:35, every section "in progress", when the quota stopped it at 17:41.
Its work files show it had run Vivado on every carrier, audited the power pins, the pairs and the connectors, and
was diagnosing the thermal model's `nan` for U770, U740 and U210: the same fault as Kimi and Astra. It did not
write findings into the report as it went, so none survived. Not a fair test of the model; a fair one of the habit.

### Claude Opus 5.5, the author's own review (written before reading any other)

"Order as it is": wrong. It found one thing no one else did (the arms' gain is 1.81, not 2: a documentation fix)
and confirmed the four audits, but missed the PA's paddle vias and the thermal gate's NaN, the power-good
threshold, the fan's current limit, the DNP paste and the ADS7953's supply order. It read the gates' summaries
("every gate met but C5") and trusted them; the outside reviewers ran the scripts and read their output.

## Scores

| reviewer | true majors | unique true findings | false (of those checked) | severity | audits (of 4) | report complete | credits | minutes |
|---|---|---|---|---|---|---|---|---|
| GPT-6.3 Astra | 3: the PA's vias and thermal gate (with the cause), the PG lockout, the self-test path's isolation (R1) | PG lockout, DAC rate, LD loading, the threshold's pull, the 3V8_SW bead drops, two tool faults | 0 | a step or two high | 4 | to section 5 (quota) | 4554 | 67 |
| Kimi K3.1 Pro | 2: the PA's vias and thermal gate, the self-test path's isolation (B3-1, with Astra) | DNP paste, final_checks' exit status, mast OVLO, the .gbrjob stack, the back fiducial's place, the inputs while unpowered, the chokes' cold ends; its G1-1 led to the jack's diode | 1 of 60 (RF-01; 3 blockers overstated, RF-06 2.76 dB that is 0.45) | far too high | 4 | yes | 8544 | 52 |
| Grok 4.7 | 0 | TLV3801's input diodes into the threshold, the TPS7A20 part file | 0 | a step high | 4 | yes | 2275 | 29 |
| Gemini 4 Carbon | 0 | none delivered | | | 0 in the report | no (quota) | 1593 | 67 |
| Claude Opus 5.5 (author) | 0 | the arms' gain | 0 | too low ("order as is") | 4 | yes | | 10 |

One board and one round: weak evidence, but the spread is wide.

## What to use next time

- **GPT-6.3 Astra first.** It found both faults that change the order, at half Kimi's cost, and it wrote as it
  went. If only one outside reviewer runs, run this one.
- **Kimi K3.1 Pro second, when the budget allows.** It also found the PA, and four true minor faults no one else
  did, but at 8,544 credits and with severities that need re-grading.
- **Grok 4.7 as the cheap third.** Accurate and well calibrated, but it missed both major faults.
- **Gemini 4 Carbon: not again until it is tested alone**, with the rule below, on a smaller job.
- **Budget the credits.** The four in parallel spent 16,966 credits (about $170) in 67 minutes: the plan's month
  and the additional budget. A month of the plan, 7,000 credits, holds one Astra run (about 4,600, $46) or Astra
  and Grok (about 6,900); Kimi alone (about 8,500, $85) goes past it. Run two at a time, Astra first, and check the
  account's remaining credits before starting.
- **The brief now says it louder:** write each verified finding into REPORT.md at once; a run can end at any moment.
- **The author's own review is not a substitute.** It trusted the gates' summaries; run the gates and read
  their numbers, and check that every gate rejects NaN and parts outside its model.

## The rest of Kimi's and Astra's findings (checked 2026-12-16, Prompt 105)

Jason asked for the remaining findings to be checked for any real problem. Two agents checked them read-only
against the reviewed tree (f66d640), each with file and line evidence. The author confirmed both "fix before the
order" items on the board and in the netlist. "Done" means changed in this commit.

| id | verdict | action |
|---|---|---|
| **(new) the DC jack's diode D350** | **true, major**: found while checking Kimi's G1-1. Bare SMA pads with 0.2 mm tracks (`copper.HEAVY` asks 1.2 and 1.0 mm). 2.5 A through the jack (the card and both mast feeds) is 1.25 W, against the sheet's 70 C/W on 5 x 5 mm pads and its 125 C junction. No gate saw it: the model gives the jack's path no current | **done**: pours of JACK_IN and 12V_JACK on B.Cu at its pads (`tools/hand_repair.py` 10); bring-up measures it with both feeds loaded |
| Astra R1, Kimi B3-1 (with B3-2) | **true, major**: the self-test branch (R775, U780 off, ST_LINE, R801) gives 62 to 86 dB from TX OUT to RX IN against the board's 100 dB (DESIGN_NOTES 19.3), behind the external filter | noted (DESIGN_NOTES 19.11): the path is the calibration method; bench measurement; R801 lifted for link runs if needed; software defines the switch's state; next revision a switched, terminated injection |
| Kimi RF-04 | partly true: the matching parts' 1.6 mm stubs cost 0.01 to 0.25 dB. The 1 uH chokes' cold ends have no bypass, but the remedy proposed (a capacitor there) would not help: in the band the molded 1 uH is a lossy sub-pF capacitor, and a capacitor at its cold end resonates with it (`sim/bias_tee_leak.py`, Prompt 106). The real weakness is node A's 100 pF on 1.2 mm of 0.10 mm track: the feed's copper gets the carrier at -15 to -48 dB, a second TX-to-RX path of about -85 dB median | **done** (Prompt 108): L1301, the transmit feed's 1 uH, not fitted, which takes the transmitter off the feeds' copper; bench measurement; next revision: node A's capacitor on wide copper, two in parallel |
| Kimi RF-05 | true as a tool fault (the extraction does not fail on unreferenced copper); effect under 0.08 dB | next revision (tool) |
| Kimi RF-01 | **false**: compared the 4-step span with the 1 Vpp reference | none |
| Kimi RF-02, RF-03 | known (C5; S6 and TO_FETCH 20) | none |
| Kimi RF-06 | partly true: 0.45 dB, not 2.76 (the model's own 0.5 pF was dropped) | bench calibration |
| Kimi RF-07 | unverified (needs a finer openEMS mesh) | none |
| Kimi RF-09, P11 | true, known (19.3 "not computed"; the spur model stops at ten harmonics) | bench |
| Kimi RF-10 | true (a pass) | none |
| Kimi E2-1 | true: the transmit legs are 75 to 81 mm as routed, 18 % overshoot at the pin by `sim/tx_line.py`'s own model, not 10 %; settling unchanged at 2.0 ns | next revision (notes and model) |
| Kimi E2-2 | geometry true; no overstress, no false edge | software (drive and slew settings); scope OUT5 at bring-up |
| Kimi IO-02 | partly true: unpowered, a stiff 5 V puts 30 to 50 mA through the 100 ohm 0402 and the clamp | **done**: README and OPTICS_IO, +-1.5 V while off |
| Kimi IO-04 | known (OPTICS_IO), apart from ESD | next revision: a TVS at the input jacks |
| Kimi IO-05 | partly true: only on a fault; 13 to 15 mA within the THS4541's 20 mA | none |
| Kimi IO-07 | partly true: 94.9 uV a step, not 103 | software: bound the trim codes |
| Kimi IO-08 | true: the unfitted 2.2 pF gives a pole near 950 MHz, about 1 dB at 500 MHz, not 3 | **done**: DESIGN_NOTES 19.3 |
| Kimi IO-09, PP-04 | true | software |
| Kimi IO-10 | true: `gen/sheet_dac.py` says 100 ohm and 1 uF for the thresholds; they are 1 k since C10 | **done** (schematic text) |
| Kimi B2-1, Astra R2 | partly true: the range table is consistently peak-referenced; a figure mixes peak and idle; requirement 6's -75 dBm at 13 dB | next revision (documents) |
| Kimi B3-2 | partly true (the system): ROOF_AND_LAB and EXPERIMENT_SETUP cited a module band filter rev B does not have | **done**: an external channel filter ahead of RX ANT |
| Kimi B4-2, Astra S1 | true: a one-way delay moves the path by half, not in full; REF IN was called AC coupled | **done**: SYNCHRONIZATION |
| Kimi A7-1, A7-2, Astra P7 | true, known: the maximum budget omits the outputs' loads; the README sends a full system to the jack | next revision (model) |
| Kimi P3 | true: the mast feeds' OVLO is tied to ground | next revision |
| Kimi P4, P5, P7, MC-08, PP-05 | true, trivial or no effect | none |
| Kimi P6 | as Astra's P2 | **done** (power-good at 87 %) |
| Kimi P8 | true (the model) | next revision |
| Kimi P9 | true: turn-on 10.3 to 10.7 V at the jack; the 11 V label is safe | none |
| Kimi G1-1 | arithmetic true, physically negligible (short necks between pours) | led to the jack's diode, above |
| Kimi G1-2 | true: `tools/rail_drop.py` called its one-path figure a lower bound; it is an upper bound | **done** (docstring) |
| Kimi B1-1 | true, already "est." in the README | none |
| Kimi E5-1 | true: ORDER_NOTES gave the third back fiducial at 111.5 mm; it is at 159.5 | **done** |
| Kimi E6-2, E6-3 | true in the code, no effect on this release (every fitted part has a code; the rule file regenerates byte-identical) | the release now fails on a fitted part without a code |
| Kimi MC-03, MC-04, MC-07, PP-03 | true gaps, known or tooling | next revision |
| Kimi MC-05 | partly true: the end launches clamp the edge | **done**: an order remark (ORDER_NOTES) |
| Kimi MC-06 | true: PLAN said the module reads PG_C2M; it is open | **done**: PLAN |
| Kimi PP-02 | true: BRINGUP allowed VADJ 1.8 V; the ZedBoard's constraints are LVDS_25 | **done**: BRINGUP |
| Astra P3 | true mechanism, no damage: with VADJ off and 12 V on, the comparator rail rises to 0.5 to 0.7 V; the FDAs' PD pins follow it, and the THS4541 is guaranteed off only below 0.7 V | bring-up: measure the rail, both PD pins and 5V0_A's current with VADJ held off; next revision |
| Astra P4 | partly true: 5V0_A under 5.0 V needs every tolerance at its limit at once | bring-up reads the DAC's REF-ALM (BRINGUP); next revision: 0.1 % resistors |
| Astra P8 | true as a gate fault: the bead pads count as sources, so 3V8_SW and 5V5_SW were never measured; worst, U300 has 224 mV of headroom against 87 mV of dropout | next revision (tool) |
| Astra M1 | partly true: an open check, not a wrong CPL (JLCPCB has no drawing; rotation 0 as rev A's edge SMA) | **done**: the preview check in ORDER_NOTES |
| Astra I1 | true (and Grok's F6): the threshold's pull is 5.7 %; thresholds -1.75 to +3.91 V at the jack | **done**: DESIGN_NOTES 8; gateware calibrates |
| Astra I4 | likely true | gateware (dwell, discard stale samples) |
| Astra V1 | true; `final_checks.py` undoes the page fit first | none |
| Astra V2, V3 | true tool faults (17 of 23 timing ports after the renames; -300 dB on one LO section by an extraction topology error) | next revision (tools); no number the order relies on |

## Fixed before the order, and left for the next revision

Fixed (DESIGN_NOTES 19.11 has the details): the PA's paddle vias and the thermal gate; the jack diode's copper; the
power-good thresholds; the fan's ILM; no paste on DNP parts; `final_checks.py`'s exit status and the release's code
check; the documents above.

Left for the next revision: the self-test path's isolation (a switched, terminated injection); the bias tees'
node A (the 100 pF on wide copper at the 6.8 nH's pad, two in parallel, checked in EM; meanwhile the 1 uH can be
left off where a feed is not used); the model to carry the jack's current (so that rail_drop and widen_heavy judge 12V_JACK,
JACK_IN and the feeds), and the router to lay `copper.HEAVY`'s widths; ADS7953 VBD and VA sequencing (Grok F3);
the mast feeds' OVLO (Kimi P3); REF OUT's short (Kimi IO-06); the comparators' rail with VADJ off (Astra P3); a
TVS at the input jacks; the transmit legs' overshoot (E2-1); the bead pads as sources in rail_drop (Astra P8); the
extraction to fail on unreferenced copper (RF-05) and its LO topology (V3); the timing runs after the renames (V2);
the maximum budget's loads (A7-1); the copper layer-number markers (already known). From the time-transfer study
(Prompts 110 and 111, `docs/TIME_TRANSFER.md` section 10), possible improvements: REF OUT able to carry the
recovered VCXO, as rev A's did; a T/R switch on the board, on its own jacks as on rev A; REF IN's comparator on
the jack's full voltage; the OUT jacks enabled apart from TX_INH (low priority).
