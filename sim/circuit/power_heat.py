#!/usr/bin/env python3
"""Check 5: the 12 V current of the four fittings of docs/REVC_PLAN.md section 5, and the board's temperatures with
rev C's parts checked too and the plate cut to the board's real outline.

    python3 sim/circuit/power_heat.py                                     writes power_heat.json; about 10 s

The circuit model, its power tree (gen/build_model.py) and the plate (sim/thermal.py) are used as they are; this file
changes their inputs only: which loads are fitted, three currents that the model has wrong, the outline, and the list of parts looked at.
"""
import copy
import json
import os
import sys

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "gen"))
sys.path.insert(0, os.path.join(ROOT, "sim"))
sys.path.insert(0, os.path.join(ROOT, "mfg"))
import build_model                                                      # noqa: E402
import budget_max                                                       # noqa: E402
import footprint_check as FC                                            # noqa: E402
import thermal as TH                                                    # noqa: E402

TONE = {"U1660", "U1670", "U1720"}
CLOCK_C = {"Y1510", "U1530", "U1540", "U1550", "U1535", "U1545", "U1555", "U1590"}       # out in fitting C
REVC_ALL = TONE | CLOCK_C | {"U1500", "U1520"}
FITTINGS = {"D complete": set(), "D without the tone": TONE, "C": TONE | CLOCK_C, "no new part": REVC_ALL}
# what the model has and what the sheets say
FIXES = {"PMA3-83LN+": ("RF-OUT & DC-IN", 67.0, "60 mA is the 5 V figure; at 5.4 to 5.5 V 60 + 0.016 mA/mV x 450 mV"),
         "ADL5380": ("VCC1", 216.0, "245 mA is with 1.5 kohm from ADJ to VS; ADJ is open here (figure 39, 25 C)")}
N2V5_LOAD = 7 * 20.0 + 5 * 3.8                                          # seven TLV3801 and five OPA2388 on +-2.5 V
# maximum over typical where budget_max.py uses its default of 1.25
MORE_MAX = {"Si549": 121 / 83.0, "TPS7A9401": 22 / 15.0, "NB7L1008": 269 / 219.0, "LMK1D1204": 72 / 60.0}

# (theta, kind, junction limit, board limit, name): rev C's parts, not in sim/thermal.py's list
NEW = {
    "U1670": (12.0, "paddle", 125, 85, "NB7L1008 fan-out, the tone (theta_JC)"),
    "U1720": (6.0, "paddle", 150, 105, "LTC5510 mixer (theta_JC)"),
    "U1530": (110.0, "psi", 125, 85, "MC100EP52 (GUESS: sheet has theta_JA 190, theta_JC 44)"),
    "U1540": (110.0, "psi", 125, 85, "MC100EP52 (the same guess)"),
    "U1550": (110.0, "psi", 125, 85, "MC100EP52 (the same guess)"),
    "U1520": (23.6, "psi", 125, 105, "LMK1D1204 (psi_JB)"),
    "U1535": (25.6, "psi", 125, 85, "LMK00105 (psi_JB)"),
    "U1545": (25.6, "psi", 125, 85, "LMK00105"),
    "U1555": (25.6, "psi", 125, 85, "LMK00105"),
    "Y1510": (55.0, "psi", 125, 85, "Si549 oscillator (its theta_JA: too high, safe)"),
    "U1500": (19.1, "psi", 125, None, "TPS7A9401 station clock"),
    "U1590": (19.1, "psi", 125, None, "TPS7A9401 its drivers"),
    "U1660": (19.1, "psi", 125, None, "TPS7A9401 tone"),
}
_build = build_model.build


def current(fixed, off, maximum=False, fan=True):
    c = _build()
    pend = copy.deepcopy(build_model.PENDING_LOADS)
    if fixed:
        pend["N2V5"] = [("seven TLV3801", N2V5_LOAD * 140 / 159), ("five OPA2388", N2V5_LOAD * 19 / 159)]
    if not fan:
        pend.pop("FAN_12V")
    k = budget_max.DEFAULT if maximum else 1.0
    pend = {r: [(w, ma * k) for w, ma in v] for r, v in pend.items()}
    seen = {}
    for inst in c.parts.values():
        inst.type = seen.setdefault((id(inst.type), inst.ref in off), copy.copy(inst.type))
    for (i, gone), t in seen.items():
        t.current = {s: 0 if gone else v for s, v in t.current.items()}
    done = set()
    for inst in c.parts.values():
        if id(inst.type) in done or inst.ref in off:
            continue
        done.add(id(inst.type))
        t = inst.type
        if fixed and inst.value in FIXES:
            t.current[FIXES[inst.value][0]] = FIXES[inst.value][1]
        if maximum:
            m = MORE_MAX.get(inst.value) if fixed else None
            m = m or budget_max.MAXIMUM.get(inst.value, (k, ""))[0]
            t.current = {s: v * m for s, v in t.current.items()}
    return c, pend, c.tree(pend)


def inside(B, nx, ny, cell):
    xs = [x for e in B["edges"] for x, _ in e]
    ys = [y for e in B["edges"] for _, y in e]
    ox, oy = min(xs), min(ys)
    m = np.zeros((ny, nx), bool)
    cx = (np.arange(nx) + 0.5) * cell + ox
    for j in range(ny):
        y = (j + 0.5) * cell + oy + 1e-6
        for e in B["edges"]:
            for (x0, y0), (x1, y1) in zip(e[:-1], e[1:]):
                if (y0 > y) != (y1 > y):
                    m[j] ^= cx > x0 + (y - y0) / (y1 - y0) * (x1 - x0)
    return m


def solve_cut(P, parts, case, ta, mask):
    """sim/thermal.py's solve(), the cells outside the outline taken out"""
    ny, nx = mask.shape
    G = sum(TH.K_CU * t * f for t, f in TH.LAYERS) + TH.K_FR4 * TH.T_PCB
    A = (TH.CELL * 1e-3) ** 2
    q = np.zeros((ny, nx))
    for ref, w in P.items():
        if w <= 0 or ref not in parts:
            continue
        x0, x1, y0, y1, _ = parts[ref]
        i0, i1 = max(0, int(x0 / TH.CELL)), min(nx - 1, int(x1 / TH.CELL))
        j0, j1 = max(0, int(y0 / TH.CELL)), min(ny - 1, int(y1 / TH.CELL))
        s = mask[j0:j1 + 1, i0:i1 + 1]
        q[j0:j1 + 1, i0:i1 + 1] += w * s / max(1, s.sum())
    idx = np.arange(nx * ny).reshape(ny, nx)
    r, cc, v = [], [], []
    for a, b, ok in ((idx[:, :-1], idx[:, 1:], mask[:, :-1] & mask[:, 1:]), (idx[:-1, :], idx[1:, :], mask[:-1, :] & mask[1:, :])):
        a, b = a[ok], b[ok]
        r += [a, b, a, b]
        cc += [a, b, b, a]
        v += [np.full(a.size, G)] * 2 + [np.full(a.size, -G)] * 2
    Lap = sp.csr_matrix((np.concatenate(v), (np.concatenate(r), np.concatenate(cc))), shape=(nx * ny, nx * ny))
    on = mask.ravel().astype(float)
    tm = ta + 30.0
    for _ in range(10):
        ht, hb, tc = TH.air(case, tm, ta)
        M = Lap + sp.diags(np.where(on > 0, (ht + hb) * A, 1.0))
        T = spla.spsolve(M.tocsc(), q.ravel() + np.where(on > 0, (ht * ta + hb * tc) * A, ta)).reshape(ny, nx)
        mean = T[mask].mean()
        if abs(mean - tm) < 0.05:
            break
        tm = mean
    return T


def main():
    res = dict(current={}, heat={})
    for fixed in (False, True):
        for name, off in FITTINGS.items():
            t = {k: current(fixed, off, *a)[2]["12P0V"]["total"] for k, a in dict(typ=(False, True), typ_nofan=(False, False), max=(True, True)).items()}
            res["current"]["%s, %s" % (name, "corrected" if fixed else "as the model")] = t
            print("%-20s %-13s %5.0f mA typical (%.0f without the fan), %.1f W; every part at its maximum %5.0f mA" % (
                name, "corrected" if fixed else "as the model", t["typ"], t["typ_nofan"], t["typ"] * 0.012, t["max"]))
    for one in ("N2V5", "PMA3-83LN+", "ADL5380"):
        keep = dict(FIXES), globals()["N2V5_LOAD"]
        FIXES.clear()
        FIXES.update({k: v for k, v in keep[0].items() if k == one})
        if one != "N2V5":
            globals()["N2V5_LOAD"] = 84.0
        d = current(True, set())[2]["12P0V"]["total"] - current(False, set())[2]["12P0V"]["total"]
        FIXES.clear()
        FIXES.update(keep[0])
        globals()["N2V5_LOAD"] = keep[1]
        print("   of which %-11s %+.0f mA at 12 V" % (one, d))

    c, pend, tree = current(True, set())
    print("rails, corrected, D complete: 3V8_SW %.0f mA of 3000, 5V5_SW %.0f, N2V5 %.0f of 250" % (tree["3V8_SW"]["total"], tree["5V5_SW"]["total"], tree["N2V5"]["total"]))
    parts = TH.board_parts()
    B = FC.read_board_full(os.path.join(ROOT, "hardware", "CostasLink-FMC.kicad_pcb"))
    nx, ny = int(round(TH.W / TH.CELL)), int(round(TH.H / TH.CELL))
    mask = inside(B, nx, ny, TH.CELL)
    print("the outline covers %.0f %% of its bounding box (%.0f x %.0f mm)" % (100 * mask.mean(), TH.W, TH.H))
    TH.THETA = dict(TH.THETA, **NEW)

    def heat(fixed, off, jack=None):
        cc, pend, _ = current(fixed, off)
        build_model.build, keep = (lambda: cc), build_model.PENDING_LOADS
        build_model.PENDING_LOADS = pend
        try:
            return TH.dissipation(jack)
        finally:
            build_model.build, build_model.PENDING_LOADS = _build, keep
    for label, fixed, cut, jack, off in (("sim/thermal.py as it is, rev C's parts looked at too", False, False, None, set()),
                                         ("the real outline", False, True, None, set()),
                                         ("the real outline, corrected currents", True, True, None, set()),
                                         ("the same from a 15 V jack", True, True, 15.0, set()),
                                         ("the same, 12 V, without the tone", True, True, None, TONE)):
        P = heat(fixed, off, jack)[0]
        for v, ta in ((2.0, 25.0), (3.0, 25.0), (2.0, 40.0)):
            T = solve_cut(P, parts, v, ta, mask if cut else np.ones_like(mask))
            J = TH.junctions(T, P, parts)
            rows = {ref: dict(name=what, W=w, board=tb, junction=tj, tjmax=tjmax, board_limit=tbmax) for ref, what, w, nv, tb, tj, tjmax, tbmax in J}
            bad = [r for r, x in rows.items() if x["junction"] > x["tjmax"] - 10 or (x["board_limit"] and x["board"] > x["board_limit"])]
            res["heat"]["%s, %g m/s, %g C" % (label, v, ta)] = dict(watts=sum(P.values()), rows=rows, over=bad)
            print("%s, %g m/s, %g C: %.1f W; PA lead %.1f (limit 85); over: %s" % (label, v, ta, sum(P.values()), rows["U770"]["board"], " ".join(bad) or "none"))
            if ta == 25.0 and v == 2.0 and fixed and not jack and not off:
                for r in list(NEW) + ["U850", "U330", "U740", "U810"]:
                    x = rows[r]
                    print("     %-6s %-60s %.2f W  board %.1f  junction %.1f of %d" % (r, x["name"][:60], x["W"], x["board"], x["junction"], x["tjmax"]))
    json.dump(res, open(os.path.join(HERE, "power_heat.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
