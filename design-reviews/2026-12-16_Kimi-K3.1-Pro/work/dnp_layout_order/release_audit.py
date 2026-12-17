#!/usr/bin/env python3
"""Offline release archive checks: DNP paste, stack metadata, drills and source fiducials."""
import collections
import csv
import json
import os
import re
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "project"))
OUT = os.path.join(ROOT, "mfg", "release")
GER = os.path.join(OUT, "gerbers")
DNP = ["C775", "C860", "C861", "C862", "C870", "C871", "C872"]


def main():
    result = {}
    with zipfile.ZipFile(os.path.join(OUT, "CostasLink-FMC_revB_gerbers.zip")) as z:
        result["zip"] = {"files": z.namelist(), "count": len(z.namelist()), "bad_crc": z.testzip()}
    job = json.load(open(os.path.join(GER, "CostasLink-FMC-job.gbrjob")))
    result["job"] = {"size": job["GeneralSpecs"]["Size"], "layers": job["GeneralSpecs"]["LayerNumber"],
                     "thickness": job["GeneralSpecs"]["BoardThickness"],
                     "copper": sorted({x["Thickness"] for x in job["MaterialStackup"] if x["Type"] == "Copper"}),
                     "dielectrics": sorted({x["Thickness"] for x in job["MaterialStackup"] if x["Type"] == "Dielectric"})}
    paste = {}
    for side, fn in (("F", "CostasLink-FMC-F_Paste.gtp"), ("B", "CostasLink-FMC-B_Paste.gbp")):
        text = open(os.path.join(GER, fn)).read()
        for ref in DNP:
            tag = "%%TO.C,%s*%%" % ref
            if tag not in text:
                continue
            block = text[text.index(tag):]
            block = block[:block.index("%TD*%") + 5]
            paste[ref] = {"side": side, "block": block,
                          "flashes": re.findall(r"X(-?\d+)Y(-?\d+)D03\*", block)}
    result["dnp_paste"] = paste
    drills = {}
    for fn in ("CostasLink-FMC-PTH.drl", "CostasLink-FMC-NPTH.drl"):
        tools, counts, current = {}, collections.Counter(), None
        for line in open(os.path.join(GER, fn)):
            line = line.strip()
            m = re.match(r"T(\d+)C([\d.]+)", line)
            if m:
                tools[m.group(1)] = float(m.group(2))
                continue
            m = re.match(r"T(\d+)$", line)
            if m:
                current = m.group(1)
            elif re.match(r"X[-\d.]+Y[-\d.]+$", line):
                counts[current] += 1
        drills[fn] = {"tools": tools, "counts": dict(counts), "total": sum(counts.values())}
    result["drills"] = drills
    board = open(os.path.join(HERE, "board_snapshot.kicad_pcb")).read()
    fid = []
    for m in re.finditer(r"\(gr_circle[\s\S]*?\n\t\)", board):
        block = m.group(0)
        c = re.search(r"\(center ([\d.-]+) ([\d.-]+)\)", block)
        e = re.search(r"\(end ([\d.-]+) ([\d.-]+)\)", block)
        layer = re.search(r'\(layer "([FB])\.(Cu|Mask)"\)', block)
        if not (c and e and layer):
            continue
        x, y = float(c.group(1)), float(c.group(2))
        ex = float(e.group(1))
        diameter = 2 * abs(ex - x)
        if (diameter == 1.0 and layer.group(2) == "Cu") or (diameter == 3.0 and layer.group(2) == "Mask"):
            fid.append({"side": layer.group(1), "kind": layer.group(2), "x": x, "y": y, "diameter": diameter})
    result["fiducial_shapes"] = fid
    rows = list(csv.DictReader(open(os.path.join(OUT, "CostasLink-FMC_revB_bom.csv"))))
    refs = [ref for row in rows for ref in row["Designator"].split(",")]
    result["bom"] = {"lines": len(rows), "refs": len(refs), "duplicates": sorted(r for r, n in collections.Counter(refs).items() if n > 1),
                     "dnp_present": sorted(set(refs) & set(DNP))}
    with open(os.path.join(HERE, "release_results.json"), "w") as f:
        json.dump(result, f, indent=1)
    print("zip", result["zip"]["count"], "job", result["job"])
    print("DNP paste", {k: len(v["flashes"]) for k, v in paste.items()})
    print("drills", {k: v["total"] for k, v in drills.items()})
    print("fiducial shapes", len(fid), fid)
    print("BOM", result["bom"])


if __name__ == "__main__":
    main()
