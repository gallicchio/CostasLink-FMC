#!/usr/bin/env python3
"""Hand repairs to the routed board of 2026-12-16 (build/d2r6: D+2, 168 mm, the input pairs laid as pairs, the three
analog rails' trunks on In4), applied to the router's output before tools/final_checks.py:
    python3 tools/hand_repair.py build/d2r6/CostasLink-FMC.kicad_pcb [out.kicad_pcb]     in place, or to out
The route left six nets in pieces. Every edit is listed below as data, in the order applied; each new run was found
by tools/one_net.py on tools/board_geometry.py's export with the edits before it applied (build/d2r6/fix/), its ends
joined here to the pad and via centres. (d2r3's repair is in git history; d2r5's was not committed.)
1. U790_TADJ, U790.6 to R791.1 (3.7 mm): walled in by the trunk stage's fan-out; out by a via to the back.
2. CLK_SEL_B and VAC_REF at U640 (the back): the 3V3_CMP trunk runs under U640's pins 1-4 on In4, so no via fits by
   pin 2, and CLKIN1_P's run out of pin 3 closed pin 2's way north on the back. CLKIN1_P (single-ended; VAC_REF is
   its other input) is laid again 0.2 mm further out, CLK_SEL_B then reaches R668.2 on the back, and VAC_REF leaves
   pin 4 by a via in its pad (the vias are filled and capped, docs/ORDER_NOTES.md) for In5 and back to pin 7.
3. The knot between U1200 (front) and U1201 (front), U651 (back) under U1200: EXP_RST_N, LD_TX and MAST_RX_EN in
   pieces. The planned pairs IN4 (In2) and IN5 (In5) run stacked along y 18.15 between the expanders, so every net
   between them crosses on an outer layer, and the two via places beside U1200.1 at x 59.2 held U651.2's ground via
   and U651.1's 3V3_A fan-out via from the trunk stage. U1200.1 (front) lies over U651.1 (back), so neither pad can
   take the other's via. So:
   - U651.2's ground via into its own pad (as d2r5);
   - U651.1's fan-out via and the trunk's last leg to it taken up; the trunk joined to C656's via at (60.7, 22.7),
     and U651.1 fed by a via in its own pad at (59.65, 20.65) and 0.3 mm on In4 to that via;
   - 5V0_A's feed from its trunk via (49.65, 16.75) laid again at 0.3 mm (was 0.2) without its layer-change via at
     (56.6, 15.1), the via MAST_RX_EN left U1201.3 by in d2r5;
   - C1203.2 (U1201's decoupling) given a ground via in its pad: the route left it and its fill island on the front
     with no via (the tidy found no room);
   - MAST_RX_EN (U1201's static enable for the mast feed, U1351) 174 mm round the west and south to its piece at
     x 137: every way east is taken once that via is in (tools/detour_check.py fails RF nets only). Its In2 run
     beside IN4 (x 37.8 to 47.35) is kept 0.28 mm from the pair, IN4_D's run north of it moved 0.08 mm to make room
     (tools/pair_check.py allows 5 mm of a pair within 0.25 mm of other copper);
   - EXP_RST_N, 58 mm round the east end to a new via north of R1200 (57.9, 11.7), as d2r5's, and its stub; its
     In2 run leaves IN4's side at once (it ran 8 mm beside the pair at 0.13 mm);
   - LD_RX (U1201.5) taken up to its via (60.3, 43.4), LD_TX (U1201.7) laid through its old place, LD_RX laid again
     beside it.
4. C1000.2's ground pad (the back) had no connection: MOSI threads between C1000's pads and down between C1000 and
   C1002, SPI_MOSI and an N2V5 via close the rest, and U1000.9 (N2V5, 1.6 x 0.9 mm on the front) lies over the pad,
   so no via fits in it. MOSI's back-side run from (22.5, 28.1) to (28.3, 46.4) is laid again on the inner layers
   between vias at those points (25.6 mm, a slow serial line), and C1000.2 joins C1002.2's ground on the back.
5. Five of the trunk stage's 3V3_CMP fan-out stubs at the window comparators, laid 0.3 mm wide 0.075 mm from the
   threshold vias (TH_*_F): narrowed to 0.2 mm.
6. The spurs the tidy left, as d2r5's: ADC_D4, D5 and D7 at the FMC connector, SIG_BAR3 east of U1201.10.
7. A ground via beside IN0_IN's, IN1_IN's and REFIN_TAP's vias, which had none within reach (tools/pair_check.py).
8. Feeders for N2V5 (two), VADJ and 2V5, whose far chips were over the rails' gate (tools/rail_drop.py).
9. The PA's paddle: the 8V0_PA trunk on In4 moved east of it, so that its ground vias fit (design review round 1).
10. The DC jack's diode D350 (SS34, B.Cu): pours of JACK_IN and 12V_JACK on B.Cu round its two pads, over the ground
   pour there, and six stitching vias out of their way (design review round 1).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

if "--inside" not in sys.argv:
    import subprocess
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:]))

import pcbnew  # noqa: E402

args = [a for a in sys.argv[1:] if a != "--inside"]
src = args[0]
dst = args[1] if len(args) > 1 else src
b = pcbnew.LoadBoard(src)
mm, FM = pcbnew.ToMM, pcbnew.FromMM
EPS = 2e-3

# 1. U790_TADJ
TADJ = [
    # out of U790.6 by a via to the back
    ('track', 'U790_TADJ', 'F.Cu', [(150.3936, 25.35), (150.8, 25.45), (151.2, 25.85)], 0.1),
    ('track', 'U790_TADJ', 'B.Cu', [(151.2, 25.85), (151.2, 28.5), (150.95, 28.75), (150.7457, 29.0252)], 0.1),
    ('via', 'U790_TADJ', (151.2, 25.85)),
]
# 2. U640: CLKIN1_P laid again, CLK_SEL_B, VAC_REF
U640 = [
    # CLKIN1_P's run out of U640.3, taken up
    ('rm_seg', 'CLKIN1_P', 'B.Cu', (22.2, 64.6), (22.3, 64.6)),
    ('rm_seg', 'CLKIN1_P', 'B.Cu', (22.3, 64.6), (22.5, 64.4)),
    ('rm_seg', 'CLKIN1_P', 'B.Cu', (22.5, 64.4), (22.5, 63.9)),
    ('rm_seg', 'CLKIN1_P', 'B.Cu', (22.5, 63.9), (22.7, 63.7)),
    ('rm_seg', 'CLKIN1_P', 'B.Cu', (22.7, 63.7), (23.6, 63.7)),
    # and laid again
    ('track', 'CLKIN1_P', 'B.Cu', [(21.8625, 64.65), (22.25, 64.55), (22.7, 64.55), (23.55, 63.7), (23.6, 63.7)], 0.1),
    # CLK_SEL_B
    ('track', 'CLK_SEL_B', 'B.Cu', [(21.8625, 64.15), (22.25, 64.05), (23.05, 63.25), (23.3641, 63.0522)], 0.1),
    # VAC_REF
    ('track', 'VAC_REF', 'In5.Cu', [(21.75, 65.25), (20.25, 66.75), (20.25, 67.7)], 0.1),
    ('track', 'VAC_REF', 'B.Cu', [(20.25, 67.7), (20.25, 66.25), (20.15, 65.8625)], 0.1),
    ('via', 'VAC_REF', (21.75, 65.25)),
    ('via', 'VAC_REF', (20.25, 67.7)),
]
# 3. the knot between U1200 and U1201
KNOT = [
    # U651.2's ground via into its pad; U651.1's fan-out via and the trunk's last leg taken up
    ('rm_seg', 'GND', 'B.Cu', (60.2, 19.7), (59.6, 19.7)),
    ('rm_seg', 'GND', 'B.Cu', (59.6, 19.7), (59.2, 20.1)),
    ('rm_via', 'GND', (59.2, 20.1)),
    ('via', 'GND', (60.45, 19.7)),
    ('rm_seg', '3V3_A', 'B.Cu', (60.2, 20.7), (59.6, 20.7)),
    ('rm_seg', '3V3_A', 'B.Cu', (59.6, 20.7), (59.2, 20.7)),
    ('rm_via', '3V3_A', (59.2, 20.7)),
    ('rm_seg', '3V3_A', 'In4.Cu', (59.4, 20.8), (59.2, 20.7)),
    ('rm_seg', '3V3_A', 'In4.Cu', (59.4, 20.8), (61.7, 23.1)),
    ('track', '3V3_A', 'In4.Cu', [(61.7, 23.1), (61.1, 22.5), (60.9, 22.5)], 0.3),
    # U651.1 fed by a via in its pad and In4 to C656's via
    ('track', '3V3_A', 'In4.Cu', [(59.65, 20.65), (60.65, 21.65), (60.65, 22.65), (60.7, 22.7)], 0.3),
    ('via', '3V3_A', (59.65, 20.65)),
    # 5V0_A's feed, taken up
    ('rm_seg', '5V0_A', 'In5.Cu', (55.5, 11.6), (55.5, 11.8)),
    ('rm_seg', '5V0_A', 'In5.Cu', (55.5, 11.8), (56.8, 13.1)),
    ('rm_seg', '5V0_A', 'In5.Cu', (56.8, 13.1), (56.8, 14.3)),
    ('rm_seg', '5V0_A', 'In5.Cu', (56.8, 14.3), (56.6, 14.5)),
    ('rm_seg', '5V0_A', 'In5.Cu', (56.6, 14.5), (56.6, 15.1)),
    ('rm_via', '5V0_A', (56.6, 15.1)),
    ('rm_seg', '5V0_A', 'In2.Cu', (56.6, 15.1), (52.6, 15.1)),
    ('rm_seg', '5V0_A', 'In2.Cu', (52.6, 15.1), (51.6, 16.1)),
    ('rm_seg', '5V0_A', 'In2.Cu', (51.6, 16.1), (50.3, 16.1)),
    ('rm_seg', '5V0_A', 'In2.Cu', (50.3, 16.1), (49.8, 16.6)),
    ('rm_seg', '5V0_A', 'In2.Cu', (49.8, 16.6), (49.65, 16.75)),
    # and laid again at 0.3 mm
    ('track', '5V0_A', 'In2.Cu', [(49.65, 16.75), (49.7, 16.75), (49.8, 16.75), (51.2, 15.35), (51.8, 15.35)], 0.3),
    ('track', '5V0_A', 'In5.Cu', [(51.8, 15.35), (55.5, 11.65), (55.5, 11.6)], 0.3),
    ('via', '5V0_A', (51.8, 15.35)),
    # C1203.2's ground (U1201's decoupling): its pad and its fill island on the front had no via (the route's tidy
    # found no room); a via in the pad, which MAST_RX_EN's run had to leave free
    ('via', 'GND', (60.05, 13.0)),
    # IN4_D's In2 run 0.08 mm north, so that MAST_RX_EN's run beside IN4 (from x 37.8 to 47.35) keeps 0.28 mm from the
    # pair: tools/pair_check.py allows 5 mm of a pair within 0.25 mm of other copper
    ('rm_seg', 'IN4_D', 'In2.Cu', (38.3, 16.2), (38.8, 16.7)),
    ('rm_seg', 'IN4_D', 'In2.Cu', (38.8, 16.7), (43.6, 16.7)),
    ('rm_seg', 'IN4_D', 'In2.Cu', (43.6, 16.7), (43.9, 16.4)),
    ('track', 'IN4_D', 'In2.Cu', [(38.3, 16.2), (38.72, 16.62), (43.68, 16.62), (43.9, 16.4)], 0.1),
    # MAST_RX_EN, 174 mm round the west and south (no way east once that via is in)
    ('track', 'MAST_RX_EN', 'F.Cu', [(58.2625, 15.7), (57.85, 15.6), (57.15, 15.6), (56.65, 15.1)], 0.1),
    ('track', 'MAST_RX_EN', 'In2.Cu', [(56.65, 15.1), (52.8, 15.1), (51.8, 14.1), (50.1, 14.1), (47.35, 16.85), (37.8, 16.85), (34.65, 13.7), (31.8, 13.7), (31.35, 13.25)], 0.1),
    ('track', 'MAST_RX_EN', 'B.Cu', [(31.35, 13.25), (31.05, 13.25), (27.45, 16.85), (27.45, 18.85), (27.8, 19.2)], 0.1),
    ('track', 'MAST_RX_EN', 'In5.Cu', [(27.8, 19.2), (27.8, 24.15)], 0.1),
    ('track', 'MAST_RX_EN', 'In2.Cu', [(27.8, 24.15), (27.8, 24.6), (31.3, 28.1), (31.65, 28.1)], 0.1),
    ('track', 'MAST_RX_EN', 'In5.Cu', [(31.65, 28.1), (32.0, 28.45), (32.8, 28.45), (37.2, 32.85), (38.95, 32.85)], 0.1),
    ('track', 'MAST_RX_EN', 'In2.Cu', [(38.95, 32.85), (39.5, 32.85), (39.8, 33.15), (40.15, 33.15), (41.25, 32.05), (43.35, 32.05), (44.75, 33.45), (57.6, 33.45), (66.75, 42.6), (68.05, 42.6), (68.1, 42.55), (72.15, 42.55), (72.2, 42.6), (73.2, 42.6), (74.55, 41.25), (74.55, 40.05), (74.85, 39.75), (78.35, 39.75), (82.5, 43.9), (82.5, 44.2)], 0.1),
    ('track', 'MAST_RX_EN', 'In5.Cu', [(82.5, 44.2), (86.15, 47.85), (88.15, 47.85), (90.75, 50.45), (90.75, 50.75), (93.05, 53.05), (94.4, 53.05)], 0.1),
    ('track', 'MAST_RX_EN', 'In2.Cu', [(94.4, 53.05), (96.45, 53.05), (103.75, 45.75), (110.2, 45.75), (110.25, 45.8), (117.3, 45.8), (117.55, 45.55), (126.75, 45.55), (128.4, 47.2), (130.5, 47.2), (130.65, 47.05), (131.15, 47.05), (132.65, 48.55)], 0.1),
    ('track', 'MAST_RX_EN', 'B.Cu', [(132.65, 48.55), (134.1, 48.55), (135.85, 50.3), (136.85, 50.3), (137.1, 50.05), (137.3582, 49.793)], 0.1),
    ('via', 'MAST_RX_EN', (56.65, 15.1)),
    ('via', 'MAST_RX_EN', (31.35, 13.25)),
    ('via', 'MAST_RX_EN', (27.8, 19.2)),
    ('via', 'MAST_RX_EN', (27.8, 24.15)),
    ('via', 'MAST_RX_EN', (31.65, 28.1)),
    ('via', 'MAST_RX_EN', (38.95, 32.85)),
    ('via', 'MAST_RX_EN', (82.5, 44.2)),
    ('via', 'MAST_RX_EN', (94.4, 53.05)),
    ('via', 'MAST_RX_EN', (132.65, 48.55)),
    # EXP_RST_N
    ('track', 'EXP_RST_N', 'F.Cu', [(60.5625, 20.65), (60.15, 20.55), (59.8, 20.2), (59.25, 20.2)], 0.1),
    # (the In2 run kept 0.25 mm from IN4's planned pair, as tools/pair_check.py asks: routed with the pairs' copper
    # widened by 0.16 mm a side)
    ('track', 'EXP_RST_N', 'In2.Cu', [(59.25, 20.2), (61.25, 20.2), (64.15, 17.3), (67.6, 17.3), (68.25, 16.65), (70.55, 16.65), (71.1, 17.2)], 0.1),
    ('track', 'EXP_RST_N', 'In5.Cu', [(71.1, 17.2), (71.55, 16.75), (71.75, 16.75), (74.15, 14.35), (81.15, 14.35), (81.3, 14.5)], 0.1),
    ('track', 'EXP_RST_N', 'F.Cu', [(81.3, 14.5), (81.1, 14.5), (79.95, 13.35), (79.95, 11.2)], 0.1),
    ('track', 'EXP_RST_N', 'In5.Cu', [(79.95, 11.2), (77.9, 11.2), (74.35, 7.65), (73.6, 7.65), (73.55, 7.6)], 0.1),
    ('track', 'EXP_RST_N', 'In2.Cu', [(73.55, 7.6), (73.2, 7.6), (72.05, 8.75), (69.15, 8.75), (68.75, 8.35)], 0.1),
    ('track', 'EXP_RST_N', 'B.Cu', [(68.75, 8.35), (68.75, 8.85), (64.5, 13.1), (61.9, 13.1), (61.7, 13.3), (61.7, 14.25)], 0.1),
    ('track', 'EXP_RST_N', 'In5.Cu', [(61.7, 14.25), (61.5, 14.05), (60.2, 14.05), (57.9, 11.75), (57.9, 11.7)], 0.1),
    ('via', 'EXP_RST_N', (59.25, 20.2)),
    ('via', 'EXP_RST_N', (71.1, 17.2)),
    ('via', 'EXP_RST_N', (81.3, 14.5)),
    ('via', 'EXP_RST_N', (79.95, 11.2)),
    ('via', 'EXP_RST_N', (73.55, 7.6)),
    ('via', 'EXP_RST_N', (68.75, 8.35)),
    ('via', 'EXP_RST_N', (61.7, 14.25)),
    ('via', 'EXP_RST_N', (57.9, 11.7)),
    ('track', 'EXP_RST_N', 'F.Cu', [(57.9, 11.7), (57.91, 12.444)], 0.15),
    # LD_RX's run taken up
    ('rm_seg', 'LD_RX', 'F.Cu', (58.95, 16.887), (58.95, 19.5)),
    ('rm_via', 'LD_RX', (58.95, 19.5)),
    ('rm_seg', 'LD_RX', 'In5.Cu', (59.1, 19.6), (58.95, 19.5)),
    ('rm_seg', 'LD_RX', 'In5.Cu', (59.4, 19.6), (59.1, 19.6)),
    ('rm_seg', 'LD_RX', 'In5.Cu', (60.3, 20.5), (59.4, 19.6)),
    ('rm_seg', 'LD_RX', 'In5.Cu', (60.3, 43.4), (60.3, 20.5)),
    # LD_TX
    ('track', 'LD_TX', 'F.Cu', [(59.95, 16.8875), (59.85, 17.3), (59.85, 18.85), (59.15, 19.55)], 0.1),
    ('track', 'LD_TX', 'In5.Cu', [(59.15, 19.55), (59.35, 19.75), (59.4, 19.75), (60.25, 20.6), (60.25, 32.45)], 0.1),
    ('track', 'LD_TX', 'In2.Cu', [(60.25, 32.45), (60.9, 33.1), (66.7, 33.1), (67.15, 33.55), (69.7, 33.55), (70.85, 32.4), (78.6, 32.4), (78.85, 32.15), (79.35, 32.15), (79.55, 32.35)], 0.1),
    ('track', 'LD_TX', 'In5.Cu', [(79.55, 32.35), (79.55, 34.55), (78.9, 35.2), (78.9, 38.15), (78.9, 38.2)], 0.1),
    ('via', 'LD_TX', (59.15, 19.55)),
    ('via', 'LD_TX', (60.25, 32.45)),
    ('via', 'LD_TX', (79.55, 32.35)),
    # LD_RX laid again
    ('track', 'LD_RX', 'F.Cu', [(58.95, 16.8875), (58.95, 17.3), (58.95, 19.15), (58.7, 19.4), (58.7, 20.4)], 0.1),
    ('track', 'LD_RX', 'In5.Cu', [(58.7, 20.4), (58.7, 20.55), (58.15, 21.1), (58.15, 31.3), (60.3, 33.45), (60.3, 43.35), (60.3, 43.4)], 0.1),
    ('via', 'LD_RX', (58.7, 20.4)),
]
# 4. C1000.2's ground
C1000 = [
    ('rm_seg', 'MOSI', 'B.Cu', (22.5, 23.0), (22.5, 28.8)),
    ('track', 'MOSI', 'B.Cu', [(22.5, 23.0), (22.5, 28.1)], 0.1),
    ('via', 'MOSI', (22.5, 28.1)),
    ('rm_seg', 'MOSI', 'B.Cu', (22.5, 28.8), (24.0, 30.3)),
    ('rm_seg', 'MOSI', 'B.Cu', (24.0, 30.3), (24.0, 31.1)),
    ('rm_seg', 'MOSI', 'B.Cu', (24.0, 31.1), (24.9, 31.1)),
    ('rm_seg', 'MOSI', 'B.Cu', (24.9, 31.1), (25.4, 31.6)),
    ('rm_seg', 'MOSI', 'B.Cu', (25.4, 31.6), (25.4, 33.4)),
    ('rm_seg', 'MOSI', 'B.Cu', (25.4, 33.4), (25.9, 33.9)),
    ('rm_seg', 'MOSI', 'B.Cu', (25.9, 33.9), (25.9, 37.4)),
    ('rm_seg', 'MOSI', 'B.Cu', (25.9, 37.4), (27.0, 38.5)),
    ('rm_seg', 'MOSI', 'B.Cu', (27.0, 38.5), (27.0, 41.8)),
    ('rm_seg', 'MOSI', 'B.Cu', (27.0, 41.8), (26.9, 41.8)),
    ('rm_seg', 'MOSI', 'B.Cu', (26.9, 41.8), (26.6, 42.1)),
    ('rm_seg', 'MOSI', 'B.Cu', (26.6, 42.1), (26.6, 42.8)),
    ('rm_seg', 'MOSI', 'B.Cu', (26.6, 42.8), (28.3, 44.5)),
    ('rm_seg', 'MOSI', 'B.Cu', (28.3, 44.5), (28.3, 46.4)),
    # C1000.2 to C1002.2 on the back
    ('track', 'GND', 'B.Cu', [(24.5, 31.63), (24.8, 31.45), (25.75, 31.45), (26.02, 31.55)], 0.25),
    # MOSI between the two vias
    ('track', 'MOSI', 'F.Cu', [(22.5, 28.1), (22.45, 28.1), (20.6, 29.95)], 0.1),
    ('track', 'MOSI', 'In5.Cu', [(20.6, 29.95), (17.5, 33.05), (17.35, 33.05), (16.95, 33.45), (16.95, 34.0)], 0.1),
    ('track', 'MOSI', 'In2.Cu', [(16.95, 34.0), (19.05, 36.1), (19.05, 36.85), (22.45, 40.25), (23.0, 40.25), (28.25, 45.5), (28.25, 46.35), (28.3, 46.4)], 0.1),
    ('via', 'MOSI', (20.6, 29.95)),
    ('via', 'MOSI', (16.95, 34.0)),
]
# 5. the trunk stage's 3V3_CMP fan-out stubs at the window comparators, 0.3 mm: 0.075 mm from the TH_ vias
STUBS = [
    ('widen', '3V3_CMP', 'F.Cu', (19.8, 33.6), (19.6, 33.6), 0.20),
    ('widen', '3V3_CMP', 'F.Cu', (19.8, 42.9), (19.6, 42.9), 0.20),
    ('widen', '3V3_CMP', 'F.Cu', (19.8, 49.1), (19.6, 49.1), 0.20),
    ('widen', '3V3_CMP', 'F.Cu', (19.8, 52.2), (19.6, 52.2), 0.20),
    ('widen', '3V3_CMP', 'F.Cu', (19.8, 58.4), (19.6, 58.4), 0.20),
]
# 6. the spurs the tidy left (as d2r5, but for ADC_D10's)
SPURS = [
    ("rm_seg", "ADC_D4", "B.Cu", (11.5875, 39.475), (11.6, 39.5)),
    ("rm_seg", "ADC_D4", "B.Cu", (11.6, 39.5), (11.9, 39.8)),
    ("rm_seg", "ADC_D5", "B.Cu", (11.975, 38.1875), (12.0, 38.2)),
    ("rm_seg", "ADC_D5", "B.Cu", (12.0, 38.2), (12.0, 38.5)),
    ("rm_seg", "ADC_D7", "B.Cu", (10.3667, 39.7), (10.4, 39.7)),
    ("rm_seg", "ADC_D7", "B.Cu", (10.4, 39.7), (10.6, 39.9)),
    ("rm_seg", "SIG_BAR3", "F.Cu", (61.75, 15.7), (61.1375, 15.7)),
]


def P(x, y):
    return pcbnew.VECTOR2I(FM(x), FM(y))


def near(v, p):
    return abs(mm(v.x) - p[0]) < EPS and abs(mm(v.y) - p[1]) < EPS


GONE = []


def segs(net, layer, p, q):
    L = b.GetLayerID(layer)
    return [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetname() == net and t.GetLayer() == L
            and t not in GONE
            and ((near(t.GetStart(), p) and near(t.GetEnd(), q)) or (near(t.GetStart(), q) and near(t.GetEnd(), p)))]


def rm_seg(net, layer, p, q):
    hits = segs(net, layer, p, q)
    assert len(hits) == 1, (net, layer, p, q, len(hits))
    GONE.extend(hits)


def rm_all(net, layer, p, q):
    """a spur laid there and back: every track of the net on that layer between those ends"""
    hits = segs(net, layer, p, q)
    assert hits, (net, layer, p, q)
    GONE.extend(hits)


def rm_via(net, p):
    hits = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == net and near(t.GetPosition(), p)]
    assert len(hits) == 1, (net, p, len(hits))
    GONE.extend(hits)


def widen(net, layer, p, q, w):
    hits = segs(net, layer, p, q)
    assert len(hits) == 1, (net, layer, p, q, len(hits))
    hits[0].SetWidth(FM(w))


def track(net, layer, pts, w):
    n = b.FindNet(net)
    assert n, net
    for p, q in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(P(*p))
        t.SetEnd(P(*q))
        t.SetWidth(FM(w))
        t.SetLayer(b.GetLayerID(layer))
        t.SetNet(n)
        b.Add(t)


def via(net, p):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(P(*p))
    v.SetWidth(FM(0.45))
    v.SetDrill(FM(0.25))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetRemoveUnconnected(True)           # as the router's vias: no land on an inner layer it does not join
    v.SetKeepStartEnd(True)
    v.SetNet(b.FindNet(net))
    b.Add(v)


# 7. A ground via beside three vias of the input networks that had none within reach (tools/pair_check.py: 1.5 mm for
# an RF net's via, 2.5 mm for a fast net's or a pulse line's). The inner ground planes join them when the zones are
# filled. (IN0_JACK's, 1.56 mm from ground, has no place nearer: the 3.8 V buck's switch node and IN1_JACK hem it in.)
RETURN = [
    ('via', 'GND', (27.7, 32.6)),       # IN0_IN at (28.4, 33.0): 0.81 mm (was 3.52)
    ('via', 'GND', (28.15, 27.3)),      # IN1_IN at (28.4, 27.8): 0.56 mm (was 4.22)
    ('via', 'GND', (158.85, 26.5)),     # REFIN_TAP at (159.5, 26.6): 0.66 mm (was 1.51), 0.21 mm from its via
]


# 8. Feeders for the three rails that tools/rail_drop.py (each island of a pour its own node, 2026-12-16) found over its
# 250 mOhm and 40 mV: each from a part of the rail near its source to its far chips, 0.5 mm (2V5's 0.8) and mostly on
# the outer layers' 1 oz, routed by tools/one_net.py one after another.
FEEDERS = [
    # N2V5 from U340's side to the south edge's west end (U1001: 323 mOhm)
    ('track', 'N2V5', 'In5.Cu', [(28.05, 31.65), (26.7, 31.6), (24.75, 33.55)], 0.5),
    ('track', 'N2V5', 'B.Cu', [(24.75, 33.55), (24.75, 35.65), (24.5, 35.9), (24.5, 36.65), (25.05, 37.2), (25.05, 39.45), (24.65, 39.85), (24.65, 41.6), (28.95, 45.9), (28.95, 47.4), (27.55, 48.8), (26.6, 48.8), (25.0, 50.4), (25.0, 51.6)], 0.5),
    ('track', 'N2V5', 'In2.Cu', [(25.0, 51.6), (25.7, 52.3), (25.7, 52.85)], 0.5),
    ('track', 'N2V5', 'B.Cu', [(25.7, 52.85), (26.5, 52.85)], 0.45),   # (the via's width: 0.09 mm from TH_IW2)
    ('track', 'N2V5', 'B.Cu', [(26.5, 52.85), (28.65, 55.0), (29.85, 55.0), (32.25, 57.4), (32.25, 57.9)], 0.5),
    ('track', 'N2V5', 'F.Cu', [(32.25, 57.9), (33.0, 57.9), (41.65, 66.55), (43.85, 66.55), (44.1, 66.8)], 0.5),
    ('via', 'N2V5', (24.75, 33.55)),
    ('via', 'N2V5', (25.0, 51.6)),
    ('via', 'N2V5', (25.7, 52.85)),
    ('via', 'N2V5', (32.25, 57.9)),
    # N2V5 from the middle to the south edge's east end (U1030, D1030: 297 and 299 mOhm)
    ('track', 'N2V5', 'B.Cu', [(80.2, 34.8), (80.2, 40.1)], 0.5),
    ('track', 'N2V5', 'F.Cu', [(80.2, 40.1), (80.2, 41.1), (82.7, 43.6), (82.8, 43.6), (83.8, 44.6), (83.8, 49.65), (84.55, 50.4)], 0.5),
    ('track', 'N2V5', 'B.Cu', [(84.55, 50.4), (86.55, 52.4), (86.55, 54.25), (91.15, 58.85), (91.15, 60.3), (92.7, 61.85), (92.75, 63.57)], 0.5),
    ('via', 'N2V5', (80.2, 40.1)),
    ('via', 'N2V5', (84.55, 50.4)),
    # 2V5, 0.8 mm, from near U250 (x 89) to the reference chips at the north-east corner (U650, U652, D650: 52 mV at
    # the rail's 230 mA)
    ('track', '2V5', 'B.Cu', [(88.6, 51.5), (98.3, 51.5), (105.65, 44.15), (106.9, 44.15), (107.45, 43.6), (107.45, 40.45), (107.0, 40.0), (107.0, 35.95), (110.35, 32.6), (110.35, 30.4), (108.9, 28.95), (108.9, 27.4), (112.3, 24.0)], 0.8),
    ('track', '2V5', 'F.Cu', [(112.3, 24.0), (121.2, 24.0), (122.35, 22.85), (126.45, 22.85)], 0.8),
    ('track', '2V5', 'B.Cu', [(126.45, 22.85), (127.3, 22.0), (131.3, 22.0), (135.6, 17.7), (140.0, 17.7)], 0.8),
    ('track', '2V5', 'In5.Cu', [(140.0, 17.7), (140.8, 18.5), (142.45, 18.5), (143.45, 17.5)], 0.8),
    ('track', '2V5', 'In2.Cu', [(143.45, 17.5), (146.75, 17.5)], 0.8),
    ('track', '2V5', 'B.Cu', [(146.75, 17.5), (150.15, 17.5)], 0.8),
    ('track', '2V5', 'In2.Cu', [(150.15, 17.5), (150.35, 17.5), (151.6, 16.3)], 0.8),
    ('via', '2V5', (112.3, 24.0)),
    ('via', '2V5', (126.45, 22.85)),
    ('via', '2V5', (140.0, 17.7)),
    ('via', '2V5', (143.45, 17.5)),
    ('via', '2V5', (146.75, 17.5)),
    ('via', '2V5', (150.15, 17.5)),
    # VADJ's one link between its two pour islands by the FMC connector, 0.15 mm and 5.1 mm on In4 (33 mOhm, paid by
    # every chip on the south branch; U1150: 252 mOhm): widened to 0.38 mm, as far as a ground via at (10.45, 15.45)
    # allows (0.2 mm from its hole). (A 34 mm shortcut on the back beside the In4 link from (43.1, 41.1) to (60.9, 34.8) was tried first: it
    # saved 1 mOhm, and is not laid.)
    ('widen', 'VADJ', 'In4.Cu', (10.7, 15.2), (7.1, 18.8), 0.38),
]


# 9. The PA's paddle (U770.13, 1.45 mm at (150.285, 6.0)): the route's 8V0_PA trunk on In4 (0.5 mm) ran through it, so
# tools/paddle_vias.py found room for 2 of the nine ground vias Mini-Circuits' layout puts there (S1 had nine, on the
# board of 2026-12-08). Found by Kimi K3.1 Pro and GPT-6.3 Astra, design review round 1 (2026-12-16). The trunk is
# laid again east of the paddle at 0.2 mm (the PA's 175 mA at most; IPC-2221 inner allows 0.22 A for 10 C), between
# the paddle's grid (its vias reach x 151.01) and the output line's ground fence (x 151.722); the post-fixups then put
# 5 more vias in the paddle (7 in all). The PA's ground lead at 2 m/s: 93 C before, 82 C after (sim/thermal.py).
PA_PADDLE = [
    ("rm_seg", "8V0_PA", "In4.Cu", (153.2, 2.6), (150.6, 5.2)),
    ("rm_seg", "8V0_PA", "In4.Cu", (150.6, 5.2), (150.6, 6.9)),
    ("rm_seg", "8V0_PA", "In4.Cu", (150.6, 6.9), (150.1, 7.4)),
    ("rm_seg", "8V0_PA", "In4.Cu", (150.1, 7.4), (149.4, 7.4)),
    ("track", "8V0_PA", "In4.Cu", [(153.2, 2.6), (151.25, 4.55), (151.25, 7.4), (149.4, 7.4)], 0.2),
]

# 10. The DC jack's diode (D350, SS34 on B.Cu at (154.1, 41.0); JACK_IN its pad 1 at y 39.0, 12V_JACK its pad 2 at
# y 43.0). Its pads were bare, joined by 0.2 mm tracks: the route laid 12V_JACK and JACK_IN, which copper.HEAVY gives
# 1.2 and 1.0 mm, at 0.2, and no gate saw it, because the model feeds 12V_BUS from U200 alone and gives the jack's
# path no current (design review round 1: found while checking Kimi K3.1 Pro's G1-1). The jack carries the card
# (about 1 A) and both mast feeds (0.5 A each): 2.5 A is 1.25 W in the diode, whose 70 C/W is for 5 x 5 mm pads
# (ss34.txt L79) and whose junction is rated to 125 C (L80). B.Cu here is the ground pour's outer layer (In6 is the
# plane under it), so a supply pour costs no line its reference. JACK_IN from the diode to the vias that feed U350
# and C350; 12V_JACK from the diode to J350.1. The six ground vias at x 155.925 and 157.275 are stitching (no track
# ends in them) and would cut the 12V_JACK pour into 0.35 mm necks.
JACK_DIODE = [
    ("rm_via", "GND", (155.925, 41.2)), ("rm_via", "GND", (155.925, 42.4)), ("rm_via", "GND", (155.925, 43.6)),
    ("rm_via", "GND", (157.275, 38.8)), ("rm_via", "GND", (157.275, 40.0)), ("rm_via", "GND", (157.275, 41.2)),
    ("pour", "JACK_IN", "B.Cu", [(151.9, 35.4), (155.6, 35.4), (155.6, 40.7), (151.9, 40.7)], 3),
    ("pour", "12V_JACK", "B.Cu", [(152.9, 44.7), (152.9, 41.2), (156.1, 41.2), (156.1, 39.0), (157.0, 38.0),
                                  (157.0, 36.6), (157.2, 34.2), (159.8, 34.2), (159.8, 39.4), (157.2, 42.0),
                                  (155.6, 44.7)], 2),
]


def pour(net, layer, pts, prio):
    """a zone of the net over the layer's ground pour: full to SMD pads, spokes to a hole's pad"""
    z = pcbnew.ZONE(b)
    z.SetLayer(b.GetLayerID(layer))
    z.SetNet(b.FindNet(net))
    z.SetZoneName("hand pour %s" % net)
    z.SetAssignedPriority(prio)
    z.SetLocalClearance(FM(0.2))
    z.SetMinThickness(FM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)
    z.SetThermalReliefGap(FM(0.3))
    z.SetThermalReliefSpokeWidth(FM(0.5))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    ol = z.Outline()
    ol.NewOutline()
    for p in pts:
        ol.Append(FM(p[0]), FM(p[1]))
    b.Add(z)


OPS = {"rm_seg": rm_seg, "rm_all": rm_all, "rm_via": rm_via, "track": track, "via": via, "widen": widen, "pour": pour}
for name, ops in (("1. U790_TADJ", TADJ), ("2. U640: CLKIN1_P laid again, CLK_SEL_B, VAC_REF", U640),
                  ("3. the knot between U1200 and U1201", KNOT), ("4. C1000.2's ground", C1000),
                  ("5. five 3V3_CMP stubs narrowed", STUBS), ("6. spurs", SPURS),
                  ("7. return vias", RETURN), ("8. rail feeders", FEEDERS),
                  ("9. the PA's paddle cleared of the 8V0_PA trunk", PA_PADDLE),
                  ("10. the DC jack's diode given copper", JACK_DIODE)):
    n_rm = len(GONE)
    n_add = sum(len(op[3]) - 1 if op[0] == "track" else 1 for op in ops if op[0] in ("track", "via", "pour"))
    for op in ops:
        OPS[op[0]](*op[1:])
    n_w = sum(1 for op in ops if op[0] == "widen")
    print("%s: %d items taken up, %d tracks and vias laid%s" % (name, len(GONE) - n_rm, n_add,
                                                               ", %d widened" % n_w if n_w else ""))
for item in GONE:
    b.Delete(item)      # Delete, not Remove: a removed item's wrapper, once collected, corrupts the board (post_fixups.py)
pcbnew.SaveBoard(dst, b)
print("saved %s" % dst)
