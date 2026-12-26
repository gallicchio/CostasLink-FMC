#!/usr/bin/env python3
"""Rev C's new nets for tools/multi_route.cpp, and its answer as tracks and vias for tools/revc_eco.py lay.

    <em python> tools/revc_route.py prep GEO.json IN.txt [--pairs]    what is not yet joined, net by net
    <em python> tools/revc_route.py read GEO.json OUT.txt LAY.json [--pairs]
        GEO.json   tools/board_geometry.py's export of the board to route (page coordinates)
        --pairs    only the long pair to the FPGA's second clock input, as one line 0.44 mm wide; `read` splits it into legs

A net's copper is grouped by what touches; the router joins the groups. Ground pads get a via each. Existing copper is
never moved here. The supplies may use In4.Cu, where a net's own pour is a goal.
"""
import json
import math
import os
import re
import sys

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "gen"))
import floorplan as F                                                   # noqa: E402
import netclass as NC                                                   # noqa: E402

OX = OY = 25.0
S = 0.05
LAY = {"F.Cu": 0, "In2.Cu": 1, "In4.Cu": 2, "In5.Cu": 3, "B.Cu": 4}
NAME = {v: k for k, v in LAY.items()}
RF = NC.RF_NETS | {"INJ_LINE", "INJ_ST", "INJ_C", "TR_C", "TR_T", "TR_R", "TR_ANT_JACK", "TR_TX_JACK", "TR_RX_JACK"}
TOP_ONLY = {"ANT_CAL", "MON_TAP", "MON_LO", "MON_INN", "MON_LON", "TONE_ANT", "INJ_LINE", "INJ_ST", "INJ_C", "ST_LINE", "TR_C", "TR_T", "TR_R", "TR_ANT_JACK", "TR_TX_JACK", "TR_RX_JACK",
            "REFIN_JACK", "REFOUT_JACK"}
WIDE = re.compile(r"^(CLK_JACK|PPS_JACK|TONE_\w+|INJ_TONE|MON_IN|MON_OUT\w|JACK_IN|12V_JACK|3V8_IN_\w+|3V3_SI)$")
PAIR = ("GBTCLK_P", "GBTCLK_N")
STATION = ("SI", "STX", "GBT", "STF", "STT", "ECK", "DIV", "CLKQ", "PPSQ", "TON")      # the station clock's own pairs: the router lays the second leg beside the first
WHOLE = {"RX_ANT", "TX_ANT"}                                            # joined on rev B by a touch the grouping here does not see
SUP = set(json.load(open(os.path.join(ROOT, "build", "board_input.json")))["supplies"])


def shape(i):
    p = i["p"]
    if i["t"] == "seg":
        a, b = (p[0] - OX, p[1] - OY), (p[2] - OX, p[3] - OY)
        return (LineString([a, b]) if a != b else Point(a)).buffer(p[4] / 2, 4)
    if i["t"] == "circ":
        return Point(p[0] - OX, p[1] - OY).buffer(p[2], 6)
    q = Polygon([(x - OX, y - OY) for x, y in p])
    return q if q.is_valid else q.buffer(0)


def cells(sh, shrink):
    q = sh.buffer(-shrink)
    if q.is_empty:
        q = sh.buffer(-shrink / 3)
    if q.is_empty:
        c = sh.representative_point()
        return [(round(c.x / S) * S, round(c.y / S) * S)]
    out = []
    a, b, c, d = q.bounds
    xs, ys = np.arange(math.ceil(a / S), math.floor(c / S) + 1) * S, np.arange(math.ceil(b / S), math.floor(d / S) + 1) * S
    if len(xs) * len(ys) > 200000:                                       # a pour: every fourth cell will do
        xs, ys = xs[::4], ys[::4]
    import shapely
    if len(xs) and len(ys):
        gx, gy = np.meshgrid(xs, ys)
        m = shapely.contains_xy(q, gx.ravel(), gy.ravel())
        out = list(zip(gx.ravel()[m], gy.ravel()[m]))
    if not out:
        c = sh.representative_point()
        out = [(round(c.x / S) * S, round(c.y / S) * S)]
    return out


def groups(items):
    """Items of one net that touch: lists of indexes."""
    par = list(range(len(items)))

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    by = {}
    for k, (l, sh, i) in enumerate(items):
        by.setdefault(l, []).append(k)
    for l, ks in by.items():
        t = STRtree([items[k][1] for k in ks])
        a, b = t.query([items[k][1] for k in ks], predicate="intersects")
        for u, v in zip(a, b):
            if u < v:
                par[find(ks[u])] = find(ks[v])
    at = {}                                                              # one via, or one drilled pad, on several layers
    for k, (l, sh, i) in enumerate(items):
        key = ("v", round(i["p"][0], 3), round(i["p"][1], 3)) if i.get("via") else \
            ("p", i["ref"], round(sh.centroid.x, 2), round(sh.centroid.y, 2)) if "ref" in i else None
        if key:
            if key in at:
                par[find(k)] = find(at[key])
            at[key] = k
    g = {}
    for k in range(len(items)):
        g.setdefault(find(k), []).append(k)
    return list(g.values())


def prep(geo, out, pairs):
    g = json.load(open(geo))
    ids = {}
    nid = lambda n: ids.setdefault(n or "?", len(ids) + 1)
    L = ["size %.2f %.2f" % (F.TONGUE_X, F.W)]
    by = {}
    fresh = g_refs()
    for i in g["items"]:
        c = 4 if i.get("zone") else 1 if i["n"] in RF else 2 if re.match(r"H\d+\.", i.get("ref", "")) and i["l"] in ("F.Cu", "B.Cu") \
            else 3 if NC.is_loop_node(i["n"]) else 0
        p = i["p"]
        v = [p[0] - OX, p[1] - OY, p[2] - OX, p[3] - OY, p[4]] if i["t"] == "seg" else [p[0] - OX, p[1] - OY, p[2]] if i["t"] == "circ" \
            else [q for x, y in p for q in (x - OX, y - OY)]
        L.append("item %d %d %d %d %d %s" % (LAY.get(i["l"], -1), {"seg": 0, "circ": 1, "poly": 2}[i["t"]], c, nid(i["n"]), len(v),
                                             " ".join("%.4f" % q for q in v)))
        if i["l"] in LAY:
            by.setdefault(i["n"], []).append(i)
    for x, y, r, n, what in g["holes"]:
        # a via's hole too: the board draws no ring on a layer where nothing joins it, and until 2026-12-26 13:00 the inner tracks went through such vias
        L.append("item 0 1 5 %d 3 %.4f %.4f %.4f" % (nid(n), x - OX, y - OY, r))
        L.append("own %.4f %.4f %.4f" % (x - OX, y - OY, r))
    for r in g["rules"]:
        anti = r["name"].startswith("antipad ")
        for poly in r["poly"]:
            v = " ".join("%.4f %.4f" % (x - OX, y - OY) for x, y in poly)
            if r["novia"] or anti:
                L.append("keep -1 %d %s" % (2 * len(poly), v))
            for l in r["layers"]:
                if l in LAY and (r["notrack"] or (anti and l != "B.Cu")):
                    L.append("keep %d %d %s" % (LAY[l], 2 * len(poly), v))
            if r["name"].startswith("relief "):
                L.append("keep 1 %d %s" % (2 * len(poly), v))
    # the pairs that stay (rev B's and the second clock's): a new track costs more within 0.25 mm of a leg (tools/pair_check.py allows 5 mm of it)
    legs = {n for p in json.load(open(os.path.join(ROOT, "build", "board_input.json")))["pairs"] for n in p[1:3]}
    old = legs | {"DEM_IHI", "DEM_ILO", "DEM_QHI", "DEM_QLO"} | {n for n in by if re.match(r"DEM_[IQ]|ADC_[AB][PN]$", n)}
    for i in g["items"]:
        if i["t"] == "seg" and i["n"] in old and i["l"] in LAY:
            p = i["p"]
            L.append("beside %d %.4f %.4f %.4f %.4f %.4f" % (LAY[i["l"]], p[0] - OX, p[1] - OY, p[2] - OX, p[3] - OY, p[4]))
    if not pairs:
        L += ["pair %s_P %s_N" % (q, q) for q in STATION]
    L.append("outline %d %s" % (2 * len(F.OUTLINE), " ".join("%.3f %.3f" % q for q in F.OUTLINE)))
    n_net = n_join = 0
    if pairs:
        (xa, ya), (xb, yb) = F.REVC_PAIR_ENDS
        for ln in (3, 1):
            L.append("net %d 4 4 0 %d GBTCLK_%s 2 1 %d %.2f %.2f 1 %d %.2f %.2f" % (nid("pair%d" % ln), 1 << ln, NAME[ln][:3], ln, xa, ya, ln, xb, yb))
        n_net = 2
    for net, its in sorted(by.items()) if not pairs else []:
        if not net or net.startswith("unconnected") or net in WHOLE:
            continue
        rows = [(i["l"], shape(i), i) for i in its]
        gg = groups(rows)
        if net == "GND":
            want = []
            for k in gg:
                if any(rows[q][2].get("via") for q in k) or not any(rows[q][2].get("ref", "").split(".")[0] in fresh for q in k):
                    continue
                # a paddle gets its vias from tools/paddle_vias.py, and one here so that it is joined whatever happens
                want.append(k)
            cl = [[(LAY[rows[q][0]], x, y) for q in k if "ref" in rows[q][2] for x, y in cells(rows[q][1], 0.06)] for k in want]
            for j, c in enumerate(cl):                                    # each pad a net of its own to the router
                L.append("net %d 2 0 1 25 GND@%d 1 %d %s" % (nid("GND"), j, len(c), " ".join("%d %.2f %.2f" % q for q in c)))
            n_net += len(cl)
            n_join += len(cl)
            continue
        # a group without a pad or a pour is a loose end: not a thing to join
        gg = [k for k in gg if any("ref" in rows[q][2] or rows[q][2].get("zone") for q in k)]
        if len(gg) < 2:
            continue
        if all("ref" not in rows[q][2] for k in gg[1:] for q in k) and len([k for k in gg if any("ref" in rows[q][2] for q in k)]) < 2:
            continue
        # islands of a pour with no pad on them are not asked for
        gg = [k for k in gg if any("ref" in rows[q][2] for q in k)] or gg
        if len(gg) < 2:
            continue
        gg.sort(key=lambda k: -sum(rows[q][1].area for q in k))
        cl = []
        for k in gg:
            c = []
            for q in k:
                l, sh, i = rows[q]
                c += [(LAY[l], x, y) for x, y in cells(sh, 0.2 if i.get("zone") else 0.06 if "ref" in i else 0.03)]
            cl.append(c)
        top = net in TOP_ONLY
        sup = net in SUP
        kw, kmin, mask = (3, 3, 1) if top else (2, 0, 31) if sup or WIDE.match(net) else (0, 0, 27)
        if net in ("CLK_JACK", "PPS_JACK"):
            kmin, mask = 0, 17
        if net == "OUT0_JACK":                                            # the look-back's 510 ohm stands under the jack's pin, on the back
            kw, kmin, mask = 3, 0, 16
        if net in RF:                                                     # its vias keep 0.15 mm (gen/project.py, "RF vias")
            mask |= 32
            if kw == 0:
                kw = kmin = 5
        if net[:-2] in STATION and net[-2:] in ("_P", "_N"):
            kw = kmin = 1
        L.append("net %d %d %d 0 %d %s %d %s" % (nid(net), kw, kmin, mask, net, len(cl), " ".join(
            "%d %s" % (len(c), " ".join("%d %.2f %.2f" % q for q in c)) for c in cl)))
        n_net += 1
        n_join += len(cl) - 1
    open(out, "w").write("\n".join(L) + "\n")
    print("prep: %d nets to lay, %d joins" % (n_net, n_join))


def g_refs():
    p = json.load(open(os.path.join(ROOT, "build", "revC", "place.json")))["place"]
    return set(p) | {"H8", "H9"}


def runs(c):
    """A path's cells as straight pieces and vias."""
    tr, vi = [], []
    i = 0
    while i + 1 < len(c):
        l, x, y = c[i]
        if c[i + 1][0] != l:
            vi.append((x, y))
            i += 1
            continue
        d = (c[i + 1][1] - x, c[i + 1][2] - y)
        j = i + 1
        while j + 1 < len(c) and c[j + 1][0] == l and (c[j + 1][1] - c[j][1], c[j + 1][2] - c[j][2]) == d:
            j += 1
        tr.append((l, (x, y), (c[j][1], c[j][2])))
        i = j
    return tr, vi


def read(geo, res, out):
    T, V, bad = [], [], []
    net = None
    for ln in open(res):
        w = ln.split()
        if w[0] == "net":
            net = w[1].split("@")[0]
            if int(w[2]) or int(w[3]):
                bad.append("%s (%s joins not found%s)" % (w[1], w[2], ", shares room" if int(w[3]) else ""))
            continue
        wd, gnd = float(w[1]), int(w[3])
        q = list(map(int, w[4:]))
        c = [tuple(q[k:k + 3]) for k in range(0, len(q), 3)]
        tr, vi = runs(c)
        for l, a, b in tr:
            T.append({"net": net, "layer": NAME[l], "a": [round(a[0] * S, 3), round(a[1] * S, 3)], "b": [round(b[0] * S, 3), round(b[1] * S, 3)], "w": wd})
        if gnd:
            vi.append(c[-1][1:])
        for x, y in vi:                                                  # two ways of a net may use one via
            v = {"net": net, "at": [round(x * S, 3), round(y * S, 3)]}
            if v not in V:
                V.append(v)
    json.dump({"tracks": T, "vias": V}, open(out, "w"))
    print("read: %d tracks, %.0f mm, %d vias; not whole: %s" % (len(T), sum(math.dist(t["a"], t["b"]) for t in T), len(V), ", ".join(bad) or "none"))


def longer(line, more, out_, geo, layer, other):
    """The leg with one trapezoid of 45 degree sides on its outer hand, `more` mm longer, where the layer is clear (0.2 mm); the pair's other leg is on the inner hand."""
    h, top = more / (2 * (math.sqrt(2) - 1)), 1.0
    near = [shape(i) for i in geo["items"] if i["l"] == layer and i["n"] not in PAIR and not i.get("zone")]
    near += [Point(x - OX, y - OY).buffer(r) for x, y, r, n, what in geo["holes"]]
    t = STRtree(near)
    for k in sorted(range(1, len(line) - 2), key=lambda k: -math.dist(line[k], line[k + 1])):
        (x0, y0), (x1, y1) = line[k], line[k + 1]
        q = math.dist(line[k], line[k + 1])
        ux, uy = (x1 - x0) / q, (y1 - y0) / q
        nx, ny = -uy * out_, ux * out_
        s_ = 1.0
        while s_ + top + 2 * h + 1.0 < q:
            new = [(x0 + ux * a + nx * b, y0 + uy * a + ny * b) for a, b in ((s_, 0), (s_ + h, h), (s_ + h + top, h), (s_ + 2 * h + top, 0))]
            z = LineString(new).buffer(0.06 + 0.2)
            if not len(t.query(z, predicate="intersects")):
                return line[:k + 1] + new + line[k + 1:]
            s_ += 0.5
    sys.exit("no room to match the pair's legs")


def read_pair(geo, res, out):
    """The centre line found, as two 0.12 mm legs 0.20 mm apart, with the breakouts at both ends."""
    best = None
    w = None
    for ln in open(res):
        w = ln.split()
        if w[0] == "path":
            q = list(map(int, w[4:]))
            c = [tuple(q[k:k + 3]) for k in range(0, len(q), 3)]
            tr, vi = runs(c)
            n = sum(math.dist(a, b) for _, a, b in tr) * S
            if not vi and (best is None or n < best[0]):
                best = (n, tr)
    if not best:
        sys.exit("no way for the pair")
    n, tr = best
    layer = NAME[tr[0][0]]
    pts = [tr[0][1]] + [b for _, _, b in tr]
    pts = [(x * S, y * S) for x, y in pts]
    if pts[0][0] < pts[-1][0]:
        pts.reverse()                                                    # from the buffer to the connector
    legs = {}
    for name, side in (("GBTCLK_N", 1), ("GBTCLK_P", -1)):               # 1: on the right hand going from the buffer to the connector
        h = 0.16 * side
        off = []
        for k in range(len(pts)):
            d = []
            for a, b in ((k - 1, k), (k, k + 1)):
                if 0 <= a and b < len(pts):
                    q = math.dist(pts[a], pts[b])
                    d.append(((pts[b][0] - pts[a][0]) / q, (pts[b][1] - pts[a][1]) / q))
            nx, ny = sum(-v[1] for v in d), sum(v[0] for v in d)          # the right hand, y down
            q = math.hypot(nx, ny)
            nx, ny = nx / q, ny / q
            m = h / (nx * -d[0][1] + ny * d[0][0])
            off.append((pts[k][0] + nx * m, pts[k][1] + ny * m))
        legs[name] = off
    T, V = [], []
    geo, ends = json.load(open(geo)), {}
    for name, vx, px, pad in (("GBTCLK_N", 178.95, 178.79, (6.995, 53.935)), ("GBTCLK_P", 179.65, 179.81, (6.995, 55.205))):
        if abs(pts[1][1] - pts[0][1]) < 0.5 * abs(pts[1][0] - pts[0][0]):   # the way leaves sideways: each leg straight down from its via first,
            legs[name][0] = (vx, legs[name][0][1])                       # or the outer leg cuts the inner one's corner (2026-12-26, a short)
        ends[name] = ([(vx, 39.10)] + legs[name] + [pad], vx, px, pad)
    size = {n: sum(math.dist(a, b) for a, b in zip(v[0], v[0][1:])) for n, v in ends.items()}
    a, b = sorted(size, key=size.get)
    if size[b] - size[a] > 0.05:
        ends[a] = (longer(ends[a][0], size[b] - size[a], 1 if a == "GBTCLK_N" else -1, geo, layer, ends[b][0]),) + ends[a][1:]
    gap = LineString(ends["GBTCLK_N"][0]).distance(LineString(ends["GBTCLK_P"][0])) - 0.12
    if gap < 0.15:
        sys.exit("the pair's legs come %.3f mm near each other" % gap)
    for name, (line, vx, px, pad) in ends.items():
        T += [{"net": name, "layer": layer, "a": a, "b": b, "w": 0.12} for a, b in zip(line, line[1:])]
        T.append({"net": name, "layer": "F.Cu", "a": (px, 38.30), "b": (vx, 39.10), "w": 0.12})
        V += [{"net": name, "at": (vx, 39.10)}, {"net": name, "at": pad}]
        legs[name] = sum(math.dist(a, b) for a, b in zip(line, line[1:]))
    json.dump({"tracks": T, "vias": V}, open(out, "w"))
    print("pair on %s: %s mm, first turn %s" % (layer, {k: round(v, 3) for k, v in legs.items()}, [tuple(round(q, 2) for q in p) for p in pts[:3]]))


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if a[0] == "prep":
        prep(a[1], a[2], "--pairs" in sys.argv)
    elif "--pairs" in sys.argv:
        read_pair(a[1], a[2], a[3])
    else:
        read(*a[1:4])
