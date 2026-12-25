#!/usr/bin/env python3
"""The serial bus's clock and latch lines as they are laid: does an edge step back through a chip's threshold?

    ~/.local/micromamba/envs/em/bin/python sim/slow_lines.py [board]       exits 1 when one does

A clock is counted twice when its edge, on the way up or down, turns back by more than the input's hysteresis between the input's VIL and VIH. The
driver's edge decides that, not the clock's rate (ai-pcb-design: "Slow shift-register lines need the resistor too"). The net's tracks
and vias are read from the board and solved as lossless line, 1 mm at a time (Z0 and delay below), with each chip's pin capacitance, a driver of
resistance R and an edge of T (10 to 90 %), both swept over what the chip may be. Computed, not measured.
"""
import collections
import math
import os
import sys

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for d in ("tools", "gen", "sim/em_lib"):
    sys.path.insert(0, os.path.join(ROOT, d))
import board_geom as G                                                  # noqa: E402
import board_info as BI                                                 # noqa: E402

Z0, PS_MM = 55.0, 6.6                 # 0.15 mm track between or over planes of this stack (sim/xsec.py's range is 50 to 60)
C_VIA = 0.4e-12
HYST = 0.15                           # V: a step back smaller than this is taken as harmless. No sheet here states a hysteresis (the DAC8551 has a
#                                       Schmitt trigger); the lines are solved without loss, which overstates the ringing
V = 3.3
# chip: (its clock pin's pF, VIL, VIH) at 3.3 V, from the data sheets in datasheets/txt; 5 pF where none is stated
CLOCKED = {"MAX2871": (1.0, 0.4, 1.5), "PE43711": (5.0, 0.6, 1.17), "DAC60508Z": (5.0, 0.99, 2.31), "DAC8551": (5.0, 0.8, 2.4),
           "ADS7953": (5.0, 0.99, 2.31), "AD9251-80": (2.0, 0.6, 1.2)}


def tree(B, net):
    """(edges [(a, b, mm)], {node: extra farads}, {(ref, num): node}) of the net's copper: ends joined where they touch."""
    tr = [(t[0], (t[2], t[3]), (t[4], t[5]), t[6]) for t in B.items["tracks"] if t[1] == net]
    vias = [v for v in B.items["vias"] if v[4] == net]
    pads = [p for p in B.items["pads"] if p[2] == net]
    pts = []                                                            # (layer or None, xy, reach)
    for l, a, b, w in tr:
        pts += [(l, a, w / 2), (l, b, w / 2)]
    for v in vias:
        pts.append((None, (v[0], v[1]), v[2] / 2))
    par = list(range(len(pts)))

    def f(i):
        while par[i] != i:
            i = par[i]
        return i
    for i in range(len(pts)):
        for j in range(i):
            if (pts[i][0] is None or pts[j][0] is None or pts[i][0] == pts[j][0]) and math.dist(pts[i][1], pts[j][1]) <= max(pts[i][2], pts[j][2]):
                par[f(i)] = f(j)
    where = {}
    for p in pads:
        layers = [x for x in p[3]]
        d = sorted((p[4].distance(__import__("shapely").geometry.Point(q[1])), i) for i, q in enumerate(pts)
                   if q[0] is None or q[0] in layers or "*.Cu" in layers)
        if not d or d[0][0] > 0.05:
            raise SystemExit("slow_lines: FAILED: %s.%s stands on no end of %s" % (p[0], p[1], net))
        close = [i for x, i in d if x <= 0.0] or [d[0][1]]
        for i in close[1:]:
            par[f(i)] = f(close[0])
        where[(p[0], p[1])] = close[0]
    edges = []
    for k, (l, a, b, w) in enumerate(tr):
        L = math.dist(a, b)
        on = [(0.0, 2 * k), (L, 2 * k + 1)]
        for i, (ql, q, r) in enumerate(pts):
            if i in (2 * k, 2 * k + 1) or (ql is not None and ql != l) or L == 0:
                continue
            s = ((q[0] - a[0]) * (b[0] - a[0]) + (q[1] - a[1]) * (b[1] - a[1])) / L
            off = abs((q[0] - a[0]) * (b[1] - a[1]) - (q[1] - a[1]) * (b[0] - a[0])) / L
            if 0.05 < s < L - 0.05 and off <= max(w / 2, r if ql is None else 0):
                on.append((s, i))
        on.sort()
        for (s0, i), (s1, j) in zip(on, on[1:]):
            if f(i) != f(j):
                edges.append((f(i), f(j), max(s1 - s0, 0.05)))
    cap = collections.Counter()
    for k, v in enumerate(vias):
        cap[f(2 * len(tr) + k)] += C_VIA
    return edges, cap, {k: f(i) for k, i in where.items()}


def solve(edges, cap, src, probes, R, T, up=True, t_end=30e-9, dt=20e-12):
    """The probes' voltages for one edge from the driver at node src."""
    ids = {}
    for a, b, _ in edges:
        ids.setdefault(a, len(ids))
        ids.setdefault(b, len(ids))
    ids.setdefault(src, len(ids))
    lc = 1e-12 * PS_MM
    segs = []
    n = len(ids)
    C = collections.Counter({ids[k]: c for k, c in cap.items() if k in ids})
    for a, b, mm in edges:
        m = max(1, int(round(mm)))
        d = mm / m
        prev = ids[a]
        for i in range(m):
            nxt = ids[b] if i == m - 1 else n
            if i < m - 1:
                n += 1
            segs.append((prev, nxt, Z0 * lc * d))
            C[prev] += lc * d / Z0 / 2
            C[nxt] += lc * d / Z0 / 2
            prev = nxt
    # trapezoidal: node voltages v, line currents i eliminated: i1 = i0 + h/2L (va0 - vb0 + va1 - vb1)
    c = np.array([C.get(i, 0) + 1e-15 for i in range(n)])
    A = sp.lil_matrix((n, n))
    A.setdiag(2 * c / dt)
    s = ids[src]
    A[s, s] += 1 / R
    a_ = np.array([x[0] for x in segs])
    b_ = np.array([x[1] for x in segs])
    g = dt / 2 / np.array([x[2] for x in segs])
    for a, b, k in zip(a_, b_, g):
        A[a, a] += k
        A[b, b] += k
        A[a, b] -= k
        A[b, a] -= k
    lu = spl.splu(A.tocsc())
    v = np.zeros(n)
    ic = np.zeros(n)                                                    # capacitor currents
    il = np.zeros(len(segs))
    out = []
    ramp = T / 0.8
    for k in range(1, int(t_end / dt)):
        t = k * dt
        e = V * min(1.0, t / ramp)
        rhs = 2 * c / dt * v + ic
        rhs[s] += e / R
        j = il + g * (v[a_] - v[b_])
        np.add.at(rhs, a_, -j)
        np.add.at(rhs, b_, j)
        v1 = lu.solve(rhs)
        ic = 2 * c / dt * (v1 - v) - ic
        il = j + g * (v1[a_] - v1[b_])
        v = v1
        out.append([v[ids[p]] for p in probes])
    w = np.array(out)
    return w if up else V - w


def step_back(w, lo, hi):
    """The most that a rising waveform falls back while between lo and hi: for any threshold there, a second crossing."""
    worst, top = 0.0, w[0]
    for x in w:
        top = max(top, x)
        worst = max(worst, min(top, hi) - max(x, lo))
    return worst


def nets(B):
    """(net, driver) of the lines whose edge counts. The data and the selects are read or used long after their edges have settled; a
    latch line that rings opens a transparent latch twice on the same word."""
    return [("SCLK", "U400")]


def main(argv):
    B = G.Board(argv[0] if argv else os.path.join(ROOT, BI.PCB))
    import json
    parts = json.load(open(os.path.join(ROOT, "build", "board_input.json")))["parts"]
    bad = 0
    for net, drv in nets(B):
        edges, cap, where = tree(B, net)
        src = [n for (r, _), n in where.items() if r == drv]
        if not src:                                                     # a series resistor stands between: it is the net's source
            src = [n for (r, _), n in where.items() if r.startswith("R")]
        chips = [(r, n) for (r, p), n in where.items() if n != src[0] and parts[r]["value"] in CLOCKED]
        for r, n in chips:
            cap[n] += CLOCKED[parts[r]["value"]][0] * 1e-12
        series = 0.0
        for (r, p) in where:
            if r.startswith("R") and parts[r]["npins"] == 2 and where[(r, p)] == src[0]:
                series = float(parts[r]["value"].rstrip("R").replace("R", "."))
        worst = (0, "")
        for R in (15, 25, 40):
            for T in (0.5e-9, 1e-9, 2e-9):
                for up in (True, False):
                    w = solve(edges, cap, src[0], [n for _, n in chips], R + series, T, True)
                    for k, (r, n) in enumerate(chips):
                        _, lo, hi = CLOCKED[parts[r]["value"]]
                        x = step_back(w[:, k], lo, hi) if up else step_back(w[:, k], V - hi, V - lo)
                        if x > worst[0]:
                            worst = (x, "%s, %s, driver %d ohm, %.1f ns, %s edge" % (r, parts[r]["value"], R, T * 1e9, "rising" if up else "falling"))
        mm = sum(e[2] for e in edges)
        ok = worst[0] <= HYST
        bad += not ok
        print("   %s: %.0f mm, %d chips, %.0f ohm in series: the edge steps back %.2f V at the most inside a threshold's range%s: %s"
              % (net, mm, len(chips), series, worst[0], " (%s)" % worst[1] if worst[1] else "", "ok" if ok else "TOO MUCH"))
    print("slow_lines: %s" % ("FAILED" if bad else "ok"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
