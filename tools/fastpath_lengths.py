#!/usr/bin/env python3
"""The fast path's copper as routed: every net of the latency legs, its longest pin-to-pin path through the copper
(not the sum of its branches) between the chips and connectors on it (or, on a resistor network's node, between all
its pads), the vias on it, and its delay.

    python3 tools/fastpath_lengths.py [board.kicad_pcb]        default hardware/CostasLink-FMC.kicad_pcb

Delay per millimetre from each layer's effective permittivity: the top and bottom lines are microstrip-like under the
mask (eps_eff about 3.3: 6.1 ps/mm, sim/xsec.py's table), the inner layers stripline in 7628 (eps_r about 4.5:
7.1 ps/mm); a via about 10 ps. Groups (docs/research/LATENCY_ESTIMATE.md's legs):
  demodulator outputs to the baseband amplifiers; the amplifiers to the comparators; the comparators' LVDS to the FMC;
  the detector inputs to their comparators and on to the FMC; the FMC to the trigger drivers and on to the jacks;
  the FMC's transmit pairs through the drive network into the modulator.
Writes hardware/checks/fastpath_lengths.json for the shipped board (a trial's beside its board), and prints
each group's longest net.
"""
import collections
import json
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "sim", "aslaid"))
sys.path.insert(0, os.path.join(ROOT, "gen"))
import geom as G                                                        # noqa: E402
import board_info as BI                                                 # noqa: E402

# Every copper layer of the eight-layer board. (Until 2026-11-27 this listed In1 to In4, the six-layer board's: a
# track on In5 was then joined to no via and no pad, the net's walk found no path, and the net was reported as 0 mm.
# 13 of the 16 transmit legs were, on every eight-layer board measured that day and the night before, and the
# "longest" printed was the longest of the three that lay on In2 alone: 595 ps where the longest leg was about 660.)
PS_MM = {"F.Cu": 6.1, "B.Cu": 6.1, "In1.Cu": 7.1, "In2.Cu": 7.1, "In3.Cu": 7.1, "In4.Cu": 7.1, "In5.Cu": 7.1,
         "In6.Cu": 7.1}
PS_VIA = 10.0
GROUPS = [
    ("demodulator to baseband amplifiers", r"^DEM_[IQ](HI|LO)$|^[IQ]_IN[PN]$"),
    ("baseband amplifiers to their output resistors", r"^[IQ]_AMP[PN]$"),
    ("output resistors to the comparators", r"^[IQ]_OUT[PN]$"),
    ("window comparators to the FMC (LVDS)", r"^[IQ]W\d_[PN]$|^SGN_I_[PN]$"),
    ("detector inputs to their comparators", r"^DET[AB]_(IN|DIV|JACK)$"),
    ("detector comparators to the FMC (LVDS)", r"^DET_[AB](_HI)?_[PN]$"),
    ("FMC to the trigger drivers", r"^TRIG\d(_3V3)?$|^TRIG\d_DRV$"),
    ("trigger drivers to the jacks", r"^TRIG\d_JACK$"),
    ("FMC transmit pairs into the drive network", r"^TX[IQ]\d_[PN]$"),
    ("drive network into the modulator", r"^BB[IQ][PN]$|^TXI_J[PN]$|^TXQ_J[PN]$"),
]


def key(L, x, y):
    return (L, round(x, 2), round(y, 2))


def net_paths(B, net):
    """(the longest pad-to-pad delay in ps through the copper, its length in mm, the vias on it, the net's total mm):
    a graph of the net's tracks (T-junctions split, vias joining layers, pads joining whatever ends inside them),
    shortest path between every pair of pads, the longest of those."""
    import heapq
    segs = [s for s in B["seg"] if s[6] == net]
    adj = collections.defaultdict(list)

    def link(a, b, ps, mm, via=0):
        adj[a].append((b, ps, mm, via))
        adj[b].append((a, ps, mm, via))
    for (x0, y0, x1, y1, w, L, n) in segs:
        cuts = [0.0, 1.0]
        for (u0, v0, u1, v1, w2, L2, n2) in segs:
            if L2 != L:
                continue
            for (px, py) in ((u0, v0), (u1, v1)):
                dx, dy = x1 - x0, y1 - y0
                ll = dx * dx + dy * dy
                if ll < 1e-9:
                    continue
                t = ((px - x0) * dx + (py - y0) * dy) / ll
                if 0.01 < t < 0.99 and math.hypot(px - x0 - t * dx, py - y0 - t * dy) <= w / 2:
                    cuts.append(t)
        cuts = sorted(set(cuts))
        for ta, tb in zip(cuts, cuts[1:]):
            a = key(L, x0 + (x1 - x0) * ta, y0 + (y1 - y0) * ta)
            b = key(L, x0 + (x1 - x0) * tb, y0 + (y1 - y0) * tb)
            mm = math.hypot(x1 - x0, y1 - y0) * (tb - ta)
            link(a, b, PS_MM.get(L, 7.1) * mm, mm)
    ends = collections.defaultdict(list)
    for (x0, y0, x1, y1, w, L, n) in segs:
        ends[L] += [(x0, y0, w), (x1, y1, w)]
    layers = list(PS_MM)
    for v in B["via"]:
        if v[4] != net:
            continue
        vx, vy = v[0], v[1]
        hub = ("V", round(vx, 2), round(vy, 2))
        for L in layers:
            for (ex, ey, w) in ends.get(L, []):
                if math.hypot(ex - vx, ey - vy) <= v[2] / 2 + w / 2:
                    link(hub, key(L, ex, ey), PS_VIA / 2, 0.0, 1)
    pads, chain = [], []
    for p in B["pad"]:
        if p["net"] != net:
            continue
        hub = ("P", p["ref"], p["num"])
        pads.append(hub)
        if p["ref"][:1] in "UJT":
            chain.append(hub)
        P = G.pad_poly(p)
        for L in layers:
            if not (L in p["layers"] or p["drill"] or "*.Cu" in p["layers"]):
                continue
            for (ex, ey, w) in ends.get(L, []):
                if G.inside(G.np.array([[ex, ey]]), [P])[0]:
                    link(hub, key(L, ex, ey), 0.0, 0.0)
        # a via standing in the pad, or touching it, with no track between them on the pad's face (a trigger line came
        # up a via whose pad overlaps its translator's pin: the walk found no path and the net was left out)
        for v in B["via"]:
            if v[4] != net:
                continue
            pts = [[v[0], v[1]]] + [[v[0] + 0.98 * v[2] / 2 * math.cos(a_ * math.pi / 6), v[1] + 0.98 * v[2] / 2 * math.sin(a_ * math.pi / 6)]
                                    for a_ in range(12)]
            if G.inside(G.np.array(pts), [P]).any():
                link(hub, ("V", round(v[0], 2), round(v[1], 2)), PS_VIA / 2, 0.0, 1)
    # the latency runs between the chain's parts (chips, connectors, transformers): a branch to a pull-down or to the
    # ADC's tap costs capacitance, not this path's delay. A net with fewer than two of them (a resistor network's node)
    # is measured between all its pads
    ends = chain if len(chain) >= 2 else pads
    worst = (0.0, 0.0, 0)
    for s in ends:
        dist = {s: (0.0, 0.0, 0)}
        pq = [(0.0, 0.0, 0, s)]
        while pq:
            d, mm, vias, u = heapq.heappop(pq)
            if d > dist[u][0] + 1e-9:
                continue
            for v, ps, m2, via in adj[u]:
                nd = d + ps
                if v not in dist or nd < dist[v][0] - 1e-9:
                    dist[v] = (nd, mm + m2, vias + via)
                    heapq.heappush(pq, (nd, mm + m2, vias + via, v))
        for t in ends:
            if t != s and t in dist and dist[t][0] > worst[0]:
                worst = dist[t]
    total = sum(math.hypot(s[2] - s[0], s[3] - s[1]) for s in segs)
    return worst[0], worst[1], worst[2] // 2 if worst[2] else 0, total


def main():
    pcb = sys.argv[1] if len(sys.argv) > 1 else BI.PCB
    B = G.load(pcb)
    names = {s[6] for s in B["seg"]}
    out = {}
    lost = []                       # nets with copper and no path between their pins: not walked, never "0 mm"
    for name, pat in GROUPS:
        rows = []
        for n in names:
            if re.match(pat, n):
                ps, mm, vias, total = net_paths(B, n)
                if ps <= 0.0 and total > 0.3:
                    lost.append("%s (%.1f mm of copper)" % (n, total))
                    continue
                rows.append((ps, n, mm, vias))
        rows.sort(reverse=True)
        out[name] = [dict(net=n, mm=round(mm, 1), vias=v, ps=round(ps)) for ps, n, mm, v in rows]
        if rows:
            ps, n, mm, v = rows[0]
            print("%-44s %2d nets; longest pin-to-pin %-12s %5.1f mm, %d vias, %4.0f ps" % (name, len(rows), n, mm, v, ps))
        else:
            print("%-44s no nets matched" % name)
    # the shipped board's lengths go with its checks; a trial board's beside it
    where = BI.CHECKS if os.path.abspath(pcb) == os.path.abspath(BI.PCB) else os.path.dirname(os.path.abspath(pcb))
    os.makedirs(where, exist_ok=True)
    json.dump(out, open(os.path.join(where, "fastpath_lengths.json"), "w"), indent=1)
    rx = sum(out[g][0]["ps"] for g in ("demodulator to baseband amplifiers", "baseband amplifiers to their output resistors",
                                       "output resistors to the comparators", "window comparators to the FMC (LVDS)") if out.get(g))
    tx = sum(out[g][0]["ps"] for g in ("FMC transmit pairs into the drive network", "drive network into the modulator") if out.get(g))
    print("the turnaround's copper, each leg's longest net: receive %d ps + transmit %d ps = %.2f ns" % (rx, tx, (rx + tx) / 1000.0))
    if lost:
        print("fastpath_lengths: %d nets have copper and no path between their pins (in pieces, or a layer this tool "
              "does not know): %s" % (len(lost), "; ".join(sorted(lost))))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
