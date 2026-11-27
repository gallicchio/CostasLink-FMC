#!/usr/bin/env python3
"""What stands round a pin the router could not get out of, on a routed board.

    python3 tools/pin_walls.py <board.kicad_pcb> U740.24 U795.2 ...      [--r 1.3]

For each pin: its pad's place, layer and net, then every other net's copper within `r` mm of the pad's edge on the
pad's own layer (pads, tracks, vias), nearest first, with the bearing from the pad (E, NE, ...), and the same net's
own copper there. A pin is walled in when every bearing is taken within a track's width and a gap.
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
        sys.stderr.write(r.stderr[-3000:])
    sys.exit(r.returncode)

import pcbnew                                                           # noqa: E402

DIRS = ["E", "SE", "S", "SW", "W", "NW", "N", "NE"]                     # y grows downward on the board


def bearing(dx, dy):
    return DIRS[int(round(math.atan2(dy, dx) / (math.pi / 4))) % 8]


def seg_pt(ax, ay, bx, by, px, py):
    vx, vy = bx - ax, by - ay
    L2 = vx * vx + vy * vy
    u = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / L2))
    return ax + u * vx, ay + u * vy


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    rr = float(sys.argv[sys.argv.index("--r") + 1]) if "--r" in sys.argv else 1.3
    if "--r" in sys.argv:
        args.remove(sys.argv[sys.argv.index("--r") + 1])
    board = pcbnew.LoadBoard(os.path.abspath(args[0]))
    to = pcbnew.ToMM
    for want in args[1:]:
        ref, num = want.split(".")
        fp = board.FindFootprintByReference(ref)
        pad = next(p for p in fp.Pads() if p.GetNumber() == num)
        px, py = to(pad.GetPosition().x), to(pad.GetPosition().y)
        bb = pad.GetBoundingBox()
        half = max(to(bb.GetWidth()), to(bb.GetHeight())) / 2.0
        layer = fp.GetLayer()
        net = pad.GetNetname()
        print("%s  %s  at (%.2f, %.2f) on %s, pad %.2f x %.2f mm" % (want, net, px, py, board.GetLayerName(layer),
                                                                    to(bb.GetWidth()), to(bb.GetHeight())))
        rows = []
        for f2 in board.GetFootprints():
            for p2 in f2.Pads():
                if p2 is pad or (f2.GetReference() == ref and p2.GetNumber() == num):
                    continue
                if not p2.IsOnLayer(layer):
                    continue
                qx, qy = to(p2.GetPosition().x), to(p2.GetPosition().y)
                b2 = p2.GetBoundingBox()
                d = math.hypot(qx - px, qy - py) - half - min(to(b2.GetWidth()), to(b2.GetHeight())) / 2.0
                if d < rr:
                    rows.append((d, bearing(qx - px, qy - py), "pad %s.%s" % (f2.GetReference(), p2.GetNumber()),
                                 p2.GetNetname() or "-"))
        for t in board.GetTracks():
            if t.GetClass() == "PCB_VIA":
                q = t.GetPosition()
                qx, qy = to(q.x), to(q.y)
                d = math.hypot(qx - px, qy - py) - half - to(t.GetWidth(layer) if hasattr(t, "GetWidth") else 0) / 2.0
                what = "via"
            elif t.GetLayer() == layer:
                a, e = t.GetStart(), t.GetEnd()
                qx, qy = seg_pt(to(a.x), to(a.y), to(e.x), to(e.y), px, py)
                d = math.hypot(qx - px, qy - py) - half - to(t.GetWidth()) / 2.0
                what = "track %.2f" % to(t.GetWidth())
            else:
                continue
            if d < rr:
                rows.append((d, bearing(qx - px, qy - py), what, t.GetNetname() or "-"))
        seen = set()
        for d, b, what, n in sorted(rows):
            key = (b, what.split()[0], n)
            if key in seen:
                continue
            seen.add(key)
            print("   %5.2f mm %-2s  %-16s %s%s" % (max(d, 0.0), b, what, n, "   (its own)" if n == net else ""))
        taken = {b for d, b, what, n in rows if n != net and d < 0.45}
        print("   bearings taken within 0.45 mm by other nets: %s; open: %s" % (
            " ".join(b for b in DIRS if b in taken) or "none", " ".join(b for b in DIRS if b not in taken) or "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
