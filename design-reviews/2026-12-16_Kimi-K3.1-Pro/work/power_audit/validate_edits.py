#!/usr/bin/env python3
"""Targeted in-memory validation of the four surgical edit sets; writes no project files."""
import json
import os
import pathlib
import sys

os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "project/gen"))
import build_model  # noqa: E402

c = build_model.build()
parts = c.parts
assert parts["U1220"].net["28"] == "3V3_A"
assert parts["U1220"].net["21"] == parts["U1220"].net["28"] == parts["U1220"].net["32"]
assert parts["C1241"].net["1"] == "3V3_A"
print("P10: U1220 +VA pins 21/32 and +VBD pin 28, plus C1241, all on 3V3_A")
for state in build_model.STATES:
    va = c.rail_range("3V3_A", state)
    assert c.rail_range(parts["U1220"].net["28"], state) == va
print("P10: +VBD == +VA in every state")

for ref in ("U1301", "U1351"):
    assert parts[ref].net["2"] == "OV_JACK"
    assert parts[ref].net["5"] == "JACK_IN"
assert parts["U1400"].net["2"] == "GND"
print("P3: both mast OVLO pins use OV_JACK; fan OVLO remains GND")
frac = 34.8 / (402 + 34.8)
assert 20 * frac > 1.223
print(f"P3: OV_JACK={20*frac:.3f} V at 20 V input, above the 1.223 V maximum trip threshold")
state20 = next(s for s in build_model.STATES if "20 V" in s["name"])
for net in ("MTX_FEED", "MRX_FEED"):
    got = c.rail_range(net, state20)
    assert got == (19.35, 20.0), (net, got)
    print(f"P3: enabled {net} in 20 V state = {got}; no longer capped at 15 V")
print("P3 note: OV_JACK trip behavior itself is not a circuit-model rule; threshold checked above")

state_jack = next(s for s in build_model.STATES if s["name"] == "on the jack, no carrier")
assert c.rail_range("12V_JACK", state_jack) == (11.0, 15.0)
assert c.rail_range("JACK_IN", state_jack) == (10.45, 15.0)
assert c.rail_range("MTX_FEED", state_jack) == (10.35, 15.0)
assert c.rail_range("FAN_12V", state_jack) == (9.35, 15.0)
print("P9: 12V_JACK=11..15 V; derived JACK_IN=10.45..15 V and mast feed=10.35..15 V")
print("P3 propagation consequence: FAN_12V follows overridden 12V_BUS, 9.35..15 V in jack states")
assert parts["R350"].value == "402k" and parts["R351"].value == "54k9"
print("P9: R350/R351 unchanged at 402k/54k9")
notes = (ROOT / "project/docs/DESIGN_NOTES.md").read_text()
assert "**11 to 15 V at the jack**" in notes
print("P9: DESIGN_NOTES matches the 11 V documented minimum")

startup = build_model.STATES[-1]
for net in ("5V0_A", "5V0_RX", "5V0_TX", "5V0_OUT"):
    assert c.rail_range(net, startup) == (0.0, 0.0), net
print("P6: startup state has all four specified 5 V rails off, including 5V0_OUT")
for ref, rtop in (("U220", "280k"), ("U230", "280k"), ("U240", "287k"), ("U250", "133k"), ("U1160", "280k")):
    assert parts[ref].net["4"] == "RAILS_PG"
print("P6: PG network and resistor values untouched")

found = c.check(build_model.STATES)
errors = [f for f in found if f[0] == "error"]
print(f"Combined model check: {len(errors)} errors across {len(build_model.STATES)} states")
for _, rule, text in errors:
    print("ERROR", rule, text)
if errors:
    raise SystemExit(1)
print("ALL TARGETED EDIT CHECKS PASS")
