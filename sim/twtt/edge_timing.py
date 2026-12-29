#!/usr/bin/env python3
"""edge_timing.py: how well one module times a mark from the other, through the board's own chain
(docs/TIME_TRANSFER.md section 3).

    ~/.local/micromamba/envs/em/bin/python sim/twtt/edge_timing.py

A mark is one message, the idle to +1 step on I for 20 ns and back. The I window comparator at the idle + 0.5 step
fires on the way out (rising) and on the way back (falling). The FPGA time-stamps both; their mean, the mark's
centre, is the time the two-way transfer uses.

It computes:
1. Where the threshold sits: the rising, falling and centre times when the threshold is off the step's middle by
   eps steps (the level loop's and the threshold DAC's residual). The centre is flat to first order: the rising edge
   moves one way and the falling edge the other.
2. The same with the whole received level off by g dB and the threshold left where it was (no tracking), to show
   why the gateware must track it.
3. The noise: the spread of the rising, falling and centre times over 400 noisy marks, against the idle's signal to
   noise in 200 MHz (the README's convention: 38 dB across the lab, 30 needed for the 3 x 3 grid).
4. The carrier: the centre's delay against the carrier frequency, 5.0 to 6.0 GHz. The two directions use carriers
   500 MHz apart, so this difference is one of the terms the side-by-side calibration takes up.
5. The precision a second, from 3 and a time stamp's own spread, for a few mark rates.

Writes sim/twtt/out/edge_timing.json and docs/images/twtt_edges.svg.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chain  # noqa: E402

OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
HOLD = 20.0
# a time stamp's own spread, single shot (est.): carry-chain TDCs after code-density calibration, from the
# literature's usual figures; the ECP5's 21 ps bins (measured on the ECP5-2ADC-2DAC board) give about 10 ps rms
TDC = {"Zynq UltraScale+ (ZCU102)": 6.0, "Zynq-7000 (ZC706, ZedBoard)": 12.0}


def times(S, v, th):
    r, f = chain.crossings(S, v, th, HOLD)
    if r is None or f is None:
        return None
    return r, f, (r + f) / 2


def main():
    res = {}
    S = chain.setup(5.8e9, n=4096)
    A = S["A"]
    v0 = chain.pulse(S, HOLD)
    r0, f0, c0 = times(S, v0, A + 0.5)
    res["nominal_ns"] = dict(rising=r0 - S["T0"], falling=f0 - S["T0"], centre=c0 - S["T0"],
                             width=f0 - r0)
    # 1. threshold off the middle by eps steps, level right
    eps = np.linspace(-0.2, 0.2, 41)
    th_rows = []
    for e in eps:
        r, f, c = times(S, v0, A + 0.5 + e)
        th_rows.append((float(e), (r - r0) * 1e3, (f - f0) * 1e3, (c - c0) * 1e3))
    res["threshold_walk_ps"] = th_rows
    # 2. the level off by g dB, threshold not moved
    gdb = np.linspace(-1.0, 1.0, 41)
    g_rows = []
    for g in gdb:
        v = chain.pulse(S, HOLD, gain=10 ** (g / 20))
        x = times(S, v, A + 0.5)
        g_rows.append((float(g),) + ((x[0] - r0) * 1e3, (x[1] - f0) * 1e3, (x[2] - c0) * 1e3) if x else (float(g), None, None, None))
    res["level_walk_ps"] = g_rows
    # 3. noise
    rng = np.random.default_rng(7)
    snrs = [20, 25, 30, 35, 38, 40, 45, 50]
    n_rows = []
    for snr in snrs:
        sg = chain.sigma_for(S, snr)
        rs, fs, cs, miss = [], [], [], 0
        for _ in range(400):
            v = chain.pulse(S, HOLD, sigma=sg, rng=rng)
            x = times(S, v, A + 0.5)
            if x is None:
                miss += 1
                continue
            rs.append(x[0]); fs.append(x[1]); cs.append(x[2])
        n_rows.append(dict(snr_db=snr, rising_ps=float(np.std(rs) * 1e3), falling_ps=float(np.std(fs) * 1e3),
                           centre_ps=float(np.std(cs) * 1e3), centre_bias_ps=float((np.mean(cs) - c0) * 1e3),
                           missed=miss))
    res["noise"] = n_rows
    # 4. the carrier
    fcs = np.arange(5.0e9, 6.001e9, 0.05e9)
    c_rows = []
    for fc in fcs:
        Sf = chain.setup(fc, n=4096)
        v = chain.pulse(Sf, HOLD)
        x = times(Sf, v, Sf["A"] + 0.5)
        c_rows.append((float(fc), (x[2] - Sf["T0"]) * 1e3, (x[1] - x[0]) * 1e3))
    res["carrier_centre_ps"] = c_rows
    d58 = [c for f, c, w in c_rows if abs(f - 5.8e9) < 1e6][0]
    d53 = [c for f, c, w in c_rows if abs(f - 5.3e9) < 1e6][0]
    res["centre_5p8_minus_5p3_ps"] = d58 - d53
    # 5. precision a second
    p_rows = []
    for snr in (30, 38, 45):
        jc = [r["centre_ps"] for r in n_rows if r["snr_db"] == snr][0]
        for name, tdc in TDC.items():
            per = np.hypot(jc, tdc / np.sqrt(2))     # two stamps a mark, each with the TDC's spread
            for rate in (1e3, 1e5, 1e7):
                p_rows.append(dict(snr_db=snr, fpga=name, per_mark_ps=float(per), marks_per_s=rate,
                                   one_s_ps=float(per / np.sqrt(rate)), one_ms_ps=float(per / np.sqrt(rate / 1e3))))
    res["precision"] = p_rows
    json.dump(res, open(os.path.join(OUT, "edge_timing.json"), "w"), indent=1)

    print("edge_timing: the mark's centre %.3f ns after the edge reaches the far modulator (rising %.3f, falling %.3f)"
          % (res["nominal_ns"]["centre"], res["nominal_ns"]["rising"], res["nominal_ns"]["falling"]))
    for e, r, f, c in th_rows[::10]:
        print("  threshold %+.2f step off the middle: rising %+7.1f ps, falling %+7.1f, centre %+6.2f" % (e, r, f, c))
    for row in g_rows[::10]:
        print("  level %+.1f dB, threshold not moved: rising %+7.1f ps, falling %+7.1f, centre %+6.2f" % row)
    for r in n_rows:
        print("  S/N %2d dB: rising %5.1f ps rms, falling %5.1f, centre %5.1f (bias %+.2f), %d of 400 missed"
              % (r["snr_db"], r["rising_ps"], r["falling_ps"], r["centre_ps"], r["centre_bias_ps"], r["missed"]))
    print("  centre's delay, 5.8 GHz less 5.3 GHz carrier: %+.1f ps; across 5.0-6.0 GHz: %.1f to %.1f ps"
          % (res["centre_5p8_minus_5p3_ps"], min(c for _, c, _ in c_rows), max(c for _, c, _ in c_rows)))
    for p in p_rows:
        if p["marks_per_s"] == 1e5:
            print("  S/N %d dB, %s: %.1f ps a mark; 1e5 marks/s: %.3f ps in 1 s, %.2f ps in 1 ms"
                  % (p["snr_db"], p["fpga"], p["per_mark_ps"], p["one_s_ps"], p["one_ms_ps"]))
    figure(S, v0, res)


def figure(S, v0, res):
    RF = chain.RF
    plt = RF._plt()
    fig, axs = plt.subplots(1, 3, figsize=(15.5, 4.6))
    ax = axs[0]
    t = S["t"] - S["T0"]
    k = (t > -1) & (t < HOLD + 8)
    ax.plot(t[k], v0[k] - S["A"], color=RF.BLUE, lw=1.6)
    for th, col in ((0.5, RF.INK), (0.4, RF.INK2), (0.6, RF.INK2)):
        ax.axhline(th, color=col, lw=0.8, ls=(0, (3, 3)))
    r, f, c = (res["nominal_ns"][x] for x in ("rising", "falling", "centre"))
    ax.plot([r, f], [0.5, 0.5], "o", color=RF.ORANGE, ms=6)
    ax.axvline(c, color=RF.ORANGE, lw=1.0)
    ax.text(c + 0.4, 1.06, "centre", color=RF.ORANGE, fontsize=9)
    ax.set_xlabel("ns after the edge reaches the far modulator")
    ax.set_ylabel("I less the idle (steps)")
    ax.set_title("A mark at the I window comparator")
    RF._subtitle(ax, "the board's chain as laid, 5.8 GHz; threshold at the middle and +-0.1 step")
    ax = axs[1]
    e = [x[0] for x in res["threshold_walk_ps"]]
    for i, (lab, col) in enumerate((("rising edge", RF.BLUE), ("falling edge", RF.AQUA), ("centre", RF.ORANGE))):
        ax.plot(e, [x[1 + i] for x in res["threshold_walk_ps"]], color=col, lw=2.0 if i == 2 else 1.4)
        y = res["threshold_walk_ps"][-1][1 + i]
        ax.text(e[-1] + 0.01, y, lab, color=col, fontsize=9, va="center")
    ax.set_xlim(-0.2, 0.33)
    ax.set_xlabel("threshold off the step's middle (steps)")
    ax.set_ylabel("time moved (ps)")
    ax.set_title("Walk: the centre does not move")
    RF._subtitle(ax, "each edge walks; their mean is flat to first order")
    ax = axs[2]
    sn = [r["snr_db"] for r in res["noise"]]
    for key, lab, col in (("rising_ps", "one edge", RF.BLUE), ("centre_ps", "centre (two edges)", RF.ORANGE)):
        ax.semilogy(sn, [r[key] for r in res["noise"]], "o-", color=col, ms=4)
        ax.text(sn[-1] + 0.6, res["noise"][-1][key], lab, color=col, fontsize=9, va="center")
    ax.axvline(25, color=RF.INK2, lw=0.8, ls=(0, (3, 3)))
    ax.text(25.5, 4.2, "both grids\nneed 25 dB", fontsize=8.5, color=RF.INK2, ha="left")
    ax.axvline(38, color=RF.INK2, lw=0.8, ls=(0, (3, 3)))
    ax.text(38.6, 85, "across\nthe lab", fontsize=8.5, color=RF.INK2)
    ax.set_xlim(19, 58)
    ax.set_xlabel("the idle's signal to noise in 200 MHz (dB)")
    ax.set_ylabel("rms spread of one mark's time (ps)")
    ax.set_title("Noise: one mark, before averaging")
    RF._subtitle(ax, "400 noisy marks a point; a time stamp's own spread not included")
    RF._source(fig, "sim/twtt/edge_timing.py, on docs/readme_figures.py's chain (sim/aslaid cascade as laid, the "
               "modulator, the demodulator and the arms as in sim/baseband.py).")
    fig.tight_layout()
    RF._save(fig, "twtt_edges")


if __name__ == "__main__":
    main()
