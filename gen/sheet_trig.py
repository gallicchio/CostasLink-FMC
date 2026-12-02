#!/usr/bin/env python3
"""The trigger outputs: four identical channels, each the FPGA's line through a level translator into a 7 A gate
driver, 2 ohm, an SMA jack."""
from sch import *      # noqa: F401,F403
from sch_blocks import bead_feed
import sch

PAPER = "A2"
TITLE = "the trigger outputs"
G = 2.54


def channel(k, y):
    b = 1100 + 10 * k
    xl = chip("U%d" % b, 101.6, y, pin="A")
    a = xy(xl, "A")
    W(a, (a[0] - 8 * G, a[1]))
    port(a[0] - 8 * G, a[1], "TRIG%d" % k, face="left", shape="input")
    down("R%d" % b, a[0] - 6 * G, a[1], text="left")
    decouple(xl, ["VCCA"], ["C%d" % b], side=-1, rise=5 * G)
    decouple(xl, ["VCCB"], ["C%d" % (b + 1)], side=+1)
    bq = xy(xl, "B")
    dr = chip("U%d" % (b + 1), bq[0] + 16 * G, bq[1], pin="IN+")
    W(bq, xy(dr, "IN+"))
    down("R%d" % (b + 1), bq[0] + 2 * G, bq[1])
    tag(bq[0] + 6 * G, bq[1], "TRIG%d_3V3" % k, size=0.8)
    q = xy(dr, "IN-")
    W(q, (q[0] - 2 * G, q[1]))
    port(q[0] - 2 * G, q[1], "TX_INH", face="left", shape="input", size=1.0)
    decouple(dr, ["VDD"], ["C%d" % (b + 2), "C%d" % (b + 3)], side=+1)
    oh, ol = xy(dr, "OUTH"), xy(dr, "OUTL")
    xo = oh[0] + 2 * G
    W(oh, (xo, oh[1]))
    W(ol, (xo, ol[1]), (xo, oh[1]))
    e = ser("R%d" % (b + 2), xo, oh[1], lead=5 * G)
    tag(xo + G, oh[1], "TRIG%d_DRV" % k, up=False, size=0.8)
    pj = jack("J%d" % (b + 10 * 0), e[0] + 8 * G, oh[1], face="left")
    W(e, pj)
    tag(e[0] + 2 * G, oh[1], "TRIG%d_JACK" % k, size=0.8)
    finish(xl)
    finish(dr)
    return xl, dr


def draw(c):
    title(25.4, 27.94, "The trigger outputs: four channels, each 3.3 V into 50 ohm in about a nanosecond")
    bead_feed("FB1100", "C1104", 40.64, 55.88)
    hs = []
    for k in range(4):
        hs.append(channel(k, 88.9 + k * 30 * G))
    xl, dr = hs[0]
    about(xl, "SN74AXC1T45, a one-bit level translator: the FPGA's trigger line (VADJ) up to 3.3 V. DIR high: A to "
              "B. 10 kohm on each side hold the line low while the FPGA or the translator is unpowered.", cols=46,
          dx=-30.0, dy=2 * G)
    about(dr, "LMG1025-Q1, a low-side gate driver (7 A, 1.25 ns edges): it drives the 50 ohm cable directly.\n"
              "- OUTH and OUTL joined: a push-pull output.\n"
              "- IN- is TX_INH: while the transmitter is inhibited the drivers' outputs are held low, whatever "
              "the FPGA's lines do.\n"
              "- 2 ohm in series and the cable's 50 ohm: about 3.3 V into a 50 ohm load at the far end, 6.6 V "
              "into an open (5 V rail, the driver's 0.3 ohm).\n"
              "- The four drivers have their own 5 V rail behind a ferrite and 10 uF (5V0_TRIG): each pulls 7 A "
              "for the nanosecond of an edge.", cols=56, dy=2 * G)
