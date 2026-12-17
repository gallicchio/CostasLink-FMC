#!/usr/bin/env python3
"""Compare used ZCU102 balls directly with UG1182's FMC tables, not the generated carrier document."""
import collections
import json
import os
import re
import subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
P = os.path.join(ROOT, "project")


def norm(name):
    return re.sub(r"^(LA\d\d)(?:_CC)?_([PN])$", r"\1_\2", name)


def main():
    carriers = json.load(open(os.path.join(P, "build/fmc_carriers.json")))
    pinout = json.load(open(os.path.join(P, "build/fmc_pinout.json")))
    pdf = os.path.join(P, "datasheets/zcu102/ug1182_zcu102_user_guide_v1.7_2023-02.pdf")
    text = subprocess.run(["pdftotext", "-layout", pdf, "-"], check=True, capture_output=True, text=True).stdout
    schematic_pdf = os.path.join(P, "datasheets/zcu102/zcu102_schematic_rev1.0_0381701_2016-09.pdf")
    schematic = subprocess.run(["pdftotext", "-layout", schematic_pdf, "-"], check=True,
                               capture_output=True, text=True).stdout
    errors = []
    out = {}
    for site, prefix in [("ZCU102 HPC0 (J5)", "FMC_HPC0_"), ("ZCU102 HPC1 (J4)", "FMC_HPC1_")]:
        found = collections.defaultdict(set)
        for m in re.finditer(re.escape(prefix) + r"((?:LA\d\d(?:_CC)?|CLK[01]_M2C)_[PN])\s+\S+\s+([A-Z]{1,2}\d{1,2})\b", text):
            found[norm(m.group(1))].add(m.group(2))
        unique = {k: next(iter(v)) for k, v in found.items() if len(v) == 1}
        counts = collections.Counter(unique.values())
        unique = {k: v for k, v in unique.items() if counts[v] == 1}
        checked = 0
        resolved = 0
        for row in pinout:
            names = [row["fmc"] + "_P", row["fmc"] + "_N"] if row["kind"] == "lvds" else [row["fmc"]]
            for name in names:
                expected = carriers[site]["pins"].get(name, {}).get("ball")
                actual = unique.get(name)
                if expected and actual:
                    checked += 1
                    if expected != actual:
                        errors.append([site, row["signal"], name, expected, actual])
                elif expected and not actual:
                    raw = name
                    if name[:4] in {"LA00", "LA01", "LA17", "LA18"}:
                        raw = name[:4] + "_CC" + name[4:]
                    token = prefix + raw
                    witnesses = [line for line in schematic.splitlines()
                                 if token in line and re.search(r"\b" + re.escape(expected) + r"\b", line)]
                    if witnesses:
                        checked += 1
                        resolved += 1
                    else:
                        errors.append([site, row["signal"], name, expected, "not uniquely extractable from UG1182 or schematic"])
        out[site] = {"unique_guide_pins": len(unique), "used_pins_compared": checked,
                     "clipped_cells_resolved_by_schematic": resolved}
        print(site, "unique guide pins", len(unique), "used pins compared", checked,
              "schematic-resolved", resolved)
    print("mismatches or unavailable comparisons", len(errors))
    for e in errors:
        print("ERROR", e)
    with open(os.path.join(os.path.dirname(__file__), "zcu102_checks.json"), "w") as f:
        json.dump({"summary": out, "errors": errors}, f, indent=1)
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
