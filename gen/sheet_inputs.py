#!/usr/bin/env python3
"""The single-threshold inputs (D+2, Prompt 83): six SMA jacks (IN3 gave its pins to the station clock in rev C), each 50 ohm or AC terminated by a switch, into one
comparator with an LVDS output to the FPGA; two neighbouring pairs that a second switch joins into one LVDS input.
Six identical tiles. REF IN's tile, the same circuit, is on the clocks sheet (tile() below draws both)."""
from sch import *      # noqa: F401,F403
import sch

PAPER = "A1"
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
    tag(no[0] + G, no[1], netof(amp, "1" if unit == 1 else "7"), size=0.7)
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
    tag(pj[0] + 2 * G, ym, n + "_JACK", size=0.8)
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
    k = ser("R%d" % (b + 2), xt, ym, lead=2 * G)
    tag(xt + G, ym, n + "_TAP", size=0.8)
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
    e = ser("R%d" % (b + 7), nf[0], ip[1], lead=G, text="above")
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
    qa = chip("Q%d" % (x0 + 1), x, y, pin="D")
    qb = chip("Q%d" % (x0 + 2), x + 12 * G, y, pin="D", mirror="y")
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
    title(25.4, 27.94, "The single-threshold inputs: six jacks, each 50 ohm or AC terminated, one comparator, LVDS to the FPGA")
    # a column for each pair that a link joins (its two tiles, its link under them), IN2 in the third, IN6 and the supplies in the fourth
    amp_of = {0: ("U1001", 1), 1: ("U1001", 2), 4: ("U1041", 1), 5: ("U1041", 2), 2: ("U1021", 1),
              6: ("U1061", 1)}
    says = {2: ", the 1 pps by convention", 4: ", not on ZCU102 J4", 5: ", not on ZCU102 J4", 6: ", not on ZCU102 J4"}
    X0, DX, Y0, DY = 45.72, 198.12, 96.52, 33 * G
    for col, ks in enumerate(PAIRS + [(2,), (6,)]):
        for row, k in enumerate(ks):
            x0, ym = X0 + col * DX, Y0 + row * DY
            amp, unit = amp_of[k]
            tile(1000 + 10 * k, "IN%d" % k, x0, ym, amp, unit)
            heading(x0 - 15.0, ym - 6 * G, "IN%d%s" % (k, says.get(k, "")))
        if len(ks) == 2:
            y = Y0 + 2 * DY + 8 * G
            link(ks[0], ks[1], X0 + col * DX + 30 * G, y)
            heading(X0 + col * DX - 15.0, y - 10 * G, "Link IN%d and IN%d into one LVDS input" % ks)
    heading(X0 + 2 * DX - 15.0, Y0 + DY - G, "IN2's threshold buffer's spare half")
    spare_unit("U1021", X0 + 2 * DX + 22 * G, Y0 + DY + 6 * G)
    # IN6's op-amp's spare half, the four op-amps' supplies
    xs, ys = X0 + 3 * DX, Y0 + DY
    heading(xs - 15.0, ys - G, "The threshold buffers' spare half and supplies")
    spare_unit("U1061", xs + 22 * G, ys + 6 * G)
    for i, (amp, caps) in enumerate((("U1001", ("C1006", "C1007")), ("U1041", ("C1046", "C1047")),
                                     ("U1021", ("C1026", "C1027")), ("U1061", ("C1066", "C1067")))):
        amp_power(amp, caps, xs + 4 * G + i * 18 * G, ys + 23 * G)
    note(xs - 15.0, ys + 37 * G, "Each input: 50 ohm as two 24.9 ohm 0805s (0.4 W each: 5 V held at the jack puts 0.25 W in "
         "each), which also halve the signal at their middle; 100 ohm and the clamp; a TLV3801 on +-2.5 V.\n"
         "- Termination: the second 24.9 ohm ends on its own foot node with 1 nF to ground. Its FET on (TERM high): "
         "50 ohm to ground, the range at the jack -2 to +5 V. Its FET off: AC terminated (50 ohm and 1 nF, 50 ns): "
         "an edge still sees 50 ohm, a level sees no load, and the range is -1 to +2.5 V (the body diode holds the "
         "foot above -0.6 V). On at power-up: the expander's port is then an input, pulled up inside.\n"
         "- LVDS: a pair's two feet joined (link on) and both FETs off: 100 ohm across the pair, its middle at AC "
         "ground on the two 1 nF. Each comparator then sees its leg against a threshold set at the common mode. "
         "Two FETs back to back, so that no body diode joins the feet while the link is off; off at power-up "
         "(4.7 k against the expander's pull-up).\n"
         "- The threshold: a DAC output (0 to 5 V) divided to -2.5 V (10k over 15k: -1.0 to +2.0 V at the pin, -2 "
         "to +4 V at the jack in the 50 ohm mode), buffered by an OPA2388 half, 100 ohm and 100 nF at the "
         "comparator. Keep the jack's signal within 3 V of the threshold (1.5 V at the pins, the TLV3801's "
         "recommended limit between its inputs).\n"
         "- Hysteresis: 3k3 from OUT+ into IN+ against 100 ohm from the threshold's 100 nF: 10 mV at the pins "
         "(20 mV at the jack in the 50 ohm mode) on top of the comparator's own 2 mV. 6k8: 5 mV; not fitted: 2 mV.\n"
         "- The +-2.5 V rails are off until CMP_EN (the carrier's VADJ) is up: the comparators drive nothing into "
         "an unpowered bank.", cols=80)
