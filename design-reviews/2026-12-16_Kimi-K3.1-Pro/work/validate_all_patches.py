#!/usr/bin/env python3
"""Apply every review patch to a disposable clean clone and validate the result."""
import ast
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "project"
ORDER = {"RF01-tx-attenuation-doc.patch": 0, "IO-documentation-init-trim.patch": 1}
PATCHES = sorted((ROOT / "patches").glob("*.patch"), key=lambda path: (ORDER.get(path.name, 2), path.name))
SCRATCH = ROOT / "work" / "big" / "tmp"
LOG = ROOT / "work" / "patch_validation.log"


def run(command, cwd, output):
    try:
        text = subprocess.check_output(command, cwd=cwd, text=True, stderr=subprocess.STDOUT)
    except subprocess.CalledProcessError as exc:
        output.write("$ " + " ".join(map(str, command)) + "\n" + exc.output)
        output.flush()
        raise
    output.write("$ " + " ".join(map(str, command)) + "\n" + text)
    return text


def main():
    assert PATCHES, "no patches found"
    SCRATCH.mkdir(parents=True, exist_ok=True)
    with LOG.open("w") as output, tempfile.TemporaryDirectory(prefix="validate-", dir=SCRATCH) as temp:
        clone = Path(temp) / "project"
        run(["git", "clone", "-q", "--no-hardlinks", str(SOURCE), str(clone)], ROOT, output)
        commit = run(["git", "rev-parse", "HEAD"], clone, output).strip()
        assert commit == "f66d640b4baf992861307cdad44cf1e63ec03880", commit
        for patch in PATCHES:
            output.write(f"\n== {patch.name} ==\n")
            run(["git", "apply", "--check", str(patch)], clone, output)
            run(["git", "apply", "--stat", str(patch)], clone, output)
            run(["git", "apply", str(patch)], clone, output)
        run(["git", "diff", "--check"], clone, output)
        changed = run(["git", "diff", "--name-only"], clone, output).splitlines()
        python_files = [name for name in changed if name.endswith(".py")]
        for name in python_files:
            ast.parse((clone / name).read_text(), filename=name)
        notes = (clone / "docs" / "DESIGN_NOTES.md").read_text()
        assert "about 103 uV a step" in notes and "-8.37 to -5.60 dBm" in notes
        assert "5.6 to 8.4 dB" in notes and "46 uV a step" not in notes
        bringup = (clone / "docs" / "BRINGUP.md").read_text()
        assert "Threshold and trim DACs" in bringup and "Fast ADC" in bringup
        assert "VCXO control and rails" in bringup and "J18 to 2.5 V" in bringup
        output.write("PASS: rebased documentation contains both TX corrections and all initialization/VADJ/VCXO instructions.\n")
        output.write(f"\nPASS: {len(PATCHES)} patches applied to {commit[:7]}; "
                     f"{len(changed)} changed files; AST parsed {len(python_files)} Python files; diff check passed.\n")
        assert changed, "combined patches produced no changes"
        shutil.rmtree(clone)
    print(LOG.read_text().splitlines()[-1])


if __name__ == "__main__":
    main()
