#!/usr/bin/env python3
"""multipath.py: what reflections do to two-way time transfer on these modules (docs/TIME_TRANSFER.md section 4).

    ~/.local/micromamba/envs/em/bin/python sim/twtt/multipath.py [--rooms N]

Two-way transfer cancels whatever the two directions share. Reflections are shared only if both directions use the
same antennas at the same frequency (reciprocity). The link as built uses neither: each module has its own TX and RX
jack, normally to two antennas, and the two directions are 500 MHz apart (here A to B at 5.8 GHz, B to A at 5.3).
So a reflection adds a different delay to each direction, and half the difference lands in the clock offset.

For each geometry this script computes, per direction, the delayed copies (image method: direct, the floor or ground
once, each wall and the ceiling once, and the pairs of them twice), each weighted by both antennas' patterns and the
surfaces' reflection, then:
- the code method's error: the mark centre's shift through the board's own chain (sim/twtt/chain.py), with the
  carrier loop locked to the composite and the level loop normalising it, as the board does;
- the carrier-phase method's error: the composite's phase at the carrier, as a time.
The two-way error is (A to B less B to A) / 2. Arrangements compared:
  FDD, separate antennas  - the link as built: each station's TX and RX antennas 0.3 m apart, carriers 500 MHz apart
  FDD, one antenna        - each station's two jacks joined in one antenna by a diplexer: same paths, two carriers
  TDD, one antenna        - one carrier both ways, taking turns, one antenna through a T/R switch: reciprocal, so
                            reflections cancel exactly (the equipment's own asymmetry is calibrated, not modelled here)

Scenarios: an outdoor link over flat ground (dishes, 24 dBi) against distance and height; a room (8 m between the
stations) with horns (15 dBi) and with dishes, over random rooms and placements; a person walking across a room's
link.

Writes sim/twtt/out/multipath.json and docs/images/twtt_multipath.svg.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chain  # noqa: E402

OUT = os.path.join(HERE, "out")
C = 0.299792458                                   # m/ns
F1, F2 = 5.8e9, 5.3e9
HOLD = 20.0


def pattern_db(theta_deg, gain_dbi):
    """A Gaussian main beam with a sidelobe floor: HPBW from the gain (41253/HPBW^2 = G), the floor at -25 dB for a
    dish, -20 for a horn, relative to boresight."""
    hpbw = np.sqrt(41253.0 / 10 ** (gain_dbi / 10))
    floor = -25.0 if gain_dbi >= 20 else -20.0
    return np.maximum(-12.0 * (theta_deg / hpbw) ** 2, floor)


def angle(u, v):
    c = np.dot(u, v) / np.linalg.norm(u) / np.linalg.norm(v)
    return np.degrees(np.arccos(np.clip(c, -1, 1)))


def images(src, room, order=2):
    """Image sources in a box room = (Lx, Ly, Lz), walls at 0 and L on each axis, with the list of surfaces hit.
    room None: flat ground only (z = 0)."""
    out = [(np.array(src, float), [])]
    if room is None:
        out.append((np.array([src[0], src[1], -src[2]]), ["ground"]))
        return out
    L = room
    first = []
    for ax in range(3):
        for wall in (0.0, L[ax]):
            p = np.array(src, float)
            p[ax] = 2 * wall - p[ax]
            first.append((p, [(ax, wall)]))
    out += first
    if order >= 2:
        for p1, h1 in first:
            for ax in range(3):
                for wall in (0.0, L[ax]):
                    if (ax, wall) == h1[0]:
                        continue
                    p = p1.copy()
                    p[ax] = 2 * wall - p[ax]
                    out.append((p, h1 + [(ax, wall)]))
    return out


def taps(tx, rx, aim_tx, aim_rx, gain_dbi, room, gamma, rng=None):
    """The delayed copies from tx to rx, relative to the direct path: [(complex amplitude, extra ns)]. Each copy's
    amplitude: the patterns at both ends (departure from the image's real direction, arrival at rx), 1/distance,
    and the reflection coefficients of the surfaces it met (gamma: dict surface -> complex)."""
    direct = None
    rows = []
    for p, hits in images(tx, room):
        dvec = np.array(rx) - p
        dist = np.linalg.norm(dvec)
        # departure direction from the real antenna: mirror the image's direction back through the walls hit
        dep = dvec.copy()
        for h in hits[::-1]:
            if h == "ground":
                dep[2] = -dep[2]
            else:
                dep[h[0]] = -dep[h[0]]
        g = pattern_db(angle(dep, aim_tx), gain_dbi) + pattern_db(angle(-dvec, aim_rx), gain_dbi)
        a = 10 ** (g / 20) / dist
        for h in hits:
            a = a * gamma[h if h == "ground" else h]
        if not hits:
            direct = (a, dist)
        else:
            rows.append((a, dist))
    a0, d0 = direct
    return [(a / a0, (d - d0) / C) for a, d in rows]


class Timer:
    """The code method's and the carrier method's delay through the board's chain at one carrier."""
    def __init__(self, fc, n=16384):
        self.S = chain.setup(fc, n=n)
        self.c0 = self.centre(None)

    def centre(self, h):
        S = self.S
        v = chain.pulse(S, HOLD, h_ch=h)
        r, f = chain.crossings(S, v, S["A"] + 0.5, HOLD)
        return (r + f) / 2

    def errors(self, tp):
        """(code error, carrier error) in ps for the copies tp"""
        tp = [(a, d) for a, d in tp if abs(a) > 1e-4]
        h, ph = chain.channel(self.S, tp)
        code = (self.centre(h) - self.c0) * 1e3
        carrier = -ph / (2 * np.pi * self.S["fc"]) * 1e12
        return code, carrier


def two_way(T1, T2, tp_ab, tp_ba, same_freq=False):
    """The clock offset's error, (A to B less B to A) / 2, for both methods"""
    e_ab = T1.errors(tp_ab)
    e_ba = (T1 if same_freq else T2).errors(tp_ba)
    return [(x - y) / 2 for x, y in zip(e_ab, e_ba)]


def stations(d, h, sep, gain, room=None, y0=0.0, x0=0.0):
    """The four antennas: A at x0, B at x0 + d, TX and RX `sep` apart sideways (y), all at height h, each aimed at
    its partner. B mirrors A (its TX across from A's RX), the natural way to set up two crossed links."""
    a_tx = np.array([x0, y0 - sep / 2, h]); a_rx = np.array([x0, y0 + sep / 2, h])
    b_tx = np.array([x0 + d, y0 + sep / 2, h]); b_rx = np.array([x0 + d, y0 - sep / 2, h])
    return a_tx, a_rx, b_tx, b_rx


def arrangement_errors(T1, T2, d, h, gain, room, gamma, sep=0.3, y0=0.0, x0=0.0):
    """errors (code, carrier) for: FDD separate antennas, FDD one antenna, TDD one antenna (zero), TDD separate"""
    a_tx, a_rx, b_tx, b_rx = stations(d, h, sep, gain, room, y0, x0)
    ab = taps(a_tx, b_rx, b_rx - a_tx, a_tx - b_rx, gain, room, gamma)
    ba = taps(b_tx, a_rx, a_rx - b_tx, b_tx - a_rx, gain, room, gamma)
    a1, _, b1, _ = stations(d, h, 0.0, gain, room, y0, x0)
    one = taps(a1, b1, b1 - a1, a1 - b1, gain, room, gamma)
    one_r = taps(b1, a1, a1 - b1, b1 - a1, gain, room, gamma)
    return {"fdd_separate": two_way(T1, T2, ab, ba), "fdd_one": two_way(T1, T2, one, one_r),
            "tdd_one": two_way(T1, T2, one, one_r, same_freq=True), "tdd_separate": two_way(T1, T2, ab, ba, True),
            "strongest_db": float(20 * np.log10(max(abs(a) for a, _ in ab + ba)))}


def main():
    nrooms = int(sys.argv[sys.argv.index("--rooms") + 1]) if "--rooms" in sys.argv else 200
    rng = np.random.default_rng(11)
    T1, T2 = Timer(F1), Timer(F2)
    res = {}
    # outdoor over flat ground: dishes, |gamma| 0.3 (rough, grass) and 0.8 (smooth, wet), horizontal polarisation
    rows = []
    for h in (3.0, 10.0, 30.0):
        for d in (100, 200, 500, 1000, 2000, 3000):
            for gm in (0.3, 0.8):
                e = arrangement_errors(T1, T2, float(d), h, 24.0, None, {"ground": -gm})
                rows.append(dict(h=h, d=d, gamma=gm, **e))
    res["outdoor"] = rows
    dense = []
    for h in (3.0, 10.0, 30.0):
        for d in np.logspace(np.log10(50), np.log10(5000), 90):
            e = arrangement_errors(T1, T2, float(d), h, 24.0, None, {"ground": -0.3})
            dense.append(dict(h=h, d=float(d), code=e["fdd_separate"][0], carrier=e["fdd_separate"][1]))
    res["outdoor_dense"] = dense
    # a room: 8 m between stations in rooms of 10-14 x 6-10 x 2.8-4 m, walls and ceiling |gamma| 0.3-0.6, the floor
    # 0.4-0.7, random placement across the room's width, stations 1.2-1.8 m high; horns and dishes
    rooms = {}
    for gain, name in ((15.0, "horns 15 dBi"), (24.0, "dishes 24 dBi")):
        out = []
        for _ in range(nrooms):
            L = (rng.uniform(10, 14), rng.uniform(6, 10), rng.uniform(2.8, 4.0))
            d = 8.0
            x0 = rng.uniform(0.6, L[0] - d - 0.6)
            y0 = rng.uniform(1.0, L[1] - 1.0)
            h = rng.uniform(1.2, 1.8)
            gamma = {}
            for ax in range(3):
                for wall in (0.0, L[ax]):
                    m = rng.uniform(0.4, 0.7) if (ax == 2 and wall == 0.0) else rng.uniform(0.3, 0.6)
                    gamma[(ax, wall)] = -m * np.exp(1j * rng.normal(0, 0.3))
            out.append(arrangement_errors(T1, T2, d, h, gain, L, gamma, y0=y0, x0=x0))
        rooms[name] = out
    res["rooms"] = {k: [{kk: v for kk, v in r.items()} for r in rows_] for k, rows_ in rooms.items()}
    # a person walking across a room's link, 4 m from A, crossing at 1 m/s from 3 m to one side to 3 m to the
    # other; modelled as a 1 m^2 scatterer, bistatic, isotropic (a person is not a mirror), horns, 1.5 m high
    walk = []
    d, h, gain = 8.0, 1.5, 15.0
    sig = 1.0
    for y in np.linspace(-3.0, 3.0, 1201):
        p = np.array([4.0, y, h])
        row = {}
        for arr in ("fdd_separate", "tdd_one"):
            sep = 0.3 if arr == "fdd_separate" else 0.0
            a_tx, a_rx, b_tx, b_rx = stations(d, h, sep, gain)

            def scat(tx, rx):
                r1, r2 = np.linalg.norm(p - tx), np.linalg.norm(rx - p)
                dd = np.linalg.norm(rx - tx)
                g = pattern_db(angle(p - tx, rx - tx), gain) + pattern_db(angle(p - rx, tx - rx), gain)
                a = np.sqrt(sig / (4 * np.pi)) * dd / (r1 * r2) * 10 ** (g / 20)
                return [(a * np.exp(1j * np.pi / 2), (r1 + r2 - dd) / C)]
            same = arr == "tdd_one"
            row[arr] = two_way(T1, T2, scat(a_tx, b_rx), scat(b_tx, a_rx), same_freq=same)
            row[arr + "_db"] = float(20 * np.log10(abs(scat(a_tx, b_rx)[0][0])))
        row["y"] = float(y)
        walk.append(row)
    res["walk"] = walk
    json.dump(res, open(os.path.join(OUT, "multipath.json"), "w"), indent=1, default=str)
    report(res)
    figure(res)


def pct(x, q):
    return float(np.percentile(np.abs(x), q))


def report(res):
    print("multipath: two-way error (A to B less B to A)/2, ps; code = mark centre, carrier = carrier phase")
    for r in res["outdoor"]:
        if r["d"] in (200, 1000, 3000):
            print("  outdoor h %4.0f m d %5d m |gamma| %.1f (strongest copy %5.1f dB): FDD separate code %+6.1f "
                  "carrier %+5.2f | FDD one antenna code %+6.1f carrier %+5.2f"
                  % (r["h"], r["d"], r["gamma"], r["strongest_db"], *r["fdd_separate"], *r["fdd_one"]))
    for name, rows in res["rooms"].items():
        for arr in ("fdd_separate", "fdd_one", "tdd_separate", "tdd_one"):
            code = [r[arr][0] for r in rows]
            car = [r[arr][1] for r in rows]
            print("  room, %s, %-12s: |code| median %6.1f ps, 90 %% %6.1f, max %6.1f | |carrier| median %5.2f, "
                  "90 %% %5.2f, max %5.2f" % (name, arr, pct(code, 50), pct(code, 90), np.max(np.abs(code)),
                                             pct(car, 50), pct(car, 90), np.max(np.abs(car))))
    w = res["walk"]
    for arr in ("fdd_separate", "tdd_one"):
        code = np.array([r[arr][0] for r in w]); car = np.array([r[arr][1] for r in w])
        print("  a person crossing a room's link (horns), %s: code %+.1f to %+.1f ps (mean %+.2f), carrier %+.2f "
              "to %+.2f (mean %+.3f); the scatterer %.0f to %.0f dB" % (arr, code.min(), code.max(), code.mean(),
              car.min(), car.max(), car.mean(), min(r[arr + "_db"] for r in w), max(r[arr + "_db"] for r in w)))


def figure(res):
    RF = chain.RF
    plt = RF._plt()
    fig, axs = plt.subplots(1, 3, figsize=(16.5, 5.0), gridspec_kw=dict(width_ratios=[1.0, 1.15, 1.0]))
    ax = axs[0]
    for h, col in ((3.0, RF.BLUE), (10.0, RF.ORANGE), (30.0, RF.AQUA)):
        rr = [r for r in res["outdoor_dense"] if r["h"] == h]
        ds = np.array([r["d"] for r in rr])
        ax.loglog(ds, np.maximum([abs(r["code"]) for r in rr], 1e-3), color=col, lw=1.4)
        ax.loglog(ds, np.maximum([abs(r["carrier"]) for r in rr], 1e-3), color=col, lw=0.9, ls=(0, (2, 2)))
        k = np.argmax([abs(r["code"]) for r in rr])
        ax.text(ds[k], abs(rr[k]["code"]) * 1.5, "%g m high" % h, color=col, fontsize=9, ha="center")
    ax.set_ylim(0.01, 1000)
    ax.set_xlim(50, 5000)
    ax.set_xlabel("distance (m)")
    ax.set_ylabel("|clock offset error| (ps)")
    ax.set_title("Outdoors: the ground's reflection")
    RF._subtitle(ax, "24 dBi dishes, ground |gamma| 0.3; solid: marks, dotted: carrier phase")
    ax = axs[1]
    labels = [("fdd_separate", "FDD, two antennas (as built)"), ("fdd_one", "FDD, one antenna (diplexer)"),
              ("tdd_separate", "TDD, two antennas"), ("tdd_one", "TDD, one antenna (T/R switch)")]
    names = list(res["rooms"])
    y0 = np.arange(len(labels))[::-1] * 1.0
    for k, (name, col) in enumerate(zip(names, (RF.BLUE, RF.ORANGE))):
        rows = res["rooms"][name]
        for m, (meth, hatch) in enumerate(((0, None), (1, "///"))):
            vals = [pct([r[a][meth] for r in rows], 90) for a, _ in labels]
            yy = y0 + 0.3 - (2 * k + m) * 0.2
            for yv, v in zip(yy, vals):
                if v < 1e-3:
                    continue
                ax.barh(yv, v, height=0.18, left=0.01, color=col if m == 0 else "white", edgecolor=col,
                        hatch=hatch, lw=0.8)
                ax.text(v * 1.15, yv, "%.3g" % v, va="center", fontsize=7.5, color=RF.INK2)
    for (a, lab), yv in zip(labels, y0):
        ax.text(0.0085, yv + 0.43, lab, fontsize=9, color=RF.INK, va="bottom")
    ax.text(0.012, y0[-1] - 0.05, "0: reflections cancel (reciprocity)", fontsize=9, color=RF.AQUA, va="center")
    ax.set_xscale("log")
    ax.set_xlim(0.008, 1000)
    ax.set_yticks([])
    ax.set_ylim(-0.6, 3.9)
    ax.set_xlabel("90th percentile |clock offset error| (ps)")
    ax.set_title("Across a room, 8 m apart")
    RF._subtitle(ax, "%d random rooms; blue horns 15 dBi, orange dishes 24 dBi; filled marks, hatched carrier phase"
                 % len(res["rooms"][names[0]]))
    ax = axs[2]
    w = res["walk"]
    y = np.array([r["y"] for r in w])
    code = np.array([r["fdd_separate"][0] for r in w])
    car = np.array([r["fdd_separate"][1] for r in w])
    ax.plot(y, code, color=RF.BLUE, lw=0.5, alpha=0.6)
    k = int(round(0.5 / (y[1] - y[0])))
    sm = np.convolve(code, np.ones(2 * k + 1) / (2 * k + 1), mode="same")
    ax.plot(y[k:-k], sm[k:-k], color=RF.BLUE, lw=2.0)
    ax.plot(y, car, color=RF.ORANGE, lw=1.0)
    ax.axhline(0, color=RF.AQUA, lw=1.6)
    ax.text(3.1, 30, "marks, FDD:\neach instant (thin),\nover 1 s (thick)", color=RF.BLUE, fontsize=8.5, va="center")
    ax.text(3.1, -8, "carrier phase, FDD", color=RF.ORANGE, fontsize=8.5, va="center")
    ax.text(3.1, 2.5, "TDD, one antenna: 0", color=RF.AQUA, fontsize=8.5, va="center")
    ax.set_xlim(-3.1, 5.2)
    ax.set_ylim(-60, 60)
    ax.set_xlabel("the person's distance from the line of sight (m)")
    ax.set_ylabel("clock offset error (ps)")
    ax.set_title("A person crossing the link")
    RF._subtitle(ax, "1 m^2, halfway along 8 m, at 1 m/s; horns, two each")
    RF._source(fig, "sim/twtt/multipath.py: image method to second order; the mark centre through the board's chain "
               "(sim/twtt/chain.py) at 5.8 GHz (A to B) and 5.3 GHz (B to A). Shadowing by the person not modelled.")
    fig.tight_layout()
    RF._save(fig, "twtt_multipath")


if __name__ == "__main__":
    main()
