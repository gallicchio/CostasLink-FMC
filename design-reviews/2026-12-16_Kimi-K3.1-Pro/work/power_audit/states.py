#!/usr/bin/env python3
"""Compute rail ranges in the exact states declared by the reviewed generator, without writing project files."""
import json
import os
import pathlib
import sys

os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1] / "project"
sys.path.insert(0, str(ROOT / "gen"))
import build_model  # noqa: E402

c = build_model.build()  # in-memory model assembly only: build_model.main() is not called
nets = sorted(set(c.rails) | set(c.derived) | {"GND"})
state_ranges = {}
for st in build_model.STATES:
    state_ranges[st["name"]] = {n: c.rail_range(n, st) for n in nets}
regs = {k: dict(v) for k, v in c.regs.items()}
derived = {k: list(v) for k, v in c.derived.items()}
rails = {k: dict(name=v.name, nom=v.nom, lo=v.lo, hi=v.hi, source=v.source, parent=v.parent, needs=list(v.needs))
         for k, v in c.rails.items()}
(HERE / "states.json").write_text(json.dumps({"states": state_ranges, "regs": regs, "derived": derived, "rails": rails}, indent=1))
with (HERE / "states.tsv").open("w") as f:
    f.write("net\t" + "\t".join(state_ranges) + "\n")
    for n in nets:
        f.write(n + "\t" + "\t".join("off" if state_ranges[s][n] == (0.0, 0.0) else
                                      "%.4g..%.4g" % tuple(state_ranges[s][n]) for s in state_ranges) + "\n")
print(f"Wrote {len(nets)} supply/filter nets across {len(state_ranges)} states; no project files written")
