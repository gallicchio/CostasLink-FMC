#!/usr/bin/env python3
"""Every 50 ohm net laid at its width on the top (build/routeB10, 2026-12-02: a part anchored against RX_DEM's line
made the router lay 6 mm of it at its 0.1 mm fallback; the receive chain lost 1.3 dB and no gate but the chains'
cascade, already failing for another reason, said so).

    python3 tools/rf_width.py [board.kicad_pcb]        default the project's board

Fails (exit 1) on any track of a net in gen/netclass.py RF_NETS on F.Cu narrower than RF_W less 0.01 mm and longer
than NECK mm (a neck into a fine-pitch pin is short). The inner layers' runs are 0.15 mm by design (post_fixups 6b).
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
sys.path.insert(0, HERE)
import board_info as BI                                                 # noqa: E402
from netclass import RF_NETS, RF_W                                      # noqa: E402
from sexp import parse, kids, kid, val, num                             # noqa: E402

NECK = 0.6
# laid as coupled pairs, at the pair's geometry (tools/pair_check.py judges them): the LOs, the balun's legs, the
# demodulator's inputs, the synthesizers' outputs
PAIRED = re.compile(r"(_[PN]$|^DEM_RF[PN]$|^BAL_\d$|^RFA_[PN]_)")
# by design narrower: a detector's input behind its pick-off (1 kohm) or its 47 nF; the detector reads a level, and
# the line's match is not in the chain's
BY_DESIGN = {"RXDET_IN", "TX_TAP_B", "U790_HI", "U840_HI"}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    doc = parse(open(args[0] if args else BI.PCB, encoding="utf-8").read())[0]
    names = {}
    for n in kids(doc, "net"):
        if len(n) > 2:
            names[str(n[1])] = str(n[2]).strip('"')
    bad = {}
    for s in kids(doc, "segment"):
        net = val(kid(s, "net"))
        net = names.get(str(net), str(net)).strip('"')
        if net not in RF_NETS or val(kid(s, "layer")).strip('"') != "F.Cu":
            continue
        w = num(kid(s, "width"), 1)
        x0, y0 = num(kid(s, "start"), 1), num(kid(s, "start"), 2)
        x1, y1 = num(kid(s, "end"), 1), num(kid(s, "end"), 2)
        ln = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        if w < RF_W - 0.01 and ln > NECK:
            bad.setdefault(net, []).append((ln, w))
    fail = {n: v for n, v in bad.items() if not PAIRED.search(n) and n not in BY_DESIGN}
    for net, v in sorted(bad.items()):
        tag = "FAIL" if net in fail else "    "
        print("%s %-12s %.1f mm on F.Cu narrower than %.2f mm (%s)%s" % (
            tag, net, sum(l for l, w in v), RF_W, ", ".join("%.1f mm at %.2f" % t for t in v[:4]),
            "" if net in fail else ("  [a pair]" if PAIRED.search(net) else "  [a detector's input, by design]")))
    print("rf_width: %d single-ended 50 ohm nets with runs on the top narrower than their %.2f mm (%d pairs and "
          "detector inputs narrower by design)" % (len(fail), RF_W, len(bad) - len(fail)))
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
