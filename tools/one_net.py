#!/usr/bin/env python3
"""Route one net on a finished board with the board's own rules, for a net the router left in pieces.

    ~/.local/micromamba/envs/em/bin/python tools/one_net.py geo.json NET START GOAL out.json [options]
        geo.json      tools/board_geometry.py's export of the board as it stands
        START, GOAL   comma-separated "pad:REF.PIN" and "via:X,Y" entries (a via on every routing layer)
        --layers      the layers it may use, default F.Cu,In2.Cu,In5.Cu,B.Cu; In4.Cu (the supplies) at a high cost
        --box         x0,y0,x1,y1: the region searched, default the board
        --via-cost    mm of track a via is worth (default 3)
        --cl          the routed net's own clearance where wider than 0.09 (the RF class: 0.2)
        --width       the track's width, default 0.10 (a rail's feeder on In4: wider)
        --costs       L=c,...: a layer's cost per mm, both ways (a rail's feeder: In4.Cu=1,In2.Cu=6,...)
        --png         a picture of the start's neighbourhood even when a path is found

The result (out.json: the net, its tracks as point lists per layer, its vias) is laid by tools/hand_repair.py, at
0.10 mm, and checked by DRC; the path's ends are moved onto pad and via centres there by hand. When there is no path
it prints what walls the start in, and which single layer refuses a via in the pocket, which says what to move.

A* on a 0.05 mm grid, one layer per routing layer and a via where every layer allows one. Each layer's free cells are
found by distance transforms of the copper rasterized at 0.025 mm, with these rules (gen/project.py and its .kicad_dru,
gen/copper.py's halos and keep-outs):
  track 0.10 mm; 0.09 mm to other nets' copper, 0.2 to the RF class's, 0.2 from any hole's edge, 0.3 from the board's
  edge, 0.9 from a mounting hole's pad on the outer layers ("Standoff foot"); 1.0 mm edge to edge from the loop-filter
  nodes' copper on its own layer and across In4 and In5 (gen/netclass.py LOOP_FROM_LOGIC); rule areas with no tracks
  or no vias on their layers; no track on In2 under the relief windows in In1 (rf_relief); the SMA jacks' antipads
  kept clear of tracks and vias;
  via 0.45 / 0.25, F.Cu to B.Cu, its land counted on every layer; 0.25 hole to hole.
MARGIN is added to every distance (the raster and the grid's diagonal steps). Layer costs follow gen/stack.py's
DIR_PENALTY (In2 along the board, In5 across it), the outer layers and In4 dearer, and a small cost per turn.
Written for build/d2r3's two nets in pieces (2026-12-16): MAST_RX_EN's pin walled in at U1201, and the three nets
moved to let it out.
"""
import heapq, json, math, os, re, sys, time
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "gen"))
import netclass as NC                                                   # noqa: E402

RES = 0.025                     # mm per raster pixel
STEP = 2                        # raster pixels per grid step (0.05 mm)
MARGIN = 0.03
TW = 0.10
VIA_R, HOLE_R = 0.225, 0.125
CL, CL_RF, CL_HOLE, CL_H2H, CL_EDGE, CL_FOOT = 0.09, 0.2, 0.2, 0.25, 0.3, 0.9
CL_LOOP = NC.LOOP_FROM_LOGIC + 0.05
FACING = {"In4.Cu": ["In5.Cu"], "In5.Cu": ["In4.Cu"]}
# each layer's cost of a step along x and along y (gen/stack.py DIR_PENALTY), the outer layers dearer still
COST = {"F.Cu": (2.0, 2.0), "In2.Cu": (1.0, 1.3), "B.Cu": (2.6, 2.0), "In5.Cu": (1.3, 1.0), "In4.Cu": (2.5, 2.5)}
VIA_COST = 3.0                  # mm of track one via is worth
TURN = 0.15                     # mm per change of direction (against zig-zags)

args = sys.argv[1:]
args0 = list(args)
args = [x for x in args if x != "--png"]
opt = {}
for k in ("--layers", "--box", "--via-cost", "--cl", "--width", "--costs"):
    if k in args:
        i = args.index(k)
        opt[k] = args[i + 1]
        del args[i:i + 2]
geo_path, NET, START, GOAL, OUT = args
g = json.load(open(geo_path))
LAYERS = opt.get("--layers", "F.Cu,In2.Cu,In5.Cu,B.Cu").split(",")
ALL = g["layers"]
RF = set(NC.RF_NETS)
VIA_COST = float(opt.get("--via-cost", VIA_COST))
CL = float(opt.get("--cl", CL))          # the routed net's own class clearance, if wider (the RF class: 0.2)
TW = float(opt.get("--width", TW))       # the track's width (a rail's feeder: wider than a signal's 0.10)
for kv in opt.get("--costs", "").split(",") if opt.get("--costs") else []:   # a layer's step cost, both ways
    k_, v_ = kv.split("=")
    COST[k_] = (float(v_), float(v_))
x0, y0, x1, y1 = map(float, opt["--box"].split(",")) if "--box" in opt else g["edge"]
W = int(math.ceil((x1 - x0) / RES)) + 1
H = int(math.ceil((y1 - y0) / RES)) + 1
print("raster %d x %d px over (%.1f, %.1f)-(%.1f, %.1f); layers %s" % (W, H, x0, y0, x1, y1, LAYERS), flush=True)


def px(x, y):
    return ((x - x0) / RES, (y - y0) / RES)


def draw_item(d, it, grow=0.0):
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
        r += grow
        c = px(x, y)
        d.ellipse([c[0] - r / RES, c[1] - r / RES, c[0] + r / RES, c[1] + r / RES], fill=1)
    elif t == "poly":
        pts = [px(*q) for q in (p[0] if p and isinstance(p[0][0], list) else p)]
        if len(pts) >= 3:
            d.polygon(pts, fill=1)


def raster(items, grow=0.0):
    im = Image.new("1", (W, H), 0)
    d = ImageDraw.Draw(im)
    for it in items:
        draw_item(d, it, grow)
    return np.array(im, dtype=bool)


def dist_from(mask):
    """mm from each pixel to the nearest set pixel (inf if none)."""
    if not mask.any():
        return np.full(mask.shape, 1e9, dtype=np.float32)
    return (ndimage.distance_transform_edt(~mask) * RES).astype(np.float32)


def inside_box(it):
    t, p = it["t"], it["p"]
    if t == "seg":
        xs, ys = (p[0], p[2]), (p[1], p[3])
    elif t == "circ":
        xs, ys = (p[0] - p[2], p[0] + p[2]), (p[1] - p[2], p[1] + p[2])
    else:
        pts = p[0] if p and isinstance(p[0][0], list) else p
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    return max(xs) >= x0 - 2 and min(xs) <= x1 + 2 and max(ys) >= y0 - 2 and min(ys) <= y1 + 2


items = [it for it in g["items"] if inside_box(it)]
holes = [h for h in g["holes"] if x0 - 2 <= h[0] <= x1 + 2 and y0 - 2 <= h[1] <= y1 + 2]
own = [it for it in items if it["n"] == NET]
others = [it for it in items if it["n"] != NET]
t0 = time.time()

# per layer: where a track's centre may stand, and where a via's centre may stand (as far as that layer goes)
free_trk, free_via = {}, None
hole_items = [{"t": "circ", "p": [h[0], h[1], h[2]]} for h in holes if h[3] != NET or h[4] != "via"]
dh = dist_from(raster(hole_items))
# the board's edge: distance from the outline
edge = np.ones((H, W), dtype=bool)
ex0, ey0 = px(g["edge"][0] + 0.05, g["edge"][1] + 0.05)
ex1, ey1 = px(g["edge"][2] - 0.05, g["edge"][3] - 0.05)
edge[max(0, int(ey0)):int(ey1) + 1, max(0, int(ex0)):int(ex1) + 1] = False
de = dist_from(edge)
via_ok = (dh >= CL_H2H + HOLE_R + MARGIN) & (dh >= CL_HOLE + VIA_R + MARGIN) & (de >= CL_EDGE + VIA_R + MARGIN)
loop_items = [it for it in others if NC.is_loop_node(it["n"])]
VO_BY_LAYER = {}
for L in ALL:
    on = [it for it in others if it["l"] == L]
    rf = [it for it in on if it["n"] in RF]
    norm = [it for it in on if not (it["n"] in RF)]
    dn, dr = dist_from(raster(norm)), dist_from(raster(rf))
    # a via's land on this layer (counted on every layer) and its hole against this layer's copper
    vo = (dn >= max(CL + VIA_R, CL_HOLE + HOLE_R) + MARGIN) & (dr >= CL_RF + VIA_R + MARGIN)
    if L in ("F.Cu", "B.Cu"):
        feet = [it for it in on if re.match(r"^H\d+\.", it.get("ref", ""))]
        df = dist_from(raster(feet))
        vo &= df >= CL_FOOT + VIA_R + MARGIN
    if L in LAYERS:
        lp = [it for it in loop_items if it["l"] == L or it["l"] in FACING.get(L, [])]
        dl = dist_from(raster(lp)) if not NC.near_loop_ok(NET) else np.full((H, W), 1e9, np.float32)
        ft = (dn >= CL + TW / 2 + MARGIN) & (dr >= CL_RF + TW / 2 + MARGIN) & (dh >= CL_HOLE + TW / 2 + MARGIN) \
            & (de >= CL_EDGE + TW / 2 + MARGIN) & (dl >= CL_LOOP + TW / 2 + MARGIN)
        if L in ("F.Cu", "B.Cu"):
            ft &= df >= CL_FOOT + TW / 2 + MARGIN
        vo &= dl >= CL_LOOP + VIA_R + MARGIN
        free_trk[L] = ft
    via_ok &= vo
    VO_BY_LAYER[L] = vo[::STEP, ::STEP].copy()
    print("   %s: %d items (%d RF-wide)  %.0f s" % (L, len(on), len(rf), time.time() - t0), flush=True)
# rule areas: the no-via ones as one mask, the no-track ones as one mask per layer
# (the SMA jacks' antipads: the router keeps other nets' tracks and vias out of them, gen/copper.py LAUNCH_R)
for r in g["rules"]:
    if r["name"].startswith("antipad "):
        r["notrack"] = r["novia"] = True
novia = [poly for r in g["rules"] if r["novia"] for poly in r["poly"]]
if novia:
    via_ok &= dist_from(raster([{"t": "poly", "p": q} for q in novia])) >= VIA_R + MARGIN
for L in list(free_trk):
    nt = [poly for r in g["rules"] if r["notrack"] and L in r["layers"] for poly in r["poly"]]
    if L == "In2.Cu":
        # the relief windows in In1 under the 50 ohm parts' pads: no track on In2 under them (gen/copper.py rf_relief)
        nt += [poly for r in g["rules"] if r["name"].startswith("relief ") for poly in r["poly"]]
    if nt:
        free_trk[L] &= dist_from(raster([{"t": "poly", "p": q} for q in nt])) >= TW / 2 + MARGIN
print("   rule areas: %d no-via outlines  (%.0f s)" % (len(novia), time.time() - t0), flush=True)

# own copper: start and goal
own_ims = {L: raster([it for it in own if it["l"] == L]) for L in LAYERS}


def pad_cells(ref):
    res = {}
    for it in own:
        if it.get("ref") == ref and it["l"] in LAYERS:
            res.setdefault(it["l"], []).append(it)
    return {L: raster(v, -0.02) for L, v in res.items()}


def targets(spec, shrink):
    """'pad:REF.PIN' and 'via:X,Y' entries, comma-separated (a via's on every routing layer)"""
    res = {}
    for e in re.findall(r"(pad:[^,]+|via:[-\d.]+,[-\d.]+)", spec):
        if e.startswith("pad:"):
            for L, im in pad_cells(e[4:]).items():
                res[L] = res.get(L, np.zeros((H, W), bool)) | im
        else:
            x, y = map(float, e[4:].split(","))
            im = raster([{"t": "circ", "p": [x, y, 0.06]}])
            for L in LAYERS:
                res[L] = res.get(L, np.zeros((H, W), bool)) | im
    return res


start_ims = targets(START, 0.02)
goal_ims = targets(GOAL, 0.03)

# the grid
gx = np.arange(0, W, STEP)
gy = np.arange(0, H, STEP)
NX, NY = len(gx), len(gy)
NL = len(LAYERS)


def sub(m):
    return m[np.ix_(gy, gx)]


FREE = bytearray()
for L in LAYERS:
    f = sub(free_trk[L]) | sub(start_ims.get(L, np.zeros((H, W), bool)))
    FREE += f.astype(np.uint8).tobytes()
VIA = bytearray(sub(via_ok).astype(np.uint8).tobytes())
GOALB = bytearray()
for L in LAYERS:
    GOALB += sub(goal_ims.get(L, np.zeros((H, W), bool))).astype(np.uint8).tobytes()
starts = []
for li, L in enumerate(LAYERS):
    if L in start_ims:
        ys, xs = np.nonzero(sub(start_ims[L]))
        starts += [li * NX * NY + int(y) * NX + int(x) for y, x in zip(ys, xs)]
goals = [i for i in range(len(GOALB)) if GOALB[i]]
print("grid %d x %d x %d; %d start cells, %d goal cells; %.0f%% of cells free; via spots %d  (%.0f s)"
      % (NX, NY, NL, len(starts), len(goals), 100.0 * sum(FREE) / len(FREE), sum(VIA), time.time() - t0), flush=True)
if not starts or not goals:
    sys.exit("no start or goal")
gxs = np.array([goals_i % NX for goals_i in goals])
gys = np.array([(goals_i // NX) % NY for goals_i in goals])
GX0, GX1, GY0, GY1 = gxs.min(), gxs.max(), gys.min(), gys.max()
S = STEP * RES
MINC = min(min(c) for L, c in COST.items() if L in LAYERS)


def h(i):
    x, y = i % NX, (i // NX) % NY
    dx = 0 if GX0 <= x <= GX1 else min(abs(x - GX0), abs(x - GX1))
    dy = 0 if GY0 <= y <= GY1 else min(abs(y - GY0), abs(y - GY1))
    return (max(dx, dy) + (math.sqrt(2) - 1) * min(dx, dy)) * S * MINC


DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
costs = [COST[L] for L in LAYERS]
best = {}
came = {}
dirof = {}
openq = []
for s in starts:
    best[s] = 0.0
    came[s] = -1
    dirof[s] = -1
    heapq.heappush(openq, (h(s), 0.0, s))
found = None
n = 0
PLANE = NX * NY
while openq:
    f, gc, i = heapq.heappop(openq)
    if gc > best.get(i, 1e18) + 1e-9:
        continue
    n += 1
    if GOALB[i]:
        found = i
        break
    li, rem = divmod(i, PLANE)
    y, x = divmod(rem, NX)
    cx, cy = costs[li]
    d0 = dirof[i]
    for k, (dx, dy) in enumerate(DIRS):
        xx, yy = x + dx, y + dy
        if not (0 <= xx < NX and 0 <= yy < NY):
            continue
        j = li * PLANE + yy * NX + xx
        if not FREE[j]:
            continue
        if dx and dy:
            # the diagonal's corners: both free, so the step's middle keeps its clearance
            if not (FREE[li * PLANE + y * NX + xx] or FREE[li * PLANE + yy * NX + x]):
                continue
            c = math.hypot(cx, cy) * S
        else:
            c = (cx if dx else cy) * S
        if d0 >= 0 and d0 != k:
            c += TURN
        ng = gc + c
        if ng < best.get(j, 1e18) - 1e-9:
            best[j] = ng
            came[j] = i
            dirof[j] = k
            heapq.heappush(openq, (ng + h(j), ng, j))
    if VIA[rem]:
        for lj in range(NL):
            if lj == li:
                continue
            j = lj * PLANE + rem
            if not FREE[j]:
                continue
            ng = gc + VIA_COST
            if ng < best.get(j, 1e18) - 1e-9:
                best[j] = ng
                came[j] = i
                dirof[j] = -1
                heapq.heappush(openq, (ng + h(j), ng, j))
    if n % 500000 == 0:
        print("   %d expanded, open %d, best f %.1f  (%.0f s)" % (n, len(openq), f, time.time() - t0), flush=True)
print("search: %d expanded, %s  (%.0f s)" % (n, "found" if found is not None else "NO PATH", time.time() - t0), flush=True)
if found is None or "--png" in args0:
    # the start's neighbourhood on its layer: free cells grey, via spots green, explored cells blue
    li0, rem0 = divmod(starts[0], PLANE)
    cy0, cx0 = divmod(rem0, NX)
    R0 = 100
    ya, yb, xa, xb = max(0, cy0 - R0), min(NY, cy0 + R0), max(0, cx0 - R0), min(NX, cx0 + R0)
    img = np.zeros((yb - ya, xb - xa, 3), np.uint8)
    for yy in range(ya, yb):
        for xx in range(xa, xb):
            k = li0 * PLANE + yy * NX + xx
            c = (255, 255, 255)
            if FREE[k]:
                c = (200, 200, 200)
            if VIA[yy * NX + xx]:
                c = (120, 220, 120) if FREE[k] else (200, 255, 200)
            if k in best:
                c = (80, 80, 255)
            img[yy - ya, xx - xa] = c
    Image.fromarray(img).resize(((xb - xa) * 4, (yb - ya) * 4), Image.NEAREST).save(OUT + ".png")
    print("   picture: %s.png, (%.2f, %.2f) to (%.2f, %.2f)" % (OUT, x0 + gx[xa] * RES, y0 + gy[ya] * RES,
                                                            x0 + gx[xb - 1] * RES, y0 + gy[yb - 1] * RES))
if found is None:
    # what walls the explored pocket in: for each blocked cell beside it, the nearest other copper on that layer
    def seg_d(px_, py_, it):
        t, p = it["t"], it["p"]
        if t == "seg":
            ax, ay, bx, by, w = p
            vx, vy = bx - ax, by - ay
            L2 = vx * vx + vy * vy
            u = 0 if L2 == 0 else max(0, min(1, ((px_ - ax) * vx + (py_ - ay) * vy) / L2))
            return math.hypot(px_ - ax - u * vx, py_ - ay - u * vy) - w / 2
        if t == "circ":
            return math.hypot(px_ - p[0], py_ - p[1]) - p[2]
        pts = p[0] if p and isinstance(p[0][0], list) else p
        cx_ = sum(q[0] for q in pts) / len(pts)
        cy_ = sum(q[1] for q in pts) / len(pts)
        rr = max(math.hypot(q[0] - cx_, q[1] - cy_) for q in pts)
        return math.hypot(px_ - cx_, py_ - cy_) - rr * 0.7
    walls = {}
    for k in best:
        li, rem = divmod(k, PLANE)
        y, x = divmod(rem, NX)
        for dx, dy in DIRS[:4]:
            xx, yy = x + dx, y + dy
            if 0 <= xx < NX and 0 <= yy < NY and not FREE[li * PLANE + yy * NX + xx]:
                walls[(li, xx, yy)] = 1
    by_item = {}
    for (li, xx, yy) in walls:
        L = LAYERS[li]
        wx, wy = x0 + gx[xx] * RES, y0 + gy[yy] * RES
        cand = [it for it in others if it["l"] == L and abs((it["p"][0] if it["t"] != "poly" else (it["p"][0][0] if isinstance(it["p"][0][0], (int, float)) else it["p"][0][0][0])) - wx) < 3]
        if not cand:
            continue
        it = min(cand, key=lambda it: seg_d(wx, wy, it))
        key = (L, it["n"], it.get("ref", ""), it["t"], tuple(round(v, 3) for v in (it["p"] if it["t"] != "poly" else [0])))
        by_item[key] = by_item.get(key, 0) + 1
    # which layers refuse a via in the pocket
    pocket = [k for k in best]
    cnt = {L: 0 for L in VO_BY_LAYER}
    holes_bad = 0
    only = {}
    dh_s = dh[::STEP, ::STEP]
    for k in pocket:
        li, rem = divmod(k, PLANE)
        y, x = divmod(rem, NX)
        bad = [L for L, m in VO_BY_LAYER.items() if not m[y, x]]
        hb = not (dh_s[y, x] >= CL_H2H + HOLE_R + MARGIN and dh_s[y, x] >= CL_HOLE + VIA_R + MARGIN)
        for L in bad:
            cnt[L] += 1
        holes_bad += hb
        key = tuple(bad) + (("holes",) if hb else ())
        only[key] = only.get(key, 0) + 1
    print("   pocket %d cells; a via refused there by layer: %s; by other holes: %d" % (len(pocket), cnt, holes_bad))
    for key, c in sorted(only.items(), key=lambda kv: (len(kv[0]), -kv[1]))[:12]:
        print("      %4d cells refused by just %s" % (c, key))
    # the single layer's blocker of each cell a via is refused on one layer alone (nearest copper or hole there)
    blk = {}
    for k in pocket:
        li, rem = divmod(k, PLANE)
        y, x = divmod(rem, NX)
        bad = [L for L, m in VO_BY_LAYER.items() if not m[y, x]]
        if len(bad) != 1:
            continue
        L = bad[0]
        wx, wy = x0 + gx[x] * RES, y0 + gy[y] * RES
        cand = [it for it in others if it["l"] == L]
        it = min(cand, key=lambda it: seg_d(wx, wy, it))
        hit = min(holes, key=lambda h: math.hypot(h[0] - wx, h[1] - wy) - h[2])
        dd = seg_d(wx, wy, it)
        key = (L, it["n"], it.get("ref", ""), it["t"], tuple(round(v, 3) for v in (it["p"] if it["t"] != "poly" else [0])))
        e = blk.setdefault(key, [0, 0.0, 0.0])
        e[0] += 1
        e[1] += wx
        e[2] += wy
    for key, (c, sx, sy) in sorted(blk.items(), key=lambda kv: -kv[1][0]):
        print("      %4d cells round (%.2f, %.2f) refused only by %s" % (c, sx / c, sy / c, key))
    print("   walls of the pocket (cells, layer, net, item):")
    for key, c in sorted(by_item.items(), key=lambda kv: -kv[1]):
        print("      %4d  %s" % (c, key))
    sys.exit(2)
path = []
i = found
while i != -1:
    li, rem = divmod(i, PLANE)
    y, x = divmod(rem, NX)
    path.append((li, x0 + gx[x] * RES, y0 + gy[y] * RES))
    i = came[i]
path.reverse()
# into tracks and vias: collinear runs merged
segs, vias = [], []
run = [path[0]]
for p in path[1:]:
    if p[0] != run[-1][0]:
        if len(run) > 1:
            segs.append(run)
        vias.append((p[1], p[2]))
        run = [p]
        continue
    run.append(p)
if len(run) > 1:
    segs.append(run)
tracks = []
for r in segs:
    pts = [(r[0][1], r[0][2])]
    for k in range(1, len(r) - 1):
        a, b, c = (r[k - 1][1], r[k - 1][2]), (r[k][1], r[k][2]), (r[k + 1][1], r[k + 1][2])
        if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) > 1e-9:
            pts.append(b)
    pts.append((r[-1][1], r[-1][2]))
    tracks.append({"layer": LAYERS[r[0][0]], "pts": [(round(x, 4), round(y, 4)) for x, y in pts]})
length = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for t in tracks for a, b in zip(t["pts"], t["pts"][1:]))
json.dump({"net": NET, "tracks": tracks, "vias": [(round(x, 4), round(y, 4)) for x, y in vias]}, open(OUT, "w"), indent=1)
print("path: %.1f mm, %d vias, %s" % (length, len(vias), ", ".join("%s %d pts" % (t["layer"], len(t["pts"])) for t in tracks)))
for t in tracks:
    print("   %s: %s" % (t["layer"], " ".join("(%.2f, %.2f)" % p for p in t["pts"])))
print("   vias: %s" % " ".join("(%.2f, %.2f)" % v for v in vias))
