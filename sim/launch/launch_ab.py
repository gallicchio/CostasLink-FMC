#!/usr/bin/env python3
"""A/B of the through-hole launch: as drawn, and with the pin's stub taken away (no barrel below the top pad, no pin
or legs under the board, no solder fillet, no bottom pad), on a coarser mesh than launch_fmc.py's study so that each
runs in about an hour. If the launch's 0.8-1.0 pF is the stub's, the second is a good launch and the first is not.

    python3 sim/launch/launch_ab.py asdrawn|nostub        (prints launch_fmc.metrics as JSON)

The fence at +-0.675 mm, this board's (gen/copper.fences: half the line, the gap, a via's radius and 0.05 mm).
"""
import json
import sys

import launch_fmc as L

which = sys.argv[1]
geo = dict(antipad=4.0, fence_y=0.675, res_trace=0.06, res_fine=0.14)
if which == "nostub":
    geo.update(barrel=False, pin_below=0.0, legs_below=0.0, solder_h=0.0, bcu_pad=False)
elif which != "asdrawn":
    raise SystemExit("asdrawn or nostub")
r = L.run(threads=4, nrts=90000, **geo)
print(json.dumps(L.metrics(r), indent=1))
