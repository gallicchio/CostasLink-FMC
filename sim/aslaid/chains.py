#!/usr/bin/env python3
"""CostasLink-FMC's RF and LO sections, as laid, against the makers' reference circuits (CLAUDE_PCB.md section 14).

    python3 sim/aslaid/chains.py            ASLAID_PCB=... to read another board (sim/aslaid/rf_board.py makes one
                                            from the planned copper before the routing is done)

Each section runs from one active part's pin (or a jack) to the next, with 50 ohm ports at its ends. The board's
copper of its nets is extracted (extract.py: every track a line of its own width, gap and reference; every pad its
capacitance; every via its inductance; every passive its maker's measured file when there is one, else a model), and
compared with the same section built as the maker drew it: the maker's parts, no copper. The amplifiers' files were
measured on the makers' test boards with their chokes and blocks fitted (the PMA3-83LN+ file: "Unit soldered on
TB-830A+, no port extension"), so a section's absolute S21 counts the chokes twice; the DIFFERENCE between the
as-laid section and the reference is what this board's layout and part choices add, and that is what is gated:

    within 1 dB of the reference at 4.9 to 6.0 GHz and 2 dB from 3.9 to 7.2 (as cascade.py asks of the whole chain); no dip or peak of 3 dB the reference lacks;
    return loss at each 50 ohm end 10 dB or better at 4.9 to 6.0 GHz, and not both under 15 dB and more than 3 dB worse than the reference's (a reference of the
    makers' parts at no length can reach 27 dB by luck of their parasitics);
    the stretch from the RX jack to the first amplifier 18 dB or better, the TX jack's 12 dB: what returns there goes up the antenna's cable and comes back as an
    echo (sim/concept/cable_echo.py). The antenna jacks' blocks were 100 pF until 2026-12-29 and both stretches returned 10 to 13 dB. This file had said so and
    was no gate; then a track's end 0.1 mm beside another's axis had made it read -300 dB, and nobody read it at all.
    python3 sim/aslaid/chains.py          a gate (15 s): every section, then the old 100 pF planted at both jacks, which must be found

Writes out/chains.json and prints a table per section at 5.0, 5.5, 5.8, 6.0, 6.5 GHz.
"""
import contextlib
import io
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import circuit as C                                                     # noqa: E402
import devices as D                                                     # noqa: E402
import extract as X                                                     # noqa: E402
import paths as P                                                       # noqa: E402

F_ALL = np.arange(3.9e9, 7.2001e9, 0.05e9)
F_SHOW = [5.0e9, 5.5e9, 5.8e9, 6.0e9, 6.5e9]
BAND = (4.9e9, 6.0001e9)

# the makers' parts (their reference circuits: docs/research/APPLICATION_FACTS_RF.md)
VENDOR = {
    "L_LN_IN": ("18n", "L_0402", "LQG15HS18NJ02D"),     # PMA3-83LN+ L1: RF-IN to ground
    "L_LN_OUT": ("39n", "L_0402", "0402CS-39NXGLW"),    # PMA3-83LN+ L2: the bias choke
    "L_MP_OUT": ("33n", "L_0603", "0603CS-33NXJEU"),    # PMA3-83MP+ L1: the bias choke
    "C_BLOCK": ("100p", "C_0402", "GRM1555C1H101JA01D"),
    "C_MP_SH": ("0p3", "C_0402", "GQM1555C2DR30WB01D"),  # PMA3-83MP+ C3, C4: 0.3 pF at RF-IN and RF-OUT
}


def vz(key):
    v, fp, mpn = VENDOR[key]
    return D.part_z(key, v, fp, mpn=mpn)[0]


def pad(shunt1, series, shunt2):
    """a resistor pad, as a ladder"""
    return [("shunt", ours(shunt1)), ("series", ours(series)), ("shunt", ours(shunt2))]


def ours(ref):
    row = X.board()["bom"][ref]
    return D.part_z(ref, row[0], X.board()["fp"][ref][4], mpn=row[4])[0]


def plane_node(c):
    return lambda net, x, y, ref: P.plane_node(c, net, x, y, ref)


# name: (nets, [ports], reference ladder from the first port to the second: [("series"|"shunt", zf-maker)], loads)
# a port "SMA:Jxxx.1" is the jack's launch; a load is (pad, Z(f)) for a pin that is no 50 ohm port
AD8317_IN = lambda f: 1.0 / (1.0 / 110.0 + 1j * 2 * math.pi * f * 0.05e-12)     # its sheet, at 5.8 GHz (rev. D, table 1); 1 kohm and 0.5 pF had been assumed
SECTIONS = {
    "RX1 antenna jack to LNA": (
        ["RX_ANT", "RX_IN", "ST_LINE", "ST_SW"], ["SMA:J1350.1", "U810.2", "U780.4"],
        lambda: [("series", vz("C_BLOCK")), ("shunt", vz("L_LN_IN"))], []),
    "RX2 LNA to attenuator": (
        ["RX_L_OUT", "RX_A1"], ["U810.8", "U820.5"],
        lambda: [("shunt", vz("L_LN_OUT")), ("series", vz("C_BLOCK"))], []),
    "RX3 attenuator to gain stage": (
        ["RX_A2", "RX_G_IN"], ["U820.14", "U830.2"],
        lambda: [("series", vz("C_BLOCK")), ("shunt", vz("L_LN_IN"))], []),
    "RX4 gain stage to balun (and detector tap)": (
        ["RX_G_OUT", "RX_G_PAD", "RX_DEM", "RXDET_TAP", "RXDET_IN", "U840_HI"], ["U830.8", "T850.1"],
        lambda: [("shunt", vz("L_LN_OUT")), ("series", vz("C_BLOCK"))] + pad("R837", "R836", "R838"), [("U840.1", AD8317_IN)]),   # the 3 dB before the balun is meant
    "TX1 modulator to attenuator": (
        ["TX_MOD", "TX_A1"], ["U740.16", "U750.5"],
        lambda: [("series", vz("C_BLOCK"))], []),
    "TX2 attenuator to driver": (
        ["TX_A2", "TX_D_IN"], ["U750.14", "U760.2"],
        lambda: [("series", vz("C_BLOCK")), ("shunt", vz("L_LN_IN"))], []),
    "TX3 driver to power amplifier": (
        ["TX_D_OUT", "TX_P_IN"], ["U760.8", "U770.2"],
        lambda: [("shunt", vz("L_LN_OUT")), ("series", vz("C_BLOCK")), ("series", vz("C_BLOCK")),
                 ("shunt", vz("C_MP_SH"))], []),
    "TX4 power amplifier to antenna jack (and tap)": (
        ["TX_P_OUT", "TX_OUT", "TX_ANT", "TX_TAP", "TX_TAP_B"], ["U770.8", "SMA:J1300.1", "U780.2"],
        lambda: [("shunt", vz("L_MP_OUT")), ("shunt", vz("C_MP_SH")), ("series", vz("C_BLOCK"))], []),
    "TXDET switch to detector": (
        ["TXDET_SW", "TXDET_IN", "U790_HI"], ["U780.6"],
        None, [("U790.1", AD8317_IN)]),
    # (the synthesizer's + output to the mixer's - LO pin: gen/blocks2.synth)
    "LO RX: synthesizer + to demodulator LO-": (
        ["RFA_P_RX", "LO_RX_N"], ["U500.12", "U850.10"], lambda: [("series", ours("C515"))], []),
    "LO RX: synthesizer - to demodulator LO+": (
        ["RFA_N_RX", "LO_RX_P"], ["U500.13", "U850.9"], lambda: [("series", ours("C516"))], []),
    "LO TX: synthesizer + to modulator LO-": (
        ["RFA_P_TX", "LO_TX_N"], ["U520.12", "U740.4"], lambda: [("series", ours("C535"))], []),
    "LO TX: synthesizer - to modulator LO+": (
        ["RFA_N_TX", "LO_TX_P"], ["U520.13", "U740.3"], lambda: [("series", ours("C536"))], []),
}


# the least return loss a section's ends need, where it is not the general rule's
JACKS = {"RX1 antenna jack to LNA": 18.0, "TX4 power amplifier to antenna jack (and tap)": 12.0}
# A section argued elsewhere, with the numbers it may not fall under: (dB from the reference, return loss). The PA's input wants its maker's 0.3 pF: without it
# this stretch returns 19 dB, and the chain loses 1.1 dB at 5.8 GHz and 1.5 dB at 6.0 (2026-12-29; DESIGN_NOTES 17.11).
ARGUED = {"TX3 driver to power amplifier": (1.0, 8.0)}


def as_laid(name):
    import cascade as K                                                 # it imports this file: the jack's solved launch, from the jack to the line's start
    nets, ports, _, loads = SECTIONS[name]
    c = C.Circuit(name)
    if any(e.startswith("SMA:") for e in ports):
        K.clip_launches()                                               # the pad, its taper (a copper drawing) and the stub are in the solved block
    info = X.extract(c, nets, supply_node=plane_node(c))
    pad = info["pad"]
    for e in ports:
        if e.startswith("SMA:"):
            K.jack(c, e, K.line_start(info, e[4:].split(".")[0]))
        else:
            c.port(e, pad[e])
    for pin, zf in loads:
        c.z2(pad[pin], "0", zf)
    return c, info


def reference(name):
    nets, ports, ladder, _ = SECTIONS[name]
    c = C.Circuit(name + " (reference)")
    node = "A"
    c.port(ports[0], node)
    k = 0
    for kind, zf in ladder():
        if kind == "series":
            k += 1
            c.z2(node, "N%d" % k, zf)
            node = "N%d" % k
        else:
            c.z2(node, "0", zf)
    c.port(ports[1], node)
    return c


def sweep(c, src, dst):
    s21, s11 = [], []
    for f in F_ALL:
        V = c.drive_port(f, src)
        s21.append(V[c.ports[dst][0]])
        s11.append(V[c.ports[src][0]] - 1.0)
    return np.array(s21), np.array(s11)


def db(x):
    return 20 * np.log10(np.abs(x) + 1e-15)


def dips(d):
    """the largest local dip or peak in a curve of dB (a resonance's mark), against a straight line through its
    neighbours 0.5 GHz each side"""
    worst = 0.0
    n = int(round(0.5e9 / (F_ALL[1] - F_ALL[0])))
    for i in range(n, len(d) - n):
        base = (d[i - n] + d[i + n]) / 2
        worst = max(worst, abs(d[i] - base))
    return worst


def run(only=None, save=True):
    out = {}
    fails = []
    for name, (nets, ports, ladder, loads) in SECTIONS.items():
        if only and name not in only:
            continue
        try:
            c, info = as_laid(name)
        except KeyError as e:
            print("%s: not on this board yet (%s)" % (name, e))
            continue
        if len(ports) < 2 or ladder is None:
            # a tap or a detector feed: the level only
            src = ports[0]
            row = []
            for f in F_SHOW:
                V = c.drive_port(f, src)
                pin = loads[0][0]
                row.append(db(V[info["pad"][pin]]))
            print("%-46s level at %s: %s dB" % (name, loads[0][0], " ".join("%6.1f" % v for v in row)))
            out[name] = dict(level=[float(v) for v in row])
            continue
        a, b = ports[0], ports[1]
        s21, s11 = sweep(c, a, b)
        r = reference(name)
        r21, r11 = sweep(r, a, b)
        _, s22 = sweep(c, b, a)
        _, r22 = sweep(r, b, a)
        d = db(s21) - db(r21)
        band = (F_ALL >= BAND[0]) & (F_ALL <= BAND[1])
        worst_delta = float(np.max(np.abs(d)))
        new_dip = dips(db(s21)) - dips(db(r21))
        rl_in, rl_out = -db(s11), -db(s22)
        verdict = []
        worst_in, lo = float(np.max(np.abs(d[band]))), min(rl_in[band].min(), rl_out[band].min())
        far, need = ARGUED.get(name, (1.0, JACKS.get(name, 10.0)))
        if worst_in > far or worst_delta > 2.0:
            verdict.append("S21 %.1f dB from the reference in the band, %.1f over 3.9-7.2 GHz" % (worst_in, worst_delta))
        if new_dip > 3.0:
            verdict.append("a %.1f dB dip or peak the reference lacks" % new_dip)
        if lo < need:
            verdict.append("return loss %.1f / %.1f dB at 4.9-6.0 GHz, %.0f asked" % (rl_in[band].min(), rl_out[band].min(), need))
        worse = ((rl_in < np.minimum(-db(r11) - 3, 15)) | (rl_out < np.minimum(-db(r22) - 3, 15))) & band
        if worse.any() and name not in ARGUED:
            verdict.append("return loss under 15 dB and more than 3 dB worse than the reference's")
        print("%-46s %s -> %s  %s" % (name, a, b, ("PASS (argued: DESIGN_NOTES 17.11)" if name in ARGUED else "PASS") if not verdict else "FAIL: " + "; ".join(verdict)))
        for f in F_SHOW:
            i = int(np.argmin(np.abs(F_ALL - f)))
            print("    %.1f GHz  S21 %6.2f dB (ref %6.2f, delta %+5.2f)  RL in %5.1f out %5.1f (ref %5.1f / %5.1f)" % (
                f / 1e9, db(s21)[i], db(r21)[i], d[i], rl_in[i], rl_out[i], -db(r11)[i], -db(r22)[i]))
        out[name] = dict(f=F_ALL.tolist(), s21=db(s21).tolist(), ref_s21=db(r21).tolist(), rl_in=rl_in.tolist(),
                         rl_out=rl_out.tolist(), ref_rl_in=(-db(r11)).tolist(), ref_rl_out=(-db(r22)).tolist(),
                         verdict=verdict, parts=info["parts"])
        if verdict:
            fails.append(name)
    if save:
        os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
        out["_board"] = os.environ.get("ASLAID_PCB", "hardware/CostasLink-FMC.kicad_pcb")
        out["_launch"] = "the launch block of cascade.py (sim/field's solve)"
        json.dump(out, open(os.path.join(HERE, "out", "chains.json"), "w"), indent=0)
    print("chains: %d sections, %d fail%s" % (len([k for k in out if not k.startswith("_")]), len(fails),
                                             (": " + ", ".join(fails)) if fails else ""))
    return fails


def main():
    fails = run()
    bom = X.board()["bom"]
    keep = {r: bom[r] for r in ("C1350", "C1300")}
    for r in keep:
        bom[r] = ("100p",) + tuple(keep[r][1:4]) + ("GCM1555C1H101FA16D",) + tuple(keep[r][5:])
    with contextlib.redirect_stdout(io.StringIO()):                     # its lines would read as this board's to tools/final_checks.py
        found = run(set(JACKS), save=False)
    print("planted, 100 pF at both antenna jacks as until 2026-12-29: %s" % ("found at both" if set(found) == set(JACKS) else "not found"))
    bom.update(keep)
    if set(found) != set(JACKS):
        print("chains: FAIL: the check does not find the fault it was made a gate for")
        return 1
    print("chains: %s" % ("met: every section as its maker's circuit, both jacks matched" if not fails else "FAIL: " + ", ".join(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
