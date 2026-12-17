"""DC and small-signal checks from the exported schematic. SI units unless printed otherwise."""
from itertools import product
from math import pi, log, sqrt
import numpy as np
from scipy.optimize import brentq
from nets import on, pins, two, values


def feed(k, name, upper, lower="GND"):
    return two(f"R{k}", upper, name), two(f"R{k+1}", name, lower)


def limits(a, b, lo, hi, leak=0, tol=0.01):
    return (lo * (1 + a/b*(1-tol)/(1+tol)) - leak*a*(1-tol),
            hi * (1 + a/b*(1+tol)/(1-tol)) + leak*a*(1+tol))


def pair(nums):
    return "..".join("%.5g" % n for n in nums)


for k in (200, 350, 1301, 1351, 1400):
    u = pins[f"U{k}"]
    r = two("R"+str(k+2 if k < 1000 else k+1 if k < 1400 else 1401), u["9"], "GND")
    print(f"U{k}", u["5"], "=>", u["6"], "ILM", r, "Eq.7 A (extrapolation if R>6650)", round(3334/r, 3),
          "V/A", r*182e-6, "FLT", u["4"])
    if k < 1000:
        a, b = feed(k, u["1"], u["5"])
        print("  UV/rise", pair(limits(a, b, 1.183, 1.223, 1e-7)))
a, b = feed(356, "OV_JACK", "JACK_IN")
print("jack OV/rise", pair(limits(a, b, 1.183, 1.223, 1e-7)), "fall",
      pair(limits(a, b, 1.076, 1.116, 1e-7)))
a, b = feed(358, "JACK_GOOD", "JACK_IN")
for vin in [10.2, 11.45, 14.6]:
    print("JACK_GOOD at", vin, "worst sink (-3.1uA)", round((vin-3.1e-6*a*1.01)/(1+a*1.01/b/.99),4),
          "nom/no leakage", round(vin/(1+a/b),4))
cbus = sum(two(r, "12V_BUS", "GND") for r, _ in on["12V_BUS"] if r.startswith("C"))
print("12V_BUS direct C uF", cbus*1e6, "90us coast, 1A V", 90e-6/cbus)

for k, base in [(320, "5V5"), (330, "3V8")]:
    a, b = feed(k, "FB_"+base, base+"_SW")
    boot = two(f"C{k+2}", "BST_"+base, "SW_"+base)
    freq = two(f"R{k+4}", "RT_"+base, "GND")
    L = two(f"L{k}", "SW_"+base, base+"_SW")
    assert abs(freq - 9090) < 1 and abs(boot - 1e-7) < 1e-10
    v = .8*(1+a/b)
    print(base, "nom", v, "25C", pair(limits(a,b,.792,.808)), "0-85", pair(limits(a,b,.788,.812)),
          "full", pair(limits(a,b,.784,.816)), "with 150nA", pair(limits(a,b,.784,.816,150e-9)),
          "0.1% divider with 150nA", pair(limits(a,b,.784,.816,150e-9,.001)),
          "A pp @12V", round(v*(1-v/12)/L/2.1e6,3))
    a, b = feed(k+2, "EN_"+base, "12V_BUS")
    print("  EN e.g.", 1.21*(1+a/b)-a*.7e-6, "worst high, no pull", limits(a,b,1.21,1.28)[1])
for k, rail, change in [(220, "5V0_RX", 267e3), (230, "5V0_TX", 267e3), (240, "5V0_A", 274e3),
                         (250, "2V5", 127e3), (1160, "5V0_OUT", 267e3)]:
    p = pins[f"U{k}"]
    assert p["4"] == "RAILS_PG" and p["8"] == p["9"] == p["10"] == rail
    r = two(f"R{k+2}", p["7"], "GND")
    c = two(f"C{k+2}", p["7"], "GND")
    a, b = feed(k+3, p["5"], rail)
    nom = r*150e-6
    v = (nom*.99**2-.002, nom*1.01**2+.002)
    pg = limits(a,b,.19,.21,1e-7)
    print(rail, "DC", pair(v), "PG", pair(pg), "fall high (typ hyst)", round(limits(a,b,.184,.204,1e-7)[1],4),
          "PG high if changed", round(limits(change,b,.19,.21,1e-7)[1],4), "tau/ms", round(1e3*r*c,1))
    print("  PG divider parallel kOhm, high", a*b/(a+b)*1.01e-3, "PG at Vout low, min FB w/o leak", v[0]/(1+a*1.01/b/.99))
    if k == 240:
        print("5V0_A t to 5.01 from 93%, nominal/ms", -log((nom-5.01)/(.07*nom))*r*c*1e3)
a, b = feed(340, "FB_N2V5", "N2V5")
print("negative magnitude", pair(limits(a,b,1.202,1.238)))
a, b = feed(281, "CMP_EN", "VADJ")
print("CMP_EN, 1.71V with 500k EN pulldown", 1.71/(1+a/b+a/500e3))
print("Gated rails inquiry", on["CMP_EN"])
for i, drv, rec in [(0,665,6),(1,615,3)]:
    assert pins[f"U{drv}"]["5"].startswith("3V3_PLL") and pins["U640"]["5"] == "2V5"
    rd = two(f"R{6400+10*i}", pins[f"U{drv}"]["4"], f"CLK{i}_LINE")
    cc = two(f"C{6400+10*i}", f"CLK{i}_LINE", pins["U640"][str(rec)])
    rt = two(f"R{6402+10*i}", "VAC_REF", pins["U640"][str(rec)])
    assert abs(two("C642","VAC_REF","GND")-1e-7)<1e-15
    print("U640 input",rec,"edge to VAC_REF Vpp, if driver 20 ohm",3.3*rt/(rd+20+rt),
          "tau us",1e6*cc*(rd+20+rt),"peak hypothetical clamp mA at .2V",
          ((1.65-.2)/(rd+20)-.2/rt)*1000)
for r in ["MISO_M","SCLK","MOSI","SPI_CS_STROBE","SPI_SCLK","SPI_MOSI","LOOP_HOLD","TX_ENABLE","TX_INH","CLK_SEL_B","FLT_N"]:
    print(r,on[r])
a, b = feed(637, "VMID_DIV", "3V3_A")
vm = 3.3*b/(a+b)
print("mid", vm, "range", pair([3.234/(1+a*1.01/(b*.99)),3.366/(1+a*.99/(b*1.01))]))
for k, x, d in [(860, "I", "B"), (870,"Q","A")]:
    hi = "DEM_"+x+"HI"
    lo = "DEM_"+x+"LO"
    rs = two(f"R{k+7}", hi+"_S", hi)
    assert two(f"R{k+8}",lo+"_S",lo)==rs
    for i, (n, src, leg) in enumerate([("N", lo,"P"),("P",hi,"N")]):
        v, o = x+"_IN"+n, x+"_AMP"+leg
        ri = two(f"R{k+i}",src,v)
        rf = two(f"R{k+2+i}",v,o)
        cf = two(f"C{k+i}",v,o)
        ro = two(f"R{k+5+i}",o,x+"_OUT"+leg)
        upper = k == 870
        rnum = 951 + 2*(2*upper+i)
        rt, rb = feed(rnum,"ADC_"+d+(leg if upper else n),o)
    cd = two(f"C{k+2}",hi,lo)
    print(x, "FDA gain (from tap/ideal internal)", rf/ri, rf/(ri+rs+25),
          "CM @summing node", (3.78*rf+vm*(ri+rs+25))/(rf+ri+rs+25),
          "at ADC",vm*rb/(rt+rb),"mA/leg", vm*1e3/(rt+rb))
    vo = 3.78*(rt+rb)/(25+rs+ri+rf+rt+rb)
    rth = 1/(1/(rt+rb)+1/(25+rs+ri+rf))
    print("PD Hi-Z conditional output",vo, "Rth including 22", rth+ro,
          "current at 0.3V (mA)", (vo-.3)/(rth+ro)*1e3,
          "feedback pole MHz",1e-6/(2*pi*rf*cf), "shunt pole w/400 Ohm diff MHz",
          1e-6*(1/(2*ri)+1/(2*(25+rs)))/(2*pi*cd))
    cap = two("C"+str(964-int(upper)), "ADC_"+d+"P", "ADC_"+d+"N")
    print("ADC differential filter (external only) MHz",1e-6*(1/rt+1/rb)/(4*pi*cap))
for i in range(9):
    x = pins[f"U{900+i}"]["5"]
    t = two(f"R{900+2*i}",x,x[:-2])*two(f"C{900+2*i}",x,"GND")
    assert abs(t-.001)<1e-9
print("Window threshold: tau", t, "s; V at pins if DAC=0 and signal=2.40",
      round((vm-1.4)*1000/(1000+100+22*2),3), "(2 comparators, Eq.1 DC)")
for k, x in [(650,"REFIN")] + [(1000+i*10,"IN"+str(i)) for i in range(7)]:
    a = two(f"R{k}",x+"_JACK",x+"_TAP")
    b = two(f"R{k+1}",x+"_TAP",x+"_X")
    c = two(f"C{k+5}",x+"_X","GND")
    r1 = two(f"R{k+2}",x+"_TAP",x+"_IN")
    assert pins[f"D{k}"] == {"1":"N2V5","2":"2V5","3":x+"_IN"}
    r2 = two(f"R{k+3}",x+"_TH",x+"_TH_F")
    cf = two(f"C{k+2}",x+"_TH_F","GND")
    r3 = two(f"R{k+7}",x+"_TH_F",x+"_REF")
    r4 = two(f"R{k+8}",x+"_REF",x+"_N")
    up, dn = feed(k+4,x+"_TDIV",x+"_D","N2V5")
    td = two(f"C{k+3}",x+"_TDIV","GND")
    assert (a,b,r1,r2,r3,r4,up,dn)==(24.9,24.9,100,100,100,3300,10000,15000)
print("AC time constants ns, Zsrc 0/50", (a+b)*c*1e9,(a+b+50)*c*1e9,
      "power per resistor, 5V",25*a/(a+b)**2)
print("TH_DAC filter ms",td*up*dn/(up+dn)*1e3,"TH_F us",cf/(1/r2+1/(r3+r4))*1e6)
for label, r in [("fast", r3), ("slow",r2+r3)]:
    f = r/(r+r4)
    print(label, "feedback",f,"hyst V (fast swing min/typ/max)",*[round(f*s,5) for s in [.25,.35,.45]],
          "midpoint min/max (V)", *[round((v*dn-2.5*up)/(up+dn)*(1-f)+1.2*f,5) for v in (0,5)])
for k in range(1100,1160,10):
    assert two(f"R{k+2}",pins[f"U{k+1}"]["4"],pins[f"J{k}"]["1"]) == 2
    assert pins[f"U{k+1}"]["6"]=="TX_INH"
i = 4.98/(50+2+.52)
print("LMG 50R high A/V, open first V, R power W",i,50*i,100*i,2*i**2)
for freq, duty in [(10e6,.5),(30e6,.5),(0,1)]:
    q = freq*40e-3/30e6
    six = 6*(q+i*duty)
    print("LMG", freq, duty, "driver W",4.98*q+.52*i*i*duty, "six rail A",six,
          "12V total, replacing pending typical/max", *[round(load + (six-pending)*5.52/(12*.88),3)
          for load,pending in [(.973,.010),(1.172,.0125)]])
    print("smaller supply 11.4V bus, max-estimate, 88% incl 175mA PA",
          ((.820-.0125+six)*5.52+1.301*3.79)/(.88*11.4)+.175+.1+.001)
for i, src in enumerate(["VCXO_VC","RXDET_V","TXDET_V","12V_BUS","5V0_A","3V3_CMP",
                          "5V0_RX","5V0_TX","8V0_PA","ILM_20","ILM_35","ILM_MTX","ILM_MRX"]):
    net = f"TEL{i}"
    a = two(f"R{1220+2*i}",src,net)
    b = two(f"R{1221+2*i}",net,"GND") if f"R{1221+2*i}" in values else np.inf
    c = two(f"C{1220+i}",net,"GND")
    print("TEL",i,src, "gain", round(1/(1+a/b),4),"us", round(1e6*c/(1/a+1/b),2))
for i in range(1211,1218):
    src = pins[f"R{i}"]["1"]
    assert two(f"R{i}",src,pins[f"D{i}"]["2"])==1000
print("LED at 2.0V Vf, 0.1V sink: mA", (3.3-2-.1)*1e3/1000)

# PLL transimpedance CP -> TUNE by two-node KCL, evaluated independently of sim/loop_tolerance.
for base, x in [(500,"RX"), (520,"TX")]:
    cp, lf, vt = "CP_"+x,"LF_"+x,"TUNE_"+x
    vals = [two(f"C{base+11}", cp,"GND"),two(f"C{base+12}",lf,"GND"),
            two(f"C{base+13}",vt,"GND"),two(f"R{base+4}",cp,lf),two(f"R{base+5}",cp,vt),
            two(f"R{base+3}","RSET_"+x,"GND")]
    assert np.allclose(vals,[390e-12,6.8e-9,160e-12,820,2e3,5100],atol=1e-16)


def loop(f, p, cp, kv, n):
    s = 2j*pi*f
    c1,c2,c3,r2,r3,rs = p
    y = s*c1 + s*c2/(1+s*r2*c2)
    zt = 1/(y*(1+s*r3*c3)+s*c3)
    return 1.63*(cp+1)/rs*kv*1e6*zt/(n*s)


print("Icp/code7 mA", 1.63*8/vals[-1]*1000)
freq = np.geomspace(100,1e7,2000)
for pfd, rf, code in [(25,5800,7),(25,4900,7),(10,5800,7),(20,5800,7),(25,4900,5)]:
    for kv in (40,60,80,100):
        out = []
        for signs in product([-1,1],repeat=6):
            p = vals*(1+np.array(signs)*[.01,.05,.05,.01,.01,.01])
            def gain(f):
                return loop(f,p,code,kv,rf/pfd)
            fc = brentq(lambda f:abs(gain(f))-1,1e3,1e6)
            g = gain(freq)
            out.append((fc/1e3,180+np.angle(gain(fc),deg=True),20*np.log10(np.max(abs(g/(1+g))))))
        cols = np.array(out)
        print("PFD/RF/CP/K",pfd,rf,code,kv,"kHz %.1f-%.1f, PM %.2f-%.2f, peak %.2f dB" %
              (cols[:,0].min(),cols[:,0].max(),cols[:,1].min(),cols[:,1].max(),cols[:,2].max()))
