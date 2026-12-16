# Design review of CostasLink-FMC rev B: the prompt for a reviewing model

Give this whole file to a model working as an agent on the machine **bell** (a shell, file access, its own tools),
started in `~/pcbs/CostasLink-FMC`. Each model works alone, in a directory of its own, and writes one report. The
review covers the **FMC card only**: not the carrier (CostasLink-Kria), and not rev A except as evidence. Written
2026-12-16 for the board at commit 70caa65 and after; `HANDOFF.md` says what has changed since.

---

## 1. Your directory, and the only place you write

1. **Make your directory first**: `~/pcbs/CostasLink-FMC/design-reviews/<name>-<version>/`. Use your own model's name
   and version number as your maker gives them, in lowercase with hyphens, e.g. `claude-opus-5.5`. If that directory
   already exists (an earlier run of the same model), add `-r2`, `-r3` and so on. Never write into a directory you
   did not make.
2. **Write `RUN.md` in it straight away:**
   - your model's name and version;
   - the program that runs you (an agent harness or CLI) and any settings you know, such as the reasoning effort;
   - the date and time you started;
   - the commit you review (`git -C ~/pcbs/CostasLink-FMC log -1 --format='%h %ci %s'`).
3. **Work and write only inside your directory.** Every file you create or change is under it. Everything else on
   the machine is read-only to you:
   - this project, the rev A project `~/pcbs/CostasLink-PYNQ-Z2` and `~/OpticsPCBs`;
   - other reviewers' directories;
   - your home directory's settings.

   In the main project: no `git` commands that write (commit, checkout, stash, branch, reset, pull, push), no edits,
   no new files. Scratch space is inside your directory too, not `/tmp`.
4. **Run the project's scripts only in your own clone.** Almost every script writes into the tree it runs in:
   `build/`, `hardware/`, `hardware/checks/`, `docs/`, `sim/*/out/`, `mfg/release/`. Even reading the main tree
   with Python writes `__pycache__`. So, once:

   ```
   D=~/pcbs/CostasLink-FMC/design-reviews/<your directory>
   git clone -q --no-hardlinks ~/pcbs/CostasLink-FMC $D/project
   ln -s ~/pcbs/CostasLink-FMC/datasheets $D/project/datasheets     # read only: never write through the link
   mkdir -p $D/project/build $D/work
   cd $D/project && python3 gen/board.py --input                     # writes build/board_input.json, which the gates read
   ```

   - Then run everything from `$D/project`.
   - Your clone is yours to change: try a different part value, move a via, or run a gate on a modified board. Do it
     there, and say so in the report.
   - `build/` from the author's runs (the routed boards before repair, their logs) is not in the clone. The main
     tree's `build/` may be read; nothing there is needed.
5. **Layout of your directory:**

   | path | what goes there |
   |---|---|
   | `RUN.md` | who you are and what you reviewed |
   | `REPORT.md` | the review (section 6) |
   | `project/` | your clone (git-ignored in the main project) |
   | `work/` | your scripts, logs and small results, kept so a reader can re-run them |
   | `work/big/` | anything over 5 MB: field dumps, routed boards, Vivado runs (git-ignored) |
   | `patches/` | any fix you propose, as a `git diff` made in your clone, never applied to the main tree |

6. **Independence.** Do not read the other directories in `design-reviews/` until your report is written. A finding
   that two reviewers reach separately is worth more than one copied.

## 2. The machine (bell) and what is installed

bell is shared with other work, among it a drone project's long builds. It has 32 cores, 122 GB of memory and about
160 GB free on a disk that is 96 % full.

| tool | how to run it | what it is for here |
|---|---|---|
| **KiCad 10.0.7** (AppImage, extracted) | `~/.local/kicad10/AppDir/AppRun kicad-cli ...` (DRC, ERC, exports of gerbers, drill files, PDF, SVG, STEP, 3D renders); KiCad's Python with `pcbnew`: `~/.local/kicad10/AppDir/AppRun python3.11 script.py`. `python3 tools/kienv.py` prints both; the project's scripts find them themselves | reading and checking the board and the schematic. No GUI: work through `kicad-cli` and `pcbnew`. Do not call the AppImage's `usr/bin/python3.11` directly (it crashes on `import pcbnew`) |
| **The simulation environment**: Python 3.11 at `~/.local/micromamba/envs/em/bin/python` | openEMS 0.37 with CSXCAD 0.7 (3D FDTD field solves), scikit-rf 2.2 (S-parameters, Touchstone, cascades), NumPy 2.4, SciPy 1.17, matplotlib, pandas, shapely 2.2 (copper geometry), h5py, VTK, meshio, gmsh 4.15 (also the `gmsh` program) | the field solves (`sim/launch/`, `sim/xsec.py`), the as-laid RF extraction and cascade (`sim/aslaid/`), the rail resistances (`tools/rail_drop.py`), anything with S-parameters |
| **System Python 3.14** (`python3`) | NumPy 2.3, SciPy 1.16, matplotlib; no scikit-rf, shapely or openEMS | the generator and the gates: `python3 tools/final_checks.py` picks the right interpreter for each step |
| **Vivado 2022.1** | `~/Downloads/Xilinx/Vivado/2022.1/bin/vivado`; Zynq-7000 and Zynq UltraScale+ devices | `tools/fastpath_timing.py` places and routes the latency path on each carrier's FMC site and reads the pin-to-pin delays (`docs/research/FASTPATH_TIMING.md`). Heavy: run it only if a finding depends on it |
| **OSS CAD Suite**: Icarus Verilog, Verilator, Yosys | on the PATH | simulating `gateware/fastpath/fastpath.v` if needed |
| pdftotext, ImageMagick, Inkscape, OpenSCAD, Java | on the PATH | reading data sheets as text, looking at plots and renders |

**What is not installed:**
- no SPICE (ngspice, Xyce, LTspice), no Qucs;
- no Elmer, FastHenry or FastCap;
- no commercial field solver (HFSS, Sonnet, ADS, CST).

Write what you need in Python with what is here. `sim/ibis.py` reads IBIS models, and `sim/tx_line.py` is a pattern
for a lossy line driven by a step. Otherwise, say in the report what you could not check and with what tool you would.
**Install nothing**: no pip, conda, apt or downloaded binaries.

**The data sheets** are in `datasheets/` (git-ignored, so read them through your clone's link or the main tree):
- the vendor PDFs, by maker;
- `datasheets/txt/`: text copies, which the design's comments cite by line, e.g. `tlv3801.txt L316`;
- `datasheets/rf/sparams/`: the makers' S-parameter files;
- `datasheets/ibis/`: IBIS models.

`docs/DATASHEETS.md` is the index.

**Sharing the machine:**
- Run every job longer than a minute as `nice -n 19 ionice -c 3 ...`, on at most 6 cores (`OMP_NUM_THREADS=6`;
  openEMS's thread count likewise).
- Run one long job at a time.
- Write each background job's PID to `work/pids.txt`. Stop only your own jobs, by PID; never `pkill` or `killall`
  by name.
- Keep your directory under 20 GB, and delete what you no longer need.

**Run times**, to plan by:
| job | time |
|---|---|
| `tools/final_checks.py` (every release gate, on the board in `hardware/`) | about 12 minutes |
| `tools/drc.py` | 30 s |
| `sim/aslaid/cascade.py` | 1.5 minutes |
| the planned copper alone (`COSTASLINK_PLANNED=1 COSTASLINK_OUT=build/<name> python3 gen/board.py`) | about 5 minutes |
| a full route from scratch (`COSTASLINK_OUT=build/<name> python3 gen/board.py`) | about 3 hours, and it needs a new hand repair afterwards (below) |
| an openEMS solve of the end launch | 1 to 2 hours |

Run a long job only when a finding depends on it.

**The network.** You may read public pages: data sheets, application notes, JLCPCB's catalogue. `tools/jlc_api.py`
queries JLCPCB's stock and sends only part numbers. Send nothing of this project to any outside service: no
uploaded files, no design pasted into a web form, a pastebin or an issue tracker.

## 3. The board

**CostasLink-FMC rev B** is an eight-layer FMC LPC mezzanine module for a low-latency radio link used in quantum
position-verification experiments. "Rev A" is its predecessor, CostasLink-PYNQ-Z2 (`~/pcbs/CostasLink-PYNQ-Z2`), which
was built and measured; much of rev B answers what rev A taught (rev A's `bringup/`, `docs/NEXT_BOARD_PLAN.md` and
`sim/aslaid/REPORT.md`; this project's `docs/REVA_ROWS.md`).

**The physical board:**
- 168 × 68.5 mm: the FMC module's width, lengthened with an overhang (I/O option "D+2", `docs/IO_OPTIONS.md`).
- About 830 parts, half of them on the back, assembled by JLCPCB.
- JLCPCB's JLC08161H-7628 stack (`gen/stack.py`): F / ground / signals / ground / supplies / signals / ground / B,
  outer copper 1 oz, inner 0.5 oz.
- Vias 0.45/0.25 mm, filled and capped.

**What is on it:**
- **The radio:** one receiver and one transmitter at 5 to 6 GHz (5.8 GHz by design).
  - Two MAX2871 synthesizers.
  - An ADL5380 I/Q demodulator, then THS4541 drivers into TLV3801 window comparators on I and Q, with DAC
    thresholds, and an 80 MS/s AD9251 ADC.
  - An ADL5375 I/Q modulator driven from the FPGA's LVDS through a resistor network.
  - Mini-Circuits PMA3 amplifiers and PE43711 step attenuators.
  - AD8317 detectors and a self-test switch.
  - Bias tees to power mast units up the antenna coax.
- **The carrier loop:** closed in the FPGA through a VCXO and a DAC, with an analog loop fitted as the fallback. A
  TCXO, REF IN through a single-threshold front end, and REF OUT.
- **The experiment's I/O (D+2):**
  - Seven single-threshold inputs, IN0 to IN6; IN2 is the 1 pps. Each is a TLV3801 on ±2.5 V with a DAC
    threshold and hysteresis set by resistors, and a 50 ohm or AC termination chosen by software.
  - Six single-ended outputs, OUT0 to OUT5. Each is a level translator into an LMG1025 gate driver, then 2 ohm to
    an SMA jack, on their own 5 V regulator.
- **Power and housekeeping:** two bucks, then a low-dropout regulator beside each load; eFuses; a −2.5 V charge
  pump; I/O expanders; the identity EEPROM; a fan header.
- **Where it plugs in:** a ZCU102, ZC706 or ZedBoard (`gateware/constraints/`).

**Where it stands:**
- The board in `hardware/CostasLink-FMC.kicad_pcb` is a generated route (`build/d2r6`) plus hand repairs
  (`tools/hand_repair.py`, eight groups of ops: re-laid runs, feeders, return vias).
- Every release gate is met but one, C5: the receive chain as laid is 1.7 dB short of the makers' own circuits at
  5.20 GHz (`docs/DESIGN_NOTES.md` 19.1, "C5, searched"; 19.9 has the gates' table).
- It has not been ordered. A collaborator is to buy two assembled boards from JLCPCB.

**Where things are** (in the project root):
- **The specification and its reasons:**
  - `PLAN.md`, `docs/DESIGN_NOTES.md` (sections 8 and 9 the I/O; 10 the power tree; 19 what rev B changed; 19.9 and
    19.10 the latest);
  - `docs/INTERFACES.md`, `docs/SYNCHRONIZATION.md`, `docs/IO_OPTIONS.md`, `docs/OPTICS_IO.md`, `docs/ROOF_AND_LAB.md`,
    `docs/EXPERIMENT_SETUP.md`, `docs/BRINGUP.md`;
  - `docs/research/*.md`: FMC facts, carrier pin maps, the latency estimate, bands and antennas, the facts read from
    the data sheets, the parts surveys;
  - `CLAUDE_CODE_CHAT.md`: every request and decision, in order.
- **The circuit as code:**
  - `gen/blocks.py` and `gen/blocks2.py` (every block); `gen/lib.py` (part types);
  - `gen/parts/*.json` (each IC's pins and limits, transcribed from its data sheet);
  - `gen/model.py` (the rules checked in seven power states; `python3 gen/build_model.py` writes
    `docs/MODEL_CHECKS.md`);
  - `gen/passives.json` (each passive's JLCPCB part and why).
- **The schematic:**
  - It is drawn from the model by programs: `gen/sheet_*.py`, with `gen/sch.py` and `gen/draw.py`, which compares
    KiCad's netlist with the model pin by pin (`docs/SCHEMATIC_CHECKS.md`).
  - The sheets are `hardware/*.kicad_sch`, and the PDF is `docs/images/CostasLink-FMC_schematic.pdf`.
- **The board is generated:**
  - `gen/floorplan.py`: anchors and hand-placed cells round each chip;
  - `gen/fastpath.py`: the differential pairs and the latency path, laid before routing;
  - `gen/board.py` and `gen/chip_place.py`: placement;
  - `gen/copper.py`: all planned copper: launches, RF runs, fences, fan-out, stitching, fills;
  - `gen/router.py` and `gen/routing.py`: the grid router;
  - `gen/project.py`: the design rules and the `.kicad_dru`;
  - the input pairs: `tools/one_pair.py`, `tools/plan_input_pairs.py`, `gen/input_pairs.json`;
  - the repairs: `tools/hand_repair.py`, found with `tools/one_net.py`.
- **The gates:**
  - `tools/final_checks.py` runs them all in order. Each gate has its own script in `tools/`: `drc.py`,
    `thin_joins.py`, `parity_check.py`, `detour_check.py`, `rf_width.py`, `ref_plane.py`, `ref_clear.py`,
    `pin_distance.py`, `cell_pads.py`, `fastpath_lengths.py`, `pair_check.py`, `via_in_pad.py`, `mask_dams.py`,
    `silk_marks.py`, `rail_drop.py`, `models3d.py`, `page_fit.py`, `sch_text_check.py`.
  - Outside the gates: `tools/path_walk.py` (walk the netlist from a pin), `tools/pin_walls.py` (what stands round
    a pin), `tools/loop_pickup.py`, `tools/render_pcb.py`.
- **The simulations** (`docs/SIMULATION_PLAN.md` lists them with their results):
  - `sim/xsec.py`: the 50 ohm line;
  - `sim/launch/`: openEMS, the end-launch SMA;
  - `sim/aslaid/`: the as-laid RF extraction and the chains whole;
  - `sim/tx_drive.py`, `sim/tx_line.py`, `sim/ibis.py`, `sim/clk_edge.py`;
  - `sim/loop_filter_pickup.py`, `sim/loop_tolerance.py`, `sim/supply_spurs.py`, `sim/thermal.py`;
  - `sim/lock/carrier_loop.py`: the carrier loop.
- **The order:**
  - `mfg/make_release.py` writes `mfg/release/`: gerbers, BOM, CPL, `PLACEMENT_CHECKS.txt`, `CODE_CHECK.txt`,
    `FOOTPRINT_CHECK.txt`. It is not in git, so run it in your clone.
  - `docs/ORDER_NOTES.md` has the order page's options and the stock to check before paying.
  - `mfg/cost_estimate.py` estimates the cost.
- **The group's rules for every board:** `~/OpticsPCBs/CLAUDE_PCB.md`. Use it as a checklist, and say where this
  board breaks one of its rules.

## 4. What to review

The order is close. The most valuable finding is one that would stop the first two boards working, stop them
being built, or damage a part or a carrier. Spend your effort in that order. If you can run sub-agents, the areas
below split cleanly among them.

**A. New since the last outside look: check these first.**
1. **The overhang.** The module is 168 mm long. Check it, its standoffs (`gen/floorplan.py` HOLES_OVER and H7, the
   third in the middle of the overhang; `docs/BRINGUP.md` section 2) and its tallest parts against each carrier's
   FMC site and the parts around it:
   - ZCU102 (HPC0, HPC1), ZC706 (HPC, LPC) and ZedBoard;
   - `docs/research/FMC_FACTS.md`, `CARRIER_PIN_MAPS.md`, `docs/TO_FETCH.md`.

   Does it fit on each, and is it held?
2. **The D+2 inputs** (`gen/blocks2.py`, the inputs block; `gen/sheet_inputs.py`; DESIGN_NOTES 8):
   - the two 24.9 ohm 0805s;
   - the FET that switches the 50 ohm termination, on at power-up;
   - the 1 nF X7R AC termination;
   - the BAV99 clamps to ±2.5 V;
   - the threshold's range (−1.0 to +2.0 V at the pin);
   - the hysteresis (3.3 kohm from OUT+ into IN+ against 100 ohm, said to give 10 mV);
   - the TLV3801's power-up with `CMP_EN`;
   - what a cable charged to some volts, or a detector's pulse at its largest, does to each part;
   - the LVDS outputs into the FMC.
3. **The outputs** (`gen/blocks2.py` outputs; `gen/sheet_outputs.py`):
   - the LMG1025 through 2 ohm into a 50 ohm cable: reflections, the source match, an open or shorted cable;
   - each driver's dissipation at the highest repetition rate the experiment could use;
   - ESD at the jack;
   - the drivers' 5 V regulator.
4. **The hand repairs** (`tools/hand_repair.py` and its docstring; DESIGN_NOTES 19.9).
   - Read every op against the board: a re-laid run, a feeder, a return via. Did any leave a stub, an
     unconnected island, a run too thin for its current, or a pair's guard broken?
   - MAST_RX_EN was re-laid 174 mm round the board: does anything mind?
5. **Two gates corrected on 2026-12-16:**
   - `tools/rail_drop.py` now gives each island of a pour its own node. Is it now right? Is a rail's worst pin
     really where it says?
   - `tools/pair_check.py` gives the jacks' pulse lines a fast net's 2.5 mm to a ground via. Jason accepted this;
     challenge it only with a number.
6. **The synthesizers' loop filters with 5 % C0G** capacitors (DESIGN_NOTES 19.10, `sim/loop_tolerance.py`):
   - re-derive the loop from the MAX2871's data sheet: the charge-pump current from RSET and the CP code, the VCO
     gain over its bands, the phase detector's frequency;
   - is 47 degrees at the worst corner enough?
7. **The 12 V budget.** `docs/MODEL_CHECKS.md` puts the typical draw from the FMC's 12P0V at 974 mA, 11.7 W, with
   an 80 mA fan. The connector allows 1 A, and the standard 10 W for a module.
   - What is the maximum, with the D+2 parts, the PA at full drive and the outputs switching?
   - What does each carrier really supply?
   - What would bring it inside?

**B. The concept and its numbers.**
- The latency from RX jack to TX jack, estimated at 9 to 10 ns (`docs/research/LATENCY_ESTIMATE.md`; the routed
  copper is 1.83 ns, `tools/fastpath_lengths.py`). Add it up yourself from the parts' delays, the copper and
  Vivado's figures. Which single change would take the most off?
- The link budget at the planned ranges; the decision SNR and the false-event rate; the transmitter's leak into
  its own receiver (DESIGN_NOTES 19.3).
- The LO polarity swap (`gen/blocks2.py` synth): is anything downstream sensitive to the absolute sign?
- `docs/EXPERIMENT_SETUP.md`: is anything wrong, missing or unsafe?

**C. The circuit against the data sheets.** For each part:
- every pin against the data sheet's pin table and application circuit;
- every absolute maximum and operating condition in every power state: the seven in `gen/model.py`, power-up order,
  the carrier's VADJ at 1.8 or 2.5 V, hot-plug, a cable's charge at a jack;
- back-powering: a part whose supply is off while something drives its pins;
- logic levels across each interface;
- the passives' values against the data sheet's formulas;
- decoupling against the layout guidance.

Read the data sheet itself, not only `gen/parts/*.json` or `docs/research/APPLICATION_FACTS_*.md`.
`docs/research/PART_QUESTIONS_2.md` and `PART_WITNESSES.md`: were their questions closed correctly?

**D. The FMC side and the connectors.**
- The pinout against VITA 57.1 and each carrier's pin map and bank voltage (`gen/fmc_pins.py`, `tools/fmc_carriers.py`,
  `docs/INTERFACES.md`, the constraint files).
- The connector's land pattern and stencil.
- The end-launch SMAs: the slot against the board's thickness, the pads on both faces, assembly.
- The vertical SMAs' spacing for a torque wrench, and the DC jack.
- Each footprint against its maker's drawing.

**E. Layout, DRC and the order package.**
- Run `tools/drc.py` and read every violation and unconnected item. Are the rules (`gen/project.py`, the `.kicad_dru`)
  right for JLCPCB's eight-layer process? Does any rule hide a real problem?
- The latency path's nets one by one on the copper:
  - the driver and its impedance;
  - each branch and tap, and where it stands on the net;
  - whether the net is terminated, source-matched or neither, and its vias.
- Placement by function: what stands beside each sensitive node. Consider the bucks and their inductors, the charge
  pump, the 80 MHz ADC clock, the 25 MHz references, the VCXO's control, the loop filters (`tools/loop_pickup.py`).
- The gerbers, drill files and paste against the board. The BOM's codes against each part's value, package and
  voltage rating. The CPL's rotations and sides (`mfg/jlc_rotation.py`, `PLACEMENT_CHECKS.txt`). The order options
  in `docs/ORDER_NOTES.md`.
- The silkscreen: pin 1 and polarity marks that can be read (`tools/silk_marks.py`), jack names.
- Are there gates that cannot see a fault of the kind they are for? Three such blind gates were found and mended on
  this board. Is any check script in `tools/` or `sim/` not run by `tools/final_checks.py`?

**F. RF layout and the simulations.**
- The 50 ohm line (`sim/xsec.py`): reproduce it by an independent method, and check the stack's numbers against
  `docs/research/JLC_8LAYER_STACK.md`.
- The end launch (`sim/launch/endlaunch.py`, DESIGN_NOTES 17.5). Check:
  - the model's geometry against the footprint and the connector's drawing;
  - the mesh, the ports, the boundaries and convergence.
- The as-laid extraction and cascade (`sim/aslaid/`):
  - which device models could move the answer by a decibel or more;
  - whether the routing took any RF line's coplanar ground away;
  - is C5, "recorded, not fixed", the right call, and what would fix it?
- `CLAUDE_PCB.md` section 14's RF layout rules, measured on the board.

**G. Power, thermal and isolation.**
- `tools/rail_drop.py` (under the simulation environment's Python) against each regulator's and load's margins.
- The bucks' switching frequencies against the RF and the ADC; the low-dropout regulators' rejection there; the
  ferrites' resonances (`sim/aslaid/pdn.py`).
- The PA's, regulators' and drivers' dissipation at the worst ambient: a roof enclosure is planned
  (`docs/ROOF_AND_LAB.md`).
- Isolation from transmit to receive through the supplies and the pours.

## 5. Ground rules

1. **Check, do not trust.** A document that says "checked" or "passes" makes a claim. Re-derive each number that
   matters from the data sheet, a hand calculation or a re-run, and say which.
2. **Every finding carries:**
   - **severity:** **blocker** (the board will not work, cannot be built, or damages a part or a carrier),
     **major** (a specification missed or a part stressed), **minor** (margin or quality) or **note**;
   - **confidence:** **verified** (you reproduced it), **likely** (strong evidence, not reproduced) or **suspected**;
   - **the evidence:** file and line, data-sheet page and table, or your own number with how you got it;
   - **the smallest change that fixes it:** in the generator (`gen/`), a part value, or the order.
3. **Choices made on purpose** are recorded with their reasons in `PLAN.md`, `docs/DESIGN_NOTES.md` and
   `CLAUDE_CODE_CHAT.md`. Challenge one only with evidence that the reason is wrong or the cost too high.
4. **No style comments** on naming, wording or code layout, unless they hide an error.
5. **Say what you did not check**, and why.

## 6. The report: `REPORT.md` in your directory

1. **The verdict, in at most ten lines:** order as it is, order after the listed fixes, or do not order. Then the
   three findings that matter most.
2. **The findings table:** id, severity, confidence, area (A to G above), title, evidence, fix. Blockers first.
3. **What you checked and found sound**, so that a reader knows your coverage.
4. **What you could not check, and why** (a tool not installed, a data sheet missing, time).
5. **How to reproduce:** the commands you ran, in order. Each script you wrote is in `work/` and named in the
   report; each proposed fix is in `patches/`.

When the report is written, add the time you finished to `RUN.md`. Then stop: do not start a second pass, and do
not change files outside your directory to tidy up.
