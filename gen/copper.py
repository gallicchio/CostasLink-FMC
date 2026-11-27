#!/usr/bin/env python3
"""The copper: run by gen/board.py inside KiCad's Python, on the placed board.

The stack is JLCPCB's JLC06161H-7628 (1.6 mm, six layers): F.Cu, In1 ground, In2 and In3 signals, In4 ground, B.Cu.
The router is DroneChirp-ECP5's (gen/router.py, gen/routing.py, vendored): a grid router at 0.1 mm with A* per
connection, routing on F.Cu, In2, B.Cu and In3, a via on In1 and In4 joining ground.

Order (CLAUDE_PCB.md section 5, "Layout order"):
  1. the 50 ohm lines on the top layer only, 0.29 mm (CPWG with a 0.25 mm gap to the pour: the same top dielectric
     as rev A's and DroneChirp's, whose solve this is);
  2. vias in every exposed pad; a via of its own at every ground pad;
  3. each signal net's short hops (pads within 5 mm), the top layer first;
  4. the rails, 0.4 mm where they fit, then 0.2;
  5. every other signal net, the shortest first;
  6. ground fills on all six layers, the inner signal layers' fills last.
"""
import math
import os
import sys
import time

import pcbnew
import router as RR
import routing as RT
import floorplan as F

from netclass import RF_W, RF_GAP, RF_NETS, is_fast                     # noqa: E402
SIG_W = 0.15
PWR_W = (0.3, 0.15)
NEAR = 5.0
TOP = {0: 1.0, 1: 1.6, 2: 2.0, 3: 1.6}
ANY = {0: 1.4, 1: 1.0, 2: 1.2, 3: 1.0}
INNER = {0: 3.0, 1: 1.0, 2: 2.0, 3: 1.0}
if os.environ.get("COSTASLINK_POWER_LAYER", "0") == "1":
    # In3 the rails' layer, In2 the signals' (2026-11-26: rails and signals both preferred In2 and In3, and 18-20
    # rails were left in pieces in every ordering); In1 and In4 stay solid ground, so nothing under an RF line changes
    INNER = {0: 3.0, 1: 2.2, 2: 2.5, 3: 1.0}
    ANY = {0: 1.3, 1: 1.0, 2: 1.2, 3: 2.0}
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


def take(R, net, widths, **kw):
    if net not in SPEC:
        SPEC[net] = (widths, kw)
        ORDER.append(net)
    ok = False
    for k, w in enumerate(widths):
        n0 = len(R.failed)
        if k == len(widths) - 1:
            kw = dict(kw, max_pop=min(1500000, 3 * kw.get("max_pop", 400000)))
        ok = R.route_net(net, w, **kw)
        if ok:
            R.failed = [f for f in R.failed if f[0] != net]
            return True
        if k < len(widths) - 1:
            R.failed = R.failed[:n0]
    return ok


FROZEN = set()      # the latency legs, routed first on the nearly empty board and never ripped (COSTASLINK_FASTFREEZE)


def freeze_fast(R, nets, kind, say):
    """The latency legs (netclass.FAST_PATTERNS) routed before anything but the planned copper and the short hops, each
    held within 5 mm of its pins' box, and frozen: negotiation never sees them, rip-up never takes them out. Routed
    first but left negotiable, they came out 1.3 ns longer than the floorplan's straight lines on the boards of
    2026-11-26 (tools/fastpath_lengths.py), because congestion pushed them round."""
    fast = sorted([n for n in nets if kind[n] == "sig" and is_fast(n) and R.unrouted(n)], key=lambda n: span(R, n))
    t1 = time.time()
    for net in fast:
        if take(R, net, (SIG_W,), layer_cost=ANY, max_pop=600000, bbox_margin=5.0):
            FROZEN.add(net)
    say("copper: %d of %d latency nets routed first and frozen (%.0f s)" % (len(FROZEN), len(fast), time.time() - t1))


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
        cls, region = R.region.get(net, (None, None))
        walls = [n for n in R.walls(net, cls, region) if n in SPEC and n not in saved and n not in FROZEN][:most] \
            if region else []
        if not walls or (net, tuple(walls)) in tried:
            return [net]
        tried.add((net, tuple(walls)))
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
        # vias placed 0.13 mm from RF lines)
        nd = max(need, R.net_clear.get(it.net, 0.0), R.net_clear.get(net, 0.0))
        for (x, y) in pts:
            if _d_shape(x, y, it.shape) < r + nd:
                return False
    return True


def _in_box(R, i, box):
    it = R.items[i]
    sh = getattr(it, "shape", None)
    if not sh:
        return False
    b = R._bbox(it)
    return b is not None and not (b[2] < box[0] or b[0] > box[2] or b[3] < box[1] or b[1] > box[3])


def _via_hole_ok(R, x, y):
    """A via's drill 0.5 mm or more from every other via's drill, and its hole 0.25 mm or more from every pad's drill
    (the jacks' 1.6 mm posts: DRC of build/trialE7 found twelve ground vias within 0.1 mm of them, the check having
    looked at vias only)."""
    for it in R.items:
        sh = getattr(it, "seg", None)
        if sh and sh[0] == "via" and math.hypot(sh[1] - x, sh[2] - y) < 0.5:
            return False
    for (dx, dy, dr) in getattr(R, "drills", ()):
        if math.hypot(dx - x, dy - y) < dr / 2 + RT.VIA[1] / 2 + 0.25 + 0.02:
            return False
    for (fx, fy) in F.FIDUCIALS:                   # the fiducials' clear ring (the router's keep-out is not seen here)
        if math.hypot(fx - x, fy - y) < 1.6 + RT.VIA[0] / 2 + 0.05:
            return False
    return True


def plan_fan(R, board, kind, fp, pads, tally):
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
        else:
            u = (0, 1) if dy > 0 else (0, -1)
            tip = (px, y1 if dy > 0 else y0)
        sides.setdefault(u, []).append((p, (px, py), tip))
    ref = fp.GetReference()
    made = 0
    cb = (cx - 8, cy - 8, cx + 8, cy + 8)
    R._fan_near = [i for i in range(len(R.items)) if _in_box(R, i, cb)]
    for u, row in sides.items():
        row.sort(key=lambda t: t[1][1] if u[0] else t[1][0])
        last = 1                                       # the row the previous pin's via took: this one takes the other
        for p, (px, py), tip in row:
            net = p.GetNetname()
            if not net or net == "GND" or kind.get(net) == "rf" or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            if len(R.by_net.get(net, [])) < 2:
                continue
            rows = [0.45 + 0.225, 1.2 + 0.225]
            order = [rows[1 - last], rows[last], 1.95 + 0.225, 2.7 + 0.225]
            done = False
            for d in order:
                vx, vy = tip[0] + u[0] * d, tip[1] + u[1] * d
                kk = R.g.k(vx, vy)
                if R.g.novia[kk] and not _via_hole_ok(R, vx, vy):
                    continue
                box = (min(px, vx) - 1.0, min(py, vy) - 1.0, max(px, vx) + 1.0, max(py, vy) + 1.0)
                near = [i for i in range(len(R.items)) if _in_box(R, i, box)] if not hasattr(R, "_fan_near") else \
                    [i for i in R._fan_near if _in_box(R, i, box)]
                n = max(2, int(math.hypot(vx - px, vy - py) / 0.04))
                stub = [(px + (vx - px) * t / n, py + (vy - py) * t / n) for t in range(n + 1)]
                ok = _clear(R, net, near, [(vx, vy)], RT.VIA[0] / 2, range(RR.NL), need=0.13) and \
                    _clear(R, net, near, stub, SIG_W / 2, (0,), need=0.13)
                if ok:
                    R.track(net, 0, (px, py), (vx, vy), SIG_W)
                    R.via(net, vx, vy)
                    R._fan_near += [len(R.items) - 2, len(R.items) - 1]
                    made += 1
                    done = True
                    last = 0 if d == rows[0] else 1
                    break
            if not done:
                tally.append("%s.%s" % (ref, p.GetNumber()))
                if os.environ.get("FAN_DEBUG") == ref:
                    for d in order:
                        vx, vy = tip[0] + u[0] * d, tip[1] + u[1] * d
                        kk = R.g.k(vx, vy)
                        print("   FAN_DEBUG %s.%s d %.3f novia %d via %s" % (ref, p.GetNumber(), d, R.g.novia[kk],
                              [R.g.g[(L, "via")][kk] for L in range(RR.NL)]))
    return made


def crowded_pad_vias(R, board, kind, B, crowd=2, near=1.3):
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
        if net == "GND" or kind.get(net) == "rf" or not R.unrouted(net):
            continue
        others = sum(1 for (q, m) in bylayer.get(L, []) if m != net and abs(q[0] - x) < near and abs(q[1] - y) < near)
        if others < crowd:
            continue
        c = B(fp.GetPosition())
        ax, ay = x - c[0], y - c[1]
        dn = math.hypot(ax, ay) or 1.0
        ux, uy = ax / dn, ay / dn
        sz = p.GetSize(pcbnew.F_Cu)
        hw = max(pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y)) / 2
        r = RT.VIA[0] / 2
        box = (x - 2.5, y - 2.5, x + 2.5, y + 2.5)
        near_items = [i for i in range(len(R.items)) if _in_box(R, i, box)]
        done = False
        for dx, dy in ((ux, uy), (-uy, ux), (uy, -ux)):
            for extra in (0.15, 0.3, 0.5, 0.75):
                q = (x + dx * (hw + r + extra), y + dy * (hw + r + extra))
                n = max(2, int(math.hypot(q[0] - x, q[1] - y) / 0.04))
                stub = [(x + (q[0] - x) * t / n, y + (q[1] - y) * t / n) for t in range(n + 1)]
                if _via_hole_ok(R, *q) and _clear(R, net, near_items, [q], r, range(RR.NL), need=0.13) and \
                        _clear(R, net, near_items, stub, SIG_W / 2, (L,), need=0.13) and 0.8 < q[0] < F.L - 0.8 and 0.8 < q[1] < F.W - 0.8:
                    R.track(net, L, (x, y), q, SIG_W)
                    R.via(net, *q)
                    made += 1
                    done = True
                    break
            if done:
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
            pb = p.GetBoundingBox()
            x0, y0 = B(pcbnew.VECTOR2I(pb.GetX(), pb.GetY()))
            x1, y1 = B(pcbnew.VECTOR2I(pb.GetRight(), pb.GetBottom()))
            if min(x1 - x0, y1 - y0) >= 0.4:                # wide enough that the line keeps 0.2 mm from the next pin
                continue
            px, py = (x0 + x1) / 2, (y0 + y1) / 2
            # the way out: an axis direction with no other pad of the part ahead within 1 mm (a chip's pin: straight
            # out; a corner pad of the balun: either of two), the one that faces the rest of its net
            others = [B(q.GetPosition()) for q in fp.Pads() if q.GetNumber() != p.GetNumber()]
            rest = [xy for r, xy in where.get(net, []) if r != ref]
            gx = sum(q[0] for q in rest) / len(rest) - px if rest else 0.0
            gy = sum(q[1] for q in rest) / len(rest) - py if rest else 0.0
            best = None
            for u in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ahead = [q for q in others if 0 < (q[0] - px) * u[0] + (q[1] - py) * u[1] < 1.0 and
                         abs((q[0] - px) * u[1] - (q[1] - py) * u[0]) < 0.45]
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
            end = (tip[0] + u[0] * lane, tip[1] + u[1] * lane)
            if not (0.5 < end[0] < F.L - 0.5 and 0.5 < end[1] < F.W - 0.5):
                continue
            L = 2 if p.IsOnLayer(pcbnew.B_Cu) and not p.IsOnLayer(pcbnew.F_Cu) else 0
            it = R._item(net, ("seg", px, py, end[0], end[1], SIG_W / 2), [L], what="lane")
            it.obj = None
            R.lanes.append(R.by_net[net][-1])
    return len(R.lanes)


def lift_lanes(R):
    for i in getattr(R, "lanes", []):
        it = R.items[i]
        R._sub(it)
        it.stamp, it.cells, it.inner, it.what = {}, {}, {}, "dead"
        R.by_net[it.net].remove(i)
    n = len(getattr(R, "lanes", []))
    R.lanes = []
    return n


def fan_chips(R, board, kind):
    """A via beside each signal and rail pin of every chip whose pins are 0.8 mm apart or closer, and of the FMC
    connector (its pads are on the back): the connector first, then the chips with the most pins."""
    fps = []
    for fp in board.GetFootprints():
        pads = [p for p in fp.Pads() if p.GetNumber() and p.GetNet() and p.GetNetname()]
        if len(pads) < 6:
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
            sz = p.GetSize(pcbnew.F_Cu)
            if pcbnew.ToMM(sz.x) > 1.4 and pcbnew.ToMM(sz.y) > 1.4:
                continue                          # an exposed pad: its vias are already in it
            made += R.fanout(net, pad_items={"%s.%s" % (ref, p.GetNumber())}, reach=2.0, width=0.15)
    if unfanned:
        print("   fan-out: %d pins found no via in the pattern: %s" % (len(unfanned), " ".join(unfanned[:40])))
    return made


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
                        abs(x - fx) < 2.0 and abs(y - fy) < 2.0 for fx, fy in F.FIDUCIALS):
                R.via("GND", x, y)
                made += 1
            x += pitch
        y += pitch
    return made


BUSES = ("12V_BUS", "5V5_SW", "3V8_SW")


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
        if "SMA" not in fp.GetFPIDAsString():
            continue
        if "EndLaunch" in fp.GetFPIDAsString():
            n += end_launch(R, board, B, fp)
            continue
        for p in fp.Pads():
            if p.GetNumber() != "1":
                continue
            x, y = B(p.GetPosition())
            r = LAUNCH_R
            R.keepout(x - r, y - r, x + r, y + r, [1, 2, 3], via=True)
            z = pcbnew.ZONE(board)
            z.SetIsRuleArea(True)
            z.SetDoNotAllowZoneFills(True)
            z.SetDoNotAllowTracks(False)
            z.SetDoNotAllowVias(False)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowFootprints(False)
            ls = pcbnew.LSET()
            for L in (pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu):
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
    lay = {"In1.Cu": pcbnew.In1_Cu, "In2.Cu": pcbnew.In2_Cu, "In3.Cu": pcbnew.In3_Cu, "In4.Cu": pcbnew.In4_Cu}
    void = [(0.0, -LG.VOID_W / 2), (-LG.VOID_LEN, -LG.VOID_W / 2), (-LG.VOID_LEN, LG.VOID_W / 2), (0.0, LG.VOID_W / 2)]
    rule_area([lay[l] for l in LG.VOID_LAYERS], void, "launch void " + ref, tracks=True, vias=True)
    # the router: other nets off the clearance on the top, off the void on the router's inner layers, no via in it
    xs = [T(*q)[0] for q in clear + void]
    ys = [T(*q)[1] for q in clear + void]
    ridx = {"In2.Cu": 1, "In3.Cu": 3}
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
    # the latency legs first, so that the direct paths are theirs (netclass.FAST_PATTERNS)
    work = [n for n in sigs if is_fast(n)] + rails + [n for n in sigs if not is_fast(n)]
    for it in range(iters):
        t1 = time.time()
        for net in work:
            if not R.unrouted(net):
                continue
            if kind[net] == "rail":
                take(R, net, PWR_W, layer_cost=INNER, max_pop=300000, bbox_margin=12.0)
            else:
                take(R, net, (SIG_W,), layer_cost=ANY, max_pop=300000, bbox_margin=15.0)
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
        if time.time() - t_nc > float(os.environ.get("COSTASLINK_NC_BUDGET", "9000")):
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
        work = sorted(bad, key=lambda n: (not is_fast(n), span(R, n))) + \
            [n for n in rails + sigs if n not in bad and R.unrouted(n)]
    bad, _ = R.nc_conflicts()
    for net in bad:
        R.rip(net)
    R.nc_harden()
    say("copper: negotiation done; %d nets still sharing cells ripped for the hard passes" % len(bad))


def ground_fills(R):
    """GND solid on In1 and In4; fills on F.Cu, In2, In3 and B.Cu, every pad joined solidly but the back's (CLAUDE_PCB.md
    section 14: thermal spokes are inductors at 5.8 GHz)."""
    whole = [(0, 0), (F.L, 0), (F.L, F.W), (0, F.W)]
    R.zone("GND", pcbnew.In1_Cu, whole, clearance=0.2, min_width=0.2, item=False, name="GND plane In1", connect="solid")
    R.zone("GND", pcbnew.In4_Cu, whole, clearance=0.2, min_width=0.2, item=False, name="GND plane In4", connect="solid")
    R.zone("GND", pcbnew.F_Cu, whole, clearance=RF_GAP, min_width=0.25, item=False, name="GND top", connect="solid")
    R.zone("GND", pcbnew.In2_Cu, whole, clearance=0.2, min_width=0.25, item=False, name="GND In2", connect="solid")
    R.zone("GND", pcbnew.In3_Cu, whole, clearance=0.2, min_width=0.25, item=False, name="GND In3", connect="solid")
    R.zone("GND", pcbnew.B_Cu, whole, clearance=0.2, min_width=0.25, item=False, name="GND bottom")


def build(board, fps, data):
    t0 = time.time()
    P = lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))     # noqa: E731
    B = lambda v: (pcbnew.ToMM(v.x), pcbnew.ToMM(v.y))                        # noqa: E731
    RR._selftest()
    R = RT.Router(board, P, B, F.L, F.W)
    kind0 = kinds(data)
    R.net_clear = {n: 0.2 for n, k in kind0.items() if k == "rf"}     # the 50 ohm nets keep 0.2 mm (their class)
    R.load_pads()
    R.drills = [(B(p.GetPosition())[0], B(p.GetPosition())[1], pcbnew.ToMM(p.GetDrillSize().x))
                for fp in board.GetFootprints() for p in fp.Pads()
                if p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)]
    # the fiducials' clear ring: no copper, no via (their 3 mm mask openings had tracks and a via in them)
    for fx, fy in F.FIDUCIALS:
        R.keepout(fx - 2.0, fy - 2.0, fx + 2.0, fy + 2.0, [0], via=True)    # 1.6 mm ring + a 0.6 mm bus's half
        z = pcbnew.ZONE(board)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        z.SetLayer(pcbnew.F_Cu)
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

    say("copper: %d SMA launches given their antipads (%.1f mm)" % (launches(R, board, B), 2 * LAUNCH_R))
    # 1. the 50 ohm lines, on the top only, from necks at the fine-pitch pins
    say("copper: %d 50 ohm pins given a %.1f mm neck" % (rf_necks(R, board, kind, B), NECK_W))
    say("copper: %d straight 50 ohm runs laid between pads on one axis" % straight_rf(R, board, kind, B))
    say("copper: %d relief windows in In1 under the 50 ohm lines' passive pads" % rf_relief(R, board, kind, B))
    # the escape lanes before the searched 50 ohm lines, not after: a long RF line (the self-test line, the detector
    # splitter) laid first had passed 0.8 mm in front of chips' pins and walled them in (diagnostic of build/trialF1)
    if os.environ.get("COSTASLINK_LANES", "1") == "1":
        say("copper: %d chip pins given an escape lane %.1f mm long while the planned copper is laid" % (
            escape_lanes(R, board, kind, B), LANE))
    say("copper: %d pairs of a small chip's same-net pins tied before any via" % tie_same_net_pins(R, board, kind, B))

    rf = sorted([n for n in nets if kind[n] == "rf" and R.unrouted(n)], key=lambda n: span(R, n))
    bad = []
    for net in rf:
        n0 = len(R.failed)
        if R.route_net(net, RF_W, layers=(0,), allow_via=False, max_pop=400000):
            continue
        R.failed = R.failed[:n0]
        if not take(R, net, (RF_W, SIG_W), layer_cost=TOP, max_pop=400000):
            bad.append(net)
    say("copper: %d 50 ohm nets on the top%s" % (len(rf) - len(bad), ("; not on the top alone: " + " ".join(bad)) if bad else ""))
    say("copper: %d ground vias touching the RF shunts' pads, %d fence vias along the 50 ohm lines" % (
        shunt_ground_vias(R, board, kind), fences(R, board, kind, B)))
    # 2. ground: exposed pads, then a via at every ground pad
    nv = R.ep_vias()
    # the fine-pitch chips' fan-out before the ground vias, which would otherwise take its spots
    nf = fan_chips(R, board, kind)
    say("copper: %d chip and connector pins given a via of their own" % nf)
    npv = crowded_pad_vias(R, board, kind, B)
    say("copper: %d crowded passive pads given a via of their own" % npv)
    say("copper: %d chip ground pins tied in to their exposed pads" % ground_to_paddle(R, board, B))
    ng = ground_pad_vias(R, board, B) + R.fanout("GND", reach=2.0, skip_refs=R.ep_refs)
    say("copper: %d vias in exposed pads, %d ground vias beside the pads" % (nv, ng))
    R.freeze_vias()
    # 2c. the switchers' three buses, wide, on In3 first: every other rail is local to its LDO now
    t1 = time.time()
    for net in ("12V_BUS", "5V5_SW", "3V8_SW"):
        if net in R.by_net and R.unrouted(net):
            n0 = len(R.failed)
            if not R.route_net(net, 0.6, layers=(3,), max_pop=1500000):
                R.failed = R.failed[:n0]
                take(R, net, (0.6, 0.4, 0.25), layer_cost={0: 4.0, 1: 2.0, 2: 3.0, 3: 1.0}, max_pop=800000)
    say("copper: the buses 12V_BUS, 5V5_SW, 3V8_SW on In3: %s in pieces (%.0f s)" % (
        sum(1 for n in ("12V_BUS", "5V5_SW", "3V8_SW") if n in R.by_net and R.unrouted(n)), time.time() - t1))
    if os.environ.get("COSTASLINK_ISLANDS", "0") == "1":
        t1 = time.time()
        ni, inets = power_islands(R, board, kind, B)
        nrv = sum(R.fanout(n, reach=2.5, width=0.25) for n in inets)
        say("copper: %d power islands on In3 for %d rails, %d rail vias into them (%.0f s)" % (ni, len(inets), nrv,
                                                                                               time.time() - t1))
    if getattr(R, "lanes", None):
        say("copper: %d escape lanes lifted for the routing" % lift_lanes(R))
    if os.environ.get("COSTASLINK_DIAG"):
        # each net routed alone against the planned copper, then taken out again: what fails is walled in by pads and
        # planned copper, whatever the order (the nets negotiation cannot help)
        nets_all = [n for n in nets if kind[n] in ("sig", "rail") and R.unrouted(n)]
        bad = []
        for net in sorted(nets_all, key=lambda n: span(R, n)):
            n0 = len(R.failed)
            ok = R.route_net(net, SIG_W, layer_cost=ANY, max_pop=600000)
            if not ok:
                bad.append((net, [w for nn, w in R.failed[n0:] if nn == net][:2]))
            R.rip(net)
            R.failed = R.failed[:n0]
        say("copper: DIAG %d of %d nets cannot be routed even alone:" % (len(bad), len(nets_all)))
        for net, why in bad:
            say("   DIAG %s: %s" % (net, "; ".join(why)))
        open(REPORT, "w").write("\n".join(log) + "\n")
        return R
    if os.environ.get("COSTASLINK_PLANNED"):
        # the planned copper only, locked, with the ground planes, for an outside router to finish (tools/freeroute.py)
        nj, tried = join_near(R, [n for n in nets if kind[n] == "sig"])
        say("copper: %d short connections joined (of %d within %.0f mm)" % (nj, tried, NEAR))
        for t in board.GetTracks():
            t.SetLocked(True)
        whole = [(0, 0), (F.L, 0), (F.L, F.W), (0, F.W)]
        R.zone("GND", pcbnew.In1_Cu, whole, clearance=0.2, min_width=0.2, item=False, name="GND plane In1", connect="solid")
        R.zone("GND", pcbnew.In4_Cu, whole, clearance=0.2, min_width=0.2, item=False, name="GND plane In4", connect="solid")
        say("copper: planned copper only: %d tracks, %d vias, locked (%.0f s)" % (R.n_tracks, R.n_vias, time.time() - t0))
        open(REPORT, "w").write("\n".join(log) + "\n")
        board.BuildConnectivity()
        return R
    # 3. short hops first
    sig = [n for n in nets if kind[n] == "sig"]
    nj, tried = join_near(R, sig)
    say("copper: %d short connections joined first (of %d within %.0f mm)" % (nj, tried, NEAR))
    if os.environ.get("COSTASLINK_FASTFREEZE") == "1":
        freeze_fast(R, nets, kind, say)

    def rails_stage():
        # 4. the rails
        rails = sorted([n for n in nets if kind[n] == "rail" and R.unrouted(n)], key=lambda n: span(R, n))
        t1 = time.time()
        for k, net in enumerate(rails):
            take(R, net, PWR_W, layer_cost=INNER, max_pop=250000, bbox_margin=12.0)
            if k % 10 == 9:
                say("   rails: %d of %d (%.0f s)" % (k + 1, len(rails), time.time() - t1))
        say("copper: %d rails, %d still in pieces (%.0f s)" % (len(rails), sum(1 for n in rails if R.unrouted(n)), time.time() - t1))

    def signals_stage():
        # 5. the signals, the shortest first
        t1 = time.time()
        todo = sorted([n for n in sig if R.unrouted(n)], key=lambda n: (not is_fast(n), span(R, n)))
        for k, net in enumerate(todo):
            take(R, net, (SIG_W,), layer_cost=ANY, max_pop=250000, bbox_margin=15.0)
            if k % 25 == 24:
                say("   signals: %d of %d (%.0f s)" % (k + 1, len(todo), time.time() - t1))
        say("copper: %d signal nets, %d still in pieces (%.0f s)" % (len(todo), sum(1 for n in todo if R.unrouted(n)), time.time() - t1))

    if os.environ.get("COSTASLINK_NC") == "1":
        negotiate(R, nets, kind, say)
    elif os.environ.get("COSTASLINK_ORDER") == "signals_first":
        signals_stage()
        rails_stage()
    else:
        # the latency legs before the rails, then the rails, then the rest
        for net in sorted([n for n in sig if is_fast(n) and R.unrouted(n)], key=lambda n: span(R, n)):
            take(R, net, (SIG_W,), layer_cost=ANY, max_pop=400000, bbox_margin=10.0)
        rails_stage()
        signals_stage()
    # 6. a second pass for whatever failed, now that the board is known
    again = [n for n in nets if n != "GND" and R.unrouted(n)]
    for net in again:
        take(R, net, (SIG_W,) if kind[net] in ("sig", "rf") else (0.2, SIG_W), layer_cost=ANY, max_pop=1500000)
    nfix = repair(R, rounds=int(os.environ.get("COSTASLINK_REPAIR_ROUNDS", "4")), most=8, depth=2,
                  budget=float(os.environ.get("COSTASLINK_REPAIR_S", "2400")))
    say("copper: rip-up and reroute joined %d" % nfix)
    for net in [n for n in nets if n != "GND" and R.unrouted(n)]:     # a last try at full budget
        take(R, net, (SIG_W,), layer_cost=ANY, max_pop=1500000)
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
    open(REPORT, "w").write("\n".join(log) + "\n")
    board.BuildConnectivity()
    return R
