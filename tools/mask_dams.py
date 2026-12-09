#!/usr/bin/env python3
"""The solder-mask dam between every two pads of different nets on a face: FAIL under what JLCPCB can make.

    python3 tools/mask_dams.py [board.kicad_pcb] [--min 0.10]

JLCPCB has opened the mask 1:1 with the pads since its 2025 LDI change, and its smallest dam is 0.10 mm in green
(0.13 mm in the other colours; docs/ORDER_NOTES.md orders green). A thinner dam is not made: the two openings become
one, and a bridge of solder joins the pads (DroneChirp-TXR's SAW, 2026-12-09, in ~/OpticsPCBs/CLAUDE_PCB.md).
KiCad's own "solder mask bridge" rule flags only openings that overlap while the board's minimum web width is 0, so
this measures each dam: the two pads' copper shapes' distance (a binary search on KiCad's own Collide) less both
pads' mask expansions. Pads more than 0.4 mm apart by their boxes are not measured.
"""
import json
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
import netclass                                                         # noqa: E402

REPORT = 0.125                  # mm: dams this thin are listed even when they pass


def dam(pa, pb, cu, mask):
    """The mask dam between two pads in mm (0 if their copper meets); None when over 0.3 mm."""
    MM = pcbnew.FromMM
    sa, sb = pa.GetEffectiveShape(cu), pb.GetEffectiveShape(cu)
    if sa.Collide(sb, 0):
        return 0.0
    lo, hi = 0, MM(0.3)
    if not sa.Collide(sb, hi):
        return None
    while hi - lo > 100:
        m = (lo + hi) // 2
        if sa.Collide(sb, m):
            hi = m
        else:
            lo = m
    return pcbnew.ToMM(lo) - pcbnew.ToMM(pa.GetSolderMaskExpansion(mask)) - pcbnew.ToMM(pb.GetSolderMaskExpansion(mask))


def main():
    argv = sys.argv[1:]
    least = float(argv[argv.index("--min") + 1]) if "--min" in argv else 0.10
    args = [a for k, a in enumerate(argv) if not a.startswith("--") and not (k and argv[k - 1] == "--min")]
    path = os.path.abspath(args[0] if args else BI.PCB)
    board = pcbnew.LoadBoard(path)
    rf = set(getattr(netclass, "RF_NETS", []))
    MM = pcbnew.FromMM
    rows, pairs, narrowest = [], 0, None
    report = max(REPORT, least)
    for side, mask, cu in (("top", pcbnew.F_Mask, pcbnew.F_Cu), ("back", pcbnew.B_Mask, pcbnew.B_Cu)):
        pads = [(fp.GetReference(), p) for fp in board.GetFootprints() for p in fp.Pads() if p.IsOnLayer(mask)]
        pads.sort(key=lambda rp: rp[1].GetBoundingBox().GetLeft())
        for i, (ra, a) in enumerate(pads):
            ba = a.GetBoundingBox()
            for rb, b in pads[i + 1:]:
                bb = b.GetBoundingBox()
                if bb.GetLeft() - ba.GetRight() > MM(0.4):
                    break
                if a.GetNetCode() == b.GetNetCode() and a.GetNetCode() > 0:
                    continue
                if bb.GetTop() - ba.GetBottom() > MM(0.4) or ba.GetTop() - bb.GetBottom() > MM(0.4):
                    continue
                d = dam(a, b, cu, mask)
                if d is None:
                    continue
                pairs += 1
                if narrowest is None or d < narrowest[0]:
                    narrowest = (d, "%s.%s" % (ra, a.GetNumber()), "%s.%s" % (rb, b.GetNumber()))
                if d < report:
                    rows.append(dict(side=side, a="%s.%s" % (ra, a.GetNumber()), net_a=a.GetNetname(),
                                     b="%s.%s" % (rb, b.GetNumber()), net_b=b.GetNetname(), dam_mm=round(d, 4),
                                     rf=a.GetNetname() in rf or b.GetNetname() in rf))
    rows.sort(key=lambda r: r["dam_mm"])
    bad = [r for r in rows if r["dam_mm"] < least]
    for r in rows[:20]:
        print("%s %-5s %.3f mm  %-10s %-16s %-10s %s%s" % ("FAIL" if r["dam_mm"] < least else "    ", r["side"], r["dam_mm"],
                                                         r["a"], r["net_a"], r["b"], r["net_b"], "  (RF)" if r["rf"] else ""))
    json.dump(rows, open(os.path.join(ROOT, "build", "mask_dams.json"), "w"), indent=1)
    print("mask_dams: %d pairs of pads of different nets within 0.3 mm; %d dams under %.3f mm (listed), %d under %.2f mm;"
          " the narrowest %.3f mm (%s to %s)" % (pairs, len(rows), report, len(bad), least, *(narrowest or (0, "-", "-"))))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
