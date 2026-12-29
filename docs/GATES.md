# The lessons repository's gates, one by one, for rev C

ai-pcb-design's `guide/verification/gates.md` asks that every board answers its list: which script asks each gate here, or why it does not apply. Rev C, 2026-12-26. "final" is a step of `tools/final_checks.py`; its report for this release is `build/trial/final_checks.log`. `docs/RULES_2026-12-24.md` holds the other rules, for rev B's copper, which rev C keeps.

| gate | asked here by | rev C |
|---|---|---|
| 1 ERC | `gen/draw.py` (final) | 0 errors, 6 warnings `pin_to_pin`, as rev B |
| 2a power pins by voltage | `gen/build_model.py`, every pin in every power state | 0 errors |
| 2b pair polarity | `tools/pair_polarity.py`, and the model's own rule; a turn is declared by part and pair | 25 pairs, 0 wrong |
| 2c pin numbers | `tools/check_part.py` (each pin cites its data sheet's line), `tools/compare_parts.py` | 0 blocking |
| 2d standard connectors | `gen/fmc_pins.py`, `tools/fmc_carriers.py` | 60 of 60 on every carrier |
| 3 path trace | `gen/draw.py` reads the schematic back through KiCad | the same as the model |
| 4 no word over another, none on a box that is not its own | `tools/sch_text_check.py` | 0 |
| 4 every part, net and chip that a comment names is there | `tools/sch_words_check.py` (`--planted`: three wrong names) | 0 |
| 5 DRC, parity | `tools/drc.py`, `tools/parity_check.py` | 0 errors, 0 unconnected; 1 warning, the spare probe via U1021_SPARE |
| 6 3D models, jacks at the edge | `tools/models3d.py`, `tools/jack_lands.py` | every part has one; 5 edge jacks right |
| 7, 18 silkscreen | `gen/jack_labels.py`, `tools/silk_marks.py`, `tools/marks_check.py` (no text off the board, none cut by a mask opening), `tools/shell_ink.py` (ink under every upright jack; nothing under the DC jack's live foot) | 134 of 134 marks at pin 1 |
| 8 parts and lands | `mfg/make_release.py`, `tools/check_lands.py` | 0 faults; Y1510 is sent in |
| 9 placement list | `mfg/make_release.py` | 57 footprints to look at in JLCPCB's preview |
| 10 revision and date | `tools/board_facts.py` | met |
| 11, 16 rail widths, currents, drops | `tools/neck_check.py`, `tools/rail_drop.py`, `tools/thin_joins.py` | 0 over. **Copper balance is not measured** |
| 12 hand-solder list empty | - | **no: the five end-launch jacks**, on purpose |
| 13 netlist review | the model's rules | 0 errors |
| 14 design equations | the model (regulators, dividers), `sim/lock/analog_loop.py`, `tools/coil_limit.py`, `tools/jack_range.py` | met |
| 15 fiducials, paste | `gen/floorplan.py`, `tools/marks_check.py` (copper in each: rev B's release has none, found 2026-12-26), `mfg/make_release.py` (no paste where nothing is fitted) | met |
| 17 ready to upload | `mfg/make_release.py`, `tools/check_order_notes.py` | met, but for the parcel with Y1510 |
| 19 clocks against the last revision | `tools/fastpath_same.py`, `tools/fastpath_lengths.py`; the station's: `tools/pair_check.py` | the fast path is rev B's, piece for piece |
| 20 net classes bind | `gen/netclass.py` names its nets; every check of a class fails when it judged nothing | met |
| 21 paddles' vias | `tools/paddle_vias.py`, in `tools/post_fixups.py` | met |
| 22 launches in the Gerbers | `tools/launch_check.py` | 21 launches, 96 relieved pads |
| 23 pages filled | `tools/fit_pdf.py`, `tools/page_fit.py` | met |
| 24 RF detours | `tools/detour_check.py` | 0 |
| 25 RF paths as laid | `sim/aslaid/cascade.py`, `sim/aslaid/chains.py` (each stretch between two devices by itself, both antenna jacks matched, 2026-12-29), `sim/aslaid/rail_loop.py` (the receive pair stable through the rail it shares, 2026-12-29) | the two chains are rev B's, with rev B's known shortfall (C5, DESIGN_NOTES 19.1). The transmit/receive switch's three lines are solved in 3D by themselves: 19.9 dB of return loss or better (`sim/field/TR_SWITCH.md`) |
| 26 to 28 RF parts at their pins | `tools/pin_distance.py`, `tools/cell_pads.py`, `tools/ground_check.py` | 0 over |
| 29 supply islands | the plan: each chain, the station clock, its drivers and the tone have a regulator each | by design |
| 30 stitching | `tools/ground_check.py`, `tools/revc_stitch.py` (2 mm on the tongue) | 0 faults |
| 31 isolation budget | `docs/DESIGN_NOTES.md`, `docs/REVC_PLAN.md` section 0 | computed, not measured; no cans |
| 32 RF lines on the filled board | `tools/rf_width.py`, `tools/ref_plane.py`, `tools/ground_check.py` | 0 |
| 33 accurate analog nets | `tools/ref_plane.py`, `tools/loop_pickup.py` | met for rev B's nets |
| 34, 35 plotted copper against the circuit, and again with every layer 0.045 mm smaller (0.05 would remove the 0.10 mm tracks) | `tools/net_plotted.py` | 3522 pins, 674 nets, 0 in pieces, 0 joined; 3 of 3 planted faults found |
| solder mask | `tools/mask_dams.py`, `tools/mask_plotted.py` | web 0.150 mm, opening to copper 0.095 mm |
