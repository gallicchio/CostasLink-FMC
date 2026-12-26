#!/usr/bin/env python3
"""The plotted copper as a bed of needles sees it, against the circuit: neither KiCad nor the board file in between (ai-pcb-design's gates 34 and 35).

    python3 tools/net_plotted.py [GERBERS.zip] [--planted]      default: the release's zip. Needs numpy and shapely; about two minutes

    nets     the copper of the eight layers, joined through the plated holes: every pad of a net of build/board_input.json hangs together, and no two nets do
    necks    the same with every layer 0.045 mm smaller from all sides: what falls apart hung on necks under 0.09 mm, the least JLCPCB makes (the board has 0.10 mm tracks)
    --planted: a cut track, a bridge between two nets and a missing hole, put into the plotted data; exit 1 if one is not found
"""
import collections, json, math, os, re, sys, zipfile
import mask_plotted as M                                                 # (starts itself again under a python with shapely)
import numpy as np
import shapely
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree
ROOT = M.ROOT
import board_info as BI                                                 # noqa: E402
LAYERS = ["F_Cu", "In1_Cu", "In2_Cu", "In3_Cu", "In4_Cu", "In5_Cu", "In6_Cu", "B_Cu"]


def read(path):
    z = zipfile.ZipFile(path)
    lay, pads = [], []
    for k, n in enumerate(LAYERS):
        name = [f for f in z.namelist() if "-%s." % n in f]
        assert len(name) == 1, n
        things = M.gerber(z.read(name[0]).decode())
        assert all(d for d, _ in things), "copper taken away in " + n
        lay.append([t.shape for _, t in things])
        if n in ("F_Cu", "B_Cu"):
            pads += [(k, t.pad, t.shape.representative_point()) for _, t in things if t.pad and t.pad[1] and t.kind != "stroke"]
    holes, tools, dia = [], {}, 0
    for ln in z.read([f for f in z.namelist() if f.endswith("-PTH.drl")][0]).decode().splitlines():
        a = re.fullmatch(r"T(\d+)C([\d.]+)", ln)
        if a:
            tools[a[1]] = float(a[2])
        elif re.fullmatch(r"T\d+", ln) and ln != "T0":
            dia = tools[ln[1:]]
        else:
            a = re.fullmatch(r"X([-\d.]+)Y([-\d.]+)(?:G85X([-\d.]+)Y([-\d.]+))?", ln)
            if a:
                p, q = (float(a[1]), float(a[2])), (float(a[3] or a[1]), float(a[4] or a[2]))
                holes.append((Point(p) if p == q else LineString([p, q])).buffer(dia / 2, 8))
            else:
                assert not ln.startswith(("X", "G00X")), ln
    return lay, pads, holes


def judge(lay, pads, holes, want, less=0.0):
    """([nets in pieces], [nets joined], pads found)"""
    polys, layer = [], []
    for k, shapes in enumerate(lay):
        u = shapely.union_all(shapes)
        u = u.buffer(-less, 4) if less else u
        g = [p for p in shapely.get_parts(u) if p.area > 1e-4]
        polys += g
        layer += [k] * len(g)
    layer = np.array(layer)
    up = list(range(len(polys)))

    def top(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    trees = [(np.nonzero(layer == k)[0], None) for k in range(len(lay))]
    trees = [(ix, STRtree([polys[i] for i in ix])) for ix, _ in trees]
    for h in holes:
        hit = [int(ix[j]) for ix, t in trees for j in t.query(h, predicate="intersects")]
        for i in hit[1:]:
            up[top(i)] = top(hit[0])
    seen, found = collections.defaultdict(lambda: collections.defaultdict(list)), set()
    for k, (ref, num), at in pads:
        net = want.get((ref, num))
        if net is None:
            continue
        ix, t = trees[k]
        j = t.query(at, predicate="intersects")
        if not len(j):
            j = t.query(at.buffer(0.06), predicate="intersects")
        found.add((ref, num))
        seen[net][top(int(ix[j[0]])) if len(j) else "bare %s.%s" % (ref, num)].append("%s.%s" % (ref, num))
    apart = ["%s in %d pieces: %s" % (n, len(q), " | ".join(" ".join(v[:3]) for v in sorted(q.values(), key=len)[:3])) for n, q in sorted(seen.items()) if len(q) > 1]
    owner = collections.defaultdict(set)
    for n, q in seen.items():
        for i in q:
            owner[i].add(n)
    return apart, ["%s" % " + ".join(sorted(v)[:5]) for v in owner.values() if len(v) > 1], found


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("-")]
    path = a[0] if a else os.path.join(BI.RELEASE, "%s_rev%s_gerbers.zip" % (BI.NAME, BI.REV))
    parts = json.load(open(os.path.join(ROOT, "build", "board_input.json")))["parts"]
    want = {(r, str(n)): net for r, p in parts.items() for n, net in p["pins"].items() if net}
    lay, pads, holes = read(path)
    if "--planted" in sys.argv:
        ok = 0
        base = judge(lay, pads, holes, want)
        assert not base[0] and not base[1], "the board itself is not clean"
        cut = [[s for s in q] for q in lay]
        x = max(range(len(cut[0])), key=lambda i: cut[0][i].length if cut[0][i].area < 5 and cut[0][i].length > 8 and cut[0][i].area / cut[0][i].length < 0.06 else 0)
        c = cut[0][x].centroid
        cut[0] = [s.difference(c.buffer(0.4)) if s.intersects(c.buffer(0.4)) and s.area < 5 else s for s in cut[0]]
        got = judge(cut, pads, holes, want)
        print("   planted: a cut in a track of the top: %s" % (got[0][:1] or "MISSED")); ok += bool(got[0])
        by = {p[1]: p[2] for p in pads if p[0] == 0}
        p1, p2 = by[("U1520", "6")], by[("U1520", "7")]
        got = judge([lay[0] + [LineString([p1, p2]).buffer(0.05)]] + lay[1:], pads, holes, want)
        print("   planted: a bridge between two pins of U1520: %s" % (got[1][:1] or "MISSED")); ok += bool(got[1])
        got = judge(lay, pads, [h for h in holes if h.area > 0.1], want)
        print("   planted: the small holes not drilled: %d nets in pieces%s" % (len(got[0]), "" if got[0] else ", MISSED")); ok += bool(got[0])
        print("net_plotted: the planted faults: %d of 3 found" % ok)
        return 0 if ok == 3 else 1
    bad = 0
    for less, what in ((0.0, "as plotted"), (0.045, "every layer 0.045 mm smaller")):
        apart, joined, found = judge(lay, pads, holes, want, less)
        lost = sorted(set(want) - found)
        print("net_plotted: %s: %d of %d pins found, %d nets; %d nets in pieces, %d joins of two nets" % (what, len(found), len(want), len(set(want.values())), len(apart), len(joined)))
        for t in (apart + joined)[:30]:
            print("   " + t)
        if lost and not less:
            print("   not plotted: " + " ".join("%s.%s" % q for q in lost[:20]))
        bad += len(apart) + len(joined) + len(lost)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
