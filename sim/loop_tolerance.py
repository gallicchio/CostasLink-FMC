#!/usr/bin/env python3
"""loop_tolerance.py: each synthesizer's loop (MAX2871, rev A's filter: gen/blocks2.py synth) at every corner of its
parts' tolerances, at VCO gains of 40 to 130 MHz/V (the filter was computed at 60). The MAX2871's electrical table
gives only "VCO Sensitivity 100 MHz/V typical" and no range (max2871.txt L152); 40 to 80 is rev A's reading of the
sheet's typical curves across the band (CostasLink-PYNQ-Z2 sim/budget.py), and rev A's loop check ran 40 to 130.
Design review round 1 (Grok 4.7 F9, GPT-6.3 Astra L1, 2026-12-16) asked for 100: so 100 and 130 are swept too.

    python3 sim/loop_tolerance.py

Prints, for each set of tolerances, the crossover, the phase margin, the closed loop's peaking and the filter's
attenuation at the 25 MHz reference against the nominal. The loop's equations are rev A's
(design_review/Claude_Prompt31/pll.py in CostasLink-PYNQ-Z2): Icp 2.56 mA (RSET 5.1 k, CP code 7), N 232.
Written 2026-12-16 (Prompt 95) when the 6.8 nF at 2 % and the 160 pF at 1 % ran short at JLCPCB: DESIGN_NOTES 19.10."""
import itertools, math, cmath
ICP, N = 2.5569e-3, 232
NOM = dict(C1=390e-12, C2=6.8e-9, C3=160e-12, R2=820.0, R3=2000.0)

def H(f, p, kv):
    s = 2j * math.pi * f
    z = 1 / (s * p["C1"] + 1 / (p["R2"] + 1 / (s * p["C2"])) + 1 / (p["R3"] + 1 / (s * p["C3"])))
    return ICP / (2 * math.pi) * z / (1 + s * p["R3"] * p["C3"]) * kv * 2 * math.pi / (s * N)

def margin(p, kv):
    lo, hi = 1e3, 1e7
    for _ in range(80):
        mid = math.sqrt(lo * hi); lo, hi = (mid, hi) if abs(H(mid, p, kv)) > 1 else (lo, mid)
    return lo, 180 + math.degrees(cmath.phase(H(lo, p, kv)))

def peak(p, kv):
    best = 0
    for i in range(400):
        f = 1e3 * 10 ** (i / 100)
        g = H(f, p, kv); best = max(best, abs(g / (1 + g)))
    return 20 * math.log10(best)

def spur(p):
    """the filter's own attenuation from CP to TUNE at 25 MHz, relative to the nominal"""
    s = 2j * math.pi * 25e6
    z = 1 / (s * p["C1"] + 1 / (p["R2"] + 1 / (s * p["C2"])) + 1 / (p["R3"] + 1 / (s * p["C3"])))
    return 20 * math.log10(abs(z / (1 + s * p["R3"] * p["C3"])))

CASES = {
    "as first chosen: C2 2 %, C3 1 %": dict(C1=.01, C2=.02, C3=.01, R2=.01, R3=.01),
    "as ordered since 2026-12-16: C2 and C3 at 5 %": dict(C1=.01, C2=.05, C3=.05, R2=.01, R3=.01),
    "every C at 5 %": dict(C1=.05, C2=.05, C3=.05, R2=.01, R3=.01),
}
s0 = spur(NOM)
for name, tol in CASES.items():
    print("==", name)
    for kv in (40e6, 60e6, 80e6, 100e6, 130e6):
        rows = []
        for signs in itertools.product((-1, 1), repeat=5):
            p = {k: NOM[k] * (1 + sg * tol[k]) for k, sg in zip(NOM, signs)}
            fc, pm = margin(p, kv)
            rows.append((fc, pm, peak(p, kv), spur(p) - s0))
        fcs, pms, pks, sps = zip(*rows)
        fc0, pm0 = margin(NOM, kv)
        print("  Kvco %2d MHz/V: nominal %5.1f kHz %4.1f deg | corners: %5.1f-%5.1f kHz, PM %4.1f-%4.1f deg, "
              "peaking %.2f-%.2f dB, 25 MHz spur %+.2f/%+.2f dB" % (kv / 1e6, fc0 / 1e3, pm0, min(fcs) / 1e3,
              max(fcs) / 1e3, min(pms), max(pms), min(pks), max(pks), min(sps), max(sps)))
