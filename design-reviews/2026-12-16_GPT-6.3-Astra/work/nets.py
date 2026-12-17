"""Cross-check the exported schematic netlist, board input and physical pads. Run from project/."""
import collections
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, "tools")
from sexp import parse, kid, kids, val


def get(node, name):
    return val(kid(node, name))


doc = parse(Path("hardware/checks/netlist.net").read_text())[0]
values = {get(c, "ref"): get(c, "value") for c in kids(kid(doc, "components"), "comp")}
parts = json.loads(Path("build/board_input.json").read_text())["parts"]
placed = json.loads(Path("../work/placed.json").read_text())
pins = collections.defaultdict(dict)
on = collections.defaultdict(list)
for n in kids(kid(doc, "nets"), "net"):
    name = get(n, "name")
    if name.startswith("unconnected-"):
        continue
    for c in kids(n, "node"):
        r, k = get(c, "ref"), get(c, "pin")
        assert k not in pins[r], (r, k, name)
        pins[r][k] = name
        on[name].append((r, k))


def two(ref, a, b):
    assert sorted(pins[ref].values()) == sorted([a, b]), (ref, a, b, pins[ref])
    s = values[ref].removesuffix(" DNP")
    m = re.fullmatch(r"(\d+)([RGkMunp])(\d*)", s)
    if m is None:
        raise ValueError((ref, s))
    return float(m[1] + "." + m[3]) * dict(R=1, G=1e9, k=1e3, M=1e6, u=1e-6, n=1e-9, p=1e-12)[m[2]]


def check():
    nc = errors = connected = 0
    ic = collections.defaultdict(list)
    for r, info in parts.items():
        expected = {k: v for k, v in info["pins"].items() if v}
        actual = {}
        nums = set()
        for k, n, *_ in placed[r][-1]:
            if not k:
                continue
            nums.add(k)
            if n and not n.startswith("unconnected-"):
                if k in actual:
                    assert actual[k] == n, (r, k, n, actual[k])
                actual[k] = n
        schematic = pins[r]
        value = values.get(r)
        if info["prefix"] == "RN":
            members = [f"R{int(r[2:])//10*10 + j + (4 if r[-1]=='0' else 0)}" for j in [2, 3, 0, 1]]
            schematic = {}
            for i, member in enumerate(members, 1):
                assert values[member] == "68R1"
                schematic[str(i)], schematic[str(9-i)] = pins[member]["1"], pins[member]["2"]
            value = "68R x4"
        if info["dnp"]:
            assert value.endswith(" DNP")
            value = value.removesuffix(" DNP")
        for label, table in (("PCB", actual), ("schematic", schematic)):
            if expected != table:
                print(r, label, sorted(expected.items() ^ table.items()))
                errors += 1
        if r[0] in "UY":
            ic[info["value"]].append(r)
            if nums != set(info["names"]):
                print("physical names missing/extra:", r, nums ^ set(info["names"]))
                errors += 1
            connected += len(expected)
            nc += len(nums - set(expected))
        if value != info["value"] or placed[r][0] != info["value"]:
            print("value:", r, values.get(r), placed[r][0], info["value"])
            errors += 1
    print("model refs", len(parts), "schematic-only", sorted(values.keys() - parts.keys()),
          "PCB-only", sorted(placed.keys() - parts.keys()))
    print("IC/XO", sum(map(len, ic.values())), "types", len(ic), "connected pins", connected,
          "open", nc, "errors", errors)
    print("DNP", [r for r, p in parts.items() if p["dnp"]])
    for kind, refs in ic.items():
        print(kind, " ".join(refs))
        for r in refs:
            print(r, " ".join(f"{k}:{name}={pins[r].get(k,'-')}" for k, name in parts[r]["names"].items()))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    check()
