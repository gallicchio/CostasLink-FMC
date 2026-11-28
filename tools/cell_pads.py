#!/usr/bin/env python3
"""Does every part placed by hand in a chip's cell stand the way round its cell says? (gen/floorplan.py CELLS: for
each part "the pad that faces what it serves".)

    python3 tools/cell_pads.py [board.kicad_pcb]      default hardware/CostasLink-FMC.kicad_pcb; exit 1 if one does not

Read from the board, not from the cell: for each part, the pad the cell names must be nearer than the part's other
pad to the chip's nearest pin on that pad's net. (2026-11-27: the placer turns a back-side part's y direction over,
and all thirteen comparators' bypass capacitors, placed on the back that morning, stood with their ground pad under
the supply pins' via: 21 shorts after a 63 minute route. This takes a second on the placed board.)
A part whose named pad's net is not on the chip (it serves another part of the cell) is listed and not judged.
"""
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))

if __name__ == "__main__" and "--inside" not in sys.argv:
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT))

import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402
import floorplan as F                                                   # noqa: E402


# parts whose named pad is rightly the farther one from the pin, with the reason
BY_DESIGN = {"C742": "its supply pad is at pin 24's via, in the pocket at the modulator's north-west corner; the pin itself "
                     "is over the middle of the capacitor"}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = os.path.abspath(args[0]) if args else BI.PCB
    board = pcbnew.LoadBoard(path)
    mm = pcbnew.ToMM

    def pads(ref):
        fp = board.FindFootprintByReference(ref)
        if fp is None:
            return None
        return [(p.GetNumber(), p.GetNetname(), mm(p.GetPosition().x), mm(p.GetPosition().y)) for p in fp.Pads() if p.GetNumber()]
    n = bad = unjudged = 0
    for u, cell in sorted(F.CELLS.items()):
        chip = pads(u)
        if chip is None:
            continue
        for ref, spec in sorted(cell.items()):
            pp = pads(ref)
            if pp is None:
                continue
            named = [q for q in pp if q[0] == spec[0]]
            other = [q for q in pp if q[0] != spec[0]]
            if not named or not other:
                print("   %s in %s's cell: no pad %s" % (ref, u, spec[0]))
                bad += 1
                continue
            net = named[0][1]
            pins = [c for c in chip if c[1] == net]
            if not pins:
                unjudged += 1
                continue
            n += 1
            # the pin it serves: the chip's pin on that net nearest the named pad (a supply is on several pins)
            d_named, pin = min((math.hypot(q[2] - c[2], q[3] - c[3]), c) for q in named for c in pins)
            d_other = min(math.hypot(q[2] - pin[2], q[3] - pin[3]) for q in other)
            if d_named > d_other + 0.05:
                if ref in BY_DESIGN:
                    print("   %s in %s's cell: pad %s (%s) %.2f mm from pin %s, its other pad %.2f mm: by design, %s"
                          % (ref, u, spec[0], net, d_named, pin[0], d_other, BY_DESIGN[ref]))
                    continue
                bad += 1
                print("   %s in %s's cell: pad %s (%s) is %.2f mm from the chip's pin %s and its other pad %.2f mm: "
                      "the part is the wrong way round" % (ref, u, spec[0], net, d_named, pin[0], d_other))
    print("cell_pads: %d parts placed by hand judged, %d the wrong way round; %d not judged (their named pad's net is "
          "not on their chip)" % (n, bad, unjudged))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
