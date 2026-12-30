// Exact counting (saturated at `cap`) of single-loop solutions of a slitherlink-style puzzle on an
// R x C face grid, via a frontier ("plug") DP over the (R+1) x (C+1) lattice points with bracket
// encoding of path connectivity. clue[r][c] = -1 for blank faces, otherwise 0..4.
#pragma once
#include <bits/stdc++.h>

namespace loopcount {

struct HashMap {  // open addressing uint64 key -> uint32 saturated count
    std::vector<uint64_t> keys; std::vector<uint32_t> vals; std::vector<char> used; size_t sz = 0, mask = 0;
    std::vector<size_t> order;
    void init(size_t cap) { size_t c = 1024; while (c < cap * 2) c <<= 1; keys.assign(c, 0); vals.assign(c, 0); used.assign(c, 0); mask = c - 1; sz = 0; order.clear(); }
    static inline uint64_t h(uint64_t x) { x ^= x >> 33; x *= 0xff51afd7ed558ccdULL; x ^= x >> 33; x *= 0xc4ceb9fe1a85ec53ULL; x ^= x >> 33; return x; }
    void add(uint64_t k, uint32_t v, uint32_t cap) {
        if ((sz + 1) * 2 > keys.size()) grow();
        size_t i = h(k) & mask;
        while (used[i]) { if (keys[i] == k) { uint64_t s = (uint64_t)vals[i] + v; vals[i] = (uint32_t)std::min<uint64_t>(s, cap); return; } i = (i + 1) & mask; }
        used[i] = 1; keys[i] = k; vals[i] = std::min(v, cap); sz++; order.push_back(i);
    }
    void grow() {
        std::vector<std::pair<uint64_t, uint32_t>> items; items.reserve(sz);
        for (size_t i : order) items.push_back({keys[i], vals[i]});
        size_t c = keys.size() * 2; keys.assign(c, 0); vals.assign(c, 0); used.assign(c, 0); mask = c - 1; sz = 0; order.clear();
        for (auto& it : items) { size_t i = h(it.first) & mask; while (used[i]) i = (i + 1) & mask; used[i] = 1; keys[i] = it.first; vals[i] = it.second; sz++; order.push_back(i); }
    }
};

// state layout: bits [0, 2*P) plugs (P = C+2 positions, 2 bits each), then C hbits, then 1 done bit.
inline uint64_t count(int R, int C, const std::vector<std::vector<int>>& clue, uint32_t cap, size_t* maxStates = nullptr) {
    const int P = C + 2;
    const int HB = 2 * P, DB = 2 * P + C;
    auto getp = [&](uint64_t s, int i) -> int { return (int)((s >> (2 * i)) & 3); };
    auto setp = [&](uint64_t s, int i, int v) -> uint64_t { s &= ~(3ULL << (2 * i)); return s | ((uint64_t)v << (2 * i)); };
    auto geth = [&](uint64_t s, int c) -> int { return (int)((s >> (HB + c)) & 1); };
    auto seth = [&](uint64_t s, int c, int v) -> uint64_t { s &= ~(1ULL << (HB + c)); return s | ((uint64_t)v << (HB + c)); };
    HashMap cur, nxt;
    cur.init(1024); cur.add(0, 1, cap);
    size_t mx = 1;
    for (int r = 0; r <= R; r++) {
        for (int c = 0; c <= C; c++) {
            nxt.init(std::max<size_t>(1024, cur.sz));
            for (size_t idx : cur.order) {
                uint64_t s = cur.keys[idx]; uint32_t cnt = cur.vals[idx];
                bool done = (s >> DB) & 1;
                int l = getp(s, c), u = getp(s, c + 1);
                auto emit = [&](uint64_t ns, int right, int down) {
                    if (right && c == C) return;
                    if (down && r == R) return;
                    // face (r-1, c) completes now
                    if (r >= 1 && c < C && clue[r - 1][c] >= 0) {
                        int k = geth(s, c) + (u != 0) + (getp(s, c + 2) != 0) + right;
                        if (k != clue[r - 1][c]) return;
                    }
                    // early pruning on partially decided faces of the current row
                    if (r < R && c < C && clue[r][c] >= 0) {          // face (r,c): top=right, left=down
                        int k = right + down, need = clue[r][c];
                        if (k > need || k + 2 < need) return;
                    }
                    if (r < R && c >= 1 && clue[r][c - 1] >= 0) {     // face (r,c-1): top, left known; right=down
                        int k = geth(s, c - 1) + (getp(s, c - 1) != 0) + down, need = clue[r][c - 1];
                        if (k > need || k + 1 < need) return;
                    }
                    if (c < C) ns = seth(ns, c, (r < R && clue[r][c] >= 0) ? right : 0);
                    if (c == C) {  // end of row: shift plugs right by one position, new left plug empty
                        uint64_t plugs = ns & ((1ULL << (2 * P)) - 1);
                        uint64_t rest = ns >> (2 * P) << (2 * P);
                        plugs = (plugs << 2) & ((1ULL << (2 * P)) - 1);
                        ns = rest | plugs;
                    }
                    nxt.add(ns, cnt, cap);
                };
                if (l == 0 && u == 0) {
                    emit(s, 0, 0);
                    if (!done) { uint64_t ns = setp(setp(s, c, 1), c + 1, 2); emit(ns, 1, 1); }
                } else if (l == 0 || u == 0) {
                    int t = l ? l : u;
                    emit(setp(setp(s, c, t), c + 1, 0), 0, 1);   // continue down
                    emit(setp(setp(s, c, 0), c + 1, t), 1, 0);   // continue right
                } else {
                    uint64_t ns = setp(setp(s, c, 0), c + 1, 0);
                    if (l == 1 && u == 1) {
                        // find match of position c+1 (scan right), turn it into '('
                        int depth = 0, j;
                        for (j = c + 1; j < P; j++) { int v = getp(s, j); if (v == 1) depth++; else if (v == 2) { depth--; if (depth == 0) break; } }
                        if (j >= P) continue;
                        ns = setp(ns, j, 1);
                        emit(ns, 0, 0);
                    } else if (l == 2 && u == 2) {
                        int depth = 0, j;
                        for (j = c; j >= 0; j--) { int v = getp(s, j); if (v == 2) depth++; else if (v == 1) { depth--; if (depth == 0) break; } }
                        if (j < 0) continue;
                        ns = setp(ns, j, 2);
                        emit(ns, 0, 0);
                    } else if (l == 2 && u == 1) {
                        emit(ns, 0, 0);
                    } else {  // l == '(' and u == ')': closes a loop
                        if ((ns & ((1ULL << (2 * P)) - 1)) != 0) continue;  // other open paths remain
                        ns |= 1ULL << DB;
                        emit(ns, 0, 0);
                    }
                }
            }
            std::swap(cur, nxt);
            mx = std::max(mx, cur.sz);
        }
    }
    if (maxStates) *maxStates = mx;
    uint64_t total = 0;
    for (size_t idx : cur.order) { uint64_t s = cur.keys[idx]; if ((s >> DB) & 1) total = std::min<uint64_t>(total + cur.vals[idx], cap); }
    return total;
}

}  // namespace loopcount
