// bsim.cpp - the real gateware (Verilator), the real board program (sw/clfmc_io.c, compiled in) and one module (board.h) wired from KiCad's netlist.
//
// It reads commands on its standard input. A line goes to the board program as sw/clfmc.py would send it over ssh; a line that begins with "!" is the simulator's:
//   ! set NAME VALUE     the scene: v12 vaux v33 vadj jack (volts the carrier and the DC jack bring), far_dbm far_hz (a carrier at RX IN), air_db (the transmitter in the own receiver past every switch, through the pours and the air), howl_dbm (at the receive detector: the receiver's own amplifiers oscillate), ref_in (Hz at REF IN),
//                        temp (the PA, C), feed_rx feed_tx (A drawn from the mast feeds), ppm_vcxo ppm_tcxo ppm_si, si_at (the station oscillator's address), tr_cable (1: TX OUT on the T/R switch's TX jack; 2: its RX jack on RX IN as well), tx_path (the transmitter's phase against the comb, rad), kv (the VCXO's ppm per volt), phase, edges (1: the bus's edges the other way round)
//                        loop_ns: once round the card for a clockless answer; gate_ns: each gate of its settling chain; slow_tx0 to 7, slow_cmp0 to 7: ns more by that pair, by that comparator
//   ! volts JACK V       a voltage at an input jack ("none": open)        ! cable OUTn INm [dB]    a cable from an output ("none": pulled) to an input, with a pad
//   ! cable TXOUT RXIN dB  a cable with a pad in place of the load; its delay goes into loop_ns
//   ! cable REFOUT REFIN [DB]  the same between those two ("cable none REFIN": pulled)
//   ! v NET              a net's voltage                                  ! run US              time passes and nobody feeds the watchdog
//   ! get NAME           tx_hz tx_dbm lo_hz vcxo_hz beat_hz att_tx att_rx code writes time theta tx_on pa tr (1: the T/R switch at transmit) tone_ant (1: the tone goes to the ANT jack) cal (volts at CAL_ON) ref_tx ref_rx ref_out st_hz gbt tone_hz
//   ! log                what the board, the bus or the gateware did against a rule since the last time, "none" if nothing      ! leave
//
// Time stands still between commands. The clocks are true: 100 MHz registers, 80 MHz converter, and so is the serial bus. What takes milliseconds on the board
// (supplies, a synthesizer's 20 ms) runs 50 times as fast, and so does "wait": the watchdog's millisecond is 2000 clocks here.
//
// The bus master is strict and unkind: address and data come in any order, it is not always ready for an answer, and it reports an answer that comes early,
// twice, or does not wait.
#include <memory>
#include <random>
#include "Vsim_top.h"
#include "board.h"
#include "verilated.h"
extern "C" {
#include "../sw/clfmc_io.c"
}
static const int SLOW = 50;
static double slow_now = SLOW;                                          // 1 in a wait that passes in full: the slow parts get no more time than the board's would
static Board b;
static VerilatedContext ctx;
static std::unique_ptr<Vsim_top> v;
static std::mt19937 rng(7);
static double now_s = 0, next_dco = 0, next_ref = 0;
static io_state io = {};
static int owe_b = 0, owe_r = 0, edges_other = 0;
struct Pin { int p = -1, n = -1; };
static std::map<std::string, Pin> fmc;
static Pin line_pin[16], tx_pin[8], out_pin[6], sclk, mosi, miso, strobe, txon, txen, dco, refc, cal, stc, std_;
static double jack_v[7]; static int cable_[7];                          // volts at IN0..6 (NAN: open), and the output a cable brings there (-1: none)
static int in_jack[7], out_jack[7], refin_jack;

static void drive(const Pin &q, int hi) { if (q.n >= 0) { b.pair_out(q.p, q.n, hi); for (int k : {q.p, q.n}) { b.vcc_of[(size_t)k] = b.aadj > 2.1 ? 1.72 : 1.51; b.lo_of[(size_t)k] = b.aadj > 2.1 ? 0.97 : 0.90; } } else b.out(q.p, hi ? Board::HIGH : Board::LOW, b.aadj); }
static double pad_[7];                                                  // dB in a cable
static void jacks() {                                                   // a voltage comes from 0.1 ohm, a cable from the driver's 4 ohm, a cable with a pad from the pad's 50 ohm
    for (int k = 0; k < 7; k++) {
        auto &q = b.pairs_[(size_t)k / 2]; double x = 0, r = 1e9;
        if (!std::isnan(jack_v[k])) { x = jack_v[k]; r = 0.1; }
        if (cable_[k] >= 0) { x = b.v_at(out_jack[cable_[k]]); r = 4; if (pad_[k] > 0) { x *= 2 * 50 / 54.0 * std::pow(10, -pad_[k] / 20); r = 50; } }
        q.v[k & 1] = x; q.rs[k & 1] = r;
    }
    b.solve_jacks(); b.over_jacks();
}
// The clockless answer (rtl/fast_answer.v): while it is on, a line of a window comparator moves only so long after the pairs that made it move: once round the card, without the clock.
// loop_ns: from the pairs over the air path or a cable to the FPGA's pins and through it, back to the pairs. slow_tx, slow_cmp: more for one pair, one comparator (a fault, a longer track).
static double loop_ns = 13.0, slow_tx[8], slow_cmp[8], gate_ns = 0.18, edge_s = 0; struct Due { double t; int to; }; static std::vector<Due> due[8]; static uint32_t pairs_ = 0x33;
static uint32_t seen = ~0u; static int seen_i2c = -1;
static void lines(bool force = false) {                                 // the connector's lines, when one moved
    uint32_t w = (uint32_t)(v->spi_sclk | v->spi_mosi << 1 | v->spi_mosi_oe << 2 | v->cs_strobe << 3 | v->tx_on << 4 | v->tx_enable << 5 | v->out << 6 | v->txi << 12 | v->txq << 16 | v->cal_on << 20 | v->cal_oe << 21 | v->st_low << 22);
    if (force || w != seen) {
        uint32_t d = force ? ~0u : w ^ seen; seen = w;
        drive(sclk, v->spi_sclk); drive(strobe, v->cs_strobe); drive(txon, v->tx_on); drive(txen, v->tx_enable);
        if (v->cal_oe) drive(cal, v->cal_on); else b.out(cal.p, Board::Z, 0);
        { int p = b.station_bus(!(v->st_low & 1), !(v->st_low & 2), stc.p, std_.p);
          for (int k = 0; k < 2; k++) b.out((k ? std_ : stc).p, (v->st_low >> k & 1) || (k && p) ? Board::LOW : Board::Z, 0); }
        b.host_drives_mosi = v->spi_mosi_oe;
        if (v->spi_mosi_oe) drive(mosi, v->spi_mosi); else if (!b.adc.answering) b.out(mosi.p, Board::Z, 0);
        if (d >> 6) { for (int k = 0; k < 6; k++) drive(out_pin[k], v->out >> k & 1); for (int k = 0; k < 4; k++) { drive(tx_pin[k], v->txi >> k & 1); drive(tx_pin[4 + k], v->txq >> k & 1); } }
        b.settle();
        static const char *watch = getenv("BSIM_WATCH");                // nets to print at every change of the lines, by name, with commas
        if (watch) { fprintf(stderr, "%.2f us", now_s * 1e6); std::stringstream ss(watch); std::string x; while (std::getline(ss, x, ',')) fprintf(stderr, " %s=%.2f", x.c_str(), b.volts(b.net(x))); fprintf(stderr, "\n"); }
        if (d >> 4) { b.slow_parts(); jacks(); if (v->fast_on) b.baseband(0); b.comparators(); }      // a clockless answer finds the arms where the pairs have put them; else they follow the converter's clock
    }
    double m = b.level(miso.p);
    v->spi_miso = !std::isnan(m) && m > 0.5 * b.aadj; v->spi_mosi_in = b.v_at(mosi.p) > 0.5 * b.aadj;
    int i = v->i2c_low;
    if (force || i != seen_i2c) { seen_i2c = i; b.i2c(!(i & 1), !(i & 2)); if (b.moved) { b.slow_parts(); b.settle(); } }
    v->i2c_in = (uint8_t)(b.l_scl | b.l_sda << 1);
    v->st_in = (uint8_t)((b.v_at(stc.p) > 0.5 * b.aadj && b.aadj > 1) | (b.v_at(std_.p) > 0.5 * b.aadj && b.aadj > 1) << 1);      // the strap, and the bus's lines
    uint16_t l = 0;
    for (int k = 0; k < 16; k++) if (line_pin[k].p >= 0) l |= (uint16_t)(b.pair_in(line_pin[k].p, line_pin[k].n) << k);
    uint32_t tx = (uint32_t)(v->txi | v->txq << 4), moved = tx ^ pairs_; pairs_ = tx;
    if (!v->fast_on) { for (auto &q : due) q.clear(); edge_s = now_s; v->line = l; return; }
    double late = 0; int n = 0; for (int k = 0; k < 8; k++) if (moved >> k & 1) { late += slow_tx[k]; n++; }
    if (n && (v->line & 0x66)) late += n * v->fast_gates * gate_ns;     // an answer to something other than the idle waits for the settling chain
    if (n) late /= n;                                                   // of several pairs in one edge each moves the level by its part
    for (int k = 0; k < 8; k++) {
        int will = due[k].empty() ? v->line >> k & 1 : due[k].back().to;
        if ((l >> k & 1) != will) due[k].push_back({edge_s + (loop_ns + late + slow_cmp[k]) * 1e-9, l >> k & 1});
    }
    v->line = (uint16_t)((l & 0xFF00) | (v->line & 0xFF));
}
static void round_the_card() {                                          // the edges that arrive before now, each at its own time
    for (;;) {
        int k = -1; for (int j = 0; j < 8; j++) if (!due[j].empty() && (k < 0 || due[j].front().t < due[k].front().t)) k = j;
        if (k < 0 || due[k].front().t > now_s) break;
        edge_s = due[k].front().t; v->line = (uint16_t)((v->line & ~(1u << k)) | (unsigned)due[k].front().to << k); due[k].erase(due[k].begin());
        v->eval(); lines();
    }
    edge_s = now_s;
}
static double ref_hz() {                                                // what the clock buffer U640 passes to REF_CLK
    if (b.V(b.P("U640", "VCC")) < 2 || b.P("U640", "OUTP0") != refc.p || b.P("U640", "OUTN0") != refc.n || b.stuck.count(refc.p) || b.stuck.count(refc.n)) return 0;
    return b.clk(b.P("U640", b.v_at(b.n_clksel) > 1.2 ? "INP1" : "INP0"));
}
static long ticks = 0; static int stuck_hi = 0;
static void tick() {                                                    // one cycle of the register clock
    now_s += 10e-9; ticks++;
    bool bv = v->bvalid, br = v->bready, rv = v->rvalid, rr = v->rready; uint32_t rdat = v->rdata;
    bool awf = v->awvalid && v->awready, wf = v->wvalid && v->wready, arf = v->arvalid && v->arready;
    v->clk = 1; v->eval();
    static int aws = 0, ws = 0;
    aws += awf; ws += wf; if (aws && ws) { aws--; ws--; owe_b++; } owe_r += arf;
    if (bv && br) owe_b--;
    if (rv && rr) owe_r--;
    if (v->bvalid && owe_b <= 0) b.note("bus: an answer to a write that nobody made");
    if (v->rvalid && owe_r <= 0) b.note("bus: an answer to a read that nobody made");
    if (bv && !br && !v->bvalid) b.note("bus: a write's answer did not wait");
    if (rv && !rr && (!v->rvalid || v->rdata != rdat)) b.note("bus: a read's answer did not wait");
    round_the_card();
    lines();
    v->clk = 0; v->eval();
    // the converter and the reference on their own clocks
    bool adc_on = b.adc.there && b.adc.up && dco.p == b.adc.dco && !b.stuck.count(dco.p);
    if (next_dco < now_s - 1e-6) next_dco = now_s;
    while (next_dco < now_s) {
        next_dco += 12.5e-9; b.baseband(12.5e-9);
        if (!adc_on) continue;
        int a = b.adc_code(false), c = b.adc_code(true); bool il = b.adc.m[0x14] >> 5 & 1;
        if (!il) c = a;                                                 // without the interleaved mode the pins carry channel A alone
        a = b.adc_pins(a) | stuck_hi; c = b.adc_pins(c) | stuck_hi; b.adc_even = !b.adc_even;
        v->adc_r = (uint8_t)(edges_other ? c : a); v->adc_f = (uint8_t)(edges_other ? a : c);
        v->eval(); v->adc_dco = 1; v->eval(); v->adc_dco = 0; v->eval();
    }
    static double fr = 0;
    if (ticks % 100 == 0) fr = ref_hz();
    if (next_ref < now_s - 1e-6) next_ref = now_s;
    while (fr > 0 && next_ref < now_s) { next_ref += 1 / fr; v->ref_clk = 1; v->eval(); v->ref_clk = 0; v->eval(); }
    if (ticks % 100 == 0) { b.slow_step(1e-6 * slow_now); b.slow_parts(); b.settle(); jacks(); b.comparators(); }
}
// ---- the four functions of the platform
uint32_t rd(uint32_t off) {
    int wait = (int)(rng() % 4), early = (int)(rng() % 2); uint32_t d = 0;
    if (off == 0x60) { b.comparators(); for (int k = 0; k < 4; k++) tick(); }      // the comparators follow the arms' noise in a nanosecond; elsewhere here they are looked at once a microsecond
    v->araddr = (uint16_t)off; v->arvalid = 1; v->rready = (uint8_t)early;
    for (int k = 0; k < 100; k++) {
        bool f = v->arvalid && v->arready, g = v->rvalid && v->rready; d = v->rdata;
        if (v->rvalid && v->arvalid && !f) b.note("bus: a read answered before its address was taken");
        tick();
        if (f) v->arvalid = 0;
        if (g) { v->rready = 0; v->eval(); return d; }
        if (v->rvalid && !v->rready && wait-- <= 0) v->rready = 1;
        v->eval();
    }
    b.note("bus: a read without an answer"); v->arvalid = 0; v->rready = 0;
    return 0xFFFFFFFF;
}
void wr(uint32_t off, uint32_t val) {
    int order = (int)(rng() % 3), late = 1 + (int)(rng() % 3), wait = (int)(rng() % 4), early = (int)(rng() % 2);
    bool a = true, w = true;
    v->awaddr = (uint16_t)off; v->wdata = val; v->bready = (uint8_t)early;
    for (int k = 0; k < 100; k++) {
        v->awvalid = a && (order != 1 || k >= late); v->wvalid = w && (order != 2 || k >= late); v->eval();
        bool fa = v->awvalid && v->awready, fw = v->wvalid && v->wready, g = v->bvalid && v->bready;
        tick();
        if (fa) a = false;
        if (fw) w = false;
        if (g) { v->bready = 0; v->awvalid = 0; v->wvalid = 0; v->eval(); return; }
        if (v->bvalid && !v->bready && wait-- <= 0) v->bready = 1;
    }
    b.note("bus: a write without an answer"); v->awvalid = v->wvalid = v->bready = 0;
}
static void pass(double us, bool feed) {                                // board time
    long n = (long)std::ceil(us * 100 / SLOW), next = 2000L * 50;
    for (long k = 1; k <= n; k++) { tick(); if (feed && k % next == 0) io_feed(&io); }
}
// A wait of 10 us to 1 ms is one for the gateware and the converter, whose clocks are not squeezed: point() in sw/clfmc.py waits so for its samples. It passes in full.
void wait_us(unsigned us) { bool full = us >= 10 && us < 1000; slow_now = full ? 1 : SLOW; pass(full ? us * (double)SLOW : us, false); slow_now = SLOW; }
int i2c_dev(int, const uint8_t *, int, uint8_t *, int) { return -2; }

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: bsim FOLDER\n"); return 2; }
    std::string dir = argv[1];
    v.reset(new Vsim_top(&ctx));
    b.load(dir);
    { std::ifstream f(dir + "/fmc.txt"); std::string s, p, n; while (f >> s >> p >> n) { Pin q; q.p = b.P("J101", p); if (n != "-") q.n = b.P("J101", n); fmc[s] = q; } }
    auto at = [&](const std::string &s) { if (!fmc.count(s)) { fprintf(stderr, "the interface table has no %s\n", s.c_str()); exit(1); } return fmc[s]; };
    for (int k = 0; k < 4; k++) { line_pin[k] = at("IW" + std::to_string(k + 1)); line_pin[4 + k] = at("QW" + std::to_string(k + 1)); tx_pin[k] = at("TXI" + std::to_string(k)); tx_pin[4 + k] = at("TXQ" + std::to_string(k)); }
    line_pin[8] = at("SGN_I");
    for (int k = 0; k < 7; k++) { jack_v[k] = NAN; cable_[k] = -1; if (k == 3) continue; line_pin[9 + k] = at("IN" + std::to_string(k)); in_jack[k] = b.net("IN" + std::to_string(k) + "_JACK"); }
    for (int k = 0; k < 6; k++) { out_pin[k] = at("OUT" + std::to_string(k)); out_jack[k] = b.net("OUT" + std::to_string(k) + "_JACK"); }
    sclk = at("SPI_SCLK"); mosi = at("SPI_MOSI"); miso = at("SPI_MISO"); strobe = at("SPI_CS_STROBE"); txon = at("TX_ON"); txen = at("TX_ENABLE"); cal = at("CAL_ON"); stc = at("ST_SCL"); std_ = at("ST_SDA"); dco = at("ADC_DCO"); refc = at("REF_CLK");
    for (int k = 0; k < 8; k++) {                                       // the data pins: which of the converter's bits arrives on each line of the connector
        b.adc.bit[k] = -1;
        int n = at("ADC_D" + std::to_string(4 + k)).p;
        for (int j = 0; j < 8; j++) if (b.P("U910", "D" + std::to_string(6 + j) + "A") == n) b.adc.bit[k] = j;
        if (b.stuck.count(n)) { b.adc.bit[k] = -1; stuck_hi |= (b.stuck[n] > 1) << k; }
    }
    refin_jack = b.net("REFIN_JACK"); b.rail[(size_t)refin_jack] = 0;
    v->rstn = 0; v->eval(); lines(true);
    for (int k = 0; k < 40; k++) tick();
    v->rstn = 1;
    for (int k = 0; k < 10; k++) tick();
    b.log.clear();
    printf("clfmc_io 2\n"); fflush(stdout);
    static char l[1 << 16];
    while (fgets(l, sizeof l, stdin)) {
        if (l[0] != '!') { io_line(&io, l, stdout); fflush(stdout); continue; }
        std::stringstream s(l + 1); std::string op, n, x; s >> op >> n >> x; double y = atof(x.c_str());
        if (op == "set") {
            std::map<std::string, double *> m = {{"v12", &b.f12}, {"vaux", &b.faux}, {"v33", &b.f3}, {"vadj", &b.fadj}, {"jack", &b.jack}, {"far_dbm", &b.far_dbm}, {"air_db", &b.air_db}, {"far_hz", &b.far_hz}, {"ref_in", &b.ref_in},
                {"temp", &b.temp_pa}, {"feed_rx", &b.feed_a[0]}, {"feed_tx", &b.feed_a[1]}, {"st_loss", &b.st_loss}, {"leak_i", &b.leak[0]}, {"leak_q", &b.leak[1]}, {"ppm_vcxo", &b.ppm_vcxo}, {"ppm_tcxo", &b.ppm_tcxo}, {"ppm_si", &b.ppm_si}, {"si_at", &b.si_at}, {"tr_cable", &b.tr_cable}, {"tx_path", &b.tx_path}, {"kv", &b.kv_ppm}, {"phase", &b.sim_phase}, {"howl_dbm", &b.howl_dbm}};
            if (n == "loop_ns") loop_ns = y; else if (n == "gate_ns") gate_ns = y; else if (n.rfind("slow_tx", 0) == 0) slow_tx[atoi(n.c_str() + 7) & 7] = y; else if (n.rfind("slow_cmp", 0) == 0) slow_cmp[atoi(n.c_str() + 8) & 7] = y;
            else if (n == "edges") edges_other = y > 0; else if (m.count(n)) *m[n] = y; else { printf("bad\n"); fflush(stdout); continue; }
            printf("ok\n");
        } else if (op == "volts") { int k = atoi(n.c_str() + 2); jack_v[k] = x == "none" ? NAN : y; cable_[k] = -1; printf("ok\n"); }
        else if (op == "cable" && (n == "REFOUT" || x == "REFIN")) { b.ref_loop = n == "REFOUT"; b.ref_pad = 0; s >> b.ref_pad; if (b.ref_loop) b.plugged("REFIN"); printf("ok\n"); }
        else if (op == "cable" && n == "TXOUT") { double d = 0; s >> d; b.air_db = -d; printf("ok\n"); }
        else if (op == "cable") { { int k = atoi(x.c_str() + 2); double d = 0; s >> d; pad_[k] = d; jack_v[k] = NAN; cable_[k] = n == "none" ? -1 : atoi(n.c_str() + 3); if (cable_[k] >= 0) b.plugged("IN" + std::to_string(k)); } printf("ok\n"); }
        else if (op == "v") printf("%.6g\n", b.volts(b.net(n)));
        else if (op == "run") { pass(atof(n.c_str()), false); printf("ok\n"); }
        else if (op == "get") {
            double lo = b.rx && b.fref_rx > 0 && b.rx->f > 0 ? b.rx->f / b.fref_rx * (b.rx_vcxo ? b.f_vcxo : b.fref_rx) : 0, car = b.st_path ? b.f_tx : b.far_hz;
            std::map<std::string, double> m = {{"tx_hz", b.f_tx}, {"tx_dbm", b.tx_dbm}, {"lo_hz", b.f_lo > 0 ? lo : 0}, {"vcxo_hz", b.f_vcxo}, {"beat_hz", car - lo}, {"bb_i", b.tx_iq.real()}, {"bb_q", b.tx_iq.imag()}, {"att_tx", b.atx ? b.atx->db : -1}, {"att_rx", b.arx ? b.arx->db : -1},
                {"code", b.vcd.code}, {"writes", b.vcd.writes}, {"time", now_s}, {"theta", std::arg(std::complex<double>(b.iamp - 0.003, b.qamp + 0.002))}, {"tx_on", b.tx_on}, {"tr", b.tr_tx}, {"tone_hz", b.tone_hz}, {"tone_ant", b.tone_ant}, {"cal", b.v_at(cal.p)}, {"st_hz", b.st_hz}, {"ref_out", b.clk(b.net("REFOUT_DRV"))}, {"ref_tx", b.fref_tx}, {"ref_rx", b.fref_rx}, {"gbt", b.clk(b.net("GBTCLK_P"))}, {"pa", b.V(b.n_pa)}, {"rx_dbm", b.rx_dbm}};
            if (n.rfind("trip", 0) == 0) m[n] = b.trip((size_t)atoi(n.c_str() + 4));      // trip0 to trip8: the threshold at which U900 to U908 turns now
            printf("%.12g\n", m.count(n) ? m[n] : NAN);
        } else if (op == "log") { if (b.log.empty()) printf("none"); const char *sep = ""; for (auto &e : b.log) { printf("%s%s (%d)", sep, e.first.c_str(), e.second); sep = "; "; } printf("\n"); b.log.clear(); }
        else if (op == "clk") printf("%.9g\n", b.clk(b.net(n)));
        else if (op == "used") { const char *sep = ""; for (auto &e : b.used) { printf("%s%s", sep, e.c_str()); sep = ";"; } printf("\n"); }
        else if (op == "leave") { int e = io_leave(&io); if (e) printf("left on %x\n", e); else printf("ok\n"); }
        else if (op == "idle") {                                        // the host is silent for so many ms of the helper's clock: its poll loop
            unsigned ms = (unsigned)atoi(n.c_str()), k; int e = 0;
            for (k = 50; k <= ms && !(e = io_idle(&io, k, k)); k += 50) pass(50e3, false);
            if (e) io_leave(&io);
            printf(e ? "left\n" : "ok\n");
        }
        else if (op == "nak") { b.deaf_at = strtol(n.c_str(), 0, 16); b.deaf_from = atoi(x.c_str()); int m = 1; s >> m; b.deaf_n = m; printf("ok\n"); }      // nak ADDR K N: of the next transactions with ADDR, N from the K-th on (0: the next) are not acknowledged
        else if (op == "stick") { if (x == "none") b.stuck.erase(b.net(n)); else b.stuck[b.net(n)] = y; printf("ok\n"); }                                     // a net held at so many volts from now on
        else printf("bad\n");
        fflush(stdout);
    }
    io_leave(&io);
    return 0;
}
