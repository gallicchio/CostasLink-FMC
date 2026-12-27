#!/usr/bin/env python3
"""The solder mask as it is plotted: the web between every two openings of different nets, and the way from each opening to other copper.

    python3 tools/mask_plotted.py [GERBERS.zip] [--planted]      default: the release's zip. Needs numpy and shapely; reads the zip only

    webs     0.10 mm of mask between two nets' openings, both faces. The order is green, 1 oz; for black or white it would be 0.13. Of a narrower web JLCPCB makes
             one opening ("will automatically remove the solder mask dams", its page on solder mask, read for ai-pcb-design 2026-12-26)
    copper   0.09 mm from an opening to another net's copper under the mask, track, via or pour (JLCPCB's capabilities page, read the same day)
    bares    no opening bares two nets

KiCad's DRC asks none of these. tools/mask_dams.py measures the first on the board file, pad to pad; this one sees what is plotted: drawn openings, vias, pours.
Copper without a net (a pin that is not connected) counts as a net of its own. The Gerbers do not say to which part a stroke belongs: a place is given instead.
--planted: three faults on each face, put into the plotted data; exit 1 if one is not found. The Gerber reader is BenchPower's (tools/plotted.py, 2026-12-26).
"""
import collections, math, os, re, sys, zipfile
try:
    import numpy as np, shapely
except ImportError:                                                          # the build's python need not have shapely
    other = os.path.expanduser(os.environ.get("COSTASLINK_EM", "~/.local/micromamba/envs/em/bin/python"))
    if not os.path.exists(other) or os.path.realpath(other) == os.path.realpath(sys.executable):
        sys.exit("tools/mask_plotted.py needs numpy and shapely: name a python that has them in COSTASLINK_EM")
    os.execv(other, [other] + sys.argv)
from shapely.geometry import LineString, Point, Polygon, box
from shapely.affinity import rotate, translate
from shapely.strtree import STRtree
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "gen"))
WEB, BARE = 0.10, 0.09
SLACK = 0.002                                                                # the chords of a round corner
LOOK = 0.30                                                                  # how far round an opening is looked at
Q = 16                                                                       # chords in a quarter circle
Thing = collections.namedtuple("Thing", "shape net pad kind")                # kind: flash, stroke, region


# ---- the plotted files -----------------------------------------------------------------------------------------------
def macro(body, args):
    """An aperture macro's shape: circles, polygons, lines and rectangles by their corners, which is all that KiCad writes."""
    out = []
    val = lambda t: sum(float(args[int(u[1:]) - 1]) if u[0] == "$" else float(u) for u in t.split("+"))      # noqa: E731
    for prim in body:
        f = prim.split(",")
        if f[0].startswith("0 "):
            continue
        v = [val(x) for x in f]
        if v[0] == 1:
            s = Point(v[3], v[4]).buffer(v[2] / 2, Q); turn = v[5] if len(v) > 5 else 0
        elif v[0] == 4:
            n = int(v[2]); s = Polygon([(v[3 + 2 * i], v[4 + 2 * i]) for i in range(n + 1)]); turn = v[5 + 2 * n]
        elif v[0] == 20:
            a, b = (v[3], v[4]), (v[5], v[6])
            s = LineString([a, b]).buffer(v[2] / 2, cap_style="flat") if a != b and v[2] else Polygon(); turn = v[7]
        else:
            raise ValueError("macro primitive %s" % prim)
        assert v[1] == 1, "a macro that takes away"
        out.append(rotate(s, turn, origin=(0, 0)) if turn else s)
    return shapely.union_all([s if s.is_valid else s.buffer(0) for s in out])


def gerber(text):
    """[(dark, Thing)] of one Gerber file, mm."""
    macros, tools, out = {}, {}, []
    text = re.sub(r"%AM([^*]+)\*(.*?)%", lambda m: macros.__setitem__(m[1], [p.strip() for p in m[2].replace("\n", "").split("*") if p.strip()]) or "", text, flags=re.S)
    assert "%FSLAX46Y46*%" in text and "%MOMM*%" in text, "another number format"
    x = y = 0.0
    tool, dark, mode, region, net, pad, ring, fresh = None, True, 1, None, "", None, [], None

    def add(shape, kind):
        if not shape.is_empty:
            out.append((dark, Thing(shape, net, pad, kind)))
    for m in re.finditer(r"%([^%]*)%|([^*%\n]+)\*", text):
        if m[1] is not None:
            for c in [c for c in m[1].replace("\n", "").split("*") if c]:
                if c.startswith("ADD"):
                    k = re.fullmatch(r"ADD(\d+)([A-Za-z_]\w*),?(.*)", c)
                    a = [float(v) for v in k[3].split("X") if v]
                    if k[2] == "C":
                        s = Point(0, 0).buffer(a[0] / 2, Q); assert len(a) == 1
                    elif k[2] == "R":
                        s = box(-a[0] / 2, -a[1] / 2, a[0] / 2, a[1] / 2)
                    elif k[2] == "O":
                        w, h = a[:2]; r = min(w, h) / 2
                        s = LineString([(-(w / 2 - r), -(h / 2 - r)), (w / 2 - r, h / 2 - r)]).buffer(r, Q) if w != h else Point(0, 0).buffer(r, Q)
                    else:
                        s = macro(macros[k[2]], k[3].split("X"))
                    tools[int(k[1])] = (k[2], a[0] if a else 0, s)
                elif c.startswith("TO.N,"):
                    net = c[5:]
                elif c.startswith("TO.P,"):
                    pad = tuple(c[5:].split(",")[:2])
                elif c.startswith("TO.C,"):
                    pad = (c[5:], None)
                elif c.startswith("TD"):
                    if c == "TD":
                        net, pad = "", None
                elif c in ("LPD", "LPC"):
                    dark = c == "LPD"
                elif not c.startswith(("TF", "TA", "FS", "MO")):
                    raise ValueError(c)
            continue
        c = m[2]
        if c.startswith("G04"):
            continue
        g = re.fullmatch(r"(?:G(0?[123]))?(?:X(-?\d+))?(?:Y(-?\d+))?(?:I(-?\d+))?(?:J(-?\d+))?(?:D(0?\d+))?", c)
        if c == "G36":
            region, ring = [], []; continue
        if c == "G37":
            if len(ring) > 2:
                region.append(ring)
            for r in region:
                p = Polygon(r); s = p if p.is_valid else p.buffer(0)
                a = np.array(r); raw = abs(np.sum(a[:, 0] * np.roll(a[:, 1], -1) - np.roll(a[:, 0], -1) * a[:, 1])) / 2
                assert abs(s.area - raw) < 1e-3 + 1e-5 * raw, "a region of %.4f mm2 was read as %.4f" % (raw, s.area)
                add(s, "region")
            region, ring = None, []; continue
        if c in ("G75", "M02"):
            continue
        if c.startswith("D") and int(c[1:]) >= 10:
            tool = tools[int(c[1:])]; continue
        assert g, c
        if g[1]:
            mode = int(g[1])
        if not (g[2] or g[3] or g[6]):
            continue
        nx, ny = float(g[2]) / 1e6 if g[2] else x, float(g[3]) / 1e6 if g[3] else y
        d = int(g[6]) if g[6] else 1
        if d == 1:
            pts = [(nx, ny)]
            if mode in (2, 3):
                cx, cy = x + float(g[4] or 0) / 1e6, y + float(g[5] or 0) / 1e6
                r, a0, a1 = math.hypot(x - cx, y - cy), math.atan2(y - cy, x - cx), math.atan2(ny - cy, nx - cx)
                if mode == 2 and a1 >= a0 - 1e-9:
                    a1 -= 2 * math.pi
                if mode == 3 and a1 <= a0 + 1e-9:
                    a1 += 2 * math.pi
                n = max(2, int(abs(a1 - a0) * 4 * Q / (2 * math.pi)))
                pts = [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(1, n)] + pts
            if region is not None:
                ring += pts
            else:
                assert tool[0] == "C", "a stroke with a %s" % tool[0]
                add(LineString([(x, y)] + pts).buffer(tool[1] / 2, Q) if (nx, ny) != (x, y) or len(pts) > 1 else Point(x, y).buffer(tool[1] / 2, Q), "stroke")
        elif d == 2:
            if region is not None:
                if len(ring) > 2:
                    region.append(ring)
                ring = [(nx, ny)]
        elif d == 3:
            add(translate(tool[2], nx, ny), "flash")
        x, y = nx, ny
    return out


def read(path):
    z = zipfile.ZipFile(path)
    out = {}
    for n in z.namelist():
        k = re.search(r"-([FB]_(?:Cu|Mask))\.\w+$", n)
        if k:
            things = gerber(z.read(n).decode())
            assert all(dark for dark, _ in things), "%s: something is plotted in clear" % n
            out[k[1]] = [t for _, t in things]
    assert set(out) == {"F_Cu", "F_Mask", "B_Cu", "B_Mask"}, sorted(out)
    return out


def tiles(shape, most=250):
    """A shape cut into squares of few corners: a pour of 300,000 corners is slow to ask thousands of times."""
    if shapely.get_num_coordinates(shape) <= most:
        return [shape]
    x0, y0, x1, y1 = shape.bounds
    halves = [(x0, y0, (x0 + x1) / 2, y1), ((x0 + x1) / 2, y0, x1, y1)] if x1 - x0 > y1 - y0 else [(x0, y0, x1, (y0 + y1) / 2), (x0, (y0 + y1) / 2, x1, y1)]
    return [t for h in halves for q in shapely.get_parts(shape.intersection(box(*h))) if q.area > 0 for t in tiles(q, most)]


def where(t):
    p = "%s.%s" % t.pad if t.pad and t.pad[1] else (t.pad[0] if t.pad else "")
    c = t.shape.centroid
    return "%s (%.2f, %.2f)" % (p or t.kind, c.x, -c.y)


def face(copper, openings):
    """(faults, openings with copper, the least web, the least way to other copper)"""
    # Copper without a net that overlaps is one piece: KiCad plots a filled circle, a fiducial's dot, as two half strokes (2026-12-26)
    lone = [t for t in copper if not (t.net and t.net != "N/C")]
    first = list(range(len(lone)))

    def root(i):
        while first[i] != i:
            i = first[i]
        return i
    if lone:
        near = STRtree([t.shape for t in lone])
        for i, t in enumerate(lone):
            for j in near.query(t.shape, predicate="intersects"):
                if j < i and lone[j].shape.intersection(t.shape).area > 1e-4:
                    first[root(i)] = root(int(j))
    named = {id(t): "alone " + where(lone[root(i)]) for i, t in enumerate(lone)}
    own = lambda t: named.get(id(t)) or t.net                                                          # noqa: E731
    cu, nets = [], []
    for t in copper:
        for q in tiles(t.shape):
            cu.append(q); nets.append(own(t))
    pads = {}
    for t in copper:
        if t.kind == "flash" and t.pad:
            c = t.shape.centroid; pads[round(c.x, 2), round(c.y, 2)] = t
    cu = np.array(cu, dtype=object); tree = STRtree(cu)
    ops, bared, bad = [t.shape for t in openings], [], []
    names = []
    for t in openings:
        c = t.shape.centroid; names.append(where(pads.get((round(c.x, 2), round(c.y, 2)), t)))
        bared.append({nets[k] for k in tree.query(t.shape, predicate="intersects") if cu[k].intersection(t.shape).area > 1e-4})
        if len(bared[-1]) > 1:
            bad.append("one opening bares %d nets: %s: %s" % (len(bared[-1]), names[-1], ", ".join(sorted(bared[-1]))))
    ot = STRtree(ops)
    web, way = (9.0, "none"), (9.0, "none")
    for i, s in enumerate(ops):
        if not bared[i]:
            continue                                                         # bare board: no solder there
        for j in ot.query(s, predicate="dwithin", distance=LOOK):
            if j <= i or not bared[j] or bared[i] == bared[j]:
                continue
            w = s.distance(ops[j]); say = "%s to %s" % (names[i], names[j])
            web = min(web, (w, say))
            if w < WEB - SLACK:
                bad.append("a web of %.3f mm: %s" % (w, say))
        round_ = [k for k in tree.query(s, predicate="dwithin", distance=LOOK) if nets[k] not in bared[i]]
        if round_:
            open_ = shapely.union_all([ops[j] for j in ot.query(s, predicate="dwithin", distance=LOOK + 0.1)])
            for k in round_:
                q = cu[k].difference(open_)                                  # what of it lies under the mask
                if q.area > 1e-5:
                    w = s.distance(q); say = "%s to %s" % (names[i], nets[k])
                    way = min(way, (w, say))
                    if w < BARE - SLACK:
                        bad.append("%.3f mm from an opening to other copper: %s" % (w, say))
    return bad, sum(1 for b in bared if b), web, way


def check(d):
    bad = []
    for side, f in (("top", "F"), ("bottom", "B")):
        b, n, web, way = face(d[f + "_Cu"], d[f + "_Mask"])
        if n < 100:
            b.append("only %d openings over copper were found: nothing was measured" % n)
        print("%-6s %d openings over copper; the narrowest web between two nets %.3f mm: %s; the nearest other copper to an opening %.3f mm: %s" % (side, n, *web, *way))
        bad += ["%s: %s" % (side, x) for x in b]
    return bad


def planted(d):
    """On each face: one pad's opening grown until its web is 0.06 mm, a track 0.05 mm from an opening, one opening over two pads."""
    ok = True
    for side, f in (("top", "F"), ("bottom", "B")):
        m, c = d[f + "_Mask"], d[f + "_Cu"]
        flash = [t for t in c if t.kind == "flash" and t.pad and t.pad[1] and t.net]
        t = STRtree([q.shape for q in flash])
        a, b = next((q, flash[j]) for q in flash for j in t.query(q.shape, predicate="dwithin", distance=0.28) if flash[j].net != q.net and q.shape.distance(flash[j].shape) > 0.15)
        gap = a.shape.distance(b.shape)
        lone = next(q for q in flash if len(t.query(q.shape, predicate="dwithin", distance=1.0)) == 1)
        x0, y0, x1, y1 = lone.shape.bounds
        for what, mask, cu, want in (
                ("a grown opening", m + [Thing(a.shape.buffer(gap - 0.06), "", None, "flash")], c, "a web of 0.06"),
                ("a track beside a pad", m, c + [Thing(LineString([(x0 - 0.10, y0), (x0 - 0.10, y1)]).buffer(0.05, cap_style="flat"), "PLANTED", None, "stroke")], "0.050 mm from an opening"),
                ("one opening over two pads", m + [Thing(a.shape.union(b.shape).convex_hull, "", None, "flash")], c, "one opening bares 2 nets")):
            got = [x for x in face(cu, mask)[0] if want in x]
            ok = ok and bool(got)
            print("%-6s %-26s %s" % (side, what, "found: " + got[0] if got else "NOT FOUND"))
    return ok


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        import board_info as BI
        args = [os.path.join(BI.RELEASE, "%s_rev%s_gerbers.zip" % (BI.NAME, BI.REV))]
    data = read(args[0])
    if "--planted" in sys.argv:
        good = planted(data)
        print("mask_plotted: the planted faults: %s" % ("6 of 6 found" if good else "FAIL"))
        sys.exit(0 if good else 1)
    faults = check(data)
    for x in faults[:40]:
        print("FAIL  " + x)
    print("mask_plotted: %d faults (web %.2f mm, opening to other copper %.2f mm)" % (len(faults), WEB, BARE))
    sys.exit(1 if faults else 0)
