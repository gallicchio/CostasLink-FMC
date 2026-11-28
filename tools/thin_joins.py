#!/usr/bin/env python3
"""Is every net held together by real copper at every join, or somewhere only by two shapes' edges touching?

    python3 tools/thin_joins.py [board.kicad_pcb]        the check; exit 1 if a net depends on a thin join
    python3 tools/thin_joins.py --weld [board]           add a short track across each such join, saved in place

KiCad's DRC calls two shapes of one net connected if they overlap at all. The router here works on a 0.1 mm grid and
calls a track joined to a pad when they share a grid cell: a track can end beside a pad, or pass along its edge, with
a few hundredths of a millimetre of copper in common. (2026-11-27: the transmit synthesizer's whole supply reached it
through a track that ran past an inductor's pad with 0.035 mm of overlap; tools/rail_drop.py, which walks centre
lines, called the synthesizer unreached, and DRC called the net whole. 162 track-to-pad contacts on that board were
by the edge only.)

Each net but ground (the planes) is taken apart into its tracks, vias, pads and filled pours and put together again
counting only joins at least MIN_JOIN deep (the overlap of the two shapes measured across the join):

    track to track   half the two widths less the distance between their centre lines
    track to via     half the width and the via's land's radius, less the distance from the via's centre
    track to pad     half the width less the distance from the centre line to the pad (the pad's box)
    via to pad       the land's radius less the distance from the via's centre to the pad
    a pour           joins every via, through pad and track end that stands inside its fill

A net that is whole by any overlap and in pieces by this count depends on a thin join; each such join is listed with
its depth. --weld lays a track of the thinner shape's width from one shape's centre line to the other's across each,
which adds copper only where the two already are.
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

MIN_JOIN = 0.05              # mm of copper across a join: half a thin track's width
VIA_R = 0.225
SKIP = {"GND", ""}


def _pt_seg(px, py, s):
    dx, dy = s[2] - s[0], s[3] - s[1]
    ll = dx * dx + dy * dy
    t = 0.0 if ll == 0 else max(0.0, min(1.0, ((px - s[0]) * dx + (py - s[1]) * dy) / ll))
    return math.hypot(px - s[0] - t * dx, py - s[1] - t * dy), (s[0] + t * dx, s[1] + t * dy)


def _seg_seg(a, b):
    """The least distance between two segments' centre lines, and the nearest point on each."""
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    p1, p2, p3, p4 = (a[0], a[1]), (a[2], a[3]), (b[0], b[1]), (b[2], b[3])
    if o(p1, p2, p3) * o(p1, p2, p4) < 0 and o(p3, p4, p1) * o(p3, p4, p2) < 0:
        d = o(p3, p4, p1) / (o(p3, p4, p1) - o(p3, p4, p2))
        x = (p1[0] + d * (p2[0] - p1[0]), p1[1] + d * (p2[1] - p1[1]))
        return 0.0, x, x
    best = None
    for (px, py), other, mine in ((p1, b, 0), (p2, b, 0), (p3, a, 1), (p4, a, 1)):
        d, q = _pt_seg(px, py, other)
        if best is None or d < best[0]:
            best = (d, (px, py), q) if mine == 0 else (d, q, (px, py))
    return best


def _seg_box(s, box):
    """The least distance from a segment's centre line to a box, the point of the line and the point of the box."""
    best = None
    n = max(2, int(math.hypot(s[2] - s[0], s[3] - s[1]) / 0.02) + 1)
    for k in range(n + 1):
        x, y = s[0] + (s[2] - s[0]) * k / n, s[1] + (s[3] - s[1]) * k / n
        qx, qy = min(max(x, box[0]), box[2]), min(max(y, box[1]), box[3])
        d = math.hypot(x - qx, y - qy)
        if best is None or d < best[0]:
            best = (d, (x, y), (qx, qy))
    return best


class Net:
    def __init__(self):
        self.segs, self.vias, self.pads, self.zones = [], [], [], []


def gather(board):
    mm = pcbnew.ToMM
    nets = {}
    for t in board.GetTracks():
        n = t.GetNetname()
        if n in SKIP:
            continue
        N = nets.setdefault(n, Net())
        if t.GetClass() == "PCB_VIA":
            N.vias.append((mm(t.GetPosition().x), mm(t.GetPosition().y)))
        else:
            N.segs.append((mm(t.GetStart().x), mm(t.GetStart().y), mm(t.GetEnd().x), mm(t.GetEnd().y), mm(t.GetWidth()),
                           t.GetLayer()))
    for fp in board.GetFootprints():
        for p in fp.Pads():
            n = p.GetNetname()
            if n in SKIP:
                continue
            bb = p.GetBoundingBox()
            lays = set(l for l in p.GetLayerSet().Seq() if pcbnew.IsCopperLayer(l))
            nets.setdefault(n, Net()).pads.append((fp.GetReference() + "." + p.GetNumber(),
                                                   (mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())),
                                                   lays, (mm(p.GetPosition().x), mm(p.GetPosition().y))))
    for z in board.Zones():
        n = z.GetNetname()
        if n in SKIP or z.GetIsRuleArea():
            continue
        for lay in z.GetLayerSet().Seq():
            poly = z.GetFilledPolysList(lay)
            if poly.OutlineCount():
                nets.setdefault(n, Net()).zones.append((lay, poly))
    return nets


def pieces(N, depth):
    """The net's pads grouped by joins at least `depth` deep, and the joins shallower than that (but touching)."""
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        parent[find(a)] = find(b)
    thin = []

    def join(a, b, d, pa, pb, w):
        if d >= depth:
            union(a, b)
        elif d > 0:
            thin.append((d, a, b, pa, pb, w))
    S, V, P = N.segs, N.vias, N.pads
    for i, s in enumerate(S):
        for j in range(i + 1, len(S)):
            t = S[j]
            if t[5] != s[5]:
                continue
            if min(s[0], s[2]) - 1.0 > max(t[0], t[2]) or min(t[0], t[2]) - 1.0 > max(s[0], s[2]) or \
               min(s[1], s[3]) - 1.0 > max(t[1], t[3]) or min(t[1], t[3]) - 1.0 > max(s[1], s[3]):
                continue
            d, pa, pb = _seg_seg(s, t)
            join(("s", i), ("s", j), (s[4] + t[4]) / 2 - d, pa, pb, min(s[4], t[4]))
        for k, v in enumerate(V):
            d, q = _pt_seg(v[0], v[1], s)
            join(("s", i), ("v", k), s[4] / 2 + VIA_R - d, q, v, s[4])
        for k, p in enumerate(P):
            if s[5] not in p[2]:
                continue
            b = p[1]
            if max(s[0], s[2]) < b[0] - 1.0 or min(s[0], s[2]) > b[2] + 1.0 or max(s[1], s[3]) < b[1] - 1.0 or min(s[1], s[3]) > b[3] + 1.0:
                continue
            d, q, e = _seg_box(s, b)
            join(("s", i), ("p", k), s[4] / 2 - d, q, p[3], min(s[4], b[2] - b[0], b[3] - b[1]))
    for k, v in enumerate(V):
        for kk, p in enumerate(P):
            b = p[1]
            d = math.hypot(v[0] - min(max(v[0], b[0]), b[2]), v[1] - min(max(v[1], b[1]), b[3]))
            join(("v", k), ("p", kk), VIA_R - d, v, p[3], 0.15)
        for kk in range(k + 1, len(V)):
            d = math.hypot(v[0] - V[kk][0], v[1] - V[kk][1])
            join(("v", k), ("v", kk), 2 * VIA_R - d, v, V[kk], 0.15)
    for zi, (lay, poly) in enumerate(N.zones):
        def inside(x, y):
            pt = pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
            for o in range(poly.OutlineCount()):
                if poly.Contains(pt, o):
                    return o
            return None
        for k, v in enumerate(V):
            o = inside(*v)
            if o is not None:
                union(("v", k), ("z", zi, o))
        for k, p in enumerate(P):
            if lay in p[2]:
                o = inside(*p[3])
                if o is not None:
                    union(("p", k), ("z", zi, o))
        for i, s in enumerate(S):
            if s[5] == lay:
                for x, y in ((s[0], s[1]), (s[2], s[3])):
                    o = inside(x, y)
                    if o is not None:
                        union(("s", i), ("z", zi, o))
    groups = {}
    for k, p in enumerate(P):
        groups.setdefault(find(("p", k)), []).append(p[0])
    return groups, thin, find


def survey(board):
    out = []
    for name, N in sorted(gather(board).items()):
        if len(N.pads) < 2:
            continue
        loose, _, _ = pieces(N, 1e-6)
        solid, thin, find = pieces(N, MIN_JOIN)
        if len(solid) > len(loose):
            holding = [t for t in thin if find(t[1]) != find(t[2])]
            out.append((name, len(loose), len(solid), sorted(holding, key=lambda t: t[0]), N))
    return out


def what(N, key):
    if key[0] == "s":
        s = N.segs[key[1]]
        return "track (%.2f, %.2f)-(%.2f, %.2f) w%.2f" % s[:5]
    if key[0] == "v":
        return "via (%.2f, %.2f)" % N.vias[key[1]]
    return "pad " + N.pads[key[1]][0]


def weld(board):
    """A track across every thin join that a net depends on. Returns how many were laid."""
    n = 0
    for name, _, _, holding, N in survey(board):
        net = board.FindNet(name)
        for d, a, b, pa, pb, w in holding:
            lay = None
            for k in (a, b):
                if k[0] == "s":
                    lay = N.segs[k[1]][5]
            if lay is None:                                # a via and a pad: on the pad's face
                pad = N.pads[(a if a[0] == "p" else b)[1]]
                lay = sorted(pad[2])[0]
            if math.hypot(pa[0] - pb[0], pa[1] - pb[1]) < 1e-4:
                continue
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(pa[0]), pcbnew.FromMM(pa[1])))
            t.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(pb[0]), pcbnew.FromMM(pb[1])))
            t.SetWidth(pcbnew.FromMM(max(0.1, min(w, 0.2))))
            t.SetLayer(lay)
            t.SetNet(net)
            board.Add(t)
            n += 1
    return n


def main():
    args = [a for a in sys.argv[1:] if a != "--inside"]
    flags = {a for a in args if a.startswith("--")}
    paths = [a for a in args if not a.startswith("--")]
    path = os.path.abspath(paths[0]) if paths else BI.PCB
    board = pcbnew.LoadBoard(path)
    if "--weld" in flags:
        n = weld(board)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        board.Save(path)
        print("thin_joins: %d joins welded, saved %s" % (n, os.path.relpath(path, ROOT)))
        board = pcbnew.LoadBoard(path)
    rows = survey(board)
    for name, loose, solid, holding, N in rows:
        print("   %-14s whole by any overlap%s, in %d pieces counting joins of %.2f mm or more; held by:" % (
            name, "" if loose == 1 else " (in %d pieces even so)" % loose, solid, MIN_JOIN))
        for d, a, b, pa, pb, w in holding[:6]:
            print("      %.3f mm of copper between %s and %s" % (d, what(N, a), what(N, b)))
    print("thin_joins: %d nets depend on a join shallower than %.2f mm" % (len(rows), MIN_JOIN))
    return 1 if rows else 0


if __name__ == "__main__":
    sys.exit(main())
