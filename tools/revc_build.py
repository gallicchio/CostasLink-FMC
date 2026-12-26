#!/usr/bin/env python3
"""Rev C's board from rev B's, stage by stage, in build/revC. Each stage reads what the one before wrote.

    python3 tools/revc_build.py place              rev B's board stripped, every new part placed          -> s1, s2.kicad_pcb
    python3 tools/revc_build.py pair               launches, antipads, pours; the FPGA's second clock pair -> s3, s4
    python3 tools/revc_build.py route [PASSES [FORMER]]  everything else (default 30 passes; FORMER: an out.txt to start from), then KiCad's DRC   -> s5
                                                  loose ends taken up, ground vias on the tongue     -> s6
                                                  the bare ring round the station clock             -> s7
    python3 tools/revc_build.py finish             the last part of route alone: the answer in out.txt laid, checked, trimmed
    python3 tools/revc_build.py all

The router and KiCad's checks run under a memory limit of 16 GB where systemd-run is there: on 2026-12-26 the router
filled 82 GB, and the kernel stopped the whole session with it. A pass takes about a minute and 1.5 GB.
"""
import glob
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join("build", "revC")
EM = os.environ.get("COSTASLINK_EM") or next(iter(glob.glob(os.path.expanduser("~/.local/micromamba/envs/em/bin/python"))), sys.executable)
LIMIT = ["systemd-run", "--user", "--scope", "-q", "-p", "MemoryMax=16G", "-p", "MemorySwapMax=0"] if shutil.which("systemd-run") else []


def b(name):
    return os.path.join(B, name)


def run(*cmd, ok=(0,)):
    """Runs one step and stops everything at a fault; the exit code, where `ok` allows more than one."""
    print("$ " + " ".join(cmd), flush=True)
    r = subprocess.run(LIMIT + ["nice"] + list(cmd), cwd=ROOT, env=dict(os.environ, OMP_NUM_THREADS="2"))
    if r.returncode not in ok:
        sys.exit("stopped: exit %d" % r.returncode)
    return r.returncode


def py(*a, **k):
    return run(sys.executable, *a, **k)


def place():
    os.makedirs(os.path.join(ROOT, B), exist_ok=True)
    py("gen/board.py", "--input")                                        # the model as the board tools read it
    py("tools/revc_eco.py", "shapes", b("shapes.json"))
    py("tools/revc_eco.py", "strip", b("s1.kicad_pcb"))
    py("tools/board_geometry.py", b("s1.kicad_pcb"), b("g1.json"))
    py("tools/revc_eco.py", "courts", b("s1.kicad_pcb"), b("g1.json.courts"))
    run(EM, "tools/revc_place.py", b("g1.json"), b("shapes.json"), b("place.json"))
    py("tools/revc_eco.py", "parts", b("s1.kicad_pcb"), b("place.json"), b("s2.kicad_pcb"))


def router():
    run("g++", "-O2", "-std=c++17", "-o", b("multi_route"), "tools/multi_route.cpp")


def pair():
    router()
    py("tools/revc_eco.py", "pre", b("s2.kicad_pcb"), b("s3.kicad_pcb"))
    py("tools/board_geometry.py", b("s3.kicad_pcb"), b("g3.json"))
    run(EM, "tools/revc_route.py", "prep", b("g3.json"), b("inp.txt"), "--pairs")
    run(b("multi_route"), b("inp.txt"), b("outp.txt"), "1", ok=(0, 3))
    run(EM, "tools/revc_route.py", "read", b("g3.json"), b("outp.txt"), b("layp.json"), "--pairs")
    py("tools/revc_eco.py", "lay", b("s3.kicad_pcb"), b("layp.json"), b("s4.kicad_pcb"))


def route(passes="30", *former):
    router()
    py("tools/board_geometry.py", b("s4.kicad_pcb"), b("g4.json"))
    run(EM, "tools/revc_route.py", "prep", b("g4.json"), b("in.txt"))
    run(b("multi_route"), b("in.txt"), b("out.txt"), passes, *former, ok=(0, 3))   # 3: some nets still share room; `read` names them
    finish()


def finish():
    """The router's answer on the board, KiCad's DRC, and what hangs loose taken up."""
    run(EM, "tools/revc_route.py", "read", b("g4.json"), b("out.txt"), b("lay.json"))
    py("tools/revc_eco.py", "lay", b("s4.kicad_pcb"), b("lay.json"), b("s5.kicad_pcb"))
    py("tools/drc.py", b("s5.kicad_pcb"), ok=(0, 1))
    for _ in range(12):                                                  # a loose end hides the next one
        if py("tools/revc_eco.py", "trim", b("s5.kicad_pcb"), "build/drc/drc.json", ok=(0, 3)) == 3:
            break
        py("tools/drc.py", b("s5.kicad_pcb"), ok=(0, 1))
    py("tools/board_geometry.py", b("s5.kicad_pcb"), b("g5.json"))
    run(EM, "tools/revc_stitch.py", b("g5.json"), b("stitch.json"))
    py("tools/revc_eco.py", "lay", b("s5.kicad_pcb"), b("stitch.json"), b("s6.kicad_pcb"))
    py("tools/revc_ring.py", b("s6.kicad_pcb"), b("s7.kicad_pcb"))
    py("tools/drc.py", b("s7.kicad_pcb"), ok=(0, 1))
    py("tools/drc_show.py")


if __name__ == "__main__":
    a = sys.argv[1:] or ["-h"]
    if a[0] == "all":
        place(), pair(), route()
    elif a[0] in ("place", "pair", "route", "finish"):
        globals()[a[0]](*a[1:])
    else:
        sys.exit(__doc__)
