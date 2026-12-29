#!/usr/bin/env python3
"""The four figures of the circuit checks, from the JSON the scripts beside this one write.

    ~/.local/micromamba/envs/em/bin/python sim/circuit/figures.py [name]   writes docs/tutorials/img/<name>.svg and .png,
                                                                         and each one's data as fig_<name>.json here
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "docs"))
import figstyle as fs                                                   # noqa: E402

plt = fs.setup()
J = lambda n: json.load(open(os.path.join(HERE, n + ".json")))         # noqa: E731
KTB = -173.98 + 10 * math.log10(200e6)                                  # dBm: the source's noise in 200 MHz, in which the link budget and
                                                                         # sim/concept (model.py, B_REF) count signal to noise


def keep(name, data):
    json.dump(data, open(os.path.join(HERE, "fig_%s.json" % name), "w"), indent=1)


def t3_rx_levels():
    L, N = J("rx_levels"), J("rx_noise")
    names = ["antenna\njack", "first\namplifier", "attenuator", "second\namplifier", "pad and\nbalun", "demodulator", "comparators"]
    # the weakest peak leaves the 3 x 3 grid the 32 dB it needs over the noise (sim/concept/snr_needed.py; this stood at
    # -55 dBm on 2026-12-28: the noise was then taken in the arm's 276 MHz, which the 32.1 dB already allow for, 1.4 dB)
    WEAK, STRONG = round(KTB + N["f"]["5.80"]["nf"][0] + 32.1, 1), -3.0
    gd, ga = 5.8, 20 * math.log10(402 / 222.0)

    def walk(p, A):
        g = L["gains_dB"]["5.80"]["%g" % A]
        d = p + g["U850 in"]
        return [p, p + g["U810 out"], p + g["U820 out"], p + g["U830 out"], d, d + gd, d + gd + ga]
    weak, strong = walk(WEAK, 0), walk(STRONG, 31.75)
    F, cum, tot = [], {}, 0.0
    for n, dF in N["f"]["5.80"]["rows"]:
        tot += dF
        cum[n] = 10 * math.log10(tot)
    F = [0.0, cum["first amplifier"], cum["the attenuator"], cum["second amplifier"], cum["copper, 3 dB pad and balun"], cum["demodulator"], cum["baseband amplifier"]]
    noise = [x + f for x, f in zip(walk(KTB, 0), F)]
    p1 = L["p1db_LN"]["5.80"]
    limit = [16.0, p1, 31.0 - 2.4, p1, 8.3, 8.3 + gd - 1, 10 * math.log10(1.8 ** 2 / 100 / 1e-3)]
    fig, ax = fs.chart("The receiver works over %.0f dB of input level" % (STRONG - WEAK),
                       "Strong signals are turned down by the attenuator before a later stage clips.", "computed",
                       rect=(0.085, 0.175, 0.74, 0.60))
    x = list(range(7))
    ax.fill_between(x, weak, strong, color=fs.BLUE_WASH, lw=0, zorder=1)
    for i, v in enumerate(limit):
        ax.plot([i - 0.3, i + 0.3], [v, v], color=fs.INK, lw=3, zorder=5, solid_capstyle="butt")
    for y, c in ((strong, fs.ORANGE), (weak, fs.BLUE), (noise, "#9aa0a8")):
        ax.plot(x, y, "-o", color=c, zorder=4)
    ax.set_xlim(-0.4, 6.4)
    ax.set_ylim(-100, 40)
    ax.set_xticks(x, names)
    ax.set_ylabel("level (dBm)")
    ax.grid(axis="x", visible=False)
    fs.end_label(ax, 6.0, strong[6], "the strongest", dx=36)
    fs.end_label(ax, 6.0, weak[6], "the weakest", dx=36)
    fs.end_label(ax, 6.0, noise[6], "noise", dx=36)
    ax.annotate("", (6.0, noise[6] + 2), (6.0, weak[6] - 2), arrowprops=dict(arrowstyle="<->", color=fs.INK, lw=1.8, shrinkA=0, shrinkB=0))
    ax.text(5.9, (weak[6] + noise[6]) / 2, "%.0f dB, what the\n3 x 3 grid needs" % (weak[6] - noise[6]), fontsize=fs.T_SMALL, ha="right", va="center", color=fs.INK)
    ax.annotate("", (0, WEAK + 2), (0, STRONG - 2), arrowprops=dict(arrowstyle="<->", color=fs.INK, lw=1.8, shrinkA=0, shrinkB=0))
    for v, dy in ((STRONG, 9), (WEAK, -10)):
        ax.text(0.0, v + dy, ("%.0f dBm" % v).replace("-", "\u2212"), fontsize=fs.T_SMALL, ha="center", va="center", color=fs.INK)
    ax.text(0.1, -36, "%.0f dB" % (STRONG - WEAK), fontsize=fs.T_BODY, ha="left", va="center", color=fs.INK, fontweight="bold")
    fs.legend_row(fig, [(fs.INK, "1 dB of compression, or the part's limit", "line"), (fs.ORANGE, "attenuator at 31.75 dB"), (fs.BLUE, "attenuator at 0 dB")], y=0.815)
    fs.footer(fig, "Peak levels at 5.8 GHz, as laid. Noise in the link budget's 200 MHz. sim/circuit/rx_levels.py, rx_noise.py")
    keep("t3_rx_levels", dict(stages=[n.replace("\n", " ") for n in names], strongest_dBm=strong, weakest_dBm=weak, noise_dBm=noise, limit_dBm=limit))
    return fig


def t3_noise_figure():
    N = J("rx_noise")
    A = N["attenuation"]
    a, b, w = N["f"]["5.25"]["nf"], N["f"]["5.80"]["nf"], N["f"]["5.80"]["nf_worst"]
    fig, ax = fs.chart("3 dB of noise figure holds up to 10 dB of attenuation",
                       "Beyond that the attenuator uncovers the noise of the stages behind it.", "computed", rect=(0.085, 0.165, 0.775, 0.625))
    ax.plot(A, w, color=fs.ORANGE, ls=(0, (2, 2)))
    ax.plot(A, a, color=fs.AQUA)
    ax.plot(A, b, color=fs.BLUE)
    ax.set_xlim(0, 32)
    ax.set_ylim(0, 22)
    ax.set_yticks(range(0, 21, 5))
    ax.set_xlabel("receive attenuator (dB)")
    ax.set_ylabel("noise figure at the jack (dB)")
    fs.refline(ax, 3.0, "the link budget's 3 dB")
    c = N["f"]["5.80"]["cross_3dB"]
    fs.dot(ax, c, 3.0, fs.BLUE, 11)
    ax.annotate("%.0f dB" % c, (c, 3.0), xytext=(-6, 14), textcoords="offset points", fontsize=fs.T_BODY, fontweight="bold", color=fs.INK, ha="right")
    ax.text(0.5, b[0] - 0.35, "%.1f dB with no attenuation" % b[0], fontsize=fs.T_SMALL, color=fs.INK, va="top")
    fs.end_label(ax, A[-1], w[-1], "5.8 GHz, worst", dy=8)
    fs.end_label(ax, A[-1], b[-1], "5.8 GHz", dy=-2)
    fs.end_label(ax, A[-1], a[-1], "5.25 GHz", dy=-24)
    fs.footer(fig, "Friis sum over the chain as laid; typical data-sheet noise at 25 °C, worst case dashed. sim/circuit/rx_noise.py")
    keep("t3_noise_figure", dict(attenuation_dB=A, nf_5p25=a, nf_5p80=b, nf_5p80_worst=w, cross=c))
    return fig


def t1_window_tolerance():
    WASH = "#fbdcca"
    M = J("baseband_mc")["mc"]
    lev = "500 m (peak -36 dBm)"
    fig, axs = fs.chart("Every window must be set by its own comparator",
                        "Not swept, an edge of the 5 x 5 grid can come up to a point. Set from its own trip points, it stays put.", "simulated",
                        rect=(0.075, 0.17, 0.89, 0.555), ncols=2, wspace=0.16)
    data = {}
    for ax, g, n in ((axs[0], "3x3", 1), (axs[1], "5x5", 2)):
        lim = {"x": (0.5 - n, 1.5 + n), "y": (-0.5 - n, 0.5 + n)}
        ax.grid(False)
        for axis, xy in (("I", "x"), ("Q", "y")):
            m = M["%s %s %s" % (g, axis, lev)]
            S = m["step_mV"]
            span = ax.axvspan if xy == "x" else ax.axhspan
            for meth, color, z in (("adc", WASH, 1), ("sweep+20C", fs.BLUE, 2)):
                for k, e in enumerate(m["edges"]):
                    lo, hi = (e + m[meth]["p995"][j][k] / S for j in (0, 1))
                    data["%s %s edge %g %s" % (g, axis, e, meth)] = [lo, hi]
                    span(lo, hi, color=color, lw=0, zorder=z)
        for i in range(1 - n, n + 2):
            for q in range(-n, n + 1):
                idle = i == 1 and q == 0
                ax.plot(i, q, "o", ms=15 if idle else 11, color=fs.INK, mfc=fs.INK if idle else fs.SURFACE, mec=fs.INK, mew=2.2, zorder=6)
        ax.set_xlim(*lim["x"])
        ax.set_ylim(*lim["y"])
        ax.set_aspect("equal")
        ax.set_xticks(range(1 - n, n + 2))
        ax.set_yticks(range(-n, n + 1))
        ax.set_xlabel("I (steps)")
        ax.set_ylabel("Q (steps)")
        fs.panel_title(ax, "%d x %d" % (2 * n + 1, 2 * n + 1))
    fs.legend_row(fig, [(WASH, "edge, only the arm's offset removed", "box"), (fs.BLUE, "edge, each comparator swept, then 20 °C of drift", "box"),
                        (fs.INK, "idle", "dot")], y=0.818)
    fs.footer(fig, "Bands hold 99 % of 200 000 boards; the peak at -36 dBm (about 500 m). sim/circuit/baseband_mc.py")
    keep("t1_window_tolerance", dict(level=lev, bands_steps=data))
    return fig


def t1_tx_levels():
    T = J("tx_levels")["levels"]
    fig, axs = fs.chart("The five transmit levels land within 4 % of a step", "Four LVDS pairs an axis, added through resistors. All alike or not, they stay on a line.",
                        "simulated", rect=(0.085, 0.17, 0.88, 0.54), ncols=2, wspace=0.24)
    k = list(range(-2, 3))
    out = {}
    for name, c, lab in (("LVDS_25_HR_O", fs.ORANGE, "2.5 V banks"), ("HP_LVDS", fs.BLUE, "1.8 V banks")):
        y = T[name + " typical"]["levels_mV"]
        axs[0].plot(k, y, "-", color=c, lw=2)
        axs[0].plot(k, y, "o", color=c, ms=11)
        up = name[0] == "L"
        axs[0].annotate(lab, (1, y[3]), xytext=(-14 if up else 14, 10 if up else -14), textcoords="offset points", ha="right" if up else "left", fontsize=fs.T_SMALL, color=fs.INK)
        out[lab] = y
    ax = axs[0]
    ax.set_xlabel("level, in steps")
    ax.set_ylabel("at the modulator (mV)")
    ax.set_xticks(k)
    ax.set_xlim(-2.3, 2.7)
    fs.panel_title(ax, "As designed")
    ax = axs[1]
    for key, c, w in (("HP_LVDS spread 0.02 dev", fs.BLUE_RAMP[1], 0.5), ("HP_LVDS spread 0 dev", fs.BLUE, 0.22)):
        f = T[key]["from_line"]
        for i, x in enumerate(k):
            ax.bar(x, f[2][i] - f[0][i], bottom=f[0][i], width=w, color=c, zorder=3)
        out[key] = f
    ax.axhline(0, color=fs.INK2, lw=1.2, zorder=2)
    ax.set_ylim(-0.25, 0.25)
    fs.refline(ax, 0.2, "limit: 5 % of the grid's width")
    ax.axhline(-0.2, color=fs.INK2, lw=1.5, ls=(0, (6, 4)))
    ax.set_xticks(k)
    ax.set_xlabel("level, in steps")
    ax.set_ylabel("off the straight line (steps)")
    fs.panel_title(ax, "With tolerance")
    fs.legend_row(fig, [(fs.BLUE, "spread from 1 % resistors", "box"), (fs.BLUE_RAMP[1], "and 2 % between LVDS pairs (a guess)", "box")], x=0.045, y=0.818)
    fs.footer(fig, "FPGA maker's IBIS models; bars hold 99 % of 40 000 boards. sim/circuit/tx_levels.py")
    keep("t1_tx_levels", out)
    return fig


if __name__ == "__main__":
    for n in sys.argv[1:] or ["t3_rx_levels", "t3_noise_figure", "t1_window_tolerance", "t1_tx_levels"]:
        fs.save(globals()[n](), n)
        print(n)
