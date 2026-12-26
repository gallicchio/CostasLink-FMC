#!/bin/bash
# build_sim.sh - the simulator of the build without a card, into build/zcu102_nocard/sim. Needs verilator and g++.
set -euo pipefail
cd "$(dirname "$0")"; ROOT=$(cd ../../.. && pwd); OUT=$ROOT/build/zcu102_nocard/sim; mkdir -p "$OUT"
command -v verilator >/dev/null || PATH=$PATH:${OSS_CAD:-$HOME/mudd/133electronics/icepi-zero-dac-adc/tools/oss-cad-suite/bin}
verilator --cc --build -j 4 -O3 --x-assign fast --x-initial fast --no-timing --threads 1 --Mdir "$OUT/v" -Wno-fatal -Wno-PROCASSINIT -Wno-UNUSEDSIGNAL -Wno-DECLFILENAME -CFLAGS "-O3 -march=native" \
    -y ../rtl -y . ../rtl/cdc.v nocard_core.v --top-module nocard_core >"$OUT/v.log" 2>&1 || { tail -30 "$OUT/v.log"; exit 1; }
V=$(verilator --getenv VERILATOR_ROOT)
g++ -std=c++20 -O3 -march=native -DSIMULATED -Wall -Wextra -Wno-unused-parameter -isystem "$V/include" -isystem "$V/include/vltstd" -isystem "$OUT/v" nsim.cpp "$OUT/v/libVnocard_core.a" "$OUT/v/libverilated.a" -lpthread -o "$OUT/nsim"
echo "built $OUT/nsim"
