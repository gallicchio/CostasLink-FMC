#!/usr/bin/env python3
"""Apply/reverse each issue patch in an isolated work-area snapshot and verify exact restoration."""
import pathlib
import shutil
import subprocess

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = HERE / "patch_validation"
ISSUES = ("P10-ads7953-supply", "P3-mast-ovlo", "P9-jack-uvlo-doc-model", "P6-startup-out-off")


def run(args):
    subprocess.run(args, check=True)


def tree_hash(path):
    import hashlib
    h = hashlib.sha256()
    for f in sorted(p for p in path.rglob("*") if p.is_file()):
        h.update(str(f.relative_to(path)).encode() + b"\0" + f.read_bytes())
    return h.hexdigest()


def semantic(issue, path):
    if issue == "P10-ads7953-supply":
        text = (path / "gen/blocks2.py").read_text()
        assert '"+VBD": "3V3_A"' in text
        assert 'C1241", C("100n"), "3V3_A"' in text
        assert 'OVLO="GND"' in text  # P3 is deliberately absent
    elif issue == "P3-mast-ovlo":
        text = (path / "gen/blocks2.py").read_text()
        model = (path / "gen/model.py").read_text()
        assert 'OVLO="OV_JACK"' in text
        assert '"+VBD": "3V3_D"' in text  # P10 is deliberately absent
        assert 'g["kind"] == "switch" and g["parent"] in state.get("set", {})' in model
    elif issue == "P9-jack-uvlo-doc-model":
        blocks = (path / "gen/blocks.py").read_text()
        notes = (path / "docs/DESIGN_NOTES.md").read_text()
        assert 'lo=11.0, hi=15.0' in blocks
        assert '**11 to 15 V at the jack**' in notes
        assert 'R("402k"), vin, "UV_"' in blocks  # R350/R200 values are unchanged
    else:
        text = (path / "gen/build_model.py").read_text()
        assert '"5V0_RX", "5V0_TX", "5V0_OUT"' in text
        assert '"5V0_A", "5V0_RX", "5V0_TX", "5V0_OUT"' in text


WORK.mkdir(exist_ok=True)
for issue in ISSUES:
    source = HERE / "patch_base" / issue / "project"
    case = WORK / issue
    if case.exists():
        shutil.rmtree(case)
    shutil.copytree(source, case)
    baseline = tree_hash(case)
    patch = ROOT / "patches" / (issue + ".patch")
    run(["git", "-C", str(case), "--work-tree=.", "apply", "--check", str(patch)])
    run(["git", "-C", str(case), "--work-tree=.", "apply", str(patch)])
    semantic(issue, case)
    run(["git", "-C", str(case), "--work-tree=.", "apply", "--reverse", "--check", str(patch)])
    run(["git", "-C", str(case), "--work-tree=.", "apply", "--reverse", str(patch)])
    restored = tree_hash(case)
    assert restored == baseline, f"reverse did not restore {issue}: {restored} != {baseline}"
    print(f"{issue}: apply/check + semantic checks + reverse/check + exact baseline restore PASS")
