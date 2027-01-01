#!/usr/bin/env python3
"""Housekeeping: the I2C bus from the carrier through a hot-swap buffer to three expanders (the card's slow control and status
lines), the LEDs that hang on two of them, the 16-channel telemetry ADC, and the fan's switched 12 V."""
from sch import *      # noqa: F401,F403
import sch

PAPER = (690.0, 484.0)
TITLE = "expanders, telemetry, LEDs, fan"
G = 2.54
# the telemetry channels: (series resistor, the lower half of its divider or None, capacitor, what it reads)
TEL = [("R1220", "R1221", "C1220", "the VCXO's control voltage, halved"),
       ("R1222", None, "C1221", "the receiver's level (AD8317)"),
       ("R1224", None, "C1222", "the transmitter's level (AD8317)"),
       ("R1226", "R1227", "C1223", "the 12 V bus, / 6.1"),
       ("R1228", "R1229", "C1224", "5 V of the DACs and amplifiers, / 3"),
       ("R1230", "R1231", "C1225", "3.3 V of the comparators, / 2"),
       ("R1232", "R1233", "C1226", "5 V of the receiver, / 3"),
       ("R1234", "R1235", "C1227", "5 V of the transmitter, / 3"),
       ("R1236", "R1237", "C1228", "8 V of the power amplifier, / 4"),
       ("R1238", None, "C1229", "current from the carrier's 12 V"),
       ("R1240", None, "C1230", "current from the DC jack"),
       ("R1242", None, "C1231", "current up the transmit antenna's cable"),
       ("R1244", None, "C1232", "current up the receive antenna's cable"),
       ("R1246", "TH1233", "C1233", "how warm: the power amplifier"),
       ("R1248", "TH1234", "C1234", "how warm: the demodulator"),
       ("R1250", "TH1235", "C1235", "how warm: the oscillators")]


def out(p, net, dx=4 * G, shape="output"):
    """A pin's line to another sheet, to the right."""
    W(p, (p[0] + dx, p[1]))
    port(p[0] + dx, p[1], net, face="right", shape=shape, size=1.0)


def hang_name(x, y, net, shape):
    """A line of this sheet that another sheet also drives or reads: its port on a short leader over the wire."""
    W((x, y), (x, y - 1.27))
    J(x, y)
    port(x, y - 1.27, net, face="right", shape=shape, size=0.9)


def vtag(x, y, net, right=True, size=0.8):
    e = (x + (1.27 if right else -1.27), y)
    W((x, y), e)
    J(x, y)
    port(e[0], e[1], net, face="right" if right else "left", size=size)


# ---- 1: onto the carrier's bus ------------------------------------------------------------------------------------------------------
def i2c(x0, y0, xs, xd):
    """The hot-swap buffer; returns the ends of its two output pins, the height at which SDA's pull-up stands on the line down, and the
    buffer itself (to be finished when its wires are drawn). xs, xd: where the bus turns down to the section below."""
    section(x0, y0, 182.88, 111.76, "ONTO THE CARRIER'S I2C BUS", "carrier -> hot-swap buffer -> our expanders")
    b = chip("U1205", x0 + 50.8, y0 + 50.8)
    for pin in ("SCLIN", "SDAIN"):
        q = xy(b, pin)
        W(q, (q[0] - 5 * G, q[1]))
        port(q[0] - 5 * G, q[1], netof("U1205", pin), face="left", shape="input" if pin == "SCLIN" else "bidirectional", size=1.0)
    q = xy(b, "EN")
    n = (q[0] - 4 * G, q[1])
    W(q, n)
    down("R1207", n[0], n[1])
    e = ser("R1206", n[0], n[1], dx=-1, lead=G, text="below")
    W(e, (e[0], e[1] - G))
    flag("3V3_D", e[0], e[1] - G)
    tag(n[0] + G, n[1], "I2C_EN", size=0.8)
    q = xy(b, "READY")
    n = (q[0] + 4 * G, q[1])
    W(q, n)
    e = ser("R1208", n[0], n[1], lead=0.0, text="below")
    W(e, (e[0], e[1] - G))
    flag("3P3VAUX", e[0], e[1] - G)
    tag(q[0] + G, q[1], "I2C_READY", up=False, size=0.8)
    decouple(b, ["VCC"], ["C1206"], side=+1, first=5 * G)
    so, do = xy(b, "SCLOUT"), xy(b, "SDAOUT")
    up("R1209", so[0] + 6 * G, so[1])
    yp = q[1] + 6 * G
    e = ser("R1210", xd, yp, dx=-1, lead=0.0, text="below")
    W(e, (e[0], e[1] - G))
    flag("3V3_D", e[0], e[1] - G)
    note(x0 + 5.08, y0 + 82.0, "TCA4307, a buffer that may be plugged into a bus that is alive. It runs from the carrier's 3.3 V AUX, which is up before "
         "anything of ours.", cols=40)
    why(xs + 7.62, y0 + 54.61, "WHY NOT STRAIGHT ONTO THE BUS\nOur expanders get their supply later than the bus, and chips without a supply may load it. This one's pins "
        "let go. It joins the two sides only when our 3.3 V is up: that is what EN waits for.", cols=42)
    note(xs + 7.62, y0 + 88.9, "The EEPROM that says who we are stays on the carrier's side: it can be read before our supplies are on.", cols=42)
    return so, do, yp, b


# ---- 2: the sixteen lines of the third expander ----------------------------------------------------------------------------------------
def expander16(x0, y0, so, do):
    section(x0, y0, 180.34, 111.76, "SELECTS AND INPUTS", "the third expander, at 0x22")
    u = chip("U1202", x0 + 43.18, so[1], pin="SCL")
    decouple(u, ["VCC"], ["C1204", "C1205"], side=+1, first=5 * G)
    grounds(u, ["9", "25"])
    s, d = xy(u, "SCL"), xy(u, "SDA")
    W(so, s)
    W(do, (d[0] - 6 * G, do[1]), (d[0] - 6 * G, d[1]), d)
    tag(so[0] + 9 * G, so[1], "HK_SCL", size=0.8)
    tag(do[0] + 5 * G, do[1], "HK_SDA", size=0.8, up=False)
    finish(u, stub=2 * G, size=1.0)
    xn = x0 + 99.06
    note(xn, y0 + 17.78, "TCA9555, 16 lines over I2C.\n- CS_A0 to CS_A2: which chip the next strobe on the serial bus will select.\n"
         "- TERM_...: 50 ohm at an input, on or off. LINK_...: two inputs tied together.", cols=42)
    why(xn, y0 + 54.61, "WHY THE INPUTS START WITH 50 ohm\nAt power-up every line is an input and is pulled up inside, 0.1 mA at most. That is enough to turn the terminations' transistors on. The links "
        "must stay open: 4.7 kohm keep them at 0.47 V; the transistor needs 0.65.", cols=42)


# ---- 3: the two small expanders and the LEDs --------------------------------------------------------------------------------------------
def expanders_and_leds(x0, y0, xs, xd, so, do, yp):
    section(x0, y0, 365.76, 215.9, "SWITCHES, REPORTS, LEDS")
    sch._head(x0 + 5.08, y0 + 15.24, "set by software, read back, or lit", 2.5, italic=True)
    xc = xs + 12 * G + 15.24
    yc = [y0 + 60.96, y0 + 60.96 + 36 * G]
    us = []
    for ref, y, caps in (("U1200", yc[0], ["C1200", "C1201"]), ("U1201", yc[1], ["C1202", "C1203"])):
        u = chip(ref, xc, y)
        decouple(u, ["VCCP", "VCCI"], caps, side=+1, first=4 * G)
        grounds(u, ["6", "17"])
        us.append(u)
    a, b = us
    # the bus down from the buffer
    for pin, x, p in (("SCL", xs, so), ("SDA", xd, do)):
        qa, qb = xy(a, pin), xy(b, pin)
        W((x, p[1]), (x, yp), (x, qb[1]), qb)                       # SDA's pull-up stands at yp
        W((x, qa[1]), qa)
        J(x, qa[1])
        J(x, p[1])
    # their reset: one line, pulled up; nothing drives it
    ra, rb = xy(a, "RESET"), xy(b, "RESET")
    xr = ra[0] - 4 * G
    ym = ra[1] + 13 * G
    W(ra, (xr, ra[1]), (xr, rb[1]), rb)
    J(xr, ym)
    e = ser("R1200", xr, ym, lead=G, text="below")
    W(e, (e[0], e[1] - G))
    flag("3V3_D", e[0], e[1] - G)
    vtag(xr, ym + 4 * G, "EXP_RST_N")
    # the first: what software sets
    for pin in ("P0", "P1", "P2", "P3", "P5", "P6"):
        out(xy(a, pin), netof("U1200", pin))
    # the status LED hangs on a line of its own
    q = xy(a, "P7")
    k, an = H("D1214", q[0] + 14 * G, q[1], flip=True)
    W(q, k)
    tag(q[0] + 2 * G, q[1], "LED_STAT_K", size=0.8)
    e = ser("R1214", an[0], an[1], lead=5 * G)
    tag(an[0] + G, an[1], netof("D1214", "2"), size=0.8)
    W(e, (e[0] + G, e[1]), (e[0] + G, e[1] - G))
    flag("3V3_D", e[0] + G, e[1] - G)
    status = (an[0] + 4 * G, an[1])
    # the second: two enables, the fault line, and the five lines that also light an LED
    for pin in ("P0", "P1"):
        out(xy(b, pin), netof("U1201", pin))
    q = xy(b, "P2")
    n = (q[0] + 13 * G, q[1])
    W(q, n)
    up("R1204", n[0], n[1])
    W(n, (n[0] + 2 * G, n[1]))
    port(n[0] + 2 * G, n[1], "FLT_N", face="right", shape="input", size=1.0)
    p = {k: xy(b, "P%d" % k) for k in range(3, 8)}
    xl = p[3][0] + 24 * G                                       # the LEDs' resistors begin here
    y1 = p[5][1]
    rows = [("R1212", "D1212", p[3][1], 3, None), ("R1213", "D1213", p[4][1], 4, None), ("R1215", "D1215", y1, 5, "R1201"),
            ("R1216", "D1216", y1 + 6 * G, 6, "R1202"), ("R1217", "D1217", y1 + 12 * G, 7, "R1203"), ("R1211", "D1211", y1 + 18 * G, None, None)]
    ks = []
    for r, d, y, pin, pd in rows:
        ra, rb = H(r, xl + 3.81, y)
        aa, kk = H(d, rb[0] + 5 * G + 3.81, y)
        W(rb, aa)
        tag(rb[0] + G, y, netof(d, "2"), size=0.8)
        ks.append(kk)
        if pin is None:
            W(ra, (ra[0] - G, y), (ra[0] - G, y - G))
            flag("3V3_D", ra[0] - G, y - G)
            continue
        q = p[pin]
        if abs(q[1] - y) < 0.01:
            W(q, ra)
        else:
            xb = q[0] + (8 if pin == 6 else 5) * G
            W(q, (xb, q[1]), (xb, y), ra)
        net = netof("U1201", "P%d" % pin)
        if pd:
            down(pd, q[0] + 13 * G, y)
            tag(q[0] + 16 * G, y, net, size=0.8)
        else:
            hang_name(q[0] + 13 * G, y, net, "input")
    xk = ks[0][0] + 3 * G
    for k in ks:
        W(k, (xk, k[1]))
    for u_, v_ in zip(ks, ks[1:]):
        W((xk, u_[1]), (xk, v_[1]))
    yk = ks[3][1]
    inv = chip("U1210", xk + 8 * G, yk, pin="Y", mirror="y")
    W((xk, yk), xy(inv, "Y"))
    J(xk, yk)
    tag(xk + 2 * G, yk, "LED_K", size=0.8)
    decouple(inv, ["VCC"], ["C1210"], side=+1)
    q = xy(inv, "A")
    n = (q[0] + 4 * G, q[1])
    W(q, n)
    up("R1205", n[0], n[1])
    z = xy(a, "P4")
    xe = n[0] + 5 * G
    W(z, (xe, z[1]), (xe, n[1]), n)
    tag(z[0] + 4 * G, z[1], "LED_EN", size=0.8)
    for u in (a, b, inv):
        finish(u)

    xn, yn = x0 + 5.08, y0 + 19.05
    note(xn, yn + 2.54, "TWO TCA6408A, eight lines each: 0x20 sets switches, 0x21 the two antenna feeds, and reads what the card reports.", cols=42)
    why(xn, yn + 45.72, "WHY OVER I2C\nThe pins of the FMC connector are all taken by faster things. What changes once in a while, or only tells how things are, can wait its turn on two shared wires.", cols=42)
    why(xn, yn + 91.44, "WHY ONE LINE FOR THREE FAULTS\nThe fuses of the two antenna feeds and of the fan can only pull FLT_N down (open drain), so they may share it: low says that one has tripped. "
        "The ADC reads the feeds' currents; if both are in order, it was the fan.", cols=42)
    why(xn, yn + 132.08, "WHY A BAR OF THREE LEDS\nOne can turn an antenna and watch the signal grow with no computer at hand. The FPGA is to set the bar from the level it reads.", cols=42)
    why(z[0] + 18 * G, y0 + 24.13, "WHY EVERY LINE HAS A RESISTOR SOMEWHERE\nUntil software speaks all lines of these two chips are inputs, and a line that nobody drives floats. So each that sets something has its own resistor, at the "
        "part it leads to: the power amplifier off, the antenna feeds off, each switch at rest.", cols=54)
    note(status[0] + 27.94, status[1] - 16.51, "THE STATUS LED, FOR THE CARRIER LOOP (planned)\n- steady: it holds; dark: no carrier\n- slow blink: it searches; fast: interference", cols=46)
    why(status[0] + 27.94, status[1] + 10.16, "WHY LESS CURRENT FOR THE TWO LOCK LEDS\nThe synthesizer's own pin lights them, and must still read as a high at the expander: 3.3 kohm and 0.4 mA. "
        "The others get 1.3 mA.", cols=46)
    note(xk + 12.7, yk + 20.32, "SN74LVC1G06, an inverter with an open drain. LED_EN high, as at power-up, lets the LEDs light; software may darken "
         "them. LINK has a pin of its own.", cols=52)
    names = ("receive synthesizer in lock", "transmit synthesizer in lock", "signal, 1 of 3", "signal, 2 of 3", "signal, 3 of 3", "power")
    for k, words in zip(ks, names):                             # beside the common line; under the wire where it leaves to the right
        text(xk + 1.5, k[1] + (3.6 if k[1] == yk else -1.0), words, size=1.6, italic=True)


# ---- 4: the telemetry ---------------------------------------------------------------------------------------------------------------------
def telemetry(x0, y0):
    section(x0, y0, 274.32, 330.2, "HOW THE CARD FEELS", "16 voltages -> one at a time -> 12 bits")
    u = chip("U1220", x0 + 134.62, y0 + 60.96, pin="Ch0")
    at = {}
    for k, (rs, rsh, cf, what) in enumerate(TEL):
        q = xy(u, "Ch%d" % k)
        n = (q[0] - 11 * G, q[1])
        W(n, q)
        net = netof("U1220", "Ch%d" % k)
        src = far_net(rs, net)
        a, b = H(rs, n[0] - 2 * G - 3.81, q[1], text="above")
        W(b, n)
        if src == "TEL_REF" or not is_supply(src):
            W(a, (a[0] - 2 * G, a[1]))
            port(a[0] - 2 * G, a[1], src, face="left", shape="input", size=1.0)
        else:
            W(a, (a[0] - 2 * G, a[1]), (a[0] - 2 * G, a[1] - G))
            flag(src, a[0] - 2 * G, a[1] - G)
        down(cf, n[0] + 5 * G, q[1], drop=0.0)
        if rsh:
            down(rsh, n[0], q[1], drop=0.0, text="left")
        tag(n[0] + 7 * G, q[1], net, size=0.8)
        text(x0 + 5.08, q[1] + 0.9, what, size=1.8)
        at[k] = (n[0] + 9.5 * G, q[1])
    mx, ai = xy(u, "MXO"), xy(u, "AINP")
    xm = mx[0] + 3 * G
    W(mx, (xm, mx[1]), (xm, ai[1]), ai)
    W((xm, ai[1]), (xm + 4 * G, ai[1]))
    down("C1243", xm + 4 * G, ai[1], drop=0.0)
    J(xm, ai[1])
    tag(xm, mx[1], "TEL_MUX", size=0.8)
    rp = xy(u, "REFP")
    n = (rp[0] + 10 * G, rp[1])
    W(rp, (rp[0] + 5 * G, rp[1]), n)
    down("C1245", rp[0] + 5 * G, rp[1], drop=0.0)
    down("C1242", n[0], n[1], drop=0.0)
    e = ser("R1260", n[0], n[1], lead=G, text="above")
    W(e, (e[0] + G, e[1]), (e[0] + G, e[1] - G))
    flag("2V5", e[0] + G, e[1] - G)
    tag(rp[0] + G, rp[1], "TEL_REF", size=0.8)
    for pin in ("CS", "SCLK", "SDI", "SDO"):
        out(xy(u, pin), netof("U1220", pin), shape="output" if pin == "SDO" else "input")
    out(xy(u, "GPIO0"), "FAN_EN")
    decouple(u, ["21", "32"], ["C1240", "C1244"], side=-1, first=8 * G)
    decouple(u, ["28"], ["C1241"], side=+1)
    grounds(u, ["1", "22", "27", "33"])
    finish(u)
    xn, yn = xy(u, "GPIO0")[0] + 7.62, xy(u, "GPIO0")[1] + 12.7
    note(xn, yn, "ADS7953: a switch with 16 positions and one 12-bit converter behind it. Full scale is its reference, 2.475 V: 0.6 mV a step. That is 2V5, so it reads only while the carrier gives VADJ.\n"
         "- MXO, the switch's output, goes back in at AINP, with 470 pF.", cols=48)
    why(xn, yn + 38.1, "WHY A CAPACITOR AT EACH CHANNEL\nThe converter takes a small gulp of charge with every sample. 10 nF hand it over at once, and the resistors fill them up again until the next. They also keep the radio out.", cols=48)
    why(xn, yn + 78.74, "WHY THE THERMISTORS HANG ON THE REFERENCE\n10 kohm from the reference over a thermistor to ground: the reading is a ratio, and the reference's own error drops out.", cols=48)
    why(xn, yn + 111.76, "WHY THESE SIXTEEN\nFirst what a running link needs: the two levels, the VCXO's control (is it near its end?), three temperatures, four currents, the 12 V. Then five supplies for the first switch-on.", cols=48)
    note(xn, yn + 149.86, "NOT READ, USE A METER\nThe switchers' 5.5 and 3.8 V, the synthesizers' 3.3 V, the ADC's 1.8 V, +2.5 and -2.5 V.", cols=48)
    yb = y0 + 293.37
    note(x0 + 5.08, yb, "IN NUMBERS\n12 V on the bus reads 1.97 V; 8 V reads 2.0 V; 25 C reads 1.24 V, and less when it is warmer.", cols=60)
    return u


# ---- 5: the fan ---------------------------------------------------------------------------------------------------------------------------------
def fan(x0, y0):
    """The fan's 12 V: the electronic fuse from the 12 V bus, the output's 1 uF and Schottky, the header with the tachometer's
    pull-up; the enable from the telemetry ADC's GPIO0, pulled up; the programming parts under the fuse."""
    section(x0, y0, 533.4, 86.36, "A FAN, IF YOU WANT ONE", "12 V bus -> electronic fuse -> 4-pin header")
    e = chip("U1400", x0 + 88.9, y0 + 38.1)
    o = xy(e, "OUT")
    j = chip("J1400", o[0] + 25 * G, o[1], pin="12V")
    W(o, xy(j, "12V"))
    down("C1403", o[0] + 9 * G, o[1])
    down("D1400", o[0] + 14 * G, o[1])
    tag(o[0] + 3 * G, o[1], "FAN_12V", size=0.8)
    q = xy(j, "TACH")
    n = (q[0] - 5 * G, q[1] + 7 * G)
    W(q, (n[0], q[1]), n)
    vtag(n[0], n[1] - 3 * G, "FAN_TACH")
    r = ser("R1402", n[0], n[1], dx=-1, lead=0.0, text="below")
    W(r, (r[0], r[1] - G))
    flag("3V3_D", r[0], r[1] - G)
    grounds(j, ["1"])
    ei = xy(e, "IN")
    xi = ei[0] - 14 * G
    W(ei, (xi, ei[1]), (xi, ei[1] - G))
    flag("12V_BUS", xi, ei[1] - G)
    down("C1402", ei[0] - 9 * G, ei[1], text="left")
    q = xy(e, "EN/UVLO")
    m = (q[0] - 5 * G, q[1] + 10 * G)
    t = (m[0] - 5 * G, m[1])
    W(q, (m[0], q[1]), m, t)
    up("R1400", t[0], t[1], text="left")
    W(t, (t[0] - 2 * G, t[1]))
    port(t[0] - 2 * G, t[1], "FAN_EN", face="left", shape="input", size=1.0)
    J(*t)
    out(xy(e, "FLT"), "FLT_N", 3 * G)
    for pin, part in (("DVDT", "C1400"), ("ILM", "R1401"), ("ITIMER", "C1401")):
        q = xy(e, pin)
        down(part, q[0], q[1], drop=2 * G)
        port(q[0], q[1] + 1.27, netof("U1400", pin), face="right", size=0.8)
    finish(e)
    finish(j)
    x1, x2, x3 = x0 + 204.47, x0 + 311.15, x0 + 424.18
    note(x1, y0 + 19.05, "TPS259470A, an electronic fuse. 6.49 kohm sets its limit: 0.5 A. A 60 to 80 mm fan draws 0.05 to 0.15 A, twice that when it starts.\n"
         "- C1400: how fast the output rises. C1401: how long more may flow before the limit takes hold.", cols=56)
    note(x1, y0 + 53.34, "J1400, a plain row of four pins: 1 ground, 2 +12 V, 3 speed pulses (for a probe; nothing reads them), 4 speed control, open: full speed. A plug of three pins fits 1 to 3.", cols=56)
    why(x2, y0 + 19.05, "WHY IT RUNS WHEN NOBODY HAS ASKED\nFAN_EN is a pin of the telemetry ADC, an input until software makes it an output, and 100 kohm pull it up. So a card whose FPGA is empty or has hung "
        "is still cooled.", cols=56)
    why(x2, y0 + 53.34, "WHY A DIODE AT THE OUTPUT\nA fan and its cable are a coil. When the fuse opens, the current wants to go on and would pull the output below ground; the diode lets it flow.", cols=56)
    why(x3, y0 + 19.05, "WHY A FAN AT ALL\nWith everything on, the card turns some 15 W into heat (computed). It wants air at 2 m/s across it, not along it.", cols=52)
    warn(x3, y0 + 45.72, "12 V, NOT MORE\nWith a supply in the DC jack the fan gets that supply's voltage; most 12 V fans take 13.8 V.", cols=52)


def draw(c):
    title(25.4, 27.94, "Housekeeping: what is slow, what is lit, what is warm",
          sub="None of this is in the signal's way. The card works as a radio with the I2C bus asleep, once it has been set up.")
    xl, yt = 22.86, 45.72
    xd, xs = xl + 93.98, xl + 99.06                             # the bus, on its way down to the second row
    so, do, yp, b = i2c(xl, yt, xs, xd)
    expander16(xl + 185.42, yt, so, do)
    expanders_and_leds(xl, yt + 114.3, xs, xd, so, do, yp)
    finish(b)
    telemetry(xl + 368.3, yt)
    fan(xl, yt + 332.74)
