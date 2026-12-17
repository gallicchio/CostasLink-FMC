"""Check the hand-repair operations, edge gaps, paddle obstacles and fast-path branches."""
from ast import parse, Assign, literal_eval
from collections import Counter
from pathlib import Path
import re
import math
import sys
from shapely import LineString, Point, Polygon, unary_union

sys.path.insert(0, "tools")
import fastpath_lengths as fl
import netclass as nc

b = fl.G.load()
ox, oy, *_ = b["fp"]["J101"]
ox -= 8.9
oy -= 34.25
print("Offset", ox, oy)
via = [(n, Point(x-ox,y-oy),d,dr) for x,y,d,dr,n,_ in b["via"]]
seg = [(n,l,LineString([(x-ox,y-oy),(u-ox,v-oy)]),w) for x,y,u,v,w,l,n in b["seg"]]
pad = [(p["net"],p["ref"]+"."+p["num"],p["layers"], Polygon(fl.G.pad_poly(p)-[ox,oy])) for p in b["pad"]]

tree = parse(Path("tools/hand_repair.py").read_text())
groups = {s.targets[0].id:literal_eval(s.value) for s in tree.body if isinstance(s,Assign)
          and getattr(s.targets[0],"id","") in ("TADJ","U640","KNOT","C1000","STUBS","SPURS","RETURN","FEEDERS")}
assert len(groups)==8
def check(n,l,p,q,w=None,reverse=False):
    r = LineString([p,q])
    hits = [w0 for n0,l0,s,w0 in seg if n0==n and l0==l and r.hausdorff_distance(s)<.002]
    if bool(hits)==reverse or (w and hits and w not in hits):
        print("DIFF",n,l,p,q,"want",w,reverse,"got",hits)
for label, ops in groups.items():
    cnt = Counter()
    for op,n,*params in ops:
        if op in ("rm_via","via"):
            p, = params
            hits = [(d,dr) for m,v,d,dr in via if n==m and v.distance(Point(p))<.002]
            if hits != ([(.45,.25)] if op=="via" else []):
                print("DIFF",n,op,p,hits)
        elif op=="track":
            l,ps,w = params
            for x,y in zip(ps,ps[1:]):
                check(n,l,x,y,w)
            cnt["new_segments"] += len(ps)-1
        elif op=="rm_seg":
            check(n,*params,reverse=True)
        else:
            assert op=="widen"
            check(n,*params)
        cnt[op]+=1
    print(label,len(ops),dict(cnt))

for name in ["U790_TADJ","CLKIN1_P","VAC_REF","CLK_SEL_B","MAST_RX_EN","EXP_RST_N","LD_TX","LD_RX","MOSI",
             "SIG_BAR3","ADC_D4","ADC_D5","ADC_D7"]:
    s0 = [(l,s,w) for n,l,s,w in seg if n==name]
    v0 = [pt for n,pt,_,_ in via if n==name]
    free = []
    for i,(l,s,w) in enumerate(s0):
        for p in map(Point,s.coords):
            if any(p.distance(t)<(w+w2)/2-.025 for j,(l2,t,w2) in enumerate(s0) if i!=j and l==l2):
                continue
            if any(p.distance(q)<.225+w/2 for q in v0):
                continue
            if any(p.distance(q)<w/2 for n,_,ls,q in pad if n==name and (l in ls or "*.Cu" in ls)):
                continue
            free.append((p.x,p.y))
    print(name,round(sum(s.length for _,s,_ in s0),2),"mm",len(v0),"vias, free ends",free)
    if name not in ("MAST_RX_EN","EXP_RST_N"):
        continue
    for pn in ["IN4","TXI1"]:
        for l in sorted({l for l,s,w in s0}):
            pair = unary_union([s.buffer(w/2) for n,k,s,w in seg if k==l and n in [pn+"_P",pn+"_N"]])
            if pair.is_empty:
                continue
            near = unary_union([s for k,s,w in s0 if k==l])
            if near.distance(pair)<1.0:
                print("  near",l,pn,"gap",round(near.distance(pair)-.05,3),"within .25",
                      round(near.intersection(pair.buffer(.30)).length,3))

for n in ["IN0_JACK","IN0_IN","IN1_IN","REFIN_TAP"]:
    for k,p,d,_ in via:
        if k!=n:
            continue
        d0=min(p.distance(x) for j,x,_,_ in via if j=="GND")
        ds=min(p.distance(s)-w/2-d/2 for j,_,s,w in seg if j in ("SW_3V8","SW_5V5"))
        print(n,"via",round(p.x,2),round(p.y,2),"ground",round(d0,3),"nearest switch track",round(ds,2))
for n,ref,l,p in pad:
    if ref not in ("U770.13","U830.13","U810.13","U760.13","C1203.2","C1000.2","C1002.2",
                   "U1101.7","U1111.7","U1121.7","U1131.7","U1141.7","U1151.7"):
        continue
    print(ref,n,"vias",[(round(v.x,3),round(v.y,3)) for m,v,_,_ in via if m==n and p.covers(v)],
          "under/near",sorted({(m,k) for m,k,s,w in seg if m!=n and s.distance(p)<.15+w/2}))

print("Copper paths, rooted at listed pin, other pads = mm / path vias. tv = total vias incl. branches.")
nets = {n for n,_,_,_ in seg if any(re.match(p,n) for g,p in fl.GROUPS) or
        re.fullmatch("ADC_[AB][PN]|REF_CLK_[PN]|TX_ANT|RX_ANT|TX_P_OUT|RX_IN",n)}
for net in sorted(nets):
    adj, pads, _, _ = fl._graph(b,net)
    def rank(p):
        _,r,k=p
        if r=="J101" or r=="U850" or (r in ("U860","U870") and k in ("1","9")):
            return 0
        if re.match(r"IN\d_JACK",net) and r.startswith("J"):
            return 0
        if re.match(r"IN\d_(IN|TAP)",net) and r.startswith("R") and k=="2":
            return 0
        if net.startswith("OUT") and r.startswith("U") and k in ("4","5"):
            return 0
        if r in ("R865","R866","R875","R876","R708","R710","R728","R730") and k=="2":
            return 0
        if r in ("R708","R710","R728","R730"):
            return 0
        if r in ("R951","R953","R955","R957") and k=="2":
            return 0
        if r in ("R867","R868","R877","R878") and k=="2":
            return 0
        return 1 if r.startswith("U") else 2
    p0=min(pads,key=rank)
    dist=fl._walk(adj,p0)
    print(net,"tv",sum(n==net for n,p,d,dr in via),".".join(p0[1:]),"->",
          " ".join("%s.%s:%.2f/%d"%(p[1],p[2],dist[p][1],dist[p][2]//2) if p in dist else str(p)+" UNREACHED"
                   for p in sorted(pads) if p!=p0))
