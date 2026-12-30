// Counts single-loop solutions of a Number Loop (slitherlink) puzzle, saturating at `cap`.
//
// Frontier ("plug") DP over the (R+1) x (C+1) grid vertices in row-major order, with the classic
// bracket encoding of path ends. The frontier has C+2 slots of 2 bits (0 = no edge, 1 = '(' = left
// end of a path, 2 = ')' = right end). When vertex (r,c) is processed, slot c holds the edge coming
// from the left and slot c+1 the edge coming from above; afterwards slot c holds the edge going
// down and slot c+1 the edge going right. Slots j < c hold down-edges of row r (column j), slots
// j > c+1 hold down-edges of row r-1 (column j-1).
// Extra state: one bit per column with the top edge of the clue cell whose bottom edge is still
// open (only for clue cells), and a "closed" flag once the single loop is closed.
// Clues are checked as early as possible (bounds after 2 and 3 known edges, exact after 4).
#pragma once
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <vector>

namespace loopcount {

typedef uint64_t State;

inline int slot(State s, int i) { return (int)((s >> (2 * i)) & 3); }
inline State setSlot(State s, int i, int v) { return (s & ~(State(3) << (2 * i))) | (State(v) << (2 * i)); }

// position of the ')' matching the '(' at i
inline int matchRight(State s, int i, int n) {
    int d = 0;
    for (int j = i; j < n; ++j) {
        int v = slot(s, j);
        if (v == 1) ++d;
        else if (v == 2 && --d == 0) return j;
    }
    return -1;
}
// position of the '(' matching the ')' at i
inline int matchLeft(State s, int i) {
    int d = 0;
    for (int j = i; j >= 0; --j) {
        int v = slot(s, j);
        if (v == 2) ++d;
        else if (v == 1 && --d == 0) return j;
    }
    return -1;
}

// Open-addressing hash map State -> saturating count (1..cap), one 64-bit word per slot:
// bit 63 = occupied, bits 48..55 = count, bits 0..47 = state.
struct Table {
    std::vector<uint64_t> slots;
    std::vector<uint32_t> used;
    size_t mask = 0;
    static constexpr uint64_t OCC = 1ULL << 63;
    static constexpr uint64_t KEYMASK = (1ULL << 48) - 1;
    void init(size_t n) {
        size_t m = 16;
        while (m < n) m <<= 1;
        slots.assign(m, 0);
        used.clear();
        mask = m - 1;
    }
    void clear() {
        for (uint32_t i : used) slots[i] = 0;
        used.clear();
    }
    size_t size() const { return used.size(); }
    inline State key(uint32_t i) const { return slots[i] & KEYMASK; }
    inline int val(uint32_t i) const { return (int)((slots[i] >> 48) & 255); }
    static inline size_t h(State s) {
        s ^= s >> 31; s *= 0x9E3779B97F4A7C15ULL; s ^= s >> 29;
        return (size_t)s;
    }
    inline void add(State s, int v, int cap) {
        if ((used.size() + 1) * 2 > slots.size()) grow();
        size_t i = h(s) & mask;
        for (;;) {
            uint64_t w = slots[i];
            if (!w) {
                slots[i] = OCC | ((uint64_t)(v < cap ? v : cap) << 48) | s;
                used.push_back((uint32_t)i);
                return;
            }
            if ((w & KEYMASK) == s) {
                int x = (int)((w >> 48) & 255) + v;
                if (x > cap) x = cap;
                slots[i] = OCC | ((uint64_t)x << 48) | s;
                return;
            }
            i = (i + 1) & mask;
        }
    }
    void grow() {
        std::vector<uint64_t> old;
        old.reserve(used.size());
        for (uint32_t i : used) old.push_back(slots[i]);
        init(slots.size() * 2);
        for (uint64_t w : old) {
            size_t i = h(w & KEYMASK) & mask;
            while (slots[i]) i = (i + 1) & mask;
            slots[i] = w;
            used.push_back((uint32_t)i);
        }
    }
};

struct Stats { size_t maxStates = 0; };

// clue[r][c] in {-1 (blank), 0..3}; at most 16 columns. Returns min(#solutions, cap), cap <= 255.
inline int count(const std::vector<std::vector<int>>& clue, int cap, Stats* st = nullptr) {
    const int R = (int)clue.size(), C = (int)clue[0].size();
    const int NS = C + 2;                       // frontier slots
    const int offH = 2 * NS, offClosed = 2 * NS + C;
    const State slotsMask = (State(1) << (2 * NS)) - 1;
    auto cl = [&](int r, int c) { return (r >= 0 && r < R && c >= 0 && c < C) ? clue[r][c] : -1; };
    Table cur, nxt;
    cur.init(1 << 12);
    nxt.init(1 << 12);
    cur.add(0, 1, cap);
    for (int r = 0; r <= R; ++r) {
        if (r > 0) {  // shift slots: new row starts with an empty left slot
            nxt.clear();
            for (uint32_t idx : cur.used) {
                State s = cur.key(idx);
                if (slot(s, NS - 1)) continue;  // a right edge out of the last column: impossible
                State t = (s & ~slotsMask) | (((s & slotsMask) << 2) & slotsMask);
                nxt.add(t, cur.val(idx), cap);
            }
            std::swap(cur, nxt);
        }
        for (int c = 0; c <= C; ++c) {
            nxt.clear();
            const int clueBelow = cl(r - 1, c);  // cell whose bottom edge is our right edge
            const int clueHere = cl(r, c);       // cell whose top/left edges are our right/down edges
            const int clueLeft = cl(r, c - 1);   // cell whose right edge is our down edge
            const bool canR = c < C, canD = r < R;
            for (uint32_t idx : cur.used) {
                const State s = cur.key(idx);
                const int cntv = cur.val(idx);
                const bool closed = (s >> offClosed) & 1;
                const int lp = slot(s, c);
                const int up = slot(s, c + 1);
                int haveBelow = 0, haveLeft = 0;
                if (clueBelow >= 0)
                    haveBelow = (up ? 1 : 0) + (slot(s, c + 2) ? 1 : 0) + (int)((s >> (offH + c)) & 1);
                if (clueLeft >= 0)
                    haveLeft = (int)((s >> (offH + c - 1)) & 1) + (slot(s, c - 1) ? 1 : 0);
                const int degIn = (lp ? 1 : 0) + (up ? 1 : 0);
                for (int R_ = 0; R_ <= (canR ? 1 : 0); ++R_) {
                    if (clueBelow >= 0 && haveBelow + R_ != clueBelow) continue;
                    for (int D_ = 0; D_ <= (canD ? 1 : 0); ++D_) {
                        int deg = degIn + R_ + D_;
                        if (deg != 0 && deg != 2) continue;
                        if (clueHere >= 0) {  // top + left known
                            int k = R_ + D_;
                            if (k > clueHere || k + 2 < clueHere) continue;
                        }
                        if (clueLeft >= 0) {  // top + left + right known
                            int k = haveLeft + D_;
                            if (k > clueLeft || k + 1 < clueLeft) continue;
                        }
                        State t = s;
                        bool nowClosed = closed;
                        int newD = 0, newR = 0;
                        if (deg == 0) {
                        } else if (!lp && !up) {  // new path: down end '(' , right end ')'
                            if (closed) continue;
                            newD = 1, newR = 2;
                        } else if (lp && up) {
                            if (lp == 1 && up == 2) {  // the two ends of one path: close the loop
                                if (closed) continue;
                                State rest = setSlot(setSlot(s, c, 0), c + 1, 0) & slotsMask;
                                if (rest) continue;  // another open path exists
                                nowClosed = true;
                            } else if (lp == 1 && up == 1) {
                                int j = matchRight(s, c + 1, NS);
                                t = setSlot(t, j, 1);
                            } else if (lp == 2 && up == 2) {
                                int j = matchLeft(s, c);
                                t = setSlot(t, j, 2);
                            }
                            // lp == 2 && up == 1: simply joined, partners keep their types
                        } else {  // one incoming end continues
                            int v = lp ? lp : up;
                            if (R_) newR = v; else newD = v;
                        }
                        t = setSlot(setSlot(t, c, newD), c + 1, newR);
                        if (c < C) {
                            State hb = State(1) << (offH + c);
                            t &= ~hb;
                            if (clueHere >= 0 && R_) t |= hb;
                        }
                        if (nowClosed) t |= State(1) << offClosed;
                        nxt.add(t, cntv, cap);
                    }
                }
            }
            std::swap(cur, nxt);
            if (st) st->maxStates = std::max(st->maxStates, cur.size());
            if (cur.size() == 0) return 0;
        }
    }
    int total = 0;
    for (uint32_t idx : cur.used)
        if ((cur.key(idx) >> offClosed) & 1) total = std::min(total + (int)cur.val(idx), cap);
    return total;
}

}  // namespace loopcount
