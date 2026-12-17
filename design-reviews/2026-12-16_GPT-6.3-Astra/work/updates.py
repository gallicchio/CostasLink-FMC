"""Check the carrier model with a realizable SPI update interval. Run from project."""
import sys
import numpy as np

from nets import pins

sys.path.insert(0, "sim/lock")
import carrier_loop as c

for part, pad in [("U400",21),("U620",6),("U750",17),("U820",17)]:
    assert pins[part][str(pad)] == "SCLK"
assert pins["U620"]["1"] == "3V3_A"
print("Bit time ns, example time between 24th edges (23 periods + first half cycle + t9) ns")
for ns in [50,100,125]:
    print(ns,23*ns + max(13,ns/2) + 100)
print("Inspect model only: same analog chain and TU-scaled two-frame compute/queue delay,")
print("preserve jump wait and minimum clean tracking duration, NOT EMA and watch time constants.")
print("No DAC slew, SPI pauses, clipping or extra ADC quantization/noise.")
for us in [1,3,4]:
    c.TU = us*1e-6
    c.SPU = round(c.FS*c.TU)
    c.SETTLE = int(np.ceil(60/us))
    c.PULL_FOR = int(np.ceil(50/us))
    f = np.geomspace(1e2,1e5,2048)
    L,_ = c.response(f)
    k = np.argmin(abs(abs(L)-1))
    print("TU us",us, "SPU",c.SPU, "unity Hz",round(f[k]),"margin deg",round(180+np.angle(L[k],deg=True),2))
    for off in [-365,-250,0,250,365]:
        z = c.simulate(off*1e3, t_end=3e-3, seed=1)
        tail = z["th"][-int(500/us):]
        print(off, "kHz; lock us", None if z["t_lock"] is None else round(1e6*z["t_lock"]),
              "last 500us phase rms deg", round(np.rad2deg(np.mean(tail**2)**.5),3),
              "events",",".join(e["kind"] for e in z["events"]))
