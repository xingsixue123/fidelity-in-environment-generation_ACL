// Exact (saturating) counter of single-loop solutions of a Slitherlink / "Number Loop" puzzle.
// Frontier ("plug") DP over the (R+1)x(C+1) lattice vertices in row-major order.
//   * every vertex has degree 0 or 2, the selected edges form exactly one non-empty cycle;
//   * a clue cell with digit d has exactly d selected sides; clue < 0 means "no clue".
// State (64-bit key):
//   bits 2k..2k+1 (k = 0..C)  : vertical plug at column k (0 none, 1 '(' , 2 ')')
//   bits 2(C+1)..             : horizontal plug entering the current vertex from the left
//   bits 2(C+2)+j (j<C)       : "bottom edge required" bit of the pending clue cell in column j
//   bit  2(C+2)+C             : loop already closed (no more edges allowed)
// Counts saturate at CAP so the result is min(true count, CAP).
#pragma once
#include <cstdint>
#include <cstring>
#include <vector>

namespace slither {

static const uint8_t CAP = 7;

struct Table {
    std::vector<uint64_t> key;
    std::vector<uint8_t> val;
    std::vector<uint32_t> used;
    size_t mask = 0;
    void init(size_t cap) {
        size_t c = 1;
        while (c < cap * 2) c <<= 1;
        key.assign(c, 0);
        val.assign(c, 0);
        used.clear();
        mask = c - 1;
    }
    void clear() {
        for (uint32_t i : used) val[i] = 0;
        used.clear();
    }
    size_t size() const { return used.size(); }
    // val == 0 marks an empty slot (counts are always >= 1 when stored)
    inline void add(uint64_t k, uint8_t v) {
        uint64_t h = k * 0x9E3779B97F4A7C15ULL;
        size_t i = (size_t)(h >> 20) & mask;
        for (;;) {
            if (val[i] == 0) {
                key[i] = k;
                val[i] = v > CAP ? CAP : v;
                used.push_back((uint32_t)i);
                return;
            }
            if (key[i] == k) {
                unsigned s = (unsigned)val[i] + v;
                val[i] = (uint8_t)(s > CAP ? CAP : s);
                return;
            }
            i = (i + 1) & mask;
        }
    }
    bool need_grow() const { return used.size() * 2 > mask; }
    void grow() {
        std::vector<uint64_t> k2 = key;
        std::vector<uint8_t> v2 = val;
        std::vector<uint32_t> u2 = used;
        init((mask + 1));  // doubles capacity (init uses cap*2)
        for (uint32_t i : u2) add(k2[i], v2[i]);
    }
};

// clue[i*C + j] in {-1, 0..4}. Returns min(#solutions, CAP). maxStates: abort guard (returns -1 if exceeded).
inline int count_solutions(int R, int C, const std::vector<int>& clue, size_t maxStates = 60000000) {
    const int LP = 2 * (C + 1);       // left plug shift
    const int RB = 2 * (C + 2);       // first req bit
    const int CL = RB + C;            // closed flag bit
    Table cur, nxt;
    cur.init(1 << 16);
    nxt.init(1 << 16);
    cur.add(0, 1);
    uint64_t PLUGMASK = 0;
    for (int k = 0; k <= C + 1; k++) PLUGMASK |= 3ULL << (2 * k);  // all vertical plugs + left plug
    for (int r = 0; r <= R; r++) {
        for (int c = 0; c <= C; c++) {
            nxt.clear();
            const bool hasRight = c < C, hasDown = r < R;
            const int clueAbove = (r >= 1 && c < C) ? clue[(r - 1) * C + c] : -1;  // cell completed by h(r,c)
            const int clueLeft = (r < R && c >= 1) ? clue[r * C + c - 1] : -1;     // cell whose 3 sides are known now
            for (uint32_t idx : cur.used) {
                uint64_t s = cur.key[idx];
                uint8_t cnt = cur.val[idx];
                int up = (int)((s >> (2 * c)) & 3);
                int left = (int)((s >> LP) & 3);
                bool closed = (s >> CL) & 1;
                int reqAbove = (int)((s >> (RB + c)) & 1);
                for (int right = 0; right <= (hasRight ? 1 : 0); right++) {
                    for (int down = 0; down <= (hasDown ? 1 : 0); down++) {
                        int deg = (up != 0) + (left != 0) + right + down;
                        if (deg != 0 && deg != 2) continue;
                        if (closed && (right || down)) continue;
                        // clue of the cell above-right (its bottom edge is h(r,c) = right)
                        if (clueAbove >= 0 && right != reqAbove) continue;
                        // clue of the cell to the lower-left: top = left plug, left = plug[c-1], right = down
                        int newReq = 0;
                        if (clueLeft >= 0) {
                            int lc = (int)((s >> (2 * (c - 1))) & 3);
                            int need = clueLeft - (left != 0) - (lc != 0) - down;
                            if (need < 0 || need > 1) continue;
                            newReq = need;
                        }
                        // ---- connectivity (bit operations on the column-indexed plug encoding) ----
                        // ordering used for bracket matching: plug[0..c-1], left, plug[c..C]
                        uint64_t ns = s & ~(3ULL << (2 * c)) & ~(3ULL << LP);
                        bool newClosed = closed;
                        uint64_t nd = 0, nr = 0;  // new down plug (column c), new left plug
                        if (!up && !left) {
                            if (right && down) { nd = 1; nr = 2; }
                        } else if (up && left) {
                            if (left == 1 && up == 2) {
                                // adjacent '(' ')' match each other: closing a loop; it must be the only path
                                if (ns & PLUGMASK) continue;
                                newClosed = true;
                            } else if (left == 1 && up == 1) {
                                // the match of up (scanning right) becomes '('
                                int depth = 1, k;
                                for (k = c + 1; k <= C; k++) {
                                    int v = (int)((s >> (2 * k)) & 3);
                                    if (v == 1) depth++;
                                    else if (v == 2 && --depth == 0) break;
                                }
                                ns = (ns & ~(3ULL << (2 * k))) | (1ULL << (2 * k));
                            } else if (left == 2 && up == 2) {
                                // the match of left (scanning left) becomes ')'
                                int depth = 1, k;
                                for (k = c - 1; k >= 0; k--) {
                                    int v = (int)((s >> (2 * k)) & 3);
                                    if (v == 2) depth++;
                                    else if (v == 1 && --depth == 0) break;
                                }
                                ns = (ns & ~(3ULL << (2 * k))) | (2ULL << (2 * k));
                            }
                            // left == 2 && up == 1: the two paths just join
                        } else {
                            uint64_t t = (uint64_t)(up ? up : left);
                            if (right) nr = t; else nd = t;
                        }
                        ns |= nd << (2 * c);
                        ns |= nr << LP;
                        // req bits: clear column c (consumed) and column c-1, then set column c-1 if required
                        if (c < C) ns &= ~(1ULL << (RB + c));
                        if (c >= 1) {
                            ns &= ~(1ULL << (RB + c - 1));
                            if (clueLeft >= 0 && newReq) ns |= 1ULL << (RB + c - 1);
                        }
                        if (newClosed) ns |= 1ULL << CL;
                        nxt.add(ns, cnt);
                        if (nxt.need_grow()) nxt.grow();
                    }
                }
            }
            if (nxt.size() > maxStates) return -1;
            std::swap(cur, nxt);
        }
    }
    unsigned total = 0;
    for (uint32_t idx : cur.used) {
        uint64_t s = cur.key[idx];
        if ((s >> CL) & 1) {
            total += cur.val[idx];
            if (total > CAP) total = CAP;
        }
    }
    return (int)total;
}

}  // namespace slither
