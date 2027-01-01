#!/usr/bin/env python3
"""figs_board.py - the tutorials' slides about this board: where things are on it, what it reaches, what was
measured, and how it was checked from the idea down to the copper.

    ~/.local/micromamba/envs/em/bin/python docs/tutorials/figs_board.py [name ...]      all of them, or the ones named

Each function draws one slide with docs/figstyle.py and saves it as docs/tutorials/img/<name>.svg and .png. The
numbers are read from the repository's own results where a file holds them; each slide's footer names the source.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
import figstyle as fs                                                    # noqa: E402

plt = fs.setup()
import numpy as np                                                       # noqa: E402
from matplotlib.patches import Polygon, Rectangle                       # noqa: E402


TESTS = sum(ln.startswith("def t_") for ln in open(os.path.join(ROOT, "gateware", "bringup", "tb", "test_board.py")))        # the simulated board's tests


def J(*path):
    return json.load(open(os.path.join(ROOT, *path)))


# ---------------------------------------------------------------------------------------------------------------------
def _board(ax):
    """The top render on a slide, and two helpers: P(x, y), a place on the board (mm from its top left corner; hardware/
    CostasLink-FMC.kicad_pcb, read 2026-12-28) on the slide, and call(), a flag on a part. The render is
    docs/images/readme_render_top.png, 9.02 pixels a mm, the board's corner at pixel (61, 62)."""
    from matplotlib.patches import FancyArrowPatch
    img = plt.imread(os.path.join(ROOT, "docs", "images", "readme_render_top.png"))
    hpx, wpx = img.shape[:2]
    W = 126.0
    k = W / wpx                                     # slide units a pixel
    x0, y1 = 17.0, 62.5
    ax.imshow(img, extent=(x0, x0 + W, y1 - hpx * k, y1), zorder=1, interpolation="lanczos")
    ax.set_xlim(0, 160), ax.set_ylim(0, 90)
    mm = 9.022 * k

    def P(x, y):
        return x0 + 61 * k + mm * x, y1 - 62 * k - mm * y

    def flow(pts, color):
        xs, ys = zip(*[P(*p) for p in pts])
        ax.plot(xs[:-1], ys[:-1], color=color, lw=9, alpha=0.62, zorder=3, solid_capstyle="round", solid_joinstyle="round")
        ax.add_patch(FancyArrowPatch((xs[-2], ys[-2]), (xs[-1], ys[-1]), arrowstyle="-|>", mutation_scale=34, color=color,
                                     lw=9, alpha=0.62, shrinkA=0, shrinkB=0, zorder=3, joinstyle="round", capstyle="round"))
    flow([(166, 62.5), (124, 60.5), (34, 55.0), (22, 47.5), (12, 40)], fs.BLUE)            # receive: jack to the connector
    flow([(12, 26), (30, 9.5), (118, 6.2), (158, 6.0), (169, 6.0)], fs.AQUA)               # transmit: connector to the jack

    def call(part, name, why, top, face=1, via=None, badge=None):
        """A flag: a leader from the part straight up (top) or down to the text's row, the text beside its end.
        face: +1 the text to the right of the leader, -1 to its left. via: (y, x), an elbow at that height to that x.
        badge: a section's number, in a disc at the leader's end, the text then beside the disc."""
        px, py = P(*part)
        yn, ys = (71.3, 68.0) if top else (13.6, 10.3)
        yend = yn + 1.7 if top else ys - 1.6
        if badge:
            yend = yn - 2.8 if top else yn + 2.8
        pts = [(px, py)] + ([(px, via[0]), (via[1], via[0])] if via else [])
        lx = pts[-1][0]
        pts.append((lx, yend))
        xs, ys_ = zip(*pts)
        ax.plot(xs, ys_, color=fs.SURFACE, lw=3.6, zorder=5, solid_joinstyle="round")
        ax.plot(xs, ys_, color=fs.INK, lw=1.4, zorder=5.1, solid_joinstyle="round")
        ax.plot([px], [py], "o", color=fs.SURFACE, ms=8, mec=fs.INK, mew=1.6, zorder=6)
        ha = "left" if face > 0 else "right"
        dx = 1.4
        if badge:
            _badge(ax, lx, yn, badge)
            dx = 2.4 + 0.7 * (len(badge) - 1)
        fs.text(ax, lx + face * dx, yn, name, size=fs.T_SMALL, weight="bold", ha=ha)
        fs.text(ax, lx + face * dx, ys, why, size=fs.T_MIN, color=fs.INK2, ha=ha)
    return P, call


def _badge(ax, x, y, s):
    """The number of a tutorial's section, white in a dark disc."""
    ax.text(x, y, s, fontsize=fs.T_MIN, color=fs.SURFACE, fontweight="bold", ha="center", va="center", zorder=8,
            bbox=dict(boxstyle="round,pad=0.32,rounding_size=0.95", fc=fs.INK, ec=fs.SURFACE, lw=1.5))


def t1_07_board():
    """The top render with the signal's two crossings drawn on it."""
    fig, ax = fs.canvas("The signal crosses the board once each way",
                        "Antenna jacks at the free end, the decision at the FPGA's connector: no converter, no clock, no detour.",
                        evidence="design")
    P, call = _board(ax)
    call((9, 14), "FMC connector", "underneath: LVDS", True, face=-1)
    call((38, 22.5), "six inputs, six outputs", "detectors in, drivers out", True)
    call((123.2, 6.2), "transmit chain", "+20 dBm, 1.1 ns", True)
    call((173, 33.9), "station clock", "250 MHz, steered", True, via=(51.9, 119.0))
    call((19.5, 47.0), "nine comparators", "225 ps, 10 mm from the pins", False)
    call((145.6, 63.2), "receive chain", "2.0 dB noise, 0.9 ns", False, face=-1)
    call((164.6, 33.6), "12 V jack", "from above", False)
    call((202.2, 34.6), "T/R switch", "for one antenna", False, via=(27.2, 134.0))
    fs.pill(ax, *P(75, 57.2), "receive", size=fs.T_SMALL)
    fs.pill(ax, *P(75, 6.6), "transmit", size=fs.T_SMALL)
    fs.footer(fig, "Rev C, 213 x 68.5 mm, eight layers. Render from the board file; times from sim/aslaid and sim/concept/latency.py.")
    return fig


# ---------------------------------------------------------------------------------------------------------------------
def t3_00_board():
    """Tutorial 3 on the board: where each lesson lives. The discs carry the tutorial's section numbers."""
    fig, ax = fs.canvas("Where each lesson lives on the board",
                        "The numbers are this tutorial's sections.", evidence="design")
    P, call = _board(ax)
    call((74.0, 7.6), "50 ohm traces", "where is the current?", True, badge="9")
    call((150.3, 6.0), "the power amplifier", "heat, and the fan", True, via=(66.2, 90.0), badge="14")
    call((166.0, 6.0), "a pad on a trace", "wider: open the plane", True, via=(63.6, 124.0), badge="10")
    call((27.9, 55.7), "quick amplifiers", "why they overshoot", False, face=-1, badge="7")
    call((75.0, 58.0), "97 mm of wire", "slow to fill", False, badge="6")
    call((136.5, 62.5), "two amplifiers", "howl by their supply", False, face=1, via=(25.2, 92.0), badge="8")
    call((211.0, 34.2), "the antenna jack", "from cable to board", False, via=(27.2, 126.0), badge="12 13")
    fs.footer(fig, "The other sections are about the whole board: 1 its models, 2 its generator, 3 and 4 its levels and noise, 5 its self-test, 11 its gain.")
    return fig


# ---------------------------------------------------------------------------------------------------------------------
def t1_08_range():
    """The link budget as a curve: signal to noise at the transmitter's peak against distance, and where each grid's
    need (with 6 dB held back) is met. The budget is docs/ROOF_AND_LAB.md section 4's (44.3 dB at 1 km between two
    24 dBi dishes at +20 dBm, in 200 MHz with a 3 dB noise figure and 4 dB allowed for cables, pointing and connectors); the needs are sim/concept/snr_needed.py's, 32.1 and
    36.2 dB in the same 200 MHz for one false event an hour."""
    need = J("sim", "concept", "snr_needed.json")["grids"]
    n3, n5 = 32.1, 36.2                                  # the documents' needs: they hold from 0.6 ns of settling delay (sim/concept/NOTES.md, section 1)
    for g, n in (("3x3", n3), ("5x5", n5)):
        w = need[g]["need_corner_db"]
        assert w["strobe_1_ns"] < n < w["plain"], (g, n, w)
    RES = 6.0
    d = np.logspace(math.log10(0.05), math.log10(12), 300)
    one = 20 + 48 - 4 - (20 * math.log10(1e3) + 20 * math.log10(5.8e9) - 147.55) - (-174 + 3 + 10 * math.log10(200e6))      # 44.3 dB at 1 km
    lab = J("sim", "concept", "measured_air.json")["gain"]                       # the lab's own two grid dishes, sold as 24 dBi
    assert abs(one - 44.3) < 0.1, one
    fig, ax = fs.chart("Two small dishes carry the 3 x 3 grid for 1 to 2 km",
                       "signal to noise at the transmitter's peak, 5.8 GHz, 24 dBi dishes, the module at each dish",
                       evidence="estimated", rect=(0.085, 0.165, 0.80, 0.625))
    cases = [("module alone, +20 dBm", 0.0, fs.BLUE), ("with a +27 dBm amplifier at the dish", 7.0, fs.ORANGE)]
    ax.set_xscale("log")
    for name, gain, col in cases:
        snr = one - 20 * np.log10(d) + gain
        ax.plot(d, snr, color=col, lw=3.0, zorder=4)
        for nd in (n3, n5):
            dx = 10 ** ((one + gain - nd - RES) / 20)
            fs.dot(ax, dx, nd + RES, col, size=11)
            ax.annotate("%.1f km" % dx, (dx, nd + RES), xytext=(9, 5) if col == fs.BLUE else (8, 9), textcoords="offset points",
                        fontsize=fs.T_SMALL, color=fs.INK, fontweight="bold", ha="left",
                        va="bottom", zorder=3,
                        bbox=dict(boxstyle="round,pad=0.04", fc=fs.SURFACE, ec="none"))
    fs.refline(ax, n3 + RES, "3 x 3 grid: %.0f dB and 6 dB held back" % n3, side="left")
    fs.refline(ax, n5 + RES, "5 x 5 grid: %.0f dB and 6 dB held back" % n5, side="left")
    far = 10 ** ((one - n3 - RES) / 20)
    near = far * min(lab[k]["range_times"] for k in ("5.25", "5.75"))
    assert abs(near - 1.1) < 0.06, near
    ax.plot([near, 1.9], [n3 + RES] * 2, color=fs.BLUE, lw=11, alpha=0.35, solid_capstyle="butt", zorder=3)              # 1.9: the best of three measurements (sim/concept/NOTES.md, section 10)
    ax.annotate("with the lab's own dishes (gain measured): %.1f to 1.9 km" % near, (1.9, n3 + RES), xytext=(0, -12), textcoords="offset points", fontsize=fs.T_SMALL, color=fs.INK, ha="right", va="top", zorder=7,
                bbox=dict(boxstyle="round,pad=0.15", fc=fs.SURFACE, ec="none"))
    print("t1_08_range: needs %.2f and %.2f dB" % (n3, n5))
    ax.set_xlim(0.05, 12), ax.set_ylim(25, 75)
    ax.set_xticks([0.05, 0.1, 0.3, 1, 3, 10], ["50 m", "100 m", "300 m", "1 km", "3 km", "10 km"])
    ax.xaxis.set_minor_locator(plt.NullLocator())
    ax.set_xlabel("distance between the stations"), ax.set_ylabel("signal to noise (dB in 200 MHz)")
    fs.legend_row(fig, [(c[2], c[0]) for c in cases], y=0.825)
    fs.footer(fig, "docs/ROOF_AND_LAB.md section 4, 4 dB allowed for cables and pointing. Needs: one false event an hour, 0.6 ns to settle.")
    return fig



# ---------------------------------------------------------------------------------------------------------------------
def t2_04_stays():
    """What the two-way difference keeps: each station's own transmitter less its own receiver. The parts both trips
    share (past the T/R switch: cable, antenna, air) drop out. sim/twtt/revc/NOTES.md, findings 3 and 6."""
    fig, ax = fs.canvas("The air cancels; each card's own two delays do not",
                        "With one antenna and one carrier, the two trips share all that lies beyond each card.",
                        evidence="concept")
    from matplotlib.patches import Rectangle
    cols = [(10, 25), (38, 24), (65, 30), (98, 24), (125, 25)]             # x, width of the five columns
    yA, yB, h = 55.5, 37.5, 12.0
    ax.add_patch(Rectangle((cols[1][0] - 1.5, yB - 4.5), cols[3][0] + cols[3][1] - cols[1][0] + 3, yA + h - yB + 11.5,
                           fc=fs.PANEL, ec="none", zorder=1))
    fs.text(ax, 80, yA + h + 4.0, "the same copper and air both ways: it drops out of the difference", size=fs.T_SMALL, color=fs.INK2)
    shared = [("A's cable", "and antenna"), ("the air", "and what it reflects from"), ("B's antenna", "and cable")]
    for row, y in (("A", yA), ("B", yB)):
        for (x, w), (a, b) in zip(cols[1:4], shared):
            fs.box(ax, x, y, w, h, a, b, fc=fs.SURFACE, ec=fs.PANEL_EDGE, weight="normal", size=fs.T_SMALL)
    fs.box(ax, cols[0][0], yA, cols[0][1], h, "A's transmitter", "its delay: T", fc=fs.BLUE_WASH, ec=fs.BLUE, size=fs.T_SMALL)
    fs.box(ax, cols[4][0], yA, cols[4][1], h, "B's receiver", "its delay: R", fc=fs.BLUE_WASH, ec=fs.BLUE, size=fs.T_SMALL)
    fs.box(ax, cols[0][0], yB, cols[0][1], h, "A's receiver", "its delay: R", fc=fs.ORANGE_WASH, ec=fs.ORANGE, size=fs.T_SMALL)
    fs.box(ax, cols[4][0], yB, cols[4][1], h, "B's transmitter", "its delay: T", fc=fs.ORANGE_WASH, ec=fs.ORANGE, size=fs.T_SMALL)
    for y, d in ((yA, 1), (yB, -1)):
        for i in range(4):
            xa, xb = cols[i][0] + cols[i][1], cols[i + 1][0]
            fs.arrow(ax, (xa, y + h / 2) if d > 0 else (xb, y + h / 2), (xb, y + h / 2) if d > 0 else (xa, y + h / 2), color=fs.INK2, lw=2.2, head=12)
    fs.text(ax, 5.5, yA + h / 2, "A to B", size=fs.T_SMALL, weight="bold", ha="center", rotation=90)
    fs.text(ax, 5.5, yB + h / 2, "B to A", size=fs.T_SMALL, weight="bold", ha="center", rotation=90)
    # what is left
    fs.box(ax, 10, 11.5, 66, 17.5, None, None, fc=fs.PANEL, ec=fs.PANEL_EDGE)
    fs.text(ax, 13, 24.6, "left in the clock comparison", size=fs.T_SMALL, color=fs.INK2, ha="left")
    fs.text(ax, 13, 17.6, "½ [ (T − R) at A  −  (T − R) at B ]", size=21, weight="bold", ha="left")
    fs.text(ax, 81, 25.2, "So each card times its own transmitter and receiver.", size=fs.T_SMALL, weight="bold", ha="left")
    fs.text(ax, 81, 21.0, "Both are measured on the card, against the station clock.", size=fs.T_SMALL, color=fs.INK2, ha="left")
    fs.text(ax, 81, 15.8, "One echo also stays: on a station's own antenna cable.", size=fs.T_SMALL, weight="bold", ha="left")
    fs.text(ax, 81, 11.6, "Fixed: 1 ps on the carrier, 20 on the marks. Calibrate with it on.", size=fs.T_SMALL, color=fs.INK2, ha="left")
    fs.footer(fig, "sim/twtt/revc/audit.py: 0.3 m of antenna cable, echo 26 dB down. With two carriers, reflections in the air stay too: 5 to 15 ps indoors.")
    return fig


# ---------------------------------------------------------------------------------------------------------------------
def t2_05_selfcal():
    """Rev C's three loops by which a card measures its own delays against its station clock: the tone through the
    receiver, the transmit monitor, and the self-test loop through both. docs/REVC_PLAN.md section 2;
    sim/twtt/revc/tone.py and monitor.py for the noise."""
    fig, ax = fs.canvas("The card times its own receiver and transmitter",
                        "Three loops on the board. Two are read against the same 250 MHz station clock.", evidence="design")
    # the station clock and its comb
    fs.box(ax, 7, 37, 27, 20, "station clock", "250 MHz", fc=fs.AQUA_WASH, ec=fs.AQUA, lw=2.4)
    fs.box(ax, 44, 40.5, 23, 13, "fast gate", "50 ps edges", size=fs.T_SMALL)
    fs.arrow(ax, (34, 47), (44, 47), color=fs.AQUA, lw=2.8)
    fs.text(ax, 55.5, 36.4, "a comb: a line every 250 MHz,", size=fs.T_MIN, color=fs.INK2)
    fs.text(ax, 55.5, 32.9, "two of them on the carriers", size=fs.T_MIN, color=fs.INK2)
    # 1: the tone through the receiver (top)
    fs.box(ax, 84, 62, 30, 13, "receiver", "its radio part", size=fs.T_SMALL)
    fs.box(ax, 124, 62, 29, 13, "FPGA", "reads the tone's phase", size=fs.T_SMALL)
    fs.path(ax, [(67, 50.5), (74, 50.5), (74, 68.5), (84, 68.5)], color=fs.AQUA, lw=2.8)
    fs.arrow(ax, (114, 68.5), (124, 68.5), color=fs.AQUA, lw=2.8)
    fs.pill(ax, 30.5, 68.5, "1   the receiver's delay", fc=fs.AQUA_WASH, ec=fs.AQUA, size=fs.T_SMALL)
    fs.text(ax, 46.5, 68.5, "0.02 ps in 1 s", size=fs.T_MIN, color=fs.INK2, ha="left")
    # 2: the transmit monitor (bottom)
    fs.box(ax, 84, 19, 30, 13, "mixer", "comb line x transmitter", size=fs.T_SMALL)
    fs.box(ax, 124, 19, 29, 13, "slow converter", "reads their phase", size=fs.T_SMALL)
    fs.path(ax, [(67, 43.5), (74, 43.5), (74, 25.5), (84, 25.5)], color=fs.AQUA, lw=2.8)
    fs.arrow(ax, (114, 25.5), (124, 25.5), color=fs.ORANGE, lw=2.8)
    fs.box(ax, 84, 41.5, 30, 11, "transmitter's output", None, size=fs.T_SMALL, fc=fs.ORANGE_WASH, ec=fs.ORANGE)
    fs.arrow(ax, (99, 41.5), (99, 32), color=fs.ORANGE, lw=2.8)
    fs.pill(ax, 31.5, 25.5, "2   the transmitter's delay", fc=fs.ORANGE_WASH, ec=fs.ORANGE, size=fs.T_SMALL)
    fs.text(ax, 49.5, 25.5, "0.02 ps in 1 s", size=fs.T_MIN, color=fs.INK2, ha="left")
    # 3: the self-test loop: the transmitter into the receiver
    fs.arrow(ax, (99, 52.5), (99, 62), color=fs.INK2, lw=2.4, ls=(0, (3, 2)))
    fs.pill(ax, 134.5, 49.4, "3   transmitter into receiver", fc=fs.PANEL, ec=fs.PANEL_EDGE, size=fs.T_SMALL)
    fs.text(ax, 134.5, 44.6, "the sum of both, at the link's speed", size=fs.T_MIN, color=fs.INK2)
    fs.footer(fig, "Rev C. Noise computed: sim/twtt/revc/tone.py, monitor.py (pilots 10 % of the time). Not yet measured.")
    return fig


# ---------------------------------------------------------------------------------------------------------------------
def t2_06_stamper():
    """The time stamper as measured on a bare ZCU102 on 2026-12-26: the delay line's counts, and the stamper against a
    clock moved in 23.8 ps steps, two runs. Data: gateware/timing/nocard/data (copies of the runs' own files)."""
    a = J("gateware", "timing", "nocard", "data", "run_2026-12-26_115533.json")
    b = J("gateware", "timing", "nocard", "data", "run_2026-12-26_115740.json")
    h = np.array(a["hist0"], float)
    wps = h[h > 0] / h.sum() * 2000.0                                       # each count's width: its share of 2 ns
    e1, e2 = np.array(a["step0"]), np.array(b["step0"])
    t = np.arange(len(e1)) * 8.0 / len(e1)
    own = a["own"] + b["own"]
    fig, axs = fs.chart("The FPGA stamps an edge to 5 ps rms",
                        "A delay line in a ZCU102's logic, no card fitted. One stamp's own share: %.1f to %.1f ps rms." % (min(own), max(own)),
                        evidence="measured", rect=(0.075, 0.165, 0.885, 0.545), ncols=2, wspace=0.2)
    ax = axs[0]
    ax.bar(np.arange(len(wps)) + 0.5, wps, width=1.0, color=fs.BLUE, lw=0)
    ax.set_xlim(0, len(wps)), ax.set_ylim(0, 65)
    ax.set_xlabel("count along the delay line"), ax.set_ylabel("width of the count (ps)")
    ax.grid(axis="x", visible=False)
    fs.panel_title(ax, "The ruler: %d counts in 2 ns" % len(wps), "mean %.1f ps, the widest %.0f ps" % (wps.mean(), wps.max()))
    ax = axs[1]
    ax.plot(t, e1, color=fs.BLUE, lw=1.8)
    ax.plot(t, e2, color=fs.ORANGE, lw=1.8, ls=(0, (1, 1.6)))
    ax.set_xlim(0, 8), ax.set_ylim(-25, 25)
    ax.set_xlabel("where in 8 ns the edge falls (ns)"), ax.set_ylabel("stamp less the true time (ps)")
    fs.panel_title(ax, "Its error: %.1f ps rms" % float(np.std(e1)), "a clock stepped by 23.8 ps; two runs agree to %.1f ps" % float(np.std(e1 - e2)))
    fs.legend_row(fig, [(fs.BLUE, "first run"), (fs.ORANGE, "repeat, two minutes later", (0, (1, 1.6)))], x=0.555, y=0.835)
    fs.footer(fig, "The error repeats, so it only averages if the marks land on ever other counts: they are sent at slightly shifting times. BOARD_TEST.md")
    return fig



# ---------------------------------------------------------------------------------------------------------------------
def t3_01_ladder():
    """The models the design went through, coarse to fine, and one thing each caught. Each row's source is named in
    docs/tutorials/3_concept_to_copper.md."""
    fig, ax = fs.canvas("Six models, each catching what the last could not",
                        "From the idea down to the copper, before a board is ordered.", evidence="simulated")
    rows = [
        ("The idea", "timing and noise of the decision", "How clean the signal must be: 32 dB, or 36 for the finer grid",
         "the plan had said 30 and 34; the finer grid must also wait for it to settle"),
        ("The circuit", "levels, noise, part tolerances", "Each comparator needs a trim of its own",
         "the amplifiers' resting level differs by 21 mV from board to board"),
        ("The whole board", "every chip a model; the FPGA's real logic", "The first power-up has been rehearsed",
         "%d tests of its program; it finds %d of %d planted wiring faults" % (TESTS, J("gateware", "bringup", "tb", "faults_revC.json")["stopped"], J("gateware", "bringup", "tb", "faults_revC.json")["faults"])),
        ("The copper as laid", "makers' measured parts on the routed lines", "Two amplifiers could howl through the supply they share",
         "with a capacitor 100 times larger on that supply they cannot"),
        ("The field, in 3D", "the jack, the lines, the switch, solved in full", "The old antenna jack would reflect half the power",
         "a jack at the board's edge, with a strip of ground beside it: 1/800"),
        ("Heat", "the board as a plate, part by part", "The fan must blow across the card",
         "the power amplifier stands at a missing corner of the T-shaped board"),
    ]
    y, pitch, h = 62.5, 9.6, 7.8
    fs.text(ax, 10.5, 73.2, "the model", size=fs.T_MIN, color=fs.INK2, ha="left")
    fs.text(ax, 66, 73.2, "what it caught", size=fs.T_MIN, color=fs.INK2, ha="left")
    for i, (name, what, found, detail) in enumerate(rows):
        yy = y - i * pitch
        fs.box(ax, 8, yy, 52, h, None, None, fc=fs.BLUE_WASH, ec=fs.BLUE, lw=1.4, r=1.2)
        fs.text(ax, 10.5, yy + h * 0.66, name, size=fs.T_SMALL, weight="bold", ha="left")
        fs.text(ax, 10.5, yy + h * 0.27, what, size=fs.T_MIN, color=fs.INK2, ha="left")
        fs.arrow(ax, (60, yy + h / 2), (64.5, yy + h / 2), color=fs.INK2, lw=2.0, head=11)
        fs.text(ax, 66, yy + h * 0.66, found, size=fs.T_SMALL, weight="bold", ha="left")
        fs.text(ax, 66, yy + h * 0.27, detail, size=fs.T_MIN, color=fs.INK2, ha="left")
    ax.annotate("", (4.2, y - 4 * pitch + 0.5), (4.2, y + h - 0.5), arrowprops=dict(arrowstyle="-|>", color=fs.INK2, lw=1.8))
    fs.text(ax, 2.4, y - 2 * pitch + h / 2, "finer", size=fs.T_MIN, color=fs.INK2, rotation=90)
    fs.footer(fig, "sim/concept, sim/circuit, gateware/bringup/tb, sim/aslaid, sim/field and sim/launch, sim/thermal.py. The bench comes next.")
    return fig


# ---------------------------------------------------------------------------------------------------------------------
def t3_02_faults():
    """The planted-fault sweep of the simulated rev C board (gateware/bringup/tb/test_faults.py): where its
    single wiring faults end up. gateware/bringup/README.md, 'What it cannot show'."""
    F = J("gateware", "bringup", "tb", "faults_revC.json")
    parts = [(F["stopped"], "the bring-up program stops", fs.BLUE), (F["model_only"], "only the simulator complains", fs.BLUE_RAMP[1]),
             (F["known"], "not seen, for a written reason", fs.AXIS)]
    tot = sum(p[0] for p in parts)
    assert tot == F["faults"] and F["unknown"] == 0 and 0.73 < F["stopped"] / tot < 0.77, F
    fig, ax = fs.canvas("A wrong board is caught in three cases of four",
                        "%d wiring faults planted one at a time in the simulated board, the bring-up program run on each" % tot,
                        evidence="simulated")
    from matplotlib.patches import Rectangle
    x0, w, yb, hb = 10.0, 140.0, 44.0, 13.0
    x = x0
    for i, (n, name, col) in enumerate(parts):
        ww = w * n / tot
        ax.add_patch(Rectangle((x + 0.25, yb), ww - 0.5, hb, fc=col, ec="none", zorder=3))
        cx = x + ww / 2
        if ww > 24:
            fs.text(ax, cx, yb + hb + 8.2, "%d" % n, size=30, weight="bold")
            fs.text(ax, cx, yb + hb + 3.2, name, size=fs.T_SMALL)
        else:                                        # a narrow piece: its label below, on a leader
            lx = x0 + 0.62 * w
            ax.plot([cx, cx, lx], [yb, yb - 5.5, yb - 5.5], color=fs.INK2, lw=1.2, zorder=2)
            yy = yb - 7.2
            fs.text(ax, lx, yy - 3.0, "%d" % n, size=24, weight="bold")
            fs.text(ax, lx, yy - 7.6, name, size=fs.T_SMALL)
        x += ww
    fs.text(ax, 10, 19.0, "One fault at a time: a pin open, two neighbouring pins exchanged, a line stuck, a resistor doubled or missing.", size=fs.T_SMALL, color=fs.INK2, ha="left")
    fs.text(ax, 10, 10.2, "Not planted: the nets that the simulator does not compute, with all capacitors and 87 of the 402 resistors.", size=fs.T_SMALL, color=fs.INK2, ha="left")
    fs.text(ax, 10, 14.6, "The written reasons: mostly pull-downs that count only before the program's first word, and supply pins with a twin.", size=fs.T_SMALL, color=fs.INK2, ha="left")
    fs.footer(fig, "gateware/bringup/tb/test_faults.py on rev C, " + F["date"] + ". The models and the program share one author and the same data sheets.")
    return fig


# ---------------------------------------------------------------------------------------------------------------------
def t3_03_pipeline():
    """How the board is made: a model in Python, everything else derived from it and checked against it.
    docs/METHOD.md, docs/GATES.md; the counts are gen/build_model.py's (2026-12-28)."""
    fig, ax = fs.canvas("The board is generated, not drawn",
                        "The circuit is a model in Python. Schematic, copper and tests are made from it and checked against it.",
                        evidence="design")
    fs.box(ax, 8, 31, 34, 24, None, None, fc=fs.BLUE_WASH, ec=fs.BLUE, lw=2.4)
    fs.text(ax, 25, 48.5, "the model", size=fs.T_BODY, weight="bold")
    fs.text(ax, 25, 43.0, "1104 parts, 674 nets", size=fs.T_SMALL)
    fs.text(ax, 25, 38.6, "every pin with its kind,", size=fs.T_MIN, color=fs.INK2)
    fs.text(ax, 25, 35.2, "supply and limits", size=fs.T_MIN, color=fs.INK2)
    outs = [(59.5, "schematic", "drawn by script, read back", "through KiCad, pin by pin"),
            (40.0, "board", "placed and routed by script;", "the plotted copper against the nets"),
            (20.5, "simulated board", "each chip a model on the same", "netlist; the real gateware on it")]
    for yy, name, a, b in outs:
        fs.box(ax, 56, yy, 44, 14.5, None, None)
        fs.text(ax, 58.5, yy + 10.6, name, size=fs.T_SMALL, weight="bold", ha="left")
        fs.text(ax, 58.5, yy + 6.6, a, size=fs.T_MIN, color=fs.INK2, ha="left")
        fs.text(ax, 58.5, yy + 3.2, b, size=fs.T_MIN, color=fs.INK2, ha="left")
        fs.path(ax, [(42, 43), (49, 43), (49, yy + 7.25), (56, yy + 7.25)], color=fs.BLUE, lw=2.6)
    fs.box(ax, 112, 26, 40, 36, None, None, fc=fs.PANEL, ec=fs.PANEL_EDGE)
    fs.text(ax, 132, 56.5, "the gates", size=fs.T_BODY, weight="bold")
    for i, t in enumerate(("42 gates, a script for each", "run on a copy of the project:", "8 minutes")):
        fs.text(ax, 132, 50.0 - i * 4.6, t, size=fs.T_MIN, color=fs.INK2 if i else fs.INK)
    fs.text(ax, 132, 32.0, "one failure stops the release", size=fs.T_MIN, weight="bold")
    for yy, _, _, _ in outs:
        fs.arrow(ax, (100, yy + 7.25), (112, min(max(yy + 7.25, 30), 58)), color=fs.INK2, lw=2.0, head=11)
    fs.box(ax, 112, 7.0, 40, 12.5, "files for the factory", "Gerbers, parts list, placement", size=fs.T_SMALL)
    fs.arrow(ax, (132, 26), (132, 19.5), color=fs.INK2, lw=2.0, head=11)
    fs.text(ax, 8, 19.5, "Rules run on every pin of every net,", size=fs.T_SMALL, ha="left")
    fs.text(ax, 8, 15.5, "in every power state:", size=fs.T_SMALL, ha="left")
    fs.text(ax, 8, 10.9, "nothing to list by hand.", size=fs.T_SMALL, weight="bold", ha="left")
    fs.footer(fig, "docs/METHOD.md, docs/GATES.md. gen/ holds the model, tools/ the gates, mfg/ the release.")
    return fig


# ---------------------------------------------------------------------------------------------------------------------
def t3_04_launch():
    """The antenna jack's launch by 3D field solve: the end launch on this board against rev A's kind of through-hole
    jack. sim/field/launch_solved.npz (launch.py); sim/launch/antipad_2.6.log (launch_fmc.py: the through-hole jack,
    solved once and fitted by a shunt capacitance)."""
    z = np.load(os.path.join(ROOT, "sim", "field", "launch_solved.npz"))
    f = z["f"] / 1e9
    s11, bare = (20 * np.log10(np.abs(z[k])) for k in ("strip_s11", "bare_s11"))
    log = open(os.path.join(ROOT, "sim", "launch", "antipad_2.6.log")).read()
    rep = json.loads(log[log.rindex("\n{") + 1:])
    wcz = 2 * np.pi * f * 1e9 * rep["C_pF"] * 1e-12 * 50.0
    th = 20 * np.log10(wcz / np.sqrt(4 + wcz ** 2))
    band = (f >= 4.9) & (f <= 6.0)
    fig, ax = fs.chart("With a strip of ground at the edge, the jack reflects 1/800",
                       "reflection at the antenna jack, 3D field solve of the connector, pad, stack and vias",
                       evidence="simulated", rect=(0.085, 0.165, 0.665, 0.655))
    m = (f >= 3.0) & (f <= 8.0)
    ax.axvspan(4.9, 6.0, color=fs.PANEL, zorder=0)
    ax.plot(f[m], th[m], color=fs.ORANGE, lw=3.0)
    ax.plot(f[m], bare[m], color=fs.AQUA, lw=3.0)
    ax.plot(f[m], s11[m], color=fs.BLUE, lw=3.0)
    ax.set_xlim(3, 8), ax.set_ylim(-45, 0)
    ax.set_xlabel("frequency (GHz)"), ax.set_ylabel("reflected power (dB)")
    def db(v):
        return ("%.0f dB" % v).replace("-", "\u2212")
    fs.end_label(ax, 8, th[m][-1], "through-hole jack,\nas on the last board:\n" + db(th[band].max()), dx=10)
    fs.end_label(ax, 8, bare[m][-1], "end launch alone:\n" + db(bare[band].max()), dx=10)
    fs.end_label(ax, 8, s11[m][-1], "end launch with a strip\nof ground at the edge,\nthis board: " + db(s11[band].max()), dx=10, dy=-22)
    ax.text(5.45, -43.3, "the band, 4.9 to 6 GHz", fontsize=fs.T_MIN, color=fs.INK2, ha="center")
    fs.footer(fig, "openEMS: sim/field/launch.py, sim/launch/launch_fmc.py. Worst values in the band. Not yet measured.")
    return fig


# ---------------------------------------------------------------------------------------------------------------------
def t3_05_chains():
    """The two RF chains as laid: every part's measured S-parameters on the copper extracted from the routed board,
    against the makers' own circuits. sim/aslaid/out/cascade.json (cascade.py)."""
    d = J("sim", "aslaid", "out", "cascade.json")
    fig, axs = fs.chart("As laid, both chains keep their gain across the band",
                        "jack to demodulator, and modulator to jack: the makers' measured parts on the routed copper",
                        evidence="simulated", rect=(0.075, 0.165, 0.885, 0.52), ncols=2, wspace=0.2, sharey=True)
    for ax, key, title, pad in ((axs[0], "rx", "Receive", 3.0), (axs[1], "tx", "Transmit", 0.0)):
        r = d[key]
        f = np.array(r["f"]) / 1e9
        m = (f >= 4.5) & (f <= 6.6)
        ref = np.array(r["reference"]) - pad
        ax.axvspan(4.9, 6.0, color=fs.PANEL, zorder=0)
        ax.plot(f[m], ref[m], color=fs.ORANGE, lw=2.6, ls=(0, (5, 3)))
        ax.plot(f[m], np.array(r["aslaid"])[m], color=fs.BLUE, lw=3.0)
        ax.set_xlim(4.5, 6.6), ax.set_ylim(26, 38)
        ax.set_xticks([4.5, 5.0, 5.5, 6.0, 6.5])
        ax.set_xlabel("frequency (GHz)")
        g = float(np.interp(5.8, f, r["aslaid"]))
        short = float(np.interp(5.8, f, ref)) - g
        fs.panel_title(ax, "%s: %.0f dB at 5.8 GHz" % (title, g), "%.1f dB under the makers' circuits" % short)
    axs[0].set_ylabel("gain (dB)")
    fs.legend_row(fig, [(fs.BLUE, "as laid on this board"), (fs.ORANGE, "the makers' own circuits at the pins", (0, (5, 3)))], y=0.835)
    fs.footer(fig, "sim/aslaid/cascade.py: passives and amplifiers from their makers' S-parameter files. Band 4.9 to 6 GHz shaded.")
    return fig


# ---------------------------------------------------------------------------------------------------------------------
def t3_06_heat():
    """The board's temperature with the fan along it and across it, at 2 m/s and 25 C, everything on at 12 V, and the
    power amplifier's lead in four cases. sim/thermal.py's own plate model on the board's real outline."""
    sys.path.insert(0, os.path.join(ROOT, "sim"))
    import thermal as th
    from matplotlib.colors import LinearSegmentedColormap
    P, total, _, _ = th.dissipation(None, None)
    parts = th.board_parts(None)
    cmap = LinearSegmentedColormap.from_list("heat", ["#fdf1ea", "#f9c9ad", "#f47230", "#b8430f", "#6e2405"])
    fig = plt.figure(figsize=(fs.W_IN, fs.H_IN))
    q = parts["U770"]
    x, y = (q[0] + q[1]) / 2, (q[2] + q[3]) / 2
    lead, hottest = {}, {}                                                      # C at 25 C air; the warmest air in which the lead stays within 85 C
    for across in (False, True):
        for v in (2.0, 3.0):
            T, _ = th.solve(P, parts, v, 25.0, across)
            lead[(across, v)] = {r[0]: r for r in th.junctions(T, P, parts)}["U770"][4]
            T40, _ = th.solve(P, parts, v, 40.0, across)
            at40 = {r[0]: r for r in th.junctions(T40, P, parts)}["U770"][4]
            hottest[(across, v)] = 25.0 + 15.0 * (85.0 - lead[(across, v)]) / (at40 - lead[(across, v)])
            if v == 2.0:
                ax = fig.add_axes([0.05, 0.155 if across else 0.49, 0.50, 0.27])
                im = ax.imshow(np.where(th.INSIDE, T, np.nan), extent=(0, th.W, th.H, 0), cmap=cmap, vmin=30, vmax=90,
                               interpolation="bilinear", aspect="equal")
                ax.axis("off")
                ax.plot([x], [y], "o", ms=14, mfc="none", mec=fs.INK, mew=2.0)
                ax.annotate("power amplifier", (x, y), xytext=(46, 3), textcoords="offset points", fontsize=fs.T_MIN,
                            color=fs.INK, ha="left", va="center", annotation_clip=False)
                # where the air comes from, drawn on the plate's empty edge
                for q in ((20, 34, 48) if not across else (40, 84, 128)):
                    a, b = ((-13, q), (-1.5, q)) if not across else ((q, th.H + 12), (q, th.H + 1.5))
                    ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>,head_width=0.45,head_length=0.7", color=fs.BLUE, lw=3.0, shrinkA=0, shrinkB=0), annotation_clip=False)
                ax.text(0, -3.5, "Air %s the card, 2 m/s" % ("across" if across else "along"), fontsize=fs.T_BODY,
                        fontweight="bold", color=fs.INK, ha="left", va="bottom")
    fs._head(fig, "The fan must blow across the card, not along it",
             "Everything on, %.0f W, in air at 25 °C. Across at 2 m/s, the amplifier stays within its limit in air up to %.0f °C." % (sum(P.values()), hottest[(True, 2.0)]), "simulated")
    cax = fig.add_axes([0.572, 0.2, 0.011, 0.5])
    cb = fig.colorbar(im, cax=cax)
    cb.ax.set_title("°C", fontsize=fs.T_MIN, color=fs.INK2, pad=8)
    cb.ax.tick_params(labelsize=fs.T_MIN, colors=fs.INK2, length=0)
    cb.outline.set_visible(False)
    # the amplifier's lead in the four cases
    ax = fig.add_axes([0.745, 0.2, 0.2, 0.5])
    names = ["along, 2 m/s", "along, 3 m/s", "across, 2 m/s", "across, 3 m/s"]
    vals = [lead[(False, 2.0)], lead[(False, 3.0)], lead[(True, 2.0)], lead[(True, 3.0)]]
    yy = np.arange(4)[::-1]
    ax.barh(yy, vals, height=0.56, color=fs.BLUE, lw=0)
    for yv, v in zip(yy, vals):
        ax.text(min(v, 86.0) - 4.5, yv, "%.0f °C" % v, fontsize=fs.T_SMALL, color="white", fontweight="bold", ha="right", va="center")
    ax.set_yticks(yy, names)
    ax.tick_params(axis="y", labelsize=fs.T_SMALL, labelcolor=fs.INK)
    ax.set_xlim(25, 95), ax.set_ylim(-0.6, 3.6)
    ax.set_xticks([25, 50, 75])
    ax.set_xlabel("°C")
    ax.grid(axis="y", visible=False)
    ax.axvline(85, color=fs.INK2, lw=1.5, ls=(0, (6, 4)))
    ax.text(85, 3.62, "limit 85 °C", fontsize=fs.T_MIN, color=fs.INK2, ha="center", va="bottom")
    ax.set_title("The amplifier's lead", fontsize=fs.T_BODY, fontweight="bold", color=fs.INK, loc="left", pad=34, x=-0.62)
    print("t3_06_heat:", {k: round(float(v), 1) for k, v in lead.items()}, "the warmest air:", {k: round(float(v), 1) for k, v in hottest.items()})
    fs.footer(fig, "sim/thermal.py: the board as a plate with its real outline, each part's own heat. Not yet measured.")
    return fig


def t3_08_edge():
    """The received edge, 10 to 90 %, of the last board and of this one: models without and with the copper of their baseband wires, and the bench
    (sim/concept/edge.json; the measurement is rev A's BRINGUP_LOG 4.85)."""
    e = J("sim", "concept", "edge.json")
    a, b = e["rev_a"], e["rev_c"]
    laid = {h: [a["as laid, %s, %g pF on the PYNQ" % (x, h)]["rise"] for x in "IQ"] for h in (5, 10, 20)}
    rows = [("its model", a["its own model"]["rise"], None, fs.ORANGE), ("measured", 11.5, 15.8, fs.INK2), ("the model, with its wires", sum(laid[10]) / 2, None, fs.ORANGE),
            ("the model, with its wires ", b["as built"]["rise"], None, fs.BLUE),
            ("and five times the stray capacitance", b["stress: five times every stray capacitance"]["rise"], None, fs.BLUE)]
    fig, ax = fs.chart("The last board's wiring explains its slow edge", "how long a received step takes from 10 to 90 %, at the comparators", evidence="computed",
                       rect=(0.36, 0.17, 0.575, 0.60))
    yy = [6.0, 5.0, 4.0, 2.0, 1.0]
    for y, (name, lo, hi, col) in zip(yy, rows):
        if hi is None:
            ax.barh(y, lo, height=0.62, color=col, lw=0)
            ax.text(lo + 0.25, y, "%.1f ns" % lo, fontsize=fs.T_BODY, color=fs.INK, va="center", ha="left")
        else:                                                               # a range: from its least to its most
            ax.barh(y, hi - lo, left=lo, height=0.62, color=col, lw=0)
            ax.text(hi + 0.25, y, "%.1f to %.1f ns" % (lo, hi), fontsize=fs.T_BODY, color=fs.INK, va="center", ha="left")
        ax.text(-0.35, y, name.strip(), fontsize=fs.T_BODY, color=fs.INK, va="center", ha="right")
    for y, name in ((7.0, "The last board"), (3.0, "This board")):
        ax.text(-0.35, y, name, fontsize=fs.T_BODY, fontweight="bold", color=fs.INK, va="center", ha="right")
    ax.set_xlim(0, 20.5), ax.set_ylim(0.45, 7.45)
    ax.set_yticks([]), ax.set_xticks([0, 5, 10, 15]), ax.set_xlabel("ns")
    ax.grid(axis="y", visible=False), ax.spines["left"].set_visible(False)
    print("t3_08_edge:", [(r[0], r[1], r[2]) for r in rows])
    fs.footer(fig, "Only the grey bar is measured. The FPGA board's own part is taken as 10 pF; with 5 to 20 pF: %.0f to %.0f ns (sim/concept/edge.py)." % (min(laid[5]), max(laid[20])))
    return fig


def t1_09_copper():
    """Rev C's routed copper with the fast path's nets and the 50 ohm lines drawn over it (docs/readme_figures.py's
    fastpath, on the T outline and in the slides' style). Lengths and delays: hardware/checks/fastpath_lengths.json."""
    import re
    from matplotlib.collections import LineCollection, PolyCollection
    sys.path.insert(0, os.path.join(ROOT, "docs"))
    sys.path.insert(0, os.path.join(ROOT, "sim", "aslaid"))
    sys.path.insert(0, os.path.join(ROOT, "gen"))
    import readme_figures as RF
    import geom as G
    import netclass as NC
    B = G.load(RF._generator_frame())
    D = J("hardware", "checks", "fastpath_lengths.json")

    def worst(key, pat=None):
        rows = [r for r in D[key] if pat is None or re.match(pat, r["net"])]
        r = max(rows, key=lambda q: q["ps"])
        return r.get("mm"), r["ps"]

    iq, eight, two = worst("demodulator to baseband amplifiers"), worst("FMC transmit pairs into the drive network", max(D["transmit pairs, connector to divider"], key=lambda q: q["ps"])["net"]), \
        worst("drive network into the modulator")      # the pair whose whole way is the longest, so that the labels add up to the legend
    rx_ps = sum(worst(key)[1] for key in ("demodulator's pins to their 22 ohm", "baseband amplifiers to their output resistors",
                                          "output resistors to the comparators", "window comparators to the FMC (LVDS)")) \
        + iq[1] + worst("demodulator to baseband amplifiers", r"^[IQ]_IN")[1]
    tx_ps = worst("transmit pairs, connector to divider")[1] + worst("drive network into the modulator", r"^BB")[1]
    fig, ax = fs.canvas("This card's share of the copper: %.1f ns, laid before all else" % ((rx_ps + tx_ps) / 1000),
                        "Rev C as routed. The fast path's pairs go down first, end to end; everything else goes round them.", "design")
    k, x0, y1 = 0.70, 5.0, 73.5                            # units a mm; the board's corner (0, 0) on the slide

    def P(x, y):
        return x0 + k * x, y1 - k * y

    out = [(0, 0), (168, 0), (168, 13.5), (213, 13.5), (213, 55.0), (168, 55.0), (168, 68.5), (0, 68.5)]
    ax.add_patch(Polygon([P(*q) for q in out], closed=True, fc="#f6f7f8", ec=fs.AXIS, lw=1.5, zorder=0))
    ax.add_collection(PolyCollection([[P(*q) for q in G.pad_poly(p, n=8)] for p in B["pad"]], facecolors="#dcdfe3", edgecolors="none", zorder=1))
    rx = re.compile(r"^DEM_[IQ](HI|LO)(_S)?$|^[IQ]_(IN|OUT|AMP)[PN]$|^[IQ]W\d_[PN]$|^SGN_I_[PN]$")
    tx = re.compile(r"^TX[IQ]\d_[PN]$|^BB[IQ][PN]$|^TX[IQ]_J[PN]$")
    rf = set(NC.RF_NETS) | {"TR_ANT_JACK", "TR_TX_JACK", "TR_RX_JACK", "TR_C", "TR_R", "TR_T"}
    kinds = {"o": [], "r": [], "t": [], "f": []}
    for (xa, ya, xb, yb, w, L, n) in B["seg"]:
        kinds["r" if rx.match(n) else "t" if tx.match(n) else "f" if n in rf else "o"].append([P(xa, ya), P(xb, yb)])
    ax.add_collection(LineCollection(kinds["o"], linewidths=0.45, colors="#cfd3d8", zorder=2, capstyle="round"))
    ax.add_collection(LineCollection(kinds["f"], linewidths=2.6, colors=fs.INK2, zorder=3, capstyle="round"))
    ax.add_collection(LineCollection(kinds["r"], linewidths=2.2, colors=fs.BLUE, zorder=4, capstyle="round"))
    ax.add_collection(LineCollection(kinds["t"], linewidths=2.2, colors=fs.AQUA, zorder=4, capstyle="round"))
    fx = [q["x"] for q in B["pad"] if q["ref"] == "J101"]
    fy = [q["y"] for q in B["pad"] if q["ref"] == "J101"]
    ax.add_patch(Rectangle(P(min(fx) - 1.0, max(fy) + 1.0), k * (max(fx) - min(fx) + 2.0), k * (max(fy) - min(fy) + 2.0), fc="none", ec=fs.INK2, lw=1.4,
                           ls=(0, (4, 3)), zorder=5))                             # the FMC connector's pins, on the back
    ax.plot(*zip(P(8.9, max(fy) + 1.0), P(8.9, 70.3)), color=fs.INK2, lw=1.2, zorder=5)

    def lab(x, y, t, ha="center", va="center", back=True):
        u, v = P(x, y)
        ax.text(u, v, t, fontsize=fs.T_MIN, color=fs.INK, ha=ha, va=va, zorder=8, linespacing=1.25,
                bbox=dict(boxstyle="round,pad=0.25", fc="#ffffffe6", ec="none") if back else None)

    lab(1.0, 72.5, "FMC connector, on the back: 10 mm from the comparators", ha="left", va="center", back=False)
    lab(33.5, 17.6, "eight pairs, no via; on the\nslowest way %.0f mm: %.2f ns" % (eight[0], eight[1] / 1000), ha="left")
    lab(90.0, 6.0, "two summed pairs, %.0f mm: %.2f ns" % (two[0], two[1] / 1000))
    lab(123.0, 16.5, "modulator")
    lab(41.0, 44.0, "nine comparators, two amplifiers", ha="left")
    lab(84.0, 52.3, "I and Q between planes, %.0f mm: %.2f ns" % (iq[0], iq[1] / 1000))
    lab(122.0, 49.5, "demodulator", va="bottom")
    lab(171.0, 6.0, "TX jack", ha="left", back=False)
    lab(171.0, 62.5, "RX jack", ha="left", back=False)
    lab(200.0, 58.8, "T/R switch", back=False)
    fs.legend_row(fig, [(fs.BLUE, "receive, demodulator to connector: %.1f ns" % (rx_ps / 1000), "line"),
                        (fs.AQUA, "transmit, connector to modulator: %.1f ns" % (tx_ps / 1000), "line"),
                        (fs.INK2, "50 ohm lines", "line")], y=0.115, size=fs.T_SMALL)
    fs.footer(fig, "hardware/CostasLink-FMC.kicad_pcb, all layers. Lengths and delays, vias counted: hardware/checks/fastpath_lengths.json.")
    print("copper: rx %d ps, tx %d ps" % (rx_ps, tx_ps))
    return fig


def t3_07_field():
    """|E| at 5.8 GHz in the end launch, from the 3D solve's own dump (build/el_field8, sim/launch/endlaunch.py --dump): the
    side cut through the pin's axis and the plane just over the top copper. Metal is drawn grey. The dump is of the launch
    without layer 2's strip at the edge."""
    from matplotlib.colors import LinearSegmentedColormap
    sys.path.insert(0, os.path.join(ROOT, "docs"))
    sys.path.insert(0, os.path.join(ROOT, "sim", "launch"))
    sys.path.insert(0, os.path.join(ROOT, "gen"))
    import readme_figures as RF
    import endlaunch as E
    import launch_geom as LG
    d = os.path.join(ROOT, "build", "el_field8")
    cmap = LinearSegmentedColormap.from_list("field", ["#ffffff"] + fs.BLUE_RAMP)
    METAL = dict(facecolor="#b4b8be", edgecolor=fs.INK, linewidth=1.0, zorder=3)
    fig = plt.figure(figsize=(fs.W_IN, fs.H_IN))
    fs._head(fig, "Where the wave leaves the cable and takes to the board",
             "electric field at 5.8 GHz in the antenna jack's end launch, solved in 3D; metal in grey", "simulated")
    X0, X1, ZL, YL = -3.0, 8.3, (-0.6, 3.9), (-3.0, 3.0)
    zc = E.Z_F + E.PIN_D / 2
    ri, ro = E.COAX["d_inner"] / 2, E.COAX["d_outer"] / 2
    g_pad = E.PITCH - (E.PAD_W + E.GPAD_W) / 2
    wide = 0.40                                             # each panel's width, of the slide's
    lab = dict(fontsize=fs.T_MIN, color=fs.INK, zorder=4, bbox=dict(boxstyle="round,pad=0.18", facecolor="#ffffffd8", edgecolor="none"))
    for i, (name, title, lim) in enumerate((("E_xz", "From the side, through the pin", ZL), ("E_xy", "From above, just over the top copper", YL))):
        h = wide * (lim[1] - lim[0]) / (X1 - X0) * fs.W_IN / fs.H_IN
        ax = fig.add_axes([0.065 + i * 0.46, 0.735 - h, wide, h])
        u, v, an, bn, m = RF._plane(os.path.join(d, name + ".h5"))
        if m.shape != (len(u), len(v)):
            m = m.T
        db = 20 * np.log10(np.maximum(m / m.max(), 1e-6))
        U, V = np.meshgrid(u, v, indexing="ij")
        pc = ax.pcolormesh(U, V, db, cmap=cmap, vmin=-40, vmax=0, shading="gouraud", rasterized=True, zorder=1)
        ax.set_aspect("equal"), ax.grid(False)
        ax.set_xlim(X0, X1), ax.set_ylim(*lim)
        ax.set_xticks([-2, 0, 2, 4, 6, 8]), ax.set_xlabel("mm from the board's edge")
        ax.set_yticks([0, 2] if name == "E_xz" else [-2, 0, 2]), ax.set_ylabel("mm")
        ax.axvline(0, color=fs.INK2, lw=1.2, ls=(0, (4, 3)), zorder=2)
        ax.text(0.0, 1.03, title, transform=ax.transAxes, fontsize=fs.T_BODY, fontweight="bold", color=fs.INK, ha="left", va="bottom")
        if name == "E_xz":
            ax.add_patch(Rectangle((u.min(), zc - ri), -u.min(), 2 * ri, **METAL))
            ax.add_patch(Rectangle((-0.05, E.Z_F), E.PIN_LEN + 0.05, E.PIN_D, **METAL))
            for z0 in (zc + ro, zc - ro):
                ax.plot([u.min(), 0], [z0, z0], color=fs.INK, lw=1.2, zorder=3)
            for _, z in E.LF.PLANES:
                ax.plot([E.PAD_LEN, u.max()], [z, z], color=fs.INK, lw=1.0, zorder=3)
            ax.plot([0.0, u.max()], [E.Z_F, E.Z_F], color=fs.INK, lw=1.8, zorder=3)
            ax.plot([0.3, u.max()], [E.Z_B, E.Z_B], color=fs.INK, lw=1.2, zorder=3)
            ax.text(-1.5, zc, "cable's pin", ha="center", va="center", **lab)
            ax.text(1.9, zc, "pin on its pad", ha="center", va="center", **lab)
            ax.text(2.1, 0.62, "inner planes cut away", ha="center", va="center", **lab)
            ax.text(6.3, 3.2, "the board's line", ha="center", va="center", **lab)
            ax.annotate("", (6.3, E.Z_F + 0.12), (6.3, 2.85), arrowprops=dict(arrowstyle="-", color=fs.INK2, lw=1.2), zorder=4)
        else:
            hw0, hw1 = E.PAD_W / 2 + g_pad, E.LINE_W / 2 + E.LINE_GAP
            x2, x3, xe = E.PAD_LEN, E.PAD_LEN + LG.TAPER, u.max()
            ax.add_patch(Polygon([(0, -E.PAD_W / 2), (x2, -E.PAD_W / 2), (x3, -E.LINE_W / 2), (xe, -E.LINE_W / 2),
                                  (xe, E.LINE_W / 2), (x3, E.LINE_W / 2), (x2, E.PAD_W / 2), (0, E.PAD_W / 2)], **METAL))
            for sy in (-1, 1):
                ax.plot([0.3, x2, x3, xe], [sy * hw0, sy * hw0, sy * hw1, sy * hw1], color=fs.INK, lw=1.2, zorder=3)
            ax.text(2.1, 0, "pad", ha="center", va="center", **lab)
            ax.text(6.3, -1.35, "50 ohm line", ha="center", va="center", **lab)
            ax.text(2.1, 2.52, "ground on the top layer", ha="center", va="center", **lab)
    cax = fig.add_axes([0.952, 0.40, 0.011, 0.30])
    cb = fig.colorbar(pc, cax=cax)
    cb.ax.set_title("dB", fontsize=fs.T_MIN, color=fs.INK2, pad=8)
    cb.ax.tick_params(labelsize=fs.T_MIN, colors=fs.INK2, length=0)
    cb.set_ticks([-40, -30, -20, -10, 0])
    cb.outline.set_visible(False)
    fig.text(0.065, 0.205, "Under the wide pad all six inner planes are cut away, so its field runs %.2f mm down to the bottom layer." % (E.Z_F - E.Z_B),
             fontsize=fs.T_SMALL, color=fs.INK, ha="left")
    fig.text(0.065, 0.158, "Past the pad the first plane returns, %.2f mm under a %.2f mm line. Here 2 %% of the power returns." % (E.Z_F - E.LF.PLANES[0][1], E.LINE_W),
             fontsize=fs.T_SMALL, color=fs.INK, ha="left")
    fs.footer(fig, "openEMS, the first version. The final one has a strip of ground at the edge, and 1/800 returns. sim/launch/endlaunch.py --dump")
    return fig


ALL = [t1_07_board, t3_00_board, t1_09_copper, t1_08_range, t2_04_stays, t2_05_selfcal, t2_06_stamper, t3_01_ladder, t3_02_faults,
       t3_03_pipeline, t3_08_edge, t3_04_launch, t3_05_chains, t3_07_field, t3_06_heat]

if __name__ == "__main__":
    want = sys.argv[1:]
    for f in ALL:
        if not want or f.__name__ in want:
            fs.save(f(), f.__name__)
