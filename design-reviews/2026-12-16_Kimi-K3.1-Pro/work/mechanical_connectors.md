# Mechanical fit and connector geometry — CostasLink-FMC rev B

**Reviewed object:** commit `f66d640b4baf992861307cdad44cf1e63ec03880`. The clone's working board had pre-existing KiCad rewrites, so `git show f66d640:hardware/CostasLink-FMC.kicad_pcb` was extracted and audited. Extract SHA-256: `d93a02b63b81f76737931898810298eafd4a6c6cf2bacb9d190beb5178eb600d`.

**Coordinates:** millimetres, board-local from the Edge.Cuts centre-line origin. Looking at the **top/outer face**, x increases from the FMC rear edge (x=0) to the jack edge (x=168); y increases from the pin-40 long edge (y=0) to the pin-1 long edge (y=68.5). This is a through-board view for back-side J101, **not** a direct back view. Absolute KiCad coordinates are x+25, y+25.

## Verdict

No mirrored FMC grid, wrong LPC signal position, or wrong Amphenol 132322 planar land pattern was found. The placed 160-pad FMC pattern and all five carrier maps pass the independent audit. Mechanical release is nevertheless **not established**: no site has carrier-CAD clearance evidence, the exact vertical-SMA and DC-jack drawings are absent, the order permits a non-Samtec stencil thickness, and the end-launch slot/board tolerance stack is not closed. The overhang is held only when the documented external base plate and three measured posts are actually supplied and fitted.

## Findings

| ID | Severity | Confidence | Area | Finding | Exact place | Smallest fix |
|---|---|---|---|---|---|---|
| MC-01 | major | verified | A1 | Fit is unproved on all five FMC sites; 70.0 mm ZCU102 pitch is inferred, and the 91.5 mm overhang assumes the carrier edge at x=76.5 | 168 x 68.5 outline; PLAN 171-186; UG1182 Fig. 2-1 | Obtain carrier CAD or dimensioned physical measurements and approve each site before installation |
| MC-02 | major | likely | D2 | Order accepts 0.12 mm stencil although the locally transcribed Samtec requirement is 0.152 mm | ORDER_NOTES 37; J101 B.Cu | Require 0.15/0.152 mm at J101, or a step stencil; retain 0.89 mm apertures |
| MC-03 | major | verified | D3 | Finished board <=1.70 mm leaves only 0.03 mm nominal slot clearance and no demonstrated worst-case fit | J1300 (168,6), J1350 (168,62.5); ORDER_NOTES 17; Amphenol 132322 sheet 1 | Establish guaranteed slot minimum and board maximum, enforce board max < slot min, and perform a real-part fit check |
| MC-04 | major | verified | D4 / audit 3 | Exact C496549 vertical-SMA and C381116 DC-jack drawings are absent; holes, body envelopes and maker pinout cannot be certified | Thirteen `SMA_Vertical_THT_Universal`; J350 (161.5,34.25) | Obtain the exact drawings and real parts; perform the already-listed 1:1 fit test and confirm the 2.0/2.1 mm plug requirement |
| MC-05 | major | likely | D3 | Assembly notes do not explicitly require soldering and inspecting both faces of the two SMD end-launch connectors | J1300/J1350; ORDER_NOTES 34,43 | Add a connector-specific work instruction for centre pin and all four top/bottom ground legs, fully seated at the edge |
| MC-06 | minor | verified | D1 | PLAN says PG_C2M is read and inhibits operation, but D1 is deliberately open | J101 D01 (6.995,59.015); PLAN 155-157; gen/blocks.py 37 | Correct PLAN to say PG_C2M is open by design, or wire and implement the described monitor |
| MC-07 | minor | verified | D3 / F2 | Saved planar launch geometry is right, but default solver arguments are not as-routed and connector legs/slot are not the drawing's geometry | sim/launch/endlaunch.py 46,121-122,215-218 | Import `gen/launch_geom.py`; default to six inner voids and 0.25 taper; model separate leg thicknesses and the 1.73 slot |
| MC-08 | note | verified | A1 / D2 | J101's VRML body is inconsistent with its fabrication outline and must not be used for collision clearance | J101 model versus B.Fab x=1.56..16.24, y=5.75..62.75 | Replace it with a manufacturer model or a drawing-derived body |

### Finding evidence and smallest fixes

**MC-01 — carrier fit and support.** PLAN 171 calls 70.0 mm an inference, and `docs/research/FMC_FACTS.md` sections 4 and 9 lists pitch, connector-to-edge distance and the FMCOMMS5 obstruction as unconfirmed. AMD UG1182 v1.7 p.95 establishes outward orientation; Fig. 2-1 p.11 shows J4/J5 and nearby power hardware but has no dimensions and warns that it is visual reference only. No ZC706 or ZedBoard mechanical guide is supplied. The smallest fix is evidence, not an arbitrary PCB change: dimension connector centre to carrier edge, site pitch, nearby-component XYZ envelopes and standoff locations, then record a base-plate/post-length drawing for each carrier.

**MC-02 — FMC stencil.** All 160 placed pads have a measured 0.125 mm radial paste margin, hence 0.89 mm apertures. `docs/research/FMC_FACTS.md` section 5 transcribes Samtec ASP-134604-01-MKT as 0.152 mm stencil stock, but ORDER_NOTES 37 allows 0.12 mm. The exact Samtec PDF is not in the supplied datasheet tree, so maker-page confidence is **likely**, not verified. Require the stated thickness at J101; a step stencil is the smallest way to retain 0.12 mm for fine-pitch parts.

**MC-03 — end-launch thickness.** Amphenol 132322 rev D, sheet 1 of 1, side view and note 6 gives a 1.57 mm nominal board and 1.73 mm slot. Board thickness measured from the PCB is 1.60 mm: nominal clearance 0.13 mm; at the ordered 1.70 mm maximum it is 0.03 mm. The drawing's general tolerance block assigns +/-0.20 mm to otherwise-untoleranced dimensions in this size range; if applied to the slot, its minimum is 1.53 mm and neither a 1.60 nor 1.70 mm board is guaranteed to enter. Obtain a specific slot tolerance or measured connectors and impose the strict inequality above.

**MC-04 — exact vertical SMA and DC jack.** The board uses C496549 (`BWSMA-KE-Z001`), not the supplied but different C496550 `BWSMA-KE-P001`. The DC part is C381116. Neither exact PDF is present. `docs/TO_FETCH.md` item 13 already says the vertical SMA legs have not been measured in the 1.7 mm holes and calls for a 1:1 print with real jacks. `gen/lib.py` 43 also describes a 5.5 x 2.1 mm plug while the MPN ends in `2.0`; only the exact drawing can resolve the intended plug.

**MC-05 — end-launch assembly.** J1300/J1350 are SMD (`attr smd`), each with one top signal pad and two ground pads on each face. Amphenol sheet 1 shows the corresponding centre contact and four legs. Generic “both sides” assembly and “through-hole SMAs” text does not explicitly prove that all five contacts on one edge-mounted part will be soldered and inspected. A short special-process note is sufficient.

**MC-06 — PG_C2M documentation.** The placed pad net is `unconnected-(J101-PG_C2M-PadD01)` and `gen/blocks.py` 37 explicitly assigns `None`. This contradicts PLAN 155-157, not VITA's pin position. No hidden mirrored net or wrong carrier pin caused it.

**MC-07 — solver geometry.** `el8_In1toIn6_t025.log` ends with six inner-layer voids, width 3.0, length 4.25 and taper 0.25, matching the placed rule areas and `gen/launch_geom.py`. Its worst 4.9-6.0 GHz S11 is -23.077 dB. However, no-argument execution selects only In1/In2 and taper 1.0. `LEG_T=0.30` is used for both faces, versus drawing dimensions 1.02 (top) and 1.07 (bottom), and the bottom leg is tied to `Z_B` rather than positioned by the 1.73 mm slot. These differences prevent calling the electromagnetic model an exact connector replica; their S-parameter effect was not solved in this review.

**MC-08 — J101 model.** Interpreting KiCad VRML units conventionally gives a 60.85 x 12.18 x 6.50 mm main box, while the placed B.Fab body is 57.00 x 14.68 mm and the courtyard differs again. The fabrication body, not this coarse VRML box, gives the 3.000 mm rear-hole clearance below. Use a drawing-derived model for any STEP/CAD fit study.

## A1 — Module fit, overhang, mounting and tallest parts

### Board and support geometry actually placed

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

### Height audit and what it does and does not show

- Six vertical SMAs lie over the nominal carrier region on the **outer** face: (38,22.5), (54,22.5), (70,22.5), (38,38.5), (54,38.5), (70,38.5). Seven more are beyond x=76.5. Their exact C496549 height is unknown; the assigned Amphenol 132134-10 STEP is a surrogate, not maker evidence.
- On the inner face at x<=76.5, non-connector model families are 0402/0603/0805 passives, SOT/SC70/WQFN, one SOIC-8 and one small oscillator. U101 at (22.0,4.4) is SO8N, 1.75 mm maximum (ST M24C02 rev 8, Fig. 17/Table 19, p.30). Y690 at (49.8,53.45) is 1.00 +/-0.10 mm (TXC 7X rev A pp.1,3). These are below the locally transcribed VITA 4.7 mm module-inner-face envelope. This is not a complete maximum-height certification for every passive.
- J101 is on the inner face at (8.9,34.25), and its connector envelope is part of the FMC mating interface rather than a generic component-height allowance. The supplied coarse model cannot certify its envelope.
- The two right-angle SMAs, DC jack, fan header and both end-launch SMAs are beyond the nominal carrier edge. Amphenol's flange gives a drawing-derived top height of 0.38 + 6.35/2 = **3.555 mm** at J1300/J1350. The right-angle SMA's 9.5 mm height appears only as a secondary comment in `tools/sma_models.py`; the DC and vertical-SMA heights are unverified.

### Carrier fit table

| Carrier site | Local mechanical evidence and nearby parts | Fit conclusion | Overhang support conclusion |
|---|---|---|---|
| ZCU102 HPC0, J5 | UG1182 p.95: outward. Fig. 2-1 p.11: right-hand site with power switch, power connector and nearby inductors/power parts; local research specifically flags the pin-40-side obstruction | **Not established.** Need connector-to-edge, site pitch and XYZ envelopes; cannot certify one card or simultaneous J4/J5 cards | H5/H6/H7 can support only to a separate common plate; post length unknown |
| ZCU102 HPC1, J4 | Same outward statement; left-hand site, adjacent FMC site and small switches/components in Fig. 2-1 | **Not established.** The 70 mm pitch and side clearances are inferred, and LA30-33 electrical absence says nothing about fit | Same; also coordinate both cards' plates and post locations |
| ZC706 HPC, J37 | Carrier pin map and constraints only; no mechanical guide/CAD in supplied files | **Not established.** Orientation, edge position, nearby parts and HPC/LPC pitch cannot be inferred from electrical maps | Base plate and three measured posts required; no carrier-specific length can be derived |
| ZC706 LPC, J5 | Same evidence limitation | **Not established**, including simultaneous use with J37 | Same |
| ZedBoard LPC | Constraint/pin map only; no mechanical guide/CAD in supplied files | **Not established** | Same; single site does not remove the outboard-support requirement |

**Exactly what carrier CAD or measurement must establish:** connector-centre XY and rotation; module u-axis direction; carrier edge intersection and therefore actual overhang; adjacent-site pitch; all carrier top/bottom parts and connectors within the module footprint, with height above/below carrier; FMC standoff XY, diameter and height; carrier thickness and feet/base height; and clearance for two modules and their cable/wrench envelopes. A photograph without scale cannot substitute for these dimensions.

## D1 — FMC pinout against VITA 57.1 and carriers

The independent script compared all **160** placed signal pads with `fmc_lpc.LPC`, all 71 assigned user/clock nets with `fmc_pins.T`, fixed power/ground/control pins, coordinates, and each generated XDC against `build/fmc_carriers.json`. Results: **zero net mismatches, zero required-pin omissions, zero P/N reversals, zero non-clock-capable clock assignments and zero XDC ball/comment mismatches**. AMD UG1182 Fig. A-1 p.116 independently shows the same K-to-A row lettering and 1-to-40 column order as the local transcription. The original VITA document itself was unavailable, as detailed below.

| Site | VADJ used by constraints | Challenge / answer banks | Required pins | XDC result |
|---|---|---|---|---|
| ZCU102 HPC0 J5 | 1.8 V | 66 / 67 | 60/60 | 46 assignments plus differential-N comments match |
| ZCU102 HPC1 J4 | 1.8 V | 65 / 65+66+67 | 60/60; only documented LA30-33 options absent | 41 assignments plus differential-N comments match |
| ZC706 HPC J37 | 2.5 V | 11 / 13 | 60/60 | All match |
| ZC706 LPC J5 | 2.5 V | 10 / 12 | 60/60 | All match |
| ZedBoard LPC | 2.5 V required by these constraints | 34 / 35 | 60/60 | All match; set the VADJ jumper accordingly |

TDI/TDO share `JTAG_LOOP`, PRSNT_M2C_L is grounded, and unused standard signals are NC. PG_C2M is intentionally NC; see MC-06. D1 therefore passes electrically at the placed-pad/map level, with that documentation correction and the ZedBoard 2.5 V condition.

## D2 — FMC land pattern, stencil and orientation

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

## D3 — End-launch SMA connectors

### Drawing-to-board comparison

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

### Simulation geometry

The saved `el8_In1toIn6_t025.log` uses the actual six-inner-layer void and 0.25 taper, and reports worst 4.9-6.0 GHz S11 -23.0765 dB. The saved NPZ named `t0.2` contains the same numerical result; its one-decimal filename is rounding, not a different 0.20 mm run. No simulation was run here. MC-07 records the default-argument and leg/slot discrepancies, so the result is evidence for the planar launch model, not proof of a worst-case physical assembly.

## D4 — Vertical SMAs and DC jack

### Vertical SMA footprint, orientation and access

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

### DC jack

J350 is top-side at (161.5,34.25), rotation **180 degrees**. Its local “plug enters -x” therefore becomes outward +x at the front edge. The netlist assigns pin 1/TIP to `12V_JACK`, pin 2/SLEEVE to GND and pin 3/SWITCH to NC, consistent with the intended centre-positive circuit; this is not independent confirmation of the maker's physical contact numbering (MC-04).

| Pin | Actual centre (x,y) | Pad size (x,y) | Oval drill (x,y) | Net / function |
|---:|---|---|---|---|
| 1 | (158.55, 36.6) | (1.9, 4.4) | (1, 3.5) | 12V_JACK / TIP |
| 2 | (164.45, 36.6) | (1.9, 4.4) | (1, 3.5) | GND / SLEEVE |
| 3 | (161.5, 31.9) | (4.4, 1.9) | (3.5, 1) | NC / SWITCH |

### Right-angle reference SMAs included in connector audit 3

J650 and J670 are top-side, rotation 0, with centre pad 1 diameter 2.0/drill 1.300022 and four ground pads 2 diameter 2.2/drill 1.599996 at +/-2.55 mm. Their bodies point +x toward the front edge. The exact C496551 drawing is not supplied; `tools/sma_models.py` only gives a secondary transcription of its page 6. Their placed geometry is recorded below, but maker verification remains open.

| Ref | Signal net | Centre pad 1 (x,y) | Four ground pad 2 centres (x,y) |
|---|---|---|---|
| J650 | REFIN_JACK | (161, 20) | (158.45, 17.45); (158.45, 22.55); (163.55, 17.45); (163.55, 22.55) |
| J670 | REFOUT_JACK | (161, 48.5) | (158.45, 45.95); (158.45, 51.05); (163.55, 45.95); (163.55, 51.05) |

## Mandatory connector audit 3 — A1 and complete placed coordinates

### Viewpoint and A1 derivation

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

### All 160 J101 pads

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

## Checked and found right

- Exact 168.0 x 68.5 outline, 1.6 mm thickness and all seven grounded mounting holes, including H7.
- No component courtyard crosses a long edge; outboard-hole conservative clearances exceed a 5 mm-AF standoff corner, and the rear fabrication outline leaves 0.113 mm.
- J101 A1/row/column derivation, all 160 positions/nets, 0.64 mm lands, 0.89 mm paste apertures and both locating holes.
- All required signals on all five sites, P/N order, clock capability, XDC balls and differential-N comments; ZCU102 J4 loses only documented options.
- Both Amphenol end-launch pad sets on both faces, pin/flange dimensions, ground-via positions, placed voids/clearances/tapers and the saved eight-layer planar simulation settings.
- Thirteen symmetric vertical-SMA lands and 16.000 mm minimum pitch; all SMA/DC axis-spacing rules pass.
- DC jack outward orientation and schematic/netlist contact assignment.
- No datasheet image or copied datasheet passage is included in this fragment; source citations are page/figure references and numerical comparisons only.

## Limitations

1. **Carrier fit is not certified on any site.** The only primary carrier mechanical visual supplied is ZCU102 UG1182 Fig. 2-1, which is unscaled. ZC706 and ZedBoard mechanical documents and all carrier CAD are absent. The exact missing measurements are enumerated under A1.
2. **VITA 57.1 and Samtec ASP-134604-01-MKT PDFs are absent.** Their local research transcriptions were used and identified as secondary. Direct figure captions, tolerances, body detail, seating and stencil wording could not be independently checked.
3. **Exact vertical-SMA C496549, right-angle-SMA C496551 and DC-jack C381116 drawings are absent.** C496550 is a different offset-pin part and was not substituted as evidence. Universal/surrogate footprints and 3D models cannot prove leg fit, body height or maker contact numbering.
4. **No physical parts, 1:1 print, wrench or assembly preview was available.** Real connector insertion, standoff fit, cable-nut/tool access and both-face solder completion remain unverified.
5. **No carrier support design is complete.** Base-plate material/geometry, carrier attachment, post lengths, stiffness and wrench/vibration loads are not specified sufficiently for a load calculation.
6. **No builds, final checks, DRC, release generation, simulations or network accesses were run.** Existing logs and saved NPZs were read only. The transient PDF page renders used for visual inspection were deleted.

## Reproduction commands

Run from the review directory. No command writes in `project/`; the pre-existing datasheet symlink is read-only. `PYTHONDONTWRITEBYTECODE` prevents cache creation.

```sh
D=~/pcbs/CostasLink-FMC/design-reviews/2026-12-16_Kimi-K3.1-Pro
P=$D/project
W=$D/work/mechanical_connectors
mkdir -p "$W/tmp"
git -C "$P" log -1 --format='%H %ci %s'
git -C "$P" show f66d640:hardware/CostasLink-FMC.kicad_pcb > "$W/CostasLink-FMC-f66d640.kicad_pcb"
sha256sum "$W/CostasLink-FMC-f66d640.kicad_pcb"

HOME=$W TMPDIR=$W/tmp ~/.local/kicad10/AppDir/AppRun python3.11 \
  "$W/inspect_board.py" "$W/CostasLink-FMC-f66d640.kicad_pcb" > "$W/board_geometry.json"
HOME=$W TMPDIR=$W/tmp ~/.local/kicad10/AppDir/AppRun python3.11 \
  "$W/check_mounting.py" "$W/CostasLink-FMC-f66d640.kicad_pcb" > "$W/mounting_geometry.json"
HOME=$W TMPDIR=$W/tmp ~/.local/kicad10/AppDir/AppRun python3.11 \
  "$W/inspect_launch.py" "$W/CostasLink-FMC-f66d640.kicad_pcb" > "$W/launch_geometry.json"
PYTHONDONTWRITEBYTECODE=1 python3 "$W/audit_pinout.py" "$P" > "$W/pinout_audit.json"
python3 "$W/render_report.py"

pdfinfo "$P/datasheets/rf/end_launch/amphenol_132322_C42394535.pdf"
pdftotext -f 95 -l 95 -layout "$P/datasheets/zcu102/ug1182_zcu102_user_guide_v1.7_2023-02.pdf" -
pdftotext -f 116 -l 116 -layout "$P/datasheets/zcu102/ug1182_zcu102_user_guide_v1.7_2023-02.pdf" -
pdftotext -f 30 -l 30 -layout "$P/datasheets/st/m24c02.pdf" -
pdftotext -layout "$P/datasheets/rf/osc80/txc_7x_series_cmos_xo_revA_2023-11-27_C5203597.pdf" -
# Existing simulation evidence only:
tail -n 5 "$P/sim/launch/el8_In1toIn6_t025.log"
```

Supporting machine-readable evidence and scripts are in `work/mechanical_connectors/`: `board_geometry.json`, `mounting_geometry.json`, `launch_geometry.json`, `pinout_audit.json`, and the five extraction/audit/report scripts.
