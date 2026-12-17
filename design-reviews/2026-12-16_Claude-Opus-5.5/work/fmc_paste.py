import pcbnew, sys
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
fp = b.FindFootprintByReference("J101")
print("footprint paste margin", mm(fp.GetLocalSolderPasteMargin() or 0) if fp.GetLocalSolderPasteMargin() is not None else None)
seen = set()
for p in fp.Pads():
    if p.GetNumber() in ("C01", "H40", "D20"):
        lay = pcbnew.B_Paste
        sh = p.GetEffectivePolygon(lay, pcbnew.ERROR_INSIDE) if hasattr(p, "GetEffectivePolygon") else None
        print(p.GetNumber(), "pad %.3f" % mm(p.GetSizeX()), "local paste margin", p.GetLocalSolderPasteMargin(), "on B.Paste:", p.IsOnLayer(pcbnew.B_Paste))
