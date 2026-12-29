#!/usr/bin/env python3
"""Check 2: the receiver's levels, stage by stage, and which stage gives way first.

    ~/.local/micromamba/envs/em/bin/python sim/circuit/rx_levels.py       writes rx_levels.json; about 2 min

Powers in and out of each part are those delivered in the chain as laid (rfchain.rx_powers). Each amplifier compresses
by Rapp's curve through its data sheet's 1 dB point; p = 2 puts its last output 2.2 dB over that point, p = 3 1.0 dB
(no sheet gives the saturated power: a guess, both ends are used). At baseband a level is given in volts between the two
legs and, for one axis of dB, as the power that voltage would leave in 50 ohm.
"""
import json
import math
import os

import numpy as np

import rfchain as R

HERE = os.path.dirname(os.path.abspath(__file__))
# PMA3-83LN+ output at 1 dB of compression, dBm (pma3_83ln_data_VIEW.txt, 25 C): at 5 and at 6 V; 5.4 V here
F1 = [5.0, 5.2, 5.4, 5.6, 5.8, 6.0]
P1_5V, P1_6V = [18.80, 19.00, 18.69, 19.16, 19.66, 19.34], [20.51, 20.35, 19.99, 20.34, 20.76, 20.38]
# ADL5380, ADJ open, 25 C, figure 33 by eye (the table: 8.2 dBm and 5.8 dB at 5.8 GHz)
FD = [5.1, 5.25, 5.4, 5.5, 5.6, 5.75, 5.8, 6.0]
DP1, DG = [8.4, 8.9, 8.6, 7.9, 8.0, 8.6, 8.3, 9.1], [6.1, 5.6, 6.1, 6.3, 6.1, 5.7, 5.8, 4.8]
DEM_MAX, LNA_MAX, DSA_MAX = 15.0, 16.0, 23.0          # dBm: ADL5380 absolute; PMA3-83LN+ absolute, continuous; PE43711 operating, CW
A_PIN = 402.0 / 222.0
VCM = 2.40
LEG_MAX = 0.90                                       # V: the comparators' inputs work from 1.5 V to their 3.3 V


def p1db(f):
    a, b = np.interp(f / 1e9, F1, P1_5V), np.interp(f / 1e9, F1, P1_6V)
    return float(a + 0.4 * (b - a))


def rapp(pin_lin_out, p1, p):
    """dBm out for a linear output of pin_lin_out dBm"""
    x1 = (1.122018 ** (2 * p) - 1) ** (1 / (2 * p))              # the linear output, over saturation, at 1 dB
    vs = 10 ** ((p1 + 1) / 20) / x1
    v = 10 ** (pin_lin_out / 20)
    return 20 * math.log10(v / (1 + (v / vs) ** (2 * p)) ** (1 / (2 * p)))


def chain(pin, g, f, p=None):
    """levels, dBm, for pin at the jack; p None: linear"""
    lin = p is None
    P1 = p1db(f)
    o = {"jack": pin, "U810 in": pin + g["U810 in"]}
    o["U810 out"] = pin + g["U810 out"] if lin else rapp(pin + g["U810 out"], P1, p)
    o["U820 in"] = o["U810 out"] + g["U820 in"] - g["U810 out"]
    o["U820 out"] = o["U810 out"] + g["U820 out"] - g["U810 out"]
    o["U830 in"] = o["U810 out"] + g["U830 in"] - g["U810 out"]
    a = o["U810 out"] + g["U830 out"] - g["U810 out"]
    o["U830 out"] = a if lin else rapp(a, P1, p)
    o["U850 in"] = o["U830 out"] + g["U850 in"] - g["U830 out"]
    gd = float(np.interp(f / 1e9, FD, DG))
    v = math.sqrt(100 * 10 ** (o["U850 in"] / 10) * 1e-3) * 10 ** (gd / 20)     # peak volts between the pins
    o["demod V"], o["arm V"] = v, v * A_PIN
    return o


def vdbm(v):
    return 10 * math.log10(v * v / 100 / 1e-3)


def main():
    fs = [5.0e9, 5.25e9, 5.5e9, 5.75e9, 5.8e9, 6.0e9]
    As = [0, 5, 10, 15, 20, 25, 31.75]
    G = {f: {A: R.rx_powers(f, A) for A in (As if f in (5.25e9, 5.75e9, 5.8e9) else [0, 20])} for f in fs}
    res = {"gains_dB": {"%.2f" % (f / 1e9): {str(A): g for A, g in d.items()} for f, d in G.items()}}

    print("A. levels at 5.8 GHz, linear, dBm (V: peak, between the legs)")
    keys = ["jack", "U810 in", "U810 out", "U820 in", "U820 out", "U830 in", "U830 out", "U850 in", "demod V", "arm V"]
    f = 5.8e9
    cases = [("claim: -75 dBm, 0 dB", -75, 0), ("claim: -20 dBm, 0 dB", -20, 0), ("claim: -15 dBm, 15 dB", -15, 15), ("claim: +16 dBm, 20 dB", 16, 20)]
    res["cases"] = {}
    for n, p, A in cases:
        o = chain(p, G[f][A], f)
        c2, c3 = chain(p, G[f][A], f, 2.0), chain(p, G[f][A], f, 3.0)
        res["cases"][n] = dict(linear=o, rapp2=c2, rapp3=c3)
        print("  %-24s" % n, "  ".join("%s %.4g" % (k, o[k]) for k in keys))
        print("  %-24s demodulator's input with compression: %.1f (p=3) to %.1f dBm (p=2)" % ("", c3["U850 in"], c2["U850 in"]))

    print("\nB. the strongest thing at the demodulator, the jack at +16 dBm, against its absolute +15 dBm")
    res["at16"] = {}
    for f in fs:
        g = G[f][20]
        for err in (0.0, 0.25 + 0.06 * 20):
            g2 = {k: v + (err if k in ("U820 out", "U830 in", "U830 out", "U850 in") else 0) for k, v in g.items()}
            r = [chain(16, g2, f, p)["U850 in"] for p in (3.0, 2.0)]
            res["at16"]["%.2f err %.2f" % (f / 1e9, err)] = r
            print("   %.2f GHz, attenuator %.2f dB short of 20: %.1f to %.1f dBm" % (f / 1e9, err, *r))
    print("   U830 driven hard, whatever the attenuator: %s" % ", ".join("%.2f GHz %.1f to %.1f" % (
        f / 1e9, *(rapp(60, p1db(f), p) + G[f][0]["U850 in"] - G[f][0]["U830 out"] for p in (3.0, 2.0))) for f in fs))

    print("\nC. -20 dBm at 0 dB, across the band (demodulator dBm, linear and p = 2)")
    for f in fs:
        o, c = chain(-20, G[f][0], f), chain(-20, G[f][0], f, 2.0)
        print("   %.2f GHz: %.1f  %.1f dBm;  the arm's leg, were the demodulator linear, +-%.2f V" % (f / 1e9, o["U850 in"], c["U850 in"], o["arm V"] / 2))

    print("\nD. the jack level at which each part reaches its limit (a constant envelope: the peak), dBm")
    res["limits"] = {}
    for f in (5.25e9, 5.75e9, 5.8e9):
        for A in As:
            g = G[f][A]
            gd = float(np.interp(f / 1e9, FD, DG))
            arm_g = g["U850 in"] + gd + 20 * math.log10(A_PIN)       # jack dBm -> arm, as dBm in 50 ohm
            L = {"first amplifier 1 dB": p1db(f) - g["U810 out"], "second amplifier 1 dB": p1db(f) - g["U830 out"],
                 "demodulator 1 dB": float(np.interp(f / 1e9, FD, DP1)) - g["U850 in"],
                 "comparators' range (one axis 1.8 V)": vdbm(2 * LEG_MAX) - arm_g,
                 "comparators' 3.6 V rating": vdbm(2 * (3.6 - VCM)) - arm_g, "demodulator +15 dBm": 15 - g["U850 in"]}
            res["limits"]["%.2f/%g" % (f / 1e9, A)] = L
            first = min(("first amplifier 1 dB", "second amplifier 1 dB", "demodulator 1 dB"), key=lambda k: L[k])
            print("   %.2f GHz A=%5.2f: %s  | first to compress: %s" % (f / 1e9, A, "  ".join("%s %.1f" % (k, v) for k, v in L.items()), first))

    print("\nE. how much signal the windows need (the arm's step on one leg, at 0 dB of attenuation, 5.8 GHz)")
    res["weak"] = []
    f, g = 5.8e9, G[5.8e9][0]
    # peak of the grid over its idle: sqrt(5) for 3 x 3, sqrt(13) for 5 x 5; the idle is one step
    for peak in (-20, -26, -30, -40, -50, -52, -56, -57, -60, -65, -75):
        row = dict(peak_dBm=peak)
        for n, r in (("3x3", math.sqrt(5)), ("5x5", math.sqrt(13))):
            v = chain(peak - 20 * math.log10(r), g, f)["arm V"] / 2
            row[n + " step mV a leg"] = 1e3 * v
        res["weak"].append(row)
        print("   peak %4d dBm at the jack: step %6.1f mV (3 x 3), %6.1f mV (5 x 5); one DAC step 1.22, hysteresis 2, ADC's 8-bit step %.1f mV a leg" % (
            peak, row["3x3 step mV a leg"], row["5x5 step mV a leg"], 1e3 * 2.0 / 256 / (124 / 324.) / 2))
    v = chain(-75, g, f)["arm V"]
    print("   an idle of -75 dBm: %.2f mV between the legs, %.2f of the ADC's 8-bit steps" % (1e3 * v, v * 124 / 324. / (2.0 / 256)))
    # full step reached at
    for n, r, s in (("3x3", math.sqrt(5), 0.45), ("5x5", math.sqrt(13), 0.30)):
        o = chain(-60, g, f)["arm V"] / 2
        idle = -60 + 20 * math.log10(s / o)
        print("   %s: a full step of %.2f V a leg needs an idle of %.1f dBm, a peak of %.1f dBm at the jack; the demodulator then has %.1f dBm at the peak" % (
            n, s, idle, idle + 20 * math.log10(r), idle + 20 * math.log10(r) + g["U850 in"]))
        res["full_" + n] = dict(idle=idle, peak=idle + 20 * math.log10(r), dem_peak=idle + 20 * math.log10(r) + g["U850 in"])
    res["p1db_LN"] = {"%.2f" % (f / 1e9): p1db(f) for f in fs}
    json.dump(res, open(os.path.join(HERE, "rx_levels.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
