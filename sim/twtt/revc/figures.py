#!/usr/bin/env python3
"""figures.py: the t2_ figures of the tutorial on time transfer (docs/tutorials/img), in the look of docs/figstyle.py. Reads the JSON files
beside it (run station_clock.py, tone.py, tdd.py, monitor.py, audit.py first) and writes what each figure shows to figures.json.

    ~/.local/micromamba/envs/em/bin/python sim/twtt/revc/figures.py [name ...]
"""
import json
import math
import os
import sys

import numpy as np

import common as K
import figstyle as fs

plt = fs.setup()
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.ticker import FuncFormatter, NullLocator  # noqa: E402

plain = FuncFormatter(lambda v, _: "%g" % v)
DATA = {}


def precision():
    au, st = K.load("audit.json"), K.load("station_clock.json")
    one = au["marks"][0]["with_stamps_ps"]
    T = np.logspace(-3, 3, 200)
    marks = one / np.sqrt(1e5 * T)
    car = np.interp(np.log(T), np.log(st["carrier_floor"]["tau_s"]), st["carrier_floor"]["tdev_ps"])
    DATA["t2_precision_vs_averaging"] = dict(T_s=T[::10], one_mark_ps=one, marks_ps=marks[::10], carrier_ps=car[::10], reflections_two_carriers_indoors_ps=[5, 15], one_degree_one_module_ps=[0.5, 1.5])
    fig, ax = fs.chart("Noise averages away in milliseconds; drift does not", "two stations across a room, 38 dB signal to noise, 100,000 marks a second", evidence="simulated",
                       rect=(0.085, 0.17, 0.88, 0.655))
    ax.set_xscale("log"), ax.set_yscale("log")
    ax.set_xlim(1e-3, 1e3), ax.set_ylim(0.008, 60)
    ax.axhspan(5, 15, color=fs.VIOLET_WASH, zorder=0), ax.axhspan(0.5, 1.5, color=fs.YELLOW_WASH, zorder=0)
    ax.text(850, 8.7, "reflections, if each direction has its own carrier: 5 to 15 ps", fontsize=fs.T_SMALL, color=fs.INK, ha="right", va="center")
    ax.text(850, 0.87, "one module warms by 1 °C: 0.5 to 1.5 ps (estimate)", fontsize=fs.T_SMALL, color=fs.INK, ha="right", va="center")
    ax.axhline(one, color=fs.INK2, lw=1.5, ls=(0, (6, 4)))
    ax.text(850, one * 1.12, "one mark: %.0f ps" % one, fontsize=fs.T_SMALL, color=fs.INK, ha="right", va="bottom")
    ax.plot(T, marks, color=fs.ORANGE, lw=3.2), ax.plot(T, car, color=fs.AQUA, lw=3.2)      # the colours of the rulers' slide
    ax.text(0.11, 0.21, "marks, averaged", fontsize=fs.T_BODY, color=fs.INK, fontweight="bold", ha="left")
    ax.text(1.25e-3, 0.0245, "the carrier's phase: the synthesizers' own noise", fontsize=fs.T_BODY, color=fs.INK, fontweight="bold", ha="left", va="bottom")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: {1e-3: "1 ms", 1e-2: "10 ms", 0.1: "0.1 s"}.get(round(v, 6), "%g s" % v)))
    ax.yaxis.set_major_formatter(plain)
    ax.xaxis.set_minor_locator(NullLocator()), ax.yaxis.set_minor_locator(NullLocator())
    ax.grid(axis="x", visible=False)
    ax.set_xlabel("averaging time"), ax.set_ylabel("error of the clock comparison (ps)")
    fs.footer(fig, "sim/twtt/revc: audit.py, station_clock.py; reflections: sim/twtt/multipath.py")
    fs.save(fig, "t2_precision_vs_averaging")


def budget():
    au, st = K.load("audit.json"), K.load("station_clock.json")
    s20, s100 = [next(r["left_ps"] for r in st["steered_pair"] if r["slope_db_decade"] == -30 and r["loop_hz"] == h) for h in (20, 100)]
    n1 = [r["in_1s_ps"] for r in au["marks"]]
    link = next(b["rms_ps"] for b in json.load(open(os.path.join(K.HERE, "..", "out", "servo.json")))["bandwidth"] if b["snr"] == 38.0 and b["fs"] == 20.0)
    both = math.hypot(s20, link)                                         # what the loop leaves of the oscillators' wander, and what it lets in of the marks' noise
    rows = [("Reflections outdoors, two carriers", 50, 200, "50 to 200 ps", "c", "simulated"), ("Reflections indoors, two carriers", 5, 15, "5 to 15 ps", "c", "simulated"),
            ("Calibration, side by side", 5, 15, "5 to 15 ps", "s", "estimate"), ("Time stamper, one edge", 4.6, 5.4, "5 ps", "a", "measured"),
            ("Temperature, per °C of one module", 0.5, 1.5, "0.5 to 1.5 ps", "s", "estimate"), ("Own leak while listening, at 1 km", 0.52, 5.2, "0.5 to 5 ps", "s", "estimate"), ("Station clocks, steered at 20 Hz", 0.9 * both, 1.1 * both, "%.1f ps" % both, "a", "computed"),
            ("Noise of the marks, after 1 s", min(n1), 1.5 * max(n1), "0.05 to 0.1 ps", "a", "simulated")]      # taking turns leaves 42 % of the marks: 1.5 times the noise
    DATA["t2_error_budget"] = [dict(term=r[0], low_ps=r[1], high_ps=r[2], kind=dict(c="cancels", s="stays", a="averages")[r[4]], evidence=r[5]) for r in rows]
    col = dict(c=fs.VIOLET, s=fs.ORANGE, a=fs.BLUE)
    fig, ax = fs.chart("With one antenna and one carrier, calibration sets the limit", "error of the clock comparison between two modules", evidence="estimated", rect=(0.36, 0.17, 0.60, 0.605))
    fs.legend_row(fig, [(fs.VIOLET, "cancels when both share one antenna and carrier", "box"), (fs.ORANGE, "stays", "box"), (fs.BLUE, "averages away", "box")], y=0.822)
    ax.set_xscale("log"), ax.set_xlim(0.03, 3000), ax.set_ylim(len(rows) - 0.45, -0.55)
    for i, (n, lo, hi, lab, k, ev) in enumerate(rows):
        ax.barh(i, hi - lo, left=lo, height=0.52, color=col[k], zorder=3)
        ax.text(hi * 1.25, i, lab, fontsize=fs.T_BODY, color=fs.INK, va="center", ha="left", fontweight="bold")
        ax.text(0.024, i - 0.14, n, fontsize=fs.T_BODY, color=fs.INK, va="center", ha="right")
        ax.text(0.024, i + 0.24, ev, fontsize=fs.T_MIN, color=fs.INK2, va="center", ha="right")
    ax.set_yticks([]), ax.grid(axis="y", visible=False), ax.spines["left"].set_visible(False)
    ax.xaxis.set_major_formatter(plain), ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlabel("ps")
    fs.footer(fig, "The stamper's error averages because marks are sent at slightly shifting times. sim/twtt/revc/NOTES.md, BOARD_TEST.md")
    fs.save(fig, "t2_error_budget")


def clock():
    st = K.load("station_clock.json")
    c, t = st["curves_dbc_at_250MHz"], st["typical"]["GBTCLK0"]
    f, y = np.array(c["f"]), np.array(c["GBTCLK0"])
    ylo = -170
    DATA["t2_station_clock"] = dict(f_hz=f[::5], dbc_hz=y[::5], rms_fs=t, extrapolated_below_hz=100)
    fig, ax = fs.chart("0.3 ps of clock jitter hides under a 5 ps time stamp", "the 250 MHz station clock at the FPGA: oscillator and fan-out, from their data sheets", evidence="computed", rect=(0.095, 0.17, 0.87, 0.655))
    ax.set_xscale("log"), ax.set_xlim(10, 62.5e6), ax.set_ylim(ylo, -60)
    for lo, hi, wash in ((20, 3e3, fs.ORANGE_WASH), (12e3, 20e6, fs.BLUE_WASH)):
        k = (f >= lo) & (f <= hi)
        ax.fill_between(f[k], ylo, y[k], color=wash, zorder=1)
    k = f >= 100
    ax.plot(f[~k], y[~k], color=fs.INK, lw=2.6, ls=(0, (3, 2.4)), zorder=4), ax.plot(f[k], y[k], color=fs.INK, lw=3.0, zorder=4)
    ax.text(260, -157, "%.2f ps rms\n20 Hz to 3 kHz" % (t["20 Hz - 3 kHz"] / 1e3), fontsize=fs.T_BODY, color=fs.INK, ha="center", va="center", linespacing=1.4)
    ax.text(5e5, -157, "%.2f ps rms\n12 kHz to 20 MHz" % (t["12 kHz - 20 MHz"] / 1e3), fontsize=fs.T_BODY, color=fs.INK, ha="center", va="center", linespacing=1.4)
    ax.text(75, -84, "extrapolated below 100 Hz", fontsize=fs.T_SMALL, color=fs.INK2, ha="left")
    ax.annotate("slower than 20 Hz: steered away over the radio link", (13, -75), xytext=(45, -68), fontsize=fs.T_SMALL, color=fs.INK, ha="left", va="center",
                arrowprops=dict(arrowstyle="-", color=fs.INK2, lw=1.2, shrinkA=4, shrinkB=2))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: "%g Hz" % v if v < 1e3 else "%g kHz" % (v / 1e3) if v < 1e6 else "%g MHz" % (v / 1e6)))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlabel("offset from 250 MHz"), ax.set_ylabel("noise in 1 Hz, against the carrier (dB)")
    fs.footer(fig, "sim/twtt/revc/station_clock.py, from the sheets of the Si549 and the LMK1D1204")
    fs.save(fig, "t2_station_clock")


def comb():
    to = K.load("tone.json")
    floor = K.KT + 3 + 30
    DATA["t2_tone_comb"] = dict(lines=to["comb"], noise_in_1khz_dbm=floor, duty_percent=49)
    pick = {21: fs.ORANGE, 23: fs.ORANGE}
    fig, ax = fs.chart("Two lines of the 250 MHz clock land on the two carriers", "calibration tone at the receiver's input; clock high for 49 %, the gate's typical figure", evidence="computed",
                       rect=(0.095, 0.17, 0.87, 0.655))
    ax.set_xlim(4.4, 7.2), ax.set_ylim(-150, -70)
    for r in to["comb"]:
        c = pick.get(r["n"], fs.AXIS)
        ax.plot([r["ghz"]] * 2, [-150, r["dbm_49"]], color=c, lw=7 if r["n"] in pick else 4, solid_capstyle="butt", zorder=3)
        if r["n"] in pick:
            ax.text(r["ghz"], r["dbm_49"] + 1.5, "%.2f GHz\n\u2212%.0f dBm" % (r["ghz"], -r["dbm_49"]), fontsize=fs.T_BODY, fontweight="bold", color=fs.INK, ha="center", va="bottom", linespacing=1.3)
    ax.axhspan(-150, floor, color=fs.PANEL, zorder=0)
    ax.axhline(floor, color=fs.INK2, lw=1.8, ls=(0, (6, 4)), zorder=4)
    ax.text(7.19, floor + 1.5, "noise after 1 ms\nof averaging:\n\u2212%.0f dBm" % -floor, fontsize=fs.T_BODY, color=fs.INK, ha="right", va="bottom", linespacing=1.3)
    ax.set_xticks(np.arange(4.5, 6.6, 0.25)), ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: "%g" % round(v, 2))), ax.grid(axis="x", visible=False)
    ax.set_xlabel("frequency (GHz)"), ax.set_ylabel("level (dBm)")
    fs.footer(fig, "sim/twtt/revc/tone.py; gate: NB7L1008, 50 ps edges; receiver noise figure 3 dB")
    fs.save(fig, "t2_tone_comb")


def slots():
    import tdd as TD
    tau, S = 1000 / K.C0 * 1e6, 20.0
    g = TD.guard(tau * 1e-6, True) * 1e6
    DATA["t2_tdd_slots"] = dict(distance_m=1000, flight_us=tau, slot_us=S, guard_us=g, switch_settling_us=0.17, modulator_on_us=0.22, margin_us=0.05)
    fig, _ = fs.canvas("Taking turns costs one flight time per turn", "one exchange over 1 km: both stations on one carrier, 20 µs slots, drawn to scale", evidence="design")
    A, B = fs.BLUE, fs.ORANGE

    def axis(rect, x0, x1):
        ax = fig.add_axes(rect)
        ax.set_xlim(x0, x1), ax.set_ylim(1.75, -0.6), ax.set_yticks([]), ax.spines["left"].set_visible(False), ax.grid(False)
        return ax

    def bar(ax, y, a, b, c, txt=None, hollow=False):
        ax.add_patch(Rectangle((a, y - 0.33), b - a, 0.66, fc=fs.SURFACE if hollow else c, ec=c, lw=2.5, zorder=3))
        if txt:
            ax.text((a + b) / 2, y, txt, fontsize=fs.T_BODY, fontweight="bold", color=fs.INK if hollow else "white", ha="center", va="center", zorder=4)
    end = 2 * (S + g)
    ax = axis((0.17, 0.52, 0.78, 0.27), 0, end + tau)
    bar(ax, 0, 0, S, A, "A sends"), bar(ax, 1, tau, S + tau, A, "B listens", True)
    bar(ax, 1, S + g, 2 * S + g, B, "B sends"), bar(ax, 0, S + g + tau, 2 * S + g + tau, B, "A listens", True)
    ax.set_xticks(range(0, 51, 10)), ax.set_xticklabels(["%d µs" % v for v in range(0, 51, 10)])
    z0, z1 = S - 1.0, S + g + tau + 1.0
    ax.add_patch(Rectangle((z0, -0.5), z1 - z0, 2.0, fc="none", ec=fs.INK2, lw=1.5, ls=(0, (5, 4)), zorder=5, clip_on=False))
    for y, n in ((0, "station A"), (1, "station B")):
        ax.text(-0.012, y, n, transform=ax.get_yaxis_transform(), fontsize=fs.T_BODY, color=fs.INK, ha="right", va="center")
    zx = axis((0.17, 0.125, 0.78, 0.27), z0, z1)
    bar(zx, 0, z0, S, A), bar(zx, 1, z0, S + tau, A, None, True), bar(zx, 1, S + g, z1, B), bar(zx, 0, S + g + tau, z1, B, None, True)
    zx.add_patch(Rectangle((S + tau, 0.67), g - tau, 0.66, fc=fs.INK, ec="none", zorder=4))
    zx.annotate("", (S + tau, 0.5), (S, 0.5), arrowprops=dict(arrowstyle="<|-|>", color=fs.INK, lw=2, mutation_scale=15, shrinkA=0, shrinkB=0), zorder=6)
    zx.plot([S, S], [0.33, 0.62], color=fs.INK, lw=1.2), zx.plot([S + tau] * 2, [0.4, 0.67], color=fs.INK, lw=1.2)
    zx.text(S + tau / 2, 0.14, "in flight: %.1f µs" % tau, fontsize=fs.T_BODY, color=fs.INK, ha="center", va="center", fontweight="bold")
    zx.text(S + g + 0.08, 0.14, "switch and modulator\nsettle: %.2f µs" % (g - tau), fontsize=fs.T_SMALL, color=fs.INK, ha="left", va="center", linespacing=1.25, fontweight="bold")
    zx.plot([S + tau + (g - tau) / 2, S + g + 0.04], [0.67, 0.36], color=fs.INK, lw=1.2)
    zx.set_xticks(range(20, 28)), zx.set_xticklabels(["%d µs" % v for v in range(20, 28)])
    for y, n in ((0, "station A"), (1, "station B")):
        zx.text(-0.012, y, n, transform=zx.get_yaxis_transform(), fontsize=fs.T_BODY, color=fs.INK, ha="right", va="center")
    fig.text(0.17, 0.415, "The turn, enlarged", fontsize=fs.T_BODY, fontweight="bold", color=fs.INK, ha="left", va="center")
    fs.footer(fig, "sim/twtt/revc/tdd.py; data sheets of the HMC8038 and the ADL5375", y=0.03)
    fs.save(fig, "t2_tdd_slots")


def art():
    rows = [("GPS, common view", None, (2000, 5000), "a few ns (estimate)", "o"), ("Two-way by satellite", 500, 2000, "0.5 ns; 2 ns", "p"),
            ("White Rabbit over 70 GHz radio", 2, 1000, "2 ps; 1 ns", "p"), ("Locata, ground network", 51, 200, "51 ps; 200 ps", "p"),
            ("Two-tone, software radios", 2.26, 100, "2.3 ps; 100 ps", "p"), ("White Rabbit on a cable, our test", 0.5, 16, "0.5 ps; 16 ps", "p"),
            ("This pair of cards: prediction", 0.1, 15, "0.1 ps; 5 to 15 ps", "us"), ("Six software radios", 3, 13, "3 ps; 13 ps", "p"), ("Optical two-way, frequency combs", None, (0.00032, 0.001), "femtoseconds", "p")]
    DATA["t2_state_of_art"] = [dict(name=r[0], precision_ps=r[1], accuracy_ps=r[2], label=r[3]) for r in rows]
    fig, ax = fs.chart("On paper, level with the best radio links", "dot: noise after averaging (times differ); right end of the bar: error or slow drift", evidence="published; ours predicted",
                       rect=(0.345, 0.135, 0.615, 0.70))
    ax.set_xscale("log"), ax.set_xlim(1e-4, 2e7), ax.set_ylim(len(rows) - 0.4, -0.6)
    for i, (n, p, a, lab, k) in enumerate(rows):
        us = k == "us"
        c = fs.ORANGE if us else fs.BLUE
        lo, hi = (a if p is None else (min(p, a), max(p, a)))
        if us:
            ax.axhspan(i - 0.46, i + 0.46, color=fs.ORANGE_WASH, zorder=0)
        ax.barh(i, hi - lo, left=lo, height=0.30, color=c if not us else fs.SURFACE, ec=c, lw=2.2, ls="-", zorder=3, hatch="///" if us else None)
        if p is not None:
            ax.plot([p], [i], "o", color=c, ms=14, mec=fs.SURFACE, mew=2, zorder=5)
        ax.text(hi * 1.9, i, lab, fontsize=fs.T_BODY, color=fs.INK, va="center", ha="left", fontweight="bold" if us else "normal")
        ax.text(-0.015, i, n, transform=ax.get_yaxis_transform(), fontsize=fs.T_BODY, color=fs.INK, va="center", ha="right", fontweight="bold" if us else "normal")
    ax.set_yticks([]), ax.grid(axis="y", visible=False), ax.spines["left"].set_visible(False)
    ax.set_xticks([1e-3, 1e-1, 1e1, 1e3, 1e5]), ax.set_xticks([1e-3, 1, 1e3]), ax.set_xticklabels(["1 fs", "1 ps", "1 ns"]), ax.xaxis.set_minor_locator(NullLocator())
    fs.footer(fig, "sources: docs/TIME_TRANSFER.md, section 14; our cable test: TIME_TRANSFER_OPTIONS.md; GPS: SYNCHRONIZATION.md")
    fs.save(fig, "t2_state_of_art")


if __name__ == "__main__":
    ALL = dict(precision=precision, budget=budget, clock=clock, comb=comb, slots=slots, art=art)
    for name, fn in ALL.items():
        if len(sys.argv) < 2 or name in sys.argv[1:]:
            fn()
    if len(sys.argv) < 2:
        K.dump("figures.json", DATA)
