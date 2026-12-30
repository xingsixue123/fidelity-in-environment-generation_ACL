// Count single-loop solutions of a Number Loop (Slitherlink) puzzle, capped at CAP.
// clue[i][j] in {-1 (blank), 0..3}; grid has R rows, C columns of cells (C <= 15).
// Frontier DP over the (R+1) x (C+1) lattice of grid points, bracket-encoded connectivity.
#pragma once
#include <vector>
#include <cstdint>
#include <cstring>
#include <algorithm>

struct LoopCounter {
    static const int CAP = 6;
    struct Table {
        std::vector<uint64_t> keys; std::vector<uint8_t> vals; std::vector<int32_t> slot; size_t mask = 0;
        void init(size_t expect) {
            size_t cap = 1024; while (cap < expect * 2) cap <<= 1;
            slot.assign(cap, -1); mask = cap - 1; keys.clear(); vals.clear();
        }
        static inline uint64_t h(uint64_t x) { x ^= x >> 33; x *= 0xff51afd7ed558ccdULL; x ^= x >> 33; x *= 0xc4ceb9fe1a85ec53ULL; x ^= x >> 33; return x; }
        inline void add(uint64_t k, uint8_t v) {
            if (keys.size() * 2 >= slot.size()) grow();
            size_t i = h(k) & mask;
            while (true) {
                int32_t s = slot[i];
                if (s < 0) { slot[i] = (int32_t)keys.size(); keys.push_back(k); vals.push_back(v); return; }
                if (keys[s] == k) { int t = vals[s] + v; vals[s] = (uint8_t)(t > CAP ? CAP : t); return; }
                i = (i + 1) & mask;
            }
        }
        void grow() {
            size_t cap = slot.size() * 2; slot.assign(cap, -1); mask = cap - 1;
            for (size_t s = 0; s < keys.size(); s++) { size_t i = h(keys[s]) & mask; while (slot[i] >= 0) i = (i + 1) & mask; slot[i] = (int32_t)s; }
        }
    };

    // returns min(count, CAP); maxStates reports the peak table size
    static int count(const std::vector<std::vector<int>>& clue, size_t* maxStates = nullptr) {
        const int R = clue.size(), C = clue[0].size();
        const int W = C + 1;               // lattice columns
        const int PB = 2 * (W + 1);        // plug bits
        const int MB = C;                  // memory bits (top edge of clue cell per column)
        const uint64_t PMASK = (PB >= 64) ? ~0ULL : ((1ULL << PB) - 1);
        const uint64_t CLOSED = 1ULL << (PB + MB);
        auto isClue = [&](int i, int j) { return i >= 0 && i < R && j >= 0 && j < C && clue[i][j] >= 0; };
        Table cur, nxt;
        cur.init(16); cur.add(0, 1);
        size_t peak = 1;
        for (int r = 0; r <= R; r++) {
            for (int c = 0; c <= C; c++) {
                nxt.init(cur.keys.size() * 2 + 16);
                const bool canDown = r < R, canRight = c < C;
                for (size_t s = 0; s < cur.keys.size(); s++) {
                    const uint64_t key = cur.keys[s]; const uint8_t val = cur.vals[s];
                    const uint64_t pl = key & PMASK;
                    const uint64_t mem = (key >> PB) & ((1ULL << MB) - 1);
                    const bool closed = key & CLOSED;
                    auto getp = [&](uint64_t p, int i) -> int { return (p >> (2 * i)) & 3; };
                    auto setp = [&](uint64_t p, int i, int v) -> uint64_t { return (p & ~(3ULL << (2 * i))) | ((uint64_t)v << (2 * i)); };
                    const int L = getp(pl, c), U = getp(pl, c + 1);
                    const int Lb = L ? 1 : 0, Ub = U ? 1 : 0;
                    for (int d = 0; d <= (canDown ? 1 : 0); d++) for (int rt = 0; rt <= (canRight ? 1 : 0); rt++) {
                        const int deg = Lb + Ub + d + rt;
                        if (deg != 0 && deg != 2) continue;
                        if (closed && (d || rt)) continue;
                        // ---- clue checks ----
                        // cell (r-1, c): complete now (bottom = rt, left = U, right = slot c+2, top = mem[c])
                        if (isClue(r - 1, c)) {
                            int cnt = (int)((mem >> c) & 1) + Ub + rt + (getp(pl, c + 2) ? 1 : 0);
                            if (cnt != clue[r - 1][c]) continue;
                        }
                        // cell (r, c-1): top = mem[c-1], left = slot c-1 (down plug of (r,c-1)), right = d; bottom unknown
                        if (isClue(r, c - 1)) {
                            int cnt = (int)((mem >> (c - 1)) & 1) + (getp(pl, c - 1) ? 1 : 0) + d;
                            if (cnt > clue[r][c - 1] || cnt + 1 < clue[r][c - 1]) continue;
                        }
                        // cell (r, c): top = rt, left = d
                        if (isClue(r, c)) {
                            int cnt = rt + d;
                            if (cnt > clue[r][c] || cnt + 2 < clue[r][c]) continue;
                        }
                        uint64_t nmem = mem;
                        if (c < C) { nmem &= ~(1ULL << c); if (isClue(r, c) && rt) nmem |= 1ULL << c; }
                        // ---- connectivity ----
                        uint64_t np = pl; bool nclosed = closed;
                        if (!L && !U) {
                            if (d && rt) { np = setp(np, c, 1); np = setp(np, c + 1, 2); }
                        } else if (L && U) {
                            np = setp(np, c, 0); np = setp(np, c + 1, 0);
                            if (L == 1 && U == 1) {
                                // find matching ')' of U, scanning right
                                int depth = 0, i;
                                for (i = c + 2; i <= W; i++) { int v = getp(np, i); if (v == 1) depth++; else if (v == 2) { if (depth == 0) break; depth--; } }
                                if (i > W) continue;
                                np = setp(np, i, 1);
                            } else if (L == 2 && U == 2) {
                                int depth = 0, i;
                                for (i = c - 1; i >= 0; i--) { int v = getp(np, i); if (v == 2) depth++; else if (v == 1) { if (depth == 0) break; depth--; } }
                                if (i < 0) continue;
                                np = setp(np, i, 2);
                            } else if (L == 1 && U == 2) {
                                if (np != 0) continue;  // would leave other paths open: second loop impossible
                                nclosed = true;
                            } // L==2 && U==1: simply joined
                        } else {
                            int x = L ? L : U;
                            if (d) { np = setp(np, c, x); np = setp(np, c + 1, 0); }
                            else   { np = setp(np, c, 0); np = setp(np, c + 1, x); }
                        }
                        if (c == C) {  // end of lattice row: right plug is 0; shift
                            np = (np << 2) & PMASK;
                        }
                        uint64_t nk = np | (nmem << PB) | (nclosed ? CLOSED : 0);
                        nxt.add(nk, val);
                    }
                }
                std::swap(cur, nxt);
                peak = std::max(peak, cur.keys.size());
            }
        }
        int total = 0;
        for (size_t s = 0; s < cur.keys.size(); s++) if (cur.keys[s] & CLOSED) { total += cur.vals[s]; if (total > CAP) total = CAP; }
        if (maxStates) *maxStates = peak;
        return total;
    }
};
