#!/usr/bin/env python3
"""What a prover's turnaround costs in position (one dimension). python position.py writes position.json.

Verifiers V0 at 0 and V1 at L; the prover claims x. Their two parts of a challenge are timed to meet at x at time 0.
The honest prover answers after T, so the verifiers must accept answers up to x/c + T at V0 and (L - x)/c + T at V1.
An attacker with no delay of its own at x + d (d > 0 toward V1) has the later part, V0's, at d/c. Its answer reaches V0
at d/c + (x + d)/c, in time if 2 d / c <= T: d <= c T / 2. Toward V0 the same, by symmetry. So any attacker who must
have both parts at one place before acting on them (the qubit in hand and the basis known) passes from anywhere within
c T / 2 of x: a region c T long, whatever L is, cut off at the verifiers. 1 ns is 15 cm either way, 30 cm in all.
Assumed: one dimension; both parts and the answers at c (a qubit sent in glass fibre, at 2/3 c, makes it worse); the
attackers' signals at c and their electronics instant; no entanglement shared between them (with enough of it the
scheme fails whatever T is); the verifiers' clocks perfect; T the whole of the prover, of which this radio is a part.
The published relation is the same: arXiv:2602.01787 takes the range as c times the excess delay, 247.8 ns: 74.3 m.
"""
import json
import os

C = 299792458.0
L_KM = [0.3, 1.0, 3.0, 10.0]
CASES = {
    "this board": dict(ns=[10.0, 10.0], evidence="estimated"),
    "rev A": dict(ns=[20.4, 25.0], evidence="measured (README.md)"),
    "a software radio in an FPGA": dict(ns=[1720.0, 1720.0], evidence="published measurement: OpenAirLink on a USRP X310, "
                                        "arXiv:2404.09660 figure 4"),
}


def passes(d, T, L, x):
    """by arrival times, not by the formula: does an instant attacker at x + d answer both verifiers in time?"""
    p = x + d
    have = max(abs(p) - x, abs(L - p) - (L - x)) / C                   # both parts sent to meet at x at 0
    return have + p / C <= x / C + T + 1e-15 and have + (L - p) / C <= (L - x) / C + T + 1e-15


def main():
    out = dict(what=__doc__.split("\n")[0], rows=[])
    for name, c in CASES.items():
        for lk in L_KM:
            L, x = lk * 1e3, lk * 500.0
            row = dict(prover=name, evidence=c["evidence"], L_km=lk, turnaround_ns=c["ns"], region_m=[], share=[])
            for ns in c["ns"]:
                T = ns * 1e-9
                w = min(C * T, L)
                lo, hi = 0.0, L / 2                                     # the check: bisect on arrival times
                for _ in range(60):
                    m = (lo + hi) / 2
                    lo, hi = (m, hi) if passes(m, T, L, x) else (lo, m)
                assert abs(2 * lo - w) < 1e-3 * w, (name, lk, 2 * lo, w)
                row["region_m"].append(round(w, 2))
                row["share"].append(w / L)
            out["rows"].append(row)
            print(row)
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "position.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
