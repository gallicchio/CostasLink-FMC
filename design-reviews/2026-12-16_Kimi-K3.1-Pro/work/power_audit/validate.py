#!/usr/bin/env python3
"""Structural checks for the completed standalone fragment."""
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
report = (HERE.parent / "power_audit.md").read_text()
inv = json.loads((HERE / "inventory.json").read_text())["records"]
errors = []
refs = [r["ref"] for r in inv]
for ref in refs:
    if not re.search(r"\b" + re.escape(ref) + r"\.\d+", report):
        errors.append(f"missing numbered pin mapping for {ref}")
for token in ("None", "MISSING_FILE", "abs max 1e", "Traceback"):
    if token in report:
        errors.append(f"unexpected token: {token}")
if re.search(r"\bnan\b", report):
    errors.append("unexpected numeric NaN")
for finding in range(1, 13):
    if not re.search(rf"\| P{finding} \|", report):
        errors.append(f"missing finding row P{finding}")
for required in ("212/212 supply-pin instances", "100/100 active devices", "C4 —", "C5 —",
                 "Commands, scripts and reproducibility", "Limitations", "Do not order unchanged"):
    if required not in report:
        errors.append(f"missing required section/text: {required}")
for line in report.splitlines():
    if "**VOUT**" in line and "GND−VOUT" in line and r"\|GND−VOUT\|" not in line:
        errors.append("unescaped absolute-value pipe in VOUT row")
maker_paths = re.findall(r"Maker source: `project/([^`]+)`", report)
for path in maker_paths:
    if not (HERE.parents[1] / "project" / path).exists():
        errors.append(f"missing maker source {path}")
if len(maker_paths) != 39:
    errors.append(f"expected 39 maker tables, found {len(maker_paths)}")
checks = (HERE / "checks.log").read_text()
if "COVERAGE supply-pin instances 212" not in checks:
    errors.append("independent supply-pin count is not 212")
print(f"devices={len(refs)}; maker_tables={len(maker_paths)}; findings=12; report_bytes={len(report.encode())}")
if errors:
    print("\n".join("ERROR " + e for e in errors))
    raise SystemExit(1)
print("VALIDATION PASS")
