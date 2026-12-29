#!/usr/bin/env python3
"""The single-ended outputs (D+2, Prompt 83): six identical channels, each the FPGA's line through a level translator
into a 7 A gate driver, 2 ohm, an SMA jack; their own 5 V regulator."""
from sch import *      # noqa: F401,F403
import sch
import sheet_power

PAPER = (640.0, 320.0)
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
    title(25.4, 30.48, "The trigger outputs", sub="Six lines of the FPGA become 5 V pulses that a cable of 50 ohm carries to a Pockels cell's driver, a laser or an oscilloscope.")
    section(22.86, 53.34, 187.96, 215.9, "THEIR OWN 5 V", "5.5 V -> bead -> regulator")
    u = sheet_power.ldo94("116", 76.2, 91.44, bead="FB1160")
    xn = 27.94
    note(xn, 157.48, "TPS7A94, a linear regulator for 1 A, set to 5 V. An output that stands high into 50 ohm draws 96 mA, all six 0.58 A.", cols=94)
    why(xn, 172.0, "WHY A REGULATOR OF THEIR OWN\nSix pulses of 0.1 A with edges of a nanosecond shake whatever feeds them. The amplifiers and the DACs, whose quiet decides what a "
        "message is, hang on another one.", cols=94)
    why(xn, 192.0, "WHY A GATE DRIVER AND NOT A LOGIC CHIP\nFrom 3.3 V logic a cable of 50 ohm gets 2 V or less, and many instruments want more. This part was made to switch power "
        "transistors: 7 A, edges under a nanosecond, 5 V, in one small chip.", cols=94)
    why(xn, 212.0, "WHY 2 ohm IN SERIES AND NOT 50\nWith 50 ohm at both ends of the cable half of the 5 V would be lost. The far end is terminated and sends nothing back, so 4.8 V arrive.", cols=94)
    warn(xn, 232.0, "INTO 50 ohm ONLY, AND NEVER DRIVEN FROM OUTSIDE\nAn open end sends the edge back, and it runs to and fro. Held high into a short, 2.5 A would flow through the 2 ohm.", cols=94)
    hs = []
    x0, dx, y0, dy = 254.0, 205.74, 91.44, 28 * G
    for k in range(6):
        col, row = divmod(k, 3)
        section(213.36 + col * dx, 53.34 + row * dy, dx - 2.54, dy - 2.54, "OUT%d" % k, "not on the ZCU102's J4" if k >= 4 else
                "FPGA -> 3.3 V -> driver -> jack")
        hs.append(channel(k, x0 + col * dx, y0 + row * dy))
    a = xy(hs[0][0], "A")
    yb = 53.34 + 3 * dy + 5.0
    note(213.36, yb, "SN74AXC1T45, a translator for one line: from the FPGA bank's VADJ, 1.8 or 2.5 V, up to 3.3 V. 2.2 kohm before it is stronger than the "
         "pull-up of an FPGA that is not loaded; 10 kohm behind it holds the line low while the translator has no supply.", cols=66)
    note(213.36 + 121.0, yb, "LMG1025, a gate driver. OUTH and OUTL joined push and pull. IN- high holds the output low whatever the FPGA does: OUT_INH for OUT0 to OUT3, "
         "a line each for OUT4 and OUT5. The lines OUT4_3V3 and OUT5_3V3 also carry the patterns for CLK OUT and PPS OUT (station sheet).", cols=66)
    sig(213.36 + 121.0 + 121.0, yb, "At the jack: 0 V, or 4.8 V into 50 ohm (5 V into an open end)", cols=34)
