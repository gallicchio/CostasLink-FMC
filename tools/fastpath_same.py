#!/usr/bin/env python3
"""Rev C's fast path is rev B's: the same copper, the same parts, in the same places. A gate.

    python3 tools/fastpath_same.py [board.kicad_pcb]       default hardware/CostasLink-FMC.kicad_pcb; exit 1 on a difference

For each net a signal passes between the FMC connector, the antenna jacks and the jacks IN0, IN1 and OUT0 to OUT3
(gen/netclass.py's latency nets and the two 5 to 6 GHz chains with their LOs), against the board of the tag
revB-potential-release-2026-12-26:
  - every track (layer, both ends, width) and via of rev B is there, and nothing more, but for the additions in ADDED;
  - every pad on the net is on the same net, at the same place to 1 um;
  - every part with a pad on it has the same footprint, value, face and rotation, and is fitted as on rev B, but for CHANGED.
Positions are compared from the board's own corner, so a page offset does not matter. ADDED names each branch rev C hangs on
such a net, with what it does to it.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
if "--inside" not in sys.argv:
    import kienv
    r = subprocess.run(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT, text=True,
                       capture_output=True)
    sys.stdout.write("\n".join(ln for ln in r.stdout.splitlines() if ln.strip() and "Font '" not in ln) + "\n")
    if r.returncode not in (0, 1):
        sys.stderr.write(r.stderr[-2000:])
    sys.exit(r.returncode)

import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402
import netclass as NC                                                   # noqa: E402

TAG = "revB-potential-release-2026-12-26"
CHAIN = re.compile(r"^(TX_(MOD|A1|A2|D_IN|D_OUT|P_IN|P_OUT|OUT|ANT)|RX_(ANT|IN|L_OUT|A1|A2|G_IN|G_OUT|G_PAD|DEM)|BAL_[12]|DEM_RF[PN]|"
                   r"LO_[RT]X_[PN]|RFA_[PN]_[RT]X)$")
# net -> (the parts rev C adds to it, what they do)
ADDED = {"OUT0_JACK": ({"R1640"}, "510 ohm in the 0603, its switch open but when software closes it: at the jack, past the driver's resistor")}

# part -> (value on rev B, fitted there; value here, fitted here), and why
CHANGED = {r: (("0p5", False), ("0p5", True)) for r in ("C860", "C861", "C870", "C871")}
# the first parts behind the antenna jacks are the match of those two stretches (sim/aslaid/chains.py, a gate; 2026-12-29)
CHANGED.update({"C1350": (("100p", True), ("1p5", True)), "C1300": (("100p", True), ("1p5", True)), "L811": (("18n", True), ("2n7", True))})
# the pull-downs before the outputs' translators: 10 k does not beat the pull-up of an FPGA that is not loaded (gen/model.py _rest_low, 2026-12-29)
CHANGED.update({r: (("10k", True), ("2k2", True)) for r in ("R1100", "R1110", "R1120", "R1130")})
CHANGED_WHY = "2.2 k at OUT0 to OUT3, not 10 k: low while the FPGA is not loaded; 1.5 pF at both antenna jacks and 2.7 nH at the first amplifier, not 100 pF and 18 nH: less returns up the antennas' cables (sim/aslaid/chains.py); 0.5 pF across each 402 ohm of the arms' amplifiers, empty places on rev B: 10 to 17 % of overshoot at the comparators, not 19 to 29 (sim/baseband.py, sim/concept/edge.py)"


def want(n):
    return (NC.is_fast(n) or bool(CHAIN.match(n))) and n != "GND"


def read(path):
    b = pcbnew.LoadBoard(path)
    ed = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
    ox = min(min(d.GetStart().x, d.GetEnd().x) for d in ed)
    oy = min(min(d.GetStart().y, d.GetEnd().y) for d in ed)
    pt = lambda v: (round((v.x - ox) / 1000), round((v.y - oy) / 1000))   # um
    cu, pads, parts = {}, {}, {}
    for t in b.GetTracks():
        n = t.GetNetname()
        if want(n):
            if t.GetClass() == "PCB_VIA":
                k = ("via", pt(t.GetPosition()), t.GetWidth(pcbnew.F_Cu), t.GetDrillValue())
            else:
                k = (b.GetLayerName(t.GetLayer()),) + tuple(sorted((pt(t.GetStart()), pt(t.GetEnd())))) + (t.GetWidth(),)
            cu.setdefault(n, set()).add(k)
    for f in b.GetFootprints():
        on = [p for p in f.Pads() if want(p.GetNetname())]
        for p in on:
            pads.setdefault(p.GetNetname(), {})[f.GetReference() + "." + p.GetNumber()] = pt(p.GetPosition())
        if on:
            parts[f.GetReference()] = (f.GetFPIDAsString().split(":")[-1], f.GetValue(), not f.IsDNP(), f.IsFlipped(), round(f.GetOrientationDegrees()) % 360,
                                       pt(f.GetPosition()))
    return cu, pads, parts


def main():
    a = [x for x in sys.argv[1:] if x != "--inside"]
    old = os.path.join(ROOT, "build", "revC", "revB.kicad_pcb")
    os.makedirs(os.path.dirname(old), exist_ok=True)
    open(old, "wb").write(subprocess.check_output(["git", "show", TAG + ":hardware/CostasLink-FMC.kicad_pcb"], cwd=ROOT))
    b, c = read(old), read(a[0] if a else BI.PCB)
    bad = []
    for n in sorted(set(b[1]) | set(c[1])):
        gone, new = b[0].get(n, set()) - c[0].get(n, set()), c[0].get(n, set()) - b[0].get(n, set())
        ok = ADDED.get(n, (set(), ""))[0]
        if gone:
            bad.append("%s: %d of rev B's %d pieces of copper are not there: %s" % (n, len(gone), len(b[0].get(n, ())), sorted(map(str, gone))[:3]))
        if new and not ok:
            bad.append("%s: %d pieces rev B does not have: %s" % (n, len(new), sorted(map(str, new))[:3]))
        pb, pc = b[1].get(n, {}), c[1].get(n, {})
        for k in sorted(set(pb) | set(pc)):
            if k.split(".")[0] in ok:
                continue
            if pb.get(k) != pc.get(k):
                bad.append("%s: pad %s at %s, on rev B at %s" % (n, k, pc.get(k), pb.get(k)))
    for r in sorted(set(b[2]) & set(c[2])):
        x, y = b[2][r], c[2][r]
        if r in CHANGED and (x[1:3], y[1:3]) == CHANGED[r] and x[:1] + x[3:] == y[:1] + y[3:]:
            continue
        if x != y or r in CHANGED:
            bad.append("%s: %s, on rev B %s" % (r, c[2][r], b[2][r]))
    for n, (rr, why) in ADDED.items():
        print("added to %s: %s, %s" % (n, " ".join(sorted(rr)), why))
    print("changed: %s: %s" % (" ".join(sorted(CHANGED)), CHANGED_WHY))
    for q in bad[:40]:
        print("FAIL " + q)
    print("fastpath_same: %d nets, %d pieces of copper, %d parts: %s" % (len(b[1]), sum(map(len, b[0].values())), len(b[2]),
                                                                     "the same as rev B's, but for what is named above" if not bad else "%d differences" % len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
