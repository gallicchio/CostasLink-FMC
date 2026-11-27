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

The couplings as the routed board has them (hardware/, 2026-11-27, read with the neighbours script of the session;
lengths and gaps in DESIGN_NOTES.md 17.12). ASSUMED: the mutual capacitance of two 0.10 mm striplines 0.2 mm apart
on In2 is 0.010 pF/mm and at 0.10 mm apart 0.015 pF/mm (a tenth of the line's own 0.12 pF/mm: an order of
magnitude, not a field solve), and a via 0.2 to 0.3 mm from a track 0.005 pF.
"""
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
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
    rows = [
        row("a track 6 mm alongside at 0.2 mm (what the 6.8 nF's node would see at its worst; as routed it has none)", "LF", 0.060e-12,
            "LF_RX: 5.6 mm on the back, no neighbour within 0.35 mm"),
        row("MAST_RX_EN, 6.5 mm alongside at 0.20 mm (a level that is set once)", "TUNE", 0.065e-12, "TUNE_RX: 15 mm on In2"),
        row("INT_SUM and INT_REF, 5.3 mm alongside at 0.10 to 0.20 mm (the analog loop's integrator: slow)", "TUNE", 0.065e-12, "TUNE_RX"),
        row("SCLK's via 0.26 mm from the track (SPI's clock)", "TUNE", 0.005e-12, "TUNE_RX"),
        row("REF_TX, 1.0 mm alongside at 0.22 mm (the 10 or 25 MHz reference)", "CP", 0.010e-12, "CP_TX: 12 mm on In2, 7 mm on the back"),
        row("a logic track 6 mm alongside at 0.2 mm, were one routed there", "CP", 0.060e-12, "either CP node"),
    ]
    print("%-6s %-100s %8s %10s %12s %12s" % ("node", "neighbour", "Cc", "3.3 V edge", "30 mV ripple", "3.3 V clock"))
    print("%-6s %-100s %8s %10s %12s %12s" % ("", "", "pF", "phase", "at 1.5 MHz", "at 25 MHz"))
    for r in rows:
        print("%-6s %-100s %8.3f %8.2f deg %8.0f dBc %8.0f dBc" % (r["node"], r["neighbour"][:100], r["cc_pF"], r["edge_phase_deg"],
                                                               r["ripple_30mV_1p5MHz_dBc"], r["clock_3V3_25MHz_dBc"]))
    json.dump(dict(rows=rows, filter=dict(C1=C1, C2=C2, C3=C3, R2=R2, R3=R3), icp=ICP, n=N, kvco_hz_per_v=KV,
                   assumed="mutual capacitance 0.010 pF/mm at 0.2 mm, 0.015 pF/mm at 0.10 mm, a via 0.005 pF"),
              open(os.path.join(HERE, "loop_filter_pickup_result.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
