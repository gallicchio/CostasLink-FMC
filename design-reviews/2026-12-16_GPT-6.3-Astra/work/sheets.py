"""Independent DC sheet screen. Rasterize filled polygons and copper, then solve nodal KCL.

Run with EM from project; the first argument is cell pitch in mm, then rail names.
Sheet resistance uses the stack document, not the release gate's thickness.
"""
from math import pi
from pathlib import Path
import sys
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu
from shapely import Point, LineString, Polygon, contains_xy, prepare

sys.path[:0] = ["sim/aslaid", "gen"]
import geom
import stack

pitch = float(sys.argv[1])
B = geom.load()
# The netted launch tapers are neither tracks nor zones.
for obj in geom.kids(geom.parse(Path(geom.PCB).read_text())[0], "gr_poly"):
    name = geom.netname(obj)
    if name in ("TX_ANT", "RX_ANT"):
        layer = geom.val(geom.kid(obj,"layer"))
        pts = [(geom.num(pt,1),geom.num(pt,2)) for pt in geom.kids(geom.kid(obj,"pts"),"xy")]
        B["fill"][layer,name].append(pts)
        print("Taper",name,layer,pts)
rho = 1.72e-8
ox, oy, *_ = B["fp"]["J101"]
ox -= 8.9
oy -= 34.25
xs = ox + np.arange(-.63, 169, pitch)
ys = oy + np.arange(-.77, 69, pitch)
layers = stack.COPPER


def draw(shape, mask):
    x, y, u, v = shape.bounds
    i,j = np.searchsorted(xs,[x,u])
    k,l = np.searchsorted(ys,[y,v])
    prepare(shape)
    mask[k:l,i:j] |= contains_xy(shape,xs[None,i:j],ys[k:l,None])


def mesh(net):
    pp = [p for p in B["pad"] if p["net"]==net]
    vias = [(x,y,d,dr) for x,y,d,dr,n,_ in B["via"] if n==net]
    pins = {}
    hot = []
    links = []
    count = 0
    last_v = None
    for ilay,layer in enumerate(layers):
        if layer in stack.GROUND:
            continue
        mask = np.zeros((len(ys),len(xs)),bool)
        for sh in B["fill"].get((layer,net),[]):
            draw(Polygon(sh).buffer(0),mask)
        for x,y,u,v,w,L,n in B["seg"]:
            if n==net and L==layer:
                draw(LineString([(x,y),(u,v)]).buffer(w/2),mask)
        for x,y,d,dr in vias:
            draw(Point(x,y).buffer(d/2),mask)
        loc = []
        for p in pp:
            # Only use the breakout side of a plated connector; omit its contact/barrel resistance.
            side = {"J350":"B.Cu", "J1400":"In4.Cu"}.get(p["ref"], "F.Cu")
            if layer not in p["layers"] and not ("*.Cu" in p["layers"] and layer == side):
                continue
            draw(Polygon(geom.pad_poly(p)),mask)
            loc.append(p)
        if not mask.any():
            continue
        # Use four-neighbour square sheet resistors on copper, open boundary at edges.
        ids = np.full(mask.shape,-1,np.int32)
        size = mask.sum()
        ids[mask] = np.arange(count,count+size)
        count += size
        def node(x,y):
            return ids[round((y-ys[0])/pitch), round((x-xs[0])/pitch)]
        for p in loc:
            n = node(p["x"],p["y"])
            assert n>=0, p
            pins[p["ref"]+"."+p["num"]] = n
        rs = rho / (15.2e-6 if layer in stack.INNER else 35e-6)
        for a,b in ((ids[:-1,:],ids[1:,:]),(ids[:,:-1],ids[:,1:])):
            use = (a>=0)&(b>=0)
            links.append((a[use],b[use],np.full(use.sum(),rs)))
        vv = np.array([node(x,y) for x,y,_,_ in vias],dtype=int)
        if last_v is not None and vias:
            rv = rho*(ilay-last_i)*1.6e-3/7/(pi*np.array([dr for x,y,d,dr in vias])*1e-3*18e-6)
            assert np.min(vv)>=0
            links.append((vv,last_v,rv))
            hot.append((vv,last_v,rv))
        last_i, last_v = ilay, vv
    a,b,r = map(np.concatenate,zip(*links))
    M = sp.csc_matrix((np.r_[1/r,1/r,-1/r,-1/r], (np.r_[a,b,a,b],np.r_[a,b,b,a])),shape=(count,count))
    return pins,M,hot,vias


cases = {
    "3V8_SW": ("L330.2",dict(FB25=244.5, FB26=172, FB27=172.2, FB28=52.5, FB29=10, FB300=180, FB310=105.5, FB340=92.8)),
    "5V5_SW": ("L320.2",dict(FB22=260,FB23=209,FB24=50.2,FB1160=10,FB1390=65,FB1391=130)),
    "5V0_OUT": ("U1160.9 U1160.10",{"U%d"%i:94.82 for i in range(1101,1160,10)}),
    "2V5": ("U250.9 U250.10",{**{"U%d"%i:20 for i in [650,*range(1000,1070,10)]},
            **{"U%d"%i:1.9 for i in [652,1001,1021,1041,1061]}, "U640":60}),
    "N2V5": ("U340.4",{**{"U%d.3"%i:9.3125 for i in [650,*range(1000,1070,10)]},
            **{"U%d"%i:1.9 for i in [652,1001,1021,1041,1061]}}),
    "VADJ": ("J101.G39 J101.H40",dict(U910=10.3)),
    "3V3_D": ("U290.5",{"U1220":1,"U400":1,"U1200":2,"U1201.14":3,"U1202.21":1,"U1210":2}),
    "12V_BUS": ("U350.6",dict(U320=721,U330=492,U1400=100,FB21=175)),
    "12P0V": ("J101.C35 J101.C37",dict(U200=1000)),
    "12V_JACK": ("J350.1",dict(D350=2500)),
    "JACK_IN": ("D350.1",dict(U350=1500,U1301=500,U1351=500)),
    "3V3_CMP": ("U300.5",{"U%d"%i:26.6 for i in range(900,909)}),
    "5V0_A": ("U240.9 U240.10",dict(U860=25,U870=25,U930=5,U931=5,U932=5)),
    "3V3_A": ("U280.5",dict(U790=22,U840=22,U651=4,U620=.2,U635=1.9,U1220=2.3,U670=16)),
    "3P3VAUX": ("J101.D32",dict(U101=1,U1205=2.5)),
    "1V8_ADC": ("U310.5",{"U910":72.9,"Y690.4":36.5}),
    "12V_PA": ("FB21.2",dict(U210=175)),
    "8V0_PA": ("U210.1 U210.20",dict(R770=175)),
    "5V0_RX": ("U220.9 U220.10",dict(U850=270)),
    "5V0_TX": ("U230.9 U230.10",dict(U740=220)),
    "5V5_GB_RX": ("FB1391.2",dict(R810=94,R830=94)),
    "5V5_GB_TX": ("FB1390.2",dict(R760=94)),
    "FAN_12V": ("U1400.6",{"J1400.2":100}),
    "MTX_FEED": ("U1301.6",{"L1301.2":500}),
    "MRX_FEED": ("U1351.6",{"L1351.2":500}),
    "MTX_RF": ("L1301.1",{"L1300.2":500}),
    "MRX_RF": ("L1351.1",{"L1350.2":500}),
    "TX_ANT": ("L1300.1",{"J1300.1":500}),
    "RX_ANT": ("L1350.1",{"J1350.1":500}),
}
for n,feed,ref,ma in [
        ("3V8_IN_2V5",25,250,333), ("3V8_IN_PLL_RX",26,260,210), ("3V8_IN_PLL_TX",27,270,211),
        ("3V8_IN_A",28,280,66), ("3V8_IN_D",29,290,13), ("3V8_IN_CMP",300,300,239),
        ("3V8_IN_ADC",310,310,119), ("3V8_IN_NEG",340,340,110),
        ("5V5_IN_RX",22,220,270), ("5V5_IN_TX",23,230,220), ("5V5_IN_A",24,240,80), ("5V5_IN_OUT",1160,1160,584)]:
    cases[n] = (f"FB{feed}.2", {f"U{ref}.1":ma} if 260<=ref<=340 else {f"U{ref}":ma})
for rail,k,u in [("RX",260,500),("TX",270,520)]:
    cases["3V3_PLL_"+rail] = (f"U{k}.5",{f"U{u}.{pin}":ma for pin,ma in zip([17,6,10,16,28,32],[122,10,20,28,10,10])})
for u,n,ma in [(760,"TX_D_OUT",94),(770,"TX_P_OUT",175),(810,"RX_L_OUT",94),(830,"RX_G_OUT",94)]:
    cases[f"BIAS_U{u}"] = (f"R{u}.2",{f"L{u}.2":ma})
    cases[n] = (f"L{u}.1",{f"U{u}.8":ma})


def analyze(net, fmc=False):
    pins,M,hot,vias=mesh(net)
    sources,load=cases[net]
    if fmc:
        sources,load="U200.6",dict(U320=379,U330=369,U1400=80,FB21=144)
    src = np.array([pins[k] for k in sources.split()])
    _,cc=sp.csgraph.connected_components(M,directed=False)
    keep=np.isin(cc,cc[src])
    assert all(keep[i] for i in pins.values()),(net,[k for k,i in pins.items() if not keep[i]])
    keep[src]=False
    G=splu(M[keep][:,keep],permc_spec="MMD_AT_PLUS_A",diag_pivot_thresh=0.)
    def solve(q):
        v=np.zeros(M.shape[0])
        v[keep]=G.solve(q[keep])
        assert abs((M[src]@v).sum()+q.sum())<1e-4
        return v
    def currents(amps):
        q=np.zeros(M.shape[0])
        for k,ma in amps.items():
            ends=[i for key,i in pins.items() if key==k or key.startswith(k+".")]
            assert ends,(k,net)
            q[ends]+=ma/len(ends)
        return q
    q=currents(load)
    v=solve(q)
    print(net,"cells",M.shape[0],"sources",sources,"mA",round(q.sum(),1),"at",pitch,"mm")
    if hot:
        m,idx=max((abs((v[a]-v[b])/r).max(),abs((v[a]-v[b])/r).argmax()) for a,b,r in hot)
        x,y= vias[idx][:2]
        print("  highest via mA and x,y",round(m,1),round(x-ox,2),round(y-oy,2))
    mask = ("U","D","FB","R330","R320","L","Y","J13","J14","R7","R8")
    ranks=[]
    for k,i in sorted(pins.items()):
        if k in sources.split() or not k.startswith(mask):
            continue
        stim=np.zeros(M.shape[0])
        stim[i]=1000
        r=solve(stim)[i]
        ranks.append((r,k,v[i]))
    print("  pin: mOhm/mV"," ".join("%s:%.1f/%.2f"%(k,r,d) for r,k,d in sorted(ranks,reverse=True)))
    if net=="3V8_SW":
        stress=solve(currents(dict(FB25=333,FB26=210,FB27=211,FB28=66,FB29=13,FB300=239,FB310=119,FB340=110)))
        print("  stress 1301mA mV"," ".join("%s:%.1f"%(k,stress[i]) for k,i in sorted(pins.items()) if k.startswith(("FB","R330"))))
    if net=="5V5_SW":
        stress=solve(currents({**load,"FB1160":584}))
        print("  all high mV"," ".join("%s:%.1f"%(k,stress[i]) for k,i in sorted(pins.items()) if k.startswith(("FB","R320"))))
        stress=solve(currents(dict(FB22=270,FB23=220,FB24=80,FB1160=584,FB1390=94,FB1391=188)))
        print("  stress mV"," ".join("%s:%.1f"%(k,stress[i]) for k,i in sorted(pins.items()) if k.startswith(("FB","R320"))))
    if net=="2V5":
        stress=solve(currents({k:(26.6 if ma==20 else ma) for k,ma in load.items()}))
        print("  comparator 26.6 mA worst loaded mV",max((stress[i],k) for k,i in pins.items() if k.startswith("U")))


for rail in (sys.argv[2:] or cases):
    analyze(rail)
    if rail == "12V_BUS":
        analyze(rail,True)

for desc,mm2,amps in [("0.2 outer",.2*.035,2.5), ("0.15 outer",.15*.035,1.5),
                      ("0.2 inner",.2*.0152,.5), ("0.25 via",pi*.25*.018,1.5)]:
    capacity=.048*10**.44*(mm2/.0254**2)**.725
    print(desc,"10 K screen A",round(capacity,3),"area factor at",amps,"A",round((amps/capacity)**(1/.725),2))
