#!/usr/bin/env python3
"""The fast ADC: the two baseband arms sampled at 80 MS/s, the converter's clock, its references and supplies."""
from sch import *      # noqa: F401,F403
import sch

PAPER = "A2"
TITLE = "the fast ADC"
G = 2.54
# each input line: the arm (from the receiver sheet), its 200 ohm, its 124 ohm to ground, the converter's pin
LINES = [("Q_AMPP", "R955", "R956", "VIN+A"), ("Q_AMPN", "R957", "R958", "VIN-A"),
         ("I_AMPN", "R953", "R954", "VIN+B"), ("I_AMPP", "R951", "R952", "VIN-B")]


def draw(c):
    title(25.4, 27.94, "The fast ADC: both arms at 80 MS/s, for the FPGA's slow loops and for looking")
    u = chip("U910", 228.6, 88.9, pin="VIN+A")
    for k, (arm, rs, rsh, pin) in enumerate(LINES):
        q = xy(u, pin)
        xn = q[0] - 8 * G                                  # the node: the shunt and (for an upper line) the pair's 1.5 pF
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
            t, bb = V("C963" if k == 0 else "C964", xc, (q[1] + q2[1]) / 2.0, text="right")
            J(xc, q[1])
            J(xc, q2[1])
            W(t, (xc, q[1]))
            W(bb, (xc, q2[1]))
    note(40.0, 175.0, "Each arm's pair into one channel: 200 ohm in each leg and 124 ohm to ground, with 1.5 pF across "
         "the pair (about 200 MHz): the samples see the edges the comparators see. The arm's 2.40 V common mode "
         "comes down to the converter's 0.9 V.\n"
         "- Q is on channel A as drawn. I is on channel B turned over (I's + leg on VIN-B), so that on the board "
         "neither pair crosses the other: the FPGA takes I as minus channel B (docs/INTERFACES.md).\n"
         "- From the arms' 22 ohm the two input pairs run as pairs on In5 (gen/fastpath.py adc()).", cols=56)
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
        e = ser(part, q[0], q[1], dx=-1, lead=2 * G, text="above")
        gnd(e[0], e[1], rot=270)
        port(q[0] - G, q[1], netof("U910", pin), face="up", size=0.7)
    # the clock: the 80 MHz oscillator, AC coupled into CLK+, CLK- held at AC ground
    q = xy(u, "CLK+")
    k1 = ser("C691", q[0], q[1], dx=-1, lead=2 * G)
    osc = chip("Y690", k1[0] - 8 * G, q[1], pin="OUT")
    W(xy(osc, "OUT"), k1)
    tag(k1[0] - 3 * G, q[1], "ADC_OSC", size=0.8)
    tag(q[0] - G, q[1], "ADC_CLKP", up=False, size=0.7)
    decouple(osc, ["VDD"], ["C690"], side=+1)
    finish(osc)
    about(osc, "80 MHz, 1.8 V CMOS oscillator: the ADC's sample clock (not a reference: the ADC only watches).",
          cols=40, dx=-20.0)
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
    about(u, "AD9251-80, a dual 14-bit ADC at 80 MS/s: the two baseband arms, for the FPGA's acquisition, its "
             "slow loops and for looking at the constellation. Not on the fast path.\n"
             "- Both channels come out interleaved on port A (set over SPI: register 0x14, bit 5): A on one edge of "
             "DCO, B on the other. The top 8 bits go to the FPGA (D+2 took the next four's FMC pins for the inputs; 8 bits "
             "is 48 dB, enough for acquisition and the constellation); port B is unused.\n"
             "- 1.8 V core; its output drivers (DRVDD) at VADJ, the carrier's bank voltage, so its data go "
             "straight to the FPGA with no translator. Its serial port is also at VADJ.\n"
             "- SENSE grounded: the internal 1.0 V reference (2 Vpp full scale).", cols=60, dy=4 * G)
