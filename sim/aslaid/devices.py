# Carried from CostasLink-PYNQ-Z2 sim/aslaid (rev A's as-laid simulation, 2026-10-29) for CostasLink-FMC, 2026-11-26.
"""The ICs and parts, from their datasheets (no Touchstone files: none were fetched).

Each is an n-port admittance function of frequency referenced to ground, or a two-terminal impedance.  What is
assumed rather than read is said beside it.
"""
import json, math, os
import numpy as np
from circuit import s2y, z_cap, z_ind, z_res, z_l, unilateral_amp

HERE = os.path.dirname(os.path.abspath(__file__))

# ---- ADL5611: the datasheet's Table 2 (its evaluation board, 43 nH 0603 choke and 100 nF blocks included) ----
_A = json.load(open(os.path.join(HERE, "adl5611_sparams.json")))
_AF = np.array(sorted(int(k) for k in _A["rows"]))
_AV = np.array([_A["rows"][str(k)] for k in _AF])


def adl5611_s(f):
    mhz = f / 1e6
    out = []
    for k in range(4):
        db = np.interp(mhz, _AF, _AV[:, 2 * k])
        if mhz > _AF[-1]:                       # above 6 GHz: hold the magnitude, extend the phase's slope
            ph = _AV[-1, 2 * k + 1] + (_AV[-1, 2 * k + 1] - _AV[-2, 2 * k + 1]) / (_AF[-1] - _AF[-2]) * (mhz - _AF[-1])
        else:
            ph = np.interp(mhz, _AF, _AV[:, 2 * k + 1])
        out.append(10 ** (db / 20) * np.exp(1j * math.radians(ph)))
    s11, s21, s12, s22 = out
    return np.array([[s11, s12], [s21, s22]])


def adl5611_y(f):
    return s2y(adl5611_s(f))


# ---- PE43711 at 0 dB: insertion loss 1.9 dB typ (2.2-4 GHz), 2.4 (4-6 GHz); return loss 14 / 16 dB ----
def pe43711_y(f, atten_db=0.0):
    ghz = f / 1e9
    il = np.interp(ghz, [1.0, 2.2, 4.0, 6.0, 7.0], [1.6, 1.9, 2.15, 2.6, 2.9])
    rl = 14.0 if ghz < 4 else 16.0
    tau = 120e-12                               # about 120 ps through the switch-and-pad stack (assumed)
    t = 10 ** (-(il + atten_db) / 20) * np.exp(-1j * 2 * math.pi * f * tau)
    r = 10 ** (-rl / 20)
    return s2y(np.array([[r, t], [t, r]]))


# ---- SKY65404-31: matched at RF_OUT; its input needs 0.5 pF shunt at the pin (Figure 10) ----
C_MATCH = 0.5e-12


def sky65404_gain_db(f):
    """13 dB typ across 4.9-5.9 GHz (Table 4, Figure 3: flat 4.8-6.0 GHz).  Outside it: unknown; taken
    falling 3 dB per GHz below 4.8 and above 6.0 (an assumption, flagged in the report)."""
    g = f / 1e9
    if g < 4.8:
        return 13.0 - 3.0 * (4.8 - g)
    if g > 6.0:
        return 13.0 - 3.0 * (g - 6.0)
    return 13.0


LNA_INPUT = "series"          # "series": R + jwL that the 0.5 pF matches at 5.4 GHz; "ideal": matched at every f


def sky65404_yin(f):
    w = 2 * math.pi * f
    if LNA_INPUT == "ideal":
        return 1 / 50.0 - 1j * w * C_MATCH      # what the 0.5 pF at the pin turns into 50 ohm, at every frequency
    # a physical input: the bare input that 0.5 pF at the pin matches to 50 ohm at 5.4 GHz (the band's centre):
    # Y(f0) = 1/50 - j w0 C  ->  Z = 29.0 + j24.6 ohm, as R in series with 0.725 nH
    w0 = 2 * math.pi * 5.4e9
    z0 = 1 / (1 / 50.0 - 1j * w0 * C_MATCH)
    return 1 / (z0.real + 1j * w * z0.imag / w0)


def sky65404_y(f):
    return unilateral_amp(sky65404_yin, sky65404_gain_db)(f)


# ---- TDK HHM1907B1: 1:1 balun, 0.8 dB max 4.9-5.95 GHz; ideal centre-tapped transformer with that loss ----
def balun_y(f):
    ghz = f / 1e9
    il = 0.8 if 4.9 <= ghz <= 5.95 else 0.8 + 1.2 * min(abs(ghz - 4.9), abs(ghz - 5.95))   # out of band: assumed
    t = 10 ** (-il / 20) / math.sqrt(2)
    S = np.array([[0.05, t, -t], [t, 0.5, 0.5], [-t, 0.5, 0.5]], complex)
    return s2y(S)


# ---- ADL5380 RF input: 50 ohm differential (RL -10 to -19 dB): 50 ohm across the pins, 0.25 pF a pin ----
ADL5380_RDIFF = 50.0
ADL5380_CPIN = 0.25e-12

# ---- ADL5375-05 output: POUT at 1 V p-p baseband (Table 1), output return loss ----
ADL5375_POUT = [(0.45, 0.85), (0.9, 0.75), (1.9, 0.53), (2.15, 0.73), (2.6, 0.61), (3.5, 0.21), (5.8, -1.36), (6.0, -1.6)]
ADL5375_RL = [(0.45, 16.4), (0.9, 15.7), (1.9, 16.2), (2.15, 17.1), (2.6, 19.3), (3.5, 20.7), (5.8, 7.4), (6.0, 7.0)]


def adl5375_pout_dbm(f):
    g = f / 1e9
    return float(np.interp(g, [a for a, b in ADL5375_POUT], [b for a, b in ADL5375_POUT]))


def adl5375_zout(f):
    """the output impedance from the return loss, given a capacitive phase (assumed)"""
    g = f / 1e9
    rl = float(np.interp(g, [a for a, b in ADL5375_RL], [b for a, b in ADL5375_RL]))
    m = 10 ** (-rl / 20)
    gam = m * np.exp(-1j * math.radians(90 + 60 * g / 6.0))
    return 50 * (1 + gam) / (1 - gam)


# ---- MAX2871 RFOUT: an open-collector current with the datasheet's 27 nH pull-up into 50 ohm (Note 4) ----
MAX2871_COUT = 0.6e-12          # the pin's capacitance: assumed (not in the datasheet)


# ---- passives by part number ----
PASSIVE_DIR = os.path.join(SP_DIR if "SP_DIR" in globals() else os.path.join(os.path.dirname(os.path.dirname(HERE)),
                           "datasheets", "rf", "sparams"), "passives")
_PZ = {}


def passive_file(mpn):
    """The maker's measured Touchstone file for this part number under datasheets/rf/sparams/passives (a file whose
    name holds the part number, its packaging suffix aside), or None."""
    if not mpn or not os.path.isdir(PASSIVE_DIR):
        return None
    stem = mpn.upper()
    for cut in (len(stem), len(stem) - 1, len(stem) - 2, len(stem) - 3):
        key = stem[:cut]
        for dp, _, fs in os.walk(PASSIVE_DIR):
            for f in sorted(fs):
                if f.upper().startswith(key) and f.lower().endswith(".s2p"):
                    return os.path.join(dp, f)
    return None


def passive_z_file(path, shunt=False):
    """Z(f) of a two-terminal part from its maker's 2-port file: series through, Z = 2 Z0 (1 - S21) / S21; a shunt
    measurement, Z = Z0 S21 / (2 (1 - S21)). Interpolated in real and imaginary parts of Z."""
    if path not in _PZ:
        f, S = read_touchstone(path)
        s21 = S[:, 1, 0]
        Z = Z0 * s21 / (2 * (1 - s21)) if shunt else 2 * Z0 * (1 - s21) / s21
        _PZ[path] = (f, Z)
    f, Z = _PZ[path]
    return lambda x: complex(np.interp(x, f, Z.real), np.interp(x, f, Z.imag))


Z0 = 50.0
# Coilcraft's chokes, the makers' reference parts (PMA3-83LN+ L2, PMA3-83MP+ L1), from Coilcraft's lumped SPICE models
# (datasheets/rf/sparams/passives/coilcraft/spice/spice_0402cs.pdf, spice_0603cs.pdf, Document 158-1): Z = R2 +
# [(R1 + 1/jwC) || (k sqrt(f) + jwL)]. The model gives Coilcraft's own S-parameter files exactly (checked against
# 04CS39N.S2P and 06CS33N.S2P: |Z| and angle to the digit, 1 GHz to the file's end), and both stop at the part's
# "upper limit", just above its self-resonance: 5.2 GHz for the 0402CS-39N, 3.7 GHz for the 0603CS-33N. Above that
# this is the model extrapolated (a capacitor of C with its loss): say so where it matters.
COILCRAFT = {   # part: R1 ohm, R2 ohm, C F, L H, k, upper limit Hz
    "0402CS-39N": (36.0, 0.014, 0.031e-12, 39e-9, 1.29e-4, 5.2e9),
    "0603CS-33N": (16.0, 0.010, 0.081e-12, 33.0e-9, 8.00e-5, 3.7e9),
}


def coilcraft_z(key):
    R1, R2, C, L, k, fmax = COILCRAFT[key]

    def z(f):
        w = 2 * math.pi * f
        return R2 + 1.0 / (1.0 / (R1 + 1.0 / (1j * w * C)) + 1.0 / (k * math.sqrt(f) + 1j * w * L))
    return z


# (A table of self-resonances written from memory stood here for parts without files; Coilcraft's own data put the
# 0402CS-39N at 4.58 GHz where it said 2.4, and the 0603CS-33N at 3.08 where it said 2.35. Every part now has a
# maker's file or model; a part without one is an error, not a guess.)
SRF_MIN = {}


def part_z(ref, value, footprint, mpn=""):
    """the two-terminal model of a passive: impedance function, and a short description. The maker's measured file
    when there is one (passive_file), else the models below."""
    for key in COILCRAFT:
        if mpn.upper().startswith(key):
            return coilcraft_z(key), "%s %s %s (Coilcraft's model; extrapolated above %.1f GHz)" % (
                ref, value, mpn, COILCRAFT[key][5] / 1e9)
    path = passive_file(mpn)
    if path is not None:
        return passive_z_file(path), "%s %s %s (measured: %s)" % (ref, value, mpn, os.path.basename(path))
    if ref.startswith("L") and mpn:
        for k, srf in SRF_MIN.items():
            if mpn.upper().startswith(k):
                return z_ind(parse_value(value.strip(), "H"), srf * 1.1, q=30, q_f=1e9), \
                    "%s %s %s, SRF %.1f GHz min (+10%% taken; no measured file)" % (ref, value, mpn, srf / 1e9)
    v = value.strip()
    pkg = "0603" if "0603" in footprint else "0805" if "0805" in footprint else "1206" if "1206" in footprint else "0402"
    esl = {"0402": 0.3e-9, "0603": 0.45e-9, "0805": 0.6e-9, "1206": 0.9e-9}[pkg]
    if ref.startswith("C"):
        C = parse_value(v, "F")
        esr = 0.15 if C < 1e-9 else 0.05
        return z_cap(C, esl, esr), "%s C %s ESL %.2f nH" % (ref, v, esl * 1e9)
    if ref.startswith("L"):
        L = parse_value(v, "H")
        if abs(L - 43e-9) < 1e-12:
            return z_ind(L, 2.9e9, q=40, q_f=0.25e9), "%s 43 nH LQW18AN43NG00D, SRF 2.7 GHz min (2.9 taken)" % ref
        if abs(L - 27e-9) < 1e-12:
            return z_ind(L, 3.2e9, q=25, q_f=0.25e9), "%s 27 nH LQW15AN27NG80D, SRF taken 3.2 GHz (assumed)" % ref
        if abs(L - 6.8e-9) < 1e-12:
            return z_ind(L, 6.4e9, q=30, q_f=1e9), "%s 6.8 nH LQW15AN6N8G00D, SRF 6.0 GHz min (6.4 taken)" % ref
        if abs(L - 0.6e-9) < 1e-12:
            return z_l(0.6e-9, 0.1), "%s 0.6 nH MLG1005S0N6CT000" % ref
        return z_ind(L, 1e10, q=30), "%s L %s" % (ref, v)
    if ref.startswith("R"):
        if v.upper().startswith("0R") or v in ("0", "0R"):
            return z_l(0.3e-9, 0.02), "%s 0 ohm" % ref
        R = parse_value(v.replace("R", ""), "")
        return z_res(R, 0.3e-9), "%s R %s" % (ref, v)
    if ref.startswith("FB"):
        # 220 ohm at 100 MHz, 2 A, 0805 (C85840): R 220 || L 0.35 uH, with 1 pF across (a generic bead)
        def z(f):
            w = 2 * math.pi * f
            zl = 1 / (1 / 220.0 + 1 / (1j * w * 0.35e-6))
            return 1 / (1 / (zl + 0.05) + 1j * w * 1e-12)
        return z, "%s ferrite 220 ohm @ 100 MHz (generic model)" % ref
    return None, "%s ?" % ref


def parse_value(v, unit):
    import re
    m = re.match(r"^(\d+)([pnuµkMR])(\d+)$", v.strip())
    if m:                                   # 1p5, 0p3, 4k7, 6n8: the letter is the decimal point (it had been read
        a, k, b = m.groups()                # as an exponent: "1p5" -> 1e-125 F, "0p3" -> 0)
        mult = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "k": 1e3, "M": 1e6, "R": 1.0}[k]
        return float(a + "." + b) * mult
    v = v.replace(unit, "").replace("u", "e-6").replace("n", "e-9").replace("p", "e-12").replace("k", "e3").replace("M", "e6")
    v = v.replace("µ", "e-6")
    try:
        return float(v)
    except ValueError:
        # 4k7, 1k5, 0R5 style
        for s, m in (("e3", 1e3), ("e-12", 1e-12), ("e-9", 1e-9), ("e-6", 1e-6)):
            if s in v:
                a, b = v.split(s)
                return float(a + "." + b) * m if b else float(a) * m
        raise


# ---- CostasLink-FMC's parts ---------------------------------------------------------------------------------------
# The Mini-Circuits S-parameter files (datasheets/rf/sparams): "Fixture: Unit soldered on TB-830A+ ..., no port
# extension" (PMA3-83LN+) and the like: they include the maker's test board's launches and lines, so they are the part
# plus a short good fixture, not the pins (CLAUDE_PCB.md section 14: find where a vendor's S-parameters are referenced).
SP_DIR = os.path.join(os.path.dirname(os.path.dirname(HERE)), "datasheets", "rf", "sparams")


def read_touchstone(path):
    """A two-port Touchstone file: (f in Hz, S as an (n, 2, 2) complex array). MA, DB and RI; Hz to GHz units."""
    unit, fmt = 1.0, "MA"
    rows = []
    for line in open(path):
        line = line.split("!")[0].strip()
        if not line:
            continue
        if line.startswith("#"):
            t = line[1:].upper().split()
            unit = {"HZ": 1.0, "KHZ": 1e3, "MHZ": 1e6, "GHZ": 1e9}.get(t[0], 1.0)
            fmt = t[2] if len(t) > 2 else "MA"
            continue
        rows.append([float(x) for x in line.split()])
    a = np.array(rows)
    f = a[:, 0] * unit

    def c(x, y):
        if fmt == "RI":
            return x + 1j * y
        mag = 10 ** (x / 20.0) if fmt == "DB" else x
        return mag * np.exp(1j * np.radians(y))
    S = np.empty((len(f), 2, 2), complex)
    S[:, 0, 0], S[:, 1, 0], S[:, 0, 1], S[:, 1, 1] = c(a[:, 1], a[:, 2]), c(a[:, 3], a[:, 4]), c(a[:, 5], a[:, 6]), c(a[:, 7], a[:, 8])
    return f, S


_SP = {}


def sparams(name):
    """The 25 C file at the supply we run: PMA3-83LN+ at 5 V (5.5 V on this board: between its 5 and 6 V files),
    PMA3-83MP+ at 8 V."""
    if name not in _SP:
        pick = {"pma3_83ln": "PMA3-83LN+_5V_Plus25DegC_Unit2.s2p", "pma3_83mp": "PMA3-83MP+_8.0_Plus25DegC_TB1.s2p"}[name]
        d = os.path.join(SP_DIR, name)
        if pick is None:
            cands = sorted(x for x in os.listdir(d) if "Plus25" in x and x.endswith(".s2p"))
            pick = next((x for x in cands if "8V" in x), cands[-1])
        _SP[name] = read_touchstone(os.path.join(d, pick)) + (pick,)
    return _SP[name]


def two_port_y(name, f):
    """The part's admittance matrix at f, interpolated in real and imaginary parts."""
    ff, S, _ = sparams(name)
    s = np.array([[np.interp(f, ff, S[:, i, j].real) + 1j * np.interp(f, ff, S[:, i, j].imag) for j in range(2)]
                  for i in range(2)])
    return s2y(s)


# ---- the amplifiers without their test boards' shunt parts ------------------------------------------------------
# The Mini-Circuits files were measured on the makers' test boards with the reference circuit fitted ("Unit soldered
# on TB-830A+ ..., no port extension"): a shunt part at a pin is then inside the file, and the board's own one, laid a
# millimetre or two away, would count twice (2026-11-26: the PMA3-83MP+'s 0.3 pF at RF-OUT, doubled, turned the
# as-laid chain's comparison by 2 dB). These take the test board's shunts off at the pins (Y minus their admittance);
# the series blocks and the test board's lines stay (both chains have blocks; the lines are not given).
# The makers' parts (the 0.3 pF: Murata's GJM file standing in for the GQM the maker fitted, the same size and value):
TB_SHUNTS = {
    "pma3_83ln": ((("LQG15HS18NJ02D", "18n", "L_0402"),), (("0402CS-39NXGLW", "39n", "L_0402"),)),   # L1 in; L2 out
    "pma3_83mp": ((("GJM1555C1HR30WB01D", "0p3", "C_0402"),),                                         # C3 in
                  (("GJM1555C1HR30WB01D", "0p3", "C_0402"), ("0603CS-33NXJEU", "33n", "L_0603"))),     # C4, L1 out
}


def two_port_y_bare(name, f):
    Y = two_port_y(name, f).copy()
    for port, parts in enumerate(TB_SHUNTS[name]):
        for mpn, val, fp in parts:
            zf = part_z("TB", val, fp, mpn=mpn)[0]
            Y[port, port] -= 1.0 / zf(f)
    return Y
