#!/usr/bin/env python3
"""The threshold and trim DACs: three DAC60508 in a chain on one select."""
from sch import *      # noqa: F401,F403
import sch

PAPER = "A2"
TITLE = "the threshold and trim DACs"
G = 2.54
DACS = [("U930", "C930", "C931", "C932",
         "the eight window thresholds (TH_IW1..4, TH_QW1..4): each window comparator's IN+, through its 100 ohm "
         "and 1 uF at the comparator"),
        ("U931", "C933", "C934", "C935",
         "the sign comparator's threshold and the seven inputs' thresholds (each divided down to -1.0 V..+2.0 V "
         "and buffered on the inputs sheet)"),
        ("U932", "C936", "C937", "C938",
         "the four transmit trims: 909 ohm into each of the modulator's baseband pins, to null the carrier; REF IN's "
         "threshold (the clocks sheet); three spare")]


def draw(c):
    title(25.4, 27.94, "The threshold and trim DACs: three DAC60508 (12 bits, 8 channels) in a chain on one select")
    x, y = 101.6, 101.6
    prev_sdo = None
    done_ = []
    for k, (ref, c_vdd, c_vio, c_ref, what) in enumerate(DACS):
        u = chip(ref, x, y, pin="CS")
        for pin in ("CS", "SCLK"):
            q = xy(u, pin)
            W(q, (q[0] - 6 * G, q[1]))
            port(q[0] - 6 * G, q[1], netof(ref, pin), face="left", shape="input", size=1.0)
        q = xy(u, "SDI")
        if prev_sdo is None:
            W(q, (q[0] - 4 * G, q[1]))
            port(q[0] - 4 * G, q[1], netof(ref, "SDI"), face="left", shape="input", size=1.0)
        else:
            yb = prev_sdo[1] + 4 * G
            W(prev_sdo, (prev_sdo[0] + 2 * G, prev_sdo[1]), (prev_sdo[0] + 2 * G, yb), (q[0] - 4 * G, yb),
              (q[0] - 4 * G, q[1]), q)
            tag(prev_sdo[0] + 6 * G, yb, netof(ref, "SDI"), size=0.9)
        q = xy(u, "REF")
        nr = (q[0] - 2 * G, q[1])
        W(q, nr)
        down(c_ref, nr[0], nr[1], drop=0.0, text="right")
        tag(nr[0] + G, nr[1], netof(ref, "REF"), up=False, size=0.7)
        decouple(u, ["VDD"], [c_vdd], side=-1, rise=5 * G)
        decouple(u, ["VIO"], [c_vio], side=+1, rise=4 * G)
        grounds(u, ["6", "17"])
        for n in range(8):
            q = xy(u, "OUT%d" % n)
            net = netof(ref, "OUT%d" % n)
            if net:
                W(q, (q[0] + 3 * G, q[1]))
                port(q[0] + 3 * G, q[1], net, face="right", shape="output", size=1.0)
        prev_sdo = xy(u, "SDO/ALARM")
        if k == len(DACS) - 1:
            W(prev_sdo, (prev_sdo[0] + 3 * G, prev_sdo[1]))
            port(prev_sdo[0] + 3 * G, prev_sdo[1], "MISO_M", face="right", shape="output", size=1.0)
        about(u, "DAC60508 (%s): %s." % (ref, what), cols=44, dy=10 * G, dx=-6.0)
        done_.append(u)
        x += 66 * G
    for u in done_:                                        # last: each chip's SDO is wired by the next one's turn
        finish(u)
    note(40.0, 200.0, "DAC60508Z: 12 bits, eight outputs, the internal 2.5 V reference at a gain of two: 0 to 5 V on "
         "the 5 V rail. Z: every output starts at zero.\n"
         "- One select (CS_DAC_N from the decoder) for all three: a 72-bit word clocked through the chain, SDO of "
         "each into SDI of the next, the last one's SDO back to the FPGA (MISO_M).\n"
         "- Each REF pin's 150 nF: the internal reference's capacitor.", cols=60)
