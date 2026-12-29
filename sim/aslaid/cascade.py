#!/usr/bin/env python3
"""The receive and transmit chains whole, as laid and as the makers drew them, each with the amplifiers' measured
S-parameters (sim/aslaid/devices.py): the gain the board's copper and part choices cost or add, and where in frequency.

    python3 sim/aslaid/cascade.py          ASLAID_PCB=... for another board

Receive: the antenna jack to the ADL5380's RF input (50 ohm differential and 0.25 pF a pin), through the bias tee and
the self-test tap, the PMA3-83LN+, the PE43711 at 0 dB, the second PMA3-83LN+, the detector tap, the HHM1907 balun and
the two 1.5 pF blocks. Transmit: the ADL5375's output (its datasheet's return loss as a source impedance) to the
antenna jack, through the PE43711, the PMA3-83LN+ driver, the PMA3-83MP+ and the detector tap.

The amplifiers' files were measured on the makers' test boards, chokes and blocks fitted, so both the as-laid chain
and the reference count the chokes twice; the difference between the two is the board's. The jack's launch is one
block in both (sim/field/launch.py's solve; the older sim/launch/endlaunch.py's, or rev A's lumped launch, without it), so it cancels in the
difference and is reported on its own.

The reference has, before each stage, a matched 50 ohm line as long as the board's pin-to-pin run (0.034 dB/mm at
5.8 GHz: that loss no layout avoids); "at_pins" in out/cascade.json is the same with no lines.
Gate (CLAUDE_PCB.md section 14): the as-laid chain within 1 dB of the reference at 4.9-6.0 GHz, within 2 dB across
3.9-7.2 GHz, and no dip of 3 dB the reference lacks.
"""
import glob
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
import circuit as C                                                     # noqa: E402
import devices as D                                                     # noqa: E402
import extract as X                                                     # noqa: E402
import paths as P                                                       # noqa: E402
import chains as K                                                      # noqa: E402
import launch_geom as LG                                                # noqa: E402

F_ALL = np.arange(3.9e9, 7.2001e9, 0.05e9)
F_SHOW = [5.0e9, 5.5e9, 5.8e9, 6.0e9, 6.5e9]
# the amplifiers without their test boards' shunt parts: each chain then has its own (devices.two_port_y_bare)
LN = lambda f: D.two_port_y_bare("pma3_83ln", f)                        # noqa: E731
MP = lambda f: D.two_port_y_bare("pma3_83mp", f)                        # noqa: E731
DSA = lambda f: D.pe43711_y(f, 0.0)                                     # noqa: E731

RX_NETS = ["RX_ANT", "RX_IN", "ST_LINE", "ST_SW", "RX_L_OUT", "RX_A1", "RX_A2", "RX_G_IN", "RX_G_OUT", "RX_G_PAD", "RX_DEM",
           "RXDET_TAP", "RXDET_IN", "U840_HI", "BAL_1", "BAL_2", "DEM_RFP", "DEM_RFN"]
TX_NETS = ["TX_MOD", "TX_A1", "TX_A2", "TX_D_IN", "TX_D_OUT", "TX_P_IN", "TX_P_OUT", "TX_OUT", "TX_ANT", "TX_TAP",
           "TX_TAP_B"]


# ---- the jack's launch: the solved end-launch block, or rev A's lumped one --------------------------------------
_EL = None
# The solved block's line port stands 8.4 mm from the board's edge (sim/field/launch.py's window reaches 9.0 mm and
# sim/field/model.py puts a line port 0.6 mm inside it), and this circuit joins the block at the stub's end, 4.8 mm
# from the edge (line_start). The 3.6 mm of plain line between the two were in the block and in the extraction both
# until 2026-12-28 (found by sim/field/chain_check.py's author: receive front at 5.8 GHz -0.79 dB with them twice,
# -0.68 dB once). They come off the block's line side in launch_block(), without loss as the solve is, at the
# field model's own phase constant (sim/field/chain_check_result.json, line_10mm, field_70: the kept solve's mesh).
LAUNCH_PORT_MM, LAUNCH_EEFF = 8.4, 3.157


def launch_block():
    """(Y(f) of the 2-port coax -> line, a description). The launch as it is on the board, In1's strip at the edge
    included, on the finer mesh and in true 50 ohm (sim/field/launch.py keep, 2026-12-24); without that file the best of
    the older sim/launch/el_*.npz by worst |S11| 4.9-6.0 GHz, whose dB are too good."""
    global _EL
    kept = os.path.join(ROOT, "sim", "field", "launch_solved.npz")
    if _EL is None and os.path.exists(kept) and LG.STRIP_TO:
        d = np.load(kept)
        core = (d["f"] >= 4.9e9) & (d["f"] <= 6.0e9)
        _EL = (float(20 * np.log10(np.abs(d["strip_s11"][core])).max()), kept, d["f"], d["strip_s11"], d["strip_s21"])
    if _EL is None:
        best = None
        for path in glob.glob(os.path.join(ROOT, "sim", "launch", "el_*.npz")):
            d = np.load(path)
            f, s11, s21 = d["f"], d["s11"], d["s21"]
            core = (f >= 4.9e9) & (f <= 6.0e9)
            w = float(20 * np.log10(np.abs(s11[core])).max())
            if best is None or w < best[0]:
                best = (w, path, f, s11, s21)
        _EL = best
    if _EL is None:
        return None, "rev A's lumped launch (no end-launch solve yet)"
    w, path, f, s11, s21 = _EL
    twice = LAUNCH_PORT_MM - (LG.PAD_LEN + LG.TAPER + LG.STUB) if path == kept else 0.0     # mm of line to take off

    def Y(x):
        a = complex(np.interp(x, f, s11.real), np.interp(x, f, s11.imag))
        t = complex(np.interp(x, f, s21.real), np.interp(x, f, s21.imag))
        t *= np.exp(2j * np.pi * x * math.sqrt(LAUNCH_EEFF) * twice * 1e-3 / 299792458.0)
        # S22 from the coax-fed solve: a reciprocal, nearly lossless 2-port's S22 = -S11* S21 / S21* (unitarity).
        # (Taking S22 = S11 put the coax plane's phase on the line's side, and the launch's reflection then met the
        # LNA's at the wrong angle: 1.85 dB of the receive chain's gain at 5.8 GHz was that, 2026-11-26.)
        b = -np.conj(a) * t / np.conj(t)
        return C.s2y(np.array([[a, t], [t, b]]))
    return Y, "%s (worst S11 %.1f dB at 4.9-6.0 GHz)" % (os.path.basename(path), w)


def jack(c, name, line_node):
    """the antenna jack's port behind its launch, onto the line's first node"""
    Y, _ = launch_block()
    if Y is None:
        P.add_launch(c, name, line_node)
        return
    src = "J:" + name
    c.port(name, src)
    c.block((src, line_node), Y)


def line_start(info, ref):
    """the node where the 50 ohm line leaves an end-launch jack's taper: the stub's far end (gen/copper.end_launch)"""
    B = X.board()
    fx, fy, rot = B["fp"][ref][:3]
    th = math.radians(rot)
    lx = -(LG.PAD_LEN + LG.TAPER + LG.STUB)
    x, y = fx + lx * math.cos(th), fy - lx * math.sin(th)
    N = info["N"]
    best = None
    for s in B["seg"]:
        for (px, py) in ((s[0], s[1]), (s[2], s[3])):
            d = math.hypot(px - x, py - y)
            if s[5] == "F.Cu" and s[6].endswith("_ANT") and (best is None or d < best[0]):
                best = (d, "F.Cu@%.3f,%.3f" % (px, py))
    return N(best[1]) if best and best[0] < 0.3 else None


def clip_launches():
    """Take the end-launch jacks' own copper out of the extraction (the pad, the taper and the stub are inside the
    solved block): every segment of the jack's net is cut at the stub's far end, and the part toward the edge dropped."""
    B = X.board()
    if B.get("_clipped"):
        return
    keep = []
    for s in B["seg"]:
        drop = False
        for ref in ("J1300", "J1350"):
            fx, fy, rot = B["fp"][ref][:3]
            if abs(rot) > 1e-6 or not s[6].endswith("_ANT"):
                continue
            xb = fx - (LG.PAD_LEN + LG.TAPER + LG.STUB)
            if abs(s[1] - fy) < 1.0 and abs(s[3] - fy) < 1.0:
                a, b = sorted(((s[0], s[1]), (s[2], s[3])))
                if a[0] >= xb - 1e-6:
                    drop = True
                elif b[0] > xb:
                    t = (xb - a[0]) / (b[0] - a[0])
                    s = (a[0], a[1], xb, a[1] + t * (b[1] - a[1])) + tuple(s[4:])
        if not drop:
            keep.append(s)
    B["seg"] = keep
    B["pad"] = [p for p in B["pad"] if not (p["ref"] in ("J1300", "J1350") and p["num"] == "1")]
    B["_clipped"] = True


def adl5380_load(c, a, b):
    c.z2(a, b, lambda f: D.ADL5380_RDIFF + 0j)
    c.y2(a, "0", C.y_c(D.ADL5380_CPIN))
    c.y2(b, "0", C.y_c(D.ADL5380_CPIN))


# ---- the path's own length: the reference gets a matched line as long as each section's run on the board -------
# (0.034 dB/mm at 5.8 GHz on this stack: 25-30 mm of path is 0.85-1.0 dB that no layout avoids; what the gate is for
# is what the copper adds beyond that: mismatch, stubs, pad capacitance, resonances)
PATHS = {"rx": [("J1350.1", "U810.2"), ("U810.8", "U820.5"), ("U820.14", "U830.2"), ("U830.8", "T850.1"),
                ("T850.2", "U850.22")],
         "tx": [("U740.16", "U750.5"), ("U750.14", "U760.2"), ("U760.8", "U770.2"), ("U770.8", "J1300.1")]}


def path_mm(a, b):
    B = X.board()
    xy = {"%s.%s" % (p["ref"], p["num"]): (p["x"], p["y"]) for p in B["pad"]}
    if a.startswith("J13") or b.startswith("J13"):         # an end launch: the line starts at the stub's end
        j = a if a.startswith("J13") else b
        fx, fy = B["fp"][j.split(".")[0]][:2]
        xy[j] = (fx - (LG.PAD_LEN + LG.TAPER + LG.STUB), fy)
    (xa, ya), (xb, yb) = xy[a], xy[b]
    return abs(xa - xb) + abs(ya - yb)


def run_line(c, a, b, mm):
    z, e = X.z0_eeff(0.30, 0.25)
    C.add_tl(c, a, b, z, e, mm, 0.30)


# ---- receive ----
def rx_aslaid():
    clip_launches()
    c = C.Circuit("RX as laid")
    info = X.extract(c, RX_NETS, supply_node=lambda n, x, y, r: P.plane_node(c, n, x, y, r),
                     skip_parts=())
    pad = info["pad"]
    start = line_start(info, "J1350")
    if start is None:
        raise SystemExit("cascade: no line found at J1350's stub")
    jack(c, "RXANT", start)
    c.block((pad["U810.2"], pad["U810.8"]), LN)
    c.block((pad["U820.5"], pad["U820.14"]), DSA)
    c.block((pad["U830.2"], pad["U830.8"]), LN)
    c.block((pad["T850.1"], pad["T850.2"], pad["T850.3"]), D.balun_y)
    c.port("ST", pad["U780.4"])                                        # the self-test switch's port, terminated
    c.z2(pad["U840.1"], "0", K.AD8317_IN)
    a, b = pad["U850.22"], pad["U850.21"]
    adl5380_load(c, a, b)
    return c, (a, b), info


def rx_reference(lines=True):
    c = C.Circuit("RX reference")
    L = [path_mm(a, b) if lines else 0.0 for a, b in PATHS["rx"]]
    jack(c, "RXANT", "A")
    run_line(c, "A", "A0", L[0])
    ladder(c, "A0", "A1", [("series", K.ours("C1350")), ("shunt", K.vz("L_LN_IN"))])
    c.block(("A1", "B"), LN)
    run_line(c, "B", "B0", L[1])
    ladder(c, "B0", "B1", [("shunt", K.vz("L_LN_OUT")), ("series", K.vz("C_BLOCK"))])
    c.block(("B1", "C"), DSA)
    run_line(c, "C", "C0", L[2])
    ladder(c, "C0", "C1", [("series", K.vz("C_BLOCK")), ("shunt", K.vz("L_LN_IN"))])
    c.block(("C1", "D"), LN)
    run_line(c, "D", "D0", L[3])
    ladder(c, "D0", "D1", [("shunt", K.vz("L_LN_OUT")), ("series", K.vz("C_BLOCK"))])
    c.block(("D1", "E1", "E2"), D.balun_y)
    run_line(c, "E1", "G1", L[4])
    run_line(c, "E2", "G2", L[4])
    c.z2("G1", "F1", K.ours("C850"))
    c.z2("G2", "F2", K.ours("C851"))
    adl5380_load(c, "F1", "F2")
    return c, ("F1", "F2")


def ladder(c, a, b, items):
    """a ladder of series and shunt parts from node a to node b"""
    node = a
    k = 0
    for i, (kind, zf) in enumerate(items):
        if kind == "series":
            k += 1
            nxt = b if not any(x[0] == "series" for x in items[i + 1:]) else "%s~%d" % (a, k)
            c.z2(node, nxt, zf)
            node = nxt
        else:
            c.z2(node, "0", zf)
    if node != b:
        c.z2(node, b, lambda f: 1e-6 + 0j)


def rx_gain(c, load):
    out = []
    for f in F_ALL:
        out.append(10 * math.log10(c.gain_to(f, "RXANT", load, D.ADL5380_RDIFF)))
    return np.array(out)


def rx_complex(c, load):
    """the receive chain's complex voltage gain into the demodulator, normalised so that |h|^2 is rx_gain's transducer
    gain: for the trajectories' baseband model (docs/readme_figures.py), where the phase across the band matters"""
    node, z0 = c.ports["RXANT"]
    out = []
    for f in F_ALL:
        V = c.drive_port(f, "RXANT")
        a, b = load
        vd = V[a] - (V[b] if b != "0" else 0.0)
        p_av = abs(2.0) ** 2 / (8 * z0)
        out.append(vd / math.sqrt(2 * D.ADL5380_RDIFF * p_av))
    return np.array(out)


# ---- transmit ----
def tx_aslaid():
    clip_launches()
    c = C.Circuit("TX as laid")
    info = X.extract(c, TX_NETS, supply_node=lambda n, x, y, r: P.plane_node(c, n, x, y, r))
    pad = info["pad"]
    P.add_norton(c, "MOD", pad["U740.16"], D.adl5375_zout)
    c.block((pad["U750.5"], pad["U750.14"]), DSA)
    c.block((pad["U760.2"], pad["U760.8"]), LN)
    c.block((pad["U770.2"], pad["U770.8"]), MP)
    c.port("TAPSW", pad["U780.2"])
    start = line_start(info, "J1300")
    if start is None:
        raise SystemExit("cascade: no line found at J1300's stub")
    jack(c, "TXANT", start)
    return c, info


def tx_reference(lines=True):
    c = C.Circuit("TX reference")
    L = [path_mm(a, b) if lines else 0.0 for a, b in PATHS["tx"]]
    P.add_norton(c, "MOD", "M", D.adl5375_zout)
    run_line(c, "M", "M1", L[0])
    ladder(c, "M1", "A0", [("series", K.vz("C_BLOCK"))])
    c.block(("A0", "A1"), DSA)
    run_line(c, "A1", "A2", L[1])
    ladder(c, "A2", "B0", [("series", K.vz("C_BLOCK")), ("shunt", K.vz("L_LN_IN"))])
    c.block(("B0", "B1"), LN)
    run_line(c, "B1", "B2", L[2])
    ladder(c, "B2", "C0", [("shunt", K.vz("L_LN_OUT")), ("series", K.vz("C_BLOCK")), ("series", K.vz("C_BLOCK")),
                           ("shunt", K.vz("C_MP_SH"))])
    c.block(("C0", "C1"), MP)
    ladder(c, "C1", "D0", [("shunt", K.vz("L_MP_OUT")), ("shunt", K.vz("C_MP_SH")), ("series", K.vz("C_BLOCK")),
                           ("series", K.ours("C1300"))])
    run_line(c, "D0", "D1", L[3])
    jack(c, "TXANT", "D1")
    return c


def tx_complex(c):
    """the transmit chain's complex voltage gain from the modulator to the antenna port, normalised as tx_gain (the
    source current's own phase taken out)"""
    node, If = c.srcs["MOD"]
    n, z0 = c.ports["TXANT"]
    out = []
    for f in F_ALL:
        i = If(f)
        V = c.solve(f, {node: i})
        p_av = 1.0 / (8 * D.adl5375_zout(f).real)
        out.append(V[n] / (i / abs(i)) / math.sqrt(2 * z0 * p_av))
    return np.array(out)


def tx_gain(c):
    """power into the antenna port over the modulator's available power, dB"""
    node, If = c.srcs["MOD"]
    out = []
    for f in F_ALL:
        V = c.solve(f, {node: If(f)})
        zs = D.adl5375_zout(f)
        p_av = 1.0 / (8 * zs.real)
        n, z0 = c.ports["TXANT"]
        Vp = V[n]
        if n.startswith("J:"):
            Vp = V[n]
        out.append(10 * math.log10(abs(Vp) ** 2 / (2 * z0) / p_av))
    return np.array(out)


def line_loss_db(mm):
    """the loss of `mm` of the matched 0.30 / 0.25 mm line at each frequency (circuit.tl_y, the extraction's own)"""
    z, e = X.z0_eeff(0.30, 0.25)
    out = []
    for f in F_ALL:
        Y = C.tl_y(z, e, mm * 1e-3, f, w_m=0.30e-3)
        S = np.linalg.inv(np.eye(2) + 50 * Y) @ (np.eye(2) - 50 * Y)
        out.append(-20 * math.log10(abs(S[1, 0])))
    return np.array(out)


def judge(name, g, r, r0, path):
    """The gate: the as-laid chain no more than 1 dB below the makers' circuit at the pins less the path's own line
    loss, at 4.9-6.0 GHz (2 dB at 3.9-7.2), and no dip of 3 dB the reference at the pins lacks. (A reference with
    lines ripples by +-2 dB with the stages' standing waves, whose phase moves with every millimetre; comparing two
    ripples is no gate. It is printed for the shape.)"""
    floor = r0 - line_loss_db(path)
    short = floor - g
    core = (F_ALL >= 4.9e9) & (F_ALL <= 6.0e9)
    v = []
    if short[core].max() > 1.0:
        i = int(np.argmax(np.where(core, short, -99)))
        v.append("%.1f dB below the pins' circuit less the line at %.2f GHz" % (short[i], F_ALL[i] / 1e9))
    if short.max() > 2.0:
        i = int(np.argmax(short))
        v.append("%.1f dB below it at %.2f GHz" % (short[i], F_ALL[i] / 1e9))
    dip = K.dips(g) - K.dips(r0)
    if dip > 3.0:
        v.append("a %.1f dB dip the pins' circuit lacks" % dip)
    print("%s: %s (%.1f mm of path)" % (name, "PASS" if not v else "FAIL: " + "; ".join(v), path))
    for f in F_SHOW:
        i = int(np.argmin(np.abs(F_ALL - f)))
        print("    %.1f GHz  as laid %6.2f dB; at the pins %6.2f, less the line %6.2f (short by %+5.2f); with lines %6.2f"
              % (f / 1e9, g[i], r0[i], floor[i], short[i], r[i]))
    return v


def main():
    print("launch: %s" % launch_block()[1])
    out = {}
    ca, load, info = rx_aslaid()
    cr, lr = rx_reference()
    g, r = rx_gain(ca, load), rx_gain(cr, lr)
    r0 = rx_gain(*rx_reference(lines=False))
    print("receive path: %s mm of line between the stages" % "+".join("%.1f" % path_mm(a, b) for a, b in PATHS["rx"]))
    h = rx_complex(ca, load)
    out["rx"] = dict(f=F_ALL.tolist(), aslaid=g.tolist(), reference=r.tolist(), at_pins=r0.tolist(),
                     aslaid_re=h.real.tolist(), aslaid_im=h.imag.tolist(),
                     verdict=judge("receive chain", g, r, r0, sum(path_mm(a, b) for a, b in PATHS["rx"])))
    ca, info = tx_aslaid()
    cr = tx_reference()
    g, r = tx_gain(ca), tx_gain(cr)
    r0 = tx_gain(tx_reference(lines=False))
    print("transmit path: %s mm of line between the stages" % "+".join("%.1f" % path_mm(a, b) for a, b in PATHS["tx"]))
    h = tx_complex(ca)
    out["tx"] = dict(f=F_ALL.tolist(), aslaid=g.tolist(), reference=r.tolist(), at_pins=r0.tolist(),
                     aslaid_re=h.real.tolist(), aslaid_im=h.imag.tolist(),
                     verdict=judge("transmit chain", g, r, r0, sum(path_mm(a, b) for a, b in PATHS["tx"])))
    b = os.environ.get("ASLAID_PCB", "hardware/CostasLink-FMC.kicad_pcb")
    out["_board"] = os.path.relpath(os.path.abspath(b), ROOT) if os.path.isabs(b) else b   # no place on one machine
    out["_launch"] = launch_block()[1]
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    json.dump(out, open(os.path.join(HERE, "out", "cascade.json"), "w"), indent=0)


if __name__ == "__main__":
    main()
