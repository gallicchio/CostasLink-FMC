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
    ("demodulator's pins to their 22 ohm", r"^DEM_[IQ](HI|LO)_S$"),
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


# A net whose fast path is between two named kinds of part, whatever else hangs on it (an amplifier's output has its
# feedback resistor, the ADC's tap and the fallback integrator's on it besides the 22 ohm the signal leaves by)
BETWEEN = {r"^[IQ]_AMP[PN]$": ("U860", "U870", "R865", "R866", "R875", "R876"),
           # a modulator pin's node: the 174 ohm the step arrives through, not the 124 and 909 ohm that hang on it
           r"^BB[IQ][PN]$": ("U740", "R708", "R710", "R728", "R730")}


def _walk(adj, s):
    import heapq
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
    return dist


def pad_delay(B, net, a, b):
    """(ps, mm, vias) through the net's copper from pad a to pad b, each (ref, pad number); None if not joined."""
    adj, pads, chain, total = _graph(B, net)
    d = _walk(adj, ("P",) + tuple(a)).get(("P",) + tuple(b))
    return None if d is None else (d[0], d[1], d[2] // 2)


def net_paths(B, net):
    """(the longest pad-to-pad delay in ps through the copper, its length in mm, the vias on it, the net's total mm):
    a graph of the net's tracks (T-junctions split, vias joining layers, pads joining whatever ends inside them),
    shortest path between every pair of pads, the longest of those."""
    adj, pads, chain, total = _graph(B, net)
    for pat, refs in BETWEEN.items():
        if re.match(pat, net):
            pads = chain = [h for h in pads if h[1] in refs]
    ends = chain if len(chain) >= 2 else pads
    worst = (0.0, 0.0, 0)
    for s in ends:
        dist = _walk(adj, s)
        for t in ends:
            if t != s and t in dist and dist[t][0] > worst[0]:
                worst = dist[t]
    return worst[0], worst[1], worst[2] // 2 if worst[2] else 0, total


def _graph(B, net):
    mids = {}
    segs = [s for s in B["seg"] if s[6] == net]
    adj = collections.defaultdict(list)

    def link(a, b, ps, mm, via=0):
        adj[a].append((b, ps, mm, via))
        adj[b].append((a, ps, mm, via))
    for (x0, y0, x1, y1, w, L, n) in segs:
        # Each node is keyed by a point read from the file, never by one worked out here: a track end at 11.205 and
        # the same end as x0 + (x1 - x0) * 1.0 can round to 11.20 and 11.21. (2026-11-27: eleven of the sixteen
        # hand-laid transmit legs, whose corners fall on half hundredths, were "copper with no path between its pins".)
        cuts = {0.0: (x0, y0), 1.0: (x1, y1)}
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
                    cuts[t] = (px, py)
        # ... and a via of the net standing on the track between its ends (a bar through a column of vias)
        for v in B["via"]:
            if v[4] != net:
                continue
            dx, dy = x1 - x0, y1 - y0
            ll = dx * dx + dy * dy
            if ll < 1e-9:
                continue
            t = ((v[0] - x0) * dx + (v[1] - y0) * dy) / ll
            if 0.01 < t < 0.99 and math.hypot(v[0] - x0 - t * dx, v[1] - y0 - t * dy) <= w / 2:
                cuts[t] = (v[0], v[1])
                mids.setdefault(L, []).append((v[0], v[1], w))
        ts = sorted(cuts)
        for ta, tb in zip(ts, ts[1:]):
            a = key(L, *cuts[ta])
            b = key(L, *cuts[tb])
            mm = math.hypot(x1 - x0, y1 - y0) * (tb - ta)
            link(a, b, PS_MM.get(L, 7.1) * mm, mm)
    ends = collections.defaultdict(list)
    for (x0, y0, x1, y1, w, L, n) in segs:
        ends[L] += [(x0, y0, w), (x1, y1, w)]
    for L, pts in mids.items():
        ends[L] += pts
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
    # is measured between all its pads (net_paths)
    total = sum(math.hypot(s[2] - s[0], s[3] - s[1]) for s in segs)
    return adj, pads, chain, total


def transmit(B):
    """Each transmit pair from its connector pads through its two resistors of an array to its axis's dividers:
    {pair: ps}, the mean of its two legs. An array's resistor is between pins n and 9 - n."""
    out = {}
    pads = {}
    for p in B["pad"]:
        pads.setdefault(p["net"], []).append((p["ref"], p["num"]))
    for net in sorted(pads):
        m = re.match(r"^(TX[IQ])(\d)_([PN])$", net)
        if not m:
            continue
        ax, k, leg = m.groups()
        conn = [q for q in pads[net] if q[0] == "J101"]
        arr = [q for q in pads[net] if q[0].startswith("RN")]
        node = "%s_J%s" % (ax, leg)
        div = [q for q in pads.get(node, []) if q[0].startswith("R") and not q[0].startswith("RN")]
        if not (len(conn) == 1 and len(arr) == 1 and len(div) == 1):
            continue
        d1 = pad_delay(B, net, conn[0], arr[0])
        d2 = pad_delay(B, node, (arr[0][0], str(9 - int(arr[0][1]))), div[0])
        if d1 and d2:
            out.setdefault(ax + k, []).append(d1[0] + d2[0])
    return {k: sum(v) / len(v) for k, v in out.items() if len(v) == 2}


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
    rx = sum(out[g][0]["ps"] for g in ("demodulator's pins to their 22 ohm", "demodulator to baseband amplifiers", "baseband amplifiers to their output resistors",
                                       "output resistors to the comparators", "window comparators to the FMC (LVDS)") if out.get(g))
    tx = sum(out[g][0]["ps"] for g in ("FMC transmit pairs into the drive network", "drive network into the modulator") if out.get(g))
    # pair by pair through the arrays where the board has them: the longest pair and the longest node are not one path
    through = transmit(B)
    if len(through) == 8:
        for ax in ("TXI", "TXQ"):
            v = [through[k] for k in through if k.startswith(ax)]
            print("   %s, connector to divider, pair by pair: %.0f to %.0f ps" % (ax, min(v), max(v)))
        out["transmit pairs, connector to divider"] = [dict(net=k, ps=round(v)) for k, v in sorted(through.items(), key=lambda t: -t[1])]
        bb = max((r["ps"] for r in out.get("drive network into the modulator", []) if r["net"].startswith("BB")), default=0)
        tx = round(max(through.values())) + bb
    # written after the pairs' through delays are added (until 2026-12-09 it was written before, and the README's
    # trajectories, docs/readme_figures.py iq_setup, fell back to each pair's delay to its array alone)
    where = BI.CHECKS if os.path.abspath(pcb) == os.path.abspath(BI.PCB) else os.path.dirname(os.path.abspath(pcb))
    os.makedirs(where, exist_ok=True)
    json.dump(out, open(os.path.join(where, "fastpath_lengths.json"), "w"), indent=1)
    print("the turnaround's copper, each leg's longest net: receive %d ps + transmit %d ps = %.2f ns" % (rx, tx, (rx + tx) / 1000.0))
    if lost:
        print("fastpath_lengths: %d nets have copper and no path between their pins (in pieces, or a layer this tool "
              "does not know): %s" % (len(lost), "; ".join(sorted(lost))))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
