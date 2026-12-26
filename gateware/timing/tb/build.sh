#!/bin/bash
# build.sh - two simulators of nocard_core.v, into build/timing_sim: `true`, with seconds of a second, for the stamps and the edges; `short`, with seconds of a millisecond (125 000 ticks, and an IRIG
# "millisecond" of 125 ticks), for what goes by the second. Needs verilator and g++.
set -euo pipefail
cd "$(dirname "$0")"; ROOT=$(cd ../../.. && pwd); OUT=${SIM_OUT:-$ROOT/build/timing_sim}; mkdir -p "$OUT"
command -v verilator >/dev/null || PATH=$PATH:${OSS_CAD:-$HOME/mudd/133electronics/icepi-zero-dac-adc/tools/oss-cad-suite/bin}
one() {
    name=$1; shift
    verilator --cc --build -j 3 -O3 --x-assign fast --x-initial fast --no-timing --threads 1 --timescale 1ps/1fs --timescale-override 1ps/1fs --Mdir "$OUT/v_$name" -Wno-fatal -Wno-PROCASSINIT -Wno-UNUSEDSIGNAL -Wno-DECLFILENAME \
        -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC -CFLAGS "-O3 -march=native" "$@" -y "${RTL:-../rtl}" -y ../nocard ../../bringup/rtl/cdc.v ../nocard/nocard_core.v --top-module nocard_core >"$OUT/$name.log" 2>&1 || { tail -30 "$OUT/$name.log"; exit 1; }
    V=$(verilator --getenv VERILATOR_ROOT)
    g++ -std=c++20 -O3 -march=native -DSIMULATED -Wall -Wextra -Wno-unused-parameter -Wno-unused-function -isystem "$V/include" -isystem "$V/include/vltstd" -isystem "$OUT/v_$name" tsim.cpp "$OUT/v_$name/libVnocard_core.a" \
        "$OUT/v_$name/libverilated.a" -lpthread -o "$OUT/$name"
}
one true ${PER:+-GPER=$PER}
one short ${PER:+-GPER=$PER} -GTICKS=125000 -GMS=125 -GSETTLE=10
echo "built $OUT/true and $OUT/short"
