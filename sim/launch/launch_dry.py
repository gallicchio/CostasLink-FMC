#!/usr/bin/env python3
"""Which primitive openEMS calls unused in launch_fmc.py's geometry ("Warning: Unused primitive (type: Polygon) detected
in property: PEC!" and the same for a Box, in every solve of 2026-11-26): the geometry set up and run for 2 steps with
one feature at a time taken away; the warning that goes away with a feature names it.

    python3 sim/launch/launch_dry.py         prints, per variant, the warnings openEMS gave
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
VARIANTS = {
    "as run": {},
    "no fence": dict(fence_x0=0),
    "no bottom pad": dict(bcu_pad=False),
    "no legs": dict(legs_below=0.0),
    "taper 0.3 mm": dict(taper_len=0.3),
    "no pin below": dict(pin_below=0.0, legs_below=0.0, solder_h=0.0),
}

if len(sys.argv) > 1:
    import launch_fmc as L
    geo = dict(antipad=4.0, **eval(sys.argv[1]))
    L.run(threads=1, nrts=2, **geo)
    sys.exit(0)

for name, kw in VARIANTS.items():
    out = subprocess.run([sys.executable, os.path.abspath(__file__), repr(kw)], cwd=HERE, capture_output=True, text=True)
    warns = sorted({ln.strip() for ln in (out.stdout + out.stderr).splitlines() if "Unused primitive" in ln})
    print("%-16s %s" % (name, "; ".join(warns) or "no unused primitive"), flush=True)
