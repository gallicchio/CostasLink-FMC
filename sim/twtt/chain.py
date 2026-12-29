"""chain.py: the received timing pulse at a window comparator, through the board's own chain, for the time-transfer
simulations (docs/TIME_TRANSFER.md).

It reuses the README trajectories' model (docs/readme_figures.py iq_setup and iq_receive):
- the transmit pairs and the I and Q copper as routed;
- the drive network and the modulator, the demodulator and the arms, from sim/baseband.py;
- the TX and RX RF chains as laid, complex, from sim/aslaid/out/cascade.json.

It adds three things those figures do not need:
- a longer time window, for multipath delays of tens of ns;
- a channel between the two modules, any set of delayed copies, applied at RF so that each copy carries its own
  carrier phase;
- the carrier loop's and the level loop's view of that channel: the composite idle's phase is taken out (the loop
  locks to it) and its amplitude normalised (the level loop), as the board does.

A timing mark is one message: a step from the idle to +1 step on I, held, and back. The I window comparator between
the idle and +1 (the idle + 0.5 step) fires on the way out and on the way back.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "docs"))
import readme_figures as RF  # noqa: E402


def setup(fc, n=8192, dt=0.01):
    """The chain at carrier fc, on a grid of n points of dt ns."""
    S = RF.iq_setup(fc)
    S["dt"], S["N"] = dt, n
    S["t"] = np.arange(n) * dt
    f = S["f"] = np.fft.fftfreq(n, dt * 1e-9)
    import baseband as BB                                    # iq_setup has put sim/ on the path
    S["tx_pole"] = BB.transmit(f)
    rf, rf0 = RF.iq_chain(fc)
    S["rf"], S["rf0"], S["fc"] = rf, rf0, fc
    S["h_rf"] = rf(fc + f) / rf0
    S["rx_pole"] = BB.receive(f)
    return S


def sigma_for(S, snr_db):
    """The noise on each axis for the idle's signal to noise in 200 MHz (the README's convention, lab_snr_db)."""
    return S["A"] / np.sqrt(10 ** (snr_db / 10) * 200e6 / S["enbw"])


def channel(S, taps):
    """The channel's response at RF (fc + f), normalised as the board's loops see it: taps is a list of
    (relative amplitude, extra delay in ns) after the direct path (1, 0). The carrier loop takes out the composite's
    phase at the carrier and the level loop its amplitude, so the idle stays on +I at its nominal level. Returns the
    baseband response and the composite's phase at the carrier (rad): the carrier-phase method's error."""
    f, fc = S["f"], S["fc"]
    h = np.ones_like(f, dtype=complex)
    h0 = 1.0 + 0j
    for a, d in taps:
        h = h + a * np.exp(-2j * np.pi * (fc + f) * d * 1e-9)
        h0 = h0 + a * np.exp(-2j * np.pi * fc * d * 1e-9)
    return h / h0, np.angle(h0)


def pulse(S, hold=20.0, move=1.0, h_ch=None, gain=1.0, sigma=0.0, rng=None):
    """I at the comparators for a mark of `move` steps on I held `hold` ns (the transmit side as iq_receive builds it),
    through the channel h_ch (channel()), the received level `gain` times nominal, noise sigma on the axis."""
    t, f, A = S["t"], S["f"], S["A"]
    u = np.zeros(S["N"])
    for dl in S["pairs"]["I"]:
        e = S["T0"] + dl + S["txd"]["I"] - S["d0"]
        u += move / 4.0 * (np.clip((t - e) / 0.3, 0, 1) - np.clip((t - e - hold) / 0.3, 0, 1))
    H = S["tx_pole"] * S["h_rf"]
    if h_ch is not None:
        H = H * h_ch
    y = np.fft.ifft(np.fft.fft(u) * H)                       # the step about the idle, complex after the RF
    X = np.fft.fft(y.real) * S["rx_pole"] * np.exp(-2j * np.pi * f * S["rxd"]["I"] * 1e-9)
    v = gain * (np.fft.ifft(X).real + A)
    if sigma:
        n = np.fft.ifft(np.fft.fft(rng.standard_normal(S["N"])) * S["rx_pole"]).real
        v = v + n / n.std() * sigma
    return v


def crossings(S, v, th, hold=20.0):
    """The comparator's two events: the first upward crossing of th after the mark starts, the first downward one
    after the middle of the hold (ns, linear between samples). None where there is none."""
    t = S["t"]
    out = []
    for up, t_from in ((True, S["T0"]), (False, S["T0"] + hold / 2)):
        k0 = int(t_from / S["dt"])
        a = v[k0:-1] - th
        b = v[k0 + 1:] - th
        k = np.nonzero((a < 0) & (b >= 0))[0] if up else np.nonzero((a >= 0) & (b < 0))[0]
        if not len(k):
            out.append(None)
            continue
        i = k0 + k[0]
        out.append(t[i] + (th - v[i]) / (v[i + 1] - v[i]) * S["dt"])
    return out
