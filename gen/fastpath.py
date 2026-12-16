"""The fast path's differential pairs, laid by hand before anything is routed (DESIGN_NOTES.md 18; Jason, Prompt 41:
"true matched-length impedance matched differential pairs").

A pair here is two tracks of one width, one gap apart, on one layer from end to end, their lengths within 0.1 mm of
each other. The geometries are sim/pair_xsec.py's (a 2D field solve of this stack):

    outer   0.15 mm tracks 0.15 mm apart on the top or the back      101 ohm between the legs, 5.94 ps/mm
    inner   0.12 mm tracks 0.20 mm apart on In2 or In5               100 ohm, 7.07 ps/mm
    neck    0.10 mm tracks 0.10 mm apart, among the connector's pads  97 ohm

What is laid, in this order (build() in gen/copper.py calls lay() first of all):

  tx      the eight transmit pairs, connector to the four resistor arrays, on the back, no via; the arrays' far pads
          to four bars (the I nodes on In2, the Q nodes on In5) and the bars to the dividers at the modulator's pins.

Each function returns its report lines; lengths() gives every laid pair's two legs for tools/pair_check.py.
"""
import json
import math
import os

import floorplan as F
import router as RR


def pcbnew_xy(x, y):
    import pcbnew
    return pcbnew.VECTOR2I(x, y)

W_OUT, G_OUT = 0.15, 0.15
W_IN, G_IN = 0.12, 0.20
W_NECK, G_NECK = 0.10, 0.10
PS_OUT, PS_IN = 5.94, 7.07
GUARD = 0.25                 # any other net's copper this far from a pair's track (the rule file says the same)
VIA = (0.45, 0.25)

LAID = {}                    # net -> [(layer name, [(x, y), ...], width)], for the report and the checks
REPORT = []


# ---- geometry ----------------------------------------------------------------------------------------------------
def length(pts):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))


def offset(pts, d):
    """The polyline moved d to the left of its direction of travel (in the board's frame, y down: to the left of
    east is north, smaller y; to the left of west is south), corners mitred."""
    n = []
    for a, b in zip(pts, pts[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n.append(((b[1] - a[1]) / L, -(b[0] - a[0]) / L))
    out = [(pts[0][0] + d * n[0][0], pts[0][1] + d * n[0][1])]
    for i in range(1, len(pts) - 1):
        n1, n2 = n[i - 1], n[i]
        k = 1.0 + n1[0] * n2[0] + n1[1] * n2[1]
        out.append((pts[i][0] + d * (n1[0] + n2[0]) / k, pts[i][1] + d * (n1[1] + n2[1]) / k))
    out.append((pts[-1][0] + d * n[-1][0], pts[-1][1] + d * n[-1][1]))
    return out


def bump(pts, x0, amp, flat=0.1):
    """A trapezoid of height amp (positive: toward larger y) set into the first east-going segment that holds
    [x0, x0 + 2 |amp| + flat]: the leg is 2 |amp| (sqrt 2 - 1) longer."""
    a = abs(amp)
    x1 = x0 + 2 * a + flat
    for i, (p, q) in enumerate(zip(pts, pts[1:])):
        if abs(p[1] - q[1]) < 1e-9 and p[0] <= x0 + 1e-9 and q[0] >= x1 - 1e-9:
            y = p[1]
            return pts[:i + 1] + [(x0, y), (x0 + a, y + amp), (x0 + a + flat, y + amp), (x1, y)] + pts[i + 1:]
    raise ValueError("no straight run for a bump at x %.2f" % x0)


def clean(pts):
    out = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 1e-6:
            out.append(p)
    return out


# ---- laying ------------------------------------------------------------------------------------------------------
def _layer(name):
    return RR.LAYERS.index(name)


def track(R, net, layer, pts, width, guard=GUARD):
    """A planned polyline of `net`. Every other net keeps `guard` from it (the router's grid is stamped that wide)."""
    L = _layer(layer)
    pts = clean(pts)
    for a, b in zip(pts, pts[1:]):
        t = R.track(net, L, a, b, width, stamp=False)
        it = R._item(net, ("seg", a[0], a[1], b[0], b[1], width / 2), [L], what="track", clear=max(guard, RR.CLEAR))
        it.obj, it.seg = t, (L, a, b, width)
        # The router knows two pieces of copper are joined by a grid cell they share (0.1 mm cells), and a track
        # narrower than a cell's diagonal that runs between the cells' centres has none: its own cells are taken
        # 0.08 mm either side of its middle, so that each piece shares one with the next and with its pad.
        # (2026-11-27: four of the sixteen legs laid here were "in pieces" and were routed a second time.)
        it.cells = {L: set(R.g.shape_cells(("seg", a[0], a[1], b[0], b[1], max(width / 2, 0.08)), 0.0))}
    LAID.setdefault(net, []).append((layer, pts, width))


def pad_xy(board, B, ref, num):
    fp = board.FindFootprintByReference(ref)
    if fp is None:
        raise ValueError("no part %s" % ref)
    for p in fp.Pads():
        if p.GetNumber() == str(num):
            return B(p.GetPosition())
    raise ValueError("%s has no pad %s" % (ref, num))


def net_pads(board, B, ref, net):
    fp = board.FindFootprintByReference(ref)
    return [(p.GetNumber(),) + tuple(B(p.GetPosition())) for p in fp.Pads() if p.GetNetname() == net]


# ---- the transmit bus -------------------------------------------------------------------------------------------
def tx(R, board, B):
    T = F.TXBUS
    back = "B.Cu"
    conn = board.FindFootprintByReference("J101")
    pads = {}
    for p in conn.Pads():
        n = p.GetNetname()
        if n.startswith(("TXI", "TXQ")) and n[3:4].isdigit():
            pads[n] = B(p.GetPosition())
    names = sorted({n[:-2] for n in pads})
    rows = sorted({round(x, 2) for x, y in pads.values()})
    pitch = 1.27
    info = []
    for nm in names:
        (xp, yp), (xn, yn) = pads[nm + "_P"], pads[nm + "_N"]
        assert abs(xp - xn) < 1e-3 and abs(abs(yp - yn) - pitch) < 0.02, nm
        info.append(dict(name=nm, x=xp, yp=yp, yn=yn, ch=(yp + yn) / 2, jog=0.0))
    # a pair whose way east is another transmit pair's own pads leaves by the next gap south
    for a in info:
        for b_ in info:
            if b_ is not a and b_["x"] > a["x"] + 0.1 and abs(b_["ch"] - a["ch"]) < 0.3:
                a["jog"] = pitch
    for a in info:
        a["ch"] += a["jog"]
    info.sort(key=lambda a: a["ch"])
    assert [a["name"] for a in info] == [n for arr in F.TX_ARRAYS for n in arr[1]], [a["name"] for a in info]
    x_e = T["x_wide"]
    out = []
    for i, a in enumerate(info):
        s_i = T["S0"] + i * T["pitch"] * math.sqrt(2)
        yb = T["y_band"] + (i - 3.5) * T["pitch"]
        yh = T["y_head"][i]
        dj = abs(yh - yb)
        sj = 1 if yh > yb else -1
        # Where the pairs open to the arrays' pitch each starts its 45 degree step a little after its outer
        # neighbour: side by side at 0.75 mm and all stepping at one x, they would be 0.53 mm apart on the diagonal,
        # 0.08 mm of copper to copper (DRC on build/routeP1, 23 errors). 0.311 mm later keeps them 0.75 mm apart.
        xf = T["x_fan"] + 0.311 * (i if i < 4 else 7 - i)
        centre = [(x_e, a["ch"]), (s_i - a["ch"], a["ch"]), (s_i - yb, yb), (xf, yb),
                  (xf + dj, yh), (T["x_flare"], yh)]
        legs = {}
        for leg, sgn in (("N", -1), ("P", +1)):               # the N pad is the northern one: the N leg north
            ypad = a["yn"] if leg == "N" else a["yp"]
            assert (ypad - (a["ch"] - a["jog"])) * sgn > 0, a["name"]
            h = (W_OUT + G_OUT) / 2
            body = offset(centre, -sgn * h)                   # offset()'s left is north
            if a["jog"]:
                # row C, behind row D's pads: down the 0.64 mm between the two rows, the northern pad's leg outside
                xv = a["x"] + (0.74 if leg == "N" else 0.54)
                yv = a["ch"] + sgn * (W_NECK + G_NECK) / 2
                field = [(a["x"], ypad), (xv, ypad + (xv - a["x"])), (xv, yv - 0.1), (xv + 0.1, yv), (x_e - 0.45, yv)]
                neck = True
            elif a["x"] > rows[-1] - 0.1:
                # the last row: straight into the pair, at its full width
                d = abs(ypad - a["ch"]) - h
                field = [(a["x"], ypad), (a["x"] + 0.40, ypad), (a["x"] + 0.40 + d, a["ch"] + sgn * h)]
                neck = False
            else:
                hn = (W_NECK + G_NECK) / 2
                d = abs(ypad - a["ch"]) - hn
                field = [(a["x"], ypad), (a["x"] + 0.40, ypad), (a["x"] + 0.40 + d, a["ch"] + sgn * hn),
                         (x_e - 0.45, a["ch"] + sgn * hn)]
                neck = True
            legs[leg] = [field, neck, body]
        # the array's pads: the legs open from the pair's pitch to the pads' 0.5 mm
        arr, members = F.TX_ARRAYS[i // 2]
        for leg, sgn in (("N", -1), ("P", +1)):
            px = [q for q in net_pads(board, B, arr, a["name"] + "_" + leg)]
            assert len(px) == 1, (arr, a["name"], leg, px)
            _, xa, ya = px[0]
            assert abs(ya - (yh + sgn * 0.25)) < 0.02, (arr, a["name"], leg, ya, yh)
            body = legs[leg][2]
            body += [(body[-1][0] + abs(ya - body[-1][1]), ya), (xa, ya)]
            legs[leg].append((xa, ya))
        # the legs' lengths, and a bump on the shorter where the field made them differ
        tot = {}
        for leg in "NP":
            field, neck, body = legs[leg][:3]
            tot[leg] = length(field) + (math.hypot(body[0][0] - field[-1][0], body[0][1] - field[-1][1]) if neck else 0) + length(body)
        diff = tot["N"] - tot["P"]
        if abs(diff) > 0.05:
            short = "P" if diff > 0 else "N"
            sgn = +1 if short == "P" else -1
            amp = abs(diff) / (2 * (math.sqrt(2) - 1))
            f = legs[short][0]
            legs[short][0] = bump(f, T["x_bump"], sgn * amp)
            tot[short] = tot[short] + abs(diff)
        for leg in "NP":
            field, neck, body = legs[leg][:3]
            net = a["name"] + "_" + leg
            if neck:
                track(R, net, back, field, W_NECK, guard=RR.CLEAR)
                track(R, net, back, [field[-1], body[0]], W_NECK, guard=RR.CLEAR)
                track(R, net, back, body, W_OUT)
            else:
                track(R, net, back, field + body, W_OUT)
        a["mm"] = tot
        out.append(a)
    # A pad of row D, G or H that the pairs pass on both sides has no way out on the back: a via in it (the board is
    # ordered with its vias filled and capped). Signals and grounds alike. (2026-11-27: the route-alone diagnostic
    # found TX_ENABLE at H25 and PPS_IN at H26 walled in, build/diagP1.)
    chans = [(a["x"], a["ch"]) for a in out]
    y_lo, y_hi = min(c[1] for c in chans) - 0.7, max(c[1] for c in chans) + 0.7
    shut = 0
    for p in conn.Pads():
        n = p.GetNetname()
        x, y = B(p.GetPosition())
        if not n or n in pads or not (y_lo < y < y_hi) or x < rows[1] - 0.1:
            continue
        # passed on both sides: a pair that started west of this pad runs within a pitch of it, north and south
        north = any(xc < x - 0.1 and 0 < y - ch < pitch for xc, ch in chans)
        south = any(xc < x - 0.1 and 0 < ch - y < pitch for xc, ch in chans)
        if north and south:
            R.via(n, x, y)
            shut += 1
    # past each resistor: a stub and a via to its node's bar
    cols = T["x_col"]                                  # net -> the x of its column of vias
    vias = {n: [] for n in cols}
    for arr, members in F.TX_ARRAYS:
        fp = board.FindFootprintByReference(arr)
        for p in fp.Pads():
            n = p.GetNetname()
            if n in cols:
                x, y = B(p.GetPosition())
                track(R, n, back, [(x, y), (cols[n], y)], W_OUT, guard=RR.CLEAR)
                R.via(n, cols[n], y)
                vias[n].append(y)
    nodes = {}
    for n, ys in vias.items():
        lay = T["node_layer"][n[:3]]
        # The joined node is a line driven by four legs side by side, each 68.1 ohm and its pair's 50 ohm behind it:
        # 29.5 ohm. A track of that impedance is matched at its source and the step arrives once; at 50 ohm a node
        # of 24 to 33 mm overshoots 14 to 22 % at the pin where the drive itself gives 10 (sim/tx_line.py, case C).
        w = T["node_width"]
        ys = sorted(ys)
        x = cols[n]
        bar = [(x, ys[0]), (x, ys[-1])]
        end = T["node_path"][n]                         # from the bar's south end to the divider's pad
        ref, num = T["node_pad"][n]
        xe, ye = pad_xy(board, B, ref, num)
        path = [bar[-1]] + [(q[0], q[1]) for q in end] + [(xe, ye)]
        track(R, n, lay, bar, w, guard=RR.CLEAR)
        track(R, n, lay, path, w, guard=0.2)
        R.via(n, xe, ye)
        nodes[n] = (lay, length(path), ys)
    # the report: each pair's legs, and when each pair's step reaches its axis's divider
    rep = []
    arrive = {}
    for i, a in enumerate(out):
        arr = F.TX_ARRAYS[i // 2][0]
        ax = a["name"][:3]
        t = []
        for leg in "NP":
            n = ax + "_J" + leg
            y_pad = a["y_end_" + leg] if ("y_end_" + leg) in a else None
            lay, lp, ys = nodes[n]
            # along the bar from this leg's via to the bar's south end, then the node's line
            yv = T["y_head"][i] + (-0.25 if leg == "N" else +0.25)
            ps = a["mm"][leg] * PS_OUT + (abs(cols[n] - T["x_arr_east"]) * PS_OUT) + ((ys[-1] - yv) + lp) * PS_IN
            t.append(ps)
        arrive[a["name"]] = sum(t) / 2
        rep.append("   %-5s %s  N %.2f mm, P %.2f mm (%.2f mm between the legs, %.1f ps)  at its divider after %.0f ps"
                   % (a["name"], arr, a["mm"]["N"], a["mm"]["P"], abs(a["mm"]["N"] - a["mm"]["P"]),
                      abs(a["mm"]["N"] - a["mm"]["P"]) * PS_OUT, arrive[a["name"]]))
    for ax in ("TXI", "TXQ"):
        v = [arrive[k] for k in arrive if k.startswith(ax)]
        rep.append("   %s: its four pairs arrive over %.0f ps (%.0f to %.0f)" % (ax, max(v) - min(v), min(v), max(v)))
    REPORT.extend(rep)
    return ("8 transmit pairs on the back, no via; 16 stubs and vias to 4 bars; the nodes to the dividers; "
            "%d of the connector's pads between two pairs given a via in the pad" % shut), rep


# ---- the comparators' pairs ---------------------------------------------------------------------------------------
def _rows(board, B):
    conn = board.FindFootprintByReference("J101")
    xs = sorted({round(B(p.GetPosition())[0], 2) for p in conn.Pads() if p.GetNumber() and p.GetNumber()[0] in "CDGH"})
    return xs, conn


def lvds(R, board, B):
    """Each comparator's output pair: top, a pair of vias, back, pads. Returns the report."""
    V = F.LVDS
    rows, conn = _rows(board, B)
    cpad = {p.GetNetname(): B(p.GetPosition()) for p in conn.Pads() if p.GetNetname()}
    h = (W_OUT + G_OUT) / 2
    hn = (W_NECK + G_NECK) / 2
    hv = V["via_pitch"] / 2
    plan = []
    for ref, name in F.CMP_PAIR.items():
        fp = board.FindFootprintByReference(ref)
        pin = {p.GetNetname(): B(p.GetPosition()) for p in fp.Pads()}
        (xn, yn), (xp, yp) = pin[name + "_N"], pin[name + "_P"]
        assert abs(xn - xp) < 1e-3 and yn < yp, (ref, pin)             # OUT+ (the N net) on the north corner
        yc = (yn + yp) / 2
        (cxn, cyn), (cxp, cyp) = cpad[name + "_N"], cpad[name + "_P"]
        assert abs(cxn - cxp) < 1e-3 and cyn < cyp, name
        plan.append(dict(ref=ref, name=name, x=xn, yc=yc, half=(yp - yn) / 2, ch=(cyn + cyp) / 2, row=cxn,
                         padh=(cyp - cyn) / 2))
    # where the vias go: row D's pairs where the table says; the others where their length equals the longest of those
    def flen(a, xv):
        return (a["x"] - xv) + (math.sqrt(2) - 1) * abs(a["ch"] - a["yc"]) + abs(a["row"] - xv)
    win = [a for a in plan if not a["name"].startswith("DET")]
    target = max(flen(a, 9.0) for a in win if abs(a["row"] - rows[1]) < 0.1)
    for a in plan:
        nm = a["name"]
        if nm in V["x_via_of"]:
            a["xv"] = V["x_via_of"][nm]
        elif nm in V["x_via_d"]:
            a["xv"] = V["x_via_d"][nm]
        else:
            # row G or H, east of the columns: the length falls by 2 mm for each mm the vias move west
            xv = (a["x"] + (math.sqrt(2) - 1) * abs(a["ch"] - a["yc"]) + a["row"] - target) / 2
            a["xv"] = min(V["x_via"][1], max(V["x_via"][0], xv))
    rep = []
    for a in plan:
        nm, xv, ch, yc = a["name"], a["xv"], a["ch"], a["yc"]
        xt = min(V["x_turn_of"].get(nm, V["x_turn"]), a["x"] - 1.25)
        d = abs(ch - yc)
        x0 = a["x"] - 1.25                                   # where the two legs have met
        centre = clean([(x0, yc), (xt, yc), (xt - d, ch), (xv + 0.5, ch)])
        tot = {}
        for leg, sgn in (("N", -1), ("P", +1)):
            net = nm + "_" + leg
            yp = yc + sgn * a["half"]
            top = [(a["x"], yp), (a["x"] - 0.45, yp), (x0, yc + sgn * h)]
            top += offset(centre, sgn * h)[1:]                 # heading west: offset()'s left is south
            top += [(xv + 0.5 - (hv - h), ch + sgn * hv), (xv, ch + sgn * hv)]
            track(R, net, "F.Cu", top, W_OUT)
            R.via(net, xv, ch + sgn * hv)
            # the back: to the pad, necked through any row of pads on the way
            xr, ypad = a["row"], ch + sgn * a["padh"]
            dirx = 1 if xr > xv else -1
            between = [x for x in rows if min(xv, xr) + 0.2 < x < max(xv, xr) - 0.2]
            # from the vias the legs close to a pair again (a neck where a row of pads is on the way) and open at
            # the pads' edge: the stub is a pair for all but its two ends
            hb, wb = (hn, W_NECK) if between else (h, W_OUT)
            xa = xv + dirx * (hv - hb)
            xb = xr - dirx * (0.32 + (a["padh"] - hb))
            if (xb - xa) * dirx > 0.05:
                bot = [(xv, ch + sgn * hv), (xa, ch + sgn * hb), (xb, ch + sgn * hb), (xr - dirx * 0.32, ypad), (xr, ypad)]
            else:
                bot = [(xv, ch + sgn * hv), (xv + dirx * (a["padh"] - hv), ypad), (xr, ypad)]
            track(R, net, "B.Cu", bot, wb, guard=RR.CLEAR)
            tot[leg] = (length(top), length(bot))
        a["mm"] = tot
        ps = sum(tot["N"]) * PS_OUT
        rep.append("   %-9s %-6s top %.2f mm, back %.2f mm; N %.2f, P %.2f (%.2f mm between the legs); %.0f ps; vias at x %.2f"
                   % (nm, a["ref"], tot["N"][0], tot["N"][1], sum(tot["N"]), sum(tot["P"]),
                      abs(sum(tot["N"]) - sum(tot["P"])), ps, xv))
    # each comparator's supply pins (6 and 7, the middle of its north side): one via on the two pads, down to the
    # bypass capacitor under the chip and the supply's layer (3.1 mm apart, the comparators leave no place beside
    # the pins: build/diagP1 found the detectors' +2.5 V walled in at two of them)
    for a in plan:
        fp = board.FindFootprintByReference(a["ref"])
        sup = [(p.GetNetname(),) + tuple(B(p.GetPosition())) for p in fp.Pads() if p.GetNumber() in ("6", "7")]
        assert len(sup) == 2 and sup[0][0] == sup[1][0], (a["ref"], sup)
        R.via(sup[0][0], (sup[0][1] + sup[1][1]) / 2, (sup[0][2] + sup[1][2]) / 2)
    w = [sum(a["mm"]["N"]) for a in plan if not a["name"].startswith("DET")]
    rep.append("   the nine window and sign pairs: %.2f to %.2f mm (%.0f ps between the shortest and the longest)"
               % (min(w), max(w), (max(w) - min(w)) * PS_OUT))
    REPORT.extend(rep)
    return "%d comparator pairs: top, a pair of vias, back" % len(plan), rep


# ---- the demodulator's two pairs -----------------------------------------------------------------------------------
def dem(R, board, B):
    D = F.DEM
    hi_ = (W_IN + G_IN) / 2
    hv = D["via_pitch"] / 2
    rep = []
    tot_ax = {}
    for ax in "IQ":
        u850 = {p.GetNetname(): B(p.GetPosition()) for p in board.FindFootprintByReference("U850").Pads()}
        legs = {}
        east = ax == "I"
        dirx = 1 if east else -1
        xv = D["x_via"][ax]
        amp, r_hi, r_lo = D["amp"][ax]
        ya = B(board.FindFootprintByReference(amp).GetPosition())[1]
        xa = D["x_amp_via"]
        # the pair's middle on In2, from its vias at the demodulator to 0.2 mm short of its vias at the amplifier
        if east:
            d = D["y"]["I"] - ya
            centre = [(xv - 0.19, 56.5), (D["x_jog"][0], 56.5), (D["x_jog"][1], D["y"]["I"]),
                      (xa + 0.4 + d, D["y"]["I"]), (xa + 0.4, ya), (xa + 0.2, ya)]
        else:
            xq = D["q_path"][-1][0]
            centre = [(xv - 0.19, 56.5)] + list(D["q_path"]) + [(xq, ya + (xq - xa - 0.4)), (xa + 0.4, ya), (xa + 0.2, ya)]
        mm = {}
        for name, sgn, rr, ra in (("HI", +1, D["res"][ax][0], r_hi), ("LO", -1, D["res"][ax][1], r_lo)):
            net = "DEM_%s%s" % (ax, name)
            xp, yp = u850[net + "_S"]
            assert (yp - 56.5) * sgn > 0, (net, yp)                    # HI is the southern pin
            (x1, y1), (x2, y2) = pad_xy(board, B, rr, "1"), pad_xy(board, B, rr, "2")
            t1 = [(xp, yp), (x1 - dirx * (0.35 + abs(y1 - yp)), yp), (x1 - dirx * 0.35, y1), (x1, y1)]
            track(R, net + "_S", "F.Cu", t1, W_OUT, guard=RR.CLEAR)
            yv = 56.5 + sgn * hv
            t2 = [(x2, y2), (xv - dirx * abs(y2 - yv), y2), (xv, yv)]
            track(R, net, "F.Cu", t2, W_OUT, guard=RR.CLEAR)
            R.via(net, xv, yv)
            body = offset(centre, sgn * hi_)                           # heading west: left is south
            ha = D["via_pitch_amp"] / 2
            inner = [(xv, yv)] + body + [(xa + 0.2 - (ha - hi_), ya + sgn * ha), (xa, ya + sgn * ha)]
            track(R, net, "In2.Cu", inner, W_IN)
            R.via(net, xa, ya + sgn * ha)
            xr, yr = pad_xy(board, B, ra, "1")
            assert (yr - ya) * sgn > 0 and xr < xa, (ra, xr, yr)
            t3 = [(xa, ya + sgn * ha), (xa - (abs(yr - ya) - ha), yr), (xr, yr)]
            # the unfitted low-pass capacitor's place: on the back, a pad on each of these two vias
            cx, cy = pad_xy(board, B, D["cap"][ax], "1" if name == "HI" else "2")
            assert abs(cx - xa) < 0.05 and abs(cy - (ya + sgn * ha)) < 0.12, (D["cap"][ax], name, cx, cy, xa, ya + sgn * ha)
            track(R, net, "F.Cu", t3, W_OUT, guard=RR.CLEAR)
            mm[name] = (length(t1), length(t2) + length(t3), length(inner))
        tot = {k: sum(v) for k, v in mm.items()}
        ps = {k: (v[0] + v[1]) * PS_OUT + v[2] * PS_IN for k, v in mm.items()}
        tot_ax[ax] = sum(ps.values()) / 2
        rep.append("   DEM_%s  HI %.2f mm, LO %.2f mm (%.2f mm between the legs); %.1f mm of it on In2; %.0f ps"
                   % (ax, tot["HI"], tot["LO"], abs(tot["HI"] - tot["LO"]), mm["HI"][2], tot_ax[ax]))
    rep.append("   I reaches its amplifier %.0f ps %s Q" % (abs(tot_ax["I"] - tot_ax["Q"]), "after" if tot_ax["I"] > tot_ax["Q"] else "before"))
    REPORT.extend(rep)
    return "the demodulator's 2 pairs: 22 ohm at each pin, a pair of vias, In2, a pair of vias, the amplifier's 200 ohm", rep


# ---- the reference clock to the carrier -----------------------------------------------------------------------------
def refclk(R, board, B):
    C = F.REFCLK
    h = (W_OUT + G_OUT) / 2
    u = {p.GetNetname(): B(p.GetPosition()) for p in board.FindFootprintByReference("U640").Pads()}
    j = {p.GetNetname(): B(p.GetPosition()) for p in board.FindFootprintByReference("J101").Pads() if p.GetNetname()}
    (xp, yp), (xn, yn) = u["REF_CLK_P"], u["REF_CLK_N"]
    (cxp, cyp), (cxn, cyn) = j["REF_CLK_P"], j["REF_CLK_N"]
    ux = B(board.FindFootprintByReference("U640").GetPosition())[0]
    assert abs(xp - xn) < 1e-3 and xp < ux, ("the clock buffer's output pins do not face the connector", u["REF_CLK_P"], u["REF_CLK_N"], ux)
    assert (yp - yn) * (cyp - cyn) > 0, ("the buffer's pins and the connector's are not the same way up", yp, yn, cyp, cyn)
    ys, ch = (yp + yn) / 2, (cyp + cyn) / 2
    xn_, d = C["x_north"], C["diag"]
    x0 = xp - 0.45 - (abs(yp - ys) - h)                     # where the two legs have met, west of the pins
    centre = [(x0, ys), (xn_ + d, ys), (xn_, ys - d), (xn_, ch + 0.5), (xn_ - 0.5, ch), (xn_ - 0.6, ch)]
    mm = {}
    for leg, (xa, ya), (cx, cy) in (("P", (xp, yp), (cxp, cyp)), ("N", (xn, yn), (cxn, cyn))):
        net = "REF_CLK_" + leg
        sgn = 1 if ya > ys else -1
        padh = abs(cy - ch)
        body = offset(centre, sgn * h)                      # heading west at both ends: left is south
        xe = body[-1][0]
        pts = [(xa, ya), (xa - 0.45, ya)] + body + [(xe - (padh - h), cy), (cx, cy)]
        track(R, net, "B.Cu", pts, W_OUT)
        mm[leg] = length(pts)
    rep = ["   REF_CLK  P %.2f mm, N %.2f mm (%.2f mm between the legs), on the back, no via; %.0f ps"
           % (mm["P"], mm["N"], abs(mm["P"] - mm["N"]), mm["P"] * PS_OUT)]
    REPORT.extend(rep)
    return "the reference clock's pair to the carrier, on the back from the buffer's pins to the connector's pads", rep


# ---- the amplifiers' outputs to the comparators' inputs ------------------------------------------------------------
def arms(R, board, B):
    """Each amplifier output's 22 ohm to its comparators' signal pins (IN-, each comparator's south-east corner): on
    the top, a track west from the resistor to x = ARM_TRUNK_X, along the column (north for the + output, south for
    the -) and a 1 mm branch west into each pin. No via: the thresholds, which would cross it, are on the back with
    a via in each IN+ pad, laid here too."""
    xt = F.ARM_TRUNK_X
    rep = []
    w = 0.15
    pins = {}
    for ref in F.CMP_Y:
        fp = board.FindFootprintByReference(ref)
        for p in fp.Pads():
            x, y = B(p.GetPosition())
            if p.GetNumber() == "4":
                pins.setdefault(p.GetNetname(), []).append((y, x, ref))
            elif p.GetNumber() == "5":
                R.via(p.GetNetname(), x, y)                    # the threshold comes up from the back in the pad
    for ref in F.CMP2:                     # the inputs' comparators: IN+ is the hysteresis's node, its 100 ohm on the back
        fp = board.FindFootprintByReference(ref)
        for p in fp.Pads():
            if p.GetNumber() == "5":
                x, y = B(p.GetPosition())
                R.via(p.GetNetname(), x, y)
    for net, ps in sorted(pins.items()):
        res = [r for r in ("R865", "R866", "R875", "R876")
               if any(p.GetNetname() == net for p in board.FindFootprintByReference(r).Pads())]
        assert len(res) == 1, (net, res)
        (num, xr, yr), = net_pads(board, B, res[0], net)
        ys = sorted(q[0] for q in ps)
        north = ys[0] < yr
        assert (ys[-1] < yr) == north, "%s: its comparators are on both sides of its resistor" % net
        y_far = ys[0] if north else ys[-1]
        y_near = ys[-1] if north else ys[0]
        k = 0.25                                                 # the corner cut where the track turns along the column
        sg = -1 if north else 1
        assert abs(y_near - yr) > k, (net, y_near, yr)
        trunk = [(xr, yr), (xt + k, yr), (xt, yr + sg * k), (xt, y_far)]
        track(R, net, "F.Cu", trunk, w, guard=0.15)
        for (y, x, ref) in ps:
            track(R, net, "F.Cu", [(xt, y), (x, y)], w, guard=RR.CLEAR)
        far = (xr - xt) + abs(y_far - yr) + (xt - ps[0][1])
        # ... and the amplifier's own pin to that resistor, straight: the pin's pad runs north-south beside the
        # resistor's row, 1.2 mm east of it. (2026-11-27: left to the router these four were 3.3 mm of 0.10 mm track
        # round by a tap's pad, one of them through two vias: build/routeP3.)
        (amp_net, xa, ya), = [(q.GetNetname(), ) + tuple(B(q.GetPosition())) for q in board.FindFootprintByReference(res[0]).Pads()
                              if q.GetNetname() != net]
        pin = [(B(q.GetPosition()), q.GetBoundingBox()) for u in ("U860", "U870") for q in board.FindFootprintByReference(u).Pads()
               if q.GetNetname() == amp_net]
        assert len(pin) == 1, (amp_net, pin)
        (xp, yp), bb = pin[0]
        y0, y1 = B(pcbnew_xy(bb.GetX(), bb.GetY()))[1], B(pcbnew_xy(bb.GetRight(), bb.GetBottom()))[1]
        assert min(y0, y1) + 0.1 < ya < max(y0, y1) - 0.1 and 1.0 < xp - xa < 2.5, (amp_net, xp, yp, xa, ya, y0, y1)
        track(R, amp_net, "F.Cu", [(xp, ya), (xa, ya)], w, guard=RR.CLEAR)
        rep.append("   %-7s %s to %d comparators, %.1f to %.1f mm, on the top, no via; %s from its pin, %.1f mm"
                   % (net, res[0], len(ps), (xr - xt) + abs(y_near - yr) + (xt - ps[0][1]), far, amp_net, xp - xa))
    REPORT.extend(rep)
    return ("the amplifiers' 4 outputs: each pin straight to its 22 ohm, the 22 ohm to the comparators' signal pins; "
            "%d thresholds up through a via in the pad" % (len(F.CMP_Y) + len(F.CMP2))), rep


def lo(R, board, B):
    """The transmit LO's two legs from their series capacitors to the modulator's pins, the same length. The
    synthesizer's pins face north and the modulator's west: the pair turns a quarter to the right, and the leg on the
    inside of the turn is the shorter by the two ends' pitches (the capacitors stand 1.14 mm apart, the pins 0.5):
    1.46 mm as the router had laid them, 9 ps, 18 degrees of 5.8 GHz between the legs. The outer leg goes the short
    way (a diagonal and a straight); the inner one drops south of its capacitor's pad first and comes back up beside
    the modulator, by as much as makes the two equal. (The receive LO's legs run straight from capacitors to pins,
    mirror images: 1.48 mm each.)"""
    P = F.LO_TX
    w = P["width"]
    a_o, b_o = pad_xy(board, B, *P["outer"][1]), pad_xy(board, B, *P["outer"][2])
    a_i, b_i = pad_xy(board, B, *P["inner"][1]), pad_xy(board, B, *P["inner"][2])
    assert abs(a_o[1] - a_i[1]) < 0.01 and abs(b_o[0] - b_i[0]) < 0.01 and a_o[0] < a_i[0] and b_o[1] < b_i[1], (a_o, a_i, b_o, b_i)
    y1 = a_o[1] - 0.12
    d = y1 - b_o[1]
    outer = [a_o, (a_o[0], y1), (a_o[0] + d, b_o[1]), b_o]
    want = length(outer)
    x_t, y_up = P["x_turn"], a_i[1] + 0.28

    def inner(y_low):
        d1, d2 = y_low - a_i[1], y_low - y_up
        return [a_i, (a_i[0] + d1, y_low), (x_t - d2, y_low), (x_t, y_up), (x_t, b_i[1] + 0.3), (x_t + 0.3, b_i[1]), b_i]
    lo_y, hi_y = y_up + 0.05, a_i[1] + 1.0
    assert length(inner(lo_y)) < want < length(inner(hi_y)), (length(inner(lo_y)), want, length(inner(hi_y)))
    for _ in range(50):
        mid = (lo_y + hi_y) / 2
        if length(inner(mid)) < want:
            lo_y = mid
        else:
            hi_y = mid
    path = inner(round((lo_y + hi_y) / 2, 3))
    assert path[2][0] - path[1][0] > 0.2, path                      # the run east at the bottom of the detour
    track(R, P["outer"][0], "F.Cu", outer, w, guard=0.2)
    track(R, P["inner"][0], "F.Cu", path, w, guard=0.2)
    rep = ["   %s %.3f mm (the outside of the turn), %s %.3f mm (the inside, by way of y %.2f): %.3f mm between them"
           % (P["outer"][0], want, P["inner"][0], length(path), path[1][1], abs(want - length(path)))]
    REPORT.extend(rep)
    return "the transmit LO's two legs from their capacitors to the modulator's pins, one length", rep


def ties(R, board, B):
    """Short connections of supplies, levels and the reference, laid by hand because the first whole route of this
    board (build/routeP3, 2026-11-27) left each of them walled in by other nets' copper, though each could be routed
    alone:

      - an input comparator's -2.5 V (F.CMP2): its paddle is on that rail (not on ground, as the window comparators'
        are), so it gets no ground via, and its bypass capacitor is on the back. A via at the paddle's west end, 0.45
        mm from the capacitor's pad, and pin 3 run into the paddle on the top;
      - the charge pump's enable (pin 6, between the feedback pin and a flying-capacitor pin, with their parts 1 mm
        out): a via in its pad;
      - the reference switch's select, on the back from its pin straight to its pull-down, 1.5 mm east."""
    n = 0
    for u in F.CMP2:
        cx, cy = pad_xy(board, B, u, "9")
        cap = [ref for ref, spec in F.CELLS[u].items() if abs(spec[3] + 1.1) < 1e-6 and len(spec) > 5]
        assert len(cap) == 1, (u, cap)
        px, py = pad_xy(board, B, cap[0], "1")
        assert 0.9 < cx - px < 1.3 and abs(cy - py) < 0.1, (u, cap, cx, cy, px, py)
        xv = cx - 0.65                                   # 0.115 mm clear of the +2.5 V capacitor's ground pad
        R.via("N2V5", xv, py)
        track(R, "N2V5", "B.Cu", [(xv, py), (px, py)], 0.2, guard=RR.CLEAR)
        x3, y3 = pad_xy(board, B, u, "3")
        track(R, "N2V5", "F.Cu", [(x3, y3), (x3, cy + 0.2 * (1 if y3 > cy else -1))], 0.2, guard=RR.CLEAR)
        n += 1
    # the charge pump's enable (pin 6, between the feedback pin and a flying-capacitor pin, with their parts 1 mm
    # out): a via in its pad. (Until rev B the pin was the pump's own input and was tied on the back to the input
    # capacitor; it is the carrier's VADJ now, CMP_EN, and the router takes it from the via.)
    fp340 = board.FindFootprintByReference("U340")
    (en_net, x6, y6), = [(q.GetNetname(),) + tuple(B(q.GetPosition())) for q in fp340.Pads() if q.GetNumber() == "6"]
    R.via(en_net, x6, y6)
    xa, ya = pad_xy(board, B, "U660", "6")
    xb, yb = pad_xy(board, B, "R660", "1")
    assert 1.5 < xb - xa < 3.0 and 0.0 < yb - ya < 0.4, (xa, ya, xb, yb)
    y1 = ya - 0.1                                        # 0.17 mm clear of the fault line's via south of it
    k = yb - y1
    track(R, "REF_SEL", "B.Cu", [(xa, ya), (xa + 0.1, y1), (xb - 0.22 - k, y1), (xb - 0.22, yb), (xb, yb)], 0.15, guard=RR.CLEAR)
    # the reference switch's output (pin 4) to its series resistor, on the back: east past the reset line's via, north
    # and into the resistor's near pad
    xa, ya = pad_xy(board, B, "U660", "4")
    xr, yr = pad_xy(board, B, "R661", "1")
    assert 0.7 < xr - xa < 1.4 and 1.0 < ya - yr < 2.0, (xa, ya, xr, yr)
    track(R, "REF_TX_SRC", "B.Cu", [(xa, ya), (xr + 0.25, ya), (xr + 0.5, ya - 0.25), (xr + 0.5, yr + 0.5), (xr, yr)], 0.15,
          guard=RR.CLEAR)
    # (Until D+2 a via in R1008's pad 2 here: the -2.5 V end of a detector threshold's divider, walled in on the back.
    # R1008 is IN0's hysteresis resistor now, and its pad 2 IN+.)
    # pins that ended whole routes in pieces, each boxed in by its neighbours' fan-out (build/routeB4, 2026-12-02): a
    # via in the pad gives each its way down (the board's vias are filled and capped)
    # (a through via: the other face's parts are under it too. build/resumeB4c: the via in R661's pad, on the back,
    # shorted a pull-up on the top. So the pad's centre first, then a short stub on the pad's own face to the
    # nearest spot that exact geometry finds clear of every other net on every layer.)
    import copper as CP
    import routing as RT
    import pcbnew
    for ref, pin in F.PAD_VIAS:
        fp = board.FindFootprintByReference(ref)
        q, = [q for q in fp.Pads() if q.GetNumber() == pin]
        net, (px, py) = q.GetNetname(), B(q.GetPosition())
        face = "B.Cu" if fp.GetLayer() == pcbnew.B_Cu else "F.Cu"
        L = 0 if face == "F.Cu" else RR.NL - 1
        near = [i for i in range(len(R.items)) if CP._in_box(R, i, (px - 3, py - 3, px + 3, py + 3))]
        r = RT.VIA[0] / 2
        spot = None
        for d in (0.0, 0.6, 0.8, 1.0, 1.2, 1.5):
            for k in range(1 if d == 0 else 16):
                a_ = k * math.pi / 8
                x, y = round((px + d * math.cos(a_)) / 0.05) * 0.05 if d else px, round((py + d * math.sin(a_)) / 0.05) * 0.05 if d else py
                stub = [(px + (x - px) * t / 8, py + (y - py) * t / 8) for t in range(9)]
                if (CP._via_hole_ok(R, x, y, apart=0.5) and CP._clear(R, net, near, [(x, y)], r, range(RR.NL), need=0.13)
                        and (not d or CP._clear(R, net, near, stub, 0.075, [L], need=0.11))):
                    spot = (x, y)
                    break
            if spot:
                break
        assert spot, "no room for a via at %s.%s" % (ref, pin)
        if spot != (px, py):
            track(R, net, face, [(px, py), spot], 0.15, guard=RR.CLEAR)
        R.via(net, *spot)
    rep = ["   -2.5 V: a via in each of %d input comparators' paddles; a via in the charge pump's "
           "enable pin; the reference select to its pull-down; the reference switch's output to its resistor; a via "
           "in the pads of %s" % (n, ", ".join("%s.%s" % rp for rp in F.PAD_VIAS))]
    REPORT.extend(rep)
    return "five supply, level and reference connections that the router had left walled in", rep


def adc(R, board, B):
    """The fast ADC's two inputs, each a pair on In5 from east of its amplifier to the converter's pins. The two legs
    of an input leave their amplifier on opposite sides of it (each through its 200 ohm beside its output pin), so
    they cannot be a pair from the start: the router brings each leg from its 200 ohm to the pair's west end, and
    from there the two run together, 0.12 mm tracks 0.20 mm apart, to a pair of vias at the converter, where each
    leg's 124 ohm to ground and the 1.5 pF across the two stand. (The converter samples at 80 MS/s: what the pair
    buys is that both legs see the same neighbours, not timing.)"""
    A = F.ADC_PAIRS
    h = (W_IN + G_IN) / 2
    rep = []
    for name, d in A["pairs"].items():
        fp = board.FindFootprintByReference(d["cap"])
        pads = sorted(((B(q.GetPosition()), q.GetNetname()) for q in fp.Pads()), key=lambda t: t[0][1])
        (xn, yn), net_n = pads[0]
        (xs, ys), net_s = pads[1]
        assert abs(xn - xs) < 1e-3 and 0.8 < ys - yn < 1.1, (name, pads)
        ye, hv = (yn + ys) / 2, (ys - yn) / 2
        yr = d["y_run"]
        k = abs(ye - yr)
        centre = [(A["x_start"], yr), (A["x_step"] - k, yr), (A["x_step"], ye), (A["x_via"] - 0.75, ye)]
        tot = {}
        for net, sgn in ((net_n, -1), (net_s, +1)):
            leg = offset(centre, -sgn * h)                    # heading east, offset()'s left is north
            leg += [(A["x_via"] - 0.75 + (hv - h), ye + sgn * hv), (A["x_via"], ye + sgn * hv)]
            track(R, net, "In5.Cu", leg, W_IN)
            R.via(net, A["x_via"], ye + sgn * hv)
            track(R, net, "F.Cu", [(A["x_via"], ye + sgn * hv), (xn, ye + sgn * hv)], W_OUT, guard=RR.CLEAR)
            tot[net] = length(leg)
        rep.append("   %s: %s and %s together for %.1f mm on In5 (%.2f mm between the two), a via each, 1.6 mm on the top "
                   "to the 1.5 pF" % (name, net_n, net_s, tot[net_n], abs(tot[net_n] - tot[net_s])))
    REPORT.extend(rep)
    return "the ADC's two inputs as pairs from east of the amplifiers to the converter", rep


# ---- D+2's five slower inputs' pairs (IN2 to IN6) ----------------------------------------------------------------
W_IN, G_IN = 0.12, 0.20             # inside: 100 ohm between the legs (sim/pair_xsec.py; tools/pair_check.py GAP_FOR)
# the comparator's end: a pair of vias 0.70 mm apart, 1.0 mm west of the output pins (pins 1 and 8, 1.9 mm apart on
# the chip's two rows), each pin's stub 0.4 mm west and then 45 degrees in to its via. (First drawn as the fan-out's
# own stubs, 0.975 mm out from each pin: the vias then stood 3.85 mm apart, and at IN2 the legs had no room to close
# before H3, at IN3 before IN2's jack's legs. 1.0 mm west the vias clear the -2.5 V capacitor under the chip's west
# end, gen/floorplan.py _cmp2.)
CMP_VIA_X, CMP_VIA_DY, CMP_STUB_X = 1.0, 0.35, 0.4
INPUT_PAIRS_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "input_pairs.json")


def input_ends(board, B, k):
    """IN<k>'s four vias: its comparator's P and N pin vias, and its two FMC pads' (P south of N at both ends)"""
    ref, jp, jn = F.INPUT_PAIRS[k]
    pin = {q.GetNumber(): (q.GetNetname(), B(q.GetPosition())) for q in board.FindFootprintByReference(ref).Pads()}
    (np_, p1), (nn_, p8) = pin["1"], pin["8"]
    assert np_ == "IN%d_P" % k and nn_ == "IN%d_N" % k, (ref, np_, nn_)
    assert abs(p1[0] - p8[0]) < 1e-3 and p1[1] > p8[1], (ref, p1, p8)          # P (pin 1) south of N, the west end
    cp = {q.GetNumber(): (q.GetNetname(), B(q.GetPosition())) for q in board.FindFootprintByReference("J101").Pads()}
    assert cp[jp][0] == np_ and cp[jn][0] == nn_, (k, cp[jp], cp[jn])
    xv, yc = p1[0] - CMP_VIA_X, (p1[1] + p8[1]) / 2
    vp, vn = (xv, yc + CMP_VIA_DY), (xv, yc - CMP_VIA_DY)
    stub = lambda p, v: [p, (p[0] - CMP_STUB_X, p[1]), v]                     # noqa: E731
    assert abs((p1[0] - CMP_STUB_X - xv) - (p1[1] - vp[1])) < 1e-6           # 45 degrees
    return dict(P=np_, N=nn_, p1=p1, p8=p8, vp=vp, vn=vn, sp=stub(p1, vp), sn=stub(p8, vn), jp=cp[jp][1], jn=cp[jn][1])


def inputs(R, board, B, legs=True):
    """D+2's five slower inputs' LVDS pairs, each from its comparator to the FMC as a pair (0.12 mm legs 0.20 mm apart)
    on its layer (floorplan INPUT_PAIR_LAYER): the comparator's output pins (1 and 8, on opposite rows of the 2 x 2 mm chip) each by a stub on the top
    to one of a pair of vias west of them (CMP_VIA_X), a via in each of its two FMC pads, and between them the two
    legs, the planned centre line (gen/input_pairs.json) offset 0.16 mm each way. The legs close to the pair at 45
    degrees from the comparator's vias, 0.70 mm apart, and open at 45 degrees to the pads' vias, 1.27 mm apart; the
    centre line leaves the comparator and reaches the connector heading west, so P (south at both ends) keeps its
    side. legs=False lays the vias and
    stubs only: the board tools/one_pair.py plans the centre lines on (COSTASLINK_STOP_AT=input_pairs)."""
    paths = {}
    if legs and os.path.exists(INPUT_PAIRS_JSON):
        paths = {int(k): v for k, v in json.load(open(INPUT_PAIRS_JSON))["centre"].items()}
    h = (W_IN + G_IN) / 2
    rep, n = [], 0
    for k in sorted(F.INPUT_PAIRS):
        e = input_ends(board, B, k)
        for net, st, v, j in ((e["P"], e["sp"], e["vp"], e["jp"]), (e["N"], e["sn"], e["vn"], e["jn"])):
            track(R, net, "F.Cu", st, W_OUT, guard=RR.CLEAR)
            R.via(net, *v)
            R.via(net, *j)
        c = paths.get(k)
        if not c:
            rep.append("   IN%d: vias and pin stubs only (%s)" % (k, "no centre line planned" if legs else "for the plan"))
            continue
        c = [tuple(q) for q in c]
        lp = [e["vp"]] + offset(c, +h) + [e["jp"]]
        ln = [e["vn"]] + offset(c, -h) + [e["jn"]]
        layer = F.INPUT_PAIR_LAYER[k]
        track(R, e["P"], layer, lp, W_IN)
        track(R, e["N"], layer, ln, W_IN)
        n += 1
        rep.append("   IN%d: %.2f and %.2f mm on %s (%.3f mm between the legs), %d corners"
                   % (k, length(lp), length(ln), layer, abs(length(lp) - length(ln)), len(c) - 2))
    REPORT.extend(rep)
    return "%d of %d input pairs laid as pairs" % (n, len(F.INPUT_PAIRS)), rep


def lay(R, board, B, say):
    """Everything this module lays, first of all the board's copper."""
    for fn in (tx, lvds, dem, refclk, arms, lo, adc, ties):
        what, rep = fn(R, board, B)
        say("fastpath: " + what)
        for ln in rep:
            say(ln)
