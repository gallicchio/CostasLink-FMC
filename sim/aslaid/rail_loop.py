#!/usr/bin/env python3
"""Can the receiver's two amplifiers oscillate through the 5.5 V rail they share?

    ~/.local/micromamba/envs/em/bin/python sim/aslaid/rail_loop.py             a gate: the pair's mu on the board as routed (half a minute; out/rail_loop.json)
    ... rail_loop.py study                                                     other values, hot and cold, and errors of the model (some minutes)

Each amplifier alone is stable into any passive source and load (stability.py). The pair has one more path: U830's output, its choke L830, U830's bias
strip on In4, R830, the rail 5V5_GB_RX, R810, U810's bias strip, L810, and U810's output, which is U830's input. Until 2026-12-29 the bias strip held the
maker's 10 pF at the choke and 10 nF about 10 mm of strip further on. On the maker's test board those two stand side by side. Here the strip's
inductance and the 10 pF are a parallel resonance near 800 MHz: there the choke's cold end is not cold, and the amplifiers still have 21 dB. With 1 nF
in place of the 10 pF the resonance has a few ohms and the effect is gone.

What is computed: the bias strips and the rail's islands are meshed from the board's own copper on In4 (0.2 mm cells: a square's inductance over the plane,
its capacitance, its loss), every part hangs at its via, the amplifiers are the maker's S-parameter files less their test board's shunts, the attenuator is at
0 dB. That is a two-port from U810's input to U830's output. Its Edwards-Sinsky mu says whether a passive antenna or load can make it oscillate: over 1,
none can. An antenna for 5 to 6 GHz can be anything at 800 MHz, so the gate asks for mu over 1 from 100 MHz to 8 GHz, in every file of the maker's.
Guessed: 0.16 mm to the planes (In3 at 0.20, In6 at 0.42), a via's inductance by the closed form, 0.2 nH in a capacitor's ground. Not in it: the coupling between
strips that run side by side, and anything through the air. Nothing is measured."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np                                                      # noqa: E402
import scipy.sparse as sp                                               # noqa: E402
import scipy.sparse.linalg as spla                                      # noqa: E402
import devices as D                                                     # noqa: E402
import extract as X                                                     # noqa: E402
import geom as G                                                        # noqa: E402

MU0, E0 = 4e-7 * math.pi, 8.854187817e-12
DX, ER, TAND, PLANE = 0.2, 4.5, 0.02, 0.16e-3                           # mm; the In4 dielectrics; m to the planes, both sides together
GND = 0.2e-9                                                            # a capacitor's ground pad and its via
F_LO, F_HI, MU_MIN = 100e6, 8e9, 1.0
SP = os.path.join(D.SP_DIR, "pma3_83ln")
FILES = sorted(x for x in os.listdir(SP) if x.endswith(".s2p"))
RAIL, BIAS = "5V5_GB_RX", ("BIAS_U810", "BIAS_U830")


def via(depth_mm):
    return 0.2e-9 * depth_mm * math.log(1.0 / 0.125)                    # a ground via 1 mm away


def strip(mm, w=0.15):
    return mm * (0.45e-9 if w < 0.2 else 0.36e-9)                       # over 0.21 mm of dielectric, F.Cu and B.Cu


VT, VB = via(0.89), via(0.67)                                           # In4 to the top, to the back


def cells(net):
    """The net's copper on In4 as cells: where they are, which island each is in, and which are neighbours."""
    B = X.board()
    polys, segs = B["fill"].get(("In4.Cu", net), []), [s for s in B["seg"] if s[6] == net and s[5] == "In4.Cu"]
    xy = np.vstack([np.asarray(p) for p in polys] + [np.array([[s[0], s[1]], [s[2], s[3]]]) for s in segs])
    xs, ys = np.arange(xy[:, 0].min() - 0.3, xy[:, 0].max() + 0.3, DX), np.arange(xy[:, 1].min() - 0.3, xy[:, 1].max() + 0.3, DX)
    gx, gy = np.meshgrid(xs, ys)
    pts = np.c_[gx.ravel(), gy.ravel()]
    ins = np.array(G.inside(pts, polys)) if len(polys) else np.zeros(len(pts), bool)
    for x1, y1, x2, y2, w, _, _ in segs:
        a, d = np.array([x1, y1]), np.array([x2 - x1, y2 - y1])
        s = np.clip(((pts - a) @ d) / max(d @ d, 1e-9), 0, 1)
        ins |= np.hypot(*(pts - a - s[:, None] * d).T) <= max(w / 2, 0.71 * DX)
    ins = ins.reshape(gy.shape)
    idx = -np.ones(ins.shape, int)
    idx[ins] = np.arange(ins.sum())
    e = []
    for a, b in ((idx[:, :-1], idx[:, 1:]), (idx[:-1], idx[1:])):
        m = (a >= 0) & (b >= 0)
        e.append(np.c_[a[m], b[m]])
    e = np.vstack(e)
    n = int(ins.sum())
    A = sp.coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
    return dict(net=net, at=pts[ins.ravel()], A=A, deg=np.asarray(A.sum(1)).ravel(), n=n)


def cell(m, p):
    d = np.hypot(*(m["at"] - p).T)
    k = int(np.argmin(d))
    assert d[k] < 0.6, "%s has no copper on In4 at %.2f, %.2f" % (m["net"], *p)
    return k


def port_y(m, ports, f, plane):
    """The admittance matrix of a net's In4 copper at a few of its cells; ports on separate islands do not see each other."""
    w = 2 * math.pi * f
    y = 1 / (1j * w * MU0 * plane + 2 * math.sqrt(math.pi * f * MU0 / 5.8e7))
    Y = sp.diags(m["deg"] * y + 1j * w * E0 * ER * (DX * 1e-3) ** 2 / plane * (1 - 1j * TAND)) - m["A"] * y
    I = np.zeros((m["n"], len(ports)), complex)
    I[ports, range(len(ports))] = 1
    return np.linalg.inv(spla.splu(Y.tocsc()).solve(I)[ports])


def pads(ref):
    return {p["num"]: p for p in X.board()["pad"] if p["ref"] == ref}


def near_via(p, net):
    v = [(math.hypot(a[0] - p["x"], a[1] - p["y"]), a[0], a[1]) for a in X.board()["via"] if a[4] == net]
    d, x, y = min(v)
    return d, (x, y)


class Pair:
    """The supply side of the two amplifiers, once for a set of frequencies: ports are the chokes' cold ends."""

    def __init__(self, fs, plane=PLANE):
        self.fs, self.bom = fs, X.board()["bom"]
        self.y = {}
        self.tap = {}                                                   # each part's pad on a net: its port and the inductance to In4
        for net, refs in ((BIAS[0], ("L810", "C811", "R810")), (BIAS[1], ("L830", "C831", "R830")), (RAIL, ("R830", "R810", "C812", "C832", "C1391"))):
            m, ports = cells(net), []
            for r in refs:
                p = next(q for q in pads(r).values() if q["net"] == net)
                d, at = near_via(p, net)
                if net == RAIL and r == "R810":                         # its pad is joined to R830's by F.Cu: the length between them
                    continue
                w = 0.15 if d < 1.3 else 0.30
                self.tap[(net, r)] = (len(ports), strip(d, w) + (VB if r in ("C811", "C831", "C812", "C832") else VT))
                ports.append(cell(m, at))
            if net == RAIL:                                             # R810's pad on to the via of the rail's other island
                p = next(q for q in pads("R810").values() if q["net"] == net)
                v = [(math.hypot(a[0] - p["x"], a[1] - p["y"]), a[0], a[1]) for a in X.board()["via"] if a[4] == net]
                v = [a for a in v if math.hypot(a[1] - m["at"][ports[0]][0], a[2] - m["at"][ports[0]][1]) > 0.6]
                d, x, y = min(v)
                self.tap[(net, "R810")] = (len(ports), strip(d, 0.30) + VT)
                ports.append(cell(m, (x, y)))
                a, b = (next(q for q in pads(r).values() if q["net"] == net) for r in ("R810", "R830"))
                self.between = strip(math.hypot(a["x"] - b["x"], a["y"] - b["y"]), 0.30)
            self.y[net] = [port_y(m, ports, f, plane) for f in fs]
        self.z = {r: self.part(r) for r in ("C810", "C811", "C830", "C831", "C812", "C832", "C1391", "L810", "L830", "L811", "L831", "C813", "C822", "R810", "R830")}
        self.dsa = [D.pe43711_y(f, 0.0) for f in fs]

    def part(self, ref, value=None):
        v, r, fp, _, mpn = self.bom[ref]
        zf = D.part_z(r, value or v, fp, mpn="" if value else mpn)[0]
        return np.array([zf(f) for f in self.fs])

    def two_port(self, amp, shared=True):
        """The pair's admittance matrix, U810's RF-IN to U830's RF-OUT, with the board's own shunts and chokes."""
        out = []
        names = ["IN", "A", "A1", "A2", "B", "OUT", "P1", "P3", "F1", "F3"]
        nb = {net: len(self.y[net][0]) for net in (*BIAS, RAIL)}
        at, k0 = {}, len(names)
        for net in (*BIAS, RAIL):
            at[net] = list(range(k0, k0 + nb[net]))
            k0 += nb[net]
        n = {k: i for i, k in enumerate(names)}
        for k, f in enumerate(self.fs):
            w = 2j * np.pi * f
            Y = np.zeros((k0, k0), complex)

            def z(i, j, zz):
                i, j = (n.get(q, q) if isinstance(q, str) else q for q in (i, j))
                Y[i, i] += 1 / zz
                if j is not None:
                    Y[j, j] += 1 / zz
                    Y[i, j] -= 1 / zz
                    Y[j, i] -= 1 / zz

            def block(i, y):
                Y[np.ix_(i, i)] += y
            Z = {r: v[k] for r, v in self.z.items()}
            block([n["IN"], n["A"]], amp[k]), block([n["B"], n["OUT"]], amp[k])
            z("IN", None, Z["L811"]), z("B", None, Z["L831"])
            z("A", "A1", Z["C813"]), block([n["A1"], n["A2"]], self.dsa[k]), z("A2", "B", Z["C822"])
            for net, u, p, feed, big, small, end in ((BIAS[0], "A", "P1", "R810", "C811", "C810", "F1"), (BIAS[1], "OUT", "P3", "R830", "C831", "C830", "F3")):
                block(at[net], self.y[net][k])
                tap = lambda r: (at[net][self.tap[(net, r)][0]], w * self.tap[(net, r)][1])     # noqa: E731, B023
                choke = "L810" if u == "A" else "L830"
                z(u, p, Z[choke]), z(p, None, Z[small] + w * (GND + strip(0.4)))
                i, zl = tap(choke)
                z(p, i, zl)
                i, zl = tap(big)
                z(i, None, zl + Z[big] + w * GND)
                i, zl = tap(feed)
                z(i, end if shared else None, zl + Z[feed])
            block(at[RAIL], self.y[RAIL][k])
            tap = lambda r: (at[RAIL][self.tap[(RAIL, r)][0]], w * self.tap[(RAIL, r)][1])      # noqa: E731, B023
            z("F1", "F3", w * self.between)
            for r, e in (("R830", "F3"), ("R810", "F1")):
                i, zl = tap(r)
                z(e, i, zl)
            for r in ("C812", "C832", "C1391"):
                i, zl = tap(r)
                z(i, None, zl + Z[r] + w * GND)
            keep = [n["IN"], n["OUT"]]
            rest = [i for i in range(k0) if i not in keep]
            out.append(Y[np.ix_(keep, keep)] - Y[np.ix_(keep, rest)] @ np.linalg.solve(Y[np.ix_(rest, rest)], Y[np.ix_(rest, keep)]))
        return np.array(out)


def bare(fn, fs):
    f, S = D.read_touchstone(os.path.join(SP, fn))
    s = np.array([[np.interp(fs, f, S[:, i, j].real) + 1j * np.interp(fs, f, S[:, i, j].imag) for j in range(2)] for i in range(2)]).transpose(2, 0, 1)
    Y = np.array([D.s2y(x) for x in s])
    for p, parts in enumerate(D.TB_SHUNTS["pma3_83ln"]):
        for mpn, v, fp in parts:
            zf = D.part_z("TB", v, fp, mpn=mpn)[0]
            Y[:, p, p] -= 1 / np.array([zf(x) for x in fs])
    return Y


def mu_of(Y):
    """Edwards-Sinsky mu and mu', the smaller, and |S21| in dB."""
    out = []
    for y in Y:
        S = np.linalg.solve(np.eye(2) + 50 * y, np.eye(2) - 50 * y)
        d = S[0, 0] * S[1, 1] - S[0, 1] * S[1, 0]
        loop = abs(S[0, 1] * S[1, 0])
        out.append((min((1 - abs(S[0, 0]) ** 2) / (abs(S[1, 1] - d * np.conj(S[0, 0])) + loop), (1 - abs(S[1, 1]) ** 2) / (abs(S[0, 0] - d * np.conj(S[1, 1])) + loop)),
                    20 * math.log10(abs(S[1, 0]))))
    return np.array(out).T


def grid(fine=True):
    return np.unique(np.r_[np.geomspace(F_LO, 3e8, 30), np.linspace(3e8, 1.6e9, 390 if fine else 200), np.linspace(1.6e9, F_HI, 70 if fine else 40)])


def line(tag, pair, fn, shared=True):
    mu, g = mu_of(pair.two_port(bare(fn, pair.fs), shared))
    i = int(np.argmin(mu))
    under = pair.fs[mu < 1]
    print("%-52s least mu %.3f at %5.0f MHz%s; gain there %.0f dB" % (tag, mu[i], pair.fs[i] / 1e6,
                                                                   ", under 1 from %.0f to %.0f MHz" % (under[0] / 1e6, under[-1] / 1e6) if len(under) else "", g[i]), flush=True)
    return dict(mu=round(float(mu[i]), 3), MHz=round(float(pair.fs[i] / 1e6)), under_1_MHz=[round(float(under[0] / 1e6)), round(float(under[-1] / 1e6))] if len(under) else None)


def study():
    fs, out = grid(False), {}
    P, fn = Pair(fs), next(f for f in FILES if "5V_Plus25" in f)
    hot = next(f for f in FILES if "6V_Plus85" in f)
    keep = dict(P.z)
    out["two rails of no impedance"] = line("two rails of no impedance", P, fn, False)
    for v in ("10p", "100p", "1n"):
        for r in ("0", "4.7"):
            P.z = dict(keep, C810=P.part("C810", v), C830=P.part("C830", v), R810=keep["R810"] + (0 if r == "0" else 4.7 - keep["R810"].real), R830=keep["R830"] + (0 if r == "0" else 4.7 - keep["R830"].real))
            k = "%s at the choke, %s ohm in the feed" % (v, r)
            out[k] = line(k, P, fn)
            if r == "0":
                out[k + ", hot, 6 V"] = line(k + ", hot, 6 V", P, hot)
    for v in ("10p", "1n"):
        P.z = dict(keep, C810=P.part("C810", v), C830=P.part("C830", v), C811=keep["C811"] + 2j * np.pi * fs * 0.8e-9, C831=keep["C831"] + 2j * np.pi * fs * 0.8e-9)
        out[v + ", 0.8 nH more at each 10 nF"] = line(v + ", 0.8 nH more at each 10 nF", P, fn)
    for h in (0.10e-3, 0.25e-3):
        Q = Pair(fs, h)
        for v in ("10p", "1n"):
            Q.z = dict(Q.z, C810=Q.part("C810", v), C830=Q.part("C830", v))
            k = "%s, planes at %.2f mm" % (v, h * 1e3)
            out[k] = line(k, Q, fn)
    return out


def main():
    p = os.path.join(HERE, "out", "rail_loop.json")
    res = json.load(open(p)) if os.path.exists(p) else {"what": "sim/aslaid/rail_loop.py; computed, nothing measured"}
    if sys.argv[1:] == ["study"]:
        res["study"] = study()
        json.dump(res, open(p, "w"), indent=1)
        return 0
    P = Pair(grid())
    res["as_built"] = {"C810": P.bom["C810"][0], "C830": P.bom["C830"][0]}
    for fn in FILES:
        res["as_built"][fn[10:-10]] = line("%s at the chokes, %s" % (P.bom["C830"][0], fn[11:-10]), P, fn)
    least = min(v["mu"] for v in res["as_built"].values() if isinstance(v, dict))
    json.dump(res, open(p, "w"), indent=1)
    P.z.update(C810=P.part("C810", "10p"), C830=P.part("C830", "10p"))
    if line("planted: the maker's 10 pF in both places", P, FILES[0])["mu"] > MU_MIN:
        print("rail_loop: FAIL: the check does not find the fault it was written for")
        return 1
    print("rail_loop: %s: the receive pair's least mu %.3f, 0.1 to 8 GHz, every file" % ("met" if least > MU_MIN else "FAIL", least))
    return 0 if least > MU_MIN else 1


if __name__ == "__main__":
    sys.exit(main())
