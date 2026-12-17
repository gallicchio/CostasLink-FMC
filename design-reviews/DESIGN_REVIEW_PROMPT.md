# Design review of CostasLink-FMC rev B, round 1: the brief for a reviewing model

**Only files count. Nothing you say in the chat will be read or kept: your review exists only if it is a file in
your own directory. Making that directory and writing into it is required. It is not a change to the project.**

Your report is `~/pcbs/CostasLink-FMC/design-reviews/<your directory>/REPORT.md` (section 1 says how to name the
directory).
- Write the report's skeleton first: the headings of section 9, a provisional verdict and an empty findings
  table.
- Then fill it in as you go, so that a review cut short still leaves something. **Write each finding into the
  table and section 3 the moment it is verified, before starting the next check.** A run can end at any moment
  (round 1: two of four reviewers were stopped by the account's quota; one had written every finding as it went
  and kept them, the other had written none and left nothing).

This brief is for one model working as an agent on the machine **bell**, with a shell and file access, started in
`~/pcbs/CostasLink-FMC`. It covers the **FMC card only**: not the carrier (CostasLink-Kria, which has no board yet),
and not rev A except as evidence. Written 2026-12-16, following `~/OpticsPCBs/CLAUDE_PCB.md`'s rules for outside
reviews. `design-reviews/README.md` indexes the rounds.

---

## 1. Your directory, and the only place you write

1. **Name it** `design-reviews/<YYYY-MM-DD>_<Model-Version>/`:
   - today's date, then your model's name and version, e.g. `2026-12-16_Claude-Opus-5.5`;
   - letters, digits, dots, hyphens and underscores only;
   - use the name and version that the person who started you gave you. If you were not told, write what you
     believe you are, and say in `RUN.md` that it was not confirmed;
   - if the directory exists already, add `_r2`, `_r3` and so on. Never write into a directory you did not make,
     unless the person who started you made it for you and named it in your instructions: then it is yours, and you
     skip this step (`design-reviews/start_reviewer.sh` does that, and runs you in a sandbox in which it is the only
     place you can write).
2. **Write `RUN.md` first:**
   - your model's name and version, and how you know them;
   - the program that runs you, and any setting you know, such as the reasoning effort;
   - the start time;
   - the commit you review: `git -C <your clone> log -1 --format='%h %ci %s'`.
3. **Every file you create or change is inside your directory.** Everything else on the machine is read-only:
   - this project, the rev A project `~/pcbs/CostasLink-PYNQ-Z2` and `~/OpticsPCBs`;
   - the other reviewers' directories;
   - your home directory's settings.

   In the main project, run no `git` command that writes (commit, checkout, stash, branch, reset, pull, push), and
   make no edits and no new files. Your scratch space is inside your directory too, not `/tmp`.
4. **Run the project's scripts only in your own clone.** They write into the tree they run in (the table in section
   2 says what each one writes). Even reading the main tree with Python writes `__pycache__`. Set up once (tested on
   2026-12-16):

   ```
   D=~/pcbs/CostasLink-FMC/design-reviews/<your directory>
   git clone -q --no-hardlinks ~/pcbs/CostasLink-FMC $D/project
   ln -s ~/pcbs/CostasLink-FMC/datasheets $D/project/datasheets     # read only: never write through the link
   mkdir -p $D/project/build $D/work/big/tmp
   export TMPDIR=$D/work/big/tmp                                    # the solvers' scratch stays in your directory
   cd $D/project && python3 gen/board.py --input                     # build/board_input.json, which the gates read
   ```

   - Run everything from `$D/project`, with `TMPDIR` set in every shell.
   - The clone is yours to change: try a part value, move a via, run a gate on a modified board. Say so in the
     report.
   - `git -C $D/project status` shows what a run rewrote.
   - The author's `build/` (the unrepaired routes and their logs) is not in the clone. It may be read in the main
     tree; nothing there is needed.
5. **The layout of your directory:**

   | path | what goes there |
   |---|---|
   | `RUN.md` | who you are, what you reviewed, when |
   | `REPORT.md` | the review (section 9) |
   | `project/` | your clone (git-ignored in the main project) |
   | `work/` | your scripts, logs and small results, kept so that a reader can re-run them |
   | `work/big/` | anything over 5 MB: field dumps, routed boards, Vivado runs, `TMPDIR` (git-ignored) |
   | `patches/` | each fix you propose, as a `git diff` made in your clone, never applied to the main tree |

6. **Your directory will be published** (the repository is public). Put in it no data sheet text, no page images
   and no crops of the makers' documents: cite the page and the table instead. Write paths as `~/...`, not in full,
   and include nobody's personal details.
7. **Stay independent.** Do not read the other directories in `design-reviews/` until your report is written. A
   finding that two reviewers reach separately is worth more than one copied.
8. **The project may move on while you work.** Review your clone's commit. The author changes no board or circuit
   file while a round runs: fixes wait until the round is reconciled.

## 2. The machine (bell), its tools, and what each command writes

bell is shared with other work, among it a drone project's long builds. It has 32 cores, 122 GB of memory and about
160 GB free on a disk that is 96 % full.

| tool | how to run it | for |
|---|---|---|
| **KiCad 10.0.7** (an extracted AppImage) | `~/.local/kicad10/AppDir/AppRun kicad-cli ...` (DRC, ERC, gerbers, drill files, PDF, SVG, STEP, 3D renders); KiCad's Python with `pcbnew`: `~/.local/kicad10/AppDir/AppRun python3.11 script.py`. `python3 tools/kienv.py` prints both, and the project's scripts find them | the board and the schematic. There is no GUI: work through `kicad-cli` and `pcbnew`. Do not call the AppImage's `usr/bin/python3.11` directly (it crashes on `import pcbnew`) |
| **The simulation environment**: Python 3.11 at `~/.local/micromamba/envs/em/bin/python` (written `EM` below) | openEMS 0.37 with CSXCAD 0.7 (3D FDTD), scikit-rf 2.2 (S-parameters, Touchstone), NumPy 2.4, SciPy 1.17, matplotlib, pandas, shapely 2.2 (copper geometry), h5py, VTK, meshio, gmsh 4.15 (also the `gmsh` program) | field solves, the as-laid RF chains, the rails' resistance, anything with S-parameters |
| **System Python 3.14** (`python3`) | NumPy 2.3, SciPy 1.16, matplotlib; no scikit-rf, shapely or openEMS | the generator and the gates. `tools/final_checks.py` picks the right interpreter for each step |
| **Vivado 2022.1** | `~/Downloads/Xilinx/Vivado/2022.1/bin/vivado`, with the Zynq-7000 and Zynq UltraScale+ devices | the latency path placed and routed on each carrier's FMC site. Heavy |
| **OSS CAD Suite**: Icarus Verilog, Verilator, Yosys | on the PATH | `gateware/fastpath/fastpath.v` |
| pdftotext, ImageMagick, Inkscape, OpenSCAD, Java | on the PATH | data sheets as text; looking at plots and renders |

**Not installed:**
- no SPICE (ngspice, Xyce, LTspice) and no Qucs;
- no Elmer, FastHenry or FastCap;
- no commercial field solver (HFSS, Sonnet, ADS, CST).

Write what you need in Python with what is here: `sim/ibis.py` reads IBIS models, and `sim/tx_line.py` is a pattern
for a lossy line driven by a step. Otherwise say what you could not check, and with what tool you would.
**Install nothing**: no pip, conda, apt, or downloaded programs.

**What each command writes** (all inside your clone), and how long it takes:

| command | writes | time |
|---|---|---|
| `python3 gen/board.py --input` | `build/board_input.json` | seconds |
| `python3 build.py` (carrier pin maps, interface, the model's rules in seven power states, the wired-fault tests, the schematic drawn and read back) | `docs/MODEL_CHECKS.md`, `docs/SCHEMATIC_CHECKS.md`, `docs/INTERFACES.md`, `docs/research/{CARRIER_PIN_MAPS,TX_DRIVE,PARTS_SURVEY_JLC}.md`, `gateware/constraints/*.xdc`, `hardware/*.kicad_sch`, `hardware/checks/{erc.json,netlist.net}`, `docs/images/CostasLink-FMC_schematic.pdf`, `build/*.json` | minutes |
| `python3 tools/final_checks.py [board]` (every release gate, in order; with a board argument, copies it into `hardware/` first) | all of the above, `hardware/CostasLink-FMC.kicad_pcb`, `hardware/checks/*.json`, `hardware/pin_distance.json`, `sim/aslaid/out/`, `mfg/release/` | about 12 minutes |
| `python3 tools/drc.py` | `hardware/checks/drc.json` | 30 s |
| `python3 tools/pair_check.py`, `python3 tools/fastpath_lengths.py` | `hardware/checks/pairs.json`, `hardware/checks/fastpath_lengths.json` | seconds |
| `python3 tools/pair_polarity.py`, `EM tools/rail_drop.py`, `python3 sim/budget_max.py`, `python3 sim/loop_tolerance.py` | nothing: they print | seconds to a minute |
| `EM sim/aslaid/cascade.py` | `sim/aslaid/out/cascade.json` | 1.5 minutes |
| `python3 mfg/make_release.py` | `mfg/release/`: gerbers, BOM, CPL, `PLACEMENT_CHECKS.txt`, `CODE_CHECK.txt`, `FOOTPRINT_CHECK.txt` (asks JLCPCB's catalogue for stock) | a few minutes |
| `python3 tools/render_pcb.py`, `python3 docs/readme_figures.py` | `build/view/`, `docs/images/` | minutes |
| `COSTASLINK_PLANNED=1 COSTASLINK_OUT=build/<name> python3 gen/board.py` (the planned copper only) | `build/<name>/` | about 5 minutes |
| `COSTASLINK_OUT=build/<name> python3 gen/board.py` (a route from scratch: the board in `hardware/` also needed `tools/hand_repair.py`, written for that one route) | `build/<name>/` | about 3 hours |
| `EM sim/launch/endlaunch.py` (openEMS, the end-launch SMA) | `sim/launch/el_*.npz`, and its scratch in `TMPDIR` | 1 to 2 hours |
| `python3 tools/fastpath_timing.py` (Vivado) | `gateware/constraints/`, a run folder | long |

**Sharing the machine:**
- Run every job that takes longer than a minute as `nice -n 19 ionice -c 3 ...`, on at most 6 cores
  (`OMP_NUM_THREADS=6`; openEMS's thread count likewise). Run one long job at a time, and only when a finding
  depends on it.
- Write each background job's PID to `work/pids.txt`. Stop only your own, by PID: never `pkill` or `killall` by
  name.
- Keep your directory under 20 GB.

**The data sheets** are in `datasheets/` (git-ignored; through your clone's link):
- the makers' PDFs;
- `datasheets/txt/`: text copies, which the design's comments cite by line (e.g. `tlv3801.txt L316`);
- `datasheets/rf/sparams/`: the makers' S-parameter files;
- `datasheets/ibis/`: IBIS models.

`docs/DATASHEETS.md` indexes them.

**The network.** You may read public pages: data sheets, application notes, JLCPCB's catalogue (`tools/jlc_api.py`
sends only part numbers). Send nothing of this project to any outside service: no uploads, and no design pasted
into a form, a pastebin or an issue tracker.

## 3. The board, and the claim to break

**CostasLink-FMC rev B** is an eight-layer FMC LPC mezzanine module: a low-latency radio link for quantum
position-verification experiments. "Rev A" is its predecessor, CostasLink-PYNQ-Z2 (`~/pcbs/CostasLink-PYNQ-Z2`), which
was built and measured. Much of rev B answers what rev A taught: rev A's `bringup/`, `docs/NEXT_BOARD_PLAN.md` and
`sim/aslaid/REPORT.md`; this project's `docs/REVA_ROWS.md`.

**The physical board:**
- 168 × 68.5 mm: 76.5 mm on the carrier, 91.5 mm beyond its edge for the jacks (I/O option D+2,
  `docs/IO_OPTIONS.md`).
- About 830 parts, about 410 of them on the back. Assembled by JLCPCB.
- JLCPCB's JLC08161H-7628 stack (`gen/stack.py`): F / ground / signals / ground / supplies / signals / ground / B.
  Outer copper 1 oz, inner 0.5 oz. Vias 0.45/0.25 mm, filled and capped.

**What is on it:**
- **The radio:** one receiver and one transmitter at 5 to 6 GHz.
  - Two MAX2871 synthesizers.
  - The receive path: an ADL5380 I/Q demodulator, THS4541 amplifiers, TLV3801 window comparators on I and Q with
    DAC thresholds, and an 80 MS/s AD9251 ADC.
  - The transmit path: an ADL5375 I/Q modulator, driven from the FPGA's LVDS through a resistor network.
  - Mini-Circuits PMA3 amplifiers, PE43711 attenuators, AD8317 detectors, a self-test switch.
  - Bias tees on the antenna jacks.
- **The carrier loop** is closed in the FPGA through a VCXO and a DAC, with a TCXO, REF IN and REF OUT.
- **Seven single-threshold inputs** (IN0 to IN6; IN2 is the 1 pps). Each is a TLV3801 on ±2.5 V with a DAC
  threshold, hysteresis set by resistors, and a 50 ohm or AC termination chosen by software.
- **Six single-ended outputs** (OUT0 to OUT5). Each is a level translator into an LMG1025 driver, 2 ohm and an SMA,
  on their own 5 V regulator.
- **Power:** two bucks, a low-dropout regulator by each load, eFuses, and a −2.5 V charge pump.
- **Housekeeping:** I/O expanders, the identity EEPROM, a fan header.
- **The carriers it plugs into:** ZCU102, ZC706 and ZedBoard (`gateware/constraints/`).

**The claim to break.** Order two boards from `mfg/release/`, as `mfg/make_release.py` writes it from your
clone's commit, assembled by JLCPCB. The claim is that:
1. They power up on a ZCU102, ZC706 or ZedBoard without harm to the card or the carrier.
2. Every chip's supply pins are inside the data sheet's range in every power state, and every pair arrives the
   right way round.
3. They meet the README's numbers:
   - receive gain 35.6 dB and transmit gain 34.0 dB at 5.8 GHz, as laid;
   - the antenna jacks' return loss 23.1 dB or better from 4.9 to 6.0 GHz;
   - the turnaround from RX jack to TX jack about 9 to 10 ns, 1.83 ns of it the routed copper;
   - the carrier locked in 0.8 to 1.5 ms;
   - 974 mA typical from the carrier's 12 V with the fan.
4. The inputs and outputs work as `docs/OPTICS_IO.md` says.
5. Nothing blocks the order.

Every release gate (`tools/final_checks.py`) is met but one, C5: the receive chain is 1.7 dB short of the makers'
circuits at 5.20 GHz. The board in `hardware/` is a generated route (`build/d2r6`) with hand repairs
(`tools/hand_repair.py`). Its copper has not changed since commit d8edd77.

## 4. What every reviewer must do

These four are the faults that LLM reviews have missed before, and they were plain in the netlist and the data
sheets. Do all four, from the data sheets themselves, and put the tables in the report (section 9, part 5).
1. **Every power pin of every IC, by voltage.** For each IC, write a table:
   - pin number, and the data sheet's pin name;
   - the range the pin needs, with the data sheet's page and table;
   - the rail on the pin (from the netlist, `hardware/checks/netlist.net`, or the model);
   - the rail's range, and the verdict.

   Cover every VCC, VDD, VIO, AVDD, DVDD, VREF and bias pin, every regulator input and output, and every pin that
   an internal regulator feeds. A pin that the project's part file (`gen/parts/*.json`) does not list is a finding
   in itself.
2. **Every pair's polarity, connector to chip.** Follow every differential pair by pin function through every part
   in its path, using the data sheets' internal pairing for arrays, translators and switches: the FMC's LVDS
   pairs, the clock pairs, the demodulator's I and Q, the ADC's inputs and the two LOs. Some swaps are on purpose
   and documented (`tools/pair_polarity.py`'s list; the LOs in `gen/blocks2.py` synth): confirm each one, and say
   what depends on its sign.
3. **The FMC connector against VITA 57.1, from the placed pads.** Work out where pin A1 is and the order of the rows
   and columns, as seen in the standard's own figure (state its viewpoint), from the pad coordinates and the
   footprint's rotation and side (`J101`, on the back). Do the same for the end-launch and vertical SMAs, and the DC
   jack, against their makers' drawings.
4. **The parts not fitted, both ways.** Seven RF trim capacitors are DNP: C775, C860, C861, C862, C870, C871 and
   C872. Check the board with them off, and with each fitted. The model's rules skip DNP parts.

## 5. What has been checked already, and what has only been read

A claim of "checked" names its script and its output. Re-run what matters to your findings.

**Checked by a script** (all run by `tools/final_checks.py`):

| what | script | its output |
|---|---|---|
| DRC: no violation, nothing unconnected | `tools/drc.py` | `hardware/checks/drc.json` |
| the schematic against the model, pin by pin; ERC | `gen/draw.py` (in `build.py`) | `docs/SCHEMATIC_CHECKS.md`, `hardware/checks/erc.json` |
| the board against the schematic | `tools/parity_check.py` | printed |
| the supply pins each part file declares, against its range and absolute maximum in seven power states; logic levels; back-powering by the sources the model knows of | `gen/build_model.py` (rules in `gen/model.py`) | `docs/MODEL_CHECKS.md` |
| those rules, against twelve wired faults | `tests/test_model.py` | printed |
| each part file's pins and limits, against a second transcription | `tools/compare_parts.py` | printed |
| the FMC's pairs, connector to chip pin, through series parts | `tools/pair_polarity.py` | printed (it reads the model, not the board) |
| every pair laid as a pair; a ground via by every fast via | `tools/pair_check.py` | `hardware/checks/pairs.json` |
| the latency path's copper | `tools/fastpath_lengths.py` | `hardware/checks/fastpath_lengths.json` |
| the rails' resistance, source to each load pin | `tools/rail_drop.py` | printed |
| the RF chains whole, as laid (the one gate not met) | `sim/aslaid/cascade.py` | `sim/aslaid/out/cascade.json` |
| each footprint against JLCPCB's land pattern; codes and stock; the CPL's rotations | `mfg/make_release.py` | `mfg/release/FOOTPRINT_CHECK.txt`, `CODE_CHECK.txt`, `PLACEMENT_CHECKS.txt` |
| bypass, feedback and switch-node parts at their pins | `tools/pin_distance.py` | `hardware/pin_distance.json` |
| the loop filters' neighbours, and an edge's effect on the LO | `tools/loop_pickup.py`, `sim/loop_filter_pickup.py` | `hardware/checks/loop_pickup.json`, `sim/loop_filter_pickup_result.json` |
| the end launches in the gerbers | `tools/launch_check.py` | `hardware/checks/launches.json` |
| the silkscreen's pin-1 and polarity marks; mask dams; vias in pads | `tools/silk_marks.py`, `tools/mask_dams.py`, `tools/via_in_pad.py` | `hardware/checks/silk_marks.json`; printed |

**Only read, or not checked by any script:**
- the part files against the data sheets themselves: two transcriptions are compared with each other, not with the
  page;
- the FMC connector's geometry against VITA 57.1, and every footprint against its maker's drawing (only JLCPCB's
  land pattern is compared);
- the DNP parts fitted;
- the polarity of the pairs that do not reach the FMC (the LOs, the demodulator's I and Q, the ADC's inputs);
- the fit of the 168 mm module on each carrier, and what holds the overhang;
- the 12 V maximum (`sim/budget_max.py` scales typical currents by each data sheet's maximum);
- thermal (`sim/thermal.py` is an estimate);
- the end launch's model geometry against the connector's drawing;
- what a cable charged to a few volts, or a misplaced scope clip, does at each jack.

## 6. Already known or decided: do not spend your time re-finding these

- **C5**, the chains toward 5.0 GHz (`docs/DESIGN_NOTES.md` 19.1, "C5, searched"). Challenge it with a fix, not a
  restatement.
- **The jacks' pulse lines** get a fast net's 2.5 mm to a ground via, not 5.8 GHz's 1.5 mm (`tools/pair_check.py`).
  Jason accepted this.
- **The 12 V draw** is over the standard's 10 W with the fan. A fully used card runs from its DC jack
  (`docs/DESIGN_NOTES.md` 10.2).
- **The LO polarity swap** is on purpose (`gen/blocks2.py` synth). So is the ADC's I on channel B, turned over
  (`docs/INTERFACES.md`).
- **The loop filters' 6.8 nF and 160 pF are C0G at 5 %**, for stock (DESIGN_NOTES 19.10).
- **The PA (U770) is nearly out of stock**: JLCPCB had 2 on 2026-12-16.
- **The copper layers carry no layer-number markers** (CLAUDE_PCB.md asks for them). The routed board has no spot
  clear on all eight layers, so they wait for the next route, which reserves one before placing.
- **The hand repairs** are in `tools/hand_repair.py`, eight groups, written for one route.
- Other choices with their reasons: `PLAN.md`, `docs/DESIGN_NOTES.md`, `CLAUDE_CODE_CHAT.md`. Challenge one only with
  evidence that its reason is wrong or its cost too high.

## 7. What to attack, by number: answer each by its number in the report

The order is close. The most valuable finding is one that would stop the first two boards working or being built,
or would damage a part or a carrier. Spend your effort in that order. If you can run sub-agents, the groups split
cleanly among them.

**A. New since the last outside look**
- **A1. The overhang.** Check the 168 mm module, its standoffs and its tallest parts against each carrier's FMC site
  and the parts around it: ZCU102 (HPC0, HPC1), ZC706 (HPC, LPC) and ZedBoard. Does it fit on each, and is it
  held?
  - Read `gen/floorplan.py` (HOLES_OVER, H7), `docs/BRINGUP.md` section 2, `docs/research/FMC_FACTS.md`,
    `CARRIER_PIN_MAPS.md` and `docs/TO_FETCH.md`.
- **A2. The inputs.**
  - The two 24.9 ohm 0805s, and the FET that switches the 50 ohm termination (on at power-up).
  - The 1 nF X7R AC termination, and the BAV99 clamps to ±2.5 V.
  - The threshold's range, −1.0 to +2.0 V at the pin.
  - The hysteresis: 3.3 kohm from OUT+ into IN+ against 100 ohm, said to give 10 mV. Re-derive it.
  - The comparators' power-up with `CMP_EN`.
  - A cable charged to some volts, or a detector's largest pulse.
  - Read `gen/blocks2.py` (the inputs block), `gen/sheet_inputs.py` and DESIGN_NOTES 8.
- **A3. The outputs.**
  - The LMG1025 through 2 ohm into a 50 ohm cable: reflections, and an open or shorted cable.
  - Each driver's dissipation at the highest repetition rate.
  - ESD at the jack, and the 5 V regulator.
  - Read `gen/blocks2.py` outputs, `gen/sheet_outputs.py` and DESIGN_NOTES 9.
- **A4. The hand repairs.** Read every op of `tools/hand_repair.py` against the board. Look for a stub, an island,
  a run too thin for its current, or a pair's guard broken. Does anything mind MAST_RX_EN's 174 mm detour?
  - Read DESIGN_NOTES 19.9.
- **A5. The two gates corrected on 2026-12-16.**
  - `tools/rail_drop.py` now gives each island of a pour its own node. Is it right now? Is each rail's worst pin
    where it says?
  - `tools/pair_check.py` gives the jacks' pulse lines a fast net's 2.5 mm to a ground via (section 6). Challenge
    it only with a number.
- **A6. The loop filters at 5 %.** Re-derive the loop from the MAX2871's data sheet: the charge-pump current from
  RSET and the CP code, the VCO gain over its bands, and the phase detector's frequency. Is 47 degrees at the worst corner enough?
  - Read `sim/loop_tolerance.py` and DESIGN_NOTES 19.10.
- **A7. The 12 V budget.** What is the maximum, with the outputs switching and the PA at full drive? What does each
  carrier really supply?
  - Read `docs/MODEL_CHECKS.md`, `sim/budget_max.py` and DESIGN_NOTES 10.2.

**B. The concept and its numbers**
- **B1. The turnaround, about 9 to 10 ns.** Add it up yourself from the parts' delays, the copper and Vivado's
  figures. Which single change would take the most off?
  - Read `docs/research/LATENCY_ESTIMATE.md` and `FASTPATH_TIMING.md`, and run `tools/fastpath_lengths.py`.
- **B2. The link budget:** the decision SNR, the false-event rate and the range table.
  - Read `docs/ROOF_AND_LAB.md` section 4 and `README.md`.
- **B3. The transmitter's leak into its own receiver.** Read DESIGN_NOTES 19.3.
- **B4. The experiment's set-up.** Is anything wrong, missing or unsafe? Read `docs/EXPERIMENT_SETUP.md` and
  `docs/SYNCHRONIZATION.md`.

**C. The circuit against the data sheets** (beyond section 4)
- **C1. RF and LO.** The synthesizers' references and outputs, the demodulator's input and LO drive, the
  modulator's drive levels (`docs/research/TX_DRIVE.md`, `sim/tx_drive.py`), the amplifiers' bias and supplies,
  the attenuators, the detectors, the bias tees.
- **C2. Baseband.** The THS4541s, the window comparators and their DACs, the ADC's input drive, clock and output
  mode, the LVDS into the FMC.
- **C3. Clocks.** The TCXO, the VCXO and its DAC, the clock buffer to the FMC, REF IN and REF OUT.
- **C4. Power.**
  - The bucks' switching frequency against the RF and the ADC.
  - Each regulator's dropout and noise at its real load.
  - The eFuses' settings, the charge pump, and sequencing and power-good.
- **C5. Interfaces.** The I/O expanders, the translators across VADJ at 1.8 and 2.5 V, I2C, the EEPROM.
- **C6. Each equation's values, asserted against the netlist:** gains, cut-offs, dividers, time constants and LED
  currents. Were `docs/research/PART_QUESTIONS_2.md` and `PART_WITNESSES.md` closed correctly?

**D. The FMC side and the connectors**
- **D1. The pinout** against VITA 57.1 and each carrier's pin map and bank voltage (`gen/fmc_pins.py`,
  `tools/fmc_carriers.py`, `docs/INTERFACES.md`, the constraint files).
- **D2. The connector's land pattern and stencil**, against Samtec's drawing.
- **D3. The end-launch SMAs.** The slot against the board's thickness, the pads on both faces, assembly
  (`gen/launch_geom.py`).
- **D4. The vertical SMAs' spacing for a torque wrench**, and the DC jack.

**E. Layout, DRC and the order package**
- **E1. DRC.** Run `tools/drc.py`. Are the rules (`gen/project.py`, the `.kicad_dru`) right for JLCPCB's eight-layer
  process, and does any rule or exception hide a real problem?
- **E2. The latency path's nets, one by one, on the copper.** For each: the driver's impedance, each branch and
  where it stands on the net, whether the net is terminated, source-matched or neither, and its vias
  (`gen/netclass.py`, `sim/tx_line.py`).
- **E3. Placement by function.** What stands beside each sensitive node: the bucks and their inductors, the
  charge pump, the 80 MHz ADC clock, the 25 MHz references, the VCXO's control, the loop filters
  (`tools/loop_pickup.py`, `tools/pin_walls.py`).
- **E4. The order package**, against the board: the gerbers, drill files and paste. The BOM's codes against each
  part's value, package and voltage rating. The CPL's rotations and sides, and the options in
  `docs/ORDER_NOTES.md`. Build it in your clone with `mfg/make_release.py`.
- **E5. The silkscreen.** Pin-1 and polarity marks a person can read in JLCPCB's preview; jack names and limits.
- **E6. Blind gates.** Is there a gate that cannot see a fault of the kind it is for? Three such were found and
  mended on this board. Is any check in `tools/` or `sim/` left out of `tools/final_checks.py`?

**F. RF layout and the simulations**
- **F1. The 50 ohm line.** Reproduce `sim/xsec.py` by another method, against `docs/research/JLC_8LAYER_STACK.md`.
- **F2. The end launch** (`sim/launch/endlaunch.py`, DESIGN_NOTES 17.5). The geometry against the footprint and the
  connector's drawing; the mesh, ports, boundaries and convergence.
- **F3. The as-laid extraction and cascade** (`sim/aslaid/`). Which device model could move the answer by a decibel?
  Did the routing take an RF line's coplanar ground away? What would fix C5?
- **F4. The RF layout rules** below (section 8), measured on the board.

**G. Power, thermal and isolation**
- **G1. Each rail's resistance and drop** against the regulator's and the load's margins (`EM tools/rail_drop.py`).
- **G2. The bucks' harmonics** against the regulators' rejection and the ferrites' resonances
  (`sim/aslaid/pdn.py`, `sim/supply_spurs.py`).
- **G3. Dissipation at the worst ambient.** The PA, the regulators and the output drivers. A roof enclosure is
  planned (`docs/ROOF_AND_LAB.md`, `sim/thermal.py`).
- **G4. Isolation from transmit to receive** through the supplies and the pours.

## 8. The group's rules, as checks

These come from `~/OpticsPCBs/CLAUDE_PCB.md`, the lessons of earlier boards. Say where this board breaks one.
1. **Each equation's inputs:** the data sheet's row at the operating frequency, the guaranteed minimum or maximum
   rather than the typical, and what the next stage really presents.
2. **Rate the part JLCPCB stocks** from its own data sheet, not from the famous maker's part of the same name.
3. **Check an RC at a chip's pin by its nets**: the capacitor on the pin's net, the resistor between the pin and
   the source. A box on the schematic proves nothing.
4. **Leave no input floating:** unused logic inputs, op-amp sections and ADC channels.
5. **A diode's symbol agrees with the part's anode and cathode.** No diode path conducts from one rail to another.
   No two rails of different voltage are joined through a bead, an inductor or 10 ohm or less.
6. **At every jack:** a shorted cable, a cable charged to a few volts, an instrument's ground clip in the wrong
   place. Work out each resistor's and each driver's power at the real current.
7. **Back-powering and power-up order:** a part whose supply is off while something drives its pins.
8. **The RF layout:**
   - a matching part on the pin's own pad;
   - a ground via at every shunt part's ground pad, and a bypass on each choke's cold end;
   - ground under every RF line on every layer it sees;
   - stitching within λ/20 near RF, and no supply under an RF line.
9. **Vias in pads** are filled and capped on the order.
10. **The fiducials** can be seen by the assembler's camera, on both faces.
11. **A claim of "checked"** names its script and its output. A note on the schematic is not evidence.

## 9. The report: `REPORT.md`, in this order

1. **The verdict, in at most ten lines:** order as it is, order after the listed fixes, or do not order. Then:
   - the three findings that matter most;
   - the most likely causes of a board that is dead on arrival, and what would catch or mitigate each.
2. **The findings table**, blockers first. Its columns: id, severity, confidence, area (by section 7's numbers),
   title, fix.
3. **Each finding in full:**
   - **severity:** blocker (will not work, cannot be built, or damages a part or a carrier), major (misses a
     specification or stresses a part), minor (margin or quality) or note;
   - **the place:** file and line, reference designator, pin or coordinate;
   - **the evidence:** the data sheet's page and table, or your number and how you got it;
   - **the smallest fix:** in the generator (`gen/`), a part value, or the order;
   - **confidence:** verified (you reproduced it), likely, or suspected.
4. **Section 7's questions, answered by number**: A1 to G4. "Not checked" is an answer; say why.
5. **Section 4's four audits**, as tables: every IC's power pins; every pair's polarity; the connectors' geometry;
   the DNP parts both ways.
6. **What you checked and found right**, so that a reader knows your coverage.
7. **What you could not check, and why:** a tool not installed, a data sheet missing, time.
8. **Publishing concerns.** Anything in the repository that should not be public, and any claim in the README that
   its evidence does not support.
9. **Patches and reproduction.** The commands you ran, in order. Your scripts are in `work/` and your fixes in
   `patches/`, each named here.

When the report is complete, add the time you finished to `RUN.md`. Then stop: do not start a second pass, and do
not change anything outside your directory to tidy up.
