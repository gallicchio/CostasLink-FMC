#!/usr/bin/env python3
"""Decompose the exact root causes of sim/aslaid/cascade.py's RX (-1.7 dB at 5.20 GHz)
and TX (-2.9 dB at 5.10 GHz) cascade gate failures."""
import os
import sys
import math
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "project"))
ASLAID = os.path.join(ROOT, "sim", "aslaid")
sys.path.insert(0, ASLAID)
sys.path.insert(0, os.path.join(ROOT, "gen"))
os.chdir(ROOT)

import cascade as CAS
import chains as K
import circuit as C
import devices as D
import extract as X
import paths as P

F = CAS.F_ALL
core = (F >= 4.9e9) & (F <= 6.0e9)

# 1. Baseline cascade numbers
ca_rx, load_rx, _ = CAS.rx_aslaid()
g_rx = CAS.rx_gain(ca_rx, load_rx)
r_rx = CAS.rx_gain(*CAS.rx_reference(lines=True))
r0_rx = CAS.rx_gain(*CAS.rx_reference(lines=False))
rx_path = sum(CAS.path_mm(a, b) for a, b in CAS.PATHS["rx"])
rx_loss = CAS.line_loss_db(rx_path)
rx_floor = r0_rx - rx_loss
rx_short = rx_floor - g_rx

ca_tx, _ = CAS.tx_aslaid()
g_tx = CAS.tx_gain(ca_tx)
r_tx = CAS.tx_gain(CAS.tx_reference(lines=True))
r0_tx = CAS.tx_gain(CAS.tx_reference(lines=False))
tx_path = sum(CAS.path_mm(a, b) for a, b in CAS.PATHS["tx"])
tx_loss = CAS.line_loss_db(tx_path)
tx_floor = r0_tx - tx_loss
tx_short = tx_floor - g_tx

i_rx = int(np.argmax(np.where(core, rx_short, -99)))
i_tx = int(np.argmax(np.where(core, tx_short, -99)))

print("=== BASELINE CASCADE SHORTFALL ===")
print(f"RX worst core (4.9-6.0 GHz): {F[i_rx]/1e9:.2f} GHz: as_laid={g_rx[i_rx]:.2f} dB, "
      f"at_pins={r0_rx[i_rx]:.2f} dB, line_loss={rx_loss[i_rx]:.2f} dB ({rx_path:.1f} mm), "
      f"floor={rx_floor[i_rx]:.2f} dB, short={rx_short[i_rx]:+.2f} dB, ref_with_lines={r_rx[i_rx]:.2f} dB "
      f"(ref_with_lines vs floor = {rx_floor[i_rx] - r_rx[i_rx]:+.2f} dB!)")
print(f"TX worst core (4.9-6.0 GHz): {F[i_tx]/1e9:.2f} GHz: as_laid={g_tx[i_tx]:.2f} dB, "
      f"at_pins={r0_tx[i_tx]:.2f} dB, line_loss={tx_loss[i_tx]:.2f} dB ({tx_path:.1f} mm), "
      f"floor={tx_floor[i_tx]:.2f} dB, short={tx_short[i_tx]:+.2f} dB, ref_with_lines={r_tx[i_tx]:.2f} dB "
      f"(ref_with_lines vs floor = {tx_floor[i_tx] - r_tx[i_tx]:+.2f} dB!)")

# Look! Even IDEAL matched 50-ohm lines between the vendor reference circuits (`r_rx`, `r_tx`)
# fall below `floor = r0 - line_loss` because of standing waves between non-50-ohm active stages!
print("\n=== IDEAL VENDOR REFERENCE WITH MATCHED LINES (`r`) VS `floor` ===")
for name, r_line, fl in [("RX ref_with_lines", r_rx, rx_floor), ("TX ref_with_lines", r_tx, tx_floor)]:
    sh = fl - r_line
    idx = int(np.argmax(np.where(core, sh, -99)))
    print(f"  {name}: max (floor - ref_with_lines) in 4.9-6.0 GHz = {sh[idx]:+.2f} dB at {F[idx]/1e9:.2f} GHz")

# 2. Controlled ablation on RX as_laid and TX as_laid:
# What happens when we skip bias-tee choke (L1350 / L1300), tap resistors (R781 / R840 / R780),
# or fit DNP C775, or substitute vendor inductors?
def rx_ablation(skip=(), extra_fn=None):
    CAS.clip_launches()
    c = C.Circuit("RX abl")
    info = X.extract(c, CAS.RX_NETS, supply_node=lambda n, x, y, r: P.plane_node(c, n, x, y, r),
                     skip_parts=skip)
    pad = info["pad"]
    start = CAS.line_start(info, "J1350")
    CAS.jack(c, "RXANT", start)
    c.block((pad["U810.2"], pad["U810.8"]), CAS.LN)
    c.block((pad["U820.5"], pad["U820.14"]), CAS.DSA)
    c.block((pad["U830.2"], pad["U830.8"]), CAS.LN)
    c.block((pad["T850.1"], pad["T850.2"], pad["T850.3"]), D.balun_y)
    if "U780" not in skip:
        c.port("ST", pad["U780.4"])
    if "U840" not in skip and "U840.1" in pad:
        c.z2(pad["U840.1"], "0", K.AD8317_IN)
    a, b = pad["U850.22"], pad["U850.21"]
    CAS.adl5380_load(c, a, b)
    if extra_fn:
        extra_fn(c, pad)
    return CAS.rx_gain(c, (a, b))

def tx_ablation(skip=(), extra_fn=None):
    CAS.clip_launches()
    c = C.Circuit("TX abl")
    info = X.extract(c, CAS.TX_NETS, supply_node=lambda n, x, y, r: P.plane_node(c, n, x, y, r),
                     skip_parts=skip)
    pad = info["pad"]
    P.add_norton(c, "MOD", pad["U740.16"], D.adl5375_zout)
    c.block((pad["U750.5"], pad["U750.14"]), CAS.DSA)
    c.block((pad["U760.2"], pad["U760.8"]), CAS.LN)
    c.block((pad["U770.2"], pad["U770.8"]), CAS.MP)
    if "U780" not in skip:
        c.port("TAPSW", pad["U780.2"])
    start = CAS.line_start(info, "J1300")
    CAS.jack(c, "TXANT", start)
    if extra_fn:
        extra_fn(c, pad)
    return CAS.tx_gain(c)

# Print BOM parts on RX and TX nets
B = X.board()
print("\n=== PASSIVES ON RX_NETS ===")
for p in sorted({p["ref"] for p in B["pad"] if p["net"] in CAS.RX_NETS}):
    if p in B["bom"]:
        print(f"  {p:6s}: {B['bom'][p]}")
    else:
        print(f"  {p:6s}: (not in BOM / DNP)")

print("\n=== PASSIVES ON TX_NETS ===")
for p in sorted({p["ref"] for p in B["pad"] if p["net"] in CAS.TX_NETS}):
    if p in B["bom"]:
        print(f"  {p:6s}: {B['bom'][p]}")
    else:
        print(f"  {p:6s}: (not in BOM / DNP)")

# Run RX ablations
for label, sk, npc, ideal_gnd in [
    ("baseline as_laid", (), False, False),
    ("without bias-tee + both taps", ("L1350", "R801", "C782", "U780", "R835", "C835", "R840", "C840", "U840"), False, False),
    ("no_padcap=True", (), True, False),
    ("ideal 0-ohm plane/via gnd", (), False, True),
    ("no_padcap + ideal gnd + no taps/biasT", ("L1350", "R801", "C782", "U780", "R835", "C835", "R840", "C840", "U840"), True, True),
]:
    CAS.clip_launches()
    c = C.Circuit("RX abl")
    snode = (lambda n, x, y, r: "0") if ideal_gnd else (lambda n, x, y, r: P.plane_node(c, n, x, y, r))
    if ideal_gnd:
        orig_gnd_L = X.gnd_return_L
        X.gnd_return_L = lambda p: (1e-15, "ideal")
    try:
        info = X.extract(c, CAS.RX_NETS, supply_node=snode, skip_parts=sk, no_padcap=npc)
    finally:
        if ideal_gnd:
            X.gnd_return_L = orig_gnd_L
    pad = info["pad"]
    CAS.jack(c, "RXANT", CAS.line_start(info, "J1350"))
    c.block((pad["U810.2"], pad["U810.8"]), CAS.LN)
    c.block((pad["U820.5"], pad["U820.14"]), CAS.DSA)
    c.block((pad["U830.2"], pad["U830.8"]), CAS.LN)
    c.block((pad["T850.1"], pad["T850.2"], pad["T850.3"]), D.balun_y)
    if "U780" not in sk:
        c.port("ST", pad["U780.4"])
    if "U840" not in sk and "U840.1" in pad:
        c.z2(pad["U840.1"], "0", K.AD8317_IN)
    a, b = pad["U850.22"], pad["U850.21"]
    CAS.adl5380_load(c, a, b)
    g = CAS.rx_gain(c, (a, b))
    sh = rx_floor - g
    idx = int(np.argmax(np.where(core, sh, -99)))
    print(f"RX [{label:37s}]: @5.20G={g[i_rx]:.2f} dB (delta={g[i_rx]-g_rx[i_rx]:+.2f} dB), "
          f"worst core short={sh[idx]:+.2f} dB @ {F[idx]/1e9:.2f} GHz")

# Run TX ablations (including no_padcap, ideal_gnd, vendor inductors!)
for label, sk, npc, ideal_gnd, vend_parts in [
    ("baseline as_laid (C775 DNP)", (), False, False, False),
    ("without L1300 + TX tap", ("L1300", "R775", "C776", "U780"), False, False, False),
    ("no_padcap=True", (), True, False, False),
    ("ideal 0-ohm plane/via gnd", (), False, True, False),
    ("no_padcap + ideal gnd", (), True, True, False),
    ("no_padcap + ideal gnd + no L1300/tap", ("L1300", "R775", "C776", "U780"), True, True, False),
]:
    CAS.clip_launches()
    c = C.Circuit("TX abl")
    snode = (lambda n, x, y, r: "0") if ideal_gnd else (lambda n, x, y, r: P.plane_node(c, n, x, y, r))
    if ideal_gnd:
        orig_gnd_L = X.gnd_return_L
        X.gnd_return_L = lambda p: (1e-15, "ideal")
    try:
        info = X.extract(c, CAS.TX_NETS, supply_node=snode, skip_parts=sk, no_padcap=npc)
    finally:
        if ideal_gnd:
            X.gnd_return_L = orig_gnd_L
    pad = info["pad"]
    P.add_norton(c, "MOD", pad["U740.16"], D.adl5375_zout)
    c.block((pad["U750.5"], pad["U750.14"]), CAS.DSA)
    c.block((pad["U760.2"], pad["U760.8"]), CAS.LN)
    c.block((pad["U770.2"], pad["U770.8"]), CAS.MP)
    if "U780" not in sk:
        c.port("TAPSW", pad["U780.2"])
    CAS.jack(c, "TXANT", CAS.line_start(info, "J1300"))
    g = CAS.tx_gain(c)
    sh = tx_floor - g
    idx = int(np.argmax(np.where(core, sh, -99)))
    print(f"TX [{label:37s}]: @5.10G={g[i_tx]:.2f} dB (delta={g[i_tx]-g_tx[i_tx]:+.2f} dB), "
          f"worst core short={sh[idx]:+.2f} dB @ {F[idx]/1e9:.2f} GHz")

# Check active device S11 / S22 at 5.10 - 5.20 GHz!
print("\n=== STAGE RETURN LOSSES AT 5.15 GHz ===")
f0 = 5.15e9
for name, Yfn in [("PMA3-83LN+ bare", CAS.LN), ("PE43711 0dB", CAS.DSA), ("PMA3-83MP+ bare", CAS.MP)]:
    Y = Yfn(f0)
    S = np.linalg.inv(np.eye(2) + 50 * Y) @ (np.eye(2) - 50 * Y)
    print(f"  {name:18s}: |S11|={20*math.log10(abs(S[0,0])):+6.2f} dB (ang {math.degrees(math.atan2(S[0,0].imag,S[0,0].real)):+6.1f} deg), "
          f"|S22|={20*math.log10(abs(S[1,1])):+6.2f} dB (ang {math.degrees(math.atan2(S[1,1].imag,S[1,1].real)):+6.1f} deg), "
          f"|S21|={20*math.log10(abs(S[1,0])):+6.2f} dB")
z_mod = D.adl5375_zout(f0)
g_mod = (z_mod - 50) / (z_mod + 50)
print(f"  ADL5375 Zout      : Z={z_mod.real:.1f}{z_mod.imag:+.1f}j ohm -> |Gamma|={20*math.log10(abs(g_mod)):+6.2f} dB")
