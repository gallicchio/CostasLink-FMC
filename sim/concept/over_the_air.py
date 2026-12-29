#!/usr/bin/env python3
"""over_the_air.py: what the air does to the clockless decision: echoes of the wanted signal, and other people's.

    OMP_NUM_THREADS=1 ~/.local/micromamba/envs/em/bin/python sim/concept/over_the_air.py          (25 s)

Until 2026-12-29 echoes had been computed for the time transfer only (sim/twtt/multipath.py), and an interferer only for
rev A's carrier loop. Everything here is computed; nothing is measured.

ECHOES. The antenna hears the direct wave and copies, each c = a exp(-j w tau) times it, tau later. The carrier loop turns
the idle's sum H0 = 1 + sum(c) on to +I and the level loop brings it back to its size, so a steady echo is invisible. A step is
not steady: until its copy arrives, a move d reads d / H0, and after a message has ended its copies go on, d c / H0.
  ghost     what is left of a message on one axis while the link idles again, in steps: the largest size that it keeps for a whole nanosecond,
            because the settling delay (gateware/fastpath/settle.v, 1 ns here) lets nothing shorter out. A threshold is 0.5 away.
  off       how far the point is from its place when the logic takes it, 1.3 ns after the first comparator (the delay of 1 to 1.6 ns).
  level     20 log |H0|: what the echoes do to the received level before the level loop (a fade eats the reserve).
  cured     the same with thresholds set on received messages and silence after each answer: what is then left of the half step.
The copies come from multipath.py's images: the ground outdoors; walls, floor, ceiling and their pairs in a room.

OTHERS. A steady wave at an offset f from the carrier turns round on the I/Q plane at f: both axes swing by its size, less
what the receive arm takes off at f. Noise and it share the half step. The link's own noise need is 7.65 rms (one false message
an hour, model.py); with R dB of signal to noise held back, 7.65 rms are 0.5 x 10^(-R/20) steps and the rest is free for
the other wave's PEAK. Wi-Fi's peaks stand about 8 dB over its mean (OFDM; an estimate).

Writes over_the_air.json.
"""
import json
import os
import sys

import numpy as np

import model as M

sys.path.insert(0, os.path.join(M.ROOT, "sim", "twtt"))
import multipath as MP                                                  # noqa: E402

FC = 5.8e9
OUT = os.path.join(M.HERE, "over_the_air.json")
t = M.S["t"] - M.T0
TRACKS = {g: {m: (I + 1j * Q) for m, (I, Q) in M.mean_tracks(n).items()} for g, n in M.GRIDS.items()}
WANTS = {}
for g, tr in TRACKS.items():                                            # the last comparator of each message, without echoes
    for (i, j), d in tr.items():
        cs = [M.crossing(t[:2500], np.sign(m) * v[:2500], lev + 0.5) for m, v in ((i, d.real), (j, d.imag)) for lev in range(abs(m))]
        WANTS[(g, i, j)] = min(cs), max(cs)
WAIT, TAKE = 1.0, 1.3                                                   # ns
KW = int(round(WAIT / M.DT))


def lasting(v):
    """the largest size that |v| keeps for WAIT"""
    from scipy.ndimage import minimum_filter1d
    return float(max(minimum_filter1d(np.maximum(x, 0.0), KW, mode="constant", cval=0.0).max() for x in (v, -v)))      # nothing before the first sample: until 2026-12-29 its mirror image was taken for it


def through(d, taps, H0):
    """the track with its copies, turned and scaled as the two loops do for the idle"""
    out = d.copy()
    for c, tau in taps:
        out = out + c * np.interp(t - tau, t, d.real, left=0) + 1j * c * np.interp(t - tau, t, d.imag, left=0)
    return out / H0


def echo(tp, fc=FC):
    """{grid: (ghost, off)}, level in dB, for the copies [(amplitude, ns)]"""
    c = [(a * np.exp(-2j * np.pi * fc * 1e-9 * tau), tau) for a, tau in tp if abs(a) > 1e-3]
    H0 = 1 + sum(a for a, _ in c)
    res = {}
    for g, tr in TRACKS.items():
        ghost = off = 0.0
        for (i, j), d in tr.items():
            v = through(d, c, H0)
            k = int(np.argmax(np.maximum(np.abs(v.real), np.abs(v.imag)) > 0.5))        # the first comparator, with the echoes
            w = v[min(k + int(TAKE / M.DT), len(v) - 1)] - (i + 1j * j) if k else 9.0 + 0j
            off = max(off, abs(w.real), abs(w.imag))
            after = v[(t > M.HOLD + WANTS[(g, i, j)][1]) & (t < M.HOLD + 60)]          # the direct wave has gone back past its last threshold
            ghost = max(ghost, lasting(after.real), lasting(after.imag))
        res[g] = (float(ghost), float(off))
    return res, float(20 * np.log10(abs(H0)))


def cured(tp, fc=FC):
    """{grid: the least distance from a threshold, in steps of the direct wave}, with the two cures: the loop's angle and the thresholds set on the messages
    as they arrive (each threshold half way between the two rows of points it parts, when the logic takes them), and silence after an answer (gateware/fastpath/quiet.v),
    so that what goes on after a message does not count."""
    c = [(a * np.exp(-2j * np.pi * fc * 1e-9 * tau), tau) for a, tau in tp if abs(a) > 1e-3]
    res = {}
    for g, tr in TRACKS.items():
        ms = [(0, 0)] + list(tr)
        w = np.zeros(len(ms), complex)                                  # each message's point against the idle's, at its own moment; the first is the idle
        for k, m in enumerate(ms[1:], 1):
            T = WANTS[(g, *m)][0] + TAKE
            w[k] = sum(a * (np.interp(T - tau, t, tr[m].real, left=0) + 1j * np.interp(T - tau, t, tr[m].imag, left=0)) for a, tau in [(1.0, 0.0)] + c)
        ij = np.array(ms)
        best = -9.0
        for ph in np.radians(np.arange(-45, 45.1, 1.0)):
            v = w * np.exp(1j * ph)
            gap = min(x[ij[:, ax] == a + 1].min() - x[ij[:, ax] == a].max() for ax, x in ((0, v.real), (1, v.imag)) for a in range(ij[:, ax].min(), ij[:, ax].max()))
            best = max(best, gap / 2)
        res[g] = float(best)
    return res


def cost_db(x):
    """how much more signal to noise buys back a half step that has shrunk by x"""
    return float(-20 * np.log10(1 - x / 0.5)) if x < 0.5 else float("inf")


def outdoors():
    rows = []
    for d in (300.0, 1000.0, 2000.0):
        for h in (float(np.sqrt(0.0517 * d) / 2), 2 * float(np.sqrt(0.0517 * d) / 2), 10.0, 20.0):       # one and two Fresnel radii, two roofs
            for gm, name in ((0.3, "rough, grass"), (0.8, "smooth or wet")):
                # over one whole turn of the echo's phase: the height of one end varied by up to a wavelength of path
                w = []
                for dh in np.linspace(0, d * 0.0517 / (2 * h), 13)[:-1]:
                    a, b = np.array([0, 0, h]), np.array([d, 0, h + dh])
                    tp = MP.taps(a, b, b - a, a - b, 24.0, None, {"ground": -gm})
                    e, lv = echo(tp)
                    w.append((lv, max(e["3x3"]), max(e["5x5"]), abs(tp[0][0]), tp[0][1]))
                w = np.array(w)
                at = echo(MP.taps(np.array([0, 0, h]), np.array([d, 0, h]), np.array([d, 0, 0.0]), np.array([-d, 0, 0.0]), 24.0, None, {"ground": -gm}))
                rows.append(dict(level_as_set_db=at[1], as_set_steps={g: max(at[0][g]) for g in at[0]}, h=h, d=d, ground=name, gamma=gm, echo_db=float(20 * np.log10(w[0, 3])), late_ns=float(w[0, 4]), level_db=[float(w[:, 0].min()), float(w[:, 0].max())],
                                 worst_steps={"3x3": float(w[:, 1].max()), "5x5": float(w[:, 2].max())}, turn_of_height_m=float(d * 0.0517 / (2 * h))))
    return rows


def rooms(n=200):
    """multipath.py's rooms, drawn with its own seed"""
    out = {}
    rng = np.random.default_rng(11)
    for gain, name in ((15.0, "horns 15 dBi"), (24.0, "dishes 24 dBi")):
        rows, cure = [], []
        for _ in range(n):
            L = (rng.uniform(10, 14), rng.uniform(6, 10), rng.uniform(2.8, 4.0))
            d = 8.0
            x0, y0, h = rng.uniform(0.6, L[0] - d - 0.6), rng.uniform(1.0, L[1] - 1.0), rng.uniform(1.2, 1.8)
            gamma = {}
            for ax in range(3):
                for wall in (0.0, L[ax]):
                    m = rng.uniform(0.4, 0.7) if (ax == 2 and wall == 0.0) else rng.uniform(0.3, 0.6)
                    gamma[(ax, wall)] = -m * np.exp(1j * rng.normal(0, 0.3))
            a, b = np.array([x0, y0, h]), np.array([x0 + d, y0, h])
            tp = MP.taps(a, b, b - a, a - b, gain, L, gamma)
            e, lv = echo(tp)
            w = cured(tp)
            cure.append((w["3x3"], w["5x5"]))
            rows.append((lv, e["3x3"][0], e["3x3"][1], e["5x5"][0], e["5x5"][1], 20 * np.log10(max(abs(q[0]) for q in tp))))
        r, cure = np.array(rows), np.array(cure)
        q = lambda k, p: float(np.percentile(r[:, k], p))              # noqa: E731
        room = 0.5 * (1 - 10 ** (-(38.0 - 25.2) / 20))                 # what 38 dB at the idle leaves of the half step
        out[name] = dict(rooms=n, strongest_echo_db=[q(5, 10), q(5, 50), q(5, 90)], level_db=[q(0, 5), q(0, 50), q(0, 95)],
                         ghost_steps={"3x3": [q(1, 50), q(1, 90), float(r[:, 1].max())], "5x5": [q(3, 50), q(3, 90), float(r[:, 3].max())]}, off_steps={"3x3": [q(2, 50), q(2, 90)], "5x5": [q(4, 50), q(4, 90)]},
                         room_at_38dB_steps=float(room), rooms_that_work={"3x3": float(np.mean(np.maximum(r[:, 1], r[:, 2]) < room)), "5x5": float(np.mean(np.maximum(r[:, 3], r[:, 4]) < room))},
                         rooms_that_work_with_both_cures={g: float(np.mean(cure[:, k] > 0.5 - room)) for k, g in enumerate(("3x3", "5x5"))})
    return out


def one_echo():
    """the simplest case: a single copy 5 ns late, any phase: the most it may be before the half step is gone"""
    rows = []
    for db in (-30, -25, -20, -17, -15, -12, -10):
        w = {g: 0.0 for g in TRACKS}
        for ph in np.linspace(0, 2 * np.pi, 24, endpoint=False):
            a = 10 ** (db / 20)
            tau = 5.0 + ph / (2 * np.pi * FC * 1e-9)
            e, _ = echo([(a, tau)])
            for g in w:
                w[g] = max(w[g], *e[g])
        rows.append(dict(echo_db=db, worst_steps=w, cost_db={g: cost_db(x) for g, x in w.items()}))
    return rows


def others():
    import baseband as BB
    f = np.array([0, 50, 100, 150, 200, 250, 300, 400, 500, 600, 800], float)
    r = np.abs(BB.receive(f * 1e6)) / abs(BB.receive(np.array([0.0]))[0])
    res = dict(arm=[dict(offset_mhz=float(a), db=float(20 * np.log10(b))) for a, b in zip(f, r)])
    free = lambda R: 0.5 * (1 - 10 ** (-R / 20))                        # noqa: E731  steps, with R dB of S/N over the need
    res["peak_allowed_over_idle_db"] = {str(R): float(20 * np.log10(free(R) / M.A)) for R in (3, 6, 12)}
    # the wanted idle at the jack: 1 km between dishes at the full budget, and 8 m of a room between horns
    c3 = float(M.corner_over_idle_db(1))
    CREST = 8.0
    fspl = lambda d: 20 * np.log10(4 * np.pi * d * FC / 299792458.0)    # noqa: E731
    cases = []
    for name, wanted_peak, reserve, g_main, g_side in (("1 km, dishes", 20 + 24 + 24 - fspl(1000.0) - 4, 44.3 - 32.1, 24.0, -1.0), ("a room, 8 m, horns", 20 + 15 + 15 - fspl(8.0) - 2, 40.0, 15.0, -5.0)):
        idle = wanted_peak - c3
        allow = idle + 20 * np.log10(free(reserve) / M.A) - CREST        # the other's mean power at the jack
        for who, eirp, wall in (("an outdoor access point, 36 dBm EIRP", 36.0, 0.0), ("an indoor one, 23 dBm, behind a wall (12 dB)", 23.0, 12.0), ("the same in the room", 23.0, 0.0)):
            dist = {}
            for where, g in (("in the beam", g_main), ("beside it", g_side)):
                loss = eirp - wall + g - allow                           # the free-space loss needed
                dist[where] = float(299792458.0 / (4 * np.pi * FC) * 10 ** (loss / 20))
            cases.append(dict(link=name, idle_dBm=float(idle), snr_over_need_db=float(reserve), other=who, allowed_mean_dBm=float(allow), keep_away_m=dist))
    res["cases"] = cases
    return res


if __name__ == "__main__":
    BASE = echo([])[0]
    print("without echoes, steps: (ghost, off its place):", BASE, "; with both cures, the nearest threshold:", cured([]))
    res = dict(what="sim/concept/over_the_air.py; computed", without=BASE, one_echo=one_echo(), outdoors=outdoors(), rooms=rooms(), others=others())
    json.dump(res, open(OUT, "w"), indent=1)
    for r in res["one_echo"]:
        print("one echo %4d dB: eats %.2f / %.2f of the half step's 0.50; costs %.1f / %.1f dB (3x3 / 5x5)" % (r["echo_db"], r["worst_steps"]["3x3"], r["worst_steps"]["5x5"], r["cost_db"]["3x3"], r["cost_db"]["5x5"]))
    for r in res["outdoors"]:
        print("outdoors h %4.1f m d %4.0f m %-14s echo %5.1f dB, %.2f ns late: level %+.1f to %+.1f dB over %.1f m of height; eats at worst %.2f / %.2f; at equal heights level %+.1f, %.2f / %.2f" % (
            r["h"], r["d"], r["ground"], r["echo_db"], r["late_ns"], *r["level_db"], r["turn_of_height_m"], r["worst_steps"]["3x3"], r["worst_steps"]["5x5"], r["level_as_set_db"], r["as_set_steps"]["3x3"], r["as_set_steps"]["5x5"]))
    for k, r in res["rooms"].items():
        print("rooms,", k, {a: np.round(b, 2).tolist() if isinstance(b, list) else b for a, b in r.items()})
    print("the arm:", ", ".join("%d MHz %.1f dB" % (r["offset_mhz"], r["db"]) for r in res["others"]["arm"]))
    print("another's peak may stand at, over the idle:", res["others"]["peak_allowed_over_idle_db"])
    for r in res["others"]["cases"]:
        print("%-20s idle %.0f dBm; %-46s mean allowed %.0f dBm at the jack; keep away %.0f m in the beam, %.0f m beside it" % (r["link"], r["idle_dBm"], r["other"], r["allowed_mean_dBm"], r["keep_away_m"]["in the beam"], r["keep_away_m"]["beside it"]))
