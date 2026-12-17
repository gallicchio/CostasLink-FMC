#!/usr/bin/env python3
"""In-memory DNP audit; writes only beside this script and never invokes the build."""
import json
import os
import sys

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "project"))
sys.path.insert(0, os.path.join(ROOT, "gen"))
import build_model

DNP = ["C775", "C860", "C861", "C862", "C870", "C871", "C872"]


def check(fit):
    c = build_model.build()
    for ref in DNP:
        assert c.parts[ref].dnp, ref
        c.parts[ref].dnp = ref in fit
    c.check(build_model.STATES)
    return c, [list(x) for x in c.findings]


def main():
    base, base_findings = check(set())
    result = {"states": [s["name"] for s in build_model.STATES],
              "all_off": base_findings,
              "parts": {},
              "all_fitted": None}
    for ref in DNP:
        c, findings = check({ref})
        new = [x for x in findings if x not in base_findings]
        gone = [x for x in base_findings if x not in findings]
        result["parts"][ref] = {
            "value": c.parts[ref].value,
            "pins": c.parts[ref].net,
            "new_findings": new,
            "removed_findings": gone,
            "errors": [x for x in findings if x[0] == "error"],
            "net_nodes": {net: nodes for net, nodes in c.nets.items()
                          if any(r == ref for r, _ in nodes)},
        }
        print(ref, c.parts[ref].value, c.parts[ref].net,
              "new", len(new), "gone", len(gone), "errors", len(result["parts"][ref]["errors"]))
    c, findings = check(set(DNP))
    result["all_fitted"] = {
        "findings": findings,
        "new_findings": [x for x in findings if x not in base_findings],
        "removed_findings": [x for x in base_findings if x not in findings],
    }
    print("all fitted: new", len(result["all_fitted"]["new_findings"]),
          "gone", len(result["all_fitted"]["removed_findings"]),
          "errors", sum(x[0] == "error" for x in findings))
    with open(os.path.join(os.path.dirname(__file__), "dnp_model_results.json"), "w") as f:
        json.dump(result, f, indent=1)


if __name__ == "__main__":
    main()
