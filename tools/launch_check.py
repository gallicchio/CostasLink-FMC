#!/usr/bin/env python3
"""The 5.8 GHz launches as the GERBERS have them (Prompt 32: "make sure that all 5-6 GHz connectors have proper
capacitance and inductance in the gerbers").  Reads the plotted copper layers, not the board file, because the
board file's rules and settings are what the plot interprets, and a rule that never matched left build 36's
SMA antipads at 1.8 mm while the design said 4 mm.

    python3 tools/launch_check.py [gerber directory]        default mfg/release_revC/gerbers

CostasLink-FMC (rewritten 2026-11-26 from rev A's, which read rev A's gen/routes):
- every end-launch jack (gen/launch_geom.py): no copper on any of LG.VOID_LAYERS inside the void under its centre pad,
  no top pour inside the 1.27 mm gap beside the pad, and the strip of ground that In1 keeps across the void at the
  board's edge there, whole and as wide as it was solved (LG.STRIP_TO);
- every through-hole SMA: no pad flash at the centre pin on the inner layers, and no plane copper within
  copper.LAUNCH_R - 0.05 mm of the pin on every inner layer and B.Cu;
- every relieved pad (a two-pad part's pad on a 50 ohm net, gen/copper.rf_relief): no In1 copper under it.
Exit 1 with the list of what fails; writes hardware/checks/launches.json.
"""
import os, re, sys, math, json, glob
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
sys.path.insert(0, HERE)
import board_info as BI
from sexp import parse, kids, kid, val, num

END_LAUNCHES = {"J1300", "J1350", "J1615", "J1616", "J1617"}          # the antenna and T/R jacks (Amphenol RF 132322): every one must be measured


def gerber(path):
    """(flashes [(x, y, aperture)], regions [[(x, y), ...]]) in mm."""
    txt = open(path, encoding="utf-8", errors="replace").read()
    fs = re.search(r"%FSLAX(\d)(\d)Y(\d)(\d)\*%", txt)
    sc = 10 ** int(fs.group(2))
    ap = {}
    for m in re.finditer(r"%ADD(\d+)([A-Z]),([\d.X]+)\*%", txt):
        ap[m.group(1)] = (m.group(2), [float(v) for v in m.group(3).split("X")])
    cur, flashes, regions, inreg, poly, x, y = None, [], [], False, [], 0.0, 0.0
    for line in txt.splitlines():
        if line.startswith("D") and line.endswith("*") and line[1:-1].isdigit():
            cur = line[1:-1]
            continue
        if line == "G36*":
            inreg, poly = True, []
            continue
        if line == "G37*":
            inreg = False
            regions.append(poly)
            continue
        m = re.match(r"(?:X(-?\d+))?(?:Y(-?\d+))?D0([123])\*", line)
        if not m:
            continue
        if m.group(1):
            x = int(m.group(1)) / sc
        if m.group(2):
            y = int(m.group(2)) / sc
        if inreg and m.group(3) in "12":
            poly.append((x, y))
        elif m.group(3) == "3":
            flashes.append((x, y, ap.get(cur)))
    return flashes, regions


_ARR = {}


def _arrays(poly):
    """The polygon's edges as arrays, and its box, once for each polygon."""
    a = _ARR.get(id(poly))
    if a is None:
        q = np.asarray(poly, float)
        x1, y1 = q[:, 0], q[:, 1]
        a = _ARR[id(poly)] = (x1, y1, np.roll(x1, -1), np.roll(y1, -1), x1.min(), x1.max(), y1.min(), y1.max(), poly)
    return a


def inside(px, py, poly):
    """Is the point in the polygon? The crossings of a ray to the right, counted."""
    x1, y1, x2, y2, xa, xb, ya, yb, _ = _arrays(poly)
    if px < xa or px > xb or py < ya or py > yb:
        return False
    k = (y1 > py) != (y2 > py)
    return bool(np.count_nonzero(px < x1[k] + (py - y1[k]) * (x2[k] - x1[k]) / (y2[k] - y1[k])) % 2)


def nearest_copper(px, py, regions, rmax=4.0):
    """The smallest radius from (px, py) at which a sampled circle meets a filled region, or None."""
    polys = [p for p in regions if len(p) > 2]
    r = 0.3
    while r <= rmax:
        for a in range(0, 360, 10):
            qx, qy = px + r * math.cos(math.radians(a)), py + r * math.sin(math.radians(a))
            if any(inside(qx, qy, p) for p in polys):
                return r
        r += 0.05
    return None


def board_pads(pcb):
    """[(ref, num, x, y, w, h, net, layers, drill, fpid, fx, fy, rot)] in the gerber frame (y up from the board's
    bottom edge: the release plots with the drill origin at the bottom-left corner, gen/board.setup)."""
    sys.path.insert(0, os.path.join(ROOT, "sim", "aslaid"))
    import geom as G
    import floorplan as F
    B = G.load(pcb)
    out = []
    for p in B["pad"]:
        fx, fy, rot, value, fpid, lay = B["fp"][p["ref"]]
        # the pad's extent on the board: its size turned by its own absolute angle (until rev B the angle relative to
        # its footprint, right for the near-square 0402 pads and wrong for the 1206 terminations at 270 degrees)
        w, h = (p["sx"], p["sy"]) if abs(round(p["ang"] / 90)) % 2 == 0 else (p["sy"], p["sx"])
        out.append((p["ref"], p["num"], p["x"], F.W - p["y"], w, h, p["net"], p["layers"], p["drill"], str(fpid),
                    fx, F.W - fy, rot))
    return out


def copper_at(regions, x, y):
    return any(len(p) > 2 and inside(x, y, p) for p in regions)


def main(argv):
    import launch_geom as LG
    import netclass as NC
    class CU:                                    # copper.py needs pcbnew; its one constant is read from the source
        LAUNCH_R = float(re.search(r"^LAUNCH_R = ([0-9.]+)", open(os.path.join(ROOT, "gen", "copper.py")).read(), re.M).group(1))
    gdir = argv[1] if len(argv) > 1 else os.path.join(BI.RELEASE, "gerbers")
    files = {os.path.basename(f): f for f in glob.glob(os.path.join(gdir, "*"))}
    import stack as ST
    inner = [n.replace(".", "_") for n in ST.INNER]
    names = ["F_Cu"] + inner + ["B_Cu"]
    # KiCad names them <board>-<layer>.<ext>, with Protel extensions (.gtl, .g1 ... .gbl) or .gbr
    layer = {k: next((v for n, v in files.items() if ("-%s." % k) in n), None) for k in names}
    if not all(layer.values()):
        print("launch_check: missing copper gerbers in %s: %s" % (gdir, [k for k, v in layer.items() if not v]))
        return 2
    parsed = {k: gerber(v) for k, v in layer.items()}
    pads = board_pads(BI.PCB)
    fails, rows = [], []
    void_layers = [l.replace(".", "_") for l in LG.VOID_LAYERS]
    strips = {l.replace(".", "_"): v for l, v in LG.STRIP_TO.items()}
    # the end launches
    for (ref, num, x, y, w, h, net, lays, drill, fpid, fx, fy, rot) in pads:
        if "EndLaunch" not in fpid or num != "1":
            continue
        th = math.radians(rot)
        T = lambda lx, ly: (fx + lx * math.cos(th) + ly * math.sin(th), fy + lx * math.sin(th) - ly * math.cos(th))  # noqa
        bad = {}
        for lx in [-0.15 - k * 0.25 for k in range(int((LG.VOID_LEN - 0.3) / 0.25) + 1)]:
            for ly in [-(LG.VOID_W / 2 - 0.1) + k * 0.2 for k in range(int((LG.VOID_W - 0.2) / 0.2) + 1)]:
                px, py = T(lx, ly)
                for k in void_layers:
                    if -lx > strips.get(k, 0.0) and copper_at(parsed[k][1], px, py):
                        bad.setdefault(k, (lx, ly))
        # the strip of ground that a layer keeps across the void at the board's edge, read off the plotted copper: whole
        # from one ground pad to the other, from the edge's clearance to LG.STRIP_TO (within 0.03 mm)
        strip = {}
        for k, to in strips.items():
            # five points across the strip's two edges and its middle, at seven places from one ground pad to the other
            lo, hi = LG.EDGE_CLEAR, to
            wrong = [(lx, round(ly, 2)) for ly in [i * (LG.VOID_W / 2 - 0.05) / 3 for i in range(-3, 4)]
                     for lx, there in ((lo - 0.03, 0), (lo + 0.03, 1), ((lo + hi) / 2, 1), (hi - 0.03, 1), (hi + 0.03, 0))
                     if copper_at(parsed[k][1], *T(-lx, ly)) != bool(there)]
            on = [0.01 * i for i in range(20, 90, 2) if copper_at(parsed[k][1], *T(-0.01 * i, 0.0))]
            strip[k] = (on[0], on[-1]) if on else None
            if wrong:
                fails.append("%s: %s's strip of ground at the edge (%.2f to %.2f mm in) is wrong at %d of 35 points, the first "
                             "%.2f mm in, %.2f mm from the middle; along the middle it is %s" % (
                                 ref, k, lo, hi, len(wrong), wrong[0][0], wrong[0][1],
                                 "%.2f to %.2f" % strip[k] if strip[k] else "not there"))
        gap = 0
        for lx in [-0.5 - k * 0.25 for k in range(int((LG.PAD_LEN - 0.7) / 0.25) + 1)]:
            for sy in (-1, 1):
                px, py = T(lx, sy * (LG.PAD_W / 2 + LG.GAP_PAD - 0.1))
                if copper_at(parsed["F_Cu"][1], px, py):
                    gap += 1
        if gap:
            fails.append("%s: the top pour is inside the 1.27 mm gap beside the centre pad at %d points" % (ref, gap))
        rows.append(dict(ref=ref, kind="end launch", void_layers_clear=not bad, gap_clear=not gap,
                         strip={k: v and "%.2f to %.2f" % v for k, v in strip.items()}))
    # the through-hole SMAs' centre pins
    for (ref, num, x, y, w, h, net, lays, drill, fpid, fx, fy, rot) in pads:
        if "SMA" not in fpid or "EndLaunch" in fpid or num != "1" or not drill:
            continue
        row = dict(ref=ref, kind="through hole")
        for k in inner:
            fl = [f for f in parsed[k][0] if math.hypot(f[0] - x, f[1] - y) < 0.3]
            if fl:
                fails.append("%s centre pin: a pad flash on %s: the ring is back" % (ref, k))
        for k in inner + ["B_Cu"]:
            r = nearest_copper(x, y, parsed[k][1])
            row[k] = r
            if r is not None and r < CU.LAUNCH_R - 0.05:
                fails.append("%s centre pin: %s copper %.2f mm from the pin, the launch wants %.2f" % (ref, k, r, CU.LAUNCH_R))
        rows.append(row)
    # the relieved pads
    rf = set(NC.RF_NETS) | NC.TR_LINES                # (the T/R switch's lines: tools/post_fixups.py step 3c)
    npads = {}
    for p in pads:
        npads.setdefault(p[0], []).append(p)
    nrel = 0
    for ref, ps in npads.items():
        if len([p for p in ps if p[1]]) != 2 or any(p[8] for p in ps):
            continue
        for (r_, num, x, y, w, h, net, lays, drill, fpid, fx, fy, rot) in ps:
            if net not in rf or "F.Cu" not in lays:
                continue
            nrel += 1
            pts = [(x, y)] + [(x + sx * (w / 2 - 0.05), y + sy * (h / 2 - 0.05)) for sx in (-1, 1) for sy in (-1, 1)]
            if any(copper_at(parsed["In1_Cu"][1], px, py) for px, py in pts):
                fails.append("%s.%s: In1 copper under the relieved pad" % (ref, num))
    # a check that measured nothing fails (CLAUDE_PCB.md, "A check that measures nothing must fail"; DESIGN_NOTES.md
    # 19.2 row 42): the two antenna jacks are end launches, the rest of the SMAs through-hole, and the chains' pads
    # are relieved; a footprint renamed, or a layer missing from the gerbers, must not pass as "nothing wrong"
    ends = {r["ref"] for r in rows if r["kind"] == "end launch"}
    if ends != END_LAUNCHES:
        fails.append("end launches measured: %s, the board's are %s" % (sorted(ends) or "none", sorted(END_LAUNCHES)))
    if not any(r["kind"] == "through hole" for r in rows):
        fails.append("no through-hole SMA's centre pin measured")
    if nrel == 0:
        fails.append("no relieved RF pad measured")
    out = os.path.join(BI.CHECKS, "launches.json")
    os.makedirs(BI.CHECKS, exist_ok=True)
    json.dump(dict(gerbers=os.path.relpath(gdir, ROOT), rows=rows, relieved=nrel, failures=fails), open(out, "w"), indent=1)
    for row in rows:
        print("  " + "  ".join("%s %s" % (k, ("%.2f" % v) if isinstance(v, float) else v) for k, v in row.items()))
    if fails:
        print("launch_check: %d failure(s)" % len(fails))
        for f in fails[:40]:
            print("  - " + f)
        return 1
    print("launch_check: %d launches and %d relieved pads as designed in the gerbers -> %s" % (
        len(rows), nrel, os.path.relpath(out, ROOT)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
