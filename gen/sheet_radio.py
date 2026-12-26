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
    about(u, "The mute: the modulator's DSOP is high, its output off, unless TX_EN and TX_GO are both high. Open drain onto the modulator's 5 V, so "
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
    finish(u, size=1.0)
    about(u, "NB7L1008, an ECL buffer with 50 ps edges (typical): the 250 MHz square wave's 21st and 23rd multiples are 5.25 and 5.75 GHz, about "
             "-27 and -29 dBm before the pad (computed). 51, 402 and 51 ohm take 25 dB off.", cols=56, dy=4 * G)
    u = chip("U1680", 660.4, 342.9)
    run(u, "RFC", "s:C1680")
    run(u, "RF1", "s:C1681")
    run(u, "RF2", "s:C1682")
    finish(u, size=1.0)
    about(u, "SKY13370, always fitted: the self-test's line (V1 high) or the tone (V2 high), and neither at rest. The line's end sits at the "
             "receiver, not across the board.", cols=44, dy=5 * G)
    orphans(["R1670", "R1671", "R1680", "R1681"], 640.0, 414.0, pitch=22 * G)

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
    about(u, "SN74LVC1G66, analog switches at the CLK and PPS jacks: one at a time to IN3, which then sees the jack itself. About 0.2 V at IN3's tap: set "
             "its threshold there.", cols=50, dy=5 * G)
    u = chip("U1641", 762.0, 495.3)
    run(u, "A", "u:R1642")
    decouple(u, ["VCC"], ["C1641"], side=+1)
    run(u, "Y", "u:R1641")
    finish(u, size=1.0)
    u = chip("U1640", 927.1, 495.3)
    run(u, "A", "s:R1640", shape="passive")
    run(u, "C")
    decouple(u, ["VCC"], ["C1640"], side=+1)
    run(u, "B", "s:R1643")
    finish(u, size=1.0)
    about(u, "OUT0's jack back to IN2: 510 ohm at the jack, a switch on the 5 V rail (its control through an open drain), 200 ohm at IN2. OUT0's 5 V "
             "gives about 0.17 V at IN2's tap.", cols=50, dy=5 * G)

    # ---- the expanders, the thermometers ---------------------------------------------------------------------------------------------------
    heading(40.0, 584.2, "Two more expanders (0x23, 0x24) and two thermometers (0x48, 0x49) on the housekeeping bus")
    for i, ref in enumerate(("U1203", "U1204")):
        u = chip(ref, 139.7 + 203.2 * i, 660.4)
        decouple(u, ["VCC"], ["C%d" % (1690 + 2 * i), "C%d" % (1691 + 2 * i)], side=+1)
        finish(u, stub=2 * G, size=1.0)
    about(u, "TCA9555. All lines are inputs at power-up, pulled up inside by 100 uA at most: whatever must rest low has its own 4.7 kohm. An answer at "
             "0x23 says rev C.", cols=56, dy=4 * G)
    for i, ref in enumerate(("U1690", "U1691")):
        u = chip(ref, 546.1 + 177.8 * i, 660.4)
        decouple(u, ["V+"], ["C%d" % (1694 + i)], side=+1)
        finish(u, stub=2 * G, size=1.0)
    about(u, "TMP1075: at the transmit chain (0x48) and at the receive chain (0x49). They are read over I2C while the carrier loop holds the SPI bus.",
          cols=50, dy=4 * G)
