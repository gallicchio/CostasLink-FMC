"""The netlist as dictionaries: net -> [(ref, pin, function)], ref -> {pin: net}, ref -> value. Run: trace a net
outwards through series parts (L, R, FB) until a named rail: python3 work/nets.py NET [NET...]"""
import re, sys, collections
s = open(sys.argv[1] if sys.argv[1].endswith(".net") else "../../hardware/checks/netlist.net").read()
VAL = {m.group(1): m.group(2) for m in re.finditer(r'\(comp\s*\(ref "([^"]+)"\)\s*\(value "([^"]*)"\)', s)}
NET = collections.defaultdict(list); PIN = collections.defaultdict(dict)
for chunk in re.split(r'\(net\s*\(code', s.split("(nets", 1)[1])[1:]:
    net = re.search(r'\(name "([^"]*)"\)', chunk).group(1)
    for nd in re.finditer(r'\(node\s*\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)\s*(?:\(pinfunction "([^"]*)"\)\s*)?', chunk):
        NET[net].append((nd.group(1), nd.group(2), nd.group(3) or "")); PIN[nd.group(1)][nd.group(2)] = net
def show(net, depth=0, seen=None):
    seen = seen or set(); seen.add(net)
    print("  " * depth + "%s: %s" % (net, ", ".join("%s.%s%s(%s)" % (r, p, ":" + f if f else "", VAL.get(r, "")) for r, p, f in NET[net])))
    if depth > 3: return
    for r, p, f in NET[net]:
        if re.match(r'^(L|R|FB)\d', r) and len(PIN[r]) == 2:
            other = [n for q, n in PIN[r].items() if q != p][0]
            if other not in seen and other != "GND":
                show(other, depth + 1, seen)
if __name__ == "__main__":
    for n in sys.argv[1:]:
        if not n.endswith(".net"): show(n)
