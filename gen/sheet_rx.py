#!/usr/bin/env python3
"""The receiver, on one sheet from the antenna jack to the pins of the FMC connector: the RF chain, the
demodulator and its LO synthesizer, the two baseband amplifiers, the two arms into the nine comparators, the taps
to the ADC. Signal left to right."""
from sch import *      # noqa: F401,F403
from sch_blocks import gain_block, comparator, fda, synthesizer, mast_feed, log_detector, bead_feed
import sch

PAPER = (1041.0, 645.0)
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
    mast_feed("U1351", tee, ("C1352", "R1350", "C1355", "R1351", "C1353", "R1352", "C1354", "D1351"), "MAST_RX_EN",
              "TPS259470A, an eFuse: a switch with a current limit. It sends the DC jack's 12 V up the antenna's cable to an amplifier at the "
              "dish, if there is one.\n"
              "- MAST_RX_EN high closes it. It rests off (100 kohm).\n"
              "- R1352 sets the current limit, C1353 how fast the output rises, C1354 how long more may flow before the limit takes hold (1.8 ms). FLT_N goes low on a "
              "fault; the two feeds and the fan share that line (open drain).")
    why(27.94, 393.7, "WHY THE CABLE CARRIES THE SUPPLY TOO\nAn amplifier at the dish makes up for the cable before the cable loses anything; with the amplifier "
        "after the cable, the same loss adds noise. One coax then carries 5.8 GHz down and DC up, and a bias tee parts them.\n"
        "The tee is two coils in series: at 5.8 GHz 6.8 nH is 250 ohm and the 100 pF behind it a short, so the line hardly sees the feed; "
        "1 uH blocks what gets past it lower down. One large coil alone would not do: at 5.8 GHz it acts as a small capacitor and lets the wave through.", cols=72)
    why(27.94, 434.34, "WHY A DIODE AT THE FEED (D1351)\nPlug a shorted cable on while the feed is live, and the 1 uH coil goes on drawing its current after the eFuse has opened: up to "
        "18 A for some microseconds (computed), out of a pin that may go 0.3 V below ground. The diode gives that current another way.", cols=72)
    why(27.94, 144.78, "WHY 1.5 pF AND 2.7 nH AT THE JACK\nThey are not only a DC block and a guard against static. Together they tune out what the pads and the "
        "jack do to the line: 2 % of a wave's power turns back from these parts, where 100 pF and 18 nH (the maker's circuit) returned 10 %; with the amplifier behind them it is 4 to 8 %. What turns back goes up the "
        "cable and comes down again as an echo.", cols=72)
    # ---- the DC block and the first gain block ----------------------------------------------------------------------------
    a = ser("C1350", n_ant[0], y, lead=4 * G)
    n_in = (a[0] + 6 * G, y)
    W(a, n_in)
    down("L811", a[0] + 2 * G, y, text="left")
    tag(a[0] + 4 * G, y, "RX_IN", up=False)
    # the self-test line arrives here through 1 kohm
    st = up("R801", n_in[0], y, rise=2 * G, end=False, text="right")
    W(st, (st[0], st[1] - G))
    port(st[0], st[1] - G, "INJ_LINE", face="up", shape="input", size=1.0)
    u1, o1 = gain_block("U810", n_in, 6 * G, "L810", "R810", ["C810", "C811"], ["C812"],
                        "PMA3-83LN+, a low-noise gain block, 0.5 to 8 GHz, 50 ohm in and out.\n"
                        "- Its output pin is also its supply pin: 5.5 V comes in through the choke.\n"
                        "- Not drawn, for they are not connected inside: 1, 3 to 7, 9 and 10, grounded on the board; 11 and 12, open.")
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
               "- It sets the level into the demodulator, so that the message's levels fall where the comparators' thresholds stand, "
               "from a bench cable to the longest range.\n"
               "- Serial mode (P/S high): the word is clocked in while LE is low and takes effect on LE's rising edge.", cols=44, dy=4 * G)
    # ---- the second gain block -----------------------------------------------------------------------------------------
    c = ser("C822", xy(att, "RF2")[0], y, lead=8 * G)
    tag(xy(att, "RF2")[0] + 4 * G, y, "RX_A2")
    n2 = (c[0] + 6 * G, y)
    W(c, n2)
    down("L831", c[0] + 2 * G, y)
    tag(c[0] + 4 * G, y, "RX_G_IN", up=False)
    u2, o2 = gain_block("U830", n2, 3 * G, "L830", "R830", ["C830", "C831"], ["C832"],
                        "PMA3-83LN+ again: the second gain block brings the level up to what the demodulator wants.")
    # ---- the DC block; the detector's tap is on the node after it -------------------------------------------------------------
    d = ser("C833", o2[0], y, lead=6 * G)
    tag(o2[0] + 3 * G, y, "RX_G_OUT", up=False)
    nd = (d[0] + 6 * G, y)
    W(d, nd)
    tag(d[0] + 2 * G, y, "RX_G_PAD", size=0.8, right=False)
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
    t = up("R835", nd[0], y, rise=3 * G, end=False, text="right")
    yd = y - 41 * G
    W(t, (t[0], yd))
    port(t[0], t[1] - 2 * G, "RXDET_TAP", face="right", size=0.8)
    c = ser("C835", t[0], yd, lead=2 * G)
    tag(c[0] + G, yd, "RXDET_IN")
    return log_detector("U840", c, "R840", "C840", "C841", "R841", ["C842", "C843"],
                        "AD8317, a logarithmic detector: 1 MHz to 10 GHz, 55 dB.\n"
                        "- It taps the line through 1 kohm: some 20 dB down, and the line hardly sees it.\n"
                        "- VOUT falls by 22 mV for each dB more; VSET tied to VOUT is the measuring mode.", dx_note=55.0, dy_note=-60.0, cols=32)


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
    about(t, "HHM1907B1, a balun for 4.9 to 5.95 GHz: one line of 50 ohm into a pair of 50 ohm. The 1.5 pF keep the "
             "demodulator's input bias off it.", cols=30, dy=2 * G)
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
    about(u, "ADL5380, a quadrature demodulator, 400 MHz to 6 GHz. It multiplies the RF by the LO, and by the LO a quarter turn later: I and Q "
             "come out as two differential pairs, DC to 390 MHz.\n"
             "- 22 ohm at each output pin: the pairs to the amplifiers are 98 and 96 mm long, and source and line must have one impedance, or an "
             "edge rings.\n"
             "- ENBL grounded: always on.", cols=36, dy=6 * G)
    return u, out


def draw(c):
    title(25.4, 30.48, "The receiver: from the antenna jack to the FPGA's pins", sub="A wave comes in on the left; on the right nine pairs of wires say where in the "
          "I/Q plane it stands. No clock anywhere on the way: 3.2 ns from the jack to the connector (simulated).")
    section(22.86, 129.54, 171.45, 332.74, "ANTENNA IN", "12 V up, 5.8 GHz down")
    section(196.85, 129.54, 237.49, 312.42, "GAIN", "first amplifier -> attenuator -> second amplifier")
    section(436.88, 45.72, 203.2, 129.54, "HOW STRONG IS IT?", "tap -> log detector -> telemetry ADC")
    section(436.88, 177.8, 203.2, 264.16, "DOWN TO BASEBAND", "3 dB pad, then RF x carrier = I and Q")
    section(358.14, 444.5, 281.94, 182.88, "THE LOCAL CARRIER", "25 MHz x 232 = 5.8 GHz")
    section(642.62, 83.82, 175.26, 452.12, "BASEBAND AMPLIFIERS", "x1.8, and a level the comparators can take")
    section(820.42, 25.4, 205.74, 510.54, "NINE DECISIONS", "each: above its threshold, or below")
    y = 228.6
    tap, nd = rf_chain(y)
    detector(tap, y)
    dem, o = demodulator(nd, y)
    # ---- the LO: the receive synthesizer under the demodulator ----------------------------------------------------------
    loip, loin = xy(dem, "LOIP"), xy(dem, "LOIN")
    x0, y0, x1, y1 = box_of(dem)
    syn = synthesizer("U500", loip[0] - 63.5, y1 + 228.6, dict(
        caps=["C501", "C502", "C503", "C504", "C505", "C506", "C507"], near=["C517", "C518"], ce="R501", rfen="R502", rset="R503",
        nf="C508", bf="C509", reg="C510", c1="C511", r2="R504", c2="C512", r3="R505", c3="C513", cref="C514",
        lp="L501", ln="L502", cp="C515", cn="C516"),
        "MAX2871, a frequency synthesizer, 23.5 MHz to 6 GHz: an oscillator inside, locked to a multiple of 25 MHz.\n"
        "- RFOUTA is an open-collector pair: 27 nH to the rail at each pin, 1.5 pF on to the demodulator. RFOUTB is off.\n"
        "- CE and RFOUT_EN pulled up: it is on, and is set over SPI.")
    xu, xl = loip[0] - 4 * G, loip[0] - 2 * G
    W(syn["top"], (xu, syn["top"][1]), (xu, loip[1]), loip)
    W(syn["bottom"], (xl, syn["bottom"][1]), (xl, loin[1]), loin)
    tag(syn["top"][0] + 2 * G, syn["top"][1], netof("U850", "LOIP"))
    tag(syn["bottom"][0] + 2 * G, syn["bottom"][1], netof("U850", "LOIN"), up=False)
    port(syn["ref"][0], syn["ref"][1], far_net("C514", netof("U500", "REF_IN")),
         face="left", shape="input")

    # ---- the two baseband amplifiers ---------------------------------------------------------------------------------
    xf = snap(o["ilo"][0] + 42 * G)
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
        ct, cb = V(cap, x1, (lo[1] + hi[1]) / 2.0, text="left")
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
    xn = 650.24
    note(xn, y + 12 * G, "THS4541, a fully differential amplifier, 850 MHz: one for I, one for Q.\n"
         "- Gain 1.8: 402 ohm over 222 (200 here, 22 at the demodulator).\n"
         "- Vocm sets the common level of its outputs to VMID, 2.4 V: the middle of what the comparators can take (1.5 to 3.3 V).\n"
         "- PD comes from the comparators' own 3.3 V through 10 kohm: the amplifier is on only while they are, and never drives an input without a "
         "supply.\n- The 2.2 pF across each input pair is a place, not fitted.", cols=56)
    why(xn, y + 30 * G, "WHY 0.5 pF ACROSS 402 ohm\nIt halves the overshoot of an edge and costs 0.1 ns. No more than that: near 750 MHz the amplifier's phase turns "
        "over while its gain levels off, and with 1 pF it would stand 2.5 dB from oscillating.", cols=56)
    why(xn, y + 41 * G, "WHY 22 ohm AT EACH OUTPUT\nComparator inputs hang on each pair: a small capacitor, which an amplifier does not like to drive directly.", cols=56)
    sig(amps["I"]["armp"][0] - 5 * G, amps["I"]["armp"][1] - 20 * G, "At 1 km: +-0.15 V on each leg, about 2.4 V", at=(amps["I"]["armp"][0] + G, amps["I"]["armp"][1]), cols=18)

    # ---- the arms and the nine comparators -----------------------------------------------------------------------------
    xt = snap(xf + 15 * G + 24 * G)                         # the arms' trunks
    xc = snap(xt + 22 * G)                                  # the comparators' input pins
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
    xw = xc + 23 * G
    note(xw, 48.0, "TLV3801, a fast comparator: 0.225 ns from input to output, LVDS out. Nine of them.\n"
         "- The P arm feeds the thresholds above the idle point and the sign's, the N arm the ones below it.\n"
         "- Each threshold has its own DAC channel, through 1 kohm and 1 uF: quiet at the pin, and no more than 4.4 mA from the DAC into the "
         "input's clamp while the comparator is off.", cols=36)
    why(xw, 125.0, "WHY COMPARATORS AND NOT AN ADC\nA converter of 14 bits needs many clock periods for an answer: more than 100 ns for the one on the ADC's sheet. "
        "A comparator needs 0.2 ns and no clock. The price: the levels must be few and known beforehand.", cols=36)
    why(xw, 190.0, "WHY FOUR THRESHOLDS AN AXIS\nThey cut the plane into 25 windows: a grid of 5 x 5 points, or 3 x 3 with room round each point. Which comparators are on IS the "
        "message; the FPGA only looks it up.", cols=36)
    why(xw, 255.0, "WHY THIS COMPARATOR\nIts delay changes by 5 to 15 ps between a signal that just crosses and one that goes far over. The usual fast one (TLV3604) changes by 350 ps, and is 0.6 ns slower.", cols=36)
    why(xw, 310.0, "WHY A NINTH, FOR THE SIGN OF I\nA link that carries plain phase flips needs only this one: a wave, or the same wave upside down.", cols=36)
    note(xw, 360.0, "THE WAY OUT\nEach answer is a pair of wires, LVDS, 1.25 V +- 0.17 V, straight to two pins of the FMC connector and on to the FPGA. The two wires of a pair are "
         "equally long, and the nine pairs arrive within 0.05 ns of each other.", cols=36)
    # the gain blocks' rail: from the 5.5 V switcher through a bead (the bead and its 10 uF are by the gain blocks)
    bead_feed("FB1391", "C1391", 223.52, y - 23 * G)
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
    # ---- why it is built so, and what stands where on its nodes ----------------------------------------------------------------
    why(201.93, 338.0, "WHY GAIN, LOSS, GAIN\nThe first amplifier sets the noise: 2.0 dB for the whole receiver. What follows it counts little, so the "
        "attenuator stands there and not in front. The second amplifier comes after it, so that a strong signal is turned down before it can overload "
        "what follows. The attenuator is set between messages, never in one.", cols=54)
    why(201.93, 383.0, "WHY 1 nF AT THE CHOKES, NOT THE MAKER'S 10 pF\nBoth amplifiers hang on one rail. 10 pF and the strip to the 10 nF would resonate near 800 MHz, and the "
        "two would hear each other through the rail and might oscillate. With 1 nF nothing at the jacks makes them oscillate (computed from their maker's data, not measured).", cols=54)
    why(314.96, 338.0, "WHY NO FILTER IN THE LINE\nA filter that keeps a neighbour out also rounds the edge and holds it back, 0.6 to 1.8 ns here. This card is built to "
        "answer fast; where a neighbour is strong, a filter goes in front of RX.", cols=54)
    warn(314.96, 383.0, "NO MORE THAN +16 dBm AT RX, AND ONLY AT FULL ATTENUATION\nIt is the first amplifier's limit. At 0 dB of attenuation the comparators' inputs pass their rating "
         "from -26 dBm. After power-up the attenuator stands at 31.75 dB.", cols=54)
    why(441.96, 350.0, "WHY STRAIGHT DOWN TO DC\nThe local carrier has the signal's own frequency, so one mixer does it all: no second frequency, no image, no filter, no wait. The "
        "price: this carrier must also have the signal's phase. A loop in the FPGA sees to that (the clocks sheet).", cols=44)
    why(441.96, 61.0, "WHY A DETECTOR WHEN THERE ARE COMPARATORS\nThey see only what falls into their band. A strong stranger beside it shows here first.", cols=50)
    why(546.1, 545.0, "WHY EACH END HAS TWO SYNTHESIZERS\nTransmit and receive then work on two carriers at once. This one hangs on the oscillator that the carrier loop "
        "steers; the transmitter's hangs on the fixed one, so what we send does not follow what we hear.", cols=40)
    sig(201.93, 165.0, "At 1 km: -44 dBm on a message's peak", at=(207.01, y), cols=16)
    sig(272.0, 183.0, "-24 dBm", at=(279.4, y), cols=20)
    sig(334.0, 183.0, "-27 dBm with\n0 dB set", at=(340.36, y), cols=20)
    sig(419.0, 183.0, "-6 dBm", at=(431.8, y), cols=20)
    note(22.86, 477.0, "THE TIME THROUGH THIS SHEET, simulated\n"
         "- RF, jack to demodulator: 0.89 ns\n- the edge's climb to its threshold: 1.14 ns\n- a comparator: 0.23 ns\n- all copper from the demodulator to the connector: 0.92 ns", cols=56)
