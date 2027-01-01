#!/usr/bin/env python3
"""The sheet "where the FPGA's slow lines cross into the module": the level translators, the select decoder, the
attenuators' latch lines. The FPGA's side (VADJ) is on the left, the module's side (3.3 V) on the right."""
from sch import *      # noqa: F401,F403
import sch
from sch_cells import run

PAPER = (478.0, 306.0)
TITLE = "the FPGA's slow lines into the module"


def one_line(ref, x, y, caps, toward, pull=None):
    """One SN74AXC1T45 with its A pin at (x, y): A (VADJ) on the left, B (3.3 V) on the right."""
    u = chip(ref, x, y, pin="A")
    decouple(u, ["VCCA"], [caps[0]], side=-1, first=6 * G)
    decouple(u, ["VCCB"], [caps[1]], side=+1)
    a, b = xy(u, "A"), xy(u, "B")
    na, nb = netof(ref, "A"), netof(ref, "B")
    W(a, (a[0] - 7 * G, a[1]))
    port(a[0] - 7 * G, a[1], na, face="left", shape="output" if toward == "fpga" else "input")
    if pull:
        up(pull, a[0] - 3 * G, a[1], text="left")
    W(b, (b[0] + 4 * G, b[1]))
    port(b[0] + 4 * G, b[1], nb, face="right", shape="input" if toward == "fpga" else "output")
    finish(u)
    return u


def draw(c):
    sch.SIZE = 1.4                                         # a small page; set back at the end (the notes keep the size they were asked for with)
    title(20.32, 22.86, "Where the FPGA's slow lines cross into the module", size=4.2,
          sub="On the left the FPGA's voltage, which the carrier chooses (VADJ, 1.8 V on a ZCU102). On the right 3.3 V, the voltage of the chips here.")
    section(15.24, 40.64, 185.42, 137.16, "ACROSS", "from VADJ to 3.3 V, eight lines wide")
    section(205.74, 40.64, 256.54, 187.96, "WHICH CHIP LISTENS?", "address + strobe -> one select out of eight")
    section(15.24, 182.88, 91.44, 106.68, "NOT TOO EARLY", "rails good -> the lines come on")
    section(111.76, 182.88, 88.9, 106.68, "THE ANSWER", "from 3.3 V back to VADJ")

    # ---- eight lines from the FPGA: U400 ------------------------------------------------------------------------
    x0, y0 = 129.54, 81.28
    u = chip("U400", x0, y0, pin="A1")
    for k in (1, 2, 6, 7):                                 # A1, A2, A6, A7 come from the connector
        a = xy(u, "A%d" % k)
        W(a, (a[0] - 4 * G, a[1]))
        if k in (6, 7):                                    # the strobe and TX_ON: held low until the FPGA drives them, as the transmit enable
            down("R408" if k == 7 else "R420", a[0] - 4 * G, a[1], text="left")
            W((a[0] - 4 * G, a[1]), (a[0] - 8 * G, a[1]))
            a = (a[0] - 4 * G, a[1])
        port(a[0] - 4 * G, a[1], netof("U400", "A%d" % k), face="left", shape="input")
    for k in (3, 4, 5):                                    # A3..A5: the select address's old lines (D+2: the expander's)
        a = xy(u, "A%d" % k)
        W(a, (a[0] - 2 * G, a[1]))
        gnd(a[0] - 2 * G, a[1], rot=270)
    a8 = xy(u, "A8")                                       # the transmit enable: held low until the FPGA drives it
    W(a8, (a8[0] - 8 * G, a8[1]))
    port(a8[0] - 8 * G, a8[1], "TX_ENABLE", face="left", shape="input")
    down("R401", a8[0] - 4 * G, a8[1], text="left")
    # direction and enable
    d1, d2, oe = xy(u, "DIR1"), xy(u, "DIR2"), xy(u, "OE")
    decouple(u, ["VCCA"], ["C400"], side=-1, first=6 * G)
    decouple(u, ["23", "24"], ["C401"], side=+1)
    grounds(u, ["12", "13"])
    W(d1, (d1[0] - 2 * G, d1[1]))
    flag("VADJ", d1[0] - 2 * G, d1[1])
    W(d2, (d2[0] - 2 * G, d2[1]))
    gnd(d2[0] - 2 * G, d2[1], rot=270)
    # the enable: U401 pulls it low when the rails are good
    e = chip("U401", 73.66, 223.52, pin="Y")
    ey = xy(e, "Y")
    xr = oe[0] - 11 * G
    W(ey, (xr, ey[1]), (xr, oe[1]), oe)
    up("R400", ey[0] + 5 * G, ey[1], text="left")
    tag(xr + G, oe[1], "XLT_OE_N", up=False)
    sig(80.01, 232.41, "VADJ: lines off\n0 V: lines on", at=(ey[0] + 4 * G, ey[1]), cols=18)
    ea = xy(e, "A")
    W(ea, (ea[0] - 4 * G, ea[1]))
    port(ea[0] - 4 * G, ea[1], "RAILS_PG", face="left", shape="input")
    decouple(e, ["VCC"], ["C402"], side=+1)
    finish(e)
    note(19.05, 243.84, "U401, SN74LVC1G06, an inverter that can only pull down.\n"
         "- RAILS_PG goes high when the last supply reports \"good\" (the power sheet). U401 then pulls XLT_OE_N low, and the translator's outputs come on.\n"
         "- Until then R400 holds that line at VADJ: the outputs are off, and the module's lines rest where their own resistors put them.", cols=62)
    why(19.05, 266.7, "WHY HOLD THE LINES BACK\nA chip whose supply has not come up must not be driven: current creeps in through its input. And a word that is "
        "written into a synthesizer without a supply is lost.", cols=62)

    # ---- the module's side of U400 -------------------------------------------------------------------------------
    for k in (1, 2):                                       # the SPI clock and data go to every SPI part
        b = xy(u, "B%d" % k)
        r = "R40%d" % (4 + k)
        far = ser(r, b[0], b[1], text="above" if k == 1 else "below", lead=6 * G)
        tag(b[0] + G, b[1], netof("U400", "B%d" % k), up=k == 1)
        port(far[0], far[1], netof(r, "2"), face="right", shape="output")
    # the decoder: three address lines from the expander (D+2), the strobe from the FPGA
    b3 = xy(u, "B3")
    xd = b3[0] + 25 * G
    d = chip("U402", xd, b3[1], pin="A")
    for pin in ("A", "B", "C"):
        q = xy(d, pin)
        W(q, (q[0] - 5 * G, q[1]))
        port(q[0] - 5 * G, q[1], netof("U402", pin), face="left", shape="input", size=1.0)
    W(xy(u, "B6"), xy(d, "G1"))
    b6 = xy(u, "B6")
    down("R403", b6[0] + 3 * G, b6[1])
    tag(b6[0] + 7 * G, b6[1], netof("U400", "B6"), up=False)
    for k in (7, 8):
        b = xy(u, "B%d" % k)
        net = netof("U400", "B%d" % k)
        W(b, (b[0] + 8 * G, b[1]))
        port(b[0] + 8 * G, b[1], net, face="right", shape="output")
        down("R409" if k == 7 else "R402", b[0] + 3 * G, b[1])
    finish(u)
    xn = 19.05
    note(xn, 60.96, "U400, SN74AXC8T245: eight wires in at one voltage, the same eight out at another.\n"
         "- VCCA is the FPGA's voltage, VCCB is 3.3 V.\n- DIR1 high and DIR2 low turn all eight the same way, FPGA to module.\n- OE is active low.", cols=54)
    why(xn, 81.28, "WHY A TRANSLATOR\nAn FPGA pin at 1.8 V gives a 1.8 V \"high\". A 3.3 V chip may take that for a low, and in the other direction its 3.3 V would "
        "harm the pin.", cols=54)
    why(xn, 97.79, "WHY ONLY THE SLOW LINES\nA translator takes some nanoseconds, and not always the same number. The message has no time for it: its lines run as LVDS pairs from "
        "the comparators straight to the connector.", cols=54)
    why(xn, 114.3, "WHY 330 ohm IN THE CLOCK AND THE DATA\nThe clock's wire is 280 mm long and serves nine chips. The translator's edge takes less than a nanosecond; without the "
        "resistor it would come back from the far ends and ring by 1.2 V, enough for a chip to count one edge twice. With it, 0.12 V (simulated). The price: 5 MHz at most.", cols=54)
    why(xn, 140.97, "WHY 2.2 kohm TO GROUND AT THREE LINES\nAn FPGA that is not yet loaded pulls its pins up, weakly. 2.2 kohm is stronger: the transmitter stays silent and no chip is "
        "selected until a program asks for it.", cols=54)
    note(xn, 160.02, "A3 to A5 are spare. An open input drifts, so they are grounded.", cols=54)

    decouple(d, ["VCC"], ["C403"], side=+1)
    grounds(d, ["GND"])
    # the selects
    # (rev C) 100 ohm at each output: an edge of a nanosecond on a line of 90 to 140 mm
    for i, pin in ((0, "Y0"), (1, "Y1"), (4, "Y4"), (5, "Y5"), (7, "Y7")):
        run(d, pin, "s:R%d" % (410 + i))
    y7 = xy(d, "Y7")
    sig(y7[0] + 1.27, y7[1] + 9.0, "Rests at 3.3 V; 0 V says \"you\"", at=(y7[0] + G + 1.27, y7[1]), cols=22)
    att = chip("U403", xy(d, "Y2")[0] + 24 * G, xy(d, "Y2")[1], pin="1A")
    for pin, r, q in (("Y2", "R412", "1A"), ("Y3", "R413", "2A")):
        p = xy(d, pin)
        W(p, (p[0] + 7 * G, p[1]))
        e = ser(r, p[0] + 7 * G, p[1], lead=G)
        W(e, xy(att, q))
        tag(p[0] + G, p[1], netof("U402", pin), size=0.7)
    tag(xy(d, "Y2")[0] + 14 * G, xy(d, "Y2")[1], "SEL_ATT_RX_N")
    tag(xy(d, "Y3")[0] + 14 * G, xy(d, "Y3")[1], "SEL_ATT_TX_N")
    decouple(att, ["VCC"], ["C404"], side=+1)
    for pin in ("1Y", "2Y"):
        run(att, pin, "s:" + ("R418" if pin == "1Y" else "R419"))
    finish(att)
    note(322.58, 57.15, "U403, SN74LVC2G04, two inverters: an attenuator's latch line must rest low, where the decoder's outputs rest high.", cols=54)
    adc = chip("U407", xy(d, "Y6")[0] + 27 * G, xy(d, "Y6")[1], pin="B", mirror="y")
    p = xy(d, "Y6")
    W(p, (p[0] + 7 * G, p[1]))
    e = ser("R416", p[0] + 7 * G, p[1], lead=G)
    W(e, xy(adc, "B"))
    tag(p[0] + G, p[1], netof("U402", "Y6"), size=0.7)
    tag(p[0] + 14 * G, p[1], "CS_ADC_M_N")
    decouple(adc, ["VCCB"], ["C471"], side=-1, first=6 * G)
    decouple(adc, ["VCCA"], ["C470"], side=+1)
    qa = xy(adc, "A")
    W(qa, (qa[0] + 9 * G, qa[1]))
    port(qa[0] + 9 * G, qa[1], "CS_ADC_N", face="right", shape="output")
    up("R407", qa[0] + 4 * G, qa[1])
    qd = xy(adc, "DIR")
    W(qd, (qd[0] + 2 * G, qd[1]))
    gnd(qd[0] + 2 * G, qd[1], rot=90)
    finish(adc)
    note(302.26, 186.69, "U407, SN74AXC1T45, one wire from 3.3 V down to VADJ. The fast ADC's digital side is at VADJ, because its data go straight to the FPGA; so its select must be "
         "at VADJ too. R407 keeps it unselected while the translator is off.", cols=54)
    finish(d)
    note(210.82, 193.04, "U402, SN74LVC138A: three address lines name one of eight outputs. The one that is named goes low while the strobe (G1) is high; the others stay high.\n"
         "- Y0, Y1: receive and transmit synthesizer\n- Y2, Y3: receive and transmit attenuator\n- Y4: the three threshold DACs, one chain\n- Y5: the DAC that steers the oscillator\n"
         "- Y6: the fast ADC\n- Y7: the slow ADC", cols=58)
    # ---- why it is built so -------------------------------------------------------------------------------------------
    xw = 398.78
    why(xw, 60.96, "WHY A DECODER\nAll parts hang on the same clock and data wires, and each must be told when it is meant: eight selects. The connector has no eight pins to give; it has one, for a strobe.", cols=44)
    why(xw, 85.09, "WHY A STROBE AS WELL\nThree address lines never change at quite the same time. Without a strobe a wrong output would twitch on the way, and a synthesizer takes every "
        "such twitch for the end of a word.", cols=44)
    why(xw, 111.76, "WHY THE ADDRESS MAY COME BY THE SLOW ROAD\nIt comes from an I2C expander and is set while the strobe is low, so nobody hurries. It saves three pins of the connector, and two of them "
        "carry an input from the lab (IN2).", cols=44)
    why(xw, 138.43, "WHY 100 ohm AT EVERY SELECT\nAn edge of 1 ns is some 150 mm long on the board, and these lines are 90 to 140 mm. 100 ohm at the start swallows what comes back "
        "from the far end.", cols=44)
    why(xw, 165.1, "WHY AN ATTENUATOR NEEDS IT THE OTHER WAY UP\nIt shifts in whatever is on the bus, for whomever it was meant, and passes it on while its latch line is high. So that line rests "
        "low and gets one short pulse after its own word.", cols=44)
    warn(302.26, 208.28, "R403 HOLDS THE STROBE LOW\nwhile the translator is off: no part is selected before the rails are good. While the FPGA loads after power-up, at most the slow ADC is; when it is loaded again, the part last addressed. Without a clock nothing is written.", cols=54)

    # ---- the lines to the FPGA --------------------------------------------------------------------------------
    one_line("U405", 144.78, 223.52, ("C450", "C451"), "fpga")
    note(115.57, 251.46, "U405, SN74AXC1T45, one wire the other way: DIR low, from B (3.3 V) to A (VADJ).", cols=60)
    why(115.57, 264.16, "WHY ONE WIRE IS ENOUGH FOR ALL ANSWERS\nOnly the threshold DACs and the slow ADC answer here, and each lets go of the wire when it is not selected. The fast ADC "
        "stands on the FPGA's side of the translator and needs none.", cols=60)
    sch.SIZE = 2.0
