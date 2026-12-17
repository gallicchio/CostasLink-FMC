"""Read the actual order ZIP, plotted coordinates and cached fields (no web requests)."""
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
import re
import sys
import zipfile

from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon
from nets import parts, placed

sys.path[:0] = ["sim/aslaid", "mfg", "tools"]
import geom
import jlc_rotation

base = Path("mfg/release")
b = geom.load()
ox, oy = b["fp"]["J101"][:2]
ox -= 8.9
oy += 34.25
assert abs(ox-25) + abs(oy-93.5) < 1e-5


def compare(label, required, got, eps, extras=False):
    if not got or not required:
        raise ValueError(label)
    d, j = cKDTree(got).query(required)
    missing = [p for p, e in zip(required, d) if e > eps]
    dup = len(j)-len(set(j))
    print(label, "req", len(required), "got", len(got), "missing", len(missing),
          "duplicates", dup, "max error", round(max(d), 7))
    if missing or dup or (not extras and len(got) != len(required)):
        print(" exceptions", missing[:6])


def drills(text):
    tools = {int(t): float(s) for t, s in re.findall(r"^T(\d+)C([\d.]+)", text, re.M)}
    slots = []
    assert "METRIC" in text
    for row in text.splitlines():
        if re.fullmatch(r"T\d+", row):
            w = tools[int(row[1:])]
        if row.startswith("X"):
            a = re.findall(r"X([-\d.]+)Y([-\d.]+)", row)
            assert len(a) == 1 or (len(a) == 2 and "G85" in row)
            x, y = map(float, a[0])
            u, v = map(float, a[-1])
            slots.append(((x+u)/2, (y+v)/2, abs(x-u)+w, abs(y-v)+w))
    return slots


def plot(text):
    assert "%FSLAX46Y46*%" in text and "%MOMM*%" in text
    ap = {int(t): (s, list(map(float, v.split("X"))))
          for t, s, v in re.findall(r"%ADD(\d+)(\w+),([-\d.X]+)\*%", text)}
    flashes, strokes, regions, arcs = [], [], [], []
    x = y = 0
    reg = None
    for row in text.splitlines():
        if re.fullmatch(r"D\d+\*", row):
            shape, dim = ap[int(row[1:-1])]
        elif row == "G36*":
            reg = []
        elif row == "G37*":
            regions.append(Polygon(reg).buffer(0))
            reg = None
        elif row.startswith(("X", "Y")):
            a = {k: int(v)/1e6 for k, v in re.findall(r"([XYIJ])(-?\d+)", row)}
            u, v = x, y
            x, y = a.get("X", x), a.get("Y", y)
            if reg is not None:
                reg.append((x, y))
            elif row.endswith("D03*"):
                flashes.append(((x, y), shape, dim))
            elif row.endswith("D01*"):
                if "I" in a or "J" in a:
                    i, j = a.get("I", 0), a.get("J", 0)
                    arcs.append((round(u+i, 6), round(v+j, 6), round(2*math.hypot(i, j)+dim[0], 6)))
                else:
                    strokes.append((u, v, x, y, dim[0]))
    return flashes, strokes, regions, arcs


def copper_check(plots):
    for layer in ["F"] + ["In%d" % k for k in range(1, 7)] + ["B"]:
        f, s, r, a = plot(plots[layer+"_Cu"])
        print(layer, "copper flashes strokes regions", len(f), len(s), len(r))
        segs = [(*sorted(((x-ox, oy-y), (u-ox, oy-v))), w)
                for x, y, u, v, w, l, n in b["seg"] if l == layer+".Cu"]
        if segs:
            compare(" tracks", [(*p,*q,w) for p,q,w in segs],
                    [(*min((x,y),(u,v)),*max((x,y),(u,v)),w) for x,y,u,v,w in s], .00001)
        if layer not in ("F", "B"):
            continue
        fs = [xy for xy, sh, d in f]
        for kind in ["Cu", "Mask", "Paste"]:
            req = [(p[2], 68.5-p[3]) for value in placed.values() for p in value[-1]
                   if layer+"."+kind in p[-1] and (kind != "Cu" or p[0])]
            if kind == "Cu":
                got = fs
            else:
                flashes, _, _, arcs = plot(plots[layer+"_"+kind])
                got = [xy for xy, sh, d in flashes]
                if kind == "Mask":
                    print(" mask arcs", Counter(arcs))
                if kind == "Paste":
                    print(" J101 paste dia .89", sum(sh == "C" and d == [.89] for xy, sh, d in flashes))
            compare(" "+kind+" pad centers", req, got, .000012, kind=="Cu")
        print(" Cu arcs", Counter(a))
        for (x,y,dia), n in sorted(Counter(a).items()):
            if n != 2 or dia != 1.0:
                continue
            p = Point(x,y)
            vdist = min(math.hypot(x+ox-u,oy-y-v)-d/2 for u,v,d,*_ in b["via"])
            pdist = min(Polygon(geom.pad_poly(q)) .distance(Point(x+ox, oy-y))
                        for q in b["pad"] if layer+".Cu" in q["layers"] or "*.Cu" in q["layers"])
            tdist = min(p.distance(LineString([(u,v),(w,z)]))-width/2 for u,v,w,z,width in s)
            gdist = min(p.distance(g) for g in r)
            print(" fiducial", x,68.5-y, "radial clearance to via/pad/trace/fill from center",
                  *(round(d,3) for d in [vdist,pdist,tdist,gdist]))
        for name in ("J1300", "J1350"):
            pins = [(p[2], 68.5-p[3]) for p in placed[name][-1] if layer+".Cu" in p[-1]]
            print(name, layer, "lands", [(xy,sh,dim) for xy,sh,dim in f if min(math.dist(xy,t) for t in pins)<.001])


def gerbers():
    with zipfile.ZipFile(next(base.glob("*zip"))) as z:
        assert z.testzip() is None
        data = {n:z.read(n) for n in z.namelist()}
    assert data == {p.name:p.read_bytes() for p in (base/"gerbers").iterdir()}
    print("ZIP members match plot directory:", len(data))
    plots = {n[len("CostasLink-FMC-"):].split(".")[0]:t.decode() for n,t in data.items()}
    spec = json.loads(plots["job"])
    print(spec["GeneralSpecs"])
    print("stack", [(q["Name"], q.get("Thickness")) for q in spec["MaterialStackup"] if q["Type"] in ("Copper","Dielectric")])
    print("profile", plot(plots["Edge_Cuts"])[1])
    for f in spec["FilesAttributes"]:
        assert "%TF.FileFunction,"+f["FileFunction"]+"*%" in data[f["Path"]].decode()
    for plated in (False,True):
        key = "PTH" if plated else "NPTH"
        req = [(x-ox,oy-y,h,h) for x,y,_,h,*_ in b["via"]] if plated else []
        for a in placed.values():
            for k,_,x,y,_,_,rot,w,h,_ in a[-1]:
                if w and bool(k)==plated:
                    if int(rot/90)%2:
                        w,h = h,w
                    req.append((x,68.5-y,w,h))
        got = drills(plots[key])
        print(key, Counter((round(w,3),round(h,3)) for x,y,w,h in got))
        compare(key,req,got,.0008)
    copper_check(plots)


def catalog():
    def rows(suffix):
        with next(base.glob("*"+suffix+".csv")).open() as f:
            return list(csv.reader(f))[1:]

    def norm(s):
        return re.sub(r"[\s\-_/]+","",s.upper())

    cache = json.loads(Path("tools/jlc_cache.json").read_text())
    pas = {p["lcsc"]:p["mpn"] for p in json.loads(Path("gen/passives.json").read_text()).values()}
    refs, angles = {}, defaultdict(set)
    expected = {r for r,p in parts.items() if not p["dnp"]}
    for val,ids,fp,code in rows("bom"):
        line, = [a for a in cache["s:5:"+code]["list"] if a["componentCode"]==code]
        mpn = line["componentModelEn"]
        attr = {t["attribute_name_en"]:t["attribute_value_name"] for t in line["attributes"] or []}
        for r in ids.split(","):
            assert r not in refs
            refs[r] = code
            p = parts[r]
            assert val == placed[r][0] == p["value"] and fp == p["fp"].split(":")[-1] == b["fp"][r][4].split(":")[-1]
            assert p["lcsc"]==code if p["lcsc"] else code in pas
            want = p["mpn"] or pas.get(code, "")
            if norm(mpn)!=norm(want) and r==ids.split(",")[0]:
                print(" suffix/MPN", r, code, want, "vs", mpn)
        pre = p["prefix"]
        if pre in ("R","C","L","RN","FB","TH"):
            key = dict(R="Resistance",C="Capacitance",L="Inductance",RN="Resistance",
                       FB="Impedance @ Frequency",TH="Resistance @ 25℃")[pre]
            unit = attr.get(key,"").split("@")[0].replace("Ω","").rstrip("FH")
            match = re.fullmatch(r"(\d+)([pnuRk])(\d*)",val.split()[0])
            assert match, (pre, val)
            s,exp,t = match.groups()
            mul = {"p":1e-12,"n":1e-9,"u":1e-6,"R":1,"k":1e3,"":1}
            m = re.fullmatch(r"([\d.]+)([pnuk]?)",unit)
            if not m or not math.isclose(float(m[1])*mul[m[2]],float(s+"."+t)*mul[exp]):
                print(" value exception", val, code, unit)
            if p["pkg"] not in line["componentSpecificationEn"]:
                print(" review package",code,p["pkg"],line["componentSpecificationEn"])
        rating = [str(attr[a]) for a in ("Voltage Rating","Voltage-Supply(Max)","Power(Watts)","Current Rating") if a in attr]
        print("BOM",code,pre,val,len(ids.split(",")),mpn,line["componentSpecificationEn"]," ".join(rating))
    assert refs.keys()==expected
    done = set()
    sides = Counter()
    for r,x,y,layer,ang in rows("cpl"):
        assert r not in done
        done.add(r)
        sides[layer]+=1
        v,face,angle,a,h,_ = placed[r]
        assert layer=={"F.Cu":"Top","B.Cu":"Bottom"}[face]
        if r=="J1400":
            a+=3.81
        assert math.dist((a,68.5-h),(float(x[:-2]),float(y[:-2])))<=.0001
        fp = parts[r]["fp"].split(":")[-1]
        bare = jlc_rotation.cpl_rotation(angle,layer.lower(),fp,refs[r])
        angles[refs[r],layer].add((float(ang)-bare)%360)
    assert done==expected
    print("fitted",len(refs),"codes",len(set(refs.values())),sides)
    print("additional corrections vs known rotations",[(k,v) for k,v in angles.items() if v!={0}])
    print("inconsistent corrections",[(k,v) for k,v in angles.items() if len(v)!=1])


if __name__=="__main__":
    gerbers()
    catalog()
