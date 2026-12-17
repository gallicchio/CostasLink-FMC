"""Compare two-dimensional overlap to RF through transmission. Run before/after patch 05."""
from math import dist
import sys

import numpy as np
from shapely import LineString, Point
sys.path.insert(0,"sim/aslaid")
import cascade as ca

board = ca.X.board()
ox, oy = board["fp"]["J101"][:2]
def pos(x,y):
    return round(x-ox+8.9,5), round(y-oy+34.25,5)

legs = [(pos(x,y),pos(u,v),w) for x,y,u,v,w,l,n in board["seg"] if l=="F.Cu" and n=="RFA_N_RX"]
for a,b,w in legs:
    if w != .1 or a[0]==b[0]:
        continue
    for p,q,t in legs:
        if t!=.3 or p[0]==q[0]:
            continue
        d = Point(b).distance(LineString([p,q]))
        print("Narrow end",b,"wide diagonal",p,q,"nearest end",min(dist(b,p),dist(b,q)))
        print("Distance to centerline and copper overlap depth mm",d,(w+t)/2-d)
for name in ca.K.SECTIONS:
    if name.startswith("LO"):
        c,info = ca.K.as_laid(name)
        print(name,"S21 5.8 GHz dB",ca.K.db(c.s21(5.8e9,*c.ports)))

if "--compare" in sys.argv:
    import json
    from pathlib import Path
    original = json.loads(Path("sim/aslaid/out/cascade.json").read_text())
    rx,load,_ = ca.rx_aslaid()
    tx,_ = ca.tx_aslaid()
    for tag,gain in [("rx", ca.rx_gain(rx,load)),("tx",ca.tx_gain(tx))]:
        delta = gain-np.array(original[tag]["aslaid"])
        print(tag,"peak absolute difference from committed cascade dB",max(abs(delta)))
