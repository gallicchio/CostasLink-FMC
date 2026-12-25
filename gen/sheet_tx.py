#!/usr/bin/env python3
"""The transmitter, on one sheet from the pins of the FMC connector to the antenna jack: the FPGA's sixteen drive
lines through the resistor network into the modulator, the modulator's LO synthesizer, the attenuator, the driver,
the PA, the antenna jack with its mast feed, and the coupled tap to the detector and the self-test switch. Signal
left to right."""
from sch import *      # noqa: F401,F403
from sch_blocks import gain_block, synthesizer, mast_feed, log_detector, bead_feed
import sch

PAPER = "A1"
TITLE = "the transmitter: FPGA to antenna"
G = 2.54

# each baseband line: its four 68.1 ohm (connector pin -> joined node), the 174 ohm to the modulator's pin, the
# 124 ohm to ground there, the 909 ohm from the trim DAC; the modulator's pin
LINES = [("I", "P", ["R700", "R702", "R704", "R706"], "R708", "R709", "R712", "IBBP"),
         ("I", "N", ["R701", "R703", "R705", "R707"], "R710", "R711", "R713", "IBBN"),
         ("Q", "P", ["R720", "R722", "R724", "R726"], "R728", "R729", "R732", "QBBP"),
         ("Q", "N", ["R721", "R723", "R725", "R727"], "R730", "R731", "R733", "QBBN")]


def drive(mod):
    """The drive network: sixteen connector lines in four groups of four, each group joined and taken to one of the
    modulator's four baseband pins."""
    pitch = 3 * G
    x_port = 60.96
    rows = [xy(mod, ln[6]) for ln in LINES]
    # the groups' middles straddle the modulator's rows: the top two groups come down to their rows, the bottom two up
    span = 5 * pitch                                           # a group's four rows and the gap after it: no line
                                                               # then steps as far as the next group's first row
    y0 = snap((rows[0][1] + rows[3][1]) / 2.0 - 1.5 * span - 1.5 * pitch)
    x_j = x_port + 2 * G + 7.62 + 3 * G                        # the joined node's bar
    xr = rows[0][0] - 22 * G                                   # the 174 ohm's centre
    for k, (ax, leg, rs, r_ser, r_sh, r_trim, pin) in enumerate(LINES):
        ys = [y0 + k * span + i * pitch for i in range(4)]
        for i, (r, yy) in enumerate(zip(rs, ys)):
            a, b = H(r, x_port + 2 * G + 3.81, yy, text="above")
            W((x_port, yy), a)
            port(x_port, yy, far_net(r, "TX%s_J%s" % (ax, leg)), face="left", shape="input", size=1.0)
            W(b, (x_j, yy))
        for p_, q_ in zip(ys, ys[1:]):
            W((x_j, p_), (x_j, q_))
        joined = "TX%s_J%s" % (ax, leg)
        ym = ys[1] + pitch / 2.0                               # the bar's middle
        ym = snap(ym)
        dst = rows[k][1]
        xjog = x_j + (6 + (k if k < 2 else 3 - k) * 3) * G     # each line's step at its own x, the outer ones further
        a, b = H(r_ser, xr, dst, text="above" if leg == "P" else "below")
        W((x_j, ym), (xjog, ym), (xjog, dst), a)
        tag(x_j + 2 * G, ym, joined, up=(k % 2 == 0), size=0.9)
        xn = b[0] + 2 * G
        W(b, (xn, dst))
        down(r_sh, xn, dst, text="left")
        t = up(r_trim, xn + 3 * G, dst, rise=G, end=False, text="right")
        W((xn, dst), (xn + 3 * G, dst))
        port(t[0], t[1], far_net(r_trim, netof("U740", pin)), face="right", shape="input", size=0.9)
        W((xn + 3 * G, dst), rows[k])
        tag(xn + 6 * G, dst, netof("U740", pin), size=0.9)
    note(x_port - 30.0, y0 + 4 * span + 6 * G,
         "The drive network. The FPGA sends each baseband level as four LVDS pairs (a 4-bit word: 15 levels "
         "from four lines of equal weight, the sum of their states). Each line's 68.1 ohm and the joined node "
         "make a resistive adder; the 174 ohm into the modulator's pin with 124 ohm to ground there sets the "
         "swing and the 0.5 V bias the ADL5375-05 wants (sim/tx_drive.py). The 909 ohm from the trim DAC "
         "nulls the carrier (the LO leaking through a DC offset).\n"
         "- On the board the 68.1 ohm are four 0402 x 4 arrays (RN700, RN701, RN720, RN721), one for each "
         "joined node.\n"
         "- The pairs and the node lines are matched in length: the 16 lines reach the modulator within "
         "a few picoseconds (hardware/checks/pairs.json).", cols=62)


def tx_inhibit(mod):
    """The modulator's output disable (on its bottom edge, at the right): the FPGA's TX_EN inverted by an open
    drain, pulled up to 5 V; the inverter drawn mirrored to the right of the pin, under the modulator."""
    d = xy(mod, "DSOP")
    u = chip("U795", d[0] + 16 * G, d[1] + 16 * G, pin="Y", mirror="y")
    y = xy(u, "Y")
    W(y, (d[0], y[1]), d)
    up("R795", d[0] + 6 * G, y[1], rise=2 * G, text="right")
    tag(d[0] + 2 * G, y[1], "TX_INH", size=0.9)
    W((d[0], y[1]), (d[0], y[1] + 6 * G))
    port(d[0], y[1] + 6 * G, "TX_INH", face="down", shape="output", size=1.0)
    a = xy(u, "A")
    W(a, (a[0] + 4 * G, a[1]))
    port(a[0] + 4 * G, a[1], "TX_EN", face="right", shape="input")
    decouple(u, ["VCC"], ["C795"], side=+1)
    finish(u)
    about(u, "SN74LVC1G06, an inverter with an open-drain output: TX_INH.\n"
             "- TX_EN low (the FPGA not transmitting, or the translator off): TX_INH is pulled to 5 V, the "
             "modulator's output is off (DSOP high: about 40 dB less) and the four trigger drivers are held off.\n"
             "- TX_EN high pulls TX_INH low: the modulator transmits.", cols=50, dy=G)


def draw(c):
    title(25.4, 27.94, "The transmitter: from the pins of the FMC connector to the antenna jack")
    # ---- the modulator --------------------------------------------------------------------------------------------
    mod = chip("U740", 279.4, 172.72, pin="IBBP")
    decouple(mod, ["VPS1", "VPS2"], ["C740", "C741", "C742", "C743", "C744"], side=+1, rise=4 * G)
    grounds(mod, ["2", "5", "8", "11", "12", "14", "17", "19", "20", "23", "25"])
    drive(mod)
    tx_inhibit(mod)
    # the LO: the transmit synthesizer under the modulator
    loip, loin = xy(mod, "LOIP"), xy(mod, "LOIN")
    x0, y0, x1, y1 = box_of(mod)
    syn = synthesizer("U520", loip[0] - 63.5, y1 + 40.64, dict(
        caps=["C521", "C522", "C523", "C524", "C525", "C526", "C527"], ce="R521", rfen="R522", rset="R523",
        nf="C528", bf="C529", reg="C530", c1="C531", r2="R524", c2="C532", r3="R525", c3="C533", cref="C534",
        lp="L521", ln="L522", cp="C535", cn="C536"),
        "MAX2871, a frequency synthesizer (23.5 MHz to 6 GHz): the transmitter's LO, the carrier itself.\n"
        "- Its 25 MHz reference is the board's TCXO or the REF IN jack (the clocks sheet), not the VCXO "
        "the receiver's loop steers: the transmitted carrier does not move with the receiver.\n"
        "- RFOUTA: 27 nH to the 3.3 V rail at each pin, 1.5 pF to the modulator. The two legs are laid equal "
        "in length to 0.03 mm (pair_check.py).\n"
        "- CE and RFOUT_EN pulled up: on, and set over SPI.")
    xu, xl = loip[0] - 4 * G, loip[0] - 2 * G
    W(syn["top"], (xu, syn["top"][1]), (xu, loip[1]), loip)
    W(syn["bottom"], (xl, syn["bottom"][1]), (xl, loin[1]), loin)
    tag(syn["top"][0] + 2 * G, syn["top"][1], netof("U740", "LOIP"))
    tag(syn["bottom"][0] + 2 * G, syn["bottom"][1], netof("U740", "LOIN"), up=False)
    port(syn["ref"][0], syn["ref"][1], far_net("C534", netof("U520", "REF_IN")), face="left", shape="input")
    about(mod, "ADL5375-05, a quadrature modulator (400 MHz to 6 GHz).\n"
               "- What it does: the I pair times the LO plus the Q pair times the LO turned 90 degrees. With I and Q "
               "each a 4-bit level from the FPGA, the carrier's phase and amplitude follow the FPGA's word with "
               "nothing clocked in between: the transmit half of the turnaround is copper and this chip.\n"
               "- The -05 version wants its baseband inputs biased at 0.5 V; the drive network sets that.\n"
               "- DSOP high turns the output off (TX_INH).", cols=58, dy=6 * G)

    # ---- the RF chain ----------------------------------------------------------------------------------------------------
    rf = xy(mod, "RFOUT")
    y = rf[1]
    a = ser("C745", rf[0], y, lead=4 * G)
    tag(rf[0] + 2 * G, y, "TX_MOD")
    att = chip("U750", a[0] + 8 * G, y, pin="RF1")
    W(a, xy(att, "RF1"))
    tag(a[0] + 2 * G, y, "TX_A1")
    decouple(att, ["VDD", "P/S"], ["C750", "C751"], side=+1)
    grounds(att, ["1", "24", "23", "22", "21", "20", "19", "4", "25"])
    gb = [xy(att, n) for n in ("6", "7", "8", "9", "10", "11", "12", "13", "15")]
    top, bot = bar(gb, gb[0][0] + G)
    W(bot, (bot[0], bot[1] + G))
    gnd(bot[0], bot[1] + G)
    for pin in ("CLK", "SI", "LE"):
        q = xy(att, pin)
        W(q, (q[0] - 2 * G, q[1]))
        port(q[0] - 2 * G, q[1], netof("U750", pin), face="left", shape="input", size=1.0)
    about(att, "PE43711, a digital step attenuator: 0 to 31.75 dB in 0.25 dB steps.\n"
               "- It sets the transmitted power: the PA's output follows it dB for dB.\n"
               "- At power-up it is at its maximum, 31.75 dB, until the FPGA writes it.", cols=48, dy=4 * G)
    # the driver; its rail from the 5.5 V switcher through a bead
    bead_feed("FB1390", "C1390", xy(att, "RF2")[0] + 10 * G, y - 34 * G)
    c2 = ser("C752", xy(att, "RF2")[0], y, lead=8 * G)
    tag(xy(att, "RF2")[0] + 4 * G, y, "TX_A2")
    n2 = (c2[0] + 6 * G, y)
    W(c2, n2)
    down("L761", c2[0] + 2 * G, y)
    tag(c2[0] + 4 * G, y, "TX_D_IN", up=False)
    u1, o1 = gain_block("U760", n2, 3 * G, "L760", "R760", ["C760", "C761"], ["C762"],
                        "PMA3-83LN+, a gain block (0.4 to 8 GHz, matched to 50 ohm inside): the PA's driver.\n"
                        "- Its output pin is also its supply pin: 5.5 V through the choke.")
    # the PA
    c3 = ser("C763", o1[0], y, lead=6 * G)
    tag(o1[0] + 3 * G, y, "TX_D_OUT", up=False)
    n3 = (c3[0] + 6 * G, y)
    W(c3, n3)
    down("C774", c3[0] + 2 * G, y)
    tag(c3[0] + 4 * G, y, "TX_P_IN", up=False)
    pa, o2 = gain_block("U770", n3, 3 * G, "L770", "R770", ["C770", "C771", "C772"], [],
                        "PMA3-83MP+, a medium-power gain block: the PA (+22 dBm at 1 dB compression at 6 GHz).\n"
                        "- 8 V through its choke. Iadj sets its bias current: R771 and R772 divide the 8 V rail.\n"
                        "- C774 (0.3 pF) on its input and the place for C775 on its output tune the match at 5.8 GHz "
                        "(sim/aslaid/cascade.py).", skip=("Iadj",))
    q = xy(pa, "Iadj")
    nb = (q[0], q[1] + 5 * G)                                 # below the PA's ground: its name reads clear of it
    W(q, nb)
    down("R772", nb[0], nb[1], drop=G, text="left")
    e = ser("R771", nb[0], nb[1], lead=G, text="below")
    W(e, (e[0] + G, e[1]), (e[0] + G, e[1] - G))
    flag("8V0_PA", e[0] + G, e[1] - G)
    port(nb[0], nb[1], "PA_IADJ", face="left", size=0.8)
    # the output: the unfitted shunt, the DC block, the tap, the antenna
    xo = o2[0] + 3 * G
    W(o2, (xo, y))
    down("C775", xo, y)
    tag(o2[0] + G, y, "TX_P_OUT", up=False, size=0.9)
    d = ser("C773", xo, y, lead=2 * G)
    nt = (d[0] + 9 * G, y)                                   # the tap stands clear of the PA's bias capacitors
    W(d, nt)
    tag(d[0] + 2 * G, y, "TX_OUT")
    e = ser("C1300", nt[0], y, lead=2 * G)
    n_ant = (e[0] + 8 * G, y)
    W(e, n_ant)
    tag(e[0] + 2 * G, y, "TX_ANT")
    t = down("L1300", n_ant[0], y, drop=2 * G, end=False, text="left")
    m = (t[0], t[1] + 2 * G)
    W(t, m)
    W(m, (m[0] + 12 * G, m[1]))
    down("C1301", m[0] + 4 * G, m[1])
    down("R1306", m[0] + 12 * G, m[1])                      # bleeds the antenna's centre: with L1301 off nothing else does
    tag(m[0] + 2 * G, m[1], "MTX_RF")
    f = down("L1301", m[0], m[1], end=False, text="left")
    tee = (f[0], f[1] + 3 * G)
    W(f, tee)
    mast_feed("U1301", tee, ("C1302", "R1300", "C1305", "R1301", "C1303", "R1302", "C1304"), "MAST_TX_EN",
              "TPS259470A, an eFuse: the DC that goes up the transmit coax to a masthead amplifier, as on the "
              "receive side.\n"
              "- MAST_TX_EN high closes it; it rests off (100 kohm). FLT_N is shared with the receive feed.\n"
              "- L1301 is not fitted: fit a 1 uH 1008 to use this feed (DESIGN_NOTES 19.11).")
    pj = jack("J1300", n_ant[0] + 8 * G, y, face="left")
    W(n_ant, pj)
    # the tap, above the line: 1 kohm off the output, a DC block, the switch
    t = up("R775", nt[0], y, rise=3 * G, end=False, text="left")
    ys = y - 34 * G
    W(t, (t[0], ys))
    port(t[0], t[1] - 2 * G, "TX_TAP", face="right", size=0.8)
    k = ser("C776", t[0], ys, lead=2 * G)
    sw = chip("U780", k[0] + 8 * G, ys, pin="RFC")
    W(k, xy(sw, "RFC"))
    tag(k[0] + 2 * G, ys, "TX_TAP_B")
    for pin, r in (("V1", "R780"), ("V2", "R781")):
        q = xy(sw, pin)
        nq = (q[0], q[1] + 2 * G)
        W(q, nq)
        down(r, nq[0], nq[1], drop=G, text="left" if pin == "V1" else "right")
        W(nq, (nq[0] + (-6 if pin == "V1" else 6) * G, nq[1]))
        port(nq[0] + (-6 if pin == "V1" else 6) * G, nq[1], netof("U780", pin), face="left" if pin == "V1" else "right",
             shape="input", size=1.0)
    for pin in ("5", "7"):
        q = xy(sw, pin)
        W(q, (q[0], q[1] + G))
        gnd(q[0], q[1] + G)
    r1, r2 = xy(sw, "RF1"), xy(sw, "RF2")
    k1 = ser("C781", r1[0], r1[1], lead=3 * G)
    tag(r1[0] + G, r1[1], "TXDET_SW", size=0.8)
    tag(k1[0] + G, k1[1], "TXDET_IN")
    k2 = ser("C782", r2[0], r2[1], lead=3 * G, text="below")
    tag(r2[0] + G, r2[1], "ST_SW", up=False, size=0.8)
    W(k2, (k2[0] + 4 * G, k2[1]))
    port(k2[0] + 4 * G, k2[1], "ST_LINE", face="right", shape="output")
    finish(sw)
    about(sw, "SKY13370, an SPDT RF switch (0.1 to 6 GHz).\n"
              "- The transmitted signal's tap (1 kohm off the output: about 26 dB down) goes either to the "
              "detector (RF1) or, for the self-test, over ST_LINE into the receiver's input (RF2), so that the "
              "board can measure its own turnaround with no antenna.\n"
              "- V1 and V2 from the expander; both low (the resting state, 100 kohm) leaves the tap open.",
              cols=54, dy=8 * G)
    log_detector("U790", k1, "R790", "C790", "C791", "R791", ["C792", "C793"],
                 "AD8317, a logarithmic detector: the transmitted power, read by the telemetry ADC (TXDET_V).\n"
                 "- About 22 mV per dB, falling as the level rises.")
    finish(mod)
