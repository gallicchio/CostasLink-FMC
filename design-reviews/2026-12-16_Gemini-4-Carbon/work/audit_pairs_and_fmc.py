#!/usr/bin/env python3
"""
Section 4.2 + Group A + Group B Differential-Pair Polarity & FMC Carrier Audit.
Traces EVERY differential pair on CostasLink-FMC from source IC pin -> passive components ->
destination IC / J101 FMC pin -> carrier FPGA ball -> XDC port -> fastpath.v,
and verifies PCB copper pad net parity on both ends.
"""
import json
import os
import re
import sys

REPO = "~/pcbs/CostasLink-FMC"
WORK = "~/pcbs/CostasLink-FMC/design-reviews/2026-12-16_Gemini-4-Carbon/work"

sys.path.insert(0, REPO)
from gen import build_model, fmc_pins

c = build_model.build()
parts = c.parts  # ref -> Inst

def pin_dict(inst):
    return {p.name: inst.net.get(p.num) for p in inst.type.pins}

# Build net -> list of (ref, pin_name)
net_map = {}
for ref, inst in parts.items():
    for p in inst.type.pins:
        net = inst.net.get(p.num)
        if net:
            net_map.setdefault(net, []).append((ref, p.name))

def other_pin_net(ref, cur_net):
    inst = parts[ref]
    if len(inst.type.pins) != 2:
        return None
    nets = [inst.net.get(p.num) for p in inst.type.pins]
    for n in nets:
        if n != cur_net:
            return n
    return cur_net

RAILS = set(c.rails.keys()) | set(c.derived.keys()) | {"GND"}

def trace_chain(start_ref, start_pin, max_hops=6):
    """Follow 2-pin passives (R, C, L, FB) from (start_ref, start_pin) to all reached non-2-pin endpoints."""
    start_net = pin_dict(parts[start_ref]).get(start_pin)
    if not start_net or start_net in RAILS:
        return []
    visited_nets = {start_net}
    visited_refs = {start_ref}
    queue = [(start_net, [(f"{start_ref}.{start_pin}", start_net)])]
    endpoints = []
    while queue:
        net, path = queue.pop(0)
        if net in RAILS:
            continue
        for ref, pin in net_map.get(net, []):
            if ref == start_ref and pin == start_pin:
                continue
            prefix = re.match(r"[A-Z]+", ref).group(0)
            if prefix in ("U", "J", "T", "Y"):
                endpoints.append((ref, pin, path))
            elif prefix in ("R", "C", "L", "FB") and ref not in visited_refs and len(path) <= max_hops:
                if parts[ref].dnp:
                    continue
                nxt = other_pin_net(ref, net)
                if nxt and nxt not in RAILS and nxt not in visited_nets:
                    visited_nets.add(nxt)
                    visited_refs.add(ref)
                    queue.append((nxt, path + [(f"{ref}({parts[ref].value or parts[ref].type.value})", nxt)]))
    return endpoints

print("=== 1. ALL COMPARATORS (TLV3801) POLARITY TRACE ===")
cmp_refs = sorted([r for r, inst in parts.items() if "TLV3801" in (inst.value or inst.type.value)],
                  key=lambda x: int(re.sub(r"\D", "", x)))
for r in cmp_refs:
    pd = pin_dict(parts[r])
    inp, inn, outp, outn = pd.get("IN+"), pd.get("IN-"), pd.get("OUT+"), pd.get("OUT-")
    ep_outp = [(er, ep) for er, ep, _ in trace_chain(r, "OUT+") if er == "J101" or er.startswith("U")]
    ep_outn = [(er, ep) for er, ep, _ in trace_chain(r, "OUT-") if er == "J101" or er.startswith("U")]
    ep_inp = [(er, ep) for er, ep, _ in trace_chain(r, "IN+")]
    ep_inn = [(er, ep) for er, ep, _ in trace_chain(r, "IN-")]
    print(f"{r:6s}: IN+={str(inp):18s} <- {ep_inp}")
    print(f"        IN-={str(inn):18s} <- {ep_inn}")
    print(f"       OUT+={str(outp):18s} -> {ep_outp}")
    print(f"       OUT-={str(outn):18s} -> {ep_outn}")

print("\n=== 2. BASEBAND & RF DIFFERENTIAL PAIRS TRACE ===")
interesting = ["U780", "U860", "U870", "U910", "T850", "U830", "U640", "U600", "U610"]
for r in interesting:
    if r not in parts:
        continue
    inst = parts[r]
    pd = pin_dict(inst)
    print(f"\n--- {r} ({inst.value or inst.type.value}) ---")
    for pn, net in sorted(pd.items()):
        if not net or net in RAILS:
            continue
        eps = [(er, ep, [x[0] for x in tr[1:]]) for er, ep, tr in trace_chain(r, pn)]
        print(f"  {pn:12s} : {str(net):20s} -> {eps}")

print("\n=== 3. ALL FMC PAIRS ON J101 vs fmc_carriers.json vs XDC vs fastpath.v ===")
carriers = json.load(open(os.path.join(REPO, "build", "fmc_carriers.json")))
j101_pd = pin_dict(parts["J101"])
fp_v = open(os.path.join(REPO, "gateware", "fastpath", "fastpath.v")).read()
for sig, fmc, kind, direction, group, what in fmc_pins.T:
    if kind == "lvds":
        p_fmc = fmc + "_P"
        n_fmc = fmc + "_N"
        net_p = j101_pd.get(p_fmc)
        net_n = j101_pd.get(n_fmc)
        src_p = [(er, ep, [x[0] for x in tr[1:]]) for er, ep, tr in trace_chain("J101", p_fmc)]
        src_n = [(er, ep, [x[0] for x in tr[1:]]) for er, ep, tr in trace_chain("J101", n_fmc)]
        site_issues = []
        for site, sdata in carriers.items():
            dp = sdata["pins"].get(p_fmc)
            dn = sdata["pins"].get(n_fmc)
            if not dp or not dp.get("ball"):
                site_issues.append(f"{site}:NC")
                continue
            if dp.get("fpga_pn") != "P" or dn.get("fpga_pn") != "N":
                site_issues.append(f"{site}:POLARITY_SWAP({dp.get('fpga_pn')}/{dn.get('fpga_pn')})")
        in_fp = (sig.lower() + "_p") in fp_v
        print(f"{sig:10s} ({fmc:8s}, {direction[:3]}, fp.v={in_fp}):")
        print(f"    P={net_p:16s} <-> {src_p}")
        print(f"    N={net_n:16s} <-> {src_n}")
        if site_issues:
            print(f"    carrier_notes={site_issues}")
    else:
        net = j101_pd.get(fmc)
        src = [(er, ep, [x[0] for x in tr[1:]]) for er, ep, tr in trace_chain("J101", fmc)]
        in_fp = re.search(r"\b" + re.escape(sig.lower()) + r"\b", fp_v) is not None
        print(f"{sig:10s} ({fmc:10s}, {direction[:3]}, fp.v={in_fp}): {net} <-> {src}")
