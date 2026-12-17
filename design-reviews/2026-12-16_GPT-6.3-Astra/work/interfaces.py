"""Additional net assertions, control-path margins and placed connector checks. Run with EM."""
from math import dist, isclose, log, pi
from pathlib import Path
import struct
import sys

import numpy as np
from nets import pins, placed, two, values


def part(ref, a, b, value):
    actual = two(ref, a, b)
    assert isclose(actual, value), (ref, actual)
    return actual


for n, src, dest, val in [
    ("R611", "VCXO_OUT", "REF_RX", 33), ("R661", "REF_TX_SRC", "REF_TX", 33),
    ("R670", "REFOUT_DRV", "REFOUT_JACK", 33), ("R668", "CLK_SEL", "CLK_SEL_B", 4700),
    ("R669", "CLK_SEL_B", "GND", 10000), ("C611", "VCXO_VC", "GND", 10e-9),
    ("R631", "VC_SW", "VCXO_VC", 100), ("R620", "3V3_A", "VREF_VC", 100),
    ("C621", "VREF_VC", "GND", 1e-6), ("R635", "Q_AMPP", "INT_SUM", 10000),
    ("R636", "Q_AMPN", "INT_REF", 10000), ("C636", "INT_SUM", "VC_ANA", 1e-7),
    ("C637", "INT_REF", "VMID", 1e-7), ("R639", "VMID_DRV", "VMID", 22),
    ("C631", "VMID", "GND", 1e-6), ("C639", "VMID_DIV", "GND", 1e-7),
    ("C691", "ADC_OSC", "ADC_CLKP", 1e-7), ("C692", "ADC_CLKN", "GND", 1e-7),
    ("R771", "8V0_PA", "PA_IADJ", 3480), ("R772", "PA_IADJ", "GND", 1000),
    ("L770", "TX_P_OUT", "BIAS_U770", 33e-9), ("R770", "8V0_PA", "BIAS_U770", 0),
    ("R795", "5V0_TX", "TX_INH", 10000), ("R101", "ADC_DCO_N", "GND", 1000),
    ("R102", "FMC_GA1", "EE_E0", 100), ("R103", "FMC_GA0", "EE_E1", 100),
    ("R104", "EE_WC", "GND", 10000), ("R1209", "3V3_D", "HK_SCL", 4700),
    ("R1210", "3V3_D", "HK_SDA", 4700), ("R1260", "2V5", "TEL_REF", 10),
    ("C1242", "TEL_REF", "GND", 10e-6), ("C1243", "TEL_MUX", "GND", 470e-12)
]:
    part(n, src, dest, val)
for i, label in enumerate(("RX", "TX")):
    base = 500 + 20*i
    assert pins[f"U{base}"]["25"] == pins[f"R{1212+i}"]["1"] == pins["U1201"][str(5+2*i)] == "LD_"+label
    part(f"C{base+14}", "REF_"+label, "REFIN_"+label, 1e-7)
    for k, sign in enumerate("PN"):
        net = f"RFA_{sign}_{label}"
        part(f"L{base+k+1}", net, "3V3_PLL_"+label, 27e-9)
        part(f"C{base+k+15}", net, f"LO_{label}_{'NP'[k]}", 1.5e-12)
    b = 1300 if i else 1350
    part(f"C{b}", label+"_ANT", "TX_OUT" if i else "RX_IN", 1e-10)
    part(f"L{b}", label+"_ANT", "M"+label+"_RF", 6.8e-9)
    part(f"C{b+1}", "M"+label+"_RF", "GND", 1e-10)
    part(f"L{b+1}", "M"+label+"_RF", "M"+label+"_FEED", 1e-6)
    part(f"C{b+2}", "M"+label+"_FEED", "GND", 1e-6)
    part(f"R{b}", "M"+label+"_FEED", "GND", 1e4)
    b = 790 if i else 840
    part(f"R{b}", label+"DET_IN", "GND", 51)
    part(f"R{b+1}", f"U{b}_TADJ", "GND", 499)
    part(f"C{b}", label+"DET_IN", f"U{b}_HI", 47e-9)
    part(f"C{b+1}", f"U{b}_LO", "GND", 47e-9)
    r = 860 + i*10
    part(f"R{r+4}", "VMID", "IQ"[i]+"_VOCM", 1000)
    part(f"C{r+3}", "IQ"[i]+"_VOCM", "GND", 100e-9)
for i in range(13, 16):
    net = pins["U1220"][str(20-i)]
    part(f"R{1220+2*i}", "TEL_REF", net, 1e4)
    part(f"C{1220+i}", net, "GND", 1e-8)
    assert set(pins[f"TH{1220+i}"].values()) == {net, "GND"} and values[f"TH{1220+i}"] == "10k NTC"
for ref, pair in {"D350": ("JACK_IN", "12V_JACK"), "D351": ("JACK_IN", "GND"),
                  "D1400": ("FAN_12V", "GND")}.items():
    assert (pins[ref]["1"], pins[ref]["2"]) == pair
for i in range(1211, 1218):
    assert pins["D"+str(i)]["1"] == ("LED_STAT_K" if i == 1214 else "LED_K")
print("Control, LO, PA bias, mast, detector, ADC and diode net assertions passed")
print("LD: load mA at VOH(min) with Vf=2, sink 0.1, 1k", 3.2505-.4-2-.1,
      "TCA VIH worst", .7*3.3495)
print("ADC nominal max+50ppm MHz", 80*1.00005, "period ns", 12.5/1.00005)
print("I2C passive max pF for 300ns 30-70%", 3e5/(4700*log(7/3)))
print("Analog integrator linear slope V/s per mV", -1e-3/(1e4*1e-7))
print("Detector load (ideal blocks)", 1/(1/51+1/110+2j*pi*5.8e9*.05e-12))
cs = 470e-12 + 15e-12
cap = cs + 10e-9
err = cs/cap
print("MUX sharing for FS step: fraction, initial codes", err, err*4096)
for rs in (1000, 51000/6.1, 10000, 16650):
    print("  Rs, us to 0.5 LSB", rs, 1e6*rs*cap*log(err*8192))

buf = Path("hardware/fru/CostasLink-FMC_fru.bin").read_bytes()
assert len(buf) == 256 and sum(buf[:8]) % 256 == 0
j = 8*buf[3]
assert sum(buf[j:j+8*buf[j+1]]) % 256 == 0
j = 8*buf[5]
while True:
    h = buf[j:j+5]
    d = buf[j+5:j+5+h[2]]
    assert sum(h) % 256 == (sum(d) + h[3]) % 256 == 0
    if h[0] == 2:
        print("FRU load #, 10mV nom/min/max, ripple mV, min/max mA", struct.unpack("<B6H",d))
    else:
        print("FMC record type, connector field, LA count", h[0], d[4], d[5])
        assert h[0] == 250
    j += len(d)+5
    if h[1] & 128:
        break
vertical = {r:f[3:5] for r,f in placed.items() if f[0] == "SMA vertical"}
print("Vertical sockets", len(vertical), "nearest center distances")
for r, pos in sorted(vertical.items()):
    print(r, min((round(dist(pos,p),3),q) for q,p in vertical.items() if q!=r),
          "nearest mounting hole", min((round(dist(pos,f[3:5]),3),q) for q,f in placed.items() if q.startswith("H")))
print("Edge hardware y pitch")
edge = ["J1300","J650","J350","J1400","J670","J1350"]
for a,b in zip(edge,edge[1:]):
    print(a,b,round(placed[b][4]-placed[a][4],2))

sys.path.insert(0,"sim/aslaid")
import chains as ch
for tag in ("RX","TX"):
    sections = [name for name in ch.SECTIONS if name.startswith("LO "+tag)]
    nets = [net for name in sections for net in ch.SECTIONS[name][0]]
    for rl in (50,100):
        c = ch.C.Circuit("Differential LO")
        info = ch.X.extract(c,nets,supply_node=ch.plane_node(c))
        (p,a),(n,b) = [[info["pad"][r] for r in ch.SECTIONS[name][1]] for name in sections]
        c.port("P",p)
        c.port("N",n)
        c.z2(a,b,lambda f:rl)
        for ghz in (4.9,5.2,5.8,6):
            v = c.solve(ghz*1e9,{p:.04,n:-.04})
            gain = 10*np.log10(abs(v[a]-v[b])**2*25/rl)
            print(tag, "50 ohm sources",rl,"ohm diff load",ghz,"GHz",
                  round(gain,3),"dB", "imbalance dB/deg",
                  round(20*np.log10(abs(v[a]/v[b])),3),round(np.angle(-v[a]/v[b],deg=True),3))
