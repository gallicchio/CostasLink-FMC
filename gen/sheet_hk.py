#!/usr/bin/env python3
"""Housekeeping: the I2C bus from the carrier through a hot-swap buffer to two expanders (the module's slow control
and status lines), the LEDs, the 16-channel telemetry ADC, and the fan's switched 12 V."""
from sch import *      # noqa: F401,F403
import sch

PAPER = "A2"
TITLE = "expanders, telemetry, LEDs, fan"
G = 2.54
# the telemetry channels: (series resistor, its input, shunt resistor or None, capacitor, what it reads)
TEL = [("R1220", "R1221", "C1220", "the VCXO's control voltage, halved"),
       ("R1222", None, "C1221", "the receive detector (AD8317)"),
       ("R1224", None, "C1222", "the transmit detector (AD8317)"),
       ("R1226", "R1227", "C1223", "the 12 V bus, /6.1"),
       ("R1228", "R1229", "C1224", "5V0_A, the DACs and amplifiers, /3"),
       ("R1230", "R1231", "C1225", "3V3_CMP, which follows VADJ, /2"),
       ("R1232", "R1233", "C1226", "5V0_RX, /3"),
       ("R1234", "R1235", "C1227", "5V0_TX, /3"),
       ("R1236", "R1237", "C1228", "the PA's 8 V, /4"),
       ("R1238", None, "C1229", "the 12 V eFuse's current monitor"),
       ("R1240", None, "C1230", "the jack eFuse's current monitor"),
       ("R1242", None, "C1231", "the transmit mast feed's current"),
       ("R1244", None, "C1232", "the receive mast feed's current"),
       ("R1246", "TH1233", "C1233", "an NTC: the PA's temperature"),
       ("R1248", "TH1234", "C1234", "an NTC: the demodulator's"),
       ("R1250", "TH1235", "C1235", "an NTC: the oscillators'")]


def i2c(x, y):
    b = chip("U1205", x, y, pin="SCLIN")
    for pin in ("SCLIN", "SDAIN"):
        q = xy(b, pin)
        W(q, (q[0] - 6 * G, q[1]))
        port(q[0] - 6 * G, q[1], netof("U1205", pin), face="left")
    q = xy(b, "EN")
    n = (q[0] - 4 * G, q[1])
    W(q, n)
    down("R1207", n[0], n[1], drop=0.0, text="left")
    e = ser("R1206", n[0], n[1], dx=-1, lead=G, text="above")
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
    decouple(b, ["VCC"], ["C1206"], side=+1)
    about(b, "TCA4307, a hot-swap I2C buffer, powered from the carrier's 3.3 V AUX (up before anything on the "
             "module).\n"
             "- It joins the carrier's bus (FMC_SCL/SDA, which the identity EEPROM is on) to the module's (the two "
             "expanders) only while EN is high: EN is the module's 3.3 V logic rail through 1k/100k. Unpowered, "
             "its pins are high impedance, so a module that is off does not hold the carrier's bus.", cols=52,
          dx=-30.0)
    return b


def expander(ref, x, y, caps, pulls, text):
    """One TCA6408A with its SDA pin at (x, y): its bus pins wired by the caller; RESET, ADDR; each line out to the
    right, with the pull-up or pull-down `pulls` gives it (line name -> resistor) lying on the line."""
    u = chip(ref, x, y, pin="SDA")
    decouple(u, ["VCCP", "VCCI"], caps, side=+1)
    grounds(u, ["6", "17"])
    for k in range(8):
        pin = "P%d" % k
        q = xy(u, pin)
        net = netof(ref, pin)
        r = pulls.get(net)
        if r is None:
            W(q, (q[0] + 4 * G, q[1]))
            port(q[0] + 4 * G, q[1], net, face="right", size=1.0)
            continue
        n = (q[0] + 3 * G, q[1])
        W(q, n)
        e = ser(r, n[0], n[1], lead=0.0, text="above")
        other = far_net(r, net)
        if other == "GND":
            gnd(e[0], e[1], rot=90)
        else:
            flag(other, e[0], e[1], rot=90)
        if net.startswith("EXP_P"):
            tag(q[0] + G, q[1], net, up=False, size=0.8)
        else:
            port(n[0], n[1], net, face="up", size=0.7)
    about(u, text, cols=46, dy=2 * G)
    return u


def expander16(ref, x, y):
    """The TCA9555 (D+2): the address straps (A1 high: 0x22), the interrupt unused, each line out to the right."""
    u = chip(ref, x, y, pin="SDA")
    decouple(u, ["VCC"], ["C1204", "C1205"], side=+1)
    grounds(u, ["9", "25"])
    for pin in ("A0", "A2"):
        q = xy(u, pin)
        W(q, (q[0] - 2 * G, q[1]))
        gnd(q[0] - 2 * G, q[1], rot=270)
    q = xy(u, "A1")
    W(q, (q[0] - 5 * G, q[1]))
    flag("3V3_D", q[0] - 5 * G, q[1], rot=90)
    for pin in ["P0%d" % k for k in range(8)] + ["P1%d" % k for k in range(8)]:
        q = xy(u, pin)
        net = netof(ref, pin)
        if net is None:
            continue
        W(q, (q[0] + 4 * G, q[1]))
        port(q[0] + 4 * G, q[1], net, face="right", size=1.0)
    for pin, net in (("SCL", "HK_SCL"), ("SDA", "HK_SDA")):
        q = xy(u, pin)
        W(q, (q[0] - 4 * G, q[1]))
        tag(q[0] - 4 * G, q[1], net, up=(pin == "SCL"), size=0.8)
    finish(u)
    about(u, "TCA9555 at 0x22 (D+2): the select address, the inputs' terminations and links.\n"
             "- P00 to P02: the SPI select address (CS_A0 to CS_A2), set before each strobe from the FPGA.\n"
             "- P03: REF IN's termination. P04 to P06, P10 to P12: IN0 to IN2's, IN4 to IN6's.\n"
             "- P13, P14: the two links (IN0-IN1, IN4-IN5). P07 and P15 were IN3's.\n"
             "- At power-up every line is an input, pulled up inside (100 uA): the terminations come on (50 ohm), "
             "and the links stay off (4.7 k to ground holds them at 0.47 V, below the FETs' 0.65 V).", cols=46,
          dy=2 * G)
    return u


def leds(x, y):
    """Seven LEDs: the status line of the expander's own; then power, the two synthesizers' lock and the three steps
    of the signal bar (rev B, Prompt 56: rev A's U1), whose cathodes share a line the inverter switches off."""
    cols = [("R1214", "D1214", "3V3_D", "status"),
            ("R1211", "D1211", "3V3_D", "power"), ("R1212", "D1212", "LD_RX", "receive LO locked"),
            ("R1213", "D1213", "LD_TX", "transmit LO locked"), ("R1215", "D1215", "SIG_BAR1", "signal, 1 of 3"),
            ("R1216", "D1216", "SIG_BAR2", "signal, 2 of 3"), ("R1217", "D1217", "SIG_BAR3", "signal, 3 of 3")]
    ys = []
    for k, (r, d, src, what) in enumerate(cols):
        xc = x + k * 8 * G
        t, b = V(r, xc, y, text="right")
        if is_supply(src):
            W(t, (t[0], t[1] - G))
            flag(src, t[0], t[1] - G)
        else:
            W(t, (t[0], t[1] - 2 * G))
            port(t[0], t[1] - 2 * G, src, face="up", shape="input", size=1.0)
        a, kk = V(d, xc, b[1] + 2 * G + 3.81, text="right", flip=True)
        W(b, a)
        port(xc, b[1] + G, netof(d, "2"), face="right", size=0.7)
        ys.append(kk)
    W(ys[0], (ys[0][0], ys[0][1] + 2 * G))
    port(ys[0][0], ys[0][1] + 2 * G, "LED_STAT_K", face="down", size=1.0)
    on_k = ys[1:]
    yk = on_k[0][1] + 3 * G
    for kk in on_k:
        W(kk, (kk[0], yk))
    W((on_k[0][0], yk), (on_k[-1][0], yk))
    inv = chip("U1210", on_k[-1][0] + 14 * G, yk, pin="Y", mirror="y")
    W(xy(inv, "Y"), (on_k[-1][0], yk))
    tag(on_k[1][0] + G, yk, "LED_K", up=False, size=0.8)
    q = xy(inv, "A")
    n = (q[0] + 3 * G, q[1])
    W(q, n)
    e = ser("R1205", n[0], n[1], lead=0.0, text="below")
    W(e, (e[0], e[1] - G))
    flag("3V3_D", e[0], e[1] - G)
    port(n[0], n[1], "LED_EN", face="up", shape="input", size=0.8)
    decouple(inv, ["VCC"], ["C1210"], side=+1)
    finish(inv)
    about(inv, "The LEDs, yellow-green (AlGaInP, 2.0 V: rev A's row 7), about 1.3 mA each (the two lock LEDs 0.4 mA).\n"
               "- Status (the expander's own line): the carrier loop's state, from the FPGA: on locked, slow "
               "blink searching, fast blink interference, off no carrier.\n"
               "- The signal bar, three steps from the expander's spare lines: the received level the FPGA "
               "reads (log detector and attenuator), for pointing.\n"
               "- Power, the two synthesizers' lock detect and the bar share a cathode line this open-drain "
               "inverter pulls low while LED_EN is high: on at power-up, off from software.", cols=50,
          dy=2 * G, dx=-40.0)


def telemetry(x, y):
    u = chip("U1220", x, y, pin="Ch0")
    for k, (rs, rsh, cf, what) in enumerate(TEL):
        q = xy(u, "Ch%d" % k)
        n = (q[0] - 10 * G, q[1])
        W(n, q)
        net = netof("U1220", "Ch%d" % k)
        src = far_net(rs, net)
        a, b = H(rs, n[0] - 2 * G - 3.81, q[1], text="above")
        W(b, n)
        if src == "TEL_REF" or not is_supply(src):
            W(a, (a[0] - 2 * G, a[1]))
            port(a[0] - 2 * G, a[1], src, face="left", shape="input", size=1.0)
        else:
            W(a, (a[0] - G, a[1]), (a[0] - G, a[1] - G))
            flag(src, a[0] - G, a[1] - G)
        down(cf, n[0] + 4 * G, q[1], drop=0.0)
        if rsh:
            down(rsh, n[0], q[1], drop=0.0, text="left")
        tag(n[0] + 6 * G, q[1], net, size=0.7)
    mx, ai = xy(u, "MXO"), xy(u, "AINP")
    xm = mx[0] + 3 * G
    W(mx, (xm, mx[1]), (xm, ai[1]), ai)
    W((xm, ai[1]), (xm + 4 * G, ai[1]))
    down("C1243", xm + 4 * G, ai[1], drop=0.0)
    tag(xm, mx[1], "TEL_MUX", size=0.8)
    rp = xy(u, "REFP")
    n = (rp[0] + 4 * G, rp[1])
    W(rp, n)
    down("C1242", n[0], n[1], drop=0.0)
    e = ser("R1260", n[0], n[1], lead=G, text="above")
    W(e, (e[0], e[1] - G))
    flag("2V5", e[0], e[1] - G)
    port(rp[0] + G, rp[1], "TEL_REF", face="up", size=0.7)
    for pin in ("CS", "SCLK", "SDI", "SDO"):
        q = xy(u, pin)
        W(q, (q[0] + 4 * G, q[1]))
        port(q[0] + 4 * G, q[1], netof("U1220", pin), face="right", shape="output" if pin == "SDO" else "input",
             size=1.0)
    q = xy(u, "GPIO0")
    W(q, (q[0] + 4 * G, q[1]))
    port(q[0] + 4 * G, q[1], "FAN_EN", face="right", shape="output", size=1.0)
    decouple(u, ["21", "32"], ["C1240"], side=-1, rise=5 * G)
    decouple(u, ["28"], ["C1241"], side=+1)
    grounds(u, ["1", "22", "27", "33"])
    finish(u)
    about(u, "ADS7953, a 16-channel 12-bit ADC: what the module reports about itself.\n"
             "- 0 to 2.5 V (its reference is the 2.5 V rail through 10 ohm and 10 uF); the rails come in divided, "
             "each channel through its resistor and 10 nF.\n"
             "- In operation: the two detectors, the VCXO's control, three temperatures (10k over a 10k NTC), "
             "the currents from the FMC and the jack, the two mast feeds' currents, the 12 V bus.\n"
             "- At bring-up: the PA's 8 V, 5V0_RX, 5V0_TX, 5V0_A, 3V3_CMP.\n"
             "- Not read: the switcher buses, the synthesizers' 3.3 V, 1V8_ADC, +/-2.5 V (probe them).\n"
             "- The multiplexer's output feeds its own input through 470 pF.\n"
             "- GPIO0 is the fan's enable (FAN_EN): an input after power-up or a reset, so the fan runs until "
             "software makes it an output and drives it low.", cols=44, dx=56.0, dy=-46 * G)    # beside the chip


def fan(tee):
    """The fan's 12 V (Prompt 63): the eFuse U1400 from the 12 V bus to the point `tee`, the output's 1 uF and
    Schottky hanging there, the header to the right with the tachometer's pull-up; the enable from the telemetry
    ADC's GPIO0, pulled up; the programming parts under the eFuse, as the mast feeds have them."""
    e = chip("U1400", tee[0] - 14 * G, tee[1], pin="OUT")
    W(xy(e, "OUT"), tee)
    down("C1403", tee[0] - 4 * G, tee[1])
    down("D1400", tee[0], tee[1])
    tag(tee[0] - 8 * G, tee[1], "FAN_12V")
    j = chip("J1400", tee[0] + 10 * G, tee[1], pin="12V")
    W(tee, xy(j, "12V"))
    q = xy(j, "TACH")
    n = (q[0] - 3 * G, q[1])
    W(q, n)
    r = ser("R1402", n[0], n[1], dx=-1, lead=0.0, text="below")
    W(r, (r[0], r[1] - G))
    flag("3V3_D", r[0], r[1] - G)
    tag(q[0] - G, q[1], "FAN_TACH", up=False, size=0.8)
    grounds(j, ["1"])
    ei = xy(e, "IN")
    xi = ei[0] - 6 * G
    W(ei, (xi, ei[1]), (xi, ei[1] - 2 * G))
    flag("12V_BUS", xi, ei[1] - 2 * G)
    down("C1402", ei[0] - 4 * G, ei[1], text="left", drop=G)
    q = xy(e, "EN/UVLO")
    W(q, (q[0] - 12 * G, q[1]))
    port(q[0] - 12 * G, q[1], "FAN_EN", face="left", shape="input")
    up("R1400", q[0] - 8 * G, q[1], rise=0.0, text="left")
    fl = xy(e, "FLT")
    W(fl, (fl[0] + 3 * G, fl[1]), (fl[0] + 3 * G, fl[1] + 12 * G))
    port(fl[0] + 3 * G, fl[1] + 12 * G, "FLT_N", face="down", shape="output", size=1.0)
    for pin, part in (("DVDT", "C1400"), ("ILM", "R1401"), ("ITIMER", "C1401")):
        q = xy(e, pin)
        down(part, q[0], q[1], drop=G)
        port(q[0], q[1] + 1.27, netof("U1400", pin), face="right", size=0.8)
    finish(e)
    finish(j)
    about(e, "TPS259470A: the fan's 12 V (a 60 to 80 mm 12 V fan, for the bench or a box on the roof).\n"
             "- From the 12 V bus, limited to 0.5 A (6.65k); its fault on FLT_N with the other eFuses'.\n"
             "- FAN_EN is the telemetry ADC's GPIO0, pulled up: the fan runs from power-up until software "
             "turns it off, so a module whose FPGA is not loaded keeps its fan.\n"
             "- The cable's inductance: a Schottky from OUT to ground and 1 uF at OUT.\n"
             "- J1400: a plain 1 x 4 pin header. A 3-pin fan plug on pins 1-3, a 4-pin on 1-4: 1 ground, 2 +12 V, "
             "3 tachometer (pulled up for a probe; nothing reads it), 4 PWM, open (full speed).", cols=58,
          dy=8 * G, dx=-30.0)


def draw(c):
    title(25.4, 27.94, "Housekeeping: the I2C expanders, the LEDs, the telemetry ADC, the fan")
    b = i2c(76.2, 76.2)
    so, do = xy(b, "SCLOUT"), xy(b, "SDAOUT")
    e1 = expander("U1200", 228.6, 106.68, ["C1200", "C1201"], {},
                  "TCA6408A at I2C address 0x20: the module's control lines.\n"
                  "- P0, P1: the self-test switch. P2: LOOP_SEL. P3: PA_EN. P4: LED_EN. P5: REF_SEL. P6: CLK_SEL. "
                  "P7: the status LED.\n"
                  "- Every line is an input until software sets it: each has its resting level from its own "
                  "resistor (the PA and the mast feeds off, the switches at rest).")
    e2 = expander("U1201", 228.6, 106.68 + 48 * G, ["C1202", "C1203"],
                  {"FLT_N": "R1204", "SIG_BAR1": "R1201", "SIG_BAR2": "R1202", "SIG_BAR3": "R1203"},
                  "TCA6408A at 0x21: the mast feeds and the status inputs.\n"
                  "- P0, P1: the two mast feeds' enables. P2: FLT_N, the mast feeds' and the fan's eFuses' fault (open drain, pulled up). "
                  "P3, P4: the two synthesizers' lock detect (also the LEDs). P5 to P7: the signal bar's three "
                  "LEDs, pulled down (off until software sets them).")
    # the module's bus: SCL and SDA to both expanders, pulled up at the buffer
    xs, xd = so[0] + 20 * G, so[0] + 10 * G
    W(so, (xs, so[1]))
    W(do, (xd, do[1]))
    up("R1209", so[0] + 4 * G, so[1], rise=0.0, text="right")
    tag(so[0] + 7 * G, so[1], "HK_SCL", size=0.8)
    tag(do[0] + 2 * G, do[1], "HK_SDA", up=False, size=0.8)
    expander16("U1202", 299.72, 114.3)                  # (D+2) beside the other two: the bus by its names
    ys, yd = [], []
    for e in (e1, e2):
        s_, d_ = xy(e, "SCL"), xy(e, "SDA")
        W((xs, s_[1]), s_)
        W((xd, d_[1]), d_)
        ys.append(s_[1])
        yd.append(d_[1])
        q = xy(e, "RESET")
        W(q, (q[0] - G, q[1]))
        port(q[0] - G, q[1], "EXP_RST_N", face="up", size=0.7)
        finish(e)
    W((xs, so[1]), (xs, max(ys)))
    W((xd, do[1]), (xd, max(yd)))
    # SDA's pull-up lying to the left of its line down to the expanders (standing on the line, it would cross SCL)
    yp = do[1] + 2 * G
    e = ser("R1210", xd, yp, lead=0.0, text="below")
    W(e, (e[0], e[1] - G))
    flag("3V3_D", e[0], e[1] - G)
    # the expanders' reset: pulled up, nothing drives it (a place to reset them from a test clip)
    q = xy(e1, "RESET")
    n = (q[0] - 4 * G, q[1])
    W((q[0] - G, q[1]), n)
    e = ser("R1200", n[0], n[1], dx=-1, lead=0.0, text="above")
    W(e, (e[0], e[1] - G))
    flag("3V3_D", e[0], e[1] - G)
    finish(b)
    leds(76.2, 317.5)
    telemetry(431.8, 76.2)
    fan((401.32, 304.8))
