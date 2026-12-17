"""Loaded TX ladder, ADC codes and false crossing sensitivity. Run with system Python in project."""
from math import exp, hypot, log, log10, pi, sqrt
import sys

from scipy.optimize import brentq
from nets import two, pins, parts

sys.path.insert(0, "sim")
import tx_drive as drive


def db(x):
    return 20*log10(x)


for x, b in (("I",700), ("Q",720)):
    for i,leg in enumerate("PN"):
        jp, bb = "TX"+x+"_J"+leg,"BB"+x+leg
        for j in range(4):
            assert two(f"R{b+2*j+i}","TX"+x+str(j)+"_"+leg,jp)==68.1
        r1 = two(f"R{b+8+2*i}",jp,bb)
        r2 = two(f"R{b+9+2*i}",bb,"GND")
        rt = two(f"R{b+12+i}","TRIM_"+x+leg,bb)
        assert (r1,r2,rt)==(174.,124.,909.)
    for i in [0,1]:
        assert "68R" in parts[f"RN{b+i}"]["value"]
drive.RS = 68
ib = 41e-6
print("Including 41 uA sourcing per modulator input and 909 ohm to ideal trim")
for name, path, model in drive.MODELS:
    m = drive.ibis.model(path,model)
    print(name)
    for col in (1,2,3):
        def solve(k,vt):
            def bb(v):
                return (v/r1+vt/rt+ib)/(1/r1+1/r2+1/rt)
            def amps(v):
                return [drive.leg(m,v,hi,col) for hi in ([True]*k+[False]*(4-k))]
            j = brentq(lambda v:(v-bb(v))/r1-sum(amps(v)),0,3)
            return bb(j),max(map(abs,amps(j)))
        for vt in (0, .5, 2.5, 5):
            v = [solve(k,vt)[0] for k in range(5)]
            i = max(solve(k,vt)[1] for k in range(5))
            s = (v[-1]-v[0])/2
            delta = brentq(lambda t: solve(2,t)[0]-solve(2,0)[0]-s/.98,0,5)
            print("col %d Vtrim %.1f Vpin %.4f/%.4f/%.4f, diff step %.2f mV Imax %.2f mA, pilot trim %.3f" %
                  (col,vt,v[0],v[2],v[-1],s*1e3,i*1e3,delta))
        # Conservative common trim 1 V, adjust the I+ and I- trims symmetrically around it.
        d = brentq(lambda t: solve(2,1+t/2)[0]-solve(2,1-t/2)[0]-s/.98,0,2)
        print("1V mean trims, delta %.3f V; idle common %.4f V" %
              (d,(solve(2,1+d/2)[0]+solve(2,1-d/2)[0])/2))
        for n in (1,2):
            i = solve(2+n,1+d/2)[0]-solve(2-n,1-d/2)[0]
            q = solve(2+n,1)[0]-solve(2-n,1)[0]
            peak = hypot(i,q)
            mod = -1.36+db(peak/.5)
            print(" %dx%d peak V %.4f, idealized modulator %.2f dBm, needed attenuation for 20 dBm %.2f" %
                  (2*n+1,2*n+1,peak,mod,mod+34.03-20))

ri = two("R861","DEM_IHI","I_INP")
rs = two("R867","DEM_IHI","DEM_IHI_S")
rf = two("R862","I_INN","I_AMPP")
att = 1/(1+two("R951","I_AMPP","ADC_BN")/two("R952","ADC_BN","GND"))
for i,pin in enumerate((34,35,36,38,39,40,41,42),4):
    assert pins["U910"][str(pin)] == f"ADC_D{i}"
assert {n for n in pins["U910"].values() if n.startswith("ADC_D") and n[-1].isdigit()}=={f"ADC_D{k}" for k in range(4,12)}
print("Approx aligned CW or peak vector. No DSA attenuation, gain referenced to 450 ohm output load")
for p in (-75,-65,-55,-50,-40,-35,-30,-15):
    rfpk = sqrt(2*50*.001*10**((p+35.567)/10))
    dem = rfpk*10**(5.8/20)*500/450
    fda = dem*rf/(ri+rs+25)
    print("dBm",p,"dem input dBm",round(p+35.567,2),"extrapolating even above compression:",
          "single-leg peak mV %.2f, ADC differential mV %.2f top-8 steps %.2f"%(fda*500,fda*att*1000,fda*att*128))

# For flat noise shaped by two real low-pass poles, the positive-frequency
# spectral moments give sqrt(m2/m0) in Hz = sqrt(f1*f2).
f1,f2 = 390e6,283e6
bw = pi*f1*f2/(2*(f1+f2))
attempts = 3600*4*sqrt(f1*f2)
z = sqrt(2*log(attempts))
print("Rice two-pole Gaussian upcrossings at four boundaries. ENBW, f_rms, one/h z:", bw,sqrt(f1*f2),z)
for n,posted in [(1,30),(2,34)]:
    peak = hypot(1/.98+n,n)
    margin = 10**(posted/20)/(2*peak)
    need = db(2*z*peak)
    print("grid",2*n+1,"SNR single-axis reference dB",need, "w/ENBW",need+10*log10(bw/2e8),
          "raw crossings/h if posted is actual arm SNR", attempts*exp(-margin**2/2))
    print("ranges km, subtracting ENBW increment from 45 dB",*[round(10**((45+boost-cable-6-need-10*log10(bw/2e8))/20),3)
           for cable,boost in [(.7,0),(14,0),(9.6,0),(.7,7),(.7,10)]])
