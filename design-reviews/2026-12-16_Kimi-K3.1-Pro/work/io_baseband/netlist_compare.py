#!/usr/bin/env python3
"""Compare every model pin to the exported KiCad netlist, read-only."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "project"
model = json.loads((ROOT / "build/model.json").read_text())["parts"]
text = (ROOT / "hardware/checks/netlist.net").read_text()


def blocks(marker):
    pos = 0
    while True:
        start = text.find(marker, pos)
        if start < 0:
            return
        depth = 0
        quoted = escaped = False
        for i in range(start, len(text)):
            c = text[i]
            if escaped:
                escaped = False
                continue
            if c == "\\" and quoted:
                escaped = True
            elif c == '"':
                quoted = not quoted
            elif not quoted:
                if c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                    if depth == 0:
                        yield text[start:i+1]
                        pos = i + 1
                        break
        else:
            raise ValueError("unterminated block")


nodes = {}
for block in blocks("\n\t\t(net\n"):
    m = re.search(r'\(\s*name\s+"([^"]*)"\)', block)
    if not m:
        continue
    name = m.group(1).lstrip("/")
    for ref, pin in re.findall(r'\(\s*node\s+\(ref\s+"([^"]+)"\)\s+\(pin\s+"([^"]+)"', block):
        nodes[(ref, pin)] = name
components = {}
for block in blocks("\n\t\t(comp\n"):
    ref = re.search(r'\(\s*ref\s+"([^"]+)"\)', block).group(1)
    val = re.search(r'\(\s*value\s+"([^"]*)"\)', block).group(1)
    components[ref] = val

errors = []
for ref, part in model.items():
    if ref not in components:
        errors.append(f"{ref}: absent from exported netlist")
        continue
    expected_value = part["value"] + (" DNP" if part.get("dnp") else "")
    if components[ref] != expected_value:
        errors.append(f"{ref}: value {expected_value!r} model vs {components[ref]!r} netlist")
    for pin, net in part["pins"].items():
        got = nodes.get((ref, pin))
        if net is None:
            if got is not None and not got.startswith("unconnected-"):
                errors.append(f"{ref}.{pin}: model open, netlist {got}")
        elif got != net:
            errors.append(f"{ref}.{pin}: model {net}, netlist {got}")
extra = sorted(set(components) - set(model))
if extra:
    errors.append(f"components only in netlist: {extra}")
print(f"Compared {len(model)} model components and {len(nodes)} exported pin nodes")
if errors:
    print(f"MISMATCHES: {len(errors)}")
    print("\n".join(errors))
    raise SystemExit(1)
print("PASS: every model component value and every model pin matches the exported netlist")
