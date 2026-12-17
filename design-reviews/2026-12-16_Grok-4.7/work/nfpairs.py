#!/usr/bin/env python3
"""Walk differential nets that do not touch J101, through series parts, to chip pins."""
import os, sys, re
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "project")
sys.path.insert(0, os.path.join(ROOT, "gen"))
import build_model as BM

c = BM.build()

def pname(ref, num):
    return next((p.name for p in c.parts[ref].type.pins if p.num == str(num)), "?")

where = {}
for n, nodes in c.nets.items():
    for r, p in nodes:
        where[(r, str(p))] = n

def walk(net, seen, depth=0):
    if depth > 8:
        return [("DEPTH", net, "")]
    out, series = [], []
    for ref, pin in c.nets.get(net, []):
        pins = c.parts[ref].type.pins
        if ref.startswith("RN") or len(pins) == 2:
            series.append((ref, pin, pins))
        else:
            out.append((ref, pname(ref, pin), getattr(c.parts[ref].type, "value", ""), net))
    # always also walk series so a chip pin does not hide a following stage? 
    # For polarity we want the chip the leg is meant to reach. Stop at the first chip pin,
    # but also record series parts on the way.
    if out:
        return out
    for ref, pin, pins in series:
        q = str(9 - int(pin)) if ref.startswith("RN") else next(p.num for p in pins if p.num != str(pin))
        nn = where.get((ref, q))
        if nn and nn not in seen and nn != "GND" and nn not in c.rails:
            seen.add(nn)
            out += walk(nn, seen, depth + 1)
    return out

# candidate pair bases: nets ending _P/_N or P/N suffixes used in this design
bases = set()
for n in c.nets:
    for suf in ("_P", "_N", "P", "N"):
        if n.endswith(suf) and len(n) > len(suf):
            bases.add(n[:-len(suf)])
print("bases", len(bases))
# print bases that have both legs and do not touch J101
hits = []
for b in sorted(bases):
    for sp, sn in (("_P", "_N"), ("P", "N")):
        np, nn = b + sp, b + sn
        if np in c.nets and nn in c.nets:
            jp = any(r == "J101" for r, _ in c.nets[np])
            jn = any(r == "J101" for r, _ in c.nets[nn])
            if jp or jn:
                continue
            hits.append((b, np, nn))
            break

print("non-FMC pairs", len(hits))
for b, np, nn in hits:
    P = walk(np, {np})
    N = walk(nn, {nn})
    print("%-16s P %s -> %s" % (b, np, P))
    print("%-16s N %s -> %s" % ("", nn, N))
