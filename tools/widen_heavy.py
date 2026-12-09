#!/usr/bin/env python3
"""Every track that carries more current than its width allows, widened where the copper round it leaves room
(rev A's REVB R1: the 5 V current through one 0.25 mm via and necks; rev B's first routed board fed the FMC's 12 V,
852 mA, into the eFuse through 2.6 mm of 0.15 mm track, over the 604 mA that warms it 10 C).

    python3 tools/widen_heavy.py [board.kicad_pcb]           default hardware/CostasLink-FMC.kicad_pcb, in place

tools/rail_drop.py judges each track at the summed currents of the parts beyond it (IPC-2221) and lists those over;
each is made as wide as its current needs and a quarter more, or failing that as wide as fits, a width fitting where
KiCad's own shapes keep CLEAR from every other net's pad, track and via on its layer (the zones are refilled after).
A track left over its limit is printed and rail_drop's gate fails on it.
"""
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
EM = os.path.expanduser("~/.local/micromamba/envs/em/bin/python")

if __name__ == "__main__" and "--inside" not in sys.argv:
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT))

import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402

CLEAR = 0.11                    # mm to other nets' copper: the board's 0.10 and a margin
HOLE_CLEAR = 0.21               # mm to other nets' holes, vias' and pins': the board's 0.20 (on an inner layer a
                                # via may have no land, so its copper alone does not hold the track off its hole)
STEP = 0.05


def hits(o, L, sh):
    """Whether another net's item comes within CLEAR of the track's shape sh on layer L, or its hole within HOLE_CLEAR."""
    MM = pcbnew.FromMM
    if o.GetEffectiveShape(L).Collide(sh, MM(CLEAR)):
        return True
    if o.GetClass() == "PCB_VIA" or (o.GetClass() == "PAD" and o.HasHole()):
        hole = o.GetEffectiveHoleShape()
        return bool(hole) and hole.Collide(sh, MM(HOLE_CLEAR))
    return False


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = os.path.abspath(args[0] if args else BI.PCB)
    out = os.path.join(ROOT, "build", "widen_heavy.json")
    # (the measuring runs in its own Python, without KiCad's AppImage settings, which hide its numpy)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "LD_", "APPDIR", "APPIMAGE"))}
    if os.path.exists(out):
        os.remove(out)
    subprocess.run([EM, os.path.join(HERE, "rail_drop.py"), path, "--json", out], cwd=ROOT, capture_output=True, env=env)
    hot = [h for h in json.load(open(out)) if h["kind"] == "track"] if os.path.exists(out) else []
    if not hot:
        print("widen_heavy: no track over its current")
        return 0
    board = pcbnew.LoadBoard(path)
    mm, MM = pcbnew.ToMM, pcbnew.FromMM
    tracks = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
    others = list(board.GetTracks()) + [p for fp in board.GetFootprints() for p in fp.Pads()]
    done, left = [], []
    for h in hot:
        x0, y0, x1, y1 = h["ends"]
        cand = [t for t in tracks if t.GetNetname() == h["net"] and t.GetLayerName() == h["layer"] and
                {(round(mm(t.GetStart().x), 3), round(mm(t.GetStart().y), 3)),
                 (round(mm(t.GetEnd().x), 3), round(mm(t.GetEnd().y), 3))} ==
                {(round(x0, 3), round(y0, 3)), (round(x1, 3), round(y1, 3))}]
        if not cand:
            left.append("%s on %s: not found" % (h["net"], h["layer"]))
            continue
        t = cand[0]
        L, w0 = t.GetLayer(), mm(t.GetWidth())
        # the box inflated in place: the BOX2I that Inflate returns through SWIG is a reference to a temporary, and
        # read as garbage (2026-12-09: no neighbour was ever found, so every track was widened blind, into the next
        # rail on In4: the shorts of build/fanR3 and the 12V_BUS track on OV_JACK's via of build/fanF1)
        box = t.GetBoundingBox()
        box.Inflate(MM(1.5))
        near = [o for o in others if o.GetNetCode() != t.GetNetCode() and o.IsOnLayer(L) and
                o.GetBoundingBox().Intersects(box)]
        want = math.ceil(1.25 * h["need"] / STEP) * STEP
        best = None
        w = want
        while w > w0 + 1e-6:
            t.SetWidth(MM(w))
            sh = t.GetEffectiveShape(L)
            if not any(hits(o, L, sh) for o in near):
                best = w
                break
            w = round(w - STEP, 3)
        t.SetWidth(MM(best if best else w0))
        what = "%s on %s at (%.1f, %.1f), %.2f mm, %.0f mA (needs %.2f)" % (
            h["net"], h["layer"], (x0 + x1) / 2 - 25, (y0 + y1) / 2 - 25, w0, h["amps"] * 1e3, h["need"])
        if best and best >= h["need"]:
            done.append("%s to %.2f" % (what, best))
        else:
            left.append("%s: %s" % (what, ("only %.2f fits" % best) if best else "no room to widen"))
    board.Save(path)
    for d in done:
        print("widened  " + d)
    for x in left:
        print("LEFT     " + x)
    print("widen_heavy: %d tracks over their current, %d widened enough, %d not" % (len(hot), len(done), len(left)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
