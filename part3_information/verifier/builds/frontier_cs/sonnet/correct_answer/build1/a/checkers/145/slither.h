// Frontier (plug) DP counting Slitherlink ("Number Loop") solutions, saturating at `cap`.
// Grid of R x C cells, clue[r][c] in {-1 (blank),0..3}. Vertices (R+1)x(C+1), processed in row-major order.
#pragma once
#include <bits/stdc++.h>

struct SlitherCounter {
    struct Map {  // open addressing hash map uint64 -> uint8
        std::vector<unsigned long long> keys;
        std::vector<unsigned char> vals;
        std::vector<unsigned char> used;
        size_t mask = 0, cnt = 0;
        void init(size_t cap2) { keys.assign(cap2, 0); vals.assign(cap2, 0); used.assign(cap2, 0); mask = cap2 - 1; cnt = 0; }
        void clear() { std::fill(used.begin(), used.end(), 0); cnt = 0; }
        static inline unsigned long long hsh(unsigned long long x) { x ^= x >> 33; x *= 0xff51afd7ed558ccdULL; x ^= x >> 33; x *= 0xc4ceb9fe1a85ec53ULL; x ^= x >> 33; return x; }
        void grow() {
            std::vector<unsigned long long> ok = std::move(keys); std::vector<unsigned char> ov = std::move(vals), ou = std::move(used);
            size_t ncap = (mask + 1) * 2;
            keys.assign(ncap, 0); vals.assign(ncap, 0); used.assign(ncap, 0); mask = ncap - 1; cnt = 0;
            for (size_t i = 0; i < ok.size(); i++) if (ou[i]) add(ok[i], ov[i], 255);
        }
        void add(unsigned long long k, unsigned v, unsigned cap) {
            if ((cnt + 1) * 2 > mask + 1) grow();
            size_t i = hsh(k) & mask;
            while (used[i]) {
                if (keys[i] == k) { unsigned s = vals[i] + v; vals[i] = (unsigned char)std::min<unsigned>(s, cap); return; }
                i = (i + 1) & mask;
            }
            used[i] = 1; keys[i] = k; vals[i] = (unsigned char)std::min<unsigned>(v, cap); cnt++;
        }
    };

    // returns min(#solutions, cap); cap <= 200
    // returns -1 when the number of live states exceeds stateLimit (memory / time guard)
    static int count(int R, int C, const std::vector<std::vector<int>>& clue, int cap, size_t* maxStates = nullptr, size_t stateLimit = ~(size_t)0) {
        const int NP = C + 2;                 // plug positions
        const int CB = 2 * NP;                // bit offset of the counts
        const int DONE = CB + 2 * C;          // bit of done flag
        auto getP = [&](unsigned long long s, int i) { return (int)((s >> (2 * i)) & 3); };
        Map cur, nxt; cur.init(1 << 12); nxt.init(1 << 12);
        cur.add(0ULL, 1, cap);
        size_t mx = 0;
        for (int r = 0; r <= R; r++) {
            for (int j = 0; j <= C; j++) {
                nxt.clear();
                for (size_t idx = 0; idx <= cur.mask; idx++) {
                    if (!cur.used[idx]) continue;
                    unsigned long long s = cur.keys[idx];
                    unsigned v = cur.vals[idx];
                    bool done = (s >> DONE) & 1;
                    int Lp = getP(s, j), Up = getP(s, j + 1);
                    unsigned long long base = s & ~(15ULL << (2 * j));  // clear positions j, j+1
                    for (int D = 0; D <= 1; D++) {
                        if (D && r == R) continue;
                        for (int Rr = 0; Rr <= 1; Rr++) {
                            if (Rr && j == C) continue;
                            int deg = (Lp > 0) + (Up > 0) + D + Rr;
                            if (deg != 0 && deg != 2) continue;
                            if (done && (D || Rr)) continue;
                            unsigned long long ns = base;
                            bool ok = true;
                            if (Lp == 0 && Up == 0) {
                                if (D && Rr) { ns |= (1ULL << (2 * j)) | (2ULL << (2 * (j + 1))); }
                            } else if (Lp == 0 || Up == 0) {
                                int t = Lp ? Lp : Up;
                                if (D) ns |= (unsigned long long)t << (2 * j);
                                else ns |= (unsigned long long)t << (2 * (j + 1));
                            } else {
                                // both present, D = Rr = 0
                                if (Lp == 1 && Up == 1) {
                                    int depth = 1, k = j + 2;
                                    for (; k < NP; k++) { int q = getP(s, k); if (q == 1) depth++; else if (q == 2) { if (--depth == 0) break; } }
                                    ns = (ns & ~(3ULL << (2 * k))) | (1ULL << (2 * k));
                                } else if (Lp == 2 && Up == 2) {
                                    int depth = 1, k = j - 1;
                                    for (; k >= 0; k--) { int q = getP(s, k); if (q == 2) depth++; else if (q == 1) { if (--depth == 0) break; } }
                                    ns = (ns & ~(3ULL << (2 * k))) | (2ULL << (2 * k));
                                } else if (Lp == 2 && Up == 1) {
                                    // nothing
                                } else {
                                    // (1,2): closes the loop; no other plug may remain
                                    if ((base & ((1ULL << CB) - 1)) != 0) ok = false;
                                    else ns |= (1ULL << DONE);
                                }
                            }
                            if (!ok) continue;
                            // clue bookkeeping
                            if (r >= 1 && j < C && clue[r - 1][j] >= 0) {
                                int cc = (int)((s >> (CB + 2 * j)) & 3);
                                if (cc + Rr != clue[r - 1][j]) continue;
                            }
                            // reset counter of column j (cell (r-1,j) finished)
                            if (j < C) ns &= ~(3ULL << (CB + 2 * j));
                            if (r < R && j < C && clue[r][j] >= 0) {
                                int cc = Rr + D, k = clue[r][j];
                                if (cc > k || cc + 2 < k) continue;
                                ns |= (unsigned long long)cc << (CB + 2 * j);
                            }
                            if (r < R && j >= 1 && clue[r][j - 1] >= 0) {
                                int cc = (int)((ns >> (CB + 2 * (j - 1))) & 3) + D, k = clue[r][j - 1];
                                if (cc > k || cc + 1 < k) continue;
                                ns = (ns & ~(3ULL << (CB + 2 * (j - 1)))) | ((unsigned long long)cc << (CB + 2 * (j - 1)));
                            }
                            nxt.add(ns, v, cap);
                        }
                    }
                }
                std::swap(cur, nxt);
                mx = std::max(mx, cur.cnt);
                if (cur.cnt > stateLimit) return -1;
            }
            // end of row: shift plugs by one position (index 0 becomes empty); counts and done flag untouched
            nxt.clear();
            for (size_t idx = 0; idx <= cur.mask; idx++) {
                if (!cur.used[idx]) continue;
                unsigned long long s = cur.keys[idx];
                unsigned long long plugs = s & ((1ULL << CB) - 1), rest = s & ~((1ULL << CB) - 1);
                if (r == R) { nxt.add(s, cur.vals[idx], cap); continue; }
                // the last plug position (C+1) must be empty, which is guaranteed (no edge leaves column C to the right)
                plugs = (plugs << 2) & ((1ULL << CB) - 1);
                nxt.add(plugs | rest, cur.vals[idx], cap);
            }
            std::swap(cur, nxt);
        }
        if (maxStates) *maxStates = mx;
        int total = 0;
        for (size_t idx = 0; idx <= cur.mask; idx++) {
            if (!cur.used[idx]) continue;
            unsigned long long s = cur.keys[idx];
            if (((s >> DONE) & 1) && (s & ((1ULL << CB) - 1)) == 0) total += cur.vals[idx];
        }
        return std::min(total, cap);
    }
};
