#!/usr/bin/env python3
"""Does each release gate fail when it should? Each gate is run on a copy of a good board spoiled in one way it exists
to catch; a gate that passes the spoiled board is broken. (DESIGN_NOTES.md 17.10 and 18.8: four of this board's
gates were found passing what they did not measure: the latency lengths left out every net on In5, the rails'
resistances left out 27 pins, the DRC wrapper returned 0 whatever it found, a limit sat where the board stood.)

    python3 tools/gate_selftest.py [board.kicad_pcb] [--only=GATE ...]      default hardware/CostasLink-FMC.kicad_pcb (not changed)

Each case: a copy in build/selftest/<case>/, one change made with KiCad's Python, the gate run on it; the case
passes when the gate exits non-zero (and, first, the same gate passes the unspoiled copy, so that a gate failing on
every board is not taken for one that works). Exit 1 if a gate misses its fault.
"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
import board_info as BI                                                 # noqa: E402
import kienv                                                            # noqa: E402

EM = os.path.expanduser("~/.local/micromamba/envs/em/bin/python")
OUT = os.path.join(ROOT, "build", "selftest")

# the spoiling, as KiCad Python run on the copy: `b` is the board; it is saved after
SPOIL = {
    # a pair's leg made 0.4 mm longer: one of its segments moved sideways and a jog added
    "pair_check": '''
segs = [t for t in b.GetTracks() if t.GetNetname() == "IW1_P" and t.GetClass() == "PCB_TRACK"]
t = max(segs, key=lambda s: s.GetLength())
e = t.GetEnd(); m = pcbnew.VECTOR2I((t.GetStart().x + e.x) // 2, (t.GetStart().y + e.y) // 2)
t.SetEnd(m)
for a, c in ((m, pcbnew.VECTOR2I(m.x, m.y + pcbnew.FromMM(0.2))), (pcbnew.VECTOR2I(m.x, m.y + pcbnew.FromMM(0.2)),
             pcbnew.VECTOR2I(e.x, e.y + pcbnew.FromMM(0.2))), (pcbnew.VECTOR2I(e.x, e.y + pcbnew.FromMM(0.2)), e)):
    n = pcbnew.PCB_TRACK(b); n.SetStart(a); n.SetEnd(c); n.SetWidth(t.GetWidth()); n.SetLayer(t.GetLayer())
    n.SetNet(t.GetNet()); b.Add(n)
''',
    # a cell's capacitor turned round
    "cell_pads": '''
fp = b.FindFootprintByReference("C901"); fp.SetOrientationDegrees(fp.GetOrientationDegrees() + 180)
''',
    # a bypass capacitor moved 10 mm from its chip
    "pin_distance": '''
fp = b.FindFootprintByReference("C901"); p = fp.GetPosition()
fp.SetPosition(pcbnew.VECTOR2I(p.x + pcbnew.FromMM(10), p.y))
''',
    # a track of one net laid across another net's pad
    "drc": '''
fp = b.FindFootprintByReference("U402"); pads = sorted(fp.Pads(), key=lambda q: q.GetNumber())
a, c = pads[0].GetPosition(), pads[1].GetPosition()
n = pcbnew.PCB_TRACK(b); n.SetStart(a); n.SetEnd(c); n.SetWidth(pcbnew.FromMM(0.15)); n.SetLayer(pcbnew.F_Cu)
n.SetNet(pads[0].GetNet()); b.Add(n)
''',
    # a supply track made 0.05 mm wide over its whole length: its rail's resistance rises
    "rail_drop": '''
for t in b.GetTracks():
    if t.GetNetname() == "3V3_PLL_TX" and t.GetClass() == "PCB_TRACK":
        t.SetWidth(pcbnew.FromMM(0.05))
for z in list(b.Zones()):
    if z.GetNetname() == "3V3_PLL_TX":
        b.Remove(z)
''',
    # a converter's switch node back at the 0.10 mm it was first laid with
    "neck_check": '''
for t in b.GetTracks():
    if t.GetNetname() == "SW_3V8" and t.GetClass() == "PCB_TRACK":
        t.SetWidth(pcbnew.FromMM(0.10))
''',
    # a ferrite's far end on a net that no list knows: the same gate must refuse to pass over it
    "neck_check_unknown": '''
n = pcbnew.NETINFO_ITEM(b, "NEW_POWER")
b.Add(n)
b.FindFootprintByReference("FB1160").FindPadByNumber("1").SetNet(b.FindNet("NEW_POWER"))
''',
    # a part the schematic draws, taken off the board
    "parity_check": '''
b.Remove(b.FindFootprintByReference("C403"))
''',
}
GATES = {
    "pair_check": [sys.executable, "tools/pair_check.py"],
    "cell_pads": [sys.executable, "tools/cell_pads.py"],
    "pin_distance": [sys.executable, "tools/pin_distance.py"],
    "drc": [sys.executable, "tools/drc.py"],
    "rail_drop": [EM, "tools/rail_drop.py"],
    "neck_check": [sys.executable, "tools/neck_check.py"],
    "neck_check_unknown": [sys.executable, "tools/neck_check.py"],
    "parity_check": [sys.executable, "tools/parity_check.py"],
}


def copy_project(dst, src_pcb):
    os.makedirs(dst, exist_ok=True)
    shutil.copy(src_pcb, os.path.join(dst, BI.NAME + ".kicad_pcb"))
    for f in os.listdir(BI.HW):
        if f.endswith((".kicad_sch", ".kicad_pro", ".kicad_dru")) or f in ("sym-lib-table", "fp-lib-table"):
            shutil.copy(os.path.join(BI.HW, f), dst)
    if not os.path.exists(os.path.join(dst, "lib")):
        os.symlink(os.path.join(BI.HW, "lib"), os.path.join(dst, "lib"))
    return os.path.join(dst, BI.NAME + ".kicad_pcb")


def spoil(pcb, code):
    prog = "import pcbnew\nb = pcbnew.LoadBoard(%r)\n%s\nb.Save(%r)\n" % (pcb, code, pcb)
    r = subprocess.run(kienv.python() + ["-c", prog], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("spoiling failed:\n" + r.stderr[-800:])


def run(gate, pcb):
    r = subprocess.run(GATES[gate] + [pcb], cwd=ROOT, capture_output=True, text=True)
    text = r.stdout + r.stderr
    said = any(k in text for k in ("FAIL", "UNREACHED", "OVER ", "Traceback"))
    return (r.returncode != 0 or said), text.strip().splitlines()[-1:] or [""]


def main():
    only = [a[7:] for a in sys.argv[1:] if a.startswith("--only=")]
    if any(a.startswith("-") and not a.startswith("--only=") for a in sys.argv[1:]) or set(only) - set(SPOIL):
        raise SystemExit("usage: gate_selftest.py [board.kicad_pcb] [--only=GATE ...]      it takes half an hour whole; the gates: " + " ".join(SPOIL))
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    good = os.path.abspath(args[0]) if args else BI.PCB
    rows, missed = [], []
    for gate, code in SPOIL.items():
        if only and gate not in only:
            continue
        clean = copy_project(os.path.join(OUT, gate, "clean"), good)
        bad_clean, last_c = run(gate, clean)
        spoiled = copy_project(os.path.join(OUT, gate, "spoiled"), good)
        spoil(spoiled, code)
        bad_sp, last_s = run(gate, spoiled)
        ok = (not bad_clean) and bad_sp
        verdict = ("catches its fault" if ok else "MISSED: passes the spoiled board" if not bad_sp
                   else "fails the clean board too: no test")
        rows.append(dict(gate=gate, clean_fails=bad_clean, spoiled_fails=bad_sp, verdict=verdict))
        print("%-14s %s\n      clean:   %s\n      spoiled: %s" % (gate, verdict, last_c[0][:150], last_s[0][:150]))
        if not ok:
            missed.append(gate)
    json.dump(rows, open(os.path.join(OUT, "selftest.json"), "w"), indent=1)
    print("gate_selftest: %d gates tried on a spoiled board, %d caught their fault%s"
          % (len(rows), len(rows) - len(missed), ("; not: " + " ".join(missed)) if missed else ""))
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
