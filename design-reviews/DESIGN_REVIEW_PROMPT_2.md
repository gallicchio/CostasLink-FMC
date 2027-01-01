# Design review of CostasLink-FMC rev C, the last before its first order: the brief for a reviewing model

**Only files count. Nothing you say in the chat will be read or kept: your review exists only if it is `REPORT.md` in your
working directory. Writing there is required.**

- **Write the report's skeleton first:** the headings of section 6, a provisional verdict and an empty findings table.
- **Write each finding into it the moment it is verified,** before the next check. The run has a spending limit, one to two hours of work, and can end at any moment.
- **Depth over breadth, but do not spend the budget on the first letter.** Section 4 is in the order of what a mistake would cost. Leaving the last letters is fine.

**The board is finished and its order files are made (`project/mfg/release_revC/`). Its own checks pass. What comes next is an order of well over a thousand dollars that cannot be changed
afterwards.** The question is what would make this board fail, harm the carrier it plugs into, or leave it unusable on the bench.

**One outside round came before, on 2026-12-16, on rev B.** Its graded findings are in `design-reviews/EVALUATION.md`. Since then the board has become rev C: 45 mm longer, T-shaped, some 260 parts more, a station clock, a transmit/receive switch, a
calibration tone, a transmit monitor and a new power input, and dozens of values changed after the author's own studies. **No outside reader has seen any of that:** start there. The author's review of rev C is `design-reviews/2026-12-26_Claude-Opus-5.6/REPORT.md`.

## 1. Where you are

- `project/` is a copy of the project, made for you: change and run what you like in it. Names of people and of other projects were replaced; the project is called LinkCard here. Paths and line numbers are the real ones: cite `file:line`.
- **The circuit is `project/gen/blocks.py`, `blocks2.py`, `blocks3.py`** (what is joined to what; rev C's new blocks are in `blocks3.py`) with `gen/parts/*.json` (each part's pins and limits, with the line of its data sheet) and `gen/model.py`, `gen/build_model.py` (the rules).
  The FMC's pins are `gen/fmc_pins.py`.
- **`evidence/netlist.txt` is the finished board as a list:** every part with its value, place, turn, side and footprint, and every net with its pins and their names.
- **`evidence/copper.jsonl` is the finished board's copper, read from the board file,** one JSON list a line, in millimetres (x to the right, y down, 0,0 at the top left of a 213.0 x 68.5 mm rectangle; the board is a T in it):
  `["track", net, layer, x1, y1, x2, y2, width]`; `["via", net, x, y, pad, hole, mask open in front, mask open at the back]`; `["pad", net, "U100.1", "pin's name", [layers, mask and paste among them], x, y, [hole w, hole h], [polygon]]` (`*.Cu` = a plated hole, on every layer);
  `["fill", net, layer, [outline], [holes]]`, the pours as filled. Eight layers: F.Cu, In1.Cu (ground), In2.Cu (signals), In3.Cu (ground), In4.Cu (supplies), In5.Cu (signals), In6.Cu (ground), B.Cu.
- **`evidence/marks.jsonl`:** `["text", part, layer, x, y, degrees, height, words]` and `["shape", part, layer, [outline], [holes]]` for silkscreen, drawn mask and paste openings, courtyards and the outline. An empty part name: drawn on the board itself.
- `evidence/copper_*.png` are pictures of the eight layers. `evidence/gerbers/` has the plotted mask, paste, silkscreen, outline and drill files as they will be uploaded (their frame is in `evidence/RELEASE_FILES.txt`).
  **Two things others have misread there:** shapes after `%LPC*%` in a silkscreen file take ink away; and hashes of the copies differ from the originals', because names were replaced.
- `gen/sheet_*.py` and `gen/sch_blocks.py` hold the text of the boxes on the schematic's pages: what each circuit does and why. A box that is not true is a finding.
- `project/datasheets/` has the makers' sheets, most of them as text too (`datasheets/txt/`, which the design's comments cite by line; `datasheets/revC/` for the new parts), the S-parameters, and the ZCU102's schematic and user guide.
- `docs/MODEL_CHECKS.md`, `docs/SCHEMATIC_CHECKS.md` and `docs/GATES.md` say what scripts have already checked. `evidence/final_checks.log` is the last run of every gate; `evidence/simulated_board_tests.log` the tests of the PC program on a board simulated from the netlist.
- **You have `python3` (numpy, scipy, matplotlib) and the usual shell tools, and no network.** KiCad, the field solvers, scikit-rf, Verilator and Vivado are not set up for you; scripts that need the KiCad file will not run. Use one processor at a time. No helper agents. Cite a data sheet's page or table; do not copy its text.

## 2. What it is

An eight-layer FMC LPC mezzanine card for a ZCU102, ZC706 or ZedBoard: a radio at 5 to 6 GHz that answers a received symbol in about 12 ns, for experiments that bound a position by the speed of light, and that also carries time both ways between two stations.
- **Radio:** receive chain (PMA3-83LN+ twice, PE43711, ADL5380, THS4541) into eight TLV3801 window comparators with DAC thresholds, straight to the FPGA with no clock; transmit by an ADL5375 driven from the FPGA's LVDS through resistors; two MAX2871; an 8-bit ADC beside it for the carrier loop.
- **Rev C's station clock:** an Si549 at 250 MHz, an LMK1D1204, retiming flip-flops (MC100EP52), LMK00105 drivers to the FPGA, CLK OUT, PPS OUT, and as the synthesizers' reference; a 250 MHz comb (NB7L1008) as a calibration tone; a T/R switch (HMC8038) on jacks of its own; a mixer (LTC5510) that watches the transmit phase.
- **Six single-threshold inputs, six 5 V trigger outputs,** REF IN and REF OUT, 12 V feeds on the antenna jacks for a mast, a DC jack.
- `README.md` and `PLAN.md` describe it; `docs/INTERFACES.md` has every line to the FPGA; `docs/BRINGUP.md` is how it will be switched on; `docs/REVC_PLAN.md` says what rev C's blocks are for.

## 3. Known or decided: do not spend time finding these again

- **Nothing of this card has been built or measured.** Rev A was; its lessons are `docs/REVA_ROWS.md`.
- **Gate C5:** the receive chain is 4.5 dB under the makers' circuits at 5.20 GHz as laid. Accepted.
- **The latency path's copper is frozen** between revisions. Three vias under C745 and REF IN's pair between U650 and U651 are known.
- **A fully used card draws more than the standard's 10 W from 12 V:** it then runs from its DC jack, and the program refuses what the carrier cannot feed.
- **No shield cans, for now.** The five edge jacks are soldered by hand. The fan's 4-pin plug does not fit beside REF OUT's cable.
- **Bought already, so a change of these costs money or weeks:** ADL5380, Si549 (549BACB001937ACG: it starts at 125 MHz, enable active low, address 0x55 by default and found by a scan), TLV3801, MC100EP52, HHM1907B1, YC124 arrays, LMK1D1204, LTC5510, NB7L1008 (ECL version), CDCLVD1204.
- **Two stand-ins** in the parts list (`mfg/stand_ins.json`): MX1025D for LMG1025, TCA9511A for TCA4307. Say if either would not work in its place here.
- **The 3.3 V supply of the LMK1D1204 rises in 9.7 ms, 19.5 at the worst, against a limit of 20.** The Si549's mask openings have no margin of their own. Both were weighed and left.
- `docs/DESIGN_NOTES.md` sections 19.12 to 19.28 say what changed since 2026-12-24 and why, with lists of what was looked at and left.

You may still challenge any of these, with a number.

## 4. What to attack: answer each by its letter

Write each finding into `REPORT.md` as soon as you have it, and go on to the next letter when a quarter of an hour on one has brought nothing.

- **A. Dead on arrival, or harm to the carrier.** For every chip of `gen/blocks3.py` and every supply of the card: each power pin by voltage from the data sheet itself; each strap, enable, capacitor and "must"; what each pin sees while its supply is off and something drives it. The power tree with the DC jack, the carrier's 12 V,
  both, and one pulled out while running: can either push current into the other, or into the carrier's VADJ and 3.3 V? What the FMC's pins do before the FPGA is loaded, on a carrier whose pull-ups are on. Every pair's polarity from connector to chip, the new ones first.
- **B. The footprints and the order's placement,** from `evidence/copper.jsonl`, `marks.jsonl` and the placement file against each maker's drawing: pin 1, pitch, turn, mirror, the paddle and its vias, paste. First those that carry the board or were drawn or copied by hand: the FMC connector against VITA 57.1, the Si549 (its pads were once
  turned by 90 degrees on another board), HMC8038, LTC5510, NB7L1008, LMK1D1204, LMK00105, MC100EP52, ADL5380, THS4541 (3 x 3 mm), TLV3801, the end-launch jacks, the DC jack J350, the SMA jacks. **Metal bodies, feet and rivets of connectors over copper of another net with solder mask alone between.**
- **C. The copper,** with scripts of your own. For each supply: the narrowest place between its source and its loads and the vias in series, against the currents. Decoupling: how far is the nearest capacitor really, by copper and vias, for the station clock's chips, the comparators, the synthesizers? Slow or noisy lines beside the 250 MHz pairs,
  the loop filters and the receive line; gaps in the ground under them; pairs whose legs differ. Holes, rings and edges against `mfg/release_revC/FABRICATION_NOTES.txt`.
- **D. What was changed late,** each from its reason to the files: is the cure right, complete, and what did it break? `docs/DESIGN_NOTES.md` 19.20 to 19.28: 0.5 pF across the arms' feedback, 1 nF at the chokes, 1.5 pF and 2.7 nH at the antenna jacks (the bias tee's coil sees 12 V and a DC current: does anything there still carry it?), the two
  Schottky diodes, D340, the converters' 12 kohm, 1 uF at the reference pins, the 2.2 kohm pull-downs, R795, R1719.
- **E. The first evenings on the bench:** `docs/BRINGUP.md` step by step with `gateware/bringup/sw/clfmc.py`, against the circuit. Recompute its limits and its arithmetic. **A test that a good board fails, or that a bad board passes; a guard that is fooled when its own sensor is dead, silent or wrong; a state left switched on after an error.**
  What could the program do that harms the card: the antenna feeds, the PA, the demodulator's and the comparators' inputs, the T/R switch under power?
- **F. The gateware against the board:** `gateware/bringup/rtl/`, `zcu102/`, `zedboard/` and their `.xdc` against `evidence/netlist.txt` and `gen/fmc_pins.py`: pins, polarity, standards, directions, what is driven against what. Then `gateware/timing/rtl/` and `gateware/fastpath/`: clock crossings, pulses that could stay high, counts that are off by one, what a missing
  clock does.
- **G. The order:** `mfg/release_revC/`: a code that is another part, package, voltage or value than the circuit asks for; a turn or a side; a quantity; a note that would be misread; parts with paste that are not fitted.
- **H. The station clock and the time transfer:** levels, common mode, terminations and bias from the Si549 to the last jack, and what each stage does when what drives it is off. The flip-flops' setup and hold. The T/R switch's and the mute's logic in every state of its lines, at power-up and after a crash of the program. What `docs/TIME_TRANSFER.md` and
  `docs/REVC_PLAN.md` promise against what the circuit can do.
- **I. What a laboratory does to it:** for every jack, 5 V, a short, a charged cable, a cable plugged in live, with the card on and off. Each resistor's and driver's power at the real current.
- **J. The idea and its numbers:** the turnaround, the decision's signal to noise, the thresholds, the self-test path, the attenuator's rule (`docs/BRINGUP.md` section 3), the heat. Which figure in `README.md` is not true, or rests on a typical value where a limit belongs?

## 5. How to weigh a finding

- **blocker:** the board would not work, or would damage something; **major:** a promised function fails, or a second board would be likely; **minor:** margin or quality; **note.**
- **Confidence:** verified (you reproduced it, or the sheet says it), likely, suspected. Every figure comes from a script you ran or a page you cite; if it is from memory, say so. Do not raise a severity
  to be heard: a false blocker costs more than a missed note. Before writing a blocker or a major, try once to prove yourself wrong.
- Give each finding its place, its evidence, and the smallest fix. A fix that needs no new copper (a value, a part not fitted) is worth saying as such.
- Two faults are two findings: no "also" inside one. Keep the scripts you wrote in your working directory under `work/`.

## 6. `REPORT.md`, in this order

1. **The verdict,** in at most ten lines: order, order after the listed changes, or do not order. The three findings that matter most.
2. **The findings table,** worst first: id, severity, confidence, letter, title, fix.
3. **Each finding in full:** place, evidence, fix, confidence.
4. **Section 4 answered by letter,** A to J. "Not checked", with the reason, is an answer.
5. **What you checked and found right.**
6. **The commands and scripts you ran,** in order.

When it is complete, stop.
