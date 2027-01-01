#!/usr/bin/env python3
"""Power: the two 12 V inputs (the carrier's and the jack's) through eFuses onto one bus, two buck converters
(5.5 V and 3.8 V), and every rail's low-noise regulator after its own ferrite. A rail leaves each cell by its flag
and enters the next cell by its flag (power is the one kind of net drawn that way). The currents on the sheet are the
circuit model's own (its power tree), so they follow the circuit."""
from sch import *      # noqa: F401,F403
import sch
import build_model

PAPER = (947.0, 567.0)
TITLE = "power: every rail from the 12 V bus"
G = 2.54


def efuse(ref, x, y, src_flag, uv, flt_pull, ilm, dvdt, tim, xbus):
    """A TPS259470A with its IN pin at (x, y). uv: (top, bottom) of the enable divider from IN; flt_pull: the fault
    line's pull-up; xbus: where the wire of its output ends, on the bus."""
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
    W(o, (xbus, o[1]))
    f = xy(u, "FLT")
    nf = (f[0] + 3 * G, f[1])
    W(f, nf)
    e2 = ser(flt_pull, nf[0], nf[1], lead=0.0, text="below")
    W(e2, (e2[0] + G, e2[1]))
    flag(far_net(flt_pull, netof(ref, "FLT")), e2[0] + G, e2[1])
    tag(f[0] + G, f[1], netof(ref, "FLT"), up=False, size=0.7)
    for pin, part in (("DVDT", dvdt), ("ILM", ilm), ("ITIMER", tim)):
        q2 = xy(u, pin)
        down(part, q2[0], q2[1], drop=G)
        port(q2[0], q2[1] + 1.27, netof(ref, pin), face="right", size=0.7)
    return u


def buck(ref, x, y, c_in, r_en, c_bst, l, c_out, r_fb, r_rt, c_ss):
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
    k = ser(l, xb, s_[1], lead=4 * G, text="above")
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
        down(part, q2[0], q2[1], drop=G, text="left" if pin == "RT" else "right")
        port(q2[0], q2[1] + 1.27, netof(ref, pin), face="right", size=0.7)
    finish(u)
    return u, fb, xf, xo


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
        W(en, (en[0] - 1.27, en[1]))
        port(en[0] - 1.27, en[1], en_port, face="left", shape="input", size=1.0)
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


def pump(x, y):
    """The charge pump for -2.5 V, U340, with its VIN pin at (x, y)."""
    cp = chip("U340", x, y, pin="VIN")
    q = xy(cp, "VIN")
    xi = q[0] - 4 * G
    W(q, (xi, q[1]))
    e = ser("FB340", xi, q[1], dx=-1, lead=3 * G, text="above")
    W(e, (e[0] - G, e[1]), (e[0] - G, e[1] - G))
    flag("3V8_SW", e[0] - G, e[1] - G)
    down("C340", xi - G, q[1], text="left")
    tag(xi + G, q[1], "3V8_IN_NEG", size=0.7)
    q = xy(cp, "EN")
    W(q, (q[0] - 1.27, q[1]))
    port(q[0] - 1.27, q[1], "CMP_EN", face="left", shape="input", size=1.0)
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
    W(vo, (xf + 9 * G, vo[1]))
    t, b = V("R340", xf, (vo[1] + vf[1]) / 2.0, text="right")
    tee(xf, vo[1])
    W(vf, (xf, vf[1]))
    down("R341", xf, vf[1], drop=G)
    down("C343", xf + 5 * G, vo[1])
    W((xf + 9 * G, vo[1]), (xf + 15 * G, vo[1]), (xf + 15 * G, vo[1] + G))
    down("D340", xf + 10 * G, vo[1], flip=True)
    supply("N2V5", xf + 15 * G, vo[1] + G, rot=180)
    tag(vf[0] + G, vf[1], "FB_N2V5", up=False, size=0.7)
    finish(cp)
    return cp


def tree_map(c, x, y):
    """The whole tree in one picture: who makes what, volts and typical amperes, computed by the model."""
    t = c.tree(build_model.PENDING_LOADS)
    ma = lambda r: t[r]["total"]                                         # noqa: E731
    volt = lambda r: "%.1f V" % c.rails[r].nom                           # noqa: E731
    row = 6.35
    left = [("5V5_SW", "gain blocks 180, regulators 60", t["5V5_SW"]["own"], None),
            ("5V0_RX", "demodulator", None, None), ("5V0_TX", "modulator", None, None),
            ("5V0_A", "baseband amplifiers, threshold DACs", None, None), ("5V0_OUT", "six output drivers, at rest (their sheet)", None, None),
            ("2V5", "input comparators, + side", None, None), ("N2V5", "input comparators, - side", None, None),
            ("3V3_PLL_RX", "receive synthesizer, steered 25 MHz", None, None), ("3V3_PLL_TX", "transmit synthesizer, fixed 25 MHz", None, None),
            ("3V3_A", "slow ADC, level detectors", None, None), ("3V3_D", "logic, LEDs", None, None),
            ("3V3_CMP", "the receiver's nine comparators", None, None), ("1V8_ADC", "fast ADC", None, None),
            ("3V3_ST", "station clock (its sheet)", None, None), ("3V3_DRV", "its output drivers", None, None),
            ("3V3_TONE", "calibration tone (its sheet)", None, None),
            ("8V0_PA", "power amplifier", None, None), ("FAN_12V", "fan", None, None)]
    xr = x + 116.0                                                      # the rails' column
    ys = {}
    for k, (rail, what, own, v) in enumerate(left):
        yy = y + k * row + (3.0 if k > 4 else 0.0) + (3.0 if k > 15 else 0.0)
        ys[rail] = yy - 1.2
        text(xr, yy, rail, size=2.0, bold=True)
        text(xr + 27.0, yy, v or volt(rail), size=2.0)
        text(xr + 40.0, yy, "%.0f mA" % (own if own is not None else ma(rail)), size=2.0)
        text(xr + 55.0, yy, what, size=2.0)

    def box(bx, by, s, color=sch.SIG):
        w, h = sch.S.note(sch.snap(bx), sch.snap(by), s, size=2.2, cols=60, color=color)
        return sch.snap(bx), sch.snap(by), w, h

    def fan_out(b, names, xt):
        ym = b[1] + b[3] / 2.0
        yy = [ys[n] for n in names]
        sch.S.line(b[0] + b[2], ym, xt, ym, width=0.3)
        sch.S.line(xt, min(yy + [ym]), xt, max(yy + [ym]), width=0.3)
        for q in yy:
            sch.S.line(xt, q, xr - 1.5, q, width=0.3)

    r5, r3 = ["5V5_SW", "5V0_RX", "5V0_TX", "5V0_A", "5V0_OUT"], [n[0] for n in left[5:16]]
    mid = lambda r: (ys[r[0]] + ys[r[-1]]) / 2.0                         # noqa: E731
    b5 = box(x + 56.0, mid(r5) - 6.0, "switcher\n5.5 V, %.2f A" % (ma("5V5_SW") / 1000.0))
    b3 = box(x + 56.0, mid(r3) - 6.0, "switcher\n3.8 V, %.2f A" % (ma("3V8_SW") / 1000.0))
    fan_out(b5, r5, x + 103.0)
    fan_out(b3, r3, x + 103.0)
    bb = box(x + 5.0, mid(r3) - 14.0, "12 V bus\n%.2f A, %.0f W" % (ma("12V_BUS") / 1000.0, ma("12V_BUS") * 0.012))
    xb = x + 46.0
    ym = bb[1] + bb[3] / 2.0
    sch.S.line(bb[0] + bb[2], ym, xb, ym, width=0.3)
    y5, y3 = b5[1] + b5[3] / 2.0, b3[1] + b3[3] / 2.0
    sch.S.line(xb, y5, xb, ys["FAN_12V"], width=0.3)
    sch.S.line(xb, y5, b5[0], y5, width=0.3)
    sch.S.line(xb, y3, b3[0], y3, width=0.3)
    for r in ("8V0_PA", "FAN_12V"):
        sch.S.line(xb, ys[r], xr - 1.5, ys[r], width=0.3)
    return t


def draw(c):
    sch.SIZE = 2.0
    n_cmp = len([1 for p in c.parts.values() if p.type.value == "TLV3801" and "N2V5" in p.net.values()])
    assert n_cmp == 7, "the texts below say seven comparators on -2.5 V, the model has %d" % n_cmp
    title(25.4, 30.48, "Power: twelve volts in, a quiet rail for every part of the radio",
          sub="Switchers bring the 12 V down without burning it, then nearly every rail gets a linear regulator of its own to take the ripple out.")
    section(22.86, 58.42, 241.3, 154.94, "THE TREE AT A GLANCE", "typical currents, from the parts' data sheets")
    section(22.86, 218.44, 241.3, 322.58, "TWO WAYS IN, ONE BUS", "carrier or DC jack -> eFuse -> 12 V bus")
    section(269.24, 58.42, 190.5, 281.94, "TWO SWITCHERS", "12 V -> chopped at 1.7 MHz -> 5.5 V, 3.8 V")
    section(269.24, 345.44, 190.5, 195.58, "8 V FOR THE POWER AMPLIFIER", "12 V -> bead -> 8.0 V")
    section(464.82, 25.4, 228.6, 284.48, "FIVE VOLTS, THREE TIMES", "5.5 V -> bead -> quiet regulator -> 5 V")
    section(464.82, 314.96, 228.6, 226.06, "PLUS AND MINUS 2.5 V", "3.8 V -> regulator, or charge pump")
    section(698.5, 25.4, 226.06, 284.48, "3.3 V, FIVE TIMES, AND 1.8 V", "3.8 V -> bead -> small regulator")
    section(698.5, 314.96, 226.06, 182.88, "WHO MAY SWITCH ON", "wires say when it is safe; a program may only add")
    t = tree_map(c, 25.4, 86.36)
    amp = lambda r: "%.2f A" % (t[r]["total"] / 1000.0)                  # noqa: E731
    mA = lambda r: "%.0f mA" % t[r]["total"]                             # noqa: E731
    linear = (t["5V5_SW"]["total"] + t["3V8_SW"]["total"] + t["8V0_PA"]["total"] + t["FAN_12V"]["total"]) * 0.012

    # ==== the two inputs =============================================================================================
    xi, xbus = 114.3, 251.46
    y1, y2 = 256.54, 378.46
    fe = efuse("U200", xi, y1, "12P0V", ("R200", "R201"), "R205", "R202", "C203", "C204", xbus)
    q = xy(fe, "IN")
    down("C208", q[0] - 10 * G, q[1], text="left")
    o = xy(fe, "OUT")
    down("C207", o[0] + 13 * G, o[1])
    q = xy(fe, "OVLO")
    W(q, (q[0] - 4 * G, q[1]))
    port(q[0] - 4 * G, q[1], "JACK_GOOD", face="left", size=1.0)
    # the bus: both outputs on one wire, its capacitors on it
    down("C205", o[0] + 18 * G, o[1])
    down("C206", o[0] + 23 * G, o[1])
    W((xbus, y1), (xbus, y1 - G))
    flag("12V_BUS", xbus, y1 - G)
    W((xbus, y1), (xbus, y2))
    finish(fe)
    # the jack: the barrel connector, the reverse-polarity diode, the surge parts, its eFuse
    jk = chip("J350", 40.64, y2, pin="TIP", ref_at=(27.94, y2 + 1.27), val_at=(27.94, y2 + 34.29))
    tip = xy(jk, "TIP")
    a, kk = H("D350", tip[0] + 3 * G + 3.81, tip[1], text="above")
    W(tip, a)
    tag(tip[0] + 1 * G, tip[1], "12V_JACK", size=0.8)
    finish(jk)
    fj = efuse("U350", xi, y2, None, ("R350", "R351"), "R355", "R352", "C353", "C354", xbus)
    jin = xy(fj, "IN")
    W(kk, (jin[0] - 10 * G, kk[1]))
    tag(kk[0] + 1 * G, kk[1], "JACK_IN", up=False, size=0.8)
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
    n = (q[0] + 14 * G, q[1])
    W(q, n)
    up("R358", n[0], n[1], rise=0.0, text="right")
    W(n, (n[0] + 4 * G, n[1]))
    down("R359", n[0] + 4 * G, n[1], drop=0.0)
    W((n[0] + 4 * G, n[1]), (n[0] + 9 * G, n[1]))
    port(n[0] + 9 * G, n[1], "JACK_GOOD", face="right", size=1.0)
    finish(fj)
    sig(93.98, 233.68, "The carrier's 12 V:\n1 A by the standard", at=(xi - 7 * G, y1), cols=20)
    sig(196.0, 236.22, "12 V, %s with everything on" % amp("12V_BUS"), at=(o[0] + 15.5 * G, y1), cols=17)
    sig(30.48, 358.14, "11 to 15 V", at=(tip[0] + 0.5 * G, y2), cols=20)
    note(27.94, 312.42, "U200, TPS259470A, an eFuse: a switch that watches the current through it. It passes the carrier's 12 V.\n"
         "- On above 10.0 V (402k over 54.9k against 1.20 V).\n"
         "- The limit is about 1.25 A (2.67k at ILM). The same pin tells the slow ADC the current.\n"
         "- 10 nF at DVDT lets the bus rise slowly: 13 mA into its 66 uF, no jolt.\n"
         "- OVLO is JACK_GOOD: a good supply in the jack keeps this switch off.", cols=54)
    why(147.32, 312.42, "WHY eFUSES AND NOT TWO DIODES\nDiodes also keep one supply out of the other. But a diode loses 0.4 V, knows no limit and tells nothing. "
        "This switch loses 0.04 V, stops a fault, and stays off when a wrong supply is plugged in.", cols=54)
    note(27.94, 434.34, "U350, the same part for the DC jack.\n"
         "- On above 10.0 V, off above 17.2 V, back below 15.6 V: a laptop's 20 V does no harm, the card takes no notice of it.\n"
         "- The limit is about 2.5 A (1.33k).\n"
         "- AUXOFF rises when this switch is fully on: JACK_GOOD, 1.5 to 2.5 V (51k over 10k), which U200 compares with 1.20 V.\n"
         "- It is pulled up from the jack itself, so an empty jack can never hold the carrier's supply off.", cols=54)
    note(27.94, 477.52, "The way from the jack:\n- D350 lets nothing through if the plug's poles are swapped.\n"
         "- A supply that is plugged in can ring to twice its voltage. C351's own resistance damps the ring, and D351 holds what is left under the 28 V "
         "that the eFuse stands.", cols=54)
    why(147.32, 434.34, "WHY THE JACK GOES FIRST\nWith everything on the card takes %s, more than the 1 A that the FMC standard promises a card. With a supply in the "
        "jack, the carrier's 12 V carries nothing." % amp("12V_BUS"), cols=54)
    why(147.32, 462.28, "WHY NOT THE CARRIER'S 3.3 V AS WELL\nIt feeds the carrier's own logic and is as noisy as that; the comparators here decide on millivolts. And with "
        "one source there is no moment when half of the card is awake and the other half is not.", cols=54)
    warn(27.94, 510.54, "THE JACK: 11 TO 15 V, 3 A, CENTRE POSITIVE\nThe carrier alone is enough for first tests, not for everything on. Pulling the plug while the card runs restarts it: "
         "before U200 takes over, the bus falls below 8.9 V, where the switchers stop.", cols=54)
    warn(147.32, 510.54, "%.0f W IN A CARD NEED AIR\n2 m/s across it, over both faces. A 12 V fan on the card's own header does that, fed with 12 V." % (t["12V_BUS"]["total"] * 0.012), cols=54)

    # ==== the two switchers ============================================================================================
    xs = 312.42
    yb1, yb2 = 109.22, 215.9
    b1, fb1, xf1, xo1 = buck("U320", xs, yb1, ["C320", "C321"], ("R322", "R323"), "C322", "L320", ["C323", "C324"], ("R320", "R321"), "R324", "C325")
    b2, fb2, xf2, xo2 = buck("U330", xs, yb2, ["C330", "C331"], ("R332", "R333"), "C332", "L330", ["C333", "C334"], ("R330", "R331"), "R334", "C335")
    for fb_, xf_, rlo in ((fb1, xf1, "R321"), (fb2, xf2, "R331")):
        down(rlo, xf_, fb_[1], drop=G, text="right")
    sw1, sw2 = xy(b1, "SW"), xy(b2, "SW")
    sig(xf1 + 3 * G, sw1[1] - 33.0, "5.52 V, %s, ripple 1.4 mV peak to peak (computed)" % amp("5V5_SW"), at=(xf1 + 4 * G, sw1[1]), cols=20)
    sig(xf2 + 3 * G, sw2[1] - 33.0, "3.86 V, %s" % amp("3V8_SW"), at=(xf2 + 4 * G, sw2[1]), cols=20)
    note(274.32, 163.83, "U320 and U330, TPS62933F: a step-down switcher, 3 A at most. At SW stands 12 V, 0 V, 12 V, ... and the coil averages it.\n"
         "- 59k over 10k makes 5.52 V, 38.3k over 10k makes 3.86 V (0.8 V at FB). They are 0.1 % parts: the 5.5 V must stay under the 5.7 V that the linear regulators bear.", cols=46)
    note(365.76, 163.83, "What the small parts set:\n- 12k at RT: 1.7 MHz.\n- 10 nF at SS: the output rises in 1.5 ms.\n- 100k over 14.7k at EN: on above 9.4 V of bus.", cols=46)
    why(274.32, 271.78, "WHY SWITCHERS FIRST, LINEAR AFTER\nA linear regulator burns what it takes away. From 12 V, linear regulators alone would take %.0f W for these loads; "
        "with the switchers the card takes %.0f W, and most regulators have half a volt left to burn." % (linear, t["12V_BUS"]["total"] * 0.012), cols=46)
    why(365.76, 271.78, "WHY 1.7 MHz\nThe faster the ripple, the smaller the coil and the easier the filter: the bead and capacitor before each regulator take 35 to 65 dB off it. But the "
        "chip steers by the coil's current, and has to see that ripple: 0.3 A of it, its maker says. Here it is 0.33 and 0.38 A.", cols=46)
    why(274.32, 304.8, "WHY THE F VERSION: NEVER A PULSE LEFT OUT\nTo save power, most switchers skip pulses at light load. The ripple then comes in bursts, lower and wandering in "
        "frequency, where bead and capacitor filter less. This one keeps its beat at every load.", cols=46)
    why(365.76, 304.8, "WHY JUST 5.5 AND 3.8 V\nHigher would only make heat, lower would starve the regulators: they need up to 0.24 V more than they give. And the ones for 5 V stand no "
        "more than 5.7 V.", cols=46)

    # ==== the power amplifier's regulator ==============================================================================
    pa = chip("U210", 320.04, 389.89, pin="15")
    i1, i2 = xy(pa, "15"), xy(pa, "16")
    W(i2, (i1[0] - G, i2[1]), (i1[0] - G, i1[1]))
    x4 = i1[0] - 4 * G
    W(i1, (x4, i1[1]))
    tee(i1[0] - G, i1[1])
    e = ser("FB21", x4, i1[1], dx=-1, lead=4 * G, text="above")
    W(e, (e[0] - G, e[1]), (e[0] - G, e[1] - G))
    flag("12V_BUS", e[0] - G, e[1] - G)
    down("C210", x4 - 2 * G, i1[1], text="left")
    tag(x4 + G, i1[1], "12V_PA", size=0.8)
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
    sig(xo + 4 * G, o1[1] - 27.0, "8.0 V, %s" % mA("8V0_PA"), at=(xo + 5 * G, o1[1]), cols=22)
    note(274.32, 449.58, "U210, TPS7A4700, a quiet 1 A regulator that stands 36 V.\n- 1.4 V, and the weights of the grounded pins on top: 6.4 and 0.2 V. Together 8.0 V.\n"
         "- PA_EN comes from an expander; 100k holds it low.", cols=46)
    why(365.76, 449.58, "WHY STRAIGHT FROM 12 V\nThe last amplifier is made for 8 V, more than either switcher gives. A third switcher for %s would be a third source of ripple; "
        "a linear regulator burns %.1f W instead." % (mA("8V0_PA"), t["8V0_PA"]["total"] * 0.004), cols=46)
    why(365.76, 482.6, "WHY IT RESTS OFF\nAt power-up nothing may radiate. Without a supply the last amplifier cannot, whatever its input does: a program must first ask for this rail, "
        "and then for the transmit enable as well.", cols=46)

    # ==== the 5 V rails ================================================================================================
    xa, xcap = 510.54, 594.36
    note(469.9, 45.72, "TPS7A9401, a 1 A regulator with almost no noise of its own: 0.46 uV (10 Hz to 100 kHz).\n"
         "- 150 uA through the resistor at NR/SS sets the volts: 33.2k makes 4.98 V. The 4.7 uF beside it quiets that level and lets it rise gently.\n"
         "- The divider at FB_PG only says when PG may report \"good\": at 87 %.", cols=56)
    why(584.2, 45.72, "WHY A BEAD AND A REGULATOR\nA regulator takes slow ripple out best: 110 dB at 1 kHz, 50 dB at 2 MHz. A bead with its capacitor takes fast "
        "ripple out best. Together they leave less than 0.1 uV of the switchers' ripple at the receiver's comparators (computed).", cols=56)
    rows = [(2, None, "5V0_RX: 4.98 V, %s\nFor the demodulator alone. Ripple on its supply comes out with I and Q, right before the decisions are made." % mA("5V0_RX")),
            (3, None, "5V0_TX: 4.98 V, %s\nFor the modulator alone. The card sends and receives at the same moment: a common rail would be a wire from the transmitter to "
             "the receiver." % mA("5V0_TX")),
            (4, None, "5V0_A: 5.10 V, %s\nFor the baseband amplifiers and the threshold DACs. 5.10 and not 5.0 V: the DACs double a reference of 2.5 V, and "
             "need at least 5.0 V for that." % mA("5V0_A"))]
    for k, (n, en, s) in enumerate(rows):
        yk = 114.3 + k * 25 * G
        ldo94(n, xa, yk, en_port=en)
        note(xcap, yk - 5.08, s, cols=52)
    why(xcap, 270.0, "WHY A REGULATOR FOR EVERY RAIL\nEach chip's current leaves a ripple on its supply. On a shared rail, every other chip takes it for signal. Here it would have to go "
        "backwards through one regulator and forwards through another.", cols=52)

    # ==== plus and minus 2.5 V =========================================================================================
    yp = 350.52
    ldo94(5, xa, yp, en_port="CMP_EN")
    note(xcap, yp - 7.62, "2V5: 2.48 V, %s\nThe same quiet regulator, from 3.8 V. For the seven comparators behind the input jacks (IN0 to IN2, IN4 to IN6, REF IN), "
         "the op-amps that set their thresholds, the reference clock's buffer, and the slow ADC's reference: without VADJ the telemetry reads nothing." % mA("2V5"), cols=52)
    yn = yp + 32 * G
    cp = pump(xa, yn)
    note(xcap + 3.81, yn - 7.62, "N2V5: -2.50 V, %s\nU340, LM27761: it fills C341 from 3.8 V, turns it upside down and empties it into C342, two million times a second. Its own regulator "
         "follows (105k over 100k). D340 holds the rail at ground when 2V5 dies after it: the comparators between the two would pull it up." % mA("N2V5"), cols=52)
    why(469.9, 492.76, "WHY A RAIL BELOW ZERO\nThe input jacks take pulses that stand on 0 V or go below it. A comparator can only judge what lies between its supplies.", cols=54)
    why(584.2, 492.76, "WHY A CHARGE PUMP AND NOT A THIRD SWITCHER\nIt needs no coil, so no magnetic field, and this rail is small. Its ripple, 2 mV at 2 MHz, is nothing beside pulses of "
        "hundreds of millivolts.", cols=54)

    # ==== the small regulators =========================================================================================
    note(703.58, 45.72, "TPS7A20, a small quiet regulator: 300 mA, 7 uV of noise, a fixed voltage, five pins. EN is tied to its input: it is on when 3.8 V is there. "
         "Only the comparators' waits for CMP_EN.", cols=56)
    why(817.88, 45.72, "WHY A SMALLER PART HERE\nNo rail here takes 0.2 A. The bigger part burns 15 mA for itself and needs nine parts around it; this one burns next to nothing and needs three.", cols=56)
    cells = [("U260", "FB26", "C260", "C261", None, "3V3_PLL_RX: %s\nReceive synthesizer and the 25 MHz oscillator that the carrier loop steers. Noise on an oscillator's supply becomes "
              "noise in its frequency." % mA("3V3_PLL_RX")),
             ("U270", "FB27", "C270", "C271", None, "3V3_PLL_TX: %s\nThe same for the transmitter, on the fixed oscillator. The two frequencies differ a little; on one rail each would hear the "
              "other as a slow beat." % mA("3V3_PLL_TX")),
             ("U280", "FB28", "C280", "C281", None, "3V3_A: %s\nThe parts that measure: the slow ADC, the level detectors, the DAC that steers the oscillator." % mA("3V3_A")),
             ("U290", "FB29", "C290", "C291", None, "3V3_D: %s\nLogic, expanders, LEDs: every edge leaves a dent in this rail, so they have it to themselves." % mA("3V3_D")),
             ("U300", "FB300", "C301", "C302", "CMP_EN", "3V3_CMP: %s\nThe receiver's nine comparators. Off while the FPGA's pins have no supply (below)." % mA("3V3_CMP")),
             ("U310", "FB310", "C311", "C312", None, "1V8_ADC: %s\nThe fast ADC and its 80 MHz oscillator: a clock that shakes would blur the samples." % mA("1V8_ADC"))]
    for k, (ref, bead, ci, co, en, s) in enumerate(cells):
        xk = 751.84 + (k % 2) * 114.3
        yk = 99.06 + (k // 2) * 26 * G
        ldo20(ref, bead, ci, co, xk, yk, en_port=en)
        note(xk - 45.72, yk + 24.13, s, cols=54)

    # ==== who may switch on ============================================================================================
    xr, yr = 723.9, 353.06
    up("R209", xr, yr, rise=0.0)
    W((xr, yr), (xr + 4 * G, yr))
    port(xr + 4 * G, yr, "RAILS_PG", face="right", shape="output", size=1.0)
    xv, yv = 838.2, yr
    up("R281", xv, yv, rise=0.0, text="left")
    W((xv, yv), (xv + 4 * G, yv))
    down("R282", xv + 4 * G, yv, drop=0.0)
    W((xv + 4 * G, yv), (xv + 8 * G, yv))
    port(xv + 8 * G, yv, "CMP_EN", face="right", shape="output", size=1.0)
    note(703.58, 374.65, "RAILS_PG: \"the rails are good\". Five regulators (5V0_RX, 5V0_TX, 5V0_A, 5V0_OUT, 2V5) each pull this wire down until their volts are there. When the last one lets "
         "go, R209 lifts it, and only then does the translator let the FPGA's slow lines in (its sheet).", cols=54)
    note(817.88, 374.65, "CMP_EN: the carrier's own VADJ, through 10k. It switches 3V3_CMP, 2V5 and N2V5, the supplies of every comparator that speaks to the FPGA directly.", cols=54)
    why(703.58, 414.02, "WHY ONE WIRE FOR ALL FIVE\nPG is a switch to ground. Switches in parallel make an \"and\" for the price of one resistor: one regulator that does not reach its volts is enough to pull it down.", cols=54)
    why(817.88, 414.02, "WHY THE COMPARATORS WAIT FOR VADJ\nTheir outputs go straight to pins of the FPGA. A pin whose bank has no supply must not be driven: the current would creep in "
        "through it and half wake the chip.", cols=54)
    why(703.58, 449.58, "WHY NO PROGRAM SETS THE ORDER\nEach regulator starts when its input is there. What must not happen before that, the wiring prevents. A program could be late, or absent.", cols=54)
    note(817.88, 449.58, "FOUR MORE RAILS, made the same way where they are used: 5V0_OUT (the outputs), 3V3_ST and 3V3_DRV (the station clock), 3V3_TONE (the calibration tone). The last "
         "three have 1 uF at NR/SS, for a quicker start, and stay off until a program wants them.", cols=54)
