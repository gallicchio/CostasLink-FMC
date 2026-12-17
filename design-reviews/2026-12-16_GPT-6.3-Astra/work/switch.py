"""Close the RF paths through the measured SPDT. Run in the clone using EM."""
from pathlib import Path
import sys

import numpy as np
import skrf

from nets import pins, two

sys.path[:0] = ["sim/aslaid","sim"]
import cascade as ca

assert [pins["U780"][i] for i in ("2","6","4")] == ["TX_TAP_B","TXDET_SW","ST_SW"]
for ref, u, v in [("C776","TX_TAP","TX_TAP_B"), ("C781","TXDET_SW","TXDET_IN"),
                  ("C782","ST_SW","ST_LINE")]:
    assert abs(two(ref,u,v)-47e-12)<1e-16
assert two("R775","TX_OUT","TX_TAP") == two("R801","ST_LINE","RX_IN") == 1000

frequencies = np.arange(4.9e9,6.001e9,50e6)
switches = []
for n in [1,2]:
    path = Path("datasheets/rf/sparams/sky13370")/f"SKY13370_Vctrl_3000mV_RFC_J{n}_25C.s3p"
    net = skrf.Network(str(path))
    assert np.allclose(net.z0,50) and net.f[0] <= frequencies.min() and net.f[-1] >= frequencies.max()
    s = net.interpolate(frequencies).s
    assert (abs(s[:,n,0])>.8).all() and (abs(s[:,3-n,0])<.15).all()
    print("Inferred order RFC, RF1, RF2. At 5800 MHz, file",path.name)
    print(np.round(20*np.log10(abs(s[18])),2))
    switches.append(s)

orig_part = ca.D.part_z


def db(x):
    return 20*np.log10(abs(x))


def model(cp, load):
    def part(ref, *args, **kw):
        if ref in ("R775","R801"):
            return ca.C.z_res(1000,.3e-9,cp*1e-12), f"1k with {cp} pF"
        return orig_part(ref,*args,**kw)
    ca.D.part_z = part
    ca.K.AD8317_IN = load
    detector = "TXDET switch to detector"
    ca.K.SECTIONS[detector] = (*ca.K.SECTIONS[detector][:3],[("U790.1",load)])
    tx, it = ca.tx_aslaid()
    rx, (p,m), ir = ca.rx_aslaid()
    det, idet = ca.K.as_laid(detector)
    for info in [it,ir,idet]:
        print([v for v in info["parts"] if v[0] in ("R775","R801","C781","C782","C776","R790","C790")])
    mod, current = tx.srcs["MOD"]
    j,t = [tx.ports[k][0] for k in ("TXANT","TAPSW")]
    r,d = rx.ports["ST"][0],det.ports["U780.6"][0]
    def diff(v):
        return v[p]-v[m]
    out = []
    for k,f in enumerate(frequencies):
        vt = tx.solve(f, {mod:current(f)})
        bt = tx.drive_port(f,"TAPSW")
        vr,br = rx.drive_port(f,"RXANT"),rx.drive_port(f,"ST")
        bd = det.drive_port(f,"U780.6")
        g = np.diag([bt[t]-1,bd[d]-1,br[r]-1])
        row = [f/1e9, db(vt[t]/vt[j]), db(diff(br)/diff(vr))]
        for s in switches:
            # a = a0 + G b, b = S a. Each extracted board port is matched for a0.
            T = np.linalg.solve(np.eye(3)-s[k]@g,s[k])
            b = T[:,0]*vt[t]
            vtx = vt[j]+b[0]*bt[j]
            vref = diff(vr)+T[2,2]*vr[r]*diff(br)
            ratio = b[2]*diff(br)/vref/vtx
            row.extend([db(s[k,2,0]),db(ratio)])
        out.append(row)
    return np.array(out)


for cp, detector in [(.03,"aslaid"),(.03,"5.8GHz"),(0,"5.8GHz"),(.06,"5.8GHz")]:
    load = (lambda f:1/(1/1000+2j*np.pi*f*.5e-12)) if detector=="aslaid" else (
        lambda f:1/(1/110+2j*np.pi*f*.05e-12))
    rows = model(cp,load)
    print("Tap parasitic pF",cp,"detector",detector)
    print("GHz, matched tap, matched injection, switch off, off end-end, switch on, on end-end dB")
    print(np.round(rows[[0,2,6,10,18,19,22]],2))
    print("off TX->equiv RX dB min max",np.round([min(rows[:,4]),max(rows[:,4])],2))
    assert np.isfinite(rows).all()
