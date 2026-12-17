#!/usr/bin/env python3
"""Independent Section 4.1 Power-Pin & IC Pinout Extractor.
Cross-checks build/board_input.json, hardware/checks/netlist.net,
hardware/CostasLink-FMC.kicad_pcb, and gen/parts/*.json.
"""
import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(os.path.dirname(HERE), "project")
sys.path.insert(0, os.path.join(ROOT, "gen"))
import build_model as BM  # noqa: E402


def parse_sexpr(text):
    tokens = re.findall(r'"(?:\\.|[^"\\])*"|\(|\)|[^\s()"]+', text)
    stack = [[]]
    for tok in tokens:
        if tok == "(":
            lst = []
            stack[-1].append(lst)
            stack.append(lst)
        elif tok == ")":
            stack.pop()
        elif tok.startswith('"') and tok.endswith('"'):
            stack[-1].append(tok[1:-1].replace('\\"', '"').replace("\\\\", "\\"))
        else:
            stack[-1].append(tok)
    return stack[0][0]


def find_children(node, tag):
    return [c for c in node[1:] if isinstance(c, list) and c and c[0] == tag]


def find_child(node, tag):
    for c in node[1:]:
        if isinstance(c, list) and c and c[0] == tag:
            return c
    return None


def main():
    bi = json.load(open(os.path.join(ROOT, "build", "board_input.json")))
    parts_bi = bi["parts"] if isinstance(bi["parts"], dict) else {p["ref"]: p for p in bi["parts"]}

    # Parse KiCad netlist.net
    net_sexpr = parse_sexpr(open(os.path.join(ROOT, "hardware", "checks", "netlist.net")).read())
    comps_node = find_child(net_sexpr, "components")
    nets_node = find_child(net_sexpr, "nets")
    comp_info = {}
    for c in find_children(comps_node, "comp"):
        ref = find_child(c, "ref")[1]
        val = find_child(c, "value")[1]
        fp = find_child(c, "footprint")[1] if find_child(c, "footprint") else ""
        comp_info[ref] = {"val": val, "fp": fp}

    # Map (ref, pin) -> (net_name, pinfunction, pintype)
    netlist_pins = collections.defaultdict(dict)
    for n in find_children(nets_node, "net"):
        nname = find_child(n, "name")[1]
        for nd in find_children(n, "node"):
            ref = find_child(nd, "ref")[1]
            pin = find_child(nd, "pin")[1]
            pf = find_child(nd, "pinfunction")
            pt = find_child(nd, "pintype")
            netlist_pins[ref][pin] = (
                nname,
                pf[1] if pf else "",
                pt[1] if pt else "",
            )

    # Parse PCB footprint pad nets directly from hardware/CostasLink-FMC.kicad_pcb
    pcb_sexpr = parse_sexpr(open(os.path.join(ROOT, "hardware", "CostasLink-FMC.kicad_pcb")).read())
    pcb_pads = collections.defaultdict(lambda: collections.defaultdict(set))
    for fp in find_children(pcb_sexpr, "footprint"):
        ref = None
        for prop in find_children(fp, "property"):
            if prop[1] == "Reference":
                ref = prop[2]
                break
        if not ref:
            continue
        for pad in find_children(fp, "pad"):
            pnum = pad[1]
            net_c = find_child(pad, "net")
            nname = net_c[2] if net_c and len(net_c) >= 3 else ""
            pcb_pads[ref][pnum].add(nname)

    # Check netlist vs PCB pad net parity for all U*, Y*, T*, Q*, D*, J*
    mismatches = []
    for ref in sorted(parts_bi):
        if not re.match(r"^(U|Y|T|Q|D|J)\d+$", ref):
            continue
        nl = netlist_pins.get(ref, {})
        pp = pcb_pads.get(ref, {})
        all_pins = sorted(set(nl.keys()) | set(pp.keys()), key=lambda x: (len(x), x))
        for p in all_pins:
            nl_net = nl[p][0] if p in nl else "<NOT_IN_NETLIST>"
            if nl_net.startswith("unconnected-"):
                nl_norm = ""
            else:
                nl_norm = nl_net
            pp_nets = pp.get(p, {"<NOT_ON_PCB>"})
            if pp_nets != {nl_norm}:
                mismatches.append((ref, p, nl_net, sorted(pp_nets)))

    print("=== NETLIST vs PCB PAD MISMATCHES (U/Y/T/Q/D/J) ===")
    if not mismatches:
        print("NONE (0 mismatches across all active/connector parts)")
    else:
        for m in mismatches:
            print("  MISMATCH:", m)

    # Group U* and Y* and T* by value/part
    groups = collections.defaultdict(list)
    for ref, p in sorted(parts_bi.items(), key=lambda kv: (kv[0][0], int(re.sub(r"\D", "", kv[0]) or 0))):
        if re.match(r"^(U|Y|T|Q|D)\d+$", ref):
            groups[(p["value"], p.get("lcsc", ""), p.get("footprint", ""))].append(ref)

    print("\n=== ALL ACTIVE / OSCILLATOR / BALUN / DIODE / FET GROUPS ===")
    for (val, lcsc, fp), refs in groups.items():
        print(f"\n--- {val} | LCSC={lcsc} | FP={fp} | count={len(refs)}: {' '.join(refs)} ---")
        # Show pin table for each distinct pin->net pattern (normalizing local decoupling or showing all for power pins)
        # First print full pinout of first instance, then show power/bias/ref/EP pins across ALL instances!
        r0 = refs[0]
        nl0 = netlist_pins.get(r0, {})
        for p in sorted(nl0.keys(), key=lambda x: (int(x) if x.isdigit() else 999, x)):
            nname, pf, pt = nl0[p]
            # Collect nets across all refs in this group
            all_nets = []
            for r in refs:
                rn = netlist_pins.get(r, {}).get(p, ("<MISSING>", "", ""))[0]
                all_nets.append(f"{r}:{rn}")
            uniq_nets = sorted(set(netlist_pins.get(r, {}).get(p, ("<MISSING>", "", ""))[0] for r in refs))
            if len(uniq_nets) == 1:
                net_summary = f"ALL -> {uniq_nets[0]}"
            elif len(refs) <= 6:
                net_summary = ", ".join(all_nets)
            else:
                net_summary = f"{len(uniq_nets)} distinct ({', '.join(all_nets[:4])} ... {', '.join(all_nets[-2:])})"
            print(f"  pin {p:>3s} ({pf:<18s} / {pt:<12s}): {net_summary}")

    # Load all gen/parts/*.json and print summary
    print("\n=== GEN/PARTS/*.JSON SUMMARY ===")
    parts_dir = os.path.join(ROOT, "gen", "parts")
    for fn in sorted(os.listdir(parts_dir)):
        if not fn.endswith(".json"):
            continue
        d = json.load(open(os.path.join(parts_dir, fn)))
        print(f"  {fn:<22s}: part={d.get('part') or d.get('mpn','?')} pkg={d.get('package','?')} pins={len(d.get('pins',{}))} vdd={d.get('vdd')} iq={d.get('iq_typ_mA')}/{d.get('iq_max_mA')}")


if __name__ == "__main__":
    main()
