#!/usr/bin/env python3
"""Create topic-only patches without including unrelated working-tree edits."""
import os
import subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PROJECT = os.path.join(ROOT, "project")
PATCHES = os.path.join(ROOT, "patches")
os.makedirs(PATCHES, exist_ok=True)


def diff(path):
    return subprocess.check_output(["git", "-C", PROJECT, "diff", "--", path], text=True)


def hunk_with(text, marker):
    header, hunks, current = [], [], None
    for line in text.splitlines(keepends=True):
        if line.startswith("@@ "):
            if current is not None:
                hunks.append(current)
            current = [line]
        elif current is None:
            header.append(line)
        else:
            current.append(line)
    if current is not None:
        hunks.append(current)
    selected = [h for h in hunks if any(marker in line for line in h)]
    assert len(selected) == 1, (marker, len(selected))
    return "".join(header + selected[0])


experiment = diff("docs/EXPERIMENT_SETUP.md")
pockels_experiment = hunk_with(experiment, "Do not connect Pockels high voltage")
sync_experiment = hunk_with(experiment, "someone can delay one direction by Δ")
outputs = {
    "B4-pockels-safety-doc.patch": pockels_experiment + diff("docs/OPTICS_IO.md"),
    "B4-sync-equation-doc.patch": sync_experiment + diff("docs/SYNCHRONIZATION.md"),
    "G3-thermal-finite-guard.patch": diff("sim/thermal.py"),
    "G1-rail-drop-comment.patch": diff("tools/rail_drop.py"),
}
for name, text in outputs.items():
    with open(os.path.join(PATCHES, name), "w") as f:
        f.write(text)
    print(name, len(text.splitlines()), "lines")
