# Handoff: where rev B stands, for the next agent (2026-12-15)

Start here, then read the files under "Read first".

## The state

- **The board is CostasLink-FMC rev B**: an FMC module, one radio link (receive and transmit at 5 to 6 GHz),
  eight layers (JLCPCB's JLC08161H-7628), 68.5 mm wide. "Rev A" means the earlier CostasLink-PYNQ-Z2 board only.
- **Its I/O is being changed to D+2 (Prompt 83), and the board is being laid out again at 168 mm** (it was 120):
  seven single-threshold inputs (IN0 to IN6; IN2 is the 1 pps), six single-ended outputs (OUT0 to OUT5), REF IN
  through a single-threshold front end, PCB-set hysteresis on every comparator (Prompt 84). `docs/IO_OPTIONS.md`
  says how D+2 was chosen and what it cost (48 mm, about 0.68 ns for the turnaround and for a link).
  - Done: the schematic and model (commit 09dd42a); the floorplan, placement and planned copper (bb0e9b2); the docs
    (f1276ac and after: DESIGN_NOTES 8, 9, 10.2, 12 to 14; PLAN.md; OPTICS_IO.md; BRINGUP.md; ORDER_NOTES.md).
  - The first full route, `build/d2r2`, left ten nets in pieces. The causes and fixes are in `CLAUDE_CODE_CHAT.md`
    after Prompt 86: a tidy bug, three resistors spilled by the legalizer, and IN2 and IN3 crowded into the old end.
    IN2 and IN3 now stand along the receive side's edge.
  - Running or next: the full route `build/d2r3` (its PID is in `build/trial_pids.txt`, about 4 hours), then the hand repairs
    (`tools/hand_repair.py` is written for capF8's copper: U790's three repairs sit 48 mm east now, and its
    3V3_A list is searched again for each route), then `tools/final_checks.py` on the trial board, then the
    renders, the README's copper and latency figures, the cost (`mfg/cost_estimate.py`) and the release.
- **`hardware/CostasLink-FMC.kicad_pcb` is still capF8, the 120 mm board** with the old I/O: it no longer matches
  the schematic. Until a D+2 route passes the gates, nothing in `mfg/release/` is current.
- **On capF8 every release gate was met but C5**: the receive chain as laid is 1.7 dB short of the makers' circuits
  at 5.15 GHz (`docs/DESIGN_NOTES.md` 19.1 "C5, searched"). The band leaves the RF lines as they were.
- **The next step after the route is still the JLCPCB order, and it waits on Jason** (below).

## Read first

1. `~/OpticsPCBs/CLAUDE_PCB.md`: the rules and lessons for every board.
   - Read it before any board work.
   - New lessons go just before its "## 46." heading. Re-read the file before each edit, because other agents edit
     it too.
   - It lives in another repository: **never commit it**.
2. `CLAUDE_CODE_CHAT.md`: every one of Jason's prompts, verbatim, with notes on each response. The last entries are
   Prompts 83 to 86.
3. `PLAN.md` (the specification), `docs/DESIGN_NOTES.md` section 19 (rev B; 19.6 to 19.8 are the latest),
   `docs/SIMULATION_PLAN.md`, `docs/ORDER_NOTES.md` (the order's options and what to check before paying),
   `docs/DESIGN_REVIEW_PROMPT.md` (the brief for a reviewing agent), `docs/TO_FETCH.md`.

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
| a full route from scratch | `COSTASLINK_OUT=build/<name> nice -n 19 ionice -c 3 python3 gen/board.py` | about 4 h at 168 mm (1 h at 120) |
| the hand repairs after a route (U790_TADJ always comes out in pieces) | `python3 tools/hand_repair.py build/<name>/CostasLink-FMC.kicad_pcb` | seconds |
| the README's figures, renders and schematic PDF | `python3 docs/readme_figures.py` | minutes |
| the carrier loop's simulation and its figures | `~/.local/micromamba/envs/em/bin/python sim/lock/carrier_loop.py` | minutes |

- The simulations that need numpy, scipy or matplotlib run under `~/.local/micromamba/envs/em/bin/python`, as
  `tools/final_checks.py` does.
- After any route, check what the route report says is in pieces (`build/<name>/route_report.txt`). Then run the
  hand repairs, then `tools/final_checks.py` with the trial's board.
- `tools/hand_repair.py` is written for one route's copper. Its 3V3_A widening list is searched again for each
  route; DESIGN_NOTES 19.8 says how. The scratch scripts that searched it on capF8 are kept on the build machine in
  `build/capF8/widen_search/` (not in git; its `NOTES.txt` gives the steps).

## Open, in order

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
2. **The ADL5380 demodulator (U850, LCSC C579152): none in stock at JLCPCB** on 2026-12-08 and still none on
   2026-12-10. Two boards need 2.
   - Jason decides at the order between JLCPCB's global sourcing and consigned parts.
   - The alternatives searched are in `docs/ORDER_NOTES.md` "Before paying": nothing in stock fits without laying
     out the receive section again.
3. **The PA PMA3-83MP+ (U770, C5445183): 13 at JLCPCB on 2026-12-10**, down from 33 the day before (one a board).
   Tell Jason if it keeps falling.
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
7. `build/` (163 MB) still holds many old trial, diagnostic and route directories. `build/capF8` is the shipped
   route's source: keep it. The rest can go once you have looked at what they are.

## Before the order (from `docs/ORDER_NOTES.md`)

- Run `tools/final_checks.py` once more on the day. It also refreshes the release's stock check, in
  `mfg/release/CODE_CHECK.txt`.
- Open the Gerbers in a viewer and look at them layer by layer. Check `PLACEMENT_CHECKS.txt` against JLCPCB's
  preview.
- Have the identity EEPROM's image ready (`docs/FRU_EEPROM.md`).
- Buy the hardware JLCPCB does not supply: standoffs, screws, a base plate and a 12 V fan (`docs/ORDER_NOTES.md`).
