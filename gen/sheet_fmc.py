#!/usr/bin/env python3
"""The FMC connector (low pin count: rows C, D, G, H) and the identity EEPROM. Every signal leaves by its name to
the sheet that uses it; a coloured band and a few words behind each name say what the line is for."""
from sch import *      # noqa: F401,F403
import sch

PAPER = (600.0, 374.0)
TITLE = "the FMC connector and the identity EEPROM"
G = 2.54
# the bands' colours: none of them is one of the boxes' four
MSG_IN, MSG_OUT, LAB, ADC, CLK, SLOW, OWN = ((255, 222, 173), (226, 208, 244), (196, 234, 240), (224, 212, 192), (252, 206, 230),
                                             (212, 212, 212), (232, 232, 232))
LEGEND = [(MSG_IN, "a message comes in: nine comparators"), (MSG_OUT, "a message goes out: eight drive pairs"), (LAB, "the lab's inputs and outputs"),
          (ADC, "the fast ADC"), (CLK, "clocks for the FPGA"), (SLOW, "slow control"), (OWN, "what the standard asks for")]


def meaning(net):
    """(colour, words) of a connector's net: the words are for a reader who does not know the names."""
    n = net[:-2] if net[-2:] in ("_P", "_N") else net
    if n[:2] in ("IW", "QW"):
        return MSG_IN, "%s %s threshold %s?" % (n[0], "below" if n[2] in "12" else "above", n[2])   # 1 and 2 watch the minus leg (INTERFACES.md)
    if n[:3] in ("TXI", "TXQ"):
        return MSG_OUT, "drives %s, pair %d of 4" % (n[2], int(n[3]) + 1)
    if n[:2] == "IN":
        return LAB, "input jack %s" % n + (" (1 pps)" if n == "IN2" else "")
    if n[:3] == "OUT":
        return LAB, "output jack %s" % n
    if n[:5] == "ADC_D" and n != "ADC_DCO":
        return ADC, "sample, bit %s" % n[5:]
    return {"SGN_I": (MSG_IN, "I above the middle?"), "ADC_DCO": (ADC, "the samples' clock"), "REF_CLK": (CLK, "the station's reference"),
            "GBTCLK": (CLK, "for fast serial links"), "SPI_SCLK": (SLOW, "SPI: clock"), "SPI_MOSI": (SLOW, "SPI: data to the chips"),
            "SPI_MISO": (SLOW, "SPI: their answer"), "SPI_CS_STROBE": (SLOW, "SPI: \"you, now\""), "TX_ON": (SLOW, "transmit or receive"),
            "TX_ENABLE": (SLOW, "transmitter's mute off"), "CAL_ON": (SLOW, "calibration tone on"), "ST_SCL": (SLOW, "station clock, I2C"),
            "ST_SDA": (SLOW, "station clock, I2C"), "FMC_SCL": (OWN, "the carrier's I2C bus"), "FMC_SDA": (OWN, "the carrier's I2C bus"),
            "FMC_GA0": (OWN, "which slot am I in?"), "FMC_GA1": (OWN, "which slot am I in?")}[n]


def fill(x0, y0, x1, y1, color):
    """A filled rectangle without an edge, behind everything else."""
    sch.S.body.append('\t(rectangle (start %.4f %.4f) (end %.4f %.4f) (stroke (width -0.0001) (type default)) (fill (type color) (color %d %d %d 1)) (uuid %s))'
                      % ((x0, y0, x1, y1) + tuple(color) + (kisch.q(sch.S._u("fill", x0, y0, x1, y1)),)))


def row(unit, x, y):
    """One row of the connector as a unit, its pin 1 at (x, y): each pin a stub to its net's port, ground bar or open mark;
    the supplies go on past the ground bar, each rail to one flag. Returns {supply: (x, top, bottom) of its riser}."""
    j = chip("J101", x, y, pin="CDGH"[unit - 1] + "01", unit=unit, connector=True)
    inst = sch.M.parts["J101"]
    pins = [p for p in inst.type.pins if sch.UNIT_OF[j.lib_id][p.num] == unit]
    xg = snap(x + 25 * G)
    gys, rails, bands = [], {}, []
    for p in pins:
        q = j.pin(p.num)
        net = inst.net.get(p.num)
        if net is None:
            nc(*q)
        elif net == "GND":
            W(q, (xg, q[1]))
            gys.append(q[1])
        elif net == "JTAG_LOOP":
            continue
        elif is_supply(net):
            rails.setdefault(net, []).append(q)
        else:
            W(q, (q[0] + 4 * G, q[1]))
            port(q[0] + 4 * G, q[1], net, face="right", size=1.0)
            color, words = meaning(net)
            bands.append((q[1], color, words))
    # a band behind the names; a pair has one line of words
    for k, (yy, color, words) in enumerate(bands):
        fill(x + 3 * G, yy - G / 2, xg - G, yy + G / 2, color)
        if k and bands[k - 1][2] == words and abs(bands[k - 1][0] - yy) < 2 * G:
            continue
        two = k + 1 < len(bands) and bands[k + 1][2] == words and abs(bands[k + 1][0] - yy) < 2 * G
        text(x + 12 * G, yy + (G / 2 if two else 0.0) + 0.75, words, size=1.5)
    yb = max(j.pin(p.num)[1] for p in pins) + G
    W((xg, min(gys)), (xg, yb))
    gnd(xg, yb)
    at = {}
    for k, (net, qs) in enumerate(sorted(rails.items(), key=lambda r: r[1][0][1])):
        xr = xg + (2 + 3 * k) * G
        for q in qs:
            W(q, (xr, q[1]))
        top = min(q[1] for q in qs)
        W((xr, max(q[1] for q in qs)), (xr, top - G))
        flag(net, xr, top - G)
        at[net] = (xr, top, max(q[1] for q in qs))
    loop = [p.num for p in pins if inst.net.get(p.num) == "JTAG_LOOP"]
    if loop:
        a, b = j.pin(loop[0]), j.pin(loop[1])
        W(a, (a[0] + 2 * G, a[1]), (a[0] + 2 * G, b[1]), b)
        port(a[0] + 2 * G, (a[1] + b[1]) / 2.0, "JTAG_LOOP", face="right", size=0.7)
        fill(x + 3 * G, a[1] - G / 2, xg - G, b[1] + G / 2, OWN)
        text(x + 12 * G, (a[1] + b[1]) / 2.0 + 0.75, "JTAG goes round", size=1.5)
    return at


def strap(ref, x, y):
    """A resistor from a named line (on the left) to its rail or to ground."""
    inst = sch.M.parts[ref]
    line, end = [n for n in (inst.net["1"], inst.net["2"]) if not is_supply(n)][0], [n for n in (inst.net["1"], inst.net["2"]) if is_supply(n)][0]
    port(x, y, line, face="left", shape="passive", size=1.0)
    e = ser(ref, x, y, lead=G)
    W(e, (e[0] + G, e[1]))
    if end == "GND":
        W((e[0] + G, e[1]), (e[0] + G, e[1] + G))
        gnd(e[0] + G, e[1] + G)
    else:
        W((e[0] + G, e[1]), (e[0] + G, e[1] - G))
        flag(end, e[0] + G, e[1] - G)


def draw(c):
    sch.SIZE = 2.0
    inst = c.parts["J101"]
    n_gnd = len([p for p in inst.type.pins if inst.net.get(p.num) == "GND"])
    title(25.4, 30.48, "The FMC connector: where the card meets the FPGA", sub="VITA 57.1, the small version with 160 pins. The names on the right "
          "of each row lead to the other sheets.")
    section(22.86, 55.88, 553.72, 152.4, "FOUR ROWS OF FORTY PINS", "C, D, G and H; %d of the pins are ground" % n_gnd)
    section(22.86, 213.36, 200.66, 144.78, "WHO AM I?", "address from the slot -> EEPROM -> the carrier reads")
    section(228.6, 213.36, 116.84, 144.78, "THREE LINES AT REST", "what they are while nobody drives them")
    section(350.52, 213.36, 226.06, 104.14, "WHY THE PINS ARE WHERE THEY ARE", "")
    x = 27.94
    for color, words in LEGEND:
        w, h = sch.S.note(snap(x), 73.66, words, size=1.8, cols=60, color=color)
        x = snap(x) + w + 2.54
    at = {}
    for k, unit in enumerate((1, 2, 3, 4)):
        at[k] = row(unit, 76.2 + k * 140.97, 93.98)

    for k, net, s, above in ((0, "12P0V", "12 V feeds\nthe card", True), (1, "3P3VAUX", "the EEPROM\nand its bus", True), (1, "3P3V", "3.3 V: not\nused", False),
                             (2, "VADJ", "VADJ: the\nFPGA's pins", True)):
        xr, y0, y1 = at[k][net]
        note(xr - 3.0, y0 - 25.4 if above else y1 + 7.62, s, cols=14, size=1.5, color=sch.SIG, at=(xr, y0 - 7.0) if above else (xr, y1))

    # ---- the identity EEPROM -------------------------------------------------------------------------------------------
    e = chip("U101", 73.66, 266.7, pin="SCL")
    for pin in ("SCL", "SDA"):
        q = xy(e, pin)
        W(q, (q[0] - 4 * G, q[1]))
        port(q[0] - 4 * G, q[1], netof("U101", pin), face="left", size=1.0)
    for pin, r in (("E0", "R102"), ("E1", "R103")):
        q = xy(e, pin)
        k = ser(r, q[0], q[1], dx=-1, lead=4 * G, text="above")
        W(k, (k[0] - G, k[1]))
        port(k[0] - G, k[1], far_net(r, netof("U101", pin)), face="left", size=1.0)
        tag(q[0] - 3 * G, q[1], netof("U101", pin), up=False, size=0.7)
    q = xy(e, "WC")
    n = (q[0] - 4 * G, q[1])
    W(q, n)
    down("R104", n[0], n[1], drop=0.0, text="left")
    tag(q[0] - 3 * G, q[1], "EE_WC", size=0.7)
    decouple(e, ["VCC"], ["C101"], side=+1, first=6 * G)
    finish(e)
    xn = 121.92
    note(xn, 234.95, "U101, M24C02, an EEPROM of 256 bytes. It holds the card's name, maker and number, and the VADJ it needs, in the form that the standard sets.\n"
         "- GA0 and GA1 are the slot's number, so two cards on one bus answer at two addresses.\n"
         "- WC low lets a program write it: the record is made and written once.", cols=50)
    why(xn, 276.86, "WHY THE CARRIER READS IT FIRST\nVADJ feeds the FPGA's pins and is the carrier's to choose. A ZCU102 asks the card what it wants before it switches VADJ on. If the "
        "EEPROM is blank it gives 0 V, and the radio stays dark.", cols=50)
    why(xn, 309.88, "WHY ON 3P3VAUX\nThis small supply is there whenever the carrier has power. The card can be read, and mended, while the rest of it sleeps.", cols=50)
    why(27.94, 327.66, "WHY 100 ohm IN GA0 AND GA1\nThe EEPROM and the carrier may wake at different times. The resistors limit the current if the carrier drives these "
        "pins while the EEPROM has no supply.", cols=46)

    # ---- the three resistors ------------------------------------------------------------------------------------------------
    for k, (ref, s) in enumerate((
            ("R101", "I2C can only pull down; this resistor lifts the line again. It also tells the FPGA which card is plugged in: high at rest is rev C (on rev B "
                     "1 kohm holds this pin low)."),
            ("R105", "The same lift for the data line of that bus. It leads to the station clock's oscillator."),
            ("R106", "Low at rest: no calibration tone runs into the receiver until the FPGA asks for it."))):
        yk = 246.38 + k * 38.1
        strap(ref, 251.46, yk)
        note(233.68, yk + 6.35, s, cols=54)

    # ---- why the pins are where they are ---------------------------------------------------------------------------------------
    x1, x2 = 355.6, 464.82
    why(x1, 229.87, "WHY TWO GROUPS OF FAST LINES\nAn FPGA's pins stand in banks. A path right across a chip can cost 3.5 to 4 ns (measured on a Zynq), a third of the whole way from jack to jack. So "
        "what must be quick together stays together: the comparators and OUT0 to OUT3 on LA00 to LA16, IN0, IN1 and the transmit drive on LA17 to LA29. Each group is one bank of the FPGA (only "
        "slot J4 of a ZCU102 spreads the second over three). Radio in to radio out goes from one to the other: on a ZCU102 they are neighbours, 0.1 to 0.4 ns apart.", cols=54)
    why(x1, 273.05, "WHY THE COMPARATORS IN THIS ORDER\nTheir nine pairs take nine places in a row along the connector, in the order in which the comparators stand on the board. No pair has "
        "to cross another.", cols=54)
    note(x1, 292.1, "JTAG GOES ROUND\nNo chip here has JTAG, so the way in (TDI) is joined to the way out (TDO). Otherwise the carrier's own chain of chips would end at this card.", cols=54)
    why(x2, 229.87, "WHY PAIRS\nEach fast line is two wires with opposite signals (LVDS). What disturbs both alike cancels, and the current only changes sides, so an edge leaves the "
        "supply in peace. A ground pin stands beside every pair for what returns that way.", cols=54)
    why(x2, 262.0, "WHY THE SMALL CONNECTOR\nIt fits the large slots too. The card uses all 60 signal pins that every slot has, LA00 to LA29.", cols=54)
    why(x2, 281.0, "WHY IN4 TO IN6, OUT4 AND OUT5 STAND LAST\nLA30 to LA33 are not wired in the second slot of a ZCU102 (J4). There the card works without these jacks, and without CLK OUT and PPS OUT, which are made of OUT4 and OUT5.", cols=54)
    warn(355.6, 325.12, "VADJ: 1.71 TO 2.62 V\nIt feeds the pins of the fast ADC and the FPGA's side of the translators, and wakes the comparators. All but the EEPROM and its bus runs from 12 V.", cols=48)
