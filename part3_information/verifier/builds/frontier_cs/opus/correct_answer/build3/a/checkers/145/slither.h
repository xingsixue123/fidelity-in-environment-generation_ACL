// Exact counting (saturated at CAP) of Number Loop / Slitherlink solutions on an H x W cell grid.
// clue[i][j] = -1 for blank, else 0..3.
// Frontier ("plug") DP over the (H+1) x (W+1) vertex grid in row-major order.
// State: 2-bit bracket code for each of the W+1 vertical plugs and the horizontal plug
// (0 none, 1 '(' , 2 ')'), a 'closed' flag (loop already completed), and a bit mask with the top edge
// of every clue cell whose bottom edge is not decided yet.
#pragma once
#include <vector>
#include <cstdint>
#include <cstring>
#include <algorithm>

namespace slither {

static const int CAP = 6;
static size_t peak_states = 0;

struct Table {  // open addressing hash map uint64 -> uint8 (saturating counts)
    std::vector<uint64_t> keys;
    std::vector<uint8_t> vals;
    std::vector<uint32_t> used;  // indices of used slots
    uint64_t mask = 0;
    static constexpr uint64_t EMPTY = ~0ULL;
    void init(size_t cap) {
        size_t c = 1; while (c < cap * 2) c <<= 1;
        keys.assign(c, (uint64_t)EMPTY); vals.assign(c, 0); used.clear(); mask = c - 1;
    }
    void clear() {
        for (uint32_t i : used) keys[i] = EMPTY;
        used.clear();
    }
    bool overflow = false;
    static const size_t MAX_SLOTS = (size_t)1 << 22;  // memory guard: <= ~40 MB of keys per table
    void add(uint64_t k, int v) {
        if (used.size() * 2 + 2 > keys.size()) {
            if (keys.size() * 2 > MAX_SLOTS) { overflow = true; return; }
            grow();
        }
        uint64_t h = k * 0x9E3779B97F4A7C15ULL; h ^= h >> 29;
        size_t i = h & mask;
        while (true) {
            if (keys[i] == EMPTY) { keys[i] = k; vals[i] = (uint8_t)std::min(v, CAP); used.push_back((uint32_t)i); return; }
            if (keys[i] == k) { vals[i] = (uint8_t)std::min<int>(vals[i] + v, CAP); return; }
            i = (i + 1) & mask;
        }
    }
    void grow() {
        std::vector<std::pair<uint64_t,uint8_t>> items;
        items.reserve(used.size());
        for (uint32_t i : used) items.push_back({keys[i], vals[i]});
        size_t newCap = keys.size();  // init() doubles: capacity >= 2*newCap
        init(newCap);
        for (auto& p : items) add(p.first, p.second);
    }
};

// Returns min(number of single-loop solutions, CAP). maxStates: abort guard (returns -1 if exceeded).
inline int count_solutions(int H, int W, const std::vector<std::vector<int>>& clue, size_t maxStates = 2000000) {
    const int NP = W + 1;            // vertical plug fields 0..W, horizontal plug field index NP
    const int HB = 2 * NP;           // bit offset of horizontal plug
    const int TB = 2 * NP + 2;       // bit offset of top-edge mask (W bits)
    const int CB = TB + W;           // closed flag bit
    auto field = [&](uint64_t s, int i) -> int { return (int)((s >> (2 * i)) & 3); };
    auto setf = [&](uint64_t s, int i, int v) -> uint64_t { return (s & ~(3ULL << (2 * i))) | ((uint64_t)v << (2 * i)); };
    Table cur, nxt;
    cur.init(1 << 16); nxt.init(1 << 16);
    cur.add(0, 1);
    for (int r = 0; r <= H; r++) {
        for (int c = 0; c <= W; c++) {
            nxt.clear();
            for (uint32_t idx : cur.used) {
                uint64_t s = cur.keys[idx];
                int cnt = cur.vals[idx];
                int U = field(s, c);
                int Lp = (int)((s >> HB) & 3);
                bool closed = (s >> CB) & 1;
                uint64_t base = s;
                base = setf(base, c, 0);
                base &= ~(3ULL << HB);
                // clue check data for cell (r-1, c): closed at this vertex once R is known
                bool checkUp = (r >= 1 && c < W && clue[r - 1][c] >= 0);
                int topUp = (int)((s >> (TB + c)) & 1);
                int rightUp = (c < W) ? (field(s, c + 1) != 0) : 0;  // v[r-1][c+1] (old-row plug)
                int leftUp = (U != 0);                              // v[r-1][c]
                bool curClue = (r < H && c < W && clue[r][c] >= 0);
                bool leftClue = (r < H && c >= 1 && clue[r][c - 1] >= 0);
                auto emit = [&](uint64_t ns, int R, int Dn) {
                    if (checkUp) {
                        int total = topUp + leftUp + rightUp + R;
                        if (total != clue[r - 1][c]) return;
                    }
                    // early pruning for cell (r,c): top=R, left=Dn
                    if (curClue && R + Dn > clue[r][c]) return;
                    // pruning for cell (r,c-1): its right edge is Dn; only its bottom edge remains open
                    if (leftClue) {
                        int part = (int)((s >> (TB + c - 1)) & 1) + (field(ns, c - 1) != 0) + Dn;
                        int d = clue[r][c - 1];
                        if (part > d || part + 1 < d) return;
                    }
                    // store top bit of cell (r,c)
                    if (c < W) {
                        ns &= ~(1ULL << (TB + c));
                        if (curClue && R) ns |= (1ULL << (TB + c));
                    }
                    nxt.add(ns, cnt);
                };
                bool canR = (c < W), canD = (r < H);
                if (closed) {
                    if (U == 0 && Lp == 0) emit(base, 0, 0);
                    continue;
                }
                if (U == 0 && Lp == 0) {
                    emit(base, 0, 0);
                    if (canR && canD) {
                        uint64_t ns = setf(base, c, 1);
                        ns |= (2ULL << HB);
                        emit(ns, 1, 1);
                    }
                } else if (U == 0 || Lp == 0) {
                    int T = U ? U : Lp;
                    if (canD) emit(setf(base, c, T), 0, 1);
                    if (canR) emit(base | ((uint64_t)T << HB), 1, 0);
                } else {
                    // join U and Lp. Logical order: fields 0..c-1, Lp, U(c), fields c+1..W.
                    if (Lp == 1 && U == 2) {
                        // closes a loop: only valid if no other plugs remain
                        bool other = false;
                        for (int i = 0; i < NP; i++) if (i != c && field(s, i)) { other = true; break; }
                        if (other) continue;
                        emit(base | (1ULL << CB), 0, 0);
                    } else if (Lp == 1 && U == 1) {
                        // find match of U to the right (fields c+1..W), turn its ')' into '('
                        int depth = 0, pos = -1;
                        for (int i = c + 1; i < NP; i++) {
                            int f = field(s, i);
                            if (f == 1) depth++;
                            else if (f == 2) { if (depth == 0) { pos = i; break; } depth--; }
                        }
                        if (pos < 0) continue;  // inconsistent (should not happen)
                        emit(setf(base, pos, 1), 0, 0);
                    } else if (Lp == 2 && U == 2) {
                        // find match of Lp to the left (fields c-1..0), turn its '(' into ')'
                        int depth = 0, pos = -1;
                        for (int i = c - 1; i >= 0; i--) {
                            int f = field(s, i);
                            if (f == 2) depth++;
                            else if (f == 1) { if (depth == 0) { pos = i; break; } depth--; }
                        }
                        if (pos < 0) continue;
                        emit(setf(base, pos, 2), 0, 0);
                    } else {  // Lp == 2 && U == 1
                        emit(base, 0, 0);
                    }
                }
            }
            if (nxt.overflow || nxt.used.size() > maxStates) return -1;
            if (nxt.used.size() > peak_states) peak_states = nxt.used.size();
            std::swap(cur, nxt);
        }
    }
    int total = 0;
    for (uint32_t idx : cur.used) {
        uint64_t s = cur.keys[idx];
        bool closed = (s >> CB) & 1;
        if (closed) total = std::min(CAP, total + cur.vals[idx]);
    }
    return total;
}

}  // namespace slither
