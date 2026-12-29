#!/usr/bin/env python3
"""How much of the transmitter reaches the receiver along the 5.5 V supply that both drivers hang on? A bound, not a value.

    ~/.local/micromamba/envs/em/bin/python sim/aslaid/rail_leak.py [draws]              (half a minute; nothing is written)

The way: the driver's output (U760), its choke L760, the bias strip, R760, 5V5_GB_TX, the bead FB1390, 5V5_SW, the bead FB1391, 5V5_GB_RX, R810, the bias strip,
the choke L810, the first receive amplifier's output (U810). The parts are the models of devices.py. The copper between them and the capacitors' ways
to ground are not known well enough at 5 GHz, so each is drawn at random (log-uniform, 0.5 to 8 nH a strip, 0.15 to 1.2 nH a capacitor), and the WORST
of all draws and frequencies is given: a series resonance that makes things worse will be among them. Left out, and each would lower it: the pours'
capacitance to the planes, everything else that hangs on 5V5_SW, the loss of the copper.
Given as power at the receive jack that would do the same, against the power at the transmit jack: the budget (DESIGN_NOTES.md 19.3) gives the whole board
100 dB. The power amplifier has a supply of its own (8 V, U210) and joins the driver's only at the 12 V bus, behind that regulator and the 5.5 V converter."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np                                                      # noqa: E402
import devices as D                                                     # noqa: E402
import extract as X                                                     # noqa: E402

F = np.linspace(4.9e9, 6.0e9, 12)
BUDGET = 100.0


def gain_db(part, want="Plus25"):
    d = os.path.join(D.SP_DIR, part)
    fn = sorted(x for x in os.listdir(d) if x.endswith(".s2p") and want in x)[0]
    f, S = D.read_touchstone(os.path.join(d, fn))
    return 20 * np.log10(np.abs(np.interp(F, f, S[:, 1, 0].real) + 1j * np.interp(F, f, S[:, 1, 0].imag)))


def main():
    draws = int(sys.argv[1]) if sys.argv[1:] else 20000
    rng = np.random.default_rng(1)
    bom = X.board()["bom"]
    z = lambda r: np.array([D.part_z(r, bom[r][0], bom[r][2], mpn=bom[r][4])[0](f) for f in F])       # noqa: E731
    lu = lambda a, b: np.exp(rng.uniform(np.log(a), np.log(b), draws))[:, None]                      # noqa: E731
    w = 2j * np.pi * F[None, :]
    # the ladder from the driver's output to U810's: ("s", part or None) a series part with a strip, ("p", capacitors) shunts
    ladder = [("s", "L760", 0), ("p", ("C760",)), ("s", None, 1), ("p", ("C761",)), ("s", "R760", 1), ("p", ("C762", "C1390")), ("s", "FB1390", 1), ("p", ("C323", "C324")),
              ("s", "FB1391", 1), ("p", ("C1391", "C812", "C832")), ("s", "R810", 1), ("p", ("C811",)), ("s", None, 1), ("p", ("C810",)), ("s", "L810", 0)]
    # ABCD from a 25 ohm source (the driver's 50 beside the PA's 50) to a 25 ohm load (the amplifier's 50 beside the attenuator's 50)
    A, B, C_, D_ = (np.full((draws, len(F)), v, complex) for v in (1, 0, 0, 1))
    for row in ladder:
        if row[0] == "s":
            zs = (z(row[1])[None, :] if row[1] else 0) + (w * lu(0.5e-9, 8e-9) if row[2] else 0)
            A, B, C_, D_ = A, A * zs + B, C_, C_ * zs + D_
        else:
            y = sum(1 / (z(c)[None, :] + w * lu(0.15e-9, 1.2e-9)) for c in row[1])
            A, B, C_, D_ = A + B * y, B, C_ + D_ * y, D_
    v = 1 / (A + B / 25.0)                                              # the voltage at U810's output over the voltage at the driver's
    leak = 20 * np.log10(np.abs(v)) - gain_db("pma3_83mp") - gain_db("pma3_83ln")   # against the TX jack; as if at the RX jack
    worst, med = leak.max(), np.median(leak)
    k = np.unravel_index(int(np.argmax(leak)), leak.shape)
    print("rail_leak: %d draws, 4.9 to 6.0 GHz: the worst %.0f dB (at %.2f GHz), the middle one %.0f dB, against the budget's -%.0f: %s" % (
        draws, worst, F[k[1]] / 1e9, med, BUDGET, "met" if worst < -BUDGET else "FAIL"))
    return 0 if worst < -BUDGET else 1


if __name__ == "__main__":
    sys.exit(main())
