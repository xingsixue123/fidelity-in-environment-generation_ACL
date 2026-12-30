// Exact (capped) counter for Slitherlink / "Number Loop" solutions via frontier (plug) DP over grid vertices.
// Cells R x C, clue[i][j] in {-1 (none),0,1,2,3}.  count() returns min(cap, #single-loop solutions),
// or -1 if the state budget / time budget was exceeded.
#pragma once
#include <bits/stdc++.h>
using namespace std;
typedef unsigned long long u64;

struct SlitherCounter {
    int R, C;                       // cells
    vector<vector<int>> clue;
    int cap;                        // <= 255
    int Wv, Hv;                     // vertices
    size_t maxStates = 0;
    size_t stateBudget = (size_t)1 << 62;
    double timeBudget = 1e18;       // seconds of CPU

    struct Table {
        vector<u64> keys;
        vector<uint8_t> vals;
        size_t mask = 0, cnt = 0;
        static constexpr u64 EMPTY = ~0ULL;
        void init(size_t cap2) {
            size_t sz = 16;
            while (sz < cap2) sz <<= 1;
            keys.assign(sz, EMPTY);
            vals.assign(sz, 0);
            mask = sz - 1;
            cnt = 0;
        }
        static inline size_t hsh(u64 k) {
            k ^= k >> 33; k *= 0xff51afd7ed558ccdULL; k ^= k >> 33; k *= 0xc4ceb9fe1a85ec53ULL; k ^= k >> 33;
            return (size_t)k;
        }
        void grow(int capv) {
            vector<u64> ok = std::move(keys);
            vector<uint8_t> ov = std::move(vals);
            init(ok.size() * 2);
            for (size_t i = 0; i < ok.size(); i++)
                if (ok[i] != EMPTY) put(ok[i], ov[i], capv);
        }
        inline void put(u64 k, int v, int capv) {
            if ((cnt + 1) * 2 > keys.size()) grow(capv);
            size_t h = hsh(k) & mask;
            while (true) {
                if (keys[h] == EMPTY) { keys[h] = k; vals[h] = (uint8_t)min(v, capv); cnt++; return; }
                if (keys[h] == k) { vals[h] = (uint8_t)min((int)vals[h] + v, capv); return; }
                h = (h + 1) & mask;
            }
        }
        void release() { vector<u64>().swap(keys); vector<uint8_t>().swap(vals); cnt = 0; }
    };

    SlitherCounter(int R_, int C_, const vector<vector<int>>& cl, int cap_) : R(R_), C(C_), clue(cl), cap(cap_) {
        Wv = C + 1; Hv = R + 1;
    }

    long long count() {
        const int NP = Wv + 1;                 // number of plug positions
        const int FB = 2 * NP;                 // forced-bit base (bit FB+col)
        const int DB = FB + C;                 // done flag bit
        const u64 PM = (1ULL << (2 * NP)) - 1;
        clock_t t0 = clock();
        Table cur, nxt;
        cur.init(16);
        cur.put(0, 1, cap);
        for (int i = 0; i < Hv; i++) {
            for (int j = 0; j < Wv; j++) {
                nxt.init(max<size_t>(16, cur.cnt * 2));
                const bool canR = j < Wv - 1, canD = i < Hv - 1;
                const bool c3 = (i >= 1 && j < C && clue[i - 1][j] >= 0);   // consume forced bit of column j
                const bool c2 = (j >= 1 && i < R && clue[i][j - 1] >= 0);   // produce forced bit of column j-1
                const int cl2 = c2 ? clue[i][j - 1] : 0;
                const u64 clearAB = ~(3ULL << (2 * j)) & ~(3ULL << (2 * (j + 1)));
                for (size_t idx = 0; idx < cur.keys.size(); idx++) {
                    u64 key = cur.keys[idx];
                    if (key == Table::EMPTY) continue;
                    int val = cur.vals[idx];
                    const bool done = (key >> DB) & 1;
                    const int a = (key >> (2 * j)) & 3, b = (key >> (2 * (j + 1))) & 3;
                    const u64 base = key & clearAB;
                    // option: r, d, new plugs at (j, j+1), partner position to rewrite (-1 none) and its new value, closes
                    struct Opt { int r, d; int pj, pj1; int q, qv; bool closes; };
                    Opt opts[2];
                    int no = 0;
                    if (done) {
                        opts[no++] = {0, 0, 0, 0, -1, 0, false};
                    } else if (a == 0 && b == 0) {
                        opts[no++] = {0, 0, 0, 0, -1, 0, false};
                        if (canR && canD) opts[no++] = {1, 1, 1, 2, -1, 0, false};
                    } else if (a == 0 || b == 0) {
                        int c = a ? a : b;
                        if (canD) opts[no++] = {0, 1, c, 0, -1, 0, false};
                        if (canR) opts[no++] = {1, 0, 0, c, -1, 0, false};
                    } else if (a == 1 && b == 1) {
                        int depth = 0, q = -1;
                        for (int p = j + 2; p < NP; p++) {
                            int v = (key >> (2 * p)) & 3;
                            if (v == 1) depth++;
                            else if (v == 2) { if (depth == 0) { q = p; break; } depth--; }
                        }
                        if (q >= 0) opts[no++] = {0, 0, 0, 0, q, 1, false};
                    } else if (a == 2 && b == 2) {
                        int depth = 0, q = -1;
                        for (int p = j - 1; p >= 0; p--) {
                            int v = (key >> (2 * p)) & 3;
                            if (v == 2) depth++;
                            else if (v == 1) { if (depth == 0) { q = p; break; } depth--; }
                        }
                        if (q >= 0) opts[no++] = {0, 0, 0, 0, q, 2, false};
                    } else if (a == 2 && b == 1) {
                        opts[no++] = {0, 0, 0, 0, -1, 0, false};
                    } else {  // a==1, b==2: closes the loop; allowed only if nothing else is open
                        if ((key & PM & clearAB) == 0) opts[no++] = {0, 0, 0, 0, -1, 0, true};
                    }
                    for (int o = 0; o < no; o++) {
                        const Opt& op = opts[o];
                        u64 nk = base | ((u64)op.pj << (2 * j)) | ((u64)op.pj1 << (2 * (j + 1)));
                        if (op.q >= 0) nk = (nk & ~(3ULL << (2 * op.q))) | ((u64)op.qv << (2 * op.q));
                        if (c3) {
                            int need = (key >> (FB + j)) & 1;
                            if (op.r != need) continue;
                            nk &= ~(1ULL << (FB + j));
                        }
                        if (c2) {
                            int top = a != 0, left = ((key >> (2 * (j - 1))) & 3) != 0;
                            int need = cl2 - (top + left + op.d);
                            if (need < 0 || need > 1) continue;
                            if (need) nk |= 1ULL << (FB + j - 1);
                            else nk &= ~(1ULL << (FB + j - 1));
                        }
                        if (op.closes) nk |= 1ULL << DB;
                        nxt.put(nk, val, cap);
                    }
                }
                maxStates = max(maxStates, nxt.cnt);
                if (nxt.cnt > stateBudget) return -1;
                if ((double)(clock() - t0) / CLOCKS_PER_SEC > timeBudget) return -1;
                swap(cur, nxt);
                nxt.release();
            }
            if (i + 1 < Hv) {   // shift plugs to the next row layout
                nxt.init(max<size_t>(16, cur.cnt * 2));
                for (size_t idx = 0; idx < cur.keys.size(); idx++) {
                    u64 key = cur.keys[idx];
                    if (key == Table::EMPTY) continue;
                    u64 plugs = key & PM, rest = key & ~PM;
                    plugs = (plugs << 2) & PM;
                    nxt.put(rest | plugs, cur.vals[idx], cap);
                }
                swap(cur, nxt);
                nxt.release();
            }
        }
        long long total = 0;
        for (size_t idx = 0; idx < cur.keys.size(); idx++)
            if (cur.keys[idx] == (1ULL << DB)) total = min<long long>(cap, total + cur.vals[idx]);
        return total;
    }
};
