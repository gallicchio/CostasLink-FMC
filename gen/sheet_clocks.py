#!/usr/bin/env python3
"""The clocks: REF IN through a comparator, the TCXO, where the references go; the VCXO with its two ways of steering (the 16-bit
DAC or the analog integrator of the Q arm); the buffer that gives the FPGA its reference clock; the mid-supply voltage VMID.
(Which reference goes where is chosen on the radio sheet.)"""
from sch import *      # noqa: F401,F403
import sch
import sheet_inputs

PAPER = (645.16, 436.88)
TITLE = "references, the VCXO's loops"
G = 2.54


def gate(ref, x, y, cap_side=+1):
    """A 74LVC1G34 with its input pin at (x, y), its capacitor beside its supply pin."""
    u = chip(ref, x, y, pin="A", ref_at=(x + 5 * G + 1.0, y - 3.3), val_at=(x + 5 * G + 1.0, y + 8.2))
    decouple(u, ["VCC"], ["C" + ref[1:]], side=cap_side)
    return u


def line_out(u, r, drv, line):
    """A gate's output through its resistor on to a line across the board; returns the line's near end."""
    q = xy(u, "Y")
    W(q, (q[0] + 4 * G, q[1]))
    tag(q[0] + G, q[1], drv, size=0.8)
    e = ser(r, q[0] + 4 * G, q[1], lead=0.0)
    tag(e[0] + G, e[1], line, size=0.8)
    return e


# ---- the sheet -----------------------------------------------------------------------------------------------------------------
def draw(c):
    title(25.4, 27.94, "The references: what each synthesizer counts from, and the loop that follows the other station",
          sub="A synthesizer makes 5.8 GHz by multiplying a slow, steady oscillator by 232. Whatever is wrong with that oscillator is multiplied too.")
    section(9 * G, 19 * G, 91 * G, 75 * G, "REF IN", "a laboratory's 10 MHz -> 50 ohm -> comparator -> logic")
    section(101 * G, 19 * G, 59 * G, 31 * G, "THE CARD'S OWN 25 MHz")
    section(101 * G, 51 * G, 59 * G, 43 * G, "WHERE THE CHOSEN ONE GOES")
    section(161 * G, 19 * G, 84 * G, 91 * G, "A CLOCK FOR THE FPGA", "two lines in -> one of them -> LVDS")
    section(9 * G, 95 * G, 151 * G, 71 * G, "THE OSCILLATOR THAT FOLLOWS THE OTHER STATION", "phase error -> loop -> voltage -> 25 MHz")
    section(161 * G, 111 * G, 84 * G, 35 * G, "THE MIDDLE VOLTAGE", "3.3 V -> divider -> op-amp -> 2.40 V")
    ref_in(16 * G, 35 * G)
    tcxo(33 * G)
    ends = outward(58 * G)
    vcxo_line = follower(28 * G, 124 * G)
    fpga_clock(188 * G, 70 * G, ends, vcxo_line)
    middle(184 * G, 123 * G)
    say()


def ref_in(x0, ym):
    u = sheet_inputs.tile(650, "REFIN", x0, ym, "U652", 1, pins_out=False)
    p, n = xy(u, "OUT-"), xy(u, "OUT+")                     # both pin pairs are swapped: the signal is on IN-
    r = chip("U651", 85 * G, ym, pin="A")
    a, b = xy(r, "A"), xy(r, "B")
    ya, yb = min(p[1], n[1]), max(p[1], n[1])
    W(n, (n[0] + 5 * G, n[1]), (n[0] + 5 * G, b[1]), b)
    W(p, (p[0] + 3 * G, p[1]), (p[0] + 3 * G, a[1]), a)
    tag(81 * G, a[1], "REFIN_P", size=0.8)
    tag(81 * G, b[1], "REFIN_N", up=False, size=0.8)
    decouple(r, ["VCC"], ["C656"], side=+1)
    q = xy(r, "R")
    W(q, (q[0] + G, q[1]))
    port(q[0] + G, q[1], "REFIN_SQ", face="right", shape="output", size=0.9)
    finish(u)
    finish(r)
    sheet_inputs.spare_unit("U652", 78 * G, ym + 24 * G)
    sheet_inputs.amp_power("U652", ("C657", "C658"), 91 * G, ym + 18 * G)


def tcxo(y):
    u = chip("Y600", 124 * G, y, pin="OUT")
    q = xy(u, "OUT")
    W(q, (q[0] + 2 * G, y))
    port(q[0] + 2 * G, y, "TCXO_OUT", face="right", shape="output", size=1.0)
    decouple(u, ["VCC"], ["C600"], side=+1)
    finish(u)
    port(110 * G, y + 9 * G, "REF_SEL", face="left", shape="input", size=1.0)
    W((110 * G, y + 9 * G), (112 * G, y + 9 * G))
    down("R660", 112 * G, y + 9 * G, drop=0.0)


def outward(y):
    """REF_TX_SRC to the transmit synthesizer and to the FPGA's clock buffer; REFOUT_SRC to its jack."""
    xs = 113 * G
    port(110 * G, y, "REF_TX_SRC", face="left", shape="input", size=1.0)
    W((110 * G, y), (xs, y))
    e = ser("R661", xs, y, lead=G)
    port(e[0] + G, y, "REF_TX", face="right", shape="output", size=1.0)
    W(e, (e[0] + G, y))
    yb = y + 12 * G
    b = gate("U665", 117 * G, yb)
    W((xs, y), (xs, yb), xy(b, "A"))
    J(xs, y)
    k = line_out(b, "R6400", "CLK0_DRV", "CLK0_LINE")
    finish(b)
    yr = y + 28.5 * G
    b = gate("U670", 117 * G, yr)
    W((112 * G, yr), xy(b, "A"))
    port(112 * G, yr, "REFOUT_SRC", face="left", shape="input", size=1.0)
    e = line_out(b, "R670", "REFOUT_DRV", "REFOUT_JACK")
    W(e, jack("J670", e[0] + 8 * G, yr, face="left"))
    finish(b)
    return k


def follower(x, y):
    """The analog integrator, the DAC, the switch between them, the VCXO; returns the far end of the VCXO's line."""
    amp = chip("U635", x, y, pin="2", unit=1)
    m_, p_, o_ = xy(amp, "2"), xy(amp, "3"), xy(amp, "1")
    n_s, n_r = (m_[0] - 2 * G, m_[1]), (m_[0] - 3 * G, p_[1])
    # the two legs of Q, 49.9 kohm each
    a_, b_ = H("R635", n_s[0] - 4.5 * G, m_[1], text="above")
    W(b_, n_s, m_)
    W(a_, (a_[0] - G, a_[1]))
    port(a_[0] - G, a_[1], "Q_AMPP", face="left", shape="input", size=1.0)
    a_, b_ = H("R636", n_s[0] - 4.5 * G, p_[1], text="below")
    W(b_, n_r, p_)
    W(a_, (a_[0] - G, a_[1]))
    port(a_[0] - G, a_[1], "Q_AMPN", face="left", shape="input", size=1.0)
    bt = down("C637", n_r[0], n_r[1], end=False, drop=2 * G)
    J(*n_r)
    W(bt, (bt[0], bt[1] + 2 * G))
    port(bt[0], bt[1] + G, "INT_ZR", face="right", size=0.8)
    bt = down("R633", bt[0], bt[1] + 2 * G, drop=0.0, end=False)
    port(bt[0], bt[1], "VMID", face="down", shape="input", size=1.0)
    port(n_r[0], n_r[1] + G, "INT_REF", face="right", size=0.8)
    # the integrator's capacitor and its resistor, the switch that empties them
    n_o = (n_s[0] + 14 * G, o_[1])
    yf = m_[1] - 6 * G
    ca, cb = H("C636", n_s[0] + 4 * G, yf, text="above")
    ra, rb = H("R632", n_o[0] - 4 * G, yf, text="above")
    W(n_s, (n_s[0], yf), ca)
    J(*n_s)
    W(cb, ra)
    tag(cb[0] + G, yf, "INT_Z", up=False, size=0.8)
    W(rb, (n_o[0], yf), n_o)
    rs = chip("U638", n_s[0] + 3 * G, yf - 7 * G, pin="COM", mirror="y")
    com, no = xy(rs, "COM"), xy(rs, "NO")
    W((n_s[0], yf), (n_s[0], com[1]), com)
    J(n_s[0], yf)
    W(no, (n_o[0], no[1]), (n_o[0], yf))
    J(n_o[0], yf)
    q = xy(rs, "IN")
    yh = q[1] - 4 * G
    W(q, (q[0], yh), (n_s[0] - 7 * G, yh))
    port(n_s[0] - 7 * G, yh, "LOOP_HOLD_M", face="left", shape="input", size=1.0)
    down("R404", n_s[0] - 4 * G, yh, text="left")
    decouple(rs, ["V+"], ["C638"], side=+1)
    finish(rs)
    port(n_s[0], m_[1] - 3 * G, "INT_SUM", face="left", size=0.8)
    # the switch: the integrator (NO) or the DAC (NC, at rest)
    st = chip("U630", n_o[0] + 22 * G, n_o[1], pin="NO")
    W(o_, n_o, xy(st, "NO"))
    J(*n_o)
    tag(n_o[0] + 4 * G, n_o[1], "VC_ANA", size=1.0)
    nc_, q = xy(st, "NC"), xy(st, "IN")
    yl = q[1] - 6 * G
    W(q, (q[0], yl), (q[0] + 6 * G, yl), (q[0] + 9 * G, yl))
    down("R630", q[0] + 6 * G, yl)
    port(q[0] + 9 * G, yl, "LOOP_SEL", face="right", shape="input", size=1.0)
    decouple(st, ["V+"], ["C630"], side=-1, rise=5 * G)
    dac = chip("U620", nc_[0] - 14 * G, nc_[1] + 14 * G, pin="VOUT")
    vo, vf = xy(dac, "VOUT"), xy(dac, "VFB")
    W(vf, (vf[0] + 2 * G, vf[1]), (vf[0] + 2 * G, vo[1]))
    J(vf[0] + 2 * G, vo[1])
    W(vo, (nc_[0] - 3 * G, vo[1]), (nc_[0] - 3 * G, nc_[1]), nc_)
    tag(vo[0] + 5 * G, vo[1], "VC_DAC", size=1.0)
    for pin in ("SYNC", "SCLK", "DIN"):
        q = xy(dac, pin)
        W(q, (q[0] - G, q[1]))
        port(q[0] - G, q[1], netof("U620", pin), face="left", shape="input", size=1.0)
    q = xy(dac, "VREF")
    nv = (q[0] - 4 * G, q[1])
    W(q, nv)
    down("C621", nv[0], nv[1], text="left")
    e = ser("R620", nv[0], nv[1], dx=-1, lead=2 * G)
    W(e, (e[0] - G, e[1]), (e[0] - G, e[1] - G))
    flag("3V3_A", e[0] - G, e[1] - G)
    tag(nv[0], nv[1], "VREF_VC", size=0.8)
    decouple(dac, ["VDD"], ["C620"], side=+1)
    finish(dac)
    com = xy(st, "COM")
    W(com, (com[0] + 3 * G, com[1]))
    tag(com[0] + G, com[1], "VC_SW", up=False, size=0.8)
    e = ser("R631", com[0] + 3 * G, com[1], lead=0.0)
    down("C611", e[0] + 2 * G, e[1])
    vc = chip("Y610", e[0] + 11 * G, e[1], pin="VC")
    W(e, xy(vc, "VC"))
    tag(e[0] + 5 * G, e[1], "VCXO_VC", size=1.0)
    finish(st)
    decouple(vc, ["VDD"], ["C610"], side=+1)
    q = xy(vc, "OUT")
    n_x = (q[0] + 5 * G, q[1])
    W(q, n_x, (n_x[0] + 3 * G, n_x[1]))
    port(n_x[0] + 3 * G, n_x[1], "VCXO_OUT", face="right", shape="output", size=1.0)
    finish(vc)
    # back from the selector: the receive synthesizer's reference
    r0 = (q[0] - G, q[1] + 11 * G)
    port(r0[0], r0[1], "REF_RX_SRC", face="left", shape="input", size=1.0)
    e = ser("R611", r0[0], r0[1], lead=2 * G)
    W(e, (e[0] + 2 * G, e[1]))
    port(e[0] + 2 * G, e[1], "REF_RX", face="right", shape="output", size=1.0)
    # to the FPGA's clock buffer, through its own gate
    yb = 107 * G
    b = gate("U615", n_x[0] + 5 * G, yb)
    W(n_x, (n_x[0], yb), xy(b, "A"))
    J(*n_x)
    k = line_out(b, "R6410", "CLK1_DRV", "CLK1_LINE")
    finish(b)
    return k


def fpga_clock(x, y, k0, k1):
    """The LVDS buffer with its two lines' ends: 10 nF, and 68.1 ohm to the buffer's own bias voltage."""
    cb = chip("U640", x, y, pin="INP0")
    i0, i1 = xy(cb, "INP0"), xy(cb, "INP1")
    xv = i0[0] - 3 * G
    nn0, nn1, vr = xy(cb, "INN0"), xy(cb, "INN1"), xy(cb, "VAC_REF")
    for p_ in (nn0, nn1):
        W(p_, (xv, p_[1]))
    W((xv, nn0[1]), (xv, vr[1]))
    J(xv, nn1[1])
    W(vr, (xv, vr[1]))
    W((xv, vr[1]), (xv - 7 * G, vr[1]))
    J(xv, vr[1])
    down("C642", xv - 7 * G, vr[1], text="left")
    tag(xv - 3 * G, vr[1], "VAC_REF", up=False, size=0.8)
    for pin, r, cap, k in (("INP0", "R6402", "C6400", k0), ("INP1", "R6412", "C6410", k1)):
        p_ = xy(cb, pin)
        xr = p_[0] - 7 * G
        t, b = V(r, xr, p_[1] + 3.81, text="left")
        J(xr, p_[1])
        W(b, (xv, b[1]))
        J(xv, b[1])
        a, e = H(cap, p_[0] - 13 * G, p_[1])
        W(e, p_)
        tag(p_[0] - 6 * G, p_[1], netof("U640", pin), size=0.8)
        if abs(k[1] - p_[1]) < 1e-6:
            W(k, a)
        else:
            W(k, (163 * G, k[1]), (163 * G, a[1]), a)
    decouple(cb, ["VCC"], ["C640", "C641"], side=+1)
    sel = xy(cb, "IN_SEL")
    ys = sel[1] + 3 * G
    W(sel, (sel[0], ys))
    J(sel[0], ys)
    down("R669", sel[0], ys, drop=0.0)
    e = ser("R668", sel[0], ys, dx=-1, lead=4 * G)
    W(e, (e[0] - G, e[1]))
    port(e[0] - G, e[1], "CLK_SEL", face="left", shape="input", size=1.0)
    tag(sel[0] - 3 * G, ys, "CLK_SEL_B", size=0.7)
    for pin in ("OUTP0", "OUTN0"):
        q = xy(cb, pin)
        W(q, (q[0] + 4 * G, q[1]))
        port(q[0] + 4 * G, q[1], netof("U640", pin), face="right", shape="output", size=1.0)
    finish(cb)


def middle(x, y):
    """VMID on the other half of the integrator's op-amp, and that op-amp's supply."""
    bu = chip("U635", x, y, pin="5", unit=2)
    pp, mm, oo = xy(bu, "5"), xy(bu, "6"), xy(bu, "7")
    n_d = (pp[0] - 3 * G, pp[1])
    W(pp, n_d, (n_d[0] - 5 * G, n_d[1]))
    up("R637", n_d[0], n_d[1], text="left")
    down("R638", n_d[0], n_d[1], text="left")
    down("C639", n_d[0] - 5 * G, n_d[1], text="left")
    tag(n_d[0] - 5 * G, n_d[1], "VMID_DIV", size=0.8)
    n_b = (oo[0] + 2 * G, oo[1])
    W(oo, n_b)
    W(mm, (mm[0] - G, mm[1]), (mm[0] - G, mm[1] - 4 * G), (n_b[0], mm[1] - 4 * G), n_b)
    J(*n_b)
    tag(oo[0] + G, oo[1], "VMID_DRV", up=False, size=0.8)
    e = ser("R639", n_b[0], n_b[1], lead=2 * G)
    W(e, (e[0] + 6 * G, e[1]))
    down("C631", e[0] + 2 * G, e[1])
    port(e[0] + 6 * G, e[1], "VMID", face="right", shape="output", size=1.0)
    pw = chip("U635", 167 * G, y - G, pin="8", unit=3)
    decouple(pw, ["8"], ["C635"], side=+1)
    finish(pw)


# ---- what the boxes say ---------------------------------------------------------------------------------------------------------
def say():
    # REF IN
    a, b, c, y = 11 * G, 41 * G, 71 * G, 67 * G
    note(a, y, "For a clock better than the card's own: 10 or 25 MHz from a rubidium clock, a maser, a GPS receiver. U650 compares the jack with a level that software sets "
         "through REFIN_D: 0 V for a sine, the middle of the swing for logic.", cols=36)
    warn(a, y + 16 * G, "-2 TO +2.5 V AT THE JACK, NO MORE\nU650 compares what is above -1 V: a "
         "sine of +10 dBm just fits, and so does 3.3 V logic from a source of 50 ohm. Keep the level, 0.6 x REFIN_D - 1 V, within 1.5 V of the signal.", cols=36)
    why(b, y, "WHY A COMPARATOR, NOT A GATE\nA gate wants a tall signal and turns over where it likes. U650 turns over where the sine crosses zero, its steepest place. "
        "An edge that is late here is late in the carrier too.", cols=36)
    why(b, y + 16 * G, "WHY R650 IS 0 ohm\nThe other inputs halve the signal here. Twice the height crosses zero twice as fast, and the same noise moves the edge half as far.", cols=36)
    why(c, y, "WHY U651 BEHIND IT\nThe comparator speaks LVDS, 0.35 V on a wire. A synthesizer wants 0.7 V or more. U651 makes 3.3 V logic of it.", cols=33)
    why(c, y + 14 * G, "WHY 3.3 kohm BACK (R658)\nOnce U650 has turned over, its threshold steps back by 10 mV. A slow or noisy edge is then counted once.", cols=33)
    sig(12 * G, 24.5 * G, "10 MHz, +7 dBm: +-0.7 V", at=(18 * G, 35 * G), cols=14)
    # the TCXO
    x = 131 * G
    note(x, 23 * G, "Y600, a TCXO: a crystal and a thermometer that corrects it, to a few parts in a million. The transmitter counts from it until something better is chosen.", cols=33)
    why(x, 36 * G, "WHY NOT THE VCXO FOR BOTH\nThe VCXO follows what we hear. If we sent by it too, two stations would chase each other.", cols=33)
    note(103 * G, 47 * G, "REF_SEL low: this one. High: REF IN.", cols=36)
    # where it goes
    note(129 * G, 57 * G, "REF_TX_SRC is what the radio sheet chose: TCXO, REF IN, VCXO, or the station clock's 125 MHz.", cols=35)
    note(135 * G, 74.5 * G, "REF OUT has a choice of its own. Another card or an instrument can count from the same clock: 3.3 V, about 1.6 V into 50 ohm.", cols=28)
    # the clock for the FPGA
    a, b, c = 164 * G, 204 * G, 213 * G
    note(a, 25 * G, "U640, a CDCLVD1204: it copies one of two inputs to an LVDS pair, REF_CLK, for the clock pins of the FPGA (three more pairs are not used).\n- CLK_SEL low: the transmitter's "
         "reference.\n- CLK_SEL high: the VCXO, which follows the other station.", cols=46)
    why(a, 41 * G, "WHY A GATE BEFORE THESE TWO LINES (U665, U615)\nAn oscillator's own edge may take 5 to 8 ns. On so slow an edge a few millivolts from a neighbour wire move the crossing, or make "
        "two of one. The gate's edge takes about 1 ns.", cols=46)
    why(b, 25 * G, "WHY LVDS\nTwo wires, 0.35 V between them. What disturbs both alike does not count, and it suits an FPGA bank of 1.8 V, which 3.3 V logic would harm.", cols=46)
    why(b, 37 * G, "WHY 124 ohm AND 68.1 ohm\n68.1 ohm ends the line in about its own resistance, so that nothing comes back. With 124 ohm at the start, 1.06 V are left of 3.3.", cols=46)
    warn(c, 62 * G, "A 2.5 V PART\nNo pin may go more than 0.2 V above its supply. So the clocks come with 1 V, and R668 and R669 divide CLK_SEL.", cols=34)
    why(c, 80 * G, "WHY 10 nF, AND VAC_REF\nThe buffer decides about a level of its own, VAC_REF, some 1.2 V. The capacitor keeps the line's level out, 68.1 ohm brings this one to the pin. Each pair's "
        "other pin sits on it alone.", cols=38)
    sig(171 * G, 59 * G, "1.06 V peak to peak, about VAC_REF", at=(178.5 * G, 70 * G), cols=20)
    # the loop
    x, y = 113 * G, 117 * G
    note(71 * G, 101 * G, "Y610, a VCXO: a 25 MHz crystal that a voltage pulls by at least +-100 parts in a million. The receive synthesizer multiplies it by 232: turn the voltage, and the receiver's "
         "carrier turns.", cols=38)
    why(x, y + 2 * G, "WHY IT HAS TO FOLLOW\nTwo crystals never agree. One part in a million is 5800 turns a second at 5.8 GHz: every point in the I/Q plane would run in a circle. The loop turns this "
        "oscillator until they stand still.", cols=54)
    why(x, y + 16 * G, "WHY TWO WAYS TO STEER\nThe FPGA's way, at rest and in use: it sees I and Q through the ADC and writes U620. It can search for the carrier and tell a true lock from a false one.\n"
        "The analog way needs no program: U635 adds up Q until Q is zero.", cols=54)
    warn(x, y + 32 * G, "0.3 TO 3.0 V ON VCXO_VC\nOnly there the maker promises the pull. Which way it goes, and how steeply, is not stated: the program measures it.", cols=54)
    yb = 153 * G
    sig(10.5 * G, 111 * G, "Q, the phase error", at=(19.2 * G, 124 * G), cols=14)
    why(11 * G, yb, "WHY 1.2 kohm AFTER EACH 100 nF\nThe VCXO adds up frequency into phase; the integrator adds up once more. Two such in a row swing for ever. The resistor lets quick changes, above "
        "1.3 kHz, straight through, and the loop settles.", cols=54)
    why(62 * G, yb, "WHY 16 BITS (U620, a DAC8551)\nA step of 50 uV moves the carrier by some 23 Hz. With 12 bits it would jump by 370.", cols=44)
    note(50 * G, 101 * G, "U638 empties the capacitor: with LOOP_HOLD_M high the integrator waits near 2.4 V. A program holds it so before it chooses this way.", cols=30)
    note(62 * G, 133 * G, "U630, an analog switch.\n- LOOP_SEL low: the DAC steers.\n- High: the integrator.", cols=32)
    note(73 * G, 143 * G, "REF_RX_SRC: the VCXO, or the station's 125 MHz when two stations take turns on one carrier.", cols=36)
    # the middle voltage
    x, y = 164 * G, 134 * G
    why(x, y, "WHY 2.40 V\nThe comparators of I and Q can compare from 1.5 to 3.3 V. This is the middle: as much room upward as downward.", cols=40)
    why(202 * G, y, "WHY AN OP-AMP, AND 22 ohm\nThe divider alone is too weak to stand still while others draw from it. The op-amp holds it, but its maker promises no "
        "steady output into 1 uF: 22 ohm keep the two apart.", cols=46)
    note(212 * G, 117 * G, "The level about which I and Q swing in the amplifiers and the integrator. U635, an OPA2388, holds two op-amps: this one, and the integrator.", cols=36)
