#!/usr/bin/env python3
"""The narrowest place on the way of every current of an ampere or so: from a heavy net's source to each load, the widest strip of copper that gets
through, held against the width gen/copper.py's HEAVY plans for the net and against that load's largest current.

    python3 tools/neck_check.py [board.kicad_pcb]            exits 1 where a way is too narrow
    python3 tools/neck_check.py --list [board.kicad_pcb]     prints every way on the nets that HEAVY does not plan
    python3 tools/neck_check.py --fix [board.kicad_pcb]      first lays HAND's copper, if it is not there yet, and widens a failing way's tracks as far
                                                             as the copper round them allows, WIDE at most

Why (2026-12-24, found by eye in the Gerbers): both converters' switch nodes, 0.75 and 1.05 A, went from the chip to the coil through 0.6 mm of 0.10 mm track.
HEAVY asks 0.8 mm for them, but the stage that joins near pads had laid them first, at its own width; tools/rail_drop.py judges only the nets the model calls
supplies, and of those only tracks over 0.5 mm long.

How: on each layer the net's copper (tracks, pads, filled zones) is joined and shrunk by half a width; what still hangs together, with the vias as joints between
layers, carries a strip of that width. Two rules. A way whose narrowest tracks are together longer than RUN_MM warms by at most RISE (COOL on the nets that HEAVY does not plan) at the load's largest current
(IPC-2221's outer curve, on the thinner copper if any of them is inside the board). A shorter neck is cooled by what it joins, and one nick in the etching
opens it: it is at least NECK wide (from 0.1 A up) and PER_AMP for each ampere. A pin's thermal spokes count as whole copper: KiCad's rules ask for two or more of them, 0.5 mm wide.
The current of single vias is tools/rail_drop.py's.

**No net is left out by a list kept by hand** (2026-12-24, after another board's supply net of 3 A stood at 0.13 mm because its list did not have it). Every net that touches an
inductor, a ferrite, a fuse, a power switch, a regulator, an eFuse, a supply jack, or that the circuit model calls a supply is in one of three places: its current is known (WAYS; MORE; or the
circuit model's typical currents times MARGIN, from tools/rail_drop.py --loads) and it passes; or it is in NO_POWER with the reason; or this check fails and names it.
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
    em = os.path.expanduser("~/.local/micromamba/envs/em/bin/python")    # numpy, for the tool that asks the circuit model
    if subprocess.call([em, os.path.join(HERE, "rail_drop.py"), "--loads"], cwd=ROOT, stdout=subprocess.DEVNULL):
        sys.exit("neck_check: the circuit model's currents could not be had   FAIL")
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT))

import json                                                             # noqa: E402
import re                                                               # noqa: E402
import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402
import stack as ST                                                      # noqa: E402

NECK, PER_AMP, RUN_MM, RISE, COOL, WIDE = 0.14, 0.19, 1.0, 20.0, 10.0, 0.5      # PER_AMP: 0.25 mm for a converter's 1.3 A, about its pins' 0.30
# net: (its sources, {its loads: the most amperes each takes for longer than a moment}): the eFuses' limits at their highest, sim/budget_max.py for the converters.
# The beads and regulators behind the 5.5 and 3.8 V buses take under 0.45 A each, the station clock's (FB1500) 0.5. Rev C's 3.8 V: 1.79 A typical, 2.25 with every
# part at its maximum (sim/budget_max.py); rev B's 1.3 stood here until the review of 2026-12-26, and the switch node was 0.35 mm wide. The jack's way to the board carries
# 1.9 A: 1.61 with every part at its maximum (sim/budget_max.py) and 0.3 for six outputs held high into 50 ohm; its eFuse U350 stops at 2.5 only (1.4, the FMC's way, stood here until 2026-12-31).
WAYS = {"12V_JACK": ("J350", {"D350": 2.55}), "JACK_IN": ("D350", {"U350": 1.9, "U1301": 0.59, "U1351": 0.59}), "12P0V": ("J101", {"U200": 1.4}),
        "12V_BUS": ("U200 U350", {"U320": 0.65, "U330": 0.85, "FB21": 0.2, "U1400": 0.59}), "SW_5V5": ("U320", {"L320": 1.1}), "SW_3V8": ("U330", {"L330": 2.25}),
        "5V5_SW": ("L320", {"FB*": 0.45}), "3V8_SW": ("L330", {"FB*": 0.45, "FB1500": 0.5}), "MTX_FEED": ("U1301", {"L1301": 0.59}), "MRX_FEED": ("U1351", {"L1351": 0.59}),
        "12V_PA": ("FB21", {"U210": 0.2}), "8V0_PA": ("U210", {"R770": 0.2}), "3V3_CMP": ("U300", {"U*": 0.1})}
MARGIN = 1.75                                                           # largest over typical: sim/budget_max.py has 1.1 to 1.72 for the supplies
# what the circuit model has no current for. A mast feed goes through its bias tee to the jack: the eFuse's limit. The six trigger drivers hold 5 V on 50 ohm loads. An input with its 50 ohm
# on and 6.3 V held on it, the most its resistors bear: 0.13 A. The charge pump makes -2.5 V for the comparators' emitters: what it takes it gives.
MORE = {"MTX_RF": ("L1301", {"L1300": 0.59}), "TX_ANT": ("L1300", {"J1300": 0.59}), "MRX_RF": ("L1351", {"L1350": 0.59}), "RX_ANT": ("L1350", {"J1350": 0.59}),
        "FAN_12V": ("U1400", {"J1400": 0.59}), "5V5_IN_OUT": ("FB1160", {"U1160": 0.66}), "5V0_OUT": ("U1160", {"U11*": 0.11}),
        "N2V5": ("U340", {"U*": 0.025, "D*": 0.0}), "CP_NEG": ("U340", {"C342": 0.17}), "CP_C1P": ("U340", {"C341": 0.17}), "CP_C1N": ("U340", {"C341": 0.17}),
        "RFA_P_RX": ("L501", {"U500": 0.03}), "RFA_N_RX": ("L502", {"U500": 0.03}), "RFA_P_TX": ("L521", {"U520": 0.03}), "RFA_N_TX": ("L522", {"U520": 0.03}),
        "REFIN_X": ("R651", {"Q650": 0.13}), "LINK_IN01_S": ("Q1001", {"Q1002": 0.13}), "LINK_IN23_S": ("Q1021", {"Q1022": 0.13}), "LINK_IN45_S": ("Q1041", {"Q1042": 0.13})}
MORE.update({"IN%d_X" % k: ("R10%d1" % k, {"Q*": 0.13}) for k in range(7)})
FEEDS = {"12P0V": "J101", "VADJ": "J101", "3P3VAUX": "J101", "12V_BUS": "U200 U350"}      # where the model names no one part
NO_POWER = [(r"(EN|UV|OV|FB|PG|NR|SS|RT|DVDT|ILM|ITIMER|FLT)_.*|PA_NR|PA_EN|ST_EN|TONE_EN|CMP_EN|FAN_EN|RAILS_PG|JACK_GOOD|MAST_[RT]X_EN|LINK_IN\d\d|TERM_\w+", "a control, setting or sense pin: under 1 mA"),
            (r"BST_\w+", "a converter's bootstrap: the charge of one gate each cycle, some mA in the mean"),
            (r"RX_IN|RX_G_IN|TX_D_IN", "a coil from an RF line to ground, no direct current"),
            (r"FAN_TACH", "the fan's tachometer: a pull-up of 10 k"), (r"3P3V", "the carrier's 3.3 V: four connector pins and nothing else")]
# The DC jack's eFuse U350 (design review by eye, 2026-12-24): its input came up one 0.25 mm via and 0.45 mm of 0.15 mm track, and its output leaves by one via. The output's
# stays alone: 3V3_A on the back and 5V5_GB_TX on In4 leave no place for a second. Since 2026-12-31 it has a hole of 0.4 mm (tools/revc_astra_round.py).
# In the generator's frame: (what, net, layer, points).
HAND = [("pour", "JACK_IN", "F.Cu", [(152.62, 35.05), (153.1, 35.05), (153.1, 35.36), (154.15, 35.36), (154.15, 37.9), (152.62, 37.9)]),
        ("via", "JACK_IN", None, [(153.85, 36.0)]), ("via", "JACK_IN", None, [(153.85, 36.6)]),
        # the transmit feed between its two coils, 0.10 mm for the eFuse's 0.575 A, and the charge pump's flying capacitor past a ground via
        ("track 0.3", "MTX_RF", "F.Cu", [(160.55, 3.25), (160.85, 3.5), (162.5, 3.5), (162.6, 3.0)]), ("track 0.3", "MTX_RF", "F.Cu", [(162.335, 3.5), (162.335, 4.0)]),
        ("track 0.2", "CP_C1P", "F.Cu", [(31.4, 17.47), (32.35, 17.47)])]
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
    drawn = [d for d in board.GetDrawings() if d.GetClass() == "PCB_SHAPE" and d.IsOnCopperLayer() and d.GetNetname() == net]      # the antenna jacks' tapers
    for layer in board.GetEnabledLayers().CuStack():
        s = pcbnew.SHAPE_POLY_SET()
        for o in tracks + pads + vias + drawn:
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


def touches(p, supplies):
    """Is this the pad of something that carries power, or on a net the circuit model calls a supply?"""
    return p.GetNetname() in supplies or bool(re.match(r"(L|FB|F|Q)\d|J350$|J1400$|D350$|D351$", ref(p))) or p.GetParentFootprint().GetValue().startswith(("TPS", "LM27761"))


def everything(board):
    """({net: (its sources, {load: amperes})} for every net of power that WAYS does not have, [nets that nobody accounts for], how many NO_POWER excuses)."""
    supplies = set(json.load(open(os.path.join(ROOT, "build", "board_input.json")))["supplies"])
    model = json.load(open(os.path.join(ROOT, "build", "net_loads.json")))
    nets = {p.GetNetname() for f in board.GetFootprints() for p in f.Pads() if p.GetNetname() and not p.GetNetname().startswith("unconnected") and touches(p, supplies)} - {"GND"}
    out, lost, excused = {}, [], 0
    for n in sorted(nets - set(WAYS)):
        if n in MORE:
            out[n] = MORE[n]
        elif n in model and (FEEDS.get(n) or model[n][0]):
            out[n] = (FEEDS.get(n) or model[n][0], {r: MARGIN * ma / 1000 for r, ma in model[n][1].items()})
        elif any(re.fullmatch(t, n) for t, _ in NO_POWER):
            excused += 1
        else:
            lost.append(n)
    return out, lost, excused


def ways(board, net, plan):
    """[(load pad's name, amperes, widest strip in mm)]"""
    cu, pads, vias, tracks = copper(board, net)
    src, loads = plan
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


def judge(board, net, loads, w, amps, thin):
    """(ok, words)"""
    if len(loads) == 1 and "*" not in "".join(loads):      # one load: every track is on the way, so the long runs wider than the neck count too
        mine = sorted((t for t in board.GetTracks() if t.GetNetname() == net and t.GetClass() == "PCB_TRACK" and mm(t.GetWidth()) >= w - 0.04), key=lambda t: t.GetWidth())
        k = next((k for k in range(1, len(mine) + 1) if sum(mm(t.GetLength()) for t in mine[:k]) > RUN_MM), None)
        if k and mm(mine[k - 1].GetWidth()) > w + 0.02 and sum(mm(t.GetLength()) for t in thin) <= RUN_MM:
            wide = mm(mine[k - 1].GetWidth())
            ok, words = warm(board, wide, amps, [t for t in mine if mm(t.GetWidth()) <= wide + 0.001])
            return ok and w >= max(NECK if amps >= 0.1 else 0.095, PER_AMP * amps) - 1e-6, words + " at %.2f mm" % wide
    return warm(board, w, amps, thin)


def warm(board, w, amps, thin):
    run = sum(mm(t.GetLength()) for t in thin)
    if run <= RUN_MM:
        need = max(NECK if amps >= 0.1 else 0.095, PER_AMP * amps)
        return w >= need - 1e-6, "a neck" + ("" if w >= need - 1e-6 else ", %.2f needed" % need)
    inside = any(not board.GetLayerName(t.GetLayer()).startswith(("F.", "B.")) for t in thin)
    mil2 = max(w, 0.02) * (ST._IN if inside else ST._OUT) / 0.0254 ** 2
    dt = (amps / (0.048 * mil2 ** 0.725)) ** (1 / 0.44)
    return dt <= (RISE if thin[0].GetNetname() in WAYS else COOL), "%.0f mm of it%s, %s K warmer" % (run, " inside" if inside else "", "under 1" if dt < 1 else "%.0f" % dt)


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
        elif what.startswith("track"):
            if any(t.GetNetname() == net and t.GetStart() == at(pts[0]) and t.GetEnd() == at(pts[1]) for t in board.GetTracks()):
                continue
            for p, q in zip(pts, pts[1:]):
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(at(p)); t.SetEnd(at(q)); t.SetWidth(MM(float(what.split()[1]))); t.SetLayer(board.GetLayerID(layer)); t.SetNet(code)
                board.Add(t)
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
    if any(a.startswith("-") and a not in ("--fix", "--list", "--inside") for a in sys.argv[1:]):
        sys.exit("usage: neck_check.py [board.kicad_pcb] [--fix] [--list: every way, the most loaded first]")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else BI.PCB
    board = pcbnew.LoadBoard(path)
    bad = done = under = n = 0
    laid = hand(board) if "--fix" in sys.argv else 0
    plans = heavy()
    for net in sorted(set(plans) - set(WAYS)):
        print("  %-9s is in HEAVY and has no way here   FAIL" % net)
        bad += 1
    rest, lost, excused = everything(board)
    for net in lost:
        print("  %-9s touches a part that carries power, and neither its current nor a reason is known here   FAIL" % net)
        bad += 1
    small, seen = 0, []
    for net, (plan, way) in list({n: (plans[n], WAYS[n]) for n in plans if n in WAYS}.items()) + [(n, (0.0, w)) for n, w in rest.items()]:
        for _ in range(4):
            found, source = ways(board, net, way)
            rows = [(nm, a, w) + judge(board, net, way[1], w, a, thin) for nm, a, w, thin in found]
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
            n, small = n + bool(plan), small + (not plan)
            bad += not q[3]
            under += bool(plan) and q[2] < plan - 0.03
            if not plan:
                seen.append((q[1] / max(q[2], 0.01), "%s to %s %.2f A on %.2f mm, %s" % (net, nm, q[1], q[2], q[4])))
            if not q[3] or q[2] < plan - 0.03:
                print("  %-9s to %-8s %.2f mm of %s, %.2f A: %s%s" % (net, nm, q[2], "%.1f planned" % plan if plan else "copper", q[1], q[4], "" if q[3] else "   FAIL"))
    if "--list" in sys.argv:
        print("".join("    %s\n" % t for _, t in sorted(seen, reverse=True)), end="")
    print("  the other %d nets of power: %d ways; the most loaded: %s. %d nets of control pins and the like are excused by NO_POWER" % (
        len(rest), small, "; ".join(t for _, t in sorted(seen, reverse=True)[:6]), excused))
    if done or laid:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(path, board)
    print("neck_check: %d ways on %d heavy nets (%d narrower than planned) and %d on %d others, %d too narrow or unknown%s: %s" % (
        n, len(plans), under, small, len(rest), bad, "; %d tracks widened, %d pieces laid" % (done, laid) if done or laid else "", "FAIL" if bad else "ok"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
