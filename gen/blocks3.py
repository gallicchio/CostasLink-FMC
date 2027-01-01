"""Rev C's blocks (docs/REVC_PLAN.md): the station clock, the reference multiplexers, the transmit/receive switch and
the mute, the watch and loop-back switches, the calibration tone, two more expanders and two thermometers.

Everything here is off, or stands where rev B stood, at power-up. References 15xx: the station clock and its jacks;
16xx: the rest. Data-sheet lines are quoted in gen/parts/*.json.
"""
import lib

R, C, FB = lib.R, lib.C, lib.FB
SW_BLK = "47p"                          # DC blocks of the 5 to 6 GHz switches, as blocks2's


def regulator_33(c, ref, b, rail, en, pg, first=True):
    """A TPS7A94 for 3.3 V from the 3.8 V bus, off at rest. Its power-good is read by an expander and stays off
    RAILS_PG, or a rail that is off on purpose would read as a fault."""
    node = "3V8_IN_" + rail.split("_", 1)[1]
    c.filtered(node, "3V8_SW", drop=0.05)
    c.two("FB%d" % b, FB("600R"), "3V8_SW", node)
    c.two("C%d" % b, C("10u", "0805"), node, "GND")
    c.regulator(ref, "OUT", rail, 3.30, 0.015, "3V8_SW", dropout=0.29, imax=1000)
    c.add(ref, lib.ic("tps7a94"), IN=node, OUT=rail, SNS=rail, EN_UV=en, PG=pg, FB_PG="FB_" + rail, GND="GND", EP="GND",
          **{"NR/SS": "NR_" + rail})
    if first:                                                       # a second supply on the same lines has them already
        c.two("R%d" % (b + 1), R("4k7"), en, "GND")
        c.must_rest_low(en, "the supply is off until software wants it")
    c.two("R%d" % (b + 2), R("22k0"), "NR_" + rail, "GND")         # 150 uA x 22 k = 3.30 V; 0.1 %, so that the rail is the regulator's own 1 %
    # Two limits: the station clock's buffer U1520 wants its rail up from 10 to 90 % in 0.1 to 20 ms (lmk1d1204.txt L514), and the regulator 1 uF or more at NR/SS (tps7a94.txt Table 6.3) that is
    # there in truth. So 1.5 uF, and the regulator's fast start goes on until 91 % (its power-good's trip: 84 to 98.5 %), which leaves 1.6 to
    # 19.6 ms by the tolerances (20.7 with the 100 nA that FB_PG may leak, if the capacitor lost nothing at 3.3 V; a loss of 4 % is back at 20). At the least 1.35 uF by tolerance, 1.15 with X5R's 15 % over
    # temperature, less what 3.3 V of 16 take: its maker's curve was not read. 1 uF and a trip at
    # 85 %, here until 2026-12-31, could come to 0.9 uF and to 20.9 ms (Astra's D3); 4.7 uF, until 2026-12-29, took 46
    c.two("C%d" % (b + 2), C("1u5", "0603"), "NR_" + rail, "GND")
    c.two("R%d" % (b + 3), R("174k"), rail, "FB_" + rail)
    c.two("R%d" % (b + 4), R("12k4"), "FB_" + rail, "GND")
    if first:
        c.two("R%d" % (b + 5), R("10k"), "3V3_D", pg)
    c.two("C%d" % (b + 5), C("10u", "0805"), rail, "GND")
    c.two("C%d" % (b + 6), C("10u", "0805"), rail, "GND")


def flipflop(c, u, b, clk, d_p, d_n, q, turned=False):
    """An MC100EP52 with its clock from a pair already terminated; the outputs as LVPECL, 150 ohm to ground and 100 ohm
    across at the receiver."""
    c.add(u, lib.ic("mc100ep52"), VCC="3V3_ST", VEE="GND",
          **{"D+": d_p, "D-": d_n, "CLK+": clk + "_P", "CLK-": clk + "_N", "Q+": q + ("_N" if turned else "_P"), "Q-": q + ("_P" if turned else "_N")})
    c.pair(q, q + "_P", q + "_N")
    a, z = (q + "_N", q + "_P") if turned else (q + "_P", q + "_N")                     # Q+'s net and Q-'s
    c.two("R%d" % b, R("150R"), a, "GND")
    c.two("R%d" % (b + 1), R("150R"), z, "GND")
    c.two("R%d" % (b + 2), R("100R"), a, z)
    c.two("C%d" % b, C("100n"), "3V3_ST", "GND")


def guard(c, n, line, why):
    """An expander's line into a chip that may stand unpowered: a gate on that chip's own supply takes the line (its input
    stands 5.5 V with no supply) and gives levels to within 0.1 V of the rail and ground."""
    c.add("U%d" % n, lib.ic("sn74lvc1g34"), A=line, Y=line + "_B", VCC="3V3_ST", GND="GND", NC=None)
    c.two("C%d" % n, C("100n"), "3V3_ST", "GND")
    c.two("R%d" % n, R("4k7"), line, "GND")
    c.must_rest_low(line, why)


def to_logic(c, u, b, q, oe, outs, rail="3V3_ST"):
    """An LMK00105: LVPECL in, 3.3 V logic out at 50 ohm. OSCin and SEL grounded: the CLKin pair. The enable passes
    guard(): the pin's low is 0.4 V at most, less than the expander promises."""
    c.add(u, lib.ic("lmk00105"), Vdd=rail, Vddo=rail, GND="GND", DAP="GND", OSCin="GND", OSCout=None, SEL="GND",
          CLKin=q + "_P", OE=oe + "_B", **dict({"CLKin*": q + "_N"}, **{"CLKout%d" % i: outs.get(i) for i in range(5)}))
    guard(c, b + 3, oe, "the buffer is off until software wants it")
    for i, v in enumerate(("100n", "100n", "1u")):
        c.two("C%d" % (b + i), C(v), rail, "GND")


def station_clock(c):
    """The Si549 at 250 MHz, steered over its own I2C bus from the FPGA; a buffer that can take the VCXO instead; the
    FPGA's second clock; three flip-flops: 125 MHz, the clean clock (data: OUT4) and the clean 1 PPS (data: OUT5)."""
    c.block = "station"
    regulator_33(c, "U1500", 1500, "3V3_ST", "ST_EN", "PG_ST")
    # the bus: 4.7 kohm to VADJ stand at the connector (they are the strap that says rev C), 2.2 kohm on the module's side
    c.add("U1501", lib.ic("pca9306"), GND="GND", VREF1="VADJ", SCL1="ST_SCL_A", SDA1="ST_SDA", SCL2="ST_SCL_B", SDA2="ST_SDA_B",
          VREF2="ST_BUS_EN", EN="ST_BUS_EN")
    c.filtered("ST_BUS_EN", "3V3_ST", drop=0.1)
    c.two("R1507", R("200k"), "3V3_ST", "ST_BUS_EN")               # the sheet's bias: VREF2 and EN joined, over 200 kohm
    c.two("C1507", C("100p"), "ST_BUS_EN", "GND")
    c.two("C1508", C("100n"), "VADJ", "GND")
    c.two("R1510", R("100R"), "ST_SCL", "ST_SCL_A")                # at the oscillator: damps the ringing at the line's far end
    c.two("R1511", R("2k2"), "3V3_ST", "ST_SCL_B")
    c.two("R1512", R("2k2"), "3V3_ST", "ST_SDA_B")
    c.two("R1513", R("33R"), "ST_SCL_B", "SI_SCL")
    c.two("R1514", R("33R"), "ST_SDA_B", "SI_SDA")
    c.filtered("3V3_SI", "3V3_ST", drop=0.05)
    c.two("FB1510", FB("600R"), "3V3_ST", "3V3_SI")
    c.two("C1510", C("10u", "0805"), "3V3_SI", "GND")
    c.two("C1511", C("100n"), "3V3_SI", "GND")
    # Pad 1 open and pad 2 high hold both kinds on: 549BACB (the stocked one, board_info.CONSIGNED: enable on pad 1, active low, 50 kohm to ground inside; its pad 2
    # is not connected and has 50 kohm to ground, 0.07 mA here) and 549BACC (enable on pad 2, active high). Data sheet 206617A, section 1 and table 2.1, note 2.
    c.add("Y1510", lib.ic("si549"), VDD="3V3_SI", GND="GND", OE="3V3_SI", SCL="SI_SCL", SDA="SI_SDA", **{"CLK+": "SI_P", "CLK-": "SI_N"})
    c.pair("SI", "SI_P", "SI_N")
    c.two("R1515", R("100R"), "SI_P", "SI_N")
    # the buffer. The oscillator's legs change names here: its pin order is the mirror of the buffer's, and a crossing would cost four vias. Every
    # clock of the board comes out of this buffer, so nothing on it can tell. Input 1 takes the VCXO, terminated and biased as at U640 (blocks2.clocks)
    c.add("U1520", lib.ic("lmk1d1204"), VDD="3V3_ST", GND="GND", IN_SEL="ST_SEL_B", IN0_P="SI_N", IN0_N="SI_P", IN1_P="ST_IN1",
          IN1_N="ST_VREF", VAC_REF="ST_VREF", OUT0_P="GBT_P", OUT0_N="GBT_N", OUT1_P="STF_P", OUT1_N="STF_N", OUT2_P="STT_P", OUT2_N="STT_N",
          OUT3_P="STX_P", OUT3_N="STX_N")
    c.turned_pair("U1520", "SI", "every clock of the board comes out of this buffer")
    c.pair("STX", "STX_P", "STX_N")
    c.two("R1528", R("100R"), "STX_P", "STX_N")                    # the output not used, as its sheet prefers
    for i, (v, n) in enumerate((("100n", "3V3_ST"), ("10n", "3V3_ST"), ("100n", "ST_VREF"))):
        c.two("C%d" % (1520 + i), C(v), n, "GND")
    guard(c, 1529, "ST_SEL", "the Si549, not the VCXO")
    c.two("R1522", R("124R"), "VCXO_B", "ST_VCXO_L")
    c.two("C1523", C("10n"), "ST_VCXO_L", "ST_IN1")
    c.two("R1523", R("68R1"), "ST_VREF", "ST_IN1")
    # the FPGA's second clock: blocks here too, because the standard leaves them to the carrier and not every one has them
    # and the legs change names here: the buffer's order on its side is the mirror of the connector's, and the pair runs 170 mm
    # on one layer without a crossing. The FPGA sees the clock inverted: 2 ns at 250 MHz, the same at every start
    c.two("C1524", C("100n"), "GBT_P", "GBTCLK_N")
    c.two("C1525", C("100n"), "GBT_N", "GBTCLK_P")
    # the flip-flops' clock: AC coupled (the LVDS sits at 1.2 V, the EP52 wants its upper side at 2.0 V or more), past
    # the three clock inputs and into 2 x 49.9 ohm on a bias of 2.48 V
    c.two("C1526", C("100n"), "STF_P", "ECK_P")
    c.two("C1527", C("100n"), "STF_N", "ECK_N")
    for n in ("GBT", "STF", "STT", "ECK"):
        c.pair(n, n + "_P", n + "_N")
    c.two("R1524", R("49R9"), "ECK_P", "ECK_VB")
    c.two("R1525", R("49R9"), "ECK_N", "ECK_VB")
    c.two("R1526", R("330R"), "3V3_ST", "ECK_VB")
    c.two("R1527", R("1k"), "ECK_VB", "GND")
    c.two("C1528", C("100n"), "ECK_VB", "GND")
    # 125 MHz: divided by two. Which of its two phases it starts in does not matter at 5.25 and 5.75 GHz (REVC_PLAN.md 2)
    # its outputs change names, so that they leave in the order in which U1535 takes them: 125 MHz inverted, one of the two phases it may start in anyway
    flipflop(c, "U1530", 1530, "ECK", "DIV_P", "DIV_N", "DIV", turned=True)
    c.divider("U1530")
    c.turned_pair("U1530", "DIV", "125 MHz inverted: one of the two phases it may start in")
    to_logic(c, "U1535", 1535, "DIV", "DIV125_OE", {0: "ST125_TX", 1: "ST125_RO", 2: "ST125_RX"})
    for i, n in enumerate(("ST125_TX", "ST125_RO", "ST125_RX")):
        c.two("R%d" % (1580 + i), R("10k"), n, "GND")              # a defined level at the multiplexers while the rail is off
    # The clean clock and the clean 1 PPS: the FPGA's OUT4 and OUT5 taken over by the 250 MHz. A buffer that may stand
    # unpowered (Ioff) takes the line; 499 ohm against 200 ohm up and 499 ohm down puts the data at 1.83 and 2.57 V, about
    # the other leg's 2.20 V: the upper side is then 2.0 V or more either way, 0.37 V of swing each way
    c.two("R1560", R("200R"), "3V3_ST", "FF_VB")
    c.two("R1561", R("402R"), "FF_VB", "GND")
    c.two("C1560", C("100n"), "FF_VB", "GND")
    for k, (src, b, n) in enumerate((("OUT4_3V3", 1540, "CLK"), ("OUT5_3V3", 1550, "PPS"))):
        c.two("R%d" % (b + 3), R("33R"), src, n + "_D3")
        c.add("U%d" % (b + 1), lib.ic("sn74lvc1g34"), A=n + "_D3", Y=n + "_DB", VCC="3V3_ST", GND="GND", NC=None)
        c.two("C%d" % (b + 1), C("100n"), "3V3_ST", "GND")
        c.two("R%d" % (b + 4), R("499R"), n + "_DB", n + "_D")
        c.two("R%d" % (b + 5), R("200R"), "3V3_ST", n + "_D")
        c.two("R%d" % (b + 6), R("499R"), n + "_D", "GND")
        # data on D-, and the outputs change names: the same sense, and the outputs leave in the order in which the buffer takes them
        flipflop(c, "U%d" % b, b, "ECK", "FF_VB", n + "_D", n + "Q", turned=True)
        c.turned_pair("U%d" % b, n + "Q", "the data is on D-: Q- is the data, and is the P leg")
    to_logic(c, "U1545", 1565, "CLKQ", "CLK_OE", {0: "CLK_JACK"}, "3V3_DRV")
    # the two jacks' drivers on a regulator of their own: 125 MHz into 50 ohm stays out of the flip-flops' supply
    regulator_33(c, "U1590", 1590, "3V3_DRV", "ST_EN", "PG_ST", first=False)
    # the 1 PPS: three outputs of 50 ohm, 10 ohm each to join them: 20 ohm, 2.4 V into a 50 ohm load
    to_logic(c, "U1555", 1570, "PPSQ", "PPS_OE", {0: "PPS_O0", 1: "PPS_O1", 2: "PPS_O2"}, "3V3_DRV")
    for i in range(3):
        c.two("R%d" % (1576 + i), R("10R"), "PPS_O%d" % i, "PPS_JACK")
    c.add("J1540", lib.sma_vertical(), SIG="CLK_JACK", GND="GND")
    c.add("J1550", lib.sma_vertical(), SIG="PPS_JACK", GND="GND")


def mux(c, u, a, b, sel, y, rail):
    """One gate of an SN74LVC2G157: input A while the select is low."""
    c.add(u, lib.ic("sn74lvc2g157"), A=a, B=b, G="GND", GND="GND", VCC=rail, Y=y, YN=None, **{"A/B": sel})
    c.two("C" + u[1:], C("100n"), rail, "GND")


def references(c):
    """Four sources for the transmit synthesizer and, chosen apart, for REF OUT: TCXO (rest), REF IN, VCXO, 125 MHz. Two for
    the receive synthesizer: VCXO (rest), 125 MHz. Gates with drive, a set for each destination: no path joins two
    sources. A source not in use is stopped where it is made (a leak is multiplied by 210 to 232 in the synthesizer)."""
    c.block = "radio"
    c.add("U1600", lib.ic("sn74lvc1g125"), OE="VCXO_B_EN_N", A="VCXO_OUT", Y="VCXO_B", VCC="3V3_PLL_RX", GND="GND")
    c.two("C1600", C("100n"), "3V3_PLL_RX", "GND")
    c.two("R1600", R("10k"), "3V3_D", "VCXO_B_EN_N")               # off at rest: the VCXO then leaves its corner nowhere new
    c.two("R1601", R("10k"), "VCXO_B", "GND")
    c.two("R1602", R("33R"), "VCXO_B", "VCXO_M")
    for u, dst, vcc, s, st125, out in ((1601, "TX", "3V3_PLL_TX", ("REF_SEL", "TX_ST", "TX_GRP"), "ST125_TX", "REF_TX_SRC"),
                                       (1604, "RO", "3V3_A", ("RO_SEL", "RO_ST", "RO_GRP"), "ST125_RO", "REFOUT_SRC")):
        mux(c, "U%d" % u, "TCXO_OUT", "REFIN_SQ", s[0], dst + "M_A", vcc)
        mux(c, "U%d" % (u + 1), "VCXO_M", st125, s[1], dst + "M_B", vcc)
        mux(c, "U%d" % (u + 2), dst + "M_A", dst + "M_B", s[2], out, vcc)
    mux(c, "U1607", "VCXO_OUT", "ST125_RX", "RXREF_SEL", "REF_RX_SRC", "3V3_PLL_RX")
    for i, n in enumerate(("TX_ST", "TX_GRP", "RO_SEL", "RO_ST", "RO_GRP", "RXREF_SEL")):
        c.two("R%d" % (1603 + i), R("4k7"), n, "GND")
        c.must_rest_low(n, "the references rest as rev B's")


def transmit_receive(c):
    """TX_ON from the FPGA counts only while the expander's TR_ARM is set. TX_GO, both together, throws the switch between
    three jacks of its own. The modulator's mute is TX_EN's alone, once TR_ARM is set: a slot can be silenced by TX_EN, or by
    a zero baseband with the modulator left on. Rev A measured that switching the modulator pushes the LO by 7 to 16 ppb
    (docs/TIME_TRANSFER.md 2.3), and with TX_GO here there was no way round it (design review 2026-12-26, finding 1)."""
    c.block = "radio"
    c.add("U1610", lib.ic("sn74lvc1g08"), A="TX_ON_M", B="TR_ARM", Y="TX_GO", VCC="3V3_D", GND="GND")
    c.add("U1611", lib.ic("sn74lvc1g08"), A="TX_EN", B="TR_ARM", Y="TX_RUN", VCC="3V3_D", GND="GND")
    # open drain onto the modulator's own 5 V, as rev B's: muted too while the logic rail is off. 1 kohm: 10 ns with some 10 pF
    c.add("U1612", lib.ic("sn74lvc1g06"), A="TX_RUN", Y="TX_MUTE", VCC="3V3_D", GND="GND", NC=None)
    c.two("C1612", C("100n"), "3V3_D", "GND")
    c.two("C1610", C("100n"), "3V3_D", "GND")
    c.two("C1611", C("100n"), "3V3_D", "GND")
    c.two("R1610", R("4k7"), "TR_ARM", "GND")
    c.must_rest_low("TR_ARM", "no transmission until rev C's own program arms it")
    c.two("R1611", R("1k"), "5V0_TX", "TX_MUTE")
    c.add("U1615", lib.ic("hmc8038"), VDD="3V3_D", VCTL="TX_GO", EN="GND", RFC="TR_C", RF1="TR_T", RF2="TR_R", GND="GND", EPAD="GND")
    c.tie("U1615", ("4", "6", "7", "8", "13", "14", "15", "16"), "GND")
    c.two("C1615", C("100n"), "3V3_D", "GND")
    for i, (n, j) in enumerate((("TR_C", "TR_ANT_JACK"), ("TR_T", "TR_TX_JACK"), ("TR_R", "TR_RX_JACK"))):
        c.two("C%d" % (1616 + i), C(SW_BLK), n, j)
        c.add("J%d" % (1615 + i), lib.sma_end_launch(), SIG=j, GND="GND")


def output_enables(c):
    """OUT4 and OUT5 enable apart: at 125 MHz a 5 V driver would lose some 0.8 W, and the clean CLK jack shares OUT4's line."""
    c.block = "radio"
    for i, k in enumerate((4, 5)):
        u = 1620 + i
        c.add("U%d" % u, lib.ic("sn74lvc1g06"), A="OUT%d_EN" % k, Y="OUT%d_INH" % k, VCC="3V3_D", GND="GND", NC=None)
        c.two("C%d" % u, C("100n"), "3V3_D", "GND")
        c.two("R%d" % (1620 + 2 * i), R("10k"), "5V0_OUT", "OUT%d_INH" % k)
        c.two("R%d" % (1621 + 2 * i), R("4k7"), "OUT%d_EN" % k, "GND")
        c.must_rest_low("OUT%d_EN" % k, "no output pulse until software enables the output")


def watches(c):
    """The new jacks looked at by an FPGA input: CLK or PPS over a switch at the jack to IN4, OUT0 over a resistor and a
    switch at its jack to IN2. IN2 and IN4 are used for one or the other, a jack or a watch."""
    c.block = "radio"
    for i, (n, en) in enumerate((("CLK", "W_CLK_EN"), ("PPS", "W_PPS_EN"))):
        u = 1630 + i
        c.add("U%d" % u, lib.ic("sn74lvc1g66"), A=n + "_JACK", B="W_IN4", C=en, VCC="3V3_D", GND="GND")
        c.two("C%d" % u, C("100n"), "3V3_D", "GND")
        c.two("R%d" % u, R("4k7"), en, "GND")
        c.must_rest_low(en, "IN4 is a jack's alone until software wants the watch")
    c.two("R1632", R("330R"), "W_IN4", "W_IN4_L")
    c.two("R1633", R("49R9"), "W_IN4_L", "IN4_TAP")                # 380 ohm: a jack at -5 V puts 5 mA into the switch's clamp
    # OUT0 back: 510 ohm at the jack (a 5 V level: 0.17 V at IN2's tap). The switch on the 5 V rail, so its control is a
    # 5 V level: an open drain with a pull-up. 200 ohm at IN2's end: its jack at -5 V puts 10 mA into the clamp, at most
    c.two("R1640", R("510R", "0603"), "OUT0_JACK", "LOOP0_A")
    c.add("U1640", lib.ic("sn74lvc1g66"), A="LOOP0_A", B="LOOP0_B", C="LOOP0_ON", VCC="5V0_OUT", GND="GND")
    c.two("C1640", C("100n"), "5V0_OUT", "GND")
    c.add("U1641", lib.ic("sn74lvc1g06"), A="LOOP0_EN_N", Y="LOOP0_ON", VCC="3V3_D", GND="GND", NC=None)
    c.two("C1641", C("100n"), "3V3_D", "GND")
    c.two("R1641", R("1k"), "5V0_OUT", "LOOP0_ON")                 # the switch wants its control faster than 10 ns/V: 5 with 12 pF there
    c.two("R1642", R("10k"), "3V3_D", "LOOP0_EN_N")
    c.two("R1643", R("200R"), "LOOP0_B", "IN2_TAP")


def tone(c):
    """The switched injection at the receive end (always fitted: the self-test passes it), and the calibration tone: the
    250 MHz through an ECL gate with 50 ps edges, a 25 dB pad, and the switch. Its lines at 5.25 and 5.75 GHz are the
    21st and 23rd multiples. The gate runs from a supply of its own, off when no tone is wanted."""
    c.block = "radio"
    # The tone's way is the FPGA's to open: CAL_ON (1.8 V) and one arming line of the expander each, in two gates that take the FPGA's
    # level. CAL_RX leads to R801 at the receiver's input, CAL_ANT to the ANT jack behind the transmit/receive switch.
    for u, arm, y in ((1682, "CAL_RX_ARM", "CAL_RX"), (1684, "CAL_ANT_ARM", "CAL_ANT")):
        c.add("U%d" % u, lib.ic("sn74lv1t08"), A="CAL_ON", B=arm, Y=y, VCC="3V3_D", GND="GND")
        c.two("C%d" % (u + 1), C("100n"), "3V3_D", "GND")
        c.two("R%d" % u, R("4k7"), arm, "GND")
        c.must_rest_low(arm, "no tone into the receiver until software arms it")
    c.add("U1683", lib.ic("sky13370"), RFC="TONE_SW", RF1="TONE_RX", RF2="TONE_ANT", V1="CAL_ANT_N", V2="CAL_ANT", GND="GND")
    c.two("C1687", C(SW_BLK), "TONE_PAD", "TONE_SW")
    # each switch wants one control high and one low, always (its sheet: 0-0 is undefined). At rest R801 is on the self-test line, as
    # on rev B, and that line's own switch U780 is off
    c.add("U1680", lib.ic("sky13370"), RFC="INJ_C", RF1="INJ_ST", RF2="INJ_TONE", V1="CAL_RX_N", V2="CAL_RX", GND="GND")
    c.add("U1681", lib.ic("sn74lvc2g04"), VCC="3V3_D", GND="GND", **{"1A": "CAL_RX", "1Y": "CAL_RX_N", "2A": "CAL_ANT", "2Y": "CAL_ANT_N"})
    c.two("C1684", C("100n"), "3V3_D", "GND")
    c.two("C1680", C(SW_BLK), "INJ_C", "INJ_LINE")
    c.two("C1681", C(SW_BLK), "ST_LINE", "INJ_ST")
    c.two("C1682", C(SW_BLK), "TONE_RX", "INJ_TONE")
    regulator_33(c, "U1660", 1660, "3V3_TONE", "TONE_EN", "PG_TONE")
    c.two("C1670", C("100n"), "STT_P", "TON_P")
    c.two("C1671", C("100n"), "STT_N", "TON_N")
    c.pair("TON", "TON_P", "TON_N")
    c.add("U1670", lib.ic("nb7l1008"), VCC="3V3_TONE", GND="GND", VT="TON_VR", VREFAC="TON_VR",
          **dict({"IN+": "TON_P", "IN-": "TON_N", "Q0+": "TONE_Q", "Q0-": "TONE_QN", "Q1+": "TONE_M", "Q1-": "TONE_MN"},
                 **{"Q%d%s" % (i, s): None for i in range(2, 8) for s in "+-"}))
    c.two("C1672", C("100n"), "TON_VR", "GND")
    for i, v in enumerate(("100n", "100n", "1u")):
        c.two("C%d" % (1673 + i), C(v), "3V3_TONE", "GND")
    c.two("R1670", R("150R"), "TONE_Q", "GND")                     # open emitters: the current down, 3 mA left at the low with the pad drawing 7.5
    c.two("R1671", R("150R"), "TONE_QN", "GND")
    c.two("C1676", C(SW_BLK), "TONE_Q", "TONE_AC")
    # 51 / 402 / 51 ohm: 25 dB between 50 ohm ends (computed)
    c.two("R1672", R("51R"), "TONE_AC", "GND")
    c.two("R1673", R("402R"), "TONE_AC", "TONE_PAD")
    c.two("R1674", R("51R"), "TONE_PAD", "GND")


def monitor(c):
    """The transmitter's delay watched while the link runs (docs/REVC_PLAN.md section 0): a sample of what leaves the ANT jack is the
    mixer's oscillator, the station's comb its input, and what is left at DC is read by a 16-bit converter on the housekeeping
    bus. The gateware sends pilots in the four directions. On the tone's supply: off when no tone is wanted. The tone goes in
    at the same jack."""
    c.block = "radio"
    c.two("R1720", R("1k"), "TR_ANT_JACK", "ANT_CAL")              # the tone in, -26 dB, as R801
    c.two("C1720", C(SW_BLK), "TONE_ANT", "ANT_CAL")
    c.two("R1719", R("100k"), "ANT_CAL", "GND")                    # an antenna open for DC charges its cable in dry wind: it leaks away here, as at the other two antenna jacks
    c.two("R1721", R("499R"), "TR_ANT_JACK", "MON_TAP")            # the transmitter's sample, -21 dB: -3 dBm of +18.5
    c.two("C1721", C(SW_BLK), "MON_TAP", "MON_LO")
    c.two("C1722", C(SW_BLK), "MON_LON", "GND")
    c.two("R1722", R("150R"), "TONE_M", "GND")
    c.two("R1723", R("150R"), "TONE_MN", "GND")
    c.two("C1723", C(SW_BLK), "TONE_M", "MON_IN")
    c.two("C1724", C(SW_BLK), "MON_INN", "GND")
    c.add("U1720", lib.ic("ltc5510"), **{"TEMP": "MON_TEMP", "IN+": "MON_IN", "IN-": "MON_INN", "LGND": "GND", "EN": "MON_EN",
                                         "VCC1": "3V3_TONE", "VCC2": "3V3_TONE", "IADJ": "MON_IADJ", "OUT-": "MON_OUTN", "OUT+": "MON_OUTP",
                                         "LO-": "MON_LON", "LO+": "MON_LO", "TP": "GND", "GND": "GND", "EP": "GND"})
    c.two("R1730", R("1k"), "3V3_TONE", "MON_EN")
    c.two("R1724", R("1k"), "MON_IADJ", "GND")                     # the sheet's value at 3.3 V for an output under 1.2 GHz (its Table 7); ours is at 0 Hz. 1.8 k, for one above, until 2026-12-31 (Astra's H1)
    for i, v in enumerate(("10n", "10n", "1u")):
        c.two("C%d" % (1725 + i), C(v), "3V3_TONE", "GND")
    # the outputs are open collectors, 32 mA each: 24.9 ohm to the supply leaves them at 2.5 V, inside the converter's range
    for k, (o, n) in enumerate((("MON_OUTP", "MON_AP"), ("MON_OUTN", "MON_AN"))):
        c.two("R%d" % (1725 + k), R("24R9"), "3V3_TONE", o)
        c.two("C%d" % (1728 + k), C(SW_BLK), o, "GND")
        c.two("R%d" % (1727 + k), R("1k"), o, n)
        c.two("C%d" % (1730 + k), C("100n"), n, "GND")
    c.two("R1729", R("10k"), "3V3_TONE", "MON_TEMP")               # 0.26 mA through the die's diode: its temperature
    c.add("U1721", lib.ic("ads1115"), VDD="3V3_D", GND="GND", SDA="HK_SDA", SCL="HK_SCL", ADDR="HK_SCL", AIN0="MON_AP", AIN1="MON_AN",
          AIN2="MON_TEMP", AIN3="GND", **{"ALERT/RDY": None})     # ADDR on SCL: 0x4B, past the thermometers
    c.two("C1732", C("100n"), "3V3_D", "GND")


def control(c):
    """Two more expanders on the housekeeping bus, at 0x23 (only a rev C has one there) and 0x24, and four thermometers that can
    be read while the carrier loop holds the serial bus."""
    c.block = "radio"
    ports = {"U1203": ("3V3_D", "3V3_D", "GND", ["ST_EN", "TONE_EN", "ST_SEL", "DIV125_OE", "CLK_OE", "PPS_OE", "TX_ST", "TX_GRP",
                                                 "RO_SEL", "RO_ST", "RO_GRP", "RXREF_SEL", "TR_ARM", "OUT_EN", "OUT4_EN", "OUT5_EN"]),
             "U1204": ("GND", "GND", "3V3_D", ["CAL_ANT_ARM", "CAL_RX_ARM", "W_CLK_EN", "W_PPS_EN", "LOOP0_EN_N", "VCXO_B_EN_N", "PG_ST", "PG_TONE"]
                       + [None] * 8)}
    for i, (u, (a0, a1, a2, p)) in enumerate(ports.items()):
        c.add(u, lib.ic("tca9555"), VCC="3V3_D", GND="GND", EP="GND", SCL="HK_SCL", SDA="HK_SDA", INT=None, A0=a0, A1=a1, A2=a2,
              **{"P%d%d" % (k // 8, k % 8): n for k, n in enumerate(p)})
        c.two("C%d" % (1690 + 2 * i), C("100n"), "3V3_D", "GND")
        c.two("C%d" % (1691 + 2 * i), C("1u"), "3V3_D", "GND")
    # 0x48 at the transmit chain, 0x49 at the receive chain, 0x4C at the station clock, 0x4D at the transmit/receive switch
    for i, (u, a0, a2) in enumerate((("U1690", "GND", "GND"), ("U1691", "3V3_D", "GND"), ("U1692", "GND", "3V3_D"), ("U1693", "3V3_D", "3V3_D"))):
        c.add(u, lib.ic("tmp1075"), SDA="HK_SDA", SCL="HK_SCL", ALERT=None, GND="GND", A0=a0, A1="GND", A2=a2, **{"V+": "3V3_D"})
        c.two("C%d" % (1694 + i), C("100n"), "3V3_D", "GND")


ALL = [station_clock, references, transmit_receive, output_enables, watches, tone, monitor, control]
