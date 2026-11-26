#!/usr/bin/env python3
"""Place and route the clockless path on every carrier site and collect Vivado's pin-to-pin delays.

    python3 tools/fastpath_timing.py [site ...]      default: every site, one after another, then a Kria K26

Each site's constraint file (gateware/constraints/, made by gen/fmc_pins.py) is cut down to the ports of
gateware/fastpath/fastpath.v. Results: build/fastpath/<site>/delays.txt. These are a tool's figures, not
measurements (docs/research/FASTPATH_TIMING.md). A run takes five to fifteen minutes a site.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIVADO = os.path.expanduser("~/Downloads/Xilinx/Vivado/2022.1/bin/vivado")
PART = {"zcu102_j5_hpc0": "xczu9eg-ffvb1156-2-e", "zcu102_j4_hpc1": "xczu9eg-ffvb1156-2-e",
        "zc706_j37_hpc": "xc7z045ffg900-2", "zc706_j5_lpc": "xc7z045ffg900-2", "zedboard_lpc": "xc7z020clg484-1"}


def main():
    sites = sys.argv[1:] or list(PART) + ["k26"]
    out = os.path.join(HERE, "build", "fastpath")
    os.makedirs(out, exist_ok=True)
    src = open(os.path.join(HERE, "gateware", "fastpath", "fastpath.v")).read()
    ports = set(re.findall(r"\b((?:iw|qw)\d_[pn]|sgn_i_[pn]|det_[ab]_[pn]|tx[iq]\d_[pn]|trig\d)\b", src))
    rc = 0
    for site in sites:
        d = os.path.join(out, site)
        if site == "k26":
            cmd = [VIVADO, "-mode", "batch", "-nojournal", "-log", d + ".log", "-source",
                   os.path.join(HERE, "gateware", "fastpath", "run_k26.tcl"), "-tclargs", d, "66", "65"]
        else:
            keep = [l for l in open(os.path.join(HERE, "gateware", "constraints", site + ".xdc"))
                    if (re.search(r"get_ports (\S+?)\]", l) or [None, None])[1] in ports]
            xdc = os.path.join(out, site + ".xdc")
            open(xdc, "w").write("".join(keep))
            cmd = [VIVADO, "-mode", "batch", "-nojournal", "-log", d + ".log", "-source",
                   os.path.join(HERE, "gateware", "fastpath", "run.tcl"), "-tclargs", PART[site], xdc, d]
        if os.path.exists(os.path.join(d, "delays.txt")):
            os.remove(os.path.join(d, "delays.txt"))
        r = subprocess.run(cmd, cwd=out, stdout=open(d + ".out", "w"), stderr=subprocess.STDOUT)
        print("== " + site)
        if os.path.exists(os.path.join(d, "delays.txt")):
            print(open(os.path.join(d, "delays.txt")).read().rstrip())
        else:
            rc = 1
            log = open(d + ".log", errors="replace").read() if os.path.exists(d + ".log") else ""
            print("   no result (vivado exit %d): %s" % (r.returncode, "; ".join(re.findall(r"^ERROR.*", log, re.M)[:3])[:400]))
        sys.stdout.flush()
    return rc


if __name__ == "__main__":
    sys.exit(main())
