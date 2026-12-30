// Counting single-loop Slitherlink solutions (saturating at CAP) by a vertex-by-vertex plug DP.
// countMITM(): meet-in-the-middle at a cell row that has no clues (top pass + flipped bottom pass, joined at the cut).
#pragma once
#include <bits/stdc++.h>
using namespace std;

struct LoopCounter {
    int n, m;                 // cells
    vector<vector<int>> clue; // -1 = no clue
    static constexpr int CAP = 6;
    double cpuLimit = 1e18;   // CPU seconds allowed (aborts with -1)
    size_t stateLimit = 5000000;
    clock_t startClock = clock();

    // state layout (64 bit): bits 0..27 plugs p[0..13] (2 bits each), bits 28..39 T mask (12 bits), bit 40 prevUp, bit 41 closed
    // open-addressing hash table, 9 bytes per slot (key + saturating count), max load 0.7
    struct Table {
        vector<uint64_t> keys; vector<uint8_t> vals; size_t mask = 0, cnt = 0;
        static constexpr uint64_t EMPTY = ~0ULL;
        void init(size_t cap) {
            size_t c = 1024; while (c * 7 < cap * 10) c <<= 1;
            keys.assign(c, EMPTY); vals.assign(c, 0); mask = c - 1; cnt = 0;
        }
        void release() { vector<uint64_t>().swap(keys); vector<uint8_t>().swap(vals); mask = 0; cnt = 0; }
        static inline size_t h(uint64_t k) { k ^= k >> 33; k *= 0xff51afd7ed558ccdULL; k ^= k >> 33; return (size_t)k; }
        inline void add(uint64_t k, uint32_t v) {
            size_t i = h(k) & mask;
            while (keys[i] != EMPTY) { if (keys[i] == k) { uint32_t s = vals[i] + v; vals[i] = s > CAP ? CAP : s; return; } i = (i + 1) & mask; }
            keys[i] = k; vals[i] = v > CAP ? CAP : v; cnt++;
            if (cnt * 10 > (mask + 1) * 7) grow();
        }
        void grow() {
            vector<uint64_t> ok; vector<uint8_t> ov; ok.swap(keys); ov.swap(vals);
            size_t c = (mask + 1) * 2; keys.assign(c, EMPTY); vals.assign(c, 0); mask = c - 1; cnt = 0;
            for (size_t i = 0; i < ok.size(); i++) if (ok[i] != EMPTY) add(ok[i], ov[i]);
        }
    };

    bool timeUp() const { return (double)(clock() - startClock) / CLOCKS_PER_SEC > cpuLimit; }

    // Process vertex rows 0..lastRow of the grid given by cl (n rows of cells); result = table after the last vertex.
    // returns false on abort.
    bool pass(const vector<vector<int>>& cl, int lastRow, Table& cur) {
        int W = m + 2;
        Table nxt;
        cur.init(16);
        cur.add(0, 1);
        for (int r = 0; r <= lastRow; r++) {
            for (int c = 0; c <= m; c++) {
                nxt.init(max<size_t>(16, cur.cnt + cur.cnt / 2));
                for (size_t idx = 0; idx < cur.keys.size(); idx++) {
                    if (cur.keys[idx] == Table::EMPTY) continue;
                    uint64_t key = cur.keys[idx]; uint32_t cntv = cur.vals[idx];
                    int a = (key >> (2 * c)) & 3, b = (key >> (2 * (c + 1))) & 3;
                    uint64_t tmask = (key >> 28) & 0xFFF;
                    int prevUp = (key >> 40) & 1;
                    int closed = (key >> 41) & 1;
                    if (r >= 1 && c >= 1) {
                        int clv = cl[r - 1][c - 1];
                        if (clv >= 0) {
                            int T = (tmask >> (c - 1)) & 1;
                            if (T + prevUp + (a != 0) + (b != 0) != clv) continue;
                        }
                    }
                    uint64_t tm2 = tmask;
                    if (c >= 1) {
                        int nt = 0;
                        if (r < n && cl[r][c - 1] >= 0) nt = (a != 0);
                        tm2 = (tm2 & ~(1ULL << (c - 1))) | ((uint64_t)nt << (c - 1));
                    }
                    int newPrevUp = (b != 0);
                    uint64_t base = key & ~(0xFULL << (2 * c));
                    base = (base & ~(0xFFFULL << 28) & ~(1ULL << 40)) | (tm2 << 28) | ((uint64_t)newPrevUp << 40);
                    auto emitState = [&](uint64_t st, int downVal, int rightVal, bool isClosed) {
                        if (r < n && c < m) {
                            int clv = cl[r][c];
                            if (clv >= 0) {
                                int s = (rightVal != 0) + (downVal != 0);
                                if (s > clv || clv - s > 2) return;
                            }
                        }
                        st &= ~(0xFULL << (2 * c));
                        st |= ((uint64_t)downVal << (2 * c)) | ((uint64_t)rightVal << (2 * (c + 1)));
                        if (isClosed) st |= 1ULL << 41;
                        nxt.add(st, cntv);
                    };
                    if (closed) { emitState(base | (1ULL << 41), 0, 0, true); continue; }
                    bool canR = c < m, canD = r < n;
                    if (a == 0 && b == 0) {
                        emitState(base, 0, 0, false);
                        if (canR && canD) emitState(base, 1, 2, false);
                    } else if (a == 0 || b == 0) {
                        int v = a ? a : b;
                        if (canR) emitState(base, 0, v, false);
                        if (canD) emitState(base, v, 0, false);
                    } else {
                        uint64_t arr = key;
                        auto getp = [&](int i) { return (int)((arr >> (2 * i)) & 3); };
                        auto setp = [&](int i, int v) { arr = (arr & ~(3ULL << (2 * i))) | ((uint64_t)v << (2 * i)); };
                        bool closing = false;
                        if (a == 1 && b == 1) {
                            int depth = 0;
                            for (int i = c + 2; i < W; i++) { int v = getp(i); if (v == 1) depth++; else if (v == 2) { if (depth == 0) { setp(i, 1); break; } depth--; } }
                        } else if (a == 2 && b == 2) {
                            int depth = 0;
                            for (int i = c - 1; i >= 0; i--) { int v = getp(i); if (v == 2) depth++; else if (v == 1) { if (depth == 0) { setp(i, 2); break; } depth--; } }
                        } else if (a == 1 && b == 2) closing = true;
                        setp(c, 0); setp(c + 1, 0);
                        uint64_t plugsOnly = arr & 0xFFFFFFFULL;
                        if (closing) {
                            if (plugsOnly != 0) continue;
                            emitState(base & ~0xFFFFFFFULL, 0, 0, true);
                        } else emitState((base & ~0xFFFFFFFULL) | plugsOnly, 0, 0, false);
                    }
                }
                swap(cur, nxt);
                if (cur.cnt > stateLimit || timeUp()) return false;
            }
            if (r == lastRow) break;
            nxt.init(max<size_t>(16, cur.cnt + cur.cnt / 2));
            for (size_t idx = 0; idx < cur.keys.size(); idx++) {
                if (cur.keys[idx] == Table::EMPTY) continue;
                uint64_t key = cur.keys[idx];
                uint64_t plugs = key & 0xFFFFFFFULL;
                if ((plugs >> (2 * (m + 1))) & 3) continue;
                plugs = (plugs << 2) & 0xFFFFFFFULL;
                nxt.add((key & ~0xFFFFFFFULL & ~(1ULL << 40)) | plugs, cur.vals[idx]);
            }
            swap(cur, nxt);
        }
        return true;
    }

    // plain DP over the whole grid; returns count capped at CAP, or -1 on abort
    int count() {
        Table cur;
        if (!pass(clue, n, cur)) return -1;
        int total = 0;
        for (size_t i = 0; i < cur.keys.size(); i++) {
            if (cur.keys[i] == Table::EMPTY) continue;
            if ((cur.keys[i] & 0xFFFFFFFULL) == 0 && ((cur.keys[i] >> 41) & 1)) total += cur.vals[i];
        }
        return min(total, (int)CAP);
    }

    // meet in the middle at cell row `cut`, which must contain no clue. Returns count capped at CAP or -1 on abort.
    int countMITM(int cut) {
        for (int j = 0; j < m; j++) if (clue[cut][j] >= 0) return -2;
        Table F, B;
        if (!pass(clue, cut, F)) return -1;
        vector<vector<int>> fl(clue.rbegin(), clue.rend());
        if (!pass(fl, n - cut - 1, B)) return -1;
        // group by plug occupancy; plugs are positions 0..m
        struct S { int8_t partner[16]; uint32_t cnt; int closed; };
        auto extract = [&](Table& T, unordered_map<uint32_t, vector<S>>& out) {
            for (size_t ti = 0; ti < T.keys.size(); ti++) {
                if (T.keys[ti] == Table::EMPTY) continue;
                uint64_t key = T.keys[ti];
                if ((key >> (2 * (m + 1))) & 3) continue;
                S s; memset(s.partner, -1, sizeof s.partner); s.cnt = T.vals[ti]; s.closed = (key >> 41) & 1;
                uint32_t occ = 0; int st[16], sp = 0; bool bad = false;
                for (int i = 0; i <= m; i++) {
                    int v = (key >> (2 * i)) & 3;
                    if (v) occ |= 1u << i;
                    if (v == 1) st[sp++] = i;
                    else if (v == 2) { if (!sp) { bad = true; break; } int j = st[--sp]; s.partner[i] = j; s.partner[j] = i; }
                }
                if (bad || sp) continue;
                out[occ].push_back(s);
            }
        };
        unordered_map<uint32_t, vector<S>> fm, bm;
        extract(F, fm); extract(B, bm); F.release(); B.release();
        long long total = 0;
        for (auto& kv : fm) {
            uint32_t occ = kv.first;
            auto it = bm.find(occ);
            if (it == bm.end()) continue;
            for (const S& f : kv.second) for (const S& b : it->second) {
                if (occ == 0) {
                    // f,b have no open plugs: exactly one of them holds the closed loop, the other is empty
                    if (f.closed + b.closed == 1) total += (long long)f.cnt * b.cnt;
                } else {
                    if (f.closed || b.closed) continue;
                    // single cycle through all plugs: alternate top / bottom pairing
                    int start = __builtin_ctz(occ), cur2 = start, steps = 0, np = __builtin_popcount(occ);
                    bool top = true;
                    do { cur2 = top ? f.partner[cur2] : b.partner[cur2]; top = !top; steps++; } while (!(cur2 == start && top) && steps <= 2 * np + 2);
                    if (steps == np) total += (long long)f.cnt * b.cnt;
                }
                if (total > 1000000) total = 1000000;
            }
        }
        return (int)min<long long>(total, CAP);
    }
};
