#!/usr/bin/env python3
"""The copper: run by gen/board.py inside KiCad's Python, on the placed board.

The stack is gen/stack.py's: eight layers on JLCPCB's JLC08161H-7628 since 2026-11-26 (F.Cu, In1 ground, In2 signals,
In3 ground, In4 the supplies, In5 signals, In6 ground, B.Cu), or the six of before with COSTASLINK_LAYERS=6.
The router is DroneChirp-ECP5's (gen/router.py, gen/routing.py, vendored): a grid router at 0.1 mm with A* per
connection on the stack's routing layers, a via joining ground on every plane.

Order (CLAUDE_PCB.md section 5, "Layout order"):
  1. the 50 ohm lines on the top layer only, 0.29 mm (CPWG with a 0.25 mm gap to the pour: the same top dielectric
     as rev A's and DroneChirp's, whose solve this is);
  2. vias in every exposed pad; a via of its own at every ground pad;
  3. each signal net's short hops (pads within 5 mm), the top layer first;
  4. the rails, 0.4 mm where they fit, then 0.2;
  5. every other signal net, the shortest first;
  6. ground fills on all six layers, the inner signal layers' fills last.
"""
import json
import math
import os
import sys
import time

import pcbnew
import router as RR
import routing as RT
import floorplan as F

from netclass import RF_W, RF_GAP, RF_NETS, PULSE_NETS, REF_NETS, REF_FROM_TXBB, is_fast, is_txbb   # noqa: E402
from netclass import RF_PAIRED, RF_NARROW                                # noqa: E402
import netclass as NC                                                   # noqa: E402
SIG_W = 0.10                # 2026-11-26: 0.10 mm signal tracks, 0.10 mm apart (gen/router.py CLEAR), where the router lays them
PLAN_W = 0.15               # the planned stubs (fan-out, crowded pads, lanes) stay 0.15 mm: they start and end where the
                            # pads and vias are, off the 0.1 mm grid, and a track thinner than the grid's half diagonal
                            # (0.071 mm) can pass between cell centres and own no cell at all. The router's own tracks run
                            # cell to cell. (Found by the route-alone diagnostic of build/diagV1: 100 short nets "with no
                            # cells", each with a 0.10 mm stub that joined nothing.)
PWR_W = (0.3, 0.15)
# The nets that carry an ampere or more, and the switch nodes: their first width, then narrower where a pad will not
# take it (2026-11-26: every rail but the three buses was laid at 0.3 mm, the DC jack's 2.5 A among them)
HEAVY = {"12V_JACK": 1.2, "JACK_IN": 1.0, "12P0V": 0.8, "SW_5V5": 0.8, "SW_3V8": 0.8, "MTX_FEED": 0.5, "MRX_FEED": 0.5,
         "8V0_PA": 0.5, "12V_PA": 0.5,
         # not an ampere, but 180 mA 40 mm from its regulator to the comparators' column's far end (d2r3: 50 mV there)
         "3V3_CMP": 0.5,
         # the three buses, should a piece of one be left for the rails' stage (laid first, 0.8 mm, in copper())
         "12V_BUS": 0.8, "5V5_SW": 0.8, "3V8_SW": 0.8}


def rail_w(net):
    return (HEAVY[net], 0.5) + PWR_W if net in HEAVY else PWR_W
NEAR = 5.0
import stack as ST                                                      # noqa: E402
TOP, ANY, INNER = dict(ST.TOP), dict(ST.ANY), dict(ST.RAILS)            # layer costs by what is routed (gen/stack.py)
# The latency lines that run the board: the FPGA's sixteen transmit legs to their resistors at the modulator, and the
# demodulator's four outputs to the amplifiers. 0.20 mm on In2, about 50 ohm there (0.20 mm above In3, 0.40 mm below
# In1): the carrier's pairs are 50 ohm a leg and the FPGA's driver 40 to 50, so the transmit legs are one
# source-matched line from the FPGA to the resistors (10 % of overshoot by sim/tx_line.py; 22 % at 0.10 mm, 65 ohm),
# and the demodulator's 50 ohm outputs are matched into theirs.
import re as _re
LINE50 = _re.compile(r"^(TX[IQ]\d_[PN]|DEM_[IQ](HI|LO))$")
LINE_W = ST.LINE_W               # 0.15 mm on eight layers (a stripline, 0.2 mm to a plane on each side); 0.20 on six
ON_IN2 = dict(ST.LINES)


# COSTASLINK_SPLIT=1 (an experiment of Prompt 39): the I axis's eight legs on In2 and the Q axis's eight on In5, so
# that the two groups, which must cross on their way from the connector to their columns, cross on different layers
# and no leg changes layer for it. (In5's steps along the board cost 1.3; 0.8 makes a Q leg's run there cost what
# an I leg's costs on In2.)
SPLIT = os.environ.get("COSTASLINK_SPLIT") == "1"
# (the reference clocks were kept off In2, In4 and In5 by a layer cost from build/routeB6 to B12: it moved their
# coupling to the baseband onto the outer layers and sent REF_TX 50 mm round the back. The halo (R.halo, below) keeps
# the distance on every layer, and the stripline layers are the better place for a clock.)
ON_I = {0: 2.5, 1: 1.0, 2: 2.5, 3: 3.0, 4: 6.0}
ON_Q = {0: 2.5, 1: 3.0, 2: 2.5, 3: 0.8, 4: 6.0}


def sig_spec(net):
    """(widths to try, layer costs) for a signal net."""
    if LINE50.match(net or ""):
        if SPLIT and net.startswith("TXI"):
            return (LINE_W, SIG_W), ON_I
        if SPLIT and net.startswith("TXQ"):
            return (LINE_W, SIG_W), ON_Q
        return (LINE_W, SIG_W), ON_IN2
    return (SIG_W,), ANY


REPORT = os.path.join(os.environ.get("COSTASLINK_OUT") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build"), "route_report.txt")




def kinds(data):
    sup = set(data["supplies"])
    out = {}
    for d in data["parts"].values():
        for n in d["pins"].values():
            if not n:
                continue
            out[n] = "gnd" if n == "GND" else "rf" if n in RF_NETS else "rail" if n in sup else "sig"
    return out


def span(R, net):
    pts = [xy for g in R.groups(net) for xy in R.pad_points(g).values()]
    if not pts:
        return 0.0
    return max(p[0] for p in pts) - min(p[0] for p in pts) + max(p[1] for p in pts) - min(p[1] for p in pts)


def join_near(R, nets, reach=NEAR):
    """Every pair of a signal net's pads within `reach`, shortest first, routed before any net whole (CLAUDE_PCB.md
    section 5, Response 15 of rev A): a 2 mm hop routed late is fenced in by the long nets."""
    cands = []
    for net in nets:
        if not R.unrouted(net):
            continue
        pts = [(rp, xy) for g in R.groups(net) for rp, xy in R.pad_points(g).items()]
        for i, (a, pa) in enumerate(pts):
            for b, pb in pts[i + 1:]:
                d = math.hypot(pa[0] - pb[0], pa[1] - pb[1])
                if d <= reach:
                    cands.append((d, net, a, b))
    cands.sort()
    joined = 0
    for d, net, a, b in cands:
        groups = R.groups(net)
        ga = next((g for g in groups if a in R.pad_points(g)), None)
        gb = next((g for g in groups if b in R.pad_points(g)), None)
        if ga is None or gb is None or ga is gb:
            continue
        n0 = len(R.failed)
        if R.route_between(net, ga, gb, SIG_W, layers=(0,), allow_via=False, max_pop=40000, margin=1.0) or \
                R.route_between(net, ga, gb, SIG_W, layer_cost=TOP, max_pop=80000, margin=2.0):
            joined += 1
        R.failed = R.failed[:n0]
    return joined, len(cands)


SPEC, ORDER = {}, []                  # how each net was routed, in order: rip-up re-routes it the same way


BUDGET_MAX = 4000000   # steps: a search's last try (1.5 million until 2026-11-27; a net 85 mm long that crosses forty
                       # frozen lines needs more, and the few that get this far cost half a minute each)


def take(R, net, widths, **kw):
    if net not in SPEC:
        SPEC[net] = (widths, kw)
        ORDER.append(net)
    ok = False
    for k, w in enumerate(widths):
        n0 = len(R.failed)
        if k == len(widths) - 1:
            kw = dict(kw, max_pop=min(BUDGET_MAX, 3 * kw.get("max_pop", 400000)))
        ok = R.route_net(net, w, **kw)
        if ok:
            R.failed = [f for f in R.failed if f[0] != net]
            return True
        if k < len(widths) - 1:
            R.failed = R.failed[:n0]
    return ok


BUSES = ("12V_BUS", "5V5_SW", "3V8_SW")
# The analog rails whose loads stand far from their regulator: a trunk on the supplies' layer, laid after the fan-out
# (every pin has its via) and before the general routing, and held like planned copper. In negotiation on build/d2r5
# both 3V3_A and 5V0_A came out with nothing on In4 (d2r3: 194 and 150 mm there), 0.2 mm on In2 and In5 instead, and
# six of their pins over the 250 mOhm gate (3V3_A's U651 at 470); 3V3_CMP's 0.5 mm (HEAVY) found no room along the
# comparators' column on the top, U907 at 292 mOhm and 53 mV. Laid after routing, an In4 feeder found the layer filled
# by the other rails' pours, and its sources walled in by the buses (tools/one_net.py on the routed board).
TRUNKS = {"3V3_A": 0.5, "5V0_A": 0.5, "3V3_CMP": 0.5}
FROZEN = set()      # the latency legs, routed first on the nearly empty board and never ripped (COSTASLINK_FASTFREEZE)


def partner(net):
    """The other leg of a differential pair, by its name: X_P / X_N (the FPGA's transmit pairs, the comparators'
    LVDS), X_JP / X_JN (the drive network's joined nodes), DEM_xHI / DEM_xLO, BBxP / BBxN, x_AMPP / x_AMPN and the
    amplifiers' other pairs."""
    for a, b in (("_JP", "_JN"), ("_P", "_N")):
        if net.endswith(a):
            return net[:-len(a)] + b
        if net.endswith(b):
            return net[:-len(b)] + a
    m = _re.match(r"^(DEM_[IQ])(HI|LO)$", net)
    if m:
        return m.group(1) + ("LO" if m.group(2) == "HI" else "HI")
    m = _re.match(r"^(BB[IQ]|[IQ]_(?:AMP|OUT|IN))([PN])$", net)
    if m:
        return m.group(1) + ("N" if m.group(2) == "P" else "P")
    return None


def corridor(R, net, reach=0.5):
    """The cells within `reach` of the copper the router laid for `net`, as the router's guide: the second leg of a
    pair is laid along the first (2026-11-27: laid each by itself, the two legs of the FPGA's transmit pairs ran up
    to 13 mm apart and came out 10 mm, 70 to 80 ps, different in length on three pairs of eight)."""
    g = bytearray(R.g.nx * R.g.ny)
    hit = False
    for i in R.by_net.get(net, []):
        it = R.items[i]
        if it.routed and it.what != "dead" and getattr(it, "shape", None):
            for k in R.g.shape_cells(it.shape, reach):
                g[k] = 1
            hit = True
    return g if hit else None


def freeze_fast(R, nets, kind, say, when="first"):
    """The latency legs (netclass.FAST_PATTERNS) routed before anything but the planned copper, each held within 5 mm
    of its pins' box, and frozen: negotiation never sees them, rip-up never takes them out. Routed first but left
    negotiable, they came out 1.3 ns longer than the floorplan's straight lines on the boards of 2026-11-26
    (tools/fastpath_lengths.py), because congestion pushed them round. One that a latency net laid before it walls in
    (a neighbouring pin's line turned across its way out: the demodulator's and the modulator's baseband pins,
    build/diagV7) has those taken up, is laid first, and they after it; kept if all of them end whole."""
    fast = sorted([n for n in nets if kind[n] == "sig" and is_fast(n) and R.unrouted(n)], key=lambda n: span(R, n))
    if os.environ.get("COSTASLINK_LONG_FIRST") == "1":
        # an experiment of Prompt 39: the lines that run the board (the transmit legs, the demodulator's outputs)
        # before the short ones round the connector. Shortest first, each long leg left the connector through the
        # comparators' lines already frozen there, two to five vias in its first 15 mm (build/diagY3).
        fast = sorted([n for n in fast if LINE50.match(n)], key=lambda n: -span(R, n)) + [n for n in fast if not LINE50.match(n)]
    # pair by pair: a net's other leg straight after it, while the place beside it is still free. (In order of span
    # alone the sixteen transmit legs went down as a bundle of first legs at the closest spacing, and each second leg
    # then found its partner's sides taken: it ran under it on the other inner layer and came back up wherever that
    # was blocked, 7 to 11 vias a leg where the first legs have 2 or 3: build/diagV16.)
    paired, taken = [], set()
    for n in fast:
        if n in taken:
            continue
        paired.append(n)
        taken.add(n)
        o = partner(n)
        if o in fast and o not in taken:
            paired.append(o)
            taken.add(o)
    # then the reference clocks (2026-12-02): laid in the general pass they found the direct way already taken and,
    # kept from the transmit baseband by their halo, went 38 to 71 mm round for a 12 mm join (build/routeB11 to B14)
    fast = paired + sorted([n for n in nets if n in REF_NETS and kind[n] == "sig" and R.unrouted(n)], key=lambda n: span(R, n))
    t1 = time.time()

    def lay(net):
        other = partner(net)
        if other and other in SPEC and other in R.by_net and not R.unrouted(other) and os.environ.get("COSTASLINK_FOLLOW", "1") == "1":
            R.g.guide = corridor(R, other)
        try:
            return take(R, net, sig_spec(net)[0], layer_cost=sig_spec(net)[1], max_pop=600000, bbox_margin=5.0)
        finally:
            R.g.guide = None

    swapped = 0
    for net in fast:
        R.region.pop(net, None)
        if lay(net):
            continue
        cls, region = R.region.get(net, (None, None))
        walls = [w for w in (R.walls(net, cls, region) if region else []) if is_fast(w) and w in SPEC][:4]
        if not walls:
            continue
        saved = {w: R.routed_copper(w) for w in walls}
        nfail = len(R.failed)
        for w in walls:
            R.rip(w)
        ok = lay(net)
        for w in walls:
            ok = lay(w) and ok
        if ok:
            swapped += 1
        else:
            for w in [net] + walls:
                R.rip(w)
            for w in walls:
                R.restore(w, saved[w])
            R.failed = R.failed[:nfail]
    # A pair's two legs made alike: the second was laid along the first, but where the first had gone a long way round
    # and the second found a shorter one they differ (16.7 mm, 119 ps, on one transmit pair of build/diagV13). The
    # longer is taken up and laid again along the shorter; kept if that shortens it.
    def length(net):
        return sum(math.hypot(sg[2][0] - sg[1][0], sg[2][1] - sg[1][1]) for sg in R.routed_copper(net) if sg[0] != "via")

    evened, seen = 0, set()
    if os.environ.get("COSTASLINK_FOLLOW", "1") == "1":
        for net in sorted(n for n in nets if kind[n] == "sig" and is_fast(n)):
            other = partner(net)
            if not other or net in seen or other in seen or net not in SPEC or other not in SPEC or \
                    net not in R.by_net or other not in R.by_net or R.unrouted(net) or R.unrouted(other):
                continue
            seen.update((net, other))
            for _ in range(2):
                la, lb = length(net), length(other)
                if abs(la - lb) < 1.5:
                    break
                lng = net if la > lb else other
                saved = R.routed_copper(lng)
                nfail = len(R.failed)
                R.rip(lng)
                if lay(lng) and length(lng) < max(la, lb) - 0.5:
                    evened += 1
                else:
                    R.rip(lng)
                    R.restore(lng, saved)
                    R.failed = R.failed[:nfail]
                    break
    got = 0
    for net in fast:
        if not R.unrouted(net):
            FROZEN.add(net)
            got += 1
    say("copper: %d of %d latency nets routed %s and frozen%s%s (%.0f s)" % (
        got, len(fast), when, (", %d after a sibling was taken up for it" % swapped) if swapped else "",
        (", %d legs laid again along their pair's shorter leg" % evened) if evened else "", time.time() - t1))
    return [n for n in fast if n not in FROZEN]


VERBOSE = os.environ.get("COSTASLINK_REPAIR_LOG", "1") == "1"


def repair(R, rounds=2, most=6, depth=1, budget=1200.0):
    """Rip-up and reroute (DroneChirp-ECP5's gen/routes.repair): for each net still in pieces, route it again to see
    the pocket its search was walled into, take out the router's copper of the nets that bound it (`most` at most),
    route the walled-in net first and then those; kept if fewer of the nets touched end in pieces, else every one gets
    its old copper back, exactly. Returns how many pieces it joined."""
    rank = {n: i for i, n in enumerate(ORDER)}
    tried = set()
    fixed_all = 0

    def attempt(net, depth, saved, was):
        widths, kw = SPEC[net]
        R.region.pop(net, None)
        if take(R, net, widths, **kw):
            return [net]
        # Every pocket of the net's last routing, the smallest first, and a wall from each in turn: a net shut in at
        # both ends (2026-11-27, build/trialX5: the VCXO's clock, one pad inside 353 cells of a telemetry line wound
        # round it, the pad at the other end of the board inside 6477 under the 2.5 V regulator) was given the walls of
        # the pocket searched last only, stayed in pieces at the other end, and everything was put back. Within a
        # pocket the nets with most copper on its edge first; never a bus (laid first, 0.8 mm, and not to be laid
        # again as a rail among everything else).
        pockets = sorted(R.regions.get(net) or ([R.region[net]] if net in R.region else []), key=lambda t: len(t[1]))
        ranked = []
        for cls, region in pockets:
            cnt = R.wall_counts(net, cls, region) if region and len(region) <= 60000 else {}
            ranked.append([n for n in sorted(cnt, key=lambda n: -cnt[n])
                           if n in SPEC and n not in saved and n not in FROZEN and n not in BUSES
                           and n not in RF_NETS])     # (2026-12-08: a 50 ohm tap, TX_TAP, came back at 0.10 mm)
        walls = []
        while any(ranked) and len(walls) < most:
            for r in ranked:
                while r and r[0] in walls:
                    r.pop(0)
                if r and len(walls) < most:
                    walls.append(r.pop(0))
        if not walls or (net, tuple(walls)) in tried:
            return [net]
        tried.add((net, tuple(walls)))
        if VERBOSE:
            print("   rip-up: %s in %d pocket%s (%s cells); taking up %s" % (
                net, len(pockets), "" if len(pockets) == 1 else "s", ", ".join(str(len(t[1])) for t in pockets),
                " ".join(walls)), flush=True)
        for n in walls:
            saved[n] = R.routed_copper(n)
            was[n] = R.unrouted(n) > 0
            R.rip(n)
        group = [net] + sorted(walls, key=rank.get)
        for n in group:
            widths, kw = SPEC[n]
            take(R, n, widths, **kw)
        touched = list(group)
        if depth > 0:
            for n in group:
                if R.unrouted(n):
                    touched += attempt(n, depth - 1, saved, was)
        return touched

    t_end = time.time() + budget
    for rnd in range(rounds):
        fixed = 0
        for net in [n for n in ORDER if R.unrouted(n)]:
            if not R.unrouted(net) or time.time() > t_end:
                continue
            saved, was = {net: R.routed_copper(net)}, {net: True}
            nfail = len(R.failed)
            attempt(net, depth, saved, was)
            before = sum(1 for n in saved if was[n])
            after = sum(1 for n in saved if R.unrouted(n))
            if VERBOSE:
                print("   rip-up: %s: %d nets taken up; in pieces before %d, after %d (%s)%s" % (
                    net, len(saved) - 1, before, after, " ".join(n for n in saved if R.unrouted(n)) or "none",
                    "" if after < before else "; all put back"), flush=True)
            if after < before:
                fixed += before - after
            else:
                for n in saved:
                    R.rip(n)
                    R.restore(n, saved[n])
                R.failed = R.failed[:nfail]
        fixed_all += fixed
        if not fixed:
            break
    return fixed_all


def _d_shape(px, py, sh):
    """The distance from a point to a router item's shape (0 inside it)."""
    if sh[0] == "disc":
        return max(0.0, math.hypot(px - sh[1], py - sh[2]) - sh[3])
    if sh[0] == "seg":
        _, x0, y0, x1, y1, hw = sh
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / L2))
        return max(0.0, math.hypot(px - x0 - t * dx, py - y0 - t * dy) - hw)
    _, x, y, hw, hh, ang = sh
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    lx, ly = (px - x) * ca + (py - y) * sa, -(px - x) * sa + (py - y) * ca
    ex, ey = max(0.0, abs(lx) - hw), max(0.0, abs(ly) - hh)
    return math.hypot(ex, ey)


def _halo_need(R, net, it):
    """The distance two nets' halos ask between `net` and another net's track or via `it` (gen/routing.py _halo), or 0.
    The planned copper keeps it as the router does (2026-12-09, build/capF4: a chip's fan-out via of HK_SCL and a
    filter resistor's via of CP_TX, planned 0.6 mm apart before any routing, walled each other in for the router,
    which keeps them 1.05 mm apart; both nets were left in pieces)."""
    pad = "." in it.what
    if not (pad or it.what in ("track", "via")) or not R.halo:
        return 0.0
    cache = R.__dict__.setdefault("_halo_pairs", {})
    key = (net, it.net, pad)
    if key not in cache:
        d = 0.0
        # this net's halo against the other's item (a pad only where the halo names pads); the other net's halo
        # against this net's planned via or stub, which is a via or a track
        for test, dd, pads in R.halo_specs(R.halo.get(net)):
            if test(it.net) and (pads or not pad):
                d = max(d, dd)
        if not pad:
            for test, dd, _ in R.halo_specs(R.halo.get(it.net)):
                if test(net):
                    d = max(d, dd)
        cache[key] = d
    return cache[key]


def _clear(R, net, near, pts, r, layers, need=0.155):
    """Whether a run of points (a stub sampled finely) or a single point (a via), each a disc of radius r, keeps
    `need` from every other net's item on `layers`, by exact geometry (CLAUDE_PCB.md section 5: a grid judges a
    line only to within its pitch)."""
    for i in near:
        it = R.items[i]
        if it.net == net or it.what == "dead" or not getattr(it, "shape", None):
            continue
        if not any(L in it.cells for L in layers):
            continue
        # the stricter of the two nets' classes: a 50 ohm net asks 0.2 mm of everything (DRC of build/trialE7: ground
        # vias placed 0.13 mm from RF lines); and the two nets' halos
        nd = max(need, R.net_clear.get(it.net, 0.0), R.net_clear.get(net, 0.0), getattr(it, "keep_out", 0.0),
                 _halo_need(R, net, it))
        for (x, y) in pts:
            if _d_shape(x, y, it.shape) < r + nd:
                return False
    return True


def _blocker(R, net, near, pts, r, layers, need=0.155):
    """What _clear() stopped at: the other net's item, as "NET:what@layers"."""
    for i in near:
        it = R.items[i]
        if it.net == net or it.what == "dead" or not getattr(it, "shape", None):
            continue
        if not any(L in it.cells for L in layers):
            continue
        nd = max(need, R.net_clear.get(it.net, 0.0), R.net_clear.get(net, 0.0), getattr(it, "keep_out", 0.0),
                 _halo_need(R, net, it))
        for (x, y) in pts:
            if _d_shape(x, y, it.shape) < r + nd:
                return "%s:%s@%s" % (it.net, it.what, "".join(str(L) for L in sorted(it.cells) if L in layers))
    return None


def _in_box(R, i, box):
    it = R.items[i]
    sh = getattr(it, "shape", None)
    if not sh:
        return False
    b = R._bbox(it)
    k = getattr(it, "keep_out", 0.0)               # a mounting hole's foot reaches past its pad (gen/routing.py)
    return b is not None and not (b[2] + k < box[0] or b[0] - k > box[2] or b[3] + k < box[1] or b[1] - k > box[3])


def _via_hole_ok(R, x, y, apart=0.5):
    """A via's drill 0.5 mm or more from every other via's drill, and its hole 0.25 mm or more from every pad's drill
    (the jacks' 1.6 mm posts: DRC of build/trialE7 found twelve ground vias within 0.1 mm of them, the check having
    looked at vias only)."""
    for it in R.items:
        sh = getattr(it, "seg", None)
        if sh and sh[0] == "via" and math.hypot(sh[1] - x, sh[2] - y) < apart:
            return False
    for (dx, dy, dr) in getattr(R, "drills", ()):
        if math.hypot(dx - x, dy - y) < dr / 2 + RT.VIA[1] / 2 + 0.25 + 0.02:
            return False
    for (fx, fy) in F.FIDUCIALS + F.FIDUCIALS_B:   # the fiducials' clear ring (the router's keep-out is not seen here)
        if math.hypot(fx - x, fy - y) < 1.6 + RT.VIA[0] / 2 + 0.05:
            return False
    return True


WHY_UNFANNED = []     # one line for each pin plan_fan() found no via for
tally_in = []         # the pins given a via under their chip's body


def plan_fan(R, board, kind, fp, pads, tally, only=None):
    """A fine-pitch chip's fan-out as a pattern (CLAUDE_PCB.md section 5): each signal or rail pin a straight
    0.15 mm stub out along its own axis to a via, the vias of neighbouring pins in two staggered rows (0.45 mm and
    1.2 mm past the pad's tip), so that no via stands in front of another pin. A via that will not fit in its row
    tries the other, then a row further out; a pin that gets none is left to the router."""
    bb = fp.GetBoundingBox(False, False)
    cx, cy = pcbnew.ToMM(bb.GetCenter().x), pcbnew.ToMM(bb.GetCenter().y)
    sides = {}
    best = {}                                          # a pin drawn as several pads (a tab): its largest pad
    for p in pads:
        pb = p.GetBoundingBox()
        a = pb.GetWidth() * pb.GetHeight()
        if p.GetNumber() not in best or a > best[p.GetNumber()][0]:
            best[p.GetNumber()] = (a, p)
    has_ep = False
    for p in fp.Pads():                                # (every pad, the unconnected paddle of a small package too)
        pb = p.GetBoundingBox()
        if pcbnew.ToMM(pb.GetWidth()) > 1.2 and pcbnew.ToMM(pb.GetHeight()) > 1.2:
            has_ep = True
    for _, p in best.values():
        pb = p.GetBoundingBox()
        x0, y0, x1, y1 = (pcbnew.ToMM(pb.GetX()), pcbnew.ToMM(pb.GetY()), pcbnew.ToMM(pb.GetRight()),
                          pcbnew.ToMM(pb.GetBottom()))
        px, py = (x0 + x1) / 2, (y0 + y1) / 2
        if (x1 - x0) > 1.2 and (y1 - y0) > 1.2:
            continue                                   # an exposed pad
        dx, dy = px - cx, py - cy
        long_x = (x1 - x0) >= (y1 - y0)                # the pad's long axis is its pin's axis
        if long_x:
            u = (1, 0) if dx > 0 else (-1, 0)
            tip = (x1 if dx > 0 else x0, py)
            tin = (x0 if dx > 0 else x1, py)           # the pad's inner end, and how far that is from the centre line
            room = abs(tin[0] - cx)
        else:
            u = (0, 1) if dy > 0 else (0, -1)
            tip = (px, y1 if dy > 0 else y0)
            tin = (px, y0 if dy > 0 else y1)
            room = abs(tin[1] - cy)
        sides.setdefault(u, []).append((p, (px, py), tip, tin, room))
    ref = fp.GetReference()
    made = 0
    cb = (cx - 8, cy - 8, cx + 8, cy + 8)
    R._fan_near = [i for i in range(len(R.items)) if _in_box(R, i, cb)]
    for u, row in sides.items():
        row.sort(key=lambda t: t[1][1] if u[0] else t[1][0])
        last = 1                                       # the row the previous pin's via took: this one takes the other
        for p, (px, py), tip, tin, room in row:
            net = p.GetNetname()
            if not net or net == "GND" or kind.get(net) == "rf" or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            if len(R.by_net.get(net, [])) < 2:
                continue
            if not R.unrouted(net):
                continue                               # laid whole already (gen/fastpath.py): nothing to reach
            if only is not None and not only(net):
                continue
            if is_fast(net):
                # no via of its own on a latency net's pin (2026-11-26): the stub and via hang on the comparators'
                # inputs and the amplifiers' outputs, and every route then started on another layer (7 to 10 vias on
                # the amplifiers' outputs). The router lays these first and takes them down only where it must.
                continue
            rows = [0.45 + 0.225, 1.2 + 0.225]
            # outward first; then, where the chip has no exposed pad, inward under its body (a gull-wing package's
            # own 3 to 4 mm between its rows of pads: 2026-11-27, 85 pins had found no via, most of them because
            # another chip's pads and lanes stood where the outward rows fall); then the rows further out
            order = [(1, rows[1 - last]), (1, rows[last])]
            if not has_ep:
                order += [(-1, d) for d in (rows[1 - last], rows[last]) if d + RT.VIA[0] / 2 + 0.1 <= room]
            order += [(1, 1.95 + 0.225), (1, 2.7 + 0.225)]
            done = False
            for sgn, d in order:
                base = tip if sgn > 0 else tin
                vx, vy = base[0] + sgn * u[0] * d, base[1] + sgn * u[1] * d
                if not (0.5 <= vx <= F.L - 0.5 and 0.5 <= vy <= F.W - 0.5):
                    continue                           # off the board (a chip 4 mm from the edge: 2026-11-27)
                kk = R.g.k(vx, vy)
                if R.g.novia[kk] and not _via_hole_ok(R, vx, vy):
                    continue
                # (1.4 mm round: a halo asks up to 1.05 mm, edge to edge, of the via's 0.225 mm radius)
                box = (min(px, vx) - 1.4, min(py, vy) - 1.4, max(px, vx) + 1.4, max(py, vy) + 1.4)
                near = [i for i in range(len(R.items)) if _in_box(R, i, box)] if not hasattr(R, "_fan_near") else \
                    [i for i in R._fan_near if _in_box(R, i, box)]
                n = max(2, int(math.hypot(vx - px, vy - py) / 0.04))
                stub = [(px + (vx - px) * t / n, py + (vy - py) * t / n) for t in range(n + 1)]
                ok = _clear(R, net, near, [(vx, vy)], RT.VIA[0] / 2, range(RR.NL), need=0.13) and \
                    _clear(R, net, near, stub, PLAN_W / 2, (0,), need=0.13)
                if ok:
                    R.track(net, 0, (px, py), (vx, vy), PLAN_W)
                    R.via(net, vx, vy)
                    R._fan_near += [len(R.items) - 2, len(R.items) - 1]
                    made += 1
                    done = True
                    last = 0 if d == rows[0] else 1
                    if sgn < 0:
                        tally_in.append("%s.%s" % (ref, p.GetNumber()))
                        # its lane outward is no longer its only way out: the chip facing it may use the room
                        for i in list(getattr(R, "lanes", [])):
                            it = R.items[i]
                            sh = getattr(it, "shape", None) or getattr(it, "seg", None)
                            if it.net == net and sh and abs(sh[1] - px) < 0.02 and abs(sh[2] - py) < 0.02:
                                R._sub(it)
                                it.stamp, it.cells, it.inner, it.what = {}, {}, {}, "dead"
                                R.by_net[it.net].remove(i)
                                R.lanes.remove(i)
                    break
            if not done:
                tally.append("%s.%s" % (ref, p.GetNumber()))
                # why: at each place tried, what stood in the via's way (on any layer) or in the stub's (on the top)
                why = []
                for sgn, d in order:
                    base = tip if sgn > 0 else tin
                    vx, vy = base[0] + sgn * u[0] * d, base[1] + sgn * u[1] * d
                    d = sgn * d
                    if not (0.5 <= vx <= F.L - 0.5 and 0.5 <= vy <= F.W - 0.5):
                        why.append("%.2f off the board" % d)
                        continue
                    if R.g.novia[R.g.k(vx, vy)] and not _via_hole_ok(R, vx, vy):
                        why.append("%.2f no-via area" % d)
                        continue
                    n = max(2, int(math.hypot(vx - px, vy - py) / 0.04))
                    stub = [(px + (vx - px) * t / n, py + (vy - py) * t / n) for t in range(n + 1)]
                    b = _blocker(R, net, R._fan_near, [(vx, vy)], RT.VIA[0] / 2, range(RR.NL), need=0.13)
                    why.append("%.2f %s" % (d, ("via " + b) if b else
                                            "stub " + str(_blocker(R, net, R._fan_near, stub, PLAN_W / 2, (0,), need=0.13))))
                WHY_UNFANNED.append("%s.%s %s: %s" % (ref, p.GetNumber(), net, "; ".join(why)))
    return made


def crowded_pad_vias(R, board, kind, B, crowd=2, near=1.3, skip=()):
    """DroneChirp-ECP5's crowded_pad_vias, checked by exact geometry: each pad of a two-pad passive with `crowd` or more
    other nets' pads within `near` mm on its layer gets a 0.15 mm stub and a via of its own, out along the part's axis,
    else to either side, so the router reaches it from every layer (a row of dividers walled its inner pads in)."""
    pads = []
    for fp in board.GetFootprints():
        side = 2 if fp.GetLayer() == pcbnew.B_Cu else 0
        for p in fp.Pads():
            if p.GetNumber() and p.GetNetname():
                pads.append((fp, p, side, B(p.GetPosition())))
    bylayer = {}
    for fp, p, L, xy in pads:
        bylayer.setdefault(L, []).append((xy, p.GetNetname()))
    made = 0
    for fp, p, L, (x, y) in pads:
        if fp.GetPadCount() != 2 or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            continue
        net = p.GetNetname()
        if net == "GND" or kind.get(net) == "rf" or not R.unrouted(net) or net in skip:
            continue
        others = sum(1 for (q, m) in bylayer.get(L, []) if m != net and abs(q[0] - x) < near and abs(q[1] - y) < near)
        if (fp.GetReference(), p.GetNumber()) in getattr(F, "OWN_VIA", ()):
            others = crowd                                 # named in the floorplan: walled in on an earlier route
        # ... and every supply pad, crowded or not: a rail goes down to its own layer in any case, and a pad left to
        # the router has only its face to leave by (2026-11-27: a resistor's -2.5 V pad on the back, among the
        # detector comparators' input lines, was walled in by them once they were laid first and frozen)
        if others < crowd and kind.get(net) != "rail":
            continue
        made += _pad_via(R, B, fp, p, L, net)
    return made


def _pad_via(R, B, fp, p, L, net):
    """A 0.15 mm stub and a via for one pad of a two-pad passive, out along the part's axis, else to either side, at
    the first place clear by exact geometry (the halos too). Returns 1 if made, else 0."""
    x, y = B(p.GetPosition())
    c = B(fp.GetPosition())
    ax, ay = x - c[0], y - c[1]
    dn = math.hypot(ax, ay) or 1.0
    ux, uy = ax / dn, ay / dn
    sz = p.GetSize(pcbnew.F_Cu)
    hw = max(pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y)) / 2
    r = RT.VIA[0] / 2
    box = (x - 2.5, y - 2.5, x + 2.5, y + 2.5)
    near_items = [i for i in range(len(R.items)) if _in_box(R, i, box)]
    for dx, dy in ((ux, uy), (-uy, ux), (uy, -ux)):
        for extra in (0.15, 0.3, 0.5, 0.75):
            q = (x + dx * (hw + r + extra), y + dy * (hw + r + extra))
            n = max(2, int(math.hypot(q[0] - x, q[1] - y) / 0.04))
            stub = [(x + (q[0] - x) * t / n, y + (q[1] - y) * t / n) for t in range(n + 1)]
            if _via_hole_ok(R, *q) and _clear(R, net, near_items, [q], r, range(RR.NL), need=0.13) and \
                    _clear(R, net, near_items, stub, PLAN_W / 2, (L,), need=0.13) and 0.8 < q[0] < F.L - 0.8 and 0.8 < q[1] < F.W - 0.8:
                R.track(net, L, (x, y), q, PLAN_W)
                R.via(net, *q)
                return 1
    return 0


def loop_node_vias(R, board, B, reach=4.0):
    """A via of its own, before any chip's fan-out, for each loop-filter node (netclass.LOOP_NODE) that must leave its
    filter: at the first of its passives' pads more than `reach` mm from its chip pin. Everything planned or routed
    after it then keeps the loop halo from it. (2026-12-10, build/capF6 and capF7: the transmit charge pump runs round
    its chip from the filter's column; by its turn the expander's fan-out vias and the reference clock, frozen first,
    stood within their 1 mm halo of every place beside its filter pads, and it was left in pieces twice.) Returns
    the nets given one."""
    made = []
    for net in sorted(n for n in R.by_net if NC.is_loop_node(n)):
        pads = [(fp, p) for fp in board.GetFootprints() for p in fp.Pads() if p.GetNetname() == net and p.GetNumber()]
        pins = [B(p.GetPosition()) for fp, p in pads if fp.GetPadCount() > 2]
        if not pins:
            continue
        away = {(fp.GetReference(), p.GetNumber()): min(math.hypot(B(p.GetPosition())[0] - q[0],
                                                                  B(p.GetPosition())[1] - q[1]) for q in pins)
                for fp, p in pads}
        far = [(fp, p) for fp, p in pads if fp.GetPadCount() == 2 and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD
               and away[(fp.GetReference(), p.GetNumber())] > reach]
        # the farthest first (the filter's column, not a capacitor by the pin)
        for fp, p in sorted(far, key=lambda t: (-away[(t[0].GetReference(), t[1].GetNumber())], t[0].GetReference())):
            if _pad_via(R, B, fp, p, 2 if fp.GetLayer() == pcbnew.B_Cu else 0, net):
                made.append(net)
                break
    return made


def ground_to_paddle(R, board, B):
    """Every ground pin of a chip with an exposed ground pad: a short track straight in from the pin to the paddle,
    where the path keeps clear of every other net (exact geometry). The paddle's own via grid then grounds it, and the
    pin needs no via outward: beside an RF pin there is no room for one, and the pour cannot get between the necks
    (DRC of build/trialE7: the ADL5380's pins 11, 20 and 23 reached no ground at all). An RF chip's ground pins
    tied to its paddle under the body is the vendors' layout as well."""
    made = 0
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        ep = R.ep_shape.get(ref) if hasattr(R, "ep_shape") else None
        if ep is None:
            continue
        _, ex, ey, ehw, ehh, eang = ep
        for p in fp.Pads():
            if p.GetNetname() != "GND" or not p.GetNumber() or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            sz = p.GetSize(pcbnew.F_Cu)
            if pcbnew.ToMM(sz.x) > 1.2 and pcbnew.ToMM(sz.y) > 1.2:
                continue                                   # the paddle itself
            px, py = B(p.GetPosition())
            # straight toward the paddle along the pin's own axis, to 0.1 mm inside the paddle's edge
            dx, dy = ex - px, ey - py
            if abs(dx) >= abs(dy):
                tx = ex - math.copysign(ehw - 0.1, dx) if abs(dx) > ehw else px
                q = (tx, py)
            else:
                ty = ey - math.copysign(ehh - 0.1, dy) if abs(dy) > ehh else py
                q = (px, ty)
            if abs(q[1] - ey) > ehh + 1e-6 and abs(q[0] - ex) > ehw + 1e-6:
                continue                                   # a corner pin: no straight way in
            n = max(2, int(math.hypot(q[0] - px, q[1] - py) / 0.04))
            run = [(px + (q[0] - px) * t / n, py + (q[1] - py) * t / n) for t in range(n + 1)]
            box = (min(px, q[0]) - 1.0, min(py, q[1]) - 1.0, max(px, q[0]) + 1.0, max(py, q[1]) + 1.0)
            near = [i for i in range(len(R.items)) if _in_box(R, i, box)]
            w = min(0.2, min(pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y)))
            if _clear(R, "GND", near, run, w / 2, (0,), need=0.13):
                R.track("GND", 0, (px, py), q, w)
                made += 1
    return made


def ground_pad_vias(R, board, B):
    """A via for every SMD ground pad where it blocks nothing: a two-pad part's beyond its ground pad along the part's
    axis (away from its other pad); a chip's ground pin's straight out of its own lane; each checked by exact
    geometry. The generic nearest-spot fan-out (routing.fanout) only does what is left: its nearest spot was often
    sideways, in front of a neighbour's signal pin (the diagnostic of 2026-11-26)."""
    made = 0
    r = RT.VIA[0] / 2
    for fp in board.GetFootprints():
        pads = [p for p in fp.Pads() if p.GetNumber()]
        c = B(fp.GetPosition())
        bb = fp.GetBoundingBox(False, False)
        cc = B(bb.GetCenter())
        for p in pads:
            if p.GetNetname() != "GND" or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            sz = p.GetSize(pcbnew.F_Cu)
            if pcbnew.ToMM(sz.x) > 1.2 and pcbnew.ToMM(sz.y) > 1.2:
                continue                                  # an exposed pad: its own vias
            L = 2 if p.IsOnLayer(pcbnew.B_Cu) and not p.IsOnLayer(pcbnew.F_Cu) else 0
            x, y = B(p.GetPosition())
            pb = p.GetBoundingBox()
            hw = max(pcbnew.ToMM(pb.GetWidth()), pcbnew.ToMM(pb.GetHeight())) / 2
            ref = cc if len(pads) > 2 else c
            ax, ay = x - ref[0], y - ref[1]
            if abs(ax) >= abs(ay):
                ux, uy = (1 if ax >= 0 else -1), 0
            else:
                ux, uy = 0, (1 if ay >= 0 else -1)
            box = (x - 2.5, y - 2.5, x + 2.5, y + 2.5)
            near = [i for i in range(len(R.items)) if _in_box(R, i, box)]
            for d in (0.1, 0.3, 0.6, 0.9):
                q = (x + ux * (hw + r + d), y + uy * (hw + r + d))
                n = max(2, int(math.hypot(q[0] - x, q[1] - y) / 0.04))
                stub = [(x + (q[0] - x) * t / n, y + (q[1] - y) * t / n) for t in range(n + 1)]
                if 0.8 < q[0] < F.L - 0.8 and 0.8 < q[1] < F.W - 0.8 and _via_hole_ok(R, *q) and \
                        _clear(R, "GND", near, [q], r, range(RR.NL), need=0.13) and \
                        _clear(R, "GND", near, stub, 0.15, (L,), need=0.13):
                    R.track("GND", L, (x, y), q, 0.3)
                    R.via("GND", *q)
                    made += 1
                    break
    return made


NECK_W = 0.2                                       # a 50 ohm line's neck at a fine-pitch pin (60 ohm for 0.7 mm)
NECK_PAST = 0.4                                    # how far past the pad's tip the neck runs


def rf_necks(R, board, kind, B):
    """A 0.2 mm neck straight out of every 50 ohm pin of a chip whose pad is under 0.4 mm wide, NECK_PAST beyond the
    pad's tip, laid before the 50 ohm lines, which then meet its end: a 0.30 mm line cannot reach a 0.5 mm pitch pin
    and keep the RF class's 0.2 mm from the next pin (2026-11-26: the demodulator's RF and LO pins, the synthesizers'
    outputs, the modulator's LO and the switch had all fallen back to thin lines on other layers). 0.7 mm at 60 ohm is
    a fortieth of a wavelength at 5.8 GHz. A pad as wide as the line is not enough: the ADL5380's 0.30 mm pads at 0.5 mm
    leave exactly 0.2 mm, which the grid's rounding refuses.)"""
    made = 0
    where = {}                                         # net -> its pads' centres, to aim a neck at the rest of its net
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname():
                where.setdefault(p.GetNetname(), []).append((fp.GetReference(), B(p.GetPosition())))
    for fp in board.GetFootprints():
        pads = [p for p in fp.Pads() if p.GetNumber() and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
        if len(pads) < 3:
            continue
        ref = fp.GetReference()
        for p in pads:
            net = p.GetNetname()
            if kind.get(net) != "rf":
                continue
            if not R.unrouted(net):                        # laid whole by hand (gen/fastpath.py lo()): no neck beside it
                continue
            pb = p.GetBoundingBox()
            x0, y0 = B(pcbnew.VECTOR2I(pb.GetX(), pb.GetY()))
            x1, y1 = B(pcbnew.VECTOR2I(pb.GetRight(), pb.GetBottom()))
            if min(x1 - x0, y1 - y0) >= 0.4:                # wide enough that the line keeps 0.2 mm from the next pin
                continue
            px, py = (x0 + x1) / 2, (y0 + y1) / 2
            # the way out: an axis direction with no other pad of the part ahead within 1 mm (a chip's pin: straight
            # out; a corner pad of the balun: either of two), the one that faces the rest of its net. "Ahead" is
            # judged on the other pads' outlines, not their centres (2026-12-16, build/d2r3: U780.6's neck went west
            # into the paddle U780.7, whose centre stands 0.5 mm off the neck's axis, and shorted TXDET_SW to ground)
            others = []
            for q in fp.Pads():
                if q.GetNumber() == p.GetNumber():
                    continue
                qb = q.GetBoundingBox()
                others.append(B(pcbnew.VECTOR2I(qb.GetX(), qb.GetY())) + B(pcbnew.VECTOR2I(qb.GetRight(), qb.GetBottom())))
            rest = [xy for r, xy in where.get(net, []) if r != ref]
            gx = sum(q[0] for q in rest) / len(rest) - px if rest else 0.0
            gy = sum(q[1] for q in rest) / len(rest) - py if rest else 0.0
            lat = NECK_W / 2 + 0.2                          # the neck's half width and the RF class's clearance
            best = None
            for u in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                tip_al = (x1 - x0) / 2 if u[0] else (y1 - y0) / 2
                ahead = []
                for qx0, qy0, qx1, qy1 in others:
                    # the pad's extent along u from this pad's centre, and across it
                    if u[0]:
                        al, ac = sorted(((qx0 - px) * u[0], (qx1 - px) * u[0])), (qy0 - py, qy1 - py)
                    else:
                        al, ac = sorted(((qy0 - py) * u[1], (qy1 - py) * u[1])), (qx0 - px, qx1 - px)
                    if al[1] > tip_al + 0.01 and al[0] < 1.0 and ac[1] > -lat and ac[0] < lat:
                        ahead.append((qx0, qy0))
                if ahead:
                    continue
                sc = gx * u[0] + gy * u[1]
                if best is None or sc > best[0]:
                    best = (sc, u)
            if best is None:
                continue
            u = best[1]
            tip = (x1 if u[0] > 0 else x0 if u[0] < 0 else px, y1 if u[1] > 0 else y0 if u[1] < 0 else py)
            end = (tip[0] + u[0] * NECK_PAST, tip[1] + u[1] * NECK_PAST)
            L = 2 if p.IsOnLayer(pcbnew.B_Cu) and not p.IsOnLayer(pcbnew.F_Cu) else 0
            R.track(net, L, (px, py), end, min(NECK_W, min(x1 - x0, y1 - y0)))
            R.__dict__.setdefault("necks", {})[(round(px, 3), round(py, 3))] = (len(R.items) - 1, u)
            made += 1
    return made


RELIEF_M = 0.1                                     # a relief window's margin round the pad


def rf_relief(R, board, kind, B):
    """A relief window in In1 under every pad of a two-pad part on a 50 ohm net (CLAUDE_PCB.md section 14; SIMULATION_
    PLAN.md row 4): on 0.21 mm of 7628 an 0402's 0.56 x 0.62 mm pad is 0.08 pF to In1, a low-impedance step on a
    0.30 mm line, and eight of them on the transmit output cost about 1.2 dB at 5.8 GHz in sim/aslaid/cascade.py; with
    In1 cut away the pad sees In2's fill, 0.61 mm down, a third of that. No track on In2 under the window (the router's
    In2 keep-out), so its reference there is ground."""
    made = 0
    for fp in board.GetFootprints():
        pads = [p for p in fp.Pads() if p.GetNumber()]
        if len(pads) != 2 or p_th(pads):
            continue
        for p in pads:
            if kind.get(p.GetNetname()) != "rf" or not p.IsOnLayer(pcbnew.F_Cu):
                continue
            pb = p.GetBoundingBox()
            x0, y0 = B(pcbnew.VECTOR2I(pb.GetX(), pb.GetY()))
            x1, y1 = B(pcbnew.VECTOR2I(pb.GetRight(), pb.GetBottom()))
            x0, y0, x1, y1 = x0 - RELIEF_M, y0 - RELIEF_M, x1 + RELIEF_M, y1 + RELIEF_M
            z = pcbnew.ZONE(board)
            z.SetIsRuleArea(True)
            z.SetDoNotAllowZoneFills(True)
            z.SetDoNotAllowTracks(False)
            z.SetDoNotAllowVias(False)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowFootprints(False)
            z.SetLayer(pcbnew.In1_Cu)
            ol = z.Outline()
            ol.NewOutline()
            for (x, y) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                ol.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
            z.SetZoneName("relief %s.%s" % (fp.GetReference(), p.GetNumber()))
            board.Add(z)
            R.keepout(x0, y0, x1, y1, [1], via=False)
            made += 1
    return made


def p_th(pads):
    return any(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in pads)


def straight_rf(R, board, kind, B):
    """The RF chains' lines laid straight before any search: two pads of a 50 ohm net on one horizontal or vertical
    axis (within 0.05 mm), consecutive along it, joined by a 0.30 mm track from centre to centre where it keeps the RF
    class's 0.2 mm from every other net's copper, checked by exact geometry. (2026-11-26: the search had failed on the
    8 mm from the last gain stage to the balun through a clear corridor, and the fallback laid it at 0.15 mm, 67 ohm.)"""
    pads = {}
    for fp in board.GetFootprints():
        if "EndLaunch" in fp.GetFPIDAsString():
            continue                               # its taper and stub carry the line (end_launch)
        for p in fp.Pads():
            net = p.GetNetname()
            if kind.get(net) == "rf" and p.IsOnLayer(pcbnew.F_Cu) and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                pads.setdefault(net, []).append(B(p.GetPosition()))
    made = 0
    for net, pts in sorted(pads.items()):
        for axis in (0, 1):
            other = 1 - axis
            pts2 = sorted(pts, key=lambda q: (round(q[other] / 0.05), q[axis]))
            for a, b in zip(pts2, pts2[1:]):
                if abs(a[other] - b[other]) > 0.05 or abs(a[axis] - b[axis]) < 0.8:
                    continue
                y = (a[other] + b[other]) / 2
                pa = (a[0], y) if axis == 0 else (y, a[1])
                pb = (b[0], y) if axis == 0 else (y, b[1])
                box = (min(pa[0], pb[0]) - 1.0, min(pa[1], pb[1]) - 1.0, max(pa[0], pb[0]) + 1.0, max(pa[1], pb[1]) + 1.0)
                near = [i for i in range(len(R.items)) if _in_box(R, i, box)]
                n = max(2, int(math.hypot(pb[0] - pa[0], pb[1] - pa[1]) / 0.04))
                run = [(pa[0] + (pb[0] - pa[0]) * t / n, pa[1] + (pb[1] - pa[1]) * t / n) for t in range(n + 1)]
                if _clear(R, net, near, run, RF_W / 2, (0,), need=0.2):
                    R.track(net, 0, pa, pb, RF_W)
                    made += 1
                    # a neck along the run lies under it: take it out (KiCad called each such neck dangling)
                    for q in (a, b):
                        nk = getattr(R, "necks", {}).get((round(q[0], 3), round(q[1], 3)))
                        if nk and abs(nk[1][axis]) == 1 and R.items[nk[0]].what != "dead":
                            R._kill(nk[0])
                            R.items[nk[0]].what = "dead"
    return made


LANE = 0.9                                         # how far past a chip pin's tip its escape lane runs
LANE_FINE = 1.9                                    # on a chip of 0.65 mm pitch or less: the fan-out band and the turn


def tie_same_net_pins(R, board, kind, B, width=0.25):
    """Two pins of one small chip (up to 8 pads) on the same net in the same row (an LDO's enable tied to its input,
    pin 3 to pin 1 of a SOT-23-5, with ground between): a planned tie, laid before any via can land in its way. Under
    the body first (in from each pin, across, out), else round the outside; exact geometry. (Diagnostic of build/
    trialG6: U270's enable walled in by its own ground pin's via outside the row and a back capacitor's via under it.)"""
    made = 0
    for fp in board.GetFootprints():
        pads = [p for p in fp.Pads() if p.GetNumber() and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
        if not 3 <= len(pads) <= 8:
            continue
        if fp.GetLayer() == pcbnew.B_Cu:
            # the ties below are laid on the top: a chip on the back got its tie on the wrong face, joined to nothing
            # (2026-11-27: the transmit bus's arrays, whose node pads are joined by their bars; before them the one
            # small chip on the back had no two pins on one net)
            continue
        bb = fp.GetBoundingBox(False, False)
        cx, cy = B(bb.GetCenter())
        bynet = {}
        for p in pads:
            n = p.GetNetname()
            if n and n != "GND" and kind.get(n) != "rf":
                bynet.setdefault(n, []).append(p)
        for net, ps in bynet.items():
            if len(ps) != 2:
                continue
            (ax, ay), (bx, by) = B(ps[0].GetPosition()), B(ps[1].GetPosition())
            row_x = abs(ay - by) < 0.05 and abs(ax - bx) < 2.5            # a row along x
            row_y = abs(ax - bx) < 0.05 and abs(ay - by) < 2.5
            if not (row_x or row_y):
                # one in each row (a one-bit translator's direction pin tied to its supply pin across the body,
                # pins 5 and 1 of a SOT-23-6: 2026-11-27, the trigger translator's was walled in by the latency net
                # that leaves the pin beside it): in to the body's centre line, along it, out
                pb = ps[0].GetBoundingBox()
                if pb.GetWidth() >= pb.GetHeight():
                    path = [(ax, ay), (cx, ay), (cx, by), (bx, by)]
                else:
                    path = [(ax, ay), (ax, cy), (bx, cy), (bx, by)]
                pts = []
                for a, b in zip(path, path[1:]):
                    n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.04))
                    pts += [(a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n) for t in range(n + 1)]
                box = (min(q[0] for q in pts) - 1, min(q[1] for q in pts) - 1, max(q[0] for q in pts) + 1,
                       max(q[1] for q in pts) + 1)
                near = [i for i in range(len(R.items)) if _in_box(R, i, box)]
                if _clear(R, net, near, pts, 0.075, (0,), need=0.13):
                    for a, b in zip(path, path[1:]):
                        if math.hypot(b[0] - a[0], b[1] - a[1]) > 0.01:
                            R.track(net, 0, a, b, 0.15)
                    made += 1
                continue
            pb = ps[0].GetBoundingBox()
            plen = pcbnew.ToMM(pb.GetHeight() if row_x else pb.GetWidth())
            for side in (-1, 1):                                          # -1: toward the body's centre
                if row_x:
                    out = (1 if ay > cy else -1) * side
                    off = out * (plen / 2 + width / 2 + 0.14)
                    path = [(ax, ay), (ax, ay + off), (bx, by + off), (bx, by)]
                else:
                    out = (1 if ax > cx else -1) * side
                    off = out * (plen / 2 + width / 2 + 0.14)
                    path = [(ax, ay), (ax + off, ay), (bx + off, by), (bx, by)]
                pts = []
                for a, b in zip(path, path[1:]):
                    n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.04))
                    pts += [(a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n) for t in range(n + 1)]
                box = (min(q[0] for q in pts) - 1, min(q[1] for q in pts) - 1, max(q[0] for q in pts) + 1,
                       max(q[1] for q in pts) + 1)
                near = [i for i in range(len(R.items)) if _in_box(R, i, box)]
                if _clear(R, net, near, pts, width / 2, (0,), need=0.13):
                    for a, b in zip(path, path[1:]):
                        R.track(net, 0, a, b, width)
                    made += 1
                    break
    return made


def buck_hot_loops(R, board, kind, B, width=0.3):
    """A switcher's high-frequency input capacitor (gen/floorplan.py _buck: the 100 nF on end against VIN and GND)
    gets its ground pad joined to the switcher's ground pin on the top, before any via: the loop the switch's edges
    drive closes through the capacitor and that track, not through two vias and the ground plane (TI, TPS62933 data
    sheet 12.1 and 12.2; Prompt 69). Its supply pad is joined to VIN by the pin's own fan-out on the top."""
    def farads(v):
        m = _re.match(r"^(\d+)([pnu])(\d*)$", v or "")
        return float(m.group(1) + "." + (m.group(3) or "0")) * {"p": 1e-12, "n": 1e-9, "u": 1e-6}[m.group(2)] if m else 0.0
    caps = []
    for fp in board.GetFootprints():
        pads = [p for p in fp.Pads() if p.GetNumber()]
        if fp.GetReference().startswith("C") and len(pads) == 2 and fp.GetLayer() == pcbnew.F_Cu and \
                0 < farads(fp.GetValue()) <= 1e-6 and "GND" in [p.GetNetname() for p in pads]:
            caps.append(fp)
    made = 0
    for fp in board.GetFootprints():
        pads = [p for p in fp.Pads() if p.GetNumber() and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
        if fp.GetLayer() != pcbnew.F_Cu or not any(p.GetNetname().startswith("SW_") for p in pads):
            continue
        best = None
        for c in caps:
            cp = {p.GetNetname(): p for p in c.Pads() if p.GetNumber()}
            sup = next(n for n in cp if n != "GND")
            for p in pads:
                if p.GetNetname() == sup:
                    d = math.hypot(*[a - b for a, b in zip(B(p.GetPosition()), B(cp[sup].GetPosition()))])
                    if best is None or d < best[0]:
                        best = (d, c, cp)
        if best is None or best[0] > 2.0:
            continue
        _, c, cp = best
        g = B(cp["GND"].GetPosition())
        gp = min((p for p in pads if p.GetNetname() == "GND"),
                 key=lambda p: math.hypot(B(p.GetPosition())[0] - g[0], B(p.GetPosition())[1] - g[1]), default=None)
        if gp is None:
            continue
        a = B(gp.GetPosition())
        for path in ([a, g], [a, (a[0], g[1]), g], [a, (g[0], a[1]), g]):
            pts = []
            for p0, p1 in zip(path, path[1:]):
                n = max(2, int(math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / 0.04))
                pts += [(p0[0] + (p1[0] - p0[0]) * t / n, p0[1] + (p1[1] - p0[1]) * t / n) for t in range(n + 1)]
            box = (min(q[0] for q in pts) - 1, min(q[1] for q in pts) - 1, max(q[0] for q in pts) + 1,
                   max(q[1] for q in pts) + 1)
            near = [i for i in range(len(R.items)) if _in_box(R, i, box)]
            if _clear(R, "GND", near, pts, width / 2, (0,), need=0.13):
                for p0, p1 in zip(path, path[1:]):
                    if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) > 0.01:
                        R.track("GND", 0, p0, p1, width)
                made += 1
                break
        else:
            print("   hot loop: no clear track from %s.%s to %s's ground pad" % (fp.GetReference(), gp.GetNumber(),
                                                                                c.GetReference()))
    return made


def escape_lanes(R, board, kind, B):
    """A lane straight out from the tip of every signal and rail pin of every chip (three to eighty pads), a 0.15 mm
    track's width and LANE long, held as the pin's own net while the planned copper is laid: no fence, fan-out or ground
    via of another net may stand in it, so every pin keeps a way out on its own layer. lift_lanes() takes them out before
    the routing. (The diagnostic of 2026-11-26: 31 nets could not be routed even alone, their pins walled in by vias the
    planned stage had put a few tenths of a millimetre in front of them.)"""
    R.lanes = []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        pads = [p for p in fp.Pads() if p.GetNumber() and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
        if ref == "J101" or not 3 <= len(pads) <= 80:
            continue
        bb = fp.GetBoundingBox(False, False)
        cx, cy = B(bb.GetCenter())
        # a fine-pitch chip's lanes run the length of its fan-out band and a little more (both rows of fan-out vias
        # and the turn after them; the threshold DAC's pin 14 had its lane, but an RF line 2 mm out closed the turn)
        xy = [B(p.GetPosition()) for p in pads]
        pitch = min((math.hypot(a[0] - b[0], a[1] - b[1]) for i, a in enumerate(xy) for b in xy[i + 1:]), default=9.0)
        lane = LANE_FINE if pitch <= 0.66 else LANE
        near_all = [i for i in range(len(R.items)) if _in_box(R, i, (cx - 12, cy - 12, cx + 12, cy + 12))]
        for p in pads:
            net = p.GetNetname()
            if not net or net == "GND" or kind.get(net) == "rf" or len(R.by_net.get(net, [])) < 2:
                continue
            pb = p.GetBoundingBox()
            x0, y0 = B(pcbnew.VECTOR2I(pb.GetX(), pb.GetY()))
            x1, y1 = B(pcbnew.VECTOR2I(pb.GetRight(), pb.GetBottom()))
            if (x1 - x0) > 1.2 and (y1 - y0) > 1.2:
                continue                                   # an exposed pad
            px, py = (x0 + x1) / 2, (y0 + y1) / 2
            if (x1 - x0) >= (y1 - y0):
                u = (1, 0) if px > cx else (-1, 0)
                tip = (x1 if px > cx else x0, py)
            else:
                u = (0, 1) if py > cy else (0, -1)
                tip = (px, y1 if py > cy else y0)
            L = 2 if p.IsOnLayer(pcbnew.B_Cu) and not p.IsOnLayer(pcbnew.F_Cu) else 0
            # ... as far as it is free: a lane that runs into another net's pad (a hand-placed part in front of the
            # pin) is no way out, and held as this pin's net it only walls off what passes there. (2026-11-27: the
            # modulator's supply pin 24, whose way out is by the chip's corner, kept a lane 1.9 mm straight north
            # through the row of the divider's pads in front of it; the BBIN node, whose three pads that row joins,
            # went round by the back, 8.0 mm and two vias where BBIP's is 2.2 mm.)
            near_l = [i for i in near_all if _in_box(R, i, (min(px, tip[0] + u[0] * lane) - 0.5, min(py, tip[1] + u[1] * lane) - 0.5,
                                                            max(px, tip[0] + u[0] * lane) + 0.5, max(py, tip[1] + u[1] * lane) + 0.5))]
            free = 0.0
            while free + 0.1 <= lane + 1e-9:
                q = (tip[0] + u[0] * (free + 0.1), tip[1] + u[1] * (free + 0.1))
                if not _clear(R, net, near_l, [q], PLAN_W / 2, (L,), need=0.1):
                    break
                free += 0.1
            if free < 0.35:
                continue
            end = (tip[0] + u[0] * free, tip[1] + u[1] * free)
            if not (0.5 < end[0] < F.L - 0.5 and 0.5 < end[1] < F.W - 0.5):
                continue
            it = R._item(net, ("seg", px, py, end[0], end[1], PLAN_W / 2), [L], what="lane")
            it.obj = None
            R.lanes.append(R.by_net[net][-1])
    return len(R.lanes)


def lift_lanes(R, only=None):
    """Take the lanes out (all of them, or those of the nets `only` says yes to)."""
    kept = []
    n = 0
    for i in getattr(R, "lanes", []):
        it = R.items[i]
        if only is not None and not only(it.net):
            kept.append(i)
            continue
        R._sub(it)
        it.stamp, it.cells, it.inner, it.what = {}, {}, {}, "dead"
        R.by_net[it.net].remove(i)
        n += 1
    R.lanes = kept
    return n


def fan_chips(R, board, kind):
    """A via beside each signal and rail pin of every chip whose pins are 0.8 mm apart or closer, and of the FMC
    connector (its pads are on the back): the connector first, then the chips with the most pins."""
    fps = []
    for fp in board.GetFootprints():
        pads = [p for p in fp.Pads() if p.GetNumber() and p.GetNet() and p.GetNetname()]
        # (four connected pads or more: an SC70's five pads are 0.65 mm apart like any other fine-pitch chip's, and
        # one of its five is often unconnected. Until 2026-11-27 this asked six, and a five-pin inverter's output pin,
        # with an escape lane and no via, was shut in by the latency lines that come up beside it: build/diagY1.)
        if len(pads) < 4:
            continue
        pos = [pcbnew.ToMM(p.GetPosition().x) + 1j * pcbnew.ToMM(p.GetPosition().y) for p in pads]
        near = min(abs(a - b) for i, a in enumerate(pos) for b in pos[i + 1:]) if len(pos) > 1 else 9
        ref = fp.GetReference()
        if ref == "J101" or near <= 0.81:
            fps.append((0 if ref == "J101" else 1, -len(pads), ref, pads))
    made = 0
    unfanned = []
    for _, _, ref, pads in sorted(fps):
        fp = board.FindFootprintByReference(ref)
        if ref != "J101":                              # a fine-pitch chip: the staggered pattern
            made += plan_fan(R, board, kind, fp, pads, unfanned)
            continue
        for p in pads:
            net = p.GetNetname()
            if net == "GND" or kind.get(net) == "rf" or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            if not R.unrouted(net):
                continue                          # a pair laid whole by gen/fastpath.py: its pad needs no via
            sz = p.GetSize(pcbnew.F_Cu)
            if pcbnew.ToMM(sz.x) > 1.4 and pcbnew.ToMM(sz.y) > 1.4:
                continue                          # an exposed pad: its vias are already in it
            made += R.fanout(net, pad_items={"%s.%s" % (ref, p.GetNumber())}, reach=2.0, width=0.15)
    # Every other chip's supply pins, whatever its pitch: a rail has to reach the supplies' layer, and a pin left to
    # the router has only the top to leave by (2026-11-27: a trigger translator's supply pin, between a pin of a
    # latency net and the driver that net runs to, was walled in by that net on every board routed with the latency
    # nets frozen).
    done = {ref for _, _, ref, _ in fps}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        pads = [p for p in fp.Pads() if p.GetNumber() and p.GetNet() and p.GetNetname()]
        if ref in done or not 3 <= len(pads) <= 80 or ref[0] in "JT":
            continue
        made += plan_fan(R, board, kind, fp, pads, unfanned, only=lambda n: kind.get(n) == "rail")
    if unfanned:
        print("   fan-out: %d pins found no via in the pattern: %s" % (len(unfanned), " ".join(unfanned)))
        for ln in WHY_UNFANNED:
            print("      no via: " + ln)
    if tally_in:
        print("   fan-out: %d pins given their via under the chip's body: %s" % (len(tally_in), " ".join(tally_in)))
    return made


def _gnd_via_fits(R, x, y):
    """Would a ground via at (x, y) clear every other net's copper on every layer, every other hole, every lane?"""
    k = R.g.k(x, y)
    # 0.56 mm between via centres: a via's pad 0.2 mm from another net's drill (0.225 + 0.2 + 0.125; on the 0.1 mm
    # grid a ground via came 0.54 mm from a comparator pair's via, 0.19 mm of hole clearance: build/fp2)
    if any(R.g.keep[L][k] for L in range(RR.NL)) or not _via_hole_ok(R, x, y, apart=0.56):
        return False
    lifted = R.lift_near("GND", x, y, 1.0)
    try:
        return all(not R.g.g[(L, "via")][k] for L in range(RR.NL))
    finally:
        R.drop_ids(lifted)


def paddle_rescue(R):
    """Ground vias in an exposed paddle the via grid left nearly empty, judged by exact geometry at the board's own
    clearance instead of by the grid's stamps: a hand-laid pair carries a 0.25 mm guard against other signals, and
    a ground via is not one (2026-12-01: the ADL5380's paddle, 1.2 W, had no via at all; its I pair runs on In2
    under the paddle's centre line, and the stamped guard covered every row the paddle has room for). Rows along
    the paddle's edges, then columns, at the makers' 0.635 mm pitch. Returns {ref: vias added}."""
    out = {}
    have = {r: (k, f) for r, k, f in getattr(R, "ep_report", [])}
    r = RT.VIA[0] / 2
    for net, shape, ref in R.eps:
        k, f = have.get(ref, (0, 0))
        if not ref.startswith("U") or (k > 0 and 2 * k >= f):      # chips only (a connector's launch pads have
            continue                                               # their own pattern), and only a paddle the grid
                                                                   # left with none, or under half its vias
        _, cx, cy, hw, hh, ang = shape
        box = (cx - hw - 1.0, cy - hh - 1.0, cx + hw + 1.0, cy + hh + 1.0)
        near = [i for i in range(len(R.items)) if _in_box(R, i, box)]
        got = []
        for off in (0.80, 0.75, 0.70):
            ey, ex = min(off, hh - r), min(off, hw - r)
            cand = [(cx + dx, cy + sy * ey) for sy in (-1, 1) for dx in (-0.635, 0.0, 0.635) if abs(dx) <= hw - r] + \
                   [(cx + sx * ex, cy + dy) for sx in (-1, 1) for dy in (-0.635, 0.0, 0.635) if abs(dy) <= hh - r]
            ok = []
            for (x, y) in cand:
                if any(math.hypot(x - a, y - b) < 0.6 for a, b in ok):
                    continue
                if R.g.novia[R.g.k(x, y)] or not _via_hole_ok(R, x, y, apart=0.56):
                    continue
                if _clear(R, net, near, [(x, y)], r, range(RR.NL), need=0.13):
                    ok.append((x, y))
            if len(ok) > len(got):
                got = ok
        for (x, y) in got:
            R.via(net, x, y)
        if got:
            out[ref] = len(got)
    return out


def pad_pairs(R, board, B):
    """Two pads of one net on opposite faces, joined after routing by one via between them with a stub from each
    (floorplan PAD_PAIRS). After routing, not with the planned copper: a via laid there moves the fan-out's choices,
    and a resume then meets the buses it keeps from the file (build/resumeB4e: 34 shorts). Returns how many."""
    import fastpath as FP
    n = 0
    for (ra, pa), (rb, pb) in getattr(F, "PAD_PAIRS", []):
        fa_, fb_ = board.FindFootprintByReference(ra), board.FindFootprintByReference(rb)
        qa, = [q for q in fa_.Pads() if q.GetNumber() == pa]
        qb, = [q for q in fb_.Pads() if q.GetNumber() == pb]
        net = qa.GetNetname()
        assert qb.GetNetname() == net, (ra, pa, rb, pb)
        (xa, ya), (xb, yb) = B(qa.GetPosition()), B(qb.GetPosition())
        fa = "B.Cu" if fa_.GetLayer() == pcbnew.B_Cu else "F.Cu"
        fb = "B.Cu" if fb_.GetLayer() == pcbnew.B_Cu else "F.Cu"
        La, Lb = (0 if fa == "F.Cu" else RR.NL - 1), (0 if fb == "F.Cu" else RR.NL - 1)
        mx, my = (xa + xb) / 2, (ya + yb) / 2
        near = [i for i in range(len(R.items)) if _in_box(R, i, (mx - 3, my - 3, mx + 3, my + 3))]
        r = RT.VIA[0] / 2
        best = None
        for d in (0.5, 0.65, 0.8, 1.0, 1.2, 1.5):
            for k in range(16):
                a_ = k * math.pi / 8
                x, y = round((mx + d * math.cos(a_)) / 0.05) * 0.05, round((my + d * math.sin(a_)) / 0.05) * 0.05
                sa = [(xa + (x - xa) * t / 8, ya + (y - ya) * t / 8) for t in range(9)]
                sb = [(xb + (x - xb) * t / 8, yb + (y - yb) * t / 8) for t in range(9)]
                if (_via_hole_ok(R, x, y, apart=0.5) and _clear(R, net, near, [(x, y)], r, range(RR.NL), need=0.13)
                        and _clear(R, net, near, sa, 0.075, [La], need=0.11)
                        and _clear(R, net, near, sb, 0.075, [Lb], need=0.11)):
                    best = (x, y)
                    break
            if best:
                break
        assert best, "no room for a via joining %s.%s and %s.%s" % (ra, pa, rb, pb)
        FP.track(R, net, fa, [(xa, ya), best], 0.15, guard=RR.CLEAR)
        FP.track(R, net, fb, [(xb, yb), best], 0.15, guard=RR.CLEAR)
        R.via(net, *best)
        n += 1
    return n


def connector_grounds(R, board):
    """A via in each of the FMC connector's ground pads (rev B). Until then the fan-out gave every signal pad of
    the connector a via and no ground pad one: a ground pin reached the planes through the back's fill and whatever
    stitching via stood nearest, up to 3.5 mm away (tools/pair_check.py, measuring from the comparator pairs' vias,
    found it). The board's vias are filled and capped, so the via stands in the pad. After the signal pads' vias,
    which have one place each. Where the grid refuses one, exact geometry at the board's own clearance decides, as in
    paddle_rescue(): a planned pair's 0.25 mm guard is against other signals, and a ground via is not one (D+2's input
    pairs run between the connector's columns to their pads, and the grid refused five pads beside them, build/d2r4).
    Returns (made, the pads where one did not fit)."""
    fp = board.FindFootprintByReference("J101")
    made, miss = 0, []
    r = RT.VIA[0] / 2
    for p in fp.Pads():
        if p.GetNetname() != "GND" or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            continue
        x, y = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
        k = R.g.k(x, y)
        ok = _gnd_via_fits(R, x, y)
        # (not the grid's no-via cells: every pad bans vias in itself, this one too, and the via is meant in it)
        if not ok and not any(R.g.keep[L][k] for L in range(RR.NL)) and _via_hole_ok(R, x, y, apart=0.56):
            near = [i for i in range(len(R.items)) if _in_box(R, i, (x - 1.5, y - 1.5, x + 1.5, y + 1.5))]
            ok = _clear(R, "GND", near, [(x, y)], r, range(RR.NL), need=CONNECTOR_GND_NEED)
        if ok:
            R.via("GND", x, y)
            made += 1
        else:
            miss.append(p.GetNumber())
            if os.environ.get("COSTASLINK_CG_DEBUG"):
                near = [i for i in range(len(R.items)) if _in_box(R, i, (x - 1.5, y - 1.5, x + 1.5, y + 1.5))]
                why = ["keep on %s" % ",".join(str(L) for L in range(RR.NL) if R.g.keep[L][k])] \
                    if any(R.g.keep[L][k] for L in range(RR.NL)) else []
                why += ["no-via cell"] if R.g.novia[k] else []
                why += ["a hole within 0.56 mm"] if not _via_hole_ok(R, x, y, apart=0.56) else []
                for need_ in (0.13, 0.09):
                    if not _clear(R, "GND", near, [(x, y)], r, range(RR.NL), need=need_):
                        bad = [R.items[i].net for i in near if R.items[i].net != "GND" and R.items[i].what != "dead"
                               and not _clear(R, "GND", [i], [(x, y)], r, range(RR.NL), need=need_)]
                        why.append("within %.2f mm of %s" % (need_, " ".join(sorted(set(bad)))))
                print("   connector ground %s (%.3f, %.3f): %s" % (p.GetNumber(), x, y, "; ".join(why)))
    return made, miss


CONNECTOR_GND_NEED = 0.13       # (tools/one_pair.py holds the connector's ground vias this far from a planned pair)


def _pair_nets(R):
    """The nets laid as pairs: the model's (tools/pair_check.py judges those), the demodulator's and the ADC's inputs."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    model_pairs = json.load(open(os.path.join(root, "build", "board_input.json")))["pairs"]
    return ({n for pr in model_pairs for n in pr[1:]}
            | {"DEM_IHI", "DEM_ILO", "DEM_QHI", "DEM_QLO", "ADC_AP", "ADC_AN", "ADC_BP", "ADC_BN"}) & set(R.by_net)


def _return_nets(R):
    """The pairs, and every RF and fast net (rev B: CLAUDE_PCB.md asks a ground via within about 1.5 mm of every
    layer change of a fast or RF line, not only of the pairs'; the audit found 34 of 79 such vias without one)."""
    return _pair_nets(R) | {n for n in R.by_net if n in RF_NETS or is_fast(n)}


def return_vias(R, pair_nets, want=1.5, ring=(0.75, 0.9, 1.05, 1.2, 1.35, 1.5, 1.8, 2.1, 2.4), at=None):
    """A ground via within `want` mm of every via of a pair (rev B): where a pair changes layer its common-mode
    return changes plane, and the planes meet only at a ground via. After routing, so it takes no net's place:
    for each such via with no ground via that near, the nearest free spot on rings round it. `at`: only the vias
    standing there. Returns (made, the vias still without one)."""
    gnd = [(it.seg[1], it.seg[2]) for it in R.items if getattr(it, "seg", None) and it.seg[0] == "via" and it.net == "GND"]
    made, left = 0, []
    for net in sorted(pair_nets):
        for i in R.by_net.get(net, []):
            it = R.items[i]
            sh = getattr(it, "seg", None)
            if not sh or sh[0] != "via":
                continue
            x, y = sh[1], sh[2]
            if at is not None and not any(math.hypot(x - ax, y - ay) < 1e-3 for ax, ay in at):
                continue
            if any(math.hypot(x - gx, y - gy) <= want for gx, gy in gnd):
                continue
            done = False
            box = (x - want - 1.0, y - want - 1.0, x + want + 1.0, y + want + 1.0)
            near = [k for k in range(len(R.items)) if _in_box(R, k, box)]
            for r in ring:
                if r > want and net in RF_NETS:
                    break                               # an RF net's via wants its ground within 1.5 mm or none here
                for j in range(24):
                    a = j * math.pi / 12
                    vx, vy = round((x + r * math.cos(a)) / 0.05) * 0.05, round((y + r * math.sin(a)) / 0.05) * 0.05
                    if not (1.0 < vx < F.L - 1.0 and 1.0 < vy < F.W - 1.0) or not _gnd_via_fits(R, vx, vy):
                        continue
                    # ... and by exact geometry at each net's own clearance: the grid's stamps are good to its
                    # 0.1 mm pitch, and an RF line asks 0.2 mm (build/fp7: two such vias 0.175 mm from their lines)
                    if not _clear(R, "GND", near, [(vx, vy)], RT.VIA[0] / 2, range(RR.NL), need=0.13):
                        continue
                    R.via("GND", vx, vy)
                    gnd.append((vx, vy))
                    made += 1
                    done = True
                    break
                if done:
                    break
            if not done:
                left.append("%s (%.1f, %.1f)" % (net, x, y))
    return made, left


def widen_rf(R, nets):
    """Every routed run of a 50 ohm net on the top that is narrower than RF_W widened to it where exact geometry finds
    the room (d2r3: the router closed TXDET_IN's and REFIN_TAP's last gaps to their vias at its 0.10 mm fallback and
    tools/rf_width.py failed the board; widened by hand they passed DRC. The grid's own test, Router.fatten, found no
    room for them: at a 0.1 mm pitch it is conservative by up to half a cell, and 0.2 mm is the RF clearance). A
    planned run (a neck at a fine-pitch pin) stays as drawn; the pairs and the detectors' inputs are narrower by
    design. Returns (runs widened, runs 0.6 mm or longer still narrower)."""
    done = left = 0
    for net in sorted(nets):
        if RF_PAIRED.search(net) or net in RF_NARROW:
            continue
        for i in list(R.by_net.get(net, [])):
            it = R.items[i]
            if it.what != "track" or not it.seg or not getattr(it, "routed", False):
                continue
            L, a, b, w = it.seg
            n_ = math.hypot(b[0] - a[0], b[1] - a[1])
            if L != 0 or w >= RF_W - 0.01 or n_ < 1e-3:
                continue
            box = (min(a[0], b[0]) - 1.0, min(a[1], b[1]) - 1.0, max(a[0], b[0]) + 1.0, max(a[1], b[1]) + 1.0)
            near = [k for k in range(len(R.items)) if k != i and _in_box(R, k, box)]
            m = max(2, int(n_ / 0.04))
            run = [(a[0] + (b[0] - a[0]) * t / m, a[1] + (b[1] - a[1]) * t / m) for t in range(m + 1)]
            if _clear(R, net, near, run, RF_W / 2, (0,), need=0.2):
                R._kill(i)
                R.track(net, 0, a, b, RF_W)
                R.items[-1].routed = True
                done += 1
            elif n_ > 0.6:
                left += 1
    return done, left


def stitch(R, pitch=2.0):
    """Ground vias on a grid wherever one fits on every layer (CLAUDE_PCB.md section 5: fill unused area with ground on
    every layer and stitch the layers together; a fill no via reaches is an island)."""
    made = 0
    y = 1.2
    while y < F.W - 1.0:
        x = 1.2
        while x < F.L - 1.0:
            k = R.g.k(x, y)
            if not R.g.novia[k] and all(not R.g.g[(L, "via")][k] for L in range(RR.NL)) and \
                    not any(R.g.keep[L][k] for L in range(RR.NL)) and not any(
                        abs(x - fx) < 2.0 and abs(y - fy) < 2.0 for fx, fy in F.FIDUCIALS + F.FIDUCIALS_B):
                R.via("GND", x, y)
                made += 1
            x += pitch
        y += pitch
    return made




def power_islands(R, board, kind, B, step=0.5, reach=4.0):
    """In3 as the power layer: each 0.5 mm square within `reach` of a rail's pads belongs to the rail of the nearest
    pad; each rail's squares, merged (pcbnew's polygon union) and shrunk 0.15 mm, are its islands, each a pour of its
    own that the rail's vias drop into (routing.PLANES). The switchers' buses stay tracks; ground fills the rest."""
    pads = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            n = p.GetNetname()
            if n and kind.get(n) == "rail" and n not in BUSES:
                x, y = B(p.GetPosition())
                pads.append((x, y, n))
    cnt = {}
    for x, y, n in pads:
        cnt[n] = cnt.get(n, 0) + 1
    pads = [t for t in pads if cnt[t[2]] >= 3]
    bucket = {}
    for t in pads:
        bucket.setdefault((int(t[0] // reach), int(t[1] // reach)), []).append(t)
    own = {}
    ny, nx = int(F.W / step), int(F.L / step)
    for j in range(ny):
        y = (j + 0.5) * step
        if y < 0.8 or y > F.W - 0.8:
            continue
        for i in range(nx):
            x = (i + 0.5) * step
            if x < 0.8 or x > F.L - 0.8:
                continue
            bi, bj = int(x // reach), int(y // reach)
            best, bn = reach, None
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    for px, py, n in bucket.get((bi + di, bj + dj), ()):
                        d = math.hypot(px - x, py - y)
                        if d < best:
                            best, bn = d, n
            if bn:
                own[(i, j)] = bn
    mm = pcbnew.FromMM
    islands = {}
    for net in sorted({n for n in own.values()}):
        ps = pcbnew.SHAPE_POLY_SET()
        for j in range(ny):                       # runs of squares along each row
            i = 0
            while i < nx:
                if own.get((i, j)) != net:
                    i += 1
                    continue
                k = i
                while own.get((k + 1, j)) == net:
                    k += 1
                x0, x1, y0, y1 = i * step - 0.01, (k + 1) * step + 0.01, j * step - 0.01, (j + 1) * step + 0.01
                ps.NewOutline()
                for (x, y) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                    ps.Append(mm(x), mm(y))
                i = k + 1
        try:
            ps.Simplify()
        except TypeError:
            ps.Simplify(pcbnew.SHAPE_POLY_SET.PM_FAST)
        try:
            ps.Deflate(mm(0.16), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.01))
        except Exception:
            ps.Deflate(mm(0.16), 8)
        polys = []
        for o in range(ps.OutlineCount()):
            ol = ps.COutline(o)
            pts = [B(ol.CPoint(q)) for q in range(ol.PointCount())]
            area = abs(sum(pts[q][0] * pts[q - 1][1] - pts[q - 1][0] * pts[q][1] for q in range(len(pts)))) / 2
            if area < 2.0:                         # a sliver is no island
                continue
            holes = []
            for h in range(ps.HoleCount(o)):
                hl = ps.CHole(o, h)
                holes.append([B(hl.CPoint(q)) for q in range(hl.PointCount())])
            polys.append(RT.Holed(pts, holes) if holes else pts)
        islands[net] = polys
    RT.PLANES.clear()
    RT.PLANES["GND"] = None
    RT.PLANE_GROUP.clear()
    R.__dict__.pop("_onpl", None)
    made = 0
    for pri, (net, polys) in enumerate(sorted(islands.items())):
        for poly in polys:
            plist = RT.PLANES.setdefault(net, [])
            gid = len(plist)
            plist.append(poly)
            RT.PLANE_GROUP.setdefault(net, []).append(gid)
            R.zone(net, pcbnew.In3_Cu, poly, priority=10 + pri, clearance=0.2, min_width=0.25, item=True,
                   connect="solid", name="%s In3 %d" % (net, gid), block_vias=False, pour=gid + 1)
            made += 1
    return made, sorted(islands)


LAUNCH_R = 2.0          # mm: an SMA centre pin's antipad on In1 to In4 and B.Cu (sim/launch: updated from the solve)
FENCE_PITCH = 1.2       # mm between a 50 ohm line's fence vias (CLAUDE_PCB.md section 14: a via within lambda/20)


def launches(R, board, B):
    """Each SMA's centre pin: no other net's track or via within LAUNCH_R on In2, B.Cu and In3, and a rule area that
    keeps every fill off it on In1 to In4 and B.Cu (the antipad: the coax through the board, sim/launch)."""
    n = 0
    for fp in board.GetFootprints():
        # (an SMA jack, not the DO-214AC diode package of the same name: until 2026-11-27 the DC jack's diode D350
        # was given a jack's 4 mm antipad through every inner layer and the back, and a bus capacitor beside it on
        # the back could not be reached)
        if "SMA" not in fp.GetFPIDAsString() or "D_SMA" in fp.GetFPIDAsString():
            continue
        if "EndLaunch" in fp.GetFPIDAsString():
            n += end_launch(R, board, B, fp)
            continue
        for p in fp.Pads():
            if p.GetNumber() != "1":
                continue
            x, y = B(p.GetPosition())
            r = LAUNCH_R
            R.keepout(x - r, y - r, x + r, y + r, list(range(1, RR.NL)), via=True)
            z = pcbnew.ZONE(board)
            z.SetIsRuleArea(True)
            z.SetDoNotAllowZoneFills(True)
            z.SetDoNotAllowTracks(False)
            z.SetDoNotAllowVias(False)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowFootprints(False)
            ls = pcbnew.LSET()
            for L in [RT._ID[n] for n in ST.INNER] + [pcbnew.B_Cu]:
                ls.AddLayer(L)
            z.SetLayerSet(ls)
            ol = z.Outline()
            ol.NewOutline()
            for k in range(48):
                a = 2 * math.pi * k / 48
                ol.Append(pcbnew.FromMM(x + r * math.cos(a)), pcbnew.FromMM(y + r * math.sin(a)))
            z.SetZoneName("antipad " + fp.GetReference())
            board.Add(z)
            n += 1
    return n


def end_launch(R, board, B, fp):
    """An end-launch jack's launch, as sim/launch/endlaunch.py solved it (gen/launch_geom.py): the top pour kept off a
    tapered clearance round the centre pad (the maker's 1.27 mm beside it, narrowing to the line's 0.25 mm over the
    taper); the planes in LG.VOID_LAYERS voided under the pad, no other net's track or via there; the taper itself, a
    zone of the pad's net from 1.50 mm to the 0.30 mm line, and a stub of the line for the router to meet; ground vias
    down each ground pad, joining the top and bottom pads to every plane."""
    import launch_geom as LG
    ox, oy = B(fp.GetPosition())
    th = math.radians(fp.GetOrientationDegrees())

    def T(lx, ly):                                 # the footprint's frame to the board's (y down, KiCad's turn)
        return (ox + lx * math.cos(th) + ly * math.sin(th), oy - lx * math.sin(th) + ly * math.cos(th))
    net = next(p.GetNetname() for p in fp.Pads() if p.GetNumber() == "1")
    x_pad, x_tap = -LG.PAD_LEN, -(LG.PAD_LEN + LG.TAPER)
    hw0, hw1 = LG.PAD_W / 2 + LG.GAP_PAD, RF_W / 2 + RF_GAP

    def rule_area(layers, pts, name, tracks=False, vias=False):
        z = pcbnew.ZONE(board)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowTracks(tracks)
        z.SetDoNotAllowVias(vias)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET()
        for L in layers:
            ls.AddLayer(L)
        z.SetLayerSet(ls)
        ol = z.Outline()
        ol.NewOutline()
        for (lx, ly) in pts:
            x, y = T(lx, ly)
            ol.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
        z.SetZoneName(name)
        board.Add(z)
    ref = fp.GetReference()
    clear = [(0.0, -hw0), (x_pad, -hw0), (x_tap, -hw1), (x_tap, hw1), (x_pad, hw0), (0.0, hw0)]
    rule_area([pcbnew.F_Cu], clear, "launch clearance " + ref)
    void = [(0.0, -LG.VOID_W / 2), (-LG.VOID_LEN, -LG.VOID_W / 2), (-LG.VOID_LEN, LG.VOID_W / 2), (0.0, LG.VOID_W / 2)]
    launch_voids(board, fp)
    # the router: other nets off the clearance on the top, off the void on the router's inner layers, no via in it
    xs = [T(*q)[0] for q in clear + void]
    ys = [T(*q)[1] for q in clear + void]
    ridx = {n: i for i, n in enumerate(ST.ROUTE) if n.startswith("In")}
    R.keepout(min(xs), min(ys), max(xs), max(ys), [ridx[l] for l in LG.VOID_LAYERS if l in ridx], via=True)
    # the taper, a filled copper polygon of the pad's net (not a zone: the clearance rule area above forbids zone fills
    # on the top over the whole launch, the taper's own included, and a zone there stays empty: both antenna jacks
    # were open on the boards of 2026-11-26), and the line's first 0.3 mm
    taper = [(x_pad + 0.05, -LG.PAD_W / 2), (x_tap, -RF_W / 2), (x_tap, RF_W / 2), (x_pad + 0.05, LG.PAD_W / 2)]
    taper_copper(board, net, [T(*q) for q in taper])
    R._poly_item(net, RT.LIDX[pcbnew.F_Cu], [T(*q) for q in taper])
    R.track(net, 0, T(x_tap + 0.05, 0.0), T(x_tap - LG.STUB, 0.0), RF_W)
    # ground vias down each ground pad
    for sy in (-1, 1):
        for gx in LG.GND_VIAS_X:
            R.via("GND", *T(-gx, sy * LG.PITCH))
    return 1


def launch_voids(board, fp):
    """The planes' void under an end launch's centre pad: one rule area on every layer whose void begins at the board's
    edge, and one on each layer that keeps a strip of ground there (LG.STRIP_TO). Shared with tools/post_fixups.py,
    which draws them again on a routed board. Returns how many areas it drew."""
    import launch_geom as LG
    o, th = fp.GetPosition(), math.radians(fp.GetOrientationDegrees())
    starts = {}
    for layer in LG.VOID_LAYERS:
        starts.setdefault(LG.STRIP_TO.get(layer, 0.0), []).append(layer)
    for x0, layers in sorted(starts.items()):
        z = pcbnew.ZONE(board)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET()
        for layer in layers:
            ls.AddLayer(board.GetLayerID(layer))
        z.SetLayerSet(ls)
        ol = z.Outline()
        ol.NewOutline()
        for lx, ly in [(-x0, -LG.VOID_W / 2), (-LG.VOID_LEN, -LG.VOID_W / 2), (-LG.VOID_LEN, LG.VOID_W / 2),
                       (-x0, LG.VOID_W / 2)]:
            ol.Append(o.x + pcbnew.FromMM(lx * math.cos(th) + ly * math.sin(th)),
                      o.y + pcbnew.FromMM(ly * math.cos(th) - lx * math.sin(th)))
        z.SetZoneName("launch void %s%s" % (fp.GetReference(), "" if not x0 else " from %.2f" % x0))
        board.Add(z)
    return len(starts)


def taper_copper(board, net, pts):
    """A filled polygon of copper on the top, of the net named, through the board points pts (mm). Shared with
    tools/post_fixups.py, which turns a routed board's launch-taper zones into these."""
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_POLY)
    s.SetLayer(pcbnew.F_Cu)
    s.SetFilled(True)
    s.SetWidth(0)
    ps = s.GetPolyShape()
    ps.NewOutline()
    for x, y in pts:
        ps.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    s.SetNet(board.FindNet(net))
    board.Add(s)
    return s


def shunt_ground_vias(R, board, kind):
    """Every part with one pad on a 50 ohm net and the other on ground: a ground via touching that pad (CLAUDE_PCB.md
    section 14: a shunt part's ground return is part of its value), before the general ground fan-out."""
    items = set()
    for fp in board.GetFootprints():
        nets = {p.GetNumber(): p.GetNetname() for p in fp.Pads() if p.GetNumber()}
        if len(nets) == 2 and "GND" in nets.values() and any(kind.get(n) == "rf" for n in nets.values()):
            items |= {"%s.%s" % (fp.GetReference(), k) for k, v in nets.items() if v == "GND"}
    return R.fanout("GND", pad_items=items, reach=1.2, width=0.3) if items else 0


def fences(R, board, kind, B):
    """Ground vias along both sides of every 50 ohm track on the top, FENCE_PITCH apart, just outside the CPWG gap."""
    made = 0
    off = RF_W / 2 + RF_GAP + RT.VIA[0] / 2 + 0.05
    for t in list(board.GetTracks()):
        if t.GetClass() != "PCB_TRACK" or t.GetLayer() != pcbnew.F_Cu or kind.get(t.GetNetname()) != "rf":
            continue
        if t.GetNetname() in PULSE_NETS:               # pulses and references under 1 GHz: 50 ohm lines, no fence
            continue
        (x0, y0), (x1, y1) = B(t.GetStart()), B(t.GetEnd())
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 0.6:
            continue
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        k = 0
        while k * FENCE_PITCH <= L:
            cx, cy = x0 + ux * k * FENCE_PITCH, y0 + uy * k * FENCE_PITCH
            for sgn in (1, -1):
                q = (cx - uy * off * sgn, cy + ux * off * sgn)
                if not (0.8 < q[0] < F.L - 0.8 and 0.8 < q[1] < F.W - 0.8):
                    continue
                box = (q[0] - 1.0, q[1] - 1.0, q[0] + 1.0, q[1] + 1.0)
                near = [i for i in range(len(R.items)) if _in_box(R, i, box)]
                if _via_hole_ok(R, *q) and _clear(R, "GND", near, [q], RT.VIA[0] / 2, range(RR.NL)):
                    R.via("GND", *q)
                    made += 1
            k += 1
    return made


def negotiate(R, nets, kind, say, iters=None):
    """Negotiated congestion (router.Grid.nc_init): every rail and signal net routed with the router's own copper soft,
    then the nets that share cells ripped up and routed again at a higher price, the shared cells' history raised,
    until no two nets share a cell or the rounds run out; the copper is then made hard and whatever still conflicts
    is ripped for the hard passes that follow."""
    iters = iters or int(os.environ.get("COSTASLINK_NC_ITERS", "12"))
    t_nc = time.time()
    R.g.nc_init()
    rails = sorted([n for n in nets if kind[n] == "rail" and R.unrouted(n)], key=lambda n: span(R, n))
    sigs = sorted([n for n in nets if kind[n] == "sig" and R.unrouted(n)], key=lambda n: span(R, n))
    # the latency legs first, so that the direct paths are theirs (netclass.FAST_PATTERNS); the synthesizers' loop-filter
    # nodes before the other signals, so that the logic lines' halo keeps off their copper and not they off the logic's
    # (2026-12-10, build/capF6: CP_TX, a 12 mm span routed in span order, found MISO_M laid under its filter on In5 and
    # no place within its halo for a via; it was left in pieces)
    work = [n for n in sigs if is_fast(n)] + rails + [n for n in sigs if NC.is_loop_node(n) and not is_fast(n)] + \
        [n for n in sigs if not is_fast(n) and not NC.is_loop_node(n)]
    for it in range(iters):
        t1 = time.time()
        for net in work:
            if not R.unrouted(net):
                continue
            if kind[net] == "rail":
                take(R, net, rail_w(net), layer_cost=INNER, max_pop=300000, bbox_margin=12.0)
            else:
                take(R, net, sig_spec(net)[0], layer_cost=sig_spec(net)[1], max_pop=300000, bbox_margin=15.0)
        bad, cells = R.nc_conflicts()
        left = sum(1 for n in rails + sigs if R.unrouted(n))
        say("   negotiation %d: price %.2f, %d nets share %d cells, %d in pieces (%.0f s)" % (
            it + 1, R.g.pres, len(bad), len(cells), left, time.time() - t1))
        if not bad:
            break
        # a wall-clock budget, so the hard passes that follow always get their turn (a run its timeout kills saves
        # nothing), and a stop when a round no longer takes a tenth off the shared cells
        hist_cells = getattr(R, "_nc_cells", [])
        hist_cells.append(len(cells))
        R._nc_cells = hist_cells
        if time.time() - t_nc > float(os.environ.get("COSTASLINK_NC_BUDGET", "14000")):
            say("   negotiation: out of its time budget")
            break
        if len(hist_cells) >= 4 and hist_cells[-1] > 0.9 * hist_cells[-2] and hist_cells[-2] > 0.9 * hist_cells[-3]:
            say("   negotiation: no longer converging")
            break
        for (L, k) in cells:
            R.g.hist[L][k] += 1.0
        for net in bad:
            R.rip(net)
        R.g.pres *= 1.7
        work = sorted(bad, key=lambda n: (not is_fast(n), not NC.is_loop_node(n), span(R, n))) + \
            [n for n in rails + sigs if n not in bad and R.unrouted(n)]
    bad, _ = R.nc_conflicts()
    for net in bad:
        R.rip(net)
    R.nc_harden()
    say("copper: negotiation done; %d nets still sharing cells ripped for the hard passes" % len(bad))


def ground_leftovers(R, reach=6.0):
    """The ground pads no via and no track of ground reaches, joined to the nearest ground copper by a 0.15 mm track
    (a via where it must). Every ground pad is given a via beside it before the routing, or a tie to its chip's
    exposed pad, where one fits; a pad that got neither was left to the top or bottom fill, and where the routing
    then cut that fill into an island the pad joined nothing (2026-11-27: three such on build/trialX5, DRC's
    "unconnected" between two ground zones; a chip's ground pin among them). Returns (joined, the pads still alone)."""
    groups = R.groups("GND")
    if len(groups) < 2:
        return 0, []
    main = max(groups, key=len)
    joined, left = 0, []
    for g in groups:
        if g is main:
            continue
        pads = [i for i in g if "." in R.items[i].what and R.items[i].what not in ("track", "via")]
        if not pads or any(R.items[i].what in ("via",) for i in g):
            continue
        b = R._bbox(R.items[pads[0]])
        if b is None:
            continue
        box = (b[0] - reach, b[1] - reach, b[2] + reach, b[3] + reach)
        near = [i for i in main if _in_box(R, i, box)]
        ok = False
        if near:
            n0 = len(R.failed)
            ok = R.route_between("GND", g, near, 0.15, layer_cost=ANY, max_pop=60000, margin=1.5) or \
                R.route_between("GND", g, near, 0.15, layer_cost=ANY, max_pop=200000, margin=4.0)
            R.failed = R.failed[:n0]
        if ok:
            joined += 1
        else:
            left.append(R.items[pads[0]].what)
    return joined, left


def resume_from(R, path, nets, kind):
    """The routes of an earlier run on this placement, read back from its saved board: COSTASLINK_RESUME=<board>.
    A full route takes two hours and a quarter; when it ends with one net in pieces, or a part has to move a
    millimetre, this brings the router back to that board's state in the six minutes the planned copper and the
    latency nets take, so that the rip-up pass (or a change to it) can be tried on what is left.

    Run with the settings of the first run. The planned copper, the 50 ohm lines and the latency nets are laid
    again, the same way (the code has no random step: the latency pairs of build/resumeX5a came out to the last via
    as build/trialX5's). Every other rail and signal, the buses and the short joins among them, then loses what the
    router laid for it here and gets what the saved board has beyond the planned copper: the first run's rip-up pass
    may have laid any of them again somewhere else. (2026-11-27, the first try kept the buses and the nets already
    whole as laid here: 85 shorts against the routes taken from the file.) The tidy pass adds short segments and
    removes unused vias and stubs and changes nothing else, so every track it left is one laid here or one to take.

    Then each net taken is checked against what stands on the board now: where the centre line of one of its tracks,
    or a via, lies inside another net's clearance (a part that was moved, a pad that changed its net), those tracks
    and vias are taken out and the router joins what is left (since 2026-12-08; a net with more than a quarter of its
    copper hit, or every such net with COSTASLINK_RESUME_WHOLE=1, is taken out whole and routed again, as before). The
    buses stay as the planned stage lays them here (since 2026-12-08; see moved_bus below).

    The saved board must be a route as gen/board.py wrote it, not one tools/final_checks.py has been over:
    tools/rail_pours.py and tools/widen_heavy.py change the supplies' copper on In4 after routing (2026-12-08, Prompt
    63: four resumes from the shipped board, build/fanR1 to fanR4, each ended with nets in pieces or shorts).

    For the same placement. On a changed one it is no substitute for a route (build/resumeX5c, 57 parts moved: 126
    nets routed again on a full board, three left in pieces, and 22 shorts where a bus kept from the file met a
    latency line laid afresh).
    Returns (nets taken, tracks and vias taken, nets routed again)."""
    old = pcbnew.LoadBoard(path)
    mmv = pcbnew.ToMM
    r3 = lambda v: round(v, 3)                                               # noqa: E731
    todo = [n for n in nets if n != "GND" and kind[n] in ("sig", "rail") and n not in FROZEN]
    rails = sorted([n for n in todo if kind[n] == "rail"], key=lambda n: span(R, n))
    sigs = sorted([n for n in todo if kind[n] == "sig"], key=lambda n: span(R, n))
    for net in [n for n in sigs if is_fast(n)] + rails + [n for n in sigs if not is_fast(n)]:
        if net not in SPEC:
            SPEC[net] = (rail_w(net), dict(layer_cost=INNER, max_pop=300000, bbox_margin=12.0)) if kind[net] == "rail" \
                else (sig_spec(net)[0], dict(layer_cost=sig_spec(net)[1], max_pop=300000, bbox_margin=15.0))
            ORDER.append(net)
    # A net whose pads are no longer where the saved board has them (a part moved, added or taken out since): with
    # half of its pads or more changed, or any of at most three, nothing is taken and it is routed afresh; otherwise
    # its routes are taken and the moved pad is joined to them by the pass that follows (the old pad's stub is the
    # tidy pass's to remove). The buses always keep theirs.
    cur, was = {}, {}
    for fp in R.board.GetFootprints():
        for p in fp.Pads():
            if p.GetNumber() and p.GetNetname():
                q = p.GetPosition()
                cur[(fp.GetReference(), p.GetNumber())] = (r3(mmv(q.x)), r3(mmv(q.y)), p.GetNetname())
    for fp in old.GetFootprints():
        for p in fp.Pads():
            if p.GetNumber() and p.GetNetname():
                q = p.GetPosition()
                was[(fp.GetReference(), p.GetNumber())] = (r3(mmv(q.x)), r3(mmv(q.y)), p.GetNetname())
    npads, nchanged = {}, {}
    for k, v in cur.items():
        npads[v[2]] = npads.get(v[2], 0) + 1
        if was.get(k) != v:
            nchanged[v[2]] = nchanged.get(v[2], 0) + 1
    for k, v in was.items():
        if cur.get(k) != v and v[2] in npads:
            nchanged[v[2]] = max(nchanged.get(v[2], 0), 1)
    fresh = {n for n, c in nchanged.items() if n not in BUSES and (2 * c >= npads.get(n, 0) or npads.get(n, 0) <= 3)}
    # A bus with a pad that moved stays as the planned stage has just laid it, whole, with the fan-out and the ground
    # vias planned round it; the saved board's bus runs to where the pad was. (2026-11-27, build/resumeY2c: a
    # regulator and its bead moved 2.5 mm, the saved 3.8 V bus was put back, and eight of the new ground vias stood
    # on it.) What was routed round the old bus and now meets the new one is found by the check below.
    # (2026-12-08, Prompt 63) Every bus now stays as the planned stage has just laid it, its pads moved or not: with
    # parts moved near a bus whose own pads stayed, the planned stage lays it (and the fan-out and ground vias round
    # it) a little differently, and the saved copy put back over that crossed the 3.8 V and 5.5 V buses on In4 and
    # stood on other nets' vias (build/fanR2, build/fanR3: 30 shorts). On an unchanged placement the two copies are
    # the same, so nothing is lost.
    moved_bus = set(BUSES)
    todo = [n for n in todo if n not in moved_bus]
    have = {}
    for net in todo:
        R.rip(net)
        if net in fresh:
            continue
        hs = have.setdefault(net, set())
        for i in R.by_net.get(net, []):
            it = R.items[i]
            if it.what == "dead" or not it.seg:
                continue
            if it.seg[0] == "via":
                hs.add(("via", r3(it.seg[1]), r3(it.seg[2])))
            else:
                L, pa, pb, _ = it.seg
                hs.add((L,) + tuple(sorted([(r3(pa[0]), r3(pa[1])), (r3(pb[0]), r3(pb[1]))])))
    add = {}
    for t in old.GetTracks():
        net = t.GetNetname()
        if net not in have:
            continue
        if t.GetClass() == "PCB_VIA":
            q = t.GetPosition()
            seg = ("via", mmv(q.x), mmv(q.y))
            key = ("via", r3(seg[1]), r3(seg[2]))
        else:
            L = RT.LIDX.get(t.GetLayer())
            if L is None:
                continue
            q0, q1 = t.GetStart(), t.GetEnd()
            pa, pb = (mmv(q0.x), mmv(q0.y)), (mmv(q1.x), mmv(q1.y))
            seg = (L, pa, pb, mmv(t.GetWidth()))
            key = (L,) + tuple(sorted([(r3(pa[0]), r3(pa[1])), (r3(pb[0]), r3(pb[1]))]))
        if key in have[net]:
            continue
        if seg[0] != "via":
            # a shorter copy of a stub laid here again (the tidy pass trims a planned stub whose via it removed):
            # both ends on one of the net's tracks on that layer
            inside = False
            for i in R.by_net.get(net, []):
                it = R.items[i]
                if it.what == "dead" or not it.seg or it.seg[0] == "via" or it.seg[0] != seg[0]:
                    continue
                _, qa, qb, qw = it.seg
                if all(RT.pt_seg(q, qa, qb) <= max(0.002, (qw - seg[3]) / 2.0 + 0.002) for q in (seg[1], seg[2])):
                    inside = True
                    break
            if inside:
                continue
        have[net].add(key)
        add.setdefault(net, []).append(seg)
    for net, segs in add.items():
        R.restore(net, segs)
    # what no longer fits the board as it now is
    g = R.g
    again = []
    hits = {}
    for net in add:
        if net in BUSES:
            continue
        ids = [i for i in R.by_net.get(net, []) if R.items[i].routed and R.items[i].what != "dead"]
        R.lift(net)
        try:
            hit = []
            for i in ids:
                it = R.items[i]
                sh = it.shape
                if sh[0] == "seg":
                    # (a wide track's neck at its via, 0.45 mm, is judged as the via it lies in, as routing.lay does)
                    cls = "via" if abs(2 * sh[5] - RT.VIA[0]) < 1e-6 else RR.width_class(2 * sh[5])
                    cen = g.shape_cells(("seg", sh[1], sh[2], sh[3], sh[4], 0.0), 0.036)
                    lays = list(it.cells)
                else:
                    cls = "via"
                    cen = g.shape_cells(("disc", sh[1], sh[2], 0.0), 0.0)
                    lays = list(range(RR.NL))
                if any(g.g[(L, cls)][k] for L in lays for k in cen):
                    hit.append(i)
        finally:
            R.drop(net)
        if hit:
            again.append(net)
            hits[net] = (hit, len(ids))
    # (2026-12-08, Prompt 63) Only the tracks and vias that no longer fit are taken out, and the router joins what is
    # left; a net with more than a quarter of its copper hit is taken out whole, as before. Taking a whole net out for
    # one track that a moved part now crosses had left 3V3_D in pieces: its every track went, and the pass that
    # followed could not reach two expander pins in pockets the first route had threaded (build/fanR1).
    whole = os.environ.get("COSTASLINK_RESUME_WHOLE") == "1"
    for net in again:
        hit, n = hits[net]
        if whole or 4 * len(hit) > n:
            R.rip(net)
        else:
            for i in hit:
                R._kill(i)
    redo = [n for n in todo if (n in fresh or n in again) and R.unrouted(n)]
    for net in sorted(redo, key=lambda n: (not is_fast(n), span(R, n))):
        widths, kw = SPEC[net]
        take(R, net, widths, **kw)
    resume_from.fresh = sorted(n for n in fresh if n in todo)
    resume_from.patched = sorted(n for n in nchanged if n in have and n not in fresh)
    return len(add), sum(len(v) for v in add.values()), again


def ground_fills(R):
    """GND solid on the ground planes (gen/stack.py); fills on the other layers, every pad joined solidly but the back's
    (CLAUDE_PCB.md section 14: thermal spokes are inductors at 5.8 GHz)."""
    whole = [(0, 0), (F.L, 0), (F.L, F.W), (0, F.W)]
    for n in ST.GROUND:
        R.zone("GND", RT._ID[n], whole, clearance=0.2, min_width=0.2, item=False, name="GND plane " + n[:-3], connect="solid")
    for n in ST.FILLS:
        if n == "F.Cu":
            R.zone("GND", pcbnew.F_Cu, whole, clearance=RF_GAP, min_width=0.25, item=False, name="GND top", connect="solid")
        elif n == "B.Cu":
            R.zone("GND", pcbnew.B_Cu, whole, clearance=0.2, min_width=0.25, item=False, name="GND bottom")
        else:
            R.zone("GND", RT._ID[n], whole, clearance=0.2, min_width=0.25, item=False, name="GND " + n[:-3], connect="solid")


def build(board, fps, data):
    t0 = time.time()
    P = lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))     # noqa: E731
    B = lambda v: (pcbnew.ToMM(v.x), pcbnew.ToMM(v.y))                        # noqa: E731
    RR._selftest()
    land_apart = (RR.LAND_CHECK, RR.VIA_APART)
    if os.environ.get("COSTASLINK_RESUME") and os.environ.get("COSTASLINK_RESUME_OLD") == "1":
        # a board routed before 2026-11-27's two rules on vias: the buses and the latency nets are laid again without
        # them, as they were, and the rules come back once the saved routes are in
        RR.LAND_CHECK, RR.VIA_APART = False, 0
    R = RT.Router(board, P, B, F.L, F.W)
    kind0 = kinds(data)
    R.net_clear = {n: 0.2 for n, k in kind0.items() if k == "rf"}     # the 50 ohm nets keep 0.2 mm (their class)
    # the reference clocks keep REF_FROM_TXBB from the transmit baseband's tracks and vias (and a grid cell more)
    R.halo = {n: (is_txbb, REF_FROM_TXBB + 0.05) for n in REF_NETS}
    # ... and the other way: a baseband net routed after a reference keeps the same distance from it (build/routeB11:
    # TRIM_IN, routed late, came 0.40 mm from REF_TX's copper on the back)
    R.halo.update({n: (lambda m: m in REF_NETS, REF_FROM_TXBB + 0.05) for n in kind0 if is_txbb(n)})
    # the synthesizers' loop-filter nodes and every signal net with edges keep LOOP_FROM_LOGIC apart, both ways
    # (gen/netclass.py; sim/loop_filter_pickup.py is the gate on the routed board)
    loop_nodes = {n for n in kind0 if NC.is_loop_node(n)}
    edged = {n for n, k in kind0.items() if k == "sig" and not NC.near_loop_ok(n)}
    for n in loop_nodes:
        R.halo[n] = [R.halo[n], (edged.__contains__, NC.LOOP_FROM_LOGIC + 0.05)] if n in R.halo else \
            (edged.__contains__, NC.LOOP_FROM_LOGIC + 0.05)
    # (a net with edges keeps off the loop nodes' pads too, which have no track of their own to keep it off until the
    # loop node is routed; the other way not: a loop node's track may leave its own pad beside a chip's logic pin; and
    # within routing.HALO_OWN_PAD of its own pads a net is free of it)
    for n in edged:
        spec = (loop_nodes.__contains__, NC.LOOP_FROM_LOGIC + 0.05, True)
        R.halo[n] = ([R.halo[n], spec] if isinstance(R.halo[n], tuple) else R.halo[n] + [spec]) if n in R.halo else spec
    print("copper: %d loop-filter nodes kept %.1f mm from %d signal nets with edges, both ways"
          % (len(loop_nodes), NC.LOOP_FROM_LOGIC, len(edged)), flush=True)
    R.HALO_FACING = {ST.ROUTE.index("In4.Cu"): (ST.ROUTE.index("In5.Cu"),),
                     ST.ROUTE.index("In5.Cu"): (ST.ROUTE.index("In4.Cu"),)} if "In4.Cu" in ST.ROUTE else {}
    R.load_pads()
    R.drills = [(B(p.GetPosition())[0], B(p.GetPosition())[1], pcbnew.ToMM(p.GetDrillSize().x))
                for fp in board.GetFootprints() for p in fp.Pads()
                if p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)]
    # the fiducials' clear ring: no copper, no via (their 3 mm mask openings had tracks and a via in them)
    for fx, fy, side in [(x, y, pcbnew.F_Cu) for x, y in F.FIDUCIALS] + [(x, y, pcbnew.B_Cu) for x, y in F.FIDUCIALS_B]:
        # 1.6 mm ring + a 0.6 mm bus's half, on its own outer layer, and no via
        R.keepout(fx - 2.0, fy - 2.0, fx + 2.0, fy + 2.0, [0 if side == pcbnew.F_Cu else RR.NL - 1], via=True)
        z = pcbnew.ZONE(board)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        z.SetLayer(side)
        ol = z.Outline()
        ol.NewOutline()
        for k in range(32):
            a = 2 * math.pi * k / 32
            ol.Append(pcbnew.FromMM(fx + 1.6 * math.cos(a)), pcbnew.FromMM(fy + 1.6 * math.sin(a)))
        z.SetZoneName("fiducial clear")
        board.Add(z)

    class Pads:                                   # what the router's pad_points() looks pads up in
        xy = {(fp.GetReference(), pad.GetNumber()): B(pad.GetPosition())
              for fp in board.GetFootprints() for pad in fp.Pads() if pad.GetNumber()}
    R.pads = Pads()
    kind = kinds(data)
    nets = [n for n in R.by_net if n in kind]
    log = []

    def say(s):
        print(s, flush=True)
        log.append(s)

    # the fast path's pairs, by hand, before anything else has a place (gen/fastpath.py; DESIGN_NOTES.md 18)
    import fastpath
    fastpath.lay(R, board, B, say)
    say("copper: %d SMA launches given their antipads (%.1f mm)" % (launches(R, board, B), 2 * LAUNCH_R))
    # 1. the 50 ohm lines, on the top only, from necks at the fine-pitch pins
    say("copper: %d 50 ohm pins given a %.1f mm neck" % (rf_necks(R, board, kind, B), NECK_W))
    say("copper: %d straight 50 ohm runs laid between pads on one axis" % straight_rf(R, board, kind, B))
    say("copper: %d relief windows in In1 under the 50 ohm lines' passive pads" % rf_relief(R, board, kind, B))
    # D+2's five slower inputs' pairs, as pairs, before any fan-out (gen/fastpath.py inputs())
    # COSTASLINK_STOP_AT=input_pairs: the board tools/plan_input_pairs.py plans them on (their vias and stubs, no legs);
    # =input_pairs_laid: the same board with the planned legs, to check them before a route
    stop = os.environ.get("COSTASLINK_STOP_AT", "")
    what, rep = fastpath.inputs(R, board, B, legs=stop != "input_pairs")
    say("copper: " + what)
    for ln in rep:
        say(ln)
    if stop != "input_pairs":
        # their ground vias at the comparators' ends now, before the fan-out takes the room (on d2r3, searched after
        # the route, one of IN5's was 3.5 mm off); at the connector's end every ground pad gets its own via
        ends = [fastpath.input_ends(board, B, k) for k in sorted(F.INPUT_PAIRS)]
        made, left = return_vias(R, {e[q] for e in ends for q in ("P", "N")}, at=[e[q] for e in ends for q in ("vp", "vn")])
        say("copper: %d ground vias beside the input pairs' vias at their comparators%s"
            % (made, "; none within reach of " + ", ".join(left) if left else ""))
    if stop in ("input_pairs", "input_pairs_laid"):
        say("copper: stopped %s the input pairs' legs (COSTASLINK_STOP_AT)" % ("before" if stop == "input_pairs" else "after"))
        open(REPORT, "w").write("\n".join(log) + "\n")
        board.BuildConnectivity()
        return R
    # the escape lanes before the searched 50 ohm lines, not after: a long RF line (the self-test line, the detector
    # splitter) laid first had passed 0.8 mm in front of chips' pins and walled them in (diagnostic of build/trialF1)
    if os.environ.get("COSTASLINK_LANES", "1") == "1":
        say("copper: %d chip pins given an escape lane %.1f mm long while the planned copper is laid" % (
            escape_lanes(R, board, kind, B), LANE))
    say("copper: %d pairs of a small chip's same-net pins tied before any via" % tie_same_net_pins(R, board, kind, B))
    say("copper: %d switchers' input capacitors tied to their ground pins on the top" % buck_hot_loops(R, board, kind, B))

    rf = sorted([n for n in nets if kind[n] == "rf" and R.unrouted(n)], key=lambda n: span(R, n))
    bad = []
    for net in rf:
        n0 = len(R.failed)
        # Within 6 mm of its pads' box, and what a failed try laid is taken out again. (2026-11-27: the receive
        # detector's input, three pads within 9 mm of each other, two of them either side of the detector, had its
        # first two joined on the top alone by 131 mm of line round half the board, x 61 to 96, y 19 to 65, and the
        # third not at all; the copper stayed, and stood in front of three other chips' pins. Until a capacitor moved
        # 0.3 mm that evening there had been no way round on the top and the net took two vias under the detector,
        # 11 mm: build/fast8 against build/fastV3.)
        if R.route_net(net, RF_W, layers=(0,), allow_via=False, max_pop=400000, bbox_margin=6.0):
            continue
        R.failed = R.failed[:n0]
        R.rip(net)
        if not take(R, net, (RF_W, SIG_W), layer_cost=TOP, max_pop=400000, bbox_margin=8.0):
            bad.append(net)
    say("copper: %d 50 ohm nets on the top%s" % (len(rf) - len(bad), ("; not on the top alone: " + " ".join(bad)) if bad else ""))
    nw, nl = widen_rf(R, rf)
    say("copper: %d 50 ohm runs on the top widened to %.2f mm; %d still narrower" % (nw, RF_W, nl))
    if os.environ.get("COSTASLINK_STOP_AT") == "rf":
        say("copper: stopped after the 50 ohm nets (COSTASLINK_STOP_AT)")
        open(REPORT, "w").write("\n".join(log) + "\n")
        board.BuildConnectivity()
        return R
    say("copper: %d ground vias touching the RF shunts' pads, %d fence vias along the 50 ohm lines" % (
        shunt_ground_vias(R, board, kind), fences(R, board, kind, B)))
    # 1b. the switchers' three buses, 0.8 mm wide on In3, before any via but the 50 ohm lines' own (2026-11-26: the
    # switchers are at the jack end and the baseband's regulators at the connector end, 80 mm away; laid after the
    # fan-out, at 0.6 mm through the vias, one of the three was left in pieces and the others wandered). 80 mm of
    # 0.8 mm inner copper is 0.11 ohm: 73 mV at the 0.65 A the 3.8 V bus carries west, 11 mV on the 5.5 V bus, whose
    # 5.10 V regulator has 40 mV to spare at its worst corner (DESIGN_NOTES.md 10.1).
    t1 = time.time()
    # ... and out from under every fine-pitch chip's fan-out band on In3 while they are laid: a via is a through via,
    # and the buses laid straight took the places of 37 chip pins' vias (100 pins without one, from 63)
    # (2026-11-27: kept out on the supplies' layer alone, a bus crossed a chip's band on the next layer down instead,
    # 3V8_SW on In2 under the clock buffer's, the receive synthesizer's and a decoder's pins: eight more pins without
    # a via; kept out on the inner layers, it crossed on the back instead, 14 pins, build/diagV9. Now on every layer,
    # with a window 2.6 mm either way left open round each of the buses' own pads on that pad's face: nine of their
    # 37 pads are ferrite beads and resistors on the back inside such a band, and with the back closed outright all
    # three buses were left in pieces, build/diagV7.)
    bus_layers = list(range(RR.NL))
    saved3 = {L: bytes(R.g.keep[L]) for L in bus_layers}
    for fp in board.GetFootprints():
        pp = [p for p in fp.Pads() if p.GetNumber() and p.GetNet() and p.GetNetname()]
        if len(pp) < 6 or fp.GetReference() == "J101":
            continue
        pos = [pcbnew.ToMM(p.GetPosition().x) + 1j * pcbnew.ToMM(p.GetPosition().y) for p in pp]
        if min(abs(a - b) for i, a in enumerate(pos) for b in pos[i + 1:]) > 0.81:
            continue
        if any(p.GetNetname() in BUSES for p in fp.Pads()):
            continue                                # a switcher or a fuse: the buses are its own nets (kept out of
                                                    # their own chips' bands too, all three were left in pieces:
                                                    # build/diagV11)
        bb = fp.GetBoundingBox(False, False)
        (x0, y0), (x1, y1) = B(pcbnew.VECTOR2I(bb.GetX(), bb.GetY())), B(pcbnew.VECTOR2I(bb.GetRight(), bb.GetBottom()))
        R.keepout(x0 - 2.1, y0 - 2.1, x1 + 2.1, y1 + 2.1, bus_layers, via=False)
    for fp in board.GetFootprints():
        face = RT.LIDX[pcbnew.B_Cu if fp.GetLayer() == pcbnew.B_Cu else pcbnew.F_Cu]
        for p in fp.Pads():
            if p.GetNetname() in BUSES:
                x, y = B(p.GetPosition())
                i0, j0, i1, j1 = R.g.box(x - 2.6, y - 2.6, x + 2.6, y + 2.6)
                faces = list(range(RR.NL)) if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD else [face]
                for L in faces:
                    for j in range(j0, j1 + 1):
                        row = j * R.g.nx
                        R.g.keep[L][row + i0:row + i1 + 1] = saved3[L][row + i0:row + i1 + 1]
    # The buses' own pins give up their escape lanes before the buses are laid: a lane is the pin's net, and a
    # switcher's supply pin whose lane touched its own input capacitor's pad counted as joined to it; the lanes were
    # lifted later and the pin was left for the rip-up pass to join (DESIGN_NOTES.md 17.10).
    lift_lanes(R, only=lambda n: n in BUSES)
    how = {}
    for net in BUSES:
        if net in R.by_net and R.unrouted(net):
            n0 = len(R.failed)
            how[net] = "on %s alone" % ST.ROUTE[ST.POWER]
            if not R.route_net(net, 0.8, layers=(ST.POWER,), max_pop=3000000):
                R.failed = R.failed[:n0]
                how[net] = "with vias, out of the chips' bands"
                take(R, net, (0.8, 0.6, 0.4), layer_cost=dict(ST.BUS), max_pop=1000000)
    # An experiment (COSTASLINK_LINES_FIRST=1, Prompt 39): the latency nets before any fan-out or ground via, on inner
    # layers that hold nothing yet but the buses, so that they run straight and the vias are planned round them, and
    # not they round some 1,500 planned vias. What it costs is counted by the fan-out: the pins whose via places a line
    # has taken.
    if os.environ.get("COSTASLINK_LINES_FIRST") == "1":
        held = {L: bytes(R.g.keep[L]) for L in bus_layers}
        for L in bus_layers:
            R.g.keep[L][:] = saved3[L]                # the buses' keep-outs are not the lines'
        R.freeze_vias()
        lift_lanes(R, only=is_fast)
        early_left = freeze_fast(R, nets, kind, say, when="before any fan-out via")
        for L in bus_layers:
            R.g.keep[L][:] = held[L]
    # 2. ground: exposed pads; and the fine-pitch chips' fan-out, before the ground vias, which would otherwise take
    # its spots
    nv = R.ep_vias()
    resc = paddle_rescue(R)
    nv += sum(resc.values())
    if resc:
        say("copper: paddles the grid left short, given vias by exact geometry: %s"
            % ", ".join("%s %d" % kv for kv in sorted(resc.items())))
    lv = loop_node_vias(R, board, B)
    say("copper: loop-filter nodes given a via beside their filter before the fan-out: %s" % (" ".join(lv) or "none"))
    nf = fan_chips(R, board, kind)
    # A pad the windows do not let a bus reach (a bead on the back in a cluster of chips whose bands join: the
    # comparators' column, the baseband corner): the two faces opened for what is left of that bus, the inner layers
    # still closed. Without this the pieces are joined later as ordinary rails, 0.3 mm wide.
    # After the fan-out, not before it (2026-11-27): with the faces open the 3.8 V bus went to the transmit
    # regulator's bead on the back straight under the transmit synthesizer, and that chip's three SPI pins and a
    # supply pin then found no place for a via (build/diagY1, build/planE6). The pins' vias first; the bus's last
    # piece finds its way between them or goes round.
    for L in bus_layers:
        if not ST.ROUTE[L].startswith("In"):
            R.g.keep[L][:] = saved3[L]
    for net in BUSES:
        if net in R.by_net and R.unrouted(net):
            n0 = len(R.failed)
            left0 = R.unrouted(net)
            how[net] = "%d of its pieces only with the two faces open under the chips, after the fan-out" % left0
            if not take(R, net, (0.8, 0.6, 0.4), layer_cost=dict(ST.BUS), max_pop=1000000):
                R.failed = R.failed[:n0]
    for L in bus_layers:
        R.g.keep[L][:] = saved3[L]
    say("copper: the buses %s on %s first, 0.8 mm: %s in pieces (%.0f s); %s" % (
        ", ".join(BUSES), ST.ROUTE[ST.POWER], sum(1 for n in BUSES if n in R.by_net and R.unrouted(n)), time.time() - t1,
        "; ".join("%s %s" % (n, how[n]) for n in BUSES if n in how)))
    say("copper: %d chip and connector pins given a via of their own" % nf)
    ncg, cg_miss = connector_grounds(R, board)
    say("copper: %d of the connector's ground pads given a via in the pad%s" % (
        ncg, ("; none fitted in %d: %s" % (len(cg_miss), " ".join(cg_miss))) if cg_miss else ""))
    if os.environ.get("COSTASLINK_STOP_AT") == "connector_grounds":
        say("copper: stopped after the connector's ground vias (COSTASLINK_STOP_AT)")
        open(REPORT, "w").write("\n".join(log) + "\n")
        board.BuildConnectivity()
        return R
    # ... and a ground via beside each pair's own vias, while the places beside them are free (again after routing,
    # for the vias the router adds to a pair's lead-in)
    nrv0, rv_left0 = return_vias(R, _return_nets(R))
    say("copper: %d ground vias beside the pairs' own vias%s" % (
        nrv0, ("; no place within 1.5 mm of %d: %s" % (len(rv_left0), "; ".join(rv_left0[:20]))) if rv_left0 else ""))
    if os.environ.get("COSTASLINK_LINES_FIRST") == "2":
        # ... or after the chips' own fan-out, whose vias have one place each, and before the passives' and the ground
        # vias, which have several
        R.freeze_vias()
        lift_lanes(R, only=is_fast)
        early_left = freeze_fast(R, nets, kind, say, when="after the chips' fan-out and before the pads' vias")
    npv = crowded_pad_vias(R, board, kind, B, skip=set(lv))
    say("copper: %d crowded passive pads given a via of their own" % npv)
    say("copper: %d chip ground pins tied in to their exposed pads" % ground_to_paddle(R, board, B))
    ng = ground_pad_vias(R, board, B) + R.fanout("GND", reach=2.0, skip_refs=R.ep_refs)
    short = ["%s %d of %d" % (r, k, f) for r, k, f in getattr(R, "ep_report", []) if k < f]
    say("copper: %d vias in exposed pads, %d ground vias beside the pads%s" % (
        nv, ng, ("; paddles short of the standard grid: " + ", ".join(short)) if short else ""))
    R.freeze_vias()
    if os.environ.get("COSTASLINK_ISLANDS", "0") == "1":
        t1 = time.time()
        ni, inets = power_islands(R, board, kind, B)
        nrv = sum(R.fanout(n, reach=2.5, width=0.25) for n in inets)
        say("copper: %d power islands on In3 for %d rails, %d rail vias into them (%.0f s)" % (ni, len(inets), nrv,
                                                                                               time.time() - t1))
    # The defaults are the shipped board's (build/trialY2, 2026-11-27): the latency nets first and frozen, then the
    # negotiated routing with a budget of 14000 s. COSTASLINK_FASTFREEZE=0 and COSTASLINK_NC=0 give the older orders.
    frozen_first = os.environ.get("COSTASLINK_FASTFREEZE", "1") == "1" or os.environ.get("COSTASLINK_FASTONLY") == "1"
    if frozen_first:
        # the latency nets are laid while every other pin still holds its escape lane (2026-11-27: laid after the
        # lanes were lifted and then frozen, they walled in pins beside them: an inverter's by the modulator, a
        # translator's by the trigger lines)
        # (their own lanes out first: a lane is an item of its net, and a route laid while it stood ended on the lane
        # and not on the pad: 47 of 88 came apart when the lanes were lifted, build/fastV5)
        lift_lanes(R, only=is_fast)
        left_fast = freeze_fast(R, nets, kind, say)
    if getattr(R, "lanes", None):
        say("copper: %d escape lanes lifted for the routing" % lift_lanes(R))
    if frozen_first and left_fast:
        # those a held lane stood in the way of (a drive resistor's pad among the modulator's pins' lanes)
        freeze_fast(R, nets, kind, say, when="once the lanes were lifted")
    t1 = time.time()
    trunk = []
    for net, w in TRUNKS.items():
        if net not in R.by_net or not R.unrouted(net):
            continue
        # each chip pin of the rail its own via first, the regulator's and the loads': a SOT-23 or SOT-89 is no
        # fine-pitch chip and the fan-out gives it none, so without this the trunk reached neither 3V3_CMP's
        # regulator nor 3V3_A's (build/d2tk)
        chip_pins = {R.items[i].what for i in R.by_net[net] if R.items[i].what[:1] == "U" and "." in R.items[i].what}
        nfo = R.fanout(net, pad_items=chip_pins, reach=2.0, width=0.3) if chip_pins else 0
        before = len(R.groups(net))
        joined = 0
        P4 = (ST.POWER,)
        # the pieces that reach the supplies' layer (a via): the largest first, then the nearest of the rest to what
        # is joined, each searched round the two (route_net takes the smallest piece first, and a pad with no via of
        # its own has no cell there: it gave up at once)
        def reach(g):
            return [R.g.pos(k) for _, k in R.cells_of(g, P4, inner=True)] if R.cells_of(g, P4, inner=True) else []
        failed_pairs = set()
        shut = set()                    # pieces that no other piece could join: the next largest is the root then
        while True:
            groups = [g for g in R.groups(net) if reach(g)]
            if len(groups) < 2:
                break
            groups.sort(key=len, reverse=True)
            roots = [g for g in groups if frozenset(g) not in shut]
            if not roots:
                break
            main = roots[0]
            rest = [g for g in groups if g is not main]
            pm = reach(main)
            def dist(g):
                pg = reach(g)
                return min(math.hypot(x - u, y - v) for x, y in pg[::max(1, len(pg) // 20)]
                           for u, v in pm[::max(1, len(pm) // 200)])
            rest = [g for g in rest if (frozenset(g), frozenset(main)) not in failed_pairs]
            if not rest:
                shut.add(frozenset(main))
                continue
            g = min(rest, key=dist)
            # 0.5 mm, else 0.3 where a via stands between the buses (3V3_A's regulator on build/d2tk: 0 joins at
            # 0.5); then with a hop to another layer at the rails' costs, to cross a bus, which In4 alone cannot (the
            # three buses split each rail's trunk into two to four pieces: build/d2tk)
            if any(R.route_between(net, g, main, w_, layers=P4, max_pop=600000, margin=6.0) for w_ in (w, 0.3)) or \
                    any(R.route_between(net, g, main, w_, layer_cost=INNER, max_pop=800000, margin=6.0)
                        for w_ in (w, 0.3)):
                joined += 1
            else:
                failed_pairs.add((frozenset(g), frozenset(main)))
        mm_ = 0.0
        for i in R.by_net[net]:
            it = R.items[i]
            if it.routed and it.what in ("track", "via"):
                it.routed = False                  # held: neither the negotiation nor the rip-up takes it out
                if it.what == "track" and it.seg:
                    mm_ += math.hypot(it.seg[2][0] - it.seg[1][0], it.seg[2][1] - it.seg[1][1])
        trunk.append("%s %d chip pins given a via, %d pieces to %d, %d joins, %.0f mm" % (
            net, nfo, before, len(R.groups(net)), joined, mm_))
    say("copper: trunks on %s at 0.5 mm (0.3 where 0.5 found no way), held: %s (%.0f s)" % (ST.ROUTE[ST.POWER], "; ".join(trunk), time.time() - t1))
    if os.environ.get("COSTASLINK_STOP_AT") == "trunks":
        say("copper: stopped after the rails' trunks (COSTASLINK_STOP_AT)")
        open(REPORT, "w").write("\n".join(log) + "\n")
        board.BuildConnectivity()
        return R
    if os.environ.get("COSTASLINK_DIAG"):
        # each net routed alone against the planned copper, then taken out again: what fails is walled in by pads and
        # planned copper, whatever the order (the nets negotiation cannot help)
        nets_all = [n for n in nets if kind[n] in ("sig", "rail") and R.unrouted(n)]
        bad = []
        for net in sorted(nets_all, key=lambda n: span(R, n)):
            n0 = len(R.failed)
            ok = R.route_net(net, SIG_W, layer_cost=ANY, max_pop=600000)
            if not ok and any("search budget" in w for nn, w in R.failed[n0:] if nn == net):
                R.rip(net)                              # not walled in: does a longer search find it?
                R.failed = R.failed[:n0]
                ok = R.route_net(net, SIG_W, layer_cost=ANY, max_pop=BUDGET_MAX)
            if not ok:
                cls, region = R.region.get(net, (None, None))
                tally = {}
                if region and len(region) <= 20000:
                    for w in R.walls(net, cls, region, planned=True):
                        tally[w] = tally.get(w, 0) + 1
                bad.append((net, [w for nn, w in R.failed[n0:] if nn == net][:2], ", ".join(
                    "%s%s" % (w, " x%d" % c if c > 1 else "") for w, c in sorted(tally.items(), key=lambda t: -t[1])[:12])))
                R.region.pop(net, None)
            R.rip(net)
            R.failed = R.failed[:n0]
        say("copper: DIAG %d of %d nets cannot be routed even alone%s:" % (
            len(bad), len(nets_all), " beside the frozen latency nets" if frozen_first else ""))
        for net, why, wl in bad:
            say("   DIAG %s: %s" % (net, "; ".join(why)))
            if wl:
                say("      walls: %s" % wl)
        open(REPORT, "w").write("\n".join(log) + "\n")
        return R
    if os.environ.get("COSTASLINK_PLANNED"):
        # the planned copper only, locked, with the ground planes, for an outside router to finish (tools/freeroute.py)
        nj, tried = join_near(R, [n for n in nets if kind[n] == "sig"])
        say("copper: %d short connections joined (of %d within %.0f mm)" % (nj, tried, NEAR))
        for t in board.GetTracks():
            t.SetLocked(True)
        whole = [(0, 0), (F.L, 0), (F.L, F.W), (0, F.W)]
        for n in ST.GROUND:
            R.zone("GND", RT._ID[n], whole, clearance=0.2, min_width=0.2, item=False, name="GND plane " + n[:-3], connect="solid")
        say("copper: planned copper only: %d tracks, %d vias, locked (%.0f s)" % (R.n_tracks, R.n_vias, time.time() - t0))
        open(REPORT, "w").write("\n".join(log) + "\n")
        board.BuildConnectivity()
        return R
    # 3. short hops first
    sig = [n for n in nets if kind[n] == "sig"]
    nj, tried = join_near(R, sig)
    say("copper: %d short connections joined first (of %d within %.0f mm)" % (nj, tried, NEAR))
    # Every rail and signal gets its routing spec here, whether or not anything below routes it: a net the short
    # joins made whole is never routed by take(), had no spec, and the rip-up pass, which takes up only nets it knows
    # how to lay again, could not move it. (2026-11-27, build/trialY2: a switcher's supply pin shut in by its enable
    # line, a short join; "0 nets taken up". The resumed run, which gives every net a spec, took it up and joined both.)
    for net in [n for n in sig if is_fast(n)] + [n for n in nets if kind[n] == "rail"] + [n for n in sig if not is_fast(n)]:
        if net not in SPEC and net != "GND":
            SPEC[net] = (rail_w(net), dict(layer_cost=INNER, max_pop=300000, bbox_margin=12.0)) if kind[net] == "rail" \
                else (sig_spec(net)[0], dict(layer_cost=sig_spec(net)[1], max_pop=300000, bbox_margin=15.0))
            ORDER.append(net)
    if os.environ.get("COSTASLINK_FASTONLY") == "1":
        # the planned copper and the latency nets only, to read their lengths in ten minutes instead of four hours
        # (tools/fastpath_lengths.py on the saved board)
        left = sorted(n for n in nets if kind[n] == "sig" and is_fast(n) and R.unrouted(n))
        say("copper: the latency nets alone on the planned copper; in pieces: %s (%.0f s)" % (" ".join(left) or "none", time.time() - t0))
        for net, why in R.failed[:40]:
            log.append("   %s: %s" % (net, why))
        open(REPORT, "w").write("\n".join(log) + "\n")
        board.BuildConnectivity()
        return R

    def rails_stage():
        # 4. the rails
        rails = sorted([n for n in nets if kind[n] == "rail" and R.unrouted(n)], key=lambda n: span(R, n))
        t1 = time.time()
        for k, net in enumerate(rails):
            take(R, net, rail_w(net), layer_cost=INNER, max_pop=250000, bbox_margin=12.0)
            if k % 10 == 9:
                say("   rails: %d of %d (%.0f s)" % (k + 1, len(rails), time.time() - t1))
        say("copper: %d rails, %d still in pieces (%.0f s)" % (len(rails), sum(1 for n in rails if R.unrouted(n)), time.time() - t1))

    def signals_stage():
        # 5. the signals, the shortest first
        t1 = time.time()
        todo = sorted([n for n in sig if R.unrouted(n)], key=lambda n: (not is_fast(n), span(R, n)))
        for k, net in enumerate(todo):
            take(R, net, sig_spec(net)[0], layer_cost=sig_spec(net)[1], max_pop=250000, bbox_margin=15.0)
            if k % 25 == 24:
                say("   signals: %d of %d (%.0f s)" % (k + 1, len(todo), time.time() - t1))
        say("copper: %d signal nets, %d still in pieces (%.0f s)" % (len(todo), sum(1 for n in todo if R.unrouted(n)), time.time() - t1))

    if os.environ.get("COSTASLINK_RESUME"):
        RR.LAND_CHECK, RR.VIA_APART = land_apart
        rn, rc, ragain = resume_from(R, os.environ["COSTASLINK_RESUME"], nets, kind)
        left = sorted(n for n in nets if n != "GND" and R.unrouted(n))
        say("copper: the routes of %d nets (%d tracks and vias) taken from %s; %d no longer fitted the board and were "
            "routed again (only their tracks that no longer fit, but a net with more than a quarter of its copper hit)%s; %d nets with most of their pads moved routed afresh%s, %d with a pad moved kept and left "
            "to be joined; in pieces now: %s" % (
                rn, rc, os.path.relpath(os.environ["COSTASLINK_RESUME"]), len(ragain),
                (" (" + " ".join(ragain[:40]) + ")") if ragain else "", len(resume_from.fresh),
                (" (" + " ".join(resume_from.fresh[:60]) + ")") if resume_from.fresh else "", len(resume_from.patched),
                " ".join(left) or "none"))
    elif os.environ.get("COSTASLINK_NC", "1") == "1":
        negotiate(R, nets, kind, say)
    elif os.environ.get("COSTASLINK_ORDER") == "signals_first":
        signals_stage()
        rails_stage()
    else:
        # the latency legs before the rails, then the rails, then the rest
        for net in sorted([n for n in sig if is_fast(n) and R.unrouted(n)], key=lambda n: span(R, n)):
            take(R, net, sig_spec(net)[0], layer_cost=sig_spec(net)[1], max_pop=400000, bbox_margin=10.0)
        rails_stage()
        signals_stage()
    # 6. a second pass for whatever failed, now that the board is known
    again = [n for n in nets if n != "GND" and R.unrouted(n)]
    for net in again:
        take(R, net, sig_spec(net)[0] if kind[net] in ("sig", "rf") else (0.2, SIG_W), layer_cost=sig_spec(net)[1],
             max_pop=BUDGET_MAX)
    nfix = repair(R, rounds=int(os.environ.get("COSTASLINK_REPAIR_ROUNDS", "4")), most=8, depth=2,
                  budget=float(os.environ.get("COSTASLINK_REPAIR_S", "2400")))
    say("copper: rip-up and reroute joined %d" % nfix)
    for net in [n for n in nets if n != "GND" and R.unrouted(n)]:     # a last try at full budget
        take(R, net, sig_spec(net)[0], layer_cost=sig_spec(net)[1], max_pop=BUDGET_MAX)
    say("copper: %d pairs of pads on opposite faces joined by a via (floorplan PAD_PAIRS)" % pad_pairs(R, board, B))
    gj, gl = ground_leftovers(R)
    say("copper: %d ground pads that no via or track reached joined by a track%s" % (
        gj, ("; left to the fills: " + " ".join(gl[:40])) if gl else ""))
    nw, nl = widen_rf(R, [n for n in nets if kind[n] == "rf"])   # (again: the second pass and the repair re-route)
    say("copper: %d more 50 ohm runs on the top widened to %.2f mm after routing; %d still narrower" % (nw, RF_W, nl))
    nrv, rv_left = return_vias(R, _return_nets(R))
    say("copper: %d more ground vias beside the pairs' own vias after routing%s" % (
        nrv, ("; no place within 1.5 mm of %d: %s" % (len(rv_left), "; ".join(rv_left[:20]))) if rv_left else ""))
    say("copper: %d ground stitching vias" % stitch(R))
    ground_fills(R)
    for z in board.Zones():                       # no islands: a fill that no via reaches is removed
        try:
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        except Exception:
            pass
    left = sorted(n for n in nets if n != "GND" and R.unrouted(n))
    say("copper: %d tracks, %d vias; %d nets in pieces after routing%s (%.0f s)" % (
        R.n_tracks, R.n_vias, len(left), (": " + " ".join(left[:60])) if left else "", time.time() - t0))
    for net, why in R.failed[:80]:
        log.append("   %s: %s" % (net, why))
    # what bounds each pocket a net in pieces was last walled into: the nets and whether their copper there was
    # planned (a pad, a fan-out via, a fence: no rip-up moves it) or routed
    for net in left:
        cls, region = R.region.get(net, (None, None))
        if not region or len(region) > 20000:
            continue
        tally = {}
        for w in R.walls(net, cls, region, planned=True):
            tally[w] = tally.get(w, 0) + 1
        say("   walls of %s (%d cells): %s" % (net, len(region), ", ".join(
            "%s%s" % (w, " x%d" % c if c > 1 else "") for w, c in sorted(tally.items(), key=lambda t: -t[1])[:14])))
    open(REPORT, "w").write("\n".join(log) + "\n")
    board.BuildConnectivity()
    return R
