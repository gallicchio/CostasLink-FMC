#!/usr/bin/env python3
"""The threshold and trim DACs: three DAC60508 in a chain on one select."""
from sch import *      # noqa: F401,F403
import sch

PAPER = (504.0, 288.0)
TITLE = "the threshold and trim DACs"
G = 2.54
DACS = [("U930", "C930", "C931", "C932", "THE WINDOWS", "eight thresholds"),
        ("U931", "C933", "C934", "C935", "THE SIGN AND THE JACKS", "seven thresholds"),
        ("U932", "C936", "C937", "C938", "TRIMS", "four, and REF IN's threshold")]


def draw(c):
    title(25.4, 30.48, "The threshold and trim DACs", sub="Twenty quiet voltages that software sets: where each comparator decides, and what the transmitter leaks.")
    x, y = 73.66, 96.52
    prev_sdo = None
    done_ = []
    for k, (ref, c_vdd, c_vio, c_ref, name, chain) in enumerate(DACS):
        section(22.86 + k * 152.4, 53.34, 149.86, 182.88, name, chain)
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
        done_.append(u)
        x += 60 * G
    for u in done_:                                        # last: each chip's SDO is wired by the next one's turn
        finish(u)
    x0, y0, w = 27.94, 152.4, 76
    note(x0, y0, "DAC60508Z, eight outputs of 12 bits, from its own reference of 2.5 V. Software first sets their gain to two: 0 to 5 V in steps of 1.2 mV. Z: every output wakes at zero.\n"
         "- Two thresholds on each arm's + leg, two on its - leg, round the idle point. Each reaches its comparator through 1 kohm and 1 uF, on the receiver's sheet.", cols=w)
    why(x0, y0 + 27.0, "WHY A CHANNEL FOR EVERY COMPARATOR\nNo two comparators have the same offset, and no two resistors the same value. Each threshold is moved by itself until its comparator "
        "turns over where it should; the calibration does all nine at once.", cols=w)
    why(x0, y0 + 52.0, "WHY 12 BITS\nAt 1 km two neighbouring points of the grid are still 36 (5 x 5) or 58 (3 x 3) of these steps apart. The 16-bit part fits the same pads, at twice the price.", cols=w)
    x0 += 152.4
    note(x0, y0, "The threshold of the comparator that finds the sign of I, and those of the six input jacks: there each is shifted and buffered to stand between -1.0 and +2.0 V.", cols=w)
    why(x0, y0 + 20.0, "WHY THREE IN A CHAIN\nOne select wire serves all: 72 bits run through the first and the second into the third, 24 for each, and one output in each chip changes when the select "
        "rises. The last one's SDO goes back to the FPGA, which can so read every setting.", cols=w)
    x0 += 152.4
    note(x0, y0, "Through 909 ohm into each of the modulator's four baseband pins, on the transmitter's sheet: one step here moves the pin by 95 uV. Three channels of this chip are spare.", cols=w)
    why(x0, y0 + 20.0, "WHY TRIM THE TRANSMITTER\nThe modulator lets some carrier through by itself, typically half a step of the grid at 5.8 GHz, and each millivolt between two legs adds a hundredth. Both shift the whole grid. The same "
        "voltages put the idle point where the carrier loop wants it.", cols=w)
    warn(x0, y0 + 45.0, "SET THE FOUR TRIMS TO 0.5 V FIRST\nAt 0 V, as they wake, they pull the modulator's inputs 0.04 V under the 0.5 V at which these should rest.", cols=w)
