#!/usr/bin/env python3
"""Check 3: the baseband path, demodulator to comparators: gain, bandwidth, edge, noise, and where a window's edge
really lies against where it was set. Monte Carlo over the parts' tolerances.

    ~/.local/micromamba/envs/em/bin/python sim/circuit/baseband_mc.py     writes baseband_mc.json; about 10 s

Every tolerance: a data sheet's typical value is taken as one standard deviation, cut at its maximum; a resistor is
uniform over its 1 %, its drift uniform over +-100 ppm/C; 20 C of drift after the calibration. All windows of one axis share the amplifier, the mid-point and the converter, as on the board.
"""
import json
import math
import os

import numpy as np

import rx_noise as N

HERE = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(20261228)
M = 200000
DT = 20.0
EDGES = {"3x3": [0.5, 1.5], "5x5": [-0.5, 0.5, 1.5, 2.5]}               # I, in steps (the idle at 1); Q: these less 1
FULL = {"3x3": 0.45, "5x5": 0.30}                                       # V a leg a step, sim/lock/analog_loop.py lines 9 to 11
DIV = 124.0 / 324.0
VMID0, VREF_DAC, LSB = 2.402, 2.5, 5.0 / 4096


def g(typ, mx, shape=M):
    x = rng.normal(0, typ, shape)
    return np.clip(x, -mx, mx)


def u(a, shape=M):
    return rng.uniform(-a, a, shape)


def r(nom, n=1):
    """a resistor: (cold, after DT)"""
    a = nom * (1 + u(0.01))
    return a, a * (1 + u(100e-6) * DT)


def amp(hi, lo, vocm, rg1, rg2, rf1, rf2, vos, ios):
    """THS4541 with its four resistors: OUT+ - OUT-, for the two driving voltages (behind the chip's 25 ohm)"""
    b1, b2 = rg1 / (rg1 + rf1), rg2 / (rg2 + rf2)
    return 2 * (hi * (1 - b1) - lo * (1 - b2) + vocm * (b1 - b2) + vos + ios * 402 * 0.38) / (b1 + b2)


def build():
    """the axis' common parts at calibration and 20 C later: a list of two dicts"""
    src = [25 * (1 + u(0.15)), 25 * (1 + u(0.15))]                      # the chip's 25 ohm a leg: +-15 %, a guess
    R = {k: r(v) for k, v in dict(a1=22, a2=22, g1=200, g2=200, f1=402, f2=402, d1=3740, d2=10000, t1=200, t2=200, b1=124, b2=124).items()}
    s33 = u(0.015)                                                      # 3V3_A: TPS7A20 +-1.5 % at most (its table 5.5)
    vc = rng.uniform(3.2, 3.8, M)                                       # the demodulator's common mode: its two tables disagree
    vdo = g(10e-3, 30e-3)                                               # its offset, +-10 mV typical at 900 MHz
    vos, dvos = g(100e-6, 450e-6), g(0.5e-6, 2.4e-6)
    ios, dios = g(150e-9, 500e-9), g(0.3e-9, 1.3e-9)
    cmo, dcmo = g(2e-3, 5e-3), g(4e-6, 20e-6)
    cmg = np.clip(rng.normal(0.982, 0.004, M), 0.975, 0.995)
    adco, dadco = g(0.001, 0.007) * 2.0, g(2e-6, 4e-6) * 2.0            # AD9251: % of 2 V; drift 2 ppm/C
    adcg = 1 + np.clip(rng.normal(-0.015, 0.01, M), -0.04, 0.02)        # gain error -1.5 % typical, the reference +-1.2 %
    out = []
    for k in (0, 1):
        dt = DT * k
        x = {n: v[k] for n, v in R.items()}
        vmid = 3.3 * (1 + s33 + k * u(20e-6) * DT) * x["d2"] / (x["d1"] + x["d2"])     # 20 ppm/C: a guess, no figure in the sheet
        vocm_in = vmid - 0.35e-6 * 1000                                 # the pin's bias through 1 kohm
        vcm = 2.5 + (vocm_in - 2.5) * cmg + cmo + dcmo * dt
        rg1, rg2 = src[0] + x["a1"] + x["g1"], src[1] + x["a2"] + x["g2"]
        args = (vcm, rg1, rg2, x["f1"], x["f2"], vos + dvos * dt, ios + dios * dt)
        vd = vdo * (1 + k * u(0.2))                                     # its drift: a fifth of itself, a guess
        d0 = amp(vc + vd / 2, vc - vd / 2, *args)
        gain = amp(vc + 0.5, vc - 0.5, *args) - amp(vc, vc, *args)
        # the converter: each leg's own divider, so the arm's common mode leaks in through their mismatch
        q1, q2 = x["b1"] / (x["t1"] + x["b1"]), x["b2"] / (x["t2"] + x["b2"])
        out.append(dict(vcm=vcm, d0=d0, gain=gain, adc=lambda d, vcm=vcm, q1=q1, q2=q2, o=adco + dadco * dt:
                        (((vcm + d / 2) * q1 - (vcm - d / 2) * q2) * adcg + o) / DIV))
    return out


def comparators(n):
    """per comparator: input-referred offset, volts, at calibration and 20 C later; the threshold's own errors"""
    vos = g(0.5e-3, 5e-3, (n, M))
    ib = g(2e-6, 10e-6, (n, M))                                         # into the threshold's 1 kohm
    doff, dgain, dinl = g(0.75e-3, 1.5e-3, (n, M)), g(0.0005, 0.0014, (n, M)), g(0.5, 1.0, (n, M)) * LSB
    ref = u(0.002)                                                      # the converter's reference: 2.495 to 2.505 V
    a = dict(vos=vos, ib=ib, off=doff, gain=dgain + ref, inl=dinl)
    b = dict(vos=vos + u(0.2e-3, (n, M)),                               # figure 6-3 by eye: 0.2 mV over 20 C
             ib=ib * (1 + u(0.1, (n, M))),                              # a tenth of itself: a guess
             off=doff + g(1e-6, 2e-6, (n, M)) * DT, gain=dgain + ref + g(5e-6, 8e-6) * DT + g(2e-6, 4e-6, (n, M)) * DT, inl=dinl)
    return a, b


def actual_threshold(code_v, c):
    """the leg's voltage at which the comparator trips, for a wanted DAC voltage"""
    v = np.round(code_v / LSB) * LSB
    return v * (1 + c["gain"]) + c["off"] + c["inl"] - c["ib"] * 1000 + c["vos"]


def run(axis, edges, S, st):
    """window-edge errors in volts on a leg, {method: array (edges, M)}; axis I: the idle is at 1 step, Q: at 0"""
    A, B = st
    ed = np.array(edges, float)[:, None]
    n = len(edges)
    # the wanted level's sign picks the leg: the two upper windows sit on the + leg, the two lower on the - leg
    order = np.arange(n) >= n / 2
    s = np.where(order, 1.0, -1.0)[:, None]
    ca, cb = comparators(n)
    res = {}

    def edge_at(cmd, c, a, scale):
        """where the window's edge is, in steps, when the arm's step (between the legs) is scale"""
        th = actual_threshold(cmd, c)
        d = s * 2 * (th - a["vcm"])                                     # the differential voltage at which it trips
        return (d - a["d0"]) / scale
    # the level loop holds the idle's length at S (a leg) as the converter reads it, its offset subtracted
    slope = (A["adc"](1.0) - A["adc"](0.0))                             # converter's reading per volt between the legs
    zero = A["adc"](A["d0"])                                            # what it reads with the carrier off
    true2 = 2 * S / slope                                               # the arm's real step, between the legs
    nominal = VMID0 + s * ed * S
    res["none"] = (edge_at(nominal, ca, A, true2) - ed)
    res["adc"] = (edge_at(nominal + s * zero / 2, ca, A, true2) - ed)
    # the sweep: each comparator's own trip found with the carrier off and at a known signal of a full step.
    # Found to one DAC step (uniform) and 0.3 mV of noise averaged; then set by the straight line between
    q = lambda: rng.uniform(-0.5, 0.5, (n, M)) * LSB + rng.normal(0, 0.1e-3, (n, M))      # noqa: E731
    trip = lambda dsig, c, a: (a["vcm"] + s * (a["d0"] + dsig) / 2 - c["off"] - c["inl"] + c["ib"] * 1000 - c["vos"]) / (1 + c["gain"])   # noqa: E731
    t0, t1 = trip(0.0, ca, A) + q(), trip(true2, ca, A) + q()
    cmd = t0 + (t1 - t0) * ed
    res["sweep"] = edge_at(cmd, ca, A, true2) - ed
    slope_b = B["adc"](1.0) - B["adc"](0.0)
    res["sweep+20C"] = edge_at(cmd, cb, B, 2 * S / slope_b) - ed
    return {k: v * S for k, v in res.items()}                           # volts on a leg


def stats(v):
    a = np.abs(v)
    return dict(sigma_mV=1e3 * float(np.max(np.std(v, axis=1))), p99_mV=1e3 * float(np.max(np.percentile(a, 99, axis=1))),
                max_mV=1e3 * float(np.max(a)), mean_mV=[1e3 * float(x) for x in np.mean(v, axis=1)], sd_mV=[1e3 * float(x) for x in np.std(v, axis=1)],
                p995=[[1e3 * float(x) for x in np.percentile(v, p, axis=1)] for p in (0.5, 99.5)])


def response():
    f = np.linspace(0, 20e9, 2 ** 17 + 1)
    out = {}
    fd, rc = 390e6, 1 / (2 * math.pi * 22 * 7e-12)
    for name, fa in (("THS4541 340 MHz (2 V p-p)", 340e6), ("THS4541 500 MHz (small signal)", 500e6)):
        for od in (0.9,):
            H = 1 / (1 + 1j * f / fd) / (1 - (f / fa) ** 2 + 1j * f / fa / 0.707) / (1 + 1j * f / rc)
            h = np.fft.irfft(H)
            t = np.arange(len(h)) / (2 * f[-1])
            s = np.cumsum(h)
            i1, i5, i9 = (np.argmax(s > x) for x in (0.1, 0.5, 0.9))
            out[name] = dict(edge_ns=1e9 * float(t[i9] - t[i1]), delay_ns=1e9 * float(t[i5]), db3_MHz=float(f[np.argmax(abs(H) < 0.7071)] / 1e6),
                             enbw_MHz=float(np.sum(abs(H) ** 2) * f[1] / 1e6), overshoot=float(s.max() - 1))
    return out


def contributions():
    """one standard deviation on a leg of each source of error, before calibration"""
    st = build()[0]
    ca, _ = comparators(1)
    return {"mid-point and common mode": 1e3 * float(np.std(st["vcm"] - VMID0)), "mean shift of the common mode": 1e3 * float(np.mean(st["vcm"] - VMID0)),
            "arm's differential offset, half": 1e3 * float(np.std(st["d0"]) / 2),
            "comparator offset": 1e3 * float(np.std(ca["vos"])), "threshold pin's bias in 1 kohm": 1e3 * float(np.std(ca["ib"]) * 1e3),
            "threshold DAC at 2.4 V": 1e3 * float(np.std(actual_threshold(2.4, dict(ca, vos=0, ib=0)) - 2.4)),
            "converter's own offset, half, at the arm": 1e3 * float(np.std(st["adc"](0.0 * st["d0"])) / 2)}


def main():
    res = dict(response=response(), contributions_mV=contributions(), mc={}, noise={})
    for k, v in res["response"].items():
        print("%-34s -3 dB %.0f MHz, noise bandwidth %.0f MHz, 10-90 %% edge %.2f ns, overshoot %.1f %%" % (k, v["db3_MHz"], v["enbw_MHz"], v["edge_ns"], 100 * v["overshoot"]))
    st = build()
    print("gain, chip's pins behind 25 ohm to the arm: %.3f +- %.3f (sd); from the pins 402/222 = %.3f" % (st[0]["gain"].mean(), st[0]["gain"].std(), 402 / 222.))
    print("error sources on a leg, mV, one sd:", {k: round(v, 2) for k, v in res["contributions_mV"].items()})
    # levels: the step on a leg at full level and at a peak of -42 dBm (800 m) and of -50.3 dBm (2.1 km) at the jack
    lv = json.load(open(os.path.join(HERE, "rx_levels.json")))
    for grid, edges in EDGES.items():
        steps = {"full level": FULL[grid], "400 m (peak -36 dBm)": FULL[grid] * 10 ** ((-36 - lv["full_" + grid]["peak"]) / 20),
                 "800 m (peak -42 dBm)": FULL[grid] * 10 ** ((-42 - lv["full_" + grid]["peak"]) / 20),
                 "2.1 km (peak -50.3 dBm)": FULL[grid] * 10 ** ((-50.3 - lv["full_" + grid]["peak"]) / 20)}
        for lname, S in steps.items():
            for axis, e in (("I", edges), ("Q", [x - 1 for x in edges])):
                R = run(axis, e, S, st)
                key = "%s %s %s" % (grid, axis, lname)
                res["mc"][key] = dict(step_mV=1e3 * S, edges=e, **{m: stats(v) for m, v in R.items()})
                print("%-34s step %5.0f mV a leg" % (key, 1e3 * S), "  ".join("%s: sd %.1f mV, 99 %% %.1f mV = %.2f step" % (
                    m, res["mc"][key][m]["sigma_mV"], res["mc"][key][m]["p99_mV"], res["mc"][key][m]["p99_mV"] / S / 1e3) for m in R))
    nz = json.load(open(os.path.join(HERE, "rx_noise.json")))
    for f in ("5.25", "5.80"):
        d = N.DEM[float(f) * 1e9]
        for A, G in ((0, nz["f"][f]["gains_dB"]["U850 in"]), (20, nz["f"][f]["gains_dB_20"]["U850 in"])):
            F = nz["f"][f]["nf"][nz["attenuation"].index(A)]
            for B in (200e6, 276e6, 328e6):
                v = math.sqrt(100 * N.KT * 10 ** ((F + G + d["gain"]) / 10) * N.A_PIN ** 2 * B)
                res["noise"]["%s GHz, %g dB, %g MHz" % (f, A, B / 1e6)] = 1e3 * v / 2
                print("noise at a comparator, %s GHz, %2g dB of attenuation, %.0f MHz: %.2f mV rms on a leg" % (f, A, B / 1e6, 1e3 * v / 2))
    json.dump(res, open(os.path.join(HERE, "baseband_mc.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
