#!/usr/bin/env python3
"""Read-only, independent arithmetic for the io_baseband review. No project imports or writes."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "project"
M = json.loads((ROOT / "build/model.json").read_text())
P = M["parts"]


def value(ref, expected=None, nets=None):
    part = P[ref]
    if expected is not None:
        assert part["value"] == expected, (ref, part["value"], expected)
    if nets is not None:
        assert part["pins"] == nets, (ref, part["pins"], nets)
    return part


def parallel(*rs):
    return 1 / sum(1 / r for r in rs)


def rc(r, c):
    return r * c, 1 / (2 * math.pi * r * c)


def db(x):
    return 20 * math.log10(x)


print("MODEL ASSERTIONS")
for k in range(7):
    b = 1000 + 10 * k
    n = f"IN{k}"
    value(f"R{b}", "24R9", {"1": n + "_JACK", "2": n + "_TAP"})
    value(f"R{b+1}", "24R9", {"1": n + "_TAP", "2": n + "_X"})
    value(f"C{b+5}", "1n", {"1": n + "_X", "2": "GND"})
    value(f"R{b+2}", "100R", {"1": n + "_TAP", "2": n + "_IN"})
    value(f"R{b+3}", "100R")
    value(f"R{b+4}", "10k")
    value(f"R{b+5}", "15k")
    value(f"R{b+7}", "100R")
    value(f"R{b+8}", "3k3")
    value(f"D{b}", "BAV99", {"1": "N2V5", "2": "2V5", "3": n + "_IN"})
    value(f"Q{b}", "AO3400A", {"1": "TERM_" + n, "2": "GND", "3": n + "_X"})
value("R650", "24R9")
value("R651", "24R9")
value("C655", "1n")
value("R652", "100R")
value("D650", "BAV99", {"1": "N2V5", "2": "2V5", "3": "REFIN_IN"})
for k in range(6):
    b = 1100 + 10 * k
    value(f"U{b+1}", "LMG1025-Q1")
    assert P[f"U{b+1}"]["pins"]["3"] == "5V0_OUT"
    assert P[f"U{b+1}"]["pins"]["4"] == P[f"U{b+1}"]["pins"]["5"] == f"OUT{k}_DRV"
    value(f"R{b+2}", "2R", {"1": f"OUT{k}_DRV", "2": f"OUT{k}_JACK"})
for ax, b in (("I", 860), ("Q", 870)):
    value(f"R{b}", "200R")
    value(f"R{b+1}", "200R")
    value(f"R{b+2}", "402R")
    value(f"R{b+3}", "402R")
    value(f"R{b+4}", "1k")
    value(f"R{b+5}", "22R")
    value(f"R{b+6}", "22R")
    value(f"C{b+3}", "100n")
for i in range(9):
    value(f"R{900+2*i}", "1k")
    value(f"C{900+2*i}", "1u")
for r in range(951, 959, 2):
    value(f"R{r}", "200R")
    value(f"R{r+1}", "124R")
value("C963", "1p5")
value("C964", "1p5")
value("R950", "10k")
value("C959", "1u")
value("C961", "100n")
value("C962", "100n")
value("C691", "100n")
value("C692", "100n")
assert P["U910"]["pins"]["56"] == "GND"
assert P["U910"]["pins"]["47"] == P["U910"]["pins"]["48"] == "GND"
assert [P["U910"]["pins"][str(n)] for n in (34, 35, 36, 38, 39, 40, 41, 42)] == [f"ADC_D{i}" for i in range(4, 12)]
assert P["U400"]["pins"]["2"] == "VADJ" and P["U400"]["pins"]["11"] == "GND"
assert [P["U400"]["pins"][str(n)] for n in (5, 6, 7, 19, 18, 17)] == ["GND"] * 3 + [None] * 3
assert [P["U402"]["pins"][str(n)] for n in (1, 2, 3)] == ["CS_A0", "CS_A1", "CS_A2"]
assert P["U101"]["pins"]["3"] == "GND" and P["U101"]["pins"]["7"] == "EE_WC"
print("Selected values and nets: PASS")

print("\nA2 TERMINATION, THRESHOLD, HYSTERESIS, FAULTS")
r = 24.9
p5 = (5 / 2) ** 2 / r
print(f"50-ohm mode Rtotal={2*r:.3f} ohm; ideal 5 V held at jack: I={5/(2*r)*1e3:.3f} mA, each 24.9 P={p5:.6f} W")
tau, fc = rc(2*r, 1e-9)
print(f"AC termination tau={tau*1e9:.3f} ns; high-pass corner={fc/1e6:.6f} MHz")
print(f"Threshold before feedback: Vtd=0.6*Vdac-1.0; 0..5 V -> -1.0..2.0 V; 12-bit step at pin={0.6*5/4096*1e3:.6f} mV")
for vod in (0.250, 0.350, 0.450):
    h = vod * 100 / 3400
    print(f"VOD={vod*1e3:.0f} mV -> external hysteresis={h*1e3:.6f} mV at pin, {2*h*1e3:.6f} mV at jack")
for vtd in (-1.0, 2.0):
    for vocm in (1.2,):
        for vod in (0.350,):
            lo = (3300*vtd + 100*(vocm-vod/2)) / 3400
            hi = (3300*vtd + 100*(vocm+vod/2)) / 3400
            print(f"Vtd={vtd:+.1f}: OUT+ low/high threshold states={lo:+.6f}/{hi:+.6f} V; delta={1e3*(hi-lo):.6f} mV")
print(f"Feedback Thevenin resistance={parallel(100,3300):.6f} ohm; bias error at 10 uA={10e-6*parallel(100,3300)*1e3:.6f} mV")
print(f"Maximum typical-range OUT+ current bound using VOCM=1.29 and VOD=0.45, Vtd=-1: {(1.29+0.45/2+1)/3300*1e3:.6f} mA")
for label, terminated in (("termination on", True), ("termination off", False)):
    if terminated:
        # Ideal +5 V source, R1 to tap, R2 to ground, and 100 ohm to a 0.65 V clamp.
        conduct = 1/r + 1/r + 1/100
        tap = (5/r + 0.65/100) / conduct
        iclamp = (tap - 0.65) / 100
        print(f"Power-off +5 V, {label}: tap={tap:.6f} V, clamp total={iclamp*1e3:.6f} mA, R100 P={iclamp**2*100:.6f} W")
        print(f"  Rjack P={((5-tap)**2/r):.6f} W; Rfoot P={(tap**2/r):.6f} W")
    else:
        iclamp = (5 - 0.65) / (r + 100)
        print(f"Power-off +5 V, {label}: clamp total={iclamp*1e3:.6f} mA, R100 P={iclamp**2*100:.6f} W")
for vj in (-0.8, -1.0, -2.0):
    x = -0.6
    tap = (vj + x) / 2
    print(f"AC mode with body diode at -0.6 V, Vjack={vj:+.1f}: tap={tap:+.3f} V, foot current={(vj-x)/(2*r)*1e3:+.3f} mA")
print("20 m cable at 100 pF/m charged to 5 V:")
cc = 20 * 100e-12
energy = 0.5 * cc * 25
print(f"  C={cc*1e9:.3f} nF, energy={energy*1e9:.3f} nJ; input each ideal series resistor gets ~{energy/2*1e9:.3f} nJ")

print("\nA3 OUTPUT LEVELS, REFLECTIONS, SHORTS, REPETITION")
for vdd in (4.75, 4.98, 5.25):
    i = vdd / (50 + 2 + 0.52)
    print(f"VDD={vdd:.2f}: I50={i*1e3:.3f} mA, V50={i*50:.6f} V, driver high-side P={i*i*0.52:.6f} W, R2 P={i*i*2:.6f} W, load P={i*i*50:.6f} W")
gamma_s = (2.52 - 50) / (2.52 + 50)
print(f"Source reflection coefficient (2+0.52 ohm)={gamma_s:.6f}; open and short load coefficients=+1,-1")
print(f"Open far-end first arrival ~{2*4.98*50/(50+2+0.52):.6f} V; reflections settle to the {4.98:.2f} V source voltage")
ishort = 4.98 / 2.52
print(f"Steady short before regulator limiting: I={ishort:.6f} A, R2 P={ishort**2*2:.6f} W (stocked R2 rating=0.1 W)")
print(f"At 30 MHz no-load operating point: internal supply power~{5*40e-3:.3f} W; at 30 MHz/100 pF total supply power~{5*51e-3:.3f} W")
print(f"At 1 MHz/100 pF using 1.7 mA graph slope: supply power~{5*1.7e-3:.3f} W; add 4.7 mW high-side conduction times duty")

print("\nC2 FDA, ADC, CLOCK")
print(f"THS local differential gain={402/200:.6f} V/V ({db(402/200):.6f} dB)")
for vcm in (3.2, 3.8):
    vx = (vcm/200 + 2.4032/402) / (1/200 + 1/402)
    print(f"Demod common mode={vcm:.3f} V -> ideal FDA summing-junction common mode={vx:.6f} V")
att = 400/(2*(25+22)+400)
print(f"Loaded demod-to-FDA-junction attenuation={att:.6f}; local FDA gain times attenuation={att*402/200:.6f} V/V")
print(f"Extra attenuation from adding 22 ohm each={-db(450/494):.6f} dB")
a = 124/(200+124)
print(f"ADC divider={a:.9f}; Vcm={2.4032*a:.6f} V; each leg DC={2.4032/(324)*1e3:.6f} mA")
print(f"Arm differential swing for ADC 2 Vpp full scale={2/a:.6f} Vpp")
rth = parallel(200, 124)
print(f"ADC per-leg Thevenin={rth:.6f} ohm; external Cdiff alone fc={1/(2*math.pi*(2*rth)*1.5e-12)/1e6:.6f} MHz")
print(f"Including ADC 6 pF/pin plus 3 pF/pin equivalent Cdiff: fc={1/(2*math.pi*rth*9e-12)/1e6:.6f} MHz")
tau, fc = rc(10000, 100e-9)
print(f"ADC clock coupling with internal 10 k: tau={tau*1e3:.3f} ms, fc={fc:.3f} Hz; 1.8 V CMOS around 0.9 V -> 0..1.8 V")
tau, fc = rc(1000, 1e-6)
print(f"Window threshold filter tau={tau*1e3:.3f} ms, fc={fc:.3f} Hz")
for r_, c_, name in ((6000, 100e-9, "input DAC divider"), (100, 100e-9, "input buffer output"), (1000, 100e-9, "THS Vocm"), (22, 1e-6, "VMID output")):
    tau, fc = rc(r_, c_)
    print(f"{name}: tau={tau*1e6:.3f} us, fc={fc:.3f} Hz")
print(f"VMID divider={3.3*10000/(3740+10000):.6f} V")

print("\nC6 TX DRIVE, PICKOFFS, RAILS, LEDS")
print(f"TX divider={124/(174+124):.9f}")
for rsource in (27.6, 26.4):
    rpin = parallel(174+rsource, 124, 60000)
    step = (5/4096) * rpin / 909
    print(f"TX trim with joined-source {rsource:.1f} ohm: Rpin={rpin:.6f} ohm, 0..5 V DAC step at pin={step*1e6:.6f} uV, differential={2*step*1e6:.6f} uV")
    print(f"  46 uV/step needs series R={909*step*1e6/46:.1f} ohm; full-scale trim contribution={5*rpin/909:.6f} V")
print(f"Detector pickoff voltage ratio={51/1051:.9f} ({db(51/1051):.6f} dB); nominal main-line loading={db(1+50/(2*1051)):.6f} dB")
for name, top, bot in (("5V5", 59000, 10000), ("3V8", 37400, 10000), ("VMID", 3740, 10000), ("CLK_SEL", 4700, 10000), ("TEL12", 51000, 10000), ("TEL5", 20000, 10000), ("TEL3V3", 10000, 10000), ("TEL8", 30000, 10000)):
    print(f"{name} divider ratio={bot/(top+bot):.9f}")
print(f"Buck targets: {0.8*(59000+10000)/10000:.6f} V and {0.8*(37400+10000)/10000:.6f} V")
print(f"N2V5 target={-1.22*(105000+100000)/100000:.6f} V")
print(f"TPS7A94 4.98/5.10/2.475 set voltages={150e-6*33200:.6f}/{150e-6*34000:.6f}/{150e-6*16500:.6f} V")
print(f"TPS7A94 4.98 soft start={4.98*4.7e-6/(150e-6+2.1e-3)*1e3:.6f} ms; NR/SS fc={1/(2*math.pi*33200*4.7e-6):.6f} Hz")
v = (8 - 3480 * 115e-6) / 4.48
print(f"PA Iadj including 115 uA load={v:.6f} V; divider supply current={(8-v)/3480*1e3:.6f} mA")
print(f"PA Iadj without pin load={8/4.48:.6f} V")
print(f"LED nominal current={(3.3-2.0)/1000*1e3:.6f} mA; at 3.23..3.37 V={((3.23-2)/1000*1e3):.3f}..{((3.37-2)/1000*1e3):.3f} mA before switch drop")
print(f"Clock edge typical divider={3.3*68.1/(68.1+124+20):.6f} V; worst cited corner={3.465*68.1/(68.1+124+10):.6f} V")
print(f"Loop-filter component time constants: 820*6.8n={820*6.8e-9*1e6:.6f} us; 2000*160p={2000*160e-12*1e6:.6f} us")

print("\nUNCONNECTED PIN SCAN (part JSON types; analog pins need manual classification)")
defs = {}
for f in (ROOT / "gen/parts").glob("*.json"):
    d = json.loads(f.read_text())
    defs[d["value"]] = d
for ref, part in P.items():
    d = defs.get(part["type"])
    if not d:
        continue
    bynum = {str(p["num"]): p for p in d["pins"]}
    for num, net in part["pins"].items():
        if net is not None:
            continue
        pd = bynum.get(num)
        if pd and pd["kind"] in ("in", "io"):
            print(f"{ref} pin {num} {pd['name']} kind={pd['kind']} net=None")

print("\nDIODE CONNECTIONS")
for ref, part in P.items():
    if ref.startswith("D") and part["type"] in ("BAV99", "SS34", "B5819W", "SMF20A", "yellow-green"):
        print(ref, part["type"], part["pins"])
