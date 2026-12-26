#!/usr/bin/env python3
"""The single-ended outputs (D+2, Prompt 83): six identical channels, each the FPGA's line through a level translator
into a 7 A gate driver, 2 ohm, an SMA jack; their own 5 V regulator."""
from sch import *      # noqa: F401,F403
import sch
import sheet_power

PAPER = "A2"
TITLE = "the single-ended outputs"
G = 2.54


def channel(k, x, y):
    b = 1100 + 10 * k
    o = "OUT%d" % k
    xl = chip("U%d" % b, x, y, pin="A")
    a = xy(xl, "A")
    W(a, (a[0] - 8 * G, a[1]))
    port(a[0] - 8 * G, a[1], o, face="left", shape="input")
    down("R%d" % b, a[0] - 6 * G, a[1], text="left")
    decouple(xl, ["VCCA"], ["C%d" % b], side=-1, rise=5 * G)
    decouple(xl, ["VCCB"], ["C%d" % (b + 1)], side=+1)
    bq = xy(xl, "B")
    dr = chip("U%d" % (b + 1), bq[0] + 16 * G, bq[1], pin="IN+")
    W(bq, xy(dr, "IN+"))
    down("R%d" % (b + 1), bq[0] + 2 * G, bq[1])
    tag(bq[0] + 6 * G, bq[1], o + "_3V3", size=0.8)
    q = xy(dr, "IN-")
    W(q, (q[0] - 2 * G, q[1]))
    port(q[0] - 2 * G, q[1], netof("U%d" % (b + 1), "IN-"), face="left", shape="input", size=1.0)
    decouple(dr, ["VDD"], ["C%d" % (b + 2), "C%d" % (b + 3)], side=+1)
    oh, ol = xy(dr, "OUTH"), xy(dr, "OUTL")
    xo = oh[0] + 2 * G
    W(oh, (xo, oh[1]))
    W(ol, (xo, ol[1]), (xo, oh[1]))
    e = ser("R%d" % (b + 2), xo, oh[1], lead=5 * G)
    tag(xo + G, oh[1], o + "_DRV", up=False, size=0.8)
    pj = jack("J%d" % b, e[0] + 8 * G, oh[1], face="left")
    W(e, pj)
    tag(e[0] + 2 * G, oh[1], o + "_JACK", size=0.8)
    finish(xl)
    finish(dr)
    return xl, dr


def draw(c):
    title(25.4, 27.94, "The single-ended outputs: six channels, each 5 V into 50 ohm in about a nanosecond")
    u = sheet_power.ldo94("116", 76.2, 76.2, bead="FB1160")
    about(u, "TPS7A94: the outputs' own 5 V (4.98 V, 1 A). An output held high into 50 ohm draws 90 mA, six of them "
             "0.54 A; rev B's four shared the analog 5 V with the arms and the DACs.", cols=44, dy=2 * G)
    hs = []
    for k in range(6):
        col, row = divmod(k, 3)
        hs.append(channel(k, 101.6 + col * 254.0, 160.02 + row * 30 * G))
        heading(101.6 + col * 254.0 - 60.0, 160.02 + row * 30 * G - 8 * G,
                "OUT%d%s" % (k, ", not on ZCU102 J4" if k >= 4 else ""))
    xl, dr = hs[0]
    about(xl, "SN74AXC1T45, a one-bit level translator: the FPGA's line (VADJ) up to 3.3 V. DIR high: A to "
              "B. 10 kohm on each side hold the line low while the FPGA or the translator is unpowered.", cols=46,
          dx=-30.0, dy=2 * G)
    about(dr, "LMG1025-Q1, a low-side gate driver (7 A, 1.25 ns edges): it drives the 50 ohm cable directly.\n"
              "- OUTH and OUTL joined: a push-pull output.\n"
              "- IN- high holds the output low, whatever the FPGA's line does: OUT_INH for OUT0 to OUT3, one each for OUT4 and OUT5; "
              "the expander U1203 lets them go (rev C: apart from the transmitter's enable).\n"
              "- 2 ohm in series and the cable's 50 ohm: about 4.8 V into a 50 ohm load at the far end, 5 V "
              "into an open (5 V rail, the driver's 0.3 ohm).\n"
              "- Each driver's edge charge comes from its own 1 uF and 100 nF and the rail's two 10 uF.",
          cols=56, dy=2 * G)
