#!/usr/bin/env python3
"""The detector inputs: two SMA jacks, each terminated in 50 ohm, clamped, into two comparators (a low and a high
threshold) with LVDS outputs to the FPGA. Two identical tiles."""
from sch import *      # noqa: F401,F403
import sch

PAPER = "A1"
TITLE = "the detector inputs"
G = 2.54


def comparator_pm(ref, x, y, c_vcc, c_vee):
    """A TLV3801 on +-2.5 V with its IN- pin at (x, y): VCC's capacitor at the supply pins, VEE and the paddle
    joined to -2.5 V with its capacitor, GND to ground, the LVDS pair out to the right."""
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
    for pin in ("OUT+", "OUT-"):
        q = xy(u, pin)
        W(q, (q[0] + 3 * G, q[1]))
        port(q[0] + 3 * G, q[1], netof(ref, pin), face="right", shape="output", size=1.0)
    return u


def threshold(amp, unit, y_out, x_out, r_in, r_div, c_div, r_f, c_f, x_port):
    """One threshold: the DAC's output (a port at x_port) through 10k into the divider to -2.5 V (15k, with 100 nF
    to ground), the follower (unit `unit` of the dual op-amp `amp`, its output at y_out), 100 ohm and 100 nF at
    the comparator. Returns the far end of the 100 ohm's node (x, y_out) and the op-amp's handle."""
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
    return nf, a


def tile(y0, jack, r_top, r_bot, r_ser, clamp, lo, hi, amp, c_amp, name):
    """One detector input. lo, hi: (comparator, c_vcc, c_vee, r_in, r_div, c_div, r_f, c_f)."""
    x0 = 50.8
    y_h, ym, y_l = y0, y0 + 15 * G, y0 + 30 * G
    x_c = x0 + 84 * G
    x_t = x_c - 6 * G
    # the input: the jack, the 50 ohm end as two 24.9 ohm, 100 ohm, the clamp, the trunk to both comparators
    pj = sch.jack(jack, x0, ym, face="right")
    n1 = (pj[0] + 4 * G, ym)
    W(pj, n1)
    e = ser(r_top, n1[0], ym, lead=0.0)
    n2 = (e[0] + 4 * G, ym)
    W(e, n2)
    down(r_bot, e[0] + 2 * G, ym)
    tag(pj[0] + 2 * G, ym, far_net(r_top, far_net(r_bot, "GND")), size=0.8)
    tag(e[0] + G, ym, far_net(r_bot, "GND"), up=False, size=0.8)
    k = ser(r_ser, n2[0], ym, lead=0.0)
    n3 = (k[0] + 6 * G, ym)
    W(k, n3)
    cl = chip(clamp, k[0] + 3 * G, ym + 4 * G, pin="K/A")
    W((k[0] + 3 * G, ym), xy(cl, "K/A"))
    W(n3, (x_t, ym))
    tag(n3[0] + 2 * G, ym, netof(clamp, "K/A"))
    finish(cl)
    for (cmp_, c_vcc, c_vee, r_in, r_div, c_div, r_f, c_f), yy, unit in ((hi, y_h, 2), (lo, y_l, 1)):
        u = comparator_pm(cmp_, x_c, yy, c_vcc, c_vee)
        W((x_t, ym), (x_t, yy), xy(u, "IN-"))
        ip = xy(u, "IN+")
        nf, a = threshold(amp, unit, ip[1], x_t - 4 * G, r_in, r_div, c_div, r_f, c_f, x0 + 24 * G)
        W(nf, ip)
        tag(ip[0] - 2 * G, ip[1], netof(cmp_, "IN+"), up=False, size=0.7)
    about(cl, "BAV99: two diodes from the input to the +-2.5 V rails: the comparators' inputs (abs. max. the "
              "rails + 0.2 V) never see more than a diode drop beyond them. The 100 ohm limits the current.",
          cols=44, dy=2 * G)
    return x0, y_h, y_l


def draw(c):
    title(25.4, 27.94, "The detector inputs: two jacks, each into a low and a high threshold, LVDS to the FPGA")
    for k, (jk, rt, rb, rs, cl, lo, hi, amp, c_amp, nm) in enumerate((
            ("J1000", "R1000", "R1001", "R1002", "D1000", ("U1000", "C1000", "C1001", "R1004", "R1005", "C1003",
                                                            "R1003", "C1002"),
             ("U1001", "C1004", "C1005", "R1007", "R1008", "C1007", "R1006", "C1006"), "U1002", ("C1008", "C1009"),
             "A"),
            ("J1050", "R1050", "R1051", "R1052", "D1050", ("U1050", "C1050", "C1051", "R1054", "R1055", "C1053",
                                                            "R1053", "C1052"),
             ("U1051", "C1054", "C1055", "R1057", "R1058", "C1057", "R1056", "C1056"), "U1052", ("C1058", "C1059"),
             "B"))):
        y0 = 88.9 + k * 76 * G
        x0, y_h, y_l = tile(y0, jk, rt, rb, rs, cl, lo, hi, amp, c_amp, nm)
        heading(x0 - 20.0, y0 - 12 * G, "Detector %s" % nm)
        pw = chip(amp, x0 + 112 * G, y_l + 16 * G, pin="8", unit=3)
        decouple(pw, ["8"], [c_amp[0]], side=+1)
        q = xy(pw, "4")
        n = (q[0], q[1] + G)
        W(q, n)
        W(n, (n[0] + 4 * G, n[1]))
        down(c_amp[1], n[0] + 4 * G, n[1], drop=0.0)
        W(n, (n[0], n[1] + 3 * G))
        supply("N2V5", n[0], n[1] + 3 * G, rot=180)
        finish(pw)
    note(50.8, 520.0, "Each detector input: a 50 ohm end (two 24.9 ohm 0805s, 0.4 W each: the jack is marked "
         "-2 to +5 V, and 5 V held there puts 0.25 W in each), halving the pulse at their middle; 100 ohm and the "
         "clamp; two TLV3801s on +-2.5 V against a low and a high threshold.\n"
         "- Each threshold: a DAC output (0 to 5 V) divided to -2.5 V (10k over 15k: -1.0 to +2.0 V), buffered "
         "by an OPA2388 half, 100 ohm and 100 nF at the comparator.\n"
         "- The +-2.5 V rails are off until CMP_EN (the carrier's VADJ) is up: the comparators and the "
         "buffers are unpowered while the carrier is.", cols=64)
