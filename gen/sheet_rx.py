#!/usr/bin/env python3
"""The receiver, on one sheet from the antenna jack to the pins of the FMC connector: the RF chain, the
demodulator and its LO synthesizer, the two baseband amplifiers, the two arms into the nine comparators, the taps
to the ADC. Signal left to right."""
from sch import *      # noqa: F401,F403
from sch_blocks import gain_block, comparator, fda, synthesizer, mast_feed, log_detector, bead_feed
import sch

PAPER = "A0"
TITLE = "the receiver: antenna to comparators"
G = 2.54


def rf_chain(y):
    """The RF line: jack, mast feed, first gain block, attenuator, second gain block, to the detector's tap."""
    # ---- the antenna jack and the mast feed ------------------------------------------------------------------------
    p = jack("J1350", 152.4, y, face="right")
    n_ant = (p[0] + 6 * G, y)
    W(p, n_ant)
    tag(p[0] + 3 * G, y, "RX_ANT")
    # the bias tee: 6.8 nH off the line (the 100 pF behind it is a short at 5.8 GHz), then 1 uH to the feed
    t = down("L1350", n_ant[0], y, drop=2 * G, end=False, text="left")
    m = (t[0], t[1] + 2 * G)
    W(t, m)
    W(m, (m[0] + 4 * G, m[1]))
    down("C1351", m[0] + 4 * G, m[1])
    tag(m[0] + 2 * G, m[1], "MRX_RF")
    f = down("L1351", m[0], m[1], end=False, text="left")
    tee = (f[0], f[1] + 3 * G)
    W(f, tee)
    mast_feed("U1351", tee, ("C1352", "R1350", "C1355", "R1351", "C1353", "R1352", "C1354"), "MAST_RX_EN",
              "TPS259470A, an eFuse: a switch with a current limit, for the DC that goes up the coax to a masthead "
              "amplifier.\n"
              "- MAST_RX_EN high closes it: the jack's supply (JACK_IN, 12 V) goes through 1 uH and 6.8 nH onto the "
              "antenna line. It rests off (100 kohm), and with no supply at the jack nothing is fed.\n"
              "- R1352 sets the current limit; C1353 the rate the output rises at; C1354 how long an overload may last.\n"
              "- FLT_N goes low on a fault; the two feeds share the line (open drain).")
    note(n_ant[0] + 12 * G, y + 10 * G, "The bias tee. At 5.8 GHz 6.8 nH is 250 ohm and the 100 pF behind it a short: "
         "the feed hangs on the line as a small shunt reactance. The 1 uH (1008) carries the DC and blocks what "
         "the 6.8 nH lets through below the band.\nC1350 is 1.5 pF, not a large block: its reactance and L811's (2.7 nH, not the maker's 18) "
         "match the line's parts, so that little returns up the antenna's cable (sim/aslaid/chains.py).", cols=40)
    # ---- the DC block and the first gain block ----------------------------------------------------------------------------
    a = ser("C1350", n_ant[0], y, lead=4 * G)
    n_in = (a[0] + 6 * G, y)
    W(a, n_in)
    down("L811", a[0] + 2 * G, y)
    tag(a[0] + 4 * G, y, "RX_IN", up=False)
    # the self-test line arrives here through 1 kohm
    st = up("R801", n_in[0], y, rise=2 * G, end=False, text="left")
    W(st, (st[0], st[1] - G))
    port(st[0], st[1] - G, "INJ_LINE", face="up", shape="input", size=1.0)
    u1, o1 = gain_block("U810", n_in, 6 * G, "L810", "R810", ["C810", "C811"], ["C812"],
                        "PMA3-83LN+, a low-noise gain block (0.4 to 8 GHz, matched to 50 ohm inside).\n"
                        "- The first stage: its noise figure is the receiver's.\n"
                        "- Its output pin is also its supply pin: 5.5 V comes in through the choke.\n"
                        "- 1 nF at the choke, not the maker's 10 pF: that would resonate near 800 MHz with the strip to\n"
                        "  the 10 nF, and the two amplifiers would talk through their rail (sim/aslaid/rail_loop.py).\n"
                        "- Pins 1, 3 to 7 and 9 to 12 are not connected inside and are not drawn.")
    # ---- the step attenuator ------------------------------------------------------------------------------------------
    b = ser("C813", o1[0], y, lead=6 * G)
    tag(o1[0] + 3 * G, y, "RX_L_OUT", up=False)
    att = chip("U820", b[0] + 8 * G, y, pin="RF1")
    W(b, xy(att, "RF1"))
    tag(b[0] + 2 * G, y, "RX_A1")
    decouple(att, ["VDD", "P/S"], ["C820", "C821"], side=+1)
    grounds(att, ["1", "24", "23", "22", "21", "20", "19", "4", "25"])
    gb = [xy(att, n) for n in ("6", "7", "8", "9", "10", "11", "12", "13", "15")]
    top, bot = bar(gb, gb[0][0] + G)
    W(bot, (bot[0], bot[1] + G))
    gnd(bot[0], bot[1] + G)
    for pin in ("CLK", "SI", "LE"):
        q = xy(att, pin)
        W(q, (q[0] - 2 * G, q[1]))
        port(q[0] - 2 * G, q[1], netof("U820", pin), face="left", shape="input", size=1.0)
    about(att, "PE43711, a digital step attenuator: 0 to 31.75 dB in 0.25 dB steps.\n"
               "- It sets the level into the demodulator, so that the comparators' windows stay where the "
               "thresholds can reach them from a 1 m bench link to the longest range.\n"
               "- Serial mode (P/S high): the word is clocked in while LE is low and takes effect on LE's rising "
               "edge. The parallel pins are grounded.", cols=50, dy=4 * G)
    # ---- the second gain block -----------------------------------------------------------------------------------------
    c = ser("C822", xy(att, "RF2")[0], y, lead=8 * G)
    tag(xy(att, "RF2")[0] + 4 * G, y, "RX_A2")
    n2 = (c[0] + 6 * G, y)
    W(c, n2)
    down("L831", c[0] + 2 * G, y)
    tag(c[0] + 4 * G, y, "RX_G_IN", up=False)
    u2, o2 = gain_block("U830", n2, 3 * G, "L830", "R830", ["C830", "C831"], ["C832"],
                        "PMA3-83LN+ again: the second gain block.\n"
                        "- With the first it makes up for the attenuator's and the demodulator's losses and "
                        "sets the level at the comparators.")
    # ---- the DC block; the detector's tap is on the node after it -------------------------------------------------------------
    d = ser("C833", o2[0], y, lead=6 * G)
    tag(o2[0] + 3 * G, y, "RX_G_OUT", up=False)
    nd = (d[0] + 6 * G, y)
    W(d, nd)
    tag(d[0] + 2 * G, y, "RX_G_PAD")
    # the detector's tap stays before the 3 dB pad, whose far side goes on to the balun
    down("R837", nd[0] + 2 * G, y)
    p = ser("R836", nd[0] + 4 * G, y, lead=G)
    W(nd, (nd[0] + 4 * G, y))
    np = (p[0] + 6 * G, y)
    W(p, np)
    down("R838", p[0] + 2 * G, y)
    tag(p[0] + 4 * G, y, "RX_DEM")
    return nd, np


def detector(nd, y):
    """The power detector on a 1 kohm tap of the RF line at `nd`, drawn above the line."""
    t = up("R835", nd[0], y, rise=3 * G, end=False, text="left")
    yd = y - 32 * G
    W(t, (t[0], yd))
    port(t[0], t[1] - 2 * G, "RXDET_TAP", face="right", size=0.8)
    c = ser("C835", t[0], yd, lead=2 * G)
    tag(c[0] + G, yd, "RXDET_IN")
    return log_detector("U840", c, "R840", "C840", "C841", "R841", ["C842", "C843"],
                        "AD8317, a logarithmic detector (1 MHz to 10 GHz, 55 dB).\n"
                        "- What it is for: the level after the two gain blocks, read by the telemetry ADC. The FPGA "
                        "sets the attenuator from it, and a strong signal out of band shows here before it shows in "
                        "the comparators.\n"
                        "- It taps the line through 1 kohm (26 dB down, and the line hardly sees it) into its own "
                        "51 ohm.\n"
                        "- VOUT falls as the level rises: about 22 mV per dB. VSET tied to VOUT is the measurement "
                        "mode.\n"
                        "- CLPF open: the fastest response.", dx_note=60.0)


def demodulator(nd, y):
    """The balun and the demodulator; returns the handle and the four output nodes after their 22 ohm."""
    t = chip("T850", nd[0] + 8 * G, y, pin="UNBAL")
    W(nd, xy(t, "UNBAL"))
    grounds(t, ["4"])
    b1, b2 = xy(t, "BAL1"), xy(t, "BAL2")
    c1 = ser("C850", b1[0], b1[1], lead=2 * G)
    c2 = ser("C851", b2[0], b2[1], lead=2 * G, text="below")
    tag(b1[0] + G, b1[1], "BAL_1", size=0.8)
    tag(b2[0] + G, b2[1], "BAL_2", up=False, size=0.8)
    u = chip("U850", c1[0] + 8 * G, c1[1], pin="RFIP")
    W(c1, xy(u, "RFIP"))
    W(c2, xy(u, "RFIN"))
    tag(c1[0] + 3 * G, c1[1], "DEM_RFP", size=0.8)
    tag(c2[0] + 3 * G, c2[1], "DEM_RFN", up=False, size=0.8)
    about(t, "HHM1907B1, a 1:1 balun for 4.9 to 5.95 GHz: the line's 50 ohm to the demodulator's differential "
             "50 ohm input. No DC path through it; the 1.5 pF block the demodulator's input bias.", cols=40, dy=2 * G)
    # its seven capacitors to the left, over the balun: to the right the I pair rises to its amplifier
    decouple(u, ["6", "13", "24"], ["C852", "C853", "C854", "C855", "C856", "C857", "C858"], side=-1, rise=7 * G)
    grounds(u, ["7", "1", "2", "5", "8", "11", "14", "17", "18", "20", "23", "25"])
    out = {}
    for pin, r, key, txt in (("ILO", "R868", "ilo", "above"), ("IHI", "R867", "ihi", "below"),
                             ("QLO", "R878", "qlo", "above"), ("QHI", "R877", "qhi", "below")):
        q = xy(u, pin)
        e = ser(r, q[0], q[1], lead=4 * G, text=txt)
        tag(q[0] + G, q[1], netof("U850", pin), up=(txt == "above"), size=0.7)
        out[key] = e
    finish(u, skip=("LOIP", "LOIN"))                       # the LO comes from the synthesizer below (draw())
    about(u, "ADL5380, a quadrature demodulator (400 MHz to 6 GHz).\n"
             "- What it does: multiplies the RF by the LO and by the LO turned 90 degrees. I and Q come out at "
             "baseband, DC to 390 MHz, each as a differential pair on a common level.\n"
             "- The receiver is direct conversion: with the LO on the carrier, a BPSK signal's data is the sign of I, "
             "and Q is the loop's phase error.\n"
             "- 22 ohm at each output pin: the pairs to the amplifiers are 98 mm (I) and 96 mm (Q) long on the board, and "
             "the resistors make each leg's source its line's impedance, so that an edge does not ring.\n"
             "- ENBL grounded: always on. ADJ open: the default bias.", cols=58, dy=6 * G)
    return u, out


def draw(c):
    title(25.4, 27.94, "The receiver: from the antenna jack to the pins of the FMC connector")
    y = 228.6
    tap, nd = rf_chain(y)
    detector(tap, y)
    dem, o = demodulator(nd, y)
    # ---- the LO: the receive synthesizer under the demodulator ----------------------------------------------------------
    loip, loin = xy(dem, "LOIP"), xy(dem, "LOIN")
    x0, y0, x1, y1 = box_of(dem)
    syn = synthesizer("U500", loip[0] - 63.5, y1 + 40.64, dict(
        caps=["C501", "C502", "C503", "C504", "C505", "C506", "C507"], ce="R501", rfen="R502", rset="R503",
        nf="C508", bf="C509", reg="C510", c1="C511", r2="R504", c2="C512", r3="R505", c3="C513", cref="C514",
        lp="L501", ln="L502", cp="C515", cn="C516"),
        "MAX2871, a frequency synthesizer (23.5 MHz to 6 GHz): the receiver's LO.\n"
        "- A VCO locked to the 25 MHz reference by a fractional-N PLL. The LO is the carrier's frequency: the "
        "demodulator brings the signal straight down to baseband.\n"
        "- The 25 MHz reference here is the VCXO that the Costas loop steers (the clocks sheet): the loop moves "
        "this LO onto the arriving carrier's phase.\n"
        "- RFOUTA is an open-collector pair: 27 nH to the 3.3 V rail at each pin, 1.5 pF to the demodulator. "
        "RFOUTB is off and tied to the rail.\n"
        "- CE and RFOUT_EN pulled up: the part is on and is set over SPI.")
    xu, xl = loip[0] - 4 * G, loip[0] - 2 * G
    W(syn["top"], (xu, syn["top"][1]), (xu, loip[1]), loip)
    W(syn["bottom"], (xl, syn["bottom"][1]), (xl, loin[1]), loin)
    tag(syn["top"][0] + 2 * G, syn["top"][1], netof("U850", "LOIP"))
    tag(syn["bottom"][0] + 2 * G, syn["bottom"][1], netof("U850", "LOIN"), up=False)
    port(syn["ref"][0], syn["ref"][1], far_net("C514", netof("U500", "REF_IN")),
         face="left", shape="input")

    # ---- the two baseband amplifiers ---------------------------------------------------------------------------------
    xf = snap(o["ilo"][0] + 44 * G)
    yi, yq = y - 16 * G, y + 70 * G
    print("rx: RX_DEM node x %.1f, demodulator outputs end x %.1f, amplifiers x %.1f" % (nd[0], o["ilo"][0], xf))
    amps = {}
    for ax, yc, parts, lo, hi in (
            ("I", yi, dict(r_in=("R860", "R861"), r_fb=("R862", "R863"), c_fb=("C860", "C861"), r_out=("R865", "R866"),
                           r_vocm="R864", c_vocm="C863", caps=["C864", "C865"]), o["ilo"], o["ihi"]),
            ("Q", yq, dict(r_in=("R870", "R871"), r_fb=("R872", "R873"), c_fb=("C870", "C871"), r_out=("R875", "R876"),
                           r_vocm="R874", c_vocm="C873", caps=["C874", "C875"]), o["qlo"], o["qhi"])):
        xin = xf - 16 * G
        a = fda("U860" if ax == "I" else "U870", xf, yc, xin=xin, **parts)
        amps[ax] = a
        # the pair from the demodulator: the unfitted capacitor across it, then up (or down) to the amplifier
        x1 = lo[0] + 6 * G                                  # the capacitor's place
        x2 = x1 + (6 if ax == "I" else 10) * G              # where the upper line turns
        x3 = x2 + (4 if ax == "I" else -4) * G              # where the lower line turns: outside the upper line's turn
        cap = "C862" if ax == "I" else "C872"
        ct, cb = V(cap, x1, (lo[1] + hi[1]) / 2.0, text="right")
        W(ct, (x1, lo[1]))
        W(cb, (x1, hi[1]))
        W(lo, (x2, lo[1]), (x2, a["inn"][1]), a["inn"])
        W(hi, (x3, hi[1]), (x3, a["inp"][1]), a["inp"])
        tag(lo[0] + 2 * G, lo[1], "DEM_%sLO" % ax)
        tag(hi[0] + 2 * G, hi[1], "DEM_%sHI" % ax, up=False)
        u = a["u"]
        im, ip = xy(u, "IN-"), xy(u, "IN+")
        tag(im[0] - 2 * G, im[1], "%s_INN" % ax, size=0.8)
        tag(ip[0] - 2 * G, ip[1], "%s_INP" % ax, up=False, size=0.8)
        tag(a["outp"][0] + G, a["outp"][1], "%s_AMPP" % ax, size=0.8)
        tag(a["outn"][0] + G, a["outn"][1], "%s_AMPN" % ax, up=False, size=0.8)
        tag(a["fbp"][0] - G, a["fbp"][1], "%s_FBP" % ax, size=0.8)
        tag(a["fbn"][0] - G, a["fbn"][1], "%s_FBN" % ax, up=False, size=0.8)
        port(a["vocm"][0], a["vocm"][1], "VMID", face="right", shape="input", size=1.0)
        port(xy(u, "Vocm")[0], xy(u, "Vocm")[1] + 12 * G, "%s_VOCM" % ax, face="left", size=0.7)
    about(amps["I"]["u"], "THS4541, a fully differential amplifier (850 MHz), one for I and one for Q.\n"
          "- Gain 2 (402 ohm over 200 ohm) from the demodulator's pair to the pair that drives the comparators' "
          "arm and the ADC's tap.\n"
          "- Vocm sets the output's common level to VMID, the middle of the comparators' input range.\n"
          "- 0.5 pF across each feedback resistor halves the overshoot. No more than that: near 750 MHz the amplifier's "
          "own gain levels off as its phase turns over, and 1 pF leaves 2.5 dB before it oscillates.\n"
          "- The 2.2 pF across the input pair is a place, not fitted.\n"
          "- 22 ohm in each output isolates the amplifier from the arm's capacitance (five comparator inputs).\n"
          "- PD from the comparators' 3.3 V through 10 kohm (R869, R879): the amplifier is on only while the "
          "comparators are, so it never drives their inputs while they are unpowered.",
          cols=58, dy=22 * G, dx=-40.0)

    # ---- the arms and the nine comparators -----------------------------------------------------------------------------
    xt = snap(xf + 15 * G + 22 * G)                         # the arms' trunks
    xc = snap(xt + 26 * G)                                  # the comparators' input pins
    pitch = 17 * G
    cells = {"I": (yi, [("U902", "R904", "C904", "C905"), ("U903", "R906", "C906", "C907"), ("U908", "R916", "C916", "C917")],
                   [("U900", "R900", "C900", "C901"), ("U901", "R902", "C902", "C903")]),
             "Q": (yq, [("U906", "R912", "C912", "C913"), ("U907", "R914", "C914", "C915")],
                   [("U904", "R908", "C908", "C909"), ("U905", "R910", "C910", "C911")])}
    # the comparators' rail's bulk capacitor, at the top of their column
    yt = yi - 9 * G - 2 * pitch - 14 * G
    W((xc + 10 * G, yt), (xc + 10 * G, yt - G))
    flag("3V3_CMP", xc + 10 * G, yt - G)
    down("C920", xc + 10 * G, yt, drop=0.0)
    note(xc + 16 * G, yt - 2 * G, "TLV3801, a fast comparator (225 ps) with an LVDS output, nine of them: each arm's "
         "level against a threshold from the DACs.\n"
         "- The P arm (I_OUTP) feeds three, the N arm two: each pair of window comparators brackets a level; "
         "SGN_I is the sign of I, the data bit.\n"
         "- 1 kohm and 1 uF on each threshold: quiet at the pin, and at most 4.4 mA into the input's clamp "
         "while the comparator is off and its DAC (on 5 V) is not.\n"
         "- The LVDS pairs go straight to the FMC connector: this is the receive half of the turnaround.",
         cols=58)
    # the gain blocks' rail: from the 5.5 V switcher through a bead (the bead and its 10 uF are by the gain blocks)
    bead_feed("FB1391", "C1391", 150.0, y - 40 * G)
    for ax, (yc, ups, dns) in cells.items():
        a = amps[ax]
        for arm, group, sgn in ((a["armp"], ups, -1), (a["armn"], dns, +1)):
            net = "%s_OUT%s" % (ax, "P" if sgn < 0 else "N")
            W(arm, (xt, arm[1]))
            tag(arm[0] + 4 * G, arm[1], net, up=(sgn < 0))
            ys = []
            for k, (ref, r, cth, cv) in enumerate(group if sgn > 0 else list(reversed(group))):
                # the IN- pin's row: the P arm's comparators stand above the amplifier's level, the N arm's below
                yk = snap(yc + sgn * (9 * G + k * pitch))
                comparator(ref, xc, yk, r, cth, cv, (xt, yk))
                ys.append(yk)
            ys = sorted(ys + [arm[1]])
            for p, q in zip(ys, ys[1:]):
                W((xt, p), (xt, q))
