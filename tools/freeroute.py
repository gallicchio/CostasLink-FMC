#!/usr/bin/env python3
"""Finish a board's routing with Freerouting, after gen/board.py has laid the planned copper (COSTASLINK_PLANNED=1).

    python3 tools/freeroute.py <board.kicad_pcb> [passes]

KiCad exports the board as a Specctra DSN (its locked copper as fixed wires, In1 and In4 as ground planes),
Freerouting (2.0, headless) routes the rest, KiCad imports the session, then the ground fills on all six layers,
tidy, and the board is saved next to the input as <name>_routed.kicad_pcb. CLAUDE_PCB.md section 5 says Freerouting
made things worse where it routed whole boards; here it only finishes what the planned stage leaves.
"""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
JAR = os.path.join(HERE, "freerouting.jar")

if "--inside" not in sys.argv:
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT))

import pcbnew                                                           # noqa: E402
import floorplan as F                                                   # noqa: E402

args = [a for a in sys.argv[1:] if a != "--inside"]
pcb = os.path.abspath(args[0])
passes = int(args[1]) if len(args) > 1 else 40
base = os.path.splitext(pcb)[0]
board = pcbnew.LoadBoard(pcb)
dsn, ses = base + ".dsn", base + ".ses"
t0 = time.time()
if not pcbnew.ExportSpecctraDSN(board, dsn):
    sys.exit("freeroute: the DSN export failed")
cmd = ["java", "-Djava.awt.headless=true", "-jar", JAR, "-de", dsn, "-do", ses, "-mp", str(passes), "-mt", "8",
       "--gui.enabled=false"]
print("freeroute: " + " ".join(os.path.basename(c) for c in cmd), flush=True)
r = subprocess.run(cmd, capture_output=True, text=True, timeout=5400)
tail = (r.stdout + r.stderr).strip().splitlines()[-15:]
print("\n".join("   " + l for l in tail))
if not os.path.exists(ses):
    sys.exit("freeroute: no session file")
if not pcbnew.ImportSpecctraSES(board, ses):
    sys.exit("freeroute: the session import failed")
import routing as RT                                                    # noqa: E402
import copper                                                           # noqa: E402
import tidy                                                             # noqa: E402
P = lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))    # noqa: E731
B = lambda v: (pcbnew.ToMM(v.x), pcbnew.ToMM(v.y))                       # noqa: E731
for z in list(board.Zones()):
    if not z.GetIsRuleArea():
        board.Remove(z)
R = RT.Router(board, P, B, F.L, F.W)
copper.ground_fills(R)
for z in board.Zones():
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
j, rr = tidy.tidy(board)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
out = base + "_routed.kicad_pcb"
board.Save(out)
board.BuildConnectivity()
print("freeroute: %d nets unrouted by KiCad's count; tidy joined %d, removed %d -> %s (%.0f s)" % (
    board.GetConnectivity().GetUnroutedCount(), j, rr, os.path.relpath(out, ROOT), time.time() - t0))
