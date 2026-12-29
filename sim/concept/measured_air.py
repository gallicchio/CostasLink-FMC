#!/usr/bin/env python3
"""measured_air.py: this card's messages sent, in simulation, through a radio channel that was measured: the lab's two grid antennas facing each other across a room.

    OMP_NUM_THREADS=1 ~/.local/micromamba/envs/em/bin/python sim/concept/measured_air.py            (30 s)
    ... measured_air.py take LINK.s2p AGAIN.s2p CABLE_A.s2p CABLE_B.s2p      measured_air.npz made again from the analyser's own files

THE CHANNEL (measured_air.npz) is measured, with an HP 8720ES, 3 to 6.5 GHz in 1601 points, both test cables' ends calibrated: from one SMA end through 10 m of cable, a grid antenna
sold as 24 dBi and 5.15 to 5.85 GHz, about 16 m of a room, the other grid and its 10 m of cable. Taken on 2026-11-03 and again on 2026-11-06, with each cable by itself, for rev A
(its repository: bringup/BRINGUP_LOG.md 4.42, 4.43, 4.82; bringup/data/board_A/vna).
THE MESSAGE is simulated: over_the_air.py's tracks at this card's comparators, noiseless. The two loops turn and scale the idle on to its place, as there.

Asked, for three carriers, as over_the_air.py asks it of computed echoes:
  ghost   what is left of a message for a whole nanosecond after it has ended, in steps; a threshold is 0.5 away
  off     how far a point is from its place when the logic takes it
  cured   with thresholds set on received messages and silence after an answer: the least distance left to a threshold
through the link as measured, both times; with the cables divided out; and through its first nanoseconds alone: the antennas by themselves, as outdoors.
And the antennas' own gain, by Friis, over the width of a message. Writes measured_air.json.
"""
import json
import os
import sys

import numpy as np

import model as M
import over_the_air as OA
import own_transmitter as OT

DATA = os.path.join(M.HERE, "measured_air.npz")
FCS = (5.25e9, 5.5e9, 5.75e9)
t = OA.t
N = 1 << int(np.ceil(np.log2(900.0 / M.DT)))                              # twice the sweep's own 457 ns
FB = np.fft.fftfreq(N, M.DT * 1e-9)


def take(*paths):
    out = {}
    for name, p in zip(("link", "again", "cable_a", "cable_b"), paths, strict=True):
        r = np.array([[float(x) for x in ln.split()] for ln in open(p) if ln.strip() and ln[0] not in "!#"])
        assert r.shape == (1601, 9) and "f" not in out or np.array_equal(out["f"], r[:, 0])
        out["f"] = r[:, 0]
        out[name] = (r[:, 3] + 1j * r[:, 4]).astype(np.complex64)      # S21
        if name in ("link", "again"):
            out[name + "_s11"], out[name + "_s22"] = ((r[:, k] + 1j * r[:, k + 1]).astype(np.complex64) for k in (1, 7))
    np.savez_compressed(DATA, **out)


def turned(f, h, t0):
    return h * np.exp(2j * np.pi * f * t0 * 1e-9)


def arrival(f, h, lo=4.5e9, hi=6.5e9):
    """ns: the strongest arrival"""
    m = (f >= lo) & (f <= hi)
    tau, y = impulse(f[m], h[m])
    return float(tau[np.argmax(np.abs(y))])


def impulse(f, h, n=1 << 16):
    """ns, the response to a pulse as short as the sweep is wide (a Hann window: 2 ns at half height)"""
    y = np.fft.ifft(h * np.hanning(len(f)), n) * 2 / len(f) * n
    return np.arange(n) / (n * (f[1] - f[0])) * 1e9, y


def gated(f, h, a, b):
    """what arrives between a and b ns, alone. The band's two ends are faded out first, or their edge would ring through the gate: read it from 0.2 GHz inside them"""
    w = np.clip(np.minimum(f - f[0], f[-1] - f) / 0.2e9, 0, 1)
    n = 1 << 15
    x = np.fft.fftfreq(n) * n / (n * (f[1] - f[0])) * 1e9
    return np.fft.fft(np.where((x > a) & (x < b), np.fft.ifft(h * np.sin(np.pi / 2 * w) ** 2, n), 0))[:len(f)]


def sent(d, f, h, fc):
    """a track through the channel, the idle brought back to its place"""
    H = np.interp(fc + FB, f, h.real, left=0, right=0) + 1j * np.interp(fc + FB, f, h.imag, left=0, right=0)
    x = np.zeros(N, complex)
    x[:len(d)] = d
    return np.fft.ifft(np.fft.fft(x) * H / H[0])[:len(d)]


def judge(f, h, fc):
    out = {}
    for g, tr in OA.TRACKS.items():
        ghost = off = 0.0
        late, w, ms = [], [0j], [(0, 0)]
        for (i, j), d in tr.items():
            v = sent(d, f, h, fc)
            k = int(np.argmax(np.maximum(np.abs(v.real), np.abs(v.imag)) > 0.5))
            k0 = int(np.argmax(np.maximum(np.abs(d.real), np.abs(d.imag)) > 0.5))
            late.append((k - k0) * M.DT)
            p = v[min(k + int(OA.TAKE / M.DT), len(v) - 1)]
            off = max(off, abs(p.real - i), abs(p.imag - j))
            after = v[(t > M.HOLD + OA.WANTS[(g, i, j)][1] + late[-1]) & (t < M.HOLD + 60)]      # from the end of the message as it arrives here: a shifted edge is no residue
            ghost = max(ghost, OA.lasting(after.real), OA.lasting(after.imag))
            T = OA.WANTS[(g, i, j)][0] + late[-1] + OA.TAKE                    # the timer starts with this message's own first comparator
            w.append(np.interp(T, t, v.real) + 1j * np.interp(T, t, v.imag))
            ms.append((i, j))
        ij, w, best = np.array(ms), np.array(w), -9.0
        for ph in np.radians(np.arange(-45, 45.1, 1.0)):
            q = w * np.exp(1j * ph)
            best = max(best, min(x[ij[:, a] == n + 1].min() - x[ij[:, a] == n].max() for a, x in ((0, q.real), (1, q.imag)) for n in range(ij[:, a].min(), ij[:, a].max())) / 2)
        out[g] = dict(ghost=float(ghost), off=float(off), cured=float(best), edge_moves_ns=[float(min(late)), float(max(late))])
    return out


def inside(f, d):
    """What each cable's end hears of its own antenna: the times of its reflections after the cable's far end, ns there and back, and how strong (dB, the cable's loss taken off). The first is the N connector, the next the feed
    at the end of the antenna's own lead, the next the mirror and back to the feed."""
    m = (f >= 4.5e9) & (f <= 6.5e9)
    out = {}
    for k in ("link", "again"):
        for port, cable in (("_s11", "cable_a"), ("_s22", "cable_b")):
            t0 = 2 * arrival(f, d[cable])
            tau, y = impulse(f[m], turned(f, d[k + port] / np.abs(d[cable]) ** 2, t0)[m], 1 << 17)
            tau, a = np.where(tau > tau[-1] / 2, tau - tau[-1], tau), np.abs(y)
            out["%s, %s" % (k, "antenna A" if port == "_s11" else "antenna B")] = [(round(float(tau[j]), 2), round(float(20 * np.log10(a[j])), 1)) for j in np.argsort(tau)
                                                                                  if -0.7 < tau[j] < 6 and a[j] > a[j - 1] and a[j] >= a[(j + 1) % len(a)] and a[j] > 10 ** (-24 / 20)]
    return out


def returns(f, d):
    """What each antenna sends back into its cable, dB, in the two bands of cable_echo.py: [mean power, worst]: its reflections alone, cut out of what the cable's near end hears (from 0.7 ns before the N connector to 6 after)"""
    out = {}
    for port, cable in (("_s11", "cable_a"), ("_s22", "cable_b")):
        r = []
        for k in ("link", "again"):
            q = gated(f, turned(f, d[k + port] / np.abs(d[cable]) ** 2, 2 * arrival(f, d[cable])), -0.7, 6.0)
            r.append([[float(10 * np.log10(np.mean(np.abs(q[b]) ** 2))), float(20 * np.log10(np.abs(q[b]).max()))] for b in ((f >= 5.15e9) & (f <= 5.35e9), (f >= 5.725e9) & (f <= 5.85e9))])
        out["antenna A" if port == "_s11" else "antenna B"] = dict(zip(("5.25 GHz", "5.8 GHz"), np.round(np.max(r, axis=0), 1).tolist()))
    return out


def passing(res):
    """ns that a wave spends in one antenna between the mirror's plane and the N connector: the feed's distance (half of there and back between feed and mirror) and the lead"""
    lead = np.mean([min((q[0] for q in v if q[0] > 1.5)) for v in res["inside"].values()]) / 2
    focus = np.mean([sorted(q[0] for q in v if q[0] > 1.5)[1] for v in res["inside"].values()]) / 2 - lead
    return dict(lead_ns=round(float(lead), 2), feed_to_mirror_ns=round(float(focus), 2), feed_to_mirror_cm=round(float(focus * 29.979), 1), one_pass_ns=round(float(lead + focus), 2))


def main():
    d = {k: v.astype(complex) if k != "f" else v for k, v in np.load(DATA).items()}
    f = d["f"]
    cables = d["cable_a"] * d["cable_b"]
    chans, res = {}, dict(what="sim/concept/measured_air.py; the channel measured 2026-11-03 and -06, the messages simulated", delay_ns={}, copies={}, gain={}, rows=[])
    for name, h in (("as measured", d["link"]), ("measured again", d["again"]), ("without the cables", d["link"] / cables)):
        t0 = arrival(f, h)
        chans[name], res["delay_ns"][name] = turned(f, h, t0), round(t0, 2)
        m = (f >= 5.0e9) & (f <= 6.0e9)
        tau, y = impulse(f[m], turned(f, h, arrival(f[m], h[m], 5e9, 6e9))[m])
        tau, a = np.where(tau > tau[-1] / 2, tau - tau[-1], tau), np.abs(y)
        res["copies"][name] = [dict(late_ns=round(float(tau[k]), 2), db=round(float(20 * np.log10(a[k] / a.max())), 1)) for k in np.argsort(tau)
                               if 0 < k < len(a) - 1 and a[k] > a[k - 1] and a[k] >= a[k + 1] and a[k] > a.max() * 10 ** (-28 / 20)]
        print("%-20s %.2f ns; copies above -28 dB, 5 to 6 GHz: %s" % (name, t0, "  ".join("%+.1f ns %.1f dB" % (c["late_ns"], c["db"]) for c in res["copies"][name] if c["db"] < 0)))
    chans["the antennas alone"] = gated(f, chans["without the cables"], -4.0, 6.0)
    res["inside"] = inside(f, d)
    for k, v in res["inside"].items():
        print("%-18s reflections after its N connector, there and back: %s" % (k, "  ".join("%+.2f ns %.0f dB" % q for q in v)))
    res["passing"] = passing(res)
    print("so in each antenna:", res["passing"])
    res["returns"] = returns(f, d)
    print("what an antenna sends back into its cable (mean, worst in the band):", res["returns"])
    m = (f >= 4.5e9) & (f <= 6.5e9)
    tau, y = impulse(f[m], chans["without the cables"][m], 1 << 17)
    tau, a = np.where(tau > tau[-1] / 2, tau - tau[-1], tau), np.abs(y)
    res["pair_fine"] = [(round(float(tau[j]), 2), round(float(20 * np.log10(a[j] / a.max())), 1)) for j in np.argsort(tau) if -4 < tau[j] < 8 and a[j] > a[j - 1] and a[j] >= a[(j + 1) % len(a)] and a[j] > a.max() * 10 ** (-24 / 20)]
    print("the pair, 4.5 to 6.5 GHz: %s" % "  ".join("%+.2f ns %.0f dB" % q for q in res["pair_fine"]))
    R = 16.35                                                               # m: the electrical path between the two N connectors (rev A's log, 4.43)
    for fc in FCS:
        b = (f >= fc - 0.1e9) & (f <= fc + 0.1e9)
        fs = 20 * np.log10(4 * np.pi * R * fc / 299792458.0)
        g = [float(10 * np.log10(np.mean(np.abs(d[k][b] / cables[b]) ** 2)) + fs) for k in ("link", "again")]
        less = 2 * OT.DISH - 3.3 - sum(g) / 2 - 20 * np.log10(5.8e9 / fc)       # the budget of docs/ROOF_AND_LAB.md: two dishes of 24 dBi less 3.3 dB for connectors, pointing and polarisation, at 5.8 GHz
        res["gain"]["%.2f" % (fc / 1e9)] = dict(pair_db=[round(x, 1) for x in g], under_the_budget_db=round(float(less), 1), range_times=round(float(10 ** (-less / 20)), 2))
        print("%.2f GHz: the two antennas together %.1f and %.1f dB, so %.1f dBi each; %.1f dB under the range table's budget: %.2f of its distances" % (fc / 1e9, *g, sum(g) / 4, less, 10 ** (-less / 20)))
    for name, h in chans.items():
        for fc in FCS:
            r = judge(f, h, fc)
            b = (f >= fc - 0.267e9) & (f <= fc + 0.267e9)
            lv = 20 * np.log10(np.abs(h[b]))
            res["rows"].append(dict(channel=name, fc_ghz=fc / 1e9, level_db=[float(lv.min() - np.median(lv)), float(lv.max() - np.median(lv))], **r))
            print("%-20s %.2f GHz: level over the message %+.1f to %+.1f dB;  " % (name, fc / 1e9, *res["rows"][-1]["level_db"])
                  + "   ".join("%s ghost %.2f, off %.2f, cured leaves %.2f, edge %+.2f to %+.2f ns" % (g, q["ghost"], q["off"], q["cured"], *q["edge_moves_ns"]) for g, q in r.items()))
    base = OA.echo([])[0]
    flat = judge(f, np.ones(len(f), complex), 5.5e9)
    assert all(abs(flat[g]["ghost"] - base[g][0]) < 0.01 and abs(flat[g]["off"] - base[g][1]) < 0.01 for g in base)      # a flat channel is no channel
    res["without_a_channel"] = flat
    print("a flat channel:", "   ".join("%s ghost %.2f, off %.2f, cured leaves %.2f" % (g, q["ghost"], q["off"], q["cured"]) for g, q in flat.items()))
    json.dump(res, open(os.path.join(M.HERE, "measured_air.json"), "w"), indent=1)


if __name__ == "__main__":
    if sys.argv[1:2] == ["take"]:
        take(*sys.argv[2:])
    else:
        main()
