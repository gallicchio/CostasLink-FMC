"""Link, leakage and propagation screens. Run from project with EM; no plots or design writes."""
from math import log10, pi, sqrt
from pathlib import Path
import sys
import json

import numpy as np
from scipy.special import ndtr, ndtri

from nets import pins, two

sys.path[:0] = ["sim", "sim/aslaid"]
import tx_line as t
import cascade as ca


def db(z):
    return 20*np.log10(abs(z))


def timing():
    raw = json.loads(Path("sim/aslaid/out/cascade.json").read_text())
    for name in ["rx", "tx"]:
        data = raw[name]
        f = np.array(data["f"])
        h = np.array(data["aslaid_re"]) + 1j*np.array(data["aslaid_im"])
        tau = -np.gradient(np.unwrap(np.angle(h)), f)/(2*pi)*1e9
        ix = np.flatnonzero(np.isin(f/1e9, [5,5.2,5.5,5.8,6]))
        print(name, "GHz, gain dB, group delay ns", np.round(np.c_[f[ix]/1e9, db(h[ix]), tau[ix]], 3))
    for length in (24,75,81):
        for z in (35.1,50.5):
            p,rf = t.response("C",length,z)
            print("joined section",length,"mm",z,"ohms, pin",t.measure(p),"RF",t.measure(rf))
    for m in [40,80]:
        fixed = 1.824 + .225 + 1.3 + .9 + 1 + .3 + 2*m*.0071
        print("carrier mm per leg",m,"subtotal excluding FPGA",fixed,
              "ZCU scaled",fixed+.60*4.2, fixed+.67*4.6,
              "slow",fixed+4.6)


def budget():
    loss = db(4*pi*5800e6*1000/299792458)
    enbw = pi*390*283/(2*(390+283))
    print("FSPL",loss,"RF in dBm",20+48-loss,"arm noise 200 MHz",-174+10*log10(200e6)+3,
          "two-pole equivalent MHz",enbw,"noise increment dB",10*log10(enbw/200))
    # Continuous, independent real Gaussian opportunities/hour. Not a Rice crossing prediction.
    trials = 2*200e6*3600*4
    z = -ndtri(1/trials)
    print("4 tails, 400 M comparisons/s, sigma for one/h",z)
    for n,need in [(1,30),(2,34)]:
        crest = np.hypot(1/.98+n,n)
        p = 10**(need/20)/(2*crest)
        print(2*n+1,"levels: peak/step dB",db(crest),"halfstep/rms at posted limit",p,"false/h",trials*ndtr(-p),
              "dB for 1/hour",db(2*z*crest),"if per axis noise -3 dB",db(sqrt(2)*z*crest))
        for cable,boost in [(.7,0),(14,0),(9.6,0),(.7,7),(.7,10)]:
            print("  cable/boost dB",cable,boost,"posted/corrected (same scalar convention, ENBW adjusted) km",
                  round(10**((45+boost-cable-6-need)/20),3),
                  round(10**((45+boost-cable-6-db(2*z*crest)-10*log10(enbw/200))/20),3))


def leak():
    assert pins["U780"]["2"] == "TX_TAP_B" and pins["U780"]["4"] == "ST_SW"
    assert two("R775","TX_OUT","TX_TAP") == two("R801","ST_LINE","RX_IN") == 1000
    assert np.isclose(two("C776","TX_TAP","TX_TAP_B"),47e-12,atol=1e-15)
    assert np.isclose(two("C782","ST_SW","ST_LINE"),47e-12,atol=1e-15)
    tx, _ = ca.tx_aslaid()
    rx, (a,b), _ = ca.rx_aslaid()
    mod, Is = tx.srcs["MOD"]
    rows = []
    for f in ca.F_ALL[(ca.F_ALL>=4.9e9)&(ca.F_ALL<=6e9)]:
        v = tx.solve(f,{mod:Is(f)})
        pick = db(v[tx.ports["TAPSW"][0]]/v[tx.ports["TXANT"][0]])
        st = rx.drive_port(f,"ST")
        ant = rx.drive_port(f,"RXANT")
        inj = db((st[a]-st[b])/(ant[a]-ant[b]))
        rows.append([f/1e9,pick,inj,pick+inj,20+pick+inj-24,20+pick+inj-18])
    print("TX port -> matched U780.2, matched U780.4 -> equivalent RX port.")
    print("GHz / pickoff dB / injection dB / sum dB / +20 dBm -> RX-equiv dBm assuming 24 or 18 dB isolation")
    print("Last two columns only extrapolations >5.85 GHz; no switch re-reflections modelled.")
    print(np.round(rows,2))
    print("Estimate of arm rejection at 500 MHz",
          -10*log10((1+(500/390)**2)*(1+(500/283)**2)))


timing()
budget()
leak()
