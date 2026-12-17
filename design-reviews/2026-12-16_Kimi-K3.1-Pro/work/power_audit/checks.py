#!/usr/bin/env python3
"""Reproduce the numerical conclusions of the independent power audit (no project writes)."""
import json
import math
import os
import pathlib
import sys

os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
HERE = pathlib.Path(__file__).resolve().parent
inv = json.loads((HERE / "inventory.json").read_text())["records"]
print("COVERAGE devices", len(inv), "U", sum(r["ref"].startswith("U") for r in inv),
      "Y", sum(r["ref"].startswith("Y") for r in inv), "values", len({r["type"] for r in inv}),
      "definitions", len({r["key"] for r in inv}), "missing_JSON", [r["ref"] for r in inv if r["declared"] is None])
pwr = 0
for r in inv:
    pwr += sum(p["kind"] == "pwr" for p in r["declared"]) if r["declared"] is not None else 1
print("COVERAGE supply-pin instances", pwr)

print("\nINHIBIT: all six LMG1025 IN- pull-ups included")
v = 5.0547
for rin in (100e3, 150e3, 250e3):
    req = rin / 6
    va = v * req / (10e3 + req)
    vb = v * 10e3 / (10e3 + req)
    print(f"RIN-={rin:.0f}: TX=5.0547 OUT=0 -> TX_INH={va:.6f} V, R795={(v-va)/1e4*1e3:.6f} mA; "
          f"TX=0 OUT=5.0547 -> TX_INH={vb:.6f} V")

print("\nCDCLVD1204 OFF-STATE CLOCK/SELECT")
for v in (3.234, 3.366):
    print(f"source={v:.3f} V: ideal-source current into 0.2 V clamp through 192.1 ohm = {(v-.2)/192.1*1e3:.3f} mA")
print("IN_SEL open-circuit", 3.366*10/14.7, "V; current into 0.2 V clamp through 4.7 kohm", (3.366-.2)/4700*1000, "mA")
tau = (124+68.1)*10e-9
print("clock tau_us", tau*1e6, "half-period_us", 1/(2*25e6)*1e6, "residual_fraction", math.exp(-1/(2*25e6)/tau))

print("\nEFUSE UVLO/OVLO AND PROGRAMMING")
for rt, rb in ((402, 54.9), (360, 54.9), (402, 62)):
    frac = rb/(rt+rb)
    print(f"Rtop={rt}k Rbottom={rb}k: UV(9.45)={9.45*frac:.6f} V; "
          f"start JACK_IN={1.183/frac:.6f}..{1.223/frac:.6f} V; source+0.55={1.183/frac+.55:.6f}..{1.223/frac+.55:.6f} V")
for r in (2.67, 1.33, 6.65, 9.09):
    print(f"RILM={r}k -> {3334/(r*1000):.6f} A")
for v in (1.286, 1.51, 1.741):
    i = 2.5 if v == 1.286 else (1.8 if v == 1.51 else 1.2)
    print(f"ITIMER corner dV={v} V I={i} uA -> {v*2.2/i:.6f} ms")
print("dVdt V/ms", 2000/10000)

print("\nPG DIVIDERS")
for rail, rt, nom in (("5V0_RX", 280e3, 4.98), ("5V0_TX", 280e3, 4.98), ("5V0_A", 287e3, 5.10),
                       ("2V5", 133e3, 2.475), ("5V0_OUT", 280e3, 4.98)):
    vals = [v*(rt+12.4e3)/12.4e3 for v in (0.19, .20, .21)]
    print(rail, "trip_V", [round(v, 6) for v in vals], "percent", [round(v/nom*100, 3) for v in vals])

print("\nBUCK HARMONICS AND PULSE WIDTHS")
f = 2.1e6
for n in (12, 38, 39, 2381, 2762, 2857):
    print(f"n={n}: f={n*f/1e6:.6f} MHz; delta80MS/s={(n*f-80e6)/1e3:.3f} kHz; delta25MHz={(n*f-25e6)/1e3:.3f} kHz")
for name, vout in (("5V5", 5.658), ("3V8", 3.885)):
    for vin in (9.4, 12.6, 15.0):
        d = vout/vin
        print(name, "Vin", vin, "ton_ns", d/f*1e9, "toff_ns", (1-d)/f*1e9)
print("buck worst enable V at bus9.4 with Ip: ", 9.4*14.7/114.7 + .07, "V (max enable threshold 1.28 V)")
sys.path.insert(0, str(HERE.parents[1] / "project/sim"))
import supply_spurs  # functions only: its writing main() is not called
for vout in (5.52, 3.79):
    di, rows = supply_spurs.bus_ripple(vout, n_max=40)
    selected = {n: (f, a) for n, (f, a) in enumerate(rows, 1) if n in (1, 12, 38, 39)}
    print("bus", vout, "inductor ripple A", di, "selected harmonics",
          {n: (round(f/1e6, 3), round(a*1e9, 3)) for n, (f, a) in selected.items()})

print("\nLDO WORST HEADROOM AND LINEARIZED ACTUAL-LOAD DROPOUT ESTIMATES")
for ref, vin, vout, load, full_drop in (("U220", 5.332, 5.055, .245, .240), ("U230", 5.332, 5.055, .194, .240),
                                      ("U240", 5.332, 5.176, .0452, .240), ("U250", 3.645, 2.512, .230, .240),
                                      ("U1160", 5.332, 5.055, .577, .240), ("U210", 11.25, 8.16, .144, .450)):
    est = full_drop*load
    print(ref, "headroom_V", vin-vout, "dropout_est_V", est, "margin_V", vin-vout-est)
print("TPS7A20 3.3 rails: headroom", 3.645-3.366, "minus max145mV =", 3.645-3.366-.145)
print("TPS7A20 1.8 rail: headroom", 3.645-1.840, "minus max200mV =", 3.645-1.840-.200)
print("DAC60508 worst copper margin: source min", 5.10*(1-.015), "minus 45mA*34mohm", .045*.034,
      "minus 5.0 requirement =", 5.10*(1-.015)-.045*.034-5.0)

print("\nPA IADJ")
for v in (7.82, 8.0, 8.16):
    print(v, v/4.48 - .115*(3.48/(3.48+1)))

print("\nVADJ LOGIC")
print("1.8 V: FPGA min high", 1.71-.45, "AXC max VIH", .65*1.89, "margin", (1.71-.45)-.65*1.89)
print("2.5 V: FPGA min high", 2.375-.45, "AXC max VIH", 1.6, "margin", (2.375-.45)-1.6)
print("ADS7953 max digital-minus-analog", 3.366-3.234, "V (datasheet requires non-positive)")
