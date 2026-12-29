#!/usr/bin/env python3
"""A Schottky diode at each antenna feed (D1301, D1351; 2026-12-29), put onto rev C's routed board with the copper that joins it.

    python3 tools/revc_feed_diodes.py IN.kicad_pcb OUT.kicad_pcb        after tools/revc_review.py; page coordinates; says so when they are there

A short plugged on to a live feed makes the feed's 1 uH pull U1351's output below ground (sim/circuit/mast_feed.py). The diode stands on the back at the coil's foot, where the
current comes from: the feed's own 0.2 mm track then lies between it and the chip, and its 0.1 ohm keeps most of the current out of the chip. Each is a copy of D350, the SS34
that the DC jack has: a part, a land and a height that are on the board already. The ground pad stands on ground vias (filled and capped in this order)."""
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

# reference: the feed's net, its place, where its cathode is to lie, the feed's via at the coil's foot, the track from there into the cathode's pad, ground vias to add
PARTS = {"D1351": ("MRX_FEED", (185.55, 84.60), (185.55, 82.60), (184.10, 80.80), [(184.10, 80.80), (185.20, 81.80)], [(185.10, 86.30)]),
         "D1301": ("MTX_FEED", (182.20, 28.80), (180.20, 28.80), (181.439, 27.246), [(181.439, 27.246), (180.50, 28.20)], [(183.70, 29.50), (184.70, 29.50)])}
WIDTH = 0.5


def V(p):
    return pcbnew.VECTOR2I(pcbnew.FromMM(p[0]), pcbnew.FromMM(p[1]))


def near(a, p, d=0.03):
    return math.hypot(pcbnew.ToMM(a.x) - p[0], pcbnew.ToMM(a.y) - p[1]) < d


def main(src, out):
    b = pcbnew.LoadBoard(src)
    if all(b.FindFootprintByReference(r) for r in PARTS):
        print("revc_feed_diodes: they are on the board already")
        return 0
    d350 = b.FindFootprintByReference("D350")
    for ref, (net, at, k, via, way, vias) in PARTS.items():
        n = b.FindNet(net)
        if not any(t.GetClass() == "PCB_VIA" and t.GetNetname() == net and near(t.GetPosition(), via) for t in b.GetTracks()):
            sys.exit("no via of %s at %s: another board?" % (net, via))
        f = d350.Duplicate(True).Cast()
        f.SetReference(ref)
        f.SetPath(pcbnew.KIID_PATH())
        b.Add(f)
        f.SetPosition(V(at))
        for rot in (0, 90, 180, 270):
            f.SetOrientationDegrees(rot)
            if near(f.FindPadByNumber("1").GetPosition(), k, 0.06):
                break
        else:
            sys.exit("%s has no turn that puts its cathode at %s" % (ref, k))
        f.FindPadByNumber("1").SetNet(n)
        f.FindPadByNumber("2").SetNet(b.FindNet("GND"))
        for p, q in zip(way, way[1:]):
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(V(p)); t.SetEnd(V(q)); t.SetLayer(pcbnew.B_Cu); t.SetWidth(pcbnew.FromMM(WIDTH)); t.SetNet(n)
            b.Add(t)
        for p in vias:
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(V(p)); v.SetWidth(pcbnew.FromMM(0.45)); v.SetDrill(pcbnew.FromMM(0.25)); v.SetNet(b.FindNet("GND"))
            b.Add(v)
        print("revc_feed_diodes: %s at (%.2f, %.2f), turned %g, a copy of D350" % (ref, at[0], at[1], rot))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(out)
    return 0


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--inside"]
    sys.exit(main(*[os.path.abspath(x) for x in a[:2]]))
