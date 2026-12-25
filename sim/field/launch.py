#!/usr/bin/env python3
"""The antenna jacks' launch (J1300, J1350) on this board's eight layers and 0.30 mm line, as it was laid out in rev B and with a strip of
inner ground left across the void at the board's edge. After BenchRF's sim/field/proof.py, which found that sim/launch/endlaunch.py says too
much return loss: on that script's mesh the line is 53 to 55 ohm, and that error hides part of the launch's own reflection.

    PY=~/.local/micromamba/envs/em/bin/python
    $PY sim/field/launch.py run NAME [NAME ...] [--threads 2]     solve (results in build/field/raw, by a hash of all that is solved)
    $PY sim/field/launch.py show [NAME ...]                       |S11| in 50 ohm at the board's edge, the line's impedance as the model has it
    $PY sim/field/launch.py line                                  a plain 0.30 mm line on both meshes against the 2D solution (50.6 ohm)

All computed: copper without loss, dielectrics without loss at their 6 GHz values, nothing measured.
"""
import json
import os
import sys

import numpy as np
from shapely.geometry import Polygon, box

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model as FM                                                      # noqa: E402
import board_geom                                                       # noqa: E402
import launch_geom as LG                                                # noqa: E402

LINE_W, LINE_GAP = 0.30, 0.25
BASE, FINE = (0.09, 0.15, 0.4), (0.07, 0.10, 0.4)
INNER = ["In%d.Cu" % k for k in range(1, 7)]
EDGE = 0.30                                                             # every plane stops here, from the board's edge


def line(res, L=12.0):
    B = board_geom.SynthBoard(cu=tuple(["F.Cu"] + INNER + ["B.Cu"]))
    B.track("F.Cu", "S", (-L / 2 - 9, 0), (L / 2 + 9, 0), LINE_W)
    for l in FM.ORDER:
        if l != "F.Cu":
            B.fill(l, "GND", box(-L, -5, L, 5))
    g = LINE_W / 2 + LINE_GAP
    B.fill("F.Cu", "GND", box(-L, g, L, 5))
    B.fill("F.Cu", "GND", box(-L, -5, L, -g))
    for k in range(-5, 6):
        for s in (-1, 1):
            B.via((k * 1.2 + 0.4, s * 0.675), "GND")
    return FM.Window(B, "line", (-L / 2, -2.5, L / 2, 2.5), {1: ("line", "S", "x0"), 2: ("line", "S", "x1")}, floor="In2.Cu", res=res, line_len=1.0)


def launch(res=BASE, strips=None, void_w=None, pad_w=None, voids=INNER, half=5.0, y1=9.0, first_via=None, er=None):
    """strips: {layer: mm from the edge at which its void begins}; a layer not named is open from the edge."""
    B = board_geom.SynthBoard(cu=tuple(["F.Cu"] + INNER + ["B.Cu"]))
    strips, void_w, pad_w = strips or {}, void_w or LG.VOID_W, pad_w or LG.PAD_W
    a, b, h, l = LG.PAD_LEN, LG.PAD_LEN + LG.TAPER, pad_w / 2, LINE_W / 2
    B.track("F.Cu", "S", (0, b - 0.1), (0, 30), LINE_W)
    B.pad("J1", "1", "S", ("F.Cu",), box(-h, 0, h, a), (0, 2.1))
    B.fill("F.Cu", "S", Polygon([(-h, a - 0.05), (h, a - 0.05), (h, a), (l, b), (-l, b), (-h, a)]))
    whole = box(-30, EDGE, 30, 30)
    for q in INNER:
        v = box(-void_w / 2, strips.get(q, 0), void_w / 2, LG.VOID_LEN)
        B.fill(q, "GND", whole.difference(v) if q in voids else whole)
    B.fill("B.Cu", "GND", whole)
    g0, g1 = LG.PAD_W / 2 + LG.GAP_PAD, l + LINE_GAP
    B.fill("F.Cu", "GND", whole.difference(Polygon([(-g0, 0), (g0, 0), (g0, a), (g1, b), (g1, 31), (-g1, 31), (-g1, b), (-g0, a)])))
    for s in (-1, 1):
        for y in LG.GND_VIAS_X:
            B.via((s * LG.PITCH, y), "GND")
        for y in first_via or ():
            B.via(y if s > 0 else (-y[0], y[1]), "GND")
        for k in range(12):
            B.via((s * 0.675, b + 0.6 + 1.2 * k), "GND")
    w = FM.Window(B, "launch", (-half, 0.0, half, y1), {1: ("coax", "J1", "B"), 2: ("line", "S", "y1")}, floor=None, res=res)
    if er:
        w.er = er
    if strips:
        d = w.res[1]
        w.more = ([], sorted({v for q in strips.values() for v in (q - d / 6, q + d * 5 / 6)}))
    return w


S = lambda **k: {q + ".Cu": v for q, v in k.items()}                    # noqa: E731
CASES = {
    "asis": dict(), "asis_fine": dict(res=FINE),
    "s45": dict(strips=S(In1=0.45)), "s50": dict(strips=S(In1=0.50)), "s55": dict(strips=S(In1=0.55)), "s65": dict(strips=S(In1=0.65)), "s75": dict(strips=S(In1=0.75)),
    "s45_fine": dict(res=FINE, strips=S(In1=0.45)), "s50_fine": dict(res=FINE, strips=S(In1=0.50)), "s55_fine": dict(res=FINE, strips=S(In1=0.55)),
    "s65_fine": dict(res=FINE, strips=S(In1=0.65)),
    "in2_80": dict(strips=S(In2=0.80)), "in2_110": dict(strips=S(In2=1.10)), "in2_140": dict(strips=S(In2=1.40)),
    "er_jlc": dict(er={"prepreg": 4.4, "core": 4.6}), "s55_er_jlc": dict(strips=S(In1=0.55), er={"prepreg": 4.4, "core": 4.6}),
}


def s11_edge(w):
    """S11 seen from the coax in 50 ohm at the board's edge, S21, the line's impedance and the coax's as the mesh has them."""
    f, S, z, _ = FM.solved(w)
    return f, S[:, 0, 0], S[:, 1, 0], z[0]


def show(names):
    fs = (1, 2, 3, 4, 5, 5.5, 6, 7, 8, 9, 10, 10.5, 11, 11.5, 12, 12.5)
    print("%-12s %s   worst 0.3-6 / 5-6 GHz, dB; z coax, line; tail" % ("|S11|, dB", " ".join("%5g" % g for g in fs)))
    for n in names:
        w = launch(**CASES[n])
        if not os.path.exists(w.file(1)):
            continue
        f, s, t, z = s11_edge(w)
        db = -20 * np.log10(np.abs(s) + 1e-9)
        d = np.load(w.file(1))
        i = json.loads(str(d["info"]))
        at = lambda g: int(round(g * 10)) - 1                           # noqa: E731
        print("%-12s %s   %.1f / %.1f; %.1f, %.1f; %.0f dB at %.1f ns" % (n, " ".join("%5.1f" % db[at(g)] for g in fs), db[at(0.3):at(6) + 1].min(),
              db[at(5):at(6) + 1].min(), z[0], z[1], i["tail_db"], i["steps_ns"]))
        lost = 1 - abs(s) ** 2 - abs(t) ** 2
        print("%-12s %s   S21, dB" % ("", " ".join("%5.2f" % (20 * np.log10(abs(t[at(g)]))) for g in fs)))
        print("%-12s %s   power that comes out at neither port, %%" % ("", " ".join("%5.1f" % (100 * lost[at(g)]) for g in fs)))


if __name__ == "__main__":
    a = sys.argv[1:]
    thr = int(a[a.index("--threads") + 1]) if "--threads" in a else 2
    names = [n for n in a[1:] if n in CASES]
    if a[0] == "line":
        for tag, res in (("usual", BASE), ("fine", FINE)):
            w = line(res)
            if not os.path.exists(w.file(1)):
                w.run(1, threads=thr)
            f, S_, z, _ = FM.solved(w)
            print("LINE %s mesh: %.2f ohm (median 1 to 8 GHz); 2D 50.6 (sim/xsec_result.json)" % (tag, z[0][1]), flush=True)
    elif a[0] == "run":
        for n in names:
            w = launch(**CASES[n])
            if not os.path.exists(w.file(1)):
                print(n, w.run(1, threads=thr), flush=True)
            show([n])
            sys.stdout.flush()
    elif a[0] == "keep":
        # the solves the rest of the project reads (sim/aslaid/cascade.py, docs/readme_figures.py), small enough to commit
        out = {}
        for key, n in (("strip", "s55_fine"), ("bare", "asis_fine")):
            f, s, t, z = s11_edge(launch(**CASES[n]))
            out.update({"f": f, key + "_s11": s, key + "_s21": t})
        np.savez_compressed(os.path.join(os.path.dirname(os.path.abspath(__file__)), "launch_solved.npz"), **out)
        print("kept s55_fine as strip_*, asis_fine as bare_*: sim/field/launch_solved.npz, %d frequencies" % len(out["f"]))
    else:
        show(names or list(CASES))
