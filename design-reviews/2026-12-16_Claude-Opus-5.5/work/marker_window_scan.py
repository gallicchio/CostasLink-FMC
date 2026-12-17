import json, sys
from shapely.geometry import box, Polygon, Point, LineString
from shapely.strtree import STRtree
from shapely.ops import unary_union
S = sys.argv[1]
g = json.load(open(S + "/geo.json")); s = json.load(open(S + "/surface.json"))
W, H = float(sys.argv[2]), float(sys.argv[3]); MAXV = int(sys.argv[4])
x0, y0, x1, y1 = g["edge"]
cu, cu_net = [], []           # every copper item on any layer
for it in g["items"]:
    t, p = it["t"], it["p"]
    if t == "seg":
        geo = LineString([(p[0], p[1]), (p[2], p[3])]).buffer(p[4] / 2)
    elif t == "circ":
        geo = Point(p[0], p[1]).buffer(p[2])
    else:
        geo = Polygon(p).buffer(0)
    cu.append(geo); cu_net.append((it["l"], it["n"], t))
hard = [Point(h[0], h[1]).buffer(h[2]) for h in g["holes"]]
rules = [Polygon(r["poly"][0]) for r in g["rules"]]
court = [box(*c[2]) for c in s["court"]]
silk = [box(*c[2]) for c in s["silk"]]
gfx = [box(*c[2]) for c in s["graphics"] if c[1] != "Edge.Cuts" and c[1] not in ("User.Comments", "Cmts.User", "User.Drawings", "Dwgs.User")]
rail = [Polygon(z[2], z[3]) for z in s["zones"] if z[1] not in ("GND", "")]
t_cu, t_hard, t_rule, t_c, t_s, t_g, t_r = (STRtree(a) for a in (cu, hard, rules, court, silk, gfx, rail))
res = []
step = 0.25
for (w, h) in ((W, H), (H, W)):
    y = y0 + 1.0
    while y + h <= y1 - 1.0:
        x = x0 + 1.0
        while x + w <= x1 - 1.0:
            r = box(x, y, x + w, y + h)
            rb = r.buffer(0.3)
            hit = [i for i in t_cu.query(rb, "intersects") if cu[i].intersects(rb)]
            gvias = {(round(cu[i].centroid.x, 2), round(cu[i].centroid.y, 2)) for i in hit if cu_net[i][1] == "GND" and cu_net[i][2] == "circ"}
            other = [i for i in hit if not (cu_net[i][1] == "GND" and cu_net[i][2] == "circ")]
            if len(gvias) <= MAXV and not (other or len(t_hard.query(rb, "intersects")) or len(t_rule.query(r, "intersects"))
                    or len(t_c.query(r, "intersects")) or len(t_s.query(r.buffer(0.2), "intersects")) or len(t_g.query(r.buffer(1.0), "intersects"))
                    or len(t_r.query(r, "intersects"))):
                # distance to the nearest copper item that is not ground, on any layer
                near = t_cu.query(r.buffer(6.0))
                dn = min([cu[i].distance(r) for i in near if cu_net[i][1] != "GND"] or [6.0])
                dg = min([cu[i].distance(r) for i in near] or [6.0])
                res.append((-len(gvias), round(dn, 2), round(x, 2), round(y, 2), w, h))
            x += step
        y += step
res.sort(reverse=True)
print(len(res), "windows")
seen = []
for r in res:
    if all(abs(r[2] - q[2]) > 6 or abs(r[3] - q[3]) > 6 for q in seen):
        seen.append(r); print(r)
    if len(seen) >= 14: break
