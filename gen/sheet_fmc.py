#!/usr/bin/env python3
"""The FMC connector (low pin count: rows C, D, G, H) and the identity EEPROM. Every signal leaves by its name to
the sheet that uses it."""
from sch import *      # noqa: F401,F403
import sch
from sch_cells import orphans

PAPER = "A1"
TITLE = "the FMC connector and the identity EEPROM"
G = 2.54


def row(unit, x, y):
    """One row of the connector as a unit: each pin a stub to its net's port, flag, ground bar or open mark."""
    j = chip("J101", x, y, unit=unit, connector=True)
    inst = sch.M.parts["J101"]
    pins = [p for p in inst.type.pins if sch.UNIT_OF[j.lib_id][p.num] == unit]
    xg = None
    gys = []
    for p in pins:
        q = j.pin(p.num)
        net = inst.net.get(p.num)
        if net is None:
            nc(*q)
        elif net == "GND":
            xg = q[0] + 18 * G
            W(q, (xg, q[1]))
            gys.append(q[1])
        elif net == "JTAG_LOOP":
            continue
        elif is_supply(net):
            W(q, (q[0] + 4 * G, q[1]))
            flag(net, q[0] + 4 * G, q[1], rot=90)
        else:
            W(q, (q[0] + 4 * G, q[1]))
            port(q[0] + 4 * G, q[1], net, face="right", size=1.0)
    if gys:
        W((xg, min(gys)), (xg, max(gys) + G))
        gnd(xg, max(gys) + G)
    loop = [p.num for p in pins if inst.net.get(p.num) == "JTAG_LOOP"]
    if loop:
        a, b = j.pin(loop[0]), j.pin(loop[1])
        W(a, (a[0] + 2 * G, a[1]), (a[0] + 2 * G, b[1]), b)
        port(a[0] + 2 * G, (a[1] + b[1]) / 2.0, "JTAG_LOOP", face="right", size=0.7)
    return j


def draw(c):
    title(25.4, 27.94, "The FMC connector (VITA 57.1, low pin count) and the identity EEPROM")
    for k, unit in enumerate((1, 2, 3, 4)):
        row(unit, 76.2 + k * 150.0, 152.4)
    orphans(["R101", "R105", "R106"], 300.0, 480.0, pitch=26 * G)
    note(300.0, 490.0, "These two pull-ups to VADJ are always fitted. On ST_SCL (G3) this is the strap that tells the FPGA the card: high on rev C, "
                       "where rev B holds the pin low with 1 kohm.", cols=50)
    note(40.0, 210.0 + 280.0, "The carrier's supplies: 12P0V (12 V, up to 1 A by the standard), 3P3V, 3P3VAUX "
         "(always on, for the EEPROM and the I2C buffer), VADJ (the FPGA bank's voltage, 1.2 to 3.3 V, the "
         "carrier's choice: the module's slow lines cross it in a translator, the fast ADC's data and the LVDS "
         "pairs use it directly). The module asks for nothing from 3P3V on the fast path.\n"
         "- JTAG: the carrier's TDI is looped to TDO (D30, D31), so the module does not break the chain.\n"
         "- GA0 and GA1: the carrier's geographic address, into the EEPROM's E1 and E0 (through 100 ohm), so the "
         "EEPROM answers at the address the standard gives the slot.", cols=60)
    e = chip("U101", 723.9, 101.6, pin="SCL")
    for pin in ("SCL", "SDA"):
        q = xy(e, pin)
        W(q, (q[0] - 4 * G, q[1]))
        port(q[0] - 4 * G, q[1], netof("U101", pin), face="left", size=1.0)
    for pin, r in (("E0", "R102"), ("E1", "R103")):
        q = xy(e, pin)
        k = ser(r, q[0], q[1], dx=-1, lead=3 * G, text="above")
        W(k, (k[0] - G, k[1]))
        port(k[0] - G, k[1], far_net(r, netof("U101", pin)), face="left", size=1.0)
        port(q[0] - G, q[1], netof("U101", pin), face="up", size=0.6)
    q = xy(e, "WC")
    n = (q[0] - 4 * G, q[1])
    W(q, n)
    down("R104", n[0], n[1], drop=0.0, text="left")
    tag(q[0] - G, q[1], "EE_WC", size=0.6)
    decouple(e, ["VCC"], ["C101"], side=+1)
    finish(e)
    about(e, "M24C02, a 2-kbit I2C EEPROM: the module's FRU record (VITA 57.1: what the module is, and which VADJ "
             "it accepts), read by the carrier before it turns VADJ on.\n"
             "- On 3P3VAUX and the carrier's own I2C bus, ahead of the hot-swap buffer.\n"
             "- WC low (10k): writable. Its image and how to write it: tools/fru_image.py, docs/FRU_EEPROM.md "
             "(a ZCU102 gives no VADJ to a module whose EEPROM is blank).", cols=46, dy=2 * G)
