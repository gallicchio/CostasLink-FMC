#!/usr/bin/env python3
"""What the card's own thermometers should read: sim/thermal.py's heat map, read at the three thermistors (telemetry
channels 13 to 15), the four TMP1075 and the parts that they stand for. Writes sim/thermistors.json, which docs/BRINGUP.md
quotes. Computed, not measured; the board's temperature under each part, 0.5 mm cells.

    OMP_NUM_THREADS=2 ~/.local/micromamba/envs/em/bin/python sim/thermistors.py        (10 s)
"""
import json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path[:0] = ["sim", "gen", "tools"]
import thermal as T

PCB = "hardware/CostasLink-FMC.kicad_pcb"
WHERE = ("TH1233", "TH1234", "TH1235", "U1690", "U1691", "U1692", "U1693", "U770", "U850", "Y610")
PA_AND_TONE = ("U770", "U1670", "U1720", "U210")           # without power while PA_EN and the tone are off


def places():
    out = {}
    for f in re.split(r"\n\t\(footprint ", open(PCB).read())[1:]:
        r = re.search(r'"Reference" "([^"]+)"', f).group(1)
        if r in WHERE:
            out[r] = tuple(float(v) for v in re.search(r"\n\t\t\(at ([\d.-]+) ([\d.-]+)", f).groups())
    assert set(out) == set(WHERE), "not on the board: %s" % (set(WHERE) - set(out))
    return out


def main():
    P, parts, at, rows = T.dissipation()[0], T.board_parts(PCB), places(), []
    for state, q in (("everything on", P), ("PA and tone off", {r: w for r, w in P.items() if r not in PA_AND_TONE})):
        for name, v, ta, across, _ in T.CASES:
            X = T.solve(q, parts, v, ta, across)[0]
            c = {r: round(float(X[int((y - 25) / T.CELL), int((x - 25) / T.CELL)]), 1) for r, (x, y) in at.items()}
            rows.append(dict(state=state, air=name, celsius=c))
            print("%-16s %-32s" % (state, name), "  ".join("%s %.0f" % (r, c[r]) for r in WHERE))
    json.dump(dict(what="computed board temperature, C", cases=rows), open("sim/thermistors.json", "w"), indent=1)


if __name__ == "__main__":
    main()
