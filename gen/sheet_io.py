#!/usr/bin/env python3
"""The sheet "where the FPGA's slow lines cross into the module": the level translators, the select decoder, the
attenuators' latch lines. The FPGA's side (VADJ) is on the left, the module's side (3.3 V) on the right."""
from sch import *      # noqa: F401,F403
import sch
from sch_cells import run

PAPER = "A3"
TITLE = "where the FPGA's slow lines cross into the module"


def one_line(ref, x, y, caps, toward, text, pull=None):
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
    about(u, text, cols=56)
    return u


def draw(c):
    title(25.4, 27.94, "Where the FPGA's slow lines cross into the module")
    text(25.4, 34.29, "left: the carrier's side, at VADJ (1.2 to 3.3 V, the carrier's choice)      "
                        "right: the module's side, at 3.3 V", size=1.5)

    # ---- eight lines from the FPGA: U400 ------------------------------------------------------------------------
    x0, y0 = 119.38, 73.66
    u = chip("U400", x0, y0, pin="A1")
    for k in (1, 2, 6, 7):                                 # A1, A2, A6, A7 come from the connector
        a = xy(u, "A%d" % k)
        W(a, (a[0] - 4 * G, a[1]))
        if k == 7:                                         # TX_ON: held low until the FPGA drives it, as the transmit enable
            down("R408", a[0] - 4 * G, a[1], text="left")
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
    note(a8[0] - 30 * G, a8[1] + 5 * G, "2.2 kohm to ground: stronger than the pull-up of an unconfigured FPGA "
         "pin, so the transmitter and the outputs stay off until the FPGA drives this line.", cols=44)
    # direction and enable
    d1, d2, oe = xy(u, "DIR1"), xy(u, "DIR2"), xy(u, "OE")
    decouple(u, ["VCCA"], ["C400"], side=-1, first=6 * G)
    decouple(u, ["23", "24"], ["C401"], side=+1)
    grounds(u, ["12", "13"])
    # the enable: U401 pulls it low when the rails are good
    e = chip("U401", oe[0] - 20 * G, oe[1] + 6 * G, pin="Y")
    ey = xy(e, "Y")
    W(ey, (oe[0] - 4 * G, ey[1]), (oe[0] - 4 * G, oe[1]), oe)
    up("R400", oe[0] - 9 * G, ey[1], text="left")
    tag(oe[0] - 13 * G, ey[1], "XLT_OE_N")
    ea = xy(e, "A")
    W(ea, (ea[0] - 4 * G, ea[1]))
    port(ea[0] - 4 * G, ea[1], "RAILS_PG", face="left", shape="input")
    decouple(e, ["VCC"], ["C402"], side=+1)
    finish(e)
    about(e, "SN74LVC1G06, an inverter with an open-drain output.\n"
             "- RAILS_PG goes high when every regulator reports its rail good (the power sheet).\n"
             "- Its output then pulls XLT_OE_N low and the translator's outputs come on.\n"
             "- Until then R400 holds XLT_OE_N at VADJ: the translator's B side is off and the module's lines "
             "rest where their own resistors put them.", cols=58)

    # ---- the module's side of U400 -------------------------------------------------------------------------------
    for k in (1, 2):                                       # the SPI clock and data go to every SPI part
        b = xy(u, "B%d" % k)
        r = "R40%d" % (4 + k)
        far = ser(r, b[0], b[1], text="above" if k == 1 else "below", lead=6 * G)
        tag(b[0] + G, b[1], netof("U400", "B%d" % k), up=k == 1)
        port(far[0], far[1], netof(r, "2"), face="right", shape="output")
    # the decoder: three address lines from the expander (D+2), the strobe from the FPGA
    b3 = xy(u, "B3")
    xd = b3[0] + 16 * G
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
    about(u, "SN74AXC8T245, an eight-bit level translator with two supplies.\n"
             "- What it is for: the FPGA's bank is at VADJ, whatever the carrier sets (1.8 V on most); the module's "
             "logic is at 3.3 V. Each A pin's level is repeated on its B pin at the other supply.\n"
             "- Direction: DIR1 high and DIR2 low make all eight lines run from A to B, FPGA to module.\n"
             "- What crosses here, all slow lines:\n"
             "- - the SPI clock and data, each through 330 ohm: the clock runs 283 mm to nine chips, and the edge as it "
             "leaves the chip would ring back through their thresholds (sim/slow_lines.py). At most 5 MHz;\n"
             "- - the select strobe (D+2: the three address lines come from the I2C expander on the housekeeping "
             "sheet, set before each strobe; A3 to A5 are grounded);\n"
             "- - TX_ON (rev C: transmit or receive; the loop hold moved to an expander) and the transmit enable.\n"
             "- Nothing on the fast path passes through it: the fast lines are LVDS pairs straight to the "
             "connector.\n"
             "- OE is active low and is held off until the module's rails are good.\n"
             "- With a supply missing or OE high, the B pins are open: the 10 kohm resistors then hold the strobe, "
             "TX_ON and the transmit enable low.", cols=64, dy=8 * G)

    decouple(d, ["VCC"], ["C403"], side=+1)
    grounds(d, ["GND"])
    # the selects
    # (rev C) 100 ohm at each output: an edge of a nanosecond on a line of 100 to 200 mm
    for i, pin in ((0, "Y0"), (1, "Y1"), (4, "Y4"), (5, "Y5"), (7, "Y7")):
        run(d, pin, "s:R%d" % (410 + i))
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
    about(att, "SN74LVC2G04, two inverters.\n"
               "- A PE43711 attenuator takes its serial word while its latch line LE is low and applies it on the "
               "rising edge: its LE is the decoder's select inverted, resting low.", cols=52)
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
    finish(adc)
    about(adc, "SN74AXC1T45, a one-bit level translator, here from 3.3 V down to VADJ.\n"
               "- The fast ADC's digital side is at VADJ (its data go straight to the FPGA), so its serial port "
               "is too: its select comes from the 3.3 V decoder through this part.\n"
               "- DIR low: B to A. R407 keeps the ADC deselected while the translator is off.", cols=56)
    finish(d)
    about(d, "SN74LVC138A, a 3-to-8 line decoder.\n"
             "- What it is for: three address lines (from the I2C expander, D+2) and one strobe from the FPGA select "
             "one of eight SPI parts, instead of eight select lines through the connector.\n"
             "- The addressed output goes low while the strobe (G1) is high; all eight rest high.\n"
             "- Y0, Y1: the receive and transmit synthesizers.\n"
             "- Y2, Y3: the two attenuators (through U403).\n"
             "- Y4: the threshold DACs. Y5: the VCXO's DAC.\n"
             "- Y6: the fast ADC (through U407). Y7: the telemetry ADC.\n"
             "- R403 holds the strobe low while the translator is off: nothing is selected.", cols=58, dy=10 * G)

    # ---- the lines to the FPGA --------------------------------------------------------------------------------
    one_line("U405", 119.38, 231.14, ("C450", "C451"), "fpga",
             "SN74AXC1T45, a one-bit level translator: the SPI data back to the FPGA.\n"
             "- DIR low: B (3.3 V) to A (VADJ).\n"
             "- MISO_M is shared by every SPI part that answers; each releases it when not selected.")
