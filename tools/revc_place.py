#!/usr/bin/env python3
"""Places for rev C's new parts round rev B's copper, which does not move.

    <em python> tools/revc_place.py geo.json shapes.json OUT.json
        geo.json     tools/board_geometry.py's export of tools/revc_eco.py strip's board (page coordinates)
        shapes.json  tools/revc_eco.py shapes

CHIPS below says where each chip and connector is wanted and how far it may move; the rest is searched. A place is free
when the courtyard meets no other courtyard on its face (a through-hole part's on both), no pad comes nearer than 0.12 mm
to another net's copper on that face (0.25 to a 50 ohm line) or 0.2 mm to a hole, and everything stays 0.5 mm off the
edge. Among the free places, the one with the shortest sum of straight lines to what its pads join wins: a bypass
capacitor to the supply pin named for it in SERVES, others to the nearest pad of each net. Two passes more move each
passive again with everything else down. A plain ground stitching via in the way of a pad is
taken up (`kill` in OUT); the ECO stitches again at the end.
"""
import json
import math
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "gen"))
import floorplan as F                                                   # noqa: E402
import netclass as NC                                                   # noqa: E402

OX = OY = 25.0
RES = 0.05
X1 = F.TONGUE_X
T = F.TONGUE_X

# ref: (x, y, rotations allowed, faces, how far it may move)
ANY = (0, 90, 180, 270)
CHIPS = {
    # the jacks. The transmit/receive switch's three on the tongue's end, as J1300 stands on the front edge
    "J1616": (T, 20.25, (0,), "F", 0), "J1615": (T, 34.25, (0,), "F", 0), "J1617": (T, 48.25, (0,), "F", 0),
    "J650": (161.0, 20.0, (0,), "F", 0), "J670": (161.0, 48.5, (0,), "F", 0), "J350": (164.6, 33.6, (0,), "F", 0),
    "J1540": (177.5, 20.2, (0,), "F", 0), "J1550": (177.5, 48.3, (0,), "F", 0),
    # the switch, RFC to the edge, its block in the line
    "U1615": (T - 10.8, 34.575, (180,), "F", 0), "C1616": (T - 7.13, 34.25, (180, 0), "F", 0),
    "C1617": (T - 8.0, 20.25, (180, 0), "F", 0), "C1618": (T - 8.0, 48.25, (180, 0), "F", 0),
    # the station clock, front: the oscillator and its buffer
    "Y1510": (173.0, 33.9, (0,), "F", 0), "U1520": (179.8, 34.7, (270,), "F", 0),
    "C351": (199.5, 18.5, ANY, "B", 5),
    "U1500": (170.6, 24.6, ANY, "F", 3), "U1501": (171.0, 42.5, ANY, "F", 3),
    # the buffer's two pairs of blocks side by side under their pins, so that each pair leaves as a pair
    "C1524": (178.79, 37.75, (90, 270), "F", 0), "C1525": (179.81, 37.75, (90, 270), "F", 0),
    "C1526": (180.83, 37.75, (90, 270), "F", 0), "C1527": (181.85, 37.75, (90, 270), "F", 0),
    # back: the three flip-flops round the clock's end, the buffers toward what they drive
    "U1530": (180.5, 35.1, (180,), "B", 0), "R1532": (175.85, 34.75, (90, 270), "B", 0), "U1535": (170.6, 34.3, ANY, "B", 1.5),
    "U1545": (185.6, 23.4, ANY, "B", 1.2), "U1540": (187.2, 29.8, ANY, "B", 1.2),
    "U1550": (187.0, 41.4, ANY, "B", 1.2), "U1555": (185.6, 48.2, ANY, "B", 1.2),
    "U1541": (181.5, 30.0, ANY, "B", 4), "U1551": (181.5, 41.4, ANY, "B", 4),
    "U1529": (180.0, 29.5, ANY, "FB", 5), "U1538": (170.6, 39.5, ANY, "FB", 5),
    "U1568": (190.5, 20.4, ANY, "FB", 6), "U1573": (190.5, 48.2, ANY, "FB", 6),
    "U1630": (170.8, 18.2, ANY, "FB", 5), "U1631": (170.8, 49.5, ANY, "FB", 5),
    # the ANT jack's two taps, on the line between its block and the jack: the transmitter's sample north, the tone in south
    "R1721": (T - 5.7, 33.25, (90, 270), "F", 0), "R1720": (T - 5.7, 35.25, (90, 270), "F", 0),
    # north pocket, between the TX and ANT lines: the mixer, its LO pins to the south. South pocket: the tone's switch
    "U1720": (T - 6.2, 27.0, (180,), "F", 1.0), "U1683": (T - 5.6, 39.6, ANY, "F", 1.5),
    "U1721": (T - 12.5, 24.5, ANY, "B", 4), "U1693": (T - 14.5, 34.3, ANY, "B", 3), "U1692": (172.6, 39.5, ANY, "FB", 5),
    "R1528": (182.65, 33.9, (90, 270), "F", 0),                     # across the buffer's unused output, level with its pins
    "C1687": (T - 9.9, 38.9, (0, 180), "F", 1.5),                  # beside the switch's pin, lying: standing, it shut in the pin next to it
    "R1674": (T - 10.3, 37.9, (90, 270), "F", 1.6),                # upright, its ground end away from the line into the switch
    # the tone's gate and its supply, back
    "C1671": (T - 13.3, 39.75, (0, 180), "B", 0), "C1670": (T - 13.3, 41.25, (0, 180), "B", 0),      # one beside the other, before the gate's two inputs
    "U1670": (T - 9.0, 40.5, (0,), "B", 0), "U1660": (T - 17.0, 42.0, ANY, "B", 5),
    "U1682": (T - 16.0, 33.0, ANY, "FB", 9), "U1684": (T - 16.0, 36.0, ANY, "FB", 9), "U1681": (T - 16.0, 39.0, ANY, "FB", 9),
    "U1590": (T - 18.0, 28.0, ANY, "B", 6),
    "U1680": (157.1, 34.2, (90,), "F", 0), "C1681": (156.62, 31.75, (90, 270), "F", 0), "C1680": (157.1, 36.35, (90, 270), "F", 0),
    "C1682": (158.75, 32.5, (0, 180), "F", 0),
    # the reference multiplexers
    "U1603": (56.2, 16.3, ANY, "FB", 16), "U1601": (55.0, 19.5, ANY, "FB", 14), "U1602": (52.5, 16.5, ANY, "FB", 14),
    "U1606": (152.5, 50.5, ANY, "FB", 6), "U1604": (153.0, 53.0, ANY, "FB", 9), "U1605": (149.0, 53.0, ANY, "FB", 9),
    "U1600": (136.5, 50.0, ANY, "FB", 7), "U1607": (136.0, 45.5, ANY, "FB", 7),
    # transmit gates
    "U1612": (118.6, 6.2, ANY, "FB", 6), "U1611": (113.0, 6.5, ANY, "FB", 7), "U1610": (110.5, 6.5, ANY, "FB", 8),
    "U1620": (104.5, 27.5, ANY, "FB", 7), "U1621": (116.0, 27.0, ANY, "FB", 7),
    # OUT0 back to IN2
    "R1640": (41.6, 37.0, ANY, "FB", 5), "U1640": (43.0, 36.5, ANY, "FB", 7), "U1641": (45.0, 38.0, ANY, "FB", 9),
    # control
    "U1203": (150.0, 26.0, ANY, "FB", 40), "U1204": (178.0, 50.5, ANY, "FB", 9),
    "U1690": (153.0, 7.0, ANY, "B", 5), "U1691": (147.0, 62.0, ANY, "B", 5),
}
# a bypass capacitor's chip pin(s), nearest first
SERVES = {"C1500": ["U1500.1"], "C1505": ["U1500.9"], "C1506": ["U1500.10"], "C1502": ["U1500.7"], "C1508": ["U1501.2"],
          "C1510": ["Y1510.6"], "C1511": ["Y1510.6"], "C1520": ["U1520.5"], "C1521": ["U1520.5"], "C1529": ["U1529.5"],
          "C1530": ["U1530.8"], "C1535": ["U1535.8", "U1535.23"], "C1536": ["U1535.2", "U1535.6"], "C1537": ["U1535.14", "U1535.18"],
          "C1538": ["U1538.5"], "C1540": ["U1540.8"], "C1541": ["U1541.5"], "C1550": ["U1550.8"], "C1551": ["U1551.5"],
          "C1565": ["U1545.8", "U1545.23"], "C1566": ["U1545.2", "U1545.6"], "C1567": ["U1545.14", "U1545.18"], "C1568": ["U1568.5"],
          "C1570": ["U1555.8", "U1555.23"], "C1571": ["U1555.2", "U1555.6"], "C1572": ["U1555.14", "U1555.18"], "C1573": ["U1573.5"],
          "C1610": ["U1610.5"], "C1611": ["U1611.5"], "C1612": ["U1612.5"], "C1615": ["U1615.1"], "C1620": ["U1620.5"],
          "C1621": ["U1621.5"], "C1630": ["U1630.5"], "C1631": ["U1631.5"], "C1640": ["U1640.5"], "C1641": ["U1641.5"],
          "C1660": ["U1660.1"], "C1665": ["U1660.9"], "C1666": ["U1660.10"], "C1662": ["U1660.7"],
          "C1673": ["U1670.1", "U1670.32"], "C1674": ["U1670.16", "U1670.18"], "C1675": ["U1670.8", "U1670.9"],
          "C1590": ["U1590.1"], "C1595": ["U1590.9"], "C1596": ["U1590.10"], "C1592": ["U1590.7"], "C1683": ["U1682.5"], "C1685": ["U1684.5"],
          "C1684": ["U1681.5"], "C1725": ["U1720.6"], "C1726": ["U1720.7"], "C1727": ["U1720.6", "U1720.7"], "C1732": ["U1721.8"], "C1696": ["U1692.8"], "C1697": ["U1693.8"],
          "C1690": ["U1203.21"], "C1691": ["U1203.21"], "C1692": ["U1204.21"], "C1693": ["U1204.21"], "C1694": ["U1690.8"], "C1695": ["U1691.8"]}
for _k in range(1600, 1608):
    SERVES["C%d" % _k] = ["U%d.%s" % (_k, "5" if _k == 1600 else "8")]
# a part on a line between far ends: the pad that must be near, and what may be far (weight)
NEAR = {"R1530": ["U1530.7"], "R1531": ["U1530.6"], "R1540": ["U1540.7"], "R1541": ["U1540.6"], "R1542": ["U1545.21"], "R1550": ["U1550.7"], "R1551": ["U1550.6"], "R1552": ["U1555.21"], "C1721": ["U1720.15"], "C1722": ["U1720.14"], "C1723": ["U1720.2"], "C1724": ["U1720.3"], "R1722": ["U1670.29"], "R1723": ["U1670.28"],
        "R1725": ["U1720.11"], "R1726": ["U1720.10"], "C1728": ["U1720.11"], "C1729": ["U1720.10"], "R1724": ["U1720.8"], "R1730": ["U1720.5"],
        "R1729": ["U1720.1"], "C1730": ["U1721.4"], "C1731": ["U1721.5"], "C1687": ["U1683.2"], "C1720": ["R1720.2"], "FB1590": ["C1590.1"], "R106": ["U1682.1"],
        "FB1510": ["C1510.1"], "R1515": ["U1520.6"], "R1507": ["U1501.7"], "C1507": ["U1501.7"], "C1672": ["U1670.4"], "R1671": ["U1670.30"], "R1670": ["U1670.31"],
        "R1602": ["U1600.4"], "R1601": ["U1600.4"], "R1522": ["C1523.1"], "R1543": ["U1541.2"], "R1553": ["U1551.2"], "R1633": ["R1042.1"],
        "R1632": ["R1633.1"], "R1643": ["R1022.1"], "R1511": ["U1501.6"], "R1512": ["U1501.5"], "R1510": ["U1501.3"], "C1524": ["U1520.9"],
        "C1525": ["U1520.10"], "R1580": ["U1535.3"], "R1581": ["U1535.5"], "R1582": ["U1535.13"], "R1390": ["U1301.2"], "R1391": ["U1301.2"],
        "R1505": ["U1204.7"], "R1665": ["U1204.8"], "R1501": ["U1500.3"], "R1661": ["U1660.3"], "R105": ["R101.1"], "R408": ["U400.9"],
        "R409": ["U400.15"], "R1610": ["U1610.2"], "R796": ["U795.2"], "R1611": ["U740.1"], "R1642": ["U1641.2"], "R1600": ["U1600.1"],
        "C1523": ["U1520.3"], "R1523": ["U1520.3"], "R1513": ["U1501.6"], "R1514": ["U1501.5"], "R1545": ["U1540.1"], "R1546": ["U1540.1"],
        "R1544": ["U1540.1"], "R1554": ["U1550.1"], "R1555": ["U1550.1"], "R1556": ["U1550.1"], "R1576": ["U1555.3"], "R1577": ["U1555.5"],
        "R1578": ["U1555.13"], "R410": ["U402.15"], "R411": ["U402.14"], "R412": ["U402.13"], "R413": ["U402.12"], "R414": ["U402.11"],
        "R415": ["U402.10"], "R416": ["U402.9"], "R417": ["U402.7"], "R418": ["U403.6"], "R419": ["U403.4"],
        "R1524": ["U1550.3"], "R1525": ["U1550.4"], "C1526": ["U1520.11"], "C1527": ["U1520.12"], "FB1500": ["C1500.1"], "FB1660": ["C1660.1"]}
SAME_FACE = {"C1720", "C1721", "C1722", "C1723", "C1724", "C1725", "C1726", "C1728", "C1729", "R1725", "R1726", "C1687", "C1676", "R1672", "R1673", "R1670", "R1674", "C1511", "C1520", "R1515", "C1615", "C1524", "C1525", "R1528"}
TH_ROOM = 0.8
ORDER_LAST = re.compile(r"^R(1543|1553|1632)$")

geo = json.load(open(sys.argv[1]))
shp = json.load(open(sys.argv[2]))
W, H = int(X1 / RES) + 1, int(F.W / RES) + 1
nets = {}


def nid(n):
    return nets.setdefault(n, len(nets) + 1)


GND = nid("GND")
own = {s: np.zeros((H, W), np.int32) for s in "FB"}                     # 0 free, a net's number, -1 no net may
crt = {s: np.zeros((H, W), bool) for s in "FB"}


def rect(x0, y0, x1, y1):
    return slice(max(0, int(math.floor(y0 / RES))), max(0, int(math.ceil(y1 / RES)))), \
        slice(max(0, int(math.floor(x0 / RES))), max(0, int(math.ceil(x1 / RES))))


def stamp(side, n, mask, sl):
    a = own[side][sl]
    b = a.copy()
    b[mask & (a == 0)] = n
    b[mask & (a != 0) & (a != n)] = -1
    own[side][sl] = b


def stamp_item(side, n, it, grow):
    t, p = it["t"], it["p"]
    if t == "seg":
        xs, ys, r = (p[0] - OX, p[2] - OX), (p[1] - OY, p[3] - OY), p[4] / 2 + grow
    elif t == "circ":
        xs, ys, r = (p[0] - OX,) * 2, (p[1] - OY,) * 2, p[2] + grow
    else:
        xs, ys, r = [q[0] - OX for q in p], [q[1] - OY for q in p], grow
    sl = rect(min(xs) - r, min(ys) - r, max(xs) + r, max(ys) + r)
    h, w = own[side][sl].shape
    if not h or not w:
        return
    gx = (np.arange(w) + sl[1].start) * RES
    gy = ((np.arange(h) + sl[0].start) * RES)[:, None]
    if t == "poly":
        im = Image.new("1", (w, h), 0)
        d = ImageDraw.Draw(im)
        q = [((x / RES) - sl[1].start, (y / RES) - sl[0].start) for x, y in zip(xs, ys)]
        d.polygon(q, fill=1)
        if grow:
            d.line(q + q[:1], fill=1, width=max(1, int(round(2 * grow / RES))))
        m = np.array(im, bool)
    else:
        dx, dy = xs[1] - xs[0], ys[1] - ys[0]
        L2 = dx * dx + dy * dy
        u = np.clip(((gx - xs[0]) * dx + (gy - ys[0]) * dy) / L2, 0, 1) if L2 > 0 else 0.0
        m = (gx - xs[0] - u * dx) ** 2 + (gy - ys[0] - u * dy) ** 2 <= r * r
    stamp(side, n, m, sl)


# a plain stitching via: on no ground pad and no ground track's end, and not in a 50 ohm line's fence. The ECO may take it up
_g = [i for i in geo["items"] if i["n"] == "GND" and not i.get("via") and i["l"] in ("F.Cu", "B.Cu")]
_ge = np.array([q for i in _g if i["t"] == "seg" for q in ((i["p"][0], i["p"][1]), (i["p"][2], i["p"][3]))])
_gp = np.array([(min(q[0] for q in i["p"]), min(q[1] for q in i["p"]), max(q[0] for q in i["p"]), max(q[1] for q in i["p"]))
                for i in _g if i["t"] == "poly"])
_rf = np.array([i["p"][:4] for i in geo["items"] if i["t"] == "seg" and i["l"] == "F.Cu" and i["n"] in NC.RF_NETS | {"INJ_LINE"}])


def stitch(x, y):
    if (np.hypot(_ge[:, 0] - x, _ge[:, 1] - y) < 0.3).any():
        return False
    if ((_gp[:, 0] - .1 < x) & (x < _gp[:, 2] + .1) & (_gp[:, 1] - .1 < y) & (y < _gp[:, 3] + .1)).any():
        return False
    d = _rf[:, 2:4] - _rf[:, :2]
    u = np.clip(((x - _rf[:, 0]) * d[:, 0] + (y - _rf[:, 1]) * d[:, 1]) / np.maximum((d ** 2).sum(1), 1e-9), 0, 1)
    return (np.hypot(_rf[:, 0] + u * d[:, 0] - x, _rf[:, 1] + u * d[:, 1] - y) > 1.3).all()


padpos = {}                                                             # net -> [(x, y, "REF.PIN")]
pinpos = {}
freed = []
for it in geo["items"]:
    L = it["l"]
    if "ref" in it:
        xs = [q[0] - OX for q in it["p"]]
        ys = [q[1] - OY for q in it["p"]]
        q = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        if it["ref"] not in pinpos:
            pinpos[it["ref"]] = q
            padpos.setdefault(it["n"], []).append(q + (it["ref"],))
    if L not in ("F.Cu", "B.Cu"):
        continue
    if it.get("via") and it["n"] == "GND" and stitch(it["p"][0], it["p"][1]):
        if L == "F.Cu":
            freed.append((it["p"][0] - OX, it["p"][1] - OY))
        continue
    stamp_item(L[0], nid(it["n"]), it, 0.25 if (it["n"] in NC.RF_NETS or it["n"] == "INJ_LINE") else 0.135)
for h in geo["holes"]:
    if h[4] != "via":
        for s in "FB":
            stamp_item(s, nid(h[3] or "?"), {"t": "circ", "p": [h[0], h[1], h[2]]}, 0.2)
for s in "FB":                                                          # the edge
    ok = np.zeros((H, W), bool)
    ok[rect(0.5, 0.5, F.L - 0.5, F.W - 0.5)] = True
    ok[rect(F.L - 1, F.TONGUE_Y[0] + 0.5, T - 0.5, F.TONGUE_Y[1] - 0.5)] = True
    own[s][~ok] = -1
for p in json.load(open(sys.argv[1] + ".courts")):                      # the parts that stay
    a, b, c, d = p["box"]
    crt[p["s"]][rect(a + .02, b + .02, c - .02, d - .02)] = True
    if p["th"]:                                                         # its pins on the other face, and room for the iron
        for a, b, c, d in p["pads"]:
            crt["B" if p["s"] == "F" else "F"][rect(a - TH_ROOM, b - TH_ROOM, c + TH_ROOM, d + TH_ROOM)] = True
for (x, y) in F.HOLES_TONGUE:
    for s in "FB":
        crt[s][rect(x - 3.1, y - 3.1, x + 3.1, y + 3.1)] = True
        own[s][rect(x - 3.1, y - 3.1, x + 3.1, y + 3.1)] = -1
for a, b, c, d in F.REVC_KEEP:                                          # the switch's 50 ohm lines
    crt["F"][rect(a, b, c, d)] = True

# May a pad be reached? The router's own rule (tools/multi_route.cpp): a track 0.10 wide on the face, and a via
# where no layer has another net. `nopass` and `novia` hold the copper that stays; the new parts' pads are looked up.
MG = 0.012
nopass = {s: np.zeros((H, W), np.int32) for s in "FB"}
own.update(TF=nopass["F"], TB=nopass["B"], V=np.zeros((H, W), np.int32))
for it in geo["items"]:
    e = 0.11 if (it["n"] in NC.RF_NETS or it["n"] == "INJ_LINE") else 0.0
    if it.get("zone"):
        continue                                                        # a pour gives way
    if it["l"] in ("F.Cu", "B.Cu"):
        stamp_item("T" + it["l"][0], nid(it["n"]), it, 0.05 + 0.10 + MG + e)
    if it["l"] in ("F.Cu", "In2.Cu", "In4.Cu", "In5.Cu", "B.Cu"):
        stamp_item("V", nid(it["n"]), it, 0.225 + 0.10 + MG + e)
for h in geo["holes"]:
    for s in ("TF", "TB") if h[4] != "via" else ():
        stamp_item(s, nid(h[3] or "?"), {"t": "circ", "p": [h[0], h[1], h[2]]}, 0.05 + 0.2 + MG)
    stamp_item("V", nid(h[3] or "?"), {"t": "circ", "p": [h[0], h[1], h[2]]}, 0.225 + 0.2 + MG)
VIA_CELLS = 40                                                          # 0.1 mm2 of places for a via: a few to choose among
newpads = {}                                                            # ref -> [(face or "FB", x0, y0, x1, y1, net number)]


def pads_at(ref, side, rot, x, y):
    return [("FB" if t else side, x + a, y + b, x + c, y + d, nid(shp[ref]["pins"].get(num) or "nc:%s.%s" % (ref, num)))
            for num, px, py, a, b, c, d, t in shp[ref]["geo"][side + str(rot)]["pads"]]


# lines that stay on the top, or go to the part beside them: no via asked for
NOVIA = set(NC.RF_NETS) | {"INJ_LINE", "INJ_ST", "INJ_C", "ANT_CAL", "MON_TAP", "MON_LO", "MON_INN", "MON_LON", "TONE_ANT", "TR_C", "TR_T", "TR_R", "TR_ANT_JACK", "TR_TX_JACK", "TR_RX_JACK"}
EASY = {nid(q) for q in NOVIA}


def reached(n, face, box, others, r=3.5, strict=False):
    """From the pad `box` of net n on `face`: does a track get to the net's own copper, out of the window, or to VIA_CELLS places for a via?
    strict: only a via or the net's own copper counts. Over the transmit bus, which fills the back, a track leaves the window and is still on one layer
    (2026-12-26: two multiplexers stood there and their lines could not cross)."""
    from scipy.ndimage import label
    x0, y0, x1, y1 = box
    sl = rect(x0 - r, y0 - r, x1 + r, y1 + r)
    t, v = own["T" + face][sl], own["V"][sl]
    free, via = (t == 0) | (t == n), (v == 0) | (v == n)
    oy, ox = sl[0].start, sl[1].start
    for f, a, b, c, d, m in others:
        if m == n or c < x0 - r - 1 or a > x1 + r + 1 or d < y0 - r - 1 or b > y1 + r + 1:
            continue
        for grid, g in ((free, 0.162), (via, 0.337)) if face in f else ((via, 0.337),):
            grid[max(0, int(math.ceil((b - g) / RES)) - oy):max(0, int((d + g) / RES) + 1 - oy),
                 max(0, int(math.ceil((a - g) / RES)) - ox):max(0, int((c + g) / RES) + 1 - ox)] = False
    lab, _ = label(free, np.ones((3, 3)))
    q = lab[max(0, int(math.ceil((y0 + .05) / RES)) - oy):int((y1 - .05) / RES) + 1 - oy, max(0, int(math.ceil((x0 + .05) / RES)) - ox):int((x1 - .05) / RES) + 1 - ox]
    ks = [k for k in np.unique(q) if k]
    if not ks:
        return False
    m = np.isin(lab, ks)
    own_ = (t == n) & m
    own_[max(0, int((y0 - .3) / RES) - oy):int((y1 + .3) / RES) + 1 - oy, max(0, int((x0 - .3) / RES) - ox):int((x1 + .3) / RES) + 1 - ox] = False
    if own_.any() or (m & via).sum() >= VIA_CELLS:
        return True
    return not strict and bool(m[0].any() or m[-1].any() or m[:, 0].any() or m[:, -1].any())


def others(but=None):
    return [q for r, v in newpads.items() if r != but for q in v]


NEEDS = {n for q in shp.values() for n in q["pins"].values() if n and n != "GND"}
oldpads = [(i["ref"], i["n"], i["l"][0], (min(q[0] for q in i["p"]) - OX, min(q[1] for q in i["p"]) - OY, max(q[0] for q in i["p"]) - OX, max(q[1] for q in i["p"]) - OY))
           for i in geo["items"] if "ref" in i and i["t"] == "poly" and i["l"] in ("F.Cu", "B.Cu") and i["n"] in NEEDS]
_lone = {}
for q in oldpads:
    _lone.setdefault(q[1], []).append(q)
oldpads = [q for q in oldpads if not ((own["T" + q[2]] == nid(q[1])).sum() > 40 * (q[3][2] - q[3][0] + .4) * (q[3][3] - q[3][1] + .4) / RES ** 2)]
hopeless = [q for q in oldpads if not reached(nid(q[1]), q[2], q[3], [])]
if hopeless:
    print("rev B's own copper walls in: " + " ".join("%s (%s)" % q[:2] for q in hopeless))
oldpads = [q for q in oldpads if q not in hopeless]


def shut(ref, side, rot, x, y):
    """Does this place wall in one of the part's own pads, or one near it?"""
    me = pads_at(ref, side, rot, x, y)
    ot = others(ref)
    nc = {nid("nc:%s.%s" % (ref, num)) for num in {p[0] for p in shp[ref]["geo"][side + str(rot)]["pads"]} if not shp[ref]["pins"].get(num)}
    al = ot + me
    for f, a, b, c, d, n in me:
        if n != GND and n not in EASY and n not in nc and len(f) == 1 and not reached(n, f, (a, b, c, d), al, 2.0, True):
            return True
    bx = (min(q[1] for q in me) - 1.2, min(q[2] for q in me) - 1.2, max(q[3] for q in me) + 1.2, max(q[4] for q in me) + 1.2)
    near = lambda a, b, c, d: a < bx[2] and c > bx[0] and b < bx[3] and d > bx[1]
    for f, a, b, c, d, n in ot:
        if n != GND and near(a, b, c, d) and any(reached(n, s, (a, b, c, d), ot) for s in f) and not any(reached(n, s, (a, b, c, d), al) for s in f):
            return True
    for r, n, s, q in oldpads:
        if near(*q) and reached(nid(n), s, q, ot) and not reached(nid(n), s, q, al):
            return True
    return False


place = {}


def air(ref):
    """Room kept round a part's courtyard, for tracks and vias: a chip that may move, and a small part that is not a bypass and serves no pin."""
    if ref in CHIPS:
        return 0.25 if CHIPS[ref][4] else -0.03
    if re.match(r"R41\d$|R1501$|R1505$|R1661$|R1665$", ref):             # levels and selects, tied to a pin only to be near it
        return 0.3
    return 0.3 if ref not in SERVES and ref not in NEAR and ref not in SAME_FACE else -0.03


def fits(ref, side, rot, x, y, ignore_keep=False):
    g = shp[ref]["geo"][side + str(rot)]
    th = any(p[7] for p in g["pads"])
    a, b, c, d = g["box"]
    e0 = air(ref)
    if x + c > T + 0.01 and "EndLaunch" not in shp[ref]["fp"]:
        return False
    if not ignore_keep and crt[side][rect(x + a - e0, y + b - e0, x + c + e0, y + d + e0)].any():
        return False
    for num, px, py, a, b, c, d, t in g["pads"]:
        n = nid(shp[ref]["pins"].get(num) or "nc:%s.%s" % (ref, num))
        for s in ("FB" if t else side):
            e = 0.08 if shp[ref]["pins"].get(num) in NC.RF_NETS else 0.0
            v = own[s][rect(x + a - e, y + b - e, x + c + e, y + d + e)]
            if ((v != 0) & (v != n)).any():
                return False
    return True


def put(ref, side, rot, x, y, sign=1):
    g = shp[ref]["geo"][side + str(rot)]
    th = any(p[7] for p in g["pads"])
    a, b, c, d = g["box"]
    crt[side][rect(x + a + .03, y + b + .03, x + c - .03, y + d - .03)] = sign > 0
    if th:
        r = TH_ROOM
        for num, px, py, a, b, c, d, t in g["pads"]:
            crt["B" if side == "F" else "F"][rect(x + a - r, y + b - r, x + c + r, y + d + r)] = sign > 0
    if sign > 0:
        newpads[ref] = pads_at(ref, side, rot, x, y)
        place[ref] = dict(x=round(x, 3), y=round(y, 3), rot=rot, side=side)
        for num, px, py, *_ in g["pads"]:
            pinpos[ref + "." + num] = (x + px, y + py)
            padpos.setdefault(shp[ref]["pins"].get(num) or "", []).append((x + px, y + py, ref + "." + num))
    else:
        del place[ref], newpads[ref]
        for num, px, py, *_ in g["pads"]:
            n = shp[ref]["pins"].get(num) or ""
            padpos[n] = [q for q in padpos[n] if not q[2].startswith(ref + ".")]


SUP = set(json.load(open(os.path.join(ROOT, "build", "board_input.json")))["supplies"]) | {"GND", ""}


def targets(ref):
    """[(pad, [points], weight)]"""
    out = []
    pins = shp[ref]["pins"]
    if ref in SERVES:
        pp = [pinpos[q] for q in SERVES[ref] if q in pinpos]
        k = next(k for k, n in pins.items() if n and n != "GND")
        return [(k, pp, 3.0)] if pp else []
    near = NEAR.get(ref, [])
    for q in near:
        if q in pinpos:
            n = next((n for x, y, r in [] for n in ()), None)
            for k, net in pins.items():
                if net and any(r == q for _, _, r in padpos.get(net, [])):
                    out.append((k, [pinpos[q]], 4.0))
                    break
    for k, n in pins.items():
        if n and n not in SUP:
            pp = [(x, y) for x, y, r in padpos.get(n, []) if not r.startswith(ref + ".")]
            if pp:
                out.append((k, pp, 0.05 if near else 1.0))
    return out


def cost(ref, side, rot, x, y, tg):
    g = shp[ref]["geo"][side + str(rot)]
    pos = {}
    for num, px, py, *_ in g["pads"]:
        pos.setdefault(num, (x + px, y + py))
    c = 0.0
    for k, pp, w in tg:
        px, py = pos[k]
        c += w * min(math.hypot(px - a, py - b) for a, b in pp)
    return c


def search(ref, x0, y0, rots, sides, r, step=0.25, tie=0.02):
    tg = targets(ref)
    best = None
    cand = []
    n = int(r / step)
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            d = math.hypot(i, j) * step
            if d <= r + 1e-9:
                x, y = x0 + i * step, y0 + j * step
                for s in sides:
                    for rot in rots:
                        cand.append((cost(ref, s, rot, x, y, tg) + tie * d + (0.4 if tg and ref in SERVES and s == "B" and len(sides) > 1 and
                                     pin_face(SERVES[ref][0]) == "F" else 0) + (0.4 if ref in SERVES and s == "F" and len(sides) > 1 and
                                     pin_face(SERVES[ref][0]) == "B" else 0), s, rot, x, y))
    cand.sort()
    for c, s, rot, x, y in cand:
        if fits(ref, s, rot, x, y) and not ((ref not in CHIPS or CHIPS[ref][4]) and shut(ref, s, rot, x, y)):
            return c, s, rot, x, y
    return None


def pin_face(q):
    r = q.split(".")[0]
    return place[r]["side"] if r in place else "F"


def passive(ref):
    tg = targets(ref)
    if not tg:
        return None
    k, pp, w = max(tg, key=lambda t: t[2])
    if ref in SERVES or ref in NEAR:
        x0, y0 = pp[0]
    else:
        fresh = [t for t in tg]
        x0 = sum(t[1][0][0] for t in fresh) / len(fresh)
        y0 = sum(t[1][0][1] for t in fresh) / len(fresh)
        a = min(((math.hypot(p[0] - q[0], p[1] - q[1]), p) for t in tg for p in t[1] for u in tg if u is not t for q in u[1]), default=None)
        x0, y0 = a[1] if a else tg[0][1][0]
    sides = "FB"
    if ref in SAME_FACE:
        sides = pin_face((SERVES.get(ref) or NEAR.get(ref) or ["Y1510.4" if ref == "XX" else "U1520.15"])[0])
    for r in (3.0, 6.0, 12.0, 20.0):
        b = search(ref, x0, y0, ANY, sides, r)
        if b:
            return b
    return None


bad = []
for ref, (x, y, rots, sides, r) in CHIPS.items():
    if r == 0:
        s = sides[0]
        rr = min(rots, key=lambda q: cost(ref, s, q, x, y, targets(ref)))
        if not fits(ref, s, rr, x, y, ignore_keep=True) and "EndLaunch" not in shp[ref]["fp"]:
            bad.append(ref + " (fixed place not free)")
        put(ref, s, rr, x, y)
# the rest of the chips twice: the first pass knows only the fixed ones, the second everything
loose = [q for q in CHIPS if CHIPS[q][4]]
for turn in range(3):
    for ref in loose:
        x, y, rots, sides, r = CHIPS[ref]
        if ref in place:
            q = place[ref]
            put(ref, q["side"], q["rot"], q["x"], q["y"], -1)
        b = search(ref, x, y, rots, sides, r, step=0.2 if r < 10 else 0.5, tie=0.4)
        if b:
            put(ref, *b[1:])
        elif turn == 2:
            bad.append(ref)
two = [q for q in shp if q not in CHIPS]
two.sort(key=lambda q: (0 if q in SERVES and "0402" not in shp[q]["fp"] else 0.5 if q in SERVES else 0.4 if q == "R1515" else 1 if q in NEAR else 2, q))
for turn in range(4):
    for ref in two:
        if ref in place:
            q = place[ref]
            put(ref, q["side"], q["rot"], q["x"], q["y"], -1)
        b = passive(ref)
        if b:
            put(ref, *b[1:])
        elif turn == 3:
            bad.append(ref)
far = []
for ref in two:
    if ref in place:
        q = place[ref]
        for k, pp, w in targets(ref):
            if w >= 1:
                d = cost(ref, q["side"], q["rot"], q["x"], q["y"], [(k, pp, 1.0)])
                if d > 3.5:
                    far.append((round(d, 1), ref, k))
print("placed %d of %d; without a place: %s" % (len(place), len(shp), " ".join(bad) or "none"))
LEFT_OUT = sorted(set(shp) - set(place))
al = others()
print("walled in: " + (" ".join(["%s.%s" % (r, F_) for r, v in newpads.items() for F_, a, b, c, d, n in v if n != GND and r not in CHIPS and not any(reached(n, s, (a, b, c, d), al) for s in F_)] +
                                ["%s (%s)" % (r, n) for r, n, s, q in oldpads if not reached(nid(n), s, q, al)]) or "none"))
print("over 3.5 mm from what they serve: " + " ".join("%s.%s %.1f" % (r, k, d) for d, r, k in sorted(far, reverse=True)))
for ref in loose:
    q = place.get(ref)
    if q:
        print("   %-6s %s (%.2f, %.2f) %d  wanted (%.1f, %.1f)" % (ref, q["side"], q["x"], q["y"], q["rot"], *CHIPS[ref][:2]))
# the stitching vias under the new pads
kill = []
for vx, vy in freed:
    hit = False
    for ref, q in place.items():
        for num, px, py, a, b, c, d, t in shp[ref]["geo"][q["side"] + str(q["rot"])]["pads"]:
            if shp[ref]["pins"].get(num) == "GND" and not t:
                continue
            g = 0.225 + 0.12
            if q["x"] + a - g < vx < q["x"] + c + g and q["y"] + b - g < vy < q["y"] + d + g:
                hit = True
    if hit:
        kill.append((vx, vy))
json.dump({"place": place, "kill": kill}, open(sys.argv[3], "w"), indent=0)
print("stitching vias to take up: %d" % len(kill))
if LEFT_OUT:
    sys.exit("no place for " + " ".join(LEFT_OUT))
