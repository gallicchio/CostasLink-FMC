import pcbnew, sys
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
fp = b.FindFootprintByReference("J101")
print("J101", fp.GetFPIDAsString(), "side", "B" if fp.IsFlipped() else "F", "rot", fp.GetOrientationDegrees(), "at", [round(mm(v), 3) for v in (fp.GetPosition().x, fp.GetPosition().y)])
want = {"C1", "C40", "D1", "D40", "G1", "G40", "H1", "H40"}
for p in fp.Pads():
    if p.GetNumber() in want or p.GetNumber() == "":
        print("  pad %-4s %-8s at (%.3f, %.3f) size %.2f" % (p.GetNumber(), p.GetNetname()[:8], mm(p.GetPosition().x), mm(p.GetPosition().y), mm(p.GetSizeX())))
bb = b.GetBoardEdgesBoundingBox(); print("edges", [round(mm(v), 3) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())])
for f in b.GetFootprints():
    if f.GetReference().startswith("H"):
        print("  hole", f.GetReference(), [round(mm(v), 3) for v in (f.GetPosition().x, f.GetPosition().y)], [round(mm(p.GetDrillSizeX()), 2) for p in f.Pads()][:1], [p.GetNetname() for p in f.Pads()][:1])
