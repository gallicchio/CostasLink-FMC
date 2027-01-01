// tsim.cpp - nocard_core.v (Verilator) with the clocks, the pads and the program's side of the bus. It answers commands on its standard input as sw/timing_io.c does on a board, being compiled with it, so the same Python runs
// against both. Time is in femtoseconds. What it knows and the gateware does not: when each edge truly came. "! edges K" gives the last rises at source K (0 free, 1 stepped, 2.. pads 0..3; 8.. the pads' falls)
// as second and femtoseconds after the clock edge at which the stamps' second began: a stamp must say the same.
//   ! set NAME VALUE    jitter (ps rms on every source's edge), free_ppm, tapfs (one fine step, fs), padfs (the way through a pad and back, fs), stop (1: the station's clock stands still), pull (level of a resting pad), odd (the odd ns of a tick leave so many ps late, as a clock with unequal halves makes them)
#include <cmath>
#include <cstdio>
#include <cstring>
#include <deque>
#include <map>
#include <memory>
#include <random>
#include <string>
#include "Vnocard_core.h"
#include "verilated.h"
extern "C" {
#include "../sw/timing_io.c"
}
#ifndef TICK_S
#define TICK_S 125000000
#endif
typedef long long fs_t;
static VerilatedContext ctx; static std::unique_ptr<Vnocard_core> v; static std::mt19937_64 rng(5); static std::normal_distribution<double> gauss(0, 1);
static double jitter = 0, free_ppm = 7.3, tapfs = 4300, padfs = 1500000, odd = 0; static bool stopclk = false; static int pull = 0; static bool dead = false;
static fs_t now = 0, tstation = 0, tbus = 5000, tfree = 1234567, tstep = 0; static int n5 = 0;
static fs_t steps = 0; static int psbusy = 0;                    // the stepped clock: this many steps of 2 ps * 1000 / 168 (1/56 of 666.7 ps = 11.905 ps)
struct Ed { fs_t t; int which, lev; };
static std::multimap<fs_t, Ed> due;                               // changes under way to the inputs
static int src[6] = {0, 0, 0, 0, 0, 0}; static fs_t t_second = 0; static long long seconds = 0; static int was_s = 1;
static std::deque<std::pair<long long, fs_t>> rises[12];             // 0..5 the rises, 6..11 the falls
static int last_bit[4] = {0, 0, 0, 0}, last_ev[2] = {0, 0};
static void at(fs_t t) { now = t; ctx.time((uint64_t)t); }
static int pads() { return v->dead ? 0 : v->pads_on; }                 // a pad that is not driven is taken to `pull`
static void apply() {
    int on = pads(), x = 0;
    for (int k = 0; k < 4; k++) x |= (on >> k & 1 ? src[2 + k] : pull) << k;
    v->pad_in = (uint8_t)x;
}
static void note(int k) { rises[k].push_back({seconds, now - t_second}); if (rises[k].size() > 200000) rises[k].pop_front(); }
// the sources' registers change right after their clocks: their edge is delayed here by the jitter and by nothing else. Verilator has the source inside, so the clock itself is moved
static void station_edge() {                                      // clk5, and clk with every fourth
    bool four = n5 == 0; v->clk5 = 1; if (four) v->clk = 1;
    if (four) { if (psbusy && !--psbusy) v->ps_done = 1; else v->ps_done = 0; }
    int go = v->ps_go, up = v->ps_up; v->eval();
    if (four) {
        if (v->ps_go && !go) { psbusy = 12; steps += v->ps_up ? 1 : -1; }
        (void)up;
        if (v->second_s) { t_second = now; seconds += !was_s; }          // at the start the number stands at 0 for some ticks: the last of them counts
        was_s = v->second_s;
        for (int k = 0; k < 4; k++) {                             // the eight bits now standing leave from here on: one tick for the serializer
            unsigned b = (v->bits >> (8 * k)) & 255; int tp = (int)((v->tap >> (9 * k)) & 511);
            for (int i = 0; i < 8; i++) { int l = (b >> i) & 1; if (l != last_bit[k]) { last_bit[k] = l;
                fs_t t = now + 8000000 + 1000000LL * i + (i & 1 ? (fs_t)(1000 * odd) : 0) + (fs_t)(tp * tapfs) + (fs_t)padfs + (fs_t)(1000 * jitter * gauss(rng)); due.insert({t, Ed{t, 2 + k, l}}); } }
        }
    }
    n5 = (n5 + 1) % 4;
}
static void upto(fs_t end) {
    for (;;) {
        fs_t t = tbus; int w = 0;
        if (!stopclk && tstation < t) { t = tstation; w = 1; }
        if (tfree < t) { t = tfree; w = 2; }
        if (tstep < t) { t = tstep; w = 3; }
        if (!due.empty() && due.begin()->first <= t) { t = due.begin()->first; w = 4; }
        if (t > end) return;
        if (t > now) at(t);
        static int was_on = 0; int on = pads();
        if (on != was_on) {                                       // driven or let go: that is an edge too, if the serializer stood high
            for (int k = 0; k < 4; k++) if ((on ^ was_on) >> k & 1 && src[2 + k] != pull) note(2 + k + ((on >> k & 1 ? src[2 + k] : pull) ? 0 : 6));
            was_on = on; apply(); v->eval();
        }
        switch (w) {
        case 0: v->bclk = 1; v->eval(); v->bclk = 0; v->eval(); tbus += 10000000; return;      // one cycle of the bus: the caller looks at it
        case 1: station_edge(); v->clk5 = 0; if (n5 == 2) v->clk = 0; v->eval(); tstation += 2000000; break;
        case 2: v->free_clk = 1; v->eval(); v->free_clk = 0; v->eval(); if (v->free_ev && !last_ev[0]) note(0); last_ev[0] = v->free_ev;
            { static double base = 1234567; static long long n = 0; n++; base += 1e15 / 300e6 * (1 - free_ppm * 1e-6); tfree = (fs_t)(base + 1000 * jitter * gauss(rng)); } break;
        case 3: v->step_clk = 1; v->eval(); v->step_clk = 0; v->eval(); if (v->step_ev && !last_ev[1]) note(1); last_ev[1] = v->step_ev;
            { static long long n = 0; n++; tstep = (fs_t)(300000 + n * 8000000LL + (double)steps * 2e6 / 168 + 1000 * jitter * gauss(rng)); if (tstep <= now) tstep = now + 1; } break;
        case 4: { Ed e = due.begin()->second; due.erase(due.begin()); src[e.which] = e.lev; apply(); v->eval(); if (pads() >> (e.which - 2) & 1) note(e.which + (e.lev ? 0 : 6)); } break;
        }
    }
}
static void tick() { upto(now + 1000000000LL); }                 // up to the next cycle of the bus
uint32_t rd(uint32_t off) {
    int wait = (int)(rng() % 3); uint32_t d; v->araddr = (uint16_t)off; v->arvalid = 1; v->rready = 0; v->eval();
    for (int k = 0; k < 3000; k++) {
        bool f = v->arvalid && v->arready, g = v->rvalid && v->rready; d = v->rdata; tick();
        if (f) v->arvalid = 0;
        if (g) { v->rready = 0; v->eval(); return d; }
        if (v->rvalid && wait-- <= 0) v->rready = 1;
        v->eval();
    }
    fprintf(stderr, "a read of %x without an answer\n", off); dead = true; return 0xFFFFFFFF;
}
void wr(uint32_t off, uint32_t val) {
    bool a = true, w = true; v->awaddr = (uint16_t)off; v->wdata = val; v->bready = 1;
    for (int k = 0; k < 3000; k++) {
        v->awvalid = a; v->wvalid = w; v->eval(); bool fa = a && v->awready, fw = w && v->wready, g = v->bvalid; tick();
        if (fa) a = false;
        if (fw) w = false;
        if (g) { v->awvalid = v->wvalid = v->bready = 0; v->eval(); return; }
    }
    fprintf(stderr, "a write to %x without an answer\n", off); dead = true;
}
void wait_us(unsigned us) { for (long k = 0; k < (long)us * 100; k++) tick(); }
static void talk(char *l, FILE *o) {
    char n[32]; double x; int k;
    if (sscanf(l, "! edges %d", &k) == 1 && k >= 0 && k < 12) { for (auto &e : rises[k]) fprintf(o, "%lld:%lld ", e.first, e.second); fprintf(o, "\n"); rises[k].clear(); return; }
    if (sscanf(l, "! set %31s %lf", n, &x) == 2) {
        std::string s = n;
        if (s == "jitter") jitter = x; else if (s == "free_ppm") free_ppm = x; else if (s == "tapfs") tapfs = x; else if (s == "padfs") padfs = x; else if (s == "odd") odd = x;
        else if (s == "stop") { if (stopclk && !x) tstation = now + 1000000; stopclk = x != 0; } else if (s == "pull") { pull = x != 0; apply(); } else { fprintf(o, "bad\n"); return; }
        fprintf(o, "ok\n"); return;
    }
    fprintf(o, "bad\n");
}
int main() {
    v.reset(new Vnocard_core(&ctx)); v->rstn = 0; v->locked = 7; for (int k = 0; k < 40; k++) tick(); v->rstn = 1; for (int k = 0; k < 1200; k++) tick();      // clock_alive.v looks at the clock for 10 us before it lets a pad be driven
    printf("timing_io 1\n"); fflush(stdout);
    static char l[1 << 16]; while (!dead && fgets(l, sizeof l, stdin)) { if (l[0] == '!') talk(l, stdout); else io_line(l, stdout); fflush(stdout); }
    return dead;
}
