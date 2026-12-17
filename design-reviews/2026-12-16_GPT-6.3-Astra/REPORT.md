# CostasLink-FMC rev B: independent pre-order review, f66d640

## 1. Verdict

**Do not order the unmodified release.** Three priorities: (1) isolate the live clocks and
baseband from the VADJ-off domain (P1/P3); (2) fix the five-way power-good lockout (P2);
(3) restore PA heat removal: there are **two**, not nine, paddle vias, and the model omits
the PA from the board (T1). Requalify loaded rails and assembly before committing the pair.
For an apparently dead card: first check FRU, bank settings and measured VADJ; then the five
FB_PG voltages, U401.2 and U400.22 if SPI is dead; then both input currents and 5V5_SW for
resets under load. Avoid the jack-alone clock stress even during diagnosis. X-ray J101 and
check continuity before blaming software; leave U770 off until cooling is qualified.

## 2. Findings

| ID | Severity | Confidence | Area | Title | Smallest fix |
|---|---|---|---|---|---|
| P1 | blocker | likely | C3,C4,E6 | Both references drive U640 outside its off-state rating | Qualify both drivers with 2V5-good, including on power-down |
| P2 | blocker at corner | verified | C4,C5 | One legal PG threshold can lock out all SPI | Lower all five FB_PG ratios; qualify actual DAC readiness separately |
| P3 | major | likely | C2,C4,E6 | PD does not disconnect the powered demodulator from the unpowered windows | Sequence U850 and the thresholds too; measure injection |
| P4 | major | verified | C4,G1 | The nominal rail envelopes do not include specified tolerances | Tighten divider and set resistors; prove margins including copper |
| P5 | major | verified | C5 | U1220's supply ordering is unconstrained | Put +VBD and +VA on one local supply |
| P6 | major | verified | A7,C4 | Fan limit outside TI range; jack priority, OV and hold-up not guaranteed | Respecify limits, restrict supply and prohibit live changeover |
| P7 | major | verified | A3,A7,G3 | None of the six loaded outputs is in the maximum budget | Rebudget and require jack power and matched loads |
| P8 | major | verified | A5,E6,G1 | The rail gate treats the load ends of the switcher buses as sources | Orient feeds and solve loaded copper including pours |
| T1 | major | verified model fault, likely stress | E3,E6,G3 | U770 is off the thermal grid and has lost seven expected vias | Reserve a via field before routing; qualify cooling at load |
| M1 | major | verified open check | D3,E4 | J1300/1350 rotation cannot be signed off in this release run | Obtain placement proof or hand fit; agree slot and process first |
| I1 | major | verified | A2,C6 | Threshold endpoints and arbitrary combinations of signal and threshold are not available | Derate, calibrate, set legal pairs of levels and codes |
| I2 | major | verified | C3,G3 | REF OUT's specified test overloads a logic gate | Use a qualified line driver or a smaller specified swing |
| I3 | major | likely | C3,B4 | VCXO starts outside its specified control interval | Preload center before relying on RX, limit codes and qualify acquisition |
| L1 | major | verified | A6,C1 | 40-80 MHz/V is not the MAX2871 guarantee | Sweep the actual reference modes and gains; select CP by band |
| L2 | major | verified | B1,C3,C5 | The DAC cannot accept one update per microsecond | Schedule 3-4 us or change the DAC and isolate its bus; requalify the loop |
| R1 | major | likely | B3,C1,G4 | The off self-test branch bypasses the external channel filter | Break the injection arm for duplex use, or add switched isolation |
| R2 | major | likely | B2,C2 | The low-level lock/decode and false-event specifications are inconsistent | Rebudget at the actual number of ADC bits, bandwidth and peak/idle ratio |
| V2 | major | verified | B1,D1,E6 | Six physical ports fall out of each timing run | Translate timing-only names, require a complete pin set, rerun |
| S1 | major | verified | B4 | The synchronization procedure overstates its check by two; its proposed coax test is unsafe | Correct delay convention; use independent calibrated, DC-isolated cable measurements |
| I4 | major | likely | C5,C6 | Fast channel scans can report the previous telemetry voltage | Dwell on the same channel, discard old results, validate step settling |
| I5 | minor | likely | C1,C6 | Lock LEDs load the PLLs beyond their guaranteed logic test | Buffer LD or raise R1212/13; verify with LEDs switched both ways |
| V3 | minor | verified | C1,E6,F3 | Extraction opens a real copper connection in the RX LO | Split at overlapping end caps, check all four through paths |
| V1 | minor | verified | E4,E6 | Standalone launch check samples the wrong board coordinates | Use the actual drill origin |

## 3. Evidence and fixes

Confidence refers to the observation, **not** a measured failure rate. A blocker at a specified corner
need not occur on either of two typical assemblies. Values below use physical pad nets independently
matched to the exported schematic (`work/nets.py`, `pins.log`); `work/corners.py` asserts the component
connections before doing the calculations (`corners.log`). Page numbers are the local makers' sheets,
not the project's paraphrases. Ranges are in volts unless stated otherwise.

**P1 — blocker, likely.** `gen/blocks.py:165-172`, `gen/blocks2.py:80-84,129-145`,
`gen/build_model.py:20-36`. Jack alone and blank-FRU ZCU102 are *intended* steady states. U640.5 is
then zero but U665 and U615, fed by 3V3_PLL_TX/RX, still switch. From each pin 4 through
R6400/C6400 or R6410/C6410 (124 ohm/10 nF) to U640.6 or .3, there is 68.1 ohm to the
100 nF bypassed VAC_REF, **not isolation**. CDCLVD1204 p4 sec 5.1 allows -0.2 to VCC+0.2, a
0.4 V wide window when off. For 3.3 V, Rout=20 ohm, the unloaded-by-clamps swing is
3.3*68.1/212.1 = **1.06 Vpp**, time constant 2.12 us vs a 40 ns period. No DC bias can fit
that swing in the window. Illustratively holding the pin at 0.2 V around zero would require about
7 mA peak of extra sink; TI specifies no such allowable injection. Even `sim/clk_edge_result.json`
gives 1.07-1.12 Vpp powered. Actual clamp, phantom VCC and damage are unknown. `gen/model.py:532ff`
tests DC current, not AC or negative excursions; `sim/clk_edge.py` tests a powered part.

Use an OE/Ioff-capable buffer on each branch, default off, released only after U640 bias is up,
or power the two Schmitt gates from the switched clock domain if the input, loading and re-simulated
slew permit. Do not interrupt the separate PLL reference taps. Also interlock U640.2: a retained
high on U1200.9 puts ~2.24 V through R668/669 with 2V5 off. Before the prescribed jack-alone test
(`docs/BRINGUP.md:33`), isolate the two coupling paths and keep the selector low. Scope U640.3/.6,
VAC_REF, 2V5 and VADJ on ramps in both directions, **not** just after configuration.

**P2 — blocker at corner, verified by construction.** `gen/blocks.py:144-174,255-258`,
`gen/blocks2.py:562-571`. U220/230/240/250/1160.4 wired-AND to R209, U401 and the only
enable for U400. R209=47k is fine. TPS7A94 pp6-7 electrical characteristics: 190-210 mV
rising, 6 mV *typical* hysteresis, +/-100 nA FB_PG. On U250 pick R253=133k +1%, R254=12.4k
-1%, R252=16.5k -1%, -1% NR current. Even with zero offset/leakage the steady FB is only
~203 mV; the comparator can require 210 mV, even its nominal-hysteresis falling point is 204 mV.
Thus neither a slow start nor a transient crossing assures retained PG. This example is inside the
NR accuracy test conditions. U401 leaves OE high if **any one** stays low: no bus writes,
LO programming or TX enable. These are 1% parts in the actual BOM, not precision ratios.

| Rail | Ideal NR target | Low steady estimate | Rising PG high including leakage | Trial top instead of existing, same 12.4k bottom | New rising high |
|---|---:|---:|---:|---|---:|
| RX, TX, OUT | 4.980 | 4.879 | 5.076 | R223/233/1163 267k not 280k | 4.850 |
| A | 5.100 | 4.997 | 5.198 | R243 274k not 287k | 4.972 |
| 2V5 | 2.475 | 2.424 | 2.521 | R253 127k not 133k | 2.417 |

Calculation: `Vtrip = VFB*(1+Rt/Rb) +/- I*Rt`; `Vo = 150 uA*Rset +/- errors` (P4).
Parallel divider impedance remains below 12.5k, i.e. 100% current limit, not 60/80%
(pp34-35). These are trial E96 values, **not** a new precision supply supervisor: use tighter
ratios or more guard for temperature and ripple, verify fast-start/inrush and do not use the
earlier PG as permission to transmit. Check U400.22 goes low and stays low at voltage and load
extremes. A 47k pull-up and a DMM on the rail alone do not test this.

**P3 — major, likely.** The cure in `gen/blocks2.py:338-366` turns off the active FDA, not
its resistors (THS4541 p33 sec 8.1 explicitly addresses feed-through). U850.7 is grounded,
so with no VADJ, 5V0_RX still supplies it; ADL5380 p3 I/Q outputs gives Vs-1.2 V with ADJ open.
Example U850.4 -> R868 -> R860 -> R862 -> I_AMPP -> R865 -> U902/903/908.4.
Take 25+22+200+402 ohm upstream, 200+124 ohm ADC path to ground, FDA disabled high-Z.
Thevenin at the comparators is **1.26 V through 238 ohm** (1.07 V even for 3.2 V common
mode). At a 0.3 V clamp that's ~4 mA **per leg**, four legs, not a claim of 10 mA per input.
Compare TLV3801 p5 sec 6.1 VCC+0.3 and U300's *typical* 150 ohm discharge
(TPS7A20 p7). A simple shared-rail example with four 0.3 V clamps and only this discharge
gives ~0.69 V on the supposedly dead rail; real internal loads and diode curves matter.
PD itself is pulled to that rail through R869/879, close to the 0.7 V off guarantee
(THS4541 p7). Nine nonzero stored DAC outputs through 1k after loss of VADJ can add to it.
`gen/model.py:458-477,532ff` does not solve the loaded passive network or sum the clamp currents.

Switch/gate the demodulator supply with the receiving domain, sequence threshold reset and
verify discharge or provide real isolation. ENBL high alone only partially powers U850 down.
Check 3V3_CMP, all four arms, PD and FMC pins with VADJ absent/removed and codes retained.
At normal cold start DAC60508**Z** zero-scale is itself below the single-supply TLV input range
(>=1.5 V): with 2.40 V signal, even a two-load DC clamp example gives ~0.87 V on the
1k threshold node (TLV3801 pp14-15 Eq 1). Mask decisions until programmed and settled.

**P4 — major, verified envelope error.** `gen/blocks.py:101-122,134,148,159-185`,
`docs/MODEL_CHECKS.md:26-46`. R320/321=59k/10k and R330/331=37.4k/10k are 1% each.
TPS62933F p6 FB: 0.792-0.808 at 25 C, 0.788-0.812 at 0-85 C junction, 0.784-0.816 full.
Using `FB*(1+Rt/Rb)` at opposing limits gives 5.372-5.672 even at 25 C, 5.345-5.700
at 0-85 and 5.318-5.728 full, **not** 5.38-5.66. 150 nA at FB is another 9 mV
sensitivity. A lightly loaded FB22/23/24/116 branch cannot be counted on to drop the excess
over the TPS7A94 5.7 V recommended input (6.0 absolute, pp4-5). The low end vs a high U240
leaves about 0.11 V *before* bead/track loss. The other bus spans 3.658-3.930, not 3.70-3.88.
TPS7A4700 p6 overall accuracy is 2.5%, not 2%. The TPS7A94 p6 1% current term **plus**
the 1% setting resistor and 2 mV offset gives the screening ranges in 5.1, not the
model's 1.5%; even that current specification is conditional on VIN <=5.5 and VOUT <=5.1.

Consequence: U240 can give 4.997 V before distribution, vs 2*2.505=5.010 V for a high
internal reference (DAC60508 pp6,9 and p23 sec 8.3.2.1). REF-DIV off, gain two: headroom
is not proved; alarm can zero **all eight** outputs per chip. This is not a precise
prediction of its analog trip point. Nor is the nominal 11 ms fast-start formula final settling:
TPS7A94 p37 says fast charge stops at ~93%. For the stated 4.7 uF, 34k gives 160 ms tau,
~220 ms from 93% to 5.01 V at nominal, shorter with DC bias. Verify STATUS/REF-ALM on
all three DACs after settling, read back and inhibit on error; do not assume all-zero is valid.

Start with 0.1% low-tempco dividers (5.392-5.649 and 3.705-3.880 incl. 150 nA sensitivity)
and NR resistors, then budget actual load, temperature, ripple, DC-biased C and dropout.
For U240 guarantee headroom including the actual input range with TI or use a separate
precision supply/reference solution. Do not merely raise the buck. Measure least 2V5 at
the TLVs under load; 2.424 V at the regulator leaves only 24 mV over 2.4 (G1).

**P5 — major, verified.** `gen/blocks2.py:668-688`, `gen/parts/ads7953.json` (+VBD
independent maximum; the notes actually mention the tighter limit). ADS7953 RHB pp8-10,
recommended operating conditions, and p12 test conditions: 1.7 <= +VBD <= **+VA**.
U1220.28 on U290, .21/.32 on U280; TPS7A20 p6 DBV allows 3.3495 vs 3.2505,
99 mV inverted before load, independent ramps too. Not a 7 V absolute-max breach.
Feed pin 28 **and C1241** from the same local source as .21/.32, carry through the
logic/backfeed and layout checks. Add a cross-supply rule. Keep conversion disabled until
TEL_REF is valid; GPIO0 has a pull-up to 3V3_D even with the analog rail absent.

**P6 — major, verified settings; handover risk conditional.** `gen/blocks2.py:691-712,731-747`,
`gen/blocks.py:69-99`. TPS259470A p8 sec 6.3 permits 549-6650 ohm ILM. U1400.9 R1401
9.09k is plainly outside: 3334/R = 0.367 A is **extrapolation** (p32 Eq 7). U1301/1351
6.65k are at the endpoint, +1% just beyond it. Even at 6.65k the p9 limit is
0.425-0.575 A. Use e.g. 6.49k 1% (0.514 A nominal) only if the protected load, cable,
fault budget and carrier tolerate the larger limit; otherwise use a part specified for
0.37 A. Check fan stall, foldback below 1.9 V, 2.2 nF timer (~1.85 ms nominal) and
auto-retry (110 ms typ, pp10-11). A 12 V fan also sees the actual jack-derived bus.

U200/U350 UV rise 9.63-10.40 and U350 OV rise 14.54-15.68 **behind** D350, OV release
13.22-14.31 (pp9-10, 1% ratios and leakage). A nominal 15 V supply can lock out;
mast U1301/1351 are upstream of this OV switch and can still feed the wrong voltage
if enabled. R358/359 and U350.3 into U200.2 at JACK_IN=10.2 V: 1.251 V nominal but
1.078 V at high Rt, low Rb, 3.1 uA sink, below 1.223 V required to guarantee priority.
At 14.6 V nominal divider gives 1.79 V, above the 1.5 V top of p8's OVLO operating
range (not above its absolute limit; the sheet also uses OVLO for logic switching).
Direct `12V_BUS` C totals **65.2 uF** not the 100 uF in `docs/DESIGN_NOTES.md:48`;
1 A x 90 us / 65.2 uF = 1.38 V even without DC derating, excluding remote C behind beads.
Not proof of a reset, but not seamless by calculation. Reseat only cold, use regulated
12 V with adequate headroom, lock out both mast feeds on invalid jack, and scope
source take-over, load release and plug transients. D351 C41411782 catalogue clamp
32.4 V at 6.2 A does not prove <28 V at U350 (p7). Rate it against the actual surge.

**P7 — major, verified omission in the calculation.** `gen/build_model.py:49` still assigns an estimated
10 mA for **four** drivers to **5V0_A**; `docs/MODEL_CHECKS.md` gives **0 mA** on
5V0_OUT. `sim/budget_max.py:19-55` scales that. For six 50 ohm loads see A3/A7:
~1.36 A at 12 V even at 10 MHz/50% in the high-load scenario. This is *additional*
to the known fan issue. U200 is not a 1 A protector (1.249 A nominal before spread
and timer). `docs/DESIGN_NOTES.md` 10.2 discloses the DC omission but assumes small
pulse averages; that needs a duty and rate limit. Model loaded pulse patterns and static faults, require independent
jack power for the experiment, and inhibit high-load operation on source loss.

**P8 — major, verified gate defect.** In the unmodified `tools/rail_drop.py:310-349`
**both ends** of a bead are in `src`, as are both ends of many other series feeds.
The `npins>2` reporting filter then hides the loads. Thus `work/rails.log` says
`3V8_SW 9 sources; ... -` and `5V5_SW 7 sources; ... -`. Current walking excludes
source pads. In reality exactly one inductor (L330.2 or L320.2) feeds each; there
is no other regulator at FB300.1. This is independent of the island correction.
Patch 01 uses the model's directed derived rails and measures the actual upstream
pads. Same copper, same Dijkstra: 992 -> 1128 current tests, 166 -> 190 reported
load/ref groups, **six** now over 40 mV. FB300.1 is 172 mOhm x 1.030 A = 178 mV
on the project's deliberately pessimistic whole-rail-current test, **not** a
prediction of 178 mV of droop there. See G1 for actual current splitting.
Fix the test first, not by whitelisting six beads. Sense near the loads or shorten/
parallel the high-current 3V8_SW path and close regulator headroom on the resulting board.

**T1 — major, verified omission, likely PA overtemperature.** `sim/thermal.py:38,183-222`
models **120** mm. The slice for U770 at x=150.285 is empty. `--jack 12 --pa 1.4`
prints a finite total power, but **NaN** lead and junction, and the limit comparison
does not fire. U850 just straddles x=120, so its heat is crowded into the last cells.
Patch 02 takes the plate from Edge.Cuts and makes empty/invalid results errors.
Independently, `work/repairs.py` and `tools/paddle_vias.py --dry-run` give only
**(149.785,5.50), (149.835,6.45)** in U770.13. The In4 **8V0_PA** track
blocks five of nine grid points; existing drills preclude four. The nine in
`docs/DESIGN_NOTES.md:1614-22` are not on this board. No automatic post-fix left.
At 2 m/s and 25 C the corrected model with 1.4 W predicts **99.6 C lead, 164.4 C
junction**, versus 85 and 150 absolute (PMA3-83MP+ p2). These temperatures are
warnings, not measurements. See G3 for nominal and loaded sensitivity.

Move that trunk; reserve Mini-Circuits' layout pattern **before** the general
route and explicitly count it at release. Require a measured lead-temperature
limit with margin, a fan-failure trip and either spreading/heatsinking or a verified
power derating. Do not equate the nearest thermistor, fan tach or air speed to
ground-lead temperature. Confirm gain, stability and C5 again after the ground change.

**M1 — major, verified open check, not a demonstrated wrong rotation.**
`mfg/make_release.py:107-122,162-177`, C42394535. `work/release.log` has an
explicit FAIL for **both** antenna jacks. In this offline clone the corresponding
`FOOTPRINT_CHECK.txt:62` is a fetch error, not an authoritative no-drawing response.
The latter would be treated differently by the script. This is not evidence that
the author's online run failed. Verify direction, datum, body interference, bottom
ground solder and panel breakaway with assembly engineering. Hand-solder after
panel removal if necessary (remove from both assembly lists, not from the bare
board). Do not enter a guessed correction merely to pass.

**I1 — major, verified.** `gen/blocks2.py:466-505`, `docs/OPTICS_IO.md:23-31`,
`docs/BRINGUP.md:151`. R1003 is as real as R1007 at DC. With U1000.8 near 1.2 V, the
feedback weights the buffer by 3300/3500, not 3300/3400 after settling. Even granting
-1/+2 V at the buffer, thresholds center at **-0.874/+1.954** at the pin, about
**-1.75/+3.91** at the 50 ohm jack, before tolerances and code/rail limits. No software
inverse can recover missing endpoints. Input and threshold can differ by over 3 V,
vs +/-1.5 V recommended (TLV3801 p5); feedback and clamps then affect the result.
Publish a legal amplitude/duration/threshold matrix and calibrate after settling;
if full span is essential, resize the divider and protect/attenuate both modes.

**I2 — major, verified.** `gen/blocks2.py:105-108`, `docs/BRINGUP.md:148`: U670.4,
SN74LVC1G17-Q1, R670=33 ohm to J670. **1.8 V in 50 ohm requires 36 mA**. At
3 V the recommended maximum source current is 24 mA (pp5-6 operating conditions/VOH),
not the p4 absolute continuous 50 mA. A 20 ohm driver model yields only 1.60 V,
32 mA. A short gives a linear estimate of 62 mA, 0.128 W in a 62.5 mW R while high;
the output characteristic, not 33 ohm alone, will limit it. No direct external ESD
protection. Specify high-Z with suitable source termination or a real 50 ohm driver;
for lower output a 91-100 ohm R bounds 3.35/(R+50) below 24 mA but must itself be
rerated for a sustained short. Test the level into the intended reference receiver.

**I3 — major, likely operational issue, not an absolute-maximum claim.**
`gen/blocks2.py:82-84,147-159`, `R1220/1221`, Y610.1. The actual SX3V sheet p3 rows
9-14 specifies 0.3-3.0 V, center 1.65 V, APR >=50 ppm. U630 defaults to U620,
whose reset is **zero**, not midscale (DAC8551 p17 sec 7.3.2). Full scale can also
exceed 3 V. 100 ohm followed by 20k telemetry attenuates only 0.5%; do not rely on
a nominal 25 MHz RX reference at boot. Use an independent initialization clock,
write center first, clamp the DAC span to e.g. 0.33-2.95 V **at the pin**, test
both endpoints, reacquisition and the analog alternative. If a valid power-on
reference is essential, change the reset bias. U638 closing resets the integrator
towards Q_AMPN (~2.4 V), not 1.65 V.

**L1 — major, verified scope error, not evidence of an unstable board.**
`sim/loop_tolerance.py:2-14,47`, `docs/DESIGN_NOTES.md:2355-2365`: MAX2871 p3 RF
Outputs gives **100 MHz/V typical** with no 40/80 guaranteed endpoints. The tested
N=232 is just 5.8 GHz/25 MHz. See A6 for the independently computed lower margins;
include actual CP/R/reference/band presets and RSET in the sweep and qualify by
lock and phase-noise measurement. Do not change the C0G grade on this evidence.

**L2 — major, verified interface mismatch.** `README.md` "Locking to the carrier",
`sim/lock/carrier_loop.py:53-78,118-128,223-269`, `gen/blocks2.py:147-156`.
Even **alone** U620 on 3V3_A needs 24 falling edges with 50 ns minimum
period and 100 ns from last fall to next select fall (DAC8551 pp7,18-19,
t1,t9). Just 23 periods plus t9 exceed 1 us. U400.21 also drives U750/820.17,
which shift with LE low even during someone else's frame. PE43711 p10
Tables 6-7 specify **10 MHz** max, not 20 or 30. A normal 50% clock,
select then first fall half a cycle later, gives **2.45 us** between
updates before allowance for skew and scheduling. No evidence that
overclocking the shift registers with irrelevant bits is qualified.
U910 uses the VADJ-side clock directly, not another free clock.

Park U1202 on address 5 and budget the *actual* compute/queue/transfer
time, including bus service gaps. Even one other address then back costs
at least 2 x 27 bits / 400 kHz = 135 us plus overhead (TCA9555 pp7-8),
about 0.4 cycle at loop crossover. Suppress unrelated traffic in tracking
or separate the buses. In `updates.log` keeping a two-update delay and
changing TU from 1 to 3/4 us gives ~60/54/50 degrees at 3.04 kHz. Five
test offsets at each rate still acquire in 0.72-1.18 ms **in that model**.
This suggests a firmware fix, not loss of lock by necessity. Not evidence
for the stated 0.02 degree rms: it retains ideal analog updates, normalized
continuous-valued samples and a known idle, with altered averaging/watch
times. Test large jumps and small-code updates into the actual RC; the
DAC's ~10 us settling spec (p5) is not an extra fixed 10 us delay.

**R1 — major, likely.** `gen/blocks2.py` tx and rx, R775/U780/R801,
`docs/DESIGN_NOTES.md:1770-1805`. These two 1k resistors and the switch
are **inside** both external filters. At 5.8 GHz my terminated network
calculation gives about 79-82 dB isolation, not 100; at 5.2 GHz ~70.
Method, reference planes and sensitivity in B3. First experiment:
leave **R801** out on one board, keep it on the other, and compare with
TX and RX jacks independently terminated. Provide access to remove it
after self-test. If needed remove the pickup too or add a second isolated,
terminated switch at RX, checking residual pad coupling, gain and match.
An external calibrated, padded loop replaces internal test in the first
option. This does not eliminate radiated or rail coupling.

**R2 — major, likely.** `PLAN.md:349`, `README.md` Range and Connectors,
`gen/blocks2.py` adc, `docs/readme_figures.py:589-664,705-714`.
A -75 dBm carrier has only 13 dB over the project's own -88 dBm
noise, not 30 or 34. Even allowing that level to mean *idle*, a 0.98
step gives only ~2.2 sigma to the nearest boundary before bandwidth
correction. And U910 **D6A-D13A**, not twelve or fourteen bits, reach
J101. At that level the calculated aligned ADC amplitude is ~0.58
exported code (B2/C2), with zero RX attenuation. Gain control cannot
recover SNR, and the 31.75 dB DSA alone cannot hold a 60 dB input
range within 1 dB. Separate the carrier-detect, lock, decode and
specified-error ranges. For that much span add appropriate gain ranges
and overload protection; consider a narrower filtered tracking path.
Measure error and phase vs level and temperature before making a
sensitivity claim. Do not extrapolate the continuous ADC in the loop sim.

**V2 — major, verified repro defect, not six miswired signals.**
`tools/fastpath_timing.py:25-36` filters by the names in
`gateware/fastpath/fastpath.v:6-14`. `gen/fmc_pins.py` now emits
`in0_p,in1_p,out0..3`, not `det_a_p,det_b_p,trig0..3`. Only **17/23**
needed single/positive ports survive on **each** of five sites
(`sites.log`). Trigger and detector timing cannot then be asserted
to use those pins or standards. The IW/QW-to-TX path's own pins do
survive. This is not evidence the earlier November placement was
wrong. Patch 04 restores 23/23, checks the six ball assignments in
the review harness and fails a deliberately incomplete case. Still
need actual re-placement, endpoint counts, slack and new timing, not
just a file named `delays.txt`.

**S1 — major, verified.** `docs/SYNCHRONIZATION.md` secs 2,5-6,
`docs/EXPERIMENT_SETUP.md` secs 4-5. With directional delays a,b and
clock offset e, observed intervals are a+e and b-e. Their half-sum
changes by **delta/2**, not delta, for delta added to just a. Half-
difference changes by the same amount; opposite changes can cancel
in the sum. Use the full sum for a round-trip monitor, calibrate both
directions and budget residual asymmetry explicitly. A direct far-end
short with a PA or mast supply connected is not a cable-delay standard.
The pick-off is neither directional nor a calibrated reflectometer.
Disconnect both ends, verify no DC, use a calibrated VNA/TDR or a
matched through loop, then measure station delay in its actual configuration.

**I4 — major, likely if scanned without dwell.** `gen/blocks2.py:662-688`,
U1220.2/3, C1243. ADS7953 p46 sec 9.1.1 recommends <=50 ohm for shorted
MXO/AINP. These sources are **1-10k or more**. Not just the SAR's 15 pF:
the **470 pF after the mux** also remembers the last voltage. A full-scale
step into 10 nF shares about 485/(10000+485) = **4.63%**, ~189 codes.
At 10k, 10.485 nF, x ln(189/0.5) gives 623 us to half an LSB,
~1.04 ms including 6.65k at ILM, even with ideal switches
(`interfaces-fixed.log`). This is an order-of-magnitude screen; internal
switch sequencing, continuous loading and ADC pin leakage are not included.
A 16-clock frame at 10 MHz is 1.6 us. Multiplexing and acquisition start
on different edges (p28); a command for N returns data at N+2 (p33).
Use manual selection, a settled acquisition interval (try >=2 ms and
verify with alternating extremes), check returned channel tags and reject
stale data. Buffer MXO for accurate rapid scans. Never rely on this stream
for overcurrent protection or an unconditional fan interlock.

**I5 — minor, likely margin problem, not proven logic failure.**
`gen/blocks2.py:640-654`, U500/520.25 through R1212/13, D1212/13 to
U1210.4; each line also goes to U1201.5 or .7. MAX2871 p4 guarantees
VCC-0.4 at **0.3 mA**, not the calculated 1.2 mA (C125098, 2 V example,
0.1 V sink). Even at 2.85 V this load wants 0.75 mA. The TCA6408A
p5 needs up to 2.345 V. It might work, but the guarantee is gone.
For bring-up disable LED_EN while reading lock; separate with a buffer
or increase resistance for <=0.3 mA including leakage and minimum Vf
(12k even ignoring Vf). Check timing/level on the long LD routes in A4.

**V3 — minor, verified simulation defect.** `sim/aslaid/extract.py:234-266`,
`hardware/CostasLink-FMC.kicad_pcb:229320-59`. On F, RFA_N_RX ends at
(122.8,51.3), 0.20 mm from the **end**, but 0.1414 from the **centerline**
of the 0.30 diagonal into L502.2. With a 0.10 incoming track that is
0.0586 mm overlap depth. The old split test uses 0.05 mm, the end-end
test strictly less than 0.199. Hence **-300 dB** at 5.8 GHz in a fresh
section calculation, not a physical open (`join-before.log`). Patch 05
applies the sum-of-radii test at the projected point too: -0.25 dB,
other three legs -0.21 to -0.27 (`join-after.log`). This is a topology
repair, not field accuracy. Require connected graphs and finite through
gain on all four sections in addition to pair length. `cascade.py`'s
main chains do not contain either LO; its pass/fail cannot catch this.

**V1 — minor, verified.** `tools/launch_check.py:84-100` uses x and 68.5-y,
not x-25 and 93.5-y on the page-fitted PCB (`hardware/CostasLink-FMC.kicad_pcb:68`).
The plotted outline really is 0..168, 0..68.5. The standalone run gives 103
false alarms and an apparent pass for two voids sampled **off the board**.
`final_checks.py:64-75` moves back to the generator frame first, so this does
not invalidate that run. Patch 03 reuses the CPL transform. Require positive
evidence of the expected center flash/taper as well as the absence of pour.

## 4. Questions A1-G4

### A. Changes near release

**A1. Conditional on a carrier survey; no site has a demonstrated fit.**
`gen/floorplan.py:18-45,749-753`, `docs/BRINGUP.md` sec 2, `FMC_FACTS` secs
4-6, `CARRIER_PIN_MAPS` and `TO_FETCH` 1,7,13. The outline is 168 x 68.5,
not the standard's narrowed 61 mm front: up to 3.75 mm extra each side there,
plus the 91.5 mm overhang. Measured in the F frame of 5.3, H1..4 at
(10.9,65.75), (10.9,2.75), (65.5,63.25), (65.5,6.70) agree with the
standard positions. H5/6 (164.5,13/55.5), H7 (104.5,50.5). Each 2.7 plated,
4.6 land, GND. Four 10 mm standoffs **plus three independently shimmed supports
down to a common base** are a credible static fixture. Not self-supporting: even
10 N at the nose makes 1.03 N m about the x=65.5 row. Restrain coax, support
before torque, check plug clearance and bow with screws just touching; do not
use the connector as a spring. A 5 mm AF hex has 2.89 mm corner radius. A 6 mm
washer overhangs the 2.75 mm rear margin by 0.25 mm; use smaller heads there.

| Site | Fit decision beyond the shared hole pattern |
|---|---|
| ZCU102 J5 HPC0 | Verify the power switch, inductor, supply plug and buttons by both connector ends. A raised spacer changes stack and standoff height and electrical delay. |
| ZCU102 J4 HPC1 | Verify buttons and space to J5. Even if pitch is 70, two cards leave **1.5 mm nominal**, not wrench, cable or fan space. Do not infer a fit from FMCOMMS5. |
| ZC706 J37 HPC | LPC rows mate. Check facing connector hardware, neighboring heat sinks, over-edge route and rear supports before mating. |
| ZC706 J5 LPC | Same template; check its own board-edge connectors and below-card component/lead clearance, not J37's. |
| ZedBoard LPC | Same 10 mm assumption, single site. Verify board revision, headers and the plane for the three posts. |

The 10 mm stack assumes at most 4.7 mm on each facing surface, leaving only
0.6 mm at both maxima. Check **protruding through leads and solder**, especially
the six vertical jacks centered x=38,54,70 over the carrier; the large vertical
barrels are on F and exceed a rack-card height allowance. The 3D bodies are
not all maker models. No measured population heights, lead trims, site keep-outs
or applicable carrier solids to prove a 3D fit; make a 1:1 two-face overlay,
including the 9.52 mm nose projection, and dry-fit before power.

**A2. Not the rectangular input range claimed.** `gen/blocks2.py:465-545`,
`gen/sheet_inputs.py`, `DESIGN_NOTES` 8; all seven and J650 have the same
network (`corners.log`, I1). AO3400A from AOS, C20917 p2: <=48 mOhm at
2.5 V gate in its test. Grounded source; default TCA9555 input pull-up once D
is up. At +5 V **delivered**, 100.3 mA, 0.251 W per Vishay RCS0805 0.4 W
part, ~0.48 mW FET, ~2.50 V tap. At -2 V ~40 mW each. Check derating and
adjacent heating (eight continuous +5 V loads add **4 W** locally); a stiff
6.3 V already gives 0.40 W each. A 50 ohm generator's open-circuit setting
is not its delivered voltage. The FET is not assured on **during** reset:
even 100 uA into 630 pF needs ~16 us to 2.5 V, and the p6 leakage row
of TCA9555 is a maximum, not a minimum charging current. No input until
rails and terminations have been verified. In linked mode the gates see
3.3 minus foot common mode, ~2.1 V at 1.2 V CM, **below** the 2.5 V
RDS(on) test; verify differential loading/common-mode tracking. Reset link
pull 4.7k x 100 uA = 0.47 V at grounded feet vs 0.65 V threshold minimum.

FET off: 49.8 or 99.8 ns nominal with 0 or 50 ohm source into the 1 nF
foot (3.20 or 1.59 MHz); the **load** is high-pass, not the signal.
A long +5 V step rises towards +5 at the comparator, not +2.5. The ground
FET body diode conducts on negative baselines. X7R bias, FET Coss and the
layout affect both limits. Nexperia BAV99,215 C2500 1=A, 3=middle, 2=K
is the right direction; clamps are **one Vf beyond** the supplies, not at
them; no assurance they beat the internal diodes to VCC+0.3 or VEE-0.3
(TLV3801 p5 sec 6.1, +/-10 mA, pp14-15). CM min can be -0.939 before
drop, so -1.0 is already out. For a +5 V sustained source with the foot
open, even **granting** a 2.8 V clamp, (5-2.8)/124.9 = 17.6 mA available;
unpowered, a 5 V charged 50 ohm line initially into the on termination has
1.25 V Thevenin at the tap, ~119 ohm including R1002, ~8 mA available at
0.3 V, changing with reflections; off termination and sustained drive can
be much worse. A stiff +5 V, termination on, supplies ~20 mA into that
dead-domain clamp network. These are **total available** currents, not
assumptions of equal sharing. Don't drive a dead input. ESD and detector
maxima not qualified; use external attenuation/protection, including for REF.

For the rising edge U1000.8 falls, so positive feedback is correctly
signed. With the 100 nF fixed for a fast edge, external hysteresis is
250/350/450 mV x 100/(3300+100) = **7.35/10.29/13.24 mV** at the pin.
After ~9.7 us the upstream 100 ohm counts too: **14.3/20.0/25.7 mV**.
Add ~2 mV internal typical (TLV3801 p7); double for the terminated jack.
The 10k/15k into 100 nF takes 0.6 **ms**; wait several ms after writing.
LSB at the jack ~1.38 mV settled, not the accuracy. Use actual LVDS loads
in calibration, especially on unmated J4 pairs. CMP_EN (R281/282) ~1.53
at minimum VADJ including 500k, enough for U250/U300/U340 when settled;
not a sequencer. Mask before VADJ falls and until both rails and codes settle.
Detector captures and worst repetition rate are explicitly outstanding.

**A3. Matched only, no fault survivability.** `gen/blocks2.py:548-590`,
`gen/sheet_outputs.py`, `DESIGN_NOTES` 9, LMG1025-Q1 pp4-5. From 52 mV
loss at 100 mA use ~0.52 ohm high; source ~2.52 ohm with R1102 etc.
Launch ~4.74 V, 94.8 mA, 18 mW in the 100 mW C22977, ~0.45 W in a
50 ohm terminator held high (use rated loads). Gamma-source -0.904:
open first arrival ~9.48 V, second ~0.91 V without losses, then more
echoes at twice cable flight. Short: initially ~190 mA at far end,
successive same-sign returns; naive DC ~1.98 A, ~7.8 W resistor and
~2 W driver if the source holds up. **Not** continuous ratings: the LDO
limits, local caps discharge first, UVLO can cycle and affect all six.
No amount of FPGA reset makes a short safe. Fixed high-Z receiver: 47-50
ohm back-termination instead, re-rate R for faults. Into matched cable
the quoted 3 V requires <4 dB loss at relevant frequencies; 4 ns implies
order 90 MHz bandwidth, not guaranteed by a 50 ohm label. Test the actual
20 m, receiver and pulse width, not just a step at the driver.

No specified maximum repetition/duty pair. At 50% use the sheet's **typical**
40 mA no-load at 30 MHz, scaled by rate, plus I^2*0.52*D: **69 mW**
per driver at 10 MHz and **202 mW** at 30 MHz, not a proven upper bound.
All high is ~5 mW each but 569 mA from O. Do not treat 1.25 ns into
220 pF as a permissible sustained rate. O's 1 A nominal and the local
1 u + 100 n per channel are adequate on average in these matched examples;
one 10 ns pulse takes ~0.95 nC, ~0.86 mV from ideal local C. Verify common
droop, TX_INH and U1160 headroom at simultaneous transitions. No jack TVS;
HBM/CDM are handling qualifications. A charged cable or grounded hot pin
can inject either polarity; do not hot-patch. Fit an appropriate low-C
protector or external protected buffer and a current/energy limit for field use.

**A4.** `work/repairs.py`, `repairs.log` parse all 164 ops as data; the
25,25 page translation is removed. No `DIFF`: 242 new segments, 46 new
vias, 51 deleted segments and four deleted vias, six width changes. Also
`work/thin.log`, `drc.log`, `pairs.log`. No free signal-track ends in
the inspected repair nets. Details against `tools/hand_repair.py` and
`DESIGN_NOTES` 19.9:

| Group | On final copper |
|---|---|
| 1 | U790_TADJ 4.33 mm total, one via to R791, low-level bias. |
| 2 | CLKIN1_P 3.86 mm/1 via, CLK_SEL_B 5.80/1, VAC_REF 18.6/3 incl. branches; re-probe bypass noise with both clocks. |
| 3 | U651 ground and feed relocated, C1203.2 has its own via; 5V0_A link 0.30. EXP_RST_N 61.85/8; LD_TX and LD_RX 120/9 and 112/4; all static/slow. IN4 gaps 0.472 to reset and 0.280 to mast, IN4_D shift present. |
| 4 | C1000.2 now bridged to C1002.2, not a via in either. MOSI **281 mm total tree**, 22 vias. SCLK and CS integrity and settling matter more than serial bit rate. |
| 5 | 0.20 x 0.20 inner-end fanouts on F: ~0.49 mOhm each; even all 239 mA of the comparators there would lose 0.12 mV. |
| 6 | ADC_D4/5/7 and SIG_BAR3 spurs absent. |
| 7 | IN0_IN, IN1_IN, REFIN_TAP ground center distances 0.806, 0.559, 0.658 mm at repaired vias. |
| 8 | Both negative-rail feeders, positive 0.8 mm feeder and 0.38 mm VADJ diagonal present. No gross thin join; see G1. |

MAST_RX_EN as a whole is **179.0 mm/10 vias** vs ~174 mm added,
~1.3 ns flight. Even all 0.1 mm on 15.2 um copper is only ~2 ohm,
~70 uV at 33 uA. No DC or functional enable timing problem found.
There **is** proximity to TXI1 on B: min 0.132 mm, ~5.4 mm of enable
within 0.25 of either leg (pair gate measures a different 2.9 mm
pair-average). Avoid switching during measurements. The 100k pull-down
buys only ~12 uA to reach 1.2 V in reset; test interference high-Z,
consider an RC close to U1351.1 if needed.

**A5.** Separate island IDs help; not enough (P8/G1). `zone_piece`
collapses arbitrary sheet resistance, can skip part of a traverse when
one end hits, and a barrel costs 1 mOhm **per layer change**, i.e. 7
top-to-bottom vs ~1.95 from rho*1.6 mm/(pi*0.25 mm*18 um). Dijkstra
also ignores parallel conductors. No general upper or lower bound.
VADJ's top entry U1150.5 is **DIR**, not VCCA. `pair_check.py`:
27/27 pairs, 88 return tests; one printed TXI_JN allowance. IN0_JACK
actual 1.562 mm to ground is only ~11 ps at 7.1 ps/mm versus ~650 ps
driver edge; no basis here to undo the pulse allowance. The comment
about a neighboring 3.8 V switch node is stale: nearest buck SW track
>111 mm away (`repairs.log`). Do not infer RF launch quality from this.

**A6.** MAX2871 pp3,12,15-16, R2/R4 fields. `Icp=1.63*(1+code)/5100`
gives 2.557 mA at code 7. `fpfd=fref*(1+DBR)/(R*(1+RDIV2))`; at unity
and direct feedback N=232 at 5.8/25, **580** at 5.8/10. With
`Y=s*C511+s*C512/(1+s*R504*C512)`, `Zt=1/(Y*(1+s*R505*C513)+s*C513)`,
open loop `Icp*Kv(Hz/V)*Zt/(N*s)`. Both filters asserted 390 p,
6.8 n, 160 p, 820, 2k. `work/corners.py` sweeps all 64 independent
1/5/5/1/1/1% signs including RSET and solves unity directly.

| PFD/RF MHz, CP | Kv MHz/V | crossover kHz | minimum PM | maximum closed-loop peak |
|---|---:|---:|---:|---:|
| 25/5800,7 | 40 | 56.8-59.3 | 46.78 | 3.34 dB |
| same | 60 | 79.4-82.8 | 48.04 | 2.79 |
| same | 80 | 101-105 | 46.60 | 2.58 |
| same | 100 | 121-127 | 44.15 | 2.67 |
| 25/4900,7 | 100 | 139-145 | 41.65 | 3.02 |
| 10/5800,7 | 40 | 28.7-30.2 | 36.28 | 5.30 |
| 20/5800,7 | 40 | 47.5-49.7 | 44.89 | 3.74 |
| 25/4900,5 | 100 | 110-115 | 45.59 | 2.57 |

47 degrees is reasonable **for that linear case**; not a worst-case
qualification. `loop.log` reproduces the small incremental effect of
the C tolerance, +0.62 dB worst spur transfer change. Band-dependent
Kv, CP accuracy, leakage, discrete update delay and VCO tuning range
are not bounded by this sweep. L1: measure, store per-mode presets and
verify calibration/lock detect and phase noise, including external 10 MHz.

**A7.** `budget.log` reproduces 893/1072 mA without fan and 973/1172
with; 974 at connector includes the upstream part. These are scenarios.
`sim/budget_max.py:19-34` applies 94/77 to **60**, not 77, mA per LN,
giving 73, not 94. It also scales MAX2871 122 by 200/165 (+ pending),
CDCLVD 60 by 58/40, assumes +10% for U850, +25% by default. The PA's
175 mA is a +25 C operating-current row, not maximum current under
compression/mismatch. No defensible guaranteed maximum; use a load
envelope. From `corners.log`, replace 12.5 mA pending at 5.52; at
11.4 V bus add to `(0.820-0.0125+Iout)*5.52/(.88*11.4)`
the other buck `1.301*3.79/(.88*11.4)` and 0.276 A PA/fan/control:

| Six matched outputs | O amperes | 12 V typical / stressed A | 11.4 V stressed A |
|---|---:|---:|---:|
| 10 MHz 50% | .364 | 1.158 / 1.356 | 1.412 |
| 30 MHz 50% | .524 | 1.242 / 1.440 | 1.500 |
| static high | .569 | 1.265 / 1.463 | 1.525 |

Add ~35 mA input if all three LN at 94 instead, plus unbudgeted
output DC loads on the FDAs, RF drive effects, cable loss/inrush and
efficiency uncertainty. Two 0.5 A mast loads add **1 A directly at
J350/D350**, not U350. A 3 A bench supply is not clearance for 3 A
continuous through a hot SS34 (C8678, MDD 3 A, 0.55 V at 3 A per cache:
~1.4 W at 2.5 A if 0.55 V, check mounting derating). Nor does U350
limit the total through that diode. Fuse/rate the common input.

All five sites: only **1 A at 12 V, 10 W dissipated per module** is
supported by the local VITA summary (Table 12/rule 5.93). The design
notes' direct 12 V input argument is not a board-specific remaining
budget. No trustworthy extra amperes established at J4/J5, J37/J5 or
ZedBoard; verify per-site protection, shared input connector, wiring,
adapter and other loads with each exact revision. Do not count a shared
regulator's rating per slot. External power relieves carrier current,
**not heat**. `BRINGUP.md:117-119` counts the fan twice.

### B. Concept and numbers

**B1. Plausible first response on the faster carrier, not a settled-answer
bound.** `work/lengths.log` re-runs `tools/fastpath_lengths.py`, 6.1/7.1
ps/mm outside/inside, 10 ps/via. RX 8+712+10+49+120 = 899 ps, TX
slowest whole pair 920 to divider plus 5 = 925 ps. **1.824 ns**,
not all the copper in the system. This combines different nets' maxima,
averages the two TX polarities, and groups the FDA summing-node run
with, rather than adding it to, the demodulator run (~9 ps more).
For these estimates that is close enough to 1.83. RF lines already
count in the RF terms. `work/link.py` differentiates phase in the
complex cascade: 0.865 + 1.029 ns at 5.8, 0.837 + 0.990 at 5.2.
These omit the active mixers' internal baseband delays; I use the
rev-A-informed 1.3 + 0.9 ns *instead*, not on top. A frequency
derivative over 50 MHz steps is not an edge measurement.

| Additional term, ns | Basis |
|---|---|
| 1.0 | threshold at ~0.3 of an assumed 3-4 ns edge; most vulnerable assumption |
| 0.225 | TLV3801 p8 switching table, 50 mV each side, **typical**; no such guarantee at the bottom of the link budget |
| 0.3 | TX step to modulator estimate, not 5% settling (E2) |
| 0.57-1.14 | two carrier traversals of assumed 40-80 mm each; allow extra for connector transitions not in this length |
| 2.52-3.08 | ZCU102 cross-bank 4.2-4.6 slow x rev A 0.60-0.67 ratio, `FASTPATH_TIMING.md`, **not** guaranteed family scaling |

Total **8.64-9.77 ns** before explicit settle logic. Using 4.6 instead
at 80 mm gives 11.29, still without added decision qualification or a
slow edge. At the same fixed 6.69 ns, ZC706 6.3-6.8 slow and ZedBoard
8.2-8.8 slow give ~13-13.5 and ~15-15.5 respectively. `LATENCY_ESTIMATE`
has a stale filter-bank term, and rev A's extra 3-6 ns if repeated
could consume all the margin to PLAN 10's 15 ns. Fastest first transition,
last false transition and error-qualified latency are different. Time
the *same message* from defined 50% envelopes with both cables de-embedded;
report latency quantiles and wrong pulses including those before final settle.

For challenge out, use 3.42 to J101, carrier as above, 2.4-2.81 FPGA,
up to ~0.67 OUT0-3 copper, AXC1T45 0.5-4 (1.8 to 3.3, -40..85 C,
p9), LMG typical 2.6 rising (100 pF, p5): ~10-15 ns with that
copper, not a demonstrated 12 ns ceiling. For IN0/1 answer: ~0.5
electronics + ~0.32 copper to J101 + carrier + 2.28-2.88 FPGA +
0.925+0.3+0.9 = ~5.8-6.7, before settle. Don't use OUT5 or IN3 as
the protocol maximum. **Single change:** for this FMC, keep the fast
ZCU102 and shorten the card by moving the slow connector field off
the two runs; 48 mm twice saves ~0.65 ns (consistent with the old
copper delta), more reliable than chasing picoseconds between adjacent
banks. If free to change host architecture, co-locating the logic with
the radio would also avoid both carrier traversals. V2 applies to
trigger/detector timing; L2 is a different, *tracking* deadline.

**B2. Range arithmetic works given the premises.** At 1 km,
`20 log10(4 pi d f/c)` = 107.72 dB; +20 + 48 - 107.72 = -39.72
dBm peak. `-174+10 log10(200e6)+3` = -87.99, so **48.27**, not
45 dB, before other losses. `ROOF_AND_LAB` sec 4 rounds to -42,
which would give 46 dB. Explicitly allocate the 3.27 dB difference
and avoid counting losses twice if NF and power are jack-referred.
Using 45 and reserve 6, `d_km=10^((45+boost-cable-6-required)/20)`:

| Both ends | 3x3 / 5x5 km with 30/34 | Same with 31.84/35.96 |
|---|---:|---:|
| 0.7 dB loss, also ideal +20 mast | 2.60 / 1.64 | 2.10 / 1.31 |
| 14 dB | 0.56 / 0.35 | 0.46 / 0.28 |
| 9.6 dB | 0.93 / 0.59 | 0.76 / 0.47 |
| +27 mast as budgeted | 5.82 / 3.67 | 4.71 / 2.93 |
| +30 mast as budgeted | 8.22 / 5.19 | 6.65 / 4.14 |

Right column is a **sensitivity**, not a replacement range promise.
Use the plotting code's real-axis noise convention. In step units
idle A=1/0.98, peak `p=hypot(A+n,n)` = 2.255 or 3.623 (n=1,2).
Nearest decision distance is 0.5. At 30/34 dB peak over real arm
noise that is 7.01/6.92 sigma. Four independent tails sampled
at 400 MS/s would give ~6.7/13.2 raw errors/hour. For a continuous
stationary Gaussian arm with only 390 and 283 MHz poles, ENBW =
`pi*f1*f2/(2*(f1+f2))` = 257.6 MHz, rms frequency
`sqrt(f1*f2)` = 332.2 MHz. Four idle-boundary outgoing crossings
give `4*3600*f_rms*exp(-z^2/2)` per hour by Rice's formula, ~99/194
at those z. One per hour takes z=7.64, i.e. `20 log10(2*p*z)` =
30.74/34.86 dB plus 1.10 dB to refer back to 200 MHz (`link.log`,
`levels.log`). This is **not** the accepted-event rate: window
dwell, hysteresis, blanking, symbol distribution, phase error, noise
correlation, filter shape and a possible 3 dB real/complex convention
all matter. Specify them. Record live time in idle, not only symbol
count; zero false events in three hours just reaches a 95% Poisson
upper bound near one per hour.

**Important normalization:** those ranges assume +20 at the corner
of **each** grid. At fixed TX trim and DSA set for +20 on 5x5,
3x3 peaks **4.12 dB lower**; multiply 3x3 ranges by ~0.62 unless
re-levelled. The plotted demo's -50 dBm and 38 dB are *idle*,
not the far-link *peak* conditions. Neither 3 dB cascaded NF across
gain settings nor unchanged performance with filters, real dishes
and a mast unit has been demonstrated. See R2.

**B3. An intentional leakage path dominates the first estimate.**
`work/switch.py` joins the extracted three arms at U780.2/.6/.4
using the maker's 3 V, 25 C RFC_J1/J2 files. Port order inferred
from their complementary through paths and SKY13370 pp2-5 (confirm
fixture reference planes). For incident vector a0 and arm reflections
G, outgoing waves are `(I-SG)^-1 S a0`. Compare differential
voltage at U850 for TX into 50 vs an incident RX jack wave giving
the same result, normalizing by the loaded TX jack wave. This is
input-referred coupled signal, **not** radiated S21. At 5.8:

| Quantity | dB |
|---|---:|
| matched pick-off, injection independently | -24.32, -23.76 |
| switch RFC to off RF2, measured file | -24.04 (isolation floor per p3 table 18 through 5.85 GHz; not specified there above it) |
| combined with re-reflections, 0.03 pF across each 1k, project detector model | -81.74 off, -49.47 on |
| alternate detector 110 ohm parallel 0.05 pF | -79.08 off, -49.48 on |
| same, 0 to 0.06 pF resistor sensitivity | -85.83 to -70.65 off |

The simple matched sum (~-72) is not a valid guarantee either. With
+20 at TX, -81.74 gives **-61.74 dBm** RX equivalent. Another
10.37 dB from the two poles at 500 MHz leaves ~16 dB above the -88
criterion, even before air, shields, other modules or supplies.
Even idle at +9 is concerning. On-state test at full output would
be about -29.5 at RX; start much lower. The RX DSA attenuates both
the wanted and unwanted signals. 500 MHz aliases to 20 at 80 MS/s
and other offsets can alias to DC. A missing FFT line at one spacing
does not demonstrate isolation. With shielded loads, sweep both
frequencies, power, PA enable and detector/injection states, use a
calibrated substitute RF input to refer the measurement and include
TX muted. Repeat with R801 out (R1) and with the external filters.

**B4. Correct the bench instructions before handing them out.** Keep
the attenuated two-card test, staged optics enable, independent
verifier links, delay and level calibration and survey. Replace
`EXPERIMENT_SETUP`'s two posts with H5-7, "PPS IN is 10 kohm"
with **IN2 defaults to 50 ohm**, and "keep the module's band
filter in" with **fit an external filter** and measure its delay.
`SYNCHRONIZATION` sec 5's REF IN is DC coupled to the tap, not AC
coupled. A 3.3 V open-circuit/50 ohm source gives 1.65 V at the
matched jack, ~0.82 V at the pin. Never assume a high-Z PPS load.
REF OUT is TX reference only (I2); Y690 remains independent even
with GPS selected. Reconfigure PLL divisors for 10 MHz. Keep an
independent boot timebase and mark all clock switches/unlocked
intervals invalid. No proof of inter-station 100-200 ps: 21 ps
bins on a different FPGA are not timing accuracy here, nor is
0.15 ns of level-dependent walk a fixed constant. Characterize
drift, calibrate unequal/coax/filter paths per frequency and
temperature, add systematic errors as bounds not in quadrature.
Log round trips and independent coarse time, reject inconsistent
rounds (S1).

Keep HV inhibited and disconnected until power cycling, FPGA
configuration, loss-of-lock, open load and reset have been tested
into dummy loads; TX_ENABLE also arms the triggers. Use a separate
physical inhibit. Use rated pads and DC blocks on **both** RF ports
before test gear; e.g. +20 to -40 needs 60 dB total at the victim,
not the analyser's 30 dB suggestion. Start with PA and mast off,
no hot connections; bond grounds first. A +16 absolute limit is not
a safe stimulus. Before outdoor use require site approval for band,
EIRP, RF exposure, ingress/condensation, thermal shutdown, cable
entry bonding and surge protection. Even +20 +24 = +44 dBm EIRP
before losses is not automatic permission to radiate.

### C. Circuit against the device specifications

**C1. RF and LO.** See 5.1-2 for the actual bias pins, grounds and
signs. I used `gen/blocks2.py:32-75,186-323,722-750`, verified against
`pins.log`, `interfaces-fixed.log`, `levels.log`. The networks are
recognizable; the power, phase, temperature and level guarantees are
much weaker than their nominal settings.

* MAX2871 pp2-5,11,13,16,18: 5-6 GHz is **fundamental**, not a
  divided output. 6.000 has no allowance for positive reference error
  or a tracking excursion. Both use A, B tied up; keep B disabled.
  CE and RFOUT_EN are already high; defaults cannot be assumed. Program
  twice, R5 down to R0, observing the >=20 ms initialization interval and
  clean-start sequence. Use LD with actual lock criteria, not just light
  or elapsed time (I5). No register-6 MUX readback connection. A6/C3
  cover the loops and reference inputs.
* 27 nH pull-ups, 1.5 pF blocks, no crossovers. `interfaces.py` drives
  extracted legs by opposite equal 50 ohm sources. At 5.8, termination
  **between** the mixer pins of 50/100 ohm gives RX loss 0.64/0.23 dB,
  TX 0.81/0.27; residual phase separation error 10.1/5.7 and 2.3/1.7
  degrees respectively after V3. Not a coupled-line or mixer impedance
  solve. Both makers characterize near 0 dBm LO, common target -6..+6
  (ADL5380 p3, ADL5375 p6). Two equal -3 dBm legs give 0 dBm total
  available, a credible start. But the MAX +5 dBm number is **one**
  output at **3 GHz** in a particular termination (p5 n4); twice that
  power could exceed the target, and is not promised at 5.8. Step the
  setting into representative differential loads; measure gain, spurs,
  LO leakage and both arms vs frequency. Don't assign 0.2 degrees from
  length alone. The committed `chains.json` is not this re-extraction.
* RX: C1350 into the shunt-matched first LN, **then** U820, then second
  LN, R835 pick-off, T850 and C850/851 into U850. No protection of the
  first LN by U820. ADL5380 pp3-5: with ADJ open at 5800, 5.8 dB
  **voltage** conversion, 8.2 dBm input P1dB, 15.5 dB NF, 7.5 dB input
  RL; +15 RF and +13 LO are stress limits. At zero DSA the linear
  extrapolation to P1dB is already **-27.4 dBm at J1350**, ignoring
  earlier limits. At -15 this model would give +20.6 dBm internally;
  do not count on compression to protect the next part. Start padded,
  apply attenuation before raising power, and verify blocker handling.
* TX: rerunning `sim/tx_drive.py` (`drive.log`) gives 112-122 mV per
  step HP and 136-154 HR. That divider omits the **four 909 ohm trim
  feeds**. `work/levels.py` uses the same two IBIS families at all three
  corners, **68** ohm physical elements, 174/124, 41 uA sourced by
  each U740 pin and stiff DAC outputs. Result **103-113 and 125-142 mV**;
  worst leg ~5.1/7.1 mA. Differential I trim for the pilot is about
  1.35-1.47/1.63-1.87 V; mean trim 1 V puts idle CM near 0.50/0.55.
  Trim sensitivity ~0.078 V/V, **95 uV** per pin per 5 V/4096 DAC
  step, not 46 uV at that span. Don't run all trims to 5 V: one HR
  case already reaches 0.997 V before tolerance (ADL5375-05 pp5-7:
  0..1 on each operating BB pin, 0..2 stress). Verify DAC loading
  and the 16 individual contributions before calibrating bias, leak
  and image. No FPGA maker specifies this parallel load as LVDS.
* Scaling -1.36 dBm at 1 Vpp differential by the modeled vector peak
  relative to 0.5 V gives -8.0..-5.2 for 3x3 and -3.9..-1.1 for 5x5,
  vs typical modulator P1dB +4.9. With nominal 34.03 gain, +20 needs
  ~6-9 or 10-13 dB DSA, respectively. Not a calibrated output. PMA3
  LN pin-8 39 nH feed and 18 nH input shunt follow the maker topology;
  see 5.1/F3 for the real parts. At 5 GHz, +5 V, LN P1dB ~+17.2;
  driver should be well below this for +20 after the PA. MP p2
  +25.1 P1dB at **5**, not a minimum at 5.8. PA bias with 115 uA
  sink gives `8/4.48 - 115u*(3480||1000)` = 1.696 V;
  33 nH feed, C774 fitted, C775 out. Check no-RF dissipation
  **and** current, stability and spectrum with load and mismatch (T1).
* PE43711 pp1,3,8-10: P/S high, parallel pins low, maximum attenuation
  at start, 8 bits **LSB first** with spare bit clear, **strobe low**
  during shift, then pulse strobe without clocks. LE is transparent.
  31.75 dB range, 0.25 codes but only **1 dB monotonicity through
  6 GHz**; +23 dBm CW limit is at the DSA. Calibrate both.
  U780 complementary selects, reset 00 not a defined off state (B3).
* AD8317 p4 5.8 GHz: 499 ohm TADJ appropriate; slope ~-22 mV/dB,
  fit intercept ~16 dBm, typical +/-1 dB interval -54..-4 dBm.
  R790/840 51 in parallel with **110 || 0.05 pF** gives ~34.7-j2.2
  ignoring blocks, **not 48.9** (`log_detector` comment). A +20
  jack and -24 tap approach the upper end before switch/mismatch;
  a -75 input plus 35.6 less even 24 places the RX detector below
  that interval. Calibrate against injected power, not gain alone.
* Both antenna feeds have a 100 pF DC break to the radio; jack side
  6.8 nH -> 100 pF shunt -> 1 uH -> 1 uF and 10k bleed. Ideal
  reactances 248 and 0.27 ohm at 5.8 are **not** actual impedances
  above self resonance. Bleed tau ~10 ms unloaded; allow for cable
  and mast capacitance. At 15 V, 22.5 mW in each bleed. Short or
  grounded hot pin with mast on: local C alone stores 112.5 uJ at
  15 V before current limit, inductive rebound and retry. With mast
  off the line still leads to eFuse OUT and through the RF block
  **for an edge**: 5 V into 100 pF is 1.25 nJ, not zero or an ESD
  qualification. P6, avoid DC conflicts, external DC blocks and surge
  protection; a TX RF short or open is a separate unqualified VSWR fault.

**C2. Baseband, digitization and LVDS.** `gen/blocks2.py:324-461`,
`corners.log`, `levels.log`, 5.2. 402/200 is 2.01 **differential**,
not 2 V on one leg per volt HI-LO as a reading of `INTERFACES.md:65`
might suggest. From the internal source with 25+22 per leg, gain
1.628, single-ended 0.814. From the sheet's loaded 450 ohm
measurement use another 500/450. Nominal CM at summing inputs
3.26 V, inside the THS4541 p6 range up to Vs-1.3 at 5 V. Output
CM 2.40, realistic 2.34-2.46 before FDA error. R864/874 with
C863/873 1.59 kHz; 22 ohm isolation **outside** feedback on both
legs, ADC and integrator upstream. ~7.41 mA per ADC divider leg
at rest; feedback supplies some of that. Include the residual FDA
current and the DC load on U850, not just quiescent data. Asymmetric
third I comparator and varying wiring C need real step/stability data.

TLV3801 pp5,7: keep both inputs in 1.5..C and within 1.5 of each
other. E.g. for a 2.34..2.46 midpoint and C=3.25 the smaller
one-sided allowance is ~0.79 V before errors. At -30 input the
linear output estimate is already +/-1.06 V **per leg**. Reduce gain.
All nine 1k/1u threshold filters are **at the pins**, tau 1 ms;
after a full change allow ~9 tau for half-code settling at 12 bits
before calibration. +/-10 uA through 1k is +/-10 mV; add up to
5 mV offset and typical 2 mV hysteresis, not 1.22 mV accuracy.
At -75 the **whole** aligned signal is ~6 mV on one leg (R2).
Measure every threshold with RF idle present, separately on both
edges. WSON LVDS 250..450 mV, CM 1.125..1.375 on C, 0.92..1.29
on P fit HP 0.3..1.425 and HR 0.3..1.5, 100..600 mV with the
specified terminations. No load until configured is **not** that test.

U910 input divider 124/324=0.3827 gives CM 0.919, about 77 ohm
per leg. The 1.5 pF across each ADC has an external-only pole
~693 MHz; sampling C, kickback and aliased broadband noise must
be measured. This is **not** a 40 MHz anti-alias filter. The
1 V internal reference gives 2 Vpp differential, 7.8125 mV per
exported code; 81 mV peak at -50 is only ~10 codes. Nominal 1.8 V
CMOS into C691, C692 AC ground, 0.9 bias fits AD9251 pp6,25;
check first edge, duty, ringing and jitter. 80 MS/s is already
the p7 maximum; +50 ppm is 80.004, no formal margin. Buy headroom
if that matters. Nine clocks pipeline plus capture, not the fast
decision path. PDWN/OEB strapped low; POR does not interleave.
Select both channels (0x05), program 0x14 mux bit 5 and actual
output mode/format, apply 0xFF bit 0; pp30-33 show 1.8/3.3 CMOS
settings, **not a characterized 2.5 setting**. Confirm with ADI
and test at 2.5; DRVDD range alone is insufficient evidence.
Use writes or make FPGA SDIO high-Z on reads (direct MOSI).
Prove phase with alternating channel patterns and delay sweeps,
then Q=A, I=-B about calibrated zero; map D4..11 to silicon
**D6..13**. Neither the slow-bus XDC nor fastpath results close
the 6.25 ns DDR capture across banks (D1).

**C3. References and carrier clock.** TC32H4 Y600 on TX by
default; SX3V Y610 on RX, never selected away there. Verify the
actual TCXO's enable and levels (5.1). R611/661 33 ohm and
C514/534 100 nF to internally biased MAX inputs; require 0.7..VCC
Vpp **at the pins**, 10..210 MHz. External 10 is at the lower edge.
Check oscillator fanout including U660 and both Schmitt loads and
allowable amplitude at independent supply extremes. REF IN +7..+13
dBm sine in 50 gives 0.708..1.413 V peak at jack, 0.354..0.706 at
the pin: reasonable at calibrated zero. At 10 MHz low amplitude,
22 mV/ns slope, even 5 mV moves crossing ~225 ps. Select termination
and program threshold first. AC **termination** doesn't block DC (A2).
U651 terminates the LVDS pair. REF OUT does not safely drive the stated
load (I2); with a charged line or grounded center treat it as an
unprotected logic output. Don't daisy-chain before qualifying it.

U620 reference R620/C621 100 us; one ideal LSB ~50 uV. Output
through U630 and R631/C611 ~1 us before tuning dynamics, plus a
20k DC telemetry load. For equal 10k/100n arms and ideal U635,
`VC_ANA=VMID+(Q_AMPN-Q_AMPP)/(s*1 ms)` relative to initialized
state, -1 V/s per +1 mV Q, reset switch across C636. Correct the
sign for the *measured* VCXO slope and mixer convention. +/-50 ppm
APR would be +/-290 kHz at 5.8, not guaranteed acquisition at
arbitrary larger offsets. I3/L2: initialize, limit, test integrator
wind-up and measure close-in noise with actual bus traffic.

U640 selects buffered TX low, buffered VCXO high (4.7k/10k nominal
2.245 V versus 0.7 VCC). `sim/clk_edge_result.json`'s powered,
routed IBIS cases include 0.97-0.98 V/ns slow vs 0.75 differential,
not 1.5 full CMOS (CDCLVD1204 p5); only one input moves. ~1.06 Vpp
fits differential swing at nominal bias. Qualify with TI whether the
differential slew row applies to this single-ended circuit; instantaneous
pair CM can dip to 1.1-1.06/4=0.835 vs 1.0 minimum if interpreted
instantaneously. Check bias ripple with both sources. P1 applies
regardless. Stop downstream state machines across changes; neither
source select is a demonstrated glitchless clock switch.

**C4. Power conversion.** Physical pins and states in 5.1; actual
loaded losses in G1. 9.09k RT both TPS62933F -> 2.1 MHz nominal
(p7), independent, not synchronized. At 12 V, 4.7 uH,
`Vo*(1-Vo/12)/(L*f)` gives 0.302/0.263 App. At A7 stressed
0.808+0.569 and 1.301 A average, peaks ~1.53/1.43, or 1.57/1.47
at -20% L. Below FNR4020S4R7MT's lower 2 A catalogue figure;
**not** rated to the switch's 4.2-5.8 A peak current limit (pp6-7).
Check startup and saturation under overload. Harmonics, beats and
the much weaker actual PSRR case: G2.

| Actual branch | Margin/noise screen, not guaranteed integrated board noise |
|---|---|
| U210 PA, 144-175 mA | At a valid 12 V ample room for 8.2+1 including losses; 450 mV max dropout at 1 A. TPS7A47 p6 4-5 uVrms examples are at other voltage and C; measure at U770. |
| U220/230, 245/194 mA typical | Nominal ~0.54 V headroom less bead/track; low buck, high target ~0.23 **before** losses. TPS7A94 pp6-7 150 typical, 240 mV max dropout at 1 A, not a proportional-load bound. |
| U240, ~45 mA placeholder, 65 screen | Nominal ~0.42 V; 0.105 worst starting headroom can disappear (P4/G1). Validate alarm and output under DSA changes, trims and ADC load. |
| U1160, 0.36-0.57 A examples | At low buck/high target, subtract ~0.04 copper plus 0.085 bead: ~0.10 remains. Need full switching test, not the 0 mA report. |
| U250 ~230 mA | L to P has ample room. All five A94: 0.46 uVrms example at 1.2 V/1 A/4.7u NR is not a limit on these rails. |
| U260/270 ~172 mA each, U280/290 53/10, U300 180-239 | TPS7A20 DBV pp6-7: 145 mV at 300 mA, **300 mV for accuracy**; G1 shows where that fails. 7-10 uVrms examples, 10 Hz-100 kHz, not the switching band. Check each PLL with both RF and logic loads, actual LD/LED and REF OUT currents. |
| U310 ~106 mA | Same family 205 mV dropout at 300 mA, >1.5 V available even at low L; extra heat not extra rejection guaranteed. |
| U340, 84 mA estimate | 1 uF flying, 4.7 uF reservoir, 1.202-1.238 V feedback, see 5.1. LM27761 p5 typical 2 ohm at 5.5, 30 mV dropout at -5/100 mA. Even 5 ohm at 100 mA costs 0.5 of ~0.93 V available, promising, not the spec at 3.5. Verify cold start, light-load bursts and negative ripple. |

Use effective minimum ceramic capacitances (DC, tolerance, ageing,
temperature), actual ESR and loop stability, not printed sums. Check
UV/OV and source priority P6, SPI release P2 and retained-code/backfeed
P1/P3/P5. U200/350 limits 1.249/2.507 A nominal, not input fuses
protecting everything. `FLT_N` observes the **three** fan/mast faults,
not U200/350 (`corners.log`); do not rely on the old four-way comment.
Fan starts by pull-up if D is present; a hung controller **after** a
GPIO0 low write can leave it off. Tach is not read by hardware. Keep
fan forced on and implement independent shutdown before high duty.

**C5. Interfaces (not the RF gate called C5).** `gen/blocks.py:27-51,240-286`,
`blocks2.py:594-712`, `interfaces-fixed.log`. U101 256-byte M24C02-W
on AUX before the buffer; E2 low, E1=GA0, E0=GA1 via 100, WC low.
Address 0x50 **if both zero**; verify slot/mux, write, poll, read
back, then protect. Header, board and all four multirecord sums pass
independently. VADJ record 1.71..2.62 permits only the 1.8 choice of
the ZCU102; it does not qualify intermediate host voltages. 12 V
record 1 A must actually be enforced (P7). Empty FRU: avoid unsafe
power states even when programming. Use the correct serial/date per unit.

U1205 on AUX, EN from D through 1k/100k, high-Z bus when off, 10k
READY to AUX **not read**. U1200/1 have both VCCs on D behind it
(stale docstring); addresses 0x20/21, U1202 010 at 0x22. No collision
on the module. 4.7k supports ~75 pF for passive 300 ns 30-70%
rise; measure capacitance, VOL and buffer-assisted rise **both** sides,
verify upstream pulls, bus selection and stuck-bus recovery. Start
at 100 kHz. Avoid long clock stretches (TCA4307 p6 timer 25-65 ms).
Preload safe **output latches before direction**; preserve the termination
bits when writing CS address. Set U1200.2/.3 complementary before RF;
do not make LD or FLT outputs. U1202 power-up inputs are not proof
that the FETs are already fully on (A2).

SN74AXC8T245 p20 Table 7-1 confirms DIR1/2 high/low **both groups**
A to B; U405/407 low return B to A and U1100..1150 high A to B.
Supplies and DIR references valid at either intended VADJ. Static
pull-downs (~288k typical) are weak. CS_ADC_N pulled up 10k, TX_ENABLE
2.2k down, translated CS_STB/TX_EN/LOOP_HOLD_M 10k down. Drive
FPGA strobe low before enabling: a driven high or configuration pull
on **H26** at OE release can override R403, address default 7.
Verify configuration pulls on each carrier, power sequencing and
partial power-down, including O and the direct ADC SDIO/SCLK bypass.

Decoder 0/1 PLL RX/TX, 2/3 DSA RX/TX (U403 inverts), 4 DAC chain,
5 VCXO, 6 fast ADC via U407, 7 telemetry. Strobe low while changing
address, respect each clock edge and leave idle gaps. U930 -> 931 ->
932 use **72 clocks**, farthest word first; wait >=250 us after valid
power, set gains/divider explicitly, keep SDO enabled, not ALARM.
DAC60508 pp24-28,33 supports tri-state when deselected; U1220 also
releases after a complete 16-clock frame. No simultaneous readback.
At 10 MHz allow for SDO release and translator delay. U910 SDIO is
not on MISO. L2: the slow address change is real; there is no general
1 MHz control loop over all of these devices.

**C6. Equation/witness audit.** `nets.py` uses the schematic *and*
physical assignment including the arrays. `corners.py`, `interfaces.py`,
`trim.py`, `levels.py`, `switch.py` assert the terminals before using
values. See A2/3/6/7, B2/3, C1-4, P2/4/6 and 5.4. Additional results:

* VMID `3.3*10/13.74=2.402`, input (3.74k || 10k) x 100n =
  272 us, output 22 x 1u = 22 us. VREF_VC nominal pole 1.59 kHz.
  External threshold divider `0.6*DAC + 0.4*N2V5`, not a bipolar DAC.
* U1220.20 down to .5 = TEL0..15. Gains and raw RC in us:
  0 half/50; 1,2 unity/10; 3 10/61 and 83.6; 4 third/66.7;
  5 half/50; 6,7 third/66.7; 8 quarter/75; 9..12 unity/100 plus
  source impedance (nominal 0.486, 0.242, 1.210, 1.210 V/A);
  13..15 `Rntc/(10k+Rntc)` of TEL_REF, half/50 at 25 C.
  Use ratiometric conversion for thermistors, measure reference for
  absolute rails. At 15 V channel 3 nominal 2.459 can exceed low
  reference. During startup R1226/27 can feed a dead ADC: at 12 V
  ~0.20 mA available at a 0.3 V clamp. Not proof of compliance with
  VA+0.3 (p10), though below 10 mA. Scope and sequence; P5/I4.
* Seven LEDs 1k/2 V example ~1.2 mA each (I5). LED_EN controls
  **six**, not D1214, whose cathode goes directly to P7. Worst extra
  ~8 mA nominal total across several supplies; don't double count.
  D350 anode jack, D351 cathode JACK_IN, D1400 cathode fan, BAV99
  directions A2. No intentional direct short between unequal DC
  rails found. Clamps, FETs and power-off conduction are separate.
* `PART_QUESTIONS_2` secs 1-5: agree on allowed bank/termination
  combinations but not a guarantee of parallel-driver behavior; agree
  with the -05 operating window vs AM distinction, WSON split supply
  and pad, and need for SPI output mux. PDWN/OEB capabilities are
  **not** wired controls, and a powered-down ADC isn't the same as
  AVDD-only. DAC chain and zero code correct, default gain not the
  required span, alarm margin unresolved. `PART_WITNESSES` final
  rows: PE weights, '138 aliases and unused QPL9547 discrepancy
  do not block this population. TCXO enable remains conditional.
  Two matching transcriptions do not close cross-rail, loading,
  default-code, timing or AM-vs-operating questions. This is a
  check of the circuit equations named here, not every historical
  intermediate in the research notes.

### D. FMC and connector acceptance

**D1.** `work/sites.py` -> `sites.log`, `pins.log`, 5.2-3. All
160 positions agree with the reconstructed LPC table: 62 ground
including presence, 2 VADJ, 2 12P0V, 4 unloaded 3P3V, D32 AUX.
TDI-TDO loop intact; PG_C2M, VREF, unused transceivers and JTAG
controls open. CLK1_N held down, not a differential output.
Positive/single-port XDC lines and N comments were matched to both
balls, LVDS versus LVDS_25, LVCMOS18 versus 25 and RX termination.

| Site | VADJ / bank type | Window + data / answer banks | DCO bank | XDC / physical user signals |
|---|---|---|---|---|
| ZCU102 J5 HPC0 | 1.8 HP | 66 / 67 | 67 | 46 / 71 |
| ZCU102 J4 HPC1 | 1.8 HP | 65 / 65,66,67 | 67 | 41 / 63 |
| ZC706 J37 HPC | 2.5 HR | 11 / 13 | 13 | 46 / 71 |
| ZC706 J5 LPC | 2.5 HR | 10 / 12 | 12 | 46 / 71 |
| ZedBoard LPC | 2.5 HR | 34 / 35 | 35 | 46 / 71 |

J4 loses LA30-33 (IN4-6, OUT4-5), not the 60 essential LA
signals; keep the two card-only triggers safe even if unmated.
At ZCU rev >=1.0 **Y8/Y7** for J4 LA18 per UG1182 Table 3-50,
not Vivado's rev-D AB9/AC9. `sites.py` has 62 guide agreements on
64 mapped J4 halves; that reconciliation uses `CARRIER_PIN_MAPS.md`
and the guide table, not a new schematic read. ZC706 matches both
Vivado maps. ZedBoard uses the project's reconciled table; no second
Vivado source here. Set J18/check actual rails on older hosts;
**not 1.8** on ZedBoard for this XDC/termination. J5 and J4 share
resources; pin maps do not qualify two modules simultaneously. V2.

**D2.** J101 face, peg asymmetry and coordinates in 5.3. Samtec
ASP-134604-01, not its mate. 0.89 round B paste on 0.64 land is
intentional (~1.93 times area), neighboring paste edges 0.38 apart.
0.152 stencil implies ~0.0946 mm3 theoretical paste per contact;
0.12 gives 0.0747, **21% less** before transfer, not equivalent.
Get a 0.15 local step or qualified process for this ball connector
and the fine QFNs, nitrogen, full seating and second-side retention;
inspect paste deposits, X-ray and test daisy continuity. Geometry
corresponds to the Samtec dimensions in `FMC_FACTS` sec 5. Original
Samtec manufacturing sheet and actual fab stencil not independently
available for verification.

**D3.** 5.3, M1, F2. 1.73 nominal slot against 1.60 +/-10% permits
**0.03 interference**; a 1.70 maximum gives only 0.03 clearance
before clip tolerance, copper/finish definition, paste, burrs and
bow. Qualify thickness **over actual lands**, also minimum for a
solderable bottom gap. 0.76 round center over 1.50 nominal gives
0.37 lateral margin, 4.25-3.81=0.44 length allowance, shell lands
both faces; no rail or tab on the nose. Agree solder sequence and
paste/fixture with assembler or hand-fit after depanelization, gauge
first article and inspect both ground feet per face and pin fillet.

**D4.** `interfaces-fixed.log`: 13 vertical centers, min 16 mm
both row and column, isolated J1020/30 23 mm; closest screw H7 to
J1140 **12.26**. Example 5/16 inch hex corner radius 4.58, so
clearance radius to the next nut ~11.42, to a 3 mm screw ~9.26.
A centered 16 mm OD socket works in that planar screen. Not proof
of a torque wrench swing, boot, solder or rear holder clearance.
Use slim heads, mate inside first, hold bodies and strain relieve.
Check the **6.08 mm y separation** between J1400 and J670 and 8.17
between fan header and DC jack with the keyed fan plug/backshell,
not just header outlines. J350 center-positive, check the actual
2.0 part, slot width and insertion direction before production.
Shorts at the DC jack are **upstream** of U350; require a fused,
current-limited source. H5-7 take cable loads, not the jack pins.

## 5. Four mandatory audits

### 5.1 IC power and bias by physical pin

**How to read the tables.** Each reference in a grouped row has *all* the numbered pins shown,
in the installed package. Nets in parallel lists correspond in order. G = board GND, 0 V
nominal; EP numbers include the board's pad convention. Page numbers after the part refer
to its pin table/outline and operating or electrical characteristics (ROC/EC); AM means
absolute limit, **not** an operating target. `OK` means the *on-state DC screen* fits the
given row. `Cond` requires a stated mode, reference or further evidence; `risk` is not
signed off. Internal-only nodes are checked by the prescribed connection where a vendor
gives no independent voltage. No assumption that an unpowered part operates at zero.

| Rail key used below | Voltage at source when on; distribution and qualification |
|---|---|
| AUX, V | J101 3P3VAUX 3.135-3.465; VADJ 1.710-1.890 or 2.375-2.625. These are the design's +/-5% assumptions; check site and load, especially U910. |
| F, J, B | 12P0V 11.40-12.60; JACK_IN = J350 positive minus D350 (model 9.45-15, wrong 20 V plug ~19.45-20). 12V_BUS ~11.3-12.6 FMC; model 9.4-15 with jack, only above UV and below OV; use regulated 12 V, not all of that range. |
| H, L | 5V5_SW 5.309-5.737, 3V8_SW 3.653-3.936 screening including FB sensitivity. `*_IN_*` after MPZ1608S601ATA00 and copper, not new ideal sources. Bead catalogue 0.15 ohm: subtract e.g. 36 mV at 240 mA, 85 mV at 570 mA plus copper (G1). |
| R, T, O, A5 | 5V0_RX, 5V0_TX, 5V0_OUT 4.879-5.082; 5V0_A 4.997-5.205 **conditional** on regulation/accuracy, see P4. |
| P, M | 2V5 2.424-2.527; N2V5 -2.564 to -2.439 (resistor/reference corners). Span 4.863-5.091 before drop. |
| D, A, C, X, Y | 3V3_D, 3V3_A, 3V3_CMP, 3V3_PLL_RX, 3V3_PLL_TX respectively: 3.2505-3.3495 each, independent, if DBV VIN >=3.60 and 1-300 mA; the project's 3.23-3.37 is looser. |
| E, PA | 1V8_ADC 1.760-1.840; 8V0_PA 7.80-8.20 when enabled. |

There are **eight**, not seven, rows in `gen/build_model.py:20-36`. Here is the state key
for **every** table entry. A dash means absent, `on` applies the range above. A switch
being enabled is not evidence its output is at 12 V. J and F are distinct even on a
common bus. The wrong-plug state is with a powered carrier; I would test it electronically,
not on a carrier. These are conditional analyses, not a claim to have run transient simulations.

| State | AUX / V | F / J -> B | H,L; R,T,O,A5; D,A,X,Y,E | P,M,C | Exceptions/risks |
|---|---|---|---|---|---|
| ZCU102 normal | on / 1.8 | F / - -> F | on | on | P2/P4/P5/P7, E rail and V drops |
| ZC706 or ZedBoard | on / 2.5 | F / - -> F | on | on | same; bank must actually match XDC |
| ZCU102 blank FRU | on / - | F / - -> F | on | - | P1/P3; U910 AVDD without DRVDD, U1220 without REF; no operation assumed |
| auxiliary alone | on / - | - / - -> - | - | - | U101 and U1205 only, EN pulled down, TCA bus isolated |
| jack, carrier off/absent | - / - | - / J -> J | on | - | P1/P3, U1205 EN/high bus with AUX absent, U200.6 driven with .5 off |
| both sources | on / 1.8 | F / J -> priority | on | on | P6; do not assume which rail carries load without measuring |
| wrong plug | on / 1.8 | F / ~20 -> F | on | on | U350 OV; U1301/1351 still live, must stay off |
| model rising | on / 1.8 | F / - -> F | H,L and 3.3/E on; R,T,A5 not yet up | modeled on | **O omitted from off list**; also analyze O lag, 2V5 lag, PG release and reverse ramp |

PA is software-enabled only after B and D; both mast outputs default off and need J;
fan defaults on with D and B. Without V, AXC ports isolate but clocks and analog
paths are not all isolated. U1100 etc are **not** gated by U400. A configured FPGA
left high or re-powering the module while V remains on can drive U1101 etc .1
directly at 3.3 V before O (LMG1025 p4 AM VDD+0.3); .6 comes from T through
10k and six weak pull-ups to O; even with valid final rails, do not assume ramp
tracking. Force FPGA outputs low before power, add hardware enable/isolation on
the O domain for arbitrary order. Likewise RESET, PG, UVLO, logic validity and
analog clamp conduction between the snapshots are not tested by a state table.

**Power generation.**

| IC, maker pages | Supply/bias pin numbers and names | Requirement | Actual nets/ranges | Verdict |
|---|---|---|---|---|
| U200 TPS259470A pp5-6,8-11 | 5 IN, 6 OUT, 8 GND; 1 EN/UVLO, 2 OVLO, 9 ILM | IN 2.7-23; OUT <=min(23,IN+20); 1/2 trip 1.183-1.223; ILM 549-6650 ohm | F -> B, G; UV_20, JACK_GOOD, ILM_20 2.67k | Cond P6, reverse B with F off within OUT rating |
| U350 same | 5 IN, 6 OUT, 8 GND; 1,2,3 AUXOFF,9 | same; AUXOFF <=5 | J -> B, G; UV_35, OV_JACK, JACK_GOOD, ILM_35 1.33k | Cond P6 |
| U1301, U1351 same | 5 IN,6 OUT,8 GND; 1 EN/UVLO,2 OVLO,9 ILM | same; EN <=5 | J -> MTX_FEED/MRX_FEED 0 or ~J less path, G; MAST_TX/RX_EN 0/D, G, ILM_MTX/MRX 6.65k | Risk P6; 0 on OVLO is active-enable use, outside 0.5-1.5 leakage spec |
| U1400 same | 5 IN,6 OUT,8 GND; 1,2,9 | same | B -> FAN_12V ~B or off, G; FAN_EN 0/D, G, ILM_FAN 9.09k | **Fail** ILM P6 |
| all five above | 7 DVDT,10 ITIMER | cap rating >=IN+5, >=4 resp.; timer internally ~2.3-2.72 | DVDT_20/35/MTX/MRX/FAN 10n, ITIMER same suffix 2n2; both 50 V | OK connection |
| U320, U330 TPS62933F pp3,5-7,16 | 3 VIN,4 GND,5 SW,6 BST,8 FB; 1 RT,2 EN,7 SS | VIN 3.8-30, output 0.8-22, SW DC <=30, BST-SW <=5.5; FB 0.784-0.816 | B,G,SW_5V5/3V8 -> L320/330 -> H/L; BST_5V5/3V8 internal recharge via 100n to SW, FB_5V5/3V8; 9.09k, B divider ~1.2-1.93, 10n | OK topology; switch spikes unmeasured, H risk P4 |
| U210 TPS7A4700 pp3-6 | 15,16 IN; 1,20 OUT; 3 SENSE; 7,21 GND/EP; 14 NR; 13 EN | 3-35, ANY-OUT 1.4-20.5, VIN >= target+1 for accuracy; NR tracks output | 12V_PA ~B-FB21 loss -> PA, sense PA, G; PA_NR ~PA 1u; PA_EN 0/D | OK conditional; 5 6P4V1 and 11 0P2V grounded, 4,6,8,9,10,12 weights open; 1.4+6.4+0.2=8 |
| U220 TPS7A9401 pp3-7,34-37 | 1,2 IN; 9,10 OUT; 8 SNS; 6,11 GND/EP; 7 NR/SS; 5 FB_PG; 3 EN_UV; 4 PG | VIN 1.7-5.7; OUT 0.4..VIN-VDO, SNS=OUT; NR 150 uA, FB 0.19-0.21 trip; EN >=1.25, PG open drain | 5V5_IN_RX H -> R, G; NR_5V0_RX ~R, FB_5V0_RX ~0.211, EN_5V0_RX ~VIN, RAILS_PG 0/D | Risk P2/P4 |
| U230 same | 1,2 IN; 9,10 OUT; 8 SNS; 6,11 G; 7 NR/SS,5 FB_PG,3 EN_UV,4 PG | same | 5V5_IN_TX H -> T, G; NR/FB/EN_5V0_TX ~T/0.211/VIN, RAILS_PG | Risk P2/P4 |
| U240 same | 1,2 IN; 9,10 OUT; 8 SNS; 6,11 G; 7 NR/SS,5 FB_PG,3 EN_UV,4 PG | same | 5V5_IN_A H -> A5, G; NR/FB/EN_5V0_A ~A5/0.211/VIN, RAILS_PG | Risk P2/P4 |
| U250 same | 1,2 IN; 9,10 OUT; 8 SNS; 6,11 G; 7 NR/SS,5 FB_PG,3 EN_UV,4 PG | same | 3V8_IN_2V5 L -> P, G; NR_2V5 ~P, FB_2V5 ~0.211, CMP_EN 0 or 1.53-2.39, RAILS_PG | Risk P2/G1 |
| U1160 same | 1,2 IN; 9,10 OUT; 8 SNS; 6,11 G; 7 NR/SS,5 FB_PG,3 EN_UV,4 PG | same | 5V5_IN_OUT H -> O, G; NR/FB/EN_5V0_OUT ~O/0.211/VIN, RAILS_PG | Risk P2/P4/P7 |
| U260, U270, U280, U290 TPS7A2033P DBV pp4-7 | 1 IN,3 EN,5 OUT,2 GND | 1.6-6, EN >=0.9, OUT 3.3 +/-1.5% if IN >=3.6 | 3V8_IN_PLL_RX/PLL_TX/A/D L both IN and EN -> X/Y/A/D; G | Cond headroom after bead and copper |
| U300 same | 1 IN,3 EN,5 OUT,2 GND | same | 3V8_IN_CMP L, CMP_EN, C, G | Cond P3; no UV qualification of FPGA VCCO |
| U310 TPS7A2018P DBV pp4-7 | 1 IN,3 EN,5 OUT,2 GND | 1.6-6, EN >=0.9, OUT 1.8 +/-40 mV | 3V8_IN_ADC L also EN -> E, G | OK |
| U340 LM27761 pp3-5,12 | 1 VIN,2,9 GND/EP,3 CPOUT,4 VOUT,5 VFB,6 EN,7 C1-,8 C1+ | 2.7-5.5, 0-250 mA, -5..-1.5, feedback magnitude 1.202-1.238, EN >=1.2 | 3V8_IN_NEG L, G, CP_NEG ~-VIN+loss/4u7, M, FB_N2V5 ~-1.22, CMP_EN, CP_C1N/P flying 1u | OK topology, ripple and startup conditional |

**Radio, baseband, clocks.**

| IC, maker pages | Power/bias pins | Requirement | Actual nets/ranges | Verdict |
|---|---|---|---|---|
| U500, U520 MAX2871 pp2-4,11-12,16 | 6 VCC_CP,10 VCC_PLL,16 VCC_RF,17 VCC_VCO,28 VCC_DIG,32 VCC_SD; 8,9,11,18,21,27,31 GND_CP/PLL/RF/VCO/TUNE/DIG/SD,33 EP | all 3-3.6, common ground | X for all six on U500, Y on U520; all G | OK DC; check pad/plane separately |
| both MAX2871 same | 12,13 RFOUTA_P/N,14,15 RFOUTB_P/N; 19 NOISE_FILT,23 BIAS_FILT,24 REG; 22 RSET; 7 CP_OUT,20 TUNE; 29 REF_IN | A via chokes, unused B directly to RF rail; internal nodes each 1u; RSET 2.7-10k; TUNE 0.5..VCC-0.5; REF bias VCC_DIG/2 | RFA_P/N_RX/TX via 27n to X/Y, B tied X/Y; NF/BF/REG_RX/TX C508-510/528-530 1u each, 5.1k; CP/TUNE_RX/TX internal loop; REFIN_RX/TX ~1.65 via AC block | OK connection; actual tune/control range and cold lock not proved |
| U740 ADL5375-05 pp6-8 Table 3 | 18 VPS1,24 VPS2; 2,5,8,11,12,14,17,19,20,23 COMM,25 EP; 21/22 IBBP/N,10/9 QBBP/N; 16 RFOUT,3/4 LOIP/N | 4.75-5.25, G; BB target 0.5, 0-2 AM; internal RF bias, AC couple | T,G; BBIP/N, BBQP/N via LVDS sum and DAC trims; TX_MOD blocked by C745, LO_TX_P/N by C536/535 | OK supply, condition on programmed drive and trims (C1) |
| U750/U820 PE43711 pp3,9,24 | 2 VDD,3 P/S; 4,6-13,15,25 GND | 2.3-5.5; high for serial | Y/A respectively and same rail at 3, G | OK |
| U760/U810/U830 PMA3-83LN+ pp2-3 EC, pin table/fixture | 8 RF-OUT & DC-IN,13 ground | characterized +5 and +6, AM +7 | TX_D_OUT/RX_L_OUT/RX_G_OUT from H via FB1390/1391, R760/810/830, L760/810/830; ~5.23-5.74 allowing 0.15 ohm bead +0.456 ohm choke at 94 mA each | OK DC interpolation, not guaranteed 6 V gain |
| U770 PMA3-83MP+ pp2-3 | 8 RF-OUT & VDD,12 Iadj,13 ground | 7.6-8.4, 1.7 nominal 2 AM; G | TX_P_OUT from PA via R770/L770 ~7.75-8.20; PA_IADJ ~1.65-1.74 at 115 uA, G | OK DC, thermal conditional |
| U780 SKY13370-374LF pp2-3,5 Table 4 | 1 V1,3 V2 **are** control supply; 5,7 GND | high 1.8-5, low 0-0.2, complementary | ST_V1/ST_V2 0/D, G | Cond; both down by 100k at reset = undefined, not damaging. Drive 10 detector or 01 injection before RF |
| U790/U840 AD8317 pp3-4,6 | 7 VPOS,2 COMM/9 EP; 6 TADJ,4 VSET,5 VOUT,3 CLPF; 1 INHI/8 INLO | 3-5.5; 500 ohm at 5.8; measurement feedback; RF internally VPOS-0.6 | A,G; U790/840_TADJ via 499 to G; 4=5 TXDET_V/RXDET_V, CLPF open; both inputs AC blocked | OK, calibrate |
| U850 ADL5380 pp3-4,6 Table 3 | 6/13/24 VCC1/2/3; 1,2,5,8,11,14,17,18,20,23 GND3/1/1/4/4/2/2/3/3/3,25 EP; 19 ADJ,7 ENBL; 9/10 LOIP/N,22/21 RFIP/N,3/4 IHI/LO,16/15 QHI/LO | 4.75-5.25; ADJ open for 5800, low enable; block RF/LO, outputs ~VS-1.2 | R,G; 19 open,7 G; LO_RX_P/N, DEM_RFP/N blocked as in 5.2, DEM_I/Q HI/LO_S ~3.68-3.88 nominal model | OK when on; P3; recheck optimization below 5 GHz |
| U860/U870 THS4541 RUN pp3-4,6-7 | 10 Vs+,5 Vs-,7 Vocm,3 PD | 2.7-5.4; common-mode control roughly >0.94 below/1.15 above headroom at 5 V; PD low <=0.7/high >=1.7 | A5,G; I/Q_VOCM via 1k from VMID 2.34-2.46; I/Q_PD C via 10k | OK on, P3 off |
| U900/901/902/903/904/905/906/907/908 TLV3801 WSON pp3-5,7 | 6,7 VCC; 2 GND,3 VEE,9 thermal pad | 2.7-5.25, VEE=G, pad=VEE | C; G,G,G | OK on, P3 and thresholds |
| U650/1000/1010/1020/1030/1040/1050/1060 same | 6,7 VCC; 2 GND,3 VEE,9 thermal pad | 2.4-5.25 vs G, 2.7-5.25 vs VEE, pad=VEE | P; G,M,M; span 4.86-5.09 | Cond G1/I1, negative pads **not** ground |
| U652/1001/1021/1041/1061 OPA2388 pp5-6 | 8 V+,4 V- | 2.5-5.5 total | P,M | OK on; ramps not simultaneous |
| U635 OPA2388 pp5-6 | 8 V+,4 V- | 2.5-5.5 | A,G | OK; inputs VMID_DIV, INT_SUM/REF |
| U910 AD9251-80 pp4,10-12,23 | 49,50,53,54,59,60,63,64 AVDD; 10,19,28,37 DRVDD; 65 paddle | 1.7-1.9; 1.7-3.6; G | E; V; G | OK normal, V=0 outside operating specs even when AVDD up |
| U910 same | 55 VREF,56 SENSE,57 VCM,58 RBIAS | internal 1.0, G, AVDD/2, 10k 1% | ADC_VREF 1u+100n, G, ADC_VCM ~0.88-0.92/100n, ADC_RBIAS R950=10k | OK; VIN CM independent 0.5-1.3 |
| U930/931/932 DAC60508Z pp5-6,9,23 | 7 VDD,16 VIO,6/17 GND/EP,1 REF | 2.7-5.5,1.7-5.5; internal 2.495-2.505 at 25 C, <=VDD/2 without division | A5,D,G; DAC_REF0/1/2 C932/935/938 150n each | Risk P4; 150n **nominal** only vs recommended minimum, allow tolerance/DC bias |
| Y600 HCI TC32H4 p1 spec/outline | 4 VCC,2 GND,1 E/D or NC | 3.3 option, no limits or E/D truth table supplied | Y,G,Y | Cond: C5119013 -33 grade, verify pin 1 and tolerance with maker; cannot certify |
| Y610 SX3V pp3-4 spec/outline | 4 VDD,2 GND,1 voltage control | 2.97-3.63, G; 0.3-3 | X,G, VCXO_VC 0..~3.33 | Supply OK, control I3 |
| Y690 TXC 7X pp1,3 specs/outline | 4 Vdd,2 GND,1 OE | 1.62-1.98, OE high | E,G,E | Cond on 1.8 V C5203597 ordering code; model in `gen/lib.py:297-311`, not a JSON; 4 V AM there not substantiated |
| U651 SN65LVDT2 DBV p4 Table 5-2/6.3 | 1 VCC,2 GND | 2.4-3.6 | A,G | OK |
| U660 SN74LVC1G3157 pp3,6 | 5 VCC,2 GND | 1.65-5.5 | Y,G | OK supply; U651 high can slightly exceed Y when A>Y, check switching |
| U615/U665/U670 SN74LVC1G17-Q1 pp3,5 | 5 VCC,3 GND | 1.65-5.5 | X/Y/A respectively,G | OK supply; P1/I2 |
| U640 CDCLVD1204 pp3-6 | 5 VCC,1/17 GND/EP; 8 VAC_REF tied to 4 INN1 and 7 INN0 | 2.375-2.625; reference 1.1-1.35 at 100 uA | P,G; VAC_REF 100n, 68.1 to both AC inputs | OK DC on, P1 off |
| U620 DAC8551 pp3-5 | 1 VDD,8 GND,2 VREF,3 VFB,4 VOUT | 2.7-5.5; 0..VDD; sense OUT | A,G,VREF_VC ~A-2.6 mV (R620 100, 125k typ input), VC_DAC 0..VREF | OK DC, I3 |
| U630/U638 TS5A3159A pp3-4 | 5 V+,2 GND | 1.65-5.5 | A,G | OK, switched voltages within rails in normal control |

**Digital, housekeeping, high-current outputs.**

| IC, maker pages | Supply/bias pins | Requirement | Actual nets/ranges | Verdict |
|---|---|---|---|---|
| U101 ST M24C02-W pp2-3,18 Table 5 | 8 VCC,4 VSS | 2.5-5.5 | AUX,G | OK |
| U400 SN74AXC8T245 PW pp3,5,20 | 1 VCCA,23,24 VCCB,12,13 GND | each 0.65-3.6 | V,D,G | OK; DIR1/2 = V/G |
| U401/U795/U1210 SN74LVC1G06 pp3,5 | 5 VCC,3 GND | 1.65-5.5 | D,G | OK; drain pulls V,T and LED nets respectively |
| U402 SN74LVC138A pp4,6 | 16 VCC,8 GND | 1.65-3.6 | D,G | OK |
| U403 SN74LVC2G04 pp3-4 | 5 VCC,2 GND | 1.65-5.5 | D,G | OK |
| U405/U407/U1100/1110/1120/1130/1140/1150 SN74AXC1T45 pp3,5,17 | 1 VCCA,6 VCCB,2 GND | each 0.65-3.6 | V,D,G | OK, DIR5 G first two, V others |
| U1101/1111/1121/1131/1141/1151 LMG1025-Q1 pp3-5 | 3 VDD,2/7 GND/thermal; 4 OUTH/5 OUTL | 4.75-5.25; outputs 0..5.25, AM -0.3..5.75 | O,G; both to OUT0..5_DRV 0..~O | OK DC matched, risk input ramps and unterminated/short A3 |
| U1205 TCA4307 pp3-4 | 8 VCC,4 GND | 2.3-5.5 | AUX,G | OK; EN 0-5.5 allowed |
| U1200/U1201 TCA6408A RGT pp4-5,31 | 15 VCCI,14 VCCP,6/17 GND/EP | both 1.65-5.5 | D,D,G | OK shared rail, not a separate early I2C rail |
| U1202 TCA9555 RTW pp4-5 | 21 VCC,9/25 GND/EP | 1.65-5.5 | D,G | OK |
| U1220 ADS7953 RHB pp8-10,12-13 | 21,32 +VA,28 +VBD,1/22 AGND,27 BDGND,33 EP; 31 REFP,30 REFM,4 AINM | 2.7-5.25; 1.7..VA; G; REF 2-3 (test 2.5 +/-0.1) | A,D,G; TEL_REF P via 10 ohm (~4 mV loss from three 20k NTC legs at 25 C plus ADC), G,G | **Fail ordering guarantee P5**; no valid REF without P |

I found no missing **numbered power pad** in the installed U/Y set. Parts not fully
covered by `gen/parts/*.json` include Y690 (above), the discrete FETs, diodes, T850,
arrays and connectors defined elsewhere; limits for internal/reference nodes and
switch-as-supply pins cannot be inferred from independent VCC fields. `pins.log` has
100 U/Y, 40 types, 1002 connected and 93 open pad numbers. The opens sort as follows:
four AUXOFF, ten U210 NC/unused weights, six A20 NC, three U400 unused B outputs,
six single-gate NC, four MAX SW/MUX, six unused U640 outputs (allowed p11),
U638.3 unused throw, four U740 NC, six LN pins 11/12, two CLPF, two U850 NC/ADJ,
four FDA NC, 27 ADC NC/unused digital outputs, three U932 spare DAC outputs, three
INT and two TCA9555 spare ports (pull-ups, p3). None of these is an unexplained
analog supply or ADC input. U652/U1061 spares are grounded followers; TEL0-15
all have sources. Leave INT masked if not connected. Verify EP soldering separately.

### 5.2 Differential paths by pin function

This is a **sign** audit, not just comparison of `_P` labels. I matched board pads to
`hardware/checks/netlist.net` and read the pin tables against the resulting paths
(`work/placed.py`, `nets.py`, `pins.log`; compare `polarity.log` and `pairs.log`).
Notation `G06/07` = P on G06, N on G07. At **every** TLV3801 here, signal -> 4 IN-,
reference -> 5 IN+, 1 OUT- -> P and 8 OUT+ -> N (TI pp3-4 DSG pin functions).
Consequently P>N means **that leg** exceeds threshold. No inverting translator between
TLV and J101. For a positive differential input, the negative arm **falls**, so the two
lower windows assert on *negative* excursions. Do not feed the nine bits to a monotonic
thermometer decoder as-is. The exact remaining map:

| Path | Physical signal at pin 4; source of pin 5 | TLV, outputs 1/8 to J101 P/N | High means |
|---|---|---|---|
| IW1 | I_OUTN; U930.2 via R900 | U900 G06/07 LA00 | negative I beyond cut 1 |
| IW2 | I_OUTN; U930.3 via R902 | U901 H07/08 LA02 | negative I beyond cut 2 |
| IW3 | I_OUTP; U930.4 via R904 | U902 D08/09 LA01 | positive I beyond cut 3 |
| IW4 | I_OUTP; U930.5 via R906 | U903 G09/10 LA03 | positive I beyond cut 4 |
| QW1 | Q_OUTN; U930.8 via R908 | U904 D11/12 LA05 | negative Q beyond cut 1 |
| QW2 | Q_OUTN; U930.9 via R910 | U905 G12/13 LA08 | negative Q beyond cut 2 |
| QW3 | Q_OUTP; U930.10 via R912 | U906 H13/14 LA07 | positive Q beyond cut 3 |
| QW4 | Q_OUTP; U930.11 via R914 | U907 D14/15 LA09 | positive Q beyond cut 4 |
| SGN_I | I_OUTP; U931.2 via R916 | U908 H10/11 LA04 | positive I if set at midpoint |
| IN0 | J1000; U931.3 -> U1001A | U1000 D20/21 LA17 | jack above trip |
| IN1 | J1010; U931.4 -> U1001B | U1010 C22/23 LA18 | same |
| IN2 | J1020; U931.5 -> U1021A | U1020 H19/20 LA15 | same, 1 PPS |
| IN3 | J1030; U931.8 -> U1021B | U1030 G18/19 LA16 | same |
| IN4 | J1040; U931.9 -> U1041A | U1040 G33/34 LA31 | same; no J4 |
| IN5 | J1050; U931.10 -> U1041B | U1050 H34/35 LA30 | same; no J4 |
| IN6 | J1060; U931.11 -> U1061A | U1060 H37/38 LA32 | same; no J4 |
| REF IN | J650; U932.8 -> U652A | U650 1/8 -> U651 3 A/4 B | U651.5 high for jack above trip |

In the last eight rows, for base `b` equal to jack number, the center goes via Rb
and R(b+2) to .4; divider R(b+4/5) -> follower A (3 to 1) or B (5 to 7) ->
R(b+3), R(b+7) to .5, feedback R(b+8) from .8. The optional differential loads
01, 23, 45 join the *feet*, not the comparator inputs: Q1001/2, Q1021/2,
Q1041/2 source-to-source (AO3400A p1: G1 S2 D3). Still two independent
single-ended comparisons about programmed levels, not a true differential receiver.

| Source / pair | P and N paths, in that order | Verdict / dependency |
|---|---|---|
| TXI0 LA22 | G24/25 -> RN701 3-6 / 4-5 | +I |
| TXI1 LA23 | D23/24 -> RN701 1-8 / 2-7 | +I |
| TXI2 LA24 | H28/29 -> RN700 3-6 / 4-5 | +I |
| TXI3 LA25 | G27/28 -> RN700 1-8 / 2-7 | +I |
| TXQ0 LA26 | D26/27 -> RN721 3-6 / 4-5 | +Q |
| TXQ1 LA27 | C26/27 -> RN721 1-8 / 2-7 | +Q |
| TXQ2 LA28 | H31/32 -> RN720 3-6 / 4-5 | +Q |
| TXQ3 LA29 | G30/31 -> RN720 1-8 / 2-7 | +Q |
| TXI_JP/JN | R708/710 -> BBIP/N -> U740 21/22 IBBP/N, shunts R709/711, trims U932.2/.3 via R712/713 | all four contributions same sign |
| TXQ_JP/JN | R728/730 -> BBQP/N -> U740 10/9 QBBP/N, shunts R729/731, trims U932.4/.5 via R732/733 | same, not chip numerical order |
| RX LO U500 12/13 RFOUTA_P/N | RFA_P/N_RX (L501/502 pullups), C515/516 -> LO_RX_N/P -> U850 10 LOIN / 9 LOIP | **swapped**; both baseband axes rotate by pi, no conjugation |
| TX LO U520 12/13 | RFA_P/N_TX (L521/522), C535/536 -> LO_TX_N/P -> U740 4 LOIN / 3 LOIP | **swapped**; RF carrier phase reversed, same sideband sense |
| RF to demodulator | RX_DEM -> T850.1 unbalanced; .2/.3 balanced through C850/851 -> U850 22 RFIP / 21 RFIN, .4 G | legal; TDK gives relative phase, not an absolute RF time origin |
| I HI/LO | U850 3/4 -> R867/868 -> DEM_IHI/ILO -> R861/860 -> U860 4 IN+ / 6 IN-; 9 OUT+ / 1 OUT- -> R865/866 -> I_OUTP/N | preserved; R862 returns 9 to 6, R863 returns 1 to 4 |
| Q HI/LO | U850 16/15 -> R877/878 -> DEM_QHI/QLO -> R871/870 -> U870 4/6; 9/1 -> R875/876 -> Q_OUTP/N | preserved; feedback R872/873 same as I |
| Q_AMPP/N to ADC | U870 9/1 -> R955/957 -> U910 51 VIN+A / 52 VIN-A; R956/958 to G, C963 across | A = +Q |
| I_AMPP/N to ADC | U860 9/1 -> R951/953 -> U910 61 VIN-B / 62 VIN+B; R952/954 to G, C964 across | B = **-I**; subtract calibrated midpoint before negation |
| ADC clock | Y690.3 -> C691 -> U910.1 CLK+, .2 CLK- via C692 to G | single-ended, positive |
| ADC DCO | U910.24 DCOA -> G02; G03 via R101 1k to G | CLK1 **not** LVDS; sample both edges, confirm phase with known unequal A/B |
| TX/reference selection | U651.5 -> U660.1 B2 when S=1; Y600.3 -> U660.3 B1 when 0; common .4 -> R661/C534 -> U520.29, also U670.2 -> .4 -> R670/J670 | noninverting (SN65LVDT2 pp4,6, 1G3157 p18); switch only with consumers reset |
| CLK0 input | U660.4 -> U665.2/.4 -> R6400/C6400 -> U640.6 INP0 vs .7 VAC_REF | positive when selected low |
| CLK1 input of **buffer** | Y610.3 -> U615.2/.4 -> R6410/C6410 -> U640.3 INP1 vs .4 VAC_REF; Y610.3 separately via R611/C514 -> U500.29 | positive when selected high, unrelated to FMC CLK1 |
| REF_CLK | U640.9 OUTP0 / .10 OUTN0 -> H04/05 | CLK0_M2C straight, CDCLVD1204 p11 Table 7-1 |

References: MAX2871 p11, ADL5375 p8 Table 3, ADL5380 p6 Table 3, THS4541 p3
**RUN**, AD9251 pp11-12 and p8 Fig 3, DAC60508 p5, OPA2388 p5; TDK HHM1907B1
pp2-3 in the rev A sheet (C531388). Use a positive-I step and a known rotating
tone on both boards to resolve the real phase convention. `gateware/fastpath/fastpath.v`
uses I/IB in order, but is a timing example, not proof the final decoder and
interleaver implement these signs.

The array cross-check is **physical**, not numeric equivalence to the catalogue
symbol. On C728752, `mfg/jlc_footprint_cache.json` docType 2 has four straight
zigzags 1-5, 2-6, 3-7, 4-8. DocType 4 has those pads directly opposite one another
in columns, whereas KiCad numbers around the perimeter. E.g. RN701 at y=10.15
has **3 and 6** opposite; the four left pads are alternately P,N,P,N from high y.
Thus the apparent numbering discrepancy in `FOOTPRINT_CHECK.txt` is not itself a
swap; the result assumes **isolated straight-across YC124**, not a bussed array.
No local Yageo circuit drawing: confirm four isolated 68 ohm diagonally
uncoupled *opposite* pairs on a loose part, and test each of the eight weights.
Two separate inversions or a single wrong element can escape a total-gain check.

### 5.3 Connectors from placed pads

`work/placed.json` is the transformed KiCad board, **viewed from F**, not a library
thumbnail. Millimetres, top left origin, x right toward antenna edge, y down
toward RX. For the Fig 5 comparison use the **module mating/back face** looking
at its connector, rear at left, pin-1 edge up (turn the module over about x).
Thus u=x, v=68.5-y+0.25, the last term centering this narrower card in 69 mm.
Equivalently in the through-board F view, pin 1 is at the bottom. These are
explicit viewpoints for the **reconstructed** VITA frame: I had the 2008 Fig 5
dimensions as transcribed in `docs/research/FMC_FACTS.md` sec 4, not an independent
copy of the original figure/caption or the 2019 revision. Do not mirror both axes.

| Item, installed face / KiCad rotation | Measured from copper or drill | Comparison and verdict |
|---|---|---|
| J101 B / 0 | center (8.9,34.25); C,D,G,H x=5.725,6.995,10.805,12.075; y=59.015-1.27(n-1), n=1..40 | u increases A B C D E F G H J K, v increases 01..40; v1=9.735, v40=59.265. **A1 is virtual**, at (3.185,59.015) F, (3.185,9.735) standard; K40 at (14.615,59.265) standard. LPC omits A,B,E,F,J,K. No row/column reversal found. |
| J101 pegs | NPTH 1.27 at (8.9,61.44), (11.95,7.06) | v=7.31,61.69 respectively. The offset peg is toward H40, not H01; independent handedness check. |
| J101 lands | 160 round 0.64 on 1.27; C-H span 6.35; length 49.53; B paste D41 0.890 | matches Samtec ASP-134604-01 dimensions per FMC_FACTS sec 5; C2830435 bottom placement matches 160 numbered pads within 0.03. Stencil thickness **not** in Gerber; D2. |
| J1300, J1350 F / 0 | flange at x=168, y=6 TX,62.5 RX; centers pad 1 x=165.875, 4.25 x 1.50 F; four pad-2 lands at x=165.725, y +/-2.77, 3.95 x 1.50 F and B, start 0.30 in | matches 132322 layout per `gen/launch_geom.py:4-17`, gap 1.27. Tail to left, mouth to right; no signal below. Seating, factory angle and thickness open, D3/E4. |
| J650,670 right-angle F / 0 | (161,20),(161,48.5), pin 1 hole 1.30 in 2.0, G at +/-2.55 each axis, holes 1.60 in 2.2 | BWSMA-KWE-Z001 C496551 rev A drawing p6 and cached library geometry; outward +x, right-angle **not** antenna footprint. 0.9 square leg diagonal 1.27 <1.60 nominal. |
| J1000/1010/1040/1050/1060, J1020/1030 F / 0 | x=38,54,70,86,102 at y=22.5; x=87,110 at y=63.6 | BWSMA-KE-Z001 C496549: center hole 1.5 in 2.6; G at +/-2.54 each axis, holes 1.7 in 2.8. Cached x/y +/-2.55, ~0.014 radial mismatch; square leg must clear <1.20 side even before tolerances. |
| J1100-1150 step 10, F / 0 | x=38,54,70,86,102,118 at y=38.5 | same vertical pattern. For both Bat types catalogue center is **5**, board **1**; the four physical corners are all ground, board **2**. |
| J350 F / 180 | anchor (161.5,34.25); 1 (158.55,36.6) to 12V_JACK; 2 (164.45,36.6) G; 3 (161.5,31.9) open. 1 x 3.5 plated slots, 3 transverse | XKB C381116 CAD center=1, sleeve=2, switched contact=3; spacing 6.00 vs 5.90 centered, transverse offset 4.70. Body opens +x. Meter with plug in; do not infer from barrel shape. |
| J1400 F / 90 | y=42.42; x=158,160.54,163.08,165.62; 1 G, 2 FAN_12V, 3 FAN_TACH, 4 open | header not keyed; CPL origin at centroid. Guard against reversal/one-pin offset. |

The CPL uses **68.5-y** and its own bottom angles (J101 270, arrays 90), not this
frame's angular convention. For the vertical and DC jacks I could check the actual
part-code CAD symbols and pad geometry, **not** independently certify the maker's
leg/blade tolerances or stand-off heights. The Amphenol and Bat mechanical pages
are graphical, not text tables. The dimensions above from design notes and CAD
are distinguished from a measured part. See A1/D for required incoming checks.

### 5.4 Trim positions, absent and fitted

`work/trim.py --rf`, `work/trim.log`: as ordered, each singleton, then all seven
enabled **in memory**; zero model errors in each of eight states per population.
I also evaluated the actual nets as circuits. No DC path is created by ideal caps;
an open land is not zero pad capacitance. All have paste in the plots, none is in
the fitted order. Use RF-grade C0G, inspect for bridges, do not substitute X7R.

| Position (off on both boards initially) | With just that position fitted | Effect compared with off |
|---|---|---|
| C775 | 0.3 pF U770.8 TX_P_OUT to G, **PA DC plus RF**, 50 V type | Xc ~91 ohm at 5.8. Model TX 5.0/5.2/5.8 GHz 33.71/34.08/34.03 -> 32.72/33.05/33.40 dB. Wrong direction for C5. Check PA stability, current and spectrum if tried. |
| C860 | 0.5 pF I_INN to I_AMPP across R862 | I differential -0.186/-0.458 dB, -8.9/-13.7 degrees at 250/400 MHz, breaks balance |
| C861 | 0.5 pF I_INP to I_AMPN across R863 | same loss, opposite sign common-to-differential error |
| C862 | 2.2 pF DEM_IHI to DEM_ILO after R867/868 | -0.291/-0.708 dB, -14.7/-22.8 degrees on I |
| C870 | 0.5 pF Q_INN to Q_AMPP across R872 | Q -0.186/-0.458 dB, same asymmetry as C860 |
| C871 | 0.5 pF Q_INP to Q_AMPN across R873 | Q -0.186/-0.458 dB, opposite asymmetry |
| C872 | 2.2 pF DEM_QHI to DEM_QLO after R877/878 | Q -0.291/-0.708 dB, same phase change as C862 |
| all | both arms symmetric, plus PA change above | arms -0.70/-1.70 dB and -32/-50 degrees relative to bare, before IC dynamics |

Baseband numbers are **lumped ideal-FDA** sensitivities with 25+22 ohm sources,
200/402 input/feedback. Bare differential gain 1.628; both feedback C alone
give -0.41/-0.99 dB (792 MHz pole); a single one converts a common input by
0.19/0.30 V/V in magnitude. **Not** a stability or step response solve: in
particular C862/872 terminate a long transmission path reactively, and placement,
finite GBW and parasitics matter. Fit feedback caps in pairs, repeat on both axes,
check overshoot, pulse crossing and image rejection. RF numbers use the project's
fast match-search port model and Murata GJM1555C1HR30WB01D file; off differs
from committed full solve by <=0.073 dB. No claim about a saturated PA.

## 6. Checks with affirmative results

## 7. Limits of this review

## 8. Publication and claims

## 9. Patches and reproduction
