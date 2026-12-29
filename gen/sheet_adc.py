#!/usr/bin/env python3
"""The fast ADC: the two baseband arms sampled at 80 MS/s, the converter's clock, its references and supplies."""
from sch import *      # noqa: F401,F403
import sch

PAPER = (492.0, 326.0)
TITLE = "the fast ADC"
G = 2.54
# each input line: the arm (from the receiver sheet), its 200 ohm, its 124 ohm to ground, the converter's pin
LINES = [("Q_AMPP", "R955", "R956", "VIN+A"), ("Q_AMPN", "R957", "R958", "VIN-A"),
         ("I_AMPN", "R953", "R954", "VIN+B"), ("I_AMPP", "R951", "R952", "VIN-B")]


def draw(c):
    title(25.4, 30.48, "The fast ADC: a look at the signal itself", sub="The comparators only say above or below. To set them, the FPGA must see the wave: "
          "both arms, 80 million samples a second.")
    section(22.86, 93.98, 203.2, 91.44, "BOTH ARMS, BROUGHT INTO ITS RANGE", "")
    section(22.86, 187.96, 203.2, 88.9, "WHEN TO LOOK", "80 MHz of its own")
    section(228.6, 53.34, 241.3, 223.52, "THE CONVERTER", "two channels -> one bus of eight wires")
    u = chip("U910", 281.94, 104.14, pin="VIN+A")
    for k, (arm, rs, rsh, pin) in enumerate(LINES):
        q = xy(u, pin)
        xn = q[0] - 28 * G                                 # the node: the shunt and (for an upper line) the pair's 1.5 pF
        W((xn, q[1]), q)
        a, b = H(rs, xn - 3 * G - 3.81, q[1], text="above" if k % 2 == 0 else "below")
        W(b, (xn, q[1]))
        W(a, (a[0] - 3 * G, a[1]))
        port(a[0] - 3 * G, a[1], arm, face="left", shape="input")
        down(rsh, xn, q[1], drop=0.0 if k % 2 == 0 else G, text="left")
        tag(xn + 2 * G, q[1], netof("U910", pin), up=(k % 2 == 0), size=0.9)
        if k % 2 == 0:
            q2 = xy(u, LINES[k + 1][3])
            xc = xn + 4 * G
            t, bb = V("C963" if k == 0 else "C964", xc, (q[1] + q2[1]) / 2.0, text="left")
            J(xc, q[1])
            J(xc, q2[1])
            W(t, (xc, q[1]))
            W(bb, (xc, q2[1]))
    note(27.94, 109.22, "200 ohm in each leg and 124 ohm to ground: the arm's middle of 2.4 V becomes the converter's 0.9 V. The converter's own 6 pF at each pin, the 1.5 pF across each pair and some 30 mm of track end the "
         "band near 170 MHz (an estimate).\n- I enters turned over, its + leg on VIN-B, so that no pair crosses another on the board. The FPGA turns it back.", cols=74)
    why(27.94, 139.24, "WHY RESISTORS AND NOT AN AMPLIFIER\nThe signal is large enough, and 324 ohm a leg hardly loads the arm, so what the comparators see does not change when "
        "somebody looks. The board needs one kind of part less.", cols=74)
    sig(245.0, 171.0, "0.92 V at rest", at=(q[0] - 11 * G, q[1]), cols=16)
    # the references
    q = xy(u, "VREF")
    e = ser("C961", q[0], q[1], dx=-1, lead=G, text="above")
    gnd(e[0], e[1], rot=270)
    W((q[0] - G, q[1]), (q[0] - G, q[1] + 2 * G), (q[0] - 5 * G, q[1] + 2 * G))
    e2 = ser("C959", q[0] - 5 * G, q[1] + 2 * G, dx=-1, lead=0.0, text="below")
    gnd(e2[0], e2[1], rot=270)
    port(q[0] - G, q[1] + G, "ADC_VREF", face="right", size=0.7)
    for pin, part in (("VCM", "C962"), ("RBIAS", "R950")):
        q = xy(u, pin)
        e = ser(part, q[0], q[1], dx=-1, lead=(2 if part == "C962" else 6) * G, text="above")
        gnd(e[0], e[1], rot=270)
        port(q[0] - G, q[1], netof("U910", pin), face="up", size=0.7)
    # the clock: the 80 MHz oscillator, AC coupled into CLK+, CLK- held at AC ground
    q = xy(u, "CLK+")
    k1 = ser("C691", q[0], q[1], dx=-1, lead=2 * G)
    osc = chip("Y690", 208.28, q[1], pin="OUT")
    W(xy(osc, "OUT"), k1)
    tag(k1[0] - 6 * G, q[1], "ADC_OSC", size=0.8)
    tag(q[0] - G, q[1], "ADC_CLKP", up=False, size=0.7)
    decouple(osc, ["VDD"], ["C690"], side=+1)
    finish(osc)
    note(27.94, 205.74, "An 80 MHz oscillator, 1.8 V CMOS, into CLK+ through 100 nF. CLK- rests at AC ground.", cols=70)
    why(27.94, 221.24, "WHY A CLOCK THAT NOTHING ELSE KNOWS\nIt runs free, so each message is sampled at other moments. The FPGA can note how long after the message each sample came; many messages "
        "together then draw the edge far finer than 12.5 ns, the step between two samples.", cols=70)
    q = xy(u, "CLK-")
    e = ser("C692", q[0], q[1], dx=-1, lead=2 * G, text="below")
    gnd(e[0], e[1], rot=270)
    tag(q[0] - G, q[1], "ADC_CLKN", up=False, size=0.7)
    for pin in ("SDIO/DCS", "SCLK/DFS", "CSB"):
        q = xy(u, pin)
        W(q, (q[0] - 4 * G, q[1]))
        port(q[0] - 4 * G, q[1], netof("U910", pin), face="left", shape="input", size=1.0)
    decouple(u, ["49", "50", "53", "54", "59", "60", "63", "64"], ["C950", "C951", "C952", "C953", "C958"], side=-1,
             rise=5 * G)
    decouple(u, ["10", "19", "28", "37"], ["C954", "C955", "C956", "C957"], side=+1, rise=5 * G)
    for k in range(4, 12):                    # (D+2: the bottom four bits gave their FMC pins to the inputs)
        q = xy(u, "D%dA" % (k + 2))
        W(q, (q[0] + 3 * G, q[1]))
        port(q[0] + 3 * G, q[1], "ADC_D%d" % k, face="right", shape="output", size=1.0)
    q = xy(u, "DCOA")
    W(q, (q[0] + 3 * G, q[1]))
    port(q[0] + 3 * G, q[1], "ADC_DCO", face="right", shape="output", size=1.0)
    finish(u)
    xn = 365.76
    note(xn, 78.74, "AD9251-80, a dual 14-bit converter for 80 MS/s, 2 V peak to peak at full scale (SENSE grounded: its own reference).\n"
         "- Both channels share port A: one on each edge of DCO. Port B is unused. Software sets this in its register 0x14.\n"
         "- The core runs at 1.8 V, the output drivers at VADJ, the FPGA bank's own voltage: no translator between them.", cols=58)
    why(xn, 121.0, "WHY A CONVERTER BESIDE THE COMPARATORS\nThe answer goes past it, never through it. It serves what may take its time: finding the carrier, holding its phase and "
        "level, setting the thresholds, and drawing the constellation for a person to look at.", cols=58)
    why(xn, 153.0, "WHY ONLY EIGHT WIRES OF FOURTEEN\nPins of the FMC connector are scarce, and the trigger inputs needed them. Eight bits span 48 dB, enough for all of the above; where more "
        "is wanted, the converter's own offset is moved by parts of a step and several records are averaged.", cols=58)
