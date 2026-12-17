"""Check singles and combined population without modifying the design or its BOM."""
import json
import sys
from itertools import combinations
from math import pi
from pathlib import Path

import numpy as np

from nets import parts, pins, two

sys.path.insert(0, "gen")
import build_model as bm

options = [r for r, p in sorted(parts.items()) if p["dnp"]]
assert options == ["C775", "C860", "C861", "C862", "C870", "C871", "C872"]
for fitted in [(), *combinations(options, 1), tuple(options)]:
    model = bm.build()
    for r in fitted:
        assert model.parts[r].dnp
        model.parts[r].dnp = False
    errors = [f for f in model.check(bm.STATES) if f[0] == "error"]
    print("population", fitted, len(bm.STATES), "states, errors", errors)
    assert not errors

assert abs(two("C775", "TX_P_OUT", "GND") - .3e-12) < 1e-16
assert pins["U770"]["8"] == "TX_P_OUT"
for b, a in [(860, "I"), (870, "Q")]:
    hi, lo = "DEM_"+a+"HI", "DEM_"+a+"LO"
    m, p = a+"_INN", a+"_INP"
    op, om = a+"_AMPP", a+"_AMPN"
    ci = [two("C"+str(b+i), *path) for i, path in enumerate([(m, op), (p, om), (hi, lo)])]
    ri = two(f"R{b}", lo, m)
    rf = two(f"R{b+2}", m, op)
    rs = two(f"R{b+7}", hi+"_S", hi) + 25.
    assert ri == two(f"R{b+1}", hi, p) and rf == two(f"R{b+3}", p, om)
    assert rs == two(f"R{b+8}", lo+"_S", lo)+25.
    # Lumped external network, ideal FDA: IN+ = IN- = vi, OUT+ = -OUT- = vo (AC).
    # Unknowns hi,lo,vi,vo; finite f response of the IC and the long line are NOT included.
    def h(f, mask, src):
        s = 2j*pi*f
        ym, yp, yd = (s*c*((mask >> i) & 1) for i, c in enumerate(ci))
        ym += 1/rf
        yp += 1/rf
        g = 1/ri
        M = [[1/rs+g+yd, -yd, -g, 0], [-yd, 1/rs+g+yd, -g, 0],
             [-g, 0, g+yp, yp], [0, -g, g+ym, -ym]]
        return 2*np.linalg.solve(M, [src[0]/rs, src[1]/rs, 0, 0])[3]
    for mask in (0, 1, 2, 4, 3, 7):
        names = [f"C{b+i}" for i in range(3) if mask & (1 << i)]
        print(a, names, "f/MHz, diff gain, relative dB, degrees, common->diff V/V (mag)")
        for f in (250e6, 400e6):
            x = h(f, mask, (.5, -.5))
            print("%.0f %.4f %.3f %.2f %.3f" % (f/1e6, abs(x), 20*np.log10(abs(x)*((ri+rs)/rf)),
                                                 np.angle(x, deg=True), abs(h(f, mask, (1, 1)))))

if "--rf" not in sys.argv:
    sys.exit()

sys.path.insert(0, "sim/aslaid")
import match_search as match

ca, d = match.CA, match.D
original = json.loads(Path("sim/aslaid/out/cascade.json").read_text())
grid = ca.F_ALL
core = (grid >= 4.9e9) & (grid <= 6e9)
print("launch", ca.launch_block()[1])
assert d.passive_file("GJM1555C1HR30WB01D")
for name in ["tx", "rx"]:
    for fit in ([False, True] if name == "tx" else [False]):
        ovr = {"C775": ("0p3", "GJM1555C1HR30WB01D")} if fit else {}
        _, band, wide, gain = match.score(name, ovr)
        at = np.argmin(np.where(core, gain-match.floor(name), np.inf))
        print(name, ovr, "4.9-6.0 min/max, vs floor, where/GHz, wide, gain at 5/5.2/5.5/5.8/6",
              *(round(x, 3) for x in (gain[core].min(), gain[core].max(), band, grid[at]/1e9,
                                      wide, *gain[np.isin(grid/1e9, [5, 5.2, 5.5, 5.8, 6])])))
        if not fit:
            print("max dB difference vs checked-in cascade", np.max(abs(gain-original[name]["aslaid"])))

# Same as-laid board, but vary assumed phases, holding reflection magnitudes constant.
tx, _ = ca.tx_aslaid()
rx, load, _ = ca.rx_aslaid()
for label, circ, port in (("RX", rx, "RXANT"), ("TX", tx, "TXANT")):
    gamma = np.array([circ.drive_port(f, port)[circ.ports[port][0]]-1 for f in grid[core]])
    rl = -20*np.log10(abs(gamma))
    print(label, "looking into whole card, small signal RL min dB, GHz, at 5.8", round(rl.min(), 2),
          grid[core][rl.argmin()]/1e9, round(rl[grid[core] == 5.8e9][0], 2))
for name, circ, fn in [("tx", tx, lambda: ca.tx_gain(tx)), ("rx", rx, lambda: ca.rx_gain(rx, load))]:
    original_els = circ.els[:]
    k, = [j for j, (nodes, fun) in enumerate(original_els) if fun is ca.DSA]
    nodes = original_els[k][0]
    def phase_model(f):
        z = np.eye(2)
        y = 50*ca.DSA(f)
        s = np.linalg.solve(z+y, z-y)
        s[0, 0] *= np.exp(1j*phase)
        s[1, 1] *= np.exp(1j*phase)
        assert np.linalg.norm(s, 2) < 1
        return ca.C.s2y(s)
    ca.F_ALL = np.array([5.2e9, 5.8e9])
    gains = []
    for phase in np.arange(8)*pi/4:
        circ.els[k] = (nodes, phase_model)
        gains.append(fn())
    print(name, "DSA phase sensitivity (5.2,5.8 GHz), nominal/min/max dB", *np.round(
          [gains[0], np.min(gains, axis=0), np.max(gains, axis=0)], 2))
    circ.els[:] = original_els
    ca.F_ALL = grid
