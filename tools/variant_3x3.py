#!/usr/bin/env python3
"""The baseband amplifiers in their 3 x 3 mm package (THS4541QRGTRQ1), put onto the routed board in place of the 2 x 2 mm one:

    python3 tools/variant_3x3.py [board.kicad_pcb]      in place

U860 and U870 are changed, the parts round them moved, their own copper laid again by hand (CELL below, in millimetres from the
chip's centre, x to the right and y down, the same for both arms). What is left open after it are three slow nets, which a
router finishes: VMID (both arms), INT_SUM (beside U870).
"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "gen")]
if __name__ == "__main__" and "--inside" not in sys.argv:
    import subprocess
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:]))
import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402

LIB, NAME = "Package_DFN_QFN", "VQFN-16-1EP_3x3mm_P0.5mm_EP1.68x1.68mm"
PINS = {"1": "FBN", "2": "INP", "3": "INN", "4": "FBP", "5": "5V0_A", "6": "5V0_A", "7": "5V0_A", "8": "5V0_A", "9": "VOCM",
        "10": "AMPP", "11": "AMPN", "12": "PD", "13": "GND", "14": "GND", "15": "GND", "16": "GND", "17": "GND"}
LOCAL = ("AMPP", "AMPN", "INN", "INP", "VOCM", "PD", "FBP", "FBN")   # FBP and FBN: the outputs again, on the inputs' side
F, B, I2, I4, I5 = "F.Cu", "B.Cu", "In2.Cu", "In4.Cu", "In5.Cu"
# the parts that move: number above the arm's base -> (side, centre, the net of the pad that lies to the west)
PARTS = {"R2": (F, (2.10, -2.25), "FBP"), "C0": (F, (2.10, -3.22), "FBP"),        # feedback, OUT+ to IN-, and its unfitted capacitor
         "R3": (F, (2.10, 2.25), "FBN"), "C1": (F, (2.10, 3.22), "FBN"),
         "R0": (F, (3.10, -1.00), "INN"), "R1": (F, (3.10, 1.00), "INP"),              # 0.25 mm outward: the chip's courtyard
         "R6": (F, (-3.10, 1.00), "OUTN"), "R5": (F, (-3.10, -1.00), "OUTP"),
         "C4": (F, (0.0, -2.62), "5V0_A"), "C5": (F, (0.0, -3.58), "5V0_A"),        # 100 nF and 10 nF at the supply pins, on the chip's own side
         "C3": (B, (-0.85, 0.0), "VOCM"), "R4": (B, (-0.85, 1.15), "VOCM")}
TRACKS = [
    ("AMPP", F, [(-1.4625, -0.25), (-2.34, -0.25), (-2.59, -0.50), (-2.59, -1.00)], 0.15),
    ("AMPP", F, [(-2.59, -1.00), (-2.40, -1.00), (-1.60, -1.80), (-1.60, -2.24)], 0.15),
    ("AMPN", F, [(-1.4625, 0.25), (-2.34, 0.25), (-2.59, 0.50), (-2.59, 1.00)], 0.15),
    ("AMPN", F, [(-2.59, 1.00), (-2.40, 1.00), (-1.60, 1.80), (-1.60, 2.24)], 0.15),
    ("FBP", F, [(1.4625, -0.75), (1.59, -1.00), (1.59, -3.22)], 0.15),
    ("FBN", F, [(1.4625, 0.75), (1.59, 1.00), (1.59, 3.22)], 0.15),
    ("INN", F, [(1.4625, -0.25), (2.34, -0.25), (2.59, -0.50), (2.59, -1.00), (2.61, -2.25), (2.61, -3.22)], 0.15),
    ("INP", F, [(1.4625, 0.25), (2.34, 0.25), (2.59, 0.50), (2.59, 1.00), (2.61, 2.25), (2.61, 3.22)], 0.15),
    ("5V0_A", F, [(-0.75, -1.4625), (0.90, -1.4625)], 0.25),
    ("5V0_A", F, [(-0.48, -1.4625), (-0.48, -3.58)], 0.25),
    ("5V0_A", I4, [(0.90, -1.40), (0.90, -1.20), (0.45, -0.85)], 0.30),
    ("5V0_A", I4, [(-2.70, 0.15), (-1.30, 0.15)], 0.50),
    ("GND", F, [(0.48, -2.62), (0.48, -3.58)], 0.25), ("GND", F, [(0.48, -2.95), (0.90, -2.95)], 0.25),
    ("VOCM", F, [(-1.4625, -0.75), (-1.35, -0.88)], 0.15),
    ("VOCM", B, [(-1.35, -0.88), (-1.33, 0.0), (-1.33, 1.15)], 0.15),
    ("PD", F, [(-1.4625, 0.75), (-1.20, 0.75), (-1.08, 0.90), (-1.08, 2.00), (-0.88, 2.20), (0.25, 2.20)], 0.10),
    ("PD", B, [(0.25, 2.20), (0.65, 1.99)], 0.15),
    ("3V3_CMP", B, [(0.65, 3.01), (0.95, 2.95)], 0.15), ("3V3_CMP", I4, [(0.95, 2.95), (1.50, 3.00)], 0.25)]
TRACKS += [("GND", F, [(x, 1.4625), (x, 0.60)], 0.25) for x in (-0.75, -0.25, 0.25, 0.75)]
VIAS = [("5V0_A", (0.90, -1.40)), ("GND", (0.90, -2.95)), ("VOCM", (-1.35, -0.88)), ("PD", (0.25, 2.20)),
        ("3V3_CMP", (0.95, 2.95)), ("GND", (0.65, 0.42))]
# one arm's own copper: Q's integrator parts (R635, R636) west of the taps; I's threshold line of In5 leads round the supply's via
ARM = {860: dict(tracks=[("TH_IW1", I5, [(-3.0, -0.35), (-1.45, -1.90), (1.55, -1.90), (3.30, -3.65)], 0.10)], take=[
           ("TH_IW1", I5, (-1.7, -1.65), (1.3, -1.65)), ("TH_IW1", I5, (-3.0, -0.35), (-1.7, -1.65)), ("TH_IW1", I5, (1.3, -1.65), (3.3, -3.65))]),
       870: dict(tracks=[("AMPP", F, [(-2.59, -1.00), (-2.75, -1.30), (-2.75, -2.24)], 0.15),
                         ("AMPN", F, [(-2.59, 1.00), (-2.75, 1.30), (-2.75, 2.24)], 0.15)], take=[
           ("INT_SUM", I2, (2.2, 2.15), (2.9, 2.15)), ("INT_SUM", I5, (1.1, 2.15), (2.2, 2.15)), ("TH_QW4", F, (4.8, -1.25), (0.7, -5.35))])}
SLOW = {860: [("VMID", 5.0)], 870: [("VMID", 4.2)]}                    # a slow net's copper this near the chip comes up; the router lays it again


def main():
    args = [a for a in sys.argv[1:] if a != "--inside"]
    path = args[0] if args else BI.PCB
    b = pcbnew.LoadBoard(path)
    mm, FM = pcbnew.ToMM, pcbnew.FromMM
    V = lambda x, y: pcbnew.VECTOR2I(FM(x), FM(y))                                        # noqa: E731
    if b.FindFootprintByReference("U860").GetPadCount() > 12:
        print("variant_3x3: the amplifiers are 3 x 3 mm already")
        return 0
    lib = os.path.join(os.environ.get("KICAD10_FOOTPRINT_DIR") or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(pcbnew.__file__))), "share", "kicad", "footprints"), LIB + ".pretty")
    if not os.path.isdir(lib):
        lib = os.path.expanduser("~/.local/kicad10/AppDir/usr/share/kicad/footprints/%s.pretty" % LIB)
    gone = laid = 0
    for base, ax in ((860, "I"), (870, "Q")):
        def nm(n):
            return "%s_%s" % (ax, n) if n in LOCAL + ("OUTP", "OUTN") else n

        def net(n):
            if b.FindNet(nm(n)) is None:
                b.Add(pcbnew.NETINFO_ITEM(b, nm(n)))
            return b.FindNet(nm(n))
        old = b.FindFootprintByReference("U%d" % base)
        cx, cy = mm(old.GetPosition().x), mm(old.GetPosition().y)
        at = lambda p: (mm(p.x) - cx, mm(p.y) - cy)                                       # noqa: E731
        # what is taken up: the arm's own nets altogether; supply and ground of the old cell inside its window
        for t in list(b.GetTracks()):
            n, via = t.GetNetname(), t.GetClass() == "PCB_VIA"
            p = [at(t.GetPosition())] if via else [at(t.GetStart()), at(t.GetEnd())]
            inside = all(abs(x) < 3.4 and abs(y) < 3.4 for x, y in p)
            lay = None if via else b.GetLayerName(t.GetLayer())
            drop = n in [nm(k) for k in LOCAL]
            if inside and n == "5V0_A" and (via or lay in (F, B) or (lay == I4 and t.GetWidth() < FM(0.2))):
                drop = True
            if inside and n == "GND" and not (via and math.hypot(p[0][0] - 0.265, p[0][1]) < 0.01) and (via or lay in (F, B)):
                drop = not (via and p[0][0] < -2)                     # the ground via west of the arm stays
                if lay == B and all(abs(y) < 0.01 and x < 0.3 for x, y in p):
                    drop = False                                      # the capacitor's ground under the chip, used by C863 now
            if inside and n == "3V3_CMP" and (via or lay in (F, B) or t.GetWidth() < FM(0.2)):
                drop = True
            if n in [k for k, d in SLOW[base] if all(abs(x) < d and abs(y) < d for x, y in p)] or (via and n == "INT_SUM" and math.hypot(p[0][0] - 2.2, p[0][1] - 2.15) < 0.01):
                drop = True
            for kn, kl, a, c in ARM[base]["take"]:
                if not via and n == kn and lay == kl and {tuple(round(v, 2) for v in q) for q in p} == {a, c}:
                    drop = True
            if drop:
                b.Delete(t)
                gone += 1
        # the chip
        new = pcbnew.FootprintLoad(lib, NAME)
        new.SetFPID(pcbnew.LIB_ID(LIB, NAME))
        new.SetReference("U%d" % base)
        new.SetValue(old.GetValue())
        new.SetPath(old.GetPath())
        b.Add(new)
        new.SetPosition(old.GetPosition())
        new.SetOrientationDegrees(180)
        for q in new.Pads():
            if q.GetNumber():
                q.SetNet(net(PINS[q.GetNumber()]))
        r0, r1 = old.Reference(), new.Reference()
        r1.SetTextSize(r0.GetTextSize()); r1.SetTextThickness(r0.GetTextThickness()); r1.SetLayer(r0.GetLayer()); r1.SetVisible(r0.IsVisible())
        b.Delete(old)
        for key, (side, (x, y), west) in PARTS.items():
            f = b.FindFootprintByReference("%s%d" % (key[0], base + int(key[1:])))
            if b.GetLayerName(f.GetLayer()) != side:
                f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            f.SetPosition(V(cx + x, cy + y))
            for rot in (0, 180):
                f.SetOrientationDegrees(rot)
                if key in ("R2", "C0", "R3", "C1") and rot == 0:                # the pad that was the output's is the feedback pin's now
                    for q in f.Pads():
                        if q.GetNetname() in (nm("AMPP"), nm("AMPN")):
                            q.SetNet(net(west))
                if any(q.GetNetname() == nm(west) and mm(q.GetPosition().x) - cx < x for q in f.Pads()):
                    break
            else:
                raise SystemExit("variant_3x3: %s has no pad on %s" % (f.GetReference(), nm(west)))
        for n, lay, pts, w in TRACKS + ARM[base]["tracks"]:
            for p, q in zip(pts, pts[1:]):
                t = pcbnew.PCB_TRACK(b)
                t.SetStart(V(cx + p[0], cy + p[1])); t.SetEnd(V(cx + q[0], cy + q[1]))
                t.SetWidth(FM(w)); t.SetLayer(b.GetLayerID(lay)); t.SetNet(net(n))
                b.Add(t)
                laid += 1
        for n, p in VIAS:
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(V(cx + p[0], cy + p[1])); v.SetWidth(FM(0.45)); v.SetDrill(FM(0.25)); v.SetNet(net(n))
            b.Add(v)
            laid += 1
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(path, b)
    print("variant_3x3: 2 chips changed, %d parts moved, %d tracks and vias taken up, %d laid" % (2 * len(PARTS), gone, laid))
    return 0


if __name__ == "__main__":
    sys.exit(main())
