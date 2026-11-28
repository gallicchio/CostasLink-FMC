#!/usr/bin/env python3
"""The impedance and delay of a track, or of a coupled pair of tracks, on any copper layer of the eight-layer stack,
by a 2D quasi-static field solve (finite differences, Laplace with the layered dielectric; the per-unit-length
capacitance with and without the dielectric gives the impedance and the effective permittivity of each mode).

    python3 sim/pair_xsec.py            prints the board's geometries and writes sim/pair_xsec_result.json

The stack (docs/research/JLC_8LAYER_STACK.md, JLC08161H-7628; er 4.4 for the 7628 prepreg and 4.6 for the cores,
JLCPCB's figures):

    F    35 um, under 15 um of solder mask (er 3.8)        microstrip over In1, 0.2104 mm of prepreg
    In1  ground
    In2  15.2 um, on the core's lower face                 stripline: 0.2 mm of core to In1, 0.2104 mm of prepreg to In3
    In3  ground
    In4  the supplies
    In5  15.2 um, on the core's upper face                 stripline: 0.2104 mm of prepreg to In4, 0.2 mm of core to In6
    In6  ground
    B    as F, over In6

`pair(layer, w, s)` gives the odd and even modes of two tracks w wide, s apart; `single(layer, w)` one track;
`single(layer, w, pours=gap)` the top layer's 50 ohm line with its ground pours (sim/xsec.py's case: main() stops
if the two solvers differ by more than 1.5 ohm on it; they differ by the coarser grid's rounding of the width). Grid 5 um. Not modelled: the etched tracks' sloping sides, the
weave. JLCPCB holds track width to +-20 % and the impedance of a controlled stack-up to +-10 %.
"""
import json
import os
import sys

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

HERE = os.path.dirname(os.path.abspath(__file__))
E0 = 8.854187817e-12
C0 = 299792458.0
PP, CORE = (0.2104, 4.4), (0.2, 4.6)          # thickness mm, er
T_OUT, T_IN = 0.035, 0.0152
MASK_T, MASK_ER = 0.015, 3.8


def _solve(nx, ny, dx, fixed, val, epc):
    """Potentials for the fixed nodes' values; returns phi. epc: permittivity per cell, (ny-1, nx-1)."""
    idx = -np.ones((ny, nx), int)
    free = ~fixed
    idx[free] = np.arange(free.sum())
    e = np.ones((ny + 1, nx + 1))
    e[1:-1, 1:-1] = epc                      # padded so that every node has four cells round it
    aE = (e[:-1, 1:] + e[1:, 1:]) / 2        # for node (j, i): cells (j-1, i) and (j, i) in epc's indexing
    aW = (e[:-1, :-1] + e[1:, :-1]) / 2
    aN = (e[1:, :-1] + e[1:, 1:]) / 2
    aS = (e[:-1, :-1] + e[:-1, 1:]) / 2
    rows, cols, vals = [], [], []
    rhs = np.zeros(free.sum())
    jj, ii = np.nonzero(free)
    k = idx[jj, ii]
    diag = np.zeros(len(k))
    for dj, di, a in ((0, 1, aE), (0, -1, aW), (1, 0, aN), (-1, 0, aS)):
        j2, i2 = jj + dj, ii + di
        ok = (j2 >= 0) & (j2 < ny) & (i2 >= 0) & (i2 < nx)
        c = a[jj, ii]
        diag += np.where(ok, c, 0.0)
        f2 = np.zeros(len(k), bool)
        f2[ok] = fixed[j2[ok], i2[ok]]
        m = ok & ~f2
        rows.append(k[m]); cols.append(idx[j2[m], i2[m]]); vals.append(-c[m])
        m = ok & f2
        np.add.at(rhs, k[m], c[m] * val[j2[m], i2[m]])
    rows.append(k); cols.append(k); vals.append(diag)
    A = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(len(k), len(k)))
    phi = val.copy()
    phi[free] = spla.spsolve(A.tocsc(), rhs)
    return phi, (aE, aW, aN, aS)


def _charge(phi, coef, owner, k):
    """The charge per metre on conductor k (in units of E0): the flux out of its nodes."""
    aE, aW, aN, aS = coef
    ny, nx = phi.shape
    q = 0.0
    jj, ii = np.nonzero(owner == k)
    for dj, di, a in ((0, 1, aE), (0, -1, aW), (1, 0, aN), (-1, 0, aS)):
        j2, i2 = jj + dj, ii + di
        ok = (j2 >= 0) & (j2 < ny) & (i2 >= 0) & (i2 < nx)
        q += float(np.sum(a[jj[ok], ii[ok]] * (phi[jj[ok], ii[ok]] - phi[j2[ok], i2[ok]])))
    return q * E0


def _section(layer, tracks, pours=None, dx=None, span=2.0):
    """tracks: [(x_left, x_right, volts)]; pours: (x of the left pour's edge, x of the right pour's edge) on the
    same layer, grounded, or None. Returns the charge on each track with the dielectric and with air."""
    inner = layer in ("In2", "In5")
    dx = dx or 0.005                         # every width, gap and thickness here is a whole number of cells
    x0 = np.floor((min(a for a, b, v in tracks) - span) / dx + 1e-6) * dx
    x1 = max(b for a, b, v in tracks) + span
    off = (min(a for a, b, v in tracks) - x0) / dx
    x0 += (off - round(off)) * dx              # the tracks' edges on grid nodes
    nx = int(round((x1 - x0) / dx)) + 1
    xs = x0 + dx * np.arange(nx)
    if inner:
        # y up from the lower plane. In2: prepreg below (to In3), core above (to In1), the track at the top of the
        # prepreg. In5 is the same turned over (prepreg to In4 above): the same numbers.
        hp, hc = PP[0], CORE[0]
        ny = int(round((hp + hc) / dx)) + 1
        jp = int(round(hp / dx))                       # the core's lower face
        jt0 = jp - max(1, int(round(T_IN / dx)))       # the track hangs under it, in the prepreg
        epc = np.ones((ny - 1, nx - 1)) * PP[1]
        epc[jp:, :] = CORE[1]
        rows = slice(jt0, jp + 1)
        top_wall = True
    else:
        h = PP[0]
        ytop = h + T_OUT + 2.0
        ny = int(round(ytop / dx)) + 1
        jh = int(round(h / dx))
        jt = jh + max(1, int(round(T_OUT / dx)))
        epc = np.ones((ny - 1, nx - 1))
        epc[:jh, :] = PP[1]
        rows = slice(jh, jt + 1)
        top_wall = True
    fixed = np.zeros((ny, nx), bool)
    val = np.zeros((ny, nx))
    owner = -np.ones((ny, nx), int)
    fixed[0, :] = True
    fixed[-1, :] = top_wall
    fixed[:, 0] = fixed[:, -1] = True
    for k, (a, b, v) in enumerate(tracks):
        ia, ib = np.searchsorted(xs, a - 1e-9), np.searchsorted(xs, b + 1e-9) - 1
        fixed[rows, ia:ib + 1] = True
        val[rows, ia:ib + 1] = v
        owner[rows, ia:ib + 1] = k
    if pours is not None:
        fixed[rows, xs <= pours[0] + 1e-9] = True
        fixed[rows, xs >= pours[1] - 1e-9] = True
    if not inner:
        # the mask as sim/xsec.py has it: from the laminate to 15 um above the copper, so the gaps are full of it
        # (a 15 um skin that follows the copper down into the gaps gives 2.6 ohm more on the 50 ohm line: the truth
        # is between the two, and the board's lines were sized with this one)
        epc[jh:jt + max(1, int(round(MASK_T / dx))), :] = MASK_ER
    out = []
    for e in (epc, np.ones_like(epc)):
        phi, coef = _solve(nx, ny, dx, fixed, val, e)
        out.append([_charge(phi, coef, owner, k) for k in range(len(tracks))])
    return out


def single(layer, w, pours=None):
    """One track: (Z0 ohm, effective permittivity, ps/mm). pours: the gap to a ground pour on each side, or None."""
    p = (-w / 2 - pours, w / 2 + pours) if pours else None
    (q,), (qa,) = _section(layer, [(-w / 2, w / 2, 1.0)], p)
    z = 1.0 / (C0 * np.sqrt(q * qa))
    ee = q / qa
    return float(z), float(ee), float(np.sqrt(ee) / C0 * 1e9)


def pair(layer, w, s, pours=None):
    """Two tracks w wide, s apart: dict of Zdiff, Zodd, Zeven, the odd mode's ps/mm, the coupling (Zeven - Zodd) /
    (Zeven + Zodd)."""
    tr = lambda v2: [(-s / 2 - w, -s / 2, 1.0), (s / 2, s / 2 + w, v2)]
    p = (-s / 2 - w - pours, s / 2 + w + pours) if pours else None
    r = {}
    for name, v2 in (("odd", -1.0), ("even", 1.0)):
        (q, _), (qa, _) = _section(layer, tr(v2), p)
        r["z" + name] = 1.0 / (C0 * np.sqrt(q * qa))
        r["ps_mm_" + name] = np.sqrt(q / qa) / C0 * 1e9
    r["zdiff"] = 2 * r["zodd"]
    r["k"] = (r["zeven"] - r["zodd"]) / (r["zeven"] + r["zodd"])
    return {k: float(v) for k, v in r.items()}


def crosstalk(layer, w, s, gap):
    """Two pairs (w, s) with `gap` between their nearest tracks: the differential voltage induced on the quiet
    pair's near end as a fraction of the driven pair's (backward, saturated), from the four tracks' capacitance
    and inductance matrices: (Kb, the forward coefficient in ps/mm of coupled length per unit rise)."""
    xs = [-gap / 2 - 2 * w - s, -gap / 2 - w, gap / 2, gap / 2 + w + s]
    tr = [(x, x + w) for x in xs]
    n = 4
    Cm, Ca = np.zeros((n, n)), np.zeros((n, n))
    for k in range(n):
        q, qa = _section(layer, [(a, b, 1.0 if i == k else 0.0) for i, (a, b) in enumerate(tr)])
        Cm[:, k], Ca[:, k] = q, qa
    L = np.linalg.inv(Ca) / C0 ** 2
    d = np.array([1.0, -1.0]) / np.sqrt(2)
    # differential-to-differential mutual terms between pair A (tracks 0, 1) and pair B (tracks 2, 3)
    cA = d @ Cm[:2, :2] @ d
    cm = d @ Cm[:2, 2:] @ d
    lA = d @ L[:2, :2] @ d
    lm = d @ L[:2, 2:] @ d
    kb = 0.25 * (lm / lA - cm / cA)            # cm is negative for capacitive coupling
    kf = 0.5 * (lm / lA + cm / cA) * np.sqrt(lA * cA) * 1e9 * 1e-3 * 1e3   # ps per mm
    return float(abs(kb)), float(kf)


def main():
    out = {}
    sys.path.insert(0, HERE)
    import xsec
    z_old = xsec.line(0.30, 0.25)[0]
    z_new = single("F", 0.30, 0.25)[0]
    assert abs(z_old - z_new) < 1.5, (z_old, z_new)
    print("the top layer's 50 ohm line: %.1f ohm by sim/xsec.py (8.75 um grid, the track's edges between nodes), "
          "%.1f ohm here (5 um grid, edges on nodes)" % (z_old, z_new))
    print("one track:")
    for layer, w, pours, what in (("F", 0.30, 0.25, "the 50 ohm line on the top, with its ground 0.25 mm either side (sim/xsec.py: 49.8)"),
                                  ("F", 0.36, None, "a 50 ohm line on an outer layer without ground beside it"),
                                  ("In2", 0.15, None, "the board's 0.15 mm stripline"),
                                  ("In2", 0.13, None, ""), ("In2", 0.10, None, "the router's narrow track"),
                                  ("In2", 0.30, None, "a 0.30 mm track taken inside without narrowing"),
                                  ("F", 0.10, None, "a 0.10 mm track on an outer layer"), ("F", 0.15, None, "")):
        z, ee, ps = single(layer, w, pours)
        out["single %s %.2f%s" % (layer, w, " cpw" if pours else "")] = dict(z=round(z, 1), ps_mm=round(ps, 2))
        print("   %-4s %.2f mm%-22s %5.1f ohm  %.2f ps/mm   %s" % (layer, w, " (gap %.2f to ground)" % pours if pours else "", z, ps, what))
    print("a pair:")
    for layer, w, s in (("In2", 0.10, 0.10), ("In2", 0.10, 0.15), ("In2", 0.11, 0.15), ("In2", 0.12, 0.15), ("In2", 0.12, 0.18),
                        ("In2", 0.12, 0.20), ("In2", 0.13, 0.20), ("In2", 0.13, 0.25), ("In2", 0.14, 0.25), ("In2", 0.15, 0.30),
                        ("F", 0.10, 0.10), ("F", 0.15, 0.15), ("F", 0.16, 0.15), ("F", 0.18, 0.15), ("F", 0.18, 0.20),
                        ("F", 0.20, 0.15), ("F", 0.20, 0.20), ("F", 0.20, 0.25), ("F", 0.22, 0.25)):
        r = pair(layer, w, s)
        out["pair %s %.2f/%.2f" % (layer, w, s)] = {k: round(v, 2) for k, v in r.items()}
        print("   %-4s %.2f mm tracks %.2f apart: %6.1f ohm between them (odd %.1f, even %.1f), %.2f ps/mm, coupling %.2f"
              % (layer, w, s, r["zdiff"], r["zodd"], r["zeven"], r["ps_mm_odd"], r["k"]))
    json.dump(out, open(os.path.join(HERE, "pair_xsec_result.json"), "w"), indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
