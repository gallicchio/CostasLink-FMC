// Many nets at once on a finished board, by negotiated congestion (McMurchie and Ebeling's PathFinder), with
// tools/one_net.py's rules. tools/revc_route.py writes its input and reads its output; see there for how to run it.
//   g++ -O2 -std=c++17 -o build/revC/multi_route tools/multi_route.cpp;  multi_route in.txt out.txt [iterations [a former out.txt to start from]]
// Widths: 0.10, 0.15, 0.30, 0.30 with the 50 ohm lines' 0.2 mm clearance, and 0.44 for a pair's centre line.
// Grid 0.05 mm. Layers 0 F.Cu, 1 In2, 2 In4 (supplies: goals and wide feeders only), 3 In5, 4 B.Cu. A via takes all of them.
// Fixed copper is stamped as "which net may stand here" for each track width and for vias; the routes laid here are
// counted, and a net that shares room with another is laid again with a rising price until none does.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <queue>
#include <sstream>
#include <string>
#include <vector>
using namespace std;
const int NL = 5, NK = 6;                                      // width class 5: a narrow track of an RF-class net, with that class's clearance
const double S = 0.05, WD[NK] = {0.10, 0.15, 0.30, 0.30, 0.44, 0.10}, EX[NK] = {0, 0, 0, 0.11, 0, 0.11}, VR = 0.225, HR = 0.125, MG = 0.012;
int W, H; size_t N;
vector<int32_t> own[NK][NL], ownv, ownr;             // ownr: for the via of a net of the RF class, which keeps 0.15 mm and not 0.09
const double RV = 0.06;
vector<uint8_t> cnt[NK][NL], cntv;
vector<float> hist[NL], histv;
double CX[NL] = {2.0, 1.0, 2.5, 1.3, 2.4}, CY[NL] = {2.0, 1.3, 2.5, 1.0, 2.0}, VIAC = 2.5, TURN = 0.12;
struct Item { int l, t, n, c; vector<double> p; };       // t 0 segment, 1 circle, 2 polygon; c 0 plain, 1 RF, 2 foot, 3 loop node, 4 pour, 5 hole
struct Clus { vector<pair<int, int32_t>> cells; };       // (layer, cell)
struct Path { int k; vector<pair<int, int32_t>> c; };    // cells in order; a layer change is a via
struct Net { int id, k, kmin; bool gnd; int mask; bool rf = false; int mate = -1; vector<Clus> cl; vector<Path> path; vector<int32_t> stamp[NK][NL], stampv; string name; int fails = 0; };
vector<Net> nets;

double segd(double x, double y, const double *q) {
    double dx = q[2] - q[0], dy = q[3] - q[1], L = dx * dx + dy * dy, u = L > 0 ? ((x - q[0]) * dx + (y - q[1]) * dy) / L : 0;
    u = max(0.0, min(1.0, u)); return hypot(x - q[0] - u * dx, y - q[1] - u * dy);
}
double dist(const Item &it, double x, double y) {
    if (it.t == 0) return segd(x, y, it.p.data()) - it.p[4] / 2;
    if (it.t == 1) return hypot(x - it.p[0], y - it.p[1]) - it.p[2];
    bool in = false; double d = 1e9; size_t n = it.p.size() / 2;
    for (size_t i = 0, j = n - 1; i < n; j = i++) {
        double q[4] = {it.p[2 * j], it.p[2 * j + 1], it.p[2 * i], it.p[2 * i + 1]};
        if ((q[1] > y) != (q[3] > y) && x < (q[2] - q[0]) * (y - q[1]) / (q[3] - q[1]) + q[0]) in = !in;
        d = min(d, segd(x, y, q));
    }
    return in ? -d : d;
}
void bbox(const Item &it, double &a, double &b, double &c, double &d) {
    a = b = 1e9; c = d = -1e9;
    if (it.t == 0) { double r = it.p[4] / 2; a = min(it.p[0], it.p[2]) - r; c = max(it.p[0], it.p[2]) + r; b = min(it.p[1], it.p[3]) - r; d = max(it.p[1], it.p[3]) + r; }
    else if (it.t == 1) { a = it.p[0] - it.p[2]; c = it.p[0] + it.p[2]; b = it.p[1] - it.p[2]; d = it.p[1] + it.p[2]; }
    else for (size_t i = 0; i < it.p.size(); i += 2) { a = min(a, it.p[i]); c = max(c, it.p[i]); b = min(b, it.p[i + 1]); d = max(d, it.p[i + 1]); }
}
void mark(int32_t &o, int n) { if (o == 0) o = n; else if (o != n) o = -1; }
// every cell within r[i] of the item gets the net into a[i]
void stamp(const Item &it, vector<pair<vector<int32_t> *, double>> tg, int n) {
    double rm = -1; for (auto &q : tg) rm = max(rm, q.second); if (rm < 0) return;
    double a, b, c, d; bbox(it, a, b, c, d);
    if (it.t == 2 && it.p.size() > 16) {                    // a big polygon: its inside by lines, then its edges
        size_t m = it.p.size() / 2; vector<double> xs;
        for (int y = max(0, (int)ceil(b / S)); y <= min(H - 1, (int)floor(d / S)); y++) {
            xs.clear(); double Y = y * S + 1e-7;
            for (size_t i = 0, j = m - 1; i < m; j = i++) { double y0 = it.p[2 * j + 1], y1 = it.p[2 * i + 1]; if ((y0 > Y) != (y1 > Y)) xs.push_back(it.p[2 * j] + (it.p[2 * i] - it.p[2 * j]) * (Y - y0) / (y1 - y0)); }
            sort(xs.begin(), xs.end());
            for (size_t i = 0; i + 1 < xs.size(); i += 2) for (int x = max(0, (int)ceil(xs[i] / S)); x <= min(W - 1, (int)floor(xs[i + 1] / S)); x++) for (auto &g : tg) if (g.second > 0) mark((*g.first)[(size_t)y * W + x], n);
        }
        for (size_t i = 0, j = m - 1; i < m; j = i++) { Item e; e.t = 0; e.p = {it.p[2 * j], it.p[2 * j + 1], it.p[2 * i], it.p[2 * i + 1], 0}; stamp(e, tg, n); }
        return;
    }
    int x0 = max(0, (int)ceil((a - rm) / S)), x1 = min(W - 1, (int)floor((c + rm) / S)), y0 = max(0, (int)ceil((b - rm) / S)), y1 = min(H - 1, (int)floor((d + rm) / S));
    for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
        double q = dist(it, x * S, y * S);
        if (q < rm) for (auto &g : tg) if (q < g.second - 1e-6) mark((*g.first)[(size_t)y * W + x], n);
    }
}
vector<float> best[NL]; vector<int32_t> came[NL]; vector<uint8_t> cl[NL], cd[NL]; vector<uint32_t> seen[NL], goal[NL]; uint32_t tick = 0, gtick = 0;
const int DX[8] = {1, -1, 0, 0, 1, 1, -1, -1}, DY[8] = {0, 0, 1, -1, 1, -1, 1, -1};
vector<float> hc; const int CG = 8; int cw, ch_;        // the heuristic: distance to the goal on a 0.4 mm grid
struct Q { float f, g; int l; int32_t c; bool paid = false; bool operator<(const Q &o) const { return f > o.f; } };
vector<uint32_t> tmp; uint32_t ttick = 0;
void discs(const vector<int32_t> &cs, double r, vector<int32_t> &out) {
    ttick++; int R = (int)floor(r / S); static vector<pair<int, int>> o; o.clear();
    for (int y = -R; y <= R; y++) for (int x = -R; x <= R; x++) if (hypot(x, y) * S < r - 1e-6) o.push_back({x, y});
    for (int32_t c : cs) { int x = c % W, y = c / W; for (auto &q : o) { int xx = x + q.first, yy = y + q.second; if (xx < 0 || yy < 0 || xx >= W || yy >= H) continue; int32_t e = yy * W + xx; if (tmp[e] != ttick) { tmp[e] = ttick; out.push_back(e); } } }
}
double pres = 0.5;
vector<uint8_t> prox[NL];                               // beside a differential pair of the board that stays: a track there costs PROX times as much
vector<uint8_t> proxv;                                 // and a via there costs VPROX mm more
const double VPROX = 8;
const double PROX = 6, PULL = 0.3;
vector<uint32_t> pull[NL]; uint32_t pullt = 0; bool pulled = false;   // beside the other leg of the pair being laid, at the pair's own distance: cheap
vector<uint32_t> nov; uint32_t novt = 0;                 // where a via would stand on or beside one the net has already: hole to hole 0.25

void coarse(const vector<pair<int, int32_t>> &g) {
    hc.assign((size_t)cw * ch_, 1e9); priority_queue<pair<float, int>, vector<pair<float, int>>, greater<pair<float, int>>> q;
    for (auto &c : g) { int i = (c.second / W / CG) * cw + c.second % W / CG; if (hc[i] > 0) { hc[i] = 0; q.push({0, i}); } }
    while (!q.empty()) { auto [d, i] = q.top(); q.pop(); if (d > hc[i]) continue;
        for (int k = 0; k < 8; k++) { int x = i % cw + DX[k], y = i / cw + DY[k]; if (x < 0 || y < 0 || x >= cw || y >= ch_) continue;
            float e = d + (k < 4 ? 1.0f : 1.41421f) * CG * S; if (e < hc[y * cw + x] - 1e-6) { hc[y * cw + x] = e; q.push({e, y * cw + x}); } } }
}
// from the cells `from` to any goal cell (or, for ground, to any place a via may stand); false when there is no way
bool search(Net &n, int k, const vector<pair<int, int32_t>> &from, const vector<pair<int, int32_t>> &to, bool viaend, Path &out, size_t cap) {
    tick++; gtick++;
    for (auto &c : to) goal[c.first][c.second] = gtick;
    if (!viaend) coarse(to);
    auto h = [&](int32_t c) -> float { if (viaend) return 0; float d = hc[(c / W / CG) * cw + c % W / CG]; return max(0.0f, d - 1.2f * CG * (float)S) * (pulled ? (float)PULL : 1.0f); };
    priority_queue<Q> q; size_t pops = 0;
    for (auto &c : from) { int l = c.first; if (!(n.mask >> l & 1)) continue; seen[l][c.second] = tick; best[l][c.second] = 0; came[l][c.second] = -1; cl[l][c.second] = l; cd[l][c.second] = 9; q.push({h(c.second), 0, l, c.second}); }
    while (!q.empty()) {
        Q u = q.top(); q.pop(); int l = u.l; int32_t c = u.c;
        if (!u.paid && u.g > best[l][c] + 1e-6) continue;
        if (++pops > cap) return false;
        auto done = [&](int L, int32_t C) {
            out.k = k; out.c.clear();
            while (true) {
                if (out.c.size() > 100000 || out.c.size() > N * NL) { fprintf(stderr, "net %s: the way back to its start does not end: a fault in search()\n", n.name.c_str()); exit(4); }
                out.c.push_back({L, C}); int32_t p = came[L][C]; if (p < 0) break; int pl = cl[L][C]; L = pl; C = p;
            }
            reverse(out.c.begin(), out.c.end()); };
        if (goal[l][c] == gtick && !viaend) { done(l, c); return true; }
        const vector<int32_t> &ov = n.rf ? ownr : ownv; bool viaok = (ov[c] == 0 || ov[c] == n.id) && nov[c] != novt;
        double vc = VIAC + (proxv[c] ? VPROX : 0) + histv[c] + pres * 6 * cntv[c];
        if (u.paid) { done(l, c); return true; }                                     // a second visit: the via has been paid for
        // the cell comes back at the price of its via; best and came stay the cell's own, or a step away and back would undercut them
        if (viaend && viaok) { float g = u.g + 0.3 * vc; q.push({g, g, l, c, true}); }
        int x = c % W, y = c / W;
        for (int d = 0; d < 8; d++) {
            int xx = x + DX[d], yy = y + DY[d]; if (xx < 0 || yy < 0 || xx >= W || yy >= H) continue;
            int32_t e = yy * W + xx; int32_t o = own[k][l][e];
            if (o != 0 && o != n.id) continue;
            double m = d < 2 ? CX[l] : d < 4 ? CY[l] : hypot(CX[l], CY[l]);
            if (pulled && pull[l][e] == pullt) m *= PULL;
            double g = u.g + m * S * (1 + (prox[l][e] ? PROX : 0) + hist[l][e] + pres * 4 * cnt[k][l][e]) + (cd[l][c] != 9 && cd[l][c] != d ? TURN * ((DX[cd[l][c] & 7] * DX[d] + DY[cd[l][c] & 7] * DY[d]) > 0 ? 1 : 6) : 0);
            if (seen[l][e] != tick || g < best[l][e] - 1e-6) { seen[l][e] = tick; best[l][e] = g; came[l][e] = c; cl[l][e] = l; cd[l][e] = d; q.push({(float)g + h(e), (float)g, l, e}); }
        }
        if (viaok && !viaend) for (int L = 0; L < NL; L++) {
            if (L == l || (!(n.mask >> L & 1) && goal[L][c] != gtick)) continue;
            int32_t o = own[k][L][c]; if (o != 0 && o != n.id) continue;
            double g = u.g + vc;
            if (seen[L][c] != tick || g < best[L][c] - 1e-6) { seen[L][c] = tick; best[L][c] = g; came[L][c] = c; cl[L][c] = l; cd[L][c] = 9; q.push({(float)g + h(c), (float)g, L, c}); }
        }
    }
    return false;
}
void commit(Net &n) {
    vector<int32_t> vias, tr[NK][NL];
    for (auto &p : n.path) for (size_t i = 0; i < p.c.size(); i++) {
        tr[p.k][p.c[i].first].push_back(p.c[i].second);
        if (i && p.c[i].first != p.c[i - 1].first) vias.push_back(p.c[i].second);
        if (n.gnd && i + 1 == p.c.size()) vias.push_back(p.c[i].second);
    }
    for (int l = 0; l < NL; l++) for (int k = 0; k < NK; k++) {
        vector<int32_t> all;
        for (int j = 0; j < NK; j++) if (!tr[j][l].empty()) discs(tr[j][l], WD[j] / 2 + 0.09 + max(EX[j], EX[k]) + WD[k] / 2 + MG, all);
        if (!vias.empty()) discs(vias, VR + 0.09 + max(EX[k], n.rf ? RV : 0.0) + WD[k] / 2 + MG, all);
        sort(all.begin(), all.end()); all.erase(unique(all.begin(), all.end()), all.end());
        for (int32_t c : all) cnt[k][l][c]++;
        n.stamp[k][l] = all;
    }
    vector<int32_t> av;
    for (int l = 0; l < NL; l++) for (int j = 0; j < NK; j++) if (!tr[j][l].empty()) discs(tr[j][l], WD[j] / 2 + 0.09 + EX[j] + VR + MG, av);
    if (!vias.empty()) discs(vias, 2 * VR + 0.09 + (n.rf ? RV : 0.0) + MG, av);
    sort(av.begin(), av.end()); av.erase(unique(av.begin(), av.end()), av.end());
    for (int32_t c : av) cntv[c]++;
    n.stampv = av;
}
void rip(Net &n) {
    for (int k = 0; k < NK; k++) for (int l = 0; l < NL; l++) { for (int32_t c : n.stamp[k][l]) cnt[k][l][c]--; n.stamp[k][l].clear(); }
    for (int32_t c : n.stampv) cntv[c]--; n.stampv.clear(); n.path.clear();
}
int route(Net &n) {
    n.fails = 0; novt++; vector<int32_t> hv, hd; pulled = n.mate >= 0 && !nets[n.mate].path.empty();
    if (pulled) {                                           // 0.30 mm from middle to middle: 0.15 mm tracks, 0.15 mm apart
        pullt++;
        for (auto &p : nets[n.mate].path) for (auto &[l, c] : p.c) for (int dy = -6; dy <= 6; dy++) for (int dx = -6; dx <= 6; dx++) {
            double r = hypot(dx, dy) * S; int x = c % W + dx, y = c / W + dy;
            if (r > 0.27 && r < 0.33 && x >= 0 && y >= 0 && x < W && y < H) pull[l][y * W + x] = pullt;
        }
    }
    if (n.gnd) {
        for (auto &c : n.cl) { Path p; bool ok = false; for (int k = n.k; k >= n.kmin && !ok; k--) ok = search(n, k, c.cells, {}, true, p, 400000); if (ok) n.path.push_back(p); else n.fails++; }
    } else {
        vector<pair<int, int32_t>> tree = n.cl[0].cells; vector<int> left; for (size_t i = 1; i < n.cl.size(); i++) left.push_back(i);
        while (!left.empty()) {
            // the cluster nearest the tree next
            coarse(tree); int bi = 0; float bd = 1e18;
            for (size_t i = 0; i < left.size(); i++) { float d = 1e18; for (auto &c : n.cl[left[i]].cells) d = min(d, hc[(c.second / W / CG) * cw + c.second % W / CG]); if (d < bd) bd = d, bi = i; }
            auto &c = n.cl[left[bi]]; Path p; bool ok = false;
            for (int k = n.k; k >= n.kmin && !ok; k--) ok = search(n, k, c.cells, tree, false, p, 60000000);
            if (ok) for (size_t i = 1; i < p.c.size(); i++) if (p.c[i].first != p.c[i - 1].first) hv.push_back(p.c[i].second);
            hd.clear(); discs(hv, 0.25 + 2 * HR + MG, hd); for (int32_t e : hd) nov[e] = novt; for (int32_t e : hv) nov[e] = 0;       // the via itself may serve again
            if (ok) { n.path.push_back(p); for (auto &q : p.c) tree.push_back(q); for (auto &q : c.cells) tree.push_back(q); } else n.fails++;
            left.erase(left.begin() + bi);
        }
    }
    commit(n); return n.fails;
}
bool clash(Net &n) {            // does the net stand where another's count is (its own counted once)
    for (auto &p : n.path) for (size_t i = 0; i < p.c.size(); i++) {
        if (cnt[p.k][p.c[i].first][p.c[i].second] > 1) return true;
        bool v = (i && p.c[i].first != p.c[i - 1].first) || (n.gnd && i + 1 == p.c.size());
        if (v && cntv[p.c[i].second] > 1) return true;
    }
    return false;
}
// How far a narrow track gets from each end of a join that was not found, other new nets left out of account: what walls it in
void reach(Net &n) {
    for (auto &cl_ : n.cl) {
        tick++; vector<pair<int, int32_t>> q; int vias = 0, x0 = W, x1 = 0, y0 = H, y1 = 0;
        for (auto &c : cl_.cells) if (seen[c.first][c.second] != tick) { seen[c.first][c.second] = tick; q.push_back(c); }
        size_t own_ = q.size();
        for (size_t i = 0; i < q.size(); i++) {
            int l = q[i].first; int32_t c = q[i].second; int x = c % W, y = c / W; x0 = min(x0, x); x1 = max(x1, x); y0 = min(y0, y); y1 = max(y1, y);
            auto go = [&](int L, int32_t e) { int32_t o = own[n.kmin][L][e]; if (seen[L][e] != tick && (n.mask >> L & 1) && (o == 0 || o == n.id)) { seen[L][e] = tick; q.push_back({L, e}); } };
            for (int d = 0; d < 8; d++) { int xx = x + DX[d], yy = y + DY[d]; if (xx >= 0 && yy >= 0 && xx < W && yy < H) go(l, yy * W + xx); }
            if (ownv[c] == 0 || ownv[c] == n.id) { vias++; for (int L = 0; L < NL; L++) go(L, c); }
        }
        printf("   %s from layer %d at %.2f %.2f: %zu cells of its own, reaches %zu, %d of them good for a via, x %.2f to %.2f, y %.2f to %.2f\n", n.name.c_str(), cl_.cells[0].first,
               cl_.cells[0].second % W * S, cl_.cells[0].second / W * S, own_, q.size(), vias, x0 * S, x1 * S, y0 * S, y1 * S);
    }
}
// Where nets still stand in each other's room: one line a place of 1 mm, with the nets that meet there
void places() {
    struct P { string nm; int l, n = 0; }; vector<pair<array<int, 3>, P>> v;
    for (auto &n : nets) for (auto &p : n.path) for (size_t i = 0; i < p.c.size(); i++) {
        auto [l, c] = p.c[i]; bool via = (i && l != p.c[i - 1].first) || (n.gnd && i + 1 == p.c.size());
        if (cnt[p.k][l][c] <= 1 && !(via && cntv[c] > 1)) continue;
        array<int, 3> key = {(int)(c % W * S), (int)(c / W * S), l}; bool f = false;
        for (auto &q : v) if (q.first == key) { f = true; q.second.n++; if ((" " + q.second.nm + " ").find(" " + n.name + " ") == string::npos) q.second.nm += " " + n.name; }
        if (!f) { P q; q.nm = n.name; q.l = l; q.n = 1; v.push_back({key, q}); }
    }
    sort(v.begin(), v.end(), [](auto &a, auto &b) { return a.first < b.first; });
    for (auto &q : v) printf("   shared at x %d y %d layer %d:%s%s\n", q.first[0], q.first[1], q.second.l, " ", q.second.nm.c_str());
    fflush(stdout);
}
void save(const char *path) {
    FILE *o = fopen(path, "w");
    for (auto &n : nets) {
        fprintf(o, "net %s %d %d\n", n.name.c_str(), n.fails, (int)clash(n));
        for (auto &p : n.path) { fprintf(o, "path %.2f %zu %d", WD[p.k], p.c.size(), (int)n.gnd); for (auto &c : p.c) fprintf(o, " %d %d %d", c.first, c.second % W, c.second / W); fprintf(o, "\n"); }
    }
    fclose(o);
}
// A former answer: each net whose way is still free of fixed copper and still ends in every one of its groups is taken over
int again(const char *path) {
    ifstream f(path); string ln; vector<pair<string, vector<Path>>> was; int kept = 0;
    while (getline(f, ln)) {
        istringstream q(ln); string w; q >> w;
        if (w == "net") { q >> w; was.push_back({w, {}}); }
        else { double wd; size_t m; int g; q >> wd >> m >> g; Path p; p.k = 0; for (int k = 0; k < NK; k++) if (fabs(WD[k] - wd) < 1e-6) { p.k = k; break; } for (size_t i = 0; i < m; i++) { int l, x, y; q >> l >> x >> y; p.c.push_back({l, y * W + x}); } was.back().second.push_back(p); }
    }
    for (auto &n : nets) for (auto &o : was) {
        if (o.first != n.name || o.second.size() != (n.gnd ? n.cl.size() : n.cl.size() - 1)) continue;
        bool ok = true; for (auto &p : o.second) { if (p.k == 2 && n.kmin == 3) p.k = 3; if (p.k == 0 && n.kmin == 5) p.k = 5; }
        for (auto &p : o.second) for (size_t i = 0; i < p.c.size() && ok; i++) { auto [l, c] = p.c[i]; int32_t a = own[p.k][l][c]; ok = a == 0 || a == n.id; if (i && l != p.c[i - 1].first) ok = ok && (ownv[c] == 0 || ownv[c] == n.id); if (n.gnd && i + 1 == p.c.size()) ok = ok && (ownv[c] == 0 || ownv[c] == n.id); }
        for (auto &g : n.cl) { gtick++; for (auto &c : g.cells) goal[c.first][c.second] = gtick; bool hit = false; for (auto &p : o.second) hit = hit || goal[p.c.front().first][p.c.front().second] == gtick || goal[p.c.back().first][p.c.back().second] == gtick; ok = ok && hit; }
        const vector<int32_t> &ov = n.rf ? ownr : ownv; vector<int32_t> vs;          // and its vias: free, and 0.25 mm hole to hole
        for (auto &p : o.second) for (size_t i = 1; i < p.c.size(); i++) if (p.c[i].first != p.c[i - 1].first) vs.push_back(p.c[i].second);
        for (int32_t a : vs) { ok = ok && (ov[a] == 0 || ov[a] == n.id); for (int32_t b : vs) if (a != b && hypot(a % W - b % W, a / W - b / W) * S < 0.25 + 2 * HR) ok = false; }
        int beside = 0; for (auto &p : o.second) for (auto &q : p.c) beside += prox[q.first][q.second]; for (int32_t a : vs) beside += proxv[a] ? (int)(0.7 / S) : 0; if (beside * S > 1.0 || n.mate >= 0) ok = false;   // over 1 mm beside a pair: laid again
        if (ok) { n.path = o.second; commit(n); kept++; }
        break;
    }
    return kept;
}
int main(int ac, char **av) {
    FILE *f = fopen(av[1], "r"); double w, h; char s[256]; int iters = ac > 3 ? atoi(av[3]) : 40;
    if (!f || fscanf(f, "size %lf %lf\n", &w, &h) != 2) return 1;
    W = (int)round(w / S) + 1; H = (int)round(h / S) + 1; N = (size_t)W * H; cw = W / CG + 1; ch_ = H / CG + 1;
    for (int l = 0; l < NL; l++) { for (int k = 0; k < NK; k++) own[k][l].assign(N, 0), cnt[k][l].assign(N, 0); hist[l].assign(N, 0); best[l].assign(N, 0); came[l].assign(N, 0); cl[l].assign(N, 0); cd[l].assign(N, 0); seen[l].assign(N, 0); goal[l].assign(N, 0); }
    ownv.assign(N, 0); ownr.assign(N, 0); cntv.assign(N, 0); histv.assign(N, 0); tmp.assign(N, 0); nov.assign(N, 0); proxv.assign(N, 0); for (int l = 0; l < NL; l++) prox[l].assign(N, 0), pull[l].assign(N, 0);
    vector<pair<string, string>> mates;
    while (fscanf(f, "%255s", s) == 1) {
        if (!strcmp(s, "item")) {               // item layer(-1: a layer only vias see) type class net n v...
            Item it; int m; if (fscanf(f, "%d %d %d %d %d", &it.l, &it.t, &it.c, &it.n, &m) != 5) return 2; it.p.resize(m); for (auto &v : it.p) if (fscanf(f, "%lf", &v) != 1) return 2;
            double cl0 = it.c == 1 ? 0.2 : it.c == 2 ? 0.9 : it.c == 5 ? 0.2 : 0.09;
            vector<pair<vector<int32_t> *, double>> tg;
            if (it.c == 5) { for (int l = 0; l < NL; l++) for (int k = 0; k < NK; k++) tg.push_back({&own[k][l], cl0 + WD[k] / 2 + MG}); tg.push_back({&ownv, max(cl0 + VR, 0.25 + HR) + MG}); tg.push_back({&ownr, max(cl0 + VR, 0.25 + HR) + MG}); }
            else {
                if (it.l >= 0) for (int k = 0; k < NK; k++) tg.push_back({&own[k][it.l], (it.c == 3 ? 1.05 : max(cl0, 0.09 + EX[k])) + WD[k] / 2 + MG});
                if (it.c != 4) { tg.push_back({&ownv, (it.c == 3 ? 1.05 : cl0) + VR + MG}); tg.push_back({&ownr, (it.c == 3 ? 1.05 : max(cl0, 0.09 + RV)) + VR + MG}); }
            }
            stamp(it, tg, it.n);
        } else if (!strcmp(s, "own")) {         // a hole of any net: no other via's hole within 0.25
            Item it; it.t = 1; it.p.resize(3); if (fscanf(f, "%lf %lf %lf", &it.p[0], &it.p[1], &it.p[2]) != 3) return 2; stamp(it, {{&ownv, 0.25 + HR + MG}, {&ownr, 0.25 + HR + MG}}, -1);
        } else if (!strcmp(s, "keep")) {        // keep layer(-1: vias) n v...: a polygon where nothing may go
            Item it; int l, m; it.t = 2; if (fscanf(f, "%d %d", &l, &m) != 2) return 2; it.p.resize(m); for (auto &v : it.p) if (fscanf(f, "%lf", &v) != 1) return 2;
            if (l < 0) stamp(it, {{&ownv, VR + MG}, {&ownr, VR + MG}}, -1); else { vector<pair<vector<int32_t> *, double>> tg; for (int k = 0; k < NK; k++) tg.push_back({&own[k][l], WD[k] / 2 + MG}); stamp(it, tg, -1); }
        } else if (!strcmp(s, "outline")) {     // everything nearer than 0.3 mm to the edge, or outside it
            Item it; int m; it.t = 2; if (fscanf(f, "%d", &m) != 1) return 2; it.p.resize(m); for (auto &v : it.p) if (fscanf(f, "%lf", &v) != 1) return 2;
            for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { double d = -dist(it, x * S, y * S); size_t c = (size_t)y * W + x; for (int l = 0; l < NL; l++) for (int k = 0; k < NK; k++) if (d < 0.3 + WD[k] / 2 + MG) own[k][l][c] = -1; if (d < 0.3 + VR + MG) ownv[c] = ownr[c] = -1; }
        } else if (!strcmp(s, "beside")) {      // beside layer x0 y0 x1 y1 width: a leg of a pair that stays
            Item it; int l; it.t = 0; it.p.resize(5); if (fscanf(f, "%d", &l) != 1) return 2; for (auto &v : it.p) if (fscanf(f, "%lf", &v) != 1) return 2;
            int x0 = max(0, (int)((min(it.p[0], it.p[2]) - 0.6) / S)), x1 = min(W - 1, (int)((max(it.p[0], it.p[2]) + 0.6) / S)), y0 = max(0, (int)((min(it.p[1], it.p[3]) - 0.6) / S)), y1 = min(H - 1, (int)((max(it.p[1], it.p[3]) + 0.6) / S));
            for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) if (dist(it, x * S, y * S) < 0.25 + VR + MG) { proxv[(size_t)y * W + x] = 1; if (dist(it, x * S, y * S) < 0.25 + 0.05 + MG) prox[l][(size_t)y * W + x] = 1; }
        } else if (!strcmp(s, "pair")) {        // pair net net: two legs to lie side by side
            char a[128], b[128]; if (fscanf(f, "%127s %127s", a, b) != 2) return 2; mates.push_back({a, b});
        } else if (!strcmp(s, "net")) {         // net id width least-width gnd layers name clusters { m then m times: layer x y }
            Net n; int g, c; char nm[128]; if (fscanf(f, "%d %d %d %d %d %127s %d", &n.id, &n.k, &n.kmin, &g, &n.mask, nm, &c) != 7) return 2; n.gnd = g; n.rf = n.mask >> 5 & 1; n.mask &= 31; n.name = nm; n.cl.resize(c);
            for (auto &q : n.cl) { int m; if (fscanf(f, "%d", &m) != 1) return 2; for (int i = 0; i < m; i++) { int l; double x, y; if (fscanf(f, "%d %lf %lf", &l, &x, &y) != 3) return 2; q.cells.push_back({l, (int32_t)(lround(y / S) * W + lround(x / S))}); } }
            nets.push_back(n);
        }
    }
    fclose(f);
    printf("grid %d x %d, %zu nets\n", W, H, nets.size()); fflush(stdout);
    for (auto &m : mates) for (size_t i = 0; i < nets.size(); i++) for (size_t j = 0; j < nets.size(); j++) if (nets[i].name == m.first && nets[j].name == m.second) nets[i].mate = j, nets[j].mate = i;
    vector<int> ord; for (size_t i = 0; i < nets.size(); i++) ord.push_back(i);
    stable_sort(ord.begin(), ord.end(), [&](int a, int b) { return (nets[a].mate >= 0) < (nets[b].mate >= 0); });      // who shares with a pair moves first
    if (ac > 4) for (size_t i = 0; i < nets.size(); i++) if (nets[i].mate > (int)i) { route(nets[i]); route(nets[nets[i].mate]); rip(nets[i]); route(nets[i]); }     // the pairs before the former answer
    int bad = 0, warm = ac > 4 ? again(av[4]) : 0; if (warm) printf("%d nets taken over\n", warm);
    for (int it = 0; it < iters; it++) {
        int nr = 0; bad = 0; pres = it == 0 && !warm ? 0.3 : min(60.0, 0.5 * pow(1.45, warm ? it + 4 : it));
        for (int i : ord) if (nets[i].path.empty() || clash(nets[i]) || nets[i].fails) {
            rip(nets[i]); route(nets[i]); nr++; if (nets[i].mate >= 0) { rip(nets[nets[i].mate]); route(nets[nets[i].mate]); }     // the other leg follows
        }
        int cf = 0, fl = 0; string nm;
        for (auto &n : nets) { if (n.fails) fl += n.fails; if (clash(n)) { cf++; if (cf < 9) nm += " " + n.name; } }
        for (int l = 0; l < NL; l++) for (size_t c = 0; c < N; c++) if (cnt[0][l][c] > 1) hist[l][c] += 0.4f * (cnt[0][l][c] - 1);
        for (auto &n : nets) for (auto &p : n.path) if (p.k) for (auto &[l, c] : p.c) if (cnt[p.k][l][c] > 1 && cnt[0][l][c] <= 1) hist[l][c] += 0.4f;        // a wide track meets others sooner than a narrow one
        for (size_t c = 0; c < N; c++) if (cntv[c] > 1) histv[c] += 0.2f;
        printf("%2d: %d laid, %d share room, %d joins not found:%s\n", it, nr, cf, fl, nm.c_str()); fflush(stdout);
        bad = cf; if (cf < 60 && (it % 5 == 4 || it + 1 == iters)) places(); if (cf < 60) save(av[2]);
        if (!cf) break;
    }
    for (auto &n : nets) if (n.fails) reach(n);
    save(av[2]); return bad ? 3 : 0;
}
