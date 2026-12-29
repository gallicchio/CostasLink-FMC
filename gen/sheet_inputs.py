#!/usr/bin/env python3
"""The single-threshold inputs (D+2, Prompt 83): six SMA jacks (IN3 gave its pins to the station clock in rev C), each 50 ohm or AC terminated by a switch, into one
comparator with an LVDS output to the FPGA; two neighbouring pairs that a second switch joins into one LVDS input.
Six identical tiles. REF IN's tile, the same circuit, is on the clocks sheet (tile() below draws both)."""
from sch import *      # noqa: F401,F403
import sch

PAPER = (654.0, 440.0)
TITLE = "the single-threshold inputs"
G = 2.54
PAIRS = [(0, 1), (4, 5)]          # gen/blocks2.py IN_PAIRS


def comparator_pm(ref, x, y, c_vcc, c_vee):
    """A TLV3801 on +-2.5 V with its IN- pin at (x, y): VCC's capacitor at the supply pins, VEE and the paddle
    joined to -2.5 V with its capacitor, GND to ground. Returns its handle; the outputs are the caller's."""
    u = chip(ref, x, y, pin="IN-")
    decouple(u, ["6", "7"], [c_vcc], side=+1, rise=3 * G, pitch=4 * G)
    g = xy(u, "2")
    W(g, (g[0], g[1] + G))
    gnd(g[0], g[1] + G)
    v, p_ = xy(u, "3"), xy(u, "9")
    yb = v[1] + G
    W(v, (v[0], yb))
    W(p_, (p_[0], yb), (v[0], yb))
    xn = p_[0] + 3 * G
    W((p_[0], yb), (xn, yb))
    W((v[0], yb), (v[0], yb + G))
    supply("N2V5", v[0], yb + G, rot=180)
    t, b = V(c_vee, xn, yb + 3.81 + G, text="right")
    W((xn, yb), t)
    gnd(*b)
    return u


def threshold(amp, unit, y_out, x_out, r_in, r_div, c_div, r_f, c_f, x_port):
    """One threshold: the DAC's output (a port at x_port) through 10k into the divider to -2.5 V (15k, with 100 nF
    to ground), the follower (unit `unit` of the dual op-amp `amp`, its output at y_out), 100 ohm and 100 nF.
    Returns the far end of the 100 ohm's node (x, y_out)."""
    a = chip(amp, x_out - 10.16 * 2 - 8 * G, y_out, pin="1" if unit == 1 else "7", unit=unit)
    o = xy(a, "1" if unit == 1 else "7")
    m_ = xy(a, "2" if unit == 1 else "6")
    p_ = xy(a, "3" if unit == 1 else "5")
    no = (o[0] + 2 * G, o[1])
    W(o, no)
    W(m_, (m_[0] - G, m_[1]), (m_[0] - G, m_[1] - 4 * G), (no[0], m_[1] - 4 * G), no)
    nd = (p_[0] - 6 * G, p_[1])
    W(nd, p_)
    down(r_div, nd[0], nd[1], text="left")
    down(c_div, nd[0] + 3 * G, nd[1], text="right")
    tag(nd[0] + G, nd[1], netof(amp, "3" if unit == 1 else "5"), size=0.7)
    e = ser(r_in, nd[0], nd[1], dx=-1, lead=G)
    W(e, (x_port, e[1]))
    port(x_port, e[1], far_net(r_in, netof(amp, "3" if unit == 1 else "5")), face="left", shape="input", size=1.0)
    k = ser(r_f, no[0], no[1], lead=G)
    nf = (k[0] + 4 * G, k[1])
    W(k, nf)
    down(c_f, k[0] + 2 * G, k[1])
    tag(m_[0] + G, m_[1] - 4 * G, netof(amp, "1" if unit == 1 else "7"), size=0.7)            # on the way back: the way on has its resistor
    return nf


def spare_unit(amp, x, y):
    """A dual op-amp's unused half: a follower of ground, the rails' middle (unit 2 drawn at (x, y), its output pin)."""
    a = chip(amp, x, y, pin="7", unit=2)
    o, m_, p_ = xy(a, "7"), xy(a, "6"), xy(a, "5")
    no = (o[0] + 2 * G, o[1])
    W(o, no)
    W(m_, (m_[0] - G, m_[1]), (m_[0] - G, m_[1] - 4 * G), (no[0], m_[1] - 4 * G), no)
    W(p_, (p_[0] - G, p_[1]), (p_[0] - G, p_[1] + G))
    gnd(p_[0] - G, p_[1] + G)
    tag(o[0] + G, o[1], netof(amp, "7"), up=False, size=0.7)
    return a


def tile(b, n, x0, ym, amp, unit, pins_out=True):
    """One single-threshold input whose parts are numbered from b (gen/blocks2.py front_end): the jack at (x0, ym),
    the two 24.9 ohm, the foot node with its 1 nF and its switch, 100 ohm and the clamp, the comparator, and its
    threshold below. With pins_out the comparator's pair leaves as two ports; returns the comparator's handle."""
    x_c = x0 + 48 * G
    pj = sch.jack("J%d" % b, x0, ym, face="right")
    n1 = (pj[0] + 4 * G, ym)
    W(pj, n1)
    e = ser("R%d" % b, n1[0], ym, lead=0.0)
    tag(pj[0] + G, ym, n + "_JACK", size=0.8)
    # the tap; the second 24.9 ohm down to the foot
    xt = e[0] + 3 * G
    W(e, (xt, ym))
    bt = down("R%d" % (b + 1), xt, ym, text="left")
    y_x = bt[1] + 2 * G
    W(bt, (xt, y_x))
    q = chip("Q%d" % b, xt, y_x, pin="D")
    W((xt, y_x), (xt + 4 * G, y_x))
    down("C%d" % (b + 5), xt + 4 * G, y_x)
    tag(xt + 2 * G, y_x, n + "_X", up=False, size=0.8)
    gq = xy(q, "G")
    W(gq, (gq[0] - 2 * G, gq[1]))
    port(gq[0] - 2 * G, gq[1], "TERM_" + n, face="left", shape="input", size=1.0)
    sq = xy(q, "S")
    W(sq, (sq[0], sq[1] + G))
    gnd(sq[0], sq[1] + G)
    # 100 ohm, the clamp, into IN-
    k = ser("R%d" % (b + 2), xt, ym, lead=3 * G)
    tag(xt + 0.5 * G, ym, n + "_TAP", size=0.8)
    cl = chip("D%d" % b, k[0] + 9 * G, ym + 4 * G, pin="K/A")      # (right of the foot: its -2.5 V end clears it)
    W(k, (k[0] + 12 * G, ym))
    W((k[0] + 9 * G, ym), xy(cl, "K/A"))
    finish(cl)
    u = comparator_pm("U%d" % b, x_c, ym, "C%d" % b, "C%d" % (b + 1))
    W((k[0] + 12 * G, ym), xy(u, "IN-"))
    tag(k[0] + 13 * G, ym, n + "_IN", size=0.8)
    # the threshold below, rising into IN+
    ip = xy(u, "IN+")
    y_t = ym + 20 * G
    nf = threshold(amp, unit, y_t, ip[0] - 6 * G, "R%d" % (b + 4), "R%d" % (b + 5), "C%d" % (b + 3), "R%d" % (b + 3),
                   "C%d" % (b + 2), x0 + 2 * G)
    W(nf, (nf[0], ip[1]))
    tag(nf[0], nf[1], n + "_TH_F", up=False, size=0.7)
    # the hysteresis: 100 ohm from the threshold's 100 nF into IN+, 3k3 from OUT+ back to IN+ (gen/blocks2.py)
    e = ser("R%d" % (b + 7), nf[0], ip[1], lead=G, text="above", ref_at=(nf[0] + G + 3.81, ip[1] - 3.1), val_at=(nf[0] + G + 3.81, ip[1] - 2.7))      # under the line to IN-
    W(e, ip)
    xr = e[0] + G
    rb = down("R%d" % (b + 8), xr, ip[1], drop=G, text="left", end=False)
    W(rb, (rb[0], rb[1] + G))
    tag(rb[0], rb[1] + G, n + "_N", up=False, size=0.7)
    tag(xr + 2 * G, ip[1], n + "_REF", size=0.7)
    if pins_out:
        for pin in ("OUT+", "OUT-"):
            p_ = xy(u, pin)
            W(p_, (p_[0] + 3 * G, p_[1]))
            port(p_[0] + 3 * G, p_[1], netof("U%d" % b, pin), face="right", shape="output", size=1.0)
        finish(u)
    return u


def amp_power(amp, caps, x, y):
    """A dual op-amp's supply unit at (x, y): +2.5 V on top with its capacitor, -2.5 V below with its own."""
    pw = chip(amp, x, y, pin="8", unit=3)
    decouple(pw, ["8"], [caps[0]], side=+1)
    q = xy(pw, "4")
    n_ = (q[0], q[1] + G)
    W(q, n_)
    W(n_, (n_[0] + 4 * G, n_[1]))
    down(caps[1], n_[0] + 4 * G, n_[1], drop=0.0)
    W(n_, (n_[0], n_[1] + 3 * G))
    supply("N2V5", n_[0], n_[1] + 3 * G, rot=180)
    finish(pw)
    return pw


def link(a, b, x, y):
    """The switch that joins inputs a and b into one LVDS input: two FETs back to back, sources joined, the gates on
    one line from the expander with 4.7 k to ground."""
    x0 = 1000 + 10 * a
    qa = chip("Q%d" % (x0 + 1), x, y, pin="D", words="right")
    qb = chip("Q%d" % (x0 + 2), x + 12 * G, y, pin="D", mirror="y", words="left")
    da, db = xy(qa, "D"), xy(qb, "D")
    for d_, nn in ((da, "IN%d_X" % a), (db, "IN%d_X" % b)):
        W(d_, (d_[0], d_[1] - 2 * G))
        port(d_[0], d_[1] - 2 * G, nn, face="up", size=0.9)
    sa, sb = xy(qa, "S"), xy(qb, "S")
    ys = sa[1] + G
    W(sa, (sa[0], ys), (sb[0], ys), sb)
    tag((sa[0] + sb[0]) / 2.0, ys, "LINK_IN%d%d_S" % (a, b), up=False, size=0.7)
    ga, gb = xy(qa, "G"), xy(qb, "G")
    yg = ys + 5 * G
    W(ga, (ga[0] - G, ga[1]), (ga[0] - G, yg))
    W(gb, (gb[0] + G, gb[1]), (gb[0] + G, yg))
    W((ga[0] - G, yg), (gb[0] + G, yg))
    xm = (ga[0] + gb[0]) / 2.0
    down("R%d" % (x0 + 6), xm, yg, text="right")
    W((ga[0] - G, yg), (ga[0] - 4 * G, yg))
    port(ga[0] - 4 * G, yg, "LINK_IN%d%d" % (a, b), face="left", shape="input", size=1.0)
    return qa


def draw(c):
    title(25.4, 30.48, "The trigger inputs", sub="Six jacks for photon detectors, a 1 pps, or any logic: each pulse is compared with a voltage that software sets, and is at the connector "
          "about a nanosecond later.")
    # two columns of a pair and the link that joins it, a third of IN2, IN6 and the buffers' supplies; the text in a band below
    amp_of = {0: ("U1001", 1), 1: ("U1001", 2), 4: ("U1041", 1), 5: ("U1041", 2), 2: ("U1021", 1),
              6: ("U1061", 1)}
    says = {2: "a clock's 1 pps, by custom", 4: "not on the ZCU102's J4", 5: "not on the ZCU102's J4", 6: "not on the ZCU102's J4"}
    X0, DX, Y0, DY, DL = 40.64, 203.2, 78.74, 38 * G, 30 * G
    XF, YF = X0 - 17.78, Y0 - 25.4                            # a tile's frame, from its jack
    for col, ks in enumerate(PAIRS + [(2, 6)]):
        for row, k in enumerate(ks):
            x0, ym = X0 + col * DX, Y0 + row * DY
            amp, unit = amp_of[k]
            section(XF + col * DX, YF + row * DY, DX - 2.54, DY - 2.54, "IN%d" % k, says.get(k, "jack -> 50 ohm -> half -> comparator -> LVDS"))
            tile(1000 + 10 * k, "IN%d" % k, x0, ym, amp, unit)
            if k in (2, 6):
                spare_unit(amp, x0 + 66 * G, ym + 22 * G)
                note(x0 + 53 * G, ym + 12.5 * G, "The buffer's other half, at rest.", cols=34)
        if ks != (2, 6):
            section(XF + col * DX, YF + 2 * DY, DX - 2.54, DL - 2.54, "IN%d AND IN%d AS ONE LVDS INPUT" % ks, "")
            link(ks[0], ks[1], X0 + col * DX + 14 * G, YF + 2 * DY + 12 * G)
            note(X0 + col * DX + 36 * G, YF + 2 * DY + 17.78, "Two FETs join the feet of the two terminations: 100 ohm between the jacks, their middle at AC ground on the two 1 nF. Each comparator "
                 "sees its own leg.\n- Then both 50 ohm switches are off.", cols=50)
            why(X0 + col * DX + 36 * G, YF + 2 * DY + 42.0, "WHY TWO FETS, BACK TO BACK\nIn each FET sits a diode that always conducts one way. Two against each other leave no way when the link is off.", cols=50)
    xs, ys = X0 + 2 * DX, YF + 2 * DY
    section(XF + 2 * DX, ys, DX - 2.54, DL - 2.54, "THE THRESHOLD BUFFERS' SUPPLIES", "+2.5 and -2.5 V")
    for i, (amp, caps) in enumerate((("U1001", ("C1006", "C1007")), ("U1041", ("C1046", "C1047")),
                                     ("U1021", ("C1026", "C1027")), ("U1061", ("C1066", "C1067")))):
        amp_power(amp, caps, xs + 6 * G + i * 17 * G, ys + 14 * G)
    # how one input works
    yb = YF + 2 * DY + DL
    section(XF, yb, 2 * DX - 2.54, 91.44, "HOW ONE INPUT WORKS, AND WHY IT IS BUILT SO", "")
    x1, x2, x3 = XF + 5.08, XF + 139.7, XF + 274.32
    note(x1, yb + 15.24, "Two resistors of 24.9 ohm end the cable with 50 ohm and halve the signal at their middle. From there it goes through 100 ohm, past a clamp to +-2.5 V, "
         "into a TLV3801: 0.225 ns later its LVDS output tells the FPGA.", cols=72)
    why(x1, yb + 36.0, "WHY A COMPARATOR AND NOT A LOGIC GATE\nA gate has one threshold, and it drifts. Here software sets it, from -1.7 to +3.9 V at the jack: for TTL, for the negative pulses of NIM, for a detector's "
        "tenth of a volt. Set at the middle of the edge, where it is steepest, noise moves the time least. A taller pulse still comes a little early.", cols=72)
    why(x1, yb + 64.0, "WHY +2.5 AND -2.5 V\nNIM pulses go below ground. On these two supplies they are inside the comparator's range. Both stay off until the FPGA's bank has its supply, so "
        "nothing drives a chip that sleeps.", cols=72)
    why(x2, yb + 15.24, "WHY THE 50 ohm CAN BE SWITCHED\nWith the FET on, the cable ends in 50 ohm; so it wakes. With it off, 1 nF stands in its place: an edge still meets 50 ohm, for 50 ns, but a steady level "
        "meets no load. That is for a source too weak to hold 50 ohm.", cols=72)
    why(x2, yb + 42.0, "WHY 3.3 kohm FROM THE OUTPUT BACK TO THE THRESHOLD\nOnce the comparator has turned over, its threshold steps back by 10 mV (20 mV at the jack), and by twice that after some 10 us. A slow or noisy edge is then counted once.", cols=72)
    why(x2, yb + 64.0, "WHY THE THRESHOLD GOES THROUGH A BUFFER\nThe DAC gives 0 to 5 V. 10 and 15 kohm shift that to -1.0 to +2.0 V, but are too weak to hold it still while the signal kicks. The OPA2388 "
        "holds it, and 100 nF at the pin keeps it quiet.", cols=72)
    warn(x3, yb + 15.24, "-2 TO +5 V AT A JACK, AND NO MORE\nThat is with 50 ohm switched on. With it off: -1 to +2.5 V.\nWhile the card is off: 1.5 V at most, either way.\nKeep the signal within 3 V of its threshold, with the 50 ohm off within 1.5 V.", cols=70)
    note(x3, yb + 39.0, "Two resistors and not one: each may be an ordinary part of 0.4 W. 5 V held at the jack puts 0.25 W into each, and half the voltage is all that the comparator may see.", cols=70)
    note(x3, yb + 57.0, "REF IN, on the clocks sheet, is this circuit once more, with the whole voltage at the comparator: +2.5 V at most there.", cols=70)
    sig(X0 + 7.5 * G, Y0 - 14.2, "half the jack's voltage", at=(X0 + 8.5 * G, Y0), cols=30)
