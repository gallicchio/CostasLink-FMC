#!/usr/bin/env python3
"""What a neighbour's edge or ripple does to a synthesizer's LO through each node of its loop filter, with the loop
closed: is a long track at that node a worry? (Jason, 2026-11-27: "Is 6mm uncomfortably far for the receive
synthesizer's loop-filter capacitor?"; DESIGN_NOTES.md 17.12.)

    python3 sim/loop_filter_pickup.py          prints the table, writes sim/loop_filter_pickup_result.json

The filter (gen/blocks2.py synth(), both MAX2871s; rev A's values):

    CP_OUT --+--------+------ 2 kohm ----+---- TUNE pin
             |        |                  |
           390 pF   820 ohm            160 pF
             |        |                  |
            gnd      LF (node)          gnd
                      |
                    6.8 nF
                      |
                     gnd

A neighbour's track couples into one node through a small capacitance Cc. The node's voltage reaches TUNE through the
filter; the VCO turns it into frequency (100 MHz/V, the sheet's typical); the loop (2.56 mA charge pump, N = 232,
as sim/lock/carrier_loop.py has it) pulls it back inside its bandwidth. Reported for each node and neighbour:

  - a 3.3 V logic edge (1 ns): the LO's largest phase step, degrees;
  - a steady ripple of 30 mV at 1.5 MHz (a switcher's on a logic rail, taken large): the spur it makes, dBc;
  - a 3.3 V clock at 25 MHz: the spur, dBc.

The couplings as the routed board has them: hardware/checks/loop_pickup.json, which tools/loop_pickup.py writes from
the board in hardware/ (every other net's track within 0.5 mm of each node, its length and closest gap; the release
run makes it). Until 2026-12-09 this script carried the board of 2026-11-27's couplings, typed in, through four routes
from scratch. Two 0.10 mm tracks' mutual capacitance against their gap is SOLVED on this stack (sim/pair_xsec.py's
section, 2026-12-09: CPERMM below; between In2's or In5's two planes it falls off exponentially, 0.030 pF/mm at 0.1 mm
and 0.00003 at 1.0 mm; on the outer layers more slowly). Until then an assumed 0.010 pF/mm at 0.2 mm, 0.015 at 0.1 was
used: half the truth at 0.1 mm, five times it at 0.5. Across In4 and In5 (no plane between) the outer layers' table is
used, an approximation. Each neighbour is classed by its name: the synthesizer's own quiet nodes
and rail, a quiet analog net (gen/netclass.py's; its steps are millivolts), a DAC's held level (the carrier trims:
they move only when written), a supply (its ripple is what matters), a clock (its spur), or a logic line (its
edges). Pads and vias are counted as well as tracks (tools/loop_pickup.py).
"""
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
import netclass as NC  # noqa: E402  (the router's classes: the quiet analog nets)


# two 0.10 mm tracks' mutual capacitance, pF/mm, by gap (mm): sim/pair_xsec.py's _section, one track at 1 V
CPERMM = {"inner": [(0.10, 0.02953), (0.20, 0.01251), (0.30, 0.00571), (0.40, 0.00264), (0.50, 0.00123), (0.70, 0.00026),
                    (1.00, 0.00003)],
          "outer": [(0.10, 0.03277), (0.20, 0.01603), (0.30, 0.00909), (0.40, 0.00547), (0.50, 0.00342), (0.70, 0.00149),
                    (1.00, 0.00055)]}
# the gate: no logic line may step either synthesizer's LO by more than this at each of its edges (the 5 x 5 grid's
# corner is 2.8 steps out: 0.5 degree moves it 0.025 of a step)
EDGE_LIMIT_DEG = 0.5


def cpermm(gap, layer="In2.Cu"):
    """Two 0.10 mm tracks' mutual capacitance, pF/mm, `gap` mm apart on this layer (log-interpolated in the table)."""
    t = CPERMM["inner" if layer in ("In2.Cu", "In5.Cu") else "outer"]
    g = min(max(gap, t[0][0]), t[-1][0])
    for (g0, c0), (g1, c1) in zip(t, t[1:]):
        if g0 <= g <= g1:
            return float(np.exp(np.log(c0) + (np.log(c1) - np.log(c0)) * (g - g0) / (g1 - g0)))
    return t[-1][1]


def kind(net, side):
    """What a neighbour of the TX or RX synthesizer's filter is, by its name."""
    if re.match(r"^(NF|BF|CP|LF|TUNE|RSET|REG)_%s$" % side, net) or net == "3V3_PLL_" + side:
        return "the synthesizer's own quiet node or rail"
    if NC.is_quiet(net):
        # (the VCXO's control from the DAC, the thresholds, the ADC's inputs: steps of millivolts, not 3.3 V edges;
        # the router lets them stand near a loop node, gen/netclass.near_loop_ok)
        return "a quiet analog net: millivolt steps"
    if NC.is_held(net):
        # (the modulator's carrier trims: a DAC's level, which moves only when the DAC is written, by its codes)
        return "a DAC's held level: steps of its codes when written"
    if re.match(r"^(\d+V\d|N\d+V|VADJ|12V|3P3V|5V|3V|2V|1V|8V)", net):
        return "a supply: its ripple"
    if re.match(r"^(REF_|REFIN|REFOUT|TCXO|VCXO_OUT|CLK|ADC_DCO|.*_CLK)", net):
        return "a clock: its spur"
    return "a logic or signal line: its edges"
C1, C2, C3, R2, R3 = 390e-12, 6.8e-9, 160e-12, 820.0, 2000.0
ICP, N = 2.5569e-3, 232
KV = 100e6                                   # Hz/V

NT, DT = 1 << 20, 0.25e-9
t = np.arange(NT) * DT
f = np.fft.rfftfreq(NT, DT)
s = 2j * np.pi * np.maximum(f, 1e-3)


def tune_fast(node, cc):
    """V(TUNE)/V(aggressor) with the loop closed, for a coupling of cc into `node` ('CP', 'LF' or 'TUNE'). Nodal
    equations at CP (a), LF (b), TUNE (t), solved by elimination; the charge pump's current out of CP is
    ICP/(2 pi) * phase/N, and the phase is 2 pi KV V(TUNE) / s. main() checks it against the 3 x 3 matrix."""
    g2, g3 = 1 / R2, 1 / R3
    loop = ICP * KV / (N * s)
    k = {"CP": 0, "LF": 1, "TUNE": 2}[node]
    ya = s * C1 + g2 + g3 + (s * cc if k == 0 else 0)
    yb = g2 + s * C2 + (s * cc if k == 1 else 0)
    yt = g3 + s * C3 + (s * cc if k == 2 else 0)
    b = [s * cc if k == j else 0 * s for j in range(3)]
    # row 2 (LF): vb = (b1 + g2 va) / yb ; row 3 (TUNE): vt = (b2 + g3 va) / yt
    # row 1 (CP): ya va - g2 vb + (-g3 + loop) vt = b0
    den = ya - g2 * g2 / yb + (-g3 + loop) * g3 / yt
    va = (b[0] + g2 * b[1] / yb - (-g3 + loop) * b[2] / yt) / den
    return (b[2] + g3 * va) / yt


def row(what, node, cc, note):
    h = tune_fast(node, cc)
    # a 3.3 V edge of 1 ns: TUNE's voltage, the LO's frequency and phase after it
    tau = 1e-9 / 2.2
    edge = 3.3 * (1 - np.exp(-np.maximum(t - 1e-6, 0) / tau)) * (t >= 1e-6)
    vt = np.fft.irfft(np.fft.rfft(edge) * h, NT)
    ph = 360.0 * KV * np.cumsum(vt) * DT                        # degrees
    k = int(200e-6 / DT)
    step = float(np.abs(ph[:k]).max())

    def spur(volts_peak, fm):
        hv = abs(np.interp(fm, f, np.abs(h))) * volts_peak      # peak volts at TUNE
        beta = KV * hv / fm
        return 20 * np.log10(max(beta / 2, 1e-12))
    return dict(node=node, neighbour=what, cc_pF=round(cc * 1e12, 3), note=note, edge_phase_deg=round(step, 2),
                edge_tune_uV=round(float(np.abs(vt[:k]).max()) * 1e6, 1),
                ripple_30mV_1p5MHz_dBc=round(float(spur(0.030, 1.5e6)), 0), clock_3V3_25MHz_dBc=round(float(spur(3.3 * 2 / np.pi, 25e6)), 0))


def main():
    # check the closed form against the matrix at a few frequencies
    h1 = tune_fast("LF", 0.06e-12)
    idx = [10, 1000, 100000, len(s) - 5]
    g2, g3 = 1 / R2, 1 / R3
    for i in idx:
        si = s[i]
        loop = ICP * KV / (N * si)
        A = np.array([[si * C1 + g2 + g3, -g2, -g3 + loop], [-g2, g2 + si * C2 + si * 0.06e-12, 0], [-g3, 0, g3 + si * C3]], dtype=complex)
        v = np.linalg.solve(A, np.array([0, si * 0.06e-12, 0], dtype=complex))[2]
        assert abs(v - h1[i]) <= 1e-6 * abs(v) + 1e-18, (i, v, h1[i])
    meas = json.load(open(os.path.join(ROOT, "hardware", "checks", "loop_pickup.json")))
    rows = []
    for m in meas["rows"]:
        node = re.match(r"^(CP|LF|TUNE)_(TX|RX)$", m["net"])
        if not node:
            continue                                        # the other quiet nodes are not this loop filter's
        cc = m["mm"] * cpermm(m["closest_mm"], m["layer"]) * 1e-12
        rows.append(row("%s, %.1f mm alongside at %.2f mm on %s (%s)" % (m["neighbour"], m["mm"], m["closest_mm"],
                                                                        m["layer"], kind(m["neighbour"], node.group(2))),
                        node.group(1), cc, "%s, as routed" % m["net"]))
    # for scale: the worst a logic line could do, were one laid along a node
    for nd in ("CP", "LF"):
        rows.append(row("a logic track 6 mm alongside at 0.2 mm, were one routed there (for scale)", nd, 0.060e-12,
                        "either synthesizer"))
    print("%-6s %-100s %8s %10s %12s %12s" % ("node", "neighbour", "Cc", "3.3 V edge", "30 mV ripple", "3.3 V clock"))
    print("%-6s %-100s %8s %10s %12s %12s" % ("", "", "pF", "phase", "at 1.5 MHz", "at 25 MHz"))
    for r in rows:
        print("%-6s %-100s %8.3f %8.2f deg %8.0f dBc %8.0f dBc" % (r["node"], r["neighbour"][:100], r["cc_pF"], r["edge_phase_deg"],
                                                               r["ripple_30mV_1p5MHz_dBc"], r["clock_3V3_25MHz_dBc"]))
    # the gate: every logic line as routed (the rows for scale are not the board)
    over = [r for r in rows if "its edges" in r["neighbour"] and "as routed" in r["note"]
            and r["edge_phase_deg"] > EDGE_LIMIT_DEG]
    for r in over:
        print("OVER  %s at %s: %.2f deg at each edge, over %.1f" % (r["neighbour"].split(",")[0], r["note"].split(",")[0],
                                                                  r["edge_phase_deg"], EDGE_LIMIT_DEG))
    print("loop_filter_pickup: %d logic lines beside the synthesizers' loop filters as routed, %d over %.1f deg at an edge"
          % (sum(1 for r in rows if "its edges" in r["neighbour"] and "as routed" in r["note"]), len(over), EDGE_LIMIT_DEG))
    json.dump(dict(rows=rows, filter=dict(C1=C1, C2=C2, C3=C3, R2=R2, R3=R3), icp=ICP, n=N, kvco_hz_per_v=KV,
                   couplings="hardware/checks/loop_pickup.json (tools/loop_pickup.py)", cpermm_solved=CPERMM,
                   edge_limit_deg=EDGE_LIMIT_DEG, over=[r["neighbour"] for r in over]),
              open(os.path.join(HERE, "loop_filter_pickup_result.json"), "w"), indent=1)
    return 1 if over else 0


if __name__ == "__main__":
    raise SystemExit(main())
