#!/usr/bin/env python3
"""The antenna line of the transmit/receive switch (U1615, jack J1615) solved in 3D as laid, on model.py's window. TR_SWITCH.md has the result
and its limits. Only the cases that TR_SWITCH.md lists were solved; the TX and RX lines and the leak between the jacks are set up below and NOT solved.

    PY=~/.local/micromamba/envs/em/bin/python
    RUN="systemd-run --user --scope -q -p MemoryMax=8G -p MemorySwapMax=0 nice -n 19 $PY sim/field/tr_switch.py"
    $PY sim/field/tr_switch.py list [CASE ...]           the cases, their mesh and what is still to solve
    $PY sim/field/tr_switch.py geom                      the three launches beside the antenna jacks': voids, strip, vias, relief windows (no solve)
    $RUN run CASE [CASE ...] [--ports 1,2] [--threads 6] solve (raw results in build/trsw/raw, by a hash of all that is solved)
    $RUN salvage ant 2 DIR 1.2                           a result from a stopped run's port files in DIR, cut at 1.2 ns
    $RUN json                                            sim/field/tr_switch_result.json from the port records kept in build/trsw/records
    TR_BOARD=FILE $RUN keep_board ant tx rx "WORDS"      whole runs on another board file, into the same json under those words
    $PY sim/field/tr_switch.py show [CASE ...]           the numbers

Cases: "check_*" are the model's own tests (a plain line straight and with a 45 degree piece); "whole*" is the tongue's end with all three
jacks; "ant*", "tx*", "rx*" are one line alone, for the variants (copper changed IN THE MODEL only). CASES below says what each changes.
A run with a jack rings at 11.5 GHz and does not reach model.py's end criterion, so every run ends at END_NS; its port records are kept.

The frame is the board's turned by 90 degrees: x = the board file's y, y = 213 mm less its x, so that the jacks' edge is y = 0 as model.py
wants it. The switch is not there: each of its three RF pads ends in 50 ohm to the paddle, the monitor's mixer input (MON_LO at U1720) and
the tone switch's output (TONE_ANT at U1683) likewise. Copper and dielectrics without loss. Computed, nothing measured.
"""
import json
import os
import shutil
import sys

import numpy as np
from shapely.geometry import Polygon, box

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import model as FM                                                      # noqa: E402
import board_geom                                                       # noqa: E402

FM.RAW = os.path.join(ROOT, "build", "trsw", "raw")                     # the solver's scratch directory follows it
PCB = os.environ.get("TR_BOARD") or os.path.join(ROOT, "hardware", "CostasLink-FMC.kicad_pcb")      # TR_BOARD: a frozen copy, or a board on trial
RESULT = os.path.join(HERE, "tr_switch_result.json")
EDGE_X, SIDE = 213.0, (13.5, 55.0)                                      # the tongue: its end, its two sides (docs/REVC_PLAN.md)
USUAL, FINE = (0.09, 0.15, 0.4), (0.07, 0.10, 0.4)                      # launch.py's two meshes
COARSE = (0.09, 0.20, 0.5)                                              # the whole tongue's end: the lines and pads as fine, the rest coarser
END_NS = 1.0                                                            # a run's simulated time: the 11.5 GHz ringing never meets an end criterion
RELIEF_M = 0.10                                                         # gen/copper.py's window beyond a pad
F_SHOW = (5.0, 5.25, 5.5, 5.75, 5.8, 6.0)
turn = lambda x, y: (round(y, 5), round(EDGE_X - x, 5))                 # noqa: E731


def turned(g):
    from shapely import affinity
    return affinity.affine_transform(g, [0, 1, -1, 0, 0, EDGE_X])


def board():
    """The board's copper in the turned frame, with the launches' tapers, which are drawn polygons that board_geom does not read."""
    import board_frame
    from sexp import kid, kids, val
    src = board_geom.Board(PCB)
    root, dx, dy = board_frame.parse(PCB)[0], *board_frame.shift(PCB)
    B = board_geom.SynthBoard(cu=src.cu)
    B.items["tracks"] = [(l, n) + turn(xa, ya) + turn(xb, yb) + (w,) for l, n, xa, ya, xb, yb, w in src.items["tracks"]]
    B.items["vias"] = [turn(v[0], v[1]) + tuple(v[2:]) for v in src.items["vias"]]
    B.items["pads"] = [(p[0], p[1], p[2], p[3], turned(p[4]), p[5], p[6], turn(*p[7]), p[8]) for p in src.items["pads"]]
    B.items["fills"] = [(l, n, turned(g)) for l, n, g in src.items["fills"]]
    n = 0
    for g in kids(root, "gr_poly"):
        if val(kid(g, "layer")) in src.cu and kid(g, "net"):
            pts = [(float(val(p, 1)), float(val(p, 2))) for p in kid(g, "pts")[1:]]
            q = Polygon([turn(x, y) for x, y in pts])
            if q.centroid.y < -1:                                       # board_frame.parse left the page's position in it
                q = Polygon([turn(x - dx, y - dy) for x, y in pts])
            B.items["fills"].append((val(kid(g, "layer")), val(kid(g, "net")), q))
            n += 1
    assert n == 5, "five launches' tapers expected, %d found" % n
    return B


class Tongue(FM.Window):
    """model.Window with any number of jacks on the edge y = 0 and the laminate ending at the tongue's sides."""
    dump = None                                                         # a list of (name, z, [f]) to write
    sides = False

    def _coaxes(self):
        return [p for p in self.P.values() if p["kind"] == "coax"]

    def _jack(self, CSX, pec, j, s, e):
        z = []
        for p in self._coaxes():
            z += super()._jack(CSX, pec, p, s, e)
        return z

    def _jack_lines(self, j, s, e):
        fx, fy = [], []
        for p in self._coaxes():
            a, b = super()._jack_lines(p, s, e)
            fx, fy = fx + a, fy + [v for v in b if v not in fy]
        return fx, fy

    def _parts(self, CSX, pec):
        if self.sides:
            air = CSX.AddMaterial("beside", epsilon=1.0)
            for a, b in ((-50, SIDE[0]), (SIDE[1], 120)):
                air.AddBox([a, 0, FM.ZB0], [b, 100, FM.ZF1], priority=3)
        for name, z, fs in self.dump or ():
            d = CSX.AddDump(name, dump_type=10, dump_mode=2, file_type=1, frequency=fs)
            d.AddBox([self.rect[0], -1.0, z], [self.rect[2], self.rect[3], z])
        return super()._parts(CSX, pec)

    def key(self):
        return super().key() + ("s" if self.sides else "")

    def records(self, n):
        """Where a run's port voltages and currents are kept, untouched, for salvage() to cut at other times."""
        return os.path.join(ROOT, "build", "trsw", "records", "%s_%s_p%s" % (self.name, self.key(), n))

    def run(self, n, **kw):
        """model.run, ended at END_NS of simulated time whatever still rings, its port records and field dumps kept."""
        import openEMS as OE
        plain, keep, dumps = OE.openEMS, self.records(n), os.path.join(ROOT, "build", "trsw", "dump")

        class Timed(plain):
            def Run(self, sim, *a, **k):
                self.SetMaxTime(END_NS * 1e-9)
                plain.Run(self, sim, *a, **k)
                for q in os.listdir(sim):
                    to = keep if q.startswith("port_") else dumps if q.endswith(".h5") else None
                    if to:
                        os.makedirs(to, exist_ok=True)
                        shutil.copy(os.path.join(sim, q), os.path.join(to, q))
        kw.setdefault("end", 1e-9)                                      # never met: the time ends the run
        OE.openEMS = Timed
        try:
            return super().run(n, **kw)
        finally:
            OE.openEMS = plain


def salvage(name, n, folder, stop_ns=None, out=None):
    """The port voltages of a run stopped by hand (copied from build/trsw/tmp) made into a result, as model.run ends one; what is after
    stop_ns is left out, so that several stops say how much the cut matters."""
    from CSXCAD import ContinuousStructure
    from openEMS import openEMS
    w = make(name)
    FDTD, CSX = openEMS(), ContinuousStructure()
    FDTD.SetGaussExcite(6.75e9, 6.75e9)
    FDTD.SetCSX(CSX)
    ports, info = w.build(CSX, FDTD, n)
    tmp = os.path.join(folder, "cut")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    have = {p: np.loadtxt(os.path.join(folder, p), comments="%") for p in os.listdir(folder) if p.startswith("port_")}
    end = min([d[-1, 0] for d in have.values()] + ([stop_ns * 1e-9] if stop_ns else []))
    count = min(int((d[:, 0] <= end + 1e-15).sum()) for d in have.values())
    for p, d in have.items():
        d = d[:count]
        t = d[:, 0] / d[-1, 0]
        d[:, 1:] *= np.where(t > 0.8, 0.5 - 0.5 * np.cos(np.pi * (1 - t) / 0.2), 1)[:, None]
        np.savetxt(os.path.join(tmp, p), d, fmt="%.12g", delimiter="\t")
    f = np.arange(0.1e9, 13.001e9, 0.1e9)
    r = dict(f=f)
    for m, prt in ports.items():
        prt.CalcPort(tmp, f)
        pad = w.P[m]["kind"] == "pad"
        if not pad:
            r["z%s" % m] = np.array(prt.Z_ref, complex) * np.ones(len(f))
        r["v%s" % m], r["i%s" % m] = (-1 if pad else 1) * prt.uf_tot, (-1 if pad else 1) * prt.if_tot
    info.update(excite=n, name=name, key=w.key(), seconds=0, steps_ns=round(end * 1e9, 3), tail_db=0.0, stopped_by_hand=True)
    r["info"] = json.dumps(info)
    os.makedirs(FM.RAW, exist_ok=True)
    np.savez_compressed(out or w.file(n), **r)
    return w


# ---- the copper's variants, each a function on the board's items
def relief(*pads):
    """In1 cut away under these pads, as gen/copper.rf_relief does on the chains' lines."""
    def f(B):
        cut = [p[4].envelope.buffer(RELIEF_M, join_style=2) for p in B.items["pads"] if "%s.%s" % (p[0], p[1]) in pads]
        assert len(cut) == len(pads)
        out = []
        for l, n, g in B.items["fills"]:
            if l == "In1.Cu":
                for c in cut:
                    g = g.difference(c)
            out += [(l, n, q) for q in ([g] if g.geom_type == "Polygon" else g.geoms) if not q.is_empty]
        B.items["fills"] = out
    return f


def no_pad(*refs):
    def f(B):
        B.items["pads"] = [p for p in B.items["pads"] if p[0] not in refs]
    return f


def no_tap_track(B):
    """The 0.6 mm piece of TR_ANT_JACK that joins the two resistors' pads."""
    B.items["tracks"] = [t for t in B.items["tracks"] if not (t[1] == "TR_ANT_JACK" and t[3] == t[5] and abs(t[2] - t[4]) > 0.5)]


ANT_PADS = ("C1616.1", "C1616.2", "R1720.1", "R1720.2", "R1721.1", "R1721.2")
VALUES = {"C1616": ("C", 47e-12), "C1617": ("C", 47e-12), "C1618": ("C", 47e-12), "C1720": ("C", 47e-12), "C1721": ("C", 47e-12),
          "R1720": ("R", 999.0), "R1721": ("R", 499.0)}                 # 999: model.py follows a net through less than 1 kohm
P_ANT = {2: ("coax", "J1615", "B"), 5: ("pad", "U1615", "3"), 7: ("pad", "U1720", "15"), 8: ("pad", "U1683", "4")}
P_TX = {1: ("coax", "J1616", "B"), 4: ("pad", "U1615", "9")}
P_RX = {3: ("coax", "J1617", "B"), 6: ("pad", "U1615", "12")}
NAMES = {1: "TX jack", 2: "ANT jack", 3: "RX jack", 4: "switch TX pad", 5: "switch ANT pad", 6: "switch RX pad", 7: "monitor's mixer", 8: "tone's switch"}
WHOLE, R_ANT, R_TX, R_RX = (12.3, 0.0, 56.2, 17.0), (25.0, 0.0, 42.5, 14.0), (15.0, 0.0, 37.0, 15.5), (32.5, 0.0, 54.0, 15.5)
DIAG_TX, DIAG_RX = (20.3, 8.5, 24.5, 13.3), (43.4, 8.5, 48.2, 13.3)     # the 45 degree pieces: the fine step there


def case(ports, rect, change=(), **kw):
    return dict(ports=ports, rect=rect, change=change, **kw)


ALL = dict(sorted({**P_TX, **P_ANT, **P_RX}.items()))
CASES = {
    "whole": case(ALL, WHOLE, res=COARSE), "whole_fine": case(ALL, WHOLE),    # whole_fine: launch.py's usual mesh
    "whole_noC1617": case(ALL, WHOLE, res=COARSE, skip=("C1617",)),                 # the TX line cut at its capacitor: what the jacks alone couple
    "whole_noC1618": case(ALL, WHOLE, res=COARSE, skip=("C1618",)),
    "ant": case(P_ANT, R_ANT), "ant_fine": case(P_ANT, R_ANT, res=FINE),
    "ant_noR": case(P_ANT, R_ANT, skip=("R1720", "R1721")),             # the resistors taken off, their pads left
    "ant_nopads": case(P_ANT, R_ANT, change=(no_pad("R1720", "R1721"), no_tap_track)),
    "ant_relief": case(P_ANT, R_ANT, change=(relief(*ANT_PADS),)), "ant_relief_fine": case(P_ANT, R_ANT, change=(relief(*ANT_PADS),), res=FINE),
    "tx": case(P_TX, R_TX), "tx_fine": case(P_TX, R_TX, res=FINE), "rx_fine": case(P_RX, R_RX, res=FINE),
    "tx_relief": case(P_TX, R_TX, change=(relief("C1617.1", "C1617.2"),)),
    "rx": case(P_RX, R_RX), "rx_relief": case(P_RX, R_RX, change=(relief("C1618.1", "C1618.2"),)),
}
_B = {}


def window(name):
    c = dict(CASES[name])
    if "b" not in _B:
        _B["b"] = board()
    B = board_geom.SynthBoard(cu=_B["b"].cu)
    B.items = {k: list(v) for k, v in _B["b"].items.items()}
    for f in c["change"]:
        f(B)
    res = c.get("res", USUAL)
    nets = {"%s.%s" % (p[0], p[1]): p for p in B.items["pads"]}
    foc = [q for q, n in ((DIAG_TX, 1), (DIAG_RX, 3)) if n in c["ports"]]
    for s in c["ports"].values():
        if s[0] == "pad":
            x0, y0, x1, y1 = nets["%s.%s" % (s[1], s[2])][4].bounds
            foc.append(((x0 + x1) / 2 - 0.5, (y0 + y1) / 2 - 0.5, (x0 + x1) / 2 + 0.5, (y0 + y1) / 2 + 0.5))
    w = Tongue(B, name, c["rect"], c["ports"], focus=foc, floor=None, res=res, parts=VALUES, skip=c.get("skip", ()))
    w.sides = c["rect"] == WHOLE
    if name == "whole":
        fs = [5.25e9, 5.75e9]
        w.dump = [("E_top", FM.ZF1 + 0.05, fs), ("E_in12", (FM.em3d.ZPL["In1.Cu"] + FM.em3d.ZPL["In2.Cu"]) / 2, fs)]
    return w


def check(res, diag, L=12.0):
    """A plain 0.30 mm line between two line ports; diag: with a piece at 45 degrees, 4.2 mm long, in its middle, as the TX and RX lines have."""
    from shapely.geometry import LineString
    B = board_geom.SynthBoard(cu=tuple(["F.Cu"] + ["In%d.Cu" % k for k in range(1, 7)] + ["B.Cu"]))
    d = 1.5 if diag else 0.0
    pts = [(-L / 2 - 9, -d), (-d, -d), (d, d), (L / 2 + 9, d)] if diag else [(-L / 2 - 9, 0), (L / 2 + 9, 0)]
    for a, b in zip(pts, pts[1:]):
        B.track("F.Cu", "S", a, b, 0.30)
    y = 5.0
    for l in FM.ORDER:
        g = box(-L, -y, L, y)
        B.fill(l, "GND", g if l != "F.Cu" else g.difference(LineString(pts).buffer(0.40, join_style=2)))
    for k in range(-5, 6):
        for s in (-1, 1):
            x = k * 1.2 + 0.4
            B.via((x, max(-d, min(d, x if diag else 0)) + s * 1.05), "GND")
    foc = [(-d - 0.3, -d - 0.3, d + 0.3, d + 0.3)] if diag else None
    return FM.Window(B, "check", (-L / 2, -3.5, L / 2, 3.5), {1: ("line", "S", "x0"), 2: ("line", "S", "x1")}, focus=foc, floor="In2.Cu", res=res, line_len=1.0)


CHECKS = {"check_line": (USUAL, False), "check_line_fine": (FINE, False), "check_diag": (USUAL, True), "check_diag_fine": (FINE, True)}


def make(name):
    return check(*CHECKS[name]) if name in CHECKS else window(name)


# ---- results
def smatrix(w, files=None):
    """f, {(i, j): S_ij} for the driven ports j, {port: impedance}: a coax in its own impedance as the mesh has it, a pad in 50 ohm."""
    files = files or {n: w.file(n) for n in w.ports}
    runs = {n: dict(np.load(q)) for n, q in files.items() if os.path.exists(q)}
    if not runs:
        return None, {}, {}, {}
    f = next(iter(runs.values()))["f"]
    z = {}
    for m, p in w.P.items():
        if p["kind"] == "pad":
            z[m] = 50.0
        elif m in runs:
            z[m] = float(np.median(np.real(runs[m]["z%s" % m])[9:80]))
        else:
            d = next(iter(runs.values()))
            z[m] = float(np.median(np.real(-d["v%s" % m] / d["i%s" % m])[9:80]))
            z[m] = z[m] if 45 < z[m] < 56 else 50.0
    S = {}
    for j, d in runs.items():
        a = (d["v%s" % j] + z[j] * d["i%s" % j]) / 2 / np.sqrt(z[j])
        for i in w.ports:
            S[i, j] = (d["v%s" % i] - z[i] * d["i%s" % i]) / 2 / np.sqrt(z[i]) / a
    return f, S, z, {j: json.loads(str(d["info"])) for j, d in runs.items()}


db = lambda s: 20 * np.log10(np.abs(s) + 1e-12)                         # noqa: E731


def show(names):
    for n in names:
        w = make(n)
        f, S, z, info = smatrix(w)
        if f is None:
            continue
        i0 = next(iter(info.values()))
        print("== %s  %s  mesh %s, %.1f M cells, ports' ohm %s" % (n, w.key(), w.res, i0["cells"] / 1e6, {k: round(v, 1) for k, v in z.items()}))
        for j, i in info.items():
            print("   driven %s: %d s, %.2f ns, tail %.0f dB" % (j, i["seconds"], i["steps_ns"], i["tail_db"]))
        band = (f > 4.89e9) & (f < 6.01e9)
        print("   %-10s %s   worst 4.9-6.0 (max of |S|)" % ("GHz", " ".join("%7.2f" % g for g in F_SHOW)))
        for (i, j), s in sorted(S.items(), key=lambda t: (t[0][1], t[0][0])):
            print("   S%s,%s dB   %s   %7.2f" % (i, j, " ".join("%7.2f" % at(f, s, g) for g in F_SHOW), db(s[band]).max()))
        for j in info:
            print("   sum of |S|2, port %s driven: %s" % (j, " ".join("%7.3f" % np.interp(g * 1e9, f, sum(abs(S[i, j]) ** 2 for i in w.ports)) for g in F_SHOW)))


def path_mm(jack):
    """Millimetres of line from the jack's edge to the switch's pad: the tracks, the jack's pad, a millimetre for the capacitor."""
    nets = {"J1615": ("TR_C", "TR_ANT_JACK"), "J1616": ("TR_T", "TR_TX_JACK"), "J1617": ("TR_R", "TR_RX_JACK")}[jack]
    t = [q for q in board().items["tracks"] if q[1] in nets and not (q[1] == "TR_ANT_JACK" and q[3] == q[5] and abs(q[2] - q[4]) > 0.5)]
    return 4.25 + 1.0 + sum(float(np.hypot(q[2] - q[4], q[3] - q[5])) for q in t)


def geom():
    """What the board file has at each of the five end launches, and under the 50 ohm parts' pads."""
    from shapely.geometry import LineString
    src = board_geom.Board(PCB)
    cu = src.window(150, 0, 213.2, 68.5).copper
    print("jack    In1 strip (mm from the edge)   voids along x 3.0 mm (In1..In6)   ground vias within 4.25 mm of the edge   line's offset from the pad's axis")
    for j, net, xe in (("J1300", "TX_ANT", 168), ("J1350", "RX_ANT", 168), ("J1615", "TR_ANT_JACK", 213), ("J1616", "TR_TX_JACK", 213), ("J1617", "TR_RX_JACK", 213)):
        p = next(q for q in src.items["pads"] if q[0] == j and q[1] == "1")
        y = (p[4].bounds[1] + p[4].bounds[3]) / 2
        ax = LineString([(xe, y), (xe - 9, y)])
        strip = cu["In1.Cu"]["GND"].intersection(LineString([(xe, y), (xe - 2, y)])).bounds
        ends = [round(xe - cu[l]["GND"].intersection(LineString([(xe - 1, y), (xe - 9, y)])).bounds[2], 2) for l in FM.ORDER[1:-1]]
        n = sum(1 for v in src.items["vias"] if v[4] == "GND" and xe - 4.25 < v[0] < xe and 1.9 < abs(v[1] - y) < 3.7)
        t = [q for q in src.items["tracks"] if q[1] == net and abs(q[3] - q[5]) < 1e-6 and max(q[2], q[4]) > xe - 4.6]
        print("%s   %.2f to %.2f   voids end at %s   %d vias   %s" % (j, xe - strip[2], xe - strip[0], ends, n, ["%.2f" % abs(q[3] - y) for q in t]))
    for p in src.items["pads"]:
        if p[0] in ("C1300", "C1350", "L1300", "L1350", "C1616", "C1617", "C1618", "R1720", "R1721") and p[2] != "GND":
            print("   %s.%s (%s): In1 under %.0f %% of the pad" % (p[0], p[1], p[2], 100 * cu["In1.Cu"]["GND"].intersection(p[4]).area / p[4].area))
    print("path, mm:", {j: round(path_mm(j), 1) for j in ("J1616", "J1615", "J1617")})


COAX_TO_EDGE = 1.6 + FM.FLANGE_T                                        # mm of coax from the port's plane to the board's edge (model.build)


def in_50(f, s, z, mm=0.0):
    """A reflection s known in the meshed coax's impedance z, in 50 ohm instead, at a plane mm nearer the board. The other ports are matched."""
    s = s * np.exp(2j * 2 * np.pi * f * np.sqrt(FM.COAX["er"]) * mm * 1e-3 / 299792458.0)
    zin = z * (1 + s) / (1 - s)
    return (zin - 50.0) / (zin + 50.0)


def keep(names):
    """tr_switch_result.json: S of the ANT cases solved, jack driven, each record cut at two times and more."""
    out = {"what": "sim/field/tr_switch.py, J1615 driven; S in dB in the coax's own impedance as meshed; S22_50 in 50 ohm, at the port's plane and at the board's edge",
           "ports": {str(k): v for k, v in NAMES.items()}, "cases": {}}
    if os.path.exists(RESULT):                                          # cases of another board stay: a key depends on the copper
        out["cases"] = json.load(open(RESULT))["cases"]
    for n in names:
        w = make(n)
        if not os.path.isdir(w.records(2)):
            continue
        c_ = out["cases"][n] = {"mesh_mm": w.res, "key": w.key(), "cut_ns": {}}
        for c in (0.8, 0.9, 1.0) + ((1.2,) if n == "ant" else ()):
            q = os.path.join(ROOT, "build", "trsw", "cut_%s_%s.npz" % (n, c))
            f, S, z, _ = smatrix(salvage(n, 2, w.records(2), c, q), {2: q})
            k = (f > 4.49e9) & (f < 6.51e9)
            r3 = lambda v: [round(float(a), 3) for a in db(v)[k]]       # noqa: E731
            out["f_ghz"] = [round(v / 1e9, 2) for v in f[k]]
            c_["cut_ns"][str(c)] = dict({"S%d2_db" % i: r3(S[i, 2]) for i in P_ANT}, coax_ohm=round(z[2], 2),
                                        S22_50_port_db=r3(in_50(f, S[2, 2], z[2])), S22_50_edge_db=r3(in_50(f, S[2, 2], z[2], COAX_TO_EDGE)),
                                        power_accounted=[round(float(v), 4) for v in sum(abs(S[i, 2][k]) ** 2 for i in P_ANT)])
        g = lambda key, c="1.0": " ".join("%7.2f" % np.interp(x, out["f_ghz"], c_["cut_ns"][c][key]) for x in F_SHOW)      # noqa: E731
        for key in ("S22_db", "S22_50_port_db", "S22_50_edge_db", "S52_db", "S72_db", "S82_db"):
            print("%-11s %-15s %s" % (n, key, g(key)))
        print("%-11s %-15s %s" % (n, "S22, cut 0.8", g("S22_db", "0.8")), " coax %.2f ohm" % z[2])
    json.dump(out, open(RESULT, "w"), indent=1)


def keep_board(names, what):
    """The same file: whole runs on the board file that TR_BOARD names, one driven port a case. what: the board, in words."""
    out = json.load(open(RESULT))
    for n in names:
        w = make(n)
        f, S, z, info = smatrix(w)
        if f is None:
            print(n, "is not solved on this board")
            continue
        k = (f > 4.49e9) & (f < 6.51e9)
        assert [round(v / 1e9, 2) for v in f[k]] == out["f_ghz"]
        r3 = lambda v: [round(float(a), 3) for a in db(v)[k]]           # noqa: E731
        out.setdefault("boards", {}).setdefault(what, {})[n] = {
            "mesh_mm": w.res, "key": w.key(), "driven": {str(j): dict(
                {"S%d%d_db" % (i, j): r3(S[i, j]) for i in w.ports}, coax_ohm=round(z[j], 2), cut_ns=round(i_["steps_ns"], 2), tail_db=round(i_["tail_db"], 1),
                S_50_port_db=r3(in_50(f, S[j, j], z[j])), S_50_edge_db=r3(in_50(f, S[j, j], z[j], COAX_TO_EDGE)),
                power_accounted=[round(float(v), 4) for v in sum(abs(S[i, j][k]) ** 2 for i in w.ports)]) for j, i_ in info.items()}}
        print("kept", n, w.key(), "ports driven", list(info))
    json.dump(out, open(RESULT, "w"), indent=1)


def at(f, s, g):
    return float(np.interp(g * 1e9, f, db(s)))


if __name__ == "__main__":
    a = sys.argv[1:] or ["list"]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d               # noqa: E731
    names = [n for n in a[1:] if n in CASES or n in CHECKS]
    if a[0] == "list":
        for n in names or list(CHECKS) + list(CASES):
            w = make(n)
            i = w.run(next(iter(w.ports)), dry=True)
            print(n, w.key(), "%.2f M cells" % (i["cells"] / 1e6), i["grid"], "least", i["least"], "ratio", i["ratio"], "parts", i["parts"],
                  "done", [p for p in w.ports if os.path.exists(w.file(p))])
    elif a[0] == "run":
        for n in names:
            w = make(n)
            ps = [int(p) for p in opt("--ports", "").split(",") if p] or [p for p in w.ports if w.P[p]["kind"] != "pad"]
            for p in ps:
                if not os.path.exists(w.file(p)):
                    print(n, p, w.run(p, threads=int(opt("--threads", "6"))), flush=True)
            show([n])
            sys.stdout.flush()
    elif a[0] == "salvage":
        salvage(a[1], int(a[2]), a[3], float(a[4]) if len(a) > 4 else None)
        show([a[1]])
    elif a[0] == "json":
        keep(names or ["ant", "ant_relief", "ant_fine", "ant_noR"])
    elif a[0] == "keep_board":
        keep_board(names, a[-1])
    elif a[0] == "geom":
        geom()
    elif a[0] == "show":
        show(names or list(CHECKS) + list(CASES))
