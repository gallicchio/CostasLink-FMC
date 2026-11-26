#!/usr/bin/env python3
"""Every gate a routed board passes before the order, in one run, summarised.

    python3 tools/final_checks.py [build/trialX/CostasLink-FMC.kicad_pcb]

With a trial's board: it is copied into hardware/ first (the shipped board), with its placement, so that the release
and every check read the same file. Then, in order:
  1. DRC with the zones refilled (tools/drc.py; the filled board is saved beside the report);
  2. the release: gerbers, drill, BOM, CPL, placement checks (mfg/make_release.py);
  3. the launches and relief windows in the plotted gerbers (tools/launch_check.py);
  4. the rails' DC resistance and drop on the filled board (tools/rail_drop.py);
  5. the receive and transmit chains whole on the filled, routed copper (sim/aslaid/cascade.py).
Each step's last lines are printed; the run stops at nothing, so one report shows every gate.
"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EM = os.path.expanduser("~/.local/micromamba/envs/em/bin/python")
sys.path.insert(0, os.path.join(ROOT, "gen"))
import board_info as BI                                                 # noqa: E402


def step(name, cmd, env=None, tail=14):
    print("== %s: %s" % (name, " ".join(os.path.relpath(c, ROOT) if c.startswith(ROOT) else c for c in cmd)), flush=True)
    e = dict(os.environ)
    e.update(env or {})
    r = subprocess.run(cmd, cwd=ROOT, env=e, capture_output=True, text=True)
    lines = (r.stdout + r.stderr).strip().splitlines()
    for ln in lines[-tail:]:
        print("   " + ln[:230])
    print("   (exit %d)" % r.returncode, flush=True)
    return r.returncode


def main():
    if len(sys.argv) > 1:
        src = os.path.abspath(sys.argv[1])
        shutil.copy(src, BI.PCB)
        for f in ("placement.json",):
            p = os.path.join(os.path.dirname(src), f)
            if os.path.exists(p):
                shutil.copy(p, os.path.join(ROOT, "build", f))
        print("final_checks: %s -> %s" % (os.path.relpath(src, ROOT), os.path.relpath(BI.PCB, ROOT)))
    subprocess.run([sys.executable, os.path.join(ROOT, "gen", "project.py")], cwd=ROOT, capture_output=True)
    step("fix-ups that need no routing", [sys.executable, "tools/post_fixups.py", BI.PCB], tail=3)
    step("DRC", [sys.executable, "tools/drc.py", BI.PCB], tail=24)
    filled = os.path.join(ROOT, "build", "drc", BI.NAME + ".kicad_pcb")
    if os.path.exists(filled):
        shutil.copy(filled, BI.PCB)               # ship the board as DRC refilled and checked it (CLAUDE_PCB.md section 5)
    step("release", [sys.executable, "mfg/make_release.py"], tail=6)
    step("launches in the gerbers", [EM, "tools/launch_check.py"], tail=12)
    step("rails", [EM, "tools/rail_drop.py", filled], tail=8)
    step("chains whole", [EM, "sim/aslaid/cascade.py"], env={"ASLAID_PCB": filled}, tail=16)


if __name__ == "__main__":
    main()
