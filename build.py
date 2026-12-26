#!/usr/bin/env python3
"""One command for everything that can be built so far (PLAN.md section 8).

    python3 build.py             the carriers' pin maps, the interface and its constraint files, the power budget
    python3 build.py --survey    also ask JLCPCB for today's stock and prices (network; cached for a day)

Exits non-zero if any step's checks fail. The schematic, the board and the release join this as they exist.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = [("where the FMC pins land on each carrier", ["tools/fmc_carriers.py"]),
         ("the module's interface, its checks and constraint files", ["gen/fmc_pins.py"]),
         ("the transmit drive's five levels, from the FPGA maker's driver models", ["sim/tx_drive.py"]),
         ("the part definitions and their citations", ["tools/check_part.py"]),
         ("each used part's pins and limits against a second witness", ["tools/compare_parts.py"]),
         ("the circuit model and its rules, in every power state", ["gen/build_model.py"]),
         ("the rules themselves, against twelve wired faults", ["tests/test_model.py"]),
         ("the router, on boards small enough to know the answer", ["tests/test_router.py"]),
         ("the drawn schematic, read back through KiCad and compared with the model", ["gen/draw.py"])]
if "--survey" in sys.argv:
    STEPS.append(("JLCPCB's stock and prices for the candidate parts", ["tools/parts_survey.py"]))
bad = 0
for what, cmd in STEPS:
    print("== " + what)
    if cmd[0] == "tools/check_part.py":                  # the definitions that exist so far
        import glob
        cmd = cmd + sorted(glob.glob(os.path.join(HERE, "gen", "parts", "*.json")) +
                           glob.glob(os.path.join(HERE, "gen", "parts", "a", "*.json")))
        if len(cmd) == 1:
            print("   (none yet)")
            continue
    r = subprocess.run([sys.executable] + cmd, cwd=HERE)
    if r.returncode:
        print("   FAILED: " + " ".join(cmd))
        bad += 1
sys.exit(1 if bad else 0)
