// nsim.cpp - nocard_core.v (Verilator) with the real board program (sw/clfmc_io.c, compiled in). It answers as clfmc_io does over ssh, so run_nocard.py --sim uses it unchanged.
// 100 MHz registers, 80 MHz converter and 25 MHz reference (both 3 ppm fast), a true millisecond (MS = 100000). The bus master answers late at random.
#include <memory>
#include <random>
#include "Vnocard_core.h"
#include "verilated.h"
extern "C" {
#include "../sw/clfmc_io.c"
}
static VerilatedContext ctx; static std::unique_ptr<Vnocard_core> v; static std::mt19937 rng(7);
static double now_s = 0, nd = 0, nr = 0; static io_state io = {0}; static bool stopped = false;
static void tick() {
    now_s += 10e-9; v->clk = 1; v->eval(); v->clk = 0; v->eval();
    while (nd < now_s) { nd += 12.5e-9 * (1 - 3e-6); if (!v->dco_stop) { v->dco = 1; v->eval(); v->dco = 0; v->eval(); } }
    while (nr < now_s) { nr += 40e-9 * (1 - 3e-6); v->ref_clk = 1; v->eval(); v->ref_clk = 0; v->eval(); }
}
uint32_t rd(uint32_t off) {
    int wait = (int)(rng() % 4); uint32_t d; v->araddr = (uint16_t)off; v->arvalid = 1; v->rready = 0; v->eval();
    for (int k = 0; k < 100; k++) {
        bool f = v->arvalid && v->arready, g = v->rvalid && v->rready; d = v->rdata; tick();
        if (f) v->arvalid = 0;
        if (g) { v->rready = 0; v->eval(); return d; }
        if (v->rvalid && wait-- <= 0) v->rready = 1;
        v->eval();
    }
    fprintf(stderr, "a read of %x without an answer\n", off); stopped = true; return 0xFFFFFFFF;
}
void wr(uint32_t off, uint32_t val) {
    bool a = true, w = true; v->awaddr = (uint16_t)off; v->wdata = val; v->bready = 1;
    for (int k = 0; k < 100; k++) {
        v->awvalid = a; v->wvalid = w; v->eval(); bool fa = a && v->awready, fw = w && v->wready, g = v->bvalid; tick();
        if (fa) a = false;
        if (fw) w = false;
        if (g) { v->awvalid = v->wvalid = v->bready = 0; v->eval(); return; }
    }
    fprintf(stderr, "a write to %x without an answer\n", off); stopped = true;
}
void wait_us(unsigned us) { long n = (long)us * 100, next = 100000L * 20; for (long k = 1; k <= n; k++) { tick(); if (k % next == 0) io_feed(&io); } }
int i2c_dev(int, const uint8_t *, int, uint8_t *, int) { return -1; }
int main() {
    v.reset(new Vnocard_core(&ctx)); v->rstn = 0; for (int k = 0; k < 40; k++) tick(); v->rstn = 1; for (int k = 0; k < 20; k++) tick();
    io_leave(&io); printf("clfmc_io 1\n"); fflush(stdout);
    static char l[1 << 16]; while (!stopped && fgets(l, sizeof l, stdin)) { io_line(&io, l, stdout); fflush(stdout); }
    io_leave(&io); return stopped;
}
