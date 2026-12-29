#!/usr/bin/env python3
"""air_leak.py: what the power amplifier's output puts into the first receive amplifier's input over the pours and through the air, by a 3D field solve (openEMS) of the board as laid. The shield
cans are left off, and no filter outside the card helps against this, so a station that sends while it receives needs the number (sim/concept/NOTES.md, section 7).

    PY=~/.local/micromamba/envs/em/bin/python
    LIM="systemd-run --user --scope -q -p MemoryMax=8G -p MemorySwapMax=0 nice -n 19"
    $PY sim/field/air_leak.py dry                       the mesh's size, nothing solved
    $LIM $PY sim/field/air_leak.py run [--threads 6]    solve (raw results in build/chaincheck/raw)
    $PY sim/field/air_leak.py result                    air_leak.json

One window, 66 x 20 mm along the edge that both antenna jacks clamp: U770's output pin to J1300, and J1350 to U810's input pin, 56 mm apart, all eight layers, every via, every part of the two lines, both
jacks, and 6 mm of air above and below. U770's pin is driven; the other three ends stand in 50 ohm.
Not in it: the tongue that carries on between the two jacks (its planes would shadow a little), the amplifiers' own packages and bond wires, whatever the chains do further in (weaker by a stage's
gain on the one side, less sensitive by one on the other), the carrier board below, a lid or a hand above. Computed, nothing measured."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chain_check as CK                                                # noqa: E402

FM = CK.FM


class Both(CK.Win):
    """a window with two jacks on the same edge: chain_check's has one"""

    def second(self):
        return [p for n, p in sorted(self.P.items()) if p["kind"] == "coax"][1]

    def _parts(self, CSX, pec):
        return CK.Win._parts(self, CSX, pec) + self._jack(CSX, pec, self.second(), 1, 0.0)

    def _jack_lines(self, j, s, e):
        a, b = CK.Win._jack_lines(self, j, s, e), CK.Win._jack_lines(self, self.second(), s, e)
        return a[0] + b[0], a[1]


def window():
    pads = {p[0]: p[7] for p in CK.board_geom.Board(CK.PCB).items["pads"] if p[0] in ("J1300", "J1350") and p[1] == "1"}
    y_tx, y_rx = pads["J1300"][1], pads["J1350"][1]
    d = y_rx - y_tx
    rect = (-5.0, 0.0, d + 5.0, 20.0)
    B = CK.turned(rect, y_tx, tapers=2)
    parts = {}
    for sec in ("tx", "rx"):
        parts.update({r: ("E", (1e6, None, CK.farads(r))) if CK.small(r) else ("C", 1e-10) for r in CK.SECT[sec]["blocks"]})
    for r in CK.RLC:
        parts[r] = ("e" if r == "L770" else "E", tuple(float("%.4g" % v) if v else None for v in CK.rlc(r)))
    here = {(p[0], p[1]) for p in B.items["pads"]}
    parts = {r: v for r, v in parts.items() if (r, "1") in here and (r, "2") in here}
    CK.Win.keep = set(CK.SECT["tx"]["nets"]) | set(CK.SECT["rx"]["nets"])
    a, b = CK.SECT["tx"]["focus"], CK.SECT["rx"]["focus"]
    w = Both(B, "both", rect, {1: ("coax", "J1300", "B"), 2: ("pad",) + CK.SECT["tx"]["pin"], 3: ("coax", "J1350", "B"), 4: ("pad",) + CK.SECT["rx"]["pin"]},
             focus=[a, (b[0] + d, b[1], b[2] + d, b[3])], floor=None, res=(0.12, 0.2, 0.5), air=6.0, parts=parts)
    v, s = CK.LG.STRIP_TO["In1.Cu"], w.res[1]
    w.more = ([], [v - s / 6, v + s * 5 / 6])
    return w


def result():
    w = window()
    f, S, z, driven = FM.solved(w)
    names = list(w.ports)
    i = {n: names.index(n) for n in names}
    db = lambda x: 20 * np.log10(np.abs(x) + 1e-15)                     # noqa: E731
    sent, pin, jack = db(S[:, i[1], i[2]]), db(S[:, i[4], i[2]]), db(S[:, i[3], i[2]])
    out = dict(what="sim/field/air_leak.py: openEMS, the board as laid, PA's pin driven, 50 ohm at the other three ends; computed", info=json.loads(str(np.load(w.file(2))["info"])),
               ghz=[], tx_jack_over_rx_amplifier_db=[], tx_jack_over_rx_jack_db=[])
    print("GHz   from PA to TX jack   TX jack over the first amplifier's pin   over the RX jack's cable")
    for g in np.arange(4.8, 6.21, 0.1):
        k = int(np.argmin(abs(f - g * 1e9)))
        out["ghz"].append(round(float(g), 2)), out["tx_jack_over_rx_amplifier_db"].append(round(float(sent[k] - pin[k]), 1)), out["tx_jack_over_rx_jack_db"].append(round(float(sent[k] - jack[k]), 1))
        print("%.1f   %6.2f dB   %6.1f dB   %6.1f dB" % (g, sent[k], sent[k] - pin[k], sent[k] - jack[k]))
    json.dump(out, open(os.path.join(HERE, "air_leak.json"), "w"), indent=1)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "result"
    if what == "dry":
        w = window()
        i = w.run(2, dry=True)
        print(w.key(), json.dumps(i))
    elif what == "run":
        w = window()
        n = int(sys.argv[sys.argv.index("--threads") + 1]) if "--threads" in sys.argv else 6
        if not os.path.exists(w.file(2)):
            print(w.run(2, threads=n, nrts=22000), flush=True)
    else:
        result()
