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


def J(*path):
    return json.load(open(os.path.join(ROOT, *path)))


# ---------------------------------------------------------------------------------------------------------------------
def t1_07_board():
    """The top render with the signal's two crossings drawn on it. Positions are the board's own, in mm from its top
    left corner (hardware/CostasLink-FMC.kicad_pcb, read 2026-12-28); the render is docs/images/readme_render_top.png,
    9.02 pixels a mm, the board's corner at pixel (61, 62)."""
    from matplotlib.patches import FancyArrowPatch
    fig, ax = fs.canvas("The signal crosses the board once each way",
                        "Antenna jacks at the free end, the decision at the FPGA's connector: no converter, no clock, no detour.",
                        evidence="design")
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
    flow([(12, 26), (30, 9.5), (118, 6.2), (158, 6.0), (169, 6.0)], fs.ORANGE)             # transmit: connector to the jack

    def call(part, name, why, top, face=1, via=None):
        """A flag: a leader from the part straight up (top) or down to the text's row, the text beside its end.
        face: +1 the text to the right of the leader, -1 to its left. via: (y, x), an elbow at that height to that x."""
        px, py = P(*part)
        yn, ys = (71.3, 68.0) if top else (13.6, 10.3)
        yend = yn + 1.7 if top else ys - 1.6
        pts = [(px, py)] + ([(px, via[0]), (via[1], via[0])] if via else [])
        lx = pts[-1][0]
        pts.append((lx, yend))
        xs, ys_ = zip(*pts)
        ax.plot(xs, ys_, color=fs.SURFACE, lw=3.6, zorder=5, solid_joinstyle="round")
        ax.plot(xs, ys_, color=fs.INK, lw=1.4, zorder=5.1, solid_joinstyle="round")
        ax.plot([px], [py], "o", color=fs.SURFACE, ms=8, mec=fs.INK, mew=1.6, zorder=6)
        ha = "left" if face > 0 else "right"
        fs.text(ax, lx + face * 1.4, yn, name, size=fs.T_SMALL, weight="bold", ha=ha)
        fs.text(ax, lx + face * 1.4, ys, why, size=fs.T_MIN, color=fs.INK2, ha=ha)

    call((9, 14), "FMC connector", "underneath: LVDS", True, face=-1)
    call((38, 22.5), "six inputs, six outputs", "detectors in, drivers out", True)
    call((123.2, 6.2), "transmit chain", "+20 dBm, 1.1 ns", True)
    call((173, 33.9), "station clock", "250 MHz, steered", True, via=(51.9, 119.0))
    call((19.5, 47.0), "nine comparators", "225 ps, 10 mm from the pins", False)
    call((145.6, 63.2), "receive chain", "2.3 dB noise, 0.9 ns", False, face=-1)
    call((164.6, 33.6), "12 V jack", "from above", False)
    call((202.2, 34.6), "T/R switch", "for one antenna", False, via=(27.2, 134.0))
    fs.pill(ax, *P(75, 57.2), "receive", size=fs.T_SMALL)
    fs.pill(ax, *P(75, 6.6), "transmit", size=fs.T_SMALL)
    fs.footer(fig, "Rev C, 213 x 68.5 mm, eight layers. Render from the board file; times from sim/aslaid and sim/concept/latency.py.")
    return fig


# ---------------------------------------------------------------------------------------------------------------------
def t1_08_range():
    """The link budget as a curve: signal to noise at the transmitter's peak against distance, and where each grid's
    need (with 6 dB held back) is met. The budget is docs/ROOF_AND_LAB.md section 4's (45 dB at 1 km between two
    24 dBi dishes at +20 dBm, in 200 MHz with a 3 dB noise figure); the needs are sim/concept/snr_needed.py's, 32.1 and
    36.2 dB in the same 200 MHz for one false event an hour."""
    need = J("sim", "concept", "snr_needed.json") if os.path.exists(os.path.join(ROOT, "sim", "concept", "snr_needed.json")) else None
    n3, n5 = 32.1, 36.2
    if need:
        try:
            n3, n5 = (need["grids"][g]["need_corner_db"]["plain"] for g in ("3x3", "5x5"))
        except (KeyError, TypeError):
            pass
    RES = 6.0
    d = np.logspace(math.log10(0.05), math.log10(12), 300)
    fig, ax = fs.chart("Two small dishes carry the 3 x 3 grid for 2 km",
                       "signal to noise at the transmitter's peak, 5.8 GHz, 24 dBi dishes, the module at each dish",
                       evidence="estimated", rect=(0.085, 0.165, 0.80, 0.625))
    cases = [("module alone, +20 dBm", 0.7, 0.0, fs.BLUE), ("with a +27 dBm amplifier at the dish", 0.7, 7.0, fs.ORANGE)]
    ax.set_xscale("log")
    for name, cable, gain, col in cases:
        snr = 45.0 - 20 * np.log10(d) - cable + gain
        ax.plot(d, snr, color=col, lw=3.0, zorder=4)
        for nd in (n3, n5):
            dx = 10 ** ((45.0 - cable + gain - nd - RES) / 20)
            fs.dot(ax, dx, nd + RES, col, size=11)
            low = col == fs.BLUE                     # the lower line's labels under it, the upper line's over it
            ax.annotate("%.1f km" % dx, (dx, nd + RES), xytext=(-8, -9) if low else (8, 9), textcoords="offset points",
                        fontsize=fs.T_SMALL, color=fs.INK, fontweight="bold", ha="right" if low else "left",
                        va="top" if low else "bottom", zorder=7,
                        bbox=dict(boxstyle="round,pad=0.15", fc=fs.SURFACE, ec="none"))
    fs.refline(ax, n3 + RES, "3 x 3 grid: %.0f dB and 6 dB held back" % n3, side="left")
    fs.refline(ax, n5 + RES, "5 x 5 grid: %.0f dB and 6 dB held back" % n5, side="left")
    print("t1_08_range: needs %.2f and %.2f dB" % (n3, n5))
    ax.set_xlim(0.05, 12), ax.set_ylim(25, 75)
    ax.set_xticks([0.05, 0.1, 0.3, 1, 3, 10], ["50 m", "100 m", "300 m", "1 km", "3 km", "10 km"])
    ax.xaxis.set_minor_locator(plt.NullLocator())
    ax.set_xlabel("distance between the stations"), ax.set_ylabel("signal to noise (dB in 200 MHz)")
    fs.legend_row(fig, [(c[3], c[0]) for c in cases], y=0.825)
    fs.footer(fig, "Budget: docs/ROOF_AND_LAB.md section 4. Needs: one false event an hour, sim/concept/snr_needed.py. Not yet measured.")
    return fig



# ---------------------------------------------------------------------------------------------------------------------
def t2_04_stays():
    """What the two-way difference keeps: each station's own transmitter less its own receiver. The parts both trips
    share (past the T/R switch: cable, antenna, air) drop out. sim/twtt/revc/NOTES.md, findings 3 and 6."""
    fig, ax = fs.canvas("The air cancels; each card's own two delays do not",
                        "With one antenna and one carrier, the two trips share everything beyond the T/R switch.",
                        evidence="concept")
    from matplotlib.patches import Rectangle
    cols = [(10, 25), (38, 24), (65, 30), (98, 24), (125, 25)]             # x, width of the five columns
    yA, yB, h = 55.5, 37.5, 12.0
    ax.add_patch(Rectangle((cols[1][0] - 1.5, yB - 4.5), cols[3][0] + cols[3][1] - cols[1][0] + 3, yA + h - yB + 11.5,
                           fc=fs.PANEL, ec="none", zorder=1))
    fs.text(ax, 80, yA + h + 4.0, "the same copper and air both ways: it drops out of the difference", size=fs.T_SMALL, color=fs.INK2)
    shared = [("A's switch,", "cable, antenna"), ("the air", "and what it reflects from"), ("B's antenna,", "cable, switch")]
    for row, y in (("A", yA), ("B", yB)):
        for (x, w), (a, b) in zip(cols[1:4], shared):
            fs.box(ax, x, y, w, h, a, b, fc=fs.SURFACE, ec=fs.PANEL_EDGE, weight="normal", size=fs.T_SMALL)
    fs.box(ax, cols[0][0], yA, cols[0][1], h, "A's transmitter", "its delay: T", fc=fs.ORANGE_WASH, ec=fs.ORANGE, size=fs.T_SMALL)
    fs.box(ax, cols[4][0], yA, cols[4][1], h, "B's receiver", "its delay: R", fc=fs.BLUE_WASH, ec=fs.BLUE, size=fs.T_SMALL)
    fs.box(ax, cols[0][0], yB, cols[0][1], h, "A's receiver", "its delay: R", fc=fs.BLUE_WASH, ec=fs.BLUE, size=fs.T_SMALL)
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
    fs.text(ax, 81, 21.0, "Both are measured against the station clock: next slide.", size=fs.T_SMALL, color=fs.INK2, ha="left")
    fs.text(ax, 81, 15.8, "One echo also stays: on a station's own antenna cable.", size=fs.T_SMALL, weight="bold", ha="left")
    fs.text(ax, 81, 11.6, "About 1 ps on the carrier, fixed: calibrate with the antennas on.", size=fs.T_SMALL, color=fs.INK2, ha="left")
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
    fs.box(ax, 7, 37, 27, 20, "station clock", "250 MHz", fc=fs.BLUE_WASH, ec=fs.BLUE, lw=2.4)
    fs.box(ax, 44, 40.5, 23, 13, "fast gate", "50 ps edges", size=fs.T_SMALL)
    fs.arrow(ax, (34, 47), (44, 47), color=fs.BLUE, lw=2.8)
    fs.text(ax, 55.5, 36.4, "a comb: a line every 250 MHz,", size=fs.T_MIN, color=fs.INK2)
    fs.text(ax, 55.5, 32.9, "two of them on the carriers", size=fs.T_MIN, color=fs.INK2)
    # 1: the tone through the receiver (top)
    fs.box(ax, 84, 62, 30, 13, "receiver", "antenna jack to FPGA", size=fs.T_SMALL)
    fs.box(ax, 124, 62, 29, 13, "FPGA", "reads the tone's phase", size=fs.T_SMALL)
    fs.path(ax, [(67, 50.5), (74, 50.5), (74, 68.5), (84, 68.5)], color=fs.BLUE, lw=2.8)
    fs.arrow(ax, (114, 68.5), (124, 68.5), color=fs.BLUE, lw=2.8)
    fs.pill(ax, 30.5, 68.5, "1   the receiver's delay", fc=fs.BLUE_WASH, ec=fs.BLUE, size=fs.T_SMALL)
    fs.text(ax, 46.5, 68.5, "0.02 ps in 1 s", size=fs.T_MIN, color=fs.INK2, ha="left")
    # 2: the transmit monitor (bottom)
    fs.box(ax, 84, 19, 30, 13, "mixer", "comb line x transmitter", size=fs.T_SMALL)
    fs.box(ax, 124, 19, 29, 13, "slow converter", "reads their phase", size=fs.T_SMALL)
    fs.path(ax, [(67, 43.5), (74, 43.5), (74, 25.5), (84, 25.5)], color=fs.BLUE, lw=2.8)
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
    ax.set_xlabel("where in the 8 ns tick the edge falls (ns)"), ax.set_ylabel("stamp less the true time (ps)")
    fs.panel_title(ax, "Its error: %.1f ps rms" % float(np.std(e1)), "a clock stepped by 23.8 ps; two runs agree to %.1f ps" % float(np.std(e1 - e2)))
    fs.legend_row(fig, [(fs.BLUE, "first run"), (fs.ORANGE, "repeat, two minutes later", (0, (1, 1.6)))], x=0.555, y=0.835)
    fs.footer(fig, "gateware/timing/nocard/BOARD_TEST.md, 2026-12-26. The stepped clock is the chip's own: part of this error is that ruler's.")
    return fig



# ---------------------------------------------------------------------------------------------------------------------
def t3_01_ladder():
    """The models the design went through, coarse to fine, and one thing each caught. Each row's source is named in
    docs/tutorials/3_concept_to_copper.md."""
    fig, ax = fs.canvas("Six models, each catching what the last could not",
                        "From the idea down to the copper, before a board is ordered.", evidence="simulated")
    rows = [
        ("The idea", "timing and noise of the decision", "The grids need 32 and 36 dB of signal to noise",
         "the documents said 30 and 34; the 5 x 5 grid also needs a settle delay"),
        ("The circuit", "levels, noise, part tolerances", "Every comparator must be trimmed by itself",
         "the legs' common level differs by 21 mV from board to board"),
        ("The whole board", "every chip a model; the real gateware", "The bring-up program runs before a board exists",
         "42 tests; it stops on 1478 of 2045 faults planted in the wiring"),
        ("The copper as laid", "makers' measured parts on the routed lines", "32 dB of receive gain, 34 dB of transmit",
         "1.5 dB or less under the makers' circuits at 5.8 GHz, 2.6 dB at the worst"),
        ("The field, in 3D", "the jack, the lines, the switch, solved in full", "An end launch replaces the through-hole jack",
         "29 dB of return loss, where rev A's kind of jack reflects half the power"),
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
    ax.annotate("", (4.2, y - 5 * pitch + 0.5), (4.2, y + h - 0.5), arrowprops=dict(arrowstyle="-|>", color=fs.INK2, lw=1.8))
    fs.text(ax, 2.4, y - 2.5 * pitch + h / 2, "finer", size=fs.T_MIN, color=fs.INK2, rotation=90)
    fs.footer(fig, "sim/concept, sim/circuit, gateware/bringup/tb, sim/aslaid, sim/field and sim/launch, sim/thermal.py. The bench comes next.")
    return fig


# ---------------------------------------------------------------------------------------------------------------------
def t3_02_faults():
    """The planted-fault sweep of the simulated rev C board (gateware/bringup/tb/test_faults.py, 2026-12-26): where
    2045 single wiring faults end up. gateware/bringup/README.md, 'What it cannot show'."""
    parts = [(1478, "the bring-up program stops", fs.BLUE), (41, "only the simulator complains", fs.BLUE_RAMP[1]),
             (429, "not seen, for a written reason", fs.AXIS), (97, "not seen, reason unknown", fs.ORANGE)]
    tot = sum(p[0] for p in parts)
    fig, ax = fs.canvas("A wrong board is caught in seven cases of ten",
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
            lx = {1: x0 + 0.62 * w, 3: x0 + 0.915 * w}[i]
            ax.plot([cx, cx, lx], [yb, yb - 5.5, yb - 5.5], color=fs.INK2, lw=1.2, zorder=2)
            yy = yb - 7.2
            fs.text(ax, lx, yy - 3.0, "%d" % n, size=24, weight="bold")
            fs.text(ax, lx, yy - 7.6, name, size=fs.T_SMALL)
        x += ww
    fs.text(ax, 10, 15.6, "One fault at a time: a pin open, two neighbouring pins exchanged, a line stuck, a resistor doubled or missing.", size=fs.T_SMALL, color=fs.INK2, ha="left")
    fs.text(ax, 10, 11.2, "The written reasons: mostly pull-downs that count only before the program's first word, and supply pins with a twin.", size=fs.T_SMALL, color=fs.INK2, ha="left")
    fs.footer(fig, "gateware/bringup/tb/test_faults.py on rev C, 2026-12-26. The models and the program share one author and the same data sheets.")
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
    fs.text(ax, 25, 43.0, "1105 parts, 674 nets", size=fs.T_SMALL)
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
    for i, t in enumerate(("35 gates, a script for each", "run on a copy of the project:", "17 minutes")):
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
    fig, ax = fs.chart("An end launch reflects 1/800 of the power, not half",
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
    fs.end_label(ax, 8, th[m][-1], "through-hole jack,\nas on rev A: " + db(th[band].max()), dx=10)
    fs.end_label(ax, 8, bare[m][-1], "end launch alone:\n" + db(bare[band].max()), dx=10)
    fs.end_label(ax, 8, s11[m][-1], "end launch with a strip\nof ground at the edge,\nas built: " + db(s11[band].max()), dx=10, dy=-22)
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
    P, total, _ = th.dissipation(None, None)
    parts = th.board_parts(None)
    cmap = LinearSegmentedColormap.from_list("heat", ["#fdf1ea", "#f9c9ad", "#f47230", "#b8430f", "#6e2405"])
    fig = plt.figure(figsize=(fs.W_IN, fs.H_IN))
    fs._head(fig, "The fan must blow across the card, not along it",
             "air at 25 °C, everything on: %.0f W. The power amplifier's lead may reach 85 °C." % sum(P.values()), "simulated")
    q = parts["U770"]
    x, y = (q[0] + q[1]) / 2, (q[2] + q[3]) / 2
    lead = {}
    for across in (False, True):
        for v in (2.0, 3.0):
            T, _ = th.solve(P, parts, v, 25.0, across)
            lead[(across, v)] = {r[0]: r for r in th.junctions(T, P, parts)}["U770"][4]
            if v == 2.0:
                ax = fig.add_axes([0.05, 0.155 if across else 0.49, 0.50, 0.27])
                im = ax.imshow(np.where(th.INSIDE, T, np.nan), extent=(0, th.W, th.H, 0), cmap=cmap, vmin=30, vmax=90,
                               interpolation="bilinear", aspect="equal")
                ax.axis("off")
                ax.plot([x], [y], "o", ms=14, mfc="none", mec=fs.INK, mew=2.0)
                ax.annotate("power amplifier", (x, y), xytext=(46, 3), textcoords="offset points", fontsize=fs.T_MIN,
                            color=fs.INK, ha="left", va="center", annotation_clip=False)
                ax.text(0, -3.5, "Air %s the card, 2 m/s" % ("across" if across else "along"), fontsize=fs.T_BODY,
                        fontweight="bold", color=fs.INK, ha="left", va="bottom")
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
        ax.text(v - 4.5, yv, "%.0f °C" % v, fontsize=fs.T_SMALL, color="white", fontweight="bold", ha="right", va="center")
    ax.set_yticks(yy, names)
    ax.tick_params(axis="y", labelsize=fs.T_SMALL, labelcolor=fs.INK)
    ax.set_xlim(25, 95), ax.set_ylim(-0.6, 3.6)
    ax.set_xticks([25, 50, 75])
    ax.set_xlabel("°C")
    ax.grid(axis="y", visible=False)
    ax.axvline(85, color=fs.INK2, lw=1.5, ls=(0, (6, 4)))
    ax.text(85, 3.62, "limit 85 °C", fontsize=fs.T_MIN, color=fs.INK2, ha="center", va="bottom")
    ax.set_title("The amplifier's lead", fontsize=fs.T_BODY, fontweight="bold", color=fs.INK, loc="left", pad=34, x=-0.62)
    print("t3_06_heat:", {k: round(float(v), 1) for k, v in lead.items()})
    fs.footer(fig, "sim/thermal.py: the board as a plate with its real outline, each part's own heat. Not yet measured.")
    return fig


ALL = [t1_07_board, t1_08_range, t2_04_stays, t2_05_selfcal, t2_06_stamper, t3_01_ladder, t3_02_faults,
       t3_03_pipeline, t3_04_launch, t3_05_chains, t3_06_heat]

if __name__ == "__main__":
    want = sys.argv[1:]
    for f in ALL:
        if not want or f.__name__ in want:
            fs.save(f(), f.__name__)
