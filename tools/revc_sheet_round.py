#!/usr/bin/env python3
"""What a second reading of every data sheet asked for (2026-12-29, DESIGN_NOTES 19.26), put onto rev C's routed board.

    python3 tools/revc_sheet_round.py IN.kicad_pcb OUT.kicad_pcb        after tools/revc_feed_diodes.py; page coordinates; says so when they are there

D340 holds -2.5 V at ground when +2.5 V dies after it, on the back beside that rail's own via. R1719 lets a charged antenna cable empty at the T/R switch's ANT jack: it stands beside
R1720, behind whose 1 kohm the jack's line does not see it. Seven values change on lands that stay."""
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
if "--inside" not in sys.argv:
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT))

import pcbnew                                                           # noqa: E402

# reference: the part it is a copy of, its place, {pad: (net, where that pad is to lie)}, tracks (net, width, points), ground vias
PARTS = {"D340": ("D1400", (58.0, 47.6), {"1": ("GND", (59.65, 47.6)), "2": ("N2V5", (56.35, 47.6))}, [("N2V5", 0.5, [(55.9, 47.7), (56.35, 47.6)])], [(60.05, 48.6)]),
         "R1719": ("R1306", (231.3, 61.1), {"1": ("ANT_CAL", (231.3, 61.61)), "2": ("GND", (231.3, 60.59))}, [("ANT_CAL", 0.2, [(232.5, 61.5), (232.3, 61.61), (231.3, 61.61)])], [])}
VALUES = {"R324": "12k", "R334": "12k", "C1502": "1u", "C1592": "1u", "C1662": "1u", "C1240": "1u", "C1241": "1u"}


def V(p):
    return pcbnew.VECTOR2I(pcbnew.FromMM(p[0]), pcbnew.FromMM(p[1]))


def near(a, p, d=0.05):
    return math.hypot(pcbnew.ToMM(a.x) - p[0], pcbnew.ToMM(a.y) - p[1]) < d


def main(src, out):
    b = pcbnew.LoadBoard(src)
    if all(b.FindFootprintByReference(r) for r in PARTS):
        print("revc_sheet_round: they are on the board already")
        return 0
    for ref, (like, at, pads, tracks, vias) in PARTS.items():
        m = b.FindFootprintByReference(like)
        f = m.Duplicate(True).Cast()
        f.SetReference(ref)
        f.SetPath(pcbnew.KIID_PATH())
        b.Add(f)
        f.SetPosition(V(at))
        for rot in (0, 90, 180, 270):
            f.SetOrientationDegrees(rot)
            if all(near(f.FindPadByNumber(n).GetPosition(), q) for n, (_, q) in pads.items()):
                break
        else:
            sys.exit("%s has no turn that puts its pads there: %s" % (ref, [(p.GetNumber(), pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)) for p in f.Pads()]))
        for n, (net, _) in pads.items():
            f.FindPadByNumber(n).SetNet(b.FindNet(net))
        for net, w, way in tracks:
            for p, q in zip(way, way[1:]):
                t = pcbnew.PCB_TRACK(b)
                t.SetStart(V(p)); t.SetEnd(V(q)); t.SetLayer(f.GetLayer()); t.SetWidth(pcbnew.FromMM(w)); t.SetNet(b.FindNet(net))
                b.Add(t)
        for p in vias:
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(V(p)); v.SetWidth(pcbnew.FromMM(0.45)); v.SetDrill(pcbnew.FromMM(0.25)); v.SetNet(b.FindNet("GND"))
            b.Add(v)
        print("revc_sheet_round: %s at (%.2f, %.2f), turned %g, a copy of %s" % (ref, at[0], at[1], rot, like))
    for ref, v in VALUES.items():
        f = b.FindFootprintByReference(ref)
        print("revc_sheet_round: %s %s -> %s" % (ref, f.GetValue(), v))
        f.SetValue(v)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(out)
    return 0


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--inside"]
    sys.exit(main(*[os.path.abspath(x) for x in a[:2]]))
