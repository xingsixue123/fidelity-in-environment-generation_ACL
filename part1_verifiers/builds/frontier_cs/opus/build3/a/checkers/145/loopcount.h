// Counting single-loop (Slitherlink / "Number Loop") solutions with a frontier DP.
// countLoops(R, C, clue) returns min(number of solutions, CAP).
// clue[i][j] = -1 for blank cells, else 0..4.   Requires C <= 12, R <= 12.
//
// Vertices (r,c), 0<=r<=R, 0<=c<=C, are processed in row-major order.  The frontier
// is C+2 plug positions, each 0 (no edge), 1 '(' (left end of an open path) or
// 2 ')' (right end).  While processing vertex c of a row, position c is the plug
// coming from the left and position c+1 the plug coming from above.  Paths never
// cross, so the bracket string determines the pairing (canonical form).
// Clue bookkeeping: when vertex (r,c) is processed, cell (r,c-1) knows its top,
// left and right edges; the number of bottom edges it still needs (must be 0/1)
// is stored as a bit and enforced when that bottom edge is decided at vertex
// (r+1,c-1).  A "closed" flag records that the single loop has been closed;
// afterwards no edge may be used.
#pragma once
#include <cstdint>
#include <cstring>
#include <vector>

namespace loopcount {

static const int CAP = 6;

// open-addressing table; each slot stores (key << 3) | count, EMPTY = ~0
struct Table {
    std::vector<uint64_t> a;
    uint64_t mask = 0;
    size_t n = 0;
    static constexpr uint64_t EMPTY = ~0ULL;
    void init(size_t expect) {
        size_t sz = 1024;
        while (sz < expect * 2) sz <<= 1;
        a.assign(sz, EMPTY);
        mask = sz - 1;
        n = 0;
    }
    static inline uint64_t h(uint64_t x) {
        x ^= x >> 31; x *= 0x9E3779B97F4A7C15ULL; x ^= x >> 29;
        return x;
    }
    inline void add(uint64_t key, unsigned cnt) {
        uint64_t i = h(key) & mask;
        for (;;) {
            uint64_t v = a[i];
            if (v == EMPTY) {
                a[i] = (key << 3) | cnt;
                if (++n * 2 > a.size()) grow();
                return;
            }
            if ((v >> 3) == key) {
                unsigned s = (unsigned)(v & 7) + cnt;
                if (s > (unsigned)CAP) s = CAP;
                a[i] = (key << 3) | s;
                return;
            }
            i = (i + 1) & mask;
        }
    }
    void grow() {
        std::vector<uint64_t> old;
        old.swap(a);
        a.assign(old.size() * 2, EMPTY);
        mask = a.size() - 1;
        n = 0;
        for (uint64_t v : old)
            if (v != EMPTY) {
                uint64_t key = v >> 3;
                uint64_t i = h(key) & mask;
                while (a[i] != EMPTY) i = (i + 1) & mask;
                a[i] = v;
                n++;
            }
    }
};

// key layout: plug position p at bits 2p..2p+1 (p = 0..C+1 <= 13 -> bits 0..27),
// need bits at 28..39 (column j -> bit 28+j), closed flag at bit 40.
static const int NEED_SHIFT = 28;
static const int CLOSED_BIT = 40;

static inline int plug(uint64_t k, int p) { return (int)((k >> (2 * p)) & 3); }
static inline uint64_t setPlug(uint64_t k, int p, int v) {
    return (k & ~(3ULL << (2 * p))) | ((uint64_t)v << (2 * p));
}
// position of the ')' matching the '(' at p
static inline int matchRight(uint64_t k, int p, int P) {
    int depth = 0;
    for (int q = p; q < P; q++) {
        int v = plug(k, q);
        if (v == 1) depth++;
        else if (v == 2) { if (--depth == 0) return q; }
    }
    return -1;
}
// position of the '(' matching the ')' at p
static inline int matchLeft(uint64_t k, int p) {
    int depth = 0;
    for (int q = p; q >= 0; q--) {
        int v = plug(k, q);
        if (v == 2) depth++;
        else if (v == 1) { if (--depth == 0) return q; }
    }
    return -1;
}

static int countLoops(int R, int C, const std::vector<std::vector<int>>& clue, size_t* maxStates = nullptr) {
    const int P = C + 2;  // plug positions
    const uint64_t plugMask = (P >= 32) ? ~0ULL : ((1ULL << (2 * P)) - 1);
    Table cur, nxt;
    cur.init(16);
    cur.add(0, 1);
    size_t peak = 1;
    for (int r = 0; r <= R; r++) {
        if (r > 0) {
            // shift: positions 0..C were the down plugs, C+1 is the (empty) left plug
            nxt.init(cur.n + 16);
            for (uint64_t v : cur.a)
                if (v != Table::EMPTY) {
                    uint64_t key = v >> 3;
                    uint64_t pl = key & plugMask;
                    uint64_t rest = key & ~plugMask;
                    nxt.add(rest | ((pl << 2) & plugMask), (unsigned)(v & 7));
                }
            std::swap(cur, nxt);
        }
        for (int c = 0; c <= C; c++) {
            nxt.init(cur.n + 16);
            const bool checkA = (r >= 1 && c < C && clue[r - 1][c] >= 0);  // cell (r-1,c): bottom = right
            const int clueB = (c >= 1 && r < R) ? clue[r][c - 1] : -1;     // cell (r,c-1)
            const int maxRight = c < C ? 1 : 0, maxDown = r < R ? 1 : 0;
            const uint64_t otherMask = plugMask & ~(15ULL << (2 * c));
            for (uint64_t v : cur.a) {
                if (v == Table::EMPTY) continue;
                const uint64_t key = v >> 3;
                const unsigned cnt = (unsigned)(v & 7);
                const int lf = plug(key, c), up = plug(key, c + 1);
                const bool closed = (key >> CLOSED_BIT) & 1;
                uint64_t base = key & ~(15ULL << (2 * c));  // clear positions c, c+1
                // need bit for column c is consumed here
                const int needA = (int)((key >> (NEED_SHIFT + c)) & 1);
                if (c < C) base &= ~(1ULL << (NEED_SHIFT + c));
                const int leftDown = plug(key, c - 1 >= 0 ? c - 1 : 0) != 0 && c >= 1;  // V(r,c-1)
                for (int right = 0; right <= maxRight; right++) {
                    if (checkA && right != needA) continue;
                    for (int down = 0; down <= maxDown; down++) {
                        const int deg = (lf != 0) + (up != 0) + right + down;
                        if (deg != 0 && deg != 2) continue;
                        if (closed && deg != 0) continue;
                        uint64_t nk = base;
                        if (lf == 0 && up == 0) {
                            if (right) { nk = setPlug(nk, c, 1); nk = setPlug(nk, c + 1, 2); }
                        } else if (lf != 0 && up != 0) {
                            if (lf == 1 && up == 2) {
                                // closes the loop: no other plug may exist
                                if (key & otherMask) continue;
                                nk |= 1ULL << CLOSED_BIT;
                            } else if (lf == 1 && up == 1) {
                                int q = matchRight(key, c + 1, P);
                                nk = setPlug(nk, q, 1);
                            } else if (lf == 2 && up == 2) {
                                int q = matchLeft(key, c);
                                nk = setPlug(nk, q, 2);
                            }
                            // lf==2 && up==1: just join, nothing else changes
                        } else {
                            const int b = lf ? lf : up;
                            if (down) nk = setPlug(nk, c, b);
                            else nk = setPlug(nk, c + 1, b);
                        }
                        if (clueB >= 0) {
                            const int partial = (lf != 0) + leftDown + down;
                            const int rem = clueB - partial;
                            if (rem < 0 || rem > 1) continue;
                            nk = (nk & ~(1ULL << (NEED_SHIFT + c - 1))) | ((uint64_t)rem << (NEED_SHIFT + c - 1));
                        }
                        nxt.add(nk, cnt);
                    }
                }
            }
            std::swap(cur, nxt);
            if (cur.n > peak) peak = cur.n;
        }
    }
    int total = 0;
    for (uint64_t v : cur.a)
        if (v != Table::EMPTY && (((v >> 3) >> CLOSED_BIT) & 1)) {
            total += (int)(v & 7);
            if (total > CAP) total = CAP;
        }
    if (maxStates) *maxStates = peak;
    return total;
}

}  // namespace loopcount
