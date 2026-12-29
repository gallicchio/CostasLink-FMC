#!/usr/bin/env python3
"""The table that software fills (answers.v), in both its forms, with Xilinx's own models of the memories: the ZCU102's and the ZedBoard's must give the same answers.

    python3 gateware/fastpath/answers_check.py          some seconds; needs iverilog on the PATH and Vivado's models (VIVADO=folder of the version, if it is not the one below)

Every other bench here uses the ZCU102's form alone. Run after a change of answers.v. The planted faults: the halves exchanged, a half that is never written, the wrong gate."""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
UNI = os.path.join(os.environ.get("VIVADO", os.path.expanduser("~/Downloads/Xilinx/Vivado/2022.1")), "data", "verilog", "src")
FAULTS = [("the halves exchanged", ".I0(lo), .I1(hi)", ".I0(hi), .I1(lo)"), ("the upper half is never written", "we & wa[7]", "1'b0"), ("the lower half takes every write", "we & ~wa[7]", "we"),
          ("the gate is an AND", "8'hCA", "8'h88")]


def run(text):
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "answers.v"), "w") as f:
            f.write(text)
        lib = [os.path.join(UNI, "unisims", n + ".v") for n in ("RAM256X1D", "RAM128X1D", "LUT3")] + [os.path.join(UNI, "glbl.v")]
        subprocess.run([shutil.which("iverilog"), "-g2012", "-s", "tb", "-s", "glbl", "-o", os.path.join(d, "tb"), os.path.join(HERE, "tb_answers.v"), os.path.join(d, "answers.v")] + lib, check=True)
        said = subprocess.run([shutil.which("vvp"), os.path.join(d, "tb")], check=True, capture_output=True, text=True).stdout
    return [int(v) for v in re.search(r"answers: (\d+) looks, RAM256X1D wrong (\d+), RAM128X1D wrong (\d+)", said).groups()]


def main():
    src = open(os.path.join(HERE, "answers.v")).read()
    n, u, s = run(src)
    print("answers.v: %d looks; wrong with RAM256X1D (UltraScale+) %d, with RAM128X1D (7-series) %d" % (n, u, s))
    ok = n > 2000 and u == s == 0
    for name, a, b in FAULTS:
        assert src.count(a) == 1, "answers.v has changed: %s" % a
        n, u, s = run(src.replace(a, b))
        print("  planted, %s: %s" % (name, "seen, %d wrong" % s if s and not u else "NOT SEEN"))
        ok &= bool(s) and not u
    print("answers_check: %s" % ("PASS" if ok else "FAIL"))
    return not ok


if __name__ == "__main__":
    sys.exit(main())
