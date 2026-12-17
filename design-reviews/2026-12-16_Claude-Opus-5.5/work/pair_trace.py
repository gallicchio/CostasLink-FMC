"""Follow each pin of the analog pairs through series parts (R, C, L, FB) to the next chip's pins, by pin function."""
import sys, re
sys.argv = ["x", "../../hardware/checks/netlist.net"]
exec(open("work/nets.py").read().split("if __name__")[0])
FN = {}
for net, nodes in NET.items():
    for r, p, f in nodes:
        FN[(r, p)] = f
def reach(ref, pin, depth=0, seen=None):
    """chip pins reached from (ref, pin) through two-pin series parts"""
    seen = seen or set()
    net = PIN[ref][pin]
    if net in seen or net == "GND":
        return []
    seen.add(net)
    out = []
    for r, p, f in NET[net]:
        if (r, p) == (ref, pin):
            continue
        if re.match(r'^(R|C|L|FB)\d', r) and len(PIN[r]) == 2 and depth < 3:
            other = [q for q in PIN[r] if q != p][0]
            out += [("%s(%s)" % (r, VAL[r]),) + x for x in reach(r, other, depth + 1, seen)]
        elif re.match(r'^(U|J|T)\d', r):
            out.append(("%s.%s %s" % (r, p, f),))
    return out
for ref in sys.argv[1:] or []:
    pass
CHIPS = {"U500": ("RFOUTA", "RFOUTB"), "U520": ("RFOUTA", "RFOUTB"), "U850": ("LO", "IP", "IN", "QP", "QN", "IB", "QB"),
         "U860": ("IN", "OUT", "FB"), "U870": ("IN", "OUT", "FB"), "U740": ("LO", "IBB", "IBBN", "QBB", "QBBN", "VOUT")}
for ref, keys in CHIPS.items():
    print("==", ref, VAL[ref])
    for p in sorted(PIN[ref], key=lambda x: int(x) if x.isdigit() else 0):
        f = FN.get((ref, p), "")
        if any(k.lower() in f.lower() for k in keys):
            for path in reach(ref, p) or [("(nothing)",)]:
                print("   %-14s %-14s -> %s" % (f, PIN[ref][p], " -> ".join(path)))
