// Counts single-loop Slitherlink solutions of an R x C cell grid with clues, saturating at CAP.
// Vertex-based frontier ("plug") DP with bracket encoding of path ends, plus one stored bit per
// column holding the top edge of the clue cell directly above the current vertex row.
#pragma once
#include <cstdint>
#include <vector>
#include <cstring>

namespace loopcount {

struct HashMap {
    std::vector<uint64_t> keys;
    std::vector<uint8_t> vals;
    std::vector<uint32_t> used;
    size_t mask;
    explicit HashMap(size_t cap = 1 << 16) { init(cap); }
    void init(size_t cap) {
        size_t c = 16; while (c < cap * 2) c <<= 1;
        keys.assign(c, 0); vals.assign(c, 0); used.clear(); mask = c - 1;
    }
    void clear() {
        for (uint32_t i : used) vals[i] = 0;
        used.clear();
    }
    void add(uint64_t k, uint8_t v, uint8_t cap) {
        if (used.size() * 2 >= keys.size()) grow();
        size_t h = (size_t)((k * 0x9E3779B97F4A7C15ULL) >> 20) & mask;
        while (vals[h] != 0) {
            if (keys[h] == k) { unsigned s = vals[h] + v; vals[h] = (uint8_t)(s > cap ? cap : s); return; }
            h = (h + 1) & mask;
        }
        keys[h] = k; vals[h] = v > cap ? cap : v; used.push_back((uint32_t)h);
    }
    void grow() {
        std::vector<std::pair<uint64_t, uint8_t>> items;
        items.reserve(used.size());
        for (uint32_t i : used) items.push_back({keys[i], vals[i]});
        init(keys.size());  // doubles: init sizes to >= 2*cap
        for (auto &it : items) {
            size_t h = (size_t)((it.first * 0x9E3779B97F4A7C15ULL) >> 20) & mask;
            while (vals[h] != 0) h = (h + 1) & mask;
            keys[h] = it.first; vals[h] = it.second; used.push_back((uint32_t)h);
        }
    }
};

// clue[r][c] in {-1 (blank), 0..4}. Returns min(CAP, number of single-loop solutions).
// Plug positions: 0..C (C+1 vertex columns) need C+2 slots; 2 bits each.
// Bits layout: plugs in bits [0, 2*(C+2)), top-edge bits for cells in [40, 40+C), done flag bit 63.
inline int count(int R, int C, const std::vector<std::vector<int>> &clue, int CAP = 6,
                 size_t *maxStates = nullptr) {
    const int W = C + 1;  // vertex columns
    auto getp = [](uint64_t s, int i) -> int { return (int)((s >> (2 * i)) & 3); };
    auto setp = [](uint64_t s, int i, int v) -> uint64_t { return (s & ~(3ULL << (2 * i))) | ((uint64_t)v << (2 * i)); };
    const int TB = 40;
    const uint64_t DONE = 1ULL << 63;
    HashMap cur(1 << 12), nxt(1 << 12);
    cur.add(0, 1, (uint8_t)CAP);
    size_t mx = 1;
    for (int i = 0; i <= R; i++) {
        // at start of row: shift plugs (previous row's right-most plug slot W must be 0)
        if (i > 0) {
            nxt.clear();
            for (uint32_t id : cur.used) {
                uint64_t s = cur.keys[id];
                uint8_t v = cur.vals[id];
                uint64_t plugs = s & ((1ULL << (2 * (W + 1))) - 1);
                if (getp(s, W) != 0) continue;
                uint64_t rest = s & ~((1ULL << (2 * (W + 1))) - 1);
                nxt.add(rest | (plugs << 2), v, (uint8_t)CAP);
            }
            std::swap(cur, nxt);
        }
        for (int j = 0; j < W; j++) {
            nxt.clear();
            for (uint32_t id : cur.used) {
                uint64_t s = cur.keys[id];
                uint8_t cnt = cur.vals[id];
                int a = getp(s, j);      // left plug  h(i, j-1)
                int b = getp(s, j + 1);  // up plug    v(i-1, j)
                bool done = (s & DONE) != 0;
                // enumerate outgoing: down d (v(i,j)), right r (h(i,j))
                for (int d = 0; d <= 1; d++) for (int rr = 0; rr <= 1; rr++) {
                    if (d && i == R) continue;
                    if (rr && j == W - 1) continue;
                    int in = (a != 0) + (b != 0);
                    int deg = in + d + rr;
                    if (deg != 0 && deg != 2) continue;
                    if (done && deg != 0) continue;
                    // cell (i-1, j): its bottom edge h(i,j)=rr must equal the stored required bit
                    if (i >= 1 && j < C && clue[i - 1][j] >= 0) {
                        int need = (int)((s >> (TB + j)) & 1);
                        if (rr != need) continue;
                    }
                    // cell (i, j): top h(i,j)=rr, left v(i,j)=d known now -> partial bound check
                    if (i < R && j < C && clue[i][j] >= 0) {
                        int part = rr + d;
                        if (part > clue[i][j] || part < clue[i][j] - 2) continue;
                    }
                    // cell (i, j-1): top h(i,j-1)=a, left v(i,j-1)=plug j-1, right v(i,j)=d known now
                    int needBottom = -1;
                    if (i < R && j >= 1 && clue[i][j - 1] >= 0) {
                        int part = (a != 0) + (getp(s, j - 1) != 0) + d;
                        needBottom = clue[i][j - 1] - part;
                        if (needBottom < 0 || needBottom > 1) continue;
                    }
                    uint64_t t = s;
                    bool ndone = done;
                    int nd = 0, nr = 0;  // new plug values at j (down) and j+1 (right)
                    bool ok = true;
                    if (in == 0) {
                        if (d && rr) { nd = 1; nr = 2; }
                    } else if (in == 1) {
                        int x = a ? a : b;
                        if (d) nd = x; else nr = x;
                    } else {
                        // join a and b
                        t = setp(setp(t, j, 0), j + 1, 0);
                        if (a == 1 && b == 2) {
                            // closes a loop: must be the only path
                            uint64_t plugs = t & ((1ULL << (2 * (W + 1))) - 1);
                            if (plugs != 0) ok = false; else ndone = true;
                        } else if (a == 2 && b == 1) {
                            // nothing to relabel
                        } else if (a == 1 && b == 1) {
                            // find match of b (a close to the right), make it an open
                            int depth = 0;
                            for (int k = j + 2; k <= W; k++) {
                                int p = getp(t, k);
                                if (p == 1) depth++;
                                else if (p == 2) { if (depth == 0) { t = setp(t, k, 1); break; } depth--; }
                            }
                        } else if (a == 2 && b == 2) {
                            int depth = 0;
                            for (int k = j - 1; k >= 0; k--) {
                                int p = getp(t, k);
                                if (p == 2) depth++;
                                else if (p == 1) { if (depth == 0) { t = setp(t, k, 2); break; } depth--; }
                            }
                        }
                    }
                    if (!ok) continue;
                    t = setp(setp(t, j, nd), j + 1, nr);
                    // stored bits: bit j consumed; bit j-1 := required bottom edge of cell (i, j-1)
                    if (j < C) t &= ~(1ULL << (TB + j));
                    if (j >= 1) {
                        t &= ~(1ULL << (TB + j - 1));
                        if (needBottom == 1) t |= 1ULL << (TB + j - 1);
                    }
                    if (ndone) t |= DONE;
                    nxt.add(t, cnt, (uint8_t)CAP);
                }
            }
            std::swap(cur, nxt);
            if (cur.used.size() > mx) mx = cur.used.size();
        }
    }
    int total = 0;
    for (uint32_t id : cur.used) {
        uint64_t s = cur.keys[id];
        if ((s & DONE) && (s & ((1ULL << (2 * (W + 1))) - 1)) == 0) total += cur.vals[id];
        if (total > CAP) total = CAP;
    }
    if (maxStates) *maxStates = mx;
    return total;
}

}  // namespace loopcount
