#!/usr/bin/env python3
"""Is every differential pair laid as a pair? (Jason, Prompt 41: "true matched-length impedance matched differential
pairs"; DESIGN_NOTES.md 18.)

    python3 tools/pair_check.py [board.kicad_pcb]      default hardware/CostasLink-FMC.kicad_pcb; exit 1 if a pair fails

For each pair (the model's own list in build/board_input.json, and the demodulator's I and Q), from the board's
tracks and vias:

  - each leg is its copper from the connector's pad to the chip's pin: a branch off that path to another part (D+2:
    each input comparator's hysteresis resistor, from OUT+ to IN+, 1 mm off the N leg) is not the line, and is
    reported as a stub (over STUB_MAX_MM fails). Until 2026-12-16 every track of the net was the leg, and the
    hysteresis resistors' stubs failed all seven input pairs as "not on the same layers";
  - both legs on the same layers, the same length on each (within 0.3 mm a layer), with the same number of vias;
  - the legs' lengths within 0.10 mm of each other (the gate), and what that is in picoseconds;
  - how much of the pair runs coupled: the part of each leg that has its partner beside it on its own layer at
    the gap its width goes with (0.15 mm tracks 0.15 mm apart on an outer layer, 0.12 mm tracks 0.20 mm apart
    inside, 0.10 mm tracks 0.10 mm apart in a neck: sim/pair_xsec.py's geometries, each about 100 ohm between the
    legs). The rest is the two ends: a pin's breakout, a via pair's flare, the last millimetre to two pads. 60 % or
    more is the gate (a 10 mm pair with 2 mm of ends at each end);
  - the delay, at 5.94 ps/mm on an outer layer and 7.07 ps/mm inside.

  - what stands beside the pair (rev B): the nearest copper of any other net on the pair's own layers, and how
    much of the pair has such copper nearer than NEAR_MM (the transmit bus's pairs are 0.30 mm apart by design,
    1.8 % of crosstalk; nearer is not designed). More than NEAR_MAX_MM
    of it fails: a pair is a pair only while its two legs see the same neighbours, and a track run along one
    leg for centimetres is a third conductor in it;
  - the nearest ground via to each of the pair's own vias (where the pair changes layer its common-mode return
    changes plane, and the planes are joined only where there is a ground via): reported, over GNDVIA_MM fails.

The fast ADC's two inputs are not in the model's list (the two legs of each leave their amplifier on opposite sides
of it and are a pair only from where they meet: gen/fastpath.py adc()). They are judged on their inside layer alone:
the same length there within 0.10 mm, and 90 % or more of it coupled.

Then, group by group, the spread of the pairs' delays; and the two LOs' legs (synthesizer pin, series capacitor, mixer
pin: not coupled lines, but the two legs' copper within 0.10 mm). Writes <board's directory>/checks/pairs.json for the shipped
board.
"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
import board_info as BI                                                 # noqa: E402

PS = {"F.Cu": 5.94, "B.Cu": 5.94}
PS_IN = 7.07
GAP_FOR = {0.15: 0.15, 0.12: 0.20, 0.10: 0.10}
LIMIT_MM = 0.10
# Rev C's station clock: pairs of 1 to 25 mm between chips on one board, that no connector and no input sees, some with several receivers. What
# counts is the skew at each receiver's two pins, from the driver (or its coupling capacitors): the length of each leg's own path, and 11 ps for
# each change of layer (1.6 mm of hole at 7 ps/mm, the most it can be). The clock's crossing moves by half the skew, the same at every edge.
# Allowed: 30 ps, a fifth of the fastest edge there (150 ps: MC100EP52, LMK1D1204). Over 8 mm the legs run together for 40 % at least, but for
# ECK, whose three receivers stand within 13 mm.
STATION = {"SI", "STX", "GBT", "STF", "STT", "ECK", "DIV", "CLKQ", "PPSQ", "TON"}
STATION_PS, STATION_VIA_PS, STATION_LONG, STATION_COUPLED = 30.0, 11.0, 8.0, 0.40
STATION_FROM = {"SI": "Y1510", "STX": "U1520", "GBT": "U1520", "STF": "U1520", "STT": "U1520", "DIV": "U1530", "CLKQ": "U1540", "PPSQ": "U1550",
                "ECK": ("C1526", "C1527"), "TON": ("C1670", "C1671")}
# The two LOs: each leg is the synthesizer's pin, its pull-up's pad, a series capacitor and the mixer's pin. Not coupled
# lines (the capacitors stand 1.14 mm apart): what is asked is that the two legs' copper is the same length.
LO_LEGS = [("LO_TX", ("RFA_N_TX", "LO_TX_P"), ("RFA_P_TX", "LO_TX_N")), ("LO_RX", ("RFA_N_RX", "LO_RX_P"), ("RFA_P_RX", "LO_RX_N"))]
LO_HZ = 5.8e9
COUPLED_MIN = 0.60
# The transmit bus's own pairs run 0.30 mm apart: 1.8 % of a pair's swing on its neighbour's near end and under
# 0.5 % at the far end of 49 mm with a 100 ps edge (sim/pair_xsec.py crosstalk("F", 0.15, 0.15, 0.30)). Nearer than
# that for more than a few millimetres is not designed.
NEAR_MM = 0.25
NEAR_MAX_MM = 5.0
GNDVIA_MM = 2.5
STUB_MAX_MM = 2.0                    # a branch off a leg (a hysteresis resistor's): 12 ps there and back, under a
                                     # tenth of the comparators' 225 ps edge
# fast nets whose vias stand rightly a little further from ground than GNDVIA_MM, each with its reason (never past 3 mm)
RETURN_BY_DESIGN = {"TXI_JN": "the transmit I axis's joined node at the modulator: its two vias' nearest ground via is "
                              "2.5 and 2.8 mm away, the modulator's pocket having no room within 2.4 mm (the generator "
                              "looks that far); at the modulator's 750 MHz the extra return is under a twentieth of a "
                              "wavelength (rev B, build/routeB5)"}
RETURN_MM = 1.5                      # every RF net's via: a ground via this near (rev B; a tenth of a wavelength at
                                     # 5.8 GHz in the board is about 2.6 mm); a fast net's: GNDVIA_MM, as the pairs'
                                     # (its edges are 0.3 to 4 ns, a wavelength of centimetres)
ADC_INPUTS = [("ADC_A", "ADC_AP", "ADC_AN"), ("ADC_B", "ADC_BP", "ADC_BN")]
ADC_COUPLED_MIN = 0.90
ADC_LEGS_MM = 1.0              # an ADC input's legs: 1 mm is 6 ps, nothing at 80 MS/s; the pair is for equal neighbours
                               # (gen/fastpath.py adc()), and its ends are where the router joins each leg from its own
                               # side (build/routeB5: 0.35 mm, against the latency pairs' 0.10)
GROUPS = [("the transmit pairs, connector to resistor array", r"^TX[IQ]\d$"),
          ("the window comparators' pairs", r"^[IQ]W\d$"),
          ("the sign comparator's pair", r"^SGN_I$"),
          ("the inputs' pairs", r"^IN\d$"),
          ("REF IN's pair, its comparator to its receiver", r"^REFIN$"),
          ("the demodulator's I and Q", r"^DEM_[IQ]$"),
          ("the reference clock to the carrier", r"^REF_CLK$")]


def d_pt_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _cross(a, b, c, d):
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < -1e-12 and o(c, d, a) * o(c, d, b) < -1e-12


def board_pads(s):
    """{net: [(ref, num, x, y, reach, layers)]} from the board's text: each pad's centre in the board's frame and the
    half of its larger side (a track's end within that of the centre is on the pad)"""
    out = {}
    for blk in s.split("\n\t(footprint ")[1:]:
        m = re.search(r'\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)', blk)
        X, Y, rot = float(m.group(1)), float(m.group(2)), float(m.group(3) or 0)
        ref = re.search(r'\(property "Reference" "([^"]+)"', blk).group(1)
        c, sn = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        for pb in blk.split("(pad ")[1:]:
            mm = re.match(r'"([^"]*)"[\s\S]*?\(at ([-\d.]+) ([-\d.]+)[^)]*\)\s+\(size ([\d.]+) ([\d.]+)\)\s+(?:\(drill [^)]*\)\s+)?'
                          r'\(layers ([^)]*)\)', pb)
            nm = re.search(r'\(net "([^"]*)"\)', pb)
            if not mm or not nm:
                continue
            px_, py_ = float(mm.group(2)), float(mm.group(3))
            x, y = X + px_ * c + py_ * sn, Y - px_ * sn + py_ * c
            lays = re.findall(r'"([^"]+)"', mm.group(6))
            if any(l.startswith("*.Cu") for l in lays):
                lays = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu", "In6.Cu", "B.Cu"]
            out.setdefault(nm.group(1), []).append((ref, mm.group(1), x, y, max(float(mm.group(4)), float(mm.group(5))) / 2,
                                                    [l for l in lays if l.endswith(".Cu")]))
    return out


def leg_path(segs_, vias_, pads_, a_ref, b_pred):
    got = leg_walk(segs_, vias_, pads_, a_ref, b_pred)
    return got and got[:2]


def leg_walk(segs_, vias_, pads_, a_ref, b_pred):
    """The segments on the leg's path from the pad of part a_ref to the first pad b_pred accepts, and the rest (the
    branches), and how many times the path changes layer: (path, rest, changes); leg_path gives the first two. None when the copper does not join them. Segments are split where another's end meets
    them part way; a via joins every layer at its centre; a pad joins the track ends on it."""
    sg = [list(t) for t in segs_]
    for _ in range(3):
        cut = False
        for i in range(len(sg)):
            for e in (sg[i][1], sg[i][2]):
                for j in range(len(sg)):
                    if j == i or sg[j][0] != sg[i][0]:
                        continue
                    a, b = sg[j][1], sg[j][2]
                    vx, vy = b[0] - a[0], b[1] - a[1]
                    L2 = vx * vx + vy * vy
                    if L2 < 1e-6:
                        continue
                    u = ((e[0] - a[0]) * vx + (e[1] - a[1]) * vy) / L2
                    if 0.02 < u < 0.98 and d_pt_seg(e, a, b) < sg[j][3] / 2:
                        q = (a[0] + u * vx, a[1] + u * vy)
                        sg.append([sg[j][0], q, b, sg[j][3]])
                        sg[j][2] = q
                        cut = True
        if not cut:
            break
    adj = {}

    def key(lay, p):
        return (lay, round(p[0], 3), round(p[1], 3))

    def link(u, v, w, k):
        adj.setdefault(u, []).append((v, w, k))
        adj.setdefault(v, []).append((u, w, k))
    ends = []
    for k, (lay, a, b, w) in enumerate(sg):
        link(key(lay, a), key(lay, b), math.hypot(b[0] - a[0], b[1] - a[1]), k)
        ends += [(lay, a), (lay, b)]
    for (vx_, vy_) in vias_:
        for lay, e in ends:
            if math.hypot(e[0] - vx_, e[1] - vy_) < 0.23:
                link(("V", vx_, vy_), key(lay, e), 0.0, -1)
    src, dst = None, set()
    for ref, num, x, y, r, lays in pads_:
        node = ("P", ref, num)
        if ref == a_ref:
            src = node
        elif b_pred(ref):
            dst.add(node)
        # the track ends on the pad: those at its centre if any (a track into a pad usually ends there, and an end at
        # the pad's edge is then that track's start, part of the line), else any within it
        on_pad = [(lay, e) for lay, e in ends if lay in lays and math.hypot(e[0] - x, e[1] - y) <= r + 0.01]
        mid = [(lay, e) for lay, e in on_pad if math.hypot(e[0] - x, e[1] - y) <= 0.05]
        for lay, e in (mid or on_pad):
            link(node, key(lay, e), 0.0, -1)
        for (vx_, vy_) in vias_:
            if math.hypot(vx_ - x, vy_ - y) <= r:
                link(node, ("V", vx_, vy_), 0.0, -1)
    if src is None or not dst:
        return None
    import heapq
    dist, came, q = {src: 0.0}, {}, [(0.0, 0, src)]
    cnt, hit = 1, None
    while q:
        d, _, u = heapq.heappop(q)
        if d > dist.get(u, 1e18):
            continue
        if u in dst:
            hit = u
            break
        for v, w, k in adj.get(u, ()):
            if d + w < dist.get(v, 1e18):
                dist[v], came[v] = d + w, (u, k)
                heapq.heappush(q, (d + w, cnt, v))
                cnt += 1
    if hit is None:
        return None
    on, lays = set(), []
    u = hit
    while u in came:
        u, k = came[u]
        if k >= 0:
            on.add(k)
            if not lays or lays[-1] != sg[k][0]:
                lays.append(sg[k][0])
    path = [tuple(sg[k]) for k in sorted(on)]
    rest = [tuple(t) for k, t in enumerate(sg) if k not in on]
    return path, rest, len(lays) - 1


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    pcb = os.path.abspath(args[0]) if args else BI.PCB
    s = open(pcb).read()
    segs = {}
    for x1, y1, x2, y2, w, lay, net in re.findall(
            r'\(segment\s+\(start ([-\d.]+) ([-\d.]+)\)\s+\(end ([-\d.]+) ([-\d.]+)\)\s+\(width ([\d.]+)\)\s+(?:\(locked yes\)\s+)?\(layer "([^"]+)"\)\s+\(net "([^"]*)"\)', s):
        segs.setdefault(net, []).append((lay, (float(x1), float(y1)), (float(x2), float(y2)), float(w)))
    vias, via_at = {}, {}
    for m in re.finditer(r'\(via\s+\(at ([-\d.]+) ([-\d.]+)\)(?:(?!\(via)[\s\S])*?\(net "([^"]*)"\)', s):
        vias[m.group(3)] = vias.get(m.group(3), 0) + 1
        via_at.setdefault(m.group(3), []).append((float(m.group(1)), float(m.group(2))))
    # every track by layer in 1 mm cells, to find what stands beside a pair
    cells = {}
    for net, ss in segs.items():
        for lay, a, b, w in ss:
            for cx in range(int(math.floor(min(a[0], b[0]) - 1)), int(math.floor(max(a[0], b[0]) + 1)) + 1):
                for cy in range(int(math.floor(min(a[1], b[1]) - 1)), int(math.floor(max(a[1], b[1]) + 1)) + 1):
                    cells.setdefault((lay, cx, cy), []).append((net, a, b, w))
    vcells = {}
    for net, vv in via_at.items():
        for (x, y) in vv:
            vcells.setdefault((int(math.floor(x)), int(math.floor(y))), []).append((net, x, y))
    # a plated ground pin (a jack's leg, a post's hole) joins every plane as a via does
    gnd_vias = via_at.get("GND", []) + [(q[2], q[3]) for q in board_pads(s).get("GND", []) if len(q[5]) == 8]

    def beside(mine, own, clock=False):
        """(nearest other copper mm, net, x, y, mm of these tracks with other copper nearer than NEAR_MM)"""
        best, near = (9.0, "", 0.0, 0.0), 0.0
        for lay, a, b, w in mine:
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            n = max(1, int(L / 0.1))
            for i in range(n):
                t = (i + 0.5) / n
                p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                d = 9.0
                who = ""
                for net2, a2, b2, w2 in cells.get((lay, int(math.floor(p[0])), int(math.floor(p[1]))), ()):
                    if net2 in own:
                        continue
                    g = d_pt_seg(p, a2, b2) - w / 2 - w2 / 2
                    if g < d:
                        d, who = g, net2
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        for net2, x, y in vcells.get((int(math.floor(p[0])) + dx, int(math.floor(p[1])) + dy), ()):
                            if net2 in own or (clock and net2 == "GND"):    # a ground via carries no signal, and is 3 ps long beside edges of 150
                                continue
                            g = math.hypot(p[0] - x, p[1] - y) - w / 2 - 0.225
                            if g < d:
                                d, who = g, net2
                if d < best[0]:
                    best = (d, who, p[0], p[1])
                if d < NEAR_MM:
                    near += L / n
        return best + (near,)

    def gnd_via_far(nets):
        """the farthest that one of these nets' vias is from its nearest ground via (0 if they have no via)"""
        far = 0.0
        for n in nets:
            for (x, y) in via_at.get(n, []):
                far = max(far, min([math.hypot(x - gx, y - gy) for gx, gy in gnd_vias] or [99.0]))
        return far
    model = json.load(open(os.path.join(ROOT, "build", "board_input.json")))
    pairs = [(n, p, q) for n, p, q in model["pairs"]] + [("DEM_I", "DEM_IHI", "DEM_ILO"), ("DEM_Q", "DEM_QHI", "DEM_QLO")]
    rows, bad = [], []
    pads_by_net = board_pads(s)
    for name, pn, nn in pairs:
        sp, sn = segs.get(pn, []), segs.get(nn, [])
        if not sp or not sn:
            bad.append("%s: a leg has no copper" % name)
            continue
        # a leg from the connector: its path to the chip's pin, any branch off it set aside as a stub
        stubs = {}
        for leg, net_ in (("P", pn), ("N", nn)):
            pads_ = pads_by_net.get(net_, [])
            if len(pads_) < 3 or not any(r == "J101" for r, *_ in pads_):
                continue
            got = leg_path(segs[net_], via_at.get(net_, []), pads_, "J101", lambda r: r.startswith("U"))
            if got is None:
                continue
            path, rest = got
            stubs[leg] = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for _, a, b, _ in rest)
            if leg == "P":
                sp = path
            else:
                sn = path
        info = {}
        for leg, mine, other in (("P", sp, sn), ("N", sn, sp)):
            by, coupled, total = {}, 0.0, 0.0
            for lay, a, b, w in mine:
                L = math.hypot(b[0] - a[0], b[1] - a[1])
                by[lay] = by.get(lay, 0.0) + L
                total += L
                want = GAP_FOR.get(round(w, 2))
                if want is None or L == 0:
                    continue
                oth = [(a2, b2, w2) for lay2, a2, b2, w2 in other if lay2 == lay]
                n = max(1, int(L / 0.1))
                for i in range(n):
                    t = (i + 0.5) / n
                    p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                    gap = min([d_pt_seg(p, a2, b2) - w / 2 - w2 / 2 for a2, b2, w2 in oth] or [9.0])
                    if abs(gap - want) <= 0.03:
                        coupled += L / n
            ps = sum(v * PS.get(k, PS_IN) for k, v in by.items())
            info[leg] = dict(by=by, mm=total, coupled=coupled, ps=ps, vias=vias.get(pn if leg == "P" else nn, 0))
        P, N = info["P"], info["N"]
        # do the legs cross? (two tracks of two nets through each other on one layer is a short, and DRC says so;
        # said here too, because a pair whose legs change sides and change back measures as a pair everywhere else:
        # 2026-11-27, the thirteen comparator pairs as first laid)
        crossings = 0
        for lay, a, b, w in sp:
            for lay2, a2, b2, w2 in sn:
                if lay2 == lay and _cross(a, b, a2, b2):
                    crossings += 1
        d = abs(P["mm"] - N["mm"])
        frac = (P["coupled"] + N["coupled"]) / (P["mm"] + N["mm"])
        layers_same = set(P["by"]) == set(N["by"]) and all(abs(P["by"][k] - N["by"][k]) <= 0.3 for k in P["by"])
        why = []
        if crossings:
            why.append("the legs cross each other %d times" % crossings)
        own = name in STATION
        if not layers_same and not own:
            why.append("the legs are not on the same layers")
        if own:
            longest, src = 0.0, STATION_FROM[name]
            src = src if isinstance(src, tuple) else (src, src)
            legs = [[q[:4] + (q[4] * (1.3 if q[0] == "Y1510" else 1.0), q[5]) for q in map(tuple, pads_by_net.get(n_, []))] for n_ in (pn, nn)]   # an oblong pad's corner
            ends = [{r for r, *_ in q if r[0] in "UC"} - set(src) or {r for r, *_ in q} - set(src) for q in legs]
            for to in sorted(ends[0] & ends[1]) or [None]:              # None: each leg ends at its own capacitor
                t = []
                for n_, q, e, a_ in zip((pn, nn), legs, ends, src):
                    got = leg_walk(segs.get(n_, []), via_at.get(n_, []), q, a_, (lambda r: r == to) if to else (lambda r: r in e))
                    t.append(got and sum(math.dist(a, b) * PS.get(lay, PS_IN) for lay, a, b, _ in got[0]) + got[2] * STATION_VIA_PS)
                if None in t:
                    why.append("no path from %s to %s" % ("/".join(src), to))
                    continue
                print("   %s, %s to %s: %.0f and %.0f ps, %.0f ps apart" % (name, "/".join(sorted(set(src))), to or "/".join(sorted(ends[0] | ends[1])), t[0], t[1], abs(t[0] - t[1])))
                longest = max(longest, *t)
                if abs(t[0] - t[1]) > STATION_PS:
                    why.append("%.0f ps between the legs at %s" % (abs(t[0] - t[1]), to or "their capacitors"))
        if P["vias"] != N["vias"] and not own:
            why.append("%d and %d vias" % (P["vias"], N["vias"]))
        if d > LIMIT_MM and not own:
            why.append("%.2f mm between the legs" % d)
        if frac < (STATION_COUPLED if own and longest > STATION_LONG * PS["F.Cu"] and name != "ECK" else 0 if own else COUPLED_MIN):
            why.append("%.0f %% coupled" % (100 * frac))
        nb = beside(sp + sn, (pn, nn), own or name == "GBTCLK")
        if nb[4] / 2 > NEAR_MAX_MM:
            why.append("%.1f mm of it has another net's copper within %.2f mm (nearest %s, %.2f mm, at %.1f, %.1f)"
                       % (nb[4] / 2, NEAR_MM, nb[1], nb[0], nb[2], nb[3]))
        gv = gnd_via_far((pn, nn))
        if gv > GNDVIA_MM:
            why.append("a via of it is %.1f mm from the nearest ground via" % gv)
        for leg, mm_ in sorted(stubs.items()):
            if mm_ > STUB_MAX_MM:
                why.append("a %.1f mm branch off its %s leg" % (mm_, leg))
        if why:
            bad.append("%s: %s" % (name, "; ".join(why)))
        rows.append(dict(pair=name, mm=round((P["mm"] + N["mm"]) / 2, 2), between_legs_mm=round(d, 3),
                         between_legs_ps=round(abs(P["ps"] - N["ps"]), 2), ps=round((P["ps"] + N["ps"]) / 2, 1),
                         layers={k.replace(".Cu", ""): round(v, 1) for k, v in sorted(P["by"].items(), key=lambda t: -t[1])},
                         vias_a_leg=P["vias"], coupled_pct=round(100 * frac),
                         nearest_other_mm=round(nb[0], 3), nearest_other=nb[1], near_mm=round(nb[4] / 2, 2),
                         gnd_via_mm=round(gv, 2), stub_mm={k: round(v, 2) for k, v in stubs.items() if v > 0.005},
                         ok=not why))
    print("%-9s %8s %10s %9s %8s %5s  %s" % ("pair", "length", "leg to leg", "", "delay", "vias",
                                            "layers (mm), coupled; nearest other copper, mm of the pair with it within "
                                            "%.2f mm; its vias' farthest ground via" % NEAR_MM))
    for r in rows:
        print("%-9s %6.2f mm %7.3f mm %6.2f ps %6.0f ps %4d   %s, %d %%; %.2f mm (%s), %.1f mm; %s%s%s" % (
            r["pair"], r["mm"], r["between_legs_mm"], r["between_legs_ps"], r["ps"], r["vias_a_leg"],
            " + ".join("%s %.1f" % kv for kv in r["layers"].items()), r["coupled_pct"],
            r["nearest_other_mm"], r["nearest_other"] or "none within 1 mm", r["near_mm"],
            ("%.1f mm" % r["gnd_via_mm"]) if r["vias_a_leg"] else "no via",
            "".join("; a %.1f mm stub off %s" % (v, k) for k, v in sorted(r["stub_mm"].items())),
            "" if r["ok"] else "   NOT A PAIR"))
    # the ADC's inputs: pairs on their inside layer only
    adc_rows = []
    # the run laid by hand as a pair (gen/fastpath.py adc()): In5 between the pair's west end and its vias at the
    # converter, in the board's own frame (the outline's corner, wherever the page puts it). The router's legs from
    # each 200 ohm to that west end cannot be a pair (the legs leave their amplifier on opposite sides) and are not
    # judged here (until rev B they were, when they ran on In5 too: build/routeB5 "53 % coupled").
    import floorplan as FL
    ex = []
    for m in re.finditer(r'\(layer "Edge\.Cuts"\)', s):
        head = s[max(s.rfind("(gr_", 0, m.start()), 0):m.start()]          # the outline shape this layer tag ends
        ex += [(float(x), float(y)) for x, y in re.findall(r'\((?:start|end) ([-\d.]+) ([-\d.]+)\)', head)]
    ox = min(x for x, y in ex) if ex else 0.0
    xa, xb = FL.ADC_PAIRS["x_start"] - 0.05 + ox, FL.ADC_PAIRS["x_via"] + 0.05 + ox

    def hand_laid(t):                    # In5, inside the run's x span, at the pair's own 0.12 mm (the router's are 0.10)
        return (t[0] == "In5.Cu" and xa <= min(t[1][0], t[2][0]) and max(t[1][0], t[2][0]) <= xb
                and abs(t[3] - 0.12) < 0.005)
    for name, pn, nn in ADC_INPUTS:
        sp = [t for t in segs.get(pn, []) if hand_laid(t)]
        sn = [t for t in segs.get(nn, []) if hand_laid(t)]
        if not sp or not sn:
            continue                       # a board without them laid as pairs (before rev B) has nothing to judge
        tot, cpl = [], []
        for mine, other in ((sp, sn), (sn, sp)):
            L_all = c_all = 0.0
            for lay, a, b, w in mine:
                L = math.hypot(b[0] - a[0], b[1] - a[1])
                L_all += L
                want = GAP_FOR.get(round(w, 2))
                if want is None or L == 0:
                    continue
                n = max(1, int(L / 0.1))
                for i in range(n):
                    t = (i + 0.5) / n
                    p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                    gap = min([d_pt_seg(p, a2, b2) - w / 2 - w2 / 2 for lay2, a2, b2, w2 in other if lay2 == lay] or [9.0])
                    if abs(gap - want) <= 0.03:
                        c_all += L / n
            tot.append(L_all)
            cpl.append(c_all)
        frac = sum(cpl) / sum(tot)
        d = abs(tot[0] - tot[1])
        nb = beside(sp + sn, (pn, nn))
        ok = d <= ADC_LEGS_MM and frac >= ADC_COUPLED_MIN and nb[4] / 2 <= NEAR_MAX_MM
        adc_rows.append(dict(pair=name, inside_mm=round(sum(tot) / 2, 2), between_legs_mm=round(d, 3),
                             coupled_pct=round(100 * frac), nearest_other_mm=round(nb[0], 3), nearest_other=nb[1],
                             near_mm=round(nb[4] / 2, 2), ok=ok))
        print("%-9s inside: %.2f mm, %.3f mm between the legs, %d %% coupled; nearest other copper %.2f mm (%s), %.1f mm of "
              "the pair with it within %.2f mm%s" % (name, sum(tot) / 2, d, 100 * frac, nb[0], nb[1] or "none within 1 mm",
                                                     nb[4] / 2, NEAR_MM, "" if ok else "   NOT A PAIR"))
        if not ok:
            bad.append("%s: its inside run is not a pair (%.2f mm between the legs, %d %% coupled, %.1f mm beside other copper)"
                       % (name, d, 100 * frac, nb[4] / 2))
    groups = {}
    for title, pat in GROUPS:
        v = [r for r in rows if re.match(pat, r["pair"])]
        if v:
            lo, hi = min(r["ps"] for r in v), max(r["ps"] for r in v)
            groups[title] = dict(n=len(v), ps=[lo, hi], worst_leg_to_leg_mm=max(r["between_legs_mm"] for r in v))
            print("%s: %d pairs, %.0f to %.0f ps (%.0f ps between the first and the last); legs within %.3f mm"
                  % (title, len(v), lo, hi, hi - lo, groups[title]["worst_leg_to_leg_mm"]))
    lo_rows = []
    for name, leg_p, leg_n in LO_LEGS:
        lp = sum(math.hypot(b2[0] - a2[0], b2[1] - a2[1]) for n in leg_p for lay, a2, b2, w in segs.get(n, []))
        ln = sum(math.hypot(b2[0] - a2[0], b2[1] - a2[1]) for n in leg_n for lay, a2, b2, w in segs.get(n, []))
        d = abs(lp - ln)
        ps = d * PS["F.Cu"]
        lo_rows.append(dict(lo=name, p_mm=round(lp, 3), n_mm=round(ln, 3), between_legs_mm=round(d, 3), between_legs_ps=round(ps, 2),
                            degrees_at_5g8=round(360 * LO_HZ * ps * 1e-12, 1), ok=d <= LIMIT_MM and lp > 0 and ln > 0))
        print("%-9s its two legs, synthesizer pin to mixer pin: %.2f and %.2f mm of copper, %.3f mm between them (%.1f ps, "
              "%.1f degrees of 5.8 GHz)%s" % (name, lp, ln, d, ps, lo_rows[-1]["degrees_at_5g8"], "" if lo_rows[-1]["ok"] else "   NOT EQUAL"))
        if not lo_rows[-1]["ok"]:
            bad.append("%s: %.2f mm between its legs" % (name, d))
    # every via of every RF and fast net, pairs or not: a ground via within RETURN_MM (CLAUDE_PCB.md: a layer change
    # gets a ground via within about 1.5 mm; rev B's audit found 34 of 79 such vias without one on the first route)
    from netclass import RF_NETS, PULSE_NETS, is_fast
    far_vias = []
    n_checked = 0
    for n, pts in sorted(via_at.items()):
        if n == "GND" or not (n in RF_NETS or is_fast(n)):
            continue
        # the jacks' 50 ohm lines for pulses and references (netclass.PULSE_NETS) carry edges, not 5 to 6 GHz: a fast
        # net's distance, as they get no 5.8 GHz via fence (D+2, 2026-12-16: IN0_JACK changes layer beside the
        # 3.8 V buck's switch node, with its ground via 1.56 mm away and no place nearer)
        lim = RETURN_MM if n in RF_NETS and n not in PULSE_NETS else GNDVIA_MM
        for (x, y) in pts:
            n_checked += 1
            d = min([math.hypot(x - gx, y - gy) for gx, gy in gnd_vias] or [99.0])
            if d > lim and not (n in RETURN_BY_DESIGN and d <= 3.0):
                far_vias.append("%s at (%.2f, %.2f): %.2f mm" % (n, x, y, d))
            elif d > lim:
                print("   %s at (%.2f, %.2f): %.2f mm from ground: by design, %s" % (n, x, y, d, RETURN_BY_DESIGN[n]))
    print("return vias: %d vias of RF and fast nets, %d without a ground via within %.1f mm (RF) or %.1f mm (fast, pulse lines)%s"
          % (n_checked, len(far_vias), RETURN_MM, GNDVIA_MM, (": " + "; ".join(far_vias[:12])) if far_vias else ""))
    if far_vias:
        bad.append("%d RF or fast vias without a ground via near enough" % len(far_vias))
    for b in bad:
        print("FAIL  " + b)
    n_bad_pairs = sum(1 for r in rows if not r["ok"]) + sum(1 for b in bad if "no copper" in b)
    print("%d pairs, %d laid as pairs (one layer set, equal vias, legs within %.2f mm, %d %% or more coupled); "
          "%d LOs, %d with equal legs" % (len(pairs), len(pairs) - n_bad_pairs, LIMIT_MM, 100 * COUPLED_MIN,
                                         len(lo_rows), sum(1 for r in lo_rows if r["ok"])))
    if os.path.abspath(pcb) == os.path.abspath(BI.PCB):
        json.dump(dict(pairs=rows, groups=groups, adc_inputs=adc_rows, lo_legs=lo_rows, failures=bad), open(os.path.join(BI.CHECKS, "pairs.json"), "w"), indent=1)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
