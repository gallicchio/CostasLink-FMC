#!/usr/bin/env python3
"""Check 4: the transmitter's five levels an axis (four LVDS pairs through 68 ohm arrays), and how far the grid's
corner is squeezed on its way to the antenna jack.

    ~/.local/micromamba/envs/em/bin/python sim/circuit/tx_levels.py       writes tx_levels.json; about 30 s

The FPGA's legs come from its maker's IBIS tables (sim/ibis.py; the files ship with Vivado and are not in this
repository), each made a voltage behind a resistance at its working point. Resistors: uniform over 1 %. How far four pairs of one bank differ in
drive is in no data sheet: 0 and 2 % (one sd) are both run, the second a guess.
"""
import itertools
import json
import math
import os
import sys

import numpy as np

import rfchain as R
import rx_levels as L

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(R.ROOT, "sim"))
import ibis                                                             # noqa: E402
import tx_drive as T                                                    # noqa: E402

RS, R1, R2, RT = 68.0, 174.0, 124.0, 909.0
VT = 0.5                                                                # V at the trims that leaves the pins alone
M = 40000
rng = np.random.default_rng(20261228)
# PMA3-83MP+ at 8 V, 25 C (pma3_83mp data view): output at 1 dB of compression, and OIP3, dBm
FP, PP1, PIP3 = [5.0, 5.2, 5.4, 5.6, 5.8, 6.0], [24.42, 24.96, 25.72, 25.86, 26.19, 26.16], [33.87, 33.06, 33.40, 34.22, 35.13, 36.28]
MOD_1V, MOD_P1 = -1.36, 4.9                 # ADL5375-05 at 5.8 GHz: dBm for 1 V p-p on I and on Q; output at 1 dB of compression


def thevenin(m, col):
    """(volts, ohms) of a leg driving high and of one driving low, about the working point"""
    out = []
    for high in (True, False):
        v0 = T.node(m, 2, col, R1 + R2)[0]
        i1, i2 = T.leg(m, v0 - 0.05, high, col), T.leg(m, v0 + 0.05, high, col)
        rt = 0.1 / (i1 - i2) - T.RS
        out.append((v0 - 0.05 + i1 * (rt + T.RS), rt))
    return out


def axis(th, spread, tol, trims=(VT, VT)):
    """the five differential levels at the modulator's pins, volts, (5, M), and both pins' (2, 5, M)"""
    u = lambda *s: 1 + rng.uniform(-tol, tol, s) if tol else np.ones(s)   # noqa: E731
    (vh, rh), (vl, rl) = th
    k = 1 + rng.normal(0, spread, (4, M))                               # a pair's own swing, about its middle
    mid, half = (vh + vl) / 2, (vh - vl) / 2
    rs = RS * u(2, 4, M)
    r1, r2, rt = R1 * u(2, M), R2 * u(2, M), RT * u(2, M)
    pins = np.zeros((2, 5, M))
    for lev in range(5):
        for leg in (0, 1):
            hi = (np.arange(4) < lev) == (leg == 0)
            e = mid + np.where(hi, 1, -1)[:, None] * half * k
            y = 1 / (rs[leg] + np.where(hi, rh, rl)[:, None])
            isc, ys = (e * y).sum(0), y.sum(0)                          # the joined node
            voc, zo = isc / ys, 1 / ys + r1[leg]
            pins[leg, lev] = (voc / zo + trims[leg] / rt[leg]) / (1 / zo + 1 / r2[leg] + 1 / rt[leg])
    return pins[0] - pins[1], pins


def grid_error(I, Q, n):
    """an n x n grid (the middle n levels an axis) against the nearest perfect one (one size, one offset, the I arm and
    the Q arm alike): (worst point as a fraction of the step, rms as a fraction of the rms point), arrays (M)"""
    s = slice(2 - n // 2, 3 + n // 2)
    k = np.arange(-(n // 2), n // 2 + 1)
    i, q = I[s] - I[s].mean(0), Q[s] - Q[s].mean(0)
    step = (k @ i + k @ q) / (2 * (k @ k))
    ei, eq = i - k[:, None] * step, q - k[:, None] * step
    e2 = ei[:, None, :] ** 2 + eq[None, :, :] ** 2
    ref = 2 * np.mean(k ** 2)
    return np.sqrt(e2.max((0, 1))) / step, np.sqrt(e2.mean((0, 1)) / ref) / step, step


def main():
    res = dict(levels={}, corner={})
    for title, path, name in T.MODELS:
        m = ibis.model(path, name)
        for col in (1, 2, 3):
            th = thevenin(m, col)
            d, pins = axis(th, 0, 0)
            d0 = d[:, 0]
            step = (d0[4] - d0[0]) / 4
            row = dict(step_mV=1e3 * step, levels_mV=(1e3 * d0).tolist(), leg_high=th[0], leg_low=th[1], pin_min=float(pins.min()), pin_max=float(pins.max()))
            # how far one trim goes up to put the idle one step out on +I
            up = (axis(th, 0, 0, (VT + 0.1, VT - 0.1))[0][2, 0] - d0[2]) / 0.2
            row["trim_V_up"] = float(step / up)                             # on one trim alone, above its 0.5 V
            res["levels"]["%s %s" % (name, T.CORNER[col])] = row
            print("%-13s %-8s one step %.1f mV; levels %s mV; pins %.3f to %.3f V; one trim up by %.2f V moves the idle one step" % (
                name, T.CORNER[col], 1e3 * step, np.round(1e3 * d0, 1), row["pin_min"], row["pin_max"], row["trim_V_up"]))
        th = thevenin(m, 1)
        for spread in (0.0, 0.02):
            I, _ = axis(th, spread, 0.01)
            Q, _ = axis(th, spread, 0.01)
            I0 = axis(th, 0, 0)[0][:, :1]
            st0 = (I0[4] - I0[0]) / 4
            dev = (I - I0) / st0
            k = np.arange(-2, 3)[:, None]
            nl = (I - I.mean(0)) / ((k * (I - I.mean(0))).sum(0) / 10) - k
            for n in (3, 5):
                w, e, _ = grid_error(I, Q, n)
                res["levels"]["%s spread %g n %d" % (name, spread, n)] = dict(
                    worst_point_steps=[float(np.percentile(w, p)) for p in (50, 99)], evm=[float(np.percentile(e, p)) for p in (50, 99)])
                print("   %s pairs' spread %.0f %%, %d x %d: worst point off by %.3f step (median), %.3f (99 %%) = %.1f %% of the extent; error vector %.1f %% (median), %.1f %% (99 %%)" % (
                    name, 100 * spread, n, n, *np.percentile(w, (50, 99)), 100 * np.percentile(w, 99) / (n - 1), *(100 * np.percentile(e, (50, 99)))))
            res["levels"]["%s spread %g dev" % (name, spread)] = dict(p=[0.5, 50, 99.5], steps=np.percentile(dev, (0.5, 50, 99.5), axis=1).tolist(),
                                                                       from_line=np.percentile(nl, (0.5, 50, 99.5), axis=1).tolist())
            print("      each level against its design value, steps (99 %% of boards): %s; against its own axis' straight line: %s" % (
                np.round(np.percentile(abs(dev), 99, axis=1), 3), np.round(np.percentile(abs(nl), 99, axis=1), 3)))

    print("\nThe corner on its way out, +20 dBm at the jack at the peak")
    for f in (5.0e9, 5.25e9, 5.5e9, 5.75e9, 5.8e9, 6.0e9):
        g = R.tx_powers(f)
        for name in ("HP_LVDS", "LVDS_25_HR_O"):
            step = res["levels"][name + " typical"]["step_mV"] * 1e-3
            for n, r in ((3, math.sqrt(5)), (5, math.sqrt(13))):
                pm = MOD_1V + 20 * math.log10(r * step / 0.5)
                dsa = pm + g["jack"] - 20.0                             # attenuation over the attenuator's least
                lv = dict(modulator=pm, attenuation=dsa, U760=pm + g["U760 out"] - dsa, PA=pm + g["U770 out"] - dsa)

                def out(back, p):
                    """dB of gain lost by a point `back` dB under the corner, all three stages"""
                    return sum(x - back - L.rapp(x - back, p1, p) for x, p1 in ((pm, MOD_P1), (lv["U760"], L.p1db(f)), (lv["PA"], float(np.interp(f / 1e9, FP, PP1)))))
                idle = 20 * math.log10(r)
                sq = [out(0, p) - out(idle, p) for p in (3.0, 2.0)]
                ip3 = -20 * math.log10(1 - 10 ** ((lv["PA"] - float(np.interp(f / 1e9, FP, PIP3))) / 10))
                res["corner"]["%.2f %s %d" % (f / 1e9, name, n)] = dict(lv, pa_p1db=float(np.interp(f / 1e9, FP, PP1)), squeeze_dB=sq, squeeze_ip3_dB=ip3, idle_dBm=20 - idle)
                if name == "HP_LVDS" or n == 5:
                    print("%.2f GHz %-12s %d x %d: modulator %.1f dBm, attenuator %.1f dB, driver %.1f dBm, PA %.1f dBm (1 dB point %.1f), idle at the jack %.1f dBm; corner squeezed %.2f to %.2f dB (third order: %.2f) = %.2f step" % (
                        f / 1e9, name, n, n, pm, dsa, lv["U760"], lv["PA"], np.interp(f / 1e9, FP, PP1), 20 - idle, *sq, ip3, r * (1 - 10 ** (-max(max(sq), ip3) / 20))))
    json.dump(res, open(os.path.join(HERE, "tx_levels.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
