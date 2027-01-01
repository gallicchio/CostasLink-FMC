# Handoff: two revisions, which folder is which (2026-12-26)

| | files for the order | the board's KiCad files | state |
|---|---|---|---|
| **rev B** | **`mfg/revB-potential-release-2026-12-26/`**, frozen: never change them in place | the tag `revB-potential-release-2026-12-26` | Can be ordered. **Known since its freeze:** its six fiducials have no copper; JLCPCB's rails bring fiducials of their own (the review of 2026-12-26, finding 2). Not ordered |
| **rev C** | `mfg/release_revC/`, a **candidate** | `hardware/`, on `main` | **reviewed from top to bottom on 2026-12-26 and corrected** (`design-reviews/2026-12-26_Claude-Opus-5.6/REPORT.md`): ready to order once its Si549 and its ADL5380 have come (pre-ordered on 2026-12-30, to be confirmed by about January 1; the other scarce parts are bought: `docs/ORDER_NOTES.md`). Not ordered |

Everything outside rev B's folder (schematic, `gen/`, `hardware/`, `gateware/bringup`, the documents) is rev C's from here on; only the parts of the text that say so are still rev B's. Rev B's own program and gateware are at the tag:
`git worktree add ../CostasLink-revB revB-potential-release-2026-12-26`. The bring-up program of rev C refuses a rev B card.

## Rev C, the studies of 2026-12-28 (read this first)

Four studies checked the design's assumptions from the idea down to the heat; their scripts and notes are `sim/concept/`, `sim/twtt/revc/`, `sim/circuit/` (each has a `NOTES.md`), and three tutorials built on their figures are in `docs/tutorials/`. Three things changed on the board: In1 is cut away under eight pads of the transmit/receive switch's parts, and four 0.5 pF capacitors are fitted in places that were empty, and three 10 pF became 1 nF (no track moved; `docs/REVC_PLAN.md`, decisions). One note on the schematic's transmit sheet changed too (the PA's compression, +26 dBm, not +22). What the studies changed in the documents and the program:

- **The receive attenuator now protects the comparators, not only the demodulator.** A leg of an arm passes the TLV3801's 3.6 V at about -26 dBm at the jack with U820 at 0 dB. The rule: 0 dB up to -30 dBm at RX IN, 10 dB up to -20, 20 dB up to -10, 31.75 dB above that, +16 dBm at most (`docs/BRINGUP.md` section 3). `clfmc.py`'s `attenuator()` refuses any step down that would put more than +6 dBm on the demodulator (`CMP_SAFE_DBM`); `t_strong_signal` tests it.
- **The grids need 32.1 dB (3 x 3) and 36.2 dB (5 x 5)** of signal to noise in 200 MHz for one false message an hour, not 30 and 34 (they hold from 0.6 ns of settling delay; with 1 ns 30.9 and 35.0, with none 32.9 and 37.0): the ranges are 2.0 and 1.3 km bare, 4.6 and 2.8 km with +27 dBm at the mast.
- **0.5 pF now stands across each 402 ohm of the arms' amplifiers** (C860, C861, C870, C871, empty places before): without them a step at the comparators overshoots 19 to 29 %, enough on the 5 x 5 grid to pass the far side's threshold on the way back. **Never more than 0.5 pF:** 1 pF leaves the amplifier 2.6 dB from oscillating near 750 MHz. Parts list and paste changed, no copper (`docs/DESIGN_NOTES.md` 19.20). Every simulation now takes the drive and the arms from `sim/baseband.py`.
- **The receiver's two amplifiers could have oscillated near 800 MHz through the supply they share**, with some antennas and at some temperatures (computed; every earlier gate had passed it). C810, C830 and C760 are 1 nF now instead of 10 pF, no copper changed; a gate asks (`sim/aslaid/rail_loop.py`), and the bring-up program looks for it on the first board (`docs/DESIGN_NOTES.md` 19.21). A rev B card needs 1 nF by hand at C810 and C830.
- **The attenuator's guard would have let 20 dB too much through on a real board**: program and simulated board both took the receive detector for the line it is tapped from. Both corrected, and the self-test now measures the tap (19.22).
- **Rev A's slow edge is explained** (computed, not measured): the capacitance of its long baseband wires, which its model had left out. This board has nothing like it.
- **The turnaround is 11.9 ns typical (9.9 to 15.1), about 13 with a 1 ns settle strobe** (estimated, but for two shares measured on a bare ZCU102: the FPGA's, and the 3 ns of that board's own wires between J5 and the FPGA, `gateware/fastpath/wires`). It was 9.4 until those wires were measured on 2026-12-29. The 5 x 5 grid needs the strobe: `gateware/fastpath/settle.v`, a chain of gates with no clock. Routed on the ZCU102 and simulated with Vivado's delays it takes every one of 192 noisy messages at both corners; it is not in the bring-up core yet. **It ran on a ZCU102 without a card on 2026-12-29** (`gateware/fastpath/chip/`): the wrong pattern is gone behind 12 gates, gates, wires and pins take 0.71 to 0.73 of Vivado's slow corner, and the ring that calibrates it was found to count double and mended (`docs/research/FASTPATH_TIMING.md`).
- **A station that sends while it receives needs 59 to 85 dB between TX and RX (61 to 88 with the edges of its own answers counted), and a filter ahead of RX adds 0.6 to 1.8 ns that the 11.9 do not contain** (computed 2026-12-29, `sim/concept/own_transmitter.py`, NOTES section 7). The antennas alone must give 50 dB. Links that take turns on one carrier have none of this. **While a link runs the card stands in the state `apart()`** (`gateware/bringup/sw/clfmc.py`: CAL_RX_ARM and CAL_ON high, TONE_EN low, U780 to its detector): two switches then keep the card's own transmitter out of its receiver, 89 to 106 dB, and not one, 66 to 81 (computed). A gateware for a link must do the same.
- **The card's own transmitter reaches its receiver over the air, 69 dB down at the worst frequency and 71 at 5.8 GHz; a second card beside it on the ZCU102, 58 dB** (3D, computed, `sim/field/air_leak.py`, no cans). Enough for 3 x 3 at 1 km with `quiet.v`; the 5 x 5 grid wants its carriers 900 MHz apart; a neighbour card is good for links of 300 m, not of 1 km. The self-test's limit is 60 dB, and it checks each of the two switches by itself.
- **The modulator's carrier leak must be trimmed, warm, before any point is judged** (`sim/concept/points.py`, NOTES section 6): the bring-up program does it since 2026-12-29. The 5 x 5 grid needs it again after 10 C and its thresholds set on received messages.
- **All the faults at once** (`sim/concept/everything.py`, NOTES section 9, 2026-12-29): the separate limits hold together. Count the own answers' edges into the isolation: 2.4 to 6 dB on top of section 7's table, and 3 dB of room.
- **The lab's own antennas, measured, are in the simulations now (2026-12-29, `sim/concept/measured_air.py`, NOTES section 10).** Sold as 24 dBi, they give 19 to 22: 1.1 to 1.9 km in place of 2.0. They make a copy of every message, 2.1 ns late and 14 dB down: the 3 x 3 grid stands it at 5.25 and 5.75 GHz, the 5 x 5 needs both cures
  (next line), and at another carrier both grids do. The 3 x 3 grid then answers 14 400 of 14 400 right with all other faults on; the 5 x 5 wants 14 stages of `settle.v`, not 11. A wave spends 1.6 ns in each antenna: 3.2 ns more for the prover than the card's 11.9.
- **Echoes and Wi-Fi were checked against the decision for the first time (2026-12-29, computed):** set the thresholds on received messages, not on the idle alone; keep silent about 0.1 us after an answer (`gateware/fastpath/quiet.v`, simulated, not in the bring-up core); indoors dishes rather than horns; on a roof one good height. `sim/concept/NOTES.md` section 5.
- **Each comparator's window is found by a sweep of its own DAC:** the legs' common level differs by 21 mV (1 sd) from board to board. `clfmc.py windows` does it, all nine at once, and `acceptance` includes it (simulated board only: zeros within 2 mV, slopes within 2 %).
- **The bring-up program would have stopped on a good card, and no longer does:** it read each comparator 0.2 ms after moving its threshold, whose filter takes 1 ms. The simulated board had no such filter; it has one now, and the program waits 7 ms.
- **The fan blows across the card at 2 m/s or more, over both faces.** The PA's lead is 77 C then (82 from 15 V in the jack; limit 85), and over its limit with air along the card, 91 C at 2 m/s and 86 at 3; `sim/thermal.py` gates both supplies and stops when the watts placed are not the watts that come in.
- **The pilot tones depend on the tone gate's duty cycle:** -86 and -88 dBm at 49 %, gone at 47.6 and 47.8 %; the even lines (5.0, 5.5, 6.0 GHz) are the fallback.
- **The T/R switch's three lines are solved in 3D** (`sim/field/TR_SWITCH.md`): 21.4 dB of return loss or better on ANT, 23.6 on TX IN, 19.9 on RX OUT, 4.9 to 6.0 GHz, with In1 cut away under eight pads. Without the cuts ANT had 13.5 dB, short of the 15 dB gate.

**The schematic (redrawn 2026-12-29 at Jason's word: "annotated with helpful boxes about what each section does and why this is the correct way to do").** Thirteen sheets and a block diagram that follows the signal; the circuit did not change.
- Each sheet is a page of its own size, cut into framed sections (`gen/sch.py`: `title`, `section`, `note` yellow = what it is, `why` blue = why this way and not the obvious other, `sig` green = the level at a node, with an arrow, `warn` red = a limit).
- `python3 gen/draw.py` (20 s) draws all, reads KiCad's netlist back and holds it against the model; it also stops on a wire through a heading, a part's words or a part's body, a label on a part, anything on a frame's edge, an arrow that ends nowhere.
  `--only NAME` previews one sheet in `build/sch_preview/`. **Then** `docs/readme_figures.py`'s `schematic()` makes the PDF and the 14 pictures of `docs/images/schematic/` again.
- **A box states a fact that no netlist check tests.** Two readers held all 373 against the data sheets, the model and the studies and about 60 were corrected; six more took every sentence the same day, and 70 more were. After a change of a value look for the boxes that quote it.
- What writing the reasons brought to light: REF IN bears -2 to +2.5 V, not +5 (its label on the board said so); pulling the DC jack's plug restarts the card; the board's back was printed "rev B" (`tools/marks_check.py` asks now).
- **Every comment was held against the board and the README on 2026-12-29 (Prompt 147; `docs/DESIGN_NOTES.md` 19.28).** The board changed for it: the three thermistors stand at the parts they are named for, seven pull-downs are 2.2 kohm, R795 hangs
  on the outputs' own 5 V, IN4's and IN5's limits stand under their own jacks (`tools/revc_words_round.py` did it once; nothing calls it again). The resistor arrays RN700, RN701, RN720, RN721 are drawn as such. The board has 1104 parts since 2026-12-31.
- `tools/sch_words_check.py` stops on a comment that names a part, net or chip that is not there; `tools/sch_text_check.py` on two boxes with less than 1 mm between them.
  **For a next spin, not worth one of its own:** what 19.28 lists last; R1510, 100 ohm in the clock line of the Si549's bus, stands 160 mm from the connector and would slow the edge there only if it stood beside it.

**The tutorials' pictures (Jason uses them in talks, more than the text).** `docs/tutorials/` holds three tutorials, 42 slides (`img/`, PNG and SVG) and fifty-six animations (`anim/`, each an MP4 at 1920 x 1080, a GIF at 960 px and a PNG still). All are drawn in one style, `docs/figstyle.py`: 16:9, nothing under 14 pt, blue, orange and aqua in that order, text never in a series' colour, a tag at the top right that says what the numbers are. Jason's direction of 2026-12-28: explanations for someone meeting the techniques for the first time, with the board giving the numbers; fewer detailed simulated results.
- Slides: `docs/tutorials/figs_method.py`, `figs_board.py` and the studies' own `figures.py`. Animations: `docs/tutorials/anims.py` (`anims.py iq` renders one, about 40 s; `anims.py iq --frames 2,6` writes stills into `build/anim/` to look at). Run with `~/.local/micromamba/envs/em/bin/python`.
- **After a change of the board** make its pictures again: `docs/readme_figures.py`'s `renders()` (two minutes), then `figs_board.py t1_07_board`, `t3_00_board` and `t1_09_copper`. On 2026-12-29 the README still showed the board of the day before, with a wrong limit at REF IN; `check_numbers.py` asks since.
- **Look at every picture after changing it.** `figstyle` prints a warning when a title, subtitle or footer runs off the slide; nothing warns of labels that collide.
- After adding or renaming a picture in a tutorial: `python3 docs/tutorials/gallery.py` rebuilds the tables of `docs/tutorials/README.md` and `talk.html`, the page that plays the three short routes and the tutorials full screen (`--check` in place of a rebuild). A tutorial's animation is a line `![Title](anim/name.gif)`; a slide is a heading `### N. Title` or `#### Slide: Title` followed by `![...](img/name.png)`.
- **After any simulation has been run again: `python3 docs/tutorials/check_numbers.py`** holds 180 numbers in the README, the tutorials, this page and the clips against the simulations' files (`prove`: its own test).
- The clips' numbers come from the repository where they can: `through` and `turnaround` read `sim/concept/latency.json`; `noise` computes Rice's rate as `sim/concept/NOTES.md` section 1 does and asserts the four figures it prints.

## Rev C, 2026-12-26

**Proved, by programs only; no rev C exists and nothing was measured:** KiCad's rule check has 0 errors and 0 unconnected; every gate of `tools/final_checks.py` is met but C5 (as on rev B); the fast path is rev B's copper, piece for piece; every footprint was compared
with its part; the plotted copper joins what the circuit joins (`tools/net_plotted.py`); the simulated board passes its 72 tests with rev C's program, and its acceptance run stops on 1523 of 2050 planted faults; every other one has a written reason (2026-12-29).

**Not proved:** the station clock's jitter, the tone's level and the monitor's size are computed. Rev C's bring-up bitstreams for the ZedBoard and the ZCU102 are built, with the clockless table in both, and in time (0.15 and 0.30 ns to spare), so is the ZCU102's with the timing core (0.23 ns; built before the table), and every line places on all five carrier slots; none has met a card.

**Jason, 2026-12-29: "Go with rev C."** **What remains before an order:** the Si549 and the ADL5380 bought (JLCPCB has no Si549 and one ADL5380 where two are needed, 2026-12-29), by Global Sourcing first (`docs/ORDER_NOTES.md`, "What to buy first"); then the HHM1907B1 and the YC124 68 ohm arrays, of which few are left (`mfg/release_revC/FABRICATION_NOTES.txt`).

**There is a release candidate: `mfg/release_revC/`.** Nothing has been ordered. `docs/REVC_PLAN.md` says what rev C is and lists the decisions Jason can turn round; `docs/GATES.md` says which check asks what.

- **The board is made from rev B's**, not generated anew: `python3 tools/revc_build.py place`, `pair`, `route 25 FORMER`. Every change to rev B's copper is in `tools/revc_eco.py`, every new part's place in `tools/revc_place.py`. Each stage starts itself under a limit of
  16 GB. Then `python3 tools/revc_review.py build/revC/s7.kicad_pcb hardware/CostasLink-FMC.kicad_pcb` (the review's changes: the mute's track, seven ground vias, the 12 V pour under the DC jack's live foot, the 3.8 V converter's wider switch node), then `python3 tools/revc_feed_diodes.py IN OUT` (2026-12-29: a Schottky diode at each antenna feed, DESIGN_NOTES 19.25), then `python3 tools/revc_sheet_round.py IN OUT` (2026-12-29: two parts and seven values that the data sheets ask for, 19.26), then `python3 tools/revc_astra_round.py IN OUT` (2026-12-31: what the third review asked for, 19.29), `tools/trial_checks.py`, and when it has passed `tools/trial_checks.py --install`, which runs nothing and refuses if a source has changed since.
- **The router** (`tools/multi_route.cpp`) needs 1.9 GB and about a minute a pass; from a former answer it is whole in 5 to 10 passes. `tests/test_router.py` holds the faults it once had.
- **Before the order:** the Si549 (Y1510, since 2026-12-28 the stocked 549BACB001937ACG) and the ADL5380 (U850) are pre-ordered at JLCPCB since 2026-12-30 and must be booked in; eight scarce parts were bought from its shelf the same day and come from "My parts lib"; twelve end-launch jacks are bought and soldered by hand. The top of `mfg/release_revC/FABRICATION_NOTES.txt` has them.
- The leak along the board from the TX jack to the transmit/receive switch's other jacks is -56 dB or less (3D solve), under the switch's own -51 dB (data sheet).
- **At a link's idle all eight comparator lines are low (0x00)**: two of each axis watch the negative leg (`docs/INTERFACES.md`, Polarity). `settle.v` had 0x33 until 2026-12-29 and would never have answered.
- **The turnaround by the card's own ring**: `clfmc.py turnaround --load`, with a cable and 40 dB of pads from TX OUT to RX IN and a bitstream whose core has `FAST` set (both have it since 2026-12-29). The chip's own test on a bare ZCU102 is `gateware/fastpath/chip/run_chip.py`, with `--memory` for the table that software fills.
- **The stand-in's transmitter gave 17 dBm at 0 dB until 2026-12-29; the real chain gives 27, less what the last amplifier bends.** With the right level a good board would have failed the self-test at the receiver's guard. The program now sends at 10 dB there and steps the receiver by 5.
- After any change: `python3 tools/trial_checks.py`. C5, "chains whole", is the one gate that may stay unmet, as on rev B.

# Rev B, for the next agent (2026-12-24)

Start here, then read the files under "Read first".

## Since 2026-12-26

Jason: "I'd rather mark the current version as a potential release", and then make these boards good at time transfer too (Prompt 127). Rev B's order files are frozen in `mfg/revB-potential-release-2026-12-26/` (tag of the same name): **never
change them in place.** The next board, rev C, was drawn on a branch and merged into `main` the same day ("Merge into main", Prompt 136). The options are in `docs/TIME_TRANSFER_OPTIONS.md`.
**Jason chose option D on 2026-12-26** ("Draw rev C as option D", Prompt 129): section 10 of the options holds its first notes. The gateware that every option needs has been begun (Prompt 128): the time stamper, timed outputs, 10 MHz, 1 pps and IRIG-B, in `gateware/timing/` (its README says what is tested and what is not). **It ran on a bare ZCU102 on 2026-12-26:** one stamp 4.6 to 5.4 ps rms, an edge at a random time 12 ps rms, 1 ns steps within 52 ps, 10 MHz, 1 pps and IRIG-B right (`gateware/timing/nocard/BOARD_TEST.md`). **2026-12-30, after a night of hourly runs: 8 ps rms on all four outputs with a table learned over all of the stamper's counts; one learned in a single place, as until then, is read wrong and seems to drift. 2026-12-31, after a second night: such a table is learned once and kept, as good after 15 hours as when new; two outputs of one FMC pair move each other by up to 49 ps within 20 ns.** Simulated only: the block that learns the card's revision,
the card's own build. Open: the output edges' jitter, which needs a fast oscilloscope, a breakout on J5 and Jason's yes; such a table over a wide range of temperature; all that needs a card. The list for the next time is at the end of that page.

## The state on 2026-12-24, late evening (a sub-agent of the big-plans session, for Jason)

**The board in `hardware/` can be ordered, once Jason has bought four scarce parts** (`docs/ORDER_NOTES.md`, "What to buy first"). It is the version with the THS4541 in its 3 x 3 mm package. Jason, 2026-12-24, 22:12:
"Switch the CostasLink-FMC to the alternate." On the merged tree every gate of `tools/final_checks.py` is met but C5 (accepted long ago; 3.0 of its 4.9 dB are the new pad), the release is short of no part, and the
simulated board passes its 29 tests and 24 starting phases. That no board had been ordered was assumed: nothing here says one was.

- **The first version** (THS4541IRUNR, 2 x 2 mm, out of stock until January) is the branch `amplifier-irun`. What differs: DESIGN_NOTES 19.16.
- **The attenuation rule (stricter since 2026-12-28, for the comparators' inputs):** 0 dB at U820 only up to -30 dBm at the receive jack, 10 dB up to -20, 20 dB up to -10, 31.75 dB above that (`docs/BRINGUP.md` section 3). The 3 dB pad helps and does not replace it (DESIGN_NOTES 19.19).
- `build/` holds the first version's order files (`irun_release/`) and rev A's (`release_revA/`). `mfg/release/` holds this board alone.

**What changed on 2026-12-24** is in `docs/DESIGN_NOTES.md` sections 19.12 to 19.19, each with the check that failed first; `docs/RULES_2026-12-24.md` holds every rule that the other boards added
to ai-pcb-design since 2026-12-22 against this board (509 rows). In short:

- the antenna jacks' launch solved again and mended: 17 dB before, 29 with a strip of In1 at the edge;
- the analog fallback loop could not lock (no zero): R632, R633, R635, R636;
- the serial clock could be counted twice: R405, R406;
- a 15 V supply could stay locked out: R357; the FMC eFuse had no capacitors: C207, C208;
- the converters' coils saturated below the chips' limit: L320, L330;
- the converters' switch nodes were 0.10 mm wide for 1 A, the jack's eFuse hung on one via: widened (19.15);
- the mast feeds between their two coils (0.10 mm for 0.575 A), the trigger drivers' supply and the charge pump's capacitor: widened (19.18);
- three thin joints in supplies; tracks under the jacks' metal bodies; paste on hand-soldered lands; a job file with a wrong stack-up and no finish.

**Six parts were added to the routed board by `tools/add_parts.py`**, no new route. The gates run it first; on this board it finds its parts there and does nothing.

**New gates:** `sim/lock/analog_loop.py`, `tools/jack_range.py`, `tools/coil_limit.py`, `sim/slow_lines.py`, `tools/shell_ink.py`, `tools/board_facts.py`, `tools/ground_check.py`,
`tools/etch_check.py`, `tools/check_order_notes.py` (inside the release), `tools/neck_check.py` (every net that touches a power part, against its current; a net without a current or a written reason fails). `tools/launch_check.py` reads the
strip in the Gerbers. Not a gate, needs Vivado: `tools/pins_vivado.py`, the module's lines on all five carrier slots, all passing.

**Try a change on a copy:** `python3 tools/trial_checks.py` runs every gate in `build/trial`; after it, `--install` alone runs nothing and brings that board and release into `hardware/` and `mfg/release_revC/`
when nothing but C5 (or a part to buy) is unmet and no source has changed since. Do not stop `final_checks.py` in the middle: it works in the generator's frame and moves the board back to its page at the end.

What waits for Jason:

1. **The scarce parts are bought** (2026-12-30; the ADL5380 and the Si549 as pre-orders that JLCPCB confirms by about January 1): `docs/ORDER_NOTES.md`, "What to buy first".
   For boards in February the order goes in by about 14 January (JLCPCB's Spring Festival break).
2. **Twelve Amphenol 132322 jacks** from Digi-Key (ten and two spare), soldered by hand. `JACKS_BY_HAND` in `gen/board_info.py` turns this round.
3. **The two stand-ins** in the BOM (`mfg/stand_ins.json`), his to confirm at the order: the TCA9511A does not free a stuck I2C bus by itself; the MX1025D is another maker's trigger driver that nobody here has measured.
   The order's estimate with both stand-ins: $1,790 to $1,920 delivered for five boards, two of them assembled (`mfg/cost_estimate.py`, asked 2026-12-24; scaled from another
   board's cart, not a quotation).
4. **The licence for the band.** (Vivado's is there since 2026-12-24: 2022.1 on `bell`, for software up to 2024.05, builds for the ZC706's and the ZCU102's parts.)

For the next revision (a new route): 100 ohm at each output of U402 and U403; 47 uF of electrolytic beside C350; a divider at the OVLO pins of the mast switches U1301 and U1351, which a
20 V supply passes today (`clfmc.py` refuses the feeds then); U651 beside U650, so that REF IN's pair is a pair; the three vias under C745 each 0.5 mm outward.

**The bring-up gateware, the PC program and a board simulated from KiCad's netlist** are in `gateware/bringup/` (its README: how to run them, what they cannot show).
Bitstreams build in time for the ZedBoard and the ZCU102 (J5). **Do not load one made before 2026-12-25:** its registers ran on a clock of the processor's (PL0, or FCLK0 on the
ZedBoard), which Linux may switch off, and a read then hangs the processor. The sources are mended; the ZCU102's new one ran on a bare board on 2026-12-29 (`gateware/bringup/zcu102/run_bare.py`), the ZedBoard's on nothing yet. The same core has run on a ZCU102 without the card, every step inside its limit
(`gateware/bringup/nocard/README.md`). `tb/test_board.py` is the test that it works, `tb/test_faults.py` the one that a wrong board is noticed. Run both after any
change of the netlist, of `rtl/`, `sw/` or `sim/`; never build the simulator while the sweep runs. The acceptance run stops on 1217 of 1598 planted
faults, 286 have a written reason, 75 have none yet (listed by kind in DESIGN_NOTES 19.13): the sweep ends with an error until they do.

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
  - The turnaround's estimate is now about 11.9 ns, 13 with a 1 ns settle strobe (the audit of 2026-12-28 and the FPGA and its board's wires measured on 12-29, `sim/concept/`): the latency path's copper is 1.83 ns on the 168 mm board.
- **The next step after the route is still the JLCPCB order, and it waits on Jason** (below).

## Read first

1. [ai-pcb-design](https://github.com/gallicchio/ai-pcb-design) (`../ai-pcb-design`): the rules and lessons for every board.
   - Start at its `AGENTS.md`, and read the topics for the stage you are at before any board work.
   - It replaced `~/OpticsPCBs/CLAUDE_PCB.md` on 2026-12-22. Its `LEGACY.md` says where each old section went.
   - New lessons go into it, as its `MAINTAINING.md` says. It is public.
2. `CLAUDE_CODE_CHAT.md`: every one of Jason's prompts, verbatim, with notes on each response. The last entries are
   Prompts 110 to 118.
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
| every release gate on a copy, then into place | `python3 tools/trial_checks.py`, then the same with `--install` | about 10 min |
| every release gate on the shipped board, in place | `python3 tools/final_checks.py` | about 8 min |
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
       instead of 2; the lead 82 C at 2 m/s instead of 93 (its rating 85 C). On rev C's T outline (2026-12-28) it is
       over the limit with that air along the card (91 C; line 31): the fan blows across;
     - `sim/thermal.py`: the plate is the board's own outline (it was a constant 120 mm, and nine parts were off it
       as NaN), parts off it and NaN are errors, and it is a release gate at 2 m/s and more;
     - the DC jack's diode D350: pours of its two nets on B.Cu at its pads (`tools/hand_repair.py` 10); it had bare
       pads and 0.2 mm tracks for up to 2.5 A;
     - the TPS7A94s' power-good at 87 % (255 k, 261 k, 121 k over 12.4 k), so that no corner of the sheet's limits
       holds the translators off;
     - the fan eFuse's ILM 6.65 k (0.5 A), inside the sheet's range (rev C: 6.49 k since 2026-12-31, for 6.65 k is its very end);
     - no paste on the seven DNP parts (`tools/post_fixups.py` 6f, and a release check);
     - `tools/final_checks.py` exits 1 when a gate is not met; the release fails on a fitted part without a code;
     - documents: the arms' gain (1.81), the VCO gain's source and 100 and 130 MHz/V swept, the fan's limit, the
       cooling figures, the outputs' short, the start-up wait for the DACs.
     The rest is noted for the next revision in `design-reviews/EVALUATION.md` "Left for the next revision" and
     DESIGN_NOTES 19.11; the largest was the self-test path's isolation (62 to 86 dB against 100); rev C's second
     switch closes it (19.11, 2026-12-29).
   - **The order package d8edd77 predates these fixes; Jason has not given it to anyone** (Prompt 106). The order,
     possibly on the morning of 2026-12-17, uses the files of the commit in force then; Jason says when (no GitHub
     release before he does).
   - **Decided (Jason, Prompt 108): L1301, the transmit feed's 1 uH, is not fitted.** Through it the transmitter's
     +20 dBm reached the feeds' copper at about -31 dB, and the two feeds join through their eFuses: a second path
     into the receiver (DESIGN_NOTES 19.11, `sim/bias_tee_leak.py`). The receive feed (L1351) stays fitted for a
     masthead LNA. To use the transmit feed, solder a 1 uH 1008 at L1301 (ORDER_NOTES lists spares to buy) and
     measure the leak again.
   - **Round 3 ran on 2026-12-31 on rev C as released and is answered** (GPT-6.3 Astra, 110 findings; `design-reviews/EVALUATION_ROUND3.md`, `docs/DESIGN_NOTES.md` 19.29, Prompt 151).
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

- First the parts that are short: the section at the top of this file.
- Run `tools/final_checks.py` once more on the day. It also refreshes the release's stock check, in
  `mfg/release/CODE_CHECK.txt`.
- Open the Gerbers in a viewer and look at them layer by layer. Check `PLACEMENT_CHECKS.txt` against JLCPCB's
  preview.
- Have the identity EEPROM's image ready (`docs/FRU_EEPROM.md`).
- Buy the hardware JLCPCB does not supply: standoffs, screws, a base plate and a 12 V fan (`docs/ORDER_NOTES.md`).
