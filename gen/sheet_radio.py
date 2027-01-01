#!/usr/bin/env python3
"""Rev C's switches, on one sheet: where each synthesizer's reference comes from, transmit or receive, the tone of known phase
into the receiver, the transmitter's delay watched at the antenna jack, the outputs' enables and the look back at them, the two
expanders and the four thermometers behind it all. Each section is a frame; what leaves one is a wire where it goes to its
neighbour and a named port where it goes to another sheet."""
from sch import *      # noqa: F401,F403
import sch

PAPER = (1026.0, 660.0)
TITLE = "reference choice, T/R switch, tone, watches"
G = 2.54
N = None
# Three chips that only this sheet has, arranged for its chains: what comes in on the left, what goes out on the right, and rows
# far enough apart that the parts of each line hang on it.
ARRANGE = {
    # the pairs in use on the right, the one to the monitor on top; the twelve open outputs in a row at the bottom
    "NB7L1008": dict(w=50.8, left=["3"] + [N] * 5 + ["6"] + [N] * 6 + ["4", N, "5"],
                     right=["29"] + [N] * 5 + ["28"] + [N] * 5 + ["31"] + [N] * 5 + ["30"],
                     top=["1", "8", "9", "16", "18", "23", "25", "32"],
                     bottom=["2", "7", "17", "24", "33", N] + [str(k) for k in (27, 26, 22, 21, 20, 19, 15, 14, 13, 12, 11, 10)]),
    "LTC5510": dict(w=20.32, left=["15", N, N, "14"] + [N] * 5 + ["2", N, N, "3"] + [N] * 4 + ["5", N, N, "8"],
                    right=["11"] + [N] * 8 + ["10"] + [N] * 8 + ["1"], top=["6", "7"],
                    bottom=["4", "9", "12", "13", "16", "17"]),
    "ADS1115": dict(w=20.32, left=["4"] + [N] * 8 + ["5"] + [N] * 8 + ["6", N, "7"],
                    right=["10", N, "1", N, "9", N, N, "2"], top=["8"], bottom=["3"]),
}


# ---- small things every section uses ---------------------------------------------------------------------------------------------
def inlet(p, net, dx=2 * G, size=1.0, shape="input"):
    """A line from another sheet into the pin at `p`, from the left."""
    W((p[0] - dx, p[1]), p)
    port(p[0] - dx, p[1], net, face="left", shape=shape, size=size)


def outlet(p, net, dx=2 * G, size=1.0, shape="output"):
    W(p, (p[0] + dx, p[1]))
    port(p[0] + dx, p[1], net, face="right", shape=shape, size=size)


def low(p, r, net, dx=5 * G, reach=2 * G, text="left"):
    """A control line from another sheet, held low at rest by a resistor to ground that hangs on it at the gate."""
    n = (p[0] - dx, p[1])
    W(p, n)
    down(r, n[0], n[1], text=text)
    inlet(n, net, reach)
    return n


def gate(ref, x, y, cap, pin=None, value_right=False):
    """A logic gate with its capacitor at its supply pin, clear of the body. value_right: the part's name to the right of the
    ground pin, where a wire comes down on the left."""
    kw = {}
    if value_right:
        v, w = sch.M.parts[ref].value, sch.kisch.text_w
        kw = dict(justify="right", ref_at=(x - 8.89, y - 6.35), val_at=(x + 2.0 + w(v, 1.27), y + 5.7))
    u = chip(ref, x, y, pin=pin, **kw)
    wide = box_of(u)[2] - u.x > 9
    decouple(u, ["VCC"], [cap], side=+1, first=(5 if wide else 4) * G)
    return u


def vtag(x, y, net, right=True, size=0.8):
    """The name of a wire that stands upright: its flag beside the wire."""
    e = (x + (1.27 if right else -1.27), y)
    W((x, y), e)
    J(x, y)
    port(e[0], e[1], net, face="right" if right else "left", size=size)


def line(p, q, net, up=True, at=G, size=0.8):
    """A straight wire from p to q, named near its start."""
    W(p, q)
    tag(min(p[0], q[0]) + at, p[1], net, up=up, size=size)
    return q


# ---- 1: the references --------------------------------------------------------------------------------------------------------------
def references(x0, y0):
    section(x0, y0, 302.26, 279.4, "WHICH CLOCK A SYNTHESIZER FOLLOWS", "four sources -> a tree of gates -> a synthesizer")
    row = [y0 + 45.72 + 20 * G * k for k in range(5)]
    px = x0 + 162.56                                            # the first column's input pins
    xt, xr, xv = px - 12 * G, px - 14 * G, px - 16 * G          # the sources' rails: TCXO, REF IN, VCXO
    out, first, todo = {}, {}, []
    for k, (refs, st, sels, rs, mids, dst) in enumerate((
            (("U1601", "U1602", "U1603"), "ST125_TX", ("REF_SEL", "TX_ST", "TX_GRP"), (None, "R1603", "R1604"), ("TXM_A", "TXM_B"), "REF_TX_SRC"),
            (("U1604", "U1605", "U1606"), "ST125_RO", ("RO_SEL", "RO_ST", "RO_GRP"), ("R1605", "R1606", "R1607"), ("ROM_A", "ROM_B"), "REFOUT_SRC"))):
        a = gate(refs[0], px + 15.24, row[2 * k], "C" + refs[0][1:])
        b = gate(refs[1], px + 15.24, row[2 * k + 1], "C" + refs[1][1:])
        z = gate(refs[2], px + 15.24 + 71.12, (row[2 * k] + row[2 * k + 1]) / 2.0, "C" + refs[2][1:])
        for u, s, r in ((a, sels[0], rs[0]), (b, sels[1], rs[1]), (z, sels[2], rs[2])):
            if r:
                low(xy(u, "A/B"), r, s)
            else:
                inlet(xy(u, "A/B"), s, 7 * G)
        inlet(xy(b, "B"), st)
        first[k] = (xy(a, "A"), xy(a, "B"), xy(b, "A"))
        ya, yb = xy(a, "Y"), xy(b, "Y")
        xm = xy(z, "A")[0] - 12 * G
        tag(ya[0] + G, ya[1], mids[0], size=0.8)
        tag(yb[0] + G, yb[1], mids[1], size=0.8)
        Z(ya, xy(z, "A"), xm)
        Z(yb, xy(z, "B"), xm)
        o = xy(z, "Y")
        outlet(o, dst, 5 * G)
        out[dst] = (o[0] + 4 * G, o[1])                         # where the green box points: past the capacitor's name
        todo += [a, b, z]
    # the rails, one source each, from the ports on the left to both trees
    for i, (x, net) in enumerate(((xt, "TCXO_OUT"), (xr, "REFIN_SQ"))):
        p, q = first[0][i], first[1][i]
        W((x, p[1]), p)
        W((x, p[1]), (x, q[1]), q)
        J(x, p[1])
        inlet((x, p[1]), net, x - (xv - 2 * G))
    # the VCXO: its gate, then its rail
    p, q = first[0][2], first[1][2]
    yr = row[4] - 7.62                                          # the receive multiplexer's upper input
    u = gate("U1600", xv - 33.02 - 12.7, yr - 13 * G + 2.54, "C1600", value_right=True)
    oe, a, y = xy(u, "OE"), xy(u, "A"), xy(u, "Y")
    e = (y[0] + 4 * G, y[1])
    line(y, e, "VCXO_B")
    down("R1601", e[0], e[1])
    e = ser("R1602", e[0], e[1], lead=2 * G)
    W(e, (xv, e[1]), (xv, p[1]), p)
    W((xv, q[1]), q)
    J(xv, q[1])
    vtag(xv, p[1] + 6 * G, "VCXO_M", right=False)
    for z in todo:
        finish(z, size=1.0)
    n = (oe[0] - 2 * G, oe[1])
    m = (n[0], n[1] + 9 * G)
    W(oe, n, m, (m[0] - 3 * G, m[1]))
    up("R1600", m[0] - 3 * G, m[1], text="left")
    inlet((m[0] - 3 * G, m[1]), "VCXO_B_EN_N", 2 * G)
    xo = a[0] - 16 * G
    W(a, (xo, a[1]))
    port(xo, a[1], "VCXO_OUT", face="left", shape="input", size=1.0)
    finish(u)
    # the receive synthesizer's choice
    r = gate("U1607", px + 15.24, row[4], "C1607")
    W((xo + 2 * G, a[1]), (xo + 2 * G, yr), xy(r, "A"))
    J(xo + 2 * G, a[1])
    inlet(xy(r, "B"), "ST125_RX")
    low(xy(r, "A/B"), "R1608", "RXREF_SEL")
    o = xy(r, "Y")
    outlet(o, "REF_RX_SRC", 6 * G)
    finish(r)

    xn, yn = x0 + 5.08, y0 + 19.05
    note(xn, yn, "THE FOUR SOURCES\n"
         "- TCXO: 25 MHz of the card's own, held steady against heat.\n"
         "- REF IN: a standard from outside, 10 or 25 MHz.\n"
         "- VCXO: 25 MHz that the carrier loop steers after the other station.\n"
         "- 125 MHz: half of the station clock, the clock that stamps the times.", cols=50)
    why(xn, yn + 43.18, "WHY GATES AND NOT ANALOG SWITCHES\nA synthesizer multiplies its reference by 210 to 232, and with it whatever leaks in from another one: 46 dB louder. "
        "A gate drives its output from its own supply and lets nothing back. The 125 MHz and the VCXO's copy are also stopped at their source while nobody uses them.", cols=50)
    why(xn, yn + 83.82, "WHY 125 MHz AND NOT THE STATION CLOCK'S 250\nA MAX2871 takes 210 MHz at most. It divides 125 by 5; the carriers 5.25 and 5.75 GHz are "
        "210 and 230 times that 25 MHz.", cols=50)
    why(xn, yn + 119.38, "WHY A TREE FOR EACH\nREF OUT can show a clock that the transmitter does not use: the VCXO, say, on its way to a counter.", cols=50)
    note(xn, y0 + 234.0, "SN74LVC1G125, a gate that can let go. It sends the VCXO on to the trees and to the station clock only when VCXO_B_EN_N is low. "
         "33 ohm and the gate's own few make a source that suits the line: an echo from the far end stops here.", cols=56)
    note(px + 40.0, row[1] + 8.0, "SN74LVC2G157: one of two inputs to the output; select low takes A. Three of them make a tree. A resistor holds each select low, "
         "so at power-up a tree stands on the TCXO.", cols=52)
    why(px + 60.0, row[4] + 6.0, "WHY THE RECEIVER CHOOSES APART\nAt rest it follows the VCXO, which the loop turns until our carrier is the other station's. When both "
        "stations take turns on one carrier, everything runs on the 125 MHz and the FPGA follows the phase by arithmetic.", cols=48)
    sig(out["REF_TX_SRC"][0] - 4.0, row[0] - 18.0, "At rest: the TCXO, 25 MHz", at=out["REF_TX_SRC"], cols=16)
    sig(out["REFOUT_SRC"][0] - 4.0, row[2] - 2.0, "To the REF OUT jack", at=out["REFOUT_SRC"], cols=16)
    sig(o[0] + 2.0, row[4] - 32.0, "At rest: the VCXO, 25 MHz", at=(o[0] + 4 * G, o[1]), cols=16)


# ---- 2: transmit or receive ------------------------------------------------------------------------------------------------------------
def transmit_receive(x0, y0, xt):
    """xt: where the tone's line comes up from the section below. Returns the place where the monitor's tap leaves to the right."""
    section(x0, y0, 355.6, 205.74, "TRANSMIT OR RECEIVE", "one antenna for both, in turns")
    yrf = y0 + 63.5
    ys = yrf + 11.43
    u = chip("U1615", xt - 16 * G - 3.81 - 1.27, ys, mirror="y")
    decouple(u, ["VDD"], ["C1615"], side=+1)
    grounds(u, ["10", "11", "17"])
    q = xy(u, "EN")
    W(q, (q[0] + G, q[1]))
    gnd(q[0] + G, q[1], rot=90)
    at = {}
    for pin, cap, j, net, jn in (("RF1", "C1617", "J1616", "TR_T", "TR_TX_JACK"), ("RF2", "C1618", "J1617", "TR_R", "TR_RX_JACK")):
        q = xy(u, pin)
        e = (q[0] - 4 * G, q[1])
        line(q, e, net)
        e = ser(cap, e[0], e[1], dx=-1, lead=0.0)
        p = jack(j, e[0] - 9 * G, q[1], face="right")
        W(e, p)
        tag(p[0] + 2 * G, q[1], jn, size=0.8)
        at[pin] = (p[0] + G, p[1])
    # the common line: to the jack, with the tone's way in and the monitor's tap on it
    q = xy(u, "RFC")
    e = (q[0] + 4 * G, q[1])
    line(q, e, "TR_C")
    e = ser("C1616", e[0], e[1], lead=0.0)
    p = jack("J1615", xt + 14 * G, yrf, face="left")
    W(e, p)
    tag(xt - 0.0, yrf, "TR_ANT_JACK", size=0.8)
    b = down("R1720", xt, yrf, drop=2 * G, end=False)
    c = (b[0], b[1] + 3 * G)
    W(b, c)
    vtag(b[0], b[1] + 1.5 * G, "ANT_CAL")
    J(b[0], b[1] + 2 * G)
    W((b[0], b[1] + 2 * G), (b[0] + 4 * G, b[1] + 2 * G))
    down("R1719", b[0] + 4 * G, b[1] + 2 * G, drop=0.0)                 # a charged antenna cable empties here
    c = vser("C1720", c[0], c[1], lead=0.0)
    n2 = (xt + 9 * G, yrf)
    J(*n2)
    ytap = yrf - 7 * G
    W(n2, (n2[0], ytap))
    # the gates
    g1, g2 = ys + 21.5 * G, ys + 39.5 * G
    xg = x0 + 101.6
    a1, a2 = gate("U1610", xg, g1, "C1610"), gate("U1611", xg, g2, "C1611")
    inlet(xy(a1, "A"), "TX_ON_M", 3 * G)
    inlet(xy(a2, "A"), "TX_EN", 3 * G)
    b1, b2 = xy(a1, "B"), xy(a2, "B")
    xa = b1[0] - 12 * G
    W(b1, (xa, b1[1]), (xa, b2[1]), b2)
    J(xa, b1[1])
    low((xa, b1[1]), "R1610", "TR_ARM")
    q, v = xy(a1, "Y"), xy(u, "VCTL")
    W(q, (v[0] + 5 * G, q[1]), (v[0] + 5 * G, v[1]), v)
    tag(q[0] + 3 * G, q[1], "TX_GO", size=0.8)
    q = xy(a2, "Y")
    m = chip("U1612", q[0] + 14 * G, q[1], pin="A")
    decouple(m, ["VCC"], ["C1612"], side=+1)
    line(q, xy(m, "A"), "TX_RUN", at=3 * G)
    q = xy(m, "Y")
    n = (q[0] + 5 * G, q[1])
    W(q, n)
    up("R1611", n[0], n[1])
    outlet(n, "TX_MUTE", 3 * G)
    for z in (a1, a2, m):
        finish(z)

    note(x0 + 5.08, y0 + 18.0, "HMC8038, 0.1 to 6 GHz: one line to either of two. TX_GO high joins ANT to TX, low joins ANT to RX. The side that is off ends in 50 ohm "
         "inside the chip. The side that is off is 51 dB down (typical, 4 to 6 GHz); it settles in 0.17 us.", cols=46)
    why(x0 + 5.08, y0 + 48.0, "WHY THREE JACKS OF ITS OWN\nWith two antennas nothing passes this switch, and nothing is lost in it. With one, short cables bring the "
        "jacks TX and RX here.", cols=46)
    xn, yn = xt + 9.5 * G, y0 + 78.74
    why(xn, yn, "WHY TX_ON ALONE IS NOT ENOUGH\nThe FPGA's TX_ON counts only while software has set TR_ARM, over I2C. TR_ARM rests low: an FPGA that is empty, or "
        "loaded for an older card, cannot transmit by accident.", cols=56)
    why(xn, yn + 27.94, "WHY THE MUTE DOES NOT FOLLOW TX_ON\nSwitching the modulator off and on pushes the transmit synthesizer by some 0.01 ppm (measured on rev A). So the FPGA may "
        "choose in each pause: mute (the message some 82 dB down, the carrier's leak at -51 to -45 dBm at the modulator, some 23 dB more at the TX jack), or leave the modulator on with nothing at its input, and push nothing.", cols=56)
    why(xn, yn + 60.96, "WHY AN OPEN DRAIN FOR THE MUTE\nHigh is mute. The resistor goes to the modulator's own 5 V, so it stays mute also while the 3.3 V logic has no supply.", cols=56)
    warn(xn, yn + 86.36, "NO MORE THAN +27 dBm INTO THE TX SIDE\nWhile it is off, its 50 ohm inside the chip takes the power: 27 dBm at 85 C, 24 dBm at 105 C. "
         "The card's own TX jack gives +20 dBm.", cols=56)
    sig(at["RF1"][0] - 14.0, yrf - 20.0, "TX side: +20 dBm by cable from the TX jack", at=(at["RF1"][0] + 2.54, at["RF1"][1]), cols=24)
    sig(at["RF2"][0] - 6.0, yrf + 40.0, "RX side: by cable to the RX jack", at=(at["RF2"][0], at["RF2"][1]), cols=24)
    return (n2[0], ytap), c


# ---- 3: the tone ---------------------------------------------------------------------------------------------------------------------------
def tone_supply(x, y):
    """The TPS7A94 of the tone: the bead and 10 uF before it, the enable's and power-good's resistors on their lines, the noise
    filter, the divider of its power-good, two 10 uF after it."""
    u = chip("U1660", x, y, pin="1")
    i1, i2 = xy(u, "1"), xy(u, "2")
    W(i2, (i1[0] - G, i2[1]), (i1[0] - G, i1[1]))
    xi = i1[0] - 14 * G
    W(i1, (xi, i1[1]))
    tee(i1[0] - G, i1[1])
    tag(xi + 2 * G, i1[1], netof("U1660", "1"), size=0.8)
    down("C1660", xi, i1[1], text="left")
    e = ser("FB1660", xi, i1[1], dx=-1, lead=3 * G)
    W(e, (e[0] - G, e[1]), (e[0] - G, e[1] - G))
    flag("3V8_SW", e[0] - G, e[1] - G)
    low(xy(u, "EN_UV"), "R1661", "TONE_EN", 5 * G)
    q = xy(u, "PG")
    n = (q[0] - 3 * G, q[1] + 7 * G)
    m = (n[0] - 7 * G, n[1])
    W(q, (n[0], q[1]), n, m)
    up("R1665", m[0], m[1], text="left")
    port(m[0] - 2 * G, m[1], "PG_TONE", face="left", shape="output", size=1.0)
    W(m, (m[0] - 2 * G, m[1]))
    o1, o2, sn, fb = xy(u, "9"), xy(u, "10"), xy(u, "8"), xy(u, "FB_PG")
    xb = o1[0] + G
    W(o2, (xb, o2[1]))
    W(sn, (xb, sn[1]), (xb, o1[1]))
    J(xb, o2[1])
    xf = o1[0] + 4 * G
    xo = xf + 11 * G
    W(o1, (xo, o1[1]), (xo, o1[1] - G))
    J(xb, o1[1])
    flag("3V3_TONE", xo, o1[1] - G)
    t, b = V("R1663", xf, (o1[1] + fb[1]) / 2.0, text="right")
    J(xf, o1[1])
    W(t, (xf, o1[1]))
    W(fb, (xf, fb[1]))
    W(b, (xf, fb[1]))
    down("R1664", xf, fb[1])
    tag(fb[0] + G, fb[1], netof("U1660", "FB_PG"), up=False, size=0.7)
    down("C1665", xf + 4 * G, o1[1])
    down("C1666", xf + 8 * G, o1[1])
    nr = xy(u, "NR/SS")
    nn = (nr[0], nr[1] + 2 * G)
    W(nr, nn, (nn[0] - 3 * G, nn[1]))
    down("R1662", nn[0], nn[1], drop=0.0, text="right")
    down("C1662", nn[0] - 3 * G, nn[1], drop=0.0, text="left")
    port(nr[0], nr[1] + 1.27, netof("U1660", "NR/SS"), face="left", size=0.7)
    finish(u)
    return (xf + 6 * G, o1[1])


def tone(x0, y0, xt, ant, xmon, ymon):
    """The comb's gate, the pad, the two switches and their gates. xt: the line up to the ANT jack, which ends at `ant`; the second
    pair of the gate goes to (xmon, ymon), the monitor's mixer."""
    section(x0, y0, 469.9, 208.28, "A TONE OF KNOWN PHASE", "250 MHz -> fast buffer -> 25 dB pad -> receiver, or ANT jack")
    yq = y0 + 50.8                                             # the upper pair's row; the tone's pair is twelve rows lower
    ytn = yq + 12 * G
    d = chip("U1683", xt - 3 * G - 30.48, ytn, pin="RFC")
    xq = xy(d, "RFC")[0] - 29 * G
    u = chip("U1670", xq, yq, pin="Q1+")
    decouple(u, ["1", "8", "9", "16", "18", "23", "25", "32"], ["C1673", "C1674", "C1675"], side=+1, rise=4 * G)
    grounds(u, ["2", "7", "17", "24", "33"])
    for pin, cap, src, net in (("IN+", "C1670", "STT_P", "TON_P"), ("IN-", "C1671", "STT_N", "TON_N")):
        q = xy(u, pin)
        e = (q[0] - 4 * G, q[1])
        line(q, e, net)
        e = ser(cap, e[0], e[1], dx=-1, lead=0.0)
        inlet(e, src, G)
    a, b = xy(u, "VT"), xy(u, "VREFAC")
    n = (a[0] - 3 * G, b[1])
    W(a, (n[0], a[1]), n)
    W(b, n)
    down("C1672", n[0], n[1], text="left")
    tag(a[0] - 2.5 * G, a[1], "TON_VR", size=0.8)
    # the four outputs: 150 ohm to ground each
    for pin, r in (("Q1+", "R1722"), ("Q1-", "R1723"), ("Q0+", "R1670"), ("Q0-", "R1671")):
        q = xy(u, pin)
        n = (q[0] + 4 * G, q[1])
        line(q, n, netof("U1670", pin))
        down(r, n[0], n[1])
    # the pair for the monitor: out through its block, over the switches, up to the mixer
    q = xy(u, "Q1+")
    e = ser("C1723", q[0] + 4 * G, q[1], lead=4 * G)
    W(e, (xmon, e[1]), (xmon, ymon))
    tag(e[0] + G, e[1], "MON_IN", size=0.8)
    mon = (e[0] + 6 * G, e[1])
    # the tone: block, pad, block, the switch
    q = xy(u, "Q0+")
    e = ser("C1676", q[0] + 4 * G, q[1], lead=3 * G)
    n = (e[0] + 2 * G, e[1])
    line(e, n, "TONE_AC", at=0.0)
    down("R1672", n[0], n[1])
    comb = (n[0] + G, n[1])                                     # where the green boxes point: beside the names on the wire
    e = ser("R1673", n[0], n[1], lead=2 * G)
    n = (e[0] + 2 * G, e[1])
    line(e, n, "TONE_PAD", at=0.0)
    down("R1674", n[0], n[1])
    e = ser("C1687", n[0], n[1], lead=2 * G)
    line(e, xy(d, "RFC"), "TONE_SW", at=0.0)
    pad = (xy(d, "RFC")[0] - G, e[1])
    # to the receiver: through the second switch
    q = xy(d, "RF1")
    s = chip("U1680", q[0] + 20 * G, q[1], pin="RF2", mirror="y")
    e = (q[0] + 8 * G, q[1])
    line(q, e, "TONE_RX", at=4 * G)
    e = ser("C1682", e[0], e[1], lead=0.0)
    line(e, xy(s, "RF2"), "INJ_TONE", at=G)
    q = xy(s, "RF1")
    e = (q[0] - 4 * G, q[1])
    line(q, e, "INJ_ST")
    e = ser("C1681", e[0], e[1], dx=-1, lead=0.0)
    inlet(e, "ST_LINE", G)
    q = xy(s, "RFC")
    e = (q[0] + 4 * G, q[1])
    line(q, e, "INJ_C")
    e = ser("C1680", e[0], e[1], lead=0.0)
    outlet(e, "INJ_LINE", 3 * G)
    inj = (e[0] + G, e[1])
    # to the ANT jack: up
    q = xy(d, "RF2")
    W(q, (xt, q[1]), ant)
    vtag(xt, q[1] - 10 * G, "TONE_ANT")
    for sw in (d, s):
        grounds(sw, ["5", "7"])
    # the gates: CAL_ON and one arming line for each way, and the inverses the switches want
    v1, v2, w1, w2 = xy(d, "V1"), xy(d, "V2"), xy(s, "V1"), xy(s, "V2")
    yi = v1[1] + 45.72
    inv = gate("U1681", v1[0] - 11 * G - 12.7, yi, "C1684")
    i1, i2, o1, o2 = (xy(inv, k) for k in ("1A", "2A", "1Y", "2Y"))
    r = gate("U1682", i1[0] - 13 * G, i1[1], "C1683", pin="Y")
    z = gate("U1684", i1[0] - 13 * G, i1[1] + 18 * G, "C1685", pin="Y")
    q = xy(r, "Y")
    n = (q[0] + 10 * G, q[1])
    W(q, i1)
    tag(q[0] + 4 * G, q[1], "CAL_RX", size=0.8)
    yo = v1[1] + 5 * G                                          # CAL_RX over the inverter to the second switch
    W(n, (n[0], yo), (w2[0], yo), w2)
    J(*n)
    W(o1, (w1[0], o1[1]), w1)
    tag(o1[0] + G, o1[1], "CAL_RX_N", size=0.8)
    W(o2, (v1[0], o2[1]), v1)
    tag(o2[0] + G, o2[1], "CAL_ANT_N", size=0.8, up=False)
    q = xy(z, "Y")
    n = (i2[0] - 5 * G, q[1])
    W(q, (v2[0], q[1]), v2)
    W(n, (n[0], i2[1]), i2)
    J(*n)
    tag(q[0] + 4 * G, q[1], "CAL_ANT", size=0.8)
    pa, pz = xy(r, "A"), xy(z, "A")
    xl = pa[0] - 16 * G
    W(pa, (xl, pa[1]), (xl, pz[1]), pz)
    J(xl, pa[1])
    inlet((xl, pa[1]), "CAL_ON", 3 * G)
    low(xy(r, "B"), "R1682", "CAL_RX_ARM")
    low(xy(z, "B"), "R1684", "CAL_ANT_ARM")
    for k in (u, inv, r, z):
        finish(k)

    xn, yn = x0 + 330.2, y0 + 63.5
    why(xn, yn, "WHY A TONE\nHeat changes the delay of amplifiers by picoseconds. So a tone whose phase is known goes in at the receiver's front, as in a radio telescope: "
        "what its phase does on the way to the converter is the receiver's doing, and is subtracted.", cols=72)
    why(xn, yn + 30.48, "WHY A SQUARE WAVE AND NOT ONE MORE SYNTHESIZER\nA square wave of 250 MHz with 50 ps edges holds every odd multiple of it. The 21st and the 23rd are 5.25 and 5.75 GHz, our two "
        "carriers, in step with the clock that stamps the times. A synthesizer would add a loop, and that loop's own drift.", cols=72)
    warn(xn, yn + 66.04, "THE TWO LINES HANG ON THE CLOCK'S DUTY CYCLE\nThey are strongest when it is high half of the time. At 47.6 and 47.8 % (or 52.4 and 52.2 %) one of them is nothing (computed). Measure both on every card.", cols=72)
    why(xn, yn + 96.52, "WHY THE LAST SWITCH TURNS TO THE SILENT TONE WHILE A LINK RUNS\nThe self-test line comes from our own transmitter. At its far end one switch keeps the transmitter out: 66 to 81 dB. "
        "With this one turned away too: 89 to 106 dB. Then the air over the card decides: 69 to 72 dB (all computed).", cols=72)
    xm = xt - 4 * G
    note(xm, yi + 5.08, "SKY13370, twice: one line to either of two. It wants one control high and the other low, always; hence the inverter.\n"
         "- At rest R801 hears the self-test line, and the tone's switch looks at the receiver.\n"
         "- SN74LV1T08: AND gates that read the FPGA's 1.8 V.", cols=60)
    why(xm, yi + 35.56, "WHY GATES, WHEN SOFTWARE COULD SWITCH\nOver I2C a change takes 72 us. CAL_ON, straight from the FPGA, takes less than one: the tone fits into a pause of the link. "
        "Software only says beforehand which way is armed.", cols=60)
    xb = xy(u, "32")[0] + 18 * G
    note(xb, y0 + 17.78, "NB7L1008, a clock buffer with 50 ps edges (ECL).\n- 50 ohm to VT inside at each input; VREFAC sets their middle.\n"
         "- 150 ohm: the current that an open emitter needs.\n- Two of its eight pairs are used.", cols=42)
    why(xt + 4 * G, y0 + 17.78, "WHY 25 dB ARE THROWN AWAY\nAt full strength the tone would push the points of a weak message over their thresholds. And whatever the switches do, "
        "the buffer looks into 50 ohm.", cols=58)
    sig(comb[0] - 8.0, ytn - 24.0, "-27 dBm at 5.25 GHz,\n-29 dBm at 5.75 GHz\n(computed)", at=comb, cols=26)
    sig(pad[0] - 4.0, ytn - 24.0, "25 dB less", at=pad, cols=24)
    sig(inj[0] - 32.0, yq + 3.81, "To R801 at the receiver. There: -84 and -85 dBm, beside a noise of -88 in 200 MHz (computed)", at=inj, cols=32)
    return mon


def supply(x0, y0):
    section(x0, y0, 203.2, 208.28, "THE TONE'S OWN SUPPLY", "off unless wanted")
    out = tone_supply(x0 + 86.36, y0 + 45.72)
    xa, xb, ya, yb = x0 + 5.08, x0 + 104.14, y0 + 109.22, y0 + 157.48
    note(xa, ya, "TPS7A94, a quiet regulator: 3.30 V for the clock buffer and for the monitor's mixer.\n"
         "- 150 uA through 22 kohm set the voltage; 1.5 uF beside it takes the noise out.\n"
         "- 174 and 12.4 kohm: PG says good from 91 %.\n- The bead keeps the 3.8 V converter's ripple out.", cols=48)
    why(xa, yb, "WHY A SUPPLY THAT CAN BE OFF\nA buffer without a supply sends no tone: nothing can creep round a switch into the message. It also saves 0.11 A of the card's 12 V.", cols=48)
    warn(xb, ya, "THE CLOCK FIRST, THEN THIS SUPPLY\nWith no clock at its input the buffer may start to oscillate by itself (its data sheet). When done: the supply first.", cols=48)
    why(xb, yb, "WHY IT STAYS ON THROUGH A MEASUREMENT\nThe mixer hangs on the ANT line. Switched on or off it loads the line a little differently: the carrier's phase there may step by up to 0.6 ps "
        "(computed).", cols=48)
    return out


# ---- 4: the transmitter's delay --------------------------------------------------------------------------------------------------------------
def monitor(x0, y0, tap, xmon):
    """tap: where the ANT line's branch arrives from the left. xmon: the comb's line comes up there. Returns IN+'s height."""
    section(x0, y0, 317.5, 205.74, "OUR OWN DELAY, WATCHED", "tap at ANT -> mixer -> filter -> slow ADC")
    y = tap[1]
    xp = x0 + 63.5
    u = chip("U1720", xp, y, pin="LO+")
    e = (x0 + 3 * G, y)
    W(tap, e)
    e = ser("R1721", e[0], e[1], lead=0.0)
    n = (e[0] + 4 * G, y)
    line(e, n, "MON_TAP")
    e = ser("C1721", n[0], n[1], lead=0.0)
    line(e, xy(u, "LO+"), "MON_LO", at=2 * G)
    lo = (e[0] + G, y)
    decouple(u, ["VCC1", "VCC2"], ["C1725", "C1726", "C1727"], side=-1, rise=5 * G)
    for pin, cap in (("LO-", "C1722"), ("IN-", "C1724")):
        q = xy(u, pin)
        n = (q[0] - 4 * G, q[1])
        line(q, n, netof("U1720", pin), up=False)
        e = ser(cap, n[0], n[1], dx=-1, lead=0.0, text="below")
        gnd(e[0], e[1], rot=270)
    q = xy(u, "IN+")
    W((xmon, q[1]), q)
    q_in = q
    q = xy(u, "EN")
    n = (q[0] - 4 * G, q[1])
    line(q, n, "MON_EN")
    e = ser("R1730", n[0], n[1], dx=-1, lead=0.0, text="below")
    W(e, (e[0] - G, e[1]), (e[0] - G, e[1] - G))
    flag("3V3_TONE", e[0] - G, e[1] - G)
    q = xy(u, "IADJ")
    n = (q[0] - 3 * G, q[1])
    line(n, q, "MON_IADJ", at=0.0)
    down("R1724", n[0], n[1], text="left")
    # the two outputs: bias, a short for what is left of the carrier, then 1 kohm and 100 nF to the converter
    a = chip("U1721", xy(u, "OUT+")[0] + 25 * G, y, pin="AIN0")
    decouple(a, ["VDD"], ["C1732"], side=+1)
    for pin, ain, rb, cb, rs, cs in (("OUT+", "AIN0", "R1725", "C1728", "R1727", "C1730"), ("OUT-", "AIN1", "R1726", "C1729", "R1728", "C1731")):
        q = xy(u, pin)
        n = (q[0] + 8 * G, q[1])
        W(q, n)
        up(rb, q[0] + 5 * G, q[1])
        tag(q[0] + 0.5 * G, q[1], netof("U1720", pin), size=0.8, up=False)
        down(cb, n[0], n[1])
        e = ser(rs, n[0], n[1], lead=2 * G)
        n = (e[0] + 3 * G, e[1])
        W(e, n)
        down(cs, n[0], n[1])
        line(n, xy(a, ain), netof("U1721", ain), at=G)
        if ain == "AIN0":
            dc = (q[0] + 9 * G, q[1])
    q = xy(u, "TEMP")
    n = (q[0] + 14 * G, q[1])
    W(q, xy(a, "AIN2"))
    up("R1729", n[0], n[1])
    tag(q[0] + 2 * G, q[1], "MON_TEMP", size=0.8)
    s, ad, da = xy(a, "SCL"), xy(a, "ADDR"), xy(a, "SDA")
    W(ad, (ad[0] + G, ad[1]), (s[0] + G, s[1]))
    outlet(s, "HK_SCL", 4 * G, shape="input")
    J(s[0] + G, s[1])
    outlet(da, "HK_SDA", 4 * G, shape="bidirectional")
    grounds(u, ["4", "9", "12", "13", "16", "17"])
    finish(u)
    finish(a)

    c1, c2, c3 = x0 + 22.86, x0 + 121.92, x0 + 218.44
    ya, yb = y0 + 121.92, y0 + 167.64
    note(c1, ya, "LTC5510, a mixer: it multiplies two waves.\n"
         "- LO: what leaves the ANT jack, some 21 dB down through 499 ohm.\n- IN: the 250 MHz comb that also makes the receiver's tone.\n"
         "- Both hold our carrier's frequency when the transmitter counts from the 125 MHz, at 5.25 or 5.75 GHz. Their product is a steady voltage that turns with the phase between them: the transmitter's delay.", cols=50)
    warn(c1, yb, "WHAT ONLY THE BENCH CAN SAY\nThe outputs stand at 2.5 V; the data sheet specifies the mixer from 3.1 V. The pilots bring -8.8 dBm to LO at the usual setting (computed); the sheet asks for -6.", cols=50)
    why(c2, ya, "WHY PILOTS\nA message points in all directions, and its products add up to nothing. So the FPGA mixes in pilots: for 10 ms all of them towards +I, then -I, +Q, -Q. +I less -I is also free "
        "of the mixer's own offset.", cols=48)
    why(c2, yb, "WHY THIS, WHEN THERE IS A SELF-TEST LINE\nWith a carrier each way at once, our own receiver is busy with the other station: nothing else here sees our transmitter's delay while the link runs.", cols=48)
    why(c3, ya, "WHY 24.9 ohm AT THE OUTPUTS\nThey are open collectors that each draw 32 mA from the supply. 24.9 ohm leave them at 2.5 V, where the converter, on 3.3 V, can read them.", cols=48)
    why(c3, yb, "WHY AT THE ANT JACK\nThe power amplifier, the cables and the switch are then in what is watched. The card's transmit chain moves by 0.2 to 0.7 ps for each degree (an estimate).", cols=48)
    note(c3, y0 + 17.78, "ADS1115: 16 bits, I2C address 0x4B (ADDR tied to SCL).\n- AIN0 less AIN1: the phase.\n- AIN2: a diode in the mixer, 0.26 mA through 10 kohm: how warm it is.", cols=48)
    why(c3 + 10.16, y0 + 68.58, "WHY A SLOW CONVERTER\nIt is there for heat, which takes seconds. 860 readings a second are plenty; what counts is 16 bits: 8 uV of noise beside 8 mV of signal.", cols=40)
    sig(dc[0] - 8.0, y - 26.0, "2.5 V, and some 8 mV that turn with the phase", at=dc, cols=24)
    return q_in[1]


# ---- 5: the outputs' enables, the look back ------------------------------------------------------------------------------------------------------
def enables(x0, y0):
    section(x0, y0, 187.96, 132.08, "OUT4 AND OUT5 APART", "two of the 5 V outputs")
    for k in (4, 5):
        i = k - 4
        u = gate("U%d" % (1620 + i), x0 + 58.42, y0 + 50.8 + i * 18 * G, "C%d" % (1620 + i))
        low(xy(u, "A"), "R%d" % (1621 + 2 * i), "OUT%d_EN" % k)
        q = xy(u, "Y")
        n = (q[0] + 5 * G, q[1])
        W(q, n)
        up("R%d" % (1620 + 2 * i), n[0], n[1])
        outlet(n, "OUT%d_INH" % k, 3 * G)
        finish(u)
    xn = x0 + 116.84
    note(xn, y0 + 17.78, "SN74LVC1G06, an inverter with an open drain: 3.3 V logic pulls a 5 V line down.\n- OUTn_INH high: the 5 V driver is off. So it rests.", cols=34)
    why(xn, y0 + 53.34, "WHY AN ENABLE FOR EACH\nTheir lines from the FPGA also feed the clean CLK and PPS jacks. At 125 MHz a 5 V driver would burn 0.8 W for nobody (computed). So it can be off "
        "while the clean jack is in use.", cols=34)


def watches(x0, y0):
    section(x0, y0, 485.14, 132.08, "OUR OWN PULSES, HEARD AGAIN", "a jack -> a switch -> the comparator of an input")
    out, todo = [], []
    for i, (n_, r) in enumerate((("CLK", "R1630"), ("PPS", "R1631"))):
        u = gate("U%d" % (1630 + i), x0 + 71.12, y0 + 50.8 + i * 18 * G, "C%d" % (1630 + i))
        inlet(xy(u, "A"), n_ + "_JACK", 3 * G)
        low(xy(u, "C"), r, "W_%s_EN" % n_)
        out.append(xy(u, "B"))
        todo.append(u)
    p, q = out
    xj = p[0] + 6 * G
    W(q, (xj, q[1]), (xj, p[1]))
    W(p, (xj, p[1]))
    J(xj, p[1])
    e = ser("R1632", xj, p[1], lead=5 * G)
    tag(xj + G, p[1], "W_IN4", size=0.8)
    n = (e[0] + 5 * G, e[1])
    line(e, n, "W_IN4_L")
    e = ser("R1633", n[0], n[1], lead=0.0)
    outlet(e, "IN4_TAP", 4 * G)
    tap4 = (e[0] + 2 * G, e[1])
    # OUT0 back to IN2
    y0u = y0 + 50.8
    u = gate("U1640", x0 + 256.54, y0u, "C1640", value_right=True)
    a, b, cc = xy(u, "A"), xy(u, "B"), xy(u, "C")
    n = (a[0] - 5 * G, a[1])
    line(a, n, "LOOP0_A")
    e = ser("R1640", n[0], n[1], dx=-1, lead=0.0)
    inlet(e, "OUT0_JACK", 2 * G)
    n = (b[0] + 5 * G, b[1])
    line(b, n, "LOOP0_B")
    e = ser("R1643", n[0], n[1], lead=0.0)
    outlet(e, "IN2_TAP", 4 * G)
    tap2 = (e[0] + 2 * G, e[1])
    v = gate("U1641", x0 + 220.98, y0u + 18 * G, "C1641")
    q = xy(v, "Y")
    xc = cc[0] - G
    W(cc, (xc, cc[1]), (xc, q[1]), q)
    vtag(xc, q[1] - 12 * G, "LOOP0_ON")
    W((xc, q[1]), (xc + 4 * G, q[1]))
    J(xc, q[1])
    up("R1641", xc + 4 * G, q[1])
    q = xy(v, "A")
    n = (q[0] - 4 * G, q[1])
    W(q, n)
    up("R1642", n[0], n[1], text="left")
    inlet(n, "LOOP0_EN_N", 2 * G)
    for z in todo + [u, v]:
        finish(z)

    xn = x0 + 316.0
    why(xn, y0 + 17.78, "WHY WE LISTEN TO OURSELVES\nA pulse leaves its jack later than the FPGA made it, and the delay moves with heat. Seen again at the jack and stamped with the station clock like any other pulse, that delay is "
        "measured and need not be believed.", cols=80)
    why(xn, y0 + 45.72, "WHY THROUGH IN2 AND IN4\nNo pin of the FMC connector is free. Their comparators and time stamps are there already, and a pulse of our own takes the same way as one from outside.", cols=80)
    note(xn, y0 + 68.58, "SN74LVC1G66, analog switches: closed while the control is high, open at rest.\n"
         "- 330 and 49.9 ohm: somebody may hold IN4 at -5 V; then no more than 5 mA goes into the switch.\n"
         "- OUT0 swings to 5 V, so its switch stands on the 5 V supply and its control is a 5 V line: an open drain and 1 kohm.", cols=80)
    warn(xn, y0 + 106.68, "CLK OR PPS, NOT BOTH; AND NOTHING PLUGGED INTO IN2 OR IN4 MEANWHILE\nAn input hears its own jack and the watch together.", cols=80)
    sig(tap4[0] - 14.0, p[1] + 16.0, "0.18 V high with CLK OUT open, half of that with 50 ohm on it: set IN4's threshold at half of what comes", at=tap4, cols=24)
    sig(tap2[0] - 14.0, b[1] + 16.0, "0.17 V high: set IN2's threshold at half of it", at=tap2, cols=20)


# ---- 6: the expanders and the thermometers -----------------------------------------------------------------------------------------------------------
def slow_control(x0, y0):
    section(x0, y0, 302.26, 269.24, "SLOW CONTROL AND HEAT", "two expanders, four thermometers, one I2C bus")
    xs, xd = x0 + 35.56, x0 + 40.64
    ys = []
    e1 = chip("U1203", x0 + 78.74, y0 + 60.96)
    e2 = chip("U1204", x0 + 78.74, y0 + 60.96 + 31 * G)
    for u, caps in ((e1, ["C1690", "C1691"]), (e2, ["C1692", "C1693"])):
        decouple(u, ["VCC"], caps, side=+1, first=5 * G)
        grounds(u, ["9", "25"])
        s, d = xy(u, "SCL"), xy(u, "SDA")
        W((xs, s[1]), s)
        W((xd, d[1]), d)
        ys.append((s[1], d[1]))
        finish(u, stub=2 * G, size=1.0)
    # the second trunk, to the thermometers
    xs2, xd2 = x0 + 142.24, x0 + 147.32
    th = []
    for i, (ref, where) in enumerate((("U1690", "0x48: at the transmit chain"), ("U1691", "0x49: at the receive chain"),
                                      ("U1692", "0x4C: at the station clock"), ("U1693", "0x4D: at the transmit / receive switch"))):
        u = chip(ref, x0 + 180.34, y0 + 50.8 + i * 18 * G)
        decouple(u, ["V+"], ["C%d" % (1694 + i)], side=+1, first=5 * G)
        s, d = xy(u, "SCL"), xy(u, "SDA")
        W((xs2, s[1]), s)
        W((xd2, d[1]), d)
        th.append((s[1], d[1]))
        finish(u, stub=G)
        note(x0 + 210.82, y0 + 43.18 + i * 18 * G, "TMP1075 at " + where, cols=30)
    yb = th[-1][0] + 4 * G                                      # under the last thermometer's pins
    W((xs, ys[0][0]), (xs, yb), (xs2, yb), (xs2, th[0][0]))
    W((xd, ys[0][1]), (xd, yb - 2 * G), (xd2, yb - 2 * G), (xd2, th[0][1]))
    for (a, b) in ys:
        J(xs, a)
        J(xd, b)
    for (a, b) in th[1:]:
        J(xs2, a)
        J(xd2, b)
    inlet((xs, ys[0][0]), "HK_SCL", 2 * G)
    W((xd, ys[0][1]), (xs - 2 * G, ys[0][1]))
    port(xs - 2 * G, ys[0][1], "HK_SDA", face="left", shape="bidirectional", size=1.0)

    xa, xb, yn = x0 + 5.08, x0 + 111.76, y0 + 210.82
    note(xa, yn, "TCA9555, 16 lines set or read over I2C: 0x23 the clocks, the outputs, TR_ARM and the tone's supply; 0x24 the tone's ways, the watches and two power-goods. An answer at 0x23 tells a program that this card is a rev C.", cols=56)
    why(xa, yn + 27.94, "WHY 4.7 kohm ON EVERY LINE THAT MUST REST LOW\nAt power-up all lines are inputs, and the chip itself pulls each up with as much as 0.1 mA. Over 4.7 kohm that is 0.47 V, "
        "still a low for the gates (0.8 V).", cols=56)
    why(xb, yn, "WHY FOUR THERMOMETERS\nThe chains, the clock and the switch each move with their own heat: the card's chains by 0.2 to 2 ps a degree (an estimate). With the temperature written "
        "down beside each result, the slope can be taken out afterwards.", cols=54)
    why(xb, yn + 33.02, "WHY NOT ON THE SERIAL BUS\nWhile a link runs, that bus is the carrier loop's: it writes to the VCXO's converter all the time.", cols=54)
    why(x0 + 215.9, yn, "WHY OVER I2C\nThe pins of the FMC connector are all taken by faster things. What changes once in a measurement can wait 72 us.", cols=40)


def at_power_up(x0, y0, w):
    section(x0, y0, w, 43.18, "WHEN THE POWER COMES UP", "each switch rests where the card is a plain radio, and silent")
    for x, s in ((0.0, "CLOCKS\nTransmit and REF OUT on the TCXO, receive on the VCXO. The 125 MHz: stopped."),
                 (182.0, "ANTENNA AND TRANSMITTER\nThe switch joins ANT to RX. The modulator is mute."),
                 (364.0, "TONE\nIts supply is off and neither way is armed. R801 at the receiver hears the self-test line."),
                 (546.0, "OUTPUTS\nOUT0 to OUT5 off, the clean jacks off."),
                 (700.0, "LOOKING BACK\nThe three switches at our own jacks are open.")):
        note(x0 + 5.08 + x, y0 + 17.78, s, cols=60 if x < 500 else 46)


def draw(c):
    sch.ARR.update(ARRANGE)
    title(25.4, 27.94, "Switches of rev C: which clock, which way, and how well we know our own delays",
          sub="Nothing here lies in the fast path. At power-up every switch rests where the card is a plain radio: sending and REF OUT on the TCXO, receiving on the VCXO, muted, no tone.")
    xl, xm, yt = 22.86, 327.66, 45.72
    y2 = yt + 208.28
    xt = 548.64                                                 # the tone's line up to the ANT jack
    xr = xm + 358.14                                            # the monitor's left edge
    references(xl, yt)
    slow_control(xl, yt + 281.94)
    tap, ant = transmit_receive(xm, yt, xt)
    xmon = xr + 20.32
    ymon = monitor(xr, yt, tap, xmon)
    mon = tone(xm, y2, xt, ant, xmon, ymon)
    del mon
    supply(xm + 472.44, y2)
    y3 = y2 + 210.82
    enables(xm, y3)
    watches(xm + 190.5, y3)
    at_power_up(xl, yt + 553.72, 873.76)
