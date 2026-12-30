// Exact (saturating) counting of Number-Loop solutions with a plug / frontier DP.
// Grid: N x N cells, (N+1) x (N+1) lattice vertices. clue[i][j] = -1 (blank) or 0..3.
// A solution = a set of lattice edges such that every vertex has degree 0 or 2,
// the selected edges form exactly ONE non-empty cycle, and every clue cell (i,j) with
// digit d has exactly d of its four sides selected.
// Returns min(#solutions, cap).
#pragma once
#include <bits/stdc++.h>

namespace nl {

typedef unsigned long long u64;

static inline int getSlot(u64 k, int s) { return (int)((k >> (2 * s)) & 3ULL); }
static inline u64 setSlot(u64 k, int s, int v) {
    return (k & ~(3ULL << (2 * s))) | ((u64)v << (2 * s));
}

// open addressing hash map u64 -> saturating count. Each entry is ONE u64:
// low 48 bits = state key (uses < 48 bits), high 16 bits = count (so cap must be <= 30000).
static const u64 EMPTYW = ~0ULL;
static const u64 KEYMASK = (1ULL << 48) - 1;
struct FlatMap {
    std::vector<u64> e;
    size_t mask = 0, n = 0;
    FlatMap() { init(1 << 10); }
    void init(size_t cap) {
        e.assign(cap, EMPTYW);
        mask = cap - 1;
        n = 0;
    }
    void reset(size_t expected) {
        size_t cap = 1 << 10;
        while (cap * 2 < expected * 3) cap <<= 1;
        init(cap);
    }
    static inline u64 hsh(u64 x) {
        x ^= x >> 33;
        x *= 0xff51afd7ed558ccdULL;
        x ^= x >> 29;
        return x;
    }
    void grow() {
        std::vector<u64> old;
        old.swap(e);
        init((mask + 1) * 2);
        for (u64 w : old)
            if (w != EMPTYW) add(w & KEYMASK, (long long)(w >> 48), 60000);
    }
    // buffered insertion with prefetch (hides cache-miss latency)
    static const int BUFN = 32;
    u64 bk[BUFN];
    long long bv[BUFN];
    int bn = 0;
    inline void addBuffered(u64 k, long long v, long long cap) {
        if ((n + BUFN + 1) * 10 > (mask + 1) * 7) {
            flush(cap);
            if ((n + BUFN + 1) * 10 > (mask + 1) * 7) grow();
        }
        __builtin_prefetch(&e[hsh(k) & mask]);
        bk[bn] = k;
        bv[bn++] = v;
        if (bn == BUFN) flush(cap);
    }
    inline void flush(long long cap) {
        for (int t = 0; t < bn; t++) add(bk[t], bv[t], cap);
        bn = 0;
    }
    inline void add(u64 k, long long v, long long cap) {
        if ((n + 1) * 10 > (mask + 1) * 7) grow();
        size_t h = hsh(k) & mask;
        for (;;) {
            u64 w = e[h];
            if (w == EMPTYW) {
                e[h] = k | ((u64)(v > cap ? cap : v) << 48);
                n++;
                return;
            }
            if ((w & KEYMASK) == k) {
                long long s = (long long)(w >> 48) + v;
                e[h] = k | ((u64)(s > cap ? cap : s) << 48);
                return;
            }
            h = (h + 1) & mask;
        }
    }
};

// maxStates (optional out) reports the largest number of live states.
// If cpuLimit (seconds of CPU time) is exceeded, returns -1 (caller decides what to assume).
static inline long long countLoops(int N, const int clue[][12], long long cap = 6,
                                   size_t* maxStates = nullptr, double cpuLimit = 1e18) {
    if (cap > 30000) cap = 30000;
    const int V = N + 1;
    const int S = V + 1;  // number of plug slots
    const int tbase = 2 * S;
    const int fbit = tbase + N;
    const u64 slotMask = (S >= 32) ? ~0ULL : ((1ULL << (2 * S)) - 1);
    FlatMap cur, nxt;
    cur.add(0, 1, cap);
    size_t mx = 1;
    for (int i = 0; i < V; i++) {
        for (int j = 0; j < V; j++) {
            if (cpuLimit < 1e17 && (double)clock() / CLOCKS_PER_SEC > cpuLimit) return -1;
            nxt.reset(cur.n * 2);
            const bool cellAbove = (i >= 1 && j <= N - 1 && clue[i - 1][j] >= 0);
            const bool cellHere = (i <= N - 1 && j <= N - 1 && clue[i][j] >= 0);
            for (const u64 w0 : cur.e) {
                if (w0 == EMPTYW) continue;
                u64 k = w0 & KEYMASK;
                long long cnt = (long long)(w0 >> 48);
                int L = getSlot(k, j), U = getSlot(k, j + 1);
                bool closed = (k >> fbit) & 1ULL;
                int topBit = (k >> (tbase + j)) & 1ULL;
                int rightEdge = (j + 2 < S) ? (getSlot(k, j + 2) != 0) : 0;
                for (int R = 0; R <= 1; R++) {
                    if (R && j >= V - 1) continue;
                    for (int D = 0; D <= 1; D++) {
                        if (D && i >= V - 1) continue;
                        int deg = (L != 0) + (U != 0) + R + D;
                        if (deg != 0 && deg != 2) continue;
                        if (closed && deg != 0) continue;
                        if (cellAbove) {
                            int s = topBit + (U != 0) + rightEdge + R;
                            if (s != clue[i - 1][j]) continue;
                        }
                        // early pruning for the clue cell (i, j-1) to the left of this vertex:
                        // its top (T), left (D at (i,j-1)) and right (D here) are now known;
                        // the bottom edge is still undecided (0 or 1 more edge).
                        if (j >= 1 && i <= N - 1 && clue[i][j - 1] >= 0) {
                            int s = (int)((k >> (tbase + j - 1)) & 1ULL) +
                                    (getSlot(k, j - 1) != 0) + D;
                            int need = clue[i][j - 1] - s;
                            if (need < 0 || need > 1) continue;
                        }
                        u64 nk = k;
                        // new T bit for column j
                        if (j < N) {
                            nk &= ~(1ULL << (tbase + j));
                            if (cellHere && R) nk |= (1ULL << (tbase + j));
                        }
                        if (deg == 0 && !R && !D) {
                            // nothing changes in slots (slot j, j+1 are 0)
                        } else if (L == 0 && U == 0) {
                            // R and D both: new component
                            nk = setSlot(nk, j, 1);
                            nk = setSlot(nk, j + 1, 2);
                        } else if (L != 0 && U != 0) {
                            // merge (R = D = 0)
                            if (L == 1 && U == 1) {
                                int depth = 0, m = -1;
                                for (int p = j + 1; p < S; p++) {
                                    int v = getSlot(k, p);
                                    if (v == 1) depth++;
                                    else if (v == 2) {
                                        depth--;
                                        if (depth == 0) { m = p; break; }
                                    }
                                }
                                if (m < 0) continue;  // cannot happen
                                nk = setSlot(nk, m, 1);
                                nk = setSlot(nk, j, 0);
                                nk = setSlot(nk, j + 1, 0);
                            } else if (L == 2 && U == 2) {
                                int depth = 0, m = -1;
                                for (int p = j; p >= 0; p--) {
                                    int v = getSlot(k, p);
                                    if (v == 2) depth++;
                                    else if (v == 1) {
                                        depth--;
                                        if (depth == 0) { m = p; break; }
                                    }
                                }
                                if (m < 0) continue;
                                nk = setSlot(nk, m, 2);
                                nk = setSlot(nk, j, 0);
                                nk = setSlot(nk, j + 1, 0);
                            } else if (L == 2 && U == 1) {
                                nk = setSlot(nk, j, 0);
                                nk = setSlot(nk, j + 1, 0);
                            } else {  // L == 1, U == 2 : closes a loop
                                u64 rest = k & slotMask;
                                rest = setSlot(rest, j, 0);
                                rest = setSlot(rest, j + 1, 0);
                                if (rest != 0) continue;  // other open paths -> invalid
                                nk = setSlot(nk, j, 0);
                                nk = setSlot(nk, j + 1, 0);
                                nk |= (1ULL << fbit);
                            }
                        } else {
                            int x = L ? L : U;
                            // exactly one incoming plug, exactly one of R/D set
                            nk = setSlot(nk, j, D ? x : 0);
                            nk = setSlot(nk, j + 1, R ? x : 0);
                        }
                        nxt.addBuffered(nk, cnt, cap);
                    }
                }
            }
            nxt.flush(cap);
            std::swap(cur, nxt);
            if (cur.n > mx) mx = cur.n;
        }
        // end of row: shift slots (slot S-1 is always 0)
        nxt.reset(cur.n);
        for (const u64 w0 : cur.e) {
            if (w0 == EMPTYW) continue;
            u64 k = w0 & KEYMASK;
            long long cnt = (long long)(w0 >> 48);
            u64 slots = k & slotMask;
            u64 rest = k & ~slotMask;
            u64 nk = rest | ((slots << 2) & slotMask);
            nxt.add(nk, cnt, cap);
        }
        std::swap(cur, nxt);
    }
    long long total = 0;
    for (const u64 w0 : cur.e) {
        if (w0 == EMPTYW) continue;
        u64 k = w0 & KEYMASK;
        if ((k >> fbit) & 1ULL) {
            total += (long long)(w0 >> 48);
            if (total > cap) total = cap;
        }
    }
    if (maxStates) *maxStates = mx;
    return total;
}

}  // namespace nl
