#!/usr/bin/env python3
"""Run the project's unmodified judge on the selected low-band C5 population candidates."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "project"
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "sim/aslaid"))
sys.path.insert(0, str(Path(__file__).parent))
import cascade as CA
from c5_blocks import replace_z
from c5_large_shunts import replace_shunt


def main():
    c, load, info = CA.rx_aslaid()
    c, _ = replace_shunt(c, info, "L811", "3n3", "LQW15AN3N3G00D")
    c, _ = replace_shunt(c, info, "L831", "3n3", "LQW15AN3N3G00D")
    c, _ = replace_z(c, info, "C1350", "22p", "GJM1555C1H220JB01D")
    g = CA.rx_gain(c, load)
    r = CA.rx_gain(*CA.rx_reference())
    r0 = CA.rx_gain(*CA.rx_reference(lines=False))
    path = sum(CA.path_mm(a, b) for a, b in CA.PATHS["rx"])
    print("RX selected", CA.judge("RX selected", g, r, r0, path))

    c, info = CA.tx_aslaid()
    c, _ = replace_shunt(c, info, "L761", "3n3", "LQW15AN3N3G00D")
    c, _ = replace_shunt(c, info, "C774", "0p1", "GJM1555C1HR10WB01D")
    c, _ = replace_z(c, info, "C1300", "2p2", "GJM1555C1H2R2WB01D")
    g = CA.tx_gain(c)
    r = CA.tx_gain(CA.tx_reference())
    r0 = CA.tx_gain(CA.tx_reference(lines=False))
    path = sum(CA.path_mm(a, b) for a, b in CA.PATHS["tx"])
    print("TX selected", CA.judge("TX selected", g, r, r0, path))


if __name__ == "__main__":
    main()
