#!/usr/bin/env python3
"""Rev C's switches: where each reference comes from, transmit or receive, the calibration tone into the receiver, the watches
on the new jacks, the outputs' enables, two expanders and two thermometers."""
from sch import *      # noqa: F401,F403
import sch
import sheet_power
from sch_cells import run, orphans

PAPER = "A0"
TITLE = "reference choice, T/R switch, tone, watches"
G = 2.54


def mux(ref, x, y, last=False):
    u = chip(ref, x, y)
    decouple(u, ["VCC"], ["C" + ref[1:]], side=+1)
    for p in ("A", "B", "A/B"):
        run(u, p)
    run(u, "Y")
    finish(u, size=1.0)
    return u


def draw(c):
    title(25.4, 27.94, "Rev C's switches: references, transmit or receive, the calibration tone, the watches")

    # ---- the references ------------------------------------------------------------------------------------------------------
    heading(40.0, 50.8, "The references: TCXO (rest), REF IN, VCXO or the station's 125 MHz")
    for k, y in enumerate((88.9, 152.4)):
        for i in range(3):
            u = mux("U%d" % (1601 + 3 * k + i), 101.6 + 111.76 * i, y)
        if k == 0:
            about(u, "SN74LVC2G157: one 2:1 multiplexer. The first picks TCXO or REF IN, the second VCXO or 125 MHz, the third between the two. Upper "
                     "row: the transmit synthesizer's. Lower row: REF OUT's.", cols=50, dy=3 * G)
    u = mux("U1607", 457.2, 88.9)
    about(u, "The receive synthesizer's: the VCXO (rest), or 125 MHz in the one-carrier mode.", cols=40, dy=3 * G)
    u = chip("U1600", 457.2, 152.4)
    run(u, "A")
    run(u, "OE", "_ _ _ _ _ u:R1600")
    decouple(u, ["VCC"], ["C1600"], side=+1)
    run(u, "Y", "d:R1601 s:R1602")
    finish(u, size=1.0)
    about(u, "SN74LVC1G125: lets the VCXO out to the multiplexers and to the station clock's buffer only when it is wanted.", cols=44, dy=5 * G)
    orphans(["R1603", "R1604", "R1605", "R1606", "R1607", "R1608"], 81.28, 215.9, pitch=24 * G)

    # ---- transmit or receive -----------------------------------------------------------------------------------------------------
    heading(620.0, 50.8, "Transmit or receive")
    u = chip("U1610", 711.2, 88.9)
    run(u, "A")
    run(u, "B", "_ _ _ d:R1610")
    decouple(u, ["VCC"], ["C1610"], side=+1)
    run(u, "Y")
    finish(u, size=1.0)
    about(u, "TX_GO: the FPGA's TX_ON counts only while the expander's TR_ARM is set, so no gateware for rev B can transmit here.", cols=40, dy=4 * G)
    u = chip("U1611", 850.9, 88.9)
    run(u, "A")
    run(u, "B")
    decouple(u, ["VCC"], ["C1611"], side=+1)
    y = xy(u, "Y")
    v = chip("U1612", y[0] + 14 * G, y[1], pin="A")
    W(y, xy(v, "A"))
    tag(y[0] + 3 * G, y[1], "TX_RUN", size=0.8)
    decouple(v, ["VCC"], ["C1612"], side=+1)
    run(v, "Y", "u:R1611")
    finish(u, size=1.0)
    finish(v, size=1.0)
    about(u, "The mute: the modulator's DSOP is high, its output off, unless TX_EN and TR_ARM are both high. TX_ON does not touch it: a slot can be muted by a zero baseband with the modulator left on. Open drain onto the modulator's 5 V, so "
             "it is muted too while the logic has no supply.", cols=50, dy=4 * G)
    u = chip("U1615", 762.0, 177.8)
    decouple(u, ["VDD"], ["C1615"], side=+1)
    grounds(u, ["10", "11", "17"])
    run(u, "RFC", "s:C1616", end="jack", jackref="J1615")
    run(u, "RF1", "s:C1617", end="jack", jackref="J1616")
    run(u, "RF2", "s:C1618", end="jack", jackref="J1617")
    run(u, "VCTL")
    finish(u, size=1.0)
    about(u, "HMC8038, on three jacks of its own: the fast path does not pass it. VCTL high joins ANT (RFC) to TX (RF1), low to RX (RF2). 51 dB "
             "between the two at 4 to 6 GHz (its sheet, typical). Cables bring the PA's and the LNA's jacks here when one antenna serves both.",
          cols=60, dy=4 * G)

    # ---- the tone -------------------------------------------------------------------------------------------------------------------
    heading(40.0, 279.4, "Into the receiver at R801: the self-test, or the calibration tone")
    u = sheet_power.ldo94("166", 101.6, 317.5, en_port="TONE_EN", bead="FB1660")
    about(u, "TPS7A94, 3.30 V: the tone's own supply, off unless a tone is wanted.", cols=44, dy=4 * G)
    orphans(["R1661", "R1665"], 60.0, 368.3, pitch=26 * G)
    u = chip("U1670", 342.9, 342.9)
    decouple(u, ["1", "8", "9", "16", "18", "23", "25", "32"], ["C1673", "C1674", "C1675"], side=-1, first=7 * G)
    run(u, "IN+", "s:C1670")
    run(u, "IN-", "s:C1671")
    a, b = xy(u, "VT"), xy(u, "VREFAC")
    W(a, (a[0] - G, a[1]), (a[0] - G, b[1]))
    run(u, "VREFAC", "d:C1672")
    run(u, "Q0+", "s:C1676 d:R1672 s:R1673 d:R1674")
    run(u, "Q0-")
    run(u, "Q1+", "s:C1723")
    run(u, "Q1-")
    finish(u, size=1.0)
    about(u, "NB7L1008, an ECL buffer with 50 ps edges (typical): the 250 MHz square wave's 21st and 23rd multiples are 5.25 and 5.75 GHz, about "
             "-27 and -29 dBm before the pad (computed). 51, 402 and 51 ohm take 25 dB off. Q1 goes to the transmit monitor's mixer.", cols=56, dy=4 * G)
    u = chip("U1683", 540.0, 342.9)
    run(u, "RFC", "s:C1687")
    run(u, "RF1", shape="output")
    run(u, "RF2", "s:C1720 s:R1720", shape="output")
    finish(u, size=1.0)
    about(u, "SKY13370: the tone to R801 at the receiver's input (rest), or to the ANT jack behind the transmit/receive switch, 1 kohm and -26 dB "
             "at either.", cols=40, dy=5 * G)
    u = chip("U1680", 700.0, 342.9)
    run(u, "RFC", "s:C1680")
    run(u, "RF1", "s:C1681")
    run(u, "RF2", "s:C1682")
    finish(u, size=1.0)
    about(u, "SKY13370, always fitted: the self-test's line (rest, as on rev B, where that line has a switch of its own at its other end), or the "
             "tone.", cols=40, dy=5 * G)
    for k, (ref, r, cc) in enumerate((("U1682", "R1682", "C1683"), ("U1684", "R1684", "C1685"))):
        u = chip(ref, 540.0 + 140.0 * k, 414.0)
        run(u, "A")
        run(u, "B", "_ _ _ d:" + r)
        decouple(u, ["VCC"], [cc], side=+1)
        run(u, "Y")
        finish(u, size=1.0)
    about(u, "SN74LV1T08, AND gates that read the FPGA's 1.8 V: CAL_ON opens the tone's way in under a microsecond, if the expander armed that "
             "way.", cols=44, dy=4 * G)
    u = chip("U1681", 820.0, 414.0)
    decouple(u, ["VCC"], ["C1684"], side=+1)
    for p in ("1A", "2A", "1Y", "2Y"):
        run(u, p)
    finish(u, size=1.0)
    orphans(["R1670", "R1671", "R1722", "R1723"], 300.0, 431.8, pitch=22 * G)

    # ---- the transmit monitor -------------------------------------------------------------------------------------------------------------
    heading(870.0, 279.4, "The transmitter's delay, watched while the link runs")
    u = chip("U1720", 960.0, 355.6)
    decouple(u, ["VCC1", "VCC2"], ["C1725", "C1726", "C1727"], side=-1, first=7 * G)
    for q in ("LO+", "LO-", "IN+", "IN-", "EN", "IADJ", "TEMP", "OUT+", "OUT-"):
        run(u, q, shape="passive")
    finish(u, size=1.0)
    about(u, "LTC5510: what leaves the ANT jack, 21 dB down, is its oscillator; the station's comb its input. What is left at DC turns with the phase "
             "between them. The gateware sends pilots at +I, -I, +Q, -Q. The outputs draw 32 mA each: 24.9 ohm leave them at 2.5 V.", cols=56, dy=5 * G)
    u = chip("U1721", 1110.0, 482.6)
    decouple(u, ["VDD"], ["C1732"], side=+1)
    run(u, "ADDR", "_ _ _ _ _", shape="passive")
    run(u, "SCL", "_ _", shape="passive")
    for q in ("SDA", "AIN0", "AIN1", "AIN2"):
        run(u, q, shape="passive")
    finish(u, stub=2 * G, size=1.0)
    orphans(["R1721", "C1721", "C1722", "C1724", "R1730", "R1724", "R1729"], 850.0, 440.0, pitch=16 * G)
    orphans(["R1725", "R1726", "C1728", "C1729", "R1727", "R1728", "C1730", "C1731"], 850.0, 556.0, pitch=16 * G)
    about(u, "ADS1115, 16 bits, 860 readings a second at most, at 0x4B (ADDR on SCL). It follows heat, not single slots.", cols=44, dy=4 * G)

    # ---- the outputs' enables, the watches ----------------------------------------------------------------------------------------------
    heading(40.0, 457.2, "The enables of OUT4 and OUT5; the jacks looked at by FPGA inputs")
    for i, k in enumerate((4, 5)):
        u = chip("U%d" % (1620 + i), 114.3 + 152.4 * i, 495.3)
        run(u, "A", "_ _ _ d:R%d" % (1621 + 2 * i))
        decouple(u, ["VCC"], ["C%d" % (1620 + i)], side=+1)
        run(u, "Y", "u:R%d" % (1620 + 2 * i))
        finish(u, size=1.0)
    about(u, "SN74LVC1G06: OUT4 and OUT5 have an enable each, so the clean CLK and PPS jacks can take these lines with the 5 V drivers off.",
          cols=50, dy=4 * G)
    for i, n in enumerate(("CLK", "PPS")):
        u = chip("U%d" % (1630 + i), 419.1 + 139.7 * i, 495.3)
        run(u, "A", shape="passive")
        run(u, "C", "_ _ _ d:R%d" % (1630 + i))
        decouple(u, ["VCC"], ["C%d" % (1630 + i)], side=+1)
        if i:
            run(u, "B", "s:R1632 s:R1633", shape="output")
        else:
            run(u, "B")
        finish(u, size=1.0)
    about(u, "SN74LVC1G66, analog switches at the CLK and PPS jacks: one at a time to IN4, which then sees the jack itself. About 0.2 V at IN4's tap: set "
             "its threshold there.", cols=50, dy=5 * G)
    u = chip("U1641", 762.0, 495.3)
    run(u, "A", "u:R1642")
    decouple(u, ["VCC"], ["C1641"], side=+1)
    run(u, "Y", "u:R1641")
    finish(u, size=1.0)
    u = chip("U1640", 900.0, 495.3)
    run(u, "A", "s:R1640", shape="passive")
    run(u, "C")
    decouple(u, ["VCC"], ["C1640"], side=+1)
    run(u, "B", "s:R1643")
    finish(u, size=1.0)
    about(u, "OUT0's jack back to IN2: 510 ohm at the jack, a switch on the 5 V rail (its control through an open drain), 200 ohm at IN2. OUT0's 5 V "
             "gives about 0.17 V at IN2's tap.", cols=50, dy=5 * G)

    # ---- the expanders, the thermometers ---------------------------------------------------------------------------------------------------
    heading(40.0, 584.2, "Two more expanders (0x23, 0x24) and four thermometers (0x48, 0x49, 0x4C, 0x4D) on the housekeeping bus")
    for i, ref in enumerate(("U1203", "U1204")):
        u = chip(ref, 139.7 + 203.2 * i, 660.4)
        decouple(u, ["VCC"], ["C%d" % (1690 + 2 * i), "C%d" % (1691 + 2 * i)], side=+1)
        finish(u, stub=2 * G, size=1.0)
    about(u, "TCA9555. All lines are inputs at power-up, pulled up inside by 100 uA at most: whatever must rest low has its own 4.7 kohm. An answer at "
             "0x23 says rev C.", cols=56, dy=4 * G)
    for i, ref in enumerate(("U1690", "U1691", "U1692", "U1693")):
        u = chip(ref, 520.0 + 135.0 * i, 660.4)
        decouple(u, ["V+"], ["C%d" % (1694 + i)], side=+1)
        finish(u, stub=2 * G, size=1.0)
    about(u, "TMP1075: at the transmit chain (0x48), the receive chain (0x49), the station clock (0x4C) and the transmit/receive switch (0x4D). They are read over I2C while the carrier loop holds the SPI bus.",
          cols=50, dy=4 * G)
