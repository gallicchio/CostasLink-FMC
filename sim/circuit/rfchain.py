#!/usr/bin/env python3
"""The receive and transmit chains as laid, cut open at every active part: available gain up to each pin (for the noise
sum) and the power that goes in and out of each part (for the levels). Used by rx_noise.py, rx_levels.py, tx_levels.py.

The copper, the passives and the amplifiers' S-parameters are sim/aslaid's (extract.py, devices.py, cascade.py: read
only); the arithmetic on them (available gain, Friis, delivered power) is this file's own. ASLAID_PCB names another
board; default hardware/CostasLink-FMC.kicad_pcb.
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "sim", "aslaid"))
sys.path.insert(0, os.path.join(ROOT, "gen"))
import cascade as K                                                     # noqa: E402
import circuit as C                                                     # noqa: E402
import devices as D                                                     # noqa: E402
import extract as X                                                     # noqa: E402
import paths as P                                                       # noqa: E402

# the receive chain's cuts: (name, pin or pair of pins, what is upstream of it)
RX_BLOCKS = [("U810", "U810.2", "U810.8"), ("U820", "U820.5", "U820.14"), ("U830", "U830.2", "U830.8")]


def rx(atten=0.0, upto=None):
    """The receive chain, the active parts before `upto` (a part's name; None: all of them) in place.
    -> (circuit, {pin: node})"""
    K.clip_launches()
    c = C.Circuit("RX")
    info = X.extract(c, K.RX_NETS, supply_node=lambda n, x, y, r: P.plane_node(c, n, x, y, r), skip_parts=())
    pad = info["pad"]
    K.jack(c, "RXANT", K.line_start(info, "J1350"))
    blocks = {"U810": K.LN, "U820": lambda f: D.pe43711_y(f, atten), "U830": K.LN}
    for name, a, b in RX_BLOCKS:
        if name == upto:
            break
        c.block((pad[a], pad[b]), blocks[name])
    c.block((pad["T850.1"], pad["T850.2"], pad["T850.3"]), D.balun_y)
    c.port("ST", pad["U780.4"])                                 # what the self-test tap's far end sees: 50 ohm
    c.z2(pad["U840.1"], "0", K.K.AD8317_IN)
    if upto is None:
        K.adl5380_load(c, pad["U850.22"], pad["U850.21"])
    return c, pad


def available(c, f, node, node2=None):
    """(available power gain from the RXANT port to `node` (or between two nodes), the impedance seen there)"""
    _, z0 = c.ports["RXANT"]
    V = c.drive_port(f, "RXANT")
    voc = V[node] - (V[node2] if node2 else 0.0)
    inj = {node: 1.0}
    if node2:
        inj[node2] = -1.0
    W = c.solve(f, inj)
    z = W[node] - (W[node2] if node2 else 0.0)
    return abs(voc) ** 2 / (8 * z.real) / (abs(2.0) ** 2 / (8 * z0)), z


def power_in(Yf, f, V, a, b, port):
    """watts going into port 0 or 1 of a two-port block between nodes a and b, for the solved voltages V (peak)"""
    v = np.array([V[a], V[b]])
    i = Yf(f) @ v
    return 0.5 * (v[port] * np.conj(i[port])).real


def rx_powers(f, atten=0.0):
    """dB from the jack's available power to: each part's input and output, and the demodulator's 50 ohm"""
    c, pad = rx(atten)
    V = c.drive_port(f, "RXANT")
    pav = abs(2.0) ** 2 / (8 * c.ports["RXANT"][1])
    out = {}
    for name, a, b in RX_BLOCKS:
        Yf = K.LN if name != "U820" else (lambda x: D.pe43711_y(x, atten))
        out[name + " in"] = 10 * math.log10(power_in(Yf, f, V, pad[a], pad[b], 0) / pav)
        out[name + " out"] = 10 * math.log10(-power_in(Yf, f, V, pad[a], pad[b], 1) / pav)
    vd = V[pad["U850.22"]] - V[pad["U850.21"]]
    out["U850 in"] = 10 * math.log10(abs(vd) ** 2 / (2 * D.ADL5380_RDIFF) / pav)
    return out


def tx_powers(f):
    """dB from the modulator's available power to each part of the transmitter's in and out, and to the jack"""
    K.clip_launches()
    c, info = K.tx_aslaid()
    pad = info["pad"]
    node, If = c.srcs["MOD"]
    V = c.solve(f, {node: If(f)})
    pav = 1.0 / (8 * D.adl5375_zout(f).real)
    out = {}
    for name, a, b, Yf in (("U750", "U750.5", "U750.14", K.DSA), ("U760", "U760.2", "U760.8", K.LN),
                           ("U770", "U770.2", "U770.8", K.MP)):
        out[name + " in"] = 10 * math.log10(power_in(Yf, f, V, pad[a], pad[b], 0) / pav)
        out[name + " out"] = 10 * math.log10(-power_in(Yf, f, V, pad[a], pad[b], 1) / pav)
    n, z0 = c.ports["TXANT"]
    out["jack"] = 10 * math.log10(abs(V[n]) ** 2 / (2 * z0) / pav)
    return out


if __name__ == "__main__":
    for f in (5.25e9, 5.75e9, 5.8e9):
        print("RX %.2f GHz" % (f / 1e9), {k: round(v, 2) for k, v in rx_powers(f).items()})
        print("TX %.2f GHz" % (f / 1e9), {k: round(v, 2) for k, v in tx_powers(f).items()})
