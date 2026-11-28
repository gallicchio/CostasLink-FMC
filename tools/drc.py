#!/usr/bin/env python3
"""KiCad's DRC on the shipped board, summarized by type.

    python3 tools/drc.py            writes hardware/checks/drc.json and prints the counts

The board's own rules: hardware/CostasLink-FMC.kicad_pro and .kicad_dru (gen/project.py). Zones are refilled first,
so the DRC sees the copper the gerbers will have.
"""
import collections, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
import kienv
import board_info as BI


def main():
    """With a board's path as the argument (a trial in build/), it is copied beside the project's rule files into
    build/drc/ and checked there; the shipped board is checked in place."""
    pcb = BI.PCB
    out = os.path.join(BI.CHECKS, "drc.json")
    if len(sys.argv) > 1:
        import shutil
        d = os.path.join(ROOT, "build", "drc")
        os.makedirs(d, exist_ok=True)
        pcb = os.path.join(d, BI.NAME + ".kicad_pcb")
        shutil.copy(sys.argv[1], pcb)
        for ext in (".kicad_pro", ".kicad_dru"):
            shutil.copy(os.path.join(BI.HW, BI.NAME + ext), os.path.join(d, BI.NAME + ext))
        out = os.path.join(d, "drc.json")
    kienv.run_cli(["pcb", "drc", "--format", "json", "--severity-all", "--units", "mm", "--refill-zones",
                   "--save-board", "-o", out, pcb], ok=(0, 5))
    d = json.load(open(out))
    kinds = collections.Counter()
    ex = {}
    for v in d.get("violations", []):
        k = (v["severity"], v["type"])
        kinds[k] += 1
        ex.setdefault(k, " | ".join(i["description"] for i in v["items"])[:160])
    unc = d.get("unconnected_items", [])
    for (sev, t), n in sorted(kinds.items(), key=lambda kv: -kv[1]):
        print("%-8s %-32s %5d   e.g. %s" % (sev, t, n, ex[(sev, t)]))
    print("unconnected: %d" % len(unc))
    for u in unc[:15]:
        print("   " + " | ".join(i["description"] for i in u["items"])[:170])
    # an error or an unconnected item fails the run (2026-11-27: this returned 0 whatever it found, and the release's
    # gates passed a board with a "zones_intersect" error on it)
    n_err = sum(n for (sev, t), n in kinds.items() if sev == "error")
    return 1 if n_err or unc else 0


if __name__ == "__main__":
    sys.exit(main())
