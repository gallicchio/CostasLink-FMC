#!/usr/bin/env python3
"""The edge each reference clock reaches the clock buffer's input with (CDCLVD1204, U640), before and after the
change of 2026-11-27 (gen/blocks2.py clocks(); DESIGN_NOTES.md 17.8).

    python3 sim/clk_edge.py            prints the table, writes sim/clk_edge_result.json

The buffer's sheet asks an LVCMOS input for an edge of 1.5 V/ns or more, 20 to 80 % (its electrical characteristics,
"Input edge rate"), high level Vth + 0.1 V to VCC, low level 0 V to Vth - 0.1 V, 2.5 pF of input.

  before  the oscillator (a 3.3 V HCMOS output, its sheet's rise time into 15 pF) into 1 kohm, 1 kohm to ground, the
          divided clock down the line, 10 nF, the pin with 10 kohm to VAC_REF.
  after   the oscillator into a 74LVC1G17 beside it; the buffer through 124 ohm into the line; at the pin 10 nF and
          68.1 ohm to VAC_REF (the line's end).

Also printed: the pin's voltage on the first edge after the clock has stood still, when the 10 nF holds the line's
resting level and the whole step lands on one side of VAC_REF, at the corners (VAC_REF 1.1 to 1.35 V, the 3.3 V rail
+-5 %, the driver's output 10 to 30 ohm), against the pin's -0.2 V to VCC + 0.2 V (VCC 2.5 V). This is what sets the
two resistors: 68.1 ohm at the driver and 100 ohm at the pin (1.75 Vpp, a faster edge) would reach 3.3 V and -0.85 V.

The half circuit in the frequency domain, as sim/tx_line.py: a source step with a 10 to 90 % rise time behind a source
resistance, ABCD of the series resistor, the line (7.1 ps/mm, lossless, 62 ohm: a 0.10 mm stripline on In2 or In5,
0.2 mm of FR-4 to a plane on each side) and the load. The coupling capacitor is left out (its corner is under 100 kHz).

Taken from the sheets: the oscillators' rise times (5 ns max the VCXO, 8 ns max the TCXO; 2 ns is used as a typical
part's, an assumption), the buffer's 2.5 pF. Assumed: the oscillators' output resistance, 100 ohm (8 ns into 15 pF is
240 ohm if the output alone sets it); the 74LVC1G17's, 20 ohm, and its edge, 1.0 ns 10 to 90 % (its sheet gives
neither; both are typical of the family at 3.3 V). Line lengths: the routed board's (build/trialX5), 25 mm from the
transmit reference's switch and 60 mm from the VCXO. Not a field solve: the point is the factor between the two.

Then "as laid" (2026-12-09, DESIGN_NOTES.md S4): the routed board's two lines segment by segment, read from the board
in hardware/ (or ASLAID_PCB) since 2026-12-10 (walk(), laid()), each layer's impedance and delay, a via's capacitance
at each change, the 10 nF, and the driver from TI's IBIS model of the 74LVC1G17-Q1 (datasheets/ibis/sn74lvc1g17q1.ibs,
from TI's SCEM558.zip; vendor files stay out of git) at its typical, slow and fast corners. The gate, in
tools/final_checks.py: with the board's 124 ohm every corner at least the sheet's differential-input edge rate,
0.75 V/ns, and the first edge after a rest within the pin's limits.
"""
import collections
import heapq
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "aslaid"))
import geom as G                                                        # noqa: E402
PS_MM, Z0 = 7.1, 62.0
C_PIN = 2.5e-12
VDD = 3.3
NEED = 1.5                        # V/ns
R_DRV, R_END = 124.0, 68.1        # the driver's series resistor and the end resistor to VAC_REF (gen/blocks2.py)

N, DT = 1 << 16, 2e-12
t = np.arange(N) * DT
f = np.fft.rfftfreq(N, DT)
w = 2 * np.pi * f
T0 = 10e-9


def line(mm):
    th = w * mm * PS_MM * 1e-12
    return np.cos(th), 1j * Z0 * np.sin(th), 1j * np.sin(th) / Z0, np.cos(th)


def series(z):
    one = np.ones_like(w, dtype=complex)
    return one, z * one, 0 * one, one


def shunt(z):
    one = np.ones_like(w, dtype=complex)
    return one, 0 * one, one / z, one


def chain(*ms):
    a, b, c, d = ms[0]
    for (a2, b2, c2, d2) in ms[1:]:
        a, b, c, d = a * a2 + b * c2, a * b2 + b * d2, c * a2 + d * c2, c * b2 + d * d2
    return a, b, c, d


def edge(tr_ns, r_src, parts, r_end):
    """The pin's voltage for a step of VDD with a 10 to 90 % rise of tr_ns behind r_src, through `parts` into
    r_end in parallel with the pin's capacitance: (swing in V, 20 to 80 % rate in V/ns)."""
    with np.errstate(divide="ignore", invalid="ignore"):
        zc = np.where(w > 0, 1.0 / (1j * w * C_PIN + 1e-30), 1e30)
    zl = 1.0 / (1.0 / r_end + 1.0 / zc)
    a, b, c, d = chain(series(r_src), *parts)
    h = zl / (a * zl + b)
    tau = tr_ns * 1e-9 / 2.2
    src = np.where(t >= T0, VDD * (1.0 - np.exp(-(t - T0) / tau)), 0.0)
    y = np.fft.irfft(np.fft.rfft(src) * h, N)
    k0, k1 = int(T0 / DT), int((T0 + 100e-9) / DT)
    final = y[k1 - 200:k1].mean()
    k20 = k0 + int(np.argmax(y[k0:k1] >= 0.2 * final))
    k80 = k0 + int(np.argmax(y[k0:k1] >= 0.8 * final))
    return float(final), float(0.6 * final / ((k80 - k20) * DT * 1e9))


def main():
    rows = []
    for name, mm, tr_max in (("the transmit reference (TCXO)", 25.0, 8.0), ("the VCXO", 60.0, 5.0)):
        for tr, what in ((2.0, "a typical part, 2 ns assumed"), (tr_max, "the sheet's maximum, %.0f ns" % tr_max)):
            sw, rate = edge(tr, 100.0, [series(1000.0), shunt(1000.0), line(mm)], 10e3)
            rows.append(dict(clock=name, circuit="before: 1k/1k at the oscillator, %.0f mm of line" % mm,
                             oscillator_edge=what, swing_V=round(sw, 2), rate_V_per_ns=round(rate, 2)))
        sw, rate = edge(1.0, 20.0, [series(R_DRV), line(mm)], R_END)
        rows.append(dict(clock=name, circuit="after: 74LVC1G17, %.0f ohm, %.0f mm of line, %.1f ohm to VAC_REF" % (R_DRV, mm, R_END),
                         oscillator_edge="any (the buffer's own 1.0 ns, assumed)", swing_V=round(sw, 2),
                         rate_V_per_ns=round(rate, 2)))
    print("%-30s %-62s %-40s %7s %10s" % ("clock", "circuit", "the oscillator's edge", "swing", "20-80 %"))
    for r in rows:
        print("%-30s %-62s %-40s %5.2f V %6.2f V/ns%s" % (r["clock"], r["circuit"], r["oscillator_edge"], r["swing_V"],
                                                          r["rate_V_per_ns"], "" if r["rate_V_per_ns"] >= NEED else
                                                          "   (%.0f %% of the %.1f V/ns asked)" % (100 * r["rate_V_per_ns"] / NEED, NEED)))
    # the first edge after a rest
    first = []
    for (rd, re_) in ((R_DRV, R_END), (68.1, 100.0)):
        hi = max(vac + v * re_ / (re_ + rd + ro) for vac in (1.1, 1.35) for v in (3.135, 3.465) for ro in (10.0, 30.0))
        lo = min(vac - v * re_ / (re_ + rd + ro) for vac in (1.1, 1.35) for v in (3.135, 3.465) for ro in (10.0, 30.0))
        first.append(dict(r_driver=rd, r_end=re_, highest_V=round(hi, 2), lowest_V=round(lo, 2), allowed=[-0.2, 2.7]))
        print("the first edge after a rest, %.1f ohm at the driver and %.1f at the pin: %.2f V to %.2f V at the pin "
              "(allowed -0.2 to 2.7)%s" % (rd, re_, lo, hi, "" if (lo >= -0.2 and hi <= 2.7) else "   OUTSIDE"))
    laid_rows, laid_lines = as_laid()
    json.dump(dict(rows=rows, first_edge=first, model=dict(z0=Z0, ps_per_mm=PS_MM, c_pin_pf=C_PIN * 1e12, vdd=VDD, asked_V_per_ns=NEED,
                                         assumed=dict(oscillator_rout=100.0, lvc_rout=20.0, lvc_edge_ns=1.0)),
                   as_laid=laid_rows, board=os.path.relpath(G.PCB, os.path.dirname(HERE)), lines_as_laid=laid_lines),
              open(os.path.join(HERE, "clk_edge_result.json"), "w"), indent=1)


# ---- S4 (2026-12-09): the routed board's lines and TI's own model of the driver --------------------------------------
#
# The lines as laid, read from the routed board (the board in hardware/, or ASLAID_PCB): each line from the driver's
# 124 ohm to the 10 nF, then its tail from the 10 nF to the buffer's pin (the 68.1 ohm stands within 1.5 mm of the pin),
# walked through the net's copper the shortest way, as runs of one layer and width, a via where the layer changes.
# (2026-12-10: these had been typed in from the fan header's route, 665d382, and carried through two routes from
# scratch; on build/capF8 CLK0_LINE ran 8 mm on In2 with a via more.)
CLOCKS = (("the transmit reference (U665, CLK0_LINE)", "CLK0_LINE", "CLKIN0_P"),
          ("the VCXO (U615, CLK1_LINE)", "CLK1_LINE", "CLKIN1_P"))


def walk(B, net, start, end):
    """Net's copper from pad `start` ("R6400.2") to pad `end` the shortest way: [(layer, width, mm, via before)]."""
    segs = [sg for sg in B["seg"] if sg[6] == net]
    adj, ends = collections.defaultdict(list), []

    def key(L, x, y):
        return (L, round(x, 3), round(y, 3))
    for x0, y0, x1, y1, wd, L, _ in segs:
        a, b = key(L, x0, y0), key(L, x1, y1)
        d = math.hypot(x1 - x0, y1 - y0)
        adj[a].append((b, d, ("seg", L, round(wd, 3))))
        adj[b].append((a, d, ("seg", L, round(wd, 3))))
        ends += [(a, x0, y0), (b, x1, y1)]
    for j, v in enumerate(vv for vv in B["via"] if vv[4] == net):
        for k, x, y in ends:
            if math.hypot(x - v[0], y - v[1]) <= v[2] / 2:
                adj[("via", j)].append((k, 0.0, ("via",)))
                adj[k].append((("via", j), 0.0, ("via",)))
    for p in B["pad"]:
        if p["net"] != net:
            continue
        sx, sy = (p["sy"], p["sx"]) if round(p["ang"]) % 180 == 90 else (p["sx"], p["sy"])
        cx, cy = p["x"] + p.get("ox", 0.0), p["y"] + p.get("oy", 0.0)
        pn = ("pad", p["ref"] + "." + p["num"])
        for k, x, y in ends:
            on_layer = k[0] in p["layers"] or "*.Cu" in p["layers"]
            if on_layer and abs(x - cx) <= sx / 2 + 1e-3 and abs(y - cy) <= sy / 2 + 1e-3:
                adj[pn].append((k, 0.0, ("pad",)))
                adj[k].append((pn, 0.0, ("pad",)))
    src, dst = ("pad", start), ("pad", end)
    dist, prev, q, n = {src: 0.0}, {}, [(0.0, 0, src)], 0
    while q:
        d, _, u = heapq.heappop(q)
        if u == dst:
            break
        if d > dist.get(u, 1e9):
            continue
        for v, dd, e in adj[u]:
            if d + dd < dist.get(v, 1e9):
                dist[v], prev[v] = d + dd, (u, e)
                n += 1
                heapq.heappush(q, (d + dd, n, v))
    if dst not in prev:
        raise SystemExit("clk_edge: FAIL: %s not joined from %s to %s in the copper" % (net, start, end))
    steps, u = [], dst
    while u != src:
        steps.append((prev[u][0], u, prev[u][1]))
        u = prev[u][0]
    runs, via = [], False
    for p, u, e in reversed(steps):
        if e[0] == "via":
            via = True
        elif e[0] == "seg":
            d = math.hypot(u[1] - p[1], u[2] - p[2])
            if runs and not via and runs[-1][:2] == [e[1], e[2]]:
                runs[-1][2] += d
            else:
                runs.append([e[1], e[2], d, via and bool(runs)])
            via = False
    return [(L, wd, round(mm, 2), v) for L, wd, mm, v in runs]


def laid(pcb=None):
    """{clock: dict(line=..., tail=...)} from the routed board."""
    B = G.load(pcb or G.PCB)
    out = {}
    for name, line_net, pin_net in CLOCKS:
        on = collections.defaultdict(list)
        for p in B["pad"]:
            if p["net"] in (line_net, pin_net):
                on[(p["net"], p["ref"][0])].append(p["ref"] + "." + p["num"])
        r_drv, = on[(line_net, "R")]
        c_line, = on[(line_net, "C")]
        c_pin, = on[(pin_net, "C")]
        u_pin, = on[(pin_net, "U")]
        out[name] = dict(line=walk(B, line_net, r_drv, c_line), tail=walk(B, pin_net, c_pin, u_pin),
                         pads=[r_drv, c_line, c_pin, u_pin])
    return out


# Each kind of line: Z0 (ohm) and delay (ps/mm). Outer layers from sim/xsec.py (0.2104 mm of 7628 to the plane, the
# solder mask, the ground fill beside at the board's 0.20 mm on the back and 0.25 mm on the top); inner, the 0.10 mm
# stripline above (0.2 mm of FR-4 to a plane each side).
LINES = {("B.Cu", 0.10): (72.0, 6.01), ("F.Cu", 0.10): (74.8, 6.02), ("F.Cu", 0.15): (67.1, 6.03),
         ("In2.Cu", 0.10): (Z0, PS_MM), ("In5.Cu", 0.10): (Z0, PS_MM)}
C_VIA = 0.3e-12                   # each layer change, a through via in 1.6 mm (assumed; 0.2 to 0.5 pF is usual)
C_COUPLE, L_COUPLE = 10e-9, 0.5e-9
# The 74LVC1G17-Q1 from TI's IBIS model (SCEM558, sn74lvc1g17q1.ibs, model LVC1G17_OUT_33; kept in datasheets/ibis/,
# not in git): its [Ramp] 20 to 80 % into 500 ohm, typical / slow / fast; its output resistance from the pull-up and
# pull-down tables at 10 to 40 mA; C_comp at the pin. The slow corner's ramp was taken at 3.0 V and is applied here at
# the rail's 3.3 V (pessimistic: the 3.3 V rails are LDOs).
CORNERS = (("typical", 0.396, 13.0, 9.41e-12), ("slow", 0.596, 18.0, 12.6e-12), ("fast", 0.266, 9.0, 5.86e-12))
NEED_DIFF = 0.75                  # V/ns: the sheet's edge rate for its differential input


def tline(z, ps_mm, mm):
    th = w * mm * ps_mm * 1e-12
    return np.cos(th), 1j * z * np.sin(th), 1j * np.sin(th) / z, np.cos(th)


def laid_edge(spec, corner, r_drv=R_DRV, r_end=R_END, vdd=VDD):
    """The pin's waveform for one rising step of the driver: (swing V, 20-80 % V/ns, overshoot %, worst dip in the
    20-80 % span in mV)."""
    _, t2080, r_out, c_comp = corner
    parts = [shunt_c(c_comp), series(r_drv)]
    for L, wd, mm, via in spec["line"]:
        if via:
            parts.append(shunt_c(C_VIA))
        parts.append(tline(*LINES[(L, wd)], mm))
    with np.errstate(divide="ignore", invalid="ignore"):
        zcap = np.where(w > 0, 1.0 / (1j * w * C_COUPLE + 1e-30) + 1j * w * L_COUPLE, 1e30)
    parts.append(series(zcap))
    for L, wd, mm, via in spec["tail"]:
        if via:
            parts.append(shunt_c(C_VIA))
        parts.append(tline(*LINES[(L, wd)], mm))
    with np.errstate(divide="ignore", invalid="ignore"):
        zc = np.where(w > 0, 1.0 / (1j * w * C_PIN + 1e-30), 1e30)
    zl = 1.0 / (1.0 / r_end + 1.0 / zc)
    a, b, c, d = chain(series(r_out), *parts)
    h = zl / (a * zl + b)
    # the driver: a linear ramp with the model's 20 to 80 % time, behind its output resistance
    t_full = t2080 * 1e-9 / 0.6
    src = vdd * np.clip((t - T0) / t_full, 0.0, 1.0)
    y = np.fft.irfft(np.fft.rfft(src) * h, N)
    # judged from the level before the step (the transform is periodic, and through the coupling capacitor the
    # waveform's mean is zero), over the first 30 ns (the capacitor's corner is under 300 kHz)
    k0, k1 = int(T0 / DT), int((T0 + 30e-9) / DT)
    seg = y[k0:k1] - y[k0 - 500:k0 - 50].mean()
    top = float(seg[int(8e-9 / DT):int(20e-9 / DT)].mean())
    k20 = int(np.argmax(seg >= 0.2 * top))
    k80 = int(np.argmax(seg >= 0.8 * top))
    rate = 0.6 * top / ((k80 - k20) * DT * 1e9)
    run = np.maximum.accumulate(seg[k20:k80 + 1])
    dip = float((run - seg[k20:k80 + 1]).max())
    return top, rate, 100.0 * (float(seg.max()) / top - 1.0), dip * 1e3


def shunt_c(cap):
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.where(w > 0, 1.0 / (1j * w * cap + 1e-30), 1e30)
    return shunt(z)


def first_edge(r_drv, r_end, r_outs=(9.0, 18.0)):
    """The pin's extremes on the first edge after a rest (VAC_REF 1.1 to 1.35 V, the rail +-5 %)."""
    hi = max(vac + v * r_end / (r_end + r_drv + ro) for vac in (1.1, 1.35) for v in (3.135, 3.465) for ro in r_outs)
    lo = min(vac - v * r_end / (r_end + r_drv + ro) for vac in (1.1, 1.35) for v in (3.135, 3.465) for ro in r_outs)
    return lo, hi


def as_laid():
    """The two lines as laid on the routed board, at the IBIS model's corners, and the gate: with the board's 124 ohm
    every corner's edge at least the 0.75 V/ns the sheet asks of the differential input it is driven as (S4), and the
    first edge after a rest within the pin's limits."""
    lines = laid()
    print("\nAs laid (%s, read from the copper), the driver from TI's IBIS model; the sheet asks 1.5 V/ns of a 2.5 V "
          "LVCMOS input and 0.75 V/ns of a differential one" % os.path.relpath(G.PCB, os.path.dirname(HERE)))
    for name, spec in lines.items():
        for part in ("line", "tail"):
            runs = ", ".join("%s%s %.2f %.1f" % ("via, " if v else "", L.replace(".Cu", ""), wd, mm)
                             for L, wd, mm, v in spec[part])
            print("  %-42s %-4s %5.1f mm: %s" % (name, part, sum(r[2] for r in spec[part]), runs))
    out, bad = [], []
    for r_drv in (R_DRV, 100.0):
        lo, hi = first_edge(r_drv, R_END)
        print("  %.0f ohm at the driver, %.1f ohm at the pin; first edge after a rest %.2f to %.2f V (allowed -0.2 to 2.7)%s"
              % (r_drv, R_END, lo, hi, "" if lo >= -0.2 and hi <= 2.7 else "   OUTSIDE"))
        if r_drv == R_DRV and not (lo >= -0.2 and hi <= 2.7):
            bad.append("the first edge after a rest reaches %.2f to %.2f V" % (lo, hi))
        for name, spec in lines.items():
            for corner in CORNERS:
                sw, rate, ov, dip = laid_edge(spec, corner, r_drv=r_drv)
                print("    %-42s %-8s %.2f V  %.2f V/ns  overshoot %4.1f %%  dip %3.0f mV%s" % (
                    name, corner[0], sw, rate, ov, dip,
                    "" if rate >= NEED else "   (%.0f %% of 1.5)" % (100 * rate / NEED)))
                out.append(dict(clock=name, corner=corner[0], r_driver=r_drv, r_end=R_END, swing_V=round(sw, 3),
                                rate_V_per_ns=round(rate, 2), overshoot_pct=round(ov, 1), dip_mV=round(dip, 1),
                                first_edge_V=[round(lo, 2), round(hi, 2)]))
                if r_drv == R_DRV and rate < NEED_DIFF:
                    bad.append("%s at the %s corner %.2f V/ns" % (name, corner[0], rate))
    slow = min(r["rate_V_per_ns"] for r in out if r["r_driver"] == R_DRV)
    print("clk_edge: %d lines as laid; the slowest edge %.2f V/ns against the %.2f the differential input asks%s"
          % (len(lines), slow, NEED_DIFF, (": FAIL: " + "; ".join(bad)) if bad else ", met"))
    return out, {name: dict(line=[list(r) for r in spec["line"]], tail=[list(r) for r in spec["tail"]],
                            pads=spec["pads"]) for name, spec in lines.items()}


if __name__ == "__main__":
    main()
