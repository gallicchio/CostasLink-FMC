#!/usr/bin/env python3
"""Plans D+2's five input pairs' centre lines and writes gen/input_pairs.json, which gen/fastpath.py inputs() lays.

    python3 tools/plan_input_pairs.py [folder]           (default build/plan_pairs)

1. the board as it stands when the pairs are laid: gen/board.py stopped there (COSTASLINK_STOP_AT=input_pairs), with
   the comparators' and the connector's vias and the pins' stubs but no legs; made in the folder unless it has one
2. its copper as JSON (tools/board_geometry.py)
3. each pair by tools/one_pair.py on its layer (floorplan INPUT_PAIR_LAYER), in ORDER, each with those before it as
   copper
4. their centre lines into gen/input_pairs.json

Run it again whenever the placement or anything gen/copper.py lays before the pairs changes: the generator lays the
centre lines as they are written, and a stale one meets whatever has moved (DRC and tools/pair_check.py would say so).

The order: IN2 and IN3 have the south-west to themselves. IN6 and IN4 both pass x 60 mm on In2, where there is room
for two pairs: IN6, whose pads are north of IN4's, first, so that it takes the way under TXI_J and IN4 the way between
the I/O expander and the jacks. IN5, on In5, last.

Exits 1 if a pair finds no path or breaks a rule.
"""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "gen"))
import floorplan as F                                                   # noqa: E402

EM = os.path.expanduser("~/.local/micromamba/envs/em/bin/python")      # numpy, scipy, PIL
ORDER = (2, 3, 6, 4, 5)
OUT = os.path.join(HERE, "gen", "input_pairs.json")
assert sorted(ORDER) == sorted(F.INPUT_PAIRS)

folder = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "build", "plan_pairs"))
os.makedirs(folder, exist_ok=True)
pcb = os.path.join(folder, "CostasLink-FMC.kicad_pcb")
nice = ["nice", "-n", "19", "ionice", "-c", "3"]
if not os.path.exists(pcb):
    print("plan: the board up to the pairs, in %s" % os.path.relpath(folder, HERE), flush=True)
    env = dict(os.environ, COSTASLINK_STOP_AT="input_pairs", COSTASLINK_OUT=os.path.relpath(folder, HERE))
    with open(os.path.join(folder, "run.log"), "w") as log:
        if subprocess.call(nice + [sys.executable, "gen/board.py"], cwd=HERE, env=env, stdout=log, stderr=log):
            sys.exit("plan: gen/board.py failed (see run.log)")
geo = os.path.join(folder, "geo.json")
if subprocess.call(nice + [sys.executable, os.path.join(HERE, "tools", "board_geometry.py"), pcb, geo],
                   stdout=subprocess.DEVNULL):
    sys.exit("plan: tools/board_geometry.py failed")

done, bad, out = [], 0, {}
for k in ORDER:
    pj = os.path.join(folder, "p%d.json" % k)
    cmd = nice + [EM, os.path.join(HERE, "tools", "one_pair.py"), geo, str(k), pj]
    if done:
        cmd += ["--also", ",".join(done)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    lines = [ln for ln in r.stdout.splitlines() if ln.startswith("IN%d:" % k) and "centre " in ln and "corners" in ln]
    print("plan: " + (lines[0] if lines else "IN%d: no path (exit %d)" % (k, r.returncode)), flush=True)
    if r.returncode or not lines or " 0 leg points against the rules" not in lines[0]:
        bad += 1
        print(r.stdout[-2000:] + r.stderr[-2000:])
        continue
    done.append(pj)
    p = json.load(open(pj))["pairs"][0]
    out[str(k)] = [[round(x, 4), round(y, 4)] for x, y in p["centre"]]

if bad:
    sys.exit("plan: %d of %d pairs not planned; gen/input_pairs.json left as it was" % (bad, len(ORDER)))
json.dump({"about": "D+2's input pairs' centre lines (mm, west from each comparator's vias to its FMC pads), "
                    "planned by tools/plan_input_pairs.py in the order %s; laid by gen/fastpath.py inputs() on "
                    "floorplan INPUT_PAIR_LAYER" % ", ".join("IN%d" % k for k in ORDER),
           "centre": {k: out[k] for k in sorted(out)}}, open(OUT, "w"), indent=1)
print("plan: wrote gen/input_pairs.json (%d pairs)" % len(out))
