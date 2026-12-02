#!/usr/bin/env python3
"""Does the board carry what the schematic draws, part for part and net for net? KiCad's own DRC with schematic
parity, read for its parity items alone (tools/drc.py judges the rest).

    python3 tools/parity_check.py [board.kicad_pcb]      default hardware/CostasLink-FMC.kicad_pcb; exit 1 if any

KiCad compares the board with the schematic beside it (same name, same directory: CLAUDE_PCB.md section 21, a board
copied elsewhere alone reports nothing). The report goes to build/parity/drc.json; the board is not changed.

By design, and listed rather than counted: the transmit drive's resistor arrays (gen/floorplan.py ARRAYS: four of the
schematic's resistors are one 0402 x 4 package on the board, so the four are "missing" from the board and the array
"extra"; the nets are the same, gen/board.py writes the array's pads from the four resistors' pins), and the board's
mounting holes and fiducials, which have no symbol.
"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
import kienv                                                            # noqa: E402
import board_info as BI                                                 # noqa: E402
import floorplan as F                                                   # noqa: E402


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    pcb = os.path.abspath(args[0]) if args else BI.PCB
    sch = os.path.splitext(pcb)[0] + ".kicad_sch"
    if not os.path.exists(sch):
        print("parity_check: no schematic beside %s: KiCad would report nothing" % os.path.relpath(pcb, ROOT))
        return 1
    out_dir = os.path.join(ROOT, "build", "parity")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "drc.json")
    kienv.run_cli(["pcb", "drc", "--format", "json", "--severity-all", "--units", "mm", "--schematic-parity",
                   "-o", out, pcb], ok=(0, 5))
    items = json.load(open(out)).get("schematic_parity", [])
    packed = {m for members in getattr(F, "ARRAYS", {}).values() for m in members} | set(getattr(F, "ARRAYS", {}))
    by_design, real = [], []
    for v in items:
        refs = set()
        for d in [v.get("description", "")] + [it.get("description", "") for it in v.get("items", [])]:
            for w in d.replace(",", " ").replace("(", " ").split():
                if w[:1].isalpha() and any(ch.isdigit() for ch in w) and w.upper() == w:
                    refs.add(w.strip("()[]:"))
        if refs and all(r in packed or r.startswith(("H", "FID")) for r in refs):
            by_design.append(v)
        else:
            real.append(v)
    kinds = collections.Counter(v.get("type", "?") for v in real)
    for k, n in kinds.most_common():
        print("  %-30s %d" % (k, n))
    for v in real[:40]:
        print("   - %s: %s" % (v.get("type"), "; ".join(it.get("description", "")[:70] for it in v.get("items", []))))
    print("parity_check: %d items between the schematic and the board; %d by design (the resistor arrays, the holes "
          "and fiducials), %d not" % (len(items), len(by_design), len(real)))
    return 1 if real else 0


if __name__ == "__main__":
    sys.exit(main())
