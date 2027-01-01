#!/usr/bin/env python3
"""S1: the board's temperatures, from the circuit model's currents and the routed board's placement.

    python3 sim/thermal.py [--jack 15] [--pa 1.4] [--list] [--pcb board.kicad_pcb]

Each part's dissipation from gen/build_model.py (typical currents, as tools/rail_drop.py reads them): a load takes
its rail's voltage times its current; a linear regulator its drop times what its rail carries; a buck its output
power times (1/efficiency - 1), a quarter of it in the inductor; the charge pump what comes in less what it gives; the eFuses
their drop; the loads that no part's definition carries stand where HEAT says. The sum is held against the watts that come in. --jack
runs the card from the DC jack at that voltage, both mast feeds loaded: D350 and U350 then warm, not U200, and the 8 V regulator's
drop grows; --pa sets the PA's dissipation.

The board is a plate: 0.5 mm cells, its in-plane conductance the stack's copper (gen/stack.py's layers at the
copper fractions below) and FR-4, losing heat from both faces to the air at a film coefficient (convection by the
horizontal-plate correlations, iterated on the plate's own mean rise, and radiation at emissivity 0.9). Each hot
part's junction sits above the plate under it by its maker's junction-to-board figure (psi_JB or R_theta_JB, from its
data sheet; the RF amplifiers' from their thermal resistance to the paddle). Cases: still air on the bench (the card
on its carrier, the bottom face 10 mm over the carrier's own board, which radiates back), and air moving at 1, 2 and
3 m/s along the card's length or across its width. Ambient 25 C, and 40 C for a closed box. Air across the card
cools it better than the same air along it: a laminar film thickens with the way the air has come over the plate,
68.5 mm across and 213 mm along (the plate's own mean film goes as one over the root of that length).

The gate (tools/final_checks.py, from the carrier and from 15 V at the jack): the README asks for a fan blowing across the
card at 2 m/s or more, so every part must be within its limits in those cases (GATED); the others are printed for the
record. (Until 2026-12-28 the gate was 2 m/s along the card, and until 2026-12-31 3 m/s along it passed too: with every
watt in its place the PA's lead is over its 85 C there.) The plate is the
board's own outline, read from its Edge.Cuts; a part that falls outside it, or a temperature that is not a number, is
an error. (Until 2026-12-16 the plate was a constant 120 mm, left from before the board grew to 168 mm: nine of the
parts were off it, their temperatures NaN, and NaN is never over a limit. Design review round 1: Kimi K3.1 Pro's
G3-1, GPT-6.3 Astra's T1.)

Only the cells inside the outline are board (INSIDE). Rev C is a T: its tongue is 41 mm of the 68.5 mm width, so 8 % of
the outline's box is air, and the PA stands at one of the two missing corners. Until 2026-12-28 the whole box was
cooled as copper: the PA's lead read 82 C at 2 m/s where the real outline gives 87 (found by sim/circuit/power_heat.py).

What it leaves out, each on the safe side: heat into the carrier through the FMC connector's 160 pins and the
standoffs, into the jacks and cables, and the RF power that leaves through the antenna jack (up to 0.25 W).
"""
import argparse
import collections
import math
import os
import sys

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
sys.path.insert(0, os.path.join(ROOT, "mfg"))

W, H = None, None                   # mm, the plate's box: set from the board's Edge.Cuts by board_parts()
INSIDE = None                       # (ny, nx) of CELL: which cells of that box are board, set there too
CELL = 0.5
K_CU, K_FR4 = 390.0, 0.30           # W/m/K
T_PCB = 1.6e-3
# copper per layer (thickness in m, the share of the layer that is copper): outer 1 oz, inner 0.5 oz; the shares
# measured on the routed board of build/capF8 (filled zones, tracks, vias and pads merged, over the outline's box,
# 2026-12-10; on 2b5f059's, 2026-12-08, each was within 0.005 of these)
import stack as ST                                                      # noqa: E402
LAYERS = list(zip([t * 1e-3 for _, kind, t in ST.STACKUP if kind == "copper"], (0.733, 0.936, 0.798, 0.943, 0.843, 0.814, 0.943, 0.776)))
SIGMA, EPS = 5.67e-8, 0.9
GAP = 10e-3                         # m, the card's bottom face over the carrier's board (VITA 57.1's 10 mm stack)
CARRIER_RISE = 10.0                 # C, the carrier's board over the room (it has its own FPGA and regulators)
VIA_TO_PLANES = 25.0                # C/W, one 0.25 mm via from a paddle to the stack's planes (18 um plating, ~0.12 mm)
NO_VIA = 17.0                       # C/W, a paddle with no via: spreading out through the top's 1 oz copper (0.7 to 3 mm)

# junction (or channel) to board, C/W, from each maker's data sheet (datasheets/txt), and the limits: (theta, what
# theta is, junction limit, board limit, part). A paddle's figure (theta_JC) adds its vias (VIA_TO_PLANES / n).
# The board limit is where a sheet rates the part by its case or lead (the PA's ground lead 85 C) or by ambient
# (the RF chips' -40 to +85 C, read here as the board round them).
THETA = {
    "U770": (46.3, "lead", 150, 85, "PMA3-83MP+ PA (junction to ground lead; lead -40 to +85 C)"),
    "U760": (47.0, "lead", 150, 105, "PMA3-83LN+ driver"),
    "U810": (47.0, "lead", 150, 105, "PMA3-83LN+ first LNA"),
    "U830": (47.0, "lead", 150, 105, "PMA3-83LN+ second LNA"),
    "U850": (2.5, "paddle", 150, 85, "ADL5380 demodulator (theta_JC)"),
    "U740": (2.5, "paddle", 150, 85, "ADL5375 modulator (theta_JC as the ADL5380's: the sheet gives theta_JA only)"),
    "U500": (1.7, "paddle", 150, 85, "MAX2871 synthesizer, receive"),
    "U520": (1.7, "paddle", 150, 85, "MAX2871 synthesizer, transmit"),
    "U210": (11.9, "psi", 125, None, "TPS7A4700 8 V regulator (psi_JB)"),
    "U220": (19.1, "psi", 125, None, "TPS7A9401 5 V receive (R_theta_JB)"),
    "U230": (19.1, "psi", 125, None, "TPS7A9401 5 V transmit"),
    "U240": (19.1, "psi", 125, None, "TPS7A9401 5 V analog"),
    "U250": (19.1, "psi", 125, None, "TPS7A9401 2.5 V"),
    "U320": (19.2, "psi", 150, None, "TPS62933F 5.5 V buck (psi_JB)"),
    "U330": (19.2, "psi", 150, None, "TPS62933F 3.8 V buck"),
    "U310": (54.1, "psi", 125, None, "TPS7A2018 1.8 V (psi_JB, SOT-23-5)"),
    "U340": (38.0, "psi", 125, None, "LM27761 -2.5 V charge pump (psi_JB)"),
    "D350": (20.0, "psi", 125, None, "SS34 behind the DC jack (junction to lead: a guess, its sheet has 70 to ambient)"),
    # rev C's parts (datasheets/revC and datasheets/txt). The MC100EP52's sheet gives junction to ambient (190) and to
    # case (41 to 44) only: 110 to the board is a guess between them. The Si549's is its junction to ambient, which
    # is too high for a part on copper, so safe.
    "U1670": (12.0, "paddle", 125, 85, "NB7L1008 fan-out, the tone's gate (theta_JC)"),
    "U1720": (6.0, "paddle", 150, 105, "LTC5510 mixer, the transmit monitor (theta_JC)"),
    "U1530": (110.0, "psi", 125, 85, "MC100EP52 flip-flop (a guess: the sheet has theta_JA 190, theta_JC 44)"),
    "U1540": (110.0, "psi", 125, 85, "MC100EP52 flip-flop (the same guess)"),
    "U1550": (110.0, "psi", 125, 85, "MC100EP52 flip-flop (the same guess)"),
    "U1520": (23.6, "psi", 125, 105, "LMK1D1204 fan-out (psi_JB)"),
    "U1535": (25.6, "psi", 125, 85, "LMK00105 buffer (psi_JB)"),
    "U1545": (25.6, "psi", 125, 85, "LMK00105 buffer"),
    "U1555": (25.6, "psi", 125, 85, "LMK00105 buffer"),
    "Y1510": (55.0, "psi", 125, 85, "Si549 station clock (its theta_JA, so high)"),
    "U1500": (19.1, "psi", 125, None, "TPS7A9401 3.3 V station clock"),
    "U1590": (19.1, "psi", 125, None, "TPS7A9401 3.3 V clock drivers"),
    "U1660": (19.1, "psi", 125, None, "TPS7A9401 3.3 V tone"),
}


def volts(c, net):
    """a net's voltage: its rail's nominal, or the rail behind it (beads, series resistors)"""
    n = net
    while n not in c.rails and n in c.derived:
        n = c.derived[n][0]
    r = c.rails.get(n)
    return abs(r.nom) if r else None


# where the loads that the parts' definitions do not carry (gen/build_model.py PENDING_LOADS) turn into heat, in its order: each in equal parts, or nowhere on the board
HEAT = {"N2V5": [("U1000", "U1010", "U1020", "U1040", "U1050", "U1060", "U650"), ("U652", "U1001", "U1021", "U1041", "U1061")],
        "3V3_PLL_RX": [("U500",)], "3V3_PLL_TX": [("U520",)], "5V0_A": [("U860", "U870")],          # the amplifiers drive the dividers beside them
        "3V3_D": [tuple("D%d" % k for k in range(1211, 1218))], "FAN_12V": [None]}
FEEDS_A = 2 * 0.36                  # A, both mast feeds at the load that DESIGN_NOTES plans for, through D350 and their own switches
V_SS34, R_EFUSE = 0.45, 0.028       # V at some 2 A (its curve), ohm (TPS25947's typical; the mast switches' and U350's)


def dissipation(jack=None, pa=None):
    """{ref: W}, the watts that come in, the model, and the watts that leave by a connector. Every watt once: main() stops when they do not add up (until 2026-12-31 0.9 W of 15.4 had no place)."""
    import build_model
    c = build_model.build()
    tree = c.tree(build_model.PENDING_LOADS)
    made = {(g["ref"], g["pin"]) for g in c.regs.values()} | c.also_made
    P = collections.defaultdict(float)
    for inst in c.parts.values():
        if inst.dnp:
            continue
        for sname, ma in inst.type.current.items():
            if (inst.ref, sname) in made or not ma:
                continue
            net = inst.net[inst.type.by_name[sname][0].num]
            v = volts(c, net)
            if v:
                P[inst.ref] += v * ma / 1000.0
    off = 0.0
    for net, rows in build_model.PENDING_LOADS.items():
        for (what, ma), refs in zip(rows, HEAT[net], strict=True):
            w = volts(c, net) * ma / 1000.0
            off += 0.0 if refs else w
            for r in refs or ():
                P[r] += w / len(refs)
    vin = {}
    for rail, g in c.regs.items():
        vin[rail] = c.rails[g["parent"]].nom if g["parent"] in c.rails else None
    bus = jack - V_SS34 - 0.05 if jack else 12.0
    for rail, g in c.regs.items():
        if g["parent"] == "12V_BUS":
            vin[rail] = bus
    inductor = {"5V5_SW": "L320", "3V8_SW": "L330"}
    for rail, g in c.regs.items():
        i = tree.get(rail, {}).get("total", 0.0) / 1000.0
        vo = abs(c.rails[rail].nom)
        if g["kind"] == "ldo":
            P[g["ref"]] += max(0.0, (vin[rail] or vo) - vo) * i
        elif g["kind"] == "buck":
            loss = vo * i * (1.0 / g["eff"] - 1.0)
            P[g["ref"]] += 0.75 * loss
            P[inductor[rail]] += 0.25 * loss
        elif g["kind"] == "inverter":                     # a charge pump: what comes in (model.tree's 1.1 of what goes out) at the input's volts, less what it gives
            P[g["ref"]] += (1.1 * vin[rail] - vo) * i
    if pa is not None:
        off -= pa - P["U770"]                             # asked for by hand: the sum below is not to trip over it
        P["U770"] = pa
    # the way in. From the carrier: U200's 0.1 V. From the jack: D350 and U350, and the bucks take less current from a higher bus
    amps = sum(a * (12.0 / bus if c.regs[k]["kind"] == "buck" else 1.0) for k, a in tree["12V_BUS"]["feeds"]) / 1000.0 + tree["12V_BUS"]["own"] / 1000.0
    if jack:
        off *= bus / 12.0
        P["D350"] += V_SS34 * (amps + FEEDS_A)
        P["U350"] += R_EFUSE * amps ** 2
        for r in ("U1301", "U1351"):
            P[r] += R_EFUSE * (FEEDS_A / 2) ** 2
        total_in = bus * amps + V_SS34 * (amps + FEEDS_A) + R_EFUSE * (amps ** 2 + FEEDS_A ** 2 / 2)          # the mast units' own watts come in and go out again
    else:
        P["U200"] += c.regs["12V_BUS"]["dropout"] * amps
        total_in = (bus + c.regs["12V_BUS"]["dropout"]) * amps
    return dict(P), total_in, c, off


def board_parts(pcb=None):
    """{ref: (x0, x1, y0, y1) of its pads in mm from the board's top-left corner, the number of vias in its largest
    pad (its paddle)}"""
    import footprint_check as FC
    B = FC.read_board_full(pcb or os.path.join(ROOT, "hardware", "CostasLink-FMC.kicad_pcb"))
    xs = [x for e in B["edges"] for x, _ in e]
    ys = [y for e in B["edges"] for _, y in e]
    ox, oy = min(xs), min(ys)
    global W, H, INSIDE
    W, H = max(xs) - ox, max(ys) - oy
    nx, ny = int(round(W / CELL)), int(round(H / CELL))
    INSIDE = np.zeros((ny, nx), bool)                     # a cell is board if a ray from its centre crosses the
    cx = (np.arange(nx) + 0.5) * CELL + ox                # outline an odd number of times
    for j in range(ny):
        y = (j + 0.5) * CELL + oy + 1e-6
        for e in B["edges"]:
            for (xa, ya), (xb, yb) in zip(e[:-1], e[1:]):
                if (ya > y) != (yb > y):
                    INSIDE[j] ^= cx > xa + (y - ya) / (yb - ya) * (xb - xa)
    out = {}
    for f in B["fps"]:
        pads = [p for p in f["pads"] if any(l.endswith(".Cu") for l in p["layers"])]
        if not pads:
            continue
        pts = []
        for p in pads:
            for sx in (-0.5, 0.5):
                for sy in (-0.5, 0.5):
                    pts.append(FC.to_board(p["x"] + sx * p["w"], p["y"] + sy * p["h"], f["at"], f["layer"]))
        big = max(pads, key=lambda p: p["w"] * p["h"])
        a = math.radians(f["at"][2])
        n = 0
        for vx, vy, _, _ in B["vias"]:
            dx, dy = vx - f["at"][0], vy - f["at"][1]
            lx, ly = dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)
            if abs(lx - big["x"]) <= big["w"] / 2 and abs(ly - big["y"]) <= big["h"] / 2:
                n += 1
        out[f["ref"]] = (min(x for x, _ in pts) - ox, max(x for x, _ in pts) - ox,
                         min(y for _, y in pts) - oy, max(y for _, y in pts) - oy, n)
    return out


def air(case, tm, ta, across=False):
    """(h_top, h_bottom) in W/m2/K at the plate's mean temperature tm, C: convection plus radiation"""
    Tf = 273.15 + (tm + ta) / 2
    k, nu, al, pr = 0.0263 + 7.6e-5 * (Tf - 300), 1.57e-5 + 9.6e-8 * (Tf - 300), 2.22e-5 + 1.35e-7 * (Tf - 300), 0.71
    dT = max(tm - ta, 0.5)
    L = INSIDE.sum() * CELL ** 2 / (2 * (W + H)) * 1e-3   # the board's area over its perimeter (a T's is its box's)
    Ra = 9.81 / Tf * dT * L ** 3 / (nu * al)
    top = 0.54 * k / L * Ra ** 0.25                       # hot face up (laminar)
    tc = ta + CARRIER_RISE
    bot = k / GAP                                         # the still layer between the card and the carrier
    if case > 0:                                          # air at `case` m/s along the card's length or across
        Lf = (H if across else W) * 1e-3                  # its width, both faces: a laminar plate's mean film
        fz = 0.664 * k / Lf * (case * Lf / nu) ** 0.5 * pr ** (1 / 3.0)
        top, bot = max(top, fz), max(bot, fz)
    T, Ta, Tc = 273.15 + tm, 273.15 + ta, 273.15 + tc
    rtop = EPS * SIGMA * (T ** 4 - Ta ** 4) / max(T - Ta, 0.5)
    e2 = 1 / (1 / EPS + 1 / EPS - 1)
    rbot = e2 * SIGMA * (T ** 4 - Tc ** 4) / max(T - Tc, 0.5)
    return top + rtop, bot + rbot, tc


def solve(P, parts, case, ta, across=False):
    nx, ny = int(round(W / CELL)), int(round(H / CELL))
    G = sum(K_CU * t * f for t, f in LAYERS) + K_FR4 * T_PCB      # W/K per square
    A = (CELL * 1e-3) ** 2
    q = np.zeros((ny, nx))
    for ref, w in P.items():
        if w <= 0:
            continue
        if ref not in parts:
            if w >= 0.03:
                raise SystemExit("thermal: FAIL: %s dissipates %.2f W and is not on the board" % (ref, w))
            continue
        x0, x1, y0, y1, _ = parts[ref]
        if x0 < -0.5 or y0 < -0.5 or x1 > W + 0.5 or y1 > H + 0.5:
            raise SystemExit("thermal: FAIL: %s at x %.1f-%.1f, y %.1f-%.1f is off the %.1f x %.1f mm plate"
                             % (ref, x0, x1, y0, y1, W, H))
        i0, i1 = max(0, int(x0 / CELL)), min(nx - 1, int(x1 / CELL))
        j0, j1 = max(0, int(y0 / CELL)), min(ny - 1, int(y1 / CELL))
        on = INSIDE[j0:j1 + 1, i0:i1 + 1]
        if not on.any():
            if w >= 0.03:
                raise SystemExit("thermal: FAIL: %s dissipates %.2f W and stands outside the board's outline" % (ref, w))
            continue
        q[j0:j1 + 1, i0:i1 + 1] += w * on / on.sum()
    idx = np.arange(nx * ny).reshape(ny, nx)
    rows, cols, vals = [], [], []
    for a, b, ok in ((idx[:, :-1], idx[:, 1:], INSIDE[:, :-1] & INSIDE[:, 1:]),      # heat flows only from board to board
                     (idx[:-1, :], idx[1:, :], INSIDE[:-1, :] & INSIDE[1:, :])):
        a, b = a[ok], b[ok]
        rows += [a, b, a, b]
        cols += [a, b, b, a]
        vals += [np.full(a.size, G), np.full(a.size, G), np.full(a.size, -G), np.full(a.size, -G)]
    Lap = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(nx * ny, nx * ny))
    on = INSIDE.ravel()
    tm = ta + 30.0
    for _ in range(10):
        ht, hb, tc = air(case, tm, ta, across)
        # a cell outside the outline is air at the room's temperature and joins nothing
        M = Lap + sp.diags(np.where(on, (ht + hb) * A, 1.0))
        T = spla.spsolve(M.tocsc(), q.ravel() + np.where(on, (ht * ta + hb * tc) * A, ta)).reshape(ny, nx)
        mean = T[INSIDE].mean()
        if abs(mean - tm) < 0.05:
            break
        tm = mean
    return T, (ht, hb)


def junctions(T, P, parts):
    out = []
    for ref, (th, kind, tjmax, tbmax, what) in THETA.items():
        if ref not in parts:
            continue
        x0, x1, y0, y1, nv = parts[ref]
        sl = (slice(int(y0 / CELL), int(y1 / CELL) + 1), slice(int(x0 / CELL), int(x1 / CELL) + 1))
        cells = T[sl][INSIDE[sl]]
        if cells.size == 0 or not np.all(np.isfinite(cells)):
            raise SystemExit("thermal: FAIL: no board temperature under %s (off the plate, or not a number)" % ref)
        tb = cells.mean()
        w = P.get(ref, 0.0)
        rp = VIA_TO_PLANES / nv if nv else NO_VIA            # the paddle (or ground lead) to the planes
        if kind == "lead":                                    # the maker rates the lead: it sits above the plate
            tb = tb + w * rp
            tj = tb + w * th
        elif kind == "paddle":
            tj = tb + w * (th + rp)
        else:
            tj = tb + w * th
        out.append((ref, what, w, nv, tb, tj, tjmax, tbmax))
    return out


# (name, m/s, ambient C, across the width, gated)
CASES = [("still air, 25 C", 0, 25.0, False, False), ("still air, 40 C (a closed box)", 0, 40.0, False, False),
         ("1 m/s along the card, 25 C", 1.0, 25.0, False, False), ("2 m/s along the card, 25 C", 2.0, 25.0, False, False),
         ("3 m/s along the card, 25 C", 3.0, 25.0, False, False), ("4 m/s along the card, 25 C", 4.0, 25.0, False, False), ("2 m/s across the card, 25 C", 2.0, 25.0, True, True),
         ("3 m/s across the card, 25 C", 3.0, 25.0, True, True)]
REQUIRED = "a fan across the card at 2 m/s or more"       # the README's words


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jack", type=float)
    ap.add_argument("--pa", type=float)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--pcb", help="the board to read the placement and paddle vias from (default the project's)")
    a = ap.parse_args()
    P, total_in, c, off = dissipation(a.jack, a.pa)
    tot = sum(P.values())
    print("dissipated on the board: %.2f W of %.2f W in from %s; %.2f W leave it by the fan's header" % (tot, total_in, "%g V at the jack" % a.jack if a.jack else "the carrier's 12 V", off))
    if abs(total_in - tot - off) > 0.02 * total_in:
        raise SystemExit("thermal: FAIL: %.2f W come in and %.2f W are placed" % (total_in, tot + off))
    if a.list:
        for ref, w in sorted(P.items(), key=lambda kv: -kv[1]):
            if w >= 0.03:
                print("  %-6s %-22s %.3f W" % (ref, c.parts[ref].value[:22] if ref in c.parts else "?", w))
    parts = board_parts(a.pcb)
    print("the plate: the board's outline (Edge.Cuts), %.0f %% of its %.1f x %.1f mm box; %d hot parts on it"
          % (100.0 * INSIDE.mean(), W, H, sum(1 for r in THETA if r in parts)))
    missing = [r for r in THETA if r not in parts]
    if missing:
        raise SystemExit("thermal: FAIL: not on the board: %s" % " ".join(missing))
    worst, info = [], []
    for name, v, ta, across, gated in CASES:
        T, (ht, hb) = solve(P, parts, v, ta, across)
        print("\n%s: the board %.1f C mean, %.1f C at its hottest (film %.1f / %.1f W/m2/K top / bottom)"
              % (name, T[INSIDE].mean(), T[INSIDE].max(), ht, hb))
        for ref, what, w, nv, tb, tj, tjmax, tbmax in junctions(T, P, parts):
            bad = tj > tjmax - 10 or (tbmax is not None and tb > tbmax)
            if bad:
                (worst if gated else info).append((name, ref))
            print("  %-5s %-58s %.2f W %2d vias  %s %5.1f C%s  junction %5.1f C (limit %d)%s"
                  % (ref, what[:58], w, nv, "lead " if THETA[ref][1] == "lead" else "board", tb,
                     (" (limit %d)" % tbmax) if tbmax else "           ",
                     tj, tjmax, ("  OVER " if gated else "  over (not gated)") if bad else ""))
    print("\nthermal: over in the cases that are not gated: %s" % ("; ".join("%s %s" % w for w in info) or "none"))
    print("thermal: %s" % ("every part within its limits (a junction 10 C under its maximum) with %s"
                           % REQUIRED if not worst else "FAIL with %s: " % REQUIRED
                           + "; ".join("%s %s" % w for w in worst)))
    return 1 if worst else 0


if __name__ == "__main__":
    sys.exit(main())
