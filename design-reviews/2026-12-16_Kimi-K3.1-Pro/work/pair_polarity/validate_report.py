#!/usr/bin/env python3
"""Check that the rendered report has complete signal/path coverage and no placeholders."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
s = (ROOT / "work/pair_polarity.md").read_text()
pinout = json.load(open(ROOT / "project/build/fmc_pinout.json"))
board = json.load(open(ROOT / "project/build/board_input.json"))
expected = {r["signal"] for r in pinout}
section = s.split("### Every used pair/group and carrier ball map", 1)[1].split("### D1 notes", 1)[0]
rows = [line for line in section.splitlines() if line.startswith("| ")][1:]
covered = set()
for row in rows:
    covered.update(row.split("|")[1].strip().split("/"))
assert len(rows) == 36, (len(rows), 36)
assert covered == expected, covered ^ expected
for _, p, n in board["pairs"]:
    assert p in s and n in s, (p, n)
for ref in ["IW1", "IW2", "IW3", "IW4", "QW1", "QW2", "QW3", "QW4", "SGN_I"]:
    assert f"| {ref} |" in s
lines = s.splitlines()
for path in ["REFIN LVDS", "LO_RX", "LO_TX", "DEM_I→THS", "DEM_Q→THS", "THS I→windows/sign",
             "THS Q→windows", "ADC channel A", "ADC channel B", "Q analog fallback", "DEM RF balun",
             "CDCL IN0", "CDCL IN1", "ADC sample clock", "ADC_DCO at FMC"]:
    assert any(line.startswith("| " + path + " |") or line.startswith("| " + path + ",") for line in lines), path
assert "Pending" not in s and "/home/" not in s and "/tmp/" not in s
print("PASS: 36 D1 pair/group rows cover all", len(expected), "FMC signals")
print("PASS: all 25 declared LVDS P/N net names appear")
print("PASS: all non-FMC and pseudo-differential path rows appear")
print("PASS: no placeholders, absolute home paths, or /tmp paths in report")
