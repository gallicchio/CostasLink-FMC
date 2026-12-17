#!/usr/bin/env python3
"""Read SKY13370 measured isolation near 5.8 GHz and calculate the two-pick-off budget."""
import json
import os
import numpy as np
import skrf as rf

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "project"))
folder = os.path.join(ROOT, "datasheets", "rf", "sparams", "sky13370")
rows = {}
for short, filename in (("RFC_J1", "SKY13370_Vctrl_3000mV_RFC_J1_25C.s3p"),
                        ("RFC_J2", "SKY13370_Vctrl_3000mV_RFC_J2_25C.s3p")):
    n = rf.Network(os.path.join(folder, filename))
    k = int(np.argmin(abs(n.f - 5.8e9)))
    rows[short] = dict(frequency_hz=float(n.f[k]),
                       s_db=[[float(20*np.log10(abs(x))) for x in row] for row in n.s[k]])
pickoff_db = 20*np.log10(1050/50)
isolation_typ_db = -rows["RFC_J1"]["s_db"][2][0]
result = dict(measured=rows, pickoff_db=pickoff_db,
              typical_isolation_db=2*pickoff_db+isolation_typ_db,
              guaranteed_isolation_db=2*pickoff_db+18.0,
              rx_leak_typ_dbm=20-(2*pickoff_db+isolation_typ_db),
              rx_leak_at_switch_minimum_dbm=20-(2*pickoff_db+18.0),
              required_dbm=-78.0)
with open(os.path.join(os.path.dirname(__file__), "switch_audit.json"), "w") as f:
    json.dump(result, f, indent=1)
print(json.dumps(result, indent=1))
