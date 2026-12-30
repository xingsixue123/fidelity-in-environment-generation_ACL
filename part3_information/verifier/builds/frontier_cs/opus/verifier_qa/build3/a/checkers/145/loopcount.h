// Counts single-loop solutions of a Number Loop (Slitherlink) puzzle, saturating at `cap`.
// Frontier ("plug") DP over the (H+1) x (W+1) lattice vertices in row-major order.
// State: plug of every frontier slot (0 none, 1 '(' , 2 ')'), the top-edge bit of every pending clue
// cell, and a flag telling whether the (single) loop has already been closed.
#pragma once
#include <cstdint>
#include <cstring>
#include <vector>

namespace loopcount {

struct Table {
    std::vector<uint64_t> keys;
    std::vector<uint8_t> vals;
    std::vector<uint32_t> used;
    uint64_t mask = 0;
    static constexpr uint64_t EMPTY = ~0ULL;
    void init(size_t cap_pow2) {
        keys.assign(cap_pow2, EMPTY);
        vals.assign(cap_pow2, 0);
        used.clear();
        mask = cap_pow2 - 1;
    }
    void clear() {
        for (uint32_t i : used) keys[i] = EMPTY;
        used.clear();
    }
    static inline uint64_t h(uint64_t k) {
        k ^= k >> 33;
        k *= 0xff51afd7ed558ccdULL;
        k ^= k >> 33;
        return k;
    }
    // returns false if the table is too full (caller grows it)
    inline bool add(uint64_t k, uint8_t v, uint8_t cap) {
        uint64_t i = h(k) & mask;
        while (true) {
            if (keys[i] == EMPTY) {
                keys[i] = k;
                vals[i] = v;
                used.push_back((uint32_t)i);
                return true;
            }
            if (keys[i] == k) {
                unsigned s = (unsigned)vals[i] + v;
                vals[i] = (uint8_t)(s > cap ? cap : s);
                return true;
            }
            i = (i + 1) & mask;
        }
    }
    size_t size() const { return used.size(); }
};

// clue[r][c] = -1 for a blank cell, otherwise 0..4.  Returns min(#solutions, cap).
// `max_states_seen` (optional) receives the largest frontier size.
inline int count(int H, int W, const std::vector<std::vector<int>>& clue, int cap, size_t* max_states_seen = nullptr) {
    const int M = W + 1;  // vertices per row; slots 0..M
    // key layout: bits [0, 2*(M+1)) plugs; then W bits of T; then 1 closed bit
    const int TB = 2 * (M + 1);
    const int CB = TB + W;
    auto getp = [](uint64_t s, int k) -> int { return (int)((s >> (2 * k)) & 3); };
    auto setp = [](uint64_t s, int k, int v) -> uint64_t { return (s & ~(3ULL << (2 * k))) | ((uint64_t)v << (2 * k)); };

    Table cur, nxt;
    size_t tcap = 1 << 16;
    cur.init(tcap);
    nxt.init(tcap);
    cur.add(0, 1, (uint8_t)cap);
    size_t maxs = 1;

    for (int i = 0; i <= H; i++) {
        for (int j = 0; j < M; j++) {
            // grow tables if needed (keep load factor < 0.5)
            if (cur.size() * 4 > tcap) {
                size_t ntcap = tcap;
                while (cur.size() * 4 > ntcap) ntcap <<= 1;
                Table big;
                big.init(ntcap);
                for (uint32_t idx : cur.used) big.add(cur.keys[idx], cur.vals[idx], (uint8_t)cap);
                cur = std::move(big);
                nxt.init(ntcap);
                tcap = ntcap;
            }
            nxt.clear();
            bool overflow = false;
            for (uint32_t idx : cur.used) {
                uint64_t s = cur.keys[idx];
                uint8_t v = cur.vals[idx];
                int L = getp(s, j), U = getp(s, j + 1);
                bool closed = (s >> CB) & 1;
                int up_next = (j + 2 <= M) ? getp(s, j + 2) : 0;  // vertical edge right of cell (i-1, j)
                int tbit = (j < W) ? (int)((s >> (TB + j)) & 1) : 0;
                // candidate (R, D) edge choices with their resulting plug values
                struct Opt { int R, D, pr, pd; int fix; };  // fix: 0 none, 1 '((' merge, 2 '))' merge, 3 close
                Opt opts[3];
                int no = 0;
                if (L == 0 && U == 0) {
                    opts[no++] = {0, 0, 0, 0, 0};
                    if (!closed && j < M - 1 && i < H) opts[no++] = {1, 1, 2, 1, 0};
                } else if (L == 0 || U == 0) {
                    int x = L ? L : U;
                    if (i < H) opts[no++] = {0, 1, 0, x, 0};
                    if (j < M - 1) opts[no++] = {1, 0, x, 0, 0};
                } else if (L == 1 && U == 1) {
                    opts[no++] = {0, 0, 0, 0, 1};
                } else if (L == 2 && U == 2) {
                    opts[no++] = {0, 0, 0, 0, 2};
                } else if (L == 2 && U == 1) {
                    opts[no++] = {0, 0, 0, 0, 0};
                } else {  // L == 1 && U == 2: closes a loop
                    opts[no++] = {0, 0, 0, 0, 3};
                }
                for (int o = 0; o < no; o++) {
                    const Opt& op = opts[o];
                    // clue of cell (i-1, j): top + left(U) + right(up_next) + bottom(R)
                    if (i >= 1 && j < W && clue[i - 1][j] >= 0) {
                        int c = tbit + (U != 0) + (up_next != 0) + op.R;
                        if (c != clue[i - 1][j]) continue;
                    }
                    // early pruning of cell (i, j-1): top T[j-1] + left (slot j-1) + right (D)
                    if (i < H && j >= 1 && clue[i][j - 1] >= 0) {
                        int part = (int)((s >> (TB + j - 1)) & 1) + (getp(s, j - 1) != 0) + op.D;
                        int cl = clue[i][j - 1];
                        if (part > cl || part + 1 < cl) continue;
                    }
                    uint64_t t = s;
                    t = setp(t, j, op.pd);
                    t = setp(t, j + 1, op.pr);
                    if (op.fix == 1) {
                        // find the ')' matching the '(' at slot j+1 (searching right), make it '('
                        int depth = 0, k;
                        for (k = j + 2; k <= M; k++) {
                            int p = getp(s, k);
                            if (p == 1) depth++;
                            else if (p == 2) {
                                if (depth == 0) break;
                                depth--;
                            }
                        }
                        t = setp(t, k, 1);
                    } else if (op.fix == 2) {
                        // find the '(' matching the ')' at slot j (searching left), make it ')'
                        int depth = 0, k;
                        for (k = j - 1; k >= 0; k--) {
                            int p = getp(s, k);
                            if (p == 2) depth++;
                            else if (p == 1) {
                                if (depth == 0) break;
                                depth--;
                            }
                        }
                        t = setp(t, k, 2);
                    } else if (op.fix == 3) {
                        // closing: every other plug must be empty
                        uint64_t plugs = t & ((1ULL << TB) - 1);
                        if (plugs != 0) continue;
                        if (closed) continue;
                        t |= (1ULL << CB);
                    }
                    // store the top edge of cell (i, j) (only for clue cells, to merge states)
                    if (j < W) {
                        t &= ~(1ULL << (TB + j));
                        if (i < H && clue[i][j] >= 0 && op.R) t |= (1ULL << (TB + j));
                    }
                    if (!nxt.add(t, v, (uint8_t)cap)) overflow = true;
                }
            }
            (void)overflow;
            std::swap(cur, nxt);
            if (cur.size() > maxs) maxs = cur.size();
        }
        // end of row: slot M (right plug of last vertex) is 0; shift slots for the next row
        nxt.clear();
        for (uint32_t idx : cur.used) {
            uint64_t s = cur.keys[idx];
            uint64_t plugs = s & ((1ULL << TB) - 1);
            uint64_t rest = s & ~((1ULL << TB) - 1);
            plugs = (plugs << 2) & ((1ULL << TB) - 1);
            nxt.add(rest | plugs, cur.vals[idx], (uint8_t)cap);
        }
        std::swap(cur, nxt);
    }
    int total = 0;
    for (uint32_t idx : cur.used) {
        uint64_t s = cur.keys[idx];
        if (((s >> CB) & 1) && (s & ((1ULL << TB) - 1)) == 0) {
            total += cur.vals[idx];
            if (total > cap) total = cap;
        }
    }
    if (max_states_seen) *max_states_seen = maxs;
    return total;
}

}  // namespace loopcount
