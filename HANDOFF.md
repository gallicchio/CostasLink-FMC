# Handoff: where rev B stands, for the next agent (2026-12-20)

Start here, then read the files under "Read first".

## To fix before the order: the antenna jacks' launch (written 2026-12-23 from BenchRF, on Jason's word)

**J1300 and J1350 very probably reflect about twice what this repository says: near 17 to 19 dB of return loss at 5 to 6 GHz, not 23.1.** This was
found on another board of Jason's, BenchRF (`~/pcbs/BenchRF`), which has the same jack and took its launch from here. Nothing in this design has
been changed yet, and this board's own launch has not been solved again.

- **What is known of this board:** its launch has the same geometry. Read off the filled planes of `hardware/CostasLink-FMC.kicad_pcb`: at both jacks In1
  to In6 are open from the edge to 4.25 mm, and all planes stop 0.30 mm short of the edge. The 23.1 dB is from `sim/launch/endlaunch.py`, the script whose
  copy gave BenchRF 22.5 dB.
- **What went wrong there:** on that script's mesh the line came out at 53 to 55 ohm, and this error hid part of the launch's own reflection. Against a true
  50 ohm the same launch gave 18.7 dB at 5 GHz and 16.7 at 6 (17.0 on a finer mesh).
- **The cause:** the planes reach the jack's flange only through its legs, about 0.35 nH in series at the edge.
- **The cure there:** a strip of In1's ground left across the void at the edge, 0.30 to 0.55 mm from it. With it, 28 dB or better from 1 to 6 GHz on two
  meshes. All of this is computed, not measured. The strip's width matters: to 0.75 mm it is 20 dB.
- **What is not known:** the right width here. In1 lies as deep (0.21 mm of 7628), but the board has eight layers and a 0.30 mm line where BenchRF
  has six and 0.32. So solve it before setting it.
- **The strip is good only below about 9 GHz, and this board transmits at 5 to 6: its second harmonic is at 10 to 12.** On BenchRF's stack the launch with the
  strip gives 21 dB at 8 GHz, 16 at 9 and 12 at 10, where without it there are 14 to 15, 14 and 14. On another board of Jason's a like strip was nearly a short at 12 GHz: it resonates
  between the ground vias at its ends. So decide whether it matters here what the jack does to the transmitter's harmonics.
- **How bad it is:** it does not stop the board from working. 17 dB is 2 % of the power, 0.1 dB, and still inside the solve's own 15 dB mark. But the time
  transfer's error is made of reflections, and the cure moves no track.

What to do:

1. **Ask Jason whether the board was ordered** (below). If it was: tell him, measure both jacks' return loss at bring-up, and keep the cure for the next revision.
2. **Solve this launch, as it is and with the strip,** at two mesh densities, with the line's impedance read off the model and the result in 50 ohm, up to 12 GHz. BenchRF's
   `sim/field/` does it (`proof.py`, `launch(strip="1", strip_to=0.55)`; `NOTES.md`, finding 1); it needs this board's stack and line.
3. **Set it:** in `end_launch()` of `gen/copper.py` let In1's rule area begin at the solved distance from the edge and the other layers' at the edge, as BenchRF does
   with `STRIP_TO` in its `gen/launch_geom.py`. No track or via moves, so change the two rule areas in the routed board and fill the zones again: a new route is not needed.
4. **Read the strip's width back** from the filled In1 at both jacks (a strip under the zone's least width is left out without a word), then run `tools/final_checks.py`.
5. **Correct the 23.1 dB** in `README.md`, `docs/DESIGN_NOTES.md`, `docs/readme_figures.py`, `gen/launch_geom.py` and `design-reviews/DESIGN_REVIEW_PROMPT.md`, and give
   `sim/aslaid/cascade.py` the new solve.

The rule is in ai-pcb-design, `guide/rf/lines-launches-and-layout.md`. Take this section out when it is done.

## Where to pick up (paused 2026-12-20)

- **Work paused on 2026-12-20 for a power outage of a few days.**
  - Nothing was left running.
  - Both CostasLink repositories were committed and pushed: this one, and CostasLink-PYNQ-Z2 (rev A) at 014109b.
  - `build/` is git-ignored and stays on the build machine's disk.
- **First, ask Jason whether the board was ordered.** The order was possible from the morning of 2026-12-17
  (Prompt 106), but no prompt since says that it went in.
  - If it went in: the GitHub release of the order files still waits on his word (Open, item 0).
  - If not: "Before the order" below still applies, including the release gates run again on the day.
- **The last work, Prompts 110 to 114 (2026-12-17 and 18): two-way time transfer with a pair, on paper only.**
  - `docs/TIME_TRANSFER.md`:
    - the scheme: the carrier lock carries frequency, marks sent both ways carry time, and B is steered at 20 Hz;
    - the simulations, in `sim/twtt/`;
    - the limits: reflections, temperature, and the output drivers;
    - possible improvements for the next revision (section 10, also in `design-reviews/EVALUATION.md`);
    - rev A compared (section 12);
    - a bench measurement (section 13): rev A pairs first, an LBE-1421 GPSDO at 25 MHz, and as the referee the
      RFSoC 4x2 set-up of DroneSDR's `GPSDO-comparison`;
    - the state of the art (section 14).
  - Both READMEs carry the predictions: here, eight rows of "What it does, so far on paper"; in rev A's README, a new
    "Time transfer, predicted" section.
  - None of it needs a board change before the order. What is open for the bench is in section 11.
- **The Kria carrier** (`~/pcbs/CostasLink-Kria`) went to GitHub on 2026-12-20, public, at
  github.com/gallicchio/CostasLink-Kria (Prompt 116). Its state is in its own `PLAN.md`.
- **`~/OpticsPCBs/CLAUDE_PCB.md`'s lessons were committed and pushed on 2026-12-20** (54efb14), on Jason's word for
  that once (Prompt 116). On 2026-12-22 that file became the public ai-pcb-design (item 1 below).

## The state

- **The board is CostasLink-FMC rev B**: an FMC module, one radio link (receive and transmit at 5 to 6 GHz),
  eight layers (JLCPCB's JLC08161H-7628), 68.5 mm wide. "Rev A" means the earlier CostasLink-PYNQ-Z2 board only.
- **Its I/O is D+2 (Prompt 83), and the board has been laid out again at 168 mm** (it was 120):
  seven single-threshold inputs (IN0 to IN6; IN2 is the 1 pps), six single-ended outputs (OUT0 to OUT5), REF IN
  through a single-threshold front end, PCB-set hysteresis on every comparator (Prompt 84). `docs/IO_OPTIONS.md`
  says how D+2 was chosen and what it cost (48 mm, about 0.68 ns for the turnaround and for a link).
  - Done: the schematic and model (commit 09dd42a); the floorplan, placement and planned copper (bb0e9b2); the docs
    (f1276ac and after: DESIGN_NOTES 8, 9, 10.2, 12 to 14; PLAN.md; OPTICS_IO.md; BRINGUP.md; ORDER_NOTES.md).
  - Routed: `build/d2r6` (2026-12-16, 2 h 46 min, with the analog rails' trunks on In4), repaired by
    `tools/hand_repair.py` into `build/d2r6h`. **`hardware/CostasLink-FMC.kicad_pcb` is now that board**, the 168 mm
    D+2 board, copied in by `tools/final_checks.py`; `mfg/release/` was written from it.
  - The routes before it (d2r2, d2r3, d2r5) and what each taught are in DESIGN_NOTES 19.9 and `CLAUDE_CODE_CHAT.md`.
- **On d2r6h every release gate is met but C5**: the receive chain as laid is 1.7 dB short of the makers' circuits
  at 5.20 GHz (`docs/DESIGN_NOTES.md` 19.1 "C5, searched"), the same figures as on every board since capF8.
  - Two gates were corrected on 2026-12-16 (DESIGN_NOTES 19.9): `tools/rail_drop.py` gives each island of a pour its
    own node (it had joined all of a rail's pour on a layer; with each island apart, seven pins on N2V5, VADJ and 2V5
    were over, on this board and so on the boards before it; four feeders and a widened link fixed them); `tools/pair_check.py` gives the jacks' pulse lines a fast net's 2.5 mm to a ground via.
  - The turnaround's estimate is now about 9 to 10 ns: the latency path's copper is 1.83 ns on the 168 mm board.
- **The next step after the route is still the JLCPCB order, and it waits on Jason** (below).

## Read first

1. [ai-pcb-design](https://github.com/gallicchio/ai-pcb-design) (`../ai-pcb-design`): the rules and lessons for every board.
   - Start at its `AGENTS.md`, and read the topics for the stage you are at before any board work.
   - It replaced `~/OpticsPCBs/CLAUDE_PCB.md` on 2026-12-22. Its `LEGACY.md` says where each old section went.
   - New lessons go into it, as its `MAINTAINING.md` says. It is public.
2. `CLAUDE_CODE_CHAT.md`: every one of Jason's prompts, verbatim, with notes on each response. The last entries are
   Prompts 110 to 114 (time transfer).
3. `PLAN.md` (the specification), `docs/DESIGN_NOTES.md` section 19 (rev B; 19.6 to 19.8 are the latest),
   `docs/SIMULATION_PLAN.md`, `docs/ORDER_NOTES.md` (the order's options and what to check before paying),
   `docs/TIME_TRANSFER.md` (two-way time transfer with a pair, simulated: Prompt 110),
   `design-reviews/DESIGN_REVIEW_PROMPT.md` (the brief for a reviewing model; each works in its own folder there), `docs/TO_FETCH.md`.

## Working rules Jason has set (standing)

- **Logging:** log every prompt verbatim in `CLAUDE_CODE_CHAT.md`, with response notes. Never write down a guess as
  something Jason said.
- **Commits:** commit and push at each milestone without asking. The push command:
  `git -c credential.helper= -c 'credential.helper=!gh auth git-credential' push https://github.com/gallicchio/CostasLink-FMC.git main`.
  End commit messages with the attribution lines your harness gives.
- **The repository is public:**
  - no home-directory paths, private contact details or other private data in it (the README's contact line is the
    one exception Jason asked for);
  - never commit `mfg/release/` or `~/OpticsPCBs`.
- **Machine use:** the machine is shared, so save cores for other work.
  - Long jobs run at `nice -n 19 ionice -c 3` on about 6 cores.
  - Record every long job's PID in `build/trial_pids.txt` and stop jobs by that ID, the `--inside` child first.
    Never find or kill processes by name.
  - Don't edit generator modules (`gen/`) while a route runs from them.
- **Agents:** use them for reading only. Design work stays in the main session. If a subagent's write is denied,
  don't make it on the agent's behalf.
- **Installs and queries:** install no packages (frugy is the one Jason allowed). Use `tools/jlc_api.py` for
  JLCPCB stock and price.
- **Housekeeping:** keep `build/` lean (it is git-ignored). Keep token spend down.
- **Pronouns:** use they/them for anyone whose pronouns aren't stated.

## How the common jobs are run

| job | command | time |
|---|---|---|
| the model, its rules, the fault tests, the schematic drawn and read back | `python3 build.py` | minutes |
| every release gate on the shipped board, summarised at the end | `python3 tools/final_checks.py` | about 8 min |
| the same on a trial board (copies it into `hardware/` first) | `python3 tools/final_checks.py build/<trial>/CostasLink-FMC.kicad_pcb` | about 8 min |
| a planning-only board (placement and planned copper; run before every long route) | `COSTASLINK_PLANNED=1 COSTASLINK_OUT=build/<name> python3 gen/board.py` | minutes |
| a full route from scratch | `COSTASLINK_OUT=build/<name> nice -n 19 ionice -c 3 python3 gen/board.py` | about 3 h at 168 mm (1 h at 120) |
| the hand repairs of build/d2r6 (written for its copper alone) | `python3 tools/hand_repair.py build/d2r6/CostasLink-FMC.kicad_pcb build/d2r6h/CostasLink-FMC.kicad_pcb` | seconds |
| the README's figures, renders and schematic PDF | `python3 docs/readme_figures.py` | minutes |
| the carrier loop's simulation and its figures | `~/.local/micromamba/envs/em/bin/python sim/lock/carrier_loop.py` | minutes |

- The simulations that need numpy, scipy or matplotlib run under `~/.local/micromamba/envs/em/bin/python`, as
  `tools/final_checks.py` does.
- After any route, check what the route report says is in pieces (`build/<name>/route_report.txt`). Then run the
  hand repairs, then `tools/final_checks.py` with the trial's board.
- `tools/hand_repair.py` is written for one route's copper: build/d2r6's. A new route needs new repairs. They were found
  with `tools/one_net.py` (one net on a 0.05 mm grid, on `tools/board_geometry.py`'s export; it reports which layer
  refuses a via when there is no path). The scratch geometry, routes and helper scripts are on the build machine in
  `build/d2r6/fix/` (not in git). Two habits that paid: route first the nets walled in at their pins; widen the
  planned pairs' copper by 0.16 mm a side in the exported geometry, so that a repair keeps pair_check's 0.25 mm.

## Open, in order

0. **No GitHub release of the order files until the outside design reviews are back and dealt with** (Jason,
   2026-12-16, Prompt 98). The reviews run from `design-reviews/DESIGN_REVIEW_PROMPT.md`, each in its own folder there.
   Jason has the order package of 2026-12-16 (commit d8edd77) for a collaborator who may order two boards before
   the PA (U770) runs out; a review finding after that order goes into the next revision or a rework note.
   - **Round 1 ran on 2026-12-16 and is reconciled** (`design-reviews/EVALUATION.md`; Prompts 104 and 105). Fixed
     before the order, on Jason's word (Prompt 105):
     - the PA's paddle: the 8V0_PA trunk on In4 moved east of it (`tools/hand_repair.py` 9), 7 ground vias in it
       instead of 2; the lead 82 C at 2 m/s instead of 93 (its rating 85 C);
     - `sim/thermal.py`: the plate is the board's own outline (it was a constant 120 mm, and nine parts were off it
       as NaN), parts off it and NaN are errors, and it is a release gate at 2 m/s and more;
     - the DC jack's diode D350: pours of its two nets on B.Cu at its pads (`tools/hand_repair.py` 10); it had bare
       pads and 0.2 mm tracks for up to 2.5 A;
     - the TPS7A94s' power-good at 87 % (255 k, 261 k, 121 k over 12.4 k), so that no corner of the sheet's limits
       holds the translators off;
     - the fan eFuse's ILM 6.65 k (0.5 A), inside the sheet's range;
     - no paste on the seven DNP parts (`tools/post_fixups.py` 6f, and a release check);
     - `tools/final_checks.py` exits 1 when a gate is not met; the release fails on a fitted part without a code;
     - documents: the arms' gain (1.81), the VCO gain's source and 100 and 130 MHz/V swept, the fan's limit, the
       cooling figures, the outputs' short, the start-up wait for the DACs.
     The rest is noted for the next revision in `design-reviews/EVALUATION.md` "Left for the next revision" and
     DESIGN_NOTES 19.11; the largest is the self-test path's isolation (62 to 86 dB against 100), measured at
     bring-up.
   - **The order package d8edd77 predates these fixes; Jason has not given it to anyone** (Prompt 106). The order,
     possibly on the morning of 2026-12-17, uses the files of the commit in force then; Jason says when (no GitHub
     release before he does).
   - **Decided (Jason, Prompt 108): L1301, the transmit feed's 1 uH, is not fitted.** Through it the transmitter's
     +20 dBm reached the feeds' copper at about -31 dB, and the two feeds join through their eFuses: a second path
     into the receiver (DESIGN_NOTES 19.11, `sim/bias_tee_leak.py`). The receive feed (L1351) stays fitted for a
     masthead LNA. To use the transmit feed, solder a 1 uH 1008 at L1301 (ORDER_NOTES lists spares to buy) and
     measure the leak again.
   - Known before the round: no copper layer-number markers on the board (CLAUDE_PCB.md section 5, "Layer
     markers"). Searched on 2026-12-16 (Prompt 100): the routed board has no 10 x 2.2 mm spot clear of tracks, pads
     and vias on all eight layers, even with In4's pours ignored, so they cannot go in without moving copper, and
     Jason asked for no change to the circuit. The next route reserves their spot in `gen/floorplan.py` before
     placing, as the fiducials are; the brief lists the gap so that no reviewer spends time finding it.
1. **Jason's go-ahead for the order.** He chose D+2 on 2026-12-15 (Prompt 83) without word from the collaborators on
   their detectors and Pockels drivers; `docs/OPTICS_IO.md` (rewritten for D+2) is the page to send them, and most
   answers change only part values. The history: On 2026-12-10
   he had heard nothing. `docs/OPTICS_IO.md` is the page to send them: the circuits as fitted, the questions, and
   which answers need only a part swap at assembly. If they ask for changes, these sections describe the circuits: DESIGN_NOTES 8 (the detector inputs)
   and 9 (the trigger outputs).
   - On 2026-12-15 Jason met them about the non-RF I/O. A larger change may follow. Before that meeting
     `docs/IO_OPTIONS.md` was written: the FMC is full, the pins that can be freed (10 pairs at most), inputs
     with comparators and a termination set by firmware, outputs, and configurations.
   - Jason's names (Prompt 76): "single-threshold input" (one comparator, switchable termination; he is happy to
     move the 1 pps and other inputs to it), "dual-threshold detector input", "single-ended trigger output". REF IN's
     front end can be a single-threshold input whose output stays in the clock tree (IO_OPTIONS).
   - Jason (Prompt 77): two identical radio cards per ZCU102 or ZC706, one per radio link; the ZedBoard has one
     site. A second kind of card (for I/O alone) only on the Kria carrier. So the I/O stays on the radio card, and
     what sits on LA30-33 is extra (absent on ZCU102 J4).
   - Jason (Prompt 79), for version 1: no LVDS outputs and no dual-threshold detector inputs. About as many
     single-ended outputs as single-threshold inputs. The 1 pps on a single-threshold input to the FMC; the 10 MHz
     on a single-threshold front end feeding the clock tree. Options A-E and the D family are in IO_OPTIONS
     "Version 1". He picked D+2 (Prompt 83) and asked about hysteresis (Prompt 84: now set on the board, 10 mV at
     the pins; firmware adds a hold-off).
   - A limit not yet checked on the bench: the TLV3801 recommends at most 1.5 V between its inputs, and a 5 V pulse
     with a low threshold exceeds it (DESIGN_NOTES 8).
   - The overhang is now 91.5 mm: a third standoff hole, H7, was added in its middle (Prompt 85), and BRINGUP.md
     section 2 says where a printed holder can push under the jacks (Prompt 86).
2. **The ADL5380 demodulator (U850, LCSC C579152)**: none in stock at JLCPCB on 2026-12-08 and 2026-12-10; **10 on
   2026-12-16**. Two boards need 2.
   - Jason decides at the order between JLCPCB's global sourcing and consigned parts.
   - The alternatives searched are in `docs/ORDER_NOTES.md` "Before paying": nothing in stock fits without laying
     out the receive section again.
3. **The PA PMA3-83MP+ (U770, C5445183): 2 at JLCPCB on 2026-12-16** (13 on 2026-12-10, 33 the day before; one a
   board). Two boards take the last two. Jason was told on 2026-12-16.
   - Two loop-filter capacitors were short on 2026-12-16 (6n8 C0G 2 %, 160p C0G 1 %). Jason asked for parts in
     stock rather than consigning (a collaborator is to buy the first boards): they are C0G 5 % now, checked by
     `sim/loop_tolerance.py` (DESIGN_NOTES 19.10). The release has no part short for two boards.
     If the PA runs out, ORDER_NOTES' "If a part runs out" says how JLCPCB buys it (pre-order or global sourcing).
4. **C5**, the one gate not met. Retuning the match needs the makers' measured S-parameters for the PE43711 and the
   ADL5375-05 (`docs/TO_FETCH.md` item 20; DESIGN_NOTES S6). The search over the fitted parts' values found no
   receive part that helps by more than 0.1 dB.
5. **G3: the rest of CLAUDE_PCB.md's rows against this board** (DESIGN_NOTES 19.1 G3 and 19.2's table).
   - Partly open: rows 1, 5, 6 and 24.
   - Not started: 25, and the low ones, 29 to 44.
   - Row 6 is the one with a known cost. Supply pours on In4 lie over 199 mm of the quiet analog lines on In5. Cutting
     them back failed, because KiCad's island removal on the next refill took the pieces the cuts left. Any new pour
     pass has to be tested by refilling its output.
6. **TDK's MPZ1608 bead curves** are not on disk. `sim/supply_spurs.py` (S3) uses TDK's simple model and the
   bead-as-a-wire bound, and passes either way, so this is low priority.
7. `build/` (659 MB on 2026-12-20) still holds many old trial, diagnostic and route directories. `build/d2r6`
   (the shipped route, which `tools/hand_repair.py` is written for) and `build/d2r6h` (the board in `hardware/`)
   must stay. The rest can go once you have looked at what they are.

## Before the order (from `docs/ORDER_NOTES.md`)

- First the antenna jacks' launch: the section at the top of this file.
- Run `tools/final_checks.py` once more on the day. It also refreshes the release's stock check, in
  `mfg/release/CODE_CHECK.txt`.
- Open the Gerbers in a viewer and look at them layer by layer. Check `PLACEMENT_CHECKS.txt` against JLCPCB's
  preview.
- Have the identity EEPROM's image ready (`docs/FRU_EEPROM.md`).
- Buy the hardware JLCPCB does not supply: standoffs, screws, a base plate and a 12 V fan (`docs/ORDER_NOTES.md`).
