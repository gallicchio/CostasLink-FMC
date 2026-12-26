#!/usr/bin/env python3
"""Power: the two 12 V inputs (the carrier's and the jack's) through eFuses onto one bus, two buck converters
(5.5 V and 3.8 V), and every rail's low-noise regulator after its own ferrite. A rail leaves each cell by its flag
and enters the next cell by its flag (power is the one kind of net drawn that way)."""
from sch import *      # noqa: F401,F403
import sch

PAPER = "A1"
TITLE = "power: every rail from the 12 V bus"
G = 2.54


def efuse(ref, x, y, src_flag, uv, ov, flt_pull, ilm, dvdt, tim, text):
    """A TPS259470A with its IN pin at (x, y). uv: (top, bottom) of the enable divider from IN; ov: the OVLO pin's
    resistor pair or None (a net drawn by the caller); flt_pull: the fault line's pull-up."""
    u = chip(ref, x, y, pin="IN")
    q = xy(u, "IN")
    n = (q[0] - 10 * G, q[1])
    W(n, q)
    if src_flag:
        W(n, (n[0], n[1] - G))
        flag(src_flag, n[0], n[1] - G)
    e = xy(u, "EN/UVLO")
    xd = q[0] - 5 * G
    t, b = V(uv[0], xd, q[1] + 3.81, text="left")
    tee(xd, q[1])
    W(b, e)
    down(uv[1], xd, e[1], drop=G, text="left")
    tag(xd + G, e[1], netof(ref, "EN/UVLO"), size=0.7)
    o = xy(u, "OUT")
    no = (o[0] + 6 * G, o[1])
    W(o, no)
    W(no, (no[0], no[1] - G))
    flag(netof(ref, "OUT"), no[0], no[1] - G)
    f = xy(u, "FLT")
    nf = (f[0] + 3 * G, f[1])
    W(f, nf)
    e2 = ser(flt_pull, nf[0], nf[1], lead=0.0, text="below")
    W(e2, (e2[0], e2[1] - G))
    flag(far_net(flt_pull, netof(ref, "FLT")), e2[0], e2[1] - G)
    tag(f[0] + G, f[1], netof(ref, "FLT"), up=False, size=0.7)
    for pin, part in (("DVDT", dvdt), ("ILM", ilm), ("ITIMER", tim)):
        q2 = xy(u, pin)
        down(part, q2[0], q2[1], drop=G)
        port(q2[0], q2[1] + 1.27, netof(ref, pin), face="right", size=0.7)
    about(u, text, cols=50, dy=18 * G, dx=-20.0)
    return u


def buck(ref, x, y, c_in, r_en, c_bst, l, c_out, r_fb, r_rt, c_ss, text):
    """A TPS62933F with its VIN pin at (x, y): input capacitors, the enable divider from the input (on top), BST's
    capacitor, the inductor, the output's capacitors and the feedback divider, RT and SS underneath."""
    u = chip(ref, x, y, pin="VIN")
    q = xy(u, "VIN")
    n = (q[0] - 12 * G, q[1])
    W(n, q)
    W(n, (n[0], n[1] - G))
    src = netof(ref, "VIN")
    flag(src, n[0], n[1] - G)
    for k, cc in enumerate(c_in):
        down(cc, n[0] + (3 + 4 * k) * G, q[1])
    en = xy(u, "EN")
    ne = (en[0], en[1] - 2 * G)
    W(en, ne)
    t = up(r_en[0], ne[0], ne[1], rise=0.0, text="right", end=False)
    W(t, (t[0], t[1] - G))
    flag(far_net(r_en[0], netof(ref, "EN")), t[0], t[1] - G)
    e = ser(r_en[1], ne[0], ne[1], dx=-1, lead=G, text="below")
    gnd(e[0], e[1], rot=270)
    port(ne[0], ne[1] + 1.27, netof(ref, "EN"), face="right", size=0.7)
    b_, s_ = xy(u, "BST"), xy(u, "SW")
    xb = b_[0] + 2 * G
    W(b_, (xb, b_[1]))
    t, bb = V(c_bst, xb, b_[1] + 3.81, text="right")
    W(s_, (xb, s_[1]))
    tag(b_[0] + G, b_[1], netof(ref, "BST"), size=0.7)
    k = ser(l, xb, s_[1], lead=2 * G, text="above")
    tag(xb + G, s_[1], netof(ref, "SW"), up=False, size=0.7)
    out = netof(ref, "SW") and far_net(l, netof(ref, "SW"))
    fb = xy(u, "FB")
    xf = k[0] + 3 * G
    W(k, (xf, k[1]))
    t, b2 = V(r_fb[0], xf, fb[1] - 3.81, text="left")
    tee(xf, s_[1])
    if abs(t[1] - s_[1]) > 1e-6:
        W((xf, s_[1]), t)
    W(fb, (xf, fb[1]))
    tag(fb[0] + G, fb[1], netof(ref, "FB"), up=False, size=0.7)
    xo = xf + 10 * G
    W((xf, s_[1]), (xo, s_[1]))
    for kk, cc in enumerate(c_out):
        down(cc, xf + (2 + 4 * kk) * G, s_[1])
    W((xo, s_[1]), (xo, s_[1] - G))
    flag(out, xo, s_[1] - G)
    for pin, part in (("RT", r_rt), ("SS", c_ss)):
        q2 = xy(u, pin)
        down(part, q2[0], q2[1], drop=G, text="right")
        port(q2[0], q2[1] + 1.27, netof(ref, pin), face="right", size=0.7)
    finish(u)
    about(u, text, cols=46, dy=14 * G)
    return u, fb, xf


def ldo94(n, x, y, en_port=None, bead=None):
    """A TPS7A94 cell: its ferrite from the switcher's rail, the input capacitor, the enable divider (or the enable
    line), the noise filter, the feedback divider, the output's two 10 uF."""
    n = ("2%d" % n) if isinstance(n, int) else n          # the references' stem: "2" and the rail's digit, or "116"
    ref = "U%s0" % n
    u = chip(ref, x, y, pin="1")
    i1, i2 = xy(u, "1"), xy(u, "2")
    xi = i1[0] - 4 * G
    W(i1, (xi, i1[1]))
    W(i2, (i1[0] - G, i2[1]), (i1[0] - G, i1[1]))
    tee(i1[0] - G, i1[1])
    bead = bead or "FB%s" % n
    src_rail = far_net(bead, netof(ref, "1"))
    e = ser(bead, xi, i1[1], dx=-1, lead=4 * G, text="above")
    W(e, (e[0] - G, e[1]), (e[0] - G, e[1] - G))
    flag(src_rail, e[0] - G, e[1] - G)
    down("C%s0" % n, xi + 0.0 - 2 * G, i1[1], text="left")
    tag(xi + G, i1[1], netof(ref, "1"), size=0.7)
    en = xy(u, "EN_UV")
    if en_port:
        W(en, (en[0] - G, en[1]))
        port(en[0] - G, en[1], en_port, face="left", shape="input", size=0.8)
    else:
        t, b = V("R%s1" % n, xi, i1[1] + 3.81, text="right")
        W(b, (xi, en[1]), en)
        tag(xi + G, en[1], netof(ref, "EN_UV"), up=False, size=0.7)
    pg = xy(u, "PG")
    W(pg, (pg[0] - 3 * G, pg[1]))
    port(pg[0] - 3 * G, pg[1], netof(ref, "PG"), face="left", shape="output", size=1.0)
    o1, o2, sn, fb = xy(u, "9"), xy(u, "10"), xy(u, "8"), xy(u, "FB_PG")
    xb = o1[0] + G
    W(o1, (xb, o1[1]))
    W(o2, (xb, o2[1]))
    W(sn, (xb, sn[1]), (xb, o1[1]))
    xf = o1[0] + 4 * G
    W((xb, o1[1]), (xf, o1[1]))
    t, b = V("R%s3" % n, xf, (o1[1] + fb[1]) / 2.0, text="right")
    tee(xf, o1[1])
    if abs(t[1] - o1[1]) > 1e-6:
        W(t, (xf, o1[1]))
    W(fb, (xf, fb[1]))
    if abs(b[1] - fb[1]) > 1e-6:
        W(b, (xf, fb[1]))
    down("R%s4" % n, xf, fb[1], drop=G)
    tag(fb[0] + G, fb[1], netof(ref, "FB_PG"), up=False, size=0.7)
    xo = xf + 11 * G
    W((xf, o1[1]), (xo, o1[1]))
    down("C%s5" % n, xf + 3 * G, o1[1])
    down("C%s6" % n, xf + 7 * G, o1[1])
    W((xo, o1[1]), (xo, o1[1] - G))
    flag(netof(ref, "9"), xo, o1[1] - G)
    nr = xy(u, "NR/SS")
    nn = (nr[0], nr[1] + 2 * G)
    W(nr, nn)
    W(nn, (nn[0] - 3 * G, nn[1]))
    down("R%s2" % n, nn[0], nn[1], drop=0.0, text="right")
    down("C%s2" % n, nn[0] - 3 * G, nn[1], drop=0.0, text="left")
    port(nr[0], nr[1] + 1.27, netof(ref, "NR/SS"), face="right", size=0.6)
    finish(u)
    return u


def ldo20(ref, bead, c_in, c_out, x, y, en_port=None):
    """A TPS7A20 cell: the ferrite from the 3.8 V rail, the input capacitor, EN tied to the input (or to a line), the
    output capacitor."""
    u = chip(ref, x, y, pin="IN")
    q = xy(u, "IN")
    xi = q[0] - 4 * G
    W(q, (xi, q[1]))
    e = ser(bead, xi, q[1], dx=-1, lead=3 * G, text="above")
    W(e, (e[0] - G, e[1]), (e[0] - G, e[1] - G))
    flag(far_net(bead, netof(ref, "IN")), e[0] - G, e[1] - G)
    down(c_in, xi - G, q[1], text="left")
    tag(xi + G, q[1], netof(ref, "IN"), size=0.7)
    en = xy(u, "EN")
    if en_port:
        W(en, (en[0] - 2 * G, en[1]))
        port(en[0] - 2 * G, en[1], en_port, face="left", shape="input", size=1.0)
    else:
        W(en, (en[0] - 2 * G, en[1]), (en[0] - 2 * G, q[1]))
        tee(en[0] - 2 * G, q[1])
    o = xy(u, "OUT")
    no = (o[0] + 6 * G, o[1])
    W(o, no)
    down(c_out, o[0] + 3 * G, o[1])
    W(no, (no[0], no[1] - G))
    flag(netof(ref, "OUT"), no[0], no[1] - G)
    finish(u)
    return u


def draw(c):
    title(25.4, 27.94, "Power: two 12 V inputs, one bus, two switchers, a low-noise regulator for every rail")
    # ---- the two inputs ---------------------------------------------------------------------------------------------
    fe = efuse("U200", 127.0, 101.6, "12P0V", ("R200", "R201"), None, "R205", "R202", "C203", "C204",
               "TPS259470A, an eFuse: the carrier's 12 V (FMC 12P0V) onto the module's 12 V bus.\n"
               "- Under-voltage lockout at 10.3 V (402k over 54.9k); current limit 1.25 A (2.67k on ILM: 3.34 kohm.A over it; ILM is "
               "also read by the telemetry ADC).\n"
               "- OVLO is the jack's good line (JACK_GOOD): while a supply at the DC jack is good, this input is off and "
               "the jack feeds the bus (no two supplies fight).")
    # its own capacitors: the bus's 22 uF stand 130 mm away
    q = xy(fe, "IN")
    down("C208", q[0] - 10 * G, q[1], text="left")
    o = xy(fe, "OUT")
    W((o[0] + 6 * G, o[1]), (o[0] + 9 * G, o[1]))
    down("C207", o[0] + 9 * G, o[1])
    q = xy(fe, "OVLO")
    W(q, (q[0] - 4 * G, q[1]))
    port(q[0] - 4 * G, q[1], "JACK_GOOD", face="left", size=1.0)
    # the jack: the barrel connector, the reverse-polarity diode, its eFuse
    yj = 101.6 + 60 * G
    jk = chip("J350", 45.72, yj, pin="TIP")
    tip = xy(jk, "TIP")
    a, kk = H("D350", tip[0] + 4 * G + 3.81, tip[1], text="above")
    W(tip, a)
    tag(tip[0] + 2 * G, tip[1], "12V_JACK", size=0.8)
    finish(jk)
    fj = efuse("U350", 127.0, yj, None, ("R350", "R351"), None, "R355", "R352", "C353", "C354",
               "TPS259470A, the DC jack's eFuse (a 12 V supply on the barrel jack, center positive).\n"
               "- SS34 in series: reverse polarity is blocked.\n"
               "- UVLO 10.3 V; OVLO 17.2 V, back at 15.6 V (402k over 30.1k); current limit 2.5 A (1.33k).\n"
               "- AUXOFF (JACK_GOOD) is the divided jack voltage, read by the other eFuse's OVLO.\n"
               "- D351, an SMF20A TVS: a supply plugged in rings to twice its voltage, and the diode holds the "
               "peak; the TVS keeps it under the eFuse's 28 V.")
    jin = xy(fj, "IN")
    W(kk, (jin[0] - 10 * G, kk[1]))
    tag(kk[0] + 2 * G, kk[1], "JACK_IN")
    down("D351", kk[0] + 4 * G, kk[1], text="left")
    down("C350", kk[0] + 6 * G, kk[1])
    down("C351", kk[0] + 10 * G, kk[1])
    W((kk[0] + 8 * G, kk[1]), (kk[0] + 8 * G, kk[1] - G))
    flag("JACK_IN", kk[0] + 8 * G, kk[1] - G)
    q = xy(fj, "OVLO")
    n = (q[0] - 6 * G, q[1])
    W(q, n)
    e = ser("R356", n[0], n[1], dx=-1, lead=G, text="below")
    W(e, (e[0], e[1] - G))
    flag("JACK_IN", e[0], e[1] - G)
    down("R357", n[0], n[1], drop=0.0, text="right")
    tag(q[0] - G, q[1], "OV_JACK", up=False, size=0.7)
    q = xy(fj, "AUXOFF")
    n = (q[0] + 10 * G, q[1])
    W(q, n)
    up("R358", n[0], n[1], rise=0.0, text="right")
    W(n, (n[0] + 4 * G, n[1]))
    down("R359", n[0] + 4 * G, n[1], drop=0.0)
    W((n[0] + 4 * G, n[1]), (n[0] + 8 * G, n[1]))
    port(n[0] + 8 * G, n[1], "JACK_GOOD", face="right", size=1.0)
    finish(fe)
    finish(fj)
    # the bus's capacitors
    xb, yb = 210.82, 101.6 + 30 * G
    W((xb, yb), (xb + 8 * G, yb))
    W((xb, yb), (xb, yb - G))
    flag("12V_BUS", xb, yb - G)
    down("C205", xb + 4 * G, yb)
    down("C206", xb + 8 * G, yb)
    note(xb + 12 * G, yb - 4 * G, "The 12 V bus: 2 x 22 uF here, the switchers' own 10 uF at their inputs.", cols=30)

    # ---- the two switchers and the PA's regulator -----------------------------------------------------------------
    b1, fb1, xf1 = buck("U320", 317.5, 101.6, ["C320", "C321"], ("R322", "R323"), "C322", "L320", ["C323", "C324"],
                        ("R320", "R321"), "R324", "C325",
                        "TPS62933F, a 3 A buck converter: 12 V to 5.5 V (59k over 10k from 0.8 V) for the 5 V "
                        "regulators and the gain blocks.\n"
                        "- 9.09k on RT: 2.1 MHz. EN divider (100k over 14.7k): it starts above 6.2 V.\n"
                        "- The F version: forced PWM, a fixed frequency at every load (no bursts to land in "
                        "the baseband).")
    b2, fb2, xf2 = buck("U330", 317.5, 101.6 + 50 * G, ["C330", "C331"], ("R332", "R333"), "C332", "L330",
                        ["C333", "C334"], ("R330", "R331"), "R334", "C335",
                        "TPS62933F: 12 V to 3.8 V (37.4k over 10k) for the 3.3 V, 2.5 V and 1.8 V regulators "
                        "and the -2.5 V charge pump. 2.1 MHz, forced PWM.")
    for fb_, xf_, rlo in ((fb1, xf1, "R321"), (fb2, xf2, "R331")):
        down(rlo, xf_, fb_[1], drop=G, text="right")
    pa = chip("U210", 317.5, 101.6 + 100 * G, pin="15")
    i1, i2 = xy(pa, "15"), xy(pa, "16")
    W(i2, (i1[0] - G, i2[1]), (i1[0] - G, i1[1]))
    xi = i1[0] - 4 * G
    W(i1, (xi, i1[1]))
    tee(i1[0] - G, i1[1])
    e = ser("FB21", xi, i1[1], dx=-1, lead=4 * G, text="above")
    W(e, (e[0] - G, e[1]), (e[0] - G, e[1] - G))
    flag("12V_BUS", e[0] - G, e[1] - G)
    down("C210", xi - 2 * G, i1[1], text="left")
    tag(xi + G, i1[1], "12V_PA", size=0.8)
    q = xy(pa, "EN")
    n = (q[0] - 4 * G, q[1])
    W(q, n)
    down("R211", n[0], n[1], drop=0.0, text="left")
    W(n, (n[0] - 3 * G, n[1]))
    port(n[0] - 3 * G, n[1], "PA_EN", face="left", shape="input", size=1.0)
    q = xy(pa, "NR")
    down("C211", q[0] - 4 * G, q[1], drop=0.0, text="left")
    W(q, (q[0] - 4 * G, q[1]))
    tag(q[0] - G, q[1], "PA_NR", up=False, size=0.7)
    o1, o2, sn = xy(pa, "1"), xy(pa, "20"), xy(pa, "SENSE")
    xo = o1[0] + G
    W(o2, (xo, o2[1]), (xo, o1[1]))
    W(sn, (xo, sn[1]), (xo, o2[1]))
    W(o1, (xo + 10 * G, o1[1]))
    tee(xo, o1[1])
    down("C212", xo + 3 * G, o1[1])
    down("C213", xo + 7 * G, o1[1])
    W((xo + 10 * G, o1[1]), (xo + 10 * G, o1[1] - G))
    flag("8V0_PA", xo + 10 * G, o1[1] - G)
    finish(pa)
    about(pa, "TPS7A4700, a 1 A low-noise regulator: 12 V to 8.0 V for the PA, behind its own ferrite.\n"
              "- ANY-OUT: 1.4 V plus the grounded pins' weights (6.4 V and 0.2 V) = 8.0 V; SENSE at the output.\n"
              "- EN is PA_EN from the expander, held low by 100k: the PA is off until software turns it on.",
          cols=50, dy=2 * G)

    # ---- the 5 V regulators (from 5.5 V) and the 3.3 V, 2.5 V, 1.8 V, -2.5 V ones (from 3.8 V) -----------------------
    xa = 520.7
    for k, n in enumerate((2, 3, 4)):
        ldo94(n, xa, 88.9 + k * 34 * G)
    ldo94(5, xa, 88.9 + 3 * 34 * G, en_port="CMP_EN")
    u = sch.PLACED["U220"][0]
    about(u, "TPS7A94, a 1 A ultra-low-noise regulator (0.46 uV rms), four of them here: 5V0_RX (the receive chain), "
             "5V0_TX (the modulator), 5V0_A (the baseband amplifiers, the DACs) from 5.5 V; 2V5 (the input "
             "comparators, the clock buffer) from 3.8 V. A fifth, 5V0_OUT, is on the outputs sheet.\n"
             "- Each behind its own 600 ohm ferrite with 10 uF; EN from its input through 100k (the 2.5 V one from "
             "CMP_EN: off while the carrier's VADJ is); the output is 150 uA through NR/SS's "
             "resistor, whose 4.7 uF sets the soft start and the noise; FB_PG's divider only says power good (0.2 V).\n"
             "- PG: every regulator's power-good, joined (open drain) as RAILS_PG, pulled up to 3.3 V: the slow "
             "lines' translator turns on only when all are good.", cols=60, dy=2 * G, dx=60.0)
    xc = 723.9
    cells = [("U260", "FB26", "C260", "C261", None), ("U270", "FB27", "C270", "C271", None),
             ("U280", "FB28", "C280", "C281", None), ("U290", "FB29", "C290", "C291", None),
             ("U300", "FB300", "C301", "C302", "CMP_EN"), ("U310", "FB310", "C311", "C312", None)]
    for k, (ref, bead, ci, co, en) in enumerate(cells):
        ldo20(ref, bead, ci, co, xc, 88.9 + k * 22 * G, en_port=en)
    u = sch.PLACED["U260"][0]
    about(u, "TPS7A20, a 300 mA low-noise regulator, six of them, each behind its own ferrite from 3.8 V: "
             "3V3_PLL_RX and 3V3_PLL_TX (each synthesizer and its reference), 3V3_A (the analog parts), 3V3_D "
             "(the logic), 3V3_CMP (the nine comparators; EN is CMP_EN) and 1V8_ADC (the fast ADC's core).",
          cols=52, dx=60.0)
    # the charge pump
    cp = chip("U340", xc, 88.9 + 6 * 22 * G + 10 * G, pin="VIN")
    q = xy(cp, "VIN")
    xi = q[0] - 4 * G
    W(q, (xi, q[1]))
    e = ser("FB340", xi, q[1], dx=-1, lead=3 * G, text="above")
    W(e, (e[0] - G, e[1]), (e[0] - G, e[1] - G))
    flag("3V8_SW", e[0] - G, e[1] - G)
    down("C340", xi - G, q[1], text="left")
    tag(xi + G, q[1], "3V8_IN_NEG", size=0.7)
    q = xy(cp, "EN")
    W(q, (q[0] - 3 * G, q[1]))
    port(q[0] - 3 * G, q[1], "CMP_EN", face="left", shape="input", size=1.0)
    cpp, cpn = xy(cp, "C1+"), xy(cp, "C1-")
    xk = cpp[0] - 2 * G
    W(cpp, (xk, cpp[1]))
    W(cpn, (xk, cpn[1]))
    V("C341", xk, (cpp[1] + cpn[1]) / 2.0, text="left")
    tag(cpp[0] - G, cpp[1], "CP_C1P", size=0.6)
    tag(cpn[0] - G, cpn[1], "CP_C1N", up=False, size=0.6)
    vo, vf, co = xy(cp, "VOUT"), xy(cp, "VFB"), xy(cp, "CPOUT")
    W(co, (co[0] + 2 * G, co[1]))
    down("C342", co[0] + 2 * G, co[1], drop=0.0)
    tag(co[0] + G, co[1], "CP_NEG", size=0.7)
    xf = vo[0] + 6 * G
    W(vo, (xf + 6 * G, vo[1]))
    t, b = V("R340", xf, (vo[1] + vf[1]) / 2.0, text="right")
    tee(xf, vo[1])
    W(vf, (xf, vf[1]))
    down("R341", xf, vf[1], drop=G)
    down("C343", vo[0] + 3 * G, vo[1])
    W((xf + 6 * G, vo[1]), (xf + 6 * G, vo[1] + G))
    supply("N2V5", xf + 6 * G, vo[1] + G, rot=180)
    tag(vf[0] + G, vf[1], "FB_N2V5", up=False, size=0.7)
    finish(cp)
    about(cp, "LM27761, an inverting charge pump with a low-noise regulator: -2.5 V for the eight input comparators "
              "(seven inputs and REF IN) and their threshold buffers (105k over 100k). EN is CMP_EN: off while the carrier's VADJ is.",
          cols=44, dy=2 * G)
    # RAILS_PG's pull-up; CMP_EN from VADJ
    xr, yr = xa - 30 * G, 88.9 + 4 * 34 * G + 10 * G
    t = up("R209", xr, yr, rise=0.0)
    W((xr, yr), (xr + 4 * G, yr))
    port(xr + 4 * G, yr, "RAILS_PG", face="right", shape="output", size=1.0)
    xv, yv = xr + 30 * G, yr
    up("R281", xv, yv, rise=0.0, text="left")
    W((xv, yv), (xv + 4 * G, yv))
    down("R282", xv + 4 * G, yv, drop=0.0)
    W((xv + 4 * G, yv), (xv + 8 * G, yv))
    port(xv + 8 * G, yv, "CMP_EN", face="right", shape="output", size=1.0)
    note(xv - 10 * G, yv + 14 * G, "CMP_EN: the carrier's VADJ through 10k (100k to ground). The -2.5 V pump, the "
         "2.5 V regulator and the comparators' 3.3 V turn on only while the carrier powers its FPGA bank: "
         "no comparator drives an LVDS pair into an unpowered FPGA.", cols=40)
