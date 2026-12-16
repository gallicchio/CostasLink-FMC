#!/usr/bin/env python3
"""Lay one of the input pairs (IN2 to IN6) on a finished board as a pair: two 0.12 mm legs 0.20 mm apart on one inner
layer, from its comparator's two vias to its two FMC pad vias.

    ~/.local/micromamba/envs/em/bin/python tools/one_pair.py geo.json K out.json [options]
        geo.json      tools/board_geometry.py's export of the board as tools/hand_repair.py step 6 leaves it without
                      tools/hand_repair_pairs.json (the old legs taken up, the four vias of each pair laid)
        K             the input, 2 to 6
        --also a.json,b.json   pairs already found (laid in that order): their legs are copper here
        --layer       default In2.Cu (between In1 and In3, both ground: sim/pair_xsec.py's 100 ohm inside)
        --png         a picture of the route

The pair's centre line is found by A* on a 0.05 mm grid, for a track as wide as the pair (0.44 mm) with the board's
rules on that layer (as tools/one_net.py: 0.09 mm to other nets, 0.2 to the RF class, 0.2 from a hole's edge, 0.3
from the board's edge, the loop filters' halo, no-track rule areas and the relief windows under the 50 ohm parts on
In2), and at three times the cost where other copper would stand within 0.25 mm of a leg (tools/pair_check.py's
NEAR_MM: a pair is a pair while its legs see the same neighbours). It leaves the comparator heading west and reaches
the connector heading west, so that the legs keep their sides (P south at both ends) and the ends are alike:
  - at the comparator, the two vias stand 0.70 mm apart, 1.0 mm west of its output pins (gen/fastpath.py
    inputs()), and the legs close to the pair at 45 degrees, then run straight west --lead mm (default 0.3);
  - at the connector, the vias in the pads stand 1.27 mm apart, and the legs open to them at 45 degrees.
The two legs are the centre line offset 0.16 mm each way, mitred at each corner, so a left and a right turn cost
each other's difference; their lengths are reported, and each leg is checked against the rules for its own width.
"""
import heapq, json, math, os, re, sys, time
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "gen"))
import netclass as NC                                                   # noqa: E402

RES = 0.025
STEP = 2
MARGIN = 0.03
W_LEG, GAP = 0.12, 0.20
H = (W_LEG + GAP) / 2                    # centre line to a leg's centre
HW = H + W_LEG / 2                       # centre line to a leg's outer edge
NEAR, SOFT = 0.25, 3.0
VIA_R, HOLE_R = 0.225, 0.125
CL, CL_RF, CL_HOLE, CL_EDGE = 0.09, 0.2, 0.2, 0.3
CL_LOOP = NC.LOOP_FROM_LOGIC + 0.05
COST = {"F.Cu": (2.0, 2.0), "In2.Cu": (1.0, 1.3), "B.Cu": (2.6, 2.0), "In5.Cu": (1.3, 1.0), "In4.Cu": (2.5, 2.5)}
TURN = 0.15
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "gen"))
import floorplan as FLP                                                 # noqa: E402
PAIRS = FLP.INPUT_PAIRS

args = sys.argv[1:]
png = "--png" in args
args = [a for a in args if a != "--png"]
opt = {}
for k in ("--also", "--layer", "--lead"):
    if k in args:
        i = args.index(k)
        opt[k] = args[i + 1]
        del args[i:i + 2]
geo_path, K, OUT = args
K = int(K)
LAYER = opt.get("--layer", FLP.INPUT_PAIR_LAYER[K])
LEAD = float(opt.get("--lead", 0.3))           # the centre line straight west from where the legs close, before a turn
g = json.load(open(geo_path))
NP_, NN_ = "IN%d_P" % K, "IN%d_N" % K
OWN = {NP_, NN_}
x0, y0, x1, y1 = g["edge"]
W = int(math.ceil((x1 - x0) / RES)) + 1
Hh = int(math.ceil((y1 - y0) / RES)) + 1
t0 = time.time()


def px(x, y):
    return ((x - x0) / RES, (y - y0) / RES)


def raster(items, grow=0.0):
    im = Image.new("1", (W, Hh), 0)
    d = ImageDraw.Draw(im)
    for it in items:
        t, p = it["t"], it["p"]
        if t == "seg":
            xa, ya, xb, yb, w = p
            r = w / 2 + grow
            A, B = px(xa, ya), px(xb, yb)
            d.line([A, B], fill=1, width=max(1, int(round(2 * r / RES))))
            for c in (A, B):
                d.ellipse([c[0] - r / RES, c[1] - r / RES, c[0] + r / RES, c[1] + r / RES], fill=1)
        elif t == "circ":
            x, y, r = p
            c = px(x, y)
            d.ellipse([c[0] - (r + grow) / RES, c[1] - (r + grow) / RES, c[0] + (r + grow) / RES, c[1] + (r + grow) / RES], fill=1)
        elif t == "poly":
            pts = [px(*q) for q in (p[0] if p and isinstance(p[0][0], list) else p)]
            if len(pts) >= 3:
                d.polygon(pts, fill=1)
    return np.array(im, dtype=bool)


def dist_from(mask):
    if not mask.any():
        return np.full(mask.shape, 1e9, dtype=np.float32)
    return (ndimage.distance_transform_edt(~mask) * RES).astype(np.float32)


def centre(ref):
    pts = [q for it in g["items"] if it.get("ref") == ref for q in (it["p"][0] if isinstance(it["p"][0][0], list) else it["p"])]
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    return ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)


def snap(v, o):
    return o + round((v - o) / (STEP * RES)) * STEP * RES


def ends(k):
    """pair k's four vias (the comparator's as gen/fastpath.py inputs() lays them, CMP_VIA_X and CMP_VIA_DY; one in
    each FMC pad), where its legs close (S0) and open (G0), and the search's start and goal cells (S, G)"""
    cmp_, jp, jn = PAIRS[k]
    (xc, y1p), (_, y8) = centre(cmp_ + ".1"), centre(cmp_ + ".8")
    vpc, vnc = (xc - 1.0, (y1p + y8) / 2 + 0.35), (xc - 1.0, (y1p + y8) / 2 - 0.35)
    vpj, vnj = centre("J101." + jp), centre("J101." + jn)
    assert vpc[1] > vnc[1] and vpj[1] > vnj[1], "P is the south leg at both ends"
    yc, a = (vpc[1] + vnc[1]) / 2, (vpc[1] - vnc[1]) / 2
    yj, aj = (vpj[1] + vnj[1]) / 2, (vpj[1] - vnj[1]) / 2
    s0, g0 = (vpc[0] - (a - H), yc), (vpj[0] + (aj - H), yj)
    return dict(cmp=cmp_, jp=jp, jn=jn, VP_C=vpc, VN_C=vnc, VP_J=vpj, VN_J=vnj, S0=s0, G0=g0,
                S=(snap(s0[0] - LEAD, x0), snap(yc, y0)), G=(snap(g0[0] + 0.3, x0), snap(yj, y0)))


E = ends(K)
cmp_, jp, jn = E["cmp"], E["jp"], E["jn"]
VP_C, VN_C, VP_J, VN_J, S0, G0, S, G = (E[k_] for k_ in ("VP_C", "VN_C", "VP_J", "VN_J", "S0", "G0", "S", "G"))
yc, yj = S0[1], G0[1]
print("IN%d: comparator %s vias (%.3f, %.3f) (%.3f, %.3f); pads %s %s (%.3f, %.3f) (%.3f, %.3f); centre (%.2f, %.2f) to (%.2f, %.2f)"
      % (K, cmp_, VP_C[0], VP_C[1], VN_C[0], VN_C[1], jp, jn, VP_J[0], VP_J[1], VN_J[0], VN_J[1], S[0], S[1], G[0], G[1]),
      flush=True)

# copper on the layer
items = list(g["items"])
for f in [f for f in opt.get("--also", "").split(",") if f]:
    for r in json.load(open(f))["pairs"]:
        for leg in r["legs"]:
            for p, q in zip(leg["pts"], leg["pts"][1:]):
                items.append({"t": "seg", "p": [p[0], p[1], q[0], q[1], leg["w"]], "l": leg["layer"], "n": leg["net"]})
# the FMC connector's ground pads each get a via later (gen/copper.py connector_grounds): held now, on every layer,
# GND_NEED from the pair, the clearance at which that step judges them by exact geometry beside a planned pair (whose
# 0.25 mm guard against other signals the grid applies to them too: five were refused beside IN3's pair, build/d2r4)
GND_NEED = 0.13
have = {(round(h[0], 2), round(h[1], 2)) for h in g["holes"]}
n_fut = 0
for it in list(g["items"]):
    if it.get("ref", "").startswith("J101.") and it["n"] == "GND" and it["l"] == "B.Cu":
        c = centre(it["ref"])
        if (round(c[0], 2), round(c[1], 2)) not in have:
            for L in g["layers"]:
                items.append({"t": "circ", "p": [c[0], c[1], VIA_R + GND_NEED - CL], "l": L, "n": "GND"})
            g["holes"].append([c[0], c[1], HOLE_R, "GND", "via"])
            have.add((round(c[0], 2), round(c[1], 2)))
            n_fut += 1
print("   %d FMC ground pads' vias to come held" % n_fut)
# the other pairs' ends, held: each one's straight run into its pads and out of its comparator (a pair planned first
# had crossed the place where a later one must reach its pads: IN4 before IN5, 2026-12-16)
for k_ in PAIRS:
    if k_ == K or FLP.INPUT_PAIR_LAYER[k_] != LAYER:
        continue
    e_ = ends(k_)
    for a_, b_ in ((e_["G0"], (e_["G"][0] + 0.8, e_["G"][1])), (e_["S0"], (e_["S"][0] - 0.3, e_["S"][1]))):
        items.append({"t": "seg", "p": [a_[0], a_[1], b_[0], b_[1], 2 * HW], "l": LAYER, "n": "IN%d_ends" % k_})
others = [it for it in items if it["n"] not in OWN]
on = [it for it in others if it["l"] == LAYER]
RF = set(NC.RF_NETS)
dn = dist_from(raster([it for it in on if it["n"] not in RF]))
dr = dist_from(raster([it for it in on if it["n"] in RF]))
dh = dist_from(raster([{"t": "circ", "p": [h[0], h[1], h[2]]} for h in g["holes"] if h[3] not in OWN]))
edge = np.ones((Hh, W), dtype=bool)
ex0, ey0 = px(g["edge"][0] + 0.05, g["edge"][1] + 0.05)
ex1, ey1 = px(g["edge"][2] - 0.05, g["edge"][3] - 0.05)
edge[max(0, int(ey0)):int(ey1) + 1, max(0, int(ex0)):int(ex1) + 1] = False
de = dist_from(edge)
dl = dist_from(raster([it for it in others if NC.is_loop_node(it["n"]) and it["l"] == LAYER]))
for r in g["rules"]:
    if r["name"].startswith("antipad "):
        r["notrack"] = True
nt = [poly for r in g["rules"] if r["notrack"] and LAYER in r["layers"] for poly in r["poly"]]
if LAYER == "In2.Cu":
    nt += [poly for r in g["rules"] if r["name"].startswith("relief ") for poly in r["poly"]]
dt = dist_from(raster([{"t": "poly", "p": q} for q in nt]))


def free_for(hw):
    return ((dn >= CL + hw + MARGIN) & (dr >= CL_RF + hw + MARGIN) & (dh >= CL_HOLE + hw + MARGIN)
            & (de >= CL_EDGE + hw + MARGIN) & (dl >= CL_LOOP + hw + MARGIN) & (dt >= hw + MARGIN))


free_c = free_for(HW + 0.02)          # (+0.02: the outer leg's mitred corner stands h / cos 22.5 deg from the centre)
free_l = free_for(W_LEG / 2)
near_c = dn < NEAR + HW
# every fine-pitch chip's fan-out band (its pads' box and BAND mm round it), the pair's own comparator and the
# connector apart: its pins' vias go there after the pairs are laid, so a pair crossing one pays more a step, from 1x
# at the band's edge to CELL_COST at RAMP mm in (as gen/copper.py keeps the buses out of them; IN3's pair, planned
# without this, ran under IN2's comparator). The cost rises with depth: at a flat CELL_COST, IN6 went 17 mm round
# rather than graze the edge of U1201's band (an I/O expander) in the one gap under TXI_J at x 60-63, y 12.3-13.4.
BAND, CELL_COST, RAMP = 1.2, 10.0, 0.6
pads_of = {}
for it in g["items"]:
    r_ = it.get("ref", "")
    if "." in r_ and it["l"] in ("F.Cu", "B.Cu") and it["n"]:
        pads_of.setdefault(r_.split(".")[0], {})[r_] = 1
rects = []
n_cells = 0
for ref, pp in pads_of.items():
    if len(pp) < 6 or ref in ("J101", cmp_):
        continue
    cs = [centre(q) for q in pp]
    if min(math.hypot(a_[0] - b_[0], a_[1] - b_[1]) for i_, a_ in enumerate(cs) for b_ in cs[i_ + 1:]) > 0.81:
        continue
    xs, ys = [c_[0] for c_ in cs], [c_[1] for c_ in cs]
    rects.append((min(xs) - BAND, min(ys) - BAND, max(xs) + BAND, max(ys) + BAND))
    n_cells += 1
print("   %d fine-pitch chips' fan-out bands, 1x at the edge to %.0fx %.1f mm in" % (n_cells, CELL_COST, RAMP))
print("   %s: %d items of other nets; rules applied  (%.0f s)" % (LAYER, len(on), time.time() - t0), flush=True)

gx, gy = np.arange(0, W, STEP), np.arange(0, Hh, STEP)
NX, NY = len(gx), len(gy)
FREE = free_c[np.ix_(gy, gx)].astype(np.uint8).ravel().tobytes()
NEARB = near_c[np.ix_(gy, gx)].astype(np.uint8).ravel().tobytes()
gxm, gym = x0 + gx * RES, y0 + gy * RES
depth = np.zeros((NY, NX), dtype=np.float32)
for (ax, ay, bx, by) in rects:
    i0_, i1_ = np.searchsorted(gxm, ax), np.searchsorted(gxm, bx, side="right")
    j0_, j1_ = np.searchsorted(gym, ay), np.searchsorted(gym, by, side="right")
    if i1_ <= i0_ or j1_ <= j0_:
        continue
    dx_ = np.minimum(gxm[i0_:i1_] - ax, bx - gxm[i0_:i1_])
    dy_ = np.minimum(gym[j0_:j1_] - ay, by - gym[j0_:j1_])
    depth[j0_:j1_, i0_:i1_] = np.maximum(depth[j0_:j1_, i0_:i1_], np.minimum(dy_[:, None], dx_[None, :]))
CELLB = np.round(np.minimum(depth / RAMP, 1.0) * 255).astype(np.uint8).ravel().tobytes()   # 0 outside, 255 at RAMP in


def cell(p):
    return int(round((p[1] - y0) / (STEP * RES))) * NX + int(round((p[0] - x0) / (STEP * RES)))


def pos(i):
    y, x = divmod(i, NX)
    return (x0 + x * STEP * RES, y0 + y * STEP * RES)


s_i, g_i = cell(S), cell(G)
# Either grid row next to the pads' centre is a goal: between the connector's columns the way can be one row wide,
# and IN3's was the row below its centre, with the goal snapped to the row above (2026-12-16, the connector's ground
# vias held at 0.13 mm). The last step to G0 is then off the grid's line by under a row.
_r0 = math.floor((G0[1] - y0) / (STEP * RES))
GOALS = {cell((G[0], y0 + r_ * STEP * RES)) for r_ in (_r0, _r0 + 1)}
if not FREE[g_i] and any(FREE[q] for q in GOALS):
    g_i = [q for q in sorted(GOALS) if FREE[q]][0]
for nm, i in (("start", s_i), ("goal", g_i)):
    if not FREE[i]:
        q = pos(i)
        X, Y = int(round((q[0] - x0) / RES)), int(round((q[1] - y0) / RES))
        need = {"other nets": (dn, CL), "RF": (dr, CL_RF), "holes": (dh, CL_HOLE), "edge": (de, CL_EDGE),
                "loop nodes": (dl, CL_LOOP), "no-track areas": (dt, 0.0)}
        short = ["%s %.3f mm (needs %.3f)" % (k_, float(m[Y, X]), c_ + HW + MARGIN) for k_, (m, c_) in need.items()
                 if m[Y, X] < c_ + HW + MARGIN]
        print("   the %s cell (%.2f, %.2f) is not free for the pair: %s" % (nm, q[0], q[1], "; ".join(short)))
if os.environ.get("ONE_PAIR_MASK"):                                  # a picture of the search's cells in a window
    from PIL import Image
    wx0, wy0, wx1, wy1 = map(float, os.environ["ONE_PAIR_MASK"].split(","))
    sc = 20
    ix0, iy0 = int((wx0 - x0) / (STEP * RES)), int((wy0 - y0) / (STEP * RES))
    ix1, iy1 = int((wx1 - x0) / (STEP * RES)), int((wy1 - y0) / (STEP * RES))
    im = Image.new("RGB", (ix1 - ix0, iy1 - iy0))
    px_ = im.load()
    for yy_ in range(iy0, iy1):
        for xx_ in range(ix0, ix1):
            j_ = yy_ * NX + xx_
            px_[xx_ - ix0, yy_ - iy0] = (40, 40, 40) if not FREE[j_] else (
                (240, 240 - CELLB[j_] // 3, 60) if CELLB[j_] else ((200, 220, 255) if NEARB[j_] else (255, 255, 255)))
    im = im.resize(((ix1 - ix0) * 4, (iy1 - iy0) * 4), Image.NEAREST)
    im.save(os.environ.get("ONE_PAIR_MASK_PNG", "mask.png"))
    print("mask: %.3f mm a cell" % (STEP * RES))
    sys.exit(0)
if os.environ.get("ONE_PAIR_ROWS"):                                  # the free cells in a box, a row a line
    bx0_, by0_, bx1_, by1_ = map(float, os.environ["ONE_PAIR_ROWS"].split(","))
    ix0_, ix1_ = int(round((bx0_ - x0) / (STEP * RES))), int(round((bx1_ - x0) / (STEP * RES)))
    for iy_ in range(int(round((by0_ - y0) / (STEP * RES))), int(round((by1_ - y0) / (STEP * RES))) + 1):
        print("   y %6.2f  %s" % (y0 + iy_ * STEP * RES, "".join(
            "G" if iy_ * NX + ix_ == g_i else ("." if FREE[iy_ * NX + ix_] else "#") for ix_ in range(ix0_, ix1_ + 1))))
    print("   x from %.2f, 0.05 mm a character" % (x0 + ix0_ * STEP * RES))
    sys.exit(0)
if os.environ.get("ONE_PAIR_COLUMN"):                                # the free cells down one x, in a y range
    cx_, cy0_, cy1_ = map(float, os.environ["ONE_PAIR_COLUMN"].split(","))
    for dx_ in (-0.1, -0.05, 0.0, 0.05, 0.1):
        ix_ = int(round((cx_ + dx_ - x0) / (STEP * RES)))
        row_ = ""
        for iy_ in range(int((cy0_ - y0) / (STEP * RES)), int((cy1_ - y0) / (STEP * RES))):
            row_ += "." if FREE[iy_ * NX + ix_] else "#"
        print("   x %.3f  y %.2f..: %s" % (x0 + ix_ * STEP * RES, cy0_, row_))
    sys.exit(0)
if os.environ.get("ONE_PAIR_DEBUG"):
    for yy_ in range(-3, 4):
        row = ""
        for xx_ in range(-6, 12):
            j_ = g_i + yy_ * NX + xx_
            row += "G" if j_ == g_i else ("." if FREE[j_] else "#")
        print("   %s  y %.2f" % (row, pos(g_i + yy_ * NX)[1]))
cx, cy = COST[LAYER]
SS = STEP * RES
GX, GY = g_i % NX, g_i // NX


def hcost(i):
    x, y = i % NX, i // NX
    dx, dy = abs(x - GX), abs(y - GY)
    return (max(dx, dy) + (math.sqrt(2) - 1) * min(dx, dy)) * SS * min(cx, cy)


DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
# Corners of 45 degrees only, each after a straight run of MINRUN steps or more: a pair's inner leg is shorter at a
# corner by h tan(theta / 2), so with every corner 45 degrees a left and a right turn cancel and a path that leaves and
# arrives heading west has its legs the same length (a 90 degree corner against two 45s had left IN3's 0.78 mm apart);
# and the run between two corners must hold both corners' cut on the inner leg (2 x 0.066 mm).
MINRUN = 4
ADJ = [[abs(math.atan2(a[1], a[0]) - math.atan2(b[1], b[0])) for b in DIRS] for a in DIRS]
ADJ = [[min(v, 2 * math.pi - v) < math.pi / 4 + 1e-6 for v in row] for row in ADJ]
# the search's state is a cell and the heading it was entered with (a cell reached heading one way must not shut out
# another heading through it: with the corners limited, IN2, IN3 and IN5 found no path by cell alone)
s_st = s_i * 8 + 1                                            # leaving west
best, came = {s_st: 0.0}, {s_st: -1}
openq = [(hcost(s_i), 0.0, s_st)]
found, n = None, 0


def step_cost(x, y, dx, dy):
    """the cost of one step from (x, y), or None where the pair may not go"""
    xx, yy = x + dx, y + dy
    if not (0 <= xx < NX and 0 <= yy < NY):
        return None
    j = yy * NX + xx
    if not FREE[j]:
        return None
    if dx and dy:
        if not (FREE[y * NX + xx] or FREE[yy * NX + x]):
            return None
        c = math.hypot(cx, cy) * SS
    else:
        c = (cx if dx else cy) * SS
    if NEARB[j]:
        c *= SOFT
    if CELLB[j]:
        c *= 1.0 + (CELL_COST - 1.0) * CELLB[j] / 255.0
    return c


# A turn is one move: 45 degrees and MINRUN steps straight on, so that every state stands at least MINRUN steps past
# its last corner (as a count kept with each cell, a cell reached cheaply just after a turn shut out a dearer straight
# arrival, and no path reached the goal straight).
while openq:
    f, gc, st = heapq.heappop(openq)
    if gc > best.get(st, 1e18) + 1e-9:
        continue
    n += 1
    i, d0 = divmod(st, 8)
    if i in GOALS:
        found = st
        break
    y, x = divmod(i, NX)
    for k, (dx, dy) in enumerate(DIRS):
        if not ADJ[d0][k]:
            continue
        nsteps = 1 if k == d0 else MINRUN
        c, xx, yy = (TURN if k != d0 else 0.0), x, y
        for _ in range(nsteps):
            c1 = step_cost(xx, yy, dx, dy)
            if c1 is None and not (k == d0 and nsteps == 1 and k == 1 and (yy + dy) * NX + xx + dx in GOALS):
                c = None
                break
            c += c1 if c1 is not None else (cx * SS)
            xx, yy = xx + dx, yy + dy
            if yy * NX + xx in GOALS and _ < nsteps - 1:
                c = None                                      # the goal is entered only at a move's end
                break
        if c is None:
            continue
        j = yy * NX + xx
        if j in GOALS and k != 1:
            continue                                          # into the goal heading west
        ng = gc + c
        sj = j * 8 + k
        if ng < best.get(sj, 1e18) - 1e-9:
            best[sj], came[sj] = ng, st
            heapq.heappush(openq, (ng + hcost(j), ng, sj))
    if n % 1000000 == 0:
        print("   %d expanded, open %d  (%.0f s)" % (n, len(openq), time.time() - t0), flush=True)
print("search: %d expanded, %s  (%.0f s)" % (n, "found" if found is not None else "NO PATH", time.time() - t0), flush=True)
if found is None:
    if os.environ.get("ONE_PAIR_DEBUG"):
        for xx_ in range(0, 8):
            c_ = g_i + xx_
            print("   cell %+d: %s" % (xx_, [(DIRS[d_], round(best[c_ * 8 + d_], 1)) for d_ in range(8) if c_ * 8 + d_ in best]))
    sys.exit(2)
path = []
st = found
while st != -1:
    path.append(pos(st // 8))
    st = came[st]
path.reverse()
pts = [S0] + path + [G0]
cl = [pts[0]]
for k in range(1, len(pts) - 1):
    a_, b_, c_ = cl[-1], pts[k], pts[k + 1]
    if abs((b_[0] - a_[0]) * (c_[1] - b_[1]) - (b_[1] - a_[1]) * (c_[0] - b_[0])) > 1e-9:
        cl.append(b_)
cl.append(pts[-1])


def offset(pts, d):
    """the polyline offset by d to its left in the board's frame (y down: heading west, +d is south), mitred"""
    def nrm(p, q):
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        return ((q[1] - p[1]) / L, -(q[0] - p[0]) / L)
    out = []
    for k, p in enumerate(pts):
        if k == 0:
            n1 = n2 = nrm(pts[0], pts[1])
        elif k == len(pts) - 1:
            n1 = n2 = nrm(pts[-2], pts[-1])
        else:
            n1, n2 = nrm(pts[k - 1], p), nrm(p, pts[k + 1])
        s_ = 1 + n1[0] * n2[0] + n1[1] * n2[1]
        out.append((p[0] + d * (n1[0] + n2[0]) / s_, p[1] + d * (n1[1] + n2[1]) / s_))
    return out


def length(p):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(p, p[1:]))


legs = {"P": [VP_C] + offset(cl, +H) + [VP_J], "N": [VN_C] + offset(cl, -H) + [VN_J]}
mm_ = {k: length(v) for k, v in legs.items()}
for k, sgn in (("P", +1), ("N", -1)):
    o = offset(cl, sgn * H)
    for (a_, b_), (c_, d_) in zip(zip(cl, cl[1:]), zip(o, o[1:])):
        if (b_[0] - a_[0]) * (d_[0] - c_[0]) + (b_[1] - a_[1]) * (d_[1] - c_[1]) <= 0:
            print("   %s leg turned back on itself at (%.2f, %.2f)" % (k, c_[0], c_[1]))
# each leg against the rules for its own width
bad = []
for k, p in legs.items():
    for a_, b_ in zip(p, p[1:]):
        L = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
        for t in np.linspace(0, 1, max(2, int(L / 0.02))):
            q = (a_[0] + (b_[0] - a_[0]) * t, a_[1] + (b_[1] - a_[1]) * t)
            X, Y = int(round((q[0] - x0) / RES)), int(round((q[1] - y0) / RES))
            if not free_l[Y, X]:
                hw_ = W_LEG / 2 + MARGIN
                why = [nm for nm, m, c_ in (("nets", dn, CL), ("RF", dr, CL_RF), ("hole", dh, CL_HOLE), ("edge", de, CL_EDGE),
                                            ("loop", dl, CL_LOOP), ("rule area", dt, 0.0)) if m[Y, X] < c_ + hw_]
                bad.append((k, round(q[0], 2), round(q[1], 2), "+".join(why)))
near_mm = sum(SS for c in path if NEARB[cell(c)])
cell_mm = sum(SS for c in path if CELLB[cell(c)] >= 128)                  # more than RAMP / 2 into a band
print("IN%d: centre %.1f mm, %d corners; P %.3f mm, N %.3f mm (%.3f between); %.1f mm of it near other copper, %.1f mm "
      "over 0.3 mm into a chip's band; %d leg points against the rules%s" % (K, length(cl), len(cl) - 2, mm_["P"], mm_["N"],
                                                              abs(mm_["P"] - mm_["N"]), near_mm, cell_mm,
                                     len(bad), (": " + " ".join("%s(%.2f,%.2f) %s" % b for b in bad[:8])) if bad else ""))
res = {"pairs": [{"k": K, "centre": [(round(x, 4), round(y, 4)) for x, y in cl],
                  "mm": {k: round(v, 3) for k, v in mm_.items()},
                  "legs": [{"net": "IN%d_%s" % (K, k), "layer": LAYER, "w": W_LEG,
                            "pts": [(round(x, 4), round(y, 4)) for x, y in legs[k]]} for k in ("P", "N")]}]}
json.dump(res, open(OUT, "w"), indent=1)
if png:
    xs = [p[0] for p in cl]
    ys = [p[1] for p in cl]
    bx0, by0, bx1, by1 = min(xs) - 3, min(ys) - 3, max(xs) + 3, max(ys) + 3
    X0, Y0, X1, Y1 = [int(v) for v in (*px(bx0, by0), *px(bx1, by1))]
    X0, Y0, X1, Y1 = max(0, X0), max(0, Y0), min(W, X1), min(Hh, Y1)
    img = np.full((Y1 - Y0, X1 - X0, 3), 255, np.uint8)
    img[~free_c[Y0:Y1, X0:X1]] = (225, 225, 225)
    img[dn[Y0:Y1, X0:X1] <= 0] = (90, 90, 90)
    im = Image.fromarray(img)
    d = ImageDraw.Draw(im)
    for k, col in (("P", (200, 0, 0)), ("N", (0, 0, 200))):
        d.line([((x - x0) / RES - X0, (y - y0) / RES - Y0) for x, y in legs[k]], fill=col, width=int(W_LEG / RES))
    im.save(OUT + ".png")
    print("   picture %s.png" % OUT)
