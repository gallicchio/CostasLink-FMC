#!/usr/bin/env python3
"""The narrowest place on the way of every current of an ampere or so: from a heavy net's source to each load, the widest strip of copper that gets
through, held against the width gen/copper.py's HEAVY plans for the net and against that load's largest current.

    python3 tools/neck_check.py [board.kicad_pcb]            exits 1 where a way is too narrow
    python3 tools/neck_check.py --fix [board.kicad_pcb]      first lays HAND's copper, if it is not there yet, and widens a failing way's tracks as far
                                                             as the copper round them allows, WIDE at most

Why (2026-12-24, found by eye in the Gerbers): both converters' switch nodes, 0.75 and 1.05 A, went from the chip to the coil through 0.6 mm of 0.10 mm track.
HEAVY asks 0.8 mm for them, but the stage that joins near pads had laid them first, at its own width; tools/rail_drop.py judges only the nets the model calls
supplies, and of those only tracks over 0.5 mm long.

How: on each layer the net's copper (tracks, pads, filled zones) is joined and shrunk by half a width; what still hangs together, with the vias as joints between
layers, carries a strip of that width. Two rules. A way whose narrowest tracks are together longer than RUN_MM warms by at most RISE at the load's largest current
(IPC-2221's outer curve, on the thinner copper if any of them is inside the board). A shorter neck is cooled by what it joins, and one nick in the etching
opens it: it is at least NECK wide and PER_AMP for each ampere. A pin's thermal spokes count as whole copper: KiCad's rules ask for two or more of them, 0.5 mm wide.
The current of single vias is tools/rail_drop.py's.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
if __name__ == "__main__" and "--inside" not in sys.argv:
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT))

import re                                                               # noqa: E402
import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402

NECK, PER_AMP, RUN_MM, RISE, WIDE = 0.14, 0.19, 1.0, 20.0, 0.5      # PER_AMP: 0.25 mm for a converter's 1.3 A, about its pins' 0.30
# net: (its sources, {its loads: the most amperes each takes for longer than a moment}): the eFuses' limits at their highest, sim/budget_max.py for the converters.
# The beads and regulators behind the 5.5 and 3.8 V buses take under 0.45 A each.
WAYS = {"12V_JACK": ("J350", {"D350": 2.55}), "JACK_IN": ("D350", {"U350": 1.4, "U1301": 0.575, "U1351": 0.575}), "12P0V": ("J101", {"U200": 1.4}),
        "12V_BUS": ("U200 U350", {"U320": 0.65, "U330": 0.5, "FB21": 0.2, "U1400": 0.58}), "SW_5V5": ("U320", {"L320": 1.1}), "SW_3V8": ("U330", {"L330": 1.3}),
        "5V5_SW": ("L320", {"FB*": 0.45}), "3V8_SW": ("L330", {"FB*": 0.45}), "MTX_FEED": ("U1301", {"L1301": 0.575}), "MRX_FEED": ("U1351", {"L1351": 0.575}),
        "12V_PA": ("FB21", {"U210": 0.2}), "8V0_PA": ("U210", {"R770": 0.2}), "3V3_CMP": ("U300", {"U*": 0.1})}
# The DC jack's eFuse U350 (design review by eye, 2026-12-24): its input, 1.4 A, came up one 0.25 mm via and 0.45 mm of 0.15 mm track, and its output leaves by one via. The output's
# stays alone: 3V3_A on the back and 5V5_GB_TX on In4 leave no place for a second (13 K at 1.4 A, IPC-2221).
# In the generator's frame: (what, net, layer, points).
HAND = [("pour", "JACK_IN", "F.Cu", [(152.62, 35.05), (153.1, 35.05), (153.1, 35.36), (154.15, 35.36), (154.15, 37.9), (152.62, 37.9)]),
        ("via", "JACK_IN", None, [(153.85, 36.0)]), ("via", "JACK_IN", None, [(153.85, 36.6)])]
MM, mm = pcbnew.FromMM, pcbnew.ToMM


def heavy():
    """{net: planned mm} of gen/copper.py's HEAVY, read from its text: importing it would start the generator."""
    t = open(os.path.join(ROOT, "gen", "copper.py"), encoding="utf-8").read()
    t = t[t.index("HEAVY = {"):]
    return {n: float(w) for n, w in re.findall(r'"([^"]+)": ([\d.]+)', t[:t.index("}")])}


def copper(board, net):
    """{layer: the net's copper as one set of polygons}, [pads], [vias], [tracks]."""
    out = {}
    pads = [p for f in board.GetFootprints() for p in f.Pads() if p.GetNetname() == net]
    items = [t for t in board.GetTracks() if t.GetNetname() == net]
    vias, tracks = [t for t in items if t.GetClass() == "PCB_VIA"], [t for t in items if t.GetClass() != "PCB_VIA"]
    for layer in board.GetEnabledLayers().CuStack():
        s = pcbnew.SHAPE_POLY_SET()
        for o in tracks + pads + vias:
            if o.IsOnLayer(layer):
                o.TransformShapeToPolygon(s, layer, 0, MM(0.005), pcbnew.ERROR_INSIDE)
        for z in board.Zones():
            if z.GetNetname() == net and z.IsOnLayer(layer) and not z.GetIsRuleArea() and z.HasFilledPolysForLayer(layer):
                s.Append(z.GetFilledPolysList(layer))
                for p in pads:
                    if p.HasHole():
                        p.TransformShapeToPolygon(s, layer, z.GetThermalReliefGap() + MM(0.05), MM(0.005), pcbnew.ERROR_INSIDE)
        if s.OutlineCount():
            s.Simplify()
            out[layer] = s
    return out, pads, vias, tracks


def pieces(cu, pads, vias, w):
    """Which pads hang together through strips w wide: a list of sets of pad indices."""
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            a = parent[a]
        return a
    for layer, s in cu.items():
        t = pcbnew.SHAPE_POLY_SET(s)
        t.Inflate(-MM(w / 2 - 0.004), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.005))
        for i in range(t.OutlineCount()):
            one = pcbnew.SHAPE_POLY_SET(t.Outline(i))
            for h in range(t.HoleCount(i)):
                one.AddHole(t.Hole(i, h), 0)
            for kind, items in (("pad", pads), ("via", vias)):
                for k, o in enumerate(items):
                    if o.IsOnLayer(layer) and o.GetEffectiveShape(layer).Collide(one, 0):
                        parent[find((kind, k))] = find((layer, i))
    first = {}
    for k, p in enumerate(pads):                                        # pads of one pin number on one part are one pin
        q = (p.GetParentFootprint().GetReference(), p.GetNumber())
        if q in first:
            parent[find(("pad", k))] = find(("pad", first[q]))
        first.setdefault(q, k)
    out = {}
    for k in range(len(pads)):
        out.setdefault(find(("pad", k)), set()).add(k)
    return list(out.values())


def ref(p):
    return p.GetParentFootprint().GetReference()


def senses(p):
    return bool(re.match(r"(EN|OVLO|PG|SENSE|SNS|FB|ADJ|FLT|ILM|IN\+|IN-)", p.GetPinFunction() or ""))


def ways(board, net):
    """[(load pad's name, amperes, widest strip in mm)]"""
    cu, pads, vias, tracks = copper(board, net)
    src, loads = WAYS[net]
    source = {k for k, p in enumerate(pads) if ref(p) in src.split() and not senses(p)}
    want = {}
    for k, p in enumerate(pads):
        for name, amps in loads.items():
            if k not in source and not senses(p) and (ref(p) == name or (name.endswith("*") and re.match(re.escape(name[:-1]) + r"\d", ref(p)))):
                want[k] = amps
    best = dict.fromkeys(want, 0.0)
    w = 0.05
    while w <= 1.501:
        joined = [g for g in pieces(cu, pads, vias, w) if g & source]
        hit = [k for k in want if any(k in g for g in joined)]
        if not hit:
            break
        for k in hit:
            best[k] = w
        w = round(w + 0.05, 3)
    return [("%s.%s" % (ref(pads[k]), pads[k].GetNumber()), want[k], best[k], slim(cu, tracks, best[k], [pads[k]] + [pads[j] for j in source])) for k in want], bool(source)


def slim(cu, tracks, w, ends):
    """The tracks on the way that hold it to w: as wide as that (narrower ones are branches), in the box round the load and its sources, not in wider copper of
    their own net."""
    box = ends[0].GetBoundingBox()
    for p in ends[1:]:
        box.Merge(p.GetBoundingBox())
    box.Inflate(MM(3))
    wide = {}
    for layer, s in cu.items():
        t = pcbnew.SHAPE_POLY_SET(s)
        for d in (-1, 1):
            t.Inflate(d * MM(w / 2 + 0.022), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.005))
        wide[layer] = t
    out = []
    for t in tracks:
        a, c = t.GetStart(), t.GetEnd()
        mid = pcbnew.VECTOR2I((a.x + c.x) // 2, (a.y + c.y) // 2)
        if abs(mm(t.GetWidth()) - w) <= 0.04 and box.Contains(mid) and not wide[t.GetLayer()].Contains(mid):
            out.append(t)
    return out


def judge(board, net, w, amps, thin):
    """(ok, words)"""
    if len(WAYS[net][1]) == 1 and "*" not in "".join(WAYS[net][1]):      # one load: every track is on the way, so the long runs wider than the neck count too
        mine = sorted((t for t in board.GetTracks() if t.GetNetname() == net and t.GetClass() == "PCB_TRACK" and mm(t.GetWidth()) >= w - 0.04), key=lambda t: t.GetWidth())
        k = next((k for k in range(1, len(mine) + 1) if sum(mm(t.GetLength()) for t in mine[:k]) > RUN_MM), None)
        if k and mm(mine[k - 1].GetWidth()) > w + 0.02 and sum(mm(t.GetLength()) for t in thin) <= RUN_MM:
            wide = mm(mine[k - 1].GetWidth())
            ok, words = warm(board, wide, amps, [t for t in mine if mm(t.GetWidth()) <= wide + 0.001])
            return ok and w >= max(NECK, PER_AMP * amps) - 1e-6, words + " at %.2f mm" % wide
    return warm(board, w, amps, thin)


def warm(board, w, amps, thin):
    run = sum(mm(t.GetLength()) for t in thin)
    if run <= RUN_MM:
        need = max(NECK, PER_AMP * amps)
        return w >= need - 1e-6, "a neck" + ("" if w >= need - 1e-6 else ", %.2f needed" % need)
    inside = any(not board.GetLayerName(t.GetLayer()).startswith(("F.", "B.")) for t in thin)
    mil2 = max(w, 0.02) * (0.0175 if inside else 0.035) / 0.0254 ** 2
    dt = (amps / (0.048 * mil2 ** 0.725)) ** (1 / 0.44)
    return dt <= RISE, "%.0f mm of it%s, %s K warmer" % (run, " inside" if inside else "", "under 1" if dt < 1 else "%.0f" % dt)


def fix(board, thin):
    """Each of these tracks as wide as KiCad's own shapes leave room for, WIDE at most."""
    import widen_heavy as WH
    n = 0
    others = list(board.GetTracks()) + [p for f in board.GetFootprints() for p in f.Pads()]
    for t in thin:
        layer, w0, w = t.GetLayer(), mm(t.GetWidth()), WIDE
        box = t.GetBoundingBox()
        box.Inflate(MM(1.5))
        near = [o for o in others if o.GetNetCode() != t.GetNetCode() and o.IsOnLayer(layer) and o.GetBoundingBox().Intersects(box)]
        while w > w0 + 1e-6:
            t.SetWidth(MM(w))
            if not any(WH.hits(o, layer, t.GetEffectiveShape(layer)) for o in near):
                n += 1
                break
            w = round(w - 0.05, 3)
        else:
            t.SetWidth(MM(w0))
    return n


def hand(board):
    """HAND's copper, laid once. The board stands in the generator's frame in tools/final_checks.py and on its page in hardware/."""
    box = board.GetBoardEdgesBoundingBox()
    dx, dy = round(mm(box.GetLeft())), round(mm(box.GetTop()))
    at = lambda p: pcbnew.VECTOR2I(MM(p[0] + dx), MM(p[1] + dy))
    n = 0
    for what, net, layer, pts in HAND:
        code = board.FindNet(net)
        if what == "pour":
            if any(z.GetZoneName() == "hand pour %s top" % net for z in board.Zones()):
                continue
            z = pcbnew.ZONE(board)
            z.SetLayer(board.GetLayerID(layer))
            z.SetNet(code)
            z.SetZoneName("hand pour %s top" % net)
            z.SetAssignedPriority(3)
            z.SetLocalClearance(MM(0.15))
            z.SetMinThickness(MM(0.2))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            z.Outline().NewOutline()
            for p in pts:
                z.Outline().Append(at(p))
            board.Add(z)
        else:
            if any(t.GetClass() == "PCB_VIA" and t.GetNetname() == net and t.GetPosition() == at(pts[0]) for t in board.GetTracks()):
                continue
            t = pcbnew.PCB_VIA(board)
            t.SetPosition(at(pts[0]))
            t.SetDrill(MM(0.25))
            t.SetWidth(MM(0.45))
            t.SetNet(code)
            board.Add(t)
        n += 1
    if n:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    return n


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else BI.PCB
    board = pcbnew.LoadBoard(path)
    bad = done = under = n = 0
    laid = hand(board) if "--fix" in sys.argv else 0
    plans = heavy()
    for net in sorted(set(plans) - set(WAYS)):
        print("  %-9s is in HEAVY and has no way here   FAIL" % net)
        bad += 1
    for net, plan in plans.items():
        if net not in WAYS:
            continue
        for _ in range(4):
            found, source = ways(board, net)
            rows = [(nm, a, w) + judge(board, net, w, a, thin) for nm, a, w, thin in found]
            more = 0
            if "--fix" in sys.argv:
                more = sum(fix(board, q[3]) for q, z in zip(found, rows) if not z[3])
                done += more
            if not more:
                break
        if not source or not rows:
            print("  %-9s no source or no load found   FAIL" % net)
            bad += 1
        # the pads of one pin may each hang on their own: the widest counts
        for nm in sorted({q[0] for q in rows}):
            q = max((q for q in rows if q[0] == nm), key=lambda q: (q[3], q[2]))
            n += 1
            bad += not q[3]
            under += q[2] < plan - 0.03
            if not q[3] or q[2] < plan - 0.03:
                print("  %-9s to %-8s %.2f mm of %.1f planned, %.2f A: %s%s" % (net, nm, q[2], plan, q[1], q[4], "" if q[3] else "   FAIL"))
    if done or laid:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(path, board)
    print("neck_check: %d ways on %d heavy nets, %d narrower than planned, %d too narrow%s: %s" % (
        n, len(plans), under, bad, "; %d tracks widened, %d pieces laid" % (done, laid) if done or laid else "", "FAIL" if bad else "ok"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
