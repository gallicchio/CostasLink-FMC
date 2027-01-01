#!/usr/bin/env python3
"""DC resistance of every rail's copper from its source to each chip's supply pins, on the board as routed
(SIMULATION_PLAN.md row 8; ECP5-2ADC-2DAC's tools/power_path.py made general).

    python3 tools/rail_drop.py [board.kicad_pcb] [--path RAIL]

The copper: tracks (35 um outer, 15.2 um inner: the stack-up's own, gen/stack.py), 1 mOhm a via, a zone of the rail
as a node every via and through-hole pad inside it joins. A rail's sources are the pads on it of a regulator's output
pin (its model pin name OUT, VOUT, VO or the like), of a bead or a switcher's inductor, of the FMC connector or the
DC jack. Each chip's worst pin is printed with the drop at the chip's share of the rail's current if the model gives
one, else the resistance alone. Dijkstra on resistance: one path's, so an upper bound where the copper branches (parallel paths
lower the true figure), which is the right side to err on for a check.

The current (rev A's REVB R1, 2026-12-02): each part's typical current from the circuit model (its supply pins, a
regulator's input, a bead's whole node) carried from its farthest pin back to the source along those paths, summed
where they share copper; a rail with two sources judged with each alone as well. Every track 0.5 mm long or more
and every via judged against the current that warms it DT (IPC-2221's outer curve); one over fails.
`--json FILE` writes the tracks over, for tools/widen_heavy.py.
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
sys.path.insert(0, os.path.join(ROOT, "gen"))
import stack as ST                                                      # noqa: E402
T = {name: t * 1e-3 for name, kind, t in ST.STACKUP if kind == "copper"}
LAYERS = list(ST.COPPER)
OUT_PINS = ("OUT", "VOUT", "VO", "OUTPUT", "LDO_OUT", "VREG")
# The gate (rev B): no chip's supply pin more than LIMIT_OHM of copper from its rail's source, and no more than
# LIMIT_V lost at the rail's whole current. (The first routed board had the transmit synthesizer 0.52 ohm and up to
# 89 mV from its regulator, 60 mm away, and nothing said so: the figure was printed and no limit was set.)
LIMIT_OHM = 0.25
LIMIT_V = 0.040
# a pin that is rightly over, with the reason: "RAIL REF" -> why
# Rev C's tongue: thirteen logic chips, an RF switch and a slow converter draw 0.35 mA in all from 3V3_D (the model's typical currents): 0.2 mV over
# 0.56 ohm. What draws there has rails of its own (3V3_ST, 3V3_DRV, 3V3_TONE). U1501 translates a bus and draws microamperes from VADJ.
BY_DESIGN = dict({"3V3_D U%d" % k: "logic at the end of the tongue: 0.35 mA in all, 0.2 mV" for k in
                  (1203, 1204, 1615, 1630, 1631, 1681, 1682, 1684, 1690, 1691, 1692, 1693, 1721)}, **{"VADJ U1501": "a bus translator's reference: microamperes"})
SKIP = {"GND"}


# the current a track or via carries for a DT rise: IPC-2221's outer-layer curve I = 0.048 DT^0.44 A^0.725 (A in
# square mils), used for the inner layers too (IPC-2152 found inner tracks no hotter than outer ones of the same
# section; IPC-2221's inner curve, half this, came from tracks in still air). A via: its barrel, PLATE thick.
DT = 12.0                          # rev C's 1.31 A at 12 V warms a 0.25 mm via 11.4 C by this formula (11.0 and 1.25 A until every load was counted, 2026-12-31). tools/neck_check.py allows 20 on a way's whole length
PLATE = 18e-6
NECK_MM = 0.5                       # tracks shorter than this, between pads and vias, are judged by their ends' copper


def capacity(what):
    if what[0] == "via":
        a = math.pi * what[1] * 1e-3 * PLATE
    else:
        a = what[1] * 1e-3 * T.get(what[2], 35e-6)
    return 0.048 * DT ** 0.44 * (a / (25.4e-6) ** 2) ** 0.725


def need_width(what, amps):
    """The track width that carries `amps` at DT on the track's layer."""
    a = (amps / (0.048 * DT ** 0.44)) ** (1 / 0.725) * (25.4e-6) ** 2
    return a / T.get(what[2], 35e-6) * 1e3


def desc(what):
    return ("via %.2f" % what[1]) if what[0] == "via" else ("%.2f mm on %s" % (what[1], what[2]))


def model_loads():
    """{net: {ref: mA}}: the typical current each part draws from each supply net's copper, from the circuit model:
    its own supply pins, a regulator's input (what the rail it makes takes from its parent, through its
    efficiency), and a bead's or series resistor's (all of the node behind it)."""
    sys.path.insert(0, os.path.join(ROOT, "gen"))
    import build_model
    c = build_model.build()
    tree = c.tree(build_model.PENDING_LOADS)     # (the loads the part definitions do not give count upstream too)
    made = {(g["ref"], g["pin"]) for g in c.regs.values()} | c.also_made
    out = collections.defaultdict(lambda: collections.defaultdict(float))
    for inst in c.parts.values():
        if inst.dnp:
            continue
        for sname, ma in inst.type.current.items():
            if (inst.ref, sname) in made or not ma:
                continue
            out[inst.net[inst.type.by_name[sname][0].num]][inst.ref] += ma

    def root(n):
        while n in c.derived:
            n = c.derived[n][0]
        return n
    for rail, t in tree.items():
        for child, i in t["feeds"]:
            g = c.regs[child]
            inst = c.parts.get(g["ref"])
            if inst is None:
                continue
            ins = [n for n in inst.net.values() if n and n not in (child, "GND") and root(n) == rail]
            if ins:
                out[ins[0]][g["ref"]] += i

    def depth(n):
        k = 0
        while n in c.derived:
            n, k = c.derived[n][0], k + 1
        return k
    for node in sorted(c.derived, key=depth, reverse=True):
        parent = c.derived[node][0]
        via = [r for r, inst in c.parts.items() if not inst.dnp and len(inst.net) == 2
               and set(inst.net.values()) == {node, parent}]
        if via:
            out[parent][via[0]] += sum(out[node].values())
            model_loads.source[node] = via[0]
    for net, g in c.regs.items():
        model_loads.source[net] = g["ref"]
    return out


model_loads.source = {}                          # {net: the part that feeds it}, filled by model_loads()


def dijkstra(adj, sources):
    dist = {s: 0.0 for s in sources}
    prev = {}
    pq = [(0.0, s) for s in sources]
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
    return dist, prev


def key(L, x, y):
    return (L, round(x, 2), round(y, 2))


def main():
    if "--loads" in sys.argv:                    # for tools/neck_check.py: {net: [the part that feeds it, {part: mA}]}
        loads = model_loads()
        with open(os.path.join(ROOT, "build", "net_loads.json"), "w") as f:
            json.dump({n: [model_loads.source.get(n), dict(d)] for n, d in loads.items()}, f, indent=1)
        return 0
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    pcb = args[0] if args else os.path.join(ROOT, "hardware", "CostasLink-FMC.kicad_pcb")
    want_path = sys.argv[sys.argv.index("--path") + 1] if "--path" in sys.argv else None
    B = G.load(pcb)
    bi = json.load(open(os.path.join(ROOT, "build", "board_input.json")))
    parts, rails = bi["parts"], [r for r in bi["supplies"] if r not in SKIP]
    supplies = set(bi["supplies"])
    no_source = []
    amps_at = model_loads()
    judged = []
    fills = B["fill"]
    worst_all = []
    lost_all = []                 # pins no path of copper reaches in this tool's graph: a failure, not a blank
    for net in rails:
        adj = collections.defaultdict(list)
        el = {}                                   # an edge's copper, for the current check: ("track", w, L, mm), ("via", drill)

        def link(a, b, r, what=None):
            adj[a].append((b, r))
            adj[b].append((a, r))
            if what:
                el[(a, b)] = el[(b, a)] = what
        segs = [s for s in B["seg"] if s[6] == net]
        for (x0, y0, x1, y1, w, L, n) in segs:
            ln = math.hypot(x1 - x0, y1 - y0) * 1e-3
            link(key(L, x0, y0), key(L, x1, y1), RHO * ln / (w * 1e-3 * T.get(L, 35e-6)) if ln else 0.0,
                 ("track", w, L, ln * 1e3, x0, y0, x1, y1))
        # T-junctions: an end on another segment's body, the two tracks' copper overlapping by 0.05 mm or more (as
        # tools/thin_joins.py asks of a join). (Until 2026-12-09 the end itself had to lie within the other's half width:
        # on build/capF3 a 0.2 mm 3V3_A track ended on the very edge of another, 0.1000 mm from its centre line, and
        # the float's last digit left U1220.21 "unreached" behind 0.2 mm of overlapping copper.)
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
                    if 0.02 < t < 0.98 and math.hypot(px - u0 - t * dx, py - v0 - t * dy) <= w2 / 2 + w / 2 - 0.05:
                        r = RHO * math.sqrt(ll) * 1e-3 / (w2 * 1e-3 * T.get(L2, 35e-6))
                        j = key(L2, u0 + t * dx, v0 + t * dy)
                        link(key(L2, u0, v0), j, r * t, ("track", w2, L2, math.sqrt(ll) * t, u0, v0, u1, v1))
                        link(j, key(L2, u1, v1), r * (1 - t), ("track", w2, L2, math.sqrt(ll) * (1 - t), u0, v0, u1, v1))
                        link(key(L, px, py), j, 0.0)
                    else:
                        # ... or inside the round end of one (two ends a few hundredths apart, a wide track's cap)
                        for (qx, qy) in ((u0, v0), (u1, v1)):
                            if 0.004 < math.hypot(px - qx, py - qy) <= w2 / 2 + 0.005:
                                link(key(L, px, py), key(L2, qx, qy), 0.0)
        zone_layers = {L for (L, n) in fills if n == net}

        # each island of a pour its own node (2026-12-16: one node per layer joined a rail's 15 separate pieces on
        # In4, and 3V3_D's far end read 35 mm of track short; an island is still taken as one point, a lower bound)
        def zone_piece(L, x, y):
            for i, P in enumerate(fills[(L, net)]):
                if G.inside(G.np.array([[x, y]]), [P])[0]:
                    return ("ZONE", L, i)
            return None

        # a track on a pour's layer that ends in one of its islands is joined to it (the fill flows into the track),
        # and one that crosses an island without ending in it, at the point of it nearest the island's inside
        for (x0, y0, x1, y1, w, L, n) in segs:
            if L not in zone_layers:
                continue
            hit = False
            for (ex, ey) in ((x0, y0), (x1, y1)):
                piece = zone_piece(L, ex, ey)
                if piece is not None:
                    link(key(L, ex, ey), piece, 0.0005)
                    hit = True
            ll = math.hypot(x1 - x0, y1 - y0)
            if not hit and ll > 0.4:
                for k in range(1, int(ll / 0.2)):
                    t = k * 0.2 / ll
                    piece = zone_piece(L, x0 + t * (x1 - x0), y0 + t * (y1 - y0))
                    if piece is not None:
                        r = RHO * ll * 1e-3 / (w * 1e-3 * T.get(L, 35e-6))
                        j = key(L, x0 + t * (x1 - x0), y0 + t * (y1 - y0))
                        link(key(L, x0, y0), j, r * t, ("track", w, L, ll * t, x0, y0, x1, y1))
                        link(j, key(L, x1, y1), r * (1 - t), ("track", w, L, ll * (1 - t), x0, y0, x1, y1))
                        link(j, piece, 0.0005)
                        break
        vias = [(v[0], v[1]) for v in B["via"] if v[4] == net]
        drill = {(v[0], v[1]): v[3] for v in B["via"] if v[4] == net}
        ends = collections.defaultdict(list)
        for (x0, y0, x1, y1, w, L, n) in segs:
            ends[L] += [(x0, y0, w), (x1, y1, w)]
        for (vx, vy) in vias:
            for i in range(len(LAYERS) - 1):
                link(key(LAYERS[i], vx, vy), key(LAYERS[i + 1], vx, vy), 0.001, ("via", drill[(vx, vy)]))
            for L in zone_layers:
                piece = zone_piece(L, vx, vy)
                if piece is not None:
                    link(key(L, vx, vy), piece, 0.0005)
            for L in LAYERS:                       # a track ending on the via's annulus is joined to it
                for (ex, ey, w) in ends.get(L, []):
                    if 0 < math.hypot(ex - vx, ey - vy) <= 0.225 + w / 2:
                        link(key(L, ex, ey), key(L, vx, vy), 0.0002)
            # ... and a track that passes over the via's land between its own ends (2026-11-27: the transmit
            # synthesizer was "unreached" on a board whose every net KiCad and tools/thin_joins.py found whole: its
            # supply runs along a row of capacitors' vias on the back and ends at none of them)
            for (u0, v0, u1, v1, w2, L2, n2) in segs:
                dx, dy = u1 - u0, v1 - v0
                ll = dx * dx + dy * dy
                if ll < 1e-9:
                    continue
                t = ((vx - u0) * dx + (vy - v0) * dy) / ll
                if 0.0 < t < 1.0 and math.hypot(vx - u0 - t * dx, vy - v0 - t * dy) <= 0.225 + w2 / 2 - 0.05:
                    r = RHO * math.sqrt(ll) * 1e-3 / (w2 * 1e-3 * T.get(L2, 35e-6))
                    j = key(L2, u0 + t * dx, v0 + t * dy)
                    link(key(L2, u0, v0), j, r * t, ("track", w2, L2, math.sqrt(ll) * t, u0, v0, u1, v1))
                    link(j, key(L2, u1, v1), r * (1 - t), ("track", w2, L2, math.sqrt(ll) * (1 - t), u0, v0, u1, v1))
                    link(j, key(L2, vx, vy), 0.0002)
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
                # a via standing in the pad, or touching it, with no track between them on the pad's face (2026-11-27:
                # the ADC's VADJ pin was "unreached": its rail came up a via in a capacitor's pad. The same gap as
                # tools/fastpath_lengths.py had that morning.)
                for (vx, vy) in vias:
                    if abs(vx - p["x"]) > 3.0 or abs(vy - p["y"]) > 3.0:
                        continue
                    pts = [[vx, vy]] + [[vx + 0.22 * math.cos(a_ * math.pi / 6), vy + 0.22 * math.sin(a_ * math.pi / 6)]
                                        for a_ in range(12)]
                    if G.inside(G.np.array(pts), [P]).any():
                        link(pn, key(L, vx, vy), 0.0002)
                piece = zone_piece(L, p["x"], p["y"]) if L in zone_layers else None
                if piece is not None:
                    link(pn, piece, 0.0005)
            # a track that runs through the pad without ending in it: the point of it nearest the pad's centre
            for L in lays:
                pn = key(L, p["x"], p["y"])
                for (u0, v0, u1, v1, w2, L2, n2) in segs:
                    if L2 != L:
                        continue
                    dx, dy = u1 - u0, v1 - v0
                    ll = dx * dx + dy * dy
                    if ll < 1e-9:
                        continue
                    t = max(0.0, min(1.0, ((p["x"] - u0) * dx + (p["y"] - v0) * dy) / ll))
                    qx, qy = u0 + t * dx, v0 + t * dy
                    if abs(qx - p["x"]) < 3.0 and abs(qy - p["y"]) < 3.0 and G.inside(G.np.array([[qx, qy]]), [P])[0]:
                        r = RHO * math.sqrt(ll) * 1e-3 / (w2 * 1e-3 * T.get(L2, 35e-6))
                        j = key(L2, qx, qy)
                        link(key(L2, u0, v0), j, r * t, ("track", w2, L2, math.sqrt(ll) * t, u0, v0, u1, v1))
                        link(j, key(L2, u1, v1), r * (1 - t), ("track", w2, L2, math.sqrt(ll) * (1 - t), u0, v0, u1, v1))
                        link(pn, j, 0.0002)
            # a pin drawn as several pads (a regulator's output, its tab) is one pin
            if (p["ref"], p["num"]) in pad_nodes:
                link(pad_nodes[(p["ref"], p["num"])], node, 0.0)
            pad_nodes[(p["ref"], p["num"])] = node
        # the sources
        src = []
        for (ref, num), nd in pad_nodes.items():
            d = parts.get(ref, {})
            name = (d.get("names") or {}).get(num, "")
            if (d.get("npins", 0) > 2 and name.upper() in OUT_PINS) or ref.startswith(("FB", "J101", "J350")) or \
                    (ref.startswith("L") and d.get("pkg") not in ("0402", "0603")):
                src.append(nd)
            # a rail fed through a two-pin part from another rail (the jack's diode, a bias resistor from a rail,
            # a gain block's RF choke from its bias node): its pad on this net is where the current comes in
            elif d.get("npins", 0) == 2 and d.get("prefix") in ("D", "R", "L") and \
                    any(n2 in supplies and n2 not in (net, "GND") for k2, n2 in (d.get("pins") or {}).items() if k2 != num):
                src.append(nd)
        if not src:
            # (until rev B this printed and went on: JACK_IN and the PA's bias nets were never measured, the audit
            # of 2026-12-01 found)
            print("%-12s no source found among %d pads: FAIL" % (net, len(pad_nodes)))
            no_source.append(net)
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
        lost_all.extend("%s %s" % (net, u) for u in unreached)
        # rev A's REVB R1 (the 5 V current through one 0.25 mm via and necks): each part's current carried from its
        # farthest pin on this net back to the source along the same paths, summed where paths share copper, and
        # every track and via judged at the sum
        # (a rail with two sources, the 12 V bus from the FMC's eFuse or the jack's: each source alone carrying all of
        # it, as when the other is absent, as well as both together)
        flow = collections.defaultdict(float)
        for group in [src] + ([[s_] for s_ in src] if 1 < len(src) <= 6 else []):
            d1, p1 = dijkstra(adj, group)
            f1 = collections.defaultdict(float)
            for ref, ma in (amps_at.get(net) or {}).items():
                pads = [nd for (r2, n2), nd in pad_nodes.items() if r2 == ref and nd in d1 and nd not in group]
                if not pads:
                    continue
                u = max(pads, key=lambda nd: d1[nd])
                while u in p1:
                    v = p1[u]
                    if (u, v) in el and u != v:
                        f1[frozenset((u, v))] += ma / 1000.0
                    u = v
            for e_, a_ in f1.items():
                flow[e_] = max(flow[e_], a_)
        for edge, amp in flow.items():
            what = el[tuple(edge)]
            cap = capacity(what)
            if what[0] == "track" and what[3] < NECK_MM:
                continue
            judged.append((amp / cap, amp, cap, net, what))
        if unreached and os.environ.get("RAIL_DEBUG"):
            # the island each unreached chip's worst pin is on, and the reached node nearest to it: where the gap is
            for u in unreached:
                ref, num = u.split(".")
                start = pad_nodes[(ref, num)]
                seen, todo = {start}, [start]
                while todo:
                    x = todo.pop()
                    for v, _ in adj[x]:
                        if v not in seen:
                            seen.add(v)
                            todo.append(v)
                isl = [k for k in seen if isinstance(k, tuple) and len(k) == 3 and isinstance(k[1], float)]
                best = None
                for k in isl:
                    for q in dist:
                        if isinstance(q, tuple) and len(q) == 3 and isinstance(q[1], float) and q[0] == k[0]:
                            dd = math.hypot(q[1] - k[1], q[2] - k[2])
                            if best is None or dd < best[0]:
                                best = (dd, k, q)
                print("   DEBUG %s %s: an island of %d nodes, x %.1f..%.1f y %.1f..%.1f; nearest reached copper on its "
                      "layers: %s" % (net, u, len(seen), min(k[1] for k in isl), max(k[1] for k in isl),
                                      min(k[2] for k in isl), max(k[2] for k in isl),
                                      ("%.2f mm, between %s and %s" % best) if best else "none"))
        if want_path == net:
            for (ref, num), nd in pad_nodes.items():
                if (dist.get(nd, 0), ref, num) and nd in prev:
                    u, steps = nd, []
                    while u in prev:
                        steps.append(u)
                        u = prev[u]
                    print("   %s.%s: %.1f mOhm over %d nodes" % (ref, num, dist[nd] * 1e3, len(steps)))
                    if os.environ.get("RAIL_DROP_STEPS") == "%s.%s" % (ref, num):
                        for a_ in reversed(steps):                      # the source end first
                            print("      %7.1f mOhm  %s" % (dist[a_] * 1e3, a_))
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
    over = []
    for w, n, r, p in worst_all:
        why = []
        if w > LIMIT_OHM:
            why.append("%.0f mOhm, over %.0f" % (w * 1e3, LIMIT_OHM * 1e3))
        if n in amps and w * amps[n] > LIMIT_V:
            why.append("%.0f mV at the rail's %.0f mA, over %.0f mV" % (w * amps[n] * 1e3, amps[n] * 1e3, LIMIT_V * 1e3))
        if why:
            tag = "%s %s" % (n, r)
            if tag in BY_DESIGN:
                print("   %s.%s: %s: by design, %s" % (tag, p, "; ".join(why), BY_DESIGN[tag]))
            else:
                over.append("%s.%s %s" % (tag, p, "; ".join(why)))
    judged.sort(key=lambda t: -t[0])
    print("current: %d tracks and vias judged at the summed currents of the parts beyond them; the most loaded: %s" % (
        len(judged), ", ".join("%s %s %.0f mA of %.0f" % (n, desc(w), a * 1e3, c * 1e3) for f, a, c, n, w in judged[:6])))
    hot = []
    for f, a, c, n, w in judged:
        if f > 1.0:
            over.append("%s %s carries %.0f mA, over the %.0f mA that heats it %d C (IPC-2221)" % (n, desc(w), a * 1e3, c * 1e3, DT))
            hot.append(dict(net=n, kind=w[0], amps=a, need=need_width(w, a) if w[0] == "track" else None,
                            layer=w[2] if w[0] == "track" else None, ends=list(w[4:8]) if w[0] == "track" else None))
    if "--json" in sys.argv:
        json.dump(hot, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)
    for o in over:
        print("OVER  " + o)
    print("rail_drop: %d chips' worst supply pins judged against %.0f mOhm and %.0f mV, %d over"
          % (len(worst_all), LIMIT_OHM * 1e3, LIMIT_V * 1e3, len(over)))
    if no_source:
        print("rail_drop: %d rails with no source this tool recognises, so not measured: %s" % (len(no_source), " ".join(no_source)))
        return 1
    if lost_all:
        print("rail_drop: %d pins with no path of copper from their rail's source in this tool's graph (DRC says "
              "whether they are joined; this tool then has no figure for them): %s" % (len(lost_all), "; ".join(lost_all)))
        return 1
    return 1 if over else 0


if __name__ == "__main__":
    sys.exit(main())
