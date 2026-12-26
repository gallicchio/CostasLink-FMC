#!/usr/bin/env python3
"""Every gate (tools/final_checks.py) on a whole copy of the project under build/trial, so that the shipped board in
hardware/ stays as it is until the copy has passed.

    python3 tools/trial_checks.py                 copy the project, run every gate there, print the report
    python3 tools/trial_checks.py --install       copy the trial's hardware/ and mfg/release_revC/ back, if every gate that
                                                  is not in KNOWN was met there

final_checks.py works on hardware/ in place: it moves the board, fixes it up, fills it and writes it back before the
first gate has spoken. A change to the copper is tried here first (2026-12-24). The copy leaves out .git,
design-reviews/ and build/ (but for the files the gates read) and links datasheets/. The report is build/trial/final_checks.log.
"""
import glob
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "gen"))
import board_info as BI                                                 # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRIAL = os.path.join(ROOT, "build", "trial")
LOG = os.path.join(TRIAL, "final_checks.log")
# the gates that may stay unmet: a word of the gate's line in the report, and where it is argued
KNOWN = {"chains whole": "C5, docs/DESIGN_NOTES.md 19.1",
         # the release prints a short part last, after every other failure, so this line means that nothing else failed
         "release: FAIL: JLCPCB is short": "a part to buy before the order (FABRICATION_NOTES.txt), nothing in the board"}


def copy():
    if os.path.isdir(TRIAL):
        shutil.rmtree(TRIAL)
    os.makedirs(os.path.join(TRIAL, "build"))
    for name in sorted(os.listdir(ROOT)):
        src, dst = os.path.join(ROOT, name), os.path.join(TRIAL, name)
        if name in (".git", "build", "design-reviews"):
            continue
        if name == "datasheets":
            os.symlink(src, dst)
        elif os.path.isdir(src):
            shutil.copytree(src, dst, symlinks=True, ignore=shutil.ignore_patterns("__pycache__", ".history"))
        else:
            shutil.copy2(src, dst)
    for f in glob.glob(os.path.join(ROOT, "build", "*.json")):
        shutil.copy2(f, os.path.join(TRIAL, "build"))


def unmet():
    """The gates the trial did not meet, from its report's last lines; None when it did not finish."""
    lines = open(LOG, encoding="utf-8").read().splitlines() if os.path.exists(LOG) else []
    at = [i for i, ln in enumerate(lines) if ln.startswith("== final_checks:")]
    return [ln.strip() for ln in lines[at[-1] + 1:] if ln.strip()] if at else None


def main(argv):
    if "--install" not in argv:
        copy()
        with open(LOG, "w", encoding="utf-8") as f:
            subprocess.run([sys.executable, os.path.join(TRIAL, "tools", "final_checks.py")], cwd=TRIAL, stdout=f,
                           stderr=subprocess.STDOUT)
    left = unmet()
    if left is None:
        print("trial_checks: FAILED: no finished report in %s" % os.path.relpath(LOG, ROOT))
        return 1
    new = [ln for ln in left if not any(ln.startswith(k) for k in KNOWN)]
    print("trial_checks: %d gate(s) not met%s" % (len(left), ":" if left else ""))
    for ln in left:
        print("  %s %s" % ("known " if ln not in new else "NEW   ", ln))
    if new:
        return 1
    if "--install" in argv:
        for d in ("hardware", os.path.relpath(BI.RELEASE, ROOT)):
            shutil.copytree(os.path.join(TRIAL, d), os.path.join(ROOT, d), dirs_exist_ok=True, ignore=shutil.ignore_patterns(".history", "__pycache__"))   # .history is KiCad's own
        for f in glob.glob(os.path.join(TRIAL, "build", "*.json")):
            shutil.copy2(f, os.path.join(ROOT, "build"))
        os.makedirs(os.path.join(ROOT, "build", "drc"), exist_ok=True)
        shutil.copytree(os.path.join(TRIAL, "build", "drc"), os.path.join(ROOT, "build", "drc"), dirs_exist_ok=True)
        print("trial_checks: installed into hardware/ and mfg/release_revC/")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
