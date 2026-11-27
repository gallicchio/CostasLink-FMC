#!/usr/bin/env python3
"""The vias whose hole stands in an SMD pad, on a routed board: how many, and where.

    python3 tools/via_in_pad.py [board.kicad_pcb]

Not a fault: the RF shunts' and bypass capacitors' ground vias are in or at their pads on purpose (CLAUDE_PCB.md
section 14, gates 27 and 28), the fan-out puts a pin's via in the pad of that pin's own part where one stands in
front of it, and stacked parts on the two faces share one. But an open hole in a pad draws the solder down it, so
the board must be ordered with its vias filled and capped ("Via Covering: Epoxy Filled & Capped", which JLCPCB
gives free on six layers and more; docs/TO_FETCH.md). This prints the count for that note. Exposed pads and tabs
(over 1.2 mm both ways) are left out: their vias are meant to take solder or are under the part.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))

if "--inside" not in sys.argv:
    import subprocess
    import kienv
    r = subprocess.run(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT, text=True,
                       capture_output=True)
    sys.stdout.write("\n".join(ln for ln in r.stdout.splitlines() if ln.strip() and "Font '" not in ln) + "\n")
    if r.returncode:
        sys.stderr.write(r.stderr[-2000:])
    sys.exit(r.returncode)

import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    pcb = os.path.abspath(args[0]) if args else BI.PCB
    b = pcbnew.LoadBoard(pcb)
    to = pcbnew.ToMM
    pads = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or not p.GetNumber():
                continue
            bb = p.GetBoundingBox()
            if to(bb.GetWidth()) > 1.2 and to(bb.GetHeight()) > 1.2:
                continue
            pads.append((to(bb.GetX()), to(bb.GetY()), to(bb.GetRight()), to(bb.GetBottom()), fp.GetReference(),
                         p.GetNumber(), p.GetNetname(), fp.GetPadCount()))
    two, chip, other = set(), set(), []
    for t in b.GetTracks():
        if t.GetClass() != "PCB_VIA":
            continue
        q = t.GetPosition()
        x, y, r = to(q.x), to(q.y), to(t.GetDrill()) / 2
        for (x0, y0, x1, y1, ref, num, net, npads) in pads:
            qx, qy = min(max(x, x0), x1), min(max(y, y0), y1)
            if math.hypot(qx - x, qy - y) < r:
                (two if npads == 2 else chip).add((round(x, 2), round(y, 2)))
                if net != t.GetNetname():
                    other.append("%s.%s (%s) and a via of %s at (%.2f, %.2f)" % (ref, num, net, t.GetNetname(), x, y))
    print("via_in_pad: %d vias with their hole in a two-pad part's pad, %d in a chip's or a jack's pin; order the board "
          "with its vias filled and capped" % (len(two), len(chip)))
    for ln in other:
        print("   A VIA OF ANOTHER NET IN A PAD: " + ln)
    return 1 if other else 0


if __name__ == "__main__":
    sys.exit(main())
