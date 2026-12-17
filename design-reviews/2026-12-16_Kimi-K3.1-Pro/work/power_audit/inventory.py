#!/usr/bin/env python3
"""Read-only netlist/model/part-file inventory for the rev-B power audit."""
import collections
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2] / "project"
OUT = pathlib.Path(__file__).resolve().parent
model = json.loads((ROOT / "build/model.json").read_text())
text = (ROOT / "hardware/checks/netlist.net").read_text()
netlist = {}
for block in text.split("\n\t\t(net\n")[1:]:
    mn = re.search(r'\(name "([^"]*)"\)', block)
    if not mn:
        continue
    name = mn.group(1)
    nodes = re.findall(r'\(node\s+\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)(?:\s+\(pinfunction "([^"]*)"\))?\s+\(pintype "([^"]+)"\)', block)
    netlist[name] = [(r, p, f, t) for r, p, f, t in nodes]

# Compare only IC/oscillator nodes, since unconnected model pins can legitimately differ.
icrefs = {r for r in model["parts"] if r.startswith(("U", "Y"))}
model_nodes = {(r, p): n for n, nodes in model["nets"].items() for r, p in nodes if r in icrefs}
net_nodes = {(r, p): n for n, nodes in netlist.items() for r, p, f, t in nodes if r in icrefs}
diffs = []
for rp in sorted(model_nodes.keys() | net_nodes.keys()):
    if model_nodes.get(rp) != net_nodes.get(rp):
        diffs.append((rp, model_nodes.get(rp), net_nodes.get(rp)))

parts = {}
for f in (ROOT / "gen/parts").glob("*.json"):
    d = json.loads(f.read_text())
    parts[d["key"]] = d
by_value = collections.defaultdict(list)
for k, d in parts.items():
    by_value[d["value"]].append(k)
# Fixed-voltage variants inherit tps7a20.
by_value["TPS7A2018"].append("tps7a20")

records = []
for ref, p in model["parts"].items():
    if ref not in icrefs:
        continue
    keys = by_value.get(p["type"], [])
    key = keys[0] if keys else ("Y690" if ref == "Y690" else None)
    d = parts.get(key)
    conns = {pin: net_nodes.get((ref, pin)) for pin in p["pins"]}
    records.append({"ref": ref, "type": p["type"], "key": key, "datasheet": d and d["datasheet"],
                    "pins_model": p["pins"], "connections": conns,
                    "declared": d and d["pins"], "supplies": d and d.get("supplies", {})})

(OUT / "inventory.json").write_text(json.dumps({"records": records, "rails": model["rails"]}, indent=1))
with (OUT / "power_pins.tsv").open("w") as f:
    f.write("ref\ttype\tpart_file\tpin\tdatasheet_name\tkind\tnet\n")
    for rec in records:
        if rec["declared"] is None:
            for pin, net in rec["connections"].items():
                f.write(f'{rec["ref"]}\t{rec["type"]}\tMISSING_FILE\t{pin}\t?\t?\t{net}\n')
            continue
        for pin in rec["declared"]:
            if pin["kind"] == "pwr" or re.search(r'REF|BIAS|NOISE_FILT|VCM|VOCM|SW|BST', pin["name"], re.I):
                f.write(f'{rec["ref"]}\t{rec["type"]}\t{rec["key"]}.json\t{pin["num"]}\t{pin["name"]}\t{pin["kind"]}\t{rec["connections"].get(str(pin["num"]))}\n')
with (OUT / "netlist_diffs.txt").open("w") as f:
    f.write(f"IC/oscillator model nodes: {len(model_nodes)}; netlist nodes: {len(net_nodes)}; differences: {len(diffs)}\n")
    for d in diffs:
        f.write(repr(d) + "\n")
print(f"{len(records)} ICs/oscillators; {len({r['type'] for r in records})} values; {len(diffs)} model/netlist IC-node differences")
print("Part files absent:", [(r['ref'], r['type']) for r in records if not r['declared']])
print("Outputs: work/power_audit/{inventory.json,power_pins.tsv,netlist_diffs.txt}")
