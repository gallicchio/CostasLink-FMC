#!/usr/bin/env python3
"""Locate evidence in the actual local PDFs without reproducing their text."""
import os
import re
import subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
DS = os.path.join(ROOT, "project", "datasheets")
QUERIES = {
    "rf/max2871.pdf": ["Pin Configuration", "RFOUTA_P", "RFOUTA± and RFOUTB±"],
    "rf/adl5380.pdf": ["Figure 2. Pin Configuration", "IHI, ILO", "LOIP, LOIN", "RFIN, RFIP"],
    "rf/adl5375.pdf": ["Figure 2. Pin Configuration", "IBBP, IBBN", "LOIP, LOIN"],
    "rf/ths4541.pdf": ["Figure 5-2", "OUT+", "IN+", "connect the OUT"],
    "rf/tlv3801.pdf": ["Figure 5-1", "Table 5-1", "Inverting output", "Non-inverting output"],
    "rf/ad9251.pdf": ["Figure 3", "Pin Configuration", "VIN+A", "D6A", "Output mux enable", "Figure 54"],
    "ti/sn65lvds2.pdf": ["Table 5-2", "Receiver input", "VITH+", "110"],
    "ti/cdclvd1204.pdf": ["Figure 4-1", "OUTP0", "Table 7-1", "INP0, INN0"],
    "ti/sn74lvc1g3157.pdf": ["Figure 4-2", "B2", "B1 channel is selected"],
    "ti/opa2388.pdf": ["Figure 5-3", "Inverting input, channel A"],
    "ti/sn74axc1t45.pdf": ["Figure 4-1", "A data to B bus", "B data to A bus"],
    "ti/sn74axc8t245.pdf": ["Figure 4-1", "Table 7-1", "A1"],
    "zcu102/ug1182_zcu102_user_guide_v1.7_2023-02.pdf": ["Figure A-1", "Table 3-49", "Table 3-50", "VADJ_FMC", "LA18_CC_P"],
    "zcu102/ar68050_zcu102_changes_revD_to_rev1.0.pdf": ["LA01", "LA09", "LA18", "LA26"],
    "xilinx/ug471_7series_selectio_v1.10_2018-05.pdf": ["LVDS_25", "DIFF_TERM"],
    "xilinx/ug571_ultrascale_selectio_v1.16_2025-01.pdf": ["DIFF_TERM_ADV", "TERM_100", "LVDS"],
    "xilinx/ds187_zynq7000_z7010_z7015_z7020_dc_ac_v1.21_2020-12.pdf": ["LVDS_25", "VICM"],
    "xilinx/ds191_zynq7000_z7030_z7035_z7045_z7100_dc_ac_v1.18.1_2018-07.pdf": ["LVDS_25", "VICM"],
    "xilinx/ds925_zynq_ultrascale_plus_dc_ac_v1.30_2026-07.pdf": ["LVDS", "VICM"],
}


def main():
    for rel, terms in QUERIES.items():
        path = os.path.join(DS, rel)
        proc = subprocess.run(["pdftotext", "-layout", path, "-"], check=True, capture_output=True, text=True)
        pages = proc.stdout.split("\f")
        print(rel, "pages", len(pages) - (not pages[-1].strip()))
        for term in terms:
            hits = [str(i + 1) for i, page in enumerate(pages) if term.lower() in page.lower()]
            print("  ", repr(term), "PDF pages", ",".join(hits) or "not found")


if __name__ == "__main__":
    main()
