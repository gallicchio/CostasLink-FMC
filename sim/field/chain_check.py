#!/usr/bin/env python3
"""The circuit model of the 50 ohm copper (sim/aslaid) against a 3D field solve (openEMS) of the same copper, on the two sections where an
error costs most: the receive front (J1350 to the first amplifier's input pin) and the transmit output (power amplifier's output pin to
J1300), and on one 0402 part on a plain line. Results: sim/field/CHAIN_CHECK.md, chain_check_result.json.

    PY=~/.local/micromamba/envs/em/bin/python
    LIM="systemd-run --user --scope -q -p MemoryMax=8G -p MemorySwapMax=0 nice -n 19"
    $PY sim/field/chain_check.py dry  CASE [...]                   the mesh's size and the parts in the window, nothing solved
    $LIM $PY sim/field/chain_check.py run CASE [...] [--threads 6]  solve (raw results in build/chaincheck/raw, by a hash of all solved)
    $PY sim/field/chain_check.py circuit                           the circuit method's side alone
    $PY sim/field/chain_check.py result                            both sides, the tables, chain_check_result.json
    $PY sim/field/chain_check.py card                              the whole card's return at its jacks, the solved stretch in the circuit's place

CASES, below: rx_*, tx_* the board's copper on three meshes (names: the finest step in um), with the parts it has; rx_90_100p, tx_90_100p the same with the
parts it had until 2026-12-29 (100 pF at the jacks' blocks, 18 nH at the first amplifier); line_* a plain 0.30 mm line; part_* the same line
with one 0402 in it, over the board's relief window in In1 or over whole In1; rx_dump the receive front with |E| kept at 5.75 GHz.

What the 3D model has: every copper shape of the window on all eight layers, all vias, the taper (a drawn polygon that board_geom does not
read), the jack. No loss. 100 pF and 47 pF capacitors are metal blocks (model.py's); a capacitor under 20 pF is its nominal
value between two end caps (the body's own inductance is then the field's); inductors and 1 kohm resistors a parallel R, L, C between
two end caps, fitted to the impedance the circuit uses (exact in R at 5.8 GHz). The circuit is run three ways:
  same   the same simplified parts, no loss, capacitors an ideal 100 pF: strictly the same parts as in 3D but for the block's own inductance;
  esl    as same, the capacitors the maker's measured reactance, which has the part's inductance as the 3D block has: the comparison of record;
  used   as sim/aslaid/cascade.py uses it: the makers' files, the lines' loss (3D has none, so this one is lower by that loss).
"""
import hashlib
import json
import math
import os
import shutil
import sys

import numpy as np
from shapely import affinity
from shapely.geometry import Polygon, box

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WORK = os.path.join(ROOT, "build", "chaincheck")
os.environ.setdefault("FIELD_RAW", os.path.join(WORK, "raw"))
for d in ("sim/aslaid", "sim/field", "docs"):
    sys.path.insert(0, os.path.join(ROOT, d))
import model as FM                                                      # noqa: E402
import board_geom                                                       # noqa: E402
import launch_geom as LG                                                # noqa: E402
import circuit as C                                                     # noqa: E402
import devices as D                                                     # noqa: E402
import extract as X                                                     # noqa: E402
import cascade as CA                                                    # noqa: E402
import chains as K                                                      # noqa: E402
import paths as P                                                       # noqa: E402

PCB = os.path.join(ROOT, "hardware", "CostasLink-FMC.kicad_pcb")
EDGE_X = 168.0                                                          # the edge both antenna jacks clamp, design frame, mm
F_SHOW = (5.0, 5.25, 5.5, 5.75, 5.8, 6.0)
F0 = 5.8e9
MESH = {"90": (0.09, 0.15, 0.4), "70": (0.07, 0.10, 0.4), "50": (0.05, 0.10, 0.4)}
FM.BODY.update({"E": (1.0, 0.5, 0.5, 0.25), "e": (1.6, 0.8, 0.8, 0.35)})     # 0402 and 0603 with a parallel R, L, C between the ends
CODE = "c1"

# ---- the parts, one list for both models: (value, footprint, MPN) as the circuit's bill of materials has them
RLC = ("L1350", "L811", "L770", "L1300", "R801", "R775")
SECT = {
    "rx": dict(jack="J1350", pin=("U810", "2"), nets=["RX_ANT", "RX_IN"], tap="INJ_LINE", blocks=("C1350", "C1351"), y1=16.0,
               focus=(-1.75, 4.9, 0.45, 12.9), name="receive front"),
    "tx": dict(jack="J1300", pin=("U770", "8"), nets=["TX_P_OUT", "TX_OUT", "TX_ANT"], tap="TX_TAP", blocks=("C773", "C1300", "C1301", "C770"), y1=20.0,
               focus=(-1.75, 4.9, 1.2, 17.0), name="transmit output"),
}


OLD = {"C1350": ("100p", "GCM1555C1H101FA16D"), "C1300": ("100p", "GCM1555C1H101FA16D"), "L811": ("18n", "LQW15AN18NG00D")}


class parts_of:
    """while a case named ..._100p is built or computed, the board has its old parts"""

    def __init__(self, name):
        self.old = name.endswith("_100p")

    def __enter__(self):
        bom = X.board()["bom"]
        self.keep = {r: bom[r] for r in OLD}
        for r, (v, mpn) in OLD.items() if self.old else ():
            bom[r] = (v,) + tuple(bom[r][1:4]) + (mpn,) + tuple(bom[r][5:])

    def __exit__(self, *a):
        X.board()["bom"].update(self.keep)


def farads(ref):
    v = X.board()["bom"][ref][0]
    return float(v[:-1] if v.endswith("p") else v.replace("p", ".")) * 1e-12 if "p" in v else float(v[:-1]) * 1e-9


def small(ref):
    """a block whose reactance counts: under 20 pF"""
    return ref[0] == "C" and farads(ref) < 20e-12


def bom_z(ref, part_z=None):
    row = X.board()["bom"][ref]
    return (part_z or D.part_z)(ref, row[0], X.board()["fp"][ref][4], mpn=row[4])[0]


def rlc(ref, part_z=None):
    """(R, L, C) in parallel: R from the circuit's own impedance at 5.8 GHz, L and C from its susceptance over 3.9 to 7.2 GHz."""
    from scipy.optimize import nnls
    zf, f = bom_z(ref, part_z), np.arange(3.9e9, 7.21e9, 0.1e9)
    y, w = np.array([1 / zf(q) for q in f]), 2 * np.pi * f
    s = 1 / np.abs(y.imag).clip(1e-5)
    (a, b), _ = nnls(np.c_[w * 1e-12 * s, -1e9 / w * s], y.imag * s)    # B = wC - 1/wL
    return 1 / (1 / zf(F0)).real, (1e-9 / b if b > 1e-3 else None), a * 1e-12


def z_rlc(v):
    R, L, Cp = v
    return lambda f: 1 / (1 / R + (1 / (2j * np.pi * f * L) if L else 0) + 2j * np.pi * f * Cp)


# ---- the 3D side
class Win(FM.Window):
    dump = None                                                         # a frequency: keep |E| in the plane 0.05 mm over the top copper

    def _bodies(self):
        self.nets = self.keep
        self.bodies = []
        for ref, (kind, val) in sorted(self.values.items()):
            a, b = self.pads[(ref, "1")], self.pads[(ref, "2")]
            self.bodies.append((ref, kind, val, a["xy"], b["xy"]))

    def key(self):
        return hashlib.sha1((CODE + FM.Window.key(self) + ("d%s" % self.dump if self.dump else "")).encode()).hexdigest()[:10]

    def _parts(self, CSX, pec):
        every, z = self.bodies, []
        self.bodies = [b for b in every if b[1] == "C"]
        z += FM.Window._parts(self, CSX, pec)
        self.bodies = every
        for k, (ref, kind, val, a, b) in enumerate(every):
            if kind == "C":
                continue
            L, W, H, e = FM.BODY[kind]
            cx, cy, z0 = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, FM.ZF1
            ux = abs(a[0] - b[0]) > abs(a[1] - b[1])

            def bx(p, u0, u1, w, za, zb, pr):
                q = ([cx + u0, cy - w / 2, za], [cx + u1, cy + w / 2, zb]) if ux else ([cx - w / 2, cy + u0, za], [cx + w / 2, cy + u1, zb])
                p.AddBox(q[0], q[1], priority=pr)
            for s in (-1, 1):
                u = sorted((s * L / 2, s * (L / 2 - e)))
                bx(pec, u[0], u[1], W, z0, z0 + H, 36)
            kw = dict(R=float(val[0]))
            if val[1]:
                kw["L"] = float(val[1])
            if val[2]:
                kw["C"] = float(val[2])
            el = CSX.AddLumpedElement("E%d_%s" % (k, ref), ny=0 if ux else 1, caps=True, LEtype=0, **kw)
            bx(el, -(L / 2 - e), L / 2 - e, W * 0.7, z0 + 0.07, z0 + H - 0.07, 35)
            z += [z0 + 0.07, z0 + H - 0.07, z0 + H]
        if self.dump:
            x0, y0, x1, y1 = self.rect
            d = CSX.AddDump("Exy", dump_type=10, dump_mode=2, file_type=1, frequency=[self.dump])
            d.AddBox([x0, y0 - 2.0, FM.ZF1 + 0.05], [x1, y1, FM.ZF1 + 0.05])
        return z


def turned(rect, jack_y, tapers=1):
    """The board's copper in the solver's frame: the jacks' edge at y = 0, the board at y > 0, the jack's axis at x = 0 (a turn of 90
    degrees, no mirror). With the tapers, which are drawn polygons on the top copper."""
    B0 = board_geom.Board(PCB)
    x0, y0, x1, y1 = rect
    near = box(EDGE_X - y1 - 3, jack_y + x0 - 3, EDGE_X + 1, jack_y + x1 + 3)
    T = lambda g: affinity.affine_transform(g, [0, 1, -1, 0, -jack_y, EDGE_X])  # noqa: E731
    t = lambda x, y: (y - jack_y, EDGE_X - x)                           # noqa: E731
    B = board_geom.SynthBoard(cu=B0.cu)
    for (l, n, xa, ya, xb, yb, w) in B0.items["tracks"]:
        if box(min(xa, xb), min(ya, yb), max(xa, xb), max(ya, yb)).buffer(w).intersects(near):
            B.track(l, n, t(xa, ya), t(xb, yb), w)
    for (x, y, s, d, n, lays) in B0.items["vias"]:
        if near.covers(box(x, y, x, y)):
            B.via(t(x, y), n, s, d, lays)
    for (ref, num, net, lays, shp, drill, ptype, c, th) in B0.items["pads"]:
        if shp.intersects(near):
            B.items["pads"].append((ref, num, net, lays, T(shp), drill, ptype, t(*c), th))
    for (l, n, g) in B0.items["fills"]:
        if g.intersects(near):
            for q in FM.em3d.polys(g.intersection(near)):
                B.fill(l, n, T(q))
    from sexp import kids, kid, val
    import board_frame
    root, k = board_frame.parse(PCB)[0], 0
    for g in kids(root, "gr_poly"):
        if val(kid(g, "layer")) != "F.Cu" or not kid(g, "net"):
            continue
        q = Polygon([board_geom._xy(p) for p in kids(kid(g, "pts"), "xy")])
        if q.intersects(near):
            B.fill("F.Cu", val(kid(g, "net")), T(q))
            k += 1
    assert k == tapers, "the jacks' tapers: %d found" % k
    return B


def section(sec, mesh, dump=None):
    s = SECT[sec]
    jy = [p for p in board_geom.Board(PCB).items["pads"] if p[0] == s["jack"] and p[1] == "1"][0][7][1]
    rect = (-5.0, 0.0, 5.0, s["y1"])
    B = turned(rect, jy)
    parts = {r: ("E", (1e6, None, farads(r))) if small(r) else ("C", 1e-10) for r in s["blocks"]}
    for r in RLC:
        if any(p[0] == r for p in B.items["pads"]) and all(rect[0] < p[7][0] < rect[2] for p in B.items["pads"] if p[0] == r):
            parts[r] = ("e" if r == "L770" else "E", tuple(float("%.4g" % v) if v else None for v in rlc(r)))
    Win.keep = set(s["nets"])
    w = Win(B, sec, rect, {1: ("coax", s["jack"], "B"), 2: ("pad",) + s["pin"]}, focus=[s["focus"]], floor=None, res=MESH[mesh], parts=parts)
    d = w.res[1]
    v = LG.STRIP_TO["In1.Cu"]
    w.more = ([], [v - d / 6, v + d * 5 / 6])
    w.dump = dump
    return w


HALF = 5.0                                                              # mm: from the generic part's middle to each port's plane


def generic(mesh, part=True, relief=True):
    """A 0.30 mm line in 0.25 mm gaps, vias every 1.2 mm; in its middle an 0402 capacitor on the board's own pads (C813's: 0.56 x 0.62 mm,
    0.96 mm apart), with In1 cut 0.1 mm round each pad (gen/copper.rf_relief) or whole; In2 to In6 and B.Cu ground."""
    L, m = HALF + 1.0, 0.1
    B = board_geom.SynthBoard(cu=board_geom.CU8)
    pads = [box(s * 0.48 - 0.28, -0.31, s * 0.48 + 0.28, 0.31) for s in (-1, 1)]
    if part:
        B.track("F.Cu", "A", (-L - 9, 0), (-0.48, 0), 0.30)
        B.track("F.Cu", "A2", (0.48, 0), (L + 9, 0), 0.30)
        for k, q in enumerate(pads):
            B.pad("C1", str(k + 1), ("A", "A2")[k], ("F.Cu",), q, (q.centroid.x, 0.0))
    else:
        B.track("F.Cu", "A", (-L - 9, 0), (L + 9, 0), 0.30)
    big = box(-L - 9, -5, L + 9, 5)
    for l in FM.ORDER:
        g = big
        if l == "In1.Cu" and part and relief:
            for q in pads:
                g = g.difference(box(*q.buffer(m, join_style=2).bounds))
        if l != "F.Cu":
            B.fill(l, "GND", g)
    clear = box(-L - 9, -0.40, L + 9, 0.40)                             # the line's gap; round a pad 0.25 mm too
    if part:
        for q in pads:
            clear = clear.union(box(*q.buffer(0.25, join_style=2).bounds))
    for q in FM.em3d.polys(big.difference(clear)):
        B.fill("F.Cu", "GND", q)
    for k in range(-5, 6):
        for s in (-1, 1):
            B.via((k * 1.2, s * 0.85), "GND")
    Win.keep = {"A", "A2"}
    parts = {"C1": ("C", 1e-10)} if part else {}
    w = Win(B, "part" if part else "line", (-L, -2.5, L, 2.5), {1: ("line", "A", "x0"), 2: ("line", "A2" if part else "A", "x1")},
            focus=[(-1.2, -0.5, 1.2, 0.5)], floor="In3.Cu", res=MESH[mesh], parts=parts, line_len=1.0)
    if part:                                                            # the pads' edges: copper ends a sixth of a step outside a line
        t, u = w.res[0] / 6, w.res[0] * 5 / 6
        w.more = ([s * v for s in (-1, 1) for v in (0.76 - t, 0.76 + u, 0.20 + t)], [s * v for s in (-1, 1) for v in (0.15 - t, 0.31 - t, 0.56 + t)])
    return w


CASES = {}
for _m in MESH:
    CASES["rx_" + _m] = lambda m=_m: section("rx", m)
    CASES["tx_" + _m] = lambda m=_m: section("tx", m)
    CASES["line_" + _m] = lambda m=_m: generic(m, part=False)
    CASES["part_relief_" + _m] = lambda m=_m: generic(m)
    CASES["part_solid_" + _m] = lambda m=_m: generic(m, relief=False)
CASES["rx_90_100p"], CASES["tx_90_100p"] = (lambda: section("rx", "90")), (lambda: section("tx", "90"))
CASES["rx_dump"] = lambda: section("rx", "70", dump=5.75e9)


def case(name):
    with parts_of(name):
        return CASES[name]()


def run(name, threads, dry=False):
    w = case(name)
    if dry:
        i = w.run(1, dry=True)
        print(name, w.key(), json.dumps(i))
        return
    keep = FM.shutil

    class Sh:                                                           # model.run deletes its folder: the field's file is kept first
        @staticmethod
        def rmtree(d, ignore_errors=True):
            for q in (os.listdir(d) if os.path.isdir(d) else []):
                if q.startswith("Exy"):
                    shutil.copy(os.path.join(d, q), os.path.join(WORK, name + "_Exy.h5"))
            shutil.rmtree(d, ignore_errors=ignore_errors)
    FM.shutil = Sh
    try:
        for n in ((1,) if w.dump else (1, 2)):
            if not os.path.exists(w.file(n)):
                # the receive front's energy had settled by step 20 000 of 50 000 (2026-12-29; the ports' tails are printed)
                print(name, w.run(n, threads=threads, nrts=25000 if name[:2] in ("rx", "tx") else None), flush=True)
    finally:
        FM.shutil = keep


# ---- the circuit side
def circuit_section(sec, mode, padcap=1.0, plane=False, skip=()):
    """(S21, S11 at the jack, S22 at the pin) by sim/aslaid's method at CA.F_ALL. padcap scales the pads' capacitance (a sensitivity);
    plane: the launch block's reference plane moved back to the stub's end, where the circuit joins it (launch.py solved it 3.6 mm on)."""
    s = SECT[sec]
    CA.clip_launches()
    keep = (C.tl_y.__defaults__, D.part_z, X.pad_cap)
    try:
        if mode != "used":
            C.tl_y.__defaults__ = keep[0][:2] + (0.0, 0.0)

            def part(ref, value, fp, mpn=""):
                if ref in RLC:
                    return z_rlc(tuple(float("%.4g" % v) if v else None for v in rlc(ref, keep[1]))), "%s as in 3D" % ref
                if ref in s["blocks"] and mode == "same":
                    q = farads(ref) if small(ref) else 1e-10
                    return (lambda f: 1 / (2j * np.pi * f * q)), "%s %.1f pF" % (ref, q * 1e12)
                zf, text = keep[1](ref, value, fp, mpn=mpn)
                return (lambda f: 1j * zf(f).imag), text + ", its reactance alone"
            D.part_z = part
        X.pad_cap = lambda p, h: padcap * keep[2](p, h)
        c = C.Circuit(sec)

        def supply(net, x, y, ref):
            if net == s["tap"]:
                c.port("TAP", "TAP")
                return "TAP"
            return P.plane_node(c, net, x, y, ref)
        info = X.extract(c, s["nets"], supply_node=supply, skip_parts=skip)
        start, pin = CA.line_start(info, s["jack"]), "%s.%s" % s["pin"]
        Y, note = CA.launch_block()
        if plane:
            z, e = X.z0_eeff(0.30, 0.25)
            c.block(("X0", start), lambda f: C.tl_y(z, e, -3.6e-3, f, 0.3e-3, 4.4, 0.0, 0.0))
            start = "X0"
        c.port("J", "J0")
        c.block(("J0", start), Y)
        c.port("PIN", info["pad"][pin])
        out = []
        for f in CA.F_ALL:
            V, W = c.drive_port(f, "J"), c.drive_port(f, "PIN")
            q = c.ports["PIN"][0]
            out.append((V[q], V["J0"] - 1, W[q] - 1))
        return np.array(out).T, info
    finally:
        C.tl_y.__defaults__, D.part_z, X.pad_cap = keep


def three_d(name):
    """(f, S21, S11, S22, info) of a case, on the solver's grid; the coax's own impedance in the mesh stands for its 50 ohm."""
    w = case(name)
    f, S, z, driven = FM.solved(w)
    info = [json.loads(str(np.load(w.file(n))["info"])) for n in (1, 2) if os.path.exists(w.file(n))]
    return f, S, z, info


_PLANES = {}


def planes(name):
    """The x of the two ports' voltage planes as the mesh has them (each snaps to a mesh line), read off the model built again."""
    from CSXCAD import ContinuousStructure
    from openEMS import openEMS
    if name not in _PLANES:
        F, G = openEMS(NrTS=10), ContinuousStructure()
        F.SetBoundaryCond(["PML_8"] * 4 + ["PEC", "PML_8"])
        F.SetGaussExcite(6e9, 6e9)
        F.SetCSX(G)
        ports, _ = case(name).build(G, F, 1)
        _PLANES[name] = [[p.GetAllPrimitives()[0].GetStart()[0] for p in ports[k].port_props if "_ut" in p.GetName()][1] for k in (1, 2)]
    return _PLANES[name]


def line_eeff(m):
    """eps_eff of the plain line on mesh m: S21's phase over the 10 mm between the planes, median of 3.9 to 7.2 GHz. (The port's own phase
    constant, a difference over 0.1 to 0.2 mm, reads 3.42 to 3.45 on the same solves and is not used.)"""
    f, S, _, _ = three_d("line_" + m)
    a, b = planes("line_" + m)
    k = (f >= 3.9e9) & (f <= 7.2e9)
    return float(np.median((-np.unwrap(np.angle(S[:, 1, 0]))[k] / ((b - a) * 1e-3) * C.C0 / (2 * np.pi * f[k])) ** 2))


def mirrored(name):
    """(f, S, z) of a generic part from its first drive alone: the model is its own mirror image, so S22 = S11 and S12 = S21. For a case
    whose second drive was not run (FM.solved guesses S22 from losslessness, and gave the two equal pads 0.113 and 0.133 pF)."""
    d = np.load(case(name).file(1))
    z = float(np.median(np.real(-d["v2"] / d["i2"])[9:80]))             # what runs on past port 2 has no end: v / i there is the line's
    a1, a2 = d["v1"] + z * d["i1"], d["v2"] + z * d["i2"]
    b1, b2 = d["v1"] - z * d["i1"], d["v2"] - z * d["i2"]
    r = (b1 * a1 - b2 * a2) / (a1 ** 2 - a2 ** 2)
    t = (b2 * a1 - b1 * a2) / (a1 ** 2 - a2 ** 2)
    return d["f"], np.array([[r, t], [t, r]]).transpose(2, 0, 1), np.full((len(r), 2), z)


def pads_of(name, de=0.0, one=False):
    """The generic part as a pi between its pads' outer edges: (f, C at each pad in F, series L in H, z0 of its line). Its lines are taken
    off with their own impedance, read in the same solve (the same line comes out up to 1.5 ohm apart in two models whose mesh lines
    differ), and the plain line's eps_eff on that mesh (plus de, a sensitivity)."""
    import skrf
    f, S, z = mirrored(name) if one or not os.path.exists(case(name).file(2)) else three_d(name)[:3]
    z0, e = float(z.mean()), line_eeff(name.split("_")[-1]) + de

    def off(mm):
        t = 2 * np.pi * f * np.sqrt(e) / C.C0 * mm * 1e-3
        return np.array([[np.cos(t), -1j * z0 * np.sin(t)], [-1j * np.sin(t) / z0, np.cos(t)]]).transpose(2, 0, 1)
    a, b = planes(name)
    A = off(-a - 0.76) @ skrf.network.s2a(S, z) @ off(b - 0.76)
    Zs, w = A[:, 0, 1], 2 * np.pi * f
    return f, ((A[:, 1, 1] - 1) / Zs).imag / w, ((A[:, 0, 0] - 1) / Zs).imag / w, Zs.imag / w, z0


def seen(c1, c2, ls, f):
    """That pi between 50 ohm ends at f: (|S11| in dB, delay in ps from the phase of S21)."""
    w, ya, yb, zs = 2 * np.pi * f, 2j * np.pi * f * c1, 2j * np.pi * f * c2, 2j * np.pi * f * ls
    a, b, c, d = 1 + yb * zs, zs, ya + yb + ya * yb * zs, 1 + ya * zs
    n = a + b / 50 + c * 50 + d
    return float(dB((a + b / 50 - c * 50 - d) / n)), float(-np.angle(2 / n) / w * 1e12)


def line_seen(z, e, f, mm=10.0):
    """|S11| in dB and delay in ps of mm of plain line between 50 ohm ends."""
    t = 2 * np.pi * f * np.sqrt(e) / C.C0 * mm * 1e-3
    n = 2 * np.cos(t) + 1j * np.sin(t) * (z / 50 + 50 / z)
    return float(dB(1j * np.sin(t) * (z / 50 - 50 / z) / n)), float(np.sqrt(e) / C.C0 * mm * 1e-3 * 1e12)


dB = lambda x: 20 * np.log10(np.abs(x) + 1e-12)                         # noqa: E731


F_GEN = (5.25, 5.75, 5.8)


def result():
    """The generic cases on both sides, on the screen and in chain_check_result.json; a section only once its 3D solve is there."""
    r2 = lambda v, n=3: [round(float(q), n) for q in v]                 # noqa: E731
    solved = lambda n: os.path.exists(case(n).file(1))               # noqa: E731
    out = {"evidence": "simulated: field = openEMS, circuit = sim/aslaid's extraction; nothing measured; copper and dielectric without loss",
           "mesh": "a case's number is its finest cell across the line, um; every line is 0.30 mm wide", "f_ghz": F_GEN,
           "line_10mm": {}, "part": {}, "not_solved": []}

    def row(where, k, d, sf):
        d["s11_db"], d["delay_ps"] = r2([q[0] for q in sf], 1), r2([q[1] for q in sf], 2)
        where[k] = d
        print("  %-22s" % k, json.dumps(d))
    z, e = X.z0_eeff(0.30, 0.25)
    print("10 mm of plain line in 50 ohm")
    row(out["line_10mm"], "circuit", dict(z0=round(z, 2), eeff=round(e, 3)), [line_seen(z, e, g * 1e9) for g in F_GEN])
    for m in MESH:
        if solved("line_" + m):
            zz, i = three_d("line_" + m)[2:]
            e = line_eeff(m)
            row(out["line_10mm"], "field_%s" % m, dict(z0=round(float(zz.mean()), 2), eeff=round(e, 3), cells=i[0]["cells"],
                seconds=[q["seconds"] for q in i]), [line_seen(float(zz.mean()), e, g * 1e9) for g in F_GEN])
    p = dict(sx=0.56, sy=0.62, shape="rect")
    ls = float(bom_z("C813")(F0).imag / (2 * np.pi * F0))
    for kind, h in (("relief", X.H2), ("solid", X.H1)):
        print("0402 part, In1 %s, pads' outer edge to outer edge (1.52 mm)" % kind)
        c = X.pad_cap(p, h)
        row(out["part"], kind + "_circuit", dict(c_pad_pf=round(c * 1e12, 4), l_series_nh=round(ls * 1e9, 3)), [seen(c, c, ls, g * 1e9) for g in F_GEN])
        for m in MESH:
            n = "part_%s_%s" % (kind, m)
            if not solved(n):
                out["not_solved"].append(n)
                continue
            f, c1, c2, l3, z0 = pads_of(n)
            at = lambda y, g: float(np.interp(g * 1e9, f, y))           # noqa: E731
            i = three_d(n)[3]
            row(out["part"], "%s_field_%s" % (kind, m), dict(c_pad_pf=[round(at(q, 5.8) * 1e12, 4) for q in (c1, c2)], l_series_nh=round(at(l3, 5.8) * 1e9, 3),
                line_z0=round(z0, 2), cells=i[0]["cells"], seconds=[q["seconds"] for q in i]), [seen(at(c1, g), at(c2, g), at(l3, g), g * 1e9) for g in F_GEN])
    F = CA.F_ALL
    for sec in SECT:
        for m in (*MESH, "90_100p"):
            n = "%s_%s" % (sec, m)
            if not all(os.path.exists(case(n).file(k)) for k in (1, 2)):
                out["not_solved"].append(n)
                continue
            f, S, _, i = three_d(n)
            d = out.setdefault("sections", {}).setdefault(sec + ("_100p" if n.endswith("_100p") else ""), dict(f_ghz=r2(F / 1e9)))
            d["field_" + m] = {q: r2(np.interp(F, f, dB(S[:, j, k]))) for q, j, k in (("s21_db", 1, 0), ("s11_db", 0, 0))}
            for mode in ("same", "esl", "used"):
                with parts_of(n):
                    (t, r, _), _ = circuit_section(sec, mode)
                d["circuit_" + mode] = dict(s21_db=r2(dB(t)), s11_db=r2(dB(r)))
            print("%s: through, return at the jack, dB, at %s GHz" % (n, F_SHOW))
            for q in ("field_" + m, "circuit_esl", "circuit_used"):
                print("  %-16s" % q, "  ".join("%.2f / %.1f" % tuple(np.interp(g, d["f_ghz"], d[q][x]) for x in ("s21_db", "s11_db")) for g in F_SHOW))
    print("not solved:", " ".join(out["not_solved"]))
    json.dump(out, open(os.path.join(HERE, "chain_check_result.json"), "w"), indent=1)


CARD_BANDS = {"5.25 GHz": (5.15e9, 5.35e9), "5.8 GHz": (5.725e9, 5.85e9)}


def card():
    """What an antenna's cable sees at each jack, dB: the whole chain by the circuit, and the same with the first stretch as the 3D solve has it. The device behind the stretch is what the circuit's card leaves
    when the circuit's own stretch is taken off it."""
    F = CA.F_ALL
    show = (4.9, 5.25, 5.5, 5.8, 6.0)
    worst, gain = {}, {}
    for sec, build, port in (("rx", CA.rx_aslaid, "RXANT"), ("tx", CA.tx_aslaid, "TXANT")):
        n = sec + "_90"
        if not all(os.path.exists(case(n).file(k)) for k in (1, 2)):
            print("%s is not solved" % n)
            continue
        c = build()[0]
        q = c.ports[port][0]
        G = np.array([c.drive_port(f, port)[q] - 1 for f in F])
        (t, r, b), _ = circuit_section(sec, "used")
        dev = (G - r) / (t * t + b * (G - r))
        f, S = three_d(n)[:2]
        s = lambda j, k: np.interp(F, f, S[:, j, k].real) + 1j * np.interp(F, f, S[:, j, k].imag)      # noqa: E731
        G3 = s(0, 0) + s(1, 0) * s(0, 1) * dev / (1 - s(1, 1) * dev)
        for text, g in (("the device by itself", dev), ("the card, circuit", G), ("the card, 3D stretch", G3)):
            print("%s  %-22s" % (sec, text), "  ".join("%.2f GHz %.1f" % (x, np.interp(x * 1e9, F, dB(g))) for x in show))
            worst.setdefault(text, {})[sec.upper()] = {b: float(dB(g)[(F >= lo - 3e7) & (F <= hi + 3e7)].max()) for b, (lo, hi) in CARD_BANDS.items()}
        more = dB(s(1, 0) / (1 - s(1, 1) * dev)) - dB(t / (1 - b * dev))                               # the same device behind (receive) or before (transmit) the stretch: what the 3D stretch adds to the chain's gain
        at = (F >= 4.9e9) & (F <= 6.0e9)
        gain[sec.upper()] = {"%.2f" % x: float(np.interp(x * 1e9, F, more)) for x in show}
        gain[sec.upper()].update(least=float(more[at].min()), most=float(more[at].max()))
        print("%s  the chain's gain with the 3D stretch, against the circuit's: %s; from %+.2f to %+.2f dB over 4.9 to 6.0 GHz" % (sec, ", ".join("%.2f GHz %+.2f" % (x, np.interp(x * 1e9, F, more)) for x in show), more[at].min(), more[at].max()))
    json.dump({"what": "sim/field/chain_check.py card: the worst return in each band at the two antenna jacks, dB, and what the 3D stretches add to the chains' gain, dB; computed", "worst": worst, "gain": gain}, open(os.path.join(HERE, "chain_card.json"), "w"), indent=1)
    for text, w in worst.items():
        print("%-22s the worst in the bands: %s" % (text, ";  ".join("%s %s" % (j, ", ".join("%s %.1f" % q for q in v.items())) for j, v in w.items())))


if __name__ == "__main__":
    a = sys.argv[1:]
    thr = int(a[a.index("--threads") + 1]) if "--threads" in a else 6
    assert thr <= 6
    if a[0] in ("run", "dry"):
        for n in a[1:]:
            if n in CASES:
                run(n, thr, a[0] == "dry")
    elif a[0] == "result":
        result()
    elif a[0] == "card":
        card()
    elif a[0] == "circuit":
        for sec in SECT:
            for tag, kw in (("same", {}), ("esl", {}), ("esl", dict(plane=True)), ("esl", dict(padcap=0)), ("esl", dict(padcap=2)), ("used", {})):
                (t, r, q), info = circuit_section(sec, tag, **kw)
                print("%s %-5s %-16s" % (sec, tag, kw or ""), " ".join("%.2f/%.1f" % (20 * np.log10(abs(np.interp(g * 1e9, CA.F_ALL, abs(t)))),
                      20 * np.log10(abs(np.interp(g * 1e9, CA.F_ALL, abs(r))))) for g in F_SHOW))
