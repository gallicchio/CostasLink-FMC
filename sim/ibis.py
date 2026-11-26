#!/usr/bin/env python3
"""Read one driver model's DC tables out of an IBIS file (the FPGA maker's own model of an I/O pin).

    m = ibis.model(path, "HP_LVDS")          m["pullup"], m["pulldown"], m["gnd_clamp"], m["power_clamp"]:
                                             each a list of (volts, amps typ, amps min, amps max); m["vcc"] (typ, min, max)
    i = ibis.pin_current(m, v, high, col)    amps flowing INTO the pin at pin voltage v, driving high or low

IBIS conventions: the pull-down and ground-clamp tables are against the pin's voltage; the pull-up and power-clamp
tables are against (supply - pin voltage); currents are into the pin.
"""
import re

UNIT = {"f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "M": 1e6, "G": 1e9}


def num(t):
    m = re.match(r"^([-+]?[0-9.]+(?:[eE][-+]?\d+)?)([fpnumkMG]?)[A-Za-z]*$", t)
    if not m:
        return None
    return float(m.group(1)) * UNIT.get(m.group(2), 1.0)


def model(path, name):
    lines, on = [], False
    with open(path, errors="replace") as f:
        for line in f:
            if line.startswith("[Model]"):
                if on:
                    break
                on = line.split()[1:] == [name]
            if on:
                lines.append(line.rstrip("\n"))
    if not lines:
        raise KeyError("no model %s in %s" % (name, path))
    m = {"name": name, "pullup": [], "pulldown": [], "gnd_clamp": [], "power_clamp": []}
    key = {"[pullup]": "pullup", "[pulldown]": "pulldown", "[gnd_clamp]": "gnd_clamp", "[power_clamp]": "power_clamp"}
    sec = None
    for l in lines:
        if l.startswith("["):
            head = l.split("]")[0].lower() + "]"
            sec = key.get(head.replace(" ", "_"))
            if head == "[voltage range]":
                m["vcc"] = tuple(num(t) for t in l.split("]")[1].split())
            continue
        if sec and l.strip() and not l.lstrip().startswith("|"):
            v = [num(t) for t in l.split()]
            if len(v) == 4 and None not in v:
                m[sec].append(tuple(v))
        else:
            mm = re.match(r"\s*C_comp\s+(\S+)", l)
            if mm:
                m["c_comp"] = num(mm.group(1))
    for k in key.values():
        m[k].sort()
    return m


def interp(table, v, col):
    if not table:
        return 0.0
    if v <= table[0][0]:
        return table[0][col]
    if v >= table[-1][0]:
        return table[-1][col]
    lo, hi = 0, len(table) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if table[mid][0] <= v:
            lo = mid
        else:
            hi = mid
    a, b = table[lo], table[hi]
    return a[col] + (b[col] - a[col]) * (v - a[0]) / (b[0] - a[0])


def pin_current(m, v, high, col=1):
    """Amps into the pin at pin voltage v. col: 1 typical, 2 the model's minimum corner, 3 its maximum."""
    vcc = m["vcc"][col - 1]
    i = interp(m["gnd_clamp"], v, col) + interp(m["power_clamp"], vcc - v, col)
    return i + (interp(m["pullup"], vcc - v, col) if high else interp(m["pulldown"], v, col))
