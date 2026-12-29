#!/usr/bin/env python3
"""The resistor arrays: four of the model's resistors in one package (gen/floorplan.py ARRAYS).

The model (gen/blocks.py) counts them one by one, because its rules and the simulations walk from a resistor's one end to its other. What a person
holds, the board, the schematic, the parts list, has the array: RN700 with four sections, RN700A to RN700D. This file is the one place where the
two are turned into each other. (Until 2026-12-29 the schematic drew R700 to R727, sixteen resistors that nobody finds on the board.)

    pack(sch)            a drawn sheet (tools/kisch.py), before it is saved: each member's symbol becomes a section of its array
    single(text)         KiCad's netlist as text, for whoever calculates: each array as its four resistors again, under the model's names
    fold(refs)           the model's parts counted as on the board
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.join(os.path.dirname(HERE), "tools")):
    if p not in sys.path:
        sys.path.insert(0, p)
import floorplan as F                                                   # noqa: E402

LIB = "CostasLink-FMC:R_Array_4"
# member -> (array, section 1 to 4, the pin at the member's pin 1, the pin at its pin 2); section n has pins n and 9 - n, as KiCad's own R_Pack04
AT = {m: (arr, leg, str(leg), str(node)) for arr, ms in F.ARRAYS.items() for m, (leg, node) in zip(ms, F.ARRAY_PINS)}
BACK = {(arr, pin): (m, n) for m, (arr, _s, a, b) in AT.items() for pin, n in ((a, "1"), (b, "2"))}
OHMS = F.ARRAY_PART["value"].split()[0]


def fold(refs):
    return sorted({AT[r][0] if r in AT else r for r in refs})


def _symbol():
    """Four resistors in one symbol, each drawn as KiCad draws a resistor: a box, its pins 3.81 mm from the middle."""
    import kisch
    name = LIB.split(":")[1]
    out = kisch._hdr(name, "RN", F.ARRAY_PART["value"], 2.54, keywords="four resistors of 68 ohm in one package, 0402 x 4")
    out[1] = "(pin_names (offset 0) (hide yes)) (pin_numbers (hide yes))"
    for s in range(1, 5):
        out.append('(symbol "%s_%d_1"' % (name, s))
        out.append(kisch._rect(-1.016, 2.54, 1.016, -2.54, fill="none"))
        out.append(kisch._pin(str(s), "", 0, 3.81, 270, 1.27))
        out.append(kisch._pin(str(9 - s), "", 0, -3.81, 90, 1.27))
        out.append(")")
    out += ["(embedded_fonts no)", ")"]
    if not kisch.SYMS.has(LIB):
        kisch.SYMS.define(LIB, "\n".join(out))


def pack(sch):
    """Returns how many symbols it turned."""
    n = 0
    for i, t in enumerate(sch.body):
        m = re.search(r'\(property "Reference" "(R\d+)"', t)
        if not m or m.group(1) not in AT or not t.lstrip().startswith("(symbol "):
            continue
        ref = m.group(1)
        arr, sec, a, b = AT[ref]
        lib = re.search(r'\(symbol \(lib_id "([^"]+)"\)', t).group(1)
        value = re.search(r'\(property "Value" "([^"]*)"', t).group(1)
        foot = re.search(r'\(property "Footprint" "([^"]*)"', t).group(1)
        u1, u2 = (re.search(r'\(pin "%s" \(uuid "([^"]+)"\)\)' % k, t).group(1) for k in "12")
        for old, new in (('(lib_id "%s")' % lib, '(lib_id "%s")' % LIB), ('(property "Reference" "%s"' % ref, '(property "Reference" "%s"' % arr),
                         ('(property "Value" "%s"' % value, '(property "Value" "%s"' % F.ARRAY_PART["value"]),
                         ('(property "Footprint" "%s"' % foot, '(property "Footprint" "%s"' % F.ARRAY_PART["fp"]),
                         ('(unit 1) (exclude_from_sim', '(unit %d) (exclude_from_sim' % sec), ('(reference "%s") (unit 1)' % ref, '(reference "%s") (unit %d)' % (arr, sec)),
                         ('(pin "1" (uuid "%s"))' % u1, '(pin "%s" (uuid "%s"))' % (a, u1)), ('(pin "2" (uuid "%s"))' % u2, '(pin "%s" (uuid "%s"))' % (b, u2))):
            assert t.count(old) == 1, (ref, old)
            t = t.replace(old, new)
        lcsc = '(property "LCSC" "%s"' % F.ARRAY_PART["lcsc"]
        if '(property "LCSC"' in t:
            t = re.sub(r'\(property "LCSC" "[^"]*"', lcsc, t)
        else:                                                                   # as kisch.sym() writes it, hidden at the part's place
            at = re.search(r'\n(\t\t\(property "Description" "[^"]*" )(.*)', t)
            t = t[:at.end()] + "\n\t\t" + lcsc + " " + at.group(2) + t[at.end():]
        sch.body[i] = t
        n += 1
    if n:
        _symbol()
        sch.libs.add(LIB)
    return n


def single(text):
    """KiCad's netlist with every array written as its four resistors, by the model's names. A netlist without arrays comes back as it is."""
    def close(s, i):                                                            # the end of the bracket that opens at i
        d, q = 0, False
        for k in range(i, len(s)):
            c = s[k]
            if c == '"' and s[k - 1] != "\\":
                q = not q
            elif not q:
                d += (c == "(") - (c == ")")
                if d == 0:
                    return k + 1
        raise ValueError("a bracket never closes")
    for arr, members in F.ARRAYS.items():
        m = re.search(r'\(comp\s*\(ref "%s"\)' % arr, text)
        if not m:
            continue
        end = close(text, m.start())
        one = text[m.start():end]
        text = text[:m.start()] + "\n\t\t".join(re.sub(r'\(value "[^"]*"\)', '(value "%s")' % OHMS, one.replace('(ref "%s")' % arr, '(ref "%s")' % r, 1), count=1)
                                               for r in members) + text[end:]
    return re.sub(r'\(ref "(RN\d+)"\)(\s*)\(pin "(\d)"\)', lambda k: '(ref "%s")%s(pin "%s")' % (BACK[k.group(1), k.group(3)][0], k.group(2), BACK[k.group(1), k.group(3)][1])
                  if (k.group(1), k.group(3)) in BACK else k.group(0), text)
