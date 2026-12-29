#!/usr/bin/env python3
"""figs_method.py - the tutorials' drawings (not plots of data): the method in general, then this card.

    ~/.local/micromamba/envs/em/bin/python docs/tutorials/figs_method.py [name ...]      all of them, or the ones named

Each function draws one slide with docs/figstyle.py and saves it as docs/tutorials/img/<name>.svg and .png.
The numbers on them are the documents' own; each slide's footer says where they come from.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
import figstyle as fs                                                    # noqa: E402

plt = fs.setup()
C_NS_CM = 29.98                                                          # light, cm per ns


# ---------------------------------------------------------------------------------------------------------------------
def t1_00_map():
    """The whole link on one slide: the far station's message through this card and back, the tutorial's section numbers on the parts, and the same way as a
    time line to scale. Times: sim/concept/latency.json (its typical column)."""
    fig, ax = fs.canvas("The whole way: a message in, the answer out",
                        "The numbers are this tutorial's sections. Below, the same way as time, to scale.", evidence="estimated")
    from matplotlib.patches import Rectangle
    J = json.load(open(os.path.join(ROOT, "sim", "concept", "latency.json")))
    L = {r[0]: r[2] for r in J["legs"]}
    k = list(L)
    rx = J["copper_ns"]["rx"]                                             # of the way in, the copper ahead of the comparators
    B, W, A, AW, S, SW = fs.BLUE, fs.BLUE_WASH, fs.AQUA, fs.AQUA_WASH, fs.ORANGE, fs.ORANGE_WASH

    def badge(x, y, s):
        ax.text(x, y, s, fontsize=fs.T_MIN, color=fs.SURFACE, fontweight="bold", ha="center", va="center", zorder=8,
                bbox=dict(boxstyle="round,pad=0.32,rounding_size=0.95", fc=fs.INK, ec=fs.SURFACE, lw=1.5))

    def part(x, y, w, h, t, sub, fc, ec, n=None):
        fs.box(ax, x, y, w, h, t, sub, fc=fc, ec=ec, lw=2.0, size=fs.T_SMALL, subsize=fs.T_MIN)
        if n:
            badge(x + w - 1.5, y + h, n)
    # this card: the FPGA on the left, transmit above, receive below, as on the board
    ax.add_patch(Rectangle((24.5, 29.0), 74.5, 46.0, fc=fs.PANEL, ec="none", zorder=0))
    fs.text(ax, 61.8, 52.0, "this card", size=fs.T_BODY, weight="bold")
    yt, yr, h = 60.0, 32.0, 12.0
    part(4.5, yr, 17.5, yt + h - yr, None, None, SW, S)
    badge(20.5, yt + h, "11")
    fs.text(ax, 13.2, 57.5, "FPGA", size=fs.T_BODY, weight="bold")
    fs.text(ax, 13.2, 49.3, "a table:\nmessage in,\nanswer out", size=fs.T_MIN, color=fs.INK2, linespacing=1.25)
    top = [(27.0, 19.5, "resistors", "8 wires, a point", "4"), (52.0, 19.5, "modulator", "onto the wave", "4"), (77.0, 19.5, "amplifiers", "to 100 mW", None)]
    bot = [(27.0, 19.5, "comparators", "which window?", "9"), (52.0, 19.5, "amplifiers", "to a volt", None), (77.0, 19.5, "demodulator", "off the wave", "6")]
    for x, w, t, sub, n in top:
        part(x, yt, w, h, t, sub, AW, A, n)
    for x, w, t, sub, n in bot:
        part(x, yr, w, h, t, sub, W, B, n)
    for xa, xb in ((22.0, 27.0), (46.5, 52.0), (71.5, 77.0)):
        fs.arrow(ax, (xa, yt + h / 2), (xb, yt + h / 2), color=A, lw=2.8)
        fs.arrow(ax, (xb, yr + h / 2), (xa, yr + h / 2), color=B, lw=2.8)
    # the carriers: made on the card, kept in step
    fs.box(ax, 76.0, 47.6, 21.5, 8.8, "own carrier", None, fc=fs.SURFACE, ec=fs.PANEL_EDGE, size=fs.T_SMALL)
    badge(94.0, 56.4, "7 8")
    fs.arrow(ax, (86.7, 47.6), (86.7, yr + h), color=fs.INK2, lw=1.8, head=11)
    fs.arrow(ax, (76.0, 52.0), (66.0, yt), color=fs.INK2, lw=1.8, head=11)
    # the air
    import numpy as np
    for y, col, d in ((yt + h / 2, A, 1), (yr + h / 2, B, -1)):
        x = np.linspace(104.0, 123.0, 400)
        env = np.where((x - 104.0) / 19.0 < 0.5, 1.0, 0.45) if d < 0 else np.where((x - 104.0) / 19.0 > 0.5, 1.0, 0.45)
        ax.plot(x, y + 2.6 * env * np.sin(2 * np.pi * (x - 104.0) / 2.1), color=col, lw=2.0, zorder=3)
        fs.arrow(ax, (99.0, y), (103.0, y), color=col, lw=2.8, head=12) if d > 0 else fs.arrow(ax, (103.0, y), (97.0, y), color=col, lw=2.8, head=12)
        fs.arrow(ax, (124.0, y), (130.0, y), color=col, lw=2.8, head=12) if d > 0 else fs.arrow(ax, (130.0, y), (124.0, y), color=col, lw=2.8, head=12)
    fs.text(ax, 113.5, 54.8, "the air", size=fs.T_BODY, weight="bold")
    fs.text(ax, 113.5, 49.2, "a message is 6 m\nof 5.8 GHz wave", size=fs.T_MIN, color=fs.INK2, linespacing=1.25)
    badge(121.5, 57.0, "5")
    # the far station
    fs.box(ax, 130.0, yr, 25.0, yt + h - yr, None, None, fc=fs.PANEL, ec=fs.INK2, lw=1.8)
    fs.text(ax, 142.5, 52.0, "far station", size=fs.T_BODY, weight="bold")
    fs.text(ax, 142.5, yt + h / 2, "hears\nthe answer", size=fs.T_MIN, color=fs.INK2, linespacing=1.2)
    fs.text(ax, 142.5, yr + h / 2, "sends\na message", size=fs.T_MIN, color=fs.INK2, linespacing=1.2)
    badge(153.5, yt + h, "1 2")
    # time, to scale: the legs in the order in which they happen, in six colours' worth of parts
    legs = [("radio in", L[k[0]], W, B), ("wires", rx, fs.SURFACE, fs.INK2), ("edge climbs", L[k[1]], W, B), ("", L[k[2]], B, B), ("wires", L[k[3]] - rx + L[k[4]] / 2, fs.SURFACE, fs.INK2), ("the FPGA's table", L[k[5]], SW, S),
            ("wires", L[k[4]] / 2 + L[k[6]], fs.SURFACE, fs.INK2), ("", L[k[7]], A, A), ("radio out", L[k[8]], AW, A)]
    tot = sum(q[1] for q in legs)
    x0, u, y, hh = 6.0, 148.0 / tot, 13.2, 6.6
    x = x0
    for name, t, fc, ec in legs:
        ax.add_patch(Rectangle((x, y), u * t, hh, fc=fc, ec=ec, lw=1.8, zorder=3))
        if name:
            fs.text(ax, x + u * t / 2, y + hh / 2, name, size=fs.T_MIN)
        fs.text(ax, x + u * t / 2, y - 2.2, "%.1f" % t, size=fs.T_MIN, color=fs.INK2)
        x += u * t
    fs.text(ax, x0, y + hh + 2.8, "the message's front at the receive jack", size=fs.T_MIN, ha="left", weight="bold")
    fs.text(ax, x0 + 148.0, y + hh + 2.8, "%.1f ns later: the answer's front at the transmit jack" % tot, size=fs.T_MIN, ha="right", weight="bold")
    badge(x0 + 148.0 - 66.0, y + hh + 3.0, "12 13")
    fs.footer(fig, "ns, typical; 10 to 15 with every part at its limit. Dark: the comparator, 0.2, and the resistors, 0.4. sim/concept/latency.py")
    fs.save(fig, "t1_00_map")


# ---------------------------------------------------------------------------------------------------------------------
def t1_01_race():
    """A space-time diagram of position verification on a line: what the prover's delay lets an impostor do."""
    fig, ax = fs.canvas("Position verification is a race against light",
                        "The verifiers time the answers. Every nanosecond the prover's electronics take is room for an impostor.",
                        evidence="concept")
    x1, xp, x2 = 22.0, 62.0, 102.0                   # verifier 1, the prover, verifier 2
    y0, s = 18.5, 0.46                               # the challenges leave at y0; a light line climbs s per unit of x
    ya = y0 + (xp - x1) * s                          # they meet at the prover
    tau = 11.0                                       # its delay, drawn large
    half = tau / s / 2                               # c tau / 2 in x
    ytop = ya + tau + (xp - x1) * s
    # the band an impostor can stand in
    from matplotlib.patches import Rectangle
    ax.add_patch(Rectangle((xp - half, y0 - 1), 2 * half, ytop - y0 + 4, fc=fs.ORANGE_WASH, ec="none", zorder=1))
    for x, name, sub in ((x1, "verifier 1", None), (xp, "prover", None), (x2, "verifier 2", None)):
        ax.plot([x, x], [y0 - 1, ytop + 3], color=fs.AXIS, lw=1.6, zorder=2)
        fs.text(ax, x, y0 - 4.2, name, size=fs.T_BODY, weight="bold")
    # the challenges in, the answers out
    for xv in (x1, x2):
        fs.arrow(ax, (xv, y0), (xp, ya), color=fs.BLUE, lw=3.0, head=16)
        fs.arrow(ax, (xp, ya + tau), (xv, ytop), color=fs.BLUE, lw=3.0, head=16)
    fs.dot(ax, xp, ya, fs.BLUE, size=10)
    fs.dot(ax, xp, ya + tau, fs.BLUE, size=10)
    import math
    rot = math.degrees(math.atan(s))                 # the canvas is 160 x 90 on a 16:9 slide: one unit is square
    for sx, xv in ((1, x1), (-1, x2)):
        xm = xv + sx * 11.0
        fs.text(ax, xm, y0 + 11.0 * s + 2.6, "challenge", size=fs.T_SMALL, rotation=sx * rot)
        fs.text(ax, xm, ytop - 11.0 * s - 2.8, "answer", size=fs.T_SMALL, rotation=-sx * rot)
    # tau
    ax.plot([xp, xp], [ya, ya + tau], color=fs.BLUE, lw=5, solid_capstyle="butt", zorder=4)
    ax.annotate("", (xp + 15.5, ya + tau), (xp + 15.5, ya), arrowprops=dict(arrowstyle="<->", color=fs.INK, lw=1.6))
    ax.plot([xp + 1, xp + 17], [ya, ya], color=fs.INK2, lw=1.0, zorder=3)
    ax.plot([xp + 1, xp + 17], [ya + tau, ya + tau], color=fs.INK2, lw=1.0, zorder=3)
    fs.text(ax, xp + 17.5, ya + tau / 2, "τ, the prover's\nown delay", size=fs.T_SMALL, ha="left", linespacing=1.2)
    # the impostor at the band's edge: it has both challenges later, but is nearer to verifier 1
    xi = xp - half
    yi = ya + half * s                               # verifier 2's challenge reaches it here
    ax.plot([xp, xi], [ya, yi], color=fs.ORANGE, lw=2.5, ls=(0, (5, 3)), zorder=4)
    ax.plot([xi, xp], [yi, ya + tau], color=fs.ORANGE, lw=2.5, ls=(0, (5, 3)), zorder=4)
    fs.dot(ax, xi, yi, fs.ORANGE, size=11)
    fs.text(ax, xi - 2.2, yi, "an impostor here\nhas both challenges\nonly later, yet can\nanswer in time",
            size=fs.T_MIN, ha="right", linespacing=1.2)
    # the band's width
    yb = ytop + 6.0
    ax.annotate("", (xp + half, yb), (xp - half, yb), arrowprops=dict(arrowstyle="<->", color=fs.INK, lw=1.6))
    fs.text(ax, xp, yb + 3.0, "± c τ / 2", size=fs.T_BODY, weight="bold")
    # axes' names
    ax.annotate("", (x1 - 9, ytop + 3), (x1 - 9, y0 - 1), arrowprops=dict(arrowstyle="-|>", color=fs.INK2, lw=1.4))
    fs.text(ax, x1 - 11.5, (y0 + ytop) / 2, "time", size=fs.T_MIN, color=fs.INK2, rotation=90)
    fs.text(ax, (x1 + x2) / 2, y0 - 8.6, "position along the line between the verifiers", size=fs.T_MIN, color=fs.INK2)
    # what it means in metres
    bx, bw = 116.0, 37.5
    fs.text(ax, bx, 72.5, "What a delay costs", size=fs.T_BODY, weight="bold", ha="left")
    rows = [("1 ns", "± 15 cm", "light: 30 cm, there and back"),
            ("12 ns", "± 1.8 m", "this card (estimate)"),
            ("25 ns", "± 3.7 m", "its predecessor (measured)"),
            ("100 ns", "± 15 m", "13 m of coax, there and back")]
    y = 63.5
    for a, b, why in rows:
        fs.box(ax, bx, y - 5.8, bw, 11.6, fc=fs.PANEL, ec=fs.PANEL_EDGE, lw=1.0)
        fs.text(ax, bx + 3, y + 2.0, a, size=fs.T_BODY, weight="bold", ha="left")
        fs.text(ax, bx + bw - 3, y + 2.0, b, size=fs.T_BODY, weight="bold", ha="right")
        fs.text(ax, bx + 3, y - 2.6, why, size=fs.T_MIN, color=fs.INK2, ha="left")
        y -= 13.4
    fs.footer(fig, "One dimension, signals at the speed of light. The card's 12 ns is an estimate: none is built yet. "
                   "Coax: 3.9 ns/m (foam).")
    fs.save(fig, "t1_01_race")


# ---------------------------------------------------------------------------------------------------------------------
def t1_02_station():
    """The prover's loop: what happens between the challenge arriving and the answer leaving, and which parts of it
    are this card."""
    fig, ax = fs.canvas("The radio is two short legs of the prover's loop",
                        "Challenge in, basis set, photon measured, answer out. The optics take longer than the card.",
                        evidence="estimated")
    from matplotlib.patches import Rectangle
    yb, h = 42.0, 18.0
    W = fs.BLUE_WASH
    items = [                                             # x, w, title, sub, ours?, time
        (9.0, 24.0, "this card", "radio in, decide,\ntrigger out", True, "10 to 14 ns"),
        (43.0, 24.0, "Pockels cell", "driver and crystal\nset the basis", False, "25 to 55 ns"),
        (77.0, 24.0, "photon detector", "click A, click B\nor none", False, "10 to 60 ns"),
        (111.0, 24.0, "this card", "detector in,\nanswer by radio", True, "about 9 ns"),
    ]
    for x, w, t, sub, ours, ns in items:
        fs.box(ax, x, yb, w, h, fc=W if ours else fs.SURFACE, ec=fs.BLUE if ours else fs.PANEL_EDGE,
               lw=2.2 if ours else 1.6)
        fs.text(ax, x + w / 2, yb + h - 4.6, t, weight="bold")
        fs.text(ax, x + w / 2, yb + 6.2, sub, size=fs.T_MIN, color=fs.INK2, linespacing=1.2)
        fs.pill(ax, x + w / 2, yb - 5.0, ns, fc=W if ours else fs.PANEL, ec=fs.BLUE if ours else fs.PANEL_EDGE)
    ym = yb + h / 2
    for a, b, word, col, ls in ((33.0, 43.0, "trigger", fs.INK2, "-"), (67.0, 77.0, "photon", fs.ORANGE, "-"),
                                (101.0, 111.0, "click", fs.INK2, "-")):
        fs.arrow(ax, (a, ym), (b, ym), color=col, lw=2.8, label=word, label_dy=2.6)
    # the radio in and out, the photon in
    fs.arrow(ax, (2.0, ym), (9.0, ym), color=fs.BLUE, lw=3.2)
    fs.text(ax, 2.0, yb + h + 5.0, "challenges\nby radio", size=fs.T_MIN, ha="left", linespacing=1.2)
    fs.arrow(ax, (135.0, ym), (142.0, ym), color=fs.BLUE, lw=3.2)
    fs.text(ax, 142.0, yb + h + 5.0, "answer\nby radio", size=fs.T_MIN, ha="right", linespacing=1.2)
    xc = 43.0 + 12.0
    fs.arrow(ax, (xc, yb + h + 9.0), (xc, yb + h), color=fs.ORANGE, lw=2.8)
    fs.text(ax, xc + 2.0, yb + h + 6.2, "the photon, sent by a verifier", size=fs.T_MIN, ha="left")
    # the least each can take, to one scale
    y0, sc, x = 15.0, 1.45, 9.0                           # units per ns
    fs.text(ax, 9.0, y0 + 9.4, "The least each can take, to scale", size=fs.T_SMALL, weight="bold", ha="left")
    for name, ns, ours in (("card", 10.0, True), ("Pockels cell", 25.0, False), ("detector", 10.0, False),
                           ("card", 9.0, True), ("2 m of cable, twice", 15.4, False)):
        ax.add_patch(Rectangle((x + 0.25, y0), ns * sc - 0.5, 4.8, fc=fs.BLUE if ours else fs.AXIS, ec="none"))
        if name:
            fs.text(ax, x + ns * sc / 2, y0 - 2.7, name, size=fs.T_MIN, color=fs.INK2)
        x += ns * sc
    fs.text(ax, x + 2.0, y0 + 2.4, "69 ns: ± 10 m", size=fs.T_BODY, weight="bold", ha="left")
    fs.footer(fig, "Estimates: docs/EXPERIMENT_SETUP.md section 1. The cell and the detector are the largest unknowns; "
                   "foam coax is 3.9 ns/m.")
    fs.save(fig, "t1_02_station")


def t1_03_clockless():
    """Why a sampled radio is slow, and what this card does instead."""
    fig, ax = fs.canvas("No clock in the answer's path",
                        "A sampled radio waits for its converter and its registers. Comparators and look-up tables do not wait.",
                        evidence="estimated")
    from matplotlib.patches import Rectangle
    ya, yb, h = 59.0, 38.5, 11.0
    fs.text(ax, 8.0, ya + h + 2.8, "A sampled radio", size=fs.T_SMALL, weight="bold", ha="left")
    fs.text(ax, 8.0, yb + h + 2.8, "This card", size=fs.T_SMALL, weight="bold", ha="left")
    A = [("mixer", None), ("ADC", "9 clocks"), ("registers", "a clock each"), ("DAC", "more clocks"), ("mixer", None)]
    x, w, gap = 8.0, 24.0, 6.0
    for i, (t, sub) in enumerate(A):
        clk = sub is not None
        fs.box(ax, x, ya, w, h, t, sub, fc=fs.ORANGE_WASH if clk else fs.SURFACE, ec=fs.ORANGE if clk else fs.PANEL_EDGE)
        if i < len(A) - 1:
            fs.arrow(ax, (x + w, ya + h / 2), (x + w + gap, ya + h / 2), color=fs.INK2)
        x += w + gap
    B = [("mixer", None), ("amplifiers", "1 ns edge"), ("comparators", "0.23 ns"), ("FPGA logic", "3.0 to 3.4 ns"),
         ("resistors", "0.4 ns"), ("mixer", None)]
    x, w2 = 8.0, 20.0
    gap2 = (5 * 24.0 + 4 * 6.0 - 6 * w2) / 5
    for i, (t, sub) in enumerate(B):
        fast = sub is not None
        fs.box(ax, x, yb, w2, h, t, sub, fc=fs.BLUE_WASH if fast else fs.SURFACE, ec=fs.BLUE if fast else fs.PANEL_EDGE)
        if i < len(B) - 1:
            fs.arrow(ax, (x + w2, yb + h / 2), (x + w2 + gap2, yb + h / 2), color=fs.BLUE if 0 < i < 4 else fs.INK2)
        x += w2 + gap2
    fs.text(ax, 8.0 + 2.5 * (w2 + gap2) + w2 / 2, yb - 2.8,
            "Each part answers as soon as its input has changed: no clock on the way", size=fs.T_MIN, color=fs.INK2)
    # receive to transmit, to one scale
    y, sc, x0 = 29.0, 0.5, 58.0                           # units per ns
    fs.text(ax, 8.0, y + 1.5, "Receive to transmit, to scale", size=fs.T_SMALL, weight="bold", ha="left")
    r = fig.canvas.get_renderer()
    rows = [("an ADC's pipeline alone", 112.0, 112.0, fs.ORANGE, "112 ns", "data sheet: 9 clocks, 80 MS/s"),
            ("an FPGA's serial ports, in and out", 32.0, 42.0, fs.ORANGE, "32 to 42 ns", "measured on a ZCU102"),
            ("this card's predecessor", 20.4, 25.0, fs.BLUE_RAMP[2], "20 to 25 ns", "measured"),
            ("this card", 11.9, 13.0, fs.BLUE, "12 to 13 ns", "estimated")]
    for name, lo, hi, col, val, how in rows:
        y -= 4.7
        fs.text(ax, x0 - 2.0, y + 1.5, name, size=fs.T_MIN, ha="right")
        ax.add_patch(Rectangle((x0, y), hi * sc, 3.0, fc=col, ec="none"))
        t = fs.text(ax, x0 + hi * sc + 1.5, y + 1.5, val, size=fs.T_MIN, weight="bold", ha="left")
        x1 = t.get_window_extent(r).transformed(ax.transData.inverted()).x1
        fs.text(ax, x1 + 1.5, y + 1.5, how, size=fs.T_MIN, color=fs.INK2, ha="left")
    fs.footer(fig, "ADC: this card's own AD9251, used for its loops only. Serial ports: "
                   "the predecessor's docs/TRANSCEIVER_LATENCY.md.")
    fs.save(fig, "t1_03_clockless")


def t1_04_grid():
    """The message: one step on the I/Q plane from an idle carrier, sliced by window comparators."""
    import numpy as np
    fig, axs = fs.chart("A message is one step on the I/Q plane",
                        "The transmitter idles on its carrier. A message steps to another point and back; comparators see which.",
                        evidence="concept", ncols=2, rect=(0.07, 0.165, 0.88, 0.60), wspace=0.28)
    a, b = axs
    # the plane
    a.set_aspect("equal")
    for v in (-0.5, 0.5, 1.5, 2.5):
        a.axvline(v, color=fs.INK2, lw=1.3, ls=(0, (6, 4)), zorder=1.5)
    for v in (-1.5, -0.5, 0.5, 1.5):
        a.axhline(v, color=fs.INK2, lw=1.3, ls=(0, (6, 4)), zorder=1.5)
    for i in range(-1, 4):
        for q in range(-2, 3):
            inner = 0 <= i <= 2 and -1 <= q <= 1
            if (i, q) == (1, 0):
                continue
            a.plot([i], [q], "o", ms=12 if inner else 8, color=fs.ORANGE if inner else fs.AXIS, mec=fs.SURFACE, mew=2,
                   zorder=4)
    a.plot([1], [0], "o", ms=16, color=fs.BLUE, mec=fs.SURFACE, mew=2, zorder=5)
    a.plot([0], [0], "+", ms=14, color=fs.INK, mew=2, zorder=3)
    a.annotate("", (2, 1), (1, 0), arrowprops=dict(arrowstyle="-|>", color=fs.INK, lw=2.2, shrinkA=9, shrinkB=8,
                                                   mutation_scale=16))
    a.set_xlim(-1.75, 3.75)
    a.set_ylim(-2.6, 2.6)
    a.set_xticks(range(-1, 4))
    a.set_yticks(range(-2, 3))
    a.grid(False)
    a.set_xlabel("I, in steps of the grid")
    a.set_ylabel("Q")
    fs.legend_row(fig, [(fs.BLUE, "idle: the bare carrier", "dot"), (fs.ORANGE, "the 8 messages of the 3 x 3 grid", "dot"),
                        (fs.AXIS, "5 x 5 grid: 24", "dot"), (fs.INK2, "comparators' thresholds", (0, (3, 2)))],
                  y=0.815, size=fs.T_MIN)
    # one axis against time
    t = np.linspace(-6, 34, 801)

    def edge(t0):
        return 0.5 * (1 + np.tanh((t - t0) / 0.75))
    y = 1 + edge(0) - edge(20)
    b.plot(t, y, color=fs.ORANGE, zorder=4)
    b.plot(t[t < -1.5], y[t < -1.5], color=fs.BLUE, zorder=4.1)
    b.plot(t[t > 21.5], y[t > 21.5], color=fs.BLUE, zorder=4.1)
    fs.refline(b, 1.5, "threshold", side="right")
    fs.refline(b, 0.5, "threshold", side="right")
    fs.dot(b, 0.0, 1.5, fs.INK, size=10)
    b.annotate("decided here,\non the edge", (0.0, 1.5), xytext=(4.5, 1.16), fontsize=fs.T_SMALL, color=fs.INK,
               ha="left", va="center", linespacing=1.2,
               arrowprops=dict(arrowstyle="-", color=fs.INK2, lw=1.2, shrinkB=7))
    b.annotate("", (20, 2.22), (0, 2.22), arrowprops=dict(arrowstyle="<->", color=fs.INK, lw=1.5))
    b.text(10, 2.29, "20 ns", fontsize=fs.T_SMALL, ha="center", va="bottom", color=fs.INK)
    b.text(-5.6, 1.08, "idle", fontsize=fs.T_SMALL, ha="left", va="bottom", color=fs.INK)
    b.text(10, 2.06, "message", fontsize=fs.T_SMALL, ha="center", va="bottom", color=fs.INK)
    b.set_xlim(-6, 34)
    b.set_ylim(0.2, 2.6)
    b.set_yticks([0.5, 1, 1.5, 2, 2.5])
    b.set_xlabel("time (ns)")
    b.set_ylabel("received I, in steps")
    fs.footer(fig, "Four comparators an axis, at ±0.5 and ±1.5 steps from the idle (PLAN.md 3.4). The edge here is drawn, "
                   "not simulated.")
    fs.save(fig, "t1_04_grid")


def t1_05_card():
    """This card's fast paths: radio in to the FPGA, the FPGA to radio out, and the jacks for detectors and triggers. Transmit above and receive below, as on the board."""
    fig, ax = fs.canvas("Every fast signal goes straight to the FPGA's pins",
                        "Comparators in, resistors out, look-up tables between. Loops and settings run beside the path.",
                        evidence="estimated")
    B, W = fs.BLUE, fs.BLUE_WASH
    # the FPGA and the connector
    fs.box(ax, 5.0, 13.0, 21.0, 61.0, fc=fs.PANEL, ec=fs.INK2, lw=1.8)
    fs.text(ax, 15.5, 54.0, "FPGA", size=fs.T_BODY + 3, weight="bold")
    fs.text(ax, 15.5, 43.5, "look-up tables,\nno flip-flop\nin the path", size=fs.T_MIN, color=fs.INK2, linespacing=1.25)
    fs.pill(ax, 15.5, 31.5, "3.0 to 3.4 ns", fc=fs.SURFACE, ec=fs.INK2)
    fs.text(ax, 15.5, 20.0, "1.5 ns of wire\neach way to\nthe connector", size=fs.T_MIN, color=fs.INK2, linespacing=1.2)
    fs.box(ax, 28.0, 13.0, 5.0, 61.0, fc="#e9ebee", ec=fs.INK2, lw=1.4, r=1.2)
    fs.text(ax, 30.5, 43.5, "FMC connector", size=fs.T_MIN, rotation=90, weight="bold")

    def row(y, h, cells, to_fpga, col=B, wash=W):
        """cells from the FPGA's side outward: (x, w, title, sub)."""
        prev = 33.0
        for x, w, t, sub in cells:
            fs.box(ax, x, y, w, h, t, sub, fc=wash, ec=col, lw=2.0, size=fs.T_SMALL, subsize=fs.T_MIN)
            a, b = ((x, y + h / 2), (prev, y + h / 2)) if to_fpga else ((prev, y + h / 2), (x, y + h / 2))
            fs.arrow(ax, a, b, color=col, lw=2.8)
            prev = x + w
        return prev
    # receive: jack ... comparators -> FPGA
    row(13.0, 13.0, [(37.0, 28.0, "window comparators", "4 an axis, 0.23 ns"), (69.0, 21.0, "amplifiers", "1 ns edge"),
                     (94.0, 24.0, "I/Q demodulator", "mixes down"), (122.0, 21.0, "amplifiers", "0.9 ns of radio"),
                     (147.0, 9.0, "RX", "jack")], True)
    # transmit: FPGA -> resistors ... jack
    row(61.0, 13.0, [(37.0, 28.0, "resistor network", "5 levels, 0.4 ns"), (69.0, 21.0, "I/Q modulator", "onto the carrier"),
                     (94.0, 49.0, "attenuator, driver, power amplifier", "1.1 ns of radio, 100 mW"), (147.0, 9.0, "TX", "jack")], False, fs.AQUA, fs.AQUA_WASH)
    # the optics' jacks
    O, OW = fs.VIOLET, fs.VIOLET_WASH
    row(46.0, 9.5, [(37.0, 28.0, "5 V output drivers", None), (69.0, 36.0, "6 jacks: Pockels triggers", None)], False, O, OW)
    row(31.5, 9.5, [(37.0, 28.0, "input comparators", None), (69.0, 36.0, "6 jacks: photon detectors", None)], True, O, OW)
    # beside the path
    fs.box(ax, 109.0, 31.5, 47.0, 24.0, fc=fs.PANEL, ec=fs.PANEL_EDGE, lw=1.2)
    fs.text(ax, 112.0, 51.6, "Beside the path", size=fs.T_SMALL, weight="bold", ha="left")
    fs.text(ax, 112.0, 41.0, "carrier lock: a fast ADC, the FPGA\ntwo synthesizers for the carriers\nthresholds and levels from DACs\nself-test: transmit into receive",
            size=fs.T_MIN, color=fs.INK2, ha="left", linespacing=1.32)
    # the three times
    fs.legend_row(fig, [(B, "radio in", "box"), (fs.AQUA, "radio out, about 12 ns later", "box"),
                        (O, "optics: radio in to a trigger 10 to 14 ns, a detector to radio out about 9 ns", "box")],
                  y=0.105, size=fs.T_MIN)
    fs.footer(fig, "Estimates: data sheets, Vivado's timing, copper (5 ns, 3 of them the FPGA board's). "
                   "docs/research/LATENCY_ESTIMATE.md", y=0.04)
    fs.save(fig, "t1_05_card")


# ---------------------------------------------------------------------------------------------------------------------
def t2_01_twoway():
    """Two-way time transfer: what each station stamps, and what the two differences give."""
    fig, ax = fs.canvas("Send a mark each way, and the path between drops out",
                        "Each station reads only its own clock: when a mark leaves, and when the other's arrives.",
                        evidence="concept")
    xa, xb, y0, y1 = 27.0, 78.0, 12.0, 72.0
    for x, name in ((xa, "station A"), (xb, "station B")):
        ax.plot([x, x], [y0, y1], color=fs.AXIS, lw=1.8, zorder=2)
        fs.text(ax, x, y0 - 4.0, name, weight="bold")
    ax.annotate("", (6.5, y1), (6.5, y0), arrowprops=dict(arrowstyle="-|>", color=fs.INK2, lw=1.4))
    fs.text(ax, 4.2, (y0 + y1) / 2, "time", size=fs.T_MIN, color=fs.INK2, rotation=90)
    t1, t2, t3, t4 = 19.0, 37.0, 47.0, 65.0
    fs.arrow(ax, (xa, t1), (xb, t2), color=fs.BLUE, lw=3.2, head=17)
    fs.arrow(ax, (xb, t3), (xa, t4), color=fs.ORANGE, lw=3.2, head=17)
    for x, y, lab, col, ha, dx in ((xa, t1, "t₁  A sends", fs.BLUE, "right", -2.5), (xb, t2, "t₂  B hears", fs.BLUE, "left", 2.5),
                                   (xb, t3, "t₃  B sends", fs.ORANGE, "left", 2.5), (xa, t4, "t₄  A hears", fs.ORANGE, "right", -2.5)):
        fs.dot(ax, x, y, col, size=11)
        fs.text(ax, x + dx, y, lab, size=fs.T_SMALL, ha=ha)
    fs.text(ax, (xa + xb) / 2, (t1 + t2) / 2 + 3.6, "a mark, A to B", size=fs.T_MIN, rotation=19.4)
    fs.text(ax, (xa + xb) / 2, (t3 + t4) / 2 + 3.6, "a mark, B to A", size=fs.T_MIN, rotation=-19.4)
    fs.text(ax, xa, y1 + 2.6, "reads A's clock", size=fs.T_MIN, color=fs.INK2)
    fs.text(ax, xb, y1 + 2.6, "reads B's clock", size=fs.T_MIN, color=fs.INK2)
    # the two results
    bx, bw = 100.0, 54.0
    fs.box(ax, bx, 54.0, bw, 18.0, fc=fs.PANEL, ec=fs.PANEL_EDGE, lw=1.2)
    fs.text(ax, bx + 3.0, 67.5, "B's clock is ahead by", size=fs.T_SMALL, ha="left", color=fs.INK2)
    fs.text(ax, bx + 3.0, 60.0, "½ [ (t₂ − t₁) − (t₄ − t₃) ]", size=fs.T_BODY + 3, ha="left", weight="bold")
    fs.box(ax, bx, 33.0, bw, 18.0, fc=fs.PANEL, ec=fs.PANEL_EDGE, lw=1.2)
    fs.text(ax, bx + 3.0, 46.5, "the flight time is", size=fs.T_SMALL, ha="left", color=fs.INK2)
    fs.text(ax, bx + 3.0, 39.0, "½ [ (t₂ − t₁) + (t₄ − t₃) ]", size=fs.T_BODY + 3, ha="left", weight="bold")
    fs.text(ax, bx + 1.0, 26.0, "Cancels: all that both trips share.", size=fs.T_SMALL, ha="left", weight="bold")
    fs.text(ax, bx + 1.0, 21.6, "The air, a swaying mast, the distance.", size=fs.T_MIN, ha="left", color=fs.INK2)
    fs.text(ax, bx + 1.0, 14.6, "Stays: what delays one trip only.", size=fs.T_SMALL, ha="left", weight="bold")
    fs.text(ax, bx + 1.0, 9.2, "Each card's own delays. Reflections too, if each\nway has its own carrier.", size=fs.T_MIN, ha="left", color=fs.INK2)
    fs.footer(fig, "docs/TIME_TRANSFER.md section 2. 10 ps between two verifiers is 1.5 mm of position.")
    fs.save(fig, "t2_01_twoway")


def t2_02_rulers():
    """Three rulers on one log axis: what each reads to, and how often it repeats."""
    import numpy as np
    fig, ax = fs.chart("Three rulers: each tells the next which tick",
                       "A ruler repeats, so a coarser one must name the tick, to within half of it.",
                       evidence="estimated", rect=(0.20, 0.17, 0.75, 0.60))
    rows = [("1 pps from GPS", 15e3, 1e12, "reads to 10 to 20 ns, repeats every second", fs.SERIES[0]),
            ("marks on the radio", 20.0, 1e7, "one mark reads to 14 to 20 ps; they repeat every 10 µs", fs.SERIES[1]),
            ("the carrier's phase", 0.25, 190.5, "reads to 0.1 to 0.4 ps through a steered clock, repeats every 190 ps", fs.SERIES[2])]
    for i, (name, res, rep, a, col) in enumerate(rows):
        y = 2 - i
        ax.plot([res, rep], [y, y], color=col, lw=14, solid_capstyle="butt", zorder=3)
        ax.text(res, y + 0.20, a, fontsize=fs.T_SMALL, color=fs.INK, ha="left", va="bottom")
        if i:                                              # half its tick: what the coarser ruler must reach
            ax.plot([rep / 2, rep / 2], [y - 0.16, y - 0.62], color=fs.INK2, lw=1.5, ls=(0, (6, 4)), zorder=2)
    ax.text(5e6 * 1.6, 1 - 0.42, "half of 10 µs: GPS is 300 times finer", fontsize=fs.T_MIN, color=fs.INK2, ha="left",
            va="center")
    ax.text(95.0 * 1.6, 0 - 0.42, "half a carrier cycle, 95 ps: the marks must be finer than this", fontsize=fs.T_MIN,
            color=fs.INK2, ha="left", va="center")
    ax.set_xscale("log")
    ax.set_xlim(0.03, 3e12)
    ax.set_ylim(-0.8, 2.6)
    ax.set_yticks([2, 1, 0])
    ax.set_yticklabels([r[0] for r in rows], fontsize=fs.T_BODY, color=fs.INK, fontweight="bold")
    ax.set_xticks([0.1, 1, 10, 100, 1e3, 1e6, 1e9, 1e12])
    ax.set_xticklabels(["0.1 ps", "1 ps", "10 ps", "100 ps", "1 ns", "1 µs", "1 ms", "1 s"])
    ax.grid(axis="y", visible=False)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("a bar runs from what its ruler reads to (left) to how often it repeats (right)")
    fs.footer(fig, "Marks: 14 ps across a room, 20 through the switches (sim/twtt). GPS: an estimate. "
                   "VLBI's two delays work the same way.")
    fs.save(fig, "t2_02_rulers")


def t2_03_clock_tree():
    """Rev C's station clock and where it goes."""
    fig, ax = fs.canvas("One clean oscillator is the station's time",
                        "The two-way result steers it. Everything on the card that keeps time is cut from it.",
                        evidence="design")
    B, W = fs.BLUE, fs.BLUE_WASH
    fs.box(ax, 6.0, 32.0, 32.0, 24.0, fc=W, ec=B, lw=2.4)
    fs.text(ax, 22.0, 49.5, "station clock", weight="bold")
    fs.text(ax, 22.0, 44.0, "250 MHz", size=fs.T_BODY + 4, weight="bold")
    fs.text(ax, 22.0, 37.2, "one oscillator,\nsteered in frequency", size=fs.T_MIN, color=fs.INK2, linespacing=1.2)
    fs.arrow(ax, (22.0, 20.0), (22.0, 32.0), color=fs.ORANGE, lw=2.8)
    fs.text(ax, 22.0, 15.5, "the two-way result,\nfrom the FPGA", size=fs.T_MIN, linespacing=1.2)
    rows = [(63.0, "the FPGA's time base", "stamps every input, times every mark", "250 MHz"),
            (47.5, "both synthesizers", "carriers at 21 and 23 times 250 MHz:\n5.25 and 5.75 GHz", "÷ 2: 125 MHz"),
            (32.0, "flip-flops at the jacks", "CLK OUT and PPS OUT: the FPGA says\nwhich edge, the clock says when", "250 MHz"),
            (16.5, "a gate, then the receiver", "its harmonics at 5.25 and 5.75 GHz\nare a tone to measure the card by", "250 MHz")]
    xs, xr, w, h = 46.0, 70.0, 84.0, 12.6
    ax.plot([38.0, xs], [44.0, 44.0], color=B, lw=2.8, zorder=4, solid_capstyle="round")
    ax.plot([xs, xs], [rows[-1][0] + h / 2, rows[0][0] + h / 2], color=B, lw=2.8, zorder=4, solid_capstyle="round")
    for y, t, sub, f in rows:
        fs.arrow(ax, (xs, y + h / 2), (xr, y + h / 2), color=B, lw=2.8)
        fs.text(ax, (xs + xr) / 2 + 0.5, y + h / 2 + 2.3, f, size=fs.T_MIN)
        fs.box(ax, xr, y, w, h, fc=fs.SURFACE, ec=fs.PANEL_EDGE)
        fs.text(ax, xr + 3.0, y + h / 2, t, size=fs.T_SMALL, weight="bold", ha="left")
        fs.text(ax, xr + 38.0, y + h / 2, sub, size=fs.T_MIN, color=fs.INK2, ha="left", linespacing=1.2)
    fs.footer(fig, "Rev C: an Si549 through an LMK1D1204 fan-out; MC100EP52 flip-flops; an NB7L1008 gate. "
                   "docs/REVC_PLAN.md section 2.")
    fs.save(fig, "t2_03_clock_tree")


def _chip():
    return json.load(open(os.path.join(ROOT, "gateware", "fastpath", "chip", "measured.json")))


def t1_10_chip():
    """settle.v on a real FPGA with no card: the waveforms that the chip's own registers drew (gateware/fastpath/chip, measured.json)."""
    import numpy as np
    m = _chip()["waves"]
    t = np.array(m["t_ps"]) / 1000.0
    fig, ax = fs.chart("The wait keeps the wrong answer in", "Inside a real FPGA. Two comparators switch 0.7 ns apart, and in between they spell another message.",
                       evidence="measured", rect=(0.30, 0.15, 0.655, 0.655))
    ax = np.ravel(ax)[0]
    rows = [("the first comparator", "", m["iw2_0"], fs.BLUE), ("an output that should stay quiet:", "answered at once", m["stays_0"], fs.ORANGE), ("the same output:", "after 12 gates of waiting", m["stays_12"], fs.AQUA),
            ("an output that should answer:", "after 12 gates of waiting", m["answers_12"], fs.AQUA)]
    use = (t > -0.6) & (t < 3.4)
    for k, (a, b, v, col) in enumerate(rows):
        y0 = 4.5 - 1.5 * k
        v = np.array(v)
        ax.plot(t[use], y0 + 0.9 * v[use], color=col, lw=3.4, zorder=4, solid_joinstyle="round")
        ax.axhline(y0, color=fs.GRID, lw=1.2, zorder=1)
        ax.text(-0.72, y0 + (0.62 if b else 0.42), a, ha="right", va="center", fontsize=fs.T_SMALL, weight="bold", color=fs.INK, clip_on=False)
        if b:
            ax.text(-0.72, y0 + 0.22, b, ha="right", va="center", fontsize=fs.T_SMALL, color=fs.INK2, clip_on=False)
    y = np.array(m["stays_0"])
    i, j = np.flatnonzero(y > 0.5)[[0, -1]]
    a, b = np.interp(0.5, y[i - 1:i + 1], t[i - 1:i + 1]), np.interp(-0.5, -y[j:j + 2], t[j:j + 2])       # its edges at half height
    ax.fill_between([a, b], 3.0, 3.9, color=fs.ORANGE_WASH, zorder=2)
    ax.text(b + 0.12, 3.52, "the wrong answer, %.2f ns long" % (b - a), ha="left", va="center", fontsize=fs.T_SMALL, color=fs.INK)
    ax.text(1.4, 1.87, "nothing", ha="center", va="center", fontsize=fs.T_SMALL, color=fs.INK)
    e = t[np.flatnonzero(np.array(m["answers_12"]) > 0.5)[0]]
    ax.text(e - 0.1, 0.5, "the right one, %.1f ns after the first comparator" % e, ha="right", va="center", fontsize=fs.T_SMALL, color=fs.INK)
    ax.set_xlim(-0.6, 3.4), ax.set_ylim(-0.25, 5.65)
    ax.set_yticks([]), ax.grid(False), ax.spines["left"].set_visible(False)
    ax.set_xticks([0, 1, 2, 3]), ax.set_xlabel("ns after the first comparator switched")
    fs.footer(fig, "A ZU9EG without this card, 2026-12-29; registers play the comparators. A point every 12 ps (gateware/fastpath/chip).")
    fs.save(fig, "t1_10_chip")


def t1_11_gates():
    """The chain's delay by its number of gates, measured, between what the FPGA tools give for the fastest and the slowest chip."""
    import numpy as np
    m = _chip()["chain"]
    n, y, lo, hi = (np.array([0.0] + list(m[k])) for k in ("gates", "go_ps", "vivado_fast_ps", "vivado_slow_ps"))
    y, lo, hi = y / 1000, lo / 1000, hi / 1000
    n, y, lo, hi = n[1:], y[1:], lo[1:], hi[1:]
    fig, ax = fs.chart("A chain of gates is a clock-free timer", "Each gate more makes the wait longer. This chip is close to the fastest that its maker's tools allow for.", evidence="measured",
                       rect=(0.085, 0.15, 0.70, 0.655))
    ax = np.ravel(ax)[0]
    ax.fill_between(n, lo, hi, color=fs.PANEL, ec=fs.PANEL_EDGE, lw=1.2, zorder=2)
    ax.plot(n, y, "o", ms=11, color=fs.BLUE, mec=fs.SURFACE, mew=2, zorder=5)
    for v, s in ((hi[-1], "the slowest chip\nallowed, hot"), (y[-1] + 0.12, "this chip,\nmeasured at 30 °C"), (lo[-1] - 0.72, "the fastest chip\nallowed, cold")):
        ax.annotate(s, (n[-1], v), xytext=(14, 0), textcoords="offset points", ha="left", va="center", fontsize=fs.T_SMALL, color=fs.INK, annotation_clip=False, linespacing=1.2)
    ax.set_xlim(0, 24.6), ax.set_ylim(0, 6)
    ax.set_xticks([0, 4, 8, 12, 16, 20, 24]), ax.set_xlabel("gates in the chain"), ax.set_ylabel("the wait (ns)")
    fs.footer(fig, "The steps differ as the wires between the gates do. Band: the tools' limits for this design. ZU9EG (gateware/fastpath/chip).")
    fs.save(fig, "t1_11_gates")


def t1_06_lock():
    """Why idling on the carrier gives the receiver one phase to lock to, where a two-level radio has two."""
    import numpy as np
    fig, ax = fs.canvas("Idling on the carrier leaves one place to lock",
                        "The receiver must find the sender's phase. A signal that averages to zero leaves it two answers.",
                        evidence="concept")
    s = 7.6                                                    # canvas units a grid step

    def plane(cx, cy, head, down=20.0):
        fs.text(ax, cx, 74.0, head, size=fs.T_BODY, weight="bold")
        ax.plot([cx - 25, cx + 25], [cy, cy], color=fs.AXIS, lw=1.3, zorder=1)
        ax.plot([cx, cx], [cy - down, cy + 20], color=fs.AXIS, lw=1.3, zorder=1)
        fs.text(ax, cx + 26.5, cy, "I", size=fs.T_MIN, color=fs.INK2)
        fs.text(ax, cx, cy + 21.8, "Q", size=fs.T_MIN, color=fs.INK2)

    def turn(cx, cy, r, note):
        t = np.radians(np.linspace(205, 335, 60))
        ax.plot(cx + r * np.cos(t), cy + r * np.sin(t), color=fs.INK2, lw=1.6, zorder=2)
        ax.annotate("", (cx + r * np.cos(t[-1]) + 0.5, cy + r * np.sin(t[-1]) + 1.0), (cx + r * np.cos(t[-2]), cy + r * np.sin(t[-2])),
                    arrowprops=dict(arrowstyle="-|>", color=fs.INK2, lw=1.6, mutation_scale=13))
        fs.text(ax, cx, cy - r - 2.4, note, size=fs.T_MIN, color=fs.INK2)

    # a two-level radio
    cx, cy = 40.0, 46.0
    plane(cx, cy, "Two levels: + and −", down=12.0)
    for i in (-1, 1):
        fs.dot(ax, cx + i * 2 * s, cy, fs.BLUE, size=15)
    ax.plot([cx], [cy], "o", ms=13, mfc="none", mec=fs.INK, mew=2.2, zorder=6)
    fs.text(ax, cx + 1.6, cy + 4.2, "the average: nothing", size=fs.T_MIN, ha="left")
    turn(cx, cy, 17.5, "turned half way round, it looks the same")
    fs.pill(ax, cx, 15.5, "two places to lock: 0° and 180°", fc=fs.ORANGE_WASH, ec=fs.ORANGE)
    fs.text(ax, cx, 9.0, "the predecessor, measured: up to 0.17 s to lock,\na false lock just below the carrier", size=fs.T_MIN,
            color=fs.INK2, linespacing=1.25)
    # this card
    cx, cy = 116.0, 46.0
    plane(cx, cy, "This card: an idle, and steps away from it", down=14.0)
    for i in (0, 1, 2):
        for q in (-1, 0, 1):
            if (i, q) != (1, 0):
                fs.dot(ax, cx + i * s, cy + q * s, fs.BLUE, size=12)
            ax.plot([cx - i * s], [cy + q * s], "o", ms=9, color=fs.GRID, mec=fs.AXIS, mew=1.0, zorder=2)
    fs.dot(ax, cx + s, cy, fs.BLUE, size=16)
    ax.plot([cx + s], [cy], "o", ms=24, mfc="none", mec=fs.INK, mew=2.2, zorder=6)
    ax.annotate("the average: the idle,\non +I", (cx + s + 0.7, cy + 2.4), (cx + 1.9 * s, cy + 2.3 * s), fontsize=fs.T_MIN, color=fs.INK,
                ha="left", va="center", linespacing=1.2, arrowprops=dict(arrowstyle="-", color=fs.INK2, lw=1.2))
    fs.text(ax, cx - 1.9 * s, cy + 2.3 * s, "turned half way round:\nthe average is on −I", size=fs.T_MIN, color=fs.INK2,
            linespacing=1.2)
    fs.pill(ax, cx, 15.5, "one place to lock", fc=fs.BLUE_WASH, ec=fs.BLUE)
    fs.text(ax, cx, 9.0, "simulated: 0.6 to 1.5 ms to lock from anywhere\nwithin ±500 kHz, with messages flowing", size=fs.T_MIN,
            color=fs.INK2, linespacing=1.25)
    fs.footer(fig, "Measured on the predecessor: its LOCK.md. Simulated: sim/lock/carrier_loop.py, a loop in the FPGA on the "
                   "angle of the mean.", y=0.03)
    fs.save(fig, "t1_06_lock")


ALL = [t1_00_map, t1_01_race, t1_02_station, t1_03_clockless, t1_04_grid, t1_05_card, t1_06_lock, t1_10_chip, t1_11_gates, t2_01_twoway, t2_02_rulers,
       t2_03_clock_tree]

if __name__ == "__main__":
    want = sys.argv[1:]
    for fn in ALL:
        if not want or fn.__name__ in want:
            fn()
