#!/usr/bin/env python3
"""Independent 2-D FEM verification of sim/xsec.py's 50-ohm CPWG result."""
import json
import math
from pathlib import Path

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as sla

E0 = 8.854187817e-12
C0 = 299792458.0
H, ER, T = 0.2104, 4.4, 0.035
MASK_T, MASK_ER = 0.015, 3.8
OUT = Path(__file__).with_name("fem_xsec.json")


def axis(segments):
    values = [segments[0][0]]
    for a, b, step in segments:
        n = max(1, int(math.ceil((b - a) / step)))
        values.extend(np.linspace(a, b, n + 1)[1:])
    return np.array(values)


def capacitance(w, gap, dielectric=True):
    # Same electrical geometry and far boundaries as sim/xsec.py, independent mesh and energy functional.
    xmin, xmax = -w / 2 - 2.5, w / 2 + 2.5
    gp = w / 2 + gap
    xs = axis([(xmin, -gp, 0.05), (-gp, -w / 2, 0.005), (-w / 2, w / 2, 0.005),
               (w / 2, gp, 0.005), (gp, xmax, 0.05)])
    ytop = H + T + 2.0
    ys = axis([(0, H, 0.012), (H, H + T, 0.005), (H + T, H + T + MASK_T, 0.005),
               (H + T + MASK_T, ytop, 0.05)])
    nx, ny = len(xs), len(ys)
    xc, yc = (xs[:-1] + xs[1:]) / 2, (ys[:-1] + ys[1:]) / 2
    er = np.ones((ny - 1, nx - 1))
    if dielectric:
        er[yc < H, :] = ER
        er[(yc >= H) & (yc < H + T + MASK_T), :] = MASK_ER
    # Local linear-triangle matrices. Each rectangle is split along the same diagonal only for meshing;
    # the capacitance comes from the Galerkin energy, not a finite-difference charge sum.
    local = {}
    for orient in (0, 1):
        ke = []
        for tri in ((0, 1, 2), (0, 2, 3)) if orient == 0 else ((0, 1, 3), (1, 2, 3)):
            # Coordinates are filled per cell below; store triangle indices only.
            ke.append(tri)
        local[orient] = ke
    rows, cols, data = [], [], []
    # Process cell matrices in vectorized groups by dx/dy and orientation.
    for j in range(ny - 1):
        dy = ys[j + 1] - ys[j]
        for i in range(nx - 1):
            dx = xs[i + 1] - xs[i]
            n0 = j * nx + i
            nodes = [n0, n0 + 1, n0 + nx + 1, n0 + nx]  # bottom-left, bottom-right, top-right, top-left
            xy = [(0, 0), (dx, 0), (dx, dy), (0, dy)]
            for tri in local[0]:
                p = [xy[k] for k in tri]
                area = abs((p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) -
                           (p[2][0] - p[0][0]) * (p[1][1] - p[0][1])) / 2
                b = np.array([p[1][1] - p[2][1], p[2][1] - p[0][1], p[0][1] - p[1][1]]) / (2 * area)
                c = np.array([p[2][0] - p[1][0], p[0][0] - p[2][0], p[1][0] - p[0][0]]) / (2 * area)
                ke = area * (np.outer(b, b) + np.outer(c, c)) * er[j, i]
                nn = [nodes[k] for k in tri]
                for a in range(3):
                    for bidx in range(3):
                        rows.append(nn[a]); cols.append(nn[bidx]); data.append(ke[a, bidx])
    K = sp.coo_matrix((data, (rows, cols)), shape=(nx * ny, nx * ny)).tocsr()
    X, Y = np.meshgrid(xs, ys)
    fixed = np.zeros((ny, nx), bool)
    potential = np.zeros((ny, nx))
    fixed[0, :] = fixed[-1, :] = True
    fixed[:, 0] = fixed[:, -1] = True
    copper = (Y >= H - 1e-10) & (Y <= H + T + 1e-10)
    trace = copper & (X >= -w / 2 - 1e-10) & (X <= w / 2 + 1e-10)
    pours = copper & ((X <= -gp + 1e-10) | (X >= gp - 1e-10))
    fixed |= trace | pours
    potential[trace] = 1.0
    free = ~fixed.ravel()
    v = potential.ravel()
    rhs = -K[free][:, ~free] @ v[~free]
    v[free] = sla.spsolve(K[free][:, free].tocsc(), rhs)
    return float(E0 * (v @ (K @ v)))


def line(w, gap):
    c = capacitance(w, gap, True)
    cair = capacitance(w, gap, False)
    return 1 / (C0 * math.sqrt(c * cair)), c / cair, c, cair


def main():
    rows = []
    for gap, target_w in ((0.20, 0.282), (0.25, 0.300), (0.30, 0.318)):
        z, ee, c, ca = line(target_w, gap)
        rows.append({"gap_mm": gap, "project_width_mm": target_w, "fem_z0_ohm": z,
                     "fem_eps_eff": ee, "cap_f_per_m": c, "air_cap_f_per_m": ca})
        print(f"gap {gap:.2f} mm, w {target_w:.3f} mm: Z0 {z:.3f} ohm, eps_eff {ee:.4f}")
    # Independent width solve for the board's gap, by secant iteration.
    w0, w1 = 0.290, 0.310
    z0 = line(w0, 0.25)[0] - 50
    z1 = line(w1, 0.25)[0] - 50
    for _ in range(4):
        w2 = w1 - z1 * (w1 - w0) / (z1 - z0)
        z2 = line(w2, 0.25)[0] - 50
        w0, z0, w1, z1 = w1, z1, w2, z2
    solved = {"gap_mm": 0.25, "width_for_50_ohm_mm": w1, "residual_ohm": z1}
    print(json.dumps(solved))
    OUT.write_text(json.dumps({"method": "linear triangular FEM, Galerkin energy", "rows": rows,
                               "solved": solved}, indent=2))


if __name__ == "__main__":
    main()
