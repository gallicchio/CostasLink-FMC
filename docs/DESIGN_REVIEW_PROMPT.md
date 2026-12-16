# Design review of CostasLink-FMC: prompts for a series of review agents

For a top-to-bottom review of rev B (this board; rev A is its predecessor, CostasLink-PYNQ-Z2), from the system's
purpose down to the 3D field solves, before the order is placed. First written 2026-11-26; brought up to rev B on
2026-12-01 (`docs/DESIGN_NOTES.md` section 19 lists what rev B changed) and to the board of 2026-12-10 (build/capF8:
the bucks' input capacitors at their pins, the mounting holes' keep-out, the identity EEPROM by its FMC pins, section
19.6; the root sheet a block diagram, 19.7; the logic kept off the synthesizers' loop filters, and the simulations
that read the board made to read it, 19.8).

**How to run it.** Stages 1 to 6 are independent: run them in parallel, one agent each (stage 2 is four agents, one per
block group). Give every agent the **common brief** below followed by its own stage. Each writes its report to
`docs/review/<stage>.md` and nothing else. Stage 7 runs last, gets every report, and checks each finding before it is
kept. A finding is only as good as its evidence: an agent that cannot point at a file, a line, a datasheet page or a
number it computed itself has not found anything yet.

---

## Common brief (prepend to every stage)

You are reviewing **CostasLink-FMC**, an eight-layer FMC LPC mezzanine module (120 × 68.5 mm, JLCPCB JLC08161H-7628
stack: F / ground / signals / ground / supplies / signals / ground / B, `gen/stack.py`; 694 parts, 351 of them on the back, JLCPCB
assembly) for a low-latency radio link used in quantum position-verification experiments: one
5-6 GHz receiver and one transmitter per module, a MAX2871 synthesizer for each, an ADL5375 I/Q modulator and an
ADL5380 I/Q demodulator, Mini-Circuits PMA3 amplifiers, PE43711 step attenuators, window comparators (TLV3801) on I and
Q with DAC thresholds, a 12-bit 80 MS/s ADC, seven single-threshold inputs for photon detectors and the 1 pps and six
single-ended outputs for Pockels-cell triggers (LMG1025), a VCXO/TCXO clock section with REF IN and REF OUT, point-of-load LDOs after two bucks, a 12 V fan header switched
by software, and a carrier loop closed in the FPGA (an analog loop fitted as the fallback). It plugs into a ZCU102, ZC706 or ZedBoard. Its predecessor,
CostasLink-PYNQ-Z2 rev A (`~/pcbs/CostasLink-PYNQ-Z2`), was built and measured; much of this design answers what that
board taught (its `bringup/`, `docs/NEXT_BOARD_PLAN.md`, `sim/aslaid/REPORT.md`).

**Where things are** (project root `~/pcbs/CostasLink-FMC`):
- The specification and its reasons: `PLAN.md`, `docs/DESIGN_NOTES.md`, `docs/INTERFACES.md`, `docs/SYNCHRONIZATION.md`,
  `docs/ROOF_AND_LAB.md`, `docs/research/*.md` (FMC facts, carrier pin maps, latency estimate, bands and antennas,
  application facts read from the data sheets, parts survey), `CLAUDE_CODE_CHAT.md` (every request and decision, in order).
- The circuit as code: `gen/blocks.py`, `gen/blocks2.py` (every block), `gen/lib.py` (part types), `gen/parts/*.json`
  (each IC's pins and limits transcribed from its data sheet, with two witnesses), `gen/model.py` (the rules checked in
  seven power states; `python3 gen/build_model.py` writes `docs/MODEL_CHECKS.md`), `gen/passives.json` (each passive's
  LCSC part and why).
- The schematic is drawn from the model, sheet by sheet by hand-written programs: `gen/sheet_*.py` with the toolbox
  `gen/sch.py`, the symbols' arrangements `gen/sch_sym.py`, the shared cells `gen/sch_blocks.py`;
  `gen/draw.py` runs them, reads KiCad's netlist back and compares it with the model pin by pin
  (`docs/SCHEMATIC_CHECKS.md`). `tools/sch_text_check.py` checks the PDF for text on text,
  `tools/parity_check.py` the board against the schematic (KiCad's parity).
- The board is generated: `gen/floorplan.py` (anchors, cells of hand-placed parts round each chip, RF chains, fixed
  parts), `gen/fastpath.py` (every differential pair and the latency path's critical copper, laid by hand before
  anything is routed), `gen/board.py` (placement),
  `gen/chip_place.py` (annealing), `gen/copper.py` (all planned copper: launches, necks, straight RF runs, relief
  windows, escape lanes, fences, fan-out, buses, routing passes, stitching, fills), `gen/router.py` and `gen/routing.py`
  (the grid router), `gen/project.py` (design rules), `gen/launch_geom.py` (the end-launch geometry).
  The board: `hardware/CostasLink-FMC.kicad_pcb`.
- The simulations: `sim/xsec.py` (2D field solve of the 50 Ω line), `sim/launch/launch_fmc.py` (openEMS, the
  through-hole SMA launch), `sim/launch/endlaunch.py` (openEMS, the end-launch SMA; results `el_*.log`, `el_*.npz`),
  `sim/launch/launch_ab.py` and `launch_dry.py` (the stub A/B and the unused-primitive check), `sim/aslaid/` (the as-laid
  extraction: `extract.py`, `devices.py` with the makers' measured files in `datasheets/rf/sparams`, `chains.py` section
  by section, `cascade.py` the chains whole, `rf_board.py`, `pdn.py`, `gates.py`), `sim/tx_drive.py`, `sim/ibis.py`.
  The plan and results: `docs/SIMULATION_PLAN.md`.
- The checks and tools: `tools/final_checks.py` (every release gate in one run, in order: the schematic and its PDF,
  the post-route fix-ups, the rail pours, the heavy-current widening, DRC, thin joins, schematic parity, detours, the
  50 ohm lines' widths, the ground under them, the reference's clearance from the transmit baseband, the release, the
  gerber launch check, part-to-pin distances, the cells' orientation, the latency lengths, the pairs, vias in pads,
  the solder-mask dams, the silkscreen's marks, the rails' resistance, the chains whole, the 3D models, the page). Each gate's own script is in `tools/`:
  `drc.py`, `thin_joins.py`, `parity_check.py`, `detour_check.py`, `pin_distance.py`, `cell_pads.py`,
  `fastpath_lengths.py`, `pair_check.py`, `via_in_pad.py`, `mask_dams.py`, `silk_marks.py`, `rail_drop.py`,
  `rail_pours.py`, `widen_heavy.py`, `rf_width.py`, `ref_plane.py`, `ref_clear.py`, `models3d.py`,
  `page_fit.py`, `sch_text_check.py`; and outside the gates `tools/placement_spread.py`, `tools/path_walk.py`
  (walk the netlist from a pin), `tools/pin_walls.py`, `tools/fastpath_timing.py` (Vivado's pin-to-pin delays per
  carrier site).
- How the experiments are to be set up, and what is expected of the module there: `docs/EXPERIMENT_SETUP.md`.
- The release: `mfg/make_release.py`, `mfg/jlc_rotation.py`, `mfg/release/` (gerbers zip, BOM, CPL,
  `PLACEMENT_CHECKS.txt`).
- Data sheets: `datasheets/` (git-ignored; indexed in `docs/DATASHEETS.md`).
- The group's rules for every board: `~/OpticsPCBs/CLAUDE_PCB.md` (sections 5, 8, 10, 14 above all). Use it as a
  checklist, and say where this board breaks one of its rules.

**Ground rules.**
1. **Read only.** Do not edit anything in the project. Scratch work (scripts, re-runs with changed geometry, plots)
   goes in a directory of your own under `/tmp`. Python with openEMS, scikit-rf, NumPy and SciPy:
   `~/.local/micromamba/envs/em/bin/python`; KiCad's Python and CLI through `tools/kienv.py`.
2. **Check, do not trust.** A document saying "checked" or "passes" is a claim. Re-derive the numbers that matter from
   the data sheet, a hand calculation or a re-run of the script, and say which you did. Read the data sheet itself, not
   only the transcription (`gen/parts/*.json`, `docs/research/APPLICATION_FACTS_*.md`).
3. **Every finding carries:** severity (**blocker**: the board will not work, will not be built, or breaks a part;
   **major**: a specification is missed or a part is stressed; **minor**: margin or quality; **note**: worth knowing),
   confidence (**verified**: you reproduced it; **likely**: strong evidence, not reproduced; **suspected**: worth a
   look), the evidence (file and line, data-sheet page and table, or your number with the method), and what would fix it.
4. **Design choices made on purpose are recorded with their reasons** in `PLAN.md`, `DESIGN_NOTES.md` and the chat log.
   Challenge one only with evidence that the reason is wrong or the cost too high; do not re-suggest what was rejected
   for a stated reason without answering that reason.
5. **No style nits.** Naming, comment wording and code layout are out of scope unless they hide an error.
6. **Long jobs.** A full board generation takes 1-2 hours and an openEMS solve 1-2 hours on this shared machine; run
   one only when a finding depends on it, record its PID, and never find or kill processes by name.
7. **Privacy.** Send nothing about the project, its owner or its files to an outside service.
8. **Report format:** a summary of at most ten lines (the three findings that matter most first), then the findings
   table (id, severity, confidence, title, evidence, fix), then what you checked and found sound, so the consolidator
   knows the coverage, then what you could not check and why.

---

## Stage 1: the concept and its numbers

Does this board, as specified, do what the experiment needs, and are the requirements numbers that a bench test can
check? Read `PLAN.md` (all of it), `docs/NEXT_BOARD_PLAN.md` and `README.md` in `~/pcbs/CostasLink-PYNQ-Z2` (what rev A
measured), `docs/research/LATENCY_ESTIMATE.md`, `FASTPATH_TIMING.md`, `BANDS_AND_ANTENNAS.md`, `docs/SYNCHRONIZATION.md`,
`docs/ROOF_AND_LAB.md`.

Probe at least:
- **The latency budget** from antenna jack to antenna jack and from detector input to trigger output: every stage's
  number, where it comes from (data sheet, rev A's bench, estimate), and the sum. Is any stage missing (cables, FMC
  connector, FPGA I/O standards, the carrier's clocking)?
- **The link budget** at the planned ranges: transmit power, antenna gains, path loss at 5-6 GHz, the receiver's noise
  figure (the as-laid cascade in `sim/aslaid/out/cascade.json`), the decision SNR and the false-event rate
  (CLAUDE_PCB.md section 14 has the right forms; check the project uses them).
- **Self-interference:** rev A's transmitter reached its own receiver (rows 50, 55, 70 of its bring-up). What isolation
  does this board's design give (two antennas, frequency plan, layout), and is there a number for it?
- **Synchronization and the carrier loop:** the VCXO/TCXO plan, the 10 MHz and 1 pps inputs, lock time, the digital loop's
  resolution and the analog fallback.
- **The band and the antennas:** licensing assumptions, the 5.8 GHz choice, what happens at the band edges (the as-laid
  chains are within 0.2 to 0.6 dB of the makers' circuits at 5.8 GHz, but fall 1.7 dB (receive) and 2.9 dB (transmit)
  short of them near 5.1 to 5.2 GHz: the amplifiers' own gain peak there is not reproduced).
- **The LO polarity swap** (`gen/blocks2.synth`): both LO pairs are wired + to − so they do not cross. That turns I and Q
  both over on receive and the carrier by 180° on transmit. Confirm nothing downstream depends on the absolute sign:
  the sign comparators (SGN_I), the window thresholds, the gateware's decision table, rev A's calibration data.
- **The 9 to 10 ns estimate.** Add up the turnaround with the routed copper (`python3 tools/fastpath_lengths.py`, the longest
  pin-to-pin delay of each leg), the parts' data-sheet delays (group delays of the RF parts, the THS4541's, the
  TLV3801's at the real overdrive, the drive network's RC into the modulator) and Vivado's FPGA figures. Where does it
  land against the README's 9 to 10 ns, and which single change would take the most off it?
- Requirements that are not numbers, and numbers with no bench test.
- `docs/EXPERIMENT_SETUP.md`: is anything wrong, missing or unsafe in how the stations, synchronization, calibration
  and latency measurement are to be done?

## Stage 2: the circuit against the data sheets (four agents)

For each part in your group: every pin's connection against the data sheet's pin table and application circuit; every
absolute maximum and recommended operating condition against what the circuit applies in every power state (`gen/model.py`
checks seven; are those the right seven, including power-up order, the 12 V jack present or not, VADJ 1.8 or 2.5 V,
hot-plug); every part whose supply can be off while what drives its pins is on (the model's `_backpower` rule
covers sources it knows of: logic, LVDS, outputs whose names say OUT, rails through resistors; it found the window
comparators' case in rev B; it does not know power-up order between rails that are both "on", nor what an external
cable brings to a jack: look for those); logic levels across every interface; the passive values against the data sheet's formulas; decoupling and
filtering against the data sheet's layout guidance. Re-read `docs/research/PART_QUESTIONS_2.md` and
`PART_WITNESSES.md`: were the open questions closed correctly?

- **2a, RF and LO:** MAX2871 (U500, U520: loop filter, reference input, output A's 27 nH pull-ups and 1.5 pF blocks,
  output power into the mixers' LO inputs), ADL5375 (U740: baseband drive levels from the LVDS resistor network,
  `docs/research/TX_DRIVE.md`, `sim/tx_drive.py`), ADL5380 (U850: RF input through the HHM1907 balun and the 1.5 pF
  blocks, LO drive, the I/Q output common mode into the THS4541s), PMA3-83LN+ and PMA3-83MP+ (bias, chokes, the 0.3 pF
  matches, supplies within the data sheets' voltages), PE43711 (control interface, levels), SKY13370 (the detector and
  self-test switch), AD8317 (the RF detectors and their taps), the bias tees on the antenna jacks for the mast units.
- **2b, baseband and decisions:** THS4541 (U860, U870), the TLV3801 window comparators and their threshold DACs
  (DAC60508), the AD9251 ADC (input drive: 200 Ω and 124 Ω a leg with 1.5 pF across; VCM; the clock from the 80 MHz
  oscillator Y690; the interleaved output on port A, which only the SPI sets; **rev B wires I to channel B turned
  over**, I's + leg on VIN-B, so that neither input pair crosses: check that `docs/INTERFACES.md` and the gateware
  say "I = minus channel B"), the LVDS outputs to the FMC and their terminations.
- **2c, inputs, outputs and clocks:** the single-threshold inputs (D+2, DESIGN_NOTES 8: the 50 Ω end as two 0.4 W
  0805s with a FET at their foot set from software, the links that join two inputs into one LVDS input, the clamp,
  the hysteresis set by resistors, the comparators on ±2.5 V that are off until the carrier's VADJ is up: CMP_EN),
  the LMG1025 output drivers on their own 5 V regulator and their output networks into 50 Ω, the TCXO, VCXO and its
  DAC/loop, the clock buffer to the FMC (CDCLVD), REF IN's comparator and receiver, REF OUT.
- **2d, power, protection, housekeeping and the FMC side:** the two bucks (switching frequency against the RF bands
  and the ADC's sampling), every LDO's dropout and noise at its real load (`docs/MODEL_CHECKS.md` power budget), the
  eFuses (TPS259470), the DC jack's protection, the charge pump for the negative rail, the I/O expanders, translators
  (SN74AXC1T45 and the like) across VADJ, the EEPROM and I2C on the FMC, power sequencing and PG.

## Stage 3: the FMC interface, mechanics and connectors

- The pinout against VITA 57.1 and each carrier's actual pin map and I/O standards (`docs/research/FMC_FACTS.md`,
  `CARRIER_PIN_MAPS.md`, `gen/fmc_pins.py`, `tools/fmc_carriers.py`): LA pairs used as LVDS inputs and outputs on each
  carrier's bank voltage, clock-capable pins for the clocks, GA0/GA1, the EEPROM, PG_C2M, 12P0V and 3P3V current.
- The connector on the back face: its land pattern and stencil (Samtec's apertures), its keep-outs, the module's outline
  and component heights against each carrier's clearances (`docs/TO_FETCH.md` item 1), standoffs and the overhang.
- **The connectors:** the end-launch SMAs (Amphenol 132322: slot 1.73 mm against the board's thickness tolerance,
  the pad at the routed edge, pads on both faces, assembly at JLCPCB), the vertical and right-angle SMAs (spacing for a
  torque wrench: `gen/board.py` verify_jacks), the DC jack. Check each footprint against its maker's drawing yourself.

## Stage 4: placement, routing, DRC and the manufacturing package

- The gates added on 2026-11-26/27 (DESIGN_NOTES.md 17.6, 17.7), each of which found a fault the others had passed:
  `tools/pin_distance.py` (every bypass, feedback and switch-node part against the pin it serves, and each switcher's
  100 nF input capacitor within 1.5 mm of both its VIN and GND pins),
  `tools/pair_check.py` (is every differential pair laid as a pair: one layer set, equal vias, its legs within
  0.10 mm, no crossing, 60 % or more of it at its gap, no other net's copper within 0.25 mm of it for more than
  5 mm, a ground via within 2.5 mm of each of its vias; the ADC's two input pairs on their inner layer; and the two
  LOs' legs the same length. Are those the right limits, and is the list of pairs complete?),
  `tools/cell_pads.py` (every part of a hand-placed cell the way round its cell says, read from the board),
  `tools/fastpath_lengths.py`, the placer's list of anchored parts it moved, the fan-out's list of pins it left
  without a via and why, and the route-alone diagnostic (`COSTASLINK_DIAG=1`). Run them and
  read their output; `tools/pin_walls.py <board> U740.24 ...` shows what stands round any pin.
- What the routes of 2026-11-27 to 12-01 showed (DESIGN_NOTES.md 17.8 to 18.8 and 19), each worth a second pair of
  eyes: measuring tools had passed without measuring (the latency lengths left out every net with copper on In5; the
  rails' resistances left out 27 pins and then stopped at a via's land; the DRC wrapper returned 0 whatever it found;
  a gate's limit was set where the board stood): are there others? Read `tools/fastpath_lengths.py`,
  `tools/rail_drop.py`, `tools/thin_joins.py` and `sim/aslaid/geom.py` for ways two pieces of copper can be joined
  that they still do not see. The clock buffer's inputs (`sim/clk_edge.py`, the two lines read from the routed
  board, with TI's IBIS model of the driver: 1.10 V at 1.5 V/ns typical and 0.96 V/ns slow, gated against the
  sheet's differential-input row; is that the right row, and is the first edge after a rest really inside the pin's
  limits?). The board in `hardware/` is one route of the generator from scratch (build/capF8, 2026-12-10: the logic
  kept 1 mm off the synthesizers' loop filters, DESIGN_NOTES.md 19.8; the bucks' input capacitors at their pins, the
  mounting holes' keep-out, the identity EEPROM by its FMC pins, 19.6) with three hand repairs
  (`tools/hand_repair.py`: U790_TADJ's run on In4, TX_TAP_B's via, 3V3_A's run to U820 widened), then the
  post-route tools. Three were found blind on these routes and mended (`tools/widen_heavy.py` never saw a neighbour;
  `tools/rail_pours.py` dropped whole pours; `tools/rail_drop.py` missed a track ending on another's edge): is
  anything left from a superseded state (stubs, unused vias), and are the mended tools now right? Is a hand repair
  that widens 24 segments of one rail (32 on the route before; each route's are searched again) the right fix, or
  should the router lay 3V3_A wider? The one gate not met
  is the as-laid chains toward 5.0 GHz (`docs/SIMULATION_PLAN.md`): is "recorded, not fixed" the right call, and what
  part values would fix it? The PA's output shunt capacitor is a place, on the as-laid model's word alone.
- Rev B moved every regulator beside its load with its parts in a cell round it (`gen/floorplan.py` `_ldo94`,
  `_ldo20`): check each regulator's input and output capacitors at its pins on the routed board, and
  `tools/rail_drop.py`'s figures against its new 250 mΩ / 40 mV limit. The FMC connector's ground pads now each carry
  a via, and every pair's via has a ground via beside it (`gen/copper.py` `connector_grounds`, `return_vias`): are
  the return paths of the comparators' and the transmit pairs whole from the connector to the chips?
- The silkscreen (`tools/silk_marks.py`, `gen/pin_marks.py`): which parts can be fitted turned round is decided
  from the pads' own symmetry; is that the right test (a part with symmetric pads wired the same either way, a
  polarised two-pad part that is not a diode)? Look at the plotted silkscreen with the mask openings for a mark
  that could be read as a neighbour's, and at `mfg/release/PLACEMENT_CHECKS.txt` against it.
- The modulator's drive network is placed by hand (`floorplan.CELLS["U740"]`): is it the mirror image it claims to be
  on the routed board, and are each pin's node and each joined node as short as the tables in 17.7 say?
- Run `python3 tools/drc.py` and read every violation and every unconnected item. Run `tools/net_check.py`,
  `tools/pcb_check.py`, `tools/launch_check.py` if they apply. Is the board fully connected? Are the DRC rules
  (`gen/project.py`, the `.kicad_dru`) right for JLCPCB's eight-layer process and do any rules hide a real problem
  (exceptions, relaxed clearances)?
- The planned copper's methods (`gen/copper.py`): are the necks, straight runs, relief windows, escape lanes, ground-to-
  paddle ties, fences and stitching geometrically sound, and did the router's fallbacks leave anything poor (thin RF
  sections, detours, vias in RF paths, stubs)? `tools/placement_spread.py`, `tools/detour_check.py`.
- The fabrication files: gerbers against the board (every layer, the drill files, the outline, the paste for the FMC
  connector), the BOM's LCSC codes against the parts (every value, package and voltage rating; stock), the CPL's
  rotations and sides (`mfg/jlc_rotation.py`, `PLACEMENT_CHECKS.txt`), the board's options (thickness, copper weights,
  impedance control, via tenting, surface finish) against CLAUDE_PCB.md section 8.
- Silkscreen and labels: polarity, pin 1, jack names and limits; LEDs switchable off.
- **The latency path's nets, one by one, on the routed copper** (the author's own review of 2026-11-26,
  `docs/DESIGN_NOTES.md` section 17, found five faults here that every gate had passed; look for more of the kind).
  For each net from the demodulator's outputs to the FMC and from the FMC to the modulator's pins
  (`gen/netclass.py` FAST_PATTERNS, `tools/fastpath_lengths.py`): what drives it and with what impedance; everything
  that hangs on it and where each part stands along it (a tap's resistor at the net or at its far end; a series or
  summing resistor at the source or at the load); each branch's length against the edge's rise time; whether it is a
  terminated line, a source-matched line or neither, and what the step looks like if neither (`sim/tx_line.py` is
  the pattern); its vias. Check the THS4541's and the TLV3801's layout advice in their data sheets against the
  cells as placed (`gen/floorplan.py` ARM_CELLS, CMP_Y).
- **Placement by function**: for each chip, its nearest neighbours and whether any is a source of what it is
  sensitive to (the two switchers and their inductors, the charge pump, the 80 MHz ADC clock and bus, the 25 MHz
  references against the comparators' inputs, the VCXO's control, the demodulator's outputs, the thresholds).
- **What runs beside the synthesizers' loop filters** (DESIGN_NOTES.md 19.8). The router keeps every signal net with
  edges 1.0 mm from each charge pump, filter and tuning node, edge to edge and from the nodes' pads
  (`gen/netclass.py` LOOP_FROM_LOGIC). The quiet analog nets and the carrier trims (a DAC's held levels) may stand
  nearer. CP_TX gets its via beside its filter before any chip's fan-out is planned (`gen/copper.py`
  `loop_node_vias()`). `tools/loop_pickup.py` measures each node's neighbours (tracks, pads and vias), and
  `sim/loop_filter_pickup.py` gates the LO's step at 0.5 degree for a 3.3 V edge. Is each neighbour's class right:
  is anything classed quiet or held that has edges, and where are a supply's ripple and a clock judged? A via counts
  as a point with no length: does that miss a via beside a via? Is 0.5 degree the right gate for a 5 x 5 grid?
- **Every gate is run by the release**: read `tools/final_checks.py` and `build.py` and list any check script in
  `tools/`, `tests/` or `sim/` that neither runs (a fault test had failed for a day, unseen, for this reason), and any
  tool left over from rev A that no longer runs here (rev B removed four such: `label_check.py`, `net_check.py`,
  `doc_check.py`, `power_path_ecp5.py`).

## Stage 5: the RF layout and the simulations, down to the 3D field solves (two agents)

### 5a. The field solves
- **The line:** `sim/xsec.py` (0.30 mm CPWG, 0.25 mm gap, 0.2104 mm of 7628, solder mask; 49.8 Ω). Reproduce it with
  an independent method (a closed form for CPWG with a ground plane, a different 2D solver, or openEMS) and check the
  stack's numbers against JLCPCB's JLC08161H-7628 table (`docs/research/JLC_8LAYER_STACK.md`: a third party's copy of
  the calculator's data, to be compared with the order page; dielectric constants at 5.8 GHz, copper thickness, mask).
- **The launches:** `sim/launch/launch_fmc.py` (the through-hole SMA: why it was rejected) and `sim/launch/endlaunch.py`
  (the end launch that replaced it: on the eight-layer stack, all six inner layers voided under the pad and a 0.25 mm
  taper, S11 −23.1 dB worst across 4.9-6.0 GHz; the taper's length is what moves it, DESIGN_NOTES.md 17.5). For each:
  does the model's geometry match the footprint and the board (`gen/launch_geom.py`, the drawn rule areas in
  `gen/copper.end_launch`, the real connector's drawing: pin 0.76 mm, pads, legs, flange); the mesh (resolution at the
  pin, the pad edges and the void edges; the smallest cell; grading), the ports (where the reference planes are; the
  coax's dimensions; the step from 1.27 to 0.76 mm at the face, which the real connector compensates), the materials
  and their loss, the boundaries (PML distance), convergence (the end criterion reached or the step limit), passivity.
  Known simplifications to judge: the coax step, zero-thickness copper, the fence at 0.845 mm in `launch_fmc.py`
  against the board's 0.675 mm, the connector's internal geometry. If you suspect the result, re-run a variant in your
  scratch directory (an hour or two) and compare.
- Is anything else on the board a 3D discontinuity at 5.8 GHz that should have been solved and was not (the balun's
  pads, the 0.5 mm pitch necks, the vias on any RF path, the relief windows, the fences' spacing)?

### 5b. The as-laid circuit and the cascade
- `sim/aslaid/extract.py`: the line model (Z0 and εeff from the field-solved table, loss with tan δ 0.02 and roughness),
  the pad capacitance model (parallel plate × 1.2 against the plane found under the pad, the relief windows), the via
  model, how joins and T-junctions are found.
- `sim/aslaid/devices.py`: every model and where its data comes from. The makers' measured passive files (Murata,
  series-through, fixture removed; Coilcraft's lumped model, extrapolated above 5.2 / 3.7 GHz), the PMA3 files (measured
  on the makers' test boards, "no port extension") and their de-embedding of the test boards' shunt parts
  (`two_port_y_bare`), the PE43711 (a datasheet loss and return loss, not a file), the balun (a datasheet loss), the
  ADL5380 input (50 Ω differential and 0.25 pF a pin), the ADL5375 output (from its return loss with an assumed phase),
  the AD8317 input (assumed 1 kΩ ∥ 0.5 pF). Which of these could move the answer by a decibel or more?
- `sim/aslaid/cascade.py` and its gate: the reference (the makers' circuits at the pins), the line-loss allowance, the
  launch block (its S22 derived by unitarity from a coax-fed solve), the results (`sim/aslaid/out/cascade.json`:
  receive about 35.6 dB, transmit about 34.0 dB at 5.8 GHz). Re-run it on the routed board in `hardware/` (`ASLAID_PCB` unset) and compare with the planned-copper result
  in `docs/SIMULATION_PLAN.md`: did the routing take any RF line's coplanar ground away?
- CLAUDE_PCB.md section 14's layout gates, measured on the board: a matching part on the pin's pad, a ground via at every
  shunt's ground pad, a bypass on each choke's cold pad, ground under every RF line on every layer it sees, stitching
  within λ/20 near RF, no supply under an RF line, the isolation budget.

## Stage 6: power integrity, thermal and isolation

- **The 12 V budget:** `docs/MODEL_CHECKS.md` puts the typical draw from the FMC's 12P0V at 934 mA with an 80 mA fan
  on the fan header J1400 (853 mA and 10.2 W without one; DESIGN_NOTES 19.5), against
  the connector's 1 A and the standard's 10 W for a module: over on typical figures before any maximum. Work out the
  maximum (each part's data-sheet maximum, the PA at full drive, the trigger drivers switching, the bucks' efficiency at
  their real loads), what each carrier actually supplies on 12P0V, and what would bring it inside (the 8 V PA LDO's
  4 V of headroom from 12 V, the auxiliary DC jack).
- `~/.local/micromamba/envs/em/bin/python tools/rail_drop.py` on the routed board: every rail's resistance from its
  source to each load pin, and the drop at the rail's whole current (an upper bound); compare with the regulator's and
  the load's margins.
- The bucks' switching noise into the RF supplies, the LDOs' PSRR at the switching frequency and its harmonics, the
  ferrite beads' resonances with their capacitors (`sim/aslaid/pdn.py`), the RF ICs' supply pins as the vendors
  decouple them.
- Thermal: the PA's and the LDOs' dissipation, the bucks', the copper they spread into; any part near its limit at
  the worst ambient (a roof enclosure is in the plan: `docs/ROOF_AND_LAB.md`).
- Transmit-to-receive isolation through the rails, the pours and the layout, as a number against what the receiver
  must reject (rev A's leak was −53 dBm at its monitor).

## Stage 7: consolidation (one agent, after the others)

You get every stage's report. For each finding:
1. Check it yourself against the evidence given. Discard what you cannot confirm or what a stated design reason
   answers; say why.
2. Merge duplicates; keep the strongest evidence.
3. Rank what is left: blockers first (each with the smallest fix that removes it), then majors, then the rest.
4. List the areas no stage covered well enough to trust.

Write `docs/review/CONSOLIDATED.md`: a one-paragraph verdict (order as is / order after the listed fixes / do not order),
the ranked table, the coverage gaps, and for every blocker and major a concrete change to the generator or the
simulation that would show it fixed.
