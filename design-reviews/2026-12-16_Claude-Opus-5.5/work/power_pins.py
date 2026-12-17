"""Every IC's power-like pins and the net on each, from the netlist KiCad wrote (hardware/checks/netlist.net),
grouped by part value so that identical ICs on identical rails print once."""
import re, sys, collections
s = open(sys.argv[1]).read()
comps = {}
for m in re.finditer(r'\(comp\s*\(ref "([^"]+)"\)\s*\(value "([^"]*)"\)', s):
    comps[m.group(1)] = m.group(2)
pins = collections.defaultdict(list)          # ref -> [(pin, function, type, net)]
for chunk in re.split(r'\(net\s*\(code', s.split("(nets", 1)[1])[1:]:
    nm = re.search(r'\(name "([^"]*)"\)', chunk)
    net = nm.group(1)
    for nd in re.finditer(r'\(node\s*\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)\s*(?:\(pinfunction "([^"]*)"\)\s*)?\(pintype "([^"]+)"\)', chunk):
        pins[nd.group(1)].append((nd.group(2), nd.group(3) or "", nd.group(4), net))
PW = re.compile(r'^(V|AV|DV|PV|LV)[A-Z0-9_+\-]*$|VCC|VDD|VEE|VSS|VIN|VOUT|VIO|VREF|VBAT|VS[+\-]?$|^V[+\-]$|BIAS|VCP|VLOGIC|VL$|VA$|VB$|VCCA|VCCB|DRVDD|AVDD|DVDD|SUPPLY|VPOS|VNEG|VSUP|^IN$|^OUT$|^EN$|PGOOD|^PG$', re.I)
groups = collections.defaultdict(list)
for ref in sorted(pins, key=lambda r: (re.sub(r'\d', '', r), int(re.sub(r'\D', '', r) or 0))):
    if not re.match(r'^(U|Q)\d', ref):
        continue
    rows = sorted(set((p, f, t, n) for p, f, t, n in pins[ref] if t in ("power_in", "power_out") or PW.search(f)),
                  key=lambda x: (x[3], x[1]))
    key = (comps.get(ref, "?"), tuple((f, t, n) for p, f, t, n in rows))
    groups[key].append(ref)
for (val, rows), refs in sorted(groups.items(), key=lambda kv: kv[0][0]):
    print("%s  [%s]" % (val, " ".join(refs)))
    byname = collections.defaultdict(list)
    for f, t, n in rows:
        byname[(f, t)].append(n)
    for (f, t), ns in byname.items():
        print("    %-14s %-10s %s" % (f, t, ", ".join(sorted(set(ns)))))
