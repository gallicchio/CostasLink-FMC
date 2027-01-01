// board.h - one CostasLink-FMC module as its schematic has it: supplies, serial bus, I2C, switches, telemetry, and enough of the radio to answer itself.
//
// The wiring comes from nets.txt and the voltages behind resistors from maps.txt (prepare.py, from KiCad's netlist). Only what a chip does with its own pins is
// written here, by the pin's name, from its data sheet. A swapped pin or an open net in the schematic therefore shows as a chip that does not answer.
// Slow things (supplies rising, waits of milliseconds) run `slow` times faster than the clocks: a second of board time is then a matter of seconds here.
//
// What is only roughly right: the radio (levels in dB, no noise figure, no reflections), the detectors (22 mV a dB, 15 dBm), currents (constants).
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <functional>
#include <map>
#include <random>
#include <set>
#include <sstream>
#include <string>
#include <vector>

struct Board {
    enum Drive { Z = 0, LOW = 1, HIGH = 2 };
    // ---- the netlist
    std::map<std::string, std::string> value;                                    // part -> value
    std::map<std::string, std::map<std::string, std::string>> pin;               // part -> pin's name (or its number) -> net
    std::map<std::string, std::vector<std::pair<std::string, double>>> maps;     // node -> its sources and weights
    std::map<std::string, int> id;
    std::vector<std::string> name;
    std::vector<double> rail, vcc_of, lo_of;                                            // volts held by a supply or a jack; the level a driven HIGH has
    std::vector<int> drv;
    struct Res { int a, b; double r; };
    std::vector<Res> res;
    std::vector<std::vector<int>> at;
    std::map<std::string, int> log;                                              // what went wrong, and how often
    double t = 0, slow = 50;                                                     // seconds of board time for the slow things

    void note(const std::string &s) { log[s]++; }
    int net(const std::string &n) {
        auto i = id.find(n);
        if (i != id.end()) return i->second;
        int k = (int)name.size();
        id[n] = k; name.push_back(n); rail.push_back(NAN); vcc_of.push_back(3.3); lo_of.push_back(0); drv.push_back(Z); at.emplace_back();
        return k;
    }
    bool has(const std::string &r) const { return value.count(r) > 0; }
    std::set<std::string> used;                                                  // the pins this model asks for: what tb/test_faults.py breaks
    int P(const std::string &ref, const std::string &p) {                        // the net at a pin, by name; a pin that is not there gets a net of its own
        auto i = pin.find(ref);
        if (i == pin.end()) return net("no part " + ref);
        auto j = i->second.find(p);
        used.insert(ref + " " + p);
        return net(j == i->second.end() ? "open " + ref + "." + p : j->second);
    }
    static double ohms(std::string v) {
        double m = 1;
        for (auto &c : v) if (strchr("kKRM", c) && c) { m = c == 'k' || c == 'K' ? 1e3 : c == 'M' ? 1e6 : 1; c = '.'; }
        return atof(v.c_str()) * m;
    }
    void add(int a, int b, double r) { at[(size_t)a].push_back((int)res.size()); at[(size_t)b].push_back((int)res.size()); res.push_back({a, b, std::max(r, 0.01)}); }
    void load(const std::string &dir) {
        std::ifstream f(dir + "/nets.txt"); std::string l;
        while (std::getline(f, l)) {
            std::stringstream s(l); std::string r, v, p, fn, n;
            if (!(s >> r >> v >> p >> fn >> n)) continue;
            if (r == "STUCK") { stuck[net(n)] = atof(v.c_str()); continue; }     // a fault put in by tb/test_faults.py: a net held at so many volts
            if (r == "LIMIT") { std::string lo; s >> lo; limits.push_back({p, fn, net(n), net(lo.empty() ? "GND" : lo), atof(v.c_str())}); continue; }      // a supply pin's absolute maximum
            value[r] = v; pin[r][p] = n;
            if (fn != "-") pin[r][fn] = n;
        }
        std::ifstream g(dir + "/maps.txt");
        while (std::getline(g, l)) {
            std::stringstream s(l); std::string n, k; double w; s >> n; auto &m = maps[n];
            while (s >> k >> w) m.push_back({k, w});
        }
        for (auto &m : maps) { int n = net(m.first); std::vector<std::pair<int, double>> l; for (auto &p : m.second) l.push_back({net(p.first), p.second}); lin[n] = l; }
        if (value.empty()) { fprintf(stderr, "no netlist in %s\n", dir.c_str()); exit(1); }
        for (auto &p : value) {
            char k = p.first[0]; auto &q = pin[p.first];
            if (!q.count("1") || !q.count("2") || q.count("3")) continue;
            if (k == 'R' && isdigit(p.first[1])) add(net(q["1"]), net(q["2"]), ohms(p.second));
            if (k == 'L' || p.first.rfind("FB", 0) == 0) add(net(q["1"]), net(q["2"]), 0.05);
            if (k == 'C' && isdigit(p.first[1])) { int a = net(q["1"]), b = net(q["2"]); if (name[(size_t)a] != "GND" && name[(size_t)b] != "GND") { caps[a].push_back(b); caps[b].push_back(a); } }
        }
        rail[(size_t)net("GND")] = 0;
        throw_dice();
        wire();
    }
    std::map<int, double> stuck;
    std::map<int, std::vector<int>> caps;                    // what a clock passes and a level does not

    double level(int n, int from = -1, int depth = 0) {      // volts: a supply, a driven pin, or resistors to somewhere
        auto st = stuck.find(n);
        if (st != stuck.end()) return st->second;
        size_t i = (size_t)n;
        if (!std::isnan(rail[i])) return rail[i];
        if (drv[i] == HIGH) return vcc_of[i];
        if (drv[i] == LOW) return lo_of[i];
        if (depth > 4) return NAN;
        double g = 0, s = 0;
        for (int k : at[i]) {
            if (k == from) continue;
            const Res &q = res[(size_t)k];
            double v = level(q.a == n ? q.b : q.a, k, depth + 1);
            if (!std::isnan(v)) { g += 1 / q.r; s += v / q.r; }
        }
        return g > 0 ? s / g : NAN;
    }
    std::map<int, std::vector<std::pair<int, double>>> lin;
    double volts(int n) {                                    // through maps.txt, for the analog nodes
        auto st = stuck.find(n);
        if (st != stuck.end()) return st->second;
        auto m = lin.find(n);
        if (m == lin.end()) return v_at(n);
        double v = 0;
        for (auto &p : m->second) v += v_at(p.first) * p.second;
        return v;
    }
    double volts(const std::string &n) { return volts(net(n)); }
    int in(int n, double vcc) {                              // a logic input; a level between the thresholds is a fault of the design
        double v = level(n);
        if (std::isnan(v)) { if (V(n_33d) > 3 && v_at(n_pg) > 2) note("floating input " + name[(size_t)n]); return 0; }     // before "rails good" the translators are off and the lines behind them float
        if (v > 0.3 * vcc && v < 0.65 * vcc) note("undefined level at " + name[(size_t)n]);
        return v > 0.5 * vcc;
    }
    std::map<int, const void *> owner;
    void let(int n, const void *who, int d, double v) {      // an output on a shared line: only its owner lets go of it, and two at once is a fault
        auto &o = owner[n];
        if (d == Z) { if (o == who) { drv[(size_t)n] = Z; o = nullptr; } return; }
        if (o && o != who && drv[(size_t)n] != Z) note("two outputs drive " + name[(size_t)n]);
        o = who; drv[(size_t)n] = d; vcc_of[(size_t)n] = v;
    }
    void out(int n, int d, double v) { drv[(size_t)n] = d; vcc_of[(size_t)n] = v; lo_of[(size_t)n] = 0; }
    void pair_out(int p, int n, int s) { out(p, s ? HIGH : LOW, 1.375); lo_of[(size_t)p] = 1.025; out(n, s ? LOW : HIGH, 1.375); lo_of[(size_t)n] = 1.025; }      // LVDS
    bool pair_in(int p, int n) { double x = level(p), y = level(n); return !std::isnan(x) && !std::isnan(y) && x - y > 0.1; }        // 100 ohm between the legs: with one of them open there is no difference
    double v_at(int n) { double v = level(n); return std::isnan(v) ? 0 : v; }

    // ---- the supplies
    double f12 = 0, faux = 0, f3 = 0, fadj = 0, jack = 0;    // what the carrier and the jack bring
    double a12 = 0, aaux = 0, a3 = 0, aadj = 0, ajack = 0;   // risen so far
    struct Reg { std::string ref, kind; int in, out, en, pg, fb; double v, v0 = 0; };
    std::vector<Reg> regs;
    bool rail_ok(int n, double min) { double v = rail[(size_t)n]; return !std::isnan(v) && v >= min; }
    struct Limit { std::string ref, pin; int hi, lo; double v; };
    std::vector<Limit> limits;
    std::set<std::string> dead;                              // parts a supply has gone over their absolute maximum: a regulator gives nothing any more, any other part shorts its rail
    double between(int a, int b) { double g = 0; for (int k : at[(size_t)a]) { const Res &q = res[(size_t)k]; if ((q.a == a ? q.b : q.a) == b) g += 1 / q.r; } return g > 0 ? 1 / g : INFINITY; }
    // volts a regulator is set to by the parts round it, from its maker's formula; 99 where nothing holds it back
    double divider(double fb, int out, int n) {              // the output that puts fb volts on the feedback pin n
        double top = between(out, n), bottom = between(n, net("GND"));
        if (std::isinf(top)) return std::isinf(bottom) && out == n ? fb : 99;
        return std::isinf(bottom) ? fb : fb * (1 + top / bottom);
    }
    void regulators() {
        for (auto &p : value) {
            const std::string &v = p.second, &r = p.first; Reg q{r, "", -1, -1, -1, -1, -1, 0};
            if (v.rfind("TPS259470", 0) == 0) { q.kind = "fuse"; q.in = P(r, "IN"); q.out = P(r, "OUT"); q.en = P(r, "EN/UVLO"); }
            else if (v.rfind("TPS62933", 0) == 0) {
                q.kind = "buck"; q.in = P(r, "VIN"); q.en = P(r, "EN"); int sw = P(r, "SW");
                for (auto &l : value) if (l.first[0] == 'L' && pin[l.first].count("2") && (P(l.first, "1") == sw || P(l.first, "2") == sw)) q.out = P(l.first, "1") == sw ? P(l.first, "2") : P(l.first, "1");
                if (q.out >= 0) q.v = divider(0.8, q.out, P(r, "FB"));
            }
            else if (v.rfind("TPS7A94", 0) == 0) { q.kind = "ldo"; q.in = P(r, "IN"); q.out = P(r, "OUT"); q.en = P(r, "EN_UV"); q.pg = P(r, "PG"); q.fb = P(r, "FB_PG"); q.v = std::min(99.0, 150e-6 * between(P(r, "NR/SS"), net("GND"))); }
            else if (v.rfind("TPS7A20", 0) == 0) { q.kind = "ldo"; q.in = P(r, "IN"); q.out = P(r, "OUT"); q.en = P(r, "EN"); q.v = atoi(v.substr(7, 2).c_str()) / 10.0; }      // its number says its volts
            else if (v.rfind("TPS7A47", 0) == 0) {           // 1.4 V and what its grounded pins add
                q.kind = "ldo"; q.in = P(r, "IN"); q.out = P(r, "OUT"); q.en = P(r, "EN"); q.v = 1.4;
                for (auto &w : std::map<std::string, double>{{"0P1V", 0.1}, {"0P2V", 0.2}, {"0P4V", 0.4}, {"0P8V", 0.8}, {"1P6V", 1.6}, {"3P2V", 3.2}, {"6P4V1", 6.4}, {"6P4V2", 6.4}}) if (P(r, w.first) == net("GND")) q.v += w.second;
            }
            else if (v.rfind("LM27761", 0) == 0) { q.kind = "neg"; q.in = P(r, "VIN"); q.out = P(r, "VOUT"); q.en = P(r, "EN"); if (q.out >= 0) q.v = -divider(1.22, q.out, P(r, "VFB")); }
            else continue;
            if (q.out < 0) { note("no output found for " + r); continue; }
            regs.push_back(q);
        }
    }
    // Over an absolute maximum a part is taken as destroyed. The real one might live; the board is not to depend on it.
    bool feeds(int from, int to, int depth = 0) {            // joined by coils, beads or a few ohms
        if (from == to) return true;
        if (depth > 3) return false;
        for (int k : at[(size_t)from]) { const Res &q = res[(size_t)k]; if (q.r < 0.2 && feeds(q.a == from ? q.b : q.a, to, depth + 1)) return true; }
        return false;
    }
    void strain() {
        for (auto &l : limits) {
            if (dead.count(l.ref)) continue;
            double u = v_at(l.hi) - v_at(l.lo);
            if (u <= l.v) continue;
            char b[160]; snprintf(b, sizeof b, "%s destroyed: %.1f V at its pin %s, which bears %.1f V", l.ref.c_str(), u, l.pin.c_str(), l.v);
            note(b); dead.insert(l.ref);
            bool own = false;
            for (auto &q : regs) own |= q.ref == l.ref;
            if (!own) for (auto &q : regs) if (q.kind != "fuse" && feeds(q.out, l.hi)) dead.insert(q.ref);
        }
    }
    static double go(double v, double to, double dt, double tau) { return to + (v - to) * std::exp(-dt / tau); }
    void slow_step(double dt) {                              // dt in board time
        t += dt;
        for (auto &c : cmps) if (c.th >= 0) { double x = volts(c.th); c.f = std::isnan(c.f) ? x : go(c.f, x, dt, c.arm < 0 ? 0.6e-3 : 1e-3); }      // the arms' 1 kohm and 1 uF; a jack's 10 and 15 kohm and 100 nF
        a12 = go(a12, f12, dt, 1e-3); aaux = go(aaux, faux, dt, 0.5e-3); a3 = go(a3, f3, dt, 1e-3); aadj = go(aadj, fadj, dt, 1e-3); ajack = go(ajack, jack, dt, 0.3e-3);
        auto put = [&](const char *n, double v) { rail[(size_t)net(n)] = v; };
        put("12P0V", a12); put("3P3VAUX", aaux); put("3P3V", a3); put("VADJ", aadj); put("12V_JACK", ajack); put("JACK_IN", std::max(0.0, ajack - 0.35));
        std::map<int, double> sum;
        for (auto &r : regs) {
            double vi = v_at(r.in), en = v_at(r.en), to = 0, tau = 2e-3;
            if (r.kind == "fuse") {
                // on over 1.2 V at EN, off over 1.2 V at OVLO; OUT follows IN. OVLO on ground: no lockout
                bool on = vi > 2.8 && en > 1.2 && v_at(P(r.ref, "OVLO")) < 1.2;
                to = on ? vi - 0.04 : 0; tau = 8e-3;
                // AUXOFF: an open drain, let go once the output has risen, pulled again when the input leaves its range (section 7.3.10)
                if (vi > 1.5 && pin[r.ref].count("AUXOFF")) out(P(r.ref, "AUXOFF"), on && r.v0 > 0.9 * vi ? Z : LOW, 0);
            } else if (r.kind == "buck") to = vi > 3.8 && en > 1.21 ? std::min(r.v, 0.97 * vi) : 0;       // at its longest pulse it follows the input
            else if (r.kind == "neg") to = vi > 2.7 && en > 1.2 ? std::max(r.v, -vi) : 0;
            else { to = vi > 1.6 && en > 1.0 ? std::min(r.v, vi - 0.12) : 0; if (r.pg >= 0) tau = r.v0 < 0.87 * r.v ? 3e-3 : 0.16; }
            if (dead.count(r.ref)) to = 0;
            r.v0 = go(r.v0, to, dt, to == 0 ? 1e-3 : tau);
            auto s = sum.find(r.out);
            if (s == sum.end() || std::fabs(r.v0) > std::fabs(s->second)) sum[r.out] = r.v0;
        }
        for (auto &s : sum) rail[(size_t)s.first] = s.second;
        strain();
        // power good: open drain, low until the divider gives 0.2 V. An unpowered part does not pull
        std::map<int, bool> bad;
        for (auto &r : regs) if (r.pg >= 0) { if (!bad.count(r.pg)) bad[r.pg] = false; if (v_at(r.in) > 1.5 && v_at(r.fb) < 0.2) bad[r.pg] = true; }
        for (auto &b : bad) out(b.first, b.second ? LOW : Z, 0);
        if (v_at(n_pg) < 2) t_pg = t;
        analog_slow(dt);
    }

    // ---- the plain logic between the connector and the chips: settles in a few passes
    struct Gate { std::function<void()> f; };
    std::vector<std::function<void()>> gates;
    double V(int n) { double v = rail[(size_t)n]; return std::isnan(v) ? 0 : v; }
    void wire() {
        regulators();
        for (auto &p : value) {
            const std::string r = p.first, v = p.second;
            if (v.rfind("SN74AXC8T245", 0) == 0) {
                int a = P(r, "VCCA"), b = P(r, "23"), oe = P(r, "OE");
                for (int k = 1; k <= 8; k++) {
                    int d = P(r, k < 5 ? "DIR1" : "DIR2"), A = P(r, "A" + std::to_string(k)), B = P(r, "B" + std::to_string(k));
                    // channels 1 to 4 follow DIR1, 5 to 8 DIR2 when DIR2 differs... the sheet's table: DIR1 high and DIR2 low is all eight from A to B
                    (void)d;
                    int d1 = P(r, "DIR1"), d2 = P(r, "DIR2");
                    gates.push_back([=, this] {
                        double va = V(a), vb = V(b);
                        bool on = va > 0.65 && vb > 0.65 && level(oe) < 0.35 * va;
                        if (!on) { out(B, Z, 0); return; }
                        if (!(in(d1, va) && !in(d2, va))) { note(r + " is not set from A to B"); return; }
                        out(B, std::isnan(level(A)) ? LOW : in(A, va) ? HIGH : LOW, vb);     // its own weak pull-down on an open pin
                    });
                }
            } else if (v.rfind("SN74AXC1T45", 0) == 0) {
                int a = P(r, "VCCA"), b = P(r, "VCCB"), d = P(r, "DIR"), A = P(r, "A"), B = P(r, "B");
                gates.push_back([=, this] {
                    double va = V(a), vb = V(b); bool on = va > 0.65 && vb > 0.65, ab = on && level(d) > 0.65 * va; if (on && std::isnan(level(d))) note(r + ": its direction pin floats");
                    if (!on) { out(ab ? B : A, Z, 0); return; }
                    int from = ab ? A : B, to = ab ? B : A; double vf = ab ? va : vb, vt = ab ? vb : va, x = level(from);
                    out(to, std::isnan(x) ? LOW : in(from, vf) ? HIGH : LOW, vt);
                });
            } else if (v.rfind("SN74LVC138", 0) == 0) {
                int vc = P(r, "VCC"), A = P(r, "A"), B = P(r, "B"), C = P(r, "C"), g = P(r, "G1"), ga = P(r, "G2A"), gb = P(r, "G2B"); std::vector<int> y;
                for (int k = 0; k < 8; k++) y.push_back(P(r, "Y" + std::to_string(k)));
                gates.push_back([=, this] {
                    double u = V(vc);
                    if (u < 1.6) { for (int k : y) out(k, Z, 0); return; }
                    bool on = in(g, u) && !in(ga, u) && !in(gb, u); int s = in(A, u) | in(B, u) << 1 | in(C, u) << 2;
                    for (int k = 0; k < 8; k++) out(y[(size_t)k], on && k == s ? LOW : HIGH, u);
                });
            } else if (v.rfind("SN74LVC2G04", 0) == 0) {
                for (const char *c : {"1", "2"}) { int vc = P(r, "VCC"), A = P(r, std::string(c) + "A"), Y = P(r, std::string(c) + "Y"); gates.push_back([=, this] { double u = V(vc); out(Y, u < 1.6 ? Z : in(A, u) ? LOW : HIGH, u); }); }
            } else if (v.rfind("SN74LVC1G06", 0) == 0) {
                int vc = P(r, "VCC"), A = P(r, "A"), Y = P(r, "Y"); gates.push_back([=, this] { double u = V(vc); out(Y, u < 1.6 ? Z : in(A, u) ? LOW : Z, u); });
            } else if (v.rfind("SN74LVC1G08", 0) == 0) {
                int vc = P(r, "VCC"), A = P(r, "A"), B = P(r, "B"), Y = P(r, "Y"); gates.push_back([=, this] { double u = V(vc); bool a = u >= 1.6 && in(A, u), b_ = u >= 1.6 && in(B, u); out(Y, u < 1.6 ? Z : a && b_ ? HIGH : LOW, u); });
            } else if (v.rfind("SN74LV1T08", 0) == 0) {              // takes 1.8 V levels: over 1.37 V high, under 0.65 V low (its sheet, at 3.0 to 3.6 V)
                int vc = P(r, "VCC"), A = P(r, "A"), B = P(r, "B"), Y = P(r, "Y"); gates.push_back([=, this] {
                    double u = V(vc); if (u < 1.6) { out(Y, Z, u); return; }
                    bool h[2]; int i = 0; for (int n : {A, B}) { double x = v_at(n); if (V(n_33d) > 3 && v_at(n_pg) > 2 && (std::isnan(level(n)) || (x > 0.65 && x < 1.37))) note("undefined level at " + name[(size_t)n]); h[i++] = x > 1.0; }
                    out(Y, h[0] && h[1] ? HIGH : LOW, u); });
            } else if (v.rfind("SN74LVC1G34", 0) == 0 && r.rfind("U15", 0) == 0) {       // the guards of the station's enables and the two flip-flops' data; the other 1G34 carry clocks (clk())
                int vc = P(r, "VCC"), A = P(r, "A"), Y = P(r, "Y"); gates.push_back([=, this] { double u = V(vc); out(Y, u < 1.6 ? Z : in(A, u) ? HIGH : LOW, u); });
            } else if (v.rfind("MC100EP52", 0) == 0 && P(r, "D+") != P(r, "Q-")) {         // a flip-flop with data. Its clock is 4 ns, shorter than anything here: the output is the data while there is a clock
                ecl[r] = false;
                int vc = P(r, "VCC"), D = P(r, "D+"), Dn = P(r, "D-"), Q = P(r, "Q+"), Qn = P(r, "Q-"); auto q = std::make_shared<bool>(false);
                gates.push_back([=, this] {
                    double u = V(vc); if (u < 3) { out(Q, Z, 0); out(Qn, Z, 0); return; }
                    double d = v_at(D) - v_at(Dn);
                    if (ecl[r]) { if (std::fabs(d) < 0.15) note(r + ": its data are only " + std::to_string((int)(1000 * d)) + " mV apart"); if (std::max(v_at(D), v_at(Dn)) < 1.95) note(r + ": its data lie too low"); *q = d > 0; }
                    out(Q, *q ? HIGH : LOW, 2.4); lo_of[(size_t)Q] = 1.6; out(Qn, *q ? LOW : HIGH, 2.4); lo_of[(size_t)Qn] = 1.6;
                });
            } else if (v.rfind("LMK00105", 0) == 0 && r != "U1535") {
                int vc = P(r, "Vdd"), oe = P(r, "OE"), i = P(r, "CLKin"), j = P(r, "CLKin*"); std::vector<int> y; for (int k = 0; k < 5; k++) y.push_back(P(r, "CLKout" + std::to_string(k)));
                gates.push_back([=, this] { double u = V(vc); bool on = u > 3 && v_at(oe) > 1.6; if (u > 3 && v_at(oe) > 0.4 && v_at(oe) < 1.6) note(r + ": its enable is at no level"); bool h = on && level(i) - level(j) > 0.1; for (int k : y) out(k, on ? h ? HIGH : LOW : Z, u); });
            } else if (v.rfind("TMP1075", 0) == 0) {
                Tmp e; e.vcc = P(r, "V+"); e.scl = P(r, "SCL"); e.sda = P(r, "SDA"); for (int k = 0; k < 3; k++) e.a[k] = P(r, "A" + std::to_string(k)); tmps.push_back(e);
            } else if (v.rfind("ADS1115", 0) == 0) {
                Tmp e; e.adc = true; e.vcc = P(r, "VDD"); e.scl = P(r, "SCL"); e.sda = P(r, "SDA"); e.a[0] = P(r, "ADDR"); for (int k = 0; k < 4; k++) e.ain[k] = P(r, "AIN" + std::to_string(k)); tmps.push_back(e);
            } else if (v.rfind("PE43711", 0) == 0) {
                Att a; a.ref = r; a.vdd = P(r, "VDD"); a.le = P(r, "LE"); a.clk = P(r, "CLK"); a.si = P(r, "SI"); a.ps = P(r, "P/S"); atts.push_back(a);
            } else if (v.rfind("MAX2871", 0) == 0) {
                Syn s; s.ref = r; s.vdd = P(r, "VCC_DIG"); s.le = P(r, "LE"); s.clk = P(r, "CLK"); s.d = P(r, "DATA"); s.ce = P(r, "CE"); s.rfen = P(r, "RFOUT_EN"); s.ld = P(r, "LD"); syns.push_back(s);
            } else if (v.rfind("DAC8551", 0) == 0) {
                vcd.vdd = P(r, "VDD"); vcd.cs = P(r, "SYNC"); vcd.clk = P(r, "SCLK"); vcd.d = P(r, "DIN"); vcd.out = P(r, "VOUT"); vcd.ref = name[(size_t)P(r, "VREF")]; vcd.there = true;
            } else if (v.rfind("DAC60508", 0) == 0) {
                Dac d; d.ref = r; d.vdd = P(r, "VDD"); d.vio = P(r, "VIO"); d.cs = P(r, "CS"); d.clk = P(r, "SCLK"); d.di = P(r, "SDI"); d.dout = P(r, "SDO/ALARM");
                for (int k = 0; k < 8; k++) d.o[k] = P(r, "OUT" + std::to_string(k));
                dacs.push_back(d);
            } else if (v.rfind("ADS7953", 0) == 0) {
                tel.there = true; tel.va = P(r, "+VA"); tel.vd = P(r, "+VBD"); tel.cs = P(r, "CS"); tel.clk = P(r, "SCLK"); tel.di = P(r, "SDI"); tel.dout = P(r, "SDO"); tel.g0 = P(r, "GPIO0"); tel.refp = name[(size_t)P(r, "REFP")];
                for (int k = 0; k < 16; k++) tel.ch[k] = name[(size_t)P(r, "Ch" + std::to_string(k))];
            } else if (v.rfind("AD9251", 0) == 0) {
                adc.there = true; adc.va = P(r, "AVDD"); if (!pin[r].count("AVDD")) adc.va = P(r, "49"); adc.vd = P(r, "DRVDD"); adc.cs = P(r, "CSB"); adc.dco = P(r, "DCOA"); adc.clk = P(r, "SCLK/DFS"); adc.d = P(r, "SDIO/DCS");
            } else if (v.rfind("TCA6408", 0) == 0 || v.rfind("TCA9555", 0) == 0) {
                Exp e; e.ref = r; e.wide = v.rfind("TCA9555", 0) == 0; e.vcc = P(r, e.wide ? "VCC" : "VCCP"); e.scl = P(r, "SCL"); e.sda = P(r, "SDA"); e.rst = e.wide ? -1 : P(r, "RESET");
                if (e.wide) { for (int k = 0; k < 16; k++) { char b[8]; snprintf(b, sizeof b, "P%d%d", k / 8, k % 8); e.p[k] = P(r, b); add(e.p[k], e.vcc, 100e3); } e.a[0] = P(r, "A0"); e.a[1] = P(r, "A1"); e.a[2] = P(r, "A2"); }
                else { for (int k = 0; k < 8; k++) e.p[k] = P(r, "P" + std::to_string(k)); e.a[0] = P(r, "ADDR"); }
                exps.push_back(e);
            } else if (v.rfind("M24C02", 0) == 0) { ee.there = true; ee.vcc = P(r, "VCC"); ee.scl = P(r, "SCL"); ee.sda = P(r, "SDA"); ee.wc = P(r, "WC"); ee.e[0] = P(r, "E0"); ee.e[1] = P(r, "E1"); ee.e[2] = P(r, "E2"); }
            else if (v.rfind("TCA4307", 0) == 0) { buf.there = true; buf.vcc = P(r, "VCC"); buf.en = P(r, "EN"); buf.scl[0] = P(r, "SCLIN"); buf.scl[1] = P(r, "SCLOUT"); buf.sda[0] = P(r, "SDAIN"); buf.sda[1] = P(r, "SDAOUT"); }
            else if (v.rfind("TLV3801", 0) == 0) { Cmp c; c.ref = r; c.vcc = P(r, "VCC"); if (!pin[r].count("VCC")) c.vcc = P(r, "6"); c.p = P(r, "IN+"); c.n = P(r, "IN-"); c.op = P(r, "OUT+"); c.on = P(r, "OUT-");
                for (int m : {c.p, c.n}) { const std::string &w = name[(size_t)m]; if (w.rfind("TH_", 0) == 0 || (w.size() > 4 && w.substr(w.size() - 4) == "_REF")) c.th = m; if (w.rfind("I_OUT", 0) == 0) c.arm = 0; if (w.rfind("Q_OUT", 0) == 0) c.arm = 1; }
                if (c.arm < 0 && c.th >= 0) for (int k : at[(size_t)c.th]) { int o = res[(size_t)k].a == c.th ? res[(size_t)k].b : res[(size_t)k].a; if (o != c.op && o != c.on) continue;      // the hysteresis resistor, against what stands between the pin and the threshold's own driver
                    double in = 0; int n = c.th, from = k; for (int hop = 0; hop < 3; hop++) { int nx = -1; for (int j : at[(size_t)n]) if (j != from && j != k) { nx = res[(size_t)j].a == n ? res[(size_t)j].b : res[(size_t)j].a; in += res[(size_t)j].r; from = j; break; } if (nx < 0) break; n = nx; }
                    c.fo = o; c.fb = in / (in + res[(size_t)k].r); }
                if (c.arm >= 0) c.off = std::max(-0.012, std::min(0.012, 0.004 * bell(dice)));
                cmps.push_back(c); }
            else if (v.rfind("LMG1025", 0) == 0) { Pulse q; q.ref = r; q.vdd = P(r, "VDD"); q.ip = P(r, "IN+"); q.im = P(r, "IN-"); q.o = P(r, "OUTH"); add(q.ip, net("GND"), 150e3); add(q.im, q.vdd, 150e3); pulses.push_back(q); }
        }
        memset(ee.m, 255, sizeof ee.m);
        for (int k = 1; k < 3; k++) if (pin.count("TH1233") && P("TH1233", std::to_string(k)) != net("GND")) n_hot = P("TH1233", std::to_string(k));
        n_inh = net("TX_INH"); n_lsel = P("U630", "IN"); n_clksel = P("U640", "IN_SEL"); n_dsop = P("U740", "DSOP"); n_v1 = P("U780", "V1"); n_v2 = P("U780", "V2");
        n_pa = net("8V0_PA"); n_scl = P("J101", "C30"); n_sda = P("J101", "C31"); n_hold = P("U638", "IN");
        { const char *d[4] = {"IHI", "ILO", "QHI", "QLO"}, *a[4] = {"VIN+A", "VIN-A", "VIN+B", "VIN-B"}; for (int k = 0; k < 4; k++) { n_dem[k] = P("U850", d[k]); n_ain[k] = P("U910", a[k]); rail[(size_t)n_dem[k]] = 0; } }
        { const char *q[4] = {"IBBP", "IBBN", "QBBP", "QBBN"}; for (int k = 0; k < 4; k++) n_bb[k] = P("U740", q[k]); }
        for (auto &p : value) if (p.second.rfind("PMA3-83", 0) == 0) amps[p.first] = P(p.first, pin[p.first].count("RF-OUT_&_VDD") ? "RF-OUT_&_VDD" : "RF-OUT_&_DC-IN");
        for (auto &p : value) if (p.second.rfind("THS4541", 0) == 0) { int o = P(p.first, "OUT+"), vs = P(p.first, "Vs+"), pd = P(p.first, "PD"); diffs.push_back({o, vs, pd}); }
        for (int k = 0; k < 2; k++) { n_rfa[k][0] = P(k ? "U520" : "U500", "RFOUTA_P"); n_rfa[k][1] = P(k ? "U520" : "U500", "RFOUTA_N"); }
        n_im = across(P("U635", "-IN_A"), 49.9e3); n_ip = across(P("U635", "+IN_A"), 49.9e3); n_vcana = P("U635", "OUT_A"); n_com = P("U630", "COM"); n_no = P("U630", "NO"); st_loss = 20 * std::log10(1100 / (100 + between(net("INJ_LINE"), net("RX_IN"))));
        if (value.count("R836")) {                            // the branch with the pad before the demodulator: a pi of R837, R836, R838 between 50 ohm
            double sh = between(net("RX_DEM"), net("GND")), a = 1 / (1 / 50.0 + 1 / sh), in = between(net("RX_G_PAD"), net("RX_DEM")) + a, b = 1 / (1 / in + 1 / sh);
            pad_loss = -20 * std::log10(2 * b / (b + 50) * a / in);
        }

        { bool fb = false; for (int m : caps[net("INT_Z")]) fb = fb || m == P("U635", "-IN_A"); loop_wrong = !fb; }      // its capacitor back to the other input: the output runs to a rail and stays
        r_int = between(n_im, P("U635", "-IN_A")); r_zero = between(net("INT_Z"), n_vcana); n_nc = P("U630", "NC"); n_vrefvc = net("VMID");
        jack_nets();
        n_33d = net("3V3_D"); n_pg = net("RAILS_PG"); n_5rx = net("5V0_RX"); n_vcsw = P("U630", "COM");
        for (auto &e : exps) e.reset();
        for (auto &s : syns) (s.ref == "U520" ? tx : rx) = &s;
        for (auto &a : atts) (a.ref == "U750" ? atx : arx) = &a;
        for (auto &d : dacs) for (int k = 0; k < 8; k++) rail[(size_t)d.o[k]] = 0;
        if (vcd.there) rail[(size_t)vcd.out] = 0;
    }
    int n_inh = 0, n_lsel = 0, n_clksel = 0, n_dsop = 0, n_v1 = 0, n_v2 = 0, n_pa = 0, n_scl = 0, n_sda = 0, n_hold = 0;

    // ---- the parts on the serial bus. Each looks at its own pins when something moved
    struct Att { std::string ref; int vdd, le, clk, si, ps; int c0 = 0, l0 = 0; uint8_t sr = 0; double db = 31.75; bool up = false; int written = 0; };
    std::vector<Att> atts; Att *atx = nullptr, *arx = nullptr;
    void att(Att &a) {
        double u = V(a.vdd);
        if (u < 2.3) { a.up = false; a.db = 31.75; a.sr = 0; return; }
        a.up = true;
        int c = in(a.clk, u), l = in(a.le, u);
        if (!in(a.ps, u)) { note(a.ref + " is in its parallel mode"); return; }
        if (c && !a.c0) { a.sr = (uint8_t)(a.sr >> 1 | in(a.si, u) << 7); if (l) note(a.ref + " was clocked while its latch was open"); }     // the first bit ends up as D0
        if (l && !a.l0) a.written++;
        if (l) { a.db = (a.sr & 127) * 0.25; if (a.sr & 128) note(a.ref + ": bit D7 is to be 0"); }
        a.c0 = c; a.l0 = l;
    }
    struct Syn { std::string ref; int vdd, le, clk, d, ce, rfen, ld; int c0 = 0, l0 = 1; uint32_t sr = 0, r[8] = {0}; int n = 0, rounds = 0; bool got[8] = {0}; double first = -1, tuned = -1; bool lock = false; double f = 0; int bits_bad = 0; };
    std::vector<Syn> syns; Syn *tx = nullptr, *rx = nullptr;
    double fref_tx = 0, fref_rx = 0;
    void syn(Syn &s) {
        double u = V(s.vdd);
        if (u < 3.0) { s = Syn{s.ref, s.vdd, s.le, s.clk, s.d, s.ce, s.rfen, s.ld}; out(s.ld, Z, 0); return; }
        int c = in(s.clk, u), l = in(s.le, u);
        if (s.l0 && !l) s.n = 0;
        if (!l && c && !s.c0) { s.sr = s.sr << 1 | (uint32_t)in(s.d, u); s.n++; }
        if (l && !s.l0) {                                     // the select's rise takes what the register holds
            int a = s.sr & 7;
            if (s.n != 32) note(s.ref + " latched after " + std::to_string(s.n) + " clocks, not 32");
            else if (a > 5) note(s.ref + ": no register " + std::to_string(a));
            else {
                if (s.first < 0) s.first = t;
                s.r[a] = s.sr; s.got[a] = true;
                // the second round, 20 ms after the first, starts the choice of the VCO, with register 0 as the last (data sheet, "4-Wire Serial Interface")
                if (a == 0) { bool all = true; for (int k = 0; k < 6; k++) all &= s.got[k]; if (all && t - s.first > 0.018) s.tuned = t; }
            }
        }
        s.c0 = c; s.l0 = l;
    }
    double freq(const Syn &s, double fref) {                  // Hz at output A, or 0
        if (s.tuned < 0 || fref <= 0) return 0;
        uint32_t R0 = s.r[0], R1 = s.r[1], R2 = s.r[2], R4 = s.r[4];
        double N = (R0 >> 15) & 0xFFFF, F = (R0 >> 3) & 0xFFF, M = (R1 >> 3) & 0xFFF, R = (R2 >> 14) & 0x3FF; bool intn = R0 >> 31, dbr = (R2 >> 25) & 1, rdiv = (R2 >> 24) & 1, fund = (R4 >> 23) & 1; int div = 1 << std::min(7u, (R4 >> 20) & 7);
        if (R == 0 || M == 0 || ((R2 >> 5) & 1) || ((R2 >> 3) & 1) || ((R2 >> 4) & 1)) return 0;
        double pfd = fref * (dbr ? 2 : 1) / R / (rdiv ? 2 : 1), n = N + (intn ? 0 : F / M), vco = pfd * n * (fund ? 1 : div);
        double fmax = intn ? 140e6 : 125e6;
        if (pfd > fmax) { note(s.ref + ": phase detector over its range"); return 0; }
        if (vco < 3.0e9 || vco > 6.0e9 || N < (intn ? 16 : 19)) { if (R4 >> 5 & 1) note(s.ref + ": VCO outside 3 to 6 GHz"); return 0; }
        double bs = pfd / (((R4 >> 12) & 255) | ((R4 >> 24) & 3) << 8);
        if (bs > 50e3 * 1.02) { note(s.ref + ": band select clock over 50 kHz"); return 0; }
        return vco / div;
    }
    struct { bool there = false; int vdd, cs, clk, d, out; std::string ref; int c0 = 0, s0 = 1, n = 0; uint32_t sr = 0; int code = 0, writes = 0, cut = 0; double last = -1; } vcd;
    void vcxo_dac() {
        double u = V(vcd.vdd);
        if (u < 2.7) { vcd.code = 0; rail[(size_t)vcd.out] = 0; return; }
        int s = in(vcd.cs, u), c = in(vcd.clk, u);
        if (vcd.s0 && !s) { vcd.n = 0; vcd.sr = 0; }
        if (!s && !c && vcd.c0) {
            vcd.sr = vcd.sr << 1 | (uint32_t)in(vcd.d, u);
            if (++vcd.n == 24) { vcd.writes++; if ((vcd.sr >> 16) & 3) note("U620 was put into power-down"); else vcd.code = vcd.sr & 0xFFFF; }
        }
        if (!vcd.s0 && s && vcd.n > 0 && vcd.n != 24) { note("U620: a frame of " + std::to_string(vcd.n) + " clocks, not 24"); vcd.cut++; }
        vcd.s0 = s; vcd.c0 = c;
        rail[(size_t)vcd.out] = vcd.code / 65536.0 * volts(vcd.ref);
    }
    struct Dac { std::string ref; int vdd, vio, cs, clk, di, dout, o[8]; int c0 = 0, s0 = 1, n = 0; uint32_t sr = 0; uint16_t reg[16] = {0}; bool readq = false; uint32_t answer = 0; bool alarm = false, up = false; };
    std::vector<Dac> dacs;
    void dac_reset(Dac &d) { memset(d.reg, 0, sizeof d.reg); d.reg[1] = 0x2814 | 2; d.reg[2] = 0xFF00; d.readq = false; d.alarm = false; }      // 12 bits, 8 channels, the Z version
    void dac(Dac &d) {
        double u = V(d.vio), a = V(d.vdd);
        if (u < 1.6 || a < 2.7) { d.up = false; let(d.dout, &d, Z, 0); for (int k : d.o) rail[(size_t)k] = 0; return; }
        if (!d.up) { dac_reset(d); d.up = true; d.s0 = 1; d.c0 = 0; }
        int s = in(d.cs, u), c = in(d.clk, u);
        if (d.s0 && !s) { d.n = 0; if (d.readq) d.sr = d.answer; d.readq = false; }
        if (!s && c && !d.c0) let(d.dout, &d, d.sr >> 23 & 1 ? HIGH : LOW, u);
        if (!s && !c && d.c0) { d.sr = (d.sr << 1 | (uint32_t)in(d.di, u)) & 0xFFFFFF; d.n++; }
        if (s) let(d.dout, &d, Z, 0);
        if (!d.s0 && s && d.n >= 24) {
            int A = d.sr >> 16 & 15; uint16_t v = d.sr & 0xFFFF;
            if (d.sr >> 23) { d.readq = true; uint16_t q = A == 7 ? (uint16_t)d.alarm : d.reg[A]; d.answer = (d.sr & 0xFF0000) | q; }
            else if (A == 5) { if ((v & 15) == 10) dac_reset(d); }
            else if (A == 6) { for (int k = 0; k < 8; k++) if (d.reg[2] >> (8 + k) & 1) d.reg[8 + k] = v & 0xFFF0; }
            else if (A != 0 && A != 1 && A != 7) d.reg[A] = v;
        }
        d.s0 = s; d.c0 = c;
        // the internal 2.5 V reference wants 5 V of supply for a gain of two without its divider, or it gives up and the outputs go to 0 V
        bool div = d.reg[4] >> 8 & 1, two = d.reg[4] & 255; d.alarm = !(d.reg[3] >> 8 & 1) && !div && two && a < 4.98;
        for (int k = 0; k < 8; k++) {
            double vr = 2.5 / (div ? 2 : 1), g = d.reg[4] >> k & 1 ? 2 : 1, v = (d.reg[8 + k] >> 4) / 4096.0 * vr * g;
            rail[(size_t)d.o[k]] = d.alarm || (d.reg[3] >> k & 1) ? 0 : std::min(v, a);
        }
    }
    struct { bool there = false; int va, vd, cs, clk, di, dout, g0; std::string refp, ch[16]; int c0 = 0, s0 = 1, n = 0, mux = 0, want = 0, frames = 0, conv = 0, next_g = 0, dir = 0, gpo = 0; bool two = false, two_next = false, off = false; uint16_t sr = 0, word = 0; } tel;
    void telemetry() {
        double u = V(tel.vd);
        if (u < 1.7 || V(tel.va) < 2.7) { tel.frames = 0; tel.mux = tel.want = 0; tel.dir = tel.gpo = tel.next_g = 0; let(tel.dout, &tel, Z, 0); out(tel.g0, Z, 0); return; }
        int s = in(tel.cs, u), c = in(tel.clk, u);
        if (tel.s0 && !s) {                                   // the fall: converts the channel the multiplexer stood at, takes the next one, sets the outputs
            tel.n = 0; double r = volts(tel.refp), x = volts(tel.ch[tel.mux]) / std::max(r, 1e-3) / (tel.two ? 2 : 1);
            if (n_hot >= 0 && n_hot == net(tel.ch[tel.mux]) && x > 0.01 && x < 0.99) { double w = (1 / x - 1) * std::exp(-3380 * (1 / (273.15 + temp_pa) - 1 / 298.15)); x = 1 / (1 + w); }      // the PA's thermistor TH1233, 10 k at 25 C
            if (r < 2.0) x = 0;
            tel.word = (uint16_t)(tel.mux << 12 | (int)std::min(4095.0, std::max(0.0, x * 4096)));
            if (tel.frames == 0) tel.word = 0xFFFF;           // "SDO invalid in first frame"
            tel.mux = tel.want; tel.two = tel.two_next; tel.gpo = tel.next_g; tel.frames++;
            let(tel.dout, &tel, tel.word >> 15 ? HIGH : LOW, u);
        }
        if (!s && c && !tel.c0 && tel.n < 16) {
            tel.sr = (uint16_t)(tel.sr << 1 | in(tel.di, u));
        }
        if (!s && !c && tel.c0) {
            if (++tel.n == 16) {
                let(tel.dout, &tel, Z, 0); int m = tel.sr >> 12;
                if (m == 1) { if (tel.sr >> 11 & 1) { tel.want = tel.sr >> 7 & 15; tel.two_next = tel.sr >> 6 & 1; if (tel.sr >> 5 & 1) note("U1220 was put into power-down"); tel.next_g = tel.sr & 15; } }
                else if (m == 4) { if (tel.sr >> 9 & 1) note("U1220 was reset"); if (tel.sr >> 4 & 31) note("U1220: a GPIO was given a special function"); tel.dir = tel.sr & 15; if ((tel.dir & 14) != 14) note("U1220: GPIO1 to 3 are to be outputs (its data sheet, table 11)"); }
                else if (m) note("U1220: mode " + std::to_string(m) + " is not modelled");
            } else if (tel.n < 16) let(tel.dout, &tel, tel.word >> (15 - tel.n) & 1 ? HIGH : LOW, u);
        }
        if (s) { if (!tel.s0 && tel.n != 16) note("U1220: a frame of " + std::to_string(tel.n) + " clocks, not 16"); let(tel.dout, &tel, Z, 0); }
        out(tel.g0, tel.dir & 1 ? tel.gpo & 1 ? HIGH : LOW : Z, u);
        tel.s0 = s; tel.c0 = c;
    }
    struct { bool there = false; int va, vd, cs, clk, d; int c0 = 0, s0 = 1, n = 0; uint32_t sr = 0; uint8_t m[256] = {0}, sh[256] = {0}, tsh[2] = {0}, test[2] = {0}, osh[2] = {0}, off[2] = {0}; bool up = false, answering = false; int bit[8] = {0}, dco = 0; } adc;
    void adc_reset() { memset(adc.m, 0, 256); adc.m[1] = 0x23; adc.m[2] = 0x30; adc.m[5] = 3; adc.m[8] = 0x80; adc.m[0x15] = 0x22; memcpy(adc.sh, adc.m, 256); for (int k = 0; k < 2; k++) adc.tsh[k] = adc.test[k] = adc.osh[k] = adc.off[k] = 0; }
    void adc_spi() {
        double u = V(adc.vd);
        if (u < 1.6 || V(adc.va) < 1.6) { adc.up = false; return; }
        if (!adc.up) { adc_reset(); adc.up = true; adc.s0 = 1; }
        int s = in(adc.cs, u), c = in(adc.clk, u);
        if (adc.s0 && !s) { adc.n = 0; adc.sr = 0; adc.answering = false; }
        if (!s && c && !adc.c0) { if (!adc.answering) adc.sr = adc.sr << 1 | (uint32_t)in(adc.d, u); adc.n++; }
        if (!s && !c && adc.c0) {
            if (adc.n == 16 && adc.sr >> 15 & 1) { adc.answering = true; }
            if (adc.answering && adc.n >= 16 && adc.n < 24) { int a = adc.sr & 0x1FFF; if (host_drives_mosi) note("the FPGA and U910 both drive the data line"); out(adc.d, (a < 256 ? adc.m[a] : 0) >> (23 - adc.n) & 1 ? HIGH : LOW, u); }
            if (!adc.answering && adc.n == 24) {
                int a = adc.sr >> 8 & 0x1FFF, v = adc.sr & 255;
                if (a == 0) { if (v & 0x24) adc_reset(); } else if (a == 0xFF) { if (v & 1) { memcpy(adc.m + 8, adc.sh + 8, 0x15); memcpy(adc.test, adc.tsh, 2); memcpy(adc.off, adc.osh, 2); } }
                else if (a >= 8 && a <= 0x1C) { adc.sh[a] = (uint8_t)v; for (int k = 0; k < 2; k++) if (adc.m[5] >> k & 1) { if (a == 0x0D) adc.tsh[k] = v & 15; if (a == 0x10) adc.osh[k] = (uint8_t)v; } } else if (a < 256 && a != 1 && a != 2) adc.m[a] = (uint8_t)v;
            }
        }
        if (s) { if (adc.answering) { drv[(size_t)adc.d] = Z; adc.answering = false; } if (!adc.s0 && adc.n % 8) note("U910: a frame of " + std::to_string(adc.n) + " clocks"); }
        adc.s0 = s; adc.c0 = c;
    }
    bool host_drives_mosi = true;

    // ---- I2C
    struct Exp { std::string ref; bool wide; int vcc, scl, sda, rst, p[16], a[3]; uint8_t o[2] = {255, 255}, c[2] = {255, 255}, inv[2] = {0, 0}; int cmd = 0; bool up = false, free[16] = {false};
        void reset() { o[0] = o[1] = c[0] = c[1] = 255; inv[0] = inv[1] = 0; cmd = 0; } };
    std::vector<Exp> exps;
    struct { bool there = false; int vcc, scl, sda, wc, e[3]; uint8_t m[256]; int ptr = 0; double busy = -1; } ee;
    struct { bool there = false; int vcc, en, scl[2], sda[2]; bool joined = false; } buf;
    void expander(Exp &e) {
        double u = V(e.vcc); int n = e.wide ? 16 : 8;
        if (u < 1.65) { e.up = false; e.reset(); for (int k = 0; k < n; k++) out(e.p[k], Z, 0); return; }
        if (e.rst >= 0 && !in(e.rst, u)) e.reset();
        e.up = true;
        for (int k = 0; k < n; k++) {                         // a pin that is an input lets go once; after that the net is another chip's (a supply's "good")
            bool z = e.c[k / 8] >> (k % 8) & 1; if (z && e.free[k]) continue;
            e.free[k] = z; out(e.p[k], z ? Z : e.o[k / 8] >> (k % 8) & 1 ? HIGH : LOW, u);
        }
    }
    int exp_addr(Exp &e) { double u = V(e.vcc); return e.wide ? 0x20 | in(e.a[0], u) | in(e.a[1], u) << 1 | in(e.a[2], u) << 2 : 0x20 | in(e.a[0], u); }
    bool reach(int net_, bool clock) {                        // does this pin hang on the connector's line, directly or through the buffer?
        int host = clock ? n_scl : n_sda; const int *q = clock ? buf.scl : buf.sda;
        if (net_ == host) return true;
        return buf.joined && ((q[0] == host && q[1] == net_) || (q[1] == host && q[0] == net_));
    }
    // a TMP1075, or the ADS1115 beside the transmit monitor's mixer: single conversions, 860 a second at most
    struct Tmp { int vcc, scl, sda, a[3], ptr = 0, lo = 0; double c = 31; bool adc = false; int ain[4] = {0}; uint16_t cfg = 0x8583, res = 0; double due = -1; int in = 0; };
    int tmp_addr(Tmp &e) { return e.adc ? 0x48 | (e.a[0] == e.scl ? 3 : e.a[0] == e.sda ? 2 : v_at(e.a[0]) > 1.5) : 0x48 | (v_at(e.a[0]) > 1.5) | (v_at(e.a[1]) > 1.5) << 1 | (v_at(e.a[2]) > 1.5) << 2; }
    void convert(Tmp &e) {                                    // the inputs as the configuration picks them; a leg outside the supply is a fault
        static const double fs[8] = {6.144, 4.096, 2.048, 1.024, 0.512, 0.256, 0.256, 0.256}; static const int d[4][2] = {{0, 1}, {0, 3}, {1, 3}, {2, 3}};
        int m = e.cfg >> 12 & 7, p = m < 4 ? d[m][0] : m - 4; double vp = volts(e.ain[p]), vn = m < 4 ? volts(e.ain[d[m][1]]) : 0;
        if (std::max(vp, vn) > V(e.vcc) + 0.3) note("the monitor's converter has an input over its supply");
        e.res = (uint16_t)(int16_t)std::lround(std::max(-32768.0, std::min(32767.0, (vp - vn) / fs[e.cfg >> 9 & 7] * 32768)));
    }
    std::vector<Tmp> tmps; Tmp *dtmp = nullptr;
    int l_scl = 1, l_sda = 1, st = 0, nbit = 0, sh = 0, rw = 0, pull = 0, place = 0; Exp *dev = nullptr; bool dee = false;
    int i2c_starts = 0, i2c_naks = 0; long deaf_at = -1; int deaf_from = 0, deaf_n = 0;
    bool dev_write(int k, uint8_t v) {
        if (dee) { if (k == 0) { ee.ptr = v; return true; } if (level(ee.wc) > 0.7 * V(ee.vcc)) return false; ee.m[ee.ptr] = v; ee.ptr = (ee.ptr & ~15) | ((ee.ptr + 1) & 15); ee.busy = t + 5e-3; return true; }
        if (dtmp && dtmp->adc) {
            Tmp &e = *dtmp; if (k == 0) { e.ptr = v & 3; e.lo = 0; return true; }
            e.in = e.in << 8 | v; if (k == 2 && e.ptr == 1) { e.cfg = (uint16_t)e.in; static const int sps[8] = {8, 16, 32, 64, 128, 250, 475, 860}; if (e.cfg >> 15) e.due = t + 1.0 / sps[e.cfg >> 5 & 7]; }
            return true;
        }
        if (dtmp) { if (k == 0) { dtmp->ptr = v & 15; dtmp->lo = 0; } return true; }
        Exp &e = *dev;
        if (k == 0) { e.cmd = v & 7; if (!e.wide) e.cmd = v & 3; if (v > (e.wide ? 7 : 3)) note(e.ref + ": no register " + std::to_string(v)); return true; }
        int r = e.wide ? e.cmd >> 1 : e.cmd, b = e.wide ? e.cmd & 1 : 0;
        if (r == 1) e.o[b] = v; else if (r == 2) e.inv[b] = v; else if (r == 3) e.c[b] = v;
        if (e.wide) e.cmd ^= 1;
        return true;
    }
    uint8_t dev_read() {
        if (dee) { uint8_t v = ee.m[ee.ptr]; ee.ptr = (ee.ptr + 1) & 255; return v; }
        if (dtmp && dtmp->adc) { Tmp &e = *dtmp; if (e.due >= 0 && t >= e.due) { convert(e); e.due = -1; } int w = e.ptr == 0 ? e.res : e.ptr == 1 ? (e.cfg & 0x7FFF) | (e.due < 0) << 15 : 0; e.lo ^= 1; return (uint8_t)(e.lo ? w >> 8 : w); }
        if (dtmp) { int w = dtmp->ptr == 0 ? (int)std::lround(dtmp->c * 16) << 4 : dtmp->ptr == 15 ? 0x7500 : 0; dtmp->lo ^= 1; return (uint8_t)(dtmp->lo ? w >> 8 : w); }
        Exp &e = *dev; int r = e.wide ? e.cmd >> 1 : e.cmd, b = e.wide ? e.cmd & 1 : 0; uint8_t v = 0;
        if (r == 0) { for (int k = 0; k < 8; k++) { double x = level(e.p[8 * b + k]); v |= (uint8_t)((std::isnan(x) ? e.wide : x > 0.5 * V(e.vcc)) << k);   // the TCA9555 has 100 kohm to its supply on every pin, the TCA6408A nothing
                        } v ^= e.inv[b]; }
        else v = r == 1 ? e.o[b] : r == 2 ? e.inv[b] : e.c[b];
        if (e.wide) e.cmd ^= 1;
        return v;
    }
    int i2c(int scl, int sda) {                               // the lines as the host leaves them; returns whether the module pulls SDA
        if (stuck.count(n_scl)) scl = stuck[n_scl] > 1.5;
        if (stuck.count(n_sda)) sda = stuck[n_sda] > 1.5;
        buf.joined = buf.there && V(buf.vcc) > 2.2 && v_at(buf.en) > 1.2 && V(net("3V3_D")) > 2.5;
        if (buf.joined) for (int n : {buf.scl[0], buf.scl[1], buf.sda[0], buf.sda[1]}) if (n != n_scl && n != n_sda && std::isnan(level(n))) buf.joined = false;      // no pull-up on the far side
        if (buf.joined) for (int k = 0; k < 2; k++) { if (stuck.count(buf.scl[k]) && stuck[buf.scl[k]] < 1) scl = 0; if (stuck.count(buf.sda[k]) && stuck[buf.sda[k]] < 1) sda = 0; }
        if (scl && l_scl && l_sda && !sda) { st = 1; nbit = 0; sh = 0; pull = 0; dev = nullptr; dtmp = nullptr; dee = false; i2c_starts++; }
        else if (scl && l_scl && !l_sda && sda) { st = 0; pull = 0; }
        else if (st && scl && !l_scl) {
            if (nbit < 8 && (st == 1 || rw == 0)) sh = sh << 1 | sda;
            if (nbit == 8 && st == 2 && rw && sda) st = 3;
            nbit++;
        } else if (st && !scl && l_scl) {
            pull = 0;
            if (nbit == 8) {
                if (st == 1) {
                    int a = sh >> 1; rw = sh & 1; place = 0; int who = 0;
                    if (ee.there && V(ee.vcc) > 1.8 && reach(ee.scl, true) && reach(ee.sda, false) && t >= ee.busy && a == (0x50 | (v_at(ee.e[0]) > 1.5) | (v_at(ee.e[1]) > 1.5) << 1 | (v_at(ee.e[2]) > 1.5) << 2)) { dee = true; who++; }
                    for (auto &e : exps) if (e.up && reach(e.scl, true) && reach(e.sda, false) && a == exp_addr(e)) { dev = &e; dee = false; who++; }
                    for (auto &e : tmps) if (V(e.vcc) > 1.7 && reach(e.scl, true) && reach(e.sda, false) && a == tmp_addr(e)) { dtmp = &e; if (rw) e.lo = 0; who++; }
                    if (who > 1) note("two chips at one I2C address");
                    if (who && a == deaf_at && deaf_n > 0 && deaf_from-- <= 0) { deaf_n--; who = 0; dev = nullptr; dtmp = nullptr; dee = false; }
                    if (!who) { st = 0; i2c_naks++; } else pull = 1;
                } else if (st == 2 && !rw) { pull = dev_write(place++, (uint8_t)sh); moved = true; }
            } else if (nbit == 9) {
                nbit = 0; sh = 0;
                if (st == 1) st = 2;
                if (st == 2 && rw) { sh = dev_read(); pull = !(sh >> 7 & 1); }
            } else if (st == 2 && rw && nbit < 8) pull = !(sh >> (7 - nbit) & 1);
        }
        l_scl = scl; l_sda = sda && !pull;
        return pull;
    }
    // The station oscillator's own bus: the Si549 behind the shifter U1501. Its registers are kept and read back; 0 says 49, what the maker calls "device type"
    struct { int st = 0, n = 0, sh = 0, rw = 0, ptr = 0, place = 0, pull = 0, c = 1, d = 1; uint8_t m[256] = {49}; double hz = 0; } si; double si_at = 0x2A;      // the address is on no public page: any but the program's first guess
    void si_wakes() {                                         // as the stocked 549BACB001937ACG starts: 125 MHz, running; what was set is gone
        si = {}; si.m[0] = 49; si.m[17] = 1; si.m[69] = 1; si.hz = 125e6;
    }
    void si_set(int reg, int v) {                             // the sheet's table 5.6: the override off, the output off, the dividers, then the calibration (register 7, bit 3)
        si.m[reg] = (uint8_t)v; si.m[0] = 49;
        if (reg == 7 && v & 8) {
            double fb = 0; for (int k = 5; k >= 0; k--) fb = fb * 256 + si.m[26 + k];
            int hs = si.m[23] | (si.m[24] & 7) << 8, ls = si.m[24] >> 4 & 7; double vco = 152.6e6 * fb / 4294967296.0;
            si.hz = !si.m[69] && !(si.m[17] & 1) && hs && vco > 10.8e9 && vco < 12.6e9 ? vco / hs / (1 << ls) : 0; si.m[7] = 0;
        }
    }
    int station_bus(int c, int d, int n_c, int n_d) {         // the lines as the host leaves them, and their nets; returns whether the oscillator pulls SDA
        if (!has("Y1510") || !has("U1501")) return 0;
        auto to = [&](int host, const char *a, const char *b, const char *pin_) { return !stuck.count(host) && near_(host, P("U1501", a)) && near_(P("U1501", b), P("Y1510", pin_)) && !std::isnan(level(P("U1501", b))); };
        bool there = v_at(P("Y1510", "VDD")) > 3 && v_at(P("U1501", "VREF1")) > 1 && v_at(P("U1501", "EN")) > 1.5 && P("U1501", "GND") == net("GND") && to(n_c, "SCL1", "SCL2", "SCL") && to(n_d, "SDA1", "SDA2", "SDA");
        if (!there) { si.st = si.pull = 0; si.c = c; si.d = d; return 0; }
        if (c && si.c && si.d && !d) { si.st = 1; si.n = si.sh = si.pull = 0; }
        else if (c && si.c && !si.d && d) si.st = si.pull = 0;
        else if (si.st && c && !si.c) { if (si.n < 8 && !(si.st == 2 && si.rw)) si.sh = si.sh << 1 | d; if (si.n == 8 && si.st == 2 && si.rw && d) si.st = 0; si.n++; }
        else if (si.st && !c && si.c) {
            si.pull = 0;
            if (si.n == 8) {
                if (si.st == 1) { si.rw = si.sh & 1; si.place = 0; if (si.sh >> 1 == (int)si_at) si.pull = 1; else si.st = 0; }
                else if (!si.rw) { if (si.place++) { si_set(si.ptr & 255, si.sh); si.ptr++; } else si.ptr = si.sh; si.pull = 1; }
            } else if (si.n == 9) { si.n = si.sh = 0; si.st = 2; if (si.rw) { si.sh = si.m[si.ptr++ & 255]; si.pull = !(si.sh >> 7 & 1); } }
            else if (si.st == 2 && si.rw && si.n < 8) si.pull = !(si.sh >> (7 - si.n) & 1);
        }
        si.c = c; si.d = d && !si.pull;
        return si.pull;
    }
    bool moved = true;

    // ---- the jacks' and the radio's analog side
    struct Cmp { std::string ref; int vcc, p, n, op, on; bool s = false; int th = -1, arm = -1; double f = NAN, off = 0, fb = 0; int fo = -1; };      // th: the pin with the threshold, which its filter brings there late; arm: 0 I, 1 Q; off: its own error; fb: how far its output fo pulls the threshold to itself
    std::vector<Cmp> cmps;
    struct Pulse { std::string ref; int vdd, ip, im, o; };
    std::vector<Pulse> pulses;
    double temp_pa = 25; int n_hot = -1;
    double ref_in = 0; bool ref_loop = false; double ref_pad = 0;                 // Hz at REF IN; a cable from REF OUT to REF IN
    double level_dbm(double lin) { return lin > 1e-12 ? 20 * std::log10(lin) : -100; }
    // the transmitter: the pattern on the pairs gives I and Q in -1..1; a full axis is +17 dBm, both +20, at 0 dB of attenuation
    std::complex<double> tx_iq = 0; bool tx_on = false, st_path = false; double tx_dbm = -100, rx_dbm = -100, far_dbm = -200, far_hz = 0, sim_phase = 0.7, howl_dbm = -200;
    double t_pg = 0, v_int = 0, vco_slew = 0, vc_f = 1.65, ppm_vcxo = 3.0, ppm_tcxo = -1.5, f_tx = 0, f_lo = 0, f_vcxo = 25e6, amp = 0; double kv_ppm = 78.8;
    void analog_slow(double) {
        if (has("Y1510") && !(v_at(P("Y1510", "VDD")) > 2)) si_wakes();
        // telemetry's sources
        rail[(size_t)net("TXDET_V")] = V(net("3V3_A")) > 3 ? std::max(0.05, 0.022 * (15 - std::max(-55.0, tx_det))) : 0;
        rail[(size_t)net("RXDET_V")] = V(net("3V3_A")) > 3 ? std::max(0.05, 0.022 * (15 - std::max(-55.0, rx_det))) : 0;
        double load = V(net("12V_BUS")) > 8 ? 0.62 + (V(net("2V5")) > 2 ? 0.15 : 0) + (V(n_pa) > 7 ? 0.144 : 0) + (V(net("FAN_12V")) > 8 ? 0.08 : 0) + (V(net("3V3_ST")) > 3 ? 0.17 : 0) + (V(net("3V3_TONE")) > 3 ? 0.11 : 0) : 0; double from_jack = V(net("JACK_IN")) > 10 && regs_on("U350") ? regs_on("U200") ? 0.5 : 1 : 0;      // JACK_GOOD keeps U200 off while the jack is good; both on, they share
        rail[(size_t)net("ILM_20")] = (1 - from_jack) * load * 0.48; rail[(size_t)net("ILM_35")] = from_jack * load * 0.24; rail[(size_t)net("ILM_MTX")] = V(net("MTX_FEED")) > 5 ? feed_a[1] * 1.2 : 0; rail[(size_t)net("ILM_MRX")] = V(net("MRX_FEED")) > 5 ? feed_a[0] * 1.2 : 0;
        moved = true;
    }
    double tone_hz = 0, tr_cable = 0, tx_path = 0.4; int tr_tx = -1; bool tone_ant = false;
    bool near_(int a, int b, int from = -1, int depth = 0) {  // joined by series capacitors and resistors, no supply on the way
        if (a == b) return true;
        if (depth > 5 || (depth && !std::isnan(rail[(size_t)a]))) return false;
        for (int k : at[(size_t)a]) { const Res &q = res[(size_t)k]; int m = q.a == a ? q.b : q.a; if (m != from && near_(m, b, a, depth + 1)) return true; }
        for (int m : caps[a]) if (m != from && near_(m, b, a, depth + 1)) return true;
        return false;
    }
    // the transmit monitor: the comb's line at the carrier times what leaves the ANT jack. 8 mV at the full mark, 2 mV of offset (docs/REVC_PLAN.md section 0: a guess).
    // Each output rests at its supply less 32 mA in its own resistor
    void monitor() {
        if (!has("U1720")) return;
        double u = V(P("U1720", "VCC1")); bool on = u > 3 && V(P("U1720", "VCC2")) > 3 && v_at(P("U1720", "EN")) > 1.8 && P("U1720", "TP") == net("GND");
        bool lo = tx_on && tr_tx == 1 && tr_cable > 0 && tx_dbm > 16.5 && near_(P("U1720", "LO+"), net("TR_ANT_JACK")), rf = V(P("U1670", "VCC")) > 3 && clk(P("U1670", "IN+")) > 0 && near_(P("U1720", "IN+"), P("U1670", "Q1+"));
        double x = lo && rf ? 8e-3 * std::real(tx_iq / std::max(1e-9, std::abs(tx_iq)) * std::polar(1.0, tx_path)) : 0; x += on ? 2e-3 : 0;
        for (int k = 0; k < 2; k++) { int o = P("U1720", k ? "OUT-" : "OUT+"); double r = between(o, P("U1720", "VCC1")); rail[(size_t)o] = on && !std::isinf(r) ? std::max(0.0, u - 0.032 * r) + (k ? -x / 2 : x / 2) : u; }
    }
    double feed_a[2] = {0, 0}, tx_det = -100, rx_det = -100;
    bool regs_on(const char *r) { for (auto &q : regs) if (q.ref == r) return q.v0 > 5; return false; }

    // everything digital that can follow from a change of the connector's lines
    void settle() {
        for (int k = 0; k < 5; k++) for (auto &g : gates) g();
        for (auto &a : atts) att(a);
        for (auto &s : syns) syn(s);
        if (vcd.there) vcxo_dac();
        for (auto &d : dacs) dac(d);
        if (tel.there) telemetry();
        if (adc.there) adc_spi();
        for (auto &g : gates) g();                            // what the chips answered, on its way back
    }
    // A clock's way back from a pin to its oscillator: over series resistors (45 to 80 ohm are terminations, no way) and capacitors, gates, multiplexers, the station's buffer and divider. 0: none comes, or a part on the way has no supply
    double st_hz = 0, ppm_si = 0.4; bool rx_vcxo = true; std::map<std::string, bool> ecl;      // ecl: the flip-flops with data, and whether both legs of their clock run
    double clk(int n, int depth = 0) {
        if (depth > 14 || stuck.count(n)) return 0;
        if (clocked.empty()) for (auto &p : value) if (p.first[0] == 'U' || p.first[0] == 'Y') for (const char *q : {"OUT", "CLK+", "R", "Y", "OUT0_P", "OUT1_P", "OUT2_P", "CLK-", "OUT0_N", "OUT1_N", "OUT2_N", "Q-", "CLKout0", "CLKout1", "CLKout2", "CLKout3", "CLKout4", "Q+"}) if (pin[p.first].count(q)) clocked[net(pin[p.first][q])].push_back(p.first);
        auto here = clocked.find(n);
        if (here != clocked.end()) for (auto &r : here->second) {
            const std::string &v = value[r];
            auto is = [&](const char *q) { auto j = pin[r].find(q); return j != pin[r].end() && net(j->second) == n; };
            auto up = [&](const char *q) { return v_at(P(r, q)) > 2.3; }; auto hi = [&](const char *q) { return in(P(r, q), V(P(r, "VCC"))); };
            auto on = [&](const char *q) { return clk(P(r, q), depth + 1); };
            if (r == "Y600" && is("OUT")) return up("VCC") ? 25e6 * (1 + ppm_tcxo * 1e-6) : 0;
            if (r == "Y610" && is("OUT")) return up("VDD") ? f_vcxo : 0;
            if (r == "Y1510" && (is("CLK+") || is("CLK-"))) return up("VDD") && !(v_at(P(r, "NC")) > 1) && si.m[17] & 1 ? si.hz * (1 + ppm_si * 1e-6) : 0;          // the stocked kind: its enable is pad 1, active low, with 50 kohm to ground inside; pad 2, which the board ties to 3.3 V, is open in it
            if (v.rfind("SN65LVDT2", 0) == 0 && is("R")) { double f = ref_loop ? clk(net("REFOUT_JACK"), depth + 1) : ref_in; return f > 0 && refin_runs(0.7) ? f : 0; }
            if (v.rfind("SN74LVC1G34", 0) == 0 && is("Y")) return up("VCC") ? on("A") : 0;
            if (v.rfind("SN74LVC1G125", 0) == 0 && is("Y")) return up("VCC") && !hi("OE") ? on("A") : 0;
            if (v.rfind("SN74LVC2G157", 0) == 0 && is("Y")) return up("VCC") && !hi("G") ? on(hi("A/B") ? "B" : "A") : 0;
            if (v.rfind("LMK1D1204", 0) == 0) for (const char *q : {"OUT0_P", "OUT1_P", "OUT2_P", "OUT0_N", "OUT1_N", "OUT2_N"}) if (is(q)) return up("VDD") ? on(v_at(P(r, "IN_SEL")) > 1.6 ? "IN1_P" : "IN0_P") : 0;
            if (v.rfind("LMK00105", 0) == 0) for (int k = 0; k < 5; k++) if (is(("CLKout" + std::to_string(k)).c_str())) return up("Vdd") && v_at(P(r, "OE")) > 1.6 ? on("CLKin") : 0;
            if (v.rfind("MC100EP52", 0) == 0 && (is("Q+") || is("Q-")) && P(r, "D+") == P(r, "Q-")) return up("VCC") && on("CLK-") > 0 ? on("CLK+") / 2 : 0;
        }
        for (int k : at[(size_t)n]) { const Res &q = res[(size_t)k]; int m = q.a == n ? q.b : q.a; if (q.r < 200 && !(q.r > 45 && q.r < 80) && std::isnan(rail[(size_t)m]) && m != from_) { int f0 = from_; from_ = n; double f = clk(m, depth + 1); from_ = f0; if (f > 0) return f; } }
        for (int m : caps[n]) if (m != from_) { int f0 = from_; from_ = n; double f = clk(m, depth + 1); from_ = f0; if (f > 0) return f; }
        return 0;
    }
    int from_ = -1; std::map<int, std::vector<std::string>> clocked;                      // a net: the parts with a clock's output on it
    void slow_parts() {                                       // what follows from the expanders and the supplies
        for (auto &e : exps) expander(e);
        for (int k = 0; k < 2; k++) for (auto &g : gates) g();    // twice: a gate behind another settles in nanoseconds, not at the next step
        st_hz = clk(P("U1520", "OUT1_P"));
        for (auto &p : value) if (p.second.rfind("LMK1D1204", 0) == 0) { double u = V(P(p.first, "VDD")), x = v_at(P(p.first, "IN_SEL")); if (u > 2.2 && x > 0.3 * u && x < 0.7 * u) note(p.first + ": its input select is at no level"); }
        for (auto &e : ecl) e.second = clk(P(e.first, "CLK+")) > 0 && clk(P(e.first, "CLK-")) > 0;      // an open leg lies at ground (the chip's own 75 kohm), under the other's whole swing: no edge
        fref_tx = V(net("3V3_PLL_TX")) < 3 ? 0 : clk(P("U520", "REF_IN"));
        fref_rx = V(net("3V3_PLL_RX")) < 3 ? 0 : clk(P("U500", "REF_IN")); rx_vcxo = std::fabs(fref_rx - f_vcxo) < 1;
        auto on = [&](Syn &s, double fr) { bool ce = V(s.vdd) > 3 && in(s.ce, V(s.vdd)); s.f = ce ? freq(s, fr) : 0; s.lock = s.f > 0 && t - s.tuned > 0.5e-3; bool ldmode = (s.r[5] >> 22 & 3) == 1;
            if (V(s.vdd) > 3) { out(s.ld, s.lock && ldmode ? HIGH : LOW, V(s.vdd)); }
            bool rf = s.lock && (s.r[4] >> 5 & 1) && in(s.rfen, V(s.vdd)); return rf ? s.f : 0.0; };
        f_tx = tx ? on(*tx, fref_tx) : 0; f_lo = rx ? on(*rx, fref_rx) : 0;
        bool inh = V(net("5V0_TX")) > 4 ? v_at(n_dsop) > 1.5 : true; tx_on = !inh && f_tx > 0 && V(net("5V0_TX")) > 4;
        // the modulator's inputs, from the pairs and the trims through the drive network (maps.txt); a full axis is BB_FULL volts between the pins
        double bb[4]; for (int k = 0; k < 4; k++) bb[k] = volts(n_bb[k]);
        tx_iq = {(bb[0] - bb[1]) / BB_FULL + leak[0], (bb[2] - bb[3]) / BB_FULL + leak[1]};
        if (tx_on) for (int k : {0, 2}) if (std::fabs((bb[k] + bb[k + 1]) / 2 - 0.5) > 0.09) note("the modulator's bias is not 0.5 V");
        double a = std::abs(tx_iq); bool pa = V(n_pa) > 7.5; int v1 = has("U780") && in(n_v1, 3.3), v2 = has("U780") && in(n_v2, 3.3);
        // a full I is -6 dBm at the modulator (docs/DESIGN_NOTES.md 6.3), and 33 dB as laid lie between it and the jack (sim/aslaid/cascade.py); the last amplifier is 1 dB down at +25 (its sheet, 5 GHz). Until 2026-12-29 this said 17
        tx_dbm = tx_on ? (a > 1e-3 ? 27 + level_dbm(a) : -33) - (atx ? atx->db : 0) + (pa && pa_bias() ? gain("U770") : -45) + gain("U760") + carrier(1) : -100;
        tx_dbm -= 5 * std::log10(1 + std::pow(10, (tx_dbm - 27) / 5));       // Rapp's curve, p = 2
        tx_det = v1 && !v2 ? tx_dbm - 29 + tap("TX_OUT", "TX_TAP") : -100;      // 23 to 33 dB, the same script
        st_path = v2 && !v1 && tx_on;
        if (v1 && v2) note("both ways of the self-test switch are on");
        if (tx_on && has("U780") && !v1 && !v2) note("the transmitter sends while both controls of U780 are low: its sheet calls that state undefined");
        bool j[2][2]; int nj = 0;                             // U1680 before R801: the self-test line or the tone; U1683 behind the tone's pad: to U1680 or to the ANT jack
        for (const char *r : {"U1680", "U1683"}) {
            double a1 = v_at(P(r, "V1")), a2 = v_at(P(r, "V2")); j[nj][0] = a1 > 1.8; j[nj][1] = a2 > 1.8;
            if (V(n_33d) > 3.1 && v_at(n_pg) > 2 && (j[nj][0] == j[nj][1] || std::min(a1, a2) > 0.2)) note(std::string(r) + ": its two controls are not one high and one low");
            nj++;
        }
        double comb = V(P("U1670", "VCC")) > 3 && near_(P("U1670", "Q0+"), P("U1683", "RFC")) ? clk(P("U1670", "IN+")) : 0;
        tone_ant = comb > 0 && j[1][1] && near_(P("U1683", "RF2"), net("TR_ANT_JACK"));
        st_path = st_path && j[0][0]; tone_hz = j[0][1] && j[1][0] && near_(P("U1683", "RF1"), P("U1680", "RF2")) ? comb : 0;
        bool go = v_at(P("U1615", "VCTL")) > 1.6; tr_tx = V(P("U1615", "VDD")) > 3 ? go : -1;        // the modulator may stay on in a receive slot, its baseband at zero (TX_ENABLE high, TX_ON low); the switch's closed port bears 24 dBm at 105 C
        if (tone_ant && tr_tx == 0 && tr_cable > 1) tone_hz = comb;      // in at the ANT jack, through the switch at receive and the cable from its RX jack to RX IN: 1 kohm into the line, as at R801
        monitor();
        // the transmitter in the card's own receiver with the self-test's way closed: past U780 (26 dB), past U1680 (23 dB) or past both (sim/aslaid/selftest_path.py, 5.8 GHz), and through the air over the card (sim/field/air_leak.py: 71 dB at 5.8 GHz, 69 at the worst)
        own_dbm = tx_on && !st_path ? 10 * std::log10(std::pow(10, (tx_dbm + st_loss - 50 - (v1 && !v2 ? 26 : 0) - (!j[0][0] ? 23 : 0)) / 10) + std::pow(10, (tx_dbm + air_db) / 10)) : -400;
        double st_lvl = st_path ? tx_dbm - 50 + st_loss : -200;      // the tap, the two switches and R801 into the receiver's input: 44 to 58 dB, computed on the copper as laid (sim/aslaid/selftest_path.py); st_loss moves it, dB
        rx_dbm = std::max(st_lvl, far_dbm); double g_rx = gain("U810") + gain("U830"); rx_det = V(net("5V0_RX")) > 4 ? rx_dbm + 11.5 + tap("RX_G_PAD", "RXDET_TAP") + g_rx - (arx ? arx->db : 0) : -100;      // the line at its tap stands 37.4 dB over the jack, the detector 26 dB under the line
        if (V(net("5V0_RX")) > 4 && (!arx || arx->db < 10)) rx_det = std::max(rx_det, howl_dbm);      // the two amplifiers oscillating through their shared supply: only with little attenuation between them
        amp = f_lo > 0 && V(net("5V0_RX")) > 4 && V(net("5V0_A")) > 4 ? std::pow(10, (rx_dbm + 38 + g_rx + carrier(0) - (arx ? arx->db : 0) - pad_loss - 2) / 20) * 0.28 : 0;    // volts at a leg of the demodulator, about its middle
        // an open IN- is held high by the chip's own 150 k, and the output stays low (LMG1025, 6.3.1)
        for (auto &q : pulses) { double w = V(q.vdd); out(q.o, w < 4 ? Z : (v_at(q.ip) > 2.6 && !at[(size_t)q.im].empty() && v_at(q.im) < 1.0) ? HIGH : LOW, w); }
        moved = false;
    }
    // the baseband at this moment: volts at the arms' legs
    double th = 0, th_tone = 0, th_own = 0, own_dbm = -400, air_db = -71; double iamp = 0, qamp = 0, hiss[2] = {0, 0};
    // What no two boards and no two evenings share: the path's phase, the oscillators' offsets, the noise. From BSIM_SEED, 1 without it, so that a run can be repeated.
    std::mt19937 dice{getenv("BSIM_SEED") ? (unsigned)atoi(getenv("BSIM_SEED")) : 1u};
    std::normal_distribution<double> bell{0.0, 1.0};
    void throw_dice() {
        auto u = [&](double a, double b) { return std::uniform_real_distribution<double>(a, b)(dice); };
        sim_phase = u(-M_PI, M_PI); th = u(-M_PI, M_PI); ppm_vcxo = u(-10, 10); ppm_tcxo = u(-2.5, 2.5);
        for (double &x : cm) x = std::max(-0.06, std::min(0.06, 0.021 * bell(dice)));
    }
    // thermal noise of the receiver at its jack, dBm: kT, 4.5 dB of noise figure, twice the 400 MHz the arms pass
    static constexpr double NOISE_DBM = -174 + 4.5 + 89.0;
    bool carrier_seen = false, loop_wrong = false;
    void baseband(double dt) {
        // the analog loop: U635 integrates Q's difference (R635, 100 nF) and adds it through its zero (R632; without it nothing holds the amplifier back); LOOP_HOLD's switch empties the capacitor
        double dq = (volts(n_im) - volts(n_ip)), rest = volts(n_vrefvc), q_hold = v_at(n_hold);
        if (q_hold > 1.6) v_int = 0; else v_int = std::max(-2.4, std::min(0.9, v_int - dq / 2 / (r_int * (std::isinf(r_zero) ? 1e-12 : 100e-9)) * dt));
        if (loop_wrong) { rail[(size_t)n_vcana] = q_hold > 1.6 ? rest : 3.25; dq = 0; }
        double ana = loop_wrong ? rail[(size_t)n_vcana] : std::min(3.25, std::max(0.05, rest + v_int - (q_hold > 1.6 ? 0 : (std::isinf(r_zero) ? 0 : dq / 2 * r_zero / r_int))));      // held, it rests at VMID, 2.4 V
        rail[(size_t)n_vcana] = ana;
        double vc = V(v_at(n_lsel) > 1.6 ? n_no : n_nc);
        vc_f = go(vc_f, vc, dt, 1.06e-5 + 1e-6);              // the VCXO's 15 kHz, R631 and C611
        rail[(size_t)n_vcsw] = vc;
        f_vcxo = 25e6 * (1 + (ppm_vcxo + kv_ppm * (vc_f - 1.65)) * 1e-6);
        double n = rx && rx->f > 0 ? rx->f / std::max(1.0, fref_rx) : 0; double lo = n * (rx_vcxo ? f_vcxo : fref_rx), car = st_path ? f_tx : far_hz;
        carrier_seen = f_lo > 0 && car > 0 && std::fabs(car - lo) < 300e6;
        th = std::remainder(th + 2 * M_PI * (carrier_seen ? car - lo : 0) * dt, 2 * M_PI);
        // the calibration tone: the comb's line nearest to the LO, -86 dBm at the receiver's input (computed, docs/REVC_PLAN.md: -84 and -85 at 50 % duty, -86 and -88 at the gate's typical 49 %)
        double comb_f = tone_hz > 0 && f_lo > 0 ? std::round(lo / tone_hz) * tone_hz - lo : 1e12;
        th_tone = std::remainder(th_tone + (std::fabs(comb_f) < 300e6 ? 2 * M_PI * comb_f * dt : 0), 2 * M_PI);
        double own_f = f_lo > 0 && own_dbm > -300 ? f_tx - lo : 1e12;
        th_own = std::remainder(th_own + (std::fabs(own_f) < 300e6 ? 2 * M_PI * own_f * dt : 0), 2 * M_PI);
        std::complex<double> s = st_path ? tx_iq / std::max(1e-9, std::abs(tx_iq)) : std::complex<double>(1, 0);
        std::complex<double> z = carrier_seen ? amp * s * std::polar(1.0, th + sim_phase) : 0; if (std::fabs(comb_f) < 300e6) z += amp * std::pow(10, (-86 - rx_dbm) / 20) * std::polar(1.0, th_tone); if (std::fabs(own_f) < 300e6) z += amp * std::pow(10, (own_dbm - rx_dbm) / 20) * tx_iq / std::max(1e-9, std::abs(tx_iq)) * std::polar(1.0, th_own); double g = std::abs(z); if (g > 0.7) { z *= 0.7 / g; }
        double noise = f_lo > 0 ? amp * std::pow(10, (NOISE_DBM - rx_dbm) / 20) * std::sqrt(0.5) : 0;      // on each axis, as the chain's gain makes it
        noise = std::min(noise, 0.2);
        hiss[0] = noise * bell(dice); hiss[1] = noise * bell(dice); iamp = z.real() + 0.003 + hiss[0]; qamp = z.imag() - 0.002 + hiss[1];     // the arms' offsets, for the program to find
    }
    std::map<std::string, int> amps; std::vector<std::array<int, 3>> diffs; double st_loss = 0, pad_loss = 0, r_int = 49.9e3, r_zero = 1200; int n_rfa[2][2] = {{0}}, n_im = 0, n_ip = 0, n_vcana = 0, n_com = 0, n_no = 0, n_nc = 0, n_vrefvc = 0;
    bool pa_bias() { double v = v_at(P("U770", "Iadj")); return v > 1.4 && v <= 2.05; }           // PMA3-83MP+: drawn for 1.7 V there, 2.0 V at most
    double tap(const char *a, const char *b) { return 20 * std::log10(1050 / (50 + between(net(a), net(b)))); }      // dB against the 1 kohm that belongs there
    double gain(const char *r) { return level(amps[r]) > 4 ? 0 : -30; }                          // dB lost when an amplifier's supply does not come through its choke
    double carrier(int k) { int n = 0; for (int j = 0; j < 2; j++) n += level(n_rfa[k][j]) > 3; return n == 2 ? 0 : n ? -6 : -60; }      // a synthesizer's output legs, pulled up by their coils
    // the jacks: a source or a cable, two 24.9 ohm with the comparator at the tap between them, the switch to ground, the switch to the neighbour (a pair's 100 ohm)
    struct Jack { int node[7]; double v[2] = {0, 0}, rs[2] = {1e9, 1e9}; std::vector<std::array<int, 2>> ed; std::vector<double> g; std::vector<std::array<int, 3>> sw; std::vector<std::array<int, 5>> watch; };        // watch: a switch's control, the jack behind it, that end's net, our end's net, our node
    std::vector<Jack> pairs_;
    int across(int n, double r) { for (int k : at[(size_t)n]) if (std::fabs(res[(size_t)k].r / r - 1) < 0.02) return res[(size_t)k].a == n ? res[(size_t)k].b : res[(size_t)k].a; return net("GND"); }
    void jack_nets() {
        auto side = [&](const std::string &j, int *a) { a[0] = net(j + "_JACK"); a[1] = net(j + "_TAP"); a[2] = net(j + "_X"); };
        for (int k = 0; k < 5; k++) {
            Jack q; std::string a = k < 4 ? "IN" + std::to_string(2 * k) : "REFIN", b = k == 0 || k == 2 ? "IN" + std::to_string(2 * k + 1) : "";      // rev C has no IN3
            side(a, q.node); q.node[3] = b.empty() ? -1 : net("LINK_IN" + std::to_string(2 * k) + std::to_string(2 * k + 1) + "_S");
            if (!b.empty()) { int s[3]; side(b, s); q.node[4] = s[2]; q.node[5] = s[1]; q.node[6] = s[0]; } else q.node[4] = q.node[5] = q.node[6] = -1;
            auto in = [&](int n) { for (int i = 0; i < 7; i++) if (q.node[i] == n) return i; return -1; };
            for (auto &r : res) { int x = in(r.a), y = in(r.b); if (x >= 0 && y >= 0) { q.ed.push_back({x, y}); q.g.push_back(1 / r.r); } }
            for (auto &p : value) if (p.second.rfind("AO3400", 0) == 0) { int d = in(P(p.first, "D")), s = P(p.first, "S"); if (d < 0) continue; int e = s == net("GND") ? 7 : in(s); if (e >= 0) q.sw.push_back({P(p.first, "G"), d, e}); }
            // the analog switches that bring another jack to a tap: a switch, and at each end nothing or resistors in series
            for (auto &p : value) if (p.second.rfind("SN74LVC1G66", 0) == 0) {
                int A = P(p.first, "A"), B = P(p.first, "B"), t1 = -1, src = A;
                for (int i : {1, 5}) if (q.node[i] >= 0 && chain(B, q.node[i]) < 1e6) t1 = i;
                if (t1 < 0) continue;
                for (int j : {net("OUT0_JACK")}) if (chain(A, j) < 1e6) src = j;
                q.watch.push_back({P(p.first, "C"), src, A, B, t1});
            }
            pairs_.push_back(q);
        }
    }
    double chain(int a, int b, int from = -1, int depth = 0) {     // ohms in series from net a to net b
        if (a == b) return 0;
        if (depth > 3) return 1e9;
        for (int k : at[(size_t)a]) if (k != from) { const Res &q = res[(size_t)k]; double r = chain(q.a == a ? q.b : q.a, b, k, depth + 1); if (r < 1e6) return r + q.r; }
        return 1e9;
    }
    void solve_jacks() {                                      // a source of v volts behind rs ohms at each jack; the taps' voltages follow
        for (auto &q : pairs_) {
            double A[7][8] = {{0}};
            auto add_g = [&](int i, int j, double g) { A[i][i] += g; if (j < 7) { A[j][j] += g; A[i][j] -= g; A[j][i] -= g; } };
            for (int i = 0; i < 7; i++) A[i][i] = 1e-7;
            for (size_t k = 0; k < q.ed.size(); k++) add_g(q.ed[k][0], q.ed[k][1], q.g[k]);
            for (auto &s : q.sw) if (v_at(s[0]) > 1.8) add_g(s[1], s[2], 1 / 0.05);
            for (auto &w : q.watch) if (v_at(w[0]) > 1.8) { double r = chain(w[2], w[1]) + 6 + chain(w[3], q.node[w[4]]); A[w[4]][w[4]] += 1 / r; A[w[4]][7] += v_at(w[1]) / r; }
            for (int k = 0; k < 2; k++) { int i = k ? 6 : 0; A[i][i] += 1 / q.rs[k]; A[i][7] += q.v[k] / q.rs[k]; }
            for (int i = 0; i < 7; i++) { double d = A[i][i]; for (int j = i; j < 8; j++) A[i][j] /= d; for (int r = 0; r < 7; r++) if (r != i) { double f = A[r][i]; for (int j = i; j < 8; j++) A[r][j] -= f * A[i][j]; } }
            for (int i : {0, 1, 5, 6}) if (q.node[i] >= 0) rail[(size_t)q.node[i]] = A[i][7];
        }
    }
    void over_jacks() {                                       // the README's limits: -2 to +5 V at a jack with its 50 ohm (half of it at the tap), -1 to +2.5 V without; REF IN -2 to +2.5 V
        for (auto &q : pairs_) for (int i : {1, 5}) if (q.node[i] >= 0) { double v = volts(q.node[i]); if (v > 2.65 || v < -2.05) note(name[(size_t)q.node[i]] + " is driven beyond its comparator's supplies"); }
    }
    void plugged(const std::string &in) {                     // a source comes to a jack: 5 V, or a clock whose load is not there, are more than the input takes without its 50 ohm
        int k = net("TERM_" + in); if (k >= 0 && V(P("U1202", "VCC")) > 3 && v_at(k) < 1.8) note("something is plugged into " + in + " while its 50 ohm are off");
    }
    bool refin_runs(double amp_) {                            // REF IN's way: its comparator must follow a sine of amp_ volts, and its receiver and switch must hang on it
        Jack &q = pairs_[4]; int s[2]; q.rs[0] = 50;           // or, from REF OUT, a logic level behind its 33 ohm and the gate
        double hi = 3.3 * std::pow(10, -ref_pad / 20), lo = 0; bool on = false; for (auto &w : q.sw) on |= v_at(w[0]) > 1.8;
        // the FET off: the 50 ohm end on 1 nF, which keeps the square's mean, so the tap moves about that by what the 50 ohm leave of each half (125 MHz: 4 ns against 100)
        if (!on) for (size_t k = 0; k < q.ed.size(); k++) if (q.ed[k][0] + q.ed[k][1] == 3) { double x = 1 / q.g[k] / (50 + 1 / q.g[k]), m = hi / 2; lo = m - m * x; hi = m + m * x; }
        for (int k = 0; k < 2; k++) { q.v[0] = ref_loop ? (k ? lo : hi) : k ? -2 * amp_ : 2 * amp_; solve_jacks(); over_jacks();
            for (auto &c : cmps) if (c.ref == "U650") s[k] = leg(c, c.p) - leg(c, c.n) > 0; }
        q.v[0] = 0; q.rs[0] = 1e9; solve_jacks();
        return s[0] != s[1] && V(P("U650", "VCC")) > 2.2 && !stuck.count(P("U650", "OUT+")) && P("U650", "OUT-") == P("U651", "A") && P("U650", "OUT+") == P("U651", "B") && V(P("U651", "VCC")) > 3 && std::isnan(rail[(size_t)P("U651", "R")]);
    }
    void demodulator() {                                      // the four outputs' pins; everything after them is maps.txt's
        for (auto &d : diffs) { bool on = V(d[1]) > 4.5 && volts(d[2]) > 1.5; if (!on && v_at(n_pg) > 2 && t - t_pg > 0.05) note("an amplifier of the arms is off or its power-down pin floats"); }
        double mid = V(n_5rx) > 4 ? 2.4 : 0; rail[(size_t)n_dem[0]] = mid + iamp; rail[(size_t)n_dem[1]] = mid - iamp; rail[(size_t)n_dem[2]] = mid + qamp; rail[(size_t)n_dem[3]] = mid - qamp;
    }
    bool adc_even = false;
    int adc_code(bool b) {                                    // offset binary, the top eight bits, 2 V p-p between the pins; or the channel's test pattern
        int y; demodulator();
        switch (adc.test[b]) {
        case 1: y = 128; break;
        case 2: y = 255; break;
        case 3: y = 0; break;
        case 4: y = adc_even ? 0xAA : 0x55; break;            // checkerboard: AAAA, 5555
        case 8: y = adc.m[0x1A]; break;                       // the user's word, its upper half
        default: { double x = b ? volts(n_ain[2]) - volts(n_ain[3]) : volts(n_ain[0]) - volts(n_ain[1]); y = (int)std::min(255.0, std::max(0.0, std::floor(128 + 128 * x + (int8_t)adc.off[b] / 64.0))); }
        }
        return y;
    }
    int adc_pins(int y) const { int z = 0; for (int k = 0; k < 8; k++) if (adc.bit[k] >= 0) z |= (y >> adc.bit[k] & 1) << k; return z; }
    static constexpr double BB_FULL = 0.265;                  // the network as designed, all four pairs of an axis one way, 7-series legs (sim/tx_drive.py's models with the trims' 909 ohm)
    // The modulator's carrier leak, in parts of a full axis: about -21 dBm at 5.8 GHz before it is trimmed (ADL5375, figure 9), 0.23 of a full I (sim/concept/points.py). Its angle is anything
    double leak[2] = {0.17, -0.16};
    int n_bb[4] = {0}, n_33d = 0, n_pg = 0, n_dem[4] = {0}, n_ain[4] = {0}, n_5rx = 0, n_vcsw = 0;
    // What the converter does not see: the arms' common level, 21 mV (one sd) from board to board, and each comparator's and its converter output's own error (sim/circuit/baseband_mc.py)
    double cm[2] = {0, 0};
    double leg(const Cmp &c, int n) { if (n == c.th && c.fb > 0) return (1 - c.fb) * (std::isnan(c.f) ? volts(n) : c.f) + c.fb * ((c.fo == c.op) == c.s ? 1.375 : 1.025); return n == c.th ? (std::isnan(c.f) ? volts(n) : c.f) + c.off : volts(n) + (c.arm < 0 ? 0 : cm[c.arm]); }
    double trip(size_t k) { iamp -= hiss[0]; qamp -= hiss[1]; hiss[0] = hiss[1] = 0; demodulator(); for (auto &c : cmps) if (c.arm >= 0 && c.ref == "U" + std::to_string(900 + k)) return leg(c, c.p == c.th ? c.n : c.p) - c.off; return NAN; }      // the threshold at which U900 + k turns, now
    void comparators() {
        demodulator();
        for (auto &c : cmps) { double u = V(c.vcc); if (u < 2.2) { out(c.op, Z, 0); out(c.on, Z, 0); continue; } double d = leg(c, c.p) - leg(c, c.n); if (std::fabs(d) > (c.arm < 0 ? 0.005 : 0.001)) c.s = d > 0; pair_out(c.op, c.on, c.s); }
    }
};
