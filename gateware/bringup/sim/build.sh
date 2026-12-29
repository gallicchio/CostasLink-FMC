#!/bin/bash
# build.sh - the simulator, into build/bsim (git ignores it). Needs verilator and g++.   gateware/bringup/sim/build.sh
set -euo pipefail
cd "$(dirname "$0")"; ROOT=$(cd ../../.. && pwd); OUT=$ROOT/build/bsim; mkdir -p "$OUT"
command -v verilator >/dev/null || PATH=$PATH:${OSS_CAD:-$HOME/mudd/133electronics/icepi-zero-dac-adc/tools/oss-cad-suite/bin}
python3 prepare.py "$OUT"
if [ ! -f "$OUT/v/libVsim_top.a" ] || [ -n "$(find ../rtl ../../fastpath/answers.v ../../fastpath/settle.v sim_top.v cells.v build.sh -newer "$OUT/v/libVsim_top.a" -print -quit)" ]; then
    rm -f "$OUT/v/libVsim_top.a"
    verilator --cc --build -j 4 -O3 --x-assign fast --x-initial fast --no-timing --threads 1 --Mdir "$OUT/v" -Wno-fatal -Wno-PROCASSINIT -Wno-UNUSEDSIGNAL -Wno-DECLFILENAME \
        -Wno-UNOPTFLAT \
        -CFLAGS "-O3 -march=native" -y ../rtl -y ../../fastpath ../rtl/cdc.v cells.v ../rtl/clfmc_core.v sim_top.v --top-module sim_top >"$OUT/v.log" 2>&1 || { tail -30 "$OUT/v.log"; exit 1; }
fi
V=$(verilator --getenv VERILATOR_ROOT)
g++ -std=c++20 -O3 -march=native -DSIMULATED -Wall -Wextra -Wno-unused-parameter -isystem "$V/include" -isystem "$V/include/vltstd" -isystem "$OUT/v" bsim.cpp "$OUT/v/libVsim_top.a" "$OUT/v/libverilated.a" -lpthread -o "$OUT/bsim"
echo "built $OUT/bsim"
