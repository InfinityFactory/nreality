// Part 15, the city: chooses the tiles of each picture and packs them, for tools/city.py.
// Usage: citycode folder pictures palettes banks edge_banks angles places bytes
// In the folder. cells.f32: what each 8x8 square should look like, 64 numbers; weight.f32; tiles.f32: what each tile looks like, for each set of
// palettes, palette, bank and number; sets.bin: the set of each picture; next.bin: for the edges, the number of the tile that goes on with the same
// line on the right, below, and below on the left. Out: city.str (the stream), city.len (lengths of the codes), city.map (palette, bank and number of
// each square), city.at (bits).
//
// A square is palette, bank and tile. Banks below edge_banks have straight edges between two colours: angles x places, then two flat tiles.
// The squares go left to right and down. Each has a guess, that src/city.s makes in the same way (see `guess`). The stream says how many guesses are
// right, then what to do with the next square. The choice is the one with the least error + lambda x bits; lambda makes the stream fit.
// Where the NES would be late, its time has a price too.
// Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <queue>
#include <string>
#include <thread>
#include <vector>
using namespace std;
const int D = 64, CELLS = 640, PAD = 33, FLAT = 240, RUNS = 40, KINDS = 5, MOST = 8;       // longest code
// Time of the NES in cycles, measured: a bit, a square that nothing moves, another that is guessed; for each change see `clocks`. Then what the
// interrupts leave for a picture, and how long before its time a picture must be ready: the names go to the screen in the 3 frames before
const double BIT = 22.9, STILL = 48, GUESS = 117, PERIOD = 148900 * .872, EARLY = 4.6 * 29780 * .872;
const int WIDTH = 24, PARTS = 10; const double LAMBDA = .02;                          // ways to come to a square that are kept; threads (the result depends on it); a first lambda

// What to do with a square whose guess is wrong
enum { TURN = 10, ALT = 10, UR = 11, COPY = 12, COPIES = 23, LIT = COPY + COPIES, SAME, OTHER, ACTIONS };     // TURN: ways to change the guess
struct Copy { int back, dy, dx, add; };                                                                      // back = from the picture before
const Copy copies[COPIES] = {{1, 0, 0, 0}, {1, 0, 1, 0}, {1, 0, -1, 0}, {1, 1, 0, 0}, {1, -1, 0, 0}, {1, 1, 1, 0}, {1, 1, -1, 0}, {1, -1, 1, 0}, {1, -1, -1, 0}, {1, 0, 0, 1}, {1, 0, 0, -1},
    {1, 0, 0, 2}, {1, 0, 0, -2}, {1, 0, 1, 1}, {1, 0, 1, -1}, {1, 0, -1, 1}, {1, 0, -1, -1}, {1, 1, 0, 1}, {1, 1, 0, -1}, {1, -1, 0, 1}, {1, -1, 0, -1}, {0, -1, 2, 0}, {0, -1, 3, 0}};
int kind(int a) { return a < TURN ? 0 : a < COPY ? 1 : a < COPY + 9 ? 2 : a < LIT ? 3 : 4; }                 // context of the next codes
double clocks(int a) { return a <= ALT ? 379 : a == UR ? 185 : a == COPY ? 177 : a < LIT ? 209 : a == LIT ? 188 : 328; }      // with the name, a whole byte
int runkind(int k) { return k < 2 ? 0 : k < 4 ? 1 : 2; }

int N, S, B, EB, NA, NO, M;
vector<float> cells, weight, tiles; unsigned char nx[3][256];
static inline float dist(const float *a, const float *b, float most) {
    float s = 0;
    for (int i = 0; i < D; i += 16) { for (int j = 0; j < 16; j++) { float d = a[i + j] - b[i + j]; s += d * d; } if (s > most) break; }
    return s;
}
template <class T> vector<T> load(string n, size_t k) { vector<T> v(k); FILE *f = fopen(n.c_str(), "rb"); if (!f || fread(v.data(), sizeof(T), k, f) != k) { fprintf(stderr, "cannot read %s\n", n.c_str()); exit(1); } fclose(f); return v; }
void save(string n, const void *p, size_t k) { FILE *f = fopen(n.c_str(), "wb"); fwrite(p, 1, k, f); fclose(f); }

// Lengths of a Huffman code of at most MOST bits
vector<int> lengths(vector<double> n) {
    double t = 0; for (double x : n) t += x;
    for (double low = t / 256;; low *= 1.3) {
        int k = n.size(); vector<int> up(2 * k, -1), len(k); priority_queue<pair<double, int>> q; int m = k;
        for (int i = 0; i < k; i++) q.push({-max(n[i], low), i});
        while (q.size() > 1) { auto a = q.top(); q.pop(); auto b = q.top(); q.pop(); up[a.second] = up[b.second] = m; q.push({a.first + b.first, m++}); }
        int most = 0; for (int i = 0; i < k; i++) { for (int j = i; up[j] >= 0; j = up[j]) len[i]++; most = max(most, len[i]); }
        if (most <= MOST) return len;
    }
}
struct Code {
    vector<double> n; vector<int> len, code;
    void init(int k) { n.assign(k, 1); len.assign(k, 6); }
    void learn() { len = lengths(n); fill(n.begin(), n.end(), .02); int c = 0; code.assign(len.size(), 0); for (int l = 1; l <= MOST; l++, c <<= 1) for (size_t i = 0; i < len.size(); i++) if (len[i] == l) code[i] = c++; }
};
Code run[3], act[KINDS], attr;

inline bool edge(int s) { return (s % M) >> 8 < EB && (s & 255) < FLAT; }
inline int go(int s, int way) { return (s % M) >> 8 < EB ? (s & ~255) | nx[way][s & 255] : s; }
// o = this picture, q = the one before, both with PAD squares before them. The square on the left of a row is the last of the row above: simpler for the 6502
template <class T> inline void guess(const T &o, const int *q, int p, int &def, int &alt) {
    int l = o[p - 1], u = o[p - 32], r = o[p - 31], below = go(u, 1), right = go(l, 0), left = go(r, 2);
    if (edge(u) && edge(below)) def = below, alt = right;                        // the line of the square above, on the left, above on the right
    else if (edge(l) && edge(right)) def = right, alt = below;
    else if (edge(r) && edge(left)) def = left, alt = below;
    else if ((l & 255) == (o[p - 33] & 255)) def = below, alt = right; else def = right, alt = below;
    if ((l & 255) == (q[p - 1] & 255) && (u & 255) == (q[p - 32] & 255) && (r & 255) == (q[p - 31] & 255)) alt = def, def = q[p];      // nothing moves here
}
inline int turned(int def, int a) {                                              // -1 = it cannot
    static const int by[TURN][2] = {{0, 1}, {0, -1}, {0, 2}, {0, -2}, {1, 0}, {-1, 0}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}};
    if (((def % M) >> 8) >= EB) return -1;
    int n = def & 255; if (n >= FLAT) return a ? -1 : def ^ 1;
    n += by[a][0] * NO + by[a][1]; if (by[a][0]) n = (n + FLAT) % FLAT; return n < 0 || n >= FLAT ? -1 : (def & ~255) | n;
}

struct State { double cost; int len, k, step; unsigned hash; int s[64]; };           // len: squares as guessed since the last change; s: the last squares, by their number
struct Step { int from, s, a; };
struct Try { double order, cost; int from, s, a; };
struct Row { const int *s; int operator[](int p) const { return s[p & 63]; } };
inline unsigned mark(int p, int s) { unsigned h = (s + 1) * 2654435761u ^ (p & 63) * 40503u; h ^= h >> 15; h *= 2246822519u; return h ^ h >> 13; }

int main(int c, char **v) {
    string in = string(v[1]) + "/"; int *to[] = {&N, &S, &B, &EB, &NA, &NO}; for (int i = 0; i < 6; i++) *to[i] = atoi(v[i + 2]);
    long room = atol(v[8]); M = B * 256; const int H = 4 * B;
    cells = load<float>(in + "cells.f32", (size_t)N * CELLS * D); weight = load<float>(in + "weight.f32", N * CELLS); tiles = load<float>(in + "tiles.f32", (size_t)S * 4 * M * D);
    auto x = load<unsigned char>(in + "next.bin", 768); memcpy(nx, x.data(), 768); auto set = load<unsigned char>(in + "sets.bin", N);
    vector<float> near((size_t)N * CELLS * H); vector<unsigned char> which(near.size());                            // the best tile of each palette and bank, for each square
    { vector<thread> th; for (int t = 0; t < PARTS; t++) th.emplace_back([&, t] { for (int n = t; n < N; n += PARTS) for (int p = 0; p < CELLS; p++) for (int h = 0; h < H; h++) {
            size_t i = (size_t)n * CELLS + p; float b = 1e30; int k = 0; const float *r = &tiles[((size_t)set[n] * 4 * M + h * 256) * D];
            for (int m = 0; m < 256; m++) { float d = dist(&cells[i * D], r + m * D, b); if (d < b) b = d, k = m; } near[i * H + h] = b * weight[i], which[i * H + h] = k; } });
        for (auto &t : th) t.join(); }
    double base = 0; for (size_t i = 0; i < (size_t)N * CELLS; i++) base += *min_element(&near[i * H], &near[i * H] + H);
    for (auto &r : run) r.init(RUNS + 1); for (auto &a : act) a.init(ACTIONS); attr.init(H);
    vector<double> haste(N, 0), work(N); double all = LAMBDA; long size = 0; vector<int> out(N * CELLS), how(N * CELLS); vector<unsigned char> bits, raw; vector<int> rawat, at; bool last = false;

    // A picture after `q`, by the best WIDTH ways to come to each square. How: -1 = as guessed
    auto draw = [&](int n, const int *q, int *o, int *how) {
        const float *r = &tiles[(size_t)set[n] * 4 * M * D]; const double hurry = haste[n], lam = all + hurry * BIT; vector<Step> steps; steps.reserve(CELLS * WIDTH); vector<State> now(1), next; vector<Try> tries;
        auto runs = [&](int k, int l) { const auto &e = run[runkind(k)].len; int t = e[l % RUNS]; return t + l / RUNS * e[RUNS]; };
        State &z = now[0]; z.cost = 0; z.len = 0; z.k = 2; z.step = -1; z.hash = 0; for (int &s : z.s) s = FLAT + 1;
        for (int p = 0; p < CELLS; p++) {
            size_t i = (size_t)n * CELLS + p; const float *t = &cells[i * D], *near_ = &near[i * H]; float w = weight[i]; tries.clear(); int seen[64], m = 0; float cost[64]; int lit = 0; float cheap = 1e30;
            auto far = [&](int s) { for (int j = 0; j < m; j++) if (seen[j] == s) return cost[j]; float d = dist(t, r + (size_t)s * D, 1e30) * w; if (m < 64) seen[m] = s, cost[m++] = d; return d; };
            for (int h = 0; h < H; h++) { float d = near_[h] + lam * attr.len[h]; if (d < cheap) cheap = d, lit = h; }
            for (int j = 0; j < (int)now.size(); j++) {
                const State &b = now[j]; Row o{b.s}; int def, alt; guess(o, q, p, def, alt); double paid = b.cost + lam * runs(b.k, b.len); const vector<int> &al = act[b.k].len; int first = tries.size();
                { bool still = (o[p - 1] & 255) == (q[p - 1] & 255) && (o[p - 32] & 255) == (q[p - 32] & 255) && (o[p - 31] & 255) == (q[p - 31] & 255); double d = b.cost + far(def) + hurry * (still ? STILL : GUESS); tries.push_back({d + lam * runs(b.k, b.len + 1), d, j, def, -1}); }
                auto attempt = [&](int a, int s, double d) { if (s < 0 || s == def) return; d += paid + lam * al[a] + hurry * clocks(a); int k = kind(a); double e = d + lam * run[runkind(k)].len[0]; for (int f = first; f < (int)tries.size(); f++) if (tries[f].s == s && tries[f].a >= 0 && kind(tries[f].a) == k) { if (tries[f].order > e) tries[f] = {e, d, j, s, a}; return; } tries.push_back({e, d, j, s, a}); };
                for (int a = 0; a < TURN; a++) if (int s = turned(def, a); s >= 0) attempt(a, s, far(s));
                attempt(ALT, alt, far(alt)); { int s = go(o[p - 31], 2); attempt(UR, s, far(s)); }
                for (int a = 0; a < COPIES; a++) {
                    const Copy &f = copies[a]; int z = p + f.dy * 32 + f.dx; if (z < -PAD || z >= CELLS) continue;
                    z = f.back ? q[z] : o[z]; if (f.add) { if (!edge(z)) continue; int m = (z & 255) + f.add; if (m < 0 || m >= FLAT) continue; z += f.add; }
                    attempt(COPY + a, z, far(z));
                }
                attempt(LIT, lit << 8 | which[i * H + lit], cheap + all * 8); for (int a = SAME; a <= OTHER; a++) { int h = (a == SAME ? def : alt) >> 8; attempt(a, h << 8 | which[i * H + h], near_[h] + all * 8); }     // any tile: with a new palette and bank, or those of the guess, or of the other guess
            }
            sort(tries.begin(), tries.end(), [](const Try &a, const Try &b) { return a.order != b.order ? a.order < b.order : a.from != b.from ? a.from < b.from : a.a < b.a; }); next.clear();
            for (const Try &a : tries) {                                          // two ways that will go on alike: only the best of them
                const State &b = now[a.from]; unsigned h = b.hash + mark(p, a.s) - mark(p - PAD, b.s[(p - PAD) & 63]); int k = a.a < 0 ? b.k : kind(a.a), len = a.a < 0 ? b.len + 1 : 0; bool twin = false;
                for (const State &g : next) if (g.hash == h && g.k == k && (g.len == len || g.len == 0)) { twin = true; break; }
                if (twin) continue;
                next.push_back(b); State &g = next.back(); g.cost = a.cost; g.len = len; g.k = k; g.hash = h; g.s[p & 63] = a.s; steps.push_back({b.step, a.s, a.a}); g.step = steps.size() - 1; if (next.size() == WIDTH) break;
            }
            swap(now, next);
        }
        int e = 0; double best = 1e30; for (int j = 0; j < (int)now.size(); j++) if (double d = now[j].cost + lam * (now[j].len ? runs(now[j].k, now[j].len) : 0); d < best) best = d, e = j;
        e = now[e].step; for (int p = CELLS - 1; p >= 0; p--) o[p] = steps[e].s, how[p] = steps[e].a, e = steps[e].from;
    };
    for (int pass = 0;; pass++) {
        double err = 0; long tokens = 0, lits = 0, most = 0, longest = 0; bits.clear(); raw.clear(); rawat.clear(); at.clear(); vector<int> before = out; long count = 0;
        auto some = [&](int from, int to) {                                     // the last time all in a line; before, each thread begins after the picture of the last pass
            vector<int> q(PAD + CELLS, FLAT + 1), o = q; if (from) copy(&before[(from - 1) * CELLS], &before[from * CELLS], &q[PAD]);
            for (int n = from; n < to; n++) { draw(n, &q[PAD], &o[PAD], &how[n * CELLS]); copy(o.begin() + PAD, o.end(), &out[n * CELLS]); swap(q, o); } };
        if (last) some(0, N); else { vector<thread> th; for (int t = 0; t < PARTS; t++) th.emplace_back(some, N * t / PARTS, N * (t + 1) / PARTS); for (auto &t : th) t.join(); }
        auto put = [&](int value, int len) { count += len; if (last) for (int i = len - 1; i >= 0; i--) bits.push_back(value >> i & 1); };
        auto code = [&](Code &e, int s) { e.n[s]++; put(last ? e.code[s] : 0, e.len[s]); };
        for (int n = 0; n < N; n++) {
            const float *r = &tiles[(size_t)set[n] * 4 * M * D]; int len = 0, k = 2; long mine = 0; double time = 0; at.push_back(count); const int *o = &out[n * CELLS]; auto same = [&](int p) { return ((p < 0 ? FLAT + 1 : o[p]) & 255) == ((p < 0 || !n ? FLAT + 1 : o[p - CELLS]) & 255); };
            auto runs = [&] { for (; len >= RUNS; len -= RUNS) code(run[runkind(k)], RUNS); code(run[runkind(k)], len); len = 0; };
            for (int p = 0; p < CELLS; p++) {
                size_t i = (size_t)n * CELLS + p; int s = out[i], a = how[i]; err += dist(&cells[i * D], r + (size_t)s * D, 1e30) * weight[i];
                if (a < 0) { len++; time += same(p - 1) && same(p - 32) && same(p - 31) ? STILL : GUESS; continue; }
                runs(); mine++; time += clocks(a); if (a >= LIT) time -= 8 * BIT; code(act[k], a); k = kind(a); if (a == LIT) code(attr, s >> 8); if (a >= LIT) { lits++, count += 8; if (last) raw.push_back(s & 255), rawat.push_back(bits.size()); }
            }
            if (len) runs();
            tokens += mine; work[n] = time + BIT * (count - at.back()); most = max(most, mine); longest = max(longest, count - at.back());
        }
        size = (count + 7) / 8;
        // the NES has room for 3 pictures that wait: where one is late, time costs more in all those since the last rest
        vector<double> end(N); int rest = 0, late = 0; double worst = 0; vector<double> more(N, 0);
        for (int n = 0; n < N; n++) {
            double free = max((n - 3) * PERIOD, -20 * PERIOD); if (n && end[n - 1] > free) free = end[n - 1]; else rest = n;
            end[n] = free + work[n]; double d = (end[n] - n * PERIOD + EARLY) / PERIOD; worst = n ? max(worst, d) : d; if (d > 0) { late++; for (int i = rest; i <= n; i++) more[i] = max(more[i], d); }
        }
        printf("%s lambda %.3g: error %.3f (at least %.3f), %.1f bytes a picture, %ld of %ld; %.1f changes, at most %ld, %.1f new; longest %ld; %d late, by %.2f\n", last ? "last" : "    ", all, err / N / CELLS, base / N / CELLS, (double)size / N, size, room, (double)tokens / N, most, (double)lits / N, longest / 8, late, worst); fflush(stdout);
        if (last) { if (size + 2 > room) all *= 1.01; else if (!late) break; for (int n = 0; n < N; n++) if (more[n] > 0) haste[n] += 1e-5 + haste[n] * .05; continue; }
        for (auto &r : run) r.learn(); for (auto &a : act) a.learn(); attr.learn();
        for (int n = 0; n < N; n++) haste[n] = more[n] > 0 ? haste[n] * 1.1 + 5e-5 * min(more[n], 1.) : haste[n] * .95;
        if (pass > 1) all *= pow((double)size / (room * .995), 1.8);
        last = pass > 9 && fabs((double)size / room - .995) < .003 || pass > 20;
    }
    // the names that no guess gives are whole bytes: each is the first byte that the NES has not read yet, when its turn comes
    vector<unsigned char> str(1), len; vector<size_t> slot(1, 0); size_t k = 0;
    for (size_t i = 0;; i++) {
        for (; k < raw.size() && rawat[k] == (int)i; k++) str.push_back(raw[k]);
        if (i == bits.size()) break;
        if (i % 8 == 0) slot.push_back(str.size()), str.push_back(0);
        str[slot[i >> 3]] |= bits[i] << (7 - (i & 7));
    }
    for (auto &r : run) for (int l : r.len) len.push_back(l); for (auto &a : act) for (int l : a.len) len.push_back(l); for (int l : attr.len) len.push_back(l);
    save(in + "city.str", str.data(), str.size()); save(in + "city.len", len.data(), len.size()); save(in + "city.map", out.data(), out.size() * 4); save(in + "city.at", at.data(), at.size() * 4);
}
