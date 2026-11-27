#!/usr/bin/env python3
"""The board the as-laid RF checks read, before the routing is finished: the planned copper (the 50 ohm lines, their
fences and ground vias, the launches' voids: laid first by gen/copper.py and never moved after) with the ground fills
of the finished board (gen/copper.ground_fills) poured and filled.

    python3 sim/aslaid/rf_board.py [planned.kicad_pcb] [out.kicad_pcb]

Defaults: build/planV/CostasLink-FMC.kicad_pcb (COSTASLINK_PLANNED=1 gen/board.py) -> build/aslaid/rf_planned.kicad_pcb.
The checks then run with ASLAID_PCB pointing at the output; on the routed board they run on hardware/ as it is.
What this board cannot show: a routed signal track on the top beside a 50 ohm line, which takes the pour (the line's
coplanar ground) away there. gates.py's coplanar check runs on the routed board for that.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools"))
IN = os.path.join(ROOT, "build", "planV", "CostasLink-FMC.kicad_pcb")
OUT = os.path.join(ROOT, "build", "aslaid", "rf_planned.kicad_pcb")

if __name__ == "__main__" and "--inside" not in sys.argv:
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT))

import pcbnew                                                           # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "gen"))
import floorplan as F                                                   # noqa: E402
import netclass as NC                                                   # noqa: E402


def zone(board, net, layer, clearance, min_width, solid=True):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(board.FindNet(net))
    ol = z.Outline()
    ol.NewOutline()
    for x, y in [(0, 0), (F.L, 0), (F.L, F.W), (0, F.W)]:
        ol.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    z.SetLocalClearance(pcbnew.FromMM(clearance))
    z.SetMinThickness(pcbnew.FromMM(min_width))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(z)
    return z


def main():
    args = [a for a in sys.argv[1:] if a != "--inside"]
    src = args[0] if args else IN
    dst = args[1] if len(args) > 1 else OUT
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    board = pcbnew.LoadBoard(src)
    # the zones the finished board gets (gen/copper.ground_fills), the top's at the CPWG gap
    import stack as ST
    ids = {"In1.Cu": pcbnew.In1_Cu, "In2.Cu": pcbnew.In2_Cu, "In3.Cu": pcbnew.In3_Cu, "In4.Cu": pcbnew.In4_Cu,
           "In5.Cu": pcbnew.In5_Cu, "In6.Cu": pcbnew.In6_Cu}
    zs = [zone(board, "GND", ids[n], 0.2, 0.2) for n in ST.GROUND] + \
         [zone(board, "GND", pcbnew.F_Cu, NC.RF_GAP, 0.25), zone(board, "GND", pcbnew.B_Cu, 0.2, 0.25, solid=False)] + \
         [zone(board, "GND", ids[n], 0.2, 0.25) for n in ST.FILLS if n in ids]
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(dst)
    print("rf_board: %s -> %s (%d zones filled)" % (os.path.relpath(src, ROOT), os.path.relpath(dst, ROOT), len(zs)))


if __name__ == "__main__":
    main()
