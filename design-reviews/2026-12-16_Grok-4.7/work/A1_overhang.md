# A1 — Overhang fit and hold (CostasLink-FMC rev B)

Review date 2026-12-16. Module measured from the placed board `hardware/CostasLink-FMC.kicad_pcb` (KiCad 10.0.7, title block rev B, date 2026-12-16, 1.6 mm, JLC08161H-7628) and from `gen/floorplan.py` / `gen/board.py`. Carrier evidence is only what is in this tree. No ZC706 or ZedBoard mechanical drawing is here. No network fetch. Datasheet pages are cited, not copied.

No blocker. Two major findings: on the ZCU102 the front pair of standard holes likely does not land on the carrier, and the 91.5 mm overhang is not held by the carrier on any of the five sites.

## 1. Coordinate system

Generator (`gen/floorplan.py` lines 6–8, 22–40). KiCad Y is down.

- `(0, 0)` is the rear edge (connector end) at the pin-40 / transmit side.
- `+X` runs toward the front, which is the overhang.
- `+Y` runs toward the pin-1 / receive side.
- `L = 168` (env `COSTASLINK_L`, default 168). `W = 68.5`.
- The board is drawn 0.25 mm inside each long edge of the 69.0 mm standard. `std(u, v) = (u, 69.0 - v - 0.25)`, with `u` from the rear edge and `v` from the pin-1 edge.
- FMC connector centre `CONN = std(8.9, 34.5) = (8.90, 34.25)`, on the back.
- Outline is a rectangle `(0, 0)`–`(L, W)` (`gen/board.py` `outline()`, line 988).

| hole | standard `(u, v)` | board `(x, y)` | role |
|---|---|---|---|
| H1 | (10.9, 3.0) | (10.90, 65.75) | rear, pin-1 side |
| H2 | (10.9, 66.0) | (10.90, 2.75) | rear, pin-40 side |
| H3 | (65.5, 5.5) | (65.50, 63.25) | front, pin-1 side |
| H4 | (65.5, 62.05) | (65.50, 6.70) | front, pin-40 side |
| H5 | — | (164.50, 13.00) | overhang, between TX OUT and REF IN |
| H6 | — | (164.50, 55.50) | overhang, between REF OUT and RX IN |
| H7 | — | (104.50, 50.50) | overhang, mid (`floorplan.py` line 753) |

H5/H6 are `(L - 3.5, 13.0)` and `(L - 3.5, 55.5)` (`floorplan.py` line 43). `board.py` `holes()` (line 1054) places `HOLES_STD + HOLES_OVER` as H1–H7, footprint `MountingHole_2.7mm_Pad4.6`, net GND.

Placed board. Edge.Cuts is four segments from KiCad `(25.00, 25.00)` to `(193.00, 93.50)`. Span of the endpoints is 168.000 × 68.500 mm. `GetBoardEdgesBoundingBox` is 0.05 mm larger on each side because the edge stroke is 0.1 mm; the outline is the segment endpoints, not that box. Subtracting the 25 mm sheet origin, every hole above matches the generator to 0.01 mm. Drill 2.7 mm, pad 4.6 mm, all seven on the top (not flipped).

They do not disagree. The 25 mm is a sheet origin, not a second frame.

Which end overhangs: `+X`, the end opposite the connector. J101 (ASP-134604-01) is on the bottom at `(8.90, 34.25)`. The antenna jacks J1300 and J1350 sit on the far edge at `x = 168`. Relative to the connector, the housing fab outline ends at `x = 16.29`; the overhang holes are at `x = 104.5` and `x = 164.5`, well clear of that housing. H1 and H2 sit beside the housing ends, not in front of it (section 3).

Project claim, not a measurement: the carrier edge is at `x = 76.5`, so 76.5 mm stands on the carrier and 91.5 mm overhangs (`docs/BRINGUP.md` lines 61–62; `PLAN.md` section 3.2). `FMC_FACTS.md` “Not confirmed” lists the ZCU102 connector-to-edge distance as unknown.

## 2. Does the 168 mm module fit each site?

Occupied outline, measured, not the bare 168 mm rectangle:

- Board: 168.00 × 68.50 mm, 1.6 mm thick.
- Far-end metal past `x = 168`: Amphenol 132322 barrel 9.52 mm from the flange face (drawing 132322 rev D, local PDF; fab graphics to `x = 177.57`). Edge-SMA footprint graphics to `x = 172.75`. DC-jack fab to `x = 172.20`. Longest occupied length about 177.6 mm, at the end away from the connector.
- Long edges: J1020 and J1030 fab squares reach `y = 68.40`, 0.10 mm inside `y = 68.50`. End-launch flanges stay inside (`y` 2.77–9.23 and 59.28–65.72). A 5 mm hex at H1/H2 overhangs the long edge by 0.14 mm (section 3).

Tall parts, and which face:

| part | side | where | height evidence |
|---|---|---|---|
| J101 ASP-134604-01 | bottom | `(8.90, 34.25)`, fab `x` 1.51–16.29, `y` 5.70–62.80 | mating stack. 10 mm / 4.7 mm toward the carrier is the project's reading of VITA (`FMC_FACTS.md` §4). The 2008/2019 text is not in the repo (`TO_FETCH` item 4). Not re-measured here. |
| 13× vertical SMA, BWSMA-KE-Z001, LCSC C496549 (`gen/lib.py`) | top | rows `y = 22.5` and `38.5`, plus J1020/J1030 at `y = 63.6` | No local datasheet for that MPN. The placed 3D model is Amphenol 132134-10, a different part. Height not established. `TO_FETCH` item 13 is still open. Footprint fab square is 9.60 mm, which is a keep-out, not a body height. |
| J650, J670 edge SMA, BWSMA-KWE-Z001 | top | `(161, 20)`, `(161, 48.5)` | Model filename encodes L14.5-W6.0-H9.6. That is a model label, not a datasheet read here. Graphics extend 4.75 mm past the far edge. |
| J1300, J1350 end-launch, Amphenol 132322 | top | `(168, 6)`, `(168, 62.5)` | Drawing rev D: flange 6.35 mm square, barrel 9.52 mm from the flange face, board thickness called out 1.57 mm (this board is 1.6 mm). Flange stays inside the long edges. |
| J350 DC-005 | top, rot 180 | `(161.50, 34.25)`, fab 14.5 × 9.1 mm plan | Plug enters from board `+X` (footprint local `−X`, rotated 180), off the far end. Body height not in a local datasheet. Referenced STEP is not under `hardware/lib`. |
| J1400 fan header, 1×4 2.54 mm | top | `(158, 42.42)`, fab inside the edge | Plastic height not stated. |
| Inductors, 17 | all top | largest is `L_Changjiang_FNR4020S` at `(148.90, 29.90)` and `(148.90, 43.90)` | Package code 4020 conventionally means 4.0 × 4.0 × 2.0 mm. No local datasheet, so that height is not a measurement. Not on the bottom. |
| Electrolytics | none placed | — | No radial or electrolytic footprint on the board. |
| Bottom, `x < 90` | bottom | SOIC-8 U101, VQFN-16 3×3 U640, SOT-23, 0805, 3.2×2.5 oscillator Y690 | No second connector. Package codes are the small SMT class. Project claim (`DESIGN_NOTES.md`, 2026-12-08): tallest bottom bodies are an SS34 about 2.4 mm, a SOIC-8 at 1.75 mm, and jack legs. D350 (SS34) is at `x = 154`, in the overhang, not over a carrier. Body heights not re-measured from component sheets here. |

### ZCU102 HPC0 (J5) and HPC1 (J4)

Independent sources: UG1182 v1.7 (21 Feb 2023), local PDF. Schematic 0381701 rev 1.0 (filename dated 2016-09), sheet 87.

What the guide actually states:

- p.9 Dimensions: width 9.350 in (23.749 cm), length 9.600 in (24.384 cm), thickness 0.104 in (0.2642 cm = 2.642 mm). No 3D model. Outline and fab drawings are pointed at the web, and they are not in `datasheets/`.
- p.10: Figure 2-1 is for visual reference only and might not reflect the latest revision. The guide covers rev 1.0 and later. Revision differences are not in the guide.
- p.95: the connectors are keyed so a mezzanine in J5 or J4 faces away from the board.
- Table 2-1: callout 31 is J5, FMC HPC0, Samtec ASP-134486-01, schematic pp. 26–29. Callout 32 is J4, FMC HPC1, same connector, pp. 30–33. Callout 28 is SW1, power slide. Callout 29 is J52, Molex 39-30-1060 power connector.

Figure 2-1, looked at, not measured: J4 and J5 lie on one edge. Outboard of the housings is a narrow green lip and gold annular rings. There is no board area extending on the order of 56 mm past the housings. Inboard of the connectors are switches, LEDs and other small parts. Immediately past J5 toward the corner are SW1 and J52. The gap between J4 and J5 shows green PCB. None of those gaps is dimensioned. A millimetre lip is not claimed from the photo, because p.10 says the figure is not a mechanical drawing.

Fit, both sites, same answer:

- Mating outward is what the guide says (p.95) and what the figure shows. The 91.5 mm overhang, and the 9.5 mm of end-launch metal past `x = 168`, go off the board, not across it. No carrier part is shown under that overhang.
- The project's “first 76.5 mm on four M2.5 standoffs” is not supported for this board. H3/H4 are at `x = 65.5`, 56.6 mm forward of the connector centre. The figure does not show carrier board there. Likely those holes, and H5/H6/H7, are in free air. Confidence is likely, not verified: the figure might not match a later revision, and the fab drawing is missing (`TO_FETCH` item 1; `docs/mech/` does not exist).
- H1/H2 at `x = 10.9` are the only standard holes that could land. Gold rings are visible near the connector ends on the figure. They are not dimensioned, so it is not verified that they are the standard holes or that they take M2.5.
- Side parts are not a measured collision. On HPC0, SW1 and J52 sit beside J5 toward the corner. On HPC1, one side is the gap to the other site and the other side is inboard parts. Heights and distances are not in UG1182. `FMC_FACTS.md` already lists pitch, connector-to-edge, and the FMCOMMS5 collision as not confirmed.
- Two modules side by side: pitch is not in UG1182. `PLAN.md` lines 171–173 and `FMC_FACTS.md` lines 131–132 infer 70.0 mm from the standard. That inference is the project's, and the same file lists it under “Not confirmed.” This board is 68.5 mm so that a 70 mm pitch would leave 1.5 mm. That clearance is not independently shown. J1020/J1030 fab squares stop 0.10 mm inside the long edge; the purchased jack body has not been measured (`TO_FETCH` 13).

Schematic sheet 87 lists MH1–MH10, footprint `MH_156_300`, `STANDOFF_0P625` (0.625 in = 15.875 mm), 4-40 screws and rubber bumpers. Those are the carrier's own feet. They have no XY, and they are not the FMC module standoffs. Absence from that sheet does not prove the FMC holes are absent from the copper.

### ZC706 HPC (J37), ZC706 LPC (J5), ZedBoard FMC

Missing, searched in the clone, the main CostasLink-FMC tree, CostasLink-PYNQ-Z2, and OpticsPCBs:

- No ZC706 user guide (UG954 or otherwise), no ZedBoard hardware user guide, no schematic, no mechanical drawing, no board photo.
- What is present is pin constraints only: `gateware/constraints/zc706_j37_hpc.xdc`, `zc706_j5_lpc.xdc`, `zedboard_lpc.xdc`. Those are not mechanics.
- `docs/research/CARRIER_PIN_MAPS.md` and `FMC_FACTS.md` cover banks and VADJ, not board size, connector-to-edge, pitch, or neighbouring parts.
- `docs/TO_FETCH.md` item 1 is the ZCU102, not these two. Item 7 is VADJ jumpers.

`BRINGUP.md` section 2 applies the same 76.5 / 91.5 split and the same base plate to the ZedBoard and the ZC706. That is a project assumption. It is not a measured fit.

What can still be said, from the module alone: H5, H6 and H7 are at `x = 164.5` and `x = 104.5`, past a standard 76.5 mm module. They do not bolt to a carrier that ends at the standard outline. Whether H1–H4 land depends on that carrier having the standard holes and board under them. No drawing here shows that either board does. Do not treat a remembered ZedBoard or ZC706 outline as evidence.

## 3. Is the overhang held?

No. Not by the connector and the four standard holes, and on the ZCU102 likely not even by those four.

What the holes can bolt to:

- H1–H4 are the standard 2.7 mm holes. They bolt to a carrier only where the carrier has both the hole and board under it. On the ZCU102 figure, that is at most H1 and H2. H3 and H4 are likely off the board.
- H5, H6 and H7 do not land on a carrier. `BRINGUP.md` lines 64–72 says they bolt to a user-built plate under the carrier and the module: three M2.5 standoffs, length measured, not assumed (10 mm stack + carrier thickness + carrier height above the plate). ZCU102 thickness is 2.642 mm (UG1182 p.9). The schematic feet are 0.625 in standoffs and also rubber bumpers, with no statement of which the board sits on and no XY. The length cannot be computed from the documents. The procedure already says to measure it.

A wrench on a jack, or a cable pull, loads a lever from the connector housing (fab ends at `x = 16.29`) to the far jacks at `x = 161` to `168`. That is about 150 mm, longer than the 91.5 mm in BRINGUP, if H3/H4 are not on the carrier. The connector and a rear pair do not hold that. The project says so (`BRINGUP.md` line 62). The mitigation is the plate. It is not part of the PCB, and the standoff length is still unmeasured.

Hole size and foot, measured on the placed board:

- Drill 2.7 mm, pad 4.6 mm, plated, GND. An M2.5 screw fits. Footprint comment: the standard's 3.0 mm from a 69 mm edge is 2.75 mm on this 68.5 mm board.
- `BRINGUP.md` lines 68–70: nothing within 3.2 mm, so a hex of up to 5 mm across flats fits (corners 2.9 mm); a washer up to 6 mm. A 5 mm hex corner is `2.5 / cos(30°) = 2.89 mm` from the centre.

Clearance of that corner to footprint graphics (board frame):

| hole | nearest graphics | distance | 5 mm hex corner (2.89 mm) |
|---|---|---|---|
| H1 | J101 fab ends at `y = 62.80` | 2.95 mm | clears by 0.06 mm |
| H2 | J101 fab starts at `y = 5.70` | 2.95 mm | clears by 0.06 mm |
| H3 | D1217 gbox | 3.30 mm | clears |
| H4 | R1203 gbox | 6.40 mm | clears |
| H5 | J650 gbox, J1300 gbox | 3.35, 3.37 mm | clears by about 0.46 mm |
| H6 | L1351 gbox (1008 pads) | 3.24 mm | clears by 0.35 mm |
| H7 | C260 gbox | 5.59 mm | clears |

H1 and H2 are 2.75 mm from the long edges (`68.50 - 65.75`, and `2.75 - 0`). The 5 mm hex corner overhangs the module edge by 0.14 mm. The 4.6 mm pad (radius 2.3 mm) stays on the board, 0.45 mm inside the edge. H1/H2 courtyards extend about 0.25 mm past the long edges; that is courtyard, not a body.

A 6 mm washer has radius 3.0 mm. It clears H5/H6 graphics (3.24–3.37 mm) by 0.24–0.37 mm. On the bottom at H1/H2 it meets the connector fab rectangle (2.95 mm < 3.0 mm). The screw head is on the top (`BRINGUP.md`: M2.5 × 5 or 6 mm, pan 5.0 mm or socket 4.5 mm), so a top washer does not hit the bottom connector. A bottom washer of 6 mm at H1/H2 does.

No overhang hole misses the module. H5/H6 are 3.5 mm from the far edge; the pad reaches `x = 166.8`, 1.2 mm inside `x = 168`. They miss every carrier that ends at or before `x = 76.5`, which is the point of the plate.

## 4. Findings

**F1. Major. Likely.** The ZCU102 does not support the four-standoff claim.

Place: `docs/BRINGUP.md` lines 61–62. H3 `(65.50, 63.25)`, H4 `(65.50, 6.70)`, 56.6 mm forward of J101 at `x = 8.90`. Evidence: UG1182 v1.7 Figure 2-1 (visual only, p.10 caveat) shows J4 and J5 at the board edge with a narrow outboard lip, not a 56 mm shelf. Fab drawing not in the repo. p.95 confirms the module faces away, which is why the lip matters: the module leaves the board at the connector, not 76.5 mm later.

Smallest fix: do not call H3/H4 carrier screws on the ZCU102. Do not move holes until the outline drawing, or a ruler photo (`TO_FETCH` item 1), gives the lip and the rear-hole coordinates. The plate (F2) is the hold that does not need those holes.

**F2. Major. Likely** (the hold gap is verified; the extra lever on the ZCU102 is likely). The overhang is not held by the FMC connector and the standard holes.

Place: H5/H6 `(164.50, 13.00)` and `(164.50, 55.50)`, H7 `(104.50, 50.50)` (`gen/floorplan.py` lines 43 and 753). `BRINGUP.md` line 62. On the ZCU102 the rear pair is the only pair that might land, so the unsupported length is from about `x = 16` to `x = 168`, not 91.5 mm. Same hold gap on ZC706 and ZedBoard even if those carriers do have the standard 76.5 mm site: H5–H7 are still past it. Whether they have that site is not shown (section 2).

Smallest fix: the plate and three M2.5 standoffs of measured length, before any cable or wrench, as BRINGUP already requires. No copper change holds this card on a ZCU102, because the carrier does not reach H3–H7. Do not mate and wrench an SMA on the connector alone.

**F3. Minor. Verified.** At H1 and H2 a 5 mm hex corner overhangs the long edge by 0.14 mm, and a 6 mm washer on the bottom meets the connector fab outline.

Place: H1 `(10.90, 65.75)`, H2 `(10.90, 2.75)`. J101 B.Fab `y` 5.70–62.80, 2.95 mm from each hole. Board edges `y = 0` and `y = 68.50`. The hex corner clears the fab rectangle by 0.06 mm, which is inside line-width uncertainty; it does not clear a 6 mm washer.

Smallest fix: at H1/H2, standoff foot only, 5 mm across flats or under, no 6 mm washer on the bottom face. The 0.14 mm corner past the long edge is harmless unless a second module is closer than that. Pitch is unpublished (F4), so do not assume the gap.

**F4. Note. Verified as an open item, not as a collision.** Side-by-side fit on the ZCU102 is not established.

Place: `PLAN.md` lines 171–173; `FMC_FACTS.md` lines 131–132 and the “Not confirmed” list. J1020/J1030 fab to `y = 68.40`. Purchased vertical-SMA body size is not in the local files (`TO_FETCH` item 13).

Smallest fix: measure J4-to-J5 centre distance, and lay the real jack on the print, before relying on two modules side by side. Do not treat 70.0 mm as a measured pitch.

**F5. Note. Verified absence.** ZC706 and ZedBoard mechanical fit cannot be closed from this tree.

Missing: UG954, the ZedBoard hardware user guide, both schematics, both outline drawings. Present: pin constraints only. `BRINGUP.md` section 2 still states the 76.5 / 91.5 split for those carriers.

Smallest fix: obtain those two guides before claiming either site fits or that H1–H4 land. The plate in F2 does not depend on them.

Not raised as a collision: SW1 and J52 beside ZCU102 HPC0, and the inboard parts beside HPC1. They are visible on Figure 2-1 and not dimensioned. `TO_FETCH` item 1 is the right place for that, and it is still open.

Far-end metal (132322 barrel 9.52 mm, edge-SMA graphics 4.75 mm, DC-jack fab 4.2 mm) is past `x = 168`, off the carrier on an outward-facing ZCU102. It is not a carrier-PCB collision. A box should allow about 178 mm from the connector end, not 168. No board change for carrier fit.

## 5. What checked out

- Generator and placed board agree: 168.000 × 68.500 mm, connector at `(8.90, 34.25)` on the bottom, seven holes at the coordinates in section 1, to 0.01 mm. The 25 mm KiCad offset is a sheet origin.
- Holes are 2.7 mm, pad 4.6 mm, plated, GND, on the top. M2.5 fits. H5/H6/H7 are on the module, 3.5 mm (H5/H6) from the far edge, not hanging off it.
- The overhang is the `+X` end. The connector keep-out is the housing, which ends at `x = 16.29`. The overhang holes are not in that keep-out.
- A 5 mm hex clears H5, H6 and H7 graphics. Tightest is H6 to the L1351 pad box, 0.35 mm. The project's “5 mm across flats fits” holds on the placed board.
- No electrolytic. All 17 inductors are on the top, and the two larger ones are in the overhang (`x = 148.9`), not over a carrier. No bottom connector except J101. Bottom parts over the connector end are SOIC, QFN, SOT and 0805 class, consistent with the project's claim that the face toward the carrier stays well under 4.7 mm. That 4.7 mm figure was not re-derived from VITA here.
- ZCU102 modules face away (UG1182 p.95), so the long end leaves the board instead of sweeping across it. End-launch flanges stay inside the long edges.
- BRINGUP already requires one plate, three measured standoffs, and the jack body held while the SMA nut is tightened. That is the right mitigation. The gap is that the “four standoffs on the carrier” sentence is not true of the ZCU102 figure, and the standoff length is still unmeasured.
