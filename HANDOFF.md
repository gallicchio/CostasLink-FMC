# Handoff: where rev B stands, for the next agent (2026-12-10, 07:40 Pacific)

Written before a planned reboot of the build machine. Nothing was running when it was written; every change is
committed and pushed. Start here, then read the files under "Read first".

## The state

- **The board is CostasLink-FMC rev B**: an FMC module, one radio link (receive and transmit at 5 to 6 GHz),
  eight layers (JLCPCB's JLC08161H-7628), 120 x 68.5 mm. "Rev A" means the earlier CostasLink-PYNQ-Z2 board only.
- **The shipped board is `hardware/CostasLink-FMC.kicad_pcb`, the route called capF8** (routed from scratch on
  2026-12-10, then `tools/hand_repair.py`). The schematic in `hardware/*.kicad_sch` is generated, and the release
  gates read the board and the schematic against the same model.
- **Every release gate is met but C5**, the one known shortfall: the receive chain as laid is 1.7 dB short of the
  makers' circuits at 5.15 GHz (`docs/DESIGN_NOTES.md` 19.1 "C5, searched"). The last run is summarised in
  DESIGN_NOTES 19.8 "The gates". DRC: no errors, nothing unconnected; five 0.03 mm dangling stubs on ADC bits by the
  FMC connector, harmless and recorded.
- **Gerbers, BOM and CPL** are made by `mfg/make_release.py` into `mfg/release/`, which is git-ignored (never
  commit it). They are current for capF8.
- **What was done last** (Prompt 71, DESIGN_NOTES 19.7 and 19.8):
  - The root schematic sheet was turned into a block diagram.
  - Every simulation was rerun and diffed against its committed output.
  - Three simulations were found reading numbers from older boards. Two now read the routed board and are gates:
    the loop filters' pickup (`tools/loop_pickup.py`, `sim/loop_filter_pickup.py`) and the reference clocks' edges
    (`sim/clk_edge.py`).
  - The router now keeps logic lines 1 mm from the synthesizers' charge-pump, filter and tuning nets. With some
    parts moved, it took five routes (capF4 to capF8).
- **The next step is the JLCPCB order, and it waits on Jason** (below).

## Read first

1. `~/OpticsPCBs/CLAUDE_PCB.md`: the rules and lessons for every board.
   - Read it before any board work.
   - New lessons go just before its "## 46." heading. Re-read the file before each edit, because other agents edit
     it too.
   - It lives in another repository: **never commit it**.
2. `CLAUDE_CODE_CHAT.md`: every one of Jason's prompts, verbatim, with notes on each response. The last entries are
   Prompts 71 and 72.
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
| a full route from scratch | `COSTASLINK_OUT=build/<name> nice -n 19 ionice -c 3 python3 gen/board.py` | about 1 h |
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

1. **Jason's go-ahead for the order.** He is waiting to hear from collaborators whether the Pockels-driver trigger
   outputs and the single-photon detector inputs are what they need electrically (Prompt 59). On 2026-12-10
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
     on a single-threshold front end feeding the clock tree. Options A-E, with board growth (15-30 mm) and added
     latency (0.20-0.40 ns), are in IO_OPTIONS "Version 1". He has not picked one yet.
   - The same page records a limit not yet checked on the bench: the TLV3801 recommends at most 1.5 V between its
     inputs, and a 5 V pulse with a low threshold exceeds it. DESIGN_NOTES 8 does not yet say so.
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
