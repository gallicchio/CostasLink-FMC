#!/usr/bin/env python3
"""One way of drawing for rev C's sheets: a line that runs straight out of a chip's pin and carries its parts.

run(chip, pin, "u:R1 s:C2 d:R3") walks outward from the pin: `s:` a part in series, `d:` one hanging to ground (or a
negative rail), `u:` one standing up to its rail, `_` a little more wire. Each net is named once on the way, the last one
by the port it ends in (or a jack, or another chip's pin on the same height)."""
from sch import *      # noqa: F401,F403
import sch
import kisch

G = 2.54
STEP = 4 * G


def run(pl, pin, items="", end="port", shape=None, lead=2 * G, name=True, size=1.0, jackref=None, to=None):
    side = sch.SIDE_OF[pl.lib_id][num_of(pl.ref, pin)]
    dx = -1 if side == "left" else 1
    x, y = xy(pl, pin)
    net = netof(pl.ref, pin)
    walk = items.split()
    k_last_series = max([i for i, t in enumerate(walk) if t.startswith("s:")] + [-1])
    named = False

    def adv(d):
        nonlocal x
        W((x, y), (x + dx * d, y))
        x += dx * d

    adv(lead)
    for i, t in enumerate(walk):
        if t == "_":
            adv(2 * G)
            continue
        kind, ref = t.split(":")
        if kind == "s":
            if name and not named and not is_supply(net):
                w = math.ceil((kisch.text_w(net, 0.8) + 3.0) / G) * G
                x0 = x
                adv(w)
                tag(min(x0, x) + 0.0, y, net, size=0.8)
            e = ser(ref, x, y, dx=dx, lead=G)
            x, y = e
            net = far_net(ref, net)
            named = False
            if i < len(walk) - 1 or end != "port":
                adv(G)
        else:
            (down if kind == "d" else up)(ref, x, y, text="right" if dx > 0 else "left")
            if i < len(walk) - 1 or end in ("port", "jack", "to"):
                adv(STEP)
    if end == "port":
        port(x, y, net, face="right" if dx > 0 else "left", shape=shape or ("output" if dx > 0 else "input"), size=size)
    elif end == "flag":
        W((x, y), (x, y - G))
        flag(net, x, y - G)
    elif end == "gnd":
        gnd(x, y)
    elif end == "jack":
        w = math.ceil((kisch.text_w(net, 0.8) + 3.0) / G) * G
        x0 = x
        adv(w)
        tag(min(x0, x), y, net, size=0.8)
        W((x, y), jack(jackref, x + dx * 4 * G, y, face="left" if dx > 0 else "right"))
    elif end == "to":
        w = math.ceil((kisch.text_w(net, 0.8) + 3.0) / G) * G
        x0 = x
        adv(w)
        tag(min(x0, x), y, net, size=0.8)
        W((x, y), to)
    return x, y


def shunt(pl, a, b, ref, off=3 * G):
    """A resistor across two lines of a pair, standing between them `off` from the pins: the lines themselves are run()'s."""
    pa, pb = xy(pl, a), xy(pl, b)
    dx = -1 if sch.SIDE_OF[pl.lib_id][num_of(pl.ref, a)] == "left" else 1
    x = pa[0] + dx * off
    t, u = V(ref, x, (pa[1] + pb[1]) / 2.0, text="right")
    if abs(t[1] - pa[1]) > 1e-6:
        W(t, (x, pa[1]))
        W(u, (x, pb[1]))
    J(x, pa[1])
    J(x, pb[1])


def orphans(refs, x, y, pitch=16 * G):
    """Two-pin parts between two rails' nodes or named nets: each lying alone with a name at both ends."""
    for i, r in enumerate(refs):
        a, b = H(r, x + i * pitch, y)
        inst = sch.M.parts[r]
        for (px, py), net, dx in ((a, inst.net["1"], -1), (b, inst.net["2"], 1)):
            W((px, py), (px + dx * G, py))
            if net == "GND":
                W((px + dx * G, py), (px + dx * G, py + G))
                gnd(px + dx * G, py + G)
            elif is_supply(net):
                W((px + dx * G, py), (px + dx * G, py - G))
                flag(net, px + dx * G, py - G)
            else:
                port(px + dx * G, py, net, face="right" if dx > 0 else "left", size=0.8)
