#!/usr/bin/env python3
"""Check 1: the receiver's noise figure, from the RX antenna jack to the baseband amplifier's output.

    ~/.local/micromamba/envs/em/bin/python sim/circuit/rx_noise.py        writes rx_noise.json; about 1 min

The Friis sum with available gains: the chain as laid is cut at each active part's pins (rfchain.py), so the copper's
loss, the blocks, the bias tee, the self-test tap and every mismatch are in the gains. A passive piece at 290 K has the
noise factor 1 / its available gain. Noise figures: the makers' tables, typical at 25 C, and a worst case (below).
A signal's I amplitude squared over the noise power in the I arm is P / (k T0 F B), P the carrier's power at the jack,
B the arm's one-sided noise bandwidth (derived in NOTES.md): "a 200 MHz arm" in the link budget means this B.
"""
import json
import math
import os

import numpy as np

import rfchain as R

HERE = os.path.dirname(os.path.abspath(__file__))
KT = 1.380649e-23 * 290.0
db = lambda x: 10 * math.log10(x)                                       # noqa: E731
un = lambda x: 10 ** (x / 10.0)                                         # noqa: E731

# PMA3-83LN+ noise figure, dB, 25 C (datasheets/txt/pma3_83ln_data_VIEW.txt, the 6 V and 5 V tables; the same to
# 0.02 dB, so the 5.4 V here is between them). Worst: the sheet's one limit, 1.9 dB at 5 GHz (Min/Max table, 5 V).
LN_F = [5.0, 5.2, 5.4, 5.6, 5.8, 6.0]
LN_NF = [1.40, 1.435, 1.445, 1.47, 1.455, 1.485]
LN_NF_MAX = 1.9
# ADL5380 at 25 C with ADJ open, as here: figure 37 (noise figure) and figure 33 (gain), read by eye to 0.2 dB; the
# table gives 15.5 and 5.8 dB at 5.8 GHz. Worst: the 85 C curves.
DEM = {5.25e9: dict(nf=14.1, gain=5.6, nf_hot=15.2, gain_hot=5.1), 5.75e9: dict(nf=15.5, gain=5.7, nf_hot=16.5, gain_hot=5.2),
       5.8e9: dict(nf=15.5, gain=5.8, nf_hot=16.5, gain_hot=5.2)}
DEM_IN_LOSS_MAX = 0.8                 # the balun's, already in the chain (devices.balun_y: its maker's maximum)
# THS4541 (ths4541-q1.txt lines 278, 279), typical; R in ohms from gen/blocks2.py
EN, IN_, RF, RG = 2.2e-9, 1.9e-12, 402.0, 25.0 + 22.0 + 200.0
A_PIN = RF / 222.0                    # from the demodulator's pins to the amplifier's output, both differential


def amp_noise():
    """the amplifier's own output noise density squared, V2/Hz, differential: its voltage, its two currents, the two
    feedback and the two 222 ohm input resistors (the chip's 25 ohm is in its own noise figure)"""
    ng = 1 + RF / RG
    fourkt = 4 * KT
    return (EN * ng) ** 2 + 2 * (IN_ * RF) ** 2 + 2 * fourkt * RF + 2 * fourkt * 222.0 * (RF / RG) ** 2


def cascade(f, atten, worst=False, parts=None):
    """noise factor at the jack, and each contribution to it"""
    ln = LN_NF_MAX if worst else float(np.interp(f / 1e9, LN_F, LN_NF))
    dem = DEM[f]
    nf_d, g_d = (dem["nf_hot"], dem["gain_hot"]) if worst else (dem["nf"], dem["gain"])
    g = parts
    rows, F = [], 0.0

    def add(name, dF):
        nonlocal F
        F += dF
        rows.append((name, dF))
    add("the source's own noise", 1.0)
    G = g["U810 in"]
    add("jack, bias tee, block, tap, copper", 1 / G - 1)
    add("first amplifier", (un(ln) - 1) / G)
    for name, frm, to in (("copper to the attenuator", "U810 out", "U820 in"), ("the attenuator", "U820 in", "U820 out"),
                          ("copper to the second amplifier", "U820 out", "U830 in")):
        add(name, (g[frm] / g[to] - 1) / g[frm])
    add("second amplifier", (un(ln) - 1) / g["U830 in"])
    add("copper, 3 dB pad and balun", (g["U830 out"] / g["U850 in"] - 1) / g["U830 out"])
    add("demodulator", (un(nf_d) - 1) / g["U850 in"])
    # the amplifier: its output noise back through 1.81 and the demodulator's gain to kT0 at the demodulator's input.
    # The I arm's noise for a noise factor F at the input is 100 ohm x kT0 F x Av2 (see NOTES.md), V2/Hz
    av = 10 ** (g_d / 20)
    add("baseband amplifier", amp_noise() / (100 * KT * (av * A_PIN) ** 2) / g["U850 in"])
    return F, rows


def rx_noload(atten):
    keep = R.K.adl5380_load
    R.K.adl5380_load = lambda *a: None
    try:
        return R.rx(atten)
    finally:
        R.K.adl5380_load = keep


def out_gain(two_port_y, f, gs_gain, zs, z0=50.0):
    """available gain at a two-port's output from the available gain and impedance at its input"""
    Y = two_port_y(f)
    ys = 1 / zs
    yout = Y[1, 1] - Y[0, 1] * Y[1, 0] / (Y[0, 0] + ys)
    ga = abs(Y[1, 0] / (Y[0, 0] + ys)) ** 2 * ys.real / yout.real
    return gs_gain * ga


def all_gains(f, attens, cache={}):
    """{atten: {cut: available gain}}: circuits built once a part and a setting"""
    out = {}
    for A in attens:
        g = {}
        for name, a, b in R.RX_BLOCKS:
            key = (name, None if name in ("U810", "U820") else A)
            if key not in cache:
                cache[key] = R.rx(A, upto=name)
            c, pad = cache[key]
            ga, zs = R.available(c, f, pad[a])
            g[name + " in"] = ga
            Yf = R.K.LN if name != "U820" else (lambda x, A=A: R.D.pe43711_y(x, A))
            g[name + " out"] = out_gain(Yf, f, ga, zs)
        if ("dem", A) not in cache:
            cache[("dem", A)] = rx_noload(A)
        c, pad = cache[("dem", A)]
        g["U850 in"] = R.available(c, f, pad["U850.22"], pad["U850.21"])[0]
        out[A] = g
    return out


def arm_bandwidth():
    """the I arm's noise bandwidth and -3 dB point for the documents' two poles and for the parts' own curves"""
    f = np.linspace(0, 6e9, 600001)
    df = f[1]
    one = lambda fc: 1 / (1 + 1j * f / fc)                              # noqa: E731
    two = lambda fc, q=0.707: 1 / (1 - (f / fc) ** 2 + 1j * f / fc / q)   # noqa: E731
    rc = 1 / (1 + 1j * f * 2 * math.pi * 22 * 7e-12)                    # 22 ohm into the comparators' 5 to 8 pF a leg
    out = {}
    for name, h in (("the documents' poles, 390 and 320 MHz", one(390e6) * one(320e6)),
                    ("ADL5380 390 MHz, THS4541 340 MHz (2 V p-p, two-pole)", one(390e6) * two(340e6) * rc),
                    ("ADL5380 390 MHz, THS4541 500 MHz (small signal, two-pole)", one(390e6) * two(500e6) * rc)):
        p = abs(h) ** 2
        out[name] = dict(noise_MHz=float(np.sum(p) * df / 1e6), db3_MHz=float(f[np.argmax(p < 0.5)] / 1e6))
    return out


def main():
    attens = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 31.75]
    bw = arm_bandwidth()
    res = dict(bandwidth=bw, attenuation=attens, amp_noise_nV=1e9 * math.sqrt(amp_noise()), f={})
    for k, v in bw.items():
        print("%-60s noise %.0f MHz, -3 dB %.0f MHz" % (k, v["noise_MHz"], v["db3_MHz"]))
    print("the baseband amplifier's own output noise: %.1f nV/rtHz" % res["amp_noise_nV"])
    for f in (5.25e9, 5.75e9, 5.8e9):
        gs = all_gains(f, attens)
        typ = [db(cascade(f, A, parts=gs[A])[0]) for A in attens]
        wst = [db(cascade(f, A, worst=True, parts=gs[A])[0]) for A in attens]
        cross = float(np.interp(3.0, typ, attens)) if typ[0] < 3 else None
        F0, rows = cascade(f, 0, parts=gs[0])
        print("\n%.2f GHz: noise figure %.2f dB typical, %.2f worst, at 0 dB; %s" % (
            f / 1e9, typ[0], wst[0], "3 dB reached at %.1f dB of attenuation" % cross if cross else "over 3 dB at every setting"))
        cum = 0
        for n, d in rows:
            cum += d
            print("   %-38s +%.4f   so far %.2f dB" % (n, d, db(cum)))
        print("   available gains, dB:", {k: round(db(v), 2) for k, v in gs[0].items()})
        print("   A  :", attens)
        print("   NF :", [round(x, 2) for x in typ])
        res["f"]["%.2f" % (f / 1e9)] = dict(nf=typ, nf_worst=wst, cross_3dB=cross, rows=[(n, d) for n, d in rows],
                                            gains_dB={k: db(v) for k, v in gs[0].items()}, gains_dB_20={k: db(v) for k, v in gs[20].items()})
    json.dump(res, open(os.path.join(HERE, "rx_noise.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
