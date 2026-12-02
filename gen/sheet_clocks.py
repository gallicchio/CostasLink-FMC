#!/usr/bin/env python3
"""The clocks: the transmit reference (the TCXO or REF IN) and REF OUT; the VCXO with its two steering paths (the
16-bit DAC or the analog integrator of the Q arm); the clock buffer that gives the carrier its reference clock; the
mid-supply reference VMID; the 1 pps input."""
from sch import *      # noqa: F401,F403
import sch

PAPER = "A1"
TITLE = "references, the VCXO's loops, 1 pps"
G = 2.54


def buffer_line(buf, r_ser, c_ser, src, pin_end, net_line, cap):
    """A Schmitt buffer driving a clock line: the buffer with its input at `src`'s y (wired from src), 124 ohm, the
    line, 10 nF at the far end into `pin_end`. Returns the buffer's handle."""
    u = chip(buf, src[0] + 4 * G, src[1], pin="A")
    W(src, xy(u, "A"))
    decouple(u, ["VCC"], [cap], side=+1)
    y = xy(u, "Y")
    e = ser(r_ser, y[0], y[1], lead=2 * G)
    k = ser(c_ser, e[0], e[1], lead=4 * G)
    tag(e[0] + 2 * G, e[1], net_line, size=0.8)
    W(k, (pin_end[0] if pin_end[1] == k[1] else k[0] + 2 * G, k[1]))
    finish(u)
    return u, k


def draw(c):
    title(25.4, 27.94, "References, the VCXO and its loops, the carrier's clock, VMID, 1 pps")

    # ---- the transmit reference -----------------------------------------------------------------------------------
    y1 = 101.6
    sw = chip("U660", 254.0, y1, pin="B1")
    b1, b2, a = xy(sw, "B1"), xy(sw, "B2"), xy(sw, "A")
    tc = chip("Y600", b1[0] - 8 * G, y1, pin="OUT")
    W(xy(tc, "OUT"), b1)
    tag(b1[0] - 4 * G, y1, "TCXO_OUT", size=0.8)
    decouple(tc, ["VCC"], ["C600"], side=+1)
    finish(tc)
    about(tc, "25 MHz TCXO (0.5 ppm): the transmit reference at rest. Its enable pin is tied high.", cols=40,
          dx=-30.0)
    sq = chip("U650", b2[0] - 22 * G, b2[1], pin="Y")
    W(xy(sq, "Y"), b2)
    tag(b2[0] - 6 * G, b2[1], "REFIN_SQ")
    decouple(sq, ["VCC"], ["C652"], side=+1)
    ai = xy(sq, "A")
    n_ac = (ai[0] - 6 * G, ai[1])
    W(n_ac, ai)
    up("R651", n_ac[0], n_ac[1], text="left")
    down("R652", n_ac[0], n_ac[1], text="left")
    tag(n_ac[0] + 2 * G, ai[1], "REFIN_AC", size=0.9)
    k = ser("C650", n_ac[0], ai[1], dx=-1, lead=2 * G)
    n_j = (k[0] - 6 * G, ai[1])
    W(k, n_j)
    down("R650", k[0] - 2 * G, ai[1], text="left")
    pj = jack("J650", n_j[0] - 4 * G, ai[1], face="right")
    W(pj, n_j)
    tag(pj[0] + G, ai[1], "REFIN_JACK", up=False, size=0.9)
    finish(sq)
    about(sq, "REF IN: a 10 MHz to 50 MHz reference on SMA (+7 to +13 dBm, sine or square; a Leo Bodnar "
              "LBE-1420/1421's logic output too).\n"
              "- 49.9 ohm, AC coupled, biased at mid-rail (12k over 10k), squared by an SN74LVC1G17 Schmitt "
              "buffer (its hysteresis keeps a slow sine from making extra edges).", cols=52)
    decouple(sw, ["VCC"], ["C660"], side=+1)
    s = xy(sw, "S")
    W(s, (s[0], s[1] + 4 * G))
    port(s[0], s[1] + 4 * G, "REF_SEL", face="down", shape="input", size=1.0)
    W((s[0], s[1] + 2 * G), (s[0] - 4 * G, s[1] + 2 * G))
    down("R660", s[0] - 4 * G, s[1] + 2 * G, drop=0.0, text="left")
    about(sw, "SN74LVC1G3157, an SPDT analog switch: the transmit reference is the TCXO (REF_SEL low, at rest) "
              "or REF IN (high, from the expander).", cols=44, dy=10 * G)
    # REF_TX_SRC: to the transmit synthesizer, to REF OUT, to the clock buffer
    n_src = (a[0] + 4 * G, a[1])
    W(a, n_src)
    e = ser("R661", n_src[0], a[1], lead=2 * G)
    W(e, (e[0] + 2 * G, e[1]))
    port(e[0] + 2 * G, e[1], "REF_TX", face="right", shape="output")
    tag(n_src[0] - 2 * G, a[1], "REF_TX_SRC", size=0.9)
    y_ro, y_c0 = a[1] + 22 * G, a[1] + 40 * G
    W(n_src, (n_src[0], y_c0))
    ro = chip("U670", n_src[0] + 4 * G, y_ro, pin="A")
    W((n_src[0], y_ro), xy(ro, "A"))
    decouple(ro, ["VCC"], ["C670"], side=+1)
    q = xy(ro, "Y")
    e = ser("R670", q[0], q[1], lead=2 * G)
    tag(q[0] + G, q[1], "REFOUT_DRV", size=0.7)
    tag(e[0] + G, e[1], "REFOUT_JACK", size=0.9)
    pj = jack("J670", e[0] + 8 * G, e[1], face="left")
    W(e, pj)
    finish(ro)
    finish(sw)
    about(ro, "REF OUT: the transmit reference again, through its own buffer and 33 ohm into the cable "
              "(3.3 V CMOS).", cols=40, dy=2 * G)

    # ---- the carrier's clock: the clock buffer between the two reference rows ------------------------------------------
    cb = chip("U640", 584.2, y_c0, pin="INP0")
    i0, i1 = xy(cb, "INP0"), xy(cb, "INP1")
    b0 = chip("U665", n_src[0] + 4 * G, y_c0, pin="A")
    W((n_src[0], y_c0), xy(b0, "A"))
    decouple(b0, ["VCC"], ["C665"], side=+1)
    q = xy(b0, "Y")
    e = ser("R6400", q[0], q[1], lead=2 * G)
    tag(q[0] + G, q[1], "CLK0_DRV", size=0.7)
    k = ser("C6400", e[0], e[1], lead=4 * G)
    tag(e[0] + 2 * G, e[1], "CLK0_LINE", size=0.8)
    W(k, i0)
    finish(b0)
    # VAC_REF: a bar beside the pins; each input's 68.1 ohm from its line down to the bar
    xv = i0[0] - 3 * G
    nn0, nn1, vr = xy(cb, "INN0"), xy(cb, "INN1"), xy(cb, "VAC_REF")
    for p_ in (nn0, nn1, vr):
        W(p_, (xv, p_[1]))
    W((xv, nn0[1]), (xv, vr[1]))
    for pin, r in (("INP0", "R6402"), ("INP1", "R6412")):
        p_ = xy(cb, pin)
        xr = p_[0] - 6 * G
        t, b = V(r, xr, p_[1] + 3.81, text="left")
        J(xr, p_[1])                                       # its top on the line: a junction, so the line is split there
        W(b, (xv, b[1]))
        tag(xr + G, p_[1], netof("U640", pin), size=0.8)
    W((xv, vr[1]), (xv - 4 * G, vr[1]))
    down("C642", xv - 4 * G, vr[1], drop=0.0, text="left")
    tag(vr[0] - G, vr[1], "VAC_REF", up=False, size=0.8)
    decouple(cb, ["VCC"], ["C640", "C641"], side=+1)
    sel = xy(cb, "IN_SEL")
    nsel = (sel[0], sel[1] + 3 * G)
    W(sel, nsel)
    down("R656", nsel[0], nsel[1], drop=0.0)
    e = ser("R655", nsel[0], nsel[1], dx=-1, lead=G, text="below")
    W(e, (e[0] - 2 * G, e[1]))
    port(e[0] - 2 * G, e[1], "CLK_SEL", face="left", shape="input", size=1.0)
    port(nsel[0], nsel[1], "CLK_SEL_B", face="right", size=0.7)
    for pin in ("OUTP0", "OUTN0"):
        q = xy(cb, pin)
        W(q, (q[0] + 4 * G, q[1]))
        port(q[0] + 4 * G, q[1], netof("U640", pin), face="right", shape="output")
    about(cb, "CDCLVD1204, an LVDS clock buffer (2.5 V): the carrier's reference clock (REF_CLK, to the FMC's "
              "clock pins).\n"
              "- Input 0: the transmit reference. Input 1: the VCXO, which the receiver's loop steers. IN_SEL "
              "(CLK_SEL from the expander, divided to 2.5 V) picks one; input 0 at rest.\n"
              "- Each source drives its line through its own Schmitt buffer and 124 ohm; at the pin 10 nF and "
              "68.1 ohm to VAC_REF end the line and bias the pin (sim/clk_edge.py: about 1 Vpp, a clean edge).\n"
              "- Only output 0 is used.", cols=56, dy=4 * G)

    # ---- the VCXO and its two steering paths ---------------------------------------------------------------------------
    y2 = y_c0 + 70 * G
    xi = 101.6
    amp = chip("U635", xi, y2, pin="2", unit=1)
    m_, p_, o_ = xy(amp, "2"), xy(amp, "3"), xy(amp, "1")
    n_s = (m_[0] - 2 * G, m_[1])
    W(n_s, m_)
    a_, b_ = H("R635", n_s[0] - 3 * G - 3.81, m_[1], text="above")
    W(b_, n_s)
    W(a_, (a_[0] - 2 * G, a_[1]))
    port(a_[0] - 2 * G, a_[1], "Q_AMPP", face="left", shape="input")
    n_r = (p_[0] - 4 * G, p_[1])
    W(n_r, p_)
    a2, b2_ = H("R636", n_r[0] - 3 * G - 3.81, p_[1], text="below")
    W(b2_, n_r)
    W(a2, (a2[0] - 2 * G, a2[1]))
    port(a2[0] - 2 * G, a2[1], "Q_AMPN", face="left", shape="input")
    bt = down("C637", n_r[0], n_r[1], end=False, text="right")
    port(bt[0], bt[1], "VMID", face="down", shape="input", size=1.0)
    port(n_r[0], n_r[1] + 1.27, "INT_REF", face="left", size=0.7)
    n_o = (o_[0] + 3 * G, o_[1])
    W(o_, n_o)
    yf = m_[1] - 6 * G
    W(n_s, (n_s[0], yf))
    ca, cb_ = H("C636", (n_s[0] + n_o[0]) / 2.0, yf, text="above")
    W((n_s[0], yf), ca)
    W(cb_, (n_o[0], yf), n_o)
    # the reset switch across the capacitor
    rs = chip("U638", n_s[0] + 6 * G, yf - 16 * G, pin="COM", mirror="y")
    com, no = xy(rs, "COM"), xy(rs, "NO")
    W((n_s[0], yf), (n_s[0], com[1]), com)
    W(no, (n_o[0], no[1]), (n_o[0], yf))
    q = xy(rs, "IN")
    W(q, (q[0], q[1] - 4 * G))
    port(q[0], q[1] - 4 * G, "LOOP_HOLD_M", face="up", shape="input", size=1.0)
    decouple(rs, ["V+"], ["C638"], side=+1, rise=6 * G)
    finish(rs)
    port(n_s[0], m_[1] - 3 * G, "INT_SUM", face="left", size=0.7)
    note(xi - 40.0, y2 + 18 * G,
         "The analog loop (rev A's, kept): the Q arm integrated. Q is the loop's phase error; 10 kohm and 100 nF "
         "make a 1 ms integrator about VMID, and its output (VC_ANA) steers the VCXO through the switch.\n"
         "- LOOP_HOLD_M high closes U638 across the capacitor: the integrator is reset and holds the VCXO at "
         "VMID's level while the loop is not wanted.", cols=52)
    # the steering switch: the integrator (NO) or the DAC (NC, at rest)
    st = chip("U630", n_o[0] + 22 * G, n_o[1], pin="NO")
    W(n_o, xy(st, "NO"))
    tag(n_o[0] + 4 * G, n_o[1], "VC_ANA")
    nc_ = xy(st, "NC")
    q = xy(st, "IN")
    W(q, (q[0], q[1] - 5 * G))
    port(q[0], q[1] - 5 * G, "LOOP_SEL", face="up", shape="input", size=1.0)
    e = ser("R630", q[0], q[1] - 3 * G, lead=G, text="above")
    gnd(e[0], e[1], rot=90)
    decouple(st, ["V+"], ["C630"], side=-1, rise=5 * G)
    dac = chip("U620", nc_[0] - 14 * G, nc_[1] + 14 * G, pin="VOUT")
    vo, vf = xy(dac, "VOUT"), xy(dac, "VFB")
    W(vf, (vf[0] + 2 * G, vf[1]), (vf[0] + 2 * G, vo[1]))
    W(vo, (nc_[0] - 3 * G, vo[1]), (nc_[0] - 3 * G, nc_[1]), nc_)
    tag(vo[0] + 5 * G, vo[1], "VC_DAC")
    for pin in ("SYNC", "SCLK", "DIN"):
        q = xy(dac, pin)
        W(q, (q[0] - 4 * G, q[1]))
        port(q[0] - 4 * G, q[1], netof("U620", pin), face="left", shape="input", size=1.0)
    q = xy(dac, "VREF")
    nv = (q[0] - 3 * G, q[1])
    W(q, nv)
    down("C621", nv[0], nv[1], drop=0.0, text="left")
    e = ser("R620", nv[0], nv[1], dx=-1, lead=G, text="above")
    W(e, (e[0], e[1] - G))
    flag("3V3_A", e[0], e[1] - G)
    tag(nv[0] + G, nv[1], "VREF_VC", size=0.7)
    decouple(dac, ["VDD"], ["C620"], side=+1)
    finish(dac)
    about(dac, "DAC8551, a 16-bit DAC: the FPGA's own loop steers the VCXO through it (the switch at rest).\n"
               "- Its reference is the 3.3 V analog rail through 100 ohm and 1 uF.", cols=46, dy=2 * G)
    com = xy(st, "COM")
    e = ser("R631", com[0], com[1], lead=2 * G)
    tag(com[0] + G, com[1], "VC_SW", size=0.8)
    n_v = (e[0] + 4 * G, e[1])
    W(e, n_v)
    down("C611", e[0] + 2 * G, e[1])
    vc = chip("Y610", n_v[0] + 8 * G, n_v[1], pin="VC")
    W(n_v, xy(vc, "VC"))
    tag(n_v[0] + 2 * G, n_v[1], "VCXO_VC")
    finish(st)
    about(st, "TS5A3159A, an SPDT analog switch: the VCXO's control from the DAC (LOOP_SEL low, at rest) or "
              "from the analog integrator (high).", cols=42, dy=2 * G)
    decouple(vc, ["VDD"], ["C610"], side=+1)
    q = xy(vc, "OUT")
    n_x = (q[0] + 4 * G, q[1])
    W(q, n_x)
    tag(q[0] + 2 * G, q[1], "VCXO_OUT")
    e = ser("R611", n_x[0], n_x[1], lead=2 * G)
    W(e, (e[0] + 2 * G, e[1]))
    port(e[0] + 2 * G, e[1], "REF_RX", face="right", shape="output")
    finish(vc)
    about(vc, "25 MHz VCXO (SX3V, +-50 ppm of pull for 0.3 to 3.0 V on VC): the receive synthesizer's "
              "reference. Moving it moves the receiver's LO: this is the Costas loop's oscillator.", cols=44,
          dy=2 * G)
    # the VCXO to the clock buffer's second input
    y_c1 = i1[1]
    W(n_x, (n_x[0], y_c1))
    b1_ = chip("U615", i1[0] - 40 * G, y_c1, pin="A")
    W((n_x[0], y_c1), xy(b1_, "A"))
    decouple(b1_, ["VCC"], ["C615"], side=+1)
    q = xy(b1_, "Y")
    e = ser("R6410", q[0], q[1], lead=2 * G)
    tag(q[0] + G, q[1], "CLK1_DRV", size=0.7)
    k = ser("C6410", e[0], e[1], lead=4 * G)
    tag(e[0] + 2 * G, e[1], "CLK1_LINE", size=0.8)
    W(k, i1)
    finish(b1_)

    # ---- VMID, the op-amp's supply, 1 pps ------------------------------------------------------------------------------
    y3 = y2 + 46 * G
    bu = chip("U635", xi + 30 * G, y3, pin="5", unit=2)
    pp, mm, oo = xy(bu, "5"), xy(bu, "6"), xy(bu, "7")
    n_d = (pp[0] - 4 * G, pp[1])
    W(n_d, pp)
    up("R637", n_d[0], n_d[1], text="left")
    down("R638", n_d[0], n_d[1], text="left")
    W(n_d, (n_d[0] - 4 * G, n_d[1]))
    down("C639", n_d[0] - 4 * G, n_d[1], text="left")
    tag(n_d[0] + 2 * G, n_d[1], "VMID_DIV", up=False, size=0.8)
    n_b = (oo[0] + 3 * G, oo[1])
    W(oo, n_b)
    W(mm, (mm[0] - G, mm[1]), (mm[0] - G, mm[1] - 4 * G), (n_b[0], mm[1] - 4 * G), n_b)
    tag(oo[0] + G, oo[1], "VMID_DRV", up=False, size=0.8)
    e = ser("R639", n_b[0], n_b[1], lead=2 * G)
    n_m = (e[0] + 4 * G, e[1])
    W(e, n_m)
    down("C631", e[0] + 2 * G, e[1])
    port(n_m[0], n_m[1], "VMID", face="right", shape="output")
    note(xi + 10 * G, y3 + 12 * G,
         "VMID: 2.40 V from the 3.3 V analog rail (3.74k over 10k), buffered by the OPA2388's second half; "
         "22 ohm before its 1 uF (the op-amp's capacitive-load limit). Every common mode on the receive side "
         "comes from it: the two baseband amplifiers' and the integrator's.", cols=50)
    pw = chip("U635", xi, y3 - 6 * G, pin="8", unit=3)
    decouple(pw, ["8"], ["C635"], side=+1)
    finish(pw)
    about(pw, "U635 is one OPA2388 (a dual zero-drift op-amp, rail to rail): drawn as its two amplifiers, A the "
              "integrator above and B the VMID buffer beside this, and C, its supply.", cols=40, dy=2 * G)
    # 1 pps
    yp = y3 + 2 * G
    pp_ = jack("J680", 400.0, yp, face="right")
    n1 = (pp_[0] + 6 * G, yp)
    W(pp_, n1)
    down("R680", pp_[0] + 3 * G, yp)
    e = ser("R681", n1[0], yp, lead=G)
    n2 = (e[0] + 4 * G, yp)
    W(e, n2)
    down("R682", e[0] + 2 * G, yp)
    tag(pp_[0] + G, yp, "PPS_JACK", size=0.8)
    pu = chip("U680", n2[0] + 4 * G, yp, pin="A")
    W(n2, xy(pu, "A"))
    tag(e[0] + G, yp, "PPS_RAW", up=False, size=0.8)
    decouple(pu, ["VCC"], ["C680"], side=+1)
    q = xy(pu, "Y")
    W(q, (q[0] + 4 * G, q[1]))
    port(q[0] + 4 * G, q[1], "PPS_M", face="right", shape="output")
    finish(pu)
    about(pu, "1 pps in (a GPS receiver's pulse): high impedance (10 kohm; the 49.9 ohm termination is a place, "
              "fit it for a source that wants one), 100 ohm into an SN74LVC1G17, whose input takes 5 V.", cols=44)
    finish(cb)
