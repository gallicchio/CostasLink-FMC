#!/usr/bin/env python3
"""baseband.py - the board's two baseband paths as frequency responses, for every simulation that needs them (docs/readme_figures.py iq_setup,
sim/concept, sim/lock, sim/twtt, gateware/fastpath/settle_check.py).

    python3 sim/baseband.py            the checks against the makers' sheets, and what each path does to a step; writes baseband.json; seconds

  transmit(f)   an FPGA pin's 40 ohm, the carrier's 80 mm (assumed) and this board's 57 mm at 50 ohm a leg, 68.1 ohm, the joined node's 78 mm at 35 ohm,
                174 ohm, the modulator's pin, its 750 MHz (sim/tx_line.py's case C, with the modulator pin's copper)
  receive(f)    the demodulator's 390 MHz and its source, 47 ohm a leg; 97 mm at 50 ohm; the THS4541 with its 200 and 402 ohm; 22 ohm into the leg's
                copper and its three comparators
Both are 1 at f = 0. The lines' own delays are taken out: they are in hardware/checks/fastpath_lengths.json, and whoever uses these adds them.

Until 2026-12-28 every simulation had plain poles here: 750 MHz and 40 ohm into 3 pF; 390 and 320 MHz (850 MHz over the noise gain). Those cannot
overshoot, and 320 MHz is too narrow: the sheet's own figure at a gain of 2 is 500. The amplifier is now a loop: an integrator with a delay, fitted to the
crossover frequency and phase margin its sheet tabulates for three gains (table 2), and then asked for what it was not fitted to (check()).

Taken by hand, not from a sheet: a track 0.085 pF/mm (0.15 mm wide, 0.21 mm over ground), a pad 0.22 pF/mm2, a via 0.3 pF, the modulator's pin 2 pF (its
sheet gives none), 0.1 pF across an 0402 resistor (the THS4541's sheet takes 0.2)."""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import tx_line as TL                                                    # noqa: E402

PF_MM, PF_MM2, PF_VIA = 0.085, 0.22, 0.3
PIN = 2.0 + PF_MM * 12.0 + PF_MM2 * 1.3 + 2 * PF_VIA                    # pF. The longest of each kind: the modulator's pin 12 mm, 1.3 mm2, 2 vias;
SUMMING = 1.7 + PF_MM * 4.0 + PF_MM2 * 1.2                              # a summing node 4 mm, 1.2 mm2, and the amplifier's own 1.7 pF;
LEG = 3 * 1.0 + PF_MM * 12.8 + PF_MM2 * 0.8                             # a leg 12.8 mm, 0.8 mm2, 3 comparators at 1 pF
CF_FITTED, CF_STRAY = 0.5, 0.1                                          # pF across each 402 ohm: C860, C861, C870, C871; the resistor's own
# the THS4541's own gain and phase, read off its figures 66 and 67 by eye, about 1 dB and 3 degrees (DroneSAR, sim/if_stability.py): the gain levels off
# at 7 dB from 600 to 800 MHz, just where the phase passes -180. For the margins only: it makes the closed loop wider than the sheet's own figure 1 does.
AOL_DB = [(10, 38.5), (20, 32.6), (50, 24.6), (100, 18.7), (200, 13.0), (300, 10.0), (400, 8.2), (500, 7.2), (600, 6.9), (700, 7.0), (800, 7.05), (900, 6.0), (1000, 3.7)]
AOL_DEG = [(10, -90.5), (100, -93), (200, -97), (300, -101.5), (400, -107), (500, -114.5), (600, -127), (650, -138), (700, -153), (750, -173), (765, -180), (800, -200),
           (900, -250), (1000, -300)]
GBW, TD = 1012e6, 0.125e-9                                              # the THS4541's open loop: an integrator and a delay, from check()
F_DEM, F_MOD = 390e6, 750e6                                             # ADL5380, ADL5375 sheets


def _lengths():
    """(demodulator's line, pair, joined node), mm, from the board as routed"""
    d = json.load(open(os.path.join(ROOT, "hardware", "checks", "fastpath_lengths.json")))
    mean = lambda g, pat: float(np.mean([r["mm"] for r in d[g] if r["net"].startswith(pat)]))                             # noqa: E731
    return mean("demodulator to baseband amplifiers", "DEM_"), mean("FMC transmit pairs into the drive network", "TX"), mean("drive network into the modulator", "TX")


MM_DEM, MM_PAIR, MM_NODE = _lengths()


def _theta(s, mm):
    return (s / 1j) * mm * TL.PS_MM * 1e-12


def _drive(s, c_pin, mm, z0):
    """V(modulator's pin) for a step of all four legs of one polarity, the lines' delay taken out"""
    a, b = np.ones_like(s), TL.RS * np.ones_like(s)                     # the leg's two terms that matter: open voltage 1/a, impedance b/a
    c, d = np.zeros_like(s), np.ones_like(s)
    for length, z in ((TL.MM_CARRIER, TL.Z_CARRIER), (MM_PAIR, 50.0)):
        th = _theta(s, length)
        a2, b2, c2, d2 = np.cos(th), 1j * z * np.sin(th), 1j * np.sin(th) / z, np.cos(th)
        a, b, c, d = a * a2 + b * c2, a * b2 + b * d2, c * a2 + d * c2, c * b2 + d * d2
    b, d = b + TL.R68 * a, d + TL.R68 * c
    zp = 1 / (1 / TL.RSH + s * c_pin * 1e-12)
    zl = TL.R174 + zp
    th = _theta(s, mm)
    a3, b3, c3, d3 = np.cos(th), 1j * z0 * np.sin(th), 1j * np.sin(th) / z0, np.cos(th)
    zin = (a3 * zl + b3) / (c3 * zl + d3)
    vth, zth = 1 / a, b / a
    return (4 * vth / zth) / (4 / zth + 1 / zin) / (a3 + b3 / zl) * zp / zl * np.exp(1j * _theta(s, TL.MM_CARRIER + MM_PAIR + mm))


def _amp(s, c_sum, c_f, rg, rf):
    """the THS4541 with its resistors; rg None: 200 ohm behind the demodulator's line"""
    v, z = 1.0, 0.0
    if rg is None:
        th, z0, src, rg = _theta(s, MM_DEM), 50.0, 47.0, 200.0          # 25 ohm in the chip and 22 fitted
        a, b = np.cos(th) + 1j * src * np.sin(th) / z0, src * np.cos(th) + 1j * z0 * np.sin(th)
        v, z = np.exp(1j * th) / a, b / a
    y1, yf = 1 / (rg + z), 1 / rf + s * c_f * 1e-12
    b = yf / (yf + y1 + s * c_sum * 1e-12)
    a = 2 * math.pi * GBW / s * np.exp(-s * TD)
    return v * a / (1 + a * b) * y1 / (y1 + yf + s * c_sum * 1e-12)


def _norm(fn, f, *a):
    f = np.asarray(f, float)
    s = 2j * np.pi * np.where(f == 0, 1.0, f)
    return fn(s, *a) / fn(np.array([2j * np.pi]), *a).real[0]


def drive(f, c_pin=PIN, mm=None, z0=35.1):
    return _norm(_drive, f, c_pin, MM_NODE if mm is None else mm, z0)


def transmit(f, c_pin=PIN):
    return drive(f, c_pin) / (1 + 1j * np.asarray(f, float) / F_MOD)


def amp(f, c_sum=SUMMING, c_f=CF_FITTED + CF_STRAY, rg=None, rf=402.0):
    return _norm(_amp, f, c_sum, c_f, rg, rf)


def receive(f, fitted=CF_FITTED, k=1.0):
    """fitted: pF across each 402 ohm, 0 the places empty; k: every stray capacitance times this"""
    f = np.asarray(f, float)
    return amp(f, k * SUMMING, fitted + k * CF_STRAY) / (1 + 1j * f / F_DEM) / (1 + 2j * np.pi * f * 22.0 * k * LEG * 1e-12)


_g = np.linspace(0, 20e9, 40001)


def noise_of(h):
    """(one-sided noise bandwidth, rms frequency) in Hz of h(f), white noise into it"""
    p = np.abs(h(_g)) ** 2
    p[0] /= 2
    return float(p.sum() * _g[1]), float(np.sqrt((p * _g ** 2).sum() / p.sum()))


ENBW, F_RMS = noise_of(receive)


def margins(c_f=CF_FITTED + CF_STRAY, c_sum=SUMMING, rg=247.0, rf=402.0):
    """(phase margin in degrees where the loop's gain passes 1, gain margin in dB where its phase passes -180, that frequency in MHz), by the sheet's curves.
    rg: 200 ohm and the 47 behind it"""
    x = np.geomspace(10, 1000, 8001)
    q = 2j * np.pi * x * 1e6
    ng = 1 + (1 / rg + q * c_sum * 1e-12) / (1 / rf + q * c_f * 1e-12)
    at = lambda t: np.interp(np.log(x), np.log([a for a, _ in t]), [b for _, b in t])                                     # noqa: E731
    g, ph = at(AOL_DB) - 20 * np.log10(np.abs(ng)), at(AOL_DEG) - np.degrees(np.angle(ng))
    i, j = np.argmax(g < 0), np.argmax(ph < -180)
    return round(180 + float(ph[i])), round(-float(g[j]), 1), round(float(x[j]))


def step(h, rise_ns=0.24, n=1 << 15, df=1e6):
    """a step through h(f): 10 to 90 %, 0.2 to 0.4 of it, when it passes 0.4, in ns; overshoot in %. The step has a 0.24 ns edge of its own"""
    f = np.fft.fftfreq(n, 1 / (n * df))
    x = np.zeros(n)
    x[1000:n // 2] = 1.0
    y = np.fft.ifft(np.fft.fft(x) * h(f) / ((1 + 1j * f * rise_ns * 1e-9 / 0.35) if rise_ns else 1)).real
    dt = 1e9 / (n * df)
    y, t = y[:12000] / y[9000:11000].mean(), (np.arange(12000) - 1000) * dt
    k = np.argmax(y >= 0.97)

    def at(q):
        j = np.argmax(y[:k + 1] >= q)
        return float(t[j - 1] + (q - y[j - 1]) / (y[j] - y[j - 1]) * dt)
    return dict(rise=round(at(0.9) - at(0.1), 2), mid=round(at(0.4) - at(0.2), 2), at04=round(at(0.4), 2), over=round(float(100 * (y.max() - 1)), 1))


def check():
    """the amplifier's open loop from its sheet's table 2 (crossover, phase margin; 402 ohm, 1.7 pF, 0.2 pF), then what it was not fitted to: the
    bandwidths and the overshoot of its 7.5, the peaking of its figure 1. The transmit drive against sim/tx_line.py."""
    from scipy.optimize import least_squares
    pts = []
    for ng, fc, pm in ((1.1, 457e6, 18.0), (1.94, 380e6, 41.0), (2.85, 302e6, 59.0)):
        q = 2j * math.pi * fc
        yf = 1 / 402.0 + q * 0.2e-12
        g = (yf + (ng - 1) / 402.0 + q * 1.7e-12) / yf
        pts.append((abs(q), abs(g), math.radians(pm - 180) + np.angle(g)))
    x = least_squares(lambda p: [r for w, m, ph in pts for r in (40 * math.log10(2 * math.pi * p[0] * 1e6 / w / m),
                                                                 math.degrees(-math.pi / 2 - w * p[1] * 1e-9 - ph) / 5)], [850.0, 0.05]).x
    assert abs(x[0] * 1e6 / GBW - 1) < 0.01 and abs(x[1] * 1e-9 / TD - 1) < 0.02, x
    g = np.linspace(1e6, 3e9, 30000)
    out = {}
    for gain, rg, mhz, peak in ((1, 402 / 0.94, 620, 3.0), (2, 402 / 1.85, 500, 0.4), (5, 402 / 4.65, 210, 0.0), (10, 402 / 9.3, 125, 0.0)):
        h = np.abs(amp(g, 1.7, 0.2, rg))
        r = dict(MHz=round(float(g[np.argmax(h < 0.7071)]) / 1e6), sheet_MHz=mhz, peak_dB=round(float(20 * np.log10(h.max())), 1), sheet_peak_dB=peak)
        assert abs(r["MHz"] / mhz - 1) < 0.16 and abs(r["peak_dB"] - peak) < 0.3, (gain, r)
        out["gain %d" % gain] = r
    o = step(lambda f: amp(f, 1.7, 0.2, 402 / 1.85), 0.3)["over"]
    assert abs(o - 10) < 2, o
    out["gain 2"].update(overshoot_pct=o, sheet_overshoot_pct=10)
    for rg, want in ((4020.0, 18), (402 / 0.94, 41), (402 / 1.85, 59)):   # table 2's margins, by the curves
        assert abs(margins(0.2, 1.7, rg)[0] - want) < 3, (rg, margins(0.2, 1.7, rg))
    out["margins by the sheet's curves: phase (degrees), gain (dB), at MHz"] = m = {
        "the maker's own circuit, gain 2": margins(0.2, 1.7, 402 / 1.85), "this board, %g pF fitted" % CF_FITTED: margins()}
    m.update({"this board, %s" % n: margins(c + CF_STRAY) for n, c in (("empty", 0.0), ("1 pF", 1.0), ("1.5 pF", 1.5), ("2 pF", 2.0))})
    ph, gm, _ = margins()
    assert ph >= 55 and gm >= 4.5, "the arms' amplifiers: %d degrees, %.1f dB of margin with %g pF across the 402 ohm" % (ph, gm, CF_FITTED)
    a = TL.measure(TL.response("C", 78.0, 35.1)[1])["overshoot_pct"]
    b = step(lambda f: drive(f, 1.0, 78.0) / (1 + 1j * f / F_MOD), 0.3)["over"]
    assert abs(a - b) < 1.5, (a, b)
    out["transmit drive, 1 pF at the pin: overshoot here and in tx_line.py, %"] = [b, a]
    return out


def main():
    res = dict(what="sim/baseband.py: computed from data sheets and the board's lengths, nothing measured", check=check(),
               lengths_mm=dict(demodulator_line=round(MM_DEM, 1), pair=round(MM_PAIR, 1), joined_node=round(MM_NODE, 1)),
               pF=dict(modulator_pin=round(PIN, 1), summing_node=round(SUMMING, 1), leg=round(LEG, 1), fitted=CF_FITTED), paths={})
    for k, v in res["check"].items():
        print(k, v)
    old = lambda f: 1 / (1 + 1j * f / 390e6) / (1 + 1j * f / 320e6)     # noqa: E731
    for name, h, r in (("the plain poles used until 2026-12-28", lambda f: old(f) / (1 + 1j * f / 750e6) / (1 + 2j * np.pi * f * 40 * 3e-12), old),
                       ("as built, %g pF across each 402 ohm" % CF_FITTED, lambda f: receive(f) * transmit(f), receive),
                       ("with those four places empty", lambda f: receive(f, 0.0) * transmit(f), lambda f: receive(f, 0.0)),
                       ("receive path alone, as built", receive, receive), ("transmit path alone", transmit, None)):
        e = step(h)
        if r:
            bw, rms = noise_of(r)
            e.update(noise_MHz=round(bw / 1e6), noise_dB_re_plain=round(10 * math.log10(bw / noise_of(old)[0]), 1), rms_MHz=round(rms / 1e6))
        res["paths"][name] = e
        print("%-40s %s" % (name, e))
    json.dump(res, open(os.path.join(HERE, "baseband.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
