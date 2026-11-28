#!/usr/bin/env python3
"""Is every differential pair laid as a pair? (Jason, Prompt 41: "true matched-length impedance matched differential
pairs"; DESIGN_NOTES.md 18.)

    python3 tools/pair_check.py [board.kicad_pcb]      default hardware/CostasLink-FMC.kicad_pcb; exit 1 if a pair fails

For each pair (the model's own list in build/board_input.json, and the demodulator's I and Q), from the board's
tracks and vias:

  - both legs on the same layers, the same length on each (within 0.3 mm a layer), with the same number of vias;
  - the legs' lengths within 0.10 mm of each other (the gate), and what that is in picoseconds;
  - how much of the pair runs coupled: the part of each leg that has its partner beside it on its own layer at
    the gap its width goes with (0.15 mm tracks 0.15 mm apart on an outer layer, 0.12 mm tracks 0.20 mm apart
    inside, 0.10 mm tracks 0.10 mm apart in a neck: sim/pair_xsec.py's geometries, each about 100 ohm between the
    legs). The rest is the two ends: a pin's breakout, a via pair's flare, the last millimetre to two pads. 60 % or
    more is the gate (a 10 mm pair with 2 mm of ends at each end);
  - the delay, at 5.94 ps/mm on an outer layer and 7.07 ps/mm inside.

Then, group by group, the spread of the pairs' delays; and the two LOs' legs (synthesizer pin, series capacitor, mixer
pin: not coupled lines, but the two legs' copper within 0.10 mm). Writes <board's directory>/checks/pairs.json for the shipped
board.
"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
import board_info as BI                                                 # noqa: E402

PS = {"F.Cu": 5.94, "B.Cu": 5.94}
PS_IN = 7.07
GAP_FOR = {0.15: 0.15, 0.12: 0.20, 0.10: 0.10}
LIMIT_MM = 0.10
# The two LOs: each leg is the synthesizer's pin, its pull-up's pad, a series capacitor and the mixer's pin. Not coupled
# lines (the capacitors stand 1.14 mm apart): what is asked is that the two legs' copper is the same length.
LO_LEGS = [("LO_TX", ("RFA_N_TX", "LO_TX_P"), ("RFA_P_TX", "LO_TX_N")), ("LO_RX", ("RFA_N_RX", "LO_RX_P"), ("RFA_P_RX", "LO_RX_N"))]
LO_HZ = 5.8e9
COUPLED_MIN = 0.60
GROUPS = [("the transmit pairs, connector to resistor array", r"^TX[IQ]\d$"),
          ("the window and sign comparators' pairs", r"^([IQ]W\d|SGN_I)$"),
          ("the detectors' pairs", r"^DET_[AB](_HI)?$"),
          ("the demodulator's I and Q", r"^DEM_[IQ]$"),
          ("the reference clock to the carrier", r"^REF_CLK$")]


def d_pt_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _cross(a, b, c, d):
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < -1e-12 and o(c, d, a) * o(c, d, b) < -1e-12


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    pcb = os.path.abspath(args[0]) if args else BI.PCB
    s = open(pcb).read()
    segs = {}
    for x1, y1, x2, y2, w, lay, net in re.findall(
            r'\(segment\s+\(start ([-\d.]+) ([-\d.]+)\)\s+\(end ([-\d.]+) ([-\d.]+)\)\s+\(width ([\d.]+)\)\s+(?:\(locked yes\)\s+)?\(layer "([^"]+)"\)\s+\(net "([^"]*)"\)', s):
        segs.setdefault(net, []).append((lay, (float(x1), float(y1)), (float(x2), float(y2)), float(w)))
    vias = {}
    for m in re.finditer(r'\(via\s+\(at ([-\d.]+) ([-\d.]+)\)(?:(?!\(via)[\s\S])*?\(net "([^"]*)"\)', s):
        vias[m.group(3)] = vias.get(m.group(3), 0) + 1
    model = json.load(open(os.path.join(ROOT, "build", "board_input.json")))
    pairs = [(n, p, q) for n, p, q in model["pairs"]] + [("DEM_I", "DEM_IHI", "DEM_ILO"), ("DEM_Q", "DEM_QHI", "DEM_QLO")]
    rows, bad = [], []
    for name, pn, nn in pairs:
        sp, sn = segs.get(pn, []), segs.get(nn, [])
        if not sp or not sn:
            bad.append("%s: a leg has no copper" % name)
            continue
        info = {}
        for leg, mine, other in (("P", sp, sn), ("N", sn, sp)):
            by, coupled, total = {}, 0.0, 0.0
            for lay, a, b, w in mine:
                L = math.hypot(b[0] - a[0], b[1] - a[1])
                by[lay] = by.get(lay, 0.0) + L
                total += L
                want = GAP_FOR.get(round(w, 2))
                if want is None or L == 0:
                    continue
                oth = [(a2, b2, w2) for lay2, a2, b2, w2 in other if lay2 == lay]
                n = max(1, int(L / 0.1))
                for i in range(n):
                    t = (i + 0.5) / n
                    p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                    gap = min([d_pt_seg(p, a2, b2) - w / 2 - w2 / 2 for a2, b2, w2 in oth] or [9.0])
                    if abs(gap - want) <= 0.03:
                        coupled += L / n
            ps = sum(v * PS.get(k, PS_IN) for k, v in by.items())
            info[leg] = dict(by=by, mm=total, coupled=coupled, ps=ps, vias=vias.get(pn if leg == "P" else nn, 0))
        P, N = info["P"], info["N"]
        # do the legs cross? (two tracks of two nets through each other on one layer is a short, and DRC says so;
        # said here too, because a pair whose legs change sides and change back measures as a pair everywhere else:
        # 2026-11-27, the thirteen comparator pairs as first laid)
        crossings = 0
        for lay, a, b, w in sp:
            for lay2, a2, b2, w2 in sn:
                if lay2 == lay and _cross(a, b, a2, b2):
                    crossings += 1
        d = abs(P["mm"] - N["mm"])
        frac = (P["coupled"] + N["coupled"]) / (P["mm"] + N["mm"])
        layers_same = set(P["by"]) == set(N["by"]) and all(abs(P["by"][k] - N["by"][k]) <= 0.3 for k in P["by"])
        why = []
        if crossings:
            why.append("the legs cross each other %d times" % crossings)
        if not layers_same:
            why.append("the legs are not on the same layers")
        if P["vias"] != N["vias"]:
            why.append("%d and %d vias" % (P["vias"], N["vias"]))
        if d > LIMIT_MM:
            why.append("%.2f mm between the legs" % d)
        if frac < COUPLED_MIN:
            why.append("%.0f %% coupled" % (100 * frac))
        if why:
            bad.append("%s: %s" % (name, "; ".join(why)))
        rows.append(dict(pair=name, mm=round((P["mm"] + N["mm"]) / 2, 2), between_legs_mm=round(d, 3),
                         between_legs_ps=round(abs(P["ps"] - N["ps"]), 2), ps=round((P["ps"] + N["ps"]) / 2, 1),
                         layers={k.replace(".Cu", ""): round(v, 1) for k, v in sorted(P["by"].items(), key=lambda t: -t[1])},
                         vias_a_leg=P["vias"], coupled_pct=round(100 * frac), ok=not why))
    print("%-9s %8s %10s %9s %8s %5s  %s" % ("pair", "length", "leg to leg", "", "delay", "vias", "layers (mm), coupled"))
    for r in rows:
        print("%-9s %6.2f mm %7.3f mm %6.2f ps %6.0f ps %4d   %s, %d %%%s" % (
            r["pair"], r["mm"], r["between_legs_mm"], r["between_legs_ps"], r["ps"], r["vias_a_leg"],
            " + ".join("%s %.1f" % kv for kv in r["layers"].items()), r["coupled_pct"], "" if r["ok"] else "   NOT A PAIR"))
    groups = {}
    for title, pat in GROUPS:
        v = [r for r in rows if re.match(pat, r["pair"])]
        if v:
            lo, hi = min(r["ps"] for r in v), max(r["ps"] for r in v)
            groups[title] = dict(n=len(v), ps=[lo, hi], worst_leg_to_leg_mm=max(r["between_legs_mm"] for r in v))
            print("%s: %d pairs, %.0f to %.0f ps (%.0f ps between the first and the last); legs within %.3f mm"
                  % (title, len(v), lo, hi, hi - lo, groups[title]["worst_leg_to_leg_mm"]))
    lo_rows = []
    for name, leg_p, leg_n in LO_LEGS:
        lp = sum(math.hypot(b2[0] - a2[0], b2[1] - a2[1]) for n in leg_p for lay, a2, b2, w in segs.get(n, []))
        ln = sum(math.hypot(b2[0] - a2[0], b2[1] - a2[1]) for n in leg_n for lay, a2, b2, w in segs.get(n, []))
        d = abs(lp - ln)
        ps = d * PS["F.Cu"]
        lo_rows.append(dict(lo=name, p_mm=round(lp, 3), n_mm=round(ln, 3), between_legs_mm=round(d, 3), between_legs_ps=round(ps, 2),
                            degrees_at_5g8=round(360 * LO_HZ * ps * 1e-12, 1), ok=d <= LIMIT_MM and lp > 0 and ln > 0))
        print("%-9s its two legs, synthesizer pin to mixer pin: %.2f and %.2f mm of copper, %.3f mm between them (%.1f ps, "
              "%.1f degrees of 5.8 GHz)%s" % (name, lp, ln, d, ps, lo_rows[-1]["degrees_at_5g8"], "" if lo_rows[-1]["ok"] else "   NOT EQUAL"))
        if not lo_rows[-1]["ok"]:
            bad.append("%s: %.2f mm between its legs" % (name, d))
    for b in bad:
        print("FAIL  " + b)
    n_bad_pairs = sum(1 for r in rows if not r["ok"]) + sum(1 for b in bad if "no copper" in b)
    print("%d pairs, %d laid as pairs (one layer set, equal vias, legs within %.2f mm, %d %% or more coupled); "
          "%d LOs, %d with equal legs" % (len(pairs), len(pairs) - n_bad_pairs, LIMIT_MM, 100 * COUPLED_MIN,
                                         len(lo_rows), sum(1 for r in lo_rows if r["ok"])))
    if os.path.abspath(pcb) == os.path.abspath(BI.PCB):
        json.dump(dict(pairs=rows, groups=groups, lo_legs=lo_rows, failures=bad), open(os.path.join(BI.CHECKS, "pairs.json"), "w"), indent=1)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
