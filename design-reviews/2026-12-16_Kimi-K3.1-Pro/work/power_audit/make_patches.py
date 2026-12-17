#!/usr/bin/env python3
"""Create issue-only patches from pre-edit snapshots without including concurrent work."""
import difflib
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONFIG = {
    "P10-ads7953-supply": [("gen/blocks2.py", lambda h: "+VBD" in h or "C1241" in h)],
    "P3-mast-ovlo": [("gen/blocks2.py", lambda h: "OVLO=" in h), ("gen/model.py", lambda h: True)],
    "P9-jack-uvlo-doc-model": [("gen/blocks.py", lambda h: True), ("docs/DESIGN_NOTES.md", lambda h: True)],
    "P6-startup-out-off": [("gen/build_model.py", lambda h: True)],
}


def hunks(diff):
    current = []
    for line in diff:
        if line.startswith("@@") and current:
            yield "".join(current)
            current = [line]
        else:
            current.append(line)
    if current:
        yield "".join(current)


for issue, files in CONFIG.items():
    output = []
    for rel, select in files:
        base = ROOT / "work/power_audit/patch_base" / issue / "project" / rel
        current = ROOT / "project" / rel
        before = base.read_text().splitlines(keepends=True)
        after = current.read_text().splitlines(keepends=True)
        diff = list(difflib.unified_diff(before, after, fromfile="a/" + rel, tofile="b/" + rel, n=3))
        chosen = [h for h in hunks(diff[2:]) if select(h)]
        if not chosen:
            raise RuntimeError(f"no selected hunks for {issue}: {rel}")
        output.append(f"diff --git a/{rel} b/{rel}\n")
        output.extend([diff[0], diff[1]])
        output.extend(chosen)
    patch = ROOT / "patches" / (issue + ".patch")
    patch.write_text("".join(output))
    print(patch.relative_to(ROOT), "hunks", sum(text.startswith("@@") for text in output))
