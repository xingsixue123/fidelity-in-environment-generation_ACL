// Frontier (plug) DP counting single-loop Slitherlink solutions, saturating at `cap`.
// Grid of R x C cells (R,C <= 12); clue[i][j] in {-1 (blank), 0..4}.
// Vertices are processed row-major. Frontier P[0..C+1] (2 bits each, parenthesis encoding
// 0 = no plug, 1 = '(' , 2 = ')'): before vertex (r,c), P[0..c-1] are the down edges of vertices
// (r,0..c-1), P[c] is the edge entering (r,c) from the left, P[c+1..C+1] are the down edges of
// vertices (r-1,c..C). For each clue cell (i,j) whose top/left/right edges are decided but whose
// bottom edge is not, one bit stores whether the bottom edge is still required.
#pragma once
#include <cstdint>
#include <cstring>
#include <vector>
#include <algorithm>

namespace slither {

// Open-addressing table of (key, count) packed in one 64-bit word: key in bits 0..40,
// saturating count in bits 41..63 (so counts are capped at 2^23-1 at most).
struct HashTab {
    static constexpr int KEYBITS = 41;
    static constexpr uint64_t KEYMASK = (1ULL << KEYBITS) - 1;
    static constexpr uint64_t MAXCNT = (1ULL << (64 - KEYBITS)) - 1;
    static constexpr uint64_t EMPTY = ~0ULL;
    std::vector<uint64_t> slots;
    std::vector<uint32_t> used;
    uint64_t mask = 0;
    void init(size_t cap2) { slots.assign(cap2, EMPTY); used.clear(); used.reserve(cap2 / 2); mask = cap2 - 1; }
    static inline uint64_t h(uint64_t k) { k ^= k >> 31; k *= 0x9E3779B97F4A7C15ULL; k ^= k >> 29; return k; }
    void clear() {
        if (used.size() * 8 > slots.size()) std::fill(slots.begin(), slots.end(), EMPTY);
        else for (uint32_t i : used) slots[i] = EMPTY;
        used.clear();
    }
    size_t size() const { return used.size(); }
    template <class F> void forEach(F&& f) const {
        if (used.size() * 8 > slots.size()) {
            for (size_t i = 0; i < slots.size(); i++) { uint64_t s = slots[i]; if (s != EMPTY) f(s & KEYMASK, (uint32_t)(s >> KEYBITS)); }
        } else {
            for (uint32_t i : used) { uint64_t s = slots[i]; f(s & KEYMASK, (uint32_t)(s >> KEYBITS)); }
        }
    }
    void grow() {
        std::vector<uint64_t> old; old.reserve(used.size());
        for (uint32_t i : used) old.push_back(slots[i]);
        init(slots.size() * 2);
        for (uint64_t s : old) addRaw(s & KEYMASK, s >> KEYBITS, MAXCNT);
    }
    inline void addRaw(uint64_t k, uint64_t v, uint64_t cap) {
        uint64_t i = h(k) & mask;
        while (true) {
            uint64_t s = slots[i];
            if (s == EMPTY) { slots[i] = k | ((v < cap ? v : cap) << KEYBITS); used.push_back((uint32_t)i); return; }
            if ((s & KEYMASK) == k) {
                uint64_t t = (s >> KEYBITS) + v; if (t > cap) t = cap;
                slots[i] = k | (t << KEYBITS); return;
            }
            i = (i + 1) & mask;
        }
    }
    inline void add(uint64_t k, uint64_t v, uint64_t cap) {
        if ((used.size() + 1) * 2 > slots.size()) grow();
        addRaw(k, v, cap);
    }
};

struct Counter {
    int R, C;
    std::vector<std::vector<int>> clue;
    uint32_t cap;
    size_t maxStates = 0;
    size_t stateLimit;          // abort (return false) if exceeded; 0 = unlimited
    int NEED_SHIFT, CLOSED_SHIFT;
    uint64_t PMASK;

    Counter(int R_, int C_, const std::vector<std::vector<int>>& clue_, uint32_t cap_, size_t lim = 0)
        : R(R_), C(C_), clue(clue_), cap((uint32_t)std::min<uint64_t>(cap_, HashTab::MAXCNT)), stateLimit(lim) {
        NEED_SHIFT = 2 * (C + 2);
        CLOSED_SHIFT = NEED_SHIFT + C;
        PMASK = (1ULL << NEED_SHIFT) - 1;
    }
    static inline int getP(uint64_t k, int i) { return (int)((k >> (2 * i)) & 3); }
    static inline uint64_t setP(uint64_t k, int i, uint64_t v) { return (k & ~(3ULL << (2 * i))) | (v << (2 * i)); }

    // Processes vertex rows 0..lastRow (inclusive); leaves the frontier table in `cur`.
    // Returns false if the state limit was exceeded.
    HashTab cur, nxt;
    bool sweep(int lastRow) {
        cur.init(1 << 12); nxt.init(1 << 12);
        cur.add(0, 1, cap);
        const int W = C + 2;
        for (int r = 0; r <= lastRow; r++) {
            if (r > 0) {
                // shift frontier: P'[k+1] = P[k]; P[C+1] is always 0 at row end.
                nxt.clear();
                cur.forEach([&](uint64_t k, uint32_t val) {
                    uint64_t p = (k & PMASK) << 2 & PMASK;
                    nxt.add((k & ~PMASK) | p, val, cap);
                });
                std::swap(cur, nxt);
            }
            for (int c = 0; c <= C; c++) {
                nxt.clear();
                const bool hasH = c < C, hasV = r < R;
                const bool chkBottom = (r > 0 && c < C && clue[r - 1][c] >= 0);
                const bool setNeed = (r < R && c > 0 && clue[r][c - 1] >= 0);
                const int dSet = setNeed ? clue[r][c - 1] : 0;
                const uint64_t needBitC = (c < C) ? (1ULL << (NEED_SHIFT + c)) : 0;
                const uint64_t needBitPrev = (c > 0) ? (1ULL << (NEED_SHIFT + c - 1)) : 0;
                const uint64_t closedBit = 1ULL << CLOSED_SHIFT;
                cur.forEach([&](const uint64_t key, const uint32_t cnt) {
                    const int l = getP(key, c), u = getP(key, c + 1);
                    const bool closed = (key & closedBit) != 0;
                    const int leftEdge = (c > 0) ? (getP(key, c - 1) != 0) : 0;   // V(r,c-1)
                    const int needC = (key & needBitC) ? 1 : 0;
                    uint64_t base = setP(setP(key, c, 0), c + 1, 0) & ~needBitC;
                    for (int h = 0; h <= (hasH ? 1 : 0); h++) {
                        if (chkBottom && needC != h) continue;
                        for (int v = 0; v <= (hasV ? 1 : 0); v++) {
                            int deg = (l != 0) + (u != 0) + h + v;
                            if (deg != 0 && deg != 2) continue;
                            if (closed && (h | v)) continue;
                            uint64_t nk = base;
                            if (setNeed) {
                                int rem = dSet - (l != 0) - leftEdge - v;
                                if (rem < 0 || rem > 1) continue;
                                if (rem) nk |= needBitPrev; else nk &= ~needBitPrev;
                            }
                            if (l == 0 && u == 0) {
                                if (h && v) { nk = setP(nk, c, 1); nk = setP(nk, c + 1, 2); }
                            } else if (l == 0 || u == 0) {
                                uint64_t X = l ? l : u;
                                if (v) nk = setP(nk, c, X); else nk = setP(nk, c + 1, X);
                            } else {
                                // both plugs end here (h = v = 0)
                                if (l == 1 && u == 2) {
                                    // they are partners: closes a loop; no other plug may exist
                                    if ((nk & PMASK) != 0) continue;
                                    nk |= closedBit;
                                } else if (l == 2 && u == 1) {
                                    // partners outside become a pair: nothing to change
                                } else if (l == 1 && u == 1) {
                                    // find partner of u (to the right), turn it into '('
                                    int depth = 0, j = c + 1;
                                    for (; j < W; j++) {
                                        int t = getP(key, j);
                                        if (t == 1) depth++; else if (t == 2) { if (--depth == 0) break; }
                                    }
                                    nk = setP(nk, j, 1);
                                } else { // l == 2 && u == 2: partner of l (to the left) becomes ')'
                                    int depth = 0, j = c;
                                    for (; j >= 0; j--) {
                                        int t = getP(key, j);
                                        if (t == 2) depth++; else if (t == 1) { if (--depth == 0) break; }
                                    }
                                    nk = setP(nk, j, 2);
                                }
                            }
                            nxt.add(nk, cnt, cap);
                        }
                    }
                });
                std::swap(cur, nxt);
                maxStates = std::max(maxStates, cur.size());
                if (stateLimit && cur.size() > stateLimit) return false;
            }
        }
        return true;
    }
    bool run(uint64_t& result) {
        if (!sweep(R)) return false;
        uint64_t total = 0;
        cur.forEach([&](uint64_t key, uint32_t v) { if ((key >> CLOSED_SHIFT) & 1) total += v; });
        result = std::min<uint64_t>(total, cap);
        return true;
    }
};

// Grid transform: 0 identity, 1 vertical flip, 2 transpose, 3 transpose of vertical flip (etc.)
inline std::vector<std::vector<int>> orient(const std::vector<std::vector<int>>& g, int R, int C, int o, int& R2, int& C2) {
    std::vector<std::vector<int>> a = g; int r = R, c = C;
    if (o & 1) { std::reverse(a.begin(), a.end()); }
    if (o & 2) { std::vector<std::vector<int>> t(c, std::vector<int>(r)); for (int i = 0; i < r; i++) for (int j = 0; j < c; j++) t[j][i] = a[i][j]; a = t; std::swap(r, c); }
    R2 = r; C2 = c; return a;
}

// Single orientation, no limit.
inline uint64_t countLoopsFixed(int R, int C, const std::vector<std::vector<int>>& clue, uint32_t cap, int o = 0, size_t* maxStates = nullptr) {
    int R2, C2; auto g = orient(clue, R, C, o, R2, C2);
    Counter ct(R2, C2, g, cap, 0);
    uint64_t res = 0; ct.run(res);
    if (maxStates) *maxStates = ct.maxStates;
    return res;
}

// Decodes a frontier key (positions 0..C) into plug mask and partner array.
inline void decodePairs(uint64_t key, int C, uint32_t& mask, int* partner) {
    int st[32], sp = 0; mask = 0;
    for (int j = 0; j <= C; j++) {
        int t = (int)((key >> (2 * j)) & 3);
        if (t) mask |= 1u << j;
        if (t == 1) st[sp++] = j;
        else if (t == 2) { int o = st[--sp]; partner[o] = j; partner[j] = o; }
    }
}

// Meet in the middle across an all-blank cell row k (0 < k < R-1 not required; any 0<=k<R works):
// the top sweep covers cell rows 0..k and stops after vertex row k (its down plugs are the vertical
// edges of cell row k); the bottom sweep does the same on the vertically flipped grid. The two
// frontiers describe the same C+1 vertical edges, and no clue constrains row k, so the solution
// count is the number of compatible pairs whose union is a single loop.
inline uint64_t countLoopsSplit(int R, int C, const std::vector<std::vector<int>>& clue, int k, uint32_t cap, size_t* maxStates = nullptr) {
    std::vector<std::vector<int>> top(clue.begin(), clue.begin() + k + 1);
    std::vector<std::vector<int>> bot(clue.rbegin(), clue.rbegin() + (R - k));
    Counter ct(k + 1, C, top, cap, 0), cb(R - k, C, bot, cap, 0);
    ct.sweep(k);
    cb.sweep(R - k - 1);
    if (maxStates) *maxStates = std::max(ct.maxStates, cb.maxStates);
    const uint64_t closedBit = 1ULL << ct.CLOSED_SHIFT;
    struct Ent { uint64_t key; uint32_t cnt; };
    // group by plug mask
    std::vector<std::vector<Ent>> gt(1u << (C + 1)), gb(1u << (C + 1));
    uint64_t topClosed = 0, topEmpty = 0, botClosed = 0, botEmpty = 0;
    const uint64_t pm = (1ULL << (2 * (C + 1))) - 1;
    for (int side = 0; side < 2; side++) {
        Counter& cc = side ? cb : ct;
        auto& g = side ? gb : gt;
        cc.cur.forEach([&](uint64_t key, uint32_t cnt) {
            uint64_t p = key & pm;
            if (key & closedBit) { (side ? botClosed : topClosed) += cnt; return; }
            if (p == 0) { (side ? botEmpty : topEmpty) += cnt; return; }
            uint32_t mask = 0; int partner[32]; decodePairs(key, C, mask, partner);
            g[mask].push_back({key, cnt});
        });
    }
    uint64_t total = std::min<uint64_t>(topClosed, cap) * std::min<uint64_t>(botEmpty, cap)
                   + std::min<uint64_t>(botClosed, cap) * std::min<uint64_t>(topEmpty, cap);
    if (total >= cap) return cap;
    std::vector<int8_t> pbs;   // decoded bottom partners, (C+1) per entry
    for (uint32_t mask = 1; mask < (1u << (C + 1)); mask++) {
        if (gt[mask].empty() || gb[mask].empty()) continue;
        const int npos = __builtin_popcount(mask);
        const int first = __builtin_ctz(mask);
        const auto& B = gb[mask];
        pbs.assign(B.size() * (C + 1), 0);
        for (size_t t = 0; t < B.size(); t++) {
            uint32_t m2; int pb[32]; decodePairs(B[t].key, C, m2, pb);
            for (int j = 0; j <= C; j++) if (mask >> j & 1) pbs[t * (C + 1) + j] = (int8_t)pb[j];
        }
        for (const Ent& a : gt[mask]) {
            uint32_t m1; int pa[32]; decodePairs(a.key, C, m1, pa);
            for (size_t t = 0; t < B.size(); t++) {
                const int8_t* pb = &pbs[t * (C + 1)];
                // walk alternating top/bottom partners from `first`
                int x = first, steps = 0;
                do { x = pa[x]; x = pb[x]; steps += 2; } while (x != first);
                if (steps == npos) {
                    total += (uint64_t)a.cnt * B[t].cnt;
                    if (total >= cap) return cap;
                }
            }
        }
    }
    return std::min<uint64_t>(total, cap);
}

// Default entry: split at the first all-blank row strictly inside the grid if any, else full sweep.
inline uint64_t countLoops(int R, int C, const std::vector<std::vector<int>>& clue, uint32_t cap, size_t* maxStates = nullptr) {
    for (int k = 0; k < R; k++) {
        bool blank = true;
        for (int j = 0; j < C; j++) if (clue[k][j] >= 0) blank = false;
        if (blank) return countLoopsSplit(R, C, clue, k, cap, maxStates);
    }
    return countLoopsFixed(R, C, clue, cap, 0, maxStates);
}

} // namespace slither
