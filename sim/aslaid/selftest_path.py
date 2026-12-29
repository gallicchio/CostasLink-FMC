#!/usr/bin/env python3
"""The three taps of the RF chains on the copper as laid: what the self-test path loses from the transmitter to the receiver, and how far each log detector stands under what it measures.

    ~/.local/micromamba/envs/em/bin/python sim/aslaid/selftest_path.py        (a minute)

Each tap is 1 kohm from a 50 ohm line: -26 dB into 50 ohm, by a sum. On the board the resistor's own capacitance (0.02 to 0.05 pF for an 0402, by maker and by land; 0.03 pF passes as much as
1 kohm does at 5.3 GHz) lets more through, and the tracks behind it are lines of their own. The bring-up program (gateware/bringup/sw/clfmc.py: DET_DB) and the simulated board
(gateware/bringup/sim/board.h) take their numbers from here. Until 2026-12-29 both had the receive detector on the line itself, so the guard of the receive attenuator would have let 20 dB too much
through on a real board, and no test could see it: program and model shared the mistake.
Computed; the switches by their maker's S-parameters, the detector by its sheet's input at 5.8 GHz (110 ohm and 0.05 pF)."""
import json
import math
import os
import sys

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import cascade as K                                          # noqa: E402
import circuit as CC                                         # noqa: E402
import devices as D                                          # noqa: E402
import numpy as np                                           # noqa: E402
P, X, CH = K.P, K.X, K.K
FREQS = (5.0e9, 5.25e9, 5.5e9, 5.8e9, 6.0e9)
SWITCH = os.path.join(K.ROOT, "datasheets", "rf", "sparams", "sky13370", "SKY13370_Vctrl_3000mV_RFC_J%d_25C.s3p")
z_res = CC.z_res


def s3p(path):
    """the 3-port's admittance against frequency; ports: common, J1, J2"""
    F, S, row = [], [], []
    for l in open(path):
        l = l.split("!")[0].strip()
        if l and l[0] == "#":
            assert l.upper().split()[1:4] == ["HZ", "S", "DB"], l
        elif l:
            row += [float(x) for x in l.split()]
            if len(row) == 19:
                v = np.array(row[1:]).reshape(9, 2)
                F.append(row[0]), S.append((10 ** (v[:, 0] / 20) * np.exp(1j * np.radians(v[:, 1]))).reshape(3, 3))
                row = []
    F, S, one = np.array(F), np.array(S), np.eye(3)

    def Y(f):
        s = np.array([[np.interp(f, F, S[:, i, j].real) + 1j * np.interp(f, F, S[:, i, j].imag) for j in range(3)] for i in range(3)])
        return np.linalg.solve(one + s, one - s) / 50
    return Y


def db(x):
    return 20 * math.log10(abs(x))


def resistors(cp):
    z = lambda R, esl=0.3e-9, c=None: z_res(R, esl, cp)      # noqa: E731
    for m in (D, X, K, CH, P, CC):
        if hasattr(m, "z_res"):
            m.z_res = z


def circuit(nets):
    K.clip_launches()
    c = CC.Circuit()
    return c, X.extract(c, nets, supply_node=lambda n, x, y, r: P.plane_node(c, n, x, y, r))


def transmit(tap_to):
    """TX_OUT with its jack and its tap, U780 on the detector (J1) or on the self-test line (J2, and U1680 on to R801)"""
    nets = ["TX_OUT", "TX_ANT", "TX_TAP", "TX_TAP_B"]
    c, info = circuit(nets + (["TXDET_SW", "TXDET_IN", "U790_HI"] if tap_to == "detector" else ["ST_SW", "ST_LINE", "INJ_ST", "INJ_C", "INJ_LINE", "RX_IN", "RX_ANT"]))
    p = info["pad"]
    c.port("PA", p["C773.2"])
    K.jack(c, "TX", K.line_start(info, "J1300"))
    c.port("off", "off")
    if tap_to == "detector":
        c.block((p["U780.2"], p["U780.6"], "off"), s3p(SWITCH % 1))
        c.z2(p["U790.1"], "0", CH.AD8317_IN)
        return lambda f: (lambda V: db(V[c.ports["TX"][0]] / V[p["U790.1"]]))(c.drive_port(f, "PA"))
    c.block((p["U780.2"], "off", p["U780.4"]), s3p(SWITCH % 2))
    c.block((p["U1680.2"], p["U1680.6"], "off2"), s3p(SWITCH % 1))
    c.port("off2", "off2")
    c.port("LNA", p["U810.2"])
    K.jack(c, "RX", K.line_start(info, "J1350"))
    return lambda f: db(c.s21(f, "PA", "TX")) - db(c.s21(f, "PA", "LNA")) + db(c.s21(f, "RX", "LNA"))      # from the TX jack to what would have to come in at the RX jack


def closed(u1680):
    """The same way with U780 turned to the detector, and U1680 still on the self-test's line or turned to the tone's: what the transmitter leaks into its own receiver while a link runs, where no filter
    outside the card can help. The branches that are not laid out here end in 50 ohm."""
    c, info = circuit(["TX_OUT", "TX_ANT", "TX_TAP", "TX_TAP_B", "ST_SW", "ST_LINE", "INJ_ST", "INJ_C", "INJ_LINE", "RX_IN", "RX_ANT"])
    p = info["pad"]
    c.port("PA", p["C773.2"])
    K.jack(c, "TX", K.line_start(info, "J1300"))
    c.port("off", "off"), c.port("off2", "off2")
    c.block((p["U780.2"], "off", p["U780.4"]), s3p(SWITCH % 1))
    c.block((p["U1680.2"], p["U1680.6"], "off2"), s3p(SWITCH % (1 if u1680 == "line" else 2)))
    c.port("LNA", p["U810.2"])
    K.jack(c, "RX", K.line_start(info, "J1350"))
    return lambda f: db(c.s21(f, "PA", "TX")) - db(c.s21(f, "PA", "LNA")) + db(c.s21(f, "RX", "LNA"))


def receive():
    c, load, info = K.rx_aslaid()
    p = info["pad"]

    def f_(f):
        V, av = c.drive_port(f, "RXANT"), 10 * math.log10(4 / (8 * 50) / 1e-3)
        level = lambda n: 10 * math.log10(abs(V[p[n]]) ** 2 / 100 / 1e-3) - av           # noqa: E731
        return 10 * math.log10(c.gain_to(f, "RXANT", load, D.ADL5380_RDIFF)) - level("U840.1"), level("R836.1") - level("U840.1")
    return f_


def main():
    out = {}
    print("dB at %s GHz" % ", ".join("%.2f" % (f / 1e9) for f in FREQS))
    for cp in (0.02e-12, 0.03e-12, 0.05e-12, 0.06e-12):
        resistors(cp)
        rows = {"self-test, TX jack to RX jack": [transmit("self-test")(f) for f in FREQS], "transmit detector under the TX jack": [transmit("detector")(f) for f in FREQS],
                "closed by U780 alone": [closed("line")(f) for f in FREQS], "closed by U780 and U1680": [closed("tone")(f) for f in FREQS]}
        r = [receive()(f) for f in FREQS]
        rows["receive detector under the demodulator's power"], rows["receive detector under its line"] = [x[0] for x in r], [x[1] for x in r]
        for n, v in rows.items():
            print("   resistors of %.2f pF: %-48s %s" % (cp * 1e12, n, "  ".join("%5.1f" % x for x in v)))
        out["%.2f pF" % (cp * 1e12)] = rows
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "selftest_path.json"), "w") as f:
        json.dump(dict(ghz=[f / 1e9 for f in FREQS], dB=out), f, indent=1)


if __name__ == "__main__":
    main()
