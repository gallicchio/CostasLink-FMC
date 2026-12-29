#!/usr/bin/env python3
"""tdd.py: two stations taking turns on one carrier through rev C's transmit/receive switch: the slots, the noise against slot
length and distance, the push of the LO by the mute, and what the transmitter's own leak does.

    ~/.local/micromamba/envs/em/bin/python sim/twtt/revc/tdd.py            (about a minute, 0.6 GB)

Times: HMC8038 RF settling 170 ns (its sheet, table 1); ADL5375 output disable, off 100 ns (10 % of the envelope), on 220 ns (90 %)
(its sheet). Clocks: station_clock.py's Si549 and LMK1D1204, and four synthesizers' own noise. Marks: sim/twtt/chain.py, the board's
chain as laid, at 5.25 GHz (400 noisy marks a point, as edge_timing.py does). Levels: +20 dBm at the 5 x 5 grid's corner, the idle 11 dB
under it, 3 dB noise figure (README); each switch 0.9 dB (its sheet); 24 dBi dishes over 100 m, horns of 15 dBi at 8 m.
"""
import numpy as np

import common as K
import station_clock as SC

T_SW, T_OFF, T_ON = 170e-9, 100e-9, 220e-9
MARK_EVERY = 200e-9                                    # docs/TIME_TRANSFER.md 2.3: a hundred marks in 20 us
STAMP = 6e-12
FC = K.F525
CORNER, IDLE_BELOW, NF, SWITCH = 20.0, 11.0, 3.0, 0.9
DT = 1e-6
SLOTS = (10e-6, 20e-6, 50e-6, 100e-6, 200e-6, 500e-6, 1e-3)
DIST = (8.0, 300.0, 1000.0, 3000.0)


def path_db(d):
    """loss jack to jack, antennas and both switches in"""
    return K.fspl(d, FC) - 2 * (15.0 if d < 100 else 24.0) + 2 * SWITCH


def snr200(d):
    return CORNER - IDLE_BELOW - path_db(d) - (K.KT + 10 * np.log10(200e6) + NF)


def marks():
    """One mark's centre, ps rms, against the idle's signal to noise in 200 MHz, at 5.25 and 5.75 GHz"""
    import chain
    out = {}
    for fc in (K.F525, K.F575):
        S = chain.setup(fc, n=4096)
        rng = np.random.default_rng(7)
        rows = []
        for snr in (25, 30, 35, 38, 40, 45, 50, 55):
            sg = chain.sigma_for(S, snr)
            c = []
            for _ in range(400):
                r, f = chain.crossings(S, chain.pulse(S, 20.0, sigma=sg, rng=rng), S["A"] + 0.5, 20.0)
                if r and f:
                    c.append((r + f) / 2)
            rows.append((snr, float(np.std(c) * 1e3)))
        out["%.2f GHz" % (fc / 1e9)] = rows
    return out


def guard(tau, mute):
    """From the end of one station's slot to the start of the other's: the last of it must have arrived (tau), then the switch
    settles and, if it was muted, the modulator comes back. 50 ns for the clocks' and lines' own spread (GUESS)."""
    return tau + max(T_SW, T_ON if mute else 0.0) + 50e-9


def series(s_of_f, n, rng):
    """A time series (s) of n points DT apart with the one-sided spectrum s_of_f"""
    f = np.fft.rfftfreq(n, DT)
    a = np.zeros(len(f), complex)
    a[1:] = np.sqrt(s_of_f(f[1:]) * n / DT / 4) * (rng.standard_normal(len(f) - 1) + 1j * rng.standard_normal(len(f) - 1))
    return np.fft.irfft(a, n)


def exchange(x_a, x_b, n_at, n_ar, n_bt, n_br, slot, tau, g, cum=None):
    """The two-way estimate of A less B, frame by frame, from the averages of the carrier's phase over the useful part of each slot;
    and the true mean of A less B over the same frame. Order A, B, B, A."""
    m = len(x_a)
    cs = {k: np.concatenate([[0], np.cumsum(v)]) for k, v in dict(xa=x_a, xb=x_b, at=n_at, ar=n_ar, bt=n_bt, br=n_br).items()}

    def mean(k, t0, t1):
        i0, i1 = t0 / DT, t1 / DT
        c = cs[k]
        return (np.interp(i1, np.arange(m + 1), c) - np.interp(i0, np.arange(m + 1), c)) / (i1 - i0)
    frame = 4 * (slot + g)
    t0 = np.arange(int((m * DT - 2 * tau) / frame) - 1) * frame
    est = 0
    for k, who in enumerate("ABBA"):
        s, e = t0 + k * (slot + g), t0 + k * (slot + g) + slot
        if who == "A":
            est = est + mean("xa", s, e) + mean("at", s, e) - mean("xb", s + tau, e + tau) - mean("br", s + tau, e + tau)
        else:
            est = est - (mean("xb", s, e) + mean("bt", s, e) - mean("xa", s + tau, e + tau) - mean("ar", s + tau, e + tau))
    return est / 4, mean("xa", t0, t0 + frame) - mean("xb", t0, t0 + frame), frame


def main():
    res = dict(slots={}, links={}, noise=[], push=[], leak=[])
    mk = marks()
    res["mark_noise_ps"] = mk
    print("ONE MARK'S CENTRE, ps rms (S/N in 200 MHz, dB):", {k: [(s, round(v, 1)) for s, v in r] for k, r in mk.items()})
    mark_ps = lambda snr: float(np.exp(np.interp(snr, [r[0] for r in mk["5.25 GHz"]], np.log([r[1] for r in mk["5.25 GHz"]]))))
    rng = np.random.default_rng(5)
    n = 1 << 22
    f0 = SC.F
    s_clk = SC.si549() + SC.lmk1d()
    _, own, _ = SC.synth(FC, s_clk)
    # below 20 Hz the exchange steers the difference away; what is asked here is what the turns add
    clk = lambda f: np.interp(np.log(f), np.log(f0), s_clk) / (1 + (20.0 / f) ** 2) ** 2
    syn = lambda f: np.interp(np.log(f), np.log(f0), own)
    zero = np.zeros(n)
    xa, xb = series(clk, n, rng), series(clk, n, rng)
    ns = [series(syn, n, rng) for _ in range(4)]
    print("THE LINKS")
    for d in DIST:
        tau = d / K.C0
        res["links"]["%g m" % d] = dict(flight_us=tau * 1e6, path_db=path_db(d), snr200_db=snr200(d), mark_ps=mark_ps(snr200(d)),
                                        guard_us_muted=guard(tau, True) * 1e6, guard_us_not_muted=guard(tau, False) * 1e6)
        print("  %5g m: flight %.3f us, path %.1f dB with both switches, S/N %.1f dB, a mark %.1f ps; guard %.2f us with the mute, %.2f without"
              % (d, tau * 1e6, path_db(d), snr200(d), mark_ps(snr200(d)), guard(tau, True) * 1e6, guard(tau, False) * 1e6))
    print("NOISE AGAINST THE SLOT (order A B B A, muted in receive slots): share of the time in use; marks and carrier, ps")
    for d in DIST:
        tau = d / K.C0
        g = guard(tau, True)
        for slot in SLOTS:
            frame = 4 * (slot + g)
            use = 4 * slot / frame
            per = np.hypot(mark_ps(snr200(d)), STAMP * 1e12 / np.sqrt(2))
            each = 2 * slot / MARK_EVERY / frame                         # marks a second, each way
            marks_1s = per / np.sqrt(each) / np.sqrt(2)
            marks_1ms = marks_1s * np.sqrt(1e3)
            e1, t1, _ = exchange(xa, xb, zero, zero, zero, zero, slot, tau, g)
            e2, t2, _ = exchange(xa, xb, *ns, slot, tau, g)
            m = max(1, int(round(10e-3 / frame)))
            av = lambda v: v[:len(v) // m * m].reshape(-1, m).mean(1)
            cn0 = snr200(d) + 10 * np.log10(200e6)
            therm = np.sqrt(1 / (2 * 10 ** (cn0 / 10) * use / 2) / 2) / (2 * np.pi * FC) * 1e12      # 1 s, both ways halved, unfolded
            row = dict(d=d, slot_us=slot * 1e6, frame_us=frame * 1e6, in_use=use, marks_each_way_per_s=each, marks_ps_1ms=marks_1ms, marks_ps_1s=marks_1s,
                       turns_ps_per_frame=float(np.std(e1 - t1) * 1e12), carrier_ps_per_frame=float(np.std(e2 - t2) * 1e12), carrier_ps_10ms=float(np.std(av(e2 - t2)) * 1e12),
                       averaged_over_ms=m * frame * 1e3, carrier_thermal_ps_1s=float(therm))
            res["noise"].append(row)
            print("  %5g m, slot %5.0f us: %3.0f %% | marks %.2f in 1 ms, %.4f in 1 s | carrier: taking turns %.3f a frame; with the synthesizers %.3f a frame, %.3f in %.0f ms; thermal alone %.6f in 1 s"
                  % (d, slot * 1e6, 100 * use, marks_1ms, marks_1s, row["turns_ps_per_frame"], row["carrier_ps_per_frame"], row["carrier_ps_10ms"], m * frame * 1e3, therm))
    # the push: the station's reference runs `ppb` faster while its modulator is on (rev A, 7 to 16 ppb; there on the TCXO)
    print("THE PUSH, if rev C's station clock took it as rev A's reference did: both stations alike; and one station pushed, the other not")
    for d in (300.0, 1000.0, 3000.0):
        tau = d / K.C0
        g = guard(tau, True)
        for slot in (20e-6, 100e-6, 1e-3):
            dt = 20e-9 if slot < 5e-4 else 200e-9
            frame = 4 * (slot + g)
            nfr = 6
            t = np.arange(int(round(nfr * frame / dt))) * dt
            ph = t % frame
            k = np.minimum((ph / (slot + g)).astype(int), 3)
            inside = ph - k * (slot + g) < slot
            on = {"A": np.isin(k, (0, 3)) & inside, "B": np.isin(k, (1, 2)) & inside}
            row = dict(d=d, slot_us=slot * 1e6)
            for ppb in (7.0, 16.0):
                x = {}
                for w in "AB":
                    y = on[w] * ppb * 1e-9
                    y = y - y.mean()
                    x[w] = np.cumsum(y) * dt
                for both in (True, False):
                    xb_ = x["B"] if both else 0 * x["B"]
                    fr = np.arange(1, nfr - 1) * frame
                    mean = lambda v, a, b: np.array([np.interp(np.linspace(p, q, 400), t, v).mean() for p, q in zip(a, b)])
                    est = 0
                    for j, w in enumerate("ABBA"):
                        s, e = fr + j * (slot + g), fr + j * (slot + g) + slot
                        est = est + ((mean(x["A"], s, e) - mean(xb_, s + tau, e + tau)) if w == "A" else (mean(x["A"], s + tau, e + tau) - mean(xb_, s, e)))
                    err = est / 4 - mean(x["A"] - xb_, fr, fr + frame)
                    row["%s_%g_ppb_ps" % ("both" if both else "one", ppb)] = float(np.mean(err) * 1e12)
                row["swing_%g_ppb_ps" % ppb] = float(np.ptp(x["A"] - x["B"]) * 1e12)
            res["push"].append(row)
            print("  %5g m, slot %5.0f us: the clocks' difference swings %.2f to %.2f ps within a frame; error of the exchange, both pushed %+.3f to %+.3f ps, one pushed %+.3f to %+.3f"
                  % (d, slot * 1e6, row["swing_7_ppb_ps"], row["swing_16_ppb_ps"], row["both_7_ppb_ps"], row["both_16_ppb_ps"], row["one_7_ppb_ps"], row["one_16_ppb_ps"]))
    # the leak: a copy of the own carrier in the own receiver, a = its amplitude over the far station's. The phase it bends: a rad at most.
    # The clock: (e_A - e_B)/2 with e = a sin(any angle)/(2 pi f): rms a/(4 pi f), at most a/(2 pi f)
    print("THE OWN CARRIER'S LEAK: ps rms over the path's phase (the most is twice that). Far station at the corner's power, or on the idle")
    modulator_gain = CORNER - (-3.0)                                        # -3 dBm at the modulator is the corner (DESIGN_NOTES 6.3)
    choices = [
        ("plan's sum: leak 40 dB under full power, 60 dB switch", CORNER - 40 - 60),
        ("muted (-53 dBm, the sheet at 2.15 GHz), switch 51 dB", -53 + modulator_gain - 51),
        ("muted, leak 20 dB worse at 5 GHz (GUESS), switch 51 dB", -33 + modulator_gain - 51),
        ("muted, leak 20 dB worse at 5 GHz (GUESS), switch 40 dB", -33 + modulator_gain - 40),
        ("on, zero baseband nulled to 40 dB, switch 51 dB", CORNER - 40 - 51),
        ("on, zero baseband nulled to 40 dB, switch 40 dB", CORNER - 40 - 40),
        ("on, zero baseband not nulled (-19.5 dBm), switch 51 dB", -19.5 + modulator_gain - 51),
        ("on, zero baseband not nulled (-19.5 dBm), switch 40 dB", -19.5 + modulator_gain - 40)]
    for name, leak in choices:
        row = dict(choice=name, leak_at_receiver_dbm=leak)
        for d in (300.0, 1000.0):
            for tx, lab in ((CORNER, "full"), (CORNER - IDLE_BELOW, "idle")):
                a = 10 ** ((leak - (tx - path_db(d))) / 20)
                row["%g m, %s power" % (d, lab)] = a / (4 * np.pi * FC) * 1e12
        res["leak"].append(row)
        print("  %-58s %6.1f dBm: " % (name, leak) + ", ".join("%s %.3f" % (k, v) for k, v in row.items() if k.endswith("power")))
    # the plan's own arithmetic (TIME_TRANSFER_OPTIONS section 2): 5.8 GHz, no switch loss, both at full power
    for d in (8.0, 300.0, 1000.0):
        a = 10 ** ((-100 + 20 * np.log10(4 * np.pi * d * 5.8e9 / K.C0) - 2 * (15 if d < 100 else 24)) / 20)
        res.setdefault("plan_arithmetic_ps", {})["%g m" % d] = a / (4 * np.pi * 5.8e9) * 1e12
    print("  the documents' own sum again, 100 dB in all, equal powers, 5.8 GHz:", {k: round(v, 3) for k, v in res["plan_arithmetic_ps"].items()})
    K.dump("tdd.json", res)


if __name__ == "__main__":
    main()
