"""After Kimi K3.1 Pro's G3-1/G3-2 (written after reading that report, 2026-12-16 17:40): the PA's paddle has 2 vias
because a 0.5 mm 8V0_PA track on In4 runs through it. This moves that track east of the paddle (0.2 mm, between the
paddle's new vias and the output's via fence) on a COPY of the board; then run, on the copy:

    python3 tools/paddle_vias.py COPY        (adds 5 ground vias: 7 in the paddle)
    python3 tools/drc.py COPY                (2026-12-16: no errors, no warnings, unconnected 0)
    sim/thermal.py with W = 168 and --pcb COPY   (PA lead 82.4 C at 2 m/s, 78.0 C at 3 m/s; 99.8 C in still air)

    kicad's python3.11 pa_paddle_fix.py BOARD COPY [x_east=176.25] [width=0.20]
"""
import sys
import pcbnew

src, dst = sys.argv[1], sys.argv[2]
xe = float(sys.argv[3]) if len(sys.argv) > 3 else 176.25
width = float(sys.argv[4]) if len(sys.argv) > 4 else 0.20
b = pcbnew.LoadBoard(src)
mm = pcbnew.ToMM
P = lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
L4 = b.GetLayerID("In4.Cu")
old = [((178.20, 27.60), (175.60, 30.20)), ((175.60, 30.20), (175.60, 31.90)), ((175.60, 31.90), (175.10, 32.40)),
       ((175.10, 32.40), (174.40, 32.40))]
gone = 0
for t in list(b.GetTracks()):
    if t.Type() == pcbnew.PCB_TRACE_T and t.GetLayer() == L4 and t.GetNetname() == "8V0_PA":
        s = (round(mm(t.GetStart().x), 2), round(mm(t.GetStart().y), 2))
        e = (round(mm(t.GetEnd().x), 2), round(mm(t.GetEnd().y), 2))
        if (s, e) in old or (e, s) in old:
            b.Remove(t)
            gone += 1
assert gone == 4, gone
net = b.FindNet("8V0_PA")
path = [(178.20, 27.60), (xe, 27.60 + (178.20 - xe)), (xe, 32.40), (174.40, 32.40)]
for a, c in zip(path, path[1:]):
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(P(*a)); t.SetEnd(P(*c)); t.SetWidth(pcbnew.FromMM(width)); t.SetLayer(L4); t.SetNet(net)
    b.Add(t)
b.Save(dst)
print("moved: %d segments replaced by %s at %.2f mm" % (gone, path, width))
