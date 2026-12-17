"""Read the actual KiCad pad transform, independent of the generator and Gerber exports."""
import json
import pcbnew as pcb


b = pcb.LoadBoard("hardware/CostasLink-FMC.kicad_pcb")
box = b.GetBoardEdgesBoundingBox()
origin = b.GetDesignSettings().GetAuxOrigin()
mm = pcb.ToMM


def xy(pos):
    return [round(mm(pos.x - origin.x), 5), round(mm(pos.y - origin.y) + 68.5, 5)]


fps = {}
for f in b.GetFootprints():
    ref = f.GetReference()
    assert ref not in fps, ref
    ps = []
    for p in f.Pads():
        d = p.GetDrillSize()
        s = p.GetSize()
        ps.append([p.GetNumber(), p.GetNetname(), *xy(p.GetPosition()),
                   mm(s.x), mm(s.y), p.GetOrientationDegrees(), mm(d.x), mm(d.y),
                   [b.GetLayerName(i) for i in (pcb.F_Cu, pcb.B_Cu, pcb.F_Paste, pcb.B_Paste,
                                                 pcb.F_Mask, pcb.B_Mask) if p.IsOnLayer(i)]])
    fps[ref] = [f.GetValue(), b.GetLayerName(f.GetLayer()), f.GetOrientationDegrees(),
                *xy(f.GetPosition()), ps]
print("Outline box incl. line width (mm)", mm(box.GetWidth()), mm(box.GetHeight()))
print("Footprints", len(fps), "pads incl. NPTH/paste", sum(len(v[-1]) for v in fps.values()))
with open("../work/placed.json", "w") as out:
    json.dump(fps, out, separators=(",", ":"), sort_keys=True)
