#!/usr/bin/env python3
"""The transmitter, on one sheet from the pins of the FMC connector to the antenna jack: the FPGA's sixteen drive
lines through the resistor network into the modulator, the modulator's LO synthesizer, the attenuator, the driver,
the PA, the antenna jack with its mast feed, and the coupled tap to the detector and the self-test switch. Signal
left to right."""
from sch import *      # noqa: F401,F403
from sch_blocks import gain_block, synthesizer, mast_feed, log_detector, bead_feed
import sch
from sch_cells import run

PAPER = (926.0, 560.0)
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
    yb = 274.32
    note(27.94, yb, "FOUR PAIRS AN AXIS, ADDED BY RESISTORS\nThe FPGA sends each of I and Q as four LVDS pairs. The four + legs meet through "
         "68 ohm each, and so do the four - legs. As one pair after the other turns over, the two nodes move through five equally spaced levels, in opposite "
         "directions.\n- The 68 ohm are arrays of four: RN700, RN701, RN720, RN721.\n"
         "- The 909 ohm bring a small voltage from the trim DAC, 95 uV a step: it moves the idle point and nulls the carrier that leaks through.", cols=64)
    why(27.94, yb + 35.0, "WHY PAIRS, AND ALL OF THEM ALWAYS ON\nThe source then has one resistance at every level, so the steps are equal; the middle of the pair stands "
        "still while its legs move; and no change passes through a level outside its two ends, however the pairs are skewed.", cols=64)
    why(147.32, yb, "WHY NO DAC\nA fast converter takes its data on a clock and answers some clocks later. Here a changed word is at the modulator 1.3 ns after it leaves "
        "the connector. The price is few levels: five an axis, a grid of 5 x 5.", cols=64)
    why(147.32, yb + 21.0, "WHY 68 ohm IN EACH LEG\nWhen three pairs pull up and one pulls down, that one would carry 12 to 21 mA for as long as the level stands. With "
        "68 ohm it is 5 to 7 mA.", cols=64)
    why(147.32, yb + 39.0, "WHY 174 ohm OVER 124 ohm\nLVDS stands about 1.2 V above ground; the modulator wants 0.5 V. This divider gives 0.46 to 0.52 V, by the bank's own voltage, with no amplifier to wait for.", cols=64)
    sig(rows[0][0] - 22 * G, rows[0][1] - 17 * G, "0.35 to 0.57 V; five levels, 0.11 V apart between the legs (a 1.8 V bank)", at=(rows[0][0] - 9 * G, rows[0][1]), cols=22)


def tx_inhibit(mod):
    """The modulator's output disable, from the mute's gates (the radio sheet), and the enable of OUT0 to OUT3."""
    d = xy(mod, "DSOP")
    W(d, (d[0], d[1] + 6 * G))
    port(d[0], d[1] + 6 * G, "TX_MUTE", face="down", shape="input", size=1.0)
    u = chip("U795", 434.34, 386.08, pin="Y")
    run(u, "A", "_ _ _ d:R796")
    run(u, "Y", "u:R795")
    decouple(u, ["VCC"], ["C795"], side=+1)
    finish(u)
    note(486.41, 365.76, "SN74LVC1G06, an inverter with an open-drain output. OUT_INH high holds the drivers of OUT0 to OUT3 off; it falls when software sets "
         "OUT_EN on the expander.", cols=56)
    why(486.41, 385.0, "WHY AN OPEN DRAIN, PULLED UP TO 5 V\nWith no supply for the logic, no program, or a broken line the outputs are off: a trigger that fires "
        "a Pockels cell must not fire at power-up.", cols=56)


def draw(c):
    title(25.4, 30.48, "The transmitter: from the FPGA's pins to the antenna jack", sub="Eight pairs of wires say where in the I/Q plane the wave shall stand; "
          "a wave of 5.8 GHz follows them. No clock and no converter on the way: 2.4 ns from the connector to the jack (simulated).")
    section(22.86, 88.9, 238.76, 256.54, "THE LEVELS", "16 wires -> resistors -> 4 voltages")
    section(264.16, 88.9, 101.6, 256.54, "ONTO THE CARRIER", "")
    section(368.3, 88.9, 254.0, 256.54, "POWER", "attenuator -> driver -> power amplifier")
    section(624.84, 45.72, 281.94, 129.54, "HOW MUCH GOES OUT, AND THE SELF-TEST", "tap -> switch -> detector, or the receiver")
    section(624.84, 177.8, 281.94, 167.64, "TO THE ANTENNA", "5.8 GHz out, 12 V up")
    section(22.86, 347.98, 342.9, 193.04, "THE CARRIER", "25 MHz x 232 = 5.8 GHz")
    section(368.3, 347.98, 254.0, 76.2, "THE TRIGGER OUTPUTS WAIT TO BE ASKED", "")
    # ---- the modulator --------------------------------------------------------------------------------------------
    mod = chip("U740", 279.4, 172.72, pin="IBBP", words="top")
    decouple(mod, ["VPS1", "VPS2"], ["C740", "C741", "C742", "C743", "C744"], side=+1, rise=4 * G, first=3 * G)
    grounds(mod, ["2", "5", "8", "11", "12", "14", "17", "19", "20", "23", "25"])
    drive(mod)
    tx_inhibit(mod)
    # the LO: the transmit synthesizer under the modulator
    loip, loin = xy(mod, "LOIP"), xy(mod, "LOIN")
    x0, y0, x1, y1 = box_of(mod)
    syn = synthesizer("U520", loip[0] - 63.5, y1 + 162.56, dict(
        caps=["C521", "C522", "C523", "C524", "C525", "C526", "C527"], near=["C537", "C538"], ce="R521", rfen="R522", rset="R523",
        nf="C528", bf="C529", reg="C530", c1="C531", r2="R524", c2="C532", r3="R525", c3="C533", cref="C534",
        lp="L521", ln="L522", cp="C535", cn="C536"),
        "MAX2871, a frequency synthesizer, 23.5 MHz to 6 GHz: an oscillator inside, locked to a multiple of 25 MHz.\n"
        "- RFOUTA is an open-collector pair: 27 nH to the rail at each pin, 1.5 pF on to the modulator. RFOUTB is off.\n"
        "- CE and RFOUT_EN pulled up: it is on, and is set over SPI.")
    why(287.02, 398.78, "WHY A SYNTHESIZER OF ITS OWN\nAt rest its 25 MHz come from the board's fixed oscillator, not from the one that the receiver's carrier loop "
        "steers. What we send then does not follow what we hear, and the two directions may use two frequencies at once.", cols=38)
    why(287.02, 436.88, "WHY 25 MHz AT THE PHASE DETECTOR\nThe higher it is, the smaller the multiple, 232 here, and the less of the detector's own noise comes out multiplied. "
        "The loop is made for 80 kHz (58 to 153 by the oscillator's gain, with 50 to 42 degrees to spare): inside it the carrier is as good as the reference, outside as the chip's own oscillator.", cols=38)
    why(287.02, 482.6, "WHY THE TWO LO WIRES ARE EQUAL\nThe modulator makes its quarter turn from both. They are laid equal to 0.03 mm.", cols=38)
    xu, xl = loip[0] - 4 * G, loip[0] - 2 * G
    W(syn["top"], (xu, syn["top"][1]), (xu, loip[1]), loip)
    W(syn["bottom"], (xl, syn["bottom"][1]), (xl, loin[1]), loin)
    tag(syn["top"][0] + 2 * G, syn["top"][1], netof("U740", "LOIP"))
    tag(syn["bottom"][0] + 2 * G, syn["bottom"][1], netof("U740", "LOIN"), up=False)
    port(syn["ref"][0], syn["ref"][1], far_net("C534", netof("U520", "REF_IN")), face="left", shape="input")
    note(279.4, 283.0, "ADL5375-05, a quadrature modulator, 400 MHz to 6 GHz: I times the carrier plus Q times the carrier a quarter turn later. The wave's "
         "amplitude and phase are then the point (I, Q).\n- DSOP high turns the output off, in 100 ns: the mute, from the radio sheet.", cols=42)
    why(268.0, 104.14, "WHY STRAIGHT UP TO 5.8 GHz\nOne mixer and no second frequency: no image to filter away, and a filter would cost time. What leaks of the carrier "
        "is trimmed out at the baseband pins.", cols=48)
    why(279.4, 315.0, "WHY THE -05 VERSION\nIts inputs stand at 0.5 V, which a divider gives from LVDS. The other version wants 1.5 V.", cols=42)

    # ---- the RF chain ----------------------------------------------------------------------------------------------------
    rf = xy(mod, "RFOUT")
    y = rf[1]
    a = ser("C745", rf[0], y, lead=4 * G)
    tag(rf[0] + 2 * G, y, "TX_MOD")
    att = chip("U750", a[0] + 14 * G, y, pin="RF1")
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
    yb = 269.24
    note(374.65, yb, "PE43711, a digital step attenuator: 0 to 31.75 dB in 0.25 dB steps, written over the serial bus.", cols=40)
    why(374.65, yb + 18.0, "WHY THE ATTENUATOR COMES FIRST\nIt sets the power sent. Before the amplifiers a lower setting also keeps them further from their limits. It wakes at "
        "31.75 dB: a card that was just switched on whispers.", cols=40)
    # the driver; its rail from the 5.5 V switcher through a bead
    bead_feed("FB1390", "C1390", xy(att, "RF2")[0] + 10 * G, y - 34 * G)
    c2 = ser("C752", xy(att, "RF2")[0], y, lead=8 * G)
    tag(xy(att, "RF2")[0] + 4 * G, y, "TX_A2")
    n2 = (c2[0] + 6 * G, y)
    W(c2, n2)
    down("L761", c2[0] + 2 * G, y)
    tag(c2[0] + 4 * G, y, "TX_D_IN", up=False)
    u1, o1 = gain_block("U760", n2, 3 * G, "L760", "R760", ["C760", "C761"], ["C762"],
                        "PMA3-83LN+, a gain block, 0.5 to 8 GHz, 50 ohm in and out: 21 dB. Its output pin is also its "
                        "supply pin: 5.5 V comes in through the choke.")
    # the PA
    c3 = ser("C763", o1[0], y, lead=6 * G)
    tag(o1[0] + 3 * G, y, "TX_D_OUT", up=False)
    n3 = (c3[0] + 6 * G, y)
    W(c3, n3)
    down("C774", c3[0] + 2 * G, y)
    tag(c3[0] + 4 * G, y, "TX_P_IN", up=False)
    pa, o2 = gain_block("U770", n3, 3 * G, "L770", "R770", ["C770", "C771", "C772"], [],
                        "PMA3-83MP+, the power amplifier: 19 dB, at 8 V through its choke.\n"
                        "- R771 and R772 set its current at Iadj.\n"
                        "- C774 tunes its input at 5.8 GHz; C775 is a place, not fitted.", skip=("Iadj",))
    why(456.0, yb + 25.0, "WHY SO STRONG AN AMPLIFIER\nIt can give +26 dBm and is set to send +20. An amplifier near its limit squeezes the outer points of the grid towards the middle; "
        "with 4 to 6 dB of room the corners fall short by a few percent at most (computed).", cols=40)
    why(541.02, yb + 32.0, "WHY NO FILTER BEHIND IT\nIt would round the edge and hold it back. Outdoors, under a licence, harmonics are cut by one at the jack.", cols=40)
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
    e = ser("C1300", nt[0], y, lead=8 * G)
    n_ant = (e[0] + 49 * G, y)
    W(e, n_ant)
    tag(e[0] + G, y, "TX_ANT")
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
    mast_feed("U1301", tee, ("C1302", "R1300", "C1305", "R1301", "C1303", "R1302", "C1304", "D1301"), "MAST_TX_EN",
              "TPS259470A, an eFuse: a switch with a current limit. It sends the jack's 12 V up the antenna's cable to an amplifier at the dish.\n"
              "- MAST_TX_EN high closes it; it rests off (100 kohm).\n"
              "- L1301 is not fitted. To use this feed, solder a 1 uH coil there.")
    ov = (640.08, 314.96)                                    # both feeds' lockout: the divider beside this one
    t = up("R1390", ov[0], ov[1], rise=G, text="left")
    down("R1391", ov[0], ov[1], text="left")
    port(ov[0] + 3 * G, ov[1], "OV_MAST", face="right", shape="output", size=1.0)
    W(ov, (ov[0] + 3 * G, ov[1]))
    note(ov[0] + 14 * G, 303.0, "OV_MAST: both antenna feeds lock out when the DC jack is above 17.5 V (402 kohm over 30.1 kohm).", cols=36)
    warn(820.42, 193.04, "+20 dBm AT TX, UP TO 15 V WITH THE FEED ON\nPut an attenuator before an instrument, and a DC block when the feed may be on. Never feed DC in.", cols=48)
    why(820.42, 219.0, "WHY 1.5 pF IN SERIES\nIt keeps the feed's DC from the amplifier, and with the coil beside it tunes out what the pads and the jack do to the line.", cols=48)
    why(820.42, 244.0, "WHY A COIL OF 6.8 nH, THEN ONE OF 1 uH\nThe first is 250 ohm at 5.8 GHz: the line hardly sees the feed. The second blocks lower frequencies. One large coil "
        "alone acts as a small capacitor at 5.8 GHz and lets the wave through.", cols=48)
    why(820.42, 279.0, "WHY A DIODE AT THE FEED (D1301)\nWith the coil fitted, a short plugged on to a live feed would pull the eFuse's output below ground. The diode takes that current.", cols=48)
    pj = jack("J1300", n_ant[0] + 8 * G, y, face="left")
    W(n_ant, pj)
    # the tap, above the line: 1 kohm off the output, a DC block, the switch
    t = up("R775", nt[0], y, rise=3 * G, end=False, text="left")
    ys = y - 34 * G
    W(t, (t[0], ys))
    port(t[0], t[1] - 2 * G, "TX_TAP", face="right", size=0.8)
    k = ser("C776", t[0], ys, lead=8 * G)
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
    W(k2, (k2[0] + G, k2[1]), (k2[0] + G, k2[1] + 2 * G))                    # down, clear of R790
    port(k2[0] + G, k2[1] + 2 * G, "ST_LINE", face="down", shape="output")
    finish(sw)
    note(671.83, 143.0, "SKY13370, a two-way RF switch, 0.5 to 6 GHz. V1 and V2 come from the expander: one high, the other low. At rest both are low, a state the data sheet leaves open; the transmitter is off then.", cols=43)
    why(629.92, 62.0, "WHY A TAP OF 1 kohm\nA coupler is long and costs time. 1 kohm beside a 50 ohm line takes a twentieth of the voltage and disturbs nothing.", cols=48)
    why(722.0, 62.0, "WHY A WAY INTO THE OWN RECEIVER\nWith it the card hears itself and times its whole path, with no antenna and no second card.", cols=46)
    log_detector("U790", k1, "R790", "C790", "C791", "R791", ["C792", "C793"],
                 "AD8317, a logarithmic detector, 55 dB of range: the power sent, read by the telemetry ADC. Its output falls by 22 mV for each dB more.",
                 dx_note=58.0, dy_note=-50.0, cols=34)
    sig(a[0] - 6 * G, y - 11 * G, "The corner of the 5 x 5 grid: -3.5 dBm (a 1.8 V bank)", at=(a[0] + G, y), cols=15)
    sig(c2[0] - 6 * G, y - 9 * G, "-19 dBm", at=(c2[0] + G, y), cols=16)
    sig(c3[0] - 3 * G, y - 9 * G, "+2 dBm", at=(c3[0] + 1.6 * G, y), cols=16)
    sig(e[0] + 4 * G, y + 5 * G, "+20 dBm at the peak", at=(e[0] + 6 * G, y), cols=20)
    note(374.65, 431.8, "THE TIME THROUGH THIS SHEET, simulated\n- copper from the connector to the modulator: 0.93 ns\n- resistors and the modulator's inputs: 0.36 ns\n"
         "- RF, modulator to jack: 1.10 ns", cols=60)
    finish(mod)
