#!/usr/bin/env python3
"""Read-only KiCad netlist query for the independent RF audit."""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "project"
NETLIST = Path(os.environ.get("RF_AUDIT_NETLIST", ROOT / "hardware/checks/netlist.net"))


def parse(text):
    tokens = re.findall(r'"(?:\\.|[^"\\])*"|\(|\)|[^\s()]+', text)
    def one(i):
        if tokens[i] == "(":
            out = []
            i += 1
            while tokens[i] != ")":
                value, i = one(i)
                out.append(value)
            return out, i + 1
        token = tokens[i]
        if token.startswith('"'):
            return json.loads(token), i + 1
        return token, i + 1
    tree, end = one(0)
    assert end == len(tokens), (end, len(tokens))
    return tree


def children(tree, name):
    return [x for x in tree if isinstance(x, list) and x and x[0] == name]


def child(tree, name):
    values = children(tree, name)
    return values[0] if values else None


def value(tree, name, default=None):
    item = child(tree, name)
    return item[1] if item and len(item) > 1 else default


def load():
    tree = parse(NETLIST.read_text())
    comps = {}
    for comp in children(child(tree, "components"), "comp"):
        ref = value(comp, "ref")
        props = {value(p, "name"): value(p, "value") for p in children(comp, "property")}
        fields = {value(f, "name"): (f[2] if len(f) > 2 else "") for f in children(child(comp, "fields") or [], "field")}
        comps[ref] = {"ref": ref, "value": value(comp, "value"), "footprint": value(comp, "footprint"),
                      "properties": props, "fields": fields}
    nets = {}
    for net in children(child(tree, "nets"), "net"):
        name = value(net, "name")
        for node in children(net, "node"):
            ref, pin = value(node, "ref"), value(node, "pin")
            comps.setdefault(ref, {}).setdefault("pins", {})[pin] = {
                "net": name, "function": value(node, "pinfunction", ""), "type": value(node, "pintype", "")}
    return comps


def main():
    comps = load()
    refs = sys.argv[1:] or sorted(comps)
    for ref in refs:
        if ref.startswith("net:"):
            wanted = ref[4:]
            print(f"\nNET {wanted}")
            for r, c in sorted(comps.items()):
                for pin, data in sorted(c.get("pins", {}).items()):
                    if data["net"] == wanted:
                        print(f"  {r}.{pin} {data['function']:<24} {c.get('value')}")
            continue
        matches = [r for r in sorted(comps) if r == ref or (ref.endswith("*") and r.startswith(ref[:-1]))]
        for r in matches:
            c = comps[r]
            print(f"\n{r} | {c.get('value')} | {c.get('footprint')} | " +
                  ", ".join(f"{k}={v}" for k, v in {**c.get('fields', {}), **c.get('properties', {})}.items()
                            if k in ("LCSC", "MPN", "Manufacturer", "Sheetname", "DNP") and v))
            for pin, data in sorted(c.get("pins", {}).items(), key=lambda x: (len(x[0]), x[0])):
                print(f"  {pin:>4} {data['function']:<24} {data['net']}")


if __name__ == "__main__":
    main()
