#!/usr/bin/env python3
"""The chips' places from the netlist: simulated annealing on the chips the floorplan does not fix, starting from its
anchors. (2026-11-26: the hand anchors of the comparators, detectors, triggers and housekeeping had been drawn before the
vertical jacks were spread for a torque wrench; the legalizer then threw 51 anchored parts 1-23 mm, and their passives
with them, and no routing order could join what that left: CLAUDE_PCB.md section 45.)

    called by gen/board.py after the RF chains are laid and before the two-pin parts (only with COSTASLINK_SA=1: the shipped board was placed without it)

The cost is the half-perimeter length of every net, summed with weights, plus a heavy price on overlap:
  - a net seen through its series parts: a resistor or capacitor between two signal nets joins them, so chip - R - chip
    counts as one link (the passives themselves follow their chips afterwards);
  - a local supply (a point-of-load LDO's output) counts at a third, the board-wide supplies and ground not at all;
  - each chip's box is its courtyard, its fan-out band, and room for the passives that will hang on it;
  - the fixed parts (jacks, the connector, the RF chains, holes, fiducials) and the board's edge are walls.
Deterministic (a fixed seed): the same placement on every run.
"""
import math
import os
import random

import floorplan as F
import netclass as NCL

GLOBAL = {"GND", "12V_BUS", "5V5_SW", "3V8_SW", "3P3V", "12P0V", "VADJ", "3P3VAUX", "12V_JACK"}
W_RAIL = 0.33
W_RF = 4.0                      # a net of the 50 ohm class (the jacks' pulse lines, the detector inputs): short first
W_HOME = float(os.environ.get("COSTASLINK_SA_HOME", "3.0"))   # per mm from the chip's anchor: the floorplan's intent, which conflicts may overrule
KEEP = {"U200", "U320", "U330", "U350"}       # the bucks (hot loops with their inductors) and the input protection
W_OV = 40.0                     # per mm^2 of overlap
PASSIVE_AREA = 1.1              # mm^2 of front courtyard a chip's passive takes on average (half go to the back)


def _uf(pairs, items):
    parent = {i: i for i in items}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for a, b in pairs:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    return find


def anneal(pl, moves=90000, seed=1, say=print):
    data = pl.data["parts"]
    sup = pl.supplies
    parts = pl.parts
    mov = sorted(r for r, p in parts.items() if pl.is_chip(r) and not p.fixed and r != "J101" and p.side == "F"
                 and data[r]["prefix"] not in ("J", "H", "T") and r not in KEEP)
    movset = set(mov)
    # nets joined through series parts
    nets = sorted({n for d in data.values() for n in d["pins"].values() if n})
    joins = []
    for r, d in data.items():
        if d["npins"] == 2 and d["prefix"] in ("R", "C", "L", "FB"):
            a, b = d["pins"].get("1"), d["pins"].get("2")
            if a and b and a not in sup and b not in sup and a != "GND" and b != "GND":
                joins.append((a, b))
    find = _uf(joins, nets)
    groups = {}
    for n in nets:
        if n in GLOBAL:
            continue
        groups.setdefault(find(n), []).append(n)
    # each group's pins on chips and fixed parts
    netpins = []                         # [(weight, [(ref, pad)])]
    for root, ns in groups.items():
        pins = []
        for n in ns:
            for r, num in pl.net_pins.get(n, []):
                if pl.is_chip(r) or parts[r].fixed:
                    pins.append((r, num))
        owners = {r for r, _ in pins}
        if len(owners) < 2 or len(owners) > 40:
            continue
        w = W_RAIL if any(n in sup for n in ns) else W_RF if any(n in NCL.RF_NETS or NCL.is_fast(n) for n in ns) else 1.0
        if len(owners) > 12:
            w *= 0.5
        netpins.append((w, pins))
    nets_of = {r: [] for r in mov}
    for i, (w, pins) in enumerate(netpins):
        for r in {r for r, _ in pins}:
            if r in movset:
                nets_of[r].append(i)
    # room for the passives: each two-pin part counted to the chip of nearest model order sharing a net with it
    extra = {r: 0.0 for r in mov}
    for r, d in data.items():
        if d["npins"] != 2 or parts[r].fixed:
            continue
        cands = [c for n in d["pins"].values() if n and n != "GND" and n not in GLOBAL
                 for c, _ in pl.net_pins.get(n, []) if c in movset]
        if cands:
            c = min(cands, key=lambda c: abs(data[c]["order"] - d["order"]))
            extra[c] += PASSIVE_AREA

    def ebox(r, x, y, rot):
        (x0, y0, x1, y1), _ = parts[r].geo[rot]
        b = getattr(parts[r], "band", 0.0)
        w, h = x1 - x0 + 2 * b, y1 - y0 + 2 * b
        A = extra[r]
        m = (-(w + h) + math.sqrt((w + h) ** 2 + 4 * A)) / 4 if A else 0.0
        g = b + m + 0.15
        return (x + x0 - g, y + y0 - g, x + x1 + g, y + y1 + g)

    walls = []
    for r, p in parts.items():
        if r in movset:
            continue
        if p.fixed or r == "J101" or (pl.is_chip(r) and p.side == "F") or p.th:
            if "F" in p.faces() or p.th:
                walls.append(p.box())
    walls += list(pl.keep)
    E = F.EDGE_KEEP

    def ov(a, b):
        dx = min(a[2], b[2]) - max(a[0], b[0])
        dy = min(a[3], b[3]) - max(a[1], b[1])
        return dx * dy if dx > 0 and dy > 0 else 0.0

    def outside(b):
        w, h = b[2] - b[0], b[3] - b[1]
        inside = max(0.0, min(b[2], F.L - E) - max(b[0], E)) * max(0.0, min(b[3], F.W - E) - max(b[1], E))
        return w * h - inside

    pos = {r: (parts[r].x, parts[r].y, parts[r].rot) for r in mov}
    boxes = {r: ebox(r, *pos[r]) for r in mov}

    def pin_xy(r, num):
        if r in movset:
            x, y, rot = pos[r]
            px, py = parts[r].geo[rot][1][num]
            return x + px, y + py
        return parts[r].pad(num)

    fixed_xy = {}
    for w, pins in netpins:
        for r, num in pins:
            if r not in movset:
                fixed_xy[(r, num)] = parts[r].pad(num)

    def hpwl(i):
        w, pins = netpins[i]
        xs, ys = [], []
        for r, num in pins:
            x, y = pin_xy(r, num) if r in movset else fixed_xy[(r, num)]
            xs.append(x)
            ys.append(y)
        return w * ((max(xs) - min(xs)) + (max(ys) - min(ys)))

    home = {r: (parts[r].x, parts[r].y) for r in mov}

    def own_ov(r, b):
        x, y = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        s = W_OV * outside(b) + W_HOME * math.hypot(pos[r][0] - home[r][0], pos[r][1] - home[r][1])
        for q in mov:
            if q != r:
                s += W_OV * ov(b, boxes[q])
        for wb in walls:
            s += W_OV * ov(b, wb)
        return s

    # the area the chips ask for against what the walls leave (on a 0.5 mm raster of the front)
    need = sum((b[2] - b[0]) * (b[3] - b[1]) for b in boxes.values())
    free_cells = 0
    for ix in range(int(F.L / 0.5)):
        for iy in range(int(F.W / 0.5)):
            x, y = ix * 0.5 + 0.25, iy * 0.5 + 0.25
            if E < x < F.L - E and E < y < F.W - E and not any(wb[0] <= x <= wb[2] and wb[1] <= y <= wb[3] for wb in walls):
                free_cells += 1
    say("chips: the movable chips ask %.0f mm^2 (courtyards, bands, room for passives); the front leaves %.0f mm^2" % (
        need, free_cells * 0.25))
    netc = [hpwl(i) for i in range(len(netpins))]
    total_wl = sum(netc)
    total_ov = sum(own_ov(r, boxes[r]) for r in mov) / 2 + sum(W_OV * (outside(boxes[r]) + sum(ov(boxes[r], wb) for wb in walls)) for r in mov) / 2
    say("chips: %d placed by annealing, %d nets; length %.0f mm, overlap %.0f mm^2 at the anchors" % (
        len(mov), len(netpins), total_wl, total_ov / W_OV))
    if not mov:
        return
    rng = random.Random(seed)
    # the starting temperature: the mean rise of a few hundred trial moves
    rises = []
    for _ in range(300):
        r = rng.choice(mov)
        x, y, rot = pos[r]
        nb = ebox(r, x + rng.gauss(0, 3), y + rng.gauss(0, 3), rot)
        d = own_ov(r, nb) - own_ov(r, boxes[r])
        if d > 0:
            rises.append(d)
    # a cold start: the anchors are a floorplan to repair, not a scramble to begin from (the overlap's own scale,
    # hundreds, let every chip diffuse 50-70 mm: 2026-11-26)
    T0 = float(os.environ.get("COSTASLINK_SA_T0", "3.0"))
    accepted = 0
    for k in range(moves):
        frac = k / moves
        T = T0 * (0.001 ** frac)
        sig = 3.0 * (1 - frac) + 0.25
        if rng.random() < 0.12 and len(mov) > 1:
            # swap two chips of like size
            a = rng.choice(mov)
            sa = (boxes[a][2] - boxes[a][0]) * (boxes[a][3] - boxes[a][1])
            b = rng.choice(mov)
            sb = (boxes[b][2] - boxes[b][0]) * (boxes[b][3] - boxes[b][1])
            if a == b or not 0.6 < sa / sb < 1.6:
                continue
            olds = {a: pos[a], b: pos[b]}
            new = {a: (pos[b][0], pos[b][1], pos[a][2]), b: (pos[a][0], pos[a][1], pos[b][2])}
            who = [a, b]
        else:
            a = rng.choice(mov)
            x, y, rot = pos[a]
            if rng.random() < 0.08:
                rot = (rot + rng.choice((90, 180, 270))) % 360
            else:
                x += rng.gauss(0, sig)
                y += rng.gauss(0, sig)
            olds = {a: pos[a]}
            new = {a: (x, y, rot)}
            who = [a]
        aff = sorted({i for r in who for i in nets_of[r]})
        before = sum(netc[i] for i in aff) + sum(own_ov(r, boxes[r]) for r in who)
        oldb = {r: boxes[r] for r in who}
        for r in who:
            pos[r] = new[r]
            boxes[r] = ebox(r, *new[r])
        newc = {i: hpwl(i) for i in aff}
        after = sum(newc.values()) + sum(own_ov(r, boxes[r]) for r in who)
        d = after - before
        if d <= 0 or rng.random() < math.exp(-d / max(T, 1e-9)):
            for i, c in newc.items():
                netc[i] = c
            accepted += 1
        else:
            for r in who:
                pos[r] = olds[r]
                boxes[r] = oldb[r]
    for r in mov:
        p = parts[r]
        p.x, p.y, p.rot = pos[r]
    total_wl2 = sum(hpwl(i) for i in range(len(netpins)))
    ov2 = sum(W_OV * (outside(boxes[r]) + sum(ov(boxes[r], wb) for wb in walls)) for r in mov) + \
        sum(W_OV * ov(boxes[a], boxes[b]) for i, a in enumerate(mov) for b in mov[i + 1:])
    say("chips: annealed (%d of %d moves taken): length %.0f mm, overlap %.1f mm^2" % (
        accepted, moves, total_wl2, ov2 / W_OV))
