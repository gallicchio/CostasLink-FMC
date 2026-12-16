# Vendored from ~/pcbs/DroneChirp-ECP5/gen/tidy.py on 2026-11-25 (itself from GPiBridge, ECP5-2ADC-2DAC and OWLternating
# Current); unchanged but for this header and _via_joint (2026-12-15: a via KiCad called dangling, because it
# touched copper on one layer only, was the one joint between two items of its net there, and removing it split the
# net: five comparators' REF nets on build/d2r2). Its layer map (F, In2, B, In3 routed; In1 and In4 ground) is this
# board's.
"""The last copper pass (Response 14): KiCad's own connectivity, not the router's grid, decides what
touches.  Every track end KiCad calls dangling is either a near miss (copper of the same net within
REACH on the same layer: joined by a short segment to it) or a dead stub (removed when short); a via
KiCad calls dangling is removed.  Builds 9-14 left five to seven of these: the router's cells said
two pieces met where their copper stopped 0.05-0.2 mm apart, or a stub ended just outside a pad's
corner.  Run it after the zones are filled (a stub that ends in a pour is not dangling) and fill
them again after it.
"""
import math
import pcbnew

_KEEP = []          # every item taken off the board, kept referenced: once a removed item's Python proxy is collected,
                    # KiCad 10's SWIG wrappers break (the next GetTracks() fails, "'SwigPyObject' object is not iterable")


def _remove(board, item):
    _KEEP.append(item)
    board.Remove(item)


REACH = 0.45        # mm: how far a dangling end may be joined
STUB = 3.0          # mm: a dangling track shorter than this with nothing in reach is removed


def _id(item):
    # KiCad's own identity: GetTracks() hands back fresh Python wrappers each time, so `is` never matches
    return item.m_Uuid.AsString()


def _mm(p):
    return (pcbnew.ToMM(p.x), pcbnew.ToMM(p.y))


def _seg_near(p, a, b):
    """distance from p to segment ab and the nearest point on it (mm)"""
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    q = (ax + t * dx, ay + t * dy)
    return math.hypot(p[0] - q[0], p[1] - q[1]), q


def _touches(board, item, p, layer, net, pads, zones, reach=0.001):
    """does same-net copper other than `item` touch the point p (mm) on `layer`? With `reach`, within that distance
    of it: a stub's own half width, so that a pad its edge overlaps counts (build/routeB8, 2026-12-02: a track from the
    transmit synthesizer's pin 16 ran past its pull-up inductor's pad, 0.04 mm of the track's edge over the pad's,
    and the router counted that its join; the trim walked the track's centre line, which never meets the pad, cut it
    back past the pad, and the pad was left with no copper to its rail)"""
    vp = pcbnew.VECTOR2I(pcbnew.FromMM(p[0]), pcbnew.FromMM(p[1]))
    for pad in pads.get(net, []):
        if pad.IsOnLayer(layer) and pad.HitTest(vp, pcbnew.FromMM(reach)):
            return True
    for t in board.GetTracks():
        if t.GetNetCode() != net or _id(t) == _id(item):
            continue
        if t.GetClass() == "PCB_VIA":
            if t.IsOnLayer(layer) and math.hypot(*(a - b for a, b in zip(_mm(t.GetPosition()), p))) <= pcbnew.ToMM(t.GetWidth(layer)) / 2.0 + reach:
                return True
        elif t.GetLayer() == layer:
            d, _ = _seg_near(p, _mm(t.GetStart()), _mm(t.GetEnd()))
            if d <= pcbnew.ToMM(t.GetWidth()) / 2.0 + reach:
                return True
    for z in zones.get(net, []):
        if z.IsOnLayer(layer) and z.HitTestFilledArea(layer, vp):
            return True
    return False


def _nearest(board, item, p, layer, net, pads):
    """the nearest same-net copper point within REACH on `layer` (mm), or None"""
    best = None
    vp = pcbnew.VECTOR2I(pcbnew.FromMM(p[0]), pcbnew.FromMM(p[1]))
    for pad in pads.get(net, []):
        if not pad.IsOnLayer(layer):
            continue
        c = _mm(pad.GetPosition())
        d = math.hypot(p[0] - c[0], p[1] - c[1])
        bb = pad.GetBoundingBox()
        half = max(pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight())) / 2.0
        if d - half <= REACH and (best is None or d - half < best[0]):
            best = (d - half, c)                               # join to the pad's centre
    for t in board.GetTracks():
        if t.GetNetCode() != net or _id(t) == _id(item):
            continue
        if t.GetClass() == "PCB_VIA":
            if t.IsOnLayer(layer):
                c = _mm(t.GetPosition())
                d = math.hypot(p[0] - c[0], p[1] - c[1])
                if d <= REACH and (best is None or d < best[0]):
                    best = (d, c)
        elif t.GetLayer() == layer:
            d, q = _seg_near(p, _mm(t.GetStart()), _mm(t.GetEnd()))
            if d <= REACH and (best is None or d < best[0]):
                best = (d, q)
    return None if best is None else best[1]


def _via_joint(board, v, pads):
    """the items of a via's net that its copper touches: [(layer, item, point)], point the nearest place on the item
    to the via's centre (a pad's centre). KiCad calls a via dangling when it reaches copper on one layer only, but it
    may still be the one joint between two items there (a pin's fan-out via that a passive's pad overlaps)."""
    net = v.GetNetCode()
    c = _mm(v.GetPosition())
    out = []
    for pad in pads.get(net, []):
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            if pad.IsOnLayer(layer) and v.IsOnLayer(layer) and \
                    pad.HitTest(v.GetPosition(), pcbnew.FromMM(pcbnew.ToMM(v.GetWidth(layer)) / 2.0)):
                out.append((layer, pad, _mm(pad.GetPosition())))
    for t in board.GetTracks():
        if t.GetNetCode() != net or t.GetClass() == "PCB_VIA" or not v.IsOnLayer(t.GetLayer()):
            continue
        d, q = _seg_near(c, _mm(t.GetStart()), _mm(t.GetEnd()))
        if d <= pcbnew.ToMM(t.GetWidth()) / 2.0 + pcbnew.ToMM(v.GetWidth(t.GetLayer())) / 2.0:
            out.append((t.GetLayer(), t, q))
    return out


def _r(p):
    return (round(p[0], 4), round(p[1], 4))


def _seg_key(t):
    return (t.GetNetCode(), t.GetLayer(), tuple(sorted([_r(_mm(t.GetStart())), _r(_mm(t.GetEnd()))])))


def dedupe(board, log=print):
    """Remove every track that repeats another of its net on its layer end for end, keeping the
    widest (snap_to_vias added its joining segment again on every pass until build 18, and the
    router laid some twice: build 17 carried 90).  Returns how many it removed."""
    best = {}
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            continue
        k = _seg_key(t)
        if k not in best or t.GetWidth() > best[k].GetWidth():
            best[k] = t
    gone = [t for t in board.GetTracks() if t.GetClass() != "PCB_VIA"
            and t.m_Uuid.AsString() != best[_seg_key(t)].m_Uuid.AsString()]
    for t in gone:
        _remove(board, t)
    if gone:
        log("   tidy: %d duplicate track segments removed" % len(gone))
    return len(gone)


def snap_to_vias(board, log=print):
    """Join every track end that lies inside a via of its own net, but off its centre, to the centre by
    a short segment.  The planned fan-out vias stand at exact, off-grid places and the router ends its
    tracks on the 0.1 mm grid inside them, up to 0.2 mm off; KiCad does not count such an end on an
    inner layer as joined, so the track and the via were each "dangling", and the pass below removed
    a via that carried ERR (Response 15).  The segment lies inside the via's own pad, so it cannot
    come near anything; moving the track's end instead dragged it at an angle into its neighbours
    (18 clearance errors) and collapsed short tracks to nothing.  Returns how many it added."""
    vias = {}
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            vias.setdefault(t.GetNetCode(), []).append((_mm(t.GetPosition()), pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) / 2.0))
    added = 0
    have = {_seg_key(t) for t in board.GetTracks() if t.GetClass() != "PCB_VIA"}
    for t in list(board.GetTracks()):
        if t.GetClass() == "PCB_VIA":
            continue
        for p in (_mm(t.GetStart()), _mm(t.GetEnd())):
            for c, r in vias.get(t.GetNetCode(), []):
                d = math.hypot(p[0] - c[0], p[1] - c[1])
                key = (t.GetNetCode(), t.GetLayer(), tuple(sorted([_r(p), _r(c)])))
                if 0.005 < d <= r + 0.001 and key in have:
                    break                     # joined by an earlier pass (tidy runs again after the refill)
                if 0.005 < d <= r + 0.001:
                    have.add(key)
                    s_ = pcbnew.PCB_TRACK(board)
                    s_.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(p[0]), pcbnew.FromMM(p[1])))
                    s_.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(c[0]), pcbnew.FromMM(c[1])))
                    # no wider than 0.15 mm: a rail's 0.5 mm segment stood out of the via's 0.45 mm pad
                    s_.SetWidth(min(t.GetWidth(), pcbnew.FromMM(0.15)))
                    s_.SetLayer(t.GetLayer())
                    s_.SetNetCode(t.GetNetCode())
                    board.Add(s_)
                    added += 1
                    break
    if added:
        log("   tidy: %d track ends joined to their vias' centres" % added)
    return added


def join_isolated_pads(board, log=print):
    """Join every SMD pad that no copper of its net reaches (no track end, via or filled zone inside it) to
    the nearest same-net track on its layer, when one passes within REACH of the pad's edge, by a segment
    from the pad's centre (KiCad's connectivity says which pads are isolated).  The router's cells can count a track that runs past a pad as joined to it while
    KiCad, which wants a track's end inside the pad, does not: TX_EN's line passed R227's pad 1 0.05 mm
    clear of it and the DRC said "unconnected" (Response 15).  The dangling-end pass below never sees this:
    the track's own ends are anchored elsewhere.  Returns how many it joined."""
    board.BuildConnectivity()
    conn = board.GetConnectivity()
    tracks_by_net = {}
    for t in board.GetTracks():
        tracks_by_net.setdefault(t.GetNetCode(), []).append(t)
    members = {}
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            members[pad.GetNetCode()] = members.get(pad.GetNetCode(), 0) + 1
    joined = 0
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            net = pad.GetNetCode()
            if net <= 0 or pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or members.get(net, 0) < 2:
                continue
            # KiCad's own connectivity decides (a track over a pad counts; the pad's exact shape decides near a
            # corner): isolated means nothing but pads joined to it
            if any(i.GetClass() != "PAD" for i in conn.GetConnectedItems(pad)):
                continue
            layer = pcbnew.F_Cu if pad.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
            c = _mm(pad.GetPosition())
            bb = pad.GetBoundingBox()
            half = min(pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight())) / 2.0
            best = None
            for t in tracks_by_net.get(net, []):
                if t.GetClass() == "PCB_VIA" or t.GetLayer() != layer:
                    continue
                d, q = _seg_near(c, _mm(t.GetStart()), _mm(t.GetEnd()))
                if d - half <= REACH and (best is None or d < best[0]):
                    best = (d, q, t)
            if best is None:
                continue
            d, q, t = best
            seg = pcbnew.PCB_TRACK(board)
            seg.SetStart(pad.GetPosition())
            seg.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(q[0]), pcbnew.FromMM(q[1])))
            seg.SetWidth(t.GetWidth())
            seg.SetLayer(layer)
            seg.SetNetCode(net)
            board.Add(seg)
            tracks_by_net[net].append(seg)
            joined += 1
            log("   tidy: joined %s pad %s (%s) to its line %.2f mm away" % (fp.GetReference(), pad.GetNumber(), pad.GetNetname(), d))
    return joined


def drop_covered_stubs(board, log=print):
    """A dangling track no longer than it is wide is removed: it lies inside its neighbours' copper, so tidy's own reach
    test calls its end joined, but KiCad calls it dangling (the widening's leftovers, 0.1-0.2 mm, 2026-11-24).  Its
    other end is the only one joined, so nothing comes apart.  Returns how many it removed."""
    n = 0
    for _ in range(6):                            # a removed step can leave the one behind it dangling: again
        board.BuildConnectivity()
        conn = board.GetConnectivity()
        out = []
        for t in board.GetTracks():
            if t.GetClass() == "PCB_VIA" or not conn.TestTrackEndpointDangling(t, False):
                continue
            a, b = _mm(t.GetStart()), _mm(t.GetEnd())
            if math.hypot(b[0] - a[0], b[1] - a[1]) <= pcbnew.ToMM(t.GetWidth()) + 1e-6:
                out.append(t)
        for t in out:
            log("   tidy: removed a %.2f mm stub of %s inside its neighbours' copper" % (
                math.hypot(_mm(t.GetEnd())[0] - _mm(t.GetStart())[0], _mm(t.GetEnd())[1] - _mm(t.GetStart())[1]),
                t.GetNetname()))
            _remove(board, t)
        n += len(out)
        if not out:
            break
    return n


def drop_contained(board, log=print):
    """Remove every track that lies wholly inside another track of its net on its layer (both its ends within the
    other's copper, and no wider). A resumed route takes from the saved board a planned stub the tidy pass had trimmed
    the time before, beside the full stub the planned stage lays again: two or three copies of one stub of slightly
    different lengths, each dangling to KiCad and each "touched by other copper" to the stub pass below, which then
    trimmed instead of removing (2026-11-27: 56 dangling tracks on build/resumeY2b, 9 on the first route).
    Returns how many it removed."""
    groups = {}
    for t in board.GetTracks():
        if t.GetClass() != "PCB_VIA":
            groups.setdefault((t.GetNetCode(), t.GetLayer()), []).append(t)
    gone = []
    for ts in groups.values():
        if len(ts) < 2:
            continue
        info = [(_mm(t.GetStart()), _mm(t.GetEnd()), pcbnew.ToMM(t.GetWidth()), t) for t in ts]
        dead = set()
        for i, (a0, a1, wa, ta) in enumerate(info):
            la = math.hypot(a1[0] - a0[0], a1[1] - a0[1])
            for j, (b0, b1, wb, tb) in enumerate(info):
                if i == j or j in dead or wa > wb + 1e-6:
                    continue
                lb = math.hypot(b1[0] - b0[0], b1[1] - b0[1])
                if la > lb + 1e-6 or (abs(la - lb) <= 1e-6 and i < j and abs(wa - wb) <= 1e-6):
                    continue                       # the longer one stays; of two alike, the first
                slack = (wb - wa) / 2.0 + 0.002
                if _seg_near(a0, b0, b1)[0] <= slack and _seg_near(a1, b0, b1)[0] <= slack:
                    dead.add(i)
                    break
        gone += [info[i][3] for i in dead]
    for t in gone:
        _remove(board, t)
    if gone:
        log("   tidy: %d tracks lying wholly inside another of their net removed" % len(gone))
    return len(gone)


def merge_twin_vias(board, min_gap=0.25, log=print):
    """Two vias of one net whose holes are nearer than `min_gap` and that merge_close_vias left (more than its 0.15 mm
    apart): the second is removed, and on every layer where a track ends at it a segment is laid to the first, no
    wider than lies inside the two pads' own copper (so it can come near nothing they did not). A track that only
    joined the two is left a stub for the passes below. (2026-11-27, build/trialX5: a 0.8 mm bus came down a via from
    In4 to the back, went 0.2 mm along and up a second via to the top, the two drills overlapping. The router no
    longer lays that, router.VIA_APART; this is for a board routed before.) Returns how many vias it removed."""
    vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetCode() > 0]
    by_net = {}
    for v in vias:
        by_net.setdefault(v.GetNetCode(), []).append(v)
    plans = []
    for net, vs in by_net.items():
        gone = set()
        for i, a in enumerate(vs):
            if i in gone:
                continue
            for j in range(i + 1, len(vs)):
                if j in gone:
                    continue
                b_ = vs[j]
                pa, pb = _mm(a.GetPosition()), _mm(b_.GetPosition())
                d = math.hypot(pa[0] - pb[0], pa[1] - pb[1])
                if d < 0.01 or d - pcbnew.ToMM(a.GetDrillValue() + b_.GetDrillValue()) / 2.0 >= min_gap:
                    continue
                r = min(pcbnew.ToMM(a.GetWidth(pcbnew.F_Cu)), pcbnew.ToMM(b_.GetWidth(pcbnew.F_Cu))) / 2.0
                hw = math.sqrt(max(0.0, r * r - (d / 2.0) ** 2))
                if hw < 0.05:
                    log("   tidy: two vias of %s %.2f mm apart at (%.2f, %.2f): too far to bridge inside their pads, left" % (
                        a.GetNetname(), d, pa[0], pa[1]))
                    continue
                gone.add(j)
                plans.append((net, pa, pb, 2.0 * hw, a.GetNetname()))
    n = 0
    for net, pa, pb, wmax, name in plans:
        ends = {}                                   # layer -> the widest track ending at the second via
        linked = set()                              # layers with a track from one via to the other already
        for t in board.GetTracks():
            if t.GetClass() == "PCB_VIA" or t.GetNetCode() != net:
                continue
            e0, e1 = _mm(t.GetStart()), _mm(t.GetEnd())
            at_b = [math.hypot(e[0] - pb[0], e[1] - pb[1]) < 0.01 for e in (e0, e1)]
            at_a = [math.hypot(e[0] - pa[0], e[1] - pa[1]) < 0.01 for e in (e0, e1)]
            if (at_b[0] and at_a[1]) or (at_b[1] and at_a[0]):
                linked.add(t.GetLayer())
            elif any(at_b):
                ends[t.GetLayer()] = max(ends.get(t.GetLayer(), 0.0), pcbnew.ToMM(t.GetWidth()))
        for L, w in ends.items():
            if L in linked:
                continue
            s_ = pcbnew.PCB_TRACK(board)
            s_.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(pb[0]), pcbnew.FromMM(pb[1])))
            s_.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(pa[0]), pcbnew.FromMM(pa[1])))
            s_.SetWidth(pcbnew.FromMM(min(w, wmax)))
            s_.SetLayer(L)
            s_.SetNetCode(net)
            board.Add(s_)
        # widen a thin link already there (snap_to_vias's 0.15 mm) on the layers a track ends on
        for t in board.GetTracks():
            if t.GetClass() == "PCB_VIA" or t.GetNetCode() != net or t.GetLayer() not in ends:
                continue
            e0, e1 = _mm(t.GetStart()), _mm(t.GetEnd())
            if {(round(e0[0], 2), round(e0[1], 2)), (round(e1[0], 2), round(e1[1], 2))} == \
                    {(round(pa[0], 2), round(pa[1], 2)), (round(pb[0], 2), round(pb[1], 2))}:
                want = pcbnew.FromMM(min(ends[t.GetLayer()], wmax))
                if t.GetWidth() < want:
                    t.SetWidth(want)
        for v in board.GetTracks():                 # a fresh proxy for the via to remove
            if v.GetClass() == "PCB_VIA" and v.GetNetCode() == net and \
                    math.hypot(*(p - q for p, q in zip(_mm(v.GetPosition()), pb))) < 0.001:
                _remove(board, v)
                n += 1
                log("   tidy: two vias of %s, holes overlapping, made one at (%.2f, %.2f)" % (name, pa[0], pa[1]))
                break
    return n


def neck_wide_ends(board, clear=0.10, log=print):
    """A track wider than the via it ends on, where the end's round cap comes within `clear` of another net's copper
    on its layer: the first grid step from the via is narrowed to the via's pad. The router checks the cells of a path
    for the track's width, but until 2026-11-27 not the cell a via lands on (it checked that one for the via, 0.24 mm
    from its centre where a 0.8 mm bus needs 0.4): four clearance errors of 0.05 to 0.08 mm on build/trialX5, each a
    0.8 mm track's end at a via. One step on, the full width is where the router proved it fits. Returns how many."""
    vias = {}
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            vias.setdefault(t.GetNetCode(), []).append((_mm(t.GetPosition()), pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu))))
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
    tracks = list(board.GetTracks())
    n = 0
    for t in tracks:
        if t.GetClass() == "PCB_VIA":
            continue
        w = pcbnew.ToMM(t.GetWidth())
        net, L = t.GetNetCode(), t.GetLayer()
        for which in (0, 1):
            e = _mm(t.GetStart() if which == 0 else t.GetEnd())
            o = _mm(t.GetEnd() if which == 0 else t.GetStart())
            hit = next(((c, dia) for c, dia in vias.get(net, []) if math.hypot(c[0] - e[0], c[1] - e[1]) < 0.01), None)
            if hit is None or w <= hit[1] + 0.01:
                continue
            vp = pcbnew.VECTOR2I(pcbnew.FromMM(e[0]), pcbnew.FromMM(e[1]))
            acc = pcbnew.FromMM(w / 2.0 + clear)
            near = any(o_.GetNetCode() != net and o_.IsOnLayer(L) and o_.HitTest(vp, acc) for o_ in pads) or \
                any(o_.GetNetCode() != net and (o_.GetClass() == "PCB_VIA" or o_.GetLayer() == L) and o_.HitTest(vp, acc)
                    for o_ in tracks)
            if not near:
                continue
            length = math.hypot(o[0] - e[0], o[1] - e[1])
            diag = abs(o[0] - e[0]) > 0.01 and abs(o[1] - e[1]) > 0.01
            step = 0.1414 if diag else 0.1
            if length <= step + 0.01:
                t.SetWidth(pcbnew.FromMM(hit[1]))
            else:
                q = (e[0] + (o[0] - e[0]) * step / length, e[1] + (o[1] - e[1]) * step / length)
                vq = pcbnew.VECTOR2I(pcbnew.FromMM(q[0]), pcbnew.FromMM(q[1]))
                if which == 0:
                    t.SetStart(vq)
                else:
                    t.SetEnd(vq)
                s_ = pcbnew.PCB_TRACK(board)
                s_.SetStart(vp)
                s_.SetEnd(vq)
                s_.SetWidth(pcbnew.FromMM(hit[1]))
                s_.SetLayer(L)
                s_.SetNetCode(net)
                board.Add(s_)
            n += 1
            log("   tidy: the %.1f mm end of %s at its via at (%.2f, %.2f) on %s narrowed to the via's pad for one step" % (
                w, t.GetNetname(), e[0], e[1], board.GetLayerName(L)))
            break
    return n


def tidy(board, log=print):
    """Joins first, always: a round that joined anything recomputes KiCad's connectivity before
    removing a thing (a via removed before the tracks that nearly reached it were joined took the
    whole path with it, Response 14's first run).  Then dead stubs, then vias touching nothing."""
    joined = removed = 0
    snap_to_vias(board, log)
    removed += merge_close_vias(board, max_move=0.15, log=log)
    removed += merge_twin_vias(board, log=log)
    neck_wide_ends(board, log=log)
    removed += dedupe(board, log)
    removed += drop_contained(board, log)
    joined += join_isolated_pads(board, log)
    removed += drop_covered_stubs(board, log)
    # (20 rounds, not 8: a round that joins or trims anything ends there, and vias go only in a round with no stub left,
    # so a planned stub whose unused via went in the eighth round stayed, dangling: nine such on build/trialX5)
    for _ in range(20):
        # again each round: a via's joint replaced by tracks (below) can repeat a track already there, end for end,
        # and the pair then hides each other's dead end (2026-12-16, build/d2r3: three spurs at IN2_P, ADC_D5 and
        # SIG_BAR3 survived to DRC)
        removed += dedupe(board, log)
        board.BuildConnectivity()
        conn = board.GetConnectivity()
        pads, zones = {}, {}
        for fp in board.GetFootprints():
            for pad in fp.Pads():
                pads.setdefault(pad.GetNetCode(), []).append(pad)
        for z in board.Zones():
            zones.setdefault(z.GetNetCode(), []).append(z)
        dangling = [t for t in board.GetTracks() if conn.TestTrackEndpointDangling(t, False)]
        if not dangling:
            break
        tracks = [t for t in dangling if t.GetClass() != "PCB_VIA"]
        vias = [t for t in dangling if t.GetClass() == "PCB_VIA"]
        stubs = []
        joins = 0
        for t in tracks:
            net, layer = t.GetNetCode(), t.GetLayer()
            ends = [_mm(t.GetStart()), _mm(t.GetEnd())]
            free = [e for e in ends if not _touches(board, t, e, layer, net, pads, zones)]
            if not free:
                continue
            w = pcbnew.ToMM(t.GetWidth())
            done = False
            for e in free:
                q = _nearest(board, t, e, layer, net, pads)
                if q is not None and _seg_near(q, ends[0], ends[1])[0] <= w / 2.0 + 0.001:
                    q = None                                   # back along the stub itself: nothing new in reach
                if q is not None and math.hypot(q[0] - e[0], q[1] - e[1]) > 1e-4:
                    s = pcbnew.PCB_TRACK(board)
                    s.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(e[0]), pcbnew.FromMM(e[1])))
                    s.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(q[0]), pcbnew.FromMM(q[1])))
                    s.SetWidth(t.GetWidth())
                    s.SetLayer(layer)
                    s.SetNetCode(net)
                    board.Add(s)
                    joins += 1
                    done = True
                    log("   tidy: joined %s at (%.2f, %.2f) to (%.2f, %.2f)" % (t.GetNetname(), e[0], e[1], q[0], q[1]))
            if not done:
                stubs.append((t, ends, len(free)))
        joined += joins
        if joins:
            continue                                           # recompute before removing anything
        for t, ends, nfree in stubs:
            length = math.hypot(ends[1][0] - ends[0][0], ends[1][1] - ends[0][1])
            if nfree == 1:
                # trim, do not remove: walk in from the free end to the first point where other copper
                # touches the stub (a line may meet it mid-length, Response 14's LOOP_HOLD); remove it
                # only when nothing does short of its anchored end
                net, layer = t.GetNetCode(), t.GetLayer()
                fe = ends[0] if not _touches(board, t, ends[0], layer, net, pads, zones) else ends[1]
                ae = ends[1] if fe is ends[0] else ends[0]
                steps = max(2, int(length / 0.025))
                cut = None
                for k in range(1, steps):
                    f = k / float(steps)
                    pt = (fe[0] + (ae[0] - fe[0]) * f, fe[1] + (ae[1] - fe[1]) * f)
                    if _touches(board, t, pt, layer, net, pads, zones, reach=pcbnew.ToMM(t.GetWidth()) / 2.0):
                        cut = pt
                        break
                if cut is not None and math.hypot(cut[0] - ae[0], cut[1] - ae[1]) > 0.01:
                    vp = pcbnew.VECTOR2I(pcbnew.FromMM(cut[0]), pcbnew.FromMM(cut[1]))
                    if fe == _mm(t.GetStart()):
                        t.SetStart(vp)
                    else:
                        t.SetEnd(vp)
                    log("   tidy: trimmed a stub of %s back to (%.2f, %.2f)" % (t.GetNetname(), cut[0], cut[1]))
                    removed += 1
                    continue
            if length < STUB or nfree == 2:
                log("   tidy: removed a %.2f mm dead stub of %s" % (length, t.GetNetname()))
                _remove(board, t)
                removed += 1
        if stubs:
            continue                                           # vias only once no stub is left to settle
        for v in vias:
            joint = _via_joint(board, v, pads)
            if len(joint) >= 2:
                # the one joint between them: a track from its centre to each item that does not reach the centre,
                # as wide as the narrowest track there (0.15 mm if none), in the via's place
                c = _mm(v.GetPosition())
                ws = [t.GetWidth() for _, t, _ in joint if t.GetClass() != "PAD"]
                w = min(ws) if ws else pcbnew.FromMM(0.15)
                for layer, item, q in joint:
                    if math.hypot(q[0] - c[0], q[1] - c[1]) > 1e-4:
                        s = pcbnew.PCB_TRACK(board)
                        s.SetStart(v.GetPosition())
                        s.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(q[0]), pcbnew.FromMM(q[1])))
                        s.SetWidth(w)
                        s.SetLayer(layer)
                        s.SetNetCode(v.GetNetCode())
                        board.Add(s)
                log("   tidy: a via of %s at (%.2f, %.2f) on one layer, the joint of %d of its items there: a track "
                    "in its place" % ((v.GetNetname(),) + c + (len(joint),)))
            else:
                log("   tidy: removed a dangling via of %s at (%.2f, %.2f)" % ((v.GetNetname(),) + _mm(v.GetPosition())))
            _remove(board, v)
            removed += 1
    return joined, removed


def stitch_islands(board, net_name="GND", via_d=0.45, drill=0.25, clear=0.2, step=0.2, log=print):
    """A ground via in every island of a ground fill (top, In2 or bottom) that holds a ground pad but no via and no
    plated hole: such an island joins its pads to nothing (2026-11-24, the rev B routes: the op-amp's ground pin, the
    cold end's INA3221 and INA paddles, each in a pocket of fill its neighbours' lines had cut off).  The via goes at
    the first point of a 0.2 mm grid in the island that keeps `clear` from every other net's copper on every layer and
    from every hole, and lies inside the island by its own radius.  Run after a fill; fill again if it added any.
    Returns how many it added."""
    gnd = board.GetNetInfo().GetNetItem(net_name)
    if gnd is None:
        return 0
    code = gnd.GetNetCode()
    cu = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu] + ([pcbnew.In5_Cu] if board.GetCopperLayerCount() == 8 else [])
    vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
    holes = [(v.GetPosition(), v.GetDrillValue()) for v in vias] + \
            [(p.GetPosition(), max(p.GetDrillSize().x, p.GetDrillSize().y)) for p in pads if p.GetDrillSize().x > 0]
    others_t = [t for t in board.GetTracks() if t.GetNetCode() != code]
    others_p = [p for p in pads if p.GetNetCode() != code]
    others_z = [z for z in board.Zones() if z.GetNetCode() != code and not z.GetIsRuleArea()]
    rv = pcbnew.FromMM(via_d / 2)
    acc = pcbnew.FromMM(via_d / 2 + clear)

    def free(pt):
        for t in others_t:
            if t.HitTest(pt, acc):
                return False
        for p in others_p:
            if p.HitTest(pt, acc):
                return False
        for z in others_z:
            for L in z.GetLayerSet().Seq():
                if L in cu and z.HitTestFilledArea(L, pt, acc):
                    return False
        for h, d in holes:
            if (h - pt).EuclideanNorm() < pcbnew.FromMM(drill / 2 + 0.25) + d / 2:
                return False
        return True

    added = 0
    for z in list(board.Zones()):
        if z.GetNetCode() != code or z.GetIsRuleArea():
            continue
        for L in z.GetLayerSet().Seq():
            if L not in (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu) and not (board.GetCopperLayerCount() == 8 and L == pcbnew.In5_Cu):
                continue
            fill = z.GetFilledPolysList(L)
            for i in range(fill.OutlineCount()):
                if any(fill.Contains(v.GetPosition(), i) for v in vias if v.GetNetCode() == code):
                    continue
                mine = [p for p in pads if p.GetNetCode() == code and p.IsOnLayer(L) and fill.Contains(p.GetPosition(), i)]
                if not mine or any(p.GetDrillSize().x > 0 for p in mine):
                    continue                                   # no pad to serve, or a plated hole joins it already
                bb = fill.Outline(i).BBox()
                spot = None
                n = pcbnew.FromMM(step)
                y = bb.GetY() + rv
                while y < bb.GetBottom() - rv and spot is None:
                    x = bb.GetX() + rv
                    while x < bb.GetRight() - rv:
                        pt = pcbnew.VECTOR2I(int(x), int(y))
                        if fill.Contains(pt, i) and all(fill.Contains(pt + pcbnew.VECTOR2I(dx, dy), i)
                                                        for dx, dy in ((rv, 0), (-rv, 0), (0, rv), (0, -rv))) and free(pt):
                            spot = pt
                            break
                        x += n
                    y += n
                if spot is None:
                    log("   tidy: no room for a stitching via in the %s island at %s (pads %s)" % (
                        board.GetLayerName(L), _mm(bb.Centre()), " ".join(p.GetParentFootprint().GetReference() + "." + p.GetNumber() for p in mine[:4])))
                    continue
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(spot)
                v.SetWidth(pcbnew.FromMM(via_d))
                v.SetDrill(pcbnew.FromMM(drill))
                v.SetNetCode(code)
                board.Add(v)
                vias.append(v)
                holes.append((spot, pcbnew.FromMM(drill)))
                added += 1
                log("   tidy: a stitching via in the %s island of %s at (%.2f, %.2f)" % (
                    board.GetLayerName(L), " ".join(p.GetParentFootprint().GetReference() + "." + p.GetNumber() for p in mine[:3]),
                    *_mm(spot)))
    return added


def merge_close_vias(board, min_gap=0.25, max_move=0.15, log=print):
    """(Only for vias at most `max_move` apart: a 0.28 mm move of HEAT3_I's track ends made a clearance error.  The
    router keeps a net's new vias off its own, routing.own_via_guard, but one path can still change layer twice a cell
    apart: HEAT1_I's and R509's 0.1 mm via pairs, 2026-11-24.)  Two vias of one net whose holes come nearer than `min_gap` (the rules' hole-to-hole) become one: the tracks that
    end at the second end at the first instead (2026-11-24: two of the router's joins of one net, each dropping its
    via a cell from the other's, left +5V and HEAT3_I via pairs 0.0-0.03 mm apart, hole to hole).  Run after
    snap_to_vias (track ends at via centres).  It removes vias through proxies fetched after the tracks were moved:
    removing through the first list's broke SWIG's type table (GetTracks failed after).  Returns how many it removed."""
    vias = [(t.GetNetCode(), t.GetPosition().x, t.GetPosition().y, t.GetDrillValue(), t)
            for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    by_net = {}
    for v in vias:
        if v[0] > 0:
            by_net.setdefault(v[0], []).append(v)
    gap = pcbnew.FromMM(min_gap)
    tol = pcbnew.FromMM(0.01)
    drop, moves = [], []                              # vias to remove; (net, from xy, to xy) for the track ends
    for net, vs in by_net.items():
        gone = set()
        for i, (_, ax, ay, ad, _a) in enumerate(vs):
            if i in gone:
                continue
            for j in range(i + 1, len(vs)):
                if j in gone:
                    continue
                _, bx, by, bd, bobj = vs[j]
                d = math.hypot(ax - bx, ay - by)
                if d >= (ad + bd) / 2 + gap or d > pcbnew.FromMM(max_move):
                    continue
                gone.add(j)
                drop.append((net, bx, by))
                moves.append((net, (bx, by), (ax, ay)))
                log("   tidy: merged a %s via at (%.2f, %.2f) into the one at (%.2f, %.2f)" % (
                    bobj.GetNetname(), pcbnew.ToMM(bx), pcbnew.ToMM(by), pcbnew.ToMM(ax), pcbnew.ToMM(ay)))
    if not drop:
        return 0
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            continue
        for net, (bx, by), (ax, ay) in moves:
            if t.GetNetCode() != net:
                continue
            sx, sy, ex, ey = t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y
            if math.hypot(sx - bx, sy - by) < tol:
                t.SetStart(pcbnew.VECTOR2I(int(ax), int(ay)))
            if math.hypot(ex - bx, ey - by) < tol:
                t.SetEnd(pcbnew.VECTOR2I(int(ax), int(ay)))
    # One via goes for each merge. (2026-11-27: two vias of one net on the very same spot, a planned one and its
    # copy taken back from a saved board, were both removed, since the one kept has the dropped one's position; the
    # tracks were then trimmed back as stubs and a comparator pair's leg was left in two pieces: build/resumeP1.)
    import collections
    left = collections.Counter(drop)
    for v in [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]:     # fresh proxies: older ones went stale
        k = (v.GetNetCode(), v.GetPosition().x, v.GetPosition().y)
        if left[k] > 0:
            left[k] -= 1
            _remove(board, v)
    for t in [t for t in board.GetTracks() if t.GetClass() != "PCB_VIA"]:     # the tracks that joined the pair: no length now
        if t.GetStart().x == t.GetEnd().x and t.GetStart().y == t.GetEnd().y:
            _remove(board, t)
    return len(drop)
