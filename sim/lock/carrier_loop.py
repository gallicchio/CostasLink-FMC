#!/usr/bin/env python3
"""carrier_loop.py: how this board's carrier loop locks, simulated, beside what rev A's analog Costas loop measured.

    ~/.local/micromamba/envs/em/bin/python sim/lock/carrier_loop.py

The loop is PLAN.md 3.5's and NEXT_BOARD_PLAN.md 4.2's (the plan in ~/pcbs/CostasLink-PYNQ-Z2): the FPGA reads I and Q
from the AD9251 at 80 MS/s and steers the VCXO through the DAC8551; the receive synthesizer multiplies the VCXO by 232
to the LO. As simulated here (the gateware is not written; this is its design):

  acquire   a 1024-point FFT of 250 ns means of the samples (4 MS/s, +-2 MHz, 256 us) finds the beat; the DAC jumps
            by it; after 60 us the FFT is taken again, and the two give the VCXO's gain (Hz a code), so the next jump
            lands. Below 2 kHz the phase loop takes over.
  pull in   a phase lock on the mean of every sample: atan2 of the 1 us mean, a PI loop with its crossover at 3 kHz
            and its zero at 750 Hz, its gain scaled by the measured VCXO gain. One lock point: I > 0.
  track     once the tracking detector, read alongside, has stayed under 0.2 rad for 50 us with the mean's phase over
            ~128 us under 0.15 rad (the mean has only the one zero; the trackers have false ones), one of: 'all' (the same), 'gated' (only the samples
            in the idle's windows, with both neighbours there too: the loop holds during a symbol), 'dd' (decision
            directed: each sample against its nearest point of the grid, the Costas loop's generalisation). While
            tracking, the mean's phase over ~0.5 ms is watched; past 0.35 rad the loop falls back to pulling in.

The parts: the VCXO is rev A's (SX3V25, C5179998), measured there at 410 kHz/V at 5.2 GHz (LOCK.md 1), so 457 kHz/V
at 5.8 GHz; its modulation bandwidth the data sheet's minimum, 15 kHz; R631 and C611 (1 us); the MAX2871's loop with
rev A's filter and charge pump (design_review/Claude_Prompt31/pll.py there), at a VCO gain of 60 MHz/V; the DAC8551's
16 bits from 3.3 V (23 Hz a code at the LO), one write every six microseconds, seven from the samples to the new code
(the ADC's 9-clock pipeline, the arithmetic, and 24 bits at the serial bus's 5 MHz: sim/slow_lines.py says why not faster.
Until 2026-12-24 this said one write a microsecond and two of delay, which would have needed a 30 MHz clock on a bus
of 283 mm and nine chips). The signal: the README's trajectories (iq_steps), the idle
on +I at 1/0.98 steps, a PRBS of messages each held 300 ns of a 500 ns slot (rev A's demo, DEMO_COURTYARD 12), and the
receiver's noise across the lab (readme_figures.lab_snr_db, 38 dB in 200 MHz). Not modelled: the VCXO's and TCXO's
phase noise (neither data sheet gives any), interferers, the level loop (the idle's level is taken as known).

Rev A's side is its measurements: the drift of an unlocked loop against its offset at three carriers
(bringup/data/board_A/weekend/pullin_*.json, LOCK.md 6), integrated from each starting offset.

Writes docs/images/readme_lock_{loops,pullin,prbs,quality}.png and sim/lock/out/lock.json.
"""
import glob
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "docs"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import readme_figures as RF                                             # noqa: E402

REVA = os.path.expanduser("~/pcbs/CostasLink-PYNQ-Z2")
OUT = os.path.join(HERE, "out")

# ---- the parts
FC = 5.8e9
K_LO = 410e3 / 5.2e9 * FC          # Hz/V at the LO
VREF, BITS = 3.3, 16
LSB = VREF / 2 ** BITS
K_CODE = K_LO * LSB                # Hz a code
CODE_LO, CODE_HI, CODE_MID = int(0.3 / LSB), int(3.0 / LSB), int(1.65 / LSB)
MOD_BW = 15e3
TAU_RC = 100.0 * 10e-9
FS = 80e6
TU = 1e-6
NSUB = 4
SPU = int(round(FS * TU))
DELAY = 7                          # us from the samples to the new code at the DAC
WRITE = 6                          # us between two writes: 24 bits at 5 MHz, the select's two edges and a pause
ICP, N_SYN = 2.5569e-3, 232
C1, C2, C3, R2, R3 = 390e-12, 6.8e-9, 160e-12, 820.0, 2000.0
KVCO = 2 * math.pi * 60e6
# ---- the loop
NFFT, FS_SUB = 1024, 4e6
SETTLE = 60                        # updates (us) after a jump before the next FFT
HANDOFF = 2e3                      # Hz
BW = 3e3                           # the phase loop's crossover
PULL_OK, PULL_FOR = 0.2, 50
START_MAX = (50 + 2 + 10 + 1) * 1e-6 * FC   # the VCXO's +-50 ppm overall (vcxo25.json) and the far TCXO's +-2
                                            # initial, +-10 over temperature at its widest option, +-1 a year (tcxo25.json)
OFF_Q = 0.37 * 410e3 / 5.2e9 * 5.8e9 * 3.3 / 2 ** 16   # the quality runs' offset: 0.37 of a code, between two codes
# ---- the signal
A = 1.0 / 0.98
SLOT, ON = 500e-9, 300e-9


def wrap(a):
    return (np.asarray(a) + np.pi) % (2 * np.pi) - np.pi


# =====================================================================================================================
# the analog chain: DAC volts to the LO's frequency
def syn_tf(kv=KVCO):
    """The MAX2871's closed loop (VCXO to LO, relative): numerator and denominator in s."""
    s = np.poly1d([1.0, 0.0])
    D = (s * C1 * np.poly1d([R3 * C3, 1]) * np.poly1d([R2 * C2, 1]) + s * C2 * np.poly1d([R3 * C3, 1])
         + s * C3 * np.poly1d([R2 * C2, 1]))
    num = ICP / (2 * math.pi) * kv / N_SYN * np.poly1d([R2 * C2, 1])
    return num, s * D + num, s * D            # closed loop num/den, and the open loop's denominator


def chain_tf():
    """DAC volts to the LO's frequency, relative (DC gain 1): R631 into C611, the VCXO's 15 kHz, the synthesizer."""
    num, den, _ = syn_tf()
    den = den * np.poly1d([TAU_RC, 1]) * np.poly1d([1 / (2 * math.pi * MOD_BW), 1])
    return num, den


def chain_ss(dt):
    """chain_tf, sampled with a hold at dt (s), in microseconds inside for conditioning."""
    from scipy import signal
    num, den = chain_tf()
    sc = lambda p: np.array([c * 1e6 ** (p.order - k) for k, c in enumerate(p.coeffs)])    # s = s_us * 1e6
    nu, de = sc(num), sc(den)
    nu, de = nu / de[0], de / de[0]
    a, b, c, d = signal.tf2ss(nu, de)
    ad, bd, cd, dd, _ = signal.cont2discrete((a, b, c, d), dt * 1e6, method="zoh")
    g = (cd @ np.linalg.solve(np.eye(len(ad)) - ad, bd) + dd).item()       # DC gain, made 1 exactly
    return ad, bd[:, 0], cd[0] / g, dd.item() / g


def response(f, delay=True):
    """The FPGA loop's open loop L(f) at the design crossover, and the chain's response."""
    s = 2j * np.pi * f
    num, den = chain_tf()
    h = num(s) / den(s)
    kp = BW                                     # Hz/rad: K * kp
    ki = kp * 2 * np.pi * BW / 4                # Hz/rad/s
    L = 2 * np.pi * (kp + ki / s) / s * h
    if delay:
        L = L * np.exp(-s * (DELAY * TU + WRITE * TU / 2 + WRITE * TU / 2)) * np.sinc(f * WRITE * TU) ** 2
    return L, h


# =====================================================================================================================
# the received signal
def prbs15(n, seed=0x5A5A):
    out = np.empty(n, dtype=np.int8)
    st = seed & 0x7FFF or 1
    for k in range(n):
        b = ((st >> 14) ^ (st >> 13)) & 1
        st = ((st << 1) | b) & 0x7FFF
        out[k] = b
    return out


def grid_points(g):
    return [(i, j) for i in range(-g, g + 1) for j in range(-g, g + 1) if (i, j) != (0, 0)]


def messages(n_slots, g, seed):
    """1 of 8 (3 bits a message) or 1 of 24 (5 bits, 24 and over drawn again), from a PRBS-15."""
    pts = grid_points(g)
    nb = 3 if g == 1 else 5
    bits = prbs15(n_slots * nb * 2 + 1064, seed)
    out, k = [], 1000                                     # past the seed's run of zeros
    while len(out) < n_slots:
        v = int("".join(str(b) for b in bits[k:k + nb]), 2)
        k += nb
        if v < len(pts):
            out.append(pts[v])
    return np.array(out)


STEPS = None


def steps():
    global STEPS
    if STEPS is None:
        STEPS = RF.iq_steps(FC)
    return STEPS


def waveform(msgs, dt, t0_phase=0.0, n=None):
    """I + jQ less the idle at spacing dt (s) for slots of messages from t = 0, through the board's steps."""
    t_ns, sI, sQ = steps()
    span = 30e-9
    kt = np.arange(int(span / dt) + 2) * dt + t0_phase
    hI = np.interp(kt * 1e9, t_ns, sI.real) + 1j * np.interp(kt * 1e9, t_ns, sI.imag)
    hQ = np.interp(kt * 1e9, t_ns, sQ.real) + 1j * np.interp(kt * 1e9, t_ns, sQ.imag)
    dI, dQ = np.diff(np.concatenate([[0], hI])), np.diff(np.concatenate([[0], hQ]))
    n = n or int(round(len(msgs) * SLOT / dt))
    ii, qq = np.zeros(n), np.zeros(n)
    for k, (i, j) in enumerate(msgs):
        a, b = int(round(k * SLOT / dt)), int(round((k * SLOT + ON) / dt))
        if a < n:
            ii[a] += i; qq[a] += j
        if b < n:
            ii[b] -= i; qq[b] -= j
    from scipy.signal import fftconvolve
    li, lq = np.cumsum(ii), np.cumsum(qq)                 # the levels as sent, then through the chain's impulse
    return (fftconvolve(li, dI.real)[:n] + 1j * fftconvolve(li, dI.imag)[:n]
            + fftconvolve(lq, dQ.real)[:n] + 1j * fftconvolve(lq, dQ.imag)[:n])


def sigma_lab():
    S = RF.iq_setup(FC)
    return A / math.sqrt(10 ** (RF.lab_snr_db() / 10) * 200e6 / S["enbw"])


# =====================================================================================================================
# the detectors, on rows of samples
def det(r, mode, g):
    """r: (rows, samples). Returns the phase error per row, NaN where a gated row has no idle samples."""
    if mode == "all":
        return np.angle(r.mean(axis=1))
    if mode == "gated":
        ok = (np.abs(r.real - A) < 0.5) & (np.abs(r.imag) < 0.5)
        gd = ok.copy()
        gd[:, 1:] &= ok[:, :-1]
        gd[:, :-1] &= ok[:, 1:]
        m = gd.sum(axis=1)
        z = (r * gd).sum(axis=1)
        e = np.angle(z)
        e[m < 4] = np.nan
        return e
    if mode == "dd":
        i = np.clip(np.round(r.real - A), -g, g)
        j = np.clip(np.round(r.imag), -g, g)
        dh = (A + i) + 1j * j
        return (r * np.conj(dh)).imag.sum(axis=1) / (np.abs(dh) ** 2).sum(axis=1)
    raise ValueError(mode)


# =====================================================================================================================
def simulate(off0, g=1, mode="gated", t_end=3e-3, seed=1, gain=1.0, acquire=True, sigma=None, data=True, bw=BW,
             theta0=None, start=None):
    """One run. off0: the LO's offset from the carrier at the DAC's mid code (Hz). gain: the VCXO's true gain over
    the nominal. Returns a dict of the record (per update and per substep) and the events."""
    rng = np.random.default_rng(seed)
    nU = int(round(t_end / TU))
    ns = nU * SPU
    n_slots = int(math.ceil(ns / FS / SLOT)) + 1
    msgs = messages(n_slots, g, seed) if data else np.zeros((n_slots, 2), dtype=int)
    d = waveform(msgs, 1 / FS, t0_phase=4e-9, n=ns)
    sig = sigma_lab() if sigma is None else sigma
    noise = sig * (rng.standard_normal(ns) + 1j * rng.standard_normal(ns))
    ad, bd, cd, dd = chain_ss(TU / NSUB)
    x = np.zeros(len(ad))
    theta = rng.uniform(-np.pi, np.pi) if theta0 is None else theta0
    code = CODE_MID
    queue = [CODE_MID] * DELAY
    khat = K_CODE
    state = start or ("acq" if acquire else "pull")
    buf = []
    settle_until = 0
    prev = None
    acc = float(code)
    good = 0
    since = []
    ema = watch = 0.0
    hann = np.hanning(NFFT)
    rec_th = np.zeros(nU)
    rec_off = np.zeros(nU)
    sub_th0 = np.zeros(nU * NSUB)
    sub_off = np.zeros(nU * NSUB)
    events = []
    per = SPU // NSUB
    ramp = np.arange(1, per + 1) / FS
    for u in range(nU):
        applied = queue.pop(0)
        v = (applied - CODE_MID) * LSB
        th = np.empty(SPU)
        for k in range(NSUB):
            x = ad @ x + bd * v
            off = off0 + gain * K_LO * (cd @ x + dd * v)
            sub_th0[u * NSUB + k] = theta
            sub_off[u * NSUB + k] = off
            seg = theta - 2 * np.pi * off * ramp
            th[k * per:(k + 1) * per] = seg
            theta = seg[-1]
        theta = (theta + np.pi) % (2 * np.pi) - np.pi
        r = np.exp(1j * th) * (A + d[u * SPU:(u + 1) * SPU]) + noise[u * SPU:(u + 1) * SPU]
        rec_th[u] = theta
        rec_off[u] = off
        if state == "acq":
            if u >= settle_until:
                buf.extend(r.reshape(-1, int(FS / FS_SUB)).mean(axis=1))
            if len(buf) >= NFFT:
                z = np.array(buf[:NFFT]) * hann
                buf = []
                X = np.abs(np.fft.fft(z)) + 1e-30
                kpk = int(np.argmax(X))
                a_, b_, c_ = np.log(X[kpk - 1]), np.log(X[kpk]), np.log(X[(kpk + 1) % NFFT])
                dlt = 0.5 * (a_ - c_) / (a_ - 2 * b_ + c_)
                fb = np.fft.fftfreq(NFFT, 1 / FS_SUB)[kpk] + dlt * FS_SUB / NFFT
                mask = np.ones(NFFT, bool)
                mask[[(kpk + q) % NFFT for q in range(-3, 4)]] = False
                ratio = 20 * np.log10(X[kpk] / X[mask].max())
                off_est = -fb
                if prev is not None and code != prev[1]:
                    k_ = (off_est - prev[0]) / (code - prev[1])
                    if 0.25 < abs(k_) / K_CODE < 4:
                        khat = k_
                events.append(dict(t=u * TU, kind="fft", off_est=off_est, off=off, khat=khat, ratio_db=ratio))
                if abs(off_est) < HANDOFF:
                    state, acc, good = "pull", float(code), 0
                    events.append(dict(t=u * TU, kind="handoff"))
                else:
                    prev = (off_est, code)
                    code = int(np.clip(code - round(off_est / khat), CODE_LO, CODE_HI))
                    settle_until = u + SETTLE
                    events.append(dict(t=u * TU, kind="jump", code=code))
        else:
            e_all = det(r[None, :], "all", g)[0]
            ema += (e_all - ema) / 128.0                  # the mean's phase over ~128 us: one zero, the true lock
            if state == "pull":
                e = e_all
                if mode != "all":
                    et = det(r[None, :], mode, g)[0]      # the tracking detector, read alongside: clean once near
                    near = not np.isnan(et) and abs(et) < PULL_OK and abs(ema) < 0.15
                    good = good + 1 if near else 0
                    if good >= PULL_FOR:
                        state, watch = "track", ema
                        events.append(dict(t=u * TU, kind="track"))
            else:
                e = det(r[None, :], mode, g)[0]
                watch += (e_all - watch) / 512.0          # the lock watch: the mean's phase over ~0.5 ms
                if abs(watch) > 0.35:
                    state, good = "pull", 0
                    events.append(dict(t=u * TU, kind="fallback"))
            if not np.isnan(e):
                kp = bw / khat
                ki = kp * 2 * np.pi * bw / 4 * TU
                acc += ki * e
                since.append(e)
                if u % WRITE == 0:                    # the proportional part from the mean since the last write
                    code = int(np.clip(round(acc + kp * sum(since) / len(since)), CODE_LO, CODE_HI))
                    since.clear()
        queue.append(code if u % WRITE == 0 else queue[-1])
    bad = np.where((np.abs(rec_th) > math.radians(5)) | (np.abs(rec_off) > 500))[0]
    t_lock = None if len(bad) and bad[-1] == nU - 1 else ((bad[-1] + 1) * TU if len(bad) else 0.0)
    return dict(th=rec_th, off=rec_off, sub_th0=sub_th0, sub_off=sub_off, events=events, t_lock=t_lock, msgs=msgs,
                g=g, khat=khat, gain=gain, off0=off0)


def theta_at(run, t):
    """The phase error at times t (s), from the substeps' record."""
    dts = TU / NSUB
    k = np.clip((t / dts).astype(int), 0, len(run["sub_th0"]) - 1)
    return run["sub_th0"][k] - 2 * np.pi * run["sub_off"][k] * (t - k * dts)


def render(run, t0, span, dt=0.1e-9, seed=7, sigma=None):
    """The received I, Q at a scope's resolution over [t0, t0 + span] (s), at the run's phase error."""
    rng = np.random.default_rng(seed)
    s0 = int(t0 / SLOT)
    s1 = int(math.ceil((t0 + span) / SLOT)) + 1
    msgs = run["msgs"][max(s0 - 1, 0):s1]
    base = max(s0 - 1, 0) * SLOT
    n = int(round((s1 - max(s0 - 1, 0)) * SLOT / dt))
    d = waveform(msgs, dt, n=n)
    t = base + np.arange(n) * dt
    k = (t >= t0) & (t < t0 + span)
    t, d = t[k], d[k]
    sig = sigma_lab() if sigma is None else sigma
    S = RF.iq_setup(FC)
    m = len(t)
    f = np.fft.fftfreq(m, dt)
    import baseband as BB                                # the arms; iq_setup has put sim/ on the path
    pole = BB.receive(f)
    nz = []
    for _ in range(2):
        w = np.fft.ifft(np.fft.fft(rng.standard_normal(m)) * pole).real
        nz.append(w / w.std() * sig)
    return np.exp(1j * theta_at(run, t)) * (A + d) + nz[0] + 1j * nz[1]


# =====================================================================================================================
# rev A, measured
def reva_maps():
    out = {}
    for m in (5000, 5200, 5500):
        fs = sorted(glob.glob(os.path.join(REVA, "bringup", "data", "board_A", "weekend", "pullin_%d_*.json" % m)))
        if not fs:
            continue
        rows = sorted(json.load(open(fs[-1]))["rows"], key=lambda r: r["offset_khz"])
        out[m] = (np.array([r["offset_khz"] for r in rows], float), np.array([r["rate_v_s"] for r in rows]))
    return out


def reva_fate(m, x, y, start_khz):
    """Integrate d(offset)/dt = K_o(m) * rate(offset) from start: ('lock', s) or ('false', kHz) or ('rail', kHz)."""
    ko = 410.0 * m / 5200.0                                 # kHz/V at the carrier m (the VCXO's fraction scales)
    rails = (-672.0 * m / 5200.0, 578.0 * m / 5200.0)       # LOCK.md 1's VC range at 5.2 GHz, scaled
    f, t = float(start_khz), 0.0
    for _ in range(200000):
        if abs(f) < 3.0:
            return "lock", t
        rate = np.interp(f, x, y)
        df = ko * rate                                      # kHz/s
        if abs(df) < 1e-3:
            return "false", f
        h = min(0.3 / abs(df), 0.01)
        f += df * h
        t += h
        if f <= rails[0] or f >= rails[1]:
            return "rail", f
        if t > 60:
            return "false", f
    return "false", f


# =====================================================================================================================
def figures():
    plt = RF._plt()
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.lines import Line2D
    os.makedirs(OUT, exist_ok=True)
    R = {}
    cmap = LinearSegmentedColormap.from_list("persist", RF.SEQ)

    # ---- 1. the loops nested: closed-loop responses ------------------------------------------------------------------
    f = np.logspace(2, 7, 600)
    s = 2j * np.pi * f
    fig, ax = plt.subplots(figsize=(10.5, 4.6))
    syn = {}
    for kv, ls in ((40e6, ":"), (60e6, "-"), (130e6, "--")):
        num, den, od = syn_tf(2 * np.pi * kv)
        T = num(s) / den(s)
        G = num(s) / od(s)
        kc = np.argmin(np.abs(np.abs(G) - 1))
        syn[kv] = (f[kc], 180 + math.degrees(np.angle(G[kc])))
        ax.semilogx(f, 20 * np.log10(np.abs(T)), color=RF.ORANGE, lw=1.6, ls=ls,
                    label="receive synthesizer, VCO %d MHz/V: crossover %.0f kHz, margin %.0f°" % (
                        kv / 1e6, f[kc] / 1e3, syn[kv][1]))
    vc = 1 / (1 + s * TAU_RC) / (1 + s / (2 * np.pi * MOD_BW))
    ax.semilogx(f, 20 * np.log10(np.abs(vc)), color=RF.INK2, lw=1.4, label="the VCXO's control (its 15 kHz minimum, R631 and C611)")
    L, h = response(f)
    H = L / (1 + L)
    kc = np.argmin(np.abs(np.abs(L) - 1))
    pm = 180 + math.degrees(np.angle(L[kc]))
    f3 = f[np.argmin(np.abs(20 * np.log10(np.abs(H)) + 3))]
    ax.semilogx(f, 20 * np.log10(np.abs(H)), color=RF.BLUE, lw=2.2,
                label="this board's carrier loop in the FPGA: crossover %.1f kHz, margin %.0f°, -3 dB at %.1f kHz" % (
                    f[kc] / 1e3, pm, f3 / 1e3))
    wn = 2 * np.pi * 2.9e3
    for z, ls, lab in ((0.69, "-", "rev A's analog Costas loop: 2.9 kHz, damping 0.69 (its design; 2.8 to 4.5 kHz measured)"),):
        Ha = (2 * z * wn * s + wn ** 2) / (s ** 2 + 2 * z * wn * s + wn ** 2)
        ax.semilogx(f, 20 * np.log10(np.abs(Ha)), color=RF.AQUA, lw=1.6, ls=ls, label=lab)
    ax.set_ylim(-40, 8)
    ax.set_xlim(1e2, 3e6)
    ax.set_xlabel("Hz")
    ax.set_ylabel("closed-loop response, dB")
    ax.set_title("The carrier loop, the VCXO and the synthesizer: each well inside the next")
    RF._subtitle(ax, "the carrier loop steers the VCXO, and the synthesizer multiplies it by 232 to the LO with a loop "
                 "25 times faster")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), fontsize=8.3, ncol=2)
    R["loops"] = dict(fpga_crossover_hz=float(f[kc]), fpga_margin_deg=pm, fpga_3db_hz=float(f3),
                      synth={("%d" % (k / 1e6)): dict(crossover_hz=float(v[0]), margin_deg=v[1]) for k, v in syn.items()})
    RF._save(fig, "readme_lock_loops", png=True, dpi=130)

    # ---- 2. pull-in: time to lock against the starting offset; the detectors' lock points ----------------------------
    maps = reva_maps()
    fates = {}
    starts = np.arange(-400, 401, 5)
    for m, (x, y) in maps.items():
        fates[m] = [(sk,) + reva_fate(m, x, y, sk) for sk in starts]
    rng = np.random.default_rng(11)
    fpga = []
    for k, o in enumerate(np.arange(-550e3, 551e3, 50e3)):
        gn = rng.uniform(0.8, 1.2)
        run = simulate(o, g=1, mode="gated", t_end=3e-3, seed=100 + k, gain=gn)
        ffts = [e for e in run["events"] if e["kind"] == "fft"]
        fpga.append(dict(off0=o, gain=gn, t_lock=run["t_lock"], ffts=len(ffts),
                         min_ratio_db=min(e["ratio_db"] for e in ffts) if ffts else None))
        print("  FPGA from %+5.0f kHz (VCXO gain x %.2f): locked at %s ms, %d FFTs, carrier %.0f dB over the rest" % (
            o / 1e3, gn, "%.2f" % (run["t_lock"] * 1e3) if run["t_lock"] is not None else "never", len(ffts),
            fpga[-1]["min_ratio_db"] or 0))
    R["pullin_fpga"] = fpga
    R["pullin_reva"] = {str(m): [dict(start_khz=float(a), fate=b, value=float(c)) for a, b, c in v] for m, v in fates.items()}

    fig = plt.figure(figsize=(15.5, 6.6))
    gs = fig.add_gridspec(2, 3, width_ratios=[1.8, 1, 1], hspace=0.75, wspace=0.32, top=0.8)
    ax = fig.add_subplot(gs[:, 0])
    cols = {5000: RF.AQUA, 5200: RF.ORANGE, 5500: "#b5651d"}
    for m, fl in fates.items():
        xs = np.array([a_ for a_, b_, c_ in fl if b_ == "lock"])
        ys = np.array([c_ for a_, b_, c_ in fl if b_ == "lock"])
        o = np.argsort(xs)
        ax.plot(xs[o], np.maximum(ys[o], 1e-4), ".", ms=4, color=cols[m],
                label="rev A at %.1f GHz: its measured drift, integrated" % (m / 1e3))
    has = lambda fl, k: any(b_ == k for _, b_, _ in fl)
    lo_false = min(min(a_ for a_, b_, c_ in fl if b_ == "false") for fl in fates.values() if has(fl, "false"))
    hi_false = max(max(a_ for a_, b_, c_ in fl if b_ == "false") for fl in fates.values() if has(fl, "false"))
    rail = max(max(a_ for a_, b_, c_ in fl if b_ == "rail") for fl in fates.values() if has(fl, "rail"))
    parks = [c_ for fl in fates.values() for a_, b_, c_ in fl if b_ == "false"]
    ax.axvspan(lo_false, hi_false, color=RF.GRID, alpha=0.9, zorder=0)
    ax.axvspan(-620, rail, color="#f3f3f3", zorder=0)
    ax.text((lo_false + hi_false) / 2, 1.3, "rev A parks\nin a false\nlock %.0f to\n%.0f kHz\nbelow" % (
        -max(parks), -min(parks)), ha="center", va="top", fontsize=8.0, color=RF.INK)
    ax.text(-600, 1.3, "rev A runs to its\nbottom rail, and\nstays", ha="left", va="top", fontsize=8.0, color=RF.INK)
    xs = np.array([r_["off0"] / 1e3 for r_ in fpga])
    ys = np.array([r_["t_lock"] if r_["t_lock"] is not None else np.nan for r_ in fpga])
    ax.plot(xs, ys, "o", ms=7, color=RF.BLUE, mec=RF.SURFACE, mew=1.0, zorder=5,
            label="this board, simulated: a 3 x 3 PRBS on, the VCXO's gain 0.8 to 1.2 of nominal")
    for r_ in fpga:
        if r_["t_lock"] is None:
            reach = (CODE_HI - CODE_MID) * K_CODE * r_["gain"] / 1e3
            ax.plot(r_["off0"] / 1e3, 8.0, "x", ms=9, mew=2.2, color=RF.BLUE, zorder=5)
            ax.text(r_["off0"] / 1e3 + 22, 8.0, "out of reach: this VCXO, at %.2f of the nominal gain,\nreaches "
                    "%+.0f kHz" % (r_["gain"], -reach), fontsize=8.0, color=RF.INK, va="center")
    ax.axhline(2.0, color=RF.INK2, lw=1, ls=(0, (4, 3)))
    ax.text(600, 2.3, "rev A's recovery by software: about 2 s", ha="right", va="bottom", fontsize=8.2, color=RF.INK2)
    for v in (-START_MAX / 1e3, START_MAX / 1e3):
        ax.axvline(v, color=RF.AXIS, lw=0.9, ls=":")
    ax.text(START_MAX / 1e3 + 6, 2.2e-4, "the widest a\nstart can be:\n+-%.0f ppm" % (START_MAX / FC * 1e6), fontsize=7.8,
            color=RF.INK2, va="bottom")
    ax.set_yscale("log")
    ax.set_ylim(1.5e-4, 30)
    ax.set_xlim(-620, 620)
    ax.set_xlabel("the LO's offset from the carrier when the loop starts, kHz")
    ax.set_ylabel("time to lock, s")
    ax.set_title("Pull-in: from where, and how fast")
    RF._subtitle(ax, "rev A: from above, or just below; this board: anywhere its VCXO reaches, %.1f to %.1f ms" % (
        np.nanmin(ys) * 1e3, np.nanmax(ys) * 1e3))
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), fontsize=8.2, ncol=1)

    # the detectors' average against a held phase error, a 5 x 5 PRBS on (rev A: BPSK)
    th = np.radians(np.arange(-180, 181, 1))
    nsl = 2000
    msgs = messages(nsl, 2, 3)
    d = waveform(msgs, 1 / FS, t0_phase=4e-9, n=int(nsl * SLOT * FS))
    rows = (A + d)[:len(d) // SPU * SPU].reshape(-1, SPU)
    curves = {}
    for mode in ("all", "gated", "dd"):
        out = []
        for a_ in th:
            e_ = det(np.exp(1j * a_) * rows, mode, 2)
            out.append(np.nanmean(e_) if np.any(~np.isnan(e_)) else np.nan)
        curves[mode] = np.array(out)

    def ups(e_):
        z = []
        for k in range(len(th) - 1):
            if np.isfinite(e_[k]) and np.isfinite(e_[k + 1]) and (e_[k] < 0 <= e_[k + 1] or e_[k] <= 0 < e_[k + 1]):
                z.append(float(np.degrees(th[k] - e_[k] * (th[k + 1] - th[k]) / (e_[k + 1] - e_[k]))))
        return z
    deg = np.degrees(th)
    panels = [("rev A: sign(I) x Q", np.sign(np.cos(th)) * np.sin(th), RF.AQUA, "BPSK PRBS: two locks, 0° and 180°"),
              ("the angle of the mean", curves["all"], RF.BLUE, None),
              ("the idle's samples only", curves["gated"], RF.INK2, None),
              ("decision-directed", curves["dd"], RF.ORANGE, None)]
    R["lock_points"] = {}
    for k, (name, e_, col, sub) in enumerate(panels):
        a2 = fig.add_subplot(gs[k // 2, 1 + k % 2])
        e_ = e_ / np.nanmax(np.abs(e_))
        a2.axhline(0, color=RF.INK2, lw=0.6)
        a2.plot(deg, e_, color=col, lw=1.5)
        z = ups(e_)
        lock = min(z, key=abs) if z and k else 0.0
        false = [v for v in z if abs(v - lock) > 10] if k else []      # within 10°: the lock, wiggled by the average's
                                                                        # own noise (the data's, over 2000 slots)
        if k == 0:
            a2.plot([-180, 180], [0, 0], "o", ms=7, color=RF.AQUA, mec=RF.SURFACE, mew=1.0, zorder=6, clip_on=False)
        for v in false:
            a2.plot(v, 0, "x", ms=7, mew=1.8, color=RF.INK, zorder=6, clip_on=False)
        a2.plot(lock, 0, "o", ms=8, color=RF.BLUE if k else RF.AQUA, mec=RF.SURFACE, mew=1.0, zorder=7)
        R["lock_points"][name] = dict(true=[round(lock, 2)] + ([180.0] if k == 0 else []),
                                      false=[round(v, 1) for v in false])
        a2.set_xlim(-180, 180)
        a2.set_xticks(range(-180, 181, 90))
        a2.set_ylim(-1.2, 1.2)
        a2.set_yticks([-1, 0, 1])
        a2.set_title(name, fontsize=10.5, pad=20)
        RF._subtitle(a2, sub or ("5 x 5 PRBS: the lock" + (", and %d false" % len(false) if false else " alone")))
        if k // 2 == 1:
            a2.set_xlabel("phase error, held, degrees", fontsize=9)
        if k % 2 == 0:
            a2.set_ylabel("average, scaled", fontsize=9)
    fig.text(0.535, 0.975, "Lock points: each detector's average against a held phase error", fontsize=12.5,
             fontweight="bold", color=RF.INK, ha="left", va="top")
    fig.text(0.535, 0.94, "dot: a lock; x: a false one (a stable zero away from the lock)", fontsize=9,
             color=RF.INK2, ha="left", va="top")
    RF._save(fig, "readme_lock_pullin", png=True, dpi=130)

    # ---- 3. locking with a PRBS on: the constellation as it comes in -------------------------------------------------
    run = simulate(250e3, g=1, mode="gated", t_end=2.5e-3, seed=5, gain=1.15)
    ev = run["events"]
    jumps = [e for e in ev if e["kind"] == "jump"]
    hand = [e for e in ev if e["kind"] == "handoff"][0]["t"]
    trk = [e for e in ev if e["kind"] == "track"]
    W = 10e-6
    wins = [(0.0, "before: the LO %+.0f kHz off,\nthe grid spinning" % (run["off0"] / 1e3)),
            (jumps[0]["t"] + SETTLE * TU, "after one FFT and jump:\n%+.1f kHz left" % (
                run["off"][int((jumps[0]["t"] + SETTLE * TU) / TU)] / 1e3)),
            (hand + 2e-6, "the phase loop takes over:\n%+.2f kHz, %.0f° off" % (
                run["off"][int(hand / TU) + 2] / 1e3, math.degrees(run["th"][int(hand / TU) + 2]))),
            (2.5e-3 - W - 1e-6, "locked: %.2f° rms over\nthe last 0.5 ms" % math.degrees(np.sqrt(np.mean(run["th"][-500:] ** 2))))]
    fig = plt.figure(figsize=(14.0, 8.4))
    gs = fig.add_gridspec(2, 4, height_ratios=[1.25, 1.0], hspace=0.42, wspace=0.32)
    ext = (-1.6, 3.6, -2.6, 2.6)
    for c, (t0, lab) in enumerate(wins):
        axp = fig.add_subplot(gs[0, c])
        r = render(run, t0, W)
        H2, xe, ye = np.histogram2d(r.real, r.imag, bins=(260, 260), range=[ext[:2], ext[2:]])
        axp.imshow(np.log1p(H2.T), origin="lower", extent=ext, cmap=cmap, aspect="equal", interpolation="nearest")
        for v in (A - 0.5, A + 0.5):
            axp.axvline(v, color=RF.AXIS, lw=0.7, ls=(0, (3, 3)))
        for v in (-0.5, 0.5):
            axp.axhline(v, color=RF.AXIS, lw=0.7, ls=(0, (3, 3)))
        axp.axhline(0, color=RF.INK2, lw=0.5)
        axp.axvline(0, color=RF.INK2, lw=0.5)
        axp.plot([A + i for i, j in grid_points(1)], [j for i, j in grid_points(1)], "o", ms=5, mfc="none",
                 mec=RF.ORANGE, mew=1.0)
        axp.plot(A, 0, "o", ms=6, color=RF.ORANGE, mec=RF.SURFACE)
        axp.set_xlim(ext[:2]); axp.set_ylim(ext[2:])
        axp.grid(False)
        axp.set_title("%s%.2f ms" % ("t = " if c == 0 else "", t0 * 1e3), fontsize=10.5, pad=30)
        axp.text(0.0, 1.015, lab, transform=axp.transAxes, fontsize=8.6, color=RF.INK2, va="bottom")
        axp.set_xlabel("I, steps")
        if c == 0:
            axp.set_ylabel("Q, steps")
    t_ms = np.arange(len(run["off"])) * TU * 1e3
    axf = fig.add_subplot(gs[1, :2])
    axf.semilogy(t_ms, np.maximum(np.abs(run["off"]), 1.0), color=RF.BLUE, lw=1.6)
    for e in ev:
        if e["kind"] == "fft":
            axf.plot(e["t"] * 1e3, max(abs(e["off_est"]), 1.0), "D", ms=6, color=RF.ORANGE, mec=RF.SURFACE, zorder=5)
    axf.axhline(HANDOFF, color=RF.AXIS, lw=0.9, ls=(0, (3, 3)))
    axf.text(1.2, HANDOFF * 1.35, "the phase loop takes over below 2 kHz", ha="left", fontsize=8.2, color=RF.INK2)
    for t0, _ in wins:
        axf.axvspan(t0 * 1e3, (t0 + W) * 1e3, color=RF.GRID, zorder=0)
    axf.set_ylim(1, 1e6)
    axf.set_xlim(0, t_ms[-1])
    axf.set_xlabel("ms")
    axf.set_ylabel("|the LO's offset|, Hz")
    axf.set_title("The frequency: three FFTs, two jumps", fontsize=10.5)
    RF._subtitle(axf, "orange: what each FFT read; grey: the four windows above")
    axt = fig.add_subplot(gs[1, 2:])
    fast = (np.abs(run["off"]) > 20e3) | (t_ms < (jumps[-1]["t"] + 20e-6) * 1e3)   # a beat past 20 kHz turns
    thp = np.degrees(run["th"])                          # more than 7° a microsecond: one point a microsecond cannot draw it
    thp[fast] = np.nan
    axt.plot(t_ms, thp, color=RF.BLUE, lw=1.0)
    edges = np.flatnonzero(np.diff(np.concatenate([[0], fast.astype(int), [0]])))
    for a_, b_ in zip(edges[0::2], edges[1::2]):
        axt.axvspan(t_ms[a_], t_ms[min(b_, len(t_ms) - 1)], color=RF.GRID, zorder=0)
    axt.text(0.02, -150, "spinning:\n%+.0f kHz,\nthen %+.1f" % (run["off0"] / 1e3, run["off"][int(0.4e-3 / TU)] / 1e3),
             fontsize=8.2, color=RF.INK2)
    axt.axvline(hand * 1e3, color=RF.AXIS, lw=0.9, ls=(0, (3, 3)))
    if trk:
        axt.axvline(trk[0]["t"] * 1e3, color=RF.AXIS, lw=0.9, ls=(0, (3, 3)))
        axt.text(trk[0]["t"] * 1e3 + 0.02, 150, "holding during\nsymbols from here", fontsize=8.2, color=RF.INK2, va="top")
    axt.text(hand * 1e3 - 0.02, 150, "phase loop\non", fontsize=8.2, color=RF.INK2, va="top", ha="right")
    axt.set_ylim(-190, 190)
    axt.set_yticks(range(-180, 181, 90))
    axt.set_xlim(0, t_ms[-1])
    axt.set_xlabel("ms")
    axt.set_ylabel("phase error, degrees")
    axt.set_title("The phase: spinning, then pulled to the one lock", fontsize=10.5)
    RF._subtitle(axt, "locked %s ms after the carrier appeared" % ("%.2f" % (run["t_lock"] * 1e3) if run["t_lock"] else "never"))
    fig.suptitle("Locking with a PRBS on: 3 x 3 messages, each 300 of 500 ns, across the lab (simulated)", x=0.07,
                 ha="left", fontsize=12.5, fontweight="bold", color=RF.INK, y=0.995)
    fig.text(0.07, 0.957, "the receiver's I and Q as a scope's persistence over 10 us; orange circles: the idle and the 8 "
             "messages where they belong; dashed: the idle's windows", fontsize=9, color=RF.INK2, ha="left")
    R["prbs_run"] = dict(off0=run["off0"], gain=run["gain"], t_lock=run["t_lock"],
                         events=[{k: (float(v) if isinstance(v, (float, np.floating)) else v) for k, v in e.items()} for e in ev])
    RF._save(fig, "readme_lock_prbs", png=True, dpi=120)

    # ---- 4. locking quality: what the data does to the phase, 5 x 5 ---------------------------------------------------
    q = {}
    runs = {}
    for mode in ("all", "gated", "dd"):
        rr = simulate(OFF_Q, g=2, mode=mode, t_end=12e-3, seed=21, theta0=0.0, start="track")
        tail = rr["th"][2000:]
        q[mode] = float(np.degrees(np.sqrt(np.mean(tail ** 2))))
        runs[mode] = rr
        print("  5 x 5, %s: %.2f deg rms" % (mode, q[mode]))
    rr = simulate(OFF_Q, g=2, mode="gated", t_end=6e-3, seed=22, theta0=0.0, sigma=0.0, data=False, start="track")
    q["dac_only"] = float(np.degrees(np.sqrt(np.mean(rr["th"][2000:] ** 2))))
    bws = [300.0, 1e3, 3e3, 10e3]
    sweep = {"all": [], "gated": []}
    for b in bws:
        for mode in sweep:
            te = max(12e-3, 40.0 / b)
            rr = simulate(OFF_Q, g=2, mode=mode, t_end=te, seed=31, theta0=0.0, bw=b, start="track")
            sweep[mode].append(float(np.degrees(np.sqrt(np.mean(rr["th"][int(len(rr["th"]) / 6):] ** 2)))))
        print("  bandwidth %5.0f Hz: all %.2f, gated %.2f deg rms" % (b, sweep["all"][-1], sweep["gated"][-1]))
    R["quality"] = dict(rms_deg=q, bw_hz=bws, sweep=sweep)
    corner = math.hypot(A + 2, 2)
    fig, axs = plt.subplots(1, 4, figsize=(15.5, 4.9), gridspec_kw=dict(width_ratios=[1, 1, 1, 1.15]))
    ext = (-1.6, 3.9, -2.75, 2.75)
    names = {"all": "the angle of every sample's mean", "gated": "the idle's samples only: holds in a symbol",
             "dd": "decision-directed"}
    for c, mode in enumerate(("all", "gated", "dd")):
        axp = axs[c]
        rr = runs[mode]
        rs = np.concatenate([render(rr, t0, 2e-6, seed=40 + k) for k, t0 in enumerate(np.linspace(2.2e-3, 11.5e-3, 60))])
        H2, _, _ = np.histogram2d(rs.real, rs.imag, bins=(240, 240), range=[ext[:2], ext[2:]])
        axp.imshow(np.log1p(H2.T), origin="lower", extent=ext, cmap=cmap, aspect="equal", interpolation="nearest")
        for th_ in (-1.5, -0.5, 0.5, 1.5):
            axp.axvline(A + th_, color=RF.AXIS, lw=0.6, ls=(0, (3, 3)))
            axp.axhline(th_, color=RF.AXIS, lw=0.6, ls=(0, (3, 3)))
        axp.axhline(0, color=RF.INK2, lw=0.5)
        axp.axvline(0, color=RF.INK2, lw=0.5)
        axp.set_xlim(ext[:2]); axp.set_ylim(ext[2:])
        axp.grid(False)
        axp.set_title("%.2f° rms" % q[mode], fontsize=11.5, pad=34)
        axp.text(0.0, 1.015, names[mode] + "\nthe corner moves %.2f step rms" % (corner * math.radians(q[mode])),
                 transform=axp.transAxes, fontsize=8.4, color=RF.INK2, va="bottom")
        axp.set_xlabel("I, steps")
        if c == 0:
            axp.set_ylabel("Q, steps")
    ax = axs[3]
    ax.loglog(bws, sweep["all"], "o-", color=RF.ORANGE, lw=1.8, ms=6, label="every sample's mean")
    ax.loglog(bws, sweep["gated"], "o-", color=RF.BLUE, lw=1.8, ms=6, label="the idle's samples only")
    ax.axhline(math.degrees(0.5 / corner / 3), color=RF.INK2, lw=0.9, ls=(0, (4, 3)))
    ax.text(bws[0], math.degrees(0.5 / corner / 3) * 1.12, "the corner's window at 3 sigma", fontsize=8.2, color=RF.INK2)
    ax.set_xlabel("the loop's crossover, Hz")
    ax.set_ylabel("phase error, degrees rms")
    ax.set_title("Against the loop's bandwidth", fontsize=11.5, pad=34)
    ax.text(0.0, 1.015, "5 x 5 PRBS across the lab; the data's part\ngrows as the square root of the bandwidth", transform=ax.transAxes,
            fontsize=8.4, color=RF.INK2, va="bottom")
    ax.set_ylim(0.002, 40)
    ax.legend(loc="center right", fontsize=8.4)
    fig.suptitle("Locking quality with a 5 x 5 PRBS on: what the messages do to the phase (simulated, 3 kHz loop)",
                 x=0.07, ha="left", fontsize=12.5, fontweight="bold", color=RF.INK, y=1.07)
    fig.subplots_adjust(wspace=0.28)
    RF._save(fig, "readme_lock_quality", png=True, dpi=120)

    json.dump(R, open(os.path.join(OUT, "lock.json"), "w"), indent=1, default=float)
    print("wrote sim/lock/out/lock.json")
    return R


if __name__ == "__main__":
    figures()
