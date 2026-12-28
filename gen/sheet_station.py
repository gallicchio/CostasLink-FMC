#!/usr/bin/env python3
"""The station clock (rev C): the Si549 and its bus, the buffer, the three flip-flops and their buffers, the two jacks."""
from sch import *      # noqa: F401,F403
import sch
import sheet_power
from sch_cells import run, shunt, orphans

PAPER = "A0"
TITLE = "the station clock"
G = 2.54


def finish_pair(u, p, n, rp, rn, across):
    run(u, p, "_ _ _", size=0.9)
    run(u, n, "_ _ _", size=0.9)
    a, b = xy(u, p), xy(u, n)
    x = a[0] + 3 * G
    t, e = V(across, x, (a[1] + b[1]) / 2.0, text="right")
    W(t, (x, a[1]))
    W(e, (x, b[1]))
    J(x, a[1])
    J(x, b[1])
    # the two pull-downs under the lower line, the upper one's on its own drop left of the bridge
    x2 = a[0] + 6 * G
    down(rn, x2, b[1], drop=G)
    y0 = b[1] + 8 * G
    port(a[0], y0, netof(u.ref, p), face="left", size=0.8)
    W((a[0], y0), (a[0] + 2 * G, y0))
    down(rp, a[0] + 2 * G, y0, drop=0.0)


def logic_buffer(c, ref, x, y, caps, rows):
    u = chip(ref, x, y)
    decouple(u, ["2", "6", "14", "18", "8", "23"], caps, side=-1, first=7 * G)
    for pin, items, kw in rows:
        run(u, pin, items, **kw)
    finish(u, size=1.0)
    return u


def guard(ref, x, y):
    u = chip(ref, x, y, pin="A")
    n = ref[1:]
    run(u, "A", "_ _ _ d:R" + n)
    decouple(u, ["VCC"], ["C" + n], side=+1)
    finish(u, size=1.0)
    return u


def draw(c):
    title(25.4, 27.94, "The station clock: one 250 MHz oscillator steered by the FPGA, and what is made from it")

    # ---- supply ---------------------------------------------------------------------------------------------------------
    u = sheet_power.ldo94("150", 101.6, 76.2, en_port="ST_EN", bead="FB1500")
    about(u, "TPS7A94, 3.30 V, 1 A: the station clock's own supply, off at rest (ST_EN, from the expander U1203). Off during position "
             "verification, or for a board without these parts.", cols=50, dy=4 * G)
    orphans(["R1501", "R1505"], 60.0, 127.0, pitch=26 * G)

    # ---- the bus ----------------------------------------------------------------------------------------------------------
    u = chip("U1501", 114.3, 198.12)
    run(u, "SCL1", "s:R1510")
    run(u, "SDA1", "", shape="bidirectional")
    run(u, "VREF1", "d:C1508", end="flag")
    run(u, "SCL2", "u:R1511 s:R1513", shape="output")
    run(u, "SDA2", "u:R1512 s:R1514", shape="bidirectional")
    a, b = xy(u, "VREF2"), xy(u, "EN")
    W(b, (b[0] + G, b[1]), (b[0] + G, a[1]))
    run(u, "VREF2", "d:C1507 _ s:R1507", end="flag", name=False)
    tee(a[0] + G, a[1])
    tag(a[0] + 4 * G, a[1], "ST_BUS_EN", size=0.8)
    finish(u, size=1.0)
    about(u, "PCA9306, a two-wire level shifter: the FPGA's lines (VADJ) to the oscillator's 3.3 V. It stands open while either side has no "
             "supply. The 4.7 kohm on the FPGA's side are at the connector: they are also the strap that says rev C.", cols=50, dy=4 * G)

    # ---- the oscillator ------------------------------------------------------------------------------------------------------
    u = chip("Y1510", 330.2, 198.12)
    d = xy(u, "VDD")
    yb = d[1] - 6 * G
    W(d, (d[0], yb))
    W((d[0], yb), (d[0] - 4 * G, yb), (d[0] - 8 * G, yb))
    down("C1510", d[0] - 8 * G, yb, text="left")
    down("C1511", d[0] - 4 * G, yb, text="left")
    e = ser("FB1510", d[0], yb, lead=2 * G)
    tag(d[0] - 2 * G, yb, "3V3_SI", size=0.8)
    W(e, (e[0] + G, e[1]), (e[0] + G, e[1] - G))
    flag("3V3_ST", e[0] + G, e[1] - G)
    run(u, "CLK+", "_ _ _ _")
    run(u, "CLK-", "_ _ _ _")
    shunt(u, "CLK+", "CLK-", "R1515", off=5 * G)
    finish(u, size=1.0)
    about(u, "Si549, 250 MHz, LVDS: the station's time. The FPGA steers it over the bus in steps far under a part in 10^10. It is bought "
             "and sent in; left off, the VCXO takes its place at the buffer. 549BACB001937ACG has its enable on pad 1, low (50k inside), "
             "and wakes at 125 MHz: the program sets 250. A 549BACC... has it on pad 2, high. Both fit.", cols=50, dy=4 * G)

    # ---- the buffer -----------------------------------------------------------------------------------------------------------
    u = chip("U1520", 558.8, 198.12)
    decouple(u, ["VDD"], ["C1520", "C1521"], side=+1)
    run(u, "IN0_P", "")
    run(u, "IN0_N", "")
    run(u, "IN1_P", "s:C1523 s:R1522", name=True)
    n1, vr = xy(u, "IN1_N"), xy(u, "VAC_REF")
    W(n1, (n1[0] - 2 * G, n1[1]), (n1[0] - 2 * G, vr[1]))
    run(u, "VAC_REF", "_ d:C1522")
    for pin, cap in (("OUT0_P", "C1524"), ("OUT0_N", "C1525"), ("OUT1_P", "C1526"), ("OUT1_N", "C1527")):
        run(u, pin, "s:" + cap)
    run(u, "OUT2_P")
    run(u, "OUT2_N")
    run(u, "OUT3_P")
    run(u, "OUT3_N")
    finish(u, size=1.0)
    about(u, "LMK1D1204, an LVDS buffer: from the Si549 (rest) or the VCXO. Output 0: the FPGA's second clock, on GBTCLK0. Output 1: the "
             "flip-flops' clock. Output 2: the calibration tone.", cols=56, dy=4 * G)
    orphans(["R1523", "R1528", "R1524", "R1525", "R1526", "R1527", "C1528"], 480.0, 330.2, pitch=22 * G)
    note(480.0, 340.0, "R1523 ends the VCXO's line and biases input 1. R1524 to R1527: the end of the flip-flops' clock line, 50 ohm a leg on a "
                       "bias of 2.48 V, because an MC100EP52 wants the upper side of a pair at 2.0 V or more.", cols=70)
    guard("U1529", 881.38, 330.2)

    # ---- the three flip-flops ----------------------------------------------------------------------------------------------------
    rows = (("U1530", 1530, 431.8, "divide by two: 125 MHz for the synthesizers. Its data is its own inverse output; the outputs' names are turned."),
            ("U1540", 1540, 558.8, "the clean clock (10 MHz, 125 MHz or any pattern): the FPGA's OUT4 taken over by the 250 MHz. Data on D-, so Q- is the P leg: the pins then face the buffer's in order."),
            ("U1550", 1550, 685.8, "the clean 1 PPS: the FPGA's OUT5 taken over by the 250 MHz. Data on D-, as above."))
    for ref, b, y, txt in rows:
        u = chip(ref, 508.0, y)
        decouple(u, ["VCC"], ["C%d" % b], side=+1)
        finish_pair(u, "Q+", "Q-", "R%d" % b, "R%d" % (b + 1), "R%d" % (b + 2))
        run(u, "CLK+")
        run(u, "CLK-")
        run(u, "D+")
        run(u, "D-")
        finish(u, size=1.0)
        about(u, "MC100EP52, an LVPECL flip-flop: " + txt, cols=44, dy=2 * G, dx=-30.0)
    for n, b, y in (("CLK", 1540, 558.8), ("PPS", 1550, 685.8)):
        u = chip("U%d" % (b + 1), 203.2, y, pin="A")
        run(u, "A", "s:R%d" % (b + 3))
        decouple(u, ["VCC"], ["C%d" % (b + 1)], side=+1)
        x, yy = run(u, "Y", "s:R%d _ d:R%d" % (b + 4, b + 6), end="none")
        W((x, yy), (x + 5 * G, yy))
        up("R%d" % (b + 5), x + 5 * G, yy)
        W((x + 5 * G, yy), (x + 9 * G, yy))
        port(x + 9 * G, yy, n + "_D", face="right", shape="output", size=1.0)
        finish(u, size=1.0)
        about(u, "SN74LVC1G34, a buffer that may stand unpowered. Three resistors bring its 3.3 V swing to 1.83 and 2.57 V about the 2.20 V "
                 "of the other data leg.", cols=44, dy=3 * G)
    orphans(["R1560", "R1561", "C1560"], 81.28, 749.3, pitch=20 * G)

    u = sheet_power.ldo94("159", 787.4, 76.2, en_port="ST_EN", bead="FB1590")
    about(u, "TPS7A94, 3.30 V: the two jacks' drivers alone, so that 125 MHz into 50 ohm stays out of the flip-flops' supply. On with the station "
             "clock's; its power-good joins that one's.", cols=50, dy=4 * G)
    # ---- their buffers, the jacks -----------------------------------------------------------------------------------------------------
    b = [("CLKin", "", {}), ("CLKin*", "", {})]
    u = logic_buffer(c, "U1535", 787.4, 431.8, ["C1535", "C1536", "C1537"],
                     b + [("CLKout0", "d:R1580", {}), ("CLKout1", "d:R1581", {}), ("CLKout2", "d:R1582", {})])
    about(u, "LMK00105: 125 MHz as 3.3 V logic at 50 ohm for three multiplexers: the transmit reference, REF OUT, the receive reference.",
          cols=50, dy=4 * G)
    u = logic_buffer(c, "U1545", 787.4, 558.8, ["C1565", "C1566", "C1567"], b + [("CLKout0", "", dict(end="jack", jackref="J1540"))])
    about(u, "CLK OUT: 3.3 V logic at 50 ohm, up to 125 MHz.", cols=50, dy=4 * G)
    u = logic_buffer(c, "U1555", 787.4, 685.8, ["C1570", "C1571", "C1572"],
                     b + [("CLKout0", "s:R1576", {}), ("CLKout1", "s:R1577", {}), ("CLKout2", "s:R1578", dict(end="jack", jackref="J1550"))])
    about(u, "1 PPS OUT: three outputs joined over 10 ohm each, 20 ohm: about 2.4 V into 50 ohm.", cols=50, dy=4 * G)
    for ref, y in (("U1538", 431.8), ("U1568", 558.8), ("U1573", 685.8)):
        guard(ref, 990.6, y)
