#!/usr/bin/env python3
"""DC resistance of every rail's copper from its source to each chip's supply pins, on the board as routed
(SIMULATION_PLAN.md row 8; ECP5-2ADC-2DAC's tools/power_path.py made general).

    python3 tools/rail_drop.py [board.kicad_pcb] [--path RAIL]

The copper: tracks (35 um outer, 17.5 um inner: JLC06161H-7628's 1 oz / 0.5 oz), 1 mOhm a via, a zone of the rail
as a node every via and through-hole pad inside it joins. A rail's sources are the pads on it of a regulator's output
pin (its model pin name OUT, VOUT, VO or the like), of a bead or a switcher's inductor, of the FMC connector or the
DC jack. Each chip's worst pin is printed with the drop at the chip's share of the rail's current if the model gives
one, else the resistance alone. Dijkstra on resistance: a lower bound where the copper branches (parallel paths
lower it further), which is the right side to err on for a check.
"""
import collections
import heapq
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "sim", "aslaid"))
import geom as G                                                        # noqa: E402

RHO = 1.72e-8
T = {"F.Cu": 35e-6, "B.Cu": 35e-6, "In1.Cu": 17.5e-6, "In2.Cu": 17.5e-6, "In3.Cu": 17.5e-6, "In4.Cu": 17.5e-6}
LAYERS = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"]
OUT_PINS = ("OUT", "VOUT", "VO", "OUTPUT", "LDO_OUT", "VREG")
SKIP = {"GND"}


def key(L, x, y):
    return (L, round(x, 2), round(y, 2))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    pcb = args[0] if args else os.path.join(ROOT, "hardware", "CostasLink-FMC.kicad_pcb")
    want_path = sys.argv[sys.argv.index("--path") + 1] if "--path" in sys.argv else None
    B = G.load(pcb)
    bi = json.load(open(os.path.join(ROOT, "build", "board_input.json")))
    parts, rails = bi["parts"], [r for r in bi["supplies"] if r not in SKIP]
    fills = B["fill"]
    worst_all = []
    for net in rails:
        adj = collections.defaultdict(list)

        def link(a, b, r):
            adj[a].append((b, r))
            adj[b].append((a, r))
        segs = [s for s in B["seg"] if s[6] == net]
        for (x0, y0, x1, y1, w, L, n) in segs:
            ln = math.hypot(x1 - x0, y1 - y0) * 1e-3
            link(key(L, x0, y0), key(L, x1, y1), RHO * ln / (w * 1e-3 * T.get(L, 35e-6)) if ln else 0.0)
        # T-junctions: an end on another segment's body
        for (x0, y0, x1, y1, w, L, n) in segs:
            for (px, py) in ((x0, y0), (x1, y1)):
                for (u0, v0, u1, v1, w2, L2, n2) in segs:
                    if L2 != L:
                        continue
                    dx, dy = u1 - u0, v1 - v0
                    ll = dx * dx + dy * dy
                    if ll < 1e-9:
                        continue
                    t = ((px - u0) * dx + (py - v0) * dy) / ll
                    if 0.02 < t < 0.98 and math.hypot(px - u0 - t * dx, py - v0 - t * dy) <= w2 / 2:
                        r = RHO * math.sqrt(ll) * 1e-3 / (w2 * 1e-3 * T.get(L2, 35e-6))
                        j = key(L2, u0 + t * dx, v0 + t * dy)
                        link(key(L2, u0, v0), j, r * t)
                        link(j, key(L2, u1, v1), r * (1 - t))
                        link(key(L, px, py), j, 0.0)
        zone_layers = {L for (L, n) in fills if n == net}
        vias = [(v[0], v[1]) for v in B["via"] if v[4] == net]
        ends = collections.defaultdict(list)
        for (x0, y0, x1, y1, w, L, n) in segs:
            ends[L] += [(x0, y0, w), (x1, y1, w)]
        for (vx, vy) in vias:
            for i in range(len(LAYERS) - 1):
                link(key(LAYERS[i], vx, vy), key(LAYERS[i + 1], vx, vy), 0.001)
            for L in zone_layers:
                if G.inside(G.np.array([[vx, vy]]), fills[(L, net)])[0]:
                    link(key(L, vx, vy), ("ZONE", L), 0.0005)
            for L in LAYERS:                       # a track ending on the via's annulus is joined to it
                for (ex, ey, w) in ends.get(L, []):
                    if 0 < math.hypot(ex - vx, ey - vy) <= 0.225 + w / 2:
                        link(key(L, ex, ey), key(L, vx, vy), 0.0002)
        pad_nodes = {}
        for p in B["pad"]:
            if p["net"] != net:
                continue
            lays = [l for l in p["layers"] if l.endswith(".Cu") and l in LAYERS] or (LAYERS if p["drill"] else [])
            if p["drill"] or "*.Cu" in p["layers"]:
                lays = LAYERS
            node = key(lays[0] if lays else "F.Cu", p["x"], p["y"])
            for i in range(len(lays) - 1):
                link(key(lays[i], p["x"], p["y"]), key(lays[i + 1], p["x"], p["y"]), 0.001)
            P = G.pad_poly(p)
            for L in lays:
                pn = key(L, p["x"], p["y"])
                for (ex, ey, w) in ends.get(L, []):
                    if G.inside(G.np.array([[ex, ey]]), [P])[0]:
                        link(pn, key(L, ex, ey), 0.0002)
                if L in zone_layers and G.inside(G.np.array([[p["x"], p["y"]]]), fills[(L, net)])[0]:
                    link(pn, ("ZONE", L), 0.0005)
            pad_nodes[(p["ref"], p["num"])] = node
        # the sources
        src = []
        for (ref, num), nd in pad_nodes.items():
            d = parts.get(ref, {})
            name = (d.get("names") or {}).get(num, "")
            if (d.get("npins", 0) > 2 and name.upper() in OUT_PINS) or ref.startswith(("FB", "J101", "J350")) or \
                    (ref.startswith("L") and d.get("pkg") not in ("0402", "0603")):
                src.append(nd)
        if not src:
            print("%-12s no source found among %d pads" % (net, len(pad_nodes)))
            continue
        dist = {s: 0.0 for s in src}
        prev = {}
        pq = [(0.0, s) for s in src]
        while pq:
            d, u = heapq.heappop(pq)
            if d > dist.get(u, 1e9):
                continue
            for v, r in adj[u]:
                nd = d + r
                if nd < dist.get(v, 1e9):
                    dist[v] = nd
                    prev[v] = u
                    heapq.heappush(pq, (nd, v))
        per = collections.defaultdict(list)
        for (ref, num), nd in pad_nodes.items():
            if parts.get(ref, {}).get("npins", 0) > 2:
                per[ref].append((dist.get(nd, float("inf")), num))
        line = []
        unreached = []
        for ref in sorted(per):
            w, num = max(per[ref])
            if w == float("inf"):
                unreached.append("%s.%s" % (ref, num))
            else:
                line.append("%s %.0f" % (ref, w * 1e3))
                worst_all.append((w, net, ref, num))
        print("%-12s %2d sources; worst pin per chip, mOhm: %s%s" % (net, len(src), ", ".join(line) or "-",
                                                                     ("   UNREACHED: " + " ".join(unreached)) if unreached else ""))
        if want_path == net:
            for (ref, num), nd in pad_nodes.items():
                if (dist.get(nd, 0), ref, num) and nd in prev:
                    u, steps = nd, []
                    while u in prev:
                        steps.append(u)
                        u = prev[u]
                    print("   %s.%s: %.1f mOhm over %d nodes" % (ref, num, dist[nd] * 1e3, len(steps)))
    worst_all.sort(reverse=True)
    print("highest: " + ", ".join("%s %s.%s %.0f mOhm" % (n, r, p, w * 1e3) for w, n, r, p in worst_all[:12]))
    # the drop, bounded: each rail's whole current (docs/MODEL_CHECKS.md's budget) through its worst pin's resistance
    amps = {}
    for line in open(os.path.join(ROOT, "docs", "MODEL_CHECKS.md")):
        c = [x.strip() for x in line.split("|")]
        if len(c) > 7 and c[1] and c[6].startswith("**"):
            try:
                amps[c[1]] = float(c[6].strip("*")) / 1000.0
            except ValueError:
                pass
    rows = sorted(((w * amps.get(n, 0.0), n, r, p, w) for w, n, r, p in worst_all if n in amps), reverse=True)
    print("drop at the rail's whole current through its worst pin (an upper bound): " +
          ", ".join("%s %s.%s %.0f mV" % (n, r, p, v * 1e3) for v, n, r, p, w in rows[:12]))


if __name__ == "__main__":
    main()
